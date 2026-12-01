# TypeScript (NestJS · PostgreSQL · Node.js) — 비동기 이벤트(Outbox·SSE), 캐시 스탬피드 방어 및 회복탄력성

> **기준 환경**: TypeScript 5.7 이상, Node.js 22 이상(`node:sqlite` 사용), NestJS 11 이상, PostgreSQL 15 이상, RxJS 7 이상, Vitest 3 이상
> **선행 원리 노트**: [nodejs-nestjs.md](../../web/nodejs-nestjs.md#dual-write-and-transactional-outbox) (구획 8, 11) · [03-network-and-caching.md](../../cs/systems/03-network-and-caching.md#multicore-singleflight-cache-coordinator) (구획 6) · [04-distributed-and-verification.md](../../cs/systems/04-distributed-and-verification.md#rate-limiting-token-bucket-and-gcra) (구획 3)

## 이 문서의 목적

**주문 한 건이 DB에 확정된 뒤 웹훅과 SSE로 유실 없이 전달되고, 트래픽이 급증하거나 외부 서버가 느려져도 연쇄 장애가 나지 않는 비동기 제어 흐름을 직접 구현하고 설명할 수 있게 되는 것이 이 문서의 목적이다.**

만드는 예제는 주문 생성과 Outbox 릴레이, HMAC 웹훅 검증, SSE 재연결 리플레이, 캐시 스탬피드 방어, 슬라이딩 윈도우 레이트 리미터, 워커 풀과 백오프 재시도로 이루어진 작은 NestJS 서버이며, 모든 코드는 한 프로젝트 안에서 서로 import한다.

| 용도 | 읽는 방법 |
| :--- | :--- |
| 기본기 학습 | 1장부터 순서대로 읽는다. 각 장은 한 줄 요약, 완성 코드, 추적, "빼면 생기는 일" 표, 오답 해부, 테스트, 확인 문제 순서다. |
| 라이브 코딩·면접 대비 | 각 장의 "빼면 생기는 일" 표와 확인 문제를 먼저 푼다. 그다음 종합 실습을 손으로 구현하고 면접 꼬리질문에 소리 내어 답한다. |
| 실무 참고 | 선택 치트시트에서 상황을 찾아 해당 절의 완성 코드와 테스트를 가져간다. |

**대상 독자**: TypeScript 문법과 `async`/`await`를 알고 SQL 기본을 아는 개발자다. Outbox, SSE 재연결, 슬라이딩 윈도우를 처음 구현하거나 오래전에 본 사람을 가정한다. 이미 아는 장은 한 줄 요약과 "빼면 생기는 일" 표만 읽고 넘어가도 된다.

### 채용 공고의 문구가 실제로 묻는 것

> "비동기 이벤트 기반 아키텍처(Transactional Outbox, 웹훅, SSE) 구현"
>
> "캐시 스탬피드 방어 및 외부 연동 회복탄력성(Backoff·Bulkhead)"

금요일 저녁 프로모션으로 주문 요청이 초당 400건씩 몰리고 외부 결제·웹훅 서버의 응답이 3초씩 느려진 상황을 떠올려 보자. 주문을 저장한 직후 웹훅을 직접 호출하던 API 서버가 그 사이에 메모리 부족(OOM)으로 재시작되면 주문 행은 남았는데 알림 이벤트는 영원히 사라진다. 인기 상품의 캐시 키 하나가 만료되면 동시 요청 500건이 모두 원본 DB로 몰리고, 지터 없이 1초 간격으로 재발사하는 재시도가 소켓 풀까지 비운다. 두 문구는 이런 부분 실패와 급증 상황에서 이벤트 유실과 연쇄 장애를 막는 비동기 제어 흐름을 코드로 보일 수 있는지를 묻는다. 면접관이 확인하는 것은 대체로 다음 네 가지다.

1. **이중 쓰기(Dual-Write) 차단**: 주문과 이벤트를 한 트랜잭션에 기록하는가. 워커가 죽어도 임대 시각이 지나면 이벤트를 되살리고, 반복 실패한 이벤트는 `DEAD`로 격리하는가.
2. **스트림과 웹훅의 무결성**: 끊겼다 재접속한 SSE 클라이언트에게 놓친 이벤트를 순서대로 다시 보내고, 보낼 수 없을 때는 그 사실을 알리는가. 웹훅은 서명, 시각, 중복 제거로 검증하는가.
3. **스탬피드 차단과 유입량 제어**: 같은 키의 동시 조회를 하나로 합치고, 실패한 조회가 다음 요청을 오염시키지 않게 정리하며, 요청 한도를 원자적으로 판정하는가.
4. **동시성 상한과 백오프**: 외부 호출의 동시 실행 수를 제한하고, 일시 장애에만 지터를 섞은 지수 백오프로 재시도하며, 취소 신호에 즉시 반응하는가.

## 목차

- [0장. 시작하기](#0장-시작하기)
  - [0.1 설정 파일과 검증 명령](#01-설정-파일과-검증-명령)
  - [0.2 용어](#02-용어)
- [1장. 조감도와 세 가지 원형](#1장-조감도와-세-가지-원형)
  - [1.1 프로젝트 구조와 데이터 흐름](#11-프로젝트-구조와-데이터-흐름)
  - [1.2 원형 세 개와 기준 시나리오](#12-원형-세-개와-기준-시나리오)
- [2장. 워커 풀과 재시도](#2장-워커-풀과-재시도)
  - [2.1 지연 평가 워커 풀](#21-지연-평가-워커-풀)
  - [2.2 일시 장애 선별과 재시도](#22-일시-장애-선별과-재시도)
- [3장. 캐시 스탬피드 방어](#3장-캐시-스탬피드-방어)
- [4장. 슬라이딩 윈도우 레이트 리미터와 프록시 가드](#4장-슬라이딩-윈도우-레이트-리미터와-프록시-가드)
  - [4.1 레이트 리미터](#41-레이트-리미터)
  - [4.2 가드와 프록시 신뢰](#42-가드와-프록시-신뢰)
- [5장. Transactional Outbox](#5장-transactional-outbox)
  - [5.1 타입, 스키마, 테스트용 풀](#51-타입-스키마-테스트용-풀)
  - [5.2 트랜잭션 쓰기와 배치 선점](#52-트랜잭션-쓰기와-배치-선점)
  - [5.3 완료 기록과 임대 회수](#53-완료-기록과-임대-회수)
  - [5.4 릴레이 한 바퀴](#54-릴레이-한-바퀴)
  - [5.5 크래시 복구 테스트](#55-크래시-복구-테스트)
- [6장. 웹훅 서명 검증과 중복 제거](#6장-웹훅-서명-검증과-중복-제거)
- [7장. SSE 재연결과 리플레이](#7장-sse-재연결과-리플레이)
- [8장. 환경별 변주: 같은 원형, 다른 저장소](#8장-환경별-변주-같은-원형-다른-저장소)
- [종합 실습](#종합-실습)
- [면접 꼬리질문](#면접-꼬리질문)
- [선택 치트시트](#선택-치트시트)

<a id="ch0-getting-started"></a>
## 0장. 시작하기

### 0.1 설정 파일과 검증 명령

```bash
mkdir outbox-resilience-guide
cd outbox-resilience-guide
npm init -y
```

프로젝트는 아래 파일로 시작한다. JSON 파일은 주석을 허용하지 않으므로 파일 이름을 블록 앞에 따로 적는다.

`package.json`

```json
{
  "name": "outbox-resilience-guide",
  "private": true,
  "scripts": {
    "typecheck": "tsc --noEmit",
    "test": "vitest run"
  },
  "dependencies": {
    "@nestjs/common": "^11.0.0",
    "@nestjs/core": "^11.0.0",
    "pg": "^8.13.0",
    "reflect-metadata": "^0.2.2",
    "rxjs": "^7.8.1"
  },
  "devDependencies": {
    "@types/node": "^22.0.0",
    "@types/pg": "^8.11.0",
    "typescript": "^5.7.0",
    "vitest": "^3.0.0"
  }
}
```

`tsconfig.json`

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "commonjs",
    "moduleResolution": "node",
    "strict": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "experimentalDecorators": true
  },
  "include": ["src", "test", "vitest.config.ts"]
}
```

```yaml
# docker-compose.yml
# 테스트는 이 DB 없이 돌아간다. 5.1절의 schema.sql을 실제 PostgreSQL에서 확인해 보고 싶을 때만 띄운다.
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: app
      POSTGRES_DB: app
    ports:
      - "5432:5432"
```

```ts
// vitest.config.ts
import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['test/**/*.test.ts'],
  },
});
```

검증은 다음 순서로 한다.

```bash
npm install
npm run typecheck
npm test
```

도구가 해 주지 않는 일이 몇 가지 있다. 알고 있어야 테스트가 통과해도 속지 않는다.

- Vitest는 타입을 검사하지 않는다. 타입 오류는 `npm run typecheck`에서만 잡히므로 두 명령을 모두 실행한다.
- Vitest가 내부에서 쓰는 esbuild는 `emitDecoratorMetadata`를 지원하지 않는다. 그래서 이 문서의 생성자 주입은 모두 `@Inject(토큰)`을 명시하고, 테스트는 Nest 컨테이너 없이 `new`로 객체를 만든다.
- NestJS는 기본적으로 요청 본문을 파싱한 뒤 원본 바이트를 버린다. 실제 서버에서 웹훅 서명을 검증하려면 `NestFactory.create(AppModule, { rawBody: true })`로 원본 바이트를 보존해야 한다(6장).
- `node:sqlite`는 Node.js 22 계열에서 실험 기능이다. 버전에 따라 실행 시 경고가 나오거나 `--experimental-sqlite` 플래그가 필요할 수 있다.
- `InMemoryPostgresPool`(5.1절)은 SQL을 실행하지 않고 이 문서가 쓰는 문장만 알아본다. `FOR UPDATE SKIP LOCKED`의 실제 잠금 동작은 PostgreSQL에서만 확인된다.
- 코드는 현재 시각과 난수를 직접 부르지 않고 인자로 받는다. 시각을 직접 부르면 날짜가 바뀔 때 테스트 결과가 달라진다. 직접 부르는 곳은 인자의 기본값뿐이다.

### 0.2 용어

| 용어 | 뜻 |
| :--- | :--- |
| 이중 쓰기(Dual-Write) | 하나의 사실을 DB와 외부 시스템 두 곳에 따로 기록해, 한쪽만 성공하면 두 곳이 어긋나는 상황이다. |
| Transactional Outbox | 비즈니스 데이터와 발송할 이벤트를 같은 트랜잭션으로 저장하고, 별도 워커가 이벤트를 읽어 전달하는 패턴이다. |
| 최소 1회 전달(At-least-once) | 이벤트가 한 번 이상 전달된다는 약속이다. 장애 시 같은 이벤트가 두 번 전달될 수 있다. |
| 멱등키(Idempotency Key) | 같은 요청을 여러 번 받아도 한 번만 처리하도록 요청을 구분하는 값이다. |
| 임대(Lease) | 워커가 이벤트를 가져갈 때 받는 유효 시각이다. 이 시각이 지나도 끝나지 않으면 다른 워커가 이어받을 수 있다. |
| Lease Reaper | 임대가 만료된 `PROCESSING` 이벤트를 찾아 재시도 대기(`PENDING`) 또는 `DEAD`로 바꾸는 복구 루프다. |
| `FOR UPDATE SKIP LOCKED` | 행 잠금을 걸 때 다른 트랜잭션이 이미 잠근 행을 기다리지 않고 건너뛰는 PostgreSQL 절이다. |
| `DEAD` | 최대 시도 횟수를 넘겨 자동 재시도를 멈추고 사람이 확인하도록 격리한 상태다. |
| Single-Flight | 같은 키로 진행 중인 작업이 있으면 새로 시작하지 않고 그 Promise를 공유하는 패턴이다. |
| 캐시 스탬피드(Thundering Herd) | 인기 키가 비는 순간 동시 요청이 모두 원본 저장소로 몰리는 현상이다. |
| Bulkhead | 동시에 실행하는 작업 수에 상한을 두어, 한 곳의 지연이 전체 자원을 소진하지 못하게 격리하는 방식이다. |
| Head-of-Line Blocking | 작업을 묶음으로 나눠 실행할 때 묶음 안의 느린 작업 하나가 나머지 슬롯을 놀게 만드는 병목이다. |
| Full Jitter | 재시도 대기 시간을 0 이상 상한 미만에서 무작위로 고르는 방식이다. |
| Retry Storm | 같은 시각에 실패한 다수의 클라이언트가 같은 간격으로 재시도해 복구 중인 서버를 다시 쓰러뜨리는 현상이다. |
| HMAC | 비밀 키와 메시지로 만드는 서명이다. 키를 아는 쪽만 같은 서명을 만들 수 있다. |
| 재전송 공격(Replay Attack) | 정상 요청을 가로채 그대로 다시 보내는 공격이다. |
| SSE(Server-Sent Events) | 서버가 HTTP 연결 하나로 이벤트를 계속 밀어 주는 방식이다. 브라우저는 끊기면 `Last-Event-ID` 헤더에 마지막 id를 담아 다시 접속한다. |
| 링 버퍼(Ring Buffer) | 최근 N건만 보관하고 오래된 것부터 밀어내는 고정 크기 버퍼다. |
| 슬라이딩 윈도우 로그 | 요청 시각을 모두 기록하고 `[지금 - 윈도우, 지금]` 구간의 개수로 한도를 판정하는 방식이다. |
| `AbortSignal` | 진행 중인 비동기 작업에 취소를 알리는 표준 신호다. |

<a id="ch1-overview-and-three-primitives"></a>
## 1장. 조감도와 세 가지 원형

> **한 줄 요약**: 쓰기 경로는 "주문과 이벤트를 한 트랜잭션에 저장한 뒤 워커가 꺼내 전달"하고, 읽기·외부 호출 경로는 "같은 일은 합치고 동시에 하는 일은 제한"한다.

### 1.1 프로젝트 구조와 데이터 흐름

```text
outbox-resilience-guide/
├── docker-compose.yml                  [PostgreSQL 실행 환경, 선택]
├── package.json / tsconfig.json        [NestJS · RxJS · pg · Vitest 설정]
├── vitest.config.ts                    [테스트 러너 설정]
├── src/
│   ├── sql/schema.sql                  [orders · outbox_events · processed_webhook_events]
│   ├── outbox-db.ts                    [레코드 타입 · DB 풀 인터페이스 · 테스트용 InMemoryPostgresPool]
│   ├── outbox-webhook-sse-graph.ts     [Outbox 저장소 · Lease Reaper · 릴레이 · HMAC 웹훅 · SSE 브로커]
│   ├── patterns.ts                     [CacheAsideService · SlidingWindowRateLimiter · RateLimitGuard]
│   ├── async-and-tree.ts               [promisePool · promisePoolSettled · isRetryable · retry]
│   └── env-variation.ts                [8장: 같은 원형의 환경별 구현]
└── test/                               [각 파일의 테스트]
```

주문 생성에서 워커 선점, 크래시 복구, 외부 전달, 클라이언트의 SSE 재연결 리플레이까지의 흐름은 다음과 같다.

```mermaid
flowchart LR
    Tx["BEGIN: INSERT orders + outbox_events (PENDING) : COMMIT"] --> Claim["claimBatchSkipLocked: PROCESSING + lease_expires_at"]
    Claim -->|전송 성공| Done["completeEvent: COMPLETED"]
    Claim -. "워커 크래시 또는 임대 만료" .-> Reaper["reapExpiredLeases: 시도 횟수가 남았으면 PENDING, 아니면 DEAD"]
    Done --> SSE["SseEventStreamBroker (ringBuffer + Subject)"]
    SSE --> Sub["subscribe(lastEventId): concat(missedEvents, live$)"]
    API["동시 API 조회와 외부 호출"] --> SF["CacheAsideService (inFlight 공유) + promisePool / retry"]
```

실제 요청 경로에서 이 그래프는 두 갈래로 작동한다. 쓰기 경로에서는 트랜잭션이 COMMIT되는 순간 `PENDING` 행이 안전하게 자리 잡고 워커가 비동기로 꺼내 쓰므로, 외부 웹훅이 죽어도 주문 트랜잭션은 롤백되지 않는다. 읽기·외부 연동 경로에서는 `CacheAsideService`가 같은 키의 중복 조회를 1건으로 합치고, 여러 외부 호출은 `promisePool`과 `retry`가 동시성 상한과 대기 간격을 통제한다.

### 1.2 원형 세 개와 기준 시나리오

프레임워크와 SQL 드라이버를 걷어 내고 순수 TypeScript만 보면, 이 문서의 방어 패턴은 세 단계 원형으로 줄어든다. 아래 코드는 이해용 스케치이며 프로젝트 파일이 아니다. 실제 구현은 2장부터 나온다.

```ts
// 스케치 (프로젝트 파일 아님)
// 원형 ①: 단일 상태 전이 선점. 임대 시각과 시도 횟수를 함께 기록한다.
type Job = { id: number; status: 'PENDING' | 'PROCESSING' | 'DEAD'; attempts: number; leaseUntil: number };
function claimNext(jobs: Job[], nowMs: number, leaseMs: number): Job | null {
  const target = jobs.find((j) => j.status === 'PENDING');
  if (!target) return null;
  target.status = 'PROCESSING';
  target.attempts += 1;
  target.leaseUntil = nowMs + leaseMs;
  return target;
}

// 원형 ②: 동일 키 동시 요청 합치기 (Single-Flight)
const inFlight = new Map<string, Promise<string>>();
function fetchOnce(key: string, loader: () => Promise<string>): Promise<string> {
  const running = inFlight.get(key);
  if (running) return running;
  const task = loader().finally(() => inFlight.delete(key));
  inFlight.set(key, task);
  return task;
}

// 원형 ③: 동시성 상한 워커 풀. 지연 평가 팩토리 배열을 받는다.
async function runWithLimit<T>(factories: Array<() => Promise<T>>, limit: number): Promise<T[]> {
  const out = new Array<T>(factories.length);
  let cursor = 0;
  async function worker(): Promise<void> {
    while (cursor < factories.length) {
      const idx = cursor++;
      out[idx] = await factories[idx]();
    }
  }
  await Promise.all(Array.from({ length: Math.min(limit, factories.length) }, () => worker()));
  return out;
}
```

이 원형이 실제 코드로 커질 때 값이 어떻게 흐르는지 보기 위해, 문서 전체에서 다음 **기준 시나리오**를 쓴다.

1. 시각 `t0 = 2026-11-11T12:00:00Z`에 `user-101`이 `"프리미엄 구독"`(29,000원)을 주문한다. `orderId = 1`, `outboxEventId = 1`(`PENDING`, `attempts = 0`, `maxAttempts = 3`)이 한 트랜잭션으로 저장된다. 곧바로 주문 3건(이벤트 2, 3, 4)이 더 쌓인다.
2. `worker-A`와 `worker-B`가 `batchSize = 2`, 임대 10초로 동시에 선점한다. `worker-A`가 `[1, 2]`를, `worker-B`가 `[3, 4]`를 얻는다.
3. `worker-B`는 `t0 + 2s`에 3과 4의 전송을 끝내고 완료 처리한다. `worker-A`는 1을 처리하던 중 `t0 + 5s`에 죽는다.
4. `t0 + 15s`에 `reapExpiredLeases`가 실행되어, 임대 만료 시각 `t0 + 10s`가 지난 1과 2를 모두 회수한다. `worker-A`가 2도 함께 선점해 두었기 때문이다.
5. 한편 API 서버에서는 캐시 키 `v1:users:100`에 3개의 요청이 동시에 들어오고, 외부 웹훅 3건이 `promisePool(tasks, 2)`로 발송되며, SSE 클라이언트는 `lastEventId = 1`로 재접속한다.

<a id="ch2-worker-pool-and-retry"></a>
## 2장. 워커 풀과 재시도

> **한 줄 요약**: 동시에 실행할 일의 수는 `() => Promise<T>` 팩토리를 받는 워커 풀이 정하고, 다시 시도할 오류는 `isRetryable`이 고른다.

이 장은 DB 없이 읽을 수 있는 순수 비동기 코드다. 5장의 릴레이가 이 두 도구 위에서 동작한다.

### 2.1 지연 평가 워커 풀

외부 엔드포인트 1,000곳에 웹훅을 보낸다고 하자. 1,000개를 한꺼번에 시작하면 소켓과 메모리가 먼저 바닥나고, 5개씩 묶어 `Promise.all`로 돌리면 묶음 안의 느린 요청 하나가 나머지 4개 슬롯을 놀게 만든다(Head-of-Line Blocking). 해법은 슬롯이 비는 즉시 다음 작업을 시작하는 워커 풀이다.

핵심은 입력 타입이다. `Promise`는 만들어지는 순간 이미 실행 중이므로, 풀이 시작 시점을 통제하려면 아직 실행되지 않은 함수, 즉 `() => Promise<T>` 팩토리를 받아야 한다.

```ts
// src/async-and-tree.ts
export async function promisePool<T>(
  tasks: Array<() => Promise<T>>,
  limit: number,
): Promise<T[]> {
  if (!Number.isInteger(limit) || limit < 1) {
    throw new RangeError(`limit must be a positive integer: ${limit}`);
  }
  if (tasks.length === 0) return [];

  const results = new Array<T>(tasks.length);
  let nextIndex = 0;
  let activeCount = 0;
  let rejected = false;

  return new Promise<T[]>((resolve, reject) => {
    const runNext = () => {
      if (rejected) return;
      if (nextIndex >= tasks.length && activeCount === 0) {
        resolve(results);
        return;
      }

      while (activeCount < limit && nextIndex < tasks.length && !rejected) {
        const index = nextIndex++;
        const task = tasks[index];
        activeCount++;

        // 팩토리가 Promise를 만들기 전에 동기로 던져도 거절로 바뀌도록 then 안에서 호출한다.
        // 직접 task()를 부르면, runNext가 then 콜백에서 다시 불릴 때 던진 예외가 삼켜져
        // 바깥 Promise가 영원히 끝나지 않는다.
        Promise.resolve()
          .then(task)
          .then(
            (result) => {
              results[index] = result;
              activeCount--;
              runNext();
            },
            (error) => {
              rejected = true;
              reject(error);
            },
          );
      }
    };

    runNext();
  });
}

// 실패해도 멈추지 않고 모든 작업의 성공과 실패를 입력 순서대로 모은다.
// 스케줄링 규칙을 한 곳에만 두려고 promisePool을 재사용한다.
export function promisePoolSettled<T>(
  tasks: Array<() => Promise<T>>,
  limit: number,
): Promise<PromiseSettledResult<T>[]> {
  return promisePool(
    tasks.map((task) => async (): Promise<PromiseSettledResult<T>> => {
      try {
        return { status: 'fulfilled', value: await task() };
      } catch (reason) {
        return { status: 'rejected', reason };
      }
    }),
    limit,
  );
}
```

외부 웹훅 3건(`task1`은 30ms, `task2`는 10ms, `task3`은 20ms)을 `limit = 2`로 실행하는 과정을 따라가 보자.

| 시각 | 사건 | `activeCount` | 시작한 작업 |
| :--- | :--- | :--- | :--- |
| 0ms | `runNext()` 첫 호출 | 2 | `task1`(index 0), `task2`(index 1) |
| 10ms | `task2` 완료, `results[1]` 기록 후 `runNext()` | 2 | `task3`(index 2) |
| 30ms | `task1`과 `task3` 완료 | 0 | 없음. `nextIndex`가 끝에 닿고 `activeCount`가 0이므로 `resolve` |

완료 순서는 `task2`, `task1`, `task3`이지만 결과는 `results[index]`에 들어가므로 반환 배열은 항상 입력 순서를 지킨다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 입력을 `() => Promise<T>` 팩토리 배열로 받음 | `Promise<T>[]`를 받으면 호출자가 `urls.map((u) => fetch(u))`로 배열을 만드는 순간 모든 요청이 이미 출발해 `limit`이 의미를 잃는다. |
| 슬롯이 비는 즉시 `runNext()` 재호출 | 묶음마다 `Promise.all`을 기다리면 느린 작업 하나가 묶음 전체를 붙잡는다. |
| 결과를 `results[index]`에 저장 | 완료 순서대로 `push`하면 입력과 결과의 대응이 깨진다. |
| `then(task)`로 호출 | 팩토리가 동기로 던질 때, 첫 호출은 Promise 생성자가 예외를 거절로 바꿔 주지만 `then` 콜백 안의 이후 호출은 예외가 삼켜져 풀이 영원히 끝나지 않는다. |
| `limit` 검증 | `limit = 0`이면 `while` 조건이 한 번도 참이 되지 않아 작업이 시작되지 않고 Promise가 영원히 대기한다. |
| `promisePoolSettled`가 풀을 재사용 | 같은 스케줄링 규칙을 두 번 구현하면 한쪽만 고쳐지는 사고가 난다. |

```ts
// 잘못된 코드: 이미 시작된 Promise를 넘기고, 묶음 단위로 기다린다
async function sendAllBad(urls: string[]): Promise<void> {
  const started = urls.map((url) => fetch(url)); // 이 줄에서 요청 전체가 출발한다
  for (let i = 0; i < started.length; i += 5) {
    await Promise.all(started.slice(i, i + 5)); // 5개 제한처럼 보이지만 아무것도 제한하지 않는다
  }
}
```

이 코드에서 숫자 5는 아무 일도 하지 않는다. 요청 1,000건이 첫 줄에서 모두 시작된다. 아래 테스트는 풀의 상한, 순서, 동기 예외를 확인한다.

```ts
// test/pool.test.ts
import { describe, expect, it } from 'vitest';
import { promisePool, promisePoolSettled } from '../src/async-and-tree';

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

describe('promisePool', () => {
  it('동시 실행 수가 limit를 넘지 않고 결과 순서를 보존한다', async () => {
    let active = 0;
    let peak = 0;
    const make = (ms: number, value: string) => async () => {
      active++;
      peak = Math.max(peak, active);
      await sleep(ms);
      active--;
      return value;
    };

    const results = await promisePool([make(30, 'a'), make(10, 'b'), make(20, 'c')], 2);

    expect(results).toEqual(['a', 'b', 'c']);
    expect(peak).toBe(2);
  });

  it('동기로 던지는 팩토리도 거절이 되어 풀이 멈추지 않는다', async () => {
    const tasks: Array<() => Promise<number>> = [
      async () => {
        await sleep(5);
        return 1;
      },
      () => {
        throw new Error('sync boom');
      },
    ];
    // limit 1이면 두 번째 팩토리는 첫 작업의 then 콜백 안에서 호출된다.
    await expect(promisePool(tasks, 1)).rejects.toThrow('sync boom');
  });

  it('첫 거절에서 즉시 거절한다', async () => {
    const tasks = [
      async () => {
        await sleep(20);
        return 1;
      },
      async () => {
        throw new Error('fail fast');
      },
    ];
    await expect(promisePool(tasks, 2)).rejects.toThrow('fail fast');
  });

  it('빈 배열은 빈 결과를, 잘못된 limit는 RangeError를 돌려준다', async () => {
    await expect(promisePool([], 3)).resolves.toEqual([]);
    await expect(promisePool([async () => 1], 0)).rejects.toThrow(RangeError);
  });
});

describe('promisePoolSettled', () => {
  it('실패가 섞여도 모든 결과를 입력 순서로 모은다', async () => {
    const results = await promisePoolSettled(
      [
        async () => 'ok',
        async () => {
          throw new Error('bad');
        },
      ],
      2,
    );
    expect(results[0]).toEqual({ status: 'fulfilled', value: 'ok' });
    expect(results[1].status).toBe('rejected');
  });
});
```

### 2.2 일시 장애 선별과 재시도

재시도는 두 질문에 답해야 한다. 이 오류는 다시 하면 성공할 수 있는가, 그리고 얼마나 기다렸다 다시 할 것인가. 첫 질문은 `isRetryable`이, 둘째 질문은 지수 백오프와 Full Jitter가 맡는다.

먼저 HTTP 응답을 오류로 바꾸는 도우미가 필요하다. Node의 `fetch`는 `500`이나 `429`를 받아도 거절하지 않고 `response.ok`가 `false`인 응답을 돌려주기 때문이다. 아래 `HttpError`는 `status` 필드를 가진 오류이고, `isRetryable`은 이 필드를 읽는다.

```ts
// src/async-and-tree.ts (이어서 아래에 추가)
export class HttpError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = 'HttpError';
  }
}

/** 2xx가 아니면 HttpError로 던지는 fetch 래퍼. */
export async function fetchOk(url: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(url, init);
  if (!response.ok) throw new HttpError(response.status, `HTTP ${response.status} ${url}`);
  return response;
}

export interface RetryOptions {
  /** 최초 시도 이후에 추가로 시도할 횟수. 총 시도 횟수는 1 + retries다. */
  retries?: number;
  baseMs?: number;
  maxMs?: number;
  /** true면 Full Jitter, 즉 [0, 상한) 구간에서 무작위로 고른다. 기본값은 false다. */
  jitter?: boolean;
  /** 지터에 쓰는 난수. 테스트에서 고정하려고 주입한다. */
  random?: () => number;
  shouldRetry?: (error: unknown, attempt: number) => boolean;
  signal?: AbortSignal;
}

const TRANSIENT_CODES = ['ECONNRESET', 'ETIMEDOUT', 'ECONNREFUSED', 'EAI_AGAIN'];

/** 429, 5xx, 일시적 소켓 오류만 true다. 그 밖의 오류는 다시 해도 같은 결과이므로 false다. */
export function isRetryable(error: unknown): boolean {
  if (typeof error !== 'object' || error === null) return false;
  const candidate = error as { status?: unknown; statusCode?: unknown; code?: unknown; cause?: unknown };

  const status = candidate.status ?? candidate.statusCode;
  if (typeof status === 'number') {
    return status === 429 || (status >= 500 && status < 600);
  }

  // Node의 fetch는 소켓 오류를 TypeError('fetch failed')로 감싸고 원인을 cause에 둔다.
  const cause =
    typeof candidate.cause === 'object' && candidate.cause !== null
      ? (candidate.cause as { code?: unknown })
      : undefined;
  const code = typeof candidate.code === 'string' ? candidate.code : cause?.code;
  return typeof code === 'string' && TRANSIENT_CODES.includes(code);
}

/** attempt번째 실패 뒤에 기다릴 시간. 지수로 늘리되 maxMs를 넘지 않고, jitter면 [0, 상한)에서 고른다. */
export function backoffDelay(
  attempt: number,
  baseMs: number,
  maxMs: number,
  jitter: boolean,
  random: () => number = Math.random,
): number {
  const ceiling = Math.min(baseMs * 2 ** (attempt - 1), maxMs);
  return jitter ? Math.floor(random() * ceiling) : ceiling;
}

export function abortableSleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise<void>((resolve, reject) => {
    if (signal?.aborted) {
      reject(signal.reason ?? new Error('Aborted'));
      return;
    }
    const onAbort = () => {
      clearTimeout(timer); // 취소된 대기가 이벤트 루프를 붙잡지 않게 한다.
      reject(signal?.reason ?? new Error('Aborted'));
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort); // 수명이 긴 signal에 리스너가 쌓이지 않게 한다.
      resolve();
    }, ms);
    signal?.addEventListener('abort', onAbort, { once: true });
  });
}

export async function retry<T>(
  fn: (attempt: number, signal?: AbortSignal) => Promise<T>,
  options: RetryOptions = {},
): Promise<T> {
  const {
    retries = 3,
    baseMs = 100,
    maxMs = 10_000,
    jitter = false,
    random = Math.random,
    shouldRetry = isRetryable,
    signal,
  } = options;

  let attempt = 1;

  while (true) {
    if (signal?.aborted) {
      throw signal.reason ?? new Error('Aborted');
    }

    try {
      return await fn(attempt, signal);
    } catch (error) {
      if (attempt > retries || !shouldRetry(error, attempt)) {
        throw error;
      }
      await abortableSleep(backoffDelay(attempt, baseMs, maxMs, jitter, random), signal);
      attempt++;
    }
  }
}
```

`retries = 3`, `baseMs = 100`, `jitter = false`로 계속 `503`을 받는 경우를 따라가 보자.

| 시도 | 결과 | 다음 동작 |
| :--- | :--- | :--- |
| 1회차 | `503` | `attempt(1) > 3`이 아니므로 100ms 대기 |
| 2회차 | `503` | 200ms 대기 |
| 3회차 | `503` | 400ms 대기 |
| 4회차 | `503` | `attempt(4) > 3`이므로 오류를 던진다. 총 4회 시도 |

`jitter = true`이면 위 대기 시간이 각각 `[0, 100)`, `[0, 200)`, `[0, 400)` 구간의 무작위 값으로 바뀐다. `400`이나 `401`은 `isRetryable`이 `false`이므로 대기 없이 곧바로 던진다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `isRetryable`의 기본값이 `false` | 알 수 없는 오류를 재시도하면 `TypeError` 같은 프로그래밍 오류가 여러 번 반복되고 원인 파악만 늦어진다. |
| `cause.code`까지 확인 | `fetch`의 소켓 오류는 `error.code`가 없으므로 일시 장애인데도 재시도되지 않는다. |
| Full Jitter | 장애를 같은 순간 겪은 클라이언트 수천 대가 정확히 100ms, 200ms, 400ms 시점에 함께 재시도해 복구 중인 서버를 다시 누른다. |
| `maxMs` 상한 | `2 ** (attempt - 1)`은 시도가 늘수록 대기가 수 분으로 커진다. |
| `clearTimeout`과 `removeEventListener` | 취소된 대기의 타이머가 지연 시간만큼 살아 프로세스 종료를 늦추고, 공유 `signal`에는 정상 종료한 대기의 리스너가 쌓인다. |
| 대기 계산을 `backoffDelay`로 분리 | 대기 시간을 실제로 기다리지 않고는 확인할 수 없다. |

서버가 `Retry-After` 헤더를 보낸 경우 그 값을 우선하는 것이 예의지만, 이 예제의 `retry`는 계산한 대기 시간만 쓴다.

```ts
// 잘못된 코드: 모든 오류를 같은 간격으로 재시도한다
async function retryBad<T>(fn: () => Promise<T>): Promise<T> {
  for (let i = 0; i < 4; i++) {
    try {
      return await fn();
    } catch {
      await new Promise((resolve) => setTimeout(resolve, 1000)); // 400 오류도, 버그도 1초씩 기다린다
    }
  }
  return fn();
}
```

```ts
// test/retry.test.ts
import { describe, expect, it } from 'vitest';
import { HttpError, abortableSleep, backoffDelay, isRetryable, retry } from '../src/async-and-tree';

describe('isRetryable', () => {
  it('429와 5xx만 재시도하고 4xx는 재시도하지 않는다', () => {
    expect(isRetryable(new HttpError(429, 'x'))).toBe(true);
    expect(isRetryable(new HttpError(503, 'x'))).toBe(true);
    expect(isRetryable(new HttpError(400, 'x'))).toBe(false);
    expect(isRetryable(new HttpError(401, 'x'))).toBe(false);
  });

  it('fetch가 감싼 소켓 오류는 cause.code로 판별한다', () => {
    const wrapped = new TypeError('fetch failed', { cause: { code: 'ECONNRESET' } });
    expect(isRetryable(wrapped)).toBe(true);
  });

  it('프로그래밍 오류와 알 수 없는 값은 재시도하지 않는다', () => {
    expect(isRetryable(new TypeError('x is undefined'))).toBe(false);
    expect(isRetryable(undefined)).toBe(false);
    expect(isRetryable('boom')).toBe(false);
  });
});

describe('backoffDelay', () => {
  it('지터가 없으면 지수로 늘다가 maxMs에서 멈춘다', () => {
    const delays = [1, 2, 3, 4].map((attempt) => backoffDelay(attempt, 100, 250, false));
    expect(delays).toEqual([100, 200, 250, 250]);
  });

  it('Full Jitter는 [0, 상한) 구간에서 고른다', () => {
    expect(backoffDelay(2, 100, 10_000, true, () => 0.5)).toBe(100);
    expect(backoffDelay(2, 100, 10_000, true, () => 0)).toBe(0);
    expect(backoffDelay(2, 100, 10_000, true, () => 0.999)).toBe(199);
  });
});

describe('retry', () => {
  it('최초 시도 뒤 retries번까지 재시도하고 그 뒤에는 던진다', async () => {
    let calls = 0;
    await expect(
      retry(
        async () => {
          calls++;
          throw new HttpError(503, 'down');
        },
        { retries: 3, baseMs: 1 },
      ),
    ).rejects.toThrow('down');
    expect(calls).toBe(4);
  });

  it('재시도할 수 없는 오류는 대기 없이 즉시 던진다', async () => {
    let calls = 0;
    await expect(
      retry(async () => {
        calls++;
        throw new HttpError(400, 'bad request');
      }),
    ).rejects.toThrow('bad request');
    expect(calls).toBe(1);
  });

  it('이미 취소된 signal이면 fn을 호출하지 않는다', async () => {
    const controller = new AbortController();
    controller.abort(new Error('cancelled'));
    let calls = 0;
    await expect(
      retry(
        async () => {
          calls++;
          return 'never';
        },
        { signal: controller.signal },
      ),
    ).rejects.toThrow('cancelled');
    expect(calls).toBe(0);
  });
});

describe('abortableSleep', () => {
  it('대기 중 abort하면 지연 시간을 기다리지 않고 거절한다', async () => {
    const controller = new AbortController();
    const startedAt = Date.now();
    const sleeping = abortableSleep(10_000, controller.signal);
    controller.abort(new Error('client closed'));
    await expect(sleeping).rejects.toThrow('client closed');
    expect(Date.now() - startedAt).toBeLessThan(1_000);
  });
});
```

<details>
<summary><strong>확인 문제 (2장)</strong></summary>

1. `retry(fn, { retries: 3, baseMs: 100, jitter: true, signal })`에서 2회차 실패 직후 백오프 대기 중에 `controller.abort()`가 호출되면, 최대 200ms를 기다린 뒤 실패하는가, 즉시 실패하는가?
2. `promisePool`에서 작업 하나가 거절되면 이미 실행 중인 다른 작업은 어떻게 되는가? 모든 작업의 성공과 실패를 수집하려면 무엇을 써야 하는가?

**해답**:

1. 즉시 실패한다. `abort` 이벤트 핸들러가 `clearTimeout`으로 대기 타이머를 지우고 곧바로 `reject`하기 때문이다. 200ms는 정상 대기의 길이일 뿐이고 취소된 대기는 그 시간을 채우지 않는다.
2. 첫 거절에서 `rejected`가 `true`가 되어 바깥 Promise가 즉시 거절되고, 새 작업은 더 시작되지 않는다(Fail-Fast). 이미 시작된 작업은 취소되지 않고 끝까지 실행되지만 결과는 버려진다. 모든 결과를 모으려면 `promisePoolSettled`를 쓴다.

</details>

<a id="ch3-cache-stampede-defense"></a>
## 3장. 캐시 스탬피드 방어

> **한 줄 요약**: 같은 키의 동시 조회는 진행 중인 Promise 하나를 공유하게 하고, 그 Promise는 성공하든 실패하든 반드시 맵에서 지운다.

인기 상품 캐시 키가 만료된 순간 요청 500건이 동시에 도착하면, 500건이 모두 캐시 미스를 겪고 같은 쿼리를 500번 실행한다. 첫 요청이 조회를 시작할 때 그 Promise를 맵(`inFlight`)에 넣어 두면, 나머지 499건은 새 조회를 만들지 않고 같은 Promise를 기다린다. 읽을 때 캐시를 먼저 보고 없으면 원본에서 읽어 채우는 이 방식을 Cache-Aside라고 한다.

`patterns.ts`에는 이 장의 `CacheAsideService`와 4장의 레이트 리미터가 함께 들어간다. 필요한 import와 주입 토큰을 먼저 모두 적는다.

```ts
// src/patterns.ts
import {
  CanActivate,
  ExecutionContext,
  HttpException,
  HttpStatus,
  Inject,
  Injectable,
  Optional,
} from '@nestjs/common';
import { DatabaseSync } from 'node:sqlite';

export const CACHE_SCHEMA_VERSION = Symbol('CACHE_SCHEMA_VERSION');
export const CACHE_CLOCK = Symbol('CACHE_CLOCK');
export const SQLITE_DB = Symbol('SQLITE_DB');
export const RATE_LIMIT_MAX = Symbol('RATE_LIMIT_MAX');
export const RATE_LIMIT_WINDOW_MS = Symbol('RATE_LIMIT_WINDOW_MS');
export const RATE_LIMIT_TRUST_PROXY = Symbol('RATE_LIMIT_TRUST_PROXY');

interface CacheEntry<T> {
  value: T;
  expiresAt: number;
}

@Injectable()
export class CacheAsideService {
  private readonly store = new Map<string, CacheEntry<unknown>>();
  private readonly inFlight = new Map<string, Promise<unknown>>();
  private readonly schemaVersion: number;

  constructor(
    @Optional() @Inject(CACHE_SCHEMA_VERSION) schemaVersion: number = 1,
    @Optional() @Inject(CACHE_CLOCK) private readonly clock: () => number = Date.now,
  ) {
    this.schemaVersion = schemaVersion;
  }

  formatKey(entity: string, id: string | number): string {
    return `v${this.schemaVersion}:${entity}:${id}`;
  }

  async getOrSet<T>(key: string, ttlMs: number, fetcher: () => Promise<T>): Promise<T> {
    const now = this.clock();
    const cached = this.store.get(key);
    if (cached && cached.expiresAt > now) {
      return cached.value as T;
    }

    if (this.inFlight.has(key)) {
      return this.inFlight.get(key) as Promise<T>;
    }

    const promise = (async () => {
      try {
        // fetcher가 동기로 던져도 finally가 아래의 inFlight.set보다 먼저 실행되지 않도록
        // then 안에서 호출해 첫 await에서 반드시 양보한다.
        const val = await Promise.resolve().then(fetcher);
        this.store.set(key, { value: val, expiresAt: this.clock() + ttlMs });
        return val;
      } finally {
        this.inFlight.delete(key);
      }
    })();

    this.inFlight.set(key, promise);
    return promise;
  }

  invalidate(key: string): void {
    this.store.delete(key);
  }
}
```

키 `v1:users:100`이 비어 있을 때 3건의 `getOrSet(key, 1000, fetcher)`가 동시에 들어오는 경우를 따라가 보자.

| 호출 | `store` / `inFlight` | 동작 |
| :--- | :--- | :--- |
| 1번 | 둘 다 미스 | 비동기 즉시 실행 함수로 `promise`를 만들고 `inFlight`에 등록한다. `fetcher`는 한 번 실행된다. |
| 2번 | `inFlight`에 키가 있음 | DB를 두드리지 않고 같은 `promise`를 돌려받는다. |
| 3번 | `inFlight`에 키가 있음 | 같은 `promise`를 돌려받는다. |
| 완료 | `store`에 기록 후 `finally` | `store.set`이 끝난 뒤 `inFlight.delete(key)`가 실행된다. 이후 요청은 `store` 히트다. |

`ttlMs = 1000`일 때 시각 0에 저장된 값은 `expiresAt = 1000`이다. 시각 999의 호출은 `1000 > 999`라서 저장된 값을 돌려주고, 시각 1000의 호출은 `1000 > 1000`이 거짓이라 만료로 보고 `fetcher`를 다시 실행한다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `fetcher()`가 끝나기를 기다리지 않고 Promise를 즉시 등록 | 결과가 나온 뒤에 등록하면 그 사이의 동시 요청이 모두 새 조회를 시작한다. |
| `finally`에서 성공과 실패 모두 정리 | 일시적 DB 타임아웃으로 `fetcher`가 한 번 거절된 뒤 실패한 Promise가 `inFlight`에 남아, 서버를 재시작할 때까지 같은 키의 모든 후속 조회가 같은 오류를 받는다. |
| `then(fetcher)`로 호출 | `fetcher`가 동기로 던지면 `finally`가 `set`보다 먼저 실행되어 삭제할 항목이 없는 상태로 끝난 뒤, 거절된 Promise가 등록되어 영구히 남는다. |
| 키 앞에 `v{버전}:` 접두사 | 캐시를 Redis처럼 프로세스 밖에 둘 때, 응답 구조가 바뀐 배포 직후 구버전 값이 신버전 코드로 읽혀 오류가 난다. 이 예제의 `Map`은 재시작하면 비워지므로 이름 규칙을 보여 주는 용도다. |
| 시계 주입 | 만료 경계(999와 1000)를 테스트에서 재현할 수 없다. |

이 서비스가 합치는 범위는 한 프로세스 안이다. 인스턴스가 10대면 같은 키가 최대 10번 조회된다. 한 번으로 줄이려면 분산 락이나 외부 캐시의 갱신 잠금이 필요하다.

```ts
// 잘못된 코드: 성공했을 때만 inFlight를 지운다
async function getBad<T>(key: string, fetcher: () => Promise<T>, inFlight: Map<string, Promise<T>>): Promise<T> {
  if (inFlight.has(key)) return inFlight.get(key)!;
  const p = fetcher().then((val) => {
    inFlight.delete(key); // reject되면 이 줄은 실행되지 않는다
    return val;
  });
  inFlight.set(key, p);
  return p;
}
```

DB가 200ms 동안 순단해 첫 `fetcher()`가 거절되면 `.then()`의 삭제 핸들러를 건너뛰어 실패한 Promise가 `inFlight`에 남는다. DB가 복구된 뒤에도 재시작 전까지 모든 후속 요청이 같은 과거 오류를 돌려받는다.

```ts
// test/cache.test.ts
import { describe, expect, it } from 'vitest';
import { CacheAsideService } from '../src/patterns';

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

describe('CacheAsideService', () => {
  it('동시 요청 시 fetcher를 단 1회만 호출하여 캐시 스탬피드를 차단한다', async () => {
    const cache = new CacheAsideService(1);
    let dbFetchCount = 0;
    const mockDbFetcher = async () => {
      dbFetchCount++;
      await sleep(20);
      return { data: 'heavy-query-result' };
    };

    const key = cache.formatKey('users', 100);
    const results = await Promise.all([
      cache.getOrSet(key, 1000, mockDbFetcher),
      cache.getOrSet(key, 1000, mockDbFetcher),
      cache.getOrSet(key, 1000, mockDbFetcher),
    ]);

    expect(key).toBe('v1:users:100');
    expect(results[0]).toEqual({ data: 'heavy-query-result' });
    expect(dbFetchCount).toBe(1);
  });

  it('비동기로 실패한 뒤에도 다음 요청이 새로 실행된다', async () => {
    const cache = new CacheAsideService(1);
    let attempt = 0;
    const failingFetcher = async () => {
      attempt++;
      if (attempt === 1) throw new Error('DB Connection Timeout');
      return 'success';
    };
    const key = cache.formatKey('orders', 1);

    await expect(cache.getOrSet(key, 1000, failingFetcher)).rejects.toThrow('DB Connection Timeout');
    expect(await cache.getOrSet(key, 1000, failingFetcher)).toBe('success');
    expect(attempt).toBe(2);
  });

  it('동기로 던진 오류가 inFlight에 남지 않는다', async () => {
    const cache = new CacheAsideService(1);
    const syncThrow = (() => {
      throw new Error('sync boom');
    }) as () => Promise<string>;

    await expect(cache.getOrSet('k', 1000, syncThrow)).rejects.toThrow('sync boom');
    await expect(cache.getOrSet('k', 1000, async () => 'ok')).resolves.toBe('ok');
  });

  it('만료 경계에서 값을 다시 조회한다', async () => {
    let now = 0;
    const cache = new CacheAsideService(1, () => now);
    let fetchCount = 0;
    const fetcher = async () => ++fetchCount;

    await cache.getOrSet('k', 1000, fetcher);
    now = 999;
    await cache.getOrSet('k', 1000, fetcher);
    expect(fetchCount).toBe(1);

    now = 1000;
    await cache.getOrSet('k', 1000, fetcher);
    expect(fetchCount).toBe(2);
  });
});
```

<details>
<summary><strong>확인 문제 (3장)</strong></summary>

1. `getOrSet`에서 `this.store.set`과 `this.inFlight.delete`의 순서가 반대로 되면(또는 `store.set`이 `fetcher()` 대기 도중이 아니라 완료 뒤 바깥에서 실행되면) 어떤 문제가 생기는가?
2. `ttlMs`를 `0`으로 호출하면 값이 캐시에 남는가? 동시 요청 합치기는 여전히 동작하는가?

**해답**:

1. `inFlight.delete`가 `store.set`보다 먼저 실행되면 그 짧은 틈에 들어온 요청이 아직 채워지지 않은 `store`와 비어 있는 `inFlight`를 보고 `fetcher()`를 한 번 더 실행한다. 이 문서의 구조처럼 `store.set`을 먼저 하고 `finally`에서 `inFlight.delete`를 하면, 성공 시 다음 요청은 곧바로 `store` 히트이고 실패 시에만 재시도가 열린다.
2. `expiresAt = now + 0`이므로 다음 호출에서 `expiresAt > now`가 거짓이 되어 곧바로 만료로 처리된다. 즉 사실상 저장되지 않는다. 진행 중인 조회를 합치는 동작은 `inFlight`가 하므로 그대로 유지된다.

</details>

<a id="ch4-sliding-window-rate-limiter"></a>
## 4장. 슬라이딩 윈도우 레이트 리미터와 프록시 가드

> **한 줄 요약**: 최근 `windowMs` 동안의 요청 시각을 세어 한도를 판정하되, 판정 전체를 `BEGIN IMMEDIATE` 트랜잭션 하나로 묶어 남은 횟수와 `Retry-After`를 원자적으로 계산한다.

### 4.1 레이트 리미터

고정 윈도우(매 분 0초에 카운터 초기화)는 경계에서 짧은 시간에 한도의 두 배가 통과할 수 있다. 59초에 5건, 다음 분 1초에 5건이 모두 허용되기 때문이다. 슬라이딩 윈도우 로그는 요청 시각을 모두 저장하고 `[now - windowMs, now]` 구간의 개수로 판정하므로 이런 경계가 없다.

저장소는 SQLite 파일 하나다. SQLite는 쓰기 잠금이 DB 파일 전체에 걸리므로 별도 서버 없이 여러 프로세스가 같은 파일을 공유할 수 있다. 연결을 만들고 테이블을 준비하는 도우미부터 적는다.

```ts
// src/patterns.ts (이어서 아래에 추가)
export function createSqliteDatabase(path: string): DatabaseSync {
  return new DatabaseSync(path);
}

export function ensureSqliteSchema(db: DatabaseSync): void {
  db.exec(`
    CREATE TABLE IF NOT EXISTS rate_limit_hits (
      client_key TEXT NOT NULL,
      hit_at INTEGER NOT NULL
    );
    CREATE INDEX IF NOT EXISTS rate_limit_hits_idx ON rate_limit_hits (client_key, hit_at);
  `);
}

export interface RateLimitResult {
  allowed: boolean;
  limit: number;
  remaining: number;
  retryAfterSeconds?: number;
}

@Injectable()
export class SlidingWindowRateLimiter {
  private readonly db: DatabaseSync;

  constructor(@Optional() @Inject(SQLITE_DB) db?: DatabaseSync) {
    this.db = db ?? createSqliteDatabase(':memory:');
    ensureSqliteSchema(this.db);
  }

  consume(key: string, limit: number, windowMs: number, now = Date.now()): RateLimitResult {
    // limit = 0이면 아래 거부 경로에서 rows[0]이 없어 TypeError가 나므로 먼저 걸러낸다.
    if (!Number.isInteger(limit) || limit < 1) {
      throw new RangeError(`limit must be a positive integer: ${limit}`);
    }
    const windowStart = now - windowMs;
    const ownsTx = !this.db.isTransaction;
    if (ownsTx) this.db.exec('BEGIN IMMEDIATE');
    try {
      this.db
        .prepare('DELETE FROM rate_limit_hits WHERE client_key = ? AND hit_at <= ?')
        .run(key, windowStart);

      const rows = this.db
        .prepare(
          `SELECT hit_at FROM rate_limit_hits
           WHERE client_key = ? AND hit_at > ?
           ORDER BY hit_at ASC`,
        )
        .all(key, windowStart);

      if (rows.length < limit) {
        this.db
          .prepare('INSERT INTO rate_limit_hits (client_key, hit_at) VALUES (?, ?)')
          .run(key, now);

        if (ownsTx) this.db.exec('COMMIT');
        return {
          allowed: true,
          limit,
          remaining: limit - (rows.length + 1),
        };
      } else {
        const oldest = Number(rows[0].hit_at);
        const retryAfterMs = oldest + windowMs - now;
        const retryAfterSeconds = Math.max(1, Math.ceil(retryAfterMs / 1000));

        if (ownsTx) this.db.exec('COMMIT');
        return {
          allowed: false,
          limit,
          remaining: 0,
          retryAfterSeconds,
        };
      }
    } catch (err) {
      if (ownsTx && this.db.isTransaction) this.db.exec('ROLLBACK');
      throw err;
    }
  }
}
```

`limit = 2`, `windowMs = 1000`에서 시각 10,000, 10,200, 10,400, 11,000에 같은 키로 요청하는 경우를 따라가 보자.

| 요청 시각 | 윈도우 안의 기록 | 판정 | 결과 |
| :--- | :--- | :--- | :--- |
| 10,000 | 없음 | 0 < 2 | 허용, `remaining = 1` |
| 10,200 | `[10000]` | 1 < 2 | 허용, `remaining = 0` |
| 10,400 | `[10000, 10200]` | 2 < 2가 거짓 | 거부. `oldest = 10000`이므로 `10000 + 1000 - 10400 = 600ms`, 올림해 `retryAfterSeconds = 1` |
| 11,000 | `10000 <= 11000 - 1000`이므로 삭제 후 `[10200]` | 1 < 2 | 허용 |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `BEGIN IMMEDIATE` | 같은 DB 파일을 여러 프로세스가 공유할 때, `SELECT`와 `INSERT` 사이에 다른 프로세스의 판정이 끼어들어 두 요청이 같은 개수를 읽고 둘 다 통과해 한도를 넘는다(TOCTOU). 한 프로세스 안에서는 `node:sqlite`가 동기 호출이라 끼어들 틈이 없지만, 파일을 공유하는 순간 필요해진다. |
| `ownsTx` 검사 | 호출자가 이미 연 트랜잭션 안에서 `BEGIN`을 다시 열면 오류가 나고, 반대로 우리가 연 트랜잭션을 닫지 않으면 잠금이 풀리지 않는다. |
| 삭제 조건 `hit_at <= windowStart` | 경계 시각의 기록이 남으면 정확히 `windowMs` 전의 요청이 한도에 계속 포함된다. |
| 거부된 요청은 기록하지 않음 | 거부된 요청까지 기록하면 계속 두드리는 클라이언트는 영원히 풀리지 않는다. |
| `Math.ceil`과 최소 1초 | `Retry-After`가 0이나 소수가 되어 클라이언트가 곧바로 다시 두드리거나 헤더를 해석하지 못한다. |
| `limit` 검증 | `limit = 0`이면 거부 경로에서 `rows[0]`이 없어 `TypeError`가 난다. |

이 구현은 키를 다시 만나야 그 키의 오래된 기록을 지운다. 한 번 왔다 사라진 키의 기록은 남으므로, 운영에서는 `DELETE FROM rate_limit_hits WHERE hit_at <= ?`를 주기적으로 실행하는 정리 작업이 따로 필요하다.

### 4.2 가드와 프록시 신뢰

가드는 요청에서 클라이언트 키를 정하고, 한도를 넘으면 `429`와 `Retry-After`로 응답한다.

`X-Forwarded-For` 헤더는 `client, proxy1, proxy2`처럼 쉼표로 이어진다. 왼쪽 값은 클라이언트가 임의로 써서 보낼 수 있고, 신뢰하는 프록시는 자기가 본 주소를 오른쪽 끝에 덧붙일 뿐이다. 그래서 프록시 뒤에서 서비스할 때만(`trustProxy = true`) 헤더를 읽고, 그때도 가장 오른쪽 값을 쓴다. 이 값은 우리 프록시가 직접 기록한 것이기 때문이다. 이 예제는 신뢰하는 프록시가 한 대라고 가정한다.

```ts
// src/patterns.ts (이어서 아래에 추가)
interface RequestLike {
  ip?: string;
  socket?: { remoteAddress?: string };
  headers?: Record<string, string | string[] | undefined>;
}

interface ResponseLike {
  setHeader(name: string, value: string): void;
}

@Injectable()
export class RateLimitGuard implements CanActivate {
  constructor(
    @Optional()
    @Inject(SlidingWindowRateLimiter)
    private readonly limiter: SlidingWindowRateLimiter = new SlidingWindowRateLimiter(),
    @Optional() @Inject(RATE_LIMIT_MAX) private readonly limit: number = 5,
    @Optional() @Inject(RATE_LIMIT_WINDOW_MS) private readonly windowMs: number = 60000,
    @Optional() @Inject(RATE_LIMIT_TRUST_PROXY) private readonly trustProxy: boolean = false,
  ) {}

  canActivate(context: ExecutionContext): boolean {
    const request = context.switchToHttp().getRequest<RequestLike>();
    const response = context.switchToHttp().getResponse<ResponseLike>();

    let clientKey: string | undefined = request?.ip || request?.socket?.remoteAddress;
    if (this.trustProxy) {
      const rawXff = request?.headers?.['x-forwarded-for'];
      const joined = Array.isArray(rawXff) ? rawXff.join(',') : rawXff;
      // 가장 오른쪽 값은 신뢰하는 프록시가 덧붙인 주소다. 왼쪽 값은 클라이언트가 조작할 수 있다.
      const lastXff = joined
        ?.split(',')
        .map((part) => part.trim())
        .filter(Boolean)
        .pop();
      if (lastXff) {
        clientKey = lastXff;
      }
    }
    const resolvedKey = clientKey || 'anonymous';

    const result = this.limiter.consume(resolvedKey, this.limit, this.windowMs);

    if (response?.setHeader) {
      response.setHeader('X-RateLimit-Limit', String(result.limit));
      response.setHeader('X-RateLimit-Remaining', String(result.remaining));
    }

    if (!result.allowed) {
      if (response?.setHeader) {
        response.setHeader('Retry-After', String(result.retryAfterSeconds));
      }
      throw new HttpException(
        {
          statusCode: HttpStatus.TOO_MANY_REQUESTS,
          message: 'Too Many Requests',
          retryAfterSeconds: result.retryAfterSeconds,
        },
        HttpStatus.TOO_MANY_REQUESTS,
      );
    }

    return true;
  }
}
```

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `trustProxy`가 `true`일 때만 `X-Forwarded-For`를 읽음 | 프록시 없이 직접 노출된 서버에서 헤더를 믿으면 공격자가 요청마다 `X-Forwarded-For: 1.2.3.4`, `1.2.3.5`로 바꿔 보내 한도를 모두 우회한다. |
| 헤더의 가장 오른쪽 값을 사용 | 왼쪽 첫 값을 쓰면 `trustProxy`가 켜져 있어도 공격자가 왼쪽에 임의 주소를 써 넣어 한도를 우회한다. |
| `Retry-After` 응답 헤더 | 클라이언트가 재시도 시점을 추측해야 하므로 곧바로 다시 두드린다. |
| `RATE_LIMIT_*` 토큰과 기본값 | 한도와 윈도우를 바꿀 때마다 코드를 고쳐야 한다. |

```ts
// 잘못된 코드: 프록시 설정과 무관하게 헤더의 첫 값을 신뢰한다
function clientKeyBad(request: { headers: Record<string, string> }): string {
  return String(request.headers['x-forwarded-for']).split(',')[0].trim(); // 공격자가 값을 마음대로 쓴다
}
```

```ts
// test/rate-limit.test.ts
import { ExecutionContext, HttpException } from '@nestjs/common';
import { DatabaseSync } from 'node:sqlite';
import { describe, expect, it } from 'vitest';
import { RateLimitGuard, SlidingWindowRateLimiter } from '../src/patterns';

function newLimiter(): SlidingWindowRateLimiter {
  return new SlidingWindowRateLimiter(new DatabaseSync(':memory:'));
}

describe('SlidingWindowRateLimiter', () => {
  it('윈도우 안에서는 한도까지만 허용하고 Retry-After를 올림해서 돌려준다', () => {
    const limiter = newLimiter();
    expect(limiter.consume('ip', 2, 1000, 10_000)).toEqual({ allowed: true, limit: 2, remaining: 1 });
    expect(limiter.consume('ip', 2, 1000, 10_200)).toEqual({ allowed: true, limit: 2, remaining: 0 });
    expect(limiter.consume('ip', 2, 1000, 10_400)).toEqual({
      allowed: false,
      limit: 2,
      remaining: 0,
      retryAfterSeconds: 1,
    });
    expect(limiter.consume('ip', 2, 1000, 11_000).allowed).toBe(true);
  });

  it('정확히 windowMs가 지난 기록은 윈도우 밖으로 본다', () => {
    const limiter = newLimiter();
    limiter.consume('ip', 1, 1000, 10_000);
    expect(limiter.consume('ip', 1, 1000, 10_999).allowed).toBe(false);
    expect(limiter.consume('ip', 1, 1000, 11_000).allowed).toBe(true);
  });

  it('키마다 따로 세고, limit가 1보다 작으면 RangeError를 던진다', () => {
    const limiter = newLimiter();
    limiter.consume('a', 1, 1000, 10_000);
    expect(limiter.consume('b', 1, 1000, 10_000).allowed).toBe(true);
    expect(() => limiter.consume('a', 0, 1000, 10_000)).toThrow(RangeError);
  });
});

describe('RateLimitGuard', () => {
  function contextFor(request: object, headers: Record<string, string>): ExecutionContext {
    return {
      switchToHttp: () => ({
        getRequest: () => request,
        getResponse: () => ({
          setHeader: (name: string, value: string) => {
            headers[name] = value;
          },
        }),
      }),
    } as unknown as ExecutionContext;
  }

  it('한도를 넘기면 429와 Retry-After 헤더로 응답한다', () => {
    const guard = new RateLimitGuard(newLimiter(), 1, 60_000, false);
    const headers: Record<string, string> = {};

    expect(guard.canActivate(contextFor({ ip: '1.2.3.4' }, headers))).toBe(true);
    try {
      guard.canActivate(contextFor({ ip: '1.2.3.4' }, headers));
      expect.unreachable('두 번째 요청은 거부되어야 한다');
    } catch (error) {
      expect(error).toBeInstanceOf(HttpException);
      expect((error as HttpException).getStatus()).toBe(429);
    }
    expect(Number(headers['Retry-After'])).toBeGreaterThanOrEqual(1);
    expect(headers['X-RateLimit-Remaining']).toBe('0');
  });

  it('trustProxy가 켜져 있어도 왼쪽 값을 바꿔 한도를 우회할 수 없다', () => {
    const guard = new RateLimitGuard(newLimiter(), 1, 60_000, true);
    const headers: Record<string, string> = {};
    const request = (xff: string) => ({ ip: '10.0.0.1', headers: { 'x-forwarded-for': xff } });

    expect(guard.canActivate(contextFor(request('evil-1, 9.9.9.9'), headers))).toBe(true);
    expect(() => guard.canActivate(contextFor(request('evil-2, 9.9.9.9'), headers))).toThrow(HttpException);
  });
});
```

<details>
<summary><strong>확인 문제 (4장)</strong></summary>

1. `consume('user-ip', 2, 1000, now)`가 10,000ms와 10,200ms에 통과한 뒤 10,400ms에 세 번째 요청을 받았을 때 `retryAfterSeconds`가 1이 되는 계산을 보여라.
2. `trustProxy`가 `true`인데 `X-Forwarded-For: 1.1.1.1, 2.2.2.2`가 들어오면 어느 값이 키가 되고, 왜 그 값인가?

**해답**:

1. 가장 오래된 기록이 `oldest = 10000`이고 `windowMs = 1000`이므로 `retryAfterMs = 10000 + 1000 - 10400 = 600`이다. `Math.ceil(600 / 1000)`은 1이고 `Math.max(1, 1)`도 1이므로 `retryAfterSeconds`는 1이다.
2. `2.2.2.2`다. 신뢰하는 프록시는 자기가 본 주소를 오른쪽 끝에 덧붙이므로 가장 오른쪽 값만 우리 쪽이 기록한 값이고, `1.1.1.1`은 클라이언트가 써 넣은 값일 수 있다.

</details>

<a id="ch5-transactional-outbox"></a>
## 5장. Transactional Outbox

> **한 줄 요약**: 주문과 이벤트를 한 트랜잭션에 저장하고, 워커는 행 잠금과 임대 시각으로 이벤트를 안전하게 가져가며, 죽은 워커의 이벤트는 임대가 만료되면 되살린다.

이벤트 하나가 거치는 상태는 다음과 같다.

```mermaid
stateDiagram-v2
    [*] --> PENDING: 주문과 같은 트랜잭션에서 저장
    PENDING --> PROCESSING: 선점 (attempts가 1 늘고 임대 시작)
    PROCESSING --> COMPLETED: completeEvent
    PROCESSING --> PENDING: 임대 만료, 시도 횟수가 남았으면 백오프 뒤 다시 노출
    PROCESSING --> DEAD: 임대 만료, 시도 횟수를 모두 썼으면 격리
```

이 장은 1.2절의 기준 시나리오를 그대로 추적한다. 시각은 모두 인자로 주입한 값이며 실제 시계가 아니다.

### 5.1 타입, 스키마, 테스트용 풀

테이블은 세 개다. `orders`는 비즈니스 데이터, `outbox_events`는 전달할 이벤트, `processed_webhook_events`는 6장에서 쓰는 수신 측 중복 제거 기록이다.

```sql
-- src/sql/schema.sql
CREATE TABLE IF NOT EXISTS orders (
  id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id TEXT NOT NULL,
  item_name TEXT NOT NULL,
  amount INTEGER NOT NULL CHECK (amount > 0),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS outbox_events (
  id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  aggregate_type TEXT NOT NULL,
  aggregate_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  payload JSONB NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'DEAD')),
  attempts INTEGER NOT NULL DEFAULT 0,
  max_attempts INTEGER NOT NULL DEFAULT 3,
  next_visible_at TIMESTAMPTZ NOT NULL,
  lease_expires_at TIMESTAMPTZ,
  worker_id TEXT,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 선점 쿼리는 PENDING 행만 id 순서로 읽으므로 그 행들만 색인한다.
CREATE INDEX IF NOT EXISTS outbox_claim_idx ON outbox_events (id) WHERE status = 'PENDING';

CREATE TABLE IF NOT EXISTS processed_webhook_events (
  event_id TEXT PRIMARY KEY,
  received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

`outbox_events`의 열은 다음 뜻이다.

| 열 | 의미 |
| :--- | :--- |
| `status` | `PENDING`(전달 대기), `PROCESSING`(워커가 임대 중), `COMPLETED`(전달 끝), `DEAD`(자동 재시도 중단) |
| `attempts` | 선점될 때마다 1씩 오른다. 임대 세대 번호 역할도 한다(5.3절). |
| `next_visible_at` | 이 시각 이후에만 선점할 수 있다. 재시도 백오프를 표현한다. |
| `lease_expires_at` | 선점한 워커의 유효 시각이다. |
| `worker_id` | 지금 임대 중인 워커다. |

PostgreSQL 드라이버 `pg`는 열 이름을 `snake_case` 그대로 돌려준다. 코드의 타입은 `camelCase` 필드를 쓰므로, 읽는 모든 쿼리에서 `AS "camelCase"` 별칭을 붙인 열 목록(`EVENT_COLUMNS`)을 공유한다. 별칭을 빼먹으면 `ev.maxAttempts`가 `undefined`가 되어 `attempts < undefined`가 항상 거짓이 되고, 시도 횟수가 남은 이벤트도 곧바로 `DEAD`가 된다.

아래 파일은 레코드 타입, DB 풀 인터페이스, 그리고 DB 없이 단위 테스트를 돌리기 위한 `InMemoryPostgresPool`을 담는다. `InMemoryPostgresPool`은 이 문서가 쓰는 SQL 문장의 앞부분만 알아보고 배열을 갱신하는 가짜이며, 트랜잭션 롤백이나 행 잠금은 흉내 내지 않는다.

```ts
// src/outbox-db.ts
import type { QueryResultRow } from 'pg';

export type OutboxStatus = 'PENDING' | 'PROCESSING' | 'COMPLETED' | 'DEAD';

export interface OrderRecord {
  id: number;
  userId: string;
  itemName: string;
  amount: number;
}

export interface OutboxEventRecord {
  id: number;
  aggregateType: string;
  aggregateId: string;
  eventType: string;
  payload: Record<string, unknown>;
  status: OutboxStatus;
  attempts: number;
  maxAttempts: number;
  nextVisibleAt: Date;
  leaseExpiresAt: Date | null;
  workerId: string | null;
  updatedAt: Date;
}

/** snake_case 열을 camelCase 필드로 바꿔 읽는 열 목록. */
export const ORDER_COLUMNS = `id, user_id AS "userId", item_name AS "itemName", amount`;
export const EVENT_COLUMNS = `id, aggregate_type AS "aggregateType", aggregate_id AS "aggregateId",
  event_type AS "eventType", payload, status, attempts, max_attempts AS "maxAttempts",
  next_visible_at AS "nextVisibleAt", lease_expires_at AS "leaseExpiresAt",
  worker_id AS "workerId", updated_at AS "updatedAt"`;

export interface QueryReply<R> {
  rows: R[];
  rowCount: number | null;
}

export interface IOutboxQueryable {
  query<R extends QueryResultRow = any>(sql: string, params?: unknown[]): Promise<QueryReply<R>>;
}

export interface IOutboxClient extends IOutboxQueryable {
  release(): void;
}

/** pg의 Pool과 아래 InMemoryPostgresPool이 함께 만족하는 최소 인터페이스. */
export interface IOutboxDbPool extends IOutboxQueryable {
  connect(): Promise<IOutboxClient>;
}

export class InMemoryPostgresPool implements IOutboxDbPool {
  readonly orders: OrderRecord[] = [];
  readonly outboxEvents: OutboxEventRecord[] = [];
  readonly processedWebhookEventIds = new Set<string>();

  async connect(): Promise<IOutboxClient> {
    return { query: (sql, params) => this.query(sql, params), release: () => undefined };
  }

  async query<R extends QueryResultRow = any>(sql: string, params: unknown[] = []): Promise<QueryReply<R>> {
    const text = sql.replace(/\s+/g, ' ').trim();
    const reply = (rows: unknown[], rowCount: number | null = rows.length): QueryReply<R> => ({
      rows: rows as R[],
      rowCount,
    });

    if (/^(BEGIN|COMMIT|ROLLBACK)$/.test(text)) return reply([], null);

    if (text.startsWith('INSERT INTO orders')) {
      const [userId, itemName, amount] = params as [string, string, number];
      const order: OrderRecord = { id: this.orders.length + 1, userId, itemName, amount };
      this.orders.push(order);
      return reply([{ ...order }]);
    }

    if (text.startsWith('INSERT INTO outbox_events')) {
      const [aggregateType, aggregateId, eventType, payload, status, attempts, maxAttempts, nextVisibleAt] =
        params as [string, string, string, Record<string, unknown>, OutboxEventRecord['status'], number, number, Date];
      const event: OutboxEventRecord = {
        id: this.outboxEvents.length + 1,
        aggregateType,
        aggregateId,
        eventType,
        payload,
        status,
        attempts,
        maxAttempts,
        nextVisibleAt,
        leaseExpiresAt: null,
        workerId: null,
        updatedAt: nextVisibleAt,
      };
      this.outboxEvents.push(event);
      return reply([{ ...event }]);
    }

    if (text.startsWith("UPDATE outbox_events SET status = 'PROCESSING'")) {
      const [workerId, leaseExpiresAt, now, batchSize] = params as [string, Date, Date, number];
      const claimed = this.outboxEvents
        .filter((e) => e.status === 'PENDING' && e.nextVisibleAt <= now)
        .sort((a, b) => a.id - b.id)
        .slice(0, batchSize);
      for (const e of claimed) {
        e.status = 'PROCESSING';
        e.workerId = workerId;
        e.attempts += 1;
        e.leaseExpiresAt = leaseExpiresAt;
        e.updatedAt = now;
      }
      return reply(claimed.map((e) => ({ ...e })));
    }

    if (text.startsWith("UPDATE outbox_events SET status = 'COMPLETED'")) {
      const [id, workerId, attempts, now] = params as [number, string, number, Date];
      const target = this.outboxEvents.find(
        (e) => e.id === id && e.workerId === workerId && e.attempts === attempts && e.status === 'PROCESSING',
      );
      if (!target) return reply([], 0);
      target.status = 'COMPLETED';
      target.workerId = null;
      target.leaseExpiresAt = null;
      target.updatedAt = now;
      return reply([], 1);
    }

    if (text.startsWith('INSERT INTO processed_webhook_events')) {
      const [eventId] = params as [string];
      if (this.processedWebhookEventIds.has(eventId)) return reply([], 0);
      this.processedWebhookEventIds.add(eventId);
      return reply([], 1);
    }

    throw new Error(`InMemoryPostgresPool이 모르는 SQL이다: ${text.slice(0, 50)}`);
  }
}
```

### 5.2 트랜잭션 쓰기와 배치 선점

이제 저장소 클래스를 만든다. 첫 번째 메서드는 주문과 이벤트를 쓰고, 두 번째 메서드는 워커가 일을 가져간다. 이 파일은 6장과 7장에서도 이어서 쓰므로 필요한 import를 모두 적는다.

```ts
// src/outbox-webhook-sse-graph.ts
import * as crypto from 'node:crypto';
import { Observable, Subject, concat, from, of } from 'rxjs';
import { RetryOptions, promisePool, retry } from './async-and-tree';
import {
  EVENT_COLUMNS,
  IOutboxClient,
  IOutboxDbPool,
  InMemoryPostgresPool,
  ORDER_COLUMNS,
  OrderRecord,
  OutboxEventRecord,
} from './outbox-db';

export class TransactionalOutboxRepository {
  constructor(private readonly db: IOutboxDbPool) {}

  /**
   * amount는 서버가 가격표에서 정한 값이어야 한다.
   * 요청 본문에서 받은 금액을 그대로 넘기면 클라이언트가 가격을 정하게 된다.
   */
  async createOrderWithOutbox(
    userId: string,
    itemName: string,
    amount: number,
    eventType = 'ORDER_CREATED',
    now: Date = new Date(),
  ): Promise<{ order: OrderRecord; event: OutboxEventRecord }> {
    if (!Number.isInteger(amount) || amount <= 0) {
      throw new RangeError(`amount must be a positive integer: ${amount}`);
    }

    const client = await this.db.connect();
    try {
      await client.query('BEGIN');

      const orderRes = await client.query<OrderRecord>(
        `INSERT INTO orders (user_id, item_name, amount) VALUES ($1, $2, $3) RETURNING ${ORDER_COLUMNS}`,
        [userId, itemName, amount],
      );
      const order = orderRes.rows[0];

      const eventPayload = { orderId: order.id, userId, itemName, amount };
      const eventRes = await client.query<OutboxEventRecord>(
        `INSERT INTO outbox_events
          (aggregate_type, aggregate_id, event_type, payload, status, attempts, max_attempts, next_visible_at)
         VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
         RETURNING ${EVENT_COLUMNS}`,
        ['ORDER', String(order.id), eventType, eventPayload, 'PENDING', 0, 3, now],
      );
      const event = eventRes.rows[0];

      await client.query('COMMIT');
      return { order, event };
    } catch (err) {
      // ROLLBACK 자체가 실패해도 원래 오류를 가리지 않는다.
      await client.query('ROLLBACK').catch(() => undefined);
      throw err;
    } finally {
      client.release();
    }
  }

  async claimBatchSkipLocked(
    workerId: string,
    batchSize: number,
    leaseSeconds: number,
    now: Date = new Date(),
  ): Promise<OutboxEventRecord[]> {
    const leaseExpiresAt = new Date(now.getTime() + leaseSeconds * 1000);

    const query = `
      UPDATE outbox_events
      SET status = 'PROCESSING',
          worker_id = $1,
          attempts = attempts + 1,
          lease_expires_at = $2,
          updated_at = $3
      WHERE id IN (
        SELECT id FROM outbox_events
        WHERE status = 'PENDING'
          AND next_visible_at <= $3
        ORDER BY id ASC
        LIMIT $4
        FOR UPDATE SKIP LOCKED
      )
      RETURNING ${EVENT_COLUMNS};
    `;

    const res = await this.db.query<OutboxEventRecord>(query, [
      workerId,
      leaseExpiresAt,
      now,
      batchSize,
    ]);
    // UPDATE ... RETURNING은 행 순서를 보장하지 않으므로 id 순으로 정렬해 돌려준다.
    return res.rows.sort((a, b) => a.id - b.id);
  }
}
```

기준 시나리오에서 `createOrderWithOutbox`는 같은 `client` 연결 위에서 `BEGIN`, `INSERT orders`, `INSERT outbox_events`, `COMMIT`을 차례로 수행한다. 두 `INSERT` 중 하나라도 실패하면 `ROLLBACK`되므로 주문만 남고 이벤트가 사라지는 일이 없다. 이후 `worker-A`가 `claimBatchSkipLocked('worker-A', 2, 10, t0)`을 실행하면 서브쿼리가 id 1과 2의 행 잠금을 잡고, 같은 문장 안에서 `PROCESSING`, `attempts = 1`, `lease_expires_at = t0 + 10s`로 바꾼다. 같은 시각의 `worker-B`는 `FOR UPDATE SKIP LOCKED` 덕분에 잠긴 1과 2를 기다리지 않고 건너뛰어 3과 4를 가져간다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 두 `INSERT`를 한 트랜잭션에 | 이벤트 저장이 실패해도 주문만 남거나, 반대로 주문 없는 이벤트가 나간다. |
| `ROLLBACK`과 `client.release()` | 실패한 트랜잭션의 연결이 풀에 돌아가지 않아 연결이 고갈된다. |
| 이벤트는 저장만 하고 전송은 워커가 | 외부 웹훅이 느리거나 죽어도 주문 트랜잭션이 대기하거나 롤백되지 않는다. |
| `FOR UPDATE SKIP LOCKED` | 일반 `FOR UPDATE`는 앞선 워커의 트랜잭션이 끝날 때까지 기다리므로, 선점 구간이 직렬화되어 워커를 늘려도 처리량이 한 대분에 머문다. |
| 선택과 갱신을 한 문장으로 | 선택과 갱신이 별개 문장이면 그 사이에 다른 워커가 같은 행을 선택해 중복 전달된다. |
| `next_visible_at <= now` 조건 | 실패한 이벤트가 백오프 시간을 무시하고 곧바로 다시 선점된다. |
| `now` 인자 | 이벤트의 `next_visible_at`을 실제 시각으로 채우면 테스트에서 고정한 시각보다 미래가 되어 선점 쿼리가 빈 결과를 낸다. |
| `AS "camelCase"` 열 목록 | 읽은 행의 `maxAttempts` 등이 `undefined`가 되어 5.3절의 판정이 틀어진다. |
| `amount` 검증 | 0이나 음수, 소수 금액이 저장된다. |

`ORDER BY id`는 대체로 오래된 이벤트부터 가져가게 할 뿐, 여러 워커 사이의 처리 순서를 보장하지 않는다. 완료된 이벤트는 계속 쌓이므로 운영에서는 `COMPLETED` 행을 일정 기간 뒤 지우는 작업이 따로 필요하다.

```ts
// 잘못된 코드: 주문을 확정한 뒤 트랜잭션 밖에서 웹훅을 직접 호출한다
async function createOrderBad(db: IOutboxDbPool, webhookUrl: string, userId: string, amount: number) {
  const order = await db.query('INSERT INTO orders (user_id, item_name, amount) VALUES ($1, $2, $3) RETURNING *', [
    userId,
    '프리미엄 구독',
    amount,
  ]);
  // 이 줄 이후에 프로세스가 죽거나 웹훅이 504를 돌려주면 주문은 있는데 이벤트는 어디에도 없다
  await fetch(webhookUrl, { method: 'POST', body: JSON.stringify(order.rows[0]) });
  return order.rows[0];
}
```

장애 타임라인은 다음과 같다. `t0`에 `INSERT orders`가 확정된다. `t1`에 외부 호출을 기다리던 컨테이너가 메모리 부족으로 재시작되거나 504 타임아웃이 난다. `t2`에는 결제 주문은 DB에 있지만 알림과 정산 이벤트는 흔적 없이 사라졌고, 수동 대사 전에는 발견되지 않는다.

### 5.3 완료 기록과 임대 회수

전송이 끝난 워커는 상태를 `COMPLETED`로 바꿔야 한다. 이때 조심할 점은 늦게 끝난 워커가 남의 임대를 덮어쓰는 일이다. 워커 A의 임대가 만료되어 C가 같은 이벤트를 가져갔는데 A가 뒤늦게 "완료"를 기록하면, C가 처리 중에 죽어도 이벤트는 이미 완료로 보인다. 그래서 `completeEvent`는 `worker_id`와 `attempts`가 선점 당시 값과 같을 때만 갱신한다. `attempts`는 선점할 때마다 오르므로 임대 세대 번호로 쓸 수 있다.

임대 회수(`reapExpiredLeases`)는 두 환경에서 같은 규칙을 쓴다. 시도 횟수가 남았으면 `1초 x 2^(attempts - 1)` 뒤에 다시 보이게 `PENDING`으로 돌리고, 모두 썼으면 `DEAD`로 격리한다. 이 규칙을 순수 함수 `planRetryOrDead`로 한 곳에 두고, 테스트용 풀과 PostgreSQL 두 분기가 함께 쓴다.

```ts
// src/outbox-webhook-sse-graph.ts (TransactionalOutboxRepository 위에 추가)
export type RetryPlan = { status: 'PENDING'; nextVisibleAt: Date } | { status: 'DEAD' };

/** 시도 횟수가 남았으면 백오프 뒤 PENDING, 모두 썼으면 DEAD. */
export function planRetryOrDead(
  attempts: number,
  maxAttempts: number,
  now: Date,
  baseBackoffMs: number,
): RetryPlan {
  if (attempts < maxAttempts) {
    const backoff = baseBackoffMs * Math.pow(2, attempts - 1);
    return { status: 'PENDING', nextVisibleAt: new Date(now.getTime() + backoff) };
  }
  return { status: 'DEAD' };
}
```

```ts
// src/outbox-webhook-sse-graph.ts (TransactionalOutboxRepository 클래스 안, claimBatchSkipLocked 아래에 추가)
  /** 선점 당시의 worker_id와 attempts가 그대로일 때만 완료로 바꾼다. 아니면 false(임대를 잃은 워커)다. */
  async completeEvent(event: OutboxEventRecord, now: Date = new Date()): Promise<boolean> {
    const res = await this.db.query(
      `UPDATE outbox_events
       SET status = 'COMPLETED', worker_id = NULL, lease_expires_at = NULL, updated_at = $4
       WHERE id = $1 AND worker_id = $2 AND attempts = $3 AND status = 'PROCESSING'`,
      [event.id, event.workerId, event.attempts, now],
    );
    return res.rowCount === 1;
  }

  async reapExpiredLeases(
    now: Date = new Date(),
    baseBackoffMs = 1000,
  ): Promise<{ reaped: number; retried: number; dead: number }> {
    if (this.db instanceof InMemoryPostgresPool) {
      const expired = this.db.outboxEvents.filter(
        (e) => e.status === 'PROCESSING' && e.leaseExpiresAt !== null && e.leaseExpiresAt <= now,
      );

      let retried = 0;
      let dead = 0;

      for (const ev of expired) {
        const plan = planRetryOrDead(ev.attempts, ev.maxAttempts, now, baseBackoffMs);
        ev.status = plan.status;
        ev.workerId = null;
        ev.leaseExpiresAt = null;
        ev.updatedAt = now;
        if (plan.status === 'PENDING') {
          ev.nextVisibleAt = plan.nextVisibleAt;
          retried++;
        } else {
          dead++;
        }
      }
      return { reaped: expired.length, retried, dead };
    }

    const client = await this.db.connect();
    try {
      await client.query('BEGIN');
      const expiredRes = await client.query<{ id: number; attempts: number; maxAttempts: number }>(
        `SELECT id, attempts, max_attempts AS "maxAttempts" FROM outbox_events
         WHERE status = 'PROCESSING' AND lease_expires_at <= $1
         FOR UPDATE`,
        [now],
      );

      let retried = 0;
      let dead = 0;

      for (const ev of expiredRes.rows) {
        const plan = planRetryOrDead(ev.attempts, ev.maxAttempts, now, baseBackoffMs);
        if (plan.status === 'PENDING') {
          await client.query(
            `UPDATE outbox_events
             SET status = 'PENDING', worker_id = NULL, lease_expires_at = NULL, next_visible_at = $1, updated_at = $2
             WHERE id = $3`,
            [plan.nextVisibleAt, now, ev.id],
          );
          retried++;
        } else {
          await client.query(
            `UPDATE outbox_events
             SET status = 'DEAD', worker_id = NULL, lease_expires_at = NULL, updated_at = $1
             WHERE id = $2`,
            [now, ev.id],
          );
          dead++;
        }
      }

      await client.query('COMMIT');
      return { reaped: expiredRes.rows.length, retried, dead };
    } catch (e) {
      await client.query('ROLLBACK').catch(() => undefined);
      throw e;
    } finally {
      client.release();
    }
  }
```

기준 시나리오의 `t0 + 2s`에 `worker-B`가 3과 4를 `completeEvent`로 `COMPLETED`로 바꾼다. 이벤트 1과 2는 `attempts = 1`, `lease_expires_at = t0 + 10s`이고, 회수기를 시각별로 호출하면 다음과 같다.

| 호출 | 판정 | 결과 |
| :--- | :--- | :--- |
| `t0 + 5s`에 `reapExpiredLeases` | `t0 + 10s <= t0 + 5s`가 거짓 | 회수 0건. 정상 처리 중일 수 있는 임대를 뺏지 않는다. |
| `t0 + 15s`에 `reapExpiredLeases` | `t0 + 10s <= t0 + 15s` | 1과 2를 회수한다. `attempts(1) < 3`이므로 `PENDING`, `nextVisibleAt = t0 + 15s + 1000 * 2^0 ms = t0 + 16s` |
| `t0 + 15s`에 선점 | `next_visible_at(t0 + 16s) <= t0 + 15s`가 거짓 | 빈 결과 |
| `t0 + 16s`에 선점 | `t0 + 16s <= t0 + 16s` | 1과 2가 `attempts = 2`로 선점된다. |

시도 횟수를 모두 쓴 이벤트는 같은 규칙으로 `DEAD`가 된다. `attempts = 3`인 독성 메시지(Poison Pill)의 임대가 또 만료되면 `attempts(3) < 3`이 거짓이므로 `DEAD`로 가고, 더는 자동으로 선점되지 않는다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `completeEvent`의 `worker_id`와 `attempts` 조건 | 임대를 잃은 워커의 늦은 완료가 새 소유자의 작업을 완료로 바꿔, 새 소유자가 죽으면 이벤트가 영구히 전달되지 않는다. |
| 회수 조건 `lease_expires_at <= now` | 조건 없이 오래된 `PROCESSING`을 모두 되살리면 정상적으로 느린 작업을 다른 워커가 가로채 중복 전송한다. |
| 회수기 자체가 없음 | 워커가 죽은 이벤트가 `PROCESSING`에 영구히 남아 고아가 된다. |
| `DEAD` 격리 | 항상 실패하는 독성 이벤트가 무한히 재시도되어 워커 시간을 계속 소모한다. |
| `planRetryOrDead`를 한 곳에 | 두 분기에 백오프 규칙이 따로 있으면 한쪽만 고쳐져 재시도 간격이 달라진다. |
| PostgreSQL 분기의 `FOR UPDATE` | 회수기 두 대가 동시에 실행되면 같은 행을 두 번 갱신한다. |

```ts
// 잘못된 코드: 임대 만료 조건 없이 PROCESSING을 모두 되돌린다
async function reapBad(db: IOutboxDbPool): Promise<void> {
  await db.query(`UPDATE outbox_events SET status = 'PENDING' WHERE status = 'PROCESSING'`);
  // 전송 중인 정상 작업까지 PENDING으로 돌아가 다른 워커가 같은 이벤트를 또 보낸다
}
```

### 5.4 릴레이 한 바퀴

릴레이는 선점, 전송, 완료 기록을 한 번 수행하는 `relayOnce`다. 배치 안의 이벤트는 2장의 `promisePool`로 동시 실행 수를 제한하고(Bulkhead), 이벤트 하나의 일시 오류는 `retry`로 임대 안에서 짧게 재시도한다. 재시도 루프는 임대 시간이 지나면 `AbortSignal.timeout`으로 멈춘다. 임대가 끝난 뒤에도 전송을 계속하면 다른 워커가 같은 이벤트를 가져가 중복 전송이 되기 때문이다.

```ts
// src/outbox-webhook-sse-graph.ts (이어서 아래에 추가)
/** 이벤트 하나를 외부로 보낸다. 실패하면 거절해야 하고, 취소 신호를 받으면 요청을 중단해야 한다. */
export type EventSender = (event: OutboxEventRecord, signal?: AbortSignal) => Promise<void>;

export interface RelayOptions {
  workerId: string;
  batchSize: number;
  leaseSeconds: number;
  /** 한 배치 안에서 동시에 전송할 이벤트 수(Bulkhead). */
  concurrency: number;
  now: () => Date;
  /** 임대 안에서의 짧은 재시도 설정. 기본은 추가 2회, 기본 대기 200ms. */
  retry?: RetryOptions;
  /** 완료 기록까지 끝난 이벤트마다 호출된다. SSE 알림 등에 쓴다. */
  onDelivered?: (event: OutboxEventRecord) => void;
}

export interface RelayTally {
  delivered: number;
  failed: number;
  stale: number;
}

export async function relayOnce(
  repo: TransactionalOutboxRepository,
  send: EventSender,
  options: RelayOptions,
): Promise<RelayTally> {
  const { workerId, batchSize, leaseSeconds, concurrency, now, onDelivered } = options;
  const batch = await repo.claimBatchSkipLocked(workerId, batchSize, leaseSeconds, now());

  const outcomes = await promisePool(
    batch.map((event) => async (): Promise<keyof RelayTally> => {
      try {
        await retry((_attempt, signal) => send(event, signal), {
          retries: 2,
          baseMs: 200,
          jitter: true,
          ...options.retry,
          signal: AbortSignal.timeout(leaseSeconds * 1000),
        });
      } catch {
        // 임대가 만료되면 회수기가 이 이벤트를 되살린다.
        return 'failed';
      }
      if (!(await repo.completeEvent(event, now()))) return 'stale';
      onDelivered?.(event);
      return 'delivered';
    }),
    concurrency,
  );

  const tally: RelayTally = { delivered: 0, failed: 0, stale: 0 };
  for (const outcome of outcomes) tally[outcome]++;
  return tally;
}
```

배치가 이벤트 1, 2, 3이고 2번만 `502`로 실패하는 경우(`retry.retries = 0`)를 따라가 보자.

| 이벤트 | 전송 | 기록 | 결과 |
| :--- | :--- | :--- | :--- |
| 1 | 성공 | `completeEvent`가 `true` | `delivered` |
| 2 | `502` 거절 | 기록하지 않는다. 임대가 만료될 때 회수기가 되살린다. | `failed` |
| 3 | 성공 | `completeEvent`가 `true` | `delivered` |

반환값은 `{ delivered: 2, failed: 1, stale: 0 }`이다. `relayOnce`를 일정 간격으로 부르는 반복은 `setInterval`이나 `@nestjs/schedule`로 붙이며, 이전 실행이 끝나기 전에 다음 실행이 겹치지 않게 막는 처리가 필요하다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 전송 성공 뒤에 완료 기록 | 전송과 완료 기록 사이에 프로세스가 죽으면 임대 만료 후 같은 이벤트가 다시 전송된다. 이것이 최소 1회 전달이며, 받는 쪽의 중복 제거(6장)가 짝으로 필요하다. |
| `AbortSignal.timeout(leaseSeconds * 1000)` | 임대가 끝난 뒤에도 재시도가 계속되어 다른 워커와 같은 이벤트를 동시에 전송한다. |
| 임대 시간은 전송 최악 시간보다 길게 | 임대가 전송 시간보다 짧으면 정상 처리 중에도 회수되어 중복 전송이 일상이 된다. |
| `promisePool`로 배치 안 동시성 제한 | 배치 크기만큼 동시 요청이 한꺼번에 나가 외부 서버와 소켓 풀이 포화된다. |
| `onDelivered`는 완료 기록 뒤에 호출 | 완료 기록 전에 알리면 기록이 실패했을 때 알림만 나간 상태가 된다. |

실패한 이벤트는 임대가 끝날 때까지 `PROCESSING`에 머물다 회수기가 되살리므로, 재시도 간격은 임대 시간과 회수기 실행 주기의 영향을 받는다. 실패 즉시 백오프로 넘기는 경로는 이 예제가 다루지 않는다.

### 5.5 크래시 복구 테스트

테스트는 `InMemoryPostgresPool`로 돌아가므로 DB가 필요 없다. 기준 시나리오의 시각과 데이터를 그대로 쓴다.

```ts
// test/outbox.test.ts
import { beforeEach, describe, expect, it } from 'vitest';
import { HttpError } from '../src/async-and-tree';
import { TransactionalOutboxRepository, relayOnce } from '../src/outbox-webhook-sse-graph';
import { InMemoryPostgresPool } from '../src/outbox-db';

const t0 = new Date('2026-11-11T12:00:00Z');
const at = (seconds: number) => new Date(t0.getTime() + seconds * 1000);

let pool: InMemoryPostgresPool;
let repo: TransactionalOutboxRepository;

beforeEach(() => {
  pool = new InMemoryPostgresPool();
  repo = new TransactionalOutboxRepository(pool);
});

async function seed(count: number): Promise<void> {
  for (let i = 1; i <= count; i++) {
    await repo.createOrderWithOutbox(`user-${100 + i}`, '프리미엄 구독', 29_000, 'ORDER_CREATED', t0);
  }
}

describe('트랜잭션 쓰기', () => {
  it('주문과 이벤트가 함께 저장된다', async () => {
    const { order, event } = await repo.createOrderWithOutbox('user-101', '프리미엄 구독', 29_000, 'ORDER_CREATED', t0);
    expect(order.id).toBe(1);
    expect(event).toMatchObject({ status: 'PENDING', attempts: 0, maxAttempts: 3 });
    expect(event.payload).toMatchObject({ orderId: 1, amount: 29_000 });
  });

  it('금액이 양의 정수가 아니면 거절한다', async () => {
    await expect(repo.createOrderWithOutbox('u', 'i', 0)).rejects.toThrow(RangeError);
    await expect(repo.createOrderWithOutbox('u', 'i', 10.5)).rejects.toThrow(RangeError);
  });
});

describe('배치 선점', () => {
  it('워커가 서로 다른 이벤트를 가져가고 남은 것이 없으면 빈 결과를 받는다', async () => {
    await seed(4);
    expect((await repo.claimBatchSkipLocked('worker-A', 2, 10, t0)).map((e) => e.id)).toEqual([1, 2]);
    expect((await repo.claimBatchSkipLocked('worker-B', 2, 10, t0)).map((e) => e.id)).toEqual([3, 4]);
    expect(await repo.claimBatchSkipLocked('worker-C', 2, 10, t0)).toHaveLength(0);
  });

  it('보일 시각이 되지 않은 이벤트는 가져가지 않는다', async () => {
    await seed(1);
    expect(await repo.claimBatchSkipLocked('worker-A', 1, 10, at(-1))).toHaveLength(0);
  });
});

describe('크래시 복구', () => {
  it('기준 시나리오: worker-A가 죽으면 임대 만료 뒤 이벤트가 되살아난다', async () => {
    await seed(4);
    await repo.claimBatchSkipLocked('worker-A', 2, 10, t0);
    const batchB = await repo.claimBatchSkipLocked('worker-B', 2, 10, t0);

    for (const event of batchB) {
      expect(await repo.completeEvent(event, at(2))).toBe(true);
    }

    expect(await repo.reapExpiredLeases(at(5))).toEqual({ reaped: 0, retried: 0, dead: 0 });
    expect(await repo.reapExpiredLeases(at(15))).toEqual({ reaped: 2, retried: 2, dead: 0 });

    const revived = pool.outboxEvents[0];
    expect(revived).toMatchObject({ status: 'PENDING', attempts: 1, workerId: null });
    expect(revived.nextVisibleAt.getTime()).toBe(at(16).getTime());

    expect(await repo.claimBatchSkipLocked('worker-C', 2, 10, at(15))).toHaveLength(0);
    const batchC = await repo.claimBatchSkipLocked('worker-C', 2, 10, at(16));
    expect(batchC.map((e) => [e.id, e.attempts])).toEqual([
      [1, 2],
      [2, 2],
    ]);
  });

  it('백오프는 시도 횟수에 따라 두 배로 늘고, 시도를 모두 쓰면 DEAD가 된다', async () => {
    await seed(1);
    await repo.claimBatchSkipLocked('worker-A', 1, 10, t0);
    await repo.reapExpiredLeases(at(15)); // attempts 1이므로 1초 뒤인 at(16)

    await repo.claimBatchSkipLocked('worker-A', 1, 10, at(16));
    await repo.reapExpiredLeases(at(30)); // attempts 2이므로 2초 뒤
    expect(pool.outboxEvents[0].status).toBe('PENDING');
    expect(pool.outboxEvents[0].nextVisibleAt.getTime()).toBe(at(32).getTime());

    await repo.claimBatchSkipLocked('worker-A', 1, 10, at(32));
    expect(await repo.reapExpiredLeases(at(50))).toEqual({ reaped: 1, retried: 0, dead: 1 });
    expect(pool.outboxEvents[0].status).toBe('DEAD');
    expect(await repo.claimBatchSkipLocked('worker-A', 1, 10, at(100))).toHaveLength(0);
  });

  it('임대를 잃은 워커의 늦은 완료는 거절된다', async () => {
    await seed(1);
    const [stale] = await repo.claimBatchSkipLocked('worker-A', 1, 10, t0);
    await repo.reapExpiredLeases(at(15));
    const [current] = await repo.claimBatchSkipLocked('worker-C', 1, 10, at(16));

    expect(await repo.completeEvent(stale, at(20))).toBe(false);
    expect(pool.outboxEvents[0].status).toBe('PROCESSING');

    expect(await repo.completeEvent(current, at(21))).toBe(true);
    expect(pool.outboxEvents[0].status).toBe('COMPLETED');
  });
});

describe('릴레이', () => {
  it('성공은 COMPLETED로 바꾸고, 전송 실패는 PROCESSING에 남겨 회수기에 맡긴다', async () => {
    await seed(3);
    const notified: number[] = [];

    const tally = await relayOnce(
      repo,
      async (event) => {
        if (event.id === 2) throw new HttpError(502, 'bad gateway');
      },
      {
        workerId: 'worker-A',
        batchSize: 10,
        leaseSeconds: 10,
        concurrency: 2,
        now: () => t0,
        retry: { retries: 0 },
        onDelivered: (event) => notified.push(event.id),
      },
    );

    expect(tally).toEqual({ delivered: 2, failed: 1, stale: 0 });
    expect(notified.sort((a, b) => a - b)).toEqual([1, 3]);
    expect(pool.outboxEvents.map((e) => e.status)).toEqual(['COMPLETED', 'PROCESSING', 'COMPLETED']);
  });
});
```

실제 PostgreSQL에서 `SKIP LOCKED`를 확인하려면 8장의 환경별 확인 방법을 따른다.

<details>
<summary><strong>확인 문제 (5장)</strong></summary>

1. `attempts = 2`가 된 이벤트(`maxAttempts = 3`)의 임대가 `t0 + 20s`에 만료되어 `reapExpiredLeases(now, 1000)`이 실행되면 `status`와 `nextVisibleAt`은 어떻게 바뀌는가?
2. `completeEvent`의 조건에서 `attempts = $3`을 빼면 어떤 사고가 날 수 있는가?

**해답**:

1. `attempts(2) < maxAttempts(3)`이므로 `status`는 `PENDING`으로 돌아가고, `backoff = 1000 * 2^(2 - 1) = 2000ms`가 적용되어 `nextVisibleAt`은 `now + 2000ms`가 된다. 이후 세 번째 선점에서 또 만료되면 그때 `DEAD`가 된다.
2. 같은 워커 이름이 다시 선점한 경우(재시작한 프로세스가 같은 `workerId`를 쓰는 경우)에, 이전 선점의 늦은 완료가 새 선점의 작업을 완료로 바꾼다. 새 선점이 처리 중에 죽어도 이벤트는 완료로 보여 영구히 전달되지 않는다.

</details>

<a id="ch6-webhook-hmac-and-deduplication"></a>
## 6장. 웹훅 서명 검증과 중복 제거

> **한 줄 요약**: 서명은 `{timestamp}.{원본 본문}` 전체에 대해 만들고, 받는 쪽은 시각 허용 오차, 서명 길이, 상수 시간 비교 순서로 검증한 뒤, 서명된 본문 안의 이벤트 id로 중복을 걸러낸다.

웹훅 수신 서버는 요청이 약속한 상대가 보낸 것인지, 중간에 바뀌지 않았는지, 예전 요청을 다시 보낸 것은 아닌지를 확인해야 한다. 그래서 보내는 쪽은 비밀 키로 HMAC 서명을 만들어 헤더에 싣고, 받는 쪽은 같은 계산을 해서 비교한다.

서명 대상은 본문만이 아니라 `{timestamp}.{원본 본문}`이다. 타임스탬프를 서명에 포함하지 않으면 공격자가 가로챈 요청의 타임스탬프 헤더만 최신 값으로 바꿔 허용 오차 검사를 통과할 수 있다. 본문은 파싱하지 않은 원본 바이트로 해시해야 하므로, 실제 NestJS 서버에서는 `rawBody: true` 옵션이 필요하다(0.1절).

```ts
// src/outbox-webhook-sse-graph.ts (이어서 아래에 추가)
/** 보내는 쪽이 헤더에 넣을 서명. 타임스탬프는 초 단위 에포크다. */
export function signWebhook(secret: string, timestampSeconds: number, rawBody: Buffer | string): string {
  const digest = crypto
    .createHmac('sha256', secret)
    .update(`${timestampSeconds}.`)
    .update(rawBody)
    .digest('hex');
  return `sha256=${digest}`;
}

export interface VerifyWebhookOptions {
  payload: Buffer | string | undefined;
  headerSignature: string | undefined;
  timestampHeader: string | undefined;
  secret: string;
  toleranceSeconds?: number;
  nowSeconds?: number;
}

export type VerifyWebhookResult = { valid: true } | { valid: false; reason: string };

export function verifyWebhookSignature(options: VerifyWebhookOptions): VerifyWebhookResult {
  const {
    payload,
    headerSignature,
    timestampHeader,
    secret,
    toleranceSeconds = 300,
    nowSeconds = Math.floor(Date.now() / 1000),
  } = options;

  // 빈 본문('')은 유효한 입력이므로 undefined만 누락으로 본다.
  if (payload === undefined || !headerSignature || !timestampHeader || !secret) {
    return { valid: false, reason: 'MISSING_PARAMETERS' };
  }

  // parseInt는 '123abc'를 123으로 읽는다. 숫자만 허용한다.
  if (!/^\d{1,12}$/.test(timestampHeader)) {
    return { valid: false, reason: 'INVALID_TIMESTAMP' };
  }
  const timestamp = Number(timestampHeader);
  if (Math.abs(nowSeconds - timestamp) > toleranceSeconds) {
    return { valid: false, reason: 'TIMESTAMP_OUT_OF_TOLERANCE' };
  }

  // 보내는 쪽이 서명한 것은 헤더 문자열 그대로이고, 본문은 받은 바이트 그대로 해시한다.
  const computedHash = crypto
    .createHmac('sha256', secret)
    .update(`${timestampHeader}.`)
    .update(payload)
    .digest('hex');

  const cleanHeaderSig = headerSignature.replace(/^(v1=|sha256=)/, '').trim().toLowerCase();

  const expectedBuffer = Buffer.from(computedHash, 'utf8');
  const actualBuffer = Buffer.from(cleanHeaderSig, 'utf8');

  // timingSafeEqual은 길이가 다르면 false가 아니라 RangeError를 던지므로 먼저 거른다.
  if (expectedBuffer.byteLength !== actualBuffer.byteLength) {
    return { valid: false, reason: 'SIGNATURE_LENGTH_MISMATCH' };
  }

  const isMatch = crypto.timingSafeEqual(expectedBuffer, actualBuffer);
  if (!isMatch) {
    return { valid: false, reason: 'SIGNATURE_MISMATCH' };
  }

  return { valid: true };
}
```

`nowSeconds = 1_000_000`, `toleranceSeconds = 300`일 때 몇 가지 입력을 따라가 보자.

| 입력 | 판정 |
| :--- | :--- |
| 타임스탬프 `1000000`, 올바른 서명 | 유효 |
| 타임스탬프 `999700`(정확히 300초 전) | `300 > 300`이 거짓이므로 허용 |
| 타임스탬프 `999699`(301초 전) | `TIMESTAMP_OUT_OF_TOLERANCE` |
| 타임스탬프 `123abc` | `INVALID_TIMESTAMP` |
| 서명이 짧음(`sha256=abcd`) | `SIGNATURE_LENGTH_MISMATCH`. `timingSafeEqual`에 도달하지 않는다. |
| 본문을 한 글자 바꿈 | `SIGNATURE_MISMATCH` |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 서명에 타임스탬프 포함 | 공격자가 헤더의 타임스탬프만 최신으로 바꿔 허용 오차 검사를 통과시킨다. |
| 허용 오차(300초) 검사 | 가로챈 요청을 며칠 뒤 그대로 다시 보내도 서명이 여전히 맞는다. |
| 원본 바이트로 해시 | 본문을 파싱했다가 다시 직렬화한 문자열로 해시하면 공백이나 키 순서가 달라져 정상 요청이 거절된다. |
| `crypto.timingSafeEqual` | `===`로 문자열을 비교하면 앞부분이 맞을수록 비교가 오래 걸리는 경우가 있어, 응답 시간으로 서명을 한 글자씩 추측할 여지가 생긴다. |
| `byteLength` 비교를 먼저 | 길이가 다른 값을 `timingSafeEqual`에 넘기면 `RangeError`가 나서 서버 오류(500)가 된다. |
| 타임스탬프를 숫자만 허용 | `parseInt`가 `123abc`를 `123`으로 읽어, 보낸 쪽이 서명한 문자열과 다른 값이 검사에 쓰인다. |

허용 오차는 재전송 방어의 전부가 아니다. 300초 안에 같은 요청을 다시 보내면 서명과 시각이 모두 유효하다. 이 구간의 재전송과 Outbox의 최소 1회 전달이 만드는 중복은 이벤트 id 중복 제거가 막는다. 이벤트 id는 서명된 본문 안에서 읽어야 한다. 서명되지 않은 헤더의 id를 쓰면 공격자가 id만 바꿔 같은 본문을 새 이벤트처럼 다시 보낼 수 있다.

중복 제거는 처리와 같은 트랜잭션으로 해야 한다. id를 먼저 기록하고 처리하다 실패하면, 그 이벤트는 기록만 남아 영영 처리되지 않는다.

```ts
// src/outbox-webhook-sse-graph.ts (이어서 아래에 추가)
/**
 * eventId를 처음 보는 경우에만 work를 실행하고 true를 돌려준다.
 * work가 실패하면 기록도 함께 롤백되므로 같은 이벤트가 다시 오면 다시 처리된다.
 */
export async function processWebhookOnce(
  db: IOutboxDbPool,
  eventId: string,
  work: (client: IOutboxClient) => Promise<void>,
): Promise<boolean> {
  const client = await db.connect();
  try {
    await client.query('BEGIN');
    const res = await client.query(
      `INSERT INTO processed_webhook_events (event_id) VALUES ($1) ON CONFLICT (event_id) DO NOTHING`,
      [eventId],
    );
    if (res.rowCount !== 1) {
      await client.query('ROLLBACK');
      return false;
    }
    await work(client);
    await client.query('COMMIT');
    return true;
  } catch (err) {
    await client.query('ROLLBACK').catch(() => undefined);
    throw err;
  } finally {
    client.release();
  }
}

export interface ReceiveWebhookInput {
  rawBody: Buffer | string | undefined;
  signature: string | undefined;
  timestamp: string | undefined;
  secret: string;
  nowSeconds: number;
}

function readEventId(rawBody: Buffer | string | undefined): string | null {
  try {
    const parsed = JSON.parse(String(rawBody ?? '')) as { id?: unknown };
    return typeof parsed.id === 'string' && parsed.id.length > 0 ? parsed.id : null;
  } catch {
    return null;
  }
}

/** 서명 검증, 서명된 본문에서 id 읽기, 중복 제거를 차례로 수행한다. 컨트롤러는 이 결과를 HTTP 응답으로 옮기기만 한다. */
export async function receiveWebhook(
  db: IOutboxDbPool,
  input: ReceiveWebhookInput,
  work: (client: IOutboxClient) => Promise<void> = async () => undefined,
): Promise<{ status: 200 | 400 | 401; duplicate?: boolean }> {
  const verdict = verifyWebhookSignature({
    payload: input.rawBody,
    headerSignature: input.signature,
    timestampHeader: input.timestamp,
    secret: input.secret,
    nowSeconds: input.nowSeconds,
  });
  // 실패 사유는 로그에만 남기고 응답에는 싣지 않는다. 어느 검사에서 막혔는지가 공격자에게 단서가 된다.
  if (!verdict.valid) return { status: 401 };

  const eventId = readEventId(input.rawBody);
  if (eventId === null) return { status: 400 };

  const processed = await processWebhookOnce(db, eventId, work);
  return { status: 200, duplicate: !processed };
}
```

기본키가 같은 `INSERT`가 동시에 들어오면 PostgreSQL에서는 두 번째가 첫 번째 트랜잭션이 끝날 때까지 기다린다. 첫 번째가 COMMIT하면 두 번째는 충돌로 건너뛰고, 롤백하면 두 번째가 삽입에 성공해 처리를 이어받는다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 이벤트 id를 서명된 본문에서 읽음 | 헤더의 id를 쓰면 공격자가 id만 바꿔 같은 요청을 새 이벤트로 통과시킨다. |
| 중복 확인과 처리를 한 트랜잭션에 | id만 먼저 기록하고 처리가 실패하면 그 이벤트는 다시 와도 건너뛰어 영구히 처리되지 않는다. |
| `ON CONFLICT DO NOTHING`과 `rowCount` | 먼저 `SELECT`로 확인하고 삽입하면 그 사이에 같은 id가 끼어들어 두 번 처리된다. |
| 실패 사유를 응답에 넣지 않음 | 어느 검사에서 막혔는지가 노출되어 공격자가 우회 방법을 좁혀 간다. |
| 인증된 요청만 본문 파싱 | 서명이 맞지 않는 임의의 본문을 파싱하느라 자원을 쓴다. |

```ts
// 잘못된 코드: 타임스탬프 없이 본문만 해시하고 문자열 ===로 비교한다
function verifyBad(rawBody: string, sig: string, secret: string): boolean {
  const expected = crypto.createHmac('sha256', secret).update(rawBody).digest('hex');
  return expected === sig;
}
```

장애 타임라인은 다음과 같다. `t0`에 공격자가 정상 결제 웹훅 한 건의 본문과 서명을 가로챈다. `t1`에 사흘 뒤 같은 패킷을 그대로 다시 보낸다. 시각이 서명에 없으므로 `t2`에도 서명이 맞아 중복 입금이나 권한 부여가 통과된다.

```ts
// test/webhook.test.ts
import { describe, expect, it } from 'vitest';
import { InMemoryPostgresPool } from '../src/outbox-db';
import { receiveWebhook, signWebhook, verifyWebhookSignature } from '../src/outbox-webhook-sse-graph';

const secret = 'test-secret';
const now = 1_000_000;
const body = JSON.stringify({ id: '1', type: 'ORDER_CREATED' });

const verify = (overrides: Partial<Parameters<typeof verifyWebhookSignature>[0]> = {}) =>
  verifyWebhookSignature({
    payload: body,
    headerSignature: signWebhook(secret, now, body),
    timestampHeader: String(now),
    secret,
    nowSeconds: now,
    ...overrides,
  });

describe('verifyWebhookSignature', () => {
  it('올바른 서명은 통과하고 Buffer와 문자열 본문이 같은 결과를 낸다', () => {
    expect(verify()).toEqual({ valid: true });
    expect(verify({ payload: Buffer.from(body, 'utf8') })).toEqual({ valid: true });
  });

  it('본문이 바뀌면 거절한다', () => {
    expect(verify({ payload: body + ' ' })).toEqual({ valid: false, reason: 'SIGNATURE_MISMATCH' });
  });

  it('타임스탬프 헤더만 최신 값으로 바꿔도 서명이 맞지 않는다', () => {
    const oldSignature = signWebhook(secret, now - 1000, body);
    expect(verify({ headerSignature: oldSignature })).toEqual({ valid: false, reason: 'SIGNATURE_MISMATCH' });
  });

  it('허용 오차 경계를 정확히 구분한다', () => {
    const at = (age: number) =>
      verify({ timestampHeader: String(now - age), headerSignature: signWebhook(secret, now - age, body) });
    expect(at(300)).toEqual({ valid: true });
    expect(at(301)).toEqual({ valid: false, reason: 'TIMESTAMP_OUT_OF_TOLERANCE' });
  });

  it('숫자가 아닌 타임스탬프와 길이가 다른 서명은 예외 없이 거절한다', () => {
    expect(verify({ timestampHeader: '123abc' })).toEqual({ valid: false, reason: 'INVALID_TIMESTAMP' });
    expect(verify({ headerSignature: 'sha256=abcd' })).toEqual({ valid: false, reason: 'SIGNATURE_LENGTH_MISMATCH' });
  });

  it('빈 본문도 서명이 맞으면 유효하고, 본문이 없으면 누락이다', () => {
    expect(verify({ payload: '', headerSignature: signWebhook(secret, now, '') })).toEqual({ valid: true });
    expect(verify({ payload: undefined })).toEqual({ valid: false, reason: 'MISSING_PARAMETERS' });
  });
});

describe('receiveWebhook', () => {
  const input = {
    rawBody: body,
    signature: signWebhook(secret, now, body),
    timestamp: String(now),
    secret,
    nowSeconds: now,
  };

  it('같은 이벤트 id는 한 번만 처리하고 두 번째는 duplicate로 응답한다', async () => {
    const db = new InMemoryPostgresPool();
    let handled = 0;
    const work = async () => {
      handled++;
    };

    expect(await receiveWebhook(db, input, work)).toEqual({ status: 200, duplicate: false });
    expect(await receiveWebhook(db, input, work)).toEqual({ status: 200, duplicate: true });
    expect(handled).toBe(1);
  });

  it('서명이 틀리면 401이고 처리하지 않는다', async () => {
    const db = new InMemoryPostgresPool();
    expect(await receiveWebhook(db, { ...input, signature: 'sha256=' + '0'.repeat(64) })).toEqual({ status: 401 });
    expect(db.processedWebhookEventIds.size).toBe(0);
  });

  it('서명된 본문에 id가 없으면 400이다', async () => {
    const noId = JSON.stringify({ type: 'ORDER_CREATED' });
    const result = await receiveWebhook(new InMemoryPostgresPool(), {
      ...input,
      rawBody: noId,
      signature: signWebhook(secret, now, noId),
    });
    expect(result).toEqual({ status: 400 });
  });
});
```

테스트용 풀은 트랜잭션 롤백을 흉내 내지 않으므로, "처리가 실패하면 기록도 되돌려진다"는 성질은 실제 PostgreSQL에서만 확인된다.

<details>
<summary><strong>확인 문제 (6장)</strong></summary>

1. `verifyWebhookSignature`에서 `expectedBuffer.byteLength !== actualBuffer.byteLength` 검사를 `crypto.timingSafeEqual` 호출 바로 앞에 두는 이유는 무엇인가?
2. 공격자가 가로챈 요청의 `X-Timestamp`만 현재 시각으로 바꿔 다시 보내면 어떻게 되는가?

**해답**:

1. Node.js의 `crypto.timingSafeEqual(a, b)`는 두 버퍼의 바이트 길이가 다르면 `false`를 돌려주지 않고 `RangeError`를 던진다. 검증되지 않은 외부 입력이 서버 오류를 일으키지 않도록, 길이 불일치를 먼저 잡아 `SIGNATURE_LENGTH_MISMATCH` 결과 객체로 정상 거절한다.
2. 서명은 `{timestamp}.{본문}` 전체에 대해 만들어졌으므로, 바뀐 타임스탬프로 다시 계산한 서명이 헤더의 서명과 달라 `SIGNATURE_MISMATCH`가 된다. 서명에 시각이 없고 허용 오차 검사만 있었다면 통과했을 것이다.

</details>

<a id="ch7-sse-reconnect-and-replay"></a>
## 7장. SSE 재연결과 리플레이

> **한 줄 요약**: 서버는 최근 이벤트를 링 버퍼에 보관해 `Last-Event-ID` 이후의 놓친 이벤트를 먼저 보내고 실시간 스트림으로 이어 붙이며, 보낼 수 없을 때는 `resync-required`로 알린다.

SSE 연결은 네트워크가 끊기면 브라우저가 자동으로 다시 접속하며, 마지막으로 받은 이벤트의 id를 `Last-Event-ID` 헤더에 담아 보낸다. 서버는 그 id 뒤의 이벤트를 먼저 보내고 이어서 실시간 이벤트를 보내야 한다.

이 재생이 정확하려면 클라이언트가 링 버퍼 용량보다 오래 끊겨 이벤트가 이미 밀려난 경우를 구분해야 한다. 이 경우 스트림 재생만으로는 복구할 수 없으므로 `resync-required` 제어 이벤트를 먼저 내려, 클라이언트가 REST 조회로 전체 상태를 다시 맞춘 뒤 이어 가도록 한다. 서버가 아직 발행하지 않은 번호나 숫자가 아닌 값을 보낸 경우도 같은 방식으로 처리한다.

```ts
// src/outbox-webhook-sse-graph.ts (이어서 아래에 추가)
export interface SseEvent {
  id: number;
  event: string;
  data: unknown;
  timestamp: number;
}

/** 헤더 문자열을 숫자 id로 바꾼다. 비어 있으면 처음 접속이다. 숫자가 아니면 NaN이 되어 재동기화로 처리된다. */
export function parseLastEventId(header: string | undefined): number | undefined {
  if (header === undefined || header === '') return undefined;
  return Number(header);
}

export class SseEventStreamBroker {
  private ringBuffer: SseEvent[] = [];
  private nextId = 1;
  private readonly eventSubject = new Subject<SseEvent>();

  constructor(
    public readonly capacity = 1000,
    private readonly now: () => number = Date.now,
  ) {
    if (!Number.isInteger(capacity) || capacity < 1) {
      throw new RangeError(`capacity must be a positive integer: ${capacity}`);
    }
  }

  publish(event: string, data: unknown): SseEvent {
    const sseEvent: SseEvent = {
      id: this.nextId++,
      event,
      data,
      timestamp: this.now(),
    };

    this.ringBuffer.push(sseEvent);
    if (this.ringBuffer.length > this.capacity) {
      this.ringBuffer.shift(); // 오래된 것부터 밀어낸다.
    }

    this.eventSubject.next(sseEvent);
    return sseEvent;
  }

  subscribe(lastEventId?: number): Observable<SseEvent> {
    if (lastEventId === undefined || lastEventId === null) {
      return this.eventSubject.asObservable();
    }

    const headId = this.nextId - 1;
    const oldestId = this.ringBuffer.length > 0 ? this.ringBuffer[0].id : this.nextId;
    // 요청한 id의 다음 이벤트가 버퍼에 남아 있어야 빠짐없이 재생할 수 있다.
    const replayable = Number.isInteger(lastEventId) && lastEventId <= headId && lastEventId >= oldestId - 1;
    if (!replayable) {
      // 이 이벤트의 id가 현재 끝 지점이므로, 클라이언트가 다음에 재접속할 때 이 값부터 이어 간다.
      const resync: SseEvent = {
        id: headId,
        event: 'resync-required',
        data: { headId },
        timestamp: this.now(),
      };
      return concat(of(resync), this.eventSubject.asObservable());
    }

    const missedEvents = this.ringBuffer.filter((e) => e.id > lastEventId);
    return concat(from(missedEvents), this.eventSubject.asObservable());
  }
}
```

기준 시나리오는 이렇다. 이벤트 `1, 2, 3`이 발행된 뒤 클라이언트가 `lastEventId = 1`로 재접속하고, 이어서 이벤트 `4`가 발행된다.

| 단계 | 동작 | 클라이언트가 받는 것 |
| :--- | :--- | :--- |
| 구독 | `headId = 3`, `oldestId = 1`, `1 >= 0`이고 `1 <= 3`이므로 재생 가능 | `2`, `3` |
| 이어 붙임 | 재생이 끝나자마자 실시간 스트림을 구독 | 이후 발행분 |
| 4 발행 | `eventSubject.next` | `4` |

최종적으로 `[2, 3, 4]`가 순서대로 도착한다. 용량이 2인 브로커에 이벤트 4개를 발행하면 버퍼에는 3과 4만 남는다. 이때 `lastEventId = 2`로 재접속하면 `2 >= 3 - 1`이 참이라 `[3, 4]`를 재생하고, `lastEventId = 1`로 재접속하면 `1 >= 2`가 거짓이라 `resync-required`를 받는다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 재생 후 실시간으로 `concat` | 실시간 스트림만 돌려주면 끊겨 있던 사이에 발행된 이벤트가 영구히 사라진다. |
| 버퍼 용량 상한 | 이벤트가 쌓이기만 해 장시간 운영 서버의 메모리가 계속 늘어난다. |
| 밀려난 구간 감지 후 `resync-required` | 놓친 이벤트가 있는데도 재생이 정상으로 보여 클라이언트가 조용히 어긋난다. |
| 재동기화 이벤트의 id를 현재 끝 지점으로 | id가 없으면 브라우저는 마지막 id를 바꾸지 않아, 재접속할 때마다 다시 재동기화를 받는다. |
| 아직 발행하지 않은 번호도 재동기화 | 서버가 재시작되어 번호가 처음부터 다시 매겨졌는데 클라이언트가 더 큰 번호를 들고 오면, 아무것도 재생하지 않고 정상으로 보인다. |
| `capacity` 검증 | 용량 0이면 모든 이벤트가 곧바로 밀려나 재생이 한 번도 되지 않는다. |

이 브로커는 번호만 비교하므로, 서버가 재시작된 뒤 클라이언트의 번호가 새 서버의 발행 범위 안에 들어오면 서로 다른 이벤트를 같은 번호로 오인한다. 재시작이 잦거나 인스턴스가 여러 대라면 id에 프로세스 고유 값을 함께 넣는 확장이 필요하다. 또한 버퍼가 프로세스 메모리에 있으므로 재접속이 다른 인스턴스로 가면 재생할 수 없다.

```ts
// 잘못된 코드: 재접속한 클라이언트에게 실시간 스트림만 연결한다
function subscribeBad(live: Subject<SseEvent>, _lastEventId?: number): Observable<SseEvent> {
  return live.asObservable(); // 끊겨 있던 사이의 이벤트는 다시 받을 방법이 없다
}
```

```ts
// test/sse.test.ts
import { describe, expect, it } from 'vitest';
import { SseEvent, SseEventStreamBroker, parseLastEventId } from '../src/outbox-webhook-sse-graph';

function collect(broker: SseEventStreamBroker, lastEventId?: number) {
  const received: SseEvent[] = [];
  const subscription = broker.subscribe(lastEventId).subscribe((ev) => received.push(ev));
  return { received, stop: () => subscription.unsubscribe() };
}

describe('SseEventStreamBroker', () => {
  it('Last-Event-ID 기준 누락 이벤트를 먼저 보내고 실시간 스트림을 이어 붙인다', () => {
    const broker = new SseEventStreamBroker(100);
    broker.publish('order.created', { orderId: 1 });
    broker.publish('order.created', { orderId: 2 });
    broker.publish('order.created', { orderId: 3 });

    const { received, stop } = collect(broker, 1);
    broker.publish('order.created', { orderId: 4 });
    stop();

    expect(received.map((e) => e.id)).toEqual([2, 3, 4]);
  });

  it('Last-Event-ID가 없으면 이후에 발행된 이벤트만 받는다', () => {
    const broker = new SseEventStreamBroker(100);
    broker.publish('order.created', {});
    const { received, stop } = collect(broker);
    broker.publish('order.created', {});
    stop();
    expect(received.map((e) => e.id)).toEqual([2]);
  });

  it('버퍼에서 밀려난 구간을 요청하면 resync-required를 먼저 보낸다', () => {
    const broker = new SseEventStreamBroker(2);
    for (let i = 0; i < 4; i++) broker.publish('order.created', { i }); // 버퍼에는 3, 4만 남는다

    const tooOld = collect(broker, 1);
    tooOld.stop();
    expect(tooOld.received[0]).toMatchObject({ event: 'resync-required', id: 4 });

    const boundary = collect(broker, 2);
    boundary.stop();
    expect(boundary.received.map((e) => e.id)).toEqual([3, 4]);
  });

  it('아직 발행하지 않은 번호나 숫자가 아닌 값도 resync-required를 보낸다', () => {
    const broker = new SseEventStreamBroker(100);
    broker.publish('order.created', {});

    const future = collect(broker, 99);
    future.stop();
    expect(future.received[0].event).toBe('resync-required');

    const garbage = collect(broker, parseLastEventId('abc'));
    garbage.stop();
    expect(garbage.received[0].event).toBe('resync-required');
  });

  it('빈 헤더는 처음 접속으로 보고, 잘못된 용량은 거절한다', () => {
    expect(parseLastEventId('')).toBeUndefined();
    expect(parseLastEventId('5')).toBe(5);
    expect(() => new SseEventStreamBroker(0)).toThrow(RangeError);
  });
});
```

릴레이와 브로커의 연결은 `relayOnce`의 `onDelivered`에 `(event) => broker.publish('order.delivered', { id: event.id })`를 넘기는 것으로 끝난다. 이 알림은 완료 기록 뒤에 보내는 최선 노력이며, 그 사이에 프로세스가 죽어 알림이 빠지더라도 클라이언트가 재접속 때 `resync-required`나 REST 조회로 상태를 맞춘다는 전제를 둔다. 이 예제는 주기적 하트비트를 보내지 않으므로, 유휴 연결을 일정 시간 뒤 끊는 프록시 앞에서는 15초 안팎의 하트비트 이벤트가 추가로 필요하다.

<details>
<summary><strong>확인 문제 (7장)</strong></summary>

1. 용량이 2인 브로커에 이벤트 4개를 발행한 뒤 `Last-Event-ID`가 `2`인 클라이언트와 `1`인 클라이언트가 각각 재접속하면 무엇을 받는가?
2. `subscribe`가 `concat(from(missedEvents), live$)`를 쓰지 않고 `live$`만 돌려주면 어떤 이벤트가 사라지는가?

**해답**:

1. 버퍼에는 3과 4가 남아 있다. `2`는 다음 이벤트인 3이 버퍼에 있으므로 `3`, `4`를 재생받는다. `1`은 다음 이벤트인 2가 이미 밀려났으므로 재생 없이 `resync-required`를 받는다.
2. 연결이 끊겨 있던 사이에 발행된 이벤트가 영구히 사라진다. 실시간 `Subject`는 구독하기 전에 발행된 값을 다시 주지 않기 때문이다.

</details>

<a id="ch8-environment-variations"></a>
## 8장. 환경별 변주: 같은 원형, 다른 저장소

> **한 줄 요약**: "동시에 달려드는 호출 중 하나만 일을 가져간다"는 같은 원형(1.2절의 원형 ①)이, 일이 저장된 곳이 메모리인지 PostgreSQL인지 SQLite 파일인지에 따라 다른 잠금 수단으로 구현된다.

기준 시나리오의 데이터를 그대로 쓴다. 작업 1부터 4까지가 `PENDING`이고, `worker-A`와 `worker-B`가 같은 시각 `t0`에 하나씩 가져가려 한다.

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| 단일 Node 프로세스, 메모리 배열 | 잠금 없이 `find` 뒤 곧바로 상태를 바꾼다. | 이벤트 루프는 한 번에 콜백 하나만 실행한다. `find`와 상태 변경 사이에 `await`가 없으면 다른 호출이 끼어들 수 없다. |
| PostgreSQL, 워커 여러 대 | 선택과 갱신을 한 문장으로 쓰고 `FOR UPDATE SKIP LOCKED`로 잠긴 행을 건너뛴다. | 워커가 서로 다른 프로세스와 연결이고, 행 단위 잠금이 있으며, 기다리지 않고 건너뛰어야 워커를 늘린 만큼 처리량이 는다. |
| SQLite 파일을 여러 프로세스가 공유 | `BEGIN IMMEDIATE`로 DB 파일 전체의 쓰기 잠금을 먼저 잡은 뒤 선택과 갱신을 한다. | 행 잠금과 `SKIP LOCKED`가 없고 쓰기 잠금이 파일 전체에 걸린다. 한 번에 한 프로세스만 쓰므로 순서대로 처리된다. |
| 단위 테스트의 `InMemoryPostgresPool` | 같은 SQL 문장의 앞부분을 알아보고 배열을 갱신한다. 잠금과 롤백은 없다. | DB 없이 빠르게 규칙(백오프, `DEAD`, 완료 조건)을 확인하기 위해서다. 대신 잠금과 롤백은 PostgreSQL에서 따로 확인해야 한다. |

세 환경의 선점 코드를 한 파일에 나란히 놓는다. PostgreSQL 문장은 실행하지 않고 문자열로만 둔다.

```ts
// src/env-variation.ts
import { DatabaseSync } from 'node:sqlite';

export interface Job {
  id: number;
  status: 'PENDING' | 'PROCESSING';
  attempts: number;
  leaseUntil: number;
}

// ① 단일 프로세스: find와 변경 사이에 await가 없으므로 잠금이 필요 없다.
export function claimNextInMemory(jobs: Job[], nowMs: number, leaseMs: number): Job | null {
  const target = jobs.find((j) => j.status === 'PENDING');
  if (!target) return null;
  target.status = 'PROCESSING';
  target.attempts += 1;
  target.leaseUntil = nowMs + leaseMs;
  return target;
}

// ② PostgreSQL: 5.2절의 선점 쿼리를 한 건짜리로 줄인 모양이다. 다른 연결이 잠근 행은 건너뛴다.
export const CLAIM_ONE_POSTGRES = `
  UPDATE outbox_events
  SET status = 'PROCESSING', worker_id = $1, attempts = attempts + 1, lease_expires_at = $2, updated_at = $3
  WHERE id = (
    SELECT id FROM outbox_events
    WHERE status = 'PENDING' AND next_visible_at <= $3
    ORDER BY id ASC
    LIMIT 1
    FOR UPDATE SKIP LOCKED
  )
  RETURNING id`;

// ③ SQLite: 행 잠금이 없으므로 쓰기 잠금을 먼저 잡아 선택과 갱신 사이에 다른 프로세스가 끼어들지 못하게 한다.
export function ensureJobsTable(db: DatabaseSync): void {
  db.exec(`
    CREATE TABLE IF NOT EXISTS jobs (
      id INTEGER PRIMARY KEY,
      status TEXT NOT NULL,
      worker_id TEXT,
      attempts INTEGER NOT NULL DEFAULT 0,
      lease_until INTEGER
    )`);
}

export function claimOneSqlite(db: DatabaseSync, workerId: string, nowMs: number, leaseMs: number): number | null {
  db.exec('BEGIN IMMEDIATE');
  try {
    const row = db
      .prepare(
        `UPDATE jobs
         SET status = 'PROCESSING', worker_id = ?, attempts = attempts + 1, lease_until = ?
         WHERE id = (SELECT id FROM jobs WHERE status = 'PENDING' ORDER BY id ASC LIMIT 1)
         RETURNING id`,
      )
      .get(workerId, nowMs + leaseMs);
    db.exec('COMMIT');
    return row ? Number(row.id) : null;
  } catch (err) {
    db.exec('ROLLBACK');
    throw err;
  }
}
```

작업 1부터 4까지를 `t0 = 0`, 임대 10,000ms로 가져가는 과정을 환경별로 따라가 보자.

| 호출 순서 | 메모리 | SQLite |
| :--- | :--- | :--- |
| `worker-A` | 작업 1을 얻는다. `leaseUntil = 10000` | 작업 1을 얻는다. `lease_until = 10000` |
| `worker-B` | 작업 1은 이미 `PROCESSING`이므로 작업 2를 얻는다. | 같은 이유로 작업 2를 얻는다. |
| 세 번째, 네 번째 | 작업 3, 4 | 작업 3, 4 |
| 다섯 번째 | `null` | `null` |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 메모리 환경에서 `find`와 변경을 붙여 둠 | 사이에 `await`가 들어가면 두 호출이 같은 작업을 `PENDING`으로 보고 둘 다 가져간다. |
| SQLite의 `BEGIN IMMEDIATE` | 일반 `BEGIN`은 첫 쓰기 시점에야 잠금을 잡으므로, 두 프로세스가 같은 `PENDING` 행을 선택한 뒤 서로 갱신하려 해 한쪽이 잠금 오류로 실패하거나 같은 작업을 중복 선점한다. |
| PostgreSQL의 `SKIP LOCKED` | 잠긴 행을 기다리면 선점이 직렬화되어 워커를 늘려도 처리량이 늘지 않는다. |
| 테스트용 풀 + 실제 DB 확인의 병행 | 테스트용 풀만 믿으면 잠금과 롤백의 결함이 운영에서야 드러난다. |

```ts
// 잘못된 코드: 선택과 상태 변경 사이에 await가 있다
async function claimNextBad(jobs: Job[], nowMs: number, leaseMs: number): Promise<Job | null> {
  const target = jobs.find((j) => j.status === 'PENDING');
  if (!target) return null;
  await Promise.resolve(); // DB 조회나 네트워크 호출이 들어간 자리라고 생각하자. 이 사이에 다른 호출이 같은 작업을 고른다.
  target.status = 'PROCESSING';
  target.attempts += 1;
  target.leaseUntil = nowMs + leaseMs;
  return target;
}
```

```ts
// test/env-variation.test.ts
import { DatabaseSync } from 'node:sqlite';
import { describe, expect, it } from 'vitest';
import { Job, claimNextInMemory, claimOneSqlite, ensureJobsTable } from '../src/env-variation';

// 위 "잘못된 코드"와 같은 함수다. 함정을 재현하려고 테스트 파일 안에 둔다.
async function claimNextBad(jobs: Job[], nowMs: number, leaseMs: number): Promise<Job | null> {
  const target = jobs.find((j) => j.status === 'PENDING');
  if (!target) return null;
  await Promise.resolve();
  target.status = 'PROCESSING';
  target.attempts += 1;
  target.leaseUntil = nowMs + leaseMs;
  return target;
}

const jobsOf = (count: number): Job[] =>
  Array.from({ length: count }, (_, i) => ({ id: i + 1, status: 'PENDING' as const, attempts: 0, leaseUntil: 0 }));

describe('같은 선점 원형의 환경별 구현', () => {
  it('메모리: 호출마다 서로 다른 작업을 가져가고 남은 것이 없으면 null이다', () => {
    const jobs = jobsOf(4);
    const ids = [1, 2, 3, 4, 5].map(() => claimNextInMemory(jobs, 0, 10_000)?.id ?? null);
    expect(ids).toEqual([1, 2, 3, 4, null]);
    expect(jobs[0]).toMatchObject({ status: 'PROCESSING', attempts: 1, leaseUntil: 10_000 });
  });

  it('SQLite: 호출마다 서로 다른 작업을 가져가고 남은 것이 없으면 null이다', () => {
    const db = new DatabaseSync(':memory:');
    ensureJobsTable(db);
    for (let id = 1; id <= 4; id++) db.prepare(`INSERT INTO jobs (id, status) VALUES (?, 'PENDING')`).run(id);

    const ids = ['worker-A', 'worker-B', 'worker-A', 'worker-B', 'worker-A'].map((w) => claimOneSqlite(db, w, 0, 10_000));
    expect(ids).toEqual([1, 2, 3, 4, null]);
  });

  it('잘못된 코드는 await 사이에 끼어든 호출이 같은 작업을 중복 선점한다', async () => {
    const jobs = jobsOf(2);
    const [a, b] = await Promise.all([claimNextBad(jobs, 0, 10_000), claimNextBad(jobs, 0, 10_000)]);
    expect(a?.id).toBe(b?.id);
  });
});
```

PostgreSQL의 `SKIP LOCKED`는 터미널 두 개로 직접 확인한다. 먼저 `docker compose up -d`로 DB를 띄우고 `src/sql/schema.sql`을 적용한 뒤, 5.5절과 같은 모양으로 이벤트 4건을 넣어 둔다.

```sql
-- 세션 1: 1번과 2번 행을 잠그고 트랜잭션을 열어 둔다.
BEGIN;
SELECT id FROM outbox_events WHERE id IN (1, 2) FOR UPDATE;

-- 세션 2: CLAIM_ONE_POSTGRES를 두 번 실행한다.
-- 잠긴 1번과 2번을 건너뛰고 3번, 4번을 차례로 돌려받으면 SKIP LOCKED가 동작하는 것이다.
-- 이 줄을 FOR UPDATE만 남기고 지우면 세션 2는 세션 1이 끝날 때까지 멈춘다.
```

<details>
<summary><strong>확인 문제 (8장)</strong></summary>

1. 메모리 환경의 `claimNextInMemory`는 잠금이 없는데도 안전하다. 어떤 조건이 깨지면 안전하지 않게 되는가?
2. SQLite에서 `BEGIN IMMEDIATE` 대신 일반 `BEGIN`을 쓰면, 같은 파일을 쓰는 두 프로세스에서 어떤 일이 생길 수 있는가?

**해답**:

1. `find`와 상태 변경 사이에 `await`가 끼어드는 순간이다. 이벤트 루프가 그 틈에 다른 호출을 실행하므로 두 호출이 같은 작업을 `PENDING`으로 보게 된다. 프로세스가 둘 이상으로 늘어나는 경우에도 메모리 배열은 서로 보이지 않으므로 이 방식을 쓸 수 없다.
2. 일반 `BEGIN`은 첫 쓰기 문장에서야 쓰기 잠금을 잡는다. 두 프로세스가 같은 `PENDING` 행을 선택한 뒤 갱신하려 하면 한쪽은 잠금 오류로 실패하거나, 실패하지 않더라도 선택 결과가 낡은 채로 갱신해 같은 작업이 중복 선점될 수 있다. `BEGIN IMMEDIATE`는 선택 전에 잠금을 잡아 이를 막는다.

</details>

## 종합 실습

2장의 동시성 상한과 3장의 중복 합치기를 한 클래스로 합쳐 보자. 같은 키의 요청은 하나로 합치고, 서로 다른 키의 원본 조회는 동시에 `maxConcurrency`개를 넘지 못하게 한다.

요구사항은 세 가지다.

1. `run(key, fetcher)`는 같은 `key`로 진행 중인 작업이 있으면 새 `fetcher`를 실행하지 않고 기존 `Promise`를 공유한다(Single-Flight).
2. 동시에 실행되는 서로 다른 `key`의 `fetcher` 개수는 `maxConcurrency`를 넘지 못한다(Bulkhead 대기 큐).
3. `fetcher`가 성공하든 실패하든(동기로 던지는 경우 포함) `inFlight` 항목과 활성 슬롯(`active`)이 반드시 정리되어 후속 요청이 막히지 않아야 한다.

아래 뼈대의 `TODO`를 채워 보자. 구현한 뒤 테스트로 확인한다.

```ts
// src/single-flight-pool.ts
export class SingleFlightPool {
  private readonly inFlight = new Map<string, Promise<unknown>>();
  private readonly waitQueue: Array<() => void> = [];
  private active = 0;

  constructor(private readonly maxConcurrency: number) {
    if (!Number.isInteger(maxConcurrency) || maxConcurrency < 1) {
      throw new RangeError(`maxConcurrency must be >= 1: ${maxConcurrency}`);
    }
  }

  run<T>(key: string, fetcher: () => Promise<T>): Promise<T> {
    // TODO 1: 이미 진행 중인 key가 있으면 동일 Promise 반환
    // TODO 2: maxConcurrency 슬롯을 획득할 때까지 대기한 뒤 fetcher() 실행
    // TODO 3: 성공/실패와 무관하게 inFlight 삭제 + active 감소 + 다음 대기자 깨우기
    throw new Error('Not implemented');
  }
}
```

```ts
// test/single-flight-pool.test.ts
import { describe, expect, it } from 'vitest';
import { SingleFlightPool } from '../src/single-flight-pool';

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

describe('SingleFlightPool', () => {
  it('같은 키의 동시 요청은 fetcher를 한 번만 실행한다', async () => {
    const pool = new SingleFlightPool(2);
    let calls = 0;
    const fetcher = async () => {
      calls++;
      await sleep(10);
      return 'v';
    };
    const results = await Promise.all([pool.run('k', fetcher), pool.run('k', fetcher), pool.run('k', fetcher)]);
    expect(results).toEqual(['v', 'v', 'v']);
    expect(calls).toBe(1);
  });

  it('서로 다른 키의 동시 실행 수는 maxConcurrency를 넘지 않는다', async () => {
    const pool = new SingleFlightPool(2);
    let running = 0;
    let peak = 0;
    const work = async () => {
      running++;
      peak = Math.max(peak, running);
      await sleep(10);
      running--;
    };
    await Promise.all(['a', 'b', 'c', 'd', 'e', 'f'].map((key) => pool.run(key, work)));
    expect(peak).toBe(2);
  });

  it('실패해도 슬롯이 반납되어 대기 중인 요청이 실행된다', async () => {
    const pool = new SingleFlightPool(1);
    const failing = pool.run('a', async () => {
      await sleep(5);
      throw new Error('boom');
    });
    const waiting = pool.run('b', async () => 'ok');
    await expect(failing).rejects.toThrow('boom');
    await expect(waiting).resolves.toBe('ok');
  });

  it('동기로 던진 오류가 남지 않아 같은 키를 다시 실행할 수 있다', async () => {
    const pool = new SingleFlightPool(1);
    const syncThrow = (() => {
      throw new Error('sync boom');
    }) as () => Promise<string>;
    await expect(pool.run('k', syncThrow)).rejects.toThrow('sync boom');
    await expect(pool.run('k', async () => 'recovered')).resolves.toBe('recovered');
  });
});
```

<details>
<summary><strong>모범 구현 및 채점 포인트 보기</strong></summary>

```ts
// src/single-flight-pool.ts
export class SingleFlightPool {
  private readonly inFlight = new Map<string, Promise<unknown>>();
  private readonly waitQueue: Array<() => void> = [];
  private active = 0;

  constructor(private readonly maxConcurrency: number) {
    if (!Number.isInteger(maxConcurrency) || maxConcurrency < 1) {
      throw new RangeError(`maxConcurrency must be >= 1: ${maxConcurrency}`);
    }
  }

  run<T>(key: string, fetcher: () => Promise<T>): Promise<T> {
    const existing = this.inFlight.get(key) as Promise<T> | undefined;
    if (existing) {
      return existing;
    }

    const promise: Promise<T> = this.execute(fetcher).finally(() => {
      // 같은 키로 새 작업이 이미 등록됐다면 그 항목은 지우지 않는다.
      if (this.inFlight.get(key) === promise) this.inFlight.delete(key);
    });
    this.inFlight.set(key, promise);
    return promise;
  }

  private async execute<T>(fetcher: () => Promise<T>): Promise<T> {
    await this.acquire(); // 항상 첫 await에서 양보하므로 fetcher가 동기로 던져도 정리가 set보다 먼저 일어나지 않는다.
    try {
      return await fetcher();
    } finally {
      this.release();
    }
  }

  private async acquire(): Promise<void> {
    if (this.active < this.maxConcurrency) {
      this.active++;
      return;
    }
    // 대기자는 release가 슬롯을 직접 넘겨주므로 깨어난 뒤 active를 올리지 않는다.
    await new Promise<void>((resolve) => this.waitQueue.push(resolve));
  }

  private release(): void {
    const next = this.waitQueue.shift();
    if (next) {
      next(); // 슬롯 소유권을 대기자에게 그대로 넘긴다. active는 그대로다.
      return;
    }
    this.active--;
  }
}
```

- **채점 포인트 1 (동기 등록 타이밍)**: `this.inFlight.set(key, promise)`가 `run`의 동기 구간에서 실행되는가. 슬롯을 기다리는 동안 들어온 같은 키 요청도 중복 실행되지 않아야 한다.
- **채점 포인트 2 (슬롯 인계)**: 슬롯을 반납할 때 대기자가 있으면 `active`를 줄이지 않고 그대로 넘기는가. 먼저 `active--`를 하고 대기자를 깨우면, 대기자가 실행되기 전의 짧은 틈에 새 호출이 빈 슬롯을 가져가 `active`가 상한을 넘을 수 있다.
- **채점 포인트 3 (실패 복구)**: `fetcher()`가 동기든 비동기든 예외를 던져도 `finally`에서 슬롯이 반납되고 `inFlight`가 정리되어 풀 고갈이 없는가.
- **채점 포인트 4 (정리 시 동일성 확인)**: 지울 때 `inFlight.get(key) === promise`를 확인하는가.

</details>

## 면접 꼬리질문

<details>
<summary><strong>Q1. Outbox 워커가 웹훅 전송은 성공했는데 `completeEvent()` 직전에 프로세스가 죽으면 어떻게 되는가?</strong></summary>

임대 시각(`lease_expires_at`)이 지난 뒤 `reapExpiredLeases`가 해당 이벤트를 `PENDING`으로 되돌리므로 웹훅이 다시 전송될 수 있다. Transactional Outbox는 최소 1회 전달만 보장하고, 정확히 한 번 처리한 것 같은 효과는 받는 쪽이 이벤트 id로 중복을 제거해 만든다. 그래서 보내는 쪽과 받는 쪽은 항상 짝으로 설계한다.

</details>

<details>
<summary><strong>Q2. `CacheAsideService`에서 `fetcher()`가 실패했을 때 현재 대기 중이던 3개의 동시 요청은 어떻게 처리되는가?</strong></summary>

세 요청 모두 같은 `inFlight` Promise를 공유하므로 같은 오류로 거절된다. 다만 `finally`가 맵에서 키를 지우므로 그 직후 들어온 네 번째 요청은 오염되지 않고 새로 `fetcher()`를 실행한다. 개별 호출자에게 재시도를 주고 싶다면 `fetcher` 안쪽이나 호출 바깥을 `retry`로 감싼다.

</details>

<details>
<summary><strong>Q3. `retry`의 Full Jitter와 고정 지수 백오프는 트래픽 모양에서 어떻게 다른가?</strong></summary>

고정 지수 백오프(100ms, 200ms, 400ms)는 같은 시각에 장애를 겪은 클라이언트들의 재시도 시점을 정렬시켜 같은 모양의 스파이크를 반복한다. Full Jitter는 `[0, 상한)` 구간에서 대기 시간을 고르므로 재시도가 구간 전체에 퍼져 같은 순간의 충돌이 줄어든다. 대신 개별 클라이언트의 대기 시간은 짧아질 수도 길어질 수도 있다.

</details>

<details>
<summary><strong>Q4. `SseEventStreamBroker`에서 클라이언트가 링 버퍼 용량(1,000건)보다 오래 끊겨 있었다면 어떻게 대응하는가?</strong></summary>

`Last-Event-ID`의 다음 이벤트가 버퍼에서 이미 밀려났다면 스트림 재생만으로는 복구할 수 없다. 이때 브로커는 `resync-required` 이벤트를 먼저 보내고, 클라이언트는 REST 조회로 전체 상태를 다시 맞춘 뒤 그 이벤트의 id부터 스트림을 이어 간다.

</details>

<details>
<summary><strong>Q5. 외부 전송이 임대 시간보다 오래 걸리면 어떻게 되는가?</strong></summary>

임대가 만료되어 회수기가 이벤트를 되살리고, 다른 워커가 같은 이벤트를 선점해 중복 전송이 일어난다. 그래서 임대는 전송의 최악 시간보다 길게 잡고, 릴레이는 `AbortSignal.timeout`으로 임대가 끝나면 재시도를 멈춘다. 임대를 잃은 워커의 늦은 완료는 `worker_id`와 `attempts` 조건에 막혀 반영되지 않는다.

</details>

## 선택 치트시트

| 상황 | 선택 | 위치 |
| :--- | :--- | :--- |
| DB 확정과 외부 전달을 함께 보장해야 한다 | 주문과 이벤트를 한 트랜잭션에 저장 | 5.2절 |
| 워커 여러 대가 같은 이벤트를 중복해서 가져간다 | `FOR UPDATE SKIP LOCKED` 선점 | 5.2절 |
| 워커가 죽거나 임대가 만료된다 | `completeEvent`의 임대 확인, `reapExpiredLeases`, `DEAD` 격리 | 5.3절 |
| 배치 전송의 동시 실행 수를 제한하고 싶다 | `promisePool`과 `() => Promise<T>` 팩토리 | 2.1절, 5.4절 |
| 일시 장애에만 재시도하고 싶다 | `isRetryable`과 지터가 있는 `retry` | 2.2절 |
| 같은 키의 동시 조회를 하나로 합치고 싶다 | `CacheAsideService`의 `inFlight` 공유 | 3장 |
| API 요청 한도를 원자적으로 판정하고 싶다 | `SlidingWindowRateLimiter`와 `BEGIN IMMEDIATE` | 4.1절 |
| 프록시 뒤에서 클라이언트 IP로 제한하고 싶다 | `trustProxy`와 `X-Forwarded-For`의 가장 오른쪽 값 | 4.2절 |
| 웹훅 수신의 진위와 재전송을 확인해야 한다 | 서명 검증과 이벤트 id 중복 제거 | 6장 |
| 끊긴 SSE 클라이언트를 복구해야 한다 | 링 버퍼 재생과 `resync-required` | 7장 |
| 저장소에 따라 선점 방식을 골라야 한다 | 메모리, PostgreSQL, SQLite별 잠금 수단 | 8장 |
| 동시 실행 상한과 중복 합치기를 함께 써야 한다 | `SingleFlightPool` | 종합 실습 |
