# TypeScript (React 19 · Web Fetch) — 비동기 데이터 페칭, 동시 401 토큰 갱신, SWR 캐시 및 경합 제어

> **기준 환경**: Node.js 22 이상, TypeScript 5.7 이상, React 19 이상, Vitest 3 이상(테스트 DOM은 jsdom), Web Fetch와 `AbortController`
> **선행 원리 노트**: [js-ts.md](../../languages/js-ts.md#abort-controller-and-dom-delegation) (구획 3–4) · [react-nextjs.md](../../web/react-nextjs.md#swr-mutate-and-deduping-interval-seq) (구획 6, 10)

## 이 문서의 목적

**응답 순서가 뒤바뀌고 요청이 동시에 만료되거나 취소되거나 실패해도 화면과 캐시가 틀리지 않게 만드는 코드를 직접 쓰고 설명하는 것이 목적이다.**

예제는 동시 `401` 토큰 갱신 클라이언트, 세대 번호를 쓰는 SWR 캐시, 검색 자동완성, 무한 스크롤, 낙관적 토글, 브라우저 확장의 요약 캐시와 최근 기록을 갖춘 작은 비동기 데이터 계층이다.

| 용도 | 읽는 방법 |
| :--- | :--- |
| 기본기 학습 | 0장부터 순서대로 읽고 장마다 테스트를 돌린다 |
| 라이브 코딩·면접 대비 | 각 장의 한 줄 요약과 `설계 \| 빼면 생기는 일` 표를 읽고 7장 실습과 8장 질문을 푼다 |
| 실무 참고 | 9장 치트시트에서 상황을 찾아 해당 절로 간다 |

**대상 독자**: 프로그래밍 경험은 있지만 TypeScript의 비동기 처리와 React 훅이 처음이거나 오래되어 잊은 사람이다. 이미 아는 장은 건너뛰어도 된다.

### 채용 공고의 문구가 실제로 묻는 것

> "비동기 API 연동, 서버 상태 캐싱(SWR) 및 인증 토큰 자동 갱신 구현"
>
> "비동기 요청 경합(Race Condition) 취소 및 낙관적 업데이트(Optimistic UI)"

라이브러리 훅 이름을 아는지보다 다음 상황을 코드 규칙으로 막을 수 있는지가 핵심이다.

1. 만료된 토큰을 든 요청 10개가 동시에 `401`을 받아도 토큰 갱신은 한 번만 해야 한다.
2. 주문을 취소해 캐시를 지운 뒤에 도착한 옛 응답이 캐시를 되살리면 안 된다.
3. 늦게 도착한 앞 검색어의 응답이 최신 결과를 덮으면 안 되고, 실패한 저장은 서버가 확인한 값으로 되돌려야 한다.
4. 일시적인 파싱 실패를 "데이터 없음"으로 저장하거나 동시 쓰기로 기록을 잃으면 안 된다.

## 목차

- [0장. 시작하기](#0장-시작하기)
- [1장. 공고 문구와 코드 실체 번역](#1장-공고-문구와-코드-실체-번역)
- [2장. 경합 제어의 원형](#2장-경합-제어의-원형)
- [3장. SPA 인증 클라이언트와 SWR 캐시](#3장-spa-인증-클라이언트와-swr-캐시)
- [4장. 자동완성, 무한 스크롤, 낙관적 토글](#4장-자동완성-무한-스크롤-낙관적-토글)
- [5장. 브라우저 확장 브릿지의 차등 TTL과 쓰기 큐](#5장-브라우저-확장-브릿지의-차등-ttl과-쓰기-큐)
- [6장. 환경별 변주](#6장-환경별-변주)
- [7장. 종합 실습](#7장-종합-실습)
- [8장. 면접 꼬리질문](#8장-면접-꼬리질문)
- [9장. 선택 치트시트](#9장-선택-치트시트)

<a id="ch0-getting-started"></a>
## 0장. 시작하기

### 0.1 설정 파일과 검증 명령

```bash
mkdir async-data-layer
cd async-data-layer
npm init -y
```

빈 폴더에 아래 설정 파일을 만든다. 파일 이름은 각 블록의 첫 줄이나 블록 위에 적었다.

`package.json` (JSON은 주석을 허용하지 않으므로 파일 이름을 블록 밖에 적었다)

```json
{
  "name": "async-data-layer",
  "private": true,
  "type": "module",
  "scripts": {
    "typecheck": "tsc",
    "test": "vitest run"
  }
}
```

`tsconfig.json`

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "strict": true,
    "noEmit": true,
    "isolatedModules": true,
    "skipLibCheck": true,
    "types": []
  },
  "include": ["src", "test"]
}
```

```ts
// vitest.config.ts
import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    environment: 'jsdom',
    // Testing Library가 테스트마다 화면을 자동으로 정리하려면 전역 afterEach가 필요하다.
    globals: true,
  },
});
```

의존성을 설치하고 검증한다.

```bash
npm install react react-dom
npm install -D typescript vitest jsdom @testing-library/react @testing-library/dom @testing-library/user-event @types/react @types/react-dom
npm run typecheck
npm test
```

7장의 뼈대 코드는 구현하기 전까지 해당 테스트가 실패한다. 나머지 파일은 장 순서대로 추가하면 그 장까지의 파일만으로 동작한다.

도구가 해 주지 않는 것은 다음과 같다.

- Vitest는 타입을 검사하지 않고 타입을 지운 뒤 실행한다. 타입 오류는 `npm run typecheck`로 따로 확인한다.
- TypeScript 타입은 서버 응답을 검사하지 않는다. 바깥에서 온 값은 실행 중에 검사해야 한다.
- `AbortController`는 신호를 보낼 뿐이다. 받는 쪽이 신호를 확인하지 않으면 작업은 계속된다.
- jsdom은 화면 배치를 계산하지 않고 `IntersectionObserver`도 제공하지 않는다. 스크롤 감지는 실제 브라우저에서 확인한다.

### 0.2 용어

| 용어 | 뜻 |
| :--- | :--- |
| 경합(race condition) | 비동기 작업의 완료 순서에 따라 결과가 달라지는 상태 |
| 진행 중 요청(in-flight) | 시작했지만 아직 끝나지 않은 요청 |
| Single-Flight | 같은 작업이 겹치면 하나만 실행하고 결과를 함께 받는 방식 |
| 세대(generation) | 무효화할 때마다 올리는 키별 번호. 요청이 출발할 때의 번호와 끝날 때의 번호를 비교한다 |
| 참조 카운트(waiterCount) | 하나의 진행 중 요청을 기다리는 호출자의 수 |
| 디바운스(debounce) | 입력이 일정 시간 멈춘 뒤에야 값을 반영하는 방식 |
| 낙관적 업데이트(optimistic update) | 서버 응답 전에 성공을 가정하고 화면부터 바꾸는 방식 |
| 확정값 | 서버가 성공 응답으로 확인해 준 마지막 값 |
| SWR(stale-while-revalidate) | 조금 오래된 값을 먼저 돌려주고 뒤에서 새 값을 받는 캐시 방식 |
| TTL(time to live) | 캐시한 값을 유효하다고 보는 시간 |
| 부정 캐시 | "없음"이라는 결과를 저장해 두는 캐시 |
| 무효화(invalidate) | 캐시한 값을 더 쓰지 않겠다고 표시하거나 지우는 일 |
| RTR(Refresh Token Rotation) | 갱신할 때마다 새 리프레시 토큰을 주고 이전 것을 무효로 하는 방식. 이전 토큰이 다시 쓰이면 탈취로 보고 세션을 폐기하는 서비스가 있다 |
| 마이크로태스크 | 현재 실행 중인 코드가 끝난 직후 처리되는 대기 작업. `Promise`의 후속 처리가 여기에 속한다 |

<a id="ch1-requirements-to-code"></a>
## 1장. 공고 문구와 코드 실체 번역

### 1.1 장애 현장과 네 가지 방어선

> **한 줄 요약**: 공고의 문구는 훅 이름이 아니라 동시에 만료되고 취소되고 실패하는 요청을 규칙으로 통제하라는 뜻이다.

프론트엔드 채용 공고의 `"비동기 API 연동 및 서버 상태 캐싱(SWR)"`, `"인증 토큰 자동 갱신"`, `"경합(Race Condition) 제어 및 낙관적 업데이트"`는 라이브러리 훅 이름을 외웠는지 묻는 문구가 아니다. 실제 장애 현장은 이렇다.

- 대시보드에 처음 들어가면 위젯 API 10개가 만료된 토큰을 들고 동시에 `401`을 맞는다. 각자 `/auth/refresh`를 10번 부르면 RTR 재사용 탐지에 걸려 사용자가 강제로 로그아웃된다.
- 주문을 취소한 직후 `invalidateTag('orders')`로 캐시를 지웠다. 취소 전에 출발한 느린 백그라운드 재검증 응답이 뒤늦게 도착해 취소된 주문을 화면에 되살린다.
- 검색창에 `"r"`을 쳤다가 `"re"`로 고쳤다. 느린 `"r"` 응답이 드롭다운을 덮어쓴다.
- 서드파티 응답의 파싱 오류(`parse_error`)가 `"미등록"`으로 캐시에 저장된다. 서비스가 복구된 뒤에도 30분 동안 화면이 그대로 남는다.

응답 순서가 뒤바뀌고 요청이 동시에 만료되거나 취소되거나 실패하는 현실을 코드의 실행 규칙으로 통제하려면 네 가지 방어선을 세워야 한다.

1. **동시 `401` Single-Flight 토큰 갱신 병합과 1회 재시도 상한**
   - `isRefreshing` 불리언 플래그만 세우면 나머지 9개 요청이 갱신 결과를 기다리지 못한다. 옛 토큰으로 다시 보내 실패하거나, 각자 `refreshToken()`을 불러 RTR 환경에서 세션 전체가 폐기된다.
   - 방어 원칙: 진행 중인 갱신 `Promise`(`inFlightRefresh`) 자체를 공유해 모든 동시 `401` 대기자를 하나의 갱신에 붙인다.
   - 갱신이 끝난 뒤 늦게 도착한 `401`은 `this.accessToken !== staleToken` 재검사로 중복 갱신을 막는다.
   - 재시도는 `1`회로 고정한다. 권한이 부족한 `401`이 계속 돌아오는 서버에서도 무한 루프에 빠지지 않는다.

2. **SWR 세대(`generation`) 역전 차단과 참조 카운트 기반 `AbortController` 취소**
   - `stale` 구간에서 백그라운드 재검증을 띄운 뒤 `invalidateTag`가 호출되면, 캐시와 진행 중 요청 맵을 지우는 것만으로는 이미 네트워크 위를 날아다니는 이전 세대 응답을 막을 수 없다.
   - 방어 원칙: 키별로 단조 증가하는 세대 카운터(`generations`)를 두고 `invalidateTag`가 세대를 올린다. `startOrJoinFetch`는 완료 시점에 `this.getGeneration(key) === generation`일 때만 캐시에 기록한다.
   - 여러 호출자가 하나의 진행 중 요청을 공유할 때는 `waiterCount`가 `0`이 되고 백그라운드가 아닐 때만 내부 `controller.abort()`를 호출한다. 다른 대기자의 요청까지 끊는 사고를 막는다.

3. **읽기 요청 취소(`AbortController`)와 쓰기 시퀀스 대조, 스크롤 동기 잠금**
   - 검색 자동완성 같은 읽기 요청은 `useDebouncedValue`로 호출 빈도를 줄인 뒤에도 `useEffect` 정리 함수에서 `controller.abort()`로 이전 요청을 끊는다. 취소로 생긴 예외는 조용히 무시한다.
   - 무한 스크롤은 렌더링을 기다리지 않는 `isLoadingRef.current` 잠금으로 같은 커서의 중복 요청을 막는다.
   - 서버 상태를 바꾸는 토글 쓰기는 취소하지 않는다. `pendingSeqRef` 시퀀스 대조로 마지막 조작의 결과만 화면에 반영하고, 실패하면 서버가 확인한 값으로 한 건만 되돌린다.

4. **긍정·부정 차등 TTL, `parse_error` 비캐시, 쓰기 큐 직렬화**
   - 서드파티 응답이 정상(`found`, 24시간 TTL)인지, 실제로 없는 항목(`not_found`, 30분 부정 캐시)인지, 응답 HTML 구조가 깨진 장애(`parse_error`)인지를 판별 유니온으로 나눈다. `parse_error`는 캐시하지 않는다.
   - 비동기 저장소(`storage.local`)를 읽고 통째로 덮어쓰는 동시 갱신은 `Promise` 체인 쓰기 큐(`createWriteQueue`)로 직렬화한다. 앞 작업이 실패해도 다음 작업이 멈추지 않도록 `tail = run.catch(() => undefined)`로 실패를 격리한다.

### 1.2 전체 조감도

이 문서는 외부 프레임워크 없이 순수 TypeScript와 표준 `AbortSignal`로 다음 파일을 만든다. 동시 `401` Single-Flight 인증 클라이언트와 세대 안전 SWR 쿼리 저장소는 `src/spa-client.ts`에 있다. 변이 게이트는 방어 조건이 빠지면 실제로 검증이 실패하는지 확인한다.

```text
async-data-layer/
├── package.json / tsconfig.json / vitest.config.ts   [설정 — 건너뛰어도 됨]
├── src/
│   ├── deferred.ts            [테스트 도구: 완료 시점을 직접 정하는 Promise]
│   ├── write-queue.ts         [쓰기 큐 (2.2절)]
│   ├── prototype.ts           [경합 제어 원형 (2.1절)]
│   ├── spa-client.ts          [AuthHttpClient · SwrQueryStore (3장)]
│   ├── mutation-gate.ts       [변이 게이트 (3.4절)]
│   ├── api.ts · useDebouncedValue.ts · SearchBox.tsx   [자동완성 (4.1절)]
│   ├── ReactUiPatterns.tsx    [무한 스크롤 (4.2절)]
│   ├── TodoApp.tsx            [낙관적 토글 (4.3절)]
│   └── extension-bridge.ts    [차등 TTL 캐시 · 최근 기록 (5장)]
└── test/
    ├── memory-store.ts        [테스트 도구: 비동기 키-값 저장소 흉내]
    └── *.test.ts(x)           [장마다 하나 이상]
```

화면 조회부터 SWR 캐시, 인증 토큰 자동 갱신, 변이 후 태그 무효화와 세대 검사까지 이어지는 실행 흐름은 다음과 같다.

```mermaid
flowchart LR
    UI["UI 호출자 (query + AbortSignal)"] -->|"fresh/stale 분기"| SWR["SwrQueryStore (inFlight 병합 + waiterCount)"]
    SWR -->|"미스 또는 백그라운드 재검증"| Auth["AuthHttpClient (Bearer 주입)"]
    Auth -->|"동시 401 감지"| Refresh["inFlightRefresh (refreshToken 1회 후 원래 요청을 1회 재시도)"]
    Refresh --> Auth
    Auth -->|"응답 반환"| GenGuard{"세대 번호 일치? (getGeneration(key) === generation)"}
    GenGuard -->|"일치"| Save["캐시 갱신 저장 (updatedAt 기록)"]
    GenGuard -->|"불일치 (invalidateTag 발생)"| Drop["옛 응답 폐기 (새 캐시 보존)"]
```

<a id="ch2-race-control-primitives"></a>
## 2장. 경합 제어의 원형

### 2.1 Single-Flight, 세대 번호, 참조 카운트 취소

> **한 줄 요약**: 진행 중인 `Promise`를 공유하고, 무효화하면 세대를 올리고, 기다리는 사람이 없을 때만 요청을 끊는다.

프레임워크와 부가 옵션을 걷어 낸 비동기 경합 제어의 원형은 세 가지다.

1. 하나의 진행 중 `Promise`를 공유하는 Single-Flight.
2. 무효화할 때 단조 증가하는 `generation` 카운터.
3. 대기자 수가 `0`이 될 때만 내부 요청을 끊는 참조 카운트 취소.

`AbortSignal`에는 주의할 점이 하나 있다. 이미 중단된 신호에 `abort` 리스너를 새로 달면 호출되지 않는다. 그래서 대기를 시작하기 전에 `signal.throwIfAborted()`로 먼저 확인한다.

`fetcher`가 `Promise`를 돌려주기 전에 바로 예외를 던질 수도 있다. 이때 정리 코드(`finally`)가 진행 중 요청 맵에 등록하기보다 먼저 실행되면 실패한 `Promise`가 맵에 영원히 남는다. 그래서 `await Promise.resolve()`로 한 틱 양보해 등록이 항상 먼저 일어나게 한다.

```ts
// src/prototype.ts
interface Flight<T> {
  generation: number;
  waiters: number;
  controller: AbortController;
  promise: Promise<T>;
}

export class PrototypeAsyncCoordinator<T> {
  private cache = new Map<string, T>();
  private generations = new Map<string, number>();
  private inFlight = new Map<string, Flight<T>>();

  invalidate(key: string): void {
    this.cache.delete(key);
    this.inFlight.delete(key);
    this.generations.set(key, (this.generations.get(key) ?? 0) + 1);
  }

  async fetchWithGuard(
    key: string,
    fetcher: (signal: AbortSignal) => Promise<T>,
    callerSignal?: AbortSignal,
  ): Promise<T> {
    callerSignal?.throwIfAborted();
    if (this.cache.has(key)) return this.cache.get(key)!;
    const generation = this.generations.get(key) ?? 0;

    let flight = this.inFlight.get(key);
    if (!flight || flight.generation !== generation) {
      const controller = new AbortController();
      const promise = (async () => {
        // 아래에서 inFlight에 등록한 뒤에 fetcher를 시작한다.
        await Promise.resolve();
        try {
          const data = await fetcher(controller.signal);
          // 원형 ①: 완료 시점의 세대가 출발 시점과 같을 때만 캐시에 기록한다.
          if ((this.generations.get(key) ?? 0) === generation) {
            this.cache.set(key, data);
          }
          return data;
        } finally {
          if (this.inFlight.get(key)?.generation === generation) {
            this.inFlight.delete(key);
          }
        }
      })();
      // 모든 대기자가 취소된 뒤 fetcher가 실패해도 미처리 거절이 되지 않게 한다.
      promise.catch(() => {});
      flight = { generation, waiters: 0, controller, promise };
      this.inFlight.set(key, flight);
    }

    // 원형 ②: 대기자 참조 카운트를 올리고 호출자의 신호와 연결한다.
    const current = flight;
    current.waiters += 1;
    if (!callerSignal) {
      try {
        return await current.promise;
      } finally {
        current.waiters -= 1;
      }
    }

    return new Promise<T>((resolve, reject) => {
      let settled = false;
      const onAbort = () => {
        if (settled) return;
        settled = true;
        current.waiters -= 1;
        if (current.waiters <= 0) {
          // 끊기 전에 맵에서 지워야 곧바로 다시 조회한 호출자가 중단된 요청에 합류하지 않는다.
          if (this.inFlight.get(key) === current) this.inFlight.delete(key);
          current.controller.abort(callerSignal.reason);
        }
        reject(callerSignal.reason);
      };
      callerSignal.addEventListener('abort', onAbort, { once: true });
      current.promise.then(
        (value) => {
          if (settled) return;
          settled = true;
          callerSignal.removeEventListener('abort', onAbort);
          current.waiters -= 1;
          resolve(value);
        },
        (error) => {
          if (settled) return;
          settled = true;
          callerSignal.removeEventListener('abort', onAbort);
          current.waiters -= 1;
          reject(error);
        },
      );
    });
  }
}
```

**추적**: 호출자 A와 B가 같은 키를 기다리고 A만 취소한다.

| 순서 | 일어나는 일 | `waiters` | 내부 `controller` |
| :--- | :--- | :--- | :--- |
| 1 | A가 요청을 시작하고 대기 | `1` | 살아 있음 |
| 2 | B가 같은 키로 합류 | `2` | 살아 있음 |
| 3 | A의 신호 중단. A는 `AbortError`로 실패 | `1` | 살아 있음 |
| 4 | 요청 성공. B가 값을 받음 | `0` | 영향 없음 |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 맵의 `Promise` 재사용 | 호출 수만큼 요청이 나간다 |
| 완료 시점의 세대 비교 | 무효화 전에 출발한 늦은 응답이 새 캐시를 덮는다 |
| `waiters <= 0`일 때만 `abort()` | 한 호출자의 취소가 다른 호출자의 요청까지 끊는다 |
| `settled` 플래그 | 취소한 호출자가 나중에 요청이 끝날 때 대기자 수를 한 번 더 줄인다 |
| `await Promise.resolve()` | 동기 예외를 던지는 `fetcher` 뒤에 실패한 `Promise`가 맵에 남아 이후 모든 조회가 같은 오류를 받는다 |

### 2.2 쓰기 큐

> **한 줄 요약**: 순서가 중요한 쓰기는 앞 작업이 끝난 뒤에 시작하고, 한 작업의 실패가 줄을 막지 않게 한다.

읽기 요청은 취소하고 버려도 된다. 쓰기 요청은 다르다. 클라이언트가 취소해도 서버는 이미 처리했을 수 있다. 읽고 통째로 덮어쓰는 비동기 저장소에서는 동시 갱신이 서로의 결과를 지운다.

쓰기 큐는 마지막 작업의 `Promise`인 `tail` 뒤에 새 작업을 잇는다. 호출자는 `run`으로 실패를 받고, 다음 작업이 기다리는 `tail`은 항상 성공 상태로 둔다.

```ts
// src/write-queue.ts
export type Enqueue = <T>(task: () => Promise<T>) => Promise<T>;

export function createWriteQueue(): Enqueue {
  let tail: Promise<unknown> = Promise.resolve();
  return <T>(task: () => Promise<T>): Promise<T> => {
    // task에 앞 작업의 결과가 인자로 넘어가지 않도록 화살표 함수로 감싼다.
    const run = tail.then(() => task());
    tail = run.catch(() => undefined);
    return run;
  };
}
```

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `tail.then(...)`로 줄 세우기 | 작업이 동시에 실행되어 읽고 쓰는 구간이 겹친다 |
| `tail = run.catch(() => undefined)` | 한 번 실패한 뒤의 모든 작업이 실행되지 않고 같은 오류로 거절된다 |
| `() => task()` 래핑 | `task`가 앞 작업의 결과나 오류를 인자로 받는다 |

이 큐는 객체 하나 안에서만 순서를 지킨다. 같은 저장소 키에 쓰는 큐가 여러 개이거나 실행 환경이 여러 개면 순서가 보장되지 않는다.

### 2.3 테스트 도구와 기준 시나리오

테스트에서는 완료 시점을 직접 정할 수 있는 `Promise`를 쓴다. 실제 지연 시간에 기대지 않고 응답 순서를 뒤집을 수 있다.

```ts
// src/deferred.ts
export interface Deferred<T> {
  promise: Promise<T>;
  resolve: (value: T) => void;
  reject: (reason: unknown) => void;
}

export function createDeferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

// 타이머 한 번을 기다리면 그 전에 쌓인 마이크로태스크가 모두 처리된다.
export const flush = () => new Promise<void>((resolve) => setTimeout(resolve, 0));
```

이 원형과 3장부터 5장은 아래 **단일 기준 입력 시나리오**로 상태 전이를 일관되게 추적한다.

1. **인증 경합 입력**: 만료된 토큰 `'tok-expired'`로 위젯 10건(`/api/items/0`부터 `/api/items/9`)이 동시에 `AuthHttpClient.request()`를 호출해 모두 `401`을 받는다. `refreshToken()`은 `'tok-fresh-v2'`를 반환한다.
2. **SWR 세대 경합 입력**: `key: 'orders:detail:42'`, `freshMs: 1_000`, `staleMs: 5_000`, `tags: ['orders']`다.
   - `t = 1_000`에 `'state-v1'`을 적재한다.
   - `t = 3_000`(stale 구간)에 다시 조회해 백그라운드 재검증(`slowStaleBg`)을 띄운다.
   - 그 직후 `invalidateTag('orders')`로 세대를 `0`에서 `1`로 올리고 `'state-v3-after-mutation'`을 적재한다.
   - 뒤늦게 `slowStaleBg`가 `'state-v2-stale-bg'`로 완료된다.
3. **검색·스크롤·브릿지 입력**: 검색창에 `"r"`을 쳤다가 300ms 후 `"re"`를 입력한다. `"r"`의 느린 응답(`["rust"]`)이 `"re"`의 응답(`["react", "redux"]`)보다 늦게 도착한다. 확장 브릿지에서는 `'연세 치과'`가 HTML 구조 깨짐(`parse_error`)을 맞은 뒤 다음 조회에서 정상으로 복구된다. `recordView` 3건이 동시에 실행된다.

<a id="ch3-spa-auth-client-and-swr-cache"></a>
## 3장. SPA 인증 클라이언트와 SWR 캐시

### 3.1 AuthHttpClient: 동시 `401` Single-Flight와 1회 재시도

> **한 줄 요약**: 동시 `401`은 갱신 하나를 공유하고, 원래 요청은 한 번만 다시 보낸다.

`401`은 인증에 실패했다는 응답이다. 이 클라이언트는 `401`에서만 갱신한다. `403`은 서버가 요청을 이해했지만 허용하지 않는다는 응답이므로 갱신해도 해결되지 않는다.

아래 세 블록(3.1, 3.2, 3.3절)은 이어서 `src/spa-client.ts` 파일 하나를 이룬다. 먼저 공용 타입과 `AuthHttpClient`다.

```ts
// src/spa-client.ts
export interface HttpRequestOptions {
  path: string;
  headers?: Record<string, string>;
}

export interface HttpResponse<T = unknown> {
  status: number;
  data: T;
}

export type HttpTransport = (options: HttpRequestOptions) => Promise<HttpResponse>;

export interface AuthClientOptions {
  initialAccessToken: string | null;
  transport: HttpTransport;
  refreshToken: () => Promise<string>;
  onSessionExpired?: (reason: unknown) => void;
}

// 3.4절의 변이 게이트가 하위 클래스로 결함을 심을 수 있도록 private 대신 protected를 쓴다.
export class AuthHttpClient {
  protected accessToken: string | null;
  protected readonly transport: HttpTransport;
  protected readonly refreshTokenFn: () => Promise<string>;
  protected readonly onSessionExpired?: (reason: unknown) => void;
  protected inFlightRefresh: Promise<string> | null = null;

  constructor(options: AuthClientOptions) {
    this.accessToken = options.initialAccessToken;
    this.transport = options.transport;
    this.refreshTokenFn = options.refreshToken;
    this.onSessionExpired = options.onSessionExpired;
  }

  getAccessToken(): string | null {
    return this.accessToken;
  }

  async request<T = unknown>(options: HttpRequestOptions): Promise<HttpResponse<T>> {
    const tokenUsed = this.accessToken;
    const firstAttempt = await this.sendWithToken<T>(options, tokenUsed);
    if (firstAttempt.status !== 401) {
      return firstAttempt;
    }

    const freshToken = await this.acquireFreshToken(tokenUsed);
    // 반복문이 아니므로 재시도는 한 번뿐이다.
    return this.sendWithToken<T>(options, freshToken);
  }

  private async sendWithToken<T>(
    options: HttpRequestOptions,
    token: string | null,
  ): Promise<HttpResponse<T>> {
    const headers: Record<string, string> = { ...(options.headers ?? {}) };
    if (token !== null) {
      headers.Authorization = `Bearer ${token}`;
    }
    const response = await this.transport({ ...options, headers });
    return response as HttpResponse<T>;
  }

  protected async acquireFreshToken(staleToken: string | null): Promise<string> {
    if (this.inFlightRefresh !== null) {
      return this.inFlightRefresh;
    }
    // 갱신이 끝난 뒤 도착한 401은 이미 받은 새 토큰을 쓴다.
    if (this.accessToken !== null && this.accessToken !== staleToken) {
      return this.accessToken;
    }

    this.inFlightRefresh = (async () => {
      try {
        const nextToken = await this.refreshTokenFn();
        if (typeof nextToken !== 'string' || nextToken.length === 0) {
          throw new Error('Refresh returned an empty access token');
        }
        this.accessToken = nextToken;
        return nextToken;
      } catch (error) {
        this.accessToken = null;
        this.onSessionExpired?.(error);
        throw error;
      } finally {
        this.inFlightRefresh = null;
      }
    })();

    return this.inFlightRefresh;
  }
}
```

기준 시나리오에서 10개 요청이 `'tok-expired'`로 첫 시도를 동시에 보내 전부 `401`을 받는다. 첫 번째 요청만 `this.inFlightRefresh`를 만들어 `refreshTokenFn()`을 한 번 부르고, 나머지 9개는 같은 `Promise`를 기다린다.

11번째 요청이 갱신이 끝난 직후(`inFlightRefresh === null`이 된 다음) 뒤늦게 `401`을 들고 도착해도 갱신을 부르지 않는다. 그 요청이 쓴 토큰 `'tok-expired'`가 현재 토큰 `'tok-fresh-v2'`와 다르므로 새 토큰을 바로 받아 간다.

이 구현은 갱신이 어떤 이유로든 실패하면 세션이 만료된 것으로 본다. 일시적인 네트워크 오류도 로그아웃으로 이어지는 정책이다. 서비스에 따라 갱신 서버의 거절 응답과 일시 장애를 나눌 수 있다.

**추적**: 토큰 `'tok-expired'`로 `/api/items/0`부터 `/api/items/9`까지 동시에 요청한다.

| 순서 | 일어나는 일 | 전송 수 | 갱신 수 |
| :--- | :--- | :--- | :--- |
| 1 | 10개 요청 전송 | 10 | 0 |
| 2 | 모두 `401`. 첫 요청이 갱신을 시작하고 나머지는 합류 | 10 | 1 |
| 3 | `'tok-fresh-v2'` 발급 | 10 | 1 |
| 4 | 10개를 한 번씩 재시도 | 20 | 1 |
| 5 | 옛 토큰의 11번째 `401`이 늦게 도착하면 갱신 없이 재시도 | 22 | 1 |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 갱신 `Promise` 공유 | 동시 `401`마다 갱신 요청이 나간다 |
| `accessToken !== staleToken` 비교 | 늦게 도착한 `401`이 불필요한 갱신을 한 번 더 한다 |
| `finally`의 `inFlightRefresh = null` | 첫 갱신의 결과가 계속 재사용된다. 실패했다면 이후 모든 요청이 같은 실패한 `Promise`에 묶인다 |
| `while`이 아닌 1회 재시도 | 새 토큰도 거절하는 API(권한 부족)에서 갱신과 재시도가 끝없이 반복된다 |

> **용어**: **Single-Flight(단일 비행)**는 같은 작업에 대한 중복 동시 요청이 생겼을 때 첫 번째 실행 하나만 실제로 발사하고, 나머지 호출자는 그 하나의 진행 중 `Promise` 결과를 공유하게 만드는 패턴이다.

### 3.2 SwrQueryStore: 시간 구간 분기와 세대 승격

> **한 줄 요약**: 값의 나이로 fresh, stale, 만료를 나누고, 무효화하면 세대를 올려 옛 응답의 기록 자격을 없앤다.

값의 나이(`age`)에 따라 동작이 달라진다.

| 구간 | 조건 | 동작 |
| :--- | :--- | :--- |
| fresh | `age < freshMs` | 캐시를 반환 |
| stale | `age < freshMs + staleMs` | 캐시를 반환하고 뒤에서 다시 요청 |
| 만료 또는 없음 | 그 외 | 새 응답을 기다림 |

다음 블록은 `src/spa-client.ts`에 이어지는 `SwrQueryStore` 클래스의 앞부분이다. 클래스는 3.3절 블록에서 닫힌다. 먼저 이 클래스가 쓰는 타입을 같은 파일에 둔다.

```ts
// src/spa-client.ts (계속)
export interface SwrQueryOptions<T> {
  key: string;
  freshMs: number;
  staleMs: number;
  tags?: readonly string[];
  signal?: AbortSignal;
  fetcher: (signal: AbortSignal) => Promise<T>;
}

export interface SwrStoreOptions {
  now?: () => number;
  onBackgroundError?: (key: string, error: unknown) => void;
}

interface SwrCacheEntry<T> {
  data: T;
  updatedAt: number;
  tags: Set<string>;
  generation: number;
}

interface InFlightRecord<T> {
  generation: number;
  tags: Set<string>;
  promise: Promise<T>;
  controller: AbortController;
  waiterCount: number;
  background: boolean;
}

// signal.reason은 abort()를 이유 없이 부르면 AbortError 예외 객체다.
function createAbortError(reason: unknown): unknown {
  return reason ?? new DOMException('Aborted', 'AbortError');
}

// 같은 키에는 항상 같은 타입의 데이터를 쓴다. 이 약속은 타입 검사가 지켜 주지 않는다.
export class SwrQueryStore {
  private readonly nowFn: () => number;
  private readonly onBackgroundError?: (key: string, error: unknown) => void;
  private readonly cache = new Map<string, SwrCacheEntry<unknown>>();
  private readonly generations = new Map<string, number>();
  private readonly inFlight = new Map<string, InFlightRecord<unknown>>();

  constructor(options: SwrStoreOptions = {}) {
    this.nowFn = options.now ?? (() => Date.now());
    this.onBackgroundError = options.onBackgroundError;
  }

  async query<T>(options: SwrQueryOptions<T>): Promise<T> {
    if (options.signal?.aborted) {
      throw createAbortError(options.signal.reason);
    }
    // 부정 비교를 써야 NaN도 걸러진다.
    if (!(options.freshMs >= 0 && options.staleMs >= 0)) {
      throw new RangeError('freshMs and staleMs must be non-negative numbers');
    }

    const now = this.nowFn();
    const cached = this.cache.get(options.key) as SwrCacheEntry<T> | undefined;
    if (cached !== undefined) {
      const age = Math.max(0, now - cached.updatedAt);
      if (age < options.freshMs) {
        return cached.data;
      }
      if (age < options.freshMs + options.staleMs) {
        const flight = this.startOrJoinFetch(options, true);
        flight.promise.catch((error) => {
          this.onBackgroundError?.(options.key, error);
        });
        return cached.data;
      }
    }

    return this.awaitForegroundFetch(options);
  }

  invalidateTag(tag: string): number {
    const affectedKeys = new Set<string>();
    for (const [key, entry] of this.cache.entries()) {
      if (entry.tags.has(tag)) {
        affectedKeys.add(key);
      }
    }
    // 첫 응답을 기다리는 키는 캐시에 없으므로 진행 중 요청도 살핀다.
    for (const [key, flight] of this.inFlight.entries()) {
      if (flight.tags.has(tag)) {
        affectedKeys.add(key);
      }
    }

    for (const key of affectedKeys) {
      this.cache.delete(key);
      this.inFlight.delete(key);
      this.generations.set(key, this.getGeneration(key) + 1);
    }
    return affectedKeys.size;
  }

  peek<T = unknown>(key: string): T | undefined {
    const entry = this.cache.get(key) as SwrCacheEntry<T> | undefined;
    return entry?.data;
  }

  // 3.4절의 변이 게이트가 재정의할 수 있도록 protected로 둔다.
  protected getGeneration(key: string): number {
    return this.generations.get(key) ?? 0;
  }
```

기준 시나리오에서 `t = 1_000`에 `'state-v1'`이 저장된 뒤 `t = 3_000`이 되면 `age(2_000)`가 `freshMs(1_000)`보다 크고 `freshMs + staleMs(6_000)`보다 작다. `query()`는 즉시 `'state-v1'`을 돌려주면서 `startOrJoinFetch(options, true)`로 백그라운드 재검증만 띄운다.

이어서 `invalidateTag('orders')`가 호출되면 `cache`와 `inFlight` 양쪽을 모두 훑어 `'orders'` 태그를 가진 키를 지우고, `generations.set(key, this.getGeneration(key) + 1)`로 세대를 `0`에서 `1`로 올린다.

`invalidateTag`에는 알아 둘 동작이 있다. 무효화 전에 이미 기다리던 호출자는 옛 응답을 그대로 받는다. 캐시에만 남지 않는다. 이 저장소는 화면에 변경을 알리지도 않으므로, 무효화한 쪽이 다시 조회해야 한다.

### 3.3 startOrJoinFetch와 awaitForegroundFetch

> **한 줄 요약**: 응답이 끝났을 때 세대가 같을 때만 캐시에 쓰고, 기다리는 사람이 모두 사라졌을 때만 요청을 끊는다.

다음 블록은 `SwrQueryStore` 클래스의 나머지 부분이며 클래스를 닫는다.

```ts
// src/spa-client.ts (계속)
  private startOrJoinFetch<T>(
    options: SwrQueryOptions<T>,
    isBackground: boolean,
  ): InFlightRecord<T> {
    const generation = this.getGeneration(options.key);
    const existing = this.inFlight.get(options.key) as InFlightRecord<T> | undefined;
    if (existing !== undefined && existing.generation === generation) {
      for (const tag of options.tags ?? []) {
        existing.tags.add(tag);
      }
      if (!isBackground) {
        existing.background = false;
      }
      return existing;
    }

    const controller = new AbortController();
    const tags = new Set<string>(options.tags ?? []);
    const record: InFlightRecord<T> = {
      generation,
      tags,
      promise: Promise.resolve(undefined as T),
      controller,
      waiterCount: 0,
      background: isBackground,
    };

    record.promise = (async () => {
      // 아래에서 inFlight에 등록한 뒤에 fetcher를 시작한다.
      await Promise.resolve();
      try {
        const data = await options.fetcher(controller.signal);
        if (this.getGeneration(options.key) === generation) {
          this.cache.set(options.key, {
            data,
            updatedAt: this.nowFn(),
            tags: new Set(record.tags),
            generation,
          });
        }
        return data;
      } finally {
        // 옛 요청이 새 요청의 자리를 지우면 안 된다.
        const current = this.inFlight.get(options.key);
        if (current === record) {
          this.inFlight.delete(options.key);
        }
      }
    })();

    // 모든 포그라운드 대기자가 취소로 빠져나간 뒤 fetcher가 실패해도 미처리 거절이 되지 않게 한다.
    record.promise.catch(() => {});
    this.inFlight.set(options.key, record as InFlightRecord<unknown>);
    return record;
  }

  private async awaitForegroundFetch<T>(options: SwrQueryOptions<T>): Promise<T> {
    const flight = this.startOrJoinFetch(options, false);
    flight.waiterCount += 1;

    const signal = options.signal;
    if (!signal) {
      try {
        return await flight.promise;
      } finally {
        flight.waiterCount -= 1;
      }
    }

    return new Promise<T>((resolve, reject) => {
      let settled = false;
      const onAbort = () => {
        if (settled) return;
        settled = true;
        flight.waiterCount -= 1;
        if (flight.waiterCount <= 0 && !flight.background) {
          // 끊기 전에 맵에서 지워야 곧바로 다시 조회한 호출자가 중단된 요청에 합류하지 않는다.
          if (this.inFlight.get(options.key) === flight) {
            this.inFlight.delete(options.key);
          }
          flight.controller.abort(signal.reason);
        }
        reject(createAbortError(signal.reason));
      };

      if (signal.aborted) {
        onAbort();
        return;
      }

      signal.addEventListener('abort', onAbort, { once: true });
      flight.promise.then(
        (value) => {
          if (settled) return;
          settled = true;
          signal.removeEventListener('abort', onAbort);
          flight.waiterCount -= 1;
          resolve(value);
        },
        (error) => {
          if (settled) return;
          settled = true;
          signal.removeEventListener('abort', onAbort);
          flight.waiterCount -= 1;
          reject(error);
        },
      );
    });
  }
}
```

이 두 메서드는 SWR 엔진의 까다로운 경합 두 가지를 막는다.

- **첫째, `startOrJoinFetch`의 세대 가드 `this.getGeneration(options.key) === generation`**
  - 기준 시나리오에서 `invalidateTag('orders')` 직후 새 조회가 세대 `1`로 `'state-v3-after-mutation'`을 캐시에 쓴다.
  - 그 뒤 세대 `0`에서 출발했던 `slowStaleBg`가 `'state-v2-stale-bg'`를 들고 도착하면 `1 === 0`이 거짓이다. `this.cache.set`을 건너뛰어 최신 상태를 지킨다.
  - `finally`에서 `current === record`를 확인하고 `inFlight`를 비우므로, 이전 세대 요청이 새 세대의 슬롯을 지우는 일이 없다.
  - `record.promise.catch(() => {})`가 없으면 포그라운드 대기자가 모두 취소로 빠져나간 뒤 `fetcher`가 실패할 때 미처리 거절이 발생한다.
- **둘째, `awaitForegroundFetch`의 `waiterCount` 참조 카운트 취소**
  - 컴포넌트 A와 B가 같은 키를 함께 기다리면 `waiterCount`는 `2`다.
  - A만 언마운트되어 신호가 중단되면 `waiterCount`가 `1`로 줄지만 `<= 0`이 아니므로 `flight.controller.abort()`는 호출되지 않는다. B는 정상 응답을 받는다.
  - 마지막 대기자 B까지 취소되어 `waiterCount <= 0 && !flight.background`가 성립할 때만 실제 네트워크 요청을 중단한다.
  - 중단하기 전에 `inFlight`에서 지운다. 지우지 않으면 취소 직후 같은 키를 다시 조회한 호출자가 이미 중단된 요청에 합류해 `AbortError`를 받는다.

**추적**: 기준 시나리오의 SWR 경합이다. `freshMs`는 1000, `staleMs`는 5000이다.

| 시각 | 일어나는 일 | 캐시 | 세대 |
| :--- | :--- | :--- | :--- |
| 1000 | 첫 조회 | `state-v1` | 0 |
| 3000 | stale 조회. `state-v1`을 받고 느린 재검증 A 시작 | `state-v1` | 0 |
| 이후 | 주문 취소 후 `invalidateTag('orders')` | 없음 | 1 |
| 이후 | 새 조회 B 완료 | `state-v3-after-mutation` | 1 |
| 이후 | A가 `state-v2-stale-bg`로 완료. 세대가 달라 쓰지 않음 | `state-v3-after-mutation` | 1 |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 완료 시점의 세대 비교 | A의 늦은 옛 응답이 `state-v3-after-mutation`을 덮는다 |
| `invalidateTag`의 `generations` 증가 | 캐시와 `inFlight`만 지우면 이미 날아가는 A의 클로저가 응답이 올 때 `cache.set`을 호출한다 |
| `invalidateTag`의 `inFlight` 순회 | 첫 응답을 기다리는 키(캐시에 없음)는 세대가 오르지 않아 옛 응답이 캐시에 쓰인다 |
| `finally`의 `current === record` | 옛 요청이 끝나며 새 요청의 등록을 지워, 이후 합류가 깨진다 |
| `waiterCount` | 한 화면의 취소가 다른 화면의 요청까지 끊는다 |
| 중단 전 `inFlight` 삭제 | 취소 직후의 새 조회가 중단된 요청에 합류해 `AbortError`를 받는다 |
| `background` 표시 | stale 값을 준 뒤의 재검증이 다른 호출자의 취소로 끊길 수 있다 |
| `await Promise.resolve()` | 동기 예외를 던지는 `fetcher` 뒤에 실패한 요청이 맵에 남는다 |

### 3.4 변이 게이트: 방어선이 실제로 잡는지 역검증

테스트가 통과한다는 것만으로는 방어 코드가 검증됐다고 할 수 없다. 방어 코드를 하나 고의로 망가뜨리고 같은 검증이 실패하는지 본다. 이런 방식을 변이 테스트(mutation testing)라고 한다.

아래 게이트는 정상 구현을 먼저 통과시킨 뒤 결함을 심은 변이체를 같은 검증 함수(`verifySystemInvariants`)에 넣는다. 변이체가 검증을 통과해 살아남으면 그 방어선은 테스트가 지켜 주지 못한다는 뜻이다.

- `M1-auth-missing-single-flight`: 갱신 공유를 빼서 10건 동시 `401`에서 `refreshCalls === 10`이 된다. `[INV-AUTH-SINGLE-FLIGHT]`에 걸려 잡힌다.
- `M2-swr-missing-generation-guard`: 세대 대조를 빼서 `'state-v2-stale-bg'`가 `'state-v3-after-mutation'`을 덮는다. `[INV-SWR-GENERATION]`에 걸려 잡힌다.

```ts
// src/mutation-gate.ts
import { createDeferred, flush } from './deferred';
import { AuthHttpClient, SwrQueryStore, type AuthClientOptions } from './spa-client';

export interface Sut {
  createClient(options: AuthClientOptions): AuthHttpClient;
  createStore(now: () => number): SwrQueryStore;
}

export const PRODUCTION_SUT: Sut = {
  createClient: (options) => new AuthHttpClient(options),
  createStore: (now) => new SwrQueryStore({ now }),
};

// M1: 갱신 Promise를 공유하지 않고 요청마다 갱신한다.
class NoSingleFlightClient extends AuthHttpClient {
  protected override async acquireFreshToken(): Promise<string> {
    const next = await this.refreshTokenFn();
    this.accessToken = next;
    return next;
  }
}

// M2: 세대가 항상 0이라 완료 시점의 세대 비교가 항상 통과한다.
class NoGenerationStore extends SwrQueryStore {
  protected override getGeneration(): number {
    return 0;
  }
}

interface Mutant {
  id: string;
  description: string;
  sut: Sut;
}

function buildMutants(): Mutant[] {
  return [
    {
      id: 'M1-auth-missing-single-flight',
      description: '동시 401마다 갱신을 따로 호출한다',
      sut: { ...PRODUCTION_SUT, createClient: (o) => new NoSingleFlightClient(o) },
    },
    {
      id: 'M2-swr-missing-generation-guard',
      description: '완료 시점의 세대 대조를 하지 않는다',
      sut: { ...PRODUCTION_SUT, createStore: (now) => new NoGenerationStore({ now }) },
    },
  ];
}

async function verifyAuthInvariant(sut: Sut): Promise<void> {
  let refreshCalls = 0;
  const gate = createDeferred<string>();
  const client = sut.createClient({
    initialAccessToken: 'tok-expired',
    refreshToken: async () => {
      refreshCalls += 1;
      return gate.promise;
    },
    transport: async (req) =>
      req.headers?.Authorization === 'Bearer tok-fresh-v2'
        ? { status: 200, data: null }
        : { status: 401, data: null },
  });

  const pending = Array.from({ length: 10 }, (_, idx) =>
    client.request({ path: `/api/items/${idx}` }),
  );
  await flush();
  gate.resolve('tok-fresh-v2');
  await Promise.all(pending);

  if (refreshCalls !== 1) {
    throw new Error(`[INV-AUTH-SINGLE-FLIGHT] refreshToken이 ${refreshCalls}회 호출됐다`);
  }
}

async function verifySwrInvariant(sut: Sut): Promise<void> {
  let now = 1_000;
  const store = sut.createStore(() => now);
  const slowStaleBg = createDeferred<string>();
  const base = { key: 'orders:detail:42', freshMs: 1_000, staleMs: 5_000, tags: ['orders'] };

  await store.query({ ...base, fetcher: async () => 'state-v1' });
  now = 3_000;
  await store.query({ ...base, fetcher: () => slowStaleBg.promise });
  store.invalidateTag('orders');
  await store.query({ ...base, fetcher: async () => 'state-v3-after-mutation' });

  slowStaleBg.resolve('state-v2-stale-bg');
  await flush();

  const cached = store.peek(base.key);
  if (cached !== 'state-v3-after-mutation') {
    throw new Error(`[INV-SWR-GENERATION] 캐시가 ${String(cached)}로 되돌아갔다`);
  }
}

export async function verifySystemInvariants(sut: Sut): Promise<void> {
  await verifyAuthInvariant(sut);
  await verifySwrInvariant(sut);
}

export interface MutantReport {
  id: string;
  description: string;
  killed: boolean;
  caughtBy?: string;
}

export interface MutationGateSummary {
  total: number;
  killed: number;
  survived: number;
  reports: MutantReport[];
}

export async function runMutationGate(): Promise<MutationGateSummary> {
  await verifySystemInvariants(PRODUCTION_SUT);

  const reports: MutantReport[] = [];
  for (const mutant of buildMutants()) {
    try {
      await verifySystemInvariants(mutant.sut);
      reports.push({ id: mutant.id, description: mutant.description, killed: false });
    } catch (error) {
      reports.push({
        id: mutant.id,
        description: mutant.description,
        killed: true,
        caughtBy: error instanceof Error ? error.message : String(error),
      });
    }
  }

  const killed = reports.filter((r) => r.killed).length;
  return { total: reports.length, killed, survived: reports.length - killed, reports };
}
```

정상 구현이 검증을 통과하지 못하면 게이트 자체가 예외로 끝난다. 최종 `survived === 0`이어야 테스트가 실제 방어선 누락을 잡는다고 볼 수 있다. 검증이 변이체에서 실패했더라도 실패 이유가 의도한 불변식인지 `caughtBy`로 확인한다. 문법 오류로 실패한 것은 방어선을 잡은 증거가 아니다.

### 3.5 오답 해부와 검증 테스트

**쌍 1: `isRefreshing` 불리언**

```ts
// 잘못된 코드: boolean 플래그만 두고 갱신 결과를 기다리는 대기 큐가 없다.
let isRefreshing = false;
async function fetchWithRefresh(req: HttpRequestOptions) {
  const res = await transport(req);
  if (res.status !== 401) return res;
  if (!isRefreshing) {
    isRefreshing = true;
    const nextToken = await refreshTokenFn(); // 실패하면 isRefreshing이 풀리지 않는다.
    accessToken = nextToken;
    isRefreshing = false;
  }
  return transport(req); // 2~10번 요청은 갱신이 끝나기도 전에 옛 토큰으로 바로 재시도해 또 401을 받는다.
}
```

- `t0`: 10개 요청이 `'tok-expired'`로 동시에 `401`을 받는다.
- `t1`: 1번 요청이 `isRefreshing = true`를 세우고 `await refreshTokenFn()`에 들어간 사이, 2~10번 요청은 `if (!isRefreshing)`을 건너뛴다. 아직 갱신되지 않은 옛 토큰으로 즉시 다시 보내 `401`로 실패한다. 이 `if`를 없애고 각 요청이 각자 `refreshTokenFn()`을 부르게 바꾼 변형이라면, RTR 서버가 옛 리프레시 토큰의 재사용으로 보고 세션을 폐기할 수 있다.
- `t2`: 1번의 `refreshTokenFn()`이 일시적 타임아웃으로 예외를 던지면 `isRefreshing = true`가 영영 풀리지 않는다. 이후 요청은 아무도 갱신하지 않는다.

올바른 코드는 3.1절의 `acquireFreshToken`이다.

**쌍 2: 세대 대조 없는 캐시 기록**

```ts
// 잘못된 코드: 응답이 왔을 때 무효화되었는지 확인하지 않고 캐시에 쓴다.
if (age < q.freshMs + q.staleMs) {
  const controller = new AbortController();
  q.fetcher(controller.signal)
    .then((fresh) => {
      cache.set(q.key, { data: fresh, updatedAt: nowFn(), tags: new Set(q.tags ?? []) });
    })
    .catch(() => {});
  return hit.data as T;
}
```

- `t0`: `t = 3_000`에 `'orders:detail:42'`의 stale 백그라운드 재검증(`slowStaleBg`)이 출발한다.
- `t1`: 사용자가 주문을 취소하고 `invalidateTag('orders')`를 호출한 뒤, 새 조회로 `'state-v3-after-mutation'`을 받아 캐시에 저장한다.
- `t2`: 네트워크에 떠 있던 `slowStaleBg`가 `'state-v2-stale-bg'`를 들고 도착해 검사 없이 `cache.set`을 실행한다. 화면에는 취소되기 전 주문 상태가 다시 살아난다.

올바른 코드는 3.3절의 `startOrJoinFetch`에 있는 세대 대조다.

**검증 테스트**

```ts
// test/spa-client.test.ts
import { describe, expect, it } from 'vitest';
import { createDeferred, flush } from '../src/deferred';
import { runMutationGate } from '../src/mutation-gate';
import { AuthHttpClient, SwrQueryStore } from '../src/spa-client';

describe('AuthHttpClient', () => {
  it('10개의 동시 요청이 401을 받으면 단 1회만 토큰을 갱신하고 모두 새 토큰으로 재시도한다', async () => {
    let refreshCount = 0;
    let transportCalls = 0;
    const refreshGate = createDeferred<string>();

    const client = new AuthHttpClient({
      initialAccessToken: 'tok-expired',
      refreshToken: async () => {
        refreshCount += 1;
        return refreshGate.promise;
      },
      transport: async (req) => {
        transportCalls += 1;
        if (req.headers?.Authorization === 'Bearer tok-expired') {
          return { status: 401, data: { error: 'token_expired' } };
        }
        if (req.headers?.Authorization === 'Bearer tok-fresh-v2') {
          return { status: 200, data: { path: req.path } };
        }
        return { status: 401, data: { error: 'unexpected_token' } };
      },
    });

    const pending = Array.from({ length: 10 }, (_, idx) =>
      client.request<{ path: string }>({ path: `/api/items/${idx}` }),
    );

    // 모든 요청이 갱신을 기다리는 상태를 만든 뒤에 완료시킨다.
    await flush();
    refreshGate.resolve('tok-fresh-v2');

    const responses = await Promise.all(pending);
    expect(refreshCount).toBe(1);
    expect(transportCalls).toBe(20);
    expect(client.getAccessToken()).toBe('tok-fresh-v2');
    expect(responses.every((r) => r.status === 200)).toBe(true);
  });

  it('재시도도 401이면 다시 갱신하지 않고 그대로 반환한다', async () => {
    let refreshCount = 0;
    const client = new AuthHttpClient({
      initialAccessToken: 'tok-expired',
      refreshToken: async () => {
        refreshCount += 1;
        return 'tok-fresh-v2';
      },
      transport: async () => ({ status: 401, data: null }),
    });

    const response = await client.request({ path: '/api/admin' });
    expect(response.status).toBe(401);
    expect(refreshCount).toBe(1);
  });
});

describe('SwrQueryStore', () => {
  const base = { key: 'orders:detail:42', freshMs: 1_000, staleMs: 5_000, tags: ['orders'] };

  it('invalidateTag 직후 지연 도착한 이전 세대 백그라운드 응답이 새 캐시 데이터를 덮어쓰지 못한다', async () => {
    let now = 1_000;
    const slowStaleBg = createDeferred<string>();
    const store = new SwrQueryStore({ now: () => now });

    await store.query({ ...base, fetcher: async () => 'state-v1' });

    now = 3_000;
    const staleRead = await store.query({ ...base, fetcher: () => slowStaleBg.promise });
    expect(staleRead).toBe('state-v1');

    expect(store.invalidateTag('orders')).toBe(1);
    expect(store.peek(base.key)).toBeUndefined();

    const mutatedRead = await store.query({ ...base, fetcher: async () => 'state-v3-after-mutation' });
    expect(mutatedRead).toBe('state-v3-after-mutation');

    slowStaleBg.resolve('state-v2-stale-bg');
    await flush();

    expect(store.peek(base.key)).toBe('state-v3-after-mutation');
  });

  it('한 대기자만 취소하면 내부 요청은 유지하고, 모두 취소하면 끊는다', async () => {
    const store = new SwrQueryStore();
    const gate = createDeferred<string>();
    const signals: AbortSignal[] = [];
    const fetcher = (signal: AbortSignal) => {
      signals.push(signal);
      return gate.promise;
    };
    const a = new AbortController();
    const b = new AbortController();

    const first = store.query({ ...base, fetcher, signal: a.signal });
    const second = store.query({ ...base, fetcher, signal: b.signal });
    await flush();

    a.abort();
    await expect(first).rejects.toMatchObject({ name: 'AbortError' });
    expect(signals).toHaveLength(1);
    expect(signals[0]!.aborted).toBe(false);

    b.abort();
    await expect(second).rejects.toMatchObject({ name: 'AbortError' });
    expect(signals[0]!.aborted).toBe(true);
  });

  it('마지막 대기자가 취소한 직후의 새 조회는 중단된 요청에 합류하지 않는다', async () => {
    const store = new SwrQueryStore();
    const a = new AbortController();
    const first = store.query({
      ...base,
      signal: a.signal,
      fetcher: () => createDeferred<string>().promise, // 신호를 무시하고 끝나지 않는 요청
    });
    await flush();
    a.abort();
    await expect(first).rejects.toMatchObject({ name: 'AbortError' });

    await expect(store.query({ ...base, fetcher: async () => 'new' })).resolves.toBe('new');
  });

  it('fetcher가 동기 예외를 던져도 다음 조회가 가능하다', async () => {
    const store = new SwrQueryStore();
    const broken = (): Promise<string> => {
      throw new Error('sync boom');
    };

    await expect(store.query({ ...base, fetcher: broken })).rejects.toThrow('sync boom');
    await expect(store.query({ ...base, fetcher: async () => 'ok' })).resolves.toBe('ok');
  });
});

describe('mutation gate', () => {
  it('모든 변이체가 잡힌다', async () => {
    const summary = await runMutationGate();
    expect(summary.survived).toBe(0);
    expect(summary.killed).toBe(summary.total);
  });
});
```

<details>
<summary><strong>확인 문제 (3장)</strong></summary>

1. `awaitForegroundFetch`에서 `waiterCount`를 세지 않고 첫 번째 호출자의 `signal`에 `signal.addEventListener('abort', () => flight.controller.abort())`를 바로 연결하면 어떤 문제가 생기는가?
   - **답**: 위젯 A와 B가 같은 키 `'user:profile'`을 동시에 조회하며 같은 `inFlight` 레코드를 공유한다. A가 라우트 전환이나 탭 닫기로 언마운트되면, B가 아직 기다리는 실제 네트워크 요청까지 함께 끊긴다.
2. `SwrQueryStore.invalidateTag`에서 `this.cache.delete(key)`와 `this.inFlight.delete(key)`만 하고 `generations` 카운터를 올리지 않으면 어떻게 되는가?
   - **답**: 이미 실행 중이던 이전 `fetcher`의 `Promise` 클로저는 계속 돌다가 응답이 오면 `this.cache.set(...)`을 호출한다. 세대 비교가 없으면 새 변이 결과(`state-v3-after-mutation`)가 들어 있는 캐시를 옛 응답(`state-v2-stale-bg`)이 덮어써 화면 데이터가 과거로 돌아간다.

</details>

<a id="ch4-autocomplete-infinite-scroll-optimistic"></a>
## 4장. 자동완성, 무한 스크롤, 낙관적 토글

React 컴포넌트 계층에서는 읽기 경합(`SearchBox`, `useInfiniteScroll`)과 쓰기 경합(`handleToggle`)을 성격에 맞게 나누어 제어한다. 읽기는 옛 요청을 끊거나 결과를 버리면 된다. 쓰기는 서버가 이미 처리했을 수 있으므로 끊지 않고 순서와 확정값으로 다룬다.

### 4.1 자동완성: 디바운스, 취소, 현재 검색어 확인

> **한 줄 요약**: 디바운스는 요청 수를 줄이고, 취소는 옛 요청을 끊고, 검색어 비교는 옛 결과를 감춘다.

세 장치는 서로 다른 문제를 푼다.

- 디바운스는 입력이 멈출 때까지 요청 출발을 미룬다. 이미 출발한 요청에는 아무 일도 하지 않는다.
- `useEffect`의 정리 함수는 다음 효과가 실행되기 전과 컴포넌트가 사라질 때 호출된다. 여기서 이전 요청을 취소한다.
- 결과에 검색어(`q`)를 함께 저장하고, 지금 입력값과 같을 때만 "결과가 없습니다"나 오류 문구를 보여 준다.

`fetch`는 `404`나 `500` 응답에서 `Promise`를 거절하지 않는다. `res.ok`를 직접 확인해야 한다.

```ts
// src/useDebouncedValue.ts
import { useEffect, useState } from 'react';

export function useDebouncedValue<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(id);
  }, [value, delay]);
  return debounced;
}
```

```ts
// src/api.ts
export interface Item {
  id: string;
  name: string;
}

export async function searchItems(q: string, signal?: AbortSignal): Promise<Item[]> {
  const res = await fetch(`/api/search?q=${encodeURIComponent(q)}`, { signal });
  if (!res.ok) throw new Error(`검색에 실패했습니다 (${res.status})`);
  const data = (await res.json()) as { items?: unknown } | null;
  // 타입은 서버 응답을 검사하지 않으므로 목록 모양만큼은 실행 중에 확인한다.
  const items = data?.items;
  if (!Array.isArray(items)) throw new Error('검색 응답 형식이 올바르지 않습니다');
  return items as Item[];
}
```

```tsx
// src/SearchBox.tsx
import { useEffect, useId, useState, type KeyboardEvent } from 'react';
import { searchItems, type Item } from './api';
import { useDebouncedValue } from './useDebouncedValue';

type SearchState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; q: string; items: Item[] }
  | { status: 'error'; q: string; message: string };

export function SearchBox({ onSelect }: { onSelect?: (item: Item) => void }) {
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<SearchState>({ status: 'idle' });
  const [activeIndex, setActiveIndex] = useState(-1);
  const listId = useId();
  const debouncedQuery = useDebouncedValue(query, 300);

  useEffect(() => {
    const q = debouncedQuery.trim();
    if (!q) return;
    const controller = new AbortController();
    setState({ status: 'loading' });
    searchItems(q, controller.signal)
      .then((items) => {
        // 신호를 무시하고 성공한 옛 응답도 버린다.
        if (controller.signal.aborted) return;
        setState({ status: 'success', q, items });
        setActiveIndex(-1);
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        // 서버나 브라우저의 오류 문구는 화면 상태에 담지 않는다.
        setState({ status: 'error', q, message: '검색하지 못했습니다. 잠시 후 다시 시도해 주세요.' });
      });
    return () => controller.abort();
  }, [debouncedQuery]);

  const current = query.trim();
  const items = state.status === 'success' ? state.items : [];
  const showList = open && current !== '';
  const isCurrent = (state.status === 'success' || state.status === 'error') && state.q === current;

  function choose(item: Item) {
    setQuery(item.name);
    setOpen(false);
    onSelect?.(item);
  }

  function handleKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    // 한글 같은 언어는 글자를 조합하는 중에 Enter로 조합을 확정한다. 이 Enter는 항목 선택이 아니다.
    if (e.nativeEvent.isComposing) return;
    if (e.key === 'Escape') {
      setOpen(false);
      return;
    }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      setOpen(true);
      if (items.length === 0) return;
      const step = e.key === 'ArrowDown' ? 1 : -1;
      setActiveIndex((i) =>
        i === -1 ? (step === 1 ? 0 : items.length - 1) : (i + step + items.length) % items.length,
      );
      return;
    }
    const active = items[activeIndex];
    if (e.key === 'Enter' && showList && active) {
      e.preventDefault();
      choose(active);
    }
  }

  return (
    <div>
      <input
        role="combobox"
        aria-label="검색"
        aria-autocomplete="list"
        aria-expanded={showList && items.length > 0}
        aria-controls={listId}
        aria-activedescendant={showList && activeIndex >= 0 ? `${listId}-${activeIndex}` : undefined}
        value={query}
        onChange={(e) => {
          setQuery(e.target.value);
          setOpen(true);
        }}
        onKeyDown={handleKeyDown}
        onBlur={() => setOpen(false)}
      />
      <ul id={listId} role="listbox" hidden={!(showList && items.length > 0)}>
        {items.map((item, index) => (
          <li
            key={item.id}
            id={`${listId}-${index}`}
            role="option"
            aria-selected={index === activeIndex}
            // 클릭 전에 입력창이 초점을 잃어 목록이 닫히는 것을 막는다.
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => choose(item)}
          >
            {item.name}
          </li>
        ))}
      </ul>
      {showList && state.status === 'loading' && <p role="status">검색 중</p>}
      {showList && isCurrent && state.status === 'success' && items.length === 0 && (
        <p role="status">결과가 없습니다</p>
      )}
      {showList && isCurrent && state.status === 'error' && <p role="alert">{state.message}</p>}
    </div>
  );
}
```

화면에 넣는 문자열은 React의 중괄호로 출력하면 텍스트로 처리된다. `dangerouslySetInnerHTML`에는 넣지 않는다.

**추적**: `"r"`을 입력하고 300ms 넘게 지난 뒤 `"e"`를 더 입력한다. `"r"` 응답은 900ms, `"re"` 응답은 50ms가 걸린다. 시각은 대략값이다.

| 시각 | 일어나는 일 | 화면 |
| :--- | :--- | :--- |
| 0ms | `"r"` 입력 | 비어 있음 |
| 300ms | `"r"` 요청 출발 | 검색 중 |
| 400ms | `"e"` 입력. 디바운스가 다시 시작 | 검색 중 |
| 700ms | `"r"` 요청 취소, `"re"` 요청 출발 | 검색 중 |
| 750ms | `"re"` 응답 | `react`, `redux` |
| 1200ms | `"r"` 응답이 올 시각. 취소했으므로 무시 | `react`, `redux` |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 디바운스 | 글자마다 요청이 나간다 |
| 정리 함수의 `abort()`와 `aborted` 확인 | 늦은 옛 응답이 저장된 결과를 덮는다 |
| `isCurrent` (`state.q === current`) | 새 글자를 입력한 직후에 이전 검색어의 "결과가 없습니다"나 오류 문구가 보인다 |
| `res.ok` 확인 | 실패 응답의 본문을 성공 데이터처럼 해석한다 |
| `isComposing` 확인 | 한글 조합을 확정하는 `Enter`가 항목을 선택한다 |
| 고정된 오류 문구 | 서버나 브라우저의 내부 오류 문구가 화면에 노출된다 |

```tsx
// 잘못된 코드: 디바운스로 호출 횟수만 줄이고 진행 중 요청은 취소하지 않는다.
const debouncedQuery = useDebouncedValue(query, 300);
useEffect(() => {
  const q = debouncedQuery.trim();
  if (!q) return;
  searchItems(q).then((items) => setState({ status: 'success', q, items }));
}, [debouncedQuery]);
```

- `t0`: `"r"` 입력 후 300ms가 지나 `"r"` 요청(서버 응답 900ms 소요)이 출발한다.
- `t1`: 사용자가 `"e"`를 추가하고 300ms가 지나 `"re"` 요청(서버 응답 50ms 소요)이 먼저 도착해 `["react", "redux"]`가 표시된다.
- `t2`: 뒤늦게 `"r"`의 응답 `["rust"]`가 도착해 `setState`를 덮어쓴다. 입력창은 `"re"`인데 드롭다운에는 `"rust"`가 보인다.

올바른 코드는 위 `SearchBox`의 `useEffect`다.

```tsx
// test/search-box.test.tsx
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SearchBox } from '../src/SearchBox';

