# notes

언어·CS·시스템·웹 스택의 동작 원리를 **0 → 10 선형 흐름**으로 정리한 단권 노트와, 이를 빈 에디터에서 직접 구현하며 체화하기 위한 **핵심 실습 가이드**를 보관하는 저장소입니다.

모든 문서(`*.md`)는 `git commit --amend`로 하나의 커밋으로 관리하며, 저장소 전 권역의 모든 절과 실습 장은 [`INDEX.md`](INDEX.md)의 영구 불변 앵커(`<a id="...">`)로 직접 연결됩니다. 외부 작업자나 에이전트가 노트를 추가·수정할 때는 [`CONTRIBUTING.md`](CONTRIBUTING.md) 규약을 준수하고 `scripts/` 검증 게이트를 통과해야 합니다.

## Structure

```text
notes/
├── README.md
├── INDEX.md          # 전 문서 최하단 절·불변 앵커·키워드 마스터 색인 (자동 생성)
├── CONTRIBUTING.md   # 단권 STYLE_SPEC · 불변 앵커 계약 · 검증 규약
├── scripts/          # 목차/색인 동기화, 7종 언어 컴파일 및 규약 검증 도구
├── cs/               # 언어 독립 CS·수리통계·시스템 아키텍처 단권 (01~06 분권)
│   └── systems/      # 하드웨어/커널(01) · 스토리지(02) · 네트워크/캐시(03) · 분산/검증(04) · 보안(05) · AI(06)
├── languages/        # 언어별 실행 모델·메모리·타입 시스템 (단권)
├── web/              # 웹 런타임 및 프레임워크 프로덕션 아키텍처 (단권)
├── practice/         # 언어 생태계별 직접 재구현 트랙
└── projects/         # 프로젝트 전 기능 아키텍처·코어 메커니즘·표준 API 재구현 단권
```

## Notes

핵심 개념들을 역방향 학습 의존성으로 연결해 `0`에서 `10`까지 순차적으로 읽히도록 재조립한 단권 가이드북 겸 치트시트입니다. 빠른 절 단위 탐색은 **[마스터 색인 (`INDEX.md`)](INDEX.md)**을 참조하십시오.

