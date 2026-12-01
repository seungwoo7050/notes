# 스토리지 엔진 · 데이터 파이프라인 인터뷰·실무 가이드북

이 문서는 운영체제 커널과 메모리 동기화 기저를 갖춘 엔지니어를 출발선으로, 디스크 영속성과 트랜잭션 격리를 보장하는 OLTP 스토리지 엔진 내부(`0.0 → 4.8`)에서 출발해 대규모 분석 질의를 가속하는 OLAP 컬럼형·벡터화 실행 엔진(`5.3 → 7.8`)과 초당 수십만 건의 이벤트를 무손실로 적재하는 Append-Only 분산 로그 파이프라인(`8.3 → 10.0`)까지 데이터의 저장·변환·전송 경로를 하나의 인과 사슬로 해명하는 **선형 가이드북**입니다.

## 이 문서의 사용법

- **기존 문서와의 경계:** CPU 캐시 라인·가상메모리·VFS/OS Page Cache·`fsync` 경계·동기화 프리미티브와 데드락 기저는 [`01-hardware-and-kernel.md`](./01-hardware-and-kernel.md)에서, B+Tree·해시·블룸 필터의 점근적 자료구조 이론은 [`cs/algorithms.md`](../algorithms.md)에서, 애플리케이션 레벨의 커넥션 풀·트랜잭션 경계·비관적 잠금(`FOR UPDATE`) 패턴은 [`web/nodejs-nestjs.md`](../../web/nodejs-nestjs.md)에서 이미 다루었으므로 재서술하지 않고 각 장 도입부에서 선행 기저로만 연결합니다.
- **언어 배정:** 구획 1(`0.0 → 1.8`)의 WAL 불변식·Buffer Pool·Slotted Page 바이트 레이아웃과 Torn Page 방어는 고정 크기 오프셋과 메모리 내구성 가드가 직접 드러나는 **`C++20`**으로, 구획 1~2(`1.8 → 4.8`)의 증폭 분석·MVCC·격리 수준 이상현상·인덱스 잠금·물리 조인과 `EXPLAIN (ANALYZE, BUFFERS)` 판독은 실무 스키마와 실행 계획이 그대로 재현되는 **`PostgreSQL SQL`**(MySQL InnoDB 비교 포함)로 작성합니다. Part 2 구획 3–4(`5.3 → 7.8`)의 OLAP 컬럼형 압축·벡터화 실행 엔진·Late Materialization은 소유권과 제로코스트 슬라이스 연산이 드러나는 **`Rust`**로, Part 3 구획 5–6(`8.3 → 10.0`)의 분산 텔레메트리 수집·백프레셔·Append-Only 세그먼트 파이프라인은 동시성 채널과 네트워크 I/O 파이프라인 모델링에 적합한 **`Go`**로 배정합니다.
- **읽는 법:** 관계형 데이터베이스 트랜잭션 장애와 쿼리 튜닝 대비가 우선인 경우 Part 1(`0.0 → 4.8`)을, 데이터 레이크·OLAP 분석 엔진과 분산 로그 수집 파이프라인 설계 면접 대비 시에는 Part 2·3(`5.3 → 10.0`)를 먼저 확인하십시오. 각 구획 말미의 `10초 치트시트 & 면접 방어선`과 권말 부록이 10초 스캔용 핵심 요약입니다.

---

## 목차