// fetch를 가로채 호출을 기록하고, 응답 시점은 테스트가 정한다.
function mockFetch() {
  const calls: { q: string; signal?: AbortSignal; respond: (names: string[]) => void }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
      const q = new URL(String(input), 'http://localhost').searchParams.get('q') ?? '';
      return new Promise<Response>((resolve, reject) => {
        const signal = init?.signal ?? undefined;
        signal?.addEventListener('abort', () => reject(signal.reason));
        calls.push({
          q,
          signal,
          respond: (names) =>
            resolve(
              new Response(JSON.stringify({ items: names.map((name) => ({ id: name, name })) })),
            ),
        });
      });
    }),
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe('SearchBox', () => {
  it('늦게 도착한 앞 검색어의 응답이 최신 결과를 덮어쓰지 않는다', async () => {
    const calls = mockFetch();
    const user = userEvent.setup();
    render(<SearchBox />);
    const input = screen.getByRole('combobox');

    await user.type(input, 'r');
    await waitFor(() => expect(calls).toHaveLength(1));
    await user.type(input, 'e');
    await waitFor(() => expect(calls).toHaveLength(2));
    expect(calls.map((c) => c.q)).toEqual(['r', 're']);
    expect(calls[0]!.signal?.aborted).toBe(true);

    await act(async () => calls[1]!.respond(['react', 'redux']));
    await act(async () => calls[0]!.respond(['rust']));
    expect(await screen.findByRole('option', { name: 'react' })).toBeTruthy();
    expect(screen.queryByRole('option', { name: 'rust' })).toBeNull();
  });

  it('IME 조합 중의 Enter는 선택하지 않는다', async () => {
    const calls = mockFetch();
    const onSelect = vi.fn();
    const user = userEvent.setup();
    render(<SearchBox onSelect={onSelect} />);
    const input = screen.getByRole('combobox');

    await user.type(input, '연');
    await waitFor(() => expect(calls).toHaveLength(1));
    await act(async () => calls[0]!.respond(['연필']));
    await user.keyboard('{ArrowDown}');

    fireEvent.keyDown(input, { key: 'Enter', isComposing: true });
    expect(onSelect).not.toHaveBeenCalled();
    fireEvent.keyDown(input, { key: 'Enter' });
    expect(onSelect).toHaveBeenCalledTimes(1);
  });
});
```

### 4.2 무한 스크롤: 동기 잠금과 커서

> **한 줄 요약**: 중복 요청은 렌더링을 기다리지 않는 값으로 막고, 커서도 같은 곳에서 바로 갱신한다.

커서(cursor)는 서버가 다음 페이지의 시작 위치로 알려 주는 값이다.

React 상태를 바꿔도 이미 만들어진 함수가 읽는 값은 바로 바뀌지 않는다. 다음 렌더링 전에 함수가 두 번 호출되면 둘 다 `isLoading === false`를 읽는다. 그래서 잠금(`isLoadingRef`)과 커서(`cursorRef`)는 ref에 담아 즉시 바꾼다. 화면에 보여 줄 값만 상태로 둔다.

`IntersectionObserver`는 지정한 요소가 화면에 들어오는지 알려 준다. 로딩 중이거나 실패한 뒤에는 관찰을 끊고, 끝나면 다시 시작한다. 다시 관찰을 시작하면 현재 상태가 한 번 통지되므로, 목록이 짧아 감시 요소가 계속 보여도 다음 페이지를 요청한다. 실패한 뒤에는 자동으로 반복하지 않고 사용자의 재시도를 기다린다. 이 동작은 jsdom에서 확인할 수 없으므로 실제 브라우저에서 확인한다.

```tsx
// src/ReactUiPatterns.tsx
import { useCallback, useEffect, useRef, useState } from 'react';

