# 하드웨어 · 리눅스 커널 인터뷰·실무 가이드북

이 문서는 애플리케이션 런타임과 고수준 언어 경험을 갖춘 엔지니어를 출발선으로, CPU 슈퍼스칼라 파이프라인·분기 예측·캐시 계층·무할당 메모리 설계(`0.0 → 1.6`)에서 출발해 가상메모리·TLB·요구 페이징·VFS/Page Cache/`fsync`(`2.0 → 3.2`)를 거쳐 멀티코어 모드 전환·원자 연산/메모리 모델·동기화 프리미티브·네임스페이스/`cgroups`·비동기 `io_uring` 제로카피·`eBPF` 관측성 및 커널 보안 경계(`10.0`)까지 블랙박스의 바닥 원리를 해명하는 **선형 가이드북**입니다.

## 이 문서의 사용법

- **선행·타 문서 경계:** C/C++ 문법과 포인터·RAII·컴파일 모델 기초는 [`../../languages/c.md`](../../languages/c.md)와 [`../../languages/cpp.md`](../../languages/cpp.md)에서 다루므로 재서술하지 않습니다. JS/TS 런타임 객체 배치, 이벤트 루프, 컨테이너 `Exit 137` 현상은 [`../../languages/js-ts.md`](../../languages/js-ts.md) 및 [`../../web/nodejs-nestjs.md`](../../web/nodejs-nestjs.md)와 선행 기저로 연결합니다. 본 `01`권은 단일 호스트 하드웨어와 리눅스 커널 원리에 집중하며, DB 스토리지·트랜잭션(`02`권), 네트워크·캐시(`03`권), 분산 합의·레질리언스(`04`권), 암호·TLS·인증(`05`권) · AI 시스템(`06`권)은 후속 권에서 이어집니다.
- **적용 언어 배정 근거:** 캐시 라인 정렬, 분기 제거, SIMD 친화적 `SoA` 레이아웃, `std::atomic` 메모리 순서, 커스텀 할당자처럼 타입·정렬·컴파일 타임 레이아웃 제어가 본질인 주제는 **`C++20`**으로 작성합니다. 반면 페이지 테이블 힌트(`madvise`), 요구 페이징(`mmap`), VFS/페이지 캐시(`O_DIRECT`, `fsync`), `io_uring`, `eBPF`처럼 리눅스 커널 ABI와 POSIX 시스템 콜 시그니처가 직접 드러나야 하는 주제는 **`C17 (Linux/POSIX)`**로 작성해 추상화 층 없이 커널 경계를 확인합니다.
- **읽는 법:** `0.0 → 10.0` 순서대로 읽으며 각 `[Bridge]` 절에서 앞선 계층의 병목이 다음 계층의 설계를 어떻게 강제하는지 추적하시기 바랍니다. 면접 직전 10초 복습이 목적이라면 각 구획 말미의 `10초 치트시트 & 면접 방어선`과 문서 끝 부록을 우선 확인하십시오.

---

## 목차

