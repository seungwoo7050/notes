# JavaScript / TypeScript 인터뷰·실무 가이드북

이 문서는 NestJS·React·Next.js 개발자의 기술 인터뷰, 라이브 코딩, 장애 대응을 위한 **선형 가이드북**입니다. 출발선은 "기본 문법과 React/NestJS 사용 경험이 있는 개발자"이며, 런타임(구획 1~5) → 타입 시스템(구획 6~9) 순으로 앞 절이 뒤 절의 선행 개념이 됩니다.

## 이 문서의 사용법

- **적용 언어 배정 근거:** V8 실행 컨텍스트·이벤트 루프(Part 1)는 **JavaScript(ES2023+)**로, 집합론적 타입 시스템·변성·메타프로그래밍(Part 2)은 **TypeScript(5.4+)**로 계층을 분리해 적용합니다.
- **프레임워크 경계:** 이 문서는 언어 원리(JS 런타임, TS 타입 시스템)만 다룹니다. NestJS/React/Next.js 사용법과 프레임워크 특화 함정(RSC 직렬화 경계, Server Action 등)은 별도 프레임워크 문서에 위임하며, 여기서는 "원리가 프레임워크에서 어떻게 나타나는가"를 한 줄 사례로만 연결합니다.
- **심화 절:** 제목에 `[심화]`가 붙은 절(4.3, 5.0, 9.3, 9.5, 9.8)은 스킵해도 뒤 내용을 읽는 데 지장이 없습니다.
- **버전 한정:** 컴파일러·엔진 내부 구현 설명(특히 `NoInfer`, 타이머 목킹)은 서술 시점(TS 5.4~5.x, Node 20+) 기준의 모델이며 버전에 따라 달라질 수 있습니다.
- **읽는 법:** 시간이 없으면 각 구획 말미의 `10초 치트시트 & 면접 방어선`과 문서 끝 부록(이벤트 루프 출력 순서 퀴즈)만 읽어도 됩니다.

## 목차