export interface Page<T> {
  items: T[];
  nextCursor: string | null;
}

export type FetchPageFn<T> = (cursor: string | null, signal: AbortSignal) => Promise<Page<T>>;

function isAbortError(err: unknown): boolean {
  return err instanceof Error && err.name === 'AbortError';
}

// fetchFn은 렌더링마다 새로 만들지 않는다. 바뀌면 loadNextPage가 새로 만들어져 관찰이 다시 시작된다.
export function useInfiniteScroll<T>(fetchFn: FetchPageFn<T>) {
  const [items, setItems] = useState<T[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [hasMore, setHasMore] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const isLoadingRef = useRef(false);
  const hasMoreRef = useRef(true);
  const cursorRef = useRef<string | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const sentinelRef = useRef<HTMLDivElement>(null);

  const loadNextPage = useCallback(async () => {
    if (isLoadingRef.current || !hasMoreRef.current) return;

    isLoadingRef.current = true;
    setIsLoading(true);
    setError(null);

    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const res = await fetchFn(cursorRef.current, controller.signal);
      if (controller.signal.aborted) return;
      setItems((prev) => [...prev, ...res.items]);
      // 다음 렌더링 전에 다시 호출돼도 새 커서를 읽어야 하므로 ref를 바로 갱신한다.
      cursorRef.current = res.nextCursor;
      const nextHasMore = res.nextCursor !== null;
      hasMoreRef.current = nextHasMore;
      setHasMore(nextHasMore);
    } catch (err: unknown) {
      if (!isAbortError(err)) {
        // 서버나 브라우저의 오류 문구는 화면에 노출하지 않는다.
        setError('게시물을 불러오지 못했습니다.');
      }
    } finally {
      isLoadingRef.current = false;
      setIsLoading(false);
      if (abortControllerRef.current === controller) abortControllerRef.current = null;
    }
  }, [fetchFn]);

  // 컴포넌트가 사라질 때 진행 중인 요청을 끊는다.
  useEffect(() => () => abortControllerRef.current?.abort(), []);

  const watching = hasMore && !isLoading && error === null;
  useEffect(() => {
    const node = sentinelRef.current;
    if (!node || !watching) return;
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) void loadNextPage();
    });
    observer.observe(node);
    return () => observer.disconnect();
  }, [watching, loadNextPage]);

  return { items, isLoading, hasMore, error, loadNextPage, sentinelRef };
}

