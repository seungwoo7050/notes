# Python / FastAPI 백엔드 인터뷰·실무 가이드북

이 문서는 JavaScript/TypeScript 및 Node.js(NestJS) 경험을 갖춘 개발자를 출발선으로, CPython 객체·런타임 모델(`0.0`) → GIL·`asyncio` 구조적 동시성 → Pydantic v2 스키마 검증 → SQLAlchemy 2.0 비동기 ORM·Alembic → ASGI/FastAPI 수명주기·SSE·`pytest-asyncio` 통합 격리(`10.0`)까지 하나의 선형 흐름으로 잇는 **백엔드 인터뷰·실무 가이드북**입니다.

## 이 문서의 사용법

- **적용 언어 배정 근거:** CPython GIL·`asyncio`·Pydantic v2(Rust 코어)·SQLAlchemy 2.0·ASGI 생태계의 실무 메커니즘을 검증하기 위해 **Python 3.11+**을 적용합니다.
- **선행·비교 경계:** 각 구획 도입부의 `[Bridge]` 절은 [`languages/js-ts.md`](../languages/js-ts.md) 및 [`web/nodejs-nestjs.md`](nodejs-nestjs.md)의 개념(Eager Promise, Zod, Prisma, Express/NestJS, Jest)을 기준으로 Python 3.11+·FastAPI·SQLAlchemy 2.0의 런타임 차이를 대조합니다.
- **버전 한정:** `TaskGroup`, `except*`, `pytest-asyncio`의 `loop_scope`, Pydantic v2(`pydantic-core`), SQLAlchemy 2.0 기준이며 하위/상위 메이저 버전에서는 일부 API 시그니처가 다를 수 있습니다.
- **읽는 법:** 각 구획 말미의 `10초 치트시트 & 면접 방어선`과 `부록 A·C`(전 계층 타임라인 및 증상 기반 역추적 표)만 모아 읽어도 인터뷰 직전 빠른 복습이 가능합니다.

## 목차

