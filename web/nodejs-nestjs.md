# Node.js / NestJS 백엔드 인터뷰·실무 가이드북

이 문서는 TypeScript 문법은 알지만 백엔드 경험이 없는 독자를 출발선으로, 프로세스·이벤트 루프(구획 1~2) → 비동기 I/O·스트림(구획 3) → V8 메모리(구획 4) → NestJS 실행 파이프라인(구획 5) → 보안·계층·트랜잭션·예외·테스트·운영(구획 6~11)을 장애 시나리오 중심으로 잇는 가이드북입니다.

## 이 문서의 사용법

- **선행·타 문서 경계:** TypeScript 기본 문법은 알지만 백엔드 경험이 없는 독자를 출발선으로 삼습니다. 구획 5.1의 IoC/DI·Module/Controller/Provider 설명은 이후 장(싱글턴 전제, `Scope.REQUEST` 전염, ALS)을 읽기 위한 최소 선행 개념이며, 프레임워크 입문 자체는 별도 NestJS 공식 문서를 우선 참조하십시오. 또한 V8 GC 임계값, cgroup 기반 힙 기본값, `AsyncContextFrame`(Node 24 계열), `undici` 기본 동작은 버전에 따라 달라지므로 본문의 수치는 개념 이해용으로 보고 사용 중인 런타임에서 직접 확인하십시오.
- **적용 언어 배정 근거:** 프런트엔드·스크립트 경험을 서버 런타임 원리로 바로 연결하기 위해 TypeScript와 Node.js 표준 내장 모듈(`node:*`)을 기본 언어로 쓰고, 실무 엔터프라이즈 DI·요청 파이프라인·계층 분리 패턴은 NestJS(컨테이너 메모리·환경변수 설정은 Dockerfile)를 기준으로 작성했습니다.
- **읽는 법:** 면접 직전이나 핵심 쟁점을 빠르게 훑을 때는 각 구획 말미의 `10초 치트시트 & 면접 방어선` 표와 꼬리질문 1문장 방어선을 먼저 스캔하십시오. 구현 근거와 장애 예방 코드는 각 절의 본문 흐름과 `실전 치트시트`(기술 인터뷰 / 라이브 코딩 / 실무 운영) 블록을, 전 챕터 통합 복습은 마지막 부록(`0 → 10` 마스터 치트시트)을 활용하십시오.

---

## 목차

- Part 1. Node.js 런타임, 이벤트 루프, 스트림과 V8 메모리 아키텍처
  - 구획 1. 런타임 부트스트랩과 단일 스레드의 전제 (`0.0 → 0.6`)
    - [`0.0` 백엔드 서버의 물리적 실체: 프로세스, 소켓, HTTP 바이트 흐름](#process-sockets-and-http-bytes)
    - [`0.3` 왜 단일 스레드인가: Thread-per-Request의 한계와 V8 + libuv 모델](#single-thread-v8-libuv-vs-thread-per-request)
    - [`0.6` 모듈 해석 경계(CJS vs ESM)와 `fileURLToPath` 경로 검증](#cjs-vs-esm-and-fileurltopath-safety)
  - 구획 2. libuv 이벤트 루프 스케줄링과 블로킹 방어 (`0.9 → 1.8`)
    - [`0.9` libuv 이벤트 루프 6단계와 마이크로태스크 큐 실행 시점](#libuv-event-loop-phases-and-microtasks)
    - [`1.2` `setImmediate` vs `setTimeout(fn, 0)`과 `process.nextTick` 재귀 기아](#setimmediate-vs-settimeout-and-nexttick)
    - [`1.5` `EventEmitter.emit`의 동기 실행 특성과 리스너 메모리 누수 방지](#event-emitter-sync-and-listener-leaks)
    - [`1.8` ReDoS 정규식과 대용량 동기 JSON 처리로 인한 이벤트 루프 블로킹 방어](#redos-and-sync-json-event-loop-blocking)
  - 구획 3. 비동기 I/O 위임, 스트림 백프레셔, 멀티코어 확장 (`2.1 → 3.0`)
    - [`2.1` 시스템 콜의 두 얼굴과 libuv 스레드풀 경합 (`dns.lookup` vs `dns.resolve`)](#libuv-threadpool-dns-lookup-vs-resolve)
    - [`2.4` 버퍼링 vs 스트리밍과 Stream Backpressure (`pipeline` vs `pipe`)](#stream-backpressure-pipeline-vs-pipe)
    - [`2.7` 외부 프로세스 실행(`spawn`, `exec`, `fork`)과 셸 인젝션 방지](#child-process-spawn-exec-shell-injection)
    - [`3.0` 동시성 vs 병렬성: `cluster` 모듈과 `worker_threads` 선택 기준](#cluster-vs-worker-threads)
  - 구획 4. V8 메모리 모델, 오프힙(Buffer), GC와 누수 진단 (`3.3 → 4.5`)
    - [`3.3` 프로세스 메모리 지도와 V8 세대별 GC (Scavenge vs Mark-Sweep-Compact)](#v8-process-memory-and-generational-gc)
    - [`3.6` `Buffer` 오프힙 할당 원리와 `alloc` vs `allocUnsafe` 보안 경계](#buffer-offheap-alloc-vs-allocunsafe)
    - [`3.9` JIT 코드 생성(`new Function`) 상각과 `WeakMap` + 상한 `Map` 캐싱](#jit-caching-weakmap-and-bounded-map)
    - [`4.2` 컨테이너(cgroup) 메모리 한계와 `--max-old-space-size` 산정](#cgroup-memory-limits-and-max-old-space-size)
    - [`4.5` 프로덕션 메모리 누수 원인과 힙 스냅샷(Heap Snapshot) 비교 진단](#production-memory-leaks-and-heap-snapshot)
- Part 2. NestJS 실행 파이프라인, 검증·인증, DB 계층과 분산 정합성
  - 구획 5. NestJS 실행 파이프라인과 비동기 컨텍스트·관측성 (`4.8 → 5.7`)
    - [`4.8` 원시 HTTP 서버의 한계와 NestJS IoC/DI 아키텍처](#nestjs-ioc-di-architecture)
    - [`5.1` NestJS 요청 실행 파이프라인과 프로바이더 스코프의 함정](#nestjs-lifecycle-and-provider-scope-bubbling)
    - [`5.4` `AsyncLocalStorage`를 이용한 비동기 요청 컨텍스트 전파](#async-local-storage-context-propagation)
    - [`5.7` 구조화 로깅(JSON), W3C `traceparent` 전파 및 RED 관측 설계](#structured-logging-traceparent-and-red)
  - 구획 6. 입력 검증 하드닝과 인증·인가 아키텍처 (Pipes & Guards) (`6.0 → 6.6`)
    - [`6.0` DTO 스키마 검증(`ValidationPipe`)과 Prototype Pollution · SSRF 방어](#validation-pipe-prototype-pollution-ssrf)
    - [`6.3` HTTP 무상태성, 비밀번호 KDF 해싱(`scrypt`/`bcrypt`)과 세션 쿠키 하드닝](#kdf-scrypt-bcrypt-and-session-cookies)
    - [`6.6` 세션 vs JWT 트레이드오프, 즉시 폐기(`jti`) 및 Refresh Token 로테이션 (`AuthGuard`)](#session-vs-jwt-jti-and-refresh-rotation)
  - 구획 7. 도메인 계층 분리, 커넥션 풀링과 읽기 최적화 (`6.9 → 7.5`)
    - [`6.9` 계층형 아키텍처, NestJS 인터페이스 DI와 Active Record vs Data Mapper](#layered-di-active-record-vs-data-mapper)
    - [`7.2` 백엔드-DB TCP 통신 구조, 커넥션 풀 사이징 및 계층별 타임아웃](#db-tcp-connection-pool-and-timeouts)
    - [`7.5` ORM의 역할, 지연 로딩 함정과 N+1 쿼리 해결 전략](#orm-lazy-loading-and-n-plus-one-queries)
  - 구획 8. 트랜잭션 경계, 동시성 제어와 분산 정합성 (`7.8 → 8.7`)
    - [`7.8` DB 트랜잭션(ACID)의 물리적 실체와 CLS 기반 트랜잭션 전파](#acid-transactions-and-cls-propagation)
    - [`8.1` 트랜잭션 경계 설계와 내부 외부 HTTP I/O 배제 원칙](#transaction-boundaries-no-external-io)
    - [`8.4` 동시성 경합과 멱등성(`Idempotency-Key`) · 원자적 상태 전이](#concurrency-idempotency-key-and-cas-update)
    - [`8.7` Dual Write 유실 문제와 Transactional Outbox 패턴](#dual-write-and-transactional-outbox)
- Part 3. 전 계층 예외 처리, 결정론적 테스트와 무중단 종료·복원력
  - 구획 9. 전 계층 예외 처리 파이프라인과 어댑터 경계 방어 (`9.0 → 9.4`)
    - [`9.0` HTTP 상태 코드 설계, Operational vs Programmer Error와 Fail-Fast](#operational-vs-programmer-errors-fail-fast)
    - [`9.2` NestJS 전역 `ExceptionFilter`와 프로덕션 에러 정보 마스킹](#nestjs-exception-filter-and-masking)
    - [`9.4` 브라우저 CORS 원리와 라우터 전처리(`400`/`414`) 수명주기 우회 방어](#cors-and-router-precheck-400-414-bypass)
  - 구획 10. 결정론적 통합 테스트와 외부 의존성 격리 (`9.5 → 9.6`)
    - [`9.5` 백엔드 테스트 피라미드, 전역 시드 배제와 동적 포트(`listen(0)`) 격리](#test-pyramid-and-ephemeral-port-isolation)
    - [`9.6` 네트워크 계층 HTTP 인터셉션(`nock`)과 Contract 테스트 보완](#http-interception-nock-and-contract-tests)
  - 구획 11. 컨테이너 무중단 종료(Graceful Shutdown)와 연결 복원력 (`9.7 → 10.0`)
    - [`9.7` 컨테이너 격리, 리눅스 PID 1 시그널 전달과 `npm start` 안티패턴](#container-pid1-signals-and-npm-start)
    - [`9.8` 헬스체크(Liveness vs Readiness)와 무중단 Graceful Shutdown 순서](#liveness-readiness-and-graceful-shutdown)
    - [`10.0` 재연결 상태 머신의 `manuallyClosing` 함정과 의도적 종료 RefCount 분리](#reconnect-state-machine-closing-refcount)
- 부록 A. `0 → 10` 마스터 치트시트

---

# Part 1. Node.js 런타임, 이벤트 루프, 스트림과 V8 메모리 아키텍처

## 구획 1. 런타임 부트스트랩과 단일 스레드의 전제 (`0.0 → 0.6`)

TypeScript로 함수를 작성해 본 경험만 있다면, 코드는 실행 직후 결과를 반환하고 즉시 종료되는 짧은 스크립트에 가까웠을 것입니다. 반면 **백엔드 서버**는 종료되지 않고 메모리에 상주하며 외부의 네트워크 요청을 끝없이 기다리는 **장기 실행(Long-running) 프로세스**입니다. Node.js와 NestJS가 왜 특정 방식으로 코드를 강제하는지 이해하려면, 먼저 운영체제(OS) 위에서 서버 프로세스가 네트워크 데이터를 주고받는 물리적 실체부터 짚어야 합니다.

---

<a id="process-sockets-and-http-bytes"></a>
### `0.0` 백엔드 서버의 물리적 실체: 프로세스, 소켓, HTTP 바이트 흐름

컴퓨터에서 실행 중인 프로그램을 **프로세스(Process)**라고 부릅니다. OS는 각 프로세스에 독립된 가상 메모리 공간을 할당하며, 프로세스 내부에서 실제로 CPU 명령어를 한 줄씩 실행하는 흐름의 단위가 **스레드(Thread)**입니다. 한 프로세스 안의 여러 스레드는 같은 메모리 공간을 공유합니다.

클라이언트(브라우저, 모바일 앱, 다른 서버)가 백엔드 서버와 통신할 때는 마법 같은 함수 호출이 일어나는 것이 아니라 OS 커널을 거치는 엄격한 입출력(I/O) 절차를 밟습니다.

1. **포트 바인딩과 리스닝 소켓 생성:** 백엔드 프로세스가 시작될 때 OS 커널에 *"이 머신의 `3000`번 포트로 들어오는 네트워크 패킷을 내가 받겠다"*고 요청(`bind` & `listen`)합니다.
2. **파일 디스크립터(FD, File Descriptor) 할당:** 리눅스/유닉스 계열 OS는 파일뿐만 아니라 네트워크 연결(TCP 소켓)도 모두 '파일'처럼 취급하며, 열린 소켓마다 프로세스 내부에서 식별할 수 있는 음이 아닌 정수 번호인 **FD**를 부여합니다. 클라이언트가 `TCP 연결`을 맺을 때마다 서버 프로세스에는 새로운 소켓 FD가 하나씩 열립니다.
3. **HTTP 요청과 응답의 실체:** 열린 TCP 소켓 위로 흘러 들어오는 것은 객체가 아니라 **원시 바이트(Byte) 알갱이들의 연속**입니다. HTTP 프로토콜은 이 바이트들을 어떤 규칙의 텍스트(또는 바이너리 프레임)로 해석할지 정해 둔 약속입니다.

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 33

{"productId":"p-101","count":2}
```

Node.js의 내장 `http` 모듈(그리고 그 위에서 동작하는 Express, Fastify, NestJS)이 하는 가장 기본적인 일은 소켓 FD에서 위와 같은 바이트 조각들을 읽어 메서드(`POST`), 경로(`/orders`), 헤더(`Content-Type`), 바디(JSON 문자열)로 파싱해 TypeScript 코드에 넘겨주고, 비즈니스 로직이 만든 결과 객체를 다시 HTTP 규격의 응답 바이트(`HTTP/1.1 201 Created ...`)로 직렬화해 같은 소켓 FD에 써넣는 것입니다.

---

<a id="single-thread-v8-libuv-vs-thread-per-request"></a>
### `0.3` 왜 단일 스레드인가: Thread-per-Request의 한계와 V8 + libuv 모델

동시에 10,000명의 사용자가 접속해 주문을 넣는 상황을 가정해 보겠습니다. 백엔드 서버가 주문을 처리할 때 CPU가 실제로 덧셈·뺄셈을 하는 시간은 `0.5ms`에 불과하고, 나머지 `50ms`는 다른 서버에 있는 데이터베이스(DB)에 쿼리를 보내고 네트워크 너머에서 응답이 돌아오기를 **멍하니 기다리는 시간(I/O Wait)**입니다.

전통적인 백엔드 모델과 Node.js 모델은 이 대기 시간을 전혀 다른 아키텍처로 처리합니다.

| 구분 | 요청당 스레드 모델 (전통적 Thread-per-Request) | 단일 스레드 이벤트 루프 모델 (Node.js) |
| :--- | :--- | :--- |
| **동작 방식** | 클라이언트 요청 1개마다 OS 스레드 1개를 할당해 처리. DB 응답을 기다리는 동안 해당 스레드가 멈춤(Blocking). | **단 1개의 JS 메인 스레드**가 모든 요청을 순차 접수. DB 조회 같은 I/O 대기 작업은 OS 커널에 위임하고 즉시 다음 요청을 처리(Non-blocking). |
| **메모리 비용** | OS 스레드 1개당 약 `1~2MB`의 스택 메모리 고정 소비. 동시 접속 1만 건 시 스레드 유지에만 수 GB 이상 소모. | 소켓과 콜백 상태 객체(수 KB)만 메모리에 유지하므로 적은 메모리로 수만 개의 동시 연결 수용 가능. |
| **스케줄링 비용** | 수천 개 스레드가 CPU 코어를 번갈아 점유하며 **컨텍스트 스위칭(Context Switching)** 오버헤드와 락(Lock) 경합 발생. | 단일 스레드에서 JS를 실행하므로 스레드 간 컨텍스트 스위칭과 공유 변수 뮤텍스(Mutex) 잠금 비용이 없음. |
| **치명적 약점** | 동시 연결 수가 스레드풀 상한을 넘으면 CPU가 놀고 있어도 신규 요청이 큐에서 대기. | **단 하나의 요청이라도 CPU 연산을 오래 붙잡으면(예: 100ms), 그 시간 동안 다른 9,999명의 요청도 전부 정지함.** |

Node.js가 스레드 1개로 수만 개의 요청을 동시에 쳐낼 수 있는 비결은 프로세스 내부가 3개 계층으로 철저히 분업화되어 있기 때문입니다.

* **V8 엔진 (C++ / JS):** TypeScript가 트랜스파일된 JavaScript 코드를 기계어로 JIT(Just-In-Time) 컴파일해 실행하고 객체 메모리를 관리합니다. 우리가 작성하는 모든 비즈니스 코드는 이 **단 하나의 메인 스레드** 위에서 동작합니다.
* **libuv (C 라이브러리):** V8 메인 스레드가 I/O를 기다리느라 멈추지 않도록 중재하는 비동기 I/O 엔진입니다. 네트워크 소켓 작업은 OS 커널에 넘기고, 커널이 비동기를 지원하지 않는 일부 작업(파일 읽기, 암호화 등)만 별도의 내부 C 스레드풀(기본 4개)에 대신 시킵니다.
* **OS 커널 이벤트 통지 (`epoll` / `kqueue` / `IOCP`):** 리눅스의 `epoll`(macOS의 `kqueue`)은 수만 개의 열린 소켓 FD를 커널 레벨에서 한꺼번에 감시하다가, **실제로 데이터가 도착한 소켓 목록만** libuv에 즉시 알려줍니다.

즉, Node.js 백엔드 개발의 대원칙은 단 한 문장으로 요약됩니다. **"I/O 대기는 libuv와 커널에 맡기고, 유일한 V8 메인 스레드는 절대 멈추게(Block) 하지 마라."**

---

<a id="cjs-vs-esm-and-fileurltopath-safety"></a>
### `0.6` 모듈 해석 경계(CJS vs ESM)와 `fileURLToPath` 경로 검증

서버 프로세스가 기동(Bootstrap)할 때 가장 먼저 하는 일은 쪼개진 코드 파일과 설정 리소스(SQL 스키마, 인증서 키 파일, 테스트 픽스처 등)를 디스크에서 읽어 메모리에 올리는 것입니다. Node.js 생태계에는 역사적으로 두 가지 모듈 시스템이 공존합니다.

* **CommonJS (CJS):** Node.js 초기 표준으로 `require()`와 `module.exports`를 사용합니다. 모듈을 동기적으로 로드하며, 현재 파일이 위치한 디렉터리 절대 경로를 담은 `__dirname`과 파일 경로인 `__filename` 전역 변수를 기본 제공합니다.
* **ECMAScript Modules (ESM):** JavaScript 언어 표준으로 `import`와 `export`를 사용합니다(`package.json`에 `"type": "module"` 설정 또는 `.mts`/`.mjs` 확장자). 정적 분석과 비동기 모듈 로딩을 지원하지만 **`__dirname`과 `__filename`이 존재하지 않습니다**.

최신 Node.js와 NestJS(ESM 빌드 환경)에서 로컬 리소스 파일 경로를 지정할 때는 `__dirname` 대신 표준 `import.meta.url`(예: `'file:///app/dist/orders/service.js'`)과 `new URL('./schema.sql', import.meta.url)` 조합을 사용합니다. 이때 URL 객체에서 문자열 경로를 꺼내려고 무심코 `url.pathname`을 참조하거나 `decodeURIComponent`로 직접 디코딩하면, 운영체제 호환성 파괴는 물론 치명적인 **경로 탐색(Path Traversal) 보안 취약점**으로 직결됩니다.

WHATWG 표준 `URL` 객체의 `url.pathname` 프로퍼티는 퍼센트 인코딩(`%20` 등)이 풀리지 않은 원시 문자열을 그대로 담고 있으며, 로컬 파일시스템의 드라이브 문자나 호스트 규칙을 전혀 검증하지 않습니다.

따라서 `file:` URL을 파일시스템 경로(`fs.readFile` 등의 인자)로 바꿀 때는 반드시 `node:url` 내장 모듈의 RFC 8089 규격 함수인 **`fileURLToPath(url)`**를 거쳐야 합니다. `fileURLToPath`는 내부적으로 다음 4단계 검증을 엄격한 순서로 수행합니다.

1. **스킴 강제 검증:** 입력된 URL의 프로토콜이 정확히 `file:`인지 먼저 확인하고, `https:` 등 다른 스킴이면 즉시 `ERR_INVALID_URL_SCHEME` 에러를 던집니다.
2. **디코딩 전 구분자 위조 선제 차단 (핵심 보안 장치):** UTF-8 퍼센트 디코딩을 수행하기 **직전에**, POSIX(리눅스/macOS)에서는 인코딩된 슬래시(`%2F`), Windows에서는 `%2F`와 백슬래시(`%5C`)가 경로에 포함되어 있는지 먼저 검사해 `ERR_INVALID_FILE_URL_PATH` 예외로 즉시 차단합니다.
3. **안전한 UTF-8 복원:** 구분자 위조가 없음을 확인한 뒤에야 공백(`%20`)과 한글 등 다국어 다중 바이트 UTF-8 시퀀스를 실제 문자로 복원합니다.
4. **플랫폼별 정규화:** POSIX 환경에서는 비로컬 호스트명이 붙은 경로를 거부하고, Windows 환경에서는 `url.pathname`이 남기는 비정상적인 `/C:/app/...` 형태를 `C:\app\...` 드라이브 경로 및 UNC 네트워크 경로 규격으로 변환합니다.

실무 유틸리티나 NestJS 모듈 설정 로더에서 문자열 경로(`string`)와 `URL` 객체를 모두 허용(`string | URL`)하도록 설계할 때는 아래와 같이 타입 분기를 명확히 나누어야 합니다.

```typescript
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import fs from 'node:fs/promises';

/**
 * 로컬 파일/디렉터리 입력을 안전한 OS 절대 경로로 변환한다.
 * - 일반 문자열("./templates")을 fileURLToPath에 넘기면 ERR_INVALID_URL이 발생하므로 분기 필수.
 * - instanceof URL 대신 typeof 분기를 써야 VM 컨텍스트 경계 간 URL 인스턴스 호환성이 깨지지 않는다.
 */
export function resolveSafeLocalPath(input: string | URL): string {
  return typeof input === 'string' ? path.resolve(input) : fileURLToPath(input);
}

// NestJS 서비스/모듈 초기화 시 ESM 기준 리소스 로드 예시
export async function loadSqlTemplate(fileName: string): Promise<string> {
  // import.meta.url 기준으로 상대 URL 생성 후 RFC 8089 검증을 거쳐 경로 획득
  const templateUrl = new URL(`./sql/${encodeURIComponent(fileName)}`, import.meta.url);
  const safeFilePath = resolveSafeLocalPath(templateUrl);
  return fs.readFile(safeFilePath, 'utf-8');
}
```

* **`url.pathname` 직접 사용 시 런타임 파손:** 프로젝트 폴더명에 공백이나 한글이 들어간 순간 `url.pathname`은 `/Users/dev/my%20project/%EB%AC%B8%EC%84%9C`를 그대로 반환하여 파일시스템이 `ENOENT`(파일 없음) 에러를 내뱉고, Windows 서버/개발 환경에서는 `/C:/app` 경로 오류로 부트스트랩 자체가 실패합니다.
* **`decodeURIComponent(url.pathname)` 수동 디코딩 시 보안 뚫림:** 개발자가 공백 문제를 고치겠다며 직접 `decodeURIComponent`를 호출하면, 공격자가 단일 파일명 세그먼트인 것처럼 위장해 보낸 `safe%2F..%2F..%2Fetc%2Fpasswd`가 디코딩 직후 실제 디렉터리 이동 구분자(`safe/../../../etc/passwd`)로 둔갑합니다. URL 파서 단계의 세그먼트 경계 검사가 무력화되어 서버 내부 기밀 파일이 탈취될 수 있습니다.
* **유니온 입력 처리 트레이드오프:** `string | URL` 타입을 받을 때 무조건 `fileURLToPath`를 호출하면 기존의 상대 경로 문자열(`"./config.json"`) 입력이 `ERR_INVALID_URL`로 죽어버립니다. 위 코드처럼 `typeof input === 'string'` 분기를 두면 레거시 문자열 경로와 ESM `URL` 표준을 모두 안전하게 수용할 수 있습니다.

> **실전 치트시트 (0.6절)**
> * **기술 인터뷰:** "ESM 환경에서 `url.pathname` 대신 `fileURLToPath`를 써야 하는 이유는?" → `url.pathname`은 퍼센트 인코딩이 남고 Windows 드라이브 경로(`/C:`)를 깨뜨릴 뿐 아니라, 수동 디코딩 시 `%2F`가 실제 경로 구분자 `/`로 풀려 Path Traversal 방어를 우회하기 때문입니다. `fileURLToPath`는 디코딩 전에 `%2F`/`%5C`를 `ERR_INVALID_FILE_URL_PATH`로 선제 차단하고 플랫폼별 경로를 안전하게 정규화합니다.
> * **라이브 코딩:** 테스트 픽스처(`fixture.json`)나 시드 파일을 읽을 때 ESM 환경이면 `fs.readFile(fileURLToPath(new URL('./fixture.json', import.meta.url)), 'utf8')` 한 줄을 표준 스니펫처럼 사용하십시오.
> * **실무 운영:** 외부 입력값을 파일명 일부로 조합해 `new URL()`에 넣을 때는 `encodeURIComponent`로 감싸 세그먼트 탈출을 막더라도, 최종 경로 변환은 반드시 `fileURLToPath`를 통과시켜 이중 방어선을 유지하십시오.

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **프로세스·소켓·HTTP 바이트** | `bind`/`listen`으로 리스닝 소켓을 열고 연결마다 FD를 할당하며, 내장 `http` 모듈이 원시 바이트를 파싱·직렬화함 | 소켓 FD 누수나 HTTP 바이트 경계 처리 오류가 누적되면 신규 연결 수락과 요청 파싱이 실패함 | 소켓·FD 기반 I/O 생명주기를 이해하고 내장 `http`·프레임워크 파서 계층 위에서 요청과 응답을 처리함 |
| **Thread-per-Request vs V8+libuv** | 요청마다 OS 스레드(스택 약 `1~2MB`)를 붙이는 대신, V8 메인 스레드가 JS를 실행하고 I/O 감시는 libuv와 커널(`epoll`/`kqueue`/`IOCP`)에 위임함 | 단 하나의 요청이라도 메인 스레드 CPU 연산(예: `100ms`)을 점유하면 같은 프로세스의 다른 동시 접속 요청이 함께 정지함 | I/O 대기는 libuv·커널에 위임하고 V8 메인 스레드를 멈추는 장시간 동기 CPU 연산을 분리함 |
| **ESM 경로 변환 (`fileURLToPath`)** | `import.meta.url` 기반 `URL`을 `fileURLToPath`에 넘겨 `file:` 스킴 확인 → 디코딩 전 `%2F`/`%5C` 차단 → UTF-8 복원 → OS별 정규화를 수행함 | `url.pathname` 직접 참조 시 공백·한글 `ENOENT` 및 Windows `/C:/app` 오류가 나고, `decodeURIComponent` 수동 호출 시 `%2F`가 `/`로 풀려 Path Traversal에 노출됨 | `new URL(..., import.meta.url)` 결과를 `fileURLToPath`로 변환하고, 외부 파일명을 조합할 때는 `encodeURIComponent`로 이중 방어함 |
| **`string \| URL` 유니온 경로 분기** | `typeof input === 'string'`으로 일반 문자열(`path.resolve`)과 ESM `URL` 객체(`fileURLToPath`)를 분기 처리함 | 문자열 경로(`./config.json`)를 그대로 `fileURLToPath`에 넣으면 `ERR_INVALID_URL`이 발생하고, `instanceof URL`은 VM 컨텍스트 경계에서 깨질 수 있음 | `typeof input === 'string'` 분기 유틸(`resolveSafeLocalPath`)로 레거시 문자열과 ESM `URL`을 함께 수용함 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Node.js가 스레드 1개로 수만 동시 연결을 처리하는 원리와 구조적 약점은 무엇인가요?**
>   **A.** V8 메인 스레드 하나가 JS를 실행하는 대신 네트워크 I/O 감시를 libuv와 OS 커널(`epoll`/`kqueue`/`IOCP`)에 위임해 스레드당 `1~2MB` 스택과 컨텍스트 스위칭 비용을 없앴지만, 요청 하나라도 메인 스레드 CPU를 오래 점유하면 다른 모든 요청이 함께 정지한다는 약점이 있습니다.
> * **Q. ESM에서 `url.pathname`이나 `decodeURIComponent` 대신 `fileURLToPath`를 써야 하는 이유는 무엇인가요?**
>   **A.** `url.pathname`은 퍼센트 인코딩과 Windows `/C:/...` 형태를 남겨 `ENOENT`나 부트스트랩 오류를 내고 `decodeURIComponent` 수동 디코딩은 `%2F`를 `/`로 풀어 Path Traversal을 허용하지만, `fileURLToPath`는 디코딩 전에 `%2F`/`%5C`를 `ERR_INVALID_FILE_URL_PATH`로 선제 차단한 뒤 UTF-8 복원과 플랫폼 정규화를 수행하기 때문입니다.
> * **Q. `string | URL` 입력을 받는 경로 유틸에서 `instanceof URL` 대신 `typeof input === 'string'` 분기를 쓰는 이유는 무엇인가요?**
>   **A.** 일반 문자열 경로를 `fileURLToPath`에 넘기면 `ERR_INVALID_URL`로 실패하므로 분기가 필요하며, `instanceof URL` 대신 `typeof` 분기를 써야 VM 컨텍스트 경계를 넘는 `URL` 인스턴스 호환성이 깨지지 않기 때문입니다.

---

## 구획 2. libuv 이벤트 루프 스케줄링과 블로킹 방어 (`0.9 → 1.8`)

단일 스레드인 Node.js가 수천 개의 비동기 I/O 완료 콜백과 타이머, `Promise`(`async/await`) 후속 작업을 섞이지 않고 실행하려면 엄격한 **교통정리 스케줄러**가 필요합니다. 그 스케줄러가 바로 **libuv 이벤트 루프(Event Loop)**입니다.

백엔드 입문자가 가장 먼저 교정해야 할 오해는 *"비동기 함수(`async`, `setTimeout`, `fs.readFile`)를 호출하면 백그라운드 스레드에서 내 JS 콜백 코드가 동시에 실행된다"*는 착각입니다. I/O 대기만 커널이나 스레드풀에서 일어날 뿐, **완료 후 실행되는 모든 JS 콜백과 `await` 뒷줄의 코드는 오직 하나의 메인 스레드 콜 스택(Call Stack)에 한 줄로 서서 차례대로 실행**됩니다.

---

<a id="libuv-event-loop-phases-and-microtasks"></a>
### `0.9` libuv 이벤트 루프 6단계와 마이크로태스크 큐 실행 시점

메인 스레드 하나가 타이머 만료, 네트워크 수신 완료, 소켓 종료, `Promise.then`(`await` 재개)을 모두 처리해야 한다면 **"무엇을 먼저 실행할 것인가"**에 대한 결정론적 우선순위가 있어야 합니다. 작업의 성격에 따라 libuv가 관리하는 **6개의 매크로태스크 페이즈(Phase)**와 C++/V8 경계에서 즉각 처리되는 **2개의 마이크로태스크 큐(Microtask Queue)**로 계층이 나뉩니다.

Node.js 프로세스가 시작되어 진입점 스크립트(NestJS의 `main.ts`)를 동기적으로 끝까지 실행하고 나면, libuv 이벤트 루프가 아래 **6개 페이즈를 순서대로 순환(Tick)**하기 시작합니다.

1. **Timers:** `setTimeout()`과 `setInterval()`로 등록한 타이머 중 지정된 임계 시간이 만료된 콜백들을 실행합니다(정확히 지정 시각에 실행되는 것이 아니라, 루프가 이 단계에 도달했을 때 만료된 것들을 실행합니다).
2. **Pending Callbacks:** 이전 루프 회전에서 즉시 처리하지 않고 다음 틱으로 연기해 둔 시스템 레벨 I/O 에러 콜백(대표적으로 TCP 소켓 연결 거부인 `ECONNREFUSED` 등)을 실행합니다.
3. **Idle, Prepare:** Node.js 사용자 코드가 직접 개입하지 않는 libuv 내부 준비 단계입니다.
4. **Poll (가장 핵심적인 심장부):** OS 커널(`epoll`/`kqueue`)로부터 새로 완료된 I/O 이벤트를 가져와 소켓 데이터 수신, `fs.readFile` 완료 등 **대부분의 I/O 관련 콜백을 실행**합니다. 만약 처리할 큐가 비어 있을 때 (a) `Check` 단계(`setImmediate`)에 예약된 작업이 있거나 만료 임박한 타이머가 있으면 대기하지 않고 즉시 다음 단계로 넘어가며, (b) 둘 다 없으면 **이 Poll 단계에서 새로운 클라이언트 요청(I/O 이벤트)이 들어올 때까지 커널 폴링 상태로 안전하게 블로킹 대기**합니다(덕분에 유휴 서버의 CPU 점유율이 0%로 유지됩니다).
5. **Check:** `setImmediate()`로 등록한 콜백들을 전담 실행합니다. Poll 단계가 끝나자마자 직후에 실행되도록 설계된 단계입니다.
6. **Close Callbacks:** `socket.on('close', ...)`처럼 리소스가 완전히 닫힐 때의 정리(Teardown) 핸들러를 실행합니다.

여기에 페이즈 바깥의 **특급 우선순위 대열인 `process.nextTick` 큐와 Promise 마이크로태스크 큐**가 결합됩니다. (엄밀히는 서로 다른 별개의 큐이며, `nextTick` 큐가 먼저 비워집니다.)
* **`process.nextTick` 큐 (`nextTickQueue`):** Node.js 고유의 최우선 큐입니다.
* **`Promise` 마이크로태스크 큐:** V8 엔진이 관리하는 `Promise.then/catch/finally` 및 `await` 이후 재개되는 코드들의 큐입니다.

**Node.js v11+ 기준 핵심 실행 규칙:** 이벤트 루프의 어떤 페이즈에서든 **매크로태스크 콜백 단 1개의 실행이 끝날 때마다**(그리고 페이즈가 전환될 때마다), 다음 매크로태스크로 넘어가기 전에 반드시 **`nextTickQueue`를 완전히 비우고 → 직후 `Promise` 마이크로태스크 큐를 모두 비운 뒤**에야 다음 콜백을 꺼냅니다.

아래 코드는 이 우선순위 체계를 한눈에 증명하는 고전적인 검증 스니펫입니다.

```typescript
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const currentFile = fileURLToPath(import.meta.url);

// fs.readFile 완료 콜백은 이벤트 루프의 [4. Poll] 단계에서 실행된다.
fs.readFile(currentFile, () => {
  setTimeout(() => console.log('1: timer (Timers phase)'), 0);
  setImmediate(() => console.log('2: immediate (Check phase)'));
  Promise.resolve().then(() => console.log('3: promise (V8 Microtask)'));
  process.nextTick(() => console.log('4: nextTick (Node nextTickQueue)'));
});

/*
 * 정확한 출력 순서와 이유:
 * 4: nextTick  -> Poll 콜백 직후 최우선 마이크로태스크인 nextTickQueue 먼저 소진
 * 3: promise   -> 이어서 V8 Promise 마이크로태스크 큐 소진
 * 2: immediate -> Poll 페이즈 바로 다음 페이즈인 Check 페이즈 진입
 * 1: timer     -> Close Callbacks를 거쳐 다음 루프 회전의 첫 단계인 Timers에서 실행
 */
```

* **Poll 단계 장기 점유로 인한 전면 마비:** 클라이언트의 HTTP 요청 본문을 파싱하고 컨트롤러 로직을 돌리는 작업은 대부분 **Poll 단계**(또는 그 직후 이어지는 `async/await` 마이크로태스크 체인)에서 일어납니다. 만약 특정 API 하나에서 동기적인 CPU 연산이 길어지면 이벤트 루프가 Poll 단계에 갇혀 Timers도, 새로운 소켓 수락도, 로드밸런서의 생존 확인(Health Check) 요청도 응답하지 못해 서버가 죽은 것으로 판정되고 연쇄 재시작 장애가 발생합니다.
* **아키텍처 트레이드오프:** 단일 스레드 논블로킹 모델은 I/O 위주 워크로드에서 스레드 컨텍스트 스위칭 비용을 극적으로 아끼지만, 요청당 CPU 점유 시간이 길어지는 작업에는 취약하므로 입력 크기 제한이나 `worker_threads` 분리가 반드시 뒤따라야 합니다.

> **실전 치트시트 (0.9절)**
> * **기술 인터뷰:** "이벤트 루프 6단계와 `Promise`/`nextTick`의 실행 시점을 설명해 보세요." → `Timers → Pending Callbacks → Idle/Prepare → Poll → Check → Close Callbacks` 순으로 순환하며, Node v11 이후로는 각 페이즈의 개별 콜백 하나가 끝날 때마다 `process.nextTick` 큐를 먼저 모두 비운 뒤 V8 `Promise` 마이크로태스크 큐를 비우고 다음 콜백으로 넘어갑니다.
> * **라이브 코딩:** 비동기 흐름 제어 코드를 짤 때 `await` 한 줄을 만나는 순간 현재 함수의 나머지 코드는 **V8 Promise 마이크로태스크 큐**로 등록되며, 콜 스택이 비워진 직후(다음 I/O 콜백보다 먼저) 재개된다는 점을 기억하면 동시 실행 순서 버그를 정확히 추적할 수 있습니다.
> * **실무 운영:** 유휴 상태의 서버 CPU가 0% 근처가 아니라면 잘못된 무한 타이머나 마이크로태스크 루프가 Poll 단계의 커널 대기를 방해하고 있다는 신호입니다.

---

<a id="setimmediate-vs-settimeout-and-nexttick"></a>
### `1.2` `setImmediate` vs `setTimeout(fn, 0)`과 `process.nextTick` 재귀 기아

방금 살펴본 스케줄링 규칙에서 실무와 면접 모두 단골로 파고드는 두 가지 함정이 있습니다. 첫째는 *"지연 시간을 `0ms`로 준 `setTimeout`과 즉시 실행하라는 `setImmediate` 중 무엇이 빠른가?"*이고, 둘째는 *"최우선 순위인 `process.nextTick`을 자주 쓰면 왜 서버가 멈추는가?"*입니다.

1. **탑레벨(메인 모듈)에서의 비결정성 vs I/O 콜백 내부의 결정성**
   Node.js 내부에서 `setTimeout(fn, 0)`을 호출하면 지연 시간 `0`이 그대로 쓰이지 않고 최소 지연 시간인 **`1ms`로 강제 보정**됩니다. 따라서 진입점 스크립트 최상단(탑레벨)에 두 함수를 나란히 호출하면, 프로세스가 초기화를 마치고 첫 번째 `Timers` 단계에 진입하는 순간 OS 시계가 이미 `1ms`를 넘겼는지(`setTimeout` 선행) 아직 `1ms` 미만인지(`Timers`를 건너뛰고 `Check`의 `setImmediate` 선행)에 따라 실행 순서가 매번 달라집니다(비결정적).
   반면 HTTP 요청 핸들러나 `fs.readFile`, DB 소켓 응답 같은 **I/O 콜백 내부**는 언제나 **4단계 Poll**에서 실행 중이므로, 바로 다음 단계인 **5단계 Check(`setImmediate`)**가 다음 바퀴를 돌아야 만나는 **1단계 Timers(`setTimeout`)**보다 **100% 항상 먼저 실행**됩니다.

2. **`process.nextTick`의 정체와 재귀 호출 위험**
   이름에 `nextTick`이 붙어 있어 '다음 루프 회전'에 실행될 것처럼 보이지만(역사적 명명 실수), 실제로는 libuv 루프 단계와 무관하게 **C++과 JS 경계를 건넌 직후 현재 단계 안에서 즉시 드레인되는 큐**입니다. 큐가 완전히 비워질 때까지 다음 단계로 넘어가지 않기 때문에, 함수 안에서 다시 `process.nextTick`을 부르는 재귀 패턴을 작성하면 이벤트 루프는 영원히 **Poll 단계에 진입하지 못하는 I/O 기아(Starvation)** 상태에 빠집니다.

무거운 배열 처리를 이벤트 루프를 막지 않고 쪼개어 실행(Chunking)해야 하는 라이브 코딩·실무 상황에서는 반드시 `setImmediate`를 사용해야 합니다.

```typescript
// [안티패턴] Poll 단계 진입을 영구 차단하여 모든 신규 HTTP 요청과 I/O를 아사(Starvation)시킴
function dangerousRecursiveNextTick(items: number[]): void {
  if (items.length === 0) return;
  const batch = items.splice(0, 100);
  // 배치 처리...
  process.nextTick(() => dangerousRecursiveNextTick(items));
}

// [권장 패턴] 매 배치 처리 후 Check 단계로 미루어 중간마다 Poll(네트워크 I/O 처리) 기회를 보장함
export function processInChunksSafely<T>(
  items: T[],
  chunkSize: number,
  handler: (chunk: T[]) => void,
): Promise<void> {
  return new Promise((resolve, reject) => {
    let offset = 0;

    function runNextChunk() {
      try {
        const end = Math.min(offset + chunkSize, items.length);
        handler(items.slice(offset, end));
        offset = end;

        if (offset < items.length) {
          // 다음 틱의 Check 단계에 양보 -> 그사이 밀린 HTTP/DB 소켓 I/O가 정상 처리됨
          setImmediate(runNextChunk);
        } else {
          resolve();
        }
      } catch (err) {
        reject(err);
      }
    }

    setImmediate(runNextChunk);
  });
}
```

* **고부하 시 Event Loop Lag 폭증:** 라이브러리나 초기화 코드에서 리스너 실행 시점을 늦추겠다고 `process.nextTick`(또는 끝없이 체이닝되는 동기적 `Promise.resolve().then`)을 남발하면, 트래픽이 몰릴 때 마이크로태스크 큐만 계속 불어나 소켓 I/O 응답 지연(Event Loop Lag)이 수 초 단위로 치솟습니다.
* **역할 분담 트레이드오프:** 반복·분할 지연 실행에는 무조건 `setImmediate`를 써서 매 회전마다 커널 I/O 폴링 기회를 보장하고, `process.nextTick`은 객체 생성자(`constructor`) 안에서 호출자가 `.on()` 리스너를 붙이기도 전에 이벤트가 동기적으로 발행되는 것을 한 박자 늦추는 식의 **단발성(One-shot) 보장 용도**로만 엄격히 제한합니다.

> **실전 치트시트 (1.2절)**
> * **기술 인터뷰:** "`process.nextTick`과 `setImmediate`의 차이와 기아 현상을 설명하세요." → `process.nextTick`은 현재 콜백 직후 마이크로태스크 단계에서 큐가 빌 때까지 실행되어 재귀 호출 시 I/O Poll 진입을 막는 기아(Starvation)를 유발합니다. 반면 `setImmediate`는 루프의 Check 단계에서 틱당 스케줄링되므로 사이사이에 I/O Poll 처리를 보장합니다.
> * **라이브 코딩:** 수만 건의 인메모리 데이터를 동기 루프로 돌며 API 서버의 다른 요청이 멈추지 않게 하라는 요구사항이 나오면 `setImmediate` 기반 청크 분할(또는 `new Promise(resolve => setImmediate(resolve))` 양보) 패턴을 구현하십시오.
> * **실무 운영:** I/O 콜백 안에서는 타이머 힙(Heap) 자료구조 등록 오버헤드가 있는 `setTimeout(fn, 0)` 대신 상수 시간 큐에 들어가는 `setImmediate`가 순서도 결정적이고 비용도 가볍습니다.

---

<a id="event-emitter-sync-and-listener-leaks"></a>
### `1.5` `EventEmitter.emit`의 동기 실행 특성과 리스너 메모리 누수 방지

Node.js 코어 객체(HTTP `req`/`res`, TCP `Socket`, `Stream`)와 NestJS의 도메인 이벤트 버스(`@nestjs/event-emitter`)는 모두 내장 `events` 모듈의 **`EventEmitter`** 위에서 돌아갑니다. 백엔드 입문자들이 '이벤트 기반'이라는 단어만 보고 `emitter.emit('order.created', data)`가 이벤트 루프의 다음 틱에서 비동기로 실행된다고 오해하는 순간, 동기 블로킹과 치명적인 메모리 누수(OOM), 프로세스 즉사 버그가 동시에 만들어집니다.

브라우저 DOM 이벤트에 존재하는 캡처링/버블링 전파와 달리, Node.js의 `EventEmitter`는 순수하게 단일 인스턴스 내부의 **함수 배열(Listener Array)**입니다.

1. **100% 동기(Synchronous) 순차 호출:** `bus.emit('done', payload)`를 호출하는 즉시, `emit` 메서드는 내부 배열을 `for` 루프로 돌며 등록된 모든 리스너 함수를 **호출자의 현재 콜 스택 위에서 등록 순서대로 즉시 동기 실행**합니다. 리스너 안에서 예외가 `throw`되거나 `50ms`짜리 무거운 루프가 돌면, `emit`을 부른 원래 컨트롤러 코드와 이벤트 루프 전체가 그 자리에서 멈추거나 깨집니다.
2. **`'error'` 이벤트의 특수 규칙:** Node.js에서 `'error'`라는 이름의 이벤트는 특별 취급됩니다. 만약 `'error'` 리스너가 단 하나도 등록되지 않은 상태에서 `bus.emit('error', new Error('...'))`가 호출되면, Node.js는 이를 무시하지 않고 **콜 스택에 실제 예외로 `throw`해 버려 처리되지 않을 경우 서버 프로세스 전체를 즉시 크래시(종료)**시킵니다.
3. **리스너 누적 감시:** 동일 이벤트 이름에 리스너가 기본 한도인 **10개**를 초과해 등록되면 Node.js는 메모리 누수 의심 신호로 `MaxListenersExceededWarning` 경고를 출력합니다.

NestJS의 싱글턴 프로바이더(서버가 떠 있는 내내 단 1개만 존재하는 객체) 내부에 `EventEmitter`를 두고 요청별 이벤트를 기다릴 때는 반드시 **`.once()`** 또는 **요청 종료 시점의 명시적 `.off()`(`removeListener`) + `AbortSignal`**을 결합해야 합니다.

```typescript
import { Injectable, OnModuleInit } from '@nestjs/common';
import { EventEmitter, once } from 'node:events';

@Injectable()
export class PaymentWebhookBus implements OnModuleInit {
  private readonly bus = new EventEmitter();

  onModuleInit() {
    // 필수 방어 1: 미처리 'error' 이벤트로 인한 프로세스 즉사 방지
    this.bus.on('error', (err: Error) => {
      console.error('[PaymentWebhookBus] Unhandled emitter error:', err.message);
    });
  }

  notifyPaymentResult(orderId: string, status: 'PAID' | 'FAILED'): void {
    // 주의: 등록된 리스너들이 현재 콜 스택에서 동기적으로 즉시 실행됨
    this.bus.emit(`payment:${orderId}`, { orderId, status });
  }

  /**
   * 특정 주문의 웹훅 도착을 타임아웃과 함께 안전하게 1회 대기한다.
   * node:events의 once(emitter, event, { signal })를 쓰면 정상 수신 시는 물론
   * 타임아웃/클라이언트 연결 종료(abort) 시에도 내부 리스너가 자동으로 제거되어 누수가 없다.
   */
  async waitForPayment(orderId: string, timeoutMs = 5_000): Promise<{ orderId: string; status: string }> {
    const signal = AbortSignal.timeout(timeoutMs);
    const [payload] = await once(this.bus, `payment:${orderId}`, { signal });
    return payload;
  }
}
```

* **HTTP 핸들러 내 `.on()` 등록으로 인한 OOM(Out Of Memory):** 컨트롤러나 서비스 메서드 안에서 싱글턴 `bus.on('done', (data) => res.json(data))`처럼 리스너를 붙이고 클라이언트가 중간에 창을 닫았을 때 `bus.off('done', handler)`로 지우지 않으면, 요청이 1만 번 들어올 때마다 1만 개의 클로저 함수와 그 클로저가 붙잡고 있는 `req`/`res`/소켓 객체가 영구히 메모리에 쌓여 결국 서버가 메모리 초과로 죽습니다. `MaxListenersExceededWarning`이 뜨자마자 원인 분석 없이 `setMaxListeners(0)`(무제한)으로 경고만 끄는 것은 시한폭탄의 경고등만 뽑는 최악의 대처입니다.
* **동기 실행 vs 비동기 분리 트레이드오프:** `emit()`의 동기 실행 덕분에 발행 직후 상태 변경 순서를 예측하기 쉽지만, 주문 완료 시 이메일 발송 준비 같은 부수 리스너가 본 응답 속도를 갉아먹습니다. 리스너의 성패가 호출자 흐름을 막지 않아야 한다면 `setImmediate`로 감싸 실행을 분리하거나(NestJS `@OnEvent('...', { async: true })`), 유실이 안 되는 작업은 추후 Ch 7에서 다룰 Outbox 메시지 큐로 넘겨야 합니다.

> **실전 치트시트 (1.5절)**
> * **기술 인터뷰:** "`EventEmitter.emit`은 동기로 동작하나요, 비동기로 동작하나요? 메모리 누수는 언제 발생하나요?" → 등록된 리스너 배열을 순서대로 **동기 호출**합니다. 싱글턴/전역 `EventEmitter`에 요청마다 `.on()`으로 리스너를 등록하고 해제(`off`)하지 않으면 클로저가 캡처한 요청·소켓 참조가 해제되지 않아 OOM이 발생합니다.
> * **라이브 코딩:** 스트림이나 커스텀 `EventEmitter` 인스턴스를 생성하는 코드를 작성할 때는 습관적으로 첫 줄에 `.on('error', ...)` 핸들러부터 작성하고, 단발성 대기는 `events.once(emitter, 'event', { signal })`을 사용해 리스너 누수를 차단하십시오.
> * **실무 운영:** 운영 로그에 `MaxListenersExceededWarning`이 찍히면 한도를 늘리지 말고, 요청 스코프 객체가 장수명(Singleton) 이미터에 `.on()`을 걸고 정리하지 않는 코드 경로를 즉시 찾아내야 합니다.

---

<a id="redos-and-sync-json-event-loop-blocking"></a>
### `1.8` ReDoS 정규식과 대용량 동기 JSON 처리로 인한 이벤트 루프 블로킹 방어

지금까지 이벤트 루프의 작동 규칙을 배웠다면, 이제 실제 프로덕션 Node.js/NestJS 서버를 단숨에 무너뜨리는 **가장 흔하고 치명적인 2가지 CPU 동기 블로킹 주범**을 막을 차례입니다. 개발자가 의도적으로 `while(true)` 무한 루프를 짜지 않더라도, 평범해 보이는 **입력 검증 정규식 1줄**과 **`JSON.parse` / `JSON.stringify` 호출 1번**이 단일 스레드를 수 초간 얼려 버립니다.

단일 스레드에서 모든 클라이언트의 콜백을 번갈아 실행하는 구조상, 특정 요청 하나가 **50ms 이상** CPU를 연속 점유하면 그 즉시 서버 전체의 처리량과 응답성이 꺾이기 시작합니다.

1. **주범 1 — 정규식 서비스 거부 공격 (ReDoS, Regular Expression Denial of Service):**
   V8의 기본 정규식 엔진은 **NFA(비결정적 유한 오토마타) 기반 백트래킹(Backtracking, 역추적)** 방식으로 문자열 매칭을 시도합니다. 만약 이메일이나 슬러그 검증 정규식에 `(a+)+$`나 `([a-zA-Z]+)*$`처럼 **수량자(`+`, `*`) 안에 또 수량자가 중첩된 패턴(Evil Regex)**이 들어가 있으면, 끝 글자 하나만 패턴과 어긋나는 **불과 30~40자 길이의 짧은 문자열**(`"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaab!"`)이 들어와도 엔진이 가능한 모든 조합을 되짚어 보느라 연산 횟수가 **`O(2^n)` 지수 시간으로 폭발**합니다.
2. **주범 2 — 대용량 페이로드의 동기 직렬화/역직렬화:**
   `JSON.parse()`와 `JSON.stringify()`, 그리고 수십만 건 배열에 대한 `.map()`/`.filter()` 순회는 전부 V8 메인 스레드를 독점하는 순수 동기 함수입니다. 수십 MB 크기의 JSON 요청을 받거나 거대 통계 응답을 한 번에 직렬화하면 그 시간 동안 이벤트 루프의 Poll 단계 전환이 완전히 가로막힙니다.

프로덕션 서버에서는 눈짐작이 아니라 `node:perf_hooks`의 **`monitorEventLoopDelay`**를 NestJS 라이프사이클에 연결해 이벤트 루프 지연의 **백분위수(`p99`)**를 상시 계측하고, 병목 발생 시 `--cpu-prof` 실행 플래그로 플레임그래프(Flamegraph)를 떠서 범인 함수를 정확히 특정해야 합니다. 또한 입력 크기 상한과 선형 시간 검증으로 입구에서 블로킹을 차단합니다.

```typescript
import { Injectable, Logger, OnModuleDestroy, OnModuleInit } from '@nestjs/common';
import { monitorEventLoopDelay, IntervalHistogram } from 'node:perf_hooks';

@Injectable()
export class EventLoopHealthMonitor implements OnModuleInit, OnModuleDestroy {
  private readonly logger = new Logger(EventLoopHealthMonitor.name);
  private histogram!: IntervalHistogram;
  private timer!: NodeJS.Timeout;

  onModuleInit() {
    // 20ms 해상도로 이벤트 루프 스케줄링 지연을 정밀 샘플링
    this.histogram = monitorEventLoopDelay({ resolution: 20 });
    this.histogram.enable();

    this.timer = setInterval(() => {
      // 나노초(ns) 단위를 밀리초(ms)로 변환하여 상위 1%(p99) 최악 지연 감시
      const p99Ms = Number((this.histogram.percentile(99) / 1e6).toFixed(2));
      const maxMs = Number((this.histogram.max / 1e6).toFixed(2));

      if (p99Ms > 100) {
        this.logger.warn({ event: 'event_loop_lag_high', p99Ms, maxMs });
      }
      this.histogram.reset();
    }, 10_000);

    // 중요: 모니터링 타이머 때문에 프로세스 종료(Graceful Shutdown)가 붙잡히지 않도록 unref 처리
    this.timer.unref();
  }

  onModuleDestroy() {
    clearInterval(this.timer);
    this.histogram.disable();
  }
}
```

NestJS 부트스트랩(`main.ts`)과 DTO 계층에서는 다음 **3중 방어선**을 기본 구성으로 강제합니다.

```typescript
// 1차 방어선: main.ts에서 거대 JSON 바디 유입 자체를 파싱 전에 커트 (예: 기본 100kb 상한)
import { NestFactory } from '@nestjs/core';
import { ValidationPipe } from '@nestjs/common';
import { json, urlencoded } from 'express';
import { AppModule } from './app.module.js';

async function bootstrap() {
  const app = await NestFactory.create(AppModule, { bodyParser: false });

  // 거대 JSON.parse로 인한 Poll 블로킹 차단 (파일 업로드는 추후 Ch 2의 Stream으로 분리)
  app.use(json({ limit: '100kb' }));
  app.use(urlencoded({ extended: true, limit: '100kb' }));
  app.useGlobalPipes(new ValidationPipe({ whitelist: true, transform: true }));

  await app.listen(3000);
}

// 2차 방어선: 정규식 실행 전 반드시 문자열 길이 상한(MaxLength)을 먼저 검사하고 중첩 수량자 배제
// - 위험한 정규식 예: /^([a-z0-9]+)+$/  (중첩 수량자 -> O(2^n) ReDoS 폭발)
// - 안전한 정규식 예: /^[a-z0-9]{1,64}$/ (단일 수량자 + 명확한 길이 상한)
// 사용자 정의 동적 정규식을 받아야 하는 기능이라면 반드시 선형 시간 O(n)을 보장하는 're2' 패키지를 사용한다.
```

* **악성 요청 단 1건으로 인한 컨테이너 무한 재시작 루프:** 공격자가 로그인이나 검색 API에 40자짜리 ReDoS 유도 문자열 1건만 전송해도 서버의 단일 코어 사용률이 즉시 100%로 치솟습니다. 그 결과 쿠버네티스/로드밸런서가 주기적으로 보내는 `/health` 생존 확인 요청조차 타임아웃이 발생해 오케스트레이터가 컨테이너를 강제 재시작시키고, 다시 트래픽을 받자마자 죽는 연쇄 장애로 번집니다.
* **Worker Threads 분리 손익분기점 트레이드오프:** 대용량 데이터 직렬화/파싱은 줄바꿈 구분 스트림(NDJSON)으로 흘려보내거나 `worker_threads` 풀로 넘겨 메인 스레드를 지켜야 합니다. 하지만 **주의할 트레이드오프**가 있습니다 — 메인 스레드에서 Worker 스레드로 데이터를 넘길 때도 메모리 복제(Structured Clone 직렬화) 비용이 들기 때문에, `1~2ms` 만에 끝나는 작은 JSON까지 무조건 Worker로 토스하면 오히려 직렬화·통신 오버헤드 때문에 전체 처리량이 떨어집니다. 따라서 입구에서 `100kb` 상한으로 일반 API를 가볍게 유지하고, 불가피하게 수십 ms 이상 CPU를 쓰는 무거운 작업만 선별해 스트림이나 Worker로 오프로딩해야 합니다.

> **실전 치트시트 (1.8절)**
> * **기술 인터뷰:** "프로덕션 Node.js 서버에서 응답 지연이 급증할 때 이벤트 루프 블로킹을 어떻게 진단하고 해결하나요?" → `perf_hooks.monitorEventLoopDelay`로 `p99` 루프 지연을 상시 감시해 I/O 지연인지 메인 스레드 CPU 블로킹인지 먼저 구분하고, `--cpu-prof` 플레임그래프로 병목 함수를 특정합니다. 주요 원인인 ReDoS와 대용량 동기 JSON은 (1) 바디 크기(`100kb`) 및 문자열 길이 상한 적용, (2) 중첩 수량자 제거 또는 `O(n)` 보증 `re2` 엔진 도입, (3) 수십 ms 이상의 작업만 NDJSON 스트림/`worker_threads`로 분리해 해결합니다.
> * **라이브 코딩:** DTO 검증 데코레이터를 작성할 때 `@Matches(...)` 정규식을 쓰기 전에 반드시 `@MaxLength(100)` 같은 길이 제한을 함께 걸고, `(x+)+` 형태의 중첩 수량자를 절대 작성하지 마십시오.
> * **실무 운영:** `monitorEventLoopDelay`의 `p99` 지표가 `50~100ms`를 지속적으로 넘기면 동기 병목 경보(Alert)가 울리도록 설정하고, 주기적 수집용 `setInterval`에는 `.unref()`를 호출해 종료 시점을 방해하지 않도록 구현하십시오.

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **libuv 6단계와 마이크로태스크** | `Timers → Pending Callbacks → Idle/Prepare → Poll → Check → Close Callbacks` 순으로 순환하며, Node v11+에서는 콜백 1개마다 `nextTickQueue` → `Promise` 큐를 모두 비움 | Poll 단계가 동기 연산에 장시간 갇히면 타이머, 신규 소켓 수락, `/health` 체크 응답이 막혀 컨테이너 연쇄 재시작 장애로 이어짐 | 유휴 시 Poll 커널 대기(CPU 0%)를 방해하는 무한 루프를 피하고 무거운 동기 연산을 메인 루프에서 분리함 |
| **`setImmediate` vs `nextTick`/`setTimeout`** | `setTimeout(fn, 0)`은 `1ms`로 보정돼 탑레벨 순서가 비결정적이나 Poll 내부에서는 `Check`(`setImmediate`)가 선행하며, `nextTick`은 단계 전환 전 즉시 드레인됨 | `process.nextTick` 재귀 호출이나 과도한 체이닝은 Poll 진입을 막아 I/O 기아(Starvation)와 Event Loop Lag 폭증을 유발함 | 대량 배치 분할에는 `setImmediate` 청킹으로 틱 사이 Poll 기회를 보장하고, `nextTick`은 생성자 단발성 지연에만 제한함 |
| **`EventEmitter` 동기 실행과 누수** | `emit()`은 내부 리스너 배열을 호출자 콜 스택에서 동기 순차 실행하며, 리스너가 없는 `'error'` 이벤트는 즉시 예외로 `throw`됨 | 요청마다 싱글턴 이미터에 `.on()`만 등록하고 해제하지 않으면 클로저가 `req`/`res`를 붙잡아 OOM(`MaxListenersExceededWarning`)이 발생함 | 생성 직후 `.on('error', ...)`를 등록하고 단발성 대기는 `events.once(bus, ev, { signal })`로 자동 해제하며, 부수 리스너는 `setImmediate`·큐로 분리함 |
| **ReDoS 및 대용량 동기 JSON** | V8 NFA 정규식의 중첩 수량자 백트래킹(`O(2^n)`)과 대용량 `JSON.parse`/`stringify`는 메인 스레드를 독점함 | 30~40자 악성 입력이나 수십 MB 페이로드 1건이 단일 코어를 포화시켜 헬스체크 타임아웃과 컨테이너 재시작 루프를 일으킴 | `monitorEventLoopDelay`(`p99`)와 `.unref()` 타이머로 감시하고, 바디 상한(`100kb`)·`@MaxLength`·`re2`·선별적 스트림/`worker_threads`로 방어함 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. I/O 콜백 내부에서 `setImmediate`, `setTimeout(fn, 0)`, `Promise.then`, `process.nextTick`의 실행 순서는 어떻게 되나요?**
>   **A.** `fs.readFile` 같은 Poll 단계 콜백이 끝나자마자 `nextTickQueue`(`process.nextTick`)가 먼저 비워지고 이어 V8 `Promise` 마이크로태스크 큐가 소진된 뒤, 바로 다음 단계인 Check(`setImmediate`)가 실행되고 다음 루프의 Timers(`setTimeout`)가 가장 마지막에 실행됩니다.
> * **Q. `EventEmitter`에서 `MaxListenersExceededWarning`이 발생했을 때 `setMaxListeners(0)`으로 경고를 끄면 안 되는 이유는 무엇인가요?**
>   **A.** 해당 경고는 요청 스코프 객체가 싱글턴 이미터에 `.on()` 리스너를 누적시켜 클로저가 `req`/`res`/소켓 참조를 붙잡고 있다는 누수 신호이므로, 한도를 끄는 대신 `.off()`나 `events.once(..., { signal })`로 리스너를 회수해야 OOM을 막을 수 있습니다.
> * **Q. 루프 지연 감시 `setInterval`에 `.unref()`를 호출하고, 작은 JSON까지 `worker_threads`로 넘기지 않는 이유는 무엇인가요?**
>   **A.** `.unref()`를 호출해야 프로세스 종료 시 모니터링 타이머가 Graceful Shutdown을 붙잡지 않으며, `1~2ms`짜리 작은 JSON은 Worker 전달 시 Structured Clone 직렬화 오버헤드가 더 커 처리량이 떨어지므로 입구 바디 상한(`100kb`)으로 방어하고 수십 ms 이상 작업만 오프로딩합니다.

---

## 구획 3. 비동기 I/O 위임, 스트림 백프레셔, 멀티코어 확장 (`2.1 → 3.0`)

Chapter 1에서 우리는 **"유일한 V8 메인 스레드를 절대 멈추게 하지 마라"**는 대원칙을 확인했습니다. 하지만 여기서 백엔드 입문자라면 당연히 품게 되는 세 가지 물리적 의문이 남습니다.

1. *"OS 커널이 비동기 처리를 지원하지 않는 디스크 파일 읽기나 무거운 암호화 연산은 누가 대신 처리하는가?"*
2. *"클라이언트에게 `2GB`짜리 동영상이나 대용량 CSV를 내려줄 때, 파일을 변수에 담으면 왜 서버 메모리가 터지는가?"*
3. *"서버 컴퓨터의 CPU가 8코어인데 Node.js가 스레드 1개만 쓴다면, 나머지 7개 코어는 놀고 있는 것 아닌가?"*

Chapter 2에서는 단일 스레드의 물리적 한계를 돌파하는 세 가지 핵심 메커니즘인 **libuv 스레드풀**, **스트림 백프레셔(Backpressure)**, 그리고 **멀티프로세스·멀티스레드 확장(`child_process`, `cluster`, `worker_threads`)**을 바닥 원리부터 NestJS 실전 패턴까지 연결합니다.

---

<a id="libuv-threadpool-dns-lookup-vs-resolve"></a>
### `2.1` 시스템 콜의 두 얼굴과 libuv 스레드풀 경합 (`dns.lookup` vs `dns.resolve`)

**백엔드 기초 — 블로킹 vs 논블로킹 시스템 콜:**
애플리케이션 프로세스는 하드웨어(네트워크 랜카드, SSD 디스크)에 직접 접근할 권한이 없습니다. 반드시 OS 커널이 제공하는 함수인 **시스템 콜(System Call)**을 호출해 작업을 부탁해야 합니다. 이때 커널이 제공하는 시스템 콜은 두 종류로 나뉩니다.

* **논블로킹(Non-blocking) 비동기 시스템 콜:** 네트워크 TCP 소켓이 대표적입니다. libuv가 커널의 `epoll`(리눅스)이나 `kqueue`(macOS)에 소켓 FD를 등록해 두면, 스레드를 전혀 쓰지 않고도 수만 개의 소켓을 감시하다가 데이터가 도착했을 때만 알림을 받을 수 있습니다.
* **블로킹(Blocking) 동기 시스템 콜:** 반면 OS의 로컬 파일시스템(`fs`) 작업이나 전통적인 C 표준 라이브러리의 도메인 주소 조회 함수 등은 커널 차원의 완전한 논블로킹 인터페이스가 없거나 플랫폼마다 불완전합니다. 호출한 스레드가 결과가 나올 때까지 그 자리에서 멈춰 기다려야만 합니다.

만약 V8 메인 스레드가 이런 블로킹 시스템 콜을 직접 호출하면 이벤트 루프 전체가 정지합니다. 이를 막기 위해 libuv는 프로세스 뒤편에 **기본 4개의 워커 스레드로 구성된 내부 C 스레드풀(libuv Threadpool)**을 미리 띄워 두고, 메인 스레드 대신 이 스레드들이 블로킹 작업을 수행하게 만든 뒤 완료 시점에만 Poll 단계로 결과를 돌려줍니다.

문제는 이 내부 스레드풀의 기본 크기가 **단 4개**뿐이며, 서로 전혀 관계없어 보이는 작업들이 이 4개의 슬롯을 **공유(경합)**한다는 점입니다. 특히 실무에서 외부 결제·파트너 API를 `fetch`나 `axios`로 호출할 때 무심코 쓰는 기본 DNS 조회 방식이 스레드풀 고갈과 만나면 서버 전체에 연쇄 타임아웃 장애를 일으킵니다.

Node.js의 비동기 API는 내부적으로 **커널 직접 위임 경로**와 **libuv 스레드풀 위임 경로**로 엄격히 갈립니다.

| 실행 경로 | 해당되는 Node.js 핵심 작업 | 스레드풀 점유 여부 및 특징 |
| :--- | :--- | :--- |
| **OS 커널 직접 처리 (`epoll`/`kqueue`)** | TCP/HTTP 소켓(`net`, `http`, `https`), **`dns.resolve*()`** | **미점유.** `dns.resolve*`는 C 라이브러리(`c-ares`)를 통해 UDP 소켓으로 네임서버에 직접 비동기 질의함(단, 로컬 `/etc/hosts` 파일은 읽지 않음). |
| **libuv 스레드풀 위임 (기본 4개)** | 모든 비동기 파일 작업(`fs.*`), **`dns.lookup()`**, CPU 집약 암호화(`crypto.pbkdf2`, `scrypt`, `randomFill`), 압축(`zlib.*`) | **점유.** `dns.lookup()`은 OS의 블로킹 C 함수인 `getaddrinfo(3)`를 내부 스레드에서 호출하므로 슬롯 1개를 차지함(`/etc/hosts` 및 `nsswitch.conf` 규칙 준수). |

`http.request`나 내장 `fetch`(Undici)로 도메인 주소(`[https://api.partner.com](https://api.partner.com)`)를 호출하면 Node.js는 기본적으로 **`dns.lookup()`**을 먼저 실행합니다. 즉, 네트워크 통신 자체는 커널이 처리하지만 **통신 직전의 도메인 → IP 변환 단계는 4개짜리 스레드풀 줄을 서야 한다**는 뜻입니다.

이를 방어하기 위해 프로덕션에서는 두 가지 조치를 결합합니다.
1. 프로세스 기동 시 환경변수 **`UV_THREADPOOL_SIZE`**를 코어 수에 맞춰 확장합니다(최대 1024까지 가능하나, 반드시 **첫 번째 스레드풀 작업이 실행되기 전**인 프로세스 시작 시점에 주입해야 적용됩니다). 특히 ESM(`import`) 환경에서는 코드 내부의 `process.env.UV_THREADPOOL_SIZE = '8'`보다 먼저 다른 모듈이 `fs`나 `crypto`를 초기화해 버릴 수 있으므로 실행 명령줄이나 컨테이너 환경변수로 주입하는 것이 안전합니다.
2. 외부 API 호출이 잦은 NestJS HTTP 클라이언트에는 스레드풀을 거치지 않는 `dns.resolve4` 기반 조회나 DNS 캐싱 에이전트를 구성합니다.

```typescript
// [실행 환경 설정 권장] Dockerfile 또는 실행 스크립트에서 시작 전 주입
// UV_THREADPOOL_SIZE=8 node dist/main.js

import { Injectable, OnModuleDestroy } from '@nestjs/common';
import dns from 'node:dns';
import { Agent, fetch as undiciFetch } from 'undici';

@Injectable()
export class ExternalApiClient implements OnModuleDestroy {
  private readonly resolver = new dns.Resolver();
  private readonly agent: Agent;

  constructor() {
    // 커스텀 lookup: OS getaddrinfo(스레드풀 점유) 대신 c-ares 비동기 UDP 질의 사용
    // 주의: 쿠버네티스 내부 서비스 디스커버리나 /etc/hosts 의존성이 없는 공인 도메인 호출에 적합
    this.agent = new Agent({
      connect: {
        lookup: (hostname, _options, callback) => {
          this.resolver.resolve4(hostname, (err, addresses) => {
            if (err || addresses.length === 0) {
              return callback(err ?? new Error(`No IPv4 record for ${hostname}`), '', 4);
            }
            callback(null, addresses[0], 4);
          });
        },
      },
    });
  }

  async getPartnerData<T>(url: string): Promise<T> {
    const res = await undiciFetch(url, {
      dispatcher: this.agent,
      signal: AbortSignal.timeout(3_000),
    });
    if (!res.ok) throw new Error(`Partner API HTTP ${res.status}`);
    return (await res.json()) as T;
  }

  async onModuleDestroy() {
    await this.agent.close();
  }
}
```

* **로그인 폭주가 결제 API와 파일 읽기를 죽이는 연쇄 장애:** 이벤트 오픈 직후 수백 명의 사용자가 동시에 로그인을 시도해 비밀번호 검증 함수인 `crypto.scrypt`(또는 `pbkdf2`)가 실행되면, 무거운 해시 연산들이 libuv 스레드풀 4개를 전부 점유합니다. 그 순간 같은 서버에서 실행 중이던 `fs.readFile`은 물론, `dns.lookup`으로 IP를 찾으려던 외부 결제 PG사 호출까지 스레드풀 대기열에 갇혀 일제히 `ETIMEDOUT` 또는 `EAI_AGAIN`(DNS 타임아웃) 장애를 일으킵니다.
* **`UV_THREADPOOL_SIZE` 확장의 트레이드오프:** 경합을 피하겠다고 `UV_THREADPOOL_SIZE=128`처럼 무작정 키우면, 물리적인 CPU 코어 수를 초과한 스레드들이 서로 코어를 빼앗으려 경쟁하면서 **OS 컨텍스트 스위칭 비용과 스레드 스택 메모리 오버헤드**만 급증해 오히려 해싱 처리 속도가 느려집니다. 따라서 스레드풀 크기는 할당된 컨테이너 CPU 코어 수(통상 `4~16` 사이)에 맞춰 조정하고, 외부 HTTP 클라이언트는 Keep-Alive 소켓 재사용 및 DNS 캐시/`dns.resolve`로 스레드풀 의존성을 덜어내는 것이 정석입니다.

> **실전 치트시트 (2.1절)**
> * **기술 인터뷰:** "`dns.lookup`과 `dns.resolve`의 차이와 libuv 스레드풀 고갈 시나리오를 설명해 보세요." → `dns.lookup`은 OS의 동기 `getaddrinfo`를 호출해 기본 4개 크기인 libuv 스레드풀을 점유하는 반면, `dns.resolve`는 `c-ares`로 커널 UDP 비동기 질의를 수행해 스레드풀을 쓰지 않습니다(단, `/etc/hosts` 무시). `crypto.scrypt`나 `zlib`, 느린 `fs` 작업이 스레드풀 4개를 모두 채우면 무관한 외부 API 호출의 `dns.lookup`까지 대기열에 막혀 연쇄 타임아웃이 발생합니다.
> * **라이브 코딩:** 파일 처리(`fs`)와 암호화(`crypto`), 압축(`zlib`)을 조합하는 과제를 구현할 때 `Sync` 접미사 함수(메인 스레드 정지)를 절대 쓰지 않는 것은 기본이고, 동시 실행 개수가 폭주하지 않도록 동시성 제한(Concurrency Limit)을 두어 스레드풀 포화를 예방하십시오.
> * **실무 운영:** `UV_THREADPOOL_SIZE`는 코드 안이 아니라 컨테이너 환경변수(`ENV UV_THREADPOOL_SIZE=8`)로 프로세스 기동 전에 선언해야 누락 없이 반영됩니다.

---

<a id="stream-backpressure-pipeline-vs-pipe"></a>
### `2.4` 버퍼링 vs 스트리밍과 Stream Backpressure (`pipeline` vs `pipe`)

**백엔드 기초 — 일괄 버퍼링(Buffering)과 스트리밍(Streaming)의 메모리 차이:**
서버가 디스크에 있는 `500MB`짜리 정산 내역 CSV 파일을 읽어 클라이언트에게 HTTP 응답으로 내려주는 상황을 생각해 봅시다.

* **버퍼링(Buffering) 방식 (`fs.readFile`):** 파일 전체(`500MB`)가 디스크에서 다 읽힐 때까지 기다렸다가 메모리(RAM) 한 공간에 통째로 올린 뒤 응답 소켓에 씁니다. 혼자 테스트할 때는 잘 돌아가지만, **동시에 10명만 다운로드 버튼을 눌러도 `500MB × 10 = 5GB`의 메모리가 순식간에 할당**되어 서버 프로세스가 메모리 초과(OOM)로 즉사합니다.
* **스트리밍(Streaming) 방식 (`fs.createReadStream`):** 파일을 한꺼번에 메모리에 올리지 않고, 작은 양동이(Chunk, 기본 수십 KB 단위)로 잘게 퍼서 읽는 즉시 네트워크 소켓으로 흘려보냅니다. 동시 접속자가 100명이어도 서버 메모리에는 각 사용자의 작은 양동이 크기만큼만 머물기 때문에 수십 MB의 메모리만으로 수백 GB의 데이터를 전송할 수 있습니다.

Node.js의 스트림은 역할에 따라 데이터를 생산하는 **Readable**(예: 파일 읽기 스트림, HTTP 요청 `req`), 데이터를 소비하는 **Writable**(예: 파일 쓰기 스트림, HTTP 응답 `res`), 그리고 중간에서 데이터를 압축·암호화해 변환하는 **Transform**(예: `zlib.createGzip()`)으로 나뉩니다.

스트리밍을 도입했다고 해서 모든 메모리 문제가 저절로 해결되는 것은 아닙니다. 서버의 NVMe SSD 디스크에서 파일을 읽어 들이는 속도(**생산자 Readable: 초당 `1,000MB`**)와 지하철 안에서 느린 모바일 네트워크로 다운로드받는 클라이언트의 수신 속도(**소비자 Writable: 초당 `1MB`**) 사이에는 거대한 속도 격차가 존재합니다. 생산자가 소비자의 소화 속도를 무시하고 디스크를 계속 읽어 밀어 넣으면, 보내지 못한 데이터 조각들이 결국 서버 메모리에 끝없이 쌓여 버퍼링 때와 똑같이 OOM으로 서버가 터집니다. 이 속도 차이를 자동 조절하는 브레이크 장치가 **백프레셔(Backpressure, 배압)**이며, 연결된 스트림 중 하나가 끊겼을 때 파일 디스크립터(FD) 누수를 막는 표준 도구가 **`stream.pipeline`**입니다.

1. **Backpressure의 정확한 작동 사이클**
   모든 Readable과 Writable 스트림은 내부에 임시 대기열 버퍼와 그 상한선 기준치인 **`highWaterMark`**(바이트 스트림 기본 `16KB`, 객체 단위인 `objectMode`에서는 객체 `16개` — 단, `fs.createReadStream`은 파일 I/O 효율을 위해 기본 `64KB` 사용)를 가집니다.
   * 생산자가 `const canContinue = writable.write(chunk)`를 호출해 데이터를 밀어 넣을 때, Writable 내부 버퍼에 쌓인 양이 `highWaterMark`에 도달하면 `write()`는 **`false`를 반환**합니다("내 양동이가 꽉 찼으니 그만 보내라"는 신호).
   * 정상적인 스트림 연결에서는 이 `false` 신호를 받는 즉시 `readable.pause()`를 호출해 디스크 읽기를 일시 중지합니다.
   * 이후 클라이언트가 데이터를 다 받아가서 Writable 버퍼가 다시 비워지면 Writable이 **`'drain'` 이벤트**를 발생시키고, 이를 신호 삼아 `readable.resume()`으로 읽기를 안전하게 재개합니다.

2. **왜 `.pipe()`는 위험하고 `stream.pipeline()`이 필수인가**
   과거에 널리 쓰이던 `readable.pipe(gzip).pipe(res)` 메서드는 위에서 설명한 `pause`/`resume`과 `drain` 백프레셔 연결은 자동으로 처리해 줍니다. 하지만 **치명적인 결함**이 있습니다 — 중간에 클라이언트가 브라우저 탭을 닫아 HTTP 응답 소켓(`res`)이 비정상 종료되거나 압축 도중 에러가 발생해도, **앞단에 연결된 `fs.createReadStream`을 자동으로 닫아(`destroy`)주지 않습니다**. 열린 채 방치된 파일 스트림은 OS의 파일 디스크립터(FD)를 영구 점유하게 됩니다.
   반면 `node:stream/promises`의 **`pipeline()`**은 체인 내 어느 한 곳에서든 에러나 연결 단절(Premature Close)이 발생하는 즉시 **연결된 모든 스트림에 에러를 전파하고 `destroy()`를 호출해 FD와 버퍼 메모리를 완벽하게 회수**합니다.

NestJS 컨트롤러에서 대용량 파일을 실시간 Gzip 압축 스트리밍으로 내려줄 때는 프레임워크의 기본 직렬화를 거치지 않고 `@Res()`와 `pipeline()`을 직결합니다.

```typescript
import { Controller, Get, Param, Res } from '@nestjs/common';
import type { Response } from 'express';
import fs from 'node:fs';
import zlib from 'node:zlib';
import { pipeline } from 'node:stream/promises';
import { resolveSafeLocalPath } from '../common/path.util.js';

@Controller('reports')
export class ReportsController {
  @Get(':fileName/download')
  async downloadCompressedReport(
    @Param('fileName') fileName: string,
    @Res() res: Response,
  ): Promise<void> {
    const safePath = resolveSafeLocalPath(
      new URL(`./exports/${encodeURIComponent(fileName)}.csv`, import.meta.url),
    );

    res.setHeader('Content-Type', 'text/csv; charset=utf-8');
    res.setHeader('Content-Encoding', 'gzip');
    res.setHeader('Content-Disposition', `attachment; filename="${encodeURIComponent(fileName)}.csv.gz"`);

    try {
      // Readable(파일) -> Transform(Gzip) -> Writable(HTTP 소켓 응답)
      // 백프레셔 자동 제어 + 클라이언트 다운로드 취소 시 파일 FD 즉시 회수 보장
      await pipeline(
        fs.createReadStream(safePath, { highWaterMark: 64 * 1024 }),
        zlib.createGzip(),
        res,
      );
    } catch (err: unknown) {
      // 클라이언트가 다운로드 도중 창을 닫아 발생한 ERR_STREAM_PREMATURE_CLOSE 포함 안전 정리 완료
      if (!res.headersSent) {
        res.status(500).json({ code: 'REPORT_STREAM_FAILED' });
      }
    }
  }
}
```

만약 DB 커서(Cursor) 데이터를 직접 커스텀 루프로 응답 소켓에 써 내려가야 한다면, `res.write()`의 반환값을 직접 검사해 `'drain'`을 기다리는 수동 백프레셔 코드를 작성할 줄 알아야 합니다.

```typescript
import { once } from 'node:events';
import type { Writable } from 'node:stream';

export async function writeRowWithBackpressure(stream: Writable, line: string): Promise<void> {
  const canContinue = stream.write(line);
  if (!canContinue) {
    // 버퍼가 highWaterMark를 넘었으므로 비워질 때까지 비동기 대기 (이때 close 에러도 함께 감시)
    await once(stream, 'drain');
  }
}
```

* **`.pipe()` 방치로 인한 `EMFILE: too many open files` 전면 장애:** 대용량 파일 다운로드 API를 `fs.createReadStream(path).pipe(res)`로 짜 두면, 사용자가 다운로드 시작 직후 취소하기를 수백~수천 번 반복했을 때 닫히지 않은 파일 FD가 OS 프로세스당 열 수 있는 최대 FD 한도(`ulimit -n`, 기본 1024개 등)를 가득 채웁니다. 이 한도에 닿는 순간 서버는 파일뿐만 아니라 **새로운 클라이언트 TCP 연결 소켓(이 역시 FD임)조차 열지 못해 모든 API가 마비**됩니다.
* **`highWaterMark` 튜닝 트레이드오프:** `highWaterMark`를 크게 잡으면(예: `256KB`) 시스템 콜 호출 횟수가 줄어 단일 스트림의 처리량(Throughput)은 올라가지만 동시 접속자당 점유 메모리가 커집니다. 반대로 너무 작게 잡으면 메모리는 아끼지만 `pause`/`drain` 전환과 시스템 콜이 빈번해져 CPU 오버헤드가 늘어나므로, 동시 스트리밍 요청 수와 컨테이너 메모리 예산에 맞춰 조절해야 합니다.

> **실전 치트시트 (3.0절)**
> * **기술 인터뷰:** "Stream의 Backpressure 동작 원리와 `.pipe()` 대신 `stream.pipeline()`을 써야 하는 이유는?" → 소비 속도가 생산 속도보다 느려 Writable 내부 버퍼가 `highWaterMark`를 넘으면 `write()`가 `false`를 반환해 읽기를 멈추고, 버퍼가 비워져 `drain` 이벤트가 발생할 때 재개하는 흐름 제어 메커니즘입니다. `.pipe()`는 스트림 한쪽에 에러나 연결 종료가 발생해도 나머지 스트림을 자동 `destroy`하지 않아 파일 디스크립터(`EMFILE`) 누수를 유발하므로, 에러 전파와 전체 자원 해제를 보장하는 `pipeline()`을 사용해야 합니다.
> * **라이브 코딩:** "100만 줄짜리 로그 파일을 읽어 특정 조건만 필터링해 응답/저장하라"는 문제가 나오면 절대 `readFileSync`나 `.split('\n')`을 쓰지 말고, `readline.createInterface({ input: fs.createReadStream(...) })`의 `for await (const line of rl)`과 `pipeline` 조합을 사용하십시오.
> * **실무 운영:** 스트림 전송 중 이미 첫 청크가 나가 HTTP 헤더가 전송된 뒤(`res.headersSent === true`)에 에러가 터지면 상태 코드를 `500`으로 바꿀 수 없으므로, `catch` 블록에서 반드시 `!res.headersSent` 여부를 먼저 확인하십시오.

---

<a id="child-process-spawn-exec-shell-injection"></a>
### `2.7` 외부 프로세스 실행(`spawn`, `exec`, `fork`)과 셸 인젝션 방지

**백엔드 기초 — 자식 프로세스 생성과 좀비·고아 프로세스:**
백엔드 서버를 운영하다 보면 Node.js 코드만으로는 처리하기 어려운 외부 네이티브 프로그램(동영상 인코딩용 `ffmpeg`, 이미지 변환기, PDF 생성기 등)을 실행해야 할 때가 있습니다. 이때 OS는 현재 실행 중인 Node.js 프로세스(부모 프로세스) 아래에 별도의 메모리 공간을 가진 **자식 프로세스(Child Process)**를 띄웁니다.

프로세스 생명주기에서 반드시 알아야 할 두 가지 비정상 상태가 있습니다.
* **좀비 프로세스(Zombie Process):** 자식 프로세스가 실행을 마치고 죽었음에도, 부모 프로세스가 OS 시스템 콜(`wait`/`waitpid`)을 통해 자식의 종료 상태 코드(Exit Code)를 회수해 가지 않아 OS 프로세스 테이블(PCB)에 껍데기 항목만 남아 PID 번호를 낭비하는 상태입니다.
* **고아 프로세스(Orphan Process):** 자식이 아직 돌고 있는데 부모 프로세스가 먼저 종료되어 버린 상태로, 리눅스에서는 최상위 프로세스인 **PID 1(`init` 또는 컨테이너 엔트리포인트)**이 이 자식을 입양해 뒷정리를 맡게 됩니다(이 개념은 추후 Chapter 10의 Docker PID 1 설계에서 결정적 역할을 합니다).

Node.js 내장 `node:child_process` 모듈은 외부 프로그램을 실행하는 네 가지 비동기 함수(`spawn`, `exec`, `execFile`, `fork`)를 제공합니다. 이 함수들의 내부 실행 경로 차이를 모르고 편의성 때문에 `exec()`에 사용자 입력값을 이어 붙여 호출하면, 공격자 단 한 줄의 문자열에 서버 전체 제어권이 털리는 **명령어 인젝션(Command Injection)** 사고와 버퍼 초과 크래시가 발생합니다.

네 가지 함수는 **셸(`/bin/sh`) 경유 여부**, **입출력 처리 방식(스트림 vs 버퍼링)**, **IPC 통신 채널 유무**로 정확히 구분됩니다.

| 함수 | 셸(`/bin/sh`) 실행 | 출력(stdout) 처리 방식 | 핵심 특징 및 실전 선택 기준 |
| :--- | :---: | :--- | :--- |
| **`exec(cmd)`** | **실행함 (`true`)** | 메모리에 **버퍼링** (`maxBuffer` 기본 `1MB` 초과 시 에러) | 파이프(`\|`), 리다이렉션(`>`) 등 셸 문법 해석 가능. **사용자 입력 결합 시 치명적 Command Injection 발생.** |
| **`execFile(bin, args)`** | **안 함 (`false`)** | 메모리에 **버퍼링** (`maxBuffer` 한도 존재) | OS 커널 `execve`에 실행 파일과 인자 배열을 직결해 **셸 인젝션을 차단.** 출력 크기가 작은 단발성 바이너리 실행의 **1순위 표준.** |
| **`spawn(bin, args)`** | **안 함 (`false` 기본)** | **Stream**으로 실시간 전달 (용량 제한 없음) | 인자 배열 직결로 안전하며, 수백 MB 이상의 대용량 표준 입출력(예: 실시간 동영상/이미지 파이프라인) 처리에 사용. |
| **`fork(modulePath)`** | **안 함** | Node.js 전용 **IPC 채널** 연결 | 새로운 V8 엔진 기반 Node.js 자식 프로세스를 띄우고 `.send()` / `.on('message')`로 JSON/핸들을 주고받음. |

왜 `exec`는 위험하고 `execFile`/`spawn`은 안전할까요?
만약 사용자가 업로드한 파일명 `inputName`을 받아 ``exec(`convert ${inputName} out.png`)``를 실행할 때 공격자가 파일명을 `"photo.jpg; cat /etc/passwd"`로 보내면, 중간에 뜬 `/bin/sh` 셸이 세미콜론(`;`)을 **'앞 명령 끝내고 새 명령어를 실행하라'는 제어 문자**로 해석해 버립니다.
반면 `execFile('convert', [inputName, 'out.png'])`처럼 `shell: false`(기본값) 상태에서 **인자 배열**로 넘기면, 셸 자체가 뜨지 않고 OS 커널이 배열의 첫 번째 요소를 단순히 `'photo.jpg; cat /etc/passwd'`라는 이름의 **통짜 문자열 파일명 인자 1개**로만 취급하므로 명령어 실행이 구조적으로 불가능해집니다.

NestJS 서비스에서 외부 바이너리를 호출할 때는 비동기 `execFile`에 **인자 배열**과 **`timeout`(또는 `AbortSignal`)**을 강제합니다.

```typescript
import { Injectable } from '@nestjs/common';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';

const execFileAsync = promisify(execFile);

@Injectable()
export class ThumbnailService {
  async resizeImage(sourceFilePath: string, targetFilePath: string): Promise<void> {
    // 1) execSync 같은 동기 함수 절대 금지 (이벤트 루프 전체 정지)
    // 2) shell: false 기본값 유지 + 인자 배열 전달로 셸 메타문자(; | && ` $()) 인젝션 방지
    // 3) 외부 프로세스 무한 행(Hang) 방지를 위해 timeout 또는 AbortSignal 필수 지정
    await execFileAsync(
      'convert',
      [sourceFilePath, '-resize', '50%', targetFilePath],
      {
        timeout: 5_000,
        maxBuffer: 2 * 1024 * 1024, // 표준 출력/에러 버퍼 상한 2MB 명시
      },
    );
  }
}
```

* **HTTP 요청 경로 내 `execSync` / `spawnSync` 호출로 인한 서버 정지:** 입문자들이 `async/await` 처리를 피하려고 `execSync('convert ...')`를 컨트롤러나 서비스에서 부르면, 외부 이미지 변환 프로그램이 2초 동안 도는 내내 **Node.js 메인 스레드 전체가 멈춰 다른 모든 API 요청이 먹통**이 됩니다. 동기 메서드는 서버 기동 전 CLI 스크립트 외에는 절대 사용해서는 안 됩니다.
* **`execFile` 버퍼링 vs `spawn` 스트리밍 트레이드오프:** `execFile`은 Promise 하나로 최종 문자열 결과를 깔끔하게 받아 처리하기 편하지만, 외부 프로그램이 수십 MB의 결과를 stdout으로 쏟아내면 `ERR_CHILD_PROCESS_STDIO_MAXBUFFER` 에러를 내며 죽습니다. 따라서 상태 메시지 정도만 출력하는 작업에는 `execFile`을 쓰고, 변환된 바이너리 데이터 자체를 stdout으로 뽑아내는 작업에는 `spawn`의 `child.stdout` Readable 스트림을 `pipeline`에 연결해 사용합니다.

> **실전 치트시트 (2.7절)**
> * **기술 인터뷰:** "`child_process`의 `spawn`, `exec`, `execFile`, `fork` 차이와 Command Injection 방어법을 설명하세요." → `exec`는 `/bin/sh` 셸을 띄워 명령 문자열을 실행하고 출력을 버퍼링하므로 사용자 입력 결합 시 셸 인젝션과 `maxBuffer` 초과 위험이 큽니다. 인젝션을 차단하려면 셸 없이 OS `execve`에 인자 배열을 직접 넘기는 `execFile`(소량 출력 버퍼링)이나 `spawn`(대용량 스트림 처리)을 `shell: false` 상태로 사용해야 하며, `fork`는 IPC 채널이 내장된 Node.js 전용 자식 프로세스를 생성합니다.
> * **라이브 코딩:** 외부 CLI 도구를 래핑하는 요구사항이 주어지면 `promisify(execFile)` + 인자 배열(`[arg1, arg2]`) + `{ timeout: 5000 }` 3종 세트를 즉시 작성하십시오.
> * **실무 운영:** `spawn`에 `{ shell: true }` 옵션을 켜는 순간 인자 배열을 쓰더라도 다시 셸 해석기를 거치게 되어 인젝션 방어가 무력화되므로 절대 활성화하지 마십시오.

---

<a id="cluster-vs-worker-threads"></a>
### `3.0` 동시성 vs 병렬성: `cluster` 모듈과 `worker_threads` 선택 기준

**백엔드 기초 — 동시성(Concurrency)과 병렬성(Parallelism)의 구분:**
백엔드 면접에서 가장 자주 혼동하는 두 개념을 명확히 분리해야 멀티코어 아키텍처를 올바르게 설계할 수 있습니다.

* **동시성(Concurrency — 논리적 교차 처리):** 요리사 **1명(단일 코어)**이 찌개 냄비를 불에 올려두고 끓기를 기다리는 시간(I/O 대기) 동안 놀지 않고 옆 도마에서 야채를 써는 방식입니다. Node.js 이벤트 루프는 스레드 1개만으로 수만 개의 네트워크 요청을 겹쳐서 처리하는 **최고 수준의 I/O 동시성**을 가집니다.
* **병렬성(Parallelism — 물리적 동시 실행):** 요리사 **8명(8개 CPU 코어)**이 각자 칼을 들고 **같은 시각(1ns 단위)에 동시에** 야채 8박스를 써는 방식입니다. 아무리 이벤트 루프가 빨라도 단일 Node.js 프로세스의 V8 메인 스레드는 한 번에 **오직 CPU 코어 1개(최대 사용률 100%)**만 쓸 수 있습니다.

따라서 8코어 서버의 나머지 7개 코어까지 모두 끌어다 쓰거나, `200ms`짜리 무거운 CPU 연산(이미지 리사이징, 대용량 엑셀 파싱, 복잡한 암호화)을 메인 이벤트 루프 밖에서 물리적으로 동시에 돌리려면 **프로세스를 복제(`cluster`)**하거나 **스레드를 추가(`worker_threads`)**해야 합니다.

Node.js는 멀티코어 활용을 위해 프로세스 기반의 **`cluster`** 모듈과 스레드 기반의 **`worker_threads`** 모듈을 모두 제공합니다. 둘 다 여러 CPU 코어를 쓰게 해 주지만, **메모리 공유 방식과 장애 격리(Blast Radius) 특성**이 정반대여서 용도를 거꾸로 선택하면 직렬화 병목에 빠지거나 스레드 하나의 오류가 전체 서버 프로세스를 즉사시키는 참사가 벌어집니다.

두 아키텍처의 내부 구조 차이를 정확히 대조해 보겠습니다.

| 비교 항목 | `cluster` 모듈 (멀티 프로세스) | `worker_threads` 모듈 (멀티 스레드) |
| :--- | :--- | :--- |
| **기반 메커니즘** | 내부적으로 `child_process.fork()`를 호출해 **독립된 OS 프로세스**들을 복제 | **단일 OS 프로세스 내부**에 추가 OS 스레드들을 생성 |
| **V8 & 이벤트 루프** | 프로세스마다 완전히 분리된 V8 엔진, 독립 메모리 공간, 개별 libuv 루프 보유 | 스레드마다 독립된 **V8 Isolate**와 개별 libuv 루프를 띄우되 프로세스 주소 공간은 공유 |
| **통신 및 메모리 공유** | `NODE_CHANNEL_FD` 기반 IPC 채널(Unix Domain Socket / Windows Named Pipe)로 메시지 직렬화 전송 (메모리 공유 불가) | `MessageChannel` 구조적 복제(Structured Clone)뿐만 아니라 **`SharedArrayBuffer` + `Atomics`로 제로 카피(Zero-copy) 메모리 직접 공유 가능** |
| **네트워크 포트 분산** | 마스터 프로세스가 단일 포트(예: `3000`)를 열고, 수신 소켓을 워커 프로세스들에 기본 **Round-Robin**으로 고르게 분배(Windows 제외, OS 스케줄러 편중 방지) | 메인 스레드가 HTTP 요청을 받고 무거운 연산 함수만 워커 스레드 풀에 위임 |
| **장애 격리 수준** | **높음.** 워커 프로세스 1개가 크래시/OOM으로 죽어도 다른 워커는 정상 동작하며 마스터가 새 워커를 즉시 재실행(`fork`) | **낮음.** 워커 스레드 1개에서 네이티브 애드온 세그폴트나 프로세스 전체 OOM 발생 시 **같은 프로세스의 모든 스레드가 함께 즉사** |
| **생성 비용 및 최적 용도** | 무거움(수십 MB 메모리 복제). **멀티코어 무상태(Stateless) HTTP API 서버 수평 확장용** | 가벼움. **단일 서버 내 CPU 집약 작업(암호화, 파싱, 이미지/행렬 연산) 오프로딩용** |

실무 NestJS 백엔드(특히 Docker/Kubernetes 환경)에서는 HTTP 트래픽 확장을 Node.js 내부 `cluster` 모듈 대신 **컨테이너 오케스트레이터의 레플리카(Pod 4개 실행, 각 Pod는 1코어 단일 프로세스)**에 맡겨 프로세스 격리를 달성하고, 애플리케이션 코드 안에서는 CPU 집약 작업이 필요할 때 **미리 띄워 둔 고정 크기 `worker_threads` 풀**에 작업을 위임하는 패턴이 표준입니다. 요청이 올 때마다 `new Worker()`를 매번 새로 생성하면 V8 Isolate 부트스트랩 비용(수십 ms)이 배보다 배꼽이 더 커지기 때문입니다.

아래는 단일 파일로도 동작 원리를 명확히 검증할 수 있는 NestJS용 경량 라운드로빈 **Worker Thread Pool** 구현 패턴입니다.

```typescript
import { Injectable, OnModuleDestroy, OnModuleInit } from '@nestjs/common';
import { Worker } from 'node:worker_threads';
import os from 'node:os';

interface PendingTask<T> {
  resolve: (value: T) => void;
  reject: (reason?: unknown) => void;
}

@Injectable()
export class CpuWorkerPool implements OnModuleInit, OnModuleDestroy {
  private readonly workers: Worker[] = [];
  private readonly inflight = new Map<number, PendingTask<unknown>>();
  private nextTaskId = 1;
  private rrIndex = 0;

  // CPU 코어 수만큼 워커 스레드를 부트스트랩 시점에 미리 풀링 (매 요청 생성 오버헤드 제거)
  private readonly poolSize = Math.max(2, os.availableParallelism() - 1);

  onModuleInit() {
    const workerScriptUrl = new URL('./cpu-task.worker.js', import.meta.url);
    for (let i = 0; i < this.poolSize; i++) {
      this.spawnWorker(i, workerScriptUrl);
    }
  }

  private spawnWorker(slot: number, scriptUrl: URL) {
    const worker = new Worker(scriptUrl);

    worker.on('message', (msg: { taskId: number; result?: unknown; error?: string }) => {
      const pending = this.inflight.get(msg.taskId);
      if (!pending) return;
      this.inflight.delete(msg.taskId);
      msg.error ? pending.reject(new Error(msg.error)) : pending.resolve(msg.result);
    });

    worker.on('error', (err) => {
      // 비정상 크래시 시 해당 워커 슬롯 재생성
      console.error(`[CpuWorkerPool] Worker ${slot} error:`, err);
    });

    this.workers[slot] = worker;
  }

  runTask<TPayload, TResult>(payload: TPayload): Promise<TResult> {
    const taskId = this.nextTaskId++;
    const worker = this.workers[this.rrIndex++ % this.workers.length];

    return new Promise<TResult>((resolve, reject) => {
      this.inflight.set(taskId, { resolve: resolve as (v: unknown) => void, reject });
      // 대용량 ArrayBuffer를 넘길 때는 두 번째 인자 transferList나 SharedArrayBuffer를 활용해 복사 비용 제거
      worker.postMessage({ taskId, payload });
    });
  }

  async onModuleDestroy() {
    await Promise.all(this.workers.map((w) => w.terminate()));
  }
}
```

워커 스크립트(`cpu-task.worker.ts`) 내부는 메인 스레드의 이벤트 루프와 완전히 분리된 자체 V8 Isolate에서 실행됩니다.

```typescript
import { parentPort } from 'node:worker_threads';

if (!parentPort) throw new Error('Must be executed inside worker_threads');

parentPort.on('message', ({ taskId, payload }: { taskId: number; payload: { n: number } }) => {
  try {
    // 메인 스레드의 HTTP Poll 단계를 전혀 방해하지 않고 별도 CPU 코어에서 무거운 연산 수행
    const fib = (n: number): number => (n <= 1 ? n : fib(n - 1) + fib(n - 2));
    parentPort!.postMessage({ taskId, result: fib(payload.n) });
  } catch (err) {
    parentPort!.postMessage({ taskId, error: err instanceof Error ? err.message : String(err) });
  }
});
```

* **워커 스레드 내 세그폴트·OOM의 전염성:** C++ 네이티브 바인딩 이미지 라이브러리(예: 손상된 이미지 처리 중 세그멘테이션 폴트 발생)를 `worker_threads`에서 돌리다가 크래시가 터지면, 같은 OS 프로세스에 속한 메인 스레드와 진행 중이던 수백 개의 정상 HTTP 요청도 그 즉시 동반 사망합니다. 이처럼 크래시 위험이 있는 외부/네이티브 작업은 격리 수준이 높은 별도 자식 프로세스(`execFile`/`fork`)나 독립 마이크로서비스 워커로 떼어내는 편이 안전합니다.
* **단독 VM 배포 vs Kubernetes 컨테이너 배포의 `cluster` 선택 기준:** 단일 EC2 가상머신(8 vCPU)에 Docker 없이 Node.js를 직접 띄운다면 `cluster`(또는 PM2 클러스터 모드)로 8개 워커 프로세스를 띄워야 모든 코어를 활용합니다. 반면 Kubernetes 환경에서 컨테이너 하나 안에 `cluster`로 프로세스 8개를 또 복제하면 메모리 산정과 Graceful Shutdown 시그널 관리가 꼬이므로, **컨테이너당 단일 Node.js 프로세스(1 vCPU 할당) 원칙**을 지키고 Pod 개수를 수평 확장(HPA)하는 것이 현대 클라우드 운영의 표준입니다.

> **실전 치트시트 (3.0절)**
> * **기술 인터뷰:** "`cluster` 모듈과 `worker_threads`의 아키텍처 차이와 실무 선택 기준은 무엇인가요?" → `cluster`는 `fork()`로 독립 프로세스와 별도 메모리 공간을 복제해 마스터가 Round-Robin으로 소켓 부하를 분산하므로 프로세스 간 장애 격리가 보장됩니다. 반면 `worker_threads`는 단일 프로세스 내 독립 V8 Isolate 스레드를 띄워 `SharedArrayBuffer`로 제로 카피 메모리 공유가 가능하지만 프로세스 크래시·OOM 시 전체가 함께 죽습니다. 따라서 HTTP 서버 멀티코어 확장에는 `cluster`(또는 컨테이너 레플리카)를, CPU 집약 연산 오프로딩에는 `worker_threads` 풀을 선택합니다.
> * **라이브 코딩:** CPU 바운드 함수를 워커 스레드로 분리할 때 API 호출마다 `new Worker()`를 생성하면 스레드 기동 오버헤드로 오히려 느려지므로, 반드시 초기화 시점에 코어 수(`os.availableParallelism()`) 기반 고정 풀(Pool)을 만들거나 `piscina` 같은 검증된 스레드풀 구조를 설명·적용하십시오.
> * **실무 운영:** `worker.postMessage(hugeObject)`에 수십 MB짜리 일반 JS 객체를 넘기면 메인 스레드에서 직렬화(Structured Clone)하느라 결국 이벤트 루프가 블로킹됩니다. 대용량 바이너리는 `Uint8Array`의 `buffer` 소유권을 이전(`transferList`)하거나 `SharedArrayBuffer`를 사용하십시오.

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **libuv 스레드풀과 DNS 조회** | `fs.*`, `crypto.scrypt`/`pbkdf2`, `zlib.*`, `dns.lookup()`(`getaddrinfo`)은 기본 4개 크기 libuv 스레드풀을 공유하고, `dns.resolve*()`는 `c-ares` UDP로 스레드풀을 거치지 않음 | 로그인 폭주로 `crypto.scrypt`가 스레드풀 4개를 점유하면 무관한 파일 읽기·외부 API `dns.lookup`까지 막혀 `ETIMEDOUT`/`EAI_AGAIN` 연쇄 장애가 발생함 | 기동 전 환경변수로 `UV_THREADPOOL_SIZE`를 코어 수에 맞춰(`4~16`) 주입하고, 공인 도메인 호출엔 `dns.resolve4` 커스텀 lookup·Keep-Alive를 적용함 |
| **스트림 Backpressure와 `pipeline`** | Writable 버퍼가 `highWaterMark`(바이트 `16KB`, `fs` 읽기 `64KB`)를 넘으면 `write()`가 `false`를 반환해 `pause()`하고, 비워져 `'drain'`이 오면 `resume()`함 | `fs.readFile` 동시 버퍼링은 OOM을 일으키고, `.pipe()`는 클라이언트 조기 종료 시 앞단 스트림을 `destroy`하지 않아 FD 누수(`EMFILE`)로 전체 소켓 수락이 마비됨 | `node:stream/promises`의 `pipeline()`으로 에러 전파와 전체 `destroy()`를 보장하고, 커스텀 쓰기는 `once(stream, 'drain')`, 에러 응답은 `!res.headersSent`를 확인함 |
| **외부 프로세스 실행과 인젝션** | `exec`는 `/bin/sh` 셸을 띄워 `maxBuffer`(기본 `1MB`)로 버퍼링하며, `execFile`/`spawn`은 기본 `shell: false`로 인자 배열을 커널 `execve`에 직결함 | `exec()` 문자열에 사용자 입력을 결합하면 셸 메타문자로 Command Injection이 발생하고, `execSync`는 이벤트 루프를 정지시키며, 대량 출력은 `maxBuffer` 초과 에러를 냄 | 소량 출력엔 `promisify(execFile)` + 인자 배열 + `timeout`/`maxBuffer`, 대용량 바이너리엔 `spawn` + `pipeline`을 쓰며 `{ shell: true }`를 금지함 |
| **`cluster` vs `worker_threads`** | `cluster`는 `fork()`로 독립 프로세스·메모리를 복제해 Round-Robin 분배하고, `worker_threads`는 단일 프로세스 내 독립 V8 Isolate 스레드로 `SharedArrayBuffer` 공유가 가능함 | `worker_threads` 내 네이티브 세그폴트나 OOM은 전체 프로세스를 동반 종료시키며, 매 요청 `new Worker()` 생성이나 대용량 객체 `postMessage`는 직렬화·기동 병목을 유발함 | HTTP 확장은 K8s 컨테이너당 단일 프로세스(Pod 레플리카) 또는 단독 VM `cluster`에 맡기고, CPU 연산은 고정 크기 `worker_threads` 풀 + `transferList`/`SharedArrayBuffer`로 오프로딩함 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `dns.lookup`과 `dns.resolve`의 차이 및 libuv 스레드풀 고갈이 외부 API 타임아웃으로 번지는 이유는 무엇인가요?**
>   **A.** `dns.lookup`은 블로킹 C 함수 `getaddrinfo`를 쓰기 위해 기본 4개뿐인 libuv 스레드풀을 점유하므로 `crypto.scrypt`나 `fs` 작업이 풀을 채우면 외부 API의 DNS 조회까지 대기열에 갇혀 타임아웃이 나며, 반면 `dns.resolve`는 `c-ares` 비동기 UDP 질의로 스레드풀을 점유하지 않는 대신 `/etc/hosts`를 읽지 않습니다.
> * **Q. `.pipe()` 대신 `stream.pipeline()`을 사용해야 하는 결정적 이유는 무엇인가요?**
>   **A.** `.pipe()`는 백프레셔(`pause`/`drain`)는 연결해 주지만 다운로드 도중 클라이언트가 연결을 끊거나 중간 스트림에서 에러가 났을 때 앞단 `fs.createReadStream`을 자동 `destroy`하지 않아 파일 디스크립터 누수(`EMFILE`)를 유발하므로, 체인 전체 에러 전파와 자원 해제를 보장하는 `pipeline()`이 필수입니다.
> * **Q. Kubernetes 환경에서 `cluster` 모듈을 중복 적용하지 않고, `worker_threads`를 쓸 때 주의할 점은 무엇인가요?**
>   **A.** 컨테이너 안에 `cluster` 워커를 여러 개 띄우면 메모리 산정과 시그널 제어가 꼬이므로 Pod 레플리카로 수평 확장하고, CPU 연산용 `worker_threads`는 초기화 시점 고정 풀로 재사용하며 대용량 바이너리는 `transferList`나 `SharedArrayBuffer`로 복사 비용을 없애되 세그폴트 위험이 있는 네이티브 작업은 별도 프로세스로 격리해야 합니다.

---

## 구획 4. V8 메모리 모델, 오프힙(Buffer), GC와 누수 진단 (`3.3 → 4.5`)

Chapter 1과 2에서 CPU와 I/O 스케줄링을 다루었다면, 이제 장기 실행 서버의 생존을 좌우하는 두 번째 물리 자원인 **메모리(RAM)**를 해부할 차례입니다. 1초 실행되고 꺼지는 일회성 스크립트에서는 변수 메모리를 조금 낭비해도 프로세스 종료와 함께 OS가 모든 메모리를 깨끗이 회수해 줍니다. 하지만 수주~수개월 동안 켜져 있는 백엔드 서버에서는 단 몇 KB의 참조 실수가 요청 수백만 건과 곱해져 서버를 즉사시키거나, 가비지 컬렉터(GC)가 메모리를 청소하느라 이벤트 루프를 수백 ms씩 멈춰 세우는 레이턴시 스파이크를 유발합니다.

---

<a id="v8-process-memory-and-generational-gc"></a>
### `3.3` 프로세스 메모리 지도와 V8 세대별 GC (Scavenge vs Mark-Sweep-Compact)

**백엔드 기초 — 프로세스 메모리 구조(`RSS`)와 가비지 컬렉션(GC):**
Node.js 서버 프로세스가 OS로부터 할당받아 실제로 점유 중인 물리 메모리 총량을 **RSS(Resident Set Size)**라고 부릅니다. 입문자들은 흔히 *"내가 만든 TypeScript 객체들의 크기 = 서버 메모리 사용량"*이라고 생각하지만, 실제 프로세스 메모리(`RSS`)는 용도가 완전히 다른 4개의 구역이 합쳐진 결과입니다.

* **Code Segment:** 실행 중인 기계어 코드와 로드된 내장/외부 라이브러리 코드 자체를 담아두는 영역입니다.
* **Call Stack (스택):** 현재 실행 중인 함수 호출 흐름과 원시 타입 지역 변수(`number`, `boolean`), 그리고 힙 객체를 가리키는 메모리 주소(참조 포인터)가 쌓이는 작고 빠른 공간입니다. 함수가 `return`되면 즉시 비워집니다.
* **V8 Heap (힙):** `{ id: 'u1' }`, 배열, 클로저 함수처럼 크기가 동적으로 변하거나 함수가 끝난 뒤에도 살아남아야 하는 **모든 참조 타입 객체**가 할당되는 거대한 창고입니다.
* **Off-Heap (오프힙 / External):** V8 엔진의 관리 구역 바깥(C++ 계층)에 직접 할당되는 메모리로, 대표적으로 파일·네트워크 바이너리 데이터를 담는 `Buffer`와 네이티브 C++ 애드온 메모리가 여기에 속합니다.

C/C++과 달리 JavaScript/TypeScript에서는 개발자가 메모리를 수동으로 해제(`free`)하지 않습니다. 대신 V8 엔진 내부의 **가비지 컬렉터(GC, Garbage Collector)**가 주기적으로 **GC Root**(전역 객체, 현재 실행 중인 콜 스택의 지역 변수, 활성 핸들)에서 출발해 참조 사슬을 따라가며 **도달 가능한(Reachable) 객체**만 살려 두고, 어느 경로로도 도달할 수 없는 미아 객체를 쓰레기로 판정해 수거합니다.

이때 중요한 개념이 **Stop-The-World(STW)**입니다. 청소부가 방바닥을 정리하는 동안 사람이 계속 물건을 어지럽히면 정합성이 깨지듯, GC가 객체 참조 그래프를 추적하고 메모리를 재배치하는 결정적인 순간에는 **실행 중이던 JS 메인 스레드를 일시 정지**시킵니다. 즉, 무거운 GC가 자주 돌면 그 시간만큼 이벤트 루프도 함께 멈춥니다.

만약 수 기가바이트짜리 V8 힙 전체를 매번 처음부터 끝까지 다 뒤져서 청소한다면, 청소 한 번에 수백 ms씩 서버가 멈춰 실시간 API 서비스가 불가능해질 것입니다. V8은 이 정지 시간을 수 밀리초(ms) 이내로 줄이기 위해 객체의 나이에 따라 힙을 두 공간으로 쪼개고 전혀 다른 청소 알고리즘을 적용합니다.

V8 메모리 설계의 핵심 전제는 **"대부분의 객체(HTTP `req`/`res`, DTO, 임시 배열 등)는 생성된 직후 아주 짧게 쓰이다가 금방 버려진다"**는 경험 법칙인 **약한 세대 가설(Weak Generational Hypothesis)**입니다. 이 가설에 따라 V8 힙은 젊은 객체용 **New Space(Young Generation)**와 장수 객체용 **Old Space**로 분리됩니다.

| 힙 영역 | 내부 구조 및 수용 대상 | 수거 알고리즘 (GC 종류) | 동작 특징 및 STW 비용 |
| :--- | :--- | :--- | :--- |
| **New Space (Young)** | 크기가 작은 두 개의 반공간(**From-Space**, **To-Space**)으로 분할. 새로 생성된 거의 모든 객체가 이곳의 From-Space에 먼저 할당됨. | **Minor GC (Scavenge — Cheney 알고리즘)** | From-Space가 꽉 차면 **살아남은 소수의 객체만** To-Space로 연속 복사한 뒤 두 공간의 역할을 맞바꿈(죽은 객체는 무시하고 통째로 덮어씀). 복사할 생존 객체가 극소수라 **수 ms 이내**로 매우 빠르게 끝남. |
| **승격 (Promotion)** | (개념 요약이며 V8 버전별로 세부 임계값이 다릅니다) Scavenge에서 **2회 이상 생존**했거나, 복사 대상인 To-Space의 사용률이 **임계치(약 25%)를 초과**한 객체. | New Space → Old Space 이동 | "이 객체는 일회용 요청 데이터가 아니라 오래 쓰이는 객체구나"라고 판단하여 Old Space로 이사시킴. |
| **Old Space (Old)** | 승격된 장수 객체(싱글턴 프로바이더, 전역 설정, 인메모리 캐시)와 거대 객체가 상주하는 대용량 공간(수백 MB~수 GB). | **Major GC (Mark-Sweep-Compact)** | 공간이 너무 커서 반공간 복사가 불가능함. **Mark-Sweep**(GC Root부터 살아있는 객체를 마킹한 뒤 미마킹 빈틈을 해제)을 수행하고, 빈틈이 쪼개지는 **메모리 단편화**가 심해지면 **Mark-Compact**(생존 객체들을 한쪽 끝으로 밀어 압축)를 수행함. 동시/증분 마킹 최적화가 있으나 **수십~수백 ms 이상의 무거운 지연**을 유발함. |

NestJS 운영 환경에서는 `process.memoryUsage()`와 `node:v8` 모듈의 `getHeapSpaceStatistics()`를 결합해 V8 힙 내부(New/Old/Code 공간)와 오프힙(`external`) 지표를 분리 관측할 수 있습니다.

```typescript
import { Injectable } from '@nestjs/common';
import v8 from 'node:v8';

@Injectable()
export class MemoryDiagnosticsService {
  getDetailedMemoryMetrics() {
    const usage = process.memoryUsage();
    const spaces = v8.getHeapSpaceStatistics();

    const toMB = (bytes: number) => Number((bytes / 1024 / 1024).toFixed(2));

    return {
      // OS가 바라보는 프로세스 전체 물리 메모리 점유량
      rssMB: toMB(usage.rss),
      // V8이 관리하는 JS 객체 힙 총량 및 실사용량
      heapTotalMB: toMB(usage.heapTotal),
      heapUsedMB: toMB(usage.heapUsed),
      // V8 힙 바깥(C++ 계층 및 Buffer/ArrayBuffer) 오프힙 메모리
      externalMB: toMB(usage.external),
      arrayBuffersMB: toMB(usage.arrayBuffers),
      // V8 세대별 세부 공간(new_space, old_space, code_space 등) 사용량
      v8Spaces: spaces.map((s) => ({
        name: s.space_name,
        usedMB: toMB(s.space_used_size),
        capacityMB: toMB(s.space_size),
      })),
    };
  }
}
```

* **대용량 인메모리 캐시가 부르는 Major GC 레이턴시 스파이크:** DB 조회를 줄이겠다며 상품 목록 수십만 건을 NestJS 싱글턴 서비스의 전역 배열이나 `Map`에 캐싱해 두면, 이 객체들은 전부 **Old Space**로 승격되어 수백 MB를 차지합니다. 이 상태에서 트래픽이 몰려 Old Space 한계치 근처에 도달하면 V8이 **Major GC(Mark-Sweep-Compact)**를 연달아 실행하면서 수백만 개의 객체 참조를 스캔하느라 API `p99` 응답 시간이 주기적으로 `300~800ms`씩 튀는 현상(GC Thrashing)이 발생합니다.
* **저장 위치 분리의 트레이드오프:** 빈번하게 갱신되거나 덩치가 큰 캐시 데이터는 프로세스 내부 V8 힙에 두지 말고 **외부 프로세스(Redis)**로 빼거나, 읽기 전용 바이너리 형태로 직렬화해 **GC 스캔 대상에서 제외되는 오프힙(`Buffer`)**에 보관하는 것이 네트워크/직렬화 비용을 감수하더라도 Old Space 객체 수를 줄여 안정적인 응답 속도를 지키는 길입니다.

> **실전 치트시트 (3.9절)**
> * **기술 인터뷰:** "V8의 가비지 컬렉션 동작 원리를 세대별 가설과 연결해 설명해 보세요." → 대부분의 객체가 생성 직후 소멸한다는 약한 세대 가설에 따라 힙을 New Space와 Old Space로 분리합니다. New Space는 From/To 반공간 구조에서 생존 객체만 복사하는 Scavenge(Minor GC)로 수 ms 내에 빠르게 수거하고, 2회 이상 생존하거나 To-Space의 약 25%를 넘기면 Old Space로 승격합니다. Old Space는 용량이 커서 Mark-Sweep으로 미사용 영역을 해제하고 단편화 시 Mark-Compact로 압축합니다.
> * **라이브 코딩:** 요청마다 호출되는 핫 패스(Hot Path)에서는 거대 임시 배열 복제(`spread` 연산자 남발)를 줄여야 New Space가 너무 빨리 차올라 객체들이 조기 승격(Premature Promotion)되는 현상을 막을 수 있습니다.
> * **실무 운영:** API 평균 응답은 빠른데 몇 분 간격으로 모든 엔드포인트의 `p99` 레이턴시가 동시에 튄다면 Node 실행 인자에 `--trace-gc`를 켜거나 V8 Old Space 사용량과 Major GC 소요 시간을 가장 먼저 의심하십시오.

---

<a id="buffer-offheap-alloc-vs-allocunsafe"></a>
### `3.6` `Buffer` 오프힙 할당 원리와 `alloc` vs `allocUnsafe` 보안 경계

방금 3.1절에서 V8 힙 내부에 대용량 데이터를 쌓으면 GC 스캔 비용이 폭증한다는 사실을 확인했습니다. 그렇다면 Chapter 2에서 다룬 파일·네트워크 스트림의 원시 바이트 조각들은 어디에 저장될까요? Node.js는 바이너리 데이터를 다룰 때 V8 객체 대신 **`Buffer`** 클래스를 사용하며, 이를 V8 힙 바깥(Off-Heap)에 배치해 GC 부담을 회피합니다. 문제는 이 오프힙 메모리를 할당하는 방식에 따라 **이전 사용자의 비밀번호나 JWT 토큰이 다음 사용자에게 그대로 노출되는 심각한 보안 사고**가 터질 수 있다는 점입니다.

`Buffer`는 C++ 계층에서 직접 할당한 고정 크기 메모리 블록(`ArrayBuffer`의 바이트 뷰인 `Uint8Array` 서브클래스)입니다.

1. **GC 스캔 제외와 메모리 집계 방식:** `Buffer`가 가리키는 실제 바이트 공간은 V8 힙 외부에 있으므로 V8의 Scavenge나 Mark-Sweep이 내부 바이트를 일일이 스캔하지 않습니다. 대신 `process.memoryUsage()`를 찍어보면 `heapUsed`는 거의 그대로인데 **`external`, `arrayBuffers`, 그리고 전체 `rss` 수치**가 올라갑니다.
2. **`Buffer.alloc(size)` vs `Buffer.allocUnsafe(size)`의 결정적 차이:**
   OS나 메모리 풀에서 방금 빌려온 메모리 칸에는 `0`이 들어있는 것이 아니라, **직전에 그 메모리 번지를 썼던 코드가 남기고 간 흔적(암호 키, HTTP 헤더, 개인정보 JSON 조각 등)**이 지워지지 않은 채 그대로 남아 있습니다.
   * **`Buffer.alloc(size)`:** 할당 직후 모든 바이트를 `0x00`으로 깨끗이 밀어버리는 **제로 필(Zero-fill) 초기화**를 수행합니다. 초기화 연산 비용이 조금 들지만 절대 이전 메모리가 유출되지 않습니다.
   * **`Buffer.allocUnsafe(size)`:** 속도를 극대화하기 위해 제로 필 초기화를 생략합니다. 특히 요청 크기가 **`4KB`(`Buffer.poolSize >>> 1`, 기본 `poolSize`인 `8KB`의 절반) 미만**인 작은 버퍼를 요청하면(풀 잔여 공간이 부족하면 새 슬랩을 할당하며, 요청 크기가 기준 이상이면 풀을 거치지 않으므로 반환값이 항상 풀 조각인 것은 아닙니다), OS에 매번 메모리를 달라고 하지 않고 Node.js가 미리 떼어 놓은 **`8KB`짜리 공유 슬랩 풀(Slab Pool)**에서 초기화 없이 조각(Slice)만 뚝 잘라 즉시 반환합니다.

NestJS에서 커스텀 바이너리 프로토콜 패킷이나 파일 청크를 조립할 때 두 메서드의 사용 경계는 다음과 같이 엄격히 구분해야 합니다.

```typescript
// [표준 안전 패턴] 외부 응답이나 부분 쓰기가 일어나는 모든 일반 로직에서는 Buffer.alloc / Buffer.from 사용
export function createPaddedTokenPacket(userId: string): Buffer {
  // 64바이트 전체가 0x00으로 초기화된 안전한 버퍼 생성
  const packet = Buffer.alloc(64);
  packet.write(userId, 0, 'utf-8');
  // userId가 10바이트여도 나머지 54바이트는 0x00이므로 소켓으로 그대로 내보내도 안전함
  return packet;
}

// [고성능 파서 내부 한정 패턴] 할당 직후 1바이트도 빠짐없이 즉시 덮어쓸 때만 allocUnsafe 허용
export function encodeLengthPrefixedFrame(payload: Buffer): Buffer {
  const totalLength = 4 + payload.byteLength;
  // 주의: 현재 frame 내부에는 이전 요청의 민감한 메모리 잔해가 들어 있음!
  const frame = Buffer.allocUnsafe(totalLength);

  // 0~3번 바이트 덮어쓰기 (헤더 4바이트)
  frame.writeUInt32BE(payload.byteLength, 0);
  // 4~(끝)번 바이트까지 빈틈없이 덮어쓰기 완료 -> 잔존 데이터 유출 가능성 0%
  payload.copy(frame, 4);

  return frame;
}
```

* **메모리 잔존 데이터 유출 사고 (과거 `new Buffer(number)` 폐기 사유):** 만약 위 `createPaddedTokenPacket` 함수에서 `Buffer.alloc(64)` 대신 `Buffer.allocUnsafe(64)`를 쓰고 10글자짜리 `userId`만 앞부분에 적은 뒤 클라이언트에게 응답으로 내려주면 어떻게 될까요? 나머지 54바이트에 공유 슬랩 풀에서 재사용된 **직전 다른 고객의 로그인 비밀번호 평문이나 DB 연결 문자열 조각**이 실려 나가는 치명적인 정보 유출 취약점(OpenSSL Heartbleed와 유사한 메모리 노출 원리)이 발생합니다. 과거 `new Buffer(64)` 생성자가 초기화 없이 동작해 수많은 보안 사고를 낸 끝에 완전히 폐기(Deprecated)된 이유가 바로 이것입니다.
* **공유 슬랩 풀 고정(Pinning) 함정과 트레이드오프:** `Buffer.allocUnsafe(100)`으로 만든 작은 버퍼를 전역 캐시에 딱 1개만 영구 보관하고 있어도, 그 버퍼가 속한 `8KB`짜리 슬랩 풀 전체가 해제되지 못하고 함께 메모리에 붙잡힙니다. 따라서 일반 애플리케이션 비즈니스 계층에서는 항상 **`Buffer.alloc` 또는 `Buffer.from`**을 기본으로 사용하고, `allocUnsafe`(또는 풀을 쓰지 않는 `allocUnsafeSlow`)는 초당 수십만 번 호출되며 전체 바이트 덮어쓰기가 수학적으로 보장되는 저수준 직렬화기 내부로만 격리해야 합니다.

> **실전 치트시트 (3.6절)**
> * **기술 인터뷰:** "`Buffer`는 메모리의 어디에 할당되며, `Buffer.alloc`과 `Buffer.allocUnsafe`의 차이는 무엇인가요?" → `Buffer`는 V8 힙 외부(Off-Heap C++ `ArrayBuffer` 계층)에 고정 크기로 할당되어 V8 GC 스캔 대상에서 제외되며 `rss`와 `external` 지표에 합산됩니다. `Buffer.alloc`은 메모리를 `0`으로 초기화해 안전하지만 초기화 비용이 들고, `Buffer.allocUnsafe`는 내부 `8KB` 슬랩 풀 등에서 초기화 없이 메모리를 잘라 반환해 빠르지만 덮어쓰지 않고 전송할 경우 이전 요청의 민감한 메모리 조각이 유출될 위험이 있습니다.
> * **라이브 코딩:** 문자열이나 바이트 배열을 버퍼로 바꿀 때 `new Buffer()`는 절대 금지이며 반드시 `Buffer.from(str, 'utf8')`이나 `Buffer.alloc(size)`를 사용하십시오.
> * **실무 운영:** 모니터링에서 V8 `heapUsed`는 안정적인데 프로세스 `RSS`만 계속 치솟는다면 JS 객체 누수가 아니라 닫히지 않은 스트림 `Buffer` 대기열이나 네이티브 이미지 라이브러리(`sharp` 등)의 오프힙 메모리 적체를 확인해야 합니다.

---

<a id="jit-caching-weakmap-and-bounded-map"></a>
### `3.9` JIT 코드 생성(`new Function`) 상각과 `WeakMap` + 상한 `Map` 캐싱

**백엔드 기초 — V8 JIT 인라인 최적화와 강한 참조(`Map`) vs 약한 참조(`WeakMap`):**
이 절의 고급 실무 패턴을 이해하려면 두 가지 언어·런타임 기반 지식이 필요합니다.

1. **V8 TurboFan JIT 컴파일과 동적 루프의 비용:** V8은 처음에는 코드를 바이트코드(Ignition)로 실행하다가, 자주 반복 실행되는 뜨거운 함수(Hot Function)를 발견하면 **TurboFan JIT 컴파일러**를 가동해 최적화된 기계어로 번역합니다. 이때 객체의 프로퍼티 구조(Shape / Hidden Class)가 고정된 정적 코드(`return { id: row[0], name: row[1] }`)는 메모리 오프셋을 직접 찌르는 초고속 기계어로 인라인(Inline) 최적화되지만, 매번 컬럼 배열을 `for` 루프로 돌며 동적으로 키를 조립하는 범용 코드는 최적화가 제한됩니다. 그래서 고성능 ORM(예: Drizzle ORM)이나 직렬화기(Fastify의 `fast-json-stringify`)는 런타임에 **`new Function(...)`**을 호출해 컬럼 구조에 딱 맞춘 전용 매핑 함수를 즉석 생성(Codegen)합니다.
2. **`Map` vs `WeakMap`의 참조 강도 차이:**
   * 일반 **`Map<K, V>`**은 키와 값에 **강한 참조(Strong Reference)**를 유지합니다. 다른 모든 곳에서 키 객체를 더 이상 쓰지 않더라도, 전역 `Map` 안에 키로 들어있는 한 GC가 절대 수거하지 못해 영원히 Old Space에 남습니다.
   * 반면 **`WeakMap<object, V>`**는 오직 객체(함수 포함)만 키로 받을 수 있으며, 키 객체에 대해 **약한 참조(Weak Reference)**만 가집니다. 외부 코드에서 그 키 객체를 가리키는 참조가 모두 사라지면, `WeakMap`에 등록되어 있더라도 다음 GC 때 키 객체와 연결된 값 엔트리가 **자동으로 함께 소멸**합니다(단, GC 시점이 비결정적이므로 `.size` 조회나 전체 순회는 불가능합니다).

DB에서 조회한 수만 줄의 원시 배열 행(`row: unknown[]`)을 중첩 DTO 객체로 빠르게 매핑하기 위해 `new Function`으로 전용 매퍼 함수를 생성한다고 해 봅시다. 만약 **HTTP 요청마다 새로 만들어지는 쿼리 빌더 인스턴스** 안에서 매번 `new Function`을 호출하면, 매핑으로 아낀 CPU보다 함수를 매번 새로 파싱·컴파일하는 비용과 V8 코드 메모리(Executable Code Space) 낭비가 훨씬 커집니다. 그렇다고 컴파일된 함수를 단순한 **무제한 전역 `Map`**에 캐싱해 버리면, 이번에는 커스텀 디코더 객체와 동적 쿼리 조합이 Old Space에 영구 누적되어 서버가 OOM으로 죽습니다. 이 딜레마를 해결하는 정석 설계가 **`WeakMap` 객체 식별자 + 상한 크기(Bounded) `Map` 결합 패턴**입니다.

요청 간에 컴파일된 매퍼 함수를 안전하게 재사용(비용 상각, Amortization)하려면 두 가지 난관을 동시에 풀어야 합니다.

1. **난관 1 — 함수/객체 참조를 메모리 누수 없이 문자열 캐시 키로 변환하기:**
   컬럼 정의에는 `{ key: 'createdAt', decoder: customDateDecoder }`처럼 **커스텀 디코더 객체(또는 함수)**가 포함됩니다. 객체 자체는 문자열 캐시 키(`"id|createdAt"`)에 그냥 이어 붙일 수 없고, 디코더 객체를 배열이나 일반 `Map`에 직접 담아두면 요청 안에서 임시로 만든 익명 디코더(`(v) => new CustomType(v)`)가 영원히 GC되지 않습니다.
   **해법:** 전역 `WeakMap<object, number>`를 두어 살아있는 디코더 객체에만 `1, 2, 3...` 증가하는 고유 정수 ID를 부여합니다. 같은 싱글턴 디코더가 들어오면 언제나 동일한 숫자 ID(`1`)가 반환되어 캐시가 적중(Hit)하고, 일회성 익명 디코더가 들어왔다가 요청 종료 후 버려지면 `WeakMap`이 붙잡지 않으므로 디코더 객체 자체는 깨끗하게 GC됩니다.
2. **난관 2 — 동적 스키마로 인한 전역 캐시 무한 팽창 차단하기:**
   디코더 객체는 `WeakMap`으로 풀었지만, 정형화된 문자열 키(`"id:1|createdAt:2"`)와 컴파일된 결과 함수(`new Function`)를 담는 전역 `Map`이 무제한이면 멀티테넌트 동적 컬럼 쿼리나 익명 디코더 호출이 반복될 때마다 캐시 엔트리가 끝없이 늘어납니다.
   **해법:** 전역 `Map`에 엄격한 **최대 엔트리 상한(예: `MAX_MAPPER_CACHE = 1000`)**을 걸고, 상한 초과 시 가장 오래된 엔트리를 밀어내는(FIFO 또는 LRU) 방어선을 결합합니다. (JavaScript의 `Map`은 **삽입 순서를 보장**하므로 `map.keys().next().value`로 `O(1)` 시간에 가장 오래된 키를 즉시 꺼내 지울 수 있습니다.)

아래는 NestJS 데이터 접근 계층이나 커스텀 직렬화기에서 바로 활용할 수 있는 안전한 JIT 행 매퍼 캐시 구현입니다.

```typescript
export interface ColumnDescriptor {
  columnName: string;
  decoder: { decode(raw: unknown): unknown };
}

// 1) 살아있는 디코더 객체에만 고유 정수 ID를 매핑 (외부 참조 소멸 시 디코더 자동 GC 허용)
const decoderIds = new WeakMap<object, number>();
let nextDecoderId = 1;

function getDecoderId(decoder: object): number {
  let id = decoderIds.get(decoder);
  if (id === undefined) {
    id = nextDecoderId++;
    decoderIds.set(decoder, id);
  }
  return id;
}

// 2) 컴파일된 JIT 매퍼 함수를 보관하는 상한 크기(Bounded) LRU 캐시
const MAX_MAPPER_CACHE = 1_000;
type CompiledRowMapper = (
  row: unknown[],
  decoders: Array<{ decode(raw: unknown): unknown }>,
) => Record<string, unknown>;

const mapperCache = new Map<string, CompiledRowMapper>();

export function getOrCompileRowMapper(columns: ColumnDescriptor[]): (row: unknown[]) => Record<string, unknown> {
  // 컬럼명과 디코더 고유 ID를 조합해 정규화된 형태 키(Shape Key) 생성
  const shapeKey = columns
    .map((col) => `${ JSON.stringify(col.columnName) }:${getDecoderId(col.decoder)}`)
    .join('|');

  let compiledFn = mapperCache.get(shapeKey);

  if (compiledFn) {
    // LRU 갱신: 방금 히트한 키를 삭제 후 재삽입해 Map의 가장 최신 위치로 이동
    mapperCache.delete(shapeKey);
    mapperCache.set(shapeKey, compiledFn);
  } else {
    // 상한 초과 시 가장 오래 쓰이지 않은(맨 앞) 엔트리를 O(1)로 제거해 코드/힙 누수 차단
    if (mapperCache.size >= MAX_MAPPER_CACHE) {
      const oldestKey = mapperCache.keys().next().value;
      if (oldestKey !== undefined) {
        mapperCache.delete(oldestKey);
      }
    }

    // 주의: 생성된 함수 내부 클로저에 현재 요청의 decoders 배열을 고정 캡처하지 않고 인자로 주입받아야
    // 이전 요청의 임시 디코더가 캐시된 함수를 통해 Old Space에 잔류하는 현상까지 효과적으로 막을 수 있다.
    const assignments = columns
      .map((col, idx) => `${JSON.stringify(col.columnName)}: decoders[${idx}].decode(row[${idx}])`)
      .join(', ');

    compiledFn = new Function('row', 'decoders', `return { ${assignments} };`) as CompiledRowMapper;
    mapperCache.set(shapeKey, compiledFn);
  }

  const currentDecoders = columns.map((c) => c.decoder);
  return (row: unknown[]) => compiledFn!(row, currentDecoders);
}
```

* **무제한 전역 캐시로 인한 Old Space + Executable Code Space 고갈:** `WeakMap`이나 크기 상한 없이 전역 `Map`에 동적 컴파일 함수를 계속 쌓으면, 일반 데이터뿐만 아니라 V8이 기계어를 저장하는 **Code Space**와 **Old Space**가 단조 증가(Monotonic Increase)하여 결국 컨테이너가 OOM(Exit Code 137)으로 강제 종료됩니다. 또한 `new Function`에 사용자 입력 문자열을 검증 없이 그대로 넣으면 원격 코드 실행(Code Injection) 취약점이 되므로 컬럼 키는 반드시 `JSON.stringify` 이스케이프나 식별자 화이트리스트 검증을 거쳐야 합니다.
* **캐시 상한 크기(`MAX_MAPPER_CACHE`) 설정의 트레이드오프:** 메모리를 아끼겠다고 상한 크기를 애플리케이션의 실제 활성 쿼리 종류 수(예: 500개)보다 작은 `50`개로 잡으면, 매 요청마다 기존 함수를 지우고 `new Function`을 다시 컴파일하는 **캐시 스래싱(Cache Thrashing)**이 발생해 CPU 점유율과 GC 압박이 캐시가 없을 때보다 오히려 나빠집니다. 따라서 서비스의 고유 쿼리/스키마 수보다 2~3배 넉넉한 상한(통상 `1,000~5,000`)을 두어야 합니다.

> **실전 치트시트 (3.9절)**
> * **기술 인터뷰:** "런타임 코드 생성(`new Function`)이나 객체 메타데이터를 전역 캐싱할 때 왜 `WeakMap`과 상한 크기 `Map`을 함께 써야 하나요?" → 요청마다 함수를 재컴파일하면 CPU와 V8 코드 공간이 낭비되지만, 반대로 무제한 전역 `Map`에 캐싱하면 임시 디코더 객체와 동적 스키마 엔트리가 Old Space에 영구 잔류해 메모리 누수가 발생합니다. `WeakMap<object, number>`로 살아있는 객체에만 식별자 ID를 부여해 객체 수거를 허용하고, 정규화된 Shape 키를 최대 크기 제한(FIFO/LRU)이 있는 `Map`에 저장해야 성능과 메모리 안전성을 동시에 얻을 수 있습니다.
> * **라이브 코딩:** "크기 제한이 있는 인메모리 LRU 캐시를 구현하라"는 단골 라이브 코딩 문제가 나오면 직접 이중 연결 리스트를 짜느라 시간을 쓰지 말고, 삽입 순서를 보장하는 내장 `Map`의 `keys().next().value`(최고령 키 추출)와 `delete` 후 `set`(최신화) 특성을 활용해 15줄 만에 `O(1)` LRU 캐시를 깔끔하게 작성하십시오.
> * **실무 운영:** 전역 스코프(`const cache = new Map()`)에 선언하는 모든 인메모리 캐시에는 예외 없이 **최대 개수 상한(Max Size)** 또는 **만료 시간(TTL)**이 걸려 있는지 코드 리뷰 체크리스트로 강제하십시오.

---

<a id="cgroup-memory-limits-and-max-old-space-size"></a>
### `4.2` 컨테이너(cgroup) 메모리 한계와 `--max-old-space-size` 산정

**백엔드 기초 — 컨테이너 메모리 제한(cgroup)과 커널 OOM Killer(`SIGKILL`):**
현대 백엔드 서버는 물리 서버 한 대에 직접 띄우지 않고, Docker 컨테이너나 Kubernetes Pod라는 격리된 상자 안에 담아 배포합니다. 예를 들어 물리 서버 전체 RAM이 `64GB`라도 우리 NestJS 컨테이너에는 **`512MiB` 메모리 제한(Limit)**을 걸어 띄웁니다.

이 제한은 리눅스 커널의 **cgroup(Control Groups)** 기능이 감시합니다. 만약 컨테이너 내부 프로세스의 전체 메모리 사용량(`RSS`)이 허용된 `512MiB` 천장을 뚫는 순간 무슨 일이 벌어질까요? 친절하게 에러 예외(`try/catch`)가 발생하는 것이 아니라, 호스트 리눅스 커널의 **OOM Killer(Out-Of-Memory Killer)**가 즉각 출동해 프로세스에 **`SIGKILL`(시그널 번호 9)**을 쏘아 그 자리에서 강제 사살합니다. 이때 컨테이너 종료 코드는 **`137`(`128 + 9`)**로 기록되며, 프로세스가 비명을 지를 틈조차 없기 때문에 애플리케이션 에러 로그도 한 줄 남지 않고 증발합니다.

입문자들이 가장 당황하는 운영 장애가 바로 *"분명 Node.js 최신 버전은 컨테이너 메모리 제한을 알아서 인식한다고 들었는데, 왜 에러 로그 하나 없이 Pod가 `OOMKilled (Exit Code 137)`로 계속 죽는가?"*입니다. 그 원인은 3.1절과 3.2절에서 배운 **`RSS`와 `V8 Old Space` 사이의 메워지지 않는 격차**에 있습니다.

V8의 `--max-old-space-size` 플래그는 프로세스 전체 메모리(`RSS`)를 제한하는 옵션이 아니라, 오직 **V8 힙 중에서도 `Old Space` 영역 하나의 상한선**만 지정하는 옵션입니다.

컨테이너의 실제 메모리 점유식을 다시 적어보면 다음과 같습니다.

```text
Container RSS ≈ Old Space + New Space + Code/Stack + Off-Heap (Buffer / C++ Addons)
```

만약 `512MiB` 컨테이너에서 `--max-old-space-size`가 `512MiB`에 가깝게 잡혀 있거나 여유가 부족하면 치명적인 역전 현상이 일어납니다.
* 현재 `Old Space`는 `380MiB`를 쓰고 있어 V8 입장에서는 *"아직 한도까지 여유가 있으니 무거운 Major GC를 공격적으로 돌릴 필요가 없겠다"*고 느긋하게 판단합니다.
* 그런데 같은 시각 파일 다운로드 스트림의 오프힙 `Buffer`(`80MiB`) + New Space 및 스택/코드 영역(`70MiB`)이 합쳐지면, 실제 **`RSS`는 이미 `530MiB`가 되어 컨테이너 한도(`512MiB`)를 돌파**해 버립니다.
* 결국 V8 GC가 청소기를 돌리기도 전에 리눅스 커널 OOM Killer가 먼저 방아쇠를 당겨 프로세스를 즉사시킵니다.

따라서 최신 Node.js가 cgroup 한도를 참조해 기본 힙 한도를 계산하더라도(동작은 Node 메이저 버전과 cgroup v1/v2에 따라 다르므로 사용 버전에서 `v8.getHeapStatistics().heap_size_limit`로 직접 확인하십시오), 스트림 `Buffer`나 ORM/암호화 등 오프힙 메모리를 활발히 쓰는 백엔드 서버는 반드시 **`--max-old-space-size`를 컨테이너 메모리 Limit의 약 `70~75%` 수준으로 명시적 하향 고정**해 오프힙과 OS 커널 버퍼가 숨 쉴 여유 공간(Headroom)을 남겨두어야 합니다.

```dockerfile
# 예: Kubernetes Pod memory limit이 512MiB인 경우의 실전 Dockerfile 설정
FROM node:20-alpine
WORKDIR /app
COPY --chown=node:node dist ./dist
COPY --chown=node:node node_modules ./node_modules
USER node

# 512MiB의 75%인 384MiB로 Old Space 상한 고정 (나머지 128MiB는 New Space, Stack, Buffer 오프힙 여유분)
ENV NODE_OPTIONS="--max-old-space-size=384"
ENV UV_THREADPOOL_SIZE="4"

CMD ["node", "dist/main.js"]
```

컨테이너 사양(512MiB, 1GiB, 2GiB 등)이 환경마다 달라진다면 엔트리포인트 셸 스크립트에서 cgroup v2(`/sys/fs/cgroup/memory.max`) 또는 v1 값을 읽어 자동으로 75%를 계산해 주입할 수도 있습니다.

* **무소음 크래시(`Exit Code 137`)로 인한 원인 추적 불능:** JS 힙 한계(`--max-old-space-size`)에 먼저 도달해 죽으면 Node.js가 최소한 `FATAL ERROR: Reached heap limit Allocation failed - JavaScript heap out of memory`라는 명확한 스택 로그라도 남기고 종료됩니다. 반면 커널 OOM Killer(`SIGKILL`)에 찔려 죽으면 Node.js의 `uncaughtException`이나 `SIGTERM` 종료 훅(진행 중인 결제 트랜잭션 정리 등)이 **단 한 줄도 실행되지 못하고** 갑자기 연결이 끊깁니다.
* **상한선 산정의 트레이드오프:** OOM Kill이 무섭다고 `512MiB` 컨테이너에서 `--max-old-space-size=128`처럼 지나치게 낮게 잡으면, 조금만 트래픽이 와도 Old Space가 한계에 닿아 V8이 쉴 새 없이 Major GC를 돌리느라 CPU를 다 태우고 처리량(Throughput)이 바닥으로 추락합니다. 반대로 너무 높게(`450` 이상) 잡으면 오프힙 스파이크 시 즉시 `Exit Code 137`로 직행하므로, **`70~75%` 기준선에서 시작해 프로덕션의 `external` + `rss` 피크치를 보며 미세 조정**하는 것이 정석입니다.

> **실전 치트시트 (5.1절)**
> * **기술 인터뷰:** "Kubernetes 컨테이너에서 Node.js Pod가 로그도 없이 `Exit Code 137`로 재시작되는 원인과 해결책은?" → `Exit Code 137`은 컨테이너 전체 메모리(`RSS`)가 cgroup limit을 초과해 커널 OOM Killer가 `SIGKILL`을 보낸 것입니다. `RSS`에는 V8 Old Space 외에도 New Space, 코드/스택, 그리고 `Buffer` 같은 오프힙 메모리가 합산되므로, V8이 GC를 돌리기 전에 커널 한도에 먼저 닿지 않도록 `--max-old-space-size`를 컨테이너 한도의 약 70~75% 수준으로 명시 설정해야 합니다.
> * **라이브 코딩:** 배포 설정(Dockerfile / `package.json` 스크립트)을 함께 제출하는 실무형 과제에서 `NODE_OPTIONS="--max-old-space-size=..."` 주석과 산정 근거 한 줄을 적어 두면 프로덕션 운영 경험을 강력하게 어필할 수 있습니다.
> * **실무 운영:** 컨테이너 메모리가 `1GiB(1024MiB)`라면 `--max-old-space-size=768`, `2GiB(2048MiB)`라면 `1536`을 기본 출발점으로 삼고, 이미지 리사이징(`sharp`) 같은 네이티브 모듈을 쓴다면 오프힙 비중이 크므로 `60~65%`까지 더 낮춰 잡으십시오.

---

<a id="production-memory-leaks-and-heap-snapshot"></a>
### `4.5` 프로덕션 메모리 누수 원인과 힙 스냅샷(Heap Snapshot) 비교 진단

컨테이너 메모리 한도를 75%로 완벽하게 설정해 두더라도, 코드 안에 **GC가 끝내 수거하지 못하는 참조 사슬(메모리 누수, Memory Leak)**이 숨어 있다면 서버 기동 후 몇 시간~며칠에 걸쳐 Old Space 그래프가 계단식으로 우상향하다가 결국 서버가 죽습니다. 수만 줄의 NestJS 코드 중에서 정확히 어느 클래스의 어떤 변수가 메모리를 놓아주지 않고 있는지 현미경처럼 찾아내는 실전 진단법이 필요합니다.

Node.js 백엔드에서 발생하는 프로덕션 메모리 누수의 95%는 다음 **3대 주범**으로 압축됩니다.

1. **상한 없는 전역/싱글턴 컬렉션:** NestJS의 기본 `@Injectable()` 서비스는 서버가 꺼질 때까지 살아있는 싱글턴(GC Root 도달 가능)입니다. 이 클래스 멤버 변수로 `private cache = new Map()`이나 배열을 선언하고 계속 데이터를 넣기만 하면 100% 누수로 이어집니다.
2. **외부 스코프를 붙잡은 미해제 클로저(Closure):** 함수 안에 정의된 내부 함수(타이머 콜백, 비동기 훅 등)는 자신이 선언될 당시 바깥 함수의 스코프 변수를 참조합니다. 만약 바깥 함수에 `10MB`짜리 대용량 응답 객체가 있었는데 내부 클로저 하나가 전역 큐나 장수명 객체에 등록되어 살아남으면, 그 `10MB` 객체까지 덩달아 GC되지 못하고 영구 감금됩니다.
3. **해제하지 않은 이벤트 리스너 / 타이머:** 구획 2.3에서 다룬 것처럼 싱글턴 `EventEmitter`나 스트림, Redis 클라이언트에 요청마다 `.on()`으로 리스너를 붙이고 `.off()`로 떼어내지 않는 패턴입니다.

누수 지점을 추측으로 찾으려 하면 실패합니다. 반드시 **시간 간격을 두고 촬영한 2개 이상의 힙 스냅샷(`.heapsnapshot`)을 비교(Comparison)**하는 과학적 절차를 밟아야 합니다.

* **1단계 (기준 스냅샷 `Snapshot 1` 촬영):** 서버 기동 및 워밍업 직후 첫 번째 스냅샷을 덤프합니다.
* **2단계 (트래픽 인가 후 `Snapshot 2`, `Snapshot 3` 촬영):** 의심되는 API 요청이 수천 건 흘러간 뒤(메모리가 눈에 띄게 불어난 시점) 추가 스냅샷을 덤프합니다.
* **3단계 (Comparison 뷰와 `#Delta` 분석):** Chrome 브라우저의 DevTools(`F12` → **Memory** 탭 → `Load`)에 스냅샷 파일들을 불러온 뒤, 상단 뷰 모드를 `Summary`에서 **`Comparison`**으로 바꿉니다. 스냅샷 1 대비 스냅샷 2·3에서 새로 생성된 개수에서 수거된 개수를 뺀 순증가량인 **`#Delta`(및 `Size Delta`)가 양수(`+`)로 단조 증가하는 객체 생성자**를 찾습니다.
* **4단계 (Retaining Tree 역추적):** 증가하는 객체를 클릭하면 하단 **Retainers(보유자 트리)** 창에 *"누가 이 객체를 붙잡고 있기에 GC가 못 지웠는가"*가 `해당 객체 → 클로저 context → 싱글턴 서비스의 Map 프로퍼티 → GC Root` 순서로 소스 코드 파일명·줄 번호와 함께 적나라하게 표시됩니다.

프로덕션 바이너리에서는 코드 수정 없이 실행 옵션에 `--heapsnapshot-signal=SIGUSR2`를 주거나, 아래와 같이 안전한 시그널 핸들러를 구성해 필요할 때만 스냅샷을 추출합니다.

```typescript
import { Injectable, Logger, OnModuleInit } from '@nestjs/common';
import v8 from 'node:v8';
import path from 'node:path';

@Injectable()
export class HeapSnapshotSignalHandler implements OnModuleInit {
  private readonly logger = new Logger(HeapSnapshotSignalHandler.name);
  private isWriting = false;

  onModuleInit() {
    // 컨테이너 내부에서 `kill -USR2 <node_pid>` 실행 시에만 스냅샷 덤프 수행
    process.on('SIGUSR2', () => {
      if (this.isWriting) return;
      this.isWriting = true;

      try {
        const filePath = path.join('/tmp', `heap-${Date.now()}.heapsnapshot`);
        this.logger.warn(`Starting heap snapshot dump to ${filePath} (Event loop will pause)...`);
        // 주의: 동기 블로킹 작업이므로 반드시 트래픽이 격리(Drain)된 인스턴스에서만 호출해야 함!
        const writtenFile = v8.writeHeapSnapshot(filePath);
        this.logger.warn(`Heap snapshot completed: ${writtenFile}`);
      } catch (err) {
        this.logger.error('Failed to write heap snapshot', err);
      } finally {
        this.isWriting = false;
      }
    });
  }
}
```

* **실시간 트래픽을 받는 서버에서 `writeHeapSnapshot()` 호출 시 발생하는 대형 사고:** `v8.writeHeapSnapshot()`은 정확한 객체 그래프를 기록하기 위해 내부적으로 먼저 전체 GC를 돌린 뒤 수백 MB의 힙 전체를 직렬화해 디스크에 **동기적으로** 기록합니다. 힙 크기가 `500MB`만 되어도 직렬화된 JSON 스냅샷 파일은 **`1GB` 이상으로 부풀어 오르며(디스크 풀 및 추가 메모리 스파이크 위험)**, 기록하는 **수 초~수십 초 동안 이벤트 루프가 100% 정지**합니다.
* **안전한 수집 절차의 트레이드오프:** 트래픽을 한창 처리 중인 인스턴스에서 스냅샷을 뜨면 진행 중인 모든 API가 타임아웃 나고 Kubernetes Liveness Probe(생존 검사)가 실패해 스냅샷을 다 쓰기도 전에 컨테이너가 강제 재시작되어 파일조차 건지지 못합니다. 따라서 프로덕션에서 스냅샷을 뜰 때는 반드시 **(1) 장애 징후가 보이는 Pod 1대만 로드밸런서/Service 엔드포인트에서 먼저 제외(Readiness 격리 / Drain)해 유입 트래픽을 `0`으로 만든 뒤 → (2) 여유 디스크(`emptyDir` 볼륨 등)가 확보된 경로로 스냅샷을 추출**해야 합니다. 만약 무중단 상태에서 가볍게 추세만 먼저 보고 싶다면 전체 스냅샷 대신 오버헤드가 극히 적은 샘플링 기반 **Allocation Sampling(`inspector` HeapProfiler)**을 1차로 사용합니다.

> **실전 치트시트 (4.5절)**
> * **기술 인터뷰:** "운영 중인 Node.js 서버에서 메모리 누수가 의심될 때 원인을 특정하는 절차와 주의점을 설명하세요." → 전역 컬렉션, 미해제 클로저, 이벤트 리스너 누적을 주요 원인으로 두고, 시간 간격을 두고 2개 이상의 힙 스냅샷을 촬영해 Chrome DevTools의 **Comparison** 뷰에서 `#Delta`가 계속 양수로 증가하는 객체와 하단 **Retaining Tree**(GC Root까지의 참조 경로)를 추적합니다. 단, `v8.writeHeapSnapshot()`은 힙 크기에 비례해 수 초간 이벤트 루프를 멈추고 대용량 메모리를 추가 사용하므로, 반드시 대상 인스턴스 1대를 로드밸런서에서 먼저 드레인(트래픽 격리)한 뒤 수집해야 합니다.
> * **라이브 코딩:** 요청 객체(`req`)나 도메인 엔티티에 부가 메타데이터를 임시로 붙여두어야 할 때 객체 프로퍼티를 직접 오염시키거나 전역 `Map`을 쓰지 말고, 요청 종료 시 자동 수거되는 `WeakMap<Request, Meta>`을 사용하면 누수 가능성이 원천 제거됩니다.
> * **실무 운영:** Node 실행 시 `--heapsnapshot-signal=SIGUSR2` 옵션을 기본 적용해 두되, Kubernetes Liveness Probe 타임아웃으로 스냅샷 도중 Pod가 죽지 않도록 진단 대상 Pod의 라벨을 잠시 빼서 트래픽부터 끊는 런북(Runbook)을 마련해 두십시오.

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **V8 세대별 GC와 승격** | 약한 세대 가설에 따라 New Space(From/To 반공간, Scavenge 수 ms)와 Old Space(Mark-Sweep-Compact, 수십~수백 ms STW)로 분리하고 생존·임계치 초과 객체를 승격함 | 싱글턴 전역 `Map`/배열에 대용량 캐시를 두면 Old Space가 포화돼 Major GC가 연쇄 실행되는 GC Thrashing(`p99` 지연 급등)이 발생함 | 핫 패스 임시 객체 복제를 줄이고, 대용량 캐시는 외부 저장소(Redis)나 오프힙 직렬화로 분리하며 `--trace-gc`·`v8.getHeapSpaceStatistics()`로 관측함 |
| **`Buffer` 오프힙과 `alloc` 경계** | `Buffer`는 V8 힙 밖 C++ `ArrayBuffer` 계층에 할당돼 GC 스캔을 피하고 `external`/`arrayBuffers`/`rss`에 잡히며, `allocUnsafe`는 `4KB` 미만 시 `8KB` 슬랩 풀에서 초기화 없이 잘라옴 | `allocUnsafe` 버퍼를 전 바이트 덮어쓰지 않고 응답하면 이전 요청의 민감한 메모리 잔해가 유출되고, 작은 슬라이스를 장기 보관하면 `8KB` 슬랩 전체가 해제되지 않음 | 일반 로직은 `Buffer.alloc`·`Buffer.from`을 기본 사용하고, `allocUnsafe`는 전 바이트 즉시 덮어쓰기가 보장된 저수준 직렬화기 내부로만 격리함 |
| **`WeakMap` + 상한 `Map` JIT 캐싱** | `new Function` JIT 매퍼 생성 비용을 상각하되 `WeakMap<object, number>`로 디코더 객체 GC를 허용하고, 삽입 순서 보장 `Map`에 크기 상한(`LRU`/`FIFO`)을 적용함 | 무제한 전역 `Map`이나 클로저 캡처는 임시 디코더와 동적 스키마를 Old Space·Code Space에 누적시켜 OOM을 유발하고, 상한이 너무 작으면 캐시 스래싱이 발생함 | 전역 인메모리 캐시에 상한 크기·TTL을 강제하고, 생성 함수 클로저 대신 인자로 디코더를 주입하며 컬럼 키를 `JSON.stringify`로 이스케이프함 |
| **cgroup 한계와 `--max-old-space-size`** | 컨테이너 `RSS`는 `Old Space + New Space + Code/Stack + Off-Heap` 합산이며 `--max-old-space-size`는 Old Space 상한만 제어함 | V8 힙이 여유 있다고 판단하는 사이 `Buffer` 등 오프힙이 더해져 `RSS`가 cgroup 한도를 넘으면 커널 OOM Killer가 `SIGKILL`(`Exit Code 137`)을 보내 로그·종료 훅 없이 프로세스가 종료됨 | `NODE_OPTIONS`로 `--max-old-space-size`를 컨테이너 메모리 한도의 `70~75%`(네이티브 오프힙 비중이 크면 `60~65%`)로 설정해 여유 공간을 확보함 |
| **메모리 누수 주범과 힙 스냅샷** | 시간 간격 2개 이상 스냅샷의 `Comparison` 뷰에서 `#Delta`가 단조 증가하는 객체를 찾고 `Retainers` 트리로 GC Root 경로를 역추적함 | `v8.writeHeapSnapshot()`은 전체 GC와 대용량 JSON 직렬화로 수 초~수십 초 이벤트 루프를 멈추고 디스크·메모리를 급증시켜 트래픽 중인 Pod가 Liveness 실패로 재시작됨 | 상한 없는 컬렉션·클로저·리스너 누수를 `WeakMap`/`.off()`로 막고, 스냅샷(`--heapsnapshot-signal=SIGUSR2`)은 대상 Pod 트래픽 드레인 후 추출하며 사전엔 Allocation Sampling을 활용함 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 컨테이너 `RSS`와 `--max-old-space-size`의 차이 때문에 `Exit Code 137`이 발생하는 이유는 무엇인가요?**
>   **A.** `--max-old-space-size`는 V8 Old Space 하나만 제한할 뿐 `Buffer`·네이티브 애드온 같은 오프힙과 New Space·코드/스택이 모두 `RSS`에 합산되므로, 힙 여유 공간만 보고 GC를 미루다 `RSS`가 cgroup 한도를 넘으면 커널 OOM Killer가 `SIGKILL`(`Exit Code 137`)로 프로세스를 즉시 사살하기 때문입니다.
> * **Q. 런타임 코드 생성(`new Function`) 캐시에 `WeakMap`과 크기 상한 `Map`을 함께 쓰는 이유는 무엇인가요?**
>   **A.** `WeakMap<object, number>`로 디코더 객체에 고유 ID를 매핑해야 일회성 디코더의 GC 수거가 가능해지고, 정규화된 Shape 키를 `O(1)` LRU/FIFO 상한이 있는 `Map`에 담아야 동적 스키마 증가로 인한 Old Space 및 Executable Code Space 누수를 차단할 수 있기 때문입니다.
> * **Q. 운영 중인 서버에서 `v8.writeHeapSnapshot()`을 실행하기 전에 먼저 트래픽을 드레인해야 하는 이유는 무엇인가요?**
>   **A.** 스냅샷 생성 시 전체 GC와 대용량 힙 직렬화가 동기로 실행되어 수 초~수십 초간 이벤트 루프가 정지하고 스냅샷 파일이 힙 크기 이상으로 부풀어 오르므로, 로드밸런서에서 해당 Pod를 먼저 격리(Readiness 제외)하지 않으면 API 타임아웃과 Liveness Probe 실패로 컨테이너가 강제 재시작되기 때문입니다.

---

# Part 2. NestJS 실행 파이프라인, 검증·인증, DB 계층과 분산 정합성

## 구획 5. NestJS 실행 파이프라인과 비동기 컨텍스트·관측성 (`4.8 → 5.7`)

Chapter 0부터 3까지 우리는 Node.js 런타임이라는 엔진의 물리적 작동 원리(이벤트 루프, 비동기 I/O·스트림·워커, V8 메모리와 GC)를 완전히 장악했습니다. 이제 이 엔진 위에 실제 비즈니스 API 서버의 차체를 올릴 차례입니다.

백엔드 개발 경험이 없는 상태에서 실무 코드베이스나 라이브 코딩 테스트를 마주했을 때 가장 먼저 부딪히는 벽은 **"왜 함수 하나만 짜면 될 일을 `@Module`, `@Controller`, `@Injectable`, `Guard`, `Pipe`, `Interceptor`처럼 수많은 클래스와 데코레이터로 쪼개어 놓았는가?"**입니다. Chapter 4에서는 원시 HTTP 서버의 한계에서 출발해 NestJS 아키텍처가 존재하는 필연적인 이유를 밝히고, 단일 스레드 서버에서 수백 명의 요청 데이터를 섞이지 않게 추적하는 **`AsyncLocalStorage` 컨텍스트 전파**와 **프로덕션 관측성(구조화 로깅·분산 추적·RED 메트릭)** 체계를 구축합니다.

---

<a id="nestjs-ioc-di-architecture"></a>
### `4.8` 원시 HTTP 서버의 한계와 NestJS IoC/DI 아키텍처

**백엔드 기초 — 원시 서버의 붕괴와 제어의 역전(IoC) · 의존성 주입(DI):**
Node.js 내장 `node:http` 모듈만으로도 당장 동작하는 웹 서버를 15줄 만에 만들 수 있습니다.

```typescript
import http from 'node:http';

const server = http.createServer(async (req, res) => {
  if (req.method === 'POST' && req.url === '/orders') {
    const db = new PostgresDatabase();      // 매번 직접 의존 객체 생성 (강한 결합)
    const pgClient = new TossPayClient();   // 테스트 시 가짜(Mock) 결제사로 교체 불가
    // 바디 스트림 조립, JSON 검증, 권한 체크, 에러 처리를 모두 이 if문 안에서 수동 수행...
  }
});
```

엔드포인트가 3개일 때는 이 코드로도 충분하지만, API가 50개로 늘어나는 순간 세 가지 구조적 재앙이 터집니다.
1. **라우팅과 횡단 관심사(Cross-cutting Concerns)의 뒤엉킴:** 모든 `if` 분기마다 로그인 토큰 확인, 입력 JSON 타입 검증, 에러 응답 포맷팅, 실행 시간 로깅 코드가 복사·붙여넣기로 중복됩니다.
2. **강한 결합(Tight Coupling)으로 인한 테스트 불가능성:** 주문 로직 안에서 `new TossPayClient()`를 직접 호출해 버리면, 자동화 테스트를 돌릴 때마다 실제 결제가 일어나거나 외부 서버 없이는 비즈니스 로직을 검증할 수 없게 됩니다.
3. **메모리와 커넥션 낭비:** 요청이 들어올 때마다 서비스와 DB 클라이언트를 `new`로 새로 찍어내면 Chapter 3에서 배운 V8 힙 할당 압박과 TCP 커넥션 고갈이 발생합니다.

이 문제를 해결하는 소프트웨어 공학의 핵심 원리가 **제어의 역전(IoC, Inversion of Control)**과 **의존성 주입(DI, Dependency Injection)**입니다.
* **의존성 주입(DI):** `OrdersService`가 직접 `new OrdersRepository()`를 호출해 부품을 조달하는 대신, **생성자(`constructor`) 파라미터로 필요한 부품의 규격만 선언해 외부에서 꽂아주도록(주입받도록)** 코드를 짜는 방식입니다.
* **제어의 역전(IoC) 컨테이너:** 개발자 대신 프레임워크(NestJS 런타임)가 서버 부트스트랩 시점에 모든 클래스의 생성자 타입 메타데이터를 읽어 **의존성 그래프(Dependency Graph)**를 계산하고, 필요한 인스턴스를 딱 1번씩만 생성(**Singleton**)해 서로 조립해 주는 중앙 공장입니다.

라이브 코딩 테스트에서 요구사항을 받자마자 흔들림 없이 코드를 써 내려가려면, NestJS가 강제하는 3대 기본 구성 요소(`Module`, `Controller`, `Provider`)의 역할 분담과 메모리 상주 방식을 정확히 이해하고 손에 익혀야 합니다.

NestJS 애플리케이션은 기능 도메인 단위(예: 주문, 회원, 결제)로 묶인 **모듈 트리(Module Graph)**로 구성되며, 각 모듈 내부는 엄격히 세 역할로 나뉩니다.

* **`@Controller()` (HTTP 입출력 어댑터 계층):** 오직 경로 라우팅(`@Get`, `@Post`), 쿼리·파라미터·바디 추출, HTTP 상태 코드 반환만 담당합니다. 이곳에 비즈니스 계산이나 SQL을 적는 순간 CLI 배치나 메시지 큐 워커에서 해당 로직을 재사용할 수 없게 됩니다.
* **`@Injectable()` (Provider — 비즈니스 및 인프라 계층):** IoC 컨테이너가 생성·관리할 수 있는 모든 부품(Service, Repository, 외부 API 클라이언트, 헬퍼)입니다. 별도 옵션을 주지 않으면 서버 기동 시 단 1개만 생성되어 **V8 Old Space에 상주하는 싱글턴(Singleton)**으로 동작합니다.
* **`@Module()` (조립 설계도):** IoC 컨테이너에게 *"이 도메인에서는 어떤 컨트롤러를 노출하고(`controllers`), 어떤 프로바이더들을 생성해 조립하며(`providers`), 그중 무엇을 다른 모듈에 빌려줄 것인가(`exports`)"*를 선언하는 캡슐화 경계입니다.

TypeScript의 `tsconfig.json`에 `"experimentalDecorators": true`와 `"emitDecoratorMetadata": true`가 켜져 있으면, 컴파일러가 생성자 파라미터 타입을 런타임 메타데이터로 남겨 NestJS IoC 컨테이너가 자동으로 의존성을 꽂아줍니다. 라이브 코딩의 시작점이 되는 가장 정석적인 모듈 골격은 다음과 같습니다.

```typescript
// orders.service.ts — HTTP(req/res)의 존재를 전혀 모르는 순수 비즈니스 프로바이더
import { Injectable } from '@nestjs/common';

export interface OrderRecord {
  id: string;
  userId: string;
  amount: number;
}

@Injectable()
export class OrdersService {
  // 실무에서는 Ch 6에서 다룰 Repository 인터페이스를 생성자 DI로 주입받는다.
  async createOrder(userId: string, amount: number): Promise<OrderRecord> {
    return {
      id: crypto.randomUUID(),
      userId,
      amount,
    };
  }
}

// orders.controller.ts — HTTP 요청 수신 및 서비스 위임만 담당하는 얇은(Thin) 컨트롤러
import { Body, Controller, HttpCode, HttpStatus, Post } from '@nestjs/common';

@Controller('orders')
export class OrdersController {
  // IoC 컨테이너가 부트스트랩 시 생성한 싱글턴 OrdersService 인스턴스를 자동 주입
  constructor(private readonly ordersService: OrdersService) {}

  @Post()
  @HttpCode(HttpStatus.CREATED)
  async create(@Body() body: { userId: string; amount: number }): Promise<OrderRecord> {
    return this.ordersService.createOrder(body.userId, body.amount);
  }
}

// orders.module.ts — 도메인 캡슐화 단위
import { Module } from '@nestjs/common';

@Module({
  controllers: [OrdersController],
  providers: [OrdersService],
  exports: [OrdersService], // 외부 모듈(예: PaymentsModule)에서 OrdersService 주입이 필요할 때만 공개
})
export class OrdersModule {}
```

* **순환 의존성(Circular Dependency)으로 인한 부트스트랩 크래시:** `OrdersService`가 생성자에서 `PaymentsService`를 주입받고, 동시에 `PaymentsService`가 생성자에서 `OrdersService`를 주입받으면 IoC 컨테이너가 누구를 먼저 `new`로 생성해야 할지 결정하지 못해 서버 기동 즉시 에러를 뱉으며 멈춥니다. NestJS는 임시방편으로 `forwardRef(() => ...)`를 제공하지만, 이는 설계 결합도가 잘못되었다는 신호이므로 **공통 하위 서비스를 분리하거나 도메인 이벤트로 의존 방향을 단방향화**하여 해결해야 합니다.
* **싱글턴 인스턴스 변수 오염 사고 (치명적 함정):** `OrdersService`는 서버 프로세스 전체에 **단 1개만 존재하는 공유 객체**입니다. 만약 입문자가 이 클래스 멤버 변수로 `private currentUserId: string;`을 선언하고 요청 초기에 `this.currentUserId = req.user.id`를 대입한 뒤 `await db.query(...)`를 호출하면 어떻게 될까요? `await`로 DB 응답을 기다리는 `20ms` 사이에 다른 사용자 B의 요청이 치고 들어와 `this.currentUserId`를 B의 ID로 덮어버리고, 깨어난 사용자 A의 결제 로직이 **사용자 B의 계좌에서 돈을 빼가는 대참사(Race Condition / State Bleed)**가 일어납니다. 따라서 **싱글턴 프로바이더의 멤버 변수에는 요청별 가변 상태를 절대 저장해서는 안 됩니다.**

> **실전 치트시트 (4.8절)**
> * **기술 인터뷰:** "NestJS에서 IoC/DI를 사용하는 이유와 기본 프로바이더의 메모리 생명주기는 무엇인가요?" → 객체 생성과 생명주기 관리를 프레임워크 컨테이너에 위임해 계층 간 결합도를 낮추고 단위 테스트 시 Mock 객체 교체를 용이하게 하기 위함입니다. 기본 프로바이더는 부트스트랩 시 1회 생성되어 V8 Old Space에 상주하는 싱글턴이므로, 요청마다 인스턴스를 새로 할당하는 GC 비용을 제거하지만 인스턴스 필드에 요청별 가변 상태를 두면 동시 요청 간 데이터 오염이 발생합니다.
> * **라이브 코딩:** 과제를 시작하면 하나의 거대 파일에 다 몰아넣지 말고 최소 `controller.ts`(HTTP 입출력), `service.ts`(도메인 규칙), `module.ts`(조립) 3파일 구조를 먼저 잡으십시오. 채점자는 첫 5분 만에 지원자의 계층 분리 습관을 파악합니다.
> * **실무 운영:** 모듈 간 의존성이 거미줄처럼 얽히는 것을 막기 위해 `@Global()` 데코레이터 남발을 금지하고(로거·설정·CLS 등 코어 인프라 모듈에만 허용), 도메인 모듈은 명시적 `imports`/`exports`만 사용하십시오.

---

<a id="nestjs-lifecycle-and-provider-scope-bubbling"></a>
### `5.1` NestJS 요청 실행 파이프라인과 프로바이더 스코프의 함정

**백엔드 기초 — HTTP 어댑터와 요청 수명주기(Request Lifecycle) 5단계:**
NestJS는 밑바닥에서 TCP 소켓을 직접 파싱하지 않고, 검증된 Node.js 웹 프레임워크인 **Express**(기본값, `@nestjs/platform-express`) 또는 고성능 **Fastify**(`@nestjs/platform-fastify`)를 **HTTP 어댑터(Adapter)**로 깔고 그 위에서 동작합니다. 덕분에 비즈니스 코드를 한 줄도 안 고치고 하부 HTTP 엔진만 교체할 수 있습니다.

클라이언트가 보낸 HTTP 요청이 어댑터를 통과해 컨트롤러에 닿고 다시 응답으로 나가기까지는 **정확히 고정된 5단계 관문(파이프라인)**을 순서대로 거칩니다. 이 실행 순서와 각 관문의 책임 경계는 면접 단골 질문이자 실무 설계의 뼈대입니다.

| 실행 순서 | 파이프라인 계층 | 핵심 역할 및 대표 구현물 | 실패 시 기본 반환 코드 |
| :---: | :--- | :--- | :---: |
| **1단계** | **Middleware** | 라우트 매칭 직전 원시 `req`/`res` 수준 처리 (요청 로깅 시작, CORS, 바디 파서, 요청 컨텍스트 초기화). 실행 컨텍스트(어떤 컨트롤러 메서드로 갈지)를 아직 모름. | 직접 제어 (`next(err)`) |
| **2단계** | **Guard (`CanActivate`)** | **인증·인가(Authentication & Authorization) 전담.** `ExecutionContext`를 통해 대상 컨트롤러·메서드의 커스텀 데코레이터(`@Roles('ADMIN')`)를 읽고 통과(`true`)/차단(`false`) 결정. | `401` / `403 Forbidden` |
| **3단계 (전)** | **Interceptor (Pre)** | 컨트롤러 실행 **직전** 가로채기 (실행 시간 타이머 시작, 캐시 히트 시 컨트롤러 우회 반환, 응답 타임아웃 설정). RxJS `Observable` 스트림 제어. | 상황에 따름 |
| **4단계** | **Pipe (`PipeTransform`)** | 컨트롤러 파라미터 바인딩 직전 **입력 데이터 변환(Transformation) 및 스키마 검증(Validation).** 예: 문자열 `'123'`을 숫자로 변환, DTO 화이트리스트 검사. | `400 Bad Request` |
| **본체** | **Controller → Service** | 검증이 끝난 깨끗한 파라미터로 비즈니스 로직 실행 및 결과 객체 반환. | 정상 (`200` / `201`) |
| **3단계 (후)** | **Interceptor (Post)** | 컨트롤러 반환값을 가로채 공통 응답 봉투(`{ data, meta }`)로 감싸거나 민감 필드 직렬화 제외, 소요 시간 계측 완료. | 정상 |
| **5단계** | **Exception Filter** | 앞선 **2~4단계와 컨트롤러/서비스 어디서든 `throw`된 예외**를 한곳에서 포착해 정규화된 에러 JSON과 HTTP 상태 코드로 변환(미들웨어 에러는 별도 주의 필요 — Ch 8에서 상술). | 매핑된 `4xx` / `5xx` |

동일한 계층(예: Guard가 여러 개일 때) 안에서는 항상 **`Global(전역) → Controller(클래스) → Route(메서드)`** 순서로 실행됩니다(단, Exception Filter만 구체적인 에러를 먼저 잡기 위해 `Route → Controller → Global` 역순으로 포착을 시도합니다).

4.8절 끝에서 우리는 *"싱글턴 서비스의 멤버 변수에 요청별 정보(`requestId`, 로그인한 `userId`)를 담으면 다른 사용자의 요청과 섞인다"*는 문제를 확인했습니다. 이때 NestJS 공식 문서를 처음 읽은 개발자들이 가장 쉽게 빠지는 유혹이 바로 프로바이더에 **`@Injectable({ scope: Scope.REQUEST })`** 옵션을 붙여 **요청마다 서비스 인스턴스를 새로 찍어내는 방식**입니다. 왜 실무 고성능 서버에서는 `Scope.REQUEST`를 금기시하는지 V8 메모리 원리(구획 4)로 증명해 보겠습니다.

**(Scope Bubbling의 덫):**
NestJS 프로바이더에는 세 가지 스코프가 있습니다: 싱글턴인 `Scope.DEFAULT`, 주입받는 곳마다 별도 생성하는 `Scope.TRANSIENT`, 그리고 HTTP 요청 1건마다 새로 인스턴스화하는 **`Scope.REQUEST`**입니다.

하위 유틸리티 클래스인 `AuditLogger` 딱 하나에만 `Scope.REQUEST`를 설정하면 IoC 컨테이너 내부에서 **스코프 전염(Scope Bubbling)** 현상이 일어납니다.
1. 요청마다 새로 만들어지는 `AuditLogger`를 주입받으려면, 그 부모인 `OrdersService`도 더 이상 싱글턴일 수 없어 **강제로 `Scope.REQUEST`로 격상**됩니다.
2. `OrdersService`를 주입받는 `OrdersController` 역시 **강제로 `Scope.REQUEST`로 전염**됩니다.
3. 결과적으로 초당 2,000건의 HTTP 요청이 들어오면, 원래 Old Space에 1개만 있으면 됐을 컨트롤러·서비스·레포지토리 의존성 트리 수십 개 객체를 **매초 수만 개씩 V8 New Space에 새로 생성하고 DI 그래프를 재조립**해야 합니다.

이로 인해 벤치마크 기준 전체 API 처리량(RPS)이 수십 % 급락하고 Minor GC(Scavenge)와 조기 승격 압박이 치솟습니다. 더욱이 백그라운드 크론잡(`@nestjs/schedule`)이나 메시지 큐 컨슈머처럼 HTTP 요청 바깥에서 실행되는 코드는 Request 스코프 프로바이더를 아예 직접 주입받지 못하는 구조적 제약까지 떠안게 됩니다.

> **실전 치트시트 (6.0절)**
> * **기술 인터뷰:** "NestJS의 요청 수명주기 순서와 `Scope.REQUEST` 사용을 지양해야 하는 이유를 설명해 보세요." → 요청은 `Middleware → Guard → Interceptor(Pre) → Pipe → Controller/Service → Interceptor(Post) → Exception Filter` 순으로 흐릅니다. 하위 프로바이더에 `Scope.REQUEST`를 쓰면 이를 주입받는 상위 서비스와 컨트롤러까지 모두 요청 스코프로 전염(Scope Bubbling)되어 매 요청마다 의존성 트리를 재할당하고 V8 GC 부하와 처리량 저하를 유발하므로, 모든 프로바이더는 싱글턴으로 유지하고 요청 컨텍스트는 `AsyncLocalStorage`로 분리해야 합니다.
> * **라이브 코딩:** 입력값 검사를 컨트롤러 `if (!body.email)`로 짜지 말고 `Pipe`에, 인증 검사를 서비스 코드에 섞지 말고 `Guard`에, 에러 포맷팅을 `try/catch` 복붙 대신 `ExceptionFilter`에 배치하면 NestJS 숙련도 점수를 만점으로 가져갑니다.
> * **실무 운영:** 어댑터를 Express에서 Fastify(`@nestjs/platform-fastify`)로 바꿀 경우 미들웨어의 `req`/`res` 타입 시그니처가 달라지므로, 프레임워크에 독립적인 로직은 가급적 Middleware 대신 **Guard나 Interceptor**로 작성하는 것이 이식성에 유리합니다.

---

<a id="async-local-storage-context-propagation"></a>
### `5.4` `AsyncLocalStorage`를 이용한 비동기 요청 컨텍스트 전파

문제 조건이 명확해졌습니다.
1. 모든 NestJS 컨트롤러·서비스·레포지토리는 성능과 메모리를 위해 **100% 싱글턴(Singleton)**으로 유지해야 합니다.
2. 비즈니스 함수 파라미터마다 `(ctx: RequestContext, orderId: string, ...)`처럼 컨텍스트 객체를 끝없이 넘기는 **컨텍스트 드릴링(Context Drilling)**으로 도메인 시그니처를 더럽히지 말아야 합니다.
3. 그럼에도 단일 스레드에서 수백 개 요청의 `await`가 교차 실행될 때, 현재 코드 줄이 **어느 요청(`requestId`, `userId`, DB 트랜잭션)에 속해 있는지** 절대 섞이지 않고 꺼내 쓸 수 있어야 합니다.

Java나 Go 같은 멀티스레드/코루틴 환경의 `ThreadLocal` / `context.Context` 역할을 단일 스레드 Node.js에서 완벽하게 수행하는 내장 코어 API가 바로 `node:async_hooks` 모듈의 **`AsyncLocalStorage` (ALS)**입니다. (NestJS 실무 생태계에서 표준처럼 쓰이는 `nestjs-cls` 라이브러리 역시 내부 엔진이 바로 이 `AsyncLocalStorage`입니다.)

단일 스레드인데 어떻게 변수 공간이 요청별로 격리될까요?
Node.js 런타임은 (`async_hooks` 기반 전파가 기본이며, **Node 24 계열에서 기본 활성화된 `AsyncContextFrame` 구현**에서는 컨텍스트 프레임 방식으로 전파됩니다. 이전 버전에는 해당하지 않습니다) 모든 비동기 작업(새 `Promise` 생성, `await` 일시 중지 후 재개, `setTimeout`, 소켓 I/O 콜백)이 파생될 때마다 **부모 실행 흐름이 들고 있던 컨텍스트 프레임 포인터를 자식 비동기 리소스에 자동으로 복사해 매달아 줍니다**.

1. 요청 진입점(미들웨어 또는 최상위 인터셉터)에서 **`als.run(storeObject, () => next())`**를 호출해 해당 요청 전용 저장소(`storeObject`)와 실행 범위를 엽니다.
2. 그 콜백 안에서 실행되는 컨트롤러 → 서비스 → 레포지토리 → 로거 등 아무리 깊은 `async/await` 체인 내부에서든 **`als.getStore()`**를 호출하면, 런타임이 현재 재개된 마이크로태스크에 매달린 바로 그 요청의 `storeObject`를 정확히 찾아 반환합니다.
3. 동시에 다른 500명의 요청이 `await` 중이더라도 각자의 비동기 체인마다 서로 다른 `storeObject` 참조 포인터가 매달려 있으므로 데이터 간섭이 구조적으로 차단됩니다.

NestJS 프로젝트에서 외부 패키지 없이도 즉시 재사용할 수 있고, 추후 Chapter 7의 트랜잭션 전파까지 확장 가능한 타입 안전 **CLS(Continuation-Local Storage) 모듈**을 직접 구현해 보겠습니다.

```typescript
// common/cls/request-context.ts
import { Injectable, NestMiddleware } from '@nestjs/common';
import { AsyncLocalStorage } from 'node:async_hooks';
import crypto from 'node:crypto';
import type { Request, Response, NextFunction } from 'express';

export interface RequestStore {
  requestId: string;
  traceparent?: string;
  userId?: string;
  startTimeNs: bigint;
}

@Injectable()
export class RequestContextService {
  private readonly als = new AsyncLocalStorage<RequestStore>();

  runWithContext<T>(store: RequestStore, callback: () => T): T {
    return this.als.run(store, callback);
  }

  getStore(): RequestStore | undefined {
    return this.als.getStore();
  }

  getRequestId(): string {
    return this.als.getStore()?.requestId ?? 'system-background';
  }

  setAuthenticatedUser(userId: string): void {
    const store = this.als.getStore();
    if (store) {
      store.userId = userId; // 같은 요청 체인 내 하위 서비스/로거에서 즉시 조회 가능
    }
  }
}

// 진입 미들웨어: 모든 HTTP 요청의 가장 바깥쪽에서 ALS 컨텍스트를 생성 및 바인딩
@Injectable()
export class RequestContextMiddleware implements NestMiddleware {
  constructor(private readonly ctxService: RequestContextService) {}

  use(req: Request, res: Response, next: NextFunction): void {
    const incomingReqId = req.header('x-request-id');
    const traceparent = req.header('traceparent');
    const requestId = incomingReqId && incomingReqId.length <= 128
      ? incomingReqId
      : crypto.randomUUID();

    // 클라이언트 및 게이트웨이 대조를 위해 응답 헤더에도 동일 ID 부착
    res.setHeader('x-request-id', requestId);

    const store: RequestStore = {
      requestId,
      traceparent,
      startTimeNs: process.hrtime.bigint(),
    };

    // next() 이후 이어지는 모든 Guard -> Interceptor -> Pipe -> Service -> DB 호출에 store 자동 전파
    this.ctxService.runWithContext(store, () => next());
  }
}
```

이제 싱글턴인 `OrdersService`나 DB 래퍼 어디서든 함수 인자를 전혀 바꾸지 않고도 `this.ctxService.getRequestId()`를 호출하면 현재 요청의 고유 ID가 정확히 반환됩니다.

* **커스텀 큐·레거시 콜백 풀에서의 컨텍스트 유실(Context Loss) 또는 교차 오염:** `native Promise`(`async/await`)나 내장 타이머는 컨텍스트가 100% 자동 전파됩니다. 그러나 **콜백 기반 레거시 라이브러리나 직접 짠 인메모리 작업 큐/커넥션 풀**이 요청 진입 **이전(부트스트랩 시점)**에 미리 만들어 둔 `EventEmitter`나 단일 공유 큐에서 콜백을 꺼내 실행하면, 콜백이 실행되는 시점의 컨텍스트가 증발(`undefined`)하거나 큐를 깨운 직전 다른 요청의 `store`가 섞이는 미묘한 버그가 터집니다. 이런 커스텀 풀링 코드를 작성할 때는 작업 함수를 큐에 넣는 순간 `AsyncLocalStorage.snapshot()` 또는 `AsyncResource.bind(fn)`로 현재 요청의 컨텍스트를 함수에 명시적으로 박제(Binding)해 두어야 합니다.
* **성능 오버헤드 트레이드오프:** 초기 Node.js 버전에서는 `async_hooks` 활성화 시 비동기 작업마다 훅이 실행되어 성능 저하가 컸으나, **이후 Node.js 버전들에서 `AsyncLocalStorage` 구현이 계속 개선(v24의 `AsyncContextFrame` 등)**되어 일반 웹 API 워크로드에서의 오버헤드가 무시할 수 있는 수준(수 % 미만)으로 줄어들었습니다. 단, 초당 수백만 번 Promise를 생성하는 극단적인 인메모리 마이크로 연산 루프 안에서는 여전히 컨텍스트 추적 비용이 누적될 수 있으므로, 요청 진입점에서는 1회 `run()`만 걸고 내부 핫 루프에서는 불필요한 중첩 `run()` 호출을 피한 뒤 벤치마크로 검증하는 것이 정석입니다.

```typescript
import { AsyncResource } from 'node:async_hooks';

// 커스텀 배치/커넥션 대기열에 콜백을 넣을 때 현재 요청의 ALS 컨텍스트 유실을 막는 바인딩 패턴
export function enqueueCallbackSafely(queue: Array<() => void>, task: () => void): void {
  // 큐에 등록하는 시점의 AsyncLocalStorage store를 task 함수에 안전하게 고정
  queue.push(AsyncResource.bind(task));
}
```

> **실전 치트시트 (5.4절)**
> * **기술 인터뷰:** "`AsyncLocalStorage`의 동작 원리와 NestJS에서 `Scope.REQUEST` 대신 이를 사용하는 이유, 그리고 주의할 함정은 무엇인가요?" → `async_hooks`(최신 Node에서는 V8 `AsyncContextFrame`)를 통해 `als.run()` 내부에서 파생되는 모든 Promise·타이머·I/O 콜백 체인에 요청별 스토어를 자동 전파하는 메커니즘입니다. 모든 프로바이더를 싱글턴으로 유지하면서 함수 인자 오염 없이 `traceId`나 트랜잭션을 격리할 수 있어 `Scope.REQUEST`의 GC·성능 저하를 해결합니다. 단, 컨텍스트 밖에서 생성된 커스텀 커넥션 풀/이벤트 큐 콜백에서는 컨텍스트가 유실되거나 섞일 수 있으므로 `AsyncResource.bind`로 바인딩해야 합니다.
> * **라이브 코딩:** 요청별 사용자 정보나 추적 ID가 필요한 과제가 주어지면 위 `RequestContextService` 30줄을 작성해 글로벌 모듈로 등록하십시오. 아키텍처 완성도가 단숨에 시니어 레벨로 올라갑니다.
> * **실무 운영:** 직접 ALS 보일러플레이트를 관리하기보다 검증된 `nestjs-cls` 패키지를 도입하면 미들웨어·가드·인터셉터 초기화와 트랜잭션 플러그인(`@nestjs-cls/transactional`)까지 일관되게 통합할 수 있습니다.

---

<a id="structured-logging-traceparent-and-red"></a>
### `5.7` 구조화 로깅(JSON), W3C `traceparent` 전파 및 RED 관측 설계

**백엔드 기초 — 관측성(Observability)의 3대 축과 `console.log`의 실패:**
개발자 PC에서 혼자 테스트할 때는 `console.log('결제 시작:', orderId)` 한 줄이면 상황을 다 알 수 있습니다. 하지만 컨테이너 10대가 떠서 초당 500건의 요청을 동시에 처리하는 프로덕션 서버에서는 일반 문자열 `console.log`가 두 가지 치명적인 문제를 일으킵니다.

1. **인과관계 추적 불가능:** 단일 스레드에서 수백 명의 비동기 콜백이 1ms 단위로 교차 실행되므로, 표준 출력(stdout)에는 사용자 A의 주문 로그, 사용자 B의 로그인 에러, 사용자 C의 결제 로그가 뒤죽박죽 섞여 쏟아집니다. 정형화된 필드와 공통 추적 번호가 없으면 *"방금 결제 실패한 그 고객의 요청이 어떤 경로를 거쳤는지"* 검색(쿼리)할 수 없습니다.
2. **동기 포맷팅 비용:** `console.log`에 복잡한 중첩 객체를 넘기면 V8 메인 스레드에서 사람이 읽기 좋은 문자열로 동기 포맷팅하느라 불필요한 CPU 비용이 소모됩니다.

따라서 현대 분산 백엔드는 시스템 내부 상태를 파악하기 위해 역할이 다른 **관측성(Observability) 3대 축**을 분리해 구축합니다.
* **구조화 로그(Structured Logs):** 모든 로그를 줄바꿈 구분 단일 라인 **JSON(`{"ts":"...","level":"error","traceId":"...","msg":"..."}`)**으로 표준 출력(`stdout`)에 기록하여, 로그 수집기(Datadog, Elasticsearch, Loki 등)가 필드별로 즉시 인덱싱·검색할 수 있게 합니다.
* **분산 추적(Distributed Tracing):** 게이트웨이 → 주문 서버 → 결제 서버 → 외부 파트너로 HTTP 호출이 이어질 때, 표준 헤더인 **W3C `traceparent`**(예: `00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01`, 버전-전체추적ID-현재구간ID-플래그)를 바통처럼 넘겨 서비스 경계를 넘는 전체 호출 흐름을 하나로 엮습니다.
* **메트릭(Metrics):** 개별 이벤트 텍스트가 아니라, 시간대별 서버의 전반적인 건강 상태를 가벼운 숫자 시계열(카운터, 히스토그램)로 실시간 집계하여 알람 대시보드를 구동합니다.

4.3절에서 만든 `AsyncLocalStorage`(`RequestContextService`)가 진가를 발휘하는 첫 번째 실전 무대가 바로 이곳입니다. 진입 미들웨어에서 심어둔 `traceparent` / `requestId`를 **로거(JSON 직렬화 + 민감정보 마스킹)**와 **하류 외부 HTTP 클라이언트 헤더 주입**에 자동으로 연결하고, 이와 별도로 서비스 건강도를 감시하는 **RED 메트릭(`p99` 백분위)** 체계를 완성합니다.

프로덕션 관측 파이프라인은 세 가지 핵심 규칙으로 설계합니다.

1. **자동 컨텍스트 주입 + 민감 키 마스킹(Redaction) JSON 로거:**
   비즈니스 코드에서는 `logger.info('Order paid', { orderId })`만 호출하더라도, 로거 내부에서 `RequestContextService.getStore()`를 읽어 `traceId`와 `userId`를 JSON 필드에 자동 병합(Mixin)합니다. 이때 요청 헤더나 바디를 로깅하다가 **`authorization`(JWT 토큰), `password`, `cookie`, 카드번호(`cardNumber`) 같은 민감 정보가 그대로 찍히면 로그 저장소 자체가 대형 개인정보 유출 경로**가 되므로, 직렬화 직전에 금지 키를 `[REDACTED]`로 강제 치환해야 합니다. (실무에서는 초고속 JSON 로거인 `nestjs-pino`의 `redact` 옵션을 주로 사용하며, 아래 코드는 그 핵심 동작 원리를 그대로 구현한 것입니다.)
2. **하류(Downstream) HTTP 호출로의 추적 헤더 전파:**
   주문 서버가 내부 결제 서버를 부를 때 새 추적 번호를 만들어 버리면 추적이 끊깁니다. 외부/내부 HTTP 클라이언트 래퍼에서 `als.getStore()`의 `traceparent`와 `requestId`를 꺼내 발신 요청 헤더에 자동으로 실어 보냅니다.
3. **로그와 분리된 RED 메트릭과 히스토그램 백분위(`p50`/`p95`/`p99`):**
   마이크로서비스 API의 건강도는 **RED 방법론** 세 가지 지표로 감시합니다.
   * **R — Rate (요청률):** 초당 유입되는 HTTP 요청 수 (`http_requests_total`)
   * **E — Errors (실패율):** 전체 요청 대비 `5xx` 서버 에러 응답 비율 (`http_errors_total`)
   * **D — Duration (소요 시간 분포):** 요청 처리 지연 시간의 평균이 아닌 **히스토그램 백분위수(`p50`, `p95`, `p99`)**

아래는 ALS 컨텍스트와 결합된 **마스킹 구조화 로거**, **추적 전파 HTTP 래퍼**, 그리고 NestJS 전역 인터셉터 기반 **RED 지표 계측기**의 통합 구현입니다.

```typescript
// common/observability/structured-logger.service.ts
import { Injectable } from '@nestjs/common';
import { RequestContextService } from '../cls/request-context.js';

const SENSITIVE_KEYS = new Set([
  'authorization',
  'cookie',
  'set-cookie',
  'password',
  'refreshToken',
  'cardNumber',
  'cvv',
]);

function redactSensitiveFields(input: unknown, depth = 0): unknown {
  if (depth > 5 || input === null || typeof input !== 'object') return input;
  if (Array.isArray(input)) return input.map((item) => redactSensitiveFields(item, depth + 1));

  const sanitized: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(input as Record<string, unknown>)) {
    sanitized[key] = SENSITIVE_KEYS.has(key)
      ? '[REDACTED]'
      : redactSensitiveFields(value, depth + 1);
  }
  return sanitized;
}

@Injectable()
export class StructuredJsonLogger {
  constructor(private readonly ctx: RequestContextService) {}

  log(level: 'info' | 'warn' | 'error', msg: string, meta: Record<string, unknown> = {}): void {
    const store = this.ctx.getStore();
    const safeMeta = redactSensitiveFields(meta) as Record<string, unknown>;

    const entry = {
      ts: new Date().toISOString(),
      level,
      requestId: store?.requestId ?? 'system',
      traceparent: store?.traceparent,
      userId: store?.userId,
      msg,
      ...safeMeta,
    };

    // 비정형 console.log 대신 단일 줄 JSON 스트림으로 stdout 직접 기록
    process.stdout.write(JSON.stringify(entry) + '\n');
  }
}
```

하류 마이크로서비스 호출 시 추적 컨텍스트 전파와 RED 메트릭 인터셉터는 다음과 같이 맞물립니다.

```typescript
// common/observability/red-metrics.interceptor.ts
import {
  CallHandler,
  ExecutionContext,
  HttpException,
  Injectable,
  NestInterceptor,
} from '@nestjs/common';
import { Observable, tap } from 'rxjs';
import { StructuredJsonLogger } from './structured-logger.service.js';

@Injectable()
export class RedObservabilityInterceptor implements NestInterceptor {
  // 실무에서는 prom-client의 Counter / Histogram 인스턴스에 기록해 /metrics로 노출
  private totalRequests = 0;
  private total5xxErrors = 0;
  private readonly recentDurationsMs: number[] = [];

  constructor(private readonly logger: StructuredJsonLogger) {}

  intercept(context: ExecutionContext, next: CallHandler): Observable<unknown> {
    const http = context.switchToHttp();
    const req = http.getRequest<{ method: string; route?: { path?: string }; url: string }>();
    const res = http.getResponse<{ statusCode: number }>();
    const startNs = process.hrtime.bigint();

    // 카디널리티 폭발 방지를 위해 실제 ID(/orders/991) 대신 라우트 패턴(/orders/:id) 기준으로 집계
    const routePattern = req.route?.path ?? 'unmatched';
    this.totalRequests += 1; // [R] Rate 증가

    return next.handle().pipe(
      tap({
        next: () => this.recordCompletion(req.method, routePattern, res.statusCode, startNs),
        error: (err: unknown) => {
          const status = err instanceof HttpException ? err.getStatus() : 500;
          if (status >= 500) this.total5xxErrors += 1; // [E] 5xx Errors 증가
          this.recordCompletion(req.method, routePattern, status, startNs);
        },
      }),
    );
  }

  private recordCompletion(method: string, route: string, statusCode: number, startNs: bigint) {
    const durationMs = Number(process.hrtime.bigint() - startNs) / 1e6;

    // [D] Duration 백분위 산출용 슬라이딩 샘플 기록 (상한 10,000개 유지로 메모리 누수 차단)
    if (this.recentDurationsMs.length >= 10_000) this.recentDurationsMs.shift();
    this.recentDurationsMs.push(durationMs);

    this.logger.log(statusCode >= 500 ? 'error' : 'info', 'http_request_completed', {
      method,
      route,
      statusCode,
      durationMs: Number(durationMs.toFixed(2)),
    });
  }
}

// 하류 HTTP 호출 시 ALS에서 traceparent / x-request-id를 자동 주입하는 헬퍼
export async function fetchWithTraceContext(
  url: string,
  ctx: RequestContextService,
  init: RequestInit = {},
): Promise<Response> {
  const store = ctx.getStore();
  const headers = new Headers(init.headers);

  if (store?.requestId) headers.set('x-request-id', store.requestId);
  if (store?.traceparent) headers.set('traceparent', store.traceparent);

  return fetch(url, {
    ...init,
    headers,
    signal: init.signal ?? AbortSignal.timeout(3_000),
  });
}
```

* **평균(Average) 응답 시간 착시로 인한 결제 장애 방치:** 서버의 전체 트래픽 중 98%를 차지하는 단순 상품 조회 API가 `5ms` 만에 응답하고, 매출의 핵심인 **나머지 2%의 결제 승인 API가 외부 연동 장애로 `10,000ms(10초)` 타임아웃**을 내고 있다고 가정해 봅시다. 전체 요청의 산술 평균 응답 시간을 계산하면 `(0.98 × 5) + (0.02 × 10000) ≈ 205ms`밖에 나오지 않아 평균 그래프만 보는 운영팀은 결제가 전멸하고 있는 줄도 모른 채 정상이라고 착각합니다. 반면 히스토그램 **백분위수 `p99`(상위 1% 최악 지연)**를 감시하면 즉시 `10,000ms`로 치솟아 경보가 울립니다.
* **로그 기반 집계 vs 메트릭 분리 및 카디널리티 트레이드오프:** 모든 요청의 성공 로그에서 응답 시간을 사후 파싱해 대시보드를 그리면 트래픽 폭주 시 로그 수집 비용이 폭발하고 수집 지연 때문에 실시간 알람이 늦어집니다. 따라서 RED 지표는 로그와 분리된 경량 인메모리 메트릭(Prometheus 히스토그램 버킷 등)으로 수집하되, 메트릭 라벨(Tag)에는 절대 `userId`나 원본 URL(`/orders/uuid-1234`)처럼 종류가 무한한 **고카디널리티(High-cardinality) 값을 넣지 말고** 정규화된 라우트 템플릿(`/orders/:id`)만 넣고 상세 추적은 구조화 로그·트레이스의 `traceId`로 역할 분담해야 메트릭 서버의 메모리 폭발을 막을 수 있습니다.

> **실전 치트시트 (5.7절)**
> * **기술 인터뷰:** "분산 Node.js 환경에서 장애 추적을 위한 로깅·트레이싱 설계와 RED 메트릭에서 평균 대신 `p99`를 봐야 하는 이유는 무엇인가요?" → 단일 스레드에서 다수의 비동기 요청이 교차 실행되므로 진입 시점에 W3C `traceparent`나 Correlation ID를 `AsyncLocalStorage`에 바인딩해 모든 JSON 구조화 로그(민감 키 Redaction 필수)와 하류 HTTP 헤더에 자동 전파해야 합니다. 관측 지표는 Rate(요청량), Errors(실패율), Duration(지연시간)으로 구성하며, 평균값은 소수(예: 1~2%)의 치명적인 타임아웃 장애가 대다수 빠른 조회 응답에 희석되어 가려지므로 반드시 히스토그램 백분위(`p95`/`p99`)를 감시해야 합니다.
> * **라이브 코딩:** 과제에서 로깅 요구사항이 있을 때 `console.log` 대신 위와 같이 `requestId`, `method`, `statusCode`, `durationMs`를 찍는 `NestInterceptor` 하나를 글로벌 등록하면 관측성 설계 역량을 깔끔하게 증명할 수 있습니다.
> * **실무 운영:** Pino(`nestjs-pino`) 도입 시 `redact: ['req.headers.authorization', 'req.headers.cookie', '*.password']` 설정을 최우선으로 걸어 토큰과 비밀번호가 로그 파이프라인에 유입되는 사고를 차단하십시오.

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **IoC/DI와 싱글턴 생명주기** | `@Module`이 의존성 그래프를 계산해 `@Injectable` 프로바이더를 부트스트랩 시 V8 Old Space에 단 1회 싱글턴으로 조립하고 `@Controller`는 HTTP 어댑터 역할만 수행 | 싱글턴 서비스 필드에 요청별 가변 상태(`currentUserId`)를 저장하면 `await` 중 다른 요청이 덮어써 데이터 오염 발생, 양방향 주입 시 부트스트랩 순환 참조 크래시 | 프로바이더 멤버 가변 상태 금지, 순환 의존성은 `forwardRef` 대신 공통 하위 서비스·도메인 이벤트로 단방향 분리, `@Global()`은 코어 인프라만 제한 |
| **요청 파이프라인과 스코프 전염** | `Middleware -> Guard -> Interceptor(Pre) -> Pipe -> Controller/Service -> Interceptor(Post) -> Exception Filter` 순 실행(동일 계층은 `Global -> Controller -> Route`, 필터만 역순) | 하위 유틸에 `Scope.REQUEST` 적용 시 상위 서비스·컨트롤러까지 전염(Scope Bubbling)되어 매 요청 DI 그래프 재할당으로 Minor GC 급증·RPS 저하·큐/크론 주입 불가 | 모든 프로바이더를 `Scope.DEFAULT`(싱글턴)로 유지하고 역할별(인증은 `Guard`, 검증은 `Pipe`, 공통 응답·계측은 `Interceptor`, 에러 매핑은 `Filter`) 분리 |
| **비동기 컨텍스트 전파 (ALS)** | `AsyncLocalStorage`(Node 24 계열 `AsyncContextFrame`)가 `als.run(store, next)` 내부의 모든 Promise·타이머·I/O 체인에 요청별 `store` 포인터를 자동 전파 | `als.run()` 밖 부트스트랩 시점에 생성된 커스텀 작업 큐·레거시 콜백 풀에서 태스크 실행 시 컨텍스트 유실(`undefined`) 또는 직전 요청 `store` 교차 오염 | 진입 미들웨어에서 1회 `run()` 후 함수 인자 전달(Context Drilling) 없이 `getStore()` 조회, 커스텀 큐 등록 시 `AsyncResource.bind()`로 컨텍스트 고정 |
| **구조화 로그·추적·RED 메트릭** | `stdout` 단일 라인 JSON 로그에 `requestId`·`userId` 자동 병합, 하류 HTTP 요청에 W3C `traceparent` 헤더 전파, Rate·Errors·Duration(`p95`/`p99`) 계측 | 산술 평균 응답 시간만 감시해 소수 결제 API 타임아웃 장애를 놓침, 메트릭 라벨에 `userId`·원본 URL 사용 시 고카디널리티 폭발, 로그에 JWT·비밀번호 평문 유출 | 직렬화 직전 `authorization`·`password` 등 민감 키 `[REDACTED]` 마스킹, 메트릭은 라우트 패턴(`/orders/:id`) 기준 히스토그램 `p99` 알람 운영 |

> **면접 꼬리질문 1문장 방어선**
> - **Q. 요청별 `userId` 격리를 위해 `@Injectable({ scope: Scope.REQUEST })`를 쓰면 안 되는 이유는 무엇인가요?**
>   **A.** 하위 프로바이더 하나의 요청 스코프가 상위 서비스와 컨트롤러까지 전염(Scope Bubbling)되어 매 요청마다 의존성 트리를 새로 할당하면서 V8 GC 부하와 처리량 저하를 유발하고 비HTTP 워커 주입도 막히기 때문입니다.
> - **Q. `AsyncLocalStorage` 사용 시에도 요청 컨텍스트가 사라지거나 섞이는 예외 상황은 무엇이며 어떻게 막나요?**
>   **A.** 요청 진입 외부에서 미리 생성된 `EventEmitter`나 커스텀 콜백 큐는 실행 시점의 비동기 체인이 끊어져 컨텍스트가 유실되므로, 작업을 큐에 넣는 순간 `AsyncResource.bind`나 `AsyncLocalStorage.snapshot()`으로 현재 스토어를 명시적으로 바인딩해야 합니다.
> - **Q. API 평균 응답 시간이 `200ms`로 정상인데 결제 장애를 놓치지 않으려면 관측 지표를 어떻게 설계해야 하나요?**
>   **A.** 대다수 빠른 조회 응답에 소수 결제 타임아웃이 희석되는 평균의 착시를 피하기 위해 라우트 패턴 기준 RED 메트릭에서 히스토그램 백분위(`p95`/`p99`)를 감시하고, 상세 원인은 `traceparent`·`requestId`가 결합된 JSON 로그로 추적해야 합니다.

---

## 구획 6. 입력 검증 하드닝과 인증·인가 아키텍처 (Pipes & Guards) (`6.0 → 6.6`)

Chapter 4에서 요청이 서버 입구(Middleware)를 통과해 `RequestContextService`에 추적 번호를 남기는 흐름까지 구축했습니다. 이제 그 요청이 컨트롤러의 비즈니스 로직에 닿기 직전, NestJS 파이프라인의 핵심 방어선인 **`Pipe`(입력 검증·변환)**와 **`Guard`(인증·인가)**를 통과할 차례입니다.

백엔드 무경험자가 가장 많이 저지르는 실수는 프론트엔드 화면에서 이미 입력값을 검사했으니 백엔드로는 깨끗한 데이터만 들어올 것이라 믿는 것입니다. 공격자는 브라우저 화면을 거치지 않고 `curl`이나 스크립트로 조작된 HTTP 패킷을 서버 소켓에 직접 쏩니다. Chapter 5에서는 외부 입력이 만드는 치명적인 런타임 오염(**Prototype Pollution**, **SSRF**)을 차단하고, 무상태(Stateless) HTTP 위에서 안전한 로그인·권한 검증 체계(**KDF 해싱**, **쿠키 하드닝**, **JWT 폐기 및 Refresh Token 로테이션**)를 바닥부터 완성합니다.

---

<a id="validation-pipe-prototype-pollution-ssrf"></a>
### `6.0` DTO 스키마 검증(`ValidationPipe`)과 Prototype Pollution · SSRF 방어

**백엔드 기초 — TypeScript 타입 소거(Type Erasure)와 런타임 검증의 필연성:**
TypeScript 문법에 익숙한 입문자는 컨트롤러 코드에 `@Body() dto: CreateUserDto`라고 타입을 적어 두면, 잘못된 타입의 JSON이 들어왔을 때 TypeScript가 알아서 막아줄 것이라 착각하기 쉽습니다.

하지만 TypeScript의 `interface`와 타입 선언은 코드가 빌드(트랜스파일)되어 JavaScript로 변환되는 순간 **흔적도 없이 사라집니다(Type Erasure)**. 실제 Node.js V8 엔진 위에서 돌아가는 런타임에는 공격자가 숫자 필드인 `amount` 자리에 문자열이나 중첩 객체(`{"$gt": 0}`)를 넣어 보내도 그대로 통과합니다. 따라서 백엔드 서버는 소켓에서 파싱된 `unknown` 상태의 JSON 객체를 비즈니스 계층에 넘기기 전에 반드시 **런타임 스키마 검증기(NestJS의 `Pipe`)**를 거쳐 허용된 필드와 타입만 남기고 나머지는 쳐내야 합니다.

런타임 입력 검증을 생략하거나 허술하게 구현했을 때 Node.js 백엔드에서 터지는 가장 파괴적인 두 가지 공격이 바로 애플리케이션 전역 객체를 오염시키는 **프로토타입 오염(Prototype Pollution)**과 서버를 공격자의 프록시 좀비로 악용하는 **SSRF(Server-Side Request Forgery)**입니다.

두 공격이 성립하는 물리적 메커니즘과 NestJS 방어 코드를 순서대로 해부합니다.

1. **Prototype Pollution (프로토타입 오염) 메커니즘과 방어**
   JavaScript의 모든 일반 객체(`{}`)는 숨겨진 연결고리(`[[Prototype]]`, 코드상 `__proto__` 또는 `constructor.prototype`)를 통해 최상위 뿌리 객체인 **`Object.prototype`**을 공유합니다. 객체 `user`에서 `user.isAdmin` 프로퍼티를 읽을 때 `user` 자체에 해당 키가 없으면, V8 엔진은 연결된 `Object.prototype`까지 거슬러 올라가 키가 있는지 찾습니다.
   만약 사용자 설정 업데이트 API에서 스키마 검증 없이 재귀적인 깊은 병합(Deep Merge) 유틸리티를 실행할 때 공격자가 `{"__proto__": {"isAdmin": true}}`라는 JSON 바디를 보내면 어떻게 될까요? 병합 함수가 `target["__proto__"]["isAdmin"] = true`를 실행하는 순간 단일 요청 객체가 아니라 **현재 V8 프로세스 내 모든 일반 객체가 공유하는 `Object.prototype` 원본 자체가 변조**되어, 이후 다른 모든 사용자의 `if (session.isAdmin)` 권한 검사가 일제히 `true`로 뚫리는 대형 보안 사고가 발생합니다.

   이를 막는 2중 방어선입니다:
   * **1차(입구 차단):** NestJS 전역 `ValidationPipe`에 `whitelist: true`(DTO 클래스에 데코레이터가 명시되지 않은 모든 미정의 키 자동 제거)와 `forbidNonWhitelisted: true`를 강제해 `__proto__`, `constructor`, `prototype` 키가 컨트롤러 안으로 유입되는 경로 자체를 끊습니다. (또는 `zod` 같은 런타임 스키마 파서를 커스텀 `Pipe`로 결합합니다.)
   * **2차(자료구조 격리):** 사용자가 임의의 키 이름을 지정할 수 있는 동적 키-값 사전 데이터를 다룰 때는 일반 객체(`{}`) 대신 프로토타입 체인이 아예 없는 **`new Map()`**이나 **`Object.create(null)`**을 사용합니다.

2. **SSRF (서버 측 요청 위조)와 DNS Rebinding 방어**
   웹훅(Webhook) URL 등록 테스트, OG 태그(링크 미리보기) 수집, 외부 이미지 URL 가져오기처럼 **"사용자가 입력한 URL로 백엔드 서버가 대신 HTTP 요청을 보내는 기능"**에서 발생합니다.
   공격자가 입력창에 `[http://127.0.0.1:6379](http://127.0.0.1:6379)`(서버 내부 Redis)나 사설망 주소(`10.0.0.1`), 특히 AWS/GCP/클라우드 환경에서 인스턴스의 임시 관리자 자격증명(IAM Role Key)을 내려주는 **클라우드 메타데이터 특수 IP(`[http://169.254.169.254/latest/meta-data/](http://169.254.169.254/latest/meta-data/)...`)**를 입력하면, 방화벽 바깥의 공격자가 백엔드 서버를 발판 삼아 내부망 기밀을 그대로 탈취합니다.

   이때 단순히 입력 문자열을 정규식(`if (url.includes('127.0.0.1'))`)으로 검사하는 초보적 방어는 쉽게 우회됩니다:
   * **진법·IPv6 표기 우회:** `0x7f000001`(16진수), `2130706433`(정수), `::ffff:127.0.0.1`(IPv4 매핑 IPv6 주소)은 모두 똑같이 `127.0.0.1`로 접속됩니다.
   * **HTTP `302` 리다이렉트 우회:** 첫 URL은 안전한 공인 도메인(`[https://evil.com/hook](https://evil.com/hook)`)을 통과시킨 뒤, 해당 서버가 응답으로 `302 Found -> Location: [http://169.254.169.254/](http://169.254.169.254/)...`를 내려 HTTP 클라이언트가 자동으로 내부 IP를 따라가게 만듭니다.
   * **DNS Rebinding (시간차 공격):** 검증 함수가 먼저 `dns.lookup('evil.com')`을 호출했을 때는 정상 공인 IP(`1.2.3.4`, TTL 0초)를 반환해 검사를 통과하고, 직후 `fetch('[https://evil.com](https://evil.com)')`가 실제 두 번째 DNS 조회를 할 때 `169.254.169.254`로 응답을 바꿔치기합니다.

따라서 견고한 SSRF 방어는 문자열 검사가 아니라 **HTTP 클라이언트의 소켓 연결 직전 `lookup` 훅 내부에서 해석된 최종 IP가 공인 IP인지 검증해 그 IP로 즉시 연결(DNS Rebinding 차단)**하고, **자동 리다이렉트(`redirect: 'error'`)를 전면 차단**해야 완성됩니다.

```typescript
// common/security/safe-ssrf-client.service.ts
import { BadRequestException, Injectable, OnModuleDestroy } from '@nestjs/common';
import dns from 'node:dns';
import net from 'node:net';
import { BlockList } from 'node:net';
import { Agent, fetch as undiciFetch } from 'undici';

// 표준 사설망, 루프백, 링크 로컬(클라우드 메타데이터 169.254.169.254 포함) 대역 차단 목록
const internalIpBlockList = new BlockList();
internalIpBlockList.addSubnet('0.0.0.0', 8, 'ipv4');
internalIpBlockList.addSubnet('10.0.0.0', 8, 'ipv4');
internalIpBlockList.addSubnet('100.64.0.0', 10, 'ipv4');   // Carrier-grade NAT
internalIpBlockList.addSubnet('127.0.0.0', 8, 'ipv4');     // Loopback
internalIpBlockList.addSubnet('169.254.0.0', 16, 'ipv4');  // Cloud Metadata (AWS/GCP/Azure)
internalIpBlockList.addSubnet('172.16.0.0', 12, 'ipv4');
internalIpBlockList.addSubnet('192.168.0.0', 16, 'ipv4');
internalIpBlockList.addAddress('::1', 'ipv6');
internalIpBlockList.addSubnet('fc00::', 7, 'ipv6');        // IPv6 Unique Local
internalIpBlockList.addSubnet('fe80::', 10, 'ipv6');       // IPv6 Link-Local

export function isBlockedInternalIp(ip: string): boolean {
  // IPv4-mapped IPv6 (예: ::ffff:127.0.0.1) 정규화 처리
  const normalized = ip.toLowerCase().startsWith('::ffff:') ? ip.slice(7) : ip;
  const version = net.isIP(normalized);
  if (version === 0) return true;
  return internalIpBlockList.check(normalized, version === 4 ? 'ipv4' : 'ipv6');
}

@Injectable()
export class SafeWebhookClient implements OnModuleDestroy {
  // 소켓 연결 시점 lookup 훅에서 직접 IP를 검증해 그대로 연결하므로 DNS Rebinding이 불가능함
  private readonly ssrfSafeAgent = new Agent({
    connect: {
      lookup: (hostname, options, callback) => {
        // net.connect가 options.all=true(Happy Eyeballs)로 호출하면 콜백 시그니처가 (err, addresses[])로 달라집니다.
        const wantsAll = Boolean((options as { all?: boolean }).all);
        dns.lookup(hostname, { ...options, all: true }, (err, addresses) => {
          if (err || addresses.length === 0) {
            return callback(err ?? new Error('DNS resolution failed'), '', 4);
          }
          for (const record of addresses) {
            if (isBlockedInternalIp(record.address)) {
              return callback(new BadRequestException(`Blocked internal target IP: ${record.address}`), '', 4);
            }
          }
          // 검증을 통과한 "바로 그 주소들"로만 연결해 DNS Rebinding(검증 후 재조회) 여지를 없앱니다.
          if (wantsAll) return (callback as any)(null, addresses);
          callback(null, addresses[0].address, addresses[0].family);
        });
      },
    },
  });

  async sendSafeWebhook(rawUrl: string, payload: Record<string, unknown>): Promise<number> {
    let parsed: URL;
    try {
      parsed = new URL(rawUrl);
    } catch {
      throw new BadRequestException('Invalid URL format');
    }

    // 1) 프로토콜 화이트리스트 강제 (file://, gopher://, http:// 차단)
    if (parsed.protocol !== 'https:') {
      throw new BadRequestException('Only HTTPS webhook URLs are allowed');
    }

    // 2) 자동 리다이렉트 차단(redirect: 'error') + 소켓 레벨 IP 검증 에이전트 결합
    const res = await undiciFetch(parsed, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(payload),
      dispatcher: this.ssrfSafeAgent,
      redirect: 'error',
      signal: AbortSignal.timeout(3_000),
    });

    return res.status;
  }

  async onModuleDestroy() {
    await this.ssrfSafeAgent.close();
  }
}
```

* **`assertSafeUrl(url)` 선행 검사 후 일반 `fetch(url)` 호출 시 DNS Rebinding 피격:** 많은 실무 코드가 먼저 `dns.lookup`으로 안전성을 확인한 뒤 그 아래 줄에서 기본 `fetch(url)`를 따로 호출합니다. 이 짧은 찰나(TOCTOU: Time-of-Check to Time-of-Use)에 공격자의 네임서버가 응답 IP를 `169.254.169.254`로 바꿔치기하면 방어선이 무력화되므로, 반드시 위 코드처럼 **연결 에이전트의 `lookup` 콜백 내부에서 검증된 IP를 소켓에 직결**해야 합니다.
* **유연성 vs 보안 엄격성 트레이드오프:** `ValidationPipe`에 `forbidNonWhitelisted: true`를 켜면 프론트엔드가 실수로 여분 필드를 하나만 더 보내도 `400 Bad Request`가 발생해 클라이언트 하위 호환성 관리가 깐깐해지지만, 외부 공개 API에서 알 수 없는 프로퍼티 병합으로 인한 Prototype Pollution과 Mass Assignment(예: 일반 유저가 가입 JSON에 `"role": "ADMIN"`을 몰래 끼워 넣는 공격)를 입구에서 완벽히 소멸시킬 수 있습니다.

> **실전 치트시트 (6.0절)**
> * **기술 인터뷰:** "Node.js 백엔드에서 SSRF와 Prototype Pollution이 발생하는 원리와 우회 없는 방어 설계를 설명하세요." → Prototype Pollution은 검증 없는 깊은 객체 병합 시 `__proto__` 경로로 `Object.prototype` 원본을 오염시켜 전역 속성 검사를 무력화하는 공격이며, DTO 화이트리스트 검증과 `Map`/`Object.create(null)` 사용으로 방어합니다. SSRF는 사용자 입력 URL을 서버가 호출할 때 클라우드 메타데이터(`169.254.169.254`)나 내부망을 찌르는 공격으로, 진법 변환·IPv6 매핑·`302` 리다이렉트·DNS Rebinding 우회를 막기 위해 HTTPS 강제, 자동 리다이렉트 비활성화, 그리고 소켓 연결 직전 커스텀 `lookup` 훅에서의 공인 IP 검증을 결합해야 합니다.
> * **라이브 코딩:** NestJS 부트스트랩(`main.ts`)이나 테스트 셋업 시 무조건 `app.useGlobalPipes(new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true }))` 한 줄을 기본 장착하고 시작하십시오.
> * **실무 운영:** Lodash 구버전이나 직접 작성한 재귀 `deepMerge` 함수에서는 반드시 `if (key === '__proto__' || key === 'constructor' || key === 'prototype') continue;` 가드 조건이 들어있는지 전수 점검하십시오.

---

<a id="kdf-scrypt-bcrypt-and-session-cookies"></a>
### `6.3` HTTP 무상태성, 비밀번호 KDF 해싱(`scrypt`/`bcrypt`)과 세션 쿠키 하드닝

**백엔드 기초 — HTTP Stateless, 암호화 vs 해싱, 그리고 XSS vs CSRF:**
인증 아키텍처를 설계하려면 먼저 웹의 3가지 근본 전제를 정확히 구분해야 합니다.

1. **HTTP의 무상태성(Stateless):** HTTP 프로토콜은 기본적으로 직전 요청을 전혀 기억하지 못합니다. 방금 `/login` API에 아이디·비밀번호를 보내 성공했더라도, 1초 뒤 `/orders` API를 호출할 때 **"내가 아까 로그인한 그 사람이다"**라는 증표(세션 쿠키 또는 토큰)를 매 요청 헤더마다 실어 보내지 않으면 서버는 누구인지 알 수 없습니다.
2. **양방향 암호화(Encryption) vs 단방향 해싱(Hashing):**
   * **암호화(`AES-256` 등):** 비밀키만 있으면 암호문을 다시 원래 평문으로 되돌릴(복호화) 수 있습니다. 전화번호나 계좌번호처럼 서버가 다시 원래 값을 읽어야 하는 데이터에 씁니다.
   * **단방향 해싱(`SHA-256`, `scrypt`, `bcrypt` 등):** 평문을 고정 길이 다이제스트로 짓이겨 놓아 **절대로 원래 평문으로 역산할 수 없습니다**. 사용자 비밀번호는 DB가 통째로 해킹당하더라도 운영자조차 원래 비밀번호를 알 수 없도록 반드시 **단방향 해싱**으로만 저장하고, 로그인 시에는 입력값을 똑같이 해싱해 저장된 결과값과 비교합니다.
3. **브라우저 양대 공격 모델 — XSS vs CSRF:**
   * **XSS (Cross-Site Scripting):** 게시판 글 등에 악성 `<script>`가 심어져 피해자의 브라우저 안에서 공격자의 JavaScript 코드가 실행되는 공격입니다. JS로 읽을 수 있는 저장소(`window.localStorage`)에 인증 토큰을 넣어두면 XSS 한 방에 토큰이 통째로 탈취됩니다.
   * **CSRF (Cross-Site Request Forgery):** 피해자가 은행 사이트에 로그인된 상태에서 공격자가 만든 낚시 사이트에 접속했을 때, 브라우저가 은행 도메인으로 가는 요청에 **쿠키를 자동으로 실어 보내는 특성**을 악용해 피해자 몰래 송금 요청을 발생시키는 공격입니다.

비밀번호를 단방향 해시로 저장해야 한다는 것만 듣고 Node.js 내장 `crypto.createHash('sha256')`을 로그인 서비스에 쓰는 순간 보안 면접에서는 즉시 탈락입니다. 또한 구획 3.1에서 배운 **libuv 스레드풀(기본 4개) 경합** 원리가 비밀번호 해싱 함수 선택과 직접 맞물려 있다는 점을 모르면 로그인 트래픽이 몰릴 때 서버 전체가 멈추는 장애를 겪게 됩니다.

1. **왜 `SHA-256`은 위험하고 저속 KDF(`scrypt`, `bcrypt`, `argon2`)가 필수인가**
   `SHA-256`은 본래 파일 무결성 검증 등을 위해 **초당 수십억 번 연산할 수 있도록 극도로 빠르게 설계된 해시**입니다. DB가 유출되었을 때 최신 GPU 클러스터로 모든 영문·숫자 조합을 대입(Brute-force)하면 `SHA-256` 해시는 순식간에 뚫립니다.
   따라서 비밀번호 저장에는 **의도적으로 CPU 연산 횟수와 메모리 요구량을 무겁게 조절할 수 있는 키 파생 함수(KDF, Key Derivation Function)**에 사용자마다 무작위로 생성한 **16바이트 이상의 고유 솔트(Salt, 무지개 테이블 사전 공격 무력화)**를 결합해야 합니다:
   * **`crypto.scrypt` (Node.js 내장 표준):** 외부 C++ 네이티브 의존성 없이 즉시 쓸 수 있으며 CPU 비용(`N >= 32768`)뿐 아니라 메모리 비용(`r: 8, p: 1`)까지 함께 높여 GPU 병렬 크래킹 저항성이 뛰어납니다.
   * **`bcrypt`:** 검증된 업계 표준(권장 `cost >= 12`)이지만, **입력 비밀번호의 앞 `72바이트`까지만 해싱에 반영하고 뒷부분은 잘라버리는 구조적 한계**가 있어 너무 긴 패스프레이즈나 한글 다중 바이트 조합 시 주의해야 합니다.
   * **`argon2` (`argon2id`):** 현대 암호학 경진대회 우승 알고리즘으로 보안성이 가장 높습니다.

2. **타이밍 공격(Timing Attack) 방어용 상수 시간 비교(`timingSafeEqual`)**
   일반 문자열 비교(`hashA === hashB`)는 첫 바이트가 틀리면 `0.001µs` 만에 즉시 `false`를 반환하고, 앞 10바이트가 맞으면 조금 더 늦게 `false`를 반환합니다. 정밀한 공격자는 수만 번의 응답 시간 미세 차이를 통계 분석해 해시값을 한 바이트씩 유추할 수 있으므로, 반드시 모든 바이트를 끝까지 비교해 항상 동일한 시간이 걸리는 **`crypto.timingSafeEqual(bufA, bufB)`**를 사용해야 합니다(`bcrypt.compare`는 내부에 이미 내장됨).

3. **세션 쿠키 보안 하드닝 4원칙**
   쿠키로 세션 ID나 토큰을 내려줄 때는 프레임워크 기본값을 절대 그대로 쓰지 않고 네 가지 옵션을 강제합니다:
   * **기본 쿠키명 변경:** `connect.sid` 같은 기본 이름은 *"이 서버는 Express `express-session`을 쓰고 있다"*고 공격자에게 광고하는 셈이므로 서비스 고유 이름(예: `__Host-sid`)으로 변경합니다.
   * **`httpOnly: true`:** 브라우저의 `document.cookie` JS 접근을 차단해 XSS 토큰 탈취를 방어합니다.
   * **`secure: true`:** 평문 HTTP가 아닌 암호화된 HTTPS 연결에서만 쿠키가 전송되도록 강제합니다.
   * **`sameSite: 'lax'` (또는 `'strict'`):** 타 사이트에서 유도된 크로스 사이트 요청 시 쿠키 자동 전송을 제한해 CSRF 공격을 완화합니다.

아래는 외부 패키지 없이도 라이브 코딩과 프로덕션에 즉시 투입 가능한 **`scrypt` 기반 비밀번호 해싱 프로바이더**와 쿠키 하드닝 설정입니다.

```typescript
// auth/password-hasher.service.ts
import { Injectable } from '@nestjs/common';
import crypto from 'node:crypto';

@Injectable()
export class PasswordHasherService {
  // OWASP 권장 수준 파라미터: N(CPU/메모리 비용)=32768, r(블록 크기)=8, p(병렬화)=1 -> 약 32MB 메모리 사용 (메모리 ≈ 128 × N × r 바이트 = 128 × 32768 × 8 = 32MiB. Node 기본 maxmem이 32MiB라 여유를 두어 64MiB로 지정)
  private readonly scryptOptions: crypto.ScryptOptions = {
    N: 32_768,
    r: 8,
    p: 1,
    maxmem: 64 * 1024 * 1024,
  };
  private readonly keyLength = 64;

  async hash(plainPassword: string): Promise<string> {
    // bcrypt의 72바이트 절단 문제를 피하고 과도한 입력을 막기 위해 사전 길이 검증(예: 8~128자) 권장
    const salt = crypto.randomBytes(16).toString('hex');
    const derivedKey = await this.scryptAsync(plainPassword, salt);
    return `${salt}:${derivedKey.toString('hex')}`;
  }

  async verify(plainPassword: string, storedRecord: string): Promise<boolean> {
    const [salt, storedHex] = storedRecord.split(':');
    if (!salt || !storedHex) return false;

    const storedBuf = Buffer.from(storedHex, 'hex');
    const candidateBuf = await this.scryptAsync(plainPassword, salt);

    if (storedBuf.byteLength !== candidateBuf.byteLength) return false;
    // 타이밍 공격 완화를 위한 상수 시간 바이트 비교
    return crypto.timingSafeEqual(storedBuf, candidateBuf);
  }

  private scryptAsync(password: string, salt: string): Promise<Buffer> {
    // 주의: scryptSync 호출 절대 금지! 반드시 비동기 콜백 래핑으로 libuv 스레드풀에 위임
    return new Promise((resolve, reject) => {
      crypto.scrypt(password, salt, this.keyLength, this.scryptOptions, (err, derivedKey) => {
        if (err) return reject(err);
        resolve(derivedKey);
      });
    });
  }
}

// 쿠키 발급 시 표준 하드닝 옵션 객체
export const HARDENED_COOKIE_OPTIONS = {
  httpOnly: true,                                    // XSS 스크립트의 토큰 탈취 차단
  secure: process.env.NODE_ENV === 'production',     // 운영 환경 HTTPS 전송 강제
  sameSite: 'lax' as const,                          // 기본 CSRF 방어
  path: '/',
};
```

* **로그인 핸들러 내 `scryptSync` / `bcrypt.hashSync` 호출로 인한 전면 마비:** KDF 함수는 공격자를 막기 위해 해싱 **1회당 약 `50~100ms`의 CPU 시간**이 걸리도록 일부러 느리게 만든 함수입니다. 만약 이를 동기 함수(`Sync`)로 호출하면 동시 로그인 요청 **단 20건만 들어와도 `100ms × 20 = 2초` 동안 V8 메인 이벤트 루프가 완전히 정지**하여 상품 조회, 헬스체크 등 서버의 모든 API가 응답 불능에 빠집니다.
* **비동기 전환 시 스레드풀 포화와 동시성 제어 트레이드오프:** 위 코드처럼 비동기 `crypto.scrypt`를 쓰면 메인 이벤트 루프는 멈추지 않지만, 구획 3.1에서 배웠듯 이 작업은 **libuv 내부 스레드풀**에서 돌아갑니다. 로그인 봇 공격으로 동시 로그인 요청 500건이 한꺼번에 밀려들면 스레드풀이 가득 차고 `scrypt` 하나당 `32MB`씩 쓰는 오프힙 메모리가 폭증해 OOM이나 DNS 조회 지연이 터집니다. 따라서 프로덕션 로그인 엔드포인트에는 반드시 **`UV_THREADPOOL_SIZE` 조정**과 함께 **IP/계정당 요청 횟수 제한(Rate Limiting, 예: `@nestjs/throttler`)** 또는 인메모리 세마포어(동시 해싱 최대 개수 제한)를 함께 걸어야 합니다.

> **실전 치트시트 (7.5절)**
> * **기술 인터뷰:** "비밀번호 저장 시 `SHA-256` 대신 KDF를 써야 하는 이유와 Node.js 환경에서의 성능·보안 주의점을 설명하세요." → `SHA-256`은 연산이 지나치게 빨라 GPU 브루트포스 공격에 취약하므로 솔트 기반의 느린 KDF(`scrypt`, `bcrypt`, `argon2`)와 상수 시간 비교(`timingSafeEqual`)를 사용해야 합니다. 단, KDF는 의도적으로 CPU/메모리를 많이 소모하므로 `Sync` 함수를 쓰면 이벤트 루프가 정지하며, 비동기 함수를 쓰더라도 로그인 폭주 시 libuv 스레드풀 경합을 유발하므로 `UV_THREADPOOL_SIZE` 튜닝과 로그인 API Rate Limit을 반드시 병행해야 합니다.
> * **라이브 코딩:** 회원가입·로그인 라이브 코딩 과제에서는 네이티브 컴파일 에러 위험이 있는 외부 `bcrypt` 패키지 설치에 시간을 뺏기지 말고, 내장 `node:crypto`의 `scrypt` + `randomBytes(16)` + `timingSafeEqual` 조합으로 구현하면 설치 오류 0%에 암호학적 완성도까지 극찬받습니다.
> * **실무 운영:** `bcrypt`를 이미 사용 중이라면 72바이트 초과 비밀번호가 잘려서 동일 해시로 충돌하는 현상을 막기 위해 회원가입 DTO에 `@MaxLength(64)`(ASCII 기준, 다국어 포함 시 바이트 길이 검사) 제한을 명시하십시오.

---

<a id="session-vs-jwt-jti-and-refresh-rotation"></a>
### `6.6` 세션 vs JWT 트레이드오프, 즉시 폐기(`jti`) 및 Refresh Token 로테이션 (`AuthGuard`)

**백엔드 기초 — 서버 저장형 세션(Stateful) vs 서명 기반 토큰 JWT(Stateless):**
로그인에 성공한 사용자에게 발급하는 '신분증' 설계에는 두 가지 대표 방식이 있습니다.

| 비교 항목 | 서버 세션 방식 (Stateful Session) | JWT 방식 (Stateless JSON Web Token) |
| :--- | :--- | :--- |
| **동작 원리** | 서버 메모리나 Redis에 `{ sid_123: { userId: 'u1', role: 'USER' } }`를 저장하고, 클라이언트에는 의미 없는 번호표(`sid_123`)만 쿠키로 전달. | 사용자 정보(`sub: 'u1'`, 만료 시각 `exp`, 토큰 고유 ID `jti`)가 담긴 JSON을 Base64URL로 인코딩하고 서버 비밀키로 **전자서명(`Header.Payload.Signature`)**해 클라이언트에 전달. |
| **매 요청 검증 비용** | 모든 API 요청마다 중앙 세션 저장소(Redis/DB)에 네트워크 조회 필수. | 중앙 저장소 조회 없이 각 백엔드 서버가 공개키/비밀키로 **서명 위변조 여부만 CPU 연산으로 즉시 검증** 가능. |
| **강제 로그아웃 / 폐기** | **즉시 가능.** Redis에서 `sid_123` 키 하나만 삭제하면 끝. | **기본적으로 불가능(치명적 한계).** 한 번 발급된 JWT는 자체 만료 시각(`exp`)이 오기 전까지 서명이 계속 유효하므로 서버가 원격으로 찢어버릴 수 없음. |

마이크로서비스 확장성 때문에 많은 팀이 JWT를 선택하지만, **"JWT의 Payload는 암호화된 것이 아니라 누구나 디코딩해 읽을 수 있다(서명으로 위변조만 막을 뿐)"**는 사실과 **"탈취당하거나 계정이 정지되어도 만료 전까지 막을 방법이 없다"**는 Stateless의 역설을 방치한 채 만료 기간 7일짜리 JWT 하나만 던져주면 심각한 보안 구멍이 생깁니다. 이를 실무 표준으로 해결하는 아키텍처가 **단기 Access Token(`jti` 블랙리스트 보완) + 장기 Refresh Token 로테이션 및 재사용 탐지(Reuse Detection)**입니다.

안전한 JWT 인증 파이프라인은 세 가지 메커니즘의 정교한 맞물림으로 완성됩니다.

1. **짧은 Access Token + 선택적 `jti` Redis 블랙리스트:**
   평소 API 호출에 쓰는 **Access Token의 수명은 `5~15분`으로 아주 짧게** 발급합니다. 토큰 페이로드에는 반드시 토큰별 고유 식별자인 **`jti` (JWT ID)** 클레임을 포함시킵니다. 만약 사용자가 명시적으로 로그아웃을 누르거나 관리자가 계정을 긴급 정지시켰을 때만, 해당 Access Token의 `jti`를 **남은 만료 시간(예: 남은 4분 = TTL `240초`) 동안만 Redis 블랙리스트(`revoked:jti:<id>`)에 등록**합니다. TTL이 짧아 Redis 메모리가 거의 쌓이지 않으면서 즉시 폐기가 가능해집니다.
2. **Refresh Token 로테이션(Rotation)과 패밀리 전체 폐기(Reuse Detection):**
   15분마다 사용자가 다시 비밀번호를 칠 수 없으므로 갱신 전용 **Refresh Token(예: 수명 7~14일)**을 `HttpOnly; Secure; SameSite=Lax` 쿠키로 함께 발급합니다.
   * **로테이션 원칙:** 클라이언트가 `/auth/refresh`로 토큰 갱신을 요청할 때마다, 서버는 **기존 Refresh Token을 즉시 사용 완료(폐기) 상태로 바꾸고 새로운 Access Token과 새로운 Refresh Token을 세트로 재발급**합니다. 이때 최초 로그인에서 파생된 토큰들은 모두 동일한 `familyId`로 묶어 추적합니다.
   * **재사용 탐지(탈취 알람):** 만약 해커가 Refresh Token `R1`을 몰래 복사해 갔다고 해 봅시다. 해커가 먼저 `R1`으로 갱신해 `R2`를 받아가면 `R1`은 '사용됨' 표시가 찍힙니다. 잠시 후 진짜 피해자의 브라우저가 원래 들고 있던 **`R1`을 다시 제시하는 순간**, 서버는 *"이미 쓰인 일회용 토큰이 두 번 들어왔다 = 해커와 피해자 둘 중 하나가 탈취된 토큰을 쓰고 있다!"*고 즉시 간파하고 **해당 `familyId`에 속한 모든 토큰(`R2` 포함)을 통째로 무효화해 해커를 강제 추방**합니다.

NestJS에서는 이 검증 로직을 컨트롤러마다 적지 않고, 파이프라인 2단계인 **`CanActivate` Guard**로 캡슐화하여 구획 5.3에서 만든 `RequestContextService`에 인증된 `userId`를 심어줍니다.

```typescript
// auth/jwt-token.service.ts — jti 블랙리스트 및 Refresh Token Family 로테이션 핵심 구현
import { Injectable, UnauthorizedException } from '@nestjs/common';
import crypto from 'node:crypto';

export interface AccessTokenPayload {
  sub: string;   // 사용자 ID
  jti: string;   // 토큰 고유 ID (블랙리스트 폐기용)
  exp: number;   // 만료 Unix Timestamp (초)
}

export interface RefreshTokenRecord {
  tokenId: string;
  userId: string;
  familyId: string;
  isUsed: boolean;
  expiresAtMs: number;
}

export interface AuthCacheStore {
  setBlacklistJti(jti: string, ttlSeconds: number): Promise<void>;
  isJtiBlacklisted(jti: string): Promise<boolean>;
  getRefreshRecord(tokenId: string): Promise<RefreshTokenRecord | null>;
  saveRefreshRecord(record: RefreshTokenRecord): Promise<void>;
  revokeEntireFamily(familyId: string): Promise<void>;
}

@Injectable()
export class JwtTokenService {
  // 서명/검증 인터페이스 예시 (@nestjs/jwt 또는 jose 라이브러리 연동 지점)
  constructor(
    private readonly store: AuthCacheStore,
    private readonly jwtSigner: {
      signAccess(payload: Omit<AccessTokenPayload, 'exp'>, expiresInSec: number): string;
      verifyAccess(token: string): AccessTokenPayload;
    },
  ) {}

  async verifyAccessToken(rawToken: string): Promise<AccessTokenPayload> {
    let payload: AccessTokenPayload;
    try {
      payload = this.jwtSigner.verifyAccess(rawToken);
    } catch {
      throw new UnauthorizedException('INVALID_OR_EXPIRED_TOKEN');
    }

    // 즉시 폐기된 토큰인지 Redis O(1) 블랙리스트 조회
    const isRevoked = await this.store.isJtiBlacklisted(payload.jti);
    if (isRevoked) {
      throw new UnauthorizedException('TOKEN_REVOKED');
    }
    return payload;
  }

  async revokeAccessTokenImmediately(payload: AccessTokenPayload): Promise<void> {
    const remainingSec = payload.exp - Math.floor(Date.now() / 1000);
    if (remainingSec > 0) {
      // 남은 유효 시간(TTL)만큼만 Redis에 기록 후 자동 소멸
      await this.store.setBlacklistJti(payload.jti, remainingSec);
    }
  }

  async rotateRefreshToken(incomingTokenId: string): Promise<{
    accessToken: string;
    newRefreshTokenId: string;
  }> {
    const record = await this.store.getRefreshRecord(incomingTokenId);
    if (!record || record.expiresAtMs <= Date.now()) {
      throw new UnauthorizedException('REFRESH_TOKEN_EXPIRED');
    }

    // 핵심 보안 방어: 이미 1회 사용(로테이션)된 토큰이 재제시됨 -> 탈취 감지!
    if (record.isUsed) {
      await this.store.revokeEntireFamily(record.familyId);
      throw new UnauthorizedException('REFRESH_TOKEN_REUSE_DETECTED');
    }

    // 기존 Refresh Token 사용 완료 마킹 후 동일 familyId로 새 토큰 세트 발급
    await this.store.saveRefreshRecord({ ...record, isUsed: true });

    const newRefreshTokenId = crypto.randomUUID();
    await this.store.saveRefreshRecord({
      tokenId: newRefreshTokenId,
      userId: record.userId,
      familyId: record.familyId,
      isUsed: false,
      expiresAtMs: Date.now() + 7 * 24 * 60 * 60 * 1000,
    });

    const accessToken = this.jwtSigner.signAccess(
      { sub: record.userId, jti: crypto.randomUUID() },
      15 * 60, // 15분 단기 수명
    );

    return { accessToken, newRefreshTokenId };
  }
}
```

이 서비스를 NestJS 요청 파이프라인의 **`JwtAuthGuard`**에 연결하면 인증 검증과 ALS 로깅 컨텍스트 주입이 한곳에서 끝납니다.

```typescript
// auth/jwt-auth.guard.ts
import { CanActivate, ExecutionContext, Injectable, UnauthorizedException } from '@nestjs/common';
import type { Request } from 'express';
import { JwtTokenService, AccessTokenPayload } from './jwt-token.service.js';
import { RequestContextService } from '../common/cls/request-context.js';

@Injectable()
export class JwtAuthGuard implements CanActivate {
  constructor(
    private readonly tokenService: JwtTokenService,
    private readonly ctxService: RequestContextService,
  ) {}

  async canActivate(context: ExecutionContext): Promise<boolean> {
    const req = context.switchToHttp().getRequest<Request & { user?: AccessTokenPayload }>();
    const authHeader = req.header('authorization');

    if (!authHeader?.startsWith('Bearer ')) {
      throw new UnauthorizedException('MISSING_BEARER_TOKEN');
    }

    const token = authHeader.slice(7).trim();
    const payload = await this.tokenService.verifyAccessToken(token);

    // 1) 컨트롤러 @CurrentUser() 커스텀 데코레이터용 요청 객체 바인딩
    req.user = payload;
    // 2) Ch 4에서 만든 ALS 스토어에 userId 등록 -> 이후 모든 구조화 로그에 userId 자동 기록!
    this.ctxService.setAuthenticatedUser(payload.sub);

    return true;
  }
}
```

* **장기 만료 JWT 단독 사용 및 `localStorage` 보관 시 탈취 불능 사태:** 만료 기간이 30일인 JWT를 폐기 장치 없이 `localStorage`에 저장해 두면, XSS 취약점 발생 시 공격자가 토큰을 훔쳐 비밀번호가 변경된 뒤에도 30일 내내 피해자 행세를 하며 API를 호출할 수 있습니다. 따라서 Refresh Token은 반드시 JS 접근이 차단된 `HttpOnly` 쿠키(`path: '/auth/refresh'`로 전송 범위까지 최소화하면 더욱 안전)에 격리해야 합니다.
* **순수 Stateless 성능 vs 즉시 폐기 보안성의 트레이드오프:** 매 요청마다 `JwtAuthGuard`에서 Redis `jti` 블랙리스트를 조회하면 네트워크 왕복이 1회 추가되어 완전한 무상태(Stateless)의 장점이 일부 줄어듭니다. 그러나 Redis 단일 키 `GET`/`EXISTS` 조회는 인메모리 `O(1)` 연산으로 `0.5ms` 내외에 끝나므로 금융·커머스처럼 즉각적인 세션 차단과 권한 회수가 필수인 서비스에서는 충분히 감수할 가치가 있는 비용입니다. 반면 동시 탭에서 네트워크 지연으로 정상 브라우저가 같은 Refresh Token을 `50ms` 간격으로 중복 전송해 억울하게 패밀리가 폐기되는 오탐(False Positive)을 줄이려면 실무에서는 회전 직후 수 초간의 짧은 유예 윈도우(Grace Period)나 클라이언트 단 단일 갱신 뮤텍스(Lock)를 함께 두어 사용성을 보완합니다.

> **실전 치트시트 (6.6절)**
> * **기술 인터뷰:** "JWT의 구조적 한계(강제 만료 불가)를 프로덕션에서 어떻게 해결하며, Refresh Token 탈취는 어떻게 감지하나요?" → Access Token 수명을 5~15분으로 짧게 가져가고 강제 로그아웃·권한 회수 시 토큰의 고유 ID(`jti`)를 남은 만료 시간(TTL)만큼만 Redis 블랙리스트에 올려 차단합니다. Refresh Token은 `HttpOnly; Secure; SameSite` 쿠키에 보관하고 갱신 시마다 일회용으로 교체하는 로테이션을 적용하며, 이미 사용 처리된 이전 Refresh Token이 다시 제시되면 토큰 탈취로 판단해 해당 사용자의 토큰 패밀리 전체를 즉시 폐기합니다.
> * **라이브 코딩:** 컨트롤러 메서드마다 `req.headers.authorization`을 파싱하지 말고, 위와 같이 `CanActivate`를 구현한 `JwtAuthGuard`와 `createParamDecorator` 기반 `@CurrentUser()` 데코레이터로 분리해 `@UseGuards(JwtAuthGuard)` 한 줄로 적용하십시오.
> * **실무 운영:** 대칭키(`HS256`) 대신 비대칭키(`RS256` 또는 `EdDSA`)로 JWT에 서명하면, 토큰 발급 권한(Private Key)은 인증 서버 한 곳에만 가두고 나머지 수십 개 도메인 마이크로서비스에는 검증용 공개키(Public Key)만 배포해 비밀키 유출 반경을 최소화할 수 있습니다.

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **DTO 검증과 Prototype Pollution** | TypeScript 타입은 빌드 시 소거(Type Erasure)되므로 런타임 `ValidationPipe`로 허용된 DTO 스키마 외 필드 유입을 차단 | 검증 없는 재귀 `deepMerge`에 `{"__proto__":{"isAdmin":true}}` 유입 시 V8 전역 `Object.prototype`이 오염되어 전체 권한 검사 우회 및 Mass Assignment 발생 | `ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true })` 전역 적용, 동적 키-값 사전은 `Map` 또는 `Object.create(null)` 사용 |
| **SSRF 및 DNS Rebinding 방어** | 사용자 입력 URL 요청 시 문자열 정규식이 아닌 소켓 연결 직전 `lookup` 훅에서 해석된 IP를 `BlockList`로 검증·직결 | `169.254.169.254` 클라우드 메타데이터나 내부망을 `0x7f000001`·`::ffff:127.0.0.1`·`302` 리다이렉트·DNS Rebinding(검사 후 재조회 IP 바꿔치기)으로 우회 탈취 | `https:` 프로토콜 강제, `redirect: 'error'`로 리다이렉트 차단, `undici.Agent`의 `connect.lookup` 내부에서 사설·루프백·링크로컬 대역 차단 후 검증된 IP로 즉시 연결 |
| **KDF 해싱과 쿠키 보안 하드닝** | 비밀번호는 고유 16B 이상 솔트와 저속 KDF(`scrypt`/`bcrypt`/`argon2id`)로 단방향 해싱하고 `crypto.timingSafeEqual`로 상수 시간 비교 | `SHA-256` 사용 시 GPU 브루트포스에 취약하고 `scryptSync` 호출 시 이벤트 루프 전면 정지, 비동기 `scrypt`도 로그인 폭주 시 libuv 스레드풀·32MiB 오프힙 메모리 고갈 | 비동기 `scrypt` + `UV_THREADPOOL_SIZE` 조정 및 Rate Limit·동시성 세마포어 병행(`bcrypt`는 72B 절단 주의), 쿠키는 `httpOnly`·`secure`·`sameSite: 'lax'`·커스텀 이름 적용 |
| **JWT 폐기(`jti`)와 토큰 로테이션** | 단기 Access Token(5~15분)은 서명 검증 후 Redis `jti` 블랙리스트로 즉시 폐기하고, Refresh Token은 일회용 로테이션 및 `familyId` 추적 | 장기 JWT를 `localStorage`에 보관하면 XSS 탈취 후 로그아웃·비밀번호 변경 시에도 만료 전까지 원격 무효화 불가 | Refresh Token은 `HttpOnly` 쿠키(`path: '/auth/refresh'`)에 격리하고, 이미 사용된 Refresh Token 재제시(Reuse Detection) 시 동일 `familyId` 전체 폐기 및 `JwtAuthGuard`에서 ALS `userId` 바인딩 |

> **면접 꼬리질문 1문장 방어선**
> - **Q. URL 문자열과 사전 `dns.lookup` 검사를 통과한 뒤 `fetch(url)`를 호출하는 코드가 여전히 SSRF에 뚫리는 이유는 무엇인가요?**
>   **A.** 사전 검사 후 실제 `fetch`가 두 번째 DNS 조회를 수행하는 짧은 찰나에 공격자 네임서버가 내부 IP(`169.254.169.254`)로 응답을 바꿔치기하는 DNS Rebinding(TOCTOU)과 `302` 리다이렉트 우회가 가능하므로, 연결 에이전트의 `lookup` 훅 안에서 공인 IP 검증과 소켓 연결을 직결하고 리다이렉트를 차단해야 합니다.
> - **Q. 비동기 `crypto.scrypt`를 쓰면 이벤트 루프가 안 막히는데 왜 로그인 API에 별도 Rate Limiting과 동시성 제한이 필요한가요?**
>   **A.** 비동기 `scrypt` 작업은 libuv 스레드풀에서 연산당 약 32MiB 오프힙 메모리와 CPU를 소모하므로 로그인 요청 폭주 시 스레드풀 포화로 DNS 조회 등 다른 비동기 I/O 지연과 OOM이 발생할 수 있기 때문입니다.
> - **Q. 무상태(Stateless) JWT 환경에서 강제 로그아웃과 Refresh Token 탈취 차단을 어떻게 구현하나요?**
>   **A.** Access Token 수명을 5~15분으로 제한하고 강제 폐기 시에만 토큰 고유 ID(`jti`)를 남은 만료 TTL만큼 Redis 블랙리스트에 등록하며, `HttpOnly` 쿠키의 Refresh Token은 매 갱신 시 일회용 교체 후 기사용 토큰 재사용이 감지되면 해당 토큰 패밀리 전체를 무효화합니다.

---

## 구획 7. 도메인 계층 분리, 커넥션 풀링과 읽기 최적화 (`6.9 → 7.5`)

Chapter 5에서 입력 검증(`ValidationPipe`)과 인증(`JwtAuthGuard`)을 모두 통과한 요청이 이제 서버의 심장부인 **비즈니스 로직과 데이터베이스(DB) 계층** 앞에 도착했습니다.

백엔드 무경험자가 처음 API를 만들 때는 컨트롤러 함수 하나 안에서 HTTP 요청을 읽고, 비즈니스 조건문을 계산하고, SQL 쿼리까지 직접 날려 응답을 반환하곤 합니다. 하지만 요구사항이 조금만 복잡해지거나 동시 접속자가 몰리는 순간, 이 코드는 **단위 테스트 불가능**, **DB 커넥션 고갈**, **수백 배 느려지는 N+1 쿼리 폭발**이라는 세 가지 벽에 부딪힙니다. Chapter 6에서는 비즈니스 규칙을 프레임워크와 DB로부터 독립시키는 **계층 분리(Data Mapper & 인터페이스 DI)**부터 물리적인 **커넥션 풀·타임아웃 설계**, 그리고 **ORM 읽기 최적화**까지 순서대로 구축합니다.

---

<a id="layered-di-active-record-vs-data-mapper"></a>
### `6.9` 계층형 아키텍처, NestJS 인터페이스 DI와 Active Record vs Data Mapper

**백엔드 기초 — 3계층 분리와 TypeScript 인터페이스 DI의 한계:**
실무 백엔드 애플리케이션이 코드를 **`Controller → Service(Domain) → Repository(Data Access)`** 3계층으로 엄격히 나누는 이유는 역할에 따라 코드가 변경되는 주기와 이유가 완전히 다르기 때문입니다.

* **Presentation 계층 (`Controller`):** HTTP 경로, 상태 코드, 헤더, DTO처럼 외부 통신 규격만 다룹니다.
* **Business / Domain 계층 (`Service` & `Domain Entity`):** *"이미 배송 시작된 주문은 취소할 수 없다"*처럼 회사의 핵심 돈벌이 규칙(불변식, Invariant)만 순수 TypeScript로 표현합니다. 이 계층은 지금 요청이 HTTP로 왔는지, CLI 배치 스크립트로 왔는지, 밑바닥 DB가 PostgreSQL인지 MySQL인지 전혀 몰라야 합니다.
* **Data Access 계층 (`Repository`):** 도메인 객체를 실제 DB 테이블의 행(Row)으로 변환해 저장하고 조회하는 SQL/ORM 세부 구현만 전담합니다.

이때 구획 6.1에서 배운 **TypeScript 타입 소거(Type Erasure)** 법칙을 떠올려 봅시다. `OrdersService`가 구체적인 DB 클래스 대신 추상화된 `interface OrderRepository`에 의존하도록 생성자에 `constructor(private repo: OrderRepository)`라고만 적으면 어떻게 될까요? 컴파일 직후 JavaScript 런타임에서 `interface`는 완전히 사라져 `Object`가 되므로, NestJS IoC 컨테이너는 무엇을 주입해야 할지 알 수 없어 부트스트랩 에러를 냅니다.

따라서 NestJS에서 인터페이스 기반 의존성 역전(DIP)을 구현할 때는 런타임에도 사라지지 않는 **고유 `Symbol`(또는 문자열) 주입 토큰**과 모듈의 커스텀 프로바이더(`{ provide: TOKEN, useClass: 구현체 }`)를 짝지어 사용합니다.

계층을 나눈 뒤 도메인 객체와 DB 테이블을 연결하려 할 때, 백엔드 생태계의 모든 ORM과 데이터 설계는 크게 **Active Record** 패턴과 **Data Mapper** 패턴이라는 두 갈래 길로 나뉩니다. 프로젝트의 복잡도에 맞지 않는 패턴을 고르면 과도한 보일러플레이트에 짓눌리거나, 반대로 DB 없이는 비즈니스 로직 한 줄도 테스트할 수 없는 진흙탕 코드에 갇히게 됩니다.

두 영속화(Persistence) 아키텍처 패턴의 구조적 차이는 **"도메인 객체 자신이 DB 저장법을 알고 있는가?"**로 결정됩니다.

| 비교 항목 | Active Record 패턴 | Data Mapper 패턴 |
| :--- | :--- | :--- |
| **핵심 동작 구조** | 도메인 모델 클래스 자체가 DB 테이블 행과 1:1로 묶이며, 객체 내부에 `order.save()`, `order.remove()` 같은 **DB 영속화 메서드를 직접 내장**함. | 순수 도메인 엔티티(`Order`)는 DB나 ORM 데코레이터의 존재를 전혀 모르고, 별도의 **`Repository` / `Mapper` 계층**이 엔티티와 DB 테이블 모델 간의 변환·저장을 전담함. |
| **대표 사례 / 도구** | TypeORM의 `BaseEntity` 상속 방식, Ruby on Rails, Sequelize 기본 모델 | 순수 도메인 클래스 + Drizzle ORM / Prisma / TypeORM Repository 분리 구조 |
| **장점** | 클래스 하나로 테이블 정의와 조회·저장이 끝나므로 **단순 CRUD API의 초기 개발 속도와 생산성**이 매우 높음. | 의존성 역전(IoC)을 통해 **실제 DB 연결 없이도 복잡한 도메인 규칙을 `1ms` 단위 순수 메모리 단위 테스트로 완벽히 검증** 가능함. |
| **단점 및 한계** | 비즈니스 로직과 DB 스키마(컬럼 구조)가 강하게 결합되어 스키마 변경 시 도메인 코드 전체가 흔들리고, HTTP/DB 모킹 없이는 격리 테스트가 어려움. | DTO ↔ 도메인 엔티티 ↔ DB 영속 모델 간 매핑 코드(보일러플레이트)를 추가로 작성해야 함. |

라이브 코딩 테스트와 핵심 결제·주문 도메인 실무에서 모두 최고 평가를 받는 정석 구현은 **도메인 엔티티 + `Symbol` 토큰 기반 Data Mapper Repository 분리**입니다. 아래 코드는 DB가 아직 준비되지 않은 라이브 코딩 초반에도 인메모리 구현체로 즉시 실행·테스트하고, 이후 코드 한 줄 수정 없이 PostgreSQL 구현체로 갈아끼울 수 있는 NestJS 표준 구조입니다.

```typescript
// orders/domain/order.entity.ts — HTTP도, SQL/ORM도 전혀 모르는 순수 도메인 엔티티
import { ConflictException } from '@nestjs/common';

export type OrderStatus = 'PENDING' | 'PAID' | 'SHIPPED' | 'CANCELLED';

export class Order {
  constructor(
    public readonly id: string,
    public readonly userId: string,
    public readonly amount: number,
    private status: OrderStatus,
  ) {}

  get currentStatus(): OrderStatus {
    return this.status;
  }

  // 핵심 도메인 불변식(비즈니스 규칙)을 엔티티 내부 메서드로 응집
  cancel(): void {
    if (this.status === 'SHIPPED') {
      throw new ConflictException('CANNOT_CANCEL_SHIPPED_ORDER');
    }
    if (this.status === 'CANCELLED') {
      return;
    }
    this.status = 'CANCELLED';
  }
}

// orders/domain/order.repository.ts — 런타임에 유지되는 Symbol 토큰 + 추상 인터페이스
export const ORDER_REPOSITORY = Symbol('ORDER_REPOSITORY');

export interface OrderRepository {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}
```

서비스와 인프라 구현체, 그리고 모듈 조립은 다음과 같이 깔끔하게 단방향으로 연결됩니다.

```typescript
// orders/application/cancel-order.service.ts — 순수 인터페이스 토큰에만 의존
import { Inject, Injectable, NotFoundException } from '@nestjs/common';
import { ORDER_REPOSITORY, type OrderRepository } from '../domain/order.repository.js';

@Injectable()
export class CancelOrderService {
  constructor(
    @Inject(ORDER_REPOSITORY)
    private readonly orderRepo: OrderRepository,
  ) {}

  async execute(orderId: string): Promise<void> {
    const order = await this.orderRepo.findById(orderId);
    if (!order) {
      throw new NotFoundException('ORDER_NOT_FOUND');
    }

    order.cancel(); // DB 연결 없이도 순수 단위 테스트 가능한 도메인 검증
    await this.orderRepo.save(order);
  }
}

// orders/infra/postgres-order.repository.ts — 실제 DB 테이블과 도메인 엔티티 간 변환(Data Mapper)
import { Injectable } from '@nestjs/common';
import { Pool } from 'pg';
import { Order, OrderStatus } from '../domain/order.entity.js';
import type { OrderRepository } from '../domain/order.repository.js';

interface OrderRow {
  id: string;
  user_id: string;
  amount: number;
  status: OrderStatus;
}

@Injectable()
export class PostgresOrderRepository implements OrderRepository {
  constructor(private readonly pool: Pool) {}

  async findById(id: string): Promise<Order | null> {
    const { rows } = await this.pool.query<OrderRow>(
      'SELECT id, user_id, amount, status FROM orders WHERE id = $1',
      [id],
    );
    const row = rows[0];
    if (!row) return null;

    // DB 스네이크 케이스 행(Row) -> 도메인 엔티티로 매핑
    return new Order(row.id, row.user_id, Number(row.amount), row.status);
  }

  async save(order: Order): Promise<void> {
    await this.pool.query(
      `INSERT INTO orders (id, user_id, amount, status)
       VALUES ($1, $2, $3, $4)
       ON CONFLICT (id) DO UPDATE SET status = EXCLUDED.status`,
      [order.id, order.userId, order.amount, order.currentStatus],
    );
  }
}

// orders/orders.module.ts — IoC 컨테이너에서 추상 토큰과 실제 구현체를 바인딩
import { Module } from '@nestjs/common';
import { ORDER_REPOSITORY } from './domain/order.repository.js';
import { CancelOrderService } from './application/cancel-order.service.js';
import { PostgresOrderRepository } from './infra/postgres-order.repository.js';

@Module({
  providers: [
    CancelOrderService,
    {
      provide: ORDER_REPOSITORY,
      useClass: PostgresOrderRepository, // 단위 테스트나 로컬 모킹 시 InMemoryOrderRepository로 교체!
    },
  ],
  exports: [CancelOrderService],
})
export class OrdersModule {}
```

* **컨트롤러에 SQL·비즈니스 로직을 섞었을 때의 재사용 붕괴:** 컨트롤러 메서드 안에서 `req.body`를 직접 검사하며 SQL 쿼리를 날리는 구조(Fat Controller)로 작성하면, 한 달 뒤 *"결제 후 24시간 미입금 주문을 자정마다 자동 취소하는 크론 배치(CLI)와 Kafka 메시지 컨슈머를 추가하라"*는 요구사항이 왔을 때 가짜 `req`/`res` 객체를 억지로 만들거나 모든 취소 SQL 코드를 두세 군데 복사·붙여넣기 해야 합니다. 그 결과 한쪽만 수정하고 다른 쪽을 누락해 정산 데이터가 틀어지는 장애가 발생합니다.
* **아키텍처 이원화 트레이드오프:** 모든 단순 관리자 공지사항 게시판까지 엔티티·매퍼·인터페이스를 4단계로 쪼개면 불필요한 파일 변환 피로도만 커집니다. 따라서 **단순 조회·관리성 CRUD 모듈에는 빠른 Active Record(또는 얇은 서비스 + 쿼리 빌더 직결)**를 허용하되, **상태 전이 규칙과 정합성이 복잡한 주문·결제·정산 코어 모듈에는 엄격한 Data Mapper 패턴**을 적용해 경계를 나누는 실용적 선택이 필요합니다.

> **실전 치트시트 (6.9절)**
> * **기술 인터뷰:** "Active Record와 Data Mapper 패턴의 차이와 각각의 선택 기준을 설명해 보세요." → Active Record는 도메인 객체 내부에 `save()` 같은 영속화 메서드를 함께 두어 단순 CRUD의 개발 속도가 빠르지만 도메인 로직과 DB 스키마가 강하게 결합됩니다. 반면 Data Mapper는 도메인 엔티티가 DB를 전혀 모르고 별도의 Repository/Mapper가 변환을 담당하므로 보일러플레이트는 늘어나지만, 의존성 역전(IoC)을 통해 핵심 도메인 불변식을 DB 없이 순수 단위 테스트로 격리 검증할 수 있어 복잡한 비즈니스 모듈에 적합합니다.
> * **라이브 코딩:** 제한 시간 60~90분짜리 과제에서는 `ORDER_REPOSITORY` 심볼 인터페이스와 `InMemoryOrderRepository`(`Map` 기반)를 먼저 5분 만에 만들어 비즈니스 요구사항과 단위 테스트를 100% 통과시킨 뒤, 남은 시간에 실제 DB/ORM Repository 구현체를 추가해 `useClass`만 스위칭하면 완성도와 시간 관리를 모두 잡을 수 있습니다.
> * **실무 운영:** ORM 엔티티 클래스(예: `@Entity()` 테이블 모델)를 그대로 컨트롤러 HTTP 응답으로 `return`하면 향후 DB에 내부 관리용 컬럼을 추가했을 때 API 응답 스펙까지 의도치 않게 노출·변경되므로, 반드시 응답 DTO와 영속 모델을 분리하십시오.

---

<a id="db-tcp-connection-pool-and-timeouts"></a>
### `7.2` 백엔드-DB TCP 통신 구조, 커넥션 풀 사이징 및 계층별 타임아웃

**백엔드 기초 — DB 연결의 물리적 비용과 커넥션 풀(Connection Pool):**
백엔드 무경험자는 흔히 DB 쿼리를 로컬 파일에서 함수 부르듯 가벼운 작업으로 생각합니다. 그러나 실무에서 PostgreSQL이나 MySQL 서버는 백엔드 컨테이너와 물리적으로 분리된 다른 머신(네트워크 너머)에 떠 있습니다.

백엔드 서버가 DB에 쿼리 한 줄을 보내려면 먼저 **TCP 3-Way Handshake → TLS 암호화 협상 → DB 계정·비밀번호 인증 → DB 서버 측 전용 백엔드 프로세스/스레드 할당**이라는 무거운 연결 수립 절차를 거쳐야 합니다. 이 연결 과정만 수십 ms가 걸립니다. 만약 API 요청이 들어올 때마다 매번 새 DB 연결을 맺고 끊으면 지연 시간도 끔찍할 뿐더러 초당 수백 건의 요청에 DB 서버의 CPU와 메모리가 연결 생성만 하다가 뻗어버립니다.

이를 해결하기 위해 백엔드 서버가 부트스트랩될 때 **미리 일정 개수의 영구 TCP 연결을 맺어 보관해 두고, 요청이 올 때마다 빌려주었다가 쿼리가 끝나면 끊지 않고 반납받아 재사용하는 창고**가 바로 **DB 커넥션 풀(Connection Pool)**입니다. 외부 파트너 서버로 나가는 HTTP 요청 역시 매번 TCP/TLS 연결을 새로 맺지 않도록 열린 소켓을 재사용하는 기술이 **HTTP Keep-Alive 에이전트**입니다.

커넥션 풀을 처음 설정하는 개발자들이 가장 많이 저지르는 치명적인 실수는 **"동시 요청을 많이 처리하려면 커넥션 풀 크기(`max`)를 100개, 200개로 크게 잡을수록 좋겠지!"**라고 생각하는 것입니다. 역설적이게도 풀 크기를 무작정 키우고 계층별 타임아웃을 비워두는 행위는 트래픽 폭주 시 DB와 Node.js 서버 양쪽을 동시에 질식사시키는 지름길입니다.

안정적인 네트워크 자원 관리는 **1) 보수적인 DB 풀 사이징**, **2) 외부 HTTP Keep-Alive 소켓 수명 동기화**, **3) 빈틈없는 계층별 타임아웃(Layered Timeouts)** 세 가지 공식으로 완성됩니다.

1. **DB 커넥션 풀 사이징 공식 (`인스턴스 수 × Pool Max < DB 한계`)**
   RDBMS 서버 한 대가 컨텍스트 스위칭 병목 없이 물리적으로 동시에 가장 빠르게 쳐낼 수 있는 활성 쿼리 수는 DB 머신의 CPU 코어 수와 직결됩니다(PostgreSQL/HikariCP의 유명한 경험식: **`적정 총 활성 연결 수 = (DB CPU 코어 수 × 2) + 유효 디스크 스핀들 수`**). 예를 들어 8코어 DB 서버라면 동시에 도는 쿼리가 약 `16~20개` 안팎일 때 처리량(TPS)이 최고점을 찍고, 활성 연결이 `500개`로 불어나면 DB CPU가 쿼리 실행 대신 스레드/프로세스 컨텍스트 스위칭과 락(Lock) 대기에 에너지를 다 써버려 전체 처리량이 수직 낙하합니다.
   특히 Kubernetes에서 NestJS Pod가 **오토스케일링으로 최대 10대까지 늘어나는 환경**일 때, 각 Pod의 풀 `max`를 `50`으로 잡으면 순간 **`10 × 50 = 500개`** 연결이 DB를 덮쳐 DB의 `max_connections` 한도를 터뜨립니다. 따라서 앱 인스턴스당 풀 크기는 **`5~15` 수준으로 작게 유지**하여 전체 합계가 DB 수용량 여유분 안에 들어오도록 설계해야 합니다.

2. **외부 HTTP Keep-Alive 에이전트와 `ECONNRESET` 방지 규칙**
   외부 API를 초당 수백 번 호출할 때 Keep-Alive를 끄면 매번 TCP/TLS 핸드셰이크 지연이 발생할 뿐 아니라, 서버 OS의 발신용 **로컬 임시 포트(Ephemeral Port, 통상 수만 개 한도)가 `TIME_WAIT` 상태로 고갈**되어 더 이상 외부 통신을 못 하게 됩니다.
   따라서 Node.js 내장 Undici `Pool`/`Agent`의 Keep-Alive를 반드시 켜되, **클라이언트 측 유휴 소켓 유지 시간(`keepAliveTimeout`)을 반드시 상대방 서버나 중간 AWS ALB/Nginx 로드밸런서의 유휴 종료 시간(보통 `60초`)보다 짧게(예: `30초`) 설정**해야 합니다. 상대 서버는 이미 60초가 지나 소켓을 끊었는데 우리 Node.js 에이전트가 90초짜리 소켓인 줄 알고 재사용해 바이트를 써넣는 순간 간헐적인 **`ECONNRESET`(Socket hang up)** 에러가 터지기 때문입니다.

3. **3계층 타임아웃 격벽 설계**
   타임아웃이 없는 비동기 `await`는 시한폭탄입니다. 모든 외부 I/O에는 성격이 다른 세 종류의 상한선을 명시해야 합니다:
   * **풀/연결 수립 타임아웃 (`connectionTimeoutMillis` / `connectTimeout`):** 풀이 꽉 찼거나 상대 서버가 죽어 TCP 연결 자체가 안 맺어질 때 빠르게 포기하는 시간(예: `1~2초`).
   * **쿼리/응답 헤더 타임아웃 (`statement_timeout` / `headersTimeout`):** 연결은 됐으나 슬로우 쿼리나 상대 서버 행(Hang)으로 첫 응답이 안 올 때 강제 중단하는 시간(예: `3~5초`).
   * **전체 요청 마감 타임아웃 (`AbortSignal.timeout`):** 바디 다운로드까지 포함한 해당 호출의 절대 데드라인.

NestJS 인프라 모듈에서 DB 커넥션 풀과 외부 HTTP 클라이언트를 프로덕션 규격으로 초기화하는 표준 구성입니다.

```typescript
// common/infra/database-and-http.provider.ts
import { Injectable, OnModuleDestroy } from '@nestjs/common';
import { Pool } from 'pg';
import { Agent, fetch as undiciFetch } from 'undici';

@Injectable()
export class InfraConnectionManager implements OnModuleDestroy {
  // [DB Pool 사이징] 예: 최대 Pod 8대 * max 10 = 최대 80 연결 (DB max_connections=150 기준 충분한 여유 확보)
  public readonly dbPool = new Pool({
    connectionString: process.env.DATABASE_URL,
    max: 10,                        // 인스턴스당 최대 커넥션 수 보수적 제한
    connectionTimeoutMillis: 2_000, // 풀이 고갈되었을 때 무한 대기하지 않고 2초 만에 Fail-Fast
    idleTimeoutMillis: 30_000,      // 30초 이상 놀고 있는 유휴 커넥션 정리
    statement_timeout: 5_000,       // 5초 초과 악성 슬로우 쿼리는 DB 엔진 레벨에서 즉시 강제 취소
  });

  // [HTTP Keep-Alive Agent] 로컬 Ephemeral 포트 고갈 방지 + 상대 LB 타임아웃(60초)보다 짧은 수명 유지
  private readonly httpAgent = new Agent({
    connections: 50,                // 오리진(도메인)당 최대 동시 소켓 상한
    connectTimeout: 1_500,          // TCP + TLS 핸드셰이크 수립 상한 (1.5초)
    headersTimeout: 3_000,          // 요청 전송 후 응답 상태줄/헤더 도착 대기 상한 (3초)
    bodyTimeout: 5_000,             // 본문 스트림 청크 간 유휴 상한
    keepAliveTimeout: 30_000,       // 상대방 서버/LB의 idle timeout(통상 60초)보다 짧게 잡아 ECONNRESET 예방
    keepAliveMaxTimeout: 60_000,
  });

  constructor() {
    // 유휴 커넥션에서 네트워크 단절 에러 발생 시 미처리 'error' 이벤트로 프로세스가 죽는 현상(Ch 1.3) 방어
    this.dbPool.on('error', (err) => {
      console.error('[InfraConnectionManager] Unexpected idle PG client error:', err.message);
    });
  }

  async requestExternalJson<T>(url: string, init: RequestInit = {}): Promise<T> {
    const res = await undiciFetch(url, {
      ...(init as Record<string, unknown>),
      dispatcher: this.httpAgent,
      // 전체 작업 데드라인 강제 지정 (하류 서버 무한 행 상태일 때 Promise 및 메모리 영구 누수 차단)
      signal: init.signal ?? AbortSignal.timeout(4_000),
    });

    if (!res.ok) {
      throw new Error(`External upstream failed with HTTP ${res.status}`);
    }
    return (await res.json()) as T;
  }

  async onModuleDestroy(): Promise<void> {
    await Promise.all([
      this.dbPool.end(),
      this.httpAgent.close(),
    ]);
  }
}
```

* **타임아웃 없는 `fetch`가 부르는 조용한 메모리·동시성 고갈(Silent Hang):** Node.js 내장 `fetch`의 기본 전체 요청 타임아웃은 무제한(하부 소켓 타임아웃 전까지 수 분 대기)에 가깝습니다. 외부 파트너 서버가 방화벽 문제로 패킷을 드롭하거나 데드락에 빠져 응답을 안 주는데 `AbortSignal.timeout`이 걸려 있지 않으면, 요청을 보낸 Promise들과 클로저 메모리가 해제되지 않고 수천 개씩 쌓여 결국 우리 서버까지 연쇄 불능 상태에 빠집니다.
* **앱 직접 풀링 vs 외부 커넥션 풀러(`PgBouncer`) 트레이드오프:** 서버리스(AWS Lambda)나 수백 개의 마이크로서비스 Pod가 동시에 뜨는 대규모 환경에서는 각 Pod의 `max`를 `2`로 줄여도 전체 연결 합계가 DB 한계를 넘길 수 있습니다. 이때는 애플리케이션과 DB 사이에 **PgBouncer(또는 RDS Proxy)** 같은 경량 외부 커넥션 풀러를 트랜잭션 풀링 모드로 배치해 수천 개의 앱 연결을 수십 개의 실제 DB 물리 연결로 다중화(Multiplexing)하는 아키텍처로 확장합니다.

> **실전 치트시트 (8.1절)**
> * **기술 인터뷰:** "DB 커넥션 풀 크기를 크게 잡으면 왜 오히려 성능이 떨어지며, 외부 HTTP Keep-Alive 사용 시 주의할 타임아웃 원칙은 무엇인가요?" → RDBMS가 동시에 효율적으로 실행 가능한 활성 쿼리 수는 코어 수와 I/O에 비례하므로, `앱 인스턴스 수 × 풀 크기`가 과도해지면 DB의 컨텍스트 스위칭과 락 경합으로 전체 처리량이 급락합니다. 외부 HTTP 호출은 Ephemeral 포트 고갈과 핸드셰이크 지연을 막기 위해 Keep-Alive를 켜되, 연결(`connect`)·응답(`headers`)·전체(`AbortSignal.timeout`) 타임아웃을 계층별로 명시하고 클라이언트 `keepAliveTimeout`을 상대 로드밸런서의 유휴 시간보다 짧게 설정해야 닫힌 소켓 재사용으로 인한 `ECONNRESET`을 막을 수 있습니다.
> * **라이브 코딩:** DB나 외부 API 연동 코드를 작성할 때 `AbortSignal.timeout(3000)`과 풀의 `statement_timeout` 옵션을 빠짐없이 적어 넣으면 실무 장애를 겪어본 엔지니어라는 인상을 강하게 남깁니다.
> * **실무 운영:** `pg.Pool` 인스턴스 생성 직후 반드시 `pool.on('error', ...)` 리스너를 등록하십시오. 유휴 상태로 풀에 대기 중이던 소켓이 DB 재시작 등으로 끊겼을 때 이 리스너가 없으면 구획 2.3에서 배운 `EventEmitter` 미처리 `'error'` 규칙 때문에 서버 프로세스가 즉사합니다.

---

<a id="orm-lazy-loading-and-n-plus-one-queries"></a>
### `7.5` ORM의 역할, 지연 로딩 함정과 N+1 쿼리 해결 전략

**백엔드 기초 — ORM(Object-Relational Mapper)과 `1:N` 관계 매핑:**
TypeScript 코드는 중첩된 객체 그래프(`order.items = [item1, item2]`)로 데이터를 다루지만, 관계형 데이터베이스(RDBMS)는 평평한 2차원 표(`orders` 테이블과 `order_items` 테이블로 쪼개진 정규화 구조)로 데이터를 저장합니다.

이 두 세계의 모양 불일치(Impedance Mismatch)를 메워주기 위해 SQL 문자열 대신 TypeScript 메서드나 클래스로 쿼리를 작성하고 결과를 객체로 자동 조립해 주는 도구가 **ORM(TypeORM, Prisma, MikroORM)** 및 **타입 안전 쿼리 빌더(Drizzle ORM, Kysely)**입니다.

이때 주문(`orders`, 1쪽)과 주문 상품 목록(`order_items`, N쪽)처럼 **`1:N` 연관 관계**가 맺어진 데이터를 읽어오는 방식에는 두 가지 전략이 존재합니다:
* **지연 로딩(Lazy Loading):** 처음 `orders`를 조회할 때는 주문 기본 정보만 가져오고, 나중에 코드에서 `await order.items` 프로퍼티에 실제로 접근하는 순간 ORM이 몰래 뒤에서 추가 `SELECT` 쿼리를 날려 채워 넣는 방식입니다.
* **즉시/배치 로딩(Eager / Batch Loading):** 처음부터 필요한 연관 데이터를 `JOIN`이나 묶음 쿼리(`WHERE order_id IN (...)`)로 한꺼번에 명시적으로 퍼 올리는 방식입니다.

개발 환경의 테스트 데이터가 3건일 때는 지연 로딩이나 `for` 루프 내부 조회 코드가 `5ms` 만에 돌며 아무 문제 없어 보입니다. 그러나 운영 서버에 배포되어 목록이 100건, 1,000건으로 늘어나는 순간 **단 한 번의 API 호출이 DB에 수백 번의 쿼리 폭탄을 쏟아붓는 N+1 쿼리 장애**를 일으켜 앞서 6.2절에서 애써 아껴둔 작은 커넥션 풀을 순식간에 마비시킵니다.

**N+1 문제**가 발생하는 정확한 산술 과정을 따라가 봅시다.
최근 주문 목록 `N`건(예: `N = 100`)과 각 주문에 포함된 상품명들을 화면에 내려주는 API를 구현한다고 가정합니다.

1. 먼저 주문 목록 100건을 가져오는 쿼리 **1번**이 실행됩니다:
   `SELECT * FROM orders ORDER BY created_at DESC LIMIT 100;` (**1회**)
2. 이어서 애플리케이션이 100개의 주문을 `for` 루프(또는 `.map()`, GraphQL 리졸버, ORM 지연 로딩 getter)로 순회하면서 각 주문의 상세 상품을 개별 조회합니다:
   * `SELECT * FROM order_items WHERE order_id = 'ord_1';`
   * `SELECT * FROM order_items WHERE order_id = 'ord_2';`
   * ... (`100`번 반복 = **N회**)

총 **`1 + 100 = 101번`**의 쿼리가 실행됩니다. 쿼리 1개 자체는 인덱스를 타서 `0.2ms`밖에 안 걸릴지라도, 6.2절에서 확인했듯 백엔드 서버와 DB 서버 사이에는 물리적인 **네트워크 왕복 시간(RTT, 예: 왕복 `1.5ms`)**이 존재합니다. 루프 안에서 `await`로 직렬 실행하면 `101 × 1.5ms ≈ 150ms` 이상 커넥션을 붙잡고 있게 되고, 설령 `Promise.all`로 100개를 동시에 쏘더라도 **단 1명의 사용자가 우리 서버의 10개짜리 커넥션 풀 전체를 10바퀴나 독점**해 다른 사용자의 요청을 전부 대기열 타임아웃으로 몰아넣습니다.

해결 원칙은 명확합니다. **절대 루프 안에서 개별 DB 쿼리를 호출하지 말고, 필요한 외래키 ID 배열을 먼저 추출해 `JOIN` 또는 `WHERE order_id IN (...)`(PostgreSQL의 `= ANY($1)`) 배치 조회로 묶어 네트워크 왕복을 상수 횟수(`1회` 또는 `2회`)로 압축**합니다.

```typescript
// orders/application/order-query.service.ts — N+1 안티패턴 제거 및 O(1) 쿼리 횟수 배치 조립
import { Injectable } from '@nestjs/common';
import { Pool } from 'pg';

export interface OrderWithItemsView {
  orderId: string;
  totalAmount: number;
  items: Array<{ productId: string; quantity: number }>;
}

@Injectable()
export class OrderQueryService {
  constructor(private readonly pool: Pool) {}

  /**
   * [안티패턴 경고] 절대 금지:
   * for (const order of orders) {
   *   const items = await this.pool.query('SELECT ... WHERE order_id = $1', [order.id]); // N번의 RTT 발생!
   * }
   */

  // [권장 표준 패턴] 1 + 1 (총 2회 쿼리 고정) IN/ANY 배치 로딩 + 메모리 Map O(N) 조립
  async getRecentOrdersWithItems(userId: string, limit = 50): Promise<OrderWithItemsView[]> {
    // 1단계 쿼리 (1회): 부모 목록인 주문 N건을 먼저 조회
    const ordersRes = await this.pool.query<{ id: string; amount: number }>(
      `SELECT id, amount
       FROM orders
       WHERE user_id = $1
       ORDER BY created_at DESC
       LIMIT $2`,
      [userId, limit],
    );

    if (ordersRes.rows.length === 0) {
      return [];
    }

    const orderIds = ordersRes.rows.map((o) => o.id);

    // 2단계 쿼리 (단 1회 고정!): 추출한 ID 배열 전체를 ANY($1) (표준 SQL의 IN 절과 동일)로 한 번에 일괄 조회
    const itemsRes = await this.pool.query<{
      order_id: string;
      product_id: string;
      quantity: number;
    }>(
      `SELECT order_id, product_id, quantity
       FROM order_items
       WHERE order_id = ANY($1::uuid[])`,
      [orderIds],
    );

    // 3단계: V8 메모리 상에서 Map을 이용해 O(N + M) 선형 시간에 부모-자식 그룹화 (중첩 find 루프 O(N*M) 방지)
    const itemsByOrderId = new Map<string, Array<{ productId: string; quantity: number }>>();
    for (const row of itemsRes.rows) {
      let bucket = itemsByOrderId.get(row.order_id);
      if (!bucket) {
        bucket = [];
        itemsByOrderId.set(row.order_id, bucket);
      }
      bucket.push({ productId: row.product_id, quantity: row.quantity });
    }

    return ordersRes.rows.map((order) => ({
      orderId: order.id,
      totalAmount: Number(order.amount),
      items: itemsByOrderId.get(order.id) ?? [],
    }));
  }
}
```

* **ORM 지연 로딩(Lazy Loading)이 만드는 숨은 폭탄:** TypeORM 등에서 연관 필드를 `Promise<OrderItem[]>` 형태의 지연 로딩으로 열어두면, 개발자가 서비스 계층에서는 아무 쿼리도 안 날린 줄 알았다가 컨트롤러 응답 직렬화(`JSON.stringify` 또는 템플릿/DTO 매핑) 단계에서 은밀하게 수백 번의 개별 쿼리가 터져 나갑니다. 따라서 실무 팀 컨벤션에서는 **ORM의 암시적 지연 로딩 기능을 아예 금지**하고 필요한 연관 데이터는 쿼리 서비스에서 명시적으로 로딩하도록 강제하는 것이 안전합니다.
* **단일 `LEFT JOIN` vs `1 + 1` 배치 쿼리(`WHERE IN`)의 선택 트레이드오프:** *"그냥 처음부터 `orders LEFT JOIN order_items`로 쿼리 1번에 다 가져오면 무조건 더 좋은 것 아닌가?"*라는 꼬리질문이 면접에서 자주 나옵니다.
  * **`JOIN`이 유리한 경우:** `1:1` 관계이거나 자식 테이블 조건으로 부모를 필터링·정렬해야 할 때는 단일 `JOIN` 쿼리 1회가 가장 빠릅니다.
  * **`WHERE IN` 2회 분할이 유리한 경우:** 부모 행(`orders`)에 무거운 텍스트 컬럼이 많고 주문당 상품이 30개씩 붙어 있는 **`1:N` 페이지네이션(`LIMIT 50`)** 상황입니다. 첫째, `JOIN` 상태에서 그냥 `LIMIT 50`을 걸면 주문 50개가 아니라 부풀려진 조인 결과 행 50줄만 잘려 나와 주문 개수가 깨집니다. 둘째, 부모 주문의 컬럼 데이터가 자식 개수(30배)만큼 중복 복제되어 DB→백엔드 간 네트워크 전송 바이트(카테시안 곱 팽창, Cartesian Explosion)가 폭증합니다. 이때는 위 코드처럼 부모 ID 50개를 먼저 정확히 페이징해 가져온 뒤 `WHERE order_id IN (...)`으로 자식을 따로 퍼 올리는 **2회 분할 배치 로딩**이 훨씬 깔끔하고 빠릅니다.

> **실전 치트시트 (7.5절)**
> * **기술 인터뷰:** "N+1 쿼리 문제가 발생하는 원인과 해결 방법, 그리고 `JOIN` 대비 `IN` 배치 조회의 장단점을 설명하세요." → 부모 엔티티 `N`건을 1번 조회한 뒤 ORM 지연 로딩이나 루프 내 개별 쿼리로 연관 엔티티를 `N`번 추가 조회해 총 `1+N`번의 DB 왕복(RTT)과 커넥션 점유를 일으키는 현상입니다. 해결을 위해 지연 로딩을 배제하고 `JOIN`이나 `WHERE id IN (...)` 배치 로딩으로 쿼리 수를 상수로 고정합니다. 특히 `1:N` 관계에서 정확한 `LIMIT` 페이지네이션이 필요하거나 `1:N:M` 다중 조인으로 인한 행 중복 팽창(Cartesian Product)을 피해야 할 때는 단일 `JOIN`보다 2회 `IN` 분할 조회가 유리합니다.
> * **라이브 코딩:** 배열 두 개(`orders`, `items`)를 합칠 때 `orders.map(o => ({ ...o, items: items.filter(i => i.orderId === o.id) }))`처럼 짜면 데이터 1만 건에서 `O(N × M)` CPU 블로킹(1.8절)이 발생합니다. 반드시 위 코드처럼 `new Map()`으로 먼저 그룹핑해 `O(N + M)`으로 작성하십시오.
> * **실무 운영:** 개발/스테이징 환경에서는 ORM의 쿼리 로깅(`logging: true`)이나 요청당 실행 쿼리 카운터를 켜 두어, 단일 HTTP 요청 1건에서 실행된 SQL 횟수가 임계치(예: `15회`)를 넘기면 즉시 경고 로그가 찍히도록 자동 탐지망을 구축하십시오.

### 구획 7 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **계층 분리와 Symbol DIP** | `Controller -> Service(Domain) -> Repository`로 역할을 분리하고 런타임 타입 소거를 우회해 `Symbol` 토큰과 `@Inject(TOKEN)`으로 구현체 바인딩 | 컨트롤러에 비즈니스 로직·SQL 혼재(Fat Controller) 시 크론·큐에서 재사용 불가, Active Record 남용 시 DB·HTTP 모킹 없이 도메인 규칙 단위 테스트 불가 | 핵심 도메인은 순수 엔티티 + Data Mapper `Repository` 분리로 1ms 단위 메모리 테스트 확보, 단순 관리 CRUD만 선택적 경량화 허용 |
| **DB 커넥션 풀 사이징** | 부트스트랩 시 맺은 영구 TCP 연결을 재사용해 핸드셰이크 비용 제거, 적정 총 활성 연결은 `(DB 코어 × 2) + 디스크 스핀들` 경험식 기준 설계 | Pod 오토스케일링 시 `인스턴스 수 × 풀 max`가 DB `max_connections`를 초과하거나 과다 활성 연결로 DB 컨텍스트 스위칭·락 경합 급증, `pool.on('error')` 미등록 시 프로세스 종료 | Pod당 `max`를 `5~15`로 보수 제한(대규모는 `PgBouncer`/RDS Proxy 다중화), `connectionTimeoutMillis`·`statement_timeout` 설정 및 `pool.on('error')` 리스너 필수 등록 |
| **HTTP Keep-Alive와 계층 타임아웃** | `undici.Agent`로 소켓을 재사용해 Ephemeral 포트 `TIME_WAIT` 고갈을 막고 연결·헤더·본문·전체(`AbortSignal.timeout`) 데드라인 분리 | 타임아웃 없는 `fetch`가 하류 행(Hang) 시 Promise·클로저 메모리를 무한 누수, 클라이언트 `keepAliveTimeout`이 상대 LB(60초)보다 길면 닫힌 소켓 재사용으로 `ECONNRESET` 유발 | `keepAliveTimeout`을 상대 LB보다 짧게(예: `30_000ms`) 설정하고 `connectTimeout`·`headersTimeout`·`AbortSignal.timeout`을 모두 명시 |
| **N+1 쿼리와 배치 조립** | 부모 목록 조회 후 외래키 배열을 추출해 `JOIN` 또는 `WHERE col = ANY($1)`(`IN`) 배치 쿼리로 DB 왕복(RTT) 횟수를 상수(`1~2회`)로 고정 | ORM 지연 로딩이나 루프 내 개별 쿼리로 `1 + N`회 왕복 시 1개 API가 커넥션 풀 전체를 독점, 메모리 조립 시 중첩 `.filter()` 사용 시 `O(N × M)` CPU 블로킹 | 암시적 지연 로딩 금지, `1:N` `LIMIT` 페이징·다중 조인 카테시안 팽창 회피 시 `1 + 1` 배치 조회 후 `new Map()`으로 `O(N + M)` 그룹화, 스테이징 쿼리 카운터 감시 |

> **면접 꼬리질문 1문장 방어선**
> - **Q. NestJS에서 `interface` 타입만으로 Repository를 생성자 주입하면 실패하는 이유와 해결책은 무엇인가요?**
>   **A.** TypeScript 인터페이스는 트랜스파일 과정에서 소거되어 런타임 메타데이터가 남지 않으므로, 런타임에 유지되는 `Symbol` 토큰을 선언하고 `@Inject(TOKEN)`과 모듈의 `{ provide: TOKEN, useClass: 구현체 }`로 바인딩해야 합니다.
> - **Q. DB 커넥션 풀 `max`를 크게 잡았는데도 오히려 API 지연과 타임아웃이 늘어나는 이유는 무엇인가요?**
>   **A.** 물리적 DB 코어 수를 훨씬 초과한 동시 활성 쿼리는 DB 서버의 컨텍스트 스위칭과 락 경합을 폭증시켜 전체 처리량을 떨어뜨리며, 오토스케일링 환경에서는 `Pod 수 × max`가 DB `max_connections` 한계까지 포화시키기 때문입니다.
> - **Q. N+1 문제 해결 시 단일 `LEFT JOIN` 대신 `1 + 1` 배치 조회(`WHERE IN` / `ANY`)를 선택해야 하는 기준은 무엇인가요?**
>   **A.** `1:N` 관계에서 부모 행 기준의 정확한 `LIMIT` 페이지네이션이 필요하거나 다중 조인으로 인해 부모 컬럼 데이터가 자식 배수만큼 중복 전송되는 카테시안 곱 팽창을 막아야 할 때는 부모 페이징 후 `IN`/`ANY` 배치 조회와 `Map` 그룹핑이 유리합니다.

---

## 구획 8. 트랜잭션 경계, 동시성 제어와 분산 정합성 (`7.8 → 8.7`)

Chapter 6에서 데이터를 안전하고 빠르게 조회하는 읽기 경로(Read Path)와 커넥션 풀을 완성했습니다. 이제 백엔드 엔지니어링에서 가장 치명적인 금전·데이터 사고가 발생하는 **쓰기 경로(Write Path)와 동시성 제어**로 진입합니다.

개발자 혼자 API를 한 번씩 호출해 볼 때는 아무런 버그가 드러나지 않습니다. 하지만 실무 프로덕션에서는 사용자가 결제 버튼을 `0.1초` 간격으로 더블 클릭하고, 모바일 네트워크가 끊겨 클라이언트가 같은 요청을 자동 재전송하며, 외부 PG사 서버가 5초간 멈추거나, DB 저장 직후 서버 전원이 꺼집니다. Chapter 7에서는 DB 트랜잭션과 행 잠금(Row Lock)의 물리적 원리부터 출발해 **트랜잭션 내부 외부 I/O 배제**, **멱등성(`Idempotency-Key`)과 원자적 상태 전이**, 그리고 메시지 유실을 차단하는 **Transactional Outbox 패턴**까지 실전 코드로 관통합니다.

---

<a id="acid-transactions-and-cls-propagation"></a>
### `7.8` DB 트랜잭션(ACID)의 물리적 실체와 CLS 기반 트랜잭션 전파

**백엔드 기초 — 트랜잭션(ACID), 행 잠금(Row Lock), 그리고 `pool.query()`의 함정:**
계좌 이체 API에서 **"A의 잔액 1만 원 차감(`UPDATE`)"**과 **"B의 잔액 1만 원 증액(`UPDATE`)"**이라는 두 개의 SQL을 실행한다고 해 봅시다. 첫 번째 쿼리는 성공했는데 두 번째 쿼리 직전에 에러가 나면 1만 원이 공중분해됩니다. 이처럼 여러 개의 데이터 변경 작업을 **모두 성공해 반영(`COMMIT`)하거나, 하나라도 실패하면 처음 상태로 완전히 되돌리는(`ROLLBACK`) 쪼갤 수 없는 하나의 작업 단위**를 **트랜잭션(Transaction)**이라 부르며, RDBMS는 이를 통해 **ACID(원자성 Atomicity, 일관성 Consistency, 고립성 Isolation, 지속성 Durability)**를 보장합니다.

여기서 백엔드 입문자가 반드시 알아야 할 두 가지 물리적 동작 규칙이 있습니다.

1. **`pool.query()` 두 번 호출은 트랜잭션이 될 수 없다:**
   구획 7.2에서 만든 `dbPool.query('BEGIN')`을 부르고 다음 줄에서 `dbPool.query('UPDATE ...')`를 부르면 어떻게 될까요? `Pool.query()`는 매 호출마다 풀에 있는 10개의 커넥션 중 아무거나 하나를 빌렸다가 즉시 반납합니다. 즉, `BEGIN`은 1번 커넥션에 날아가고 `UPDATE`는 3번 커넥션에 날아가 버리는 대참사가 일어납니다. 트랜잭션을 묶으려면 반드시 풀에서 **특정 커넥션 1개(`PoolClient`)를 명시적으로 대여(`pool.connect()`)해 독점 고정**한 상태에서 `BEGIN → 쿼리들 → COMMIT/ROLLBACK`을 모두 그 커넥션 위로 보낸 뒤 마지막에 `release()`로 반납해야 합니다.
2. **행 잠금(Row Lock)의 체류 시간:**
   트랜잭션 내부에서 특정 행을 수정(`UPDATE orders SET ... WHERE id = 'o1'`)하는 순간, DB 엔진은 데이터 정합성을 지키기 위해 **그 트랜잭션이 `COMMIT` 또는 `ROLLBACK`으로 완전히 끝날 때까지 해당 `'o1'` 행에 배타적 잠금(Row-level Lock)**을 걸어둡니다. 잠금이 풀리기 전까지는 다른 어떤 요청도 그 행을 수정하지 못하고 줄을 서서 기다려야 합니다.

구획 7.1에서 우리는 도메인 서비스(`CancelOrderService`)가 구체적인 DB 기술(`pg.PoolClient`)을 전혀 모르도록 인터페이스(`OrderRepository`)로 격리해 두었습니다. 그런데 여러 Repository 메서드를 하나의 트랜잭션으로 묶으려고 서비스 메서드마다 `execute(txClient: PoolClient, orderId: string)`처럼 DB 커넥션 객체를 인자로 끌고 다니면 계층 분리가 무너집니다. 여기서 구획 5.3에서 구축한 **`AsyncLocalStorage`**가 다시 한번 해결사로 등장합니다.

트랜잭션 매니저가 `pool.connect()`로 전용 커넥션을 빌려 `BEGIN`을 실행한 뒤, 해당 `PoolClient` 참조를 현재 비동기 흐름의 **`AsyncLocalStorage` 스토어**에 넣어 줍니다.
* Repository 내부의 쿼리 헬퍼는 스토어를 확인해 **활성 트랜잭션 커넥션이 있으면 그 커넥션을 재사용**하고, 없으면 기본 `dbPool`에서 단발성 쿼리를 실행합니다.
* 덕분에 서비스 계층은 DB 드라이버 타입으로 시그니처를 더럽히지 않고도 선언적으로 원자적 트랜잭션을 제어할 수 있습니다(실무 NestJS 생태계의 `@nestjs-cls/transactional` 플러그인이 정확히 이 원리로 동작합니다).

```typescript
// common/database/transaction-manager.service.ts
import { Injectable } from '@nestjs/common';
import { AsyncLocalStorage } from 'node:async_hooks';
import type { PoolClient, QueryResult, QueryResultRow } from 'pg';
import { InfraConnectionManager } from '../infra/database-and-http.provider.js';

export interface QueryExecutor {
  query<R extends QueryResultRow = QueryResultRow>(
    sql: string,
    params?: unknown[],
  ): Promise<QueryResult<R>>;
}

@Injectable()
export class TransactionManager {
  private readonly txStorage = new AsyncLocalStorage<PoolClient>();

  constructor(private readonly infra: InfraConnectionManager) {}

  // Repository들이 호출하는 단일 진입점: 현재 ALS 체인에 트랜잭션이 열려 있으면 자동 합류
  getExecutor(): QueryExecutor {
    return this.txStorage.getStore() ?? this.infra.dbPool;
  }

  async runInTransaction<T>(work: () => Promise<T>): Promise<T> {
    // 이미 상위 서비스에서 트랜잭션을 열어 둔 상태라면 새 커넥션을 빌리지 않고 기존 트랜잭션에 합류
    if (this.txStorage.getStore()) {
      return work();
    }

    const client = await this.infra.dbPool.connect();
    try {
      await client.query('BEGIN');
      const result = await this.txStorage.run(client, work);
      await client.query('COMMIT');
      return result;
    } catch (err) {
      await client.query('ROLLBACK');
      throw err;
    } finally {
      // 필수: 성공하든 예외가 터지든 대여한 커넥션을 반드시 풀에 반납 (누락 시 즉시 풀 고갈)
      client.release();
    }
  }
}
```

* **`finally { client.release() }` 누락 시 10초 내 서버 즉사:** 커넥션 풀 크기가 `10`일 때 예외 분기 하나에서라도 `client.release()`를 빼먹으면, 에러가 딱 10번 발생하는 순간 풀의 모든 커넥션이 영구 미반납 상태가 되어 이후 모든 API가 `ConnectionAcquireTimeout`으로 멈춥니다. 따라서 수동 `connect()` 호출은 비즈니스 코드에서 금지하고 반드시 위와 같은 단일 `runInTransaction` 래퍼 한 곳으로 통제해야 합니다.
* **중첩 트랜잭션 합류의 주의점:** 같은 트랜잭션 안에서 한 번의 쿼리가 SQL 문법·제약조건 에러를 내면 PostgreSQL은 해당 트랜잭션 전체를 `aborted` 상태로 전환하여 `try/catch`로 감싸더라도 이후 쿼리를 모두 거부합니다. 부분 롤백이 꼭 필요한 특수한 경우에만 `SAVEPOINT`를 명시적으로 사용합니다.

> **실전 치트시트 (7.8절)**
> * **기술 인터뷰:** "커넥션 풀 환경에서 트랜잭션이 동작하는 물리적 원리와 계층 오염 없이 트랜잭션을 전파하는 방법을 설명하세요." → 트랜잭션은 동일한 단일 TCP 커넥션(`PoolClient`)을 대여해 `BEGIN`부터 `COMMIT`/`ROLLBACK`까지 독점 유지한 뒤 `finally`에서 풀에 반납해야 성립합니다. 도메인 계층 시그니처에 DB 클라이언트를 노출하지 않으려면 `AsyncLocalStorage`에 대여한 트랜잭션 클라이언트를 바인딩해 하위 Repository들이 동일 커넥션을 암시적으로 참조하도록 설계합니다.
> * **라이브 코딩:** 트랜잭션 요구사항이 나오면 `try { BEGIN ... COMMIT } catch { ROLLBACK; throw err; } finally { client.release(); }` 패턴을 한 치의 오차도 없이 작성하십시오. 특히 `catch`에서 `ROLLBACK` 후 에러를 삼키지 않고 다시 `throw`해야 상위 에러 필터가 정상 작동합니다.
> * **실무 운영:** 한 요청 안에서 `pool.connect()`를 두 번 중첩해 빌리면(합류 처리 미비 시), 트래픽이 몰려 풀이 꽉 찼을 때 바깥 커넥션을 쥔 요청들이 안쪽 커넥션 반납을 서로 기다리는 **커넥션 풀 데드락(Pool Starvation Deadlock)**에 빠지므로 반드시 기존 스토어 존재 여부를 먼저 검사하십시오.

---

<a id="transaction-boundaries-no-external-io"></a>
### `8.1` 트랜잭션 경계 설계와 내부 외부 HTTP I/O 배제 원칙

7.1절에서 편리한 `runInTransaction()` 도구를 얻자마자 개발자들이 가장 먼저 저지르는 대형 사고가 있습니다. 주문 결제 흐름 전체를 깔끔하게 하나로 묶겠다며 **`runInTransaction` 블록 안에 외부 결제 게이트웨이(PG사) HTTP API 호출이나 알림 발송 웹훅을 통째로 집어넣는 것**입니다. 이 코드 한 줄이 왜 멀쩡하던 상품 목록 조회 API까지 전멸시키는지 추적해 보겠습니다.

6.2절에서 확인했듯 우리 서버의 DB 커넥션 풀 크기는 `10~20개`로 매우 작고 귀합니다.
만약 트랜잭션 블록 안에서 응답에 `3초`가 걸리는 외부 PG사 결제 승인 HTTP 요청을 `await`로 기다리면 무슨 일이 벌어질까요? 그 `3초` 내내 **우리 서버의 귀중한 DB 커넥션 1개와 해당 주문·재고 행의 Row Lock이 아무런 DB 일도 하지 않은 채 외부 네트워크를 기다리며 인질로 붙잡혀 있게 됩니다**.

따라서 **DB 트랜잭션 경계는 반드시 로컬 DB 내부 상태 변경의 최소 원자 단위에만 한정해야 하며, 외부 네트워크 I/O(HTTP, gRPC, 메일, 웹훅)는 절대 트랜잭션 안에 두어서는 안 됩니다**.

올바른 프로덕션 설계는 하나의 거대 트랜잭션을 **명시적 중간 상태(`PENDING`)를 둔 3단계 분리 구조**로 쪼개는 것입니다.

1. **1단계 (짧은 로컬 트랜잭션 — 선점 기록):** `PENDING` 상태로 결제/주문 레코드를 생성(및 필요 시 재고 예약 차감)하고 즉시 `COMMIT`하여 `5ms` 만에 DB 커넥션을 풀에 반납합니다.
2. **2단계 (트랜잭션 외부 — 네트워크 I/O 수행):** DB 커넥션을 전혀 점유하지 않은 상태에서 외부 PG사 결제 승인 HTTP API를 안전하게 호출합니다.
3. **3단계 (두 번째 짧은 로컬 트랜잭션 — 최종 상태 확정):** 외부 호출 결과에 따라 다시 커넥션을 잠깐 빌려 상태를 `PAID`(성공) 또는 `FAILED`(실패 및 예약 재고 복구)로 전이시키고 즉시 반납합니다.

```typescript
// payments/application/payment-orchestrator.service.ts
import { BadGatewayException, Injectable } from '@nestjs/common';
import crypto from 'node:crypto';
import { TransactionManager } from '../../common/database/transaction-manager.service.js';
import { InfraConnectionManager } from '../../common/infra/database-and-http.provider.js';

@Injectable()
export class PaymentOrchestratorService {
  constructor(
    private readonly txManager: TransactionManager,
    private readonly infra: InfraConnectionManager,
  ) {}

  async processOrderPayment(orderId: string, amount: number): Promise<{ paymentId: string; status: string }> {
    const paymentId = crypto.randomUUID();

    // [1단계] 짧은 로컬 트랜잭션: PENDING 상태 기록 후 수 ms 내에 즉시 COMMIT 및 DB 커넥션 반납!
    await this.txManager.runInTransaction(async () => {
      const db = this.txManager.getExecutor();
      await db.query(
        `INSERT INTO payments (id, order_id, amount, status)
         VALUES ($1, $2, $3, 'PENDING')`,
        [paymentId, orderId, amount],
      );
    });

    // [2단계] 트랜잭션 바깥: 외부 PG사 HTTP 호출 (지연이 3초 걸려도 DB 커넥션 풀과 Row Lock은 점유하지 않음)
    let pgApproved = false;
    try {
      const pgRes = await this.infra.requestExternalJson<{ approved: boolean }>(
        'https://pg.partner.example.com/v1/charges',
        {
          method: 'POST',
          headers: { 'content-type': 'application/json' },
          body: JSON.stringify({ paymentId, orderId, amount }),
          signal: AbortSignal.timeout(4_000),
        },
      );
      pgApproved = pgRes.approved;
    } catch {
      pgApproved = false;
    }

    const finalStatus = pgApproved ? 'PAID' : 'FAILED';

    // [3단계] 두 번째 짧은 로컬 트랜잭션: 최종 결과 반영 (실패 시 보상 로직 수행)
    await this.txManager.runInTransaction(async () => {
      const db = this.txManager.getExecutor();
      await db.query(
        `UPDATE payments SET status = $2, updated_at = NOW() WHERE id = $1 AND status = 'PENDING'`,
        [paymentId, finalStatus],
      );
      if (pgApproved) {
        await db.query(`UPDATE orders SET status = 'PAID' WHERE id = $1`, [orderId]);
      }
    });

    if (!pgApproved) {
      throw new BadGatewayException('PAYMENT_DECLINED_OR_UPSTREAM_TIMEOUT');
    }

    return { paymentId, status: finalStatus };
  }
}
```

* **외부 PG사 지연 1건이 부르는 전사 서비스 마비(Cascading Failure):** 외부 결제사가 일시적 장애로 응답을 `5초`씩 끌기 시작했다고 가정해 봅시다. 만약 트랜잭션이 외부 HTTP 호출을 감싸고 있다면, 초당 4명만 결제를 시도해도 3초 만에 10개짜리 DB 커넥션 풀이 **100% 고갈**됩니다. 그 순간 결제와 전혀 무관한 **메인 화면 상품 조회, 로그인 API까지 DB 커넥션을 빌리지 못해 `ConnectionAcquireTimeout`(500 에러)으로 서비스 전체가 전면 마비**됩니다.
* **2단계 커밋 분리의 트레이드오프와 대사(Reconciliation) 배치:** 트랜잭션을 쪼개면 *"2단계 PG사 결제는 성공했는데 3단계 DB 업데이트 직전에 우리 컨테이너가 재시작되면 어떻게 되는가?"*라는 과제가 생깁니다. 이때 DB에는 `PENDING` 흔적이 정확히 남아 있으므로, 백그라운드 스케줄러(조정 배치)가 **생성된 지 5분이 넘도록 `PENDING`에 머물러 있는 레코드들을 조회해 PG사 결제 조회 API로 실제 승인 여부를 대사(Reconciliation)한 뒤 `PAID` 반영 또는 망취소(보상 트랜잭션)**를 수행함으로써 가용성과 최종 정합성을 모두 완벽하게 달성할 수 있습니다.

> **실전 치트시트 (9.0절)**
> * **기술 인터뷰:** "DB 트랜잭션 내부에서 외부 결제 API나 웹훅 HTTP 호출을 수행하면 안 되는 이유와 올바른 설계 패턴을 설명하세요." → 제한된 크기(10~30개)의 DB 커넥션 풀과 Row Lock이 느린 외부 네트워크 대기 시간 동안 점유되어, 외부 서버 지연 시 커넥션 풀이 100% 고갈되고 단순 조회 API까지 전체 마비되는 연쇄 장애가 발생하기 때문입니다. 따라서 로컬 트랜잭션으로 `PENDING` 상태를 먼저 짧게 커밋해 커넥션을 반납한 뒤 트랜잭션 밖에서 외부 API를 호출하고, 두 번째 짧은 트랜잭션으로 `CONFIRMED`/`FAILED` 전이 및 미결 건 보정 배치를 두어야 합니다.
> * **라이브 코딩:** 코드 리뷰 및 과제 평가에서 `@Transactional()` 데코레이터나 `db.transaction(...)` 블록 안에 `fetch` / `axios` / 메일 발송 코드가 한 줄이라도 들어 있으면 시니어 채점관에게 가장 큰 감점 요인이 됩니다. 반드시 트랜잭션 블록 밖으로 빼십시오.
> * **실무 운영:** 2단계 외부 PG사 호출 시 네트워크 타임아웃이 발생했다고 해서 결제가 안 된 것인지(요청 전달 실패), PG사는 이미 돈을 뺐는데 응답 패킷만 유실된 것인지 단정할 수 없으므로 반드시 고유 `paymentId`로 PG사 단건 조회를 확인하거나 망취소 API를 호출해야 합니다.

---

<a id="concurrency-idempotency-key-and-cas-update"></a>
### `8.4` 동시성 경합과 멱등성(`Idempotency-Key`) · 원자적 상태 전이

**백엔드 기초 — Check-Then-Act 경쟁 상태(Race Condition)와 멱등성(Idempotency):**
백엔드 무경험자가 작성하는 가장 위험한 코드 패턴이 바로 **"먼저 `SELECT`로 확인한 뒤(Check), 애플리케이션 `if`문을 통과하면 `INSERT`/`UPDATE`를 실행하는(Act)"** 구조입니다.

사용자가 1만 원짜리 결제 버튼을 실수로 동시에 두 번 따닥(더블 클릭) 눌렀을 때 서버에 `1ms` 차이로 도착한 요청 A와 요청 B의 실행 타임라인을 보겠습니다.
1. `0ms`: 요청 A가 `SELECT status FROM orders WHERE id = 'o1'` 실행 → `'PENDING'` 반환.
2. `1ms`: 요청 A가 아직 업데이트하기 전, 요청 B도 똑같이 `SELECT` 실행 → 여전히 `'PENDING'` 반환!
3. `5ms`: 요청 A와 요청 B 둘 다 `if (order.status === 'PENDING')` 조건문을 무사히 통과해 버림!
4. 결과: **결제 API가 두 번 호출되고 포인트가 두 번 차감되는 이중 결제(Double Spending) 사고 발생**.

이처럼 실행 타이밍에 따라 결과가 깨지는 현상을 **경쟁 상태(Race Condition)**라 부르며, 같은 요청이 네트워크 재시도나 웹훅 중복 전송으로 1번 오든 10번 오든 **시스템에 미치는 부수효과(결제, 재고 차감)는 오직 딱 1번만 적용되고 동일한 결과를 돌려주는 성질**을 **멱등성(Idempotency)**이라고 합니다.

HTTP 메서드 중 조회(`GET`), 전체 덮어쓰기(`PUT`), 삭제(`DELETE`)는 스펙상 본래 멱등성을 가지도록 설계되지만, 주문 생성이나 결제 승인 같은 **`POST` 요청은 기본적으로 멱등하지 않습니다**. 모바일 환경의 타임아웃 재시도나 PG사/파트너 웹훅의 중복 전달 환경에서도 이중 결제를 0%로 막으려면 애플리케이션 `if`문이 아니라 **DB 엔진 레벨의 유니크 선점(`Idempotency-Key`)과 조건부 원자적 `UPDATE`**를 결합해야 합니다.

이중 실행을 차단하는 두 겹의 원자적 잠금장치입니다.

1. **클라이언트 `Idempotency-Key` + DB 복합 `UNIQUE` 선점 (`INSERT ... ON CONFLICT`)**
   클라이언트는 결제 버튼을 누를 때 생성한 UUID를 HTTP 헤더 `Idempotency-Key: 550e8400-...`에 실어 보냅니다(재시도할 때도 똑같은 키를 재전송합니다).
   서버는 조회(`SELECT`)부터 하지 않고, **`(user_id, idempotency_key)`에 복합 `UNIQUE` 제약**이 걸린 `idempotency_records` 테이블에 **`INSERT ... ON CONFLICT DO NOTHING`**을 먼저 실행합니다. 동시에 10개의 중복 요청이 밀려와도 RDBMS의 인덱스 잠금 덕분에 **정확히 단 1개의 요청만 `rowCount === 1`을 얻어 실행 권리를 획득**하고, 나머지 9개는 `0`을 받아 즉시 차단되거나 기존 응답 스냅샷을 돌려받습니다.
2. **원자적 상태 전이 (Compare-And-Swap SQL: `UPDATE ... WHERE status = 'PENDING'`)**
   상태를 바꿀 때도 엔티티를 읽어 수정 후 덮어쓰는 대신, `UPDATE` 문의 **`WHERE` 조건절에 반드시 기대하는 이전 상태(`AND status = 'PENDING'`)를 명시**합니다. DB 엔진은 조건 검사(Check)와 값 변경(Act)을 행 잠금 하에 **단일 원자 연산**으로 처리하므로, 실행 결과의 **`rowCount`(영향받은 행 수)가 정확히 `1`인 요청만** 후속 부수효과(포인트 지급, 외부 발송 등)를 실행할 자격을 얻습니다.

아래는 요청 페이로드 위변조 검증까지 포함한 NestJS 실전 멱등성 처리 구현입니다.

```typescript
// common/idempotency/idempotent-order.service.ts
import {
  BadRequestException,
  ConflictException,
  Injectable,
  UnprocessableEntityException,
} from '@nestjs/common';
import crypto from 'node:crypto';
import { TransactionManager } from '../database/transaction-manager.service.js';

interface IdempotencyRow {
  request_hash: string;
  status: 'IN_PROGRESS' | 'COMPLETED';
  response_body: Record<string, unknown> | null;
}

@Injectable()
export class IdempotentPaymentService {
  constructor(private readonly txManager: TransactionManager) {}

  async confirmOrderIdempotently(
    userId: string,
    idempotencyKey: string,
    payload: { orderId: string; amount: number },
  ): Promise<Record<string, unknown>> {
    if (!idempotencyKey || idempotencyKey.length > 128) {
      throw new BadRequestException('VALID_IDEMPOTENCY_KEY_REQUIRED');
    }

    // 같은 Idempotency-Key로 다른 금액/주문을 보낸 악의적 재사용을 잡기 위한 요청 본문 해시
    const requestHash = crypto
      .createHash('sha256')
      .update(JSON.stringify(payload))
      .digest('hex');

    // [1단계] 원자적 키 선점 시도 (SELECT 후 INSERT 안티패턴 배제!)
    const db = this.txManager.getExecutor();
    const claimRes = await db.query(
      `INSERT INTO idempotency_keys (user_id, key, request_hash, status)
       VALUES ($1, $2, $3, 'IN_PROGRESS')
       ON CONFLICT (user_id, key) DO NOTHING
       RETURNING key`,
      [userId, idempotencyKey, requestHash],
    );

    // 이미 동일 키가 선점되어 있는 경우 (중복 클릭 또는 타임아웃 후 재시도)
    if (claimRes.rowCount === 0) {
      const existing = await db.query<IdempotencyRow>(
        `SELECT request_hash, status, response_body
         FROM idempotency_keys
         WHERE user_id = $1 AND key = $2`,
        [userId, idempotencyKey],
      );
      const record = existing.rows[0];

      if (record.request_hash !== requestHash) {
        throw new UnprocessableEntityException('IDEMPOTENCY_KEY_PAYLOAD_MISMATCH');
      }
      if (record.status === 'IN_PROGRESS') {
        // 첫 번째 요청이 아직 처리 중임 -> 클라이언트에 잠시 후 재조회 유도
        throw new ConflictException('REQUEST_ALREADY_IN_PROGRESS');
      }
      // 이미 완료된 요청 -> 부수효과 재실행 없이 저장해 둔 이전 성공 응답을 그대로 반환!
      return record.response_body!;
    }

    // [2단계] 선점에 성공한 단 1개의 요청만 원자적 상태 전이 트랜잭션 수행
    try {
      return await this.txManager.runInTransaction(async () => {
        const tx = this.txManager.getExecutor();

        // 핵심: WHERE 절에 이전 상태(status = 'PENDING')를 걸어 이중 상태 전이를 DB 레벨에서 차단
        const transitionRes = await tx.query<{ id: string }>(
          `UPDATE orders
           SET status = 'PAID', updated_at = NOW()
           WHERE id = $1 AND user_id = $2 AND status = 'PENDING'
           RETURNING id`,
          [payload.orderId, userId],
        );

        if (transitionRes.rowCount !== 1) {
          throw new ConflictException('ORDER_NOT_IN_PAYABLE_STATE');
        }

        const responseBody = { orderId: payload.orderId, status: 'PAID' };

        await tx.query(
          `UPDATE idempotency_keys
           SET status = 'COMPLETED', response_body = $3::jsonb
           WHERE user_id = $1 AND key = $2`,
          [userId, idempotencyKey, JSON.stringify(responseBody)],
        );

        return responseBody;
      });
    } catch (err) {
      // 비즈니스 전이 실패 시 클라이언트가 재시도할 수 있도록 미완료 선점 레코드 정리
      await db.query(
        `DELETE FROM idempotency_keys WHERE user_id = $1 AND key = $2 AND status = 'IN_PROGRESS'`,
        [userId, idempotencyKey],
      );
      throw err;
    }
  }
}
```

* **전역 단일 `key` 유니크의 충돌/탈취 위험:** 테이블 유니크 제약을 `idempotency_key` 단독 컬럼에만 걸어 두면 사용자 A가 우연히(또는 의도적으로 예측 가능한 키로) 사용자 B와 같은 키를 보냈을 때 충돌하거나 타인의 응답 유무를 떠볼 수 있으므로, 반드시 **`(user_id, key)` 복합 유니크 제약**으로 테넌트·사용자 범위를 격리해야 합니다.
* **스토리지 누적 비용과 TTL 관리 트레이드오프:** 모든 변경 요청의 멱등성 키와 응답 JSON 스냅샷을 영구 보관하면 테이블과 인덱스 용량이 계속 커집니다. 따라서 실무에서는 비즈니스 재시도 유효 창구(통상 `24시간 ~ 7일`) 기준의 `expires_at` 컬럼(또는 Redis `SET key val NX EX 86400` + DB 원자적 상태 전이 조합)을 두고 만료된 오래된 키를 주기적으로 청소하는 수명주기 정책을 함께 운영합니다.

> **실전 치트시트 (8.4절)**
> * **기술 인터뷰:** "결제나 쿠폰 발급 API에서 더블 클릭 및 네트워크 재시도로 인한 중복 처리를 어떻게 효과적으로 막나요?" → 애플리케이션의 `SELECT` 후 `INSERT` 패턴(Check-Then-Act)은 동시 요청 시 Race Condition에 뚫리므로 두 가지를 결합합니다. 첫째, 클라이언트가 보낸 `Idempotency-Key`를 `(user_id, key)` 복합 `UNIQUE` 제약과 `INSERT ... ON CONFLICT DO NOTHING`으로 원자적 선점해 첫 요청만 실행하고 완료된 응답 스냅샷을 재반환합니다. 둘째, 상태 변경 쿼리 자체도 `UPDATE ... WHERE id = $1 AND status = 'PENDING'` 조건부 원자 전이로 작성해 `affectedRows === 1`일 때만 부수효과를 수행합니다.
> * **라이브 코딩:** 선착순 쿠폰 발급이나 포인트 차감 라이브 코딩 문제가 나오면 절대 JS 변수로 잔액을 빼서 덮어쓰지 말고, `UPDATE wallets SET balance = balance - $2 WHERE user_id = $1 AND balance >= $2 RETURNING balance` 한 줄로 음수 잔액과 동시성 경합을 동시에 해결하십시오.
> * **실무 운영:** 외부 웹훅(PG사 결제 완료 통지, GitHub/Stripe 이벤트) 수신 엔드포인트는 송신 측이 `200 OK`를 못 받으면 수차례 중복 발송하는 것이 기본 스펙이므로, 웹훅의 고유 `event_id`를 그대로 `idempotency_key`로 삼아 중복 수신을 무해하게 흡수하도록 설계하십시오.

---

<a id="dual-write-and-transactional-outbox"></a>
### `8.7` Dual Write 유실 문제와 Transactional Outbox 패턴

**백엔드 기초 — 비동기 메시지 브로커(Message Broker)와 이벤트 기반 결합 분리:**
주문이 완료(`ORDER_CREATED`)되었을 때 정산 서버에 장부를 기록하고, 알림 서버로 카카오톡을 보내고, 검색 엔진 인덱스를 갱신해야 한다고 가정해 봅시다. 주문 API 안에서 이 세 서버에 직접 동기 HTTP 요청을 보내면 하나만 죽어도 주문 자체가 실패하고 응답 속도가 느려집니다.

그래서 현대 백엔드는 중간에 **메시지 브로커(Kafka, RabbitMQ, AWS SQS, BullMQ 등 — 서버 간 우체통 역할)**를 둡니다. 주문 서버(Producer)는 브로커에 `'ORDER_CREATED'` 메시지 봉투만 툭 던져 넣고 즉시 사용자에게 응답하며, 정산·알림 서버(Consumer)들이 각자 자신의 속도로 브로커에서 메시지를 꺼내 비동기로 처리합니다.

여기서 분산 시스템 면접 단골 1순위 함정인 **이중 쓰기(Dual Write) 정합성 파괴 문제**가 발생합니다.

```typescript
// [치명적 안티패턴: Dual Write] 서로 다른 두 저장소(PostgreSQL과 Kafka)는 단일 트랜잭션으로 안 묶임!
await db.insertOrder(order);           // 1) DB 커밋 성공!
await kafkaProducer.send(orderEvent);  // 2) 여기서 네트워크 순단이나 컨테이너 재시작 발생 -> 이벤트 영구 증발!
```

1번을 먼저 하면 DB에는 주문이 저장됐는데 정산·배송 이벤트가 영구 유실되고, 순서를 뒤집어 Kafka 발행을 먼저 한 뒤 DB 커밋이 실패하면 실제로는 없는 유령 주문이 배송되는 참사가 벌어집니다. 무거운 분산 트랜잭션(2PC) 없이 이 두 작업의 원자성을 100% 보장하는 표준 해법이 **Transactional Outbox 패턴**입니다.

아이디어는 놀랍도록 명쾌합니다. **외부 메시지 브로커로 바로 쏘지 말고, 비즈니스 테이블(`orders`)과 같은 물리 데이터베이스 안에 있는 `outbox_events` 테이블에 이벤트 레코드를 하나의 로컬 DB 트랜잭션으로 함께 `INSERT`하는 것**입니다.

1. **원자적 로컬 커밋:** 같은 PostgreSQL 트랜잭션 안이므로 `orders` 저장과 `outbox_events` 저장은 ACID 원칙에 의해 **둘 다 100% 함께 성공하거나 둘 다 함께 롤백**됩니다(Dual Write 소멸).
2. **비동기 릴레이 발행 (Polling Relay 또는 CDC):** 별도의 백그라운드 **Outbox 릴레이 워커**가 주기적으로 `outbox_events` 테이블에서 미발행(`published_at IS NULL`) 행들을 읽어 Kafka/RabbitMQ에 실제로 전송한 뒤 `published_at = NOW()`로 마킹합니다(또는 Debezium 같은 CDC 도구가 DB 트랜잭션 로그 WAL을 읽어 발행합니다). 이때 여러 대의 NestJS Pod 워커가 같은 이벤트를 중복으로 집어 가지 않도록 PostgreSQL의 **`FOR UPDATE SKIP LOCKED`** 구문을 사용하면 이미 다른 워커가 집어 든 행은 대기 없이 건너뛰어 병렬 처리가 가능합니다. 단, 이 락을 쥔 채 브로커 발행(외부 I/O)까지 하면 7.2절의 원칙(트랜잭션 + 외부 I/O 금지)을 어기게 되므로, 아래 구현은 **① 짧은 트랜잭션으로 행을 임대(lease)하고 커밋 → ② 트랜잭션 밖에서 발행 → ③ 별도 트랜잭션으로 마킹**의 3단계로 나눕니다.

아래는 비즈니스 트랜잭션 기록부터 다중 인스턴스 안전 릴레이 워커까지 완결된 NestJS 구현입니다.

```typescript
// orders/application/create-order-with-outbox.service.ts
import { Injectable, OnModuleDestroy, OnModuleInit } from '@nestjs/common';
import crypto from 'node:crypto';
import { TransactionManager } from '../../common/database/transaction-manager.service.js';
import { StructuredJsonLogger } from '../../common/observability/structured-logger.service.js';

export interface MessageBrokerProducer {
  publish(topic: string, eventId: string, payload: string): Promise<void>;
}

@Injectable()
export class CreateOrderService {
  constructor(private readonly txManager: TransactionManager) {}

  async createOrder(userId: string, totalAmount: number): Promise<{ orderId: string }> {
    const orderId = crypto.randomUUID();
    const eventId = crypto.randomUUID();

    // 핵심: 비즈니스 데이터(orders)와 발행할 이벤트(outbox_events)를 단일 로컬 DB 트랜잭션으로 묶음!
    await this.txManager.runInTransaction(async () => {
      const tx = this.txManager.getExecutor();

      await tx.query(
        `INSERT INTO orders (id, user_id, amount, status) VALUES ($1, $2, $3, 'CREATED')`,
        [orderId, userId, totalAmount],
      );

      await tx.query(
        `INSERT INTO outbox_events (id, aggregate_id, event_type, payload)
         VALUES ($1, $2, 'ORDER_CREATED', $3::jsonb)`,
        [eventId, orderId, JSON.stringify({ eventId, orderId, userId, totalAmount })],
      );
    });

    return { orderId };
  }
}

// 백그라운드 릴레이 워커: 미발행 Outbox 레코드를 안전하게 브로커로 전달
@Injectable()
export class OutboxRelayWorker implements OnModuleInit, OnModuleDestroy {
  private timer!: NodeJS.Timeout;
  private isFlushing = false;

  constructor(
    private readonly txManager: TransactionManager,
    private readonly broker: MessageBrokerProducer,
    private readonly logger: StructuredJsonLogger,
  ) {}

  onModuleInit() {
    this.timer = setInterval(() => {
      void this.flushBatch();
    }, 1_000);
    this.timer.unref();
  }

  async flushBatch(): Promise<void> {
    if (this.isFlushing) return;
    this.isFlushing = true;

    try {
      // 1단계 (짧은 트랜잭션): 미발행 행을 '임대(lease)'로 선점하고 즉시 커밋합니다.
      // FOR UPDATE SKIP LOCKED로 다른 Pod 워커가 잡은 행은 건너뛰며,
      // claimed_until이 지나면 죽은 워커의 행도 다른 워커가 다시 집어 갑니다.
      // (사전 조건: outbox_events에 claimed_until TIMESTAMPTZ NULL 컬럼이 있어야 합니다.)
      const rows = await this.txManager.runInTransaction(async () => {
        const tx = this.txManager.getExecutor();
        const { rows } = await tx.query<{ id: string; event_type: string; payload: unknown }>(
          `UPDATE outbox_events
              SET claimed_until = NOW() + INTERVAL '30 seconds'
            WHERE id IN (
              SELECT id FROM outbox_events
               WHERE published_at IS NULL
                 AND (claimed_until IS NULL OR claimed_until < NOW())
               ORDER BY created_at ASC
               LIMIT 50
               FOR UPDATE SKIP LOCKED
            )
            RETURNING id, event_type, payload`,
        );
        return rows;
      });

      if (rows.length === 0) return;

      // 2단계 (트랜잭션 밖): 외부 I/O인 브로커 발행은 DB 트랜잭션·행 락을 쥐지 않은 채 수행합니다.
      // 7.2절의 '트랜잭션 안에서 외부 I/O 금지' 원칙을 릴레이에서도 지킵니다.
      const publishedIds: string[] = [];
      try {
        for (const row of rows) {
          await this.broker.publish(row.event_type, row.id, JSON.stringify(row.payload));
          publishedIds.push(row.id);
        }
      } finally {
        // 3단계 (별도 짧은 트랜잭션): 성공한 행만 마킹합니다.
        // 여기서 실패하면 임대 만료 후 재발행되므로 At-Least-Once이며, 컨슈머 멱등성이 필요합니다.
        if (publishedIds.length > 0) {
          await this.txManager.runInTransaction(async () => {
            await this.txManager.getExecutor().query(
              `UPDATE outbox_events SET published_at = NOW() WHERE id = ANY($1::uuid[])`,
              [publishedIds],
            );
          });
        }
      }
    } catch (err) {
      this.logger.log('error', 'outbox_relay_flush_failed', {
        error: err instanceof Error ? err.message : String(err),
      });
    } finally {
      this.isFlushing = false;
    }
  }

  onModuleDestroy() {
    clearInterval(this.timer);
  }
}
```

* **At-Least-Once(최소 한 번 전달) 특성과 컨슈머 측 멱등성의 필연적 결합:** 위 릴레이 워커가 `broker.publish()`로 Kafka에 메시지를 보내는 데는 성공했는데, 바로 다음 줄의 `UPDATE outbox_events SET published_at = NOW()` 커밋 직전에 DB 연결이 끊기면 어떻게 될까요? 다음 주기에 워커가 깨어나 아직 `published_at IS NULL`인 그 이벤트를 **한 번 더 브로커로 발행**합니다. 즉, Outbox 패턴은 이벤트 유실을 막아 주지만 중복 발행 가능성은 열려 있는 **At-Least-Once(최소 1회 전달)** 모델입니다. 따라서 메시지를 받아서 처리하는 정산·알림 **컨슈머 측에서도 반드시 7.3절에서 구현한 `eventId` 기반 멱등성 선점(`INSERT ... ON CONFLICT DO NOTHING`)**을 수행해야 시스템 전체가 논리적인 **Exactly-Once(정확히 1회 처리)** 효과를 달성하게 됩니다.
* **릴레이 트랜잭션과 8.1절 원칙의 조화:** 만약 브로커(Kafka) 장애가 길어질 때 릴레이 워커가 커넥션 풀 전체를 점유하지 않도록 워커는 단일 배치 루프(`isFlushing` 가드, 커넥션 최대 1개만 사용)와 짧은 발행 타임아웃으로 격리하거나, 대규모 트래픽에서는 폴링 대신 DB WAL 로그를 비침투적으로 읽는 CDC(Debezium)로 전환합니다.

> **실전 치트시트 (8.7절)**
> * **기술 인터뷰:** "DB 저장 후 Kafka 이벤트를 발행할 때 발생하는 Dual Write 문제와 해결책, 그리고 컨슈머 측에서 반드시 동반되어야 할 설계를 설명하세요." → DB 커밋 직후 브로커 발행이 실패하거나 프로세스가 죽으면 데이터 불일치(이벤트 유실)가 발생합니다. 이를 해결하기 위해 도메인 테이블과 동일한 DB 트랜잭션 내 `outbox` 테이블에 이벤트를 함께 저장해 원자성을 확보하고 별도 릴레이(폴링 또는 CDC)가 브로커에 발행하는 Transactional Outbox 패턴을 사용합니다. 단, 릴레이 재시도로 인해 최소 한 번(At-Least-Once) 전달되므로, 수신 컨슈머는 반드시 `eventId` 유니크 제약 기반의 **멱등성 처리**를 구현해야 합니다.
> * **라이브 코딩:** 아키텍처 설계 면접이나 심화 과제에서 *"주문 완료 시 외부 알림/포인트 적립이 절대 유실되지 않게 하라"*는 조건이 붙으면 `outbox_events` 테이블 스키마 5줄과 동일 트랜잭션 `INSERT` 코드를 제시하십시오. 합격 여부를 가르는 결정타가 됩니다.
> * **실무 운영:** 완료된 `outbox_events` 행(`published_at IS NOT NULL`)을 방치하면 테이블 비대화로 폴링 인덱스 스캔이 느려지므로, 부분 인덱스(`CREATE INDEX idx_outbox_unpublished ON outbox_events(created_at) WHERE published_at IS NULL`)를 걸고 발행 완료 후 일정 기간이 지난 데이터는 주기적으로 파티션 드롭/삭제하십시오.

### 구획 8 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **트랜잭션 물리 제어와 CLS 전파** | `pool.connect()`로 단일 `PoolClient`를 대여해 `BEGIN -> 작업 -> COMMIT/ROLLBACK` 수행 후 `finally`에서 반납하며 `AsyncLocalStorage`로 커넥션 암묵 전파 | `pool.query('BEGIN')` 연속 호출 시 서로 다른 커넥션에 분배되어 원자성 붕괴, `client.release()` 누락 시 풀 고갈, 중첩 `connect()` 시 Pool Starvation Deadlock | 단일 `TransactionManager` 래퍼로만 `connect`/`release` 통제, 진입 시 기존 `ALS` 스토어 존재 여부 확인으로 기존 트랜잭션 합류(에러 후 부분 복구는 `SAVEPOINT`) |
| **트랜잭션 내 외부 I/O 배제** | 로컬 DB 상태 변경을 최소 원자 단위로 커밋해 커넥션과 Row Lock 체류 시간을 수 ms로 제한하고 외부 네트워크 호출은 트랜잭션 밖으로 분리 | 트랜잭션 내부에서 PG 승인 등 수 초짜리 HTTP 호출을 `await`하면 외부 지연 동안 DB 커넥션 풀과 Row Lock이 고갈되어 조회 API까지 전사 연쇄 마비 | `PENDING` 선점 커밋(짧은 TX 1) -> 트랜잭션 밖 외부 API 호출 -> `PAID`\|`FAILED` 확정 커밋(짧은 TX 2) 3단계 분리 및 미결 `PENDING` 대사(Reconciliation) 배치 운영 |
| **멱등성과 원자적 상태 전이** | `(user_id, key)` 복합 `UNIQUE` + `INSERT ... ON CONFLICT DO NOTHING` 선점과 조건부 `UPDATE ... WHERE status = 'PENDING' RETURNING` 결합 | `SELECT` 후 `if` 검사 뒤 `UPDATE`하는 Check-Then-Act 구조는 더블 클릭·네트워크 재시도 Race Condition에서 이중 결제 유발, 전역 단일 `key` 유니크는 타 사용자 충돌·정보 노출 | 요청 본문 `request_hash` 대조로 키 오용 차단, 완료 응답 스냅샷 반환 및 만료 TTL 정리, 잔액·재고 차감은 단일 조건부 `UPDATE`의 `rowCount === 1` 검증으로 처리 |
| **Dual Write와 Transactional Outbox** | 비즈니스 테이블과 `outbox_events`를 동일 로컬 DB 트랜잭션으로 커밋하고, 별도 릴레이 워커(`FOR UPDATE SKIP LOCKED` + `claimed_until` 임대) 또는 CDC로 브로커 발행 | DB 커밋 후 Kafka 발행 중 장애 시 이벤트 영구 유실, 순서 반전 시 유령 이벤트 발행; 릴레이 중 커밋 전 단절 시 중복 발행(At-Least-Once) | 임대 선점 TX -> 트랜잭션 밖 브로커 발행 -> 마킹 TX의 3단계 분리, 컨슈머 측 `eventId` 멱등성 선점으로 논리적 Exactly-Once 달성, 미발행 부분 인덱스 유지 |

> **면접 꼬리질문 1문장 방어선**
> - **Q. 외부 결제 승인 API 호출을 DB 트랜잭션 안에 두면 왜 결제와 무관한 상품 조회 API까지 함께 마비되나요?**
>   **A.** 응답이 느린 외부 네트워크를 기다리는 수 초 동안 제한된 DB 커넥션 풀의 커넥션과 Row Lock이 반납되지 않고 점유되어, 결제 트래픽만으로도 풀이 고갈되면서 조회 API까지 `ConnectionAcquireTimeout`에 빠지기 때문입니다.
> - **Q. 동시 더블 클릭이나 웹훅 재전송 환경에서 `SELECT` 선조회 검증이 아닌 DB 수준 멱등성 방어가 필수인 이유는 무엇인가요?**
>   **A.** `SELECT` 후 `UPDATE`하는 Check-Then-Act 패턴은 두 요청이 동시에 조건을 통과하는 Race Condition을 막지 못하므로, `(user_id, key)` 복합 `UNIQUE` `ON CONFLICT` 선점과 `WHERE status = 'PENDING'` 조건부 원자 업데이트를 결합해야 합니다.
> - **Q. Transactional Outbox 패턴이 이벤트 유실을 막아주는데도 컨슈머 측에 `eventId` 멱등성 구현이 반드시 필요한 이유는 무엇인가요?**
>   **A.** 릴레이 워커가 메시지 브로커로 발행을 성공한 직후 DB에 `published_at`을 마킹하기 전에 장애가 나면 다음 주기에 같은 이벤트를 재발행하는 At-Least-Once 모델이므로, 컨슈머가 중복 이벤트를 안전하게 흡수해야 논리적 Exactly-Once가 완성되기 때문입니다.

---

# Part 3. 전 계층 예외 처리, 결정론적 테스트와 무중단 종료·복원력

## 구획 9. 전 계층 예외 처리 파이프라인과 어댑터 경계 방어 (`9.0 → 9.4`)

Chapter 4부터 7까지 정상 요청이 검증·인증·읽기·쓰기 계층을 통과하는 길을 닦았다면, 이제 그 모든 구간에서 언제든 터져 나올 수 있는 **실패(Error)의 수습 경로**를 설계할 차례입니다.

백엔드 무경험자는 에러가 나면 무조건 `try / catch`로 감싸 콘솔에 찍고 서버가 죽지 않게 버티는 것이 좋은 코드라고 생각합니다. 하지만 잘못 설계된 에러 처리는 두 가지 정반대의 재앙을 부릅니다. 죽어야 할 치명적 버그 상태에서 프로세스를 억지로 살려 두어 다른 고객의 결제 데이터를 오염시키거나, 반대로 사소한 URL 인코딩 에러 하나 때문에 브라우저 화면에 원인 불명의 CORS 장애를 띄우고 내부 DB 테이블 구조를 해커에게 고스란히 노출합니다. Chapter 8에서는 에러의 성격을 엄격히 분류하는 것부터 NestJS 전역 `ExceptionFilter`, 그리고 프레임워크 바깥(HTTP 어댑터 전처리 단계)의 사각지대 방어까지 빈틈없이 구축합니다.

---

<a id="operational-vs-programmer-errors-fail-fast"></a>
### `9.0` HTTP 상태 코드 설계, Operational vs Programmer Error와 Fail-Fast

**백엔드 기초 — HTTP 상태 코드(`4xx` vs `5xx`)의 책임 경계:**
백엔드 서버가 에러 응답을 내려줄 때 붙이는 세 자리 숫자(HTTP Status Code)는 단순한 장식이 아니라, **클라이언트(프론트엔드 앱, 외부 파트너 웹훅 발신기, API 게이트웨이)에게 다음 행동을 지시하는 기계 간 프로토콜 약속**입니다.

* **`4xx` (Client Error — 요청자 책임):** 서버는 멀쩡하지만 클라이언트가 잘못된 요청을 보낸 경우입니다. 예를 들어 필수 입력값 누락(`400 Bad Request`), 로그인 토큰 없음/만료(`401 Unauthorized`), 관리자 권한 부족(`403 Forbidden`), 존재하지 않는 주문 조회(`404 Not Found`), 이미 취소된 주문의 중복 취소(`409 Conflict`)가 여기에 속합니다. 클라이언트는 요청 내용을 고치기 전에는 똑같은 요청을 재시도해 봤자 결과는 항상 실패합니다.
* **`5xx` (Server Error — 서버·인프라 책임):** 클라이언트는 정상 규격으로 요청했으나 서버 내부 버그, DB 다운(`500 Internal Server Error`), 외부 결제사 응답 불능(`502 Bad Gateway` / `504 Gateway Timeout`), 서버 점검·종료 중(`503 Service Unavailable`)으로 실패한 경우입니다. 구획 5.4에서 구성한 RED 메트릭의 실패율(**Errors**) 알람은 `4xx`가 아니라 오직 이 **`5xx` 급증**을 기준으로 울려야 합니다.

런타임에 발생하는 모든 `Error` 객체를 똑같이 취급해서는 안 됩니다. 사용자가 비밀번호를 틀린 상황과 개발자의 코딩 실수로 `undefined` 객체의 프로퍼티를 읽어 `TypeError`가 터진 상황은 물리적 위험도가 완전히 다릅니다. Node.js는 단일 프로세스 메모리(V8 힙과 싱글턴 상태)를 모든 요청이 공유하기 때문에, 이 둘을 구분하지 않고 무조건 프로세스를 살려 두면 복구 불가능한 연쇄 데이터 파손으로 이어집니다.

프로덕션 백엔드에서는 모든 에러를 **운영 에러(Operational Error)**와 **프로그래머 에러(Programmer Error)** 두 범주로 엄격히 분리합니다.

| 구분 | Operational Error (예측 가능한 운영 실패) | Programmer Error (코드 버그 / 미지의 오염) |
| :--- | :--- | :--- |
| **발생 원인** | 잘못된 사용자 입력, 중복 키 충돌, 외부 API 타임아웃, 네트워크 일시 단절 등 정상 코드에서도 발생할 수 있는 외부·런타임 조건 | `null`/`undefined` 참조(`TypeError`), 배열 범위/타입 착오, 처리 누락된 예외(`uncaughtException`), 메모리 고갈 등 명백한 코드 결함 |
| **프로세스 메모리 상태** | **안전함 (Clean).** 예상된 분기에서 던져진 예외이므로 싱글턴 객체나 커넥션 풀 상태는 온전함 | **신뢰 불가 (Corrupted).** 작업 도중 비정상 중단되어 열려 있던 인메모리 상태, 싱글턴 캐시, 서드파티 클라이언트 상태 머신이 반쯤 깨진 채 남을 수 있음 |
| **대응 원칙** | 중앙 에러 필터에서 구조화 로깅 후 적절한 `4xx`/`5xx` HTTP 응답을 반환하고 **프로세스는 계속 정상 유지** | 에러 로그를 동기적으로 즉시 기록한 뒤 **`process.exit(1)`로 Fail-Fast(즉각 종료)**하고, 오케스트레이터(Kubernetes/PM2)가 깨끗한 새 프로세스를 띄우도록 위임 |

이를 코드로 강제하기 위해 프로젝트 공통 베이스 에러 클래스인 **`AppError`**에 `isOperational: boolean` 표식을 내장하고, 프로세스 레벨의 미처리 거부(`unhandledRejection`)와 미포착 예외(`uncaughtException`)를 단일 종료 파이프라인으로 통합합니다.

```typescript
// common/errors/app.error.ts
export class AppError extends Error {
  constructor(
    public readonly statusCode: number,
    public readonly errorCode: string,
    message: string,
    public readonly isOperational: boolean = true,
  ) {
    super(message);
    this.name = new.target.name;
    // TypeScript에서 내장 Error 상속 시 instanceof 검사가 깨지지 않도록 프로토타입 체인 복원
    Object.setPrototypeOf(this, new.target.prototype);
    Error.captureStackTrace?.(this, this.constructor);
  }
}

// 도메인/애플리케이션 계층에서 사용하는 명시적 운영 에러 파생 예시
export class OrderNotPayableError extends AppError {
  constructor(orderId: string) {
    super(409, 'ORDER_NOT_PAYABLE', `Order ${orderId} cannot transition to PAID`, true);
  }
}
```

NestJS 부트스트랩(`main.ts`) 최상단에는 라우트 파이프라인 바깥(예: 잘못 짜인 백그라운드 타이머나 `await`를 빼먹은 부유 Promise)에서 터지는 비정상 에러를 잡아 Fail-Fast를 수행하는 프로세스 가드를 등록합니다.

```typescript
// common/errors/process-crash-guard.ts
import { StructuredJsonLogger } from '../observability/structured-logger.service.js';
import { AppError } from './app.error.js';

export function registerProcessCrashGuards(logger: StructuredJsonLogger): void {
  // 처리되지 않은 Promise 거부를 uncaughtException으로 재던짐하여 단일 판단 경로로 일원화
  process.on('unhandledRejection', (reason: unknown) => {
    throw reason instanceof Error ? reason : new Error(String(reason));
  });

  process.on('uncaughtException', (err: Error) => {
    const isOperational = err instanceof AppError && err.isOperational;

    // stdout 동기 쓰기 기반 치명적 에러 기록
    logger.log('error', 'fatal_uncaught_exception', {
      errorName: err.name,
      message: err.message,
      stack: err.stack,
      isOperational,
    });

    // 신뢰할 수 없는 Programmer Error는 오염된 프로세스를 살려두지 않고 즉시 종료(Fail-Fast)
    // 이후 Kubernetes restartPolicy: Always 또는 PM2가 깨끗한 초기 메모리의 새 프로세스를 기동함
    if (!isOperational) {
      process.exit(1);
    }
  });
}
```

* **`uncaughtException`에서 `process.exit(1)` 없이 버티기가 부르는 좀비·정합성 대참사:** 입문자들이 *"서버가 절대 죽으면 안 된다"*며 `process.on('uncaughtException', (err) => console.error(err))`만 걸어두고 프로세스를 계속 돌리면, 예외 발생 직전에 대여했던 DB 커넥션(`PoolClient`)이나 내부 뮤텍스 락이 반납되지 않은 채 영구 누수됩니다. 그렇게 좀비처럼 오염된 프로세스가 몇 시간 더 살아남아 후속 요청을 처리하다가 엉뚱한 계좌 데이터 정합성까지 망가뜨린 뒤에야 전체가 멈춥니다.
* **즉시 종료 vs 진행 중 요청 보호의 트레이드오프:** 프로세스 상태가 오염된 `uncaughtException` 상황에서 긴 드레이닝을 시도하다가 데드락에 걸릴 위험이 있으므로, 동기 로깅(또는 극히 짧은 수 초 타임아웃 내 강제 종료) 후 즉시 `process.exit(1)`로 죽고 다중 컨테이너 레플리카(최소 2개 이상의 Pod) 환경에서 다른 정상 Pod가 트래픽을 받아내도록 구성하는 것이 현대 클라우드 네이티브의 표준입니다.

> **실전 치트시트 (9.0절)**
> * **기술 인터뷰:** "Node.js 백엔드에서 Operational Error와 Programmer Error를 어떻게 구분하고 각각 어떻게 처리해야 하나요?" → 네트워크 타임아웃이나 잘못된 입력처럼 예측 가능한 Operational Error는 `isOperational: true` 플래그를 가진 커스텀 에러로 분류해 로깅 후 안전하게 응답합니다. 반면 `TypeError`나 `uncaughtException` 같은 Programmer Error는 단일 프로세스 내 공유 메모리나 커넥션 상태가 오염되었을 가능성이 높으므로, `unhandledRejection`을 통합해 로그를 남긴 즉시 Fail-Fast(`process.exit(1)`)로 종료하고 컨테이너 오케스트레이터가 깨끗한 프로세스를 재시작하도록 위임해야 합니다.
> * **라이브 코딩:** 커스텀 에러 클래스를 `extends Error`로 작성할 때 생성자 안에 `Object.setPrototypeOf(this, new.target.prototype)` 한 줄을 넣는 디테일을 보여주면 TypeScript 트랜스파일 타깃 이해도를 높게 평가받습니다.
> * **실무 운영:** ESLint의 `@typescript-eslint/no-floating-promises` 규칙을 에러 레벨로 강제하여 개발자가 실수로 `await`를 빼먹어 `unhandledRejection`으로 프로세스가 재시작되는 인적 오류를 빌드 타임에 차단하십시오.

---

<a id="nestjs-exception-filter-and-masking"></a>
### `9.2` NestJS 전역 `ExceptionFilter`와 프로덕션 에러 정보 마스킹

8.1절에서 정의한 `AppError`나 NestJS의 `HttpException`, 혹은 하위 DB 드라이버(`pg`)가 던진 원시 SQL 예외가 컨트롤러·서비스 어디서 발생하든, 각 컨트롤러마다 `try / catch`를 복사해 응답 JSON을 만들면 코드가 지저분해지고 포맷이 제각각으로 깨집니다. 모든 에러를 최하단 단 한 곳에서 포착해 정규화하고, 특히 **해커에게 서버 내부 정보를 흘리지 않도록 마스킹(Masking)**하는 중앙 집중식 계층이 바로 NestJS의 전역 **`ExceptionFilter`**입니다.

중앙 에러 처리 계층은 세 가지 핵심 책임을 전담합니다.

1. **비즈니스 계층의 응답 포맷팅 해방:** 서비스와 레포지토리는 HTTP 응답 객체(`res`)를 건드리지 않고 오직 `throw new OrderNotPayableError(id)`처럼 의미 있는 예외만 던집니다. (참고로 순수 Express v4에서는 `async` 라우트 핸들러가 거부된 Promise를 자동으로 `next(err)`에 넘기지 못해 별도 래퍼나 Express v5가 필수였으나, NestJS는 컨트롤러 실행기를 자체적으로 `try / catch` 래핑하여 모든 비동기 예외를 `ExceptionFilter`로 안전하게 포집해 줍니다.)
2. **내부 상세 로그와 외부 마스킹 응답의 철저한 이원화:**
   운영 환경(`NODE_ENV === 'production'`)에서 미분류 에러(`isOperational === false` 또는 원시 DB 에러)가 발생했을 때 클라이언트에 내려가는 HTTP 응답 본문에는 **스택 트레이스(내부 디렉터리 구조와 라이브러리 버전 노출), 원본 SQL 에러 메시지(`duplicate key value violates unique constraint "users_email_key"` 등 테이블·컬럼 스키마 노출)를 완전히 제거**해야 합니다.
3. **`requestId` 기반 고객 문의·운영 로그 대조 고리:**
   클라이언트에는 안전한 일반 코드(`"INTERNAL_SERVER_ERROR"`)와 구획 5.3에서 발급한 **`requestId`(`traceId`)만 반환**하고, 원본 스택과 SQL 에러 전문은 서버 내부의 `StructuredJsonLogger`에만 동일 `requestId`와 함께 기록합니다. 고객이나 프론트엔드 개발자가 *"결제 중 에러 코드 `req-8f2a...`가 떴습니다"*라고 전달하면 운영자는 로그 시스템에서 1초 만에 전체 원인을 조회할 수 있습니다.

```typescript
// common/errors/global-exception.filter.ts
import {
  ArgumentsHost,
  Catch,
  ExceptionFilter,
  HttpException,
  HttpStatus,
} from '@nestjs/common';
import type { Request, Response } from 'express';
import { AppError } from './app.error.js';
import { RequestContextService } from '../cls/request-context.js';
import { StructuredJsonLogger } from '../observability/structured-logger.service.js';

@Catch() // 인자를 비워 두면 HttpException뿐 아니라 DB 에러, TypeError 등 모든 예외를 포착
export class GlobalAllExceptionsFilter implements ExceptionFilter {
  private readonly isProd = process.env.NODE_ENV === 'production';

  constructor(
    private readonly ctxService: RequestContextService,
    private readonly logger: StructuredJsonLogger,
  ) {}

  catch(exception: unknown, host: ArgumentsHost): void {
    const http = host.switchToHttp();
    const req = http.getRequest<Request>();
    const res = http.getResponse<Response>();

    // 이미 스트리밍 도중 헤더가 나갔다면(Ch 2.2) 중복 응답 쓰기로 인한 크래시 방지
    if (res.headersSent) {
      return;
    }

    const requestId = this.ctxService.getRequestId();
    const normalized = this.classifyException(exception);

    // 1) 서버 내부 구조화 로그에는 디버깅을 위해 원본 에러 메시지와 스택 전문을 빠짐없이 기록
    this.logger.log(normalized.statusCode >= 500 ? 'error' : 'warn', 'request_exception_caught', {
      path: req.originalUrl,
      method: req.method,
      statusCode: normalized.statusCode,
      errorCode: normalized.publicCode,
      isOperational: normalized.isOperational,
      rawMessage: exception instanceof Error ? exception.message : String(exception),
      stack: exception instanceof Error ? exception.stack : undefined,
    });

    // 2) 외부 클라이언트 응답에는 비운영(500) 에러의 내부 원인/스택/SQL 정보를 철저히 마스킹
    res.status(normalized.statusCode).json({
      code: normalized.publicCode,
      message: normalized.publicMessage,
      requestId,
      // 개발/테스트 환경에서만 빠른 디버깅을 위해 스택 노출 허용
      ...(!this.isProd && exception instanceof Error ? { debugStack: exception.stack } : {}),
    });
  }

  private classifyException(exception: unknown): {
    statusCode: number;
    publicCode: string;
    publicMessage: string;
    isOperational: boolean;
  } {
    // 우리가 명시적으로 정의한 도메인/운영 AppError
    if (exception instanceof AppError && exception.isOperational) {
      return {
        statusCode: exception.statusCode,
        publicCode: exception.errorCode,
        publicMessage: exception.message,
        isOperational: true,
      };
    }

    // NestJS 내장 파이프/가드 예외 (ValidationPipe 400, JwtAuthGuard 401 등)
    if (exception instanceof HttpException) {
      const status = exception.getStatus();
      const body = exception.getResponse();
      const msg =
        typeof body === 'object' && body !== null && 'message' in body
          ? String((body as { message: unknown }).message)
          : exception.message;

      return {
        statusCode: status,
        publicCode: status < 500 ? `HTTP_${status}` : 'INTERNAL_SERVER_ERROR',
        publicMessage: status < 500 ? msg : 'An unexpected server error occurred.',
        isOperational: status < 500,
      };
    }

    // 원시 DB 드라이버 에러(pg DatabaseError), TypeError 등 미분류 내부 오류 -> 철저히 은닉!
    return {
      statusCode: HttpStatus.INTERNAL_SERVER_ERROR,
      publicCode: 'INTERNAL_SERVER_ERROR',
      publicMessage: 'An unexpected server error occurred.',
      isOperational: false,
    };
  }
}
```

* **DB 제약조건 에러 무방비 노출로 인한 공격 표면 제공:** 중앙 마스킹 필터가 없거나 모든 `err.message`를 그대로 클라이언트에 내려주면, 공격자가 고의로 깨진 값을 넣어 반환된 `Key (ssn_hash)=(...) already exists in table "tb_vip_members"` 메시지와 파일 경로(`/app/node_modules/pg-protocol/...`)만 보고도 내부 테이블·컬럼 설계와 사용 중인 오픈소스 버전을 역추적해 맞춤형 공격을 감행할 수 있습니다.
* **프론트엔드 디버깅 편의성과 운영 보안의 트레이드오프:** 모든 에러를 뭉뚱그려 `500`으로 가리면 보안은 완벽하지만 프론트엔드 연동 개발 속도가 느려집니다. 따라서 `ValidationPipe` 입력 오류나 명확한 비즈니스 거절(`AppError`, `isOperational: true`)은 구체적인 영문 에러 코드(`ORDER_NOT_PAYABLE`)를 내려 클라이언트가 분기 처리하게 해 주고, `5xx` 계열 미분류 오류만 마스킹하되 `requestId`를 항상 동봉해 운영 추적성을 확보합니다.

> **실전 치트시트 (9.6절)**
> * **기술 인터뷰:** "프로덕션 API 서버의 중앙 에러 처리 계층을 어떻게 설계하며, 보안상 주의할 점은 무엇인가요?" → 비즈니스 계층에서는 도메인 예외만 `throw`하고 최하단 전역 `ExceptionFilter`(또는 중앙 에러 미들웨어) 한 곳에서 HTTP 상태 코드 매핑과 구조화 로깅을 수행합니다. 특히 프로덕션 응답에서는 공격자에게 스키마와 서버 구조를 노출하는 스택 트레이스, 원본 SQL 오류, 파일 경로를 완전히 제거하고 일반화된 에러 코드와 추적용 `requestId`만 반환해야 합니다.
> * **라이브 코딩:** `main.ts`에서 `new GlobalAllExceptionsFilter(...)`를 직접 생성해 넣기보다 모듈 `providers`에 `{ provide: APP_FILTER, useClass: GlobalAllExceptionsFilter }`로 등록하면 로거와 `RequestContextService`까지 깔끔하게 DI 주입받을 수 있습니다.
> * **실무 운영:** `ValidationPipe` 설정 시 프로덕션 환경에서는 `disableErrorMessages`까지는 켜지 않더라도 입력된 원본 민감 객체(`target`, `value`)가 에러 응답에 반사되어 내려가지 않도록 `validationError: { target: false, value: false }` 옵션을 명시하십시오.

---

<a id="cors-and-router-precheck-400-414-bypass"></a>
### `9.4` 브라우저 CORS 원리와 라우터 전처리(`400`/`414`) 수명주기 우회 방어

**백엔드 기초 — 브라우저 동일 출처 정책(SOP)과 CORS 동작 메커니즘:**
백엔드 입문자가 프론트엔드(React/Next.js)와 처음 API를 연동할 때 십중팔구 마주치는 빨간 글씨가 바로 **`CORS policy: No 'Access-Control-Allow-Origin' header is present`** 에러입니다. 이 현상을 정확히 이해하려면 두 가지 핵심 사실을 알아야 합니다.

1. **CORS는 서버가 막는 것이 아니라 '브라우저'가 응답을 가로채 가리는 보안 정책이다:**
   웹 화면의 주소(출처, Origin = `프로토콜 + 도메인 + 포트`, 예: `[https://shop.example.com](https://shop.example.com)`)와 호출하는 백엔드 API 주소(`[https://api.example.com](https://api.example.com)`)가 다를 때, 브라우저는 악성 사이트가 사용자 몰래 타 도메인 API 응답을 읽지 못하도록 **동일 출처 정책(SOP, Same-Origin Policy)**을 적용합니다.
   * 브라우저가 `POST [https://api.example.com/orders](https://api.example.com/orders)` 전에 먼저 `OPTIONS` 메서드로 *"나 `shop.example.com`인데 요청 보내도 돼?"*라고 사전 확인 요청(**Preflight**)을 보내거나 본 요청을 보냅니다.
   * 이때 백엔드 서버가 내려준 HTTP 응답 헤더에 **`Access-Control-Allow-Origin: [https://shop.example.com](https://shop.example.com)`이 포함되어 있지 않으면, 서버가 실제로 응답을 보냈더라도 브라우저가 중간에서 응답 본문과 진짜 HTTP 상태 코드(`400`, `414`, `500`)를 압수해 가려버리고 프론트엔드 JS 코드에는 오직 `TypeError: Failed to fetch`(네트워크 CORS 실패)만 던집니다**.

8.2절에서 NestJS 전역 `ExceptionFilter`와 `app.enableCors()`를 완벽하게 설정해 두었는데도, 운영 중 프론트엔드에서 *"간헐적으로 검색 API에서 상태 코드도 없는 정체불명의 CORS 네트워크 에러가 터지는데, 백엔드 에러 로그와 APM에는 그 시각에 요청 흔적조차 하나도 안 남아 있습니다!"*라는 미스터리한 장애 보고가 올라옵니다. 그 범인은 바로 **라우터 전처리(Pre-routing) 에러의 요청 수명주기 우회 현상**입니다.

고성능 웹 프레임워크(특히 `@nestjs/platform-fastify`의 Fastify 엔진이나 커스텀 기수 트리 라우터)가 요청을 처리하는 가장 밑바닥 순서를 현미경으로 들여다보겠습니다.

1. **정상 요청의 순서:** 소켓 수신 → 기수 트리(Radix Tree) 라우터가 URL 경로 매칭 성공 → 무거운 `Request`/`Reply` 컨텍스트 할당 → **`onRequest` 훅(여기서 CORS 헤더 부착 및 진입 로깅 실행!)** → NestJS Guard/Pipe/Controller → `onResponse` 완료 로깅.
2. **라우터 전처리 거부의 수명주기 우회(Short-circuit) 함정:**
   만약 사용자가 검색어나 경로 파라미터에 깨진 퍼센트 인코딩 문자열(예: 불완전한 UTF-8 바이트인 `%E0%A4%A`)을 넣거나, 라우터 허용 길이(`maxParamLength` / URI 한도)를 초과한 아주 긴 URL을 보내면 어떻게 될까요?
   라우터가 경로 탐색 도중 즉시 **`400 Bad Request`(Bad URL) 또는 `414 URI Too Long`** 에러를 판정합니다. 이때 프레임워크 기본 설정이나 잘못 짜인 프록시 어댑터가 아직 라우트 매칭 전이라는 이유로 **원시 Node.js 소켓(`rawRes.writeHead(400); rawRes.end()`)에서 곧바로 응답을 닫아버리면**, 뒤따르는 `onRequest` 훅(CORS 헤더 주입), NestJS `ExceptionFilter`(모니터링/포맷팅), 요청 완료 로깅이 **통째로 건너뛰어집니다(Bypass)**!

그 결과 두 가지 현상이 동시에 터집니다:
* 서버는 분명 `400 Bad Request`를 보냈지만 응답에 **`Access-Control-Allow-Origin` 헤더가 빠져 있으므로 브라우저는 이를 CORS 장애로 위장(Error Masking)**시켜 개발자가 URL 인코딩 문제임을 절대 알 수 없게 만듭니다.
* 서버의 액세스 로그와 에러 수집기에도 기록이 **0건**이라 유령 장애가 됩니다.

이를 완벽히 방어하려면 라우트 매칭 이전에 거부된 전처리 에러(`400`/`414`)나 `404` 폴백 역시 원시 소켓에서 바로 끊지 말고, **서버 부트스트랩 완료 시점(`preReady`)에 루트 공통 훅(CORS 헤더·로깅)과 중앙 에러 핸들러를 바인딩해 둔 폴백 요청 컨텍스트를 태워 정식 에러 파이프라인에 합류**시켜야 합니다. (단, 앞선 `onRequest` 차단/레이트리밋 훅이 이미 `401`/`429` 응답을 끝낸 경우 에러 핸들러가 응답을 두 번 보내 `ERR_HTTP_HEADERS_SENT` 크래시가 나지 않도록 조기 반환 조건을 반드시 함께 둡니다.)

아래는 Fastify/Express 어댑터 경계나 커스텀 HTTP 게이트웨이 계층에서 전처리 에러 우회를 차단하는 방어 파이프라인 구현입니다.

```typescript
// common/http/prerouting-fallback-pipeline.ts
import type { IncomingMessage, ServerResponse } from 'node:http';
import crypto from 'node:crypto';
import { StructuredJsonLogger } from '../observability/structured-logger.service.js';

export interface PreRoutingError extends Error {
  statusCode: number; // 예: 400 (Malformed URI % encoding) 또는 414 (URI Too Long)
  code: string;
}

export type RootOnRequestHook = (
  req: IncomingMessage,
  res: ServerResponse,
) => Promise<void> | void;

/**
 * 라우터 매칭 이전 단계(URL 디코딩 실패, 파라미터 길이 초과)에서 거부된 요청도
 * 원시 res.writeHead로 즉시 끊지 않고 공통 훅(CORS 헤더 주입)과 로깅, 중앙 에러 포맷을 거치게 강제한다.
 */
export async function handlePreRoutingErrorSafely(
  rawReq: IncomingMessage,
  rawRes: ServerResponse,
  routingErr: PreRoutingError,
  options: {
    allowedOrigins: Set<string>;
    rootOnRequestHooks: RootOnRequestHook[];
    logger: StructuredJsonLogger;
  },
): Promise<void> {
  const requestId =
    (typeof rawReq.headers['x-request-id'] === 'string' && rawReq.headers['x-request-id']) ||
    crypto.randomUUID();

  rawRes.setHeader('x-request-id', requestId);

  // 1) 폴백 CORS 헤더 보장: 400/414 에러 응답이 브라우저에서 가짜 CORS 에러로 둔갑(Masking)되는 현상 차단
  const origin = rawReq.headers.origin;
  if (origin && options.allowedOrigins.has(origin)) {
    rawRes.setHeader('Access-Control-Allow-Origin', origin);
    rawRes.setHeader('Access-Control-Allow-Credentials', 'true');
    rawRes.setHeader('Vary', 'Origin');
  }

  options.logger.log('warn', 'prerouting_request_received', {
    requestId,
    method: rawReq.method,
    rawUrl: rawReq.url?.slice(0, 256), // 414 초장문 URL로 인한 로그 폭탄 방지용 절단
  });

  try {
    // 2) 루트 onRequest 공통 훅(레이트리밋, 보안 헤더 등) 순차 실행
    for (const hook of options.rootOnRequestHooks) {
      await hook(rawReq, rawRes);
      // 중요 방어선: 훅이 이미 401/429 등으로 응답 전송을 마쳤다면 중복 전송 즉시 중단 (ERR_HTTP_HEADERS_SENT 방지)
      if (rawRes.headersSent || rawRes.writableEnded) {
        return;
      }
    }

    // 3) 중앙 에러 응답 규격(Ch 8.2와 동일 스키마)으로 정규화하여 반환
    const status = routingErr.statusCode || 400;
    rawRes.statusCode = status;
    rawRes.setHeader('content-type', 'application/json; charset=utf-8');
    rawRes.end(
      JSON.stringify({
        code: routingErr.code || 'BAD_REQUEST_URI',
        message: status === 414 ? 'Request URI exceeds maximum length.' : 'Malformed URL encoding.',
        requestId,
      }),
    );
  } catch (hookErr) {
    if (!rawRes.headersSent) {
      rawRes.statusCode = 500;
      rawRes.setHeader('content-type', 'application/json; charset=utf-8');
      rawRes.end(JSON.stringify({ code: 'INTERNAL_SERVER_ERROR', requestId }));
    }
  } finally {
    options.logger.log('warn', 'prerouting_request_completed', {
      requestId,
      statusCode: rawRes.statusCode,
    });
  }
}
```

* **앞단 리버스 프록시(Nginx / AWS ALB / API Gateway)에서의 동일한 CORS 증발 현상:** 이 원리는 Node.js 내부 라우터에만 국한되지 않습니다. 클라이언트가 `5MB`짜리 이미지를 올렸을 때 NestJS 컨테이너에 도착하기도 전에 앞단 Nginx가 `413 Payload Too Large`나 `502 Bad Gateway`를 자체 반환해 버리면, Nginx 기본 에러 페이지에는 CORS 헤더가 없으므로 프론트엔드 개발자는 파일 용량 초과인 줄 모르고 백엔드 CORS 설정만 하루 종일 뒤지게 됩니다. 따라서 애플리케이션의 전처리 폴백 파이프라인은 물론, 앞단 프록시의 `4xx`/`5xx` 에러 응답 블록(`always` 디렉티브 등)에도 허용된 Origin의 CORS 헤더가 유지되도록 설계해야 합니다.
* **폴백 실행 범위의 트레이드오프:** 악의적인 초당 수만 건의 기형 URL 공격(`414`)마다 무거운 DB 조회 훅까지 모두 실행하면 자원 낭비가 될 수 있으므로, 전처리 에러 폴백 컨텍스트에서는 경량 루트 훅(CORS 헤더, IP 레이트리밋, 액세스 로그 절단 기록)과 정식 에러 직렬화만 태우고 무거운 비즈니스 미들웨어는 건너뛰도록 균형을 잡습니다.

> **실전 치트시트 (9.4절)**
> * **기술 인터뷰:** "프론트엔드에서 간헐적으로 CORS 에러가 발생하는데 백엔드 애플리케이션 에러 로그에는 아무 기록도 남지 않는다면 어떤 계층을 의심해야 하나요?" → 라우트 매칭 이전 단계(기수 트리 라우터의 잘못된 `%` URL 디코딩 `400`, 파라미터/URI 길이 초과 `414`, 또는 앞단 리버스 프록시 `413`/`502`)에서 요청이 조기 거부되며 정상 수명주기(`onRequest` CORS 훅, 전역 에러 핸들러, 완료 로깅)를 우회한 상황입니다. 브라우저가 `Access-Control-Allow-Origin` 헤더가 빠진 에러 응답의 상태 코드를 가리고 CORS 실패로 마스킹하기 때문이며, 전처리 에러도 폴백 컨텍스트를 거쳐 루트 훅과 중앙 에러 파이프라인을 타도록 연결해야 합니다.
> * **라이브 코딩:** `@nestjs/platform-fastify`를 사용할 때 `NestFactory.create<NestFastifyApplication>(AppModule, new FastifyAdapter({ maxParamLength: 200 }))`처럼 라우터 한도를 명시하고 `app.enableCors({ origin: [...] })`가 에러 응답에서도 유지되는지 통합 테스트에 비정상 URL(`/%E0%A4%A`) 케이스 한 줄을 추가하면 압도적인 깊이를 보여줄 수 있습니다.
> * **실무 운영:** 커스텀 훅이나 미들웨어 뒤에서 에러 응답을 쓸 때는 언제나 `if (res.headersSent) return;`(Fastify는 `if (reply.sent) return;`) 가드를 먼저 두어 이중 응답 전송으로 인한 프로세스 크래시를 예방하십시오.

### 구획 9 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **에러 분류와 Fail-Fast (`AppError` · 프로세스 가드)** | 예측 가능한 `Operational Error`(`isOperational: true`)는 상태 코드와 함께 응답하고, `TypeError`·미포착 예외 등 `Programmer Error`는 `unhandledRejection`을 `uncaughtException`으로 통합해 동기 로깅 후 `process.exit(1)`로 종료한다. | `uncaughtException`에서 로그만 남기고 프로세스를 유지하면 끊긴 지점의 `PoolClient`·인메모리 락·싱글턴 상태가 오염된 채 후속 요청을 처리해 데이터 정합성이 훼손된다. | `AppError` 생성자에 `Object.setPrototypeOf(this, new.target.prototype)`로 프로토타입 체인을 복원하고, ESLint `no-floating-promises` 규칙으로 부유 Promise를 빌드 타임에 차단한다. |
| **중앙 예외 처리 (`ExceptionFilter` · 마스킹)** | `@Catch()` 전역 `GlobalAllExceptionsFilter`가 모든 예외를 포착해 내부 로그(`StructuredJsonLogger`)에는 원본 메시지·스택을 남기고, 클라이언트 응답에는 `isProd` 기준 비운영 `5xx` 상세와 SQL 오류를 마스킹해 `requestId`만 반환한다. | 원시 DB 드라이버 에러(`duplicate key ... table "tb_vip_members"`)나 스택 트레이스를 그대로 반환하면 내부 스키마·파일 경로·패키지 버전이 외부에 노출된다. | `APP_FILTER` 토큰으로 DI 등록해 로거·`RequestContextService`를 주입받고, `res.headersSent` 가드와 `ValidationPipe`의 `validationError: { target: false, value: false }` 옵션을 함께 적용한다. |
| **SOP/CORS · 라우터 전처리(`400`/`414`) 우회 방어** | 브라우저 SOP 환경에서는 응답에 `Access-Control-Allow-Origin` 헤더가 없으면 브라우저가 실제 HTTP 상태 코드를 가리고 CORS 네트워크 에러(`Failed to fetch`)로 마스킹한다. | 깨진 퍼센트 인코딩(`/%E0%A4%A`)이나 길이 초과(`414`) 요청이 라우트 매칭 전 단계에서 원시 소켓 응답으로 조기 종료되면 `onRequest` CORS 훅과 로깅이 우회되어 원인 불명의 CORS 장애가 발생한다. | 전처리 거부(`400`/`414`)와 앞단 리버스 프록시(`413`/`502`) 에러 응답에도 허용 Origin 기준 CORS 헤더·절단 URL 액세스 로그·중앙 에러 스키마를 적용하고, 훅 내부에서 `headersSent \|\| writableEnded`를 검사한다. |

> **면접 꼬리질문 1문장 방어선**
> - **Q1. `uncaughtException` 발생 시 서버를 살려두지 않고 `process.exit(1)`로 종료하는 이유는 무엇인가요?**
>   단일 프로세스 내 V8 힙과 싱글턴·커넥션 풀 상태를 모든 요청이 공유하므로, 예측 불가능한 코드 결함 뒤 오염된 메모리 상태로 후속 요청을 처리해 데이터 정합성을 망가뜨리기 전에 즉시 종료하고 오케스트레이터가 새 프로세스를 띄우게 하기 위함입니다.
> - **Q2. 프로덕션 `ExceptionFilter`에서 `500` 에러의 상세 원인을 숨기면서도 운영 디버깅을 보장하는 방법은 무엇인가요?**
>   외부 응답에는 일반화된 코드와 `requestId`만 반환하고, 서버 내부 구조화 로그에는 동일한 `requestId` 키로 원본 에러 메시지와 스택 트레이스를 기록해 고객·프론트엔드의 문의 ID만으로 원인을 역추적합니다.
> - **Q3. CORS 설정이 정상인데도 간헐적 CORS 에러가 나고 백엔드 로그가 비어 있다면 어디를 점검해야 하나요?**
>   라우터 매칭 전 단계(`%` 디코딩 실패 `400`, URI 길이 초과 `414`)나 앞단 리버스 프록시(`413`/`502`)가 애플리케이션 `onRequest` CORS 훅과 로깅 파이프라인을 우회해 헤더 없이 조기 응답하고 있는지 점검해야 합니다.

---

## 구획 10. 결정론적 통합 테스트와 외부 의존성 격리 (`9.5 → 9.6`)

지금까지 Chapter 0부터 8까지 구축한 정교한 아키텍처(검증, 인증, 트랜잭션, 멱등성, 에러 마스킹)가 내일 동료가 수정한 코드 한 줄에 망가지지 않으려면 **자동화된 테스트 스위트(Test Suite)**가 뒷받침되어야 합니다. 특히 기업 채용의 **라이브 코딩 및 과제 전형**에서는 기능 구현 못지않게 **"얼마나 흔들리지 않는(Non-flaky) 결정론적 테스트를 작성했는가"**가 당락을 결정합니다.

---

<a id="test-pyramid-and-ephemeral-port-isolation"></a>
### `9.5` 백엔드 테스트 피라미드, 전역 시드 배제와 동적 포트(`listen(0)`) 격리

**백엔드 기초 — 단위(Unit) vs 통합(Integration) vs E2E 테스트와 `supertest`:**
백엔드 테스트는 검증 범위와 실행 속도에 따라 세 층위로 나뉩니다.

* **단위 테스트 (Unit Test):** DB나 HTTP 서버를 띄우지 않고 순수 클래스·함수 하나(예: 구획 7.1의 `Order.cancel()` 도메인 규칙)만 메모리에서 단독 호출해 `1ms` 단위로 검증합니다.
* **컴포넌트 / 통합 테스트 (Component / Integration Test):** 백엔드 실무와 과제 테스트에서 **투자 대비 효과가 가장 높은 핵심 계층**입니다. NestJS의 `@nestjs/testing`(`Test.createTestingModule`)으로 실제 HTTP 파이프라인(`Middleware → Guard → Pipe → Controller → Service → Repository → ExceptionFilter`)과 테스트용 로컬 DB를 띄우고, **`supertest`** 라이브러리로 실제 HTTP 패킷을 쏘아 상태 코드와 DB 반영 결과까지 한 번에 검증합니다.
* **E2E(End-to-End) 테스트:** 프론트엔드, 인증 서버, 외부 스테이징 시스템까지 실제 배포 환경과 동일하게 모두 연결해 핵심 시나리오 소수만 점검합니다.

통합 테스트를 처음 작성하는 개발자들이 가장 많이 저지르는 두 가지 실수는 다음과 같습니다:
1. 테스트 파일 상단 `beforeAll`에서 공용 샘플 데이터(`seed.json`: 유저 1번, 주문 1번)를 한 번에 밀어 넣고 **모든 `it()` 테스트 케이스가 그 레코드를 함께 돌려쓰는 것(Global Test Fixture)**.
2. 테스트 서버를 띄울 때 `await app.listen(3000)`처럼 **고정된 포트 번호를 하드코딩**하는 것.

혼자 테스트 파일 1개를 직렬로 돌릴 때는 초록불이 들어오지만, CI 파이프라인에서 Jest/Vitest가 여러 테스트 워커를 **병렬 실행**하는 순간 이유 없이 성공과 실패를 반복하는 **간헐적 실패(Flaky Test)**와 포트 충돌 에러로 테스트 신뢰도가 붕괴합니다.

완벽하게 격리된(Isolated) 통합 테스트의 2대 철칙입니다.

1. **전역 시드(Global Fixture) 배제와 자급자족 Arrange 원칙:**
   테스트 A가 공용 `order_1`의 상태를 `'CANCELLED'`로 바꿔버리면, `0.01초` 뒤에 같은 `order_1`로 결제 테스트를 수행하려던 테스트 B는 엉뚱하게 깨집니다. 테스트 실행 순서를 바꾸거나 특정 테스트 하나만 필터링(`it.only`)해서 돌릴 때도 깨집니다.
   따라서 **모든 개별 `it()` 테스트는 자신의 `Arrange(준비)` 단계에서 `crypto.randomUUID()` 기반의 고유한 사용자·주문 데이터를 직접 생성하고, `Act(실행)` 후 그 고유 레코드만 정확히 콕 집어 `Assert(검증)`**해야 합니다.
2. **포트 `0` 동적 바인딩(`app.listen(0)`)을 통한 병렬 충돌 원천 제거:**
   네트워크 소켓 프로그래밍에서 포트 번호로 **`0`**을 넘기면(`listen(0)`), OS 커널이 현재 머신에서 아무도 쓰고 있지 않은 비어있는 **임시 포트(Ephemeral Port, 예: `54192`)를 즉시 자동 할당**해 줍니다. 덕분에 8개의 Jest 병렬 워커가 동시에 8개의 NestJS 서버를 띄워도 `EADDRINUSE: address already in use` 에러가 단 한 번도 발생하지 않습니다.

아래는 라이브 코딩과 실무 모두에서 표준 템플릿으로 그대로 쓸 수 있는 NestJS 무결점 통합 테스트 구조입니다.

```typescript
// test/orders-cancel.integration.spec.ts
import { Test, TestingModule } from '@nestjs/testing';
import { INestApplication, ValidationPipe } from '@nestjs/common';
import request from 'supertest';
import crypto from 'node:crypto';
import { AppModule } from '../src/app.module.js';
import { ORDER_REPOSITORY, type OrderRepository } from '../src/orders/domain/order.repository.js';
import { Order } from '../src/orders/domain/order.entity.js';

describe('POST /orders/:id/cancel (Integration)', () => {
  let app: INestApplication;
  let orderRepo: OrderRepository;

  beforeAll(async () => {
    const moduleFixture: TestingModule = await Test.createTestingModule({
      imports: [AppModule],
    }).compile();

    app = moduleFixture.createNestApplication();
    app.useGlobalPipes(
      new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true }),
    );

    // 핵심 1: 고정 포트(3000) 대신 0번 포트로 바인딩해 OS로부터 가용 임시 포트를 동적 할당받음
    await app.listen(0);
    orderRepo = app.get<OrderRepository>(ORDER_REPOSITORY);
  });

  afterAll(async () => {
    // 테스트 종료 시 열린 HTTP 소켓과 DB 커넥션 풀(onModuleDestroy)을 깨끗이 닫아 Jest 미종료(Open Handle) 방지
    await app.close();
  });

  it('결제 완료(PAID) 상태의 주문을 취소하면 200 응답과 함께 DB 상태가 CANCELLED로 전이된다', async () => {
    // [Arrange] 핵심 2: 전역 시드에 기대지 않고 이 테스트 케이스 전용 독립 데이터를 즉석 생성
    const orderId = crypto.randomUUID();
    const userId = crypto.randomUUID();
    await orderRepo.save(new Order(orderId, userId, 25_000, 'PAID'));

    // [Act] 동적 할당된 실제 서버 주소로 HTTP 요청 전송
    const response = await request(app.getHttpServer())
      .post(`/orders/${orderId}/cancel`)
      .expect(200);

    // [Assert] 응답 본문 및 실제 영속 계층 상태 교차 검증
    expect(response.body).toMatchObject({ status: 'CANCELLED' });
    const persisted = await orderRepo.findById(orderId);
    expect(persisted?.currentStatus).toBe('CANCELLED');
  });

  it('이미 배송 시작된(SHIPPED) 주문을 취소하려 하면 409 Conflict를 반환한다', async () => {
    // [Arrange] 위 테스트와 전혀 간섭하지 않는 완전히 별개의 독립 UUID 주문 생성
    const shippedOrderId = crypto.randomUUID();
    await orderRepo.save(new Order(shippedOrderId, crypto.randomUUID(), 15_000, 'SHIPPED'));

    // [Act & Assert]
    const response = await request(app.getHttpServer())
      .post(`/orders/${shippedOrderId}/cancel`)
      .expect(409);

    expect(response.body.code).toBe('HTTP_409');
  });
});
```

* **`--runInBand` 강제에 갇힌 느린 CI 파이프라인:** 전역 시드에 의존해 작성된 프로젝트는 병렬 실행만 켜면 테스트가 무작위로 깨지기 때문에 어쩔 수 없이 단일 프로세스 직렬 실행 옵션(`jest --runInBand`)을 걸어두게 됩니다. 테스트가 500개로 늘어나면 배포 전 CI 대기 시간이 3분에서 30분으로 늘어나 팀 전체의 생산성이 마비됩니다.
* **테스트마다 데이터 생성 시 속도 트레이드오프:** 각 테스트가 필요한 레코드를 직접 `INSERT`하면 전역 시드 한 번 넣을 때보다 DB 쓰기 횟수는 약간 늘어납니다. 하지만 팩토리 헬퍼 함수(`createTestOrder()`)로 꼭 필요한 최소 데이터만 생성하고 Docker 기반 로컬 **Testcontainers**(또는 테스트 워커별 독립 스키마)와 병렬 실행을 결합하면 격리 안전성과 빠른 전체 실행 속도를 모두 확보할 수 있습니다.

> **실전 치트시트 (9.5절)**
> * **기술 인터뷰:** "통합 테스트에서 간헐적으로 깨지는 Flaky Test가 발생하는 주원인과 해결 원칙을 설명하세요." → 여러 테스트가 `beforeAll`의 전역 시드(Global Fixture) 데이터를 공유해 실행 순서나 병렬 실행 시 서로의 상태를 오염시키거나, 고정 포트를 사용해 `EADDRINUSE` 충돌이 나기 때문입니다. 각 테스트가 고유 식별자(UUID)로 자신의 데이터만 직접 생성·검증하도록 격리하고, 서버는 포트 `0`(`listen(0)`)으로 동적 바인딩해야 병렬 실행에서도 100% 결정론적 결과를 보장합니다.
> * **라이브 코딩:** 과제 제출 전 `afterAll(async () => await app.close())`를 반드시 넣어 테스트가 끝났는데 커넥션 풀 때문에 터미널이 멈춰 있는(`Jest did not exit one second after the test run has completed`) 감점 상황을 예방하십시오.
> * **실무 운영:** 테스트 코드의 버그를 쉽게 찾으려면 테스트 본문 안에는 `if`문이나 복잡한 루프를 넣지 말고 `Arrange(준비) → Act(실행) → Assert(검증)` 3단 구획이 한눈에 읽히도록 평탄하게 유지하십시오.

---

<a id="http-interception-nock-and-contract-tests"></a>
### `9.6` 네트워크 계층 HTTP 인터셉션(`nock`)과 Contract 테스트 보완

9.1절처럼 우리 서버와 로컬 DB는 완벽하게 격리해 띄웠더라도, 구획 8.2의 `PaymentOrchestratorService`처럼 **외부 파트너 PG사(`[https://pg.partner.example.com](https://pg.partner.example.com)`)로 나가는 HTTP 호출**이 포함된 API를 통합 테스트할 때 난관에 봉착합니다.
테스트를 돌릴 때마다 실제 외부 PG사 서버를 찌르면 실제 돈이 결제되거나 외부 서버 점검 때문에 우리 CI가 깨지고, 반대로 `jest.spyOn(pgClient, 'charge').mockResolvedValue(...)`처럼 우리 코드의 **메서드를 가짜 함수로 덮어써 버리면 실제 프로덕션에서 돌아가는 직렬화, 인증 헤더 조립, 타임아웃(`AbortSignal`), 재시도 코드 경로는 단 한 줄도 테스트되지 않는 맹점**이 생깁니다.

해답은 서비스 클래스 메서드를 모킹하는 대신, 애플리케이션 코드 가장 바깥 경계인 **Node.js 네트워크 전송 계층(`node:http`/`https` 또는 Undici `MockAgent`)에서 나가는 패킷을 가로채(Intercept) 가짜 외부 응답을 돌려주는 방식**입니다.

1. **블랙박스 검증과 예외 시나리오의 결정론적 재현:**
   `nock`(또는 Undici 내장 `MockAgent`)으로 네트워크 계층만 가로채면, 우리 서버 내부의 컨트롤러 → 서비스 → HTTP 클라이언트의 JSON 직렬화 → 헤더 부착 → 타임아웃/재시도 분기까지 **100% 실제 운영 코드 그대로 실행**됩니다. 게다가 실제 외부 서버로는 재현하기 힘든 **PG사 `503 Service Unavailable` 연속 발생, `5초` 응답 지연 타임아웃, `429 Rate Limit` 응답**을 `1ms` 오차 없이 결정론적으로 테스트할 수 있습니다.
2. **외부 실서버 오발송 차단 안전망:**
   테스트 셋업(`beforeAll`)에서 **`nock.disableNetConnect()`**로 모든 외부 인터넷 연결을 전면 차단하고, 오직 `supertest`가 우리 로컬 테스트 서버로 쏘는 루프백 주소만 **`nock.enableNetConnect('127.0.0.1')`**로 열어 둡니다. 이렇게 하면 개발자가 깜빡하고 인터셉터를 안 걸어둔 외부 알림톡·결제 API가 있더라도 실제 고객에게 문자가 발송되는 대형 사고 대신 즉시 테스트 에러가 발생해 알려줍니다.

```typescript
// test/payments-external-mock.integration.spec.ts
import nock from 'nock';
import request from 'supertest';
import { INestApplication } from '@nestjs/common';

describe('POST /payments — 외부 PG사 연동 장애 복원력 검증', () => {
  let app: INestApplication;

  beforeAll(async () => {
    // 핵심 안전장치: 모든 실제 외부 인터넷 발신 차단 + 로컬 supertest 루프백 연결만 허용
    nock.disableNetConnect();
    nock.enableNetConnect((host) => host.startsWith('127.0.0.1') || host.startsWith('localhost'));

    // (app 초기화 및 await app.listen(0) 생략 — 9.1절과 동일)
  });

  afterEach(() => {
    // 각 테스트에서 등록한 가짜 응답 규칙이 다음 테스트에 남지 않도록 초기화
    nock.cleanAll();
  });

  afterAll(async () => {
    nock.enableNetConnect();
    await app?.close();
  });

  it('외부 PG사가 503 장애를 반환하면 결제 상태를 FAILED로 기록하고 502 Bad Gateway를 내려준다', async () => {
    // [Arrange] 코드 내부 스파이가 아니라 네트워크 계층에서 PG사 응답을 결정론적으로 시뮬레이션
    const pgScope = nock('https://pg.partner.example.com')
      .post('/v1/charges', (body) => body.amount === 30_000)
      .reply(503, { error: 'PG_MAINTENANCE' });

    // [Act]
    const res = await request(app.getHttpServer())
      .post('/payments')
      .send({ orderId: '550e8400-e29b-41d4-a716-446655440000', amount: 30_000 })
      .expect(502);

    // [Assert] 실제로 우리 HTTP 클라이언트가 정확한 URL과 바디로 요청을 보냈는지까지 검증 완료
    expect(pgScope.isDone()).toBe(true);
    expect(res.body.code).toBe('HTTP_502');
  });
});
```

*(참고: 구획 7.2처럼 `node:http`가 아닌 최신 `undici` / 내장 `fetch` 기반 클라이언트를 사용하는 경우, `undici` 패키지가 자체 제공하는 `MockAgent`와 `setGlobalDispatcher(mockAgent)`를 사용하면 `nock`과 완전히 동일한 네트워크 차단(`disableNetConnect()`) 및 상태 코드·지연 인터셉션을 네이티브로 수행할 수 있습니다.)*

* **모킹 스펙 노후화(Schema Drift)로 인한 운영 배포 직후 파싱 크래시:** 네트워크 모킹에도 한 가지 구조적 맹점이 있습니다. 우리가 테스트 코드에 직접 적어 둔 가짜 응답(`{ approved: true }`)은 6개월 전에 작성한 스펙인데, 그사이 실제 외부 PG사(또는 사내 다른 팀의 마이크로서비스)가 응답 필드명을 `{ isApproved: true }`로 바꿔버렸다면 어떻게 될까요? 우리의 단위·통합 테스트 1,000개는 전부 100% 초록불로 통과하지만, 프로덕션에 배포하자마자 모든 결제가 실패하는 사고가 터집니다.
* **계층별 역할 분담 트레이드오프:** 따라서 대다수의 예외 분기(타임아웃, `429`, `500`/`503`, 재시도 로직)는 빠르고 결정론적인 **`nock` / `MockAgent` 통합 테스트**로 촘촘하게 검증하고, 모킹이 놓치는 실제 응답 스키마 불일치는 소비자 주도 계약 테스트(**Contract Testing, 예: Pact** — 제공자 서버와 소비자 서버가 약속된 JSON 스키마 계약을 깨뜨리지 않았는지 CI에서 교차 검증)나 소수의 스테이징 샌드박스 E2E 테스트로 보완하는 이원화 전략이 정석입니다.

> **실전 치트시트 (9.6절)**
> * **기술 인터뷰:** "외부 API에 의존하는 백엔드 로직을 테스트할 때 클래스 메서드 모킹(`jest.spyOn`) 대신 네트워크 인터셉터(`nock` 등)를 쓰는 이유와 그 한계를 보완하는 방법은 무엇인가요?" → 내부 메서드를 스텁으로 대체하면 직렬화, 헤더 조립, 타임아웃, 재시도 같은 실제 HTTP 클라이언트 계층 코드가 검증에서 누락됩니다. 네트워크 계층 인터셉터와 `disableNetConnect()`를 쓰면 실서버 오발송을 막으면서 실제 프로덕션 코드 전체를 블랙박스로 검증하고 타임아웃·`503` 장애를 결정론적으로 재현할 수 있습니다. 단, 하드코딩된 모킹 응답이 실제 외부 API의 스펙 변경과 어긋날 수 있으므로 핵심 연동 규격은 Pact 같은 Contract 테스트나 스테이징 E2E로 보완합니다.
> * **라이브 코딩:** 외부 환율·결제 API 연동 과제를 테스트할 때 정상(`200`) 케이스 1개만 짜지 말고 네트워크 인터셉터로 외부 `503` 에러 및 지연 타임아웃 시 우리 서버가 어떻게 안전하게 실패 처리하는지 테스트 1개를 추가하십시오.
> * **실무 운영:** 테스트 파일마다 `afterEach`에서 `nock.cleanAll()`(또는 `mockAgent.assertNoPendingInterceptors()`)을 호출하지 않으면 앞선 테스트에서 소비되지 않고 남은 인터셉터가 다음 테스트의 네트워크 요청을 엉뚱하게 가로채 디버깅 지옥을 만듭니다.

### 구획 10 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **결정론적 통합 테스트 (자급자족 데이터 · `listen(0)`)** | `@nestjs/testing`과 `supertest`로 실제 HTTP 파이프라인과 테스트 DB를 구동하되, 각 `it()`이 `crypto.randomUUID()`로 고유 데이터를 직접 생성(Arrange)하고 `app.listen(0)`으로 OS 가용 임시 포트를 동적 할당받는다. | `beforeAll` 전역 시드(`seed.json`)를 공유하거나 고정 포트(`3000`)를 하드코딩하면 병렬 워커 실행 시 상태 오염과 `EADDRINUSE` 충돌로 Flaky Test가 발생해 `--runInBand` 직렬 실행에 갇힌다. | 테스트 본문 분기문 없이 `Arrange-Act-Assert` 구조를 유지하고, `afterAll`에서 `await app.close()`를 호출해 열린 HTTP 소켓과 DB 커넥션 풀(Open Handle) 미종료 대기를 방지한다. |
| **네트워크 계층 인터셉션 (`nock` · Contract 보완)** | 서비스 메서드를 `jest.spyOn`으로 대체하는 대신 `nock`(또는 `undici` `MockAgent`)으로 `node:http`/`fetch` 네트워크 경계를 가로채 요청 직렬화·인증 헤더·타임아웃·재시도 경로를 실제 코드 그대로 검증한다. | 실제 외부 API를 호출하면 과금·외부 장애로 CI가 깨지고, 메서드 스텁만 쓰면 직렬화·`503`/타임아웃 분기가 미검증되며, 모킹 응답이 실제 스펙 변경과 어긋나(Schema Drift) 배포 직후 파싱 오류가 난다. | `beforeAll`에서 `nock.disableNetConnect()`와 루프백(`127.0.0.1`/`localhost`) 예외만 허용하고 `afterEach`마다 `nock.cleanAll()`을 실행하며, 스펙 드리프트는 Pact Contract 테스트나 소수의 스테이징 샌드박스 E2E로 보완한다. |

> **면접 꼬리질문 1문장 방어선**
> - **Q1. 통합 테스트에서 `beforeAll` 공용 시드와 고정 포트를 피해야 하는 이유는 무엇인가요?**
>   병렬 테스트 워커가 동일한 시드 레코드를 동시에 수정하거나 같은 포트를 점유하려다 상태 오염과 `EADDRINUSE` 충돌을 일으켜 실행 순서에 따라 결과가 흔들리는 Flaky Test를 만들기 때문입니다.
> - **Q2. 외부 PG사 연동 테스트에서 `jest.spyOn` 대신 `nock`이나 `MockAgent` 같은 네트워크 인터셉터를 쓰는 이유는 무엇인가요?**
>   내부 메서드를 가짜 함수로 덮어쓰면 실제 HTTP 클라이언트의 JSON 직렬화·인증 헤더 조립·타임아웃·재시도 로직이 검증에서 빠지지만, 네트워크 경계 인터셉션과 `disableNetConnect()`를 조합하면 실서버 오발송 없이 전체 전송 경로와 `503`/지연 장애를 결정론적으로 재현할 수 있기 때문입니다.
> - **Q3. 네트워크 모킹 테스트가 모두 통과했는데도 배포 직후 외부 연동이 깨지는 상황은 어떻게 막나요?**
>   하드코딩된 가짜 응답과 실제 외부 API 간의 스키마 드리프트(Schema Drift)를 조기에 잡기 위해 Pact 같은 소비자 주도 계약(Contract) 테스트나 소수의 스테이징 샌드박스 E2E 테스트를 CI에 병행 배치합니다.

---

## 구획 11. 컨테이너 무중단 종료(Graceful Shutdown)와 연결 복원력 (`9.7 → 10.0`)

Chapter 0부터 9까지 우리는 단일 스레드 런타임의 물리적 원리 위에 보안·데이터 정합성·예외 처리·통합 테스트가 완비된 NestJS 백엔드 서버를 완성했습니다. 이제 이 서버가 실제 프로덕션 클라우드(Docker 및 Kubernetes) 위에서 **하루에도 수십 번씩 새 버전으로 교체(배포)되고, 네트워크 순단이나 인프라 페일오버를 겪으면서도 단 1건의 사용자 요청도 떨어뜨리지 않는 생존 기술**로 대장정을 마무리합니다.

로컬 개발 환경에서는 터미널에서 `Ctrl + C`로 서버를 끄면 그만이지만, 초당 수백 건의 결제가 흐르는 운영 환경에서 컨테이너를 잘못 종료하거나 재연결 상태를 허술하게 다루면 **배포할 때마다 `502 Bad Gateway` 에러가 쏟아지고 살아있는 서버가 큐 소비를 영구 중단하는 좀비 장애**가 발생합니다.

---

<a id="container-pid1-signals-and-npm-start"></a>
### `9.7` 컨테이너 격리, 리눅스 PID 1 시그널 전달과 `npm start` 안티패턴

**백엔드 기초 — Docker 컨테이너, PID 1, 그리고 `SIGTERM` vs `SIGKILL`:**
백엔드 서버를 배포할 때 쓰는 **Docker 컨테이너**는 무거운 가상머신(VM)이 아니라, 호스트 리눅스 커널의 네임스페이스(Namespace)와 cgroup(5.1절) 기능을 이용해 파일시스템·네트워크·프로세스 번호 공간을 상자처럼 격리해 놓은 **특수한 리눅스 프로세스 그룹**입니다.

컨테이너가 시작되어 가장 먼저 실행되는 첫 번째 프로세스는 그 컨테이너 내부 세계에서 **프로세스 번호 1번(`PID 1`)**을 부여받습니다. 리눅스 운영체제에서 `PID 1`은 일반 프로세스와 다른 두 가지 막중한 책임을 가집니다:
1. **시그널(Signal) 수신 창구:** 컨테이너 오케스트레이터(Kubernetes, ECS, Docker)가 배포나 스케일 인을 위해 컨테이너를 종료할 때는 전원을 바로 뽑지 않고, 먼저 컨테이너의 **`PID 1` 프로세스에만 `SIGTERM`(종료 요청 시그널, 번호 15)**을 보냅니다. *"앞으로 30초(`terminationGracePeriodSeconds`)의 유예 시간을 줄 테니 하던 작업을 마저 끝내고 스스로 안전하게 종료하라"*는 정중한 통보입니다. 만약 30초가 지나도 프로세스가 살아있으면 그때 커널이 강제 사살 명령인 **`SIGKILL`(번호 9)**을 쏘아 즉사시킵니다.
2. **고아·좀비 프로세스 회수(Reaping):** 구획 3.3에서 배웠듯 내부에서 생성된 자식 프로세스가 종료되었을 때 `PID 1`이 종료 상태를 수거(`wait`)해 주지 않으면 프로세스 테이블에 좀비 프로세스가 누적됩니다.

완벽한 종료 정리 코드를 NestJS 안에 짜 두었음에도 불구하고, 운영 환경에서 롤링 배포를 할 때마다 **모든 Pod가 즉시 꺼지지 않고 매번 정확히 30초씩 버티다가 강제 종료(`SIGKILL`)당하며 진행 중이던 요청들이 `502 Bad Gateway`로 찢어지는 현상**이 빈번하게 일어납니다. 그 범인은 TypeScript 코드가 아니라 `Dockerfile` 마지막 줄에 무심코 적어 넣은 **`CMD ["npm", "start"]`** 한 줄입니다.

컨테이너 실행 명령어 작성 방식에 따라 리눅스 프로세스 트리와 시그널 전달 경로가 어떻게 달라지는지 비교해 보겠습니다.

| `Dockerfile` 실행 방식 | 컨테이너 내 `PID 1` 점유 주체 | `SIGTERM` 수신 시 실제 동작 결과 |
| :--- | :--- | :--- |
| **`CMD npm start`** (Shell 형태) | `/bin/sh -c "npm start"` (셸) | 기본 셸(`/bin/sh`)이 `PID 1`이 되어 자식인 `npm`과 손자인 `node`에 `SIGTERM`을 전달하지 않음. **30초 타임아웃 후 `SIGKILL` 즉사.** |
| **`CMD ["npm", "start"]`** (Exec + npm) | `npm` 패키지 매니저 | `npm`이 `PID 1`이 되고 그 아래 자식으로 `node dist/main.js`를 띄움. `npm`이 `SIGTERM`을 자식 `node`로 온전히 포워딩하지 못해 **NestJS 종료 훅이 아예 실행되지 않음.** |
| **`CMD ["node", "dist/main.js"]`** | `node` 런타임 직접 실행 | `node`가 직접 `PID 1`이 되어 코드에 등록한 `process.on('SIGTERM')` 핸들러가 즉시 실행됨 (단, 자식 프로세스 좀비 회수 기능은 없음). |
| **`ENTRYPOINT ["/sbin/tini", "--"]`**<br>+ **`CMD ["node", "dist/main.js"]`** | 경량 init 프로세스 **`tini`** (`PID 1`) → 자식 `node` | **프로덕션 최고 표준.** `tini`가 `PID 1`로서 모든 시그널을 자식 `node`에 즉시 전달하고, `child_process`(2.7절)가 남긴 좀비 프로세스 회수(Reaping)까지 완벽히 수행함. |

참고로 리눅스 커널 규칙상 `PID 1` 프로세스는 커널의 기본 시그널 종료 동작으로부터 보호받기 때문에, 애플리케이션 코드에 명시적인 `SIGTERM` 리스너가 등록되어 있지 않으면 `docker stop`을 쳐도 `SIGTERM`을 완전히 무시합니다.

2.1절(`UV_THREADPOOL_SIZE`), 5.1절(`--max-old-space-size`), 그리고 `tini` 기반 `PID 1` 시그널 전달과 비루트(`USER node`) 보안 원칙까지 모두 결합한 **최종 프로덕션 표준 `Dockerfile`**은 다음과 같습니다.

```dockerfile
# syntax=docker/dockerfile:1
# 1단계: 빌드 스테이지 (TypeScript 컴파일 및 프로덕션 의존성 분리)
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY tsconfig*.json ./
COPY src ./src
RUN npm run build && npm prune --omit=dev

# 2단계: 경량 런타임 스테이지
FROM node:20-alpine AS runner
# 경량 PID 1 init 프로세스인 tini 설치 (시그널 포워딩 + 좀비 프로세스 회수)
RUN apk add --no-cache tini

WORKDIR /app
ENV NODE_ENV="production"
# Ch 3.4: 512MiB 컨테이너 기준 75%인 384MiB로 V8 Old Space 제한 (cgroup OOM Exit 137 방지)
ENV NODE_OPTIONS="--max-old-space-size=384"
# Ch 2.1: 컨테이너 할당 코어 수에 맞춘 libuv 스레드풀 크기 명시
ENV UV_THREADPOOL_SIZE="4"

COPY --chown=node:node --from=builder /app/package.json ./
COPY --chown=node:node --from=builder /app/node_modules ./node_modules
COPY --chown=node:node --from=builder /app/dist ./dist

# 루트 권한 탈취 방지를 위해 반드시 일반 유저(node)로 강등 실행
USER node
EXPOSE 3000

# 핵심: npm을 거치지 않고 tini(PID 1) -> node 직접 실행으로 SIGTERM 100% 수신 보장
ENTRYPOINT ["/sbin/tini", "--"]
CMD ["node", "dist/main.js"]
```

* **롤링 배포 지연과 강제 절단의 악순환:** Pod가 10대 떠 있는 서비스에서 `CMD ["npm", "start"]`를 쓰면, 배포할 때마다 각 Pod가 종료 유예 시간 30초를 꽉 채우고 `SIGKILL`로 죽느라 배포 시간이 수 분씩 늘어질 뿐 아니라 종료 직전 처리 중이던 DB 트랜잭션과 외부 결제 응답이 강제로 끊깁니다.
* **직접 실행 vs `tini` 도입 트레이드오프:** Docker CLI 단독 실행에서는 `docker run --init` 플래그가 내장 `tini`를 붙여주지만, Kubernetes Pod 스펙에는 `--init` 플래그가 없으므로 컨테이너 이미지 내부에 `tini`(수십 KB 크기)를 명시적으로 포함하는 것이 가장 이식성이 높고 안전합니다.

> **실전 치트시트 (9.7절)**
> * **기술 인터뷰:** "컨테이너 환경에서 `CMD ["npm", "start"]`를 사용하면 안 되는 이유와 해결책을 설명하세요." → `npm`(또는 셸 형태의 `/bin/sh`)이 컨테이너의 `PID 1`을 차지하여 오케스트레이터가 보낸 `SIGTERM` 시그널을 자식 Node.js 프로세스로 전달하지 못하기 때문입니다. 그 결과 Graceful Shutdown이 작동하지 않고 유예 시간(30초) 뒤 `SIGKILL`로 강제 종료되므로, `CMD ["node", "dist/main.js"]`를 직접 실행하고 `tini`를 `ENTRYPOINT`로 두어 시그널 포워딩과 좀비 프로세스 회수를 보장해야 합니다.
> * **라이브 코딩:** 과제 제출물에 `Dockerfile`이 포함된다면 멀티스테이지 빌드 + `USER node` + `ENTRYPOINT ["/sbin/tini", "--"]` + `CMD ["node", "dist/main.js"]` 조합을 작성해 시니어 데브옵스 수준의 완성도를 보여주십시오.
> * **실무 운영:** 로컬이나 스테이징에서 `docker stop <container_id>`를 실행했을 때 종료까지 정확히 `10초`(Docker 기본 타임아웃)가 걸린다면 100% 확률로 `SIGTERM`이 무시·유실되고 있다는 증거이므로 즉시 `ps aux`로 `PID 1` 프로세스를 점검하십시오.

---

<a id="liveness-readiness-and-graceful-shutdown"></a>
### `9.8` 헬스체크(Liveness vs Readiness)와 무중단 Graceful Shutdown 순서

**백엔드 기초 — 무중단 롤링 업데이트와 Liveness vs Readiness Probe:**
사용자가 24시간 접속하는 서비스는 새 버전을 배포할 때 서버를 다 끄고 올리지 않습니다. 새 버전 컨테이너(Pod)를 먼저 띄워 정상인지 확인한 뒤 기존 구버전 컨테이너를 하나씩 교대시키는 **롤링 업데이트(Rolling Update)**를 수행합니다. 이때 오케스트레이터와 로드밸런서는 백엔드 서버의 두 가지 헬스체크 엔드포인트를 주기적으로 찔러 상태를 판단합니다.

* **Liveness Probe (`/health/live` — 생존 확인):** *"이 프로세스가 데드락에 걸리지 않고 살아는 있는가?"* 실패하면 오케스트레이터가 **컨테이너를 즉시 죽이고 재시작**시킵니다. (주의: 여기에 외부 DB 연결 검사를 넣으면 일시적인 DB 순단 때 모든 앱 컨테이너가 동반 자살 재시작 루프에 빠지므로, Liveness는 순수하게 프로세스 이벤트 루프 응답성만 가볍게 확인해야 합니다.)
* **Readiness Probe (`/health/ready` — 트래픽 수신 준비 확인):** *"지금 이 컨테이너에 새로운 고객 요청을 보내도 되는가?"* 실패(`503 Service Unavailable`)를 반환하면 컨테이너를 죽이지는 않고 **로드밸런서의 전달 대상 목록(Endpoint)에서만 즉시 제외**해 새 트래픽 유입을 차단합니다.

10.1절을 통해 Node.js가 `SIGTERM`을 정상적으로 받게 되었더라도, 시그널을 받자마자 다짜고짜 `dbPool.end()`나 `process.exit(0)`을 호출하면 대참사가 일어납니다. 종료 과정에는 **네트워크 전파 지연**과 **HTTP/1.1 Keep-Alive 유휴 소켓**이라는 두 가지 물리적 함정이 도사리고 있기 때문입니다.

Kubernetes가 구버전 Pod를 내릴 때 일어나는 밀리초 단위의 실제 물리적 타임라인과 방어 순서를 정확히 맞춰야 **무결점 종료(Zero-drop Graceful Shutdown)**가 성립합니다.

1. **함정 1 — 비동기 전파 경쟁(Endpoint Removal Race)과 Readiness `503` 전환:**
   Kubernetes가 Pod 종료를 결정하면 **Pod에 `SIGTERM`을 보내는 일**과 **네트워크 프록시(`kube-proxy` / AWS ALB / Ingress Nginx)들에게 "이 Pod 주소를 라우팅 목록에서 빼라"고 전파하는 일**이 **동시에(병렬로)** 진행됩니다. 즉, Node.js는 이미 `SIGTERM`을 받았는데 앞단 로드밸런서 설정이 갱신되기까지 **`1~5초` 동안 여전히 새로운 고객 요청이 이 Pod로 계속 날아옵니다**!
   따라서 `SIGTERM`을 받는 즉시 가장 먼저 `isShuttingDown = true` 플래그를 올려 `/health/ready`가 **`503`**을 반환하게 만들고, 트래픽 전파가 완전히 끊길 때까지 짧은 대기 시간(PreStop 유예 또는 수 초 대기) 동안 리스닝 소켓을 당장 부수지 않고 흡수해 주어야 합니다.
2. **함정 2 — HTTP/1.1 Keep-Alive 유휴 소켓이 막는 `server.close()`:**
   새 유입이 끊긴 뒤 `httpServer.close()`를 호출하면 새로운 TCP 연결은 거부하고 진행 중인 요청이 끝나기를 기다립니다. 그런데 브라우저나 앞단 리버스 프록시가 맺어 둔 **HTTP/1.1 Keep-Alive 연결은 요청 처리가 다 끝난 뒤에도 다음 요청 재사용을 위해 소켓을 닫지 않고 유휴(Idle) 상태로 계속 열어 둡니다**. 그 결과 아무 요청도 안 돌고 있는데 유휴 소켓 때문에 `server.close()` 콜백이 영원히 호출되지 않다가 30초 뒤 `SIGKILL`을 맞습니다.
   **해법:** Node.js v18.2+에 도입된 **`httpServer.closeIdleConnections()`**를 함께 호출하면 **현재 활발히 요청-응답을 주고받는 소켓은 끝까지 살려 두고, 놀고 있는 유휴 Keep-Alive 소켓만 즉시 깔끔하게 정리**해 줍니다.
3. **3단계 — 하부 DB·Redis·워커 자원 정리 및 강제 탈출 타이머(`unref`):**
   모든 진행 중 HTTP 요청이 응답을 마치고 빠져나간 것을 확인한 **직후에야** NestJS의 종료 훅(`onModuleDestroy` → `InfraConnectionManager.dbPool.end()`, `OutboxRelayWorker` 중단 등)이 실행되어야 진행 중이던 요청이 `"Pool is closed"` 에러를 맞지 않습니다. 마지막으로 행(Hang) 상태 요청 때문에 Kubernetes의 `SIGKILL`(30초)을 맞기 전에 로그를 남기고 안전 탈출하도록 **25초짜리 강제 종료 세이프티 타이머(`.unref()` 필수)**를 걸어 둡니다.

아래는 지금까지 만든 모든 모듈을 하나로 엮는 NestJS 프로덕션 `HealthController`와 무중단 부트스트랩(`main.ts`) 완성 코드입니다.

```typescript
// common/lifecycle/graceful-shutdown.state.ts
import { Controller, Get, Injectable, Res } from '@nestjs/common';
import type { Response } from 'express';

@Injectable()
export class ShutdownStateService {
  private shuttingDown = false;

  markShuttingDown(): void {
    this.shuttingDown = true;
  }

  get isShuttingDown(): boolean {
    return this.shuttingDown;
  }
}

@Controller('health')
export class HealthController {
  constructor(private readonly shutdownState: ShutdownStateService) {}

  // Liveness: 이벤트 루프가 살아있는지만 즉시 반환 (외부 DB 장애로 컨테이너가 재시작되지 않게 분리)
  @Get('live')
  checkLive() {
    return { status: 'ok' };
  }

  // Readiness: 종료 시그널 수신 즉시 503을 반환하여 로드밸런서 신규 트래픽 유입 차단
  @Get('ready')
  checkReady(@Res() res: Response): void {
    if (this.shutdownState.isShuttingDown) {
      res.status(503).json({ status: 'shutting_down' });
      return;
    }
    res.status(200).json({ status: 'ready' });
  }
}
```

시그널 수신부터 Keep-Alive 드레이닝, NestJS 모듈 정리까지 정확한 순서를 통제하는 `main.ts`입니다.

```typescript
// main.ts
import { NestFactory } from '@nestjs/core';
import { ValidationPipe } from '@nestjs/common';
import type { Server } from 'node:http';
import { AppModule } from './app.module.js';
import { ShutdownStateService } from './common/lifecycle/graceful-shutdown.state.js';
import { StructuredJsonLogger } from './common/observability/structured-logger.service.js';
import { registerProcessCrashGuards } from './common/errors/process-crash-guard.js';

async function bootstrap() {
  const app = await NestFactory.create(AppModule);
  const logger = app.get(StructuredJsonLogger);
  const shutdownState = app.get(ShutdownStateService);

  // Ch 8.1: 미처리 예외 Fail-Fast 가드 등록
  registerProcessCrashGuards(logger);

  // Ch 5.1: 전역 화이트리스트 스키마 검증
  app.useGlobalPipes(
    new ValidationPipe({
      whitelist: true,
      forbidNonWhitelisted: true,
      transform: true,
      validationError: { target: false, value: false },
    }),
  );

  // 주의: NestJS 내장 app.enableShutdownHooks()를 그냥 켜면 SIGTERM 즉시 app.close()가 먼저 발동해
  // LB 전파 지연 대기 없이 소켓과 모듈을 닫아버릴 수 있으므로, 아래 커스텀 시그널 핸들러가 순서를 직접 지휘한다.
  await app.listen(Number(process.env.PORT ?? 3000));
  const httpServer = app.getHttpServer() as Server;

  // Ch 6.2와 대칭: 서버 측 Keep-Alive 유휴 시간을 앞단 AWS ALB/Nginx(보통 60초)보다 길게(예: 65초) 두어
  // 프록시가 요청을 보내는 찰나 백엔드가 먼저 소켓을 끊어 502가 나는 레이스 컨디션까지 방어!
  httpServer.keepAliveTimeout = 65_000;
  httpServer.headersTimeout = 66_000;

  const gracefulShutdown = async (signal: NodeJS.Signals) => {
    if (shutdownState.isShuttingDown) return;
    shutdownState.markShuttingDown();
    logger.log('warn', 'graceful_shutdown_initiated', { signal });

    // 1) K8s terminationGracePeriodSeconds(기본 30초)보다 짧은 25초 강제 종료 안전핀 (unref 필수!)
    const forceExitTimer = setTimeout(() => {
      logger.log('error', 'graceful_shutdown_timed_out_forcing_exit');
      process.exit(1);
    }, 25_000);
    forceExitTimer.unref();

    // 2) kube-proxy / Ingress 엔드포인트 제거 전파 지연(예: 3초) 동안 잔여 인입 트래픽 안전 수용
    await new Promise((resolve) => setTimeout(resolve, 3_000));

    // 3) 신규 TCP 연결 차단 + 유휴 HTTP Keep-Alive 소켓 즉시 정리 (진행 중 요청은 완료될 때까지 대기)
    await new Promise<void>((resolve) => {
      // 참고: app.close()도 내부적으로 HTTP 서버를 닫으므로 이후 호출은 중복이 됩니다(Nest 버전에 따라 동작 확인).
      // 여기서 먼저 명시적으로 닫는 이유는 "HTTP 드레인 완료 → 인프라 종료" 순서를 직접 보장하기 위해서입니다.
      httpServer.close(() => resolve());
      httpServer.closeIdleConnections?.();
    });

    // 4) 모든 인플라이트 HTTP 응답이 끝난 뒤 NestJS onModuleDestroy(DB Pool, HTTP Agent, Worker) 안전 종료
    await app.close();
    clearTimeout(forceExitTimer);
    logger.log('info', 'graceful_shutdown_completed_cleanly');
    process.exit(0);
  };

  process.once('SIGTERM', () => void gracefulShutdown('SIGTERM'));
  process.once('SIGINT', () => void gracefulShutdown('SIGINT'));
}

void bootstrap();
```

* **DB 커넥션 선종료로 인한 인플라이트 결제 실패:** 만약 위 순서에서 3번(`httpServer.close` 완료 대기)을 기다리지 않고 곧바로 DB 풀을 닫아버리면, `SIGTERM` 수신 `0.1초` 전에 이미 컨트롤러에 진입해 결제를 마무리하던 정상 요청들이 마지막 SQL 저장 단계에서 일제히 에러를 뿜으며 `500`/`502` 장애를 냅니다.
* **드레인 타임아웃(`25초`)과 배포 속도의 트레이드오프:** 유예 시간을 너무 짧게(예: `3초`) 잡으면 대용량 리포트 다운로드나 외부 PG사 승인 대기 중이던 요청이 강제 절단되고, 반대로 `5분`처럼 길게 잡으면 멈춘 소켓 하나 때문에 롤링 배포 전체가 지연됩니다. 따라서 일반 API 서버는 `25~30초`(`terminationGracePeriodSeconds: 30` 기준)로 맞추고, 수 분이 걸리는 장기 작업은 HTTP 요청 안에 두지 말고 백그라운드 작업 큐(Worker)로 분리하는 것이 정석입니다.

> **실전 치트시트 (9.8절)**
> * **기술 인터뷰:** "Kubernetes 환경에서 무중단 배포를 위한 Node.js 서버의 정확한 Graceful Shutdown 순서를 설명해 보세요." → `SIGTERM` 수신 즉시 (1) Readiness 헬스체크를 `503`으로 전환하고 엔드포인트 전파 지연 동안 신규 인입을 흡수한 뒤, (2) `server.close()`와 `server.closeIdleConnections()`로 새 연결 수락을 멈추고 유휴 Keep-Alive 소켓은 즉시 닫으면서 진행 중인 요청만 완료될 때까지 드레인합니다. (3) 모든 HTTP 요청이 끝난 뒤에야 DB/Redis 커넥션 풀을 닫고, `terminationGracePeriodSeconds`보다 짧은 `unref()` 타이머로 `SIGKILL` 전 안전 종료를 보장합니다.
> * **라이브 코딩:** 부트스트랩 코드에 `httpServer.keepAliveTimeout = 65_000`과 `headersTimeout = 66_000` 두 줄(앞단 ALB 기본 60초보다 크게 설정해 역방향 `502` 방지)까지 적어 두면 대규모 트래픽 운영 내공을 확실히 각인시킬 수 있습니다.
> * **실무 운영:** 강제 종료 타이머(`setTimeout`)에 `.unref()`를 빠뜨리면 모든 요청과 DB 정리가 `1초` 만에 다 끝났는데도 이 타이머 하나 때문에 이벤트 루프가 25초 동안 꺼지지 않고 대기하므로 반드시 `.unref()`를 호출하십시오.

---

<a id="reconnect-state-machine-closing-refcount"></a>
### `10.0` 재연결 상태 머신의 `manuallyClosing` 함정과 의도적 종료 RefCount 분리

**백엔드 기초 — 장기 연결(Redis / BullMQ)의 상태 머신과 페일오버:**
HTTP 요청은 응답이 끝나면 곧바로 헤어지지만, 캐시·세션·작업 큐(BullMQ)에 쓰는 **Redis 클라이언트(`ioredis` 등)**는 서버가 켜져 있는 수주일 내내 단 하나의 영구 TCP 소켓을 붙잡고 통신합니다.

클라우드 환경에서는 Redis 마스터 노드가 점검으로 교체되거나(Cluster Failover), 일시적인 네트워크 순단(Flapping), 인증 토큰 갱신 등으로 이 소켓이 언제든 끊어질 수 있습니다. 그래서 클라이언트 라이브러리는 내부에 **연결 상태 머신(`ready` ↔ `reconnecting` → `end`)**을 두고, 소켓이 예기치 않게 끊어지면 지수 백오프(Exponential Backoff)로 알아서 재연결을 시도하고 **오직 개발자가 서버 종료(9.8절)를 위해 명시적으로 `quit()`/`close()`를 호출했을 때만 영구 종료 상태(`end`)로 멈추도록** 설계됩니다.

그런데 운영 중인 BullMQ 큐 워커나 Redis 클러스터 연동 서버에서 극도로 기괴한 장애가 발생하곤 합니다. Redis 클러스터 페일오버나 토폴로지 갱신이 한 번 지나간 직후, **NestJS 프로세스는 멀쩡히 살아있어 Liveness(`200 OK`)도 통과하고 에러 로그도 안 찍히는데 큐 작업 소비가 영원히 멈춰버리는 '유령 워커(Zombie Worker)' 현상**입니다. 이 버그의 뿌리는 비동기 소켓 상태 머신에서 **일시적 리셋과 영구 종료를 단일 불리언 변수(`manuallyClosing`) 하나로 뭉뚱그려 관리한 설계 결함**에 있습니다.

왜 단일 불리언 플래그가 비동기 이벤트 루프에서 상태 머신을 영구 고착(Dead State)시키는지 사건의 타임라인을 재구성해 보겠습니다.

1. **문제 발생 과정 (`disconnect(false)`와 지연 도착한 `end` 이벤트의 충돌):**
   * 클러스터 토폴로지 변경이나 핸드셰이크 갱신을 위해 연결 관리자가 *"잠깐 소켓만 끊고 곧바로 다시 붙자"*라는 의미로 내부 리셋 함수(예: `disconnect(reconnect = false)`)를 호출합니다.
   * 이때 기존 구현이 재연결 타이머 중복을 막겠다며 **`this.manuallyClosing = true` 플래그를 잠깐 세워 두었다가, 비동기 핸드셰이크 초기화가 완료된 시점에 다시 `false`로 내리는 구조**를 취합니다.
   * **결정적 찰나:** 비동기 초기화(`await`)가 진행 중이어서 아직 `manuallyClosing === true`인 바로 그 틈새에, 방금 끊어버린 **이전 구형 소켓으로부터 지연 도착한 TCP `FIN` / `'end'` 이벤트 콜백이 이벤트 루프 Poll 단계에서 실행**됩니다!
   * 소켓 `'end'` 리스너가 `if (this.manuallyClosing)` 조건을 확인하자마자 *"아! 사용자가 서버를 끄려고 영구 종료(`quit`)를 불렀구나! 재연결 루프를 영구 중단하자!"*라고 오판하여 상태를 **`status = 'end'`로 영구 고착**시켜 버립니다.

2. **근본 해결 설계 — 의도적 영구 종료 카운터(`intentionalCloseCount` RefCount) 분리:**
   **일시적인 내부 소켓 리셋(`reconnecting`)**과 **사용자의 명시적인 영구 종료 의도(`closing`)**는 결코 같은 불리언 플래그를 공유해서는 안 됩니다. 오직 애플리케이션 종료(`onModuleDestroy` 등)를 위해 명시적 `close()` 메서드가 호출될 때만 증가하는 **별도의 참조 카운터(`intentionalCloseCount`)**로 분리하면, 리셋 도중 이전 소켓의 지연된 `'end'` 이벤트가 언제 도착하더라도 `intentionalCloseCount === 0`임을 확인하고 안전하게 백오프 재연결을 이어갈 수 있습니다. 동시에 소켓 인스턴스마다 세대 번호(`generationId`)를 부여하면 구형 소켓의 뒤늦은 이벤트가 신형 소켓 상태를 건드리는 현상까지 이중으로 방지됩니다.

아래는 NestJS 백그라운드 워커 및 커스텀 TCP/Redis 래퍼에 적용하는 복원력 높은 연결 상태 머신 구현입니다.

```typescript
// common/infra/resilient-connection-machine.ts
import { Injectable, OnModuleDestroy } from '@nestjs/common';
import net from 'node:net';
import { StructuredJsonLogger } from '../observability/structured-logger.service.js';

export type ConnectionStatus = 'connecting' | 'ready' | 'reconnecting' | 'end';

@Injectable()
export class ResilientQueueConnection implements OnModuleDestroy {
  // 핵심 방어 1: 일시적 리셋과 절대 섞이지 않는 '영구 종료 의도' 전용 RefCount 분리
  private intentionalCloseCount = 0;
  // 핵심 방어 2: 이전 소켓의 지연된 end/close 이벤트와 새 소켓을 구분하는 세대 번호
  private socketGeneration = 0;
  private status: ConnectionStatus = 'connecting';
  private socket: net.Socket | null = null;
  private reconnectTimer: NodeJS.Timeout | null = null;

  constructor(private readonly logger: StructuredJsonLogger) {}

  get currentStatus(): ConnectionStatus {
    return this.status;
  }

  // Readiness Probe에 연결하여 영구 고착(Zombie Worker) 발생 시 트래픽/상태를 즉시 감지
  isHealthy(): boolean {
    return this.status === 'ready' || this.status === 'reconnecting';
  }

  connect(host: string, port: number): void {
    if (this.intentionalCloseCount > 0) return;

    const currentGen = ++this.socketGeneration;
    this.status = this.status === 'ready' ? 'reconnecting' : 'connecting';

    const sock = net.createConnection({ host, port });
    this.socket = sock;

    sock.once('connect', () => {
      if (currentGen !== this.socketGeneration || this.intentionalCloseCount > 0) {
        sock.destroy();
        return;
      }
      this.status = 'ready';
      this.logger.log('info', 'resilient_socket_ready', { generation: currentGen });
    });

    sock.on('error', (err) => {
      this.logger.log('warn', 'resilient_socket_error', {
        generation: currentGen,
        error: err.message,
      });
    });

    sock.once('close', () => {
      // 이미 새 소켓으로 교체된 구형 소켓의 지연 이벤트라면 상태 머신을 건드리지 않고 무시
      if (currentGen !== this.socketGeneration) return;

      // 오직 명시적 영구 종료(intentionalCloseCount > 0)일 때만 'end' 상태로 종결!
      if (this.intentionalCloseCount > 0) {
        this.status = 'end';
        return;
      }

      this.scheduleReconnect(host, port);
    });
  }

  /**
   * 클러스터 토폴로지/인증 갱신을 위한 일시적 연결 리셋.
   * intentionalCloseCount를 절대 건드리지 않으므로 도중에 지연된 end/close가 도착해도 영구 종료로 오인되지 않음!
   */
  async resetForClusterRefresh(host: string, port: number): Promise<void> {
    if (this.intentionalCloseCount > 0) return;
    this.status = 'reconnecting';
    this.socket?.destroy();
    await this.performAsyncHandshakeRefresh();
    this.connect(host, port);
  }

  /**
   * 서버 Graceful Shutdown(onModuleDestroy) 시 호출되는 진짜 영구 종료 진입점
   */
  async closeIntentionally(): Promise<void> {
    this.intentionalCloseCount += 1;
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.socket?.end();
    this.status = 'end';
  }

  private scheduleReconnect(host: string, port: number): void {
    this.status = 'reconnecting';
    if (this.reconnectTimer) return;

    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.connect(host, port);
    }, 1_000);
    this.reconnectTimer.unref();
  }

  private async performAsyncHandshakeRefresh(): Promise<void> {
    // 클러스터 슬롯 맵 재조회 또는 IAM 토큰 비동기 갱신 시뮬레이션
    await new Promise((resolve) => setTimeout(resolve, 50));
  }

  async onModuleDestroy(): Promise<void> {
    await this.closeIntentionally();
  }
}
```

* **프로세스 생존만 보는 헬스체크의 맹점 (Zombie Worker 방치):** 워커 컨테이너의 헬스체크가 단순히 `{ status: 'ok' }`(10.2절의 Liveness 수준)만 반환하도록 짜여 있으면, 내부 Redis/큐 커넥션이 `'end'` 상태로 영구 고착되어 큐에 미처리 주문이 10만 건씩 쌓이고 있는데도 모니터링 대시보드는 모든 워커 Pod를 **초록색(정상)**으로 표시합니다. 따라서 큐 컨슈머나 스트림 워커는 반드시 위 코드의 `connection.isHealthy()`(및 최근 하트비트 시각)를 Readiness/상태 지표에 연동해 영구 단절 상태가 감지되면 경보를 울리거나 자가 복구되도록 구성해야 합니다.
* **무한 재연결 폭풍(Reconnect Storm) 방어 트레이드오프:** 모든 워커가 네트워크 복구 직후 정확히 `1,000ms` 간격으로 동시에 재연결을 시도하면 수백 대의 Pod가 한순간에 Redis 마스터를 때리는 **Thundering Herd(천둥 치는 무리)** 현상이 생깁니다. 실무에서는 재연결 지연 시간에 무작위 지터(Exponential Backoff + Random Jitter, 예: `baseDelay * 2^attempt + Math.random() * 500`)를 추가해 연결 시점을 고르게 분산시킵니다.

> **실전 치트시트 (10.0절)**
> * **기술 인터뷰:** "Redis 클러스터 페일오버나 네트워크 순단 직후 백그라운드 워커 프로세스는 살아있는데 큐 소비가 영구 정지되는 장애 원인과 상태 머신 설계 원칙을 설명하세요." → 클러스터 갱신 등 일시적 재연결 리셋(`disconnect(false)`) 과정에서 `manuallyClosing = true` 같은 단일 불리언 플래그를 임시로 세워 두면, 비동기 초기화 도중 도착한 이전 소켓의 지연된 `end`/`close` 이벤트가 이를 사용자의 영구 종료(`quit`)로 오인해 연결을 `end` 상태로 고착시키기 때문입니다. 따라서 일시적 리셋 상태와 명시적 영구 종료 의도(`intentionalCloseCount` RefCount 및 소켓 세대 ID)를 철저히 분리하고, 워커 헬스체크가 단순 프로세스 생존이 아닌 실제 연결 활성 상태를 검증하도록 설계해야 합니다.
> * **라이브 코딩:** 비동기 리소스 래퍼나 작업 실행기를 구현할 때 불리언 플래그 여러 개(`isClosing`, `isRefreshing`, `isReady`)를 조합하면 불가능한 상태 조합 버그가 생깁니다. 위 코드처럼 단일 유니온 상태(`status: 'connecting' | 'ready' | 'reconnecting' | 'end'`)와 영구 종료 카운터로 명확한 유한 상태 머신(FSM)을 작성하십시오.
> * **실무 운영:** `ioredis` 및 `BullMQ`를 운영할 때는 라이브러리 버전을 최신으로 유지해 알려진 클러스터 재연결 버그를 패치하고, `maxRetriesPerRequest: null`(워커 블로킹 연결 유지용) 설정과 함께 큐의 마지막 처리 시각(`lastProcessedAt`) 지표를 감시해 좀비 워커를 즉시 탐지하십시오.

### 구획 11 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **컨테이너 `PID 1` 시그널 전달 (`tini` · `Dockerfile`)** | 컨테이너 오케스트레이터는 종료 시 `PID 1` 프로세스에만 `SIGTERM`(15)을 보내고 유예 시간(`terminationGracePeriodSeconds`, 기본 30초) 뒤 `SIGKILL`(9)로 강제 종료하며, `PID 1`은 시그널 처리와 자식 좀비 프로세스 회수(Reaping) 책임을 진다. | `CMD npm start`나 `CMD ["npm", "start"]`를 쓰면 `/bin/sh` 또는 `npm`이 `PID 1`을 점유해 자식 `node`로 `SIGTERM`을 전달하지 못하므로, 매 배포마다 30초 대기 후 `SIGKILL`로 강제 절단되며 `502`가 발생한다. | 멀티스테이지 빌드 후 비루트 `USER node`, `--max-old-space-size`, `UV_THREADPOOL_SIZE`와 함께 `ENTRYPOINT ["/sbin/tini", "--"]` 및 `CMD ["node", "dist/main.js"]`로 실행해 시그널 포워딩과 좀비 회수를 보장한다. |
| **헬스체크 분리 & 무중단 Graceful Shutdown 순서** | Liveness(`/health/live`)는 이벤트 루프 응답성만 확인해 DB 순단 시 연쇄 재시작을 막고, Readiness(`/health/ready`)는 `SIGTERM` 수신 즉시 `503`을 반환해 엔드포인트 제거 전파 지연(1~5초) 동안 잔여 유입을 흡수한 뒤 HTTP 드레인 → 인프라 정리 순으로 종료한다. | `SIGTERM` 직후 `httpServer.close()` 완료 전에 DB 풀을 먼저 닫으면 인플라이트 요청이 실패하고, `closeIdleConnections()` 없이는 유휴 HTTP/1.1 Keep-Alive 소켓이 `server.close()` 콜백을 막아 30초 타임아웃에 걸린다. | `keepAliveTimeout = 65_000`·`headersTimeout = 66_000`으로 앞단 프록시(60초)보다 길게 설정하고, 전파 유예 대기 → `httpServer.close()` + `closeIdleConnections()` → `app.close()`(`onModuleDestroy`) 순서를 실행하며 `25_000ms` `.unref()` 안전 타이머를 둔다. |
| **장기 연결 재연결 상태 머신 (`RefCount` · `generationId`)** | Redis·BullMQ 같은 장기 TCP 소켓은 일시적 클러스터 리셋/핸드셰이크 갱신(`reconnecting`)과 애플리케이션 종료 시점의 명시적 영구 종료(`end`)를 단일 불리언이 아닌 별도 상태로 분리해 관리해야 한다. | 일시 리셋 도중 `manuallyClosing = true` 플래그를 세운 사이 이전 구형 소켓의 지연 `end`/`close` 이벤트가 도착하면 영구 종료로 오인해 상태가 `'end'`에 고착되고, Liveness는 `200`인데 큐 소비만 멈추는 Zombie Worker가 된다. | `intentionalCloseCount`(RefCount)와 `socketGeneration` 세대 번호로 구형 소켓 이벤트를 걸러내고, 재연결 지수 백오프에 무작위 지터(Jitter)를 더하며, `isHealthy()`를 Readiness 및 `lastProcessedAt` 지표에 연동한다. |

> **면접 꼬리질문 1문장 방어선**
> - **Q1. `Dockerfile`에서 `CMD ["npm", "start"]` 대신 `tini`와 `CMD ["node", "dist/main.js"]`를 조합하는 이유는 무엇인가요?**
>   `npm`이나 셸이 `PID 1`을 차지하면 `SIGTERM`을 자식 Node.js 프로세스에 전달하지 못해 Graceful Shutdown 없이 `SIGKILL` 강제 종료를 맞게 되므로, 경량 `tini`를 `PID 1`로 두어 시그널 포워딩과 자식 좀비 프로세스 회수를 모두 처리하기 위함입니다.
> - **Q2. `SIGTERM` 수신 시 바로 `app.close()`를 호출하지 않고 Readiness `503` 전환, 대기, `closeIdleConnections()`를 거치는 이유는 무엇인가요?**
>   로드밸런서 엔드포인트 제거 전파 지연 동안 들어오는 신규 트래픽을 흡수하고 유휴 HTTP/1.1 Keep-Alive 소켓만 즉시 정리한 뒤 진행 중이던 HTTP 요청이 모두 끝난 다음에 DB 풀을 닫아야 인플라이트 요청 손실과 `"Pool is closed"` 에러를 막을 수 있기 때문입니다.
> - **Q3. Redis 페일오버 이후 프로세스는 살아있는데 워커 큐 소비만 멈추는 Zombie Worker는 어떻게 예방하나요?**
>   일시적 소켓 리셋과 영구 종료를 `manuallyClosing` 같은 단일 불리언에 섞지 말고 `intentionalCloseCount` RefCount와 소켓 세대 번호로 분리하며, 워커 Readiness 헬스체크가 연결 활성 상태(`isHealthy()`)와 최근 처리 시각을 함께 검증하도록 구성해 예방합니다.

---

## 부록 A. `0 → 10` 마스터 치트시트

기술 면접 직전 10분 스캔, 라이브 코딩 시작 전 구조 점검, 그리고 실무 배포 직전 최종 체크리스트로 즉시 활용할 수 있도록 본서 전체(`구획 1 ~ 구획 11`)의 핵심 인과 체인과 설정값을 압축 정리했습니다.

---

<a id="appendix-master-defense-table"></a>
### A.1 전 구획(`구획 1 → 구획 11`) 면접 · 아키텍처 핵심 방어 공식 총괄표

| 챕터 | 핵심 질문 / 장애 지점 | 10초 핵심 원리 및 프로덕션 표준 해법 |
| :--- | :--- | :--- |
| **구획 1**<br>런타임·모듈 | ESM에서 `url.pathname` 직접 사용 및 수동 디코딩 위험 | `%20` 미복원·Windows `/C:` 파손 및 `%2F` 구분자 위조(Path Traversal) 발생 → 디코딩 전 `%2F`/`%5C`를 선제 차단하는 RFC 8089 `fileURLToPath` 사용 (`string` 입력은 `path.resolve` 분기) |
| **구획 2**<br>이벤트 루프 | 6단계 스케줄링, `nextTick` 기아, ReDoS·JSON 블로킹 | `Timers → Pending → Idle → Poll → Check(setImmediate) → Close` 순환, 매 콜백 직후 `nextTick` → `Promise` 큐 소진. 재귀 분할은 `setImmediate` 사용. 바디 `100kb` 상한 + 중첩 수량자 배제(`re2`) + `monitorEventLoopDelay` `p99` 감시 |
| **구획 3**<br>I/O·스트림·워커 | 스레드풀(4개) 경합, Stream FD 누수, 멀티코어 확장 | `fs`·`crypto`·`zlib`·`dns.lookup`은 스레드풀 공유(`dns.resolve`는 커널 직접 질의). 스트림은 에러 시 전체 `destroy`를 보장하는 `stream.pipeline` 필수. 셸 인젝션 차단은 `execFile` 인자 배열, HTTP 확장은 프로세스 격리(`cluster`/Pod), CPU 연산은 `worker_threads` 풀 사용 |
| **구획 4**<br>V8 메모리·GC | 세대별 GC, `Buffer` 보안, 코드젠 캐시, 컨테이너 OOM | New(Scavenge) / Old(Mark-Sweep-Compact) 분리. `Buffer`는 오프힙 할당(`alloc` 0 초기화 필수, `allocUnsafe` 잔해 유출 주의). 동적 함수 캐싱은 `WeakMap` ID + 상한 LRU `Map` 결합. 컨테이너 Exit 137 방지를 위해 `--max-old-space-size`를 한도의 70~75%로 설정, 힙 스냅샷은 드레인 후 비교 |
| **구획 5**<br>NestJS·관측성 | `Scope.REQUEST` 전염 방지, 컨텍스트 전파, RED 지표 | 하위 Request 스코프는 상위 체인 전체를 재할당시켜 GC 압박 유발 → 전 프로바이더 싱글턴 유지 + `AsyncLocalStorage`(`nestjs-cls`)로 `requestId`/`traceparent` 전파. 민감 키 Redaction JSON 로깅 및 평균 대신 `p99` 히스토그램 감시 |
| **구획 6**<br>검증·인증·보안 | Prototype Pollution, SSRF, KDF 해싱, JWT 즉시 폐기 | `ValidationPipe`(`whitelist`) + `Map`으로 `__proto__` 오염 차단. SSRF는 소켓 `lookup` 훅 공인 IP 검증 + 리다이렉트 차단(DNS Rebinding 봉쇄). 비동기 `scrypt` + `timingSafeEqual` 해싱, 단기 Access(`jti` 블랙리스트) + `HttpOnly` 쿠키 Refresh 로테이션(재사용 시 패밀리 전체 폐기) |
| **구획 7**<br>계층·풀링·조회 | Data Mapper 분리, 커넥션 풀 사이징, N+1 쿼리 제거 | `Symbol` 토큰 인터페이스 DI + 순수 도메인 엔티티 분리. `인스턴스 수 × Pool Max`를 작게 유지하고 3계층 타임아웃(`connect`/`statement`/`AbortSignal`) 명시. 지연 로딩 금지 및 `WHERE IN`(`ANY`) 배치 조회로 RTT를 상수 횟수로 고정 |
| **구획 8**<br>트랜잭션·정합성 | 외부 HTTP I/O 분리, 이중 결제 차단, Dual Write 해결 | 트랜잭션 내 외부 HTTP 호출 금지(`PENDING` 선커밋 후 분리해 풀 고갈 방지). `(user_id, key)` 유니크 선점(`ON CONFLICT DO NOTHING`) + `UPDATE ... WHERE status = 'PENDING'` 원자 전이. 브로커 유실은 동일 트랜잭션 `Outbox` 테이블 기록 + 컨슈머 멱등성으로 해결 |
| **구획 9**<br>예외·어댑터 | Operational vs Programmer 에러, 마스킹, CORS 증발 | 미분류 버그(`uncaughtException`)는 오염 방지를 위해 로깅 후 Fail-Fast(`exit(1)`). 운영 응답은 스택·SQL을 숨기고 `requestId`만 반환. 라우터 전처리 거부(`400`/`414`)도 원시 소켓 종료 대신 폴백 훅(CORS/로깅)과 중앙 에러 파이프라인을 거치게 연결 |
| **구획 10**<br>통합 테스트 | 병렬 테스트 충돌·Flaky 제거 및 외부 네트워크 격리 | 전역 시드(`seed.json`) 공유 금지 → 각 `it()`이 UUID로 독립 데이터 생성·검증. `app.listen(0)` 동적 포트로 병렬 `EADDRINUSE` 제거. 외부 API는 `nock`(`disableNetConnect`)으로 네트워크 계층에서 가로채고 스펙 변경은 Contract 테스트로 보완 |
| **구획 11**<br>무중단 종료 | `npm start` 시그널 유실, 종료 순서, 좀비 워커 방지 | `tini`(`PID 1`) + `node` 직접 실행으로 `SIGTERM` 보장. Readiness `503` 전환 → Keep-Alive 유휴 연결 정리(`closeIdleConnections`) 및 인플라이트 드레인 → DB 풀 종료(`unref` 강제 타이머). 재연결 상태 머신은 일시 리셋과 영구 종료 `RefCount`를 분리 |

---

<a id="appendix-live-coding-checklist"></a>
### A.2 라이브 코딩 테스트 60분 완주 실전 체크리스트

과제나 실시간 화면 공유 코딩 테스트를 시작할 때 아래 5단계 순서대로 뼈대를 세우면 시간 부족이나 감점 함정에 빠지지 않습니다.

1. **0~10분 (부트스트랩 & 입구 방어선 장착):**
   * `main.ts`에 `ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true })`와 전역 `ExceptionFilter`부터 등록합니다.
   * 도메인 폴더 안에 `controller.ts`(HTTP 입출력), `service.ts`(비즈니스), `entity.ts`(도메인 규칙), `repository.ts`(`Symbol` 인터페이스 + 우선 빠르게 돌릴 수 있는 `InMemoryRepository`) 구조를 잡습니다.
2. **10~30분 (비즈니스 불변식 & 동시성 안전 구현):**
   * 상태 변경이나 잔액·재고 차감 요구사항이 있으면 JS 변수 덧셈·뺄셈(Check-Then-Act)을 피하고, 원자적 조건부 갱신(`WHERE status = 'PENDING' AND balance >= $2`)과 `Idempotency-Key` 선점 로직을 작성합니다.
   * 배열 조립 시 중첩 `.find()`/`.filter()`(`O(N × M)`) 대신 `new Map()` 그룹핑(`O(N + M)`)을 사용합니다.
3. **30~45분 (실제 DB / 외부 I/O 연동 및 타임아웃 격벽):**
   * DB 트랜잭션(`BEGIN ~ COMMIT/ROLLBACK`)의 `finally { client.release() }` 반납을 확인하고, 외부 HTTP `fetch`는 반드시 트랜잭션 블록 **바깥**으로 빼낸 뒤 `AbortSignal.timeout(3000)`을 붙입니다.
   * 대용량 파일·스트림 요구사항은 `fs.readFile` 대신 `stream/promises`의 `pipeline()`으로 작성합니다.
4. **45~55분 (무결점 통합 테스트 작성):**
   * `Test.createTestingModule` + `await app.listen(0)` + `afterAll(() => app.close())` 골격을 세웁니다.
   * 정상 해피 패스(`200`/`201`) 1개, 도메인 거절/중복 요청(`400`/`409`) 1개, 그리고 `nock` 기반 외부 서버 실패(`502`/`503`) 케이스 1개를 각각 독립된 `randomUUID()` 데이터로 검증합니다.
5. **55~60분 (마무리 점검):**
   * 코드 전체에서 동기 블로킹 함수(`readFileSync`, `scryptSync`, `execSync`), 미처리 `'error'` 이벤트 이미터, 해제 안 된 `setInterval`(`unref()` 누락)이 없는지 최종 스캔합니다.

---

<a id="appendix-production-reference-values"></a>
### A.3 프로덕션 배포 직전 필수 수치 & 설정 레퍼런스

실무 `Dockerfile`, 환경변수, 인프라 모듈 코드 리뷰 시 기준점으로 삼는 권장 수치 요약입니다.

* **컨테이너 & 런타임 기동 설정:**
  * `ENTRYPOINT ["/sbin/tini", "--"]` + `CMD ["node", "dist/main.js"]` (`USER node` 비루트 강제)
  * `NODE_OPTIONS="--max-old-space-size=<컨테이너 메모리 Limit(MiB)의 70~75%>"` (예: `512MiB` → `384`, `1024MiB` → `768`)
  * `UV_THREADPOOL_SIZE="<할당 CPU 코어 수 기준 4~16>"` (반드시 프로세스 시작 전 환경변수로 주입)
* **HTTP 서버 & 바디 제한:**
  * JSON 바디 파서 상한: 일반 API 기본 `100kb` (대용량 업로드는 멀티파트 스트림 경로로 격리)
  * 서버 소켓 수명: `httpServer.keepAliveTimeout = 65_000`, `headersTimeout = 66_000` (앞단 ALB/Nginx 유휴 타임아웃 `60초`보다 길게 유지)
* **DB 커넥션 풀 & 외부 HTTP 클라이언트:**
  * DB Pool `max`: `(최대 오토스케일 Pod 수 × max) < DB max_connections의 70%` (통상 Pod당 `5~15`), `connectionTimeoutMillis: 2_000`, `statement_timeout: 5_000`
  * 발신 HTTP Agent: `connectTimeout: 1_500`, `headersTimeout: 3_000`, `keepAliveTimeout: 30_000` (상대 서버 유휴 타임아웃보다 **짧게** 유지), 호출 시 `AbortSignal.timeout` 필수
* **인증·보안 & 무중단 종료:**
  * 비밀번호 KDF: 비동기 `crypto.scrypt`(`N: 32768, r: 8, p: 1`, 16바이트 랜덤 솔트) + `crypto.timingSafeEqual` + 로그인 엔드포인트 Rate Limit
  * 쿠키 & 토큰: 커스텀 쿠키명 + `httpOnly: true, secure: true, sameSite: 'lax'`, 단기 Access Token(`5~15분`, `jti` 포함) + 일회용 Refresh Token Family 로테이션
  * Graceful Shutdown 타임라인: K8s `terminationGracePeriodSeconds: 30` 기준 → `SIGTERM` 수신 즉시 Readiness `503` → 전파 대기(`3초`) → `server.close()` + `closeIdleConnections()` → `app.close()`(DB/큐 정리) → 강제 종료 세이프티 타이머 `25_000ms`(`unref()`)