| 분류 | 문서 | 적용 언어 | 다루는 범위 |
| :--- | :--- | :--- | :--- |
| CS · Algorithms | [`cs/algorithms.md`](cs/algorithms.md) | `Python 3.12 · TS` | 점근·상각 분석·캐시 지역성·해시·이분 탐색·힙/정렬부터 균형 트리·그래프·DP·LP 쌍대성까지 |
| CS · Statistics | [`cs/statistics.md`](cs/statistics.md) | `R 4.6 · Python 3.12` | R 벡터·설계행렬 기저부터 MLE/MAP·OLS/GLM 잔차 진단·A/B 순차검정/FDR·QR/SVD/PCA·볼록최적화·강건 드리프트까지 |
| CS · Systems 01 | [`cs/systems/01-hardware-and-kernel.md`](cs/systems/01-hardware-and-kernel.md) | `C++20 · C17` | ILP·Branchless·SIMD `AoS→SoA`·MESI·Arena·TLB·`mmap`/`fsync`·`CAS`/ABA·Futex·IPC·`io_uring`·Zero-Copy·`eBPF`/`XDP`까지 |
| CS · Systems 02 | [`cs/systems/02-storage-and-data-pipelines.md`](cs/systems/02-storage-and-data-pipelines.md) | `C++20 · SQL · Rust · Go` | WAL·Buffer Pool·Slotted Page·B+Tree/LSM·MVCC/CBO부터 Parquet/RLE·벡터화 배치 실행·분산 Append-Only 로그·배압까지 |
| CS · Systems 03 | [`cs/systems/03-network-and-caching.md`](cs/systems/03-network-and-caching.md) | `Rust · Go` | TCP(`RWND`/`CWND`/BBR)·HTTP/2·3(QUIC)·L4/L7·`&[u8]` HTTP/1.1 파서·RPC/FFI 절단선·커넥션 풀·Hedging·HTTP/CDN·`singleflight` 캐시까지 |
| CS · Systems 04 | [`cs/systems/04-distributed-and-verification.md`](cs/systems/04-distributed-and-verification.md) | `Go · Rust` | 복제 지연·일관성 해싱·`HLC`·CAP/PACELC·`Raft`·Fencing/`Saga`·`CircuitBreaker`부터 정형 불변식·PBT/Shrinking·변이 테스트·DST·Shadow 대사까지 |
| CS · Systems 05 | [`cs/systems/05-security-and-sandboxing.md`](cs/systems/05-security-and-sandboxing.md) | `C17 · Rust · Go` | Canary/NX/ASLR·`Capabilities`/UserNS/`pivot_root`·`seccomp-bpf`/Landlock·MicroVM부터 `AES-256-GCM`/`Zeroize`·TLS 1.3/`mTLS`·`OAuth 2.1`/Zanzibar `ReBAC`까지 |
| CS · Systems 06 | [`cs/systems/06-ai-systems.md`](cs/systems/06-ai-systems.md) | `Python 3.12 · C++20` | 시점 누수·PR-AUC·드리프트·혼합 정밀도/`ZeRO`·BPE/RoPE/GQA/LoRA부터 Online Softmax·`PagedAttention`·Continuous Batching·RAG 권한 격리·RL Reward Hacking·결정론적 Eval까지 |
| Language | [`languages/js-ts.md`](languages/js-ts.md) | `JS · TS` | 실행 컨텍스트·클로저·프로토타입·이벤트 루프부터 집합론 기반 타입 시스템·변성·타입 레벨 프로그래밍까지 |
| Language | [`languages/go.md`](languages/go.md) | `Go 1.24~1.26` | 값 레이아웃·탈출 분석·GMP 스케줄러·3색 병행 GC부터 채널(`hchan`)·`context`·구조적 동시성·`net/http`·`database/sql`·`pprof`까지 |
| Language | [`languages/c.md`](languages/c.md) | `C17 · POSIX` | C17 추상 기계·정수 승격/오버플로·포인터/정렬·Strict Aliasing/UB·할당자(Arena)·링킹/ABI·POSIX FD/프로토콜 파싱까지 |
| Language | [`languages/cpp.md`](languages/cpp.md) | `C++17 · C++20` | Value Category·RAII/Rule of 0·5·스마트 포인터 제어 블록·`vtable`·완벽 전달/`Concepts`·STL 무효화/`span`·C++20 `jthread` 동시성까지 |
| Language | [`languages/rust.md`](languages/rust.md) | `Rust 2021` | 소유권·NLL·내부 가변성·`Send`/`Sync`·`dyn Trait`·에러/변환 안전성부터 `Pin`/`Future` 상태 머신·Tokio 취소 안전성·`Zeroize`/`subtle`/Miri/FFI까지 |
| Web · Backend | [`web/nodejs-nestjs.md`](web/nodejs-nestjs.md) | `TypeScript · Node.js` | libuv·스트림·V8 GC·cgroup 메모리부터 DI/ALS·트랜잭션·멱등성·Outbox·Graceful Shutdown까지 |
| Web · Backend | [`web/python-fastapi.md`](web/python-fastapi.md) | `Python 3.11+` | CPython 객체 모델·GIL/`asyncio`·Pydantic v2부터 SQLAlchemy 2.0·Alembic·FastAPI/ASGI·`pytest-asyncio`까지 |
| Web · Frontend | [`web/react-nextjs.md`](web/react-nextjs.md) | `TypeScript · TSX` | 브라우저 렌더링·Fiber·Lane·Hooks·Bailout부터 Suspense·Streaming SSR·RSC 아키텍처·시스템 설계까지 |

## Practice