export interface Post {
  id: string;
  title: string;
}

export function PostFeed({ fetchFn }: { fetchFn: FetchPageFn<Post> }) {
  const { items, isLoading, error, loadNextPage, sentinelRef } = useInfiniteScroll(fetchFn);
  return (
    <section>
      <ul>
        {items.map((post) => (
          <li key={post.id}>{post.title}</li>
        ))}
      </ul>
      {isLoading && <p role="status">불러오는 중</p>}
      {error !== null && (
        <p role="alert">
          {error}{' '}
          <button type="button" onClick={() => void loadNextPage()}>
            다시 시도
          </button>
        </p>
      )}
      <div ref={sentinelRef} />
    </section>
  );
}
```

**추적**

| 순서 | 일어나는 일 | `isLoadingRef` | `cursorRef` |
| :--- | :--- | :--- | :--- |
| 1 | 첫 페이지 요청 | `true` | `null` |
| 2 | 응답 전에 `loadNextPage`가 한 번 더 호출됨. 바로 반환 | `true` | `null` |
| 3 | `nextCursor: 'c1'` 응답 | `false` | `'c1'` |
| 4 | 렌더링 전에 `loadNextPage` 호출 | `true` | `'c1'`로 요청 |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `isLoadingRef` | 같은 커서의 요청이 겹치고 같은 항목이 두 번 붙는다 |
| `cursorRef` 즉시 갱신 | 상태로만 두면 잠금이 풀린 직후 이전 커서로 다시 요청해 같은 페이지가 반복된다 |
| `AbortError` 제외 | 취소가 오류 문구로 보인다 |
| 언마운트 시 `abort()` | 사라진 화면의 요청이 계속 진행된다 |
| 실패 시 관찰 중단 | 실패와 재요청이 반복된다 |

```tsx
// 잘못된 코드: isLoading은 다음 렌더링까지 이전 값일 수 있고, 커서도 상태로만 둔다.
const loadNext = async () => {
  if (isLoading || !hasMore) return;
  setIsLoading(true);
  const res = await fetchFn(cursor, controller.signal);
  setItems((prev) => [...prev, ...res.items]);
  setCursor(res.nextCursor);
};
```

```tsx
// test/use-infinite-scroll.test.tsx
import { act, renderHook } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { createDeferred, flush, type Deferred } from '../src/deferred';
import { useInfiniteScroll, type FetchPageFn, type Page } from '../src/ReactUiPatterns';