- Part 1. CPython 비동기 런타임, 스키마 검증, SQLAlchemy 데이터 계층
  - 구획 1. Python 런타임·문법·타입 어노테이션 최소 기반 (`0.0 → 1.2`)
    - [`0.0` [Bridge 0] 멘탈 모델 브리지: JS/TS(Node.js) → Python 3.11+(CPython)](#cpython-object-model-vs-js-ts)
    - [`0.3` 모듈 실행 모델, 명시적 바인딩(cls/self), 데코레이터](#python-module-binding-and-decorators)
    - [`0.6` 결정적 리소스 관리 프로토콜 (with / async with & yield)](#deterministic-with-async-with-yield)
    - [`0.9` 지연 코루틴(Cold Coroutine)과 예외 계층 분리 (BaseException vs Exception)](#cold-coroutines-and-baseexception-split)
    - [`1.2` 런타임에 살아남는 타입 어노테이션 (__annotations__와 Annotated)](#runtime-annotations-and-annotated)
  - 구획 2. CPython GIL과 asyncio 이벤트 루프·구조적 동시성 (`1.5 → 2.7`)
    - [`1.5` [Bridge 1] 멘탈 모델 브리지: 단일 스레드 V8 → CPython GIL과 asyncio](#cpython-gil-and-asyncio-vs-v8)
    - [`1.8` GIL과 asyncio 블로킹 격리 경계 (to_thread vs ProcessPoolExecutor)](#gil-offloading-to-thread-vs-process-pool)
    - [`2.1` 구조적 동시성: asyncio.gather의 한계와 TaskGroup (Python 3.11+)](#structural-concurrency-taskgroup)
    - [`2.4` 실행 컨텍스트 격리 전파 (contextvars.ContextVar)](#contextvars-isolation-in-asyncio)
    - [`2.7` 비동기 제너레이터의 조기 종료 누수와 contextlib.aclosing](#async-generator-leak-and-aclosing)
  - 구획 3. Pydantic v2 검증 파이프라인과 배치 직렬화 성능 (`3.0 → 4.2`)
    - [`3.0` [Bridge 2] 멘탈 모델 브리지: Zod 스키마 → Pydantic v2(pydantic-core)](#pydantic-v2-rust-core-vs-zod)
    - [`3.3` 입력 경계 무결성: 기본 lax 강제 변환의 함정과 strict=True](#pydantic-lax-coercion-vs-strict-mode)
    - [`3.6` 다형성 O(1) 디스패치: 일반 Union의 트랩과 Discriminated Union](#pydantic-discriminated-union-dispatch)
    - [`3.9` 검증 파이프라인 실행 순서와 모델 설정 (model_validator & ConfigDict)](#pydantic-model-validator-and-configdict)
    - [`4.2` 대량 배치 처리와 TypeAdapter 모듈 레벨 캐싱](#pydantic-batch-typeadapter-caching)
  - 구획 4. SQLAlchemy 2.0 비동기 ORM(greenlet)과 연관 로딩 (`4.5 → 5.7`)
    - [`4.5` [Bridge 3] 멘탈 모델 브리지: Prisma/TypeORM → SQLAlchemy 2.0](#sqlalchemy-2-uow-and-greenlet-bridge)
    - [`4.8` SQLAlchemy 2.0 기반 모델: 선언형 매핑, Unit of Work, greenlet 브리지](#sqlalchemy-declarative-mapping-and-uow)
    - [`5.1` MissingGreenlet 예외 원인과 해결 3원칙](#missing-greenlet-causes-and-rules)
    - [`5.4` AsyncSession 동시 공유 금지와 태스크별 세션 격리](#async-session-per-task-isolation)
    - [`5.7` 1:N 연관 로딩 전략: selectinload vs joinedload](#sqlalchemy-selectinload-vs-joinedload)
  - 구획 5. 비동기 트랜잭션·행 잠금과 Alembic 무중단 스키마 진화 (`6.0 → 6.9`)
    - [`6.0` [Bridge 4] 멘탈 모델 브리지: Prisma/Knex → SQLAlchemy 트랜잭션 & Alembic](#sqlalchemy-transactions-and-alembic-bridge)
    - [`6.3` 비동기 트랜잭션 경계(`session.begin`)와 행 잠금(`with_for_update`)](#session-begin-and-with-for-update)
    - [`6.6` Alembic 비동기 실행 브리지(`run_sync`)와 메타데이터 임포트 함정](#alembic-async-run-sync-and-metadata)
    - [`6.9` `autogenerate` 맹점과 무중단 Expand-Contract 마이그레이션](#autogenerate-blindspots-and-expand-contract)
- Part 2. ASGI 서버·FastAPI 수명주기, 실시간 스트리밍, 비동기 통합 검증
  - 구획 6. ASGI 서버 모델, FastAPI 실행 경로와 수명주기·DI (`7.2 → 8.2`)
    - [`7.2` [Bridge 5] 멘탈 모델 브리지: Node HTTP / NestJS → ASGI / FastAPI](#asgi-fastapi-vs-node-http-nestjs)
    - [`7.4` ASGI 3-튜플 인터페이스와 Uvicorn 멀티 워커 아키텍처](#asgi-3-tuple-and-uvicorn-workers)
    - [`7.7` `async def` vs `def` 실행 경로 분기와 AnyIO 40-스레드풀 경계](#async-def-vs-def-anyio-threadpool)
    - [`8.0` 애플리케이션 수명주기(`lifespan`): 리소스 초기화와 역순 드레이닝](#fastapi-lifespan-init-and-drain)
    - [`8.2` 요청 수명주기(`Depends` `yield`): 종료 타이밍(`scope`), 예외 전파, 캐싱](#depends-yield-scope-and-exception-flow)
  - 구획 7. 실시간 SSE 스트리밍, 비동기 브로커와 프로덕션 프로브 (`8.4 → 9.0`)
    - [`8.4` [Bridge 6] 멘탈 모델 브리지: 실시간 취소 전파 · 브로커 분리 · 프로브](#sse-cancellation-broker-and-probes)
    - [`8.6` 실시간 SSE 스트리밍과 클라이언트 이탈 시 업스트림 취소 전파](#sse-streaming-and-client-disconnect)
    - [`8.8` 인메모리 BackgroundTasks의 한계와 비동기 브로커(FastStream) 분리](#background-tasks-vs-faststream-broker)
    - [`9.0` 프로덕션 관측·제어 프로브 3종 분리 (/healthz, /readyz, /metrics)](#healthz-readyz-metrics-probes)
  - 구획 8. pytest-asyncio 비동기 통합 테스트와 상태 완전 격리 (`9.2 → 10.0`)
    - [`9.2` [Bridge 7] 멘탈 모델 브리지: Jest/Supertest → pytest-asyncio / httpx](#pytest-asyncio-httpx-vs-supertest)
    - [`9.4` pytest Fixture 실행 모델: 시그니처 주입, yield Teardown, 스코프 계층](#pytest-fixture-yield-and-scopes)
    - [`9.6` 이벤트 루프 스코프 불일치(Future attached to a different loop)와 정렬 전략](#event-loop-scope-mismatch-alignment)
    - [`9.8` app.dependency_overrides 메커니즘과 테스트 간 오염 차단 규율](#dependency-overrides-isolation)
    - [`10.0` 완결 아키텍처: 인메모리 ASGITransport와 create_savepoint 롤백 격리](#asgi-transport-and-savepoint-rollback)
- 부록 A. 단일 요청의 전 계층 관통 흐름 (0.0 → 10.0 타임라인)
- 부록 B. 전 계층 규율 통합 레퍼런스 코드
- 부록 C. 프로덕션 증상 기반 역추적 치트시트

---

# Part 1. CPython 비동기 런타임, 스키마 검증, SQLAlchemy 데이터 계층

## 구획 1. Python 런타임·문법·타입 어노테이션 최소 기반 (`0.0 → 1.2`)

---

<a id="cpython-object-model-vs-js-ts"></a>
### `0.0` [Bridge 0] 멘탈 모델 브리지: JS/TS(Node.js) → Python 3.11+(CPython)

Node.js와 TypeScript에 익숙한 개발자가 Python 백엔드 코드를 읽을 때 겪는 가장 큰 혼란은 문법의 생소함이 아니라 **동일해 보이는 키워드(`import`, `async`, 타입 선언, 예외 처리)가 런타임에서 완전히 다른 시점과 규칙으로 동작한다는 점**에서 비롯됩니다. 이후 다룰 비동기 이벤트 루프, Pydantic 검증기, SQLAlchemy 세션, FastAPI 의존성 주입은 모두 아래 네 가지 런타임 특성 위에 구축되어 있습니다.

| 개념 영역 | JavaScript / TypeScript (Node.js) | Python 3.11+ (CPython) | 후속 구획 핵심 연결 지점 |
| :--- | :--- | :--- | :--- |
| **모듈 & 바인딩** | ESM 정적 분석 후 평가, 암시적/동적 `this` 바인딩 | `import` 시 최상위 코드 순차 실행(`sys.modules` 캐싱), 명시적 `self`·`cls` | `TypeAdapter` 모듈 캐싱, Alembic 메타데이터 누락 방지 |
| **리소스 수명주기** | 수동 `try / finally` (또는 TS 5.2 `using`) | `with` / `async with` 프로토콜 및 `yield` 제너레이터 컨텍스트 | `aclosing`, DB 트랜잭션, ASGI `lifespan`, `Depends` |
| **코루틴 & 예외** | 호출 즉시 실행되는 Eager `Promise`, 단일 `Error` 계층 | `await` 전까지 멈춰 있는 지연(Cold) 코루틴, `BaseException` 분리 및 `except*` | `TaskGroup` 구조적 취소, SSE 연결 종료 감지 |
| **타입 시스템** | 컴파일 시 완전 소거(Type Erasure) → 런타임 검증용 Zod 별도 작성 | 런타임 객체(`__annotations__`)로 잔존 → 프레임워크가 직접 스키마 컴파일 | Pydantic v2 `pydantic-core` 컴파일, FastAPI DI 해석 |

---

<a id="python-module-binding-and-decorators"></a>
### `0.3` 모듈 실행 모델, 명시적 바인딩(cls/self), 데코레이터

TypeScript에서는 인터페이스나 클래스를 선언하는 것과 런타임 로직을 실행하는 것이 분리되어 있습니다. 반면 Python에는 정적 선언과 컴파일 타임의 타입 소거·정적 바인딩 단계가 따로 존재하지 않으며, `class`와 `def`조차 런타임에 실행되어 메모리 객체를 생성하는 **실행문(Executable Statement)**입니다. 이 실행 시점을 오해하면 요청마다 무거운 객체를 재컴파일하거나, 반대로 임포트되지 않은 모듈의 클래스가 레지스트리에서 통째로 누락되는 장애를 겪게 됩니다.

이러한 동작을 제어하는 CPython의 핵심 메커니즘은 세 가지입니다.

1. **모듈 싱글톤과 임포트 즉시 실행:** Python 인터프리터가 `import app.schemas`를 처음 만나는 순간, 해당 파일의 최상위(Top-level) 코드를 위에서 아래로 1회 실행하고 결과 모듈 객체를 프로세스 전역 딕셔너리인 `sys.modules`에 캐싱합니다. 이후 다른 파일에서 같은 모듈을 임포트하면 재실행 없이 캐시된 참조만 반환합니다.
   * **무거운 초기화의 1회 격리:** 모듈 최상단에 선언한 객체는 워커 프로세스 기동 시 딱 한 번만 만들어집니다. 뒤에서 다룰 Pydantic `TypeAdapter`의 Rust 스키마 컴파일을 함수 내부가 아닌 모듈 최상단에 두어 재사용하는 원리가 바로 이것입니다.
   * **사이드 이펙트 등록 패턴:** ORM 모델 클래스가 상속을 통해 전역 메타데이터 레지스트리에 자신을 등록하려면 **그 파일이 최소 한 번은 `import`되어 실행되어야 합니다**. Alembic 마이그레이션에서 모델 파일을 임포트하지 않으면 테이블이 없다고 오판해 `DROP TABLE`을 생성하는 이유가 여기에 있습니다.
2. **명시적 `self`와 `@classmethod`(`cls`):** Python 메서드는 첫 번째 인자로 바인딩 대상을 명시적으로 받습니다. 인스턴스가 이미 생성된 뒤 호출되는 일반 메서드는 `self`를 받고, **인스턴스가 만들어지기 전**에 클래스 차원에서 동작하는 팩토리나 전처리기는 `@classmethod` 데코레이터와 함께 클래스 객체 자체인 `cls`를 첫 인자로 받습니다. Pydantic에서 원시 딕셔너리를 정규화하는 `mode="before"` 검증기가 `@classmethod`(`cls`)를 강제하고, 인스턴스 생성 후 불변식을 검사하는 `mode="after"` 검증기가 `self`를 받는 이유가 이 객체 생성 시점 차이 때문입니다.
3. **데코레이터(`@`)와 인자 언패킹(`*args`, `**kwargs`):** `@decorator` 문법은 함수를 정의하는 즉시 `fn = decorator(fn)`으로 교체(래핑)하는 문법적 설탕입니다. 이때 래퍼 함수가 원본 함수의 어떤 위치 인자(`*args`, 튜플)와 키워드 인자(`**kwargs`, 딕셔너리)도 투명하게 전달할 수 있도록 언패킹 연산자를 조합합니다.

실무에서 이 실행 모델과 데코레이터 규약을 놓치면 다음과 같은 장애와 트레이드오프에 부딪힙니다.

* **가변 기본 인자(Mutable Default Argument) 함정:** `def append_tag(tag: str, tags: list[str] = []):`처럼 기본값에 리스트나 딕셔너리를 넣으면, JS와 달리 함수 호출 시마다 새 리스트가 만들어지지 않고 **모듈 임포트(함수 정의) 시점에 딱 한 번 만들어진 동일 리스트 객체가 모든 요청 간에 공유되어 데이터가 오염**됩니다. 기본값은 반드시 불변 값(`None`)으로 두고 본문에서 초기화해야 합니다.
* **커스텀 데코레이터의 `@functools.wraps` 누락:** `@wraps(fn)` 없이 `*args, **kwargs` 래퍼를 씌우면 원본 함수의 파라미터 이름과 타입 어노테이션이 가려집니다. 이후 FastAPI가 함수 시그니처를 읽어 쿼리 파라미터나 DI를 주입할 때 `*args, **kwargs`를 쿼리 문자열로 오인해 API 스키마가 깨집니다.

```python
from collections.abc import Callable
from functools import wraps
from typing import ParamSpec, TypeVar

P = ParamSpec("P")
R = TypeVar("R")

# 모듈 최상위 코드: 프로세스 내 최초 import 시 단 1회만 실행됨
REGISTRY: dict[str, type] = {}

def register_handler(name: str) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """정의 시점(Import time)에 함수를 래핑하는 데코레이터"""
    def decorator(fn: Callable[P, R]) -> Callable[P, R]:
        @wraps(fn)  # 원본 함수의 이름·시그니처·타입 메타데이터 보존 (FastAPI DI 필수)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            return fn(*args, **kwargs)
        return wrapper
    return decorator

class PayloadEnvelope:
    def __init__(self, kind: str, data: dict[str, object]) -> None:
        self.kind = kind
        self.data = data

    @classmethod
    def from_raw(cls, raw: dict[str, object]) -> "PayloadEnvelope":
        # 인스턴스 생성 전: cls를 통해 생성자를 호출해 인스턴스 반환
        kind = str(raw.get("kind", "unknown"))
        return cls(kind=kind, data=raw)

    def is_valid(self) -> bool:
        # 인스턴스 생성 후: self로 확정된 속성에 접근
        return bool(self.data)
```

---

<a id="deterministic-with-async-with-yield"></a>
### `0.6` 결정적 리소스 관리 프로토콜 (with / async with & yield)

Node.js에서는 DB 트랜잭션, 커넥션 체크아웃, HTTP 스트림 해제를 다룰 때 개발자가 매번 호출부마다 `try { ... } finally { await client.release(); }`를 직접 작성해야 합니다. 이 방식은 수동 정리 코드가 비즈니스 로직과 분리되고 누락 위험을 안고 있어, 중첩 리소스가 늘어나거나 조기 `return`/`throw`가 섞이면 정리 순서가 꼬이거나 해제 코드가 빠져 커넥션 풀 고갈로 직결됩니다.

Python은 이 문제를 언어 차원의 컨텍스트 프로토콜과 제너레이터 결합으로 해결합니다.

1. **컨텍스트 매니저 프로토콜 (`with` / `async with`):** 블록 진입 시 `__enter__`(비동기는 `await __aenter__`)를 호출해 리소스를 반환하고, 블록을 **어떤 이유로든(정상 완료, `return`, `break`, 예외 발생) 빠져나갈 때 반드시 `__exit__`(`await __aexit__`) 실행을 언어 차원에서 보장**합니다. 이때 블록 내부에서 발생한 예외 타입·인스턴스·트레이스백이 `__exit__`의 인자로 자동 전달되어 성공 시 커밋, 예외 시 롤백 분기를 캡슐화할 수 있습니다.
2. **제너레이터 `yield`의 양방향 수명주기 제어:** JS에서도 `function*`과 `yield`가 존재하지만 주로 지연 시퀀스 순회에만 쓰입니다. Python 생태계에서는 `@contextmanager` / `@asynccontextmanager`를 통해 **`yield` 하나만으로 준비(Setup)와 정리(Teardown)를 단일 함수 스코프 안에 묶는 표준 패턴**을 전방위로 사용합니다.
   * `yield resource` **이전 코드**: 블록 진입 시(`__aenter__`) 실행되는 초기화 구간입니다.
   * `yield resource` **지점**: 호출자 블록(또는 FastAPI 엔드포인트, `pytest` 테스트 함수)에 리소스를 건네주고 실행 제어권을 일시 양보합니다. 호출자 내부에서 예외가 터지면 **그 예외가 정확히 이 `yield` 줄에서 다시 발생(Throw-in)**합니다.
   * `yield` **이후(`finally:`) 코드**: 호출자 실행이 끝난 뒤 역순으로 실행되는 결정적 정리(`__aexit__`) 구간입니다.

이 패턴을 구현할 때 가장 치명적인 장애 시나리오는 **`yield` 주변 `except`에서의 예외 삼킴(Swallowing)**입니다. `yield`를 감싼 `except Exception:` 블록에서 롤백이나 로깅만 수행하고 **`raise`로 예외를 다시 던지지 않으면**, Python 컨텍스트 매니저 규약상 "예외가 정상 복구되었다"고 간주됩니다. FastAPI `Depends` 의존성에서 이 실수를 저지르면 핸들러가 던진 `HTTPException(403)`이나 500 에러가 삼켜져 응답 파이프라인이 깨집니다.

```python
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

class FakeDbConnection:
    async def begin(self) -> None: ...
    async def commit(self) -> None: ...
    async def rollback(self) -> None: ...
    async def close(self) -> None: ...

@asynccontextmanager
async def managed_transaction(conn: FakeDbConnection) -> AsyncIterator[FakeDbConnection]:
    await conn.begin()
    try:
        # 1. 호출자에게 conn을 넘기고 대기 (호출자 예외 발생 시 이 줄로 예외가 주입됨)
        yield conn
        # 2. 호출자 블록이 예외 없이 끝났을 때만 도달
        await conn.commit()
    except Exception:
        # 3. 호출자에서 예외 발생 시 롤백 후 반드시 재전파(raise)
        await conn.rollback()
        raise
    finally:
        # 4. 성공·실패·취소 여부와 무관하게 무조건 실행
        await conn.close()

async def transfer_funds(conn: FakeDbConnection) -> None:
    async with managed_transaction(conn) as tx_conn:
        # 이 블록을 벗어나는 즉시 위 제너레이터의 yield 이후 코드가 재개됨
        pass
```

---

<a id="cold-coroutines-and-baseexception-split"></a>
### `0.9` 지연 코루틴(Cold Coroutine)과 예외 계층 분리 (BaseException vs Exception)

JS/TS 개발자가 Python 비동기 코드에서 가장 먼저 내는 버그는 `cleanup_session()` 같은 `async def` 함수를 `await` 없이 호출해 놓고 백그라운드에서 실행될 것이라 믿는 것입니다. 또한 모든 에러가 `Error`를 상속하는 JS 습관대로 최상위 예외를 포괄 포획하면 비동기 태스크 취소 신호가 증발하여 서버가 영구 대기(Hang) 상태에 빠집니다.

이 두 가지 혼선을 피하려면 Python의 코루틴 실행 모델과 이원화된 예외 계층을 함께 이해해야 합니다.

1. **Eager Promise vs Cold Coroutine:**
   * **JavaScript (`async function`):** 호출하는 즉시 동기적으로 함수 본문 첫 줄부터 첫 `await`까지 실행을 시작하고, 진행 중인 작업 핸들인 `Promise`를 반환합니다.
   * **Python (`async def`):** 호출하면 함수 본문을 **단 한 줄도 실행하지 않고** 멈춰 있는 상태 머신인 `Coroutine` 객체만 만들어 반환합니다. 이 객체를 직접 `await`하거나 `asyncio.create_task()` / `tg.create_task()`로 이벤트 루프 스케줄러에 등록해야 비로소 실행됩니다. `await` 없이 버려진 코루틴은 GC 시점에 `RuntimeWarning: coroutine '...' was never awaited` 경고만 남기고 증발합니다.
2. **예외 계층 분리 (`BaseException` vs `Exception`):** Python은 시스템 제어 신호가 일반 비즈니스 에러 처리 로직에 실수로 잡히지 않도록 최상위 예외 트리를 이원화해 두었습니다.

```text
BaseException
 ├── SystemExit / KeyboardInterrupt   (프로세스 종료 신호)
 ├── GeneratorExit                    (제너레이터 close/aclose 정리 신호)
 ├── asyncio.CancelledError           (비동기 태스크 취소 신호 — Python 3.8+부터 분리!)
 └── Exception                        (모든 일반 런타임/애플리케이션 에러의 부모)
      ├── ValueError, TypeError, RuntimeError ...
      └── ExceptionGroup              (동시 태스크 다중 예외 묶음 — Python 3.11+)
```

   따라서 일반 에러 복구용 `except Exception as exc:` 블록은 **`CancelledError`와 `GeneratorExit`를 잡지 않고 안전하게 바깥으로 통과**시킵니다.
3. **다중 동시 예외 묶음(`ExceptionGroup`)과 `except*`:** 여러 비동기 태스크를 병렬 실행할 때 동시에 두 개 이상의 태스크가 서로 다른 예외(`ValueError`, `TimeoutError`)로 실패할 수 있습니다. Python 3.11+는 이를 유실 없이 `ExceptionGroup` 트리로 묶어 던지며, 호출부는 `except* ValueError as eg:` 문법을 사용해 묶음 속에서 특정 타입의 예외들만 골라 분기 처리합니다.

실무에서 가장 주의해야 할 장애 시나리오는 **`except BaseException:` 또는 빈 `except:`로 인한 취소 먹통**입니다. 코루틴이나 SSE 스트리밍 제너레이터 안에서 모든 예외를 잡겠다고 `except BaseException:`(또는 타입을 생략한 `except:`)을 쓰고 `raise`하지 않으면, 부모 `TaskGroup`이나 클라이언트 연결 종료가 보낸 `CancelledError`가 삼켜집니다. 그 결과 형제 태스크 취소를 기다리는 부모 스코프가 영구 데드락에 빠지거나 끊어진 클라이언트를 향해 GPU 추론이 끝까지 계속됩니다.

```python
import asyncio

async def worker_job(name: str, should_fail: bool) -> str:
    try:
        await asyncio.sleep(0.05)
        if should_fail:
            raise ValueError(f"{name}: invalid payload")
        return f"{name}: ok"
    except Exception as exc:
        # 비즈니스 에러만 포착됨 — asyncio.CancelledError는 여기를 거치지 않고 통과함
        raise RuntimeError(f"job failed: {exc}") from exc
    except asyncio.CancelledError:
        # 취소 시 별도 정리가 필요할 때만 명시 포착 후 반드시 재전파(raise)!
        raise

async def run_batch() -> None:
    try:
        # ExceptionGroup 예시: 동시 발생한 여러 예외를 부분 매칭(except*)으로 처리
        raise ExceptionGroup("batch errors", [ValueError("bad id"), TimeoutError("db slow")])
    except* ValueError as val_eg:
        # val_eg.exceptions 튜플에 ValueError 인스턴스들만 담김
        print(f"handled validation errors: {len(val_eg.exceptions)}")
    except* TimeoutError as time_eg:
        print(f"handled timeouts: {len(time_eg.exceptions)}")
```

---

<a id="runtime-annotations-and-annotated"></a>
### `1.2` 런타임에 살아남는 타입 어노테이션 (__annotations__와 Annotated)

TypeScript에서는 `interface CreateOrderDto { amount: number }`를 아무리 정교하게 작성해도 JS로 트랜스파일되는 순간 타입 정보가 모두 소거됩니다. 결국 런타임 HTTP 입력 검증이나 ORM 매핑을 위해 Zod 스키마나 클래스 데코레이터를 중복 작성하고 `z.infer<typeof Schema>`로 역추출하는 우회로(이중 관리, DRY 위반)를 써야 합니다.

반면 Python은 타입 정보를 런타임 객체로 유지해 정적 검사와 런타임 구동을 하나의 선언으로 통합합니다.

1. **`__annotations__` 런타임 인트로스펙션:** Python의 타입 힌트(`x: int`, `def f(a: str) -> bool:`)는 CPython 인터프리터 자체는 실행 중 강제 검사하지 않지만, **소거하지 않고 클래스나 함수 객체의 `__annotations__` 딕셔너리에 실제 Python 타입 객체 참조로 고스란히 보관**합니다.
   * Pydantic v2는 클래스 정의 시점에 이 `__annotations__`를 순회해 Rust로 작성된 고속 검증기(`pydantic-core`) 트리를 생성합니다.
   * FastAPI는 라우트 함수의 `__annotations__`를 `inspect` 모듈로 읽어 경로 변수인지, JSON 바디(Pydantic 모델)인지, 하위 DI 함수(`Depends`)인지를 판별해 실행 계획을 조립합니다.
2. **현대 Python(3.10~3.12+) 표준 타입 표현:** 과거 `typing.List`, `typing.Optional`, `typing.Union` 대신 내장 컬렉션 제네릭과 파이프(`|`) 연산자를 기본으로 사용합니다.
   * **유니온 및 Nullable:** `int | str`, `User | None` (`Optional[User]`와 동일)
   * **리터럴 상수 타입:** `Literal["card", "bank"]` — TS 문자열 리터럴 유니온(`"card" | "bank"`)과 동일하며, 런타임 태그 분기(Discriminated Union)의 키로 활용됩니다.
   * **추상 인터페이스 제네릭 (`collections.abc`):** 함수 반환/인자 타입에 구체 구현체 대신 `AsyncIterator[str]`, `Callable[[int], Awaitable[str]]`처럼 프로토콜 인터페이스를 명시합니다.
3. **`Annotated[T, metadata, ...]` (정적 타입과 런타임 메타데이터의 결합):** 정적 타입 체커(`mypy`, `pyright`)에게는 첫 번째 인자인 순수 타입 `T`로만 보이게 유지하면서, 두 번째 인자부터 **프레임워크가 런타임에 읽어 쓸 추가 규칙 객체**를 부착하는 표준 컨테이너입니다. 예를 들어 `Annotated[CardEvent | BankEvent, Field(discriminator="kind")]`나 `Annotated[AsyncSession, Depends(get_db)]`처럼 기본값 자리를 더럽히지 않고 검증 규칙과 DI 설정을 타입 자체에 선언적으로 결합합니다.

다만 타입 어노테이션이 런타임에 남기 때문에 **순환 임포트(Circular Import)와 타입 평가 시점 충돌**이라는 트레이드오프가 발생합니다. Python 타입 어노테이션은 런타임에 즉시 평가되므로, `models/user.py`가 `Order` 타입을 쓰기 위해 `models/order.py`를 임포트하고 `order.py`도 `User`를 임포트하면 두 모듈 중 아직 초기화가 덜 끝난 쪽에서 `ImportError`가 발생합니다. 정적 타입 검사에만 필요한 상호 참조는 `from typing import TYPE_CHECKING` 블록 안에 가두거나 문자열 전방 참조(`"Order"`)를 사용해 런타임 임포트 고리를 끊어야 합니다.

```python
from typing import Annotated, Literal, get_args, get_origin, get_type_hints
from dataclasses import dataclass

@dataclass(frozen=True)
class MaxLen:
    limit: int

# 정적 타입 체커에게는 str이지만, 런타임에는 MaxLen(20) 메타데이터가 함께 보존됨
Username = Annotated[str, MaxLen(20)]
Role = Literal["admin", "member"]

class CreateUserSpec:
    username: Username
    role: Role
    nickname: str | None = None

# 프레임워크(Pydantic / FastAPI)가 클래스 초기화 시점에 수행하는 인트로스펙션 원리
hints = get_type_hints(CreateUserSpec, include_extras=True)
username_hint = hints["username"]

assert get_origin(username_hint) is Annotated
base_type, *metadata = get_args(username_hint)
assert base_type is str and metadata[0] == MaxLen(20)
```

---

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **모듈 실행·초기화** | `import` 시 최상위 코드가 단 1회 실행되어 `sys.modules`에 캐싱됨 | 요청 핸들러 함수 내부에서 무거운 어댑터·스키마·클라이언트를 매번 생성해 요청당 재컴파일·재연결 오버헤드 누적 (또는 모델 미임포트 시 마이그레이션 누락) | 모듈 최상위 싱글톤 또는 앱 `lifespan` 초기화로 1회 격리 |
| **리소스 수명주기** | `with` / `async with` 및 `yield` 프로토콜로 조기 `return`/`break`/예외 시에도 `__exit__` / `__aexit__` 자동 실행 | 호출부마다 수동 `try / finally` 작성 시 해제 누락으로 커넥션 풀 고갈, 또는 `yield` 주변 `except`에서 `raise` 누락 시 HTTP 예외 삼킴 | `@asynccontextmanager` 기반 `async with` 컨텍스트 매니저로 결정적 해제(`__aexit__`) 및 `raise` 재전파 보장 |
| **코루틴·예외 계층** | `async def`는 `await` 전까지 멈춘 지연(Cold) 코루틴을 반환하며, `CancelledError`·`GeneratorExit`는 `Exception`이 아닌 `BaseException` 상속 | `except:` 또는 `except BaseException:` 사용 시 `CancelledError`·`GeneratorExit`를 삼켜 `TaskGroup` 데드락·스트리밍 리소스 누수 유발 | 일반 비즈니스 예외 포착·로깅에는 `except Exception as exc:`(필요 시 `except*`)만 사용해 상위 취소 제어권 보존 |
| **타입·메타데이터** | 타입 힌트가 컴파일 후에도 `__annotations__`에 런타임 객체로 남아 프레임워크가 직접 인트로스펙션 수행 | 런타임과 분리된 주석·전역 래퍼 남발로 검증·DI 이중 관리 발생, 또는 상호 타입 임포트로 순환 임포트 `ImportError` 발생 | `Annotated[T, Field(...)]` / `Annotated[T, Depends(...)]`로 정적 타입 체커 호환성 유지 및 런타임 인트로스펙션 일원화 (`TYPE_CHECKING`으로 순환 고리 차단) |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Python에서 `except Exception:`과 `except BaseException:`의 실무적 차이는 무엇인가요?**
>   **A.** Python 3.8+부터 `asyncio.CancelledError`는 `Exception`이 아닌 `BaseException`을 직접 상속하므로, `except BaseException:`(또는 빈 `except:`)으로 예외를 잡고 재전파하지 않으면 비동기 태스크 취소와 제너레이터 종료(`GeneratorExit`) 신호가 삼켜져 `TaskGroup` 데드락이나 스트리밍 리소스 누수를 유발합니다.
> * **Q. JS의 `async` 함수 호출과 Python의 `async def` 함수 호출은 실행 시점이 어떻게 다른가요?**
>   **A.** JS `async` 함수는 호출 즉시 첫 `await` 지점까지 Eager하게 실행되지만, Python `async def`는 호출 시 아무 코드도 실행하지 않은 지연(Cold) 코루틴 객체만 반환하며 반드시 `await`하거나 이벤트 루프 태스크로 스케줄링해야 상태 머신이 구동됩니다.
> * **Q. `@asynccontextmanager`(또는 `yield` 기반 의존성)에서 `yield`를 `try/except`로 감쌀 때 주의할 점은 무엇인가요?**
>   **A.** 호출자 블록에서 발생한 예외가 `yield` 지점으로 주입되므로, 정리나 롤백을 수행한 뒤 반드시 `raise`로 예외를 재전파해야 상위 에러 핸들러와 HTTP 상태 코드 응답이 정상 동작합니다.
> * **Q. TypeScript와 달리 Pydantic이나 FastAPI가 별도 코드 생성(Codegen) 없이 타입 선언만으로 런타임 검증과 DI를 수행하는 원리는 무엇인가요?**
>   **A.** Python은 타입 힌트를 컴파일 타임에 지우지 않고 객체의 `__annotations__` 메타데이터로 런타임 메모리에 남기므로, 프로세스 시작(모듈 임포트) 시점에 프레임워크가 이를 읽어 검증 트리와 DI 실행 그래프를 미리 빌드할 수 있습니다.

---

## 구획 2. CPython GIL과 asyncio 이벤트 루프·구조적 동시성 (`1.5 → 2.7`)

---

<a id="cpython-gil-and-asyncio-vs-v8"></a>
### `1.5` [Bridge 1] 멘탈 모델 브리지: 단일 스레드 V8 → CPython GIL과 asyncio

Node.js(V8 + libuv)와 Python(`CPython` + `asyncio`)은 모두 **"단일 스레드 이벤트 루프 위에서 논블로킹 I/O를 멀티플렉싱한다"**는 표면적 구조를 공유합니다. 그러나 한 꺼풀 아래의 메모리 모델과 코루틴 수명주기 규약은 정반대에 가까우며, Node.js의 감각을 그대로 가져오면 이벤트 루프 멈춤, 고아 태스크 누수, 커넥션 풀 고갈로 직결됩니다.

구획 2에서 다룰 4가지 런타임 동시성 메커니즘과 JS/TS 생태계의 1:1 대응 관계는 다음과 같습니다.

| 동시성 영역 | Node.js / TypeScript (V8 + libuv) | Python 3.11+ (`CPython` + `asyncio`) | 실무 핵심 차이점 |
| :--- | :--- | :--- | :--- |
| **스레드 & CPU 격리** | 스레드 간 힙 메모리 격리 (`Worker Threads` 메시지 패싱) | 프로세스 내 힙 공유 + **GIL**로 바이트코드 동시 실행 잠금 | 순수 Python CPU 연산은 스레드풀이 아닌 **별도 프로세스(`ProcessPoolExecutor`)**로 격리해야 함 |
| **병렬 대기 & 취소** | `Promise.all` (하나 실패 시 형제 Promise 자동 취소 없음) | `asyncio.gather`(레거시) → **`asyncio.TaskGroup`** | `TaskGroup`은 스코프 탈출 전 형제 태스크 자동 취소·대기 및 `ExceptionGroup` 수집을 강제함 |
| **요청 컨텍스트 전파** | `AsyncLocalStorage` (`node:async_hooks`) | **`contextvars.ContextVar`** (불변 HAMT 스냅샷) | `create_task` 및 `to_thread` 경계는 자동 전파되나, 수동 `set` 시 `reset(token)` 원복 필수 |
| **비동기 스트림 중단** | `for await...of` 중 `break` 시 `iterator.return()` 즉시 호출 | `async for` 중 `break` 시 **`aclose()` 자동 호출 안 됨** | **`async with contextlib.aclosing()`** 없이는 GC 시점까지 소켓·DB 커넥션 반납이 지연됨 |

---

<a id="gil-offloading-to-thread-vs-process-pool"></a>
### `1.8` GIL과 asyncio 블로킹 격리 경계 (to_thread vs ProcessPoolExecutor)

Node.js에서 `fs.readFileSync`나 무거운 암호화 루프를 메인 스레드에서 돌리면 전체 서버가 멈추듯, 단일 OS 스레드에서 동작하는 `asyncio` 이벤트 루프 안에서 동기 HTTP 클라이언트(`requests.get`), `time.sleep`, 동기 DB 드라이버를 직접 호출하면 워커 프로세스 전체의 동시 요청과 헬스체크가 즉시 정지합니다.

여기서 JS 개발자가 흔히 겪는 두 번째 함정이 **CPython의 GIL(Global Interpreter Lock)**입니다. Node.js의 `Worker Threads`는 독립된 V8 인스턴스를 띄워 JS CPU 연산을 병렬화할 수 있지만, CPython은 여러 OS 스레드가 동일한 객체 힙과 참조 카운트(Reference Count)를 공유하는 대신 **한 시점에 단 하나의 스레드만 Python 바이트코드를 실행하도록 전역 락(GIL)을 강제**합니다. 따라서 이벤트 루프를 멈추는 두 가지 서로 다른 블로킹의 성격이 **I/O 대기**인지 **순수 Python CPU 연산**인지에 따라 오프로딩 대상을 엄격히 분리해야 합니다.

`asyncio` 런타임에서 작업 성격에 따른 스케줄링과 GIL 상호작용 메커니즘은 세 갈래로 나뉩니다.

* **이벤트 루프 단일 스레드 협력적 스케줄링:** `asyncio`는 논블로킹 소켓과 OS I/O 멀티플렉싱(`epoll`/`kqueue`)을 단일 스레드에서 폴링하며, 실행 중인 코루틴이 명시적으로 `await`를 만날 때만 이벤트 루프에 제어권을 양보합니다.
* **동기 블로킹 I/O → `asyncio.to_thread()` (스레드풀):** 파일 읽기, `time.sleep`, 동기 소켓/DB 드라이버 같은 C 레벨 시스템 콜은 OS 커널 응답을 기다리는 동안 **GIL을 해제(Release)**합니다. 따라서 `asyncio.to_thread()`(내부적으로 `ThreadPoolExecutor` 사용, FastAPI/Starlette에서는 `anyio.to_thread.run_sync` 대응)로 워커 스레드에 넘기면 이벤트 루프 스레드는 GIL을 즉시 넘겨받아 다른 요청 코루틴을 막힘없이 처리합니다.
* **순수 Python CPU 바운드 → `ProcessPoolExecutor` (프로세스풀):** 해시 계산, 대규모 텍스트 파싱, 복잡한 루프처럼 순수 Python 바이트코드만 계속 실행하는 작업은 워커 스레드에 넘겨도 **그 워커 스레드가 GIL을 계속 움켜쥐고 놓지 않습니다**. 결과적으로 메인 이벤트 루프 스레드와 워커 스레드가 GIL을 두고 경합(컨보이 현상)하며 루프 지연이 치솟으므로, `loop.run_in_executor(ProcessPoolExecutor(), ...)`를 통해 독립된 GIL과 주소 공간을 가진 별도 OS 프로세스로 격리해야 합니다.

실무에서 스레드풀과 프로세스풀의 경계를 잘못 설정했을 때 발생하는 대표 장애와 트레이드오프는 다음과 같습니다.

* **`async def` 내부 동기 호출로 인한 전면 마비:** 비동기 엔드포인트 깊은 곳에서 레거시 동기 SDK를 단 하나라도 직접 호출하면, 해당 I/O가 끝날 때까지 같은 워커 프로세스의 수백 개 인플라이트 요청과 Liveness 프로브가 함께 멈춥니다.
* **`ProcessPoolExecutor` 무분별 남용과 직렬화 병목:** 프로세스 간 통신(IPC)은 인자와 반환값을 모두 `pickle`로 직렬화·역직렬화해야 하며 워커 프로세스만큼 메모리가 복제됩니다. 만약 CPU 연산이 순수 Python이 아니라 **내부에서 GIL을 해제하는 C/Rust 네이티브 확장(`NumPy`, `PyTorch`, `pydantic-core` Rust 등)**이라면 프로세스 분리 오버헤드 없이 `asyncio.to_thread()` 스레드풀만으로 멀티코어 병렬 처리가 가능합니다.

```python
import asyncio
from concurrent.futures import ProcessPoolExecutor
import time

def sync_disk_or_legacy_io(path: str) -> str:
    # C/OS 레벨 대기 중 GIL이 해제되므로 스레드풀 오프로딩에 적합
    time.sleep(0.05)
    return f"loaded:{path}"

def cpu_heavy_python_loop(n: int) -> int:
    # 순수 Python 바이트코드 연속 실행으로 GIL을 점유하므로 프로세스 분리 필수
    return sum(i * i for i in range(n))

async def handle_hybrid_work(process_pool: ProcessPoolExecutor) -> tuple[str, int]:
    loop = asyncio.get_running_loop()
    # 두 작업을 이벤트 루프 블로킹 없이 병렬 스케줄링
    io_future = asyncio.to_thread(sync_disk_or_legacy_io, "/tmp/payload.bin")
    cpu_future = loop.run_in_executor(process_pool, cpu_heavy_python_loop, 2_000_000)

    data, digest = await asyncio.gather(io_future, cpu_future)
    return data, digest
```

---

<a id="structural-concurrency-taskgroup"></a>
### `2.1` 구조적 동시성: asyncio.gather의 한계와 TaskGroup (Python 3.11+)

여러 마이크로서비스나 쿼리를 병렬 호출할 때 JS의 `Promise.all([p1, p2])`에 대응하는 전통적 API는 `asyncio.gather(t1, t2)`였습니다. 하지만 `gather(..., return_exceptions=False)`는 첫 번째 태스크가 예외를 던지는 즉시 호출자에게 예외를 올려보낼 뿐, **여전히 실행 중인 나머지 형제 태스크들을 자동으로 취소하지 않고 백그라운드에 방치**하는 고아 태스크(Orphan Task) 문제를 안고 있습니다.

이렇게 주인을 잃은 고아(Orphan/Zombie) 태스크는 타임아웃이 날 때까지 DB 커넥션이나 외부 소켓을 계속 점유하며, 뒤늦게 그 태스크마저 예외로 죽으면 호출 스택이 이미 사라져 `Task exception was never retrieved` 경고만 찍힌 채 예외가 유실됩니다.

Python 3.11+에 도입된 `asyncio.TaskGroup`은 **태스크의 수명이 반드시 코드 블록(`async with`)의 스코프 안에 갇히도록 강제**하는 구조적 동시성(Structured Concurrency) 상태 머신입니다.

1. **완료·취소 배리어(`__aexit__`):** `async with asyncio.TaskGroup() as tg:` 블록 안에서 `tg.create_task()`로 생성된 모든 자식 태스크는 블록을 빠져나갈 때 전수 대기됩니다.
2. **즉각적인 형제 취소 전파:** 자식 태스크 중 하나라도 `CancelledError` 이외의 예외로 실패하면, `TaskGroup`은 즉시 미완료 상태인 모든 형제 태스크에 `.cancel()`을 호출해 `CancelledError`를 주입하고 **형제들의 리소스 정리(`finally`)가 완전히 끝날 때까지 기다린 뒤** 블록을 종료합니다.
3. **유실 없는 `ExceptionGroup` 래핑:** 취소 과정 중에 다른 태스크에서도 예외가 발생하더라도 삼키지 않고 모두 묶어 `ExceptionGroup`으로 던지며, 구획 1에서 살펴본 `except*` 문법으로 예외 타입별 분기 처리를 지원합니다.

다만 **`CancelledError` 삼킴으로 인한 영구 대기(Hang)** 위험은 반드시 점검해야 합니다. 구획 1(`0.9`)에서 강조했듯, 자식 코루틴 내부에서 `except BaseException:`으로 `CancelledError`를 잡아먹고 `raise`하지 않거나(또는 취소 핸들러 안에서 무한 재시도를 돌면), `TaskGroup.__aexit__`가 형제 태스크의 종료를 영원히 기다리며 요청 전체가 데드락에 빠집니다. 외부 `asyncio.timeout()`과 결합할 때도 모든 하위 코루틴은 `CancelledError`를 투명하게 통과시켜야 합니다.

```python
import asyncio

async def fetch_upstream(service: str, fail: bool = False) -> str:
    try:
        await asyncio.sleep(0.2)
        if fail:
            raise RuntimeError(f"{service} upstream 503")
        return f"{service}:ok"
    except asyncio.CancelledError:
        # 형제 태스크 실패 또는 외부 타임아웃 시 소켓/커넥션 정리 후 반드시 재전파!
        raise

async def aggregate_order_view() -> list[str]:
    try:
        # 외부 타임아웃과 TaskGroup 결합: 0.5초 초과 또는 단일 실패 시 전체 즉시 취소·정리
        async with asyncio.timeout(0.5), asyncio.TaskGroup() as tg:
            orders_task = tg.create_task(fetch_upstream("orders", fail=False))
            pay_task = tg.create_task(fetch_upstream("payments", fail=True))
        return [orders_task.result(), pay_task.result()]
    except* RuntimeError as eg:
        # pay_task 실패 시 orders_task 취소 완료를 보장한 뒤 여기로 진입
        reasons = [str(e) for e in eg.exceptions]
        raise RuntimeError(f"upstream aggregation failed: {reasons}") from eg
```

---

<a id="contextvars-isolation-in-asyncio"></a>
### `2.4` 실행 컨텍스트 격리 전파 (contextvars.ContextVar)

분산 추적용 `trace_id`, `request_id`, 멀티테넌트 식별자를 모든 서비스·리포지토리 함수 인자로 끌고 다니지 않기 위해 Node.js에서는 `AsyncLocalStorage`를 사용합니다. 만약 전통적인 멀티스레드 웹 서버(WSGI) 습관대로 Python의 스레드 로컬 저장소(`threading.local`)를 `asyncio`에서 쓰면 단일 스레드 교차 실행 환경에서 치명적인 데이터 오염이 일어납니다. 수백 개의 비동기 요청 코루틴이 **단 하나의 OS 스레드 ID를 공유하며 `await` 지점마다 교차 실행**되기 때문에, 요청 A가 기록한 `request_id` 위에 요청 B의 값이 그대로 덮어씌워집니다.

`contextvars.ContextVar`는 물리적 OS 스레드가 아니라 **논리적 비동기 실행 흐름** 단위로 상태를 격리하고 전파합니다.

* **불변 HAMT 기반 `O(1)` 스냅샷:** 내부 `contextvars.Context` 매핑은 불변 자료구조인 HAMT(Hash Array Mapped Trie)로 구현되어 있어, 현재 컨텍스트 전체를 복사하는 `copy_context()` 연산이 `O(1)`에 가깝게 수행됩니다.
* **태스크 및 스레드풀 자동 바인딩:** `asyncio.create_task()`(및 `tg.create_task()`)는 호출되는 그 순간의 컨텍스트 스냅샷을 복사해 새 `Task._context`에 저장하고, 이벤트 루프가 해당 태스크를 `step()`으로 재개할 때마다 그 컨텍스트를 활성화합니다. 나아가 `asyncio.to_thread()` 역시 내부적으로 `contextvars.copy_context().run(...)`으로 워커 함수를 감싸 호출하므로, 비동기 코루틴에서 스레드풀 동기 함수로 넘어가는 경계에서도 값이 오염 없이 이어집니다.

`ContextVar` 사용 시 컨텍스트 누수나 유실이 발생하는 두 가지 경계도 함께 주의해야 합니다.

* **`reset(token)` 누락:** 미들웨어나 데코레이터에서 `ctx_var.set()`만 호출하고 `finally: ctx_var.reset(token)`을 빠뜨리면, 상위 실행 컨텍스트를 공유하는 후속 로직에 이전 요청의 식별자가 잔류할 수 있습니다.
* **장기 실행 백그라운드 큐(`asyncio.Queue`) 경계 단절:** `ContextVar`는 **태스크가 생성되는 시점**의 스냅샷을 상속합니다. 따라서 앱 시작(`lifespan`) 시점에 미리 띄워 둔 백그라운드 워커 코루틴에 `asyncio.Queue`로 작업 메시지만 밀어 넣으면, 워커는 요청 컨텍스트가 아닌 **앱 부팅 시점의 빈 기본값(`"-"`)**을 보게 됩니다. 큐를 거치는 비동기 파이프라인에서는 메시지 페이로드(봉투)에 `trace_id`를 명시적으로 실어 나르고 워커 측에서 다시 `set`/`reset`해야 합니다.

```python
import asyncio
from contextvars import ContextVar

# 모듈 최상위에 기본값과 함께 불변 키 선언
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

def sync_audit_writer(action: str) -> str:
    # 워커 스레드 내부에서도 호출 시점 코루틴의 Context 스냅샷이 그대로 조회됨
    return f"[req={request_id_var.get()}] {action}"

async def request_middleware_entry(incoming_req_id: str) -> str:
    # 변경 전 상태를 가리키는 Token 획득
    token = request_id_var.set(incoming_req_id)
    try:
        return await asyncio.to_thread(sync_audit_writer, "order_validated")
    finally:
        # 태스크/컨텍스트 재사용 오염을 막기 위해 반드시 이전 상태로 원복
        request_id_var.reset(token)
```

---

<a id="async-generator-leak-and-aclosing"></a>
### `2.7` 비동기 제너레이터의 조기 종료 누수와 contextlib.aclosing

JS/TS 개발자에게 가장 직관에 반하는 Python 비동기 함정이 바로 **비동기 제너레이터(`async def ... yield`)의 조기 중단**입니다. JavaScript에서는 `for await (const chunk of stream)` 루프 도중 `break`나 예외로 빠져나가면 런타임이 즉시 `await stream.return()`을 자동 호출해 제너레이터 내부의 `finally` 블록을 그 자리에서 실행합니다.

반면 **Python의 `async for` 문법은 루프를 `break`로 중도 탈출해도 비동기 제너레이터의 `aclose()`를 자동으로 호출하지 않습니다**. 그 결과 제너레이터 내부 `try / finally`에 작성해 둔 HTTP 스트림 종료나 DB 커넥션 반납 코드가 실행되지 않은 채 허공에 멈춰 버립니다.

왜 일반 동기 제너레이터에서는 없던 문제가 비동기 제너레이터에서만 치명적인 리소스 누수로 번지는지 내부 원리를 살펴보면 다음과 같습니다.

* **동기 소멸자(`__del__`)의 한계:** 일반 동기 제너레이터(`def ... yield`)는 루프를 빠져나와 객체 참조 카운트가 `0`이 되는 즉시 CPython의 동기 소멸자가 `close()`를 호출해 `finally`를 정리합니다. 하지만 비동기 제너레이터의 `finally:` 블록 안에는 `await http_client.aclose()`나 `await conn.close()`처럼 **이벤트 루프 스케줄링이 필요한 `await` 표현식**이 들어 있을 수 있어, C 레벨 동기 소멸자(`__del__`) 내부에서 직접 실행할 방법이 없습니다.
* **비결정적 GC 위임과 루프 종료 에러:** 결국 닫히지 않은 비동기 제너레이터는 가비지 컬렉터(GC)가 수거할 때까지 방치되었다가 `sys.get_asyncgen_hooks().finalizer`를 통해 뒤늦게 이벤트 루프에 `aclose()` 태스크로 등록됩니다. 만약 GC가 돌기 전에 대량의 요청이 몰리면 커넥션이 고갈되고, 테스트나 워커 종료로 이벤트 루프가 먼저 닫힌 뒤 GC가 돌면 `RuntimeError: Event loop is closed` 에러를 뿜으며 소켓이 영구 누수됩니다.
* **`contextlib.aclosing`을 통한 결정적 정리:** 소비 측에서 `async with contextlib.aclosing(agen) as gen:`으로 비동기 제너레이터를 감싸면, `break`나 예외로 블록을 나가는 즉시 `__aexit__`가 `await gen.aclose()`를 실행합니다. 이때 멈춰 있던 `yield` 지점으로 `GeneratorExit`가 주입되면서 `finally` 블록의 비동기 리소스 해제가 **지연 없이 즉시 완주**됩니다.

실무에서 **커넥션 풀 고갈로 인한 전면 타임아웃(`TimeoutError`)**은 이 지점에서 빈번히 발생합니다. LLM 응답의 첫 몇 토큰만 검사해 가드레일로 차단하거나, DB 대용량 스트리밍 커서에서 조건에 맞는 첫 N건만 찾고 `break`하는 코드에서 `aclosing`을 빠뜨리면 미반환 커넥션이 순식간에 풀 상한(예: 10~20개)을 채워 서비스 전체가 풀 대기 `TimeoutError`로 마비됩니다. 따라서 비동기 제너레이터를 직접 순회하는 모든 호출부는 빠짐없이 `aclosing()`으로 감싸는 것을 팀 코딩 표준으로 강제해야 합니다.

```python
import asyncio
from collections.abc import AsyncIterator
from contextlib import aclosing

async def stream_llm_tokens() -> AsyncIterator[str]:
    # 외부 스트리밍 HTTP 커넥션 또는 DB 서버 커서 획득 가정
    stream_open = True
    try:
        for i in range(100):
            await asyncio.sleep(0.01)
            yield f"token-{i}"
    finally:
        # aclosing으로 감싸야만 break 직후 이 블록의 실행이 즉시 보장됨
        await asyncio.sleep(0.001)  # 예: await upstream_response.aclose()
        stream_open = False

async def preview_first_three_tokens() -> list[str]:
    preview: list[str] = []
    # 비동기 제너레이터를 직접 소비할 때는 무조건 aclosing으로 수명주기를 묶는다
    async with aclosing(stream_llm_tokens()) as token_gen:
        async for token in token_gen:
            preview.append(token)
            if len(preview) == 3:
                break  # 빠져나가는 즉시 __aexit__ -> await token_gen.aclose() 실행
    return preview
```

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **레거시 동기 I/O 호출 (`requests`, 파일 읽기)** | C/OS 레벨 I/O 대기 중 GIL이 해제되므로 가벼운 스레드풀로 오프로딩 가능 | `async def` 내 직접 호출 시 이벤트 루프 전체 마비, `ProcessPoolExecutor` 남용 시 불필요한 `pickle` IPC·메모리 복제 오버헤드 | **`asyncio.to_thread()`**로 스레드풀에 위임해 이벤트 루프 블로킹 회피 |
| **순수 Python 대량 CPU 연산 (해싱, 파싱 루프)** | 순수 Python 바이트코드 연속 실행으로 워커 스레드도 GIL을 계속 점유 | `asyncio.to_thread()`(`ThreadPoolExecutor`)에 넘기면 이벤트 루프와 GIL 경합(컨보이 현상) 발생 | **`loop.run_in_executor(ProcessPoolExecutor, ...)`**로 별도 프로세스에 메모리·GIL 격리 (단, GIL을 푸는 C/Rust 확장은 스레드풀 사용) |
| **다수 비동기 코루틴 병렬 실행 및 실패 제어** | `async with` 블록 스코프 내 자식 태스크 전수 대기 + 실패 시 형제 태스크 즉시 취소 및 `ExceptionGroup` 수집 | `asyncio.gather()`는 단일 실패 시 형제 태스크를 방치해 고아 태스크 누수 및 예외 유실 발생 | **`async with asyncio.TaskGroup() as tg:`**로 고아 태스크와 예외 유실을 구조적으로 차단 |
| **요청 단위 Trace ID / 인증 컨텍스트 암시적 전파** | 불변 HAMT 기반 `O(1)` 컨텍스트 스냅샷을 `create_task`·`to_thread` 경계에 자동 전파 | `threading.local()` 사용 시 단일 스레드 코루틴 교차 실행 오염, `reset(token)` 누락 시 잔류, `asyncio.Queue` 장기 워커는 부팅 시점 빈 값 조회 | **`contextvars.ContextVar`** + `try/finally reset(token)` 적용 (큐 파이프라인은 메시지에 추적 헤더 직접 전달) |
| **비동기 제너레이터(`async for`) 소비 및 조기 중단** | `async for`는 `break` 시 `aclose()`를 자동 호출하지 않으며 `await`가 포함된 `finally`는 동기 `__del__`에서 즉시 실행 불가 | 맨몸 `async for x in agen:`에서 `break`·예외 시 GC까지 커넥션 반납이 지연되어 커넥션 풀 고갈(`TimeoutError`) 및 `Event loop is closed` 누수 발생 | **`async with contextlib.aclosing(agen):`**로 즉시 `await agen.aclose()` 실행 및 커넥션 반납 강제 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. CPU 바운드 작업을 `asyncio.to_thread()`로 워커 스레드에 넘겼는데도 왜 이벤트 루프 응답 속도가 함께 느려지나요?**
>   **A.** 순수 Python 바이트코드 연산은 워커 스레드에서도 CPython GIL을 계속 점유하기 때문에, 메인 이벤트 루프 스레드가 소켓 이벤트를 처리하려 할 때 GIL 획득 대기(컨보이 현상)에 걸리므로 `ProcessPoolExecutor`로 프로세스를 분리해야 합니다.
> * **Q. `asyncio.gather` 대신 `asyncio.TaskGroup`을 도입했을 때 기존 예외 처리 코드에서 반드시 함께 점검해야 할 위험 요소는 무엇인가요?**
>   **A.** 하위 코루틴이 `except BaseException:` 등으로 `asyncio.CancelledError`를 포착한 뒤 재전파(`raise`)하지 않고 삼키면, 형제 태스크 실패나 타임아웃 시 `TaskGroup`이 취소를 완결하지 못해 `__aexit__`에서 영구 대기(Hang)합니다.
> * **Q. 미들웨어에서 `ContextVar`에 저장한 `request_id`가 `asyncio.to_thread` 내부에서는 잘 읽히는데, 앱 부팅 시 띄워 둔 `asyncio.Queue` 백그라운드 워커에서는 왜 빈 값으로 나오나요?**
>   **A.** `ContextVar`는 `create_task`나 `to_thread`가 **호출되는 시점**의 컨텍스트 스냅샷을 복사해 바인딩하므로, 부팅 시 생성된 장기 워커 태스크는 부팅 당시의 빈 컨텍스트를 가지고 있어 큐 메시지에 직접 추적 헤더를 담아 전달해야 합니다.
> * **Q. 동기 제너레이터와 달리 비동기 제너레이터를 `async for` 도중 `break`하면 왜 리소스 누수가 발생하나요?**
>   **A.** `async for`는 `break` 시 `aclose()`를 자동 호출하지 않으며, 비동기 제너레이터의 `finally`에는 `await` 코루틴이 포함될 수 있어 참조 카운트가 0이 되는 동기 소멸자(`__del__`) 시점에 즉시 실행할 수 없기 때문에 반드시 `contextlib.aclosing`으로 결정적 종료를 강제해야 합니다.

---

## 구획 3. Pydantic v2 검증 파이프라인과 배치 직렬화 성능 (`3.0 → 4.2`)

---

<a id="pydantic-v2-rust-core-vs-zod"></a>
### `3.0` [Bridge 2] 멘탈 모델 브리지: Zod 스키마 → Pydantic v2(pydantic-core)

TypeScript 백엔드(NestJS, tRPC, Express + Zod)에서는 컴파일 후 타입이 소거되므로 런타임 검증을 위해 `z.object({...})` 스키마를 별도로 선언하고 `JSON.parse()`가 만든 JS 객체를 V8 루프에서 순회하며 검증합니다. 반면 Pydantic v2는 구획 1.4에서 다룬 **런타임 타입 어노테이션(`__annotations__`)**을 클래스 정의 시점에 읽어 **Rust로 작성된 `pydantic-core` 검증·직렬화 트리**로 컴파일합니다.

특히 Zod의 기본 동작(엄격한 타입 일치)을 기대하고 Pydantic을 그대로 쓰면 암묵적 형변환과 유니온 매칭 방식의 차이로 인해 심각한 데이터 변조나 지연 시간 급증을 겪게 됩니다.

| 검증·직렬화 영역 | TypeScript + Zod (`V8` 런타임) | Python 3.11+ + Pydantic v2 (`pydantic-core` Rust) | 실무 핵심 차이점 |
| :--- | :--- | :--- | :--- |
| **기본 타입 강제 변환** | 기본 Strict (`z.number()`는 `"123"` 거부, 변환 시 `z.coerce` 명시) | 기본 **`lax` 모드** (`"123" -> 123`, `1 -> True` 암묵적 변환 허용) | 결제·권한 등 민감 경계에는 반드시 `strict=True` 또는 `Strict*` 명시가 필요합니다 |
| **JSON 파싱 파이프라인** | `JSON.parse()`로 JS 객체 생성 후 Zod 검증 (2단계 할당) | `model_validate_json()`으로 **Rust 내부에서 바이트 직접 파싱·검증** | 중간 Python `dict` 할당을 건너뛰어 메모리와 GIL 점유를 최소화합니다 |
| **다형성 유니온 분기** | `z.union`(`O(N)`) vs `z.discriminatedUnion`(`O(1)`) | `A \| B`(`O(N)` + `lax` 오매칭 위험) vs **`Field(discriminator=...)`** | 일반 `Union`은 앞선 후보에 `lax` 변환으로 잘못 매칭되어 필드가 잘릴 수 있습니다 |
| **잉여 필드 & 배열 처리** | 기본 `strip` (미정의 키 제거), `z.array(Schema)` | 기본 `extra="ignore"` (요청 DTO는 **`extra="forbid"`** 권장), **`TypeAdapter`** | `TypeAdapter(list[T])`는 생성 시 Rust 스키마를 컴파일하므로 모듈 싱글톤 캐싱이 필수입니다 |

---

<a id="pydantic-lax-coercion-vs-strict-mode"></a>
### `3.3` 입력 경계 무결성: 기본 lax 강제 변환의 함정과 strict=True

Zod의 `z.number()`나 `z.boolean()`에 익숙한 개발자는 Pydantic 모델에 `amount: int`나 `is_admin: bool`을 선언하면 문자열 `"100"`이나 숫자 `1`이 들어왔을 때 `422 Validation Error`가 발생할 것이라 예상합니다. 그러나 Pydantic v2의 기본 검증 모드는 최대한 입력을 목표 타입으로 맞춰 주는 **`lax`(느슨한 강제 변환) 모드**입니다.

`lax` 모드에서는 `"123" -> 123`, `1 -> True`, 문자열 `"true"`/`"1"`/`"off" -> bool`, 정수 호환 실수(`1.0 -> 1`), `"2025-01-01" -> date` 같은 암묵적 변환이 에러 없이 통과됩니다. 그 결과 API 바디에서 클라이언트가 실수나 악의로 `"100"`이나 `True`를 보냈을 때 각각 `100`이나 `1`로 조용히 둔갑하여 정밀도 손실, 금융 원장 단위 오류, 인가 플래그 우회 장애를 일으킵니다.

Pydantic v2의 검증 엔진인 Rust `pydantic-core`는 스키마 빌드 시점에 생성된 `SchemaValidator` 트리에서 입력 소스와 엄격도 설정에 따라 서로 다른 변환 규칙을 적용합니다.

* **`lax` 대 `strict` 검증 테이블 분리:** `ConfigDict(strict=True)`를 모델에 선언하거나 개별 필드에 `StrictInt`, `StrictBool`, `StrictStr`을 지정하면 암묵적 형변환 테이블을 비활성화하고 정확한 런타임 타입 일치를 강제합니다.
* **Python 객체(`model_validate`) vs JSON 바이트(`model_validate_json`)의 `strict` 차이:** `model_validate({"x": "123"}, strict=True)`는 이미 파싱된 Python `dict`를 검사하므로 `str`을 `int_type` 오류로 즉시 거부합니다. 반면 JSON 포맷 자체에는 네이티브 `datetime`, `UUID`, 고정소수점 `Decimal` 리터럴이 존재하지 않기 때문에, `model_validate_json(..., strict=True)`으로 검증할 때는 ISO-8601 날짜 문자열(`"2025-01-01T00:00:00Z"`)이나 문자열로 표현된 정밀 숫자(`"10.50" -> Decimal`)가 `strict=True` 상태에서도 안전하게 허용됩니다.

단, 모든 입력 경계에 무조건 `strict=True`를 전역 적용하면 오히려 정상 요청이 깨지는 곳이 생깁니다. HTTP 프로토콜의 전달 매체 특성에 따라 경계를 이원화해야 합니다.

* **문자열 기반 경계(`lax` 유지):** HTTP Query Parameter(`?limit=20&active=true`), Path 변수, Header, 환경 변수(`pydantic-settings`)는 와이어 위에서 본질적으로 모두 문자열(`str`)로 전달되므로 `lax` 변환이 필수적입니다.
* **구조화된 페이로드 경계(`strict` 강제):** JSON Request Body, 그중에서도 결제 금액(`Decimal`), 수량(`StrictInt`), 권한·실행 스위치(`StrictBool`) 필드는 반드시 `strict=True` 또는 필드별 `Strict*` 타입으로 방어해야 합니다.

```python
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt, ValidationError

class TransferRequest(BaseModel):
    # 모델 전체에 strict 검증 활성화 + 미정의 오타 필드 원천 차단
    model_config = ConfigDict(strict=True, extra="forbid")

    account_id: StrictInt
    dry_run: StrictBool
    amount: Decimal  # 부동소수점(float) 오차 방지를 위한 고정소수점

# 1. JSON 바이트 직접 검증: JSON에 없는 Decimal은 문자열 "10.50" 표현이 strict에서도 허용됨
req = TransferRequest.model_validate_json(
    b'{"account_id": 42, "dry_run": false, "amount": "10.50"}'
)

# 2. 부정확한 타입 차단: JSON이라도 dry_run: "true"(문자열)나 amount: 10.50(이진 float)은 거부됨
try:
    TransferRequest.model_validate(
        {"account_id": "42", "dry_run": 1, "amount": Decimal("10.50")}
    )
except ValidationError as exc:
    # str -> int 변환 및 int -> bool 변환 모두 strict 모드에서 차단 (error_count == 2)
    assert exc.error_count() == 2
```

---

<a id="pydantic-discriminated-union-dispatch"></a>
### `3.6` 다형성 O(1) 디스패치: 일반 Union의 트랩과 Discriminated Union

결제 수단별 웹훅이나 LLM Tool Call 결과처럼 모양이 다른 여러 스키마를 하나의 필드로 받을 때 흔히 `payload: CardPaid | BankPaid | CryptoPaid`(일반 `Union`)로 선언하곤 합니다. 하지만 일반 `Union`은 런타임에 순차 검증 비용(`O(N)`)과 `lax` 결합 시 발생하는 침묵 데이터 손실을 포함해 세 가지 심각한 문제를 일으킵니다.

1. **`O(N)` 순차 시도 오버헤드:** 일치하는 모델을 찾을 때까지 첫 번째 후보부터 차례로 검증을 시도합니다. 후보가 10개이고 마지막 모델이 정답이면 앞선 9번의 실패 검증과 에러 객체 할당을 매 요청마다 반복합니다.
2. **검증 에러 폭주:** 입력이 잘못되어 모든 후보가 실패하면 10개 후보 모델 각각의 실패 사유가 전부 `ValidationError`에 누적되어 클라이언트가 원인을 파악하기 어렵습니다.
3. **잘못된 브랜치 매칭과 필드 유실:** 앞쪽 후보 모델과 공통 필드가 많고 `lax` 변환이 켜져 있으면, 뒤쪽 모델로 갔어야 할 데이터가 앞쪽 모델로 억지 매칭된 뒤 고유 필드가 `extra="ignore"`에 의해 조용히 잘려 나가는 치명적 데이터 손실 버그가 발생합니다.

이를 해결하기 위해 각 하위 모델에 `kind: Literal["card"]` 같은 고유 리터럴 태그 필드를 두고 `Annotated[CardPaid | BankPaid, Field(discriminator="kind")]`(복잡한 계산이 필요하면 `Discriminator(callable)`)로 선언하면 검증 메커니즘이 완전히 달라집니다.

* **빌드 시점 해시 룩업 테이블 생성:** `pydantic-core`가 스키마를 컴파일할 때 모든 유니온 멤버가 고유한 `Literal` 태그를 가졌는지 정합성을 검증하고 `tag_value -> SchemaValidator` 해시 맵을 구축합니다.
* **`O(1)` 단일 브랜치 실행 및 OpenAPI 연동:** 런타임에는 입력 딕셔너리에서 태그 필드(`"kind"`) 값만 먼저 읽어 해시 맵에서 단 하나의 대상 스키마만 찾아 실행합니다. 실패 시에도 해당 브랜치의 정확한 에러만 반환하며, FastAPI 문서화 시 표준 OpenAPI `discriminator` 스키마가 자동 생성됩니다.

트레이드오프 측면에서 `discriminator="kind"`로 묶인 유니온 멤버 중 단 하나라도 `kind: Literal[...]` 필드를 빠뜨리거나 동일한 리터럴 값을 중복 선언하면 모듈 임포트 시점에 스키마 빌드 에러가 발생하여 컴파일 타임에 가까운 시점에 결함을 드러냅니다. 반면 외부 레거시 페이로드처럼 단일 리터럴 필드가 없고 필드 존재 유무로 타입을 갈라야 하는 경우에는 함수형 `Discriminator(callable)`를 사용해 태그 키를 계산해 줄 수 있습니다.

```python
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field

class CardPaid(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["card"]
    last4: str

class BankPaid(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["bank"]
    iban: str

# 태그 필드 'kind' 기준 O(1) 해시 디스패치 유니온 정의
PaymentEvent = Annotated[
    CardPaid | BankPaid,
    Field(discriminator="kind"),
]

class WebhookEnvelope(BaseModel):
    event_id: str
    payload: PaymentEvent

envelope = WebhookEnvelope.model_validate_json(
    b'{"event_id": "evt_01", "payload": {"kind": "bank", "iban": "DE8937040044"}}'
)
assert isinstance(envelope.payload, BankPaid)
```

---

<a id="pydantic-model-validator-and-configdict"></a>
### `3.9` 검증 파이프라인 실행 순서와 모델 설정 (model_validator & ConfigDict)

단일 필드의 타입 검사만으로는 실무 DTO의 요구사항을 모두 처리할 수 없습니다. 레거시 중첩 JSON(`{"range": {"start_day": 1, "end_day": 5}}`)의 껍질을 벗겨 평탄화하는 구조 정규화는 **필드 검증이 돌기 전**에 개입해야 하고, `start_day <= end_day`처럼 두 필드의 대소 관계를 비교하는 교차 필드 불변식 검증은 **모든 필드가 이미 정확한 타입(`int`)으로 변환된 후**에 개입해야 합니다. 또한 클라이언트의 카멜케이스 오타(`isActive`)가 조용히 무시되거나 ORM 엔티티를 응답 모델로 읽지 못하는 경계 문제도 함께 제어해야 합니다.

Pydantic v2의 단일 모델 검증 파이프라인은 엄격한 단계별 순서로 실행됩니다.

1. **`@model_validator(mode="before")` (`@classmethod`):** 아직 인스턴스가 생성되기 전이므로 구획 1.1에서 본 `@classmethod`(`cls, data: Any`) 형태로 선언하며, 원시 입력(`dict` 또는 임의 객체)의 구조를 정규화해 다음 단계로 넘깁니다.
2. **필드 단위 검증 (`field_validator` & Core Schema):** 개별 필드마다 `before` → Rust 코어 타입 검증/강제 변환(`inner`) → `after` 순서로 검증을 완료합니다(전후를 모두 감싸려면 `mode="wrap"`으로 `handler(value)` 호출 제어 가능).
3. **인스턴스 할당 및 `@model_validator(mode="after")` (인스턴스 메서드):** 모든 필드 타입이 확정된 `self` 인스턴스를 받아 필드 간 불변식(Invariant)을 검사하고 **반드시 `return self`로 인스턴스를 반환**합니다.
4. **`ConfigDict` 입출력 경계 제어:** `from_attributes=True`(구 v1의 `orm_mode`)를 켜면 `dict` 키 조회뿐 아니라 SQLAlchemy ORM 엔티티처럼 객체 속성(`getattr(obj, field)`)에서도 값을 추출해 DTO를 조립합니다. `extra="forbid"`를 켜면 스키마에 정의되지 않은 잉여 키가 들어왔을 때 기본 동작인 무시(`"ignore"`) 대신 `extra_forbidden` 에러를 던집니다.

실무 장애와 트레이드오프 관점에서는 다음 두 가지를 반드시 통제해야 합니다.

* **`mode="before"`에서의 원본 딕셔너리 직접 변이(In-place Mutation):** `mode="before"` 내부에서 `data.pop("secret")`처럼 입력 `dict`를 직접 수정하면, 호출자(테스트 픽스처나 상위 미들웨어)가 재사용하려던 원본 딕셔너리 상태가 훼손되어 추적하기 어려운 사이드 이펙트 버그가 발생합니다. 반드시 얕은 복사본을 만들거나 비파괴적으로 새 딕셔너리를 구성해 반환해야 합니다.
* **방향별 `extra` 정책 분리:** PATCH 업데이트나 권한 변경 요청 DTO에 기본값 `extra="ignore"`를 그대로 두면, 프론트엔드가 `is_active: False` 대신 오타인 `isActive: False`를 보냈을 때 서버가 아무 변경 없이 `200 OK`를 반환하는 침묵 장애가 발생합니다. 따라서 **우리가 통제하는 인바운드 요청 DTO는 `extra="forbid"`**로 잠그고, **외부 서드파티 API나 웹훅 응답을 파싱하는 모델은 상대측 필드 추가에 깨지지 않도록 `extra="ignore"`**로 열어 두는 것이 표준입니다.

```python
from pydantic import BaseModel, ConfigDict, model_validator

class DateRangeFilter(BaseModel):
    # 요청 오타 키 차단(forbid) + ORM 객체 속성 읽기 허용(from_attributes)
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    start_day: int
    end_day: int

    @model_validator(mode="before")
    @classmethod
    def unwrap_envelope(cls, data: object) -> object:
        # 원본 dict 변이(Mutation) 부작용을 막기 위해 새 참조 반환 또는 비파괴적 추출 수행
        if isinstance(data, dict) and "range" in data:
            return dict(data["range"])
        return data

    @model_validator(mode="after")
    def validate_day_order(self) -> "DateRangeFilter":
        # start_day, end_day가 모두 int로 검증 완료된 상태에서 불변식 확인
        if self.start_day > self.end_day:
            raise ValueError("start_day must be <= end_day")
        return self
```

---

<a id="pydantic-batch-typeadapter-caching"></a>
### `4.2` 대량 배치 처리와 TypeAdapter 모듈 레벨 캐싱

메시지 브로커에서 수천 건의 이벤트 배열(`[{"ts": 1, ...}, ...]`)을 한 번에 수신하거나 대량 조회 결과를 JSON 배열로 직렬화할 때, 최상위 구조가 `BaseModel`이 아닌 `list[MetricPoint]`나 `dict[str, MetricPoint]`, `TypedDict`인 경우가 많습니다.

이때 `json.loads(raw)`로 거대한 Python 리스트/딕셔너리를 먼저 만든 뒤 `[MetricPoint.model_validate(item) for item in raw_list]`처럼 Python `for` 루프를 돌면 중간 객체 할당과 Python-Rust 경계 왕복 오버헤드가 누적됩니다. 이를 피하려고 `TypeAdapter(list[MetricPoint])`를 썼더라도, **요청 핸들러 함수 내부에서 매번 `TypeAdapter`를 새로 생성하면 오히려 응답 지연 시간(p99)이 수배~수십 배 폭증**하는 병목이 생깁니다.

`TypeAdapter`의 성능 특성은 **초기화(컴파일) 비용**과 **실행 비용**의 극단적 비대칭에 있습니다.

* **비싼 초기화(Rust 스키마 컴파일):** `TypeAdapter(list[MetricPoint])`가 호출될 때마다 Pydantic은 구획 1.4에서 본 Python 제네릭 타입 어노테이션 트리를 재귀 순회하여 `CoreSchema`를 동적으로 조립하고, 이를 다시 Rust `SchemaValidator`와 `SchemaSerializer` 인스턴스로 컴파일합니다. 이 작업은 마이크로초에서 수 밀리초의 CPU 시간을 소모합니다.
* **초고속 일괄 실행(Zero-dict Rust 파이프라인):** 반대로 구획 1.1의 원리대로 **모듈 최상위에 단 1회 생성해 둔 `TypeAdapter` 싱글톤**을 재사용해 `validate_json(raw_bytes)`와 `dump_json(items)`를 호출하면, 중간 Python `dict` 생성 없이 Rust 네이티브 루프 안에서 UTF-8 JSON 바이트 파싱·검증·직렬화가 한 번에 끝납니다. 이 구간은 순수 Python 바이트코드 루프를 돌지 않으므로 이벤트 루프 블로킹 비용도 극적으로 줄어듭니다.

프로덕션 환경에서는 핸들러 내부 `TypeAdapter` 인스턴스화로 인한 이벤트 루프 지연을 가장 경계해야 합니다. FastAPI 엔드포인트나 Kafka/RabbitMQ 컨슈머 함수 안에 `adapter = TypeAdapter(list[Event])` 한 줄을 넣어 두면 초당 수백 요청이 들어올 때마다 스키마 트리를 반복 컴파일하며 CPU 코어(GIL)를 점유해 전체 워커의 p99 레이턴시가 치솟습니다. 따라서 모든 `TypeAdapter`는 반드시 모듈 최상위 상수나 클래스 속성으로 1회만 생성해 캐싱해야 합니다.

```python
from pydantic import BaseModel, ConfigDict, TypeAdapter

class MetricPoint(BaseModel):
    model_config = ConfigDict(strict=True)
    ts: int
    value: float

# 모듈 import 시점에 단 1회만 CoreSchema 분석 및 Rust Validator/Serializer 컴파일 수행
METRIC_BATCH_ADAPTER: TypeAdapter[list[MetricPoint]] = TypeAdapter(list[MetricPoint])

def ingest_and_repack_metrics(raw_json_bytes: bytes) -> bytes:
    # 함수 내부에서 TypeAdapter를 절대 재생성하지 않고 모듈 싱글톤을 재사용
    # json.loads() 중간 dict 할당 없이 Rust 경계에서 바이트 직접 검증 및 직렬화
    points = METRIC_BATCH_ADAPTER.validate_json(raw_json_bytes)
    return METRIC_BATCH_ADAPTER.dump_json(points)
```

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **민감 JSON Body (`strict` & `Decimal`)** | `strict=True`로 암묵적 형변환 테이블을 비활성화하고 `Decimal`로 고정소수점 연산 보장 | 기본 `lax` 모드와 `float` 금액 사용 시 `"100" -> 100`, `1 -> True` 변조 및 부동소수점 오차 발생 | 결제 금액·권한 플래그 등 민감 JSON Body에 **`ConfigDict(strict=True)`**(또는 `Strict*`) + **`Decimal`** 적용 |
| **문자열 기반 HTTP 경계 (`Query`/`Header`)** | 와이어 위에서 문자열(`str`)로만 유입되므로 `lax` 모드의 숫자·불리언 변환 허용 필요 | HTTP Query / Header / 환경 변수 파싱에 전역 `strict=True`를 강제 적용해 정상 요청 차단 | 문자열 기반 경계에는 **기본 `lax` 모드 유지** (JSON Body 경계와 이원화) |
| **다형성 스키마 (`Discriminated Union`)** | 빌드 시 태그 `Literal` 해시 맵을 구축해 런타임 `O(1)` 단일 브랜치만 실행 | 일반 `A \| B \| C` (`Union`) 사용 시 `O(N)` 순차 실패, `lax` 오매칭으로 고유 필드 유실 | 웹훅·이벤트·Tool Call에 **`Annotated[A \| B, Field(discriminator="kind")]`** 적용 |
| **인바운드 DTO 잉여 키 (`extra` 정책)** | `extra="forbid"`로 미정의 키 유입 시 `extra_forbidden` 검증 실패 유도 | 클라이언트 인바운드 생성/수정(PATCH) DTO에 기본 `extra="ignore"` 방치 시 오타(`isActive`)가 `200 OK`로 무시됨 | 인바운드 요청 DTO는 **`ConfigDict(extra="forbid")`**, 외부 API 응답은 `extra="ignore"` 분리 |
| **대량 배열 배치 (`TypeAdapter`)** | 모듈 상수 `TypeAdapter` 싱글톤으로 Rust 스키마 재컴파일을 제거하고 중간 `dict` 없이 바이트 일괄 처리 | 함수 내 `TypeAdapter` 반복 생성 또는 `json.loads` 루프 시 p99 레이턴시 폭증 및 GIL 점유 | **`list[T]`** 검증·직렬화에 **모듈 상수 `TypeAdapter(list[T])`** + `validate_json` / `dump_json` 사용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `ConfigDict(strict=True)`를 켰는데도 `model_validate_json()`에서 문자열 날짜(`"2025-01-01T00:00:00Z"`)나 문자열 `Decimal("10.50")`이 에러 없이 통과하는 이유는 무엇인가요?**
>   **A.** JSON 스펙에는 날짜(`datetime`), `UUID`, 고정소수점(`Decimal`) 전용 네이티브 리터럴 타입이 없기 때문에, `pydantic-core`가 Python 객체(`model_validate`)와 JSON(`model_validate_json`)의 `strict` 허용 테이블을 분리하여 JSON 파싱 시에는 표준 문자열 표현을 정식 입력으로 인정하기 때문입니다.
> * **Q. 다형성 모델에서 `discriminator` 없이 일반 `Union`을 썼을 때 성능 저하 외에 어떤 데이터 정합성 버그가 터질 수 있나요?**
>   **A.** 앞쪽에 배치된 후보 모델이 공통 필드를 가지고 있을 경우 `lax` 형변환으로 잘못 매칭에 성공해 버리고, 원래 뒤쪽 모델에만 있던 고유 필드들은 기본 설정인 `extra="ignore"`에 의해 에러 없이 삭제되는 데이터 유실 장애가 발생합니다.
> * **Q. `@model_validator(mode="before")`와 `mode="after"`의 시그니처 및 용도 차이는 무엇인가요?**
>   **A.** `mode="before"`는 인스턴스 생성 전 원시 입력(`cls, data`)을 받아 중첩 껍질 해제 등 구조를 정규화하는 `@classmethod`이며(원본 `dict` 직접 변이 금지), `mode="after"`는 모든 필드의 타입 검증이 끝난 `self` 인스턴스에서 필드 간 불변식을 검증한 뒤 `self`를 반환하는 인스턴스 메서드입니다.
> * **Q. SQLAlchemy ORM 엔티티를 FastAPI 응답 DTO로 반환할 때 필요한 Pydantic 설정과 주의할 다음 단계의 함정은 무엇인가요?**
>   **A.** 객체 속성(`getattr`) 읽기를 허용하는 `ConfigDict(from_attributes=True)`가 필요하며, 직렬화 도중 아직 메모리에 로딩되지 않은 ORM 연관 관계 속성에 접근하면 비동기 세션에서 즉시 `MissingGreenlet` 500 장애가 발생하므로(이 내부 메커니즘을 바로 다음 구획에서 다룹니다) 주의해야 합니다.

---

## 구획 4. SQLAlchemy 2.0 비동기 ORM(greenlet)과 연관 로딩 (`4.5 → 5.7`)

---

<a id="sqlalchemy-2-uow-and-greenlet-bridge"></a>
### `4.5` [Bridge 3] 멘탈 모델 브리지: Prisma/TypeORM → SQLAlchemy 2.0

Prisma에 익숙한 개발자는 DB 클라이언트를 **상태가 없는(Stateless) 쿼리 실행기**로 여깁니다. `prisma.user.findUnique({ include: { orders: true } })`를 호출하면 커넥션 풀에서 잠시 커넥션을 빌려 쿼리를 실행하고 평범한 JS 객체(POJO)를 반환할 뿐, 반환된 객체가 DB 세션과 계속 연결되어 있지 않습니다.

반면 SQLAlchemy 2.0은 **상태를 가진 작업 단위(Unit of Work) 패턴과 영속성 컨텍스트(Identity Map)** 위에서 동작하며, 방대한 동기 ORM 코어를 비동기 드라이버(`asyncpg`)와 잇기 위해 **`greenlet` 실행 컨텍스트 브리지**를 사용합니다. 이 구조적 차이를 모른 채 Prisma처럼 세션을 `Promise.all`(`TaskGroup`)에 공유하거나 엔티티 속성을 무심코 읽으면 런타임 500 장애로 직결됩니다.

| 데이터 계층 영역 | TypeScript + Prisma / TypeORM | Python 3.11+ + SQLAlchemy 2.0 (`AsyncSession`) | 실무 핵심 차이점 |
| :--- | :--- | :--- | :--- |
| **클라이언트 상태 모델** | Stateless 풀 래퍼 (`PrismaClient` 싱글톤을 동시 공유) | **Stateful 작업 단위(`AsyncSession`)** — 단일 커넥션·Identity Map 보유 | 하나의 `AsyncSession`을 동시 코루틴(`gather`/`TaskGroup`) 간에 공유할 수 없습니다 |
| **비동기 실행 아키텍처** | 네이티브 Promise / Rust 쿼리 엔진 위임 | 동기 ORM 코어 + **`greenlet_spawn` 비동기 브리지** | 쿼리 실행 컨텍스트 밖에서 암묵적 I/O(Lazy Loading)가 발생하면 `MissingGreenlet`이 폭발합니다 |
| **커밋 후 엔티티 상태** | 반환된 DTO 메모리에 값 영구 유지 | 기본 `expire_on_commit=True`로 **모든 속성 즉시 만료(Expire)** | 비동기 환경에서는 재조회 에러 방지를 위해 `expire_on_commit=False` 설정이 필수입니다 |
| **연관 관계 로딩(1:N)** | `include` (내부 추가 쿼리) / `leftJoinAndSelect` | **`selectinload`** (`WHERE IN`) vs **`joinedload`** (`LEFT JOIN` + `.unique()`) | 1:N에 `joinedload` 적용 시 카테시안 곱 중복 및 `LIMIT` 페이지네이션 절단 버그가 발생합니다 |

---

<a id="sqlalchemy-declarative-mapping-and-uow"></a>
### `4.8` SQLAlchemy 2.0 기반 모델: 선언형 매핑, Unit of Work, greenlet 브리지

뒤따르는 세 가지 핵심 메커니즘과 코드를 막힘없이 해독하기 위해 반드시 먼저 짚어야 할 SQLAlchemy 2.0의 세 가지 기둥입니다.

1. **타입 안전 선언형 매핑 (`DeclarativeBase` & `Mapped[T]`):** SQLAlchemy 2.0은 구획 1.4에서 본 런타임 타입 어노테이션을 직접 파싱합니다. `Mapped[int]`와 `mapped_column()`으로 컬럼의 정적 타입과 DB 제약을 동시에 선언하며, Nullable 컬럼은 `Mapped[str | None]`으로 표현합니다. 모든 모델 클래스는 `DeclarativeBase`를 상속하며 임포트 시점에 `Base.metadata` 레지스트리에 테이블 스키마를 자동 등록합니다.
2. **Identity Map과 Unit of Work, `Result` 추출:** `AsyncSession`은 한 트랜잭션 안에서 조회한 엔티티를 PK 기준 인메모리 사전(`session.identity_map`)에 보관하여 동일 행의 중복 객체 생성을 막고, 속성 변경 사항(`dirty`/`new`/`deleted`)을 추적하다가 플러시·커밋 시점에 SQL을 일괄 발행합니다. `await session.execute(select(User))`가 반환하는 `Result` 객체는 튜플 행(Row) 스트림이므로, 단일 ORM 엔티티를 꺼낼 때는 `.scalar_one()`(없거나 2개 이상이면 예외) 또는 `.scalar_one_or_none()`, 엔티티 리스트를 꺼낼 때는 `.scalars().all()`을 호출합니다.
3. **왜 `greenlet` 브리지가 존재하는가:** SQLAlchemy의 ORM 내부 계층(객체 조립, 변경 추적, 속성 로더)은 수십만 줄의 동기 Python 콜 스택으로 작성되어 있습니다. 이를 처음부터 끝까지 `async/await`로 복제하는 대신, `await session.execute(...)`를 호출할 때 내부적으로 `greenlet_spawn` 컨텍스트를 열어 동기 ORM 코드를 실행하다가 실제 네트워크 드라이버(`asyncpg`, `aiosqlite`) I/O를 만나는 지점에서만 경량 코루틴(`greenlet`) 스위칭으로 `asyncio` 이벤트 루프에 제어권(`await`)을 양보합니다.

아래 코드는 이후 절에서 공통으로 참조하는 기반 모델 선언 예시입니다.

```python
from sqlalchemy import ForeignKey, String
from sqlalchemy.AsyncAttrs import AsyncAttrs  # 선택적 비동기 속성 접근 믹스인
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(AsyncAttrs, DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    # 암묵적 N+1 및 MissingGreenlet 조기 차단을 위해 lazy="raise" 기본 지정 권장
    orders: Mapped[list["Order"]] = relationship(back_populates="customer", lazy="raise")

class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    customer: Mapped["User"] = relationship(back_populates="orders", lazy="raise")
```

---

<a id="missing-greenlet-causes-and-rules"></a>
### `5.1` MissingGreenlet 예외 원인과 해결 3원칙

전통적인 동기 ORM에서는 아직 로드되지 않은 연관 속성(`user.orders`)을 읽을 때 ORM이 뒤에서 몰래 `SELECT` 쿼리를 날리는 지연 로딩(Lazy Loading)이 동작했습니다. 또한 `session.commit()` 직후에는 트랜잭션 격리 정합성을 위해 기존 객체의 모든 속성을 만료(Expire) 처리하고, 다음에 `user.email`을 읽을 때 다시 `SELECT`를 발행하는 것이 기본값(`expire_on_commit=True`)입니다.

하지만 Python 문법상 단순 속성 접근(`user.orders`, `user.email`)에는 `await` 키워드를 붙일 수 없어, 동기 속성 조회가 숨은 네트워크 I/O를 유발하게 됩니다. 비동기 핸들러 본문에서 이 속성들에 접근하는 순간 SQLAlchemy는 즉시 `MissingGreenlet: greenlet_spawn has not been called` 예외를 던지며 멈춥니다.

이는 `await session.execute(stmt)` 호출이 완료되어 일반 `async def` 함수 본문으로 빠져나오면 앞서 설명한 `greenlet_spawn` 브리지 컨텍스트가 이미 닫힌 상태이기 때문입니다. 이 상태에서 미로딩 관계나 커밋 후 만료된 속성을 읽으면 동기 속성 로더가 암묵적 `SELECT` 발행을 시도하다가, 이벤트 루프로 제어권을 넘겨줄 활성 `greenlet` 컨텍스트가 없음을 감지하고 비동기 루프 블로킹을 막기 위해 예외로 즉시 차단합니다.

이를 구조적으로 차단하는 프로덕션 표준 해결 3원칙은 다음과 같습니다.

1. **커밋 후 자동 만료 비활성화 (`expire_on_commit=False`):** 세션 팩토리(`async_sessionmaker`) 생성 시 `expire_on_commit=False`를 기본 지정하여, `await session.commit()` 이후에도 메모리에 로드된 스칼라 속성(`user.id`, `user.email`)을 재조회 쿼리 없이 안전하게 읽을 수 있게 합니다.
2. **암묵적 지연 로딩의 구조적 차단 (`lazy="raise"`):** 모델 `relationship(..., lazy="raise")`(또는 `raise_on_sql`)을 설정하여, 실수로 로딩 옵션을 빠뜨렸을 때 런타임 조건부 장애 대신 개발·테스트 단계에서 즉시 명시적 에러를 터뜨려 N+1과 `MissingGreenlet`을 동시에 방어합니다.
3. **쿼리 시점 명시적 Eager Loading (`selectinload` / `AsyncAttrs`):** 필요한 연관 데이터는 쿼리 작성 시 `.options(selectinload(User.orders))`로 미리 한꺼번에 가져오거나, 조건부 지연 조회가 꼭 필요한 경우에만 `AsyncAttrs` 믹스인의 `await user.awaitable_attrs.orders`를 통해 명시적으로 `greenlet` 경계를 열어 조회합니다.

실무 장애 시나리오와 트레이드오프 측면에서는 두 가지 지점을 반드시 점검해야 합니다.

* **Pydantic `from_attributes=True` 응답 직렬화 시점의 500 폭발:** 프로덕션에서 `MissingGreenlet`이 가장 빈번하게 터지는 지점은 서비스 로직이 아니라 **FastAPI가 `return user`를 받아 구획 3(`3.9`)에서 본 Pydantic 응답 DTO(`from_attributes=True`)로 변환하는 마지막 순간**입니다. 응답 스키마에 `orders: list[OrderOut]` 필드가 포함되어 있으면 Pydantic이 `getattr(user, "orders")`를 호출하다가 그 자리에서 500 장애를 냅니다.
* **`expire_on_commit=False`와 DB 서버 측 생성 값 동기화:** `expire_on_commit=False`를 켜면 커밋 직후 DB 트리거나 `onupdate` / `server_default`가 DB 내부에서 갱신한 최신 컬럼 값은 Python 객체에 자동 반영되지 않습니다. 이러한 최신 값이 당장 응답에 필요한 경우에만 `await session.refresh(obj, attribute_names=["updated_at"])`로 대상 컬럼을 찍어서 명시 갱신합니다.

```python
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import selectinload

engine = create_async_engine("postgresql+asyncpg://app:pw@localhost:5432/app")
# 원칙 1: 커밋 직후 DTO 반환 시 만료 재조회로 인한 MissingGreenlet 방지
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)

async def get_user_with_orders(session: AsyncSession, user_id: int) -> User:
    # 원칙 3: 쿼리 시점에 필요한 컬렉션을 명시적으로 Eager Loading
    stmt = (
        select(User)
        .options(selectinload(User.orders))
        .where(User.id == user_id)
    )
    user = (await session.execute(stmt)).scalar_one()
    # greenlet_spawn 밖(일반 코루틴 및 이후 Pydantic 직렬화 시점)에서도 접근 안전
    return user
```

---

<a id="async-session-per-task-isolation"></a>
### `5.4` AsyncSession 동시 공유 금지와 태스크별 세션 격리

대시보드 API에서 사용자 프로필과 알림 개수, 주문 요약을 빠르게 불러오기 위해 FastAPI 의존성(`Depends(get_db)`)으로 주입받은 단일 `session`을 Prisma처럼 구획 2.2의 `TaskGroup`이나 `asyncio.gather(load_profile(session), load_alerts(session))`에 그대로 넘기는 경우가 많습니다. 로컬 개발 환경에서는 타이밍이 어긋나 간헐적으로 통과하기도 하지만, 동시 트래픽이 붙는 순간 프로토콜 충돌이 일어나며 `InterfaceError: cannot perform operation: another operation is in progress` 에러와 함께 모든 요청이 500으로 무너집니다.

비동기 세션(`AsyncSession`)인데도 동시에 여러 `execute()`를 처리하지 못하는 이유는 두 가지 내부 구조에 있습니다.

* **단일 커넥션 독점 상태 머신:** `AsyncSession`은 커넥션 풀 자체가 아니라, 트랜잭션이 시작되면 풀에서 **단 하나의 비동기 DB 커넥션을 체크아웃해 독점 바인딩**하고 그 위에서 `identity_map`과 변경 버퍼(`new`/`dirty`/`deleted`)를 관리하는 가변 상태 머신(Stateful Object)입니다.
* **`asyncpg` TCP 와이어 프로토콜 제약:** PostgreSQL 비동기 드라이버인 `asyncpg`의 단일 커넥션은 하나의 TCP 소켓 스트림 위에서 한 시점에 오직 하나의 쿼리 명령-응답 사이클만 직렬로 주고받을 수 있습니다. 두 코루틴이 동일한 `AsyncSession`으로 동시에 `await session.execute()`에 진입하면 같은 소켓 버퍼와 프로토콜 상태 플래그를 덮어쓰려다 드라이버 레벨 `InterfaceError`나 트랜잭션 오염을 일으킵니다.

트레이드오프 측면에서는 **커넥션 풀 소비량(`N`배)과 단일 트랜잭션 일관성**을 함께 고려해야 합니다. 코루틴마다 독립 세션을 열면 동시 태스크 수만큼 커넥션 풀 슬롯을 동시에 점유합니다. 만약 트래픽이 높은 API에서 요청당 5개의 세션을 병렬로 열면 풀이 순식간에 고갈될 수 있으며, 각 세션이 서로 다른 트랜잭션을 보게 되어 엄밀한 시점 일관성(Snapshot Isolation)이 깨집니다. 따라서 **단일 트랜잭션 읽기 일관성이 필요하거나 가벼운 쿼리들은 하나의 요청 세션에서 순차(`await`) 실행**하고, 정말 지연 시간이 큰 무거운 독립 집계 쿼리에 한해서만 세션 팩토리(`session_maker`)를 주입받아 세션을 분리해야 합니다.

```python
import asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession

async def fetch_dashboard_metrics(
    session_maker: async_sessionmaker[AsyncSession],
) -> tuple[int, int]:
    async def count_rows(query_sql: str) -> int:
        # 병렬 실행 단위마다 독립된 AsyncSession을 열어 풀에서 별도 커넥션을 체크아웃
        async with session_maker() as isolated_session:
            result = await isolated_session.execute(text(query_sql))
            return int(result.scalar_one())

    async with asyncio.TaskGroup() as tg:
        orders_task = tg.create_task(count_rows("SELECT count(*) FROM orders"))
        invoices_task = tg.create_task(count_rows("SELECT count(*) FROM invoices"))

    return orders_task.result(), invoices_task.result()
```

---

<a id="sqlalchemy-selectinload-vs-joinedload"></a>
### `5.7` 1:N 연관 로딩 전략: selectinload vs joinedload

`5.1`절에서 `MissingGreenlet`과 N+1 쿼리를 막기 위해 명시적 Eager Loading이 필수임을 확인했습니다. 이때 SQL에 익숙한 개발자는 DB 왕복(Round-trip)을 1회로 줄이겠다며 모든 연관 관계에 `joinedload`(`LEFT OUTER JOIN`)를 걸곤 합니다. 그러나 무조건 `JOIN` 한 번으로 가져오는 것이 빠르다는 착각과 달리, 1:N 컬렉션에 `joinedload`를 걸면 네트워크 전송량이 폭증할 뿐 아니라 **`LIMIT` 페이지네이션과 결합될 때 자식 데이터가 소리 없이 잘려 나가는 치명적 정합성 버그**가 발생합니다.

SQLAlchemy 2.0이 제공하는 두 가지 대표 Eager Loading 전략은 연관 관계의 방향성(카디널리티)에 따라 역할이 명확히 나뉩니다.

* **`selectinload` (1:N 및 M:N 컬렉션 표준 권장):**
  1. 먼저 부모 엔티티 `N`건을 조회하는 첫 번째 `SELECT` 쿼리를 실행합니다(`LIMIT 20`도 부모 테이블 기준으로 정확히 동작).
  2. 조회된 부모 객체들의 PK 목록을 메모리에서 모은 뒤, `SELECT child.* FROM child WHERE child.parent_id IN ($1, $2, ...)` 형태의 두 번째 쿼리를 딱 1회(대량일 경우 500개 청크 단위로 분할) 발행해 메모리 상의 부모 컬렉션에 조립합니다. 부모 컬럼 데이터가 자식 수만큼 중복 전송되지 않습니다.
* **`joinedload` (N:1 및 1:1 단일 참조 권장):**
  1. 단일 쿼리에 `LEFT OUTER JOIN`을 붙여 한 번의 왕복으로 부모와 대상 행을 함께 읽습니다. `Order.customer`(N:1)처럼 결과 행 수가 불어나지 않는 참조에 최적입니다.
  2. 반면 1:N(`Order.items`)에 적용하면 부모 1건당 자식 `K`건만큼 부모 행이 복제되며, 두 개의 1:N 관계(`orders`와 `roles`)를 동시에 조인하면 `M × K` **카테시안 곱(Cartesian Product)**이 발생해 메모리와 네트워크 대역폭이 폭발합니다. 또한 복제된 행에서 동일 부모 엔티티를 합치기 위해 SQLAlchemy 2.0은 결과 추출 시 반드시 **`result.unique().scalars().all()`** 호출을 강제합니다(누락 시 `InvalidRequestError` 발생).

특히 **`LIMIT`과 1:N `joinedload` 조합의 침묵 데이터 손실**은 프로덕션에서 매우 치명적입니다. 주문 목록에 `joinedload(Order.items)`와 `.limit(20)`을 함께 걸어 SQL에 그대로 `LEFT OUTER JOIN ... LIMIT 20`이 나가면, DB는 주문 20건이 아니라 **조인으로 뻥튀기된 결과 행 20줄**만 잘라서 반환합니다. 첫 번째 주문에 아이템이 15개 있고 두 번째 주문에 10개 있다면, 결과에는 주문이 2건뿐이고 그마저도 두 번째 주문의 아이템 5개는 증발한 채 응답이 나갑니다. 따라서 페이지네이션이나 컬렉션 조회에는 예외 없이 `selectinload`를 사용해야 합니다.

```python
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))

async def list_recent_orders(session: AsyncSession, limit: int = 20) -> list[Order]:
    # N:1 단일 참조(customer)는 joinedload로 1회 조인,
    # 1:N 컬렉션(items)은 selectinload로 분리해 카테시안 곱 및 LIMIT 절단 버그 원천 차단
    stmt = (
        select(Order)
        .options(
            joinedload(Order.customer),
            selectinload(Order.items),  # Order에 items: Mapped[list[OrderItem]] 정의 가정
        )
        .order_by(Order.id.desc())
        .limit(limit)
    )
    # N:1 joinedload는 행 중복을 유발하지 않으므로 .unique() 없이도 안전하게 스칼라 추출 가능
    # (만약 1:N joinedload를 썼다면 반드시 (await session.execute(stmt)).unique().scalars().all() 필요)
    return list((await session.execute(stmt)).scalars().all())
```

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **비동기 세션 & 관계 기본값** | 커밋 후 만료를 끄고 미로딩 관계 접근 시 즉시 에러를 발생시켜 숨은 동기 `SELECT`를 조기 적발 | 기본 `expire_on_commit=True` + `lazy="select"` 상태에서 FastAPI 응답 직렬화 중 `MissingGreenlet` 500 폭발 | **`expire_on_commit=False`** + **`relationship(lazy="raise")`** 기본 설정 |
| **동시 병렬 쿼리 실행** | `AsyncSession`은 단일 커넥션 독점 상태 머신이며 `asyncpg` 소켓은 한 번에 하나의 명령만 직렬 처리 | 단일 `AsyncSession`을 `TaskGroup`/`gather`에 공유해 `InterfaceError` 프로토콜 충돌 발생 | 태스크별 **`async with session_maker() as s:`** 독립 세션 분리 (경량 쿼리는 단일 세션 순차 실행) |
| **1:N / M:N 컬렉션 & 페이지네이션** | 부모 PK를 모아 `WHERE IN (...)` 2차 쿼리(500개 청크)로 조립하여 행 복제와 `.unique()` 강제를 피함 | `joinedload()` + `LIMIT` 조합 시 조인 행 기준 절단으로 부모 수 축소 및 자식 데이터 침묵 유실 | 컬렉션 및 페이지네이션 조회에는 예외 없이 **`selectinload()`** 사용 |
| **N:1 / 1:1 단일 참조 로딩** | 행 수 증가 없이 단일 `LEFT OUTER JOIN`으로 DB 왕복 1회 만에 부모·참조 엔티티 조회 완료 | 암묵적 지연 로딩 방치 시 N+1 쿼리 또는 비동기 컨텍스트 밖에서 `MissingGreenlet` 유발 | 단일 참조 로딩에는 **`joinedload()`** 적용 |
| **커밋 후 DB 생성 컬럼 동기화** | `expire_on_commit=False` 상태에서 트리거·`server_default`·`onupdate` 최신 값만 명시적으로 재조회 | 전역 `expire_on_commit=True`로 회귀 시 커밋 직후 일반 속성 접근에서도 `MissingGreenlet` 재발 | 필요한 엔티티의 특정 컬럼만 **`await session.refresh(obj, attribute_names=[...])`**로 갱신 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. SQLAlchemy `AsyncSession`에서 왜 `MissingGreenlet` 에러가 발생하며 프로덕션의 어느 지점에서 가장 자주 터지나요?**
>   **A.** SQLAlchemy는 동기 ORM 코어를 `greenlet_spawn` 브리지 안에서만 비동기 드라이버 I/O와 연결하기 때문에, 쿼리 실행이 끝난 일반 코루틴(특히 FastAPI가 `return entity`를 Pydantic `from_attributes=True` DTO로 직렬화하는 시점)에서 미로딩 관계나 커밋 후 만료된 속성에 동기 접근해 암묵적 `SELECT`가 유발되면 발생합니다.
> * **Q. `AsyncSession`은 비동기 객체인데 왜 여러 코루틴에서 `asyncio.gather`로 공유해 병렬 쿼리를 날리면 안 되나요?**
>   **A.** `AsyncSession`은 풀 자체가 아니라 단일 비동기 커넥션과 트랜잭션 버퍼(`identity_map`)를 쥐고 있는 가변 상태 머신이며, 하부 `asyncpg` 커넥션은 TCP 소켓에서 한 번에 하나의 명령만 처리할 수 있어 동시 호출 시 `InterfaceError` 프로토콜 충돌이 발생하기 때문입니다.
> * **Q. 1:N 관계에서 `joinedload` 사용 시 왜 `.unique()`를 강제하며, 왜 페이지네이션 쿼리에 쓰면 위험한가요?**
>   **A.** `LEFT OUTER JOIN`으로 인해 부모 엔티티 행이 자식 개수만큼 복제되어 돌아오므로 메모리 상에서 PK 기준 중복 제거(`.unique()`)가 필수이며, SQL `LIMIT`이 부모 엔티티 개수가 아니라 조인된 행 줄 수를 잘라버려 마지막 부모의 자식 목록이 일부 유실되는 버그를 일으키기 때문입니다.

---

## 구획 5. 비동기 트랜잭션·행 잠금과 Alembic 무중단 스키마 진화 (`6.0 → 6.9`)

---

<a id="sqlalchemy-transactions-and-alembic-bridge"></a>
### `6.0` [Bridge 4] 멘탈 모델 브리지: Prisma/Knex → SQLAlchemy 트랜잭션 & Alembic

구획 4에서 단일 요청 내부의 세션 상태와 조회 로딩을 다뤘다면, 구획 5에서는 **런타임 동시 쓰기 경합을 제어하는 트랜잭션·행 잠금(DML Lock)**에서 출발해 **무중단 롤링 배포 중 테이블 잠금(DDL Lock)을 제어하는 스키마 마이그레이션(Alembic)**으로 시야를 확장합니다.

Prisma(`schema.prisma` 선언형 DSL + `prisma migrate`)에 익숙한 개발자가 SQLAlchemy + Alembic 조합으로 넘어올 때 가장 주의해야 할 지점은 **스키마의 진실 공급원(Single Source of Truth)이 별도 DSL 파일이 아니라 구획 1.1에서 다룬 Python 런타임 모듈 임포트 결과(`Base.metadata`)**라는 사실과, 비동기 드라이버(`asyncpg`) 위에서 동기 마이그레이션 코어를 구동하는 브리지 구조입니다.

| 트랜잭션·마이그레이션 영역 | TypeScript + Prisma / Knex | Python 3.11+ + SQLAlchemy 2.0 & Alembic | 실무 핵심 차이점 |
| :--- | :--- | :--- | :--- |
| **트랜잭션 블록 & 중첩** | `prisma.$transaction(async (tx) => ...)` 콜백 전달 | **`async with session.begin():`** (`begin_nested()`로 SAVEPOINT 제어) | 블록 내 외부 HTTP/LLM 호출 시 커넥션 풀 고갈 및 행 잠금 장기화 직결 |
| **비관적 행 잠금** | Raw SQL `$queryRaw` 의존 (Prisma 기본 API 미지원) | **`.with_for_update(nowait, skip_locked, of)`** | 외부 조인과 결합 시 `of=Model` 미지정으로 인한 DB 에러 및 잠금 순서 데드락 주의 |
| **스키마 레지스트리 인식** | 정적 `schema.prisma` 파일 파싱 | **`env.py`에서 임포트된 모델의 `Base.metadata.tables`** 비교 | 모델 모듈 임포트 누락 시 전체 기존 테이블을 `DROP TABLE` 대상으로 오판 |
| **자동 생성(Diff) 신뢰도** | 리네임·인덱스 변경 시 대화형 경고 제공 | 정적 DDL 비교만 수행하는 **`alembic --autogenerate`** | 리네임을 `DROP+ADD`로 생성하고 동시 인덱스·제약 락 방어를 수동 작성해야 합니다 |

---

<a id="session-begin-and-with-for-update"></a>
### `6.3` 비동기 트랜잭션 경계(`session.begin`)와 행 잠금(`with_for_update`)

결제 승인이나 AI 요약 저장 API를 구현할 때 트랜잭션 내부의 외부 I/O가 부르는 연쇄 마비와 동시 차감 경합은 가장 빈번한 장애 원인입니다. 흔히 저지르는 실수는 `async with session.begin():` 블록을 먼저 열어 둔 채 그 안에서 PG사 결제 HTTP API나 LLM 추론 API를 `await`로 호출하는 것입니다. 외부 네트워크 호출이 3~20초간 지연되는 동안 해당 코루틴은 **DB 커넥션 풀 슬롯과 이미 획득한 행 잠금(Row Lock)을 그대로 쥐고 놓지 않으므로**, 동시 요청 수십 개만 몰려도 커넥션 풀이 고갈되고 연관 행을 건드리는 다른 트랜잭션들이 줄줄이 타임아웃·데드락으로 쓰러집니다.

또한 잔액 차감이나 재고 감소처럼 동일 행을 읽고 계산해 덮어쓰는(Read-Modify-Write) 로직을 잠금 없이 실행하면 두 요청이 동시에 같은 잔액을 읽어 차감이 유실되는 갱신 손실(Lost Update)이 발생합니다. 안전한 비동기 상태 변경은 **극단적으로 짧은 트랜잭션 경계**와 **명시적 잠금 전략**의 결합으로 완성됩니다.

* **자동 원자성 경계 (`session.begin` & `begin_nested`):** `async with session.begin():`은 진입 시 `BEGIN`, 블록 정상 탈출 시 `COMMIT`, 예외 발생 시 `ROLLBACK`을 결정적으로 보장하며, 이미 상위 트랜잭션이 열린 상태라면 `session.begin_nested()`를 통해 DB `SAVEPOINT` 단위로 부분 롤백 경계를 나눕니다.
* **외부 I/O 격리 2원칙:** 외부 HTTP/LLM 호출은 반드시 트랜잭션 진입 **이전**에 완료해 결과값만 들고 짧은 DB 반영 트랜잭션을 열거나(검증 → 외부 호출 → 짧은 DB 기록), DB 변경과 외부 이벤트 발행의 원자성이 필수라면 트랜잭션 안에는 로컬 `Outbox` 테이블 INSERT만 수행하고 별도 워커가 비동기로 외부 전송합니다.
* **`with_for_update()` 행 잠금 제어:** 경쟁이 치열한 행 조회 시 `select(Wallet).where(...).with_for_update()`를 체이닝하면 SQL `SELECT ... FOR UPDATE`가 발행되어 현재 트랜잭션이 커밋·롤백될 때까지 타 트랜잭션의 수정을 배타적으로 차단합니다(충돌 빈도가 낮다면 버전 컬럼 기반 낙관적 잠금 선택). 대기열 적체를 즉시 거절해야 할 때는 `nowait=True`를, 여러 백그라운드 워커가 Outbox나 작업 큐 행을 경합 없이 나눠 가져가야 할 때는 이미 잠긴 행을 건너뛰는 `skip_locked=True`를 조합합니다.

실무에서 `with_for_update()`를 투입할 때는 즉시 장애로 이어지는 두 가지 함정을 반드시 방어해야 합니다.

* **역순 잠금으로 인한 데드락(Deadlock):** 계좌 이체처럼 한 트랜잭션에서 두 개 이상의 행을 잠글 때, 요청 1은 `(지갑 A → 지갑 B)` 순서로 잠그고 요청 2는 `(지갑 B → 지갑 A)` 순서로 잠그면 상호 대기 데드락이 발생합니다. 다중 행 잠금 시에는 `sorted([id_a, id_b])`처럼 **PK 오름차순 등 전역적으로 일관된 잠금 순서**를 반드시 강제해야 합니다.
* **외부 조인(Outer Join) 결합 시 PostgreSQL 에러:** `joinedload` 등이 섞여 `LEFT OUTER JOIN`이 생성된 쿼리에 무옵션 `with_for_update()`를 걸면, Nullable 측 테이블 행까지 잠그려 시도하다 PostgreSQL에서 `FOR UPDATE cannot be applied to the nullable side of an outer join` 에러가 터집니다. 연관 로딩과 행 잠금을 함께 쓸 때는 `with_for_update(of=Wallet)`으로 잠금 대상 테이블을 정확히 한정하거나 단일 테이블 행만 잠가야 합니다.

```python
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

# 이전 구획의 Base를 상속한 Wallet(id, balance) 엔티티가 정의되어 있다고 가정

async def authorize_and_debit_wallet(
    session: AsyncSession,
    wallet_id: int,
    amount: int,
    external_gateway_token: str,
) -> int:
    # 1. 외부 HTTP/LLM 호출은 반드시 session.begin() 진입 전에 끝내 커넥션 점유 시간을 최소화한다.
    # await payment_gateway.verify_token(external_gateway_token)

    # 2. 로컬 DB 상태 변이에만 짧은 트랜잭션과 배타적 행 잠금을 적용한다.
    async with session.begin():
        stmt = (
            select(Wallet)
            .where(Wallet.id == wallet_id)
            .with_for_update(of=Wallet)  # 잠금 대상 테이블을 명시해 조인 확장 시 오류 방지
        )
        wallet = (await session.execute(stmt)).scalar_one()
        if wallet.balance < amount:
            raise ValueError("insufficient wallet balance")

        wallet.balance -= amount
        return wallet.balance
```

---

<a id="alembic-async-run-sync-and-metadata"></a>
### `6.6` Alembic 비동기 실행 브리지(`run_sync`)와 메타데이터 임포트 함정

애플리케이션 런타임이 `postgresql+asyncpg://` 비동기 드라이버를 사용하도록 구성되면, 스키마 형상 관리 도구인 **Alembic** 역시 동일한 비동기 연결 설정 위에서 동작해야 합니다. 하지만 Alembic의 스키마 비교 및 DDL 실행 코어는 동기 `Connection` API 기반으로 설계되어 있어 일반 설정으로는 연결조차 열리지 않는 마이그레이션 충돌이 발생합니다.

더 치명적인 실무 사고는 `alembic init -t async`로 비동기 환경을 구성한 직후 첫 `alembic revision --autogenerate`를 실행했을 때, **기존 DB에 멀쩡히 존재하는 모든 운영 테이블에 대해 `op.drop_table(...)` 스크립트가 줄줄이 생성되는 전체 테이블 삭제 사고**입니다. Alembic 비동기 템플릿(`alembic/templates/async/env.py`)의 실행 구조와 메타데이터 스캔 원리를 정확히 이해해야 이를 방지할 수 있습니다.

* **`NullPool` + `connection.run_sync()` 브리지:** 마이그레이션 CLI는 변경 사항만 반영하고 즉시 종료되는 단발성 프로세스이므로 `async_engine_from_config(..., poolclass=pool.NullPool)`을 지정해 불필요한 유휴 커넥션 풀 잔류를 막습니다. 그다음 비동기 커넥션 위에서 `await connection.run_sync(do_run_migrations)`를 호출하면 구획 4.1에서 다룬 `greenlet` 브리지가 열리면서, 동기 함수인 `context.configure()`와 `context.run_migrations()`가 내부적으로 비동기 드라이버를 통해 DDL을 실행하고 `await connectable.dispose()`로 깔끔히 정리됩니다.
* **`Base.metadata.tables`와 모듈 임포트 실행 시점:** 구획 1.1에서 확인했듯 Python의 `class Order(Base):` 선언문은 해당 파이썬 파일이 `import`되어 실행될 때 비로소 `Base.metadata.tables` 딕셔너리에 테이블 정보를 등록합니다. Alembic `autogenerate`는 **실제 DB 스키마**와 **`target_metadata`(`Base.metadata.tables`)**의 차집합을 계산합니다. 만약 `env.py`에서 빈 껍데기인 `Base`만 임포트하고 도메인 모델 파일들(`app.models.user`, `app.models.order` 등)을 임포트하지 않으면 `Base.metadata.tables`가 빈 상태(`{}`)가 되어, DB에 있는 모든 테이블을 "코드에서 삭제된 테이블"로 오판하고 전체 `drop_table`을 생성합니다.

트레이드오프와 운영 장애 측면에서는 **프로토콜 불일치 및 중첩 이벤트 루프 에러**를 주의해야 합니다. `alembic.ini`에 동기 URL(`postgresql://` 또는 `psycopg2`)을 남겨 둔 채 비동기 `env.py`를 실행하면 드라이버 에러가 나며, 반대로 FastAPI 서버가 기동 중인(`lifespan` 내부 등) 활성 이벤트 루프 안에서 프로그래밍 방식으로 `alembic.command.upgrade()`를 동기 호출하면 내부 `asyncio.run()`이 이미 실행 중인 루프와 충돌해 `RuntimeError`로 실패합니다. 따라서 마이그레이션은 앱 기동과 분리된 배포 파이프라인 단계(예: Kubernetes Init Container 또는 배포 Job)에서 실행하고, 자동 생성된 파일은 반드시 PR 리뷰에서 의도치 않은 `drop_table`·`drop_column` 유무를 육안 검증해야 합니다.

```python
import asyncio
from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.db.base import Base
# 핵심: 모든 도메인 ORM 모델 모듈을 명시적으로 import해 실행시켜야 Base.metadata.tables가 채워짐
import app.models  # noqa: F401 (내부 __init__.py에서 user, order, wallet 모델 전체 노출)

target_metadata = Base.metadata

def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()

async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        context.config.get_section(context.config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,  # 단발성 마이그레이션 프로세스에서 풀 유지 방지
    )
    async with connectable.connect() as connection:
        # 동기 Alembic 코어를 greenlet 브리지 위에서 안전하게 구동
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()

def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())
```

---

<a id="autogenerate-blindspots-and-expand-contract"></a>
### `6.9` `autogenerate` 맹점과 무중단 Expand-Contract 마이그레이션

모든 모델을 정상 임포트했더라도 `alembic revision --autogenerate`가 만들어 준 자동 생성 DDL 스크립트를 수정 없이 프로덕션 운영 대용량 테이블에 그대로 실행하면 세 가지 치명적인 사고로 이어집니다.

1. **리네임 시 영구 데이터 유실:** 모델에서 컬럼명을 `name`에서 `full_name`으로 바꾸면 Alembic은 이를 이름 변경으로 인식하지 못하고 **`op.drop_column("name")` + `op.add_column("full_name")`으로 생성해 기존 운영 데이터를 통째로 날려 버립니다**.
2. **익명 제약 조건으로 인한 롤백 불가:** 제약 조건 명명 규칙을 고정하지 않으면 DB가 임의로 붙인 이름과 코드가 기대하는 이름이 어긋나 `downgrade()` 시 제약 조건을 찾지 못해 실패하거나 매번 무의미한 diff가 반복 생성됩니다.
3. **테이블 풀 락(Table Lock)과 롤링 배포 구버전 파드 크래시:** 수천만 건이 쌓인 테이블에 무옵션 `CREATE INDEX`나 `ADD COLUMN ... NOT NULL`을 그대로 날리면 PostgreSQL이 테이블에 `SHARE` / `ACCESS EXCLUSIVE` 잠금을 걸어 마이그레이션이 끝날 때까지 모든 실시간 API 읽기·쓰기가 멈추며, 동시에 떠 있는 구버전 API Pod들은 변경된 스키마와 충돌해 500 에러를 뿜어냅니다.

따라서 프로덕션 스키마 진화는 **결정적 명명 규칙 고정**, **`autogenerate` 미감지 영역의 수동 제어**, 그리고 **Expand-Contract 다단계 배포**로 완성됩니다.

* **`MetaData(naming_convention=...)` 고정:** `Base` 선언 시 인덱스(`ix`), 유니크(`uq`), 외래키(`fk`), 체크(`ck`), 기본키(`pk`) 이름 포맷을 명시해 환경(로컬·스테이징·운영)과 무관하게 항상 동일한 제약 조건 이름을 강제합니다.
* **`autogenerate` 미감지 대상 숙지:** 정적 테이블·컬럼 DDL 외에 PostgreSQL 고유 기능인 부분/함수형 인덱스, 파티션 테이블, `EXCLUDE` 제약, 뷰(View), 트리거, RLS(Row-Level Security) 정책, 일부 `CHECK` 제약 및 커스텀 `ENUM` 값 삭제·변경은 자동 비교 대상에서 누락되거나 불완전하므로 반드시 `op.execute()` 등으로 수동 작성해야 합니다.
* **무중단 Expand-Contract 3단계와 무잠금 DDL:** 구버전(v1)과 신버전(v2) Pod가 공존하는 롤링 배포 환경에서 컬럼 변경이나 필수 제약을 추가할 때는 배포 주기를 쪼갭니다.
  1. **Expand (확장):** 신규 컬럼을 `Nullable`로 추가하고(락 없음), v1/v2 호환 이중 쓰기(Dual-write) 코드 배포 및 기존 데이터 백필(Backfill)을 수행합니다. 대형 테이블 인덱스는 트랜잭션 밖(`autocommit_block()`)에서 `postgresql_concurrently=True`로 무잠금 생성합니다.
  2. **Validate (검증 전환):** 구버전 Pod가 완전히 내려간 뒤 제약 조건을 걸 때는 기존 행 전체 스캔 락을 피하기 위해 `NOT VALID`로 메타데이터만 먼저 등록한 다음 별도 `VALIDATE CONSTRAINT`로 온라인 검증합니다.
  3. **Contract (수축):** 모든 코드가 신규 컬럼만 읽고 쓰는 것이 확인된 다음 배포에서 구 컬럼을 안전하게 제거합니다.

실무에서 무잠금 DDL을 적용할 때는 **`autocommit_block()` 누락 시 즉시 마이그레이션이 실패하는 함정**을 반드시 숙지해야 합니다. PostgreSQL의 `CREATE INDEX CONCURRENTLY`는 DB 엔진 규약상 열린 트랜잭션 블록(`BEGIN ... COMMIT`) 내부에서 실행될 수 없습니다. 기본 Alembic 실행기는 마이그레이션을 트랜잭션으로 감싸므로, `with op.get_context().autocommit_block():` 없이 `postgresql_concurrently=True`만 붙이면 배포 파이프라인이 즉시 SQL 에러로 중단됩니다. 또한 `CONCURRENTLY` 인덱스 생성 도중 실패하면 DB에 `INVALID` 상태의 인덱스가 남을 수 있으므로 재실행 전 상태 확인이 필요합니다.

```python
from alembic import op
import sqlalchemy as sa
from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# 1. app/db/base.py: 모든 제약 조건 이름의 결정성을 보장하는 표준 Naming Convention
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


# 2. alembic/versions/xxxx_add_order_status_idx_and_fk.py: 무중단 DDL 수동 작성 패턴
def upgrade() -> None:
    # (A) CONCURRENTLY 인덱스는 트랜잭션 내부 실행이 불가하므로 autocommit_block() 필수
    with op.get_context().autocommit_block():
        op.create_index(
            "ix_orders_status",
            "orders",
            ["status"],
            postgresql_concurrently=True,
        )

    # (B) 대형 테이블 제약 추가 시 테이블 풀 스캔 배타 락을 피하는 2단계 NOT VALID -> VALIDATE
    op.execute(
        "ALTER TABLE orders ADD CONSTRAINT ck_orders_positive_total "
        "CHECK (total_amount >= 0) NOT VALID"
    )
    op.execute("ALTER TABLE orders VALIDATE CONSTRAINT ck_orders_positive_total")
```

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **결제·LLM 호출이 섞인 DB 상태 변경** | `session.begin()`은 블록 종료 시까지 물리 DB 커넥션과 행 잠금을 점유하며, 외부 I/O와 로컬 DB 쓰기를 분리해야 점유 시간 최소화 | `session.begin()` 내부에서 외부 API를 `await`하면 원격 지연 시간 동안 커넥션 풀 고갈 및 행 잠금 대기열 폭발 | **외부 I/O 선행 완료 후 짧은 `session.begin()`** (또는 `Outbox` 테이블 기록 후 별도 워커 비동기 전송) |
| **재고·잔액 차감 및 워커 큐 행 선점** | `SELECT ... FOR UPDATE` 배타적 행 잠금 제어(대기 거절 `nowait=True`, 워커 큐 분산 `skip_locked=True`) | 잠금 없는 조회 후 메모리 차감 시 갱신 손실(Lost Update), 외부 조인 잠금 에러, 역순 잠금 데드락 발생 | **`with_for_update(of=Model)`** (워커 큐는 **`skip_locked=True`**, 다중 행은 PK 정렬 잠금) |
| **비동기 엔진 기반 Alembic 환경 구성** | 단발 CLI는 `NullPool`, 동기 코어는 `connection.run_sync()` `greenlet` 브리지, 스키마는 임포트된 `Base.metadata.tables` 비교 | 기본 커넥션 풀 유지로 유휴 커넥션 잔류, `Base`만 단독 임포트 시 전체 `DROP TABLE` 오판 생성 | **`pool.NullPool` + `connection.run_sync()`** + **전체 모델 모듈 명시 임포트** |
| **운영 대형 테이블 인덱스 추가** | PostgreSQL `CREATE INDEX CONCURRENTLY`는 열린 트랜잭션 블록 밖에서만 실행 가능 | 무옵션 `op.create_index()` 실행 시 `SHARE` 잠금으로 실시간 API 타임아웃, `autocommit_block()` 누락 시 즉시 SQL 실패 | **`autocommit_block()` + `postgresql_concurrently=True`** (중단 시 `INVALID` 인덱스 상태 확인) |
| **컬럼 리네임 및 `NOT NULL`·체크 제약 도입** | 결정적 `naming_convention`으로 환경별 이름 고정, 롤링 배포 대응 Expand-Contract 및 `NOT VALID` 검증 | `autogenerate`의 `DROP+ADD`로 데이터 증발, 즉시 `NOT NULL` 시 구버전 Pod 500 에러 및 테이블 풀 락 유발 | **`MetaData(naming_convention)`** + **Expand-Contract 3단계** (`NOT VALID` 후 `VALIDATE`) |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 비동기 코루틴은 `await` 중에 이벤트 루프를 양보하는데도, 왜 `async with session.begin():` 안에서 외부 HTTP API를 `await`하면 장애가 나나요?**
>   **A.** 이벤트 루프 스레드는 다른 요청을 처리할 수 있지만, 해당 `AsyncSession`이 풀에서 빌려 온 물리적 DB 커넥션과 이미 걸어 둔 트랜잭션 행 잠금은 외부 HTTP 응답이 돌아와 블록이 끝날 때까지 반납되지 않아 동시 요청이 풀 크기(예: 10~20개)에 도달하는 즉시 전체 서비스가 풀 고갈로 멈추기 때문입니다.
> * **Q. `alembic revision --autogenerate`를 실행했더니 기존 테이블을 전부 `drop_table` 하려는 코드가 만들어졌습니다. 원인과 해결책은?**
>   **A.** Alembic은 실제 DB 스키마와 Python 메모리의 `Base.metadata.tables`를 비교하는데, `env.py`에서 `Base` 클래스만 임포트하고 개별 도메인 모델 파일들을 임포트하지 않아 모듈 최상위 클래스 선언문이 실행되지 않았기 때문이므로 `env.py`에 모든 모델 모듈을 명시적으로 임포트해 해결합니다.
> * **Q. 롤링 배포 환경에서 대형 테이블의 컬럼 이름을 바꾸거나 인덱스를 추가할 때 왜 단일 마이그레이션으로 배포하면 안 되나요?**
>   **A.** 단일 배포로 컬럼을 즉시 교체하면 아직 트래픽을 받고 있는 구버전 API Pod들이 구 컬럼을 찾지 못해 500 에러를 내고 일반 `CREATE INDEX`는 테이블 쓰기를 막기 때문이며, Nullable 추가·이중 쓰기(Expand) → `CONCURRENTLY` 인덱스 및 `NOT VALID` 검증 → 구버전 종료 후 구 컬럼 삭제(Contract)로 단계를 분리해야 무중단 배포를 달성할 수 있습니다.

---

# Part 2. ASGI 서버·FastAPI 수명주기, 실시간 스트리밍, 비동기 통합 검증

## 구획 6. ASGI 서버 모델, FastAPI 실행 경로와 수명주기·DI (`7.2 → 8.2`)

---

<a id="asgi-fastapi-vs-node-http-nestjs"></a>
### `7.2` [Bridge 5] 멘탈 모델 브리지: Node HTTP / NestJS → ASGI / FastAPI

구획 1~5에서 런타임(`asyncio`), 검증기(`Pydantic`), 영속성 계층(`SQLAlchemy`·`Alembic`)을 차례로 구축했습니다. 구획 6에서는 이 구성 요소들을 하나의 HTTP 애플리케이션으로 묶어 내는 **웹 프로토콜 계층(ASGI · Uvicorn)**과 **프레임워크 실행 파이프라인(FastAPI · Starlette)**을 다룹니다.

Node.js(`http.Server` + PM2 Cluster) 및 NestJS(클래스·IoC 컨테이너 기반 DI)에 익숙한 개발자가 FastAPI로 넘어올 때 가장 먼저 교정해야 할 멘탈 모델은 **동기 함수(`def`)와 비동기 함수(`async def`)를 프레임워크가 서로 다른 실행기로 자동 분기한다는 점**과, **클래스 컨테이너 대신 제너레이터(`yield`)와 함수 시그니처만으로 앱·요청 수명주기를 제어한다는 점**입니다.

| 웹·프레임워크 영역 | Node.js / NestJS (`V8` + `libuv`) | Python 3.11+ + Uvicorn & FastAPI (`ASGI`) | 실무 핵심 차이점 |
| :--- | :--- | :--- | :--- |
| **서버 프로토콜 & 멀티코어** | `http.Server` 스트림 + PM2 `cluster` / K8s Pod | **`ASGI` 3-튜플 코루틴** + `Uvicorn`(`uvloop`) 멀티 워커 | GIL 한계 극복을 위해 VM에선 `--workers N`, K8s에선 1-워커 Pod 수평 확장 |
| **핸들러 실행 경로** | 모든 핸들러가 단일 이벤트 루프에서 실행 | `async def`는 이벤트 루프 직접 실행, **`def`는 40-스레드풀 오프로딩** | 느린 `def` 핸들러 40개 동시 유입 시 프로세스 내 전체 스레드풀 고갈 |
| **앱 기동·종료 수명주기** | `OnModuleInit` / `OnApplicationShutdown` 훅 | **`@asynccontextmanager` 기반 `lifespan(app)`** | `yield` 전후 단일 스코프로 시작·역순 종료 보장 (`on_event` 폐기) |
| **의존성 주입(DI) & 정리** | IoC 컨테이너 싱글톤/Request 스코프 클래스 주입 | 함수 시그니처 트리 + **`Depends` `yield` (`AsyncExitStack`)** | 기본 `scope="request"`는 응답 스트리밍이 끝난 뒤에야 리소스를 반납합니다 |

---

<a id="asgi-3-tuple-and-uvicorn-workers"></a>
### `7.4` ASGI 3-튜플 인터페이스와 Uvicorn 멀티 워커 아키텍처

전통적인 Python 웹 표준이었던 동기 WSGI(`def app(environ, start_response)`)는 요청 하나당 동기 함수를 1회 호출해 바디 전체를 반환하고 끝나는 구조였기 때문에, 연결을 길게 열어 두는 WebSocket이나 SSE(Server-Sent Events) 스트리밍, 서버 기동·종료 이벤트를 프로토콜 차원에서 표현할 수 없는 한계가 있었습니다.

이를 해결한 비동기 표준이 **ASGI(Asynchronous Server Gateway Interface)**입니다. 하지만 ASGI 서버인 Uvicorn이 아무리 빠른 이벤트 루프를 돌려도, 구획 2.1에서 살펴본 CPython GIL 코어 장벽 때문에 **단일 워커 프로세스는 물리 CPU 코어를 단 1개만 사용**합니다. 요청마다 발생하는 Pydantic 검증과 JSON 직렬화 CPU 비용이 누적되면 단일 프로세스만으로는 멀티코어 서버 자원을 온전히 끌어낼 수 없습니다.

ASGI 3.0 프로토콜 계약과 Uvicorn의 프로세스 확장 구조는 다음과 같이 맞물려 동작합니다.

* **ASGI 3-튜플(`scope`, `receive`, `send`) 코루틴 계약:** 모든 ASGI 애플리케이션(FastAPI·Starlette 포함)은 `async def app(scope, receive, send)` 시그니처를 가진 비동기 콜러블입니다.
  * `scope` (`dict`): 프로토콜 종류(`"http"`, `"websocket"`, `"lifespan"`)와 HTTP 메서드, 경로, 헤더 등 연결 메타데이터를 담습니다.
  * `receive` (`Callable`): 클라이언트로부터 들어오는 `http.request` 바디 청크나 연결 끊김(`http.disconnect`) 이벤트를 비동기로 꺼내 오는 인바운드 채널입니다.
  * `send` (`Callable`): `http.response.start`(상태 코드·헤더)와 연속된 `http.response.body`(`more_body=True/False`) 이벤트를 클라이언트로 밀어내는 아웃바운드 채널입니다.
* **`uvloop` 기반 고성능 루프와 멀티 워커 확장:** Uvicorn은 기본적으로 Node.js가 사용하는 `libuv`의 Cython 바인딩인 `uvloop`와 C 기반 HTTP 파서인 `httptools` 위에서 단일 프로세스 I/O 동시성을 극대화합니다. 여기에 다중 CPU 코어를 활용하기 위해 단독 VM/베어메탈 환경에서는 `uvicorn --workers N`으로 마스터 프로세스가 N개의 독립 워커 프로세스를 포크해 소켓을 분배하며, Kubernetes 환경에서는 파드 스케줄러가 코어와 메모리를 직접 제어하도록 **1-워커 Pod를 여러 개 수평 복제(Replica)**하는 구성을 표준으로 삼습니다.

멀티 워커 구성을 실무에 적용할 때는 두 가지 운영 장애 시나리오를 반드시 경계해야 합니다.

* **멀티 워커 간 인메모리 상태 단절:** `uvicorn --workers 4`로 띄운 뒤 애플리케이션 전역 딕셔너리(`local_cache = {}`, 레이트 리미터 카운터 등)에 상태를 저장하면, 4개의 OS 프로세스가 완전히 분리된 메모리 공간을 갖기 때문에 요청이 어느 워커에 떨어지느냐에 따라 값이 어긋나는 정합성 버그가 발생합니다. 공유 상태는 반드시 Redis나 DB 같은 외부 저장소로 빼야 합니다.
* **Kubernetes Pod 내부 `--workers` 과다 설정으로 인한 OOMKill:** 컨테이너 내부에서 무심코 `--workers 8`을 주면 무거운 라이브러리 메모리와 SQLAlchemy 커넥션 풀(`pool_size * 8`)이 워커 수만큼 배수로 복제됩니다. 그 결과 Pod CPU 리밋에 걸려 스로틀링(CPU Throttling)이 심해지거나 메모리 상한 초과로 `OOMKilled` 장애가 터지므로, K8s에서는 단일 워커 컨테이너를 HPA로 스케일 아웃하는 편이 훨씬 안전합니다.

```python
from collections.abc import Awaitable, Callable
from typing import Any

Scope = dict[str, Any]
Message = dict[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]

async def raw_asgi_app(scope: Scope, receive: Receive, send: Send) -> None:
    """FastAPI와 Starlette 아래에서 실제로 구동되는 ASGI 3.0 원형 인터페이스"""
    if scope["type"] != "http":
        return

    # 1. 인바운드 요청 바디 이벤트 수신 대기
    request_event = await receive()
    if request_event["type"] == "http.disconnect":
        return

    # 2. 응답 상태 코드 및 헤더 전송
    await send({
        "type": "http.response.start",
        "status": 200,
        "headers": [(b"content-type", b"application/json")],
    })
    # 3. 응답 바디 전송 (스트리밍 시 more_body=True로 여러 번 호출 가능)
    await send({
        "type": "http.response.body",
        "body": b'{"ok":true}',
        "more_body": False,
    })
```

---

<a id="async-def-vs-def-anyio-threadpool"></a>
### `7.7` `async def` vs `def` 실행 경로 분기와 AnyIO 40-스레드풀 경계

Express나 NestJS에서는 핸들러에 `async`를 붙이든 안 붙이든 무조건 메인 이벤트 루프 스레드에서 실행됩니다. 반면 FastAPI 공식 문서는 "비동기 라이브러리를 쓸 때는 `async def`, 동기 라이브러리를 쓸 때는 일반 `def`로 선언하라"고 안내합니다. Node.js에는 없는 이 자동 스레드풀 라우팅의 내부 분기 규칙을 정확히 모르면, **`async def` 안에서 이벤트 루프 전체를 얼려 버리거나**, 반대로 **느린 `def` 엔드포인트 하나 때문에 서버 내 모든 동기 작업이 멈춰 서는 두 방향의 정지 장애**를 겪게 됩니다.

FastAPI(`fastapi/routing.py`)와 하부 Starlette(`starlette/concurrency.py`)는 라우트 핸들러와 모든 하위 `Depends()` 콜러블을 등록·실행할 때 `inspect.iscoroutinefunction()`으로 함수 시그니처를 검사해 두 갈래로 실행 경로를 나눕니다.

1. **`async def` 선언 시 → 이벤트 루프 직접 실행:** 코루틴 함수임이 확인되면 워커 프로세스의 메인 이벤트 루프 위에서 즉시 `await func(**values)`로 스케줄링합니다. 스레드 전환 비용이 전혀 없지만, 함수 내부에서 루프를 블로킹하지 않을 책임이 전적으로 개발자에게 있습니다.
2. **일반 `def` 선언 시 → AnyIO 40-스레드풀 오프로딩:** 코루틴이 아닌 일반 함수면 내부적으로 `run_in_threadpool` → `await anyio.to_thread.run_sync(func)`를 호출해 별도 워커 스레드풀로 작업을 넘깁니다. 이때 AnyIO 스레드풀의 기본 동시 실행 토큰 상한은 **`CapacityLimiter(40)`(워커 프로세스당 최대 40개 스레드)**로 고정되어 있습니다.
3. **의존성(`Depends`) 개별 적용 규칙:** 경로 함수 본체가 `async def`로 선언되어 있어도 그 함수가 주입받는 `Depends(get_legacy_auth)`가 일반 `def`라면, 해당 의존성 함수만 정확히 골라내어 40-스레드풀에서 실행한 뒤 결과를 돌려줍니다.

이 분기 구조에서 실무상 가장 빈번하게 터지는 두 가지 정반대의 병목 시나리오를 반드시 구분해야 합니다.

* **시나리오 A (`async def` 내 동기 I/O 직접 호출):** `async def` 엔드포인트나 의존성 안에서 `requests.get()`, 동기 DB 드라이버(`psycopg2`), 동기 `boto3` S3 업로드, `time.sleep()`을 호출하면 메인 이벤트 루프 스레드가 그대로 멈춰 버립니다. 그 시간 동안 모든 동시 요청은 물론 Kubernetes `/healthz` 프로브까지 타임아웃되어 파드가 강제 재시작됩니다.
* **시나리오 B (느린 외부 I/O를 `def`로 방치해 터지는 40-스레드풀 고갈):** 응답에 5초가 걸리는 외부 레거시 API 호출을 일반 `def` 핸들러로 노출하면 이벤트 루프 자체는 멈추지 않습니다. 하지만 동시 요청이 딱 **40개** 유입되는 순간 AnyIO의 40개 워커 스레드가 전원 대기 상태에 묶이면서, 같은 프로세스 안의 **전혀 무관한 다른 `def` 엔드포인트나 동기 의존성(동기 파일 읽기 등)까지 빈 스레드가 날 때까지 대기열에 갇혀 연쇄 타임아웃**을 일으킵니다. 외부 네트워크/DB I/O는 스레드풀 조정에 기대기보다 `httpx.AsyncClient`와 `asyncpg` 같은 네이티브 비동기 클라이언트로 전환하는 것이 근본 해법입니다.

```python
import anyio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from fastapi import FastAPI
import httpx

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # 불가피하게 동기 def 엔드포인트 비중이 높은 레거시 서비스라면
    # 실측 부하 테스트를 거쳐 프로세스당 AnyIO 스레드풀 토큰 상한(기본 40)을 조정할 수 있음
    limiter = anyio.to_thread.current_default_thread_limiter()
    limiter.total_tokens = 60
    yield

app = FastAPI(lifespan=lifespan)

@app.get("/external-status")
async def check_upstream() -> dict[str, int]:
    # async def 내부에서는 반드시 논블로킹 비동기 클라이언트만 호출 (이벤트 루프 직접 실행)
    async with httpx.AsyncClient(timeout=2.0) as client:
        resp = await client.get("https://example.org/health")
    return {"status": resp.status_code}

@app.get("/pure-in-memory")
async def fast_calc() -> dict[str, int]:
    # I/O가 없는 초경량 연산을 습관적으로 일반 def로 선언하면 불필요한 스레드풀 스위칭 비용이 붙음
    return {"result": 42}
```

---

<a id="fastapi-lifespan-init-and-drain"></a>
### `8.0` 애플리케이션 수명주기(`lifespan`): 리소스 초기화와 역순 드레이닝

과거 FastAPI 코드에서 흔히 쓰던 `@app.on_event("startup")`과 `@app.on_event("shutdown")` 데코레이터는 현재 공식 폐기(Deprecated)되었습니다. 시작 함수와 종료 함수가 둘로 찢어져 있다 보니 DB 엔진이나 `httpx.AsyncClient` 커넥션 풀을 모듈 전역 가변 변수(`db_engine = None`)에 매달아 전역 상태를 오염시켰고, 시작 도중 일부 리소스 초기화가 실패했을 때 이미 열린 앞선 리소스만 안전하게 닫는 `try / finally` 구성이 매우 취약해 종료 누수로 이어졌기 때문입니다.

현대 FastAPI는 구획 1.2에서 다룬 `@asynccontextmanager` 기반의 단일 **`lifespan(app)`** 함수로 서버의 탄생부터 소멸까지를 하나의 스코프에 가둡니다.

* **Uvicorn `LifespanOn` 핸드셰이크:** 프로세스가 기동되면 Uvicorn(`uvicorn/lifespan/on.py`)은 일반 HTTP 소켓을 열기 전에 먼저 `scope["type"] == "lifespan"` 태스크를 띄워 `lifespan.startup` 이벤트를 앱에 보냅니다. `lifespan` 함수의 **`yield` 이전 코드**가 모두 실행되어 `yield` 지점에 도달하면 `lifespan.startup.complete`가 회신되고, 비로소 외부 HTTP 트래픽 수신이 시작됩니다.
* **타입 안전 상태 주입(`yield dict` → `request.state`):** 전역 변수 대신 `yield {"engine": engine, "http_client": client}` 형태로 딕셔너리를 내보내면 ASGI 상태 스펙에 따라 각 요청의 `request.state.http_client`에서 읽기 전용으로 안전하게 꺼내 쓸 수 있습니다(`app.state` 직접 바인딩도 가능합니다).
* **`SIGTERM` 수신과 역순 결정적 정리:** 배포나 스케일 인으로 컨테이너에 `SIGTERM`/`SIGINT` 종료 신호가 들어오면, Uvicorn이 신규 연결 수락을 멈추고 인플라이트 요청 처리를 마친 뒤 `lifespan.shutdown` 신호를 보냅니다. 이때 멈춰 있던 `yield` 다음 줄(`finally:` 블록 또는 중첩 `async with` 탈출 경로)이 재개되어 HTTP 클라이언트와 DB 커넥션 풀을 생성의 역순으로 누수 없이 회수합니다.

운영 환경에서는 `lifespan` 기동과 종료 구간의 예외 처리도 반드시 챙겨야 합니다.

* **기동 구간 무한 대기 및 `CrashLoopBackOff`:** `yield` 이전(Startup) 코드에서 외부 브로커나 DB 연결 확인 시 타임아웃 없이 무한 대기하거나 처리되지 않은 예외가 터지면, ASGI `lifespan.startup.failed`가 반환되어 Uvicorn 프로세스가 즉시 종료되고 K8s 파드가 `CrashLoopBackOff`에 빠집니다.
* **종료 시 `dispose()` / `aclose()` 누락:** `finally` 블록에서 `await engine.dispose()`나 장기 백그라운드 태스크 취소를 빠뜨리면, 롤링 업데이트 때마다 DB 서버 쪽에 비정상 종료된 유령 세션과 `TIME_WAIT` 소켓이 대량으로 쌓여 신규 파드의 커넥션 연결을 방해합니다.

```python
import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
import httpx
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[dict[str, object]]:
    # 1. Startup 구간 (HTTP 소켓 오픈 전 실행): 타임아웃을 걸어 무한 부팅 대기 방지
    engine: AsyncEngine = create_async_engine(
        "postgresql+asyncpg://app:pw@localhost:5432/app",
        pool_size=10,
        max_overflow=20,
    )
    http_client = httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=2.0))

    try:
        # yield에 도달해야 lifespan.startup.complete가 전송되고 트래픽 인입 시작
        yield {"engine": engine, "http_client": http_client}
    finally:
        # 2. Shutdown 구간 (SIGTERM 수신 후 실행): 역순으로 커넥션 풀 안전 드레이닝
        await http_client.aclose()
        await engine.dispose()

app = FastAPI(lifespan=lifespan)

@app.get("/proxy-check")
async def proxy_check(request: Request) -> dict[str, int]:
    client: httpx.AsyncClient = request.state.http_client
    resp = await client.get("https://example.org")
    return {"upstream_status": resp.status_code}
```

---

<a id="depends-yield-scope-and-exception-flow"></a>
### `8.2` 요청 수명주기(`Depends` `yield`): 종료 타이밍(`scope`), 예외 전파, 캐싱

NestJS의 Request-scoped Provider에 대응하는 FastAPI의 핵심 무기는 함수형 의존성 주입인 **`Depends()`**입니다. 특히 DB 세션처럼 요청마다 열고 닫아야 하는 리소스는 `yield`를 포함한 제너레이터 함수로 작성합니다. 여기서 수많은 프로덕션 장애를 유발하는 숨은 동작이 바로 **핸들러가 `return`했는데도 DB 커넥션이 즉시 반납되지 않고, `yield` 이후 정리(`finally`) 코드가 뒤늦게 실행되는 정확한 시점**입니다. 많은 개발자가 경로 함수(`@app.get`)가 `return`하는 즉시 DB 세션이 닫힐 것이라 생각하지만, FastAPI의 기본 설정에서는 **HTTP 응답 바디(심지어 수십 초짜리 스트리밍 바디 전체)가 클라이언트로 완전히 전송될 때까지 의존성의 `finally` 블록이 실행되지 않습니다**.

FastAPI 의존성 해결기(`fastapi/dependencies/utils.py`)가 요청 하나를 처리하며 관리하는 세 가지 메커니즘은 다음과 같습니다.

1. **`AsyncExitStack`과 `scope`에 따른 종료 타이밍 분기:**
   * **`scope="request"` (기본값):** 라우터가 요청 진입 시 `AsyncExitStack`을 열고 `yield` 의존성을 진입시킵니다. 경로 함수가 결과를 반환하고, Pydantic 응답 직렬화가 끝나고, 네트워크 소켓으로 응답(또는 `StreamingResponse` 전체 청크) 전송이 모두 완료된 **가장 마지막 순간**에 `__aexit__`가 호출되어 리소스를 정리합니다.
   * **`scope="function"`:** `Depends(get_db, scope="function")`을 명시하면 응답을 클라이언트로 전송하기 전, **경로 함수 실행이 끝나 반환하는 직후**에 즉시 정리(`finally`) 코드를 실행합니다.
2. **`yield` 지점으로의 예외 주입과 재전파 규율:** 경로 함수나 하위 의존성 실행 도중 `HTTPException(404)`이나 도메인 예외가 발생하면, `AsyncExitStack.__aexit__`가 해당 예외를 제너레이터가 멈춰 있던 `yield` 줄로 그대로 던져 넣습니다. 구획 1.2의 원리대로 `except`에서 롤백만 하고 **`raise`로 다시 던지지 않으면 예외가 복구된 것으로 처리되어 FastAPI 에러 응답 파이프라인이 망가집니다**.
3. **요청 내 다이아몬드 의존성 캐싱(`use_cache=True`):** 하나의 요청 안에서 라우트 함수, 권한 검증 의존성, 감사 로그 의존성이 모두 `Depends(get_db)`를 선언하더라도, 기본값 `use_cache=True` 덕분에 요청 스코프 내 `dependency_cache` 딕셔너리에서 `(callable, 입력 인자)` 키로 **딱 1번만 실행해 동일한 세션 인스턴스를 공유**합니다.

이 수명주기 규칙을 간과하면 실무에서 두 가지 치명적인 장애와 버그가 발생합니다.

* **느린 스트리밍 클라이언트와 기본 `scope="request"` 결합 시 DB 풀 고갈:** LLM 스트리밍 응답이나 대용량 파일 다운로드 엔드포인트에 기본 `Depends(get_db)`(`scope="request"`)를 주입해 두면, 모바일 네트워크 상태가 나쁜 클라이언트가 30초 동안 스트림을 천천히 읽어 가는 내내 **이미 쿼리가 끝난 DB 커넥션이 풀로 돌아가지 못하고 묶여 있게 됩니다**. 동시 스트리밍 사용자 20명만 접속해도 전체 DB 커넥션 풀이 고갈되어 일반 로그인·조회 API까지 전부 마비되므로, 스트리밍 엔드포인트에서는 반드시 `scope="function"`을 지정하거나 핸들러 내부에서 `async with session_maker():` 블록으로 DB 조회 구간만 짧게 감싸 닫아야 합니다.
* **매 호출마다 고유 값이 필요한 의존성의 캐시 함정:** 난수 논스(Nonce) 발급기나 호출별 독립 타이머처럼 같은 요청 안에서도 호출될 때마다 새 값을 만들어야 하는 의존성에 기본값을 두면 첫 번째 값이 캐싱되어 재사용되므로, 이러한 경우에만 `Depends(issue_nonce, use_cache=False)`를 명시합니다.

```python
from collections.abc import AsyncIterator
from typing import Annotated
from fastapi import Depends, FastAPI, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

app = FastAPI()

async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    session_maker: async_sessionmaker[AsyncSession] = request.state.session_maker
    async with session_maker() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            # 필수: 예외를 삼키지 말고 재전파해야 HTTPException 및 500 핸들러가 정상 동작함
            raise

# 일반 CRUD용 기본 요청 스코프 타입 별칭
DbSession = Annotated[AsyncSession, Depends(get_db)]

# 대용량 응답/스트리밍 전 조기 반납용 함수 스코프 타입 별칭
EarlyReleaseDbSession = Annotated[
    AsyncSession,
    Depends(get_db, scope="function"),
]

@app.get("/export-csv")
async def export_large_report(db: EarlyReleaseDbSession) -> StreamingResponse:
    # 메타데이터 권한 확인 쿼리만 짧게 수행하고 함수가 반환되는 즉시 DB 커넥션 풀에 반납!
    # scope="request"(기본값)였다면 아래 스트림 전송이 끝날 때까지 커넥션을 쥐고 놓지 않음
    async def generate_rows() -> AsyncIterator[bytes]:
        for idx in range(10_000):
            yield f"row,{idx}\n".encode()

    return StreamingResponse(generate_rows(), media_type="text/csv")
```

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **멀티코어 수평 확장 방식** | 단일 워커는 GIL로 CPU 코어 1개만 사용하며 `uvloop`·`httptools`로 비동기 I/O 처리 | K8s Pod 내부 `--workers 8` 설정 시 `pool_size * 8` 메모리 복제로 `OOMKilled` 발생, 워커 간 전역 변수 상태 불일치 | **단독 VM은 `--workers N`, K8s는 1-워커 Pod 복제** (공유 상태는 외부 Redis/DB 분리) |
| **라우트 및 `Depends` 함수 선언** | `inspect.iscoroutinefunction()`으로 `async def`는 이벤트 루프 직접 실행, `def`는 AnyIO 40-스레드풀 오프로딩 | `async def` 내 동기 I/O 호출 시 이벤트 루프 및 `/healthz` 정지, 느린 I/O를 `def` 방치 시 40-스레드풀 전량 고갈 | **비동기 I/O + `async def` 일원화** (불가피한 짧은 동기 레거시만 `def`) |
| **앱 전역 커넥션 풀·클라이언트 관리** | Uvicorn `LifespanOn`이 `yield` 전 기동(`startup.complete`), `SIGTERM` 수신 후 `finally` 역순 드레이닝 보장 | 폐기된 `@app.on_event` + 모듈 전역 `None` 변수로 기동 실패 부분 정리 취약 및 `TIME_WAIT` 소켓·유령 세션 누수 | **`@asynccontextmanager` `lifespan(app)`** + `request.state` 주입 (`dispose`/`aclose` 보장) |
| **일반 API vs 스트리밍 API의 DB `Depends`** | `AsyncExitStack`이 기본 `scope="request"`에서는 응답 스트리밍 전송 완료 후에야 `__aexit__` 실행 | `StreamingResponse` 엔드포인트에 기본 `scope="request"` 주입 시 느린 수신 시간 동안 DB 커넥션이 붙잡혀 풀 고갈 | 일반 API는 기본 `scope="request"`, **스트리밍·장기 응답은 `scope="function"`** (또는 짧은 `async with` 블록) |

> **면접 꼬리질문 1문장 방어선**
> * **Q. FastAPI에서 일반 `def` 엔드포인트는 이벤트 루프를 블로킹하지 않는데, 왜 느린 외부 동기 API를 `def`로 감싸 운영하면 서버 전체에 장애가 전파되나요?**
>   **A.** 일반 `def` 핸들러와 동기 의존성은 Starlette가 내부적으로 AnyIO 워커 스레드풀(`CapacityLimiter`, 기본 최대 40개)에 오프로딩하므로, 외부 응답 지연으로 40개의 동시 요청이 스레드를 모두 점유하면 같은 워커 프로세스 내 다른 모든 `def` 엔드포인트와 동기 `Depends` 함수들이 스레드 대기열에 갇혀 연쇄 타임아웃되기 때문입니다.
> * **Q. `@app.on_event("startup")` 대신 `lifespan` 컨텍스트 매니저를 써야 하는 구조적 이유는 무엇인가요?**
>   **A.** 초기화(`yield` 이전)와 종료 정리(`yield` 이후 `finally`)를 단일 스코프로 묶어 모듈 전역 가변 변수 없이 `request.state`로 리소스를 안전하게 전달할 수 있고, 기동 중 예외 발생이나 `SIGTERM` 종료 시 리소스가 역순으로 누수 없이 회수됨을 보장하기 때문입니다.
> * **Q. `StreamingResponse`를 반환하는 엔드포인트에서 `Depends(get_db)`로 세션을 주입받았더니 쿼리는 5ms 만에 끝났는데도 DB 커넥션 풀이 고갈되었습니다. 원인과 해결책은?**
>   **A.** `Depends`의 기본 종료 스코프가 `scope="request"`여서 경로 함수 반환 시점이 아니라 클라이언트로 스트리밍 전송이 완전히 끝난 뒤에야 `yield` 이후의 세션 종료 코드가 실행되기 때문이므로, `Depends(get_db, scope="function")`으로 함수 반환 직후 세션을 닫거나 핸들러 내부에서 짧은 `async with` 블록으로 세션을 직접 여닫아 해결합니다.

---

## 구획 7. 실시간 SSE 스트리밍, 비동기 브로커와 프로덕션 프로브 (`8.4 → 9.0`)

---

<a id="sse-cancellation-broker-and-probes"></a>
### `8.4` [Bridge 6] 멘탈 모델 브리지: 실시간 취소 전파 · 브로커 분리 · 프로브

구획 6에서는 일반적인 단발성 HTTP 요청-응답의 수명주기와 DI 경계를 다뤘습니다. 실제 프로덕션 백엔드에서는 이 경계를 넘어서는 세 가지 운영 과제가 뒤따릅니다. **수십 초간 연결을 유지하는 실시간 스트리밍(SSE)**, **HTTP 응답 반환 이후로 분리되는 비동기 후속 작업**, 그리고 **롤링 배포와 외부 장애 속에서도 무중단을 유지하는 컨테이너 관측·제어 프로브**입니다.

Node.js(`AbortController`·`ReadableStream`, `BullMQ`·`KafkaJS`, `Terminus` 헬스체크) 환경에 익숙한 개발자가 Python 스택으로 이를 구현할 때 대조해야 할 핵심 메커니즘은 다음과 같습니다.

| 확장·운영 영역 | Node.js / NestJS 생태계 | Python 3.11+ + FastAPI & FastStream | 실무 핵심 차이점 |
| :--- | :--- | :--- | :--- |
| **SSE 연결 중단 감지** | `req.on('close')` + `AbortSignal`을 하위 `fetch`에 명시 전달 | **`StreamingResponse`가 제너레이터에 `CancelledError` 자동 주입** | 동기 제너레이터 전달 시 40-스레드풀 점유 및 즉시 취소 불가 함정이 발생합니다 |
| **경량 후처리 vs 큐** | `setImmediate`(유실 위험) vs `BullMQ` / `KafkaJS` | **`BackgroundTasks`(인메모리)** vs **`FastStream`(영속 브로커)** | `BackgroundTasks`는 응답 직후 동일 프로세스에서 돌며 재배포·크래시 시 증발합니다 |
| **메시지 검증·ACK** | 수동 JSON 파싱 + 핸들러 내 `ack()`/`nack()` 제어 | Pydantic 모델 자동 검증 + **`AckPolicy.NACK_ON_ERROR`** | 재전송(At-least-once)에 대비한 `event_id` 기준 컨슈머 멱등성이 필수입니다 |
| **K8s 헬스·메트릭** | `@nestjs/terminus` Liveness / Readiness 분리 | **`/healthz`(루프 생존) · `/readyz`(외부 연결·드레이닝) · `/metrics`** | `/healthz`에 DB 쿼리 포함 시 일시 순단이 전체 파드 연쇄 재시작으로 번집니다 |

---

<a id="sse-streaming-and-client-disconnect"></a>
### `8.6` 실시간 SSE 스트리밍과 클라이언트 이탈 시 업스트림 취소 전파

LLM 토큰 스트리밍이나 실시간 진행률 푸시에는 단방향 텍스트 스트림인 **SSE(Server-Sent Events, `text/event-stream`)**와 Starlette/FastAPI의 `StreamingResponse` 조합이 표준으로 쓰입니다. 이때 프론트엔드 사용자가 첫 두 문장만 보고 브라우저 탭을 닫거나 `AbortController.abort()`를 호출했을 때 서버가 이를 즉시 감지하지 못하면, 아무도 읽지 않는 응답을 만드느라 고가의 vLLM/GPU 워커와 외부 LLM API 토큰 비용을 끝까지 낭비하게 됩니다.

여기에 `8.2`절에서 다뤘던 의존성 스코프 함정까지 겹치면, 스트리밍이 유지되는 내내 DB 커넥션까지 반환되지 않는 복합 장애로 이어집니다.

Starlette의 `StreamingResponse`(`starlette/responses.py`)는 ASGI 채널과 Python 코루틴 취소 메커니즘을 결합해 클라이언트 이탈을 제너레이터 내부로 전파합니다.

* **이중 감시와 취소 주입 메커니즘:** `StreamingResponse.__call__`은 바디 청크를 밀어내는 `stream_response(send)`와 인바운드 연결 끊김(`http.disconnect`)을 감시하는 `listen_for_disconnect(receive)`를 AnyIO 태스크 그룹으로 병행 실행하거나(ASGI < 2.4), ASGI 2.4+ 환경에서 끊어진 소켓에 `send()`를 시도할 때 발생하는 `OSError`를 `ClientDisconnect`로 변환합니다.
* **`CancelledError` 전파와 업스트림 연쇄 종료:** 클라이언트 연결 종료가 감지되면 태스크 스코프가 취소되면서 토큰을 생성하던 비동기 제너레이터(`async def ... yield`)의 다음 `await` 또는 `yield` 지점에 **`asyncio.CancelledError`**가 주입됩니다. 이때 업스트림 LLM HTTP 스트림(`async with http_client.stream(...)`)을 컨텍스트 매니저나 `try / finally`로 감싸 두면, 취소와 동시에 업스트림 소켓이 즉시 닫혀 백엔드 추론 엔진도 생성을 멈춥니다(`await request.is_disconnected()` 보조 확인도 병행할 수 있습니다).

`StreamingResponse` 구현 시 프로덕션 리소스를 고갈시키는 두 가지 대표 함정은 반드시 피해야 합니다.

* **동기 제너레이터(`def stream(): yield`) 전달로 인한 스레드풀 점유:** 비동기 제너레이터(`async def`) 대신 일반 동기 제너레이터를 넘기면 Starlette는 내부적으로 `iterate_in_threadpool`을 사용해 `7.7`절에서 본 **AnyIO 40-스레드풀** 중 하나를 점유합니다. 클라이언트가 연결을 끊어도 블로킹 중인 다음 `next()` 호출이 끝날 때까지 스레드를 강제 회수할 수 없어 동시 스트리밍 40개면 서버 전체의 동기 경로가 마비됩니다.
* **`except BaseException:` 포착 또는 `await` 없는 루프:** 제너레이터 내부에서 광범위한 `except BaseException:`으로 `CancelledError`를 삼키거나 `await` 양보 지점 없이 긴 동기 루프를 돌면 취소 신호가 무시되어 유령 추론이 끝까지 계속됩니다.

```python
import asyncio
from collections.abc import AsyncIterator
from fastapi import Depends, FastAPI, Request
from fastapi.responses import StreamingResponse
import httpx

app = FastAPI()

async def verify_quota_and_close_db() -> AsyncIterator[int]:
    # 구획 6.4 연계: scope="function"과 결합해 스트리밍 시작 전에 DB 세션을 즉시 반납
    yield 42

async def llm_sse_generator(
    request: Request,
    upstream_client: httpx.AsyncClient,
    prompt: str,
) -> AsyncIterator[str]:
    try:
        # async with로 업스트림 스트림을 묶어야 취소 시 소켓이 즉시 닫혀 GPU 추론이 중단됨
        async with upstream_client.stream(
            "POST",
            "https://llm-internal.example.org/v1/stream",
            json={"prompt": prompt},
        ) as upstream_resp:
            async for line in upstream_resp.aiter_lines():
                if await request.is_disconnected():
                    break
                if line:
                    yield f"data: {line}\n\n"
    except asyncio.CancelledError:
        # 구획 1.3 규율: 정리 작업 후 반드시 재전파해야 Starlette 취소 스코프가 정상 종료됨
        raise
    finally:
        # 스트림 메트릭 기록 등 결정적 종료 처리
        pass

@app.get("/chat/stream")
async def stream_chat(
    request: Request,
    prompt: str,
    _user_id: int = Depends(verify_quota_and_close_db, scope="function"),
) -> StreamingResponse:
    client: httpx.AsyncClient = request.state.http_client
    return StreamingResponse(
        llm_sse_generator(request, client, prompt),
        media_type="text/event-stream",
    )
```

---

<a id="background-tasks-vs-faststream-broker"></a>
### `8.8` 인메모리 BackgroundTasks의 한계와 비동기 브로커(FastStream) 분리

주문 완료 후 영수증 이메일을 발송하거나 결제 완료 이벤트를 정산 파이프라인으로 넘길 때, API 응답 지연을 줄이겠다며 FastAPI 내장 `BackgroundTasks`에 모든 비동기 후처리를 밀어 넣는 경우가 많습니다. 하지만 `BackgroundTasks`는 영속 큐가 아니라 **현재 워커 프로세스 메모리에 얹힌 단순 콜백 리스트**일 뿐이어서, Kubernetes 롤링 업데이트나 `OOMKilled`가 발생하는 순간 대기 중이던 작업이 흔적도 없이 영구 유실됩니다.

작업 유실 허용 여부와 부하 격리 수준에 따라 인메모리 태스크와 외부 메시지 브로커의 아키텍처 경계는 명확히 갈립니다.

* **Starlette `BackgroundTasks`의 실행 원리와 한계:** `Response.__call__`이 클라이언트로 HTTP 응답 바디 전송을 마친 직후, **동일한 Uvicorn 워커 프로세스 내부에서 등록된 함수들을 순차 실행**합니다. 디스크 영속화, 실패 시 재시도(Retry), DLQ(Dead Letter Queue), 백프레셔, 다중 워커 분산 소비 기능이 전무합니다. 게다가 무거운 동기 함수(`def`)를 대량으로 등록하면 이 역시 AnyIO 40-스레드풀을 잠식해 메인 HTTP API 처리량까지 떨어뜨립니다.
* **`FastStream` 기반 비동기 브로커와 `AckPolicy`:** 결제·정산·알림 파이프라인처럼 유실이 허용되지 않는 작업은 RabbitMQ, Kafka, Redis Streams 같은 외부 영속 브로커와 Python 비동기 메시징 프레임워크인 **`FastStream`**으로 프로세스를 분리합니다. `FastStream`은 구획 3의 Pydantic 모델을 컨슈머 시그니처에 그대로 선언해 메시지를 검증하며, `AckPolicy.NACK_ON_ERROR`(또는 `MANUAL`)를 통해 핸들러가 예외 없이 완주한 뒤에만 브로커에 ACK/오프셋 커밋을 보냅니다.
* **최소 1회 전달(At-least-once)과 컨슈머 멱등성:** 핸들러 도중 예외나 네트워크 순단이 발생하면 브로커가 메시지를 재전달(Redelivery)하므로 동일 메시지가 2회 이상 유입될 수 있습니다. 따라서 모든 컨슈머는 반드시 `event_id` / `message_id` 기준 **멱등성(Idempotency — DB Unique 제약 업서트 또는 상태 머신 전이 검사)**을 갖춰야 하며, 프로듀서 측 DB 트랜잭션과의 원자성이 필요할 때는 `6.3`절의 **Transactional Outbox 패턴**과 결합합니다.

트레이드오프 관점에서는 **과잉 엔지니어링과 데이터 유실의 경계 설정**이 중요합니다. 단 한 건도 유실되면 안 되는 결제·재고·외부 웹훅 발송을 `BackgroundTasks`에 넣으면 정합성 사고가 나지만, 반대로 유실되어도 무방한 단순 접속 감사 로그나 인메모리 캐시 워밍업 하나 때문에 Kafka 클러스터를 도입하면 운영 복잡도가 과도해집니다. **"프로세스가 지금 당장 강제 종료되어도 비즈니스 손실이 없는가?"**를 기준으로 내장 태스크와 외부 브로커를 가르는 것이 실무 원칙입니다.

```python
from faststream import AckPolicy, FastStream
from faststream.rabbit import RabbitBroker
from pydantic import BaseModel, ConfigDict, StrictInt

broker = RabbitBroker("amqp://guest:guest@localhost:5672/")
worker_app = FastStream(broker)

class OrderPaidEvent(BaseModel):
    # 구획 3 규율: 브로커 인바운드 페이로드도 엄격한 타입 검증 적용
    model_config = ConfigDict(strict=True)
    event_id: str
    order_id: StrictInt

async def settle_order_idempotently(event_id: str, order_id: int) -> None:
    # DB Unique(event_id) 테이블 삽입 또는 상태 전이 조건부 UPDATE로 중복 실행 방어
    pass

@broker.subscriber("orders.paid", ack_policy=AckPolicy.NACK_ON_ERROR)
async def handle_order_paid(event: OrderPaidEvent) -> None:
    # 정상 반환 시 ACK 전송, 예외 발생 시 NACK 후 브로커 정책에 따라 재전달/DLQ 이동
    await settle_order_idempotently(event.event_id, event.order_id)
```

---

<a id="healthz-readyz-metrics-probes"></a>
### `9.0` 프로덕션 관측·제어 프로브 3종 분리 (/healthz, /readyz, /metrics)

API 서버와 메시징 워커를 컨테이너 오케스트레이터(Kubernetes, ECS)에 올릴 때 가장 흔히 저지르는 치명적 실수는 단일 `/health` 엔드포인트 하나만 만들어 그 안에서 DB `SELECT 1`과 브로커 핑을 검사하고, 이를 **Liveness Probe와 Readiness Probe 양쪽에 똑같이 연결하는 것**입니다.

이 상태에서 DB 페일오버나 네트워크 순단으로 DB 응답이 단 10초만 지연되면, 멀쩡히 살아 있는 모든 API 파드의 Liveness 프로브가 동시에 실패합니다. 오케스트레이터는 모든 파드가 죽었다고 오판해 정상 파드들을 일제히 강제 종료·재시작(`CrashLoopBackOff`)시키고, 부팅 시 몰리는 재연결 폭풍이 복구 중인 DB마저 다시 쓰러뜨리는 연쇄 대장애를 일으킵니다.

무중단 운영을 위해서는 프로브의 목적에 따라 세 엔드포인트의 역할과 실행 비용을 철저히 분리해야 합니다.

1. **Liveness (`/healthz` — "이 프로세스를 죽이고 새로 띄워야 하는가?"):** 오직 현재 Python 워커 프로세스와 `asyncio` 이벤트 루프가 멈추지 않고 응답할 수 있는지만 즉시 반환합니다. **외부 DB, Redis, 브로커 I/O를 호출하지 않아야 합니다.** `1.8`절·`7.7`절에서 본 잘못된 동기 블로킹이나 데드락으로 이벤트 루프 자체가 영구 정지했을 때만 실패하여 파드를 재시작시켜야 합니다.
2. **Readiness (`/readyz` — "지금 이 파드로 신규 트래픽을 보내도 되는가?"):** 짧은 타임아웃(`asyncio.timeout(1.0)`) 안에 DB 커넥션 풀(`SELECT 1`)과 메시지 브로커 연결 상태, 그리고 **`SIGTERM` 종료 드레이닝 플래그(`draining == True` 시 즉시 `503` 반환)**를 검사합니다. 실패하더라도 파드를 죽이지 않고 Load Balancer / K8s Service 엔드포인트 목록에서만 즉시 제외해 장애 파드로 가는 트래픽을 차단합니다.
3. **Metrics (`/metrics` — "시스템 내부 상태와 지연 분포는 어떠한가?"):** 요청 지연 시간 히스토그램, 인플라이트 요청 수, 스레드풀/DB 풀 사용량, 컨슈머 큐 랙(Lag) 등 Prometheus 풀링 지표를 별도로 노출하며, 내부망 전용 포트나 네트워크 정책으로 외부 공인망 노출을 차단합니다.

운영 시에는 **롤링 배포 중 인플라이트 요청 단절(502 Bad Gateway) 방지와 드레이닝 연동**도 함께 챙겨야 합니다. Kubernetes가 파드를 내릴 때 `SIGTERM` 전송과 로드밸런서(Ingress/kube-proxy) 엔드포인트 제거 전파는 비동기로 동시에 진행되어 수 초간 시간차가 발생합니다. `8.0`절의 `lifespan` 종료 구간이나 시그널 핸들러 초입에 `app.state.is_draining = True`를 먼저 세팅해 `/readyz`가 `503`을 반환하게 하고 짧은 유예 시간(`preStop` 훅 등)을 두면, 로드밸런서에서 파드가 완전히 빠진 뒤에 안전하게 `engine.dispose()`를 수행하는 무중단 그레이스풀 셧다운이 완성됩니다.

```python
import asyncio
from fastapi import APIRouter, Request, Response, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

probe_router = APIRouter(tags=["probes"])

@probe_router.get("/healthz")
async def liveness_probe() -> dict[str, str]:
    # 외부 I/O 절대 금지: 이벤트 루프가 코루틴을 스케줄링할 수 있는지만 확인
    return {"status": "alive"}

@probe_router.get("/readyz")
async def readiness_probe(request: Request, response: Response) -> dict[str, str]:
    # 1. SIGTERM 수신 후 종료 드레이닝 중이면 즉시 503을 반환해 신규 트래픽 유입 차단
    if getattr(request.app.state, "is_draining", False):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "draining"}

    # 2. 외부 인프라 의존성은 짧은 타임아웃으로 격리해 검사
    engine: AsyncEngine = request.state.engine
    try:
        async with asyncio.timeout(1.0), engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready"}
```

---

### 구획 7 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **LLM 토큰 등 실시간 SSE 스트리밍** | `StreamingResponse`가 `http.disconnect`·소켓 `OSError` 감지 시 비동기 제너레이터에 `CancelledError` 자동 주입 | 동기 제너레이터(`def`) 전달 시 40-스레드풀 고갈 및 즉시 취소 불가, 업스트림 소켓 미정리·`CancelledError` 삼킴 시 유령 GPU 추론 지속 | **`async def` 제너레이터 + `async with client.stream()` + `CancelledError` 재전파** (DB `Depends`는 `scope="function"`) |
| **비핵심 경량 후처리 (단순 감사 로그)** | `BackgroundTasks`가 HTTP 응답 전송 직후 동일 Uvicorn 워커 프로세스 내에서 콜백을 순차 실행 | 무거운 외부 브로커 과잉 도입 시 운영 복잡도 증가, 반대로 무거운 동기 작업 등록 시 40-스레드풀 잠식 | 유실 허용 범위 내에서 별도 인프라 없이 **FastAPI 내장 `BackgroundTasks` (`async def` 권장)** 사용 |
| **결제·정산·알림 등 유실 불가 이벤트** | 외부 영속 브로커와 `FastStream`이 Pydantic 모델 검증 후 `AckPolicy.NACK_ON_ERROR`로 완료 시에만 ACK 전송 | `BackgroundTasks` 인메모리 실행 방치 시 파드 재배포·`OOMKilled` 순간 작업 영구 증발, 재전달 시 중복 실행 | **`FastStream` + 영속 브로커 + `NACK_ON_ERROR` + `event_id` 멱등성** (필요 시 Transactional Outbox 결합) |
| **컨테이너 생존 검사 vs 트래픽 인입 제어** | `/healthz`는 이벤트 루프 생존만, `/readyz`는 `asyncio.timeout` 내 DB·브로커·드레이닝 플래그를 검사해 트래픽만 분리 제어 | 단일 `/health`에서 DB 조회 후 Liveness/Readiness 공용 사용 시 외부 DB 일시 순단만으로 정상 파드 연쇄 재시작(`CrashLoopBackOff`) | **`/healthz`(순수 루프 체크)와 `/readyz`(`asyncio.timeout` DB·드레이닝 체크) 분리** (`/metrics`는 내부망 격리) |

> **면접 꼬리질문 1문장 방어선**
> * **Q. FastAPI `StreamingResponse`에서 사용자가 브라우저를 닫았을 때 서버 코루틴은 이를 어떻게 알게 되며, 업스트림 LLM 호출을 멈추려면 어떻게 작성해야 하나요?**
>   **A.** Starlette가 `http.disconnect` 수신 또는 소켓 전송 `OSError` 감지 시 스트리밍 비동기 제너레이터 내부로 `asyncio.CancelledError`를 주입하므로, 업스트림 HTTP 스트림을 `async with` 컨텍스트로 감싸고 `CancelledError`를 삼키지 않고 재전파하면 소켓이 즉시 닫혀 추론이 중단됩니다.
> * **Q. `StreamingResponse`에 `async def` 대신 일반 `def` 제너레이터를 넘기면 어떤 문제가 생기나요?**
>   **A.** Starlette가 동기 제너레이터를 AnyIO 40-스레드풀에서 순회(`iterate_in_threadpool`)하기 때문에 장기 스트리밍 연결이 워커 스레드를 고갈시키고, 클라이언트 연결 종료 시에도 블로킹 중인 다음 `next()` 완료 전까지 즉시 취소되지 않습니다.
> * **Q. 중요한 이메일 발송이나 정산 후처리에 `BackgroundTasks` 대신 메시지 브로커(`FastStream`)를 써야 하는 이유와 컨슈머 필수 구현 사항은 무엇인가요?**
>   **A.** `BackgroundTasks`는 응답 직후 동일 프로세스 메모리에서 실행되어 재배포나 크래시 시 작업이 영구 증발하기 때문이며, 브로커의 `NACK_ON_ERROR` 재전달 특성상 컨슈머는 반드시 `event_id` 기준 멱등성 처리를 구현해야 합니다.
> * **Q. Kubernetes Liveness 프로브(`/healthz`) 내부에 DB `SELECT 1` 검사를 넣으면 안 되는 이유는 무엇인가요?**
>   **A.** DB가 잠시만 느려져도 모든 API 파드의 Liveness가 실패해 K8s가 정상적인 파드들까지 일제히 재시작시키며 서비스 전체가 무너지므로, 외부 의존성 검사는 트래픽 유입만 잠시 빼주는 Readiness(`/readyz`)에만 짧은 타임아웃과 함께 배치해야 합니다.

---

## 구획 8. pytest-asyncio 비동기 통합 테스트와 상태 완전 격리 (`9.2 → 10.0`)

---

<a id="pytest-asyncio-httpx-vs-supertest"></a>
### `9.2` [Bridge 7] 멘탈 모델 브리지: Jest/Supertest → pytest-asyncio / httpx

구획 1에서 출발한 Python 런타임(`asyncio`), 검증기(`Pydantic`), 비동기 데이터 계층(`SQLAlchemy`·`SAVEPOINT`), 웹 프레임워크(`ASGI`·`FastAPI DI`)는 마지막 단계인 **비동기 통합 테스트**에서 하나의 인메모리 파이프라인으로 합쳐집니다.

Jest + Supertest 조합에서는 `describe` 블록 안에 지역 변수를 선언하고 `beforeAll`·`beforeEach`·`afterEach` 콜백으로 상태를 덮어쓰는 명령형 구조를 주로 사용합니다. 반면 Python 표준인 `pytest`는 **테스트 함수의 파라미터 이름만으로 의존성 그래프를 조립하고 `0.6`절의 `yield` 프로토콜로 정리(Teardown)를 강제하는 선언형 Fixture DI 모델**로 동작합니다. 여기에 `asyncio` 루프 수명주기와 DB 커넥션 풀의 결합 규칙을 정확히 맞추어야 테스트 간 오염과 비결정적 실패(Flaky Test)를 구조적으로 차단할 수 있습니다.

| 테스트·격리 영역 | TypeScript + Jest / Supertest | Python 3.11+ + `pytest-asyncio` & `httpx` | 실무 핵심 차이점 |
| :--- | :--- | :--- | :--- |
| **준비·정리(Setup/Teardown)** | `beforeEach` / `afterEach` 콜백과 블록 클로저 변수 공유 | **`@pytest_asyncio.fixture` 인자 주입 + `yield` 정리** | `try / finally`가 결합된 `yield` 하나로 리소스 주입과 역순 회수를 일원화합니다 |
| **이벤트 루프 수명주기** | 프로세스(워커)당 단일 Node.js 이벤트 루프 유지 | 기본값은 **테스트 함수마다 새 이벤트 루프 생성·폐기** | 세션 스코프 DB 풀 재사용 시 `Future attached to a different loop` 에러가 발생합니다 |
| **DI 대역(Mock/Stub) 교체** | NestJS `TestingModule.overrideProvider()` | **`app.dependency_overrides[orig_fn] = fake_fn`** | 앱 전역 딕셔너리를 변이시키므로 종료 시 `.clear()` 누락 시 후속 테스트가 오염됩니다 |
| **인메모리 호출 & DB 격리** | `supertest(app)` + 테이블 `TRUNCATE` 초기화 | **`httpx.ASGITransport`** + **`create_savepoint` 롤백** | 앱 내부 `session.commit()`을 `SAVEPOINT`에 가둬 디스크 커밋 없이 고속 복구합니다 |

---

<a id="pytest-fixture-yield-and-scopes"></a>
### `9.4` pytest Fixture 실행 모델: 시그니처 주입, yield Teardown, 스코프 계층

본격적인 비동기 격리 패턴으로 들어가기 전, Jest 사용자의 시선에서 `pytest`와 `pytest-asyncio`가 리소스를 생성하고 파기하는 세 가지 기본 규칙을 먼저 고정할 필요가 있습니다.

1. **함수 인자 이름 기반 자동 DI:** FastAPI의 `Depends`와 유사하게, 테스트 함수나 하위 픽스처가 `async def test_create_order(client: AsyncClient, db_session: AsyncSession):`처럼 인자 이름을 선언하면 `pytest`가 등록된 `@pytest.fixture` / `@pytest_asyncio.fixture` 중 동명의 함수를 찾아 실행 그래프를 위상 정렬한 뒤 반환값을 주입합니다.
2. **`yield` 단일 스코프 Teardown:** 픽스처 함수 안에서 `return` 대신 `yield resource`를 사용하면, 테스트 함수 본문이 실행되는 동안 픽스처가 `yield` 지점에 멈춰 대기합니다. 테스트가 성공하든 `AssertionError`로 실패하든 제어가 즉시 `yield` 다음 줄(`finally:` 블록)로 돌아와 커넥션 롤백이나 오버라이드 초기화를 결정적으로 완수합니다.
3. **스코프(`scope`) 계층 제약:** 픽스처는 재사용 범위에 따라 `function`(기본값: 매 테스트 함수마다 재생성) → `module` → `session`(전체 테스트 스위트 실행 중 단 1회 생성) 스코프를 가집니다. 상위 스코프(`session`) 픽스처는 하위 스코프(`function`) 픽스처에 의존할 수 없으며, 비동기 픽스처에서는 이 스코프가 **어느 이벤트 루프에 소켓을 귀속시킬 것인가**와 직결됩니다.

---

<a id="event-loop-scope-mismatch-alignment"></a>
### `9.6` 이벤트 루프 스코프 불일치(Future attached to a different loop)와 정렬 전략

통합 테스트 속도를 높이기 위해 구획 4~5에서 다룬 `create_async_engine()` 픽스처를 `scope="session"`으로 선언해 전체 테스트가 커넥션 풀을 공유하도록 구성하면, 첫 번째 테스트 함수는 멀쩡히 성공하지만 **두 번째 테스트 함수가 DB 쿼리를 `await`하는 순간 `RuntimeError: Task ... got Future attached to a different loop` 예외를 내며 즉시 실패**합니다.

Node.js(Jest)에서는 테스트 파일 전체가 처음부터 끝까지 하나의 libuv 이벤트 루프 위에서 돌기 때문에 사실상 겪지 않는 Python `asyncio` 고유의 장애입니다. 에러의 근본 원인은 **DB 커넥션 풀의 수명(`session`)**과 **기본 테스트 이벤트 루프의 수명(`function`)**이 서로 어긋나 있기 때문입니다.

* **소켓·프리미티브의 이벤트 루프 귀속:** `pytest-asyncio`의 기본 설정은 테스트 간 간섭을 막기 위해 각 테스트 함수(`scope="function"`)마다 새로운 `asyncio` 이벤트 루프를 생성하고 테스트 종료 즉시 루프를 닫아 버립니다. 반면 `scope="session"`으로 생성된 `AsyncEngine`의 커넥션 풀은 첫 번째 테스트(루프 1)에서 맺은 `asyncpg` 커넥션을 닫지 않고 풀에 캐싱해 둡니다. 이때 해당 커넥션 내부의 비동기 소켓 리더·라이터와 `asyncio.Lock`·`Queue`·`Future` 객체들은 **생성 당시 활성 상태였던 '루프 1'에 영구 바인딩**됩니다.
* **교차 루프 참조 충돌:** 이어서 실행된 두 번째 테스트는 새로 만들어진 '루프 2' 위에서 돌면서 풀에 남아 있던 커넥션을 체크아웃해 `await`를 시도합니다. 현재 실행 중인 루프(루프 2)와 커넥션 내부 `Future`가 결속된 루프(루프 1, 이미 종료됨)가 다르므로 `asyncio` 런타임이 즉시 `RuntimeError`를 발생시킵니다.
* **두 가지 표준 정렬 해법:**
  1. **단일 세션 루프 통합 (`loop_scope="session"`):** `pytest-asyncio >= 0.23` 환경의 `pyproject.toml`에서 `asyncio_default_fixture_loop_scope = "session"`과 `asyncio_default_test_loop_scope = "session"`을 설정(또는 개별 `@pytest.mark.asyncio(loop_scope="session")` 지정)하여 세션 스코프 엔진과 모든 테스트가 단 하나의 이벤트 루프를 공유하게 맞춥니다.
  2. **커넥션 풀링 비활성화 (`NullPool`):** 함수마다 독립 이벤트 루프를 새로 여는 엄격한 격리를 유지해야 한다면, `6.6`절의 Alembic에서처럼 엔진에 `poolclass=NullPool`을 지정해 사용이 끝난 커넥션이 다음 테스트 루프로 넘어가지 않고 즉시 물리 종료되도록 강제합니다.

트레이드오프 측면에서는 **속도와 루프 상태 격리의 균형**을 맞춰야 합니다. `NullPool` + 함수별 이벤트 루프(전략 B)는 한 테스트가 남긴 미취소 백그라운드 태스크가 다음 테스트로 넘어오지 않는 철저한 루프 격리를 제공하지만, 매 테스트마다 PostgreSQL TCP/TLS 핸드셰이크를 새로 맺어야 해 수백 개 규모의 통합 테스트 스위트 실행 시간이 크게 늘어납니다. 따라서 일반 API·DB 통합 테스트 스위트는 **세션 단일 루프(전략 A) + `10.0`절의 `SAVEPOINT` 롤백**을 기본 표준으로 채택하고, 장기 백그라운드 루프 오염을 검증하는 특수 테스트만 별도 분리하는 것이 실무 정석입니다.

```python
# [전략 A] pyproject.toml 설정 (고속 통합 테스트 표준)
# [tool.pytest.ini_options]
# asyncio_mode = "auto"
# asyncio_default_fixture_loop_scope = "session"
# asyncio_default_test_loop_scope = "session"

import pytest_asyncio
from collections.abc import AsyncIterator
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.pool import NullPool

# [전략 A용] 세션 루프와 수명을 일치시킨 고성능 공유 엔진 픽스처
@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def shared_async_engine() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine("postgresql+asyncpg://app:pw@localhost:5432/test_db")
    try:
        yield engine
    finally:
        await engine.dispose()

# [전략 B용] 함수 스코프 루프 환경에서 루프 간 소켓 잔류를 원천 제거하는 NullPool 엔진
@pytest_asyncio.fixture(scope="function")
async def isolated_loop_engine() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        "postgresql+asyncpg://app:pw@localhost:5432/test_db",
        poolclass=NullPool,
    )
    try:
        yield engine
    finally:
        await engine.dispose()
```

---

<a id="dependency-overrides-isolation"></a>
### `9.8` app.dependency_overrides 메커니즘과 테스트 간 오염 차단 규율

`8.2`절에서 구축한 FastAPI `Depends()` 트리는 통합 테스트에서 외부 결제 게이트웨이, JWT 인증 검증기, DB 세션을 테스트 대역(Stub/Fake)으로 손쉽게 갈아끼울 수 있는 강력한 확장점을 제공합니다.

하지만 여러 테스트 파일이 모듈에 선언된 단일 `app = FastAPI()` 인스턴스를 공유할 때, 앞선 관리자 API 테스트에서 `app.dependency_overrides[get_current_user] = fake_admin`을 주입하고 정리를 빠뜨리면 치명적인 부작용이 생깁니다. 뒤이어 실행되는 비인가 차단(`401`/`403`) 검증 테스트까지 모두 `fake_admin` 권한을 그대로 물려받아 통과해 버리는 **거짓 양성(False Positive)과 실행 순서 의존성(Flaky Test)**이 발생합니다.

FastAPI 의존성 해결기(`fastapi/dependencies/utils.py`의 `solve_dependencies`)가 오버라이드를 처리하는 내부 구조는 매우 직관적입니다.

* **원본 함수 참조 기반 딕셔너리 룩업:** `app.dependency_overrides`는 FastAPI 앱 인스턴스에 귀속된 평범한 전역 `dict[Callable, Callable]`입니다. 라우터가 의존성 트리의 각 노드(`Dependant.call`)를 실행하기 직전 `dependency_overrides.get(original_fn)`을 먼저 확인하여 매핑된 대역 함수가 있으면 원래 함수 대신 실행합니다. 문자열 이름이 아니라 **실제 함수 객체 참조**를 키로 쓰기 때문에, 라우트 핸들러가 직접 주입받지 않는 3단계 아래의 깊은 하위 의존성도 호출부 코드 수정 없이 정확히 교체할 수 있습니다.
* **결정적 복원 규율:** 전역 가변 딕셔너리를 건드리므로 반드시 `yield` 픽스처의 `try / finally` 블록 안에서 `app.dependency_overrides.clear()`(또는 중첩 오버라이드를 보존해야 할 때는 변경한 키만 `pop` / 이전 값 복원)를 호출하거나, 아예 테스트마다 `create_app()` 애플리케이션 팩토리를 호출해 깨끗한 `FastAPI` 인스턴스를 새로 생성해야 합니다.

실무에서는 **동일 프로세스 동시성 및 `clear()` 충돌**도 주의해야 합니다. 하나의 테스트가 `db_session` 픽스처(내부에서 `get_db` 오버라이드)와 `as_admin_user` 픽스처(내부에서 `get_current_actor` 오버라이드)를 동시에 사용할 때, 안쪽 픽스처가 종료되면서 무작정 `app.dependency_overrides.clear()`를 호출하면 바깥 픽스처의 오버라이드까지 날려 버릴 수 있습니다. 최상위 클라이언트 픽스처의 최종 정리에서는 `.clear()`를 쓰되, 개별 기능 픽스처에서는 아래 코드처럼 해당 키만 안전하게 제거(`pop`)하거나 테스트별 `create_app()` 팩토리를 쓰는 것이 가장 견고합니다.

```python
from collections.abc import Iterator
from fastapi import Depends, FastAPI
import pytest

def create_app() -> FastAPI:
    application = FastAPI()

    @application.get("/admin/audit")
    async def read_audit(actor: str = Depends(get_current_actor)) -> dict[str, str]:
        return {"actor": actor}

    return application

async def get_current_actor() -> str:
    return "anonymous"

app = create_app()

@pytest.fixture()
def as_admin_user() -> Iterator[None]:
    # 기존에 다른 픽스처(예: get_db)가 등록한 오버라이드를 덮어쓰지 않도록 키 단위 정밀 복원
    previous = app.dependency_overrides.get(get_current_actor)
    app.dependency_overrides[get_current_actor] = lambda: "test-superadmin"
    try:
        yield
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_current_actor, None)
        else:
            app.dependency_overrides[get_current_actor] = previous
```

---

<a id="asgi-transport-and-savepoint-rollback"></a>
### `10.0` 완결 아키텍처: 인메모리 ASGITransport와 create_savepoint 롤백 격리

실제 PostgreSQL을 띄워 놓고 수백 개의 API 통합 테스트를 돌릴 때 매 테스트마다 모든 테이블을 `TRUNCATE ... CASCADE`로 비우면 디스크 I/O 때문에 테스트가 극도로 느려집니다. 이를 해결하는 고전적 방법은 테스트 픽스처가 큰 트랜잭션을 열고 테스트가 끝나면 `rollback()`하는 것입니다.

하지만 여기에는 결정적인 장벽이 있었습니다. 프로덕션 서비스나 라우트 핸들러 코드는 정상 동작의 일부로 반드시 **`await session.commit()`(또는 `async with session.begin():`)을 직접 호출**합니다. 일반 세션을 주입하면 앱 코드가 호출한 `commit()`이 테스트 바깥의 트랜잭션까지 실제 DB 디스크에 영구 커밋해 버려, 테스트 종료 시점의 롤백이 무력화되고 다음 테스트에 더미 데이터가 그대로 노출됩니다.

네트워크 소켓 오버헤드를 없앤 **인메모리 ASGI 호출기**와 SQLAlchemy 2.0의 **`create_savepoint` 트랜잭션 결합 모드**를 조립하면 실제 프로덕션 코드 한 줄도 수정하지 않고 밀리초 단위의 일관된 DB 격리가 완성됩니다.

* **인메모리 `httpx.ASGITransport`:** `httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")`는 별도의 Uvicorn 서버 프로세스나 실제 TCP 루프백 소켓을 열지 않고, 테스트 이벤트 루프 안에서 `7.4`절에서 본 FastAPI의 ASGI 3-튜플 코루틴(`scope, receive, send`)을 직접 함수 호출로 구동합니다. 단, `ASGITransport` 단독으로는 `8.0`절의 앱 `lifespan` 이벤트를 자동 실행하지 않으므로, `lifespan` 초기화 리소스가 필요한 테스트에서는 픽스처에서 직접 주입하거나 `asgi-lifespan`(`LifespanManager`)과 결합해 기동합니다.
* **`join_transaction_mode="create_savepoint"`의 동작 구조:**
  1. 테스트 픽스처가 엔진에서 단일 커넥션(`conn`)을 꺼내 **최상위 물리 트랜잭션(`outer_tx = await conn.begin()`)**을 먼저 시작합니다.
  2. 이 `conn`에 바인딩된 테스트용 `AsyncSession`을 만들면서 `join_transaction_mode="create_savepoint"` 옵션을 부여해 `app.dependency_overrides[get_db]`로 주입합니다.
  3. 이제 애플리케이션 내부 코드가 `await session.commit()`이나 `async with session.begin():`, 심지어 부분 `session.rollback()`을 호출하더라도 SQLAlchemy가 이를 실제 `COMMIT` 대신 **중첩 `SAVEPOINT` 생성 및 해제(`RELEASE SAVEPOINT` / `ROLLBACK TO SAVEPOINT`)로 투명하게 치환**합니다.
  4. 같은 요청·후속 검증 쿼리 안에서는 커밋된 변경 사항이 그대로 조회되지만, 테스트 함수가 끝나는 `finally` 블록에서 `await outer_tx.rollback()` 단 한 줄이 실행되는 순간 모든 변경이 디스크 영속화 없이 즉시 원상 복구됩니다.

다만 `create_savepoint` 패턴이 커버하지 못하는 두 가지 경계 조건을 알고 있어야 테스트 사각지대를 피할 수 있습니다.

* **앱 내부에서 독립 커넥션·세션을 직접 여는 경로:** `5.4`절에서 본 병렬 쿼리용 `async with session_maker() as s:` 코드나 별도 백그라운드 워커가 주입된 `get_db`를 거치지 않고 엔진 풀에서 **새로운 물리 커넥션**을 직접 열면, 테스트 픽스처의 `conn`(`outer_tx`) 밖에서 실제 커밋이 일어나 버립니다. 이러한 경로는 세션 팩토리 자체를 픽스처로 오버라이드하거나 별도 격리 테스트로 분리해 실행 후 `TRUNCATE`로 정리해야 합니다.
* **`ASGITransport`의 `lifespan` 미실행 특성:** 앞서 짚었듯 `httpx.ASGITransport`는 요청 단위 ASGI 호출만 수행할 뿐 기동·종료 `lifespan` 훅을 자동으로 돌리지 않습니다. `request.state.http_client`처럼 `lifespan`이 세팅하는 상태에 의존하는 엔드포인트를 검증할 때는 테스트 픽스처에서 `asgi-lifespan`의 `async with LifespanManager(app):`로 앱을 감싼 뒤 `ASGITransport`에 전달해야 `AttributeError`를 막을 수 있습니다.

```python
from collections.abc import AsyncIterator
import httpx
import pytest_asyncio
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

# 구획 6의 앱 팩토리 및 get_db 의존성을 가져온다고 가정
from app.main import create_app
from app.api.deps import get_db

@pytest_asyncio.fixture(loop_scope="session")
async def db_session(shared_async_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    # 1. 단일 물리 커넥션 점유 및 최상위 외부 트랜잭션 시작
    async with shared_async_engine.connect() as conn:
        outer_tx = await conn.begin()
        # 2. 앱 내부의 commit()/rollback()을 모두 SAVEPOINT 경계 안으로 가둠
        session = AsyncSession(
            bind=conn,
            expire_on_commit=False,  # 구획 4.2 원칙 유지
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            await session.close()
            # 3. 테스트 중 발행된 모든 INSERT/UPDATE/SAVEPOINT를 디스크 흔적 없이 일괄 롤백
            await outer_tx.rollback()

@pytest_asyncio.fixture(loop_scope="session")
async def api_client(db_session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app: FastAPI = create_app()
    app.dependency_overrides[get_db] = lambda: db_session

    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            yield client
    finally:
        # 구획 8.3 원칙: 오버라이드 딕셔너리 결정적 정리
        app.dependency_overrides.clear()

async def test_transfer_commits_safely_inside_savepoint(
    api_client: httpx.AsyncClient,
) -> None:
    resp = await api_client.post(
        "/transfers",
        json={"account_id": 42, "dry_run": False, "amount": "10.50"},
    )
    assert resp.status_code == 200
    # 이 함수가 종료되는 즉시 db_session의 outer_tx.rollback()이 DB를 초기 상태로 되돌림
```

---

### 구획 8 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **세션 스코프 `AsyncEngine`과 테스트 루프 연동** | `pytest-asyncio`는 기본값으로 테스트마다 새 루프를 여닫으나, 풀에 캐싱된 소켓·`Future`는 생성 시점 루프에 영구 바인딩 | 기본 `function` 루프와 세션 스코프 엔진 풀 혼용 시 2번째 테스트부터 `Future attached to a different loop` 폭발 | **`loop_scope="session"` 통일** (함수 루프 강제 시엔 **`NullPool`** 지정) |
| **인증·외부 SDK·DB 의존성 대역 교체** | `solve_dependencies`가 실제 함수 객체 참조를 키로 전역 `app.dependency_overrides` 딕셔너리를 조회해 대역 실행 | 전역 `app.dependency_overrides` 설정 후 정리 누락 시 후속 비인가(`401`/`403`) 검증 테스트가 거짓 통과 | **`create_app()` 팩토리** 또는 **`yield` 픽스처 `finally` 내 키 단위 복원 / `.clear()`** |
| **실제 RDBMS 연동 API 통합 테스트 격리** | 인메모리 ASGI 호출기 + 외부 트랜잭션 위 `create_savepoint`로 앱 내부 `commit()`을 `SAVEPOINT` 해제·롤백으로 투명 치환 | 매 테스트 `TRUNCATE` 시 극심한 디스크 I/O 지연, 일반 세션 롤백 시 앱 내부 `commit()`이 디스크에 영구 반영 | **`httpx.ASGITransport` + `join_transaction_mode="create_savepoint"`** (`lifespan` 필요 시 `LifespanManager` 결합) |
| **별도 백그라운드 커넥션 생성 경로 검증** | `session_maker()` 직접 호출이나 백그라운드 워커는 주입된 `conn`(`outer_tx`) 밖에서 별도 물리 커넥션을 체크아웃 | 단일 `conn` 기반 `create_savepoint`만 신뢰 시 우회 경로의 실제 디스크 커밋이 다음 테스트로 누수 | **독립 테스트 모듈 분리 + 명시적 `TRUNCATE` 정리** (또는 세션 팩토리 오버라이드) |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `pytest-asyncio`에서 DB 엔진 픽스처를 `scope="session"`으로 두었을 때 두 번째 테스트부터 `Task got Future attached to a different loop` 에러가 나는 이유는 무엇인가요?**
>   **A.** `pytest-asyncio`가 기본적으로 함수마다 새 이벤트 루프를 열고 닫기 때문에, 첫 번째 테스트 루프에 바인딩된 채 커넥션 풀에 캐싱된 `asyncpg` 소켓·`Future`를 두 번째 테스트의 새 루프에서 `await`할 때 루프 참조가 충돌하기 때문이며 `loop_scope="session"`으로 루프를 통일하거나 `NullPool`을 사용해 해결합니다.
> * **Q. 애플리케이션 핸들러 내부에 `await session.commit()`이 포함되어 있는데도 테스트 종료 시 DB 데이터를 남김없이 롤백하려면 어떻게 구성해야 하나요?**
>   **A.** 테스트 픽스처에서 외부 물리 트랜잭션(`conn.begin()`)을 먼저 연 뒤 SQLAlchemy 2.0의 `AsyncSession(bind=conn, join_transaction_mode="create_savepoint")`를 주입하면, 앱의 `commit()`은 내부 `SAVEPOINT` 해제만 수행하고 테스트 종료 시 최상위 트랜잭션 `rollback()`으로 전체가 복구됩니다.
> * **Q. `httpx.ASGITransport`를 써서 FastAPI 앱을 테스트할 때 실제 Uvicorn 기동과 다른 주의점은 무엇인가요?**
>   **A.** TCP 소켓 없이 인메모리에서 ASGI 코루틴을 직접 호출하므로 빠르지만 앱의 `lifespan` 시작·종료 훅을 자동으로 실행하지 않으므로, `lifespan` 상태가 필요하면 `LifespanManager`나 별도 초기화 픽스처를 함께 구성해야 합니다.
> * **Q. `app.dependency_overrides`로 인증 의존성을 모킹할 때 병렬 실행이나 연속 테스트에서 가장 흔히 발생하는 실수는 무엇인가요?**
>   **A.** `dependency_overrides`는 앱 인스턴스 전역 딕셔너리이므로 `try / finally` 정리(`clear` 또는 키 복원)를 누락하면 다음 테스트까지 모킹된 권한이 유지되어 비인가 검증 테스트가 거짓 통과(False Positive)하게 됩니다.

---

## 부록 A. 단일 요청의 전 계층 관통 흐름 (0.0 → 10.0 타임라인)

클라이언트가 보낸 결제·스트리밍 API 요청 하나가 서버에 진입해 종료되고 통합 테스트로 검증되기까지, 앞서 학습한 8개 구획의 메커니즘은 아래 시간순 파이프라인으로 정확히 맞물려 돌아갑니다.

1. **프로세스 기동 및 모듈 초기화 (구획 1 · 3 · 6):** 워커 기동 시 모듈 최상위에서 `TypeAdapter`의 Rust 검증기와 `ContextVar` 키가 단 1회 컴파일·할당되고, Uvicorn이 `lifespan`의 `yield` 이전 코드를 실행해 `AsyncEngine`과 `httpx.AsyncClient` 풀을 열어 `request.state`에 등록한 뒤 소켓을 엽니다.
2. **ASGI 진입 및 컨텍스트 격리 (구획 2 · 6):** `uvloop` 기반 단일 스레드 이벤트 루프가 `async def app(scope, receive, send)` 코루틴을 스케줄링하고, 미들웨어가 `token = request_id_var.set(...)`으로 불변 HAMT 컨텍스트 스냅샷을 바인딩합니다(`finally`에서 `reset(token)` 보장).
3. **DI 해결 및 실행 경로 분기 (구획 6):** FastAPI가 `AsyncExitStack`을 열어 `Depends` 트리를 실행하며, `async def`는 이벤트 루프에서 직접 `await`하고 불가피한 동기 `def`만 AnyIO 40-스레드풀로 오프로딩합니다(스트리밍 핸들러의 DB 의존성은 `scope="function"`으로 조기 반납을 예약합니다).
4. **Rust 경계 입력 검증 (구획 3):** `pydantic-core`가 인바운드 JSON 바이트를 파싱하며 `ConfigDict(strict=True, extra="forbid")`로 타입 변조·오타 필드를 차단하고, 다형성 페이로드는 `Field(discriminator=...)` 해시 맵으로 `O(1)` 분기합니다.
5. **짧은 비동기 트랜잭션과 연관 로딩 (구획 4 · 5):** 외부 HTTP/LLM 호출을 트랜잭션 밖에서 먼저 끝낸 뒤, 짧은 `async with session.begin():` 블록 안에서 `with_for_update(of=...)`로 경쟁 행을 잠그거나 `selectinload`(1:N)·`joinedload`(N:1)로 연관 엔티티를 조회합니다(`expire_on_commit=False` 및 `lazy="raise"`로 직렬화 시점의 `MissingGreenlet`을 구조적으로 방지합니다).
6. **응답 스트리밍·비동기 전파 및 셧다운 (구획 2 · 7):** SSE 스트리밍 중 클라이언트가 이탈하면 `CancelledError`가 제너레이터에 주입되어(`aclosing` 및 `async with` 경계) 업스트림 추론 소켓을 즉시 닫고, 유실 불가 후속 이벤트는 `BackgroundTasks` 대신 `FastStream`(`NACK_ON_ERROR` + `event_id` 멱등성)으로 넘기며, `SIGTERM` 시 `/readyz`가 `503`을 반환해 드레이닝한 뒤 `lifespan`의 `finally`가 리소스를 역순 정리합니다.
7. **무중단 배포와 인메모리 롤백 검증 (구획 5 · 8):** 스키마 변경은 Alembic `run_sync` + `NullPool` 및 Expand-Contract(`CONCURRENTLY` 인덱스, `NOT VALID` 제약)로 무잠금 배포하고, 통합 테스트는 `loop_scope="session"` 위에서 `httpx.ASGITransport`와 `join_transaction_mode="create_savepoint"`로 디스크 오염 없이 검증합니다.

---

## 부록 B. 전 계층 규율 통합 레퍼런스 코드

구획 1부터 구획 7까지의 핵심 방어 기제를 하나의 실행 가능한 애플리케이션 골격에 압축한 실무 기준 코드입니다.

```python
import asyncio
from collections.abc import AsyncIterator
from contextlib import aclosing, asynccontextmanager
from contextvars import ContextVar
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.responses import StreamingResponse
import httpx
from pydantic import BaseModel, ConfigDict, Field, StrictInt, TypeAdapter
from sqlalchemy import ForeignKey, MetaData, select, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, selectinload

# [구획 1 & 2] 모듈 최상위 1회 초기화: 요청 컨텍스트 및 TypeAdapter 싱글톤 캐싱
trace_id_var: ContextVar[str] = ContextVar("trace_id", default="-")

# [구획 5] 결정적 제약 조건 이름을 위한 Naming Convention 고정
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)

# [구획 4] lazy="raise" 기본화로 암묵적 N+1 및 MissingGreenlet 차단
class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    balance: Mapped[Decimal] = mapped_column()
    ledgers: Mapped[list["LedgerEntry"]] = relationship(lazy="raise")

class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    amount: Mapped[Decimal] = mapped_column()

# [구획 3] Strict 검증, extra="forbid", Discriminated Union, TypeAdapter 재사용
class CardDeposit(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    kind: Literal["card"]
    account_id: StrictInt
    amount: Decimal

class WireDeposit(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    kind: Literal["wire"]
    account_id: StrictInt
    amount: Decimal

DepositCommand = Annotated[CardDeposit | WireDeposit, Field(discriminator="kind")]

class LedgerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    amount: Decimal

LEDGER_LIST_ADAPTER: TypeAdapter[list[LedgerOut]] = TypeAdapter(list[LedgerOut])

# [구획 6] lifespan 기반 리소스 초기화 및 역순 드레이닝
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[dict[str, object]]:
    engine = create_async_engine("postgresql+asyncpg://app:pw@localhost:5432/app")
    session_maker = async_sessionmaker(engine, expire_on_commit=False)
    http_client = httpx.AsyncClient(timeout=5.0)
    app.state.is_draining = False
    try:
        yield {
            "engine": engine,
            "session_maker": session_maker,
            "http_client": http_client,
        }
    finally:
        app.state.is_draining = True
        await http_client.aclose()
        await engine.dispose()

app = FastAPI(lifespan=lifespan)

async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] = request.state.session_maker
    async with maker() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise  # [구획 1 & 6] 예외 삼킴 금지

# [구획 5] 외부 I/O 분리 + 짧은 트랜잭션 + 단일 대상 행 잠금
@app.post("/deposits")
async def execute_deposit(
    cmd: DepositCommand,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    token = trace_id_var.set(f"acct-{cmd.account_id}")
    try:
        async with db.begin():
            stmt = (
                select(Account)
                .options(selectinload(Account.ledgers))
                .where(Account.id == cmd.account_id)
                .with_for_update(of=Account)
            )
            account = (await db.execute(stmt)).scalar_one()
            account.balance += cmd.amount
            ledgers = account.ledgers

        # Rust 파이프라인 일괄 직렬화
        payload = LEDGER_LIST_ADAPTER.dump_json(
            [LedgerOut.model_validate(item) for item in ledgers]
        )
        return Response(content=payload, media_type="application/json")
    finally:
        trace_id_var.reset(token)

# [구획 2, 6, 7] scope="function" 조기 세션 반납 + aclosing + CancelledError 전파
@app.get("/events/stream")
async def stream_events(
    request: Request,
    _db: Annotated[AsyncSession, Depends(get_db, scope="function")],
) -> StreamingResponse:
    async def source_chunks() -> AsyncIterator[str]:
        for idx in range(50):
            await asyncio.sleep(0.05)
            yield f"event-{idx}"

    async def sse_body() -> AsyncIterator[str]:
        try:
            async with aclosing(source_chunks()) as gen:
                async for item in gen:
                    if await request.is_disconnected():
                        break
                    yield f"data: {item}\n\n"
        except asyncio.CancelledError:
            raise

    return StreamingResponse(sse_body(), media_type="text/event-stream")

# [구획 7] Liveness와 Readiness의 엄격한 경계 분리
@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "alive"}

@app.get("/readyz")
async def readyz(request: Request, response: Response) -> dict[str, str]:
    if request.app.state.is_draining:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "draining"}
    engine: AsyncEngine = request.state.engine
    try:
        async with asyncio.timeout(1.0), engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "not_ready"}
```

---

## 부록 C. 프로덕션 증상 기반 역추적 치트시트

실제 운영 중 알람이 울리거나 기술 면접에서 "이런 장애 증상이 나타났을 때 어디부터 의심하겠는가?"라는 질문을 받았을 때 즉시 원인과 해법을 매핑하는 전 구간 진단표입니다.

| 관측된 프로덕션·테스트 장애 증상 | 근본 원인 메커니즘 (구획·절 참조) | 즉각 조치 및 구조적 해결책 |
| :--- | :--- | :--- |
| 모든 API와 `/healthz`가 수 초간 동시에 멈춤 | `async def` 내부 동기 I/O 직접 호출 또는 순수 Python CPU 루프의 GIL 독점 (`1.8` · `7.7`) | 비동기 SDK 전환, 불가피한 동기 I/O는 `to_thread`, 순수 Python CPU는 `ProcessPoolExecutor` 격리 |
| 특정 느린 API 호출 시 무관한 동기 API까지 전부 대기 | 느린 `def` 핸들러나 동기 제너레이터 스트림이 AnyIO 40-스레드풀 토큰 전량 점유 (`7.7` · `8.6`) | 외부 I/O 및 스트리밍 제너레이터를 `async def` + `httpx.AsyncClient`로 전환 |
| `TaskGroup` 또는 타임아웃 블록이 영구 대기(Hang) | 하위 코루틴이 `except BaseException:`으로 `CancelledError`를 포착 후 삼킴 (`0.9` · `2.1`) | 일반 예외는 `except Exception:`만 포착하고 `CancelledError`는 정리 후 반드시 `raise` |
| 스트림 일부만 읽고 `break`하는 API 이후 커넥션 고갈 | `async for` 조기 탈출 시 `aclose()` 미호출로 GC 전까지 소켓 미반납 (`2.7`) | 모든 비동기 제너레이터 직접 순회부를 `async with contextlib.aclosing():`으로 래핑 |
| 대량 배열 API의 CPU 사용률과 p99 지연 시간 급등 | 핸들러 내부에서 매 요청 `TypeAdapter(list[T])` 재생성으로 Rust 스키마 반복 컴파일 (`4.2`) | `TypeAdapter`를 모듈 최상위 상수로 1회 생성해 캐싱하고 `validate_json`/`dump_json` 사용 |
| 응답 반환 직전 `MissingGreenlet` 500 에러 폭발 | `commit()` 후 만료된 속성 또는 미로딩 관계를 Pydantic `from_attributes`가 동기 조회 (`5.1`) | `expire_on_commit=False`, 모델 `lazy="raise"`, 쿼리 시 `selectinload`/`joinedload` 명시 |
| 부하 시 간헐적 `InterfaceError: another operation is in progress` | 단일 `AsyncSession`을 `TaskGroup`/`gather` 동시 코루틴 간 공유 (`5.4`) | 병렬 쿼리 시 태스크마다 `async with session_maker():`로 독립 세션·커넥션 분리 |
| 페이지네이션 목록에서 부모의 자식 배열 일부가 잘림 | 1:N 컬렉션에 `joinedload`와 `LIMIT`을 함께 걸어 조인된 행 기준으로 절단됨 (`5.7`) | N:1만 `joinedload`를 쓰고 모든 1:N·M:N 컬렉션 로딩은 `selectinload`로 전환 |
| SSE 스트리밍 사용자 증가 시 DB 커넥션 풀 고갈 | 기본 `Depends(get_db)`(`scope="request"`)가 스트리밍 완료 전까지 세션을 쥐고 있음 (`8.2`) | `Depends(get_db, scope="function")` 지정 또는 핸들러 내부 짧은 `async with` 블록 사용 |
| DB 10초 순단에 전체 API 파드가 `CrashLoopBackOff` | Liveness(`/healthz`) 프로브 내부에 외부 DB `SELECT 1` 검사를 포함함 (`9.0`) | `/healthz`는 이벤트 루프 생존만 반환하고 DB·브로커 검사는 `/readyz`에만 타임아웃과 함께 배치 |
| `alembic --autogenerate`가 운영 테이블 전체 `DROP` 생성 | `env.py`에서 `Base`만 임포트하고 도메인 모델 모듈들을 임포트하지 않아 메타데이터가 빔 (`6.6`) | `env.py` 상단에 모든 ORM 모델 모듈을 명시 임포트하고 PR에서 `drop_*` 구문 검수 |
| 통합 테스트 2번째 케이스부터 `Future attached to a different loop` | 세션 스코프 `AsyncEngine` 풀의 소켓과 함수 스코프 이벤트 루프 수명 불일치 (`9.6`) | `loop_scope="session"`으로 루프를 통일하고 `create_savepoint` 롤백으로 DB 상태 격리 |