- Part 1. OLTP 스토리지 엔진 내부와 트랜잭션 격리 · 쿼리 플래너
  - 구획 1. WAL, Buffer Pool, Slotted Page, B+Tree vs LSM-Tree (`0.0 → 1.8`)
    - [`0.0` [Bridge 0] OS Page Cache의 한계와 WAL(LSN · Steal/No-Force) · Buffer Pool Pin/Dirty 관리](#wal-and-buffer-pool)
    - [`0.6` Slotted Page 물리 레이아웃(헤더↔튜플 역방향 성장 · Line Pointer · Torn Page 방어)](#slotted-page-and-torn-page-defense)
    - [`1.2` B+Tree(제자리 갱신·페이지 분할) vs LSM-Tree(MemTable·SSTable·Bloom Filter·Compaction)](#btree-vs-lsm-tree)
    - [`1.8` 3대 증폭(Write · Read · Space Amplification) 정량 비교와 워크로드별 엔진 선택](#storage-amplification-tradeoffs)
  - 구획 2. MVCC 2종 구현, 격리 수준 4단계, Record/Gap/Next-Key Lock, CBO (`2.4 → 4.8`)
    - [`2.4` [Bridge 1] MVCC 두 가지 물리 구현(Undo Log 체인 vs Append-only 버저닝과 `VACUUM` Bloat)](#mvcc-undo-vs-append-vacuum)
    - [`3.0` 격리 수준 4단계와 이상현상 해부(Lost Update · Write Skew · SSI 직렬화 충돌 감지)](#isolation-levels-and-anomalies)
    - [`3.6` DB 락 계층과 인덱스 종속성(Record · Gap · Next-Key Lock, 무인덱스 전범위 잠금 장애)](#record-gap-and-next-key-locks)
    - [`4.2` 조인 물리 연산자(NLJ · Hash · Merge Join)와 복합·커버링 인덱스(`INCLUDE`) 설계](#physical-join-operators-and-covering-index)
    - [`4.8` 비용 기반 옵티마이저(CBO) 통계 추정 오차와 `EXPLAIN (ANALYZE, BUFFERS)` 판독](#cbo-statistics-and-explain-analyze)
- Part 2. OLAP 컬럼형 물리 구조와 벡터화 배치 실행 엔진
  - 구획 3. 행 기반(NSM) vs 컬럼형(DSM/PAX) 물리 구조와 Parquet 인코딩 (`5.3 → 6.5`)
    - [`5.3` [Bridge 2] OLTP 행 스토어(NSM)의 분석 쿼리 캐시 낭비와 Parquet(Row Group · Column Chunk · Page) 구조](#oltp-row-vs-olap-columnar-parquet)
    - [`5.9` 컬럼형 경량 압축 인코딩 구현: Dictionary 인코딩, Run-Length Encoding(`RLE`), Bit-Packing/Delta](#columnar-dictionary-rle-bitpacking)
    - [`6.5` Zone Map(Min/Max) · Page Index 프루닝과 압축 상태 직접 조건 평가(Predicate Pushdown)](#zonemap-pruning-and-predicate-pushdown)
  - 구획 4. Late Materialization과 벡터화 배치 실행 엔진 (`7.0 → 7.8`)
    - [`7.0` Tuple-at-a-Time 가상 호출 병목 타파: Arrow식 컬럼형 고정 배치 버퍼와 Validity Bitmap](#vectorized-batch-and-validity-bitmap)
    - [`7.8` Selection Vector 분기 없는 필터링과 Late Materialization(지연 컬럼 조립) 실행 엔진 구현](#selection-vector-and-late-materialization)
- Part 3. 대규모 텔레메트리 수집용 분산 Append-Only 로그 파이프라인
  - 구획 5. 분산 로그 세그먼트 물리 구조와 파티션 순서·내구성 불변식 (`8.3 → 9.1`)
    - [`8.3` [Bridge 3] 불변 Append-Only 로그 세그먼트(`.log` + 희소 오프셋 인덱스 이분 탐색 + 보존/컴팩션)](#append-only-log-segments-and-sparse-index)
    - [`8.7` 파티션 키 해싱 전순서 불변식과 ISR(In-Sync Replicas) High Watermark 가시성 경계](#partition-ordering-and-isr-watermark)
    - [`9.1` 멱등 프로듀서(`PID + Seq`) 중복 차단과 전달 보장(At-least-once + 멱등 소비 vs EOS 경계)](#idempotent-producer-and-delivery-semantics)
  - 구획 6. 컨슈머 그룹 리밸런싱과 End-to-End 배압 · 부하 차단 (`9.5 → 10.0`)
    - [`9.5` 컨슈머 리밸런싱 프로토콜(Eager STW 폭풍 vs Cooperative Sticky 점진 이관)과 오프셋 커밋 순서](#consumer-group-cooperative-rebalancing)
    - [`10.0` 대규모 텔레메트리 수집 생존술: Bounded 큐, 마이크로 배칭, End-to-End 배압 전파와 우선순위 Load Shedding](#telemetry-backpressure-and-load-shedding)
- 부록 A. OLTP · OLAP · 분산 스트리밍 로그 선택 및 프로덕션 장애 진단 매트릭스

---

# Part 1. OLTP 스토리지 엔진 내부와 트랜잭션 격리 · 쿼리 플래너

## 구획 1. WAL, Buffer Pool, Slotted Page, B+Tree vs LSM-Tree (`0.0 → 1.8`)

<a id="wal-and-buffer-pool"></a>
### `0.0` [Bridge 0] OS Page Cache의 한계와 WAL(LSN · Steal/No-Force) · Buffer Pool Pin/Dirty 관리

[`01-hardware-and-kernel.md`](./01-hardware-and-kernel.md)의 OS Page Cache와 `fsync`가 커널이 파일 블록을 버퍼링하고 저장 매체에 확정하는 물리적 경계를 다뤘고, [`web/nodejs-nestjs.md`](../../web/nodejs-nestjs.md) §7.1의 ACID 트랜잭션이 애플리케이션이 마주하는 표면 계약이라면, 이 구획에서는 데이터베이스 엔진(**PostgreSQL** 기본 `8KB` 페이지, **MySQL InnoDB** 기본 `16KB` 페이지 기준)이 어떻게 랜덤 디스크 쓰기 병목과 전원 차단 손상을 뚫고 영속성과 검색 속도를 동시에 달성하는지 해부합니다.

데이터베이스가 수정된 테이블·인덱스 페이지를 커널의 OS Page Cache나 `mmap`에만 맡겨두고 제자리 덮어쓰기(In-place Update)를 수행하면 세 가지 심각한 결함이 발생합니다.

1. **랜덤 I/O 병목:** 트랜잭션 하나가 테이블 본체와 인덱스 4개를 갱신할 때 매 커밋마다 흩어진 5개의 데이터 페이지에 직접 `fsync`를 호출하면 랜덤 디스크 I/O가 증가해 처리량이 크게 떨어집니다.
2. **플러시 순서 통제 불가(Steal 재앙):** 아직 커밋되지 않았거나 롤백될 트랜잭션이 수정한 더티 페이지를 OS 커널 백그라운드 스레드가 메모리 부족을 이유로 디스크에 먼저 내려써 버리면, 크래시 발생 시 복구할 방법이 사라집니다.
3. **Torn Page (부분 페이지 기록):** DB 페이지 크기(`8KB` 또는 `16KB`)는 OS·스토리지의 원자적 블록 기록 단위(`4KB`)보다 큽니다. 데이터 페이지를 디스크에 내려쓰는 도중 전원이 꺼지면 앞쪽 `4KB`는 새 데이터, 뒤쪽 `4KB`는 옛 데이터로 섞여 페이지 전체가 복구 불능 상태로 깨집니다.

현대 관계형 스토리지 엔진은 **로그 선행 기록(WAL, Write-Ahead Logging — InnoDB의 Redo Log)**과 자체 메모리 캐시인 **Buffer Pool**(PostgreSQL의 `shared_buffers`)을 결합하고, 버퍼 관리 정책으로 **Steal / No-Force**를 채택해 영속성(Durability)과 원자성(Atomicity) 및 높은 쓰기 처리량을 동시에 구현합니다.

* **WAL의 핵심 불변식과 Group Commit:**
  데이터 페이지를 디스크에 제자리 덮어쓰는 대신, **"어느 페이지의 어느 오프셋이 어떻게 바뀌었는가"**를 담은 작은 로그 레코드에 단조 증가하는 **LSN(Log Sequence Number)**을 부여해 **추가 전용(Append-only) WAL 파일 끝에 순차 기록**합니다.
  * **Write-Ahead 규칙:** 어떤 더티 데이터 페이지도 그 페이지를 변경한 마지막 WAL 레코드(`page_lsn`)가 디스크에 먼저 `fsync`되기 전까지는 원칙적으로 데이터 파일로 플러시될 수 없습니다.
  * **Steal / No-Force 버퍼 정책:** **Steal**은 메모리가 부족할 때 아직 커밋되지 않은 트랜잭션의 더티 페이지라도 디스크 데이터 파일로 내려쓸(Evict) 수 있음을 뜻하며, 단 그 직전에 반드시 해당 변경의 Undo/Redo WAL을 먼저 `fsync`하여 크래시 시 롤백할 근거를 남깁니다. 반대로 **No-Force**는 트랜잭션 커밋 시점에 수정된 무거운 데이터 페이지들을 즉시 디스크에 강제 플러시하지 않고 메모리 Buffer Pool에 더티 상태로 남겨 두어도 됨을 뜻합니다.
  * **커밋 경량화와 Group Commit:** No-Force 정책 덕분에 트랜잭션 커밋 시에는 데이터 페이지가 아니라 오직 **WAL 버퍼만 디스크에 순차 `fsync`**하면 영속성이 확보됩니다. 더 나아가 동시에 수백 개 트랜잭션이 커밋을 요청하면 엔진이 이를 모아 **단 1회의 `fsync`로 일괄 확정(Group Commit)**해 디스크 IOPS 한계를 돌파합니다.
* **DB 전용 Buffer Pool (Pin/Dirty 관리)과 캐시 오염 방어:**
  엔진은 자체 Buffer Pool 프레임마다 **참조 카운트(`pin_count`)**, **수정 여부(`is_dirty`)**, **마지막 수정 LSN(`page_lsn`)**을 직접 관리합니다(InnoDB는 OS Page Cache와의 이중 캐싱을 막기 위해 `O_DIRECT` 사용이 권장됩니다). 스레드가 페이지를 읽고 쓰는 동안에는 `pin_count > 0`으로 고정(Pin)해 메모리에서 축출되지 않도록 보호합니다. 특히 백업이나 통계용 풀 테이블 스캔(`SELECT * FROM huge_table`)이 한 번 돌았다고 해서 자주 쓰이는 핫 인덱스 페이지들이 캐시에서 전부 밀려나지 않도록, 순수 LRU 대신 새 페이지를 리스트 중간(Midpoint/Young-Old 경계)에 삽입하거나 참조 비트(`ref_bit`)를 순회(**Clock-Sweep**)하여 **반복 접근된 페이지만 상위 영역으로 유지**합니다.
* **Checkpoint와 Torn Page 물리 방어:**
  더티 페이지들을 영원히 메모리에만 두면 WAL 파일이 한없이 커지고 장애 재기동 시 WAL 재실행(Redo) 복구에 수십 분이 걸립니다. 따라서 엔진은 주기적으로 더티 페이지들을 데이터 파일로 내려쓰고 복구 기준점을 전진시키는 **Checkpoint**를 수행하며, 이때 발생할 수 있는 Torn Page를 두 엔진은 서로 다른 방식으로 막아냅니다.

| 구분 | MySQL InnoDB (`16KB` 페이지) | PostgreSQL (`8KB` 페이지) |
| :--- | :--- | :--- |
| **OS 캐시 관계** | `innodb_flush_method = O_DIRECT`로 OS Page Cache 우회 표준 | `shared_buffers`와 OS Page Cache를 함께 활용하는 이중 버퍼 구조 |
| **교체 알고리즘** | Midpoint Insertion 기반 변형 LRU (Young/Old 서브리스트 분리) | Clock-Sweep (`usage_count` 및 링 버퍼 기반 벌크 스캔 격리) |
| **Torn Page 방어** | **Doublewrite Buffer:** 데이터 파일의 임의 위치에 쓰기 직전, 별도 순차 영역에 `16KB` 원본을 먼저 한 번 기록 | **`full_page_writes = on`:** Checkpoint 직후 특정 페이지가 **최초로 수정될 때** `8KB` 전체 페이지 이미지를 WAL에 통째로 기록 |
| **크래시 복구** | 깨진 데이터 페이지 발견 시 Doublewrite 영역의 온전한 사본으로 덮어쓴 뒤 Redo Log 적용 | 깨진 데이터 페이지 위에 WAL의 전체 페이지 이미지를 먼저 덮어쓴 뒤 이후 LSN 로그들을 재적용 |

```cpp
#include <cstddef>
#include <cstdint>
#include <optional>
#include <vector>

// Buffer Pool 프레임과 WAL Write-Ahead(Steal/No-Force) 불변식 검증기
struct BufferFrame {
    static constexpr std::uint32_t kInvalidPageId = 0xFFFFFFFFu;

    std::uint32_t page_id{kInvalidPageId};
    std::uint64_t page_lsn{0};    // 이 페이지를 마지막으로 수정한 WAL 레코드의 LSN
    std::uint32_t pin_count{0};   // 현재 이 페이지를 참조 중인 워커 스레드 수
    bool is_dirty{false};         // 디스크 원본과 다른 수정본인지 여부
    bool ref_bit{false};          // Clock-Sweep 교체 알고리즘용 최근 접근 비트

    // Steal 정책: 커밋 전이라도 메모리 부족 시 더티 페이지를 디스크로 밀어낼(Evict) 수 있으나,
    // Write-Ahead 규칙에 따라 반드시 page_lsn 이하의 WAL이 먼저 디스크에 fsync 확정되어야 합니다.
    bool can_flush_to_datafile(std::uint64_t durable_wal_lsn) const noexcept {
        return !is_dirty || (durable_wal_lsn >= page_lsn);
    }

    // Pin 카운트가 0이어야만 Buffer Pool에서 내쫓을 수 있습니다.
    bool is_evictable() const noexcept {
        return page_id != kInvalidPageId && pin_count == 0;
    }
};

class BufferPoolManager {
public:
    explicit BufferPoolManager(std::size_t pool_capacity)
        : frames_(pool_capacity), clock_hand_(0) {}

    // Clock-Sweep(2nd-Chance)으로 교체 대상 프레임 선택 (풀 테이블 스캔 캐시 오염 완화)
    std::optional<std::size_t> select_victim_frame(std::uint64_t durable_wal_lsn) noexcept {
        const std::size_t n = frames_.size();
        for (std::size_t scanned = 0; scanned < n * 2; ++scanned) {
            BufferFrame& frame = frames_[clock_hand_];
            const std::size_t candidate = clock_hand_;
            clock_hand_ = (clock_hand_ + 1) % n;

            if (frame.page_id == BufferFrame::kInvalidPageId) {
                return candidate; // 빈 슬롯 즉시 할당
            }
            if (!frame.is_evictable()) {
                continue; // Pin된 페이지는 절대 교체 불가
            }
            if (frame.ref_bit) {
                frame.ref_bit = false; // 1회 유예 후 다음 순회에서 재평가
                continue;
            }
            if (!frame.can_flush_to_datafile(durable_wal_lsn)) {
                // WAL이 아직 fsync되지 않았으므로 먼저 WAL 플러시 완료를 기다려야 함
                continue;
            }
            return candidate;
        }
        return std::nullopt;
    }

    BufferFrame& frame_at(std::size_t idx) noexcept { return frames_[idx]; }

private:
    std::vector<BufferFrame> frames_;
    std::size_t clock_hand_;
};
```

트레이드오프 측면에서, 로그 데이터나 클릭 스트림처럼 높은 쓰기 처리량이 필요해 커밋 시점의 즉시 `fsync`를 완화할 때는 **프로세스 크래시**와 **OS·전원 크래시** 중 어디까지 감수할지 정확히 구분해야 합니다.
* **MySQL `innodb_flush_log_at_trx_commit`:** 기본값 `1`(매 커밋 WAL 기록 + `fsync`, 완전한 ACID) 대비 `2`로 낮추면 커밋 시 OS Page Cache까지만 `write()`하고 `fsync`는 1초마다 수행합니다(MySQL 프로세스만 죽으면 데이터가 살지만 OS 패닉·정전 시 최대 약 1초치 커밋 유실). `0`으로 낮추면 프로세스 자체 버퍼에만 두므로 MySQL 프로세스 크래시만으로도 1초치 커밋이 날아갑니다.
* **PostgreSQL `synchronous_commit = off`:** WAL이 디스크에 내려가기 전에 클라이언트에 커밋 성공을 먼저 반환합니다. 정전 시 최근 수십 밀리초(`wal_writer_delay` 주기)의 커밋이 유실될 수 있으나, Write-Ahead 규칙 자체는 유지되므로 **데이터 파일 손상(Corruption)은 발생하지 않습니다**(반면 `fsync = off`는 크래시 즉시 DB 클러스터 전체가 복구 불능으로 파손되므로 프로덕션 환경에서는 사용을 피해야 합니다).

**실무 선택 기준 및 함정**
* **선택 기준:** 결제·주문·원장 시스템은 예외 없이 기본 동기 내구성(`1` / `synchronous_commit = on`)을 유지하고, 디스크 쓰기 병목은 개별 설정 완화가 아니라 NVMe 도입 및 동시 커넥션의 **Group Commit** 효과나 배치 `INSERT`로 해결합니다.
* **면접·실무 함정:** *"트랜잭션에서 `100만 건`을 한 번에 `UPDATE`하다가 실패해 롤백하면 WAL 덕분에 금방 끝나는가?"*라는 질문에 주의해야 합니다. 크래시 직후 기동 시간만 단축될 뿐, 이미 더티 상태가 된 수많은 페이지와 인덱스를 되돌리는 작업(특히 제자리 덮어쓰기를 수행한 InnoDB에서 Undo Log를 역순으로 따라가며 원래 값을 일일이 복원하는 과정)은 정상 수정 시간보다 오히려 몇 배 더 오래 걸리며 그사이 잠금을 쥐고 전체 서비스를 마비시킬 수 있습니다. 대량 변경은 반드시 수천 건 단위의 소규모 배치 트랜잭션으로 쪼개야 합니다.

---

<a id="slotted-page-and-torn-page-defense"></a>
### `0.6` Slotted Page 물리 레이아웃(헤더↔튜플 역방향 성장 · Line Pointer · Torn Page 방어)

WAL과 Buffer Pool이 `8KB` 또는 `16KB` 단위의 페이지 프레임을 메모리와 디스크 사이에서 안전하게 운반한다면, 이제 그 단일 페이지 내부의 바이트 공간을 어떻게 분할해 가변 길이 행(`VARCHAR`, `JSONB`, 가변 `NULL` 비트맵)을 저장하고 삭제·재배치할 것인가가 문제입니다.

행들을 페이지 앞쪽부터 단순 순차 배열로 빽빽이 채우면 두 가지 난관에 부딪힙니다. 첫째, 행 하나가 삭제되거나 더 긴 문자열로 갱신될 때 생기는 빈틈을 메우려고 뒤쪽 행들을 앞으로 당기면, 그 행들의 바이트 오프셋이 전부 바뀌어 **외부 인덱스 리프가 가리키던 물리 주소까지 연쇄적으로 수정**해야 합니다. 둘째, 빈틈을 그대로 방치하면 페이지 내에 남은 총 바이트는 충분한데도 연속 공간이 부족해 삽입이 실패하는 내부 단편화가 누적됩니다.

현대 RDBMS(PostgreSQL Heap Page, MySQL InnoDB Page 개념 모델 포함)는 이를 **Slotted Page(슬롯 페이지)** 아키텍처로 해결합니다.

1. **고정 헤더 (`Header`):** 페이지 오프셋 `0`에 위치하며 `page_lsn`, 무결성 체크섬(`checksum`), 슬롯 개수(`slot_count`), 슬롯 배열 끝 경계(`lower`), 튜플 데이터 시작 경계(`upper`)를 보관합니다.
2. **Line Pointer 배열 (앞→뒤 방향 성장):** 헤더 바로 뒤에서 시작해 페이지 뒤쪽(`lower` 증가)으로 자랍니다. 각 엔트리(PostgreSQL의 `ItemIdData`)는 실제 튜플이 놓인 페이지 내 `(offset, length, state)`만 기록하는 고정 크기 간접 참조 포인터입니다. **모든 인덱스와 외부 참조는 물리 바이트 오프셋이 아니라 `(page_id, slot_id)` 쌍을 가리킵니다.**
3. **튜플 데이터 영역 (뒤→앞 방향 성장):** 페이지 맨 끝에서 시작해 앞쪽(`upper` 감소)으로 채워집니다. 새 행이 들어오면 `upper - tuple_size` 위치에 튜플 본문을 복사하고, `lower` 끝에는 그 튜플을 가리키는 `LinePointer`를 추가합니다.
4. **페이지 내부 재패킹 (`Compaction`):** 삭제(`Dead`)로 틈이 누적되어 `[lower, upper)` 여유 공간이 부족해지면, 엔진은 **기존 `slot_id` 번호는 그대로 유지한 채** 살아 있는 튜플 본문만 페이지 뒤쪽으로 밀착 이동시키고 해당 `LinePointer`의 `offset` 값만 갱신합니다. 간접 참조 계층 덕분에 외부 B+Tree 인덱스를 단 하나도 건드리지 않고 O(페이지 크기) 메모리 연산만으로 페이지 공간을 되살릴 수 있습니다.
5. **Torn Page 및 Bit Rot 물리 방어:** 디스크 쓰기가 `4KB` 섹터 단위에서 끊길 경우 페이지 앞쪽 절반의 `Header.page_lsn`은 새 LSN을 담고 있지만 뒤쪽 절반은 이전 세대 데이터를 유지하는 Torn Page가 됩니다. 이를 즉각 검출하기 위해 페이지 맨 끝 트레일러에 `trailer_lsn` 사본을 중복 배치하거나 전체 페이지 체크섬(PostgreSQL `data_checksums`의 FNV-1a/CRC32C)을 검증한 뒤, 앞선 `0.0절`의 **Doublewrite Buffer** 또는 **WAL Full Page Image**로 손상된 페이지를 복원합니다.

```cpp
#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <optional>
#include <span>

// 8KB Slotted Page 물리 레이아웃과 Torn Page(부분 페이지 기록) 감지
struct alignas(8) SlottedPage {
    static constexpr std::size_t kPageSize = 8192;

    enum class SlotState : std::uint8_t {
        Free = 0,
        Live = 1,
        Dead = 2
    };

    struct Header {
        std::uint64_t page_lsn{0};     // 마지막 수정 WAL LSN
        std::uint32_t checksum{0};     // 페이지 전체(체크섬 필드 제외) 무결성 검증 값
        std::uint16_t slot_count{0};   // Line Pointer 배열 엔트리 개수
        std::uint16_t lower{0};        // Line Pointer 영역 끝 오프셋 (→ 방향으로 증가)
        std::uint16_t upper{0};        // 튜플 데이터 영역 시작 오프셋 (← 방향으로 감소)
        std::uint16_t flags{0};
    };

    struct LinePointer {
        std::uint16_t offset{0};
        std::uint16_t length{0};
        SlotState state{SlotState::Free};
        std::uint8_t reserved{0};
    };

    // 페이지 맨 끝 8바이트에 LSN 사본을 두어 4KB 섹터 경계 Torn Write를 즉시 판별
    struct Trailer {
        std::uint64_t trailer_lsn{0};
    };

    static constexpr std::size_t kPayloadSize =
        kPageSize - sizeof(Header) - sizeof(Trailer);

    Header header{};
    std::array<std::byte, kPayloadSize> body{};
    Trailer trailer{};

    void init(std::uint64_t initial_lsn) noexcept {
        header = Header{};
        header.page_lsn = initial_lsn;
        header.lower = 0;
        header.upper = static_cast<std::uint16_t>(kPayloadSize);
        trailer.trailer_lsn = initial_lsn;
        body.fill(std::byte{0});
        update_integrity(initial_lsn);
    }

    std::size_t free_space() const noexcept {
        return header.upper >= header.lower ? (header.upper - header.lower) : 0;
    }

    // 가변 길이 튜플 삽입: 앞쪽 LinePointer와 뒤쪽 Tuple 데이터가 서로를 향해 성장
    std::optional<std::uint16_t> insert_tuple(
        std::span<const std::byte> tuple,
        std::uint64_t lsn
    ) noexcept {
        if (tuple.empty() || tuple.size() > kPayloadSize) {
            return std::nullopt;
        }
        // 재사용 가능한 비활성 슬롯이 없으면 새 LinePointer 공간까지 확보 필요
        std::optional<std::uint16_t> reusable_slot;
        for (std::uint16_t i = 0; i < header.slot_count; ++i) {
            if (read_slot(i).state != SlotState::Live) {
                reusable_slot = i;
                break;
            }
        }
        const std::size_t slot_overhead = reusable_slot ? 0 : sizeof(LinePointer);
        if (free_space() < tuple.size() + slot_overhead) {
            return std::nullopt; // 호출자는 compact() 후 재시도하거나 새 페이지를 할당함
        }

        const std::uint16_t slot_id = reusable_slot.value_or(header.slot_count);
        if (!reusable_slot) {
            header.lower = static_cast<std::uint16_t>(header.lower + sizeof(LinePointer));
            ++header.slot_count;
        }
        header.upper = static_cast<std::uint16_t>(header.upper - tuple.size());

        std::memcpy(body.data() + header.upper, tuple.data(), tuple.size());
        write_slot(slot_id, LinePointer{
            header.upper,
            static_cast<std::uint16_t>(tuple.size()),
            SlotState::Live,
            0
        });

        update_integrity(lsn);
        return slot_id;
    }

    bool mark_dead(std::uint16_t slot_id, std::uint64_t lsn) noexcept {
        if (slot_id >= header.slot_count) {
            return false;
        }
        LinePointer lp = read_slot(slot_id);
        if (lp.state != SlotState::Live) {
            return false;
        }
        lp.state = SlotState::Dead;
        lp.length = 0;
        write_slot(slot_id, lp);
        update_integrity(lsn);
        return true;
    }

    // 페이지 내부 단편화 제거: 외부 인덱스가 참조하는 slot_id는 유지한 채 튜플 본문만 재패킹
    void compact(std::uint64_t lsn) noexcept {
        std::array<std::byte, kPayloadSize> scratch{};
        std::uint16_t new_upper = static_cast<std::uint16_t>(kPayloadSize);

        for (std::uint16_t i = 0; i < header.slot_count; ++i) {
            LinePointer lp = read_slot(i);
            if (lp.state != SlotState::Live) {
                lp.offset = 0;
                lp.length = 0;
                write_slot(i, lp);
                continue;
            }
            new_upper = static_cast<std::uint16_t>(new_upper - lp.length);
            std::memcpy(scratch.data() + new_upper, body.data() + lp.offset, lp.length);
            lp.offset = new_upper;
            write_slot(i, lp);
        }

        const std::size_t live_bytes = kPayloadSize - new_upper;
        std::memcpy(body.data() + new_upper, scratch.data() + new_upper, live_bytes);
        std::fill(body.begin() + header.lower, body.begin() + new_upper, std::byte{0});
        header.upper = new_upper;
        update_integrity(lsn);
    }

    bool verify_integrity() const noexcept {
        // 1) 앞쪽 4KB와 뒤쪽 4KB가 서로 다른 LSN으로 찢어진 Torn Page 즉시 감지
        if (header.page_lsn != trailer.trailer_lsn) {
            return false;
        }
        // 2) Bit Rot 및 중간 섹터 손상 감지를 위한 체크섬 검증
        return header.checksum == compute_fnv1a_checksum();
    }

private:
    LinePointer read_slot(std::uint16_t slot_id) const noexcept {
        LinePointer lp{};
        std::memcpy(&lp, body.data() + slot_id * sizeof(LinePointer), sizeof(LinePointer));
        return lp;
    }

    void write_slot(std::uint16_t slot_id, const LinePointer& lp) noexcept {
        std::memcpy(body.data() + slot_id * sizeof(LinePointer), &lp, sizeof(LinePointer));
    }

    void update_integrity(std::uint64_t lsn) noexcept {
        header.page_lsn = lsn;
        trailer.trailer_lsn = lsn;
        header.checksum = compute_fnv1a_checksum();
    }

    std::uint32_t compute_fnv1a_checksum() const noexcept {
        std::uint32_t hash = 2166136261u;
        auto mix = [&hash](const std::byte* ptr, std::size_t len) {
            for (std::size_t i = 0; i < len; ++i) {
                hash ^= static_cast<std::uint32_t>(ptr[i]);
                hash *= 16777619u;
            }
        };
        mix(reinterpret_cast<const std::byte*>(&header.page_lsn), sizeof(header.page_lsn));
        mix(reinterpret_cast<const std::byte*>(&header.slot_count),
            sizeof(Header) - offsetof(Header, slot_count));
        mix(body.data(), body.size());
        mix(reinterpret_cast<const std::byte*>(&trailer), sizeof(trailer));
        return hash;
    }
};

static_assert(sizeof(SlottedPage) == SlottedPage::kPageSize, "Page must stay exactly 8KB");
```

트레이드오프 측면에서, `SlottedPage`의 빈 공간을 `fillfactor = 100`으로 끝까지 채우면 정적 읽기 테이블의 밀도는 높아지지만, `UPDATE`가 빈번한 PostgreSQL 테이블에서는 새 버전 튜플이 같은 페이지에 들어갈 자리가 없어 다른 페이지로 밀려나며 모든 인덱스를 갱신해야 하는 쓰기 증폭이 발생합니다. 또한 단일 튜플 크기가 페이지 임계치(PostgreSQL 기본 약 `2KB`)를 초과하면 본체 페이지에 직접 넣지 않고 별도 **TOAST(The Oversized-Attribute Storage Technique)** 테이블로 압축·분할해 외부 포인터만 슬롯에 남겨 B+Tree·Heap 페이지의 행 밀도를 방어합니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 갱신이 잦은 주문 상태·세션·카운터 테이블에는 `fillfactor`를 `70~85`로 낮춰 페이지당 여유 공간을 미리 비워 두고, PostgreSQL 클러스터 초기화 시점에는 `initdb --data-checksums`(또는 PG 18 기본 활성화)를 반드시 켜 하드웨어 비트 부패와 부분 페이지 손상을 조기에 탐지합니다.
* **면접·실무 함정:** *"페이지 내 `compact()`나 `VACUUM`이 돌면 테이블 파일 크기가 OS 디스크상에서 즉시 줄어드는가?"*라는 질문에 유의해야 합니다. 일반 `VACUUM`과 페이지 단위 `compact()`는 **기존 페이지 내부의 빈틈을 다시 쓸 수 있는 자유 공간(FSM)으로 회수**할 뿐, 파일 끝부분이 연속으로 비지 않는 한 OS에 파일 크기를 반납(`truncate`)하지 않습니다. 물리적 파일 크기를 줄이려면 전체 테이블을 새 파일로 재작성하는 `VACUUM FULL`(배타적 테이블 잠금 발생)이나 무중단 도구인 `pg_repack`을 사용해야 합니다.

---

<a id="btree-vs-lsm-tree"></a>
### `1.2` B+Tree(제자리 갱신·페이지 분할) vs LSM-Tree(MemTable·SSTable·Bloom Filter·Compaction)

WAL과 Buffer Pool, Slotted Page로 페이지 단위 영속성과 가변 튜플 배치를 확보했다면, 다음 과제는 디스크 페이지 위에 레코드를 어떤 물리적 인덱스·저장 구조로 연결해 탐색과 쓰기 성능을 조율할 것인가입니다. 저장소 자료구조 설계에는 **읽기 오버헤드(Read), 갱신·쓰기 오버헤드(Update), 메모리·디스크 공간 오버헤드(Memory/Space)** 세 가지를 동시에 최소화할 수 없다는 물리적 한계(**RUM 추측, RUM Conjecture**)가 작동합니다. 검색 속도를 높이려고 디스크 블록을 항상 정렬된 제자리 구조로 유지하면 쓰기마다 랜덤 I/O와 페이지 쪼개짐이 발생하고, 쓰기 속도를 높이려고 들어오는 순서대로 쌓기만 하면 읽을 때 여러 파일을 뒤져야 합니다.

이 상충을 해결하는 양대 물리 구조가 고정 페이지 기반 **B+Tree**와 추가 전용 **LSM-Tree**입니다.

* **B+Tree (읽기·범위 스캔 중심 RDBMS 표준):**
  이진 탐색 트리와 달리 하나의 노드를 디스크 페이지 크기(`8KB`~`16KB`)에 맞춰 수백 개의 키와 포인터를 밀집시킵니다(**높은 Fan-out**). 덕분에 수억 건의 행이 들어 있어도 트리 높이는 **3~4단계**에 불과하며, 상위 브랜치 노드들은 항상 Buffer Pool 메모리에 상주하므로 실제 디스크 I/O는 마지막 리프 페이지 접근 1회 이내로 수렴합니다.
  1. **리프 전용 데이터와 양방향 연결:** 내부 노드는 오직 길잡이 키만 담고, 모든 실제 데이터 참조는 리프 페이지에만 모여 있으며 리프끼리 양방향 연결 리스트로 이어져 범위 검색(`BETWEEN`, `ORDER BY`) 시 트리 재탐색 없이 수평 순차 스캔이 가능합니다.
  2. **Clustered Index(InnoDB) vs Heap Table(PostgreSQL)의 결정적 차이:**
     * **MySQL InnoDB (Clustered Index):** PK B+Tree의 리프 페이지 자체가 곧 테이블 행 데이터입니다. PK 조회는 추가 이동 없이 한 번에 끝나지만, **보조 인덱스(Secondary Index)의 리프에는 물리 주소 대신 'PK 값'이 저장**됩니다(페이지 분할로 행의 물리 위치가 바뀌어도 보조 인덱스를 수정하지 않기 위함입니다). 따라서 보조 인덱스로 조회 시 `보조 인덱스 트리 탐색 → PK 값 획득 → PK 클러스터드 트리 재탐색`의 2단계 탐색이 일어납니다.
     * **PostgreSQL (Heap Table):** 테이블 행들은 정렬 순서 없는 Heap 파일의 Slotted Page에 쌓이고, PK를 포함한 **모든 인덱스가 행의 물리 페이지·슬롯 좌표(`ctid`)를 직접 가리킵니다**.
  3. **무작위 키 삽입과 페이지 분할(Page Split):** `UUIDv4`처럼 정렬 순서가 없는 키를 InnoDB PK(또는 높은 빈도의 B+Tree 인덱스 키)로 쓰면 이미 꽉 찬 중간 리프 페이지에 끊임없이 끼어들기가 발생해, 페이지를 절반으로 쪼개고 데이터를 이동시키는 **페이지 분할**과 빈 공간 낭비(공간 단편화), Buffer Pool 캐시 미스가 급증합니다.
* **LSM-Tree (Log-Structured Merge-Tree — RocksDB, Cassandra, ScyllaDB 등 쓰기 중심 표준):**
  디스크의 랜덤 덮어쓰기를 사실상 제거하고 모든 변경을 **메모리 정렬 + 디스크 순차 파일 생성**으로 바꾼 구조입니다.
  1. **쓰기 경로 (`WAL → MemTable → SSTable`):** 쓰기·수정·삭제 요청이 들어오면 디스크 WAL에 순차 기록한 직후 메모리 내 정렬 구조(**MemTable**, 주로 SkipList)에만 반영하고 즉시 반환합니다. 삭제조차 기존 파일을 찾아 지우지 않고 **삭제 마커(Tombstone)** 레코드를 추가할 뿐입니다. MemTable이 임계 크기(예: `64MB`)가 되면 읽기 전용으로 동결된 뒤 디스크에 키 순으로 정렬된 불변 파일인 **SSTable(Sorted String Table)**로 한 번에 순차 플러시됩니다.
  2. **Compaction(백그라운드 병합):** 시간이 지나며 디스크에 수십 개의 SSTable 조각이 쌓이면 백그라운드 스레드가 여러 SSTable을 병합 정렬(Merge Sort)해 중복된 옛 버전과 Tombstone을 물리적으로 걸러내고 상위 레벨의 새 SSTable을 만듭니다.
  3. **읽기 경로와 Bloom Filter:** 특정 키의 최신 값을 찾으려면 `MemTable → 최신 L0 SSTable들 → 하위 L1~Ln SSTable` 순으로 여러 파일을 확인해야 하는 읽기 부담이 생깁니다. 이를 방어하기 위해 각 SSTable마다 메모리 상주 확률 자료구조([`cs/algorithms.md`](../algorithms.md))인 **Bloom Filter**를 두어, *"이 SSTable에는 해당 키가 확실히 없음"*이 판정되면 디스크 블록 접근 자체를 건너뜁니다(단, 범위 스캔 시에는 단일 키 존재 여부만 답하는 기본 Bloom Filter가 무력화되어 다수의 SSTable을 동시에 병합 스캔해야 합니다).

| 비교 항목 | B+Tree (PostgreSQL, MySQL InnoDB) | LSM-Tree (RocksDB, Cassandra 등) |
| :--- | :--- | :--- |
| **디스크 쓰기 방식** | 제자리 갱신(In-place) → 랜덤 I/O 및 페이지 분할 발생 | 불변 파일 순차 추가(Append-only) → **고속 순차 쓰기** |
| **읽기·범위 조회** | 단일 경로 탐색 + 리프 연결 리스트 → **점·범위 조회에 매우 유리** | 다중 레벨 SSTable 탐색 필요 (Bloom Filter로 점 조회 보완) |
| **공간 효율** | 페이지 분할로 인한 내부 단편화 (`~20~30%` 여유 공간 잔존) | 불변 블록 압축률이 매우 높음 (단, Compaction 중 일시 공간 배증) |
| **운영 리스크** | 무작위 PK 삽입 시 쓰기 처리량 급락 및 테이블 비대화 | Compaction이 쓰기 속도를 못 따라잡으면 **Write Stall**(쓰기 강제 정지) 및 P99 지연 스파이크 발생 |

```sql
-- [MySQL InnoDB / PostgreSQL] 무작위 UUIDv4 문자열 PK의 이중 재앙 vs 시간순 단조 증가 UUIDv7 바이너리 PK 설계

-- 나쁜 예: 36B 문자열 + 무작위 분포
-- 1) 매 INSERT마다 임의의 중간 리프 페이지를 깨워 Buffer Pool 히트율 붕괴 및 페이지 분할 유발
-- 2) InnoDB에서는 모든 보조 인덱스 리프마다 36B(UTF8MB4면 최대 144B)짜리 거대한 PK가 중복 복사되어 인덱스 크기 폭증
CREATE TABLE orders_bad (
    id CHAR(36) PRIMARY KEY,
    user_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
);
CREATE INDEX idx_orders_bad_user_created ON orders_bad (user_id, created_at);

-- 권장 예 (PostgreSQL 네이티브 uuid 16B / MySQL BINARY(16)):
-- 상위 48비트에 밀리초 타임스탬프가 박힌 UUIDv7을 16B 고정 이진 타입으로 저장
-- 분산 노드에서 DB 조율 없이 전역 고유 ID를 생성하면서도 B+Tree 오른쪽 끝에만 순차 삽입됨
CREATE TABLE orders_good (
    id UUID PRIMARY KEY, -- MySQL InnoDB에서는 BINARY(16) 사용
    user_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX idx_orders_good_user_created ON orders_good (user_id, created_at);
```

트레이드오프 관점에서 B+Tree는 읽기 지연이 예측 가능하고 트랜잭션 행 잠금·범위 스캔에 이상적이지만, 쓰기 증폭(몇 바이트 수정에 `8KB`/`16KB` 페이지 전체 플러시) 때문에 쓰기 집약 워크로드에서 SSD 수명과 IOPS를 빠르게 소모합니다. 반면 LSM-Tree는 쓰기 대역폭과 데이터 압축률에서 크게 앞서지만, 백그라운드 Compaction이 디스크 대역폭과 CPU를 갉아먹을 때 읽기·쓰기 테일 레이턴시(P99)가 튀는 현상을 튜닝해야 합니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 정합성과 복합 조건·범위 조회가 중심인 일반 비즈니스 도메인(유저, 주문, 정산)은 **B+Tree 기반 RDBMS**가 기본입니다. 초당 수십만 건씩 쏟아지는 IoT 센서 시계열, 대규모 메신저 채팅 내역(Discord/메시지 타임라인), 감사 로그 적재처럼 쓰기 비중이 높고 불변 데이터 위주인 워크로드에서 **LSM-Tree 계열 저장소**를 선택합니다.
* **면접·실무 함정 (LSM-Tree를 작업 큐처럼 썼을 때 터지는 Tombstone 장애):** Cassandra나 RocksDB 테이블에 데이터를 넣었다가 곧바로 `DELETE`하는 큐 패턴을 구현하면, 물리적으로 삭제되지 않은 수백만 개의 **Tombstone 마커**가 SSTable에 쌓입니다. 이후 다음 작업을 찾기 위해 앞부분 범위 스캔을 실행하는 순간 엔진이 살아 있는 행 1개를 찾으려고 수십만 개의 Tombstone을 일일이 메모리에 읽고 건너뛰느라 쿼리 타임아웃 장애가 발생합니다.

---

<a id="storage-amplification-tradeoffs"></a>
### `1.8` 3대 증폭(Write · Read · Space Amplification) 정량 비교와 워크로드별 엔진 선택

앞선 `1.2절`의 RUM 추측을 실무 용량 산정과 하드웨어 수명(SSD TBW, IOPS) 계산으로 바꾸려면 **3대 증폭(Amplification)** 지표를 정량적으로 분해해야 합니다.

1. **쓰기 증폭 (Write Amplification, `WA`):**
   `WA = 디스크에 실제 기록된 총 바이트 / 애플리케이션이 논리적으로 변경한 바이트`로 정의합니다.
   * **B+Tree:** `100B`짜리 컬럼 1개를 고쳐도 `8KB` 또는 `16KB` 페이지 전체를 플러시하므로 단일 페이지 기준 `WA`가 이미 `80x~160x`에 달합니다. 여기에 WAL 기록(PostgreSQL `full_page_writes` 시 체크포인트 직후 첫 수정마다 `+8KB` 추가), InnoDB Doublewrite Buffer(`+16KB` 이중 기록), 그리고 갱신된 보조 인덱스 페이지 수만큼 배수가 곱해집니다.
   * **LSM-Tree (Leveled vs Size-Tiered Compaction):** 레벨 간 크기 비율 `T = 10`인 RocksDB 기본 **Leveled Compaction**에서는 새 데이터가 `L0 → L1 → ... → Ln`으로 내려가며 매 레벨의 기존 파일과 병합 재기록되므로, 레벨 수 `L`에 대해 대략 `WA ≈ O(T · L)` (`~10x~30x`)가 발생합니다. 반대로 유사한 크기의 SSTable끼리만 모아서 1회 병합하는 **Size-Tiered Compaction(STCS)**은 각 레코드가 레벨당 1번씩만 다시 쓰여 `WA ≈ O(L)` (`~4x~10x`)로 낮아집니다. 무엇보다 LSM-Tree의 쓰기는 모두 **대용량 순차 블록 쓰기**이므로 SSD 내부 FTL(Flash Translation Layer)의 가비지 컬렉션 증폭까지 줄여줍니다.
2. **읽기 증폭 (Read Amplification, `RA`):**
   `RA = 논리적 1건(또는 1범위) 조회를 위해 탐색·검사해야 하는 물리 페이지/파일 수`입니다.
   * **B+Tree:** Fan-out `F ≈ 500`인 4단계 트리에서 상위 3계층이 Buffer Pool에 상주하면, 점 조회 `RA`는 **1회(리프 페이지 1개)**이며 범위 조회는 연결된 리프 수에 비례하는 최소 I/O로 끝납니다(단, Heap Table에서 비커버링 보조 인덱스 조회 시 `인덱스 리프 1회 + Heap 페이지 1회` 발생).
   * **LSM-Tree:** 점 조회 시 키 범위가 서로 겹치는 모든 `L0` SSTable과 `L1~Ln` 각 레벨 1개씩을 확인해야 합니다. 키당 `~10 bits` 메모리를 쓰는 **Bloom Filter**가 약 `1%`의 위양성률(FPR)로 불필요한 SSTable 디스크 접근을 걸러주지만, **범위 조회(`BETWEEN`)에서는 Bloom Filter가 동작하지 않아** 모든 겹치는 `L0` 및 하위 레벨 파일의 블록 인덱스를 동시에 열어 병합해야 하므로 `RA`가 크게 상승합니다.
3. **공간 증폭 (Space Amplification, `SA`):**
   `SA = 스토리지 엔진이 디스크에 점유한 총 바이트 / 유효 논리 데이터 크기`입니다.
   * **B+Tree:** 페이지 분할이 누적된 평균 페이지 채움률은 약 `69%`(`ln 2`) 수준으로 수렴해 `SA ≈ 1.4x~2.0x`의 내부 단편화가 남습니다.
   * **LSM-Tree (Leveled vs Size-Tiered):** Leveled Compaction은 전체 데이터의 약 `90%`가 최하위 `Ln` 레벨에 단일 최신본으로 압축 저장되므로 `SA ≈ 1.11x`로 디스크 공간 효율이 매우 높습니다. 반면 Size-Tiered Compaction은 가장 큰 SSTable 2~4개를 한꺼번에 병합하는 순간 **구버전과 병합 결과본이 디스크에 동시에 공존**해야 하므로 최소 `50%`의 여유 공간(`SA ≈ 2.0x` 이상)을 항상 비워 두어야 합니다.

| 스토리지 엔진 계열 | Write Amplification (`WA`) | Read Amplification (`RA`, 점 / 범위) | Space Amplification (`SA`) | P99 테일 지연 주원인 | 최적 워크로드 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **B+Tree** *(PostgreSQL · InnoDB)* | **높음** (랜덤 페이지 덮어쓰기 + WAL/FPI + 인덱스 수) | **매우 낮음** (`~1~2` 페이지 / 순차 리프 스캔) | **중간** (`~1.3x~2.0x`, 페이지 분할 단편화) | Checkpoint I/O 폭주, 페이지 분할 Latch 경합 | 일반 OLTP, 복합 범위 조회, 빈번한 단건 갱신 |
| **LSM-Tree (Leveled)** *(RocksDB · Pebble)* | **중간** (`O(T · L)`, 단 순차 I/O) | **낮음~중간** (Bloom Filter로 점 보완 / 범위 시 다중 파일 병합) | **매우 낮음** (`~1.1x`, 블록 압축 + 단일 `Ln` 집중) | `L0` 파일 적체 시 **Write Stall** 및 Compaction CPU 점유 | SSD 공간 비용 절감 + 점 조회·쓰기 균형 K/V |
| **LSM-Tree (Size-Tiered)** *(Cassandra STCS)* | **낮음** (`O(L)`, 순차 I/O) | **높음** (중복 버전 SSTable 다수 스캔) | **높음** (대형 Compaction 시 **`2.0x` 여유 디스크 필수**) | 대형 Compaction 중 디스크 대역폭 포화 | 시계열·로그 등 append 위주 초고속 적재 |

```sql
-- [PostgreSQL] B+Tree 스토리지 엔진의 쓰기 증폭(WA) · 공간 증폭(SA) 실측 진단 쿼리
-- 1) 테이블 vs 인덱스 물리 크기 비율(Space Amplification) 및 HOT 업데이트 비율 확인
--    HOT(Heap-Only Tuple) 비율이 낮을수록 UPDATE마다 모든 B+Tree 인덱스에 쓰기 증폭 발생
SELECT relname AS table_name,
       pg_size_pretty(pg_relation_size(relid)) AS heap_size,
       pg_size_pretty(pg_indexes_size(relid)) AS total_index_size,
       pg_size_pretty(pg_total_relation_size(relid)) AS total_bytes,
       n_tup_upd AS total_updates,
       n_tup_hot_upd AS hot_updates,
       ROUND(100.0 * n_tup_hot_upd / NULLIF(n_tup_upd, 0), 2) AS hot_update_pct,
       n_live_tup,
       n_dead_tup
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(relid) DESC
LIMIT 10;

-- 2) WAL 생성량과 Checkpoint FPI(Full Page Image)로 인한 쓰기 증폭 관측 (PostgreSQL 14+)
--    wal_fpi 비중이 과도하게 높다면 checkpoint_timeout 이 너무 짧거나 랜덤 페이지 수정이 잦은 신호
SELECT wal_records,
       wal_fpi,
       pg_size_pretty(wal_bytes) AS total_wal_generated,
       ROUND(100.0 * wal_fpi / NULLIF(wal_records, 0), 2) AS fpi_ratio_pct
FROM pg_stat_wal;
```

트레이드오프 관점에서 B+Tree 기반 RDBMS를 쓰면서 `WA`를 줄이려면 불필요한 보조 인덱스를 과감히 정리하고, PostgreSQL에서는 `fillfactor`를 낮춰 HOT 업데이트 비율(`hot_update_pct`)을 높이며 `checkpoint_timeout`을 15~30분 수준으로 늘려 `wal_fpi` 빈도를 억제해야 합니다. 반대로 LSM-Tree를 도입할 때는 쓰기 폭주가 들어올 때 `L0` SSTable 개수가 임계치(예: RocksDB `level0_stop_writes_trigger`)를 넘겨 전체 애플리케이션 쓰기가 수 초간 얼어붙는 **Write Stall**을 막기 위해 전용 Compaction 스레드 수와 I/O 대역폭 상한(`rate_limiter`)을 분리 할당해야 합니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 읽기·범위 조회 비율이 `30%` 이상이거나 복잡한 트랜잭션·조인이 필요하면 **B+Tree**를 기본 선택합니다. 반대로 쓰기 비율이 `80%` 이상이거나 1TB당 SSD 비용과 압축률이 최우선인 시계열·로그·임베딩 메타 스토어에서는 **Leveled/FIFO LSM-Tree**를 선택합니다.
* **면접·실무 함정:** *"LSM-Tree의 Size-Tiered Compaction은 디스크 사용률이 80%여도 정상 작동하는가?"*라는 질문에 주의해야 합니다. 전체 크기의 절반에 가까운 대형 SSTable 병합이 시작되면 일시적으로 `SA = 2.0x`에 가까운 추가 공간이 필요해지므로, **디스크 사용률이 `50~60%`를 넘기는 순간 Compaction이 영구 실패하고 디스크가 가득 차 클러스터가 정지**할 수 있습니다.

---

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **WAL과 Buffer Pool** | `page_lsn` Write-Ahead 규칙, Steal/No-Force 정책, Group Commit 일괄 `fsync`, Doublewrite/`full_page_writes` | OS 캐시 위임 시 Steal·Torn Page 손상, 대량 `UPDATE` 롤백 시 Undo 역추적 지연 및 잠금 장기화 | 동기 내구성(`1`/`on`) 유지, 대량 변경은 수천 건 단위 배치 트랜잭션 분할, Clock-Sweep 스캔 오염 방어 |
| **Slotted Page** | 헤더(`lower`)↔튜플(`upper`) 역방향 성장, Line Pointer(`slot_id`) 간접 참조로 외부 인덱스 수정 없이 `compact()` 수행 | `fillfactor=100` 갱신 시 HOT 실패 및 인덱스 쓰기 증폭, `VACUUM` 후 파일 크기 미감소 오해, `4KB` Torn Page | `fillfactor=70~85` 조정, `data_checksums` + `trailer_lsn`/Doublewrite 검증, 물리 축소는 `pg_repack` 활용 |
| **B+Tree vs LSM-Tree** | B+Tree는 고 Fan-out·양방향 리프 연결, LSM-Tree는 `WAL→MemTable→SSTable` 순차 추가 + Bloom Filter | 무작위 `UUIDv4` PK로 페이지 분할 폭증, LSM-Tree 작업 큐 삭제 시 Tombstone 누적으로 스캔 타임아웃 | RDBMS PK는 단조 증가(`UUIDv7`), 큐 패턴에 LSM-Tree 사용 회피 |
| **3대 증폭 (`WA·RA·SA`)** | RUM 추측에 따른 트레이드오프; B+Tree(높은 `WA`/낮은 `RA`), Leveled LSM(`O(T·L)` `WA`/낮은 `SA`), STCS(낮은 `WA`/`2x` `SA`) | STCS 디스크 50% 이상 적재 시 Compaction 불가 정지, `L0` 적체 Write Stall, `checkpoint_timeout` 과소로 FPI 폭증 | PostgreSQL `pg_stat_wal` FPI·HOT 비율 모니터링, LSM-Tree Compaction 대역폭 격리 및 여유 디스크 50% 확보 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 왜 데이터베이스 엔진은 커널의 OS Page Cache나 `mmap`에 영속성과 페이지 관리를 그대로 맡기지 않나요?**
>   **A.** 커널은 트랜잭션 커밋 순서와 `page_lsn` 불변식을 몰라 미커밋 더티 페이지를 먼저 디스크에 내려쓰는 Steal 손상과 `4KB` 경계 Torn Page를 유발하며, 풀 테이블 스캔 시 핫 인덱스 페이지가 캐시에서 밀려나는 현상을 제어할 수 없기 때문입니다.
> * **Q. Slotted Page에서 튜플을 압축·재배치(`compact`)해도 외부 B+Tree 인덱스를 수정할 필요가 없는 이유는 무엇인가요?**
>   **A.** 외부 인덱스가 튜플의 물리 바이트 오프셋이 아니라 페이지 앞쪽 Line Pointer 배열의 고정 슬롯 번호(`slot_id`)만 참조하므로, 페이지 내부 이동 후 슬롯 엔트리의 `offset` 값만 갱신하면 외부 참조가 유지되기 때문입니다.
> * **Q. LSM-Tree는 순차 쓰기 때문에 `Write Amplification`이 항상 1배에 가깝다고 볼 수 있나요?**
>   **A.** 아니요, 최초 적재는 순차 쓰기이지만 백그라운드 Leveled Compaction이 `T=10` 비율로 하위 레벨 SSTable을 반복 병합·재기록하므로 실제 디스크 기록량은 `10~30배`의 쓰기 증폭을 발생시킵니다.

---

## 구획 2. MVCC 2종 구현, 격리 수준 4단계, Record/Gap/Next-Key Lock, CBO (`2.4 → 4.8`)

<a id="mvcc-undo-vs-append-vacuum"></a>
### `2.4` [Bridge 1] MVCC 두 가지 물리 구현(Undo Log 체인 vs Append-only 버저닝과 `VACUUM` Bloat)

구획 1(`0.0 → 1.8절`)이 Slotted Page·B+Tree·LSM-Tree가 디스크 위에 데이터를 물리적으로 기록하고 복구하는 바닥 원리를 다뤘고, [`web/nodejs-nestjs.md`](../../web/nodejs-nestjs.md) §6.2와 §7.1~7.2가 커넥션 풀·커서 페이지네이션과 애플리케이션 트랜잭션 경계·비관적 잠금(`FOR UPDATE`) 패턴을 다뤘다면, 이 구획(`2.4 → 4.8절`)에서는 그 아래에서 읽기·쓰기 경합을 조율하는 MVCC 두 갈래 아키텍처, 격리 수준별 정합성 파괴 시나리오, 인덱스 기반 잠금 함정, 물리 조인 및 비용 기반 옵티마이저를 파헤칩니다.

고전적인 2단계 잠금(Strict 2PL)만 쓰면 데이터를 읽는 트랜잭션도 공유 락(S Lock)을 걸어야 하므로, 누군가 행을 수정 중(X Lock)이면 단순 조회 쿼리들이 줄줄이 대기하고 반대로 긴 통계 조회가 돌아가는 동안에는 해당 행의 수정이 전면 차단됩니다. 현대 OLTP 데이터베이스는 **"잠금 없는 일반 읽기(`SELECT`)는 쓰기를 막지 않고, 쓰기도 일반 읽기를 막지 않는다"**는 목표를 달성해야 합니다.

**MVCC(Multi-Version Concurrency Control)**는 행을 수정할 때 기존 값을 즉시 지우지 않고 **버전 이력을 유지**한 채, 각 트랜잭션에게 시점에 맞는 **스냅샷(Read View — 생성 당시 활성 트랜잭션 ID 목록과 상·하한선)**을 부여해 자신이 볼 자격이 있는 버전만 골라 읽게 만듭니다. 단, 이를 물리적으로 구현하는 방식은 양대 오픈소스 RDBMS가 정반대입니다.

| 비교 축 | MySQL InnoDB (제자리 덮어쓰기 + Undo Log) | PostgreSQL (추가 전용 힙 튜플 + VACUUM) |
| :--- | :--- | :--- |
| **최신·과거 버전 위치** | 인덱스 리프 페이지에 **최신 버전 1개만 유지**, 과거 버전은 별도 **Undo Log** 세그먼트에 체인으로 연결 | 기존 튜플을 수정하지 않고 **테이블 Heap 페이지에 새 버전 튜플을 추가 삽입** (과거·최신 모두 본체에 공존) |
| **버전 추적 메타데이터** | 행마다 숨은 컬럼 `DB_TRX_ID`(최종 수정자)와 `DB_ROLL_PTR`(이전 Undo 레코드 포인터) 보유 | 튜플 헤더에 `xmin`(생성 트랜잭션 ID), `xmax`(삭제·대체 트랜잭션 ID), `ctid`(다음 버전 위치) 보유 |
| **`UPDATE` 시 인덱스 비용** | 인덱스 컬럼 값 자체가 안 바뀌면 **보조 인덱스 수정 불필요** | 물리 위치(`ctid`)가 바뀌므로 같은 페이지 내 여유 공간이 없어 **HOT(Heap-Only Tuple)** 최적화가 깨지면 **모든 인덱스에 새 엔트리 추가 기록(쓰기 증폭)** |
| **`ROLLBACK` 비용** | Undo Log를 역순으로 읽으며 본체 페이지를 원래대로 되돌려야 해 **대량 변경 롤백이 매우 느림** | 트랜잭션 상태 비트만 `Aborted`로 기록하면 끝(**즉시 `O(1)` 완료**), 남겨진 죽은 튜플은 사후 정리 |
| **가비지 컬렉션 방식** | 더 이상 어떤 활성 Read View도 참조하지 않는 Undo Log를 **Purge 스레드**가 백그라운드 제거 | 죽은 튜플(Dead Tuple)이 테이블·인덱스 본체에 그대로 남으므로 **Autovacuum**이 주기적으로 스캔해 빈 공간으로 재활용 표시 |

두 구조 모두 공통의 치명적 아킬레스건을 가집니다. 바로 **장기 실행 트랜잭션(Long-running / Idle in Transaction)**입니다.
오전 10시에 시작된 트랜잭션 A가 커밋도 롤백도 하지 않은 채 열려 있으면, DB 엔진은 트랜잭션 A가 언제든 오전 10시 시점의 스냅샷을 다시 조회할 가능성에 대비해 **10시 이후 다른 수백만 트랜잭션이 수정·삭제하며 남긴 과거 버전들을 단 하나도 청소(Purge / Vacuum)하지 못합니다.**
* **InnoDB에서의 증상:** Undo Log 미정리 건수인 **History List Length**가 수백만으로 치솟고, 최신 행에서 오래된 스냅샷 버전을 찾기 위해 긴 포인터 체인을 거슬러 올라가느라 조회 CPU가 급증합니다.
* **PostgreSQL에서의 증상:** Autovacuum이 돌아도 Dead Tuple을 지우지 못해 실제 유효 데이터는 `1GB`인데 물리 테이블 파일 크기가 `50GB`로 부풀어 오르는 **Table Bloat(테이블 팽창)**가 발생해 캐시 효율이 크게 저하됩니다. 더 극단적으로는 `32bit` 순환 정수인 트랜잭션 ID(`xid`, 약 21억 개 가시성 창) 동결 작업(Freeze)이 막혀 데이터 증발을 막기 위해 DB 전체가 쓰기 거부 비상 정지(**Transaction ID Wraparound Shutdown**)에 이릅니다.

```sql
-- [PostgreSQL] MVCC 가비지 컬렉션(Autovacuum)을 가로막고 있는 장기·유휴 트랜잭션 색출 및 방어 설정

-- 1. 1분 이상 열린 채 스냅샷 하한선(backend_xmin)을 붙잡고 있는 위험 세션 조회
SELECT pid,
       usename,
       state,
       now() - xact_start AS xact_duration,
       backend_xmin,
       left(query, 80) AS last_query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
  AND now() - xact_start >= interval '1 minute'
ORDER BY xact_start ASC;

-- 2. 애플리케이션 버그로 트랜잭션을 연 채 멈춘 세션('idle in transaction')을 DB가 자동 강제 종료하도록 방어선 설정
SET idle_in_transaction_session_timeout = '15s';
```

트레이드오프 측면에서 InnoDB의 Undo 체인 구조는 빈번한 비인덱스 컬럼 `UPDATE`(예: 조회수·상태 변경)에서 쓰기 증폭과 테이블 팽창이 적어 안정적이지만 긴 롤백과 깊은 과거 스냅샷 역추적에 약합니다. PostgreSQL의 다중 튜플 구조는 롤백이 즉각적이고 스냅샷 시점 조회에 별도 재조립 비용이 들지 않지만, 잦은 `UPDATE` 워크로드에서는 페이지 여유 공간(`fillfactor`, 예: `80~90`으로 낮춰 HOT 업데이트 유도)과 Autovacuum 공격성 튜닝이 필수적으로 뒤따릅니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 초당 수만 건씩 특정 행의 상태값만 덮어쓰는 워크로드를 PostgreSQL에서 돌릴 때는 업데이트 대상 컬럼에 불필요한 인덱스를 걸지 말아야 **HOT(Heap-Only Tuple)** 최적화가 발동해 인덱스 쓰기 증폭을 피할 수 있습니다.
* **면접·실무 함정 ([`web/nodejs-nestjs.md`](../../web/nodejs-nestjs.md) §7.2의 스토리지 레벨 근거):** *"왜 DB 트랜잭션을 시작한 상태에서 외부 결제 API나 LLM 응답을 `await`하면 안 되는가?"*에 대한 대답은 단순히 커넥션 풀 슬롯 1개를 오래 점유하기 때문만이 아닙니다. 외부 API가 30초 지연되는 동안 해당 세션이 열린 Read View를 쥐고 있어 **DB 전체의 Undo Purge / Autovacuum 기준선이 동결**되고 동시 다발로 겹치면 스토리지 엔진 전체의 읽기 성능까지 동반 추락하기 때문입니다.

---

<a id="isolation-levels-and-anomalies"></a>
### `3.0` 격리 수준 4단계와 이상현상 해부(Lost Update · Write Skew · SSI 직렬화 충돌 감지)

교과서와 기술 면접 단골 표는 3가지 고전 이상현상(Dirty Read, Non-Repeatable Read, Phantom Read)만으로 4단계 격리 수준을 설명합니다. 그러나 현대 엔진들은 락 대신 `2.4절`의 MVCC 스냅샷을 쓰기 때문에 표준 표와 실제 동작이 다르며, 무엇보다 실무 정산·예약·재고 시스템에서 가장 빈번히 터지는 **갱신 손실(Lost Update)**과 **쓰기 편향(Write Skew)**은 고전 3대 현상 목록에 아예 빠져 있어 ANSI SQL 표준 표만 외워서는 실무 금전 사고를 막지 못합니다.

먼저 `Read Committed(RC)`와 `Repeatable Read(RR)`의 MVCC 내부 차이는 스냅샷 타이밍의 차이로 요약됩니다.
* **Read Committed:** 트랜잭션 안에서도 **개별 SQL 문장이 실행될 때마다 매번 새로운 Read View 스냅샷**을 찍습니다(따라서 그사이 남이 커밋한 변경분이 다음 `SELECT`에 즉시 보입니다).
* **Repeatable Read:** 트랜잭션 내 **첫 번째 `SELECT`가 실행되는 순간 찍은 단일 Read View 스냅샷을 트랜잭션이 끝날 때까지 재사용**합니다.

여기에 각 엔진의 잠금 읽기·충돌 판정 규칙이 결합되면서 실제 방어 범위가 갈립니다.

| 격리 수준 | Dirty Read | Non-Repeatable Read | Phantom Read | **Lost Update** (`SELECT` 후 앱 계산 `UPDATE`) | **Write Skew** (교차 읽기 후 서로 다른 행 수정) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Read Uncommitted** | 발생 (PG는 구조상 차단) | 발생 | 발생 | 발생 | 발생 |
| **Read Committed** *(PG 기본)* | 차단 | 발생 | 발생 | **발생** | **발생** |
| **Repeatable Read** *(InnoDB 기본)* | 차단 | 차단 | 스냅샷 읽기는 차단 *(단, 잠금 읽기 혼용 시 발생)* | **InnoDB: 발생** / **PG: 자동 감지·에러 차단** | **양쪽 모두 발생** |
| **Serializable** | 차단 | 차단 | 차단 | 차단 | **차단** |

실무와 심층 면접에서 반드시 구분해야 할 세 가지 핵심 지점은 다음과 같습니다.

1. **InnoDB `Repeatable Read`의 두 얼굴 (Snapshot Read vs Current Read)과 Lost Update 함정:**
   * 일반 `SELECT`는 스냅샷을 읽지만, `UPDATE`, `DELETE`, `SELECT ... FOR UPDATE`는 스냅샷을 무시하고 디스크·메모리의 가장 최신 커밋 버전을 읽고 잠그는 **Current Read**로 작동합니다. 따라서 트랜잭션 T1이 빈 범위를 일반 `SELECT`한 뒤 T2가 새 행을 `INSERT` 및 커밋하고, T1이 그 범위에 `UPDATE`를 날리면 갑자기 T2가 넣은 유령 행까지 함께 수정되어 다음 조회부터 나타나는 Phantom 현상이 발생합니다.
   * **치명적 함정:** InnoDB 기본값이 `Repeatable Read`라고 안심하고 애플리케이션에서 `잔액 조회(일반 SELECT: 10,000원) → JS 코드에서 -3,000 계산 → UPDATE SET balance = 7000`을 두 요청이 동시에 실행하면, 에러 없이 나중 커밋이 앞선 차감을 조용히 덮어쓰는 **Lost Update**가 그대로 발생합니다(반면 PostgreSQL의 `Repeatable Read`는 `UPDATE` 대상 행이 내 스냅샷 이후 타 트랜잭션에 의해 이미 수정되었음을 감지하면 **First-Committer-Wins** 규칙에 따라 두 번째 트랜잭션을 `40001` 에러로 즉시 중단시켜 덮어쓰기를 막아줍니다).
2. **Write Skew (쓰기 편향) — `Repeatable Read`조차 뚫리는 정합성 파괴:**
   Lost Update가 **같은 행**을 동시에 덮어쓰는 문제라면, Write Skew는 두 트랜잭션이 **동일한 전제 조건 집합을 읽은 뒤 서로 겹치지 않는 다른 행을 각각 수정**하여 비즈니스 불변식을 깨뜨리는 현상입니다. 수정하는 대상 행이 서로 다르므로 행 단위 충돌 감지가 전혀 작동하지 않습니다.
3. **Serializable의 두 가지 구현 방식:**
   * **MySQL InnoDB (잠금 확장):** 일반 `SELECT`조차 암묵적으로 공유 Next-Key Lock(`LOCK IN SHARE MODE`)으로 변환해 버립니다. 읽기와 쓰기가 다시 서로를 블로킹하여 동시 처리량이 크게 하락합니다.
   * **PostgreSQL SSI (Serializable Snapshot Isolation):** 읽기를 블로킹하지 않는 MVCC의 장점을 그대로 유지한 채, 메모리에서 트랜잭션 간 **읽기-쓰기 역의존성(`rw-antidependency`: T1이 읽은 조건 집합을 T2가 사후 수정함) 고리**가 양방향으로 형성되는지 추적(`SIRead` 조건 표식)하고, 정합성이 깨질 위험이 감지될 때만 한쪽 커밋을 `serialization_failure`로 롤백시킵니다.

```sql
-- [Write Skew 재현 및 해법] 불변식: "교대 근무조(shift_id = 100)에는 최소 1명의 당직 의사가 남아 있어야 한다"
-- 초기 상태: 의사 A(id=1, on_call=true), 의사 B(id=2, on_call=true) -> 총 2명 대기 중

-- [재현: PostgreSQL / InnoDB 모두 REPEATABLE READ 격리 수준에서도 방어 실패!]
-- 세션 1 (의사 A 당직 해제 요청)                  | 세션 2 (의사 B 당직 해제 요청)
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ; | BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;
SELECT count(*) FROM doctors                       | SELECT count(*) FROM doctors
 WHERE shift_id = 100 AND on_call = true;          |  WHERE shift_id = 100 AND on_call = true;
-- 결과: 2 (1명 이상 남으므로 통과 판정)             | -- 결과: 2 (스냅샷 격리이므로 역시 2로 통과 판정)
                                                   |
UPDATE doctors SET on_call = false WHERE id = 1;   | UPDATE doctors SET on_call = false WHERE id = 2;
-- id=1 행만 수정                                   | -- id=2 행만 수정 (서로 다른 행이므로 락 충돌 없음!)
COMMIT; -- 성공                                    | COMMIT; -- 성공! -> 최종 당직자 0명 (불변식 파괴)

-- [해법 1: 비관적 잠금으로 충돌 실체화(Materializing Conflict) — Read Committed에서도 안전]
-- 판단 근거가 되는 후보 행 전체(또는 상위 shifts(id=100) 부모 행)에 명시적 배타 락을 걸어 직렬화
BEGIN;
SELECT id FROM doctors WHERE shift_id = 100 AND on_call = true FOR UPDATE;
-- 애플리케이션에서 반환된 행 개수가 2 이상일 때만 본인 행 UPDATE 후 COMMIT

-- [해법 2: PostgreSQL SSI (SERIALIZABLE) + 애플리케이션 40001 에러 재시도 루프]
-- 락 대기 없이 진행하되, 두 번째 COMMIT 시점에 SSI 엔진이 양방향 rw-의존성 사이클을 감지해 즉시 롤백시킴
```

트레이드오프 관점에서 격리 수준을 높일수록 애플리케이션 개발자가 신경 써야 할 경쟁 상태 예외는 줄어들지만, InnoDB에서는 잠금 범위 확대에 따른 대기·데드락이 늘어나고 PostgreSQL(`Repeatable Read` / `Serializable`)에서는 충돌 시 DB가 트랜잭션을 에러로 튕겨내므로 **애플리케이션 계층에 트랜잭션 전체 재시도(Retry) 래퍼를 반드시 구현**해야 하는 구조적 비용이 발생합니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 일반적인 웹 백엔드 표준은 기본 격리 수준(`Read Committed` 또는 `Repeatable Read`)을 유지하되, 단일 행 증감·차감은 **원자적 조건부 `UPDATE` (`SET stock = stock - 1 WHERE id = ? AND stock >= 1`)** 또는 **낙관적 버전 비교(`WHERE version = ?`)**로 처리하고, 다중 행 불변식 검증(예약 중복 방지, 당직·한도 합산)만 **`SELECT ... FOR UPDATE`(상위 기준 행 잠금)나 고유 제약 조건(`UNIQUE` / PG `EXCLUDE` 제약)**으로 방어하는 하이브리드 패턴이 성능과 안전성 면에서 가장 실용적입니다.
* **면접·실무 함정:** `SERIALIZABLE`이나 낙관적 락 재시도 로직을 짤 때 실패한 쿼리 한 줄만 재실행하면 안 됩니다. 이미 오래된 스냅샷이나 깨진 전제 위에서 계산된 값들이 오염되어 있으므로 반드시 **`BEGIN`부터 비즈니스 검증 로직 전체를 새 트랜잭션으로 다시 실행**해야 합니다.

---

<a id="record-gap-and-next-key-locks"></a>
### `3.6` DB 락 계층과 인덱스 종속성(Record · Gap · Next-Key Lock, 무인덱스 전범위 잠금 장애)

개발자는 `WHERE status = 'PENDING' FOR UPDATE`가 조건에 맞는 행 몇 개만 정밀하게 잠글 것이라 기대합니다. 그러나 RDBMS의 행 수준 잠금은 물리적인 테이블 행이 아니라 **쿼리가 경유한 인덱스 엔트리와 그 주변 간격**에 걸립니다. 인덱스 설계와 격리 수준을 모른 채 비관적 락을 쓰면 행을 잠근 줄 알았는데 테이블 전체가 잠겨 멈추거나, 존재하지도 않는 키에 동시 접근하다가 즉각 데드락이 터집니다.

엔진의 잠금 계층과 인덱스 종속성을 이해하려면 Latch와 Lock, Intention Lock, 그리고 InnoDB의 3종 인덱스 잠금을 구분해야 합니다.

* **메모리 Latch vs 트랜잭션 Lock:**
  엔진 내부 문서를 읽거나 대기 이벤트를 분석할 때 두 용어를 혼동하면 안 됩니다. **Latch**(Mutex/RW-Latch)는 Buffer Pool의 메모리 페이지나 B+Tree 포인터가 동시에 수정되어 깨지지 않도록 수 마이크로초 동안만 잡았다 놓는 내부 스레드 동기화 장치이며, **Lock**은 SQL 트랜잭션 간 데이터 정합성을 위해 커밋·롤백 시점까지 길게 유지되고 대기 그래프(데드락 감지기)의 추적을 받는 논리적 잠금입니다.
* **다중 입도 잠금과 Intention Lock (`IS` / `IX`):**
  트랜잭션 A가 1억 건짜리 테이블의 단 1개 행에 배타 락(`X`)을 잡고 있을 때, 트랜잭션 B가 `ALTER TABLE`이나 테이블 전체 잠금을 요청했다고 가정해 봅시다. 테이블 전체 락이 가능한지 확인하려고 1억 개 행을 일일이 뒤질 수는 없습니다. 따라서 행에 `S`나 `X` 락을 걸려는 트랜잭션은 **먼저 상위 테이블 노드에 '하위 어딘가에 락을 걸 예정'이라는 표시인 Intention Shared(`IS`) 또는 Intention Exclusive(`IX`) 락을 획득**합니다. `IS`와 `IX`끼리는 서로 전혀 블로킹하지 않으며 오직 테이블 레벨 전체 잠금(`S`, `X`)과만 충돌 판정을 수행해 `O(1)` 검사를 가능케 합니다.
* **MySQL InnoDB의 인덱스 기반 잠금 3종 (`Repeatable Read` 기본 기준):**
  InnoDB는 Phantom Read를 막기 위해 레코드 자체뿐 아니라 레코드 앞쪽의 빈틈까지 잠급니다(테이블에 인덱스 키 `10`, `20` 두 건이 존재하는 상황을 가정합니다).
  1. **Record Lock:** 인덱스 레코드(`10` 또는 `20`) 자체만 정확히 잠급니다. **고유 인덱스(`PRIMARY KEY` 또는 `UNIQUE`)를 동등 조건(`=`)으로 조회해 실제 존재하는 행 1건을 찾았을 때**는 아래 Next-Key Lock이 이 Record Lock 단독으로 경량화(강등)됩니다.
  2. **Gap Lock:** 인덱스 레코드 사이의 열린 빈 구간인 `(-∞, 10)`, `(10, 20)`, `(20, +∞)`를 잠가 다른 트랜잭션이 그 틈새에 새 행을 **`INSERT`(Insert Intention Lock 요구)하는 것만 차단**합니다.
     * **결정적 성질:** **Gap Lock끼리는 공유·배타 구분 없이 서로 충돌 없이 호환됩니다.** 즉 트랜잭션 T1과 T2가 동시에 `(10, 20)` 구간에 배타적 Gap Lock을 요청해도 둘 다 대기 없이 획득에 성공합니다(둘 다 '남이 이 구간에 넣지 못하게 막겠다'는 공동의 방어 목적만 가지기 때문입니다).
  3. **Next-Key Lock (`Record Lock + 앞쪽 Gap Lock`):** InnoDB의 기본 잠금 단위로 반열린 구간 `(-∞, 10]`, `(10, 20]`을 잠급니다. 비고유 보조 인덱스 조회나 범위 조건, 또는 **고유 인덱스라도 존재하지 않는 값을 조회했을 때** 발동합니다.

이 구조에서 실무 백엔드를 마비시키는 두 가지 대표 장애가 파생됩니다.
1. **비인덱스 조건 잠금 = 사실상 테이블 전체 잠금:** `WHERE` 절 컬럼에 적절한 인덱스가 없어 옵티마이저가 Full Table Scan(클러스터드 인덱스 전체 스캔)을 택하면, InnoDB(`Repeatable Read`)는 스캔하며 지나간 **모든 행과 모든 Gap에 Next-Key Lock**을 걸어버려 테이블 전체의 수정·삽입이 정지합니다.
2. **존재 확인 후 삽입(`SELECT FOR UPDATE` → `INSERT`) 데드락:** 두 요청이 아직 DB에 없는 주문·멱등 키(`id = 15`)를 먼저 `SELECT ... FOR UPDATE`로 조회하면 **둘 다 `(10, 20)` 구간에 Gap Lock을 동시에 획득**합니다. 직후 두 요청이 모두 `'없으니 넣자'`며 `INSERT (15)`를 실행하는 순간, T1의 삽입은 T2의 Gap Lock이 풀리길 기다리고 T2의 삽입은 T1의 Gap Lock이 풀리길 기다리는 순환 대기([`01-hardware-and-kernel.md`](./01-hardware-and-kernel.md) 데드락 4조건)가 완성되어 즉시 데드락으로 한쪽이 실패합니다.

```sql
-- [MySQL InnoDB] 존재하지 않는 키에 대한 'SELECT FOR UPDATE 후 INSERT' 패턴이 부르는 즉시 데드락 재현
-- 전제: payments 테이블 PK(id)에 현재 10, 20만 존재함 (격리 수준: REPEATABLE READ)

-- 세션 1                                           | 세션 2
BEGIN;                                             | BEGIN;
SELECT id FROM payments WHERE id = 15 FOR UPDATE;  | SELECT id FROM payments WHERE id = 15 FOR UPDATE;
-- id=15가 없으므로 (10, 20) 구간에 Gap Lock 획득    | -- Gap Lock끼리는 호환되므로 세션 2도 (10, 20) Gap Lock 동시 획득!
                                                   |
INSERT INTO payments (id, amount) VALUES (15, 500);|
-- 세션 2의 Gap Lock 때문에 Insert Intention 대기 중 | INSERT INTO payments (id, amount) VALUES (15, 500);
                                                   | -- 세션 1의 Gap Lock과 순환 대기 성립!
                                                   | -- ERROR 1213 (40001): Deadlock found when trying to get lock

-- [안전한 실무 해법] 선조회 잠금 금지 -> 단일 원자적 Upsert 또는 INSERT 후 중복 예외 처리 사용
-- PostgreSQL: INSERT INTO payments (id, amount) VALUES (15, 500) ON CONFLICT (id) DO NOTHING;
-- MySQL:      INSERT INTO payments (id, amount) VALUES (15, 500) ON DUPLICATE KEY UPDATE id = id;
```

트레이드오프 측면에서 대형 서비스들이 MySQL 격리 수준을 기본값(`Repeatable Read`) 대신 **`Read Committed`로 낮추는** 이유는 두 가지 큰 동시성 이점을 얻기 위함입니다. 첫째, 외래키 검사와 중복 키 검사를 제외한 **일반 검색·갱신에서 Gap Lock이 비활성화**되어 위와 같은 Gap + Insert 데드락이 대폭 사라집니다. 둘째, 인덱스를 못 타 여러 행을 스캔했더라도 MySQL 엔진이 `WHERE` 조건 불일치를 판정한 행의 Record Lock은 트랜잭션 끝까지 쥐지 않고 **즉시 조기 해제(Semi-consistent Read 포함)**해 줍니다. 대신 같은 트랜잭션 내 반복 조회 시 스냅샷 일관성을 포기하는 트레이드오프를 지불합니다(구 버전 MySQL에서는 `Read Committed` 사용 시 Statement 기반 복제 로그가 깨지는 제약이 있었으나 현대 표준인 `binlog_format = ROW`에서는 문제없습니다).

**실무 선택 기준 및 함정**
* **선택 기준:** 비관적 락(`FOR UPDATE`, `FOR UPDATE SKIP LOCKED`)을 작성할 때는 반드시 **`EXPLAIN`으로 해당 `WHERE` 절이 고유 인덱스 또는 높은 선택도의 인덱스를 정확히 타는지**부터 검증해야 합니다. 또한 락 대기로 스레드풀이 연쇄 고갈되는 현상을 막기 위해 `FOR UPDATE NOWAIT`나 짧은 `lock_timeout`을 함께 지정합니다.
* **면접·실무 함정 (PostgreSQL 외래키 인덱스 누락 잠금):** PK에는 인덱스가 자동으로 생기지만 **자식 테이블의 외래키(FK) 컬럼에는 인덱스가 자동 생성되지 않습니다**(PostgreSQL 기준). 자식 테이블의 `user_id` FK에 인덱스를 안 걸어두면, 부모 `users` 테이블에서 행을 삭제하거나 PK를 변경할 때 자식 테이블 전체를 풀 스캔하며 잠금을 유발해 심각한 경합을 일으키므로 FK 컬럼에는 반드시 수동으로 인덱스를 생성해야 합니다.

---

<a id="physical-join-operators-and-covering-index"></a>
### `4.2` 조인 물리 연산자(NLJ · Hash · Merge Join)와 복합·커버링 인덱스(`INCLUDE`) 설계

인덱스 설계는 단순히 `SELECT ... FOR UPDATE`의 잠금 범위를 좁히는 데서 끝나지 않습니다. 데이터베이스가 두 개 이상의 테이블을 결합할 때 어떤 **물리 조인 연산자(Physical Join Operator)**를 선택하느냐, 그리고 조인 후 실제 테이블 Heap 페이지를 몇 번이나 랜덤 방문하느냐에 따라 쿼리 응답 시간이 밀리초에서 수십 분으로 갈립니다.

먼저 SQL의 `JOIN` 문법은 논리적 선언일 뿐이며, 실제 실행 엔진은 입력 크기, 정렬 여부, 조인 조건 연산자(`=` vs `<`, `BETWEEN`), 작업 메모리(`work_mem` / `join_buffer_size`)를 따져 세 가지 물리 연산자 중 하나를 선택합니다.

| 조인 방식 | 내부 동작 원리 | 시간·메모리 비용 | 최적 선택 조건 및 병목 지점 |
| :--- | :--- | :--- | :--- |
| **Nested Loop Join (NLJ)** | 선행(Driving/Outer) 테이블 결과 행마다 후행(Driven/Inner) 테이블의 조인 키 인덱스를 반복 탐색 | `O(N · log M)`, 메모리 거의 불필요 | **소량 행 조회 OLTP 표준** (예: 특정 유저의 최근 주문 20건 + 상품명). 선행 결과 건수 `N`이 수만 건으로 불어나거나 후행 인덱스가 없으면 랜덤 I/O 급증 |
| **Hash Join** | 더 작은 쪽 테이블을 읽어 메모리(`work_mem`/`join_buffer`)에 해시 테이블을 만든 뒤(Build), 큰 테이블을 스캔하며 매칭(Probe) | `O(N + M)`, Build 테이블 크기만큼 메모리 필요 | **대용량 배치·통계 동등(`=`) 조인에 유리**, 조인 인덱스가 없어도 빠름. 단, 동등 조건에만 작동하며 해시 테이블이 `work_mem`을 초과하면 **디스크 임시 파일(Grace Hash Spill / Batches > 1)**로 넘쳐 급격히 느려짐 |
| **Merge Join** | 양쪽 입력을 조인 키 순으로 정렬한 뒤 두 포인터를 나란히 전진시키며 병합 | 기정렬 시 `O(N + M)`, 미정렬 시 `O(N log N + M log M)` | 양쪽 모두 이미 조인 키 B+Tree 인덱스로 정렬되어 있거나 대용량 비동등·정렬 결과 반환이 필요할 때 유리 (미정렬 시 사전 `Sort` 비용 발생) |

한편, 단일 테이블 필터링과 조인 양쪽에서 가장 빈번히 실패하는 지점은 **복합 인덱스 컬럼 순서**와 **인덱스 손익분기점**입니다.

* **복합 인덱스(`(a, b, c)`)의 물리적 정렬 원리와 SARGable 규칙:**
  복합 인덱스 B+Tree는 먼저 `a`로 정렬하고, **`a` 값이 같은 구간 안에서만 `b`가 정렬**되며, `a`와 `b`가 모두 같은 구간 안에서만 `c`가 정렬됩니다(전화번호부가 `성 → 이름` 순으로 정렬된 것과 같습니다).
  1. **선두 컬럼 누락 및 범위 조건 절단:** `WHERE b = 10`처럼 선두 컬럼 `a`를 빼먹으면 `b` 값들이 트리 전체에 흩어져 있어 인덱스 범위 스캔이 불가능합니다. 또한 `WHERE a >= '2026-01-01' AND b = 10`처럼 **앞 컬럼 `a`에 범위 조건(`BETWEEN`, `LIKE 'abc%'`, 부등호)**을 쓰면, `a` 구간을 찾는 데까지만 인덱스 탐색이 쓰이고 그 구간 내부에서 `b`는 정렬되어 있지 않으므로 `b = 10`은 인덱스 스캔 범위를 좁히지 못한 채 읽은 엔트리를 걸러내는 단순 필터링으로 격하됩니다.
  2. **인덱스 무력화(Non-SARGable 조건):** `WHERE DATE(created_at) = '2026-12-01'`처럼 인덱스 컬럼을 함수나 수식으로 감싸거나 타입 불일치(문자열 컬럼 `phone`에 숫자 `0101234...` 비교 → 컬럼 전체 암묵적 형변환)를 일으키면 원본 정렬 순서가 깨져 인덱스를 쓸 수 없습니다. 반드시 `created_at >= '2026-12-01 00:00:00' AND created_at <= '2026-12-01 23:59:59.999999'`처럼 **컬럼 원본을 홀로 두고 우변 상수를 가공**해야 합니다.
* **인덱스 손익분기점과 Covering Index (`INCLUDE`) · Visibility Map:**
  보조 인덱스로 조건에 맞는 행 100만 건을 찾으면, 리프에 적힌 주소(`ctid` 또는 PK)를 들고 본체 테이블의 흩어진 페이지들을 일일이 찾아가는 **Random I/O(Heap Fetch / Bookmark Lookup)**가 100만 번 발생합니다. 조회 대상이 전체 테이블의 대략 **`10 ~ 20%`를 넘어서는 순간**, 무작위로 페이지를 수십만 번 찍어 읽는 것보다 테이블 처음부터 끝까지 연속 블록으로 쭉 읽는 **Sequential Scan(Full Table Scan)**이 물리적으로 훨씬 빠르다고 판단해 옵티마이저는 인덱스를 스스로 버립니다.
  * **해법 — Covering Index (`INCLUDE`):** `SELECT` 절과 `WHERE` 절이 요구하는 모든 컬럼이 인덱스 리프 안에 다 들어 있으면, 본체 테이블을 전혀 방문하지 않고 인덱스만 읽고 끝내는 **Index-Only Scan**이 발동합니다. 특히 PostgreSQL의 `INCLUDE (col1, col2)` 구문은 탐색·정렬 키 컬럼(`(a, b)`)과 달리 **페이로드 컬럼을 B+Tree 내부(Branch) 노드에 복제하지 않고 리프(Leaf) 페이지에만 저장**하므로, 내부 노드의 Fan-out을 훼손하지 않으면서도 Covering Index를 구성할 수 있습니다.
  * **PostgreSQL Visibility Map 주의:** PostgreSQL은 인덱스 리프에 MVCC 가시성 정보(`xmin`/`xmax`)가 없으므로, 본체 페이지 전체가 모든 트랜잭션에 가시적임을 기록한 **Visibility Map** 비트가 Autovacuum에 의해 켜져 있어야만 실제 `Heap Fetches: 0`이 달성됩니다.

```sql
-- [PostgreSQL] 1) 복합 + 커버링 인덱스(INCLUDE) & 부분 인덱스 설계
-- 문제: 특정 가맹점(merchant_id)의 'PAID' 상태 주문을 최근 순으로 20건 조회(금액 포함)
-- 잘못된 인덱스: (created_at, merchant_id) -> 범위 조건이 선두에 와서 merchant_id 탐색 범위 축소 실패

-- 교정된 설계: [1순위: 동등(=) 조건] -> [2순위: 정렬/범위 조건] + [INCLUDE: 리프 전용 페이로드]
CREATE INDEX idx_orders_merchant_paid_created
    ON orders (merchant_id, created_at DESC)
    INCLUDE (total_amount)
    WHERE status = 'PAID'; -- 부분 인덱스(Partial Index): 'PAID' 외 상태는 인덱스에 아예 미포함해 크기 축소

-- 2) 대용량 Hash Join 시 work_mem 부족으로 인한 디스크 Spill(Batches > 1) 완화
-- 기본 work_mem = '4MB' 상태에서는 Build 해시 테이블이 넘쳐 임시 파일(temp written) I/O 발생 가능
SET LOCAL work_mem = '64MB';

EXPLAIN (ANALYZE, BUFFERS)
SELECT m.merchant_name, SUM(o.total_amount) AS paid_sum
FROM orders o
JOIN merchants m ON o.merchant_id = m.id
WHERE o.created_at >= '2026-11-01 00:00:00+00'
GROUP BY m.merchant_name;
-- 확인 포인트: Hash Join 노드의 'Buckets: ... Batches: 1  Memory Usage: ...kB'
-- Batches가 1보다 크면 해시 테이블이 work_mem을 초과해 디스크로 분할(Spill)되었다는 뜻입니다.
```

트레이드오프 관점에서 조회 쿼리마다 맞춤 복합 인덱스와 `INCLUDE` 컬럼을 무분별하게 추가하면 읽기 속도는 빨라지지만, 매번 행이 `INSERT`·`DELETE`·`UPDATE`될 때마다 모든 인덱스 B+Tree를 함께 갱신해야 하므로 쓰기 처리량이 떨어지고 한정된 Buffer Pool 메모리를 인덱스 페이지들이 잠식합니다. 또한 `work_mem`을 전역(`postgresql.conf`)에서 무턱대고 `1GB`처럼 높게 잡으면 동시 정렬·해시 노드가 여러 개 열릴 때 OOM(Out of Memory)을 유발할 수 있으므로 **대용량 배치 세션 단위(`SET LOCAL work_mem`)**로만 상향하는 것이 안전합니다.

**실무 선택 기준 및 함정**
* **선택 기준 (복합 인덱스 컬럼 순서 공식 & 개수 상한):** 막연히 "카디널리티가 높은 컬럼을 무조건 맨 앞에 둔다"는 속설은 반쪽짜리입니다. 카디널리티보다 우선하는 기준은 **연산자 형태**입니다. 항상 **`동등(=, IN) 조건 컬럼`을 선두에 배치**해 트리 탐색 범위를 점으로 좁힌 뒤, 그다음에 **`ORDER BY` 정렬 컬럼 또는 범위(`>=`, `BETWEEN`) 조건 컬럼**을 두어야 추가 메모리 정렬(`Sort` / `filesort`)과 불필요한 리프 스캔을 동시에 없앨 수 있습니다. 일반적으로 단일 OLTP 테이블당 인덱스는 핵심 접근 경로 **5~7개 이내**로 통합 설계(예: `(a, b, c)`가 있으면 선두가 겹치는 `(a)`나 `(a, b)` 중복 인덱스 제거)하는 것이 원칙입니다.
* **면접·실무 함정:** `ORDER BY created_at DESC LIMIT 20` 쿼리에 `INCLUDE` 커버링 인덱스를 걸었는데도 PostgreSQL에서 `Heap Fetches`가 수천 번씩 찍힌다면 인덱스 정의가 틀린 것이 아니라 **해당 테이블의 `Autovacuum` 주기가 갱신 속도를 못 따라가 Visibility Map 비트가 꺼져 있을 가능성**을 먼저 점검해야 합니다.

---

<a id="cbo-statistics-and-explain-analyze"></a>
### `4.8` 비용 기반 옵티마이저(CBO) 통계 추정 오차와 `EXPLAIN (ANALYZE, BUFFERS)` 판독

개발 환경(`1,000건`)에서는 `1ms` 만에 돌던 쿼리가 프로덕션(`5,000만 건`)에 배포되자 인덱스를 걸었는데도 Full Table Scan을 고집해 디스크를 통째로 읽거나 잘못된 조인 순서를 택해 CPU `100%` 장애를 일으킵니다. SQL은 '어떻게(How)'가 아니라 '무엇을(What)' 가져올지만 선언하는 언어이므로, 실제 물리 실행 경로를 결정하는 **비용 기반 옵티마이저(CBO, Cost-Based Optimizer)**의 통계 추정 원리와 오차 원인을 이해해야 합니다.

* **통계 정보와 비용 모델(`Cost Model`):**
  옵티마이저는 쿼리 실행 전 실제 테이블을 열어보지 않습니다. 대신 백그라운드 `ANALYZE`가 미리 샘플링해 둔 **통계 메타데이터**(전체 페이지·행 수, `NULL` 비율, 최빈값 목록 **MCV**, 값 분포 **히스토그램**, 고유값 개수 추정치 `n_distinct`)를 바탕으로 후보 실행 계획들의 **`예상 페이지 I/O 비용(seq_page_cost, random_page_cost) + CPU 연산 비용(cpu_tuple_cost)`**을 합산해 최저 비용 경로를 고릅니다.
* **CBO 통계 추정 오차가 실행 계획을 망가뜨리는 3대 원인:**
  1. **컬럼 간 독립성 가정 붕괴 (Correlated Columns):** 옵티마이저는 별도 지시가 없으면 두 조건 `WHERE A = x AND B = y`의 선택도를 단순히 `P(A) × P(B)`로 곱합니다. 예를 들어 `brand = 'Apple'`이 `10%`이고 `model = 'iPhone 16'`도 `10%`일 때 실제 교집합은 `10%`(강한 양의 상관관계)인데, CBO는 `0.1 × 0.1 = 1%`로 **10배 이상 과소 추정(Underestimation)**합니다. 예상 행 수가 100건 미만으로 계산되면 CBO는 대량 데이터에 적합한 **Hash Join** 대신 10만 건을 순회하는 **Nested Loop Join**을 선택해 심각한 지연을 낳습니다.
  2. **통계 정보 노후화(Stale Statistics)와 데이터 편향(Skew):** 대량 배치 `INSERT`/`DELETE` 직후 `ANALYZE`가 돌기 전에 쿼리가 실행되거나, 특정 `tenant_id = 1`은 전체의 `85%`를 차지하고 `tenant_id = 999`는 `10건`뿐인 극심한 편향 데이터에서 Prepared Statement의 **Generic Plan**이 잘못 고정되면 대다수 행을 인덱스 스캔으로 읽는 참사가 일어납니다.
  3. **복합 표현식 및 비정형 조건:** 함수 호출이나 `JSONB` 내부 필드 추출(`payload->>'status'`)은 단일 컬럼 히스토그램이 존재하지 않아 기본 고정 상수(예: 선택도 `0.5%` 또는 `1%`)로 가정되므로, 표현식 인덱스(Expression Index)를 생성한 뒤 `ANALYZE`를 재실행해야 통계가 수집됩니다.

```sql
-- [PostgreSQL] 1) EXPLAIN (ANALYZE, BUFFERS) 핵심 4대 판독 포인트
EXPLAIN (ANALYZE, BUFFERS)
SELECT created_at, total_amount
FROM orders
WHERE merchant_id = 42
  AND status = 'PAID'
  AND created_at >= '2026-11-01 00:00:00+00'
ORDER BY created_at DESC
LIMIT 20;

/* 판독 체크리스트 (실행 계획 출력에서 반드시 대조할 4가지 지표):
   1. Index Only Scan using idx_orders_merchant_paid_created ...
      -> 별도 Sort 노드 없이 인덱스 역순 스캔만으로 상위 20건 즉시 중단되었는가?
   2. (cost=0.43..12.80 rows=20 ...) (actual time=0.04..0.08 rows=20 loops=1)
      -> 예상 rows와 (actual rows * loops)가 10배 이상 어긋나면 통계 노후화(ANALYZE) 또는 상관관계 왜곡!
   3. Rows Removed by Filter: 0  /  Heap Fetches: 0
      -> 인덱스로 수십만 건을 읽은 뒤 Filter로 버리고 있다면 복합 인덱스 컬럼 순서가 틀린 것임
   4. Buffers: shared hit=4 read=0
      -> 디스크 물리 읽기(read)나 임시 파일(temp read/written) 없이 메모리 버퍼 4페이지(32KB) 접근만으로 종료됨 */

-- 2) 상관관계가 강한 두 컬럼의 카디널리티 추정 오차 교정 (Extended Statistics)
CREATE STATISTICS stat_orders_merchant_currency (dependencies, mcv)
    ON merchant_id, currency_code
    FROM orders;

ANALYZE orders; -- 확장 통계 수집 후 다시 EXPLAIN (ANALYZE, BUFFERS)로 rows 추정치 일치 여부 검증
```

트레이드오프 측면에서 `ANALYZE`의 샘플링 크기(`default_statistics_target`, 기본 `100` 버킷)를 무조건 `10000`으로 높이면 히스토그램 해상도는 올라가지만 `ANALYZE` 실행 시간과 `pg_statistic` 카탈로그 크기, 그리고 매 쿼리의 **Planning Time**이 함께 증가합니다. 따라서 전역 설정은 기본값을 유지하고 데이터 편향이 심한 특정 컬럼(`ALTER TABLE ... ALTER COLUMN ... SET STATISTICS 1000`)과 상관관계가 확인된 컬럼 쌍(`CREATE STATISTICS`)에만 표적 지정하는 것이 효율적입니다.

**실무 선택 기준 및 함정**
* **선택 기준 (추정 오차 역추적 순서):** 느린 쿼리의 `EXPLAIN (ANALYZE, BUFFERS)`를 열었을 때는 가장 먼저 **`actual rows × loops`와 계획상 `rows`가 가장 크게 어긋난 말단 노드**를 찾습니다. 그 오차 지점이 바로 CBO가 잘못된 조인 알고리즘(Hash vs NLJ)이나 조인 순서를 고르게 만든 출발점이기 때문입니다.
* **면접·실무 함정 (`EXPLAIN ANALYZE` 운영 실행 주의):** 일반 `EXPLAIN`은 통계만 보고 예측 계획을 출력하지만, **`EXPLAIN ANALYZE`는 쿼리를 실제로 끝까지 실행한 뒤 실측값을 수집**합니다. 따라서 프로덕션 DB에서 느린 `UPDATE`나 `DELETE` 문 앞에 무심코 `EXPLAIN ANALYZE`를 붙여 실행하면 실제 운영 데이터가 즉시 변경·삭제되어 대형 사고로 이어지므로 반드시 `BEGIN; EXPLAIN ANALYZE UPDATE ...; ROLLBACK;` 트랜잭션 블록 안에서만 실행해야 합니다.

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **MVCC 두 구현** | InnoDB는 제자리 덮어쓰기+Undo 체인, PostgreSQL은 힙 다중 튜플+Autovacuum | 장기·유휴 트랜잭션이 스냅샷을 붙잡아 History List 폭증 또는 Table Bloat·`xid` Wraparound 정지 유발 | `idle_in_transaction_session_timeout` 설정, 트랜잭션 내부 외부 API `await` 금지 |
| **격리 수준 이상현상** | `RC`는 문장별·`RR`은 첫 조회 단일 스냅샷 사용, InnoDB `RR`의 Current Read와 PG `RR`/SSI 차이 | InnoDB `RR`에서 조회 후 앱 계산 `UPDATE` 시 Lost Update, 양쪽 `RR` 모두에서 Write Skew 발생 | 단일 행은 원자적 조건부 `UPDATE`·낙관적 락, 다중 행 불변식은 `FOR UPDATE` 또는 `SERIALIZABLE`+재시도 |
| **DB 락과 인덱스** | Latch(메모리) vs Lock(트랜잭션), `IS`/`IX` 의도 락, InnoDB Record·Gap·Next-Key Lock | 비인덱스 조건 `FOR UPDATE` 시 테이블 전체 잠금, 미존재 키 `SELECT FOR UPDATE`→`INSERT` 시 Gap Lock 순환 데드락 | `EXPLAIN`으로 인덱스 검증, `Upsert`(`ON CONFLICT`/`ON DUPLICATE KEY`) 사용, PG FK 인덱스 수동 생성 |
| **물리 조인·커버링 인덱스** | NLJ(소량·인덱스), Hash Join(`work_mem` 해시 Build/Probe), Merge Join(정렬 병합), `INCLUDE` 리프 전용 저장 | `work_mem` 초과로 Hash Join 디스크 Spill(`Batches > 1`), 선두 범위 조건·Non-SARGable 가공으로 인덱스 무력화 | 복합 인덱스는 `동등(=, IN) → 정렬/범위` + `INCLUDE`, 배치 세션 `SET LOCAL work_mem`, 테이블당 인덱스 5~7개 이내 |
| **CBO 통계 오차·EXPLAIN** | `ANALYZE` 통계(MCV·히스토그램) 기반 비용 계산, 독립성 가정 깨짐 시 추정 오차 발생, `BUFFERS`로 메모리/디스크 측정 | 상관 컬럼 과소 추정으로 대용량에 Nested Loop 선택, `EXPLAIN ANALYZE UPDATE` 실반영 사고 | 상관 컬럼 `CREATE STATISTICS` + `ANALYZE`, 변경 쿼리는 `BEGIN; ... ROLLBACK;` 내부 검증 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. InnoDB의 기본 격리 수준이 `Repeatable Read`인데도 재고 차감이나 잔액 갱신에서 왜 갱신 손실(Lost Update)과 Write Skew가 발생하나요?**
>   **A.** 일반 `SELECT`는 스냅샷을 읽지만 `UPDATE`는 최신 커밋을 덮어쓰는 Current Read로 동작해 앱에서 계산한 값을 쓰면 앞선 커밋을 조용히 덮어쓰고(Lost Update), 서로 다른 행을 수정하면 행 단위 잠금 충돌이 일어나지 않아 교차 조건 불변식이 깨지기(Write Skew) 때문입니다.
> * **Q. InnoDB에서 아직 존재하지 않는 키를 `SELECT ... FOR UPDATE`로 확인한 뒤 `INSERT`하면 왜 데드락이 발생하나요?**
>   **A.** 존재하지 않는 키 조회 시 두 세션이 같은 간격에 서로 호환되는 Gap Lock을 동시에 획득한 뒤, 각자 `INSERT`를 시도하며 상대방의 Gap Lock이 풀리기를 기다리는 Insert Intention Lock 순환 대기가 형성되기 때문입니다.
> * **Q. DB 트랜잭션을 연 채 외부 결제 API나 LLM 응답을 기다리면 왜 커넥션 풀 고갈 외에 DB 엔진 전체가 느려지나요?**
>   **A.** 열려 있는 세션의 Read View 기준선 때문에 InnoDB의 Undo Purge나 PostgreSQL의 Autovacuum이 이후 생성된 과거 버전들을 회수하지 못해 History List 누적이나 Table Bloat로 전체 조회 I/O와 CPU 비용이 급증하기 때문입니다.
> * **Q. `EXPLAIN (ANALYZE, BUFFERS)`에서 예상 `rows`는 `10`인데 `actual rows`가 `100,000`이고 Nested Loop Join이 선택되었다면 원인과 해법은 무엇인가요?**
>   **A.** `ANALYZE` 통계 노후화 또는 `WHERE` 절 컬럼 간 상관관계를 CBO가 독립으로 가정해 카디널리티를 과소 추정한 것이므로, `ANALYZE` 재수행 및 PostgreSQL `CREATE STATISTICS`로 다변량 통계를 등록해 Hash Join으로 계획을 전환해야 합니다.

---

# Part 2. OLAP 컬럼형 물리 구조와 벡터화 배치 실행 엔진

## 구획 3. 행 기반(NSM) vs 컬럼형(DSM/PAX) 물리 구조와 Parquet 인코딩 (`5.3 → 6.5`)

---

<a id="oltp-row-vs-olap-columnar-parquet"></a>
### `5.3` [Bridge 2] OLTP 행 스토어(NSM)의 분석 쿼리 캐시 낭비와 Parquet(Row Group · Column Chunk · Page) 구조

> **선행 기저:** [`01-hardware-and-kernel.md`](./01-hardware-and-kernel.md#cache-line-aos-soa-simd)의 `64B` CPU 캐시 라인과 Part 1(`0.0`, `0.6`, `1.2`)의 WAL·Slotted Page·B+Tree 구조, 그리고 앞선 Part 1에서 다룬 OLTP 트랜잭션 로그·원장 스토리지는 단일 행(`pk = ?`)의 빠른 삽입·수정·조회에 맞춰 설계되어 있습니다. 이 구획부터는 수백만~수십억 행에서 소수 컬럼만 읽어 집계하는 OLAP 분석 워크로드로 이동할 때, 왜 OLTP의 물리 배치가 병목이 되는지 하드웨어 캐시 라인 단위부터 해명합니다.

OLTP 데이터베이스(PostgreSQL `8KB`, InnoDB `16KB`)는 한 튜플의 모든 컬럼을 물리적으로 이어 붙여 저장하는 **NSM(N-ary Storage Model, 행 기반 저장)**을 사용합니다. 주문 테이블 한 행이 `50`개 컬럼, 총 `512B`로 구성되어 있을 때 단건 주문 상세 조회(`SELECT * FROM orders WHERE order_id = 42`)에서는 디스크 페이지 1번만 읽으면 50개 컬럼을 한꺼번에 얻으므로 유리합니다.

그러나 분석 쿼리(`SELECT SUM(amount_cents) FROM orders WHERE status = 'PAID'`)가 실행되면 상황은 정반대로 뒤집힙니다.

1. **디스크 I/O 및 캐시 라인 적재 낭비:** 분석 쿼리가 필요로 하는 것은 `status`와 `amount_cents` 두 컬럼(합계 `~9B`)뿐입니다. 하지만 스토리지 엔진과 메모리 컨트롤러는 최소 블록(`8KB~16KB` 페이지, `64B` CPU 캐시 라인) 단위로 데이터를 적재합니다. 튜플당 `512B` 중 `9B`만 사용한다면 메모리 대역폭과 L1/L2 캐시 공간의 `98%` 이상(`503 / 512`)을 당장 쓰지 않는 나머지 `48`개 컬럼이 차지하며 캐시를 오염시킵니다.
2. **하드웨어 프리페치와 SIMD 벡터화 차단:** NSM에서는 같은 컬럼 값이 튜플 크기(`512B`)만큼의 보폭(Stride)을 두고 흩어져 있습니다. `64B` 캐시 라인 하나에 `amount_cents` 값이 기껏해야 1개만 들어가므로 연속된 `i64` 배열을 한 번에 레지스터에 싣는 SIMD 명령(`AVX2 256-bit`, `NEON 128-bit`)을 직접 적용하기 어렵습니다.
3. **압축률 저하:** 서로 다른 타입과 분포를 가진 컬럼(`u64`, `bool`, `VARCHAR`, `JSONB`)이 한 페이지에 뒤섞여 있어 컬럼 고유의 중복성·단조성을 이용한 경량 인코딩을 적용할 수 없습니다.

이를 해결하기 위해 모든 컬럼을 완전히 별도 파일·배열로 쪼개는 순수 컬럼형 모델(**DSM, Decomposition Storage Model**)이 등장했으나, DSM은 쿼리 결과로 여러 컬럼을 다시 한 행으로 합칠 때(Tuple Reconstruction) 컬럼마다 서로 다른 파일 오프셋에 임의 I/O(또는 객체 스토리지 별도 `GET` 요청)를 발생시키는 단점이 있습니다.

현대 분석 포맷(**Apache Parquet**, **ORC**)은 NSM과 DSM의 장점을 결합한 **PAX(Partition Attributes Across)** 하이브리드 레이아웃을 채택합니다. 먼저 대량의 행을 수평으로 묶어 **Row Group**을 만들고, 각 Row Group 내부에서는 컬럼별로 세로 분할(**Column Chunk**)하여 물리적으로 인접 배치합니다.

```text
[Parquet 파일 물리 구조 (Bottom-Up Footer 설계)]
+-----------------------------------------------------------------------+
| Magic: "PAR1" (4B)                                                    |
+-----------------------------------------------------------------------+
| Row Group 0 (수평 파티션, 예: 128MB / 100만 행)                        |
|   ├── Column Chunk: order_id     -> [Data Page 0] [Data Page 1] ...   |
|   ├── Column Chunk: amount_cents -> [Data Page 0] [Data Page 1] ...   |
|   └── Column Chunk: status       -> [Dict Page] [Data Page 0] ...     |
+-----------------------------------------------------------------------+
| Row Group 1 ...                                                       |
+-----------------------------------------------------------------------+
| Page Index (ColumnIndex: Page별 min/max, OffsetIndex: Page 오프셋)     |
+-----------------------------------------------------------------------+
| FileMetaData (Footer): 스키마, Row Group 오프셋, Column Chunk 통계     |
| Footer Length (4B) | Magic: "PAR1" (4B)                               |
+-----------------------------------------------------------------------+
```

| 비교 축 | NSM (행 스토어) | DSM (순수 컬럼) | PAX / Parquet (하이브리드) |
| :--- | :--- | :--- | :--- |
| **물리 배치 단위** | 페이지 내 튜플 단위 연속 배치 | 컬럼 전체를 별도 파일·세그먼트로 분리 | 수평 **Row Group** 내 수직 **Column Chunk** 연속 배치 |
| **컬럼 프로젝션 I/O** | 미사용 컬럼까지 전량 적재 | 필요한 컬럼 파일만 정확히 적재 | Footer 오프셋 참조로 필요한 **Column Chunk만 Range Read** |
| **캐시 라인(`64B`) 효율** | `튜플 크기` 보폭으로 인한 낮은 유효 비율 | 동일 타입 밀집 배치로 최대 100% 활용 | Column Chunk 내부 Page에서 동일 타입 밀집 배치 |
| **다중 컬럼 튜플 재조립** | 페이지 내 즉시 참조 (`O(1)`) | 컬럼별 별도 Seek/네트워크 왕복 비용 증가 | 동일 Row Group 근접 배치로 지역성 유지 |
| **적합 워크로드** | 단건 조회·갱신 중심 OLTP | 단일/소수 컬럼 초고속 인메모리 스캔 | S3/HDFS 기반 대용량 OLAP 및 레이크하우스 |

Parquet이 **파일 끝(Footer)**에 `FileMetaData`를 두는 이유도 명확합니다. 대용량 스트리밍 쓰기 도중에는 최종 행 수, 압축 후 바이트 오프셋, 각 컬럼의 최소·최대값을 미리 알 수 없기 때문에, 데이터를 순차 기록한 뒤 마지막에 메타데이터를 붙입니다. 읽기 엔진은 S3 같은 객체 스토리지에서 파일 끝부분만 먼저 `Range GET`으로 읽어 스키마와 Row Group 오프셋을 파악한 뒤, 필요한 컬럼 청크 구간만 병렬로 요청합니다. 또한 중첩 구조(`LIST`, `STRUCT`)와 `NULL` 역시 별도 포인터 객체 없이 **Definition Level**(어느 깊이까지 NULL이 아닌지)과 **Repetition Level**(어느 반복 레벨에서 새 값이 시작되는지)이라는 평탄한 정수 스트림으로 변환해 Page 안에 함께 인코딩합니다.

```rust
use std::mem::size_of;

/// OLTP 행 스토어(NSM, Array of Structs)의 고정 크기 튜플 모형.
/// 실제 분석 쿼리가 `amount_cents`만 읽더라도 한 행당 64B 전체가 캐시 라인에 실려 나옵니다.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct OrderNsmRow {
    pub order_id: u64,            // 8B
    pub user_id: u64,             // 8B
    pub created_at_ms: i64,       // 8B
    pub amount_cents: i64,        // 8B (분석 쿼리 대상 컬럼)
    pub status_code: u8,          // 1B
    pub currency_code: [u8; 3],   // 3B
    pub region_code: [u8; 4],     // 4B
    pub flags: u32,               // 4B
    pub merchant_id: u64,         // 8B
    pub padding_or_ext: [u8; 12], // 12B -> 합계 64B (x86-64 캐시 라인 1개)
}

/// PAX/Parquet식 컬럼 청크 모형(Struct of Arrays):
/// 동일 Row Group 내 컬럼별로 연속 배열을 분리해 64B 캐시 라인에 동일 컬럼 값만 8개씩 밀집시킵니다.
pub struct OrderPaxRowGroup {
    pub order_ids: Vec<u64>,
    pub amount_cents: Vec<i64>,
    pub status_codes: Vec<u8>,
}

/// 지정한 `row_count`를 순회해 `amount_cents` 합계를 구할 때
/// CPU가 DRAM에서 적재해야 하는 64B 캐시 라인 수와 유효 바이트 비율을 비교합니다.
pub fn estimate_cache_efficiency(row_count: usize) -> (usize, usize, f64, f64) {
    const CACHE_LINE: usize = 64;
    let nsm_stride = size_of::<OrderNsmRow>();
    let target_col_bytes = size_of::<i64>();

    // NSM: 행당 stride(64B)가 캐시 라인 크기 이상이므로 매 행마다 최소 1개 캐시 라인 점유
    let nsm_lines = (row_count * nsm_stride).div_ceil(CACHE_LINE);
    let nsm_utilization = (target_col_bytes as f64) / (nsm_stride as f64);

    // PAX: amount_cents(8B)가 연속 배치되어 64B 캐시 라인 1개당 8개 행을 한 번에 적재
    let pax_lines = (row_count * target_col_bytes).div_ceil(CACHE_LINE);
    let pax_utilization = 1.0;

    (nsm_lines, pax_lines, nsm_utilization, pax_utilization)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nsm_vs_pax_cache_lines() {
        assert_eq!(size_of::<OrderNsmRow>(), 64);
        let (nsm_lines, pax_lines, nsm_util, pax_util) = estimate_cache_efficiency(1024);
        assert_eq!(nsm_lines, 1024);
        assert_eq!(pax_lines, 128); // 8배 적은 캐시 라인 적재
        assert!((nsm_util - 0.125).abs() < 1e-9);
        assert!((pax_util - 1.0).abs() < 1e-9);
    }
}
```

**실무 선택 기준 및 함정**
* **선택 기준 (Row Group 크기 조정):** Row Group을 너무 작게(예: `1MB` / 수천 행) 잡으면 Column Chunk 단편화로 S3 `Range GET` 요청 횟수와 Footer 메타데이터 크기가 급증하고 Dictionary/RLE 압축 효율이 떨어집니다. 반대로 너무 크게(예: `1GB`) 잡으면 분산 워커의 병렬 분배 단위가 거칠어지고 단일 워커의 메모리 스파이크(OOM)와 Zone Map 프루닝 정밀도 저하가 발생하므로, 일반적으로 **`64MB ~ 256MB` (또는 `100K ~ 1M` 행)** 범위에서 튜닝합니다.
* **면접·실무 함정 (작은 Parquet 파일 홍수, Small File Problem):** 스트리밍 적재(Kafka Connect 등)에서 1분마다 `200KB`짜리 Parquet 파일을 그대로 S3에 쌓으면, 쿼리 엔진이 본 데이터를 읽기도 전에 수만 개 파일의 Footer를 읽고 여는 메타데이터/네트워크 왕복만으로 수십 초를 소모합니다. 주기적 Compaction(파일 병합)으로 Row Group 크기를 확보하는 파이프라인이 필수입니다.

---

<a id="columnar-dictionary-rle-bitpacking"></a>
### `5.9` 컬럼형 경량 압축 인코딩 구현: Dictionary 인코딩, Run-Length Encoding(`RLE`), Bit-Packing/Delta

범용 블록 압축(`Zstd`, `LZ4`, `Snappy`)은 바이트 패턴을 찾아 용량을 줄여주지만, 쿼리 엔진이 값을 검사하려면 먼저 **Page 전체를 CPU로 압축 해제**해야 합니다. 반면 컬럼형 스토리지는 범용 압축을 씌우기 전 단계에서 **동일 타입·좁은 값 도메인**이라는 컬럼 성질을 이용한 **경량 인코딩(Lightweight Encoding)**을 먼저 적용합니다. 경량 인코딩은 크기를 대폭 줄이면서도, 이후 절(`6.5`)에서 볼 것처럼 압축 해제 비용을 최소화하거나 아예 푼 상태 없이 연산할 수 있게 만듭니다.

1. **Dictionary Encoding (사전 인코딩):** 상태 코드(`PAID`, `PENDING`, `CANCELLED`), 국가 코드, 사용자 에이전트처럼 전체 행 수에 비해 고유값 개수(Cardinality)가 적은 컬럼에 적용합니다. 고유 문자열을 `Dictionary Page`에 한 번만 저장해 `0..K-1` 정수 ID를 부여하고, 실제 `Data Page`에는 가변 길이 문자열 대신 작은 정수 코드만 저장합니다. 카디널리티가 커져서 사전 자체가 Page 크기 한도를 넘기면 라이터가 자동으로 **`PLAIN` 인코딩으로 폴백(Dictionary Fallback)**하여 메모리 고갈을 막습니다.
2. **Bit-Packing과 RLE 하이브리드 (`RLE_DICTIONARY`):** 사전 크기가 `K = 5`라면 코드 값은 `0..4`뿐이므로 `32bit` `u32` 대신 값당 **`3bit`**만 있으면 표현 가능합니다. 연속된 값들을 비트 단위로 빈틈없이 채우는 **Bit-Packing**은 `32 / 3 ≈ 10.67배`의 공간 절감을 만듭니다. 여기에 같은 값이 연속 등장하는 구간을 `(반복 횟수, 값)`으로 묶는 **RLE**를 결합하되, 비반복 구간에서 RLE가 오히려 크기를 키우지 않도록 **1비트 LSB 플래그**로 두 모드를 전환합니다.
   * `header & 1 == 0`: **RLE 런** (`header >> 1`이 반복 횟수, 뒤이어 고정 바이트 값 1개).
   * `header & 1 == 1`: **Bit-Packed 런** (`header >> 1`이 8개 값 묶음 그룹 수, 뒤이어 비트 패킹된 데이터).
3. **Delta + ZigZag Encoding:** 타임스탬프(`created_at_ms`)나 단조 증가 ID는 값 자체가 `64bit`로 커서 Bit-Packing이 불가능하지만, 인접 행과의 차이(`delta = x[i] - x[i-1]`)는 매우 작습니다. 여기에 음수 차이(예: 지연 도착 이벤트의 소폭 시간 역전)를 부호 없는 작은 정수로 접는 **ZigZag 매핑(`(d << 1) ^ (d >> 63)`)**을 거친 뒤 Bit-Packing하면 `8B` 타임스탬프를 몇 비트 수준으로 압축할 수 있습니다.

아래 코드는 외부 크레이트 없이 표준 라이브러리만으로 동작하는 **Dictionary(+Fallback)**, **LSB-first Bit-Packer**, **Parquet식 RLE/Bit-Packing 하이브리드**, **Delta+ZigZag 인코더/디코더** 구현입니다.

```rust
use std::collections::HashMap;

/// 사전 인코딩 결과: Page 한도 내이면 RLE_DICTIONARY로, 초과하면 PLAIN 폴백으로 전환합니다.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DictEncodedColumn {
    Dictionary {
        dictionary: Vec<String>,
        rle_bitpacked: Vec<u8>,
        bit_width: u8,
        len: usize,
    },
    PlainFallback {
        values: Vec<String>,
    },
}

/// 카디널리티 상한(`max_dict_entries`) 이하일 때 문자열을 정수 코드로 치환하고
/// Parquet식 RLE/Bit-Packing 하이브리드 스트림으로 직렬화합니다.
pub fn encode_string_column(values: &[&str], max_dict_entries: usize) -> DictEncodedColumn {
    let mut dict: Vec<String> = Vec::new();
    let mut index_map: HashMap<&str, u32> = HashMap::new();
    let mut codes: Vec<u32> = Vec::with_capacity(values.len());

    for &val in values {
        if let Some(&id) = index_map.get(val) {
            codes.push(id);
        } else {
            if dict.len() >= max_dict_entries {
                return DictEncodedColumn::PlainFallback {
                    values: values.iter().map(|s| (*s).to_string()).collect(),
                };
            }
            let id = dict.len() as u32;
            dict.push(val.to_string());
            index_map.insert(val, id);
            codes.push(id);
        }
    }

    let bit_width = min_bits_for_cardinality(dict.len());
    let rle_bitpacked = encode_rle_bitpack_hybrid(&codes, bit_width);
    DictEncodedColumn::Dictionary {
        dictionary: dict,
        rle_bitpacked,
        bit_width,
        len: values.len(),
    }
}

pub fn min_bits_for_cardinality(cardinality: usize) -> u8 {
    if cardinality <= 1 {
        return 1;
    }
    let max_val = (cardinality - 1) as u32;
    (32 - max_val.leading_zeros()) as u8
}

/// LSB-first Bit-Packing: `values`의 각 원소 하위 `bit_width`비트를 빈틈없이 패킹합니다.
pub fn pack_bits(values: &[u32], bit_width: u8) -> Vec<u8> {
    assert!((1..=32).contains(&bit_width));
    let total_bits = values.len() * (bit_width as usize);
    let mut out = vec![0u8; total_bits.div_ceil(8)];
    let mask = if bit_width == 32 {
        u64::MAX
    } else {
        (1u64 << bit_width) - 1
    };

    let mut bit_pos = 0usize;
    for &v in values {
        let masked = (v as u64) & mask;
        let mut remaining = bit_width as usize;
        let mut shift_val = masked;
        while remaining > 0 {
            let byte_idx = bit_pos / 8;
            let bit_off = bit_pos % 8;
            let take = remaining.min(8 - bit_off);
            let chunk_mask = ((1u64 << take) - 1) as u8;
            out[byte_idx] |= ((shift_val as u8) & chunk_mask) << bit_off;
            shift_val >>= take;
            bit_pos += take;
            remaining -= take;
        }
    }
    out
}

pub fn unpack_bits(bytes: &[u8], bit_width: u8, count: usize) -> Vec<u32> {
    assert!((1..=32).contains(&bit_width));
    let mut out = Vec::with_capacity(count);
    let mut bit_pos = 0usize;
    for _ in 0..count {
        let mut val = 0u64;
        let mut written = 0usize;
        let mut remaining = bit_width as usize;
        while remaining > 0 {
            let byte_idx = bit_pos / 8;
            let bit_off = bit_pos % 8;
            let take = remaining.min(8 - bit_off);
            let chunk_mask = ((1u16 << take) - 1) as u8;
            let bits = (bytes[byte_idx] >> bit_off) & chunk_mask;
            val |= (bits as u64) << written;
            written += take;
            bit_pos += take;
            remaining -= take;
        }
        out.push(val as u32);
    }
    out
}

fn write_uleb128(out: &mut Vec<u8>, mut val: usize) {
    loop {
        let mut byte = (val & 0x7F) as u8;
        val >>= 7;
        if val != 0 {
            byte |= 0x80;
        }
        out.push(byte);
        if val == 0 {
            break;
        }
    }
}

fn read_uleb128(bytes: &[u8], cursor: &mut usize) -> usize {
    let mut result = 0usize;
    let mut shift = 0usize;
    loop {
        let b = bytes[*cursor];
        *cursor += 1;
        result |= ((b & 0x7F) as usize) << shift;
        if (b & 0x80) == 0 {
            return result;
        }
        shift += 7;
    }
}

/// Parquet RLE/Bit-Packing 하이브리드 인코더:
/// - `header & 1 == 0`: RLE 런 -> 반복 횟수 = `header >> 1`, 고정 바이트 리틀엔디언 값 1개
/// - `header & 1 == 1`: Bit-Packed 런 -> 8개 값 그룹 수 = `header >> 1` (패딩 0은 스트림 끝에만 허용)
pub fn encode_rle_bitpack_hybrid(codes: &[u32], bit_width: u8) -> Vec<u8> {
    let mut out = Vec::new();
    let byte_width = (bit_width as usize).div_ceil(8);
    let mut i = 0usize;

    while i < codes.len() {
        let mut run_len = 1usize;
        while i + run_len < codes.len() && codes[i + run_len] == codes[i] {
            run_len += 1;
        }

        if run_len >= 8 {
            write_uleb128(&mut out, run_len << 1);
            let val_bytes = codes[i].to_le_bytes();
            out.extend_from_slice(&val_bytes[..byte_width]);
            i += run_len;
        } else {
            // Bit-Packed 구간은 중간 RLE 전환 시에도 반드시 8개 경계를 맞춰 중간 패딩 유입을 방지
            let start = i;
            let mut cursor = i;
            while cursor < codes.len() {
                if cursor > start && (cursor - start) % 8 == 0 {
                    let mut next_run = 1usize;
                    while cursor + next_run < codes.len()
                        && codes[cursor + next_run] == codes[cursor]
                    {
                        next_run += 1;
                    }
                    if next_run >= 8 || (cursor - start) >= 64 {
                        break;
                    }
                }
                cursor += 1;
            }
            let raw_len = cursor - start;
            let num_groups = raw_len.div_ceil(8);
            let mut padded = Vec::with_capacity(num_groups * 8);
            padded.extend_from_slice(&codes[start..cursor]);
            padded.resize(num_groups * 8, 0);

            write_uleb128(&mut out, (num_groups << 1) | 1);
            out.extend_from_slice(&pack_bits(&padded, bit_width));
            i = cursor;
        }
    }
    out
}

pub fn decode_rle_bitpack_hybrid(bytes: &[u8], bit_width: u8, total_len: usize) -> Vec<u32> {
    let mut out = Vec::with_capacity(total_len);
    let byte_width = (bit_width as usize).div_ceil(8);
    let mut cursor = 0usize;

    while out.len() < total_len && cursor < bytes.len() {
        let header = read_uleb128(bytes, &mut cursor);
        if (header & 1) == 0 {
            let count = (header >> 1).min(total_len - out.len());
            let mut buf = [0u8; 4];
            buf[..byte_width].copy_from_slice(&bytes[cursor..cursor + byte_width]);
            cursor += byte_width;
            let val = u32::from_le_bytes(buf);
            out.resize(out.len() + count, val);
        } else {
            let num_groups = header >> 1;
            let group_vals = num_groups * 8;
            let packed_bytes = (group_vals * (bit_width as usize)).div_ceil(8);
            let decoded = unpack_bits(&bytes[cursor..cursor + packed_bytes], bit_width, group_vals);
            cursor += packed_bytes;
            let take = group_vals.min(total_len - out.len());
            out.extend_from_slice(&decoded[..take]);
        }
    }
    out
}

/// Delta + ZigZag 인코딩: 단조 증가 타임스탬프/ID의 인접 차이를 부호 없는 작은 정수로 변환합니다.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DeltaEncodedI64 {
    pub first_value: i64,
    pub len: usize,
    pub bit_width: u8,
    pub packed_deltas: Vec<u8>,
}

#[inline]
fn zigzag_encode(d: i64) -> u64 {
    ((d << 1) ^ (d >> 63)) as u64
}

#[inline]
fn zigzag_decode(z: u64) -> i64 {
    ((z >> 1) as i64) ^ (-((z & 1) as i64))
}

pub fn encode_delta_i64(values: &[i64]) -> DeltaEncodedI64 {
    if values.is_empty() {
        return DeltaEncodedI64 {
            first_value: 0,
            len: 0,
            bit_width: 1,
            packed_deltas: Vec::new(),
        };
    }
    let first_value = values[0];
    let mut max_zz = 0u64;
    let mut zz_deltas = Vec::with_capacity(values.len().saturating_sub(1));
    for w in values.windows(2) {
        let delta = w[1].checked_sub(w[0]).expect("delta overflow");
        let zz = zigzag_encode(delta);
        max_zz = max_zz.max(zz);
        zz_deltas.push(zz);
    }

    // 실무 구현에서는 u64 전체 폭을 지원하지만, 본 예제에서는 delta가 32비트 범위 내인 시계열을 가정합니다.
    let bit_width = if max_zz == 0 {
        1
    } else {
        (64 - max_zz.leading_zeros()) as u8
    };
    assert!(bit_width <= 32, "delta exceeds 32-bit packing range in example");
    let deltas_u32: Vec<u32> = zz_deltas.into_iter().map(|z| z as u32).collect();
    let packed_deltas = pack_bits(&deltas_u32, bit_width);
    DeltaEncodedI64 {
        first_value,
        len: values.len(),
        bit_width,
        packed_deltas,
    }
}

pub fn decode_delta_i64(encoded: &DeltaEncodedI64) -> Vec<i64> {
    if encoded.len == 0 {
        return Vec::new();
    }
    let mut out = Vec::with_capacity(encoded.len);
    out.push(encoded.first_value);
    let unpacked = unpack_bits(&encoded.packed_deltas, encoded.bit_width, encoded.len - 1);
    let mut prev = encoded.first_value;
    for z in unpacked {
        let delta = zigzag_decode(z as u64);
        prev += delta;
        out.push(prev);
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn roundtrip_dict_rle_hybrid() {
        let mut input = vec!["PAID"; 12];
        input.extend(["PENDING", "CANCELLED", "PAID", "REFUNDED", "PAID"]);
        input.extend(vec!["SHIPPED"; 12]);

        let encoded = encode_string_column(&input, 16);
        match encoded {
            DictEncodedColumn::Dictionary {
                dictionary,
                rle_bitpacked,
                bit_width,
                len,
            } => {
                assert_eq!(bit_width, 3); // 5개 고유값 -> 3비트
                let decoded_codes = decode_rle_bitpack_hybrid(&rle_bitpacked, bit_width, len);
                let restored: Vec<&str> = decoded_codes
                    .iter()
                    .map(|&c| dictionary[c as usize].as_str())
                    .collect();
                assert_eq!(restored, input);
            }
            _ => panic!("expected dictionary encoding"),
        }
    }

    #[test]
    fn fallback_when_cardinality_exceeds_limit() {
        let input = vec!["A", "B", "C", "D"];
        let encoded = encode_string_column(&input, 3);
        assert!(matches!(encoded, DictEncodedColumn::PlainFallback { .. }));
    }

    #[test]
    fn roundtrip_delta_zigzag() {
        let timestamps = vec![
            1_700_000_000_000i64,
            1_700_000_000_010,
            1_700_000_000_015,
            1_700_000_000_012, // 소폭 역전(음수 delta)도 ZigZag로 손실 없이 처리
            1_700_000_000_025,
        ];
        let enc = encode_delta_i64(&timestamps);
        assert!(enc.bit_width <= 5);
        assert_eq!(decode_delta_i64(&enc), timestamps);
    }
}
```

**실무 선택 기준 및 함정**
* **선택 기준 (사전 정렬 vs RLE 효과):** RLE 압축률은 동일 값이 물리적으로 인접해 있을수록 극대화됩니다. 적재 시 카디널리티가 낮은 컬럼(`tenant_id`, `event_type`, `status`)을 앞순위로 정렬해 쓰면 RLE 런 길이가 수만 행 단위로 늘어나, 이후 Zstd 같은 범용 압축 없이도 크기가 극적으로 줄어듭니다.
* **면접·실무 함정 (고카디널리티 UUID 컬럼의 Dictionary 팽창):** `request_id`나 `trace_id`처럼 모든 행이 거의 고유한 컬럼에 무리하게 큰 사전 한도를 잡으면, 사전 테이블이 메모리와 Page 용량을 잠식한 뒤 뒤늦게 `PLAIN`으로 폴백하는 과정에서 인코더 CPU와 힙 메모리를 이중으로 소모합니다. 고유값 비율이 일정 임계치를 넘으면 첫 Row Group 이후 빠르게 `PLAIN` 또는 `DELTA_BYTE_ARRAY`로 전환하는 휴리스틱이 필요합니다.

---

<a id="zonemap-pruning-and-predicate-pushdown"></a>
### `6.5` Zone Map(Min/Max) · Page Index 프루닝과 압축 상태 직접 조건 평가(Predicate Pushdown)

데이터를 아무리 잘 압축해도, 조건에 맞지 않는 Row Group과 Page를 디스크나 S3에서 읽어 메모리에 올리는 I/O 자체를 건너뛰지 못하면 분석 지연 시간은 개선되지 않습니다. 컬럼형 엔진은 **통계 메타데이터 프루닝(Data Skipping)**과 **압축 상태 직접 평가(Direct Evaluation on Encoded Data)** 두 축으로 읽기·디코딩 비용을 동시에 절감합니다.

1. **Row Group Zone Map (`min` / `max` / `null_count`):** 각 Column Chunk의 헤더·Footer에 해당 구간의 최소값(`min`), 최대값(`max`), NULL 개수(`null_count`)를 기록합니다. `WHERE amount >= 50000` 조건에서 어떤 Row Group의 `max < 50000`이면 그 Row Group 전체는 네트워크 전송도, 압축 해제도 하지 않고 `O(1)` 메타데이터 비교만으로 건너뜁니다. `IS NULL` 조건 역시 `null_count == 0`이면 즉시 스킵됩니다.
2. **Page Index (`ColumnIndex` + `OffsetIndex`):** Row Group(`128MB`) 하나의 `min..max` 구간이 넓어 Row Group 수준에서 걸러지지 않더라도, 그 내부의 `Page`(`64KB~1MB`)별 `min`/`max`와 바이트 오프셋을 Footer 부근 `Page Index`에 모아두면 **일치 가능성이 있는 Page의 바이트 오프셋 구간만 정확히 점프(Seek / Range GET)**할 수 있습니다.
3. **압축 상태 직접 조건 평가 (Dictionary Pruning & RLE Direct Filter):** `WHERE status = 'CANCELLED'`를 평가할 때 매 행마다 사전 코드를 문자열로 복원해 비교(`dict[code] == "CANCELLED"`)할 필요가 없습니다.
   * **Dictionary Pruning:** 먼저 `Dictionary Page`만 확인해 `"CANCELLED"`가 사전에 아예 없으면, 해당 Column Chunk의 Data Page는 단 1바이트도 읽지 않고 즉시 제외합니다.
   * **정수 코드 직접 비교 및 RLE 일괄 판정:** 사전에 존재하면 해당 정수 코드(`target_code`)만 들고 내려가, RLE 런 `(count, code)`는 `code == target_code` 여부를 단 **1번**만 비교해 `count`개 행 전체를 한꺼번에 통과시키거나 탈락시킵니다.

```rust
/// Row Group 또는 Page 단위의 Min/Max 통계(Zone Map).
/// `null_count`와 `row_count`를 함께 기록해 NULL 술어까지 프루닝합니다.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ZoneMap<T: Ord + Copy> {
    pub min: Option<T>,
    pub max: Option<T>,
    pub null_count: usize,
    pub row_count: usize,
}

impl<T: Ord + Copy> ZoneMap<T> {
    pub fn from_slice(values: &[Option<T>]) -> Self {
        let mut min_v: Option<T> = None;
        let mut max_v: Option<T> = None;
        let mut null_count = 0usize;

        for &item in values {
            match item {
                Some(v) => {
                    min_v = Some(match min_v {
                        Some(cur) => cur.min(v),
                        None => v,
                    });
                    max_v = Some(match max_v {
                        Some(cur) => cur.max(v),
                        None => v,
                    });
                }
                None => null_count += 1,
            }
        }

        Self {
            min: min_v,
            max: max_v,
            null_count,
            row_count: values.len(),
        }
    }

    /// `col = target` 조건을 만족할 가능성이 있으면 true, 완전히 배제되면 false(Skip).
    pub fn may_match_eq(&self, target: T) -> bool {
        match (self.min, self.max) {
            (Some(lo), Some(hi)) => target >= lo && target <= hi,
            _ => false, // 전원 NULL 블록은 동등 비교를 절대 만족할 수 없음
        }
    }

    /// `col BETWEEN low AND high` 범위 교집합 판정: `!(self.max < low || self.min > high)`.
    pub fn may_match_range(&self, low: T, high: T) -> bool {
        if low > high {
            return false;
        }
        match (self.min, self.max) {
            (Some(lo), Some(hi)) => lo <= high && hi >= low,
            _ => false,
        }
    }

    /// `col IS NULL` 조건: 단 하나의 NULL도 없으면 전체 블록 스킵.
    pub fn may_match_is_null(&self) -> bool {
        self.null_count > 0
    }
}

#[derive(Debug, Clone)]
pub struct PageIndexEntry<T: Ord + Copy> {
    pub page_id: usize,
    pub byte_offset: u64,
    pub byte_len: u32,
    pub first_row_idx: usize,
    pub zone: ZoneMap<T>,
}

#[derive(Debug, Clone)]
pub struct RowGroupMeta<T: Ord + Copy> {
    pub row_group_id: usize,
    pub chunk_zone: ZoneMap<T>,
    pub pages: Vec<PageIndexEntry<T>>,
}

/// 2단계 프루닝: 1차로 Row Group Zone Map을 걸러내고, 생존한 Row Group 내부에서
/// Page Index(ColumnIndex + OffsetIndex)로 읽어야 할 정확한 바이트 오프셋 구간만 추려냅니다.
pub fn prune_row_groups_and_pages<T: Ord + Copy>(
    row_groups: &[RowGroupMeta<T>],
    low: T,
    high: T,
) -> Vec<(usize, usize, u64, u32)> {
    let mut selected = Vec::new();
    for rg in row_groups {
        if !rg.chunk_zone.may_match_range(low, high) {
            continue;
        }
        for page in &rg.pages {
            if page.zone.may_match_range(low, high) {
                selected.push((
                    rg.row_group_id,
                    page.page_id,
                    page.byte_offset,
                    page.byte_len,
                ));
            }
        }
    }
    selected
}

/// 압축된 RLE/사전 스트림을 복원하지 않고 조건을 직접 평가(Pushdown)하기 위한 페이지 모형.
#[derive(Debug, Clone)]
pub enum EncodedRun {
    /// 동일 사전 코드 `code`가 `count`행 연속됨 -> 코드 비교 1회로 `count`행 일괄 판정
    Rle { code: u32, count: usize },
    /// 비반복 구간의 사전 코드 묶음 -> 문자열 역참조 없이 정수 비교만 수행
    LiteralCodes(Vec<u32>),
}

#[derive(Debug, Clone)]
pub struct DictRlePage {
    pub dictionary: Vec<String>,
    pub runs: Vec<EncodedRun>,
    pub row_count: usize,
}

impl DictRlePage {
    /// `WHERE col = target`을 문자열 디코딩 없이 압축 스트림 위에서 직접 평가합니다.
    /// 사전에 `target`이 존재하지 않으면 Data Page의 런을 전혀 읽지 않고 즉시 빈 결과를 반환합니다.
    pub fn filter_eq_pushdown(&self, target: &str) -> (bool, Vec<usize>) {
        // 1단계: Dictionary Pruning (사전에 없으면 Data Page 스캔 자체를 O(dict_len)으로 생략)
        let Some(target_code) = self.dictionary.iter().position(|entry| entry == target) else {
            return (false, Vec::new());
        };
        let target_code = target_code as u32;

        // 2단계: 정수 코드 직접 비교 및 RLE 런 일괄 방출
        let mut matched_rows = Vec::new();
        let mut row_cursor = 0usize;
        for run in &self.runs {
            match run {
                EncodedRun::Rle { code, count } => {
                    if *code == target_code {
                        matched_rows.extend(row_cursor..row_cursor + *count);
                    }
                    row_cursor += *count;
                }
                EncodedRun::LiteralCodes(codes) => {
                    for (offset, &code) in codes.iter().enumerate() {
                        if code == target_code {
                            matched_rows.push(row_cursor + offset);
                        }
                    }
                    row_cursor += codes.len();
                }
            }
        }
        (true, matched_rows)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn two_level_zone_map_pruning() {
        let rg0 = RowGroupMeta {
            row_group_id: 0,
            chunk_zone: ZoneMap::from_slice(&[Some(10), Some(200)]),
            pages: vec![
                PageIndexEntry {
                    page_id: 0,
                    byte_offset: 0,
                    byte_len: 4096,
                    first_row_idx: 0,
                    zone: ZoneMap::from_slice(&[Some(10), Some(90)]),
                },
                PageIndexEntry {
                    page_id: 1,
                    byte_offset: 4096,
                    byte_len: 4096,
                    first_row_idx: 1000,
                    zone: ZoneMap::from_slice(&[Some(100), Some(200)]),
                },
            ],
        };
        let rg1 = RowGroupMeta {
            row_group_id: 1,
            chunk_zone: ZoneMap::from_slice(&[Some(300), Some(500)]),
            pages: vec![PageIndexEntry {
                page_id: 0,
                byte_offset: 8192,
                byte_len: 4096,
                first_row_idx: 2000,
                zone: ZoneMap::from_slice(&[Some(300), Some(500)]),
            }],
        };

        // 150..=180 조회: rg1 전체 스킵, rg0의 page 0 스킵 -> page 1만 선택
        let hits = prune_row_groups_and_pages(&[rg0, rg1], 150, 180);
        assert_eq!(hits, vec![(0, 1, 4096, 4096)]);
    }

    #[test]
    fn direct_encoded_predicate_pushdown() {
        let page = DictRlePage {
            dictionary: vec!["PAID".into(), "PENDING".into(), "CANCELLED".into()],
            runs: vec![
                EncodedRun::Rle { code: 0, count: 100 },
                EncodedRun::LiteralCodes(vec![1, 2, 0, 2]),
                EncodedRun::Rle { code: 2, count: 3 },
            ],
            row_count: 107,
        };

        // 사전에 없는 값은 Data Page 스캔 없이 즉시 프루닝
        let (scanned, rows) = page.filter_eq_pushdown("REFUNDED");
        assert!(!scanned);
        assert!(rows.is_empty());

        // "CANCELLED" (code 2)는 101, 103, 104, 105, 106행에 위치
        let (scanned, rows) = page.filter_eq_pushdown("CANCELLED");
        assert!(scanned);
        assert_eq!(rows, vec![101, 103, 104, 105, 106]);
    }
}
```

**실무 선택 기준 및 함정**
* **선택 기준 (정렬·클러스터링과 Bloom Filter 병행):** Zone Map은 조회 컬럼 값이 물리적으로 군집(Clustering)되어 있을 때만 프루닝 효과를 냅니다. 범위 조건이 잦은 컬럼(`created_at`, `tenant_id`)은 쓰기 시 정렬하거나 Z-Order 클러스터링을 적용하고, 동등(`=`) 조회가 많은 고카디널리티 컬럼(`user_id`, `order_id`)은 `[min, max]` 범위 안에 실제 키가 없는 구멍을 걸러내도록 **Split Block Bloom Filter**를 Column Chunk 단위로 함께 생성합니다.
* **면접·실무 함정 (비정렬 적재 및 비SARGable 조건):** Kafka 등에서 시간순으로 들어오지 않은 무작위 키(`UUIDv4`)나 극단적 이상치(예: `1970-01-01`과 `9999-12-31`이 매 파일마다 섞여 들어감)가 존재하면 모든 Row Group의 `[min, max]`가 겹쳐 Zone Map 프루닝률이 `0%`로 떨어집니다. 또한 쿼리에서 `WHERE DATE_TRUNC('day', created_at) = '2026-12-01'`처럼 컬럼에 함수를 씌우면(Non-SARGable) 옵티마이저가 Zone Map 비교식으로 변환하지 못해 전체 파일을 스캔하게 됩니다.

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **NSM vs PAX/Parquet** | Row Group 수평 분할 내부에 Column Chunk 수직 연속 배치, 끝부분 Footer 오프셋 기반 Range Read | 소형 파일(`~수백 KB`) 난립으로 본 스캔보다 S3 `GET`·Footer 파싱 오버헤드 폭증 | Row Group `64~256MB` 목표 주기적 Compaction, 필요 컬럼만 프로젝션 |
| **경량 인코딩 3종** | Dictionary 정수 코드 치환(+`PLAIN` 폴백), `RLE`/Bit-Packing LSB 플래그 전환, Delta+ZigZag 시계열 압축 | 고유값 폭증 컬럼에 과도한 Dictionary 한도 설정 시 메모리 급증 후 지연 폴백 | 저카디널리티 컬럼 우선 정렬로 RLE 극대화, 고유값 비율 초과 시 즉시 `PLAIN` 전환 |
| **Zone Map & Page Index** | Row Group `(min, max, null_count)` 1차 스킵 후 `ColumnIndex`/`OffsetIndex`로 Page 오프셋 점프 | 무작위 키·이상치 혼입으로 `[min, max]` 전면 중첩, 또는 컬럼 가공 조건으로 프루닝 무력화 | 주요 필터 키 기준 정렬/Z-Order + 동등 조건용 Bloom Filter 병행, 범위 비교식 유지 |
| **압축 상태 직접 평가** | `Dictionary Page` 조회로 없는 값 즉시 제외 후 RLE/코드 스트림에서 정수 비교로 일괄 판정 | 매 행마다 문자열 복원(`dict[code]`) 후 비교해 CPU L1 캐시·할당 비용 낭비 | 조건 평가 단계는 정수 코드 비교로 유지하고 최종 출력 직전까지 디코딩 지연 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Parquet가 메타데이터(Footer)를 파일 맨 앞이 아니라 맨 뒤에 두는 이유는 무엇인가요?**
>   **A.** 대용량 데이터를 스트리밍으로 쓰는 시점에는 최종 행 수, 압축 후 바이트 오프셋, 컬럼별 `min`/`max` 통계를 미리 알 수 없기 때문에 데이터를 먼저 순차 기록한 뒤 끝에 Footer를 붙이고, 읽기 시에는 객체 스토리지의 `Range GET`으로 파일 끝부분만 먼저 읽어 필요한 청크 오프셋으로 점프합니다.
> * **Q. 모든 컬럼에 Zone Map이 있는데도 쿼리가 거의 모든 Row Group을 풀 스캔하는 이유는 무엇인가요?**
>   **A.** 필터 대상 컬럼이 물리적으로 정렬·클러스터링되지 않아 매 Row Group마다 `[min, max]` 구간이 전체 범위를 포괄하고 있거나, 조건절에서 인덱스·통계 컬럼을 함수로 가공해 엔진이 상수 범위 비교로 Pushdown하지 못했기 때문입니다.
> * **Q. 범용 압축(`Zstd`)을 쓰는데도 왜 그 앞에 Dictionary나 RLE/Bit-Packing을 별도로 거치나요?**
>   **A.** `Zstd`는 쿼리 시 페이지 전체를 해제해야 값을 읽을 수 있지만, Dictionary·RLE·Delta는 컬럼의 타입과 분포를 이용해 압축률을 높이면서도 사전 프루닝과 정수 코드 직접 비교처럼 압축을 완전히 풀지 않은 상태에서 조건을 평가할 수 있게 해주기 때문입니다.

---

## 구획 4. Late Materialization과 벡터화 배치 실행 엔진 (`7.0 → 7.8`)

---

<a id="vectorized-batch-and-validity-bitmap"></a>
### `7.0` Tuple-at-a-Time 가상 호출 병목 타파: Arrow식 컬럼형 고정 배치 버퍼와 Validity Bitmap

디스크와 Parquet 파일에서 필요한 Column Chunk만 빠르게 읽어 들였더라도, 쿼리 실행 엔진(Execution Engine)이 전통적인 **Volcano 모델(Iterator / Tuple-at-a-Time)**로 동작하면 CPU 내부에서 새로운 병목이 발생합니다.

```text
[Tuple-at-a-Time (Volcano)]         [Vectorized Batch Execution]
  Project::next() -> 1행 요청         Project::next_batch() -> 2,048행 묶음 요청
        │ (vtable 간접 호출)                │ (호출 1회로 2,048행 상각)
  Filter::next()  -> 1행 요청         Filter::next_batch()  -> 타이트 루프 + SIMD
        │ (vtable 간접 호출)                │
  Scan::next()    -> 1행 반환         Scan::next_batch()    -> L1/L2 적정 크기 컬럼 버퍼
```

1. **가상 호출 오버헤드와 명령어 캐시 흔들림:** `next()` 한 번 호출할 때마다 1행만 반환하면, `1억` 행을 처리할 때 연산자 파이프라인을 따라 수억 번의 동적 디스패치(`vtable` 간접 점프)가 일어납니다. CPU는 매 행마다 여러 연산자의 코드를 오가며 명령어 캐시(L1i) 지역성을 잃고, 컴파일러는 연산 경계 너머의 루프를 SIMD 벡터 명령으로 묶을 수 없습니다.
2. **왜 Column-at-a-Time(전체 컬럼 일괄 계산)이 아니라 고정 크기 Vector Batch인가:** 초기 컬럼 DB처럼 1억 행짜리 중간 결과 벡터 전체를 한 번에 계산해 메모리에 올리면, 중간 벡터 크기가 수백 `MB`에 달해 CPU L2/L3 캐시에서 밀려나고 **DRAM 왕복 메모리 대역폭 병목**과 OOM을 유발합니다. 현대 벡터화 엔진(**DuckDB**, **Velox**, **Apache DataFusion**)은 연산자 간 전달 단위를 **L1/L2 캐시에 들어오는 고정 배치 크기(`1,024 ~ 4,096`행, 대표적으로 `2,048`행 -> `i64` 컬럼 1개 기준 `16KB`)**로 제한해, 한 연산자가 만든 배치가 DRAM으로 쫓겨나기 전에 다음 연산자가 즉시 캐시 히트로 소비하도록 파이프라인을 유지합니다.
3. **Apache Arrow식 메모리 레이아웃과 `ValidityBitmap`:**
   * Rust에서 `Vec<Option<i64>>`를 쓰면 값(`8B`) + 판별 태그(`1B`) + 정렬 패딩(`7B`)으로 행당 **`16B`**를 차지하여 메모리 2배 낭비 및 비연속 보폭이 발생합니다.
   * **Arrow Primitive 레이아웃**은 순수 값 배열 `values: Vec<T>`(행당 정확히 `8B` 보폭, NULL 위치에도 `0` 등 더미 값 배치)와 행당 `1bit`짜리 **`ValidityBitmap` (`Vec<u64>`)**을 물리적으로 분리합니다. `2,048`행의 NULL 여부를 담는 데 단 `256B`(캐시 라인 4개)만 쓰며, 두 컬럼의 이항 연산(`a + b`) 시 NULL 전파는 조건 분기 없이 `u64` 워드 단위 **`word_a & word_b`** 비트 AND 한 번으로 `64행`을 동시에 처리합니다.
   * 가변 길이 문자열(`StringColumn`) 역시 행당 `24B` `String` 헤더와 개별 힙 할당 대신, 단일 연속 바이트 버퍼 `data: Vec<u8>`와 시작 위치를 가리키는 `offsets: Vec<u32>`(`N+1`개)로 평탄화해 힙 단편화를 제거합니다.

```rust
/// L1/L2 캐시 적정 크기(2,048행 기준 i64 컬럼 1개 = 16KB)를 겨냥한 기본 배치 크기
pub const DEFAULT_VECTOR_SIZE: usize = 2048;

/// 행당 1비트로 NULL 여부를 표현하는 Arrow식 Validity Bitmap.
/// 2,048행 기준 32개의 u64(256B, 캐시 라인 4개)만으로 전체 NULL 마스크를 수용합니다.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ValidityBitmap {
    words: Vec<u64>,
    len: usize,
}

impl ValidityBitmap {
    pub fn new_all_valid(len: usize) -> Self {
        let word_count = len.div_ceil(64);
        let mut words = vec![u64::MAX; word_count];
        Self::mask_tail(&mut words, len);
        Self { words, len }
    }

    pub fn from_bools(flags: &[bool]) -> Self {
        let word_count = flags.len().div_ceil(64);
        let mut words = vec![0u64; word_count];
        for (i, &is_valid) in flags.iter().enumerate() {
            if is_valid {
                words[i / 64] |= 1u64 << (i % 64);
            }
        }
        Self {
            words,
            len: flags.len(),
        }
    }

    #[inline]
    fn mask_tail(words: &mut [u64], len: usize) {
        let rem = len % 64;
        if rem != 0 {
            if let Some(last) = words.last_mut() {
                *last &= (1u64 << rem) - 1;
            }
        }
    }

    #[inline]
    pub fn is_valid(&self, idx: usize) -> bool {
        debug_assert!(idx < self.len);
        ((self.words[idx / 64] >> (idx % 64)) & 1) == 1
    }

    #[inline]
    pub fn set(&mut self, idx: usize, valid: bool) {
        debug_assert!(idx < self.len);
        let word = &mut self.words[idx / 64];
        let mask = 1u64 << (idx % 64);
        if valid {
            *word |= mask;
        } else {
            *word &= !mask;
        }
    }

    /// 두 컬럼 이항 연산 시 NULL 전파: 분기 없이 u64 워드 단위 AND로 한 번에 64행씩 결합합니다.
    pub fn intersect(&self, other: &Self) -> Self {
        assert_eq!(self.len, other.len);
        let words: Vec<u64> = self
            .words
            .iter()
            .zip(other.words.iter())
            .map(|(&a, &b)| a & b)
            .collect();
        Self {
            words,
            len: self.len,
        }
    }

    /// POPCNT 하드웨어 명령으로 유효 행 수를 워드 단위로 즉시 집계합니다.
    pub fn count_valid(&self) -> usize {
        self.words.iter().map(|w| w.count_ones() as usize).sum()
    }

    pub fn len(&self) -> usize {
        self.len
    }

    pub fn is_empty(&self) -> bool {
        self.len == 0
    }
}

/// `Vec<Option<i64>>`(원소당 16B) 대신 연속 `i64` 배열(원소당 8B) + 1비트 ValidityBitmap 분리 배치.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PrimitiveColumnI64 {
    pub values: Vec<i64>,
    pub validity: ValidityBitmap,
}

impl PrimitiveColumnI64 {
    pub fn from_options(items: &[Option<i64>]) -> Self {
        let mut values = Vec::with_capacity(items.len());
        let mut flags = Vec::with_capacity(items.len());
        for &item in items {
            values.push(item.unwrap_or(0)); // NULL 슬롯도 0으로 채워 분기 없는 벡터 연산 허용
            flags.push(item.is_some());
        }
        Self {
            values,
            validity: ValidityBitmap::from_bools(&flags),
        }
    }

    /// 분기 없는 벡터화 배치 합산:
    /// NULL 슬롯이 이미 0으로 정규화되어 있거나 마스크 곱으로 소거되므로 타이트 루프가 SIMD로 벡터화됩니다.
    pub fn sum_vectorized(&self) -> i64 {
        let mut acc = 0i64;
        for (i, &v) in self.values.iter().enumerate() {
            let mask = i64::from(self.validity.is_valid(i));
            acc = acc.wrapping_add(v.wrapping_mul(mask));
        }
        acc
    }

    /// 두 컬럼 덧셈(`lhs + rhs`): 값 루프와 NULL 전파를 분리해 자동 벡터화를 극대화합니다.
    pub fn add_columns(lhs: &Self, rhs: &Self) -> Self {
        assert_eq!(lhs.values.len(), rhs.values.len());
        let values: Vec<i64> = lhs
            .values
            .iter()
            .zip(rhs.values.iter())
            .map(|(&a, &b)| a.wrapping_add(b))
            .collect();
        let validity = lhs.validity.intersect(&rhs.validity);
        Self { values, validity }
    }
}

/// 가변 길이 문자열을 행별 힙 할당(`Vec<String>`) 없이 단일 연속 버퍼(`data` + `offsets`)에 저장합니다.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StringColumn {
    pub offsets: Vec<u32>,
    pub data: Vec<u8>,
    pub validity: ValidityBitmap,
}

impl StringColumn {
    pub fn from_options(items: &[Option<&str>]) -> Self {
        let mut offsets = Vec::with_capacity(items.len() + 1);
        let mut data = Vec::new();
        let mut flags = Vec::with_capacity(items.len());
        offsets.push(0);

        for &item in items {
            if let Some(s) = item {
                data.extend_from_slice(s.as_bytes());
                flags.push(true);
            } else {
                flags.push(false);
            }
            offsets.push(data.len() as u32);
        }

        Self {
            offsets,
            data,
            validity: ValidityBitmap::from_bools(&flags),
        }
    }

    /// 힙 할당 없는 Zero-Copy 문자열 슬라이스 조회
    pub fn get(&self, idx: usize) -> Option<&str> {
        if !self.validity.is_valid(idx) {
            return None;
        }
        let start = self.offsets[idx] as usize;
        let end = self.offsets[idx + 1] as usize;
        std::str::from_utf8(&self.data[start..end]).ok()
    }
}

/// 연산자 파이프라인을 흐르는 고정 크기 컬럼형 배치 컨테이너
#[derive(Debug, Clone)]
pub struct VectorBatch {
    pub row_count: usize,
    pub amounts: PrimitiveColumnI64,
    pub taxes: PrimitiveColumnI64,
    pub regions: StringColumn,
}

impl VectorBatch {
    pub fn total_gross_amount(&self) -> i64 {
        assert_eq!(self.amounts.values.len(), self.row_count);
        assert_eq!(self.taxes.values.len(), self.row_count);
        let gross = PrimitiveColumnI64::add_columns(&self.amounts, &self.taxes);
        gross.sum_vectorized()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn arrow_layout_and_null_propagation() {
        let amounts = PrimitiveColumnI64::from_options(&[Some(100), None, Some(250), Some(50)]);
        let taxes = PrimitiveColumnI64::from_options(&[Some(10), Some(20), None, Some(5)]);
        let regions = StringColumn::from_options(&[Some("KR"), Some("US"), None, Some("JP")]);

        let batch = VectorBatch {
            row_count: 4,
            amounts,
            taxes,
            regions,
        };

        let gross = PrimitiveColumnI64::add_columns(&batch.amounts, &batch.taxes);
        // 0번(100+10), 3번(50+5)만 양쪽 모두 유효
        assert_eq!(gross.validity.count_valid(), 2);
        assert_eq!(batch.total_gross_amount(), 165);
        assert_eq!(batch.regions.get(0), Some("KR"));
        assert_eq!(batch.regions.get(2), None);
    }
}
```

**실무 선택 기준 및 함정**
* **선택 기준 (`u32` vs `u64` 오프셋과 StringView):** 단일 `StringColumn` 배치 버퍼 총 바이트가 `4GB`를 넘지 않는 고정 크기 배치(`2,048`행 등)에서는 `u32` 오프셋(`LargeUtf8` 대신 `Utf8`)을 써서 오프셋 배열 크기 자체를 절반으로 줄입니다. 최근 DuckDB·Arrow(`StringView` / German Strings)는 `12B` 이하 짧은 문자열을 오프셋 구조체(`16B`) 내부에 인라인 저장해 포인터 역참조마저 없앱니다.
* **면접·실무 함정 (배치 내 꼬리 비트 미초기화):** `ValidityBitmap` 마지막 `u64` 워드에서 유효 행 길이를 벗어난 상위 비트들이 `1`로 남아 있으면, `count_ones()` 기반 유효 행 수 집계나 `ALL_VALID` 빠른 경로 검사가 실제 행 수보다 큰 잘못된 값을 반환할 수 있으므로 생성·슬라이싱 시 반드시 꼬리 마스크(`mask_tail`)를 유지해야 합니다.

---

<a id="selection-vector-and-late-materialization"></a>
### `7.8` Selection Vector 분기 없는 필터링과 Late Materialization(지연 컬럼 조립) 실행 엔진 구현

벡터화 실행 엔진이 `Filter` 연산자를 처리할 때 흔히 저지르는 두 가지 실수가 있습니다. 첫째는 조건 분기(`if val > threshold { out.push(val); }`)로 인한 **CPU 분기 예측 실패(Branch Misprediction)**이며, 둘째는 필터를 통과할지 모르는 모든 프로젝션 컬럼을 스캔 시작 시점에 미리 디코딩·복사해 두는 **조기 조립(Early Materialization)**입니다.

1. **분기 없는 필터링과 `SelectionVector`:**
   * 필터 선택도가 `40~60%` 수준(참·거짓이 무작위 섞임)일 때 `if` 분기를 타면 CPU 분기 예측기가 반복적으로 틀려 파이프라인 플러시(`~15~20` 사이클 손실)가 누적됩니다.
   * 대신 조건 평가 결과를 `usize::from(is_valid & (val > threshold))` (`0` 또는 `1`)로 변환한 뒤, 출력 배열에 **`out_sel[out_len] = row_idx; out_len += keep;`** 형태로 무조건 쓰고 커서만 조건부로 증가시키면 컴파일러가 분기 점프 대신 조건 이동 명령(`CMOV` / `CSEL`)으로 변환해 분기 예측 실패를 없앱니다.
   * 또한 살아남은 행의 데이터를 즉시 새 버퍼로 복사(`memcpy`)하지 않고, 유효한 행 인덱스만 담은 **`SelectionVector` (`Vec<u32>`)**만 다음 연산자에게 넘깁니다.
2. **Late Materialization (지연 컬럼 조립):**
   * `SELECT user_id, heavy_payload FROM events WHERE status = 'ERR' AND latency_ms > 5000` 쿼리를 처리할 때, 조기 조립 방식은 스캔 단계부터 `user_id`와 수 `KB`짜리 `heavy_payload` 문자열까지 전부 디코딩해 배치로 합친 뒤 필터를 적용합니다. 조건 통과율이 `0.2%`라면 `99.8%` 행의 무거운 `heavy_payload` 디코딩과 메모리 복사가 전부 헛수고가 됩니다.
   * **Late Materialization 파이프라인**은 실행 순서를 역전시킵니다.
     1. 먼저 가장 값비싼 비용 없이 좁힐 수 있는 필터 컬럼(`status`, 사전+RLE)을 압축 상태에서 바로 평가해 **1차 `SelectionVector`**를 만듭니다.
     2. 다음 필터 컬럼(`latency_ms`)은 전체 행이 아니라 **1차 `SelectionVector`에 남아 있는 행 오프셋만** 골라 검사해 **`SelectionVector`를 더욱 축소**합니다.
     3. 모든 조건을 통과한 최종 소수의 행 번호(`SelectionVector`)에 대해서만 비로소 `user_id`와 무거운 `heavy_payload` 컬럼을 읽어 결과 튜플로 **지연 조립(Materialize)**합니다.

```rust
/// 필터를 통과한 행 번호만 담는 Selection Vector.
/// 실제 데이터를 복사하지 않고 살아남은 행의 오프셋만 다음 연산자에 전달합니다.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct SelectionVector {
    pub indices: Vec<u32>,
}

impl SelectionVector {
    pub fn with_capacity(cap: usize) -> Self {
        Self {
            indices: Vec::with_capacity(cap),
        }
    }

    pub fn len(&self) -> usize {
        self.indices.len()
    }

    pub fn is_empty(&self) -> bool {
        self.indices.is_empty()
    }
}

/// 분기 없는(Branchless) 초기 필터링 커널:
/// 선택도가 ~50%인 무작위 데이터에서도 조건 점프 대신 CMOV 유도 패턴으로 파이프라인 플러시를 방지합니다.
pub fn filter_gt_i64_branchless(
    values: &[i64],
    valid_flags: &[bool],
    threshold: i64,
    out_sel: &mut SelectionVector,
) {
    assert_eq!(values.len(), valid_flags.len());
    out_sel.indices.resize(values.len(), 0);
    let mut out_len = 0usize;

    for (row_idx, (&val, &is_valid)) in values.iter().zip(valid_flags.iter()).enumerate() {
        // 단락 평가(&&) 대신 비트 AND(&)를 사용해 조건 분기 점프를 제거
        let keep = usize::from(is_valid & (val > threshold));
        out_sel.indices[out_len] = row_idx as u32;
        out_len += keep;
    }
    out_sel.indices.truncate(out_len);
}

/// 기존 Selection Vector 위에 후속 조건을 적용해 후보 행만 선택적으로 좁힙니다.
pub fn filter_gt_i64_with_sel_branchless(
    values: &[i64],
    valid_flags: &[bool],
    in_sel: &SelectionVector,
    threshold: i64,
    out_sel: &mut SelectionVector,
) {
    assert_eq!(values.len(), valid_flags.len());
    out_sel.indices.resize(in_sel.len(), 0);
    let mut out_len = 0usize;

    for &row_idx in &in_sel.indices {
        let idx = row_idx as usize;
        let keep = usize::from(valid_flags[idx] & (values[idx] > threshold));
        out_sel.indices[out_len] = row_idx;
        out_len += keep;
    }
    out_sel.indices.truncate(out_len);
}

/// Dictionary + RLE로 인코딩된 상태 컬럼
#[derive(Debug, Clone)]
pub struct RleDictStatusColumn {
    pub dictionary: Vec<String>,
    pub runs: Vec<(u32, usize)>, // (dict_code, count)
}

impl RleDictStatusColumn {
    /// 문자열 복원 없이 사전 코드 일치 여부만 평가해 초기 Selection Vector를 생성합니다.
    pub fn filter_eq_into(&self, target: &str, out_sel: &mut SelectionVector) {
        out_sel.indices.clear();
        let Some(target_code) = self.dictionary.iter().position(|s| s == target) else {
            return;
        };
        let target_code = target_code as u32;

        let mut row_cursor = 0usize;
        for &(code, count) in &self.runs {
            if code == target_code {
                out_sel
                    .indices
                    .extend((row_cursor as u32)..((row_cursor + count) as u32));
            }
            row_cursor += count;
        }
    }
}

/// 무거운 가변 길이 페이로드 컬럼(Offset + Flat Bytes)
#[derive(Debug, Clone)]
pub struct FlatStringColumn {
    pub offsets: Vec<u32>,
    pub data: Vec<u8>,
}

impl FlatStringColumn {
    pub fn from_slice(items: &[&str]) -> Self {
        let mut offsets = Vec::with_capacity(items.len() + 1);
        let mut data = Vec::new();
        offsets.push(0);
        for &s in items {
            data.extend_from_slice(s.as_bytes());
            offsets.push(data.len() as u32);
        }
        Self { offsets, data }
    }

    pub fn materialize_at(&self, row_idx: usize) -> &str {
        let start = self.offsets[row_idx] as usize;
        let end = self.offsets[row_idx + 1] as usize;
        std::str::from_utf8(&self.data[start..end]).expect("valid utf-8")
    }
}

/// Late Materialization 실행 엔진용 컬럼형 Row Group 테이블
#[derive(Debug, Clone)]
pub struct EventRowGroup {
    pub row_count: usize,
    pub status: RleDictStatusColumn,
    pub latency_ms: Vec<i64>,
    pub latency_valid: Vec<bool>,
    pub user_id: Vec<u64>,
    pub heavy_payload: FlatStringColumn,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MaterializedRow {
    pub user_id: u64,
    pub payload: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ExecutionStats {
    pub total_rows: usize,
    pub after_status_filter: usize,
    pub after_latency_filter: usize,
    pub materialized_payload_bytes: usize,
    pub total_payload_bytes: usize,
}

/// `SELECT user_id, heavy_payload FROM events WHERE status = ? AND latency_ms > ?`
/// 조기 조립 없이 Selection Vector만 전파하다가 최종 통과 행에만 `user_id`·`heavy_payload`를 조립합니다.
pub fn execute_late_materialized_query(
    rg: &EventRowGroup,
    target_status: &str,
    min_latency_ms: i64,
) -> (Vec<MaterializedRow>, ExecutionStats) {
    let mut sel_status = SelectionVector::with_capacity(rg.row_count);
    let mut sel_final = SelectionVector::with_capacity(rg.row_count);

    // 1단계: 압축된 status 컬럼에서 직접 1차 Selection Vector 생성
    rg.status.filter_eq_into(target_status, &mut sel_status);

    // 2단계: 살아남은 행 번호에 대해서만 latency_ms를 분기 없이 검사
    filter_gt_i64_with_sel_branchless(
        &rg.latency_ms,
        &rg.latency_valid,
        &sel_status,
        min_latency_ms,
        &mut sel_final,
    );

    // 3단계: Late Materialization — 모든 필터를 통과한 행만 무거운 payload·user_id를 조립
    let mut rows = Vec::with_capacity(sel_final.len());
    let mut materialized_payload_bytes = 0usize;
    for &row_idx in &sel_final.indices {
        let idx = row_idx as usize;
        let payload = rg.heavy_payload.materialize_at(idx);
        materialized_payload_bytes += payload.len();
        rows.push(MaterializedRow {
            user_id: rg.user_id[idx],
            payload: payload.to_string(),
        });
    }

    let stats = ExecutionStats {
        total_rows: rg.row_count,
        after_status_filter: sel_status.len(),
        after_latency_filter: sel_final.len(),
        materialized_payload_bytes,
        total_payload_bytes: rg.heavy_payload.data.len(),
    };

    (rows, stats)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn branchless_filter_and_late_materialization() {
        // 1,000행 중 status="ERR"은 10행, 그중 latency > 5000은 2행만 존재
        let total = 1000usize;
        let mut latencies = vec![100i64; total];
        let latency_valid = vec![true; total];
        let user_ids: Vec<u64> = (0..total as u64).map(|i| 10_000 + i).collect();
        let payloads: Vec<String> = (0..total)
            .map(|i| format!("{{\"trace\":\"event-{i:04}-large-json-payload\"}}"))
            .collect();
        let payload_refs: Vec<&str> = payloads.iter().map(|s| s.as_str()).collect();

        latencies[502] = 6200;
        latencies[507] = 8400;

        let rg = EventRowGroup {
            row_count: total,
            status: RleDictStatusColumn {
                dictionary: vec!["OK".into(), "ERR".into()],
                runs: vec![(0, 500), (1, 10), (0, 490)], // 500..510만 ERR
            },
            latency_ms: latencies,
            latency_valid,
            user_id: user_ids,
            heavy_payload: FlatStringColumn::from_slice(&payload_refs),
        };

        let (rows, stats) = execute_late_materialized_query(&rg, "ERR", 5000);
        assert_eq!(rows.len(), 2);
        assert_eq!(rows[0].user_id, 10_502);
        assert_eq!(rows[1].user_id, 10_507);

        // 1,000행 중 10행만 latency를 읽고, 단 2행의 payload만 조립함
        assert_eq!(stats.after_status_filter, 10);
        assert_eq!(stats.after_latency_filter, 2);
        assert!(stats.materialized_payload_bytes * 400 < stats.total_payload_bytes);

        // 독립 분기 없는 필터 커널 검증
        let mut sel = SelectionVector::default();
        filter_gt_i64_branchless(&[10, 50, 20, 80], &[true, false, true, true], 15, &mut sel);
        assert_eq!(sel.indices, vec![2, 3]); // index 1은 NULL(false)이므로 제외
    }
}
```

**실무 선택 기준 및 함정**
* **선택 기준 (조건 평가 순서와 선택도 임계치):** 다중 `AND` 필터는 가장 적은 비용으로 행을 가장 많이 탈락시키는 **저비용·저선택도(높은 필터링 비율) 컬럼부터 평가**해 `SelectionVector`를 빠르게 줄여야 합니다. 반대로 어떤 필터를 통과한 행이 너무 희소해지면(예: 배치의 `5%` 미만) 이후 다단계 조인·해시 프로브 시 간접 인덱스 조회(Gather) 비용이 누적되므로, 임계치 이하에서 버퍼를 한 번 조밀하게 압축(Compaction/Copy)하는 적응형 전환이 유리합니다.
* **면접·실무 함정 (고선택도 쿼리에서의 Late Materialization 역효과):** `WHERE` 조건이 전체 행의 `80~90%` 이상을 통과시키는 경우, Selection Vector를 타고 페이지 내부를 띄엄띄엄 역참조(Random Gather)하거나 비연속 Page 오프셋을 조각조각 읽는 비용이 순차 스캔·조기 조립보다 오히려 커질 수 있습니다. 따라서 옵티마이저는 추정 선택도가 높은(거의 다 통과하는) 컬럼에서는 순차 스캔 경로를 선택합니다.

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **벡터화 배치 크기** | L1/L2 캐시 적정 크기(`1K~4K`행) 단위로 연산자 간 전달해 호출 상각 및 캐시 히트 유지 | Column-at-a-Time으로 수억 행 중간 벡터 생성 시 L3 캐시 초과 및 메모리 스파이크(OOM) | `2,048`행 등 고정 배치 크기 유지, 파이프라인 내 즉시 소비 후 버퍼 재사용 |
| **Arrow식 레이아웃 & Bitmap** | 원시값 연속 배열과 행당 `1bit` `ValidityBitmap` 분리, `u64` 워드 `&`로 64행 동시 NULL 전파 | `Vec<Option<T>>` 패딩으로 메모리 2배 낭비 및 `String` 행별 힙 할당으로 GC·할당자 병목 | 값 버퍼 + 비트맵 분리, 문자열은 `offsets` + 평탄 `data` 버퍼(또는 `StringView`)로 통합 |
| **분기 없는 Selection Vector** | `keep = usize::from(cond)` 기반 조건 이동으로 점프 제거, 살아남은 행 번호만 전파 | `50%` 내외 무작위 필터에서 `if` 분기 예측 실패가 누적되어 CPU 파이프라인 플러시 반복 | 비트 연산(`&` \| `usize::from`)으로 분기 제거, 데이터 복사 대신 인덱스 벡터만 전달 |
| **Late Materialization** | 필터 컬럼만 먼저 평가해 `SelectionVector`를 좁힌 뒤 최종 통과 행만 페이로드 조립 | `SELECT *` 또는 고비용 JSON 컬럼을 스캔 시작 시 조기 조립해 대다수 버릴 데이터까지 디코딩 | 선택도 낮은 필터 선행 배치, 최종 프로젝션 직전까지 무거운 컬럼 디코딩·조립 지연 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 한 행씩 처리하는 Volcano 모델보다 한 번에 전체 컬럼을 다 계산하는 방식이 항상 빠른 것은 아닌가요?**
>   **A.** 전체 컬럼을 한 번에 계산하면 중간 결과 벡터가 CPU L2/L3 캐시를 초과해 연산자 단계마다 느린 DRAM 왕복 대역폭 병목과 OOM을 유발하므로, `1,024~4,096`행처럼 L1/L2 캐시에 들어오는 고정 크기 배치 단위로 파이프라인을 흘리는 벡터화 실행이 실측 성능에서 유리합니다.
> * **Q. `Vec<Option<i64>>` 대신 값 배열과 `ValidityBitmap`을 분리하는 구체적인 이유는 무엇인가요?**
>   **A.** `Option<i64>`는 태그와 정렬 패딩 때문에 원소당 `16B`를 차지해 메모리 사용량이 2배가 되고 SIMD 적재 보폭이 흐트러지지만, 값 배열(`8B` 연속 배치)과 `1bit` 비트맵을 분리하면 순수 산술 루프의 자동 벡터화와 `u64` 워드 단위 비트 AND(`64행` 동시 NULL 전파)가 가능해집니다.
> * **Q. Late Materialization이 오히려 성능을 떨어뜨리는 경우는 언제인가요?**
>   **A.** `WHERE` 조건의 통과율이 `80~90%` 이상으로 높을 때는 대부분의 행을 결국 다 조립해야 하므로 Selection Vector를 경유한 비연속 오프셋 조회 비용이 순차 스캔과 조기 조립보다 커질 수 있습니다.

---

# Part 3. 대규모 텔레메트리 수집용 분산 Append-Only 로그 파이프라인

## 구획 5. 분산 로그 세그먼트 물리 구조와 파티션 순서·내구성 불변식 (`8.3 → 9.1`)

---

<a id="append-only-log-segments-and-sparse-index"></a>
### `8.3` [Bridge 3] 불변 Append-Only 로그 세그먼트(`.log` + 희소 오프셋 인덱스 이분 탐색 + 보존/컴팩션)

> **선행 기저:** Part 1과 Part 2에서 살펴본 단일 노드의 OLTP WAL(순차 기록으로 무작위 디스크 탐색 회피)과 LSM-Tree 불변 SSTable(희소 인덱스와 컴팩션으로 쓰기 증폭·공간 회수 제어) 원리는 분산 스트리밍 로그 엔진(Kafka, Redpanda 등)의 파티션 디스크 레이아웃으로 그대로 확장됩니다. 이 절에서는 그 단일 노드 저장소 기저를 다중 소비자·고처리량 텔레메트리 파이프라인의 물리 세그먼트로 연결합니다.

초당 수백만 건의 텔레메트리 이벤트를 B+Tree 기반 테이블에 무작위 `INSERT`·`DELETE`하면, 레코드 크기와 무관하게 페이지 분할과 랜덤 I/O가 누적되어 디스크 대역폭이 곧바로 포화됩니다. 반면 분산 로그 브로커는 각 파티션을 고정 크기 한도(예: `1 GB`) 또는 시간 한도마다 분할되는 **불변 세그먼트(Immutable Segment)**의 연속으로 관리합니다. 모든 신규 쓰기는 오직 가장 끝의 **활성 세그먼트(Active Segment)** 꼬리에 순차 추가(`O(1)`)되며, 회전(Roll)된 과거 세그먼트는 읽기 전용이 되어 OS 페이지 캐시에 장기간 상주하고, 소비자에게 전달할 때는 커널 공간에서 소켓으로 직접 복사하는 `sendfile`(Zero-Copy) 경로를 탈 수 있습니다.

**물리 파일 3종과 희소 오프셋 인덱스(Sparse Index)의 공간·시간 절충**

단일 파티션 디렉터리 내부의 각 세그먼트는 시작 오프셋을 20자리 `0` 패딩 파일명으로 공유하는 파일 쌍으로 구성됩니다.

| 파일 확장자 | 저장 내용 | 탐색 복잡도 및 메모리 효율 | 실무 설계 포인트 |
| :--- | :--- | :--- | :--- |
| **`.log`** | `[Offset \| Timestamp \| Len \| CRC \| Payload]` 순차 레코드 본문 | 순차 읽기 대역폭 극대화 | `log.segment.bytes`(기본 `1 GB`) 도달 시 닫고 새 세그먼트 회전 |
| **`.index`** | `(상대 오프셋 4B, 물리 바이트 위치 4B)` 고정 `8B` 희소 매핑 | 이분 탐색 `O(log M)` + 소규모 순차 스캔 | `index.interval.bytes`(기본 `4 KB`)마다 1개만 기록해 메모리·`mmap` 상주량 최소화 |
| **`.timeindex`** | `(최대 타임스탬프 8B, 상대 오프셋 4B)` 매핑 | 시점 기반 재생(`offsetsForTimes`) `O(log M)` | 시간 조회 후 `.index`를 다시 타서 `.log`의 물리 바이트 위치를 확정 |

모든 레코드마다 인덱스를 붙이는 밀집 인덱스(Dense Index)를 쓰지 않는 이유는 메모리 점유율 때문입니다. `4 KB`마다 단 `8 B` 엔트리 하나만 기록하면 `1 GB` 세그먼트 전체를 인덱싱해도 `.index` 파일 크기가 약 `2 MB`에 불과하므로, 브로커는 `.index` 파일을 통째로 메모리에 올려 두고 이분 탐색으로 목표 오프셋 직전의 물리 위치를 `O(log M)`에 좁힌 뒤, 최대 `4 KB` 이내만 `.log`에서 순차 스캔해 레코드를 찾아냅니다.

**보존(Retention) vs 컴팩션(Log Compaction)의 데이터 수명 모델**

| 정리 전략 | 삭제·유지 기준 | 물리 실행 비용 | 적합한 텔레메트리·이벤트 워크로드 |
| :--- | :--- | :--- | :--- |
| **시간·용량 기반 보존 (`delete`)** | `retention.ms` 또는 `retention.bytes` 초과한 **닫힌 세그먼트 통째 삭제** | `O(1)` 파일 언링크(조각 모음 불필요) | 원시 메트릭, 액세스 로그, 단기 추적 스팬 등 시계열 스트림 |
| **키 기반 컴팩션 (`compact`)** | 동일 `Key`의 **가장 최신 오프셋 값만 유지**, 과거 버전 제거 | 백그라운드 스레드 세그먼트 재작성(디스크·CPU 소비) | 디바이스 최신 상태 스냅샷, 설정 변경 CDC, 컨슈머 오프셋(`__consumer_offsets`) |

컴팩션 대상 토픽에서 특정 키를 논리적으로 삭제하려면 값이 비어 있거나 `nil`인 **Tombstone 레코드**를 추가해야 합니다. 브로커는 즉시 Tombstone을 지우지 않고 `delete.retention.ms` 유예 기간 동안 유지하여, 지연된 컨슈머도 해당 키의 삭제 사실을 관측한 뒤에야 최종 물리 제거를 수행합니다.

```go
package logsegment

import (
	"encoding/binary"
	"errors"
	"fmt"
	"hash/crc32"
	"os"
	"path/filepath"
	"sort"
	"sync"
	"time"
)

const (
	// 레코드 헤더: Offset(8B) + Timestamp(8B) + KeyLen(4B) + ValLen(4B) + CRC32(4B) = 28B
	recordHeaderSize = 28
	// 희소 인덱스 엔트리: RelativeOffset(4B) + PhysicalPosition(4B) = 8B
	indexEntrySize = 8
)

var (
	ErrOffsetNotFound = errors.New("offset not found in log")
	ErrCorruptRecord  = errors.New("record checksum mismatch")
)

type Record struct {
	Offset    uint64
	Timestamp int64
	Key       []byte
	Value     []byte
}

type IndexEntry struct {
	RelOffset uint32
	Position  uint32
}

type Segment struct {
	BaseOffset         uint64
	NextOffset         uint64
	LastModified       time.Time
	logPath            string
	indexPath          string
	logFile            *os.File
	indexFile          *os.File
	logSize            int64
	bytesSinceLastIdx  int64
	indexIntervalBytes int64
	entries            []IndexEntry // 희소 인덱스 메모리 캐시(실무에서는 mmap으로 OS 페이지 캐시 직결)
}

func OpenSegment(dir string, baseOffset uint64, indexIntervalBytes int64) (*Segment, error) {
	logPath := filepath.Join(dir, fmt.Sprintf("%020d.log", baseOffset))
	idxPath := filepath.Join(dir, fmt.Sprintf("%020d.index", baseOffset))

	lf, err := os.OpenFile(logPath, os.O_CREATE|os.O_RDWR|os.O_APPEND, 0o644)
	if err != nil {
		return nil, err
	}
	ixf, err := os.OpenFile(idxPath, os.O_CREATE|os.O_RDWR|os.O_APPEND, 0o644)
	if err != nil {
		_ = lf.Close()
		return nil, err
	}

	info, err := lf.Stat()
	if err != nil {
		_ = lf.Close()
		_ = ixf.Close()
		return nil, err
	}

	entries, err := loadIndexEntries(ixf)
	if err != nil {
		_ = lf.Close()
		_ = ixf.Close()
		return nil, err
	}

	seg := &Segment{
		BaseOffset:         baseOffset,
		NextOffset:         baseOffset,
		LastModified:       info.ModTime(),
		logPath:            logPath,
		indexPath:          idxPath,
		logFile:            lf,
		indexFile:          ixf,
		logSize:            info.Size(),
		indexIntervalBytes: indexIntervalBytes,
		entries:            entries,
	}
	if err := seg.recoverNextOffset(); err != nil {
		_ = seg.Close()
		return nil, err
	}
	return seg, nil
}

func loadIndexEntries(f *os.File) ([]IndexEntry, error) {
	info, err := f.Stat()
	if err != nil {
		return nil, err
	}
	count := info.Size() / indexEntrySize
	entries := make([]IndexEntry, 0, count)
	buf := make([]byte, indexEntrySize)
	for i := int64(0); i < count; i++ {
		if _, err := f.ReadAt(buf, i*indexEntrySize); err != nil {
			return nil, err
		}
		entries = append(entries, IndexEntry{
			RelOffset: binary.BigEndian.Uint32(buf[0:4]),
			Position:  binary.BigEndian.Uint32(buf[4:8]),
		})
	}
	return entries, nil
}

func (s *Segment) recoverNextOffset() error {
	if s.logSize == 0 {
		s.NextOffset = s.BaseOffset
		return nil
	}
	var scanPos int64
	if len(s.entries) > 0 {
		scanPos = int64(s.entries[len(s.entries)-1].Position)
	}
	for scanPos < s.logSize {
		rec, n, err := s.readRecordAt(scanPos)
		if err != nil {
			return err
		}
		s.NextOffset = rec.Offset + 1
		scanPos += int64(n)
	}
	return nil
}

func (s *Segment) Append(key, value []byte, ts int64) (uint64, error) {
	offset := s.NextOffset
	writePos := s.logSize

	frame := encodeRecord(offset, ts, key, value)
	if _, err := s.logFile.Write(frame); err != nil {
		return 0, err
	}
	s.logSize += int64(len(frame))
	s.bytesSinceLastIdx += int64(len(frame))
	s.NextOffset++
	s.LastModified = time.UnixMilli(ts)

	// 바이트 간격 임계치(indexIntervalBytes) 도달 시에만 희소 인덱스 엔트리 기록
	if len(s.entries) == 0 || s.bytesSinceLastIdx >= s.indexIntervalBytes {
		entry := IndexEntry{
			RelOffset: uint32(offset - s.BaseOffset),
			Position:  uint32(writePos),
		}
		var idxBuf [indexEntrySize]byte
		binary.BigEndian.PutUint32(idxBuf[0:4], entry.RelOffset)
		binary.BigEndian.PutUint32(idxBuf[4:8], entry.Position)
		if _, err := s.indexFile.Write(idxBuf[:]); err != nil {
			return 0, err
		}
		s.entries = append(s.entries, entry)
		s.bytesSinceLastIdx = 0
	}
	return offset, nil
}

// Read는 희소 인덱스 이분 탐색으로 시작 위치를 찾은 뒤 .log 파일을 순차 스캔
func (s *Segment) Read(targetOffset uint64) (Record, error) {
	if targetOffset < s.BaseOffset || targetOffset >= s.NextOffset {
		return Record{}, ErrOffsetNotFound
	}
	rel := uint32(targetOffset - s.BaseOffset)

	idx := sort.Search(len(s.entries), func(i int) bool {
		return s.entries[i].RelOffset > rel
	})
	var scanPos int64
	if idx > 0 {
		scanPos = int64(s.entries[idx-1].Position)
	}

	for scanPos < s.logSize {
		rec, n, err := s.readRecordAt(scanPos)
		if err != nil {
			return Record{}, err
		}
		if rec.Offset == targetOffset {
			return rec, nil
		}
		if rec.Offset > targetOffset {
			break
		}
		scanPos += int64(n)
	}
	return Record{}, ErrOffsetNotFound
}

func (s *Segment) ScanAll() ([]Record, error) {
	var out []Record
	var pos int64
	for pos < s.logSize {
		rec, n, err := s.readRecordAt(pos)
		if err != nil {
			return nil, err
		}
		out = append(out, rec)
		pos += int64(n)
	}
	return out, nil
}

func (s *Segment) readRecordAt(pos int64) (Record, int, error) {
	var hdr [recordHeaderSize]byte
	if _, err := s.logFile.ReadAt(hdr[:], pos); err != nil {
		return Record{}, 0, err
	}
	offset := binary.BigEndian.Uint64(hdr[0:8])
	ts := int64(binary.BigEndian.Uint64(hdr[8:16]))
	keyLen := binary.BigEndian.Uint32(hdr[16:20])
	valLen := binary.BigEndian.Uint32(hdr[20:24])
	storedCRC := binary.BigEndian.Uint32(hdr[24:28])

	payload := make([]byte, keyLen+valLen)
	if len(payload) > 0 {
		if _, err := s.logFile.ReadAt(payload, pos+recordHeaderSize); err != nil {
			return Record{}, 0, err
		}
	}
	if crc32.ChecksumIEEE(payload) != storedCRC {
		return Record{}, 0, ErrCorruptRecord
	}

	return Record{
		Offset:    offset,
		Timestamp: ts,
		Key:       payload[:keyLen],
		Value:     payload[keyLen:],
	}, recordHeaderSize + int(keyLen+valLen), nil
}

func encodeRecord(offset uint64, ts int64, key, val []byte) []byte {
	total := recordHeaderSize + len(key) + len(val)
	buf := make([]byte, total)
	binary.BigEndian.PutUint64(buf[0:8], offset)
	binary.BigEndian.PutUint64(buf[8:16], uint64(ts))
	binary.BigEndian.PutUint32(buf[16:20], uint32(len(key)))
	binary.BigEndian.PutUint32(buf[20:24], uint32(len(val)))

	copy(buf[recordHeaderSize:], key)
	copy(buf[recordHeaderSize+len(key):], val)
	binary.BigEndian.PutUint32(buf[24:28], crc32.ChecksumIEEE(buf[recordHeaderSize:]))
	return buf
}

func (s *Segment) Sync() error {
	return errors.Join(s.logFile.Sync(), s.indexFile.Sync())
}

func (s *Segment) Close() error {
	return errors.Join(s.logFile.Close(), s.indexFile.Close())
}

type Log struct {
	mu                 sync.RWMutex
	dir                string
	maxSegmentBytes    int64
	indexIntervalBytes int64
	segments           []*Segment
}

func OpenLog(dir string, maxSegmentBytes, indexIntervalBytes int64) (*Log, error) {
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return nil, err
	}
	seg, err := OpenSegment(dir, 0, indexIntervalBytes)
	if err != nil {
		return nil, err
	}
	return &Log{
		dir:                dir,
		maxSegmentBytes:    maxSegmentBytes,
		indexIntervalBytes: indexIntervalBytes,
		segments:           []*Segment{seg},
	}, nil
}

func (l *Log) Append(key, value []byte) (uint64, error) {
	l.mu.Lock()
	defer l.mu.Unlock()

	active := l.segments[len(l.segments)-1]
	if active.logSize >= l.maxSegmentBytes {
		if err := active.Sync(); err != nil {
			return 0, err
		}
		nextSeg, err := OpenSegment(l.dir, active.NextOffset, l.indexIntervalBytes)
		if err != nil {
			return 0, err
		}
		l.segments = append(l.segments, nextSeg)
		active = nextSeg
	}
	return active.Append(key, value, time.Now().UnixMilli())
}

func (l *Log) Read(offset uint64) (Record, error) {
	l.mu.RLock()
	defer l.mu.RUnlock()

	idx := sort.Search(len(l.segments), func(i int) bool {
		return l.segments[i].BaseOffset > offset
	})
	if idx == 0 {
		return Record{}, ErrOffsetNotFound
	}
	return l.segments[idx-1].Read(offset)
}

// EnforceRetention는 활성 세그먼트를 제외한 과거 세그먼트 중 보존 기간을 초과한 파일을 O(1) 언링크
func (l *Log) EnforceRetention(now time.Time, maxAge time.Duration) (int, error) {
	l.mu.Lock()
	defer l.mu.Unlock()

	deleted := 0
	for len(l.segments) > 1 {
		oldest := l.segments[0]
		if now.Sub(oldest.LastModified) <= maxAge {
			break
		}
		_ = oldest.Close()
		if err := errors.Join(os.Remove(oldest.logPath), os.Remove(oldest.indexPath)); err != nil {
			return deleted, err
		}
		l.segments = l.segments[1:]
		deleted++
	}
	return deleted, nil
}

// CompactClosedSegments는 닫힌 불변 세그먼트들을 키 기준 최신 레코드만 남긴 새 세그먼트로 교체
func (l *Log) CompactClosedSegments() error {
	l.mu.Lock()
	defer l.mu.Unlock()

	if len(l.segments) <= 1 {
		return nil
	}
	closed := l.segments[:len(l.segments)-1]
	active := l.segments[len(l.segments)-1]

	latestOffsetByKey := make(map[string]uint64)
	var records []Record
	for _, seg := range closed {
		recs, err := seg.ScanAll()
		if err != nil {
			return err
		}
		for _, rec := range recs {
			records = append(records, rec)
			if len(rec.Key) > 0 {
				latestOffsetByKey[string(rec.Key)] = rec.Offset
			}
		}
	}

	tmpDir, err := os.MkdirTemp(l.dir, "compact-*")
	if err != nil {
		return err
	}
	defer func() { _ = os.RemoveAll(tmpDir) }()

	compacted, err := OpenSegment(tmpDir, closed[0].BaseOffset, l.indexIntervalBytes)
	if err != nil {
		return err
	}
	for _, rec := range records {
		if len(rec.Key) > 0 && latestOffsetByKey[string(rec.Key)] != rec.Offset {
			continue
		}
		if len(rec.Key) > 0 && len(rec.Value) == 0 {
			continue // 보존 유예 기간(delete.retention.ms)이 경과한 Tombstone 제거
		}
		compacted.NextOffset = rec.Offset
		if _, err := compacted.Append(rec.Key, rec.Value, rec.Timestamp); err != nil {
			_ = compacted.Close()
			return err
		}
	}
	compacted.NextOffset = active.BaseOffset
	if err := compacted.Sync(); err != nil {
		_ = compacted.Close()
		return err
	}
	_ = compacted.Close()

	for _, old := range closed {
		_ = old.Close()
		_ = os.Remove(old.logPath)
		_ = os.Remove(old.indexPath)
	}
	dstLog := filepath.Join(l.dir, filepath.Base(compacted.logPath))
	dstIdx := filepath.Join(l.dir, filepath.Base(compacted.indexPath))
	if err := os.Rename(compacted.logPath, dstLog); err != nil {
		return err
	}
	if err := os.Rename(compacted.indexPath, dstIdx); err != nil {
		return err
	}

	reopened, err := OpenSegment(l.dir, closed[0].BaseOffset, l.indexIntervalBytes)
	if err != nil {
		return err
	}
	reopened.NextOffset = active.BaseOffset
	l.segments = []*Segment{reopened, active}
	return nil
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 활성 세그먼트 회전 주기를 너무 작게(`10 MB` 등) 잡으면 열린 파일 디스크립터(FD)와 `mmap` 영역 수가 폭증해 `vm.max_map_count` 한도에 걸립니다. 반대로 너무 크게 잡으면 보존 기한(`retention.ms`) 만료 후에도 활성 세그먼트가 닫히지 않아 디스크 회수가 지연되므로 `512 MB ~ 1 GB` 수준을 표준으로 삼습니다.
* **디스크 I/O 오해:** 로그 브로커가 매 쓰기마다 `fsync()`를 강제하면 오히려 순차 쓰기 지연이 급증합니다. 실무에서는 OS 페이지 캐시에만 먼저 기록하고 다중 브로커 복제(ISR)로 내구성을 확보한 뒤, OS의 비동기 `pdflush`/`dirty_writeback`에 맡겨 배치 디스크 플러시를 유도합니다.

---

<a id="partition-ordering-and-isr-watermark"></a>
### `8.7` 파티션 키 해싱 전순서 불변식과 ISR(In-Sync Replicas) High Watermark 가시성 경계

분산 로그에서 **토픽(Topic) 전체의 전역 순서(Global Total Order)는 존재하지 않습니다.** 순서는 오직 단일 **파티션(Partition) 내부**에서만 성립합니다. 동일한 엔티티(`deviceId`, `tenantId`, `orderId`)의 상태 전이 이벤트가 서로 다른 파티션으로 흩어지면 네트워크·소비 속도 차이에 의해 `'생성'보다 '삭제'가 먼저 처리되는 순서 역전`이 발생합니다.

**파티션 키 해싱과 파티션 수 변경의 함정**

프로듀서는 레코드 키가 존재하면 결정적 해시(`hash(key) & 0x7fffffff % numPartitions`)로 파티션 번호를 고정하고, 키가 `nil`이면 배치 효율을 높이기 위해 Sticky Partitioner로 현재 배치가 찰 때까지 같은 파티션에 몰아 보냅니다.
* **주의할 함정:** 운영 도중 처리량을 늘리려고 토픽의 파티션 수 `N`을 `N + k`로 증설하면 모듈러 연산의 분모가 바뀌어, 기존 키의 해시 라우팅 위치가 일제히 이동합니다. 따라서 파티션 수를 변경한 직후 과도기에는 동일 키의 구버전 레코드(구 파티션)와 신버전 레코드(신 파티션)의 순서가 어긋날 수 있으므로, 엄격한 키 순서가 필요한 토픽은 초기 설계 시 예상 확장치를 반영해 파티션 수를 넉넉히 잡아야 합니다.
* **핫키(Hot Key) 편중:** 특정 대형 테넌트 키 하나에 전체 트래픽의 `40%`가 집중되면 해당 파티션 리더 브로커와 담당 컨슈머 1개만 포화됩니다. 인과 순서가 테넌트 단위까지 필요하지 않다면 복합 키(`tenantId:shardSlot`)로 세분화하여 부하를 분산해야 합니다.

**ISR(In-Sync Replicas), High Watermark(HW)와 Leader Epoch**

파티션의 내구성과 가시성은 **리더(Leader)**와 팔로워 집합 중 리더의 로그를 지연 한계(`replica.lag.time.max.ms`) 이내로 따라잡은 **ISR(In-Sync Replicas)** 상태에 의해 통제됩니다.

1. **LEO(Log End Offset):** 각 레플리카가 자신의 로컬 로그에 기록한 마지막 오프셋 + 1입니다.
2. **HW(High Watermark):** 현재 **ISR 집합에 속한 모든 레플리카의 LEO 중 최솟값**입니다. 컨슈머는 오직 `offset < HW`인 커밋 완료 레코드만 읽을 수 있고, `[HW, leaderLEO)` 구간의 미복제 레코드는 리더가 급사할 때 사라질 수 있으므로 외부에 노출하지 않습니다(**가시성 경계**).
3. **`acks`와 `min.insync.replicas` 조합:**
   * `acks=0`: 전송 즉시 성공 간주(메트릭 손실 허용 구간).
   * `acks=1`: 리더의 페이지 캐시에만 기록되면 성공 응답(리더 장애 시 유실 가능).
   * `acks=all(-1)` + `min.insync.replicas=2`(복제 계수 3 기준): 최소 2개 ISR에 복제될 때까지 대기합니다. 만약 장애로 ISR이 1개(리더 단독)만 남으면 브로커가 `NotEnoughReplicasException`으로 쓰기를 거부해 **데이터 유실과 가용성 중 정합성을 우선 수호**합니다.
4. **Leader Epoch와 로그 분기 절단:** 과거 방식에서는 팔로워가 재시작 후 HW 기준으로만 로그를 절단해 리더 교체 타이밍에 따라 복제된 레코드가 유실되거나 레플리카 간 로그 내용이 달라지는 분기(Divergence) 문제가 발생했습니다. 현대 브로커는 오프셋과 함께 단조 증가하는 **Leader Epoch**를 기록해, 새 리더 선출 시 팔로워가 `OffsetsForLeaderEpoch` 요청으로 정확한 분기점까지만 절단하도록 강제합니다.

```go
package replication

import (
	"errors"
	"hash/fnv"
	"sync"
	"time"
)

type AckMode int

const (
	AckNone   AckMode = 0
	AckLeader AckMode = 1
	AckAll    AckMode = -1
)

var (
	ErrNotEnoughReplicas = errors.New("not enough in-sync replicas")
	ErrOffsetNotVisible  = errors.New("offset is above high watermark")
)

type LogEntry struct {
	Offset  int64
	Epoch   int32
	Key     []byte
	Payload []byte
}

type ReplicaState struct {
	ID             string
	LEO            int64 // Log End Offset: 해당 레플리카가 기록한 다음 오프셋
	LastCaughtUpAt time.Time
}

// PartitionForKey는 동일 키를 항상 동일 파티션으로 매핑해 파티션 내 전순서(Total Order)를 보장
func PartitionForKey(key []byte, numPartitions int, fallbackCounter uint64) int {
	if numPartitions <= 1 {
		return 0
	}
	if len(key) == 0 {
		// 키가 없는 이벤트는 전순서가 필요 없으므로 스티키/라운드로빈 분산
		return int(fallbackCounter % uint64(numPartitions))
	}
	h := fnv.New32a()
	_, _ = h.Write(key)
	// 부호 비트 마스킹으로 음수 방지(Kafka Murmur2 파티셔너의 & 0x7fffffff와 동일 원리)
	return int(h.Sum32()&0x7fffffff) % numPartitions
}

type PartitionReplicaSet struct {
	mu             sync.RWMutex
	leaderID       string
	leaderEpoch    int32
	leaderLEO      int64
	highWatermark  int64
	maxLagDuration time.Duration
	followers      map[string]*ReplicaState
	isr            map[string]struct{}
	log            []LogEntry
}

func NewPartitionReplicaSet(leaderID string, followerIDs []string, maxLag time.Duration) *PartitionReplicaSet {
	now := time.Now()
	followers := make(map[string]*ReplicaState, len(followerIDs))
	isr := map[string]struct{}{leaderID: {}}
	for _, id := range followerIDs {
		followers[id] = &ReplicaState{ID: id, LEO: 0, LastCaughtUpAt: now}
		isr[id] = struct{}{}
	}
	return &PartitionReplicaSet{
		leaderID:       leaderID,
		leaderEpoch:    1,
		maxLagDuration: maxLag,
		followers:      followers,
		isr:            isr,
	}
}

// Produce는 ack 모드와 min.insync.replicas 불변식을 검사한 뒤 리더 로그에 추가
func (p *PartitionReplicaSet) Produce(ack AckMode, minISR int, key, payload []byte) (int64, error) {
	p.mu.Lock()
	defer p.mu.Unlock()

	if ack == AckAll && len(p.isr) < minISR {
		return -1, ErrNotEnoughReplicas
	}

	offset := p.leaderLEO
	p.log = append(p.log, LogEntry{
		Offset:  offset,
		Epoch:   p.leaderEpoch,
		Key:     append([]byte(nil), key...),
		Payload: append([]byte(nil), payload...),
	})
	p.leaderLEO++

	p.recomputeHighWatermarkLocked()
	return offset, nil
}

// FetchFromFollower는 팔로워의 복제 Fetch 요청을 처리하고 ISR 및 High Watermark를 갱신
func (p *PartitionReplicaSet) FetchFromFollower(followerID string, fetchOffset int64, now time.Time) ([]LogEntry, int64, error) {
	p.mu.Lock()
	defer p.mu.Unlock()

	st, ok := p.followers[followerID]
	if !ok {
		return nil, p.highWatermark, errors.New("unknown follower")
	}
	if fetchOffset > p.leaderLEO {
		fetchOffset = p.leaderLEO
	}
	st.LEO = fetchOffset
	if st.LEO == p.leaderLEO {
		st.LastCaughtUpAt = now
		p.isr[followerID] = struct{}{}
	}

	p.shrinkStaleISRLocked(now)
	p.recomputeHighWatermarkLocked()

	entries := make([]LogEntry, len(p.log[fetchOffset:]))
	copy(entries, p.log[fetchOffset:])
	return entries, p.highWatermark, nil
}

func (p *PartitionReplicaSet) shrinkStaleISRLocked(now time.Time) {
	for id, st := range p.followers {
		if st.LEO < p.leaderLEO && now.Sub(st.LastCaughtUpAt) > p.maxLagDuration {
			delete(p.isr, id)
		}
	}
}

// High Watermark는 현재 ISR 집합에 속한 모든 레플리카 LEO의 최솟값으로 결정
func (p *PartitionReplicaSet) recomputeHighWatermarkLocked() {
	minLEO := p.leaderLEO
	for id := range p.isr {
		if id == p.leaderID {
			continue
		}
		if st, ok := p.followers[id]; ok && st.LEO < minLEO {
			minLEO = st.LEO
		}
	}
	p.highWatermark = minLEO
}

// ConsumeVisible는 컨슈머에게 High Watermark 미만(Committed) 레코드만 노출하여 미복제 데이터 읽기 차단
func (p *PartitionReplicaSet) ConsumeVisible(fromOffset int64, maxRecords int) ([]LogEntry, error) {
	p.mu.RLock()
	defer p.mu.RUnlock()

	if fromOffset >= p.highWatermark {
		return nil, ErrOffsetNotVisible
	}
	end := fromOffset + int64(maxRecords)
	if end > p.highWatermark {
		end = p.highWatermark
	}
	out := make([]LogEntry, end-fromOffset)
	copy(out, p.log[fromOffset:end])
	return out, nil
}

// TruncateDivergent는 리더 교체 시 새 Leader Epoch 기준으로 분기된 미확정 테일을 절단
func (p *PartitionReplicaSet) TruncateDivergent(newEpoch int32, committedEndOffset int64) {
	p.mu.Lock()
	defer p.mu.Unlock()

	if committedEndOffset < int64(len(p.log)) {
		p.log = p.log[:committedEndOffset]
	}
	p.leaderEpoch = newEpoch
	p.leaderLEO = int64(len(p.log))
	if p.highWatermark > p.leaderLEO {
		p.highWatermark = p.leaderLEO
	}
}
```

**실무 선택 기준 및 함정**
* **UnClean Leader Election 금지:** `unclean.leader.election.enable=true`를 켜면 ISR 밖의 뒤처진 팔로워가 리더로 승격해 기존 커밋 데이터까지 덮어쓰는 대량 유실이 발생합니다. 장애 복구 시간보다 데이터 정합성이 우선인 금융·결제·감사 로그 파이프라인에서는 반드시 `false`를 유지해야 합니다.

---

<a id="idempotent-producer-and-delivery-semantics"></a>
### `9.1` 멱등 프로듀서(`PID + Seq`) 중복 차단과 전달 보장(At-least-once + 멱등 소비 vs EOS 경계)

네트워크 패킷 손실은 없었지만 브로커가 응답(`ACK`)을 돌려주는 찰나에 TCP 연결이 끊기면, 프로듀서는 기록 여부를 알 수 없어 배치를 재전송합니다. 이때 별도의 중복 제거 장치가 없으면 **단일 배치 재전송만으로 파티션에 동일 레코드가 2번 기록**되고, `max.in.flight.requests.per.connection > 1` 상태에서 앞선 배치만 실패 후 재전송되면 **배치 순서까지 뒤집힙니다.**

**멱등 프로듀서(Idempotent Producer)의 물리 상태 머신**

`enable.idempotence=true`를 활성화하면 브로커는 프로듀서 초기화 시 고유한 `64bit` **PID(Producer ID)**와 `Epoch`를 발급하고, 프로듀서는 파티션마다 독립적으로 `0`부터 `1`씩 증가하는 **Sequence Number(`Seq`)**를 배치 헤더에 실어 보냅니다.
* **브로커 검증 규칙:** 파티션 리더는 각 `PID`별로 최근 수락한 **최대 5개 배치의 `(BaseSeq, LastSeq, BaseOffset)` 메타데이터**를 메모리에 유지합니다.
  1. **중복(Duplicate):** 수신한 배치의 `(BaseSeq, LastSeq)`가 최근 5개 슬롯 안에 이미 존재하면 로그에 다시 쓰지 않고 기존 `BaseOffset`을 그대로 응답합니다.
  2. **순서 어긋남(`OutOfOrderSequence`):** `BaseSeq > expectedSeq`이면 중간 배치가 유실된 것이므로 브로커가 즉시 에러로 거부해, `max.in.flight.requests.per.connection <= 5` 범위 안에서도 순서 역전 없이 파이프라이닝 성능을 유지합니다.
  3. **좀비 펜싱(Epoch Fencing):** 동일 트랜잭션 ID를 가진 신규 프로듀서가 기동하면 `Epoch`를 올리고 구 `Epoch`의 지연 요청을 `ProducerFenced`로 차단합니다.

```go
package idempotent

import (
	"errors"
	"sync"
)

const maxInFlightWindow = 5 // Kafka Idempotent Producer 기본 슬라이딩 윈도우 크기

var (
	ErrOutOfOrderSequence = errors.New("out of order sequence number")
	ErrProducerFenced     = errors.New("producer fenced by newer epoch")
	ErrInvalidBatch       = errors.New("batch must contain at least one record")
)

type RecordBatch struct {
	PID     int64
	Epoch   int16
	BaseSeq int32
	Records [][]byte
}

type acceptedBatchMeta struct {
	baseSeq    int32
	lastSeq    int32
	baseOffset int64
}

type producerPartitionState struct {
	epoch  int16
	window []acceptedBatchMeta // 최근 5개 배치의 (BaseSeq, LastSeq, BaseOffset) 캐시
}

type PartitionIdempotenceLog struct {
	mu        sync.Mutex
	nextOff   int64
	records   [][]byte
	producers map[int64]*producerPartitionState
}

func NewPartitionIdempotenceLog() *PartitionIdempotenceLog {
	return &PartitionIdempotenceLog{
		producers: make(map[int64]*producerPartitionState),
	}
}

// AppendIdempotent는 (PID, Epoch, BaseSeq)를 검증하여 네트워크 재시도 중복 적재를 차단
func (l *PartitionIdempotenceLog) AppendIdempotent(batch RecordBatch) (baseOffset int64, deduplicated bool, err error) {
	if len(batch.Records) == 0 {
		return -1, false, ErrInvalidBatch
	}
	lastSeq := batch.BaseSeq + int32(len(batch.Records)) - 1

	l.mu.Lock()
	defer l.mu.Unlock()

	st, exists := l.producers[batch.PID]
	if !exists {
		if batch.BaseSeq != 0 {
			return -1, false, ErrOutOfOrderSequence
		}
		st = &producerPartitionState{epoch: batch.Epoch}
		l.producers[batch.PID] = st
	} else {
		if batch.Epoch < st.epoch {
			return -1, false, ErrProducerFenced
		}
		if batch.Epoch > st.epoch {
			// 새 Epoch 승격 시 시퀀스 윈도우 초기화(0번부터 재시작)
			if batch.BaseSeq != 0 {
				return -1, false, ErrOutOfOrderSequence
			}
			st.epoch = batch.Epoch
			st.window = nil
		}
	}

	// 1. 최근 5개 배치 윈도우 내 완전 일치 재시도이면 로그에 쓰지 않고 기존 오프셋 반환
	for _, entry := range st.window {
		if entry.baseSeq == batch.BaseSeq && entry.lastSeq == lastSeq {
			return entry.baseOffset, true, nil
		}
	}

	// 2. 기대 시퀀스 번호 검증(연속성 불변식: gap 차단)
	var expectedSeq int32
	if len(st.window) > 0 {
		expectedSeq = st.window[len(st.window)-1].lastSeq + 1
	}
	if batch.BaseSeq != expectedSeq {
		return -1, false, ErrOutOfOrderSequence
	}

	// 3. 정상 시퀀스: 로그에 순차 적재 후 5-슬롯 윈도우 갱신
	baseOffset = l.nextOff
	for _, r := range batch.Records {
		l.records = append(l.records, append([]byte(nil), r...))
		l.nextOff++
	}
	st.window = append(st.window, acceptedBatchMeta{
		baseSeq:    batch.BaseSeq,
		lastSeq:    lastSeq,
		baseOffset: baseOffset,
	})
	if len(st.window) > maxInFlightWindow {
		st.window = st.window[len(st.window)-maxInFlightWindow:]
	}
	return baseOffset, false, nil
}
```

**전달 보장 스펙트럼: `At-least-once + 멱등 소비` vs `Kafka EOS`의 적용 경계**

| 보장 모델 | 구현 메커니즘 | 실패·재시작 시 거동 | 실무 적용 경계 및 한계 |
| :--- | :--- | :--- | :--- |
| **At-most-once** | `acks=0` 또는 **처리 전 오프셋 선(先) 커밋** | 장애 시 유실 허용, 중복 없음 | 유실되어도 전체 추세가 유지되는 샘플링 텔레메트리·UI 클릭 로그 |
| **At-least-once + 멱등 소비** | `acks=all` + 처리 완료 후 오프셋 커밋 + 다운스트림 DB `UNIQUE(event_id)` / Upsert | 장애 시 재전송·재처리되나 **최종 상태가 중복 적용되지 않음** | 외부 DB, Redis, S3/OLAP 적재가 섞인 **대다수 백엔드·텔레메트리 실무 표준** |
| **브로커 트랜잭션 EOS** | 멱등 프로듀서 + Transaction Coordinator 2PC + `isolation.level=read_committed` (LSO 경계) | 중단된 트랜잭션 마커(`ABORT`)를 컨슈머가 건너뜀 | **오직 `Kafka → 변환 → Kafka` 순수 파이프라인 내부**에서만 성립 |

**실무 선택 기준 및 함정**
* **EOS(Exactly-Once Semantics)의 착각:** 브로커의 트랜잭션 EOS를 켜더라도 컨슈머가 외부 PostgreSQL이나 외부 결제 API에 기록한 뒤 오프셋을 커밋하는 사이에 프로세스가 죽으면 외부 부수 효과는 2PC에 묶이지 않으므로 중복 실행됩니다. 따라서 외부 저장소가 최종 목적지인 파이프라인에서는 무거운 트랜잭션 코디네이터 대신 **멱등 프로듀서(브로커 재시도 중복 차단) + `At-least-once` 소비 + 최종 저장소의 멱등 키(`event_id` 유니크 제약 또는 `ON CONFLICT DO NOTHING`)** 조합이 운영 단순성과 처리량 면에서 유리합니다.
* **프로듀서 재기동 한계:** 멱등 프로듀서의 `PID`는 프로듀서 프로세스가 완전히 죽었다 살아나면 새로 발급되므로, 애플리케이션 계층에서 동일 비즈니스 요청을 2번 발행하는 것까지 막아 주지는 않습니다.

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **로그 세그먼트·희소 인덱스** | 불변 `.log` 순차 추가 + `4 KB` 간격 `8 B` `.index` 이분 탐색 `O(log M)` + `O(1)` 세그먼트 단위 언링크 | 세그먼트 크기가 너무 작아 FD·`vm.max_map_count` 고갈, 컴팩션 시 Tombstone 조기 삭제로 구버전 부활 | `512 MB ~ 1 GB` 세그먼트 + `4 KB` 희소 인덱스 + `delete.retention.ms` Tombstone 유예 |
| **파티션 순서·ISR·HW** | `hash(key) % N` 파티션 내 전순서, `HW = min(ISR LEO)` 미만만 소비 노출, `acks=all` + `min.insync.replicas` | 파티션 수 증설로 키 라우팅 붕괴, `unclean.leader.election`으로 커밋 데이터 증발, 핫키 파티션 단독 포화 | 초기 파티션 여유 산정·복합 키 분산, `unclean` 비활성화, Leader Epoch 기반 분기 절단 |
| **멱등 프로듀서 (`PID + Seq`)** | 파티션별 최근 `5개` 배치 `(BaseSeq, LastSeq)` 윈도우 대조로 재시도 중복 차단·순서 보장 | 브로커 ACK 유실 재시도로 DB 이중 적재, `max.in.flight > 1`에서 순서 역전, 외부 DB 연동 시 EOS 맹신 | `enable.idempotence=true` + `max.in.flight <= 5` + 다운스트림 멱등 키(`UNIQUE` / Upsert) |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 파티션에 레코드가 수억 건 쌓였는데도 특정 오프셋 조회가 빠른 이유는 무엇인가요?**
>   **A.** 세그먼트 파일이 `BaseOffset` 순으로 정렬되어 있고 각 세그먼트의 `.index` 파일이 `4 KB` 간격의 희소 `(상대 오프셋, 바이트 위치)` 엔트리만 `mmap` 메모리에 올려 이분 탐색(`O(log M)`)으로 위치를 좁힌 뒤 최대 수 킬로바이트 이내만 순차 스캔하기 때문입니다.
> * **Q. `acks=all`로 설정했는데도 브로커 장애 시 데이터 유실이 발생할 수 있나요?**
>   **A.** 네, `min.insync.replicas`가 기본값 `1`로 남아 있으면 팔로워가 모두 떨어져 나가 리더 혼자 ISR에 남았을 때도 쓰기를 성공으로 응답한 뒤 리더가 급사하면 데이터가 유실되므로, 복제 계수 `3` 기준 `min.insync.replicas=2`와 `unclean.leader.election.enable=false`를 반드시 함께 설정해야 합니다.
> * **Q. 멱등 프로듀서(`enable.idempotence=true`)를 켜면 비즈니스 로직 레벨의 중복 메시지 발행도 막아 주나요?**
>   **A.** 아니요, 브로커가 기억하는 `PID + Seq` 상태는 프로듀서 단일 세션의 네트워크 재시도 중복만 차단하므로, 프로세스 재기동이나 상위 API의 중복 호출까지 막으려면 페이로드의 비즈니스 멱등 키(`event_id`)를 기반으로 컨슈머·저장소에서 중복을 걸러내야 합니다.

---

## 구획 6. 컨슈머 그룹 리밸런싱과 End-to-End 배압 · 부하 차단 (`9.5 → 10.0`)

---

<a id="consumer-group-cooperative-rebalancing"></a>
### `9.5` 컨슈머 리밸런싱 프로토콜(Eager STW 폭풍 vs Cooperative Sticky 점진 이관)과 오프셋 커밋 순서

파티션 1개는 한 시점에 컨슈머 그룹 내 **단 1개의 컨슈머 인스턴스**에만 소유됩니다(단, 서로 다른 컨슈머 그룹은 독립된 오프셋으로 동일 파티션을 동시에 읽을 수 있습니다). 컨슈머 파드가 배포·오토스케일링·장애로 증감하면 그룹 코디네이터(Group Coordinator)가 파티션 소유권을 재배치하는 **리밸런싱(Rebalancing)**을 발동합니다.

**Eager STW 폭풍 vs Cooperative Sticky 점진 이관**

| 리밸런싱 프로토콜 | 동작 흐름 | 중단 범위(Stop-The-World) | 실무 장애 패턴 |
| :--- | :--- | :--- | :--- |
| **Eager (`Range`/`RoundRobin`)** | `JoinGroup` 직전 **모든 컨슈머가 보유한 전 파티션을 일괄 반납**한 뒤 `SyncGroup`으로 전면 재할당 | **그룹 전체 소비 전면 정지** (파티션 수백 개 환경에서 수십 초 지연 스파이크) | 처리 지연 중 `max.poll.interval.ms` 초과 → 추가 탈퇴 → 연속 리밸런싱(**Rebalance Storm**) |
| **Cooperative Sticky** | 1차 라운드에서 **기존 소유권을 유지한 채 이동이 필요한 초과분만 선별 반납**, 2차 라운드에서 미할당분만 신규 멤버에 배분 | **이동 대상 파티션만 잠시 정지**, 나머지 파티션은 무중단 소비 지속 | 대역폭·지연 급증 없이 롤링 배포 및 오토스케일링 소화 (단, 구버전 클라이언트와 혼용 불가) |

**생존 신호(Heartbeat) vs 처리 한계(`max.poll.interval.ms`) 분리와 Static Membership**

* **두 타이머의 역할 분리:** 현대 컨슈머 클라이언트는 백그라운드 스레드에서 `heartbeat.interval.ms`(예: `3초`)마다 코디네이터에게 생존 신호를 보내 `session.timeout.ms`(예: `45초`) 안에 프로세스 다운을 감지합니다. 이와 별개로 메인 루프가 `poll()`을 호출한 뒤 다음 `poll()`을 호출하기까지 허용되는 최대 처리 시간이 `max.poll.interval.ms`(예: `5분`)입니다. 배치 건수가 너무 커서(`max.poll.records`) 처리 시간이 `max.poll.interval.ms`를 넘기면, 프로세스가 살아 있어도 코디네이터가 해당 컨슈머를 강제 축출하고 리밸런싱을 일으킵니다.
* **Static Membership (`group.instance.id`):** 쿠버네티스 파드 롤링 재시작처럼 수십 초 내로 동일 파드가 되돌아오는 경우 `group.instance.id`를 고정 부여하면, `session.timeout.ms` 만료 전까지 코디네이터가 파티션을 회수하지 않고 대기하므로 불필요한 리밸런싱을 대기 창 내부에서 방지할 수 있습니다.

**오프셋 커밋 순서 불변식: `Process-then-Commit`과 세대(Generation) 펜싱**

자동 커밋(`enable.auto.commit=true`)은 백그라운드 타이머(`5초`)가 아직 외부 DB에 반영하지 못한 레코드의 오프셋까지 미리 커밋해 버릴 수 있어 장애 재시작 시 데이터 유실(`At-most-once`)을 초래합니다. 반드시 자동 커밋을 끄고 **다운스트림 저장소 기록이 성공한 직후에만 `현재 오프셋 + 1`을 동기 커밋**해야 합니다. 만약 처리 도중 리밸런싱이 일어나 소유권을 잃은 좀비 컨슈머가 뒤늦게 오프셋을 커밋하려 들면, 코디네이터는 요청에 실린 **세대 번호(`Generation ID`)**가 최신 세대와 다름을 확인하고 `CommitFailedException`(Stale Generation)으로 거부합니다.

```go
package rebalance

import (
	"context"
	"errors"
	"slices"
	"sort"
	"sync"
)

var ErrStaleGeneration = errors.New("offset commit rejected: stale consumer generation")

// ComputeCooperativePlan은 기존 소유권을 최대한 유지하면서(Sticky) 불균형분만 1단계로 회수(Revoke)
func ComputeCooperativePlan(members []string, totalPartitions int, currentOwned map[string][]int) (revoke map[string][]int, target map[string][]int) {
	sortedMembers := slices.Clone(members)
	sort.Strings(sortedMembers)

	target = make(map[string][]int, len(sortedMembers))
	revoke = make(map[string][]int, len(sortedMembers))
	if len(sortedMembers) == 0 {
		return revoke, target
	}

	baseQuota := totalPartitions / len(sortedMembers)
	remainder := totalPartitions % len(sortedMembers)
	maxAllowed := make(map[string]int, len(sortedMembers))
	for i, m := range sortedMembers {
		maxAllowed[m] = baseQuota
		if i < remainder {
			maxAllowed[m]++
		}
	}

	assigned := make(map[int]string, totalPartitions)
	// 1단계: 기존 멤버가 보유한 파티션 중 정원 내 항목은 그대로 유지(무중단 처리 계속)
	for _, m := range sortedMembers {
		owned := slices.Clone(currentOwned[m])
		sort.Ints(owned)
		for _, p := range owned {
			if p < 0 || p >= totalPartitions {
				continue
			}
			if len(target[m]) < maxAllowed[m] {
				target[m] = append(target[m], p)
				assigned[p] = m
			} else {
				// 정원을 초과한 파티션만 1차 리밸런싱에서 회수 대상으로 지정
				revoke[m] = append(revoke[m], p)
			}
		}
	}

	// 2단계: 미할당 파티션을 여유 정원이 남은 멤버에게 배분(회수된 파티션은 오프셋 커밋 후 다음 라운드에 배정)
	revokedSet := make(map[int]struct{})
	for _, ps := range revoke {
		for _, p := range ps {
			revokedSet[p] = struct{}{}
		}
	}
	for p := 0; p < totalPartitions; p++ {
		if _, ok := assigned[p]; ok {
			continue
		}
		if _, pendingRevoke := revokedSet[p]; pendingRevoke {
			continue
		}
		for _, m := range sortedMembers {
			if len(target[m]) < maxAllowed[m] {
				target[m] = append(target[m], p)
				assigned[p] = m
				break
			}
		}
	}
	return revoke, target
}

type GroupCoordinator struct {
	mu         sync.Mutex
	generation int32
	offsets    map[int]int64
}

func NewGroupCoordinator(gen int32) *GroupCoordinator {
	return &GroupCoordinator{
		generation: gen,
		offsets:    make(map[int]int64),
	}
}

// CommitOffsets는 세대 번호(Generation)를 대조해 리밸런싱으로 축출된 좀비 컨슈머의 커밋을 차단
func (g *GroupCoordinator) CommitOffsets(gen int32, batch map[int]int64) error {
	g.mu.Lock()
	defer g.mu.Unlock()

	if gen != g.generation {
		return ErrStaleGeneration
	}
	for p, nextOff := range batch {
		g.offsets[p] = nextOff
	}
	return nil
}

// RunPollLoop은 '처리 완료 후 동기 커밋(Process-then-Commit)' 순서를 지켜 유실과 무한 재처리를 방지
func RunPollLoop(
	ctx context.Context,
	gen int32,
	coord *GroupCoordinator,
	poll func(context.Context) (partition int, offset int64, payload []byte, ok bool),
	process func(context.Context, []byte) error,
) error {
	for {
		if err := ctx.Err(); err != nil {
			return err
		}
		p, off, payload, ok := poll(ctx)
		if !ok {
			continue
		}
		// 1. 반드시 외부 싱크 기록·비즈니스 처리를 먼저 완료
		if err := process(ctx, payload); err != nil {
			return err // 실패 시 커밋하지 않고 재시도/DLQ 경계로 전달
		}
		// 2. 처리 성공 이후에만 '다음 읽을 오프셋(off + 1)' 커밋
		if err := coord.CommitOffsets(gen, map[int]int64{p: off + 1}); err != nil {
			return err
		}
	}
}
```

**실무 선택 기준 및 함정**
* **Poison Pill(독약 메시지) 무한 루프:** 역직렬화 불가 레코드 1건 때문에 `process`가 계속 에러를 반환해 커밋을 못 하고 파티션 전체가 멈추는 장애가 잦습니다. 일시적 네트워크 오류(재시도)와 영구 포맷/도메인 오류를 구분해 영구 오류는 **Dead Letter Queue(DLQ)**로 분리 적재한 뒤 원본 파티션 오프셋을 전진시켜야 합니다.

---

<a id="telemetry-backpressure-and-load-shedding"></a>
### `10.0` 대규모 텔레메트리 수집 생존술: Bounded 큐, 마이크로 배칭, End-to-End 배압 전파와 우선순위 Load Shedding

고처리량 텔레메트리 수집기(Agent/Collector)가 갑작스러운 트래픽 급증이나 다운스트림 브로커·OLAP 저장소 지연 앞에서 **OOM(Out of Memory) 없이 생존**하려면, 단순히 고루틴을 무한히 띄우거나 무제한 슬라이스 버퍼를 쌓아서는 안 됩니다. 물리 메모리와 네트워크 대역폭의 상한선 안에서 다음 4가지 방어 계층이 결합되어야 합니다.

1. **Bounded 큐 (고정 상한 버퍼):** Go 채널(`make(chan Event, capacity)`)이나 링 버퍼의 크기를 힙 허용치 이내로 고정합니다. 무제한 큐는 다운스트림 장애 시 지연 시간을 무한대로 늘리다가 결국 OOM Killer에 프로세스 전체를 내주는 가장 흔한 안티패턴입니다.
2. **마이크로 배칭 (`MaxBatchSize` + `LingerTimeout`):** 건당 네트워크 RTT와 브로커 오버헤드(`28 B` 헤더·압축 사전 효율)를 줄이기 위해, **개수/바이트 상한 도달** 또는 **대기 타이머(`LingerTimeout`, 예: `10 ~ 50 ms`) 만료** 중 먼저 충족되는 조건에서 묶어 압축 전송합니다.
3. **End-to-End 배압(Backpressure) 전파:** 다운스트림 싱크(`WriteBatch`)가 느려지면 워커 루프가 블로킹되어 Bounded 큐의 소비가 멈춥니다. 큐가 가득 차면 `Ingest` 경로 역시 짧은 대기 타임아웃(`IngestWait`) 이후 즉시 `ErrBackpressure`(HTTP `429 Too Many Requests` + `Retry-After`)를 반환해, 수집기 힙이 아닌 **최상류 에이전트·클라이언트 측으로 속도를 늦추라는 신호를 역전파**합니다.
4. **우선순위 기반 Load Shedding(부하 차단):** 배압을 걸어도 트래픽이 계속 유입될 때 큐 점유율을 기준으로 중요도가 낮은 `Debug`/`Trace` 로그(`70%` 이상)와 `Standard` 메트릭(`90%` 이상)을 먼저 탈락시켜, 과금·보안 감사(`Critical`) 이벤트의 처리 채널과 메모리를 끝까지 지켜냅니다.

```go
package telemetry

import (
	"context"
	"errors"
	"sync"
	"sync/atomic"
	"time"
)

type Priority uint8

const (
	PriorityDebug Priority = iota
	PriorityStandard
	PriorityCritical
)

var (
	ErrShedLoad     = errors.New("event dropped by priority load shedding")
	ErrBackpressure = errors.New("collector queue saturated: downstream backpressure")
)

type Event struct {
	TenantID  string
	Priority  Priority
	Timestamp int64
	Payload   []byte
}

type BatchSink interface {
	WriteBatch(ctx context.Context, batch []Event) error
}

type Metrics struct {
	InFlight        atomic.Int64
	Enqueued        atomic.Int64
	DroppedDebug    atomic.Int64
	DroppedStandard atomic.Int64
	DroppedCritical atomic.Int64
	FlushedBatches  atomic.Int64
	FlushedEvents   atomic.Int64
	FlushErrors     atomic.Int64
}

type CollectorConfig struct {
	QueueCapacity int
	MaxBatchSize  int
	LingerTimeout time.Duration
	IngestWait    time.Duration
	FlushTimeout  time.Duration
}

type Collector struct {
	cfg     CollectorConfig
	queue   chan Event
	sink    BatchSink
	metrics Metrics
	wg      sync.WaitGroup
}

func NewCollector(cfg CollectorConfig, sink BatchSink) *Collector {
	return &Collector{
		cfg:   cfg,
		queue: make(chan Event, cfg.QueueCapacity),
		sink:  sink,
	}
}

// Ingest는 큐 포화도에 따라 저우선순위 부하를 선제 차단하고, 핵심 이벤트에는 End-to-End 배압을 전파
func (c *Collector) Ingest(ctx context.Context, ev Event) error {
	capQ := int64(max(cap(c.queue), 1))
	fillPct := (c.metrics.InFlight.Load() * 100) / capQ

	// 1. 우선순위 기반 선제적 Load Shedding(OOM 전 디버그/일반 텔레메트리부터 탈락)
	if ev.Priority == PriorityDebug && fillPct >= 70 {
		c.metrics.DroppedDebug.Add(1)
		return ErrShedLoad
	}
	if ev.Priority == PriorityStandard && fillPct >= 90 {
		c.metrics.DroppedStandard.Add(1)
		return ErrShedLoad
	}

	// 2. 핵심 이벤트(Critical)는 짧은 타임아웃 동안 대기해 호출자(Edge/HTTP 429)로 배압 전파
	timer := time.NewTimer(c.cfg.IngestWait)
	defer timer.Stop()

	select {
	case c.queue <- ev:
		c.metrics.InFlight.Add(1)
		c.metrics.Enqueued.Add(1)
		return nil
	case <-ctx.Done():
		c.metrics.DroppedCritical.Add(1)
		return ctx.Err()
	case <-timer.C:
		c.metrics.DroppedCritical.Add(1)
		return ErrBackpressure
	}
}

func (c *Collector) Start(ctx context.Context) {
	c.wg.Add(1)
	go c.runWorker(ctx)
}

func (c *Collector) Wait() {
	c.wg.Wait()
}

func (c *Collector) SnapshotMetrics() (enqueued, droppedDebug, droppedStd, droppedCrit, batches, flushErrs int64) {
	return c.metrics.Enqueued.Load(),
		c.metrics.DroppedDebug.Load(),
		c.metrics.DroppedStandard.Load(),
		c.metrics.DroppedCritical.Load(),
		c.metrics.FlushedBatches.Load(),
		c.metrics.FlushErrors.Load()
}

// runWorker는 MaxBatchSize 또는 LingerTimeout 중 먼저 도달하는 조건으로 마이크로 배치를 플러시
func (c *Collector) runWorker(ctx context.Context) {
	defer c.wg.Done()

	batch := make([]Event, 0, c.cfg.MaxBatchSize)
	lingerTimer := time.NewTimer(c.cfg.LingerTimeout)
	lingerTimer.Stop()
	timerActive := false

	flush := func(flushCtx context.Context) {
		if len(batch) == 0 {
			return
		}
		reqCtx, cancel := context.WithTimeout(flushCtx, c.cfg.FlushTimeout)
		err := c.sink.WriteBatch(reqCtx, batch)
		cancel()

		if err != nil {
			c.metrics.FlushErrors.Add(1)
		} else {
			c.metrics.FlushedBatches.Add(1)
			c.metrics.FlushedEvents.Add(int64(len(batch)))
		}
		batch = batch[:0]
		if timerActive {
			lingerTimer.Stop()
			timerActive = false
		}
	}

	for {
		select {
		case ev := <-c.queue:
			c.metrics.InFlight.Add(-1)
			batch = append(batch, ev)
			if len(batch) == 1 && !timerActive {
				lingerTimer.Reset(c.cfg.LingerTimeout)
				timerActive = true
			}
			if len(batch) >= c.cfg.MaxBatchSize {
				// 싱크가 느리면 여기서 WriteBatch가 블로킹되어 큐 소비가 멈추고 자연스럽게 Ingest 배압 전파
				flush(ctx)
			}
		case <-lingerTimer.C:
			timerActive = false
			flush(ctx)
		case <-ctx.Done():
			// 종료 시 잔여 버퍼를 드레인(Graceful Shutdown)
			drainCtx, cancel := context.WithTimeout(context.Background(), c.cfg.FlushTimeout)
			for {
				select {
				case ev := <-c.queue:
					c.metrics.InFlight.Add(-1)
					batch = append(batch, ev)
					if len(batch) >= c.cfg.MaxBatchSize {
						flush(drainCtx)
					}
				default:
					flush(drainCtx)
					cancel()
					return
				}
			}
		}
	}
}
```

**실무 선택 기준 및 함정**
* **`linger.ms`와 압축의 시너지:** `LingerTimeout`을 `0 ms`로 두면 트래픽이 적당한 구간에서도 레코드 1건마다 RPC가 발생해 압축률과 처리량이 급락합니다. 텔레메트리 파이프라인에서는 보통 `10 ~ 50 ms`의 짧은 Linger와 `LZ4` 또는 `Zstd` 배치 압축을 조합하여 네트워크 대역폭을 크게 절약합니다.
* **배치 크기(`batch.size`)와 메모리 팽창:** 채널 용량이 이벤트 개수 기준이라도 개별 이벤트 `Payload` 크기가 수십 KB로 커질 수 있는 환경에서는 개수 상한과 함께 **총 바이트 상한(Byte Budget 세마포어)**을 두어야 실제 힙 사용량을 예측 가능하게 통제할 수 있습니다.

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **리밸런싱 프로토콜** | Eager(전체 반납 STW) vs Cooperative Sticky(초과분만 2단계 이관), Static Membership | 배치 처리 지연(`max.poll.interval.ms` 초과)으로 연쇄 축출 및 Rebalance Storm | Cooperative Sticky 적용, `max.poll.records` 축소, 롤링 배포 시 `group.instance.id` 고정 |
| **오프셋 커밋 순서** | `enable.auto.commit=false` + `Process-then-Commit` + `Generation ID` 펜싱 | 자동 커밋으로 미처리 데이터 유실, 좀비 컨슈머 지연 커밋, Poison Pill 무한 멈춤 | 외부 싱크 완료 후 동기 커밋, 영구 오류는 DLQ 격리 후 오프셋 전진 |
| **배압 · 부하 차단** | Bounded 큐 + `MaxBatchSize`/`LingerTimeout` 마이크로 배칭 + 우선순위 Load Shedding | 무제한 큐·고루틴 폭주로 OOM Killer 발동, 다운스트림 장애가 수집기 전체 동반 마비 | 고정 용량 채널/바이트 버짓, `429` 역전파, `Debug/Standard` 선제 드롭으로 `Critical` 보호 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 컨슈머 프로세스의 CPU·메모리도 정상이고 백그라운드 Heartbeat도 잘 가는데 왜 자꾸 리밸런싱이 발생하나요?**
>   **A.** `heartbeat.interval.ms`는 별도 스레드가 담당하는 생존 신호일 뿐이고, 실제 메시지 처리 스레드가 배치 1묶음을 처리하느라 `max.poll.interval.ms`를 넘겨 다음 `poll()`을 제때 호출하지 못하면 코디네이터가 처리 불능으로 판단해 그룹에서 축출하기 때문이므로 `max.poll.records`를 낮추거나 처리를 비동기 워커·DLQ로 분리해야 합니다.
> * **Q. 텔레메트리 수집기에서 트래픽이 폭증할 때 요청마다 고루틴을 새로 띄워 버퍼링하면 왜 위험한가요?**
>   **A.** 다운스트림 브로커가 느려지는 순간 수만 개의 고루틴과 스택·페이로드 슬라이스가 힙에 무한 적체되어 GC 스파이크와 OOM으로 직결되므로, 반드시 고정 크기 Bounded 큐와 대기 타임아웃(`429` 배압 전파), 그리고 우선순위 기반 Load Shedding으로 인입량 자체를 통제해야 합니다.

---

## 부록 A. OLTP · OLAP · 분산 스트리밍 로그 선택 및 프로덕션 장애 진단 매트릭스

**1. 저장소·파이프라인 엔진 선택 매트릭스**

| 평가 기준 | OLTP (`PostgreSQL` · `MySQL` B+Tree) | OLAP (`ClickHouse` · `DuckDB` · `Parquet`) | 분산 스트리밍 로그 (`Kafka` · `Redpanda`) |
| :--- | :--- | :--- | :--- |
| **주 워크로드** | 단건 점 조회(`PK`), 엄격한 ACID 트랜잭션, 행 단위 갱신 | 수억 행 대량 집계(`GROUP BY`), 시계열·분석 스캔 | 고처리량 이벤트 수집, 다중 컨슈머 그룹 팬아웃·리플레이 |
| **물리 디스크 구조** | 고정 크기 페이지(`8~16 KB`) B+Tree + WAL + Undo/MVCC | 컬럼 기반 블록 + 사전/RLE/Zstd 압축 + 불변 Part/LSM 병합 | 파티션별 불변 `.log` 순차 추가 + `.index` 희소 이분 탐색 |
| **시간·공간 트레이드오프** | 랜덤 갱신·인덱스 유지로 쓰기 증폭(`WAL + 페이지`) 발생 | 높은 압축률(`5~10배`) 및 SIMD 벡터 연산, 단건 `UPDATE`/`DELETE` 취약 | `O(1)` 순차 쓰기·`sendfile` Zero-Copy, 임의 키/조건 질의 불가 |
| **적합 경계** | 주문·결제·계정 원장(최신 진실 상태) | 대시보드·로그 분석·과금 정산 집계(불변 팩트 데이터) | OLTP 변경분(CDC)과 텔레메트리를 OLAP·서비스로 연결하는 중추 버스 |

**2. 계층 관통 프로덕션 장애 진단 매트릭스**

| 현상 증상 | 의심 계층 체인 | 즉시 확인할 지표·명령 | 근본 방어선 |
| :--- | :--- | :--- | :--- |
| **브로커 쓰기/읽기 지연 급증 및 OS Page Cache 적중률 급락** | `8.3`(과거 세그먼트 대량 컨슈머 재읽기) → 페이지 캐시 오염 → 디스크 랜덤 읽기 폭증 | `iostat -xz 1`(`await`·`%util`), `sar -r` / `/proc/meminfo`(`Cached`·`Dirty`), 브로커 `Fetch` 바이트율 | 소비 지연(Lag) 폭증 방지, 별도 클러스터/계층 분리(Tiered Storage), 활성 소비는 메모리 페이지 캐시 내 처리 유지 |
| **프로듀서 간헐적 `NotEnoughReplicas` 실패 또는 컨슈머 Lag 정체** | `8.7`(팔로워 네트워크·디스크 지연으로 ISR 이탈) → `acks=all` 쓰기 거부 또는 HW 정지 | 브로커 `UnderReplicatedPartitions` · `IsrShrinksPerSec`, 팔로워 Fetch 지연 시간 | `min.insync.replicas` 적정선(RF 3 기준 `2`) 유지, 디스크 IOPS 격리 및 `replica.lag.time.max.ms` 점검 |
| **배포/스파이크 때마다 컨슈머 그룹 전체 정지 및 동일 메시지 중복 처리** | `9.5`(Eager STW 리밸런싱 + `max.poll.interval.ms` 초과 + 자동 커밋) → `9.1`(비멱등 다운스트림) | 컨슈머 그룹 상태(`PreparingRebalance` 빈도), `CommitFailedException` 로그, DB 중복 에러율 | Cooperative Sticky 전환, `max.poll.records` 하향 + `Process-then-Commit` + 저장소 멱등 키 강제 |
| **트래픽 피크 시 수집기 파드 연쇄 OOMKilled 및 핵심 감사 이벤트 유실** | `10.0`(Unbounded 큐/고루틴 폭주 + Load Shedding 부재) → 다운스트림 지연의 힙 전이 | Go `runtime.MemStats`(`HeapInuse`·고루틴 수), 큐 포화율·드롭 메트릭, HTTP `429`/`5xx` 비율 | Bounded 큐 + 바이트 버짓 + `MaxBatchSize`/`LingerTimeout` 배칭 + 우선순위 Load Shedding + `429` 배압 역전파 |
| **OLAP 적재 파이프라인에서 소형 파일 폭증(`Too many parts`) 및 쿼리 타임아웃** | `10.0`(컨슈머 마이크로 배칭 미흡으로 건당 `INSERT`) → OLAP 파트 병합(Merge) 큐 포화 | OLAP `system.parts` 활성 파트 수·병합 지연, 스트리밍 컨슈머 플러시 배치 크기 분포 | 컨슈머 측에서 `수만 건` 또는 `수 초` 단위로 모아서(Micro-batch) 벌크 적재(Async Insert / Bulk Load) |