describe('useInfiniteScroll', () => {
  it('겹친 호출은 한 번만 요청하고 다음 요청은 새 커서를 쓴다', async () => {
    const calls: { cursor: string | null; response: Deferred<Page<string>> }[] = [];
    const fetchFn: FetchPageFn<string> = (cursor) => {
      const response = createDeferred<Page<string>>();
      calls.push({ cursor, response });
      return response.promise;
    };
    const { result } = renderHook(() => useInfiniteScroll(fetchFn));

    await act(async () => {
      void result.current.loadNextPage();
      void result.current.loadNextPage();
    });
    expect(calls).toHaveLength(1);

    await act(async () => {
      calls[0]!.response.resolve({ items: ['a'], nextCursor: 'c1' });
      await flush();
      // act가 끝나기 전이므로 아직 다시 렌더링되지 않았다.
      void result.current.loadNextPage();
    });
    expect(calls[1]!.cursor).toBe('c1');
  });
});
```

### 4.3 낙관적 토글: 시퀀스, 항목별 큐, 확정값 롤백

> **한 줄 요약**: 쓰기는 취소하지 않고, 마지막 조작의 결과만 화면에 반영하며, 실패하면 서버가 확인한 값으로 되돌린다.

`handleToggle`은 서버 쓰기 요청을 함부로 `abort()`하지 않는다. 항목마다 세 가지를 기억한다.

- `pendingSeqRef`: 항목별 마지막 조작의 번호. 응답이 왔을 때 자기 번호가 마지막일 때만 화면을 바꾼다.
- `confirmedRef`: 서버가 마지막으로 성공 응답으로 확인한 값. 롤백은 직전 화면 값이 아니라 이 값으로 한다.
- 항목별 쓰기 큐(2.2절): 같은 항목의 저장은 순서대로, 다른 항목의 저장은 동시에 진행한다. 앞 요청이 끝나기 전에 뒤 요청의 실패가 먼저 처리되어 롤백 값이 틀어지는 일을 막는다.

서버에는 "뒤집기"가 아니라 원하는 값(`nextDone`)을 보낸다. 같은 요청이 두 번 처리돼도 결과가 같다.

```tsx
// src/TodoApp.tsx
import { useRef, useState } from 'react';
import { createWriteQueue, type Enqueue } from './write-queue';

