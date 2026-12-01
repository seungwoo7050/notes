# pgrelay — PostgreSQL 트랜잭셔널 아웃박스 · 웹훅 릴레이 엔진 아키텍처

애플리케이션의 비즈니스 상태 변경과 외부 웹훅 발송 이벤트 기록을 단일 PostgreSQL 트랜잭션에 원자적으로 결합하는 경량 아웃박스 엔진(`pgrelay`)의 아키텍처 기술서입니다. `DBTx` 인터페이스 기반 호스트 트랜잭션 적재(`EnqueueTx`), 부분 인덱스 위 `FOR UPDATE SKIP LOCKED` 무경합 배치 선점, 비정상 종료 워커의 임차 만료 회수(Stale Lock Reaper), 푸시 신호와 폴백 타이머를 결합한 하이브리드 대기기, 지수 백오프와 `dead`(DLQ) 격리, 타임스탬프 결합 HMAC-SHA256 상수 시간 서명 검증 및 `io.LimitReader` 응답 드레인 방어까지 코어 메커니즘과 Go 표준 라이브러리 자급자족 실행 검증으로 정리합니다.

> - **기준 저장소:** `seungwoo7050/pgrelay` (`HEAD @69b068d`)
> - **핵심 기술 스택:** Go 1.26 (`database/sql`, `crypto/hmac`, `net/http`, `sync/atomic`), PostgreSQL (`FOR UPDATE SKIP LOCKED`, Partial Index, `LISTEN/NOTIFY`), `cenkalti/backoff/v4`, `prometheus/client_golang`, `google/uuid`
> - **연관 이론 단권:** [Go 가이드북 (`database/sql` · `DBTx`)](../languages/go.md#database-sql-rows-close-err-and-tx) · [Go 가이드북 (`http.Client` · 바디 드레인)](../languages/go.md#http-client-transport-timeouts-and-drain) · [Go 가이드북 (`io.LimitReader`)](../languages/go.md#io-reader-lifecycle-and-limit-reader) · [Go 가이드북 (`signal.NotifyContext`)](../languages/go.md#signal-notify-context-and-graceful-drain) · [스토리지 엔진·격리 수준](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies) · [전달 보장 (At-least-once)](../cs/systems/02-storage-and-data-pipelines.md#idempotent-producer-and-delivery-semantics) · [재시도 폭풍·Full Jitter](../cs/systems/04-distributed-and-verification.md#retry-storm-jitter-and-deadline-budget) · [웹훅 상수 시간 서명](../practice/ts/07-security-owasp-and-web-defense.md#ch6-webhook-signature-constant-time) · [node-order Outbox 릴레이](../projects/node-order.md#ch3-outbox-leader-reconciliation-and-fulfillment)

## 이 문서의 사용법

- **선행·타 문서와의 경계:** Go 런타임과 `database/sql` · `net/http` 기저 원리는 [Go 가이드북](../languages/go.md#database-sql-rows-close-err-and-tx)에, 백오프 수리 모델은 [분산 합의·레질리언스 단권](../cs/systems/04-distributed-and-verification.md#retry-storm-jitter-and-deadline-budget)에 두고, 본 문서는 그 원리들이 `pgrelay` 패키지(`pkg/relay`)와 독립 데몬(`cmd/pgrelay`) 안에서 어떤 SQL·동시성·네트워크 경계로 구현되는지 다룹니다.
- **무의존성 표준 API 재구현 근거:** 각 장의 `N.3` 절은 `cenkalti/backoff/v4`, `prometheus/client_golang`, `google/uuid` 및 외부 PostgreSQL 인스턴스 없이 Go 1.26 표준 라이브러리(`sync`, `crypto/hmac`, `net/http/httptest`, `net/http/httptrace`, `math/rand/v2`)만으로 핵심 불변식을 재현합니다. 외부 라이브러리 래퍼를 걷어낸 순수 상태 머신과 동시성 경계를 직접 컴파일·실행(`go vet`, `go run`)하여 검증하기 위함입니다.
- **읽는 법:** `0장`에서 전체 아키텍처와 저장소 전 파일 1:1 매핑을 확인한 뒤, `1장`(트랜잭션 적재·`SKIP LOCKED`·Reaper), `2장`(하이브리드 대기·지수 백오프·DLQ), `3장`(HMAC-SHA256 서명·`LimitReader`·데몬 수명주기) 순서로 읽습니다.

---

## 목차

- [0장. 전체 아키텍처와 모듈 전수 매핑](#ch0-architecture-and-module-map)
- [1장. 호스트 트랜잭션 원자적 적재, SKIP LOCKED 배치 선점과 고아 잠금 회수](#ch1-outbox-skip-locked-and-reaper)
- [2장. 하이브리드 깨움 대기기, Full Jitter 지수 백오프와 DLQ 격리](#ch2-hybrid-notifier-backoff-and-dlq)
- [3장. 멱등 헤더, 타임스탬프 결합 HMAC-SHA256 서명, 바디 드레인 방어와 데몬 수명주기](#ch3-idempotent-hmac-dispatcher-and-daemon)
- [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](#appendix-subsystem-cheatsheet)

---

<a id="ch0-architecture-and-module-map"></a>
## 0장. 전체 아키텍처와 모듈 전수 매핑

### 0.1 해결하려는 문제와 의도적 범위 절삭

`pgrelay`는 애플리케이션이 DB 상태를 변경한 직후 외부 웹훅 엔드포인트에 HTTP POST 알림을 보낼 때 발생하는 **이중 쓰기(Dual-Write) 불일치**를 해결하는 PostgreSQL 트랜잭셔널 아웃박스(Transactional Outbox) 및 웹훅 전달 엔진입니다([Dual Write와 Transactional Outbox](../web/nodejs-nestjs.md#dual-write-and-transactional-outbox)). 비즈니스 트랜잭션 커밋 이후 프로세스가 죽으면 웹훅이 영구 유실되고, 커밋 이전에 HTTP 요청을 먼저 보내면 DB 롤백 시 존재하지 않는 상태 변경을 외부에 알리는 유령 웹훅이 발생합니다. `pgrelay`는 비즈니스 쿼리와 `outbox_events` 행 삽입을 동일 DB 트랜잭션(`EnqueueTx`)으로 묶어 상태 변화와 이벤트 기록의 운명을 일치시킵니다.

단일 목적의 경량 엔진으로 복잡도를 통제하기 위해 다음 범위를 의도적으로 절삭했습니다.

- **전용 브로커 및 CDC 파이프라인 배제:** Kafka, RabbitMQ, Debezium WAL CDC 클러스터를 별도로 구축하지 않고 기존 PostgreSQL 테이블(`outbox_events`)과 부분 인덱스, `FOR UPDATE SKIP LOCKED`만으로 아웃박스 큐를 구성합니다. 브로커 클러스터 운영 비용과 스키마 레지스트리 동기화 복잡도를 제거하기 위함입니다.
- **Exactly-once 전달 비보장 (At-least-once + 멱등 헤더):** 네트워크 타임아웃이나 워커 비정상 종료 뒤 리스 만료 회수가 일어나면 동일 이벤트가 재전달될 수 있습니다. `pgrelay`는 전달 보장을 At-least-once로 명시하고, 모든 요청에 `X-PGRelay-Event-ID` 헤더를 고정 부착해 수신 측이 멱등 소비하도록 경계를 나눕니다([전달 보장 경계](../cs/systems/02-storage-and-data-pipelines.md#idempotent-producer-and-delivery-semantics)).
- **엄격한 토픽별 전역 FIFO 순서 비보장:** 실패한 이벤트는 지수 백오프(`next_attempt_at`)로 뒤로 밀리는 동안 같은 토픽의 후속 이벤트가 먼저 전달될 수 있습니다. 수신처 장애가 전체 토픽 큐를 막는 Head-of-Line Blocking을 피하고 처리량을 우선하는 선택입니다.
- **드라이버 비의존 `database/sql` 표준 계약 유지:** `pkg/relay`는 특정 ORM이나 드라이버(`pgx` 등)에 직접 결합하지 않고 Go 표준 `database/sql`과 `DBTx` 인터페이스만 의존합니다. 호스트 애플리케이션이 이미 보유한 `*sql.Tx` 또는 `*sql.DB`를 그대로 전달해 라이브러리로 임베딩하거나, 독립 데몬(`cmd/pgrelay`)으로 기동할 수 있습니다.

### 0.2 전체 시스템 아키텍처와 데이터·제어 흐름

```mermaid
flowchart LR
    subgraph Host["호스트 애플리케이션 / HTTP API"]
        AppTx["비즈니스 트랜잭션\n(*sql.Tx / MemTx)"]
        DaemonAPI["POST /v1/events\nGET /v1/events · /healthz · /metrics"]
    end

    subgraph Storage["Outbox 저장소 계층 (Store)"]
        PG[("PostgreSQL\noutbox_events\n(idx_outbox_pending /\nidx_outbox_processing)")]
        Mem[("MemStore\n(sync.Mutex + MemTx)")]
    end

    subgraph Engine["Engine (pkg/relay/engine.go)"]
        Poll["pollLoop\n(ClaimBatch + Notifier.Wait)"]
        Jobs["jobs 채널\n(chan *Event, cap=BatchSize*2)"]
        Workers["Worker Pool (0..N-1)\n(processEvent)"]
        Reaper["runReaper\n(ReclaimStale)"]
        Notify["BroadcastNotifier\n(1-버퍼 채널 + 폴백 Ticker)"]
    end

    subgraph Delivery["전달 · 서명 · 재시도 계층"]
        Signer["Signer\n(HMAC-SHA256 + Timestamp)"]
        Disp["HTTPDispatcher\n(LimitReader 64KB + 상태 분류)"]
        Backoff["BackoffPolicy\n(ExponentialBackOff + Jitter)"]
        Target["외부 웹훅 수신 서버"]
    end

    AppTx -->|"EnqueueTx"| PG
    DaemonAPI -->|"Enqueue"| Mem
    DaemonAPI -->|"Enqueue"| PG
    AppTx -.->|"Notify"| Notify
    Poll -->|"FOR UPDATE SKIP LOCKED"| PG
    Poll -->|"ClaimBatch"| Mem
    Notify -->|"Wait(ctx)"| Poll
    Poll --> Jobs
    Jobs --> Workers
    Workers --> Disp
    Disp -->|"Sign(ts, payload)"| Signer
    Disp -->|"HTTP POST + 4종 헤더"| Target
    Workers -->|"2xx: MarkDelivered"| PG
    Workers -->|"429/5xx: Backoff.Compute"| Backoff
    Backoff -->|"MarkFailed -> pending \| dead"| PG
    Reaper -->|"locked_at < staleThreshold"| PG
    Reaper -.->|"reclaimed > 0: Notify"| Notify
```

### 0.3 코드베이스 전 모듈·기능 → 수록 장 전수 매핑표

기준 저장소(`seungwoo7050/pgrelay`, `@69b068d`)의 루트, 마이그레이션, 데몬 진입점, 코어 라이브러리(`pkg/relay/*.go`) 전 파일을 누락 없이 수록 장에 매핑합니다.

| 영역 | 파일 경로 | 핵심 책임 및 주요 심볼 | 수록 장 |
| :--- | :--- | :--- | :---: |
| 모듈·빌드·문서 | `go.mod`, `Makefile`, `README.md` | Go 1.26 의존성(`cenkalti/backoff/v4`, `google/uuid`, `prometheus/client_golang`), `vet`/`test`/`race`/`build` 타깃, 임베딩·CLI 사용 명세 | 0장 |
| DB 스키마 | `migrations/001_outbox_schema.sql` | `outbox_events` 테이블 정의, `idx_outbox_pending`(대기/재시도 조회), `idx_outbox_processing`(고아 락 회수) 부분 인덱스 | 1장 |
| 도메인 모델 | `pkg/relay/event.go` | `Status`(`pending`, `processing`, `delivered`, `dead`), `Event` 구조체, `Event.Validate()`(URL 스킴·JSON 유효성·기본 `MaxAttempts=5` 보정) | 0장 · 1장 |
| 저장소 계약 | `pkg/relay/store.go` | `DBTx` 인터페이스(`*sql.Tx`/`*sql.DB` 추상화), `StoreStats`, `Store` 인터페이스(`EnqueueTx`, `ClaimBatch`, `MarkDelivered`, `MarkFailed`, `ReclaimStale`) | 1장 |
| PostgreSQL 저장소 | `pkg/relay/pgstore.go` | `PGStore` 구현: `EnqueueTx`, CTE `FOR UPDATE SKIP LOCKED` 기반 `ClaimBatch`, `MarkDelivered`, 조건부 DLQ `MarkFailed`, `ReclaimStale`, `Stats` | 1장 · 2장 |
| 인메모리 저장소 | `pkg/relay/memstore.go` | `MemStore`, `MemTx`(`BeginTx`, `Commit`, `Rollback`), `slices.SortFunc` 기반 결정론적 `ClaimBatch`·`ReclaimStale` 시뮬레이터, `cloneEvent` 깊은 복사 | 1장 · 2장 |
| 깨움 신호기 | `pkg/relay/notifier.go` | `Notifier` 인터페이스, `BroadcastNotifier`(1-버퍼 비차단 `Notify` + 폴백 `Ticker` `Wait`), `PGNotifierSQL`(`NotifySQL`, `ListenSQL`, `DefaultChannelName`) | 2장 |
| 백오프 정책 | `pkg/relay/backoff.go` | `BackoffPolicy`, `DefaultBackoffPolicy`(1s~60s, 계수 2.0, `Jitter: true`), `Compute`/`Duration`(`cenkalti/backoff/v4` 래핑) | 2장 |
| 코어 오케스트레이터 | `pkg/relay/engine.go` | `Engine`, `EngineConfig`, `EngineMetrics`(원자 카운터 5종), `Start`/`Stop`(`sync.Once` 드레인), `pollLoop`, `worker`, `processEvent`, `runReaper`, `PrometheusHandler` | 1장 · 2장 · 3장 |
| HTTP 디스패처 | `pkg/relay/dispatcher.go` | `Dispatcher` 인터페이스, `DeliveryError`, `CheckRetryable`, `HTTPDispatcher`(`WithMaxResponseBytes`, `io.LimitReader` 64KB 절단, 상태 코드별 재시도 분기) | 2장 · 3장 |
| HMAC 서명기 | `pkg/relay/signer.go` | `Signer`(`DefaultSignatureTolerance` 5분, `SignaturePrefix` `v1=`), `Sign`, `Verify`(`hmac.Equal` 상수 시간 비교 및 타임스탬프 시간창 검증) | 3장 |
| 데몬 CLI | `cmd/pgrelay/main.go` | CLI 플래그 파싱, 데모(`MemStore`)·PG(`PGStore`) 분기, `/healthz`·`/metrics`·`/v1/events` HTTP 서버, `signal.NotifyContext` 우아한 종료, `newEventID` | 3장 |
| 불변식 검증 스위트 | `pkg/relay/engine_test.go` | 5대 불변식 테스트(I1 롤백 제거, I2 10워커 100건 무중복 선점, I3 고아 락 회수, I4 `max_attempts` DLQ 격리, I5 HMAC·재전송 검증) 및 E2E Prometheus 검증 | 1장 · 2장 · 3장 |

### 0.4 핵심 엔티티 및 상태 전이 불변식

`migrations/001_outbox_schema.sql`과 `pkg/relay/event.go`, `pkg/relay/pgstore.go`, `pkg/relay/engine.go`가 강제하는 상태 전이와 불변식은 다음과 같습니다.

```mermaid
stateDiagram-v2
    [*] --> pending: "Enqueue / EnqueueTx (attempts=0)"
    pending --> processing: "ClaimBatch (SKIP LOCKED, attempts=attempts+1, locked_at/locked_by 기록)"
    processing --> delivered: "MarkDelivered (2xx 응답, delivered_at 기록, 잠금 해제)"
    processing --> pending: "MarkFailed (attempts < max_attempts, next_attempt_at 갱신)"
    processing --> dead: "MarkFailed (attempts >= max_attempts, DLQ 격리)"
    processing --> pending: "ReclaimStale (locked_at < now - lease_timeout, 고아 잠금 회수)"
    delivered --> [*]
    dead --> [*]
```

1. **선점 시점 시도 횟수 선증가 불변식:** `attempts` 카운터는 전달 결과를 기록하는 `MarkFailed`가 아니라 배치를 선점하는 `ClaimBatch` 시점에 `attempts = e.attempts + 1`로 증가합니다. 따라서 워커가 `ClaimBatch` 직후 비정상 종료해 `ReclaimStale`로 `pending` 복구되더라도 이미 소비한 시도 1회가 보존되어 무한 재시도 고리를 막습니다.
2. **유효 상태 집합과 재선점 차단 불변식:** `Status`는 `pending`, `processing`, `delivered`, `dead` 4가지로 닫혀 있습니다. `ClaimBatch`는 오직 `status = 'pending' AND next_attempt_at <= $1` 조건만 조회하므로, 일단 `delivered` 또는 `dead`로 전이한 행은 재선점되지 않습니다.
3. **종료 시점 잠금 해제 불변식:** `MarkDelivered`, `MarkFailed`, `ReclaimStale` 모두 `locked_at = NULL`, `locked_by = NULL`을 명시적으로 초기화합니다. 특히 `idx_outbox_processing` 부분 인덱스가 `WHERE status = 'processing'` 조건을 가지므로 `delivered`나 `dead`로 전이한 행은 인덱스에서 즉시 빠져나갑니다.
4. **호스트 트랜잭션 원자성 불변식:** `Event.Validate()`가 `id`, `topic`, `endpoint`(`http`/`https` 스킴), 유효한 JSON `payload`, `max_attempts`(0 이하일 때 5로 보정)를 선검증한 뒤 호스트 트랜잭션 `DBTx` 내부에서 `INSERT`를 실행합니다. 호스트 트랜잭션이 롤백되면 `outbox_events` 행도 함께 사라집니다.

---

<a id="ch1-outbox-skip-locked-and-reaper"></a>
## 1장. 호스트 트랜잭션 원자적 적재, SKIP LOCKED 배치 선점과 고아 잠금 회수

### 1.1 문제 정의와 기저 런타임·시스템 원리

트랜잭셔널 아웃박스를 다중 워커 환경에서 안전하게 운영하려면 세 가지 물리적·동시성 문제를 동시에 풀어야 합니다.

첫째, **원자적 적재와 스냅샷 가시성**입니다. 호스트 비즈니스 트랜잭션(`UPDATE orders ...`)이 아직 커밋되지 않은 상태에서 아웃박스 행이 다른 커넥션에 보이면 안 되며, 비즈니스 트랜잭션이 롤백될 때 아웃박스 행도 흔적 없이 취소되어야 합니다. PostgreSQL의 MVCC 스냅샷 격리는 동일 트랜잭션(`*sql.Tx`) 안에서 실행된 `INSERT INTO outbox_events`를 커밋 전까지 외부 워커 커넥션으로부터 격리하고, 커밋 시점에야 동시에 가시화합니다([스토리지 엔진·격리 수준](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies)).

둘째, **다중 워커 배치 선점 경합(Lock Contention)**입니다. 여러 `pgrelay` 인스턴스나 다수의 고루틴이 동시에 `SELECT ... WHERE status = 'pending' ORDER BY next_attempt_at`을 실행하면 두 가지 실패가 일어납니다. 락 없이 `SELECT` 후 `UPDATE`를 수행하면 두 워커가 같은 이벤트를 중복 선점해 중복 발송하고, 일반 `FOR UPDATE`만 사용하면 먼저 도착한 트랜잭션이 잡은 행 잠금이 풀릴 때까지 후속 워커들이 전부 대기 상태에 빠집니다. `FOR UPDATE SKIP LOCKED`는 다른 트랜잭션이 이미 행 잠금(`ROW EXCLUSIVE` 이상의 행 잠금)을 쥔 행을 기다리지 않고 건너뛰어 다음 가용 행을 즉시 반환하므로 워커 수에 비례해 병렬 선점 처리량이 확장됩니다.

셋째, **부분 인덱스(Partial Index)와 고아 잠금 회수(Stale Lock Recovery)**입니다. 아웃박스 테이블은 시간이 지나면서 `delivered` 및 `dead` 이력이 누적되어 수백만 행으로 커집니다. 전체 테이블 인덱스를 타면 매 폴링마다 종료된 행까지 스캔 비용이 증가합니다. `WHERE status = 'pending'` 조건을 단 부분 인덱스 `idx_outbox_pending`을 두면 인덱스 크기가 현재 대기 중인 소수의 이벤트 수에만 비례합니다. 또한 워커가 행을 `processing`으로 바꾼 뒤 커밋은 끝냈으나 HTTP 발송 도중 `OOMKilled`나 `SIGKILL`로 죽으면 행이 영원히 `processing` 상태로 고착됩니다. 이를 풀려면 주기적으로 `locked_at < now - lease_timeout` 조건을 검사해 `pending`으로 되돌리는 Reaper가 필요하며, 이 조회 역시 `WHERE status = 'processing'` 부분 인덱스 `idx_outbox_processing` 위에서 O(현재 처리 중 행 수) 비용으로 수행됩니다.

### 1.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**기각한 대안과 트레이드오프**

- **`SELECT` 후 개별 `UPDATE` 2-왕복 패턴 기각:** 애플리케이션이 `SELECT ... FOR UPDATE SKIP LOCKED`로 ID 목록을 먼저 받아온 뒤 별도 쿼리로 `UPDATE outbox_events SET status = 'processing'`을 호출하면 네트워크 왕복이 2회 발생하고, 만약 애플리케이션이 트랜잭션을 묶지 않고 `SELECT`를 끝내면 그 틈에 다른 워커가 같은 행을 집어 갑니다. `pgrelay`는 `WITH candidates AS (... FOR UPDATE SKIP LOCKED) UPDATE ... FROM candidates ... RETURNING` 단일 CTE 문장으로 선점과 상태 전이, `attempts` 증가를 한 번의 DB 왕복으로 원자적 결합했습니다.
- **인메모리 분산 락(Redis `SET NX EX`) 기반 워커 조율 기각:** 아웃박스 행의 진실 원천이 PostgreSQL에 있는데 잠금만 외부 Redis에 두면, 네트워크 분할이나 Redis 장애 시 두 저장소 간 상태 불일치가 발생하고 GC 정지·리스 만료 시 펜싱 토큰 검증이 추가로 필요합니다([분산 락의 착각](../cs/systems/04-distributed-and-verification.md#distributed-lock-fallacy-and-fencing-token)). PostgreSQL 행 잠금과 `locked_at` 타임스탬프로 선점과 리스를 DB 단일 진실 원천에 통합했습니다.
- **외부 프레임워크 기반 ORM(GORM/Ent) 기각:** ORM의 추상화 계층은 `WITH candidates AS (...)` CTE와 `FOR UPDATE SKIP LOCKED ... UPDATE ... RETURNING` 조합을 생성할 때 드라이버별 편차나 별도 훅 우회를 요구합니다. Go 표준 `database/sql`과 원시 SQL을 직접 제어해 실행 계획과 락 범위를 명확히 고정했습니다.

**실제 저장소 경계 코드**

스키마(`migrations/001_outbox_schema.sql`)는 대기 큐 스캔용 `idx_outbox_pending`과 고아 잠금 회수용 `idx_outbox_processing` 두 부분 인덱스를 분리해 정의합니다.

```sql
-- migrations/001_outbox_schema.sql
CREATE TABLE IF NOT EXISTS outbox_events (
    id VARCHAR(64) PRIMARY KEY,
    topic VARCHAR(255) NOT NULL,
    endpoint TEXT NOT NULL,
    payload JSONB NOT NULL,
    headers JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    attempts INT NOT NULL DEFAULT 0,
    max_attempts INT NOT NULL DEFAULT 5,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    locked_at TIMESTAMPTZ,
    locked_by VARCHAR(128),
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    delivered_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_outbox_pending
ON outbox_events (next_attempt_at, id)
WHERE status = 'pending';

CREATE INDEX IF NOT EXISTS idx_outbox_processing
ON outbox_events (locked_at)
WHERE status = 'processing';
```

저장소 계약(`pkg/relay/store.go`)의 `DBTx` 인터페이스는 `*sql.Tx`와 `*sql.DB` 모두의 메서드 집합과 정확히 일치하므로, 호스트 애플리케이션은 별도 어댑터 없이 기존 트랜잭션 객체를 `EnqueueTx`에 그대로 넘길 수 있습니다([Go `database/sql`과 `DBTx`](../languages/go.md#database-sql-rows-close-err-and-tx)).

```go
// pkg/relay/store.go
type DBTx interface {
	ExecContext(ctx context.Context, query string, args ...any) (sql.Result, error)
	QueryRowContext(ctx context.Context, query string, args ...any) *sql.Row
	QueryContext(ctx context.Context, query string, args ...any) (*sql.Rows, error)
}
```

`PGStore.EnqueueTx`와 `PGStore.ClaimBatch`(`pkg/relay/pgstore.go`)는 각각 이벤트 검증 후 호스트 트랜잭션 내 삽입과 단일 CTE `FOR UPDATE SKIP LOCKED` 배치 선점을 수행합니다. `ClaimBatch`는 `defer rows.Close()`와 루프 종료 후 `rows.Err()` 검사를 모두 수행해 커넥션 누수와 부분 스캔 오류 은닉을 방지합니다.

```go
// pkg/relay/pgstore.go
func (s *PGStore) EnqueueTx(ctx context.Context, tx DBTx, event *Event) error {
	if tx == nil {
		return ErrTxRequired
	}
	if err := event.Validate(); err != nil {
		return fmt.Errorf("pgstore: validate event: %w", err)
	}

	headersJSON, err := json.Marshal(event.Headers)
	if err != nil {
		return fmt.Errorf("pgstore: marshal headers: %w", err)
	}

	query := `
		INSERT INTO outbox_events (
			id, topic, endpoint, payload, headers, status,
			attempts, max_attempts, next_attempt_at, created_at
		) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
	`
	_, err = tx.ExecContext(
		ctx,
		query,
		event.ID,
		event.Topic,
		event.Endpoint,
		[]byte(event.Payload),
		headersJSON,
		string(event.Status),
		event.Attempts,
		event.MaxAttempts,
		event.NextAttemptAt,
		event.CreatedAt,
	)
	if err != nil {
		return fmt.Errorf("pgstore: insert event: %w", err)
	}
	return nil
}

func (s *PGStore) ClaimBatch(ctx context.Context, workerID string, batchSize int) ([]*Event, error) {
	if s.db == nil {
		return nil, errors.New("pgstore: database connection is nil")
	}
	if batchSize <= 0 {
		batchSize = 10
	}
	now := time.Now()

	query := `
		WITH candidates AS (
			SELECT id
			FROM outbox_events
			WHERE status = 'pending' AND next_attempt_at <= $1
			ORDER BY next_attempt_at ASC, id ASC
			LIMIT $2
			FOR UPDATE SKIP LOCKED
		)
		UPDATE outbox_events e
		SET status = 'processing',
			locked_at = $3,
			locked_by = $4,
			attempts = e.attempts + 1
		FROM candidates c
		WHERE e.id = c.id
		RETURNING e.id, e.topic, e.endpoint, e.payload, e.headers, e.status,
		          e.attempts, e.max_attempts, e.next_attempt_at, e.locked_at,
		          e.locked_by, e.last_error, e.created_at, e.delivered_at
	`

	rows, err := s.db.QueryContext(ctx, query, now, batchSize, now, workerID)
	if err != nil {
		return nil, fmt.Errorf("pgstore: claim batch query: %w", err)
	}
	defer rows.Close()

	var events []*Event
	for rows.Next() {
		var (
			e           Event
			payloadRaw  []byte
			headersRaw  []byte
			statusStr   string
			lockedAt    sql.NullTime
			deliveredAt sql.NullTime
			lastError   sql.NullString
		)

		err := rows.Scan(
			&e.ID,
			&e.Topic,
			&e.Endpoint,
			&payloadRaw,
			&headersRaw,
			&statusStr,
			&e.Attempts,
			&e.MaxAttempts,
			&e.NextAttemptAt,
			&lockedAt,
			&e.LockedBy,
			&lastError,
			&e.CreatedAt,
			&deliveredAt,
		)
		if err != nil {
			return nil, fmt.Errorf("pgstore: scan claimed row: %w", err)
		}

		e.Payload = json.RawMessage(payloadRaw)
		e.Status = Status(statusStr)
		if len(headersRaw) > 0 {
			_ = json.Unmarshal(headersRaw, &e.Headers)
		}
		if lockedAt.Valid {
			e.LockedAt = &lockedAt.Time
		}
		if deliveredAt.Valid {
			e.DeliveredAt = &deliveredAt.Time
		}
		if lastError.Valid {
			e.LastError = lastError.String
		}

		events = append(events, &e)
	}

	if err := rows.Err(); err != nil {
		return nil, fmt.Errorf("pgstore: rows iteration: %w", err)
	}
	return events, nil
}
```

고아 잠금 회수(`PGStore.ReclaimStale` 및 `Engine.runReaper`)는 주기적으로 임차 만료 임계치(`time.Now().Add(-leaseTimeout)`) 이전의 `processing` 행을 `pending`으로 되돌리고, 회수 건수가 1건 이상이면 즉시 `Notifier.Notify`를 호출해 폴링 루프가 폴백 주기를 기다리지 않고 재처리하도록 깨웁니다.

```go
// pkg/relay/pgstore.go
func (s *PGStore) ReclaimStale(ctx context.Context, leaseTimeout time.Duration) (int64, error) {
	if s.db == nil {
		return 0, errors.New("pgstore: database connection is nil")
	}
	staleThreshold := time.Now().Add(-leaseTimeout)
	query := `
		UPDATE outbox_events
		SET status = 'pending',
			locked_at = NULL,
			locked_by = NULL
		WHERE status = 'processing' AND locked_at < $1
	`
	res, err := s.db.ExecContext(ctx, query, staleThreshold)
	if err != nil {
		return 0, fmt.Errorf("pgstore: reclaim stale: %w", err)
	}
	return res.RowsAffected()
}
```

```go
// pkg/relay/engine.go
func (e *Engine) runReaper() {
	defer e.wg.Done()

	ticker := time.NewTicker(e.config.ReapInterval)
	defer ticker.Stop()

	for {
		select {
		case <-e.ctx.Done():
			return
		case <-ticker.C:
			reapCtx, cancel := context.WithTimeout(e.ctx, 10*time.Second)
			reclaimed, err := e.config.Store.ReclaimStale(reapCtx, e.config.LeaseTimeout)
			cancel()
			if err == nil && reclaimed > 0 {
				atomic.AddUint64(&e.metrics.ReclaimedTotal, uint64(reclaimed))
				if e.config.Notifier != nil {
					_ = e.config.Notifier.Notify(e.ctx)
				}
			}
		}
	}
}
```

참고로 PostgreSQL 인스턴스 없이 단위·경합 테스트와 데모 모드를 구동하는 `MemStore`(`pkg/relay/memstore.go`)는 `MemTx.staged` 버퍼로 커밋 전 격리와 롤백 폐기를 재현하고, `ClaimBatch` 안에서 `slices.SortFunc`로 `(NextAttemptAt ASC, ID ASC)` 정렬 후 상태 전이를 뮤텍스로 직렬화하며 `cloneEvent`(`bytes.Clone`, `maps.Clone`)로 호출자 변이에 의한 내부 상태 오염을 막습니다.

### 1.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지나 PostgreSQL 없이 Go 1.26 표준 라이브러리만으로 트랜잭션 롤백 격리, 8개 동시 워커의 60건 무중복 선점(`SKIP LOCKED` 시뮬레이션), 그리고 `worker-crash`가 선점 후 종료한 고아 잠금 1건을 `ReclaimStale`이 30초 리스 만료 후 회수하여 총 60건이 중복 없이 전달되는 불변식을 검증합니다.

```go
package main

import (
	"cmp"
	"context"
	"errors"
	"fmt"
	"slices"
	"sync"
	"sync/atomic"
	"time"
)

type Status string

const (
	StatusPending    Status = "pending"
	StatusProcessing Status = "processing"
	StatusDelivered  Status = "delivered"
)

type Event struct {
	ID            string
	Topic         string
	Status        Status
	Attempts      int
	NextAttemptAt time.Time
	LockedAt      *time.Time
	LockedBy      string
}

type OutboxStore struct {
	mu     sync.Mutex
	events map[string]*Event
}

type OutboxTx struct {
	store      *OutboxStore
	staged     []*Event
	committed  bool
	rolledBack bool
}

func NewOutboxStore() *OutboxStore {
	return &OutboxStore{events: make(map[string]*Event)}
}

func (s *OutboxStore) BeginTx() *OutboxTx {
	return &OutboxTx{store: s}
}

func (tx *OutboxTx) Enqueue(ev *Event) error {
	if tx.committed || tx.rolledBack {
		return errors.New("tx already finalized")
	}
	cp := *ev
	cp.Status = StatusPending
	if cp.NextAttemptAt.IsZero() {
		cp.NextAttemptAt = time.Now()
	}
	tx.staged = append(tx.staged, &cp)
	return nil
}

func (tx *OutboxTx) Commit() error {
	if tx.committed || tx.rolledBack {
		return errors.New("tx already finalized")
	}
	tx.committed = true
	tx.store.mu.Lock()
	defer tx.store.mu.Unlock()
	for _, ev := range tx.staged {
		cp := *ev
		tx.store.events[cp.ID] = &cp
	}
	tx.staged = nil
	return nil
}

func (tx *OutboxTx) Rollback() error {
	if tx.committed || tx.rolledBack {
		return errors.New("tx already finalized")
	}
	tx.rolledBack = true
	tx.staged = nil
	return nil
}

func (s *OutboxStore) ClaimBatch(workerID string, batchSize int, now time.Time) []*Event {
	s.mu.Lock()
	defer s.mu.Unlock()

	var candidates []*Event
	for _, ev := range s.events {
		if ev.Status == StatusPending && !ev.NextAttemptAt.After(now) {
			candidates = append(candidates, ev)
		}
	}

	slices.SortFunc(candidates, func(a, b *Event) int {
		if c := a.NextAttemptAt.Compare(b.NextAttemptAt); c != 0 {
			return c
		}
		return cmp.Compare(a.ID, b.ID)
	})

	if len(candidates) > batchSize {
		candidates = candidates[:batchSize]
	}

	claimed := make([]*Event, 0, len(candidates))
	for _, ev := range candidates {
		ev.Status = StatusProcessing
		t := now
		ev.LockedAt = &t
		ev.LockedBy = workerID
		ev.Attempts++
		cp := *ev
		claimed = append(claimed, &cp)
	}
	return claimed
}

func (s *OutboxStore) MarkDelivered(eventID, workerID string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	ev, ok := s.events[eventID]
	if !ok || ev.Status != StatusProcessing || ev.LockedBy != workerID {
		return false
	}
	ev.Status = StatusDelivered
	ev.LockedAt = nil
	ev.LockedBy = ""
	return true
}

func (s *OutboxStore) ReclaimStale(leaseTimeout time.Duration, now time.Time) int {
	s.mu.Lock()
	defer s.mu.Unlock()
	reclaimed := 0
	for _, ev := range s.events {
		if ev.Status == StatusProcessing && ev.LockedAt != nil && now.Sub(*ev.LockedAt) >= leaseTimeout {
			ev.Status = StatusPending
			ev.LockedAt = nil
			ev.LockedBy = ""
			reclaimed++
		}
	}
	return reclaimed
}

func main() {
	store := NewOutboxStore()
	base := time.Now()

	// 1. 롤백 트랜잭션의 이벤트는 아웃박스에 남지 않아야 합니다.
	txRollback := store.BeginTx()
	if err := txRollback.Enqueue(&Event{ID: "evt_rolled_back", Topic: "order.void", NextAttemptAt: base}); err != nil {
		panic(err)
	}
	if err := txRollback.Rollback(); err != nil {
		panic(err)
	}
	if got := store.ClaimBatch("probe", 10, base); len(got) != 0 {
		panic(fmt.Sprintf("롤백된 이벤트가 선점되었습니다: %d", len(got)))
	}

	// 2. 커밋된 60건의 이벤트를 8개 워커가 SKIP LOCKED 시뮬레이션으로 경합 없이 선점합니다.
	const total = 60
	txCommit := store.BeginTx()
	for i := 0; i < total; i++ {
		if err := txCommit.Enqueue(&Event{
			ID:            fmt.Sprintf("evt_%03d", i),
			Topic:         "order.paid",
			NextAttemptAt: base,
		}); err != nil {
			panic(err)
		}
	}
	if err := txCommit.Commit(); err != nil {
		panic(err)
	}

	// 첫 1건은 worker-crash가 선점한 뒤 완료 보고 없이 중단(고아 락)되었다고 가정합니다.
	crashedBatch := store.ClaimBatch("worker-crash", 1, base)
	if len(crashedBatch) != 1 || crashedBatch[0].ID != "evt_000" {
		panic("초기 고아 락 시뮬레이션 선점 실패")
	}

	var mu sync.Mutex
	deliveredBy := make(map[string]string)
	var dupCount atomic.Int64

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	var wg sync.WaitGroup
	for w := 0; w < 8; w++ {
		wg.Add(1)
		wid := fmt.Sprintf("worker-%d", w)
		go func() {
			defer wg.Done()
			for {
				select {
				case <-ctx.Done():
					return
				default:
				}
				batch := store.ClaimBatch(wid, 4, time.Now())
				if len(batch) == 0 {
					time.Sleep(5 * time.Millisecond)
					continue
				}
				for _, ev := range batch {
					if store.MarkDelivered(ev.ID, wid) {
						mu.Lock()
						if prev, exists := deliveredBy[ev.ID]; exists {
							dupCount.Add(1)
							panic(fmt.Sprintf("중복 전달 발생: %s (%s vs %s)", ev.ID, prev, wid))
						}
						deliveredBy[ev.ID] = wid
						mu.Unlock()
					}
				}
			}
		}()
	}

	// 정상 워커들이 evt_000 외 59건을 모두 전달 완료할 때까지 대기합니다.
	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		mu.Lock()
		n := len(deliveredBy)
		mu.Unlock()
		if n == total-1 {
			break
		}
		time.Sleep(5 * time.Millisecond)
	}

	// 리스 만료 전에는 고아 락이 회수되지 않아야 합니다.
	if r := store.ReclaimStale(30*time.Second, base.Add(10*time.Second)); r != 0 {
		panic(fmt.Sprintf("만료 전 회수 오작동: %d", r))
	}
	// 리스(30초) 경과 후 Reaper가 evt_000의 잠금을 회수해 pending으로 되돌립니다.
	if r := store.ReclaimStale(30*time.Second, base.Add(31*time.Second)); r != 1 {
		panic(fmt.Sprintf("만료 후 회수 건수 불일치: %d", r))
	}

	// 회수된 evt_000까지 전달 완료되기를 대기합니다.
	deadline2 := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline2) {
		mu.Lock()
		n := len(deliveredBy)
		mu.Unlock()
		if n == total {
			break
		}
		time.Sleep(5 * time.Millisecond)
	}
	cancel()
	wg.Wait()

	if dupCount.Load() != 0 || len(deliveredBy) != total {
		panic(fmt.Sprintf("최종 전달 불변식 실패: dup=%d, delivered=%d", dupCount.Load(), len(deliveredBy)))
	}
	if store.events["evt_000"].Attempts != 2 {
		panic(fmt.Sprintf("고아 회수 후 재시도 횟수 불일치: got=%d", store.events["evt_000"].Attempts))
	}
	fmt.Printf("ch1 verify ok: rolled_back=0, delivered=%d, duplicates=%d, reclaimed_attempts=%d\n",
		len(deliveredBy), dupCount.Load(), store.events["evt_000"].Attempts)
}
```

### 1.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> * **Q. `LeaseTimeout`(기본 30초)보다 웹훅 HTTP 응답이 오래 걸리면 정상 워커의 작업을 Reaper가 빼앗지 않습니까?**
>   **A.** `Engine.processEvent`(`pkg/relay/engine.go`)는 개별 HTTP 전달에 `15*time.Second` 타임아웃(`context.WithTimeout`)을 강제합니다. 임차 만료 시간(`30s`)이 단건 전달 타임아웃(`15s`)의 2배로 설정되어 있으므로, 정상 실행 중인 워커가 만료 시간 전에 `MarkDelivered` 또는 `MarkFailed`를 마칩니다. 만약 사용자가 `LeaseTimeout`을 `15s` 이하로 낮추거나 DB 커밋이 장시간 지연되는 예외 상황에서는 Reaper가 회수해 중복 발송이 발생할 수 있으므로, `LeaseTimeout > HTTPTimeout` 불변식과 수신 측 멱등 키(`X-PGRelay-Event-ID`)를 함께 둡니다.
> * **Q. 왜 `PGStore.ClaimBatch`와 `PGStore.ReclaimStale`이 PostgreSQL `NOW()` 대신 Go 애플리케이션의 `time.Now()`를 바인딩합니까?**
>   **A.** `PGStore`는 Go 프로세스 시각(`$1`, `$3`)을 파라미터로 전달합니다. 다중 `pgrelay` 노드를 띄우는 환경에서 각 호스트의 NTP 시계가 수 초 이상 어긋나면 한 노드가 잡은 `locked_at`을 다른 노드의 `ReclaimStale`이 조기에 회수하거나 `next_attempt_at` 판정이 흔들릴 수 있습니다. 다중 호스트 분산 배포 시에는 호스트 시계 동기화(chrony/NTP)를 유지하거나 SQL 내부 기준 시각을 DB 서버 `NOW()`로 통일하는 편이 안전합니다.
> * **Q. `delivered`와 `dead` 행이 무한히 쌓이면 `outbox_events` 테이블 자체 용량이 커지지 않습니까?**
>   **A.** 두 부분 인덱스(`idx_outbox_pending`, `idx_outbox_processing`)는 `status` 조건으로 인해 완료/사망 행을 인덱스에 남기지 않아 폴링·리퍼 성능을 일정하게 유지합니다. 다만 힙 테이블 자체 디스크 용량과 Autovacuum 비용을 줄이려면 운영 배치로 `delivered_at < NOW() - INTERVAL '7 days'` 행을 아카이브하거나 삭제하는 보존 정책을 별도로 두어야 합니다.

**운영 한계:**
- `Engine.EnqueueTx`는 `Store.EnqueueTx`가 성공하자마자 `Notifier.Notify`를 호출합니다. 호스트 트랜잭션이 커밋되기 직전에 알림이 먼저 도착하면 `pollLoop`의 즉시 폴링은 커밋 전 스냅샷 때문에 빈 배치를 반환하며, 실제 커밋 직후에는 다음 이벤트 알림이나 폴백 폴링 주기(`PollInterval`, 기본 500ms) 내에 처리됩니다.
- `PGStore`는 전달 완료 확인 시 `WHERE id = $2`로 갱신(`MarkDelivered`)하며 `locked_by = $3` 펜싱 조건을 추가로 걸지 않습니다. 따라서 `LeaseTimeout`을 초과해 Reaper가 회수하고 다른 워커가 이미 재선점한 극단적 지연 상황에서는 이전 워커의 늦은 `MarkDelivered`가 상태를 덮어쓸 수 있으므로, `LeaseTimeout`을 HTTP 타임아웃 대비 넉넉하게 잡는 설정 규율이 필요합니다.

---

<a id="ch2-hybrid-notifier-backoff-and-dlq"></a>
## 2장. 하이브리드 깨움 대기기, Full Jitter 지수 백오프와 DLQ 격리

### 2.1 문제 정의와 기저 런타임·시스템 원리

아웃박스 소비 계층이 풀어야 하는 두 번째 축은 **유휴 구간의 폴링 지연과 DB 부하 간의 딜레마**, 그리고 **수신처 장애 시 재시도 폭풍(Retry Storm)과 헤드오브라인 고착**입니다.

단순 고정 주기 폴링(`time.Ticker`)만 쓰면 두 가지가 충돌합니다. 폴링 주기를 `50ms`로 짧게 잡으면 트래픽이 없는 새벽 시간에도 워커 노드들이 매초 수십 번씩 불필요한 `ClaimBatch` 쿼리를 DB에 날립니다. 반대로 폴링 주기를 `5s`로 늘리면 평시 웹훅 전달의 종단 지연(`p50`/`p99`)이 수 초로 늘어납니다. 이를 해결하는 표준 모델은 이벤트 적재 시 푸시 신호(`LISTEN/NOTIFY` 또는 프로세스 내 채널 신호)로 대기 루프를 즉시 깨우되, 신호 유실(커넥션 끊김, 백그라운드 `ReclaimStale`, 외부 서비스 직접 적재)에 대비해 저빈도 폴백 타이머를 `select`로 결합하는 **하이브리드 대기기(Hybrid Notifier)**입니다.

한편 외부 웹훅 수신 서버가 과부하나 장애(`429 Too Many Requests`, `5xx`, 네트워크 타임아웃)를 겪을 때 모든 실패 이벤트를 고정 간격이나 동일 지수 주기로 재시도하면, 복구 시점에 수천 건의 재시도가 같은 밀리초에 몰려 수신 서버를 다시 쓰러뜨리는 **Thundering Herd(뇌우 효과)**가 발생합니다([재시도 폭풍과 Full Jitter](../cs/systems/04-distributed-and-verification.md#retry-storm-jitter-and-deadline-budget)). 또한 `400 Bad Request` 같은 영구 오류나 장기 다운 엔드포인트 이벤트를 무한 재시도하면 워커 슬롯과 `idx_outbox_pending`이 소진되므로, 지터가 결합된 지수 백오프와 **최대 시도 횟수(`max_attempts`) 기반 `dead`(DLQ) 상태 격리**가 필수입니다.

### 2.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**기각한 대안과 트레이드오프**

- **순수 `LISTEN/NOTIFY` 단독 의존 기각:** PostgreSQL `LISTEN/NOTIFY`는 비영속(At-most-once) 인메모리 브로드캐스트입니다. 네트워크 순단, 커넥션 재연결 공백, 혹은 `pgrelay`와 무관한 다른 서비스가 DB에 직접 `INSERT`한 경우에는 알림이 유실되어 이벤트가 무기한 방치될 수 있습니다. `BroadcastNotifier.Wait`는 푸시 채널(`n.ch`)과 폴백 타이머(`ticker.C`)를 단일 `select`로 결합해 지연 단축과 최종 수렴(Eventual Convergence)을 동시에 보장합니다.
- **고정 간격 및 무지터 지수 백오프 기각:** 무작위 분산이 없는 지수 백오프(1s, 2s, 4s, 8s...)는 장애 시점에 동시에 실패한 수백 건의 이벤트가 다음 시도 창구에도 동기화되어 함께 몰리는 공진 현상을 막지 못합니다. `BackoffPolicy`는 지수 증가에 무작위 지터(`Jitter: true`)를 결합하고 상한(`MaxDelay: 60s`)으로 캡을 씌웁니다.
- **무한 재시도 또는 실패 즉시 삭제 기각:** 실패 이벤트를 무한정 `pending`에 두면 죽은 엔드포인트 하나가 전체 큐를 점유하며, 반대로 실패 즉시 `DELETE`하면 원인 감사와 수동 재처리가 불가능합니다. `attempts >= max_attempts` 도달 시 `status = 'dead'`로 격리하고 `last_error`에 원인을 보존합니다.

**실제 저장소 경계 코드**

`pkg/relay/notifier.go`는 `Notifier` 인터페이스, 인메모리 1-버퍼 채널 + 폴백 타이머 구현체인 `BroadcastNotifier`, 그리고 PostgreSQL 채널명 및 SQL 헬퍼(`NotifySQL`, `ListenSQL`)를 정의합니다. `Notify`는 길이 1 버퍼 채널에 논블로킹 `select { case n.ch <- struct{}{}: default: }`로 신호를 싣기 때문에, 이미 대기 중인 깨움 신호가 있을 때 `Enqueue` 고루틴이 절대 블로킹되지 않습니다. 또한 `NewEngine`은 별도 `Notifier`가 주입되지 않으면 `NewBroadcastNotifier(cfg.PollInterval)`를 기본 연결합니다(`database/sql` 표준 인터페이스만으로는 비동기 `pg_notify` 푸시를 직접 수신할 수 없기 때문에 드라이버 독립 경로로 `BroadcastNotifier`를 기본값으로 두고 `PGNotifierSQL` 헬퍼를 제공합니다).

```go
// pkg/relay/notifier.go
type Notifier interface {
	Wait(ctx context.Context) <-chan struct{}
	Notify(ctx context.Context) error
	Close() error
}

type BroadcastNotifier struct {
	mu       sync.Mutex
	ch       chan struct{}
	interval time.Duration
	closed   bool
}

func (n *BroadcastNotifier) Notify(ctx context.Context) error {
	n.mu.Lock()
	defer n.mu.Unlock()
	if n.closed {
		return nil
	}

	select {
	case n.ch <- struct{}{}:
	default:
		// Notification already pending; avoid blocking
	}
	return nil
}

func (n *BroadcastNotifier) Wait(ctx context.Context) <-chan struct{} {
	out := make(chan struct{}, 1)

	go func() {
		ticker := time.NewTicker(n.interval)
		defer ticker.Stop()

		select {
		case <-ctx.Done():
			return
		case <-n.ch:
			select {
			case out <- struct{}{}:
			default:
			}
		case <-ticker.C:
			select {
			case out <- struct{}{}:
			default:
			}
		}
	}()

	return out
}
```

`Engine.pollLoop`(`pkg/relay/engine.go`)는 배치를 가득 채워(`len(events) == BatchSize`) 선점했을 때는 대기 없이 즉시 다음 `ClaimBatch`로 루프를 이어가 백로그를 빠르게 비우고, 빈 배치나 부분 배치(`len(events) < BatchSize`)일 때만 `Notifier.Wait(e.ctx)`에 들어가 유휴 DB 쿼리를 줄입니다.

```go
// pkg/relay/engine.go
func (e *Engine) pollLoop() {
	defer e.wg.Done()

	for {
		select {
		case <-e.ctx.Done():
			return
		default:
		}

		events, err := e.config.Store.ClaimBatch(e.ctx, e.config.WorkerID, e.config.BatchSize)
		if err != nil {
			if errors.Is(err, context.Canceled) {
				return
			}
			select {
			case <-e.ctx.Done():
				return
			case <-time.After(100 * time.Millisecond):
			}
			continue
		}

		if len(events) == 0 {
			select {
			case <-e.ctx.Done():
				return
			case <-e.config.Notifier.Wait(e.ctx):
			}
			continue
		}

		for _, ev := range events {
			select {
			case <-e.ctx.Done():
				return
			case e.jobs <- ev:
			}
		}

		if len(events) < e.config.BatchSize {
			select {
			case <-e.ctx.Done():
				return
			case <-e.config.Notifier.Wait(e.ctx):
			}
		}
	}
}
```

`pkg/relay/backoff.go`의 `BackoffPolicy.Compute`는 `cenkalti/backoff/v4`의 `ExponentialBackOff`를 래핑해 시도 횟수(`attempt`, 1-based)에 따른 지연을 계산합니다. 여기서 실제 코드를 정확히 짚어야 하는 세부사항이 하나 있습니다. 주석과 정책 구조체는 Full Jitter 지수 백오프를 표방하지만, `backoff.NewExponentialBackOff()`의 기본 `RandomizationFactor`는 `0.5`(계산 구간 `[0.5 * interval, 1.5 * interval]`)이며 `p.Jitter == true`일 때 `RandomizationFactor = 1.0`으로 명시적 덮어쓰기를 하지 않아 실제로는 **±50% 대칭 지터(Symmetric Jitter)**가 적용되고, `p.Jitter == false`일 때만 `RandomizationFactor = 0`으로 결정론적 지수 지연이 됩니다.

```go
// pkg/relay/backoff.go
type BackoffPolicy struct {
	BaseDelay time.Duration
	MaxDelay  time.Duration
	Factor    float64
	Jitter    bool
}

func DefaultBackoffPolicy() BackoffPolicy {
	return BackoffPolicy{
		BaseDelay: 1 * time.Second,
		MaxDelay:  60 * time.Second,
		Factor:    2.0,
		Jitter:    true,
	}
}

func (p *BackoffPolicy) Compute(attempt int) time.Duration {
	if attempt <= 0 {
		attempt = 1
	}

	b := backoff.NewExponentialBackOff()
	if p.BaseDelay > 0 {
		b.InitialInterval = p.BaseDelay
	} else {
		b.InitialInterval = 100 * time.Millisecond
	}

	if p.Factor >= 1.0 {
		b.Multiplier = p.Factor
	} else {
		b.Multiplier = 2.0
	}

	if p.MaxDelay > 0 {
		b.MaxInterval = p.MaxDelay
	} else {
		b.MaxInterval = 60 * time.Second
	}

	b.MaxElapsedTime = 0
	if !p.Jitter {
		b.RandomizationFactor = 0
	}
	b.Reset()

	for i := 1; i < attempt; i++ {
		b.NextBackOff()
	}
	return b.NextBackOff()
}
```

전달 실패 처리(`Engine.processEvent` 및 `PGStore.MarkFailed`)는 재시도 가능 여부(`CheckRetryable`)와 `ev.Attempts >= ev.MaxAttempts`를 확인한 뒤 저장소에 상태를 기록합니다. `PGStore.MarkFailed`는 단일 `UPDATE ... RETURNING status` SQL 안에서 `CASE WHEN attempts >= max_attempts THEN 'dead' ELSE 'pending' END`로 전이를 원자적으로 결정합니다.

```go
// pkg/relay/engine.go
func (e *Engine) processEvent(ev *Event) {
	deliveryCtx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()

	err := e.config.Dispatcher.Dispatch(deliveryCtx, ev)
	if err == nil {
		if markErr := e.config.Store.MarkDelivered(deliveryCtx, ev.ID); markErr == nil {
			atomic.AddUint64(&e.metrics.DeliveredTotal, 1)
		}
		return
	}

	isRetryable := CheckRetryable(err)
	if !isRetryable || ev.Attempts >= ev.MaxAttempts {
		status, _ := e.config.Store.MarkFailed(deliveryCtx, ev.ID, time.Now(), err.Error())
		if status == StatusDead {
			atomic.AddUint64(&e.metrics.DeadTotal, 1)
		} else {
			atomic.AddUint64(&e.metrics.RetriedTotal, 1)
		}
		return
	}

	backoffDuration := e.config.Backoff.Compute(ev.Attempts)
	nextAttempt := time.Now().Add(backoffDuration)

	status, _ := e.config.Store.MarkFailed(deliveryCtx, ev.ID, nextAttempt, err.Error())
	if status == StatusDead {
		atomic.AddUint64(&e.metrics.DeadTotal, 1)
	} else {
		atomic.AddUint64(&e.metrics.RetriedTotal, 1)
	}
}
```

```go
// pkg/relay/pgstore.go
func (s *PGStore) MarkFailed(ctx context.Context, eventID string, nextAttempt time.Time, errText string) (Status, error) {
	if s.db == nil {
		return "", errors.New("pgstore: database connection is nil")
	}
	query := `
		UPDATE outbox_events
		SET status = CASE WHEN attempts >= max_attempts THEN 'dead' ELSE 'pending' END,
			next_attempt_at = $1,
			last_error = $2,
			locked_at = NULL,
			locked_by = NULL
		WHERE id = $3
		RETURNING status
	`
	var newStatus string
	err := s.db.QueryRowContext(ctx, query, nextAttempt, errText, eventID).Scan(&newStatus)
	if err != nil {
		if errors.Is(err, sql.ErrNoRows) {
			return "", ErrEventNotFound
		}
		return "", fmt.Errorf("pgstore: mark failed: %w", err)
	}
	return Status(newStatus), nil
}
```

### 2.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지(`cenkalti/backoff/v4`) 없이 Go 1.26 표준 라이브러리만으로 하이브리드 대기기(푸시 즉시 깨움 + 알림 유실 시 폴백 타이머 수렴), `[0, min(MaxDelay, BaseDelay * Factor^(attempt-1))]` Full Jitter 경계 불변식, 그리고 최대 시도 횟수(`MaxAttempts=5`) 도달 시 `dead`(DLQ) 상태 전이를 검증합니다.

```go
package main

import (
	"context"
	"fmt"
	"math"
	"math/rand/v2"
	"sync"
	"time"
)

type HybridNotifier struct {
	mu       sync.Mutex
	ch       chan struct{}
	interval time.Duration
	closed   bool
}

func NewHybridNotifier(fallbackInterval time.Duration) *HybridNotifier {
	return &HybridNotifier{
		ch:       make(chan struct{}, 1),
		interval: fallbackInterval,
	}
}

func (n *HybridNotifier) Notify() {
	n.mu.Lock()
	defer n.mu.Unlock()
	if n.closed {
		return
	}
	select {
	case n.ch <- struct{}{}:
	default:
	}
}

func (n *HybridNotifier) Wait(ctx context.Context) <-chan struct{} {
	out := make(chan struct{}, 1)
	go func() {
		ticker := time.NewTicker(n.interval)
		defer ticker.Stop()
		select {
		case <-ctx.Done():
			return
		case <-n.ch:
			select {
			case out <- struct{}{}:
			default:
			}
		case <-ticker.C:
			select {
			case out <- struct{}{}:
			default:
			}
		}
	}()
	return out
}

func (n *HybridNotifier) Close() {
	n.mu.Lock()
	defer n.mu.Unlock()
	if !n.closed {
		n.closed = true
		close(n.ch)
	}
}

type FullJitterPolicy struct {
	BaseDelay time.Duration
	MaxDelay  time.Duration
	Factor    float64
	Jitter    bool
	rng       *rand.Rand
}

func (p *FullJitterPolicy) Compute(attempt int) time.Duration {
	if attempt <= 0 {
		attempt = 1
	}
	exp := float64(p.BaseDelay) * math.Pow(p.Factor, float64(attempt-1))
	capped := math.Min(exp, float64(p.MaxDelay))
	if !p.Jitter {
		return time.Duration(capped)
	}
	// AWS Full Jitter: [0, min(MaxDelay, BaseDelay * Factor^(attempt-1))]
	if capped <= 0 {
		return 0
	}
	return time.Duration(p.rng.Int64N(int64(capped) + 1))
}

type DeliveryStatus string

const (
	Pending DeliveryStatus = "pending"
	Dead    DeliveryStatus = "dead"
)

type RetryRecord struct {
	ID          string
	Attempts    int
	MaxAttempts int
	Status      DeliveryStatus
	NextAttempt time.Time
}

func main() {
	// 1. 알림 유실 상황에서도 폴백 타이머로 수렴하는지 검증합니다.
	notifier := NewHybridNotifier(25 * time.Millisecond)
	defer notifier.Close()

	// 푸시 신호 경로: Notify 호출 시 폴백 주기(25ms)보다 훨씬 빠르게 깨어납니다.
	notifier.Notify()
	pushStart := time.Now()
	<-notifier.Wait(context.Background())
	pushElapsed := time.Since(pushStart)
	if pushElapsed >= 20*time.Millisecond {
		panic(fmt.Sprintf("푸시 깨움 지연 초과: %v", pushElapsed))
	}

	// 알림 유실 경로: Notify를 호출하지 않아도 폴백 폴링 주기에 수렴합니다.
	ctx, cancel := context.WithTimeout(context.Background(), 200*time.Millisecond)
	defer cancel()
	fallbackStart := time.Now()
	select {
	case <-notifier.Wait(ctx):
		if elapsed := time.Since(fallbackStart); elapsed < 15*time.Millisecond {
			panic(fmt.Sprintf("폴백 타이머 조기 발화: %v", elapsed))
		}
	case <-ctx.Done():
		panic("알림 유실 시 폴백 폴링 수렴 실패")
	}

	// 2. Full Jitter 상한·하한 불변식을 검증합니다.
	policy := &FullJitterPolicy{
		BaseDelay: 100 * time.Millisecond,
		MaxDelay:  1 * time.Second,
		Factor:    2.0,
		Jitter:    true,
		rng:       rand.New(rand.NewPCG(42, 7)),
	}
	for attempt := 1; attempt <= 6; attempt++ {
		expectedCap := time.Duration(math.Min(float64(policy.BaseDelay)*math.Pow(policy.Factor, float64(attempt-1)), float64(policy.MaxDelay)))
		for sample := 0; sample < 200; sample++ {
			d := policy.Compute(attempt)
			if d < 0 || d > expectedCap {
				panic(fmt.Sprintf("백오프 경계 위반 attempt=%d: %v (cap=%v)", attempt, d, expectedCap))
			}
		}
	}

	// 3. 최대 시도 횟수 도달 시 dead(DLQ) 전이를 검증합니다.
	rec := &RetryRecord{ID: "evt_dlq", MaxAttempts: 5, Status: Pending}
	now := time.Now()
	for rec.Status == Pending {
		rec.Attempts++
		if rec.Attempts >= rec.MaxAttempts {
			rec.Status = Dead
			break
		}
		delay := policy.Compute(rec.Attempts)
		rec.NextAttempt = now.Add(delay)
		now = rec.NextAttempt
	}
	if rec.Status != Dead || rec.Attempts != 5 {
		panic(fmt.Sprintf("DLQ 전이 불일치: status=%s attempts=%d", rec.Status, rec.Attempts))
	}
	fmt.Printf("ch2 verify ok: push_wakeup=%v, dlq_status=%s, attempts=%d\n", pushElapsed, rec.Status, rec.Attempts)
}
```

### 2.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> * **Q. `BroadcastNotifier.Wait(ctx)`는 매 호출마다 새 고루틴과 `time.NewTicker`를 생성합니다. 고루틴 누수는 없습니까?**
>   **A.** `pollLoop` 단일 고루틴이 `Wait(e.ctx)`가 반환한 `out` 채널을 받은 뒤 다음 루프로 넘어가며, `Wait` 내부 고루틴은 `defer ticker.Stop()`을 걸고 `ctx.Done()`, `n.ch`, `ticker.C` 세 경우 중 하나가 발생하면 즉시 종료합니다. 다만 `n.ch`와 `ticker.C`가 모두 대기하는 중 `e.ctx`가 취소될 때까지 최대 `interval`만큼 고루틴이 남아 있을 수 있으므로 `ctx.Done()` 분기를 두어 종료 시 즉각 반환합니다.
> * **Q. 비재시도 에러(`400 Bad Request` 등 `!CheckRetryable(err)`)가 첫 시도(`attempts = 1 < max_attempts`)에서 발생하면 즉시 `dead`로 갑니까?**
>   **A.** 현재 구현(`pkg/relay/engine.go` + `pkg/relay/pgstore.go`)에서는 주의해야 할 경계가 있습니다. `Engine.processEvent`는 `!isRetryable`일 때 `backoff.Compute`를 건너뛰고 `nextAttempt = time.Now()`로 `Store.MarkFailed`를 호출하지만, `PGStore.MarkFailed`와 `MemStore.MarkFailed` 모두 상태 전이 기준이 오직 `attempts >= max_attempts`만 검사합니다. 즉 `attempts < max_attempts`인 4xx 에러는 백오프 지연 없이 즉시 `pending`으로 돌아가 남은 시도 횟수를 소진한 뒤에야 `dead`로 격리됩니다. 4xx 즉시 DLQ 격리가 필요하면 `Store.MarkFailed` 시그니처에 `forceDead bool`을 추가해 SQL `CASE`를 확장해야 합니다.
> * **Q. `PGNotifierSQL`의 `NotifySQL`/`ListenSQL`이 실제 `PGStore` 내부에 연결되지 않은 이유는 무엇입니까?**
>   **A.** Go 표준 `database/sql` 인터페이스는 PostgreSQL 비동기 `NOTIFY` 푸시 알림을 커넥션 풀 위에서 구독하는 API를 제공하지 않습니다. 따라서 `pkg/relay`는 드라이버 비의존성을 지키기 위해 단일/임베딩 인스턴스 깨움으로 `BroadcastNotifier`를 기본 구현하고, 다중 프로세스 분산 환경에서 `pg_notify`를 연결하려는 호출자가 `Notifier` 인터페이스를 구현할 수 있도록 채널명과 SQL 규약(`PGNotifierSQL`)만 제공했습니다.

**운영 한계:**
- 외부 애플리케이션(예: 다른 백엔드 서비스)이 `pgrelay` 데몬을 거치지 않고 PostgreSQL `outbox_events`에 직접 `INSERT`할 때는 프로세스 내 `BroadcastNotifier.Notify()`가 호출되지 않으므로, 해당 이벤트는 폴백 폴링 주기(`PollInterval`, 기본 500ms)만큼 대기한 뒤 선점됩니다.
- `BackoffPolicy.Compute`는 `backoff.NewExponentialBackOff()`의 기본 `RandomizationFactor(0.5)`를 사용하므로 `[0, cap]` 전체 구간을 균등 분포하는 엄격한 AWS Full Jitter(`RandomizationFactor = 1.0`)보다 좁은 `[0.5*interval, 1.5*interval]` 범위로 지터가 분포합니다.

---

<a id="ch3-idempotent-hmac-dispatcher-and-daemon"></a>
## 3장. 멱등 헤더, 타임스탬프 결합 HMAC-SHA256 서명, 바디 드레인 방어와 데몬 수명주기

### 3.1 문제 정의와 기저 런타임·시스템 원리

아웃박스 엔진이 DB에서 이벤트를 안전하게 선점했더라도, 최종 HTTP 전송 경계에는 세 가지 공격 및 장애 표면이 남습니다.

첫째, **재전송(Replay)과 타이밍 부채널 공격(Timing Side-Channel)**입니다. 페이로드(`payload`)만 HMAC-SHA256으로 서명하면 공격자가 과거에 가로챈 정상 웹훅 요청(헤더+바디)을 수 시간·수 일 뒤에 그대로 재전송해도 서명이 유효하게 통과합니다. 따라서 서명 대상 메시지에 반드시 **유닉스 타임스탬프(`timestamp.Unix()`)와 구분자(`.`)를 결합**하고, 수신 시 현재 시각 기준 허용 오차(`DefaultSignatureTolerance = 5분`)를 벗어난 요청을 거부해야 합니다. 또한 서명 바이트열 비교 시 일반 슬라이스 비교(`bytes.Equal`과 달리 조기 반환하는 수동 루프 등)를 쓰면 일치하는 접두사 길이에 따라 응답 시간이 달라져 유효 서명을 1바이트씩 추측하는 타이밍 부채널 공격에 노출되므로, 반드시 상수 시간 비교(`hmac.Equal`)를 사용해야 합니다([웹훅 상수 시간 서명](../practice/ts/07-security-owasp-and-web-defense.md#ch6-webhook-signature-constant-time)).

둘째, **아웃바운드 `http.Client`의 응답 바디 OOM과 커넥션 풀(Keep-Alive) 소켓 수명**입니다. `HTTPDispatcher`가 외부 웹훅 서버로부터 응답을 받을 때, 악의적이거나 오작동한 수신 서버가 수백 MB의 에러 바디를 쏟아내면 `io.ReadAll(resp.Body)`가 릴레이 프로세스를 즉시 OOM으로 종료시킵니다. 반대로 `resp.Body`를 전혀 읽지 않고 `Close()`만 호출하면 Go `net/http.Transport`가 해당 TCP 소켓을 재사용 풀(`MaxIdleConnsPerHost`)에 반납하지 못하고 매 요청마다 TCP 3-Way Handshake와 TLS 핸드셰이크를 새로 수행합니다([Go `http.Client`와 `LimitReader`](../languages/go.md#io-reader-lifecycle-and-limit-reader)). 따라서 `io.LimitReader(resp.Body, d.maxResponseBytes)`(기본 64KB)로 읽기 상한을 묶어 정상 ACK 바디는 EOF까지 드레인해 소켓을 재사용하고, 초과 비정상 응답은 64KB에서 안전하게 절단해 메모리를 보호해야 합니다.

셋째, **데몬 프로세스의 2단계 우아한 종료(Graceful Shutdown)**입니다. `SIGTERM` 수신 즉시 프로세스를 끝내면 인바운드 HTTP `/v1/events` 적재 요청과 아웃바운드 웹훅 발송 고루틴이 중간에 잘려 고아 잠금이 증가합니다. `signal.NotifyContext`로 종료 신호를 받은 뒤, 인바운드 HTTP 서버를 먼저 `server.Shutdown`으로 닫아 신규 적재를 막고, 이어서 `engine.Stop()`으로 폴링 루프 취소 및 진행 중 워커(`e.wg.Wait()`)를 드레인한 뒤, 마지막으로 `store.Close()`로 DB 커넥션 풀을 닫는 역순 정리가 필요합니다([Go `signal.NotifyContext`와 종료 순서](../languages/go.md#signal-notify-context-and-graceful-drain)).

### 3.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**기각한 대안과 트레이드오프**

- **단순 페이로드 HMAC 서명(타임스탬프 미결합) 기각:** 타임스탬프 없는 HMAC은 페이로드 무결성만 검증하고 요청의 신선도(Freshness)를 검증하지 못해 재전송 공격에 무방비입니다. `X-PGRelay-Timestamp` 헤더의 유닉스 초 정수와 본문을 `fmt.Fprintf(mac, "%d.", timestamp.Unix()); mac.Write(payload)`로 결합했습니다.
- **모든 HTTP 4xx 응답 재시도 기각:** 수신 측 URL 오타(`404`)나 스키마 오류(`400`)를 재시도하면 성공할 가능성이 없는 요청이 백오프 슬롯만 소모합니다. `HTTPDispatcher.Dispatch`는 `2xx` 성공, `429` 또는 `5xx`·네트워크 오류만 `Retryable: true`, 나머지 `4xx` 및 요청 생성 실패는 `Retryable: false`로 분류합니다.
- **무제한 `io.ReadAll` 및 `resp.Body.Close()` 단독 호출 기각:** 전자는 대용량 응답 바디로 인한 메모리 고갈 위험이 있고, 후자는 Keep-Alive 커넥션 재사용을 포기하게 됩니다. `io.LimitReader(resp.Body, 64*1024)`로 정상 응답 드레인과 비정상 응답 상한 방어를 절충했습니다.

**실제 저장소 경계 코드**

`pkg/relay/signer.go`는 `v1=<hex>` 포맷의 서명 생성(`Sign`)과 시간창 검사 → 접두사/16진수 파싱 → `hmac.Equal` 상수 시간 검증(`Verify`)을 수행합니다. 시간창 검사는 과거(`diff > tolerance`)뿐 아니라 미래 시각(`diff < -tolerance`)까지 대칭으로 차단합니다.

```go
// pkg/relay/signer.go
const (
	DefaultSignatureTolerance = 5 * time.Minute
	SignaturePrefix           = "v1="
)

var (
	ErrInvalidSignature = errors.New("invalid signature")
	ErrSignatureExpired = errors.New("signature timestamp outside tolerance window")
	ErrMalformedHeader  = errors.New("malformed signature header")
)

func Sign(secret []byte, timestamp time.Time, payload []byte) string {
	mac := hmac.New(sha256.New, secret)
	fmt.Fprintf(mac, "%d.", timestamp.Unix())
	mac.Write(payload)
	return SignaturePrefix + hex.EncodeToString(mac.Sum(nil))
}

func Verify(secret []byte, header string, timestamp time.Time, payload []byte, tolerance time.Duration) error {
	if tolerance > 0 {
		diff := time.Since(timestamp)
		if diff < -tolerance || diff > tolerance {
			return ErrSignatureExpired
		}
	}

	trimmed := strings.TrimSpace(header)
	if !strings.HasPrefix(trimmed, SignaturePrefix) {
		return ErrMalformedHeader
	}

	sigHex := strings.TrimPrefix(trimmed, SignaturePrefix)
	sigBytes, err := hex.DecodeString(sigHex)
	if err != nil {
		return fmt.Errorf("%w: invalid hex encoding", ErrMalformedHeader)
	}

	mac := hmac.New(sha256.New, secret)
	fmt.Fprintf(mac, "%d.", timestamp.Unix())
	mac.Write(payload)
	expectedMAC := mac.Sum(nil)

	if !hmac.Equal(sigBytes, expectedMAC) {
		return ErrInvalidSignature
	}

	return nil
}
```

`pkg/relay/dispatcher.go`의 `HTTPDispatcher.Dispatch`는 `X-PGRelay-Event-ID`, `X-PGRelay-Topic`, `X-PGRelay-Timestamp`, `X-PGRelay-Signature`와 이벤트 사용자 헤더를 순서대로 설정한 뒤 HTTP POST를 전송하고, `io.LimitReader(resp.Body, d.maxResponseBytes)`로 최대 64KB까지만 읽어 응답 상태 코드에 따라 성공/재시도/비재시도 오류를 반환합니다.

```go
// pkg/relay/dispatcher.go
const (
	DefaultMaxResponseBytes = 64 * 1024
	DefaultHTTPTimeout      = 10 * time.Second

	HeaderEventID   = "X-PGRelay-Event-ID"
	HeaderTopic     = "X-PGRelay-Topic"
	HeaderTimestamp = "X-PGRelay-Timestamp"
	HeaderSignature = "X-PGRelay-Signature"
)

func (d *HTTPDispatcher) Dispatch(ctx context.Context, event *Event) error {
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, event.Endpoint, bytes.NewReader(event.Payload))
	if err != nil {
		return &DeliveryError{
			Err:       err,
			Retryable: false,
		}
	}

	req.Header.Set("Content-Type", "application/json")
	req.Header.Set(HeaderEventID, event.ID)
	req.Header.Set(HeaderTopic, event.Topic)

	now := time.Now().UTC()
	req.Header.Set(HeaderTimestamp, strconv.FormatInt(now.Unix(), 10))

	if d.signer != nil {
		sig := d.signer.Sign(now, event.Payload)
		req.Header.Set(HeaderSignature, sig)
	}

	for k, v := range event.Headers {
		req.Header.Set(k, v)
	}

	resp, err := d.client.Do(req)
	if err != nil {
		return &DeliveryError{
			Err:       err,
			Retryable: true,
		}
	}
	defer resp.Body.Close()

	bodyBytes, _ := io.ReadAll(io.LimitReader(resp.Body, d.maxResponseBytes))
	bodyStr := string(bodyBytes)

	if resp.StatusCode >= 200 && resp.StatusCode < 300 {
		return nil
	}

	if resp.StatusCode == http.StatusTooManyRequests || resp.StatusCode >= 500 {
		return &DeliveryError{
			StatusCode: resp.StatusCode,
			Body:       bodyStr,
			Retryable:  true,
		}
	}

	return &DeliveryError{
		StatusCode: resp.StatusCode,
		Body:       bodyStr,
		Retryable:  false,
	}
}
```

`Engine.Stop`(`pkg/relay/engine.go`)은 `sync.Once`로 중복 호출을 멱등화해 `e.cancel()` 후 `e.wg.Wait()`로 진행 중 워커(`processEvent`의 15초 독립 컨텍스트) 완료를 기다린 뒤에야 `close(e.jobs)`와 `Notifier.Close()`를 수행합니다.

```go
// pkg/relay/engine.go
func (e *Engine) Stop() error {
	var err error
	e.stopOnce.Do(func() {
		if !e.running.Load() {
			return
		}
		if e.cancel != nil {
			e.cancel()
		}
		e.wg.Wait()
		close(e.jobs)
		if e.config.Notifier != nil {
			_ = e.config.Notifier.Close()
		}
		e.running.Store(false)
	})
	return err
}
```

독립 데몬 진입점(`cmd/pgrelay/main.go`)은 `-postgres-dsn`과 `-demo` 플래그에 따라 `PGStore` 또는 `MemStore`를 초기화하고, `/healthz`, `/metrics`(`Engine.PrometheusHandler()`), `/v1/events`(`POST` 적재 / `GET` `StoreStats` 조회)를 등록한 뒤 `signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)`로 종료 신호를 대기합니다. `POST /v1/events` 요청에 `id`가 비어 있으면 `generateEventID()`가 `"evt_" + uuid.NewString()`을 부여하며, 종료 시에는 `server.Shutdown(10s)` → `engine.Stop()` → `store.Close()` 역순으로 자원을 정리합니다.

```go
// pkg/relay/engine.go
func (e *Engine) PrometheusHandler() http.Handler {
	reg := prometheus.NewRegistry()
	reg.MustRegister(
		prometheus.NewCounterFunc(
			prometheus.CounterOpts{
				Name: "pgrelay_enqueued_total",
				Help: "Total number of enqueued events",
			},
			func() float64 { return float64(atomic.LoadUint64(&e.metrics.EnqueuedTotal)) },
		),
		prometheus.NewCounterFunc(
			prometheus.CounterOpts{
				Name: "pgrelay_delivered_total",
				Help: "Total number of delivered events",
			},
			func() float64 { return float64(atomic.LoadUint64(&e.metrics.DeliveredTotal)) },
		),
		prometheus.NewCounterFunc(
			prometheus.CounterOpts{
				Name: "pgrelay_retried_total",
				Help: "Total number of retried events",
			},
			func() float64 { return float64(atomic.LoadUint64(&e.metrics.RetriedTotal)) },
		),
		prometheus.NewCounterFunc(
			prometheus.CounterOpts{
				Name: "pgrelay_dead_total",
				Help: "Total number of dead-lettered events",
			},
			func() float64 { return float64(atomic.LoadUint64(&e.metrics.DeadTotal)) },
		),
		prometheus.NewCounterFunc(
			prometheus.CounterOpts{
				Name: "pgrelay_reclaimed_total",
				Help: "Total number of reclaimed stale events",
			},
			func() float64 { return float64(atomic.LoadUint64(&e.metrics.ReclaimedTotal)) },
		),
	)
	return promhttp.HandlerFor(reg, promhttp.HandlerOpts{})
}
```

```go
// cmd/pgrelay/main.go
func generateEventID() string {
	return newEventID()
}

func newEventID() string {
	return "evt_" + uuid.NewString()
}
```

### 3.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 Go 1.26 표준 라이브러리(`crypto/hmac`, `crypto/sha256`, `net/http/httptest`, `net/http/httptrace`, `io`)만으로 타임스탬프 결합 HMAC-SHA256 서명, 변조·과거/미래 재전송 시간창(5분) 차단, 인메모리 Keep-Alive 커넥션 풀 추적을 통한 소켓 재사용, 그리고 128KB 초과 응답의 `io.LimitReader`(64KB) 절단 방어를 TCP 소켓 바인딩 없이 검증합니다.

```go
package main

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"net/http/httptrace"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

const (
	HeaderEventID   = "X-PGRelay-Event-ID"
	HeaderTimestamp = "X-PGRelay-Timestamp"
	HeaderSignature = "X-PGRelay-Signature"
	SignaturePrefix = "v1="
)

var (
	ErrInvalidSignature = errors.New("invalid signature")
	ErrSignatureExpired = errors.New("signature timestamp outside tolerance window")
)

func Sign(secret []byte, ts time.Time, payload []byte) string {
	mac := hmac.New(sha256.New, secret)
	fmt.Fprintf(mac, "%d.", ts.Unix())
	mac.Write(payload)
	return SignaturePrefix + hex.EncodeToString(mac.Sum(nil))
}

func Verify(secret []byte, header string, ts, now time.Time, payload []byte, tolerance time.Duration) error {
	if tolerance > 0 {
		diff := now.Sub(ts)
		if diff < -tolerance || diff > tolerance {
			return ErrSignatureExpired
		}
	}
	if !strings.HasPrefix(header, SignaturePrefix) {
		return errors.New("malformed signature header")
	}
	gotSig, err := hex.DecodeString(strings.TrimPrefix(header, SignaturePrefix))
	if err != nil {
		return err
	}
	mac := hmac.New(sha256.New, secret)
	fmt.Fprintf(mac, "%d.", ts.Unix())
	mac.Write(payload)
	if !hmac.Equal(gotSig, mac.Sum(nil)) {
		return ErrInvalidSignature
	}
	return nil
}

type trackingBody struct {
	reader    *bytes.Reader
	pool      *pooledRoundTripper
	eofSeen   bool
	closed    bool
}

func (tb *trackingBody) Read(p []byte) (int, error) {
	n, err := tb.reader.Read(p)
	if errors.Is(err, io.EOF) {
		tb.eofSeen = true
	}
	return n, err
}

func (tb *trackingBody) Close() error {
	if tb.closed {
		return nil
	}
	tb.closed = true
	if tb.eofSeen {
		tb.pool.mu.Lock()
		tb.pool.idleConns++
		tb.pool.mu.Unlock()
	}
	return nil
}

type pooledRoundTripper struct {
	handler   http.Handler
	mu        sync.Mutex
	idleConns int
}

func (rt *pooledRoundTripper) RoundTrip(req *http.Request) (*http.Response, error) {
	rt.mu.Lock()
	reused := false
	if rt.idleConns > 0 {
		rt.idleConns--
		reused = true
	}
	rt.mu.Unlock()

	if trace := httptrace.ContextClientTrace(req.Context()); trace != nil && trace.GotConn != nil {
		trace.GotConn(httptrace.GotConnInfo{Reused: reused})
	}

	rec := httptest.NewRecorder()
	rt.handler.ServeHTTP(rec, req)
	res := rec.Result()
	raw, _ := io.ReadAll(res.Body)
	_ = res.Body.Close()
	res.Body = &trackingBody{reader: bytes.NewReader(raw), pool: rt}
	return res, nil
}

func main() {
	secret := []byte("pgrelay-hmac-secret")
	payload := []byte(`{"order_id":"ord_9001","amount":49000}`)
	now := time.Now().UTC()

	// 1. 정상 서명, 변조 차단, 시간창(+/-5분) 재전송 거부를 검증합니다.
	sig := Sign(secret, now, payload)
	if err := Verify(secret, sig, now, now, payload, 5*time.Minute); err != nil {
		panic(fmt.Sprintf("유효 서명 검증 실패: %v", err))
	}
	if err := Verify(secret, sig, now, now, []byte(`{"order_id":"ord_9001","amount":1}`), 5*time.Minute); !errors.Is(err, ErrInvalidSignature) {
		panic(fmt.Sprintf("변조 페이로드 차단 실패: %v", err))
	}
	past := now.Add(-6 * time.Minute)
	if err := Verify(secret, Sign(secret, past, payload), past, now, payload, 5*time.Minute); !errors.Is(err, ErrSignatureExpired) {
		panic(fmt.Sprintf("과거 재전송 차단 실패: %v", err))
	}
	future := now.Add(6 * time.Minute)
	if err := Verify(secret, Sign(secret, future, payload), future, now, payload, 5*time.Minute); !errors.Is(err, ErrSignatureExpired) {
		panic(fmt.Sprintf("미래 타임스탬프 차단 실패: %v", err))
	}

	// 2. 인메모리 Keep-Alive RoundTripper로 소켓 재사용 및 대용량 응답 LimitReader 절단을 검증합니다.
	var reusedCount atomic.Int64
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		tsVal, err := strconv.ParseInt(r.Header.Get(HeaderTimestamp), 10, 64)
		if err != nil {
			http.Error(w, "bad timestamp", http.StatusBadRequest)
			return
		}
		body, _ := io.ReadAll(r.Body)
		if err := Verify(secret, r.Header.Get(HeaderSignature), time.Unix(tsVal, 0).UTC(), time.Now().UTC(), body, 5*time.Minute); err != nil {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		if r.URL.Path == "/huge" {
			w.WriteHeader(http.StatusInternalServerError)
			_, _ = w.Write(bytes.Repeat([]byte("X"), 128*1024))
			return
		}
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"ok":true}`))
	})

	client := &http.Client{Transport: &pooledRoundTripper{handler: handler}}
	const maxRespBytes int64 = 64 * 1024

	send := func(path string) (int, int) {
		req, err := http.NewRequest(http.MethodPost, "http://webhook.local"+path, bytes.NewReader(payload))
		if err != nil {
			panic(err)
		}
		ts := time.Now().UTC()
		req.Header.Set(HeaderEventID, "evt_test_01")
		req.Header.Set(HeaderTimestamp, strconv.FormatInt(ts.Unix(), 10))
		req.Header.Set(HeaderSignature, Sign(secret, ts, payload))

		trace := &httptrace.ClientTrace{
			GotConn: func(info httptrace.GotConnInfo) {
				if info.Reused {
					reusedCount.Add(1)
				}
			},
		}
		req = req.WithContext(httptrace.WithClientTrace(req.Context(), trace))
		resp, err := client.Do(req)
		if err != nil {
			panic(err)
		}
		defer resp.Body.Close()

		data, err := io.ReadAll(io.LimitReader(resp.Body, maxRespBytes))
		if err != nil {
			panic(err)
		}
		return resp.StatusCode, len(data)
	}

	c1, l1 := send("/ok")
	c2, l2 := send("/ok")
	if c1 != 200 || c2 != 200 || l1 != 11 || l2 != 11 {
		panic(fmt.Sprintf("정상 응답 불일치: (%d,%d) (%d,%d)", c1, l1, c2, l2))
	}
	if reusedCount.Load() < 1 {
		panic("소켓 Keep-Alive 재사용이 확인되지 않았습니다")
	}

	c3, l3 := send("/huge")
	if c3 != 500 || int64(l3) != maxRespBytes {
		panic(fmt.Sprintf("LimitReader 절단 불일치: status=%d len=%d", c3, l3))
	}
	fmt.Printf("ch3 verify ok: reused=%d, bounded_read=%d\n", reusedCount.Load(), l3)
}
```

### 3.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> * **Q. `HTTPDispatcher.Dispatch`에서 사용자 정의 헤더(`event.Headers`)가 시스템 헤더(`X-PGRelay-*`) 뒤에 설정되면 어떻게 됩니까?**
>   **A.** 현재 구현(`pkg/relay/dispatcher.go`)은 `HeaderEventID`, `HeaderTopic`, `HeaderTimestamp`, `HeaderSignature`를 먼저 `req.Header.Set`으로 지정한 뒤 `for k, v := range event.Headers { req.Header.Set(k, v) }` 루프를 돕니다. 따라서 `event.Headers`에 동일 이름의 키가 들어오면 시스템 헤더가 덮어써질 수 있습니다. 비신뢰 사용자 입력을 `event.Headers`에 직접 받는 경우 `X-PGRelay-*` 접두사 키를 예약어로 필터링하는 검증을 앞단에 두어야 합니다.
> * **Q. `Engine.Stop`에서 `e.cancel()` 호출 직후 `e.jobs` 채널에 이미 적재되어 있던 이벤트는 어떻게 됩니까?**
>   **A.** `worker`는 `select { case <-e.ctx.Done(): return case ev, ok := <-e.jobs: ... }` 구조입니다. `e.cancel()`로 `e.ctx.Done()`이 닫히면 아직 워커가 꺼내지 않은 `e.jobs` 내 이벤트는 꺼내지 않고 워커가 종료하며, 해당 이벤트들은 DB에서 `status = 'processing'` 상태로 남았다가 프로세스 재기동 후 `ReclaimStale`에 의해 `LeaseTimeout` 경과 뒤 회수되어 재전달됩니다. 반면 이미 `processEvent` 실행에 들어간 이벤트는 독립 `15s` 타임아웃 컨텍스트로 끝까지 완료된 뒤 `e.wg.Wait()`가 풀립니다.
> * **Q. 왜 `cmd/pgrelay/main.go`는 `http.DefaultClient`를 `NewHTTPDispatcher`에 넘기며, 프로덕션에서 별도 `http.Client`를 구성해야 합니까?**
>   **A.** `http.DefaultClient`는 기본 요청 `Timeout`이 `0`(무제한)이며 `MaxIdleConnsPerHost`가 기본값(`2`)으로 작습니다. `Engine.processEvent`가 `15s` 컨텍스트 타임아웃을 걸어 무한 대기를 막아주지만, 다수 웹훅 엔드포인트에 동시 발송하는 프로덕션 데몬에서는 `DialContext` 타임아웃, `TLSHandshakeTimeout`, `MaxIdleConnsPerHost` 상향, 그리고 내부망 대역(`127.0.0.1`, `169.254.169.254` 등)으로의 SSRF를 막는 커스텀 `DialContext` 가드를 포함한 전용 `http.Client`를 주입해야 합니다.

**운영 한계:**
- `cmd/pgrelay/main.go`와 `go.mod`는 `database/sql` 표준 인터페이스만 임포트하며 특정 PostgreSQL 드라이버(`github.com/lib/pq` 또는 `github.com/jackc/pgx/v5/stdlib`)를 블랭크 임포트(`_ "..."`)로 등록하지 않았습니다. 실제 `-postgres-dsn` 모드로 데몬을 기동하려면 빌드 전 대상 PostgreSQL 드라이버를 임포트해야 합니다.
- `cmd/pgrelay/main.go`의 `http.Server`에는 `ReadHeaderTimeout`이 별도 지정되어 있지 않아 외부 인터넷에 직접 노출할 경우 Slowloris 공격에 노출될 수 있으므로 리버스 프록시(Caddy/Nginx) 뒤에서 운영하거나 `ReadHeaderTimeout`을 설정해야 합니다.
- 5분의 서명 허용 창(`DefaultSignatureTolerance`) 안에서는 동일 요청의 재전송을 서명 자체만으로 막지 못합니다. 수신 서버는 반드시 `X-PGRelay-Event-ID`를 멱등 키로 저장·중복 제거해야 합니다.

---

<a id="appendix-subsystem-cheatsheet"></a>
## 부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표

| 서브시스템 (관련 장) | 핵심 불변식 | 대표 장애 / 경합 조건 | 채택한 설계와 기각한 대안 |
| :--- | :--- | :--- | :--- |
| **트랜잭션 적재 (`EnqueueTx`, 1장)** | 비즈니스 상태 변경과 `outbox_events` 삽입이 동일 `DBTx`에서 커밋·롤백 | 커밋 후 발송 유실; 롤백 후 유령 웹훅 발송 | `*sql.Tx`/`*sql.DB` 호환 `DBTx` 인터페이스 기반 원자적 `INSERT` (애플리케이션 수준 Dual-Write 기각) |
| **배치 선점 · 부분 인덱스 (`ClaimBatch`, 1장)** | `status = 'pending' AND next_attempt_at <= $1`만 선점; 선점 시 `attempts = attempts + 1` | 다중 워커 중복 선점 또는 락 대기 병목; 완료 이력 누적으로 풀 스캔 저하 | 단일 CTE `FOR UPDATE SKIP LOCKED` + `idx_outbox_pending` 부분 인덱스 (2-왕복 `SELECT`+`UPDATE` 및 ORM 추상화 기각) |
| **고아 잠금 회수 (`ReclaimStale`, 1장)** | `status = 'processing' AND locked_at < now - lease_timeout`만 `pending` 복구; `HTTPTimeout(15s) < LeaseTimeout(30s)` | 워커 `OOMKilled` 시 이벤트 영구 고착; 리스가 HTTP 타임아웃보다 짧을 때 조기 회수 중복 | `idx_outbox_processing` 부분 인덱스 위 `runReaper` 주기 회수 + 즉시 `Notify` (Redis 외부 분산 락 기각) |
| **하이브리드 대기기 (`Notifier`, 2장)** | 1-버퍼 비차단 `Notify` + `PollInterval(500ms)` 폴백 타이머 동시 대기 | 푸시 신호 유실 시 이벤트 영구 방치; 짧은 주기 단독 폴링 시 유휴 DB CPU 낭비 | `BroadcastNotifier` 푸시+폴백 결합 및 배치 가득 참 시 즉시 재폴링 (단독 `LISTEN/NOTIFY` 의존 기각) |
| **지수 백오프 · DLQ (`BackoffPolicy` · `MarkFailed`, 2장)** | `attempts >= max_attempts` 시 `dead` 전이 후 재선점 제외; `last_error` 보존 | 장애 복구 시 재시도 쇄도(Thundering Herd); 영구 실패 이벤트가 워커 점유 | `cenkalti/backoff/v4` 지터 백오프 + 단일 SQL `CASE` 조건부 `dead` 격리 (고정 간격·무한 재시도 기각) |
| **HMAC 서명 · 시간창 (`Signer`, 3장)** | `v1=hex(HMAC(secret, unix_ts + "." + payload))`; `hmac.Equal` 상수 시간 검증; `±5m` 창 | 페이로드 변조; 과거/미래 타임스탬프 재전송; 조기 종료 비교 타이밍 공격 | 타임스탬프 결합 서명 + `X-PGRelay-Event-ID` 멱등 헤더 분리 (타임스탬프 없는 HMAC 기각) |
| **HTTP 전달 · 데몬 종료 (`HTTPDispatcher` · `main.go`, 3장)** | 응답 바디 `io.LimitReader(64KB)` 제한; `2xx` 성공 / `429\|5xx` 재시도 / `4xx` 비재시도; 역순 드레인 | 대용량 에러 바디 OOM; 미드레인 소켓 풀 오염; `SIGTERM` 시 인플라이트 요청 절단 | `LimitReader` 바운딩 드레인 + `Server.Shutdown` → `Engine.Stop` → `Store.Close` (무제한 `ReadAll` 기각) |