- Part 1. JavaScript 런타임 메커니즘과 수명 주기 제어
  - 구획 1. 메모리 기준선, 실행 컨텍스트, 클로저 수명 주기 (`0.0 → 1.2`)
    - [`0.0` [Bridge 0] 값과 참조의 메모리 경계, 그리고 런타임 타입의 기초](#value-vs-reference-memory-boundary)
    - [`0.3` 실행 컨텍스트와 렉시컬 환경: 식별자는 어떻게 탐색되는가](#execution-context-and-lexical-env)
    - [`0.6` 바인딩 시점의 분기: `var` 호이스팅과 `let`/`const`의 TDZ](#var-hoisting-and-let-const-tdz)
    - [`0.9` 클로저의 힙 승격 메커니즘과 V8 공유 Context 메모리 누수](#closure-heap-context-and-v8-leak)
    - [`1.2` 반복문과 비동기 경계의 스코프 격리: 루프 클로저 캡처](#loop-closure-per-iteration-env)
  - 구획 2. 프로토타입 위임, 동적 `this` 바인딩, 객체 복제와 `WeakMap` (`1.3 → 2.4`)
    - [`1.3` [Bridge 1] 정적 스코프 너머의 세계: 왜 프로토타입 위임과 동적 `this`가 필요한가](#prototype-delegation-and-dynamic-this)
    - [`1.6` 프로토타입 체인 탐색과 `Object.create(null)` 오염 방어](#prototype-chain-and-null-prototype)
    - [`1.9` `this` 바인딩 4단계 우선순위와 화살표 함수의 렉시컬 캡처](#this-binding-priority-and-arrow-fn)
    - [`2.1` `new` 연산자와 `bind`의 내부 구현 및 결합 우선순위](#new-operator-and-bind-precedence)
    - [`2.4` 얕은/깊은 복사의 함정과 `WeakMap` 기반 순환 참조·GC 방어](#deep-clone-and-weakmap-cycle-guard)
  - 구획 3. 이벤트 루프, 비동기 스케줄링, 유량 제어 (`2.5 → 3.6`)
    - [`2.5` [Bridge 2] 단일 스레드 블로킹 한계와 `Promise` 불변 정착 모델](#single-thread-blocking-and-promise-model)
    - [`2.8` 이벤트 루프의 실행 우선순위: Call Stack, Microtask, Macrotask](#event-loop-callstack-microtask-macrotask)
    - [`3.1` `async`/`await`의 내부 동작과 직렬 워터폴의 함정](#async-await-and-serial-waterfall)
    - [`3.4` Promise 4대 조합기의 단락 평가와 부분 실패 제어](#promise-combinators-short-circuit)
    - [`3.6` 연속 이벤트 유량 제어: Debounce vs Throttle과 문맥 보존 구현](#debounce-vs-throttle-context-safe)
  - 구획 4. 실전 동시성 제어, 작업 취소, 자원 수명 주기 (`3.7 → 4.5`)
    - [`3.7` `AbortController` 일괄 취소와 DOM 이벤트 전파·위임 제어](#abort-controller-and-dom-delegation)
    - [`3.9` 키별 Promise 체인 직렬화 큐(Per-Key Async Mutex)와 체인 오염 격리](#per-key-promise-serialization-mutex)
    - [`4.1` 명시적 자원 관리(`using` / `await using`)와 `SuppressedError` 보존](#explicit-resource-management-using)
    - [`4.3` [심화] 동기·콜백 이중 모드 API의 통합 Error-First 경계 설계](#dual-sync-callback-error-first-api)
    - [`4.5` 비동기 타이머 검증: Fake Timer의 마이크로태스크 교착과 비동기 플러시](#fake-timers-microtask-deadlock)
  - 구획 5. 모듈 그래프, 지연 평가 스트리밍, 메타프로그래밍 (`4.6 → 5.0`)
    - [`4.6` 모듈 그래프의 두 세계: CommonJS 값 복사와 ES Modules Live Binding](#commonjs-copy-vs-esm-live-binding)
    - [`4.8` 지연 평가와 상수 메모리 스트리밍: Iterator, Generator, `for await...of`](#iterators-generators-and-async-streams)
    - [`5.0` [심화] 반응형 시스템과 메타프로그래밍: `Proxy`와 `Reflect`의 `receiver` 바인딩](#proxy-reflect-receiver-binding)
- Part 2. TypeScript 타입 시스템과 정적 도메인 아키텍처
  - 구획 6. 타입 소거 경계, 구조적 계약, 제어 흐름 좁히기 (`5.1 → 6.5`)
    - [`5.1` [Bridge 3] 타입 소거(Type Erasure) 경계와 집합론적 멘탈 모델](#type-erasure-and-set-theory-model)
    - [`5.4` 구조적 타이핑(Structural Typing)과 신선한 리터럴의 잉여 속성 검사](#structural-typing-and-excess-property-check)
    - [`5.7` 객체 계약의 두 도구: `interface` 선언 병합·캐싱과 `type` 별칭의 선택 기준](#interface-merging-vs-type-alias)
    - [`6.0` 시스템 경계 방어: `unknown` vs `any`와 내장 타입 가드의 한계](#unknown-vs-any-and-type-guard-limits)
    - [`6.3` 판별된 유니온(Discriminated Union)과 `never` 완전성 검사](#discriminated-union-and-never-exhaustiveness)
    - [`6.5` 런타임 검증과 정적 흐름의 계약: `is` 타입 서술어와 `asserts` 함수](#type-predicates-is-and-asserts)
  - 구획 7. 불변성 제어, 변성(Variance), 제네릭 제약과 추론 통제 (`6.6 → 7.8`)
    - [`6.6` [Mini Bridge] 서브타이핑 방향성과 컨테이너의 변성(Variance)](#subtyping-and-container-variance)
    - [`6.8` `Readonly<T>`와 `as const`의 불변성 범위, 그리고 가변 배열 공변성의 함정](#readonly-as-const-and-array-covariance)
    - [`7.1` 스키마 검증과 추론 보존의 균형: `: T` vs `as T` vs `satisfies T`](#annotation-vs-as-vs-satisfies)
    - [`7.3` 함수의 변성(`strictFunctionTypes`)과 메서드 단축 구문의 이변성 함정](#function-variance-and-method-bivariance)
    - [`7.6` 제네릭 제약(`extends keyof`)을 활용한 `Pick`과 `StrictOmit` 설계](#generic-constraints-pick-and-strict-omit)
    - [`7.8` 다중 인자 제네릭 추론 오염 차단과 `NoInfer<T>`](#multi-param-inference-and-noinfer)
  - 구획 8. 타입 레벨 변환과 재귀 메타프로그래밍 (`7.9 → 9.0`)
    - [`7.9` 매핑된 타입의 수식어 제어(`+/-`)와 `as` 키 리매핑](#mapped-types-modifiers-and-key-remapping)
    - [`8.2` 분배적 조건부 타입(Distributive Conditional Types)과 `[T] extends [never]` 차단](#distributive-conditional-types-and-never)
    - [`8.5` `infer` 패턴 매칭을 이용한 타입 추출과 재귀적 `Awaited`](#infer-pattern-matching-and-awaited)
    - [`8.8` 재귀적 `DeepReadonly<T>` 구현과 함수·내장 객체 기저 조건 분기](#recursive-deep-readonly-base-cases)
    - [`9.0` 템플릿 리터럴 타입과 `infer` 재귀 파싱, 그리고 조합 폭발 한계](#template-literal-types-and-recursion)
  - 구획 9. 도메인 명목 격리, 라이브러리 시그니처 심화, 정적 회귀 검증 (`9.1 → 10.0`)
    - [`9.1` 구조적 타이핑 너머의 명목적 격리: `unique symbol` 기반 Branded Types](#nominal-branding-with-unique-symbol)
    - [`9.3` [심화] 선택적 옵션 플래그 API 설계: 함수 오버로드 vs 조건부 반환 타입](#overloads-vs-conditional-return-types)
    - [`9.5` [심화] 내장 `NoInfer`의 비분배 특성과 신선한 리터럴 잉여 속성 충돌 해법](#noinfer-non-distributive-excess-property)
    - [`9.8` [심화] 이중 반공변 제네릭을 활용한 어휘적 스코프 강제: SQL `JOIN` vs `LATERAL JOIN`](#double-contravariant-sql-scope-safety)
    - [`10.0` 정적 아키텍처의 마침표: `@ts-expect-error`와 `expectTypeOf` 타입 회귀 검증](#ts-expect-error-and-type-regression-tests)
- 부록 A. 이벤트 루프 출력 순서 퀴즈 (Node.js 20+ 기준, 인터뷰 직전 스캔용)

---

# Part 1. JavaScript 런타임 메커니즘과 수명 주기 제어

## 구획 1. 메모리 기준선, 실행 컨텍스트, 클로저 수명 주기 (`0.0 → 1.2`)

---

<a id="value-vs-reference-memory-boundary"></a>
### `0.0` [Bridge 0] 값과 참조의 메모리 경계, 그리고 런타임 타입의 기초

JavaScript 런타임과 TypeScript 타입 시스템을 관통하는 모든 버그 추적은 **"식별자(변수명)가 붙잡고 있는 것이 값 자체인가, 힙(Heap) 메모리의 주소인가"**를 구분하는 데서 출발합니다.

JavaScript의 데이터는 크게 7가지 **원시 타입(Primitive)**(`string`, `number`, `boolean`, `bigint`, `symbol`, `undefined`, `null`)과 **객체 타입(Object/Reference)**(일반 객체, 배열, 함수, `Map`/`Set` 등)으로 나뉩니다. 원시값은 값 자체가 변경 불가능한(Immutable) 데이터로 취급되어 변수에 재할당하거나 함수 인자로 넘길 때 값의 복사본이 전달됩니다. 반면 객체와 함수는 힙 메모리에 할당되며, 변수에는 그 메모리 주소를 가리키는 **참조값(Reference)**만 저장됩니다. 특히 JavaScript에서는 함수 역시 호출 시그니처를 가진 일급 객체(`Function extends object`)라는 점이 이후 클로저와 고차 타입 설계의 핵심 전제가 됩니다.

실무에서 가장 자주 발생하는 착각은 `const` 선언을 '값의 불변성'과 동일시하는 것입니다. `const user = { role: 'USER' }`에서 `const`가 잠그는 것은 **`user`라는 식별자가 다른 메모리 주소로 재할당되지 못하게 막는 바인딩 불변성**뿐이며, 힙에 놓인 객체 내부 속성(`user.role = 'ADMIN'`)의 변이(Mutation)는 전혀 막지 못합니다. React에서 상태 객체 내부만 직접 수정하고 새 참조를 반환하지 않으면 리렌더링이 누락되는 현상이나, NestJS 파이프·미들웨어에서 요청 객체를 직접 변이시켜 다른 핸들러에 부수효과를 퍼뜨리는 버그 모두 이 참조 공유에서 비롯됩니다.

또한 런타임에 값의 종류를 판별하는 `typeof` 연산자에는 초기 엔진 구현의 역사적 유산으로 인해 **`typeof null === 'object'`**라는 치명적인 예외 스펙이 존재합니다. 따라서 런타임에서 어떤 값이 실제 객체인지 검증할 때는 언제나 `typeof val === 'object' && val !== null`을 한 쌍으로 묶어야 하며, 이 규칙은 추후 TypeScript의 타입 좁히기(Narrowing) 경계에서도 그대로 적용됩니다.

```js
// 1. 바인딩 불변성(const) vs 값의 가변성(Heap Mutation)
const config = { retries: 3 };
config.retries = 5; // 허용됨: 식별자가 가리키는 힙 주소는 그대로인 채 내부 속성만 변경

// 2. 런타임 객체 판별의 최소 방어선
function isPlainObjectCandidate(val) {
  // typeof null === 'object' 스펙 함정을 반드시 함께 걸러내야 함
  return typeof val === 'object' && val !== null;
}
```

---

<a id="execution-context-and-lexical-env"></a>
### `0.3` 실행 컨텍스트와 렉시컬 환경: 식별자는 어떻게 탐색되는가

메모리에 값과 객체가 어떻게 놓이는지 확인했다면, 다음 질문은 **"함수가 중첩 호출될 때 엔진은 수많은 지역 변수와 외부 변수를 어떤 규칙으로 격리하고 찾아내는가"**입니다. 이를 담당하는 런타임의 실행 단위가 바로 실행 컨텍스트(Execution Context)입니다.

함수가 호출될 때마다 새로운 실행 컨텍스트가 콜 스택(Call Stack)에 Push되며, 컨텍스트 내부의 **렉시컬 환경(Lexical Environment)**이 식별자 바인딩과 외부 환경 참조(`[[OuterEnv]]`)를 묶어 정적 스코프 체인을 형성합니다. 엔진은 실행 컨텍스트를 두 단계로 나누어 처리합니다.

1. **생성 단계(Creation Phase):** 코드를 한 줄도 실행하기 전에 환경 레코드(Environment Record)에 매개변수, 함수 선언문, 변수 식별자를 먼저 등록합니다. 동시에 함수가 **정의된 시점**에 이미 결정되어 있던 내부 슬롯 `[[Environment]]`를 현재 컨텍스트의 `OuterEnvironmentReference`(`[[OuterEnv]]`)로 연결합니다.
2. **실행 단계(Execution Phase):** 코드를 위에서 아래로 순차 실행하며 값을 할당합니다. 특정 변수명을 읽어야 할 때 현재 환경 레코드에 없으면 `Outer` 포인터를 따라 상위 환경부터 전역 환경까지 단방향으로 거슬러 올라가며 탐색합니다.

여기서 가장 중요한 설계 원칙은 JavaScript가 **정적 스코프(렉시컬 스코프)**를 따른다는 점입니다. 상위 스코프는 함수를 '어디서 호출했는가'가 아니라 **'어디서 선언했는가'**에 의해 고정됩니다. 덕분에 코드만 보고도 변수 참조 대상을 정적으로 예측할 수 있지만, 반대로 종료 조건이 부실한 재귀 함수나 깊은 중첩 호출이 연속으로 쌓이면 콜 스택 프레임이 해제되지 못해 `RangeError: Maximum call stack size exceeded` 크래시를 유발합니다. NestJS에서 순환 구조를 가진 엔티티를 재귀 변환하거나 Next.js 서버 유틸리티에서 깊은 트리 노드를 동기 재귀로 순회할 때 스택 오버플로가 터지는 직접적인 원인입니다.

```js
const scope = 'global';

function outer() {
  const scope = 'local';
  function inner() {
    // inner가 선언된 위치의 [[Environment]]는 outer의 렉시컬 환경을 가리킴
    return scope;
  }
  return inner;
}

const fn = outer(); // outer 실행 컨텍스트는 이미 콜 스택에서 Pop되어 사라짐
console.log(fn());  // 'local' (전역에서 호출했어도 선언 위치 기준으로 탐색)
```

---

<a id="var-hoisting-and-let-const-tdz"></a>
### `0.6` 바인딩 시점의 분기: `var` 호이스팅과 `let`/`const`의 TDZ

실행 컨텍스트가 생성 단계와 실행 단계로 나뉜다는 사실(`0.3`)은 곧 **"변수 선언이 등록되는 시점과 실제 값으로 초기화되는 시점이 분리될 수 있음"**을 의미합니다. `var`와 `let`/`const`의 결정적 차이는 바로 이 두 단계 사이의 빈틈을 어떻게 처리하느냐에 있습니다.

`var`로 선언한 변수는 실행 컨텍스트의 **생성 단계에서 선언 등록과 동시에 `undefined`로 즉시 초기화**됩니다. 또한 `var`는 함수 스코프(`VariableEnvironment`)에 귀속되기 때문에 `if`나 `for` 같은 블록 경계를 무시하고 함수 최상단으로 끌어올려진 것처럼 동작합니다. 반면 `let`과 `const`는 블록 스코프(`LexicalEnvironment`)의 선언적 환경 레코드에 **선언만 먼저 등록(`uninitialized` 상태)되고, 초기화는 실행 흐름이 실제 선언문에 도달할 때까지 지연**됩니다. 스코프 시작 지점부터 초기화 구문이 평가되기 전까지의 접근 금지 구간을 **TDZ(Temporal Dead Zone)**라 부르며, 이 구간에서 변수를 읽거나 쓰려 하면 엔진이 즉시 `ReferenceError`를 던집니다.

프로덕션 관점에서 `var`는 선언문 이전에 변수에 접근해도 에러 대신 `undefined`를 조용히 반환하므로 초기화 순서 버그를 런타임 깊숙이 은폐합니다. 반면 TDZ는 잘못된 선행 참조를 즉시 실패(Fail-fast)시켜 결함을 조기에 드러냅니다. 단, 실무와 인터뷰에서 반드시 기억해야 할 함정이 하나 있습니다. 아예 선언조차 되지 않은 식별자에 `typeof undeclaredVar`를 실행하면 안전하게 `'undefined'` 문자열을 반환하지만, **TDZ 구간에 놓인 `let`/`const` 변수에 `typeof`를 적용하면 예외 없이 `ReferenceError`가 발생**합니다. 이 TDZ 메커니즘은 뒤이어 다룰 ES Modules 순환 참조 시 NestJS/Next.js 앱이 부팅 단계에서 크래시하는 원리와도 직결됩니다.

```js
function checkBindingLifecycle() {
  console.log(legacy); // undefined (생성 단계에서 선언 + undefined 초기화 완료)

  // 선언되지 않은 식별자는 'undefined'를 반환하지만, TDZ 변수는 typeof조차 허용하지 않음
  console.log(typeof neverDeclared); // 'undefined'
  // console.log(typeof modern);     // ReferenceError: Cannot access 'modern' before initialization

  var legacy = 10;
  let modern = 20;
  return legacy + modern;
}
```

---

<a id="closure-heap-context-and-v8-leak"></a>
### `0.9` 클로저의 힙 승격 메커니즘과 V8 공유 Context 메모리 누수

일반적인 지역 변수는 함수 실행이 끝나 컨텍스트가 콜 스택에서 Pop되면 함께 수명을 다합니다. 하지만 `0.3`의 예제처럼 내부 함수가 외부로 반환되거나 비동기 콜백으로 등록되면 메모리 회수 규칙이 완전히 달라집니다.

내부 함수가 외부 렉시컬 환경의 자유 변수(Free Variable)를 참조하고 있으면, 외부 함수 실행이 끝나 콜 스택에서 컨텍스트가 제거되더라도 **V8 엔진의 컨텍스트 객체가 힙(Heap)에 살아남아 가비지 컬렉션(GC) 대상에서 제외**됩니다. 이것이 클로저(Closure)의 실체입니다.

여기서 시니어 엔지니어가 반드시 꿰뚫고 있어야 할 내부 구현은 **V8의 Context 할당과 스코프 단위 공유 특성**입니다. V8은 최적화를 위해 외부 함수의 모든 지역 변수를 무조건 힙에 올리지 않고, 내부 함수(클로저)가 실제로 참조하는 변수만 선별해 힙의 `Context` 슬롯으로 승격(Context Allocation)시킵니다. 문제는 **같은 스코프 안에 선언된 여러 클로저가 단 하나의 `Context` 객체를 공유한다**는 점입니다. 만약 같은 함수 스코프 내의 사용되지 않는 다른 함수(`unused`)가 대용량 버퍼나 DOM 노드를 참조하고 있다면, 정작 외부로 반환되어 살아남은 작은 클로저(`onClick`)는 짧은 문자열 하나만 쓰더라도 공유 `Context`가 통째로 붙잡혀 대용량 객체까지 GC에서 영구 제외됩니다.

실무에서 이러한 클로저를 DOM `addEventListener`, `setInterval` 타이머, 혹은 NestJS 싱글턴 서비스의 전역 캐시 `Map`에 등록한 뒤 해제하지 않으면 힙 메모리가 단조 증가해 결국 OOM(Out Of Memory) 장애로 이어집니다. React의 `useEffect`나 이벤트 핸들러 내부에서 대용량 응답 객체를 같은 스코프에 둔 채 클로저를 장기 등록하는 패턴 역시 동일한 누수를 유발합니다. 따라서 수명이 긴 클로저를 생성하는 스코프에서는 불필요한 대용량 참조를 스코프 밖으로 분리하거나, 사용 직후 `null` 할당 및 `removeEventListener` 호출로 참조 그래프를 명시적으로 끊어야 합니다.

```js
function createButtonHandler() {
  const hugeBuffer = new Array(1_000_000).fill('payload');
  const buttonId = 'submit-btn';

  // unused 함수가 호출되지 않더라도 hugeBuffer를 참조하고 있기 때문에
  // V8은 hugeBuffer를 이 스코프의 공유 Heap Context 슬롯에 포함시킴
  function unusedInspector() {
    return hugeBuffer.length;
  }

  // 외부로 반환되어 이벤트 리스너에 장기 등록되는 작은 클로저
  // 공유 Context를 붙잡고 있어 hugeBuffer까지 해제되지 않는 메모리 누수 발생!
  return function onClick() {
    return buttonId;
  };
}
```

---

<a id="loop-closure-per-iteration-env"></a>
### `1.2` 반복문과 비동기 경계의 스코프 격리: 루프 클로저 캡처

블록 스코프(`0.6`)와 클로저의 환경 참조(`0.9`)가 실무 코드에서 가장 날카롭게 충돌하는 지점은 반복문 안에서 비동기 콜백이나 이벤트 리스너를 등록할 때입니다.

`for (var i = 0; i < 3; i++)` 루프 내부에서 `setTimeout`이나 클릭 핸들러를 등록하면 `0, 1, 2` 대신 `3, 3, 3`만 출력되는 고전적인 버그가 발생합니다. `var`로 선언된 `i`는 블록 스코프를 만들지 못하고 반복문 바깥의 단일 함수/전역 스코프 바인딩 하나를 모든 회차가 공유하기 때문입니다. 클로저가 캡처하는 것은 '생성 당시의 값 복사본'이 아니라 **'렉시컬 환경 레코드의 식별자 참조 자체'**이므로, 비동기 콜백이 뒤늦게 실행될 때는 이미 루프가 끝난 뒤의 최종 값(`3`)만 읽게 됩니다.

이를 해결하는 현대 표준은 `let` 블록 스코프입니다. ECMAScript 명세상 `for (let j = 0; j < 3; j++)`는 단순히 블록 전체에 환경 하나만 만드는 것이 아니라, **매 반복(Iteration)마다 새로운 `LexicalEnvironment`를 복제·생성**하여 해당 회차의 변수 값을 독립된 환경 레코드에 바인딩합니다. 과거 ES5 환경에서 즉시 실행 함수(IIFE)를 감싸 각 호출의 매개변수 환경에 값을 가두던 수동 격리 패턴을 언어 엔진 차원에서 자동화한 것입니다.

트레이드오프 측면에서 `let`은 가독성이 뛰어나고 인덱스 오염 버그를 구조적으로 막아 주지만, 매 반복마다 새 렉시컬 환경 할당이 수반되므로 초당 수만~수십만 회 이상 도는 극단적인 동기 핫 루프(클로저 생성이 전혀 없는 순수 수치 연산 등)에서는 미세한 환경 할당 비용이 존재할 수 있다는 점까지 이해해 두면 완벽합니다.

```js
// 1. var: 단일 스코프 바인딩 공유 -> 콜백 실행 시점에 종료 값 3만 참조
for (var i = 0; i < 3; i++) {
  setTimeout(() => console.log('var:', i), 0); // 3, 3, 3
}

// 2. let: 매 회차마다 독립된 LexicalEnvironment 생성 -> 0, 1, 2 격리 보존
for (let j = 0; j < 3; j++) {
  setTimeout(() => console.log('let:', j), 0); // 0, 1, 2
}

// 3. ES5 레거시 대응 원리: IIFE 호출로 새 함수 실행 컨텍스트 매개변수에 값 고정
for (var k = 0; k < 3; k++) {
  ((captured) => {
    setTimeout(() => console.log('iife:', captured), 0); // 0, 1, 2
  })(k);
}
```

---

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`const`와 참조** | 식별자 재할당만 금지하며 힙 객체 내부 변이는 허용 (`typeof null === 'object'` 주의) | React 상태 직접 변이 시 리렌더링 누락, NestJS 공유 객체 오염 | 불변 갱신(새 참조 생성) 및 객체 검사 시 `val !== null` 필수 병행 |
| **렉시컬 스코프** | 호출 위치가 아닌 **함수 선언 위치**의 `[[Environment]]`로 상위 환경 고정 | 종료 조건 미비 재귀 호출 시 `Maximum call stack size exceeded` | 깊은 트리/그래프 탐색은 반복문(명시적 스택)이나 청크 분할로 전환 |
| **`var` vs TDZ** | `var`는 생성 단계에 `undefined` 초기화, `let`/`const`는 선언문 도달 전까지 `uninitialized` | `var` 선행 참조로 인한 `undefined` 오염, TDZ 변수에 `typeof` 호출 시 `ReferenceError` | `var` 전면 금지, 모듈·컴포넌트 상단 선언 순서 준수로 TDZ 회피 |
| **클로저와 V8 힙** | 자유 변수 참조 시 힙 `Context`로 승격하되, **동일 스코프 내 모든 클로저가 `Context` 공유** | 미사용 형제 함수가 참조한 대용량 버퍼까지 살아남아 장기 리스너/캐시에서 OOM 유발 | 장기 생존 클로저 생성 스코프에서 대용량 변수 분리, 언마운트 시 리스너 해제 |
| **루프 클로저** | `for (let ...)`이 매 회차마다 새 `LexicalEnvironment`를 복제·바인딩 | `var` 루프 내 비동기 콜백/핸들러가 모두 마지막 인덱스만 참조 | 루프 제어 변수는 기본 `let` 사용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 클로저가 참조하지도 않는 같은 함수 안의 큰 배열 때문에 메모리 누수가 날 수 있나요?**
>   **A.** 네, V8 엔진은 같은 스코프 내의 여러 내부 함수가 하나의 힙 `Context` 객체를 공유하므로, 호출되지 않는 다른 내부 함수가 큰 배열을 참조하기만 해도 살아남은 작은 클로저가 공유 `Context`를 붙잡아 GC를 막습니다.
> * **Q. `typeof` 연산자는 어떤 변수에 써도 에러가 안 나지 않나요?**
>   **A.** 아예 선언되지 않은 식별자에는 `'undefined'`를 반환해 안전하지만, `let`/`const`로 선언되어 TDZ(`uninitialized`) 구간에 있는 변수에 `typeof`를 실행하면 즉시 `ReferenceError`가 발생합니다.
> * **Q. 루프 안에서 `let`을 쓰면 왜 비동기 콜백에서 각 회차의 값이 유지되나요?**
>   **A.** 클로저가 값을 복사해서가 아니라, ECMAScript 명세에 따라 `for (let ...)` 루프가 매 반복마다 독립된 새 `LexicalEnvironment`를 생성해 각 콜백의 `[[Environment]]`가 서로 다른 환경을 가리키기 때문입니다.

---

## 구획 2. 프로토타입 위임, 동적 `this` 바인딩, 객체 복제와 `WeakMap` (`1.3 → 2.4`)

---

<a id="prototype-delegation-and-dynamic-this"></a>
### `1.3` [Bridge 1] 정적 스코프 너머의 세계: 왜 프로토타입 위임과 동적 `this`가 필요한가

구획 1에서 다룬 클로저(`0.9`)만으로도 상태와 함수를 하나로 묶은 객체를 흉내 낼 수 있습니다. 예를 들어 `createUser(name)` 팩토리 함수 안에서 지역 변수 `name`을 캡처한 `getName()` 함수를 매번 만들어 반환하면 캡슐화된 인스턴스가 완성됩니다.

하지만 이 정적 렉시컬 스코프 방식만으로 수만 개의 도메인 엔티티나 UI 노드를 생성하면 즉각적인 메모리 병목에 부딪힙니다. 동작 코드가 사실상 동일한 `getName` 함수 객체와 클로저 `Context`가 인스턴스 개수만큼 힙에 중복 생성되기 때문입니다. 이 낭비를 해결하려면 **데이터(상태)는 개별 인스턴스마다 따로 들고 있으되, 동작(메서드)은 단 하나의 공유 객체에 올려두고 필요할 때 찾아 쓰도록 위임**해야 합니다.

이 설계 요구사항에서 JavaScript 런타임의 두 가지 핵심 축이 필연적으로 도출됩니다.

1. **프로토타입 위임(`[[Prototype]]`):** 인스턴스에 없는 메서드를 호출했을 때 상위 공유 객체로 거슬러 올라가며 탐색하는 객체 간 연결 고리입니다.
2. **동적 실행 문맥(`this`):** 단 하나뿐인 공유 메서드가 실행될 때, 선언 위치(정적 스코프)가 아니라 **"지금 어느 인스턴스를 통해 호출되었는가"**를 런타임에 동적으로 주입받아 올바른 인스턴스의 상태를 읽고 쓰는 메커니즘입니다.

결국 변수를 찾는 **스코프 체인(`[[OuterEnv]]`)은 '함수 선언 위치'로 정적 고정**되는 반면, 속성을 찾는 **프로토타입 체인(`[[Prototype]]`)과 `this`는 '객체 연결 구조와 호출 방식'에 따라 동적으로 작동**한다는 대비가 구획 2 전체를 관통하는 핵심 축입니다.

---

<a id="prototype-chain-and-null-prototype"></a>
### `1.6` 프로토타입 체인 탐색과 `Object.create(null)` 오염 방어

객체의 속성에 접근할 때 엔진은 먼저 해당 객체 자신의 **고유 속성(Own Property)**에 키가 존재하는지 확인합니다. 만약 고유 속성에 없다면 내부 슬롯인 `[[Prototype]]` 링크를 따라 상위 프로토타입 객체로 이동하며, `Object.prototype`을 거쳐 최종 종착점인 `null`을 만날 때까지 상향 탐색을 이어갑니다.

생성자 함수 `Foo`(또는 `class Foo`)로 만든 인스턴스의 `[[Prototype]]`(비표준 접근자 `__proto__`, 표준 API `Object.getPrototypeOf`)은 `Foo.prototype`을 가리키고, `Foo.prototype`의 `[[Prototype]]`은 다시 `Object.prototype`으로 연결된 뒤 `null`에서 끝납니다. 우리가 빈 객체 리터럴 `{}`을 만들자마자 선언한 적 없는 `.toString()`이나 `.hasOwnProperty()`를 호출할 수 있는 이유가 바로 `Object.prototype` 상속 때문입니다.

문제는 일반 객체 `{}`를 외부 입력 키를 담는 해시 맵(딕셔너리)으로 사용할 때 터집니다. 악의적인 클라이언트나 외부 웹훅 페이로드에 `"__proto__"` 또는 `"constructor"` 같은 키가 포함되어 있으면, 객체 병합 과정에서 애플리케이션 전체 객체가 공유하는 `Object.prototype`이 변조되는 **프로토타입 오염(Prototype Pollution)** 취약점이나 내장 메서드 이름 충돌이 발생합니다. 예컨대 NestJS 컨트롤러에서 쿼리 파라미터 키를 `in` 연산자로 권한 맵(`const roles = {}; if (key in roles)`)에서 검사할 때, 공격자가 `key = 'toString'`을 넘기면 고유 속성이 아닌데도 프로토타입 체인 탐색 때문에 `true`가 반환되어 인가 로직이 뚫릴 수 있습니다.

이를 막아 주는 도구가 `Object.create(null)`입니다. `Object.create(null)`로 생성한 객체는 `[[Prototype]]` 자체가 `null`이므로 `Object.prototype`을 전혀 상속하지 않으며, `toString`, `constructor`, `__proto__` 같은 내장 키가 아예 존재하지 않는 순수 해시 맵이 됩니다. 실무에서 동적 외부 키 기반 딕셔너리를 다룰 때는 반드시 `Map` 자료구조나 `Object.create(null)`을 선택해야 하며, 일반 도메인 객체 역시 상속 계층이 지나치게 깊어지면 V8 엔진의 인라인 캐시(Inline Cache, IC) 속성 탐색 비용이 증가하므로 얕은 합성을 유지하는 편이 유리합니다.

```js
// 1. 일반 객체 리터럴: Object.prototype을 자동 상속하여 내장 키가 탐색됨
const normalMap = {};
console.log('toString' in normalMap);    // true (의도치 않은 키 충돌 위험)
console.log('constructor' in normalMap); // true

// 2. 순수 딕셔너리 객체: [[Prototype]]이 null이므로 체인 탐색 자체가 없음
const pureDict = Object.create(null);
console.log('toString' in pureDict);           // false
console.log(Object.getPrototypeOf(pureDict));  // null
```

---

<a id="this-binding-priority-and-arrow-fn"></a>
### `1.9` `this` 바인딩 4단계 우선순위와 화살표 함수의 렉시컬 캡처

프로토타입 위에 올라간 공유 메서드가 호출될 때 내부의 `this`가 무엇을 가리킬지는 함수가 선언된 위치와 무관하게 **오직 '호출 표현식의 형태'**에 의해 결정됩니다. 일반 함수(`function` 키워드 및 메서드 단축 구문)의 `this`는 다음 4가지 규칙의 엄격한 우선순위(`1 > 2 > 3 > 4`)를 따릅니다.

1. **`new` 바인딩:** `new Fn()`으로 호출하면 새로 생성된 인스턴스 객체가 `this`가 됩니다.
2. **명시적 바인딩:** `fn.call(ctx, ...)`, `fn.apply(ctx, [...])`, `fn.bind(ctx)`를 사용하면 첫 번째 인자로 지정한 객체가 `this`로 강제됩니다.
3. **암묵적 바인딩:** `obj.fn()`처럼 객체의 프로퍼티를 통해 호출하면 점(`.`) 앞의 호출 주체 객체(`obj`)가 `this`가 됩니다.
4. **기본 바인딩:** 위 세 경우에 해당하지 않는 단독 호출(`fn()`)에서는 ES 모듈 및 클래스 내부를 포함한 `strict` 모드 기준 `undefined`가 되며, 비엄격(Sloppy) 모드에서는 전역 객체(`window`/`globalThis`)가 됩니다.

왜 `obj.fn()`을 호출할 때와 `const f = obj.fn; f()`로 변수에 담아 호출할 때 결과가 다를까요? ECMAScript 명세상 `obj.fn` 평가 결과는 함수 값 자체가 아니라 `(base: obj, name: 'fn')` 정보를 담은 내부 **Reference 타입**입니다. 괄호를 붙여 즉시 `obj.fn()`을 호출하면 엔진이 Reference의 `base`(`obj`)를 꺼내 `this`로 넘기지만, `const f = obj.fn`처럼 변수에 대입하는 순간 값 추출(`GetValue`)이 일어나 `base` 정보가 유실됩니다. NestJS 서비스의 메서드를 배열 고차 함수(`items.map(this.userService.format)`)나 이벤트 리스너에 직접 전달했을 때, 메서드 내부에서 `this.repo`를 읽다 `TypeError: Cannot read properties of undefined` 장애가 터지는 정확한 내부 원인입니다.

반면 **화살표 함수(`() => {}`)**는 이 4단계 규칙에서 완전히 벗어나 있습니다. 화살표 함수는 자체적인 `this` 바인딩 슬롯을 아예 만들지 않으며(`[[ThisMode]]: lexical`), 구획 1에서 본 일반 자유 변수와 똑같이 **선언 시점의 상위 렉시컬 스코프 `this`를 그대로 캡처**합니다. 따라서 화살표 함수에는 `call`, `apply`, `bind`를 호출해도 `this`를 절대 덮어쓸 수 없으며, 생성자(`new`)로 호출하면 즉시 `TypeError`가 발생합니다. 비동기 콜백이나 배열 순회 내부에서 바깥 인스턴스의 `this`를 안전하게 유지할 때는 화살표 함수가 최적의 도구이지만, 객체 리터럴의 메서드나 프로토타입 메서드로 선언하면 인스턴스를 가리키지 못하는 버그로 이어집니다.

```js
'use strict';

class OrderProcessor {
  constructor(prefix) {
    this.prefix = prefix;
  }

  format(id) {
    return `${this.prefix}-${id}`;
  }

  formatAll(ids) {
    // 1. 메서드 참조만 분리해 전달 -> base 소실로 strict 모드에서 this === undefined 크래시!
    // return ids.map(this.format); // TypeError: Cannot read properties of undefined (reading 'prefix')

    // 2. 화살표 함수 래퍼 -> formatAll 호출 시점의 this(인스턴스)를 렉시컬 캡처하여 안전
    return ids.map((id) => this.format(id));
  }
}

const processor = new OrderProcessor('ORD');
console.log(processor.formatAll([101, 102])); // ['ORD-101', 'ORD-102']
```

---

<a id="new-operator-and-bind-precedence"></a>
### `2.1` `new` 연산자와 `bind`의 내부 구현 및 결합 우선순위

기술 인터뷰와 라이브 코딩 테스트에서는 `1.9`의 우선순위 규칙을 정말 이해하고 있는지 검증하기 위해 **`new` 연산자와 `Function.prototype.bind`의 내부 동작을 직접 코드로 재현**하라는 문제가 빈번하게 출제됩니다. 이 메커니즘은 곧 구획 3에서 다룰 `debounce`/`throttle` 유틸리티 구현의 직결 전제이기도 합니다.

먼저 `new Fn(...args)`가 호출될 때 엔진 내부에서는 정확히 3단계 절차가 실행됩니다.

1. `Object.create(Fn.prototype)`을 통해 `Fn.prototype`을 `[[Prototype]]`으로 삼는 새로운 빈 객체를 생성합니다.
2. 방금 만든 새 객체를 `this`로 바인딩하여 생성자 본문 `Fn.apply(instance, args)`를 실행합니다.
3. 만약 `Fn`이 **명시적으로 객체(비원시값)를 `return`하면 그 반환 객체가 최종 결과**가 되어 방금 만든 인스턴스는 버려지고, 아무것도 반환하지 않거나 원시값을 반환하면 `1`번에서 생성한 `this` 인스턴스를 반환합니다.

따라서 생성자나 클래스 `constructor` 안에서 실수로 설정 객체 `{}` 등을 `return`해 버리면 인스턴스의 프로토타입 메서드 체인이 통째로 증발하는 심각한 버그가 발생합니다.

한편 `fn.bind(context, ...presetArgs)`는 원본 함수의 `this`를 고정하는 동시에 앞쪽 인자를 미리 채워 넣는 **부분 적용(Partial Application)** 래퍼 함수를 새로 생성해 반환합니다. 여기서 핵심 함정은 **`bind`로 묶어 둔 함수를 `new` 연산자로 호출할 때(`new boundFn()`)**입니다. `1.9`의 우선순위(`new > 명시적 바인딩`)에 따라, `new`로 호출된 순간 미리 묶어 두었던 `context`는 무시되고 새로 만들어진 인스턴스가 `this`로 바인딩되어야 합니다. 폴리필 구현에서는 `this instanceof bound` 검사를 통해 일반 호출과 `new` 생성자 호출을 분기하여 이 규칙을 지킵니다.

단, 실무 성능 관점에서 `bind`는 호출할 때마다 힙에 새로운 래퍼 함수 객체를 할당합니다. 서버의 초고빈도 핫 패스나 React 컴포넌트 렌더링 본문(`<button onClick={this.handle.bind(this)}>`) 안에서 매번 `bind`를 실행하면 GC 부하가 커질 뿐 아니라 매 렌더링마다 함수 참조가 달라져 자식 컴포넌트의 메모이제이션(`React.memo`)까지 무력화하므로 주의해야 합니다.

```js
// new 우선순위와 부분 적용(Partial Application)을 재현한 bind 구현
Function.prototype.myBind = function (context, ...presetArgs) {
  if (typeof this !== 'function') {
    throw new TypeError('Bind must be called on a function');
  }

  const targetFn = this;

  function bound(...laterArgs) {
    // new bound()로 호출된 경우 this는 bound의 인스턴스이므로 context 대신 새 인스턴스 유지
    const isCalledWithNew = this instanceof bound;
    return targetFn.apply(
      isCalledWithNew ? this : context,
      [...presetArgs, ...laterArgs],
    );
  }

  // 원본 생성자의 프로토타입 체인 보존
  if (targetFn.prototype) {
    bound.prototype = Object.create(targetFn.prototype);
  }

  return bound;
};
```

---

<a id="deep-clone-and-weakmap-cycle-guard"></a>
### `2.4` 얕은/깊은 복사의 함정과 `WeakMap` 기반 순환 참조·GC 방어

구획 1(`0.0`)에서 객체는 힙 주소를 공유한다고 했습니다. 상태 불변성을 지켜야 하는 React/Next.js 상태 관리나 원본 페이로드 훼손을 막아야 하는 NestJS 데이터 파이프라인에서는 객체를 안전하게 복제하는 전략이 필수적입니다.

전개 연산자(`{ ...obj }`, `[...arr]`)와 `Object.assign({}, obj)`은 **1단계 최상위 속성만 새로 복제하는 얕은 복사(Shallow Copy)**입니다. 중첩된 내부 객체나 배열은 여전히 원본과 동일한 메모리 참조를 공유하므로, 복사본의 2단계 속성(`copy.profile.role = 'ADMIN'`)을 수정하면 원본까지 함께 오염됩니다.

그렇다면 중첩 구조 전체를 새로 복제하는 **깊은 복사(Deep Copy)**는 어떻게 해야 할까요? 과거 관성적으로 쓰이던 `JSON.parse(JSON.stringify(obj))` 트릭은 프로덕션에서 매우 위험합니다. 직렬화 과정에서 `undefined` 속성, 함수, `Symbol` 키가 조용히 증발하고, `Date`는 문자열로 변질되며, `Map`/`Set`은 빈 객체 `{}`가 될 뿐 아니라 객체 내부에 **순환 참조(`a.self = a`)**가 하나라도 있으면 즉시 `TypeError`를 던지며 크래시하기 때문입니다.

최신 Node.js와 브라우저 런타임에 내장된 표준 `structuredClone(obj)`을 쓰거나 라이브 코딩에서 커스텀 재귀 `deepClone`을 구현할 때, 순환 참조 무한 재귀(`Maximum call stack size exceeded`)를 끊어내는 핵심 자료구조가 바로 **`WeakMap`**입니다. 이미 방문한 `(원본 객체 -> 복제본 객체)` 쌍을 `WeakMap`에 기록해 두고, 재귀 탐색 중 이미 등록된 참조를 다시 만나면 새로 복제하지 않고 저장된 복제본 참조를 즉시 반환해 그래프 고리를 안전하게 복원합니다. 이때 `Reflect.ownKeys(value)`를 함께 사용하면 일반 문자열 키뿐만 아니라 숨겨진 `Symbol` 키까지 누락 없이 순회할 수 있습니다.

왜 일반 `Map` 대신 굳이 `WeakMap`을 쓸까요? 일반 `Map`은 키로 등록된 객체에 대해 **강한 참조(Strong Reference)**를 유지합니다. 만약 NestJS 인터셉터에서 요청 객체(`req`)별 컨텍스트 메타데이터를 전역 `Map`에 캐싱하거나, 프론트엔드에서 DOM 노드별 계산 결과를 `Map`에 넣어두면 요청이 끝나거나 DOM이 화면에서 제거된 뒤에도 `Map`이 참조를 놓지 않아 영구적인 메모리 누수가 발생합니다. 반면 `WeakMap`은 키 객체에 대해 **약한 참조(Weak Reference)**만 유지합니다. 키 목록을 열거(`keys()`, `size`)할 수 없다는 제약이 있는 대신, 외부에서 키 객체에 대한 참조가 모두 사라지면 `WeakMap` 엔트리도 GC가 자동으로 수거해 가므로 메모리 누수 없는 캐시와 사이드테이블 구현의 표준으로 쓰입니다.

```js
// 순환 참조 방어 + Symbol 키 보존 + Date/RegExp/Map/Set 처리 + GC 친화적인 깊은 복사 구현
// (한계: 클래스 private 필드, 에러 객체, TypedArray 등은 다루지 않습니다. 실무에서는 structuredClone 우선)
function deepClone(value, seen = new WeakMap()) {
  // 1. 원시값 및 함수는 그대로 반환 (기저 조건)
  if (value === null || typeof value !== 'object') {
    return value;
  }

  // 2. 순환 참조 감지: 이미 복제한 적 있는 객체면 저장된 복제본 즉시 반환
  if (seen.has(value)) {
    return seen.get(value);
  }

  // 2-1. 후속 질문 단골("Date는요? Map/Set은요?") 대응: 내장 객체는 전용 분기로 복제
  //      (Reflect.ownKeys로는 내부 슬롯 값이 복사되지 않으므로 반드시 별도 처리)
  if (value instanceof Date) return new Date(value.getTime());
  if (value instanceof RegExp) {
    const re = new RegExp(value.source, value.flags);
    re.lastIndex = value.lastIndex;
    return re;
  }
  if (value instanceof Map) {
    const m = new Map();
    seen.set(value, m); // 자식 재귀 전에 등록해야 순환 참조도 안전
    for (const [k, v] of value) m.set(deepClone(k, seen), deepClone(v, seen));
    return m;
  }
  if (value instanceof Set) {
    const s = new Set();
    seen.set(value, s);
    for (const v of value) s.add(deepClone(v, seen));
    return s;
  }

  // 3. 원본 프로토타입 또는 배열 형태 유지 후 재귀 진입 전에 먼저 WeakMap 등록
  const copy = Array.isArray(value)
    ? []
    : Object.create(Object.getPrototypeOf(value));
  seen.set(value, copy);

  // 4. 문자열 키 + 비열거형 + Symbol 고유 키까지 모두 복제
  for (const key of Reflect.ownKeys(value)) {
    copy[key] = deepClone(value[key], seen);
  }

  return copy;
}

// 순환 참조 검증
const node = { name: 'root' };
node.self = node;
const cloned = deepClone(node);
console.log(cloned !== node, cloned.self === cloned); // true, true
```

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **프로토타입 체인** | 고유 속성에 없으면 `[[Prototype]]`을 따라 `Object.prototype` → `null`까지 상향 탐색 | 외부 키를 `{}`에 저장/조회 시 `__proto__` 오염 및 `'toString' in obj` 오탐 발생 | 동적 키 딕셔너리는 반드시 `Map` 또는 `Object.create(null)` 사용 |
| **`this` 우선순위** | 일반 함수는 호출 시 `new` > 명시적(`call`/`apply`/`bind`) > 암묵적(`obj.fn`) > 기본(`undefined`) 순 결정 | 클래스 메서드를 콜백(`.map(this.fn)`)으로 넘길 때 Reference `base` 유실로 `undefined` 크래시 | 콜백 전달 시 화살표 함수 래핑 또는 생성자 고정, 객체/프로토타입 메서드에는 일반 함수 사용 |
| **화살표 함수** | 자체 `this` 없이 선언 위치의 상위 렉시컬 `this` 캡처 (`call`/`bind`/`new` 불가) | 객체 메서드 선언에 화살표 함수를 써서 인스턴스 상태 접근 실패, `new` 호출 시 `TypeError` | 상위 인스턴스 문맥을 유지해야 하는 내부 콜백 전용으로 사용 |
| **`new` & `bind`** | `new`는 `Object.create(Fn.prototype)` 생성 후 `this` 실행 (객체 명시 반환 시 덮어씀) | 생성자에서 실수로 객체 반환 시 프로토타입 증발, 렌더 루프 내 `.bind()` 남용 시 GC·리렌더링 유발 | 생성자 명시 반환 금지, `bind` 폴리필 시 `this instanceof bound`로 `new` 우선순위 보장 |
| **복사와 `WeakMap`** | 전개 연산자는 1단계 얕은 복사, `WeakMap`은 키 객체 약한 참조로 GC 자동 회수 지원 | `JSON.stringify` 복제 시 `Date`/`Map`/`undefined` 유실 및 순환 참조 에러, 일반 `Map` 객체 키 캐싱 누수 | 깊은 복사는 `structuredClone` 우선 사용, 요청(`req`)·DOM 노드 메타데이터 캐싱은 `WeakMap` 사용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 외부 사용자 입력 키를 담는 맵을 만들 때 빈 객체 `{}` 대신 `Object.create(null)`을 쓰는 이유는 무엇인가요?**
>   **A.** 일반 객체 `{}`는 `Object.prototype`을 상속해 `__proto__`나 `toString` 같은 키 입력 시 프로토타입 오염이나 키 충돌을 일으키지만, `Object.create(null)`은 `[[Prototype]]`이 `null`이라 내장 속성이 전혀 없는 순수 해시 맵을 보장하기 때문입니다.
> * **Q. 화살표 함수에 `.bind(obj)`나 `.call(obj)`을 호출하면 `this`가 바뀌나요?**
>   **A.** 바뀌지 않습니다. 화살표 함수는 내부 `[[ThisMode]]`가 `lexical`이라 자체 `this` 바인딩을 갖지 않고 선언 시점의 상위 스코프 `this`를 참조하므로 명시적 바인딩 인자는 무시됩니다.
> * **Q. `bind`로 `this`를 고정한 함수를 `new` 연산자로 호출하면 어떻게 되나요?**
>   **A.** `this` 결정 우선순위상 `new` 바인딩이 명시적 바인딩(`bind`)보다 높기 때문에, 미리 묶어 둔 `context`는 무시되고 새로 생성된 인스턴스가 `this`로 바인딩됩니다.
> * **Q. 객체 메타데이터 캐싱이나 깊은 복사의 순환 참조 추적에 일반 `Map` 대신 `WeakMap`을 쓰는 이유는 무엇인가요?**
>   **A.** 일반 `Map`은 키 객체에 강한 참조를 유지해 원본 수명이 끝나도 메모리 누수를 일으키지만, `WeakMap`은 약한 참조만 유지해 외부 참조가 끊기면 GC가 엔트리를 자동 회수하기 때문입니다.

---

## 구획 3. 이벤트 루프, 비동기 스케줄링, 유량 제어 (`2.5 → 3.6`)

---

<a id="single-thread-blocking-and-promise-model"></a>
### `2.5` [Bridge 2] 단일 스레드 블로킹 한계와 `Promise` 불변 정착 모델

구획 1과 2에서 살펴본 실행 컨텍스트와 함수 호출은 모두 **단 하나의 콜 스택(Call Stack)** 위에서 동기적으로 실행됩니다. 단일 스레드 모델은 멀티스레드 언어 특유의 메모리 경합(Race Condition)이나 데드락 없이 상태를 안전하게 다룰 수 있게 해주지만, 치명적인 물리적 제약을 안고 있습니다. 네트워크 응답이나 디스크 I/O가 끝날 때까지 콜 스택을 붙잡고 대기(Blocking)하면, 브라우저는 화면 렌더링과 클릭 반응이 완전히 멈추고 Node.js(NestJS) 서버는 수천 명의 동시 접속자 요청 전체가 큐에서 얼어붙습니다.

따라서 JavaScript 런타임은 시간이 걸리는 I/O나 타이머 작업을 브라우저 Web API 또는 Node.js `libuv` 백그라운드에 위임하고, 콜 스택은 즉시 다음 코드를 실행한 뒤 **완료된 작업의 후속 함수(콜백)를 큐에 줄 세워 나중에 실행하는 이벤트 기반 비동기 모델**을 채택했습니다.

초기에는 이 후속 처리를 중첩 콜백 함수에만 의존했으나, 실무 규모가 커지면서 세 가지 구조적 한계가 드러났습니다.

* **에러 전파의 단절:** 비동기 콜백은 원래 함수를 호출했던 상위 콜 스택이 이미 소멸한 뒤에 실행되므로, 바깥쪽 `try / catch`가 콜백 내부의 예외를 잡지 못합니다.
* **실행 시점의 비일관성(Zalgo):** 어떤 함수는 캐시 히트 시 콜백을 동기적으로 즉시 호출하고 캐시 미스 시 비동기로 호출하여 코드 실행 순서를 예측 불가능하게 만듭니다.
* **합성과 상태 추적의 부재:** 여러 비동기 작업을 병렬로 묶거나 이미 완료된 결과를 여러 소비자가 안전하게 재사용할 표준 규약이 없었습니다.

이를 해결하기 위해 도입된 비동기 값의 표준 컨테이너가 **`Promise` 상태 머신**입니다. 이후의 모든 비동기 스케줄링과 동시성 큐 설계를 이해하려면 `Promise`의 세 가지 불변 규칙을 먼저 머릿속에 고정해야 합니다.

1. **단방향 1회 정착(Immutable Settlement):** 모든 `Promise`는 `pending`(대기) 상태에서 출발해 `fulfilled`(이행, 결과값 보유) 또는 `rejected`(거부, 실패 원인 보유) 중 하나로 전이됩니다. 한 번 두 상태 중 하나로 정착(Settled)되면 그 상태와 결과값은 영원히 변하지 않으며, 이후 `resolve`/`reject`를 다시 호출해도 조용히 무시됩니다.
2. **비동기 마이크로태스크 보장:** 이미 `fulfilled`된 `Promise`에 `.then()` 핸들러를 등록하더라도 콜백은 절대 동기적으로 즉시 실행되지 않고 항상 비동기 큐(Microtask Queue)를 거쳐 실행됩니다.
3. **체이닝과 상태 복원:** `.then(onFulfilled, onRejected)`과 `.catch(onRejected)`는 매번 **완전히 새로운 `Promise` 인스턴스**를 반환합니다. 앞선 `Promise`가 `rejected`되었더라도 `.catch()` 핸들러가 예외를 다시 던지지 않고 정상 값을 반환하면, 그 체인이 반환하는 새 `Promise`는 다시 `fulfilled` 상태로 복원됩니다.

특히 3번의 '에러 포착을 통한 체인 정착 복원' 원리는 구획 4에서 다룰 실무 동시성 직렬화 큐(`KeyedAsyncQueue`)가 앞선 작업의 실패로 전체 큐가 먹통이 되는 현상을 막는 핵심 기반이 됩니다.

---

<a id="event-loop-callstack-microtask-macrotask"></a>
### `2.8` 이벤트 루프의 실행 우선순위: Call Stack, Microtask, Macrotask

`Promise` 콜백과 `setTimeout` 콜백이 동시에 대기 중일 때 엔진은 무엇을 먼저 실행할까요? 이벤트 루프는 단일 큐가 아니라 우선순위가 엄격히 다른 두 계층의 작업 큐를 운용합니다.

핵심 스케줄링 법칙은 단 한 문장으로 요약됩니다. **현재 동기 코드(Call Stack)가 완전히 비워지면, Microtask Queue에 쌓인 모든 작업을 바닥날 때까지 연속 실행해 소진(Drain)한 뒤에야 다음 Macrotask Queue에서 단 하나의 작업만 꺼내 실행합니다**. 각 큐에 적재되는 대표 작업과 렌더링 경계는 다음과 같습니다.

* **Microtask Queue:** `Promise`의 `.then` / `.catch` / `.finally` 핸들러, `queueMicrotask`, 브라우저의 `MutationObserver` 콜백이 적재됩니다.
* **Macrotask(Task) Queue:** `setTimeout`, `setInterval`, DOM 이벤트(클릭, 키보드), `MessageChannel` 콜백 등이 적재됩니다.
* **렌더링 파이프라인 경계:** 한 번의 Macrotask 실행이 끝날 때마다 다시 Microtask Queue 전체를 비우며, 브라우저 환경에서는 이 드레인 직후에 화면 갱신이 필요할 때 렌더링(`requestAnimationFrame` 및 Layout/Paint) 단계로 진입합니다.

이 비대칭적인 드레인 규칙 때문에 실무에서 치명적인 **기아 현상(Starvation)** 장애가 발생합니다. 만약 어떤 Microtask 실행 도중에 재귀적으로 또 다른 Microtask(`Promise.then` 또는 `queueMicrotask`)를 끝없이 예약하면, Microtask Queue의 길이가 절대 `0`이 되지 않습니다. 그 결과 이벤트 루프가 다음 단계로 넘어가지 못해 `setTimeout` 타이머와 사용자 클릭 이벤트는 물론 브라우저 화면 렌더링까지 완전히 멈춰 버리고, NestJS 서버에서는 인바운드 HTTP 소켓 I/O와 헬스체크 응답까지 먹통이 됩니다.

따라서 수만 건의 데이터를 쪼개어 처리하면서 메인 스레드의 응답성을 유지해야 할 때는 마이크로태스크 재귀가 아니라 `setTimeout(..., 0)`이나 최신 브라우저의 `scheduler.yield()` 같은 Macrotask 단위로 스케줄링을 끊어 이벤트 루프에 양보(Yield) 지점을 만들어 주어야 합니다.

```js
console.log('1: sync start');

setTimeout(() => {
  console.log('2: macrotask (setTimeout)');
}, 0);

Promise.resolve()
  .then(() => {
    console.log('3: microtask-1');
    // 마이크로태스크 내부에서 추가 예약된 마이크로태스크도
    // 다음 매크로태스크(2번)보다 먼저 연속 드레인됨!
  })
  .then(() => {
    console.log('4: microtask-2');
  });

console.log('5: sync end');

// 실행 순서:
// 1: sync start -> 5: sync end -> 3: microtask-1 -> 4: microtask-2 -> 2: macrotask (setTimeout)
```

---

<a id="async-await-and-serial-waterfall"></a>
### `3.1` `async`/`await`의 내부 동작과 직렬 워터폴의 함정

`async`/`await`는 완전히 새로운 스레드 모델이 아니라, 구획 1의 실행 컨텍스트 중단/재개와 `2.8`의 `Promise` Microtask 스케줄링을 동기 코드처럼 읽히도록 결합한 문법적 상태 머신입니다.

`async` 함수가 호출될 때의 정확한 실행 타임라인은 면접 코드 출력 예측 문제의 단골 소재입니다. **`async` 함수 본문은 첫 번째 `await` 키워드를 만날 때까지는 호출 즉시 동기적으로 실행됩니다**. 그러다 `await expr`에 도달하면 우변 표현식 `expr`을 `Promise.resolve(expr)`로 감싸 즉시 평가한 뒤 현재 `async` 함수의 실행을 일시 중단하고, 호출자에게는 `pending` 상태의 `Promise`를 즉시 반환해 제어권을 돌려줍니다. 이후 피연산자 `Promise`가 이행(Fulfilled)되는 시점에 `await` 아래쪽의 나머지 본문 코드(Continuation)가 `.then()` 콜백으로 래핑되어 **Microtask Queue에 예약**됩니다. 주의할 점은 `await 1`처럼 이미 확정된 원시값을 기다리더라도 엔진이 동기 실행을 계속 이어가지 않고 반드시 Microtask 한 틱을 건너뛴다는 사실입니다. 또한 현대 엔진(ES2019 이후)에서는 `await`의 피연산자가 이미 네이티브 `Promise`이면 `PromiseResolve` 최적화로 한 번 더 감싸지 않고 그대로 쓰므로, 출력 순서 예측 문제에서 `await nativePromise`는 일반적으로 1틱, 반면 `then` 메서드를 가진 thenable이나 `async` 함수가 반환한 `return promise`(추가 래핑)는 여분의 틱이 생길 수 있다는 점을 짚어 두면 좋습니다.

프로덕션 환경에서 `async`/`await`가 만드는 가장 흔한 성능 병목은 **의도치 않은 직렬 워터폴(Waterfall)**입니다. 서로 데이터 의존성이 전혀 없는 복수의 API 호출이나 DB 쿼리를 함수 상단이나 `for...of` 루프 안에서 하나씩 `await`로 나열하면, 앞선 요청이 완전히 끝날 때까지 다음 네트워크 패킷조차 출발하지 못해 전체 응답 지연 시간이 모든 요청 시간의 산술 합으로 불어납니다. Next.js Server Component에서 유저 프로필과 공지사항 목록을 연속 `await`로 패칭하거나 NestJS 서비스에서 여러 외부 마이크로서비스를 순차 호출하는 패턴이 대표적입니다.

따라서 선행 결과가 후행 요청의 인자로 필요한 경우가 아니라면 반드시 `Promise.all` 등으로 작업을 동시에 출발시켜야 하며, `try / catch`로 감싸지 않은 `await` 거부는 상위 호출 체인 전체를 중단시키므로 명확한 에러 경계(NestJS Exception Filter, Next.js `error.tsx` 또는 로컬 `try / catch`) 설계가 병행되어야 합니다.

```js
async function fetchDashboard() {
  console.log('A: async 함수 진입 (동기 실행)');
  await Promise.resolve(); // 여기서 함수 일시 중단 -> 아래 코드는 Microtask로 예약
  console.log('B: await 재개 이후 (Microtask 실행)');
}

console.log('1: 호출 전');
fetchDashboard(); // pending Promise 반환 후 즉시 다음 줄로 이동
console.log('2: 호출 직후');

// 출력 순서: 1: 호출 전 -> A: async 함수 진입 -> 2: 호출 직후 -> B: await 재개 이후
```

---

<a id="promise-combinators-short-circuit"></a>
### `3.4` Promise 4대 조합기의 단락 평가와 부분 실패 제어

독립적인 비동기 작업들을 동시에 출발시킬 때, 비즈니스 요구사항에 따라 "하나라도 실패하면 전체를 취소 처리할지", "성공한 데이터만이라도 화면에 그릴지", "가장 빠른 응답 하나만 취할지"가 달라집니다. 표준 라이브러리가 제공하는 네 가지 조합기(`all`, `allSettled`, `race`, `any`)는 입력 이터러블의 작업을 모두 병렬로 시작하되 **단락 평가(Short-circuit) 조건과 실패 처리 방식**에서 명확히 갈립니다.

| 조합기 | 정착(종료) 및 단락 조건 | 반환 결과 형태 | 대표 실무 사용처 |
| :--- | :--- | :--- | :--- |
| **`Promise.all`** | 모두 이행 시 성공, **첫 거부 발생 즉시 실패** | 입력 순서가 보존된 결과값 배열 `T[]` | 트랜잭션성 다중 조회 등 모든 데이터가 필수인 작업 |
| **`Promise.allSettled`** | 단락 없이 **모든 프로미스가 끝날 때까지 대기** | 입력 순서의 `{ status: 'fulfilled', value } \| { status: 'rejected', reason }[]` | 대시보드 다중 위젯, 대량 알림 발송 등 부분 실패 허용 |
| **`Promise.race`** | 성공/실패 무관 **가장 먼저 정착된 첫 결과** 채택 | 첫 정착 프로미스의 결과값 또는 에러 | 네트워크 요청에 타임아웃 타이머 경합 결합 |
| **`Promise.any`** | 거부는 무시하고 **첫 이행(성공)만 채택** (전원 거부 시 실패) | 첫 성공값 (전원 거부 시 에러 배열을 담은 `AggregateError`) | 다중 CDN/미러 서버 중 가장 먼저 응답하는 정상 노드 선택 |

실무 아키텍처에서 반드시 짚고 넘어가야 할 두 가지 함정이 있습니다.

첫째, **부분 장애 전파(Cascading Failure)**입니다. Next.js 대시보드 페이지나 NestJS 집계 엔드포인트에서 메인 결제 내역과 부가 추천 배너를 `Promise.all`로 묶어 두면, 비핵심 추천 서버 하나만 타임아웃이 나도 전체 요청이 즉시 reject되어 정상 조회된 결제 내역까지 버려지고 에러 페이지가 노출됩니다. 부분 성공으로 우아한 성능 저하(Graceful Degradation)가 가능한 화면과 배치 작업에는 `Promise.allSettled`를 선택해 `status === 'fulfilled'`인 항목만 선별 렌더링해야 합니다.

둘째, **단락 반환은 백그라운드 작업 취소가 아닙니다**. `Promise.race([fetchData(), timeout(3000)])`에서 3초 타임아웃이 먼저 터져 호출부가 에러를 반환하더라도, 이미 출발한 `fetchData()`의 소켓 연결과 응답 파싱은 취소되지 않고 백그라운드에서 자원을 계속 점유합니다. 진정한 자원 회수를 위해서는 구획 4에서 다룰 `AbortController` 신호를 함께 연결해 패배한 유령 요청을 명시적으로 중단시켜야 합니다.

```js
const fastFail = Promise.reject(new Error('Banner API 503'));
const coreData = Promise.resolve({ orders: [101, 102] });

// 1. allSettled: 비핵심 API가 실패해도 핵심 데이터는 안전하게 수거 (입력 순서 보장)
const settled = await Promise.allSettled([fastFail, coreData]);
// [
//   { status: 'rejected', reason: Error: Banner API 503 },
//   { status: 'fulfilled', value: { orders: [101, 102] } }
// ]

// 2. any: 첫 번째 실패(fastFail)를 무시하고 첫 성공(coreData)을 즉시 채택
const winner = await Promise.any([fastFail, coreData]);
console.log(winner); // { orders: [101, 102] }
```

---

<a id="debounce-vs-throttle-context-safe"></a>
### `3.6` 연속 이벤트 유량 제어: Debounce vs Throttle과 문맥 보존 구현

이벤트 루프와 타이머(`2.8`), 클로저 상태 유지(`0.9`), 동적 `this` 위임(`1.9`)이 실무 라이브 코딩에서 하나로 만나는 대표 주제가 바로 고빈도 이벤트 유량 제어 패턴인 **Debounce**와 **Throttle**입니다. 사용자의 타이핑, 창 리사이즈, 스크롤 이벤트는 초당 수십~수백 번씩 Macrotask를 발생시키므로 그대로 API 호출이나 무거운 리렌더링에 연결하면 클라이언트와 서버 양쪽에 심각한 부하를 일으킵니다.

두 기법은 연속으로 밀려드는 이벤트 스트림을 언제 통과시키느냐에서 정반대의 전략을 취합니다.

* **Debounce (그룹화 후 단일 실행):** 이벤트가 발생할 때마다 `clearTimeout`으로 직전 대기 타이머를 취소하고 새 타이머를 다시 세팅합니다. 즉, 연속 이벤트가 완전히 멈춘 뒤 지정 시간(`wait`)이 흘렀을 때 **마지막 호출 단 한 번만 실행**합니다.
* **Throttle (주기적 상한 제한):** 연속 이벤트가 계속 이어지는 동안에도 지정 주기(`wait`)마다 **최대 한 번씩 일정한 간격으로 실행**을 허용합니다. 타임스탬프 비교(`now - previous >= wait`, 첫 이벤트 즉시 실행하는 선행/leading 방식) 또는 타이머 활성 플래그(`!timer`, 주기 끝에 실행하는 후행/trailing 방식)를 이용해 구현합니다.

직접 유틸리티 함수를 구현할 때 가장 많이 놓치는 핵심 포인트는 **래퍼 함수의 `this`와 인자(`args`) 보존**입니다. 반환되는 래퍼 함수가 DOM 요소의 이벤트 리스너나 객체의 메서드로 등록되어 호출될 수 있으므로, 바깥 래퍼 함수는 반드시 화살표 함수가 아닌 일반 `function (...args)`으로 선언해 호출 시점의 동적 `this`를 받아야 합니다. 그리고 내부 `setTimeout` 콜백에서 원본 함수를 실행할 때 `fn.apply(context, args)`로 묶어 전달해야 원본 핸들러가 기대하는 `this` 인스턴스와 이벤트 객체(`Event`)가 깨지지 않습니다.

도메인에 맞지 않는 유량 제어 선택은 즉각적인 UX 결함으로 이어집니다. 자동완성 검색창에 API 요청을 붙일 때는 입력이 멈춘 뒤 최종 검색어로 한 번만 조회하는 Debounce가 적합합니다. 반대로 무한 스크롤 위치 감지나 드래그 좌표 추적에 Debounce를 걸면 사용자가 스크롤을 완전히 멈추기 전까지 화면이 한 프레임도 갱신되지 않는 먹통 현상이 발생하므로 Throttle을 써야 합니다. 또한 입력값 동기화에 선행(leading-only) 방식의 단순 Throttle만 적용하면 사용자가 빠르게 마지막 글자를 치고 멈췄을 때 주기 내 마지막 입력값이 영구 누락될 수 있으므로 후행(trailing) 실행 보장을 반드시 고려해야 합니다.

```js
// 1. Debounce: 연타가 멈춘 뒤 wait ms 후에 마지막 인자와 this로 단 한 번 실행
function debounce(fn, wait) {
  let timerId = null; // 클로저로 이전 타이머 ID 유지

  return function (...args) {
    const context = this; // 호출 시점의 동적 this 캡처
    clearTimeout(timerId);
    timerId = setTimeout(() => {
      timerId = null;
      fn.apply(context, args);
    }, wait);
  };
}

// 2. Throttle (leading + trailing 옵션 + 최신 인자 보존): wait 주기마다 최대 1회 실행
function throttle(fn, wait, { leading = true, trailing = true } = {}) {
  let timerId = null;
  let lastArgs = null;
  let lastContext = null;

  function startTimer() {
    timerId = setTimeout(() => {
      timerId = null;
      if (trailing && lastArgs) {
        // 대기 중 들어온 마지막 호출을 실행하고, 다음 구간을 다시 시작해 연속 호출 간격을 유지
        const args = lastArgs;
        const ctx = lastContext;
        lastArgs = lastContext = null; // 참조 해제로 클로저 메모리 누수 방지
        fn.apply(ctx, args);
        startTimer();
      }
    }, wait);
  }

  return function (...args) {
    if (!timerId) {
      if (leading) {
        fn.apply(this, args); // 첫 호출은 wait 없이 즉시 실행
      } else if (trailing) {
        lastArgs = args;
        lastContext = this;
      }
      startTimer();
    } else if (trailing) {
      lastArgs = args; // 타이머 구간 중에는 최신 인자만 덮어써 보관
      lastContext = this;
    }
  };
}
// leading만: throttle(fn, 300, { trailing: false }) / trailing만: { leading: false }
```

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **이벤트 루프 큐** | Call Stack 소진 후 **Microtask 전체 드레인** → Macrotask 1개 실행 → (렌더링) 반복 | 재귀 Microtask 예약 시 타이머·클릭·렌더링·서버 I/O 영구 기아(Starvation) | 대량 루프 분할 시 `setTimeout` / `scheduler.yield`로 Macrotask 단위 양보 |
| **`async` / `await`** | 첫 `await` 전까지 동기 실행, `await` 이후 본문은 `.then` Microtask로 분할 예약 | 무관한 다중 I/O를 순차 `await`하여 응답 시간이 합산되는 직렬 워터폴 발생 | 독립 비동기 작업은 `Promise.all` / `allSettled`로 병렬 출발 |
| **Promise 조합기** | `all`(첫 실패 단락), `allSettled`(전원 대기), `race`(첫 정착), `any`(첫 성공) | 비핵심 위젯 API 하나 실패로 `Promise.all` 전체 페이지 크래시, `race` 패배 요청 방치 | 부분 실패 허용 UI는 `allSettled` 적용, 타임아웃 경합 시 `AbortController` 병행 |
| **Debounce / Throttle** | Debounce는 침묵 후 1회, Throttle은 주기당 최대 1회 (`fn.apply(this, args)` 위임) | 스크롤에 Debounce 적용 시 갱신 멈춤, 선행 Throttle 단독 적용 시 마지막 입력 누락 | 검색 자동완성은 Debounce, 스크롤/리사이즈는 Throttle(trailing 고려) 선택 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `setTimeout(fn, 0)`과 `Promise.resolve().then(fn)` 중 무엇이 왜 먼저 실행되나요?**
>   **A.** `Promise.then` 콜백이 먼저 실행됩니다. 이벤트 루프는 현재 콜 스택이 비워진 직후 Macrotask Queue(`setTimeout`)로 넘어가기 전에 Microtask Queue(`Promise.then`)에 있는 모든 작업을 완전히 비울 때까지 먼저 실행하기 때문입니다.
> * **Q. `await 1`처럼 프로미스가 아닌 일반 값을 `await`하면 그 아래 코드는 동기적으로 바로 실행되나요?**
>   **A.** 아닙니다. `await`는 우변 값을 `Promise.resolve(1)`로 감싼 뒤 현재 함수 실행을 일단 중단하고 나머지 코드를 Microtask Queue에 예약하므로, 호출부의 다음 동기 코드가 먼저 실행된 뒤 마이크로태스크 틱에 재개됩니다.
> * **Q. `Promise.race`로 타임아웃 에러를 먼저 반환받으면 느린 `fetch` 요청도 자동으로 취소되나요?**
>   **A.** 취소되지 않습니다. `Promise.race`는 먼저 정착된 결과만 채택해 단락 반환할 뿐 백그라운드에서 이미 진행 중인 나머지 프로미스의 네트워크 작업은 멈추지 않으므로 `AbortController`를 함께 전달해 직접 취소해야 합니다.
> * **Q. `debounce` 구현 시 반환하는 래퍼 함수를 화살표 함수로 작성하면 어떤 문제가 생기나요?**
>   **A.** 화살표 함수는 선언 시점의 상위 스코프 `this`를 고정해 버리므로, 반환된 디바운스 함수를 객체 메서드나 DOM 요소 핸들러로 호출할 때 원래 호출 주체의 `this`가 유실되어 내부 `fn.apply(this, args)` 위임이 깨집니다.

---

## 구획 4. 실전 동시성 제어, 작업 취소, 자원 수명 주기 (`3.7 → 4.5`)

---

<a id="abort-controller-and-dom-delegation"></a>
### `3.7` `AbortController` 일괄 취소와 DOM 이벤트 전파·위임 제어

구획 3에서 살펴본 `Promise.race`는 타임아웃이 발생했을 때 결과만 먼저 반환할 뿐 백그라운드에서 진행 중인 `fetch` 소켓을 끊지 못하며, `debounce` 역시 이미 출발해 버린 이전 네트워크 요청의 응답이 뒤늦게 도착해 최신 화면 상태를 덮어쓰는 경쟁 조건(Race Condition)은 막지 못합니다. 여기에 더해 수십 개의 DOM 이벤트 리스너를 일일이 `removeEventListener`로 해제하려다 함수 참조가 어긋나 발생하는 리스너 메모리 누수도 빈번한 런타임 결함입니다.

이 두 문제를 단일 수명 주기 신호로 동시에 해결하는 표준 메커니즘이 **`AbortController`와 `AbortSignal`**입니다. 하나의 `AbortController`에서 꺼낸 `signal` 객체를 `fetch(url, { signal })`, 스트림, 타이머는 물론 `window.addEventListener('resize', onResize, { signal })` 옵션에 함께 전달해 두면, 컴포넌트가 언마운트되거나 검색어가 바뀔 때 **`controller.abort()` 단 한 줄 호출만으로 진행 중인 네트워크 소켓 중단(`AbortError`)과 등록된 모든 이벤트 리스너 해제가 원자적으로 처리**됩니다. 단, 이미 `abort()`가 호출된 `AbortSignal`에 새로운 비동기 작업이나 리스너를 연결하면 시작과 동시에 취소 상태로 즉시 종료되므로 재시도 시에는 새 컨트롤러를 생성해야 합니다.

한편 브라우저에서 등록된 리스너가 이벤트를 전달받는 경로인 **DOM 이벤트 전파(Event Propagation)**는 다음 3단계 순서로 진행됩니다.

1. **캡처링 단계(Capturing Phase):** 최상위 `window`/`document`에서 출발해 실제 이벤트 발생 요소까지 트리를 타고 하강합니다.
2. **타깃 단계(Target Phase):** 이벤트가 실제로 발생한 최하위 대상 요소에 도달합니다.
3. **버블링 단계(Bubbling Phase):** 타깃 요소에서 다시 상위 부모 컨테이너들을 거쳐 최상위까지 상승합니다.

하위 요소마다 개별 리스너를 다는 대신 상위 컨테이너 하나에서 버블링된 이벤트를 일괄 처리하는 **이벤트 위임(Event Delegation)**을 구현할 때는 `e.target`과 `e.currentTarget`의 차이를 정확히 구분해야 합니다. `e.currentTarget`은 리스너가 부착된 상위 위임 컨테이너를 가리키는 반면, `e.target`은 사용자가 실제로 클릭한 최하위 DOM 요소를 가리킵니다. 예를 들어 `<button><svg>...</svg></button>` 구조에서 아이콘 영역을 클릭하면 `e.target`이 `<button>`이 아니라 `<svg>`가 되어 단순 태그명 비교(`e.target.tagName === 'BUTTON'`)가 실패합니다. 따라서 위임 핸들러에서는 반드시 `e.target.closest('button')`으로 상위 목표 요소를 탐색해야 하며, 습관적인 `e.stopPropagation()` 호출은 상위 레이어의 사용자 행동 분석 로거나 모달 바깥 영역 클릭 닫기 리스너까지 먹통으로 만드는 부작용을 낳으므로 지양해야 합니다.

```js
// React useEffect 클린업이나 바닐라 모듈 마운트 해제에 직결되는 통합 수명 주기 패턴
export function mountSearchScope(url, containerEl, onSelect) {
  const controller = new AbortController();
  const { signal } = controller;

  // 1. 키보드 리스너와 클릭 위임 리스너를 동일한 signal에 결속
  window.addEventListener(
    'keydown',
    (e) => {
      if (e.key === 'Escape') controller.abort();
    },
    { signal },
  );

  containerEl.addEventListener(
    'click',
    (e) => {
      // <button> 내부의 <svg>/<span> 클릭 시에도 안전하게 위임 타깃 탐색
      const btn = e.target.closest('button[data-item-id]');
      if (btn && containerEl.contains(btn)) {
        onSelect(btn.dataset.itemId);
      }
    },
    { signal },
  );

  // 2. 초기 데이터 fetch 역시 동일 signal로 제어
  fetch(url, { signal })
    .then((res) => res.json())
    .then((data) => console.log('Loaded:', data))
    .catch((err) => {
      // 의도된 취소(AbortError)는 정상 종료로 삼키고 실제 네트워크 장애만 재전파
      if (err instanceof DOMException && err.name === 'AbortError') return;
      throw err;
    });

  // 3. 언마운트 시 단 한 번의 호출로 fetch 중단 + 모든 DOM 리스너 즉시 회수
  return () => controller.abort();
}
```

---

<a id="per-key-promise-serialization-mutex"></a>
### `3.9` 키별 Promise 체인 직렬화 큐(Per-Key Async Mutex)와 체인 오염 격리

`3.7`의 `AbortController`나 구획 3의 `Debounce`는 이전 작업을 취소하거나 버려도 무방한 '조회(Read)' 작업에 적합합니다. 그러나 파일 감시 이벤트에 따른 증분 동기화, 동적 스크립트 재등록, 혹은 NestJS 서버에서 특정 유저 지갑/장바구니에 연타로 들어오는 상태 변경처럼 **앞선 작업을 절대 버리지 않고 모든 읽기-수정-쓰기(Read-Modify-Write) 전이를 정확한 선입선출(FIFO) 순서로 직렬 반영해야 하는 경우**가 많습니다.

이때 프로세스 전체에 전역 락(Global Lock) 하나를 걸면 서로 무관한 유저나 다른 파일의 작업까지 줄줄이 대기하며 처리량이 급락합니다. 해법은 리소스 식별자(`key`)별로 직전 작업의 꼬리 프로미스를 `Map`에 보관하고, 같은 키로 새 작업이 들어오면 `prev.then(() => task())`로 체이닝하는 **키별 비동기 직렬화 큐(Per-Key Async Mutex)**입니다. 이렇게 구성하면 서로 다른 키(`user:1`과 `user:2`)는 완벽히 병렬 실행되면서, 동일한 키에 대한 변경 경합만 순서대로 직렬화됩니다.

라이브 코딩과 실무 구현에서 이 패턴을 작성할 때 시스템을 마비시키는 **두 가지 치명적 결함**을 반드시 방어해야 합니다.

* **체인 오염(Poisoned Queue) 현상:** 앞선 작업 하나가 예외를 던져 `rejected` 상태가 된 프로미스를 그대로 `Map`의 꼬리로 저장해 두면, 구획 3(`2.5`)에서 확인한 프로미스 전파 규칙에 의해 그 뒤에 이어 붙는 모든 후속 `.then(() => nextTask())`가 실행되지 않고 영구 스킵됩니다. 따라서 호출자에게는 실제 작업의 성공/실패를 담은 `current` 프로미스를 그대로 반환하되, **`Map`에 저장하는 꼬리(`settledTail`)는 반드시 에러를 삼켜 `fulfilled` 상태로 복원한 체인**이어야 합니다.
* **동적 키 메모리 누수:** 유저 ID나 임시 파일 경로처럼 동적 키가 끝없이 유입되는 서버 환경에서 완료된 키를 방치하면 `Map` 크기가 무한 증식합니다. `finally` 블록에서 현재 `Map`에 기록된 꼬리가 자기 자신(`settledTail`)과 일치하는지 확인(대기 중인 후속 작업이 없는지 검증)한 뒤 엔트리를 삭제해야 GC가 메모리를 회수할 수 있습니다.

```js
export class KeyedAsyncQueue {
  #tails = new Map();

  enqueue(key, task) {
    const prev = this.#tails.get(key) ?? Promise.resolve();

    // 호출자에게 반환할 실제 결과 프로미스 (성공 값 또는 원본 에러 전파)
    const current = prev.then(() => task());

    // 1. 체인 오염 방지: 앞 작업이 reject되어도 다음 작업이 실행되도록 에러를 격리한 꼬리 생성
    const settledTail = current.then(
      () => undefined,
      () => undefined,
    );
    this.#tails.set(key, settledTail);

    // 2. 메모리 누수 방지: 뒤에 새로 줄 선 작업이 없을 때만 Map에서 키 제거
    settledTail.finally(() => {
      if (this.#tails.get(key) === settledTail) {
        this.#tails.delete(key);
      }
    });

    return current;
  }
}
```

---

<a id="explicit-resource-management-using"></a>
### `4.1` 명시적 자원 관리(`using` / `await using`)와 `SuppressedError` 보존

`3.9`의 큐 엔트리 정리부터 DB 트랜잭션 세션, 파일 핸들, 테스트용 임시 디렉터리 삭제에 이르기까지, 획득한 자원을 블록 종료 시 누수 없이 반납하는 작업은 백엔드와 테스트 인프라의 핵심입니다. 지금까지는 이를 위해 매번 수동 `try { ... } finally { await cleanup(); }` 블록을 중첩 작성해야 했습니다.

하지만 수동 `try ... finally` 패턴에는 잘 알려지지 않은 **원인 에러 은폐(Error Masking) 결함**이 숨어 있습니다. 본문 로직(`work()`)에서 치명적인 비즈니스 예외가 발생해 블록을 탈출하는 직후, 네트워크 단절 등으로 `finally` 안의 `cleanup()`에서도 추가 예외가 터지면 **`finally`의 새 예외가 원래의 본문 예외를 완전히 덮어써 버립니다**. 프로덕션 로그에는 "연결 종료 실패"만 남고 정작 왜 트랜잭션이 깨졌는지 근본 원인 단서가 증발하는 것입니다.

TC39 Explicit Resource Management 표준(`using` 및 비동기 `await using`)은 컴파일러와 V8 런타임 차원에서 이 수명 주기를 자동화합니다. 객체에 `[Symbol.dispose]()` 또는 비동기 `[Symbol.asyncDispose]()` 메서드만 구현해 두고 블록 안에서 `await using res = await acquire()`로 선언하면 다음과 같은 안전성이 보장됩니다.

* **역순(LIFO) 자동 해제:** 한 스코프 안에 여러 자원을 순서대로 선언(`await using a = ...; await using b = ...;`)하면 내부 스택에 등록되었다가 정상 반환이든 예외 탈출이든 스코프를 벗어나는 순간 **선언의 역순(`b` → `a`)으로 정리**되어 C++의 RAII나 Python의 `AsyncExitStack`과 동일한 의존성 안전성을 제공합니다.
* **`SuppressedError` 이중 보존:** 본문 예외(`originalErr`)와 자원 해제 예외(`disposeErr`)가 동시에 충돌하면 어느 하나도 버리지 않고 `new SuppressedError(disposeErr, originalErr)`로 묶어 던집니다. 호출부의 에러 로거는 `err.error`(정리 중 발생한 에러)와 `err.suppressed`(원래 본문에서 터진 근본 에러)를 모두 추적할 수 있습니다.
* **공유 핸들의 멱등성 주의:** 만약 비동기 `[Symbol.asyncDispose]()`가 외부에서 수동으로도 호출될 수 있는 공유 핸들이라면, 중복 해제 에러가 나지 않도록 내부 플래그나 정리 프로미스 메모이제이션(`cleanupPromise ??= ...`)으로 멱등성(Idempotency)을 보장해야 합니다.

```js
export class TempWorkspace {
  #cleanupPromise = null;

  constructor(rootPath, removeDirFn) {
    this.rootPath = rootPath;
    this.removeDirFn = removeDirFn;
  }

  // 중복 호출에도 안전하도록 정리 프로미스를 메모이제이션해 멱등성 보장
  [Symbol.asyncDispose]() {
    this.#cleanupPromise ??= Promise.resolve().then(() =>
      this.removeDirFn(this.rootPath),
    );
    return this.#cleanupPromise;
  }
}

export async function runIsolatedJob(createWorkspace) {
  await using ws = await createWorkspace();

  // 본문 에러가 터진 뒤 removeDirFn에서도 에러가 터지면
  // 원본 에러를 덮어쓰지 않고 SuppressedError(disposeErr, originalErr)로 두 원인을 모두 보존함
  if (!ws.rootPath.startsWith('/tmp/')) {
    throw new Error('Unsafe workspace directory');
  }
}
```

---

<a id="dual-sync-callback-error-first-api"></a>
### `4.3` [심화] 동기·콜백 이중 모드 API의 통합 Error-First 경계 설계

현대 애플리케이션 코드는 대부분 `Promise`와 `async`/`await` 위에서 작성되지만, Node.js 생태계의 기반 라이브러리(암호화·토큰 검증 모듈, 압축 유틸리티 등)나 NestJS에서 레거시 SDK 어댑터를 작성할 때는 `fn(input, options, callback)` 형태로 **`callback` 인자 유무에 따라 동기 반환과 Error-First 콜백(`(err, result)`)을 모두 지원하는 이중 모드 API**를 다루게 됩니다.

이중 모드 함수를 설계할 때 가장 흔히 저지르는 치명적 실수는 함수 최상단에서 입력 검증이나 옵션 정규화(`normalizeOptions(options)`)를 먼저 실행한 뒤, 핵심 로직만 `try { ... } catch (err) { callback(err); }`로 감싸는 것입니다.

콜백을 전달한 호출자(예: 레거시 인증 미들웨어나 스트림 파이프라인)는 모든 실패가 예외 없이 콜백의 첫 번째 인자 `err`로 들어올 것이라 신뢰하기 때문에 함수 호출부 바깥에 별도의 동기 `try / catch`를 두지 않는 경우가 많습니다. 이 상태에서 잘못된 옵션 타입 때문에 `try` 바깥의 `normalizeOptions`가 동기적으로 `TypeError`를 `throw`해 버리면, 콜백이 아예 실행되지 않은 채 호출 스택이 즉시 터져 요청 유실이나 프로세스 수준의 `uncaughtException` 장애로 번집니다.

따라서 `typeof callback === 'function'` 분기가 성립하는 순간, **옵션 정규화와 사전 검증부터 코어 로직 실행까지 단 하나의 예외도 새어 나가지 않도록 단일 `try / catch` 경계 안으로 모두 밀어 넣어 `callback(err)`로 일관되게 포워딩**해야 합니다. 반대로 `callback`이 생략된 동기 호출 모드에서는 예외를 잡지 않고 그대로 호출자에게 전파합니다. 아울러 콜백 모드에서 `callback(err)`를 동기적으로 즉시 실행할지, 아니면 구획 3(`2.5`)에서 언급한 Zalgo 현상을 막기 위해 `queueMicrotask`나 `process.nextTick`으로 한 틱 지연해 항상 비동기 호출을 보장할지는 API 계약에 맞춰 일관되게 고정해야 합니다.

```js
export function verifyTokenDualMode(token, options, callback) {
  // verifyTokenDualMode(token, callback) 형태의 인자 생략 오버로드 정규화
  if (typeof options === 'function') {
    callback = options;
    options = {};
  }

  // 1. 콜백 모드: 옵션 파싱 에러까지 반드시 동일 try/catch 안에 가두어 Error-First 계약 준수
  if (typeof callback === 'function') {
    try {
      const normalized = normalizeVerifyOptions(options);
      const payload = verifyCoreSync(token, normalized);
      return callback(null, payload);
    } catch (err) {
      return callback(err);
    }
  }

  // 2. 동기 모드: 호출부의 try/catch가 직접 처리하도록 예외를 그대로 전파
  const normalized = normalizeVerifyOptions(options);
  return verifyCoreSync(token, normalized);
}
```

---

<a id="fake-timers-microtask-deadlock"></a>
### `4.5` 비동기 타이머 검증: Fake Timer의 마이크로태스크 교착과 비동기 플러시

구획 3의 `debounce`/`throttle`이나 실무의 지수 백오프 재시도(`retryAfterDelay`) 로직을 자동화 테스트(Vitest, Jest)로 검증할 때, 실제 시간을 수 초씩 기다리지 않기 위해 `setTimeout`을 가로채는 **Fake Timer**를 사용합니다. 그런데 `async`/`await`와 여러 단계의 `setTimeout`이 결합된 함수에 동기 타이머 전진 API인 `advanceTimersByTime(ms)`을 호출하면 테스트가 끝나지 않고 타임아웃으로 죽어버리는 교착(Deadlock) 현상이 발생합니다.

원인은 구획 3(`2.8`, `3.1`)에서 배운 이벤트 루프 스케줄링 규칙으로 정확히 설명됩니다. 아래와 같이 두 번의 지연을 연속으로 기다리는 함수를 가정해 봅시다.

```js
async function retryAfterDelay(fn, ms) {
  await new Promise((resolve) => setTimeout(resolve, ms)); // 1차 타이머
  await new Promise((resolve) => setTimeout(resolve, ms)); // 2차 타이머 (1차 await 재개 후에야 등록됨!)
  return fn();
}
```

동기 메서드인 `advanceTimersByTime(200)`을 호출하면 Fake Timer는 **현재 타이머 큐에 등록되어 있는 1차 타이머만 동기 루프 안에서 실행**합니다. 1차 타이머 콜백이 `resolve()`를 호출하더라도, 첫 번째 `await` 이후의 코드(2차 `setTimeout`을 등록하는 코드)는 Microtask Queue에 적재된 채 대기합니다. 동기 `advanceTimersByTime`은 실행 도중 이벤트 루프에 제어권을 넘겨 Microtask Queue를 비우지 않고 그대로 200ms 루프를 완주해 반환해 버리므로, 2차 타이머는 영원히 등록조차 되지 못한 채 `pending` 상태로 멈추는 것입니다.

이를 해결하는 API가 비동기 타이머 전진인 **`advanceTimersByTimeAsync(ms)`**입니다. 이 메서드는 (구현 방식은 라이브러리마다 다르지만, Vitest가 쓰는 `@sinonjs/fake-timers` 기준으로는) 각 타이머 콜백 실행 사이에 마이크로태스크를 양보하는 방식으로 **매 틱마다 Microtask Queue가 완전히 드레인될 때까지 기다린 다음 후속 타이머로 시간을 전진**시키므로 `async`/`await` 체인을 끝까지 완주합니다.

단, `advanceTimersByTimeAsync`를 사용할 때 주의할 실무 함정이 하나 있습니다. 타이머가 비동기로 전진하는 도중에 대상 프로미스가 `reject`될 때, 아직 테스트 코드에서 `.rejects` 단언이나 `.catch()` 핸들러가 연결되어 있지 않으면 런타임이 이를 처리되지 않은 거부(`unhandledRejection`)로 간주해 경고를 띄우거나 테스트를 실패시킵니다. 따라서 실패 시나리오를 검증할 때는 타이머를 전진시키기 **전에** 프로미스의 거부 핸들러(또는 `expect(promise).rejects...` 체인)를 먼저 연결해 두어야 합니다. *(참고: 타이머와 함께 쓰이는 컴파일 타임 제네릭 단언인 `@ts-expect-error`와 `expectTypeOf`는 Part 2를 모두 학습한 뒤 구획 9의 정적 검증 파트에서 다룹니다.)*

```js
import { expect, test, vi } from 'vitest';

async function retryAfterDelay(fn, ms) {
  await new Promise((r) => setTimeout(r, ms));
  await new Promise((r) => setTimeout(r, ms));
  return fn();
}

test('연속 await 타이머 체인 검증과 unhandledRejection 방지', async () => {
  vi.useFakeTimers();

  // 1. 성공 케이스: 매 타이머 사이 Microtask를 플러시하며 2차 타이머까지 완주
  const okTask = retryAfterDelay(async () => 'done', 100);
  await vi.advanceTimersByTimeAsync(200);
  await expect(okTask).resolves.toBe('done');

  // 2. 실패 케이스: 타이머 전진 도중 터질 에러를 잡기 위해 rejects 체인을 먼저 연결!
  const failTask = retryAfterDelay(async () => {
    throw new Error('network down');
  }, 100);
  const rejectionAssertion = expect(failTask).rejects.toThrow('network down');

  await vi.advanceTimersByTimeAsync(200);
  await rejectionAssertion;

  vi.useRealTimers();
});
```

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`AbortController` & 위임** | 단일 `signal`로 `fetch`와 다중 DOM 리스너를 원자적 해지, 이벤트는 캡처링→타깃→버블링 전파 | 이전 `fetch` 지연 응답이 최신 UI 덮어쓰기, 버튼 내 `<svg>` 클릭 시 `e.target` 불일치 | 언마운트/재요청 시 `abort()` 호출, 위임 타깃 탐색은 `e.target.closest()` 사용 |
| **키별 직렬화 큐** | `Map`에 키별 직전 프로미스 꼬리를 저장하고 `prev.then(task)`로 동일 키만 FIFO 직렬화 | `rejected` 꼬리 저장 시 후속 큐 영구 먹통(체인 오염), 동적 키 무한 누적으로 메모리 누수 | 꼬리는 에러를 삼킨 정착 체인으로 저장하고 `finally`에서 유휴 키 삭제 |
| **`using` / `await using`** | 스코프 종료 시 `Symbol.dispose`/`asyncDispose`를 **역순(LIFO)** 자동 호출 | 수동 `finally` 정리 중 예외 발생 시 원래 본문 에러가 덮어써져(Masking) 원인 소실 | 자원 객체에 `asyncDispose` 구현(공유 시 멱등성 보장), `SuppressedError`로 양쪽 에러 추적 |
| **이중 모드 API 경계** | `cb` 유무로 동기 반환과 Error-First 콜백을 분기하되 검증부터 코어까지 단일 경계 유지 | `try` 바깥의 옵션 정규화가 동기 `throw`를 던져 콜백 우회 및 `uncaughtException` 유발 | 콜백 분기 진입 즉시 옵션 파싱을 포함한 전 과정을 단일 `try / catch`로 감싸 `cb(err)` 전달 |
| **Fake Timer 플러시** | 동기 `advanceTimersByTime`은 Microtask 미플러시, `Async` 버전은 매 틱 마이크로태스크 드레인 | `await` 뒤 후속 타이머가 등록되지 않아 테스트 타임아웃 교착, 지연 중 reject 시 `unhandledRejection` | 비동기 타이머 코드는 `advanceTimersByTimeAsync` 사용, 전진 전 `.rejects` 핸들러 선결속 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 이벤트 위임 핸들러에서 `e.target.tagName === 'BUTTON'`으로 검사하면 왜 클릭이 씹히는 경우가 생기나요?**
>   **A.** `e.target`은 리스너가 달린 요소(`e.currentTarget`)가 아니라 실제 클릭된 최하위 요소를 가리키므로, 버튼 내부의 아이콘(`<svg>`)이나 텍스트(`<span>`)를 클릭하면 조건이 거짓이 되어 반드시 `e.target.closest('button')`으로 탐색해야 합니다.
> * **Q. 키별 비동기 직렬화 큐(`Map` + `.then` 체이닝) 구현 시 앞선 작업이 실패하면 왜 해당 키의 큐 전체가 멈추나요?**
>   **A.** `Map`에 `rejected` 상태인 프로미스를 그대로 꼬리로 저장하면 후속 `.then(() => nextTask())` 콜백이 실행되지 않고 건너뛰어지므로, 호출자에게는 원본 프로미스를 반환하더라도 `Map`에는 에러를 삼켜 정착시킨 프로미스를 저장해야 합니다.
> * **Q. 기존의 `try ... finally` 대신 `using` / `await using`을 썼을 때 예외 처리 측면에서 가장 큰 이점은 무엇인가요?**
>   **A.** 수동 `finally`에서 정리 에러가 터지면 본문의 원래 에러가 덮어써져 증발하지만, `using`/`await using`은 선언 역순 해제를 보장할 뿐 아니라 `SuppressedError`를 통해 본문 에러(`suppressed`)와 정리 에러(`error`)를 모두 보존합니다.
> * **Q. `async`/`await`가 포함된 타이머 로직을 테스트할 때 `advanceTimersByTime`이 멈추는 이유는 무엇인가요?**
>   **A.** 동기 타이머 전진은 콜백 실행 사이에 Microtask Queue를 비우지 않아서 첫 `await` 이후에 실행될 2차 타이머 등록 코드가 스케줄링되지 못하기 때문이며, 매 틱 마이크로태스크를 플러시하는 `advanceTimersByTimeAsync`를 써야 합니다.

---

## 구획 5. 모듈 그래프, 지연 평가 스트리밍, 메타프로그래밍 (`4.6 → 5.0`)

---

<a id="commonjs-copy-vs-esm-live-binding"></a>
### `4.6` 모듈 그래프의 두 세계: CommonJS 값 복사와 ES Modules Live Binding

구획 1부터 4까지는 단일 파일·함수 스코프 안에서의 메모리와 비동기 수명 주기를 다루었습니다. 실무 애플리케이션은 수백 개의 파일을 엮어 동작하므로, 이제 이 스코프 규칙이 **파일(모듈) 경계를 넘나들 때 어떻게 연결되고 초기화되는지**로 시야를 넓혀야 합니다. Node.js(NestJS)와 프론트엔드 번들러(Next.js)가 공존하는 현대 생태계에서 가장 까다로운 설정 충돌과 부팅 장애는 모두 **CommonJS(`require`)**와 **ES Modules(`import`)**의 근본적인 동작 차이에서 비롯됩니다.

두 모듈 시스템의 핵심 차이는 **"런타임 값의 복사본(스냅샷)을 넘기는가, 실행 전 파싱 단계에 읽기 전용 메모리 주소(Live Binding)를 공유하는가"**입니다.

CommonJS의 `require('./a')`는 본질적으로 런타임에 실행되는 일반 동기 함수 호출입니다. 따라서 `if` 조건문 안에서 동적 문자열 경로로 호출할 수 있는 유연함이 있지만, 모듈 실행이 끝난 시점의 `module.exports` 객체를 **얕은 복사(스냅샷)** 형태로 반환합니다. 이 때문에 원시값을 내보낸 뒤 원본 모듈 내부에서 그 값을 변경해도 이미 값을 복사해 간 쪽에는 최신 상태가 반영되지 않으며, 번들러가 코드를 실제로 실행해 보기 전에는 어떤 속성이 쓰이는지 확정할 수 없어 미사용 코드 제거(Tree Shaking)가 불가능합니다.

반면 ES Modules(ESM)는 코드를 실행하기 전 정적 분석을 거치는 3단계 파이프라인으로 동작합니다.

1. **구성(Construction):** 진입점부터 모든 `import` 문을 정적으로 파싱하여 전체 모듈 의존성 그래프를 먼저 그립니다.
2. **인스턴스화(Instantiation):** 코드를 아직 한 줄도 실행하지 않은 상태에서 각 모듈의 `export` 슬롯을 메모리에 할당하고, 이를 가져가는 `import` 식별자를 **동일한 메모리 주소에 읽기 전용(Live Binding)**으로 미리 묶습니다.
3. **평가(Evaluation):** 의존성 그래프의 최하단 말단 모듈부터 상향식으로 실제 본문 코드를 실행하며 메모리 슬롯에 값을 채웁니다.

이 구조적 차이는 두 모듈 `A ↔ B`가 서로를 참조하는 **순환 참조(Circular Dependency)** 상황에서 정반대의 프로덕션 장애를 만들어냅니다. CommonJS 환경(전통적인 NestJS 빌드 기본값)에서는 `A`가 실행 도중 `B`를 `require`하고 `B`가 다시 실행 중인 `A`를 `require`하면, Node.js가 무한 루프를 막기 위해 아직 완성되지 않은 `A`의 **빈 객체(`{}`)** 스냅샷을 `B`에게 그대로 넘겨줍니다. 에러 없이 조용히 통과한 뒤 런타임 도중에 `undefined` 함수를 호출하거나 NestJS 의존성 주입(DI) 메타데이터가 `undefined`로 유실되는 사일런트 버그가 터지는 이유입니다.

반대로 ESM 환경에서는 바인딩 주소 자체는 2단계(인스턴스화)에 이미 연결되어 있으므로 호이스팅되는 `function` 선언문은 순환 참조에서도 정상 작동합니다. 그러나 아직 3단계 평가 순서가 도달하지 않은 `const`/`let` 변수나 부모 `class`를 모듈 최상단 스코프에서 즉시 읽으려 하면 구획 1(`0.6`)에서 다룬 **TDZ(`ReferenceError: Cannot access before initialization`)**가 발동하여 앱 부팅 즉시 실패(Fail-fast)합니다. 또한 ESM을 쓰더라도 수십 개 모듈을 한곳에 모아 `export * from '...'`으로 재노출하는 대형 배럴 파일(`index.js`)에 모듈 최상단 부수효과(Side Effect)가 섞여 있으면, 번들러가 안전을 위해 미사용 모듈까지 제거하지 못해 Next.js 클라이언트 번들 크기가 비대해지는 함정에 빠집니다.

```js
// --- counter.mjs (ESM 내보내기 모듈) ---
export let count = 0;
export function increment() {
  count += 1;
}

// --- main.mjs (ESM 가져오기 모듈) ---
import { count, increment } from './counter.mjs';

console.log(count); // 0
increment();
// CommonJS 원시값 복사였다면 여전히 0이지만, ESM Live Binding은 원본 메모리 슬롯을 직접 읽음
console.log(count); // 1

// 가져온 쪽에서는 읽기 전용 뷰만 가지므로 직접 재할당 시도 시 즉시 에러 발생
// count = 99; // TypeError: Assignment to constant variable
```

---

<a id="iterators-generators-and-async-streams"></a>
### `4.8` 지연 평가와 상수 메모리 스트리밍: Iterator, Generator, `for await...of`

구획 1(`0.3`)에서 일반 함수는 호출되면 끝까지 실행된 뒤 콜 스택에서 완전히 소멸한다고 했고, 구획 3(`3.4`)에서 `Promise.all`은 모든 결과를 한꺼번에 배열에 모은다고 했습니다. 만약 NestJS 배치 서버에서 수백만 건의 주문 레코드를 DB 커서나 외부 페이지네이션 API로 읽어 처리할 때, 전체 데이터를 배열에 `push`하거나 `Promise.all`로 적재하면 V8 힙 메모리 한계를 초과해 프로세스가 OOM(Out Of Memory)으로 죽습니다.

컬렉션 전체를 메모리에 미리 올리는 조급한 평가(Eager Evaluation) 대신, **소비자가 다음 데이터를 요청할 때만 실행 컨텍스트를 잠시 깨워 딱 한 건씩 생산하는 지연 평가(Lazy Evaluation)** 표준이 바로 **Iterator 프로토콜과 Generator(`function*`)**입니다.

어떤 객체든 `[Symbol.iterator]()` 메서드를 구현해 `{ next(): { value, done } }` 형태의 이터레이터 객체를 반환하면 `for...of` 루프, 전개 연산자(`...`), 구조 분해 할당과 즉시 호환됩니다. 이를 직접 상태 객체로 짜는 대신 `function*` 제너레이터 함수를 사용하면 엔진이 컨텍스트 제어를 대행해 줍니다. 제너레이터는 호출 시 본문을 즉시 실행하지 않고 내부 지역 변수와 명령어 포인터(실행 위치)를 보존한 제너레이터 객체를 반환하며, 소비자가 `.next()`를 부를 때마다 다음 `yield` 문을 만날 때까지만 실행한 뒤 값을 내어주고 콜 스택에서 내려옵니다.

여기에 비동기 I/O를 결합한 **`async function*`(`Symbol.asyncIterator`)**는 실무 대용량 스트리밍의 핵심 무기입니다. `.next()`가 `Promise<{ value, done }>`를 반환하므로, 소비자가 `for await (const item of stream)` 루프 안에서 현재 항목의 DB 저장이나 외부 전송을 마칠 때까지 다음 페이지 네트워크 조회 자체가 자동으로 지연됩니다. 복잡한 스트림 파이프라인 설정 없이도 소비자 처리 속도에 맞춰 생산 속도를 늦추는 자연스러운 **Pull 기반 역압력(Backpressure)**과 **상수 메모리(`O(1)`)** 처리가 동시에 달성되며, 이미 처리한 직전 청크는 참조가 끊겨 즉시 GC 대상이 됩니다.

단, 자원 수명 주기 관점에서 반드시 챙겨야 할 함정이 하나 있습니다. `for...of`나 `for await...of` 루프 본문에서 조건 달성으로 `break`/`return`하거나 예외가 터져 조기 탈출하면, 엔진이 자동으로 이터레이터의 `.return()` 메서드를 호출해 제너레이터 내부의 `finally` 블록(파일 핸들 닫기, DB 커서 반납)을 실행해 줍니다. 반면 루프 문법 없이 수동으로 `iterator.next()`만 직접 호출하는 커스텀 제어 코드를 작성할 때는 조기 종료 시 반드시 `await iterator.return?.()`을 명시적으로 호출해 주어야 커서 및 메모리 누수를 막을 수 있습니다.

```js
// 수백만 건의 커서 기반 API를 상수 메모리(O(1))와 자동 역압력으로 순회하는 Async Generator
export async function* paginateOrders(fetchPage) {
  let cursor = undefined;
  try {
    do {
      // 소비자가 이전 페이지의 모든 yield 항목을 소비할 때까지 다음 API 호출을 대기함
      const page = await fetchPage(cursor);
      for (const order of page.items) {
        yield order;
      }
      cursor = page.nextCursor;
    } while (cursor);
  } finally {
    // 소비자가 for await...of 중간에 break/return으로 빠져나가도 자동 호출되는 정리 구간
    console.log('Cursor stream safely closed');
  }
}

export async function findFirstUrgentOrder(fetchPage) {
  for await (const order of paginateOrders(fetchPage)) {
    if (order.startsWith('URGENT:')) {
      // 조건 충족 즉시 탈출 -> 이후 페이지 네트워크 조회 중단 + 제너레이터 finally 즉시 실행
      return order;
    }
  }
  return null;
}
```

---

<a id="proxy-reflect-receiver-binding"></a>
### `5.0` [심화] 반응형 시스템과 메타프로그래밍: `Proxy`와 `Reflect`의 `receiver` 바인딩

Part 1의 대미를 장식할 주제는 구획 2에서 다룬 객체의 내부 슬롯 동작(`[[Get]]`, `[[Set]]`, 프로토타입 체인, `this` 바인딩)을 런타임에 통째로 가로채 재정의하는 메타프로그래밍 도구인 **`Proxy`와 `Reflect`**입니다. 직접 `Proxy`를 작성할 일은 드물더라도 React 생태계의 상태 관리 라이브러리(Valtio, MobX, Immer)가 어떻게 불변성과 렌더링 추적을 자동화하는지, NestJS가 어떻게 지연(Lazy)/요청 스코프 프로바이더를 감싸는지 이해하려면 이 메커니즘을 알아야 합니다.

과거의 반응형 시스템(Vue 2 등)은 `Object.defineProperty`를 사용해 객체의 개별 속성을 getter/setter로 덮어썼습니다. 그러나 이 방식은 구조적으로 이미 존재하는 키만 변이시킬 수 있어 **초기화 시점에 중첩 객체의 모든 키를 재귀 순회해야 하므로 초기 마운트 비용이 크고, 동적 속성 추가(`obj.newKey = 1`), 속성 삭제(`delete obj.key`), `'key' in obj` 검사, 배열 인덱스 직접 대입이나 `Map`/`Set` 변이를 감지하지 못하는 한계**가 있었습니다.

ES6 `Proxy`는 개별 속성이 아니라 **대상 객체 전체의 앞단을 감싸 최대 13종의 객체 내부 슬롯 연산을 트랩(Trap)으로 가로챕니다**. 속성 읽기(`get`), 쓰기(`set`)는 물론 삭제(`deleteProperty`), `in` 연산자(`has`), 키 열거(`ownKeys`)까지 모두 포착하며, 중첩된 하위 객체는 초기화 시점이 아니라 실제로 접근(`get`)되는 순간에만 프록시로 감싸는 지연 래핑(Lazy Wrapping)이 가능해 대규모 상태 트리의 초기 비용을 극적으로 줄입니다.

여기서 시니어 면접의 단골 변별 포인트는 **"왜 `Proxy`의 `get` 트랩 안에서 `return target[key]`로 바로 반환하지 않고 굳이 `Reflect.get(target, key, receiver)`를 함께 써야 하는가?"**입니다.

구획 2(`1.9`)의 `this` 바인딩 원리를 떠올려 봅시다. 대상 객체에 내부 속성 `this._price`를 읽는 접근자 프로퍼티(`get total() { return this._price * 1.1; }`)가 정의되어 있을 때, 트랩 내부에서 `target[key]`를 직접 평가하면 getter 내부의 호출 주체(`this`)가 프록시가 아닌 **원본 `target` 객체**로 풀려 버립니다. 그 결과 getter 안에서 일어나는 `this._price` 접근은 프록시 트랩을 완전히 우회하게 되어, `_price`가 변경되어도 `total`을 구독 중인 UI 컴포넌트가 리렌더링되지 않는 치명적인 의존성 추적 단절 버그가 발생합니다. `Reflect.get(target, key, receiver)`의 세 번째 인자로 프록시 자신(또는 프록시를 상속받은 하위 객체)인 `receiver`를 넘겨주어야 getter 내부의 `this`가 끝까지 프록시를 가리키며 중첩 속성 접근까지 빠짐없이 추적됩니다.

반면 `Proxy`를 실무에 도입할 때는 두 가지 런타임 제약을 반드시 의식해야 합니다.

* **참조 동일성 불일치(`proxy !== rawTarget`):** 프록시는 원본과 다른 별개의 참조 주소를 가집니다. 원본 객체를 `Set`이나 `Map`의 키로 넣은 뒤 프록시 참조로 `.has(proxy)`나 `.get(proxy)`를 호출하면 다른 객체로 판별되어 조회에 실패합니다.
* **Private 필드 및 내장 슬롯 호환 에러:** ES2022 클래스 비공개 필드(`#field`)나 `Date`, `Map`, `Set`처럼 엔진 내부 전용 슬롯(`[[MapData]]` 등)에 직접 접근하는 내장 메서드는 `this`가 반드시 프록시가 아닌 원본 인스턴스여야만 동작합니다. 단순 포워딩 프록시로 `Map`을 감싸 `.get()`을 호출하면 `TypeError: Method get Map.prototype.get called on incompatible receiver` 크래시가 발생하므로 내장 컬렉션은 별도의 바인딩 분기 처리가 필요합니다.

```js
const cartState = {
  _price: 1000,
  get taxedTotal() {
    // receiver 바인딩이 깨지면 여기서의 this가 원본 cartState가 되어 _price 추적이 누락됨!
    return this._price * 1.1;
  },
};

const accessedKeys = [];

const reactiveCart = new Proxy(cartState, {
  get(target, key, receiver) {
    accessedKeys.push(key);
    // ❌ 잘못된 구현: return target[key]; -> accessedKeys에 ['taxedTotal']만 기록됨
    // ✅ 올바른 구현: this를 receiver(reactiveCart)로 유지하여 내부 this._price 읽기까지 트랩 통과
    return Reflect.get(target, key, receiver);
  },
});

console.log(reactiveCart.taxedTotal); // 1100
console.log(accessedKeys);            // ['taxedTotal', '_price']
```

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **CJS vs ESM** | CJS는 런타임 동기 실행 후 값 스냅샷 복사, ESM은 정적 파싱 후 읽기 전용 Live Binding 연결 | 순환 참조 시 CJS는 빈 객체 `{}` 반환으로 사일런트 `undefined` 에러, ESM은 미평가 `const`/`class` 접근 시 TDZ 크래시, 부수효과 배럴 파일로 Tree Shaking 무력화 | 모듈 최상단 즉시 실행 로직 제거, 대형 `export *` 배럴 지양 및 명시적 하위 경로 import 사용 |
| **Generator & 스트리밍** | `function*`/`async function*`가 `next()` 호출 시점에만 `yield` 단위로 컨텍스트 재개·중단 | 대용량 커서/API 전체를 배열·`Promise.all`로 적재 시 힙 OOM, 수동 `.next()` 중단 시 자원 누수 | 대용량 배치는 `for await...of`로 상수 메모리(`O(1)`) 역압력 처리, 수동 제어 시 `iterator.return?.()` 보장 |
| **`Proxy` & `Reflect`** | 객체 전체에 최대 13종 내부 슬롯 트랩 부착, `Reflect.get(..., receiver)`로 체인 내 `this` 보존 | 트랩 내 `target[key]` 직접 반환 시 getter 내부 의존성 추적 단절, `proxy !== raw` 불일치, `Map`/`#private` 호환 에러 | `Proxy` 트랩은 반드시 `Reflect` + `receiver` 쌍으로 위임, `Map`/`Date`/Private 필드는 원본 바인딩 분기 처리 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 두 모듈이 서로 순환 참조할 때 CommonJS와 ES Modules는 각각 어떻게 다르게 실패하나요?**
>   **A.** CommonJS는 아직 실행이 끝나지 않은 시점의 불완전한 빈 객체(`{}`) 복사본을 넘겨주어 나중에 `undefined` 호출 버그를 일으키는 반면, ESM은 메모리 주소(Live Binding)는 미리 연결하되 평가 전인 `const`/`let`이나 `class`에 즉시 접근하면 TDZ `ReferenceError`로 즉시 실패합니다.
> * **Q. 수백만 건의 API 페이지네이션을 처리할 때 `async function*`와 `for await...of`를 쓰면 왜 OOM이 나지 않나요?**
>   **A.** 전체 응답을 배열에 모으지 않고 소비자가 현재 항목 처리를 마치고 다음 `.next()`를 요청할 때만 컨텍스트를 재개해 한 페이지씩 가져오는 Pull 기반 역압력이 작동하며, 이미 소비된 이전 청크는 즉시 GC로 회수되어 상수(`O(1)`) 메모리를 유지하기 때문입니다.
> * **Q. `Proxy`의 `get` 트랩에서 `target[key]` 대신 `Reflect.get(target, key, receiver)`를 써야 하는 이유는 무엇인가요?**
>   **A.** 대상 객체나 프로토타입 체인에 getter가 있을 때 `target[key]`로 읽으면 getter 내부의 `this`가 원본 객체로 풀려 중첩 속성 접근이 프록시 트랩을 우회하지만, `receiver`를 전달하면 `this`가 프록시로 유지되어 모든 하위 속성 접근까지 온전히 추적되기 때문입니다.

---

# Part 2. TypeScript 타입 시스템과 정적 도메인 아키텍처

## 구획 6. 타입 소거 경계, 구조적 계약, 제어 흐름 좁히기 (`5.1 → 6.5`)

---

<a id="type-erasure-and-set-theory-model"></a>
### `5.1` [Bridge 3] 타입 소거(Type Erasure) 경계와 집합론적 멘탈 모델

Part 1에서 다룬 실행 컨텍스트, 프로토타입 체인, 이벤트 루프는 코드가 실제 실행되는 순간 V8 엔진 위에서 물리적으로 작동하는 메커니즘입니다. 반면 Part 2에서 다룰 TypeScript의 세계로 넘어올 때 가장 먼저 세워야 할 대원칙은 **"모든 타입 정보는 컴파일(또는 트랜스파일·타입 스트리핑) 단계가 끝나면 런타임 메모리에서 흔적도 없이 소거된다"**는 사실입니다.

이 **타입 소거(Type Erasure)** 경계를 망각하면 프로덕션에서 가장 흔한 아키텍처 결함이 발생합니다. 예를 들어 NestJS 컨트롤러의 `@Body() dto: CreateUserDto`나 Next.js 클라이언트의 `await res.json() as UserProfile`처럼 외부 네트워크 경계에 TypeScript 타입만 선언해 두면, 컴파일된 JavaScript 코드에는 아무런 검증 로직도 남지 않습니다. 공격자나 외부 서버가 숫자 대신 문자열을 보내더라도 런타임에는 그 잘못된 페이로드가 그대로 메모리에 적재되어 비즈니스 로직 한복판에서 크래시를 일으킵니다. 즉, 정적 타입은 **컴파일 타임에 검증된 코드 내부의 불변 계약**을 지키는 도구이며, 외부 입력이 유입되는 **시스템 경계에서는 반드시 Part 1에서 배운 런타임 값 검사(`typeof`, `in`, 스키마 파서)가 정적 타입과 맞물려야** 합니다.

소거되기 전 컴파일 타임에 타입 체커가 수만 줄의 코드 호환성을 판단하는 원리는 놀랍도록 단순한 **집합론(Set Theory)** 모델을 따릅니다. 타입을 '클래스 설계도'가 아니라 **'허용 가능한 런타임 값들의 집합'**으로 바라보면 이후의 모든 고급 타입 연산이 하나의 직관으로 꿰어집니다.

* **전체집합(`unknown`):** 세상에 존재하는 모든 JS 값을 담을 수 있는 가장 넓은 최상위(Top) 집합입니다.
* **공집합(`never`):** 원소가 단 하나도 존재할 수 없는 빈 집합(Bottom)으로, 도달 불가능한 분기나 절대 발생할 수 없는 상태를 나타냅니다.
* **단일 원소 집합(Literal Types)과 넓히기(Widening):** `'PAID'`나 `200`은 오직 그 값 하나만 원소로 갖는 집합이며, 이를 `let` 변수에 담으면 재할당 가능성을 열어두기 위해 상위 집합인 `string`이나 `number`로 추론 범위가 넓혀집니다.
* **합집합(`A | B`)과 교집합(`A & B`):** 유니온(`|`)은 두 집합의 값 범위를 합친 더 넓은 집합이고, 인터섹션(`&`)은 양쪽의 조건을 동시에 만족하는 더 좁고 구체적인 집합입니다.
* **부분집합과 할당 호환성(`Sub extends Super`):** 집합 `A`가 집합 `B`의 부분집합이면 `A`의 모든 원소는 곧 `B`의 원소이므로, `A` 타입의 값을 `B` 타입 변수에 안전하게 대입할 수 있습니다.

---

<a id="structural-typing-and-excess-property-check"></a>
### `5.4` 구조적 타이핑(Structural Typing)과 신선한 리터럴의 잉여 속성 검사

집합론 모델 위에서 TypeScript가 두 객체 타입의 부분집합(호환성) 여부를 판별하는 기준은 Java나 C# 같은 **명목적 타이핑(Nominal Typing)**과 근본적으로 다릅니다. 인터페이스 `A`와 클래스 `B`의 이름이나 상속 선언이 전혀 달라도, **`B`가 `A`에서 요구하는 모든 필수 속성과 호환 타입을 포함하고 있기만 하면 할당이 허용되는 구조적 타이핑(덕 타이핑의 정적 버전)**을 채택하고 있습니다. 객체 집합의 입장에서 보면 속성이 더 많이 정의된 구체적인 객체일수록 조건이 까다로운 **부분집합(Sub)**이 되므로, 필수 속성만 요구하는 더 넓은 상위 집합(Super) 변수에 대입될 수 있는 것입니다.

그런데 실무에서 개발자들을 가장 당황하게 만드는 지점은 **"중간 변수에 담아 넘기면 통과하던 객체가, 인라인 객체 리터럴로 직접 넘기면 갑자기 컴파일 에러를 내는 현상"**입니다.

원인은 컴파일러의 **신선도(Freshness) 기반 잉여 속성 검사(Excess Property Checking)**에 있습니다. `{ timeout: 3000, retries: 3 }`처럼 아직 어떤 변수에도 담기지 않고 방금 생성된 '신선한(Fresh)' 객체 리터럴을 변수 타입이나 함수 인자에 직접 대입할 때, 이 리터럴은 다른 곳에서 참조될 일이 없으므로 선언된 타입에 없는 추가 속성은 99% **개발자의 오타(예: `timout`)이거나 내부에서 무시될 무의미한 옵션**입니다. 따라서 타입 체커는 이 순간에만 구조적 타이핑을 잠시 조여 선언되지 않은 잉여 속성을 컴파일 에러로 차단합니다.

반면 객체 리터럴을 중간 변수(`const raw = ...`)에 먼저 할당하는 순간 Freshness 표식이 사라지고 일반 구조적 타이핑 규칙으로 돌아가 잉여 속성이 조용히 통과합니다. 이 비대칭성은 두 가지 치명적인 프로덕션 함정을 만듭니다.

* **의도치 않은 데이터 유출 및 덮어쓰기:** NestJS 서비스나 ORM 업데이트 메서드에 중간 변수를 그대로 넘기면, 타입 선언에는 없는 민감 필드(`passwordHash`, `isAdmin`)가 컴파일 에러 없이 런타임 DB 쿼리나 외부 API 응답 페이로드까지 흘러들어갈 수 있습니다.
* **런타임 키 순회 오염:** 함수가 `config: UserConfig` 타입을 인자로 받았더라도 런타임에는 구조적 타이핑을 통과한 수십 개의 여분 키가 함께 들어있을 수 있으므로, 내부에서 `Object.keys(config)`로 순회해 동적 쿼리나 DOM 속성을 생성할 때는 선언되지 않은 추가 키의 존재를 항상 전제하고 방어해야 합니다.

```ts
interface UserConfig {
  timeout: number;
}

// 1. 신선한(Fresh) 객체 리터럴 직접 대입 -> 오타 및 무시될 옵션 방지를 위해 잉여 속성 에러 발생
// const directCfg: UserConfig = { timeout: 3000, retries: 3 };
// Error: Object literal may only specify known properties, and 'retries' does not exist in type 'UserConfig'.

// 2. 중간 변수 경유 -> Freshness가 소멸하여 구조적 타이핑(부분집합 허용)으로 조용히 통과
const rawPayload = { timeout: 3000, retries: 3, secretToken: 'xyz' };
const indirectCfg: UserConfig = rawPayload; // 컴파일 OK! (런타임에는 secretToken이 그대로 살아있음)

// Object.keys(indirectCfg) 실행 시 ['timeout', 'retries', 'secretToken'] 전체가 순회됨
```

---

<a id="interface-merging-vs-type-alias"></a>
### `5.7` 객체 계약의 두 도구: `interface` 선언 병합·캐싱과 `type` 별칭의 선택 기준

구조적 객체 계약을 코드로 선언할 때 TypeScript는 `interface`와 `type` 별칭 두 가지 문법을 제공합니다. 단순한 객체 형태는 어느 쪽으로 작성해도 비슷하게 동작하지만, 컴파일러 내부 동작과 확장성 측면에서는 명확한 차이가 존재합니다.

`interface`는 오직 객체(또는 호출 가능 시그니처)의 형태만 기술할 수 있는 **개방형(Open-ended) 계약**입니다. 같은 스코프나 모듈 보강(`declare module`)을 통해 동일한 이름의 `interface`를 여러 번 선언하면 속성이 하나로 합쳐지는 **선언 병합(Declaration Merging)**을 지원합니다. Node.js의 전역 환경 변수(`NodeJS.ProcessEnv`)에 커스텀 키를 추가하거나, NestJS 미들웨어·가드에서 `Express.Request` 객체에 인증된 `user` 속성을 주입해 확장할 때 `interface`가 필수적으로 쓰이는 이유입니다. 또한 컴파일러 타입 체커 내부에서 `interface A extends B`는 평탄화된 단일 객체 심볼로 **이름 단위 캐싱**이 이루어지기 때문에, 수백 개 패키지가 얽힌 대규모 모노레포에서 교차 타입(`type A = B & C`)을 중첩 평가하는 것보다 타입 검사 속도가 빠르고 에러 메시지도 훨씬 간결하게 출력됩니다. (하위 인터페이스에서 상위 속성 타입을 호환되지 않게 재정의하면 병합 대신 즉시 명확한 컴파일 에러를 내어 실수도 잡아줍니다.)

반면 `type` 별칭은 재선언이 금지된 **닫힌(Closed) 일반 타입 표현식**입니다. 객체뿐만 아니라 원시값, 튜플, 합집합 유니온(`A | B`), 그리고 구획 8에서 다룰 매핑·조건부 타입까지 모든 집합 연산을 자유롭게 표현할 수 있습니다.

실무에서 두 도구를 혼용할 때 겪게 되는 두 가지 미묘한 장애 시나리오도 알아두어야 합니다.

* **의도치 않은 선언 병합 사고:** 같은 파일이나 전역 스코프에 우연히 동일한 이름의 `interface`를 두 번 선언하면 에러 없이 두 구조가 조용히 합쳐져, 인스턴스 생성 시 알 수 없는 필수 속성 누락 에러가 나거나 함수 오버로드 시그니처가 꼬이는 혼란이 발생합니다.
* **암묵적 인덱스 시그니처 부재:** `interface`는 언제든 선언 병합으로 새로운 타입의 속성이 추가될 가능성이 열려 있기 때문에 컴파일러가 **암묵적 인덱스 시그니처(Implicit Index Signature)**를 부여하지 않습니다. 이 때문에 동일 구조라도 `type` 별칭 객체는 `Record<string, unknown>` 매개변수에 바로 전달되지만, `interface`로 선언한 객체는 인덱스 시그니처 호환 에러로 막히는 차이가 발생합니다.

따라서 실무 아키텍처에서는 **외부 모듈 보강 계약이나 도메인 엔티티·클래스의 객체 상속 계층에는 `interface extends`를 사용하고, 닫힌 도메인 상태 유니온(`A | B`)과 타입 변환 유틸리티에는 `type`을 일관되게 사용**하는 기준이 가장 명쾌합니다.

```ts
// 1. interface extends: 이름 단위 심볼 캐싱 및 외부 모듈 확장(Declaration Merging)에 최적
export interface BaseEntity {
  readonly id: string;
  readonly createdAt: Date;
}

export interface OrderSummary extends BaseEntity {
  readonly status: 'PENDING' | 'PAID' | 'CANCELED';
}

// 2. type 별칭: interface로는 절대 표현할 수 없는 닫힌 판별 유니온 및 집합 연산에 사용
export type OrderActionResult =
  | { ok: true; data: OrderSummary }
  | { ok: false; code: 'NOT_FOUND' | 'CONFLICT' };
```

---

<a id="unknown-vs-any-and-type-guard-limits"></a>
### `6.0` 시스템 경계 방어: `unknown` vs `any`와 내장 타입 가드의 한계

외부 네트워크(`fetch` 응답, `JSON.parse`), 스토리지, 혹은 `try / catch (err)` 블록처럼 컴파일 시점에 값의 형태를 전혀 알 수 없는 시스템 경계에서는 어떤 타입으로 값을 맞이해야 할까요?

여기서 `any`를 쓰는 것은 타입 체커의 전원을 꺼버리는 것과 같습니다. `any`는 모든 타입 검사를 비활성화해 존재하지 않는 메서드 호출이나 속성 접근을 전면 허용하며, 그 결과 값이 다른 변수들을 타고 흘러가며 애플리케이션 전체의 정적 안전망을 전염병처럼 무너뜨립니다. 오타 하나가 그대로 프로덕션 런타임 `TypeError` 장애로 직결되는 것입니다.

반면 `5.1`에서 전체집합으로 정의한 **`unknown`**은 `any`와 똑같이 세상의 어떤 값이든 대입받을 수 있으면서도, **런타임 타입 가드로 구체적인 부분집합으로 좁히기(Narrowing) 전에는 그 어떤 속성 접근이나 함수 호출, 산술 연산도 전면 금지**합니다. 컴파일러가 개발자에게 "검증 코드를 통과시키기 전에는 이 데이터를 건드릴 수 없다"고 강제하는 안전한 격리실입니다.

`unknown` 값을 안전하게 열어보려면 Part 1에서 확인한 런타임 연산자 기반의 내장 가드를 통과시켜 허용 가능한 연산 집합을 점진적으로 확정해야 합니다.

* **`typeof`:** `'string'`, `'number'`, `'boolean'`, `'function'` 등 원시값과 함수를 좁힙니다. 단, 구획 1(`0.0`)에서 강조했듯 **`typeof null === 'object'`라는 JS 엔진 스펙** 때문에 객체 여부를 좁힐 때는 반드시 `val !== null` 검사를 함께 묶어야 합니다.
* **`instanceof`:** `err instanceof Error`처럼 프로토타입 체인(`[[Prototype]]`) 상에 특정 생성자가 존재하는지 검사합니다.
* **`in` 연산자 및 `Array.isArray`:** `'code' in val`로 속성 키 존재 여부를 확인하거나(단, 구획 2에서 보았듯 프로토타입 상속 키까지 `true`가 될 수 있음에 유의), 배열 여부를 확정합니다.

단, 비즈니스 로직 곳곳에서 `unknown`을 매번 수동으로 좁히면 보일러플레이트 코드가 급증합니다. 따라서 실무에서는 외부 입력이 들어오는 **최외곽 경계(NestJS ValidationPipe, Next.js Server Action 입구, API 응답 어댑터)에서 딱 한 번만 검증하여 검증된 내부 도메인 타입으로 변환해 안쪽으로 흘려보내는 어댑터 패턴**을 표준으로 삼아야 합니다.

```ts
// JSON.parse 결과나 catch(err) 객체를 시스템 경계에서 안전하게 정제하는 패턴
export function extractErrorMessage(err: unknown): string {
  // 1. 프로토타입 체인 검사
  if (err instanceof Error) {
    return err.message;
  }

  // 2. 객체 구조 좁히기: typeof null === 'object' 함정을 막기 위해 err !== null 필수 병행
  if (typeof err === 'object' && err !== null && 'message' in err) {
    const candidate = (err as { message: unknown }).message;
    if (typeof candidate === 'string') {
      return candidate;
    }
  }

  return 'Unexpected system error';
}
```

---

<a id="discriminated-union-and-never-exhaustiveness"></a>
### `6.3` 판별된 유니온(Discriminated Union)과 `never` 완전성 검사

외부 경계를 통과해 내부 도메인 모델로 들어온 상태 데이터(예: 비동기 API 요청 상태, 결제 수단별 페이로드, 도메인 이벤트)를 표현할 때 가장 흔히 저지르는 실수는 하나의 인터페이스에 옵셔널 속성(`?`)을 잔뜩 나열하는 것입니다. `{ status: string; data?: Order; errorCode?: number }`처럼 모델링하면 `{ status: 'SUCCESS', errorCode: 500 }` 같은 불가능한 상태 조합이 허용될 뿐 아니라, 여러 멤버의 옵셔널 속성이 겹칠 때 조건문 분기에서 타입 좁히기가 실패합니다.

이를 구조적으로 해결하는 도메인 모델링의 정석이 **판별된 유니온(Discriminated Union, 태그된 유니온)**입니다. 유니온을 구성하는 모든 멤버 객체가 `kind`, `status`, `type` 같은 **공통된 이름의 리터럴 판별자(Discriminant) 속성**을 갖도록 설계하는 것입니다. 이렇게 묶어 두면 컴파일러의 제어 흐름 분석(Control Flow Analysis)이 `switch (state.status)`나 `if (state.ok === true)` 같은 동등 비교를 만나는 즉시 일치하는 단일 멤버만 남기고 나머지 유니온 후보들을 깔끔하게 소거합니다. React에서 로딩/성공/에러 UI를 분기하거나 NestJS CQRS 이벤트 핸들러를 분기할 때 단 한 줄의 타입 단언(`as`) 없이도 해당 상태 전용 속성에 안전하게 접근할 수 있습니다.

여기에 반드시 한 쌍으로 결합해야 하는 안전장치가 공집합 **`never`를 활용한 완전성 검사(Exhaustiveness Check)**입니다. 유니온의 모든 멤버를 `case`마다 하나씩 처리하고 나면, 마지막 `default` 블록에 도달했을 때 변수에 남아 있는 가능 집합은 원소가 모두 빠진 공집합 `never`가 됩니다. 이때 `default` 블록에서 인자를 `never` 타입으로 받는 `assertNever(s)` 함수를 호출해 두면 강력한 미래 방어막이 생깁니다.

6개월 뒤 동료 개발자가 비즈니스 요구사항에 따라 유니온에 새로운 상태 멤버(`| { kind: 'triangle'; base: number; height: number }`)를 추가하고 특정 파일의 `switch` 분기 수정을 깜빡하더라도, 처리되지 않은 `'triangle'` 객체가 `default`로 흘러들어와 `never` 매개변수에 대입을 시도하면서 **빌드 타임에 즉시 컴파일 에러를 터뜨립니다**. 완전성 검사를 생략하면 새 도메인 상태가 추가될 때 아무런 경고 없이 분기를 빠져나가 런타임에 조용히 `undefined`를 반환하는 사일런트 버그로 이어집니다.

```ts
type PaymentEvent =
  | { kind: 'CARD_APPROVED'; approvalNo: string; amount: number }
  | { kind: 'VIRTUAL_ACCOUNT_ISSUED'; bankCode: string; accountNo: string };

// 공집합 never만 인자로 허용하는 완전성 검증 헬퍼
function assertNever(unhandled: never): never {
  throw new Error(`Unhandled event variant: ${JSON.stringify(unhandled)}`);
}

export function formatReceiptNotice(event: PaymentEvent): string {
  switch (event.kind) {
    case 'CARD_APPROVED':
      return `카드 승인 완료 (${event.approvalNo}): ${event.amount}원`;
    case 'VIRTUAL_ACCOUNT_ISSUED':
      return `가상계좌 발급 (${event.bankCode}): ${event.accountNo}`;
    default:
      // 추후 PaymentEvent에 'POINT_USED' 멤버가 추가되면 이 줄에서 즉시 컴파일 에러 발생!
      return assertNever(event);
  }
}
```

---

<a id="type-predicates-is-and-asserts"></a>
### `6.5` 런타임 검증과 정적 흐름의 계약: `is` 타입 서술어와 `asserts` 함수

`6.0`의 복잡한 `unknown` 검증 로직이나 배열 필터링 조건을 재사용하기 위해 별도의 헬퍼 함수 `function checkApiError(val: unknown): boolean`으로 분리하는 순간, 호출부의 `if (checkApiError(err))` 블록 안에서는 갑자기 타입 좁히기가 풀려버리는 현상을 겪게 됩니다.

TypeScript의 제어 흐름 분석은 기본적으로 현재 함수 본문 안의 인라인 조건식만 추적할 뿐, 외부 함수가 반환한 단순 `boolean` 값만 보고서는 인자의 타입이 어떻게 검증되었는지 추론하지 못하기 때문입니다. 런타임 검증 함수의 결과를 호출부의 정적 타입 체커에게 전달하려면 두 가지 명시적 반환 시그니처 계약을 사용해야 합니다.

1. **사용자 정의 타입 가드(`param is Type`):** 함수가 `true`를 반환했을 때 해당 조건문(`if` 블록 또는 `Array.prototype.filter`) 스코프 내부에서 인자의 타입을 `Type`으로 좁힙니다. 예컨대 `(T | null | undefined)[]` 배열에서 `.filter((x): x is T => x != null)`을 호출해야 비로소 결과 배열 타입이 `T[]`로 정제됩니다.
2. **Assertion 함수(`asserts param is Type`):** 불리언을 반환하는 대신 조건이 거짓일 때 즉시 예외를 `throw`하는 가드 패턴입니다. 이 함수가 예외를 던지지 않고 정상 반환되면, **호출 지점 아래쪽의 나머지 코드 스코프 전체**에 좁혀진 `Type`이 일괄 전파됩니다. NestJS 서비스 초입의 도메인 불변식 검증이나 테스트 코드의 선행 조건 단언에서 중첩 `if` 들여쓰기를 없애는 데 탁월합니다.

하지만 이 두 문법에는 시니어 개발자가 극도로 경계해야 할 **컴파일러의 맹목적 신뢰 트레이드오프**가 있습니다. TypeScript는 `is ApiError`라고 선언된 함수 본문 안의 실제 런타임 조건식이 정말로 `ApiError`의 모든 필드를 빠짐없이 검사하는지 논리적 정합성을 검증하지 않습니다. 심지어 함수 본문에 무조건 `return true;` 한 줄만 적어 놓아도 컴파일러는 이를 곧이곧대로 믿고 타입을 좁혀줍니다.

따라서 인터페이스에 새 필수 필드가 추가되었는데 수동 작성한 `is` 가드 함수 업데이트를 누락하면, 컴파일러를 속여 프로덕션 런타임에 `TypeError`를 유발하는 시한폭탄이 됩니다. 복잡한 외부 DTO나 API 응답 검증에서는 수동 `is` 가드를 직접 짜는 대신 Zod 같은 런타임 스키마 검증기와 결합해 런타임 검사와 정적 타입 추론의 단일 진실 공급원(Single Source of Truth)을 일치시키는 것이 안전합니다.

```ts
export interface ApiErrorPayload {
  code: number;
  message: string;
}

// 1. 타입 서술어(is): true 분기 블록 및 .filter() 내부의 타입을 좁힘
export function isApiErrorPayload(val: unknown): val is ApiErrorPayload {
  return (
    typeof val === 'object' &&
    val !== null &&
    'code' in val &&
    typeof (val as ApiErrorPayload).code === 'number' &&
    'message' in val &&
    typeof (val as ApiErrorPayload).message === 'string'
  );
}

// 2. Assertion 시그니처(asserts): 통과 직후부터 함수 끝까지 좁혀진 타입을 전파
export function assertNonEmptyString(
  val: unknown,
  fieldName: string,
): asserts val is string {
  if (typeof val !== 'string' || val.trim().length === 0) {
    throw new Error(`Invalid ${fieldName}: expected non-empty string`);
  }
}

export function processWebhook(rawBody: unknown, authHeader: unknown) {
  assertNonEmptyString(authHeader, 'Authorization');
  // 이 줄부터 authHeader는 조건문 중첩 없이 자동으로 string 타입으로 확정됨
  console.log(authHeader.toUpperCase());

  if (isApiErrorPayload(rawBody)) {
    // if 블록 내부에서 ApiErrorPayload로 안전하게 좁혀짐
    console.error(`[${rawBody.code}] ${rawBody.message}`);
  }
}
```

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **구조적 타이핑 & Freshness** | 이름 무관 멤버 구조로 호환성 판별, 단 **직접 전달된 신선한 객체 리터럴**만 잉여 속성 차단 | 중간 변수 경유 시 잉여 필드가 조용히 통과해 API/DB 오염, `Object.keys()` 순회 시 예상 외 키 노출 | 외부 전송/저장 시 명시적 필드 매핑(DTO 변환), 런타임 키 순회 시 추가 키 방어 |
| **`interface` vs `type`** | `interface`는 선언 병합 지원 및 이름 단위 캐싱, `type`은 재선언 불가 닫힌 집합 표현식 | 동명 `interface` 중복 선언 시 의도치 않은 자동 병합, `Record<string, unknown>` 대입 시 암묵적 인덱스 시그니처 에러 | 객체 상속·외부 모듈 보강은 `interface extends`, 상태 유니온·변환 유틸리티는 `type` 사용 |
| **`unknown` vs `any`** | `any`는 타입 검사 해제, `unknown`은 모든 값 수용 후 가드 통과 전까지 모든 연산 차단 | `JSON.parse`/`catch(e)`에 `any` 방치 시 오타 크래시, `typeof val === 'object'` 단독 사용 시 `null` 통과 | 경계 입력은 `unknown` 고정, `val !== null` 병행 검사 및 최외곽 어댑터에서 1회 정제 |
| **판별된 유니온 & `never`** | 공통 리터럴 판별자(`kind`)로 분기 소거 후 `default`에서 공집합 `never` 할당 검사 | 옵셔널 속성 남발로 불가능 상태 허용, 신규 도메인 상태 추가 시 `switch` 분기 누락 및 `undefined` 반환 | 상태 모델은 판별자 유니온으로 설계하고 모든 `default` 분기에 `assertNever` 배치 |
| **`is` & `asserts` 가드** | `is`는 `true` 조건 블록 내 좁히기, `asserts`는 정상 반환 이후 스코프 전체에 타입 전파 | 가드 본문 로직이 부실해도 컴파일러가 검증하지 못해 잘못된 런타임 값을 신뢰하고 크래시 | 단순 원시/널 필터 외의 복잡한 외부 스키마는 런타임 스키마 검증기(Zod 등)와 결합 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 객체 리터럴에 선언되지 않은 속성을 넣어 바로 대입하면 에러가 나는데, 왜 변수에 한 번 담아서 대입하면 에러가 안 나나요?**
>   **A.** TypeScript는 본래 필수 속성만 만족하면 추가 속성을 허용하는 구조적 타입 시스템이며, 변수에 담기지 않은 신선한(Fresh) 객체 리터럴을 직접 대입할 때만 오타 방지를 위해 예외적으로 잉여 속성 검사(Excess Property Checking)를 수행하기 때문입니다.
> * **Q. 대규모 프로젝트에서 객체 상속 구조를 잡을 때 교차 타입(`&`) 대신 `interface extends`를 권장하는 컴파일러 내부 이유는 무엇인가요?**
>   **A.** `interface extends`는 타입 체커 내부에서 평탄화된 단일 객체 심볼로 이름을 캐싱하여 재사용하므로, 매번 중첩 구조를 재평가하는 교차 타입(`&`)보다 대규모 코드베이스의 컴파일 속도가 빠르고 에러 메시지도 간결하기 때문입니다.
> * **Q. `switch` 문에서 모든 유니온 케이스를 다 처리했는데도 굳이 `default`에 `never` 할당 검사를 넣는 이유는 무엇인가요?**
>   **A.** 지금은 모든 케이스가 처리되었더라도 향후 유니온에 새로운 상태 멤버가 추가되었을 때, 분기 처리를 빠뜨린 모든 파일의 `default` 블록에서 새 멤버가 `never`에 할당될 수 없다는 컴파일 에러를 즉시 발생시켜 런타임 누락 버그를 컴파일 타임에 잡아내기 위해서입니다.
> * **Q. 사용자 정의 타입 가드(`x is User`)를 사용할 때 가장 주의해야 할 위험 요소는 무엇인가요?**
>   **A.** 컴파일러는 함수 본문의 런타임 조건식이 실제 `User` 구조와 일치하는지 검증하지 않고 반환 시그니처만 무조건 신뢰하므로, 본문 검증이 허술하거나 필드 변경 후 가드 수정을 누락하면 컴파일을 통과하고도 런타임 에러가 터질 수 있습니다.

---

## 구획 7. 불변성 제어, 변성(Variance), 제네릭 제약과 추론 통제 (`6.6 → 7.8`)

---

<a id="subtyping-and-container-variance"></a>
### `6.6` [Mini Bridge] 서브타이핑 방향성과 컨테이너의 변성(Variance)

구획 6(`5.1`)에서 타입 `Sub`가 타입 `Super`의 부분집합일 때(`Sub <: Super`, 예: `Dog extends Animal`), `Sub` 타입의 값을 `Super` 타입 변수에 안전하게 대입할 수 있다고 정의했습니다. 단일 객체를 직접 대입할 때는 이 규칙이 직관적이지만, 실무 코드는 거의 언제나 타입을 배열(`T[]`), 함수(`(x: T) => R`), 프로미스(`Promise<T>`) 같은 **복합 컨테이너나 제네릭 매개변수**로 한 겹 감싸서 전달합니다.

이때 근본적인 설계 질문이 등장합니다. **`Dog`를 `Animal`에 대입할 수 있다면, `Dog[]` 배열을 `Animal[]`에 대입하거나 `(d: Dog) => void` 함수를 `(a: Animal) => void` 자리에 대입하는 것도 과연 안전한가?**

컨테이너 바깥의 대입 가능 방향이 안쪽 요소의 서브타이핑 방향과 어떻게 연동되는지를 나타내는 성질을 **변성(Variance)**이라 부릅니다.

* **공변성(Covariance):** 안쪽 타입의 방향(`Sub <: Super`)이 컨테이너 바깥에서도 **그대로 유지(`Box<Sub> <: Box<Super>`)**됩니다. 값을 꺼내 읽기만 하는(출력) 위치에서 안전합니다.
* **반공변성(Contravariance):** 안쪽 타입의 방향이 컨테이너 바깥에서는 **정반대로 뒤집힙니다(`Consumer<Super> <: Consumer<Sub>`)**. 값을 외부로부터 주입받아 소비하는(입력) 위치에서 요구됩니다.
* **불변성(Invariance)과 이변성(Bivariance):** 읽기와 쓰기가 동시에 일어나는 가변 컨테이너는 원래 정확히 같은 타입만 허용해야 안전하며(불변), 반대로 양방향 대입을 모두 느슨하게 열어둔 상태를 이변이라 합니다.

구획 7에서는 먼저 **읽기 전용 불변성과 넓히기 제어(`Readonly`, `as const`, `satisfies`)**로 가변 컨테이너의 오염을 막는 법을 살펴보고, 이어서 **함수의 변성과 제네릭 제약·추론 통제(`keyof`, `NoInfer`)**로 재사용 가능한 타입 안전 API를 설계하는 원리를 파헤칩니다.

---

<a id="readonly-as-const-and-array-covariance"></a>
### `6.8` `Readonly<T>`와 `as const`의 불변성 범위, 그리고 가변 배열 공변성의 함정

구획 1(`0.0`)에서 런타임의 `const` 키워드는 변수 재할당만 막을 뿐 객체 내부 변이를 막지 못한다고 했습니다. 컴파일 타임에 객체 속성의 수정을 차단하기 위해 TypeScript는 `Readonly<T>` 유틸리티와 `as const` 단언을 제공하지만, 두 도구의 보호 범위는 결정적으로 다릅니다.

내장 `Readonly<T>`는 내부적으로 `{ readonly [P in keyof T]: T[P] }`로 정의되어 있어 **최상위 1단계 속성만 읽기 전용으로 잠그는 얕은 불변성(Shallow Immutability)**만 제공합니다. 따라서 중첩된 내부 객체나 배열의 속성은 여전히 아무런 컴파일 경고 없이 수정할 수 있습니다. 반면 객체나 배열 리터럴 표현식 뒤에 붙이는 **`as const`(Const Assertion)**는 중첩된 모든 하위 속성에 재귀적으로 `readonly`를 부여하는 동시에, 문자열·숫자·배열을 넓히지 않고 가장 좁은 리터럴 타입과 읽기 전용 튜플로 고정합니다.

더 치명적인 프로덕션 함정은 **가변 배열(`T[]`)의 불안전한 공변성 허용**에 숨어 있습니다. 이론적으로 요소를 읽고 쓸 수 있는 가변 배열은 불변(Invariant)이어야 안전하지만, TypeScript는 개발 편의를 위해 `Dog[]`(`Sub[]`)를 `Animal[]`(`Super[]`)에 대입할 수 있도록 공변성을 허용합니다.

그 결과, 어떤 함수가 매개변수를 `list: Animal[]`로 선언하고 호출자가 `const dogs: Dog[] = [...]`를 넘기면 컴파일을 무사히 통과합니다. 이어서 함수 본문이 `list.push({ name: 'Nabi' })`처럼 `bark()` 메서드가 없는 일반 `Animal`(또는 `Cat`) 객체를 배열에 밀어 넣더라도 `list`의 정적 타입은 `Animal[]`이므로 컴파일러가 아무런 에러를 내지 않습니다. 함수가 끝난 뒤 호출자가 `dogs[1].bark()`를 실행하는 순간, 순수했던 `Dog[]` 배열이 오염되어 프로덕션 런타임에 `TypeError` 크래시가 터집니다.

따라서 React 컴포넌트의 배열 Props나 NestJS 서비스의 조회용 목록 파라미터처럼 함수 내부에서 요소를 변이시키지 않을 입력 배열은 습관적인 `T[]` 대신 반드시 **`readonly T[]`(또는 `ReadonlyArray<T>`)**로 선언해야 합니다. `readonly` 배열은 `push`, `pop`, `splice` 및 인덱스 재할당 시그니처 자체가 제거되어 있으므로, `Dog[]`를 `readonly Animal[]`로 받는 편리한 공변성은 그대로 누리면서도 원본 배열 오염을 컴파일 타임에 정적으로 거부할 수 있습니다.

```ts
interface Animal {
  name: string;
}
interface Dog extends Animal {
  bark(): void;
}

// 1. 가변 배열 매개변수: 공변성 때문에 호출자의 Dog[] 배열이 런타임에 오염됨!
function unsafeAppend(list: Animal[]) {
  list.push({ name: 'Nabi' }); // 컴파일 OK -> 하지만 원본 Dog[]에 bark 없는 객체 유입
}

const myDogs: Dog[] = [{ name: 'Coco', bark: () => console.log('Woof') }];
unsafeAppend(myDogs);
// myDogs[1].bark(); // 런타임 TypeError: myDogs[1].bark is not a function

// 2. 읽기 전용 배열 매개변수: Dog[] 대입(공변)은 허용하되 변이(Mutation)는 컴파일 차단
function safeInspect(list: readonly Animal[]): string[] {
  // list.push({ name: 'Nabi' }); // 컴파일 에러: Property 'push' does not exist on 'readonly Animal[]'
  return list.map((a) => a.name);
}
```

---

<a id="annotation-vs-as-vs-satisfies"></a>
### `7.1` 스키마 검증과 추론 보존의 균형: `: T` vs `as T` vs `satisfies T`

라우트 설정 테이블, 다국어 사전, 디자인 테마 토큰처럼 **"정해진 스키마 계약을 어기지 않는지 검증받으면서도, 각 키와 리터럴의 정확한 추론 타입은 잃지 말아야 하는"** 상수 객체를 다룰 때 `: T`(타입 주석)와 `as T`(타입 단언) 모두 구조적인 결함을 드러냅니다.

먼저 변수에 **타입 주석(`const palette: Palette = ...`)**을 달면 변수의 정적 타입이 선언한 상위 타입 `Palette`로 통째로 덮어써지는 **타입 넓히기(Widening)**가 발생합니다. 예를 들어 `Palette`의 값 타입이 `string | [number, number, number]` 유니온이거나 키가 `Record<string, ...>` 인덱스 시그니처로 선언되어 있다면, 분명히 배열 `[255, 0, 0]`을 넣은 `palette.primary` 속성을 읽을 때도 컴파일러는 문자열일 가능성을 배제하지 못해 매 사용처마다 불필요한 `typeof` 타입 가드를 강제합니다.

그렇다고 넓히기를 피하겠다며 **타입 단언(`const palette = { ... } as Palette`)**을 쓰는 것은 구획 6에서 경고한 것처럼 컴파일러의 안전장치를 강제로 끄는 위험한 도박입니다. 필수 속성을 빠뜨리거나 오타 키(`primry`)를 적어도 컴파일이 통과해 런타임 장애로 이어지기 때문입니다.

이 딜레마를 정면으로 해결하기 위해 TypeScript 4.9에 도입된 연산자가 **`satisfies T`**입니다. `expr satisfies T`는 표현식이 `T` 타입에 할당 가능한지 호환성과 **신선한 리터럴의 잉여 속성 검사(Freshness)**만 엄격히 수행할 뿐, **표현식 자체가 가진 가장 좁고 구체적인 추론 타입은 건드리지 않고 그대로 보존**합니다. 덕분에 오타 키는 작성 즉시 컴파일 에러로 잡으면서, 배열을 넣은 속성은 튜플 메서드를, 문자열을 넣은 속성은 `string` 메서드를 분기 검사 없이 즉시 호출할 수 있습니다.

단, 실무에서 놓치기 쉬운 디테일이 하나 있습니다. `satisfies`만 단독으로 쓰면 키 구조와 속성별 타입 구분은 유지되지만, 객체 내부의 문자열·숫자 값 자체는 재할당을 대비해 여전히 가변 타입(`'#00ff00'` 대신 `string`, 배열 요소 변경 가능)으로 넓혀 추론됩니다. 값 자체까지 불변 리터럴 상수와 읽기 전용 튜플로 완전히 잠그려면 **`as const satisfies Readonly<...>`** 순서로 두 도구를 결합하는 것이 Next.js 라우트 맵이나 NestJS 설정 상수 정의의 완성형 패턴입니다.

```ts
type ColorValue = `#${string}` | readonly [number, number, number];
type ThemePalette = Record<'primary' | 'secondary', ColorValue>;

// 1. ': ThemePalette' 주석 사용 시 -> theme.primary가 ColorValue 유니온으로 넓혀져 [0] 접근 에러
// 2. 'as ThemePalette' 단언 사용 시 -> 필수 키 'secondary'를 빼먹어도 에러 미발생
// 3. 'as const satisfies ThemePalette' 조합 -> 스키마·오타 검증 + 리터럴 불변 추론 동시 달성!
export const theme = {
  primary: [255, 0, 0],
  secondary: '#00ff00',
  // typoKey: '#111111', // 컴파일 에러: 잉여 속성 검사(Freshness) 작동
} as const satisfies ThemePalette;

const red: 255 = theme.primary[0];                 // 좁히기 없이 정확한 리터럴 튜플 추론
const hexUpper = theme.secondary.toUpperCase();    // string 메서드 즉시 호출 가능
```

---

<a id="function-variance-and-method-bivariance"></a>
### `7.3` 함수의 변성(`strictFunctionTypes`)과 메서드 단축 구문의 이변성 함정

`6.8`에서 가변 배열의 공변성 함정을 확인했다면, 이제 고차 함수와 이벤트 콜백, 의존성 주입 인터페이스 전반을 지배하는 **함수 타입의 변성 규칙**을 정확히 이해해야 합니다. `Dog extends Animal`(`Dog <: Animal`) 관계일 때 두 함수를 맞바꿔 대입할 수 있는 조건은 **반환 위치**와 **매개변수 위치**에서 정반대로 작동합니다.

* **반환값 위치는 공변(Covariant):** 호출자가 `() => Animal` 함수를 기대하는 자리에 더 구체적인 `() => Dog` 함수를 건네주어도, 반환된 `Dog`에는 호출자가 쓰려는 `Animal.name` 속성이 반드시 존재하므로 안전합니다.
* **매개변수 위치는 반공변(Contravariant):** 반대로 호출자가 `(d: Dog) => void` 타입의 핸들러 변수에 함수를 담아 `handler(myDog)`로 호출하려는 상황을 생각해 봅시다. 이 자리에 더 넓은 타입을 처리할 줄 아는 `(a: Animal) => console.log(a.name)` 함수를 대입하는 것은 안전합니다(`Animal`을 처리할 수 있으면 `Dog`도 당연히 처리 가능). 그러나 거꾸로 모든 동물이 들어올 수 있는 `(a: Animal) => void` 자리에 좁은 타입을 요구하는 `(d: Dog) => d.bark()`를 대입하도록 허용하면, 호출자가 적법하게 `Cat`을 넘기는 순간 런타임에 `d.bark is not a function` 크래시가 터집니다.

초기 TypeScript는 DOM 이벤트 핸들러 등록 편의를 위해 함수 매개변수를 양방향 모두 허용하는 **이변(Bivariant)**으로 느슨하게 처리했으나, `strict` 모드의 하위 옵션인 **`strictFunctionTypes: true`**가 켜지면 함수 타입의 매개변수를 엄격하게 **반공변**으로 검사해 불안전한 대입을 차단합니다.

여기서 시니어 면접관들이 가장 즐겨 묻는 TypeScript 컴파일러의 숨겨진 사각지대가 등장합니다. **`strictFunctionTypes: true`가 켜져 있더라도, 인터페이스나 객체 타입 내부에서 '메서드 단축 구문(`method(arg: T): void`)'으로 선언한 함수는 여전히 이변적(Bivariant)으로 검사된다**는 사실입니다! (`Array<Dog>`를 `Array<Animal>`에 대입하는 기존 동작을 깨지 않기 위해 컴파일러가 남겨 둔 **의도적 예외**입니다. 배열의 `push(item: T)` 같은 내장 메서드가 메서드 구문으로 선언되어 있어, 이 예외 덕분에 해당 대입이 계속 허용됩니다.)

따라서 이벤트 버스 리스너, 검증기, 콜백 인터페이스를 습관적으로 메서드 구문(`onEvent(e: T): void`)으로 선언하면 `strict` 모드에서도 반공변 검사가 우회되어 런타임 크래시 구멍이 뚫립니다. 엄격한 매개변수 타입 안전이 요구되는 모든 콜백 프로퍼티는 반드시 **프로퍼티 화살표 함수 구문(`onEvent: (e: T) => void`)**으로 선언해야 `strictFunctionTypes`의 반공변 보호막이 정상 작동합니다.

```ts
interface Animal {
  name: string;
}
interface Dog extends Animal {
  bark(): void;
}

// ❌ 위험: 메서드 단축 구문 -> strictFunctionTypes: true 환경에서도 이변(Bivariant) 허용!
interface UnsafeListener<T> {
  handle(item: T): void;
}

// ✅ 안전: 프로퍼티 함수 구문 -> strictFunctionTypes: true에서 엄격한 반공변(Contravariant) 강제!
interface SafeListener<T> {
  handle: (item: T) => void;
}

const dogOnlyHandler = (d: Dog) => d.bark();

// 1. 메서드 구문은 Dog 전용 핸들러가 Animal 리스너 자리에 조용히 대입되어 런타임 크래시 유발!
const bad: UnsafeListener<Animal> = { handle: dogOnlyHandler }; // 컴파일 에러 없음!

// 2. 프로퍼티 함수 구문은 불안전한 공변 방향 대입을 컴파일 타임에 즉시 차단
// const good: SafeListener<Animal> = { handle: dogOnlyHandler };
// Error: Type '(d: Dog) => void' is not assignable to type '(item: Animal) => void'.

// 반공변 방향(Animal 핸들러 -> Dog 리스너 자리)은 안전하므로 정상 통과
const animalHandler = (a: Animal) => console.log(a.name);
const valid: SafeListener<Dog> = { handle: animalHandler };
void bad;
void valid;
```

---

<a id="generic-constraints-pick-and-strict-omit"></a>
### `7.6` 제네릭 제약(`extends keyof`)을 활용한 `Pick`과 `StrictOmit` 설계

구조적 객체 타입에서 필요한 필드만 골라내거나 민감한 필드를 제거해 파생 DTO를 만드는 일은 NestJS 요청/응답 스키마와 React 컴포넌트 Props 재사용의 일상적인 작업입니다. 이때 존재하지 않는 엉뚱한 키 이름을 넣는 실수를 컴파일 타임에 막아주는 장치가 **인덱스 타입 쿼리(`keyof`)와 제네릭 제약(`extends`)**의 결합입니다.

`keyof T` 연산자는 객체 타입 `T`가 가진 모든 공개 프로퍼티 키를 문자열/숫자/심볼 리터럴 유니온(예: `'title' | 'description' | 'completed'`)으로 추출합니다. 이를 제네릭 매개변수 `K`의 상한선(`K extends keyof T`)으로 걸어두면 `K`는 반드시 `T`의 키 집합 안에 속한 부분집합만 받을 수 있도록 강제됩니다. 표준 유틸리티 `Pick<T, K>`는 이 제약 위에서 매핑된 타입 `{ [P in K]: T[P] }`로 지정된 키만 순회하여 새 객체 타입을 조립합니다.

반면 특정 키를 제외한 나머지를 남기는 **`Omit<T, K>`의 표준 라이브러리 구현에는 치명적인 실무 함정**이 있습니다. `Omit`은 전체 키 `keyof T`에서 `K`를 뺀 차집합(`Exclude<keyof T, K>`)을 `Pick`에 넘기는 방식으로 동작하는데, TypeScript 내장 `Omit<T, K extends keyof any>`는 `T`에 애초에 존재하지 않는 키를 제외하려 할 때도 유연하게 쓰이도록 `K`의 제약을 `keyof T`가 아닌 `keyof any`(`string | number | symbol`)로 풀어 두었습니다.

이 느슨한 제약이 도메인 리팩터링과 만날 때 보안 및 데이터 정합성 사고가 터집니다. 예를 들어 `UserEntity`의 비밀번호 필드명이 `password`에서 `passwordHash`로 변경되었는데 응답 DTO가 여전히 `type PublicUser = Omit<UserEntity, 'password'>`로 남아 있거나 개발자가 `'pasword'`라고 오타를 내더라도, 내장 `Omit`은 **단 한 줄의 컴파일 에러도 내지 않고 조용히 통과시켜 `passwordHash`가 외부 API 응답에 그대로 노출**되게 만듭니다. 따라서 도메인 모델에서 제거 대상 키를 엄격히 검증해야 하는 실무 코드베이스에서는 `K extends keyof T` 제약을 강제한 **`StrictOmit`**을 공통 유틸리티로 정의해 사용하는 것이 훨씬 안전합니다.

```ts
// 1. Pick의 내부 원리: K를 keyof T의 부분집합으로 제약 후 매핑 순회
export type MyPick<T, K extends keyof T> = {
  [P in K]: T[P];
};

// 2. 표준 Omit: K가 keyof any로 열려 있어 오타나 리팩터링 누락을 잡지 못함
type LooseOmit<T, K extends keyof any> = Pick<T, Exclude<keyof T, K>>;

// 3. 실무 방어용 StrictOmit: 반드시 T에 실제 존재하는 키만 제거 대상으로 허용
export type StrictOmit<T, K extends keyof T> = Pick<T, Exclude<keyof T, K>>;

interface UserAccount {
  id: string;
  email: string;
  passwordHash: string;
}

// LooseOmit은 오타('password')를 무시해 결과 타입에 passwordHash가 그대로 남음!
type DangerousPublicUser = LooseOmit<UserAccount, 'password'>;

// StrictOmit은 존재하지 않는 키 지정 시 즉시 컴파일 에러로 방어
// type SafePublicUser = StrictOmit<UserAccount, 'password'>; // 컴파일 에러!
type SafePublicUser = StrictOmit<UserAccount, 'passwordHash'>; // { id: string; email: string }
void (null as unknown as DangerousPublicUser);
void (null as unknown as SafePublicUser);
```

---

<a id="multi-param-inference-and-noinfer"></a>
### `7.8` 다중 인자 제네릭 추론 오염 차단과 `NoInfer<T>`

제네릭 함수를 호출할 때 개발자가 매번 `<'dev' | 'prod'>`처럼 타입 인자를 수동으로 적지 않아도 되는 이유는 컴파일러가 전달된 값 인자들로부터 타입 매개변수 `T`를 역추론해 주기 때문입니다. 그러나 **하나의 타입 매개변수 `T`가 함수 시그니처의 두 군데 이상에 동시에 등장할 때**, 컴파일러의 친절한 추론이 오히려 검증망을 무너뜨리는 역효과를 냅니다.

허용된 상태 목록과 초기 폴백 값을 받는 `function selectDefault<T extends string>(options: T[], fallback: T): T` 함수를 생각해 봅시다. 우리의 의도는 첫 번째 인자 `options` 배열(`['dev', 'prod']`)을 기준으로 허용 집합 `T`를 확정한 뒤, 두 번째 인자 `fallback`이 그 집합 안에 속하는지 검사하는 것입니다. 하지만 호출자가 실수로 `selectDefault(['dev', 'prod'], 'staging')`처럼 없는 값을 넘기면, 컴파일러는 에러를 내는 대신 두 인자 위치에서 모두 추론 후보를 수집해 **`T`를 `'dev' | 'prod' | 'staging'` 합집합 유니온으로 넓혀 버리고 정상 통과**시킵니다. React의 커스텀 탭/셀렉트 훅(`useTabs(tabs, defaultTab)`)이나 유한 상태 머신(`createFSM(initial, states)`) 설계에서 잘못된 초기 상태 문자열이 프로덕션까지 흘러들어가는 단골 원인입니다.

이 추론 오염을 끊어내는 도구가 TypeScript 5.4에 내장된 고유 유틸리티 타입 **`NoInfer<T>`**입니다. 기준점이 아닌 검증 대상 매개변수 위치를 `fallback: NoInfer<T>`로 감싸면, 컴파일러에게 **"이 인자 위치에서는 `T`의 추론 후보를 절대 수집하지 말고, 다른 위치(`options`)에서 이미 추론이 끝난 `T`를 가져와 할당 호환성 검사만 수행하라"**고 명확한 추론 우선순위를 지시합니다.

`NoInfer<T>`는 컴파일 후 완전히 소거되므로 런타임 오버헤드가 전혀 없습니다. 만약 TypeScript 5.4 미만의 레거시 환경을 유지보수해야 한다면 교차 타입 `T & {}` 트릭을 써서 해당 인자의 추론 우선순위를 낮추거나 호출부에서 제네릭 인자를 명시적으로 전달하는 방식으로 우회할 수 있습니다. *(참고: 내장 `NoInfer<T>`가 `Data | undefined` 같은 유니온 제네릭 및 인라인 객체 리터럴 잉여 속성 검사와 만날 때 일으키는 컴파일러 내부 충돌과 분배적 해법은 구획 9의 심화 파트에서 이어서 해부합니다.)*

```ts
// ❌ 추론 오염 발생: T가 options와 fallback 양쪽에서 추론되어 오타('staging')까지 유니온에 흡수됨
function selectDefaultLoose<T extends string>(options: readonly T[], fallback: T): T {
  return options.includes(fallback) ? fallback : options[0];
}
const leaked = selectDefaultLoose(['dev', 'prod'], 'staging'); // 에러 없이 T = 'dev' | 'prod' | 'staging' 통과!

// ✅ NoInfer로 추론 원천 고정: 오직 options에서만 T('dev' | 'prod')를 추론하고 fallback은 검증만 수행
export function selectDefault<T extends string>(
  options: readonly T[],
  fallback: NoInfer<T>,
): T {
  return options.includes(fallback) ? fallback : options[0];
}

const okEnv = selectDefault(['dev', 'prod'], 'dev'); // OK (T = 'dev' | 'prod')
// const badEnv = selectDefault(['dev', 'prod'], 'staging');
// 컴파일 에러: Argument of type '"staging"' is not assignable to parameter of type '"dev" | "prod"'.
void leaked;
void okEnv;
```

---

### 구획 7 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`Readonly` & 배열 공변성** | `Readonly<T>`는 1단계 얕은 불변, `as const`는 깊은 리터럴 불변, 가변 배열 `Sub[]`는 `Super[]`에 공변 허용 | `Animal[]` 매개변수에 `Dog[]` 전달 후 내부 `.push(cat)` 실행 시 호출자의 원본 배열 런타임 오염 | 변이 없는 배열 Props/인자는 반드시 `readonly T[]`로 선언해 변이 메서드 원천 제거 |
| **`: T` vs `as T` vs `satisfies`** | `: T`는 상위 타입 넓히기, `as T`는 검증 강제 우회, `satisfies T`는 계약·오타 검증 후 좁은 추론 보존 | `: T` 주석으로 리터럴 추론 상실, `as T` 남발로 필수 필드 누락 크래시, `satisfies` 단독 사용 시 값 가변 추론 | 설정·라우트·테마 상수 객체는 `as const satisfies Readonly<...>` 조합으로 고정 |
| **함수 변성 (`strictFunctionTypes`)** | 반환 위치는 공변(`Sub -> Super`), 매개변수 위치는 반공변(`Super -> Sub`)이어야 호출 안전 | 인터페이스 내 **메서드 단축 구문(`fn(x: T): void`)** 사용 시 `strict` 모드에서도 이변 검사로 런타임 크래시 허용 | 콜백·핸들러 인터페이스는 반드시 프로퍼티 함수 구문(`fn: (x: T) => void`)으로 선언 |
| **`Pick` & `StrictOmit`** | `K extends keyof T`로 유효 키 제약 후 `[P in K]: T[P]` 추출, `Omit`은 `Exclude` 차집합 결합 | 표준 `Omit<T, 'typo'>`는 `K extends keyof any`라 필드명 변경·오타 시 민감 필드 미제거 노출 | 도메인 엔티티 필드 제거에는 `K extends keyof T`를 강제한 `StrictOmit` 사용 |
| **제네릭 추론 통제 (`NoInfer`)** | 다중 위치에 등장한 `T` 중 `NoInfer<T>`로 감싼 위치의 추론 기여를 차단하고 검사만 수행 | 초기값/폴백 인자에 오타 전달 시 컴파일러가 `T`를 합집합 유니온으로 넓혀 오타 통과 | 기준 컬렉션 외의 기본값·비교값 인자 위치에 `NoInfer<T>`(구버전은 `T & {}`) 적용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 함수 안에서 배열을 수정하지 않을 건데도 굳이 파라미터 타입을 `T[]` 대신 `readonly T[]`로 적어야 하는 이유가 있나요?**
>   **A.** TypeScript에서 가변 배열 `Sub[]`가 `Super[]`에 공변적으로 대입 가능하기 때문에 `T[]`로 두면 실수로 다른 서브타입 요소를 `push`해 호출자의 원본 배열을 오염시켜도 컴파일러가 막지 못하지만, `readonly T[]`는 공변성을 유지하면서 변이 메서드를 컴파일 타임에 완전히 차단하기 때문입니다.
> * **Q. 상수 설정 객체를 선언할 때 타입 주석(`: Config`) 대신 `satisfies Config`를 쓰면 무엇이 달라지나요?**
>   **A.** 타입 주석은 변수의 타입을 넓은 `Config` 타입으로 덮어써 구체적인 키와 리터럴 타입 정보를 잃어버리지만, `satisfies`는 스키마 호환성과 잉여 속성(오타)만 검증하고 객체 고유의 가장 좁은 추론 타입을 그대로 보존해 불필요한 타입 좁히기를 없애줍니다.
> * **Q. `tsconfig`에서 `strict: true`(`strictFunctionTypes: true`)를 켰는데도 콜백 인터페이스의 매개변수 타입 불일치를 못 잡는 경우는 왜 발생하나요?**
>   **A.** 인터페이스 안에서 함수를 메서드 단축 구문(`onData(x: T): void`)으로 선언하면 내장 배열 호환성 때문에 여전히 이변적(Bivariant)으로 느슨하게 검사되므로, 엄격한 반공변 검사를 활성화하려면 반드시 프로퍼티 함수 구문(`onData: (x: T) => void`)으로 작성해야 합니다.
> * **Q. 표준 `Omit<T, K>` 유틸리티가 리팩터링에 취약한 이유와 해결 방법은 무엇인가요?**
>   **A.** 내장 `Omit`은 두 번째 인자 제약이 `K extends keyof any`로 열려 있어 존재하지 않는 오타 키를 적어도 에러 없이 원래 속성이 그대로 남으므로, `K extends keyof T` 제약을 건 `StrictOmit`을 정의해 써야 필드명 변경 시 즉시 컴파일 에러로 잡을 수 있습니다.

---

## 구획 8. 타입 레벨 변환과 재귀 메타프로그래밍 (`7.9 → 9.0`)

---

<a id="mapped-types-modifiers-and-key-remapping"></a>
### `7.9` 매핑된 타입의 수식어 제어(`+/-`)와 `as` 키 리매핑

구획 7(`7.6`)에서 살펴본 `Pick<T, K>`는 기존 객체 타입에서 원하는 키만 골라낼 뿐, 각 속성이 원래 가지고 있던 `readonly`나 선택적(`?`) 수식어, 그리고 키 이름 자체는 그대로 복제합니다. 그러나 실무에서 도메인 엔티티로부터 수정용 폼 상태(Mutable), 필수 설정 객체(Required), 혹은 이벤트 핸들러 맵(`onNameChange`)을 파생할 때는 **속성 수식어를 동적으로 뒤집거나 키 이름을 변환하고 값 타입에 따라 키를 걸러내는 연산**이 필요합니다.

매핑된 타입(Mapped Types)은 `[K in keyof T]`로 객체의 키 집합을 순회하면서 두 가지 축의 변형 도구를 제공합니다.

* **수식어 가감(`+/-readonly`, `+/-?`):** 수식어 앞에 `+`(기본값, 생략 가능)를 붙이면 속성에 불변성이나 선택성을 부여하고, `-`를 붙이면 기존 수식어를 강제로 벗겨냅니다. 표준 라이브러리의 `Required<T>`는 `[P in keyof T]-?: T[P]`로 모든 `?`를 제거하며, 읽기 전용 상태를 해제하는 `Mutable<T>`는 `-readonly [P in keyof T]: T[P]`로 구현됩니다.
* **`as` 절을 이용한 키 리매핑과 필터링(TS 4.1+):** `[K in keyof T as NewKey]` 구문을 쓰면 순회 중인 키 이름을 즉석에서 다른 문자열 리터럴(예: Getter 메서드명 `` `get${Capitalize<string & K>}` ``)로 변환할 수 있습니다. 특히 `as` 절의 평가 결과가 공집합 **`never`가 되면 해당 키는 최종 객체 타입에서 아예 삭제**되므로, `Exclude`를 별도로 조합하지 않고도 값의 타입 조건에 따라 특정 속성만 남기는 `PickByType` 유틸리티를 직관적으로 작성할 수 있습니다.

이 강력한 리매핑을 프로덕션에 적용할 때는 두 가지 컴파일러 제약을 반드시 방어해야 합니다. 첫째, JavaScript 객체 키의 전체 집합인 `keyof T`에는 문자열뿐 아니라 숫자와 심볼(`string | number | symbol`)이 모두 포함됩니다. 따라서 키 이름을 템플릿 리터럴이나 `Capitalize`에 넘길 때 **`string & K`로 교차 필터링**하지 않으면 `symbol` 키가 유입될 수 있다는 컴파일 에러가 발생합니다. 둘째, 대규모 모노레포에서 매핑된 타입과 키 리매핑을 여러 겹 중첩하면 IDE 자동완성 응답이 느려지고 타입 인스턴스화 깊이 한계 초과(`TS2589`) 에러를 유발할 수 있으므로 변환 단계를 얕게 유지해야 합니다.

```ts
// 1. '-' 수식어로 불변성과 선택적 속성을 모두 해제하는 유틸리티
export type ConcreteMutable<T> = {
  -readonly [P in keyof T]-?: T[P];
};

// 2. 'as' 리매핑에서 never를 반환해 원하는 값 타입(U)을 가진 키만 필터링
export type PickByType<T, U> = {
  [P in keyof T as T[P] extends U ? P : never]: T[P];
};

// 3. string & K 교차 제약으로 symbol 키 에러를 방어하며 Getter 인터페이스 파생
export type Getters<T> = {
  [K in keyof T as `get${Capitalize<string & K>}`]: () => T[K];
};

interface UserDraft {
  readonly id: number;
  name?: string;
  role: string;
  [ internalSym: symbol ]: boolean;
}

type StringFields = PickByType<Required<UserDraft>, string>; // { name: string; role: string }
type UserGetters = Getters<StringFields>; // { getName: () => string; getRole: () => string }
void (null as unknown as StringFields);
void (null as unknown as UserGetters);
```

---

<a id="distributive-conditional-types-and-never"></a>
### `8.2` 분배적 조건부 타입(Distributive Conditional Types)과 `[T] extends [never]` 차단

`7.9`의 `PickByType`에서 등장한 삼항 연산자 형태의 **조건부 타입(`T extends U ? X : Y`)**은 타입 레벨의 `if / else` 분기문입니다. 그런데 이 조건부 타입에 단일 타입이 아닌 합집합 유니온(`string | number`)이나 공집합(`never`)을 넘기면 일반 프로그래밍 언어의 조건문과는 전혀 다른 집합 분배 법칙이 발동합니다.

발동 조건은 명확합니다. `extends` 좌변에 놓인 `T`가 배열이나 튜플, 객체로 감싸이지 않은 **순수한 네이키드(Naked) 타입 매개변수**이고 여기에 유니온 타입이 전달되면, 컴파일러는 유니온 전체를 한 번에 비교하지 않고 **각 멤버를 하나씩 조건식에 대입해 개별 평가한 뒤 그 결과들을 다시 유니온으로 합칩니다**. 예를 들어 `ToArray<T> = T extends any ? T[] : never`에 `string | number`를 전달하면 `(string[]) | (number[])`로 쪼개져 평가됩니다. 표준 라이브러리의 차집합 `Exclude<T, U>`와 교집합 추출 `Extract<T, U>`가 유니온에서 특정 멤버만 골라 지울 수 있는 핵심 원리가 바로 이 분배성입니다.

문제는 유니온을 쪼개지 않고 단일 타입으로 취급해야 할 때, 특히 **입력이 `never`인지 판별하는 메타 유틸리티(`IsNever<T>`)**를 작성할 때 터집니다. 구획 6(`5.1`)에서 `never`는 원소가 0개인 **빈 유니온(공집합)**이라고 정의했습니다. 네이키드 조건부 타입 `type BrokenIsNever<T> = T extends never ? true : false`에 `never`를 넘기면, 분배할 원소가 아예 없기 때문에 컴파일러는 조건부 분기(`true`/`false`)를 **단 한 번도 실행하지 않고 즉시 빈 유니온 `never`를 반환**해 버립니다!

이 조용한 증발 버그를 막고 분배성을 끄는 표준 패턴이 **대괄호 튜플 래핑(`[T] extends [U]`)**입니다. 좌변의 `T`를 `[T]`로 한 겹 감싸는 순간 더 이상 네이키드 타입 매개변수가 아니게 되어 분배가 즉시 차단되고, 유니온 전체나 `never` 공집합 자체를 우변과 단 한 번에 통째로 비교합니다. `IsNever<T>`나 `IsUnion<T>` 같은 조건부 유틸리티에서 이 대괄호 래핑을 누락하면 `never`가 유입되는 순간 상위 조건부 타입 전체가 `never`로 소멸하는 치명적인 타입 버그로 이어집니다.

```ts
// 1. 네이키드 타입 매개변수 T -> 유니온 멤버별로 각각 분배되어 평가됨
type ToArrayDist<T> = T extends unknown ? T[] : never;
type SplitArr = ToArrayDist<string | number>; // string[] | number[]

// 2. 튜플 래핑 [T] -> 분배를 차단하고 유니온 전체를 단일 타입으로 평가함
type ToArrayNonDist<T> = [T] extends [unknown] ? T[] : never;
type MergedArr = ToArrayNonDist<string | number>; // (string | number)[]

// 3. never 판별 시 네이키드 조건부 함정과 튜플 래핑 해법
type BrokenIsNever<T> = T extends never ? true : false;
type BugResult = BrokenIsNever<never>; // ❌ true가 아니라 never가 반환됨 (빈 유니온 분배 스킵)

export type IsNever<T> = [T] extends [never] ? true : false;
type SafeResult = IsNever<never>;      // ✅ true 정상 반환
void (null as unknown as SplitArr | MergedArr | BugResult | SafeResult);
```

---

<a id="infer-pattern-matching-and-awaited"></a>
### `8.5` `infer` 패턴 매칭을 이용한 타입 추출과 재귀적 `Awaited`

조건부 타입이 단순한 참/거짓 필터링을 넘어 외부 라이브러리의 함수 반환값이나 중첩된 비동기 컨테이너 안쪽의 알맹이 타입을 밖으로 꺼내려면 구조 분해에 해당하는 패턴 매칭 도구가 필요합니다. 이 역할을 수행하는 키워드가 조건부 타입의 `extends` 절 내부에서만 선언할 수 있는 **`infer` 타입 변수**입니다.

`infer R`은 컴파일러에게 **"피연산자 타입이 이 구조 패턴과 일치한다면, 그 자리에 놓인 미지의 타입을 포착해 `R`이라는 이름으로 `true` 분기에서 쓰게 해달라"**고 요청하는 선언적 캡처 장치입니다. Next.js Server Action의 응답 타입이나 외부 SDK 함수의 인자 튜플을 별도 export 없이 역추출할 때 쓰이는 3대 표준 유틸리티가 모두 이 원리로 동작합니다.

* **`ReturnType<T>`:** `T extends (...args: any[]) => infer R ? R : any` 패턴으로 함수의 반환 위치 타입 `R`을 포착합니다.
* **`Parameters<T>`:** `T extends (...args: infer P) => any ? P : never` 패턴으로 매개변수 목록 전체를 튜플 타입 `P`로 추출합니다.
* **`Awaited<T>`:** 런타임의 `await`는 프로미스가 여러 겹 중첩(`Promise<Promise<User>>`)되어 있거나 `.then` 메서드를 가진 커스텀 `PromiseLike`(예: ORM 쿼리 빌더)여도 끝까지 값을 풀어냅니다. 이를 정적으로 모사하기 위해 `T extends PromiseLike<infer U> ? MyAwaited<U> : T`처럼 `infer` 추출과 **자기 자신 재귀 호출**을 결합하여 더 이상 언래핑할 프로미스가 없을 때까지 껍질을 벗겨냅니다.

실무와 고급 인터뷰에서 `infer`를 다룰 때 반드시 짚어야 할 두 가지 한계와 변성 규칙이 있습니다. 첫째, 구획 9에서 다룰 **오버로드된 함수**에 `ReturnType`이나 `Parameters`를 적용하면 모든 시그니처의 합집합이 아니라 **가장 마지막에 선언된 오버로드 시그니처 하나만 추출**되며, 제네릭 함수에는 타입 매개변수가 자신의 제약(constraint, 없으면 `unknown`)으로 치환된 결과가 추론됩니다(예: `<T extends string>(x: T) => T`의 `ReturnType`은 `string`). 둘째, 동일한 `infer U` 변수를 여러 위치에 동시에 적어 포착할 때 구획 7(`7.3`)의 변성 법칙이 그대로 개입합니다. `infer U`가 두 함수의 반환값 같은 **공변 위치**에 놓이면 유니온(`A | B`)으로 추론되지만, 함수 매개변수 같은 **반공변 위치**에 놓이면 두 조건을 모두 만족해야 하므로 **교차 타입(`A & B`)**으로 추론됩니다(`UnionToIntersection` 고급 유틸리티의 작동 원리이기도 합니다).

```ts
// 1. 함수 반환 타입 및 매개변수 튜플 추출
export type MyReturnType<T extends (...args: any[]) => any> =
  T extends (...args: any[]) => infer R ? R : never;

export type MyParameters<T extends (...args: any[]) => any> =
  T extends (...args: infer P) => any ? P : never;

// 2. 중첩 Promise 및 thenable 객체를 끝까지 벗겨내는 재귀 Awaited
export type MyAwaited<T> = T extends PromiseLike<infer U> ? MyAwaited<U> : T;

async function loadOrderDetail(orderId: string, includeItems: boolean) {
  return { orderId, includeItems, total: 42000 };
}

type LoaderArgs = MyParameters<typeof loadOrderDetail>;          // [orderId: string, includeItems: boolean]
type ResolvedOrder = MyAwaited<MyReturnType<typeof loadOrderDetail>>; // { orderId: string; includeItems: boolean; total: number }

// 3. 반공변(매개변수) 위치에 동일 infer 변수 배치 시 교차 타입(A & B)으로 포착됨
type ParamIntersection<T> = T extends {
  a: (x: infer U) => void;
  b: (x: infer U) => void;
}
  ? U
  : never;

type Combined = ParamIntersection<{
  a: (x: { id: string }) => void;
  b: (x: { createdAt: Date }) => void;
}>; // { id: string } & { createdAt: Date }
void (null as unknown as LoaderArgs | ResolvedOrder | Combined);
```

---

<a id="recursive-deep-readonly-base-cases"></a>
### `8.8` 재귀적 `DeepReadonly<T>` 구현과 함수·내장 객체 기저 조건 분기

구획 7(`6.8`)에서 내장 `Readonly<T>`는 최상위 1단계 속성만 잠그는 얕은 불변성에 그친다고 확인했습니다. 이제 `7.9`의 매핑된 타입과 `8.2`의 조건부 분기, `8.5`의 재귀 호출을 결합하면 중첩 상태 트리 전체를 얼려버리는 **`DeepReadonly<T>`**를 직접 설계할 수 있습니다.

이때 초심자들이 가장 흔히 작성하는 오답 코드는 `T extends object ? { readonly [K in keyof T]: DeepReadonly<T[K]> } : T`입니다. 언뜻 충분해 보이지만, 이 타입을 React 컴포넌트 Props나 스토어 객체에 씌우는 순간 내부에 포함된 모든 콜백 함수(`onSave: () => void`)가 호출 불가능한 먹통 타입으로 망가집니다!

원인은 구획 1(`0.0`)에서 정립한 JavaScript 런타임의 근본 규칙, 즉 **JavaScript에서 함수 역시 일급 객체(`Function extends object`가 참)**라는 사실에 있습니다. 함수 타입이 `T extends object` 분기를 타고 매핑된 타입 `{ readonly [K in keyof T]: ... }`으로 들어가는 순간, 객체의 일반 프로퍼티만 복사될 뿐 함수의 핵심인 **호출 시그니처(`(...args) => R`)가 완전히 증발해 빈 객체 `{}` 형태로 뭉개지기 때문**입니다.

따라서 재귀 타입 변환기를 작성할 때는 매핑 루프에 진입하기 전에 반드시 재귀를 멈추고 원본 타입을 그대로 반환하는 **기저 조건(Base Case)**을 가장 먼저 배치해야 합니다. 원시 타입(`Primitive`)과 함수(`(...args: any[]) => any`)는 필수 기저 조건이며, 객체 속성에 유니온 타입(`{ data: Profile | null }`)이 들어오더라도 `8.2`에서 확인한 조건부 타입의 분배성 덕분에 `null`은 기저 조건에서 즉시 반환되고 `Profile` 멤버에만 재귀적으로 `readonly`가 전파됩니다.

실무 프로덕션 환경에서는 원시값과 함수 외에도 **`Date`, `RegExp`, `Map`, `Set`, `Error` 같은 내장(Built-in) 인스턴스 타입들을 기저 조건에 명시적으로 포함**해야 합니다. `Date`나 `Map`에 억지로 프로퍼티 매핑을 씌우면 내부 메서드 시그니처나 `this` 호환성이 깨질 수 있으며, 자기 자신을 가리키는 순환 참조 클래스나 수십 단계의 거대 JSON 스키마에 끝없는 재귀를 걸면 컴파일러가 재귀 깊이 한계에 도달해 빌드가 실패할 수 있기 때문입니다.

```ts
type Primitive = string | number | boolean | bigint | symbol | undefined | null;
type BuiltinPassThrough = Primitive | ((...args: any[]) => any) | Date | RegExp;

// 함수와 원시값·내장 객체를 기저 조건에서 먼저 통과시켜 호출 시그니처 증발을 방지
export type DeepReadonly<T> = T extends BuiltinPassThrough
  ? T
  : T extends readonly (infer R)[]
    ? readonly DeepReadonly<R>[]
    : {
        readonly [K in keyof T]: DeepReadonly<T[K]>;
      };

interface EditorState {
  document: {
    title: string;
    tags: string[];
    updatedAt: Date;
  };
  onSave: (draftId: string) => Promise<void>;
}

type FrozenState = DeepReadonly<EditorState>;
// 결과:
// - document.title 및 중첩 배열 tags까지 모두 readonly 적용
// - updatedAt(Date) 및 onSave 함수의 호출 시그니처는 손실 없이 보존!
void (null as unknown as FrozenState);
```

---

<a id="template-literal-types-and-recursion"></a>
### `9.0` 템플릿 리터럴 타입과 `infer` 재귀 파싱, 그리고 조합 폭발 한계

객체와 함수 구조에 적용했던 조건부 재귀와 `infer` 패턴 매칭을 **문자열 리터럴 타입**의 세계로 그대로 확장하면, 런타임 정규표현식이나 파서 코드 한 줄 없이 문자열 포맷을 해부하는 컴파일 타임 파서가 만들어집니다.

백틱을 사용하는 **Template Literal Types(`` `${Prefix}${T}` ``)**는 두 가지 강력한 연산을 수행합니다.

1. **곱집합(Cross Product) 자동 확장:** 템플릿 슬롯 안에 유니온 타입을 대입하면 가능한 모든 문자열 조합으로 자동 전개됩니다. 예를 들어 `` `${'top' | 'bottom'}-${'left' | 'right'}` ``는 4개의 리터럴 유니온으로 즉시 펼쳐지며, 내장 문자열 조작 타입인 `Uppercase<S>`, `Lowercase<S>`, `Capitalize<S>`, `Uncapitalize<S>`와 자유롭게 결합됩니다.
2. **구분자 기반 `infer` 재귀 파싱:** 조건부 타입의 `extends` 절에 `` Path extends `${string}:${infer Param}/${infer Rest}` `` 형태로 패턴을 걸면, 컴파일러가 구분자(`':'`, `'/'`)를 기준으로 앞쪽 파라미터 이름(`Param`)과 남은 꼬리 문자열(`Rest`)을 정확히 쪼개어 포착합니다. 이를 재귀 호출로 이어 붙이면 Next.js나 NestJS/Express 스타일의 동적 라우트 문자열 `'/orgs/:orgId/posts/:postId'` 하나만 넘겨도 `{ orgId: string; postId: string }` 형태의 파라미터 객체를 자동 유도해 URL 경로와 핸들러 인자 사이의 오타 불일치를 차단합니다.

하지만 이 기법에는 대규모 프론트엔드·백엔드 모노레포의 빌드 성능을 마비시키는 **조합 폭발(Combinatorial Explosion) 한계**가 존재합니다. 만약 디자인 시스템 유틸리티 클래스나 다국어 이벤트 키를 만든다며 50개짜리 유니온 세 개를 `` `${Union50}-${Union50}-${Union50}` ``처럼 연속 결합하면, 생성되는 리터럴 멤버 수가 50³(= 125,000)개로 기하급수적으로 불어납니다.

TypeScript 컴파일러는 메모리 고갈을 막기 위해 단일 유니온이 표현할 수 있는 멤버 수 상한을 **약 10만 개**로 제한하고 있습니다. 이 임계치를 넘는 순간 `Expression produces a union type that is too complex to represent` 컴파일 에러와 함께 빌드가 중단되며, 상한 직전인 수만 개 수준만 되어도 개발자의 IDE 자동완성(Language Server)이 수 초씩 얼어붙습니다. 따라서 조합 경우의 수가 크거나 무한한 도메인 식별자 문자열에는 모든 경우의 수를 리터럴 유니온으로 전개하지 말고, 와일드카드 패턴 템플릿(`` `usr_${string}` ``)이나 다음 구획에서 다룰 **Branded Types**로 타입 체커의 연산 복잡도를 통제해야 합니다.

```ts
// 라우트 경로 문자열에서 ':param' 동적 세그먼트를 재귀 파싱해 파라미터 객체 타입으로 변환
export type ExtractRouteParams<Path extends string> =
  Path extends `${string}:${infer Param}/${infer Rest}`
    ? { [K in Param | keyof ExtractRouteParams<`/${Rest}`>]: string }
    : Path extends `${string}:${infer Param}`
      ? { [K in Param]: string }
      : Record<never, never>;

type PostRouteParams = ExtractRouteParams<'/orgs/:orgId/posts/:postId'>;
// 추론 결과: { orgId: string; postId: string }

export function buildPath<P extends string>(
  pattern: P,
  params: ExtractRouteParams<P>,
): string {
  return Object.entries(params).reduce(
    (url, [key, val]) => url.replace(`:${key}`, encodeURIComponent(String(val))),
    pattern as string,
  );
}

// ✅ 필수 파라미터(orgId, postId) 중 하나라도 빠지거나 오타가 나면 컴파일 에러 발생!
const url = buildPath('/orgs/:orgId/posts/:postId', {
  orgId: 'team-alpha',
  postId: '991',
});
void url;
```

---

### 구획 8 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **매핑 타입 & `as` 리매핑** | `[K in keyof T]` 순회 중 `+/-`로 `readonly`·`?` 가감, `as` 절로 키 변환 및 `never` 필터링 | `keyof T`의 `symbol` 키가 템플릿 리터럴과 충돌, 과도한 중첩 리매핑 시 `TS2589` 및 IDE 지연 | 문자열 키 변환 시 `string & K` 교차 필터링 적용, 변환 유틸리티 깊이 최소화 |
| **분배적 조건부 타입** | 네이키드 `T`에 유니온 전달 시 멤버별 개별 평가 후 합침 (`Exclude`/`Extract` 원리) | `IsNever<T>` 등에서 네이키드 `T` 사용 시 빈 유니온 `never`가 분기를 건너뛰고 `never` 반환 | 유니온 단일 비교 및 `never` 판별 시 반드시 `[T] extends [U]` 튜플 래핑으로 분배 차단 |
| **`infer` 타입 추출** | 조건부 `extends` 절 내 미정 위치 타입을 패턴 매칭 포착, 재귀 결합으로 중첩 `Awaited` 구현 | 오버로드 함수에 `ReturnType` 적용 시 마지막 시그니처만 추출, 반공변 위치 다중 `infer` 시 교차 타입 추론 | 오버로드 API 추출 시 주의, 공변(`\|`)과 반공변(`&`) 위치에 따른 `infer` 결합 방향 인지 |
| **재귀 `DeepReadonly`** | 중첩 객체 속성을 재귀 순회하며 `readonly` 부여 | `Function extends object` 특성 때문에 함수를 그대로 매핑하면 호출 시그니처가 증발해 `{}`가 됨 | 원시값·함수(`(...args: any[]) => any`)·내장 객체(`Date` 등)를 기저 조건으로 선제 반환 |
| **템플릿 리터럴 파싱** | 유니온 대입 시 곱집합 확장, `` `${infer H}/${infer T}` `` 재귀로 경로/이벤트 파라미터 정적 추출 | 대형 유니온 연속 결합 시 **약 10만 개 상한** 초과 컴파일 에러 및 IDE Language Server 멈춤 | 조합이 큰 도메인 문자열은 유니온 전개 대신 `` `prefix_${string}` `` 패턴이나 Branded Type 사용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `type IsNever<T> = T extends never ? true : false`에 `never`를 넣으면 왜 `true`가 아니라 `never`가 나오나요?**
>   **A.** 네이키드 타입 매개변수 조건부 타입은 유니온의 각 멤버에 대해 분배 실행되는데, `never`는 원소가 0개인 빈 유니온이라 조건식 자체가 한 번도 실행되지 않고 즉시 `never`를 반환하므로 반드시 `[T] extends [never]`로 감싸 분배를 막아야 합니다.
> * **Q. `DeepReadonly<T>`를 직접 구현할 때 `T extends object` 조건만으로 재귀 매핑을 돌리면 왜 객체 안의 메서드나 콜백이 깨지나요?**
>   **A.** JavaScript에서 함수도 `object`의 서브타입이므로 함수 타입에 `[K in keyof T]` 매핑을 적용하면 호출 시그니처가 소실된 빈 객체 형태가 되어 버리기 때문이며, 반드시 함수 시그니처를 기저 조건으로 먼저 걸러 그대로 반환해야 합니다.
> * **Q. 매핑된 타입에서 `as` 키 리매핑으로 Getter 이름을 만들 때 왜 `Capitalize<K>` 대신 `Capitalize<string & K>`를 써야 하나요?**
>   **A.** `keyof T`는 문자열뿐만 아니라 `number`와 `symbol`까지 포함한 유니온을 반환하므로, `string`과의 교차 타입(`string & K`)으로 문자열 키만 걸러주지 않으면 `symbol` 키 호환성 에러가 발생하기 때문입니다.
> * **Q. Template Literal Types를 디자인 토큰이나 이벤트 이름에 과도하게 결합할 때 발생할 수 있는 빌드 장애는 무엇인가요?**
>   **A.** 여러 유니온이 곱집합으로 전개되면서 조합 수가 약 10만 개 상한을 넘으면 컴파일러가 표현 복잡도 초과 에러로 빌드를 중단하고 IDE 자동완성 성능이 급락하므로, 큰 도메인에는 와일드카드 패턴 리터럴(`` `usr_${string}` ``) 등으로 제한해야 합니다.

---

## 구획 9. 도메인 명목 격리, 라이브러리 시그니처 심화, 정적 회귀 검증 (`9.1 → 10.0`)

---

<a id="nominal-branding-with-unique-symbol"></a>
### `9.1` 구조적 타이핑 너머의 명목적 격리: `unique symbol` 기반 Branded Types

구획 8(`9.0`) 말미에서 조합 경우의 수가 무한한 도메인 식별자(UUID, 주문번호, 금액 단위)를 템플릿 리터럴 유니온으로 전개하면 컴파일러 조합 폭발에 부딪힌다고 확인했습니다. 그렇다고 구획 6(`5.4`)의 구조적 타이핑 기본 규칙에 맡겨 `type UserId = string; type OrderId = string;`처럼 단순 별칭만 선언하면 더 치명적인 도메인 사고에 노출됩니다.

결제 환불 서비스 함수 `refundOrder(orderId: OrderId, actorId: UserId)`를 호출할 때 개발자가 실수로 인자 순서를 뒤바꿔 `refundOrder(userId, orderId)`를 넘기더라도, 두 타입 모두 런타임과 구조적 집합 관점에서 동일한 `string`이므로 컴파일러는 단 한 줄의 경고도 내지 않습니다. NestJS 트랜잭션 계층에서 엉뚱한 레코드를 조회하거나 Next.js 라우트 파라미터를 교차 전달하는 조용한 데이터 정합성 장애가 여기서 발생합니다.

런타임 클래스 래퍼 인스턴스(`new UserId('...')`)를 만들면 직렬화(`JSON.stringify`)와 메모리 오버헤드가 발생하므로, **런타임 값은 순수 원시 타입(`string`, `number`) 그대로 유지하면서 타입 체커에게만 서로 호환 불가능한 명목적 타이핑(Nominal Typing) 계약을 강제**해야 합니다. 이를 달성하는 표준 기법이 `unique symbol` 유령 속성(Phantom Property)을 교차 타입(`&`)으로 입히는 **Branded Types**입니다.

`declare const brandSymbol: unique symbol;`로 선언만 하고 실제 런타임 메모리는 전혀 차지하지 않는 고유 심볼 키를 만든 뒤, `type Brand<T, B> = T & { readonly [brandSymbol]: B }` 형태로 원시 타입과 교차시킵니다. 이렇게 정의된 `UserId`와 `OrderId`는 런타임에 일반 문자열과 100% 동일하게 비교·직렬화되지만, 정적 타입 집합에서는 서로 다른 심볼 태그 속성을 요구하므로 상호 대입과 일반 `string`의 무단 대입이 컴파일 에러로 즉시 차단됩니다.

실무 아키텍처에 Branded Types를 도입할 때는 두 가지 설계 수칙을 반드시 지켜야 합니다.

* **문자열 키 대신 `unique symbol` 사용:** 만약 `{ _brand: 'UserId' }`처럼 일반 문자열 프로퍼티로 브랜딩하면 외부 라이브러리와 태그 이름이 우연히 겹칠 때 격리가 뚫리거나 IDE 자동완성 목록에 실재하지 않는 가짜 속성(`_brand`)이 노출되어 개발자를 혼란스럽게 만듭니다.
* **단일 검증 생성자(Smart Constructor)로 단언 격리:** 브랜드 값을 최초로 발급하는 파서 함수 내부에서는 불가피하게 1회의 `raw as UserId` 단언이 필요합니다. 이 변환을 코드 곳곳에 흩뿌리지 말고 NestJS 커스텀 파이프나 API 어댑터 같은 **시스템 최외곽 진입점 함수 하나로 단일화하여, 정규식 포맷이나 양수 범위 검증을 통과했을 때만 브랜드 타입을 발급**하도록 봉인해야 합니다.

```ts
declare const brandSymbol: unique symbol;
export type Brand<T, B extends string> = T & { readonly [brandSymbol]: B };

export type UserId = Brand<string, 'UserId'>;
export type OrderId = Brand<string, 'OrderId'>;

// 시스템 경계(Pipe / Parser)에서만 검증 후 브랜드 발급을 허용하는 단일 진입점
export function parseUserId(raw: string): UserId {
  if (!raw.startsWith('usr_')) {
    throw new Error(`Invalid UserId format: ${raw}`);
  }
  return raw as UserId;
}

export function parseOrderId(raw: string): OrderId {
  if (!raw.startsWith('ord_')) {
    throw new Error(`Invalid OrderId format: ${raw}`);
  }
  return raw as OrderId;
}

function refundOrder(orderId: OrderId, actorId: UserId) {
  return { orderId, actorId };
}

const uid = parseUserId('usr_101');
const oid = parseOrderId('ord_999');

refundOrder(oid, uid); // ✅ 정상 통과
// refundOrder(uid, oid); // ❌ 컴파일 에러: 'UserId' 형식은 'OrderId' 매개변수에 할당 불가!
// refundOrder('ord_999', uid); // ❌ 컴파일 에러: 검증 함수를 거치지 않은 생(raw) 문자열 차단!
```

---

<a id="overloads-vs-conditional-return-types"></a>
### `9.3` [심화] 선택적 옵션 플래그 API 설계: 함수 오버로드 vs 조건부 반환 타입

사내 공통 유틸리티나 공개 SDK를 운영하다 보면 기존 함수에 선택적 불리언 플래그 옵션을 추가하면서 반환 타입의 정밀도를 바꿔야 하는 요구사항을 자주 만납니다. 예를 들어 단어 앞에 접두사를 붙여 항상 좁은 리터럴 `` `pre_${T}` ``를 반환하던 `withPrefix<T extends string>(word: T)` 함수에 `{ skipIfEmpty?: boolean }` 옵션을 신설해, 빈 문자열 처리가 켜지면 원본 `T`가 그대로 반환될 수 있게 확장하는 상황입니다.

이때 단일 함수 시그니처만으로 해결하려는 두 가지 시도는 모두 심각한 부작용을 낳습니다.

* **단일 합집합 반환(``T | `pre_${T}` ``)의 하위 호환성 파괴:** 반환 타입을 단순히 유니온으로 넓히면, 옵션을 전혀 쓰지 않던 기존 수백 군데 호출부의 반환 타입까지 일제히 넓어져 정확한 리터럴 타입을 기대하던 하위 소비 코드가 연쇄적으로 깨집니다.
* **제네릭 조건부 반환(`O extends { skipIfEmpty: true } ? ... : ...`)의 추론 후퇴:** 구획 8의 조건부 타입을 반환 위치에 직접 걸면 정적 리터럴 `{ skipIfEmpty: true }`를 넘길 때만 작동할 뿐, 호출자가 런타임 동적 불리언 변수(`const opts: PrefixOptions = { skipIfEmpty: isFlagOn }`)를 넘기는 순간 `boolean`이 `true`의 부분집합이 아니라는 이유로 엉뚱한 `false` 분기로 잘못 추론되거나 평가 지연(Deferred Evaluation)에 빠집니다. 게다가 함수 본문 내부에서도 모든 `return` 문마다 강제 타입 단언(`as`)을 발라야 컴파일이 통과합니다.

따라서 옵션 플래그의 정적/동적 전달 여부에 따라 반환 리터럴 정밀도와 하위 호환성을 동시에 지켜야 할 때는 **함수 오버로드(Function Overloads)**로 시그니처를 분리하는 것이 정답입니다. 첫 번째 오버로드에 `options?: { skipIfEmpty?: false }`를 배치해 옵션 생략 및 명시적 `false` 호출 시 기존의 좁은 `` `pre_${T}` `` 리터럴을 보존하고, 두 번째 오버로드에 일반 `options: PrefixOptions`를 두어 `true`나 동적 `boolean` 전달 시 안전하게 ``T | `pre_${T}` `` 유니온으로 확장합니다.

단, 오버로드 설계 시에는 두 가지 패키징·해석 규칙을 엄수해야 합니다. 첫째, 컴파일러는 오버로드 목록을 **위에서 아래 순서로 탐색해 가장 먼저 일치하는 첫 시그니처를 채택**하므로, 반드시 더 구체적인 시그니처(`{ skipIfEmpty?: false }`)를 넓은 일반 시그니처(`PrefixOptions`)보다 위에 적어야 합니다. 둘째, 모노레포 패키지나 npm 라이브러리를 번들링할 때 오버로드 시그니처가 참조하는 옵션 인터페이스(`PrefixOptions`)를 패키지 엔트리에서 함께 `export`하지 않으면 선언 파일 검증 도구(`attw`, TypeScript `isolatedDeclarations`)에서 비공개 심볼 노출 에러가 터지므로 공개 타입 재노출을 빠뜨리지 말아야 합니다.

```ts
// 패키지 외부 소비자와 선언 파일 검증기(isolatedDeclarations)를 위해 옵션 타입 필수 export
export interface PrefixOptions {
  skipIfEmpty?: boolean;
}

// 1순위(구체적): 옵션 생략 또는 명시적 false -> 기존 호출부의 좁은 템플릿 리터럴 보존
export function withPrefix<T extends string>(
  word: T,
  options?: { skipIfEmpty?: false },
): `pre_${T}`;

// 2순위(일반적): true 또는 런타임 동적 boolean -> 원본 리터럴과의 합집합으로 안전하게 확장
export function withPrefix<T extends string>(
  word: T,
  options: PrefixOptions,
): T | `pre_${T}`;

// 실제 런타임 구현 시그니처 (외부 호출자에게는 위 2개 오버로드만 노출됨)
export function withPrefix(word: string, options: PrefixOptions = {}): string {
  if (options.skipIfEmpty && word.length === 0) return word;
  return `pre_${word}`;
}

const exactTag = withPrefix('order'); // 추론 타입: "pre_order" (하위 호환 유지)
const dynamicTag = withPrefix('order', { skipIfEmpty: Math.random() > 0.5 }); // 추론 타입: "order" | "pre_order"
void exactTag;
void dynamicTag;
```

---

<a id="noinfer-non-distributive-excess-property"></a>
### `9.5` [심화] 내장 `NoInfer`의 비분배 특성과 신선한 리터럴 잉여 속성 충돌 해법

구획 7(`7.8`)에서 다중 인자 추론 오염을 차단하기 위해 TypeScript 5.4 내장 `NoInfer<T>`를 도입했고, 구획 6(`5.4`)에서 인라인 객체 리터럴의 잉여 속성 검사(Freshness)를 배웠으며, 구획 8(`8.2`)에서 조건부 타입의 유니온 분배 법칙을 확인했습니다. 프론트엔드 캐시 스토어(TanStack Query의 `setQueryData` 등)나 상태 관리 SDK를 직접 설계할 때, 이 세 가지 메커니즘이 한 지점에서 정면충돌하며 기이한 컴파일러 버그를 일으킵니다.

캐시 갱신 함수 `setCacheValue<T>(key: string, updater: NoInfer<T> | ((prev: NoInfer<T>) => NoInfer<T>))`에 호출자가 아직 데이터가 없을 수도 있음을 표현하기 위해 유니온 제네릭 `T = Payload | undefined`를 지정한 상황을 살펴봅시다. 놀랍게도 객체를 중간 변수에 담아 `setCacheValue<Payload | undefined>('k1', savedObj)`로 넘기면 통과하는데, **인라인 객체 리터럴 `setCacheValue<Payload | undefined>('k1', { status: 200, label: 'ok' })`를 직접 넘기면 `Type 'number' is not assignable to type 'undefined'`라는 역설적인 컴파일 에러**가 발생합니다!

원인은 TypeScript 타입 체커 내부의 `NoInfer` 처리 방식에 있습니다(**TS 5.4~5.x의 컴파일러 구현 기준 설명이며, 내부 함수명과 동작은 버전에 따라 달라질 수 있습니다**). 내장 `NoInfer<T>`는 `Payload | undefined` 같은 유니온이 들어왔을 때 각 멤버로 분배하지 않고, 유니온 전체를 통째로 감싼 단일 내부 타입인 **`SubstitutionType(baseType = Payload | undefined)`** 하나를 생성합니다. 그 결과 바깥 매개변수 유니온의 비원시 후보 목록에 `undefined`가 분리되지 못한 채 덩어리로 남게 되고, 인라인 객체 리터럴이 들어와 잉여 속성 검사기(`hasExcessProperties` 계열 로직)가 프로퍼티 타입을 조회할 때 내부의 `undefined` 멤버에 걸려 폴백으로 `undefinedType`을 반환해 버리는 것입니다.

그렇다고 TS 5.4 이전의 고전 튜플 트릭(`[T][T extends any ? 0 : never]`)으로 되돌아가면, 이번에는 아직 확정되지 않은 제네릭 인덱스드 액세스 타입(`EntityMap[K]`)을 대입할 때 호환성이 깨지는 또 다른 퇴행이 발생합니다.

이 컴파일러 내부 충돌을 우회하는 해법은 구획 8(`8.2`)의 네이키드 분배 조건부 타입을 한 겹 입힌 **`type DistributiveNoInfer<T> = T extends any ? NoInfer<T> : never`** 래퍼입니다. 네이키드 `T`가 먼저 유니온을 개별 멤버로 쪼갠 뒤 각각에 `NoInfer`를 씌우므로, `Payload | undefined`가 `NoInfer<Payload> | undefined`로 깔끔하게 평탄화됩니다 (`NoInfer<undefined>`는 원시값이므로 그대로 `undefined`로 평가됨). 이를 통해 **역방향 추론 차단, 인라인 객체 리터럴의 오타 검출(Freshness), 미확정 제네릭 호환성** 세 마리 토끼를 모두 지킬 수 있습니다.

```ts
// 내장 NoInfer를 유니온 멤버별로 분배하여 undefined/null 원시 멤버를 바깥 유니온으로 평탄화
export type DistributiveNoInfer<T> = T extends any ? NoInfer<T> : never;

export type CacheUpdater<T> =
  | DistributiveNoInfer<T>
  | ((prev: DistributiveNoInfer<T>) => DistributiveNoInfer<T>);

interface Payload {
  status: number;
  label: string;
}

export function setCacheValue<T>(key: string, updater: CacheUpdater<T>): void {
  void key;
  void updater;
}

// 1. 유니온 제네릭(Payload | undefined) + 신선한 인라인 객체 리터럴 대입 정상 통과!
setCacheValue<Payload | undefined>('cache:user', { status: 200, label: 'ok' });

// 2. 선언되지 않은 오타 프로퍼티(extra)는 여전히 Freshness 잉여 속성 검사기가 정확히 차단!
// setCacheValue<Payload | undefined>('cache:user', { status: 200, label: 'ok', extra: true }); // Error!
```

---

<a id="double-contravariant-sql-scope-safety"></a>
### `9.8` [심화] 이중 반공변 제네릭을 활용한 어휘적 스코프 강제: SQL `JOIN` vs `LATERAL JOIN`

Part 1의 어휘적 스코프(Lexical Scope) 개념과 Part 2의 함수 반공변성(`7.3`), 공집합 `never`(`6.3`), 템플릿 리터럴(`9.0`)을 모두 하나로 결합하면, 외부 도메인 언어(SQL, GraphQL, 사내 DSL)의 문법적 스코프 규칙까지 TypeScript 컴파일 타임에 완벽히 이식할 수 있습니다. 타입 안전 SQL 쿼리 빌더(Kysely 등)가 일반 `JOIN`과 `LATERAL JOIN`의 테이블 참조 범위를 통제하는 아키텍처가 그 정점입니다.

표준 SQL 명세에서 일반 서브쿼리 조인인 `FROM users JOIN (SELECT * FROM orders WHERE orders.user_id = users.id)`는 구문 스코프 위반입니다. 서브쿼리 내부는 같은 `FROM` 절의 왼쪽에 먼저 선언된 선행 테이블 별칭(`users`)을 볼 수 없으며, 오직 `JOIN LATERAL (...)` 키워드를 명시했을 때만 선행 테이블 컬럼을 참조하는 상관 서브쿼리(Correlated Subquery)가 허용됩니다. 만약 쿼리 빌더 타입이 이 차이를 구분하지 못하면 개발자가 일반 `innerJoin` 안에 선행 테이블 참조 코드를 작성해도 빌드를 무사히 통과해, 프로덕션 DB에서 쿼리가 실제 실행되는 순간에야 `missing FROM-clause entry for table` 런타임 장애가 터집니다.

잘못된 스코프 참조를 IDE 작성 단계에서 정적으로 거부하는 핵심 기법이 **콜백 매개변수가 중첩된 이중 반공변 제네릭(`TableExpression<DB, ScopeTB>`)** 설계입니다.

쿼리 빌더가 서브쿼리를 표현하기 위해 빌더 헬퍼 `eb`를 주입하는 콜백 함수 `(eb: ExpressionBuilder<DB, ScopeTB>) => unknown`을 인자로 받는다고 해봅시다. 여기서 `ScopeTB`는 콜백 매개변수 `eb.ref(...)`가 참조를 허용할 테이블 이름 집합(반공변 콜백 위치 안의 입력 스코프 제약)으로 작동합니다.

* **일반 `innerJoin` 시그니처:** 매개변수를 `TableExpression<DB, never>`로 선언해 허용 스코프 `ScopeTB` 자리에 공집합 **`never`**를 꽂아 넣습니다. 콜백 내부에서 선행 테이블(`'users.id'`)을 참조하려 시도하는 즉시 허용 가능한 키 집합이 비어 있으므로 컴파일 에러가 발생합니다.
* **`innerJoinLateral` 시그니처:** 매개변수에 현재까지 누적된 선행 테이블 유니온 `TB`를 그대로 열어준 `TableExpression<DB, TB>`를 선언합니다. 이제 `LATERAL` 조인 블록 안에서만 선행 테이블 컬럼 자동완성과 타입 검사가 정밀하게 활성화됩니다.

이중 반공변 제네릭 구조는 타입 불일치 시 출력되는 컴파일러 에러 메시지가 다소 길어지는 트레이드오프가 있지만, 배포 전까지는 발견하기 힘든 런타임 SQL 스코핑 오류를 정적 타입만으로 차단한다는 점에서 엔터프라이즈 인프라 설계의 강력한 무기가 됩니다.

```ts
// ScopeTB에 허용된 테이블 별칭만 'table.column' 템플릿 리터럴로 참조 가능하게 제한
export interface ExpressionBuilder<DB, ScopeTB extends keyof DB> {
  ref<K extends ScopeTB>(
    col: `${string & K}.${string & keyof DB[K]}`,
  ): unknown;
}

// 콜백 매개변수(반공변 위치)를 통해 서브쿼리 내부의 어휘적 스코프(ScopeTB)를 주입
export type TableExpression<DB, ScopeTB extends keyof DB> = (
  eb: ExpressionBuilder<DB, ScopeTB>,
) => unknown;

export interface SelectQueryBuilder<DB, TB extends keyof DB> {
  // 1. 일반 JOIN: 선행 테이블 스코프를 공집합 never로 비워 외부 참조를 차단
  innerJoin<NewTB extends keyof DB>(
    table: NewTB,
    subquery: TableExpression<DB, never>,
  ): SelectQueryBuilder<DB, TB | NewTB>;

  // 2. LATERAL JOIN: 누적된 선행 테이블 집합 TB를 그대로 열어 상관 서브쿼리 참조 허용
  innerJoinLateral<NewTB extends keyof DB>(
    table: NewTB,
    subquery: TableExpression<DB, TB>,
  ): SelectQueryBuilder<DB, TB | NewTB>;
}

interface AppDatabase {
  users: { id: string; email: string };
  orders: { id: string; userId: string };
}

declare const dbFromUsers: SelectQueryBuilder<AppDatabase, 'users'>;

// ❌ 일반 JOIN 내부에서 선행 'users' 참조 시도 -> ScopeTB가 never이므로 즉시 컴파일 에러!
// dbFromUsers.innerJoin('orders', (eb) => eb.ref('users.id'));

// ✅ LATERAL JOIN 내부에서는 선행 'users.id' 자동완성 및 정적 검증 정상 통과!
dbFromUsers.innerJoinLateral('orders', (eb) => eb.ref('users.id'));
```

---

<a id="ts-expect-error-and-type-regression-tests"></a>
### `10.0` 정적 아키텍처의 마침표: `@ts-expect-error`와 `expectTypeOf` 타입 회귀 검증

구획 6(`5.1`)의 출발선에서 확인했듯, 우리가 지금까지 쌓아 올린 Branded Types, 함수 오버로드, `DistributiveNoInfer`, 반공변 스코프 제약은 모두 **컴파일이 끝나는 순간 런타임 코드에서 완전히 소거**됩니다. 이는 곧 구획 4(`4.5`)에서 작성했던 일반적인 런타임 테스트(`expect(result).toBe(...)`)만으로는 "누군가 리팩터링 도중 실수로 반환 타입을 `any`나 넓은 `string`으로 망가뜨리지 않았는지", "금지된 인자 조합이 여전히 컴파일 에러를 내는지"를 전혀 검증할 수 없음을 뜻합니다.

따라서 견고한 실무 코드베이스와 공통 라이브러리는 CI 파이프라인의 `tsc --noEmit` 단계에서 **제로 런타임 비용의 컴파일 타임 타입 단언 테스트**를 함께 구동하여 정적 계약을 회귀 검증(Regression Test)합니다. 이때 반드시 한 쌍으로 결합해야 하는 두 가지 도구가 `@ts-expect-error` 지시어와 Vitest(또는 `expect-type`)의 `expectTypeOf`입니다.

1. **음성 테스트(`// @ts-expect-error`):** 바로 다음 줄의 잘못된 호출(예: `UserId` 자리에 `OrderId` 전달, 일반 `innerJoin`에서 외부 테이블 참조)에서 **반드시 컴파일 에러가 발생해야 함**을 단언합니다. 만약 누군가 제네릭 제약을 느슨하게 풀어 에러가 사라지면, 역으로 `@ts-expect-error` 자체가 `Unused '@ts-expect-error' directive` 컴파일 에러를 일으켜 방어막 붕괴를 즉시 알립니다 (`@ts-ignore`는 에러가 사라져도 침묵하므로 테스트 용도로는 절대 쓰지 않습니다).
2. **양성 정밀도 테스트(`expectTypeOf`):** 정상 호출 결과의 정적 추론 타입이 `any`나 넓은 상위 타입으로 퇴행하지 않고 기대한 정확한 리터럴·제네릭 타입(`toEqualTypeOf<U>()`)과 일치하는지 런타임 실행 비용 없이 컴파일러 수준에서 대조합니다.

여기서 놓치기 쉬운 실무 함정이 하나 있습니다. `@ts-expect-error`는 다음 줄 코드의 **어느 부분에서든 아무 타입 에러나 하나만 발생하면 무조건 통과**합니다. 예를 들어 두 번째 인자의 타입 차단을 검증하려 했는데 첫 번째 인자에 함수명 오타를 내어 에러가 난 경우에도 테스트가 거짓 통과(False Positive)해 버립니다. 따라서 먼저 유효한 호출 변수들을 분리 선언하고 `expectTypeOf`로 정확한 양성 반환 타입을 확정한 뒤, 딱 하나의 위반 인자만 바꾼 최소 표현식에 `@ts-expect-error`를 붙여야 오탐 없는 완벽한 타입 회귀 안전망이 완성됩니다.

```ts
import { expectTypeOf, test } from 'vitest';
import { parseOrderId, parseUserId } from './branded';
import { withPrefix } from './overloads';

test('컴파일 타임 도메인 격리 및 오버로드 추론 회귀 검증 (Zero Runtime Cost)', () => {
  // 1. 양성 검증: 오버로드 기본 호출이 string으로 넓혀지지 않고 정확한 리터럴을 유지하는지 단언
  const tag = withPrefix('item');
  expectTypeOf(tag).toEqualTypeOf<'pre_item'>();

  const dynamicTag = withPrefix('item', { skipIfEmpty: Boolean(Date.now()) });
  expectTypeOf(dynamicTag).toEqualTypeOf<'item' | 'pre_item'>();

  // 2. 음성 검증: 선행 변수를 먼저 확정해 오타 오탐을 배제한 뒤 금지된 호출만 정밀 타격
  const uid = parseUserId('usr_1');
  const oid = parseOrderId('ord_1');
  const checkUserOnly = (id: typeof uid) => id;

  checkUserOnly(uid);
  // @ts-expect-error OrderId는 UserId 매개변수에 절대 할당될 수 없어야 함 (제약 해제 시 빌드 실패!)
  checkUserOnly(oid);
});
```

---

### 구획 9 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **Branded Types** | 원시 타입에 런타임 비용 없는 `unique symbol` 유령 속성을 교차(`&`)시켜 명목적 격리 구현 | 구조적 타이핑으로 인해 `UserId`와 `OrderId`(`string`) 인자 순서를 뒤바꿔도 컴파일 통과 | `unique symbol`로 태그 충돌·자동완성 오염을 막고 경계 파서 함수 1곳에서만 브랜드 발급 |
| **오버로드 vs 조건부 반환** | 선택적 플래그 유무에 따른 반환 타입 분기를 구체적 → 일반적 오버로드 순서로 선언 | 조건부 반환 타입 사용 시 동적 `boolean` 옵션 전달에서 추론 실패 및 본문 강제 단언 유발 | `{ flag?: false }` 시그니처를 최상단에 배치하고 참조 옵션 인터페이스를 엔트리에서 함께 `export` |
| **`DistributiveNoInfer`** | `T extends any ? NoInfer<T> : never`로 유니온 각 멤버에 `NoInfer`를 개별 분배 적용 | 내장 `NoInfer<Data \| undefined>` 단독 사용 시 단일 `SubstitutionType` 래핑으로 인라인 리터럴 대입 에러 발생 | 유니온 상태를 받는 제네릭 스토어·캐시 업데이터 API에는 분배 래퍼 `DistributiveNoInfer` 적용 |
| **이중 반공변 스코프 통제** | 콜백 매개변수 내 허용 키 제네릭(`ScopeTB`)을 `never`와 누적 `TB`로 분리해 외부 참조 제어 | 일반 SQL `JOIN` 서브쿼리에서 선행 테이블을 잘못 참조해 프로덕션 DB 런타임 에러 발생 | 비허용 스코프 API에는 `TableExpression<DB, never>`를, 허용 API(`LATERAL`)에만 `TB` 주입 |
| **정적 타입 회귀 테스트** | `tsc --noEmit` 단계에서 `@ts-expect-error`와 `expectTypeOf`로 소거 전 타입 계약 검증 | 리팩터링 중 반환 타입이 `any`/상위 타입으로 퇴행, `@ts-expect-error` 줄의 엉뚱한 오타로 거짓 통과 | 양성 추론은 `expectTypeOf`로 고정하고 음성 테스트는 유효 인자 분리 후 최소 표현식에만 부착 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Branded Type을 구현할 때 `{ _brand: 'UserId' }` 같은 문자열 프로퍼티 대신 `unique symbol`을 쓰는 이유는 무엇인가요?**
>   **A.** 문자열 프로퍼티 키는 서로 다른 도메인·라이브러리 간에 이름이 우연히 겹치면 명목적 격리가 깨지고 IDE 자동완성에 실재하지 않는 가짜 속성이 노출되지만, `unique symbol`은 고유성이 보장되고 일반 속성 자동완성을 오염시키지 않기 때문입니다.
> * **Q. 옵션 객체의 불리언 플래그에 따라 반환 타입이 달라지는 라이브러리 함수를 짤 때 왜 조건부 반환 타입보다 함수 오버로드가 유리한가요?**
>   **A.** 제네릭 조건부 반환 타입은 런타임 동적 `boolean` 변수를 넘겼을 때 평가가 지연되거나 잘못된 분기로 추론되고 구현부마다 단언이 필요하지만, 구체적 시그니처(`false`/생략)부터 일반 시그니처(`boolean`) 순으로 오버로드하면 기존 호출부의 좁은 리터럴 보존과 동적 옵션 호환성을 모두 지킬 수 있기 때문입니다.
> * **Q. TypeScript 5.4 내장 `NoInfer<T>`를 `Data | undefined` 같은 유니온 제네릭 상태 업데이트 함수에 그대로 쓰면 왜 인라인 객체 리터럴 대입만 깨지나요?**
>   **A.** 내장 `NoInfer`는 유니온을 분배하지 않고 통째로 단일 `SubstitutionType`으로 감싸기 때문에 신선한 객체 리터럴의 잉여 속성 검사기가 내부 `undefined` 멤버에 걸려 타입 조회에 실패하며, `T extends any ? NoInfer<T> : never`로 분배 평탄화해야 해결됩니다.
> * **Q. 타입 안전 유틸리티를 테스트할 때 `@ts-expect-error`만 단독으로 쓰면 어떤 함정이 생기나요?**
>   **A.** `@ts-expect-error`는 다음 줄에서 의도한 제약 에러가 아닌 단순 함수명 오타 등 어떤 종류의 컴파일 에러가 나도 통과하는 오탐 위험이 있으므로, 사전 변수를 분리하고 `expectTypeOf` 양성 반환 타입 단언과 반드시 함께 사용해야 합니다.

---

## 부록 A. 이벤트 루프 출력 순서 퀴즈 (Node.js 20+ 기준, 인터뷰 직전 스캔용)

각 문제를 먼저 풀어 본 뒤 답을 확인하십시오. 아래 출력은 Node.js에서 실제 실행해 확인한 결과입니다. 브라우저에서는 `process.nextTick`·`setImmediate`가 없습니다.

**Q1. 동기 / nextTick / Promise / Timer**

```js
setTimeout(() => console.log('timeout'), 0);
Promise.resolve().then(() => console.log('promise'));
process.nextTick(() => console.log('tick'));
console.log('sync');
```

> 답: `sync → tick → promise → timeout` (nextTick 큐 → Promise 마이크로태스크 → 매크로태스크). 참고: CommonJS 메인 모듈 최상위에서는 위 순서이며, `setTimeout 0`과 `setImmediate`의 상대 순서는 메인 모듈에서는 비결정적입니다.

**Q2. `await`와 `.then()` 체인의 인터리빙**

```js
async function a() { console.log('a1'); await b(); console.log('a2'); }
async function b() { console.log('b'); }
a();
new Promise((r) => { console.log('p'); r(); })
  .then(() => console.log('then1'))
  .then(() => console.log('then2'));
console.log('end');
```

> 답: `a1 → b → p → end → a2 → then1 → then2`. `Promise` 실행자와 `async` 함수 본문은 첫 `await` 전까지 동기 실행되고, 먼저 등록된 마이크로태스크(`a2`)가 먼저 실행됩니다.

**Q3. 두 체인의 교차**

```js
Promise.resolve().then(() => console.log('A')).then(() => console.log('B'));
Promise.resolve().then(() => console.log('C')).then(() => console.log('D'));
```

> 답: `A → C → B → D`. 체인은 한 틱에 하나씩만 전진하므로 번갈아 실행됩니다.

**Q4. `async` 함수가 Promise를 `return`할 때의 추가 틱**

```js
async function f() { return Promise.resolve('x'); }
f().then(() => console.log('f'));
Promise.resolve().then(() => console.log('1'))
  .then(() => console.log('2'))
  .then(() => console.log('3'))
  .then(() => console.log('4'));
```

> 답: `1 → 2 → f → 3 → 4`. `return promise`는 thenable 풀기 과정에서 마이크로태스크 2틱이 추가됩니다(`return await`나 `return 'x'`면 더 빨리 끝남).

**Q5. `var` vs `let` 루프 캡처**

```js
for (var i = 0; i < 3; i++) setTimeout(() => console.log('var', i), 0);
for (let j = 0; j < 3; j++) setTimeout(() => console.log('let', j), 0);
```

> 답: `var 3, var 3, var 3, let 0, let 1, let 2`. `let`은 반복마다 새 렉시컬 환경(0.6, 1.2절).

**Q6. I/O 콜백 안의 `setTimeout` vs `setImmediate`**

```js
fs.readFile(__filename, () => {
  setTimeout(() => console.log('timeout'), 0);
  setImmediate(() => console.log('immediate'));
});
```

> 답: 항상 `immediate → timeout`. I/O 콜백은 poll 단계에서 실행되고 바로 다음이 check(`setImmediate`) 단계이기 때문입니다.

**Q7. 에러 전파와 `catch` / `finally`**

```js
Promise.reject(new Error('e')).catch(() => console.log('caught')).then(() => console.log('after'));
Promise.resolve().then(() => { throw 1; })
  .then(() => console.log('skipped'))
  .catch((v) => console.log('c', v))
  .finally(() => console.log('fin'));
```

> 답: `caught → after → c 1 → fin`. `catch`가 정상 반환하면 이후 체인은 이행 상태로 복구되고, 던져진 값은 다음 `catch`까지 `then`을 건너뜁니다.