export interface Todo {
  id: number;
  title: string;
  done: boolean;
}

export async function updateTodoApi(id: number, done: boolean): Promise<Todo> {
  const res = await fetch(`/api/todos/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ done }),
  });
  if (!res.ok) throw new Error(`저장에 실패했습니다 (${res.status})`);
  return (await res.json()) as Todo;
}

interface Props {
  initialTodos: Todo[];
  update?: (id: number, done: boolean) => Promise<Todo>;
}

// initialTodos와 update는 처음 값만 쓴다. 다른 목록으로 바꾸려면 key를 바꿔 새로 마운트한다.
export function TodoApp({ initialTodos, update = updateTodoApi }: Props) {
  const [todos, setTodos] = useState(initialTodos);
  const [error, setError] = useState<string | null>(null);
  const globalSeqRef = useRef(0);
  const pendingSeqRef = useRef(new Map<number, number>());
  const confirmedRef = useRef(new Map(initialTodos.map((t) => [t.id, t.done] as const)));
  const queuesRef = useRef(new Map<number, Enqueue>());

  function queueFor(id: number): Enqueue {
    let queue = queuesRef.current.get(id);
    if (!queue) {
      queue = createWriteQueue();
      queuesRef.current.set(id, queue);
    }
    return queue;
  }

  const handleToggle = async (todo: Todo) => {
    const nextDone = !todo.done;
    setError(null);

    const currentSeq = ++globalSeqRef.current;
    pendingSeqRef.current.set(todo.id, currentSeq);

    setTodos((prev) => prev.map((t) => (t.id === todo.id ? { ...t, done: nextDone } : t)));

    try {
      const updated = await queueFor(todo.id)(() => update(todo.id, nextDone));
      // 마지막 조작이 아니어도 서버가 확인한 값은 기록한다.
      confirmedRef.current.set(updated.id, updated.done);
      if (pendingSeqRef.current.get(todo.id) === currentSeq) {
        setTodos((prev) =>
          prev.map((t) => (t.id === updated.id ? { ...t, done: updated.done } : t)),
        );
      }
    } catch {
      if (pendingSeqRef.current.get(todo.id) === currentSeq) {
        const confirmed = confirmedRef.current.get(todo.id) ?? todo.done;
        setTodos((prev) => prev.map((t) => (t.id === todo.id ? { ...t, done: confirmed } : t)));
        setError(`"${todo.title}"을(를) 저장하지 못했습니다. 다시 시도해 주세요.`);
      }
    } finally {
      if (pendingSeqRef.current.get(todo.id) === currentSeq) {
        pendingSeqRef.current.delete(todo.id);
      }
    }
  };

  return (
    <div>
      <ul>
        {todos.map((todo) => (
          <li key={todo.id}>
            <label>
              <input type="checkbox" checked={todo.done} onChange={() => void handleToggle(todo)} />
              {todo.title}
            </label>
          </li>
        ))}
      </ul>
      {error !== null && <p role="alert">{error}</p>}
    </div>
  );
}
```

**추적**: `발주`(`done: false`)를 두 번 누른다. 첫 저장은 성공하고 둘째 저장은 실패한다.

| 순서 | 일어나는 일 | 화면 | `confirmed` |
| :--- | :--- | :--- | :--- |
| 1 | 첫 클릭. `true` 저장 시작 | `true` | `false` |
| 2 | 둘째 클릭. `false` 저장은 큐에서 대기 | `false` | `false` |
| 3 | 첫 저장 성공. 마지막 조작이 아니므로 화면은 그대로 | `false` | `true` |
| 4 | 둘째 저장 시작 후 실패. 마지막 조작이므로 롤백 | `true`와 오류 표시 | `true` |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `pendingSeqRef` 대조 | 앞 요청의 결과가 사용자의 마지막 선택을 화면에서 덮는다 |
| `confirmedRef` | 직전 화면 값으로 되돌리게 되어, 서버에 저장된 적 없는 값이 화면에 남는다 |
| 항목별 쓰기 큐 | 뒤 요청의 실패가 앞 요청의 성공보다 먼저 처리되어 롤백 값이 틀어지고, 서버가 요청을 뒤바꿔 처리할 수도 있다 |
| 원하는 값 전송 | 같은 요청이 두 번 처리되면 토글이 되돌아간다 |

```tsx
// 잘못된 코드: 직전 화면 값은 서버가 확인한 값이 아닐 수 있다.
const originalDone = todo.done;
setTodos((prev) => prev.map((t) => (t.id === todo.id ? { ...t, done: !originalDone } : t)));
try {
  await updateTodoApi(todo.id, !originalDone);
} catch {
  setTodos((prev) => prev.map((t) => (t.id === todo.id ? { ...t, done: originalDone } : t)));
}
```

두 번 누른 뒤 두 저장이 모두 실패하고 응답이 보낸 순서로 온다고 하자. 둘째 클릭의 `originalDone`은 첫 클릭으로 바뀐 화면 값 `true`다. 마지막 `catch`는 `true`로 되돌리지만 서버 값은 `false`다. 화면이 서버와 달라진다.

한계도 있다. 서버가 저장한 뒤 응답만 유실되면 `confirmedRef`가 서버와 다를 수 있다. 정확성이 중요하면 실패 후 서버 값을 다시 읽는다. 응답이 영영 오지 않으면 항목의 큐가 멈추므로 `update`에 제한 시간을 둔다.

```tsx
// test/todo-app.test.tsx
import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { createDeferred, type Deferred } from '../src/deferred';
import { TodoApp, type Todo } from '../src/TodoApp';

describe('TodoApp', () => {
  it('연타 후 마지막 저장이 실패하면 앞에서 확정한 값으로 되돌린다', async () => {
    const saves: { done: boolean; response: Deferred<Todo> }[] = [];
    const update = (_id: number, done: boolean) => {
      const response = createDeferred<Todo>();
      saves.push({ done, response });
      return response.promise;
    };
    render(<TodoApp initialTodos={[{ id: 1, title: '발주', done: false }]} update={update} />);
    const box = screen.getByRole('checkbox') as HTMLInputElement;
    const user = userEvent.setup();

    await user.click(box);
    await user.click(box);
    // 같은 항목의 저장은 직렬화되므로 첫 저장이 끝나기 전에는 하나뿐이다.
    await waitFor(() => expect(saves).toHaveLength(1));

    await act(async () => saves[0]!.response.resolve({ id: 1, title: '발주', done: true }));
    await waitFor(() => expect(saves).toHaveLength(2));
    expect(saves.map((s) => s.done)).toEqual([true, false]);

    await act(async () => saves[1]!.response.reject(new Error('offline')));
    expect(box.checked).toBe(true);
    expect(await screen.findByRole('alert')).toBeTruthy();
  });
});
```

<details>
<summary><strong>확인 문제 (4장)</strong></summary>

1. `SearchBox`에서 `"react"`를 치고 100ms가 지난 시점에 `isCurrent`를 빼면 화면에 무엇이 보이는가? 아직 디바운스 300ms가 끝나지 않았고, 이전 `"r"` 검색의 빈 결과 `{ status: "success", q: "r", items: [] }`가 남아 있다.
   - **답**: 입력창은 `"react"`인데 `"r"`의 "결과가 없습니다"가 보인다. 디바운스가 끝나 `"react"` 요청이 시작되고 상태가 `loading`으로 바뀔 때까지 약 200ms 동안 보인다. `state.q === current` 조건이 이를 막는다.
2. `useInfiniteScroll`에서 `isLoadingRef`를 빼고 `if (isLoading || !hasMore) return;`만 검사하면 어떤 결함이 생기는가?
   - **답**: `IntersectionObserver` 콜백이 한 렌더링 사이클 안에 두 번 실행되면 `isLoading`이 아직 `false`로 읽힌다. 같은 커서로 페이지 요청이 두 번 나가고, 목록에 같은 게시물이 중복으로 붙어 React의 중복 `key` 경고가 날 수 있다.

</details>

<a id="ch5-extension-bridge-ttl-write-queue"></a>
## 5장. 브라우저 확장 브릿지의 차등 TTL과 쓰기 큐

외부 페이지 HTML에서 데이터를 꺼내고 `browser.storage.local`처럼 트랜잭션이 없는 비동기 키-값 저장소를 다루는 환경에서는 두 가지가 필요하다. 하나는 응답 판별 유니온에 따른 차등 TTL과 비캐시다. 다른 하나는 2.2절의 쓰기 큐로 만든 직렬 쓰기다.

### 5.1 요약 캐시: 세 가지 결과 구분과 차등 TTL

> **한 줄 요약**: "없음"과 "읽지 못함"을 타입으로 나누고, 읽지 못한 결과는 캐시하지 않는다.

외부 HTML에서 데이터를 꺼내면 페이지 구조가 예고 없이 바뀔 수 있다. 판별 유니온은 `kind` 같은 공통 필드로 경우를 구분하는 타입이다.

| 결과 | 의미 | 캐시 |
| :--- | :--- | :--- |
| `found` | 병원을 찾음 | 24시간(`SUMMARY_HIT_TTL_MS`) |
| `not_found` | 목록은 정상이고 해당 병원이 없음 | 30분(`SUMMARY_MISS_TTL_MS`) |
| `parse_error` | 페이지를 해석하지 못함 | 하지 않음 |

시간은 예시 값이다. 데이터가 바뀌는 속도와 원본 서버의 부담을 보고 정한다.

아래는 이 장 전체를 이루는 `src/extension-bridge.ts`다. 읽기 쉽도록 5.1절과 5.2절의 설명에서 나누어 다루지만 파일은 하나다.

```ts
// src/extension-bridge.ts
import { createWriteQueue } from './write-queue';

export interface AsyncStore {
  get<T>(key: string): Promise<T | undefined>;
  set<T>(key: string, value: T): Promise<void>;
}

export interface HospitalSummary {
  name: string;
  rating: number;
  reviewCount: number;
}

export interface RecentHospital {
  id: string;
  viewedAt: number;
  clicked: boolean;
}

interface CacheEntry {
  key: string;
  fetchedAt: number;
  summary: HospitalSummary | null;
}

export type CacheLookup = { hit: boolean; summary: HospitalSummary | null };
export type FetchSummaryResponse = { ok: boolean; summary: HospitalSummary | null };

export type ParseResult =
  | { kind: 'found'; summary: HospitalSummary }
  | { kind: 'not_found' }
  | { kind: 'parse_error' };

export const SUMMARY_HIT_TTL_MS = 24 * 60 * 60 * 1000;
export const SUMMARY_MISS_TTL_MS = 30 * 60 * 1000;
export const SUMMARY_CACHE_KEY = 'summary-cache';
export const RECENT_HOSPITALS_KEY = 'recent-hospitals';
export const MAX_SUMMARY_CACHE = 100;
export const MAX_RECENT_HOSPITALS = 20;

function normalize(text: string): string {
  return text.normalize('NFC').trim().replace(/\s+/g, ' ').toLowerCase();
}

// 문자열을 구분자로 이으면 서로 다른 입력이 같은 키가 될 수 있으므로 배열을 직렬화한다.
export function buildHospitalKey(name: string, regionHint: string): string {
  return JSON.stringify([normalize(name), normalize(regionHint)]);
}

export function buildSearchUrl(name: string, regionHint: string): string {
  return `https://hospital-search.example/search?q=${encodeURIComponent(`${regionHint} ${name}`)}`;
}

function isSummary(value: unknown): value is HospitalSummary {
  if (typeof value !== 'object' || value === null) return false;
  const { name, rating, reviewCount } = value as Partial<HospitalSummary>;
  return (
    typeof name === 'string' &&
    typeof rating === 'number' &&
    rating >= 0 &&
    rating <= 5 &&
    typeof reviewCount === 'number' &&
    Number.isInteger(reviewCount) &&
    reviewCount >= 0
  );
}

const NEXT_DATA = /<script id="__NEXT_DATA__" type="application\/json">([\s\S]*?)<\/script>/;

// regionHint는 검색 URL에 이미 반영되어 있어 여기서는 쓰지 않는다.
export function parseSearchResult(html: string, name: string, _regionHint: string): ParseResult {
  const json = NEXT_DATA.exec(html)?.[1];
  if (json === undefined) return { kind: 'parse_error' };

  let data: unknown;
  try {
    data = JSON.parse(json);
  } catch {
    return { kind: 'parse_error' };
  }
  const hospitals = (data as { props?: { hospitals?: unknown } } | null)?.props?.hospitals;
  // 형식이 어긋난 항목이 하나라도 있으면 "없음"이라고 단정하지 않는다.
  if (!Array.isArray(hospitals) || !hospitals.every(isSummary)) return { kind: 'parse_error' };

  const match = hospitals.find((h) => normalize(h.name) === normalize(name));
  if (!match) return { kind: 'not_found' };
  return { kind: 'found', summary: { name: match.name, rating: match.rating, reviewCount: match.reviewCount } };
}

export class SummaryCache {
  // 읽고 통째로 쓰는 갱신이 서로의 항목을 지우지 않도록 저장은 한 줄로 세운다.
  private readonly enqueue = createWriteQueue();

  constructor(
    private readonly store: AsyncStore,
    private readonly now: () => number = Date.now,
  ) {}

  async lookup(name: string, regionHint: string): Promise<CacheLookup> {
    const key = buildHospitalKey(name, regionHint);
    const entries = (await this.store.get<CacheEntry[]>(SUMMARY_CACHE_KEY)) ?? [];
    const entry = entries.find((e) => e.key === key);
    if (!entry) return { hit: false, summary: null };
    const ttl = entry.summary !== null ? SUMMARY_HIT_TTL_MS : SUMMARY_MISS_TTL_MS;
    if (this.now() - entry.fetchedAt >= ttl) return { hit: false, summary: null };
    return { hit: true, summary: entry.summary };
  }

  save(name: string, regionHint: string, summary: HospitalSummary | null): Promise<void> {
    const key = buildHospitalKey(name, regionHint);
    return this.enqueue(async () => {
      const entries = (await this.store.get<CacheEntry[]>(SUMMARY_CACHE_KEY)) ?? [];
      const next = [
        { key, fetchedAt: this.now(), summary },
        ...entries.filter((e) => e.key !== key),
      ].slice(0, MAX_SUMMARY_CACHE);
      await this.store.set(SUMMARY_CACHE_KEY, next);
    });
  }
}

export interface SummaryFetcherDeps {
  cache: SummaryCache;
  // HTTP 상태가 성공이 아니면 null을 돌려주고, 제한 시간을 둔다.
  fetchHtml: (url: string) => Promise<string | null>;
}

export function createSummaryFetcher({ cache, fetchHtml }: SummaryFetcherDeps) {
  const inFlight = new Map<string, Promise<FetchSummaryResponse>>();

  return async function fetchSummary(
    name: string,
    regionHint: string,
  ): Promise<FetchSummaryResponse> {
    const cached = await cache.lookup(name, regionHint);
    if (cached.hit) return { ok: true, summary: cached.summary };

    const key = buildHospitalKey(name, regionHint);
    const running = inFlight.get(key);
    if (running) return running;

    const task = (async (): Promise<FetchSummaryResponse> => {
      // 아래에서 inFlight에 등록한 뒤에 작업을 시작한다. 동기 예외가 먼저 정리 코드를 실행하면
      // 이미 끝난 Promise가 맵에 영원히 남는다.
      await Promise.resolve();
      try {
        const html = await fetchHtml(buildSearchUrl(name, regionHint));
        if (html === null) return { ok: false, summary: null };
        const parsed = parseSearchResult(html, name, regionHint);
        if (parsed.kind === 'parse_error') return { ok: false, summary: null };
        const summary = parsed.kind === 'found' ? parsed.summary : null;
        await cache.save(name, regionHint, summary);
        return { ok: true, summary };
      } catch {
        return { ok: false, summary: null };
      } finally {
        inFlight.delete(key);
      }
    })();

    inFlight.set(key, task);
    return task;
  };
}
```

기준 시나리오에서 `'연세 치과'`를 조회했는데 HTML의 `__NEXT_DATA__` 구조가 깨져 `parseSearchResult`가 `{ kind: 'parse_error' }`를 돌려주면, `createSummaryFetcher`는 `cache.save`를 호출하지 않고 `{ ok: false, summary: null }`만 반환한다. 덕분에 다음 조회에서 곧바로 다시 요청해 복구할 수 있다.

실제로 검색 목록에는 도달했지만 일치 항목이 없는 `{ kind: 'not_found' }`는 `summary: null`로 30분(`SUMMARY_MISS_TTL_MS`)만 짧게 부정 캐시한다. 불필요한 반복 요청을 막는다. 정상 결과(`found`)는 24시간(`SUMMARY_HIT_TTL_MS`) 유지한다.

가져온 문자열은 React의 중괄호로 출력하면 텍스트로 처리된다. `dangerouslySetInnerHTML`에는 넣지 않는다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `parse_error` 분리 | 파서 장애가 30분 동안 "없음"으로 보인다 |
| 부정 캐시 | 없는 병원을 조회할 때마다 외부 요청이 나간다 |
| 짧은 부정 TTL | 새로 생긴 병원이 오래 "없음"으로 남는다 |
| `inFlight` 병합 | 같은 병원의 겹친 조회가 요청을 여러 번 보낸다 |
| `await Promise.resolve()` | `fetchHtml`이 동기 예외를 던지면 끝난 결과가 `inFlight`에 남아 이후 조회가 같은 결과만 받는다 |
| 저장을 쓰기 큐로 | 서로 다른 병원을 동시에 저장하면 한쪽 항목이 지워진다 |
| 형식 검사(`isSummary`) | 구조가 어긋난 항목이 있는데도 "없음"으로 저장된다 |

```ts
// 잘못된 코드: 읽지 못한 결과까지 "없음"으로 저장한다.
const parsed = parseSearchResult(html, name, regionHint);
await cache.save(name, regionHint, parsed.kind === 'found' ? parsed.summary : null);
```

### 5.2 최근 본 병원 기록: Promise 체인 쓰기 큐

> **한 줄 요약**: 읽고 쓰는 작업을 한 줄로 세우고, 앞 작업의 실패가 다음 작업을 막지 않게 한다.

`browser.storage.local`의 `get`과 `set`은 각자 한 틱 이상 양보한다. `Promise.all`로 A, B, C 세 건을 동시에 기록하면 세 작업 모두 빈 배열 `[]`을 읽고, 마지막에 `set`을 끝낸 한 건만 남는다. 아래 코드는 이 파일의 나머지 부분이며 `src/extension-bridge.ts`에 이어서 붙인다.

```ts
// src/extension-bridge.ts (계속)
export async function recordViewUnsafe(
  store: AsyncStore,
  name: string,
  regionHint: string,
  now: number,
): Promise<void> {
  const id = buildHospitalKey(name, regionHint);
  const list = (await store.get<RecentHospital[]>(RECENT_HOSPITALS_KEY)) ?? [];
  const clicked = list.find((h) => h.id === id)?.clicked ?? false;
  const next = [{ id, viewedAt: now, clicked }, ...list.filter((h) => h.id !== id)].slice(
    0,
    MAX_RECENT_HOSPITALS,
  );
  await store.set(RECENT_HOSPITALS_KEY, next);
}

export function createHistoryStore(store: AsyncStore, now: () => number = Date.now) {
  const enqueue = createWriteQueue();
  return {
    recordView: (name: string, regionHint: string) =>
      enqueue(() => recordViewUnsafe(store, name, regionHint, now())),
    markClicked(name: string, regionHint: string) {
      return enqueue(async () => {
        const id = buildHospitalKey(name, regionHint);
        const list = (await store.get<RecentHospital[]>(RECENT_HOSPITALS_KEY)) ?? [];
        await store.set(
          RECENT_HOSPITALS_KEY,
          list.map((h) => (h.id === id ? { ...h, clicked: true } : h)),
        );
      });
    },
    async list(): Promise<RecentHospital[]> {
      return (await store.get<RecentHospital[]>(RECENT_HOSPITALS_KEY)) ?? [];
    },
  };
}
```

`createWriteQueue`는 모든 읽고-쓰기 작업을 한 줄로 세운다. 직전 작업이 `quota` 초과 같은 이유로 실패해도 호출자(`run`)에게만 예외를 던지고, 큐의 꼬리(`tail`)는 정상 상태로 되돌려 후속 작업이 계속 실행된다.

이 큐는 객체 하나 안에서만 순서를 지킨다. 같은 저장소 키를 쓰는 객체나 실행 환경이 여러 개면 한곳에서만 쓰게 만든다. 확장 프로그램이라면 다른 화면은 백그라운드에 메시지를 보내고 백그라운드만 저장하는 방식이 있다.

**추적**: 빈 기록에 `A`, `B`, `C`를 동시에 추가한다.

| 방식 | 각 작업이 읽는 값 | 결과 |
| :--- | :--- | :--- |
| 큐 없음(`recordViewUnsafe` 직접 호출) | 셋 다 빈 배열 | 마지막에 쓴 한 건만 남는다 |
| 큐 있음(`createHistoryStore`) | 빈 배열, `[A]`, `[B, A]` | 세 건이 남는다 |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 쓰기 큐 | 동시 저장이 서로의 항목을 지운다 |
| `tail = run.catch(() => undefined)` | 한 번 실패한 뒤 이후 모든 작업이 실행되지 않는다 |
| 읽기와 쓰기를 한 작업으로 묶음 | 그 사이에 다른 갱신이 끼어들어 옛 목록을 덮어쓴다 |

### 5.3 테스트

```ts
// test/memory-store.ts
import { flush } from '../src/deferred';
import type { AsyncStore } from '../src/extension-bridge';

// get과 set이 한 틱 이상 양보하는 비동기 저장소를 흉내 낸다.
export function memoryStore(): AsyncStore {
  const data = new Map<string, unknown>();
  return {
    async get<T>(key: string): Promise<T | undefined> {
      await flush();
      return structuredClone(data.get(key)) as T | undefined;
    },
    async set<T>(key: string, value: T): Promise<void> {
      await flush();
      data.set(key, structuredClone(value));
    },
  };
}
```

```ts
// test/extension-bridge.test.ts
import { describe, expect, it } from 'vitest';
import {
  createHistoryStore,
  createSummaryFetcher,
  SUMMARY_MISS_TTL_MS,
  SummaryCache,
} from '../src/extension-bridge';
import { createWriteQueue } from '../src/write-queue';
import { memoryStore } from './memory-store';

const page = (hospitals: unknown[]) =>
  `<script id="__NEXT_DATA__" type="application/json">${JSON.stringify({ props: { hospitals } })}</script>`;

describe('createSummaryFetcher', () => {
  it('parse_error는 저장하지 않아 다음 조회에서 복구된다', async () => {
    const summary = { name: '연세 치과', rating: 4.5, reviewCount: 12 };
    const pages = ['<html>changed</html>', page([summary])];
    const fetchSummary = createSummaryFetcher({
      cache: new SummaryCache(memoryStore(), () => 1_000),
      fetchHtml: async () => pages.shift() ?? null,
    });

    await expect(fetchSummary('연세 치과', '신촌')).resolves.toEqual({ ok: false, summary: null });
    await expect(fetchSummary('연세 치과', '신촌')).resolves.toEqual({ ok: true, summary });
  });

  it('not_found는 30분 동안만 부정 캐시한다', async () => {
    let now = 1_000;
    let fetchCount = 0;
    const fetchSummary = createSummaryFetcher({
      cache: new SummaryCache(memoryStore(), () => now),
      fetchHtml: async () => {
        fetchCount += 1;
        return page([]);
      },
    });

    await fetchSummary('연세 치과', '신촌');
    await fetchSummary('연세 치과', '신촌');
    expect(fetchCount).toBe(1);

    now += SUMMARY_MISS_TTL_MS;
    await fetchSummary('연세 치과', '신촌');
    expect(fetchCount).toBe(2);
  });

  it('fetchHtml이 동기 예외를 던져도 다음 조회가 가능하다', async () => {
    let broken = true;
    const fetchSummary = createSummaryFetcher({
      cache: new SummaryCache(memoryStore(), () => 1_000),
      fetchHtml: (): Promise<string | null> => {
        if (broken) throw new Error('sync boom');
        return Promise.resolve(page([{ name: '연세 치과', rating: 4, reviewCount: 3 }]));
      },
    });

    await expect(fetchSummary('연세 치과', '신촌')).resolves.toEqual({ ok: false, summary: null });
    broken = false;
    await expect(fetchSummary('연세 치과', '신촌')).resolves.toMatchObject({ ok: true });
  });
});

describe('createHistoryStore', () => {
  it('동시에 추가한 기록을 모두 남긴다', async () => {
    const history = createHistoryStore(memoryStore(), () => 1_000);
    await Promise.all(
      ['연세 치과', '서울 치과', '한빛 치과'].map((name) => history.recordView(name, '신촌')),
    );

    expect(await history.list()).toHaveLength(3);
  });
});

describe('createWriteQueue', () => {
  it('앞 작업이 실패해도 다음 작업은 실행한다', async () => {
    const enqueue = createWriteQueue();
    const first = enqueue(async () => {
      throw new Error('quota');
    });
    const second = enqueue(async () => 'saved');

    await expect(first).rejects.toThrow('quota');
    await expect(second).resolves.toBe('saved');
  });
});
```

<details>
<summary><strong>확인 문제 (5장)</strong></summary>

1. `createWriteQueue`에서 `tail = run.catch(() => undefined);`를 `tail = run;`으로 바꾸면 어떻게 되는가?
   - **답**: 첫 작업이 거절되면 `tail`도 거절 상태가 된다. 다음 `tail.then(() => task())`는 거절 처리기가 없으므로 `task`를 호출하지 않고 같은 오류로 거절한다. 그 결과가 다시 `tail`이 되므로 이후 모든 작업이 실행되지 않고 큐가 영구히 멈춘다. `run.catch(() => undefined)`로 꼬리를 항상 성공 상태로 두면 호출자는 원래 오류를 받으면서 큐는 계속 돈다.

</details>

<a id="ch6-environment-variations"></a>
## 6장. 환경별 변주

> **한 줄 요약**: 같은 질문, 곧 "늦게 도착했거나 겹친 응답을 그대로 반영해도 되는가"에 환경마다 다른 답을 쓴다.

1장의 네 가지 방어선은 같은 원형(2.1절)에서 나왔지만, 쓰이는 환경에 따라 모양이 달라진다. 아래 표는 이 문서의 코드를 환경별로 나란히 비교한다.

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| 인증 클라이언트(동시 `401`) | 대기자를 세지 않고 갱신 `Promise` 하나를 공유한다. 갱신이 끝난 뒤의 늦은 `401`은 토큰 비교로 처리하고, 재시도는 1회로 막는다 | 갱신은 서버의 리프레시 토큰을 소모하는 부수 효과가 있어 두 번 보내면 안 된다. 호출자가 취소해도 다른 호출자의 갱신은 계속되어야 한다 |
| SWR 캐시(같은 키의 응답이 시간차로 도착) | 키별 세대 번호로 기록 자격을 정하고, `waiterCount`로 취소를 센다. 무효화 전에 기다리던 호출자는 옛 응답을 받되 캐시에는 쓰지 않는다 | 결과는 여러 화면이 함께 쓰는 공유 상태다. 한 화면의 취소나 무효화가 다른 화면을 해치면 안 된다 |
| React 읽기(자동완성) | 정리 함수에서 요청을 취소하고, 결과에 담은 검색어와 현재 입력을 비교한다 | 읽기는 버려도 서버 상태가 변하지 않는다. 늦은 응답을 버리는 것이 가장 단순하고 안전하다 |
| React 쓰기(낙관적 토글) | 취소하지 않는다. 항목별 큐로 순서를 지키고, 시퀀스로 마지막 조작만 반영하고, 확정값으로 롤백한다 | 서버는 취소 신호를 받아도 이미 처리했을 수 있다. 화면 값은 서버가 확인한 값에서 벗어나면 안 된다 |
| 확장 저장소(트랜잭션 없는 `get`/`set`) | 모든 읽고-쓰기를 쓰기 큐로 직렬화하고, 읽지 못한 결과(`parse_error`)는 캐시하지 않는다 | 저장소가 갱신을 원자적으로 처리해 주지 않는다. 일시 장애를 저장하면 복구 뒤에도 TTL 동안 틀린 값이 남는다 |

아래 테스트는 같은 상황인 "늦게 도착한 응답"을 세 환경에서 재현한다. 환경마다 같은 입력의 결과가 다른 이유를 확인할 수 있다.

```ts
// test/environment-variation.test.ts
import { describe, expect, it } from 'vitest';
import { createDeferred, flush } from '../src/deferred';
import {
  RECENT_HOSPITALS_KEY,
  recordViewUnsafe,
  type RecentHospital,
} from '../src/extension-bridge';
import { AuthHttpClient, SwrQueryStore, type HttpResponse } from '../src/spa-client';
import { memoryStore } from './memory-store';

describe('늦게 도착한 응답은 환경마다 다르게 처리된다', () => {
  it('인증: 갱신이 끝난 뒤 늦게 도착한 401은 갱신 없이 새 토큰으로 재시도한다', async () => {
    let refreshCount = 0;
    const lateFirstAttempt = createDeferred<HttpResponse>();
    const client = new AuthHttpClient({
      initialAccessToken: 'tok-expired',
      refreshToken: async () => {
        refreshCount += 1;
        return 'tok-fresh-v2';
      },
      transport: async (req) => {
        if (req.headers?.Authorization === 'Bearer tok-fresh-v2') {
          return { status: 200, data: null };
        }
        // '/late'의 첫 시도는 응답이 늦게 도착한다.
        if (req.path === '/late') return lateFirstAttempt.promise;
        return { status: 401, data: null };
      },
    });

    const late = client.request({ path: '/late' });
    await client.request({ path: '/api/items/0' });
    expect(refreshCount).toBe(1);

    lateFirstAttempt.resolve({ status: 401, data: null });
    await expect(late).resolves.toMatchObject({ status: 200 });
    expect(refreshCount).toBe(1);
  });

  it('SWR: 무효화 전에 기다리던 호출자는 옛 응답을 받지만 캐시에는 남지 않는다', async () => {
    const store = new SwrQueryStore();
    const slow = createDeferred<string>();
    const base = { key: 'orders:detail:42', freshMs: 1_000, staleMs: 5_000, tags: ['orders'] };

    const waiting = store.query({ ...base, fetcher: () => slow.promise });
    await flush();
    expect(store.invalidateTag('orders')).toBe(1);

    slow.resolve('state-v2-stale-bg');
    await expect(waiting).resolves.toBe('state-v2-stale-bg');
    expect(store.peek(base.key)).toBeUndefined();
  });

  it('저장소: 큐 없이 동시에 기록하면 한 건만 남는다', async () => {
    const store = memoryStore();
    await Promise.all(
      ['연세 치과', '서울 치과', '한빛 치과'].map((name) =>
        recordViewUnsafe(store, name, '신촌', 1_000),
      ),
    );

    const list = await store.get<RecentHospital[]>(RECENT_HOSPITALS_KEY);
    expect(list).toHaveLength(1);
  });
});
```

<details>
<summary><strong>확인 문제 (6장)</strong></summary>

1. 인증 클라이언트는 취소한 호출자가 있어도 갱신을 끊지 않지만, SWR 캐시는 마지막 대기자가 취소하면 요청을 끊는다. 이유는 무엇인가?
   - **답**: 갱신은 서버의 리프레시 토큰을 소모하므로 한 번 시작하면 끝까지 가야 하고 결과는 모든 요청이 공유한다. 읽기 요청은 아무도 결과를 기다리지 않으면 계속할 이유가 없고 버려도 서버 상태가 변하지 않는다.
2. 토글 쓰기는 읽기처럼 `AbortController`로 취소하지 않는 이유는 무엇인가?
   - **답**: 취소 신호는 클라이언트가 응답을 기다리기를 포기하게 할 뿐 서버의 처리를 되돌리지 않는다. 그래서 순서를 직렬화하고 서버가 확인한 값을 따로 기억한다.

</details>

<a id="ch7-capstone-practice"></a>
## 7장. 종합 실습

### 7.1 요구사항

단일 호출 공유, 무효화 세대 방어, 참조 카운트 취소를 갖춘 경량 캐시 `GenerationSafeSwrCache`를 구현한다. TTL은 없다. 합격 조건은 다음과 같다.

1. 동일 키에 대해 2개 이상의 `query`가 동시에 들어오면 `fetcher`는 한 번만 실행되고 결과를 공유한다.
2. `invalidateTag(tag)`를 호출한 뒤 진행 중이던 이전 세대 `fetcher`가 끝나더라도 캐시에 쓰지 않고 폐기한다.
3. 두 호출자 A와 B가 같은 진행 중 요청을 공유할 때 A의 `signal`만 중단되면 내부 `signal`은 중단되지 않고 B가 정상 응답을 받는다. B까지 모두 중단되어 `waiterCount === 0`이 될 때만 내부 `AbortController.abort()`를 호출한다.
4. `fetcher`가 동기 예외를 던져도 다음 조회가 가능하다.

### 7.2 TODO 골격

```ts
// src/GenerationSafeSwrCache.ts
export interface MiniQueryOptions<T> {
  key: string;
  tags: readonly string[];
  signal?: AbortSignal;
  fetcher: (signal: AbortSignal) => Promise<T>;
}

interface MiniFlight<T> {
  generation: number;
  tags: Set<string>;
  waiterCount: number;
  controller: AbortController;
  promise: Promise<T>;
}

export class GenerationSafeSwrCache {
  private cache = new Map<string, { value: unknown; tags: Set<string> }>();
  private generations = new Map<string, number>();
  private inFlight = new Map<string, MiniFlight<unknown>>();

  peek<T>(key: string): T | undefined {
    return this.cache.get(key)?.value as T | undefined;
  }

  invalidateTag(tag: string): number {
    throw new Error(`TODO: ${tag} 태그의 cache와 inFlight를 지우고 세대 번호를 올린다`);
  }

  async query<T>(options: MiniQueryOptions<T>): Promise<T> {
    throw new Error(`TODO: ${options.key} 조회: 캐시 히트, 요청 병합, 세대 검사, waiterCount 취소`);
  }
}
```

```ts
// test/generation-safe-swr-cache.test.ts
import { describe, expect, it } from 'vitest';
import { createDeferred, flush } from '../src/deferred';
import { GenerationSafeSwrCache } from '../src/GenerationSafeSwrCache';

describe('GenerationSafeSwrCache', () => {
  it('요청을 공유하고 무효화 뒤의 응답은 캐시에 쓰지 않는다', async () => {
    const cache = new GenerationSafeSwrCache();
    const gate = createDeferred<string>();
    let calls = 0;
    const options = {
      key: 'k',
      tags: ['t'],
      fetcher: () => {
        calls += 1;
        return gate.promise;
      },
    };
    const both = Promise.all([cache.query(options), cache.query(options)]);
    await flush();
    expect(cache.invalidateTag('t')).toBe(1);
    gate.resolve('old');

    await expect(both).resolves.toEqual(['old', 'old']);
    expect(calls).toBe(1);
    expect(cache.peek('k')).toBeUndefined();
  });

  it('모두 취소했을 때만 내부 요청을 끊고 새 조회를 허용한다', async () => {
    const cache = new GenerationSafeSwrCache();
    const signals: AbortSignal[] = [];
    const fetcher = (signal: AbortSignal) => {
      signals.push(signal);
      return createDeferred<string>().promise;
    };
    const a = new AbortController();
    const b = new AbortController();
    const first = cache.query({ key: 'k', tags: [], fetcher, signal: a.signal });
    const second = cache.query({ key: 'k', tags: [], fetcher, signal: b.signal });
    await flush();

    a.abort();
    await expect(first).rejects.toMatchObject({ name: 'AbortError' });
    expect(signals[0]!.aborted).toBe(false);
    b.abort();
    await expect(second).rejects.toMatchObject({ name: 'AbortError' });
    expect(signals[0]!.aborted).toBe(true);

    await expect(
      cache.query({ key: 'k', tags: [], fetcher: async () => 'new' }),
    ).resolves.toBe('new');
  });

  it('fetcher가 동기 예외를 던져도 다음 조회가 가능하다', async () => {
    const cache = new GenerationSafeSwrCache();
    const broken = (): Promise<string> => {
      throw new Error('boom');
    };

    await expect(cache.query({ key: 'k', tags: [], fetcher: broken })).rejects.toThrow('boom');
    await expect(
      cache.query({ key: 'k', tags: [], fetcher: async () => 'ok' }),
    ).resolves.toBe('ok');
  });
});
```

<details>
<summary><strong>모범 답안</strong></summary>

골격 파일의 `GenerationSafeSwrCache` 클래스를 아래로 바꾼다. 타입 선언(`MiniQueryOptions`, `MiniFlight`)은 그대로 둔다.

```ts
// src/GenerationSafeSwrCache.ts
export class GenerationSafeSwrCache {
  private cache = new Map<string, { value: unknown; tags: Set<string> }>();
  private generations = new Map<string, number>();
  private inFlight = new Map<string, MiniFlight<unknown>>();

  peek<T>(key: string): T | undefined {
    return this.cache.get(key)?.value as T | undefined;
  }

  invalidateTag(tag: string): number {
    const affected = new Set<string>();
    for (const [key, entry] of this.cache.entries()) {
      if (entry.tags.has(tag)) affected.add(key);
    }
    for (const [key, flight] of this.inFlight.entries()) {
      if (flight.tags.has(tag)) affected.add(key);
    }
    for (const key of affected) {
      this.cache.delete(key);
      this.inFlight.delete(key);
      this.generations.set(key, (this.generations.get(key) ?? 0) + 1);
    }
    return affected.size;
  }

  async query<T>(options: MiniQueryOptions<T>): Promise<T> {
    if (options.signal?.aborted) {
      throw options.signal.reason ?? new DOMException('Aborted', 'AbortError');
    }
    const cached = this.cache.get(options.key);
    if (cached !== undefined) {
      return cached.value as T;
    }

    const generation = this.generations.get(options.key) ?? 0;
    let flight = this.inFlight.get(options.key) as MiniFlight<T> | undefined;

    if (!flight || flight.generation !== generation) {
      const controller = new AbortController();
      const tags = new Set(options.tags);
      const created: MiniFlight<T> = {
        generation,
        tags,
        waiterCount: 0,
        controller,
        promise: Promise.resolve(undefined as T),
      };
      created.promise = (async () => {
        // 아래에서 inFlight에 등록한 뒤에 fetcher를 시작한다.
        await Promise.resolve();
        try {
          const val = await options.fetcher(controller.signal);
          if ((this.generations.get(options.key) ?? 0) === generation) {
            this.cache.set(options.key, { value: val, tags: new Set(created.tags) });
          }
          return val;
        } finally {
          if (this.inFlight.get(options.key) === created) {
            this.inFlight.delete(options.key);
          }
        }
      })();
      created.promise.catch(() => {});
      this.inFlight.set(options.key, created as MiniFlight<unknown>);
      flight = created;
    } else {
      for (const t of options.tags) flight.tags.add(t);
    }

    const current = flight;
    current.waiterCount += 1;
    const signal = options.signal;
    if (!signal) {
      try {
        return await current.promise;
      } finally {
        current.waiterCount -= 1;
      }
    }

    return new Promise<T>((resolve, reject) => {
      let settled = false;
      const onAbort = () => {
        if (settled) return;
        settled = true;
        current.waiterCount -= 1;
        if (current.waiterCount <= 0) {
          // 끊기 전에 지워야 곧바로 다시 조회한 호출자가 중단된 요청에 합류하지 않는다.
          if (this.inFlight.get(options.key) === current) {
            this.inFlight.delete(options.key);
          }
          current.controller.abort(signal.reason);
        }
        reject(signal.reason ?? new DOMException('Aborted', 'AbortError'));
      };
      signal.addEventListener('abort', onAbort, { once: true });
      current.promise.then(
        (val) => {
          if (settled) return;
          settled = true;
          signal.removeEventListener('abort', onAbort);
          current.waiterCount -= 1;
          resolve(val);
        },
        (err) => {
          if (settled) return;
          settled = true;
          signal.removeEventListener('abort', onAbort);
          current.waiterCount -= 1;
          reject(err);
        },
      );
    });
  }
}
```

</details>

### 7.3 채점 기준

| 항목 | 확인할 것 |
| :--- | :--- |
| 미처리 거절 | `created.promise.catch(() => {})`로 모든 대기자가 취소된 뒤 `fetcher`가 실패해도 미처리 거절이 나지 않는가 |
| 무효화 범위 | `invalidateTag`가 `cache`와 `inFlight` 양쪽을 검사해 진행 중이던 세대까지 무효화하는가 |
| 참조 카운트 | `onAbort`에서 `waiterCount <= 0`을 검사해 공유 중인 다른 정상 호출자를 끊지 않는가 |
| 정리 | 요청을 끊을 때 `inFlight`에서도 함께 지우는가 |
| 공유 | `await` 전에 맵을 확인하고 등록하는가 |
| 동기 예외 | 동기 예외 뒤에 실패한 `Promise`가 맵에 남지 않는가 |

<a id="ch8-interview-followups"></a>
## 8장. 면접 꼬리질문

<details>
<summary><strong>Q1. AuthHttpClient에서 재시도 응답까지 401이 돌아왔을 때 왜 한 번 더 refresh를 시도하지 않고 그대로 401을 반환하나요?</strong></summary>

방금 새로 받은 토큰으로도 `401`이 왔다면 만료가 아니라 권한 부족, 계정 정지, 서버 설정 오류일 가능성이 큽니다. `while` 루프로 갱신을 반복하면 `401`과 갱신 요청만 끝없이 늘어납니다. 그래서 재시도는 한 번으로 못 박습니다.

</details>

<details>
<summary><strong>Q2. SwrQueryStore에서 invalidateTag를 호출하면 왜 cache뿐 아니라 inFlight 맵도 훑나요?</strong></summary>

첫 응답을 기다리는 키는 캐시에 없고 진행 중 요청에만 있습니다. 그 맵을 훑지 않으면 그 키의 세대가 오르지 않아, 무효화 전에 출발한 응답이 캐시에 쓰입니다. 옛 요청에 새 조회가 합류하는 것은 `generation` 비교로도 막지만, 맵에서 바로 지워 두면 두 세대의 요청이 섞이지 않습니다.

</details>

<details>
<summary><strong>Q3. 디바운스(300ms)를 걸었는데도 왜 AbortController가 또 필요한가요?</strong></summary>

디바운스는 요청의 출발을 늦출 뿐 이미 출발한 요청은 관리하지 않습니다. 300ms가 지나 첫 요청이 나간 뒤 다음 글자를 입력해 두 번째 요청이 나가면 두 요청이 동시에 경합합니다. 첫 요청이 더 느리면 순서가 뒤바뀌므로 취소와 현재 검색어 비교로 옛 결과를 막습니다.

</details>

<details>
<summary><strong>Q4. 실패한 응답이나 parse_error를 절대 캐시하지 말아야 하는 이유는 무엇인가요?</strong></summary>

"데이터 없음(`not_found`)"은 확인한 사실이라 짧게 부정 캐시할 가치가 있습니다. `parse_error`나 타임아웃은 알아내지 못한 상태입니다. 이를 저장하면 서버가 금방 복구돼도 TTL이 끝날 때까지 장애 화면이 남습니다.

</details>

<details>
<summary><strong>Q5. 쓰기 요청은 왜 읽기처럼 취소해서 해결하지 않나요?</strong></summary>

취소 신호는 클라이언트가 응답을 포기하게 할 뿐 서버의 처리를 되돌리지 않습니다. 그래서 항목별로 순서를 직렬화하고, 마지막 조작의 결과만 화면에 반영하고, 실패하면 서버가 확인한 값으로 되돌립니다. 여러 기기의 동시 수정까지 다루려면 서버의 버전 확인이 필요합니다.

</details>

<a id="ch9-quick-cheatsheet"></a>
## 9장. 선택 치트시트

| 상황 | 선택 | 위치 |
| :--- | :--- | :--- |
| 같은 작업이 겹침 | 진행 중 `Promise` 공유(Single-Flight) | 2.1 |
| 순서가 중요한 읽고-쓰기 | 쓰기 큐 `createWriteQueue` | 2.2 |
| 동시 `401` | `inFlightRefresh` 공유와 1회 재시도 | 3.1 |
| 갱신이 끝난 뒤 늦게 온 `401` | `accessToken !== staleToken` 비교 | 3.1 |
| 변경 후 캐시 무효화와 늦은 재검증 응답 | 태그 무효화와 세대 대조 | 3.2, 3.3 |
| 한 화면만 언마운트됨 | `waiterCount` 참조 카운트 취소 | 3.3 |
| 테스트가 방어선을 잡는지 확인 | 변이 게이트 | 3.4 |
| 검색어가 빠르게 바뀜 | 디바운스, 정리 함수의 취소, 현재 검색어 비교 | 4.1 |
| 한글 입력 중 `Enter` | `isComposing` 확인 | 4.1 |
| 스크롤 콜백이 겹침 | `isLoadingRef`와 `cursorRef` | 4.2 |
| 토글 연타와 저장 실패 | 항목별 큐, 시퀀스 대조, 확정값 롤백 | 4.3 |
| "없음"과 장애를 구분 | 판별 유니온과 차등 TTL | 5.1 |
| 비동기 저장소를 읽고 덮어씀 | 쓰기 큐 | 5.2 |
| 같은 질문을 환경마다 다르게 답함 | 환경별 변주 표 | 6장 |
| `fetcher`가 동기 예외를 던짐 | `await Promise.resolve()`로 등록 먼저 | 2.1, 3.3, 5.1 |
