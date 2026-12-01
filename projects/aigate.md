# aigate — 컨텍스트 격리 Single-Flight, 3상태 서킷 브레이커 페일오버 및 무버퍼 SSE 게이트웨이 아키텍처

`aigate`는 외부 LLM 및 서드파티 HTTP API 호출 경로에서 발생하는 연쇄 장애, 테넌트 할당량 고갈(`429`), 중복 요청 리더 취소 전염, 그리고 스트리밍 응답 버퍼링에 따른 첫 토큰 지연(TTFT) 악화를 전송 계층에서 격리하는 Go HTTP 게이트웨이입니다. Go 표준 `http.RoundTripper`로 기존 `http.Client`에 직접 주입하거나 `cmd/aigate` 독립 리버스 프록시(`http.Handler`)로 실행할 수 있으며, 테넌트별 토큰 버킷 레이트 리미터, 참조 카운팅 `context.WithoutCancel` 기반 Single-Flight, Half-Open 단일 프로브 3상태 서킷 브레이커, 우선순위 페일오버 라우터, `http.Flusher` 무버퍼 SSE 프록시를 단일 파이프라인으로 결합합니다.

> - **기준 저장소:** `seungwoo7050/aigate` (`HEAD`, `@3274e4c`)
> - **핵심 기술 스택:** Go `1.26.0`, `net/http` (`http.RoundTripper` / `http.Handler` / `http.Flusher`), `golang.org/x/sync/singleflight`, `golang.org/x/time/rate`, `github.com/sony/gobreaker/v2`, `github.com/tidwall/gjson`, `github.com/prometheus/client_golang`
> - **연관 이론 단권:** [Go 언어·런타임 가이드북](../languages/go.md#context-cancellation-tree-and-without-cancel) · [네트워크 전송·캐시 코디네이터](../cs/systems/03-network-and-caching.md#multicore-singleflight-cache-coordinator) · [분산 합의·레질리언스](../cs/systems/04-distributed-and-verification.md#circuit-breaker-and-bulkhead-isolation)

## 이 문서의 사용법

1. **선행·타 문서 경계:** Go 런타임의 `context` 취소 트리, `singleflight.DoChan`, `http.Client`/`http.Server` 타임아웃과 `ResponseWriter` 규칙은 [Go 가이드북](../languages/go.md#singleflight-dochan-and-forget)에서 다루며, 토큰 버킷과 서킷 브레이커의 일반 이론은 [분산 합의·레질리언스 단권](../cs/systems/04-distributed-and-verification.md#rate-limiting-token-bucket-and-gcra)에 둡니다. 본 문서는 이 원리들이 `aigate`의 실제 경계(`pkg/gate/*.go`, `cmd/aigate/main.go`)에서 어떤 락 순서, 컨텍스트 수명, 본문 복제, 스트리밍 우회 조건으로 결합되는지 추적합니다.
2. **코드 발췌 및 실행 검증 기준:** 각 장의 `### N.2`는 `seungwoo7050/aigate`(`HEAD`, `@3274e4c`)의 실제 소스를 직접 발췌해 `gofmt -e` 구문 검사를 통과하는 형태로 수록하며, `### N.3`은 외부 서드파티 모듈 없이 Go 표준 라이브러리(`stdlib`)만으로 핵심 불변식을 재구현해 `go vet` 및 `go run`으로 즉시 실행 검증할 수 있도록 구성합니다.
3. **읽는 법:** `0장`에서 의도적 범위 절삭(Scope Cut), 전체 데이터·제어 흐름, 저장소 전 파일 매핑과 불변식을 확인한 뒤, `1장`(컨텍스트 격리 Single-Flight) → `2장`(테넌트 레이트 리밋 · Half-Open 단일 프로브 · 우선순위 페일오버) → `3장`(무버퍼 SSE 패스스루 · 청크 단위 토큰 집계 · 데몬 런타임) 순서로 읽습니다.

---

## 목차

- [0장. 전체 아키텍처와 코드베이스 전수 매핑](#ch0-architecture-and-module-map)
- [1장. 컨텍스트 격리 Single-Flight와 참조 카운팅 취소 전파](#ch1-context-isolated-singleflight)
- [2장. 테넌트별 토큰 버킷 레이트 리미터, Half-Open 단일 프로브 서킷 브레이커 및 Failover 라우터](#ch2-ratelimit-breaker-failover)
- [3장. `http.Flusher` 무버퍼 SSE 스트리밍 패스스루, 청크 단위 토큰 집계 및 데몬 런타임](#ch3-sse-streaming-and-runtime)
- [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](#appendix-subsystem-cheatsheet)

---

<a id="ch0-architecture-and-module-map"></a>
## 0장. 전체 아키텍처와 코드베이스 전수 매핑

### 0.1 해결하려는 문제와 의도적 범위 절삭

외부 LLM API(`api.openai.com` 등)와 연동하는 백엔드 워커는 일반 CRUD 마이크로서비스와 다른 세 가지 전송 계층 장애 양상을 겪습니다. 첫째, 특정 테넌트의 버스트 트래픽이 업스트림 공용 API 키의 분당/초당 할당량을 소진하면 다른 테넌트의 정상 요청까지 연쇄 `429` 실패로 번집니다. 둘째, 동일한 프롬프트·요청이 동시에 몰릴 때 표준 `singleflight`만 적용하면 첫 번째 리더가 HTTP 타임아웃이나 클라이언트 이탈로 취소되는 순간 대기 중이던 모든 팔로워의 업스트림 호출이 함께 중단됩니다. 셋째, 업스트림 장애 시 다수의 고루틴이 동시에 재연결·재탐색을 시도하면 쿨다운 직후의 반파된 업스트림에 프로브 트래픽이 몰리고, 반대로 SSE 스트리밍(`text/event-stream`) 요청까지 응답 본문을 버퍼링하면 첫 토큰 출력(TTFT)이 전체 생성 완료 시점까지 지연됩니다.

`aigate`는 이 제약을 Go `net/http` 전송 계층(`http.RoundTripper`와 `http.Handler`) 경계에 집약하면서, 단일 바이너리 게이트웨이의 단순성과 핫 패스 저지연을 지키기 위해 다음 범위를 의도적으로 절삭했습니다.

| 절삭 대상 | 채택한 대안 | 유지하는 아키텍처 불변식 |
| :--- | :--- | :--- |
| 분산 Redis 기반 전역 레이트 리밋·서킷 상태 동기화 | 프로세스 내 `sync.Mutex` 보호 `TokenBucketLimiter` 및 프로바이더별 `CircuitBreaker` | 핫 패스 요청마다 외부 네트워크 홉(Redis RTT)이 발생하지 않으며, 프로세스 단일 장애점(Redis 장애 시 전체 게이트웨이 마비)을 배제합니다. |
| 무제한 요청 본문 버퍼링 및 스트리밍 응답 캐싱 | `MaxBodyBytes`(기본 `10MB`) 상한 `io.LimitReader` 복제 + SSE 요청의 `singleflight` 우회 | 페일오버 재시도와 SHA-256 중복 키 해싱에 필요한 본문 재생성을 보장하면서도 대용량 페이로드로 인한 OOM을 제한하고 SSE TTFT를 보존합니다. |
| 요청 페이로드 전체 JSON `Unmarshal` 파싱 | `tidwall/gjson` 바이트 스캐닝(`gjson.GetBytes(body, "stream").Bool()`) | 대용량 프롬프트(`messages` 배열 등)를 Go 구조체/맵으로 역직렬화하는 힙 할당 없이 `"stream"` 불리언 필드만 `O(N)` 바이트 스캔으로 판별합니다. |
| 완료 후 응답 TTL 캐시(Semantic/HTTP Cache) | 동시 비행 중(In-Flight) 중복 요청 병합(`singleflight`)만 수행 | 비결정적 생성 모델 응답이 오래된 캐시로 오염되지 않으며, 동일 시점에 겹친 중복 요청만 1회 업스트림 호출로 병합합니다. |
| 전역 `prometheus.DefaultRegisterer` 공유 | `Gateway` 인스턴스별 독립 `prometheus.NewRegistry()` 생성 | 단위 테스트나 다중 `Gateway` 인스턴스 병렬 생성 시 동일 메트릭 이름 중복 등록 패닉이 발생하지 않습니다. |

### 0.2 전체 시스템 아키텍처와 데이터·제어 흐름

`aigate`는 라이브러리 모드(`http.Client{Transport: gate.NewGateway(cfg)}`)와 독립 데몬 모드(`cmd/aigate/main.go` -> `Gateway.ServeHTTP`)가 동일한 `Gateway.RoundTrip` 코어 파이프라인을 공유하도록 설계되어 있습니다.

```mermaid
flowchart TD
    SDK["Go http.Client\n(RoundTripper 주입)"] -->|"RoundTrip(req)"| GW
    Proxy["HTTP 클라이언트\n(curl / 앱 서버)"] -->|"HTTP 요청"| Daemon["cmd/aigate (http.Server)\n/healthz · /metrics · Proxy"]
    Daemon -->|"ServeHTTP → RoundTrip(req)"| GW

    subgraph GW["pkg/gate.Gateway 파이프라인"]
        RL["1. 테넌트 식별 및 토큰 버킷\n(X-Tenant-ID → Bearer → default)\nTokenBucketLimiter.Take"]
        BodyBuf["2. 요청 본문 복제\nio.LimitReader(MaxBodyBytes)\n+ req.GetBody 설정"]
        SSECheck{"3. IsSSERequest?\nAccept: text/event-stream\n또는 gjson 'stream': true"}
        SF["4. 컨텍스트 격리 Single-Flight\nRequestKey(SHA-256)\nGroup.Do + subs 참조 카운팅"]
        FO["5. 우선순위 FailoverRouter\nPriority 오름차순(slices.SortFunc)"]
        CB["6. 프로바이더별 CircuitBreaker\ngobreaker/v2 TwoStep\nHalf-Open MaxHalfOpenProbes=1"]
    end

    RL -->|"잔여 토큰 0 (CancelAt)"| Reject429["429 Too Many Requests\n+ Retry-After 헤더"]
    RL -->|"허용"| BodyBuf
    BodyBuf --> SSECheck
    SSECheck -->|"Yes (SSE)"| FO
    SSECheck -->|"No (일반 JSON)"| SF
    SF -->|"리더/공유 호출 1회"| FO
    FO --> CB
    CB -->|"Closed 또는 단일 Probe"| Upstream["업스트림 프로바이더\n(Primary → Fallback)"]
    CB -->|"Open 또는 Half-Open 포화"| NextProv{"다음 Priority\n프로바이더 존재?"}
    Upstream -->|"5xx · 429 · 네트워크 에러\n(단, req.Context().Err() 시 즉시 중단)"| NextProv
    NextProv -->|"Yes"| FO
    NextProv -->|"No"| ErrFail["ErrAllProvidersFailed (502)"]
    Upstream -->|"2xx · 3xx · 비429 4xx"| RespSplit{"IsSSEResponse?"}
    RespSplit -->|"Yes (ServeHTTP)"| ProxySSE["ProxyStream\n4096B Read + http.Flusher"]
    RespSplit -->|"No (Single-Flight 경로)"| CloneResp["bufferedResponse 저장\n→ 대기자별 cloneResponse"]
```

### 0.3 코드베이스 전 모듈·기능 → 수록 장 전수 매핑표

저장소 `HEAD`(`@3274e4c`)의 `cmd/aigate/main.go`, `pkg/gate/*.go` 전 8개 파일 및 빌드·모듈 명세를 누락 없이 수록 장에 매핑합니다.

| 디렉터리 / 파일 | 핵심 역할 및 주요 심볼 | 수록 장 |
| :--- | :--- | :---: |
| `go.mod`, `Makefile`, `README.md` | Go `1.26.0` 모듈 의존성(`prometheus/client_golang`, `sony/gobreaker/v2`, `tidwall/gjson`, `x/sync`, `x/time`), `build`/`test`/`race`/`vet` 타깃, 아키텍처 개요 | `0장`, `1장`, `2장`, `3장` |
| `cmd/aigate/main.go` | CLI 플래그 파싱(`-listen`, `-primary`, `-fallback`, `-rps`, `-burst`, `-failure-threshold`, `-cooldown`), `http.Server` 타임아웃(`60s`/`120s`/`120s`), `signal.NotifyContext` 10초 우아한 종료 | `3장` |
| `pkg/gate/config.go` | 센티넬 에러(`ErrRateLimited`, `ErrCircuitOpen`, `ErrAllProvidersFailed`, `ErrHalfOpenSaturated`) 및 `ProviderConfig`, `RateLimitConfig`, `BreakerConfig`, `Config`, `DefaultConfig()` | `0장`, `2장` |
| `pkg/gate/singleflight.go` | `Result`, `callState`, `Group`, `NewGroup`, `RequestKey`(SHA-256), `Do`, `wait`, `Forget` — `context.WithoutCancel` + `subs` 참조 카운팅 취소 격리 | `1장` |
| `pkg/gate/ratelimit.go` | `tenantBucket`, `TokenBucketLimiter`, `NewTokenBucketLimiter`, `Take`(`ReserveN` + `CancelAt`), `SweepIdle`, `BucketCount` — 테넌트별 토큰 버킷 및 유휴 회수 | `2장` |
| `pkg/gate/breaker.go` | `State`(`StateClosed`, `StateHalfOpen`, `StateOpen`), `CircuitBreaker`, `NewCircuitBreaker`, `Allow`, `State()`, `Reset`, `Trip` — `gobreaker.TwoStepCircuitBreaker` 기반 단일 프로브 가드 | `2장` |
| `pkg/gate/failover.go` | `upstreamProvider`, `FailoverRouter`, `NewFailoverRouter`, `Providers`, `GetProviderBreaker`, `SetProviderTransport`, `FailoverCount`, `RoundTrip`, `httpError` | `2장` |
| `pkg/gate/sse.go` | `IsSSERequest`(`Accept` / `gjson`), `IsSSEResponse`, `ProxyStream`(`http.Flusher` 무버퍼 `4096B` 청크 전송 및 프록시 버퍼링 해제 헤더 설정) | `3장` |
| `pkg/gate/transport.go` | `bufferedResponse`, `Gateway`, `NewGateway`(독립 Prometheus 레지스트리), `RoundTrip`, `cloneResponse`, `ServeHTTP`(`/healthz`, `/metrics`, 리버스 프록시) | `1장`, `2장`, `3장` |
| `pkg/gate/transport_test.go` | 8개 불변식·동시성 검증(`TestSingleFlightLeaderCancelDoesNotAbortFollowers`, `TestSingleFlightAllCallersCancelAbortsUpstream`, `TestCircuitBreakerHalfOpenSingleProbe`, `TestFailoverOnPrimary503AndCircuitOpen`, `TestSSEStreamFlushesChunksImmediately`, `TestTokenBucketRateLimitAndRetryAfter`, `TestConcurrentSingleFlightContention`, `TestMetricsExposition`, `TestHealthzEndpoint`) | `1장`, `2장`, `3장` |

### 0.4 핵심 엔티티 및 상태 전이 불변식

`aigate`의 정합성은 요청 수명주기 동안 아래 다섯 가지 상태 전이 불변식을 깨뜨리지 않는 데 달려 있습니다.

1. **Single-Flight 참조 카운팅 취소 불변식:** `callState.subs`는 해당 키의 업스트림 실행 결과를 기다리는 활성 호출자 수를 나타냅니다. `execCtx`는 `context.WithCancel(context.WithoutCancel(ctx))`로 생성되므로 개별 호출자가 `ctx.Done()`으로 이탈해도 `st.subs > 0`인 동안 `st.cancel()`은 호출되지 않습니다. 오직 마지막 대기자까지 이탈해 `st.subs <= 0`이 된 순간에만 `st.cancel()`과 `g.sfg.Forget(key)`가 실행됩니다.
2. **토큰 예약-반환 보존 불변식:** `TokenBucketLimiter.Take`는 `rate.Limiter.ReserveN(now, 1)`로 미래 대기 시간 `delay`를 계산합니다. `delay == 0`이면 토큰을 즉시 소비하고, `delay > 0`이면 `r.CancelAt(now)`로 예약을 즉시 취소해 거부된 요청이 이후 정상 요청의 토큰 잔액을 잠식하지 않도록 보존합니다.
3. **서킷 브레이커 3상태 및 Half-Open 프로브 상한 불변식:** `CircuitBreaker`는 `Closed` → `Open`(연속 실패 `FailureThreshold` 도달 시 `openedAt` 기록) → `HalfOpen`(`Cooldown` 경과 후) 전이를 따릅니다. `HalfOpen` 구간에서는 `gobreaker.Settings.MaxRequests = uint32(MaxHalfOpenProbes)`(기본 `1`)에 의해 동시에 단 1개의 프로브만 업스트림에 진입하며, 프로브 실행 중 유입되는 동시 요청은 즉시 거절되어 다음 우선순위 프로바이더로 우회합니다.
4. **페일오버 멱등 재전송 및 클라이언트 오류 비우회 불변식:** `FailoverRouter.RoundTrip`은 진입 시 `io.LimitReader(req.Body, r.maxBodyBytes)`로 본문을 복제해 `req.GetBody`를 설정하므로 각 프로바이더 시도는 항상 처음부터 읽히는 새 본문을 받습니다. 단, 호출자 컨텍스트가 이미 취소되었거나(`req.Context().Err() != nil`) 업스트림이 `429`가 아닌 `4xx`(예: `400 Bad Request`)를 반환한 경우에는 페일오버나 서킷 실패 기록을 수행하지 않습니다.
5. **SSE 무버퍼 패스스루 불변식:** `IsSSERequest(req, bodyBytes)`가 참인 요청은 `Gateway.RoundTrip`에서 `singleflight`를 건너뛰고 즉시 `FailoverRouter.RoundTrip`으로 직행하며, `ServeHTTP`는 `IsSSEResponse(resp)`가 참일 때 `ProxyStream`으로 `4096B` `Read` 단위마다 `w.Write` 직후 `flusher.Flush()`를 호출해 다운스트림 버퍼 체류를 방지합니다.

---

<a id="ch1-context-isolated-singleflight"></a>
## 1장. 컨텍스트 격리 Single-Flight와 참조 카운팅 취소 전파

### 1.1 문제 정의와 기저 런타임·시스템 원리

동일한 요청(`POST /v1/chat/completions` 등 동일한 메서드·경로·프롬프트 본문)이 여러 클라이언트에서 동시에 도착할 때, 중복 호출을 1회로 병합하는 표준 도구는 `golang.org/x/sync/singleflight`입니다([Go singleflight 심화](../languages/go.md#singleflight-dochan-and-forget)). 그러나 표준 `singleflight.Group`을 HTTP 프록시에 그대로 적용하면 요청 취소 전파 방향에서 치명적인 대칭 딜레마가 발생합니다.

- **리더 `ctx` 직접 전달의 위험(취소 전염):** 리더 호출자 A의 `req.Context()`를 업스트림 호출에 그대로 전달하면, 팔로워 B와 C가 충분한 타임아웃을 남겨 둔 채 정상 대기 중이더라도 A가 연결을 끊는 순간 `ctx`가 취소되어 업스트림 호출이 중단되고 B·C까지 동반 실패(`context.Canceled`)합니다.
- **무조건적 `context.WithoutCancel(ctx)` 전달의 위험(고아 실행 누수):** 반대로 [Go context.WithoutCancel](../languages/go.md#context-cancellation-tree-and-without-cancel)만 감싸 취소 신호를 완전히 끊어 버리면, 리더 A에 이어 팔로워 B와 C까지 전부 클라이언트 연결을 닫아도 업스트림 LLM API 호출은 아무도 받지 않는 응답을 끝까지 생성하며 비용과 커넥션을 소모합니다.

`pkg/gate/singleflight.go`는 이 두 극단을 모두 피하기 위해 **`context.WithoutCancel` 기반 파생 취소 컨텍스트**와 **대기자 참조 카운팅(`subs`)**, 그리고 **`singleflight.DoChan` + `done` 채널 배리어**를 결합합니다.

```text
Caller 1 (Leader, ctx1) ──┐
                          ├─▶ callState { execCtx = WithCancel(WithoutCancel(ctx1)), subs = 2 } ──▶ Upstream(execCtx)
Caller 2 (Follower, ctx2)─┘
   │
   ├─ ctx1 취소 ─▶ subs: 2 → 1 (> 0) ─▶ st.cancel() 호출 안 함 ─▶ Upstream 계속 실행 ─▶ Caller 2 정상 수신
   └─ ctx2 취소 ─▶ subs: 1 → 0 (<= 0)─▶ st.cancel() + g.calls 삭제 + sfg.Forget(key) ─▶ Upstream 즉시 중단
```

이 구조가 경합 조건(Data Race) 없이 동작하려면 세 가지 런타임 세부 규칙이 맞물려야 합니다.

1. **두 뮤텍스의 락 획득 순서(Lock Ordering):** `Group.Do`는 맵 락 `g.mu`를 잡은 상태에서 기존 엔트리 `st`를 찾으면 `st.mu`를 추가로 잠급니다(`g.mu` → `st.mu`). 따라서 `wait` 함수에서 호출자 취소 경로(`case <-ctx.Done():`)를 처리할 때는 반드시 **`st.mu`로 `subs`를 감소시킨 뒤 `st.mu.Unlock()`을 먼저 끝내고 나서야 `g.mu.Lock()`을 획득**해야 합니다. 만약 `st.mu`를 쥔 채 `g.mu.Lock()`을 호출하면 `Do`와 락 순서가 역전되어 교착 상태(Deadlock)에 빠집니다.
2. **소멸 중인 `callState` 재탑승 방지(`st.subs > 0` 게이트):** 마지막 대기자가 취소하여 `st.subs`를 `0`으로 낮춘 직후 `g.mu`를 잡기 전 짧은 틈에 새 호출자가 `Do`로 진입하면 `g.calls[key]`에 아직 옛 `st`가 남아 있을 수 있습니다. `Do`는 `st.subs > 0`일 때만 팔로워로 합류하고, `st.subs == 0`이면 죽어 가는 엔트리를 즉시 맵에서 지우고 `g.sfg.Forget(key)`를 호출한 뒤 새 `callState`를 생성합니다.
3. **Go 메모리 모델 Happens-Before 및 응답 본문 복제:** `DoChan` 내부 고루틴은 `st.res = singleflight.Result{Val: val, Err: err}`를 기록한 뒤 `close(st.done)`을 실행합니다. Go 메모리 모델상 채널 닫기(`close(st.done)`)는 해당 채널에서 0값을 수신해 깨어나는 모든 대기 고루틴의 `<-st.done`과 Happens-Before 관계를 형성하므로, 락 없이도 모든 팔로워가 `st.res`를 안전하게 읽을 수 있습니다. 또한 HTTP 응답의 `resp.Body`는 한 번 읽으면 소모되는 `io.ReadCloser`이므로, `Gateway.RoundTrip`은 `fn` 내부에서 `io.ReadAll(resp.Body)`로 본문을 `bufferedResponse`에 담아 두고 대기자마다 `cloneResponse`로 새 `bytes.NewReader`와 복제된 `Header`/`Trailer`를 돌려줍니다.

### 1.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

일부 구현에서는 `singleflight.Do` 대신 `DoChan`을 호출하는 모든 고루틴이 `Forget` 타이머를 두거나 리더 취소를 아예 무시합니다. 그러나 타이머 방식은 불필요한 지연 뒤에만 업스트림을 정리하며, 리더 취소 무시는 클라이언트 일괄 이탈 시 고아 LLM 스트림이 남는 문제를 해결하지 못합니다. `aigate`는 `callState` 구조체에 `subs` 카운터를 두는 40여 줄의 상태 머신으로 즉각적인 취소 격리와 회수를 동시에 달성합니다. 또한 중복 병합 키 `RequestKey`는 HTTP 메서드·URL 경로·요청 본문의 SHA-256 해시를 결합하므로, 같은 경로라도 프롬프트 JSON 본문이 다르면 서로 다른 비행으로 분리됩니다.

```go
// pkg/gate/singleflight.go
package gate

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"sync"

	"golang.org/x/sync/singleflight"
)

type Result struct {
	Val    any
	Err    error
	Shared bool
}

type callState struct {
	cancel context.CancelFunc
	done   chan struct{}
	res    singleflight.Result
	mu     sync.Mutex
	subs   int
}

type Group struct {
	sfg   singleflight.Group
	mu    sync.Mutex
	calls map[string]*callState
}

func RequestKey(method, path string, body []byte) string {
	h := sha256.New()
	h.Write(body)
	return method + " " + path + "#" + hex.EncodeToString(h.Sum(nil))
}

func (g *Group) Do(ctx context.Context, key string, fn func(execCtx context.Context) (any, error)) (any, error, bool) {
	if ctx.Err() != nil {
		return nil, ctx.Err(), false
	}

	g.mu.Lock()
	st, ok := g.calls[key]
	if ok {
		st.mu.Lock()
		if st.subs > 0 {
			st.subs++
			st.mu.Unlock()
			g.mu.Unlock()
			return g.wait(ctx, key, st, true)
		}
		st.mu.Unlock()
		delete(g.calls, key)
		g.sfg.Forget(key)
	}

	execCtx, cancel := context.WithCancel(context.WithoutCancel(ctx))
	st = &callState{
		cancel: cancel,
		done:   make(chan struct{}),
		subs:   1,
	}
	g.calls[key] = st
	g.mu.Unlock()

	g.sfg.DoChan(key, func() (any, error) {
		var val any
		var err error
		defer func() {
			st.res = singleflight.Result{Val: val, Err: err}
			close(st.done)
			g.mu.Lock()
			delete(g.calls, key)
			g.mu.Unlock()
		}()
		val, err = fn(execCtx)
		return val, err
	})

	return g.wait(ctx, key, st, false)
}

func (g *Group) wait(ctx context.Context, key string, st *callState, isFollower bool) (any, error, bool) {
	select {
	case <-st.done:
		return st.res.Val, st.res.Err, isFollower
	case <-ctx.Done():
		st.mu.Lock()
		st.subs--
		shouldCancel := (st.subs <= 0)
		st.mu.Unlock()
		if shouldCancel {
			st.cancel()
			g.mu.Lock()
			delete(g.calls, key)
			g.mu.Unlock()
			g.sfg.Forget(key)
		}
		return nil, ctx.Err(), isFollower
	}
}
```

아래 발췌는 병합된 업스트림 응답이 여러 팔로워에게 안전하게 복제되는 `pkg/gate/transport.go` 경계 코드입니다. `fn` 내부에서 `resp.Body`를 `io.ReadAll`로 읽어 두고, `Do`가 반환한 `bufferedResponse`를 `cloneResponse`로 복제해 각 대기자 고루틴이 독립된 `Body` 리더와 `Header` 맵을 갖도록 보장합니다.

```go
// pkg/gate/transport.go (Single-Flight 응답 버퍼링 및 대기자별 복제 발췌)
package gate

import (
	"bytes"
	"io"
	"net/http"
)

type bufferedResponse struct {
	resp *http.Response
	body []byte
}

func cloneResponse(orig *http.Response, bodyBytes []byte, req *http.Request) *http.Response {
	cloned := *orig
	cloned.Header = orig.Header.Clone()
	cloned.Trailer = orig.Trailer.Clone()
	cloned.Body = io.NopCloser(bytes.NewReader(bodyBytes))
	cloned.Request = req
	cloned.ContentLength = int64(len(bodyBytes))
	return &cloned
}
```

### 1.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지(`golang.org/x/sync/singleflight`) 없이 Go 표준 라이브러리만으로 참조 카운팅 `context.WithoutCancel` 기반 Single-Flight 그룹을 재구현하고, 다음 세 가지 불변식을 실행 검증합니다.

1. **리더 취소 시 팔로워 생존 및 성공:** 리더가 먼저 `cancel()`해도 `subs > 0`이면 업스트림은 `1`회만 끝까지 실행되며 팔로워는 정상 결과와 `shared=true`를 수신합니다.
2. **전원 취소 시 업스트림 즉시 중단:** 리더에 이어 마지막 팔로워까지 취소해 `subs == 0`이 되는 즉시 `execCtx.Done()`이 닫혀 업스트림 실행이 중단됩니다.
3. **20개 동시 요청 경합:** 동일 `RequestKey`로 `20`개 고루틴이 동시 진입해도 업스트림 호출은 `1`회만 수행되고 `19`개가 병합됩니다.

```go
package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"sync"
	"sync/atomic"
	"time"
)

type callResult struct {
	val any
	err error
}

type callState struct {
	cancel context.CancelFunc
	done   chan struct{}
	res    callResult
	mu     sync.Mutex
	subs   int
}

type CoalesceGroup struct {
	mu    sync.Mutex
	calls map[string]*callState
}

func NewCoalesceGroup() *CoalesceGroup {
	return &CoalesceGroup{calls: make(map[string]*callState)}
}

func RequestKey(method, path string, body []byte) string {
	sum := sha256.Sum256(body)
	return method + " " + path + "#" + hex.EncodeToString(sum[:])
}

func (g *CoalesceGroup) Do(ctx context.Context, key string, fn func(execCtx context.Context) (any, error)) (any, error, bool) {
	if ctx.Err() != nil {
		return nil, ctx.Err(), false
	}

	g.mu.Lock()
	if st, ok := g.calls[key]; ok {
		st.mu.Lock()
		if st.subs > 0 {
			st.subs++
			st.mu.Unlock()
			g.mu.Unlock()
			return g.wait(ctx, key, st, true)
		}
		st.mu.Unlock()
		delete(g.calls, key)
	}

	execCtx, cancel := context.WithCancel(context.WithoutCancel(ctx))
	st := &callState{
		cancel: cancel,
		done:   make(chan struct{}),
		subs:   1,
	}
	g.calls[key] = st
	g.mu.Unlock()

	go func() {
		var val any
		var err error
		defer func() {
			st.res = callResult{val: val, err: err}
			close(st.done)
			g.mu.Lock()
			if g.calls[key] == st {
				delete(g.calls, key)
			}
			g.mu.Unlock()
			cancel()
		}()
		val, err = fn(execCtx)
	}()

	return g.wait(ctx, key, st, false)
}

func (g *CoalesceGroup) wait(ctx context.Context, key string, st *callState, isFollower bool) (any, error, bool) {
	select {
	case <-st.done:
		return st.res.val, st.res.err, isFollower
	case <-ctx.Done():
		st.mu.Lock()
		st.subs--
		shouldCancel := st.subs <= 0
		st.mu.Unlock()
		if shouldCancel {
			st.cancel()
			g.mu.Lock()
			if g.calls[key] == st {
				delete(g.calls, key)
			}
			g.mu.Unlock()
		}
		return nil, ctx.Err(), isFollower
	}
}

func must(cond bool, msg string) {
	if !cond {
		panic(msg)
	}
}

func main() {
	// 시나리오 1: 리더 취소 시 팔로워 정상 수신 및 업스트림 1회 완수 검증
	group := NewCoalesceGroup()
	key1 := RequestKey("POST", "/v1/chat/completions", []byte(`{"model":"gpt-4o","q":1}`))

	started := make(chan struct{})
	releaseUpstream := make(chan struct{})
	upstreamFinished := make(chan struct{})
	var upstreamCalls atomic.Int32

	leaderCtx, leaderCancel := context.WithCancel(context.Background())
	followerCtx := context.Background()

	var wg sync.WaitGroup
	var leaderErr error
	var followerVal any
	var followerErr error
	var followerShared bool

	wg.Add(1)
	go func() {
		defer wg.Done()
		_, leaderErr, _ = group.Do(leaderCtx, key1, func(execCtx context.Context) (any, error) {
			upstreamCalls.Add(1)
			close(started)
			select {
			case <-releaseUpstream:
				close(upstreamFinished)
				return "upstream-ok", nil
			case <-execCtx.Done():
				return nil, execCtx.Err()
			}
		})
	}()

	<-started

	wg.Add(1)
	go func() {
		defer wg.Done()
		followerVal, followerErr, followerShared = group.Do(followerCtx, key1, func(execCtx context.Context) (any, error) {
			upstreamCalls.Add(1)
			return "unexpected", nil
		})
	}()

	// 팔로워가 subs=2로 합류할 수 있도록 짧게 양보한 뒤 리더 취소
	time.Sleep(15 * time.Millisecond)
	leaderCancel()
	time.Sleep(15 * time.Millisecond)

	// 리더 취소 직후 업스트림 완료 신호 전달
	close(releaseUpstream)
	wg.Wait()

	must(errors.Is(leaderErr, context.Canceled), fmt.Sprintf("expected leader Canceled, got %v", leaderErr))
	must(followerErr == nil, fmt.Sprintf("expected follower success, got %v", followerErr))
	must(followerVal == "upstream-ok" && followerShared, "expected shared upstream-ok for follower")
	must(upstreamCalls.Load() == 1, fmt.Sprintf("expected 1 upstream call, got %d", upstreamCalls.Load()))
	<-upstreamFinished

	// 시나리오 2: 전원 취소 시 업스트림 즉시 중단 검증
	key2 := RequestKey("POST", "/v1/chat/completions", []byte(`{"model":"gpt-4o","q":2}`))
	started2 := make(chan struct{})
	upstreamAborted := make(chan struct{})

	ctx1, cancel1 := context.WithCancel(context.Background())
	ctx2, cancel2 := context.WithCancel(context.Background())

	var wg2 sync.WaitGroup
	abortableFn := func(execCtx context.Context) (any, error) {
		close(started2)
		select {
		case <-time.After(3 * time.Second):
			return "too-slow", nil
		case <-execCtx.Done():
			close(upstreamAborted)
			return nil, execCtx.Err()
		}
	}

	wg2.Add(1)
	go func() {
		defer wg2.Done()
		_, _, _ = group.Do(ctx1, key2, abortableFn)
	}()

	<-started2

	wg2.Add(1)
	go func() {
		defer wg2.Done()
		_, _, _ = group.Do(ctx2, key2, abortableFn)
	}()

	time.Sleep(15 * time.Millisecond)
	cancel1()

	select {
	case <-upstreamAborted:
		panic("upstream aborted while caller 2 was still active")
	case <-time.After(20 * time.Millisecond):
	}

	cancel2()
	wg2.Wait()

	select {
	case <-upstreamAborted:
	case <-time.After(300 * time.Millisecond):
		panic("upstream was not aborted after all callers cancelled")
	}

	// 시나리오 3: 20개 동시 요청 경합 병합 검증
	key3 := RequestKey("POST", "/v1/query", []byte(`{"query":"identical"}`))
	var calls3 atomic.Int32
	var shared3 atomic.Int32
	var wg3 sync.WaitGroup
	for range 20 {
		wg3.Add(1)
		go func() {
			defer wg3.Done()
			val, err, shared := group.Do(context.Background(), key3, func(execCtx context.Context) (any, error) {
				calls3.Add(1)
				time.Sleep(25 * time.Millisecond)
				return "coalesced-ok", nil
			})
			must(err == nil && val == "coalesced-ok", "unexpected concurrent error")
			if shared {
				shared3.Add(1)
			}
		}()
	}
	wg3.Wait()
	must(calls3.Load() == 1, fmt.Sprintf("expected 1 call, got %d", calls3.Load()))
	must(shared3.Load() == 19, fmt.Sprintf("expected 19 shared callers, got %d", shared3.Load()))

	fmt.Println("Chapter 1 Context-Isolated Single-Flight verified: leader-cancel, all-cancel, 20-way coalescing.")
}
```

### 1.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. 리더가 취소했는데 `Gateway.RoundTrip`의 `RequestKey`가 `Method`, `URL.Path`, `Body`만 포함하고 테넌트나 인증 헤더는 제외하는 이유는 무엇입니까? 서로 다른 테넌트의 동일 프롬프트가 병합되면 정보 누출 위험이 있지 않습니까?**
>   **A.** `RequestKey`를 `Method + " " + URL.Path + "#" + sha256(body)`로 정의한 것은 공개 또는 공통 모델 호출의 중복 억제를 전제로 한 설계입니다. 만약 응답에 테넌트별 컨텍스트나 개인화된 헤더가 반영되는 멀티테넌트 엔드포인트를 프록시한다면, `RequestKey`에 `tenantKey`를 포함해야 테넌트 간 캐시/병합 경계 교차를 막을 수 있습니다. 또한 현재 구현에서는 `st.cancel()` 호출 시 `g.sfg.Forget(key)`를 함께 실행하지만, `Go` 런타임상 이미 기동된 `fn(execCtx)`가 `execCtx.Done()`을 감지하고 `defer`를 마칠 때까지 백그라운드 고루틴 1개는 `execCtx` 종료 신호에 따라 정리됩니다.
> - **Q. 요청 본문이 `MaxBodyBytes`(기본 `10MB`)를 초과하면 `Gateway.RoundTrip`은 어떤 동작을 합니까?**
>   **A.** `transport.go`와 `failover.go` 모두 `io.LimitReader(req.Body, maxBodyBytes)`로 읽기 상한을 제한하므로 `10MB`를 넘는 페이로드는 OOM을 유발하지 않고 `10MB` 지점에서 잘립니다. 따라서 `10MB` 초과 요청을 안전하게 거부(`413 Payload Too Large`)하려면 `LimitReader`를 `maxBodyBytes + 1`로 읽어 초과 여부를 명시적으로 판별해 오류를 반환하도록 경계 검사를 추가해야 합니다.

---

<a id="ch2-ratelimit-breaker-failover"></a>
## 2장. 테넌트별 토큰 버킷 레이트 리미터, Half-Open 단일 프로브 서킷 브레이커 및 Failover 라우터

### 2.1 문제 정의와 기저 런타임·시스템 원리

외부 API 게이트웨이에서 유량 제어, 장애 차단, 우회 라우팅은 각각 독립적으로 구현되면 경계 지점에서 틈이 생깁니다. `aigate`는 이 세 계층을 다음 인과 사슬로 결합합니다.

1. **테넌트별 토큰 버킷 레이트 리미터 (`pkg/gate/ratelimit.go`, `pkg/gate/transport.go`):**
   - `Gateway.RoundTrip`은 요청 헤더의 `X-Tenant-ID` → `Authorization: Bearer <token>` → `"default"` 순서로 테넌트 식별자(`tenantKey`)를 추출합니다.
   - 각 테넌트는 `golang.org/x/time/rate.NewLimiter` 기반의 독립 토큰 버킷(`RequestsPerSecond`, `math.Ceil(Burst)`)을 가집니다.
   - 단순 bool 판정(`AllowN`) 대신 `b.limiter.ReserveN(now, 1)`을 호출하는 이유가 핵심입니다. `AllowN`은 거부 시 재시도 가능 시점을 알려 주지 못하지만, `ReserveN`은 `r.DelayFrom(now)`로 다음 토큰 생성까지 남은 정확한 대기 시간을 산출합니다. `delay == 0`이면 토큰 소비가 확정되고, `delay > 0`이면 **`r.CancelAt(now)`를 호출해 예약을 되돌린 뒤** `math.Ceil(retryAfter.Seconds())`(최소 `1`초)를 HTTP `429 Too Many Requests`의 `Retry-After` 헤더로 내려줍니다. 만약 `CancelAt`을 생략하면 거절된 요청까지 미래 토큰을 선점해 정상 요청의 회복 시간을 늦추게 됩니다.
   - 수명이 다한 테넌트 키가 맵(`buckets map[string]*tenantBucket`)을 무한히 키우지 않도록 `lastAccess`를 기록하고 `SweepIdle(now)`로 `IdleTTL`(기본 `10분`) 초과 버킷을 제거합니다. (참고로 `@3274e4c` 코드베이스에서는 `SweepIdle`이 공개 메서드로 제공되며, 백그라운드 고루틴이 자동 호출하지는 않으므로 호출자 또는 데몬 주기 작업이 명시적으로 `SweepIdle(time.Now())`를 트리거해야 합니다.)

2. **2단계 서킷 브레이커와 Half-Open 단일 프로브 (`pkg/gate/breaker.go`):**
   - `sony/gobreaker/v2`의 `TwoStepCircuitBreaker[any]`를 `sync.Mutex`와 `openedAt`/`lastNow` 벽시계 추적으로 감쌉니다([서킷 브레이커 원리](../cs/systems/04-distributed-and-verification.md#circuit-breaker-and-bulkhead-isolation)).
   - `Execute(fn)` 대신 `Allow()`가 `(doneFn, err)`를 돌려주는 **2단계(Two-Step) API**를 채택한 이유는, HTTP 전송 계층이 브레이커 허용 여부를 확인한 뒤 요청을 복제·URL 재작성·외부 전송하고, 응답을 받은 뒤에야 HTTP 상태 코드(`>= 500` 또는 `429`)나 네트워크 오류 여부를 평가해 `done(false)`/`done(true)`를 보고하기 때문입니다. 또한 `doneFn` 내부를 `sync.Once`로 감싸 중복 호출로 인한 카운터 오염을 막습니다.
   - `gobreaker.Settings`에는 `Timeout: time.Nanosecond`를 두고, 실제 `Open` 유지 시간(`Cooldown`) 판정은 `CircuitBreaker.Allow(now)`에서 `!cb.openedAt.IsZero() && now.Sub(cb.openedAt) < cb.cfg.Cooldown`으로 제어합니다. 이로써 테스트에서 `time.Sleep` 없이 임의의 시각 `t0.Add(...)`를 주입해 쿨다운 경과 전후를 결정론적으로 검증할 수 있습니다.
   - 쿨다운이 지나 `Half-Open`으로 넘어가면 `MaxRequests: uint32(cb.cfg.MaxHalfOpenProbes)`(기본 `1`) 제약이 작동합니다. 첫 번째 프로브 요청이 진행 중인 동안 들어온 동시 요청은 `cb.cb.Allow()`에서 즉시 거절(`ErrHalfOpenSaturated` 성격의 fast-fail)되어 업스트림 회복 직후의 트래픽 쇄도를 막고 곧바로 다음 프로바이더로 우회합니다. 프로브가 성공(`done(true)`)하면 `Closed`로 복구되고 `openedAt`을 초기화하며, 실패(`done(false)`)하면 즉시 `Open`으로 재진입해 `openedAt`을 갱신합니다.

```text
                ConsecutiveFailures >= FailureThreshold
  [StateClosed] ────────────────────────────────────────▶ [StateOpen]
        ▲                                                      │
        │                                    now - openedAt >= Cooldown
        │ probe done(true)                                     ▼
  [StateClosed] ◀─────────── [StateHalfOpen (MaxHalfOpenProbes = 1)]
                                  │                        ▲
                                  └─ probe done(false) ────┘ (동시 프로브는 즉시 거절 → Failover)
```

3. **우선순위 기반 Failover 라우터 (`pkg/gate/failover.go`, `pkg/gate/config.go`):**
   - `NewFailoverRouter`는 `slices.SortFunc`와 `cmp.Compare`로 `ProviderConfig.Priority` 오름차순(`1`이 Primary, `2`가 Fallback)으로 프로바이더 슬라이스를 고정 정렬합니다.
   - `RoundTrip` 시작 시 요청 본문을 `MaxBodyBytes` 한도 내에서 읽어 `req.GetBody`를 구성하므로, 1순위 프로바이더 호출이 본문을 소비하고 실패해도 2순위 프로바이더는 새 `bytes.NewReader`를 다시 받습니다.
   - 루프를 돌며 ① `p.breaker.Allow(time.Now())`가 거절되거나, ② `p.client.Do(outReq)`가 네트워크/타임아웃 에러를 내거나(단, `req.Context().Err() != nil`이면 클라이언트 취소이므로 즉시 중단), ③ 응답 상태가 `>= 500` 또는 `429 Too Many Requests`이면 `done(false)`를 보고하고 `resp.Body.Close()`로 커넥션 풀 누수를 막은 뒤 `failovers++` 및 `failoverTotal.Add(1)` 후 다음 프로바이더로 이동합니다([http.Client 커넥션 드레인](../languages/go.md#http-client-transport-timeouts-and-drain)).
   - 반대로 `2xx`, `3xx`, 그리고 `429`가 아닌 `4xx`(예: `400 Bad Request`, `401`)는 업스트림 장애가 아닌 정상 응답 처리 결과이므로 `done(true)`를 기록하고 `X-AIGate-Provider`와 `X-AIGate-Failover-Count` 헤더를 붙여 반환합니다.

### 2.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

단순 슬라이딩 카운터 레이트 리미터 대신 토큰 버킷을 택한 이유는 경계 시점 2배 버스트 문제를 피하면서도 순간 버스트(`Burst`)를 허용하고 `ReserveN`으로 정확한 `Retry-After` 초 단위를 산출하기 위함입니다. 또한 프로바이더당 1개의 전역 서킷을 두지 않고 `upstreamProvider`마다 독립 `CircuitBreaker`를 배정해 Primary 장애가 Fallback 경로까지 막지 않도록 분리했습니다.

```go
// pkg/gate/ratelimit.go (ReserveN + CancelAt 기반 Retry-After 산출 및 유휴 버킷 정리)
package gate

import (
	"math"
	"sync"
	"time"

	"golang.org/x/time/rate"
)

type tenantBucket struct {
	limiter    *rate.Limiter
	lastAccess time.Time
}

type TokenBucketLimiter struct {
	mu      sync.Mutex
	cfg     RateLimitConfig
	buckets map[string]*tenantBucket
}

func (l *TokenBucketLimiter) Take(tenantKey string, now time.Time) (bool, time.Duration, float64) {
	if tenantKey == "" {
		tenantKey = "default"
	}

	l.mu.Lock()
	defer l.mu.Unlock()

	b, exists := l.buckets[tenantKey]
	if !exists {
		b = &tenantBucket{
			limiter:    rate.NewLimiter(rate.Limit(l.cfg.RequestsPerSecond), int(math.Ceil(l.cfg.Burst))),
			lastAccess: now,
		}
		l.buckets[tenantKey] = b
	}
	b.lastAccess = now

	r := b.limiter.ReserveN(now, 1)
	if !r.OK() {
		return false, time.Hour, b.limiter.TokensAt(now)
	}

	delay := r.DelayFrom(now)
	if delay == 0 {
		return true, 0, b.limiter.TokensAt(now)
	}

	r.CancelAt(now)
	return false, delay, b.limiter.TokensAt(now)
}

func (l *TokenBucketLimiter) SweepIdle(now time.Time) int {
	l.mu.Lock()
	defer l.mu.Unlock()

	evicted := 0
	for key, b := range l.buckets {
		if now.Sub(b.lastAccess) > l.cfg.IdleTTL {
			delete(l.buckets, key)
			evicted++
		}
	}
	return evicted
}
```

```go
// pkg/gate/breaker.go (gobreaker.TwoStepCircuitBreaker 기반 Cooldown 및 단일 프로브 게이트)
package gate

import (
	"errors"
	"sync"
	"time"

	"github.com/sony/gobreaker/v2"
)

type CircuitBreaker struct {
	mu       sync.Mutex
	cfg      BreakerConfig
	cb       *gobreaker.TwoStepCircuitBreaker[any]
	openedAt time.Time
	lastNow  time.Time
}

func (cb *CircuitBreaker) init() {
	st := gobreaker.Settings{
		MaxRequests: uint32(cb.cfg.MaxHalfOpenProbes),
		Timeout:     time.Nanosecond,
		ReadyToTrip: func(counts gobreaker.Counts) bool {
			return counts.ConsecutiveFailures >= uint32(cb.cfg.FailureThreshold)
		},
		OnStateChange: func(name string, from, to gobreaker.State) {
			if to == gobreaker.StateOpen {
				cb.openedAt = cb.lastNow
			} else if to == gobreaker.StateClosed {
				cb.openedAt = time.Time{}
			}
		},
	}
	cb.cb = gobreaker.NewTwoStepCircuitBreaker[any](st)
	cb.openedAt = time.Time{}
}

func (cb *CircuitBreaker) Allow(now time.Time) (bool, func(success bool)) {
	cb.mu.Lock()
	defer cb.mu.Unlock()

	cb.lastNow = now

	if !cb.openedAt.IsZero() && now.Sub(cb.openedAt) < cb.cfg.Cooldown {
		return false, nil
	}

	done, err := cb.cb.Allow()
	if err != nil {
		return false, nil
	}

	var once sync.Once
	return true, func(success bool) {
		once.Do(func() {
			cb.mu.Lock()
			defer cb.mu.Unlock()
			cb.lastNow = time.Now()
			if success {
				done(nil)
			} else {
				done(errors.New("request failed"))
			}
		})
	}
}
```

```go
// pkg/gate/failover.go (우선순위 정렬, 본문 GetBody 복제, 5xx/429 우회 및 호출자 취소 즉시 중단)
package gate

import (
	"bytes"
	"cmp"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"slices"
	"strconv"
	"sync/atomic"
	"time"
)

func (r *FailoverRouter) RoundTrip(req *http.Request) (*http.Response, error) {
	if len(r.providers) == 0 {
		return nil, ErrAllProvidersFailed
	}

	var bodyBytes []byte
	if req.Body != nil && req.Body != http.NoBody {
		var err error
		bodyBytes, err = io.ReadAll(io.LimitReader(req.Body, r.maxBodyBytes))
		_ = req.Body.Close()
		if err != nil {
			return nil, err
		}
		req.GetBody = func() (io.ReadCloser, error) {
			return io.NopCloser(bytes.NewReader(bodyBytes)), nil
		}
		req.Body, _ = req.GetBody()
	}

	failovers := 0
	var lastErr error

	for _, p := range r.providers {
		allowed, done := p.breaker.Allow(time.Now())
		if !allowed {
			failovers++
			r.failoverTotal.Add(1)
			continue
		}

		outReq := req.Clone(req.Context())
		if p.config.BaseURL != "" {
			baseURL, err := url.Parse(p.config.BaseURL)
			if err == nil {
				outReq.URL.Scheme = baseURL.Scheme
				outReq.URL.Host = baseURL.Host
				outReq.Host = baseURL.Host
				if baseURL.Path != "" && baseURL.Path != "/" {
					if joined, joinErr := url.JoinPath(baseURL.Path, outReq.URL.Path); joinErr == nil {
						outReq.URL.Path = joined
					}
				}
			}
		}
		if p.config.APIKey != "" {
			outReq.Header.Set("Authorization", "Bearer "+p.config.APIKey)
		}
		if req.GetBody != nil {
			outReq.Body, _ = req.GetBody()
		}

		resp, err := p.client.Do(outReq)
		if err != nil {
			done(false)
			lastErr = err
			if req.Context().Err() != nil {
				return nil, req.Context().Err()
			}
			failovers++
			r.failoverTotal.Add(1)
			continue
		}

		if resp.StatusCode >= 500 || resp.StatusCode == http.StatusTooManyRequests {
			done(false)
			_ = resp.Body.Close()
			lastErr = &httpError{statusCode: resp.StatusCode, status: resp.Status}
			failovers++
			r.failoverTotal.Add(1)
			continue
		}

		done(true)
		resp.Header.Set("X-AIGate-Provider", p.config.Name)
		resp.Header.Set("X-AIGate-Failover-Count", strconv.Itoa(failovers))
		return resp, nil
	}

	if lastErr != nil {
		return nil, fmt.Errorf("%w: %v", ErrAllProvidersFailed, lastErr)
	}
	return nil, ErrAllProvidersFailed
}
```

### 2.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지(`x/time/rate`, `sony/gobreaker/v2`) 없이 Go 표준 라이브러리만으로 테넌트별 토큰 버킷(연속 시간 기반 리필 · `Retry-After` 계산 · `SweepIdle`), Half-Open 단일 프로브 3상태 서킷 브레이커 상태 머신, 그리고 우선순위 기반 `FailoverRouter`를 재구현하고 전이 불변식을 실행 검증합니다.

```go
package main

import (
	"bytes"
	"cmp"
	"fmt"
	"io"
	"math"
	"net/http"
	"net/url"
	"slices"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

// 1. 테넌트별 토큰 버킷 레이트 리미터
type RateLimitConfig struct {
	RPS     float64
	Burst   float64
	IdleTTL time.Duration
}

type tokenBucket struct {
	tokens     float64
	lastRefill time.Time
	lastAccess time.Time
}

type TokenBucketLimiter struct {
	mu      sync.Mutex
	cfg     RateLimitConfig
	buckets map[string]*tokenBucket
}

func NewTokenBucketLimiter(cfg RateLimitConfig) *TokenBucketLimiter {
	return &TokenBucketLimiter{cfg: cfg, buckets: make(map[string]*tokenBucket)}
}

func (l *TokenBucketLimiter) Take(tenant string, now time.Time) (bool, time.Duration, float64) {
	if tenant == "" {
		tenant = "default"
	}
	l.mu.Lock()
	defer l.mu.Unlock()

	b, ok := l.buckets[tenant]
	if !ok {
		b = &tokenBucket{tokens: l.cfg.Burst, lastRefill: now, lastAccess: now}
		l.buckets[tenant] = b
	}
	if elapsed := now.Sub(b.lastRefill).Seconds(); elapsed > 0 {
		b.tokens = math.Min(l.cfg.Burst, b.tokens+elapsed*l.cfg.RPS)
		b.lastRefill = now
	}
	b.lastAccess = now

	if b.tokens >= 1.0 {
		b.tokens -= 1.0
		return true, 0, b.tokens
	}

	deficit := 1.0 - b.tokens
	delay := time.Duration((deficit / l.cfg.RPS) * float64(time.Second))
	return false, delay, b.tokens
}

func (l *TokenBucketLimiter) SweepIdle(now time.Time) int {
	l.mu.Lock()
	defer l.mu.Unlock()
	evicted := 0
	for k, b := range l.buckets {
		if now.Sub(b.lastAccess) > l.cfg.IdleTTL {
			delete(l.buckets, k)
			evicted++
		}
	}
	return evicted
}

// 2. 3상태 서킷 브레이커 (Half-Open 단일 프로브 가드)
type BreakerState int

const (
	StateClosed BreakerState = iota
	StateHalfOpen
	StateOpen
)

type BreakerConfig struct {
	FailureThreshold  int
	Cooldown          time.Duration
	MaxHalfOpenProbes int
}

type CircuitBreaker struct {
	mu                  sync.Mutex
	cfg                 BreakerConfig
	state               BreakerState
	consecutiveFailures int
	openedAt            time.Time
	inFlightProbes      int
}

func NewCircuitBreaker(cfg BreakerConfig) *CircuitBreaker {
	if cfg.MaxHalfOpenProbes <= 0 {
		cfg.MaxHalfOpenProbes = 1
	}
	return &CircuitBreaker{cfg: cfg, state: StateClosed}
}

func (cb *CircuitBreaker) StateAt(now time.Time) BreakerState {
	cb.mu.Lock()
	defer cb.mu.Unlock()
	if cb.state == StateOpen && now.Sub(cb.openedAt) >= cb.cfg.Cooldown {
		return StateHalfOpen
	}
	return cb.state
}

func (cb *CircuitBreaker) Allow(now time.Time) (bool, func(success bool)) {
	cb.mu.Lock()
	defer cb.mu.Unlock()

	if cb.state == StateOpen {
		if now.Sub(cb.openedAt) < cb.cfg.Cooldown {
			return false, nil
		}
		cb.state = StateHalfOpen
		cb.inFlightProbes = 0
	}

	if cb.state == StateHalfOpen {
		if cb.inFlightProbes >= cb.cfg.MaxHalfOpenProbes {
			return false, nil
		}
		cb.inFlightProbes++
	}

	var once sync.Once
	return true, func(success bool) {
		once.Do(func() {
			cb.mu.Lock()
			defer cb.mu.Unlock()

			if cb.state == StateHalfOpen {
				if cb.inFlightProbes > 0 {
					cb.inFlightProbes--
				}
				if success {
					cb.state = StateClosed
					cb.consecutiveFailures = 0
					cb.openedAt = time.Time{}
				} else {
					cb.state = StateOpen
					cb.openedAt = now
				}
				return
			}

			if success {
				cb.consecutiveFailures = 0
				return
			}
			cb.consecutiveFailures++
			if cb.consecutiveFailures >= cb.cfg.FailureThreshold {
				cb.state = StateOpen
				cb.openedAt = now
			}
		})
	}
}

// 3. 우선순위 기반 FailoverRouter
type Provider struct {
	Name     string
	BaseURL  string
	Priority int
	Breaker  *CircuitBreaker
	RT       http.RoundTripper
}

type FailoverRouter struct {
	providers     []*Provider
	maxBodyBytes  int64
	failoverTotal atomic.Uint64
	nowFn         func() time.Time
}

func NewFailoverRouter(providers []*Provider, maxBodyBytes int64, nowFn func() time.Time) *FailoverRouter {
	sorted := slices.Clone(providers)
	slices.SortFunc(sorted, func(a, b *Provider) int {
		return cmp.Compare(a.Priority, b.Priority)
	})
	return &FailoverRouter{providers: sorted, maxBodyBytes: maxBodyBytes, nowFn: nowFn}
}

func (r *FailoverRouter) RoundTrip(req *http.Request) (*http.Response, error) {
	var bodyBytes []byte
	if req.Body != nil && req.Body != http.NoBody {
		var err error
		bodyBytes, err = io.ReadAll(io.LimitReader(req.Body, r.maxBodyBytes))
		_ = req.Body.Close()
		if err != nil {
			return nil, err
		}
		req.GetBody = func() (io.ReadCloser, error) {
			return io.NopCloser(bytes.NewReader(bodyBytes)), nil
		}
	}

	failovers := 0
	var lastErr error
	for _, p := range r.providers {
		allowed, done := p.Breaker.Allow(r.nowFn())
		if !allowed {
			failovers++
			r.failoverTotal.Add(1)
			continue
		}

		outReq := req.Clone(req.Context())
		if base, err := url.Parse(p.BaseURL); err == nil {
			outReq.URL.Scheme = base.Scheme
			outReq.URL.Host = base.Host
			outReq.Host = base.Host
		}
		if req.GetBody != nil {
			outReq.Body, _ = req.GetBody()
		}

		resp, err := p.RT.RoundTrip(outReq)
		if err != nil {
			done(false)
			lastErr = err
			if req.Context().Err() != nil {
				return nil, req.Context().Err()
			}
			failovers++
			r.failoverTotal.Add(1)
			continue
		}

		if resp.StatusCode >= 500 || resp.StatusCode == http.StatusTooManyRequests {
			done(false)
			_ = resp.Body.Close()
			lastErr = fmt.Errorf("upstream status %d", resp.StatusCode)
			failovers++
			r.failoverTotal.Add(1)
			continue
		}

		done(true)
		resp.Header.Set("X-AIGate-Provider", p.Name)
		resp.Header.Set("X-AIGate-Failover-Count", strconv.Itoa(failovers))
		return resp, nil
	}
	return nil, fmt.Errorf("all providers failed: %w", lastErr)
}

type rtFunc func(*http.Request) (*http.Response, error)

func (f rtFunc) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }

func must(cond bool, msg string) {
	if !cond {
		panic(msg)
	}
}

func main() {
	// 검증 A: 테넌트별 토큰 버킷 & Retry-After & SweepIdle
	t0 := time.Unix(1_700_000_000, 0)
	limiter := NewTokenBucketLimiter(RateLimitConfig{RPS: 2.0, Burst: 2.0, IdleTTL: 100 * time.Millisecond})

	ok1, _, rem1 := limiter.Take("tenant-a", t0)
	ok2, _, rem2 := limiter.Take("tenant-a", t0)
	ok3, retryAfter, _ := limiter.Take("tenant-a", t0)
	must(ok1 && rem1 == 1.0, "expected 1st token consumed")
	must(ok2 && rem2 == 0.0, "expected 2nd token consumed")
	must(!ok3 && retryAfter == 500*time.Millisecond, fmt.Sprintf("expected 500ms retryAfter, got %v", retryAfter))

	okB, _, _ := limiter.Take("tenant-b", t0)
	must(okB, "tenant-b quota must be isolated from tenant-a")

	okRefill, _, _ := limiter.Take("tenant-a", t0.Add(500*time.Millisecond))
	must(okRefill, "expected tenant-a refilled after 500ms")
	must(limiter.SweepIdle(t0.Add(700*time.Millisecond)) == 2, "expected 2 idle buckets evicted")

	// 검증 B: 서킷 브레이커 Half-Open 단일 프로브 상태 머신
	cb := NewCircuitBreaker(BreakerConfig{FailureThreshold: 2, Cooldown: 100 * time.Millisecond, MaxHalfOpenProbes: 1})
	_, d1 := cb.Allow(t0)
	d1(false)
	_, d2 := cb.Allow(t0)
	d2(false)
	must(cb.StateAt(t0) == StateOpen, "expected StateOpen after 2 failures")

	duringCooldown, _ := cb.Allow(t0.Add(40 * time.Millisecond))
	must(!duringCooldown, "expected fast-fail during cooldown")

	tProbe1 := t0.Add(120 * time.Millisecond)
	probeOK, probeDone := cb.Allow(tProbe1)
	must(probeOK, "expected single probe admitted in HalfOpen")
	conc1, _ := cb.Allow(tProbe1)
	conc2, _ := cb.Allow(tProbe1)
	must(!conc1 && !conc2, "expected concurrent probes rejected while 1st probe is in flight")

	// 프로브 실패 -> Open 재진입
	probeDone(false)
	must(cb.StateAt(tProbe1) == StateOpen, "expected StateOpen after failed probe")

	// 다음 쿨다운 경과 후 프로브 성공 -> Closed 복구
	tProbe2 := tProbe1.Add(120 * time.Millisecond)
	probe2OK, probe2Done := cb.Allow(tProbe2)
	must(probe2OK, "expected probe2 admitted after second cooldown")
	probe2Done(true)
	must(cb.StateAt(tProbe2) == StateClosed, "expected StateClosed after successful probe")

	// 검증 C: Primary 503 -> Open 우회 + 본문 재생성 + 400 비우회
	clock := t0
	var primaryHits, fallbackHits atomic.Int32
	var primaryReturn400 atomic.Bool

	primary := &Provider{
		Name:     "primary",
		BaseURL:  "http://primary.local",
		Priority: 1,
		Breaker:  NewCircuitBreaker(BreakerConfig{FailureThreshold: 2, Cooldown: time.Second, MaxHalfOpenProbes: 1}),
		RT: rtFunc(func(req *http.Request) (*http.Response, error) {
			primaryHits.Add(1)
			raw, _ := io.ReadAll(req.Body)
			must(string(raw) == `{"prompt":"hi"}`, fmt.Sprintf("body lost on attempt: %q", string(raw)))
			if primaryReturn400.Load() {
				return &http.Response{
					StatusCode: http.StatusBadRequest,
					Header:     make(http.Header),
					Body:       io.NopCloser(strings.NewReader(`{"error":"bad request"}`)),
				}, nil
			}
			return &http.Response{
				StatusCode: http.StatusServiceUnavailable,
				Header:     make(http.Header),
				Body:       io.NopCloser(strings.NewReader(`{"error":"503"}`)),
			}, nil
		}),
	}
	fallback := &Provider{
		Name:     "fallback",
		BaseURL:  "http://fallback.local",
		Priority: 2,
		Breaker:  NewCircuitBreaker(BreakerConfig{FailureThreshold: 2, Cooldown: time.Second, MaxHalfOpenProbes: 1}),
		RT: rtFunc(func(req *http.Request) (*http.Response, error) {
			fallbackHits.Add(1)
			raw, _ := io.ReadAll(req.Body)
			must(string(raw) == `{"prompt":"hi"}`, fmt.Sprintf("body lost on failover: %q", string(raw)))
			return &http.Response{
				StatusCode: http.StatusOK,
				Header:     make(http.Header),
				Body:       io.NopCloser(strings.NewReader(`{"ok":true}`)),
			}, nil
		}),
	}

	router := NewFailoverRouter([]*Provider{fallback, primary}, 1024, func() time.Time { return clock })

	// 1회·2회 요청: Primary 503 -> Fallback 200 (Primary 서킷 Open)
	for range 2 {
		req, _ := http.NewRequest(http.MethodPost, "http://gw.local/v1/chat", strings.NewReader(`{"prompt":"hi"}`))
		resp, err := router.RoundTrip(req)
		must(err == nil && resp.StatusCode == http.StatusOK, "expected failover 200")
		must(resp.Header.Get("X-AIGate-Provider") == "fallback", "expected fallback provider")
		must(resp.Header.Get("X-AIGate-Failover-Count") == "1", "expected failover count 1")
		_ = resp.Body.Close()
	}
	must(primary.Breaker.StateAt(clock) == StateOpen, "expected primary breaker StateOpen")

	// 3회 요청: Primary Open 상태 -> Primary 호출 없이 Fallback 직행
	hitsBefore := primaryHits.Load()
	req3, _ := http.NewRequest(http.MethodPost, "http://gw.local/v1/chat", strings.NewReader(`{"prompt":"hi"}`))
	resp3, err := router.RoundTrip(req3)
	must(err == nil && primaryHits.Load() == hitsBefore, "expected primary skipped while circuit Open")
	must(resp3.Header.Get("X-AIGate-Provider") == "fallback", "expected fallback provider on open circuit")
	_ = resp3.Body.Close()

	// 쿨다운 경과 + Primary 400 Bad Request 반환 시: Fallback 우회 없이 400 직접 반환 및 Closed 복구
	clock = clock.Add(1500 * time.Millisecond)
	primaryReturn400.Store(true)
	fallbackBefore := fallbackHits.Load()
	req4, _ := http.NewRequest(http.MethodPost, "http://gw.local/v1/chat", strings.NewReader(`{"prompt":"hi"}`))
	resp4, err := router.RoundTrip(req4)
	must(err == nil && resp4.StatusCode == http.StatusBadRequest, "expected 400 passed through directly")
	must(fallbackHits.Load() == fallbackBefore, "400 Bad Request must not failover")
	must(resp4.Header.Get("X-AIGate-Failover-Count") == "0", "expected failover count 0")
	must(primary.Breaker.StateAt(clock) == StateClosed, "expected primary recovered to Closed on non-429 4xx")
	_ = resp4.Body.Close()

	fmt.Println("Chapter 2 RateLimiter, Half-Open Single-Probe Breaker & FailoverRouter verified.")
}
```

### 2.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. Primary가 `400 Bad Request`나 `401 Unauthorized`를 반환했을 때 Fallback으로 우회하지 않고 `done(true)`로 기록하는 이유는 무엇입니까?**
>   **A.** `400` 계열(`429` 제외)은 요청 스키마 오류나 잘못된 모델명·인증 키 등 호출자 또는 요청 자체의 결함을 의미합니다. 이를 장애로 간주해 Fallback으로 넘기면 다른 프로바이더에서도 동일한 `400`을 반복 유발하고 정상 프로바이더의 서킷까지 오염시킬 위험이 있으므로, `failover.go`는 `StatusCode >= 500 || StatusCode == 429`와 전송 오류만 페일오버·실패 카운트 대상으로 삼습니다.
> - **Q. `CircuitBreaker.Allow(now)`는 외부에서 주입한 `now`로 `Cooldown`을 검사하는데, `CircuitBreaker.State()` 및 `doneFn`에서는 왜 `time.Since`와 `time.Now()`를 사용합니까?**
>   **A.** `pkg/gate/breaker.go`의 `Allow(now)`와 `Trip(now)`는 테스트 결정론을 위해 `now` 파라미터를 받지만, `/metrics` 엔드포인트가 파라미터 없이 `b.State()`를 조회하고 비동기 `doneFn`은 요청 완료 시점의 실제 벽시계를 기록해야 하므로 `time.Since(cb.openedAt)`와 `time.Now()`를 사용합니다. 따라서 `Allow(now)`에서 합성 과거/미래 시각을 넣는 단위 테스트는 `State()` 역시 실제 시간 기준임에 유의해야 하며, 테스트 가능성을 더 높이려면 `CircuitBreaker` 생성 시 시계 함수(`nowFn func() time.Time`)를 주입하는 구조로 통일할 수 있습니다.
> - **Q. `TokenBucketLimiter.SweepIdle`은 언제 호출됩니까? 요청 유입이 멈추면 만료된 테넌트 버킷이 메모리에 계속 남지 않습니까?**
>   **A.** `@3274e4c`의 `Gateway`는 백그라운드 정리 고루틴을 자동 시작하지 않으며, `gateway.RateLimiter().SweepIdle(time.Now())` 메서드를 외부에서 주기적으로 호출하도록 노출되어 있습니다. `cmd/aigate/main.go` 데몬에서 장기 운영할 때는 `ctx.Done()`과 연동된 주기 티커를 붙여 `SweepIdle`을 실행해야 유휴 테넌트 맵의 메모리 증가를 억제할 수 있습니다.

---

<a id="ch3-sse-streaming-and-runtime"></a>
## 3장. `http.Flusher` 무버퍼 SSE 스트리밍 패스스루, 청크 단위 토큰 집계 및 데몬 런타임

### 3.1 문제 정의와 기저 런타임·시스템 원리

LLM 추론 응답에서 사용자가 체감하는 응답성은 전체 완료 시간보다 첫 토큰 도착 지연(TTFT, Time-To-First-Token)에 좌우됩니다. 일반 JSON API처럼 프록시가 업스트림 응답 본문을 `io.ReadAll`로 끝까지 모았다가 한 번에 `w.Write`하거나, Go 표준 `http.ResponseWriter` 내부 버퍼 및 앞단 리버스 프록시(Nginx 등)의 응답 버퍼가 가득 찰 때까지 소켓 송신을 지연하면 스트리밍의 의미가 사라집니다.

`aigate`는 스트리밍 요청의 식별부터 프록시 전송, 데몬 종료까지 세 가지 경계 메커니즘으로 처리합니다.

1. **요청 본문 최소 스캔과 Single-Flight 우회 (`pkg/gate/sse.go`, `pkg/gate/transport.go`):**
   - `IsSSERequest(req, body)`는 `Accept` 헤더에 `text/event-stream`이 포함되어 있거나 `gjson.GetBytes(body, "stream").Bool()`이 참인지 검사합니다. `encoding/json.Unmarshal` 대신 `tidwall/gjson`을 써서 수십 KB 프롬프트 배열을 역직렬화하지 않고 `"stream"` 불리언만 즉시 판별합니다.
   - `IsSSERequest`가 참이면 `Gateway.RoundTrip`은 `singleflight`를 건너뛰고 즉시 `g.failover.RoundTrip(req)`를 호출합니다. 스트리밍 응답을 `bufferedResponse`로 모으면 TTFT가 파괴되고, 동일 스트림을 여러 팔로워에게 분배할 수도 없기 때문입니다.
2. **프록시 버퍼링 차단 헤더와 `http.Flusher` 즉시 플러시 (`pkg/gate/sse.go`):**
   - `ServeHTTP`가 업스트림 응답의 `Content-Type`에서 `text/event-stream`을 감지(`IsSSEResponse`)하면 `ProxyStream(w, resp)`로 넘깁니다([ResponseWriter 인터페이스와 Unwrap 규율](../languages/go.md#response-writer-unwrap-and-header-commit)).
   - `ProxyStream`은 업스트림 헤더를 복사한 뒤 `Content-Type: text/event-stream`, `Cache-Control: no-cache`, `Connection: keep-alive`, `X-Accel-Buffering: no`를 강제 설정하고 `w.WriteHeader(resp.StatusCode)` 직후 `flusher.Flush()`를 호출해 첫 토큰 이전이라도 응답 헤더를 클라이언트 소켓으로 즉시 내보냅니다.
   - 본문 루프에서는 `4096`바이트 버퍼로 `resp.Body.Read(buf)`를 읽을 때마다 `n > 0`이면 즉시 `w.Write(buf[:n])`와 `flusher.Flush()`를 실행합니다.
   - **청크 경계 분할 JSON 라인과 토큰 사용량 집계의 설계 경계:** `@3274e4c`의 `ProxyStream`은 핫 패스 지연을 없애기 위해 `buf[:n]` 원시 바이트만 통과시키며, SSE `data:` 프레임 내부의 `usage` JSON 파싱은 포함하지 않습니다. 만약 게이트웨이에 테넌트별 스트리밍 토큰 사용량 집계(`prompt_tokens`, `completion_tokens`)를 추가할 때 `bufio.Scanner`나 `ReadString('\n')`로 바이트를 묶어 버리면, 개행 문자가 도착하기 전의 부분 토큰 전송이 막혀 TTFT가 나빠집니다. 따라서 반드시 **`w.Write(buf[:n]) + flusher.Flush()` 패스스루를 최우선으로 즉시 실행한 뒤, 동일한 `buf[:n]` 슬라이스를 별도의 비차단 라인 누적기(Line Accumulator)에 복제 공급**해 `\n`으로 끝난 완전한 `data: {...}` 라인만 JSON 파싱해야 네트워크 청크 분할(Split-Chunk JSON)과 무버퍼 TTFT 보장을 동시에 만족할 수 있습니다.
3. **관측성 엔드포인트와 `cmd/aigate` 우아한 종료 런타임 (`pkg/gate/transport.go`, `cmd/aigate/main.go`):**
   - `Gateway.ServeHTTP`는 `/healthz`(즉시 `200 OK`)와 `/metrics`(조회 시점마다 각 프로바이더의 `b.State()`를 `aigate_circuit_state{provider="..."}` 게이지에 동기화한 뒤 `promhttp.HandlerFor` 위임)를 노출합니다.
   - `cmd/aigate/main.go`는 `signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)`로 종료 시그널을 구독하고, 시그널 수신 시 `10 * time.Second` 타임아웃의 `server.Shutdown(shutdownCtx)`를 실행해 진행 중이던 업스트림 요청을 드레이닝한 뒤 종료합니다([시그널 수신과 무중단 종료](../languages/go.md#signal-notify-context-and-graceful-drain)).

### 3.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

`io.Copy(w, resp.Body)`는 내부적으로 `32KB` 버퍼가 차거나 `EOF`가 날 때까지 `Flush`를 호출하지 않으므로 SSE 전송에 쓸 수 없습니다. 또한 `httputil.ReverseProxy`의 `FlushInterval: -1` 옵션만으로도 즉시 플러시가 가능하지만, `aigate`는 이미 `http.RoundTripper` 인터페이스로 `http.Client` SDK 주입 모드를 제공해야 하므로 `Gateway.RoundTrip` 결과를 받아 처리하는 명시적 `ProxyStream(w, resp)`를 두어 `RoundTripper`와 `Handler` 양쪽 경계를 일원화했습니다.

```go
// pkg/gate/sse.go (gjson 스트리밍 판별 및 http.Flusher 무버퍼 패스스루)
package gate

import (
	"errors"
	"io"
	"net/http"
	"strings"

	"github.com/tidwall/gjson"
)

func IsSSERequest(req *http.Request, body []byte) bool {
	if strings.Contains(strings.ToLower(req.Header.Get("Accept")), "text/event-stream") {
		return true
	}
	return len(body) > 0 && gjson.GetBytes(body, "stream").Bool()
}

func IsSSEResponse(resp *http.Response) bool {
	if resp == nil {
		return false
	}
	return strings.Contains(strings.ToLower(resp.Header.Get("Content-Type")), "text/event-stream")
}

func ProxyStream(w http.ResponseWriter, resp *http.Response) error {
	defer resp.Body.Close()

	for k, vv := range resp.Header {
		for _, v := range vv {
			w.Header().Add(k, v)
		}
	}

	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")
	w.Header().Set("X-Accel-Buffering", "no")

	w.WriteHeader(resp.StatusCode)

	flusher, hasFlusher := w.(http.Flusher)
	if hasFlusher {
		flusher.Flush()
	}

	buf := make([]byte, 4096)
	for {
		n, err := resp.Body.Read(buf)
		if n > 0 {
			if _, writeErr := w.Write(buf[:n]); writeErr != nil {
				return writeErr
			}
			if hasFlusher {
				flusher.Flush()
			}
		}
		if err != nil {
			if errors.Is(err, io.EOF) {
				return nil
			}
			return err
		}
	}
}
```

```go
// pkg/gate/transport.go (ServeHTTP의 /healthz, /metrics 및 SSE 분기 발췌)
package gate

import (
	"fmt"
	"io"
	"net/http"
)

func (g *Gateway) ServeHTTP(w http.ResponseWriter, req *http.Request) {
	if req.URL.Path == "/healthz" {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`{"status":"ok"}`))
		return
	}

	if req.URL.Path == "/metrics" {
		for _, p := range g.failover.Providers() {
			state := 0
			if b := g.failover.GetProviderBreaker(p.Name); b != nil {
				state = int(b.State())
			}
			g.circuitGauge.WithLabelValues(p.Name).Set(float64(state))
		}
		g.promHandler.ServeHTTP(w, req)
		return
	}

	resp, err := g.RoundTrip(req)
	if err != nil {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusBadGateway)
		_, _ = fmt.Fprintf(w, `{"error":{"message":%q,"type":"gateway_error"}}`, err.Error())
		return
	}

	if IsSSEResponse(resp) {
		_ = ProxyStream(w, resp)
		return
	}

	for k, vv := range resp.Header {
		for _, v := range vv {
			w.Header().Add(k, v)
		}
	}
	w.WriteHeader(resp.StatusCode)
	_, _ = io.Copy(w, resp.Body)
	_ = resp.Body.Close()
}
```

```go
// cmd/aigate/main.go (signal.NotifyContext 기반 독립 프록시 데몬 및 10초 우아한 종료)
package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"
)

func runDaemon(listenAddr string, handler http.Handler) {
	server := &http.Server{
		Addr:         listenAddr,
		Handler:      handler,
		ReadTimeout:  60 * time.Second,
		WriteTimeout: 120 * time.Second,
		IdleTimeout:  120 * time.Second,
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	go func() {
		log.Printf("[aigate] Starting resilience gateway on %s", listenAddr)
		if err := server.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.Fatalf("[aigate] Server failed: %v", err)
		}
	}()

	<-ctx.Done()
	shutdownCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()

	if err := server.Shutdown(shutdownCtx); err != nil {
		log.Fatalf("[aigate] Server forced to shutdown: %v", err)
	}
	fmt.Println("Gateway stopped cleanly")
}

var _ = flag.String
```

### 3.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지 없이 Go 표준 `net/http`, `net/http/httptest`, `io.Pipe`, `encoding/json`만으로 무버퍼 SSE 프록시와 분할 라인 JSON 토큰 집계를 구현합니다. `httptest.NewRequest`와 `httptest.NewRecorder` 기반 스트리밍 핸들러 파이프라인을 통해 다음 두 가지를 증명합니다.

1. **버퍼 지연 없는 청크 즉시 전달:** 업스트림 핸들러가 첫 번째 SSE 청크를 보낸 뒤 배리어 채널(`releaseChunk2`)에서 멈춰 있는 상태에서, 다운스트림 `httptest.ResponseRecorder` 래퍼가 스트림 종료 전에 첫 번째 청크와 `Flush()` 호출을 즉시 수신함을 확인합니다.
2. **청크 경계에 걸쳐 분할된 JSON 라인 토큰 합산:** 업스트림이 `"usage":{"prompt_tokens":15,"completion_tokens":4}` JSON 문자열의 중간을 두 번의 `Write`로 쪼개 전송해도, 프록시 라인 누적기가 이를 재조립해 두 이벤트의 `prompt_tokens`와 `completion_tokens`를 합산(`15 + 0 = 15`, `4 + 6 = 10`)합니다.

```go
package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"time"
)

type UsageSummary struct {
	PromptTokens     int
	CompletionTokens int
	TotalTokens      int
}

type sseChunkUsage struct {
	Usage *struct {
		PromptTokens     int `json:"prompt_tokens"`
		CompletionTokens int `json:"completion_tokens"`
	} `json:"usage"`
}

// sseUsageAccumulator는 무버퍼 전달을 방해하지 않고 청크 조각에서 완전한 SSE data 라인만 추출해 토큰을 합산합니다.
type sseUsageAccumulator struct {
	pending []byte
	summary UsageSummary
}

func (a *sseUsageAccumulator) Feed(chunk []byte) {
	a.pending = append(a.pending, chunk...)
	for {
		idx := bytes.IndexByte(a.pending, '\n')
		if idx < 0 {
			break
		}
		line := strings.TrimRight(string(a.pending[:idx]), "\r")
		a.pending = a.pending[idx+1:]
		a.consumeLine(line)
	}
}

func (a *sseUsageAccumulator) FlushRemaining() {
	if len(a.pending) > 0 {
		line := strings.TrimRight(string(a.pending), "\r")
		a.pending = nil
		a.consumeLine(line)
	}
}

func (a *sseUsageAccumulator) consumeLine(line string) {
	if !strings.HasPrefix(line, "data:") {
		return
	}
	payload := strings.TrimSpace(strings.TrimPrefix(line, "data:"))
	if payload == "" || payload == "[DONE]" {
		return
	}
	var parsed sseChunkUsage
	if err := json.Unmarshal([]byte(payload), &parsed); err != nil || parsed.Usage == nil {
		return
	}
	a.summary.PromptTokens += parsed.Usage.PromptTokens
	a.summary.CompletionTokens += parsed.Usage.CompletionTokens
	a.summary.TotalTokens = a.summary.PromptTokens + a.summary.CompletionTokens
}

func ProxyStreamWithUsage(w http.ResponseWriter, resp *http.Response) (UsageSummary, error) {
	defer resp.Body.Close()

	for k, vv := range resp.Header {
		for _, v := range vv {
			w.Header().Add(k, v)
		}
	}
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("Connection", "keep-alive")
	w.Header().Set("X-Accel-Buffering", "no")
	w.WriteHeader(resp.StatusCode)

	flusher, hasFlusher := w.(http.Flusher)
	if hasFlusher {
		flusher.Flush()
	}

	var acc sseUsageAccumulator
	buf := make([]byte, 4096)
	for {
		n, err := resp.Body.Read(buf)
		if n > 0 {
			if _, writeErr := w.Write(buf[:n]); writeErr != nil {
				return acc.summary, writeErr
			}
			if hasFlusher {
				flusher.Flush()
			}
			acc.Feed(buf[:n])
		}
		if err != nil {
			if errors.Is(err, io.EOF) {
				acc.FlushRemaining()
				return acc.summary, nil
			}
			return acc.summary, err
		}
	}
}

// streamRecorder는 httptest.ResponseRecorder를 감싸 동시 안전 읽기 및 Flush 횟수 검증을 제공합니다.
type streamRecorder struct {
	mu      sync.Mutex
	rec     *httptest.ResponseRecorder
	flushes int
}

func newStreamRecorder() *streamRecorder {
	return &streamRecorder{rec: httptest.NewRecorder()}
}

func (s *streamRecorder) Header() http.Header         { return s.rec.Header() }
func (s *streamRecorder) WriteHeader(statusCode int)  { s.rec.WriteHeader(statusCode) }
func (s *streamRecorder) Write(p []byte) (int, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.rec.Write(p)
}
func (s *streamRecorder) Flush() {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.rec.Flush()
	s.flushes++
}
func (s *streamRecorder) BodyString() string {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.rec.Body.String()
}
func (s *streamRecorder) FlushCount() int {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.flushes
}

// pipeUpstreamWriter는 http.Handler 스트림을 io.Pipe로 연결해 소켓 없이 스트리밍 RoundTrip을 재현합니다.
type pipeUpstreamWriter struct {
	header      http.Header
	pw          *io.PipeWriter
	wroteHeader bool
	ready       chan struct{}
	status      int
}

func (p *pipeUpstreamWriter) Header() http.Header { return p.header }
func (p *pipeUpstreamWriter) WriteHeader(code int) {
	if p.wroteHeader {
		return
	}
	p.wroteHeader = true
	p.status = code
	close(p.ready)
}
func (p *pipeUpstreamWriter) Write(b []byte) (int, error) {
	if !p.wroteHeader {
		p.WriteHeader(http.StatusOK)
	}
	return p.pw.Write(b)
}
func (p *pipeUpstreamWriter) Flush() {
	if !p.wroteHeader {
		p.WriteHeader(http.StatusOK)
	}
}

func invokeStreamHandler(h http.Handler, req *http.Request) *http.Response {
	pr, pw := io.Pipe()
	uw := &pipeUpstreamWriter{
		header: make(http.Header),
		pw:     pw,
		ready:  make(chan struct{}),
		status: http.StatusOK,
	}
	go func() {
		defer pw.Close()
		h.ServeHTTP(uw, req)
		uw.WriteHeader(http.StatusOK)
	}()
	<-uw.ready
	return &http.Response{
		StatusCode: uw.status,
		Header:     uw.header.Clone(),
		Body:       pr,
		Request:    req,
	}
}

func must(cond bool, msg string) {
	if !cond {
		panic(msg)
	}
}

func main() {
	releaseChunk2 := make(chan struct{})

	// 1. 업스트림 SSE 핸들러: 청크 1 전송 후 대기 -> 분할 라인 JSON 청크 2·3 순차 전송
	upstreamHandler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/event-stream")
		w.Header().Set("Cache-Control", "no-cache")
		flusher := w.(http.Flusher)

		_, _ = io.WriteString(w, "data: {\"id\":\"1\",\"delta\":\"Hel\"}\n\n")
		flusher.Flush()

		// 다운스트림이 청크 1을 즉시 수신할 때까지 후속 청크 보류
		<-releaseChunk2

		// 의도적으로 JSON 라인 중간("usa" / "ge":...)에서 청크 분할
		_, _ = io.WriteString(w, "data: {\"id\":\"2\",\"delta\":\"lo\",\"usa")
		flusher.Flush()

		_, _ = io.WriteString(w, "ge\":{\"prompt_tokens\":15,\"completion_tokens\":4}}\n\ndata: {\"id\":\"3\",\"usage\":{\"prompt_tokens\":0,\"completion_tokens\":6}}\n\ndata: [DONE]\n\n")
		flusher.Flush()
	})

	// 2. 무버퍼 SSE 프록시 핸들러
	var mu sync.Mutex
	var gotUsage UsageSummary

	proxyHandler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		upResp := invokeStreamHandler(upstreamHandler, r)
		summary, streamErr := ProxyStreamWithUsage(w, upResp)
		must(streamErr == nil, fmt.Sprintf("proxy stream error: %v", streamErr))

		mu.Lock()
		gotUsage = summary
		mu.Unlock()
	})

	// 3. httptest.NewRequest + streamRecorder로 스트림 종료 전 청크 1 도착 및 분할 JSON 토큰 합산 검증
	req := httptest.NewRequest(http.MethodPost, "http://aigate.local/v1/chat/completions", strings.NewReader(`{"stream":true}`))
	req.Header.Set("Accept", "text/event-stream")
	rec := newStreamRecorder()

	proxyDone := make(chan struct{})
	go func() {
		defer close(proxyDone)
		proxyHandler.ServeHTTP(rec, req)
	}()

	chunk1Arrived := false
	deadline := time.Now().Add(500 * time.Millisecond)
	for time.Now().Before(deadline) {
		if strings.Contains(rec.BodyString(), `"delta":"Hel"`) && rec.FlushCount() > 0 {
			chunk1Arrived = true
			break
		}
		time.Sleep(5 * time.Millisecond)
	}
	must(chunk1Arrived, "chunk 1 was buffered instead of flushed immediately")

	// 청크 1이 스트림 종료 전에 도착했음을 확인한 뒤에만 청크 2·3 방출
	close(releaseChunk2)
	<-proxyDone

	must(strings.Contains(rec.Header().Get("Content-Type"), "text/event-stream"), "expected text/event-stream header")
	must(rec.Header().Get("X-Accel-Buffering") == "no", "expected X-Accel-Buffering: no")
	must(strings.Contains(rec.BodyString(), "data: [DONE]"), "expected [DONE] sentinel")

	mu.Lock()
	summary := gotUsage
	mu.Unlock()

	must(summary.PromptTokens == 15, fmt.Sprintf("expected PromptTokens=15, got %d", summary.PromptTokens))
	must(summary.CompletionTokens == 10, fmt.Sprintf("expected CompletionTokens=10, got %d", summary.CompletionTokens))
	must(summary.TotalTokens == 25, fmt.Sprintf("expected TotalTokens=25, got %d", summary.TotalTokens))

	fmt.Printf("Chapter 3 Unbuffered SSE & Split-Line Token Aggregation verified: %+v\n", summary)
}
```

### 3.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `cmd/aigate/main.go`의 `http.Server`에는 `WriteTimeout: 120 * time.Second`가 설정되어 있습니다. LLM SSE 응답이 120초를 초과하는 장문 생성이면 어떤 일이 발생합니까?**
>   **A.** Go 표준 `net/http.Server`의 `WriteTimeout`은 요청 헤더 읽기 완료 시점부터 응답 쓰기가 끝날 때까지의 절대 데드라인이므로, 스트림이 120초를 넘기면 커널 소켓 쓰기 타임아웃으로 SSE 연결이 강제 절단됩니다. 120초를 넘는 장시간 스트리밍을 서비스해야 한다면 서버 전역 `WriteTimeout`을 끄고(`0`), 대신 `http.ResponseController.SetWriteDeadline`을 청크 전송마다 갱신하거나 업스트림 `http.Client.Timeout` 대신 응답 헤더 타임아웃(`Transport.ResponseHeaderTimeout`)과 유휴 청크 타임아웃으로 제어해야 합니다([http.Client Transport 세분화 타임아웃](../languages/go.md#http-client-transport-timeouts-and-drain)).
> - **Q. `ProxyStream`이 업스트림 오류 없이 도중에 클라이언트가 연결을 끊으면 `resp.Body.Close()`와 서킷 브레이커는 어떻게 반응합니까?**
>   **A.** `FailoverRouter.RoundTrip`은 SSE 응답 헤더(`200 OK`)를 받은 시점에 이미 `done(true)`를 서킷 브레이커에 보고해 버리고 스트림 본문 `resp.Body`를 `ServeHTTP`로 넘깁니다. 이후 클라이언트가 연결을 끊으면 `w.Write(buf[:n])`가 에러를 반환하며 `ProxyStream`의 `defer resp.Body.Close()`가 업스트림 커넥션을 닫고 종료합니다. 이 구조 덕분에 클라이언트 측 조기 이탈이 업스트림 서버 장애로 오인되어 서킷 브레이커를 Open으로 떨어뜨리지 않습니다.

---

<a id="appendix-subsystem-cheatsheet"></a>
## 부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표

| 서브시스템 | 핵심 불변식 | 대표 장애 조건 및 방어 | 채택 설계 · 기각 대안 |
| :--- | :--- | :--- | :--- |
| **컨텍스트 격리 Single-Flight (`1장`)** | `st.subs > 0`인 동안 `execCtx` 유지, `st.subs <= 0`일 때만 `st.cancel()` 및 `sfg.Forget(key)`, `wait`에서 `st.mu` 해제 후 `g.mu` 획득, `close(st.done)` Happens-Before 배리어 | 리더 취소로 팔로워 동반 실패 또는 전원 취소 후 고아 업스트림 잔류, 락 순서 역전 데드락, `resp.Body` 공유 소비 경합 → `WithoutCancel` + `subs` 카운팅 + `bufferedResponse`/`cloneResponse` | `singleflight.DoChan` + `callState` 참조 카운팅 채택 (단순 리더 `ctx` 전달 및 무제한 `WithoutCancel` 기각) |
| **테넌트 레이트 리미터 (`2장`)** | `X-Tenant-ID` → `Bearer` → `"default"` 키 격리, `ReserveN` 거부 시 `CancelAt(now)`로 예약 토큰 반환, `Retry-After` 최소 `1`초 올림 | 한 테넌트 폭주로 공용 키 소진(`429`), 거절 요청의 미래 토큰 잠식, 장기 유휴 버킷 메모리 누적 → `ReserveN` + `CancelAt` + `SweepIdle(IdleTTL)` | 인메모리 `x/time/rate` + `sync.Mutex` 채택 (요청당 외부 Redis RTT 호프 기각) |
| **서킷 브레이커 · Failover (`2장`)** | `Priority` 오름차순 정렬, `Open` 쿨다운 내 즉시 차단, `HalfOpen` 동시 프로브 `MaxHalfOpenProbes=1` 제한, `MaxBodyBytes`(`10MB`) 내 `GetBody` 재생성 | 쿨다운 직후 동시 프로브 쇄도, 재시도 시 `req.Body` 소진으로 빈 본문 전송, `400` 클라이언트 오류의 불필요한 우회, 호출자 취소 중 재시도 → `TwoStepCircuitBreaker`, `GetBody`, `5xx`/`429` 한정 우회, `req.Context().Err()` 즉시 중단 | `gobreaker/v2` TwoStep + `slices.SortFunc` 우선순위 라우터 채택 (동기 `Execute` 래퍼 및 `4xx` 일괄 우회 기각) |
| **무버퍼 SSE · 데몬 런타임 (`3장`)** | `IsSSERequest`의 `singleflight` 우회, `4096B` `Read` 단위 `w.Write` 직후 `http.Flusher.Flush()`, `X-Accel-Buffering: no`, 독립 Prometheus 레지스트리, `signal.NotifyContext` 10초 드레이닝 | `singleflight` 버퍼링에 따른 TTFT 파괴, 청크 분할 JSON(`Split-Chunk`) 파싱 실패 또는 개행 대기 버퍼링 지연, 다중 인스턴스 메트릭 중복 등록 패닉 → `gjson` 즉시 분기, 비차단 라인 누적기 분리, `prometheus.NewRegistry()` | `ProxyStream` 직접 `Read`/`Flush` 루프 + `gjson` 스캔 채택 (`io.Copy` 및 전체 JSON `Unmarshal` 기각) |