노트의 원리를 빈 에디터에서 직접 재구현하며 라이브 코딩과 실무 설계 감각을 익히기 위한 핵심 실습 트랙입니다. 순수 언어 기저(`00`)부터 백엔드·프론트엔드·통합 보안 순으로 이어집니다.

### TypeScript (`practice/ts`)

| 순서 | 범위 | 문서 | 핵심 구현 주제 | 선행 노트 |
| :---: | :--- | :--- | :--- | :--- |
| 00 | Core | [`00-core-data-structures.md`](practice/ts/00-core-data-structures.md) | `O(1)` LRU/TTL 캐시, debounce/throttle, promisePool, retry, 구간·트리 | [`js-ts.md`](languages/js-ts.md#value-vs-reference-memory-boundary) · [`algorithms.md`](cs/algorithms.md#cost-model-cache-locality-and-invariants) |
| 01 | NestJS | [`01-rest-api-and-validation.md`](practice/ts/01-rest-api-and-validation.md) | 계층형 REST API, 런타임 DTO 검증 파이프라인, RFC 9457 표준 에러 계약 | [`nodejs-nestjs.md`](web/nodejs-nestjs.md#nestjs-ioc-di-architecture) (구획 5–6) |
| 02 | NestJS · SQL | [`02-rdbms-query-and-pagination.md`](practice/ts/02-rdbms-query-and-pagination.md) | `EXPLAIN` 기반 쿼리 설계, N+1 배치 로딩, 복합 Keyset 페이지네이션 | [`nodejs-nestjs.md`](web/nodejs-nestjs.md#layered-di-active-record-vs-data-mapper) (구획 7) · [`02-storage-and-data-pipelines.md`](cs/systems/02-storage-and-data-pipelines.md#cbo-statistics-and-explain-analyze) |
| 03 | NestJS · SQL | [`03-concurrency-and-idempotency.md`](practice/ts/03-concurrency-and-idempotency.md) | 조건부 `UPDATE`, 오름차순 `FOR UPDATE`, 멱등키 선점, 장애 격리 | [`nodejs-nestjs.md`](web/nodejs-nestjs.md#acid-transactions-and-cls-propagation) (구획 8) · [`02-storage`](cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies) · [`04-distributed`](cs/systems/04-distributed-and-verification.md#circuit-breaker-and-bulkhead-isolation) |
| 04 | NestJS | [`04-async-outbox-cache-and-realtime.md`](practice/ts/04-async-outbox-cache-and-realtime.md) | Transactional Outbox 릴레이, Single-Flight 캐시, SSE 리플레이, 레이트 리미터 | [`nodejs-nestjs.md`](web/nodejs-nestjs.md#dual-write-and-transactional-outbox) (구획 8, 11) · [`03-network-and-caching.md`](cs/systems/03-network-and-caching.md#multicore-singleflight-cache-coordinator) |
| 05 | React | [`05-async-fetching-swr-and-race.md`](practice/ts/05-async-fetching-swr-and-race.md) | `AbortController` 경합 제어, 동시 `401` 토큰 갱신, SWR 캐시·낙관적 UI | [`js-ts.md`](languages/js-ts.md#abort-controller-and-dom-delegation) · [`react-nextjs.md`](web/react-nextjs.md#swr-mutate-and-deduping-interval-seq) (구획 6, 10) |
| 06 | Next.js | [`06-ssr-cache-and-seo.md`](practice/ts/06-ssr-cache-and-seo.md) | Streaming SSR, 직렬화·하이드레이션 경계, 서버 캐시 무효화, 테크니컬 SEO | [`react-nextjs.md`](web/react-nextjs.md#ssr-vs-rsc-flight-serialization-boundary) (구획 6–8) |
| 07 | Full-stack | [`07-security-owasp-and-web-defense.md`](practice/ts/07-security-owasp-and-web-defense.md) | SSRF·Path Traversal·CSRF·CSP·상수 시간 웹훅 서명 검증 | [`nodejs-nestjs.md`](web/nodejs-nestjs.md#validation-pipe-prototype-pollution-ssrf) · [`react-nextjs.md`](web/react-nextjs.md#server-actions-security-and-303-redirect) · [`05-security-and-sandboxing.md`](cs/systems/05-security-and-sandboxing.md#oauth21-pkce-oidc-and-passkey) |

## Projects

실제 서비스와 코어 엔진 11종의 전 기능을 `0장` 모듈 매핑표부터 무의존성 표준 API 실행 검증(`node:assert/strict`, `go run`, `python3`)까지 자급자족 단권으로 정리한 프로젝트 아키텍처 트랙입니다.

| 분류 | 문서 | 적용 언어 | 핵심 아키텍처 범위 | 연관 원리 노트 |
| :--- | :--- | :--- | :--- | :--- |
| Web · Full-stack | [`projects/node-order.md`](projects/node-order.md) | `TS · NestJS · Next.js · PG · Redis` | ID 정렬 `FOR UPDATE` · PG 사가 보상 · `SKIP LOCKED` Outbox · RTR · RLS · 3종 테마 · AES-256-GCM 금고 · MCP · Blue/Green | [`nodejs-nestjs.md`](web/nodejs-nestjs.md#acid-transactions-and-cls-propagation) · [`02-storage`](cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies) |
| Frontend · PWA | [`projects/horang.md`](projects/horang.md) | `TS · Next.js · SW · Workers` | 정적 Export 오프라인 SW · SHA-256 CSP · `claims` 수치 경계 Zod · TS AST 번역 가드 · 거점역 그래프 · KST · 오프라인 E2E | [`react-nextjs.md`](web/react-nextjs.md#ssr-vs-rsc-flight-serialization-boundary) · [`03-network`](cs/systems/03-network-and-caching.md#http-cache-control-and-revalidation) |
| Browser · MV3 | [`projects/medi-bridge.md`](projects/medi-bridge.md) | `TS · MV3 · React · Shadow DOM` | 목록 0-네트워크 · 4-플랫폼 병렬 파서 · 지역 교차 검증 · VAT 환산 · `enqueueWrite` 큐 · Shadow DOM · Workers `RSC: 1` 가드 | [`js-ts.md`](languages/js-ts.md#per-key-promise-serialization-mutex) · [`react-nextjs.md`](web/react-nextjs.md#dom-rendering-pipeline-cls-inp) |
| Cross-Platform | [`projects/hamkke.md`](projects/hamkke.md) | `TS · Next.js · tRPC · PG · Kotlin` | 2인 공간 RLS · ES256 Realtime · BCBP 파서 · Slerp 비행 경로 · `tzOffset` 하이드레이션 · LBS · `pg_advisory_xact_lock` · R2 | [`05-security`](cs/systems/05-security-and-sandboxing.md#oauth21-pkce-oidc-and-passkey) · [`react-nextjs.md`](web/react-nextjs.md#streaming-ssr-selective-hydration-mismatch) |
| Realtime · Server | [`projects/pong-pong.md`](projects/pong-pong.md) | `TS · Fastify · WS · Next.js · PG` | 서버 권위 20Hz 물리 · Spiral of Death 방어 · 1회용 WS 티켓 · 60fps 선형 보간 · `SIGTERM` 드레이닝 | [`nodejs-nestjs.md`](web/nodejs-nestjs.md#liveness-readiness-and-graceful-shutdown) · [`js-ts.md`](languages/js-ts.md#event-loop-callstack-microtask-macrotask) |
| Backend · Go | [`projects/idemguard.md`](projects/idemguard.md) | `Go · PostgreSQL · JCS` | `INSERT ON CONFLICT` 원자 선점 · RFC 8785 JCS 해시(`422`) · `close(done)` 응답 공유 · `5xx`/패닉 `defer` 회수 | [`go.md`](languages/go.md#go-memory-model-and-race-detector) · [`04-distributed`](cs/systems/04-distributed-and-verification.md#circuit-breaker-and-bulkhead-isolation) |
| Backend · Go | [`projects/pgrelay.md`](projects/pgrelay.md) | `Go · PostgreSQL` | `EnqueueTx` · `SKIP LOCKED` 선점 · Stale Reaper · `LISTEN/NOTIFY` 하이브리드 · Full Jitter · DLQ · HMAC 상수 시간 검증 | [`go.md`](languages/go.md#hchan-ring-buffer-sudog-and-close) · [`02-storage`](cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies) |
| Backend · Go | [`projects/aigate.md`](projects/aigate.md) | `Go · HTTP Proxy · SSE` | `WithoutCancel` 참조 카운팅 Single-Flight · 토큰 버킷 · 2단계 서킷 브레이커 · Failover · 무버퍼 SSE 패스스루 | [`go.md`](languages/go.md#singleflight-dochan-and-forget) · [`04-distributed`](cs/systems/04-distributed-and-verification.md#circuit-breaker-and-bulkhead-isolation) |
| Applied AI · RAG | [`projects/citeguard.md`](projects/citeguard.md) | `Python · FastAPI · Qdrant` | 표 보존 마크다운 · `chunk_hash` 증분 동기화 · Kiwi BM25+Dense RRF(`k=60`) · 3중 `GroundingVerifier` · RAG Eval | [`06-ai-systems.md`](cs/systems/06-ai-systems.md#hybrid-rag-bm25-dense-rrf) · [`python-fastapi.md`](web/python-fastapi.md#structural-concurrency-taskgroup) |
| Graphics · Web | [`projects/typography-playground.md`](projects/typography-playground.md) | `TS · Next.js · WebGL2 · Worker` | 18종 유니코드 오프셋 · Single-Flight 로더 · 베지어/Shoelace/Earcut · `disposeGL()` · Web Worker `Transferable` 투명 GIF | [`react-nextjs.md`](web/react-nextjs.md#dom-rendering-pipeline-cls-inp) · [`js-ts.md`](languages/js-ts.md#promise-combinators-short-circuit) |
| Frontend · Engine | [`projects/portfolio-template.md`](projects/portfolio-template.md) | `TS · Next.js · Zod · Playwright` | 3단계 Zod · `ViewModel` 5종 렌더러 분리 · `?view=` SSR + `<details>` 경합 · `postcss` 복구 · 60장 비주얼 회귀 | [`js-ts.md`](languages/js-ts.md#annotation-vs-as-vs-satisfies) · [`react-nextjs.md`](web/react-nextjs.md#streaming-ssr-selective-hydration-mismatch) |

## Reading & Practice Order

이론 단권을 읽은 직후 대응하는 실습을 빈 에디터에서 구현하는 교차 진행을 권장합니다.

| 단계 | 읽을 노트 (Notes) | 바로 이어서 칠 실습 (Practice) | 학습 초점 |
| :---: | :--- | :--- | :--- |
| **Step 1** | [`languages/js-ts.md`](languages/js-ts.md) · [`cs/algorithms.md`](cs/algorithms.md) | [`practice/ts/00`](practice/ts/00-core-data-structures.md) | 프레임워크 없는 순수 런타임·타입·자료구조·라이브 코딩 기초 체력 |
| **Step 2** | [`web/nodejs-nestjs.md`](web/nodejs-nestjs.md) | [`practice/ts/01`](practice/ts/01-rest-api-and-validation.md) → [`04`](practice/ts/04-async-outbox-cache-and-realtime.md) | 이벤트 루프·스트림·V8 GC 기저 위에서 REST·RDBMS·동시성·Outbox 구현 |
| **Step 3** | [`web/react-nextjs.md`](web/react-nextjs.md) | [`practice/ts/05`](practice/ts/05-async-fetching-swr-and-race.md) → [`07`](practice/ts/07-security-owasp-and-web-defense.md) | Fiber·Hooks·RSC 아키텍처와 경합 제어·SSR 캐시·통합 웹 보안 완성 |
| **Step 4** | [`cs/systems/02`](cs/systems/02-storage-and-data-pipelines.md) · [`03`](cs/systems/03-network-and-caching.md) · [`04`](cs/systems/04-distributed-and-verification.md) · [`05`](cs/systems/05-security-and-sandboxing.md) | `02`~`04`, `07` 설계 트레이드오프 복기 | Step 2·3에서 블랙박스로 쓴 WAL/MVCC·HTTP/2·3/캐시·Raft/DST·AEAD/OIDC 하방 해명 |
| **Step 5** | [`web/python-fastapi.md`](web/python-fastapi.md) · [`languages/go.md`](languages/go.md) | — | Node.js/NestJS 기저와의 차이(GIL·`asyncio`·ASGI 및 GMP 스케줄러·병행 GC·채널/`context`) 중심 다중 백엔드 확장 |
| **Step 6** | [`cs/systems/01`](cs/systems/01-hardware-and-kernel.md) → [`languages/c.md`](languages/c.md) → [`languages/cpp.md`](languages/cpp.md) → [`languages/rust.md`](languages/rust.md) | [`cs/systems/05`](cs/systems/05-security-and-sandboxing.md) 샌드박싱·보안 교차 복기 | 하드웨어·커널/`io_uring`/`eBPF` 기저 위에서 UB·할당자·ABI(`C17`) → RAII·`vtable`·동시성(`C++20`) → 소유권·`Pin`/Tokio·`Zeroize`(`Rust`) 완주 |
| **Step 7** | [`cs/statistics.md`](cs/statistics.md) → [`cs/systems/06-ai-systems.md`](cs/systems/06-ai-systems.md) | — | R 기반 수리통계·회귀·실험설계/FDR 기저 위에서 데이터 누수·혼합 정밀도·FlashAttention/PagedAttention·에이전트/RL/Eval 시스템 완결 |

- **백엔드 면접 급행 경로:** `Step 1` → `Step 2` → `Step 4` → `Step 3` (Python/Go 스택 확장 시 `Step 5`)
- **프론트엔드 우선 경로:** [`js-ts.md`](languages/js-ts.md) + [`00`](practice/ts/00-core-data-structures.md) → [`react-nextjs.md`](web/react-nextjs.md) + [`05`](practice/ts/05-async-fetching-swr-and-race.md)·[`06`](practice/ts/06-ssr-cache-and-seo.md) → [`03-network-and-caching.md`](cs/systems/03-network-and-caching.md) · [`05-security-and-sandboxing.md`](cs/systems/05-security-and-sandboxing.md) 발췌 + [`07`](practice/ts/07-security-owasp-and-web-defense.md) → 백엔드·시스템 완주
- **시스템·네이티브 심화 경로:** [`01-hardware-and-kernel.md`](cs/systems/01-hardware-and-kernel.md) → [`c.md`](languages/c.md) → [`cpp.md`](languages/cpp.md) → [`rust.md`](languages/rust.md) → [`02`~`05`](cs/systems/02-storage-and-data-pipelines.md) → [`algorithms.md`](cs/algorithms.md)
- **데이터·ML·AI 시스템 심화 경로:** [`algorithms.md`](cs/algorithms.md) → [`statistics.md`](cs/statistics.md) → [`06-ai-systems.md`](cs/systems/06-ai-systems.md) → [`python-fastapi.md`](web/python-fastapi.md)

## TODO

- **Practice (`practice/`)**: `python/`, `go/`, `rust/`

---

*구직을 하고 있는, 혹은 무언가를 새롭게 배우고자 하는 사람들에게 많은 도움이 되길 바랍니다.*  
*CLAUDE / GEMINI 의 도움을 받아 작성하였습니다.*