- Part 1. 마이크로아키텍처 파이프라인, 캐시 계층, 가상메모리와 파일 영속성
  - 구획 1. 파이프라인·분기 예측·SIMD 벡터화와 캐시 일관성·무할당 설계 (`0.0 → 1.6`)
    - [`0.0` [Bridge 0] 지연 시간 위계, 슈퍼스칼라 파이프라인, 데이터 의존성 사슬 해체(ILP)](#latency-hierarchy-and-ilp)
    - [`0.4` 분기 예측기(BTB/PHT) 실패 페널티와 Branchless(`cmov`) 조건부 선택 설계](#branch-prediction-and-cmov)
    - [`0.8` 캐시 라인(`64B`) 공간 지역성과 `AoS → SoA` 레이아웃 변환 · SIMD 벡터화](#cache-line-aos-soa-simd)
    - [`1.2` 캐시 일관성(MESI · Store Buffer)과 거짓 공유(`alignas(64)`) 격리](#mesi-coherence-and-false-sharing)
    - [`1.6` Roofline 모델(`FLOPs/Byte` 산술 강도)과 핫 패스 무할당(Arena / `thread_local` Bump 할당자)](#roofline-model-and-arena-allocator)
  - 구획 2. 가상메모리, TLB, 요구 페이징·오버커밋, VFS·`mmap`·`fsync` (`2.0 → 3.2`)
    - [`2.0` [Bridge 1] 가상↔물리 주소 변환(4단계 페이지 테이블)과 TLB · Huge Pages](#page-table-tlb-and-hugepages)
    - [`2.4` 요구 페이징, Swap 스래싱, 리눅스 메모리 오버커밋과 OOM Killer](#demand-paging-swap-and-overcommit)
    - [`2.8` VFS(`dentry`/`inode`), OS Page Cache, `mmap` 페이지 폴트와 `O_DIRECT` 경계](#vfs-page-cache-and-mmap)
    - [`3.2` `write()` 완료의 착각: `fsync`/`fdatasync` 내구성 배리어와 원자적 `rename` 디렉터리 동기화](#fsync-durability-and-atomic-rename)
- Part 2. 모드 전환, 멀티코어 원자 동기화, Futex 블로킹과 커널 IPC
  - 구획 3. 모드 전환, `cgroups` CFS, 하드웨어 `CAS`·메모리 배리어·ABA (`3.6 → 4.8`)
    - [`3.6` [Bridge 2] 유저↔커널 모드 전환(Syscall/vDSO)과 컨테이너 자원 경계(`Namespaces` 개요 · `cgroups v2` CFS 스로틀링)](#mode-switch-namespaces-and-cfs)
    - [`4.0` 하드웨어 원자 연산(`CAS`)과 C++20 메모리 배리어(`relaxed` · `acquire-release` · `seq_cst`)](#cas-atomics-and-memory-barriers)
    - [`4.4` Lock-free의 함정: ABA 문제(세대 카운터 패킹)와 지연 회수(Epoch/Hazard 원리)](#lockfree-aba-and-reclamation)
    - [`4.8` 경쟁 강도별 동기화 비용 역전: TTAS Spinlock(`pause`/백오프) vs Adaptive Mutex 손익분기](#spinlock-ttas-vs-adaptive-mutex)
  - 구획 4. 블로킹 동기화(Futex/CondVar), 데드락 4조건, 단일 호스트 IPC (`5.2 → 6.4`)
    - [`5.2` 블로킹 동기화 체계: Linux `futex` 2단계 경로, Mutex, Semaphore, Condition Variable `while` 재검사](#futex-mutex-and-condvar)
    - [`5.6` 데드락 성립 4조건과 실무 타파 전략(락 순서 정규화 · `std::scoped_lock` · 타임아웃)](#deadlock-conditions-and-prevention)
    - [`6.0` 단일 호스트 커널 IPC 트레이드오프: Pipe, UDS(`SCM_RIGHTS` FD 전달), POSIX Shared Memory](#kernel-ipc-pipe-uds-shm)
    - [`6.4` 공유 메모리 무잠금 SPSC 링 버퍼 설계: 캐시 라인 경계 인덱스 캐싱과 배치 커밋](#shm-lockfree-spsc-ring-buffer)
- Part 3. 차세대 비동기 I/O(`io_uring`)·Zero-Copy 경로와 `eBPF` 저오버헤드 관측
  - 구획 5. `epoll` 한계와 `io_uring` 공유 링 버퍼(SQ/CQ) · Zero-Copy 전송 (`6.8 → 8.2`)
    - [`6.8` [Bridge 3] `epoll`(LT vs ET · `EPOLLEXCLUSIVE`) 레디니스 모델과 시스콜·유저 복사 병목의 한계](#epoll-readiness-limits)
    - [`7.3` `io_uring` 공유 링 버퍼(SQ/CQ) 메모리 배리어 프로토콜, Registered Buffers/Files, `SQPOLL`](#io-uring-sq-cq-architecture)
    - [`7.8` Zero-Copy 데이터 경로: `sendfile`, `splice` 파이프 페이지 이동, `MSG_ZEROCOPY` 완료 알림 핀 수명](#zero-copy-splice-and-msg-zerocopy)
    - [`8.2` 고성능 I/O 엔진 선택 기준: Reactor(`epoll`) vs Proactor(`io_uring`) 손익분기와 배압 설계](#reactor-vs-proactor-backpressure)
  - 구획 6. `eBPF` 검증기·JIT·Maps와 `XDP` 패킷 가속 · 커널 관측 (`8.6 → 10.0`)
    - [`8.6` [Bridge 4] 커널 모듈 크래시 위험을 넘어: `eBPF` 정적 검증기(Verifier) 안전성 증명과 JIT 실행 모델](#ebpf-verifier-and-jit)
    - [`9.1` `eBPF` Maps(`PERCPU_ARRAY` · `RINGBUF`) 무잠금 집계와 `kprobe`/`tracepoint`/`uprobe` 계측](#ebpf-maps-and-probes)
    - [`9.6` 네트워크 드라이버 최전선: `XDP`(`XDP_DROP`/`XDP_REDIRECT`) 초고속 패킷 필터링 아키텍처](#xdp-packet-processing)
    - [`10.0` 하드웨어 PMC(`perf`) · Off-CPU 분석 · `eBPF` 지연 히스토그램 통합 테일 레이턴시 진단](#perf-offcpu-and-ebpf-histograms)
- 부록 A. 하드웨어 지연 수치 기준표 & Linux 커널·메모리·I/O 장애 역추적 치트시트

---

# Part 1. 마이크로아키텍처 파이프라인, 캐시 계층, 가상메모리와 파일 영속성

## 구획 1. 파이프라인·분기 예측·SIMD 벡터화와 캐시 일관성·무할당 설계 (`0.0 → 1.6`)

<a id="latency-hierarchy-and-ilp"></a>
### `0.0` [Bridge 0] 지연 시간 위계, 슈퍼스칼라 파이프라인, 데이터 의존성 사슬 해체(ILP)

> **선행 기저:** [`../../languages/js-ts.md`](../../languages/js-ts.md)의 원시값·참조값 모델, [`../../web/nodejs-nestjs.md`](../../web/nodejs-nestjs.md) `§3.1`의 스택·힙·V8 GC, 그리고 [`../../languages/cpp.md`](../../languages/cpp.md)의 값 의미론은 언어 런타임과 컴파일러가 제공하는 추상화 규칙입니다. 이 절(`0.0`)은 그 추상화 아래에서 CPU 코어와 물리 메모리(DRAM)가 명령어와 데이터를 주고받는 하드웨어 기저(`x86-64` 서버 아키텍처 기준)에서 출발합니다.

시간 복잡도가 동일한 `O(N)` 알고리즘이라도 물리 메모리 배치와 명령어 의존성 구조에 따라 실제 실행 시간은 수십 배까지 벌어집니다. CPU 코어의 클럭당 연산 속도는 비약적으로 빨라진 반면, 메인 메모리(DRAM)의 전기적 접근 지연은 물리적 한계로 인해 같은 속도로 단축되지 못했기 때문입니다(**Memory Wall**). CPU가 연산할 데이터를 DRAM에서 직접 가져오기를 매번 기다리면 코어는 대부분의 클럭을 유휴 대기(Memory Stall) 상태로 허비합니다.

하드웨어는 이 속도 격차를 메우기 위해 코어 내부와 주변에 작고 빠른 SRAM 기반의 계층형 캐시(L1 → L2 → L3)를 배치합니다. 현대 `x86-64` 서버 기준 각 계층의 개념적 접근 지연 규모는 다음과 같습니다.

| 계층 | 위치 및 공유 범위 | 대표 용량 규모 | 개념적 접근 지연 | CPU(3GHz 가정) 체감 비율 |
| :--- | :--- | :--- | :--- | :--- |
| **레지스터** | 코어 내부 실행 유닛 직결 | 수십 개 (`64bit` 레지스터) | `~0.3 ns` (1 사이클) | 책상 위 서류 1장 읽기 (1초) |
| **L1 캐시 (L1d/L1i)** | 코어 전용 (데이터·명령어 분리) | 코어당 `32 ~ 48 KB` | `~1 ns` (3~4 사이클) | 팔 뻗어 책꽂이에서 꺼내기 (3초) |
| **L2 캐시** | 코어 전용 (또는 클러스터 공유) | 코어당 `512 KB ~ 2 MB` | `~4 ns` (12~14 사이클) | 방 안 서랍장에서 꺼내기 (12초) |
| **L3 캐시 (LLC)** | 동일 소켓 내 전체 코어 공유 | 소켓당 수십 `MB` | `~12 ~ 40 ns` | 복도 끝 문서고 다녀오기 (1~2분) |
| **메인 메모리 (DRAM)** | 메모리 컨트롤러 너머 외부 버스 | 수십 ~ 수백 `GB` | `~60 ~ 100 ns` | 건물 밖 창고 다녀오기 (3~5분) |
| **NVMe SSD** | PCIe 버스 연결 비휘발성 저장소 | 수 `TB` | `~10 ~ 100 µs` | 타 도시 물류센터 배송 대기 (수 시간~수 일) |

이 계층이 효율적으로 작동하는 첫 번째 핵심 원리는 **캐시 라인(Cache Line)** 단위 전송과 **하드웨어 프리페처(Hardware Prefetcher)**입니다.

* **`64B` 블록 인출 (`x86-64` 기준):** CPU가 `int32_t`(`4B`) 변수 하나를 읽더라도 메모리 컨트롤러는 `4B`만 가져오지 않고, 해당 주소를 포함한 정렬된 **`64B` 연속 블록(캐시 라인)** 전체를 DRAM에서 캐시로 적재합니다. (참고로 Apple Silicon 등 일부 ARM64 아키텍처는 `128B` 캐시 라인을 사용합니다.)
* **시간 지역성(Temporal Locality)과 공간 지역성(Spatial Locality):** 방금 읽은 데이터를 곧 다시 참조하거나(시간), 인접 주소를 순차로 읽으면(공간) 이미 L1 캐시에 올라온 `64B` 블록 안에서 `~1 ns` 만에 히트(Cache Hit)합니다. 연속된 `int32_t` 배열을 순회하면 첫 요소에서 1번 미스가 난 뒤 뒤따르는 15개 요소(`15 × 4B = 60B`)는 추가 DRAM 접근 없이 읽히며, 하드웨어 프리페처가 접근 보폭(Stride)을 감지해 다음 캐시 라인을 미리 L1/L2로 끌어올립니다.
* **포인터 체이싱(Pointer Chasing)의 병목:** 연결 리스트(`std::list`)나 힙 곳곳에 파편화된 객체 참조 배열을 순회하면 다음 노드의 주소를 알기 위해 반드시 현재 노드를 먼저 읽어야 합니다. 프리페처가 다음 주소를 예측할 수 없고 매 이동마다 다른 캐시 라인을 건드리므로, 매 단계 `~60~100 ns`의 캐시 미스가 직렬로 누적됩니다.

자료구조 선택에 따른 트레이드오프도 여기서 갈립니다. 연속 메모리 배열(`std::vector`, TypedArray)은 순회와 임의 접근에서 압도적인 캐시 효율을 내지만, 중간 삽입·삭제 시 연속 구간의 메모리 이동(`memmove`) 비용과 용량 재할당 시 복사 스파이크를 감수해야 합니다. 반면 노드 기반 구조는 재할당 복사가 없는 대신 포인터 메타데이터 오버헤드와 캐시 미스 비용을 상시 지불합니다.

두 번째 핵심 원리는 L1 캐시 히트를 확보한 **이후** 코어 내부에서 벌어지는 **슈퍼스칼라(Superscalar) 파이프라인과 명령어 수준 병렬성(ILP, Instruction-Level Parallelism)**입니다. 현대 CPU 코어는 명령어를 한 사이클에 하나씩 처리하지 않고, 복수의 명령어를 동시에 인출·해독한 뒤 **비순차 실행(Out-of-Order Execution)** 엔진(ROB, Reorder Buffer와 Reservation Station)에 적재해 서로 의존성이 없는 연산들을 여러 실행 포트(ALU/FPU/Load Port)로 동시에 발행합니다.

여기서 **명령어 지연(Latency)**과 **처리량(Throughput)**의 차이가 드러납니다. 예를 들어 배정밀도 부동소수점 덧셈(`addsd`)은 결과를 내는 데 `3~4` 사이클의 지연이 걸리지만, 실행 포트가 2개라면 매 사이클 최대 2개의 **독립된** 덧셈을 시작할 수 있습니다. 그런데 루프에서 단일 누산기(`total += data[i]`)를 쓰면 `i`번째 덧셈의 결과가 나와야 `i+1`번째 덧셈을 시작할 수 있는 **루프 운반 데이터 의존성 사슬(Loop-Carried Data Dependency Chain)**이 형성됩니다. 데이터가 전부 L1 캐시에 올라와 있더라도, 코어의 남는 실행 포트들이 놀면서 `3~4` 사이클마다 고작 1개의 덧셈만 진행되는 병목에 갇힙니다. 이 사슬을 4개 또는 8개의 **독립된 누산기(Multi-Accumulator)와 루프 언롤링(Loop Unrolling)**으로 쪼개면 각 포트에 서로 독립적인 연산이 공급되어 IPC(Instructions Per Cycle)가 극적으로 상승합니다.

```cpp
#include <cstddef>
#include <cstdint>
#include <vector>

// 1. 공간 지역성 비교: 행 우선(Row-Major) 순회 vs 열 우선(Col-Major) 순회
std::int64_t sum_row_major(const std::vector<std::int32_t>& matrix,
                           std::size_t rows, std::size_t cols) {
    std::int64_t total = 0;
    for (std::size_t r = 0; r < rows; ++r) {
        for (std::size_t c = 0; c < cols; ++c) {
            // 보폭(Stride) = 4B: 캐시 라인(64B) 하나당 16번 연속 히트 + 하드웨어 프리페치 작동
            total += matrix[r * cols + c];
        }
    }
    return total;
}

std::int64_t sum_col_major(const std::vector<std::int32_t>& matrix,
                           std::size_t rows, std::size_t cols) {
    std::int64_t total = 0;
    for (std::size_t c = 0; c < cols; ++c) {
        for (std::size_t r = 0; r < rows; ++r) {
            // cols가 충분히 크면 보폭이 64B를 초과: 매 접근마다 새 캐시 라인 적재 및 축출 반복
            total += matrix[r * cols + c];
        }
    }
    return total;
}

// 2. ILP(명령어 수준 병렬성): 단일 의존성 사슬 vs 4-way 독립 누산기 해체
double sum_dependent_chain(const std::vector<double>& values) {
    double acc = 0.0;
    for (std::size_t i = 0; i < values.size(); ++i) {
        // 부동소수점 덧셈은 결합법칙이 성립하지 않으므로 컴파일러가 임의 재배치 불가
        // 매 반복마다 직전 acc 결과(지연 ~3~4 사이클)를 기다리는 직렬 사슬 형성
        acc += values[i];
    }
    return acc;
}

double sum_ilp_unrolled(const std::vector<double>& values) {
    double acc0 = 0.0;
    double acc1 = 0.0;
    double acc2 = 0.0;
    double acc3 = 0.0;

    std::size_t i = 0;
    const std::size_t n = values.size();
    for (; i + 4 <= n; i += 4) {
        // 4개의 서로 독립된 데이터 사슬: 슈퍼스칼라 실행 포트들이 동시에 연산 발행
        acc0 += values[i];
        acc1 += values[i + 1];
        acc2 += values[i + 2];
        acc3 += values[i + 3];
    }
    double tail = 0.0;
    for (; i < n; ++i) {
        tail += values[i];
    }
    return (acc0 + acc1) + (acc2 + acc3) + tail;
}

int main() {
    std::vector<std::int32_t> mat(64 * 64, 1);
    std::vector<double> vals(1024, 0.5);
    const volatile std::int64_t s1 = sum_row_major(mat, 64, 64);
    const volatile std::int64_t s2 = sum_col_major(mat, 64, 64);
    const volatile double d1 = sum_dependent_chain(vals);
    const volatile double d2 = sum_ilp_unrolled(vals);
    return (s1 == s2 && d1 == d2) ? 0 : 1;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 원소 수가 수천 개 이하이거나 읽기·순회 비중이 지배적이라면 중간 삭제가 일부 있더라도 연결 리스트보다 연속 배열이 실측 성능에서 유리합니다. DB 인덱스가 이진 탐색 트리(노드당 원소 1개) 대신 **B+Tree(페이지 블록당 수백 개 키 밀집)**를 쓰는 이유도 메모리·디스크 블록 전송 단위 효율을 극대화하기 위함입니다. 또한 수치 누적처럼 부동소수점 결합법칙 제약으로 컴파일러가 자동 언롤링(`-ffast-math` 미사용 시)을 못 하는 핫 루프에서는 4~8개 독립 누산기를 명시해 ILP를 열어야 합니다.
* **면접·실무 함정:**
  1. **레지스터 스필링(Register Spilling):** 누산기를 무작정 16개, 32개로 늘리면 아키텍처 레지스터 한도를 초과해 스택 메모리에 임시값을 내렸다 올리는 스필링이 발생해 오히려 느려집니다. 타깃 FPU 지연 × 처리량 곱(`예: 4 × 2 = 8`) 수준으로 맞추는 것이 적절합니다.
  2. **JS/TS 동적 객체 배열 함정:** JS/TS의 일반 배열에 서로 다른 형태(Hidden Class)의 객체를 섞어 담으면 배열 자체는 연속이어도 실제 데이터는 V8 힙 전역에 흩어진 포인터 체이싱 구조로 전락합니다. 수치·버퍼 집중 연산에서 `Float64Array`/`Int32Array` 같은 TypedArray가 빠른 본질적 이유는 타입 체크 생략뿐 아니라 원시 바이트가 캐시 라인에 빈틈없이 밀착되기 때문입니다.

---

<a id="branch-prediction-and-cmov"></a>
### `0.4` 분기 예측기(BTB/PHT) 실패 페널티와 Branchless(`cmov`) 조건부 선택 설계

데이터가 L1 캐시에 적중하고 데이터 의존성 사슬까지 풀어냈더라도, CPU 파이프라인의 흐름을 끊는 **제어 해저드(Control Hazard)**가 남아 있습니다. 현대 `x86-64` 프로세서는 높은 클럭 주파수를 달성하기 위해 명령어 인출(Fetch) → 해독(Decode) → 레지스터 리네이밍(Rename) → 실행(Execute) → 커밋(Retire)까지 **14~19단계 이상의 깊은 파이프라인**을 유지합니다.

`if (x >= threshold)` 같은 조건 분기 명령어를 만났을 때, 실제 비교 결과가 실행 단계에서 확정될 때까지 기다렸다 다음 명령어를 인출하면 파이프라인 전체가 매 분기마다 비어버립니다. 이를 막기 위해 CPU 프론트엔드는 분기 결과가 나오기 전에 미리 방향과 목적지를 추측해 명령어를 투기적으로(Speculatively) 계속 밀어 넣는 **하드웨어 분기 예측기(Branch Predictor)**를 가동합니다.

* **BTB (Branch Target Buffer):** 현재 명령어 주소(PC)가 분기 명령어인지, 분기한다면 어느 주소로 점프하는지 타깃 주소를 캐싱합니다.
* **PHT (Pattern History Table) 및 TAGE 예측기:** 조건 분기가 성립(Taken)할지 통과(Not-taken)할지 예측합니다. 단순 2비트 포화 카운터에서 발전해, 최근 전역 분기 이력(Global History)의 다양한 길이를 해싱해 매칭하는 TAGE 계열 예측기가 주류를 이룹니다.
* **RAS (Return Address Stack):** 함수 호출(`call`) 시 복귀 주소를 별도 하드웨어 스택에 쌓아 `ret` 명령어의 점프 목적지를 높은 정확도로 예측합니다.

문제는 **예측 실패(Branch Misprediction)**가 발생했을 때 터집니다. 정렬된 배열처럼 `if (val >= 128)`이 처음에는 거짓만 반복하다 특정 지점 이후 참만 반복되는 패턴에서는 예측률이 99%를 넘깁니다. 반면 0~255 균등 난수가 섞인 비정렬 배열에서는 예측기가 규칙을 찾지 못해 절반 가까이 틀립니다. 예측이 틀리면 CPU는 ROB에 투기적으로 채워 두었던 **수십 개의 인플라이트(In-flight) 명령어를 전부 폐기(Pipeline Flush)**하고 아키텍처 상태를 롤백한 뒤 올바른 경로를 처음부터 다시 인출해야 합니다. 이때 한 번의 분기 예측 실패당 약 **15~20 사이클**이 증발합니다. 동일한 `O(N)` 순회라도 정렬 여부에 따라 실행 시간이 3~5배 차이 나는 대표적인 하드웨어 원인입니다.

예측 불가능한 분기를 제거하는 기법이 **Branchless(분기 없는) 조건부 선택**입니다. 제어 흐름 점프(`jcc`) 대신 데이터 흐름 연산인 조건부 이동 명령어(`x86-64`의 `cmov`, `ARM64`의 `csel`)나 비트 마스크 산술 연산을 사용하면, CPU는 조건 결과와 무관하게 단일 직선 경로로 파이프라인을 유지할 수 있어 입력 데이터 무작위성에 휘둘리지 않는 일정한 지연 시간을 얻습니다.

```cpp
#include <array>
#include <cstddef>
#include <cstdint>
#include <vector>

// 1. 예측 불가능한 입력(무작위 50:50 분포)에서 파이프라인 플러시가 잦은 분기형 코드
std::int64_t sum_above_threshold_branchy(const std::vector<std::uint8_t>& data,
                                         std::uint8_t threshold) {
    std::int64_t total = 0;
    for (std::uint8_t v : data) {
        if (v >= threshold) {
            total += v;
        }
    }
    return total;
}

// 2. Branchless 설계: 컴파일러가 cmov / 마스크 연산으로 낮추도록 부작용 없는 선택식 작성
std::int64_t sum_above_threshold_branchless(const std::vector<std::uint8_t>& data,
                                            std::uint8_t threshold) {
    std::int64_t total = 0;
    for (std::uint8_t v : data) {
        // 부작용이 없고 두 피연산자가 모두 레지스터/단순 값이면 -O2 이상에서 cmov 또는 산술 마스크 생성
        const std::int64_t addend = (v >= threshold) ? static_cast<std::int64_t>(v) : 0;
        total += addend;
    }
    return total;
}

// 3. 명시적 비트 마스크 기반 Branchless 선택 (컴파일러 휴리스틱에 덜 의존)
std::int32_t select_branchless_i32(bool cond, std::int32_t if_true, std::int32_t if_false) {
    // cond == true  -> mask = -1 (0xFFFFFFFF)
    // cond == false -> mask =  0 (0x00000000)
    const std::uint32_t mask = -static_cast<std::uint32_t>(cond);
    const std::uint32_t a = static_cast<std::uint32_t>(if_true);
    const std::uint32_t b = static_cast<std::uint32_t>(if_false);
    return static_cast<std::int32_t>((a & mask) | (b & ~mask));
}

// 4. 한쪽 경로가 극단적으로 희소한(예: 99.9% vs 0.1%) 경우: cmov 대신 [[likely]]/[[unlikely]]로 힌트 제공
enum class ParseStatus : std::uint8_t { Ok, Corrupted };

ParseStatus fast_checksum_check(const std::array<std::uint8_t, 16>& pkt, std::uint8_t expected) {
    std::uint8_t acc = 0;
    for (std::uint8_t b : pkt) {
        acc ^= b;
    }
    if (acc != expected) [[unlikely]] {
        // 핫 패스 명령어 캐시(L1i) 밀도를 유지하기 위해 오류 처리 블록을 콜드 영역으로 밀어냄
        return ParseStatus::Corrupted;
    }
    return ParseStatus::Ok;
}

int main() {
    std::vector<std::uint8_t> sample{10, 200, 50, 180, 128, 30};
    const std::int64_t a = sum_above_threshold_branchy(sample, 128);
    const std::int64_t b = sum_above_threshold_branchless(sample, 128);
    const std::int32_t sel = select_branchless_i32(a == b, 1, 0);
    const std::array<std::uint8_t, 16> pkt{};
    return (sel == 1 && fast_checksum_check(pkt, 0) == ParseStatus::Ok) ? 0 : 1;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 분기 확률이 30~70% 사이로 예측이 어렵고, 양쪽 계산이 모두 단순한 레지스터 산술 연산일 때 `cmov`/비트 마스크 기반 Branchless 패턴이 효과적입니다. 반대로 오류 검사, 경계 이탈, 드문 예외 상태처럼 95% 이상 한쪽으로 치우친 조건이라면 일반 분기와 `[[likely]]`/`[[unlikely]]`를 쓰는 편이 빠릅니다.
* **면접·실무 함정:**
  1. **`cmov`는 제어 의존성을 데이터 의존성으로 바꿉니다:** 분기 예측기는 정답을 맞히면 느린 쪽 경로를 아예 기다리지 않고 투기 실행을 진행하지만, `cmov`는 **참/거짓 두 피연산자 모두를 반드시 계산한 뒤에야** 선택할 수 있습니다. 따라서 한쪽 분기에 L3/DRAM 캐시 미스가 발생하는 메모리 읽기나 나눗셈 같은 무거운 연산이 있다면 `cmov`가 예측 성공 분기보다 오히려 훨씬 느려집니다.
  2. **단락 평가(Short-Circuit) 파괴 주의:** `ptr != nullptr ? *ptr : 0` 같은 식을 비트 마스크로 억지 변환하면 `ptr`이 널일 때도 `*ptr` 역참조가 선행되어 즉시 크래시(`SIGSEGV`)가 납니다. 널 검사·배열 경계 검사에는 앞선 단락 평가를 우회해 양쪽을 모두 평가하는 Branchless 연산을 적용해서는 안 됩니다.

---

<a id="cache-line-aos-soa-simd"></a>
### `0.8` 캐시 라인(`64B`) 공간 지역성과 `AoS → SoA` 레이아웃 변환 · SIMD 벡터화

`0.0`에서 확인했듯이 CPU는 DRAM에서 `64B` 캐시 라인 단위로 데이터를 퍼 올립니다. 이때 애플리케이션이 정의하는 **구조체 메모리 레이아웃**이 `64B` 블록의 유효 데이터 밀도와 **SIMD(Single Instruction, Multiple Data)** 벡터 연산 가동 여부를 결정합니다.

객체지향·도메인 모델링 관점에서 가장 자연스러운 배치는 엔티티의 모든 필드를 하나의 구조체에 묶고 그 배열을 만드는 **AoS(Array of Structures)**입니다. 예를 들어 입자 시뮬레이션이나 금융 틱(Tick) 레코드 하나가 `64B`(식별자, 타임스탬프, 메타데이터, `x`, `y`, `z`, `vx`, `vy`, `vz`)를 차지한다고 가정합니다. 물리 위치 갱신 루프(`x += vx * dt`)는 매 반복마다 `x`와 `vx` 두 `float`(`8B`)만 필요하지만, AoS 배치에서는 요소 하나를 읽을 때마다 나머지 `56B`의 콜드 필드(타임스탬프·메타데이터 등)까지 L1/L2 캐시로 함께 딸려 올라옵니다. 유효 캐시 활용률은 `8 / 64 = 12.5%`에 불과하며, 캐시 용량과 메모리 버스 대역폭 대부분을 쓰지 않을 필드가 점유합니다.

이를 해결하는 레이아웃 변환이 **SoA(Structure of Arrays)**입니다. 구조체 배열 대신 각 필드별로 독립된 연속 배열(`x[]`, `vx[]`, `timestamp[]`...)을 둡니다. 이제 `x += vx * dt` 루프는 `x[]`와 `vx[]` 캐시 라인만 인출하므로, `64B` 캐시 라인 한 줄에 16개의 `float`가 빈틈없이 담겨 공간 지역성과 하드웨어 프리페처 효율이 극대화됩니다.

나아가 SoA는 **SIMD 벡터화**의 전제 조건입니다. 현대 CPU 코어는 `SSE`(`128bit` = `float` 4개), `AVX2`(`256bit` = `float` 8개), `AVX-512`(`512bit` = `float` 16개), `ARM NEON`(`128bit` = `float` 4개) 레지스터를 탑재해 명령어 1개로 여러 데이터를 동시에 연산합니다. 데이터가 SoA로 연속 배치되어 있어야 벡터 레지스터에 곧바로 4~16개 요소를 일괄 적재(`vmovups`/`vmovaps`)해 4~16배에 가까운 처리량 향상을 얻을 수 있습니다. AoS 구조에 SIMD를 억지로 적용하려면 비연속 주소를 긁어모으는 `gather` 명령어나 레지스터 셔플(Shuffle) 비용이 붙어 이득이 크게 반감됩니다.

```cpp
#include <cstddef>
#include <cstdint>
#include <vector>

// [AoS] 단일 엔티티 조회는 유리하나, 특정 필드 일괄 연산 시 콜드 필드가 64B 캐시 라인을 오염시킴
struct ParticleAoS {
    std::uint64_t id;
    std::uint64_t updated_ns;
    float x, y, z;
    float vx, vy, vz;
    std::uint32_t flags;
    std::uint32_t padding; // 총 48B (다른 필드 추가 시 쉽게 64B 이상으로 비대해짐)
};

void step_aos(std::vector<ParticleAoS>& particles, float dt) {
    for (auto& p : particles) {
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        p.z += p.vz * dt;
    }
}

// [SoA] 핫 필드와 콜드 필드를 배열 단위로 분리: 64B 라인당 float 16개 밀집 + SIMD 자동 벡터화 친화
struct ParticlesSoA {
    std::vector<float> x, y, z;
    std::vector<float> vx, vy, vz;
    // 콜드 필드는 별도 보관해 핫 루프 동안 L1/L2 캐시에 전혀 올리지 않음
    std::vector<std::uint64_t> id;
    std::vector<std::uint64_t> updated_ns;

    explicit ParticlesSoA(std::size_t count)
        : x(count, 0.0f), y(count, 0.0f), z(count, 0.0f),
          vx(count, 1.0f), vy(count, 1.0f), vz(count, 1.0f),
          id(count, 0), updated_ns(count, 0) {}
};

void step_soa(ParticlesSoA& ps, float dt) {
    const std::size_t n = ps.x.size();
    // 지역 포인터로 꺼내어 벡터 간접 참조를 줄이고 루프 불변성을 컴파일러에 명확히 전달
    float* px = ps.x.data();
    float* py = ps.y.data();
    float* pz = ps.z.data();
    const float* pvx = ps.vx.data();
    const float* pvy = ps.vy.data();
    const float* pvz = ps.vz.data();

    for (std::size_t i = 0; i < n; ++i) {
        px[i] += pvx[i] * dt;
        py[i] += pvy[i] * dt;
        pz[i] += pvz[i] * dt;
    }
}

int main() {
    std::vector<ParticleAoS> aos(1024);
    ParticlesSoA soa(1024);
    step_aos(aos, 0.016f);
    step_soa(soa, 0.016f);
    return 0;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 대량 배치 집계, 물리/신호 처리, 컬럼나 분석(Columnar DB인 Parquet/DuckDB/ClickHouse가 열 단위 저장을 채택하는 핵심 이유)처럼 **소수 필드를 전체 행에 걸쳐 스캔**할 때는 SoA가 압도적입니다. 반대로 유저 프로필 ID 조회처럼 **무작위 단일 엔티티의 모든 필드를 한 번에 읽는** OLTP 트랜잭션 워크로드에서는 AoS가 캐시 미스 1번으로 끝나므로 유리합니다(SoA는 필드 개수만큼 별도 배열의 캐시 라인을 건드려야 합니다). 두 요구가 공존할 때는 SIMD 폭(예: 8개 또는 16개) 단위로 묶어 타일화하는 **AoSoA(Array of Structures of Arrays)** 하이브리드를 씁니다.
* **면접·실무 함정:**
  1. **포인터 별칭(Pointer Aliasing)으로 인한 벡터화 실패:** C/C++에서 `float* px`와 `const float* pvx`가 메모리상 서로 겹칠 가능성이 있다고 컴파일러가 판단하면(특히 외부 포인터를 인자로 받을 때), 앞선 `px[i]` 쓰기가 다음 `pvx[i+1]` 읽기에 영향을 줄 수 있어 SIMD 벡터화를 포기합니다. 이럴 때는 서로 다른 컨테이너 소유임을 명확히 하거나, 비표준 확장(`__restrict__`) 또는 출력 버퍼 분리, 컴파일 타임 루프 리팩터링(`std::transform` 등)으로 별칭 모호성을 없애야 합니다.
  2. **구조체 내부 패딩 낭비:** AoS 구조체를 쓸 때도 `bool(1B) → uint64_t(8B) → bool(1B)` 순으로 선언하면 정렬 규칙 때문에 중간에 `7B + 7B = 14B`의 빈 구멍이 생깁니다. 필드를 큰 정렬 단위에서 작은 단위 순(`8B → 4B → 2B → 1B`)으로 내림차순 배치하는 습관만으로도 구조체 크기와 캐시 미스를 크게 줄일 수 있습니다.

---

<a id="mesi-coherence-and-false-sharing"></a>
### `1.2` 캐시 일관성(MESI · Store Buffer)과 거짓 공유(`alignas(64)`) 격리

단일 코어에서는 `64B` 캐시 라인이 공간 지역성을 극대화해 주지만, 멀티코어 환경에서는 코어별 전용 캐시 간 데이터 불일치와 무잠금(Lock-free) 병목이 새로운 문제로 떠오릅니다. 코어 0과 코어 1은 각자 독립된 L1·L2 캐시를 가집니다. 코어 0이 자기 L1 캐시에서만 변수 `x`를 수정하면 코어 1의 L1 캐시에 남아 있는 이전 `x` 값은 낡은 데이터(Stale Data)가 됩니다. 더 나아가 실무에서는 **서로 전혀 다른 변수를 락 없이 각자 수정했는데도 코어 수를 늘릴수록 처리량이 단일 스레드보다 느려지는 역설**이 발생합니다.

하드웨어는 모든 코어가 일관된 메모리 뷰를 보도록 캐시 컨트롤러 수준에서 **캐시 일관성 프로토콜**을 강제합니다. 현대 CPU는 개념적 표준인 **MESI**(실제 구현은 Intel의 MESIF, AMD의 MOESI 등 변형 프로토콜) 상태 기계를 통해 **개별 변수가 아닌 `64B` 캐시 라인 단위**로 상태를 추적합니다.

* **Modified (M):** 현재 코어의 캐시만 최신 수정본을 보유하며 DRAM과 다른 상태(Dirty)입니다. 다른 코어가 이 라인을 읽으려 하면 먼저 변경분을 전달하거나 기록해야 합니다.
* **Exclusive (E):** 현재 코어만 보유하고 있으며 DRAM과 값이 동일한 상태입니다. 다른 코어에 알리지 않고 즉시 `M` 상태로 전환해 쓸 수 있습니다.
* **Shared (S):** 두 개 이상의 코어가 DRAM과 동일한 복사본을 동시에 읽고 있는 상태입니다.
* **Invalid (I):** 다른 코어의 쓰기로 인해 무효화된 상태입니다. 읽으려면 다시 버스를 통해 최신 캐시 라인을 가져와야 합니다.

여기서 첫 번째 병목인 **거짓 공유(False Sharing)**가 발생합니다. 일관성 관리의 최소 단위가 변수가 아니라 `64B` 캐시 라인이기 때문입니다.

1. 스레드 0(코어 0)은 구조체 내 `offset 0`의 `success_count`만 증가시키고, 스레드 1(코어 1)은 `offset 8`의 `error_count`만 증가시킵니다. 논리적으로는 공유 자원이 전혀 없습니다.
2. 그러나 두 필드는 동일한 `64B` 캐시 라인 안에 동거합니다. 코어 0이 `success_count`에 쓰기를 수행하려면 인터커넥트 버스로 소유권 요청(RFO, Request For Ownership) 신호를 보내 **코어 1이 가진 해당 캐시 라인 전체를 `Invalid`로 만들어야** 합니다.
3. 직후 코어 1이 `error_count`를 갱신하려 하면 방금 무효화된 라인을 다시 코어 0으로부터 끌어오며 코어 0의 라인을 `Invalid`로 격하시킵니다.
4. 락을 전혀 쓰지 않았음에도 캐시 라인이 코어 간 인터커넥트를 끊임없이 왕복(Cache-line Ping-pong)하며 모든 쓰기가 하드웨어 수준에서 직렬화됩니다.

물론 패딩에도 트레이드오프가 있습니다. `alignas(64)` 패딩은 거짓 공유를 완화하지만 `8B` 변수 하나에 `64B`를 소비해 메모리 사용량을 8배로 늘리고 캐시 내부의 유효 데이터 밀도를 떨어뜨립니다. 따라서 읽기 전용 설정값이나 단일 스레드만 접근하는 객체에 무분별하게 패딩을 넣으면 오히려 유효 캐시 용량만 낭비되어 전체 캐시 미스율이 상승합니다.

두 번째로, 순수 MESI 프로토콜만으로는 성능이 나오지 않기 때문에 현대 CPU가 도입한 **Store Buffer(스토어 버퍼)**와 **Invalidation Queue(무효화 큐)**의 존재를 이해해야 합니다. 코어 0이 `Shared` 또는 `Invalid` 상태의 캐시 라인에 쓰기를 수행할 때, 다른 모든 코어로부터 무효화 응답(Invalidate ACK)이 돌아올 때까지 파이프라인을 멈추고 기다리면 수십 사이클이 낭비됩니다. 이를 피하기 위해 코어 0은 쓰기 데이터를 코어 내부의 **Store Buffer**에 먼저 기록한 뒤 즉시 다음 명령어로 넘어갑니다(같은 코어가 직후 해당 주소를 읽으면 **Store-Buffer Forwarding**을 통해 버퍼 값을 바로 읽어 일관성을 유지합니다). 반대로 메시지를 받는 코어 1 역시 들어온 무효화 요청을 **Invalidation Queue**에 쌓아두고 즉시 ACK를 먼저 보낸 뒤 나중에 비동기로 자기 L1 라인을 무효화합니다.

이 Store Buffer와 Invalidation Queue의 지연 전파가 바로 **메모리 순서 재배치(Memory Reordering)의 물리적 근원**입니다. 예를 들어 `x86-64` TSO(Total Store Order) 환경에서도 Store Buffer 때문에 먼저 수행한 쓰기(`Store`)보다 뒤따르는 읽기(`Load`)가 다른 코어 관점에서 먼저 관찰될 수 있으며(StoreLoad Reordering), ARM64 같은 약한 메모리 모델에서는 더 넓은 재배치가 일어납니다. 따라서 멀티코어 간 동기화 정확성은 MESI가 아니라 Part 2(`3.6`)에서 다루는 `std::atomic` 메모리 순서(`acquire`/`release`/`seq_cst`)와 하드웨어 메모리 배리어(`mfence`/`dmb`)가 책임집니다.

```cpp
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <thread>
#include <vector>

// [병목] 두 원자 변수가 16B 안에 나란히 배치되어 단일 64B 캐시 라인을 공유함 (False Sharing)
struct PackedCounters {
    std::atomic<std::uint64_t> worker0_ops{0}; // offset 0
    std::atomic<std::uint64_t> worker1_ops{0}; // offset 8 -> 코어 간 RFO 무효화 폭풍 발생
};

// [해결] 정렬 지정자로 각 카운터를 서로 다른 캐시 라인 시작 주소에 강제 배치
// x86-64는 64B, Apple Silicon 등 일부 ARM64까지 포괄하려면 128B 지정
inline constexpr std::size_t kCacheLineBytes = 64;

struct AlignedCounters {
    alignas(kCacheLineBytes) std::atomic<std::uint64_t> worker0_ops{0}; // offset 0
    alignas(kCacheLineBytes) std::atomic<std::uint64_t> worker1_ops{0}; // offset 64
};

// [권장 대안] 쓰기 경합 자체를 줄이는 스레드 로컬 샤딩 후 주기적/종료 시 병합 패턴
struct alignas(kCacheLineBytes) ThreadShard {
    std::uint64_t local_ops = 0;
};

std::uint64_t run_sharded_work(std::size_t num_threads, std::uint64_t iters_per_thread) {
    std::vector<ThreadShard> shards(num_threads);
    std::vector<std::thread> workers;
    workers.reserve(num_threads);

    for (std::size_t t = 0; t < num_threads; ++t) {
        workers.emplace_back([&shards, t, iters_per_thread]() {
            // 코어 전용 L1 캐시 라인에만 비원자 일반 쓰기 수행 -> RFO 트래픽 없음
            std::uint64_t acc = 0;
            for (std::uint64_t i = 0; i < iters_per_thread; ++i) {
                acc += 1;
            }
            shards[t].local_ops = acc;
        });
    }
    for (auto& w : workers) {
        w.join();
    }

    std::uint64_t total = 0;
    for (const auto& s : shards) {
        total += s.local_ops;
    }
    return total;
}

int main() {
    PackedCounters packed;
    AlignedCounters aligned;
    packed.worker0_ops.fetch_add(1, std::memory_order_relaxed);
    aligned.worker1_ops.fetch_add(1, std::memory_order_relaxed);
    return (run_sharded_work(2, 1000) == 2000) ? 0 : 1;
}
```
*(참고: C++17 표준에 `std::hardware_destructive_interference_size`가 도입되었으나, 컴파일러 타깃 옵션(`-mtune`) 변경 시 구조체 크기가 달라져 라이브러리 ABI 호환성이 깨질 수 있으므로 실무 프로덕션 코드에서는 `64` 또는 `128` 상수를 명시적으로 고정하는 경우가 많습니다.)*

**실무 선택 기준 및 함정**
* **선택 기준:** 패딩(`alignas(64)`)은 **복수 코어에서 초당 수십만 회 이상 빈번히 쓰기(Write/Atomic)가 경합하는 인접 상태 변수**(워커 스레드별 통계 카운터, 링 버퍼의 `head` 포인터와 `tail` 포인터)에만 선별 적용합니다. 더 나은 설계는 각 스레드가 스레드 로컬(`thread_local`) 또는 `alignas(64)` 샤드 변수에 먼저 누적한 뒤 주기적으로만 전역 집계 변수에 병합하는 것입니다.
* **면접·실무 함정:**
  1. **읽기 공유는 거짓 공유가 아닙니다:** 여러 코어가 같은 캐시 라인의 변수들을 **읽기만** 하면 모두 `Shared(S)` 상태를 유지하므로 무효화 트래픽이 전혀 발생하지 않습니다. 최소 한쪽 코어가 **쓰기**를 수행할 때만 문제가 됩니다.
  2. **캐시 일관성 ≠ 연산 원자성:** MESI는 수정된 캐시 라인이 결국 다른 코어에 전파됨을 보장할 뿐, `count++`(읽기 → 덧셈 → 쓰기) 3단계 사이의 끼어들기나 Store Buffer로 인한 명령어 순서 재배치까지는 막아주지 않습니다.

---

<a id="roofline-model-and-arena-allocator"></a>
### `1.6` Roofline 모델(`FLOPs/Byte` 산술 강도)과 핫 패스 무할당(Arena / `thread_local` Bump 할당자)

앞선 절들(`0.0 → 1.2`)에서 파이프라인·분기·레이아웃·캐시 일관성을 최적화했더라도, 현재 워크로드가 **연산 능력(Compute)에 묶였는지, 메모리 대역폭(Memory Bandwidth)에 묶였는지** 진단하지 못하면 엉뚱한 최적화를 하게 됩니다. 이를 한눈에 판별하는 성능 모델이 **Roofline 모델**입니다.

Roofline 모델은 달성 가능한 최대 성능(`GFLOP/s` 또는 `Ops/s`)을 다음 두 천장의 최솟값으로 정의합니다.

* **달성 가능 성능 = `min(Peak Compute 성능, Peak Memory 대역폭 × 산술 강도)`**
* **산술 강도 (Arithmetic Intensity, `FLOPs / Byte`):** 메인 메모리(DRAM)와 CPU 사이에서 1바이트를 전송할 때마다 실제로 수행하는 연산 횟수의 비율입니다.

이 공식은 성능을 두 구역으로 가릅니다.

1. **메모리 바운드(Memory-Bound) 구역:** 산술 강도가 임계점(Ridge Point)보다 낮은 영역입니다. 예를 들어 `c[i] = a[i] + b[i]` 벡터 덧셈은 `double` 2개를 읽고(`16B`) 1개를 쓰는(`8B`) 동안 덧셈 단 `1`회만 수행하므로 산술 강도가 `1 / 24 ≈ 0.042 FLOPs/Byte`에 불과합니다. 이 상태에서는 SIMD 폭을 2배로 키우거나 CPU 코어 수를 늘려도 DRAM 메모리 버스가 이미 포화되어 속도가 오르지 않습니다. 탈출하려면 **캐시 블로킹(Cache Tiling)**으로 L1/L2 캐시 안에서의 데이터 재사용률을 높이거나, **루프 퓨전(Loop Fusion)**으로 중간 배열의 DRAM 왕복을 제거하고, 필요 시 `float16`/`int8` 양자화로 전송 바이트 수 자체를 줄여야 합니다.
2. **연산 바운드(Compute-Bound) 구역:** 산술 강도가 임계점 오른쪽에 있는 영역입니다(예: 캐시 타일링이 적용된 고밀도 행렬 곱셈 GEMM). 데이터 한 번을 캐시에 올려 수십~수백 회 연산을 재사용하므로 DRAM 대역폭에 여유가 있으며, FMA(Fused Multiply-Add), SIMD 벡터화, ILP 언롤링이 곧바로 성능 향상으로 직결됩니다.

한편 실무 백엔드·게임·금융 서버의 핫 패스(Hot Path)에서는 알고리즘 자체보다 **동적 힙 할당(`malloc`/`new`)이 메모리 바운드와 캐시 미스를 유발하는 주범**인 경우가 많습니다. 요청 하나를 처리할 때마다 작은 객체를 수십 개씩 `new`로 할당하고 `delete`하면 다음 비용이 연쇄적으로 발생합니다.

* **할당자 메타데이터 및 경합:** 범용 힙 할당자(`ptmalloc2`, `jemalloc`, `tcmalloc`)는 크기별 빈 블록 리스트(Free-list)를 탐색·분할·병합해야 하며, 스레드 간 아레나 잠금이나 원자적 CAS 연산이 끼어들 수 있습니다.
* **힙 파편화와 공간 지역성 붕괴:** 시간차로 해제·재할당된 객체들은 힙 전역에 흩어져 배치되므로, 결과적으로 `0.0`에서 본 포인터 체이싱과 캐시 미스를 다시 불러옵니다.

이를 회피하는 실무 정석이 **핫 패스 무할당(Zero-Allocation)**이며, 대표 구현이 **Arena(Bump / Linear) 할당자**입니다. 요청이나 프레임 시작 시점에 연속된 대형 버퍼를 미리 잡아두고, 할당 요청이 올 때마다 현재 커서(`offset`)를 정렬 경계(`align_up`)로 올린 뒤 크기만큼 더해주기만 합니다. 단 2~3개의 CPU 명령어로 `O(1)` 할당이 끝나며, 할당된 객체들이 물리적으로 빈틈없이 연속 배치되어 캐시 지역성이 극대화됩니다. 개별 `free()`는 지원하지 않고 요청·프레임이 끝날 때 `cursor = 0`으로 단숨에 초기화(`reset()`)하며, 이를 `thread_local`로 두면 멀티스레드 락 경합과 거짓 공유마저 피할 수 있습니다.

```cpp
#include <cstddef>
#include <cstdint>
#include <memory>
#include <new>
#include <type_traits>
#include <vector>

class ArenaAllocator {
public:
    explicit ArenaAllocator(std::size_t capacity_bytes)
        : buffer_(capacity_bytes), offset_(0) {}

    // 복사 금지: 내부 포인터 소유권 혼선 방지
    ArenaAllocator(const ArenaAllocator&) = delete;
    ArenaAllocator& operator=(const ArenaAllocator&) = delete;

    void* allocate(std::size_t size, std::size_t alignment = alignof(std::max_align_t)) {
        // alignment는 2의 거듭제곱이어야 비트 마스크 정렬이 유효함
        const std::uintptr_t base = reinterpret_cast<std::uintptr_t>(buffer_.data());
        const std::uintptr_t current = base + offset_;
        const std::uintptr_t aligned = (current + alignment - 1) & ~(alignment - 1);
        const std::size_t next_offset = static_cast<std::size_t>(aligned - base) + size;

        if (next_offset > buffer_.size()) {
            return nullptr; // 핫 패스 예외 대신 명시적 실패 또는 청크 체이닝 선택
        }
        offset_ = next_offset;
        return reinterpret_cast<void*>(aligned);
    }

    template <typename T, typename... Args>
    T* create(Args&&... args) {
        // reset()이 소멸자를 호출하지 않으므로 자명하게 소멸 가능한 타입만 허용
        static_assert(std::is_trivially_destructible_v<T>,
                      "ArenaAllocator::create requires trivially destructible types");
        void* mem = allocate(sizeof(T), alignof(T));
        if (!mem) return nullptr;
        return std::construct_at(static_cast<T*>(mem), static_cast<Args&&>(args)...);
    }

    // 개별 해제를 생략하고 요청/프레임 단위로 O(1) 일괄 회수
    void reset() noexcept { offset_ = 0; }
    std::size_t used_bytes() const noexcept { return offset_; }

private:
    std::vector<std::byte> buffer_;
    std::size_t offset_;
};

struct OrderEvent {
    std::uint64_t order_id;
    double price;
    std::uint32_t qty;
};

int main() {
    thread_local ArenaAllocator request_arena(64 * 1024); // 스레드별 64KiB 고정 스크래치
    request_arena.reset();

    OrderEvent* ev = request_arena.create<OrderEvent>(OrderEvent{1001, 42.5, 10});
    if (!ev) return 1;
    const std::size_t used = request_arena.used_bytes();
    request_arena.reset();
    return (used >= sizeof(OrderEvent) && request_arena.used_bytes() == 0) ? 0 : 1;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** HTTP 요청 파싱, AST/컴파일러 패스, 게임 루프 1프레임 스크래치 버퍼처럼 **수명이 동일한 단기 객체들을 대량 생성했다가 한꺼번에 버리는 구간**에 Arena(또는 C++17 표준 `std::pmr::monotonic_buffer_resource`)를 적용합니다. 반면 수명이 제각각이고 장기간 유지되는 세션 객체에는 적합하지 않습니다.
* **면접·실무 함정:**
  1. **비자명 소멸자(Non-trivial Destructor) 누수:** Arena 안에 `std::string`이나 `std::vector` 같은 외부 힙 소유 객체를 `placement new`로 생성한 뒤 소멸자 호출 없이 `reset()`만 하면, Arena 메모리는 재사용되지만 내부 문자열이 쥐고 있던 외부 힙 메모리가 영구 누수됩니다. 반드시 `std::is_trivially_destructible_v`로 제한하거나 별도 소멸자 리스트를 관리해야 합니다.
  2. **수명 경계 이탈(Dangling Pointer):** 요청 처리 중 `request_arena.reset()` 이후에도 살아남아야 하는 캐시나 전역 큐에 Arena 포인터를 그대로 넘기면 즉시 `Use-After-Free` 버그로 이어집니다.

---

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **지연 위계 & ILP (`0.0`)** | `64B` 라인 인출 + 프리페처가 DRAM 병목을 완화하며, 슈퍼스칼라 비순차 실행이 독립 명령어를 병렬 발행 | 포인터 체이싱·열 우선 순회로 직렬 캐시 미스 폭증, 단일 누산기 의존성 사슬로 실행 포트 유휴 대기 | 연속 배열(`std::vector`/TypedArray) 우선, B+Tree 밀집 구조, 4~8개 독립 누산기로 사슬 해체 |
| **분기 예측 & `cmov` (`0.4`)** | BTB/PHT/RAS가 파이프라인 정지를 막으나 실패 시 ~15~20 사이클 플러시, `cmov`는 데이터 선택으로 분기 제거 | 비정렬·무작위 50:50 조건 분기에서 예측 실패 폭주; 혹은 느린 DRAM 로드에 `cmov`를 써서 투기 실행 이점 상실 | 무작위 단순 선택은 `cmov`/비트 마스크로 전환, 99:1 희소 오류 경로는 분기 유지 + `[[likely]]`/`[[unlikely]]` |
| **캐시 라인 & SoA·SIMD (`0.8`)** | 핫 필드를 별도 연속 배열(`SoA`)로 분리해 `64B` 라인 밀도를 높이고 SIMD 레지스터 일괄 적재 활성화 | 비대한 `AoS` 구조체 순회 시 콜드 필드가 L1/L2를 오염시키고 포인터 별칭 때문에 SIMD 자동 벡터화 무산 | 배치 스캔은 `SoA`(또는 `AoSoA`), 단건 랜덤 조회는 `AoS`, 구조체 필드는 큰 정렬 단위부터 내림차순 배치 |
| **MESI · Store Buffer (`1.2`)** | 코어 간 일관성 최소 단위가 `64B` 라인이며, Store Buffer/Invalidation Queue가 쓰기 지연을 숨김 | 락 없는 멀티스레드 인접 카운터가 RFO 캐시 라인 핑퐁(거짓 공유)을 유발해 코어를 늘릴수록 성능 급락 | 쓰기 경합 변수만 `alignas(64)`(ARM64 포함 시 `128`) 격리, 더 좋게는 `thread_local` 샤드 누적 후 병합 |
| **Roofline & Arena (`1.6`)** | 성능 상한 = `min(연산 한계, 메모리 대역폭 × 산술 강도)`; Arena는 커서 이동만으로 `O(1)` 무잠금 할당 | 메모리 바운드 코드에 코어만 증설해 대역폭 포화; 요청마다 `malloc`/`new` 반복으로 힙 파편화·락 경합 | 캐시 타일링·루프 퓨전으로 산술 강도 상향; 요청/프레임 단위는 `thread_local` Arena 할당 후 `reset()` |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 데이터가 전부 L1 캐시에 있는데도 합산 루프 속도가 기대만큼 나오지 않는 이유는 무엇인가요?**
>   **A.** 단일 누산기(`acc += a[i]`)가 이전 반복 결과가 나와야 다음 덧셈을 시작할 수 있는 루프 운반 데이터 의존성 사슬을 형성해 슈퍼스칼라 실행 포트들이 유휴 대기하기 때문이며, 4~8개의 독립 누산기로 사슬을 쪼개 ILP를 열면 해결됩니다.
> * **Q. 왜 `cmov` 기반 Branchless 코드가 항상 일반 `if` 분기보다 빠르지 않나요?**
>   **A.** `cmov`는 참·거짓 양쪽 피연산자를 모두 선행 계산해야 하는 데이터 의존성을 만들기 때문에, 분기 예측률이 매우 높거나(95%+) 한쪽 경로에 캐시 미스·나눗셈 같은 고비용 연산이 있으면 투기 실행이 가능한 일반 분기가 더 빠릅니다.
> * **Q. 락을 전혀 쓰지 않고 서로 다른 변수를 스레드별로 수정했는데 왜 멀티코어에서 오히려 느려지나요?**
>   **A.** 하드웨어 캐시 일관성(MESI)의 추적 단위가 변수가 아니라 `64B` 캐시 라인이므로, 같은 라인에 동거한 두 변수에 쓰기가 발생할 때마다 RFO 신호로 상대 코어 캐시를 무효화하는 거짓 공유(Cache-line Ping-pong)가 일어나 쓰기가 직렬화되기 때문입니다.
> * **Q. 메모리 바운드(Memory-Bound) 구간에서 SIMD 벡터 너비를 늘려도 성능이 오르지 않는 이유와 해법은 무엇인가요?**
>   **A.** Roofline 모델에서 DRAM 메모리 대역폭 천장에 이미 닿아 연산 유닛이 데이터를 기다리고 있기 때문이며, SIMD 증설 대신 캐시 블로킹(Tiling)·루프 퓨전·데이터 압축으로 산술 강도(`FLOPs/Byte`)를 높여야 합니다.

---

## 구획 2. 가상메모리, TLB, 요구 페이징·오버커밋, VFS·`mmap`·`fsync` (`2.0 → 3.2`)

<a id="page-table-tlb-and-hugepages"></a>
### `2.0` [Bridge 1] 가상↔물리 주소 변환(4단계 페이지 테이블)과 TLB · Huge Pages

> **선행 기저:** [`../../web/nodejs-nestjs.md`](../../web/nodejs-nestjs.md) `§3.1~3.4`는 프로세스 RSS 구성(Code/Stack/Heap/Off-heap), `Buffer` 슬랩 풀 잔해, 컨테이너 `cgroup` 한도 초과로 인한 `Exit 137` 종료 현상을 다루었습니다. 이 구획(`2.0 → 3.2`)에서는 커널이 가상 주소를 물리 프레임에 매핑하는 페이지 테이블 기저부터 요구 페이징·오버커밋·OS 페이지 캐시·`O_DIRECT`·`fsync` 영속성 경계까지 해부합니다(`Linux x86-64`, 기본 `4KB` 페이지 기준).

모든 프로세스가 물리 DRAM 주소를 직접 다루면 타 프로세스나 커널 메모리를 덮어쓸 수 있고, 프로세스들이 생성·종료될 때마다 가변 크기의 빈 공간이 쪼개지는 **외부 단편화(External Fragmentation)**로 인해 여유 메모리가 총량으로 남아 있어도 연속 큰 블록을 할당할 수 없게 됩니다. 이를 해결하기 위해 가상메모리를 도입하면, 반대로 **매 메모리 접근마다 가상 주소를 물리 주소로 번역해야 하는 추가 변환 오버헤드**가 발생합니다.

커널은 프로세스마다 독립된 선형 가상 주소 공간을 부여하고, 가상 메모리를 고정 크기 **페이지(Page, 기본 `4KB`)**로, 물리 DRAM을 동일 크기의 **프레임(Frame, `4KB`)**으로 쪼개어 매핑합니다. 연속된 가상 배열이라도 실제 물리 DRAM에서는 불연속 프레임에 흩어져 배치될 수 있으므로 외부 단편화가 사라집니다.

전체 가상 주소 공간(`x86-64` 표준 4단계 페이징 기준 유효 `48bit`, `256TB` 공간 — 최신 서버 CPU는 5단계 `57bit` 확장 지원)을 단일 1차원 배열 페이지 테이블로 만들면 프로세스당 수백 `GB`의 테이블 메모리가 필요해집니다. 따라서 하드웨어와 커널은 실제로 사용 중인 영역만 트리로 할당하는 **4단계 계층형 페이지 테이블(`PGD → PUD → PMD → PTE`)**을 사용합니다.

| 가상 주소 비트 구간 (`48bit` 기준) | 역할 및 테이블 단계 | 크기 및 인덱스 수 | 설명 |
| :--- | :--- | :--- | :--- |
| **비트 `47 ~ 39` (`9bit`)** | `PGD` (PML4) 인덱스 | 512개 엔트리 (`4KB`) | `CR3` 레지스터가 현재 실행 중인 프로세스의 `PGD` 물리 시작 주소를 가리킴 |
| **비트 `38 ~ 30` (`9bit`)** | `PUD` (PDPT) 인덱스 | 512개 엔트리 (`4KB`) | 다음 단계 디렉터리 물리 주소 참조 |
| **비트 `29 ~ 21` (`9bit`)** | `PMD` (PD) 인덱스 | 512개 엔트리 (`4KB`) | `2MB` Huge Page 사용 시 이 단계에서 곧바로 물리 프레임 매핑 종료 |
| **비트 `20 ~ 12` (`9bit`)** | `PTE` (PT) 인덱스 | 512개 엔트리 (`4KB`) | 최종 `4KB` 물리 프레임 번호(PFN) + 권한 비트(읽기/쓰기, 유저/커널, `NX` 등) 보유 |
| **비트 `11 ~ 0` (`12bit`)** | 페이지 내부 오프셋 | `2^12 = 4,096 B` | 변환 없이 물리 프레임 내부의 정확한 바이트 위치로 그대로 결합 |

여기서 치명적인 속도 문제가 드러납니다. 변수 하나를 읽기 위해 DRAM에 있는 4단계 페이지 테이블을 매번 순차 조회(**Page Table Walk**)하면 실제 데이터 접근 1번을 위해 **총 5번의 DRAM 접근**이 일어나 메모리 지연이 5배로 폭증합니다.

* **TLB (Translation Lookaside Buffer):** CPU 내부 MMU(Memory Management Unit) 안에 위치한 초고속 주소 변환 전용 하드웨어 캐시입니다. 최근 변환한 `가상 페이지 번호 → 물리 프레임 번호 + 권한` 쌍을 저장해, **TLB Hit 시 페이지 테이블 워킹 없이 `~0.5~1 ns` 수준에서 즉시 물리 주소를 획득**합니다.
* **TLB Reach 한계와 Huge Page(`2MB` / `1GB`):** L1/L2 TLB가 담을 수 있는 엔트리 수는 수백~천수백 개 수준으로 매우 작습니다. `4KB` 기본 페이지를 쓸 때 TLB 엔트리가 1,536개라면 TLB가 커버할 수 있는 메모리 범위(TLB Reach)는 고작 `6MB` 남짓입니다. 수십 `GB` 크기의 DB 버퍼 풀이나 인메모리 캐시에서 무작위 주소 접근이 일어나면 끊임없이 **TLB Miss**가 터져 CPU 하드웨어 페이지 워커가 DRAM을 뒤지느라 성능이 급락합니다. 이때 페이지 크기를 **`2MB` Huge Page**로 키우면 동일 엔트리 수로 커버하는 범위가 **512배(`3GB` 이상)**로 넓어지고 페이지 테이블 깊이도 3단계로 줄어듭니다.

하지만 **명시적 HugePages와 THP(Transparent Huge Pages)** 사이에는 운영상 날카로운 트레이드오프가 존재합니다. Huge Page는 TLB 미스와 페이지 테이블 메모리 사용량을 극적으로 줄이지만, 소량 데이터를 담아도 최소 `2MB` 물리 메모리를 통째로 점유하는 **내부 단편화(Internal Fragmentation)**를 유발합니다. 특히 리눅스가 백그라운드에서 `4KB` 페이지들을 자동으로 `2MB`로 병합해 주는 **THP(Transparent Huge Pages)** 기능은, 메모리가 단편화된 상태에서 연속된 `2MB` 물리 프레임을 확보하기 위해 커널이 직접 메모리 압축·재배치(Direct Compaction)를 수행하는 순간 수십 `ms`의 예측 불가능한 지연 스파이크(Latency Spike)와 `fork()` 시 `2MB` 단위의 거대한 Copy-on-Write 복사를 일으킵니다.

```c
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <unistd.h>

// 2MB 경계로 정렬된 대형 버퍼를 할당하고 커널에 HugePage 힌트를 전달하는 C17 POSIX/Linux 패턴
int main(void) {
    const size_t two_mib = 2UL * 1024UL * 1024UL;
    const size_t pool_bytes = 16UL * two_mib; // 32 MiB 버퍼 풀

    void *pool = NULL;
    if (posix_memalign(&pool, two_mib, pool_bytes) != 0 || pool == NULL) {
        perror("posix_memalign");
        return 1;
    }

#ifdef MADV_HUGEPAGE
    // 리눅스 THP 모드가 'madvise'로 설정된 환경에서 TLB Reach 확장을 요청
    if (madvise(pool, pool_bytes, MADV_HUGEPAGE) != 0) {
        perror("madvise(MADV_HUGEPAGE)");
    }
#else
    // POSIX/비-리눅스 환경에서는 일반 페이지 어드바이스 또는 별도 hugetlb API 사용
    (void)madvise(pool, pool_bytes, MADV_WILLNEED);
#endif

    // 페이지 크기 단위 확인 (x86-64 Linux: 4096, Apple Silicon macOS: 16384)
    const long page_sz = sysconf(_SC_PAGESIZE);
    volatile uint8_t *bytes = (volatile uint8_t *)pool;
    if (page_sz > 0) {
        bytes[0] = 1;
    }

    printf("OS 기본 페이지 크기: %ld B, 풀 시작 주소: %p\n", page_sz, pool);
    free(pool);
    return 0;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** PostgreSQL, MySQL, JVM 대용량 힙처럼 부팅 시점에 고정 크기의 거대 메모리를 예약해 쓰는 워크로드는 커널의 **명시적 HugePages(`vm.nr_hugepages`)**를 사전 할당해 TLB 히트율을 방어합니다. 반면 Redis(백그라운드 스냅샷 시 `fork()` 활용)나 지연에 민감한 저지연 데이터베이스 노드는 **자동 THP를 `never` 또는 `madvise`로 비활성화**하는 것이 프로덕션 표준입니다.
* **면접·실무 함정:** 스레드 문맥 교환이 프로세스 문맥 교환보다 가벼운 가장 결정적인 하드웨어 이유는 레지스터 개수 차이가 아니라 **`CR3` 레지스터 교체 유무**입니다. 동일 프로세스 내 스레드들은 가상 주소 공간(페이지 테이블)을 공유하므로 `CR3`를 바꾸지 않아 TLB 캐시가 그대로 유지되는 반면, 타 프로세스로 전환하면 `CR3`가 바뀌며(PCID 미적용 또는 한계 초과 시) 축적된 TLB 엔트리가 무효화되는 후속 비용이 따릅니다.

---

<a id="demand-paging-swap-and-overcommit"></a>
### `2.4` 요구 페이징, Swap 스래싱, 리눅스 메모리 오버커밋과 OOM Killer

가상 주소 공간과 물리 프레임이 페이지 테이블로 분리된다는 점(`2.0`)은 곧 **가상 할당량(`VIRT`)과 실제 물리 점유량(`RSS`)의 괴리**로 이어집니다. 프로세스가 `1GB` 메모리를 할당 요청했다고 해서 그 즉시 물리 DRAM `1GB`를 내어주면, 실제로는 앞부분 `10MB`만 쓰고 끝나는 수많은 프로세스 때문에 서버 메모리가 순식간에 고갈됩니다. 반대로 물리 메모리를 아끼기 위해 커널이 '어음'을 남발하면, 나중에 모든 프로세스가 동시에 어음 결제를 요구할 때 커널이 정상 프로세스를 강제 사살하는 `Exit 137` 사태가 벌어집니다.

리눅스 커널은 메모리를 **할당 요청 시점**이 아니라 **최초 접근(특히 쓰기) 시점**에 물리 프레임과 연결하는 **요구 페이징(Demand Paging)**으로 동작합니다.

1. **가상 영역 예약 (`VIRT` 증가, `RSS` 불변):** 애플리케이션이 `malloc()`이나 익명 `mmap()`을 호출하면 커널은 프로세스의 가상 주소 공간에 `vm_area_struct`(VMA, 유효 가상 주소 구간 기록) 메타데이터만 추가하고 즉시 성공을 반환합니다. 아직 물리 프레임도, PTE 매핑도 존재하지 않습니다.
2. **페이지 폴트(Page Fault)의 두 갈래:** 프로세스가 예약된 가상 주소에 처음 접근하면 MMU가 유효한 PTE를 찾지 못해 커널로 트랩(Page Fault 예외)을 발생시킵니다. 커널은 VMA 기록을 확인해 적법한 접근인지 검증한 뒤 두 경로 중 하나로 처리합니다.
   * **Minor (Soft) Page Fault:** 디스크 I/O 없이 해결되는 정상 지연 할당입니다. 커널이 빈 물리 `4KB` 프레임을 할당해 `0`으로 초기화한 뒤 PTE에 연결하거나, 이미 물리 메모리에 올라와 있는 공유 라이브러리·페이지 캐시 프레임을 PTE에 이어 붙이기만 하고 명령어를 재개합니다(수 마이크로초 이내). *(단, 잘못된 주소 접근이면 매핑 대신 `SIGSEGV` 시그널을 보냅니다.)*
   * **Major (Hard) Page Fault:** 필요한 데이터가 물리 DRAM에 없어 **디스크(Swap 영역 또는 파일시스템 블록)에서 읽어와야만** 하는 폴트입니다. 디스크 I/O가 끝날 때까지 해당 스레드는 블로킹 대기 상태에 빠집니다(수백 마이크로초 ~ 수십 밀리초).
3. **페이지 회수와 Swap 스래싱(Thrashing):** 가용 물리 메모리가 부족해지면 커널(`kswapd` 데몬 또는 동기식 Direct Reclaim)은 파일 기반의 깨끗한 페이지 캐시를 먼저 버리고, 오랫동안 안 쓰인 익명 메모리(힙·스택) 페이지를 디스크의 Swap 파티션으로 밀어냅니다(Swap-out). 문제는 활성 작업 집합(Working Set)의 크기가 물리 RAM 용량을 넘어설 때입니다. 방금 스왑 아웃한 페이지를 다른 스레드가 즉시 다시 읽으려 하며 Major Page Fault가 연쇄 폭발하고, CPU는 비즈니스 로직 대신 페이지 교체 I/O 대기(`iowait`)만 반복하며 서버 응답률이 매우 낮아지는 **스래싱**에 빠집니다.
4. **메모리 오버커밋(Memory Overcommit)과 OOM Killer:** 리눅스의 기본 설정(`vm.overcommit_memory = 0`)은 휴리스틱 기반으로 물리 RAM + Swap 총량보다 더 많은 가상 메모리 예약 요청을 승인합니다. 특히 부모 프로세스가 `fork()`를 호출할 때 물리 메모리를 즉시 복제하지 않고 페이지 테이블만 읽기 전용으로 공유한 뒤, 실제 수정이 일어난 페이지만 복제하는 **Copy-on-Write(CoW)**가 작동하려면 오버커밋이 필수적입니다(`16GB` RAM 서버에서 `10GB`를 쓰는 프로세스가 자식 프로세스를 띄우더라도 당장 추가 물리 RAM `10GB`가 필요하지 않기 때문입니다). 그러나 여러 프로세스(또는 컨테이너 내부 프로세스들)가 예약해 둔 가상 페이지들에 실제로 쓰기를 강행해 물리 프레임이나 컨테이너 `cgroup`(`memory.max`) 한도가 바닥나면, 커널은 시스템을 살리기 위해 **OOM Killer**를 깨워 점유율이 높고 우선순위가 낮은(`oom_score` 기준) 프로세스에 복구 불가능한 `SIGKILL`(`9`)을 전송합니다(`128 + 9 = Exit 137`, [`../../web/nodejs-nestjs.md`](../../web/nodejs-nestjs.md) `§3.4`의 커널 내부 원인입니다).

이러한 커널 메모리 정책은 가용성과 장애 전파 방식에서 트레이드오프를 낳습니다.

* **Swap 활성화 vs 비활성화:** Swap을 켜두면 일시적인 메모리 급증 시 프로세스가 즉사(`Exit 137`)하는 것은 피할 수 있지만, 컨테이너가 스래싱 상태로 죽지도 않고 수십 초간 좀비처럼 느려져 로드밸런서 헬스체크와 페일오버 판단을 흐립니다. 그래서 Kubernetes 클러스터 노드는 기본적으로 Swap을 끄거나 극도로 제한하여, 한도 초과 시 느린 장애 대신 빠른 재시작(Fail-Fast)을 유도합니다.
* **`vm.overcommit_memory = 2`(엄격 제한):** 오버커밋을 끄고 커밋 한도를 엄격히 계산하면 갑작스러운 OOM Killer 발동을 줄일 수 있으나, 대용량 프로세스가 `fork()` + `exec()`로 외부 명령어를 실행하려 할 때 순간적인 가상 주소 배수 요구량 때문에 `ENOMEM` 실패가 나는 부작용을 감수해야 합니다([`../../web/nodejs-nestjs.md`](../../web/nodejs-nestjs.md) `§2.3`에서 무거운 프로세스가 `fork` 대신 경량 스폰이나 워커 분리를 고려해야 하는 또 다른 이유입니다).

```c
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <unistd.h>

static long get_minor_faults(void) {
    struct rusage usage;
    if (getrusage(RUSAGE_SELF, &usage) != 0) {
        return -1;
    }
    return usage.ru_minflt;
}

int main(void) {
    const size_t alloc_size = 64UL * 1024UL * 1024UL; // 64 MiB
    const long page_size = sysconf(_SC_PAGESIZE);
    const size_t step = (page_size > 0) ? (size_t)page_size : 4096UL;

    const long f0 = get_minor_faults();

    // 1. 가상 주소 공간(VMA)만 예약: 물리 RAM(RSS)은 아직 할당되지 않음
    uint8_t *buf = (uint8_t *)mmap(NULL, alloc_size, PROT_READ | PROT_WRITE,
                                   MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (buf == MAP_FAILED) {
        perror("mmap");
        return 1;
    }
    const long f1 = get_minor_faults();

    // 2. 페이지 보폭으로 첫 쓰기 수행: 매 페이지마다 Minor Page Fault가 터지며 실제 물리 프레임 매핑
    // (호스트에 자동 THP가 켜져 있으면 2MB 단위로 묶여 폴트 횟수가 크게 줄어듦)
    for (size_t offset = 0; offset < alloc_size; offset += step) {
        buf[offset] = 1;
    }
    const long f2 = get_minor_faults();

    printf("예약 직후 Minor Fault 증가량: %ld\n", f1 - f0); // 0에 가까움
    printf("첫 쓰기 후 Minor Fault 증가량: %ld\n", f2 - f1); // 4KB 기준 ~16,384

    munmap(buf, alloc_size);
    return 0;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 모니터링 지표에서 **`VIRT`(`VSZ`)가 수십 `GB`라도 놀랄 필요가 없습니다**(V8/JVM의 가상 주소 예약 영역, 메모리 매핑 파일 등이 포함됩니다). 실제 OOM 위험도는 컨테이너 **`working_set_bytes`(RSS + 회수 불가능한 활성 캐시)**를 기준으로 판단하고 알람을 걸어야 합니다.
* **면접·실무 함정:** 저지연 금융·게임·미디어 서버에서는 부팅 직후 사용할 버퍼를 할당만 해두지 않고 모든 페이지에 미리 `0`을 한 번 기록(Pre-faulting)하거나 `mlockall()` 시스템 콜을 호출합니다. 런타임에 첫 트래픽이 들어오는 순간 수만 건의 Minor Page Fault가 한꺼번에 터지거나 스왑 아웃되어 초기 응답 지연(Tail Latency)이 튀는 현상을 방지하기 위해서입니다.

---

<a id="vfs-page-cache-and-mmap"></a>
### `2.8` VFS(`dentry`/`inode`), OS Page Cache, `mmap` 페이지 폴트와 `O_DIRECT` 경계

요구 페이징이 익명 메모리와 파일 백업 페이지를 통합 관리하듯, 파일 입출력 역시 커널 페이지 캐시 위에서 동작합니다. 리눅스의 모든 파일 접근은 파일시스템 종류(`ext4`, `xfs` 등)를 추상화한 **VFS(Virtual File System)** 계층을 통과합니다.

* **`dentry`와 `inode`의 분리:** 디렉터리 엔트리(`dentry`)는 `'파일 이름 → inode 번호'` 매핑만 들고 있고, 파일의 실제 메타데이터(크기, 권한, 타임스탬프, 실제 디스크 데이터 블록 위치 포인터)는 **`inode`**가 보유합니다. `rm`이나 `unlink()`는 파일 데이터를 지우는 것이 아니라 디렉터리에서 이름을 떼어내 `inode`의 하드 링크 카운트를 `1` 줄일 뿐입니다. 실제 디스크 블록 해제는 **링크 카운트가 `0`이 되고 동시에 이 파일을 열어둔 모든 프로세스의 파일 디스크립터(FD) 참조가 `0`이 될 때** 일어납니다.
* **표준 Buffered I/O와 OS Page Cache:**
  * `read(fd, user_buf, len)`: 커널이 먼저 **OS Page Cache**(여유 물리 RAM을 디스크 블록 캐시로 활용하는 커널 메모리 영역)를 확인합니다. 캐시 미스 시 디스크에서 먼저 커널 Page Cache로 블록을 읽어온 뒤(DMA), 다시 커널 공간에서 유저 공간 버퍼(`user_buf`)로 CPU `memcpy`를 수행합니다.
  * `write(fd, user_buf, len)`: 유저 버퍼의 내용을 커널 **Page Cache 페이지에 복사하고 해당 페이지를 `Dirty`(수정됨)로 표시한 뒤 즉시 반환**합니다. 실제 디스크 기록은 커널 백그라운드 스레드(Writeback 플러셔)가 일정 시간(`dirty_expire_centisecs`, 기본 30초)이나 비율(`dirty_background_ratio`/`dirty_ratio`)에 도달했을 때 비동기로 모아서 내려씁니다.
* **`mmap(MAP_SHARED)`의 제로카피 이점과 치명적 블로킹 함정:**
  `mmap`은 커널의 Page Cache 물리 프레임을 프로세스의 유저 페이지 테이블(PTE)에 직접 매핑합니다. 따라서 `커널 Page Cache ↔ 유저 버퍼` 사이의 CPU 메모리 복사(`memcpy`) 1회가 사라지고 다수 프로세스가 동일 물리 프레임을 공유할 수 있습니다. 그러나 **이벤트 루프(Node.js)나 유저 레벨 스케줄러(Go 고루틴, 비동기 런타임) 환경에서는 `mmap`이 심각한 함정**이 됩니다. 아직 Page Cache에 없는 파일 오프셋을 포인터로 읽는 순간 **시스템 콜이 아닌 일반 메모리 읽기 명령어 한가운데서 Major Page Fault가 발생**하고, 커널이 디스크 I/O가 끝날 때까지 해당 OS 스레드 전체를 강제로 재워버리기 때문에 비동기 런타임이 다른 작업을 스케줄링할 기회를 사실상 박탈당합니다.
* **`O_DIRECT`와 이중 버퍼링(Double Buffering) 우회 경계:**
  대용량 데이터베이스 엔진(InnoDB, RocksDB 등)은 OS Page Cache 대신 자체 Buffer Pool에서 페이지 교체 정책(LRU-K, 2Q)과 체크섬을 직접 통제합니다. 이때 일반 Buffered I/O를 쓰면 같은 디스크 블록이 **커널 Page Cache와 유저 Buffer Pool에 중복 적재(Double Buffering)**되어 RAM 절반을 낭비하고 커널의 예측 불가능한 Writeback 정지에 휘말립니다. 이를 피하기 위해 리눅스에서는 파일을 열 때 **`O_DIRECT`** 플래그를 지정해 OS Page Cache를 완전히 우회하고, 유저 공간 버퍼와 블록 디바이스 컨트롤러 사이에서 직접 DMA 전송을 수행합니다.
  단, `O_DIRECT`는 커널 Page Cache의 버퍼링 도움을 받지 않으므로 **엄격한 정렬 제약**을 강제합니다. 유저 공간 버퍼 시작 주소, 파일 읽기·쓰기 오프셋, 전송 바이트 길이 세 가지 모두가 스토리지 논리 블록 크기(보통 `512B` 또는 `4KB`)의 배수여야 하며, 어긋나면 즉시 `EINVAL` 오류로 거부됩니다. 또한 OS의 자동 순차 프리페치(Read-ahead)도 꺼지므로 애플리케이션이 직접 비동기 I/O(`io_uring` 등)로 I/O 큐 깊이를 채워야 제 속도가 납니다.

```c
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

// 1. 읽기 전용 제로카피 mmap 조회 패턴 (파일 크기 검증 및 안전한 munmap 포함)
int inspect_mmap_header(const char *path, uint32_t *out_magic) {
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd == -1) return -1;

    struct stat st;
    if (fstat(fd, &st) == -1 || st.st_size < (off_t)sizeof(uint32_t)) {
        close(fd);
        return -1;
    }

    void *mapped = mmap(NULL, (size_t)st.st_size, PROT_READ, MAP_SHARED, fd, 0);
    close(fd); // mmap 이후에는 FD를 닫아도 매핑은 유지됨
    if (mapped == MAP_FAILED) return -1;

    // 순차 스캔 예정이라면 커널 프리페치 힌트 제공
    (void)madvise(mapped, (size_t)st.st_size, MADV_SEQUENTIAL);
    *out_magic = *(const uint32_t *)mapped;

    munmap(mapped, (size_t)st.st_size);
    return 0;
}

// 2. O_DIRECT(Linux) / F_NOCACHE(macOS)용 4KB 정렬 버퍼 할당 및 읽기 패턴
int read_direct_aligned(const char *path, size_t block_bytes) {
    const size_t align = 4096;
    if (block_bytes == 0 || (block_bytes % align) != 0) return -1;

    void *aligned_buf = NULL;
    if (posix_memalign(&aligned_buf, align, block_bytes) != 0 || aligned_buf == NULL) {
        return -1;
    }

    int flags = O_RDONLY | O_CLOEXEC;
#ifdef O_DIRECT
    flags |= O_DIRECT; // OS Page Cache 우회: 버퍼 주소·오프셋·크기 모두 섹터 정렬 필수
#endif
    int fd = open(path, flags);
    if (fd == -1) {
        free(aligned_buf);
        return -1;
    }

#if !defined(O_DIRECT) && defined(F_NOCACHE)
    (void)fcntl(fd, F_NOCACHE, 1); // macOS에서 Page Cache 캐싱 비활성화
#endif

    const ssize_t n = pread(fd, aligned_buf, block_bytes, 0);
    close(fd);
    free(aligned_buf);
    return (n >= 0) ? 0 : -1;
}

int main(void) {
    uint32_t magic = 0;
    (void)inspect_mmap_header("/dev/null", &magic);
    (void)read_direct_aligned("/dev/null", 4096);
    return 0;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 읽기 위주의 고정 크기 로컬 인덱스·모델 가중치 파일을 전용 워커 프로세스에서 다룰 때는 `mmap`이 유리합니다. 반면 쓰기가 빈번하거나 네트워크 스토리지(NFS 등 I/O 에러 시 `mmap`은 에러 반환 대신 프로세스에 `SIGBUS` 크래시를 유발합니다)를 쓰거나, 단일 스레드 이벤트 루프 위에서 돌릴 때는 명시적 비동기 I/O(`io_uring`) 또는 스레드풀 기반 `pread`/`pwrite`를 선택해야 합니다. 자체 버퍼 풀을 운영하는 스토리지 엔진은 `O_DIRECT`로 이중 버퍼링을 피합니다.
* **면접·실무 함정 (디스크 100% 포화 장애 단골 질문):** *"서버 디스크가 가득 차서 `50GB`짜리 `app.log` 파일을 `rm`으로 지웠는데 `df -h` 사용량이 전혀 줄지 않습니다. 원인과 해결책은 무엇인가요?"* → 실행 중인 Node.js/서버 프로세스가 여전히 해당 파일의 열린 FD를 쥐고 로그를 계속 쓰고 있기 때문에 `dentry`만 사라졌을 뿐 `inode`와 디스크 블록은 해제되지 않은 상태입니다. 무중단으로 즉시 용량을 비우려면 삭제 대신 파일을 `0` 바이트로 자르는 `truncate -s 0 app.log`(또는 로그 로테이션 시그널 전송 후 재오픈)를 써야 합니다.

---

<a id="fsync-durability-and-atomic-rename"></a>
### `3.2` `write()` 완료의 착각: `fsync`/`fdatasync` 내구성 배리어와 원자적 `rename` 디렉터리 동기화

`2.8`에서 보았듯 표준 `write()` 시스템 콜은 커널의 **OS Page Cache에 `Dirty` 페이지를 복사하고 즉시 성공을 반환**합니다. 따라서 애플리케이션 코드에서 `fs.writeFileSync()`나 `write()`가 에러 없이 기록 바이트 수를 반환한 직후 서버 전원이 차단되면, 방금 기록한 데이터는 휘발성 DRAM과 함께 증발하거나 파일이 `0` 바이트로 깨져 있을 수 있습니다. NVMe SSD조차 DRAM보다 수백 배 느리기 때문에, 운영체제가 매 `write()`마다 실제 저장 매체 기록을 기다리지 않고 백그라운드 Writeback으로 미루기 때문입니다.

진정한 영속성(Durability) 경계를 넘으려면 커널과 스토리지 컨트롤러 양쪽의 휘발성 캐시를 모두 비우는 **동기화 배리어**가 필요합니다.

* **`fsync(fd)` vs `fdatasync(fd)`:**
  * `fsync(fd)`는 해당 파일의 `Dirty` Page Cache 페이지들과 `inode` 메타데이터(수정 시간 `mtime`, 파일 크기 등)를 스토리지로 밀어낼 뿐 아니라, 스토리지 컨트롤러 내부의 휘발성 DRAM 캐시까지 비휘발성 플래시 셀에 확정 기록하도록 플러시 명령을 전달한 뒤에야 반환됩니다.
  * `fdatasync(fd)`는 데이터 복구에 필수적인 메타데이터(예: 파일 크기 증가)를 제외한 부가 `inode` 정보(`mtime`, `atime`) 갱신을 생략합니다. WAL 파일처럼 크기를 미리 할당(Preallocate)해 두고 덮어쓰는 워크로드에서는 불필요한 `inode` 메타데이터 I/O를 1회 이상 줄여 지연 시간을 단축합니다.
* **`ext4` 저널링(`data=ordered`)의 보호 범위 착각:**
  `ext4`의 기본 저널링 모드(`data=ordered`)는 비정상 종료 시 **파일시스템 구조(메타데이터)가 깨지지 않도록 보호할 뿐**, 애플리케이션이 `fsync`하지 않은 데이터 블록의 손실이나 덮어쓰기 도중 전원 차단에 의한 부분 기록(Torn Write)까지 막아주지는 않습니다.

결국 I/O 경로는 **지연·영속성·처리량 사이의 트레이드오프**로 귀결됩니다. 매 쓰기마다 `fsync`를 호출하면 전원 차단에도 데이터가 살아남지만 디스크 왕복 지연과 IOPS 한계에 직접 묶여 처리량이 수십~수백 배 떨어집니다(이를 극복하기 위해 `02`권에서 다루는 데이터베이스 엔진은 여러 트랜잭션의 로그를 한 번의 `fsync`로 묶는 Group Commit과 순차 WAL을 도입합니다).

더 중요한 실무 함정은 **기존 설정 파일이나 상태 파일을 제자리에서 덮어쓰는(In-place Overwrite) 행위**입니다. 기존 파일에 `O_TRUNC`로 열고 쓰는 도중 프로세스나 전원이 죽으면 기존 파일도 사라지고 새 파일도 미완성인 채 남습니다. 이를 막으려면 **동일 파일시스템 내부에서 임시 파일 작성 → `fsync` → 원자적 `rename` → 부모 디렉터리 `fsync`** 5단계를 밟아야 합니다. 특히 마지막 단계인 **부모 디렉터리 FD에 대한 `fsync`**를 빠뜨리면, 새 파일 데이터는 디스크에 내려갔더라도 `'파일 이름 → 새 inode'`를 가리키는 디렉터리의 `dentry` 갱신분이 Page Cache에만 남아 전원 차단 시 파일이 통째로 증발하거나 옛 파일을 가리킬 수 있습니다.

```c
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <unistd.h>

// 전원 차단에 안전한 원자적(Atomic) + 영속적(Durable) 파일 교체 패턴 (C17 POSIX/Linux)
bool write_file_durably(const char *dir_path, const char *tmp_path,
                        const char *final_path, const void *data, size_t len) {
    // 1. 기존 파일을 직접 덮어쓰지 않고 동일 파일시스템 내 임시 파일 생성 (크래시 시 원본 보존)
    int fd = open(tmp_path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
    if (fd == -1) return false;

    // 2. 부분 쓰기(Partial Write) 및 시그널 인터럽트(EINTR)를 고려한 루프 기록
    const unsigned char *bytes = (const unsigned char *)data;
    size_t written = 0;
    while (written < len) {
        ssize_t n = write(fd, bytes + written, len - written);
        if (n < 0) {
            if (errno == EINTR) continue;
            close(fd);
            unlink(tmp_path);
            return false;
        }
        if (n == 0) {
            close(fd);
            unlink(tmp_path);
            return false;
        }
        written += (size_t)n;
    }

    // 3. 임시 파일의 데이터와 inode를 비휘발성 저장 매체까지 강제 확정
    // (rename 이전에 호출하지 않으면 0바이트 또는 미완성 블록을 가리키는 dentry가 남을 수 있음)
    if (fsync(fd) == -1) {
        close(fd);
        unlink(tmp_path);
        return false;
    }
    if (close(fd) == -1) {
        unlink(tmp_path);
        return false;
    }

    // 4. POSIX rename은 동일 파일시스템(동일 마운트 포인트) 내에서 dentry 포인터를 원자적으로 교체함
    if (rename(tmp_path, final_path) == -1) {
        unlink(tmp_path);
        return false;
    }

    // 5. 부모 디렉터리 FD를 열어 fsync해야 교체된 dentry 매핑 자체도 영속화됨
    int dir_fd = open(dir_path, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (dir_fd == -1) return false;

    const bool ok = (fsync(dir_fd) == 0);
    close(dir_fd);
    return ok;
}

int main(void) {
    const char *msg = "config_version=2\n";
    // 실제 사용 시 동일 파일시스템 경로(예: "/var/lib/app", "/var/lib/app/cfg.tmp", "/var/lib/app/cfg") 전달
    (void)msg;
    return 0;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 임시 파일(`tmp_path`)은 반드시 최종 경로(`final_path`)와 **같은 디렉터리(최소한 같은 마운트 파일시스템)**에 두어야 합니다. `/tmp`가 별도 `tmpfs`나 다른 파티션에 마운트된 상태에서 `rename("/tmp/cfg.tmp", "/var/lib/app/cfg")`를 호출하면 `EXDEV`(Cross-device link) 에러로 원자적 교체가 실패합니다. 또한 로그나 사전 할당된 WAL처럼 파일 크기가 변하지 않는 덮어쓰기에는 `fsync()` 대신 `fdatasync()`를 사용해 `inode` 메타데이터 플러시 비용을 절감합니다.
* **면접·실무 함정:**
  1. **`close(fd)`는 디스크 플러시가 아닙니다:** `close(fd)`가 에러 없이 성공해도 커널은 해당 페이지를 여전히 Page Cache의 `Dirty` 상태로 둘 뿐 디스크에 내려쓰지 않습니다. 오히려 `close()` 전에 `fsync(fd)`를 호출해 비동기 Writeback 중 발생한 숨은 I/O 에러(`EIO`, `ENOSPC`)까지 확실히 포착해야 합니다.
  2. **스토리지 쓰기 캐시 기만(Write Cache Lie):** 가상화 환경이나 일부 저가형 디스크 설정에서 스토리지 컨트롤러가 `FLUSH` 명령(`fsync`)을 무시하고 즉시 성공을 반환하도록 구성되면 커널과 DB 엔진의 모든 내구성 보장이 무너집니다. 운영 환경에서는 `hdparm`/NVMe 휘발성 쓰기 캐시 정책과 장애 시 전원 재투입 테스트로 검증해야 합니다.

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **가상메모리 & TLB (`2.0`)** | 4단계 페이지 테이블(`4KB`) 워킹 비용을 MMU 내 TLB 캐시로 상쇄 (`CR3` 기준) | 대용량 버퍼 풀에서 TLB Reach(`~6MB`) 초과로 TLB Miss 폭주, THP Compaction 지연 스파이크 | DB·JVM 힙은 명시적 `vm.nr_hugepages` 사전 할당, Redis·저지연 DB는 자동 THP `never`/`madvise` 설정 |
| **요구 페이징 & OOM (`2.4`)** | VMA 예약(`VIRT`) 후 최초 쓰기 시 Minor/Major Fault로 물리 프레임(`RSS`) 매핑 | 활성 Working Set 초과로 Swap 스래싱, 혹은 `cgroup` 한도 고갈 시 OOM Killer(`Exit 137`) | K8s 노드는 Swap 비활성화(Fail-Fast), `working_set_bytes` 모니터링, 저지연 서버 `mlockall()` 선점 |
| **VFS · Page Cache · `O_DIRECT` (`2.8`)** | `read`/`write`는 OS Page Cache를 경유하고 `mmap`은 직접 매핑, `O_DIRECT`는 Page Cache 우회 | `rm` 후 열린 FD 때문에 디스크 미해제, 비동기 런타임 `mmap` Major Fault 블로킹, DB 이중 버퍼링 | 로그는 `truncate -s 0`, 비동기 서버는 명시적 비동기 I/O, DB 풀은 `4KB` 정렬 버퍼 + `O_DIRECT` |
| **`fsync` & 원자적 `rename` (`3.2`)** | `write()`는 Page Cache에 `Dirty` 표시만 하고 반환, `fsync`/`fdatasync`가 저장 매체까지 플러시 | 전원 차단 시 설정 파일 `0`바이트 유실, `tmpfs` 간 `rename` 시 `EXDEV` 실패, 디렉터리 미동기화로 매핑 증발 | 동일 파일시스템 내 임시 파일 `write` → `fsync` → `rename` → 부모 디렉터리 `fsync` 5단계 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 스레드 문맥 교환이 프로세스 문맥 교환보다 가벼운 가장 큰 하드웨어 이유는 무엇인가요?**
>   **A.** 같은 프로세스 내 스레드는 가상 주소 공간을 공유해 `CR3` 레지스터를 교체하지 않으므로 축적된 TLB 엔트리가 무효화되지 않고 그대로 유지되기 때문입니다.
> * **Q. `VIRT` 메모리가 30GB인데 컨테이너는 정상 동작하는 반면, 4GB 한도에서 `Exit 137`이 발생하는 이유는 무엇인가요?**
>   **A.** `VIRT`는 요구 페이징 전 가상 주소 예약(VMA)만 반영할 뿐이며, 실제 쓰기 접근으로 물리 프레임(`RSS` 및 `cgroup`의 `working_set_bytes`)이 4GB 한도를 넘으면 커널 OOM Killer가 `SIGKILL(9)`(`128+9=137`)을 보내기 때문입니다.
> * **Q. `50GB` 로그 파일을 `rm`으로 삭제했는데 `df -h` 디스크 사용량이 줄지 않는 이유와 무중단 해결책은 무엇인가요?**
>   **A.** `rm`은 디렉터리 엔트리(`dentry`) 연결만 끊어 하드 링크 카운트를 줄일 뿐, 실행 중인 프로세스가 열린 파일 디스크립터(FD)를 쥐고 있으면 `inode`와 디스크 블록이 해제되지 않으므로 `truncate -s 0`으로 파일 크기를 0으로 비우거나 로그 로테이션으로 FD를 재오픈해야 합니다.
> * **Q. Node.js나 Go 같은 비동기 런타임 핫 패스에서 `mmap` 파일 읽기를 피해야 하는 이유는 무엇인가요?**
>   **A.** `mmap` 영역의 아직 Page Cache에 없는 오프셋을 읽는 순간 시스템 콜이 아닌 일반 메모리 참조 도중 Major Page Fault가 터져 디스크 I/O가 끝날 때까지 OS 스레드 자체가 블로킹되므로 이벤트 루프나 고루틴 스케줄러가 정지하기 때문입니다.
> * **Q. 임시 파일을 `fsync`하고 `rename`까지 마쳤는데도 전원 차단 시 새 파일이 사라질 수 있는 이유는 무엇인가요?**
>   **A.** 파일 내용과 `inode`를 `fsync`했더라도 `'파일 이름 → 새 inode'`를 연결하는 부모 디렉터리의 `dentry` 변경분이 Page Cache에만 남아 있을 수 있으므로, `rename` 직후 반드시 부모 디렉터리 FD를 열어 `fsync`해야 합니다.

---

# Part 2. 모드 전환, 멀티코어 원자 동기화, Futex 블로킹과 커널 IPC

## 구획 3. 모드 전환, `cgroups` CFS, 하드웨어 `CAS`·메모리 배리어·ABA (`3.6 → 4.8`)

<a id="mode-switch-namespaces-and-cfs"></a>
### `3.6` [Bridge 2] 유저↔커널 모드 전환(Syscall/vDSO)과 컨테이너 자원 경계(`Namespaces` 개요 · `cgroups v2` CFS 스로틀링)

`../../web/nodejs-nestjs.md`(§1~2의 논블로킹 시스템 콜·`epoll` 이벤트 루프와 §10.1의 컨테이너 `PID 1`·시그널 처리)는 유저 공간 런타임이 커널 인터페이스를 호출해 얻는 결과이며, `../../languages/js-ts.md`의 `SharedArrayBuffer`·`Atomics`는 이 구획에서 다루는 CPU 하드웨어 원자 명령어와 메모리 배리어를 언어 런타임 위로 노출한 래퍼입니다(`Linux x86-64`, `cgroup v2`, C++20 메모리 모델 기준).

일반 함수 호출(`call`)은 수 나노초 이내에 끝나지만, 단 `1B`를 읽는 `read()` 시스템 콜을 수백만 번 반복하면 실제 작업량보다 호출 자체의 오버헤드가 CPU를 지배합니다. 또한 컨테이너 환경에서 애플리케이션이 호스트 자원을 잘못 인식해 수십 개의 워커 스레드를 띄우면, CPU 사용률은 한도에 못 미치는데 응답 지연만 수백 밀리초로 치솟는 스로틀링 장애가 발생합니다. 시스템 콜이 왜 일반 함수 호출과 다른지, 그리고 컨테이너가 왜 가상머신이 아닌지를 알기 위해 특권 링 전환과 선점형 스케줄링, `Namespace`·`cgroup` 분리를 살펴봅니다.

CPU 하드웨어는 임의의 애플리케이션이 페이지 테이블(`CR3`)이나 네트워크 카드를 직접 조작하지 못하도록 실행 권한을 **유저 모드(Ring 3)**와 **커널 모드(Ring 0)**로 분리합니다.

* **모드 전환(Mode Switch) vs 문맥 교환(Context Switch):**
  * **모드 전환:** 프로세스가 `syscall` 명령어를 실행하거나 하드웨어 인터럽트가 발생하면 CPU 권한이 `Ring 3 → Ring 0`으로 승격되고, 유저 레지스터(`RIP`, `RSP` 등)를 해당 스레드의 **커널 스택**에 대피시킨 뒤 커널 핸들러로 점프합니다. 실행 주체인 프로세스·스레드는 그대로 유지되므로 스케줄러 개입은 없으나, Meltdown 취약점 완화 패치인 **KPTI(Kernel Page-Table Isolation)**가 활성화된 환경에서는 유저↔커널 페이지 테이블 전환 비용이 추가되고 커널 코드 실행으로 인해 유저 코드의 L1 명령어·데이터 캐시와 분기 예측기가 오염되는 간접 비용이 뒤따릅니다. *(참고: 리눅스는 `clock_gettime()`처럼 빈번하고 민감하지 않은 조회성 호출의 트랩 비용을 없애기 위해, 커널 시간 페이지를 유저 가상 주소 공간에 읽기 전용으로 매핑해 Ring 3 함수 호출만으로 끝내는 **`vDSO`** 최적화를 제공합니다.)*
  * **문맥 교환:** 커널 모드 진입 후 I/O 대기로 스레드가 블로킹되거나 타임슬라이스가 소진되면, 스케줄러가 현재 스레드의 전체 실행 문맥을 저장하고 **다른 스레드·프로세스로 CPU를 넘기는** 훨씬 무거운 작업입니다(Part 1의 타 프로세스 전환 시 `CR3`/TLB 교체 비용 수반).
* **타이머 인터럽트와 선점형(Preemptive) 스케줄링:**
  무한 루프를 도는 스레드가 스스로 시스템 콜을 호출하지 않더라도 호스트 전체가 멈추지 않는 이유는 하드웨어 **타이머 인터럽트** 덕분입니다. 로컬 APIC 타이머가 주기적(수 밀리초 간격)으로 CPU에 인터럽트를 걸어 강제로 `Ring 0` 커널 스케줄러(`CFS` 또는 Linux 6.6 이상의 `EEVDF`)를 깨우고, 가상 실행 시간(`vruntime`)을 초과한 스레드를 선점해 대기 큐로 밀어냅니다.
* **컨테이너의 실체 — 별도 커널 없는 단일 호스트 프로세스:**
  컨테이너는 게스트 OS 커널을 띄우는 가상머신(VM)이 아니라, 호스트 리눅스 커널 위에서 두 가지 독립된 커널 기능으로 시야와 자원만 가둔 **일반 프로세스**입니다.

| 커널 메커니즘 | 통제 대상 | 주요 하위 요소 및 동작 | 실무 장애 연결점 |
| :--- | :--- | :--- | :--- |
| **`Namespace`** | **가시성 격리** (무엇을 볼 수 있는가) | `pid`(프로세스 번호), `net`(네트워크 스택·포트), `mnt`(파일시스템 루트), `ipc`, `uts`, `user` | 컨테이너 내부에서는 `PID 1`로 보이지만 호스트 커널 시점에서는 일반 PID로 관리됩니다 (`../../web/nodejs-nestjs.md` §10.1) |
| **`cgroup` (`v2`)** | **자원 정산·제한** (얼마나 쓸 수 있는가) | `memory.max`(메모리 상한 → 초과 시 OOM Killer), `cpu.max`(주기당 CPU 사용 시간 할당량), `pids.max` | 호스트는 64코어라도 `cpu.max`가 `200000 100000`(`100ms` 주기당 `200ms` = 2코어 분량)이면 초과 사용 시 강제 일시 정지(**CFS Throttling**)가 발생합니다 |

트레이드오프 측면에서 두 가지 경계를 함께 고려해야 합니다. 첫째, **시스템 콜 배칭(Batching) vs 응답 지연**입니다. `write()`를 `64KB` 버퍼에 모아서 한 번 호출하거나 `io_uring`(유저↔커널 공유 링 버퍼로 시스템 콜 자체를 생략)을 쓰면 모드 전환 비용이 대폭 줄어들지만, 버퍼가 찰 때까지 개별 메시지의 즉시 전송 지연이 늘어날 수 있습니다. 둘째, **컨테이너 vs 마이크로VM(Firecracker 등)**입니다. 컨테이너는 호스트 커널을 직접 공유하므로 기동 속도와 메모리 밀도가 뛰어나지만, 커널 시스템 콜 취약점 하나가 호스트 전체 탈취(Container Escape)로 번질 수 있습니다. 멀티테넌트 격리가 최우선인 서버리스 환경에서는 약간의 오버헤드를 감수하고 경량 하이퍼바이저로 커널까지 분리합니다.

```cpp
#include <cmath>
#include <fstream>
#include <string>
#include <thread>

// 컨테이너 내부에서 호스트 코어 수(64)에 속아 스레드풀을 과다 생성하는 현상을 막는 cgroup v2 파서
unsigned int get_effective_cpu_count() {
    unsigned int host_cpus = std::thread::hardware_concurrency();
    if (host_cpus == 0) host_cpus = 1;

    // cgroup v2 표준 경로: "200000 100000" (2코어 제한) 또는 "max 100000" (제한 없음)
    std::ifstream cpu_max("/sys/fs/cgroup/cpu.max");
    std::string quota_str;
    long period = 0;
    if (cpu_max >> quota_str >> period && quota_str != "max" && period > 0) {
        long quota = std::stol(quota_str);
        if (quota > 0) {
            auto limited = static_cast<unsigned int>(
                std::ceil(static_cast<double>(quota) / static_cast<double>(period)));
            return (limited < host_cpus) ? (limited > 0 ? limited : 1) : host_cpus;
        }
    }
    return host_cpus;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 스레드풀·워커 프로세스 개수를 정할 때는 호스트 물리 코어 수가 아니라 컨테이너에 할당된 **`cgroup` 유효 CPU 쿼터**를 상한선으로 삼아야 합니다(최신 Node.js `os.availableParallelism()`이나 최신 JVM의 컨테이너 인식 플래그가 내부적으로 위 코드와 동일한 `cgroup` 계산을 수행합니다).
* **면접·실무 함정 (CPU 사용률 40%인데 P99 지연이 폭증하는 이유):** `cpu.max`를 `2코어`(`100ms`당 `200ms` 예산)로 제한한 컨테이너 안에 16개의 워커 스레드가 동시에 깨어나 각각 `12.5ms`씩만 일해도 단 `12.5ms` 만에 해당 주기의 `200ms` 예산을 전부 소진합니다. 남은 `87.5ms` 동안 커널 스케줄러가 컨테이너 전체 스레드를 강제 동결(`nr_throttled` 급증)시키므로, 평균 CPU 그래프는 낮아 보여도 실제 요청은 수십~수백 `ms`씩 멈춰 섭니다.

---

<a id="cas-atomics-and-memory-barriers"></a>
### `4.0` 하드웨어 원자 연산(`CAS`)과 C++20 메모리 배리어(`relaxed` · `acquire-release` · `seq_cst`)

Part 1에서 다룬 MESI 프로토콜이 캐시 일관성을 유지해 주더라도, 두 스레드가 동시에 `counter++`를 실행하면 값이 유실됩니다. `counter++`는 기계어 수준에서 **읽기(`LOAD`) → 덧셈(`ADD`) → 쓰기(`STORE`)** 3단계로 쪼개져 그사이에 다른 코어가 끼어들 수 있기 때문입니다. 설령 단일 변수 덮어쓰기만 수행하더라도, 컴파일러 최적화와 CPU의 **비순차 실행(Out-of-Order Execution) 및 Store Buffer** 때문에 코어 A가 기록한 순서(`data = 42` 기록 후 `ready = true` 기록)가 코어 B에게는 거꾸로(`ready == true`인데 `data`는 아직 `0`) 관측되는 현상이 발생합니다.

락 없이 멀티코어 정합성을 맞추려면 **연산의 불가분성(Atomicity)**과 **메모리 가시성 순서(Memory Ordering)** 두 가지를 하드웨어 명령어로 통제해야 합니다.

* **하드웨어 `CAS` (Compare-And-Swap):**
  `x86-64`의 `LOCK CMPXCHG`(ARM64의 `LDXR`/`STXR` 또는 LSE `CAS`) 명령어는 대상 주소를 품은 캐시 라인을 배타 상태(`M`/`E`)로 잠근 채, **"현재 메모리 값이 내가 읽었던 기대값(`expected`)과 같을 때만 새 값(`desired`)으로 교체하고, 다르면 실패를 반환하며 현재 값을 다시 읽어오는"** 과정을 단일 불가분 사이클로 처리합니다. *(주의: 원자 변수가 두 개의 `64B` 캐시 라인 경계에 걸쳐 비정렬 배치되면 캐시 잠금 대신 메모리 버스 전체를 잠그는 **Split Lock**이 발동해 시스템 전체 처리량이 수백 배 급락합니다. 또한 C++20에서는 LL/SC 아키텍처의 가짜 실패를 허용해 루프 내부에 유리한 `compare_exchange_weak`와, 단일 판정용으로 거짓 실패가 없는 `compare_exchange_strong`을 목적에 따라 구분해 사용합니다.)*
* **메모리 순서 모델 (`memory_order`):**
  모든 원자 연산에 가장 강한 전역 순서(`seq_cst`, Store Buffer 완전 플러시 수반)를 강제하면 불필요한 파이프라인 대기가 발생합니다. 실무 시스템 코드는 목적에 맞는 최소한의 메모리 배리어를 선택합니다.

| 순서 모델 | 보장 범위 (재배치 억제 규칙) | 대표 사용처 |
| :--- | :--- | :--- |
| **`relaxed`** | 해당 단일 변수의 연산 원자성만 보장합니다 (주변 메모리 읽기·쓰기와의 순서 보장은 없습니다) | 다른 데이터와 인과관계가 없는 단순 이벤트·통계 카운터 증가 |
| **`release` / `acquire`** | 생산자가 데이터 기록 후 `release`로 저장하고 소비자가 `acquire`로 읽으면, `release` **이전의 모든 쓰기**가 `acquire` **이후의 모든 읽기**에 반드시 가시화됩니다 | 락 구현 내부, 단일 생산자·단일 소비자(SPSC) 링 버퍼, 무잠금 노드 발행 |
| **`seq_cst`** | `acquire`·`release` 보장에 더해 모든 코어가 **단일한 전역 실행 순서**에 합의합니다 (`StoreLoad` 재배치까지 차단) | 기본값(안전 우선), 복수 원자 변수가 교차 의존하는 복잡한 알고리즘 |

```cpp
#include <atomic>
#include <cstdint>

struct Node {
    int value;
    Node* next;
};

// 1. release/acquire 인과관계(Happens-Before) 발행 패턴 + relaxed 통계 카운터
class PublishChannel {
    int payload_ = 0;
    std::atomic<bool> ready_{false};
    std::atomic<std::uint64_t> publish_count_{0};

public:
    void publish(int v) noexcept {
        payload_ = v;
        // 단순 통계 증가는 다른 메모리와 인과관계가 없으므로 relaxed 사용
        publish_count_.fetch_add(1, std::memory_order_relaxed);
        // release 배리어: 위 payload_ 쓰기가 아래 store 이전으로 내려가지 않도록 보장
        ready_.store(true, std::memory_order_release);
    }

    bool try_consume(int& out) noexcept {
        // acquire 배리어: ready_ == true를 관측했다면 payload_ 쓰기도 반드시 가시화됨
        if (!ready_.load(std::memory_order_acquire)) {
            return false;
        }
        out = payload_;
        return true;
    }
};

// 2. CAS 루프를 이용한 무잠금 스택 push
class LockFreePushStack {
    std::atomic<Node*> head_{nullptr};

public:
    void push(int v) {
        Node* new_node = new Node{v, nullptr};
        Node* old_head = head_.load(std::memory_order_relaxed);

        // 다른 스레드가 먼저 head_를 바꿨다면 old_head가 최신 값으로 갱신되며 루프 재시도
        do {
            new_node->next = old_head;
        } while (!head_.compare_exchange_weak(
            old_head, new_node,
            std::memory_order_release,  // 성공 시: new_node 내부 초기화가 소비자에게 반드시 보이도록 보장
            std::memory_order_relaxed   // 실패 시: 단순 재시도이므로 추가 배리어 불필요
        ));
    }
    // 주의: C++처럼 GC가 없는 언어에서 단순 CAS만으로 pop() 후 delete를 수행하면
    // 4.4절에서 설명하는 ABA 문제와 Use-After-Free가 발생하므로 별도 수명 보호 기법이 필수입니다.
};
```

**실무 선택 기준 및 함정**
* **선택 기준:** 스레드 간 인과관계가 없는 단순 메트릭 누적에는 `relaxed`, 생산자→소비자 데이터 발행에는 `release`/`acquire` 쌍, 두 개 이상의 독립적인 원자 변수를 교차 검사하는 알고리즘(예: Dekker/Peterson류 프로토콜)에는 `seq_cst`를 선택합니다.
* **면접·실무 함정:** *"C/C++의 `volatile` 키워드를 쓰면 멀티스레드 동기화가 되는가?"* → **전혀 동기화가 되지 않습니다.** C/C++의 `volatile`은 하드웨어 메모리 맵 I/O(MMIO) 레지스터를 다룰 때 컴파일러가 레지스터 캐싱 최적화를 생략하도록 지시할 뿐, 연산의 원자성(`LOCK` 접두사)도 CPU의 비순차 실행 억제(메모리 배리어)도 전혀 제공하지 않습니다(Java의 `volatile`과 이름이 같아 면접에서 가장 자주 혼동하는 함정입니다).

---

<a id="lockfree-aba-and-reclamation"></a>
### `4.4` Lock-free의 함정: ABA 문제(세대 카운터 패킹)와 지연 회수(Epoch/Hazard 원리)

`4.0절`의 `LockFreePushStack::push`처럼 `CAS` 루프만 쓰면 곧바로 안전한 무잠금 자료구조가 완성될 것처럼 보이지만, 실제로 `pop()`과 메모리 해제가 결합되는 순간 구조적 난관이 드러납니다.

* **Lock-free의 정확한 정의와 두 가지 구조적 한계:**
  **Lock-free(무잠금)**란 단순히 뮤텍스를 안 썼다는 뜻이 아니라, **"임의의 스레드가 OS 스케줄러에 의해 실행 중단되더라도 나머지 스레드 중 최소 하나는 유한 단계 안에 작업을 완료함이 보장되는 성질"**입니다(따라서 플래그 변수에 `CAS` 루프를 도는 스핀락은 락 보유 스레드가 선점되면 전원 멈추므로 Lock-free가 **아닙니다**). Lock-free 자료구조조차 실무에서는 두 가지 벽에 부딪힙니다.
  1. **고경합 시 `CAS` 재시도 폭풍:** 수십 개 코어가 동일한 `head` 포인터 하나에 동시에 `CAS`를 시도하면 1개만 성공하고 나머지 코어는 모두 실패해 루프를 재실행합니다. 이때 코어 간 MESI 캐시 라인 무효화 트래픽이 폭발해 일반 블로킹 뮤텍스보다 오히려 CPU 효율과 처리량이 나빠집니다.
  2. **ABA 문제 (주소 재사용 착시):** `CAS`가 **'객체의 정체성'이 아니라 '비트 패턴(주소값)의 동일성'만 비교**하기 때문에 터지는 치명적 버그입니다.
     * 스레드 1이 무잠금 스택에서 `head = A`(다음 노드는 `B`)를 읽은 직후 타임슬라이스 소진으로 멈춥니다.
     * 그사이 스레드 2가 `A`와 `B`를 모두 `pop`해 메모리를 해제(`free`)한 뒤, 새 노드를 할당했는데 메모리 할당자가 방금 비워진 **동일 주소 `A`**를 재사용해 스택에 `push`합니다(이 새 `A`의 다음 노드는 `nullptr`이며, `B`는 이미 해제되었거나 다른 용도로 쓰이는 중입니다).
     * 깨어난 스레드 1이 `CAS(&head, A, B)`를 실행하면 현재 `head` 주소가 여전히 `A`이므로 **`CAS`가 성공해 버리고**, 스택 `head`는 이미 파괴된 주소 `B`를 가리키며 메모리가 오염됩니다.

ABA 문제와 해제 후 참조(Use-After-Free)를 막으려면 두 가지 접근법 중 하나(또는 조합)가 필요합니다.

* **해결 전략 1 — 세대 카운터(Generation Counter) 패킹:**
  포인터나 슬롯 인덱스 옆에 단조 증가하는 버전 번호(Generation Tag)를 붙여 상태가 바뀔 때마다 태그를 `1`씩 증가시킵니다. 동일한 주소 `A`가 재사용되더라도 태그가 `A#1`에서 `A#3`로 바뀌었으므로 스레드 1의 `CAS`는 실패합니다.
  * **`128bit` 이중 폭 `CAS` (`x86-64` `CMPXCHG16B`, ARM64 `CASP`):** `64bit` 포인터와 `64bit` 태그를 묶어 비교합니다. 단, C++에서 `struct TaggedPtr { Node* ptr; std::uint64_t tag; };`는 컴파일러·타깃 플래그(`-mcx16` 등)에 따라 `std::atomic<TaggedPtr>::is_always_lock_free`가 `false`가 되어 내부적으로 숨겨진 뮤텍스 락을 사용할 수 있습니다.
  * **`64bit` 인덱스·태그 패킹 (`[32bit 세대 카운터 \| 32bit 슬롯 인덱스]`):** 고정 크기 슬롯 풀을 사용할 때는 `std::uint64_t` 하나에 세대 카운터와 배열 인덱스를 패킹합니다. 모든 64비트 아키텍처에서 `std::atomic<std::uint64_t>::is_always_lock_free`가 참으로 보장되며, 노드를 OS 힙에 `delete`하지 않고 내부 프리리스트(Free List)에서 재순환하므로 Use-After-Free도 함께 막을 수 있습니다.
* **해결 전략 2 — 지연 회수 (Deferred Reclamation: Hazard Pointer vs Epoch-Based Reclamation):**
  동적 크기의 노드를 OS에 실제로 `delete`해야 한다면, `pop()` 직후 즉시 해제하지 않고 **현재 해당 노드를 역참조 중인 다른 스레드가 없을 때까지 해제를 미루는** 수거기를 붙여야 합니다(반면 GC 언어에서는 참조 중인 객체가 해제·재사용되지 않아 메모리 회수형 ABA는 완화되지만, 값 기반 논리적 ABA는 여전히 발생하며 이는 DB 낙관적 락에 `version` 컬럼을 두는 원리와 직결됩니다).

| 지연 회수 기법 | 핵심 동작 메커니즘 | 읽기 경로 오버헤드 | 지연 스레드 발생 시 영향 |
| :--- | :--- | :--- | :--- |
| **Hazard Pointer (HP)** | 각 스레드가 자신이 현재 접근 중인 포인터를 스레드별 공용 보호 슬롯(`hazard_ptr`)에 공표하고, 은퇴(`retire`) 목록을 스캔해 어느 슬롯에도 걸려 있지 않은 노드만 `delete`합니다 | 보호 슬롯 등록마다 쓰기 후 `seq_cst` StoreLoad 배리어가 필요해 읽기 비용이 상대적으로 높습니다 | 지연된 스레드가 보호 중인 소수 노드(`O(Threads * K)`)만 남고 나머지 메모리는 정상 회수됩니다 |
| **Epoch-Based Reclamation (EBR)** | 전역 에폭(`0, 1, 2` 순환)을 두고 스레드는 연산 진입 시 현재 에폭에 진입 플래그만 세우며, 모든 활성 스레드가 이전 에폭을 빠져나간 뒤 해당 에폭의 은퇴 노드를 일괄 `delete`합니다 | 읽기 진입 시 가벼운 `acquire` 표시만 필요해 평시 처리량이 매우 높습니다 | **단 한 스레드라도 에폭 임계 구역 내부에서 OS에 선점·지연되면 전체 메모리 회수가 멈추는** 위험이 있습니다 |

```cpp
#include <atomic>
#include <cstdint>
#include <optional>
#include <utility>

// 64비트 [32비트 세대 카운터 | 32비트 슬롯 인덱스] 패킹으로 ABA와 Use-After-Free를 방어하는 Lock-free 스택
template <typename T, std::uint32_t Capacity>
class TaggedFreeListStack {
    static_assert(Capacity > 0 && Capacity < 0xFFFFFFFFu, "유효한 슬롯 범위가 필요합니다");
    static_assert(std::atomic<std::uint64_t>::is_always_lock_free, "64비트 원자 CAS가 lock-free여야 합니다");

    static constexpr std::uint32_t kNullIndex = 0xFFFFFFFFu;

    struct Slot {
        T value{};
        // try_pop()의 CAS 시도 직전에 동시 재사용 스레드가 next를 쓸 수 있으므로 atomic으로 데이터 레이스 방지
        std::atomic<std::uint32_t> next{kNullIndex};
    };

    alignas(64) std::atomic<std::uint64_t> stack_head_{pack(0, kNullIndex)};
    alignas(64) std::atomic<std::uint64_t> free_head_{pack(0, 0)};
    Slot slots_[Capacity]{};

    static constexpr std::uint64_t pack(std::uint32_t tag, std::uint32_t idx) noexcept {
        return (static_cast<std::uint64_t>(tag) << 32) | static_cast<std::uint64_t>(idx);
    }
    static constexpr std::uint32_t unpack_tag(std::uint64_t packed) noexcept {
        return static_cast<std::uint32_t>(packed >> 32);
    }
    static constexpr std::uint32_t unpack_idx(std::uint64_t packed) noexcept {
        return static_cast<std::uint32_t>(packed & 0xFFFFFFFFu);
    }

    std::uint32_t acquire_slot() noexcept {
        std::uint64_t old_free = free_head_.load(std::memory_order_acquire);
        while (true) {
            const std::uint32_t idx = unpack_idx(old_free);
            if (idx == kNullIndex) return kNullIndex;
            const std::uint32_t tag = unpack_tag(old_free);
            const std::uint32_t next_idx = slots_[idx].next.load(std::memory_order_relaxed);
            const std::uint64_t next_free = pack(tag + 1, next_idx);
            if (free_head_.compare_exchange_weak(
                    old_free, next_free,
                    std::memory_order_acq_rel, std::memory_order_acquire)) {
                return idx;
            }
        }
    }

    void release_slot(std::uint32_t idx) noexcept {
        std::uint64_t old_free = free_head_.load(std::memory_order_relaxed);
        while (true) {
            const std::uint32_t tag = unpack_tag(old_free);
            const std::uint32_t head_idx = unpack_idx(old_free);
            slots_[idx].next.store(head_idx, std::memory_order_relaxed);
            const std::uint64_t new_free = pack(tag + 1, idx);
            if (free_head_.compare_exchange_weak(
                    old_free, new_free,
                    std::memory_order_release, std::memory_order_relaxed)) {
                return;
            }
        }
    }

public:
    TaggedFreeListStack() noexcept {
        for (std::uint32_t i = 0; i + 1 < Capacity; ++i) {
            slots_[i].next.store(i + 1, std::memory_order_relaxed);
        }
        slots_[Capacity - 1].next.store(kNullIndex, std::memory_order_relaxed);
    }

    bool try_push(T val) {
        const std::uint32_t idx = acquire_slot();
        if (idx == kNullIndex) return false; // 풀 소진

        slots_[idx].value = std::move(val);
        std::uint64_t old_head = stack_head_.load(std::memory_order_relaxed);
        while (true) {
            const std::uint32_t tag = unpack_tag(old_head);
            const std::uint32_t head_idx = unpack_idx(old_head);
            slots_[idx].next.store(head_idx, std::memory_order_relaxed);
            const std::uint64_t new_head = pack(tag + 1, idx);
            if (stack_head_.compare_exchange_weak(
                    old_head, new_head,
                    std::memory_order_release, std::memory_order_relaxed)) {
                return true;
            }
        }
    }

    std::optional<T> try_pop() {
        std::uint64_t old_head = stack_head_.load(std::memory_order_acquire);
        while (true) {
            const std::uint32_t idx = unpack_idx(old_head);
            if (idx == kNullIndex) return std::nullopt;
            const std::uint32_t tag = unpack_tag(old_head);
            const std::uint32_t next_idx = slots_[idx].next.load(std::memory_order_relaxed);
            // 동일 슬롯 idx가 재할당되어 돌아오더라도 tag가 달라졌으므로 CAS가 실패함
            const std::uint64_t new_head = pack(tag + 1, next_idx);
            if (stack_head_.compare_exchange_weak(
                    old_head, new_head,
                    std::memory_order_acq_rel, std::memory_order_acquire)) {
                T out = std::move(slots_[idx].value);
                release_slot(idx);
                return out;
            }
        }
    }
};
```

**실무 선택 기준 및 함정**
* **선택 기준:** 직접 Lock-free 자료구조를 구현하는 일은 극단적인 저지연 라이브러리나 커널·런타임 내부로 한정해야 합니다. 일반 애플리케이션 계층에서는 검증된 뮤텍스의 경합 범위를 좁히거나(샤딩/Striped Lock), 스레드 간 공유 자체를 없애는 메시지 패싱 구조가 유지보수와 실측 성능 모두에서 안전합니다.
* **면접·실무 함정 (`is_always_lock_free`와 태그 비트 폭):** `128bit` 구조체를 `std::atomic`에 넣었을 때 `is_always_lock_free`를 정적 검증(`static_assert`)하지 않으면, 컴파일러가 락 기반 폴백 코드를 생성해 시그널 핸들러나 실시간 스레드에서 교착이 발생할 수 있습니다. 또한 16비트 이하의 너무 좁은 태그를 쓰면 스레드 1이 선점된 사이 `65,536`번의 갱신이 일어나 태그 자체가 한 바퀴 도는(Wrap-around) 이론적 ABA 가능성이 생기므로 최소 32비트 이상(또는 64비트) 태그 폭을 확보해야 합니다.

---

<a id="spinlock-ttas-vs-adaptive-mutex"></a>
### `4.8` 경쟁 강도별 동기화 비용 역전: TTAS Spinlock(`pause`/백오프) vs Adaptive Mutex 손익분기

락을 잡기 위해 스레드가 CPU 위에서 계속 돌 것인가(Spin), 아니면 커널 대기 큐에 잠들 것인가(Block)의 선택은 **임계 구역 보유 시간과 경합 스레드 수**에 따라 성능이 정반대로 역전됩니다.

* **단순 TAS 스핀락이 멀티코어에서 붕괴하는 이유:**
  단순 TAS(Test-And-Set) 스핀락은 대기 코어 전원이 루프마다 `locked_.exchange(true, acquire)` (`LOCK XCHG`)를 반복 실행합니다. 원자적 쓰기 연산은 하드웨어적으로 캐시 라인 소유권 요청(**RFO, Read-For-Ownership**)을 유발하므로, 대기 중인 모든 코어가 서로의 L1 캐시 라인을 끊임없이 무효화(`Invalid`)시키며 상호연결 버스를 포화시킵니다. 결과적으로 락을 쥔 코어조차 데이터를 쓰고 `unlock()`하기 위해 캐시 라인을 가져오는 데 수백 나노초씩 지연됩니다.
* **TTAS (Test-and-Test-And-Set) + `pause` + 지수 백오프:**
  1. **Test 단계 (읽기 전용 회전):** `locked_.load(std::memory_order_relaxed)`가 `false`가 될 때까지 읽기만 반복합니다. 락이 잠겨 있는 동안 캐시 라인이 각 코어의 L1 캐시에 `Shared(S)` 상태로 머무르므로, 락 보유자가 `unlock()`으로 캐시 라인을 무효화하기 전까지 버스 트래픽이 발생하지 않습니다.
  2. **Test-And-Set 단계:** 읽기로 해제를 확인한 직후에만 `exchange(true, acquire)`를 1회 시도해 RFO 폭풍을 억제합니다.
  3. **하드웨어 `pause`/`yield`와 지수 백오프:** `x86-64`의 `PAUSE`(ARM64의 `YIELD`) 명령은 루프 탈출 시 투기적 메모리 로드 재정렬로 인한 파이프라인 플러시 페널티를 줄이고, SMT(하이퍼스레딩) 환경에서 형제 논리 코어에 실행 파이프라인을 양보합니다. 여기에 상한선(Cap)이 있는 지수 백오프를 결합하면 `unlock()` 직후 대기 코어 전원이 동시에 돌진하는 **Thundering Herd** 현상을 분산할 수 있습니다.
* **Adaptive Mutex와 손익분기(Break-Even Point):**
  리눅스 `futex` 기반 블로킹 뮤텍스(`5.2절`)는 잠들고 깨어나는 문맥 교환 왕복에 보통 `1~5 µs`(수천~수만 사이클)가 듭니다. 따라서 **임계 구역 보유 시간 `T_cs`가 문맥 교환 왕복 비용 `T_ctx`의 절반 이하(수십~수백 `ns`)이고 락 보유 스레드가 선점되지 않는다면** TTAS 스핀이 압도적으로 빠릅니다. 반대로 `T_cs`가 `수 µs` 이상이거나 활성 스레드 수가 물리 코어 수를 초과해 락 보유자가 OS에 선점(Lock Holder Preemption)당하면 스핀락은 다음 타임슬라이스까지 수 밀리초 동안 CPU를 낭비합니다. **Adaptive Mutex**(`glibc`의 `PTHREAD_MUTEX_ADAPTIVE_NP`, Java/Go 런타임 락)는 이 손익분기를 동적으로 결합해, 짧은 예산(`spin_budget`)만큼 TTAS 스핀을 먼저 시도한 뒤 획득하지 못하면 즉시 커널 수면 대기(`futex` / `std::atomic::wait`)로 전환합니다.

| 동기화 방식 | 캐시 버스 트래픽 · CPU 점유 | 선점·과구독(Oversubscription) 내성 | 적정 임계 구역 및 손익분기 |
| :--- | :--- | :--- | :--- |
| **단순 TAS 스핀락** | 매 루프 RFO 발생으로 캐시 무효화 폭풍 및 CPU `100%` 점유 | 매우 취약 (락 보유자 선점 시 전체 정지) | 다중 코어 프로덕션 사용 비권장 |
| **TTAS + `pause`·백오프** | 대기 중 `Shared` 읽기만 수행해 버스 트래픽 최소화 (CPU 점유 유지) | 취약 (코어 수 이내 고정 스레드 전용) | `수십~수백 ns` 이하의 극소 임계 구역, 커널·실시간 핀 스레드 |
| **Adaptive Hybrid Mutex** | 초기 짧은 예산만 TTAS 회전 후 경합 지속 시 CPU 양보 | 양호 (예산 소진 후 OS 대기 큐로 즉시 폴백) | 짧은 구간과 가끔 길어지는 구간이 섞인 범용 고성능 락 |
| **순수 Futex Blocking Mutex** | 무경합 시 `CAS` 1회, 경합 시 즉시 수면으로 CPU `0%` 점유 | 강함 (`cgroup` 스로틀·과구독 환경 안정) | `수 µs` 이상 작업, I/O 경계 외부, 일반 애플리케이션 기본값 |

```cpp
#include <atomic>
#include <cstdint>

inline void cpu_relax() noexcept {
#if defined(__x86_64__) || defined(_M_X64)
    __builtin_ia32_pause();
#elif defined(__aarch64__) || defined(_M_ARM64)
    asm volatile("yield" ::: "memory");
#else
    std::atomic_signal_fence(std::memory_order_seq_cst);
#endif
}

// 1. 캐시 친화적 TTAS + 지수 백오프 스핀락 (물리 코어 이내 짧은 임계 구역 전용)
class alignas(64) TtasBackoffSpinlock {
    std::atomic<bool> locked_{false};

public:
    void lock() noexcept {
        std::uint32_t backoff = 1;
        constexpr std::uint32_t kMaxBackoff = 64;
        while (true) {
            // Test 단계: 읽기 전용 폴링으로 L1 Shared 상태 유지
            while (locked_.load(std::memory_order_relaxed)) {
                for (std::uint32_t i = 0; i < backoff; ++i) {
                    cpu_relax();
                }
                if (backoff < kMaxBackoff) backoff <<= 1;
            }
            // Test-And-Set 단계: 해제 관측 시에만 RFO 소유권 요청
            if (!locked_.exchange(true, std::memory_order_acquire)) {
                return;
            }
        }
    }

    bool try_lock() noexcept {
        return !locked_.load(std::memory_order_relaxed) &&
               !locked_.exchange(true, std::memory_order_acquire);
    }

    void unlock() noexcept {
        locked_.store(false, std::memory_order_release);
    }
};

// 2. C++20 Adaptive Hybrid Mutex: 짧은 TTAS 스핀 후 경합 지속 시 atomic::wait(Linux futex)로 수면 전환
class alignas(64) AdaptiveHybridMutex {
    // 0: unlocked, 1: locked (무대기), 2: locked (경합 대기자 존재)
    std::atomic<std::uint32_t> state_{0};

public:
    void lock() noexcept {
        std::uint32_t expected = 0;
        if (state_.compare_exchange_strong(expected, 1, std::memory_order_acquire, std::memory_order_relaxed)) {
            return;
        }

        // 1단계: 손익분기 내 짧은 스핀(On-CPU 보유자 조기 해제 기대)
        constexpr int kSpinBudget = 64;
        for (int i = 0; i < kSpinBudget; ++i) {
            if (state_.load(std::memory_order_relaxed) == 0) {
                expected = 0;
                if (state_.compare_exchange_weak(expected, 1, std::memory_order_acquire, std::memory_order_relaxed)) {
                    return;
                }
            }
            cpu_relax();
        }

        // 2단계: 예산 소진 시 상태를 2로 올리고 OS 커널 대기 큐로 수면
        while (state_.exchange(2, std::memory_order_acquire) != 0) {
            state_.wait(2, std::memory_order_relaxed);
        }
    }

    void unlock() noexcept {
        if (state_.exchange(0, std::memory_order_release) == 2) {
            state_.notify_one();
        }
    }
};
```

**실무 선택 기준 및 함정**
* **선택 기준:** 일반 유저 공간 백엔드 서버나 컨테이너 워크로드에서는 `std::mutex`·`pthread_mutex`처럼 OS 스케줄러와 협조하는 블로킹/적응형 뮤텍스를 기본으로 사용합니다. 순수 TTAS 스핀락은 스레드가 CPU 코어에 1:1 고정(`pthread_setaffinity_np`)되어 있고 임계 구역이 메모리 복사 몇 줄로 끝나는 고빈도 엔진 내부로 한정해야 합니다.
* **면접·실무 함정 (컨테이너 환경에서의 유저 공간 스핀락 역전):** 컨테이너의 `cpu.max` 예산이 소진되어 CFS 스로틀링(`3.6절`)이 걸리거나 페이지 폴트가 터지면, 락 보유 스레드가 수십 밀리초간 Off-CPU로 밀려납니다. 이때 유저 공간에 수동으로 넣은 순수 스핀락이 돌고 있으면 나머지 스레드들이 남은 CPU 쿼터마저 헛되이 소진해 컨테이너 전체가 더 오래 멈추는 악순환이 벌어집니다.

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **모드 전환과 컨테이너 격리 (`3.6`)** | `syscall` 시 `Ring 3 → 0` 전환(KPTI·캐시 오염 수반), `vDSO`는 조회 호출을 Ring 3에서 처리하며, 컨테이너는 `Namespace`(가시성) + `cgroup v2`(자원 상한)로 격리됩니다 | 호스트 코어 수 기준으로 스레드풀을 과다 생성해 `cpu.max` 주기 예산을 조기 소진하면 CPU 사용률은 낮은데 P99 지연이 폭증(CFS Throttling)합니다 | 스레드풀 상한을 `cgroup` 유효 CPU 쿼터(`os.availableParallelism()` 등)로 산정하고 시스템 콜은 배칭·`io_uring`으로 줄입니다 |
| **원자 연산(`CAS`)과 메모리 배리어 (`4.0`)** | `LOCK CMPXCHG`로 캐시 라인 배타 잠금 후 비교·교체하고, `acquire`/`release`로 Store Buffer·비순차 실행 재배치를 통제합니다 | 비정렬 원자 변수로 Split Lock이 발동해 버스 처리량이 급락하거나, C/C++ `volatile` 오용으로 멀티스레드 데이터 레이스가 발생합니다 | 캐시 라인 경계 정렬(`alignas(64)`)을 지키고, 무관계 카운터는 `relaxed`, 데이터 발행은 `release`/`acquire` 쌍을 사용합니다 |
| **Lock-free 한계·ABA·회수 (`4.4`)** | 유한 단계 진행을 보장하나 고경합 시 `CAS` 재시도 폭풍과 주소 재사용 **ABA**·Use-After-Free가 발생해 세대 카운터나 지연 회수가 필요합니다 | `CAS`가 주소 비트만 비교해 재할당된 노드를 구별하지 못해 스택이 파괴되거나, EBR에서 스레드 1개가 선점되어 전체 메모리 회수가 정지합니다 | 앱 계층은 샤딩 뮤텍스·메시지 패싱을 우선하고, 무잠금 구조는 `64bit` `[태그 \| 인덱스]` 패킹이나 Hazard Pointer·EBR을 결합합니다 |
| **TTAS 스핀락 vs Adaptive Mutex (`4.8`)** | TTAS는 `Shared` 읽기로 RFO 폭풍을 막고 `pause`·백오프로 돌진을 분산하며, Adaptive Mutex는 짧은 스핀 후 OS 수면으로 폴백합니다 | `T_cs`가 길거나 `cgroup` 스로틀·과구독 환경에서 순수 스핀락을 써서 락 보유자가 선점된 동안 대기 코어가 CPU 쿼터를 전량 소진합니다 | 유저 공간은 `futex` 기반 블로킹/적응형 뮤텍스를 기본으로 쓰고, TTAS 스핀락은 코어 고정 + `수십 ns` 임계 구역으로 제한합니다 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 컨테이너 CPU 사용률이 40%밖에 안 되는데 P99 응답 지연이 수백 ms씩 튀는 이유는 무엇인가요?**
>   **A.** `cgroup`의 `cpu.max` 예산이 소수 코어로 제한된 상태에서 과다 생성된 워커 스레드가 주기 초반에 할당량(`quota`)을 순식간에 다 써버리면, 남은 주기 동안 커널이 컨테이너 전체를 강제 정지(CFS Throttling)시키기 때문입니다.
> * **Q. C/C++의 `volatile` 키워드나 `CAS` 루프 스핀락만 쓰면 Lock-free 동기화가 되나요?**
>   **A.** C/C++ `volatile`은 컴파일러 캐싱만 막을 뿐 원자성·메모리 배리어가 전혀 없으며, 스핀락 역시 락 보유 스레드가 선점되면 나머지 스레드가 전원 대기하므로 유한 단계 진행을 보장하는 Lock-free가 아닙니다.
> * **Q. Lock-free 자료구조에서 ABA 문제는 왜 발생하며, 세대 카운터와 지연 회수(HP/EBR)는 각각 무엇을 해결하나요?**
>   **A.** `CAS`가 객체의 정체성이 아닌 비트 패턴만 비교하기 때문에 해제·재할당된 동일 주소를 구분하지 못해 발생하며, 세대 카운터는 버전 태그 불일치로 잘못된 `CAS` 성공을 막고 Hazard Pointer·EBR은 다른 스레드가 참조를 끝낼 때까지 실제 메모리 해제를 지연시켜 Use-After-Free를 방어합니다.
> * **Q. 멀티코어에서 단순 TAS 스핀락 대신 TTAS와 `pause`·Adaptive Mutex를 쓰는 이유는 무엇인가요?**
>   **A.** 단순 TAS는 매 루프마다 RFO 쓰기 트래픽으로 L1 캐시를 무효화하지만 TTAS는 읽기 회전으로 버스 트래픽을 억제하고 `pause`로 파이프라인 페널티를 줄이며, Adaptive Mutex는 짧은 스핀 예산 후 `futex` 수면으로 전환해 선점·긴 임계 구역에서의 CPU 낭비를 방지하기 때문입니다.

---

## 구획 4. 블로킹 동기화(Futex/CondVar), 데드락 4조건, 단일 호스트 IPC (`5.2 → 6.4`)

<a id="futex-mutex-and-condvar"></a>
### `5.2` 블로킹 동기화 체계: Linux `futex` 2단계 경로, Mutex, Semaphore, Condition Variable `while` 재검사

임계 구역(Critical Section)이 길거나 파일·네트워크 처리와 얽혀 있을 때 `CAS` 루프로 계속 도는 스핀락(Spinlock)을 쓰면 대기 스레드들이 CPU 코어 `100%`를 태우며 정작 락을 쥔 스레드의 실행 기회까지 빼앗습니다. 반대로 락을 잡을 때마다 매번 커널 시스템 콜을 호출해 대기 큐를 거치면, 경합이 전혀 없는 평시에도 `3.6절`의 모드 전환 비용을 매번 지불해야 합니다.

현대 운영체제(리눅스의 **Futex — Fast Userspace Mutex**)와 표준 라이브러리의 블로킹 동기화 프리미티브는 유저 공간 원자 연산과 커널 수면 대기를 결합해 이 딜레마를 해결합니다.

* **Futex의 2단계 동작 원리 (`std::mutex` / `pthread_mutex` 내부):**
  1. **무경합 고속 경로 (Fast Path — Ring 3 단독):** 락 획득 시도 시 유저 공간의 `32bit` 정수 상태값에 단일 `CAS`(`0 → 1`)만 수행합니다. 이미 잠겨 있지 않다면 **커널 시스템 콜을 단 한 번도 호출하지 않고** 수 나노초 만에 즉시 락을 획득·해제합니다.
  2. **경합 저속 경로 (Slow Path — Ring 0 수면 대기):** `CAS`가 실패해 경합이 감지되면(구현체에 따라 아주 짧은 적응형 스핀 시도 후) `futex(FUTEX_WAIT)` 시스템 콜을 호출합니다. 이때 커널은 락 상태값이 여전히 '경합 잠김' 상태인지 원자적으로 재확인한 뒤 스레드를 커널 대기 큐에 넣고 수면 상태로 전환해 CPU를 다른 스레드에 양보합니다(재확인을 거치기 때문에 수면 직전에 락이 풀려 영영 깨어나지 못하는 Lost Wakeup이 방지됩니다). 락 보유자가 작업을 마치고 대기자 비트를 확인하면 `futex(FUTEX_WAKE)`로 수면 스레드를 깨웁니다.
* **Mutex vs Counting Semaphore의 본질적 구분:**

| 구분 | Mutex (상호 배제 잠금) | Counting Semaphore (카운팅 세마포어) |
| :--- | :--- | :--- |
| **핵심 개념** | **소유권(Ownership)** — 오직 1개 스레드만 소유합니다 | **허가권 개수(Permits, `N`)** — 소유자 개념이 없습니다 |
| **해제 주체** | 반드시 **락을 획득한 바로 그 스레드**만 해제할 수 있습니다 | 스레드 A가 획득(`acquire`)한 허가권을 **스레드 B가 반납(`release`)**할 수 있습니다 |
| **우선순위 역전 대응** | 소유자가 명확하므로 커널이 **우선순위 상속(Priority Inheritance)**을 적용할 수 있습니다 | 소유자를 특정할 수 없어 우선순위 상속이 불가합니다 |
| **실무 용도** | 공유 메모리 자료구조의 불변식(Invariant) 보호 | 동시 실행 상한 제어(DB 커넥션 풀 슬롯 제한, 외부 API 동시 호출 제한) |

* **Condition Variable(조건변수)과 `while` 루프 강제 규칙:**
  큐에 작업이 들어올 때까지 소비자 스레드가 CPU를 쓰지 않고 기다리려면 뮤텍스만으로는 부족합니다(뮤텍스를 쥔 채 잠들면 생산자가 큐에 넣을 수 없고, 뮤텍스를 풀고 잠드는 두 줄 사이에 생산자의 알림 신호가 유실됩니다). **조건변수(`cv.wait(lock)`)**는 **'뮤텍스 해제 + 대기 큐 진입 수면'을 원자적으로 묶어 수행**하고, 깨어날 때는 반환 직전에 **뮤텍스를 다시 획득**합니다.
  이때 대기 조건 검사는 반드시 `if`가 아닌 **`while (!조건)` 루프**로 감싸야 합니다.
  1. **가짜 기상 (Spurious Wakeup):** 리눅스 시그널 수신으로 인한 시스템 콜 중단이나 다중 코어 Futex 해시 버킷 최적화 특성상, 아무도 `notify`를 호출하지 않았는데도 대기 스레드가 커널에서 깨어날 수 있음을 POSIX와 C++ 표준이 명시적으로 허용합니다.
  2. **새치기 소비 (Stolen Wakeup):** 생산자가 아이템 1개를 넣고 `notify_one()`으로 대기 중이던 소비자 A를 깨웠더라도, 소비자 A가 뮤텍스를 다시 잡기 직전에 마침 새로 진입한 소비자 B가 먼저 뮤텍스를 획득해 그 아이템을 꺼내 가버릴 수 있습니다. `if`문을 썼다면 뒤이어 뮤텍스를 잡은 소비자 A는 빈 큐에서 `pop()`을 강행해 크래시를 일으킵니다.

트레이드오프 측면에서 **Spinlock vs Futex Mutex**를 보면, 임계 구역이 명령어 몇 줄(`수십 ns` 이내)로 극도로 짧고 스레드 수가 물리 코어 수 이하로 고정되어 선점될 일이 없는 커널 인터럽트 핸들러 등에서는 스핀락이 수면·기상 문맥 교환 비용(`수 µs`)을 아껴 유리합니다. 그러나 일반 유저 공간 서버에서는 컨테이너 CFS 스로틀링(`3.6절`)이나 Part 1의 페이지 폴트로 인해 락 보유 스레드가 언제든 수 밀리초간 멈출 수 있으므로 유저 공간 수동 스핀락은 치명적인 성능 저하를 부릅니다. 또한 **Read-Write Lock (`std::shared_mutex`)**은 읽기 스레드끼리 동시 진입을 허용해 읽기 위주 워크로드에 유리해 보이지만, 내부 리더 카운터 원자 연산 오버헤드가 기본 뮤텍스보다 무겁고 쓰기 스레드 기아(Writer Starvation) 제어가 들어가므로, 임계 구역이 아주 짧다면 일반 `Mutex`보다 오히려 느릴 수 있습니다.

```cpp
#include <condition_variable>
#include <cstddef>
#include <mutex>
#include <optional>
#include <queue>
#include <utility>

template <typename T>
class BoundedBlockingQueue {
    std::mutex mtx_;
    std::condition_variable not_full_;
    std::condition_variable not_empty_;
    std::queue<T> queue_;
    const std::size_t capacity_;
    bool closed_ = false;

public:
    explicit BoundedBlockingQueue(std::size_t cap) : capacity_(cap) {}

    bool push(T item) {
        std::unique_lock<std::mutex> lock(mtx_);
        // Spurious Wakeup 및 타 생산자의 새치기에 대비해 반드시 while로 조건 재검증
        while (queue_.size() >= capacity_ && !closed_) {
            not_full_.wait(lock);
        }
        if (closed_) return false;

        queue_.push(std::move(item));
        lock.unlock();        // 깨어난 스레드가 곧바로 뮤텍스 경합에 부딪혀 다시 잠들지 않도록 선해제(Hurry-up 방어)
        not_empty_.notify_one();
        return true;
    }

    std::optional<T> pop() {
        std::unique_lock<std::mutex> lock(mtx_);
        while (queue_.empty() && !closed_) {
            not_empty_.wait(lock);
        }
        if (queue_.empty()) return std::nullopt; // closed_ 상태이며 잔여 작업도 모두 소진됨

        T item = std::move(queue_.front());
        queue_.pop();
        lock.unlock();
        not_full_.notify_one();
        return item;
    }

    void close() {
        {
            std::lock_guard<std::mutex> lock(mtx_);
            closed_ = true;
        }
        // 종료 시에는 대기 중인 모든 생산자·소비자가 종료 플래그를 확인하고 빠져나가도록 전체 기상
        not_empty_.notify_all();
        not_full_.notify_all();
    }
};
```

**실무 선택 기준 및 함정**
* **선택 기준:** 뮤텍스 임계 구역 안에서는 **원칙적으로 네트워크·디스크 I/O나 외부 서비스 호출을 수행하지 않아야 합니다**(`../../web/nodejs-nestjs.md` §7.2에서 DB 트랜잭션 내부 외부 I/O를 금지한 것과 정확히 같은 원리입니다). 공유 상태 복사나 예약만 락 안에서 나노초 단위로 끝내고 무거운 작업은 락 밖에서 수행해야 직렬화 병목을 막을 수 있습니다.
* **면접·실무 함정 (`notify_one` vs `notify_all` 및 우선순위 역전):**
  1. 대기 스레드들의 대기 조건이 서로 다르거나 종료 시그널(`close`)을 전파할 때 `notify_one()`을 잘못 쓰면 조건에 맞지 않는 스레드 하나만 깨어나 다시 잠들면서 시스템 전체가 영구 정지합니다.
  2. 낮은 우선순위 스레드가 뮤텍스를 쥔 채 중간 우선순위 CPU 작업들에 밀려 스케줄링되지 못하면, 그 뮤텍스를 기다리는 최고 우선순위 스레드까지 함께 멈추는 **우선순위 역전(Priority Inversion)**이 발생합니다(이를 해결하기 위해 뮤텍스는 대기 중인 고우선순위 스레드의 우선순위를 보유자에게 일시 대여하는 우선순위 상속을 지원합니다).

---

<a id="deadlock-conditions-and-prevention"></a>
### `5.6` 데드락 성립 4조건과 실무 타파 전략(락 순서 정규화 · `std::scoped_lock` · 타임아웃)

스레드 1은 `계좌 A 잠금 → 계좌 B 잠금` 순으로 이체를 수행하고, 동시에 스레드 2는 반대 방향 이체를 위해 `계좌 B 잠금 → 계좌 A 잠금`을 시도합니다. 두 스레드가 각자 첫 번째 잠금에 성공한 순간 서로 상대방이 쥔 두 번째 잠금이 풀리기만을 무한정 기다리며 관련 자원과 워커 스레드가 영구 동결됩니다. 개별 코드는 정상으로 보이지만 교차 실행 시 시스템이 멈추는 이 현상을 막으려면 코프만(Coffman) 성립 조건과 유사 장애를 정확히 구분해야 합니다.

데드락(Deadlock)은 아래 **4가지 필요충분조건이 동시에 모두 성립할 때만** 발생합니다. 역으로 말하면 실무 설계에서 이 중 **단 하나만 구조적으로 깨뜨려도** 데드락은 성립할 수 없습니다.

1. **상호 배제 (Mutual Exclusion):** 자원을 한 번에 하나의 실행 흐름만 배타적으로 사용할 수 있습니다.
2. **점유 대기 (Hold and Wait):** 이미 최소 하나의 자원을 쥔 상태에서 다른 실행 흐름이 점유 중인 추가 자원을 기다립니다.
3. **비선점 (No Preemption):** 다른 실행 흐름이 쥐고 있는 자원을 중간에 강제로 빼앗을 수 없고 보유자가 스스로 놓을 때만 해제됩니다.
4. **순환 대기 (Circular Wait):** `T1 → T2 → ... → Tn → T1` 형태로 서로 상대의 자원을 기다리는 닫힌 대기 고리(Cycle)가 형성됩니다.

실무 장애 분석 시에는 데드락과 증상이 비슷하지만 원인과 해법이 다른 두 현상을 명확히 구분해야 합니다.
* **라이브락 (Livelock):** 스레드들이 수면 상태로 멈춰 있는 데드락과 달리, 충돌을 피하려고 서로 동시에 양보하고 즉시 재시도하는 동작을 대칭적으로 반복하느라 **CPU는 바쁘게 쓰면서 실제 진행은 한 발짝도 못 나가는 상태**입니다(무작위 지연 **Jitter**를 추가해 대칭 타이밍을 깨뜨려 해결합니다).
* **기아 (Starvation):** 교착 고리는 없지만 불공정한 스케줄링이나 읽기 락 편중 등으로 인해 특정 요청이 계속 뒤로 밀려 유한 시간 내에 자원을 얻지 못하는 현상입니다.

애플리케이션과 데이터베이스 계층에서 데드락을 다루는 실무 전략은 크게 세 갈래로 나뉩니다.

| 전략 분류 | 핵심 메커니즘 (타파하는 조건) | 실무 적용 영역 및 한계 |
| :--- | :--- | :--- |
| **예방 (Prevention)** | 주로 **순환 대기(4번)** 파괴 — 모든 자원에 전역 식별자 순서를 부여해 항상 오름차순으로만 잠금을 획득합니다 | 단일 프로세스 다중 뮤텍스, 동일 DB 내 다중 행 `SELECT ... FOR UPDATE` 정렬 잠금에서 **비용 대비 효과가 가장 확실한 표준 해법**입니다 |
| **회피 (Avoidance)** | 자원 할당 전 미래 최대 요구량을 계산해 안전 상태일 때만 승인합니다 (은행원 알고리즘) | 웹 요청이나 동적 트랜잭션은 실행 전에 앞으로 어떤 행·자원을 잠글지 미리 알 수 없으므로 **현대 서버 실무에서는 사실상 쓰이지 않습니다** |
| **탐지 및 복구 (Detection & Recovery)** | 발생을 허용하되 대기 그래프(`Wait-for Graph`)의 사이클을 주기적으로 탐지하거나 **타임아웃**으로 한쪽을 강제 취소합니다 (**비선점 3번** 타파) | RDBMS 엔진 내부 데드락 감지기(롤백 비용이 작은 트랜잭션을 희생자로 강제 종료), 분산 시스템·외부 락 경계 타임아웃에 사용합니다 |

트레이드오프 측면에서, 전역 락 순서 강제는 런타임 탐지 오버헤드 없이 데드락을 예방하지만, 캡슐화된 서로 다른 모듈·레이어를 넘나들며 호출이 중첩될 때는 하위 모듈이 내부에서 어떤 순서로 락을 잡는지 파악하기 어렵습니다(그래서 락을 보유한 채 외부 콜백 함수나 타 모듈 메서드를 호출하는 **Alien Method Call**을 금기시합니다). 반대로 타임아웃 기반 복구(`try_lock_for`, DB `lock_timeout`)는 구현이 단순하지만, 타임아웃을 너무 짧게 잡으면 단순 트래픽 급증으로 인한 정상 대기를 데드락으로 오판해 불필요한 실패와 재시도 폭풍을 유발하고, 너무 길게 잡으면 장애 감지까지 스레드풀이 고갈됩니다.

```cpp
#include <chrono>
#include <cstdint>
#include <mutex>

struct BankAccount {
    std::uint64_t id;
    std::int64_t balance;
    std::mutex mtx;
};

struct TimedAccount {
    std::uint64_t id;
    std::int64_t balance;
    std::timed_mutex mtx;
};

// 1. 전역 락 순서(Global Lock Ordering) 강제로 순환 대기(4번 조건)를 구조적으로 제거한 이체 함수
bool transfer_safe(BankAccount& from, BankAccount& to, std::int64_t amount) {
    // 함정 방어: 동일 계좌 이체(from == to) 시 비재귀 뮤텍스를 두 번 잠그려다 즉시 자기 교착(Self-Deadlock)에 빠짐
    if (&from == &to) return true;

    // 호출 인자 순서와 무관하게 항상 계좌 ID가 작은 쪽부터 잠금 획득 -> 대기 방향이 단방향(DAG)으로 고정되어 사이클 불가
    BankAccount& first  = (from.id < to.id) ? from : to;
    BankAccount& second = (from.id < to.id) ? to : from;

    std::lock_guard<std::mutex> lock1(first.mtx);
    std::lock_guard<std::mutex> lock2(second.mtx);

    if (from.balance < amount) return false;
    from.balance -= amount;
    to.balance += amount;
    return true;
}

// 2. C++17+ std::scoped_lock: 내부 교착 회피 알고리즘(try_lock 기반 백트래킹)으로 다중 뮤텍스를 안전하게 일괄 잠금
bool transfer_scoped(BankAccount& from, BankAccount& to, std::int64_t amount) {
    if (&from == &to) return true;
    std::scoped_lock lock(from.mtx, to.mtx);
    if (from.balance < amount) return false;
    from.balance -= amount;
    to.balance += amount;
    return true;
}

// 3. 순서 통제가 어려운 경계에서 타임아웃으로 점유 대기·비선점 고리를 끊는 방어 패턴
bool transfer_with_timeout(TimedAccount& from, TimedAccount& to, std::int64_t amount,
                           std::chrono::milliseconds budget) {
    if (&from == &to) return true;
    std::unique_lock<std::timed_mutex> lock_from(from.mtx, std::defer_lock);
    std::unique_lock<std::timed_mutex> lock_to(to.mtx, std::defer_lock);

    if (!lock_from.try_lock_for(budget)) return false;
    if (!lock_to.try_lock_for(budget)) return false; // lock_from은 RAII 소멸자로 자동 해제됨 (호출부에서 Jitter 후 재시도)

    if (from.balance < amount) return false;
    from.balance -= amount;
    to.balance += amount;
    return true;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 애플리케이션 코드나 단일 트랜잭션 내 다중 리소스 갱신(예: 장바구니 여러 상품의 재고를 `FOR UPDATE`로 차감할 때 `product_id ASC`로 먼저 정렬 후 잠금)에서는 **전역 순서 정렬(예방)**을 제1원칙으로 적용합니다. 순서 통제가 불가능한 동적 쿼리나 분산 경계에서는 **탐지·타임아웃 복구 + 멱등한 재시도(지수 백오프 및 Jitter)**를 결합합니다.
* **면접·실무 함정 (단일 락·자원 풀 고갈 데드락):** 뮤텍스를 안 쓰더라도 스레드풀이나 DB 커넥션 풀에서 **점유 대기** 데드락이 빈번히 터집니다. 예를 들어 크기 `10`인 스레드풀의 작업 10개가 동시에 들어와 각자 내부 하위 작업을 **같은 스레드풀 큐**에 넣고 완료를 동기 대기(`await` 없이 스레드 블로킹 또는 동일 커넥션 풀에서 2번째 커넥션 추가 요구)하면, 큐에 쌓인 하위 작업을 실행해 줄 여유 스레드·커넥션이 `0`개가 되어 풀 전체가 영구 교착(**Thread/Connection Pool Starvation Deadlock**)에 빠집니다.

---

<a id="kernel-ipc-pipe-uds-shm"></a>
### `6.0` 단일 호스트 커널 IPC 트레이드오프: Pipe, UDS(`SCM_RIGHTS` FD 전달), POSIX Shared Memory

Part 1에서 살펴봤듯 운영체제는 안정성과 보안을 위해 프로세스마다 가상 주소 공간을 엄격히 분리합니다. 따라서 같은 물리 서버 안에서 동작하는 웹 서버와 워커 프로세스, 사이드카 프록시가 데이터를 주고받으려 해도 로컬 루프백(`127.0.0.1`) TCP 소켓을 그대로 쓰면 불필요한 TCP/IP 헤더 캡슐화, 체크섬 계산, 패킷 스택 처리와 다중 메모리 복사 비용을 치러야 합니다.

단일 호스트 내 프로세스 간 통신(IPC, Inter-Process Communication) 수단은 **데이터가 커널 버퍼를 경유해 복사되는가**, 아니면 **물리 메모리 프레임을 직접 공유하는가**에 따라 성능과 복잡도가 극명하게 갈립니다.

| IPC 수단 | 통신 방향 및 경계 | 데이터 경로 메모리 복사 횟수 | 핵심 특징 및 커널 개입 수준 |
| :--- | :--- | :---: | :--- |
| **익명·명명 파이프 (`pipe` / `FIFO`)** | 단방향 바이트 스트림 (메시지 경계 없음) | **2회** (`User A → 커널 파이프 버퍼 → User B`) | 가장 단순한 스트림 연결이며, 커널 버퍼(리눅스 기본 `64KB`)가 차면 자동 블로킹 배압이 작동합니다 |
| **POSIX 메시지 큐 (`mq_open`)** | 단방향·다자간 이산 메시지 (경계·우선순위 보존) | **2회** (`User A → 커널 큐 → User B`) | 메시지 패킷 단위가 보존되나 커널 전역 큐 크기·개수 제한이 빡빡합니다 |
| **Unix Domain Socket (`AF_UNIX`)** | 전이중 스트림(`SOCK_STREAM`) 또는 메시지(`SOCK_SEQPACKET`) | **2회** (`User A → 커널 소켓 버퍼 → User B`) | 네트워크 스택(TCP/IP·라우팅)을 우회하고, **`epoll` 이벤트 루프와 완전히 호환**되며, 프로세스 간 **열린 파일 디스크립터(FD) 전달(`SCM_RIGHTS`)**이 가능합니다 |
| **공유 메모리 (`shm_open` + `mmap`)** | 양방향 임의 메모리 영역 직접 접근 | **0회** (초기 매핑 후 시스템 콜·복사 없음) | 동일 물리 DRAM 프레임을 양쪽 페이지 테이블(PTE)에 동시 매핑해 **최고 대역폭·최저 지연**을 내지만, 커널이 동기화를 전혀 해주지 않습니다 |

실무 아키텍처에서 가장 중요한 두 기둥은 **Unix Domain Socket(UDS)**과 **공유 메모리(Shared Memory)**입니다.
* **Unix Domain Socket의 `SCM_RIGHTS` 마법:** UDS는 파일시스템 경로(또는 리눅스 추상 네임스페이스)와 커널 권한 검사를 통해 로컬 프로세스들을 연결하며, TCP 루프백 대비 지연이 낮고 처리량이 높습니다(Nginx ↔ Node.js/NestJS 리버스 프록시, Docker 데몬 소켓의 표준). 특히 커널 보조 데이터(`SCM_RIGHTS`)를 실어 보내면 단순 바이트뿐 아니라 **프로세스 A가 열어둔 소켓이나 공유 메모리 파일 디스크립터(FD)를 전혀 별개인 프로세스 B의 FD 테이블로 복제 전달**할 수 있습니다(`../../web/nodejs-nestjs.md`의 클러스터 마스터가 워커들에게 클라이언트 연결을 분배하거나 무중단 바이너리 교체 시 리스닝 소켓을 넘겨주는 핵심 커널 원리입니다).
* **공유 메모리의 제로카피 원리와 두 가지 필수 제약:**
  `shm_open`(또는 `memfd_create`)으로 생성한 메모리 객체를 두 프로세스가 `mmap(MAP_SHARED)`로 매핑하면, 프로세스 A가 기록한 바이트가 커널 복사나 시스템 콜 없이(Part 1의 CPU 캐시 일관성만으로) 즉시 프로세스 B에게 보입니다. 단, 직접 구현할 때 반드시 지켜야 할 하드웨어·가상메모리 제약이 두 가지 있습니다.
  1. **절대 포인터(가상 주소 포인터) 금지 — 상대 오프셋만 허용:** Part 1(가상 주소 공간·ASLR) 때문에 동일한 물리 공유 메모리라도 프로세스 A에서는 가상 주소 `0x7f1000...`에, 프로세스 B에서는 `0x7f9800...`에 매핑됩니다. 공유 구조체 안에 일반 가상 주소 포인터(`Node*`)를 적어두면 상대 프로세스가 역참조하는 순간 잘못된 주소로 점프해 `SIGSEGV`가 터집니다. 반드시 공유 영역 시작점 기준의 **상대 바이트 오프셋이나 배열 인덱스**만 저장해야 합니다.
  2. **수동 동기화와 비정상 종료 오염:** 커널 개입이 없으므로 Part 1의 캐시 라인 패딩(`alignas(64)`)과 `4.0절`의 원자적 `acquire`/`release` 인덱스(또는 `PTHREAD_PROCESS_SHARED` 및 프로세스 급사 복구용 `PTHREAD_MUTEX_ROBUST` 속성을 켠 뮤텍스)로 직접 정합성을 맞춰야 합니다.

트레이드오프의 핵심은 **복사 비용과 장애 격리(Fault Isolation)의 교환 법칙**입니다. 공유 메모리는 커널 복사 `0회`로 극한의 처리량을 달성하지만, 가상메모리가 제공하던 **프로세스 간 보호 경계를 스스로 허무는 선택**입니다. 공유 영역에 접근하는 한 프로세스의 버그가 공유 헤더를 덮어쓰면 연결된 다른 프로세스까지 연쇄 오염되고, 한쪽이 프로세스 공유 뮤텍스를 쥔 채 `SIGKILL`(`Exit 137`)로 즉사하면 남은 프로세스들이 복구 처리(`EOWNERDEAD`) 없이는 영구 블로킹됩니다. 반면 Unix Domain Socket은 2회의 메모리 복사와 시스템 콜 비용을 지불하는 대신, 상대 프로세스가 죽으면 커널이 즉시 소켓 EOF/에러 이벤트를 통보해 주고 메모리 오염이 프로세스 경계를 넘어 전이되지 않는 깔끔한 격리성을 얻습니다.

```c
#include <stddef.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/types.h>

// Unix Domain Socket(AF_UNIX) 제어 채널을 통해 열린 FD(소켓·memfd 등)를 다른 프로세스로 복제 전달
int send_fd(int uds_sock, int fd_to_send) {
    char dummy = 'F'; // sendmsg는 최소 1바이트 이상의 payload iovec을 동반해야 안전함
    struct iovec iov = { .iov_base = &dummy, .iov_len = sizeof(dummy) };

    union {
        char buf[CMSG_SPACE(sizeof(int))];
        struct cmsghdr align;
    } ctrl;
    memset(&ctrl, 0, sizeof(ctrl));

    struct msghdr msg = {0};
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;
    msg.msg_control = ctrl.buf;
    msg.msg_controllen = sizeof(ctrl.buf);

    struct cmsghdr* cmsg = CMSG_FIRSTHDR(&msg);
    cmsg->cmsg_level = SOL_SOCKET;
    cmsg->cmsg_type = SCM_RIGHTS;
    cmsg->cmsg_len = CMSG_LEN(sizeof(int));
    memcpy(CMSG_DATA(cmsg), &fd_to_send, sizeof(int));

    return (sendmsg(uds_sock, &msg, 0) >= 0) ? 0 : -1;
}
```

```cpp
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstring>

// 두 프로세스가 mmap(MAP_SHARED)로 동일 물리 프레임에 올려 쓰는 단일 생산자·단일 소비자(SPSC) 링 버퍼 레이아웃
// 제약: 가상 주소 포인터 사용 금지, 캐시 라인 거짓 공유 방지(Part 1), 메모리 순서 보장(4.0절) 결합
struct SharedSpscRing {
    static constexpr std::size_t kSlotCount = 1024; // 2의 거듭제곱
    static constexpr std::size_t kMsgBytes  = 256;

    // 생산자(write_idx)와 소비자(read_idx)가 서로의 캐시 라인을 무효화하지 않도록 64B 분리 배치
    alignas(64) std::atomic<std::uint64_t> write_idx{0};
    alignas(64) std::atomic<std::uint64_t> read_idx{0};
    alignas(64) std::uint8_t slots[kSlotCount][kMsgBytes];

    bool try_publish(const void* src, std::size_t len) {
        if (len > kMsgBytes) return false;
        const std::uint64_t w = write_idx.load(std::memory_order_relaxed);
        const std::uint64_t r = read_idx.load(std::memory_order_acquire);
        if (w - r >= kSlotCount) return false; // 버퍼 가득 참 (배압 발생)

        // 포인터 대신 고정 배열 인덱스로 데이터 먼저 기록
        std::memcpy(slots[w & (kSlotCount - 1)], src, len);
        // release 배리어: slots 기록이 완료된 뒤에야 상대 프로세스에 새 write_idx가 관측됨을 보장
        write_idx.store(w + 1, std::memory_order_release);
        return true;
    }

    bool try_consume(void* dst, std::size_t len) {
        const std::uint64_t r = read_idx.load(std::memory_order_relaxed);
        // acquire 배리어: 갱신된 write_idx를 읽었다면 생산자가 기록한 slots 내용도 반드시 가시화됨
        const std::uint64_t w = write_idx.load(std::memory_order_acquire);
        if (r == w) return false; // 버퍼 비어 있음

        std::memcpy(dst, slots[r & (kSlotCount - 1)], len);
        read_idx.store(r + 1, std::memory_order_release);
        return true;
    }
};
```

**실무 선택 기준 및 함정**
* **선택 기준:** 일반적인 동일 호스트 마이크로서비스·리버스 프록시·워커 제어 채널은 **`epoll`과 자연스럽게 통합되고 프로세스 장애가 구조적으로 격리되는 Unix Domain Socket**이 기본 정답입니다. 초당 수 기가바이트 이상의 비전 프레임·ML 텐서 전달이나 초저지연 트레이딩 엔진처럼 커널 `memcpy` 비용 자체가 병목임이 프로파일링으로 입증된 경우에만 **제어 신호는 UDS(`eventfd`)로 보내고 대용량 페이로드만 공유 메모리(`memfd`)로 넘기는 하이브리드 구조**를 채택합니다.
* **면접·실무 함정 (Kubernetes Pod 내 공유 메모리 `64MB` 기본 한도):** 같은 Pod 안의 두 컨테이너가 대용량 공유 메모리를 쓰기 위해 `/dev/shm`에 수백 `MB`를 매핑하면 호스트 RAM이 넉넉해도 즉시 `SIGBUS`나 할당 실패로 죽는 경우가 많습니다. Docker와 Kubernetes의 기본 `/dev/shm`(`tmpfs`) 마운트 크기가 **`64MB`로 고정**되어 있기 때문이며, 대용량 IPC나 헤드리스 브라우저(Chromium) 구동 시에는 명시적으로 메모리 기반 `emptyDir`(`medium: Memory`) 볼륨을 마운트해 한도를 늘려주어야 합니다.

---

<a id="shm-lockfree-spsc-ring-buffer"></a>
### `6.4` 공유 메모리 무잠금 SPSC 링 버퍼 설계: 캐시 라인 경계 인덱스 캐싱과 배치 커밋

`6.0절`의 기본 `SharedSpscRing`은 동작은 정확하지만 초당 수천만 건 이상의 메시지를 처리할 때 두 가지 하드웨어 병목에 부딪힙니다. 첫째, `try_publish()`가 매 호출마다 상대방의 `read_idx`를 `acquire`로 읽고 `try_consume()` 역시 매번 `write_idx`를 읽기 때문에, 상대방이 인덱스를 갱신할 때마다 **교차 코어 캐시 라인 무효화 및 `S ↔ M` 상태 전환(Cache Line Bouncing)**이 발생합니다. 둘째, 메시지 1건마다 `store(release)`로 공유 인덱스를 발행하면 앞선 쓰기들을 묶어 처리하는 비용 상각 기회를 놓칩니다.

극한 저지연·고대역폭 SPSC 링 버퍼는 두 가지 최적화로 이 병목을 제거합니다.

* **1. 캐시 라인 경계 분리 + 로컬 섀도 인덱스 캐싱(Shadow Index Caching):**
  생산자 전용 캐시 라인(`alignas(64)`)에는 `write_idx_`, `local_write_`, 그리고 **생산자가 마지막으로 관측한 소비자 위치 `cached_read_`**를 함께 배치합니다. 소비자는 반대로 자신의 전용 캐시 라인에 `read_idx_`, `local_read_`, **`cached_write_`**를 둡니다.
  * 생산자는 빈 슬롯이 있는지 검사할 때 먼저 **자신의 L1 캐시에 있는 `cached_read_`**만 읽습니다(`Capacity - (local_write_ - cached_read_) >= count`). 여유가 충분한 평시에는 소비자의 캐시 라인을 단 한 번도 건드리지 않으므로 교차 코어 캐시 트래픽이 `0`에 수렴합니다.
  * `cached_read_` 기준으로 공간이 모자라 보일 때만 실제 공유 `read_idx_.load(std::memory_order_acquire)`를 한 번 읽어 `cached_read_`를 최신으로 갱신합니다. 소비자 역시 비어 보일 때만 `write_idx_.load(acquire)`를 다시 읽습니다.
* **2. 배치 커밋(Batch Commit)과 단조 인덱스 비트 마스킹:**
  * `push_batch()` / `pop_batch()`로 `N`개의 연속 슬롯을 한꺼번에 채우거나 읽은 뒤, 루프 바깥에서 **`write_idx_.store(local_write_, std::memory_order_release)`를 단 1회만 호출**합니다. 이로써 메모리 배리어와 캐시 라인 공개 비용을 `1/N`로 상각합니다.
  * 링 용량(`Capacity`)은 C++20 `<bit>`의 `std::has_single_bit(Capacity)`로 컴파일 타임에 2의 거듭제곱임을 검증하고, `% Capacity` 나눗셈 대신 `idx & (Capacity - 1)` 비트 마스크를 사용합니다. 또한 인덱스는 `Capacity`로 되돌리지 않고 `uint64_t` 단조 증가 카운터로 유지하므로 **빈 상태(`w == r`)와 가득 찬 상태(`w - r == Capacity`)를 1칸 낭비 없이 구분**할 수 있으며, 무부호 뺄셈 특성 덕분에 `uint64_t` 랩어라운드에도 안전합니다.
* **공유 메모리(`mmap`) 배치 정적 안전성 계약:**
  서로 다른 프로세스가 컴파일러 버전·옵션이 조금 다르더라도 메모리 레이아웃이 어긋나지 않도록 `std::hardware_destructive_interference_size` 대신 명시적 `64B` 상수를 사용하고, `std::is_trivially_copyable_v<T>`(가상 함수 테이블 `vptr`·힙 포인터 차단)와 `std::atomic<std::uint64_t>::is_always_lock_free`를 `static_assert`로 강제합니다.

```cpp
#include <atomic>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <type_traits>

// 캐시 라인 경계 분리 + 섀도 인덱스 캐싱 + 배치 커밋을 적용한 공유 메모리 SPSC 링 버퍼
template <typename T, std::size_t Capacity>
class CachedBatchSpscRing {
    static_assert(Capacity >= 2 && std::has_single_bit(Capacity), "Capacity는 2 이상의 2의 거듭제곱이어야 합니다");
    static_assert(std::is_trivially_copyable_v<T>, "공유 메모리 슬롯 타입은 trivially copyable이어야 합니다");
    static_assert(std::atomic<std::uint64_t>::is_always_lock_free, "64비트 원자 인덱스는 lock-free여야 합니다");

    static constexpr std::size_t kMask = Capacity - 1;
    static constexpr std::size_t kCacheLine = 64; // mmap 이종 바이너리 간 ABI 일치를 위해 64B 고정

    // [캐시 라인 1] 생산자 전용 영역: 소비자는 write_idx_만 읽기(필요 시)로 접근
    alignas(kCacheLine) std::atomic<std::uint64_t> write_idx_{0};
    std::uint64_t cached_read_{0};
    std::uint64_t local_write_{0};

    // [캐시 라인 2] 소비자 전용 영역: 생산자는 read_idx_만 읽기(필요 시)로 접근
    alignas(kCacheLine) std::atomic<std::uint64_t> read_idx_{0};
    std::uint64_t cached_write_{0};
    std::uint64_t local_read_{0};

    // [캐시 라인 3~] 데이터 슬롯 영역 (인덱스 캐시 라인과 물리적으로 격리)
    alignas(kCacheLine) T slots_[Capacity]{};

public:
    std::size_t push_batch(const T* items, std::size_t count) noexcept {
        if (count == 0) return 0;

        // 1단계: 로컬 캐시 라인의 cached_read_만으로 가용 공간 판정 (교차 코어 트래픽 0회)
        std::size_t avail = static_cast<std::size_t>(Capacity - (local_write_ - cached_read_));
        if (avail < count) {
            // 2단계: 캐시된 공간이 부족해 보일 때만 소비자 read_idx_를 acquire로 재조회
            cached_read_ = read_idx_.load(std::memory_order_acquire);
            avail = static_cast<std::size_t>(Capacity - (local_write_ - cached_read_));
            if (avail == 0) return 0;
        }

        const std::size_t n = (count < avail) ? count : avail;
        for (std::size_t i = 0; i < n; ++i) {
            slots_[(local_write_ + i) & kMask] = items[i];
        }
        local_write_ += n;

        // 3단계: n개 슬롯 기록 완료 후 단 1회의 release store로 소비자 가시성 일괄 커밋
        write_idx_.store(local_write_, std::memory_order_release);
        return n;
    }

    bool try_push(const T& item) noexcept {
        return push_batch(&item, 1) == 1;
    }

    std::size_t pop_batch(T* out, std::size_t max_count) noexcept {
        if (max_count == 0) return 0;

        // 1단계: 로컬 캐시 라인의 cached_write_만으로 가용 데이터 판정
        std::size_t avail = static_cast<std::size_t>(cached_write_ - local_read_);
        if (avail < max_count) {
            // 2단계: 부족해 보일 때만 생산자 write_idx_를 acquire로 재조회
            cached_write_ = write_idx_.load(std::memory_order_acquire);
            avail = static_cast<std::size_t>(cached_write_ - local_read_);
            if (avail == 0) return 0;
        }

        const std::size_t n = (max_count < avail) ? max_count : avail;
        for (std::size_t i = 0; i < n; ++i) {
            out[i] = slots_[(local_read_ + i) & kMask];
        }
        local_read_ += n;

        // 3단계: n개 슬롯 소비 완료 후 단 1회의 release store로 공간 반환 일괄 커밋
        read_idx_.store(local_read_, std::memory_order_release);
        return n;
    }

    bool try_pop(T& out) noexcept {
        return pop_batch(&out, 1) == 1;
    }
};
```

**실무 선택 기준 및 함정**
* **선택 기준:** 초당 수백만~수천만 건의 소형 이벤트를 넘기는 고빈도 로그 수집기, 오디오·비디오 프레임 파이프라인, 트레이딩 피드 핸들러처럼 단일 생산자·단일 소비자 구조가 명확할 때 `CachedBatchSpscRing`이 최고 성능을 냅니다. 생산자나 소비자가 다수(MPSC/MPMC)라면 `CAS` 경합을 피하기 위해 공유 링 하나에 여럿을 붙이기보다, **생산자마다 전용 SPSC 링을 1개씩 배정하고 단일 소비자가 라운드로빈/이벤트 루프로 폴링(Sharded SPSC)**하는 편이 확장성과 지연 안정성 모두에서 유리합니다.
* **면접·실무 함정 (배치 크기와 꼬리 지연 역전 · 슬롯 간 거짓 공유):**
  1. 생산자가 커밋을 늦추기 위해 애플리케이션 버퍼에 배치를 너무 오래 모으면 처리량은 오르지만 개별 메시지의 P99 지연이 배치 수집 시간만큼 늘어납니다(따라서 링 내부 `push_batch`는 가용한 만큼 즉시 커밋하거나, 이벤트 루프 1틱/고정 마이크로초 경계마다 반드시 flush해야 합니다).
  2. `sizeof(T)`가 `64B`보다 작은 경우(예: `8B` 정수), 인덱스 캐시 라인 분리를 마쳤더라도 링이 거의 비거나 찰 때 생산자가 쓰는 `slots_[k]`와 소비자가 읽는 `slots_[k-1]`가 **동일한 `64B` 데이터 캐시 라인**에 겹쳐 데이터 영역에서 거짓 공유가 일어날 수 있습니다. 초저지연이 최우선이고 용량이 작다면 슬롯 자체도 `alignas(64)`로 패딩할지, L2 캐시 적중률을 위해 조밀하게 둘지 프로파일링으로 결정해야 합니다.

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **블로킹 동기화와 조건변수 (`5.2`)** | `futex`는 무경합 시 Ring 3 `CAS`로 끝내고 경합 시만 `FUTEX_WAIT`로 수면하며, 조건변수는 뮤텍스 해제·수면을 원자적으로 묶습니다 | `cv.wait`에 `if`를 써 가짜 기상·새치기 소비로 크래시가 나거나, 락 내부 I/O·`notify_one` 오용·우선순위 역전으로 서비스가 정지합니다 | 조건 검사는 반드시 `while (!조건)`으로 감싸고, 락 안에서는 메모리 상태 변경만 짧게 처리하며 종료 신호는 `notify_all()`을 사용합니다 |
| **데드락 4조건과 타파 전략 (`5.6`)** | 상호 배제·점유 대기·비선점·순환 대기 4조건이 동시에 성립할 때 교착되며, 대칭 재시도 반복(라이브락)과 구분됩니다 | 교차 계좌 이체 순환 대기나 스레드·DB 커넥션 풀 내부에서 하위 작업을 동기 대기하는 풀 고갈 데드락(Starvation Deadlock)이 터집니다 | 다중 락·행 잠금은 전역 식별자 오름차순 정렬(`std::scoped_lock`)로 순환 대기를 끊고, 동적 경계는 타임아웃 + 지수 백오프·Jitter 재시도를 적용합니다 |
| **단일 호스트 커널 IPC (`6.0`)** | UDS(`AF_UNIX`)는 커널 버퍼 2회 복사 대신 `epoll` 호환·`SCM_RIGHTS` FD 전달·격리를, 공유 메모리(`mmap`)는 0회 복사 제로카피를 제공합니다 | 공유 메모리에 가상 주소 포인터를 넣어 `SIGSEGV`가 나거나, Kubernetes 기본 `/dev/shm` `64MB` 한도 초과로 `SIGBUS`가 발생합니다 | 기본 통신·제어 채널은 UDS를 쓰고, 대용량 페이로드만 공유 메모리(상대 오프셋 + `64B` 정렬 원자 인덱스)로 분리하며 `emptyDir(Memory)`를 설정합니다 |
| **공유 메모리 SPSC 링 최적화 (`6.4`)** | 생산자·소비자 전용 `64B` 캐시 라인에 로컬 섀도 인덱스(`cached_read_` / `cached_write_`)를 두고 `push_batch`/`pop_batch`로 `release`를 일괄 커밋합니다 | 매 건마다 상대 인덱스를 `acquire`로 읽어 캐시 라인 바운싱이 일어나거나, 힙 포인터·vtable 포함 타입을 `mmap`에 올려 크래시가 납니다 | 평시엔 로컬 캐시 인덱스로 교차 트래픽을 피하고, `trivially_copyable`·`2^k` 비트 마스크 검증 및 MPSC 대신 샤딩 SPSC 구조를 우선합니다 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 조건변수(`condition_variable`)에서 `if` 대신 반드시 `while` 루프로 조건을 검사해야 하는 이유는 무엇인가요?**
>   **A.** 커널 시그널 등으로 알림 없이 깨어나는 가짜 기상(Spurious Wakeup)과, 깨어나 뮤텍스를 다시 잡기 직전 다른 스레드가 먼저 진입해 작업을 꺼내 가는 새치기 소비(Stolen Wakeup) 때문이며, 두 경우 모두 조건 재검증 없이 진행하면 빈 큐 접근 등으로 오작동합니다.
> * **Q. 스레드풀이나 DB 커넥션 풀에서도 뮤텍스 교차 없이 데드락이 발생할 수 있나요?**
>   **A.** 네, 풀의 모든 워커/커넥션이 점유된 상태에서 각 작업이 같은 풀의 추가 워커/커넥션을 동기 대기하면, 대기 중인 하위 작업을 실행할 유휴 자원이 0개가 되는 자원 풀 고갈 데드락(점유 대기)이 발생합니다.
> * **Q. 단일 호스트 내 프로세스 통신에서 무조건 공유 메모리(`mmap`)가 Unix Domain Socket보다 좋은가요?**
>   **A.** 공유 메모리는 복사 0회로 최고 대역폭을 내지만 가상 주소 포인터 금지·수동 동기화 부담에 더해 한 프로세스의 메모리 오염이나 `SIGKILL` 즉사가 상대에게 전이되므로, 대용량 텐서·프레임 전송이 병목으로 입증된 경우가 아니라면 장애 격리와 `epoll` 통합이 뛰어난 UDS가 안전합니다.
> * **Q. 공유 메모리 SPSC 링 버퍼에서 `alignas(64)` 분리 외에 로컬 섀도 인덱스와 배치 커밋을 추가하는 이유는 무엇인가요?**
>   **A.** 인덱스를 캐시 라인 단위로 분리해도 매 건마다 상대방의 `read_idx`/`write_idx`를 읽고 갱신하면 교차 코어 캐시 무효화가 반복되므로, 로컬 L1 섀도 인덱스로 여유 공간을 먼저 판정하고 배치 커밋으로 `release` 발행을 `1/N`로 상각해 버스 트래픽을 최소화하기 위해서입니다.

---

# Part 3. 차세대 비동기 I/O(`io_uring`)·Zero-Copy 경로와 `eBPF` 저오버헤드 관측

## 구획 5. `epoll` 한계와 `io_uring` 공유 링 버퍼(SQ/CQ) · Zero-Copy 전송 (`6.8 → 8.2`)

---

<a id="epoll-readiness-limits"></a>
### `6.8` [Bridge 3] `epoll`(LT vs ET · `EPOLLEXCLUSIVE`) 레디니스 모델과 시스콜·유저 복사 병목의 한계

> **Bridge 3 맥락:** 앞선 구획에서 다룬 유저↔커널 모드 전환 비용, 캐시 라인 경합, 동기화 프리미티브 기저는 고동시성 I/O 엔진의 성능을 직접 좌우합니다. 이 절은 현대 이벤트 루프(`Nginx`, `Envoy`, `Netty`, `libuv`)의 토대인 `epoll`이 커널 내부에서 어떻게 레디니스를 판별하는지, 그리고 왜 초고IOPS·저지연 환경에서는 `epoll` 자체의 구조적 경계에 부딪히는지 해부하여 `io_uring`과 Zero-Copy 경로로 이어지는 다리를 놓습니다(`C17 (Linux)` 기준).

과거 `select`와 `poll`은 대기 중인 모든 파일 디스크립터(FD) 배열을 매 호출마다 유저 공간에서 커널 공간으로 통째로 복사하고, 커널이 `O(N)` 선형 스캔으로 준비 상태를 검사해야 했습니다. `epoll`은 관심 FD 집합을 커널 메모리에 상주시켜 이 `O(N)` 스캔 병목을 제거했습니다.

커널 내부에서 `epoll_create1()`이 생성하는 `struct eventpoll`은 두 가지 핵심 자료구조로 작동합니다.

* **관심 목록(`rbr`, Red-Black Tree):** `epoll_ctl(EPOLL_CTL_ADD/MOD/DEL)`으로 등록한 FD들이 레드블랙 트리에 `O(log N)` 비용으로 관리되며, 동시에 대상 소켓의 대기 큐(`wait_queue`)에 커널 콜백 함수(`ep_poll_callback`)가 연결됩니다.
* **준비 목록(`rdllist`, Doubly Linked List):** NIC 인터럽트와 SoftIRQ가 수신 패킷을 소켓 수신 버퍼(`sk_receive_queue`)에 적재하면 등록된 콜백이 발동해 해당 항목만 `rdllist`로 이동시킵니다. 이후 유저 스레드가 `epoll_wait()`를 호출하면 커널은 `rdllist`에 담긴 준비된 `K`개 이벤트만 유저 배열로 복사해 반환(`O(K)`)합니다.

이벤트 통지 방식과 멀티 워커 경합 제어는 다음 플래그 조합으로 결정됩니다.

| 플래그 · 모델 | 커널 통지 조건 | 주요 장점 | 운영 함정 및 필수 방어 규율 |
| :--- | :--- | :--- | :--- |
| **Level-Triggered (LT, 기본값)** | 소켓 버퍼에 읽을 데이터나 쓸 여유가 **남아 있는 한** `epoll_wait`마다 반복 통지 | 한 번에 일부만 읽어도 다음 루프에서 누락 없이 통지되어 구현이 안전 | 처리하지 않은 쓰기 가능 상태(`EPOLLOUT`)를 켜 두면 매 루프마다 즉시 깨어나 CPU 100% 스핀 발생 |
| **Edge-Triggered (ET, `EPOLLET`)** | 버퍼가 **비어 있음 → 데이터 도착** 등 상태가 전이될 때 단 1회만 통지 | 동일 소켓에 대한 중복 통지와 `epoll_wait` 호출 횟수 감소 | `O_NONBLOCK` 소켓에서 `EAGAIN`이 나올 때까지 끝까지 읽지 않으면 잔여 데이터가 영구 대기(Hang) 상태에 빠짐 |
| **`EPOLLEXCLUSIVE`** | 동일 리스닝 소켓을 여러 `epfd`가 감시할 때 대기 중인 워커 중 **하나만** 깨움 | 다중 워커 `accept()` 경합(Thundering Herd) 대폭 완화 | `EPOLLONESHOT`과 동시 지정 불가(`EINVAL`), 연결 수락 후 워커 간 부하 편차 모니터링 필요 |
| **`EPOLLONESHOT`** | 이벤트를 1회 전달한 뒤 해당 FD의 이벤트를 커널에서 자동 비활성화 | 워커 스레드풀에서 동일 커넥션 FD를 두 스레드가 동시에 읽는 레이스 방지 | 작업 완료 후 `epoll_ctl(EPOLL_CTL_MOD)`로 재장착하지 않으면 이후 패킷을 영원히 받지 못함 |

```c
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <sys/epoll.h>
#include <sys/socket.h>
#include <unistd.h>

#define READ_BUDGET_BYTES (64U * 1024U)

int register_et_listener(int epfd, int listen_fd) {
    int flags = fcntl(listen_fd, F_GETFL, 0);
    if (flags < 0 || fcntl(listen_fd, F_SETFL, flags | O_NONBLOCK) < 0) {
        return -1;
    }
    struct epoll_event ev = {
        /* 다중 워커가 동일 listen_fd를 감시할 때 1개 워커만 깨워 accept 경합 억제 */
        .events = EPOLLIN | EPOLLET | EPOLLEXCLUSIVE,
        .data = { .fd = listen_fd }
    };
    return epoll_ctl(epfd, EPOLL_CTL_ADD, listen_fd, &ev);
}

/* ET 드레인 루프: EAGAIN까지 읽되, 단일 소켓 독점(Starvation)을 막기 위해 바이트 예산 적용 */
ssize_t drain_et_socket(int epfd, int client_fd, uint8_t *buf, size_t cap, int *need_rearm) {
    size_t total = 0;
    *need_rearm = 0;

    while (total < READ_BUDGET_BYTES) {
        size_t chunk = cap;
        if (chunk > READ_BUDGET_BYTES - total) {
            chunk = READ_BUDGET_BYTES - total;
        }
        ssize_t n = recv(client_fd, buf, chunk, 0);
        if (n > 0) {
            total += (size_t)n;
            /* 읽은 데이터 [0..n) 파싱·소비 */
            continue;
        }
        if (n == 0) {
            return 0; /* 피어 정상 종료(EOF) */
        }
        if (errno == EINTR) {
            continue;
        }
        if (errno == EAGAIN || errno == EWOULDBLOCK) {
            /* 커널 수신 버퍼를 완전히 비웠으므로 다음 상태 전이를 대기 가능 */
            *need_rearm = 1;
            return (ssize_t)total;
        }
        return -1;
    }

    /* 읽기 예산 초과: 잔여 데이터가 있어도 루프를 양보하고 EPOLL_CTL_MOD로 재통지 유도 */
    struct epoll_event mod_ev = {
        .events = EPOLLIN | EPOLLET | EPOLLONESHOT,
        .data = { .fd = client_fd }
    };
    if (epoll_ctl(epfd, EPOLL_CTL_MOD, client_fd, &mod_ev) < 0) {
        return -1;
    }
    return (ssize_t)total;
}
```

그러나 `epoll`을 극한까지 튜닝하더라도 다음 네 가지 **구조적 병목**은 레디니스 모델 자체의 한계에서 비롯됩니다.

1. **레디니스 통지(Readiness)와 실제 I/O의 분리:** `epoll_wait()`는 "지금 읽을 수 있다"는 신호만 반환할 뿐 데이터를 가져오지 않습니다. 실제 전송을 위해서는 요청마다 `read()`/`write()`/`accept()` 시스템 콜을 별도로 호출해야 하며, KPTI(Meltdown 완화)가 켜진 환경에서는 빈번한 `Ring 3 ↔ Ring 0` 왕복과 L1 캐시·분기 예측기 오염이 누적됩니다.
2. **커널↔유저 공간 메모리 복사:** `epoll_wait`는 준비 이벤트 배열을 유저 공간으로 복사하고, `read()`는 커널 `sk_buff`의 페이로드를 다시 유저 버퍼로 복사합니다.
3. **일반 디스크 파일(Regular File)의 비동기 불가:** 로컬 파일시스템의 정규 파일은 커널 관점에서 항상 "준비됨" 상태이므로 `epoll_ctl`에 등록하면 `EPERM`을 반환합니다. 이 때문에 `libuv`나 일반 이벤트 루프 서버가 파일 I/O를 비동기로 처리하려면 별도의 블로킹 스레드풀에 작업을 넘겨야 하며, 디스크 지연 시 워커 풀 고갈이 발생합니다.
4. **`epoll_ctl` 락 경합:** `EPOLLONESHOT` 재장착이나 소켓 상태 전환(`EPOLLOUT` 토글)을 빈번히 수행하면 `struct eventpoll` 내부 뮤텍스(`mtx`) 경합과 시스템 콜 비용이 커집니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 수십~수만 개의 네트워크 소켓을 다루는 일반 웹 서버·API 게이트웨이는 `ET + 논블로킹 + EPOLLEXCLUSIVE`(또는 커널 레벨 해시 분배가 가능한 `SO_REUSEPORT` 워커별 독립 리스너) 조합이 구현 안정성과 성능 균형 면에서 유리합니다.
* **면접·실무 함정:** ET 모드에서 단일 연결이 대용량 스트림을 쉴 새 없이 보내면 `EAGAIN`이 나올 때까지 도는 드레인 루프가 이벤트 루프 스레드를 장시간 독점하여, 다른 모든 연결의 `P99` 지연이 동반 급등합니다. 위 코드처럼 **호출당 최대 처리 바이트/패킷 상한(Budget)**을 두고 `EPOLL_CTL_MOD`로 공정하게 순서를 양보해야 합니다.

---

<a id="io-uring-sq-cq-architecture"></a>
### `7.3` `io_uring` 공유 링 버퍼(SQ/CQ) 메모리 배리어 프로토콜, Registered Buffers/Files, `SQPOLL`

`epoll`의 "준비 알림 후 별도 시스템 콜 호출" 패턴을 깨기 위해 Linux 5.1에 도입된 `io_uring`은 유저 공간과 커널 공간이 **단일 생산자·단일 소비자(SPSC) 공유 링 버퍼 두 쌍**을 `mmap()`으로 직접 공유하는 **완료 기반 비동기 I/O(Proactor)** 인터페이스입니다.

```text
  [유저 공간 (Ring 3)]                              [커널 공간 (Ring 0)]
  +-------------------------------------+           +-------------------------------------+
  | SQE 풀 (64B × N)                    |           | io_uring 커널 워커 / NVMe 큐        |
  | SQ 링: 유저(생산) → tail(release) ──┼──────────▶| head(acquire)로 SQE 소비·실행       |
  |                                     |  mmap     |                                     |
  | CQ 링: 유저(소비) ← head(release) ◀─┼───────────┼── tail(acquire)로 CQE(16B) 발행     |
  +-------------------------------------+  공유메모리+-------------------------------------+
```

유저와 커널이 락 없이 공유 메모리를 오가며 데이터 경쟁(Data Race)을 일으키지 않으려면 엄격한 **Acquire / Release 메모리 배리어 프로토콜**이 지켜져야 합니다.

* **SQ(Submission Queue) 제출 경로:** 유저 스레드는 먼저 `64B` 크기의 `struct io_uring_sqe` 슬롯에 `opcode`, `fd`, `addr`, `len`, `user_data`를 채우고 `sq->array[tail & mask]`에 인덱스를 기록합니다. 그 직후 **Release Store**(`atomic_store_explicit(sq->ktail, tail + 1, memory_order_release)`)를 수행해야, 커널이 `sq->khead` 비교에 앞서 **Acquire Load**를 수행했을 때 모든 `SQE` 페이로드가 CPU 캐시 일관성(MESI) 상 완전히 가시화된 상태임이 보장됩니다.
* **CQ(Completion Queue) 수확 경로:** 커널이 작업을 마치고 `16B` 크기의 `struct io_uring_cqe`(`user_data`, `res`, `flags`)를 채운 뒤 `cq->ktail`을 Release로 올리면, 유저는 **Acquire Load**로 `cq->ktail`을 확인해 `CQE` 본문을 안전하게 읽은 후 `cq->khead`를 Release로 전진시켜 슬롯을 반환합니다. 통상 `CQ` 엔트리 수는 `SQ`의 2배 이상으로 두어 동시 완료 폭주 시 `CQ` 오버플로우를 예방합니다.

`io_uring`은 단 세 개의 시스템 콜(`io_uring_setup`, `io_uring_enter`, `io_uring_register`)을 축으로 하며, 고성능 워크로드를 위해 세 가지 핵심 가속 메커니즘을 제공합니다.

1. **Registered Buffers (`IORING_REGISTER_BUFFERS`):** 일반 비동기 I/O는 매 요청마다 유저 가상 메모리 페이지를 커널 DMA용으로 고정(Pinning, `get_user_pages`)하고 완료 후 해제하는 비용이 큽니다. 초기화 시 고정 버퍼 풀을 등록하고 `io_uring_prep_read_fixed()`/`write_fixed()`로 `buf_index`를 지정하면 매 I/O의 페이지 핀 비용이 사라집니다(단 `RLIMIT_MEMLOCK` 한도 내 할당 필요).
2. **Registered Files (`IORING_REGISTER_FILES`):** 일반 FD는 매 I/O마다 커널 파일 테이블 조회(`fdget`/`fdput`) 시 `struct file`의 원자적 참조 카운터(`f_count`)를 올리고 내려야 해 멀티코어 캐시 라인 경합을 유발합니다. 파일 디스크립터 배열을 사전에 링에 고정 등록하고 `IOSQE_FIXED_FILE` 플래그를 켜면 이 참조 카운트 경합이 제거됩니다.
3. **`SQPOLL` (`IORING_SETUP_SQPOLL`):** 커널이 전용 폴링 스레드(`io_sq_thread`)를 띄워 `SQ` 링의 `tail` 변화를 감시하고 즉시 작업을 수거해 갑니다. 작업이 계속 들어오는 동안 유저 스레드는 `io_uring_enter()` 시스템 콜을 **단 1회도 호출하지 않고** I/O를 제출할 수 있습니다. 유휴 시간(`sq_thread_idle`) 동안 요청이 없으면 커널 스레드가 슬립 상태에 들어가며 `sq->kflags`에 `IORING_SQ_NEED_WAKEUP` 비트를 켭니다. 이때만 유저가 `IORING_ENTER_SQ_WAKEUP` 플래그로 `io_uring_enter`를 호출해 깨웁니다. *(참고: `IORING_SETUP_IOPOLL`을 결합하면 NVMe 완료까지 인터럽트 대신 폴링으로 수확해 극저지연 스토리지 IOPS를 얻을 수 있으나, 전용 CPU 코어를 점유합니다.)*

```c
#include <errno.h>
#include <liburing.h>
#include <linux/io_uring.h>
#include <stdatomic.h>
#include <stdint.h>
#include <sys/uio.h>

#ifndef IORING_SQ_NEED_WAKEUP
#define IORING_SQ_NEED_WAKEUP (1U << 0)
#endif
#ifndef IOSQE_FIXED_FILE
#define IOSQE_FIXED_FILE (1U << 0)
#endif

/* 1. 공유 링 버퍼(SQ/CQ)의 락프리 SPSC 메모리 배리어 프로토콜 */
int push_sqe_barrier(struct io_uring *ring, uint32_t sqe_idx) {
    struct io_uring_sq *sq = &ring->sq;
    uint32_t mask = *sq->kring_mask;

    /* 커널이 전진시킨 sq->khead를 acquire로 읽어 미완료 슬롯 덮어쓰기 방지 */
    uint32_t head = atomic_load_explicit((_Atomic unsigned *)sq->khead, memory_order_acquire);
    uint32_t tail = *sq->ktail;
    if (tail - head >= *sq->kring_entries) {
        return -ENOSPC;
    }

    sq->array[tail & mask] = sqe_idx;
    /* SQE 본문과 인덱스 기록이 먼저 가시화된 뒤 tail을 release로 발행 */
    atomic_store_explicit((_Atomic unsigned *)sq->ktail, tail + 1U, memory_order_release);
    return 0;
}

int pop_cqe_barrier(struct io_uring *ring, struct io_uring_cqe *out_cqe) {
    struct io_uring_cq *cq = &ring->cq;
    uint32_t head = *cq->khead;

    /* 커널이 발행한 cq->ktail을 acquire로 읽어 CQE 페이로드 가시성 확보 */
    uint32_t tail = atomic_load_explicit((_Atomic unsigned *)cq->ktail, memory_order_acquire);
    if (head == tail) {
        return -EAGAIN;
    }

    *out_cqe = cq->cqes[head & *cq->kring_mask];
    /* CQE 복사가 끝난 뒤 head를 release로 전진시켜 커널에 슬롯 반환 */
    atomic_store_explicit((_Atomic unsigned *)cq->khead, head + 1U, memory_order_release);
    return 0;
}

/* 2. liburing: SQPOLL + Registered Buffers/Files 기반 저오버헤드 읽기 제출 */
int init_and_submit_fixed_read(struct io_uring *ring, int fd, void *pinned_buf,
                               size_t buf_len, uint64_t offset) {
    struct io_uring_params params = {
        .flags = IORING_SETUP_SQPOLL,
        .sq_thread_idle = 2000 /* 2초 유휴 시 커널 폴링 스레드가 슬립 후 NEED_WAKEUP 설정 */
    };
    if (io_uring_queue_init_params(256, ring, &params) < 0) {
        return -1;
    }

    struct iovec iov = { .iov_base = pinned_buf, .iov_len = buf_len };
    if (io_uring_register_buffers(ring, &iov, 1) < 0 ||
        io_uring_register_files(ring, &fd, 1) < 0) {
        io_uring_queue_exit(ring);
        return -1;
    }

    struct io_uring_sqe *sqe = io_uring_get_sqe(ring);
    if (!sqe) {
        io_uring_queue_exit(ring);
        return -1;
    }
    /* 등록된 버퍼 인덱스(0)와 등록 파일 인덱스(0)로 매 I/O 페이지 핀·fdget 비용 제거 */
    io_uring_prep_read_fixed(sqe, 0, pinned_buf, (unsigned)buf_len, offset, 0);
    sqe->flags |= (uint8_t)IOSQE_FIXED_FILE;
    io_uring_sqe_set_data(sqe, pinned_buf);

    /* liburing의 io_uring_submit()은 SQPOLL 활성 및 NEED_WAKEUP 미설정 시 시스콜 0회로 반환 */
    return io_uring_submit(ring);
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** `SQPOLL`은 커널 스레드가 코어 1개를 계속 점유하므로, 코어 여유가 충분하고 초당 수십만~수백만 IOPS를 한 스레드에서 쏟아내는 NVMe 스토리지 엔진·전용 프록시에만 사용합니다. 일반 다중 파드 환경에서는 기본 인터럽트 기반 `io_uring` + 시스콜 배칭(`io_uring_submit` 1회당 수십 개 SQE 제출)만으로도 충분히 높은 효율을 얻습니다.
* **면접·실무 함정:** 초기 Linux 커널의 `io_uring` 구현에서 다수의 권한 상승 CVE가 보고되면서, Docker·Kubernetes 기본 `seccomp` 프로파일이나 일부 클라우드 런타임은 `io_uring_setup` 시스템 콜을 기본 차단(`EPERM`)합니다. 컨테이너 배포 전 런타임 `seccomp` 허용 여부와 커널 버전(최소 Linux 5.10+, 권장 6.1 LTS 이상)을 반드시 검증하고 `epoll` 폴백 경로를 두어야 합니다.

---

<a id="zero-copy-splice-and-msg-zerocopy"></a>
### `7.8` Zero-Copy 데이터 경로: `sendfile`, `splice` 파이프 페이지 이동, `MSG_ZEROCOPY` 완료 알림 핀 수명

시스템 콜 횟수를 줄이는 것만큼 중요한 축이 **커널↔유저 공간 간 바이트 복사 제거(Zero-Copy)**입니다. 디스크 파일을 읽어 네트워크 소켓으로 그대로 내보낼 때 전통적인 `read()` + `write()` 루프는 다음과 같이 **4회 데이터 복사와 4회 모드 전환**을 일으킵니다.

```text
  [전통 read + write] : 디스크 ─(DMA)→ 페이지 캐시 ─(CPU 복사)→ 유저 버퍼 ─(CPU 복사)→ 소켓 버퍼 ─(DMA)→ NIC
  [sendfile]          : 디스크 ─(DMA)→ 페이지 캐시 ──────────(페이지 참조 전달)──────────→ 소켓 버퍼 ─(DMA)→ NIC
  [splice (프록시)]   : 소켓 A ─(DMA)→ 소켓 버퍼 A ─(pipe_buffer 페이지 참조 이동)→ 소켓 버퍼 B ─(DMA)→ NIC
```

전통 경로에서는 CPU가 동일한 데이터를 두 번이나 복사하느라 L1/L2 캐시를 대량으로 밀어내는 **캐시 오염(Cache Pollution)**이 함께 발생합니다. 리눅스 커널은 출발지와 목적지의 조합에 따라 세 가지 Zero-Copy 경로를 제공합니다.

| 메커니즘 | 지원 데이터 경로 | 커널 내부 구현 원리 | 핵심 제약 및 핀(Pin) 수명 함정 |
| :--- | :--- | :--- | :--- |
| **`sendfile()`** | **파일(페이지 캐시) → 소켓** | 커널 내부에서 `inode` 페이지 캐시 물리 페이지 참조를 소켓 `sk_buff` 프래그먼트에 직접 연결(SG-DMA 지원 NIC 기준 CPU 복사 0회) | 소켓 → 소켓(L7 프록시) 불가, 전송 전 유저 공간 데이터 가공(압축·애플리케이션 암호화) 불가*(단 kTLS 오프로드 제외)* |
| **`splice()`** | **임의 FD ↔ 파이프 ↔ 임의 FD** | 실제 바이트를 복사하지 않고 커널 파이프 링(`struct pipe_buffer`)에 물리 페이지 포인터와 오프셋의 **참조 카운트만 이전** | 두 FD 중 하나는 반드시 `pipe`여야 하며, 파일→소켓 시 페이지 캐시 수정 경합이나 파이프 크기(`F_SETPIPE_SZ`) 부족 시 블로킹 주의 |
| **`MSG_ZEROCOPY`** | **유저 버퍼 → 소켓(NIC DMA)** | 유저가 동적으로 만든 버퍼 페이지에 `pin_user_pages`로 핀을 걸어 NIC DMA가 유저 메모리에서 직접 송신 | `send()` 반환 직후에도 NIC 전송·TCP ACK 전까지 커널이 페이지를 읽으므로 **`MSG_ERRQUEUE` 수확 전 버퍼 덮어쓰기 시 데이터 손상 발생** |

특히 `MSG_ZEROCOPY`는 애플리케이션이 직접 조립·암호화한 대용량 청크를 Zero-Copy로 보낼 수 있는 대신 **버퍼 수명 관리 책임이 전적으로 유저에게 넘어옵니다**. `send(..., MSG_ZEROCOPY)`가 성공 반환되었다는 것은 "커널 송신 큐에 등록했다"는 뜻이지 "NIC가 전송을 끝냈다"는 뜻이 아닙니다. TCP 재전송이 발생할 수 있으므로 상대방으로부터 `ACK`가 도착해 `sk_buff`가 완전히 해제될 때까지 커널은 유저 페이지를 붙들고 있습니다. 따라서 애플리케이션은 `MSG_ERRQUEUE` 소켓 에러 큐에서 `SO_EE_ORIGIN_ZEROCOPY` 완료 통지를 받아 해당 시퀀스 구간 `[ee_info .. ee_data]`를 확인한 뒤에야 버퍼를 재사용하거나 `free()`할 수 있습니다.

```c
#include <errno.h>
#include <linux/errqueue.h>
#include <stdint.h>
#include <string.h>
#include <sys/sendfile.h>
#include <sys/socket.h>
#include <unistd.h>

#ifndef MSG_ERRQUEUE
#define MSG_ERRQUEUE 0x2000
#endif

/* 1. 파일 -> 소켓(sendfile) 또는 소켓 -> 파이프 -> 소켓(splice) Zero-Copy 중계 */
ssize_t forward_file_zero_copy(int out_sock, int in_file, off_t *offset, size_t count) {
    return sendfile(out_sock, in_file, offset, count);
}

ssize_t proxy_splice_once(int in_fd, int out_fd, int pipe_fds[2], size_t chunk_len) {
    unsigned int flags = SPLICE_F_MOVE | SPLICE_F_NONBLOCK;
    ssize_t in_bytes = splice(in_fd, NULL, pipe_fds[1], NULL, chunk_len, flags);
    if (in_bytes <= 0) {
        return in_bytes;
    }

    size_t sent = 0;
    while (sent < (size_t)in_bytes) {
        ssize_t out_bytes = splice(pipe_fds[0], NULL, out_fd, NULL,
                                   (size_t)in_bytes - sent, flags | SPLICE_F_MORE);
        if (out_bytes > 0) {
            sent += (size_t)out_bytes;
            continue;
        }
        if (out_bytes < 0 && errno == EINTR) {
            continue;
        }
        return -1;
    }
    return (ssize_t)sent;
}

/* 2. MSG_ZEROCOPY: 소켓 생성 시 1회 SO_ZEROCOPY 활성화 후, errqueue 수확 시점에 버퍼 해제 */
int enable_socket_zerocopy(int sock_fd) {
    int opt = 1;
    return setsockopt(sock_fd, SOL_SOCKET, SO_ZEROCOPY, &opt, sizeof(opt));
}

int zerocopy_send_and_reap(int sock_fd, const void *buf, size_t len,
                           uint32_t *completed_lo, uint32_t *completed_hi, int *fallback_copied) {
    if (send(sock_fd, buf, len, MSG_ZEROCOPY) < 0) {
        return -1;
    }

    /* NIC DMA 및 TCP ACK 완료 전까지 buf를 덮어쓰면 네트워크 전송 데이터가 오염됨 */
    char ctrl_buf[256];
    struct msghdr msg;
    memset(&msg, 0, sizeof(msg));
    msg.msg_control = ctrl_buf;
    msg.msg_controllen = sizeof(ctrl_buf);

    ssize_t ret = recvmsg(sock_fd, &msg, MSG_ERRQUEUE);
    if (ret < 0) {
        return (errno == EAGAIN || errno == EWOULDBLOCK) ? 0 : -1;
    }

    for (struct cmsghdr *cm = CMSG_FIRSTHDR(&msg); cm != NULL; cm = CMSG_NXTHDR(&msg, cm)) {
        if (cm->cmsg_level == SOL_IP && cm->cmsg_type == IP_RECVERR) {
            struct sock_extended_err serr;
            memcpy(&serr, CMSG_DATA(cm), sizeof(serr));
            if (serr.ee_origin == SO_EE_ORIGIN_ZEROCOPY) {
                /* [ee_info .. ee_data] 범위의 송신 버퍼 핀 해제 확인 완료 */
                *completed_lo = serr.ee_info;
                *completed_hi = serr.ee_data;
                *fallback_copied = (serr.ee_code & SO_EE_CODE_ZEROCOPY_COPIED) ? 1 : 0;
                return 1;
            }
        }
    }
    return 0;
}
```

**실무 선택 기준 및 함정**
* **손익분기 크기(`~10KB` 경계):** `MSG_ZEROCOPY`는 유저 페이지 핀/언핀(`pin_user_pages`)과 `recvmsg(..., MSG_ERRQUEUE)` 시스콜 수확 비용이 매번 듭니다. 커널 공식 벤치마크 기준 **약 `10KB` 이하의 소형 메시지**에서는 일반 `send()` CPU 복사가 오히려 더 빠르고 CPU를 덜 씁니다. 대용량 스트리밍(`64KB ~ 수 MB` 버퍼, 또는 `io_uring` `IORING_OP_SEND_ZC` 배칭)일 때만 이득이 납니다.
* **면접·실무 함정:** `MSG_ZEROCOPY`는 소켓당 커널이 고정할 수 있는 미완료 메모리 한도(`RLIMIT_MEMLOCK` 및 `sysctl net.core.optmem_max`)를 소모합니다. 루프백(`lo`) 인터페이스나 가상 NIC처럼 Scatter-Gather DMA를 지원하지 않는 경로에서는 커널이 내부 폴백 복사를 수행하고 `ee_code`에 `SO_EE_CODE_ZEROCOPY_COPIED`를 세팅합니다. 또한 수신 측이 패킷을 읽지 않아 TCP ACK가 지연되면 송신 측의 유저 버퍼가 장기간 잠겨 **메모리 고갈(OOM)**로 이어질 수 있습니다.

---

<a id="reactor-vs-proactor-backpressure"></a>
### `8.2` 고성능 I/O 엔진 선택 기준: Reactor(`epoll`) vs Proactor(`io_uring`) 손익분기와 배압 설계

`epoll`과 `io_uring`의 차이는 단순한 API 문법이 아니라 **제어 역전 방향과 메모리·배압(Backpressure) 소유권**의 차이입니다.

| 비교 축 | Reactor (`epoll`) | Proactor (`io_uring`) |
| :--- | :--- | :--- |
| **통지 의미** | "지금 읽거나 쓸 준비가 되었음" (Readiness) | "요청한 I/O가 커널에서 이미 완료되었음" (Completion) |
| **실제 I/O 실행** | 유저 스레드가 `read`/`write` 시스콜을 후행 호출 | 유저가 `SQE`에 버퍼·명령을 미리 제출하면 커널/워커가 비동기 수행 |
| **디스크 파일 I/O** | 불가 (`EPERM` / 항상 준비 취급 → 스레드풀 위임 필수) | 완전 비동기 지원 (`O_DIRECT` 및 페이지 캐시 모두 커널 `io-wq` 처리) |
| **배압 메커니즘** | **Pull 기반 자연 배압:** `EPOLLIN` 감시만 끄면 커널 버퍼와 TCP 윈도우(`RWND=0`)가 자동 감속 | **Push 기반 명시적 배압 필수:** 미완료 `SQE` 상한과 버퍼 풀 크기를 유저가 직접 통제해야 함 |
| **버퍼 수명 복잡도** | `read()`/`write()` 함수 경계 안에서만 버퍼 유효 | 요청 제출(`SQE`)부터 완료(`CQE`, 취소 시 `-ECANCELED`)까지 비동기 수명 보장 필수 |
| **호환성·보안 성숙도** | Linux 2.6부터 사실상 표준, 모든 `seccomp`·컨테이너 기본 허용 | Linux 5.10+/6.1+ 권장, 일부 기본 컨테이너 `seccomp` 프로파일에서 차단 가능 |

실무에서 두 엔진의 **손익분기**는 요청당 애플리케이션 CPU 비용이 좌우합니다.

* **`epoll` 유지가 합리적인 영역:** 일반 JSON/gRPC 마이크로서비스나 BFF 서버처럼 요청 1건당 직렬화, 인증, 비즈니스 로직, 외부 DB 질의에 수십 `µs`~수 `ms`가 걸리는 워크로드는 `epoll` + `read`/`write` 시스콜 오버헤드가 전체 CPU의 수 퍼센트 수준에 불과합니다. 이 영역에서는 `epoll`의 단순한 Pull 배압과 성숙한 디버깅·런타임 생태계가 훨씬 유리합니다.
* **`io_uring` 전환이 결정적 이득을 내는 영역:**
  1. **고성능 스토리지 엔진·로그 브로커(WAL, NVMe 캐시):** 기존 `libaio`가 강제하던 `O_DIRECT` 정렬 제약과 메타데이터 연산 블로킹을 우회해, 다중 NVMe 큐를 단일 스레드에서 완전히 포화시킬 수 있습니다.
  2. **요청당 처리 시간이 수 `µs` 미만인 초고IOPS 프록시·메시징 게이트웨이:** `Registered Buffers` + `Registered Files` + `SQPOLL` + 다건 배칭을 결합해 `syscall`과 `fdget` 비용을 제거해야 할 때 의미 있는 TPS와 `P99` 지연을 단축합니다.

Proactor 모델인 `io_uring`을 프로덕션에 도입할 때 가장 흔히 발생하는 장애는 **버퍼 폭증, CQ 오버플로우, 조기 해제(Use-After-Free)** 세 가지입니다.

1. **연결당 버퍼 폭증 → Provided Buffer Ring 전환:** `epoll`에서는 데이터가 온 연결에 대해서만 버퍼를 할당해 `read()`를 부르면 되지만, `io_uring`에서 10만 개 유휴 연결마다 `Recv SQE`와 `64KB` 버퍼를 미리 걸어 두면 `6.4GB` 메모리가 즉시 묶입니다. 이를 막기 위해 커널과 공유 버퍼 풀 링을 등록하고, 실제 데이터가 도착한 소켓에만 커널이 풀에서 버퍼를 동적으로 꺼내 쓰는 **Provided Buffer Rings + Multishot Recv** 패턴을 사용해야 합니다.
2. **In-flight Depth 제한과 `CQ` 오버플로우 방어:** 제출(`SQ`) 속도가 디스크나 소켓 소비 속도를 넘어서면 `CQ` 링이 가득 차 `IORING_SQ_CQ_OVERFLOW` 플래그가 켜지고 커널 내부 리스트에 완료 이벤트가 적체됩니다. 미완료 요청 수(`submitted - reaped`)를 `CQ` 크기의 50~70% 상한으로 제한하고, 상한 도달 시 새 요청 수락을 멈추고 완료 수확을 우선하여 상위 계층으로 배압을 전파해야 합니다.
3. **비동기 취소와 버퍼 수명 불변식:** 요청 타임아웃이 터져 버퍼를 해제하고 싶더라도, 이미 `SQ`에 제출된 버퍼는 커널 `io-wq`나 DMA가 참조하고 있을 수 있습니다. 반드시 `io_uring_prep_cancel`을 제출한 뒤 해당 요청의 `CQE`(`-ECANCELED` 또는 정상 완료 바이트 수)가 돌아온 것을 확인한 시점에만 버퍼를 반환·해제해야 메모리 오염을 막습니다.

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`epoll` (`LT` vs `ET`)** | `rbr`(RB-tree) + `rdllist`로 `O(K)` 반환; ET는 상태 전이 1회 통지 | ET에서 `EAGAIN` 미도달 중단 시 잔여 데이터 행(Hang), 무제한 드레인으로 타 연결 기아, 리스너 다중 워커 깨어남 | `O_NONBLOCK` + `EAGAIN` 드레인 + 루프당 바이트 예산 후 `EPOLL_CTL_MOD` 양보, 리스너 `EPOLLEXCLUSIVE` \| `SO_REUSEPORT` |
| **`io_uring` (SQ/CQ)** | `mmap` 공유 SPSC 링 + `Acquire/Release` 배리어, 고정 버퍼·파일 및 `SQPOLL` | 컨테이너 `seccomp` 차단(`EPERM`), In-flight 폭주로 `CQ` 오버플로우, 타임아웃 시 미완료 버퍼 조기 `free()` | 커널 6.1+ & `epoll` 폴백 확보, In-flight 상한 배압 + Provided Buffer Ring, 취소 `CQE` 수확 후 버퍼 해제 |
| **Zero-Copy 경로** | `sendfile`(파일→소켓), `splice`(파이프 페이지 참조 이동), `MSG_ZEROCOPY`(유저→DMA) | `MSG_ZEROCOPY`에서 `send()` 직후 버퍼 재사용으로 데이터 손상, `10KB` 이하 소형 패킷 성능 역전 | `MSG_ERRQUEUE`에서 `SO_EE_ORIGIN_ZEROCOPY` 수확 후 버퍼 해제, `10KB` 초과 대용량 스트림에만 제한 적용 |
| **Reactor vs Proactor** | `epoll`은 Pull 레디니스 기반, `io_uring`은 Push 완료 기반으로 디스크 I/O 포함 통합 비동기 | 일반 비즈니스 서버에 `io_uring` 무리 도입 시 메모리·취소 버그 증가; 반대로 파일 I/O를 `epoll` 스레드풀에 의존 시 풀 고갈 | 요청 CPU 비용 큰 웹 API는 `epoll`, NVMe 스토리지·초고IOPS 프록시는 `io_uring`으로 분리 적용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `epoll`을 Edge-Triggered(`EPOLLET`)로 쓰면 왜 반드시 논블로킹 소켓과 `EAGAIN` 드레인 루프가 강제되나요?**
>   **A.** `EPOLLET`은 수신 버퍼 상태가 전이될 때 단 한 번만 통지하므로 `EAGAIN`이 나올 때까지 버퍼를 완전히 비우지 않으면 남은 데이터를 알리는 후속 이벤트가 오지 않아 연결이 영구 정지하며, 반대로 블로킹 소켓이면 마지막 `recv()`가 영원히 잠들 수 있기 때문입니다.
> * **Q. `io_uring`의 `SQPOLL`과 `Registered Buffers`는 각각 커널의 어떤 오버헤드를 제거하나요?**
>   **A.** `SQPOLL`은 커널 전용 스레드가 공유 `SQ` 링을 폴링해 유저의 `io_uring_enter` 시스템 콜(모드 전환)을 0회로 줄이고, `Registered Buffers`는 매 I/O마다 유저 가상 페이지를 커널 DMA용으로 고정·해제하는 `get_user_pages()` 비용을 초기화 시점 1회로 앞당겨 제거합니다.
> * **Q. `MSG_ZEROCOPY`를 켜고 `send()`가 성공 반환된 직후 버퍼를 재사용하면 왜 데이터가 깨지나요?**
>   **A.** `send()` 반환은 커널 송신 큐에 유저 페이지 참조만 연결했다는 뜻일 뿐 NIC DMA 전송과 TCP `ACK` 완료(재전송 불필요)가 끝난 상태가 아니므로, 반드시 `recvmsg(..., MSG_ERRQUEUE)`로 `SO_EE_ORIGIN_ZEROCOPY` 완료 통지를 수확한 뒤에 버퍼를 재사용해야 합니다.
> * **Q. `epoll`은 `EPOLLIN` 제거만으로 배압이 걸리는데 왜 `io_uring`은 별도 배압 설계가 필요한가요?**
>   **A.** `epoll`은 유저가 읽을 시점을 결정하는 Pull 모델인 반면 `io_uring`은 유저가 먼저 버퍼와 `SQE`를 커널에 밀어 넣는 Push 모델이므로, 연결당 선제 버퍼 할당을 Provided Buffer Ring으로 전환하고 미완료 요청(In-flight) 수 상한을 `CQ` 크기 이하로 제한해야 메모리 폭증과 `CQ` 오버플로우를 막을 수 있습니다.

---

## 구획 6. `eBPF` 검증기·JIT·Maps와 `XDP` 패킷 가속 · 커널 관측 (`8.6 → 10.0`)

---

<a id="ebpf-verifier-and-jit"></a>
### `8.6` [Bridge 4] 커널 모듈 크래시 위험을 넘어: `eBPF` 정적 검증기(Verifier) 안전성 증명과 JIT 실행 모델

> **Bridge 4 맥락:** 앞선 구획에서 `io_uring`과 Zero-Copy가 애플리케이션 I/O 경로의 모드 전환과 데이터 복사를 덜어냈다면, 이제 문제는 커널 내부로 시선을 옮겼을 때입니다. 초고속 패킷 필터링, 컨테이너 보안 정책, 테일 레이턴시 프로파일링을 커널 안에서 직접 실행하려 할 때 전통적 커널 모듈(LKM, `.ko`)은 단 한 줄의 널 포인터 역참조나 무한 루프만으로도 호스트 전체를 커널 패닉(Kernel Panic)으로 끌어내립니다. **eBPF(Extended Berkeley Packet Filter)**는 커널 내부에 정적 검증기와 JIT 컴파일러를 배치해 커널 무결성을 해치지 않고도 안전하게 커널 동작을 확장하는 다리 역할을 합니다(`C17 (Linux eBPF)` 기준).

전통적인 적재형 커널 모듈(LKM)과 `eBPF`의 근본 차이는 **실행 전 안전성 증명 여부와 커널 버전 이식성**에 있습니다. LKM은 `Ring 0` 권한 그대로 실행되므로 버그 1건이 곧 시스템 다운으로 이어지며, 커널 내부 구조체 레이아웃이 바뀔 때마다 대상 커널 헤더에 맞춰 다시 빌드해야 합니다. 반면 `eBPF`는 유저 공간에서 컴파일된 RISC 기반 바이트코드(64비트 레지스터 `r0~r10`, `512B` 스택)를 `bpf()` 시스템 콜로 커널에 적재할 때 **eBPF Verifier(정적 검증기)**의 2단계 엄격한 심사를 통과해야만 실행을 허락받습니다.

1. **제어 흐름 DAG 검증 (Halting 보장):**
   검증기는 프로그램의 제어 흐름 그래프(CFG)를 탐색해 도달 불가능한 코드(Dead Code)를 차단하고, 임의의 후방 점프(무한 루프)를 금지합니다. 반복이 필요할 때는 검증기가 실행 상한을 정적으로 증명할 수 있는 **Bounded Loop**(상수 횟수 루프) 또는 `bpf_loop()` 헬퍼를 사용해야 합니다. 이를 통해 어떤 `eBPF` 프로그램도 **반드시 유한 시간 안에 종료**됨을 보장합니다.
2. **추상 해석(Abstract Interpretation) 기반 메모리·타입 안전성 검증:**
   검증기는 가능한 모든 분기 경로를 따라가며 각 레지스터와 `512B` 스택 슬롯의 상태(스칼라 값 범위 `min/max`, 포인터 종류, 초기화 여부, NULL 가능성)를 추적합니다.
   * **포인터 경계 검사 강제:** `ctx->data`와 `ctx->data_end` 같은 패킷 메모리 포인터를 역참조하기 전에는 반드시 코드 경로 상에 `if ((void *)(hdr + 1) > data_end)` 같은 명시적 경계 검사가 선행되어야 합니다.
   * **NULL 체크 강제:** `bpf_map_lookup_elem()`이 반환하는 포인터는 `PTR_TO_MAP_VALUE_OR_NULL` 타입으로 추적되므로 `if (!val) return ...;` 분기를 통과한 경로에서만 역참조가 허용됩니다.
   * **임의 커널 메모리 읽기·스택 초과 차단:** 허용된 `eBPF` 헬퍼 함수(`bpf_probe_read_kernel` 등)를 거치지 않는 원시 주소 역참조는 거부되며, 로컬 변수가 `512B` 스택 한도를 넘으면 적재 자체가 실패합니다(대형 구조체는 `PERCPU_ARRAY` 맵을 스크래치패드로 활용).

정적 검증을 통과한 바이트코드는 커널 내부 **JIT(Just-In-Time) 컴파일러**에 의해 `x86-64`나 `ARM64` 네이티브 기계어 명령어로 1:1 번역되므로 인터프리터 루프 오버헤드 없이 네이티브 커널 함수에 근접한 속도로 실행됩니다. 또한 최신 커널은 **BTF(BPF Type Format)** 메타데이터와 `libbpf`의 **CO-RE(Compile Once – Run Everywhere)** 재배치를 결합해, 커널 버전마다 달라지는 구조체 필드 오프셋(`struct task_struct` 등)을 로드 시점에 자동 보정함으로써 단일 바이너리로 여러 커널 버전에서 안전하게 동작합니다. 단일 프로그램의 명령어 복잡도 상한을 넘는 대형 패킷 파이프라인은 `bpf_tail_call()`(`BPF_MAP_TYPE_PROG_ARRAY`)을 통해 스택 프레임을 재사용하며 최대 33단계까지 후속 `eBPF` 프로그램으로 제어를 넘깁니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 커널 버전 종속성이 크고 장애 시 호스트 전체 다운 위험이 있는 LKM 대신, 관측·네트워크 필터링·보안 감시(`LSM BPF`)는 정적 검증과 CO-RE 이식성을 갖춘 `eBPF`를 1순위로 채택합니다.
* **면접·실무 함정:** eBPF Verifier는 동적 분기 경로 수가 폭발하면 명령어 수 자체가 적더라도 검증 상태 수 한도(`100만 개` 명령어 추적 상한)를 초과해 로드(`EINVAL`/`EACCES`)를 거부합니다. 특히 루프와 헬퍼 호출이 중첩될 때는 `volatile` 변수나 루프 상한을 명확히 제한하거나 `static __always_inline` 남용을 줄이고 `bpf_tail_call`로 스테이지를 분할해야 합니다.

---

<a id="ebpf-maps-and-probes"></a>
### `9.1` `eBPF` Maps(`PERCPU_ARRAY` · `RINGBUF`) 무잠금 집계와 `kprobe`/`tracepoint`/`uprobe` 계측

`eBPF` 프로그램은 이벤트가 발생할 때마다 짧게 실행되고 종료되는 이벤트 핸들러이므로, 실행 간 상태를 유지하고 유저 공간 수집기와 데이터를 주고받기 위해 커널 메모리에 상주하는 **eBPF Maps**를 사용합니다.

고성능 계측에서 일반 `ARRAY`/`HASH` 맵을 그대로 공유하면 멀티코어 환경에서 동일 버킷 갱신 시 원자적 연산(`__sync_fetch_and_add`)이나 내부 스핀락 경합, 그리고 `64B` 캐시 라인 바운싱(False Sharing)이 발생해 오히려 피측정 서비스의 지연을 키웁니다. 이를 해결하는 두 가지 표준 맵이 `PERCPU_ARRAY`와 `RINGBUF`입니다.

* **`BPF_MAP_TYPE_PERCPU_ARRAY` / `PERCPU_HASH` (무잠금 집계):** CPU 코어 개수만큼 독립된 값 슬롯을 자동으로 분리 할당합니다. 각 코어에서 실행되는 `eBPF` 핸들러는 다른 코어와 캐시 라인을 전혀 공유하지 않으므로 **락이나 원자 명령어 없이** 일반 포인터 증감(`(*cnt)++`)만으로 히스토그램 버킷과 카운터를 갱신합니다. 유저 공간 에이전트는 주기적(예: 1초)으로 각 코어 슬롯의 배열을 읽어 합산하기만 하면 됩니다.
* **`BPF_MAP_TYPE_RINGBUF` (Linux 5.8+, 고성능 이벤트 스트리밍):** 기존 `PERF_EVENT_ARRAY`는 코어마다 링이 분리되어 있어 이벤트 시간 순서가 뒤섞이고(Out-of-Order), 임시 버퍼에 구조체를 채운 뒤 `bpf_perf_event_output`으로 다시 링에 복사하는 2단계 복사 오버헤드가 있었습니다. 반면 `RINGBUF`는 **모든 CPU가 공유하는 단일 전역 링 버퍼(MPSC)**입니다. `bpf_ringbuf_reserve()`로 링 내부 슬롯 포인터를 직접 예약해 필드를 채운 뒤 `bpf_ringbuf_submit()`으로 발행하므로 추가 복사가 없고 전역 순서가 보존됩니다(슬롯 부족 시 `bpf_ringbuf_discard()`로 깔끔히 롤백).

커널과 애플리케이션의 어느 지점에 `eBPF` 프로그램을 부착할지는 안정성과 오버헤드 트레이드오프를 보고 세 가지 훅(Hook) 중 선택합니다.

| 계측 훅 | 부착 대상 및 원리 | 커널 업그레이드 안정성 | 런타임 오버헤드 및 실무 선택 기준 |
| :--- | :--- | :--- | :--- |
| **`tracepoint` (`raw_tracepoint`)** | 커널 소스에 명시적으로 정의된 정적 계측 지점 (`sched:sched_switch`, `syscalls:sys_enter_read`) | **높음** (안정적 커널 ABI로 이름·인자 유지) | 함수 진입 동적 패치 없이 낮은 비용으로 실행 → **프로덕션 상시 계측 1순위** |
| **`kprobe` / `fentry`** | 커널 내부 임의 함수 진입·반환 지점 동적 패치 (`fentry`/`fexit`은 트램펄린 기반) | **낮음** (커널 패치 시 함수 인라인·이름 변경으로 깨질 수 있음) | `tracepoint`가 없는 커널 내부 병목 추적 시 활용; 최신 커널에서는 `kprobe`보다 `fentry`/`fexit`이 훨씬 경량 |
| **`uprobe` / `USDT`** | 유저 공간 바이너리·라이브러리(`libc`, `OpenSSL` `SSL_write`, Go 함수)의 심볼 오프셋 트랩(`int3`) | 바이너리 빌드·심볼 유지에 종속 | **유저→커널 트랩 왕복(`수 µs`)** 비용이 매우 커, 초당 수십만 번 불리는 핫 함수(`malloc` 등) 부착 금지(TLS 평문 감사 등 저빈도 경로만 권장) |

```c
#include <linux/bpf.h>
#include <bpf/bpf_helpers.h>
#include <stdint.h>

#define MAX_LAT_SLOTS 32
#define TAIL_THRESHOLD_NS 5000000ULL /* 5 ms 이상 테일 지연만 RINGBUF로 상세 전송 */

struct tail_event {
    uint64_t pid_tgid;
    uint64_t latency_ns;
    uint32_t cpu_id;
};

/* 코어별 독립 슬롯: 락과 원자적 캐시 라인 경합 없이 로그-2 히스토그램 집계 */
struct {
    __uint(type, BPF_MAP_TYPE_PERCPU_ARRAY);
    __uint(max_entries, MAX_LAT_SLOTS);
    __uint(key_size, sizeof(uint32_t));
    __uint(value_size, sizeof(uint64_t));
} lat_hist SEC(".maps");

/* 전역 MPSC 공유 링: 임계치 초과 이상치만 Zero-Copy로 유저 공간에 전달 */
struct {
    __uint(type, BPF_MAP_TYPE_RINGBUF);
    __uint(max_entries, 1U << 20); /* 1 MiB */
} tail_events SEC(".maps");

struct {
    __uint(type, BPF_MAP_TYPE_HASH);
    __uint(max_entries, 16384);
    __uint(key_size, sizeof(uint64_t));
    __uint(value_size, sizeof(uint64_t));
} start_ts SEC(".maps");

static uint32_t log2_bucket(uint64_t v) {
    uint32_t b = 0;
    /* Verifier가 유한 종료를 증명할 수 있도록 상수 상한(MAX_LAT_SLOTS - 1) 고정 */
    for (uint32_t i = 0; i < MAX_LAT_SLOTS - 1; ++i) {
        if (v <= 1ULL) {
            break;
        }
        v >>= 1;
        b++;
    }
    return b;
}

SEC("tracepoint/syscalls/sys_enter_read")
int trace_read_enter(void *ctx) {
    (void)ctx;
    uint64_t id = bpf_get_current_pid_tgid();
    uint64_t ts = bpf_ktime_get_ns();
    /* 프로덕션에서는 스레드 종료 시 bpf_map_delete_elem으로 잔여 엔트리 정리 권장 */
    bpf_map_update_elem(&start_ts, &id, &ts, BPF_ANY);
    return 0;
}

SEC("tracepoint/syscalls/sys_exit_read")
int trace_read_exit(void *ctx) {
    (void)ctx;
    uint64_t id = bpf_get_current_pid_tgid();
    uint64_t *tsp = bpf_map_lookup_elem(&start_ts, &id);
    if (!tsp) {
        return 0; /* Verifier 필수 NULL 체크 */
    }

    uint64_t delta = bpf_ktime_get_ns() - *tsp;
    uint32_t bucket = log2_bucket(delta);
    uint64_t *cnt = bpf_map_lookup_elem(&lat_hist, &bucket);
    if (cnt) {
        (*cnt)++; /* PERCPU_ARRAY이므로 코어 로컬에서 락 없이 안전하게 증가 */
    }

    if (delta >= TAIL_THRESHOLD_NS) {
        struct tail_event *ev = bpf_ringbuf_reserve(&tail_events, sizeof(*ev), 0);
        if (ev) {
            ev->pid_tgid = id;
            ev->latency_ns = delta;
            ev->cpu_id = bpf_get_smp_processor_id();
            bpf_ringbuf_submit(ev, 0);
        }
    }
    return 0;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 초당 수백만 건 발생하는 정상 경로는 `PERCPU_ARRAY`에 히스토그램·카운터만 조용히 누적하고, `RINGBUF`에는 임계치를 넘긴 테일 이상치나 에러 이벤트만 선별 전송하는 하이브리드 패턴이 관측 CPU 오버헤드를 1% 미만으로 유지하는 정석입니다.
* **면접·실무 함정:** `uprobe`를 C/C++ 메모리 할당자(`malloc`/`free`)나 고빈도 RPC 직렬화 함수에 걸면 모든 호출마다 유저→커널 브레이크포인트 트랩이 발생해 애플리케이션 처리량이 수십 퍼센트 급락합니다. 반면 `OpenSSL` 핸드셰이크나 `SSL_write`처럼 요청당 빈도가 제한적이고 커널 밖에서만 평문이 보이는 지점에서는 `uprobe`가 유용합니다.

---

<a id="xdp-packet-processing"></a>
### `9.6` 네트워크 드라이버 최전선: `XDP`(`XDP_DROP`/`XDP_REDIRECT`) 초고속 패킷 필터링 아키텍처

일반 리눅스 네트워크 스택에서 패킷 1개가 수신될 때, NIC 드라이버가 DMA로 RX 링에 프레임을 기록한 뒤 커널은 가장 먼저 `struct sk_buff`(`200B` 이상의 메타데이터)를 동적 할당하고 프로토콜 파싱, `netfilter`/`iptables` 훅, `conntrack` 연결 추적 테이블 락까지 거칩니다. 초당 수천만 패킷(Mpps) 규모의 DDoS 공격이 들어오면 실제 패킷을 드롭하는 `iptables -j DROP`에 도달하기 전에 **이미 `sk_buff` 할당과 `conntrack` 스핀락으로 커널 CPU가 100% 포화**됩니다.

**XDP(eXpress Data Path)**는 이 병목을 피하기 위해 NIC 드라이버의 NAPI RX 폴링 루프 직후, 즉 **`sk_buff`가 아직 할당되기도 전 단계의 원시 DMA 패킷 페이지** 위에서 `eBPF` 프로그램을 직접 실행합니다.

```text
  [NIC RX 링 (DMA)] ──▶ [XDP 훅 (sk_buff 할당 전)]
                              ├── XDP_DROP     ──▶ 즉시 RX 링 반환 (DDoS 코어당 수천만 PPS 폐기)
                              ├── XDP_TX       ──▶ 동일 NIC TX 링으로 즉시 반송 (DSR 로드밸런서)
                              ├── XDP_REDIRECT ──▶ DEVMAP(타 NIC) / CPUMAP / XSKMAP(AF_XDP 유저 링)
                              └── XDP_PASS     ──▶ 정상 sk_buff 할당 → netfilter/conntrack → TCP/IP 스택
```

XDP는 실행 위치에 따라 세 가지 모드로 동작하며 성능 격차가 큽니다.

1. **Offloaded XDP:** SmartNIC 하드웨어 프로세서 내부에서 직접 실행되어 호스트 CPU를 전혀 쓰지 않습니다(지원 NIC 및 헬퍼 제약 존재).
2. **Native (Driver) XDP:** NIC 드라이버 RX 루프에 직접 통합되어 `sk_buff` 할당 전 동작하는 **표준 고성능 모드**입니다.
3. **Generic (SKB) XDP:** 드라이버가 XDP를 지원하지 않을 때 `sk_buff` 할당 이후 호환성 폴백으로 실행됩니다. 기능 테스트용으로는 유효하나 `sk_buff` 할당 비용을 그대로 지불하므로 **프로덕션 가속 효과가 사라집니다**.

XDP 프로그램 작성 시 가장 까다로운 부분은 eBPF Verifier를 통과하기 위한 **계층별 패킷 경계 검사(`data + hdr <= data_end`)**입니다. 특히 IPv4 헤더는 `ihl`(Internet Header Length) 필드에 따라 가변 옵션 길이를 가질 수 있으므로, 고정 크기 `sizeof(struct iphdr)` 검사뿐만 아니라 `ihl * 4`를 계산해 하한(`>= 20B`)과 `data_end` 상한을 모두 증명해야 L4(TCP/UDP) 헤더 접근이 허용됩니다.

```c
#include <linux/bpf.h>
#include <bpf/bpf_helpers.h>
#include <bpf/bpf_endian.h>
#include <linux/if_ether.h>
#include <linux/ip.h>
#include <linux/tcp.h>
#include <stdint.h>

#ifndef IPPROTO_TCP
#define IPPROTO_TCP 6
#endif
#ifndef BPF_MAP_TYPE_XSKMAP
#define BPF_MAP_TYPE_XSKMAP 17
#endif

struct {
    __uint(type, BPF_MAP_TYPE_XSKMAP);
    __uint(max_entries, 64);
    __uint(key_size, sizeof(uint32_t));
    __uint(value_size, sizeof(uint32_t));
} xsks_map SEC(".maps");

SEC("xdp")
int xdp_ingress_guard(struct xdp_md *ctx) {
    void *data = (void *)(uintptr_t)ctx->data;
    void *data_end = (void *)(uintptr_t)ctx->data_end;

    /* 1. L2 Ethernet 헤더 경계 검사: Verifier는 data + hdr <= data_end 증명을 강제 */
    struct ethhdr *eth = data;
    if ((void *)(eth + 1) > data_end) {
        return XDP_PASS;
    }
    if (eth->h_proto != bpf_htons(ETH_P_IP)) {
        return XDP_PASS;
    }

    /* 2. L3 IPv4 헤더 및 가변 옵션 길이(ihl * 4) 경계 검사 */
    struct iphdr *ip = (void *)(eth + 1);
    if ((void *)(ip + 1) > data_end) {
        return XDP_PASS;
    }
    uint32_t ip_hdr_len = (uint32_t)ip->ihl * 4U;
    if (ip_hdr_len < sizeof(*ip) || (uint8_t *)ip + ip_hdr_len > (uint8_t *)data_end) {
        return XDP_DROP; /* 비정상 IPv4 길이 패킷 폐기 */
    }
    if (ip->protocol != IPPROTO_TCP) {
        return XDP_PASS;
    }

    /* 3. L4 TCP 헤더 경계 검사 후 차단 포트(예: 23/Telnet) 즉시 XDP_DROP */
    struct tcphdr *tcp = (void *)((uint8_t *)ip + ip_hdr_len);
    if ((void *)(tcp + 1) > data_end) {
        return XDP_DROP;
    }
    if (tcp->dest == bpf_htons(23)) {
        return XDP_DROP; /* sk_buff 할당 전 드라이버 RX 링에서 즉시 폐기 */
    }

    /* 고성능 유저 패킷 엔진(AF_XDP)이 등록된 RX 큐면 유저 링으로 직행, 미등록 시 XDP_PASS */
    if (tcp->dest == bpf_htons(8443)) {
        return (int)bpf_redirect_map(&xsks_map, ctx->rx_queue_index, XDP_PASS);
    }
    return XDP_PASS;
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** DDoS SYN/UDP Flood 차단(`XDP_DROP`), L4 DSR 로드밸런싱(`XDP_TX` — Katran 구조), 커널 스택을 완전히 우회하는 초고속 유저 패킷 엔진(`AF_XDP` `XDP_REDIRECT`)에는 XDP가 적합합니다. 반면 HTTP 헤더 파싱·TLS 종료 같은 Stateful L7 프록시는 `XDP` 대신 `TC(Traffic Control) eBPF`나 `Envoy` 같은 소켓 기반 엔진에 맡깁니다.
* **면접·실무 함정:** XDP는 **수신(Ingress) 경로에만 존재**하며 송신(Egress) 경로에는 훅이 없습니다(송신 제어는 `tc-bpf` 또는 `cgroup_skb` 사용). 또한 클라우드 가상 NIC(`virtio_net`, `ena` 등)에서 Native XDP를 붙일 때 드라이버의 TX 큐 개수나 MTU(점보 프레임 비호환 시 `XDP_PASS` 외 `XDP_TX`/`XDP_REDIRECT` 실패 또는 Generic 모드 폴백)를 확인하지 않으면 예상치 못한 패킷 드롭이나 성능 저하가 발생합니다.

---

<a id="perf-offcpu-and-ebpf-histograms"></a>
### `10.0` 하드웨어 PMC(`perf`) · Off-CPU 분석 · `eBPF` 지연 히스토그램 통합 테일 레이턴시 진단

프로덕션 장애에서 가장 잡기 까다로운 대상은 **평균(Mean) 응답 시간은 정상인데 P99/P99.9 테일 레이턴시만 수백 밀리초로 튀는 현상**입니다. 기존 모니터링 도구가 테일을 놓치는 이유는 두 가지 관측 사각지대 때문입니다.

1. **시간 집계 창(Window) 평균화의 함정:** Prometheus 같은 15초~1분 주기 스크랩 메트릭은 수 밀리초 동안 발생한 CPU 캐시 스파이크, CFS 스로틀링, 페이지 캐시 회수 멈춤을 60초 평균으로 희석시킵니다.
2. **On-CPU 샘플링의 맹점:** 전통적인 `perf record -F 99 -g`는 **현재 CPU 위에서 실행 중인 스레드만 샘플링**합니다. 따라서 스레드가 스핀락이나 잘못된 알고리즘으로 CPU를 태우고 있다면 Flame Graph에 크게 잡히지만, **Futex 뮤텍스 대기, 디스크 `fsync()` 블로킹, 소켓 대기, `cgroup` CPU 스로틀링으로 스케줄러 대기 큐에 잠들어 있는 시간(Off-CPU)**은 샘플이 단 한 건도 찍히지 않아 완전히 투명하게 가려집니다.

실무에서 하드웨어부터 애플리케이션 테일 레이턴시까지 한 번에 꿰뚫기 위해서는 **세 가지 관측 축을 계층적으로 결합**해야 합니다.

| 관측 축 | 대표 도구 · 메커니즘 | 포착하는 병목 영역 | 실무 핵심 지표 · 해석 기준 |
| :--- | :--- | :--- | :--- |
| **1. 하드웨어 PMC (`perf`)** | `perf stat`, `perf record`, `perf c2c` (CPU PMU 카운터) | CPU 실행 효율, 캐시 계층 병목, 분기 예측 실패, 거짓 공유 | `IPC`(Instructions Per Cycle `< 1.0`이면 메모리 스톨 의심), `LLC-load-misses`, `dTLB-load-misses`, `perf c2c`의 `HITM`(원격 수정 캐시 라인 히트) |
| **2. Off-CPU 분석 (`eBPF`)** | `sched:sched_switch` + `sched:sched_wakeup` tracepoint 스택 캡처 | 락 경합(Futex), 디스크/네트워크 블로킹, 스케줄러 런큐 대기(Runq Latency) | 스레드가 CPU에서 밀려난(`prev_state != TASK_RUNNING`) 이유별 누적 대기 시간 및 커널+유저 스택 Flame Graph |
| **3. 인커널 히스토그램 (`eBPF`)** | `PERCPU_ARRAY`(로그-2 버킷) + `RINGBUF`(이상치 스냅샷) | 마이크로버스트(ms 단위) 테일 분포 및 특정 요청의 멀티모달(이봉 분포) 확인 | `biolatency`(블록 I/O), `runqlat`(스케줄러 대기), `tcplife`/시스템 콜 구간별 `P50` vs `P99.9` 격차 분리 |

통합 진단의 실전 절차는 **분해(Decomposition) → 격리(Isolation) → 입증(Proof)** 순서로 진행합니다.

1. **요청 지연의 On-CPU vs Off-CPU 시간 분해:** 동일한 `tracepoint`(`sched:sched_switch`)으로 특정 요청 스레드가 처리 시작부터 종료까지 실제로 CPU를 점유한 시간(`On-CPU`)과 대기한 시간(`Off-CPU`)을 합산합니다. `On-CPU` 비중이 크면 2단계(PMC)로, `Off-CPU` 비중이 크면 3단계(대기 원인 스택)로 곧장 갈라집니다.
2. **`On-CPU` 병목 시 하드웨어 PMC(`perf`) 확인:** `perf stat -d`로 `IPC`와 `LLC-load-misses`, `TLB miss`를 측정합니다. 멀티스레드 환경에서 코어 수 증가 대비 처리량이 꺾인다면 `perf c2c`로 `HITM`이 집중된 구조체 필드 오프셋(`64B` False Sharing)을 찾아냅니다.
3. **`Off-CPU` 병목 시 `sched_switch` 상태별 스택과 런큐(`runqlat`) 확인:**
   * 스레드가 `TASK_INTERRUPTIBLE`/`TASK_UNINTERRUPTIBLE`(`D` 상태)로 잠들었다면 스택 트레이스를 통해 `futex_wait`(애플리케이션 락 경합)인지, `ext4_sync_file`/`blk_mq_submit_bio`(디스크 `fsync` 또는 Page Cache Dirty 회수 지연)인지 즉시 구분합니다.
   * 반면 스레드가 실행 가능(`TASK_RUNNING`) 상태인데도 선점당해 오래 기다렸다면 `eBPF runqlat` 히스토그램과 `/sys/fs/cgroup/cpu.stat`의 `nr_throttled`를 대조해 호스트 CPU 과밀 또는 **`cgroup` CFS 쿼터 스로틀링**을 확정합니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 상시 프로덕션 관측에는 `1%` 미만의 오버헤드를 유지하기 위해 `tracepoint` + `PERCPU_ARRAY` 로그-2 히스토그램(지속 프로파일링)을 켜 두고, `perf record` 고빈도 샘플링이나 `uprobe` 상세 추적은 장애 재현·카나리 인스턴스에 한정해 단시간 활성화합니다.
* **면접·실무 함정:** 커널 스택과 유저 스택을 `eBPF`로 함께 복원할 때 바이너리가 `-fomit-frame-pointer`로 컴파일되어 프레임 포인터(`RBP`) 체인이 끊겨 있으면 스택 트레이스가 1~2줄에서 잘립니다. 프로덕션 C/C++/Rust/Go 바이너리 빌드 시 `-fno-omit-frame-pointer` 옵션을 유지하거나 DWARF/ORC 언와인딩 지원 여부를 사전에 확보해야 장애 현장에서 정확한 함수를 특정할 수 있습니다.

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`eBPF` Verifier & JIT** | DAG 루프 검증 + 추상 해석(포인터 경계·NULL·`512B` 스택) 후 네이티브 JIT 컴파일 | 복잡도 상한(`100만` 명령) 초과로 로드 실패, 커널 업그레이드 시 오프셋 불일치 | BTF `CO-RE` 활용, Bounded Loop·`bpf_tail_call` 분할, `PERCPU_ARRAY` 스크래치패드 |
| **`eBPF` Maps & 훅** | `PERCPU_ARRAY`(코어별 무잠금 집계) + `RINGBUF`(MPSC Zero-Copy); `tracepoint`·`kprobe`·`uprobe` | 고빈도 함수(`malloc`)에 `uprobe` 부착 시 트랩 왕복으로 서비스 지연 폭증, `PERF_EVENT_ARRAY` 순서 역전 | 상시 관측은 `tracepoint` + `PERCPU_ARRAY` 히스토그램, 이상치만 `RINGBUF` 전송 |
| **`XDP` 패킷 가속** | 드라이버 NAPI RX 직후 `sk_buff` 할당 전 원시 DMA 프레임 처리(`DROP`/`TX`/`REDIRECT`/`PASS`) | Generic XDP 폴백으로 가속 효과 상실, 가변 IP `ihl` 경계 검사 누락으로 Verifier 거부 | Native/Offload 지원 드라이버·MTU 검증, 매 헤더 계층 `data + hdr <= data_end` 증명 |
| **테일 레이턴시 통합 진단** | PMC(`perf` IPC/Cache/C2C) + Off-CPU(`sched_switch`) + `eBPF` 로그-2 히스토그램 결합 | 평균 CPU 30%인데 `P99` 급등(`On-CPU` 프로파일러에서 `Futex`/`fsync`/`CFS` 대기가 안 보임) | `On-CPU`와 `Off-CPU` 시간 분리 후 `perf c2c`·`runqlat`·`cpu.stat` 교차 검증, 프레임 포인터 유지 빌드 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `eBPF` 프로그램이 커널 안에서 직접 실행되는데도 왜 커널 모듈(`.ko`)처럼 무한 루프나 잘못된 메모리 참조로 커널 패닉을 일으키지 않나요?**
>   **A.** 적재 시점에 eBPF Verifier가 제어 흐름 그래프의 비순환성(Bounded Loop 포함)으로 유한 종료를 검증하고, 모든 분기 경로를 추상 해석하여 맵 조회 NULL 검사와 패킷 경계(`data + hdr <= data_end`) 및 `512B` 스택 범위를 정적으로 증명한 프로그램만 JIT 컴파일하기 때문입니다.
> * **Q. `eBPF` 관측에서 모든 이벤트를 `RINGBUF`로 보내지 않고 왜 `PERCPU_ARRAY`와 섞어 쓰나요?**
>   **A.** 초당 수백만 건 발생하는 정상 요청마다 `RINGBUF` 예약과 유저 공간 소비·직렬화를 수행하면 관측 자체가 CPU와 지연을 잡아먹으므로, 정상 분포는 코어별 락 없는 `PERCPU_ARRAY` 로그-2 히스토그램에 집계하고 `P99` 임계치를 넘긴 이상치만 `RINGBUF`로 보내는 것이 저오버헤드 원칙이기 때문입니다.
> * **Q. `iptables -j DROP`과 `XDP_DROP`은 둘 다 커널에서 패킷을 버리는데 왜 DDoS 방어 성능 차이가 수십 배까지 나나요?**
>   **A.** `iptables`는 이미 패킷당 `200B+` 크기의 `sk_buff`를 할당하고 프로토콜 파싱과 `conntrack` 테이블 락까지 거친 뒤에야 폐기하지만, `XDP_DROP`은 `sk_buff`가 할당되기도 전인 NIC 드라이버 RX 링 단계에서 원시 DMA 버퍼만 보고 즉시 폐기하기 때문입니다.
> * **Q. 프로덕션 서비스의 `P99` 지연이 튀는데 `perf top`/`On-CPU Flame Graph`에서 원인이 전혀 보이지 않는 이유는 무엇인가요?**
>   **A.** `perf`의 기본 CPU 프로파일링은 CPU에서 실행 중인 스레드만 샘플링하므로, 뮤텍스(`Futex`) 경합, 디스크 `fsync()`, 네트워크 I/O, `cgroup` CPU 스로틀링 등으로 스케줄러 밖에서 잠들어 있는 **Off-CPU 대기 시간**은 잡히지 않기 때문이며, `sched:sched_switch` 기반 `eBPF` Off-CPU 분석을 함께 봐야 원인을 찾을 수 있습니다.

---

## 부록 A. 하드웨어 지연 수치 기준표 & Linux 커널·메모리·I/O 장애 역추적 치트시트

### 1. 하드웨어 · Linux 커널 주요 연산 지연 규모 기준표 (`x86-64` 서버 기준)

실무 설계 시 병목이 어느 계층에서 발생하는지 크기 감각(Order of Magnitude)으로 즉시 가늠하기 위한 기준 수치입니다.

| 계층 · 연산 항목 | 대표 지연 규모 | 핵심 지배 요인 및 설계 함의 |
| :--- | :--- | :--- |
| **CPU L1 캐시 히트 / 레지스터** | `~0.3 ~ 1 ns` | 코어 전용 SRAM(`64B` 캐시 라인 단위 인출); 공간·시간 지역성 설계의 최종 목적지 |
| **L2 / L3(LLC) 캐시 히트** | `~4 ns` / `~12 ~ 40 ns` | L3는 소켓 내 공유; 멀티코어 False Sharing 시 RFO 무효화 왕복으로 수십 `ns` 정체 누적 |
| **메인 메모리(DRAM) 접근** | `~60 ~ 100 ns` | Memory Wall 구간; 포인터 체이싱이나 TLB 미스 중첩 시 `100 ns` 이상 직렬 지연 |
| **커널 시스템 콜 왕복 (`Ring 3 ↔ 0`)** | `~100 ~ 500 ns` (KPTI 시 증가) | `vDSO` 대상(`clock_gettime`)은 `~10 ns`대; 소형 I/O 다건 시 `io_uring` 배칭으로 상각 필요 |
| **eBPF `tracepoint` vs `uprobe` 1회** | `~50 ~ 150 ns` vs `~1 ~ 3 µs` | `uprobe`는 `int3` 트랩·컨텍스트 왕복 비용이 커서 핫 루프 부착 금지 |
| **스레드 / 프로세스 문맥 교환** | `~1 ~ 5 µs` (+ 캐시 워밍 비용) | 타 프로세스 전환 시 `CR3`/TLB 플러시 및 L1/L2 워킹셋 재적재 간접 지연 동반 |
| **경합 없는 vs 경합 `Futex` 락** | `~10 ~ 20 ns` vs `수 µs ~ 수 ms` | 비경합 시 유저 공간 원자적 `CAS`로 종료; 경합 시 커널 대기 큐 슬립·웨이크업 유발 |
| **NVMe SSD 랜덤 읽기 (`4KB`)** | `~10 ~ 100 µs` | `O_DIRECT` + `io_uring`(`IOPOLL`) 시 장치 한계까지 포화; 페이지 캐시 히트 시 `~1 µs` 미만 |
| **동일 AZ 네트워크 RTT / 리전 간 RTT** | `~100 ~ 500 µs` / `~10 ~ 100 ms` | 단일 패킷 왕복이 로컬 메모리 접근의 수천~수백만 배이므로 직렬 RPC 대신 배칭·Zero-Copy 우선 |

<a id="appendix-kernel-io-troubleshooting-table"></a>
### A.2 Linux 커널 · 메모리 · I/O · 관측 연쇄 장애 역추적 표

프로덕션에서 복합 증상이 관측될 때 표면 증상에서 하드웨어·커널 근원 계층까지 역추적하기 위한 진단 매핑입니다.

| 현상 증상 | 의심 계층 체인 | 즉시 확인할 지표 · 명령 | 근본 방어선 |
| :--- | :--- | :--- | :--- |
| **CPU 사용률은 낮은데 멀티스레드 워커/파드 `P99` 지연만 급증** | 캐시 라인 False Sharing(MESI) → `cgroup` CFS Quota 스로틀링 → `10.0`(Off-CPU 런큐 대기) | `perf c2c`(원격 `HITM`), `perf stat -e cache-misses`, `/sys/fs/cgroup/cpu.stat`(`nr_throttled` · `throttled_usec`), `eBPF runqlat` | 쓰기 경합 카운터 `64B` 패딩 또는 `PERCPU` 로컬 누적, 컨테이너 유효 CPU 대비 스레드풀 상한 제한 및 Burst 여유 확보 |
| **주기적 I/O 프리징, Swap 스래싱, 또는 `Exit 137` OOM 동시 발생** | 요구 페이징·Swap 스래싱 → Page Cache `Dirty` 회수·`fsync` 경합 → THP Compaction 스파이크 | `vmstat 1`(`si`/`so`), `/proc/meminfo`(`Dirty`·`Writeback`), `iostat -xz 1`(`await`), `dmesg` OOM Killer 로그 | 실시간 백엔드·DB 노드 `swapoff`, THP `madvise` 전환 또는 `nr_hugepages` 고정, 백그라운드 `dirty_ratio` 튜닝 및 순차 `fsync` 격리 |
| **소켓 대기가 없는데 일부 연결 응답이 영구 정지(Hang)되거나 CPU 100% 스핀** | `6.8`(`epoll` ET `EAGAIN` 미도달 / LT `EPOLLOUT` 방치 / `accept` 경합) | `strace -f -e epoll_wait,recvfrom,accept4`, `ss -tinmp`(소켓 `Recv-Q` 적체 확인), 워커별 CPU 사용률 편차 | ET 루프는 `EAGAIN`까지 드레인 + 바이트 예산 후 `EPOLL_CTL_MOD` 재무장, 리스너 `EPOLLEXCLUSIVE` \| `SO_REUSEPORT` |
| **`io_uring` 도입 후 `CQE` 누락, 메모리 폭증, 또는 랜덤 데이터 오염 발생** | `7.3`(SQ/CQ 오버플로우 · `seccomp` `EPERM`) → `8.2`(Push 배압 부재 · 취소 전 버퍼 해제) | `io_uring_params` 플래그 및 `cq.koverflow` 카운터, `dmesg` `seccomp` 감사 로그, ASan `Use-After-Free` 트레이스 | 미완료 In-flight 상한(`CQ` 크기의 50~70%) 배압 적용, Provided Buffer Ring 전환, 취소 `CQE(-ECANCELED)` 확인 후 버퍼 `free()` |
| **`MSG_ZEROCOPY` 또는 `splice` 적용 후 패킷 데이터 손상 · CPU 오히려 증가** | `7.8`(`MSG_ERRQUEUE` 미수확 버퍼 덮어쓰기 · `10KB` 이하 핀 비용 역전 · 파이프 포화) | `recvmsg(..., MSG_ERRQUEUE)`의 `SO_EE_CODE_ZEROCOPY_COPIED` 비율, `netstat -s` TCP 재전송률, `perf record` `pin_user_pages` 비중 | `SO_EE_ORIGIN_ZEROCOPY` 수확 후에만 버퍼 재사용, `10KB` 초과 대용량 경로만 활성화, `splice` 파이프 크기(`F_SETPIPE_SZ`) 튜닝 |
| **DDoS 방어 규칙을 넣었는데도 NIC 패킷 드롭과 커널 SoftIRQ CPU 100% 지속** | `9.6`(Generic XDP 폴백으로 `sk_buff` 할당 지속 · `conntrack` 테이블 락 포화) | `ethtool -S <nic>`(RX drop), `ip link show`(`xdpgeneric` vs `xdpdrv`), `/proc/softirqs`(`NET_RX`), `conntrack -C` | Native/Offload XDP 지원 드라이버 및 MTU 정합 확인, `sk_buff` 할당 전 `XDP_DROP`으로 초기 필터링 |
| **관측 에이전트(`eBPF`)를 켠 직후 서비스 처리량 급락 및 테일 지연 악화** | `9.1`(고빈도 `uprobe` 트랩 왕복 · `RINGBUF` 포화/드롭) → `10.0`(프레임 포인터 누락으로 스택 단절) | `bpftool prog show` · `bpftool prog profile`, `RINGBUF` 드롭 카운터, `perf top`의 `uprobe` 핸들러 비중 | 핫 경로 `uprobe` 제거 및 `tracepoint` + `PERCPU_ARRAY` 히스토그램 전환, 이상치만 `RINGBUF` 전송, `-fno-omit-frame-pointer` 빌드 |
