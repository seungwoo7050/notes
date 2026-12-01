# idemguard — 원자적 선점·RFC 8785 JCS SHA-256 지문 대조·채널 브로드캐스트 기반 Go HTTP 멱등성 미들웨어 및 L7 프록시 아키텍처

결제, 주문, 포인트 차감처럼 부수효과가 발생하는 HTTP 변이 API에서 네트워크 재시도나 중복 요청이 들어올 때 단일 실행과 응답 일관성을 보장하는 Go 표준 `net/http` 미들웨어(`pkg/idem`) 및 독립 실행형 L7 리버스 프록시 데몬(`cmd/idemguard`)의 설계 원리, 상태 전이 불변식, 무의존성 재현 검증을 다룹니다.

> **기준 저장소:** `idemguard` (`main` @ `25e0bf6`) · **기술 스택:** Go 1.26, `net/http` (`httputil.ReverseProxy`), `database/sql` (PostgreSQL), `gowebpki/jcs`, `felixge/httpsnoop`, `prometheus/client_golang` · **연관 이론 단권:** [스토리지 엔진 · 데이터 파이프라인](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies), [네트워크 전송 · 고성능 RPC · 분산 캐시](../cs/systems/03-network-and-caching.md#multicore-singleflight-cache-coordinator), [분산 합의 · 레질리언스 · 결정론적 검증](../cs/systems/04-distributed-and-verification.md#retry-storm-jitter-and-deadline-budget), [Go 언어](../languages/go.md#hchan-ring-buffer-sudog-and-close), [Node.js / NestJS 백엔드](../web/nodejs-nestjs.md#concurrency-idempotency-key-and-cas-update)

## 이 문서의 사용법

- **선행·타 문서 경계:** 본 단권은 트랜잭션 격리와 조건부 갱신([스토리지 엔진 · 데이터 파이프라인](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies)), 싱글플라이트 중복 억제([네트워크 전송 · 고성능 RPC · 분산 캐시](../cs/systems/03-network-and-caching.md#multicore-singleflight-cache-coordinator)), Go 채널 브로드캐스트·`select`·`io.NopCloser`·`ResponseWriter.Unwrap`·`signal.NotifyContext`([Go 언어](../languages/go.md#channel-vs-mutex-once-and-nocopy)), NestJS/PostgreSQL 멱등 파이프라인([Node.js / NestJS 백엔드](../web/nodejs-nestjs.md#concurrency-idempotency-key-and-cas-update), [TS 멱등 주문 파이프라인 실습](../practice/ts/03-concurrency-and-idempotency.md#ch3-idempotency-key-and-p2002-replay)) 원리가 Go 미들웨어와 L7 프록시 데몬 안에서 어떻게 결합되는지 추적합니다.
- **적용 언어 배정 근거:** 저장소 코어(`pkg/idem`)와 L7 프록시(`cmd/idemguard`) 전부가 Go로 작성되어 있으며, `github.com/gowebpki/jcs`, `github.com/felixge/httpsnoop`, `github.com/prometheus/client_golang` 세 외부 패키지만을 런타임에 사용합니다. 각 장의 실행 검증(`N.3`)은 외부 의존성 없이 Go 표준 라이브러리(`crypto/sha256`, `encoding/json`, `net/http/httptest`, `net/http/httputil`, `sync`)만으로 핵심 불변식을 재현합니다.
- **읽는 법:** `0장`에서 의도적 범위 절삭과 12개 Go 파일 전수 매핑을 먼저 확인한 뒤, `1장`(원자적 선점·JCS 지문 대조·바디 복원) → `2장`(채널 브로드캐스트 응답 공유·`MaxCaptureBytes` 레코더) → `3장`(`5xx`/패닉 잠금 회수·L7 프록시·`-race` 동시성 검증) 순서로 경계 코드와 실행 검증을 대조하며 읽습니다.

## 목차

- [0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식](#ch0-architecture-and-module-map)
- [1장. 원자적 키 선점, RFC 8785 JCS SHA-256 지문 대조 및 요청 바디 복원](#ch1-atomic-acquire-jcs-fingerprint)
- [2장. In-Flight 채널 브로드캐스트 응답 공유와 MaxCaptureBytes 응답 레코더](#ch2-inflight-broadcast-and-recorder)
- [3장. 5xx·패닉 시 잠금 즉시 회수, L7 프록시 데몬 및 고경합 레이스 검증](#ch3-failure-recovery-l7-proxy-and-race)
- [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](#appendix-subsystem-cheatsheet)

---

<a id="ch0-architecture-and-module-map"></a>
## 0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식

### 0.1 해결하려는 문제와 의도적 범위 절삭

결제 승인이나 재고 차감처럼 재실행 시 금전·상태 왜곡이 일어나는 HTTP API에 단순 조회 후 삽입(Check-Then-Act) 멱등성 검사를 적용하면 분산·고동시성 환경에서 네 가지 구조적 장애가 발생합니다.

1. **수 밀리초 간격 동시 진입에 따른 TOCTOU 이중 실행:** 클라이언트의 더블클릭이나 L4/L7 타임아웃 재시도로 동일 `Idempotency-Key`가 동시에 유입될 때, `Get`으로 미존재를 확인한 두 요청이 모두 업스트림 핸들러를 실행한 뒤 나중 기록을 덮어씁니다.
2. **직렬화 포맷 차이에 의한 지문 오탐과 페이로드 변조 누락:** 같은 키에 다른 금액·경로를 보내는 변조를 막으려면 요청 지문 비교가 필수이지만, 클라이언트 라이브러리마다 JSON 키 순서나 들여쓰기 공백이 다르면 단순 바이트 해시가 정상 재시도까지 `422`로 거절합니다.
3. **In-Flight 팔로워 대기의 스핀 폴링 병목 및 응답 버퍼링 OOM:** 동일 키 선행 요청(리더)이 처리 중일 때 후속 요청(팔로워)이 슬립 루프로 폴링하면 CPU와 지연이 증가하고, 반대로 응답 바디를 상한 없이 메모리에 버퍼링하면 대용량 응답 한 건으로 프록시 프로세스가 OOM으로 종료됩니다.
4. **일시적 `5xx`·패닉의 캐시 오염 및 좀비 락 고착:** 업스트림 DB 순단으로 `500` 응답이나 핸들러 `panic`이 발생했을 때 실패 결과를 캐시하거나 `IN_FLIGHT` 잠금을 해제하지 않으면, TTL(기본 24시간) 동안 정상 재시도마저 차단됩니다.

프로젝트 범위를 명료하게 유지하기 위해 초기 설계 단계에서 다음 사항을 의도적으로 절삭(Scope Cut)했습니다.

- **안전 메서드 및 키 미포함 요청 우회:** `GET`, `HEAD`, `OPTIONS` 메서드와 `Idempotency-Key` 헤더가 비어 있는 요청은 멱등성 검사나 저장소 접근 없이 즉시 다음 핸들러로 통과시킵니다.
- **Redis 분산 브로커 및 노드 간 Pub/Sub 절삭:** 외부 Redis/Dragonfly 클러스터 의존성을 두지 않고 단일 프로세스용 `MemoryStore`(인메모리 뮤텍스 + `close(done)`)와 다중 인스턴스용 `PGStore`(PostgreSQL `ON CONFLICT DO NOTHING` + 폴링) 두 가지 어댑터로 저장소 경계를 고정했습니다.
- **대용량 스트리밍 응답 캐시 및 CLI PG 플래그 절삭:** 응답 바디 캡처 상한을 기본 `1 MiB`(`DefaultMaxCaptureBytes`)로 제한하며, 독립 실행 데몬 `cmd/idemguard`는 외부 DB 없이 즉시 기동되는 `MemoryStore`만 기본 배선하고 분산 환경에서는 `pkg/idem.NewPGStore`를 Go 서비스에 직접 연결하도록 역할을 분리했습니다.

### 0.2 전체 시스템 아키텍처와 데이터·제어 흐름

```mermaid
flowchart LR
    Client["Client Request<br/>(Idempotency-Key / X-Tenant-ID)"] --> Mux["cmd/idemguard ServeMux<br/>(/healthz · /metrics 우회)"]
    Mux -->|"/"| Guard["Guard.Wrap<br/>안전 메서드 bypass · Body io.NopCloser 복원"]
    Guard --> FP["ComputeFingerprint<br/>RFC 8785 JCS + SHA-256"]
    FP --> Store["Store.TryAcquire<br/>(MemoryStore / PGStore)"]
    Store -->|"ErrFingerprintMismatch"| E422["422 Unprocessable Entity<br/>(X-Idempotent-Error)"]
    Store -->|"COMPLETED"| Replay["ReplayTo<br/>(X-Idempotent-Replayed: true)"]
    Store -->|"IN_FLIGHT (Follower)"| Policy{"WaitPolicy"}
    Policy -->|"PolicyReject409"| E409["409 Conflict<br/>(Retry-After: 1)"]
    Policy -->|"PolicyWaitAndReplay"| Wait["select: WaitCh / ctx.Done / waitTimeout"]
    Store -->|"Acquired=true (Leader)"| Rec["ResponseRecorder<br/>httpsnoop.Wrap + maxCaptureBytes"]
    Rec --> Upstream["Upstream Handler / ReverseProxy"]
    Upstream -->|"status < 500"| Complete["Store.Complete<br/>(COMPLETED + close done)"]
    Upstream -->|"status >= 500 / panic"| Delete["defer/err Store.Delete<br/>(잠금 즉시 해제)"]
```

### 0.3 코드베이스 전 모듈·기능 → 수록 장 전수 매핑표

저장소(`idemguard` @ `25e0bf6`)의 진입점 `cmd/idemguard/main.go` 1종과 `pkg/idem/*.go` 11개 파일(구현 7종·테스트 4종) 및 빌드 정의(`go.mod`, `Makefile`)를 누락 없이 수록 장에 매핑합니다.

| 파일 경로 | 핵심 심볼 | 담당 기능 | 수록 장 |
| :--- | :--- | :--- | :---: |
| `cmd/idemguard/main.go` | `main`, `httputil.NewSingleHostReverseProxy`, `signal.NotifyContext` | L7 리버스 프록시 CLI, `/healthz`·`/metrics` 격리 라우팅, 10초 Graceful Shutdown | [3장](#ch3-failure-recovery-l7-proxy-and-race) |
| `pkg/idem/record.go` | `Status`, `WaitPolicy`, `Record`, `IsExpired`, `Clone`, `ReplayTo`, `AcquireResult`, 센티넬 에러 5종 | 레코드 수명주기 상태·정책 상수, `maps.Clone`/`bytes.Clone` 깊은 복사, 응답 재생 계약 | [1장](#ch1-atomic-acquire-jcs-fingerprint), [2장](#ch2-inflight-broadcast-and-recorder) |
| `pkg/idem/store.go` | `Store` (`TryAcquire`, `Complete`, `Delete`, `Get`, `SweepExpired`, `Close`) | 인메모리·분산 저장소 어댑터 교체를 위한 영속·잠금 추상 인터페이스 | [1장](#ch1-atomic-acquire-jcs-fingerprint) |
| `pkg/idem/fingerprint.go` | `ComputeFingerprint`, `canonicalizeBody` | 메서드·경로·RFC 8785 JCS 정규화 JSON 바디 결합 SHA-256 지문 계산 | [1장](#ch1-atomic-acquire-jcs-fingerprint) |
| `pkg/idem/memstore.go` | `MemoryStore`, `memEntry`, `closeDone`, `NewMemoryStore`, `reaperLoop`, `TryAcquire`, `Complete`, `Delete`, `Get`, `SweepExpired`, `Close` | `sync.Mutex` 임계 구역 원자적 선점, `close(done)` 브로드캐스트, 백그라운드 TTL 수거 | [1장](#ch1-atomic-acquire-jcs-fingerprint), [2장](#ch2-inflight-broadcast-and-recorder), [3장](#ch3-failure-recovery-l7-proxy-and-race) |
| `pkg/idem/pgstore.go` | `PostgresSchema`, `PGStore`, `PGOption`, `WithPollInterval`, `NewPGStore`, `InitSchema`, `TryAcquire`, `Complete`, `Delete`, `Get`, `SweepExpired`, `queryRecord`, `watchCompletion` | PostgreSQL `ON CONFLICT DO NOTHING` 분산 선점, `WHERE expires_at <= $3` 만료 탈환, 폴링 완료 감시 | [1장](#ch1-atomic-acquire-jcs-fingerprint), [2장](#ch2-inflight-broadcast-and-recorder) |
| `pkg/idem/recorder.go` | `DefaultMaxCaptureBytes`, `ResponseRecorder`, `NewResponseRecorder`, `Flush`, `Unwrap`, `StatusCode`, `CapturedBody`, `IsOverflow`, `CapturedHeaders`, `ReplayTo` | `httpsnoop.Wrap` 기반 `http.Flusher`/`Unwrap` 보존, `1 MiB` 상한 버퍼링, Hop-by-Hop 헤더 필터링 | [2장](#ch2-inflight-broadcast-and-recorder) |
| `pkg/idem/middleware.go` | `Guard`, `NewGuard`, `Option` 7종, `Metrics`, `newMetrics`, `MetricsHandler`, `Wrap`, `replayResponse` | 안전 메서드 우회, 테넌트 격리, `io.NopCloser` 복원, `409`/`422`/`503`/`504` 분기, `defer` 패닉·`5xx` 락 해제, Prometheus 카운터 | [1장](#ch1-atomic-acquire-jcs-fingerprint), [2장](#ch2-inflight-broadcast-and-recorder), [3장](#ch3-failure-recovery-l7-proxy-and-race) |
| `pkg/idem/fingerprint_test.go` | `TestComputeFingerprint_JSONKeyOrderAndWhitespace`, `TestComputeFingerprint_RawNonJSONAndEmpty` | JSON 키 순서·공백 불변성, 메서드 대소문자 정규화, 비-JSON·빈 바디 해시 검증 | [1장](#ch1-atomic-acquire-jcs-fingerprint) |
| `pkg/idem/memstore_test.go` | `TestMemoryStore_AcquireCompleteAndReplay`, `TestMemoryStore_FingerprintMismatch`, `TestMemoryStore_DeleteUnblocksWaiters`, `TestMemoryStore_SweepExpired`, `TestMemoryStore_ConcurrentHighContention` | 선점·대기·재생, 지문 불일치, `Delete` 대기자 해제, 만료 수거, 50 고루틴 경합 단일 선점 검증 | [1장](#ch1-atomic-acquire-jcs-fingerprint), [2장](#ch2-inflight-broadcast-and-recorder), [3장](#ch3-failure-recovery-l7-proxy-and-race) |
| `pkg/idem/pgstore_test.go` | `mockDriver`, `mockPGDB`, `mockConn`, `TestPGStore_LifecycleAndInvariants` | 표준 `database/sql/driver` 모의 드라이버를 이용한 `PGStore` DDL·선점·충돌·완료·삭제 수명주기 검증 | [1장](#ch1-atomic-acquire-jcs-fingerprint) |
| `pkg/idem/middleware_test.go` | `TestConcurrentDuplicateRequestsExecuteHandlerOnce` 외 7건(총 8건) | 50 고루틴 동시 실행 1회(`I1`), `WaitCh` 브로드캐스트(`I2`), `PolicyReject409`, `422` 차단(`I3`), `5xx`/패닉 락 회수(`I4`), TTL 만료 재실행(`I5`), `GET` 우회, `/metrics` 카운터 검증 | [2장](#ch2-inflight-broadcast-and-recorder), [3장](#ch3-failure-recovery-l7-proxy-and-race) |
| `go.mod` / `Makefile` | Go 1.26 모듈 선언, `all` / `vet` / `test` / `race` / `build` / `clean` | 외부 의존성 3종 고정 및 정적 검사·레이스 테스트·바이너리 빌드 타깃 정의 | [3장](#ch3-failure-recovery-l7-proxy-and-race) |

### 0.4 핵심 엔티티 및 상태 전이 불변식

`pkg/idem/record.go`의 `Record`는 `StatusInFlight`(`"IN_FLIGHT"`)와 `StatusCompleted`(`"COMPLETED"`) 두 상태 값만 가지며, `Store`와 `Guard` 계층의 협력을 통해 다섯 가지 시스템 불변식을 유지합니다.

```mermaid
stateDiagram-v2
    [*] --> Unregistered : 최초 요청 유입
    Unregistered --> IN_FLIGHT : TryAcquire 선점 성공<br/>(Acquired=true / done 채널 개방)
    IN_FLIGHT --> COMPLETED : 2xx / 3xx / 4xx 응답 확정<br/>(Store.Complete + close done)
    IN_FLIGHT --> DeletedOnFailure : 5xx 또는 panic 발생<br/>(Store.Delete + close done)
    IN_FLIGHT --> IN_FLIGHT : 리더 크래시 후 expires_at 경과<br/>(만료 행 삭제 또는 조건부 UPDATE 탈환)
    COMPLETED --> COMPLETED : 동일 키·지문 재요청<br/>(ReplayTo + X-Idempotent-Replayed)
    COMPLETED --> ExpiredSwept : TTL 만료 (SweepExpired / TryAcquire)
    DeletedOnFailure --> [*] : 재시도 허용
    ExpiredSwept --> [*] : 레코드 삭제
```

1. **단일 리더 상호 배제 불변식:** 유효 TTL 안에서 동일 `scopedKey`에 대해 `TryAcquire`가 `Acquired: true`를 반환하는 호출자는 `MemoryStore.mu` 임계 구역 또는 PostgreSQL `PRIMARY KEY` 고유 제약을 통해 정확히 1개만 존재합니다.
2. **지문 바인딩 불변식:** 레코드는 `Method + "\n" + Path + "\n" + CanonicalBody`의 SHA-256 64자리 16진 문자열을 `Fingerprint`로 보관하며, 동일 키로 다른 지문이 유입되면 상태(`IN_FLIGHT` 또는 `COMPLETED`)와 무관하게 `ErrFingerprintMismatch` → `422 Unprocessable Entity`로 거절합니다.
3. **완료·해제 채널 1회 닫힘 불변식:** `MemoryStore`의 `memEntry.closeDone()`과 `PGStore.watchCompletion`의 `defer close(ch)`는 각 대기 채널이 정확히 1회만 닫히도록 보장하여, 리더 완료(`Complete`)뿐 아니라 실패(`Delete`)와 만료(`SweepExpired`) 시에도 팔로워 고루틴이 영구 대기하지 않도록 합니다.
4. **실패 비캐시 불변식:** `Guard.Wrap`은 `statusCode < 500` 응답만 `Store.Complete`로 영구화하며, `statusCode >= 500`이거나 하위 핸들러에서 `panic`이 발생하면 `context.Background()`로 `Store.Delete`를 즉시 호출한 뒤 패닉을 상위로 재전파합니다.
5. **경계 안전 불변식:** `Guard.Wrap`은 읽은 요청 바디를 `io.NopCloser(bytes.NewReader(bodyBytes))`로 복원해 업스트림 핸들러가 빈 바디를 받지 않게 하며, `ResponseRecorder`는 최대 `maxCaptureBytes`(기본 `1 MiB`)까지만 버퍼에 복제해 메모리 고갈을 방지합니다.

---

<a id="ch1-atomic-acquire-jcs-fingerprint"></a>
## 1장. 원자적 키 선점, RFC 8785 JCS SHA-256 지문 대조 및 요청 바디 복원

### 1.1 문제 정의와 기저 런타임·시스템 원리

HTTP 멱등성 미들웨어의 첫 번째 관문은 **"요청 본문을 손실 없이 읽어 의미론적 지문을 산출하고, 동일 키의 동시 진입을 단일 SQL/임계 구역 연산으로 직렬화하는 것"**입니다.

- **Check-Then-Act TOCTOU 레이스:** 애플리케이션 코드가 먼저 `Get(key)`로 레코드를 조회하고 없을 때 `Set(key, IN_FLIGHT)`를 호출하는 두 단계 분리 구조에서는, 두 고루틴이 동시에 `ErrNotFound`를 관찰한 뒤 둘 다 업스트림 결제 핸들러를 실행하는 시간 차 취약점(TOCTOU, [스토리지 엔진 · 데이터 파이프라인](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies))이 열립니다. 이를 막으려면 조회와 선점을 하나의 원자 연산으로 합쳐야 합니다.
- **PostgreSQL `ON CONFLICT DO NOTHING`과 조건부 만료 탈환:** `PGStore`는 `idempotency_key VARCHAR(255) PRIMARY KEY`의 B-Tree 고유 인덱스를 상호 배제 락으로 활용합니다. 단순 `INSERT`가 고유 키 충돌을 일으키면 PostgreSQL은 현재 트랜잭션을 중단(abort)시키고 애플리케이션은 드라이버별 에러 코드(`23505`)를 파싱해야 합니다. 반면 `INSERT ... ON CONFLICT (idempotency_key) DO NOTHING`은 충돌 시 트랜잭션을 깨뜨리지 않고 `RowsAffected() == 0`만 반환하므로, `rows == 1`인 단 하나의 인스턴스만 리더로 승격됩니다. 만약 이전 리더가 비정상 종료되어 레코드의 `expires_at`이 지났다면, `UPDATE ... WHERE idempotency_key = $1 AND expires_at <= $3` 조건부 갱신의 `RowsAffected() == 1`을 통해 여러 대기자 중 단 한 세션만 좀비 락을 탈환합니다.
- **RFC 8785 JCS 정규화와 SHA-256 지문:** 클라이언트가 같은 `Idempotency-Key`로 결제 금액을 `10000`에서 `99999`로 바꾸거나 경로를 `/transfer`에서 `/refund`로 바꿔 재전송하면 즉시 `422 Unprocessable Entity`로 막아야 합니다. 그러나 서로 다른 JSON 직렬화기가 키 순서(`{"a":1,"b":2}` vs `{"b":2,"a":1}`)나 공백, 숫자 표현(`1e2` vs `100`), 유니코드 이스케이프를 다르게 내보내면 원시 바이트 SHA-256은 정상 재시도까지 오탐으로 차단합니다. RFC 8785(JSON Canonicalization Scheme)는 객체 키를 UTF-16 코드 단위 순으로 재귀 정렬하고 불필요한 공백을 제거하며 ECMAScript 호환 숫자·문자열 직렬화를 규정하므로, 의미가 같은 JSON을 바이트 수준에서 단일 정규 형태로 수렴시킵니다.
- **단발성 `io.Reader` 스트림 복원 (`io.NopCloser`):** Go `net/http`의 `req.Body`는 한 번 읽으면 EOF에 도달해 되감을 수 없는 `io.ReadCloser` 스트림입니다([Go 언어](../languages/go.md#io-reader-lifecycle-and-limit-reader)). 지문을 계산하려고 `io.ReadAll(req.Body)`를 호출한 뒤 바디를 복원하지 않으면, 이어지는 비즈니스 핸들러나 `httputil.ReverseProxy`가 `0`바이트 바디를 읽는 장애가 발생합니다. 따라서 읽은 슬라이스를 `bytes.NewReader(bodyBytes)`로 감싼 `io.NopCloser`를 `req.Body`에 다시 대입해야 합니다.

### 1.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) 수동 `sortJSON` 대신 `gowebpki/jcs` 채택 및 비-JSON·메서드 정규화**

초기 구현에서는 표준 `encoding/json`의 `UseNumber()` 디코딩과 맵 키 재귀 복사를 직접 작성하는 대안을 사용했으나, IEEE 754 부동소수점 지수 표기 정규화(`1e2` → `100`)와 제어 문자·UTF-16 정렬 순서를 수동으로 맞추면 RFC 8785 규격과 미세하게 어긋날 위험이 컸습니다. 이에 검증된 `github.com/gowebpki/jcs`의 `jcs.Transform`으로 교체했고, 빈 바디(공백만 있는 경우 포함)는 빈 슬라이스로, JSON 파싱에 실패하는 일반 텍스트·바이너리 바디는 앞뒤 공백만 제거한 원시 바이트로 안전하게 폴백했습니다. HTTP 전송 계층의 `User-Agent`, `Date`, `X-Request-ID` 같은 휘발성 헤더는 지문에서 제외해 프록시 경유 재시도가 오탐되지 않도록 했으며, 대신 `X-Tenant-ID` 헤더를 키 접두사(`tenant + ":" + rawKey`)로 결합해 멀티테넌트 간 키 충돌과 타 테넌트 지문 추측을 격리했습니다.

```go
// pkg/idem/fingerprint.go
package idem

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"strings"

	"github.com/gowebpki/jcs"
)

// ComputeFingerprint calculates a deterministic SHA-256 hash across HTTP method,
// path, and canonicalized body. If the body is valid JSON, object keys are sorted
// according to RFC 8785 (JCS) and redundant whitespace is eliminated.
func ComputeFingerprint(method, path string, body []byte) string {
	normMethod := strings.ToUpper(strings.TrimSpace(method))
	normPath := strings.TrimSpace(path)

	canonicalBody := canonicalizeBody(body)

	h := sha256.New()
	h.Write([]byte(normMethod))
	h.Write([]byte("\n"))
	h.Write([]byte(normPath))
	h.Write([]byte("\n"))
	h.Write(canonicalBody)

	return hex.EncodeToString(h.Sum(nil))
}

// canonicalizeBody formats JSON using RFC 8785 canonicalization (JCS).
// If the body is empty or not valid JSON, it returns the trimmed bytes.
func canonicalizeBody(body []byte) []byte {
	trimmed := bytes.TrimSpace(body)
	if len(trimmed) == 0 {
		return []byte{}
	}
	canonical, err := jcs.Transform(trimmed)
	if err != nil {
		return trimmed
	}
	return canonical
}
```

**2) `MemoryStore.TryAcquire`의 임계 구역 직렬화와 만료 레코드 선제 정리**

`MemoryStore`는 백그라운드 리퍼(`reaperLoop`)의 청소 주기를 기다리지 않고 `TryAcquire` 진입 시점에 즉시 `entry.record.IsExpired(now)`를 검사합니다. 만료된 레코드를 발견하면 `entry.closeDone()`으로 혹시 남아 있을 대기자를 깨운 뒤 맵에서 제거하고 곧바로 새 `StatusInFlight` 엔트리를 삽입하므로, 리퍼 주기와 무관하게 만료 키의 즉각적인 재사용이 보장됩니다. 또한 반환 시 `rec.Clone()`(`maps.Clone`, `bytes.Clone`)으로 방어적 복제를 수행해 호출측 고루틴과 내부 맵 간 데이터 경합을 차단합니다.

```go
// pkg/idem/memstore.go
package idem

import (
	"context"
	"time"
)

// TryAcquire atomically attempts to register an IN_FLIGHT record.
func (m *MemoryStore) TryAcquire(ctx context.Context, key, fingerprint string, ttl time.Duration) (AcquireResult, error) {
	m.mu.Lock()
	defer m.mu.Unlock()

	now := time.Now()
	entry, exists := m.entries[key]
	if exists && entry.record.IsExpired(now) {
		entry.closeDone()
		delete(m.entries, key)
		exists = false
	}

	if !exists {
		rec := &Record{
			Key:         key,
			Fingerprint: fingerprint,
			Status:      StatusInFlight,
			CreatedAt:   now,
			ExpiresAt:   now.Add(ttl),
		}
		m.entries[key] = &memEntry{record: rec, done: make(chan struct{})}
		return AcquireResult{Acquired: true, Record: rec.Clone()}, nil
	}

	if entry.record.Fingerprint != fingerprint {
		return AcquireResult{Record: entry.record.Clone()}, ErrFingerprintMismatch
	}

	res := AcquireResult{Record: entry.record.Clone()}
	if entry.record.Status == StatusInFlight {
		res.WaitCh = entry.done
	}
	return res, nil
}
```

**3) `PGStore.TryAcquire`의 `ON CONFLICT DO NOTHING` · `ErrNoRows` 재시도 · 조건부 Reclaim**

분산 환경에서는 별도 Redis Redlock 클러스터를 추가하는 대안을 기각하고 기존 PostgreSQL의 행 잠금과 B-Tree 고유 제약을 사용했습니다. `insertQuery`가 `rows == 0`을 반환해 `queryRecord`를 호출하는 찰나에 다른 노드가 `5xx` 복구 `Delete`나 만료 정리를 수행하면 `sql.ErrNoRows`가 발생할 수 있으므로, 이 경우 `TryAcquire`를 재귀적으로 1회 재시도해 선점 기회를 복구합니다. 반대로 기존 행이 남아 있고 `rec.IsExpired(now)`가 참이면 `WHERE idempotency_key = $1 AND expires_at <= $3` 조건부 `UPDATE`를 실행해 `reclaimed == 1`을 얻은 단일 세션만 락을 회수합니다.

```go
// pkg/idem/pgstore.go
package idem

import (
	"context"
	"database/sql"
	"errors"
	"time"
)

// TryAcquire atomically attempts to register an IN_FLIGHT record.
// If the key already exists, it inspects whether it is expired (reclaiming it),
// matches the fingerprint, or is currently in flight.
func (s *PGStore) TryAcquire(ctx context.Context, key string, fingerprint string, ttl time.Duration) (AcquireResult, error) {
	now := time.Now().UTC()
	expiresAt := now.Add(ttl)

	const insertQuery = `
INSERT INTO idempotency_keys (idempotency_key, fingerprint, status, created_at, expires_at)
VALUES ($1, $2, 'IN_FLIGHT', $3, $4)
ON CONFLICT (idempotency_key) DO NOTHING;
`

	res, err := s.db.ExecContext(ctx, insertQuery, key, fingerprint, now, expiresAt)
	if err != nil {
		return AcquireResult{}, err
	}

	rows, err := res.RowsAffected()
	if err != nil {
		return AcquireResult{}, err
	}

	if rows == 1 {
		// Successfully acquired distributed lock
		return AcquireResult{
			Acquired: true,
			Record: &Record{
				Key:         key,
				Fingerprint: fingerprint,
				Status:      StatusInFlight,
				CreatedAt:   now,
				ExpiresAt:   expiresAt,
			},
		}, nil
	}

	// Key already exists; query existing row
	rec, err := s.queryRecord(ctx, key)
	if err != nil {
		if errors.Is(err, sql.ErrNoRows) {
			// Row disappeared between insert and query (e.g. swept or deleted on 5xx)
			// Recursive retry once
			return s.TryAcquire(ctx, key, fingerprint, ttl)
		}
		return AcquireResult{}, err
	}

	// Check if existing record has expired or is stale in-flight
	if rec.IsExpired(now) {
		const reclaimQuery = `
UPDATE idempotency_keys
SET fingerprint = $2, status = 'IN_FLIGHT', status_code = 0, headers = '{}'::jsonb, body = NULL, created_at = $3, expires_at = $4
WHERE idempotency_key = $1 AND expires_at <= $3;
`
		reclaimRes, err := s.db.ExecContext(ctx, reclaimQuery, key, fingerprint, now, expiresAt)
		if err == nil {
			if reclaimed, _ := reclaimRes.RowsAffected(); reclaimed == 1 {
				return AcquireResult{
					Acquired: true,
					Record: &Record{
						Key:         key,
						Fingerprint: fingerprint,
						Status:      StatusInFlight,
						CreatedAt:   now,
						ExpiresAt:   expiresAt,
					},
				}, nil
			}
		}
	}

	// Payload tampering detection
	if rec.Fingerprint != fingerprint {
		return AcquireResult{
			Acquired: false,
			Record:   rec,
		}, ErrFingerprintMismatch
	}

	// In-flight follower: spawn lightweight polling channel
	if rec.Status == StatusInFlight {
		waitCh := s.watchCompletion(ctx, key)
		return AcquireResult{
			Acquired: false,
			Record:   rec,
			WaitCh:   waitCh,
		}, nil
	}

	// Completed
	return AcquireResult{
		Acquired: false,
		Record:   rec,
	}, nil
}
```

**4) `Guard.Wrap` 전체 경계 — 테넌트 격리, `io.NopCloser` 복원, `422` 지문 불일치 거절**

`pkg/idem/middleware.go`의 `Guard.Wrap`은 안전 메서드(`GET`/`HEAD`/`OPTIONS`)와 키 미포함 요청을 먼저 우회시킨 뒤, 테넌트 헤더 조합 → 바디 읽기 및 `io.NopCloser` 복원 → `ComputeFingerprint` → `TryAcquire` 순으로 진입 관문을 수행합니다.

```go
// pkg/idem/middleware.go
package idem

import (
	"bytes"
	"context"
	"io"
	"net/http"
	"strings"
	"time"
)

// Wrap returns an http.Handler that wraps next with idempotency enforcement.
func (g *Guard) Wrap(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, req *http.Request) {
		// 1. Safe methods bypass idempotency
		if req.Method == http.MethodGet || req.Method == http.MethodHead || req.Method == http.MethodOptions {
			next.ServeHTTP(w, req)
			return
		}

		// 2. Extract Idempotency-Key
		rawKey := strings.TrimSpace(req.Header.Get(g.headerName))
		if rawKey == "" {
			next.ServeHTTP(w, req)
			return
		}

		// 3. Resolve tenant-scoped key
		scopedKey := rawKey
		tenant := strings.TrimSpace(req.Header.Get(g.tenantHeader))
		if tenant != "" {
			scopedKey = tenant + ":" + rawKey
		} else if g.enforceTenant {
			http.Error(w, "missing required tenant header for idempotent request", http.StatusBadRequest)
			return
		}

		// 4. Read and restore request body
		var bodyBytes []byte
		if req.Body != nil {
			var err error
			bodyBytes, err = io.ReadAll(req.Body)
			if err != nil {
				http.Error(w, "failed to read request body", http.StatusBadRequest)
				return
			}
			req.Body = io.NopCloser(bytes.NewReader(bodyBytes))
		}

		// 5. Compute SHA-256 fingerprint
		fp := ComputeFingerprint(req.Method, req.URL.Path, bodyBytes)

		// 6. TryAcquire
		res, err := g.store.TryAcquire(req.Context(), scopedKey, fp, g.ttl)
		if err != nil {
			if err == ErrFingerprintMismatch || (res.Record != nil && res.Record.Fingerprint != fp) {
				g.metrics.MismatchTotal.Inc()
				w.Header().Set("X-Idempotent-Error", "fingerprint_mismatch")
				w.Header().Set("Content-Type", "application/json")
				w.WriteHeader(http.StatusUnprocessableEntity)
				_, _ = w.Write([]byte(`{"error":"idempotency key payload mismatch"}`))
				return
			}
			http.Error(w, "internal idempotency store error", http.StatusInternalServerError)
			return
		}

		// 7. Follower request handling (not acquired)
		if !res.Acquired {
			if res.Record != nil && res.Record.Status == StatusCompleted {
				g.replayResponse(w, res.Record)
				g.metrics.ReplayedTotal.Inc()
				return
			}

			if res.Record != nil && res.Record.Status == StatusInFlight {
				if g.waitPolicy == PolicyReject409 {
					g.metrics.ConflictTotal.Inc()
					w.Header().Set("Retry-After", "1")
					w.Header().Set("X-Idempotent-Status", "in_flight")
					http.Error(w, "conflict: in-flight request pending", http.StatusConflict)
					return
				}

				// PolicyWaitAndReplay
				waitCh := res.WaitCh
				if waitCh == nil {
					g.metrics.ConflictTotal.Inc()
					w.Header().Set("Retry-After", "1")
					http.Error(w, "conflict: in-flight request pending", http.StatusConflict)
					return
				}

				select {
				case <-waitCh:
					// Leader finished: re-query store
					rec, err := g.store.Get(req.Context(), scopedKey)
					if err != nil {
						// Leader failed (deleted on 5xx or panic)
						g.metrics.ConflictTotal.Inc()
						http.Error(w, "upstream leader failed, please retry", http.StatusServiceUnavailable)
						return
					}
					g.replayResponse(w, rec)
					g.metrics.ReplayedTotal.Inc()
					return
				case <-req.Context().Done():
					return
				case <-time.After(g.waitTimeout):
					g.metrics.ConflictTotal.Inc()
					http.Error(w, "idempotency wait timeout", http.StatusGatewayTimeout)
					return
				}
			}
		}

		// 8. Leader request execution
		defer func() {
			if r := recover(); r != nil {
				_ = g.store.Delete(context.Background(), scopedKey)
				g.metrics.ReleasedOnErrorTotal.Inc()
				panic(r)
			}
		}()

		rec := NewResponseRecorder(w, g.maxCaptureBytes)
		next.ServeHTTP(rec, req)

		statusCode := rec.StatusCode()
		if statusCode >= 500 {
			// Never cache 5xx server errors; release lock so clients can retry
			_ = g.store.Delete(context.Background(), scopedKey)
			g.metrics.ReleasedOnErrorTotal.Inc()
		} else {
			// Cache 2xx, 3xx, 4xx responses
			hdrs := rec.CapturedHeaders()
			body := rec.CapturedBody()
			_ = g.store.Complete(context.Background(), scopedKey, statusCode, hdrs, body, g.ttl)
			g.metrics.AcquiredTotal.Inc()
		}
	})
}
```

### 1.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지 없이 Go 표준 라이브러리만으로 RFC 8785 JCS 키 정렬·직렬화 규칙에 따른 SHA-256 지문 계산(`UseNumber` 정밀도 보존, 단일 JSON `io.EOF` 검증, 비-JSON 폴백), `io.NopCloser` 바디 복원, `TryAcquire` 원자적 선점·만료 탈환·테넌트 격리·`422` 차단을 구현하고 `func main()`에서 불변식을 검증합니다.

```go
package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
	"unicode/utf16"
)

var ErrMismatch = errors.New("fingerprint mismatch")

// canonicalizeJCS sorts JSON object keys by UTF-16 code units (RFC 8785)
// and emits compact JSON without HTML escaping, preserving large integers via json.Number.
func canonicalizeJCS(body []byte) []byte {
	trimmed := bytes.TrimSpace(body)
	if len(trimmed) == 0 {
		return []byte{}
	}

	dec := json.NewDecoder(bytes.NewReader(trimmed))
	dec.UseNumber()

	var val any
	if err := dec.Decode(&val); err != nil {
		return trimmed
	}
	var extra any
	if err := dec.Decode(&extra); err != io.EOF {
		return trimmed
	}

	var buf bytes.Buffer
	if err := writeCanonical(&buf, val); err != nil {
		return trimmed
	}
	return buf.Bytes()
}

func compareUTF16(a, b string) int {
	ua := utf16.Encode([]rune(a))
	ub := utf16.Encode([]rune(b))
	n := len(ua)
	if len(ub) < n {
		n = len(ub)
	}
	for i := 0; i < n; i++ {
		if ua[i] != ub[i] {
			if ua[i] < ub[i] {
				return -1
			}
			return 1
		}
	}
	if len(ua) < len(ub) {
		return -1
	}
	if len(ua) > len(ub) {
		return 1
	}
	return 0
}

func writeJSONString(buf *bytes.Buffer, s string) error {
	var tmp bytes.Buffer
	enc := json.NewEncoder(&tmp)
	enc.SetEscapeHTML(false)
	if err := enc.Encode(s); err != nil {
		return err
	}
	b := bytes.TrimSuffix(tmp.Bytes(), []byte("\n"))
	buf.Write(b)
	return nil
}

func writeCanonical(buf *bytes.Buffer, v any) error {
	switch x := v.(type) {
	case nil:
		buf.WriteString("null")
	case bool:
		if x {
			buf.WriteString("true")
		} else {
			buf.WriteString("false")
		}
	case json.Number:
		// Normalize exponential/fractional JSON numbers consistently when parseable as int64/float64.
		raw := x.String()
		if !strings.ContainsAny(raw, ".eE") {
			buf.WriteString(raw)
			return nil
		}
		f, err := strconv.ParseFloat(raw, 64)
		if err != nil {
			buf.WriteString(raw)
			return nil
		}
		buf.WriteString(strconv.FormatFloat(f, 'g', -1, 64))
	case string:
		return writeJSONString(buf, x)
	case []any:
		buf.WriteByte('[')
		for i, item := range x {
			if i > 0 {
				buf.WriteByte(',')
			}
			if err := writeCanonical(buf, item); err != nil {
				return err
			}
		}
		buf.WriteByte(']')
	case map[string]any:
		keys := make([]string, 0, len(x))
		for k := range x {
			keys = append(keys, k)
		}
		sort.Slice(keys, func(i, j int) bool {
			return compareUTF16(keys[i], keys[j]) < 0
		})
		buf.WriteByte('{')
		for i, k := range keys {
			if i > 0 {
				buf.WriteByte(',')
			}
			if err := writeJSONString(buf, k); err != nil {
				return err
			}
			buf.WriteByte(':')
			if err := writeCanonical(buf, x[k]); err != nil {
				return err
			}
		}
		buf.WriteByte('}')
	default:
		return fmt.Errorf("unsupported JSON token %T", v)
	}
	return nil
}

func computeFingerprint(method, path string, body []byte) string {
	h := sha256.New()
	h.Write([]byte(strings.ToUpper(strings.TrimSpace(method))))
	h.Write([]byte("\n"))
	h.Write([]byte(strings.TrimSpace(path)))
	h.Write([]byte("\n"))
	h.Write(canonicalizeJCS(body))
	return hex.EncodeToString(h.Sum(nil))
}

type lockEntry struct {
	fp        string
	status    string
	expiresAt time.Time
	done      chan struct{}
}

type atomicLockStore struct {
	mu      sync.Mutex
	entries map[string]*lockEntry
}

func newAtomicLockStore() *atomicLockStore {
	return &atomicLockStore{entries: make(map[string]*lockEntry)}
}

func (s *atomicLockStore) tryAcquire(key, fp string, now time.Time, ttl time.Duration) (acquired bool, reclaimed bool, err error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	e, ok := s.entries[key]
	if ok && !e.expiresAt.After(now) {
		close(e.done)
		delete(s.entries, key)
		ok = false
		reclaimed = true
	}
	if !ok {
		s.entries[key] = &lockEntry{
			fp:        fp,
			status:    "IN_FLIGHT",
			expiresAt: now.Add(ttl),
			done:      make(chan struct{}),
		}
		return true, reclaimed, nil
	}
	if e.fp != fp {
		return false, false, ErrMismatch
	}
	return false, false, nil
}

func main() {
	// 1. RFC 8785 JCS key order, whitespace, number representation, and precision
	j1 := []byte("{\n  \"currency\": \"KRW\",\n  \"amount\": 50000,\n  \"meta\": {\"tier\": \"vip\", \"order_id\": \"ORD-1\"}\n}")
	j2 := []byte(`{"meta":{"order_id":"ORD-1","tier":"vip"},"amount":5e4,"currency":"KRW"}`)
	if computeFingerprint("post", "/v1/charges", j1) != computeFingerprint("POST", "/v1/charges", j2) {
		panic("JCS canonicalization failed to match semantically equivalent JSON")
	}

	// Large int64 precision (> 2^53) must not collide
	bigA := []byte(`{"id":9007199254740992}`)
	bigB := []byte(`{"id":9007199254740993}`)
	if computeFingerprint("POST", "/v1/items", bigA) == computeFingerprint("POST", "/v1/items", bigB) {
		panic("64-bit integer precision lost during canonicalization")
	}

	// Trailing multi-JSON payload must fall back to raw trimmed bytes and differ from single JSON
	single := []byte(`{"a":1}`)
	trailing := []byte(`{"a":1} {"b":2}`)
	if computeFingerprint("POST", "/v1/x", single) == computeFingerprint("POST", "/v1/x", trailing) {
		panic("trailing extra JSON document was silently ignored")
	}

	// 2. Atomic TryAcquire under 50-goroutine contention + 422 mismatch + tenant scoping + reclaim
	store := newAtomicLockStore()
	fp := computeFingerprint("POST", "/v1/charges", j1)
	now := time.Unix(1_700_000_000, 0).UTC()

	var wg sync.WaitGroup
	var winners atomic.Int32
	for i := 0; i < 50; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			acq, _, err := store.tryAcquire("tenantA:k-1", fp, now, 30*time.Second)
			if err != nil {
				panic(err)
			}
			if acq {
				winners.Add(1)
			}
		}()
	}
	wg.Wait()
	if winners.Load() != 1 {
		panic(fmt.Sprintf("expected exactly 1 leader, got %d", winners.Load()))
	}

	// Same key + different tenant must acquire independently
	acqB, _, err := store.tryAcquire("tenantB:k-1", fp, now, 30*time.Second)
	if err != nil || !acqB {
		panic("tenant isolation failed for same raw Idempotency-Key")
	}

	// Expired lock reclaim under contention: only 1 contender reclaims
	var reclaimWinners atomic.Int32
	expiredAt := now.Add(31 * time.Second)
	for i := 0; i < 20; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			acq, _, err := store.tryAcquire("tenantA:k-1", fp, expiredAt, 30*time.Second)
			if err != nil {
				panic(err)
			}
			if acq {
				reclaimWinners.Add(1)
			}
		}()
	}
	wg.Wait()
	if reclaimWinners.Load() != 1 {
		panic(fmt.Sprintf("expected exactly 1 reclaim winner, got %d", reclaimWinners.Load()))
	}

	// 3. HTTP io.NopCloser body restoration + 422 fingerprint mismatch
	var downstreamSeen string
	handler := http.HandlerFunc(func(w http.ResponseWriter, req *http.Request) {
		tenant := strings.TrimSpace(req.Header.Get("X-Tenant-ID"))
		scopedKey := tenant + ":" + strings.TrimSpace(req.Header.Get("Idempotency-Key"))
		raw, err := io.ReadAll(req.Body)
		if err != nil {
			panic(err)
		}
		req.Body = io.NopCloser(bytes.NewReader(raw))

		reqFP := computeFingerprint(req.Method, req.URL.Path, raw)
		_, _, acqErr := store.tryAcquire(scopedKey, reqFP, expiredAt.Add(time.Second), 30*time.Second)
		if errors.Is(acqErr, ErrMismatch) {
			w.Header().Set("X-Idempotent-Error", "fingerprint_mismatch")
			w.WriteHeader(http.StatusUnprocessableEntity)
			return
		}
		restored, _ := io.ReadAll(req.Body)
		downstreamSeen = string(restored)
		w.WriteHeader(http.StatusOK)
	})

	reqOK := httptest.NewRequest(http.MethodPost, "/v1/charges", bytes.NewBufferString(`{"amount":100}`))
	reqOK.Header.Set("X-Tenant-ID", "t-9")
	reqOK.Header.Set("Idempotency-Key", "k-body")
	recOK := httptest.NewRecorder()
	handler.ServeHTTP(recOK, reqOK)
	if recOK.Code != http.StatusOK || downstreamSeen != `{"amount":100}` {
		panic("downstream failed to read restored request body")
	}

	reqTamper := httptest.NewRequest(http.MethodPost, "/v1/charges", bytes.NewBufferString(`{"amount":999}`))
	reqTamper.Header.Set("X-Tenant-ID", "t-9")
	reqTamper.Header.Set("Idempotency-Key", "k-body")
	recTamper := httptest.NewRecorder()
	handler.ServeHTTP(recTamper, reqTamper)
	if recTamper.Code != http.StatusUnprocessableEntity || recTamper.Header().Get("X-Idempotent-Error") != "fingerprint_mismatch" {
		panic(fmt.Sprintf("expected 422 mismatch, got %d", recTamper.Code))
	}

	fmt.Println("ch1 verify ok")
}
```

### 1.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `PGStore.TryAcquire`에서 `INSERT ... ON CONFLICT DO NOTHING`이 `rows == 0`을 반환한 직후 `queryRecord`가 `sql.ErrNoRows`를 돌려주면 왜 1회 재귀 재시도를 수행합니까?**
>   **A.** `INSERT`와 `queryRecord` 사이의 짧은 간격에 기존 리더가 `5xx` 복구 `Delete`를 실행하거나 `SweepExpired`가 만료 행을 삭제할 수 있습니다. 이때 `sql.ErrNoRows`를 실패로 바로 반환하면 정상 요청이 거절되므로, 1회 재시도를 통해 현재 요청이 새 리더로 선점할 수 있도록 복구합니다.
> - **Q. 요청 지문 계산에서 `User-Agent`, `Date`, `X-Request-ID` 같은 요청 헤더를 제외하고 `Method`·`Path`·`CanonicalBody`만 해시하는 이유는 무엇입니까?**
>   **A.** 네트워크 재시도 시 클라이언트의 타임스탬프나 트레이스 헤더, 경유 프록시 헤더가 바뀔 수 있어 이를 해시에 넣으면 정상 재시도가 `422`로 차단됩니다. 대신 멀티테넌트 격리가 필요한 경우 `X-Tenant-ID`를 `scopedKey`(`tenant:key`)의 네임스페이스로 분리해 타 테넌트 키 충돌을 막습니다.
> - **Q. `PGStore.TryAcquire`가 만료 탈환 쿼리에 `WHERE idempotency_key = $1 AND expires_at <= $3` 조건을 붙이는 이유는 무엇입니까?**
>   **A.** 만료된 좀비 락을 발견한 여러 서버 인스턴스가 동시에 탈환 `UPDATE`를 발행할 때, 가장 먼저 도달한 단 한 세션만 `expires_at <= $3`을 만족해 `RowsAffected() == 1`을 얻고 즉시 `expires_at`을 미래 시각(`$4`)으로 밀어 후속 세션의 이중 탈환을 차단하기 위함입니다.
> - **Q. `Guard.Wrap`에서 요청 바디를 읽은 직후 왜 `io.NopCloser(bytes.NewReader(bodyBytes))`로 다시 감쌉니까?**
>   **A.** `http.Request.Body`는 한 번 소비하면 되감을 수 없는 단방향 스트림이므로, 지문 해시를 위해 `io.ReadAll`을 호출한 뒤 복원하지 않으면 업스트림 핸들러나 `httputil.ReverseProxy`가 빈 바디를 전달받게 됩니다.

**운영 한계:**
- `Guard.Wrap` 내부의 `io.ReadAll(req.Body)`는 자체 바이트 상한을 두지 않으므로, 악의적인 수백 MB 요청 바디에 의한 메모리 고갈을 막으려면 앞단 라우터나 `http.MaxBytesReader` 래퍼에서 요청 본문 상한을 먼저 강제해야 합니다.
- `PGStore.TryAcquire`는 PostgreSQL 서버의 `NOW()`가 아닌 Go 애플리케이션의 `time.Now().UTC()`를 인자로 전달하므로, 다중 노드 간 NTP 시각 오차가 TTL보다 크게 벌어지면 아직 유효한 락이 만료된 것으로 판정되어 탈환될 수 있습니다.

---

<a id="ch2-inflight-broadcast-and-recorder"></a>
## 2장. In-Flight 채널 브로드캐스트 응답 공유와 MaxCaptureBytes 응답 레코더

### 2.1 문제 정의와 기저 런타임·시스템 원리

선행 리더 요청이 업스트림과 통신하는 수십 밀리초~수 초 동안 동일한 `Idempotency-Key`와 동일한 지문으로 도착한 팔로워 요청을 안전하고 저지연으로 처리하려면 두 가지 장치가 맞물려야 합니다.

- **`close(done)` 채널 브로드캐스트와 `select` 다중 대기:** Go 런타임에서 닫힌 채널(`<-waitCh`)을 수신하는 연산은 블록되지 않고 즉시 제로 값을 반환하며, 채널 구조체(`runtime.hchan`)의 대기 고루틴 큐(`recvq`의 `sudog` 리스트)에 매달린 모든 고루틴을 한 번의 `close`로 깨웁니다([Go 언어](../languages/go.md#hchan-ring-buffer-sudog-and-close)). `sync.Cond`와 달리 Go 채널은 `select` 문 안에서 `<-waitCh`(리더 완료), `<-req.Context().Done()`(클라이언트 연결 끊김), `<-time.After(g.waitTimeout)`(최대 대기 타임아웃) 세 가지 이벤트를 비차단으로 합성할 수 있습니다([Go 언어](../languages/go.md#selectgo-fairness-and-nil-channel)). 단, 이미 닫힌 채널을 다시 닫으면 런타임 패닉이 발생하므로 `MemoryStore`는 `m.mu` 보호 하에 `memEntry.closed` 불리언 가드(`closeDone`)를 둡니다.
- **인메모리 브로드캐스트 vs 분산 폴링(`watchCompletion`):** 단일 프로세스 `MemoryStore`는 0ms 지연으로 대기자 전원을 깨우지만, 다중 인스턴스가 공유하는 `PGStore`는 메모리를 공유하지 않으므로 `watchCompletion` 보조 고루틴이 `pollInterval`(기본 `50ms`) 주기로 `queryRecord`를 조회하다가 `StatusCompleted`, 만료, 또는 행 삭제(`err != nil`)가 관측되면 `defer close(ch)`로 채널을 닫아 동일한 `WaitCh` 인터페이스를 맞춥니다.
- **`httpsnoop` 기반 `ResponseRecorder`와 선택 인터페이스 보존:** 단순히 `http.ResponseWriter`의 `Header`, `WriteHeader`, `Write` 세 메서드만 구현한 래퍼는 Go 표준 `net/http`의 선택 인터페이스(`http.Flusher`, `io.ReaderFrom`, `http.Hijacker`)를 가려 SSE 스트리밍이나 `http.ResponseController` 기반 제어를 깨뜨립니다([Go 언어](../languages/go.md#response-writer-unwrap-and-header-commit)). `ResponseRecorder`는 `felixge/httpsnoop.Wrap`을 임베딩해 기반 `ResponseWriter`가 구현한 선택 인터페이스를 그대로 유지하면서, `Flush()`와 `Unwrap()`을 명시 제공하고, `maxCaptureBytes`(기본 `1 MiB`)를 초과하는 응답 바디는 `overflow = true`로 버퍼 적재만 중단한 채 클라이언트 스트림에는 계속 기록(`next(p)`)합니다.
- **Hop-by-Hop 헤더 제거와 불변 복제:** `Connection`, `Transfer-Encoding`, `Trailer`, `Upgrade`는 직전 TCP/HTTP 홉에만 유효한 전송 제어 헤더이므로 `CapturedHeaders()`에서 걸러내고, 저장·재생 시에는 `maps.Clone`과 `bytes.Clone`으로 슬라이스·맵 앨리어싱에 의한 데이터 경합을 제거합니다.

### 2.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) `WaitCh` 채널이 `Record`를 직접 실어 나르지 않고 완료 신호만 전파하는 이유**

`chan *Record`로 결과를 직접 보내면 `Store.Delete`나 `SweepExpired`가 호출된 실패 경로에서 모든 팔로워 수만큼 채널에 값을 넣어야 하거나, 단일 버퍼 채널의 경우 첫 수신자만 값을 꺼내고 나머지가 멈추는 문제가 생깁니다. `idemguard`는 `chan struct{}`를 **상태 전이 완료 신호(브로드캐스트 배리어)**로만 사용하고, `<-waitCh`에서 깨어난 팔로워가 `g.store.Get(req.Context(), scopedKey)`를 조회하도록 분리했습니다. 그 결과 리더가 성공(`Complete`)했으면 즉시 캐시 응답(`X-Idempotent-Replayed: true`)을 재생하고, 리더가 `5xx`/패닉으로 실패(`Delete`)해 `Get`이 `ErrNotFound`를 반환하면 즉시 `503 Service Unavailable`로 재시도를 유도합니다.

```go
// pkg/idem/memstore.go
package idem

import (
	"context"
	"time"
)

func (e *memEntry) closeDone() {
	if !e.closed {
		close(e.done)
		e.closed = true
	}
}

// Complete transitions an IN_FLIGHT record to COMPLETED and unblocks waiters.
func (m *MemoryStore) Complete(ctx context.Context, key string, statusCode int, headers map[string]string, body []byte, ttl time.Duration) error {
	m.mu.Lock()
	defer m.mu.Unlock()

	entry, exists := m.entries[key]
	if !exists {
		return ErrNotFound
	}

	entry.record.Status = StatusCompleted
	entry.record.StatusCode = statusCode
	entry.record.Headers = headers
	entry.record.Body = body
	entry.record.ExpiresAt = time.Now().Add(ttl)
	entry.closeDone()
	return nil
}
```

**2) `PGStore.watchCompletion`의 컨텍스트·종료 채널 3중 탈출 경로**

```go
// pkg/idem/pgstore.go
package idem

import (
	"context"
	"time"
)

func (s *PGStore) watchCompletion(ctx context.Context, key string) <-chan struct{} {
	ch := make(chan struct{})
	go func() {
		ticker := time.NewTicker(s.pollInterval)
		defer ticker.Stop()
		defer close(ch)

		for {
			select {
			case <-s.stopCh:
				return
			case <-ctx.Done():
				return
			case <-ticker.C:
				rec, err := s.queryRecord(ctx, key)
				if err != nil {
					// Row deleted (e.g. 5xx failure) or query failed
					return
				}
				if rec.Status == StatusCompleted || rec.IsExpired(time.Now().UTC()) {
					return
				}
			}
		}
	}()
	return ch
}
```

**3) `ResponseRecorder` 상한 버퍼링과 `Record.Clone`/`ReplayTo` 재생 계약**

```go
// pkg/idem/recorder.go
package idem

import (
	"bytes"
	"net/http"
	"strings"

	"github.com/felixge/httpsnoop"
)

// DefaultMaxCaptureBytes limits response body buffering to 1MB.
const DefaultMaxCaptureBytes = 1024 * 1024

// ResponseRecorder intercepts and captures response status code, headers, and body.
type ResponseRecorder struct {
	http.ResponseWriter
	underlying      http.ResponseWriter
	statusCode      int
	writtenHeader   bool
	body            bytes.Buffer
	maxCaptureBytes int
	overflow        bool
}

// NewResponseRecorder wraps w and limits captured body bytes to maxCaptureBytes.
func NewResponseRecorder(w http.ResponseWriter, maxCaptureBytes int) *ResponseRecorder {
	if maxCaptureBytes <= 0 {
		maxCaptureBytes = DefaultMaxCaptureBytes
	}
	rec := &ResponseRecorder{
		underlying:      w,
		statusCode:      http.StatusOK,
		maxCaptureBytes: maxCaptureBytes,
	}
	rec.ResponseWriter = httpsnoop.Wrap(w, httpsnoop.Hooks{
		WriteHeader: func(next httpsnoop.WriteHeaderFunc) httpsnoop.WriteHeaderFunc {
			return func(code int) {
				if !rec.writtenHeader {
					rec.statusCode = code
					rec.writtenHeader = true
				}
				next(code)
			}
		},
		Write: func(next httpsnoop.WriteFunc) httpsnoop.WriteFunc {
			return func(p []byte) (int, error) {
				if !rec.writtenHeader {
					rec.writtenHeader = true
				}
				if !rec.overflow {
					remaining := rec.maxCaptureBytes - rec.body.Len()
					if remaining >= len(p) {
						rec.body.Write(p)
					} else {
						if remaining > 0 {
							rec.body.Write(p[:remaining])
						}
						rec.overflow = true
					}
				}
				return next(p)
			}
		},
	})
	return rec
}

// Flush forwards flush requests to the underlying writer if it implements http.Flusher.
func (r *ResponseRecorder) Flush() {
	if flusher, ok := r.underlying.(http.Flusher); ok {
		flusher.Flush()
	}
}

// Unwrap returns the underlying ResponseWriter.
func (r *ResponseRecorder) Unwrap() http.ResponseWriter {
	return r.underlying
}

// CapturedHeaders extracts single-value headers suitable for idempotency persistence,
// filtering out hop-by-hop transport headers.
func (r *ResponseRecorder) CapturedHeaders() map[string]string {
	h := r.Header()
	out := make(map[string]string, len(h))
	for k, vals := range h {
		lower := strings.ToLower(k)
		if lower == "connection" || lower == "transfer-encoding" || lower == "trailer" || lower == "upgrade" {
			continue
		}
		if len(vals) > 0 {
			out[k] = strings.Join(vals, ", ")
		}
	}
	return out
}
```

```go
// pkg/idem/record.go
package idem

import (
	"bytes"
	"maps"
	"net/http"
)

// Clone returns a deep copy of the Record.
func (r *Record) Clone() *Record {
	if r == nil {
		return nil
	}
	cp := *r
	cp.Headers = maps.Clone(r.Headers)
	cp.Body = bytes.Clone(r.Body)
	return &cp
}

// ReplayTo writes the cached response headers, status code, and body to w.
func (r *Record) ReplayTo(w http.ResponseWriter) {
	for k, v := range r.Headers {
		w.Header().Set(k, v)
	}
	w.Header().Set("X-Idempotent-Replayed", "true")
	w.WriteHeader(r.StatusCode)
	if len(r.Body) > 0 {
		_, _ = w.Write(r.Body)
	}
}
```

### 2.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지 없이 Go 표준 라이브러리(`net/http`, `net/http/httptest`, `sync`, `sync/atomic`, `bytes`, `maps`)만으로 `close(done)` 브로드캐스트 저장소, `MaxCaptureBytes` 상한 `ResponseRecorder`, `PolicyWaitAndReplay`·`PolicyReject409` 분기를 재구현하고 50개 고루틴 동시 요청 시 핸들러 단 1회 실행 및 49건 응답 재전송을 검증합니다.

```go
package main

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"maps"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

var errNotFound = errors.New("not found")

type record struct {
	status     string
	statusCode int
	headers    map[string]string
	body       []byte
}

func (r *record) clone() *record {
	if r == nil {
		return nil
	}
	cp := *r
	cp.headers = maps.Clone(r.headers)
	cp.body = bytes.Clone(r.body)
	return &cp
}

func (r *record) replayTo(w http.ResponseWriter) {
	for k, v := range r.headers {
		w.Header().Set(k, v)
	}
	w.Header().Set("X-Idempotent-Replayed", "true")
	w.WriteHeader(r.statusCode)
	if len(r.body) > 0 {
		_, _ = w.Write(r.body)
	}
}

type memEntry struct {
	rec    *record
	done   chan struct{}
	closed bool
}

func (e *memEntry) closeDone() {
	if !e.closed {
		close(e.done)
		e.closed = true
	}
}

type broadcastStore struct {
	mu      sync.Mutex
	entries map[string]*memEntry
}

func newBroadcastStore() *broadcastStore {
	return &broadcastStore{entries: make(map[string]*memEntry)}
}

func (s *broadcastStore) tryAcquire(key string) (acquired bool, rec *record, waitCh <-chan struct{}) {
	s.mu.Lock()
	defer s.mu.Unlock()

	e, ok := s.entries[key]
	if !ok {
		r := &record{status: "IN_FLIGHT"}
		s.entries[key] = &memEntry{rec: r, done: make(chan struct{})}
		return true, r.clone(), nil
	}
	if e.rec.status == "IN_FLIGHT" {
		return false, e.rec.clone(), e.done
	}
	return false, e.rec.clone(), nil
}

func (s *broadcastStore) complete(key string, code int, hdrs map[string]string, body []byte) {
	s.mu.Lock()
	defer s.mu.Unlock()

	e, ok := s.entries[key]
	if !ok {
		return
	}
	e.rec.status = "COMPLETED"
	e.rec.statusCode = code
	e.rec.headers = maps.Clone(hdrs)
	e.rec.body = bytes.Clone(body)
	e.closeDone()
}

func (s *broadcastStore) get(key string) (*record, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	e, ok := s.entries[key]
	if !ok {
		return nil, errNotFound
	}
	return e.rec.clone(), nil
}

type stdRecorder struct {
	underlying    http.ResponseWriter
	statusCode    int
	wroteHeader   bool
	body          bytes.Buffer
	maxCapture    int
	overflow      bool
}

func newStdRecorder(w http.ResponseWriter, maxCapture int) *stdRecorder {
	return &stdRecorder{
		underlying: w,
		statusCode: http.StatusOK,
		maxCapture: maxCapture,
	}
}

func (r *stdRecorder) Header() http.Header { return r.underlying.Header() }

func (r *stdRecorder) WriteHeader(code int) {
	if !r.wroteHeader {
		r.statusCode = code
		r.wroteHeader = true
		r.underlying.WriteHeader(code)
	}
}

func (r *stdRecorder) Write(p []byte) (int, error) {
	if !r.wroteHeader {
		r.WriteHeader(http.StatusOK)
	}
	if !r.overflow {
		rem := r.maxCapture - r.body.Len()
		if rem >= len(p) {
			r.body.Write(p)
		} else {
			if rem > 0 {
				r.body.Write(p[:rem])
			}
			r.overflow = true
		}
	}
	return r.underlying.Write(p)
}

func (r *stdRecorder) Flush() {
	if fl, ok := r.underlying.(http.Flusher); ok {
		fl.Flush()
	}
}

func (r *stdRecorder) Unwrap() http.ResponseWriter { return r.underlying }

func (r *stdRecorder) capturedHeaders() map[string]string {
	out := make(map[string]string)
	for k, vals := range r.Header() {
		low := strings.ToLower(k)
		if low == "connection" || low == "transfer-encoding" || low == "trailer" || low == "upgrade" {
			continue
		}
		if len(vals) > 0 {
			out[k] = strings.Join(vals, ", ")
		}
	}
	return out
}

func wrapMiddleware(store *broadcastStore, reject409 bool, waitTimeout time.Duration, maxCapture int, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, req *http.Request) {
		key := req.Header.Get("Idempotency-Key")
		if key == "" {
			next.ServeHTTP(w, req)
			return
		}
		acq, rec, waitCh := store.tryAcquire(key)
		if !acq {
			if rec != nil && rec.status == "COMPLETED" {
				rec.replayTo(w)
				return
			}
			if reject409 || waitCh == nil {
				w.Header().Set("Retry-After", "1")
				w.Header().Set("X-Idempotent-Status", "in_flight")
				http.Error(w, "conflict", http.StatusConflict)
				return
			}
			select {
			case <-waitCh:
				latest, err := store.get(key)
				if err != nil {
					http.Error(w, "leader failed", http.StatusServiceUnavailable)
					return
				}
				latest.replayTo(w)
				return
			case <-req.Context().Done():
				return
			case <-time.After(waitTimeout):
				http.Error(w, "timeout", http.StatusGatewayTimeout)
				return
			}
		}

		rr := newStdRecorder(w, maxCapture)
		next.ServeHTTP(rr, req)
		store.complete(key, rr.statusCode, rr.capturedHeaders(), rr.body.Bytes())
	})
}

func main() {
	// 1. 50-goroutine simultaneous contention: handler executes once, 49 followers get replayed body
	store := newBroadcastStore()
	var execCount atomic.Int32
	upstream := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		execCount.Add(1)
		time.Sleep(25 * time.Millisecond)
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"order_id":"ORD-999","status":"PAID"}`))
	})
	wrapped := wrapMiddleware(store, false, 2*time.Second, 1024*1024, upstream)

	const n = 50
	recorders := make([]*httptest.ResponseRecorder, n)
	var wg sync.WaitGroup
	wg.Add(n)
	for i := 0; i < n; i++ {
		idx := i
		go func() {
			defer wg.Done()
			req := httptest.NewRequest(http.MethodPost, "/v1/orders", bytes.NewBufferString(`{"amount":50000}`))
			req.Header.Set("Idempotency-Key", "shared-50")
			rec := httptest.NewRecorder()
			wrapped.ServeHTTP(rec, req)
			recorders[idx] = rec
		}()
	}
	wg.Wait()

	if execCount.Load() != 1 {
		panic(fmt.Sprintf("expected 1 upstream execution, got %d", execCount.Load()))
	}
	replayed := 0
	for i, rec := range recorders {
		if rec.Code != http.StatusOK || rec.Body.String() != `{"order_id":"ORD-999","status":"PAID"}` {
			panic(fmt.Sprintf("client %d unexpected response %d %q", i, rec.Code, rec.Body.String()))
		}
		if rec.Header().Get("X-Idempotent-Replayed") == "true" {
			replayed++
		}
	}
	if replayed != n-1 {
		panic(fmt.Sprintf("expected %d replayed responses, got %d", n-1, replayed))
	}

	// 2. PolicyReject409 returns 409 Conflict + Retry-After: 1 while leader is in flight
	store409 := newBroadcastStore()
	started := make(chan struct{})
	release := make(chan struct{})
	slow := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		close(started)
		<-release
		w.WriteHeader(http.StatusCreated)
	})
	wrapped409 := wrapMiddleware(store409, true, time.Second, 1024, slow)
	var wg409 sync.WaitGroup
	wg409.Add(1)
	go func() {
		defer wg409.Done()
		req := httptest.NewRequest(http.MethodPost, "/pay", nil)
		req.Header.Set("Idempotency-Key", "k-409")
		wrapped409.ServeHTTP(httptest.NewRecorder(), req)
	}()
	<-started
	reqF := httptest.NewRequest(http.MethodPost, "/pay", nil)
	reqF.Header.Set("Idempotency-Key", "k-409")
	recF := httptest.NewRecorder()
	wrapped409.ServeHTTP(recF, reqF)
	if recF.Code != http.StatusConflict || recF.Header().Get("Retry-After") != "1" {
		panic(fmt.Sprintf("expected 409 + Retry-After:1, got %d", recF.Code))
	}
	close(release)
	wg409.Wait()

	// 3. MaxCaptureBytes overflow guard + http.ResponseController Flush/Unwrap + hop-by-hop strip
	rawRec := httptest.NewRecorder()
	rr := newStdRecorder(rawRec, 8)
	rr.Header().Set("Connection", "keep-alive")
	rr.Header().Set("Transfer-Encoding", "chunked")
	rr.Header().Set("X-Custom", "kept")
	rr.WriteHeader(http.StatusAccepted)
	_, _ = rr.Write([]byte("0123456789abcdefghij"))
	if err := http.NewResponseController(rr).Flush(); err != nil {
		panic(err)
	}
	if !rawRec.Flushed || !rr.overflow {
		panic("expected underlying Flusher and overflow=true")
	}
	if rawRec.Body.String() != "0123456789abcdefghij" || rr.body.String() != "01234567" {
		panic("streamed body vs capped capture mismatch")
	}
	hdrs := rr.capturedHeaders()
	if _, hasConn := hdrs["Connection"]; hasConn || hdrs["X-Custom"] != "kept" {
		panic("hop-by-hop header filter failed")
	}

	_ = context.Background()
	fmt.Println("ch2 verify ok")
}
```

### 2.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `MemoryStore`가 `sync.Cond` 대신 `close(done)` 채널 브로드캐스트를 채택한 이유는 무엇입니까?**
>   **A.** `sync.Cond.Wait()`는 단일 블로킹 호출이라 HTTP 요청의 `req.Context().Done()`(클라이언트 연결 끊김)이나 `time.After(g.waitTimeout)` 타이머와 함께 기다릴 수 없습니다. `chan struct{}`는 `select` 블록 안에서 취소·타임아웃·완료 신호를 단일 구문으로 합성할 수 있습니다.
> - **Q. 팔로워가 `<-waitCh`에서 깨어난 뒤 왜 채널에서 결과를 받지 않고 `g.store.Get`을 다시 호출합니까?**
>   **A.** `close(done)`은 성공(`Complete`)뿐 아니라 `5xx`/패닉(`Delete`)과 TTL 만료(`SweepExpired`)에서도 동일하게 호출되는 범용 배리어입니다. 깨어난 뒤 `store.Get`을 호출하면 성공 시에는 캐시 레코드를 재생하고, 실패 시에는 `ErrNotFound`를 감지해 `503 Service Unavailable`로 안전하게 분기합니다.
> - **Q. `ResponseRecorder`가 `httpsnoop.Wrap`과 `Flush()`, `Unwrap()`을 함께 구현하는 이유는 무엇입니까?**
>   **A.** `httpsnoop.Wrap`이 기반 `ResponseWriter`의 선택 인터페이스 조합을 보존하더라도, `ResponseController`나 직접 타입 단언(`w.(http.Flusher)`) 경로에서 래퍼 체인을 벗기거나 즉시 플러시하려면 `Unwrap()`과 `Flush()`가 명확히 노출되어야 하기 때문입니다.
> - **Q. `CapturedHeaders()`에서 `Connection`, `Transfer-Encoding`, `Trailer`, `Upgrade`를 제외하는 이유는 무엇입니까?**
>   **A.** 이들은 단일 전송 링크(홉)에만 적용되는 Hop-by-Hop 헤더이므로, 캐시된 응답과 함께 후속 클라이언트 연결로 그대로 재생하면 HTTP 파서가 청크 경계나 연결 종료 상태를 잘못 해석합니다.

**운영 한계:**
- `ResponseRecorder`는 `maxCaptureBytes` 초과 시 `overflow = true`를 기록해 메모리 버퍼링을 멈추지만, 현재 `Guard.Wrap`의 완료 분기(`middleware.go:296-302`)는 `rec.IsOverflow()`를 확인하지 않고 `rec.CapturedBody()`를 그대로 `Complete`에 저장합니다. 따라서 `1 MiB`를 넘는 응답을 반환하는 변이 API에는 미들웨어를 제외하거나 `overflow` 시 `Delete`로 캐시를 건너뛰는 정책 보완이 필요합니다.
- `PGStore`의 `watchCompletion`은 `pollInterval`(기본 `50ms`)마다 `SELECT` 쿼리를 실행하므로, 동일 키 동시 대기가 대규모로 몰리면 PostgreSQL 읽기 부하와 최대 `50ms`의 폴링 꼬리 지연이 발생합니다.

---

<a id="ch3-failure-recovery-l7-proxy-and-race"></a>
## 3장. 5xx·패닉 시 잠금 즉시 회수, L7 프록시 데몬 및 고경합 레이스 검증

### 3.1 문제 정의와 기저 런타임·시스템 원리

리더 요청이 일시적 인프라 장애로 실패했을 때 잠금을 방치하거나 실패 응답을 저장하면 멱등성 계층 자체가 서비스 가용성을 깎아먹는 병목이 됩니다.

- **`5xx` 비캐시와 `4xx` 캐시의 의미론적 경계:** `400 Bad Request`나 `404 Not Found` 같은 `4xx` 응답은 잘못된 입력이나 부재한 리소스에 대한 결정론적 비즈니스 결과이므로 `COMPLETED`로 캐싱해 중복 검증 부하를 줄입니다. 반대로 `5xx` 서버 오류나 핸들러 `panic`은 일시적 DB 타임아웃이나 미처리 예외이므로, `Guard.Wrap`은 `defer` 복구 블록과 `statusCode >= 500` 분기에서 `Store.Delete`를 호출해 `IN_FLIGHT` 잠금을 즉시 회수하고 `ReleasedOnErrorTotal` 메트릭을 증가시킵니다.
- **`context.Background()`를 이용한 완료·해제 수명 분리:** 리더 핸들러가 업스트림 결제를 커밋했거나 `panic`으로 되감기는 도중에 클라이언트가 소켓을 끊어 `req.Context()`가 취소될 수 있습니다. 만약 `Store.Complete`나 `Store.Delete`에 취소된 `req.Context()`를 그대로 전달하면 저장소 쓰기가 실패해 `IN_FLIGHT` 잠금이 TTL 만료 시점까지 고착됩니다([Go 언어](../languages/go.md#context-cancellation-tree-and-without-cancel)). 따라서 상태 확정은 반드시 `context.Background()`로 실행합니다.
- **패닉 재전파(`panic(r)`) 규율:** `Guard.Wrap`의 `defer`는 `recover()`로 패닉을 가로채 `Store.Delete`로 락을 지운 뒤, 응답을 임의로 작성해 삼키지 않고 `panic(r)`로 다시 던집니다. 덕분에 상위 애플리케이션의 패닉 복구·스택 트레이스 로깅 미들웨어 계약이 온전히 유지됩니다.
- **L7 리버스 프록시 데몬과 무중단 드레인:** `cmd/idemguard/main.go`는 비-Go 서비스 앞단에 사이드카로 배치할 수 있는 L7 프록시입니다. `/healthz`와 `/metrics`는 `http.ServeMux`에서 `Guard.Wrap(proxy)` 바깥에 등록해 주기적 헬스 프로브와 Prometheus 스크래핑이 멱등 저장소를 오염시키지 않게 하며, `Guard`마다 독립 `prometheus.NewRegistry()`를 생성해 테스트·멀티 인스턴스 메트릭 등록 충돌을 막습니다. 종료 시에는 `signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)`로 시그널을 수신해 10초 `server.Shutdown` 드레인을 수행합니다([Go 언어](../languages/go.md#signal-notify-context-and-graceful-drain)).
- **`-race` 동시성 검증과 슬라이스 인덱스 격리:** `go test -race ./...` 실행 시 50개 고루틴이 공용 슬라이스에 `append`하면 테스트 코드 자체에서 `DATA RACE`가 발생합니다([Go 언어](../languages/go.md#go-memory-model-and-race-detector)). `pkg/idem/middleware_test.go`는 `make([]*httptest.ResponseRecorder, concurrentClients)`로 슬라이스를 사전 할당해 고루틴마다 고유 인덱스 `recorders[idx]`에만 기록하게 격리했습니다.

### 3.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) `MemoryStore.Delete`·`SweepExpired`의 동시 대기자 깨움과 리퍼 수명 제어**

`MemoryStore.Delete`와 `SweepExpired` 모두 `m.mu.Lock()` 내부에서 반드시 `entry.closeDone()`을 먼저 호출한 뒤 `delete(m.entries, key)`를 수행합니다. 덕분에 리더가 `5xx`나 패닉으로 실패한 즉시 대기 중이던 팔로워들이 `waitTimeout`(기본 5초)을 기다리지 않고 곧바로 깨어나 `503 Service Unavailable`을 반환하고 재시도할 수 있습니다. 백그라운드 리퍼는 `Close()`의 `sync.Once`로 `stopCh`를 닫아 고루틴 누수 없이 종료됩니다.

```go
// pkg/idem/memstore.go
package idem

import (
	"context"
	"time"
)

func (m *MemoryStore) reaperLoop(interval time.Duration) {
	ticker := time.NewTicker(interval)
	defer ticker.Stop()
	for {
		select {
		case <-m.stopCh:
			return
		case now := <-ticker.C:
			m.SweepExpired(now)
		}
	}
}

// Delete removes a record and unblocks in-flight waiters so followers do not hang.
func (m *MemoryStore) Delete(ctx context.Context, key string) error {
	m.mu.Lock()
	defer m.mu.Unlock()

	if entry, exists := m.entries[key]; exists {
		entry.closeDone()
		delete(m.entries, key)
	}
	return nil
}

// SweepExpired removes all expired records and returns the swept count.
func (m *MemoryStore) SweepExpired(now time.Time) int {
	m.mu.Lock()
	defer m.mu.Unlock()

	swept := 0
	for key, entry := range m.entries {
		if entry.record.IsExpired(now) {
			entry.closeDone()
			delete(m.entries, key)
			swept++
		}
	}
	return swept
}

// Close stops the background reaper goroutine.
func (m *MemoryStore) Close() error {
	m.closeOnce.Do(func() { close(m.stopCh) })
	return nil
}
```

**2) Prometheus 레지스트리 격리와 카운터 5종**

전역 `prometheus.DefaultRegisterer`에 메트릭을 등록하면 테스트 함수 여러 개가 `NewGuard`를 생성할 때 중복 등록 패닉(`duplicate metrics collector registration`)이 발생합니다. `NewGuard`는 인스턴스마다 `prometheus.NewRegistry()`를 생성하고 5대 카운터(`AcquiredTotal`, `ReplayedTotal`, `ConflictTotal`, `MismatchTotal`, `ReleasedOnErrorTotal`)를 등록해 `/metrics` 핸들러로 노출합니다.

```go
// pkg/idem/middleware.go
package idem

import (
	"net/http"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

// Metrics holds Prometheus-compatible counters.
type Metrics struct {
	AcquiredTotal        prometheus.Counter
	ReplayedTotal        prometheus.Counter
	ConflictTotal        prometheus.Counter
	MismatchTotal        prometheus.Counter
	ReleasedOnErrorTotal prometheus.Counter
}

func newMetrics(reg *prometheus.Registry) *Metrics {
	m := &Metrics{
		AcquiredTotal: prometheus.NewCounter(prometheus.CounterOpts{
			Name: "idemguard_acquired_total",
			Help: "Total number of newly acquired idempotency keys",
		}),
		ReplayedTotal: prometheus.NewCounter(prometheus.CounterOpts{
			Name: "idemguard_replayed_total",
			Help: "Total number of replayed cached responses",
		}),
		ConflictTotal: prometheus.NewCounter(prometheus.CounterOpts{
			Name: "idemguard_conflict_total",
			Help: "Total number of 409 conflict responses",
		}),
		MismatchTotal: prometheus.NewCounter(prometheus.CounterOpts{
			Name: "idemguard_mismatch_total",
			Help: "Total number of 422 fingerprint mismatch errors",
		}),
		ReleasedOnErrorTotal: prometheus.NewCounter(prometheus.CounterOpts{
			Name: "idemguard_released_on_error_total",
			Help: "Total number of locks released due to 5xx or panic",
		}),
	}
	reg.MustRegister(
		m.AcquiredTotal,
		m.ReplayedTotal,
		m.ConflictTotal,
		m.MismatchTotal,
		m.ReleasedOnErrorTotal,
	)
	return m
}

// MetricsHandler returns an HTTP handler serving Prometheus text format metrics.
func (g *Guard) MetricsHandler() http.Handler {
	return promhttp.HandlerFor(g.reg, promhttp.HandlerOpts{})
}
```

**3) `cmd/idemguard/main.go` L7 프록시 배선과 `pkg/idem/middleware_test.go` 고경합·복구 검증 경계**

`cmd/idemguard/main.go`는 `-listen`(`:8082`), `-upstream`(`http://localhost:8080`), `-wait-policy`(`wait` \| `reject`), `-ttl`(`24h`), `-wait-timeout`(`5s`), `-max-capture-bytes`(`1048576`) 플래그를 파싱한 뒤 `idem.NewMemoryStore(1 * time.Minute)`와 `idem.NewGuard(...)`, `httputil.NewSingleHostReverseProxy(upstreamURL)`를 조립합니다. `http.ServeMux`는 `/healthz`와 `/metrics`(`guard.MetricsHandler()`)를 `guard.Wrap(proxy)` 바깥에 등록해 모니터링 프로브가 저장소를 오염시키지 않게 분리하며, `http.Server`는 `ReadTimeout: 30 * time.Second`, `WriteTimeout: 60 * time.Second`를 강제하고 `signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)` 수신 시 `10 * time.Second` 타임아웃으로 `server.Shutdown(shutdownCtx)`를 호출합니다.

```sh
# cmd/idemguard/main.go 실행 및 레이스 검증 명령 (Makefile 기준)
go vet ./...
go test -v -race ./...
go build -v -o bin/idemguard ./cmd/idemguard
./bin/idemguard -listen :8082 -upstream http://localhost:8080 -wait-policy wait -wait-timeout 5s -ttl 24h -max-capture-bytes 1048576
```

저장소의 `pkg/idem/middleware_test.go`는 50개 고루틴 동시 경합에서 사전 할당 슬라이스 인덱스(`recorders[idx]`)로 데이터 경합을 격리해 단일 실행 불변식을 검증하고, `500` 응답 및 `panic` 주입 후 `Store.Get`이 `ErrNotFound`를 반환하며 후속 재시도가 `200`으로 복구되는지 `-race` 하에서 검증합니다.

```go
// pkg/idem/middleware_test.go
package idem

import (
	"bytes"
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"sync/atomic"
	"testing"
)

// I4: 5xx 서버 오류 및 패닉 시 락 즉시 해제 (과도한 500 캐싱 방어)
func TestServerErrorAndPanicReleaseIdempotencyLock(t *testing.T) {
	store := NewMemoryStore(0)
	defer store.Close()

	var attemptCount atomic.Int32
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		attempt := attemptCount.Add(1)
		if attempt == 1 {
			// First call fails with 500
			http.Error(w, "transient database timeout", http.StatusInternalServerError)
			return
		}
		// Second call succeeds with 200
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"result":"recovered"}`))
	})

	guard := NewGuard(store)
	wrapped := guard.Wrap(handler)

	key := "transient-err-key"
	payload := `{"action":"deposit"}`

	// 1. First request gets 500
	req1 := httptest.NewRequest(http.MethodPost, "/deposit", bytes.NewBufferString(payload))
	req1.Header.Set("Idempotency-Key", key)
	rec1 := httptest.NewRecorder()
	wrapped.ServeHTTP(rec1, req1)
	if rec1.Code != http.StatusInternalServerError {
		t.Fatalf("expected 500, got %d", rec1.Code)
	}

	// Verify the lock was deleted: Get should return ErrNotFound
	if _, err := store.Get(context.Background(), key); !errors.Is(err, ErrNotFound) {
		t.Fatalf("expected lock to be deleted after 5xx error, but found record: %v", err)
	}

	// 2. Retry with same key succeeds and executes handler again
	req2 := httptest.NewRequest(http.MethodPost, "/deposit", bytes.NewBufferString(payload))
	req2.Header.Set("Idempotency-Key", key)
	rec2 := httptest.NewRecorder()
	wrapped.ServeHTTP(rec2, req2)

	if rec2.Code != http.StatusOK {
		t.Fatalf("expected retry to succeed with 200, got %d", rec2.Code)
	}
	if attemptCount.Load() != 2 {
		t.Fatalf("expected handler to execute twice, got %d", attemptCount.Load())
	}

	// Subtest: Panic recovery releases lock
	panicKey := "panic-key"
	var panicAttempt atomic.Int32
	panicHandler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if panicAttempt.Add(1) == 1 {
			panic("unexpected nil pointer dereference")
		}
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"recovered":true}`))
	})

	// Custom wrapper with outer recover to prevent test runner crash
	wrappedPanicHandler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		defer func() {
			if r := recover(); r != nil {
				w.WriteHeader(http.StatusInternalServerError)
			}
		}()
		guard.Wrap(panicHandler).ServeHTTP(w, r)
	})

	reqPanic1 := httptest.NewRequest(http.MethodPost, "/panic", bytes.NewBufferString(`{}`))
	reqPanic1.Header.Set("Idempotency-Key", panicKey)
	recPanic1 := httptest.NewRecorder()
	wrappedPanicHandler.ServeHTTP(recPanic1, reqPanic1)

	// Ensure lock deleted on panic
	if _, err := store.Get(context.Background(), panicKey); !errors.Is(err, ErrNotFound) {
		t.Fatalf("expected lock to be deleted after panic")
	}

	// Retry succeeds
	reqPanic2 := httptest.NewRequest(http.MethodPost, "/panic", bytes.NewBufferString(`{}`))
	reqPanic2.Header.Set("Idempotency-Key", panicKey)
	recPanic2 := httptest.NewRecorder()
	wrappedPanicHandler.ServeHTTP(recPanic2, reqPanic2)

	if recPanic2.Code != http.StatusOK {
		t.Fatalf("expected retry after panic to succeed with 200, got %d", recPanic2.Code)
	}
}
```

### 3.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지 없이 Go 표준 라이브러리만으로 `5xx` 오류와 핸들러 `panic` 발생 시 `defer` 복구 블록을 통한 `IN_FLIGHT` 잠금 즉시 회수, 대기 팔로워의 `503` 즉시 해제, `4xx` 캐싱, `SweepExpired` 만료 후 재실행, 그리고 `httputil.NewSingleHostReverseProxy` 기반 L7 프록시 동작을 `func main()`에서 검증합니다.

```go
package main

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"maps"
	"net/http"
	"net/http/httptest"
	"net/http/httputil"
	"net/url"
	"sync"
	"sync/atomic"
	"time"
)

var errNotFound = errors.New("record not found")

type recItem struct {
	status     string
	statusCode int
	headers    map[string]string
	body       []byte
	expiresAt  time.Time
}

type memEntry struct {
	rec    *recItem
	done   chan struct{}
	closed bool
}

func (e *memEntry) closeDone() {
	if !e.closed {
		close(e.done)
		e.closed = true
	}
}

type recoveryStore struct {
	mu      sync.Mutex
	entries map[string]*memEntry
}

func newRecoveryStore() *recoveryStore {
	return &recoveryStore{entries: make(map[string]*memEntry)}
}

func (s *recoveryStore) tryAcquire(key string, ttl time.Duration) (bool, *recItem, <-chan struct{}) {
	s.mu.Lock()
	defer s.mu.Unlock()

	now := time.Now()
	if e, ok := s.entries[key]; ok {
		if !e.rec.expiresAt.After(now) {
			e.closeDone()
			delete(s.entries, key)
		} else {
			cp := *e.rec
			cp.headers = maps.Clone(e.rec.headers)
			cp.body = bytes.Clone(e.rec.body)
			if e.rec.status == "IN_FLIGHT" {
				return false, &cp, e.done
			}
			return false, &cp, nil
		}
	}

	r := &recItem{status: "IN_FLIGHT", expiresAt: now.Add(ttl)}
	s.entries[key] = &memEntry{rec: r, done: make(chan struct{})}
	return true, r, nil
}

func (s *recoveryStore) complete(key string, code int, hdrs map[string]string, body []byte, ttl time.Duration) {
	s.mu.Lock()
	defer s.mu.Unlock()

	if e, ok := s.entries[key]; ok {
		e.rec.status = "COMPLETED"
		e.rec.statusCode = code
		e.rec.headers = maps.Clone(hdrs)
		e.rec.body = bytes.Clone(body)
		e.rec.expiresAt = time.Now().Add(ttl)
		e.closeDone()
	}
}

func (s *recoveryStore) delete(key string) {
	s.mu.Lock()
	defer s.mu.Unlock()

	if e, ok := s.entries[key]; ok {
		e.closeDone()
		delete(s.entries, key)
	}
}

func (s *recoveryStore) get(key string) (*recItem, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	e, ok := s.entries[key]
	if !ok || !e.rec.expiresAt.After(time.Now()) {
		return nil, errNotFound
	}
	cp := *e.rec
	return &cp, nil
}

func (s *recoveryStore) sweepExpired(now time.Time) int {
	s.mu.Lock()
	defer s.mu.Unlock()

	n := 0
	for k, e := range s.entries {
		if !e.rec.expiresAt.After(now) {
			e.closeDone()
			delete(s.entries, k)
			n++
		}
	}
	return n
}

type statusCapture struct {
	http.ResponseWriter
	code        int
	wroteHeader bool
	buf         bytes.Buffer
}

func (c *statusCapture) WriteHeader(code int) {
	if !c.wroteHeader {
		c.code = code
		c.wroteHeader = true
		c.ResponseWriter.WriteHeader(code)
	}
}

func (c *statusCapture) Write(p []byte) (int, error) {
	if !c.wroteHeader {
		c.WriteHeader(http.StatusOK)
	}
	c.buf.Write(p)
	return c.ResponseWriter.Write(p)
}

type guardMetrics struct {
	acquired atomic.Int64
	replayed atomic.Int64
	released atomic.Int64
}

func wrapRecoveryGuard(store *recoveryStore, metrics *guardMetrics, ttl, waitTimeout time.Duration, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, req *http.Request) {
		if req.Method == http.MethodGet || req.Method == http.MethodHead || req.Method == http.MethodOptions {
			next.ServeHTTP(w, req)
			return
		}
		key := req.Header.Get("Idempotency-Key")
		if key == "" {
			next.ServeHTTP(w, req)
			return
		}

		acq, rec, waitCh := store.tryAcquire(key, ttl)
		if !acq {
			if rec != nil && rec.status == "COMPLETED" {
				for k, v := range rec.headers {
					w.Header().Set(k, v)
				}
				w.Header().Set("X-Idempotent-Replayed", "true")
				w.WriteHeader(rec.statusCode)
				_, _ = w.Write(rec.body)
				metrics.replayed.Add(1)
				return
			}
			select {
			case <-waitCh:
				latest, err := store.get(key)
				if err != nil {
					http.Error(w, "upstream leader failed", http.StatusServiceUnavailable)
					return
				}
				w.Header().Set("X-Idempotent-Replayed", "true")
				w.WriteHeader(latest.statusCode)
				_, _ = w.Write(latest.body)
				metrics.replayed.Add(1)
				return
			case <-req.Context().Done():
				return
			case <-time.After(waitTimeout):
				http.Error(w, "timeout", http.StatusGatewayTimeout)
				return
			}
		}

		// Delete IN_FLIGHT lock on panic using background context, then re-panic.
		defer func() {
			if r := recover(); r != nil {
				_ = context.Background()
				store.delete(key)
				metrics.released.Add(1)
				panic(r)
			}
		}()

		sc := &statusCapture{ResponseWriter: w, code: http.StatusOK}
		next.ServeHTTP(sc, req)

		if sc.code >= 500 {
			store.delete(key)
			metrics.released.Add(1)
			return
		}
		hdrs := map[string]string{}
		if ct := sc.Header().Get("Content-Type"); ct != "" {
			hdrs["Content-Type"] = ct
		}
		store.complete(key, sc.code, hdrs, sc.buf.Bytes(), ttl)
		metrics.acquired.Add(1)
	})
}

func main() {
	store := newRecoveryStore()
	metrics := &guardMetrics{}

	// 1. 500 error releases lock, wakes concurrent follower with 503 immediately, and allows retry
	var attempt500 atomic.Int32
	leaderStarted := make(chan struct{})
	leaderRelease := make(chan struct{})
	handler500 := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if attempt500.Add(1) == 1 {
			close(leaderStarted)
			<-leaderRelease
			http.Error(w, "db timeout", http.StatusInternalServerError)
			return
		}
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"recovered":true}`))
	})
	g500 := wrapRecoveryGuard(store, metrics, time.Minute, 5*time.Second, handler500)

	var wg sync.WaitGroup
	wg.Add(2)
	var rec1, recFollower *httptest.ResponseRecorder
	go func() {
		defer wg.Done()
		req := httptest.NewRequest(http.MethodPost, "/deposit", bytes.NewBufferString(`{}`))
		req.Header.Set("Idempotency-Key", "k-500")
		rec1 = httptest.NewRecorder()
		g500.ServeHTTP(rec1, req)
	}()
	<-leaderStarted
	go func() {
		defer wg.Done()
		req := httptest.NewRequest(http.MethodPost, "/deposit", bytes.NewBufferString(`{}`))
		req.Header.Set("Idempotency-Key", "k-500")
		recFollower = httptest.NewRecorder()
		g500.ServeHTTP(recFollower, req)
	}()
	time.Sleep(20 * time.Millisecond)
	startWake := time.Now()
	close(leaderRelease)
	wg.Wait()
	if time.Since(startWake) > time.Second {
		panic("follower blocked until waitTimeout instead of waking on Delete")
	}
	if rec1.Code != http.StatusInternalServerError || recFollower.Code != http.StatusServiceUnavailable {
		panic(fmt.Sprintf("unexpected codes: leader=%d follower=%d", rec1.Code, recFollower.Code))
	}
	if _, err := store.get("k-500"); !errors.Is(err, errNotFound) {
		panic("lock remained after 500 error")
	}

	reqRetry := httptest.NewRequest(http.MethodPost, "/deposit", bytes.NewBufferString(`{}`))
	reqRetry.Header.Set("Idempotency-Key", "k-500")
	recRetry := httptest.NewRecorder()
	g500.ServeHTTP(recRetry, reqRetry)
	if recRetry.Code != http.StatusOK || attempt500.Load() != 2 {
		panic("retry after 500 failed")
	}

	// 2. Panic releases lock via defer, re-panics to outer wrapper, and retry succeeds
	var panicAttempt atomic.Int32
	panicHandler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if panicAttempt.Add(1) == 1 {
			panic("boom")
		}
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"after_panic":true}`))
	})
	guardedPanic := wrapRecoveryGuard(store, metrics, time.Minute, time.Second, panicHandler)
	var sawPanic bool
	outerRecovery := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		defer func() {
			if rec := recover(); rec != nil {
				sawPanic = true
				w.WriteHeader(http.StatusInternalServerError)
			}
		}()
		guardedPanic.ServeHTTP(w, r)
	})

	reqP1 := httptest.NewRequest(http.MethodPost, "/panic", nil)
	reqP1.Header.Set("Idempotency-Key", "k-panic")
	recP1 := httptest.NewRecorder()
	outerRecovery.ServeHTTP(recP1, reqP1)
	if !sawPanic || recP1.Code != http.StatusInternalServerError {
		panic("expected guard to re-panic to outer recovery")
	}
	if _, err := store.get("k-panic"); !errors.Is(err, errNotFound) {
		panic("lock remained after panic")
	}

	reqP2 := httptest.NewRequest(http.MethodPost, "/panic", nil)
	reqP2.Header.Set("Idempotency-Key", "k-panic")
	recP2 := httptest.NewRecorder()
	outerRecovery.ServeHTTP(recP2, reqP2)
	if recP2.Code != http.StatusOK || panicAttempt.Load() != 2 {
		panic("retry after panic failed")
	}
	if metrics.released.Load() != 2 {
		panic(fmt.Sprintf("expected 2 released locks, got %d", metrics.released.Load()))
	}

	// 3. 4xx deterministic error is cached and replayed
	var badReqCount atomic.Int32
	badHandler := wrapRecoveryGuard(store, metrics, time.Minute, time.Second, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		badReqCount.Add(1)
		http.Error(w, "invalid card", http.StatusBadRequest)
	}))
	for i := 0; i < 2; i++ {
		req := httptest.NewRequest(http.MethodPost, "/charge", nil)
		req.Header.Set("Idempotency-Key", "k-400")
		rec := httptest.NewRecorder()
		badHandler.ServeHTTP(rec, req)
		if rec.Code != http.StatusBadRequest {
			panic("expected 400")
		}
	}
	if badReqCount.Load() != 1 {
		panic("4xx should be cached and replayed without re-execution")
	}

	// 4. L7 Reverse Proxy end-to-end (in-memory RoundTripper) + /healthz outside guard + TTL sweep
	var upstreamHits atomic.Int32
	upstreamHandler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		upstreamHits.Add(1)
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusCreated)
		_, _ = w.Write([]byte(`{"proxied":true}`))
	})

	u, err := url.Parse("http://upstream.internal")
	if err != nil {
		panic(err)
	}
	proxy := httputil.NewSingleHostReverseProxy(u)
	proxy.Transport = roundTripperFunc(func(req *http.Request) (*http.Response, error) {
		rec := httptest.NewRecorder()
		upstreamHandler.ServeHTTP(rec, req)
		return rec.Result(), nil
	})
	mux := http.NewServeMux()
	mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("ok"))
	})
	mux.Handle("/", wrapRecoveryGuard(store, metrics, 40*time.Millisecond, time.Second, proxy))

	// /healthz bypasses guard even when Idempotency-Key is present
	hReq := httptest.NewRequest(http.MethodPost, "/healthz", nil)
	hReq.Header.Set("Idempotency-Key", "healthz-should-not-store")
	hRec := httptest.NewRecorder()
	mux.ServeHTTP(hRec, hReq)
	if hRec.Code != http.StatusOK || hRec.Body.String() != "ok" {
		panic("unexpected /healthz response")
	}
	if _, err := store.get("healthz-should-not-store"); !errors.Is(err, errNotFound) {
		panic("/healthz was erroneously intercepted by Guard")
	}

	for i := 0; i < 2; i++ {
		req := httptest.NewRequest(http.MethodPost, "/v1/pay", bytes.NewBufferString(`{"amt":100}`))
		req.Header.Set("Idempotency-Key", "proxy-k1")
		rec := httptest.NewRecorder()
		mux.ServeHTTP(rec, req)
		if rec.Code != http.StatusCreated {
			panic(fmt.Sprintf("proxy expected 201, got %d", rec.Code))
		}
		if i == 1 && rec.Header().Get("X-Idempotent-Replayed") != "true" {
			panic("expected X-Idempotent-Replayed on second proxy call")
		}
	}
	if upstreamHits.Load() != 1 {
		panic(fmt.Sprintf("expected upstream hit 1, got %d", upstreamHits.Load()))
	}

	time.Sleep(55 * time.Millisecond)
	if swept := store.sweepExpired(time.Now()); swept < 1 {
		panic("expected SweepExpired to purge expired proxy key")
	}

	fmt.Println("ch3 verify ok")
}

type roundTripperFunc func(*http.Request) (*http.Response, error)

func (f roundTripperFunc) RoundTrip(r *http.Request) (*http.Response, error) {
	return f(r)
}
```

### 3.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `Guard.Wrap`에서 `Complete`와 `Delete` 호출 시 왜 `req.Context()` 대신 `context.Background()`를 전달합니까?**
>   **A.** 업스트림 핸들러가 응답을 마쳤거나 패닉으로 복구되는 순간 클라이언트가 HTTP 연결을 닫아 `req.Context()`가 이미 취소되었을 수 있습니다. 여기에 취소된 컨텍스트를 넘기면 저장소 쓰기가 중단되어 `IN_FLIGHT` 잠금이 해제되지 않으므로, 저장소 확정·해제는 요청 취소와 분리합니다.
> - **Q. `defer` 복구 블록에서 `panic`을 직접 `500` 응답으로 변환하지 않고 `panic(r)`로 재패닉하는 이유는 무엇입니까?**
>   **A.** 미들웨어는 잠금 해제 책임만 완수하고, 패닉 스택 로깅이나 표준 오류 직렬화는 호스트 서버의 전용 Recovery 미들웨어에 위임해야 계층 간 책임이 충돌하지 않기 때문입니다.
> - **Q. `4xx` 오류는 캐시하고 `5xx` 오류만 잠금을 삭제하는 기준은 무엇입니까?**
>   **A.** `4xx`는 유효하지 않은 요청 파라미터 등 클라이언트 입력에서 비롯된 결정론적 결과이므로 재시도해도 같은 결과가 나와야 합니다. 반면 `5xx`는 일시적 DB 순단·하위 서비스 타임아웃일 가능성이 높아 잠금을 지워야 후속 재시도로 복구할 수 있습니다.
> - **Q. `cmd/idemguard`에서 `/healthz`와 `/metrics`를 `Guard.Wrap(proxy)` 바깥에 등록하고 `Guard`마다 `prometheus.NewRegistry()`를 따로 만드는 이유는 무엇입니까?**
>   **A.** 수 초 간격의 프로브·메트릭 수집 요청이 미들웨어 분기를 타지 않도록 라우터 단계에서 우회시키고, 인스턴스별 독립 레지스트리로 다중 `NewGuard` 생성 시 메트릭 중복 등록 패닉을 피하기 위함입니다.

**운영 한계:**
- `cmd/idemguard/main.go`는 내장 `NewMemoryStore(1 * time.Minute)`를 사용하므로, L7 프록시를 여러 레플리카로 수평 확장해 트래픽을 분산하려면 `cmd/idemguard`에 `PGStore` DSN 플래그와 스키마 초기화를 연결하거나 Go 서비스 내부에 `PGStore` + `Guard.Wrap`을 임베딩해야 합니다.
- `cmd/idemguard`의 `server.Shutdown` 유예 시간(`10초`)이 `WriteTimeout`(`60초`)보다 짧아, 종료 시점에 10초 이상 실행 중인 리더 요청은 강제 종료될 수 있으며 이 경우 잔여 `IN_FLIGHT` 행은 TTL 만료 후 탈환·수거됩니다.
- `5xx`나 패닉 시 `g.store.Delete` 자체가 DB 장애로 실패하면 에러를 무시하고(`_ = g.store.Delete(...)`) TTL 만료에 의한 자동 탈환(`expires_at <= now`)까지 대기합니다.

---

<a id="appendix-subsystem-cheatsheet"></a>
## 부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표

| 서브시스템 (수록 장) | 핵심 불변식 | 주요 장애 · 공격 시나리오 | 설계 선택 및 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **지문 정규화 · 바디 복원** ([1장](#ch1-atomic-acquire-jcs-fingerprint)) | 동일 `Method` · `Path` · RFC 8785 정규화 바디는 동일 SHA-256 생성, 불일치 시 `422`, `req.Body` 무손실 복원 | JSON 키 순서/공백 차이로 정상 재시도 `422` 오탐, 동일 키 금액 변조, 바디 스트림 소진으로 업스트림 빈 바디 수신 | `gowebpki/jcs.Transform` 정규화, 휘발성 헤더 제외 및 `X-Tenant-ID` 접두사 격리, `io.NopCloser(bytes.NewReader(bodyBytes))` 복원 |
| **원자적 선점 · 저장소 어댑터** ([1장](#ch1-atomic-acquire-jcs-fingerprint)) | 유효 TTL 내 `Acquired=true`는 단 1건, 만료 락 탈환도 단일 세션만 성공 | Check-Then-Act TOCTOU 이중 실행, `INSERT` 충돌 직후 `Delete` 찰나 `ErrNoRows`, 동시 만료 탈환 | `MemoryStore` 단일 `sync.Mutex` + 즉시 만료 파기, `PGStore` `INSERT ... ON CONFLICT DO NOTHING` + `ErrNoRows` 1회 재시도 + `WHERE expires_at <= $3` 조건부 `UPDATE` |
| **In-Flight 브로드캐스트 · 응답 레코더** ([2장](#ch2-inflight-broadcast-and-recorder)) | `done` 채널은 1회만 닫힘, 팔로워는 `WaitCh`\|`ctx.Done`\|`waitTimeout`으로 탈출, 캡처 바디 ≤ `maxCaptureBytes` | 슬립 폴링 CPU 낭비, 이중 `close` 패닉, 래퍼의 `http.Flusher`/`Unwrap` 은닉, 대용량 응답 OOM, Hop-by-Hop 헤더 재생 오류 | `memEntry.closeDone()` 플래그 가드 + `select` 다중 대기, `PGStore.watchCompletion` `50ms` 폴링, `httpsnoop.Wrap` + `Flush()`/`Unwrap()` + `overflow` 가드, Hop-by-Hop 필터링 + `maps.Clone`/`bytes.Clone` |
| **실패 락 회수 · L7 프록시 · 계측** ([3장](#ch3-failure-recovery-l7-proxy-and-race)) | `5xx`·`panic` 비캐시 및 즉시 `Delete`, `4xx` 캐시, `/healthz`·`/metrics` `Guard` 우회, `-race` 데이터 경합 0건 | 일시 DB `500`·패닉 캐싱으로 24시간 재시도 차단, 클라이언트 취소로 `Delete` 실패, 프로브의 저장소 오염, 테스트 슬라이스 `append` 경합 | `defer` `recover()` + `context.Background()` `Delete` + `panic(r)` 재전파, `httputil.NewSingleHostReverseProxy` + `signal.NotifyContext` 10초 드레인, 독립 `prometheus.Registry`, 사전 할당 인덱스 슬라이스(`recorders[idx]`) |
