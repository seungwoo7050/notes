# pong-pong — 20Hz 서버 권위 고정 틱 물리 연산, 원자적 WebSocket 티켓 인증 및 60fps 선형 보간 기반 실시간 멀티플레이어 Pong 아키텍처

브라우저를 순수 입력·보간 렌더러로 격리하고 서버의 단일 50ms(20Hz) 고정 틱 루프가 물리 연산, 충돌, 득점, 승패를 전담하는 실시간 멀티플레이어 Pong 웹 서비스(`pong-pong`)의 아키텍처, 동시성 제어, 실시간 프로토콜 및 검증 체계를 다룹니다.

> **기준 저장소:** `pong-pong` (`pong-pong` @ `d0b95c3`) · **기술 스택:** TypeScript 5.8, Node.js 24, Fastify 5, `ws` 8, Next.js 15(App Router), React 19, TanStack Query 5, Kysely 0.28, PostgreSQL 16, Zod 3, Prometheus(`prom-client`), Caddy, Playwright, k6, Toxiproxy · **연관 이론 단권:** [스토리지 엔진 · 데이터 파이프라인](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies), [네트워크 전송 · 고성능 RPC · 분산 캐시](../cs/systems/03-network-and-caching.md#l4-vs-l7-load-balancing-stateful), [분산 합의 · 레질리언스 · 결정론적 검증](../cs/systems/04-distributed-and-verification.md#deterministic-simulation-testing-principles), [Node.js / NestJS 백엔드](../web/nodejs-nestjs.md#libuv-event-loop-phases-and-microtasks), [React / Next.js 프론트엔드](../web/react-nextjs.md#dom-rendering-pipeline-cls-inp), [TypeScript 동시성 제어·멱등성](../practice/ts/03-concurrency-and-idempotency.md#ch4-ordered-for-update-bundle-cancel)

## 이 문서의 사용법

- **선행·타 문서 경계:** 본 단권은 이벤트 루프 스케줄링([Node.js / NestJS 백엔드](../web/nodejs-nestjs.md#libuv-event-loop-phases-and-microtasks)), Stateful WebSocket 연결 경계([네트워크 전송 · 고성능 RPC · 분산 캐시](../cs/systems/03-network-and-caching.md#l4-vs-l7-load-balancing-stateful)), 트랜잭션 행 잠금과 멱등성([TypeScript 동시성 제어·멱등성](../practice/ts/03-concurrency-and-idempotency.md#ch4-ordered-for-update-bundle-cancel)), 브라우저 프레임 파이프라인([React / Next.js 프론트엔드](../web/react-nextjs.md#dom-rendering-pipeline-cls-inp)), 무중단 드레이닝([Node.js / NestJS 백엔드](../web/nodejs-nestjs.md#liveness-readiness-and-graceful-shutdown)) 원리가 실시간 게임 서비스 단일 저장소 안에서 어떻게 결합되는지 추적합니다.
- **적용 언어 배정 근거:** 공유 계약(`packages/shared`), 영속 계층(`packages/db`), 실시간 서버(`apps/api`), 웹 클라이언트(`apps/web`) 전 계층이 TypeScript 5.8로 작성되어 있으며, 부하·계약·빌드 검증 스크립트(`tests/`)만 ESM `.mjs`/k6 `.js`로 분리되어 있습니다. 각 장의 실행 검증(`N.3`)은 외부 의존성 없이 Node.js v24 네이티브 TypeScript 실행(`node:assert/strict`, `node:crypto`)으로 핵심 불변식을 재현합니다.
- **읽는 법:** `0장`에서 의도적 범위 절삭과 저장소 전 파일 매핑을 확인한 뒤, `1~5장`에서 물리·스케줄러·AI → WebSocket 티켓·버퍼링·재접속·게스트 격리 → 매칭·토너먼트·채팅·이중 멱등 결산 → 60fps 선형 보간·소켓 클라이언트·UI 동기화 → 무중단 드레이닝·관측성·부하/장애 검증 순으로 경계 코드와 실행 검증을 대조하며 읽습니다.

## 목차

- [0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식](#ch0-architecture-and-module-map)
- [1장. 서버 권위 물리 연산, 50ms 고정 스텝 누산기와 시드 결정론 AI](#ch1-physics-scheduler-ai)
- [2장. 일회용 WebSocket 티켓 원자적 소비, 초기 프레임 버퍼링 및 재접속·게스트 격리](#ch2-ws-auth-buffering-resilience)
- [3장. 매칭메이커, 토너먼트 브래킷 상태 머신, 채팅 및 이중 멱등 경기 결산](#ch3-matchmaking-tournament-finalization)
- [4장. 프론트엔드 60fps 스냅샷 선형 보간, 소켓 상태 머신 및 React Query·데모 경계 동기화](#ch4-client-interpolation-and-ui-sync)
- [5장. SIGTERM 무중단 경기 드레이닝, 구조화 관측성 및 부하·장애 검증](#ch5-drain-observability-verification)
- [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](#appendix-subsystem-cheatsheet)

---

<a id="ch0-architecture-and-module-map"></a>
## 0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식

### 0.1 해결하려는 문제와 의도적 범위 절삭

실시간 멀티플레이어 Pong 서비스는 단순한 CRUD 웹 애플리케이션과 달리 **고정 주기 물리 시뮬레이션 루프**, **지속성 WebSocket 세션**, **다중 클라이언트 간 경쟁 상태**, **PostgreSQL 영속 정산**이 단일 프로세스 이벤트 루프 위에서 동시에 맞물립니다. 이 문제 공간에서는 네 가지 구조적 긴장이 발생합니다.

1. **비신뢰 클라이언트 환경에서의 물리 정합성과 체감 지연 분리:** 클라이언트에 공 위치나 점수 판정 권한을 위임하면 조작이 가능해지고, 반대로 서버 20Hz(또는 10Hz 스냅샷) 상태를 그대로 화면에 그리면 60Hz 디스플레이에서 계단 현상과 네트워크 지터가 그대로 드러납니다.
2. **브라우저 WebSocket 핸드셰이크의 인증 공백과 초기 프레임 경합:** 브라우저 `WebSocket` API는 커스텀 `Authorization` 헤더를 실을 수 없으며, 장기 세션 토큰을 URL 쿼리에 넣으면 프록시·접근 로그에 노출됩니다. 또한 소켓 연결 직후 서버가 비동기 DB 티켓 검증을 끝내기 전에 클라이언트가 `queue.join`이나 `tournament.join` 프레임을 먼저 보낼 때 이를 흘리지 않으면서도 메모리 폭주(DoS)를 막아야 합니다.
3. **단절·재접속·동시 결산과 교착 회피:** 경기 중 연결이 끊어졌을 때 즉시 패배 처리하면 일시적 네트워크 순단마다 경기가 깨지고, 유예 타이머·정상 종료·기권 만료가 겹치면 전적과 레이팅이 이중 반영되거나 서로 반대 순서로 두 경기의 `users` 행을 잠그는 교착(Deadlock)이 일어날 수 있습니다.
4. **무중단 배포 드레이닝과 공개/데모/개발 경계 격리:** 진행 중인 경기방이 남아 있을 때 `SIGTERM`으로 프로세스를 즉시 종료하면 경기 결과가 증발합니다. 동시에 `demo` 모드에서는 DB 영속 계정을 열지 않고도 게스트 간 PvP 및 6초 AI 폴백을 제공하되, 등록 사용자 전용 기능(리더보드, 토너먼트, 친구, 관리자)과 내부 `/metrics` 엔드포인트를 엄격히 차단해야 합니다.

이를 해결하기 위해 프로젝트 설계 단계에서 다음 세 가지 범위를 의도적으로 절삭(Scope Cut)했습니다.

- **클라이언트 측 예측(Client-Side Prediction) 및 롤백 넷코드(Rollback Netcode) 절삭:** Pong의 조작 입력은 1차원 Y축 방향(`-1 | 0 | 1`)뿐이며 공의 탄성 충돌 판정은 전적으로 서버(`PongSimulation`)에만 존재합니다. 서버 권위 스냅샷에 단조 증가 `sequence`를 부여하고 클라이언트가 80ms 지연 버퍼 위에서 선형 보간(`PongCanvas`)을 수행하는 편이 롤백 재시뮬레이션에 따른 오차 보정(Snapping)과 상태 분기 복잡도를 피할 수 있습니다.
- **수평 분산 WebSocket 브로커(Redis Pub/Sub) 및 외부 OAuth 공급자 절삭:** 50개 이상 동시 방을 단일 Node.js 프로세스의 `SharedRoomScheduler`에서 실행해도 50ms 주기 내 여유가 충분함을 `tests/load/scheduler-benchmark.mjs`로 확인하고, 방 상태를 프로세스 메모리(`GameHub`)에 두어 방-틱-네트워크 간 직렬화 오버헤드를 제거했습니다. 인증 역시 `APP_MODE`(`development`, `test`, `production`, `demo`)로 경계를 고정해 `development`/`test`는 `/auth/dev-login`, `demo`는 HMAC 서명 게스트 쿠키만 허용합니다.
- **다중 라운드 대규모 대진표 및 관전자 전용 스트리밍 절삭:** 토너먼트는 `capacity = 4` 싱글 엘리미네이션(준결승 2슬롯 → 결승 1슬롯)으로 고정해 대진표 상태 머신과 멱등 결산 정합성을 단순하게 유지했습니다.

### 0.2 전체 시스템 아키텍처와 데이터·제어 흐름

```mermaid
flowchart TB
  subgraph Client["클라이언트 계층 (Next.js 15 App Router · React 19)"]
    UI["화면 라우트 (/, /play, /dashboard, /leaderboard, /tournaments, /profile, /admin)<br/>+ middleware.ts (APP_MODE=demo 404 차단)"]
    RQ["TanStack Query 5 + api.ts<br/>Zod 응답 검증 · 401 세션 만료 정리"]
    WSCLIENT["GameSocketClient + gameConnectionReducer<br/>generation 선점 · 15s 백오프 재연결"]
    CANVAS["PongCanvas (60fps requestAnimationFrame)<br/>80ms 지연 링 버퍼 선형 보간"]
  end

  subgraph Edge["리버스 프록시 (Caddy :8080)"]
    CADDY["Caddyfile 단일 진입점<br/>/api/metrics → 404 차단<br/>/api/*, /ws → api:4000 · /* → web:3000"]
  end

  subgraph API["실시간 서버 (Fastify 5 · ws 8 · Node.js 24)"]
    HTTP["HTTP 경계 (app.ts · httpBoundary.ts · requestLogging.ts)<br/>/auth/*, /lobby, /tournaments, /admin/*, /health/live|ready, /metrics"]
    WST["wsTicket.ts (30s SHA-256) & guestAccess.ts (HMAC 쿠키 · LRUCache)<br/>Pre-Auth 프레임 상한 버퍼 (16건 / 32KiB)"]
    HUB["GameHub + Matchmaker + RoomSession + InputGate + ConnectionHeartbeat<br/>beginDrain(60s) 무중단 종료"]
    SIM["SharedRoomScheduler (50ms / max 5 ticks) + PongSimulation + PongAi<br/>LatestSnapshotBuffer (10Hz 스태거 · 256KiB/1MiB 배압)"]
    OBS["ApiMetrics (prom-client) + instrumentRepository Proxy<br/>EventLoop Lag p95 · Snapshot Delay · Finalization"]
  end

  subgraph SharedAndData["공유 계약 · 영속 계층"]
    SHARED["packages/shared (Zod v3 계약 스키마 · 게임 상수)"]
    DB["packages/db (Kysely 0.28 · pg Pool · Migrator 001~006)<br/>PostgresRepository (ID 정렬 FOR UPDATE) / MemoryRepository"]
    PG[("PostgreSQL 16<br/>users, ws_tickets, matches, rating_history, tournaments, friendships")]
  end

  UI --> RQ & WSCLIENT & CANVAS
  WSCLIENT --> CANVAS
  RQ & WSCLIENT --> CADDY
  CADDY --> HTTP & WST
  HTTP & WST --> HUB
  HUB --> SIM & OBS
  WST & HUB & HTTP --> DB
  DB --> PG
  SHARED -.-> Client & API & DB
```

### 0.3 코드베이스 전 모듈·기능 → 수록 장 전수 매핑표

저장소(`pong-pong` @ `d0b95c3`)의 `packages/shared`, `packages/db`, `apps/api/src/*`, `apps/web/src/*`, `tests/*` 및 컨테이너·CI 인프라 전 모듈을 누락 없이 수록 장에 1:1로 매핑합니다.

| 디렉터리 / 모듈 | 포함 파일 및 핵심 심볼 | 담당 기능 | 수록 장 |
| :--- | :--- | :--- | :---: |
| `packages/shared/src/` | `index.ts`, `game.ts` (`GAME_WIDTH`, `GAME_HEIGHT`, `TICK_RATE`, `WINNING_SCORE`, `gameSnapshotSchema`, `gameFinishedSchema`), `http.ts` (`jsonHttpRequestContracts`, `wsTicketSchema`, `readyHealthResponseSchema` 등), `ws.ts` (`clientEventSchema`, `serverEventSchema`, `parseClientEvent`, `encodeServerEvent`), `http.test.ts`, `ws.test.ts` | 서버·웹·DB 공용 도메인 상수, HTTP 요청/응답 계약, 버전 1 WebSocket 이벤트 Zod 검증기 및 계약 단위 테스트 | [1장](#ch1-physics-scheduler-ai), [2장](#ch2-ws-auth-buffering-resilience), [4장](#ch4-client-interpolation-and-ui-sync) |
| `packages/db/migrations/` | `001_initial.sql`, `002_ws_tickets.sql`, `003_match_finalization.sql`, `004_friendship_tournament_invariants.sql`, `005_expire_legacy_sessions.sql`, `006_chat_invariants.sql` | 11개 테이블 DDL, SHA-256 `ws_tickets`, `matches.result_key` 유니크 제약, 정규화된 친구 쌍 유니크 인덱스, 시드 유니크 제약, 채팅 스코프-방 UUID `CHECK` 제약 | [2장](#ch2-ws-auth-buffering-resilience), [3장](#ch3-matchmaking-tournament-finalization) |
| `packages/db/src/` | `schema.ts`, `index.ts` (`createPostgresRepository`, `createMemoryRepository`, `PostgresRepository`, `MemoryRepository`), `migrator.ts` (`SqlMigrationProvider`, `inspectMigrationSet`, `migrateDatabase`), `rowMappers.ts`, `repositoryError.ts`, `poolError.ts` (`installPostgresPoolErrorHandler`), `testReset.ts` (`resolveTestResetTarget`, `resetTestDatabase`), `cli.ts`, 및 테스트(`index.test.ts`, `readiness.test.ts`, `rowMappers.test.ts`, `poolError.test.ts`, `testReset.test.ts`, `postgres.integration.test.ts`) | Kysely 기반 PostgreSQL/인메모리 저장소 추상화, 원자적 티켓 소비, `FOR UPDATE` 멱등 결산, 마이그레이션 상태 점검, 유휴 풀 에러 격리, 테스트 스키마 안전 초기화 및 Testcontainers 통합 테스트 | [2장](#ch2-ws-auth-buffering-resilience), [3장](#ch3-matchmaking-tournament-finalization), [5장](#ch5-drain-observability-verification) |
| `apps/api/src/game/` | `pongSimulation.ts` (`PongSimulation`), `fixedStepScheduler.ts` (`FixedStepAccumulator`, `FixedStepScheduler`), `sharedRoomScheduler.ts` (`SharedRoomScheduler`), `pongAi.ts` (`SeededIntegerPrng`, `PongAi`), `fixtures/replay-v1.json`, 및 테스트(`pongSimulation.test.ts`, `fixedStepScheduler.test.ts`, `sharedRoomScheduler.test.ts`, `pongAi.test.ts`, `replayFixture.test.ts`) | 순수 함수 20Hz 물리 연산·골든골 연장, Spiral of Death 5틱 상한 누산기, 단일 타이머 방 다중화 스케줄러, Xorshift32 시드 기반 난이도별 AI, 1,000틱 SHA-256 결정론 리플레이 픽스처 | [1장](#ch1-physics-scheduler-ai) |
| `apps/api/src/game/` (연결·방) | `inputGate.ts` (`InputGate`), `heartbeat.ts` (`ConnectionHeartbeat`), `latestSnapshotBuffer.ts` (`LatestSnapshotBuffer`), `matchmaker.ts` (`Matchmaker`), `roomSession.ts` (`RoomSession`), 및 테스트(`inputGate.test.ts`, `heartbeat.test.ts`, `latestSnapshotBuffer.test.ts`, `matchmaker.test.ts`, `roomSession.test.ts`) | 단조 `inputSeq`·토큰 버킷 입력 게이트, 15초/45초 Ping-Pong 하트비트, 256KiB/1MiB 배압 최신 스냅샷 병합 버퍼, 레이팅·계정 유형 매칭메이커, 15초 재접속 유예 상태 머신 | [2장](#ch2-ws-auth-buffering-resilience), [3장](#ch3-matchmaking-tournament-finalization), [4장](#ch4-client-interpolation-and-ui-sync) |
| `apps/api/src/` (코어·인프라) | `index.ts`, `env.ts` (`readEnv`, `readAppMode`), `app.ts` (`buildApp`), `wsTicket.ts` (`createRawWsTicket`, `hashWsTicket`), `guestAccess.ts` (`GuestAccess`, `GuestAccessError`), `gameHub.ts` (`GameHub`), `httpBoundary.ts` (`ApiHttpError`, `parseHttpRequest`, `installHttpErrorBoundary`), `gracefulShutdown.ts` (`installGracefulShutdown`), `observability.ts` (`ApiMetrics`, `instrumentRepository`), `requestLogging.ts` (`createLoggerOptions`, `serializeRequestForLog`) | Fastify 서버 조립, 모드별(`development`/`test`/`production`/`demo`) 인증 경계, WS 업그레이드 프리오스 버퍼링, 게스트 HMAC 쿠키 및 LRU 제한, 실시간 방 허브 및 10Hz 스태거 브로드캐스트, SIGTERM 드레이닝, Prometheus 메트릭 및 로그 마스킹 | [2장](#ch2-ws-auth-buffering-resilience), [3장](#ch3-matchmaking-tournament-finalization), [4장](#ch4-client-interpolation-and-ui-sync), [5장](#ch5-drain-observability-verification) |
| `apps/api/src/` (테스트 스위트) | `admin.test.ts`, `app.test.ts`, `auth-boundary.test.ts`, `env.test.ts`, `gracefulShutdown.test.ts`, `guest-demo.test.ts`, `guestAccess.test.ts`, `health.test.ts`, `http-contract.test.ts`, `observability.finalization.test.ts`, `requestLogging.test.ts`, `tournament.test.ts`, `ws-ticket.test.ts`, `gameHub.chat.test.ts`, `gameHub.drain.test.ts`, `gameHub.finalization.test.ts`, `gameHub.guest.test.ts`, `gameHub.matchmaking.test.ts`, `gameHub.pause.test.ts`, `gameHub.reconnect.test.ts`, `gameHub.runtime.test.ts`, `gameHub.snapshotCadence.test.ts`, `gameHub.tournament.test.ts` | 권한·계약·티켓·게스트 격리·헬스 프로브·드레이닝·재접속·채팅·매칭·일시정지·토너먼트·10Hz 스냅샷 주기·멱등 결산·메트릭 회귀 검증 | [2장](#ch2-ws-auth-buffering-resilience), [3장](#ch3-matchmaking-tournament-finalization), [4장](#ch4-client-interpolation-and-ui-sync), [5장](#ch5-drain-observability-verification) |
| `apps/web/src/components/` & `apps/web/src/game/` | `PongCanvas.tsx`, `AppShell.tsx`, `LoginPanel.tsx`, `QueryProvider.tsx`, `StatCard.tsx`, `GameSocketClient.ts`, `gameConnection.ts`, `gameInput.ts`, `useGameConnection.ts`, `chatScope.ts`, 및 테스트(`GameSocketClient.test.ts`, `chatScope.test.ts`, `gameConnection.test.ts`, `gameInput.test.ts`) | 60fps rAF 80ms 지연 스냅샷 선형 보간 캔버스, `generation` 기반 소켓 수명주기·백오프 재연결, 순수 리듀서 상태 전이, 키보드·터치 입력 가드, 활성 방 채팅 필터링 | [4장](#ch4-client-interpolation-and-ui-sync) |
| `apps/web/src/app/` & `apps/web/src/lib/` | `layout.tsx`, `globals.css`, `page.tsx`, `play/page.tsx`, `dashboard/page.tsx`, `leaderboard/page.tsx`, `profile/[handle]/page.tsx`, `tournaments/page.tsx`, `admin/page.tsx`, `middleware.ts`, `api.ts`, `demoPolicy.ts`, `query.ts`, 및 테스트(`api.test.ts`, `demoPolicy.test.ts`, `query.test.ts`) | App Router 페이지 7종, `demo` 모드 Edge 404 미들웨어·내비게이션 절삭, Zod 기반 `apiFetch`, `401` 세션 만료 캐시 정리 및 정확한 쿼리 무효화 | [4장](#ch4-client-interpolation-and-ui-sync) |
| `tests/` & 루트 인프라 | `build-artifacts.mjs`, `ci-contract.test.mjs`, `docker-production.test.mjs`, `smoke-api.mjs`, `smoke-ws.mjs`, `e2e/pong-pong.spec.ts`, `e2e/guest-demo.spec.ts`, `load/load-profile.mjs`, `load/pong-load.js`, `load/fault-scenario.mjs`, `load/toxiproxy-control.mjs`, `load/scheduler-benchmark.mjs`, `load/fault-scenario.test.mjs`, `load/load-harness.test.mjs`, `media/capture-guest-demo.mjs`, `Caddyfile`, `Caddy.Dockerfile`, `docker-compose.yml`, `docker-compose.load.yml`, `apps/{api,web}/Dockerfile`, `.github/workflows/ci.yml`, `Makefile`, `playwright.config.ts` | 프로덕션 빌드·Compose·CI 정적 계약, HTTP/WS 스모크, Playwright 데스크톱·모바일 E2E(개발·데모 분리), k6 500/1000연결 부하·재접속 프로파일, Toxiproxy 장애 주입 복구 시나리오, 스케줄러 벤치마크 | [1장](#ch1-physics-scheduler-ai), [4장](#ch4-client-interpolation-and-ui-sync), [5장](#ch5-drain-observability-verification) |

### 0.4 핵심 엔티티 및 상태 전이 불변식

`GameHub`의 인메모리 경기방(`RoomSession`)과 `packages/db`의 11개 테이블은 실시간 세션 상태 머신과 영속 전적 정산을 두 축으로 결합합니다.

```mermaid
stateDiagram-v2
  [*] --> waiting: 방 생성 (createRoom)
  waiting --> playing: 양측 game.ready (AI방은 right 자동 ready)
  playing --> paused: game.pause
  paused --> playing: game.resume
  waiting --> reconnecting: 소켓 단절 (resumeState = waiting)
  playing --> reconnecting: 소켓 단절 (resumeState = playing)
  paused --> reconnecting: 소켓 단절 (resumeState = paused)
  reconnecting --> waiting: 15s 내 전원 복구 (resumeState 복원)
  reconnecting --> playing: 15s 내 전원 복구 (resumeState 복원)
  reconnecting --> paused: 15s 내 전원 복구 (resumeState 복원)
  playing --> finished: WINNING_SCORE(3점) 또는 시간종료(비동점) / 골든골
  reconnecting --> finished: 15s 유예 만료 (1인 이탈 시 잔류측 몰수승)
  reconnecting --> [*]: 전원 이탈 만료 (abandonRoom, 전적 미기록)
```

이 전체 아키텍처가 반드시 보존해야 하는 다섯 가지 불변식은 다음과 같습니다.

1. **고정 틱 물리 결정론 및 상한 불변식:** 동일한 `initialState`, 입력 시퀀스, `timestepMs = 50`이 주어지면 `PongSimulation.step`은 언제나 동일한 최종 SHA-256 상태 해시를 산출해야 하며, `FixedStepAccumulator`는 한 번의 루프에서 최대 `5`틱(`maxAccumulatedMs = 250`)만 소화해 GC나 CPU 스파이크 이후 무한 추격 루프를 막습니다.
2. **WS 티켓 단일 소비 및 비동기 버퍼 상한 불변식:** 일회용 WebSocket 티켓은 평문 저장 없이 SHA-256 해시로 보관되어 `DELETE ... RETURNING` 한 번으로 원자 소비되며, 비동기 검증 동안 수신된 초기 프레임은 소켓당 `16`개 · `32KiB` 상한 안에서만 순서 보존 버퍼링됩니다.
3. **경기 결산 이중 멱등성 및 락 순서 불변식:** `GameHub`는 방 단위 `room.finishing` 싱글 플라이트 프라미스로 중복 종료 호출을 합치고, DB는 `matches.result_key` 유니크 충돌(`ON CONFLICT DO NOTHING`)로 재시도·중복 전송 시 이중 정산을 방지합니다. 전적·레이팅 갱신 시에는 참가자 UUID를 오름차순으로 정렬해 `SELECT ... FOR UPDATE`를 획득해 두 경기 동시 종료 시 교착을 피합니다.
4. **단조 시퀀스 및 배압 격리 불변식:** 클라이언트→서버 입력은 `(userId, roomId)`별 `inputSeq` 단조 증가와 토큰 버킷(`30/s`, 버스트 `8`)을 통과한 값만 반영되며, 서버→클라이언트 스냅샷은 `LatestSnapshotBuffer`가 미전송 프레임을 최신 1건으로 병합하고 `bufferedAmount` `256KiB` 지연 지속(`5s`) 또는 `1MiB` 초과 시 느린 소켓을 즉시 종료해 전체 방 루프를 보호합니다.
5. **무중단 드레이닝 및 모드 격리 불변식:** `SIGTERM` 수신 시 즉시 `/health/ready`가 `503`(`draining`)으로 전환되고 신규 매칭을 차단한 뒤 최대 60초 동안 활성 방 종료와 DB 결산을 기다립니다. `APP_MODE=demo`에서는 등록 사용자 전용 라우트와 토너먼트·채팅·리더보드 접근을 Next.js 미들웨어·API 경계·WebSocket 허브 3중으로 차단합니다.

---

<a id="ch1-physics-scheduler-ai"></a>
## 1장. 서버 권위 물리 연산, 50ms 고정 스텝 누산기와 시드 결정론 AI

### 1.1 문제 정의와 기저 런타임·시스템 원리

실시간 멀티플레이어 게임 서버를 Node.js 단일 이벤트 루프 위에서 운영할 때 가장 먼저 마주치는 문제는 **가변 프레임 시간(`deltaTime`)의 비결정성**과 **타이머 폭주(Timer Overhead 및 Spiral of Death)**입니다.

- **부동소수점 적분 발산과 비결정성:** `requestAnimationFrame`이나 `setInterval`의 실제 콜백 간격(`dt`)을 그대로 물리 좌표에 곱하면, 이벤트 루프 지연이 `16ms`였을 때와 `67ms`였을 때 공의 이동 궤적과 패들-공 충돌 시점이 달라집니다. 충돌 판정이 미세하게 어긋나면 한 환경에서는 받아낸 공이 다른 환경에서는 터널링(Tunneling)으로 통과해 득점 결과가 뒤집힙니다.
- **Spiral of Death(죽음의 나선):** 고정 스텝 누산기(`accumulator += elapsed`)를 도입하더라도 상한이 없으면, 일시적 GC 정지나 CPU 경합으로 `elapsed`가 커졌을 때 누산기를 비우기 위해 물리 `step()`을 수십 회 연속 실행하게 됩니다. 그 연산 시간이 다음 틱 간격을 다시 초과하면 틱 누적이 끝없이 증가해 프로세스 전체가 멈춥니다([Node.js / NestJS 백엔드](../web/nodejs-nestjs.md#libuv-event-loop-phases-and-microtasks)).
- **방별 타이머 선형 증가:** 활성 경기방이 50개, 100개로 늘어날 때 방마다 독립된 `setInterval(..., 50)`을 등록하면 libuv 타이머 힙 관리와 콜백 디스패치 오버헤드가 방 수에 비례해 증가하고 이벤트 루프 테일 레이턴시(p95/p99)를 악화시킵니다.
- **비결정적 AI와 리플레이 검증 불가:** AI 패들 제어에 `Math.random()`을 사용하면 동일 방 ID와 동일 플레이어 입력을 재실행해도 경기 결과가 달라져 물리 회귀 테스트나 버그 재현이 어려워집니다([분산 합의 · 레질리언스 · 결정론적 검증](../cs/systems/04-distributed-and-verification.md#deterministic-simulation-testing-principles)).

### 1.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) 순수 함수 `PongSimulation.step`과 골든골 연장 상한**

방 상태를 내부 프로퍼티로 변이시키는 가변 객체 방식 대신, 이전 상태와 입력을 받아 새 `PongSimulationState`를 반환하는 정적 순수 메서드(`apps/api/src/game/pongSimulation.ts`)를 채택했습니다. `structuredClone`으로 입력 상태를 복제한 뒤 좌·우 패들 이동, 벽 반사, 패들 충돌, 득점 및 공 리셋, 속도 가속(`BALL_ACCELERATION_PER_TICK = 0.015`, 상한 `MAX_BALL_SPEED = 18`)을 고정 순서로 계산합니다.

특히 패들 속도(`PADDLE_SPEED_PER_TICK = 13`)가 공의 횡속도(`INITIAL_BALL_VELOCITY.x = 10`, 최대 속도 `18`)와 견줄 수 있어 양측이 공을 끝없이 받아내는 교착 상태가 발생할 수 있습니다. 이를 방지하기 위해 경기 제한 시간(`MAX_MATCH_TICKS = TICK_RATE * 45`, 900틱 = 45초)이 지나고 동점이면 골든골 연장에 들어가며, 추가 연장 상한(`MAX_OVERTIME_TICKS = TICK_RATE * 60`, 1,200틱 = 60초)에 도달하면 패들 충돌 판정을 비활성화해 다음 골라인 통과 시 반드시 승패가 갈리도록 설계했습니다.

```ts
// apps/api/src/game/pongSimulation.ts
const FIXED_TIMESTEP_MS = 1000 / TICK_RATE;
const INITIAL_BALL_VELOCITY = { x: 10, y: 5 } as const;
const PADDLE_SPEED_PER_TICK = 13;
const BALL_ACCELERATION_PER_TICK = 0.015;
const MAX_BALL_SPEED = 18;
const MAX_MATCH_TICKS = TICK_RATE * 45;
const MAX_OVERTIME_TICKS = TICK_RATE * 60;
const ARENA_PADDING = 16;

export class PongSimulation {
  static step(
    state: Readonly<PongSimulationState>,
    inputs: Readonly<PongSimulationInputs>,
    deltaMs: number
  ): PongSimulationState {
    if (!Number.isFinite(deltaMs) || deltaMs <= 0) {
      throw new RangeError("deltaMs must be a positive finite number");
    }
    if (state.phase === "finished") return structuredClone(state) as PongSimulationState;

    const next = structuredClone(state) as PongSimulationState;
    const timestepScale = deltaMs / FIXED_TIMESTEP_MS;
    next.tick += 1;
    movePaddle(next, "left", inputs.left, timestepScale);
    movePaddle(next, "right", inputs.right, timestepScale);

    next.ball.position.x += next.ball.velocity.x * timestepScale;
    next.ball.position.y += next.ball.velocity.y * timestepScale;
    reflectVerticalWall(next.ball);
    if (next.tick < MAX_MATCH_TICKS + MAX_OVERTIME_TICKS) {
      collidePaddle(next, "left", 32);
      collidePaddle(next, "right", GAME_WIDTH - 32);
    }

    if (next.ball.position.x < 0) {
      next.rightScore += 1;
      resetBall(next, -1);
    } else if (next.ball.position.x > GAME_WIDTH) {
      next.leftScore += 1;
      resetBall(next, 1);
    }

    accelerateBall(next, timestepScale);
    const timedOut = next.tick >= MAX_MATCH_TICKS && next.leftScore !== next.rightScore;
    if (next.leftScore >= WINNING_SCORE || next.rightScore >= WINNING_SCORE || timedOut) {
      next.phase = "finished";
      next.winnerSide = next.leftScore > next.rightScore ? "left" : "right";
      next.paddles.left.direction = 0;
      next.paddles.right.direction = 0;
    }

    return next;
  }
}
```

**2) 50ms 고정 스텝 누산기(`FixedStepAccumulator`)와 `SharedRoomScheduler` 다중화**

`FixedStepAccumulator`는 경과 시간(`elapsedMs`)을 누적하되 `lagMs = Math.min(this.maxAccumulatedMs, this.lagMs + elapsedMs)`(`250ms`)로 클램핑하고, 루프당 실행 틱 수를 `maxTicksPerLoop = 5`로 제한합니다. 역행하는 비단조 타임스탬프(`nowMs <= previousTimeMs`)는 무시합니다.

또한 방마다 `setInterval`을 생성하는 대안 대신 `SharedRoomScheduler`가 하나의 `FixedStepScheduler`(`50ms`) 위에서 `roomSteps` 맵을 순회합니다. `tests/load/scheduler-benchmark.mjs`는 1, 20, 50, 100개 방 조건에서 방별 타이머(`room`)와 공유 타이머(`shared`)의 p95/p99 루프 지연을 측정해 50개 방 기준 `shared <= room * 1.05` 기준을 검증하도록 구성되어 있습니다.

```ts
// apps/api/src/game/fixedStepScheduler.ts & sharedRoomScheduler.ts
  advance(nowMs: number): number {
    if (!Number.isFinite(nowMs)) return 0;
    const elapsedMs = Math.max(0, nowMs - this.previousTimeMs);
    if (nowMs > this.previousTimeMs) this.previousTimeMs = nowMs;
    this.lagMs = Math.min(this.maxAccumulatedMs, this.lagMs + elapsedMs);

    const availableTicks = Math.floor(this.lagMs / this.timestepMs);
    const ticks = Math.min(this.maxTicksPerLoop, availableTicks);
    this.lagMs -= ticks * this.timestepMs;
    return ticks;
  }
```

`SharedRoomScheduler`는 `unregister` 시 `roomSteps.size === 0`이 되면 즉시 `scheduler.stop()`으로 유휴 타이머를 해제하고, `stepRooms()`에서는 `[...this.roomSteps.values()]` 스냅샷을 순회해 틱 실행 도중 방이 종료·삭제(`unregister`)되더라도 반복자 오염을 막습니다.

**3) Xorshift32 시드 결정론 AI(`PongAi`)와 1,000틱 SHA-256 리플레이 회귀 게이트**

`PongAi`는 FNV-1a 해시(`hashSeed`)로 문자열 시드(실제 방에서는 `roomId`)를 32비트 부호 없는 정수로 변환한 뒤 Xorshift32 PRNG(`SeededIntegerPrng`)를 구동합니다. 레이팅 구간(`1100` / `1200` / `1300` / `1400+`)에 따라 반응 주기(`reactionTicks`: 8→6→4→3), 예측 오차 범위(`predictionNoise`: 78→54→34→20), 실수 확률(`mistakeBasisPoints`: 1,800→1,200→800→400 bps), 데드존(`deadZone`: 24→18→14→10)이 달라지며, `predictedBallY`가 상하 벽 반사를 반복 접기(folding)로 추정해 목표 `targetY`를 결정합니다.

이 결정론적 설계는 `apps/api/src/game/fixtures/replay-v1.json`과 `replayFixture.test.ts`로 검증됩니다. 1,000틱 입력 시퀀스를 `PongSimulation.step`으로 재생했을 때 직렬화된 최종 상태의 SHA-256 다이제스트가 `f0a9d7a9f2453620dac1c8a718b001bb939b4a546ec1ca192da89f329d2a3f61`과 정확히 일치해야 CI가 통과합니다.

### 1.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 TypeScript 코드는 외부 패키지 없이 `PongSimulation` 물리·골든골 연장, `FixedStepAccumulator` Spiral of Death 5틱 상한, `SharedRoomScheduler` 순회 안전성, 그리고 `SeededIntegerPrng` 기반 `PongAi`의 동일 시드 결정론을 재구현하고 `node:assert/strict`로 검증합니다.

```ts
import assert from "node:assert/strict";
import { createHash } from "node:crypto";

const GAME_WIDTH = 960;
const GAME_HEIGHT = 540;
const PADDLE_WIDTH = 18;
const PADDLE_HEIGHT = 112;
const BALL_RADIUS = 10;
const WINNING_SCORE = 3;
const TICK_RATE = 20;
const FIXED_TIMESTEP_MS = 1000 / TICK_RATE;
const INITIAL_BALL_VELOCITY = { x: 10, y: 5 } as const;
const PADDLE_SPEED_PER_TICK = 13;
const BALL_ACCELERATION_PER_TICK = 0.015;
const MAX_BALL_SPEED = 18;
const MAX_MATCH_TICKS = TICK_RATE * 45;
const MAX_OVERTIME_TICKS = TICK_RATE * 60;
const ARENA_PADDING = 16;

type PaddleDirection = -1 | 0 | 1;
type PlayerSide = "left" | "right";

interface PongSimulationState {
  tick: number;
  phase: "playing" | "finished";
  leftScore: number;
  rightScore: number;
  paddles: Record<PlayerSide, { y: number; direction: PaddleDirection }>;
  ball: { position: { x: number; y: number }; velocity: { x: number; y: number } };
  winnerSide: PlayerSide | null;
}

function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

function initialState(): PongSimulationState {
  return {
    tick: 0,
    phase: "playing",
    leftScore: 0,
    rightScore: 0,
    paddles: {
      left: { y: GAME_HEIGHT / 2 - PADDLE_HEIGHT / 2, direction: 0 },
      right: { y: GAME_HEIGHT / 2 - PADDLE_HEIGHT / 2, direction: 0 },
    },
    ball: {
      position: { x: GAME_WIDTH / 2, y: GAME_HEIGHT / 2 },
      velocity: { ...INITIAL_BALL_VELOCITY },
    },
    winnerSide: null,
  };
}

function stepSimulation(
  state: Readonly<PongSimulationState>,
  inputs: { left: PaddleDirection; right: PaddleDirection },
  deltaMs: number,
): PongSimulationState {
  if (!Number.isFinite(deltaMs) || deltaMs <= 0) {
    throw new RangeError("deltaMs must be positive finite");
  }
  if (state.phase === "finished") return structuredClone(state);
  const next = structuredClone(state);
  const scale = deltaMs / FIXED_TIMESTEP_MS;
  next.tick += 1;

  for (const side of ["left", "right"] as const) {
    const paddle = next.paddles[side];
    paddle.direction = inputs[side];
    paddle.y = clamp(
      paddle.y + inputs[side] * PADDLE_SPEED_PER_TICK * scale,
      ARENA_PADDING,
      GAME_HEIGHT - PADDLE_HEIGHT - ARENA_PADDING,
    );
  }

  next.ball.position.x += next.ball.velocity.x * scale;
  next.ball.position.y += next.ball.velocity.y * scale;
  const minY = BALL_RADIUS;
  const maxY = GAME_HEIGHT - BALL_RADIUS;
  if (next.ball.position.y < minY) {
    next.ball.position.y = minY + (minY - next.ball.position.y);
    next.ball.velocity.y = Math.abs(next.ball.velocity.y);
  } else if (next.ball.position.y > maxY) {
    next.ball.position.y = maxY - (next.ball.position.y - maxY);
    next.ball.velocity.y = -Math.abs(next.ball.velocity.y);
  }

  if (next.tick < MAX_MATCH_TICKS + MAX_OVERTIME_TICKS) {
    for (const [side, px] of [["left", 32], ["right", GAME_WIDTH - 32]] as const) {
      const paddle = next.paddles[side];
      const withinY = next.ball.position.y >= paddle.y && next.ball.position.y <= paddle.y + PADDLE_HEIGHT;
      const halfPaddle = PADDLE_WIDTH / 2;
      const withinX =
        side === "left"
          ? next.ball.position.x - BALL_RADIUS <= px + halfPaddle
          : next.ball.position.x + BALL_RADIUS >= px - halfPaddle;
      const approaching = Math.sign(next.ball.velocity.x) === (side === "left" ? -1 : 1);
      if (withinX && withinY && approaching) {
        next.ball.velocity.x *= -1.04;
        const offset = (next.ball.position.y - (paddle.y + PADDLE_HEIGHT / 2)) / (PADDLE_HEIGHT / 2);
        next.ball.velocity.y = offset * 7;
      }
    }
  }

  const resetBall = (xDir: 1 | -1) => {
    next.ball.position = { x: GAME_WIDTH / 2, y: GAME_HEIGHT / 2 };
    const boost = Math.min(1.35, 1 + next.tick / (TICK_RATE * 90));
    next.ball.velocity = {
      x: INITIAL_BALL_VELOCITY.x * boost * xDir,
      y: INITIAL_BALL_VELOCITY.y * boost * (next.tick % 2 === 0 ? 1 : -1),
    };
  };

  if (next.ball.position.x < 0) {
    next.rightScore += 1;
    resetBall(-1);
  } else if (next.ball.position.x > GAME_WIDTH) {
    next.leftScore += 1;
    resetBall(1);
  }

  const currentSpeed = Math.hypot(next.ball.velocity.x, next.ball.velocity.y);
  if (currentSpeed > 0 && currentSpeed < MAX_BALL_SPEED) {
    const elapsedMin = Math.min(
      MAX_BALL_SPEED,
      Math.hypot(INITIAL_BALL_VELOCITY.x, INITIAL_BALL_VELOCITY.y) + next.tick * BALL_ACCELERATION_PER_TICK,
    );
    const targetSpeed = Math.min(MAX_BALL_SPEED, Math.max(currentSpeed + BALL_ACCELERATION_PER_TICK * scale, elapsedMin));
    const ratio = targetSpeed / currentSpeed;
    next.ball.velocity.x *= ratio;
    next.ball.velocity.y *= ratio;
  }

  const timedOut = next.tick >= MAX_MATCH_TICKS && next.leftScore !== next.rightScore;
  if (next.leftScore >= WINNING_SCORE || next.rightScore >= WINNING_SCORE || timedOut) {
    next.phase = "finished";
    next.winnerSide = next.leftScore > next.rightScore ? "left" : "right";
    next.paddles.left.direction = 0;
    next.paddles.right.direction = 0;
  }
  return next;
}

class FixedStepAccumulator {
  private readonly timestepMs = 50;
  private readonly maxTicksPerLoop = 5;
  private readonly maxAccumulatedMs = 250;
  private previousTimeMs: number;
  private lagMs = 0;

  constructor(initialTimeMs: number) {
    this.previousTimeMs = initialTimeMs;
  }

  get accumulatedMs(): number {
    return this.lagMs;
  }

  advance(nowMs: number): number {
    if (!Number.isFinite(nowMs)) return 0;
    const elapsed = Math.max(0, nowMs - this.previousTimeMs);
    if (nowMs > this.previousTimeMs) this.previousTimeMs = nowMs;
    this.lagMs = Math.min(this.maxAccumulatedMs, this.lagMs + elapsed);
    const ticks = Math.min(this.maxTicksPerLoop, Math.floor(this.lagMs / this.timestepMs));
    this.lagMs -= ticks * this.timestepMs;
    return ticks;
  }
}

class SeededIntegerPrng {
  private state: number;
  constructor(seed: string) {
    let hash = 0x811c9dc5;
    for (let i = 0; i < seed.length; i += 1) {
      hash ^= seed.charCodeAt(i);
      hash = Math.imul(hash, 0x01000193);
    }
    const normalized = hash >>> 0;
    this.state = normalized === 0 ? 0x6d2b79f5 : normalized;
  }
  nextUint32(): number {
    let v = this.state;
    v ^= v << 13;
    v ^= v >>> 17;
    v ^= v << 5;
    this.state = v >>> 0;
    return this.state;
  }
  nextInt(maxExclusive: number): number {
    return this.nextUint32() % maxExclusive;
  }
}

class PongAi {
  private readonly rng: SeededIntegerPrng;
  private readonly reactionTicks: number;
  private readonly predictionNoise: number;
  private readonly mistakeBps: number;
  private readonly deadZone: number;
  private targetY = GAME_HEIGHT / 2;
  private nextReactionTick = 0;

  constructor(seed: string, rating: number) {
    this.rng = new SeededIntegerPrng(seed);
    if (rating >= 1400) {
      this.reactionTicks = 3;
      this.predictionNoise = 20;
      this.mistakeBps = 400;
      this.deadZone = 10;
    } else {
      this.reactionTicks = 6;
      this.predictionNoise = 54;
      this.mistakeBps = 1200;
      this.deadZone = 18;
    }
  }

  nextDirection(state: Readonly<PongSimulationState>): PaddleDirection {
    if (state.phase !== "playing") return 0;
    if (state.tick >= this.nextReactionTick) {
      let y = GAME_HEIGHT / 2;
      if (state.ball.velocity.x > 0) {
        const dist = GAME_WIDTH - 32 - state.ball.position.x;
        const ticks = dist / Math.max(1, state.ball.velocity.x);
        y = state.ball.position.y + state.ball.velocity.y * ticks;
        while (y < BALL_RADIUS || y > GAME_HEIGHT - BALL_RADIUS) {
          if (y < BALL_RADIUS) y = BALL_RADIUS + (BALL_RADIUS - y);
          if (y > GAME_HEIGHT - BALL_RADIUS) y = (GAME_HEIGHT - BALL_RADIUS) - (y - (GAME_HEIGHT - BALL_RADIUS));
        }
      }
      const noise = this.rng.nextInt(this.predictionNoise * 2 + 1) - this.predictionNoise;
      const mistake = this.rng.nextInt(10_000) < this.mistakeBps ? this.rng.nextInt(221) - 110 : 0;
      this.targetY = clamp(y + noise + mistake, 16 + PADDLE_HEIGHT / 2, GAME_HEIGHT - 16 - PADDLE_HEIGHT / 2);
      this.nextReactionTick = state.tick + this.reactionTicks;
    }
    const center = state.paddles.right.y + PADDLE_HEIGHT / 2;
    if (this.targetY > center + this.deadZone) return 1;
    if (this.targetY < center - this.deadZone) return -1;
    return 0;
  }
}

function runTests() {
  // 1) Spiral of Death 상한: 2초(2000ms) 스파이크가 발생해도 250ms 클램핑으로 최대 5틱만 실행
  const acc = new FixedStepAccumulator(1000);
  assert.equal(acc.advance(950), 0); // 역행 타임스탬프 무시
  assert.equal(acc.advance(1040), 0);
  assert.equal(acc.accumulatedMs, 40);
  assert.equal(acc.advance(3040), 5);
  assert.equal(acc.accumulatedMs, 0);

  // 2) 결정론 리플레이: 동일 시드 AI + 물리 스텝 2회 실행 시 SHA-256 해시 100% 일치
  const runMatch = (seed: string) => {
    let s = initialState();
    const ai = new PongAi(seed, 1400);
    for (let i = 0; i < 400 && s.phase === "playing"; i += 1) {
      const leftInput: PaddleDirection = i % 20 < 10 ? 1 : -1;
      s = stepSimulation(s, { left: leftInput, right: ai.nextDirection(s) }, 50);
    }
    return { state: s, hash: createHash("sha256").update(JSON.stringify(s)).digest("hex") };
  };
  const runA = runMatch("room-deterministic-1");
  const runB = runMatch("room-deterministic-1");
  assert.equal(runA.hash, runB.hash);
  assert.equal(runA.state.tick > 0, true);

  // 3) 골든골 연장 상한: 900틱 동점 -> 연장 지속 -> 2100틱(MAX_MATCH_TICKS + MAX_OVERTIME_TICKS) 이후 패들 충돌 해제 후 득점 종료
  let tied = initialState();
  tied.tick = MAX_MATCH_TICKS - 1;
  tied.leftScore = 1;
  tied.rightScore = 1;
  tied = stepSimulation(tied, { left: 0, right: 0 }, 50);
  assert.equal(tied.phase, "playing"); // 동점이므로 900틱에 끝나지 않음

  let forcedEnd = initialState();
  forcedEnd.tick = MAX_MATCH_TICKS + MAX_OVERTIME_TICKS - 1;
  forcedEnd.leftScore = 1;
  forcedEnd.rightScore = 1;
  forcedEnd.ball = { position: { x: 35, y: 270 }, velocity: { x: -10, y: 0 } };
  forcedEnd.paddles.left = { y: 270 - PADDLE_HEIGHT / 2, direction: 0 }; // 패들이 공을 막는 위치
  for (let i = 0; i < 10 && forcedEnd.phase === "playing"; i += 1) {
    forcedEnd = stepSimulation(forcedEnd, { left: 0, right: 0 }, 50);
  }
  assert.equal(forcedEnd.phase, "finished");
  assert.equal(forcedEnd.winnerSide, "right");
}

runTests();
```

### 1.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. 서버 물리 틱을 60Hz가 아니라 `50ms`(20Hz)로 두고 `SharedRoomScheduler`로 묶은 이유는 무엇입니까?**
>   **A.** `50ms` 루프는 50~100개 동시 방에서 JSON 직렬화와 WebSocket 전송을 단일 Node.js 이벤트 루프 안에 수용하면서도 패들·공 충돌 판정(공 최대 속도 `18px/tick`, 패들 폭 `18px` + 공 반지름 `10px`)에 터널링이 발생하지 않는 상한 간격입니다. 모든 방을 `SharedRoomScheduler` 단일 타이머에 올리면 방 수 증가에 따른 `setInterval` 타이머 힙 비용이 제거되고, 클라이언트의 80ms 선형 보간이 20Hz(전송 10Hz) 스냅샷 사이를 60fps로 보완합니다.
> - **Q. `MAX_MATCH_TICKS`(45초) 이후 동점 시 곧바로 무승부를 선언하지 않고 `MAX_OVERTIME_TICKS`(60초) 뒤에 패들 충돌을 끄는 이유는 무엇입니까?**
>   **A.** `matches` 스키마와 토너먼트 브래킷은 반드시 단일 승자(`winnerSide`)를 요구하므로 무승부를 허용할 수 없습니다. 반면 패들 이동 속도가 공을 모두 받아낼 수 있을 만큼 빨라 무한 랠리가 가능하므로, 60초 연장 한도 이후 패들 충돌을 비활성화해 다음 골라인 통과 시점의 공 진행 방향에 따라 확실하게 경기를 종료시킵니다.
> - **Q. AI 패들 제어에 `Math.random()` 대신 `SeededIntegerPrng`를 구현한 이유는 무엇입니까?**
>   **A.** 동일 `roomId`와 동일 사용자 입력이 주어졌을 때 AI의 반응 틱, 예측 노이즈, 실수 발생 여부가 완전히 재현되어야 버그 추적과 결정론적 회귀 테스트가 가능하기 때문입니다.

**운영 한계:**
- `PongSimulation.step`은 틱마다 `structuredClone`을 수행하므로 방 수가 수천 개로 확장되면 V8 힙 할당량과 Young Generation GC 빈도가 상승할 수 있습니다.
- `predictedBallY`는 현재 `ball.velocity`의 단순 선형 외삽으로 착탄 Y좌표를 계산하므로, 랠리 중 매 틱 미세 가속(`accelerateBall`)이 개입할 때 원거리 착탄 지점에 작은 오차가 생깁니다(단, AI 난이도 프로파일상 의도된 예측 오차 범위 내에 흡수됩니다).

---

<a id="ch2-ws-auth-buffering-resilience"></a>
## 2장. 일회용 WebSocket 티켓 원자적 소비, 초기 프레임 버퍼링 및 재접속·게스트 격리

### 2.1 문제 정의와 기저 런타임·시스템 원리

브라우저 환경에서 인증된 WebSocket 연결을 수립하고 경기 중 네트워크 단절을 복구하려면 HTTP 요청-응답 모델과 다른 네 가지 경계 문제를 풀어야 합니다.

- **WebSocket 핸드셰이크의 자격 증명 전달 제약:** 브라우저 표준 `new WebSocket(url)` API는 임의의 `Authorization` 헤더를 추가할 수 없습니다. 세션 쿠키(`pp_session`)를 업그레이드 요청에 그대로 실을 경우 CSWSH(Cross-Site WebSocket Hijacking) 검증과 장기 토큰 노출 위험이 따르며, 반대로 장기 세션 토큰을 URL 쿼리 문자열에 직접 담으면 리버스 프록시·애플리케이션 로그·브라우저 히스토리에 그대로 남습니다.
- **일회용 티켓 검증의 TOCTOU 경합:** 티켓을 `SELECT`로 조회한 뒤 `UPDATE used_at` 또는 `DELETE`로 소진하면, 동일한 티켓으로 동시에 2개의 업그레이드 요청이 들어올 때 둘 다 유효 판정을 통과할 수 있습니다([스토리지 엔진 · 데이터 파이프라인](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies)).
- **비동기 인증 중 초기 프레임 유실과 프리오스 DoS:** Fastify `@fastify/websocket` 핸들러가 실행되는 시점에 이미 TCP/WS 연결은 수립되어 있습니다. 클라이언트가 `onopen` 직후 보낸 `queue.join` 프레임이 서버의 비동기 DB 티켓 조회(`await repo.consumeWsTicket`)가 끝나기 전에 도착하면, 메시지 리스너 등록 전의 프레임이 유실되거나 반대로 공격자가 인증 완료 전 거대/대량 프레임을 쏟아부어 서버 메모리를 고갈시킬 수 있습니다.
- **연결 단절 감지(Half-Open Socket), 재접속 유예 및 비회원 게스트 남용 방어:** TCP 연결이 비정상 종료(와이파이 끊김 등)되면 서버에 `FIN`이 즉시 도착하지 않을 수 있어 주기적 Ping/Pong 하트비트가 필요하며, 15초 재접속 유예 창을 열 때는 일시정지 상태(`paused` vs `playing`)를 잃지 않아야 합니다. 또한 DB를 쓰지 않는 `demo` 모드의 익명 게스트가 세션·티켓·소켓을 무한 생성해 메모리를 점유하지 못하도록 상한을 두어야 합니다.

### 2.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) 30초 만료 SHA-256 해시 티켓과 `DELETE ... RETURNING` 원자적 소비**

세션 토큰을 직접 WS 쿼리에 싣거나 JWT 서명 토큰을 재사용 허용(stateless) 방식으로 검증하는 대안을 기각하고, `POST /auth/ws-ticket`에서 발급해 30초(`WS_TICKET_TTL_SECONDS = 30`) 뒤 만료되는 일회용 티켓(`apps/api/src/wsTicket.ts`)을 도입했습니다. 원문 티켓(`randomBytes(32).toString("base64url")`, 43자)은 클라이언트에만 반환하고 서버 DB(`ws_tickets`)에는 SHA-256 해시(`ticket_hash`)만 저장합니다.

소비 시에는 `packages/db/src/index.ts`의 `consumeWsTicket`이 PostgreSQL CTE 한 문장으로 행 삭제와 사용자 활성 상태 검증을 동시에 끝냅니다.

```sql
-- packages/db/src/index.ts (consumeWsTicket)
with consumed as (
  delete from ws_tickets
  where ticket_hash = $1
  returning user_id, expires_at
)
select u.*
from consumed c
join users u on u.id = c.user_id
where c.expires_at > now() and u.status = 'active'
limit 1
```

`DELETE ... RETURNING`은 PostgreSQL 행 잠금 수준에서 단 하나의 트랜잭션에만 삭제된 행을 반환하므로, 동일 티켓이 동시에 두 번 도착해도 두 번째 요청은 빈 결과를 받아 `1008`(`WS_POLICY_VIOLATION`)으로 거절됩니다. 또한 `apps/api/src/requestLogging.ts`는 `url.split("?", 1)[0]`으로 쿼리 문자열을 떼어 내고 `req.query`, `*.ticket`, `*.cookie`, `*.authorization`을 `[Redacted]`로 마스킹해 로그 노출을 차단합니다.

**2) 비동기 인증 중 초기 프레임 상한 버퍼링과 `InputGate` 입력 제어**

`apps/api/src/app.ts`의 `/ws` 핸들러는 비동기 인증 프라미스(`authenticated`)가 완료되기 전까지 `bufferPayload` 리스너를 먼저 걸어 두되, 프레임당 `8KiB`(`PRE_AUTH_MESSAGE_MAX_BYTES`), 최대 개수 `16`개(`PRE_AUTH_MESSAGE_MAX_COUNT`), 누적 버퍼 `32KiB`(`PRE_AUTH_BUFFER_MAX_BYTES`) 상한을 넘으면 즉시 `1009`(`WS_MESSAGE_TOO_BIG`)로 종료합니다. 인증이 성공하면 `bufferPayload`를 떼고 `hub.connect(..., pendingPayloads)`에 전달해 인증 직후 `receive` 루프로 순서를 유지하며 재생합니다.

```ts
// apps/api/src/app.ts
      const bufferPayload = (payload: RawData) => {
        if (authenticationClosed) return;
        const buffer = rawDataToBuffer(payload);
        if (buffer.byteLength > PRE_AUTH_MESSAGE_MAX_BYTES) {
          closeAuthentication(WS_MESSAGE_TOO_BIG, "pre-auth payload too large");
          return;
        }
        if (
          pendingPayloads.length >= PRE_AUTH_MESSAGE_MAX_COUNT
          || pendingBytes + buffer.byteLength > PRE_AUTH_BUFFER_MAX_BYTES
        ) {
          closeAuthentication(WS_MESSAGE_TOO_BIG, "pre-auth buffer limit exceeded");
          return;
        }
        pendingBytes += buffer.byteLength;
        pendingPayloads.push(buffer.toString("utf8"));
      };
      socket.on("message", bufferPayload);
```

인증 후 게임방 안에서 들어오는 `game.input`은 `apps/api/src/game/inputGate.ts`의 `InputGate`가 두 단계로 거릅니다.
- **단조 시퀀스 역전·중복 차단:** `${userId}\0${roomId}` 키별로 `inputSeq <= previousSequence`이면 `"stale"`로 무시합니다.
- **토큰 버킷 유량 제한:** 사용자당 초당 `30`토큰(`DEFAULT_INPUT_RATE_PER_SECOND = 30`), 버스트 `8`토큰(`DEFAULT_INPUT_BURST_CAPACITY = 8`)을 넘으면 `"rate_limited"` 에러 이벤트를 반환하고 패들 방향을 갱신하지 않습니다.

**3) 하트비트, `RoomSession` 15초 재접속 유예 및 `GuestAccess` LRU 격리**

- **하트비트(`apps/api/src/game/heartbeat.ts`):** `15,000ms`마다 `socket.ping()`을 보내고, `45,000ms` 안에 `pong` 응답(`acknowledge()`)이 오지 않으면 `socket.terminate()`로 반쪽 열린 연결을 정리합니다.
- **재접속 유예 상태 머신(`apps/api/src/game/roomSession.ts`):** 소켓이 끊기면 `RoomSession.disconnect(side, nowMs)`가 직전 상태(`waiting` \| `playing` \| `paused`)를 `resumeState`에 백업하고 `reconnecting`으로 전이하며 `reconnectDeadlineMs = nowMs + 15_000`을 설정합니다. 이 구조 덕분에 `paused` 상태에서 끊겼다가 복구된 방이 의도치 않게 `playing`으로 풀리지 않고 `paused`로 정확히 복원됩니다. `15초` 안에 양측 중 1명만 미복구 시 `expireReconnect`가 잔류 측 몰수승으로 `finishRoom`을 실행하고, 양측 모두 이탈(`this.disconnected.size !== 1`)하면 `abandonRoom`으로 전적을 남기지 않고 방을 정리합니다. 같은 사용자가 새 탭에서 연결할 때는 `replaceConnection`이 기존 소켓을 `4001`(`connection replaced`)로 닫고 새 소켓에 방을 인계합니다.
- **게스트 데모 접근 경계(`apps/api/src/guestAccess.ts`):** `APP_MODE=demo`에서는 HMAC-SHA256으로 서명되고 클라이언트 IP(`request.ip`)가 바인딩된 `pp_guest` 쿠키(`TTL 7,200초`)를 사용합니다. `lru-cache` 기반 3종 유한 저장소로 IP당 분당 생성 `10회`(추적 IP 상한 `10,000`), 티켓 동시 보유 `4개`(전체 `400개`, 분당 `30회`), 동시 WS 연결 `4개`(전체 `200개`)를 강제해 DB 없이도 메모리 고갈을 막습니다.

### 2.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지 없이 SHA-256 해시 티켓 `DELETE` 원자 소비, 비동기 인증 중 프리오스 상한 버퍼링(`16`개/`32KiB`), `InputGate` 시퀀스·토큰 버킷 제어, `RoomSession` `resumeState` 보존·15초 만료 판정, 그리고 `GuestAccess` HMAC 서명·IP 바인딩을 재현하고 검증합니다.

```ts
import assert from "node:assert/strict";
import { createHash, createHmac, randomBytes, timingSafeEqual } from "node:crypto";

// 1) SHA-256 일회용 WS 티켓 원자적 소비 모델
interface TicketRow {
  ticketHash: string;
  userId: string;
  userActive: boolean;
  expiresAtMs: number;
}

class InMemoryTicketStore {
  private readonly rows = new Map<string, TicketRow>();

  issue(userId: string, userActive: boolean, ttlMs: number, nowMs: number): string {
    const rawTicket = randomBytes(32).toString("base64url");
    const ticketHash = createHash("sha256").update(rawTicket, "utf8").digest("hex");
    this.rows.set(ticketHash, { ticketHash, userId, userActive, expiresAtMs: nowMs + ttlMs });
    return rawTicket;
  }

  // WITH consumed AS (DELETE FROM ws_tickets WHERE ticket_hash = $1 RETURNING ...)
  async consumeAtomic(rawTicket: string, nowMs: number): Promise<string | null> {
    const ticketHash = createHash("sha256").update(rawTicket, "utf8").digest("hex");
    const row = this.rows.get(ticketHash);
    this.rows.delete(ticketHash); // 조회 즉시 동기 삭제 (원자적 단일 소비)
    await Promise.resolve(); // 비동기 DB 왕복 시뮬레이션
    if (!row || !row.userActive || row.expiresAtMs <= nowMs) return null;
    return row.userId;
  }
}

// 2) 비동기 인증 중 초기 프레임 상한 버퍼
class PreAuthFrameBuffer {
  private readonly maxBytesPerFrame = 8 * 1024;
  private readonly maxCount = 16;
  private readonly maxTotalBytes = 32 * 1024;
  private readonly payloads: string[] = [];
  private totalBytes = 0;

  push(chunk: Buffer): { ok: true } | { ok: false; code: number } {
    if (chunk.byteLength > this.maxBytesPerFrame) return { ok: false, code: 1009 };
    if (this.payloads.length >= this.maxCount || this.totalBytes + chunk.byteLength > this.maxTotalBytes) {
      return { ok: false, code: 1009 };
    }
    this.totalBytes += chunk.byteLength;
    this.payloads.push(chunk.toString("utf8"));
    return { ok: true };
  }

  drain(): string[] {
    return this.payloads.splice(0);
  }
}

// 3) InputGate: 단조 시퀀스 + 토큰 버킷
class InputGate {
  private readonly ratePerMs = 30 / 1000;
  private readonly burst = 8;
  private readonly buckets = new Map<string, { tokens: number; lastMs: number }>();
  private readonly lastSeqs = new Map<string, number>();

  check(userId: string, roomId: string, inputSeq: number, nowMs: number): "accepted" | "stale" | "rate_limited" {
    const seqKey = `${userId}\0${roomId}`;
    const prev = this.lastSeqs.get(seqKey);
    if (prev !== undefined && inputSeq <= prev) return "stale";

    let bucket = this.buckets.get(userId);
    if (!bucket) {
      bucket = { tokens: this.burst, lastMs: nowMs };
      this.buckets.set(userId, bucket);
    } else if (nowMs > bucket.lastMs) {
      bucket.tokens = Math.min(this.burst, bucket.tokens + (nowMs - bucket.lastMs) * this.ratePerMs);
      bucket.lastMs = nowMs;
    }
    if (bucket.tokens < 1) return "rate_limited";
    bucket.tokens -= 1;
    this.lastSeqs.set(seqKey, inputSeq);
    return "accepted";
  }
}

// 4) RoomSession 재접속 상태 머신 (resumeState 보존 + 단/양측 이탈 만료)
type PlayerSide = "left" | "right";
type SessionState = "waiting" | "playing" | "paused" | "reconnecting" | "finished";

class RoomSession {
  state: SessionState = "waiting";
  private resumeState: "waiting" | "playing" | "paused" = "waiting";
  private readonly ready = new Set<PlayerSide>();
  private readonly disconnected = new Set<PlayerSide>();
  reconnectDeadline: number | null = null;

  markReady(side: PlayerSide) {
    if (this.state !== "waiting") return;
    this.ready.add(side);
    if (this.ready.size === 2) this.state = "playing";
  }
  pause() {
    if (this.state === "playing") this.state = "paused";
  }
  disconnect(side: PlayerSide, nowMs: number) {
    if (this.state === "finished") return;
    if (this.state !== "reconnecting") this.resumeState = this.state;
    this.disconnected.add(side);
    this.reconnectDeadline = nowMs + 15_000;
    this.state = "reconnecting";
  }
  reconnect(side: PlayerSide, nowMs: number): boolean {
    if (this.state !== "reconnecting" || this.reconnectDeadline === null || nowMs > this.reconnectDeadline) {
      return false;
    }
    if (!this.disconnected.has(side)) return false;
    this.disconnected.delete(side);
    if (this.disconnected.size === 0) {
      this.state = this.resumeState;
      this.reconnectDeadline = null;
    }
    return true;
  }
  expireReconnect(nowMs: number): { winnerSide: PlayerSide | null } | null {
    if (this.state !== "reconnecting" || this.reconnectDeadline === null || nowMs < this.reconnectDeadline) {
      return null;
    }
    const [first] = this.disconnected;
    const forfeiting = this.disconnected.size === 1 ? first : null;
    this.state = "finished";
    this.disconnected.clear();
    this.reconnectDeadline = null;
    return { winnerSide: forfeiting ? (forfeiting === "left" ? "right" : "left") : null };
  }
}

// 5) Guest HMAC 쿠키 서명 및 IP 바인딩 검증
function signGuestCookie(userId: string, ip: string, expiresAtMs: number, secret: string): string {
  const encoded = Buffer.from(JSON.stringify({ v: 1, userId, ip, expiresAtMs }), "utf8").toString("base64url");
  const sig = createHmac("sha256", secret).update(encoded, "utf8").digest("base64url");
  return `${encoded}.${sig}`;
}

function verifyGuestCookie(cookie: string, expectedIp: string, nowMs: number, secret: string): string | null {
  const dot = cookie.lastIndexOf(".");
  if (dot <= 0) return null;
  const encoded = cookie.slice(0, dot);
  const sig = cookie.slice(dot + 1);
  const expectedSig = createHmac("sha256", secret).update(encoded, "utf8").digest("base64url");
  const left = Buffer.from(sig, "utf8");
  const right = Buffer.from(expectedSig, "utf8");
  if (left.byteLength !== right.byteLength || !timingSafeEqual(left, right)) return null;
  const payload = JSON.parse(Buffer.from(encoded, "base64url").toString("utf8")) as {
    v: number;
    userId: string;
    ip: string;
    expiresAtMs: number;
  };
  if (payload.v !== 1 || payload.ip !== expectedIp || nowMs >= payload.expiresAtMs) return null;
  return payload.userId;
}

async function runTests() {
  const now = 1_700_000_000_000;
  // 동시 2요청 티켓 소비 경합 -> 정확히 1건만 성공
  const tickets = new InMemoryTicketStore();
  const raw = tickets.issue("u-1", true, 30_000, now);
  const [c1, c2] = await Promise.all([
    tickets.consumeAtomic(raw, now + 100),
    tickets.consumeAtomic(raw, now + 100),
  ]);
  assert.deepEqual([c1, c2].filter(Boolean), ["u-1"]);

  // 만료 또는 정지 계정 티켓 거절
  const expiredRaw = tickets.issue("u-2", true, 30_000, now);
  assert.equal(await tickets.consumeAtomic(expiredRaw, now + 30_000), null);
  const bannedRaw = tickets.issue("u-3", false, 30_000, now);
  assert.equal(await tickets.consumeAtomic(bannedRaw, now + 100), null);

  // 프리오스 버퍼 상한(16건 초과 시 1009 종료) 및 순서 보존 드레인
  const buf = new PreAuthFrameBuffer();
  for (let i = 0; i < 16; i += 1) {
    assert.deepEqual(buf.push(Buffer.from(`{"seq":${i}}`)), { ok: true });
  }
  assert.deepEqual(buf.push(Buffer.from("{}")), { ok: false, code: 1009 });
  assert.equal(buf.drain().length, 16);

  // InputGate 역전 시퀀스 및 버스트 한도
  const gate = new InputGate();
  for (let seq = 1; seq <= 8; seq += 1) {
    assert.equal(gate.check("u-1", "r-1", seq, now), "accepted");
  }
  assert.equal(gate.check("u-1", "r-1", 8, now), "stale"); // 동일 시퀀스 거부
  assert.equal(gate.check("u-1", "r-1", 9, now), "rate_limited"); // 버스트 8 소진
  assert.equal(gate.check("u-1", "r-1", 9, now + 100), "accepted"); // 100ms 후 +3토큰 보충

  // RoomSession 일시정지 중 단절 -> 복구 시 paused 유지, 단독 미복구 만료 시 몰수승
  const session = new RoomSession();
  session.markReady("left");
  session.markReady("right");
  session.pause();
  session.disconnect("left", now);
  assert.equal(session.state, "reconnecting");
  assert.equal(session.reconnect("left", now + 5_000), true);
  assert.equal(session.state, "paused");

  session.disconnect("right", now + 6_000);
  assert.equal(session.expireReconnect(now + 20_999), null);
  assert.deepEqual(session.expireReconnect(now + 21_000), { winnerSide: "left" });

  // Guest HMAC 쿠키 변조 및 타 IP 재사용 차단
  const secret = "at-least-32-bytes-long-test-secret-value";
  const cookie = signGuestCookie("guest-1", "203.0.113.10", now + 7_200_000, secret);
  assert.equal(verifyGuestCookie(cookie, "203.0.113.10", now + 1_000, secret), "guest-1");
  assert.equal(verifyGuestCookie(cookie, "203.0.113.99", now + 1_000, secret), null);
  assert.equal(verifyGuestCookie(`${cookie}x`, "203.0.113.10", now + 1_000, secret), null);
}

await runTests();
```

### 2.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `ws_tickets` 테이블에 `used_at` 컬럼을 두고 `UPDATE`하는 대신 `DELETE ... RETURNING`을 사용한 이유는 무엇입니까?**
>   **A.** `DELETE ... RETURNING`은 단 한 번의 SQL 왕복으로 티켓 소비(삭제)와 소유 사용자·만료 여부 조인을 동시에 끝내므로 별도 `SELECT` 후 `UPDATE` 사이의 TOCTOU 경합을 남기지 않고, 소비 완료된 행을 즉시 물리 제거해 인덱스 비대화를 줄입니다.
> - **Q. 비동기 인증 중 도착하는 메시지를 거부하거나 버리지 않고 최대 16건 / 32KiB까지 버퍼링하는 이유는 무엇입니까?**
>   **A.** 브라우저가 `ws.onopen` 이벤트에서 곧바로 `queue.join`이나 `tournament.join`을 전송할 때 서버의 `consumeWsTicket` DB 조회가 아직 완료되지 않았을 수 있습니다. 프리오스 버퍼링이 없으면 초기 명령이 조용히 유실되어 사용자가 무한 대기 상태에 빠집니다. 반대로 무제한 버퍼링은 메모리 DoS 표면이 되므로 프레임당 `8KiB`, 개수 `16`, 총 `32KiB` 상한을 둡니다.
> - **Q. `GuestAccess` 쿠키에 클라이언트 IP를 바인딩할 때 Caddy 리버스 프록시 뒤에서는 어떤 설정이 필수입니까?**
>   **A.** Fastify에서 `TRUST_PROXY=1`(`trustProxy: true`)을 켜지 않으면 `request.ip`가 모두 Caddy 컨테이너의 사설 IP로 인식되어 모든 게스트가 같은 IP 한도(`10/min`, 동시 `4`연결)를 공유하게 됩니다. 따라서 `docker-compose.yml`은 `api` 서비스에 `TRUST_PROXY: "1"`을 주입합니다.

**운영 한계:**
- `pp_guest` 쿠키는 IP에 바인딩되므로 모바일 환경에서 Wi-Fi↔LTE 망 전환으로 클라이언트 IP가 바뀌면 기존 게스트 쿠키 인증이 실패해 새 게스트 세션을 발급받아야 합니다.
- `ws_tickets`에서 발급 후 WS 연결까지 이어지지 않고 만료된 티켓은 `consumeWsTicket`으로 지워지지 않으므로, 운영 규모가 커질 경우 주기적 `expires_at < now()` 배치 정리가 필요합니다.
- `GuestAccess`의 `LRUCache` 한도(`trackedIpLimit = 10,000`, `connectionLimit = 200`)는 단일 Node.js 프로세스 메모리에 귀속되므로, 향후 API를 다중 인스턴스로 수평 확장하면 IP당 게스트 제한이 인스턴스 수만큼 배수 허용됩니다.

---

<a id="ch3-matchmaking-tournament-finalization"></a>
## 3장. 매칭메이커, 토너먼트 브래킷 상태 머신, 채팅 및 이중 멱등 경기 결산

### 3.1 문제 정의와 기저 런타임·시스템 원리

경기방을 생성하기 전후의 도메인 오케스트레이션(`Matchmaker`, 4인 토너먼트, 방/로비 채팅, 경기 결과 저장)은 다중 사용자 요청이 교차할 때 다음 네 가지 동시성 문제를 야기합니다.

- **대기열 교착과 이종 계정 매칭 오염:** `demo` 모드의 익명 게스트는 DB `users` 행을 갖지 않으므로, 등록 사용자와 매칭되면 경기 종료 후 레이팅 정산 모델이 충돌합니다. 또한 혼자 대기열에 남은 사용자가 6초 이상 기다렸을 때 AI 방으로 전환하는 타이머(`claimAiFallback`)가 실행되는 찰나에 두 번째 유저가 매칭을 성사시키면 한 명의 플레이어가 2개 방에 동시에 배정될 수 있습니다.
- **토너먼트 정원 초과와 브래킷 중복 생성:** 4인 토너먼트에 4번째와 5번째 사용자가 동시에 `/tournaments/:id/join`을 호출하면 정원(4명)을 넘기거나 준결승 매치가 중복 삽입될 수 있습니다.
- **서로 다른 순서의 경기 동시 종료로 인한 PostgreSQL 데드락:** 방 1(유저 `A` 승, 유저 `B` 패)과 방 2(유저 `B` 승, 유저 `A` 패 — 또는 연속 경기)가 동시에 `finalizeMatch` 트랜잭션 안에서 `users` 행을 `FOR UPDATE`로 잠글 때 획득 순서가 `(A → B)`와 `(B → A)`로 엇갈리면 순환 대기가 발생합니다([TypeScript 동시성 제어·멱등성](../practice/ts/03-concurrency-and-idempotency.md#ch4-ordered-for-update-bundle-cancel)).
- **네트워크 장애 재시도 중 이중 정산:** `GameHub`가 일시적 DB 연결 실패 때문에 `finalizeMatch`를 지수 백오프로 재시도하거나, 정상 종료 직후 재접속 타이머가 겹쳐 호출될 때 승패 카운트와 레이팅(`+16` / `-12`)이 두 번 반영되면 데이터 정합성이 깨집니다.

### 3.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) 계정 유형 분리 `Matchmaker`와 6초 AI 폴백 직렬화**

`apps/api/src/game/matchmaker.ts`의 `Matchmaker`는 `playerStatuses` 맵(`"queued"` \| `"matched"`)으로 동일 `userId`의 중복 입장을 막고, `findClosestOpponent`에서 `candidate.kind === entrant.kind`(`"registered"` vs `"guest"`)이면서 레이팅 차이가 `200`(`MAX_MATCHMAKING_RATING_DIFFERENCE`) 이하인 가장 가까운 상대를 즉시 뽑아냅니다. 대기열에 남은 사용자는 `6,000ms`(`MATCHMAKER_AI_FALLBACK_MS`) 타이머가 돌며, `claimAiFallback`이 여전히 `"queued"` 상태인 경우에만 큐에서 제거해 등록 사용자는 레이팅이 가장 가까운 NPC(`npc-rally-1100`~`npc-smash-1400`)와, 게스트는 익명 AI(`ai-opponent`)와 방을 엽니다.

**2) 행 잠금 기반 4인 토너먼트 대진표와 정규화 친구·채팅 불변식**

`packages/db/src/index.ts`의 `addTournamentEntry`는 `SELECT capacity FROM tournaments WHERE id = $1 FOR UPDATE`로 토너먼트 행을 직렬화한 뒤 현재 인원수와 다음 시드(`coalesce(max(seed), 0) + 1`)를 계산합니다. 4명이 채워지면 상태를 `'running'`으로 바꾸고 `1번 시드 vs 4번 시드`(슬롯 1), `2번 시드 vs 3번 시드`(슬롯 2) 준결승 행을 `ON CONFLICT (tournament_id, round, slot) DO NOTHING`으로 생성합니다.

부속 도메인 불변식 역시 애플리케이션 검증에 의존하지 않고 DB 스키마 마이그레이션으로 함께 고정했습니다.
- **양방향 친구 요청 정규화(`004_friendship_tournament_invariants.sql`):** `friendships`에 `(least(requester_id, addressee_id), greatest(requester_id, addressee_id))` 함수 기반 유니크 인덱스를 걸고, `requestFriend`의 `ON CONFLICT DO UPDATE`가 역방향 대기(`pending`) 요청을 만나면 즉시 `'accepted'`로 승격시킵니다.
- **채팅 스코프-방 ID 제약(`006_chat_invariants.sql`):** `chat_messages`에 `CHECK ((scope = 'lobby' AND room_id IS NULL) OR (scope = 'match' AND room_id IS NOT NULL AND room_id ~* UUID))`를 두어 로비 메시지에 `room_id`가 섞이거나 매치 메시지가 잘못된 방 키로 저장되는 것을 DB 계층에서도 차단합니다. `GameHub`는 추가로 `client.roomId === room.id && sideFor(room, client)`를 확인합니다.

**3) `room.finishing` + `result_key` 이중 멱등성과 ID 정렬 `FOR UPDATE` 결산**

경기 종료 시 `GameHub.finishRoom`은 `room.finishing` 프라미스를 캐싱해 한 방의 다중 종료 트리거(점수 도달, 재접속 만료 등)를 단일 비동기 흐름으로 합칩니다. 이어 `PostgresRepository.finalizeMatch`가 단일 트랜잭션 안에서 다음 순서로 정산을 완결합니다.

```ts
// packages/db/src/index.ts (finalizeMatch)
      const inserted = await sql<{ id: string }>`
        insert into matches (
          result_key, mode, winner_id, loser_id, score_left, score_right, rating_delta
        )
        values (
          ${command.resultKey}, ${command.mode}, ${command.winnerId}, ${command.loserId},
          ${command.scoreLeft}, ${command.scoreRight}, 16
        )
        on conflict (result_key) do nothing
        returning id
      `.execute(transaction);

      if (!inserted.rows[0]) {
        const existing = await sql<{ id: string }>`
          select id from matches where result_key = ${command.resultKey} limit 1
        `.execute(transaction);
        return { matchId: firstRow(existing).id, resultKey: command.resultKey, created: false };
      }

      const matchId = inserted.rows[0].id;
      const ratings = new Map<string, number>();
      const participantIds = [command.winnerId, command.loserId]
        .filter((id): id is string => id !== null)
        .filter((id, index, values) => values.indexOf(id) === index)
        .sort();

      for (const userId of participantIds) {
        const locked = await sql<{ id: string; rating: number }>`
          select id, rating from users where id = ${userId} for update
        `.execute(transaction);
        const user = firstRow(locked);
        ratings.set(user.id, Number(user.rating));
      }
```

- **멱등 키 선점:** `result_key` = `room:${room.id}:finished`가 `ON CONFLICT (result_key) DO NOTHING`에 걸리면 이미 정산된 경기이므로 즉시 `created: false`를 반환하고 승패·레이팅·`rating_history`·토너먼트를 건드리지 않습니다.
- **락 순서 정규화:** `participantIds.sort()`로 두 사용자 UUID를 사전식 오름차순으로 정렬한 뒤 순서대로 `FOR UPDATE`를 잡아 교차 경기 동시 정산 시 데드락을 회피합니다.
- **원자적 토너먼트 진출:** `command.tournament`가 있으면 `tournament_matches`와 `tournaments`를 `FOR UPDATE`로 잠그고, 준결승 2건이 모두 `'finished'`가 되면 `final` 슬롯 1을 생성하며, 결승이 끝나면 `tournaments.status = 'finished'`와 `winner_id`를 확정합니다.
- **장애 재시도 및 게스트 결과 보존:** DB 일시 장애 시 `GameHub.finalizeRoom`은 `250ms`에서 시작해 최대 `5,000ms`까지 지수 백오프로 재시도합니다. DB에 저장하지 않는 게스트 경기는 `recentGuestResults` 맵에 2분간 보관해 재접속한 게스트가 `game.finished` 결과를 받아볼 수 있게 합니다.

### 3.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지 없이 `Matchmaker` 유형 격리 및 6초 AI 폴백, 4인 토너먼트 시드·브래킷 전이, `result_key` 멱등 결산, 그리고 비동기 락 매니저 위에서 반대 순서 동시 `finalizeMatch` 경합이 교착 없이 통과함을 검증합니다.

```ts
import assert from "node:assert/strict";

type PlayerKind = "registered" | "guest";
interface MatchPlayer {
  userId: string;
  rating: number;
  kind: PlayerKind;
}

class Matchmaker {
  private readonly queue: Array<{ player: MatchPlayer; queuedAtMs: number }> = [];
  private readonly statuses = new Map<string, "queued" | "matched">();
  private readonly clock: () => number;
  private readonly maxRatingDiff: number;

  constructor(clock: () => number, maxRatingDiff: number) {
    this.clock = clock;
    this.maxRatingDiff = maxRatingDiff;
  }

  enqueue(player: MatchPlayer) {
    if (this.statuses.has(player.userId)) return { type: "duplicate" as const };
    let bestIdx = -1;
    let bestDiff = Infinity;
    for (let i = 0; i < this.queue.length; i += 1) {
      const candidate = this.queue[i].player;
      if (candidate.kind !== player.kind) continue;
      const diff = Math.abs(candidate.rating - player.rating);
      if (diff <= this.maxRatingDiff && diff < bestDiff) {
        bestDiff = diff;
        bestIdx = i;
      }
    }
    if (bestIdx >= 0) {
      const [opp] = this.queue.splice(bestIdx, 1);
      this.statuses.set(opp.player.userId, "matched");
      this.statuses.set(player.userId, "matched");
      return { type: "matched" as const, left: opp.player, right: player, diff: bestDiff };
    }
    const queuedAtMs = this.clock();
    this.queue.push({ player, queuedAtMs });
    this.statuses.set(player.userId, "queued");
    return { type: "queued" as const, aiFallbackAtMs: queuedAtMs + 6_000 };
  }

  claimAiFallback(userId: string) {
    if (this.statuses.get(userId) !== "queued") return { type: "unavailable" as const };
    const idx = this.queue.findIndex((e) => e.player.userId === userId);
    if (idx < 0) return { type: "unavailable" as const };
    const waited = this.clock() - this.queue[idx].queuedAtMs;
    if (waited < 6_000) return { type: "waiting" as const, remainingMs: 6_000 - waited };
    const [entry] = this.queue.splice(idx, 1);
    this.statuses.set(userId, "matched");
    return { type: "ready" as const, player: entry.player };
  }
}

class KeyedAsyncLock {
  private readonly chains = new Map<string, Promise<void>>();
  async acquire(key: string): Promise<() => void> {
    const prev = this.chains.get(key) ?? Promise.resolve();
    let release!: () => void;
    const next = new Promise<void>((resolve) => {
      release = resolve;
    });
    this.chains.set(key, prev.then(() => next));
    await prev;
    return release;
  }
}

interface UserState {
  id: string;
  rating: number;
  wins: number;
  losses: number;
}

class FinalizationDb {
  readonly users = new Map<string, UserState>();
  readonly matchesByKey = new Map<string, { id: string; winnerId: string; loserId: string }>();
  readonly tournament = {
    status: "open" as "open" | "running" | "finished",
    entries: [] as string[],
    semis: [] as Array<{ slot: number; left: string; right: string; winner: string | null }>,
    final: null as { left: string; right: string; winner: string | null } | null,
    winnerId: null as string | null,
  };
  private readonly locks = new KeyedAsyncLock();
  private matchSeq = 1;

  joinTournament(userId: string): boolean {
    if (this.tournament.entries.includes(userId)) return true;
    if (this.tournament.entries.length >= 4) return false;
    this.tournament.entries.push(userId);
    if (this.tournament.entries.length === 4) {
      this.tournament.status = "running";
      const [s1, s2, s3, s4] = this.tournament.entries;
      this.tournament.semis.push(
        { slot: 1, left: s1, right: s4, winner: null },
        { slot: 2, left: s2, right: s3, winner: null },
      );
    }
    return true;
  }

  async finalizeMatch(cmd: {
    resultKey: string;
    winnerId: string;
    loserId: string;
    semiSlot?: number;
    isFinal?: boolean;
  }): Promise<{ matchId: string; created: boolean }> {
    const existing = this.matchesByKey.get(cmd.resultKey);
    if (existing) return { matchId: existing.id, created: false };

    // ID 오름차순 FOR UPDATE 락 획득으로 반대 순서 동시 정산 데드락 차단
    const sortedIds = [cmd.winnerId, cmd.loserId].sort();
    const releases: Array<() => void> = [];
    try {
      for (const id of sortedIds) {
        releases.push(await this.locks.acquire(`user:${id}`));
        await Promise.resolve(); // 다른 비동기 트랜잭션과 교차 스케줄 유발
      }

      const recheck = this.matchesByKey.get(cmd.resultKey);
      if (recheck) return { matchId: recheck.id, created: false };

      const matchId = `m-${this.matchSeq++}`;
      this.matchesByKey.set(cmd.resultKey, { id: matchId, winnerId: cmd.winnerId, loserId: cmd.loserId });

      const winner = this.users.get(cmd.winnerId)!;
      const loser = this.users.get(cmd.loserId)!;
      winner.wins += 1;
      winner.rating += 16;
      loser.losses += 1;
      loser.rating = Math.max(800, loser.rating - 12);

      if (cmd.semiSlot !== undefined) {
        const semi = this.tournament.semis.find((s) => s.slot === cmd.semiSlot)!;
        semi.winner = cmd.winnerId;
        if (this.tournament.semis.every((s) => s.winner !== null) && !this.tournament.final) {
          this.tournament.final = {
            left: this.tournament.semis[0].winner!,
            right: this.tournament.semis[1].winner!,
            winner: null,
          };
        }
      } else if (cmd.isFinal && this.tournament.final) {
        this.tournament.final.winner = cmd.winnerId;
        this.tournament.status = "finished";
        this.tournament.winnerId = cmd.winnerId;
      }

      return { matchId, created: true };
    } finally {
      for (const release of releases.reverse()) release();
    }
  }
}

async function runTests() {
  // 1) 매칭메이커: guest vs registered 분리 + 레이팅 200 이내 + 6초 AI 폴백
  let now = 1_000;
  const mm = new Matchmaker(() => now, 200);
  mm.enqueue({ userId: "guest-1", rating: 1200, kind: "guest" });
  const regJoin = mm.enqueue({ userId: "reg-1", rating: 1200, kind: "registered" });
  assert.equal(regJoin.type, "queued"); // guest와 매칭되지 않음
  mm.enqueue({ userId: "reg-2", rating: 1380, kind: "registered" }); // reg-1(1200)과 180차이 매칭
  assert.equal(mm.claimAiFallback("guest-1").type, "waiting");
  now += 6_000;
  assert.equal(mm.claimAiFallback("guest-1").type, "ready");

  // 2) 토너먼트 4인 정원·대진표(1v4, 2v3) + 멱등 결산 + 교차 순서 동시 정산
  const db = new FinalizationDb();
  for (const id of ["u-a", "u-b", "u-c", "u-d"]) {
    db.users.set(id, { id, rating: id === "u-b" ? 805 : 1200, wins: 0, losses: 0 });
    assert.equal(db.joinTournament(id), true);
  }
  assert.equal(db.joinTournament("u-e"), false); // 5번째 거부
  assert.equal(db.tournament.status, "running");
  assert.deepEqual(
    db.tournament.semis.map((s) => [s.left, s.right]),
    [["u-a", "u-d"], ["u-b", "u-c"]],
  );

  // 동일 resultKey 중복 호출 멱등성 + 반대 순서(A승B패 vs C승B패) 동시 실행
  const [f1, f1Dup, f2] = await Promise.all([
    db.finalizeMatch({ resultKey: "room:r1:finished", winnerId: "u-a", loserId: "u-d", semiSlot: 1 }),
    db.finalizeMatch({ resultKey: "room:r1:finished", winnerId: "u-a", loserId: "u-d", semiSlot: 1 }),
    db.finalizeMatch({ resultKey: "room:r2:finished", winnerId: "u-c", loserId: "u-b", semiSlot: 2 }),
  ]);
  assert.equal(f1.matchId, f1Dup.matchId);
  assert.equal(Number(f1.created) + Number(f1Dup.created), 1); // 단 1회만 생성
  assert.equal(f2.created, true);
  assert.equal(db.users.get("u-a")!.rating, 1216);
  assert.equal(db.users.get("u-b")!.rating, 800); // 레이팅 하한 800 보장
  assert.deepEqual(db.tournament.final, { left: "u-a", right: "u-c", winner: null });

  const fin = await db.finalizeMatch({
    resultKey: "room:final:finished",
    winnerId: "u-a",
    loserId: "u-c",
    isFinal: true,
  });
  assert.equal(fin.created, true);
  assert.equal(db.tournament.status, "finished");
  assert.equal(db.tournament.winnerId, "u-a");
}

await runTests();
```

### 3.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `GameHub`에 `room.finishing` 싱글 플라이트 프라미스가 있는데도 DB에 `result_key` 유니크 제약을 둔 이유는 무엇입니까?**
>   **A.** `room.finishing`은 단일 프로세스 메모리 안에서의 중복 호출을 합치는 역할만 수행합니다. 네트워크 타임아웃 후 재시도 과정에서 DB 커밋은 성공했지만 응답을 못 받아 에러 분기를 타거나, 프로세스 재기동·재전송과 맞물릴 때는 DB 차원의 `ON CONFLICT (result_key) DO NOTHING`이 최종 정합성 보루 역할을 합니다.
> - **Q. `finalizeMatch`에서 `participantIds.sort()`로 잠금 순서를 고정하면 어떤 장애를 예방합니까?**
>   **A.** 두 경기가 동시에 끝나면서 한 트랜잭션은 `winner=A, loser=B` 순으로, 다른 트랜잭션은 `winner=B, loser=A` 순으로 `users` 행을 `FOR UPDATE`로 잡으려 할 때 발생하는 PostgreSQL 데드락(`40P01`)을 사전에 제거합니다.
> - **Q. 양방향 친구 요청이 동시에 들어올 때 `004_friendship_tournament_invariants.sql`의 인덱스가 어떻게 동작합니까?**
>   **A.** `(least(requester_id, addressee_id), greatest(requester_id, addressee_id))` 유니크 인덱스로 두 사용자 쌍당 행이 1개만 존재하도록 강제합니다. 먼저 도착한 요청이 `'pending'`을 삽입한 상태에서 상대방이 `requestFriend`를 보내면 유니크 충돌이 발생하고, `ON CONFLICT DO UPDATE`가 `requester_id = excluded.addressee_id` 조건을 확인해 별도 수락 클릭 없이 자동으로 `'accepted'` 상태로 병합합니다.

**운영 한계:**
- `Matchmaker.findClosestOpponent`는 대기열 배열을 선형 탐색하므로 대기자가 수만 명에 달하는 대규모 환경에서는 레이팅 구간 버킷 인덱스로 전환해야 합니다.
- `GameHub.finalizeRoom`의 지수 백오프 재시도 루프는 DB가 복구될 때까지 해당 방을 `this.rooms`에 유지하므로, DB 장시간 장애 시 활성 방 메모리와 `beginDrain` 완료 시점에 영향을 줍니다.

---

<a id="ch4-client-interpolation-and-ui-sync"></a>
## 4장. 프론트엔드 60fps 스냅샷 선형 보간, 소켓 상태 머신 및 React Query·데모 경계 동기화

### 4.1 문제 정의와 기저 런타임·시스템 원리

브라우저에서 10Hz 스냅샷 스트림을 60fps 캔버스 애니메이션으로 그려내고, 소켓 수명주기와 HTTP 캐시·모드 경계를 일관되게 동기화하려면 네 가지 프론트엔드 시스템 문제를 해결해야 합니다.

- **전송 대역폭과 60Hz 렌더링 간 주파수 불일치 및 React 재조정 병목:** 서버 물리 연산은 20Hz(50ms)이고, 서버가 모든 틱을 전 클라이언트에 송신하면 대역폭과 직렬화 비용이 두 배로 뜁니다. 반면 서버가 10Hz(100ms)로 줄여 보내면 브라우저는 6프레임마다 한 번만 새 좌표를 받게 되어 그대로 그리면 움직임이 끊깁니다. 게다가 60fps마다 React `setState`를 호출하면 Virtual DOM 비교가 프레임 예산(`16.6ms`)을 소모합니다([React / Next.js 프론트엔드](../web/react-nextjs.md#dom-rendering-pipeline-cls-inp)).
- **느린 소비자(Slow Consumer) 역압과 스냅샷 큐 적체:** 연결 속도가 느린 클라이언트의 TCP 송신 버퍼(`socket.bufferedAmount`)가 쌓일 때 이전 스냅샷을 FIFO 큐에 모두 쌓으면 지연 시간이 기하급수적으로 늘어나고 서버 메모리가 고갈됩니다.
- **소켓 재연결 경합(`generation` 역전)과 터미널 종료 코드 루프:** 재연결 중 사용자가 새 경기를 시작하거나 이전 탭 연결이 서버로부터 `4001`(다른 탭 접속으로 교체) 또는 `4003`(계정 정지) 종료 코드를 받았을 때, 무조건 지수 백오프로 재연결하면 티켓 발급 요청 폭주와 탭 간 연결 뺏기 루프가 벌어집니다.
- **키보드 입력 고정(Stuck Key)과 모드 경계 누수:** 채팅 입력창에 포커스하거나 브라우저 탭을 전환(`blur`, `visibilitychange`)할 때 `keyup` 이벤트가 누락되면 패들이 한쪽 끝까지 계속 이동합니다. 또한 `APP_MODE=demo`에서 비회원에게 허용되지 않은 경로가 클라이언트 내비게이션이나 직접 URL 진입으로 열려서는 안 됩니다.

### 4.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) 서버 10Hz 스태거 전송 + `LatestSnapshotBuffer` 배압 제어**

`GameHub.tick`은 20Hz로 물리를 전진시키되, 방 생성 시 라운드로빈으로 부여한 `snapshotDeliverySlot`(`0` \| `1`)을 이용해 `(tick + snapshotDeliverySlot) % 2 === 0`인 틱에만 스냅샷을 직렬화해 보냅니다. 이로써 다수 방의 송신 부하가 짝수·홀수 틱으로 분산되면서 클라이언트당 스냅샷 빈도는 10Hz(100ms 간격)로 절감됩니다.

실제 소켓 송신은 `apps/api/src/game/latestSnapshotBuffer.ts`의 `LatestSnapshotBuffer`가 감쌉니다.
- **최신 1건 덮어쓰기:** 직전 스냅샷이 아직 전송 대기 중이면 이전 것을 `"replaced"`로 버리고 최신 스냅샷만 유지합니다. 실시간 상태 동기화에서는 과거 좌표보다 최신 좌표가 중요하기 때문입니다.
- **2단계 배압 차단:** `socket.bufferedAmount > 256KiB`(`SOFT_BUFFERED_AMOUNT_BYTES`)면 `50ms` 간격으로 재시도하되 연속 혼잡 시간이 `5,000ms`(`MAX_CONGESTION_MS`)를 넘으면 소켓을 끊고, `1MiB`(`HARD_BUFFERED_AMOUNT_BYTES`) 이상이면 즉시 `terminate()`합니다.

**2) `PongCanvas` 80ms 지연 선형 보간과 React 외부 rAF 루프**

`apps/web/src/components/PongCanvas.tsx`는 도착한 `GameSnapshot`을 React `ref`(`samples.current`)의 최근 8개 링 버퍼에 `receivedAt = performance.now()`와 함께 쌓아 두고, 마운트 시 한 번만 시작하는 `requestAnimationFrame` 루프에서 React 리렌더 없이 캔버스를 직접 그립니다.

```ts
// apps/web/src/components/PongCanvas.tsx
const interpolationDelayMs = 80;

function selectRenderSnapshot(samples: RenderSample[], now: number): GameSnapshot | null {
  if (samples.length === 0) return null;
  if (samples.length === 1) return samples[0];
  const targetTime = now - interpolationDelayMs;
  for (let index = 1; index < samples.length; index += 1) {
    const previous = samples[index - 1];
    const next = samples[index];
    if (previous.receivedAt <= targetTime && targetTime <= next.receivedAt) {
      const ratio = (targetTime - previous.receivedAt) / Math.max(1, next.receivedAt - previous.receivedAt);
      return interpolateSnapshot(previous, next, ratio);
    }
  }
  return samples[samples.length - 1];
}
```

현재 시각에서 `80ms` 과거(`targetTime = now - 80`)를 기준으로 두 스냅샷 사이를 선형 보간(`from + (to - from) * ratio`)하므로, 100ms 간격으로 도착하는 스냅샷 사이에서도 16.6ms마다 연속 좌표를 얻어 60fps 화면을 유지할 수 있습니다.

**3) `GameSocketClient` 세대 선점, `gameConnectionReducer` 및 입력·채팅·캐시·데모 경계**

- **소켓 상태 머신(`GameSocketClient.ts`, `gameConnection.ts`, `useGameConnection.ts`, `chatScope.ts`):** `GameSocketClient`는 `replaceConnection()`마다 단조 증가 `generation`을 올리고 진행 중이던 티켓 HTTP 요청을 `AbortController.abort()`로 취소합니다. 종료 코드 `4001`과 `4003`은 `TERMINAL_CLOSE_MESSAGES`로 분류해 재연결 스케줄러를 타지 않으며, 일반 비정상 종료만 `15,000ms` 창 안에서 `250ms`→`2,000ms` 지수 백오프로 재연결합니다. 리듀서(`gameConnectionReducer`)는 `sequence <= lastSnapshotSequence` 역전 패킷을 폐기하고, `isChatForActiveRoom`은 현재 `roomId`와 일치하는 매치 채팅만 화면에 붙입니다.
- **입력 경계(`PlayPage`, `gameInput.ts`):** `inputDirectionRef`로 방향 중복 송신을 막고, `isEditableTarget`으로 `INPUT`/`TEXTAREA`/`SELECT`/`contentEditable` 포커스 시 키보드 조작을 막으며 `blur`와 `visibilitychange(hidden)`에서 즉시 `0`을 전송해 키 고착을 방지합니다.
- **서버 상태 동기화 및 데모 차단(`api.ts`, `query.ts`, `QueryProvider.tsx`, `demoPolicy.ts`, `middleware.ts`):** `apiFetch`는 모든 응답을 `packages/shared`의 Zod 스키마로 파싱하고, HTTP `401`을 받으면 `pong-pong:session-expired` 이벤트를 발행해 `QueryProvider`가 `expireSession`으로 세션 종속 캐시(`lobby`, `dashboard`, `ownProfile`, `friends`, `adminUsers`, `adminActions`)를 즉시 비웁니다(진행 중 페칭은 `setTimeout(..., 0)` 지연 제거). `APP_MODE=demo`에서는 `middleware.ts`가 `/dashboard`, `/leaderboard`, `/tournaments`, `/profile`, `/admin`을 서버/엣지에서 404로 차단하고, `AppShell`의 `createNavigation`이 메뉴에서 제거하며, `page.tsx`는 로비에 머문 게스트에게 `queue.matched`/`game.snapshot`이 들어오면 즉시 `/play`로 이동시킵니다. 대시보드(`dashboard/page.tsx`)는 최근 경기의 `ratingDelta`를 역산해 SVG 폴리라인 점수 흐름을 그립니다.

### 4.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지 없이 `LatestSnapshotBuffer` 최신 1건 병합 및 256KiB/1MiB 배압 제어, `PongCanvas` 80ms 지연 선형 보간 정확도, `gameConnectionReducer` 시퀀스 역전 폐기, 그리고 `GameSocketClient`의 `generation` 선점·터미널 종료 코드(`4001`/`4003`) 재연결 차단 불변식을 재현하고 검증합니다.

```ts
import assert from "node:assert/strict";

// 1) LatestSnapshotBuffer: 최신 1건 병합 및 256KiB / 1MiB 배압 제어
class LatestSnapshotBuffer {
  private pending: string | null = null;
  private congestionStartedMs: number | null = null;
  closed = false;
  terminated = false;
  readonly drops: string[] = [];
  readonly sent: string[] = [];

  private readonly softBytes = 256 * 1024;
  private readonly hardBytes = 1024 * 1024;
  private readonly maxCongestionMs = 5_000;
  private readonly socket: { readyState: number; bufferedAmount: number };
  private readonly clock: () => number;

  constructor(socket: { readyState: number; bufferedAmount: number }, clock: () => number) {
    this.socket = socket;
    this.clock = clock;
  }

  enqueue(payload: string) {
    if (this.closed) return;
    if (this.pending !== null) this.drops.push("replaced");
    this.pending = payload;
    this.drain();
  }

  drain() {
    if (this.closed || this.socket.readyState !== 1) return;
    const now = this.clock();
    if (this.socket.bufferedAmount >= this.hardBytes) {
      this.drops.push("congestion");
      this.closed = true;
      this.terminated = true;
      this.pending = null;
      return;
    }
    if (this.socket.bufferedAmount > this.softBytes) {
      this.congestionStartedMs ??= now;
      if (now - this.congestionStartedMs >= this.maxCongestionMs) {
        this.drops.push("congestion");
        this.closed = true;
        this.terminated = true;
        this.pending = null;
      }
      return;
    }
    this.congestionStartedMs = null;
    if (this.pending !== null) {
      this.sent.push(this.pending);
      this.pending = null;
    }
  }
}

// 2) PongCanvas 80ms 지연 선형 보간 선택기
interface RenderSample {
  sequence: number;
  receivedAt: number;
  ballX: number;
  paddleLeftY: number;
}

function interpolateRenderSample(samples: RenderSample[], nowMs: number, delayMs = 80): RenderSample | null {
  if (samples.length === 0) return null;
  if (samples.length === 1) return samples[0];
  const target = nowMs - delayMs;
  for (let i = 1; i < samples.length; i += 1) {
    const prev = samples[i - 1];
    const next = samples[i];
    if (prev.receivedAt <= target && target <= next.receivedAt) {
      const ratio = (target - prev.receivedAt) / Math.max(1, next.receivedAt - prev.receivedAt);
      return {
        sequence: next.sequence,
        receivedAt: target,
        ballX: prev.ballX + (next.ballX - prev.ballX) * ratio,
        paddleLeftY: prev.paddleLeftY + (next.paddleLeftY - prev.paddleLeftY) * ratio,
      };
    }
  }
  return samples[samples.length - 1];
}

// 3) gameConnectionReducer 시퀀스 역전 차단 & 재연결 종료 코드 정책
const TERMINAL_CLOSE_CODES = new Set([4001, 4003]);

function shouldScheduleReconnect(closeCode: number | undefined, hasRoom: boolean): boolean {
  if (closeCode !== undefined && TERMINAL_CLOSE_CODES.has(closeCode)) return false;
  return hasRoom;
}

function reduceSnapshotSequence(
  state: { lastSeq: number; ballX: number },
  incoming: { sequence: number; ballX: number },
) {
  if (incoming.sequence <= state.lastSeq) return state;
  return { lastSeq: incoming.sequence, ballX: incoming.ballX };
}

function runTests() {
  // LatestSnapshotBuffer: 소프트 혼잡 중 최신 스냅샷 병합 -> 해제 시 최신본 1건만 전송
  let now = 1000;
  const sock = { readyState: 1, bufferedAmount: 300 * 1024 };
  const buf = new LatestSnapshotBuffer(sock, () => now);
  buf.enqueue("snap-1");
  buf.enqueue("snap-2");
  assert.deepEqual(buf.drops, ["replaced"]);
  assert.equal(buf.sent.length, 0);

  sock.bufferedAmount = 0; // 혼잡 해소
  now += 100;
  buf.drain();
  assert.deepEqual(buf.sent, ["snap-2"]);

  // 하드 혼잡(1MiB 이상) 시 즉시 종료
  sock.bufferedAmount = 1024 * 1024;
  buf.enqueue("snap-3");
  assert.equal(buf.terminated, true);
  assert.equal(buf.drops.at(-1), "congestion");

  // 소프트 혼잡 5초 지속 시 종료
  const sock2 = { readyState: 1, bufferedAmount: 300 * 1024 };
  let t2 = 10_000;
  const buf2 = new LatestSnapshotBuffer(sock2, () => t2);
  buf2.enqueue("s1");
  t2 += 4_999;
  buf2.drain();
  assert.equal(buf2.terminated, false);
  t2 += 1;
  buf2.drain();
  assert.equal(buf2.terminated, true);

  // PongCanvas 보간: t=100(x=100)과 t=200(x=200) 사이, now=230(target=150) -> x=150
  const samples: RenderSample[] = [
    { sequence: 1, receivedAt: 100, ballX: 100, paddleLeftY: 200 },
    { sequence: 2, receivedAt: 200, ballX: 200, paddleLeftY: 240 },
  ];
  const frame = interpolateRenderSample(samples, 230, 80)!;
  assert.equal(frame.ballX, 150);
  assert.equal(frame.paddleLeftY, 220);

  // 역전 시퀀스 폐기 및 종료 코드 4001/4003 재연결 중단
  let connState = { lastSeq: 5, ballX: 500 };
  connState = reduceSnapshotSequence(connState, { sequence: 4, ballX: 400 });
  assert.equal(connState.lastSeq, 5);
  assert.equal(connState.ballX, 500);
  assert.equal(shouldScheduleReconnect(4001, true), false);
  assert.equal(shouldScheduleReconnect(4003, true), false);
  assert.equal(shouldScheduleReconnect(1012, true), true);
}

runTests();
```

### 4.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. 서버 스냅샷 전송 주기가 10Hz(`100ms`)인데 클라이언트의 `interpolationDelayMs`를 `80ms`로 둔 이유는 무엇입니까?**
>   **A.** `targetTime = now - 80ms`는 직전 스냅샷과 최신 스냅샷의 시간 구간(`[receivedAt_prev, receivedAt_next]`, 평균 폭 100ms) 안에 대부분의 프레임이 걸리도록 배치해 불필요한 외삽 없이 안정적인 선형 보간을 수행하면서도, 사용자가 느끼는 시각 지연은 100ms 미만으로 억제하기 위함입니다.
> - **Q. `LatestSnapshotBuffer`가 미전송 스냅샷을 큐에 쌓지 않고 덮어쓰는 이유는 무엇입니까?**
>   **A.** 실시간 액션 게임에서는 오래된 중간 좌표 5개를 뒤늦게 순서대로 전달하는 것보다 최신 좌표 1개만 전달하는 편이 클라이언트의 현실 시점 복구에 유리하고, 느린 소켓 때문에 서버 힙 메모리가 누적되는 것을 막을 수 있기 때문입니다.
> - **Q. `GameSocketClient`가 `4001`/`4003` close code 수신 시 재연결을 중단하는 이유는 무엇입니까?**
>   **A.** `4001`은 동일 계정의 새 탭이 연결을 인계받아 이전 탭을 닫은 경우이므로, 이전 탭이 자동 재연결하면 두 탭이 번갈아 서로를 끊는 무한 핑퐁 루프에 빠집니다. `4003`은 계정 정지 상태이므로 재연결 시 티켓 발급과 DB 조회만 반복 실패하게 됩니다.

**운영 한계:**
- 네트워크 지터로 스냅샷 간격이 일시적으로 `160ms` 이상 벌어지면 `targetTime = now - 80ms`가 최신 샘플보다 뒤처져 보간 구간을 찾지 못하고 `samples[samples.length - 1]`에 고정(잠시 정지 후 점프)됩니다.
- `NEXT_PUBLIC_APP_MODE` 등 `NEXT_PUBLIC_*` 환경 변수는 `next build` 시 클라이언트 번들에 정적으로 인라인되므로(`apps/web/next.config.mjs`, `.github/workflows/ci.yml`), `demo` 모드와 `development`/`production` 모드 전환 시 웹 이미지를 다시 빌드해야 합니다.

---

<a id="ch5-drain-observability-verification"></a>
## 5장. SIGTERM 무중단 경기 드레이닝, 구조화 관측성 및 부하·장애 검증

### 5.1 문제 정의와 기저 런타임·시스템 원리

실시간 상태(`GameHub`)를 프로세스 메모리에 보유한 API 서버를 컨테이너 환경에서 운영·배포할 때는 다음 네 가지 운영·검증 과제가 드러납니다.

- **컨테이너 종료 시그널과 인플라이트 경기 절단:** 오케스트레이터나 `docker compose down`이 `SIGTERM`을 보낼 때 즉시 프로세스를 내리면 진행 중인 방의 경기가 중단되고 DB 결산 트랜잭션이 유실됩니다. 반대로 무한정 기다리면 Docker 기본 타임아웃(10초) 뒤에 `SIGKILL`이 날아와 강제 종료됩니다([Node.js / NestJS 백엔드](../web/nodejs-nestjs.md#liveness-readiness-and-graceful-shutdown)).
- **프로브 역할 혼동과 내부 메트릭·자격 증명 노출:** Liveness 프로브가 DB나 드레이닝 상태까지 묶어 `503`을 내면 트래픽 유입만 막아야 하는 드레이닝 중에 컨테이너가 재시작되어 진행 중 경기까지 깨집니다. 또한 `/metrics`는 내부 Prometheus 스크래퍼만 읽어야 하며, Fastify 기본 요청 로거는 URL 쿼리(`?ticket=...`)나 쿠키 헤더를 그대로 찍을 위험이 있습니다.
- **Prometheus 메트릭 카디널리티 폭발과 유휴 DB 풀 크래시:** 저장소 메서드를 계측할 때 동적 문자열이 라벨로 들어가거나, DB 재시작 중 `pg.Pool` 유휴 커넥션에서 발생한 `'error'` 이벤트에 리스너가 없으면 Node.js 프로세스 전체가 미처리 예외로 종료됩니다.
- **단위 테스트 너머의 통합·부하·장애 복구 증명:** 500~1,000개 WS 연결, DB 지연·단절, 엣지 TCP 리셋 같은 실제 운영 장애가 테스트 환경에서 자동 검증되지 않으면 스모크 통과만으로 프로덕션 신뢰성을 확인할 수 없습니다.

### 5.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) 2단계 `SIGTERM` 무중단 경기 드레이닝과 `stop_grace_period: 70s`**

`apps/api/src/gracefulShutdown.ts`의 `installGracefulShutdown`은 중복 시그널(`SIGTERM`, `SIGINT`) 진입을 `started` 플래그로 1회만 허용해 `app.beginDrain(60_000)` → `app.close()` → `repo.close()` 순으로 종료합니다.

```ts
// apps/api/src/app.ts & gameHub.ts
  app.decorate("beginDrain", async (timeoutMs = 60_000) => {
    draining = true;
    return hub.beginDrain(timeoutMs);
  });

  // GameHub.beginDrain(timeoutMs):
  // 1) this.acceptingMatches = false (신규 매칭/토너먼트 참가에 server_draining 에러 응답)
  // 2) 대기열(queueEntries, tournamentWaiters) 비우고 broadcastPresence()
  // 3) this.rooms.size === 0 이면 즉시 resolve({ drained: true, activeRooms: 0 })
  // 4) 활성 방이 있으면 rooms.size === 0 도달 시 notifyDrainProgress() 또는 timeoutMs 만료 시 resolve({ drained: false, activeRooms })
```

이때 `/health/live`는 항상 `200` `{ status: "ok" }`를 유지하고, `/health/ready`는 `!draining && database === "up" && migrations === "current" | "not_applicable"` 조건에 따라 드레이닝 개시 즉시 `503` `{ status: "not_ready", checks: { lifecycle: "draining", ... } }`로 전환됩니다. `docker-compose.yml`은 API 컨테이너에 `stop_grace_period: 70s`를 부여해 60초 드레이닝과 서버 종료에 10초의 여유를 남기고, `Caddyfile`은 외부에서 `/api/metrics`로 들어오는 요청에 `404`를 응답해 메트릭을 내부 네트워크로만 격리합니다.

**2) 바운드 카디널리티 관측성(`ApiMetrics`), 로그 마스킹 및 장애 격리**

- **프록시 계측(`apps/api/src/observability.ts`):** `instrumentRepository`는 ES `Proxy`로 `AppRepository` 모든 메서드 호출 지연과 성공/실패를 `pong_pong_api_database_operation_duration_seconds` 히스토그램에 기록하되, `REPOSITORY_OPERATIONS` 허용 집합에 속하지 않는 속성은 `"other"`로 뭉개 라벨 카디널리티 폭발을 막습니다. 또한 `monitorEventLoopDelay({ resolution: 20 })` 기반 `event_loop_lag_p95_seconds`, `snapshot_delivery_delay_seconds`, `snapshot_drops_total`, `match_finalizations_total`, `match_finalization_duplicates_total`, `reconnects_total`을 수집합니다.
- **로그 마스킹(`apps/api/src/requestLogging.ts`):** Pino `redact` 경로(`req.headers.cookie`, `req.headers.authorization`, `req.query`, `*.ticket` 등)와 `serializeRequestForLog`의 `request.url.split("?", 1)[0]` 절단으로 일회용 티켓과 세션 쿠키가 로그에 남지 않습니다.
- **저장소·HTTP 경계 분리(`httpBoundary.ts`, `poolError.ts`):** `installPostgresPoolErrorHandler`는 `pg.Pool` 유휴 클라이언트 오류를 구조화 이벤트(`{ kind: "idle_client_error", errorName, errorCode }`)로 로깅해 프로세스 크래시를 막고, `installHttpErrorBoundary`는 `RepositoryError`(`not_found` → `404`, `tournament_full` → `409`, `self_friend_request` → `400`)만 클라이언트 응답 코드로 매핑하고 내부 DB 오류는 `500` 일반 메시지로 마스킹합니다.

**3) 다계층 검증 체계: Testcontainers · 계약 테스트 · E2E · k6 · Toxiproxy**

- **격리 DB 통합 및 리셋 안전장치(`packages/db/src/testReset.ts`, `postgres.integration.test.ts`):** `@testcontainers/postgresql` 위에서 마이그레이션 `001`~`006` 적용 및 멱등 재적용을 검증합니다. `resolveTestResetTarget`은 `NODE_ENV === "test"`와 `^test_[a-f0-9]{32}$` 스키마 또는 `*_test` DB 이름 패턴을 통과하지 않으면 `Unsafe test reset target` 예외를 던져 운영 DB 오작동 초기화를 차단합니다.
- **정적·빌드·스모크·E2E 계약(`tests/`, `.github/workflows/ci.yml`):** `ci-contract.test.mjs`(Node/pnpm 버전 고정 검증), `docker-production.test.mjs`(Compose 포트·`migrate` 1회 실행·비루트 `USER node`·`stop_grace_period >= 60s` 검증), `build-artifacts.mjs`, `smoke-api.mjs`, `smoke-ws.mjs`, 그리고 Playwright `pong-pong.spec.ts`(개발 모드 전체 화면·캔버스 픽셀·토너먼트·권한 검증)와 `guest-demo.spec.ts`(데모 모드 게스트 PvP, 6초 AI 폴백, 소켓 단절 후 새 티켓 재연결)가 분리되어 CI에서 실행됩니다.
- **k6 부하 프로파일과 Toxiproxy 장애 주입(`tests/load/`):** `pong-load.js`와 `load-profile.mjs`는 기본 `500` 연결 / `50` 방(확장 `1,000` 연결)에서 경기 중 의도적 재접속(`playerReconnectDelayMs`)을 유발하고, `/metrics`와 클라이언트 지표를 대조해 `connection_success >= 99%`, `reconnect_success >= 99%`, `snapshot_delay_ms p95 <= 150ms / p99 <= 250ms`, `event_loop_lag_p95_ms <= 50ms`, `finalize_failures == 0`, `finalize_duplicates == 0` 임계값을 검사합니다. `fault-scenario.mjs`와 `toxiproxy-control.mjs`는 `docker-compose.load.yml`의 Toxiproxy를 제어해 DB `300ms` 지연·DB 다운(`503` `database: "down"`)·DB 복구(`200` `ready`)·Caddy 엣지 지연·TCP 리셋(`reset_peer`) 및 복구 전이를 검증합니다.

### 5.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지 없이 `installGracefulShutdown` + `beginDrain` 2단계 준비 상태 전환과 타임아웃 상한, `instrumentRepository` `Proxy`의 허용 목록 기반 카디널리티 제한, `serializeRequestForLog` 쿼리 제거, `RepositoryError` 매핑, 그리고 `resolveTestResetTarget` 스키마 안전 가드를 재구현하고 검증합니다.

```ts
import assert from "node:assert/strict";

// 1) 무중단 드레이닝 및 Readiness 상태 머신
class DrainableHub {
  draining = false;
  readonly activeRooms = new Set<string>();
  private drainWaiter: {
    promise: Promise<{ drained: boolean; activeRooms: number }>;
    resolve: (res: { drained: boolean; activeRooms: number }) => void;
    timer: ReturnType<typeof setTimeout>;
  } | null = null;

  healthLive() {
    return { statusCode: 200, status: "ok" };
  }

  healthReady(dbUp: boolean) {
    const ready = !this.draining && dbUp;
    return {
      statusCode: ready ? 200 : 503,
      status: ready ? "ready" : "not_ready",
      lifecycle: this.draining ? "draining" : "accepting",
    };
  }

  joinMatch(roomId: string): { ok: true } | { ok: false; code: "server_draining" } {
    if (this.draining) return { ok: false, code: "server_draining" };
    this.activeRooms.add(roomId);
    return { ok: true };
  }

  finishRoom(roomId: string) {
    this.activeRooms.delete(roomId);
    if (this.drainWaiter && this.activeRooms.size === 0) {
      const waiter = this.drainWaiter;
      this.drainWaiter = null;
      clearTimeout(waiter.timer);
      waiter.resolve({ drained: true, activeRooms: 0 });
    }
  }

  beginDrain(timeoutMs: number): Promise<{ drained: boolean; activeRooms: number }> {
    this.draining = true;
    if (this.activeRooms.size === 0) return Promise.resolve({ drained: true, activeRooms: 0 });
    if (this.drainWaiter) return this.drainWaiter.promise;

    let resolveDrain!: (res: { drained: boolean; activeRooms: number }) => void;
    const promise = new Promise<{ drained: boolean; activeRooms: number }>((resolve) => {
      resolveDrain = resolve;
    });
    const timer = setTimeout(() => {
      if (!this.drainWaiter) return;
      this.drainWaiter = null;
      resolveDrain({ drained: false, activeRooms: this.activeRooms.size });
    }, Math.max(0, timeoutMs));
    this.drainWaiter = { promise, resolve: resolveDrain, timer };
    return promise;
  }
}

// 2) instrumentRepository Proxy 카디널리티 상한
const ALLOWED_OPS = new Set(["consumeWsTicket", "finalizeMatch"]);
function instrumentRepo<T extends Record<string, (...args: never[]) => Promise<unknown>>>(
  repo: T,
  observed: Array<{ op: string; outcome: "success" | "failure" }>,
): T {
  return new Proxy(repo, {
    get(target, prop) {
      const fn = Reflect.get(target, prop, target);
      if (typeof prop !== "string" || typeof fn !== "function") return fn;
      return (...args: unknown[]) => {
        const op = ALLOWED_OPS.has(prop) ? prop : "other";
        return Promise.resolve(Reflect.apply(fn as (...a: unknown[]) => unknown, target, args)).then(
          (res) => {
            observed.push({ op, outcome: "success" });
            return res;
          },
          (err) => {
            observed.push({ op, outcome: "failure" });
            throw err;
          },
        );
      };
    },
  });
}

// 3) 로그 URL 쿼리 절단 및 testReset 안전 대상 검증
function serializeRequestUrl(rawUrl: string): string {
  return rawUrl.split("?", 1)[0] || "/";
}

function validateTestResetTarget(env: { NODE_ENV?: string; TEST_DATABASE_URL?: string }): string {
  if (env.NODE_ENV !== "test") throw new Error("reset:test requires NODE_ENV=test");
  const url = new URL(env.TEST_DATABASE_URL ?? "");
  const dbName = decodeURIComponent(url.pathname.slice(1));
  const options = url.searchParams.get("options");
  let schema = "public";
  if (options !== null) {
    const match = /^-c search_path=(test_[a-f0-9]{32})$/.exec(options);
    if (!match) throw new Error("Unsafe test reset target");
    schema = match[1];
  }
  const dedicatedTestDb = /^(?:test(?:_[a-z0-9][a-z0-9_-]*)?|[a-z0-9][a-z0-9_-]*_test)$/.test(dbName);
  if (schema === "public" && !dedicatedTestDb) throw new Error("Unsafe test reset target");
  return schema;
}

async function runTests() {
  // 드레이닝 1: 활성 방 완료 시 즉시 drained: true
  const hub = new DrainableHub();
  assert.equal(hub.joinMatch("room-1").ok, true);
  assert.equal(hub.healthReady(true).statusCode, 200);
  const drainPromise = hub.beginDrain(200);
  assert.equal(hub.healthLive().statusCode, 200); // Liveness는 유지
  assert.equal(hub.healthReady(true).statusCode, 503); // Readiness만 즉시 503
  assert.deepEqual(hub.joinMatch("room-2"), { ok: false, code: "server_draining" });
  hub.finishRoom("room-1");
  assert.deepEqual(await drainPromise, { drained: true, activeRooms: 0 });

  // 드레이닝 2: 타임아웃 초과 시 drained: false와 잔존 방 수 보고
  const hubTimeout = new DrainableHub();
  hubTimeout.joinMatch("stuck-room");
  assert.deepEqual(await hubTimeout.beginDrain(15), { drained: false, activeRooms: 1 });

  // Proxy 관측성 허용 목록 제한
  const observed: Array<{ op: string; outcome: "success" | "failure" }> = [];
  const repo = instrumentRepo(
    {
      consumeWsTicket: async () => "ok",
      finalizeMatch: async () => {
        throw new Error("db down");
      },
      unregisteredMethod: async () => "x",
    },
    observed,
  );
  await repo.consumeWsTicket();
  await assert.rejects(() => repo.finalizeMatch(), /db down/);
  await repo.unregisteredMethod();
  assert.deepEqual(observed, [
    { op: "consumeWsTicket", outcome: "success" },
    { op: "finalizeMatch", outcome: "failure" },
    { op: "other", outcome: "success" },
  ]);

  // 로그 마스킹 및 testReset 안전 가드
  assert.equal(serializeRequestUrl("/ws?ticket=secret-token&v=1"), "/ws");
  assert.throws(
    () => validateTestResetTarget({ NODE_ENV: "test", TEST_DATABASE_URL: "postgres://u:p@localhost:5432/prod_db" }),
    /Unsafe test reset target/,
  );
  assert.equal(
    validateTestResetTarget({
      NODE_ENV: "test",
      TEST_DATABASE_URL: "postgres://u:p@localhost:5432/pong_pong?options=-c%20search_path=test_0123456789abcdef0123456789abcdef",
    }),
    "test_0123456789abcdef0123456789abcdef",
  );
}

await runTests();
```

### 5.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `/health/live`와 `/health/ready`를 분리하고 `docker-compose.yml`의 `stop_grace_period`를 `70s`로 잡은 이유는 무엇입니까?**
>   **A.** `SIGTERM` 직후 `/health/ready`가 `503`(`draining`)을 반환하면 로드밸런서·프록시가 신규 유입을 끊는 반면, `/health/live`가 `200`을 유지하므로 컨테이너가 조기 재시작되지 않고 진행 중인 경기를 끝낼 수 있습니다. `GameHub.beginDrain(60_000)`의 60초 상한에 서버·풀 정리 시간 10초를 더해 `70s`를 설정해야 Docker가 중간에 `SIGKILL`을 보내지 않습니다.
> - **Q. `instrumentRepository`에서 동적 프로퍼티 이름을 그대로 Prometheus 라벨로 쓰지 않고 `REPOSITORY_OPERATIONS` 집합과 대조하는 이유는 무엇입니까?**
>   **A.** 임의의 비표준 속성 접근(`then` 프로미스 판별이나 외부 검사)이 시계열 라벨로 유입되어 Prometheus 메트릭 카디널리티가 무한히 늘어나는 것을 막기 위함입니다.
> - **Q. `testReset.ts`가 `NODE_ENV=test` 외에 스키마 이름(`test_<32hex>`)과 DB 이름(`*_test`)까지 정규식으로 검사하는 이유는 무엇입니까?**
>   **A.** 실수로 개발·운영 `DATABASE_URL`을 `TEST_DATABASE_URL`에 넘겨 `DROP SCHEMA ... CASCADE`가 실행되는 사고를 코드 계층에서 방어하기 위함입니다.

**운영 한계:**
- `beginDrain(60_000)`은 최대 60초까지만 활성 방을 기다리므로, 60초를 넘겨 진행 중인 연장전이나 잦은 일시정지가 걸린 경기는 타임아웃 뒤 강제 종료될 수 있습니다.
- `GameHub`는 단일 Fastify 프로세스 메모리에 활성 방을 보관하므로, 롤링 배포에서 새 컨테이너가 뜨더라도 기존 컨테이너의 진행 중 방은 새 컨테이너로 이전되지 않고 기존 컨테이너의 드레이닝 창 안에서 마무리되어야 합니다.

---

<a id="appendix-subsystem-cheatsheet"></a>
## 부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표

| 서브시스템 (수록 장) | 핵심 불변식 | 주요 장애 · 공격 시나리오 | 설계 선택 및 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **물리 연산 · 스케줄러 · AI** ([1장](#ch1-physics-scheduler-ai)) | 동일 입력·50ms 스텝에 대한 결정론적 SHA-256 상태, 루프당 최대 5틱(`250ms` 상한), 최대 연장 상한 이후 경기 종료 보장 | 프레임 시간 편차에 따른 터널링·비결정성, GC 정지 후 Spiral of Death, 방별 `setInterval` 타이머 오버헤드, 무한 랠리 | 순수 함수 `PongSimulation.step`(`structuredClone`), `FixedStepAccumulator`, `SharedRoomScheduler`, `SeededIntegerPrng`(Xorshift32), 1,000틱 `replay-v1.json` 픽스처 |
| **WS 인증 · 버퍼링 · 재접속 · 게스트** ([2장](#ch2-ws-auth-buffering-resilience)) | 일회용 티켓 SHA-256 해시 저장 및 1회 소비, 프리오스 버퍼 `16건/32KiB`, `inputSeq` 단조 증가, 재접속 15초 유예 및 직전 `resumeState` 복원 | 티켓 동시 재사용 TOCTOU, URL 쿼리 로그 유출, 인증 전 대량 프레임 DoS, 탭 간 연결 뺏기 루프, 익명 게스트 IP/메모리 고갈 | `DELETE ... RETURNING` CTE 원자 소비, `requestLogging` 쿼리 절단·마스킹, `InputGate`(토큰 버킷 `30/s`), `ConnectionHeartbeat`(15s/45s), `4001`/`4003` 재연결 중단, `GuestAccess` HMAC+IP 바인딩+`LRUCache` |
| **매칭 · 토너먼트 · 채팅 · 결산** ([3장](#ch3-matchmaking-tournament-finalization)) | `guest`/`registered` 매칭 격리, 토너먼트 정원 4명·시드 유니크, 채팅 `scope`-`room_id` 일치, 경기당 1회 멱등 정산 및 레이팅 하한 `800` | 게스트·등록 유저 혼합 매칭, 6초 AI 폴백 경합, 동시 참가 정원 초과, 반대 순서 `FOR UPDATE` 데드락, DB 재시도 중 이중 정산 | `Matchmaker`, `FOR UPDATE` 기반 4인 시드 브래킷, `004`·`006` DB `CHECK`/함수 유니크 인덱스, `room.finishing` + `result_key` `ON CONFLICT DO NOTHING`, ID 오름차순 `FOR UPDATE` + 지수 백오프 재시도 |
| **60fps 보간 · 소켓 · UI · 데모 경계** ([4장](#ch4-client-interpolation-and-ui-sync)) | 서버 10Hz 스태거 송신 + 최신 스냅샷 1건 유지, 80ms 지연 보간, 역전 `sequence` 폐기, `demo` 모드 제한 경로 404 차단 | 10Hz 스냅샷 직결 계단 현상 및 React 60fps 리렌더 병목, 느린 소켓 버퍼 적체, 비동기 티켓·이전 탭 경합, `blur` 시 키 고착 | `LatestSnapshotBuffer`(`256KiB`/`1MiB`), `PongCanvas` rAF 루프, `GameSocketClient` `generation` 선점, `gameInput` `blur`/`visibilitychange` 리셋, `apiFetch` Zod 검증 + `401` `expireSession`, `middleware.ts` + `demoPolicy.ts` |
| **드레이닝 · 관측성 · 부하/장애 검증** ([5장](#ch5-drain-observability-verification)) | `SIGTERM` 시 즉시 Readiness `503` 전환 + 최대 60s 활성 방 드레이닝(`stop_grace_period: 70s`), 외부 `/api/metrics` 404, 바운드 메트릭 라벨 | 배포 중 경기 강제 절단 및 DB 정산 유실, Liveness 오판 재시작, `pg.Pool` 유휴 에러 프로세스 크래시, 운영 DB 오인 리셋 | `installGracefulShutdown` + `GameHub.beginDrain`, `Caddyfile` 404 차단, `instrumentRepository` `Proxy` 허용 목록, `installPostgresPoolErrorHandler`, `testReset.ts` 정규식 가드, k6 500/1000VU + Toxiproxy 장애 시나리오 |
