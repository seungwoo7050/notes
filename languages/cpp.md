# Modern C++ (C++17/20) 인터뷰·실무 가이드북

이 문서는 고성능 서버, 스토리지·네트워크 엔진, 네이티브 런타임 모듈을 다루는 엔지니어의 기술 인터뷰, 코드 리뷰, 수명·동시성 장애 대응을 위한 **선형 가이드북**입니다. 출발선은 **"[`languages/c.md`](./c.md)를 읽은 개발자"**이며, 값 범주·RAII·스마트 포인터 수명 통제(구획 1~3) → 객체 레이아웃·다형성·템플릿 메타프로그래밍(구획 4~5) → STL 무효화 불변식·비소유 뷰·C++20 동시성(구획 6~7) 순으로 앞 절이 뒤 절의 선행 개념이 됩니다.

## 이 문서의 사용법

- **적용 언어 배정 근거:** RAII 결정론적 소멸, 이동 시맨틱, 템플릿/Concepts 제로 코스트 추상화와 `std::jthread`/`std::atomic_ref` 동시성 모델을 정확히 표현하기 위해 **Modern C++ (C++17/20)**를 적용합니다.
- **선행 문서와의 경계 (`0%` 중복 원칙):**
  - 포인터 산술, 구조체 패딩, Strict Aliasing/UB, 힙 할당자 청크 구조, 심볼·ABI 기초, POSIX FD·시그널 규율은 [`languages/c.md`](./c.md)에서 이미 다루었으므로 재서술하지 않고 `./c.md` 절 번호로만 연결합니다.
  - CPU 캐시 계층(`64B`)·거짓 공유(`MESI`), 페이지 테이블·TLB·`mmap`/`fsync`, Canary·NX·ASLR, 하드웨어 `CAS`·메모리 배리어(`acquire`/`release`/`seq_cst`), Futex·CondVar·데드락 4조건·커널 IPC 일반론은 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#latency-hierarchy-and-ilp) 구획 1~4(`0.0 → 6.4`) 및 [`05-security-and-sandboxing.md`](../cs/systems/05-security-and-sandboxing.md#memory-corruption-canary-nx-aslr)(`0.0`)를 참조로만 연결합니다.
- **심화 절:** 제목에 `[심화]`가 붙은 절(`2.9`, `5.9`)은 첫 독서에서 건너뛰어도 뒤 절을 읽는 데 지장이 없습니다.
- **표준 및 컴파일러 기준:** 설명과 예제는 `ISO C++20`(`-std=c++20`)을 기본으로 하며, C++17에서 확립된 핵심 변화(보장된 복사 생략, `string_view`, `scoped_lock`, `if constexpr`)가 C++20(`Concepts`, `span`, `jthread`, `stop_token`, `atomic_ref`, `latch`/`barrier`)으로 어떻게 완성되는지 함께 짚습니다.
- **읽는 법:** 시간이 없으면 각 구획 말미의 `10초 치트시트 & 면접 방어선`과 문서 끝 `부록 A`(수명·이동·무효화·동시성 판독 퀴즈 및 코드 리뷰 방어 체크리스트)부터 확인하십시오.

## 목차

- Part 1. 값 범주(Value Category), RAII 소유권 시맨틱, 스마트 포인터 수명 통제
  - 구획 1. 참조, `const`/`constexpr` 컴파일 타임 모델, Value Category (`0.0 → 1.3`)
    - [`0.0` [Bridge 0] C 포인터 너머의 타입 안전 별칭: 참조(Reference)의 불변식, 오버로딩 이름 맹글링과 `extern "C"` ABI 경계](#cpp-references-mangling-and-extern-c)
    - [`0.3` 초기화 문법의 진화와 함정: Most Vexing Parse, `{}` 중괄호 축소 변환 차단과 `std::initializer_list` 오버로드 납치, `auto`/`decltype` 추론 규칙](#brace-initialization-initializer-list-auto)
    - [`0.7` 비트 수준 vs 논리적(`mutable`) `const` 계약, 그리고 `constexpr` · `consteval` · `constinit`(정적 초기화 순서 참사 차단)](#mutable-const-constexpr-consteval-constinit)
    - [`1.0` C++17 Value Category 정밀 해부: `lvalue` · `prvalue` · `xvalue` 2축 분류와 보장된 복사 생략(Guaranteed Copy Elision / NRVO)](#value-categories-and-guaranteed-copy-elision)
    - [`1.3` 임시 객체 물질화(Temporary Materialization)와 수명 연장의 함정: 체이닝 메서드·범위 기반 `for`·람다 `[&]` 캡처 Dangling](#temporary-materialization-and-lifetime-dangling)
  - 구획 2. RAII 결정론적 소멸, 복사·이동 시맨틱(Rule of 0/5), 예외 안전성 3단계 보장 (`1.6 → 2.9`)
    - [`1.6` [Bridge 1] `goto cleanup`에서 결정론적 소멸로: 스택 되감기(Stack Unwinding)와 RAII 불변식](#stack-unwinding-and-raii-invariants)
    - [`1.9` 특수 멤버 함수 자동 생성 표와 Rule of 0 / Rule of 5: 사용자 정의 소멸자가 암시적 이동을 비활성화하는 이유](#special-member-functions-rule-of-0-5)
    - [`2.2` 우측값 참조(`T&&`)와 `std::move`의 실체: 캐스트로서의 `std::move`, Moved-from 객체의 유효-미지정 불변식, `std::scoped_lock` 이동 대입 규율](#rvalue-ref-std-move-and-moved-from-state)
    - [`2.6` 예외 안전성 3단계 보장(Basic · Strong · Nothrow)과 Copy-and-Swap, 그리고 이동 생성자 `noexcept` 누락 시 `std::vector` 복사 퇴보 메커니즘](#exception-safety-guarantees-and-noexcept-move)
    - [`2.9` [심화] 테이블 기반 제로 비용 예외(Itanium ABI)의 실패 경로 비용, 생성자 부분 실패 시 서브오브젝트 자동 해체, `std::optional` / 값 기반 에러 경계](#itanium-zero-cost-exceptions-and-expected-values)
  - 구획 3. 스마트 포인터 내부 구조, 제어 블록(Control Block), 재진입 UAF 방어 (`3.2 → 4.4`)
    - [`3.2` [Bridge 2] 배타적 소유권과 제로 오버헤드: `std::unique_ptr<T, Deleter>`의 EBO 레이아웃과 C 핸들(`FILE*`, POSIX FD) RAII 래핑](#unique-ptr-ebo-and-c-handle-raii)
    - [`3.6` 공유 소유권 `std::shared_ptr`의 두 포인터와 Control Block 해부: 원자적 참조 카운팅 비용, `make_shared` 단일 할당의 이점과 `weak_ptr` 메모리 잔류 함정](#shared-ptr-control-block-make-shared-weak)
    - [`4.0` 순환 참조 누수 타파와 `std::weak_ptr::lock()` 승격 원자성: `expired()` TOCTOU 금지와 `enable_shared_from_this` 이중 제어 블록 크래시 차단](#weak-ptr-lock-and-enable-shared-from-this)
    - [`4.4` 실전 수명 재진입(Re-entrancy) 장애 해부: 이벤트 루프·세션 레지스트리 콜백 중 자기 삭제로 터지는 `Session*` Use-After-Free와 스냅샷/`shared_ptr` 방어](#reentrancy-callback-uaf-and-snapshot-defense)
- Part 2. 객체 메모리 레이아웃·다형성과 컴파일 타임 제네릭 아키텍처
  - 구획 4. 객체 메모리 레이아웃, 동적 다형성(`vtable`/`vptr`), 비가상 인터페이스와 정적 다형성 (`4.7 → 5.9`)
    - [`4.7` [Bridge 3] C 구조체 호환성 경계: Trivial · Standard-Layout 조건, `[[no_unique_address]]`, 파생 클래스 서브오브젝트 배치](#trivial-standard-layout-no-unique-address)
    - [`5.1` 동적 다형성의 물리적 비용: `vptr`·`vtable` 간접 점프, 생성자·소멸자 내 `virtual` 호출 정적 바인딩 이유, 가상 소멸자 필수 규칙](#vptr-vtable-dispatch-and-virtual-destructor)
    - [`5.5` 객체 슬라이싱(Object Slicing), 다중 상속 `this` 포인터 오프셋 조정(Thunk), 비가상 인터페이스(NVI) 패턴을 통한 불변식 강제](#object-slicing-multiple-inheritance-and-nvi)
    - [`5.9` [심화] `vtable` 없는 다형성 아키텍처: `std::variant` + `std::visit`, CRTP 정적 다형성, Type Erasure(`std::function` SBO 경계와 힙 할당 차단)](#variant-visit-crtp-and-type-erasure-sbo)
  - 구획 5. 템플릿 타입 추론, 완벽 전달(`std::forward`), SFINAE에서 C++20 `Concepts`까지 (`6.2 → 7.5`)
    - [`6.2` [Bridge 4] 템플릿 인스턴스화와 2단계 이름 탐색(Two-Phase Lookup): 코드 비대화(Code Bloat) 억제와 헤더 `inline` ODR 규율](#template-two-phase-lookup-and-odr)
    - [`6.5` 템플릿 타입 추론과 참조 붕괴(Reference Collapsing): 전달 참조(Forwarding Reference `T&&`) vs 우측값 참조 판별법](#forwarding-reference-and-reference-collapsing)
    - [`6.9` 완벽 전달(`std::forward<T>`)의 원리와 함정: 루프 내 다중 `forward` 금지, 완벽 전달 생성자의 복사 생성자 가로채기 방어](#std-forward-and-perfect-forwarding-traps)
    - [`7.2` 가변 인자 템플릿(Parameter Pack), C++17 Fold Expressions, `if constexpr` 컴파일 타임 분기 폐기](#variadic-templates-fold-and-if-constexpr)
    - [`7.5` 제약 조건의 진화: SFINAE(`enable_if` · `void_t`)의 한계와 C++20 `Concepts` · `requires` 절의 부분 순서화(Subsumption)](#sfinae-to-cpp20-concepts-subsumption)
- Part 3. STL 컨테이너 메모리 불변식, 비소유 뷰 수명 함정, Modern C++20 동시성
  - 구획 6. STL 컨테이너 내부 구조, 반복자·참조 무효화 불변식, `string_view`/`span` 수명 함정 (`7.8 → 8.9`)
    - [`7.8` [Bridge 5] STL 컨테이너 물리 구조 해부: `std::vector` 기하급수 확장·`std::string` SSO vs `std::deque` 청크 맵 vs 노드 컨테이너(`map`/`unordered_map`)](#stl-containers-vector-sso-deque-node-maps)
    - [`8.2` 프로덕션 크래시 1순위 — 반복자·포인터·참조 무효화 불변식 표: `vector` 재할당 참조 UAF, `unordered_map` 리해싱 시 반복자 무효화 vs 노드/포인터 안정성, 순회 중 안전 삭제(`erase_if`)](#iterator-and-reference-invalidation-invariants)
    - [`8.5` 인플레이스 생성과 무재할당 최적화: `push_back` vs `emplace_back`, `try_emplace` 중복 할당 차단, 스택 센티넬 무재할당 LRU 리스트 설계](#emplace-try-emplace-and-intrusive-lru)
    - [`8.9` 비소유 뷰(Non-owning View)의 양날의 검: `std::string_view`(임시 문자열 바인딩 Dangling · `NUL` 비종료 C API 전달 버그)와 `std::span<T>` 연속 메모리 슬라이싱](#string-view-nul-pitfalls-and-cpp20-span)
  - 구획 7. Modern C++20 동시성 수명 규율: RAII 락 가드, `jthread`/`stop_token`, `atomic_ref` (`9.2 → 10.0`)
    - [`9.2` [Bridge 6] C++ 메모리 모델의 Data Race UB와 RAII 잠금 설계: `lock_guard` · `unique_lock` · 다중 교착 회피 `scoped_lock`, 락 점유 중 외부 I/O·콜백 분리 원칙](#cpp-data-race-ub-and-raii-scoped-lock)
    - [`9.5` `std::thread` 미합류 `std::terminate()` 즉사 함정과 C++20 `std::jthread` RAII 자동 합류 · `std::stop_token` / `condition_variable_any` 협력적 취소](#jthread-auto-join-and-stop-token)
    - [`9.8` 비동기 결과·예외 파이프라인: `std::packaged_task`/`future`, 워커 스레드 예외 `std::exception_ptr` 포획·재전파, C++20 `std::latch` · `std::barrier`](#packaged-task-exception-ptr-latch-barrier)
    - [`10.0` `std::atomic<T>` Trivial 제약과 `alignas(64)` 통계 격리, 비원자 버퍼 위에 투사하는 C++20 `std::atomic_ref<T>` 정렬·수명 계약, `std::chrono::steady_clock` 단조 시계 강제](#atomic-alignas64-atomic-ref-and-steady-clock)
- 부록 A. C++ 수명·이동·무효화·동시성 판독 퀴즈 및 Modern C++ 코드 리뷰 체크리스트

---

# Part 1. 값 범주(Value Category), RAII 소유권 시맨틱, 스마트 포인터 수명 통제

## 구획 1. 참조, `const`/`constexpr` 컴파일 타임 모델, Value Category (`0.0 → 1.3`)

---

<a id="cpp-references-mangling-and-extern-c"></a>
### `0.0` [Bridge 0] C 포인터 너머의 타입 안전 별칭: 참조(Reference)의 불변식, 오버로딩 이름 맹글링과 `extern "C"` ABI 경계

C 포인터(`T*`)는 서로 직교하는 네 가지 역할—① `NULL` 허용 선택성, ② 다른 주소로의 재바인딩, ③ 배열 순회용 포인터 산술, ④ 소유권 이전 여부 모호성—을 단일 문법에 떠안은 도구였습니다([`languages/c.md`](./c.md) `1.8`절). `void process(Widget* w)` 시그니처만으로는 `w`가 널일 수 있는지, 배열 시작점인지, 피호출자가 `free(w)`를 호출해야 하는지 컴파일러가 전혀 검증하지 못합니다.

C++ 좌측값 참조(`T&`)는 이 모호성을 해체해 **"살아 있는 단일 객체에 대한 비소유·비널·재바인딩 불가 별칭(Alias)"** 계약만 타입 시스템으로 분리한 장치입니다.

1. **생성 시 초기화 필수:** 대상 없는 빈 참조(`int& r;`)는 문법적으로 금지되며 컴파일 타임에 차단됩니다.
2. **재바인딩 불가:** `int& r = a;` 이후 `r = b;`를 실행하면 참조가 `b`로 옮겨가지 않고 원본 `a`의 메모리에 `b`의 값을 덮어씁니다. 원소 재지정이 필요한 컨테이너에는 생 참조 대신 포인터 래퍼인 `std::reference_wrapper<T>`를 담아야 합니다.
3. **산술 차단 및 투명한 위임:** `&r`과 `sizeof(r)`은 원본 객체의 주소와 크기를 그대로 반환하며(구조체 패딩 규칙은 [`languages/c.md`](./c.md) `2.9`절 참조), 포인터 산술이 문법적으로 차단됩니다.

단, **"참조는 널이 아니다"라는 계약이 깨지는 역참조 경계**를 주의해야 합니다. 문법상 `T&`에 `nullptr`를 직접 바인딩할 수는 없으므로 최적화기(`-O2`)는 `if (&r == nullptr)` 같은 사후 방어 분기를 항상 거짓으로 보고 삭제합니다. 그러나 원시 포인터를 역참조해 참조를 만드는 경계(`Widget* p = find(); Widget& r = *p;`)에서 `p`가 널이었다면 **`*p` 평가 즉시 미정의 동작(UB)**이 터져 주소가 `0`인 오염된 참조가 하류로 전파됩니다. 따라서 포인터를 참조로 승격하기 직전에 반드시 널 검증을 마쳐야 합니다.

어셈블리와 호출 규약([`languages/c.md`](./c.md) `8.5`절) 수준에서 `T&`와 `T*`의 비용은 동일합니다. 인라인화되면 참조가 완전히 소거되고, 함수 경계를 넘을 때는 System V AMD64(`rdi`, `rsi`)나 AAPCS64(`x0`, `x1`) 레지스터로 64비트 주소 하나를 전달합니다. 즉 참조는 런타임 비용 `0`으로 비널·단일 객체 불변식을 강제하는 타입 계약입니다.

| 비교 축 | 포인터 (`T*`) | 좌측값 참조 (`T&`) | 기계어 · ABI 실체 |
| :--- | :--- | :--- | :--- |
| **초기화·널** | 미초기화 및 `nullptr` 허용 | 선언 시 유효 객체 바인딩 필수 | 동일하게 64비트 주소 레지스터 전달 (인라인 시 소거) |
| **재바인딩·산술** | 주소 재지정 및 `p + n` 허용 | 재바인딩 불가, 포인터 산술 금지 | 포인터→참조 변환 직전 `p != nullptr` 선검증 필수 |

또한 C++는 매개변수 타입·`const` 수식어·네임스페이스가 다른 동명 함수를 공존시키는 **함수 오버로딩**을 지원합니다. 링커는 여전히 심볼 문자열의 단순 일치로 주소를 결합하므로([`languages/c.md`](./c.md) `7.9`·`8.2`절), 컴파일러는 네임스페이스·클래스명·매개변수 타입 정보를 심볼명에 인코딩하는 **이름 맹글링(Name Mangling)**을 수행합니다. 예를 들어 Linux·macOS의 Clang/GCC가 따르는 Itanium C++ ABI에서 `net::send(const Packet&, int)`는 `_ZN3net4sendERK6Packeti`로 변환됩니다(일반 함수의 반환 타입은 제외되며, MSVC는 별도 규칙을 써 컴파일러 간 C++ ABI는 호환되지 않습니다).

따라서 C 라이브러리나 타 언어 FFI(`dlopen`/`dlsym`)와 맞물리는 경계에서는 **`extern "C"`**로 이름 맹글링을 끄고 C 심볼·호출 규약을 강제해야 합니다([`languages/c.md`](./c.md) `8.2`·`8.5`절). 이때 **`extern "C"` 경계 밖으로 C++ 예외가 탈출하면 즉시 UB 또는 `std::terminate()` 크래시**가 발생합니다. C 프레임에는 C++ 스택 되감기(Unwinding) 정보가 없기 때문이므로, 모든 `extern "C"` 진입점은 `noexcept`와 내부 `try-catch (...)` 장벽으로 예외를 정수 에러 코드로 변환해야 합니다.

```cpp
#include <cstdint>
#include <exception>
#include <new>
#include <stdexcept>

namespace codec {

struct Frame {
    std::uint32_t id;
    std::uint32_t payload_len;
};

// Itanium ABI 이름 맹글링 적용으로 오버로딩 공존
inline std::uint32_t inspect(const Frame& f) noexcept { return f.payload_len; }

inline std::uint32_t inspect(const Frame& f, std::uint32_t max_len) {
    if (f.payload_len > max_len) {
        throw std::length_error("frame too large");
    }
    return f.payload_len;
}

} // namespace codec

// FFI 경계: 맹글링 해제 + 널 검증 후 참조 승격 + 예외 탈출 차단
extern "C" int codec_inspect_frame(const codec::Frame* raw_frame,
                                   std::uint32_t max_len,
                                   std::uint32_t* out_len) noexcept {
    if (raw_frame == nullptr || out_len == nullptr) {
        return -1; // *raw_frame 평가 전 널 검증 필수
    }
    try {
        const codec::Frame& safe_ref = *raw_frame;
        *out_len = codec::inspect(safe_ref, max_len);
        return 0;
    } catch (const std::bad_alloc&) {
        return -2;
    } catch (const std::exception&) {
        return -3;
    } catch (...) {
        return -99;
    }
}
```

---

<a id="brace-initialization-initializer-list-auto"></a>
### `0.3` 초기화 문법의 진화와 함정: Most Vexing Parse, `{}` 중괄호 축소 변환 차단과 `std::initializer_list` 오버로드 납치, `auto`/`decltype` 추론 규칙

C++ 파서는 **"함수 선언으로 해석될 수 있는 구문은 무조건 선언으로 파싱한다"**는 C 유산 규칙을 따르며, 이로 인해 객체 생성식이 함수 선언으로 둔갑하는 현상을 **Most Vexing Parse**라 부릅니다. 기본 생성자를 의도한 `Widget w();`는 인자 없는 함수 선언이 되고, 임시 객체를 넘긴 `Worker w(Timer());` 역시 안쪽 `Timer()`가 함수 포인터 매개변수(`Timer (*)()`)로 해석되어 함수 선언이 됩니다. C++11 중괄호 초기화(`{}`)는 함수 선언 문법과 겹치지 않으므로 `Widget w{};`, `Worker w{Timer{}};`로 이 모호성을 원천 해결합니다.

중괄호 초기화의 또 다른 핵심 이점은 **축소 변환(Narrowing Conversion) 차단**입니다. `int x = 3.14;`나 `std::uint8_t b(port);`는 값 절단을 묵인하지만, `int x{3.14};`처럼 정보 손실 가능성이 있는 `{}` 초기화는 즉시 **컴파일 에러**로 거부됩니다.

그러나 모든 생성자에 무분별하게 `{}`를 쓰면 **`std::initializer_list` 오버로드 납치** 함정에 빠집니다. 클래스가 `std::initializer_list<U>` 생성자를 하나라도 가지면, `{}` 사용 시 축소 변환만 없는 한 다른 일반 생성자를 제치고 **`std::initializer_list` 생성자가 최우선 매칭**됩니다.

- **`std::vector<int>(5, 10)` (소괄호):** `10`이 5개 들어간 길이 `5`짜리 벡터 `[10, 10, 10, 10, 10]`을 생성합니다.
- **`std::vector<int>{5, 10}` (중괄호):** `initializer_list`가 납치해 원소 `5`, `10` 두 개뿐인 길이 `2`짜리 벡터 `[5, 10]`가 됩니다(`std::make_unique`가 내부에서 `()`를 쓰는 이유이기도 합니다). 따라서 원소 나열 시에만 `{}`를 쓰고, 크기·개수 지정 생성자는 명시적으로 `()`를 호출해야 합니다.

초기화와 함께 쓰이는 타입 추론 키워드 `auto`와 `decltype`도 규칙 차이를 정확히 구분해야 합니다.

| 추론 구문 | 추론 규칙 (`int x = 10; const int& cref = x;` 기준) | 결과 타입 | 실무 주의점 |
| :--- | :--- | :--- | :--- |
| **`auto v = cref;`** | **참조(`&`)와 최상위 `const` 모두 제거** | `int` | 대형 객체 깊은 복사 방지를 위해 읽기 대여 시 `const auto&` 명시 |
| **`decltype(x)`** | **괄호 없는 식별자/멤버:** 엔티티의 **선언 타입 그대로** 유지 | `int` (`cref`면 `const int&`) | 선언된 참조·`const` 한정자를 손실 없이 보존 |
| **`decltype((x))`** | **이중 괄호 표현식:** 표현식의 **값 범주(`lvalue`)를 반영** | **`int&`** | `(x)`는 좌측값 표현식이므로 참조 타입 `T&`로 추론됨! |
| **`decltype(auto)`** | 초기화·반환 표현식에 `decltype` 규칙 그대로 적용 | 표현식 의존 | 지역 변수 반환 시 `return (local);`로 괄호를 치면 `T&` Dangling UB 발생 |

특히 `decltype(auto)` 함수에서 지역 변수 `res`를 `return (res);`처럼 괄호로 감싸면 `decltype((res))`가 적용되어 소멸할 스택 변수의 `T&`를 반환하므로 치명적인 Use-After-Free가 터집니다.

```cpp
#include <cstddef>
#include <type_traits>
#include <vector>

struct Timer {};
struct Worker { explicit Worker(Timer) {} };

template <typename Container>
decltype(auto) element_at(Container& c, std::size_t idx) {
    return c[idx]; // vector<int>면 int&, vector<bool>이면 프록시 값 그대로 전달
    // 주의: 지역 변수 r을 `return (r);`로 반환하면 T&가 추론되어 즉시 Dangling UB!
}

void verify_init_and_deduction() {
    Worker w{Timer{}};                  // Most Vexing Parse 차단
    int port{8080};                     // int bad{3.14}; 는 축소 변환 컴파일 에러
    std::vector<int> five_tens(5, 10);  // size == 5
    std::vector<int> two_elems{5, 10};  // size == 2 (initializer_list 오버로드 납치)

    const std::vector<int>& cref = five_tens;
    auto copied = cref;                 // std::vector<int> (복사 발생)
    const auto& borrowed = cref;        // const std::vector<int>& (복사 없음)

    static_assert(std::is_same_v<decltype(copied), std::vector<int>>);
    static_assert(std::is_same_v<decltype(borrowed), const std::vector<int>&>);
    static_assert(std::is_same_v<decltype(port), int>);     // 선언 타입 int
    static_assert(std::is_same_v<decltype((port)), int&>);  // lvalue 표현식 -> int&!
    element_at(five_tens, 0) = 42;
}
```

---

<a id="mutable-const-constexpr-consteval-constinit"></a>
### `0.7` 비트 수준 vs 논리적(`mutable`) `const` 계약, 그리고 `constexpr` · `consteval` · `constinit`(정적 초기화 순서 참사 차단)

멤버 함수 끝의 `const`는 암묵적 `this` 포인터 타입을 `Class* const`에서 **`const Class* const`**로 바꾸어 멤버 수정을 컴파일 타임에 막습니다. 이때 컴파일러가 검사하는 기준은 객체 내 비트가 변하지 않는 **비트 수준 불변성(Bitwise `const`)**이지만, 도메인 설계가 요구하는 진짜 의미는 외부 관측 상태가 불변인 **논리적 불변성(Logical `const`)**입니다.

예를 들어 `const` 조회 메서드 안에서 최초 1회 계산 결과를 저장하는 **지연 캐시**나 동기화용 **내부 뮤텍스**는 외부 관측 값을 바꾸지 않지만 내부 비트는 변경해야 하므로 **`mutable`** 지정자로 수정을 허용합니다. 여기서 핵심은 **C++ 표준 라이브러리가 `const` 메서드를 "다중 스레드 동시 읽기 안전(Thread-safe Read)" 계약으로 간주**한다는 점입니다. 동기화 없이 `mutable` 캐시를 갱신하면 여러 스레드가 `const T&`를 동시에 읽을 때 즉시 데이터 경쟁(Data Race) UB가 터지므로, `mutable` 캐시는 반드시 **`mutable std::mutex`**(또는 `std::atomic`)와 짝지어 보호해야 합니다.

한편 컴파일 타임 평가·초기화 3총사(`constexpr` · `consteval` · `constinit`)는 역할이 엄격히 구분됩니다.

| 지정자 | 적용 대상 | 컴파일 타임 강제 범위 | 런타임 값 변경 | 핵심 실무 용도 |
| :--- | :--- | :--- | :--- | :--- |
| **`constexpr`** | 변수 · 함수 | **변수:** 강제 / **함수:** 상수 문맥 시 컴파일 타임, 런타임 호출도 겸용 | 변수는 **불변(`const` 암시)** | 상수 정의, 컴파일·런타임 겸용 순수 함수 |
| **`consteval`** | 함수 (C++20) | **모든 호출을 100% 컴파일 타임 상수 평가로 강제** (런타임 인자 에러) | 해당 없음 (즉시 함수) | 포맷 문자열·포트 범위·리터럴의 컴파일 타임 검증 |
| **`constinit`** | 정적 · `thread_local` 변수 (C++20) | **초기화만 100% 컴파일 타임 정적 초기화로 강제** | **가변 허용 (`const` 아님!)** | 가변 전역 객체의 **Static Initialization Order Fiasco 차단** |

특히 C++20 **`constinit`**은 서로 다른 번역 단위(`.cpp`)의 전역 객체 간 동적 초기화 순서가 미지정이라 미초기화 메모리를 읽고 부팅 즉시 죽는 **정적 초기화 순서 참사(Static Initialization Order Fiasco, SIOF)**를 해결합니다. `constexpr` 변수는 객체를 `const`로 잠가 런타임 변이가 불가능하지만, `constinit`은 객체를 가변으로 열어 두면서도 `main()` 이전 동적 초기화가 아닌 **컴파일 타임 정적 초기화(`.data`/`.bss` 직접 기록)**를 강제해 순서 의존성을 원천 제거합니다(`std::mutex`도 `constexpr` 기본 생성자를 가지므로 `constinit std::mutex`로 안전하게 선언할 수 있습니다).

```cpp
#include <cstdint>
#include <mutex>
#include <optional>
#include <string>
#include <string_view>

// consteval: 런타임 변수를 넣으면 즉시 컴파일 에러를 내는 즉시 함수
consteval std::uint16_t privileged_port(int p) {
    if (p <= 0 || p >= 1024) {
        throw "invalid privileged port";
    }
    return static_cast<std::uint16_t>(p);
}

// constexpr: 컴파일 타임 상수 평가와 런타임 호출 양쪽 모두 지원
constexpr std::uint32_t fnv1a_32(std::string_view sv) noexcept {
    std::uint32_t h = 2166136261u;
    for (unsigned char c : sv) {
        h = (h ^ static_cast<std::uint32_t>(c)) * 16777619u;
    }
    return h;
}

// constinit: 정적 초기화를 강제해 SIOF를 막으면서도 런타임 변경 허용
constinit std::uint64_t g_active_sessions = 0;
constinit std::mutex g_session_mtx{};

class RouteEntry {
public:
    explicit RouteEntry(std::string path) : path_(std::move(path)) {}

    std::uint32_t path_hash() const {
        std::scoped_lock lk(mtx_); // const 메서드의 다중 스레드 읽기 안전 계약 준수
        if (!cached_hash_) {
            cached_hash_ = fnv1a_32(path_);
        }
        return *cached_hash_;
    }

private:
    std::string path_;
    mutable std::mutex mtx_;
    mutable std::optional<std::uint32_t> cached_hash_;
};

void demo_const_contracts() {
    constexpr auto kSsh = privileged_port(22);
    static_assert(kSsh == 22 && fnv1a_32("/health") != 0);
    {
        std::scoped_lock lk(g_session_mtx);
        ++g_active_sessions;
    }
    const RouteEntry entry{"/v1/orders"};
    (void)entry.path_hash();
}
```

---

<a id="value-categories-and-guaranteed-copy-elision"></a>
### `1.0` C++17 Value Category 정밀 해부: `lvalue` · `prvalue` · `xvalue` 2축 분류와 보장된 복사 생략(Guaranteed Copy Elision / NRVO)

"등호 왼쪽/오른쪽"이라는 구식 구분 대신, C++17 표준은 모든 표현식을 **정체성 유무(Has Identity → `glvalue`)**와 **자원 이동 허용 여부(Can be Moved from → `rvalue`)**라는 2축 모델로 분류합니다.

| 말단 값 범주 | 정체성 (`glvalue`) | 이동 허용 (`rvalue`) | 대표 표현식 예시 | 핵심 의미론 |
| :--- | :---: | :---: | :--- | :--- |
| **`lvalue`** | **O** | **X** | 변수명 `x`, `*p`, `T&` 반환식, 문자열 리터럴 `"hi"`, **이름 붙은 `T&&` 매개변수 `w`** | 스코프 내내 식별되는 영속 객체 (함부로 자원을 훔치면 안 됨) |
| **`xvalue`** | **O** | **O** | **`std::move(x)`**(`T&&` 반환 호출), 우측값 멤버 접근 `make().buf` | 주소와 실체가 있으나 수명 만료·이동이 허락된 **만료값(eXpiring)** |
| **`prvalue`** | **X** | **O** | 리터럴 `42`, 산술식 `a + b`, 람다, **값(`T`) 반환 호출 `make()`**, `T{}` | C++17부터 임시 객체가 아닌 **대상 메모리를 초기화하는 순수 계산식** |

상위 묶음으로 `glvalue = lvalue ∪ xvalue`, `rvalue = prvalue ∪ xvalue`가 성립합니다. 특히 `void sink(Widget&& w)` 내부에서 표현식 `w`는 선언 타입만 `Widget&&`일 뿐 이름과 주소(`&w`)를 가진 **`lvalue`**이므로, 하위 함수로 이동을 이어 가려면 반드시 `std::move(w)`로 다시 `xvalue` 변환을 거쳐야 합니다.

C++17에서 `prvalue`가 '초기화 계산식'으로 재정의되면서 **보장된 복사 생략(Guaranteed Copy Elision / URVO)**이 완성되었습니다. `Pinned srv = make_pinned();`에서 `make_pinned()`가 `return Pinned{80};`(`prvalue`)를 반환하면, 호출자가 넘긴 목적지 슬롯 주소([`languages/c.md`](./c.md) `8.5`절 `sret`)에 곧바로 제자리 생성됩니다. 중간 임시 객체 자체가 없으므로 **복사·이동 생성자가 모두 `= delete`된 타입(내부에 `std::mutex`·`std::atomic`을 직접 품은 객체)**도 값 반환이 합법적으로 컴파일됩니다.

반면 함수 내 **이름 붙은 지역 변수(`lvalue`)**를 반환하는 **NRVO(Named RVO)**는 여전히 선택적 최적화이므로 이동/복사 생성자가 정의되어 있어야 합니다(불발 시에도 표준이 자동으로 암묵적 이동을 수행합니다). 이때 지역 변수에 **`return std::move(local);`을 쓰는 것은 치명적인 비관적 이동(Pessimizing Move) 안티패턴**입니다. 반환식이 식별자에서 `xvalue` 함수 호출식으로 바뀌어 비용 `0`인 NRVO 자격이 박탈되고 강제로 이동 생성자가 실행되므로, 지역 객체 반환은 항상 `return local;`로 적어야 합니다.

```cpp
#include <atomic>
#include <mutex>
#include <string>
#include <string_view>
#include <type_traits>
#include <utility>

struct PinnedChannel {
    std::mutex mtx{};
    std::atomic<int> seq{0};
    explicit PinnedChannel(int s) : seq(s) {}
    PinnedChannel(const PinnedChannel&) = delete;
    PinnedChannel(PinnedChannel&&) = delete;
};

// URVO: prvalue 반환이므로 복사·이동이 모두 삭제된 객체도 제자리 생성 성공!
PinnedChannel open_channel(int start) {
    return PinnedChannel{start};
}

// NRVO: std::move 없이 순수 지역 변수 이름만 반환해야 NRVO가 유지됨
std::string make_tag(std::string_view svc) {
    std::string out{"["};
    out.append(svc);
    out.push_back(']');
    return out; // 주의: return std::move(out); 작성 시 NRVO 파괴!
}

void verify_categories(std::string&& rref_param) {
    static_assert(std::is_lvalue_reference_v<decltype(("abc"))>);           // lvalue
    static_assert(std::is_lvalue_reference_v<decltype((rref_param))>);      // 이름 있는 && == lvalue!
    static_assert(std::is_rvalue_reference_v<decltype((std::move(rref_param)))>); // xvalue
    static_assert(!std::is_reference_v<decltype((make_tag("gw")))>);        // prvalue

    PinnedChannel ch = open_channel(1);
    (void)ch.seq.load();
}
```

---

<a id="temporary-materialization-and-lifetime-dangling"></a>
### `1.3` 임시 객체 물질화(Temporary Materialization)와 수명 연장의 함정: 체이닝 메서드·범위 기반 `for`·람다 `[&]` 캡처 Dangling

계산식이던 `prvalue`가 참조(`const T&`, `T&&`)에 바인딩되거나 멤버 접근(`make().field`)처럼 실제 주소(`glvalue`)가 필요한 연산을 만나는 순간, 스택에 익명 공간이 할당되어 `xvalue` 임시 객체로 실체화되는 과정을 **임시 객체 물질화(Temporary Materialization)**라 합니다.

임시 객체는 원래 전체 표현식 끝(`;`)에서 즉시 파괴되지만, `const T& r = make_obj();`처럼 새로 물질화된 임시 객체를 지역 참조에 **직접 바인딩**하면 참조 `r`의 스코프 끝까지 수명이 연장됩니다. 그러나 중간에 함수 호출이나 뷰 변환이 한 단계라도 끼면 연장이 조용히 실패해 프로덕션에서 **즉시 Use-After-Free를 일으키는 3대 함정**이 됩니다.

1. **함정 ① 메서드·빌더 체이닝(`const auto& s = get_user().name();`):** `get_user()` 임시 객체는 `.name()` 호출 인자로만 쓰였고, `.name()`이 반환한 내부 멤버 `const std::string&`(`lvalue`)에는 수명 연장이 전파되지 않습니다. 결국 `;`에서 임시 `User`가 파괴되어 `s`는 즉시 **Dangling Reference**가 됩니다(`std::string_view sv = make_str();` 역시 동일). 임시 객체(`&&`) 호출 시 참조 대신 값으로 이동 반환하도록 게터에 **참조 한정자(`&` / `&&`)**를 분리해 방어해야 합니다.
2. **함정 ② 범위 기반 `for` 중첩 임시 객체(`for (auto& x : get_pkt().items())`):** C++20까지의 범위 `for`는 최종 반환 참조만 붙잡으므로, 루프 진입 전 `;`에서 바깥 `get_pkt()` 임시 객체가 먼저 소멸해 해제된 벡터를 순회합니다. **C++20 초기화문 `for (auto pkt = get_pkt(); auto& x : pkt.items())`**으로 소유 객체 수명을 고정해야 합니다.
3. **함정 ③ 탈출 클로저·비동기 작업의 `[&]`(및 암묵적 `this`) 캡처:** 스레드 풀·콜백이나 반환 함수로 현재 스택 프레임을 벗어나는 람다에 `[&]`를 쓰면 지역 변수 소멸 즉시 스택 UAF가 터집니다(멤버 함수 내 `[=]` 역시 객체 복사본이 아닌 원시 `this` 포인터만 캡처하므로 인스턴스 소멸 시 UAF 발생). 비동기·반환 람다는 **값·이동 초기화 캡처(`[buf = std::move(buf)]`)**와 **객체 스냅샷 캡처(`[*this]`)**로 격리해야 합니다.

```cpp
#include <functional>
#include <string>
#include <utility>
#include <vector>

class Packet {
public:
    Packet(std::string tag, std::vector<int> items)
        : tag_(std::move(tag)), items_(std::move(items)) {}

    const std::string& tag() const & noexcept { return tag_; }
    std::string tag() && noexcept { return std::move(tag_); } // 임시 객체 체이닝 시 값 이동 반환!

    const std::vector<int>& items() const & noexcept { return items_; }
    std::vector<int> items() && noexcept { return std::move(items_); }

private:
    std::string tag_;
    std::vector<int> items_;
};

Packet fetch_packet() { return Packet{"feed", {10, 20, 30}}; }

class Session {
public:
    explicit Session(int id) : id_(id) {}

    std::function<int()> make_async_task(std::vector<int> buf) const {
        return [*this, data = std::move(buf)]() { // [&] 및 암묵적 this 대신 독립 소유 캡처
            int acc = id_;
            for (int v : data) { acc += v; }
            return acc;
        };
    }

private:
    int id_;
};

int safe_lifetimes() {
    auto tag_val = fetch_packet().tag(); // && 오버로드 덕분에 Dangling 없이 std::string 수령
    int sum = static_cast<int>(tag_val.size());

    for (auto pkt = fetch_packet(); int v : pkt.items()) { // C++20 초기화문으로 소유권 유지
        sum += v;
    }

    std::function<int()> task;
    {
        Session s{100};
        task = s.make_async_task({1, 2, 3});
    } // s가 소멸해도 [*this]와 이동 캡처로 안전
    return sum + task();
}
```

---

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **참조(`T&`)와 `extern "C"`** | `T&`는 재바인딩·산술 없는 비널 별칭(기계어는 주소 전달), `extern "C"`는 이름 맹글링 해제 | `*null_p`로 참조 초기화 시 즉시 UB, `extern "C"` 밖으로 C++ 예외 탈출 시 프로세스 종료 | 포인터→참조 변환 전 널 검증, `extern "C"` 진입점에 `noexcept` + 내부 `try-catch (...)` 필수 |
| **초기화(`{}`)와 `decltype`** | `{}`는 축소 변환·Most Vexing Parse 차단, `decltype((x))`는 `lvalue` 표현식에 `T&` 부여 | `std::vector<int>{5, 10}`의 `initializer_list` 납치, `decltype(auto)`에서 `return (local);` 시 `T&` Dangling | 크기·개수 생성자는 `()` 사용, `decltype(auto)` 반환문에 불필요한 소괄호 금지 |
| **논리적 `const`와 `constinit`** | `const` 메서드는 스레드 안전 읽기 계약, `constinit`은 가변 정적 변수의 컴파일 타임 초기화 강제 | 무잠금 `mutable` 캐시의 데이터 경쟁, 타 번역 단위 전역 객체 간 정적 초기화 순서 참사(SIOF) | `mutable` 상태에 `mutable std::mutex` 동반, 가변 전역·`thread_local` 상태에 `constinit` 적용 |
| **Value Category · RVO** | 정체성(`glvalue`) × 이동성(`rvalue`) 2축 분류, `prvalue`는 대상 슬롯 직접 초기화 계산식 | `return std::move(local);` 작성으로 NRVO 자격 박탈 및 비관적 이동(Pessimizing Move) 유발 | 이동 불가 팩토리는 `return T{...};`(URVO), 지역 변수 반환은 순수 `return local;` 유지 |
| **임시 객체 수명 연장 한계** | 참조 직접 바인딩 시에만 스코프 연장, 함수 체이닝·뷰 변환 경계에서는 세미콜론 즉시 소멸 | `const auto& s = get_user().name();`, 중첩 범위 `for`, 비동기 람다 `[&]`/`this` 캡처로 즉시 UAF | 게터 `&`/`&&` 한정자 분리, C++20 `for (auto obj = ...; ...)`, 탈출 람다는 `[*this]`·이동 캡처 사용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. C++ 참조(`T&`)는 절대 널일 수 없으므로 하류 함수에서 `&r == nullptr`로 방어하면 안전하지 않나요?**
>   **A.** 널 포인터를 역참조(`*p`)해 참조를 초기화하는 순간 즉시 UB가 터지고 컴파일러 최적화기가 하류의 `&r == nullptr` 분기마저 항상 거짓으로 삭제하므로, 반드시 포인터를 역참조하기 직전 경계에서 널 검증을 끝내야 합니다.
> * **Q. 전역 객체 초기화 순서 참사(SIOF)를 막을 때 `constexpr` 대신 C++20 `constinit`을 써야 하는 이유는 무엇인가요?**
>   **A.** `constexpr` 변수는 객체를 `const`로 얼려 런타임 수정이 불가능하지만, `constinit`은 런타임 가변성을 유지하면서도 컴파일 타임 정적 초기화만 강제해 가변 전역 카운터나 전역 `std::mutex`의 초기화 순서 참사의 발생 조건을 정적 단계에서 제거하기 때문입니다.
> * **Q. `void process(Widget&& w)` 함수 본문 안에서 매개변수 `w`의 값 범주는 우측값(`rvalue`)인가요?**
>   **A.** 아닙니다, 선언 타입만 우측값 참조(`Widget&&`)일 뿐 이름과 주소를 가진 표현식 `w` 자체는 좌측값(`lvalue`)이므로 하위 함수로 자원을 이동시키려면 `std::move(w)`로 만료값(`xvalue`) 캐스팅을 해야 합니다.
> * **Q. 지역 변수를 반환할 때 복사 비용을 아끼려고 `return std::move(local);`을 쓰면 왜 역효과가 나나요?**
>   **A.** 반환식이 식별자에서 `xvalue` 호출식으로 바뀌면서 복사·이동 비용이 `0`인 NRVO(제자리 생성) 자격이 박탈되고, NRVO가 불발되는 조건에서조차 C++ 표준이 이미 자동으로 이동 생성자를 최우선 호출하기 때문입니다.

---

## 구획 2. RAII 결정론적 소멸, 복사·이동 시맨틱(Rule of 0/5), 예외 안전성 3단계 보장 (`1.6 → 2.9`)

---

<a id="stack-unwinding-and-raii-invariants"></a>
### `1.6` [Bridge 1] `goto cleanup`에서 결정론적 소멸로: 스택 되감기(Stack Unwinding)와 RAII 불변식

[`languages/c.md`](./c.md) `10.0절`에서 다룬 C의 계단식 `goto cleanup` 역순 회수는 단일 함수에서는 명료하지만 세 가지 유지보수 한계를 안고 있습니다. 첫째, 후속 수정자가 중간에 조기 `return`이나 `break` 한 줄만 추가해도 정리 레이블을 우회해 파일 디스크립터나 락이 누수됩니다. 둘째, 기존 자원 사이에 새 자원을 끼워 넣을 때 레이블 순서를 잘못 맞추면 미초기화 핸들을 해제하는 미정의 동작(UB)이 발생합니다. 셋째, 하위 호출 어디서든 예외(`throw`)가 전파될 수 있는 C++에서는 명시적 분기문에 기댄 정리 코드가 아예 실행되지 않습니다.

C++는 이를 **RAII(Resource Acquisition Is Initialization)**로 해결합니다. 힙 메모리·소켓·파일·뮤텍스 잠금 등 모든 자원의 수명을 **스택 지역 객체의 수명**에 1:1로 결속하는 설계 불변식입니다.

1. **생성자 불변식:** 생성자가 완료되었다면 자원은 100% 유효하게 획득된 상태여야 하며, 실패 시 반쪽짜리 객체를 남기지 않고 예외를 던져 객체 탄생 자체를 취소합니다.
2. **결정론적 역순 소멸(LIFO):** 스코프(`{ ... }`)를 벗어나는 경로가 정상 종료이든, `return`·`break`이든, 예외 전파이든 컴파일러가 **생성 완료의 정확한 역순**으로 지역 객체들의 소멸자 호출을 모든 탈출 경로에 자동 합성합니다. GC 파이널라이저와 달리 해제 시점이 결정론적이므로 메모리뿐 아니라 뮤텍스 잠금 해제에도 그대로 쓰입니다.

예외가 `catch` 핸들러를 찾아 콜 스택을 거슬러 올라가며 각 프레임의 지역 소멸자를 실행하는 과정을 **스택 되감기(Stack Unwinding)**라고 합니다. 단, 스택 되감기가 **생략되는 결정적 경계**를 반드시 인지해야 합니다.

- **미처리 예외(`Uncaught Exception`):** 일치하는 `catch`가 없어 예외가 `main`(또는 스레드 진입점) 밖으로 나가 `std::terminate()`가 호출될 때, C++ 표준은 코어 덤프 보존을 위해 스택 되감기 수행 여부를 **구현 정의(Implementation-defined)**로 두었으며 대다수 런타임이 지역 소멸자를 부르지 않고 즉시 종료합니다.
- **`noexcept` 위반과 중첩 예외:** `noexcept` 함수 밖으로 예외가 탈출하거나 스택 되감기 도중 호출된 소멸자 밖으로 또 다른 예외가 나오면 즉시 `std::terminate()`로 직행합니다. `std::abort()`, `std::_Exit()`, `SIGKILL` 종료 시에도 소멸자는 호출되지 않으므로 프로세스 외부 자원(분산 락 등)은 임대 만료(TTL)를 함께 두어야 합니다.

전용 래퍼 클래스를 매번 만들기 번거로운 C API 구간에서는 람다를 소멸자에 묶는 범용 **Scope Guard(`ScopeExit`)**로 `goto cleanup`을 대체합니다.

```cpp
#include <cstdio>
#include <stdexcept>
#include <type_traits>
#include <utility>

template <typename Fn>
class [[nodiscard]] ScopeExit {
public:
    explicit ScopeExit(Fn&& fn) noexcept(std::is_nothrow_move_constructible_v<Fn>)
        : fn_(std::forward<Fn>(fn)), active_(true) {}

    ~ScopeExit() noexcept {
        if (active_) fn_(); // 소멸자 문맥이므로 fn_()은 예외를 던지지 않아야 함
    }

    ScopeExit(const ScopeExit&) = delete;
    ScopeExit& operator=(const ScopeExit&) = delete;
    ScopeExit(ScopeExit&& other) noexcept(std::is_nothrow_move_constructible_v<Fn>)
        : fn_(std::move(other.fn_)), active_(std::exchange(other.active_, false)) {}

    void release() noexcept { active_ = false; }

private:
    Fn fn_;
    bool active_;
};

template <typename Fn>
ScopeExit<std::decay_t<Fn>> make_scope_exit(Fn&& fn) {
    return ScopeExit<std::decay_t<Fn>>(std::forward<Fn>(fn));
}

void write_record(const char* path, bool fail_midway) {
    auto rollback_file = make_scope_exit([path]() noexcept { std::remove(path); });
    std::FILE* fp = std::fopen(path, "wb");
    if (!fp) throw std::runtime_error("open failed");
    auto close_fp = make_scope_exit([fp]() noexcept { std::fclose(fp); });

    if (fail_midway) throw std::runtime_error("write error"); // LIFO: fclose 후 remove 실행
    rollback_file.release(); // 정상 완료 시 파일 삭제 롤백만 취소 (fclose는 정상 수행)
}
```

소멸자는 선언 역순으로 실행되므로 `rollback_file`을 `close_fp`보다 먼저 선언해야 닫기 후 삭제 순서가 지켜집니다. 또한 반환값을 변수에 담지 않으면 세미콜론에서 임시 객체가 즉시 소멸하므로 `[[nodiscard]]`가 필수입니다.

---

<a id="special-member-functions-rule-of-0-5"></a>
### `1.9` 특수 멤버 함수 자동 생성 표와 Rule of 0 / Rule of 5: 사용자 정의 소멸자가 암시적 이동을 비활성화하는 이유

컴파일러는 **6대 특수 멤버 함수**(기본 생성자, 소멸자, 복사 생성/대입, 이동 생성/대입)를 아래 매트릭스에 따라 암시적으로 합성하거나 억제합니다.

| 사용자가 직접 선언한 함수 | 기본 생성자 | 소멸자 | 복사 생성자 | 복사 대입 | 이동 생성자 | 이동 대입 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **아무것도 선언 안 함 (Rule of 0)** | 암시적 생성 | 암시적 생성 | 암시적 생성 | 암시적 생성 | **암시적 생성** | **암시적 생성** |
| **일반 매개변수 생성자만 선언** | **생성 안 됨** | 암시적 생성 | 암시적 생성 | 암시적 생성 | **암시적 생성** | **암시적 생성** |
| **소멸자(`~T()`)만 선언** | 암시적 생성 | 사용자 정의 | 암시적 생성(비권장) | 암시적 생성(비권장) | **선언 안 됨(복사 폴백)** | **선언 안 됨(복사 폴백)** |
| **복사 생성자 또는 복사 대입 선언** | 생성 안 됨/유지 | 암시적 생성 | 사용자/암시적(비권장) | 암시적(비권장)/사용자 | **선언 안 됨(복사 폴백)** | **선언 안 됨(복사 폴백)** |
| **이동 생성자 또는 이동 대입 선언** | 생성 안 됨/유지 | 암시적 생성 | **`= delete` 삭제** | **`= delete` 삭제** | 사용자/**선언 안 됨** | **선언 안 됨**/사용자 |

이 표에 숨은 두 가지 비대칭 규칙이 실무 성능과 안전성을 좌우합니다.

첫째, **`~Widget() {}` 같은 빈 소멸자나 가상 소멸자 하나만 선언해도 이동 생성자와 이동 대입 연산자는 암시적으로 생성되지 않습니다.** 사용자 정의 소멸자는 클래스가 수동 자원 불변식을 관리한다는 신호이므로, 컴파일러가 섣불리 멤버별 이동을 합성하면 이중 해제 위험이 있기 때문입니다. 치명적인 점은 이때 이동 연산자가 `= delete`가 아니라 **선언 자체가 생략(Not declared)**된다는 것입니다. 그 결과 `std::move(w)`를 호출해도 컴파일 에러 없이 우측값까지 바인딩 가능한 `const Widget&` **복사 연산자로 조용히 폴백(Silent Fallback)**되어 O(1) 이동이 O(N) 깊은 복사로 급락합니다(소멸자·복사 선언 시 나머지 복사가 암시 생성되는 규칙 자체도 C++11부터 비권장입니다).

둘째, **이동 연산자를 하나라도 직접 선언하면 복사 생성자와 복사 대입 연산자는 암시적으로 `= delete` 삭제됩니다.** 이동 방식을 직접 통제해야 하는 독점 소유권 객체가 실수로 얕은 복사되는 참사를 컴파일 타임에 정적으로 거부하기 위해서입니다.

여기서 현대 C++의 양대 설계 원칙인 **Rule of 0**와 **Rule of 5**가 나뉩니다.

- **Rule of 0 (실무 기본값):** 도메인·서비스 클래스의 99%는 5대 수명 특수 멤버를 **단 하나도 직접 쓰지 않고** `std::string`, `std::vector`, 스마트 포인터 조합에 맡겨 컴파일러가 최적의 `noexcept` 이동·복사를 자동 합성하게 합니다.
- **Rule of 5 (자원 래퍼 계층):** OS 핸들, 커스텀 메모리 풀, 침투형 포인터(센티넬 연결 리스트 등)를 직접 해제하거나 다형성 기반 클래스로 `virtual ~Base() = default;`를 선언했다면, 소멸자·복사 생성/대입·이동 생성/대입 **5개를 모두 명시(`= default`, `= delete`, 직접 구현)**해 암시적 폴백을 없앱니다.

```cpp
#include <cstddef>
#include <memory>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

class SilentCopyTrap {
public:
    explicit SilentCopyTrap(std::size_t n) : buf_(n, 1) {}
    ~SilentCopyTrap() {} // 사용자 소멸자 선언 -> 암시적 이동 미선언 -> std::move 시 복사 폴백!
private:
    std::vector<int> buf_;
};

class RuleOfZeroPacket {
public:
    RuleOfZeroPacket(std::string topic, std::size_t n)
        : topic_(std::move(topic)), payload_(n), id_(std::make_unique<int>(7)) {}
private:
    std::string topic_;
    std::vector<unsigned char> payload_;
    std::unique_ptr<int> id_;
};

class PolymorphicBase {
public:
    PolymorphicBase() = default;
    virtual ~PolymorphicBase() = default; // 가상 소멸자도 암시적 이동을 막으므로 나머지 4개 명시
    PolymorphicBase(const PolymorphicBase&) = default;
    PolymorphicBase& operator=(const PolymorphicBase&) = default;
    PolymorphicBase(PolymorphicBase&&) noexcept = default;
    PolymorphicBase& operator=(PolymorphicBase&&) noexcept = default;
};

static_assert(std::is_move_constructible_v<SilentCopyTrap>);           // const T& 복사로 통과됨
static_assert(!std::is_nothrow_move_constructible_v<SilentCopyTrap>);  // noexcept 이동은 상실!
static_assert(!std::is_copy_constructible_v<RuleOfZeroPacket>);
static_assert(std::is_nothrow_move_constructible_v<RuleOfZeroPacket>);
```

---

<a id="rvalue-ref-std-move-and-moved-from-state"></a>
### `2.2` 우측값 참조(`T&&`)와 `std::move`의 실체: 캐스트로서의 `std::move`, Moved-from 객체의 유효-미지정 불변식, `std::scoped_lock` 이동 대입 규율

`std::move(x)`는 런타임에 바이트를 1비트도 옮기지 않습니다. 정체는 참조를 제거한 뒤 `static_cast<std::remove_reference_t<T>&&>(x)`로 변환해 "이 객체의 자원을 훔쳐 가도 좋다(`xvalue`)"고 표시하는 **컴파일 타임 타입 캐스트**입니다. 실제 포인터 탈취는 오버로드 해소에서 선택된 이동 생성자·이동 대입 연산자가 수행합니다.

이 메커니즘에서 두 가지 빈번한 실무 함정이 발생합니다.

1. **`const` 객체에 대한 `std::move` 무력화:** `const std::string s = "payload"; auto t = std::move(s);`에서 `std::move(s)`의 결과 타입은 `const std::string&&`입니다. 이동 생성자 `string(string&&)`는 비-`const` 우측값만 받으므로 매칭에서 탈락하고, 상수 우측값까지 수용하는 복사 생성자 `string(const string&)`가 조용히 호출됩니다. 이동시킬 지역 변수나 멤버에는 절대 `const`를 붙이면 안 됩니다.
2. **이름 있는 우측값 참조 매개변수는 `lvalue`:** `void relay(Buffer&& b)`에서 매개변수 `b`의 선언 타입은 `Buffer&&`이지만, 함수 본문 안에서 이름을 가진 표현식 `b` 자체의 값 범주는 **`lvalue`**입니다. 만약 `b`가 표현식에서도 `rvalue`였다면 첫 줄에서 다른 함수에 넘긴 뒤 둘째 줄에서 `b`를 읽을 때 이미 털린 객체를 참조하게 되기 때문입니다. 따라서 내부에서 소유권을 최종 이관할 때는 다시 `std::move(b)`를 호출해야 합니다.

자원을 내어준 **Moved-from 객체**는 표준상 **"유효하지만 값이 미지정된 상태(Valid but Unspecified State)"** 계약을 지켜야 합니다. 스코프 종료 시 소멸자가 정상 호출되고 새 값 재대입(`x = ...`)이나 `clear()` 호출이 안전해야 하므로, 원시 포인터·핸들은 `std::exchange(other.ptr_, nullptr)`처럼 센티넬로 초기화해 이중 해제를 막아야 합니다.

특히 객체 내부에 **스택 센티넬 기반 침투형 이중 연결 리스트(`NodeBase head_, tail_`)**와 **`std::mutex mtx_`**를 함께 둔 실전 스레드 안전 캐시·큐(`cwp:cpp/01` 사례)를 Rule of 5로 구현할 때는 세 가지 규율을 동시에 지켜야 합니다.

1. **`std::mutex` 비이동성 우회:** `std::mutex`는 복사·이동이 모두 삭제되어 있으므로, 새 인스턴스는 자신의 뮤텍스를 기본 생성하고 락을 잡은 상태에서 내부 노드와 상태만 옮깁니다.
2. **센티넬 자기 주소 재결선:** 각 인스턴스의 `head_`와 `tail_`은 해당 객체 고유의 내부 주소(`&head_`, `&tail_`)에 묶여 있습니다. 단순 복사를 하면 노드의 양끝 포인터가 옛 객체(`&other.tail_`)를 가리키는 댕글링 포인터가 되므로, 첫 노드와 끝 노드의 경계를 새 `&head_`·`&tail_`로 재결선하고 `other`는 `other.head_.next = &other.tail_; other.tail_.prev = &other.head_;` 빈 고리로 닫아 이중 해제를 차단합니다.
3. **자기 대입 방어와 `std::scoped_lock` 이중 잠금:** 이동 대입(`operator=`) 첫 줄에 `if (this == &other) return *this;`가 없으면 동일 뮤텍스 재잠금 데드락이나 자기 데이터 파괴가 터집니다. 또한 두 인스턴스의 뮤텍스를 함께 잠글 때 역방향 동시 이동(`A = move(B)`, `B = move(A)`)으로 인한 순환 대기 데드락(데드락 4조건 일반론은 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#deadlock-conditions-and-prevention) `5.6절` 참조)을 막기 위해 반드시 C++17 **`std::scoped_lock lock(mtx_, other.mtx_)`**으로 교착 회피 잠금을 건 뒤 기존 노드를 정리(`clear_unlocked()`)합니다.

```cpp
#include <cstddef>
#include <mutex>
#include <utility>

class ThreadSafeSentinelList {
    struct NodeBase { NodeBase* prev = nullptr; NodeBase* next = nullptr; };
    struct Node : NodeBase { int val; explicit Node(int v) : val(v) {} };

public:
    ThreadSafeSentinelList() noexcept { reset_links(); }
    ~ThreadSafeSentinelList() noexcept { clear_unlocked(); }

    ThreadSafeSentinelList(const ThreadSafeSentinelList&) = delete;
    ThreadSafeSentinelList& operator=(const ThreadSafeSentinelList&) = delete;

    ThreadSafeSentinelList(ThreadSafeSentinelList&& other) noexcept {
        std::lock_guard<std::mutex> lk(other.mtx_);
        reset_links();
        splice_from_unlocked(other);
    }

    ThreadSafeSentinelList& operator=(ThreadSafeSentinelList&& other) noexcept {
        if (this == &other) return *this; // 자기 이동 대입 시 재잠금 데드락·자기 파괴 방지
        std::scoped_lock lk(mtx_, other.mtx_);
        clear_unlocked();
        reset_links();
        splice_from_unlocked(other);
        return *this;
    }

private:
    void reset_links() noexcept {
        head_.prev = nullptr; head_.next = &tail_;
        tail_.prev = &head_;  tail_.next = nullptr;
    }

    void splice_from_unlocked(ThreadSafeSentinelList& other) noexcept {
        if (other.head_.next == &other.tail_) { size_ = 0; return; }
        NodeBase* first = other.head_.next;
        NodeBase* last = other.tail_.prev;
        head_.next = first; first->prev = &head_;
        tail_.prev = last;  last->next = &tail_;
        size_ = std::exchange(other.size_, 0);
        other.reset_links(); // Moved-from 객체를 빈 유효 고리로 복원
    }

    void clear_unlocked() noexcept {
        for (NodeBase* cur = head_.next; cur != &tail_; ) {
            NodeBase* nxt = cur->next;
            delete static_cast<Node*>(cur);
            cur = nxt;
        }
        size_ = 0;
    }

    mutable std::mutex mtx_;
    NodeBase head_, tail_;
    std::size_t size_ = 0;
};
```

---

<a id="exception-safety-guarantees-and-noexcept-move"></a>
### `2.6` 예외 안전성 3단계 보장(Basic · Strong · Nothrow)과 Copy-and-Swap, 그리고 이동 생성자 `noexcept` 누락 시 `std::vector` 복사 퇴보 메커니즘

데이비드 에이브럼스(Abrahams)가 정립한 **예외 안전성 3단계 보장**은 연산 도중 예외가 발생했을 때 객체 상태와 자원에 대해 호출자에게 약속하는 계약 등급입니다.

| 보장 등급 | 실패 시 상태 및 자원 계약 | 대표 연산 및 의무 |
| :--- | :--- | :--- |
| **Basic (기본 보장)** | 자원 누수가 **절대 없고** 클래스 불변식이 유지됨(단, 논리적 값은 중간 상태일 수 있음) | 일반 다단계 변경, 범위 `vector::insert` |
| **Strong (강한 보장)** | **Commit-or-Rollback 실패 원자성.** 완전 성공하거나 호출 직전 상태로 100% 복원됨 | 단일 `vector::push_back`, Copy-and-Swap 대입 |
| **Nothrow (무예외 보장)** | 예외를 밖으로 던지지 않고 항상 성공 완료함(`noexcept`) | **모든 소멸자**, `swap`, 이동 생성/대입, 해제 연산 |

**C++11부터 모든 소멸자는 별도 명시가 없어도 암시적으로 `noexcept(true)`**입니다. 따라서 소멸자 밖으로 예외가 빠져나오면 스택 되감기 여부와 무관하게 즉시 `std::terminate()` 크래시로 이어지므로, 소멸자 안의 실패 가능 작업은 반드시 내부 `try-catch`로 삼켜야 합니다.

대입 연산자에서 강한 예외 안전성을 달성하는 정석이 **Copy-and-Swap(및 Move-and-Swap)**입니다. `*this`의 기존 버퍼를 성급히 `delete[]`한 뒤 `new`를 호출하면 할당 실패 시 `*this`가 훼손됩니다. 대신 매개변수 사본(Phase 1)에서 위험한 할당·복사를 먼저 완료한 뒤, 절대 실패하지 않는 **`noexcept swap`**(Phase 2)으로 내부 포인터만 맞바꾸고 이전 버퍼 해제는 사본의 소멸자에 위임합니다(단, 기존 `capacity` 재사용 최적화가 불가능하다는 트레이드오프가 있습니다).

또한 이동 생성자에 **`noexcept`를 누락하면 `std::vector`의 이동 최적화가 통째로 무력화**됩니다. `std::vector::push_back`은 용량 초과로 2배 크기의 새 버퍼를 할당해 기존 원소들을 옮길 때도 **강한 예외 보장**을 지켜야 합니다. 만약 `K`번째 원소의 이동 생성자가 예외를 던지면 이미 `0..K-1`번 원본 원소는 훼손된 뒤라 되돌리는 과정에서도 예외가 날 수 있어 Rollback이 불가능합니다. 이 때문에 `std::vector`는 내부적으로 **`std::move_if_noexcept`**를 사용하여 원소의 이동 생성자에 **`noexcept`가 붙어 있을 때만 이동시키고, 빠져 있으면(복사 가능 시) 안전을 위해 느린 `const T&` 깊은 복사로 강제 후퇴**합니다.

```cpp
#include <algorithm>
#include <cstddef>
#include <type_traits>
#include <utility>
#include <vector>

class StrongBuffer {
public:
    explicit StrongBuffer(std::size_t n = 0) : size_(n), data_(n ? new int[n]() : nullptr) {}
    ~StrongBuffer() noexcept { delete[] data_; }

    StrongBuffer(const StrongBuffer& o) : size_(o.size_), data_(o.size_ ? new int[o.size_] : nullptr) {
        std::copy(o.data_, o.data_ + size_, data_);
    }

    StrongBuffer(StrongBuffer&& o) noexcept // noexcept 필수: vector 재할당 시 O(1) 이동 활성화
        : size_(std::exchange(o.size_, 0)), data_(std::exchange(o.data_, nullptr)) {}

    StrongBuffer& operator=(StrongBuffer other) noexcept { // Copy/Move-and-Swap 통합 대입
        swap(*this, other);
        return *this;
    }

    friend void swap(StrongBuffer& a, StrongBuffer& b) noexcept {
        using std::swap;
        swap(a.size_, b.size_);
        swap(a.data_, b.data_);
    }

private:
    std::size_t size_;
    int* data_;
};

struct SlowFallback {
    SlowFallback() = default;
    SlowFallback(const SlowFallback&) {}
    SlowFallback(SlowFallback&&) {} // noexcept 누락!
};

void check_move_if_noexcept(StrongBuffer& ok, SlowFallback& slow) {
    static_assert(std::is_same_v<decltype(std::move_if_noexcept(ok)), StrongBuffer&&>);
    static_assert(std::is_same_v<decltype(std::move_if_noexcept(slow)), const SlowFallback&>);
}
```

---

<a id="itanium-zero-cost-exceptions-and-expected-values"></a>
### `2.9` [심화] 테이블 기반 제로 비용 예외(Itanium ABI)의 실패 경로 비용, 생성자 부분 실패 시 서브오브젝트 자동 해체, `std::optional` / 값 기반 에러 경계

흔히 말하는 **"제로 비용 예외(Zero-Cost Exceptions)"**는 예외가 나지 않는 **정상 경로(`try` 진입·통과)에서만 런타임 분기 명령어가 거의 추가되지 않는다**는 뜻입니다. GCC·Clang(x86-64/ARM64) 등이 따르는 **Itanium C++ ABI 테이블 기반 예외**는 정상 경로의 속도를 얻는 대신 두 가지 비용을 지불합니다.

1. **정적 테이블과 실패 경로 폭발:** 컴파일러가 명령어 주소 구간별 소멸자 위치(Landing Pad)와 타입 정보를 `.eh_frame` 및 `.gcc_except_table` 섹션에 기록해 바이너리 크기가 커집니다. 실제로 `throw`가 터지면 힙에 예외 객체를 할당하고 **2단계 스택 되감기(Phase 1: `.eh_frame` 이진 탐색 및 RTTI 매칭 → Phase 2: 프레임 순회 및 Landing Pad 소멸자 실행)**를 수행합니다. 여기에 공유 라이브러리 프레임 조회(`dl_iterate_phdr`) 시 런타임 버전에 따라 전역 뮤텍스 경합까지 겹치면 정상 값 반환 대비 **수백~수천 배 느려집니다.** 따라서 잘못된 JSON이나 인증 실패 같은 일상적 외부 입력 오류에 `throw`를 쓰면 악성 요청 트래픽에서 전 코어가 Unwinder에 묶여 **CPU 100% DoS 장애**가 발생합니다.
2. **생성자 부분 실패 시 서브오브젝트 해체 규칙:** 반환값이 없는 생성자에서 불변식 수립 실패를 알리는 유일한 표준 수단은 예외입니다. 생성자 초기화 리스트나 본문 도중 예외가 발생하면, **아직 완공되지 않은 해당 객체 자신의 소멸자(`~Self()`)는 절대 호출되지 않습니다**(단, 위임 생성자에서 타깃 생성자가 이미 끝난 뒤 외곽 본문에서 예외가 나면 `~Self()`가 호출됩니다). 대신 **그 시점 이전에 이미 생성이 완료된 기반 클래스와 비정적 멤버 서브오브젝트들의 소멸자는 선언 역순으로 100% 자동 호출**됩니다. 따라서 생성자 안에서 원시 포인터 두 개에 `a_ = new Res(); b_ = new Res();`를 연속 호출하다 두 번째 `new`가 실패하면 `~Self()`가 불리지 않아 `a_`가 영구 누수되므로, 각 자원은 반드시 개별 `std::unique_ptr` 같은 RAII 멤버로 분리해 소유해야 합니다.

실무 아키텍처의 에러 처리 경계는 다음 기준으로 분리합니다.

- **값 기반 에러(`std::optional<T>`, `std::variant`, C++23 `std::expected` 스타일 `Result<T, E>`):** 입력 파싱 실패, 캐시 미스, 타임아웃처럼 **예상 가능하고 빈번한 실패**, 호출 직후 분기 처리하는 경로, P99.9 지연 시간이 중요한 저지연 엔진 및 `-fno-exceptions` 환경.
- **예외(`throw`):** 반환 통로가 없는 **생성자 불변식 실패**, 복구 불가능한 시스템 자원 고갈, 발생 확률이 극히 희박하고 깊은 콜 스택을 건너뛰어 최상위 트랜잭션 경계에서 일괄 롤백해야 하는 경우.

```cpp
#include <charconv>
#include <cstdint>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string_view>
#include <variant>

struct Channel {
    explicit Channel(bool fail) {
        if (fail) throw std::runtime_error("handshake failed");
    }
};

class DualEndpoint {
public:
    explicit DualEndpoint(bool fail_second)
        : primary_(std::make_unique<Channel>(false)),
          backup_(std::make_unique<Channel>(fail_second)) {
        // backup_ 생성 실패 시 ~DualEndpoint()는 호출되지 않으나 primary_ 소멸자는 자동 호출됨!
    }
private:
    std::unique_ptr<Channel> primary_;
    std::unique_ptr<Channel> backup_;
};

enum class ParseErr { Empty, Invalid, OutOfRange };
using PortResult = std::variant<std::uint16_t, ParseErr>;

[[nodiscard]] PortResult parse_port(std::string_view sv) noexcept {
    if (sv.empty()) return ParseErr::Empty;
    unsigned int v = 0;
    auto [ptr, ec] = std::from_chars(sv.data(), sv.data() + sv.size(), v);
    if (ec == std::errc::result_out_of_range || v == 0 || v > 65535) return ParseErr::OutOfRange;
    if (ec != std::errc{} || ptr != sv.data() + sv.size()) return ParseErr::Invalid;
    return static_cast<std::uint16_t>(v);
}

[[nodiscard]] std::optional<std::uint16_t> try_port(std::string_view sv) noexcept {
    PortResult r = parse_port(sv);
    if (const auto* p = std::get_if<std::uint16_t>(&r)) return *p;
    return std::nullopt;
}
```

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **RAII & 스택 되감기 (`1.6`)** | 생성자에서 획득, 소멸자에서 LIFO 역순 해제를 모든 블록 이탈 경로에 합성 | 미처리 예외로 `std::terminate()` 직행 시 소멸자 생략, 이름 없는 Scope Guard 즉시 소멸 | 전용 RAII 래퍼 우선, 범용 `ScopeExit`에 `[[nodiscard]]` 및 `noexcept` 콜백 적용 |
| **Rule of 0 / 5 (`1.9`)** | 사용자 소멸자 선언 시 암시적 이동이 **미선언**되고, 이동 선언 시 복사가 `= delete`됨 | 빈 소멸자·가상 소멸자만 추가했다가 `std::move`가 `const T&` 깊은 복사로 조용히 폴백 | 도메인 클래스는 **Rule of 0**, 저수준 핸들·다형성 기반 클래스는 **Rule of 5** 전부 명시 |
| **`std::move` & 이동 규율 (`2.2`)** | `std::move`는 `xvalue` 캐스트일 뿐이며 이름 있는 `T&&` 변수는 본문 안에서 `lvalue`임 | `const` 객체 `std::move` 복사 퇴보, 센티넬·뮤텍스 컨테이너 이동 시 이중 해제 및 교착 | 이동 대상 `const` 금지, `std::exchange` 리셋, 자기 대입 검사 후 `std::scoped_lock` 잠금 |
| **예외 안전성 & `noexcept` (`2.6`)** | 소멸자는 암시적 `noexcept(true)`, `vector` 재할당은 `std::move_if_noexcept`로 분기 | 소멸자 밖 예외 탈출 시 즉시 크래시, 이동 생성자 `noexcept` 누락으로 `vector` 확장 복사 폭증 | 소멸자 내부 예외 흡수, Copy-and-Swap 강한 보장, 이동 연산·`swap`에 `noexcept` 필수 |
| **Itanium 예외 & 값 에러 (`2.9`)** | 정상 경로는 무분기이나 `throw` 시 `.eh_frame` 2단계 탐색, 생성자 실패 시 완공 멤버만 소멸 | 입력 검증 `throw` 남용으로 악성 트래픽 시 Unwinder 병목 DoS, 생성자 두 번째 원시 `new` 누수 | 생성자 다중 자원은 개별 RAII 멤버 분리, 빈번·예상 가능한 실패는 `optional` / `Result` 반환 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 로깅용 빈 소멸자 하나만 추가했는데 왜 클래스의 이동 최적화가 깨지나요?**
>   **A.** 사용자가 소멸자를 선언하면 컴파일러가 암시적 이동 생성자·대입 연산자를 아예 선언하지 않으므로, `std::move` 호출이 에러 없이 `const T&` 복사 연산자로 조용히 폴백되기 때문입니다.
> * **Q. `void f(Buffer&& b)` 본문 안에서 `b`는 우측값 참조인데 왜 넘길 때 또 `std::move(b)`를 써야 하나요?**
>   **A.** 선언 타입은 `Buffer&&`이지만 본문 안에서 이름을 가진 표현식 `b`의 값 범주는 좌측값(`lvalue`)이어서 조기 도난을 막아 주므로, 소유권을 최종 이관할 때는 다시 `std::move(b)`로 캐스팅해야 합니다.
> * **Q. 이동 생성자에 `noexcept`를 빼먹으면 왜 `std::vector` 재할당 시 복사가 일어나나요?**
>   **A.** 재할당 도중 `K`번째 이동에서 예외가 나면 이미 훼손된 앞선 원본들을 되돌릴 수 없어 강한 예외 보장이 깨지므로, `std::vector`는 `std::move_if_noexcept`로 `noexcept`가 확인될 때만 이동을 수행합니다.
> * **Q. 생성자 중간에 예외가 나면 해당 객체 소멸자가 안 불리는데 메모리 누수는 어떻게 막나요?**
>   **A.** 객체 자신의 소멸자는 호출되지 않지만 그 이전에 초기화가 끝난 기반 클래스와 멤버 서브오브젝트들의 소멸자는 역순으로 자동 호출되므로, 각 자원을 원시 포인터 대신 개별 `std::unique_ptr` 멤버로 감싸면 누수가 방지됩니다.

---

## 구획 3. 스마트 포인터 내부 구조, 제어 블록(Control Block), 재진입 UAF 방어 (`3.2 → 4.4`)

---

<a id="unique-ptr-ebo-and-c-handle-raii"></a>
### `3.2` [Bridge 2] 배타적 소유권과 제로 오버헤드: `std::unique_ptr<T, Deleter>`의 EBO 레이아웃과 C 핸들(`FILE*`, POSIX FD) RAII 래핑

C에서는 원시 포인터 `T*` 하나가 '해제 책임을 진 소유자'와 '잠시 빌려 읽는 관찰자'를 구분 없이 겸합니다. 이 때문에 다중 분기 함수마다 역순 `goto cleanup` 계단을 수동 작성해야 했고([`languages/c.md`](./c.md) `10.0절`), 조기 `return`이나 예외 경로 하나만 누락해도 누수나 해제 후 재접근(Use-After-Free, [`languages/c.md`](./c.md) `6.5절`)으로 이어졌습니다. RAII 소멸자 불변식과 이동 의미론을 타입 시스템에 결합한 첫 번째 표준 도구가 배타적 소유권 스마트 포인터 **`std::unique_ptr<T, Deleter>`**입니다.

`std::unique_ptr<T>`가 **제로 오버헤드 추상화(Zero-Overhead Abstraction)**의 모범인 이유는 공간과 명령어 양면에서 `T*` 대비 런타임 추가 비용이 없기 때문입니다.

1. **복사 금지와 `noexcept` 이동:** 복사 생성·대입은 삭제(`= delete`)되어 이중 소유를 컴파일 타임에 차단합니다. 소유권 이전은 오직 `std::move`로만 일어나며, 내부적으로 `std::exchange(other.ptr_, nullptr)` 두 줄의 레지스터 연산으로 끝납니다.
2. **제어 블록 없는 `8B` 레이아웃:** 별도 힙 메타데이터 없이 기본 삭제자 `std::default_delete<T>` 기준 `sizeof(std::unique_ptr<T>) == sizeof(T*) == 8B`이며, `-O2` 빌드에서 스코프 이탈 시 생성되는 어셈블리는 수동 `delete`와 동일합니다. (단, 비자명한 소멸자 탓에 System V AMD64 규약상 값 전달 시 스택 간접 참조를 탈 수 있어 Clang 극한 핫 패스에서는 `[[clang::trivial_abi]]`나 비소유 포인터 전달을 활용합니다.)

그러나 `FILE*`, OpenSSL 핸들, `mmap` 영역처럼 전용 해제 함수를 부르는 **커스텀 삭제자(Custom Deleter)**를 지정할 때 타입 선택을 잘못하면 포인터 크기가 최대 8배까지 불어납니다.

| 삭제자(Deleter) 타입 형태 | 선언 예시 | 64비트 크기 | 물리 메모리 레이아웃 및 호출 특성 |
| :--- | :--- | :--- | :--- |
| **빈 함수 객체 / C++20 무상태 람다** | `unique_ptr<FILE, FileCloser>` / `decltype([](FILE* f){...})` | **`8B`** | **EBO / `[[no_unique_address]]`** 압축 쌍으로 삭제자 `0B`화 + 정적 인라이닝 |
| **일반 함수 포인터** | `unique_ptr<FILE, int(*)(FILE*)>` | **`16B`** | 대상 포인터(`8B`) + 함수 주소(`8B`) 저장 + 런타임 간접 호출(`call *reg`) |
| **타입 소거 래퍼 (`std::function`)** | `unique_ptr<FILE, std::function<void(FILE*)>>` | **`32B ~ 64B`** | 대상 포인터(`8B`) + SSO 버퍼·가상 호출 매니저(캡처 초과 시 추가 힙 할당) |

빈 구조체 단독 `sizeof`는 최소 `1B`이지만, `std::unique_ptr` 내부는 **압축 쌍(Compressed Pair — 빈 기저 클래스 최적화 EBO 또는 C++20 `[[no_unique_address]]`)**으로 구현됩니다. 따라서 상태 없는 함수 객체나 캡처 없는 C++20 람다를 삭제자 타입으로 쓰면 여전히 **`8B`**를 유지하며 해제 함수까지 인라이닝됩니다. 반면 함수 포인터(`16B`)를 쓰면 캐시 라인(`64B`)당 수용 가능한 핸들 수가 `8개 -> 4개`로 반감됩니다.

생성·배열·인자 전달·FD 래핑에서는 다음 네 가지 실무 규율을 지킵니다.

* **`std::make_unique<T>` 우선 원칙:** 중복 타입 표기와 명시적 `new`를 제거하며, C++17 이전 평가 순서 미지정 환경에서 `sink(unique_ptr<A>(new A), may_throw())` 호출 시 발생하던 예외 경로의 소유권 누수 구멍을 구조적으로 막습니다. 곧바로 덮어쓸 대용량 버퍼는 C++20 `std::make_unique_for_overwrite<std::byte[]>(n)`으로 불필요한 `0` 초기화를 생략합니다.
* **배열 특수화 `std::unique_ptr<T[]>`:** 동적 배열을 단일 `unique_ptr<T>`에 담으면 스칼라 `delete`가 호출되어 즉시 UB가 납니다. `unique_ptr<T[]>`는 `operator*`/`->`를 막고 `operator[]`만 제공하며 소멸 시 정확히 `delete[]`를 호출합니다.
* **비소유 인자 전달 규율 (C++ Core Guidelines `R.30` / `F.7`):** 매개변수에 `unique_ptr`를 적는 것은 **소유권 이전(`unique_ptr<T>` 값 전달)**이나 **재장착(`unique_ptr<T>&`)**뿐입니다. 소유권 변동 없이 객체를 읽기·조작만 하는 함수가 `const std::unique_ptr<T>&`를 받으면 호출자를 힙 수명 전략에 강결합시키고 이중 역참조(`**`)를 유발합니다. 비소유 인자는 널 허용 여부에 따라 **`T&`(널 불가)** 또는 **`T*`(`up.get()`, 널 가능)**로 분리해야 합니다.
* **POSIX FD(`int`, 무효값 `-1`) 전용 `UniqueFd` 래퍼:** 소켓·파이프 FD는 정수가 값 본체이고 `0`(`STDIN_FILENO`)이 유효한 핸들이며 무효값은 `-1`입니다. 자기 이동 방어, `std::exchange(other.fd_, -1)`, `::close()`를 묶은 경량 `UniqueFd`로 감싸되, POSIX/Linux에서 `close()`가 `EINTR`을 반환해도 커널 FD 슬롯은 이미 해제된 상태이므로 멀티스레드 타 소켓 오폐쇄를 막기 위해 재시도 루프 없이 1회만 호출해야 합니다.

```cpp
#include <cstdio>
#include <functional>
#include <memory>
#include <unistd.h>
#include <utility>

// 1. C++20 무상태 람다 삭제자: EBO(압축 쌍)로 8B 유지 + fclose 정적 인라이닝
using FileCloser = decltype([](std::FILE* fp) noexcept {
    if (fp != nullptr) std::fclose(fp);
});
using UniqueFile = std::unique_ptr<std::FILE, FileCloser>;

static_assert(sizeof(UniqueFile) == sizeof(std::FILE*));
static_assert(sizeof(std::unique_ptr<std::FILE, int (*)(std::FILE*)>) == 2 * sizeof(void*));
static_assert(sizeof(std::unique_ptr<std::FILE, std::function<void(std::FILE*)>>) >= 4 * sizeof(void*));

// 2. 비소유 인자 전달: const UniqueFile& 대신 FILE*로 소유권과 사용을 분리
inline bool write_magic(std::FILE* fp, const char* magic) noexcept {
    return (fp != nullptr && magic != nullptr) ? (std::fputs(magic, fp) >= 0) : false;
}

// 3. 무효값 -1(0은 유효한 STDIN_FILENO) 불변식을 지키는 경량 POSIX FD RAII 래퍼
class UniqueFd {
public:
    UniqueFd() noexcept = default;
    explicit UniqueFd(int fd) noexcept : fd_(fd) {}
    UniqueFd(const UniqueFd&) = delete;
    UniqueFd& operator=(const UniqueFd&) = delete;

    UniqueFd(UniqueFd&& other) noexcept : fd_(std::exchange(other.fd_, -1)) {}
    UniqueFd& operator=(UniqueFd&& other) noexcept {
        if (this != &other) reset(std::exchange(other.fd_, -1));
        return *this;
    }
    ~UniqueFd() noexcept { reset(); }

    [[nodiscard]] int get() const noexcept { return fd_; }
    [[nodiscard]] explicit operator bool() const noexcept { return fd_ >= 0; }
    int release() noexcept { return std::exchange(fd_, -1); }

    void reset(int new_fd = -1) noexcept {
        if (fd_ >= 0) (void)::close(fd_); // EINTR 시에도 FD 테이블에서 이미 회수되므로 재호출 금지
        fd_ = new_fd;
    }

private:
    int fd_{-1};
};
```

---

<a id="shared-ptr-control-block-make-shared-weak"></a>
### `3.6` 공유 소유권 `std::shared_ptr`의 두 포인터와 Control Block 해부: 원자적 참조 카운팅 비용, `make_shared` 단일 할당의 이점과 `weak_ptr` 메모리 잔류 함정

비동기 I/O 작업, 다중 구독 캐시, 스레드 간 브로드캐스트처럼 **"누가 가장 마지막까지 객체를 사용할지 컴파일 타임에 확정할 수 없는"** 구조에서는 마지막 소유자가 사라질 때 결정론적으로 자원을 해제하는 **`std::shared_ptr<T>`**가 필요합니다.

64비트에서 `sizeof(std::shared_ptr<T>)`가 원시 포인터의 두 배인 **`16B`**인 이유는 역할이 다른 두 포인터를 나란히 저장하기 때문입니다.

1. **저장된 포인터(Stored Pointer, `T*`):** `get()`과 `*`가 역참조하는 대상 주소입니다. 이 주소는 제어 블록이 관리하는 최상위 힙 객체의 시작점과 달라도 됩니다. **별칭 생성자(Aliasing Constructor, `shared_ptr<Sub>(owner_sp, &owner_sp->sub)`)**를 쓰면 수명 카운트는 상위 패킷 버퍼(`owner_sp`)의 제어 블록과 공유해 버퍼 해제를 막으면서, 외부에는 내부 페이로드 오프셋 포인터만 노출할 수 있습니다.
2. **제어 블록 포인터(Control Block Pointer):** 힙에 놓인 공유 메타데이터 노드를 가리키며, 내부에는 ① **Strong Ref Count**(0 도달 시 객체 `~T()` 파괴), ② **Weak Ref Count**(Strong과 Weak 모두 0 도달 시 제어 블록 자체 해제), ③ 가상 테이블(`vptr`)로 타입 소거된 **Deleter** 및 **Allocator**가 들어 있습니다. 삭제자가 포인터 타입이 아닌 힙 제어 블록 안에 숨겨져 있으므로 서로 다른 삭제자를 가진 `shared_ptr<T>`들도 동일 컨테이너에 담깁니다.

면접 단골 함정은 **`std::shared_ptr`의 스레드 안전성 경계**입니다. 제어 블록의 참조 카운트 증감은 하드웨어 원자 연산(`LOCK XADD` / `LDADDAL`, [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cas-atomics-and-memory-barriers) `4.0절`)으로 동작합니다. 복사 시 증가는 `memory_order_relaxed`로 충분하지만, 파괴 시 감소는 타 스레드의 모든 객체 수정이 마지막 스레드의 `~T()` 호출 전에 가시화되도록 반드시 **`memory_order_acq_rel`** 배리어를 동반합니다. 여기서 안전한 동작과 즉시 UB가 나는 두 가지 레이스를 엄격히 분리해야 합니다.

* **안전한 경계 (서로 다른 `shared_ptr` 복사본 조작):** 스레드 A의 `sp_a`와 스레드 B의 `sp_b`가 같은 제어 블록을 가리킬 때, 각자의 복사본을 복사·파괴하는 것은 락 없이 안전합니다. 단, 핫 루프에서 값 전달을 남발하면 코어 간 제어 블록 캐시 라인 바운싱이 심각해지므로 소유권 연장이 불필요한 호출은 `const T&`나 `T*`로 넘깁니다.
* **데이터 레이스 ① (대상 객체 `*sp` 변이):** 참조 카운트만 원자적일 뿐 **가리키는 대상 `T` 자체에는 아무런 락이 없습니다.** 여러 스레드가 `sp->count++`처럼 `T`를 동시 수정하면 즉시 데이터 레이스 UB이므로 `T` 내부 동기화는 별도로 구현해야 합니다.
* **데이터 레이스 ② (동일한 단일 `shared_ptr` 인스턴스 읽기 + 재대입):** 전역·멤버 변수 **하나(`shared_ptr<Config> g_cfg`)**를 스레드 A가 복사하는 동시에 스레드 B가 `g_cfg = new_cfg;`로 덮어쓰면 즉시 UB가 터집니다! 두 포인터(`16B`) 교체와 카운트 조정이 단일 원자 연산이 아니라서 새 `Stored Pointer`와 이미 파괴된 구 `Control Block Pointer`가 섞여 읽히는 Torn Read UAF가 발생합니다. 공유 슬롯 교체는 뮤텍스 또는 C++20 **`std::atomic<std::shared_ptr<T>>`**로 감싸야 합니다.

생성 방식에서도 **`new` 직접 전달(`2회` 할당) 대 `std::make_shared<T>`(`1회` 연속 할당)**의 양면성을 알아야 합니다. `shared_ptr<T>(new T)`는 `T` 본체와 제어 블록을 힙에 따로 할당해 두 번의 할당 비용과 캐시 미스를 유발하지만, **`std::make_shared<T>`**는 `[제어 블록 + T 저장소]`를 **단 한 번의 연속 힙 청크**로 할당해 할당 오버헤드와 캐시 지역성을 대폭 개선합니다.

그러나 이 단일 블록 융합 구조가 **장기 생존 `std::weak_ptr`와 만날 때 치명적인 메모리 잔류(OOM) 함정**이 됩니다.

```text
[개별 new]   청크 A: [Control Block 32B] / 청크 B: [BigNode 16MiB] -> Strong==0 즉시 16MiB 해제!
[make_shared] 단일 청크: [Control Block 32B | BigNode 인라인 저장소 16MiB]
              Strong==0 도달 시 ~BigNode()만 실행될 뿐, Weak > 0이면 반쪽 free 불가 -> 16MiB 잔류!
```

할당자는 단일 연속 청크의 절반만 잘라 반환할 수 없습니다. 따라서 `make_shared`로 만든 객체는 Strong Count가 `0`이 되어 소멸자 `~T()`가 실행된 뒤에도, 타이머 휠이나 미정리 캐시에 **`std::weak_ptr`가 단 하나라도 살아 있으면 제어 블록과 붙어 있는 대용량 `T`의 인라인 메모리(`sizeof(T)`) 전체가 힙에 반납되지 못한 채 붙잡혀 있습니다.** `sizeof(T)`가 크고 `weak_ptr` 수명이 긴 구조이거나 커스텀 삭제자·`private` 생성자가 필요할 때는 개별 할당 경로를 택하거나 만료 `weak_ptr`를 주기적으로 Sweep해야 합니다.

```cpp
#include <array>
#include <cstddef>
#include <cstdint>
#include <memory>

static_assert(sizeof(std::shared_ptr<int>) == 2 * sizeof(void*));

struct WireFrame {
    std::uint32_t magic{0x43505032U};
    std::array<std::uint8_t, 256> payload{};
};

// 1. Aliasing 생성자: 상위 프레임의 Control Block을 공유한 채 내부 슬라이스 포인터만 노출
inline std::shared_ptr<const std::uint8_t>
slice_payload(const std::shared_ptr<const WireFrame>& frame, std::size_t offset) noexcept {
    if (!frame || offset >= frame->payload.size()) return nullptr;
    return std::shared_ptr<const std::uint8_t>(frame, frame->payload.data() + offset);
}

// 2. make_shared 융합 할당 시 Strong == 0 이후에도 weak_ptr가 인라인 블록을 붙잡는 상태 검증
struct HeavySlab {
    std::array<std::byte, 65536> inline_buf{};
};

inline bool check_weak_retention_lifecycle() {
    std::weak_ptr<HeavySlab> observer;
    {
        auto slab = std::make_shared<HeavySlab>(); // 제어 블록 + 64 KiB 단일 블록 할당
        observer = slab;
    } // Strong == 0 -> ~HeavySlab() 완료, 단 observer 생존 중에는 64 KiB 블록 미반환
    const bool expired_while_pinned = observer.expired();
    observer.reset(); // Weak == 0 도달 시점에 비로소 힙 청크 전체 반환
    return expired_while_pinned;
}
```

---

<a id="weak-ptr-lock-and-enable-shared-from-this"></a>
### `4.0` 순환 참조 누수 타파와 `std::weak_ptr::lock()` 승격 원자성: `expired()` TOCTOU 금지와 `enable_shared_from_this` 이중 제어 블록 크래시 차단

참조 카운팅의 고전적 맹점은 **순환 참조(Reference Cycle)**입니다. 예를 들어 채팅방 `Room`이 `vector<shared_ptr<Session>>`을 쥐고 각 `Session`도 역으로 `shared_ptr<Room>`을 쥐면, 외부 맵에서 둘을 모두 지워도 서로가 상대의 Strong Count를 `1`로 지탱해 소멸자가 영원히 호출되지 않습니다. 이를 막으려면 소유권 그래프를 **방향 비순환 그래프(DAG)**로 설계해 상위->하위 주 소유선만 `unique_ptr`/`shared_ptr`로 두고, 하위->상위 역참조·타이머·캐시처럼 **수명 연장 권한 없이 생존 시에만 임시 접근하는 관찰 경로는 모두 `std::weak_ptr<T>`로 선언**해야 합니다. `weak_ptr`는 Weak Count만 올리며 `*`나 `->` 역참조 연산자를 아예 제공하지 않습니다.

멀티스레드 환경에서 `weak_ptr`를 다룰 때 절대 범해서는 안 되는 실수가 **`if (!wp.expired()) { auto sp = wp.lock(); sp->run(); }` 형태의 TOCTOU(Time-Of-Check to Time-Of-Use) 버그**입니다.

```text
스레드 A (타이머 워커)                      스레드 B (세션 종료 스레드)
-----------------------------------------   -----------------------------------------
t0: if (!wp.expired()) // Strong==1 통과!
                                            t1: last_sp.reset(); // Strong 1->0, 객체 파괴!
t2: auto sp = wp.lock(); // nullptr 반환!
t3: sp->send_ping();     // nullptr 역참조 -> 즉시 SIGSEGV 크래시!
```

`expired()`가 `false`를 반환한 직후 다음 줄 사이에 다른 스레드가 마지막 `shared_ptr`를 파괴하면 `wp.lock()`은 `nullptr`을 반환합니다. 따라서 항상 **`if (auto sp = wp.lock())` 단일 조건부 원자적 승격**으로만 접근해야 합니다. 제어 블록 내부에서 `lock()`은 이미 `0`이 된 카운트를 되살리는 참사를 막기 위해 단순 `fetch_add` 대신 **`compare_exchange_weak` CAS 루프**를 수행합니다. Strong Count가 `0`이면 즉시 `nullptr`을 돌려주고, `0`보다 클 때만 원자적으로 `+1` 승격에 성공해 스택 로컬 `sp`를 생성하므로 `if` 블록이 끝날 때까지 객체의 생존이 보장됩니다.

또 하나의 치명적 크래시는 멤버 함수 안에서 자기 자신을 비동기 콜백에 넘기려다 **`std::shared_ptr<Session>(this)`를 직접 만들어 발생하는 이중 제어 블록 Double-Free**입니다. 원시 포인터 `this`는 바깥에 이미 존재하는 제어 블록 #1을 알지 못하므로, `shared_ptr(this)`를 호출하는 순간 **별도의 두 번째 제어 블록 #2**가 생성됩니다. 두 제어 블록이 차례로 `0`이 될 때 동일 주소에 `delete`가 두 번 실행되어 힙이 파괴됩니다([`languages/c.md`](./c.md) `6.5절`).

해결책은 **`public std::enable_shared_from_this<Session>`** 상속입니다. 이 기저 클래스는 내부에 `weak_this_` 멤버를 두며, 바깥에서 최초 `shared_ptr`(`make_shared`)가 생성될 때 제어 블록 #1을 `weak_this_`에 자동 연결해 두었다가 `shared_from_this()` / `weak_from_this()` 호출 시 동일 제어 블록을 공유하게 해 줍니다. 이때 세 가지 주의점을 반드시 지켜야 합니다.

1. **생성자 내부 호출 금지 (`std::bad_weak_ptr`):** 생성자 본문이 도는 동안에는 아직 바깥 `shared_ptr`가 완성되기 전이라 `weak_this_`가 비어 있어 `shared_from_this()` 호출 시 즉시 `std::bad_weak_ptr` 예외가 터집니다. 스택 객체 생성이나 생성자 오용을 막으려면 **생성자를 숨기고 `static shared_ptr<Session> create(...)` 정적 팩토리**를 강제합니다.
2. **반드시 `public` 상속:** `public`을 생략해 `private` 상속이 되면 `shared_ptr` 생성자가 기저 클래스에 접근하지 못해 `weak_this_` 초기화가 누락되고 런타임에 `std::bad_weak_ptr`로 죽습니다.
3. **비동기 타이머에는 `weak_from_this()` 캡처:** 유휴 타이머 람다에 `shared_from_this()`를 캡처하면 연결 종료 후에도 타이머 만료까지 세션이 살아남으므로 `[weak_self = weak_from_this()]`로 캡처한 뒤 `lock()`으로 승격합니다.

```cpp
#include <cstdint>
#include <functional>
#include <memory>

class AsyncSession : public std::enable_shared_from_this<AsyncSession> {
    struct PrivateTag {};

public:
    explicit AsyncSession(PrivateTag, std::uint64_t id) noexcept : id_(id) {}

    [[nodiscard]] static std::shared_ptr<AsyncSession> create(std::uint64_t id) {
        return std::make_shared<AsyncSession>(PrivateTag{}, id);
    }

    [[nodiscard]] std::function<bool()> make_ping_callback() noexcept {
        return [weak_self = weak_from_this()]() noexcept -> bool {
            // expired() 선검사 금지 -> 단일 lock() CAS 승격으로만 수명 고정
            if (auto self = weak_self.lock()) {
                ++self->ping_count_;
                return true;
            }
            return false;
        };
    }

    [[nodiscard]] std::uint64_t ping_count() const noexcept { return ping_count_; }

private:
    std::uint64_t id_{0};
    std::uint64_t ping_count_{0};
};
```

---

<a id="reentrancy-callback-uaf-and-snapshot-defense"></a>
### `4.4` 실전 수명 재진입(Re-entrancy) 장애 해부: 이벤트 루프·세션 레지스트리 콜백 중 자기 삭제로 터지는 `Session*` Use-After-Free와 스냅샷/`shared_ptr` 방어

C++ 네트워크 서버(`epoll`/`kqueue` 리액터, 채팅·게임 브로커) 현장에서 가장 자주 터지는 Use-After-Free 1순위는 멀티스레드 경합이 아니라 **단일 스레드 이벤트 루프의 콜백 재진입(Re-entrancy)**입니다. 뮤텍스도 데이터 레이스도 없는 단일 스레드 코드가 어떻게 스스로 힙을 폭파하는지 타임라인을 추적해 보겠습니다.

단일 스레드 리액터가 `unordered_map<int, unique_ptr<Connection>> conns_`를 관리합니다. `fd = 10` 소켓 버퍼에 `["HELLO", "QUIT", "PING"]` 세 줄이 한 번에 수신되어, 디스패처가 `Connection* conn = conns_[10].get();`을 꺼내고 `for (const auto& line : conn->inbox)` 루프를 돌며 상위 핸들러 `on_line(fd, line)`을 호출합니다.

```text
호출 프레임 1: Reactor::dispatch(fd = 10)
  ├─ Connection* conn = conns_[10].get();
  ├─ 1회차 ("HELLO") -> on_line(10, "HELLO") 정상 복귀
  ├─ 2회차 ("QUIT")  -> on_line(10, "QUIT") 호출 ──┐
  │    호출 프레임 2: App::on_line -> reactor.disconnect(10) 재진입!
  │      └─ conns_.erase(10) -> unique_ptr 파괴 -> delete conn 즉시 해제!
  ├─ <────────────────────── 콜백 복귀 ────────────┘
  └─ 3회차 진입 / conn->inbox 반복자 증가 순간 => ASan: heap-use-after-free 폭발!
```

하위 프레임(`dispatch`)이 스택 아래에서 여전히 원시 `conn`과 `conn->inbox` 반복자를 쥐고 있는데, 상위 콜백(`on_line`)이 재진입해 컨테이너의 소유권 루트(`conns_[10]`)를 지워 버렸기 때문에 콜백에서 돌아오자마자 해제된 힙을 읽게 됩니다.

여기에 멀티스레드 보호용 `std::mutex mtx_`까지 더해지면 **자기 교착(Self-Deadlock) 대 Use-After-Free의 딜레마**가 발생합니다.

1. **락을 쥔 채 콜백을 부르면:** 콜백 내부의 재진입 `disconnect(fd)`가 같은 스레드에서 이미 잠긴 비재귀 `mtx_`를 다시 잠그려다 즉시 **자기 교착(Self-Deadlock)**에 빠집니다.
2. **락 안에서 원시 `Session*`만 꺼내고 락을 풀면:** 재진입 `disconnect(fd)`나 타 워커 스레드의 종료 호출이 `sessions_.erase(fd)`를 실행하는 순간 그대로 **Use-After-Free**가 터집니다.

이 딜레마를 완결 방어하는 실무 정석은 **① 락 내부에서 `shared_ptr<Session>` 수명 핀과 처리할 데이터 스냅샷(`std::move`)만 지역 변수로 확보한 뒤 콜백 호출 전에 락을 먼저 해제**하고, **② 물리적 메모리 수명과 논리적 연결 상태(`closed`)를 분리해 매 단계 재확인**하는 것입니다.

* **선행 락 해제와 물리 수명 고정:** 짧은 락 구간 안에서 `shared_ptr<Session> pin = it->second;`로 로컬 참조 카운트를 확보하고, 수신 큐를 지역 벡터 `batch = std::move(pin->inbox);`로 옮긴 직후 **`pin->inbox.clear();`로 moved-from 벡터를 빈 상태로 확정**합니다. 그다음 락을 먼저 풀고 콜백 루프를 돌면 재진입 `disconnect(fd)`가 와도 데드락 없이 맵에서 제거되며, 스택의 `pin`이 함수 종료 시까지 물리 메모리를 지켜 줍니다.
* **논리적 종료 상태(`is_closed()`) 매 줄 재검증:** 물리 메모리가 살아 있더라도 2회차 `"QUIT"`에서 끊긴 세션에 뒤따르는 `"PING"` 유령 줄을 계속 실행하면 비즈니스 상태가 오염됩니다. `disconnect()`에서 `closed = true`를 기록하고 루프 매 단계마다 `if (pin->is_closed()) break;`로 즉시 탈출해야 합니다. (원자 카운팅조차 피해야 하는 단일 스레드 전용 리액터라면 `unique_ptr`를 유지하되 삭제 요청 시 `closing = true` 마킹 후 `pending_close_` 큐에 모아 이벤트 틱 끝에서 일괄 `erase`하는 **지연 삭제 패턴**을 씁니다.)

```cpp
#include <atomic>
#include <cstddef>
#include <functional>
#include <memory>
#include <mutex>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

class SafeSessionRegistry {
public:
    struct Session {
        int fd{-1};
        std::string user;
        std::vector<std::string> inbox;
        std::atomic<bool> closed{false};

        Session(int fd_val, std::string u) : fd(fd_val), user(std::move(u)) {}
        [[nodiscard]] bool is_closed() const noexcept {
            return closed.load(std::memory_order_acquire);
        }
    };

    using LineHandler = std::function<void(Session&, const std::string&)>;

    void register_session(int fd, std::string user) {
        std::lock_guard<std::mutex> lk(mtx_);
        sessions_[fd] = std::make_shared<Session>(fd, std::move(user));
    }

    void enqueue_line(int fd, std::string line) {
        std::lock_guard<std::mutex> lk(mtx_);
        if (auto it = sessions_.find(fd); it != sessions_.end() && !it->second->is_closed()) {
            it->second->inbox.push_back(std::move(line));
        }
    }

    void disconnect(int fd) {
        std::shared_ptr<Session> dying;
        {
            std::lock_guard<std::mutex> lk(mtx_);
            auto it = sessions_.find(fd);
            if (it == sessions_.end()) return;
            it->second->closed.store(true, std::memory_order_release);
            dying = std::move(it->second);
            sessions_.erase(it);
        } // 락 해제 후 임계 구역 바깥에서 dying 참조 카운트 감소 처리
    }

    std::size_t dispatch_lines_safe(int fd, const LineHandler& handler) {
        std::shared_ptr<Session> pin;
        std::vector<std::string> batch;
        {
            std::lock_guard<std::mutex> lk(mtx_);
            auto it = sessions_.find(fd);
            if (it == sessions_.end() || it->second->is_closed()) return 0;
            pin = it->second;                // 1. 콜백 종료까지 물리 수명 보장
            batch = std::move(pin->inbox);   // 2. 수신 큐 로컬 스냅샷 분리
            pin->inbox.clear();              // moved-from 미지정 상태 초기화
        } // 3. 콜백 호출 전 선행 unlock -> 재진입 disconnect() 자기 교착 차단

        std::size_t processed = 0;
        for (const auto& line : batch) {
            if (pin->is_closed()) break;     // 4. QUIT 이후 후속 유령 줄 실행 차단
            if (handler) handler(*pin, line);
            ++processed;
        }
        return processed;
    }

private:
    mutable std::mutex mtx_;
    std::unordered_map<int, std::shared_ptr<Session>> sessions_;
};
```

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`unique_ptr`과 Deleter** | 복사 삭제, 이동 전용, EBO(`[[no_unique_address]]`)로 무상태 삭제자 `0B` 압축 | 함수 포인터(`16B`)·`std::function`(`32B+`) 삭제자로 핸들 배열 비대화, POSIX `0`번 FD 오판 | 무상태 람다/함수 객체 삭제자로 `8B` 유지, 비소유 인자는 `T*`/`T&`, FD는 `-1` 센티넬 `UniqueFd` 분리 |
| **`shared_ptr` 스레드 경계** | `Stored Ptr`(`8B`) + `Control Block Ptr`(`8B`), 제어 블록 카운트 증감만 원자적 | 대상 `*sp` 무잠금 변이 레이스, **동일 단일 `shared_ptr` 변수** 읽기·재대입 동시 수행 시 `16B` Torn Read UAF | `*sp` 별도 동기화, 단일 공유 슬롯 교체는 뮤텍스 또는 `std::atomic<std::shared_ptr<T>>` 사용 |
| **`make_shared` vs `weak_ptr`** | 제어 블록과 `T` 인라인 저장소를 **단일 연속 힙 블록**에 융합 할당 | Strong `== 0`(`~T()` 완료) 뒤에도 미정리 `weak_ptr` 하나 때문에 대용량 `T` 블록 전체 힙 잔류(OOM) | 거대 인라인 객체 + 장기 `weak_ptr` 구조는 분리 할당 검토 및 만료 `weak_ptr` 주기적 Sweep |
| **`weak_ptr`·`shared_from_this`** | `lock()`이 CAS 루프로 조건부 승격, `enable_shared_from_this`가 `weak_this_` 연결 | `if (!wp.expired()) wp.lock()->f()` TOCTOU 널 역참조, `shared_ptr(this)` 이중 제어 블록 Double-Free | 항상 `if (auto sp = wp.lock())` 단일 승격, `public` 상속 + `private` 생성자 정적 팩토리 + `weak_from_this()` |
| **콜백 재진입(Re-entrancy)** | 디스패치 루프 도중 상위 콜백이 재진입 `disconnect`/`erase`로 소유권 루트 제거 | 락 유지 채 콜백 시 **자기 교착(Self-Deadlock)**, 락 해제 후 원시 `Session*` 순회 시 **즉시 Use-After-Free** | 락 안에서 로컬 `shared_ptr` 핀 + 큐 `std::move`/`clear()` 후 **선행 unlock**, 매 줄 `is_closed()` 재확인 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `std::shared_ptr`는 참조 카운트가 원자적이니 멀티스레드에서 락 없이 전역 `shared_ptr` 설정 객체를 읽고 교체해도 안전한가요?**
>   **A.** 아닙니다, 제어 블록의 카운트 증감만 원자적일 뿐 동일한 단일 `shared_ptr` 변수(`16B` 두 포인터) 자체를 읽는 동시에 재대입하면 두 포인터가 찢어져 읽히는 데이터 레이스 UB가 발생하므로 뮤텍스나 `std::atomic<std::shared_ptr<T>>`로 보호해야 합니다.
> * **Q. `std::make_shared<T>`가 직접 `new`를 넘기는 것보다 항상 유리한가요?**
>   **A.** 할당을 1회로 줄이고 캐시 지역성을 높여 대개 유리하지만, 제어 블록과 객체 공간이 한 청크로 묶이므로 모든 `shared_ptr`가 죽은 뒤에도 살아남은 `weak_ptr`가 하나라도 있으면 대용량 객체 메모리가 반환되지 못하는 트레이드오프가 있습니다.
> * **Q. `enable_shared_from_this` 상속 클래스의 생성자 안에서 `shared_from_this()`를 부르면 어떻게 되나요?**
>   **A.** 생성자 실행 중에는 바깥 `shared_ptr`가 아직 완성되지 않아 내부 `weak_this_`가 비어 있으므로 즉시 `std::bad_weak_ptr` 예외가 던져지며, 이를 막기 위해 생성자를 숨기고 `create()` 정적 팩토리로 생성을 강제합니다.
> * **Q. 스레드가 하나뿐인 이벤트 루프 서버에서도 Use-After-Free가 왜 터지나요?**
>   **A.** 디스패처가 원시 `Connection*`를 쥐고 수신 줄 루프를 도는 도중 상위 콜백이 재진입으로 연결을 `erase`(`delete`)하면 복귀 직후 해제된 메모리를 읽게 되므로, 로컬 `shared_ptr`·배치 스냅샷 분리나 지연 삭제 큐(`pending_close_`)가 필수입니다.

---

# Part 2. 객체 메모리 레이아웃·다형성과 컴파일 타임 제네릭 아키텍처

## 구획 4. 객체 메모리 레이아웃, 동적 다형성(`vtable`/`vptr`), 비가상 인터페이스와 정적 다형성 (`4.7 → 5.9`)

---

<a id="trivial-standard-layout-no-unique-address"></a>
### `4.7` [Bridge 3] C 구조체 호환성 경계: Trivial · Standard-Layout 조건, `[[no_unique_address]]`, 파생 클래스 서브오브젝트 배치

C에서 구조체는 선언 순서와 정렬 규칙만으로 바이트 오프셋이 결정되어 `memcpy` 복사와 소켓 직렬화가 자연스러웠습니다(C 구조체의 기본 정렬·패딩 규칙은 [`languages/c.md`](./c.md) `2.9절`을 참조합니다). C++에서 `struct`와 `class`의 문법적 차이는 오직 **기본 멤버·상속 접근 지정자가 `public`이냐 `private`이냐**뿐이며 물리적 메모리 차이는 전혀 없습니다. 진짜 경계는 클래스 내부에 어떤 C++ 추상화 요소가 포함되었는가에서 갈립니다. 과거 C++98의 모호했던 POD 개념은 현대 C++에서 **바이트 복사의 적법성(`TriviallyCopyable`)**과 **메모리 배치의 C 호환성(`StandardLayout`)**이라는 직교하는 두 축으로 분리되었습니다.

| 검증 특성(`type_traits`) | 물리적 보장 내용과 허용 연산 | 조건을 깨뜨리는 대표 원인 | 대표 반례(한쪽만 참인 경우) |
| :--- | :--- | :--- | :--- |
| **`std::is_trivially_copyable_v<T>`** | 수명·복사 동작에 부수효과가 없어 `std::memcpy`, `std::memmove`, `std::bit_cast` 바이트 복사가 합법입니다. | 사용자 정의 복사·이동 연산자나 소멸자(`~T()`), `virtual` 함수·상속, 비-자명 멤버(`std::string` 등) 포함 시 깨집니다. | `public`과 `private` 멤버가 섞여 `StandardLayout`이 깨져도, 복사·소멸이 `= default`이면 바이트 복사는 합법입니다. |
| **`std::is_standard_layout_v<T>`** | 멤버 배치가 C 구조체 ABI와 일치하며, `offsetof` 사용과 첫 비정적 멤버와의 `reinterpret_cast` 상호 변환이 합법입니다. | 비정적 멤버 간 **접근 지정자 혼용(`public` + `private`)**, 참조 멤버(`T&`), `virtual` 함수·상속, **두 개 이상 계층에 비정적 멤버 분산** 시 깨집니다. | 사용자 정의 소멸자(`~Packet()`)를 작성해도 멤버 접근 지정자가 통일되어 있으면 `StandardLayout`은 참이나 `memcpy`는 즉시 UB입니다. |

네트워크 패킷 헤더나 IPC 공유 메모리 레코드처럼 외부 바이너리 규격과 맞닿는 구조체는 한쪽 조건만 만족해서는 안전하지 않습니다. `StandardLayout`만 참인 객체를 `memcpy`하면 이중 해제가 터지고, `TriviallyCopyable`만 참인 객체는 접근 지정자 그룹별 재배치로 C 파서와 오프셋이 어긋날 수 있으므로 반드시 두 특성을 함께 `static_assert`로 잠가야 합니다.

두 번째 핵심 경계는 **빈 클래스의 크기**입니다. 비정적 멤버가 없는 `struct Empty {};`의 `sizeof(Empty)`는 `0`이 아니라 **최소 `1B`**입니다. 서로 다른 두 완전 객체(`Empty a, b;`나 배열 원소)가 반드시 **고유한 메모리 주소(`&a != &b`)**를 가져야 포인터 산술과 반복자 순회가 성립하기 때문입니다. 문제는 상태 없는 커스텀 할당자(`Allocator`), 비교자, 스마트 포인터 `Deleter`를 데이터 멤버로 품을 때입니다. `8B` 포인터 옆에 `1B` 빈 정책 멤버를 두면 정렬 패딩까지 합쳐 객체 크기가 **`8B`에서 `16B`로 두 배 팽창**합니다. 과거에는 빈 기반 클래스에만 `0B` 중첩을 허용하는 EBO(Empty Base Optimization) 상속 트릭을 썼으나 `final` 타입은 상속할 수 없었습니다. C++20 표준 속성 **`[[no_unique_address]]`**를 데이터 멤버에 붙이면 상속 없이도 인접 패딩 공간에 겹쳐 배치되어 **오버헤드 `0B`**를 달성합니다(단, 동일 타입 빈 멤버 두 개가 나란히 오면 주소 구분을 위해 최소 `1B`가 유지됩니다).

한편 `virtual`이 없는 단일 상속(`struct TcpFrame : FrameHeader`)에서는 파생 객체 시작점(`offset 0`)에 기반 클래스 서브오브젝트가 놓이고 그 직후에 파생 멤버가 연속 배치됩니다. 단일 상속 업캐스팅(`FrameHeader* h = &frame;`)이 포인터 주소 연산 `0회`(무변환 동일 주소)로 성립하는 물리적 근거입니다. 단, 기반·파생 **양쪽 모두에 비정적 데이터 멤버가 있으면** 끝부분 패딩(Tail Padding) 재활용 규칙 차이 때문에 `std::is_standard_layout_v`는 `false`가 됩니다.

```cpp
#include <cstddef>
#include <cstdint>
#include <type_traits>

// 1. C 호환 바이너리 프로토콜 헤더: 두 축을 모두 static_assert로 방어
struct WireHeader {
    std::uint32_t magic;
    std::uint16_t payload_len;
    std::uint16_t flags;
};
static_assert(std::is_trivially_copyable_v<WireHeader>);
static_assert(std::is_standard_layout_v<WireHeader>);
static_assert(offsetof(WireHeader, payload_len) == 4);

// 2. 접근 지정자 혼용: TriviallyCopyable은 유지되나 Standard-Layout은 깨짐
class MixedAccess {
public:
    std::uint32_t id = 0;
private:
    std::uint32_t token_ = 0;
public:
    std::uint32_t token() const noexcept { return token_; }
};
static_assert(std::is_trivially_copyable_v<MixedAccess>);
static_assert(!std::is_standard_layout_v<MixedAccess>);

// 3. 빈 정책 객체 1B 법칙과 C++20 [[no_unique_address]] 0B 최적화
struct StatelessDeleter {
    void operator()(int* p) const noexcept { delete p; }
};
static_assert(sizeof(StatelessDeleter) == 1);

struct BloatedPtr {
    int* ptr;
    StatelessDeleter deleter; // 1B + 7B 패딩 -> 16B
};
struct CompactPtr {
    int* ptr;
    [[no_unique_address]] StatelessDeleter deleter; // 0B 압축 -> 8B
};
static_assert(sizeof(BloatedPtr) == 16);
static_assert(sizeof(CompactPtr) == sizeof(int*));

// 4. 단일 상속 시 비정적 멤버 분산 여부에 따른 Standard-Layout 경계
struct EmptyBase {};
struct LayoutKept : EmptyBase { std::uint64_t seq; };
struct LayoutBroken : WireHeader { std::uint64_t crc; };
static_assert(std::is_standard_layout_v<LayoutKept>);
static_assert(!std::is_standard_layout_v<LayoutBroken>);
```

---

<a id="vptr-vtable-dispatch-and-virtual-destructor"></a>
### `5.1` 동적 다형성의 물리적 비용: `vptr`·`vtable` 간접 점프, 생성자·소멸자 내 `virtual` 호출 정적 바인딩 이유, 가상 소멸자 필수 규칙

클래스에 `virtual` 함수가 단 하나라도 들어가는 순간 두 가지 물리적 변화가 발생합니다. 첫째, **모든 인스턴스의 최상단(`offset 0`)에 숨겨진 가상 테이블 포인터 `vptr`(`64비트` 기준 `8B`)이 추가**됩니다. `float x, y;`만 가진 `8B` 구조체에 `virtual` 메서드 하나를 넣으면 인스턴스마다 `vptr(8B)`이 붙어 `16B`로 **2배 팽창**하며, `TriviallyCopyable`과 `StandardLayout` 자격도 상실합니다. 수백만 개의 객체를 배열로 다룰 때 `64B` 캐시 라인당 적재량이 절반으로 줄어드는 직접적 원인입니다. 둘째, **프로세스 읽기 전용 영역(`.rodata`)에 클래스당 하나씩 함수 포인터 배열인 `vtable`이 생성**되어 오버라이드 함수 주소들과 RTTI(`type_info`)·오프셋 메타데이터를 보관합니다.

가상 함수 호출의 진짜 성능 병목은 흔히 알려진 "포인터 역참조 2번" 자체보다 그로 인한 연쇄 효과에 있습니다. 단일 타입만 반복 호출될 때는 하드웨어 간접 분기 예측기(BTB)가 주소를 예측해 수 사이클에 끝나지만, 실무 다형 컬렉션에서는 세 가지 비용이 겹칩니다.

1. **컴파일러 인라이닝 차단:** 호출 대상을 컴파일 타임에 확정하지 못하면(비가상화 실패 시), 한 줄짜리 접근자조차 함수 호출 규약을 거쳐야 하고 루프 불변 코드 이동·자동 벡터화(SIMD) 같은 후속 최적화가 봉쇄됩니다.
2. **분기 예측 실패와 캐시 미스 중첩:** `std::vector<std::unique_ptr<Actor>>`에 서로 다른 파생 객체들이 무작위로 섞여 있으면, 개별 힙 객체를 쫓아가는 포인터 체이싱에서 데이터 캐시 미스가 나고 매 원소마다 `vtable`과 타깃 코드 주소가 바뀌어 간접 분기 예측 실패와 명령어 캐시 미스가 겹칩니다(CPU L1 명령어·데이터 캐시 지연 위계는 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#latency-hierarchy-and-ilp) `0.0절·0.8절`을 참조합니다).
3. **`final`을 통한 비가상화(Devirtualization):** 더 이상 파생되지 않는 말단 클래스(`class FileSink final : public Sink`)나 오버라이드 함수에 `final`을 명시하면, 컴파일러가 해당 정적 타입 문맥에서 `vtable` 조회를 제거하고 정적 호출·인라이닝으로 복원합니다.

수명주기와 관련된 두 가지 핵심 면접 질문 역시 `vptr`의 물리적 상태 전이로 정확히 해부됩니다.

첫째, **왜 기반 클래스 생성자·소멸자 내부에서 `virtual` 함수를 호출하면 파생 클래스 오버라이드가 실행되지 않고 현재 계층 버전으로 고정될까요?** 파생 객체 생성 순서는 **① `Base` 생성자 → ② `Derived` 멤버 초기화 → ③ `Derived` 생성자 본문**입니다. `Base` 생성자 실행 시점에는 `Derived`의 멤버들이 아직 초기화 전인 원시 메모리이므로, 만약 `Derived` 오버라이드로 점프한다면 초기화되지 않은 멤버를 읽는 치명적인 UB가 터집니다. 이를 막기 위해 런타임은 생성·소멸 단계마다 **`vptr`을 현재 실행 중인 클래스의 `vtable`로 단계별 교체**합니다. `Base` 생성 중에는 `vptr`이 `Base`의 `vtable`을 가리키고, `Base` 생성 완료 직후에야 `Derived`의 `vtable`로 바뀝니다. 소멸 역시 역순(`~Derived()` 종료 직후 `~Base()` 진입 시 `Base`용 `vtable`로 강등)이므로 생성자·소멸자 내 가상 호출은 절대 파생 계층으로 내려가지 않습니다.

둘째, **`Base*`로 파생 객체를 `delete`할 때 `virtual ~Base()`가 없으면 왜 즉시 Undefined Behavior가 발생할까요?** 비가상 소멸자 상태에서는 정적 타입인 `~Base()`만 호출되고 `~Derived()`가 생략되어 파생 리소스가 누수될 뿐 아니라, 크기 기반 할당 해제(`operator delete(void*, std::size_t)`)에 `sizeof(Derived)` 대신 잘못된 `sizeof(Base)`가 전달되어 힙 메타데이터가 파손됩니다. 따라서 다형 기반 클래스 소멸자는 반드시 **`public virtual`(`virtual ~Base() = default;`)**로 선언하거나, 외부 다형 `delete`가 불필요한 비소유 인터페이스라면 **`protected` 비가상(`protected: ~TickListener() = default;`)**으로 선언해 외부 `delete` 호출 자체를 컴파일 에러로 차단해야 합니다.

```cpp
#include <cstdint>
#include <memory>

// 1. virtual 추가 시 vptr(8B) 유입으로 소형 구조체 크기가 8B -> 16B로 2배 팽창
struct PlainPoint { float x; float y; };
struct PolyPoint {
    float x;
    float y;
    virtual ~PolyPoint() = default;
};
static_assert(sizeof(PlainPoint) == 8);
static_assert(sizeof(PolyPoint) == 16);

// 2. 생성자 단계별 vptr 정적 고정 확인 및 public virtual 소멸자 규칙
class TelemetrySink {
public:
    TelemetrySink() : boot_stage_(stage_id()) {} // Base::stage_id() = 1로 고정 호출
    virtual ~TelemetrySink() = default;

    virtual int stage_id() const noexcept { return 1; }
    int boot_stage() const noexcept { return boot_stage_; }
private:
    int boot_stage_;
};

class FileSink final : public TelemetrySink { // final: 비가상화 최적화 유도
public:
    int stage_id() const noexcept override { return 2; }
};

// 3. 비소유 인터페이스 대안: protected 비가상 소멸자로 외부 delete 원천 차단
class TickListener {
public:
    virtual void on_tick(std::uint64_t ts) = 0;
protected:
    ~TickListener() = default;
};

inline int verify_vptr_stages() {
    std::unique_ptr<TelemetrySink> sink = std::make_unique<FileSink>();
    return sink->boot_stage() * 10 + sink->stage_id(); // 12 반환 후 안전하게 다형 소멸
}
```

---

<a id="object-slicing-multiple-inheritance-and-nvi"></a>
### `5.5` 객체 슬라이싱(Object Slicing), 다중 상속 `this` 포인터 오프셋 조정(Thunk), 비가상 인터페이스(NVI) 패턴을 통한 불변식 강제

C++의 변수와 컨테이너는 기본적으로 참조가 아닌 **값 시맨틱**으로 동작하므로, 다형 파생 객체를 `void process(Base b)`나 `std::vector<Base>`처럼 값으로 복사하는 순간 **객체 슬라이싱(Object Slicing)** 장애가 터집니다. `Base`의 복사 생성자가 `sizeof(Base)` 바이트만 확보하면서 파생 클래스 고유 멤버들이 물리적으로 잘려 나가고, 새 복사본의 **`vptr`까지 `Base`의 `vtable`로 덮어써져** 다형성이 증발합니다. 더 위험한 경우로 `Base& ref = d1; ref = d2;`처럼 참조에 대입하면 비가상 `Base::operator=`가 `d1`의 기반 멤버 절반만 `d2`로 덮어써 불변식이 깨진 반쪽짜리 객체를 만듭니다. 따라서 다형 기반 클래스에서는 복사·이동 생성자와 대입 연산자 4종을 **`= delete`로 명시 삭제**하거나(필요 시 `virtual clone()` 제공) **`protected`로 감추어** 슬라이싱을 컴파일 타임에 봉쇄해야 합니다.

다중 상속(`class MediaAsset : public Identifiable, public Serializable`)에서는 포인터 주소 자체의 물리적 의미가 달라집니다. 인스턴스 내부 메모리에 **`[Identifiable 서브오브젝트(offset 0)]`** 뒤에 **`[Serializable 서브오브젝트(offset +16B)]`**가 차례로 놓이기 때문입니다.

`MediaAsset asset;`에 대해 `Identifiable* pa = &asset;`는 시작 주소를 담지만, **`Serializable* pb = &asset;`는 컴파일러가 암묵적으로 `+16B` 오프셋을 더한 주소**를 가집니다. 같은 객체를 가리켜도 두 포인터의 숫자 주소값이 다릅니다(`pb == &asset` 비교 시에는 컴파일러가 오프셋을 보정해 `true`가 됩니다). 또한 `pb->schema_version()`처럼 두 번째 기반 포인터로 오버라이드 함수를 호출할 때, 전달된 `this`(`+16B`)를 `MediaAsset` 시작 주소(`offset 0`)로 되돌리기 위해 컴파일러는 두 번째 `vtable` 슬롯에 **`this -= 16` 보정 후 본문으로 점프하는 어셈블리 코드 조각(Thunk)**을 배치합니다.

이 원리 때문에 다중 상속 계층에서 **`reinterpret_cast`나 정적 타입이 어긋난 `void*` 왕복 캐스팅은 치명적인 메모리 파괴를 부릅니다.** `MediaAsset*`를 `void*`로 넘겼다가 `static_cast<Serializable*>(void_ptr)`로 꺼내면 `+16B` 오프셋 조정이 생략되어 `Identifiable`의 `vptr`을 `Serializable`의 `vptr`로 오독하고 즉시 크래시합니다. 계층 간 변환은 반드시 오프셋을 계산하는 `static_cast`/`dynamic_cast`를 써야 하며, `void*` 경계를 건널 때는 넣을 때와 꺼낼 때의 정적 포인터 타입을 일치시켜야 합니다. 한편 다이아몬드 상속에서 공통 기반 중복을 막는 `virtual` 상속은 공유 서브오브젝트 위치까지 `vtable` 내 `vbase_offset` 간접 참조로 찾아가며 최하위 파생 클래스가 최상위 생성자를 직접 호출해야 하므로, 실무에서는 상태 없는 순수 인터페이스만 다중 상속하는 것이 정석입니다.

나아가 상속 계층의 도메인 불변식을 지키는 핵심 아키텍처가 **NVI(Non-Virtual Interface) 패턴**입니다. `public virtual` 메서드를 그대로 노출하면 모든 파생 클래스가 뮤텍스 잠금, 사전 입력 검증, 계측, 사후 불변식 검사를 중복 작성해야 하며 한 곳이라도 누락되면 시스템 안전성이 무너집니다. NVI는 **공개(`public`) 메서드를 비가상(`non-virtual`)으로 고정**해 공통 선행·후행 절차를 한곳에서 강제하고, 실제 커스터마이징 확장점만 **`private virtual` 함수**로 분리합니다. 파생 클래스는 `private virtual` 훅을 오버라이드할 수는 있어도 직접 호출할 수는 없어 파생 클래스의 불변식 검증 우회 경로를 막습니다.

```cpp
#include <cstdint>
#include <mutex>
#include <stdexcept>

// 1. 다중 상속 레이아웃과 두 번째 기반 포인터 업캐스팅 시 this 오프셋 이동 검증
class Identifiable {
public:
    virtual ~Identifiable() = default;
    virtual std::uint64_t id() const noexcept { return id_; }
private:
    std::uint64_t id_ = 100;
};

class Serializable {
public:
    virtual ~Serializable() = default;
    std::uint64_t format_tag() const noexcept { return format_tag_; }
    virtual std::uint32_t schema_version() const noexcept = 0;
private:
    std::uint64_t format_tag_ = 1;
};

class MediaAsset final : public Identifiable, public Serializable {
public:
    std::uint32_t schema_version() const noexcept override {
        // pb 경유 호출 시 Thunk가 this를 -16B 보정하므로 id()와 고유 멤버에 안전 접근
        return static_cast<std::uint32_t>(id() + format_tag() + patch_ver_);
    }
private:
    std::uint32_t patch_ver_ = 2;
};

inline bool verify_pointer_thunk() noexcept {
    MediaAsset asset;
    Identifiable* pa = &asset;
    Serializable* pb = &asset; // +sizeof(Identifiable) 만큼 주소 오프셋 이동

    void* raw = pb; // void* 왕복 시 넣은 정적 타입(Serializable*) 그대로 복원해야 안전
    auto* restored = static_cast<Serializable*>(raw);
    return (reinterpret_cast<std::uintptr_t>(pa) != reinterpret_cast<std::uintptr_t>(pb)) &&
           (restored->schema_version() == 103U);
}

// 2. 객체 슬라이싱 차단(= delete) + NVI 패턴을 통한 락·사전/사후 불변식 강제
class CommandExecutor {
public:
    CommandExecutor() = default;
    virtual ~CommandExecutor() = default;

    CommandExecutor(const CommandExecutor&) = delete;
    CommandExecutor& operator=(const CommandExecutor&) = delete;
    CommandExecutor(CommandExecutor&&) = delete;
    CommandExecutor& operator=(CommandExecutor&&) = delete;

    // 공개 비가상 인터페이스: 락 획득, 입력 검증, 사후 상태 검사를 단일 지점에서 통제
    std::int64_t execute(std::int64_t payload_bytes) {
        if (payload_bytes <= 0) {
            throw std::invalid_argument("입력 크기는 양수여야 합니다.");
        }
        std::scoped_lock lock(mtx_);
        const std::int64_t committed = do_execute(payload_bytes);
        if (committed < payload_bytes) {
            throw std::logic_error("사후 불변식 위반: 부분 기록이 감지되었습니다.");
        }
        run_count_ += 1;
        return committed;
    }

    std::uint64_t run_count() const noexcept { return run_count_; }

private:
    virtual std::int64_t do_execute(std::int64_t payload_bytes) = 0;

    mutable std::mutex mtx_;
    std::uint64_t run_count_ = 0;
};

class JournalExecutor final : public CommandExecutor {
private:
    std::int64_t do_execute(std::int64_t payload_bytes) override {
        return payload_bytes + 64; // 헤더 64B 포함 커밋 완료
    }
};
```

---

<a id="variant-visit-crtp-and-type-erasure-sbo"></a>
### `5.9` [심화] `vtable` 없는 다형성 아키텍처: `std::variant` + `std::visit`, CRTP 정적 다형성, Type Erasure(`std::function` SBO 경계와 힙 할당 차단)

동적 플러그인처럼 런타임에 새 타입이 계속 추가되는 열린 집합이 아니라면, 현대 C++은 힙 할당과 `vtable` 간접 점프를 피하기 위해 세 가지 비가상 다형성 아키텍처를 활용합니다.

첫째, **닫힌 타입 집합의 값 기반 다형성(`std::variant` + `std::visit`)**입니다. 체결 엔진 이벤트(`OrderPlaced`, `OrderCanceled`)나 프로토콜 메시지처럼 대안 타입 집합이 컴파일 타임에 확정된 경우, 상속 대신 태그드 유니온인 `std::variant`를 씁니다. `std::vector<OrderEvent>`는 힙 할당과 포인터 체이싱을 **`0회`**로 줄이고 모든 이종 이벤트를 단일 연속 버퍼에 인라인 배치해 캐시 효율을 극대화합니다. 여기에 C++20 `Overloaded` 람다 조합과 `std::visit`를 결합하면, 새 대안 타입 추가 시 누락된 분기를 **컴파일 에러(완전성 검사)**로 잡아냅니다. 단, `sizeof(std::variant<...>)`는 **가장 큰 대안 타입 크기 + 태그 오버헤드**로 고정되므로, 작은 이벤트들 사이에 수 KB짜리 대형 구조체 하나가 끼면 전체 배열 메모리가 낭비됩니다(비대칭 대형 타입만 `std::unique_ptr`로 감싸 크기를 평탄화합니다).

둘째, **CRTP(Curiously Recurring Template Pattern, `template <typename Derived> class Base`)를 통한 정적 다형성**입니다. 기반 클래스가 `static_cast<const Derived*>(this)`로 파생 메서드를 호출하므로 **`vptr` 공간 비용이 `0B`**이고 타깃 코드가 컴파일 타임에 확정되어 **완벽한 인라이닝과 루프 벡터화**가 달성됩니다. 서로 다른 `Base<A>`와 `Base<B>`를 하나의 동종 배열에 담을 수는 없지만, 핫 루프 연산 추상화에서는 최고의 성능을 내며 `private` 생성자와 `friend Derived;` 선언으로 잘못된 템플릿 인자 전달 실수를 차단합니다.

셋째, **타입 소거(Type Erasure)와 `std::function`의 숨은 힙 할당 함정**입니다. 상속 관계가 없는 임의의 콜러블(람다, 함수 객체, 함수 포인터)을 단일 타입으로 감싸는 `std::function`은 내부에 타입 소거 디스패처와 함께 작은 상태를 스택에 인라인 보관하는 **SBO(Small Buffer Optimization, 구현체별 통상 `16B ~ 24B`) 버퍼**를 둡니다. 포인터 `1~2개`만 캡처한 작은 람다는 SBO 버퍼에 들어가 힙 할당이 일어나지 않습니다. 그러나 배열, `std::string`, 다수의 변수를 값 캡처해 **람다 크기가 SBO 한계를 초과하는 순간**(혹은 이동 생성자가 `noexcept`가 아닌 경우), 핫 패스에서 `std::function`을 생성·복사할 때마다 **암묵적 `new`/`delete` 동적 힙 할당과 할당자 락 경합**이 폭발합니다.

따라서 콜백을 저장하지 않고 즉시 호출만 하는 함수 인자는 `std::function` 대신 **`std::invocable` 제약 템플릿**으로 받아 힙 할당을 원천 제거하고 인라이닝을 살려야 합니다. 큐 보관을 위해 `std::function`을 꼭 써야 하는 실시간 경로에서는 캡처 크기와 `noexcept` 이동 조건을 `static_assert`로 잠가 SBO 이탈을 컴파일 타임에 막아야 합니다.

```cpp
#include <concepts>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <type_traits>
#include <utility>
#include <variant>
#include <vector>

// 1. std::variant + std::visit + Overloaded: 연속 메모리 인라인 배치 및 완전성 검사
struct OrderPlaced { std::uint64_t id; std::int64_t qty; };
struct OrderCanceled { std::uint64_t id; };
using OrderEvent = std::variant<OrderPlaced, OrderCanceled>;

template <typename... Ts>
struct Overloaded : Ts... { using Ts::operator()...; };
template <typename... Ts>
Overloaded(Ts...) -> Overloaded<Ts...>;

inline std::int64_t sum_active_qty(const std::vector<OrderEvent>& stream) noexcept {
    std::int64_t total = 0;
    for (const auto& ev : stream) {
        std::visit(Overloaded{
            [&total](const OrderPlaced& p) noexcept { total += p.qty; },
            [&total](const OrderCanceled&) noexcept { total -= 1; }
        }, ev);
    }
    return total;
}

// 2. CRTP 정적 다형성: vptr 0B + 컴파일 타임 인라이닝 + private/friend 오용 방어
template <typename Derived>
class HashAccumulator {
public:
    std::uint32_t digest(const std::uint8_t* buf, std::size_t len) const noexcept {
        std::uint32_t h = 2166136261U;
        for (std::size_t i = 0; i < len; ++i) {
            h = static_cast<const Derived*>(this)->mix_byte(h, buf[i]);
        }
        return h;
    }
private:
    HashAccumulator() = default;
    friend Derived;
};

class Fnv1aHash final : public HashAccumulator<Fnv1aHash> {
public:
    std::uint32_t mix_byte(std::uint32_t h, std::uint8_t b) const noexcept {
        return (h ^ b) * 16777619U;
    }
};
static_assert(sizeof(Fnv1aHash) == 1); // vptr 오버헤드 0B

// 3. 핫 패스 콜백: std::invocable 템플릿 대안 및 std::function SBO 크기 방어 래퍼
template <std::invocable<std::uint32_t> Fn>
inline void dispatch_packets(const std::vector<std::uint32_t>& pkts, Fn&& cb) {
    for (std::uint32_t p : pkts) {
        cb(p);
    }
}

template <typename F, std::size_t MaxSboBytes = 16>
std::function<void()> make_realtime_callback(F&& fn) {
    using T = std::decay_t<F>;
    static_assert(sizeof(T) <= MaxSboBytes, "SBO 한계 초과: 암묵적 힙 할당이 발생합니다.");
    static_assert(std::is_nothrow_move_constructible_v<T>, "이동 생성자는 noexcept여야 합니다.");
    return std::function<void()>(std::forward<F>(fn));
}
```

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **C 호환 축과 `[[no_unique_address]]`** | `TriviallyCopyable`은 바이트 복사 적법성을, `StandardLayout`은 C 구조체 오프셋 호환을 보장하며 빈 멤버는 기본 `1B`를 차지합니다. | 소멸자가 있는 `StandardLayout` 객체를 `memcpy`해 이중 해제가 나거나, 빈 정책 멤버 때문에 래퍼 크기가 `2배`로 커집니다. | 바이너리 구조체에 두 `type_traits`를 모두 `static_assert`로 걸고, 빈 정책 멤버에는 `[[no_unique_address]]`를 붙입니다. |
| **`vptr`·`vtable`과 가상 소멸자** | 인스턴스마다 `vptr`(`8B`)이 추가되며, 생성·소멸 단계마다 현재 계층의 `vtable`로 `vptr`이 단계별 교체됩니다. | 기반 생성자 내 `virtual` 호출이 파생 오버라이드로 가지 않거나, 비가상 소멸자 `Base*` 삭제로 즉시 UB·힙 파손이 터집니다. | 생성자·소멸자 안의 `virtual` 호출을 금지하고, 다형 기반 소멸자는 `public virtual` 또는 `protected` 비가상으로 선언합니다. |
| **슬라이싱과 다중 상속 `this` 조정** | 값 복사 시 파생 멤버와 `vptr`이 잘려 나가며, 다중 상속의 두 번째 기반 포인터는 서브오브젝트 오프셋만큼 주소가 이동합니다. | `std::vector<Base>` 값 저장으로 다형성이 증발하거나, 다중 상속 포인터에 `reinterpret_cast`·혼합 `void*`를 써 크래시가 납니다. | 다형 기반 클래스의 복사·이동 연산자를 `= delete`로 막고, 계층 변환에는 `static_cast`/`dynamic_cast`만 사용합니다. |
| **비가상 인터페이스(NVI) 패턴** | 공개 API인 `public` 비가상 함수와 내부 확장점인 `private virtual` 훅 함수를 분리합니다. | 파생 클래스 오버라이드가 뮤텍스 잠금이나 입출력 검증을 누락해 레이스 컨디션과 상태 불변식 파괴가 발생합니다. | `public` 비가상 래퍼에서 락·사전·사후 조건을 일괄 집행하고 파생 클래스는 `private virtual`만 구현하게 합니다. |
| **`variant` · CRTP · `std::function` SBO** | 닫힌 집합은 `variant` 인라인 배치로, 정적 디스패치는 CRTP로, 임의 콜러블 보관은 타입 소거 SBO(`16~24B`)로 처리합니다. | 큰 캡처 람다를 핫 패스의 `std::function`에 넘겨 매 호출 암묵적 `new`/`delete` 힙 할당과 지연 스파이크가 터집니다. | 즉시 실행 콜백은 `std::invocable` 템플릿으로 받고, 보관용 `std::function`은 캡처 크기·`noexcept` 이동을 `static_assert`로 검증합니다. |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 기반 클래스 생성자 안에서 가상 함수를 호출하면 왜 파생 클래스의 오버라이드 버전이 실행되지 않나요?**
>   **A.** 기반 클래스 생성 시점에는 파생 클래스 멤버들이 아직 초기화 전이므로, 미초기화 메모리 접근 UB를 막기 위해 런타임이 `vptr`을 현재 실행 중인 기반 클래스의 `vtable`로 고정하기 때문입니다.
> * **Q. 다중 상속 파생 객체의 주소를 첫 번째 기반 포인터와 두 번째 기반 포인터에 담으면 두 주소값은 동일한가요?**
>   **A.** 다릅니다; 두 번째 기반 서브오브젝트는 첫 번째 뒤에 배치되므로 컴파일러가 오프셋만큼 주소를 더해 주며, 오프셋 조정을 생략하는 `reinterpret_cast`를 쓰면 즉시 메모리가 파손됩니다.
> * **Q. 빈 클래스 크기가 `0`이 아니라 `1B`인 이유와 데이터 멤버에서 이를 `0B`로 압축하는 방법은 무엇인가요?**
>   **A.** 서로 다른 두 객체가 배열 등에서 고유 주소를 갖도록 보장하기 위해 최소 `1B`가 부여되며, C++20 `[[no_unique_address]]`를 멤버에 붙이면 상속 없이 패딩 영역에 겹쳐 `0B`로 압축됩니다.
> * **Q. `std::function`은 언제 숨은 힙 할당을 유발하며 실시간 핫 패스에서는 어떻게 막아야 하나요?**
>   **A.** 캡처 크기가 내부 SBO 버퍼(통상 `16~24B`)를 넘거나 이동 생성자가 `noexcept`가 아닐 때 `new` 할당이 일어나므로, 즉시 호출 콜백은 `std::invocable` 템플릿으로 대체해야 합니다.

---

## 구획 5. 템플릿 타입 추론, 완벽 전달(`std::forward`), SFINAE에서 C++20 `Concepts`까지 (`6.2 → 7.5`)

---

<a id="template-two-phase-lookup-and-odr"></a>
### `6.2` [Bridge 4] 템플릿 인스턴스화와 2단계 이름 탐색(Two-Phase Lookup): 코드 비대화(Code Bloat) 억제와 헤더 `inline` ODR 규율

C에서 범용 자료구조와 알고리즘을 만들려면 스코프와 디버깅을 파괴하는 전처리기 매크로에 기대거나, `void*`와 요소 크기를 넘겨 정적 타입 검사와 인라이닝 최적화를 포기해야 했습니다([`languages/c.md`](./c.md) `7.5절`). 반면 C++ 템플릿은 각 템플릿 인자 조합마다 독립된 구체 클래스·함수 기계어를 찍어내는 **단형화(Monomorphization)** 모델을 채택합니다. 템플릿 자체는 목적 파일(`.o`)에 기계어를 남기지 않는 코드 생성 청사진이며, `std::vector<int>`와 `std::vector<double>`처럼 인자가 결정되는 시점에 타입 맞춤형 기계어를 생성해 간접 호출 비용 `0`과 공격적인 인라이닝을 달성합니다.

이 단형화 원리에서 실무 빌드·아키텍처의 두 가지 핵심 규칙이 도출됩니다.

1. **템플릿 정의의 헤더 배치 원칙:** 번역 단위 격리 모델([`languages/c.md`](./c.md) `7.2절`)에서 컴파일러는 현재 `.cpp`와 포함된 헤더만 볼 수 있습니다. 템플릿 본문이 다른 `.cpp`에 숨어 있으면 호출 지점에서 구체 코드를 생성하지 못해 링크 에러가 나므로, 템플릿은 선언과 정의를 모두 헤더에 두는 것이 원칙입니다. 여러 번역 단위에서 중복 생성된 동일 인스턴스 심볼은 약한 심볼 섹션(`COMDAT` / `linkonce_odr`)에 기록되어 링커가 최종 바이너리에 단 하나만 남기고 병합합니다.
2. **코드 비대화(Code Bloat)와 명령어 캐시 오염 억제:** 타입이나 비타입 정수 인자(`Buffer<64>` vs `Buffer<128>`)가 달라질 때마다 수백 줄짜리 기계어가 복제되면 바이너리 크기와 빌드 시간이 폭증하고, CPU `L1i` 명령어 캐시가 중복 기계어로 오염되어 파이프라인 스톨이 발생합니다. 이를 억제하는 표준 기법이 **타입 독립 기저 분리(Type-Independent Base Hoisting)**와 **명시적 인스턴스화 선언(`extern template`)**입니다.
   - **타입 독립 기저 분리:** `T`에 무관한 인덱스 계산·리사이징·포인터 회전 로직은 비템플릿 기저 클래스(`.cpp`에서 1회 컴파일)로 끌어올리고, 파생 템플릿은 `inline` 타입 안전 래퍼만 얇게 유지합니다.
   - **`extern template` 억제:** 공통 헤더에 `extern template class SlimRing<std::uint64_t>;`를 선언해 수백 개 번역 단위의 암묵적 인스턴스화를 막고, 단 하나의 `.cpp`에만 `template class SlimRing<std::uint64_t>;` 정의를 두어 컴파일 비용을 절감합니다.

컴파일러는 템플릿을 **2단계 이름 탐색(Two-Phase Name Lookup)**으로 검증합니다. **1단계(정의 시점)**에는 비의존 이름을 즉시 바인딩하고 문법 골격을 검사하며, **2단계(인스턴스화 시점)**에는 `T`에 종속된 의존 이름(Dependent Name)을 통상 탐색과 인자 기반 탐색(ADL)으로 해석합니다. 1단계 파서는 아직 `T`의 내부를 모르기 때문에 의존 중첩 이름을 기본적으로 '타입'이 아닌 '값'으로 간주합니다. 따라서 `T::value_type* p;`가 곱셈식으로 오판되지 않도록 의존 타입 앞에는 반드시 **`typename`**을 붙여야 하며, 의존 객체 뒤에서 멤버 함수 템플릿을 부를 때도 `<`가 대소 비교 연산자로 파싱되지 않도록 **`eng.template convert<double>(x)`**(`->template`, `::template` 동일) 디스앰비규에이터를 명시해야 합니다.

또한 헤더 중심 코드에서는 **C++17 `inline` 변수·함수와 단일 정의 규칙(ODR, One Definition Rule)**을 엄격히 지켜야 합니다. 현대 C++에서 `inline`의 본질은 최적화 힌트가 아니라 **"여러 번역 단위에 동일 정의가 중복 존재해도 링커가 단일 주소 개체로 병합한다"**는 링킹 계약입니다([`languages/c.md`](./c.md) `7.9절`). C++17 `inline constexpr` 변수 덕분에 헤더 상수 정의를 위해 별도 `.cpp`를 둘 필요가 사라졌습니다. 단, ODR이 성립하려면 모든 번역 단위의 토큰 시퀀스가 일치할 뿐 아니라 **내부에서 참조하는 심볼까지 동일한 개체로 바인딩**되어야 합니다. 헤더에 익명 네임스페이스(`namespace { ... }`)나 `static` 헬퍼를 두고 같은 헤더의 `inline` 함수·템플릿에서 참조하면, 번역 단위마다 서로 다른 내부 연결성 사본을 가리키게 되어 **진단 의무 없는 미정의 동작(IFNDR, ODR 위반 UB)**이 발생합니다. 번역 단위별로 `#ifdef` 매크로가 달라 클래스 멤버 레이아웃이 어긋나는 것 역시 치명적인 ODR 위반입니다.

```cpp
#include <cstddef>
#include <cstdint>
#include <vector>

// 1. 타입 독립 기저 분리: T와 무관한 슬롯 계산 기계어를 단일 비템플릿 기저로 격리합니다.
class RingIndexBase {
protected:
    std::size_t head_ = 0;
    std::size_t count_ = 0;
    std::size_t cap_;

    explicit RingIndexBase(std::size_t cap) noexcept : cap_(cap ? cap : 1) {}
    std::size_t next_slot() noexcept {
        std::size_t pos = (head_ + count_) % cap_;
        if (count_ < cap_) ++count_;
        else head_ = (head_ + 1) % cap_;
        return pos;
    }
};

template <typename T>
class SlimRing : private RingIndexBase {
    std::vector<T> buf_;
public:
    explicit SlimRing(std::size_t cap) : RingIndexBase(cap), buf_(cap_) {}
    void push(const T& v) { buf_[next_slot()] = v; }
    std::size_t size() const noexcept { return count_; }
};

// 2. 명시적 인스턴스화 선언(중복 생성 억제) 및 C++17 헤더 inline 상수
extern template class SlimRing<std::uint64_t>;
inline constexpr std::size_t kDefaultSlots = 256;

// 3. 2단계 이름 탐색: 의존 타입 `typename`과 의존 멤버 템플릿 `.template` 표기
struct Codec {
    using frame_type = std::uint32_t;
    template <typename U>
    U convert(frame_type raw) const noexcept { return static_cast<U>(raw); }
};

template <typename Engine>
auto decode_frame(const Engine& eng, typename Engine::frame_type raw) {
    return eng.template convert<double>(raw);
}
```

---

<a id="forwarding-reference-and-reference-collapsing"></a>
### `6.5` 템플릿 타입 추론과 참조 붕괴(Reference Collapsing): 전달 참조(Forwarding Reference `T&&`) vs 우측값 참조 판별법

함수 템플릿 `template <typename T> void f(ParamType param);`에 인자 `expr`을 전달하면 컴파일러는 **`T`**와 **`ParamType`** 두 타입을 추론합니다. `ParamType`에 붙은 수식어에 따라 두 결과는 달라지며, 추론 규칙은 정확히 3가지로 분류됩니다.

| `ParamType` 형태 | 추론 규칙 요약 | `Widget w` (좌측값) | `const Widget cw` (상수 좌측값) | `Widget{}` (우측값) |
| :--- | :--- | :--- | :--- | :--- |
| **1. 참조·포인터 (`T&`, `const T&`, `T*`)** | `expr`의 참조성을 제거한 뒤 패턴 매칭으로 `T`를 결정합니다(`const` 유지). | `T&` 기준:<br>`T = Widget`<br>`Param = Widget&` | `T&` 기준:<br>`T = const Widget`<br>`Param = const Widget&` | `const T&` 기준:<br>`T = Widget`<br>`Param = const Widget&` |
| **2. 전달 참조 (`T&&`)** | **좌측값이면 `T`와 `ParamType` 모두 좌측값 참조로 추론**되고, 우측값이면 분류 1을 따릅니다. | **`T = Widget&`**<br>**`Param = Widget&`** | **`T = const Widget&`**<br>**`Param = const Widget&`** | `T = Widget`<br>`Param = Widget&&` |
| **3. 값 전달 (`T`)** | 독립 복사본을 만드므로 참조성과 최상위 `const`·`volatile`을 모두 제거합니다(배열·함수는 포인터 붕괴). | `T = Widget`<br>`Param = Widget` | `T = Widget`<br>`Param = Widget` | `T = Widget`<br>`Param = Widget` |

분류 3(값 전달)에서 `const char* const p = "ok";`를 넘기면 포인터 변수 자체의 최상위 `const`만 벗겨지고 가리키는 문자열의 하위 `const`는 보존되어 `T`는 `const char*`로 추론됩니다.

실무 코드에서 `&&`가 붙어 있을 때 좌·우측값을 모두 수용하는 **전달 참조(Forwarding Reference, 구칭 Universal Reference)**인지, 우측값만 받는 **순수 우측값 참조**인지 판별하려면 다음 **2가지 성립 조건**을 동시에 대조해야 합니다.

1. **바로 그 함수 호출에서 타입 추론이 일어나는 템플릿 파라미터 `T`여야 합니다.** 클래스 템플릿 `std::vector<T>` 내부의 `void push_back(T&& x)`는 `std::vector<Widget> v;` 선언 시점에 이미 `T = Widget`으로 확정되어 호출 시 타입 추론이 일어나지 않으므로 **순수 우측값 참조**입니다. 반면 `template <typename... Args> void emplace_back(Args&&... args)`는 호출마다 독립 파라미터 `Args`를 새로 추론하므로 전달 참조입니다.
2. **한정자나 래퍼가 전혀 없는 정확한 `T&&` 형태여야 합니다.** `const T&&`나 `std::vector<T>&&`는 `T`를 추론하더라도 전달 참조가 아닌 순수 우측값 참조입니다(`auto&& x = expr;`는 `T&&`와 동일한 전달 참조입니다).

분류 2에서 좌측값 `Widget w`를 넘기면 `T`가 `Widget&`로 추론되어 매개변수 자리에 `(Widget&) &&`라는 이중 참조가 형성됩니다. 문법상 직접 표기는 금지되지만 컴파일러 내부에서는 **참조 붕괴(Reference Collapsing)** 규칙으로 단일화됩니다.

- `& + & → &`, `& + && → &`, `&& + & → &`, `&& + && → &&`

즉 **단 하나라도 좌측값 참조(`&`)가 끼면 무조건 `&`가 이기고, 오직 둘 다 `&&`일 때만 `&&`가 됩니다.** 이 규칙 덕분에 좌측값 `w` 전달 시 `T = Widget&`가 대입된 `(Widget&) &&`가 `Widget&`로 붕괴하고, 우측값 `Widget{}` 전달 시 `T = Widget`이 대입되어 `Widget&&`가 되는 분기가 완성됩니다.

```cpp
#include <type_traits>
#include <vector>

struct Widget {};

template <typename T>
constexpr void verify_deduction(T&& param) {
    if constexpr (std::is_lvalue_reference_v<T>) {
        static_assert(std::is_same_v<decltype(param), T>); // 좌측값: T와 param 모두 U&
    } else {
        static_assert(std::is_rvalue_reference_v<decltype(param)>); // 우측값: T = U, param = U&&
    }
}

template <typename T>
void rvalue_vec_only(std::vector<T>&& v) {} // vector<T>&& 형태 -> 순수 우측값 참조

template <typename T>
class Holder {
public:
    void push_rvalue(T&& x) {}          // T가 클래스 생성 시 확정됨 -> 순수 우측값 참조
    template <typename U>
    void emplace_any(U&& x) {}          // 호출 시 U 추론 + 정확한 U&& -> 전달 참조
};

int main() {
    Widget w;
    const Widget cw{};
    verify_deduction(w);        // T = Widget&,       param = Widget&
    verify_deduction(cw);       // T = const Widget&, param = const Widget&
    verify_deduction(Widget{}); // T = Widget,        param = Widget&&

    using LRef = Widget&;
    using RRef = Widget&&;
    static_assert(std::is_same_v<LRef&, Widget&> && std::is_same_v<LRef&&, Widget&>);
    static_assert(std::is_same_v<RRef&, Widget&> && std::is_same_v<RRef&&, Widget&&>);

    Holder<Widget> h;
    h.push_rvalue(Widget{});
    h.emplace_any(w);
    return 0;
}
```

---

<a id="std-forward-and-perfect-forwarding-traps"></a>
### `6.9` 완벽 전달(`std::forward<T>`)의 원리와 함정: 루프 내 다중 `forward` 금지, 완벽 전달 생성자의 복사 생성자 가로채기 방어

함수 매개변수 `param`은 선언 타입이 `Widget&&`이더라도 함수 본문 안에서는 이름을 가진 **좌측값(lvalue)**입니다. 따라서 하위 함수에 `param`을 그대로 넘기면 항상 복사 오버로드가 불리고, `std::move(param)`으로 무조건 우측값 캐스팅을 해 버리면 호출자가 넘긴 좌측값 원본까지 훼손됩니다. 호출자가 좌측값을 넘겼으면 좌측값을 유지하고 우측값을 넘겼을 때만 우측값으로 캐스팅하는 **조건부 캐스트**가 바로 **`std::forward<T>(param)`**입니다.

표준 등가 5줄 구현 `template <typename T> constexpr T&& my_forward(std::remove_reference_t<T>& p) noexcept { return static_cast<T&&>(p); }`에 `6.5절`의 추론 결과를 대입하면 원리가 즉시 드러납니다. 좌측값 인자여서 `T = Widget&`로 추론된 경우 `static_cast<Widget& &&>(p)`는 참조 붕괴로 `Widget&`(좌측값 유지)가 되고, 우측값 인자여서 `T = Widget`으로 추론된 경우 `static_cast<Widget&&>(p)`(우측값 캐스트)가 됩니다. 이 패턴이 실무에서 빛을 발하는 대표 사례가 `std::invoke_result_t<F, Args...>`로 반환 타입을 추론하고 함수·인자 팩을 작업 큐로 넘기는 **`ThreadPool::submit(F&& f, Args&&... args)`**입니다.

완벽 전달을 프로덕션에 적용할 때는 빈번히 장애를 유발하는 **3대 함정**을 반드시 방어해야 합니다.

1. **루프 내 다중 `std::forward` 및 동일 인자 2회 전달 금지:** 우측값 인자에 대해 `std::forward`는 `std::move`와 동일합니다. 루프마다 `sink(std::forward<T>(arg))`를 호출하거나 두 함수에 연달아 같은 인자를 `forward`하면 첫 호출에서 내부 버퍼가 이동(Moved-from)되어 두 번째 호출부터 빈 객체가 전달됩니다. 다중 전달 시 앞선 호출에는 상수 좌측값(`std::as_const`)이나 복사본을 넘기고, **오직 마지막 1회 소비 지점에서만 `std::forward`를 호출**해야 합니다.
2. **완벽 전달 추론 실패 케이스:** 완벽 전달 래퍼에 중괄호 초기화 `{1, 2}`(비추론 문맥), 널 포인터 의미의 정수 `0`/`NULL`(`int`/`long`으로 추론되어 포인터 바인딩 실패 → 반드시 `nullptr` 사용), 오버로드된 함수 이름(시그니처 모호 → 명시적 `static_cast` 또는 람다 래핑 필요)을 직접 넘기면 타입 추론이 실패합니다.
3. **완벽 전달 생성자의 복사 생성자 가로채기(Hijacking):** 클래스에 `template <typename U> Person(U&& u)`를 정의한 뒤 **비상수 좌측값** `Person p1("kim"); Person p2(p1);`을 실행하면 치명적 버그가 터집니다. 기본 복사 생성자 `Person(const Person&)`는 `const` 변환이 필요한 반면, 템플릿 생성자는 `U = Person&`로 인스턴스화되어 정확히 일치하는 **`Person(Person&)`**를 만들어 오버로드 경쟁을 가로채 버립니다! 이를 막으려면 **`requires (!std::same_as<std::remove_cvref_t<U>, Person>)`**(상속 가능성이 있다면 `!std::derived_from<std::remove_cvref_t<U>, Person>`) 제약으로 자기 자신과 파생 타입을 즉시 배제해야 합니다.

```cpp
#include <concepts>
#include <functional>
#include <future>
#include <memory>
#include <queue>
#include <string>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>

// 1. 표준 std::forward와 등가인 5줄 조건부 캐스트 구현
template <typename T>
constexpr T&& my_forward(std::remove_reference_t<T>& param) noexcept {
    return static_cast<T&&>(param);
}

// 2. 실전 ThreadPool::submit 완벽 전달 패키징 (cwp:cpp/01 패턴)
class TaskSubmitter {
    std::queue<std::function<void()>> tasks_;
public:
    template <typename F, typename... Args>
    auto submit(F&& f, Args&&... args) -> std::future<std::invoke_result_t<F, Args...>> {
        using return_type = std::invoke_result_t<F, Args...>;
        auto task = std::make_shared<std::packaged_task<return_type()>>(
            [fn = std::forward<F>(f),
             tup = std::make_tuple(std::forward<Args>(args)...)]() mutable -> return_type {
                return std::apply(std::move(fn), std::move(tup));
            }
        );
        std::future<return_type> res = task->get_future();
        tasks_.emplace([task]() { (*task)(); });
        return res;
    }
    void run_next() {
        auto job = std::move(tasks_.front());
        tasks_.pop();
        job();
    }
};

// 3. 루프 다중 소비 방어(마지막 1회만 forward) 및 복사 생성자 가로채기 차단
template <typename Sink, typename T>
void fanout_once(std::vector<Sink>& sinks, T&& msg) {
    if (sinks.empty()) return;
    for (std::size_t i = 0; i + 1 < sinks.size(); ++i) sinks[i](std::as_const(msg));
    sinks.back()(my_forward<T>(msg));
}

class Person {
    std::string name_;
public:
    template <typename U>
        requires (!std::same_as<std::remove_cvref_t<U>, Person>) &&
                 (!std::derived_from<std::remove_cvref_t<U>, Person>) &&
                 std::constructible_from<std::string, U>
    explicit Person(U&& u) : name_(std::forward<U>(u)) {}

    Person(const Person&) = default;
    Person(Person&&) noexcept = default;
};

int main() {
    Person p1("Alice");
    Person p2(p1); // 비상수 좌측값 복사 시 템플릿 생성자가 가로채지 않고 복사 생성자가 호출됩니다.

    TaskSubmitter pool;
    auto fut = pool.submit([](int x, int y) { return x * y; }, 6, 7);
    pool.run_next();
    return fut.get() == 42 ? 0 : 1;
}
```

---

<a id="variadic-templates-fold-and-if-constexpr"></a>
### `7.2` 가변 인자 템플릿(Parameter Pack), C++17 Fold Expressions, `if constexpr` 컴파일 타임 분기 폐기

C의 가변 인자(`<stdarg.h>`의 `va_list`)는 런타임에 타입 정보 없이 스택·레지스터를 강제로 읽으므로 인자 개수나 타입이 어긋나는 즉시 스택 오염 미정의 동작(UB)을 일으키며 비자명한 C++ 객체도 전달할 수 없습니다. 이를 완전히 대체한 C++ **가변 인자 템플릿**은 타입 팩(`typename... Args`)과 함수 매개변수 팩(`Args&&... args`)의 모든 타입을 컴파일 타임에 정적 검증하며, `sizeof...(Args)`로 원소 개수를 상수 시간에 조회합니다.

과거 C++11/14에서 팩을 순회하려면 종료 기저 함수와 재귀 오버로드를 짝지어 깊은 인스턴스화 트리를 만들어야 했지만, **C++17 폴드 표현식(Fold Expressions)**은 재귀 없이 단 한 줄로 팩을 전개합니다.

- **단항·이항 산술 폴드:** 단항 폴드 `(args + ...)`는 빈 팩이 들어올 때 컴파일 에러가 나므로(빈 팩 단항 기본값은 `&&` → `true`, `||` → `false`, `,` → `void()`만 지원), 항등원을 명시한 **이항 폴드 `(0 + ... + args)`**가 안전한 기본형입니다.
- **콤마 연산자 순서 보장 순회 `(process(std::forward<Args>(args)), ...)`:** 일반 함수 호출 인자 나열 `dummy(process(args)...)`은 인자 평가 순서가 미지정이라 부수효과가 뒤섞이는 반면, 내장 콤마 연산자(`,`) 폴드는 **첫 원소부터 끝 원소까지 엄격한 좌→우 순차 실행(Sequencing)**을 보장하며 빈 팩에서도 안전하게 `void()`로 평가됩니다.

함께 도입된 **C++17 `if constexpr`**은 런타임 `if`와 근본적으로 다릅니다. 일반 `if (false)` 분기 안의 코드는 런타임에 실행만 안 될 뿐 현재 템플릿 타입 `T`에 대해 문법·타입 유효성 검사를 모두 통과해야 하므로, `T = int`일 때 분기 안에 `*val`이나 `val.size()`가 있으면 즉시 컴파일 에러가 터집니다. 반면 **`if constexpr`의 거짓 분기는 인스턴스화 단계에서 폐기(Discarded Statement)**되어 구체 타입 `T`에 대한 2단계 타입 검사를 건너뜁니다. 덕분에 과거 복잡한 태그 디스패치나 클래스 부분 특수화로 쪼개던 코드를 단일 함수로 직관화할 수 있습니다.

주의할 함정은 미지원 타입을 막으려고 `else { static_assert(false); }`를 적는 경우입니다. 폐기문이라도 `T`에 의존하지 않는 비의존 `static_assert(false)`는 인스턴스화 전 1단계 파싱에서 즉시 부적격(IFNDR) 판정을 받을 수 있으므로(최신 `P2593` 미적용 환경 포함), 타입 의존 상수 **`always_false_v<T>`**를 경유해 실제 해당 분기가 인스턴스화될 때만 단언이 터지도록 작성해야 합니다.

```cpp
#include <cstddef>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

template <typename...>
inline constexpr bool always_false_v = false;

template <typename... Args>
constexpr auto sum_all(Args... args) noexcept {
    return (0 + ... + args); // 빈 팩 호출 시에도 안전하게 0으로 폴드됩니다.
}

template <typename Fn, typename... Args>
void invoke_each(Fn&& fn, Args&&... args) {
    (fn(std::forward<Args>(args)), ...); // 내장 콤마 폴드로 좌->우 호출 순서를 보장합니다.
}

template <typename T>
std::size_t read_length(const T& v) {
    if constexpr (std::is_pointer_v<T>) {
        return v ? static_cast<std::size_t>(*v) : 0; // T가 포인터가 아니면 인스턴스화에서 폐기됩니다.
    } else if constexpr (std::is_integral_v<T>) {
        return static_cast<std::size_t>(v);
    } else if constexpr (requires { v.size(); }) {
        return static_cast<std::size_t>(v.size());
    } else {
        static_assert(always_false_v<T>, "Unsupported type");
        return 0;
    }
}

int main() {
    static_assert(sum_all() == 0 && sum_all(10, 20, 12) == 42);
    std::vector<int> seq;
    invoke_each([&seq](int x) { seq.push_back(x); }, 1, 2, 3);
    int n = 9;
    return (read_length(&n) == 9 && read_length(std::string("abc")) == 3 && seq[0] == 1) ? 0 : 1;
}
```

---

<a id="sfinae-to-cpp20-concepts-subsumption"></a>
### `7.5` 제약 조건의 진화: SFINAE(`enable_if` · `void_t`)의 한계와 C++20 `Concepts` · `requires` 절의 부분 순서화(Subsumption)

**SFINAE(Substitution Failure Is Not An Error)**는 함수 템플릿의 **시그니처 직접 문맥**(반환 타입, 매개변수 타입, 템플릿 기본 인자)에 타입 인자를 대입하다 실패했을 때, 하드 컴파일 에러를 내는 대신 해당 오버로드만 후보군에서 조용히 제외하는 원리입니다(함수 본문 내부의 실패는 SFINAE가 아닌 하드 에러입니다). 레거시 C++14/17 코드베이스 독해를 위해서는 조건이 거짓일 때 치환 실패를 유도해 오버로드를 끄는 **`std::enable_if_t<Cond, int> = 0`**과, 임의 표현식의 유효성을 검사해 클래스 부분 특수화로 분기하는 **`std::void_t<decltype(...)>`** 두 패턴을 숙지해야 합니다. 그러나 SFINAE는 ① 수백 줄에 달하는 템플릿 에러 폭포수, ② 모호성을 피하려고 `A`와 `!A && B`처럼 배타 부정 조건을 수동 나열해야 하는 유지보수 부담, ③ 치환 실패 트리 생성으로 인한 컴파일 속도 저하라는 한계가 뚜렷했습니다.

**C++20 `Concepts`와 `requires` 표현식**은 타입의 구문·의미 계약을 언어 차원의 일급 불리언 술어로 선언합니다. `requires` 블록 안에는 단순 표현식, 중첩 타입(`typename T::value_type;`), 그리고 예외 안전성과 반환 타입 제약까지 한 번에 검증하는 **복합 요구사항(`{ a.serialize() } noexcept -> std::convertible_to<std::span<const std::byte>>;`)**을 명료하게 기술할 수 있습니다.

특히 `Concepts`의 핵심 설계 가치는 **제약 부분 순서화(Constraint Subsumption, 포섭)**에 있습니다. 컴파일러는 명명된 `concept`을 논리곱(`&&`)·논리합(`||`)의 **원자 제약(Atomic Constraints)**으로 정규화합니다. 상위 컨셉 `PinnedBuffer`가 `Serializable`을 포함해 `concept PinnedBuffer = Serializable<T> && ...`로 정의되면, 별도의 `enable_if` 배타 부정 조건 없이 두 오버로드를 나란히 두어도 컴파일러가 더 많은 원자 제약을 품은 `PinnedBuffer` 오버로드를 자동 선택합니다. 단, 부분 순서화는 일반 `constexpr bool` 변수가 아니라 **명명된 `concept` 간의 조합**에서만 작동하므로 도메인 제약은 반드시 기저 `concept`을 합성해 설계해야 합니다.

```cpp
#include <concepts>
#include <cstddef>
#include <span>
#include <type_traits>
#include <utility>
#include <vector>

// 1. 레거시 독해용 SFINAE: std::enable_if_t 오버로드 제어와 std::void_t 멤버 탐지
template <typename T, typename = void>
struct has_size_method : std::false_type {};

template <typename T>
struct has_size_method<T, std::void_t<decltype(std::declval<const T&>().size())>>
    : std::true_type {};

template <typename T, std::enable_if_t<std::is_unsigned_v<T>, int> = 0>
constexpr int legacy_tag(T) noexcept { return 10; }

// 2. C++20 Concepts: 해시·직렬화 복합 요구사항과 제약 부분 순서화(Subsumption)
template <typename T>
concept Hashable = requires(const T& a) {
    { std::hash<T>{}(a) } -> std::convertible_to<std::size_t>;
};

template <typename T>
concept Serializable = requires(const T& a) {
    typename T::view_type;
    { a.serialize() } noexcept -> std::convertible_to<std::span<const std::byte>>;
};

template <typename T>
concept PinnedSerializable = Serializable<T> && requires(const T& a) {
    { a.is_dma_pinned() } noexcept -> std::same_as<bool>;
};

// 배타 조건(!PinnedSerializable) 없이도 원자 제약 포섭(Subsumption)으로 우선순위가 결정됩니다.
template <Serializable T>
constexpr int select_transport(const T&) noexcept { return 1; }

template <PinnedSerializable T>
constexpr int select_transport(const T&) noexcept { return 2; }

struct PlainChunk {
    using view_type = std::span<const std::byte>;
    std::span<const std::byte> serialize() const noexcept { return {}; }
};

struct DmaChunk : PlainChunk {
    bool is_dma_pinned() const noexcept { return true; }
};

int main() {
    static_assert(has_size_method<std::vector<int>>::value && legacy_tag(42u) == 10);
    static_assert(Hashable<int>);
    static_assert(select_transport(PlainChunk{}) == 1);
    static_assert(select_transport(DmaChunk{}) == 2);
    return 0;
}
```

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **단형화 · `inline` ODR** | 인자 조합별 기계어 생성 후 링커 병합 및 2단계 이름 탐색 수행 | 과도한 인스턴스화로 `L1i` 캐시 오염, 헤더 내 익명 네임스페이스·`static` 참조로 ODR 위반 UB 발생 | 타입 독립 기저 분리·`extern template` 적용, 헤더 내 내부 연결성 심볼 참조 금지 |
| **전달 참조 · 참조 붕괴** | 추론되는 `T`의 순수 `T&&`에 좌측값 전달 시 `T = U&` 추론 후 `&` 우세 붕괴 | 이미 `T`가 확정된 클래스의 `push(T&&)`나 `vector<T>&&`에 좌측값 전달 시 컴파일 실패 | 전달 참조 2조건(호출 시 `T` 추론 + 정확한 `T&&`) 검증, 멤버 함수는 독립 템플릿 파라미터로 분리 |
| **완벽 전달 (`std::forward`)** | `T`가 비참조 `U`일 때만 우측값 캐스팅하는 조건부 캐스트(`U&`면 좌측값 유지) | 루프 내 다중 `forward`로 2회차 빈 객체 전달, 완벽 전달 생성자가 비상수 복사 생성자를 가로챔 | 마지막 소비 지점에서만 1회 `forward`, 생성자에 `requires (!std::same_as<std::remove_cvref_t<U>, Self>)` 적용 |
| **Fold · `if constexpr`** | C++17 폴드 전개 및 컴파일 타임 거짓 분기 인스턴스화 폐기(Discarded) | 빈 팩 단항 산술 에러, 인자 평가 순서 역전, 비의존 `static_assert(false)` 1단계 에러 | 이항 폴드 `(0 + ... + args)`, 순서 보장 콤마 폴드 `(fn(args), ...)`, `always_false_v<T>` 단언 사용 |
| **SFINAE vs `Concepts`** | 시그니처 치환 실패 제외(`enable_if`/`void_t`)에서 원자 제약 포섭(`Subsumption`)으로 전환 | SFINAE 배타 부정 누락에 따른 오버로드 모호성 에러 및 수백 줄 에러 폭포수 발생 | 명명된 C++20 `concept`을 `&&`로 합성해 배타 조건 없는 자동 부분 순서화 구성 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 클래스 템플릿 `MyVector<T>` 내부의 `void push_back(T&& item)`도 `T&&`인데 왜 전달 참조가 아닌가요?**
>   **A.** `T`는 `MyVector<Widget>` 선언 시점에 이미 확정되어 `push_back` 호출 시 타입 추론이 일어나지 않으므로 순수 우측값 참조이며, 전달 참조가 되려면 `emplace_back`처럼 멤버 함수 고유의 템플릿 파라미터를 새로 추론해야 합니다.
> * **Q. `std::move`와 `std::forward<T>`는 런타임 성능에 어떤 차이가 있나요?**
>   **A.** 둘 다 런타임 기계어를 생성하지 않는 컴파일 타임 `static_cast`이며, `std::move`는 무조건 우측값으로 캐스팅하는 반면 `std::forward<T>`는 `T`가 좌측값 참조(`U&`)로 추론되었을 때 참조 붕괴로 좌측값을 유지하는 조건부 캐스트입니다.
> * **Q. 완벽 전달 생성자 `template <typename U> Person(U&& u)`가 왜 기본 복사 생성자를 가로채나요?**
>   **A.** 비상수 좌측값 `Person p`를 넘기면 기본 복사 생성자 `Person(const Person&)`는 `const` 변환이 필요한 반면 템플릿 생성자는 `U = Person&`로 인스턴스화되어 정확 일치인 `Person(Person&)`를 만들어 이기므로, `requires (!std::same_as<std::remove_cvref_t<U>, Person>)`로 차단해야 합니다.
> * **Q. 일반 `if (false)`와 `if constexpr (false)`는 컴파일러 최적화가 켜져도 왜 다르게 동작하나요?**
>   **A.** 일반 `if (false)`는 런타임 죽은 코드만 제거될 뿐 현재 템플릿 타입 `T`에 대한 구문·타입 인스턴스화 검사를 통과해야 하지만, `if constexpr (false)`는 인스턴스화 단계 자체에서 분기를 폐기하므로 `T`가 지원하지 않는 연산이 들어 있어도 적법하게 통과합니다.

---

# Part 3. STL 컨테이너 메모리 불변식, 비소유 뷰 수명 함정, Modern C++20 동시성

## 구획 6. STL 컨테이너 내부 구조, 반복자·참조 무효화 불변식, `string_view`/`span` 수명 함정 (`7.8 → 8.9`)

---

<a id="stl-containers-vector-sso-deque-node-maps"></a>
### `7.8` [Bridge 5] STL 컨테이너 물리 구조 해부: `std::vector` 기하급수 확장·`std::string` SSO vs `std::deque` 청크 맵 vs 노드 컨테이너(`map`/`unordered_map`)

단일 객체의 RAII 소유권과 이동 시맨틱을 넘어, Part 3부터는 다수의 객체를 담는 **STL 컨테이너의 내부 메모리 모델과 수명 불변식**을 다룹니다. 하드웨어 `64B` 캐시 라인과 포인터 체이싱 지연 원리는 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#latency-hierarchy-and-ilp) `0.0절·0.8절`을 기저로 삼고, 여기서는 주요 컨테이너 4계열의 물리적 힙 레이아웃을 대조합니다.

1. **`std::vector<T>` — `24B` 헤더와 단일 연속 힙 배열:**
   `64비트` 기준 스택 객체는 `{begin_, end_, cap_}` 포인터 3개(`24B`)만 들고, 원소들은 연속 힙 블록 `[begin_, end_)`에 밀집 배치됩니다. `end_ == cap_`에서 `push_back`이 호출되면 기존 용량의 **`2x`(libstdc++ · libc++) 또는 `1.5x`(MSVC)** 크기로 새 힙 배열을 할당한 뒤 원소들을 이동(`noexcept` 이동 생성자 유무에 따라 이동·복사 결정)하고 구 버퍼를 해제합니다. 이 기하급수 확장 덕분에 `N`회 삽입의 누적 이동 비용이 `O(N)`으로 수렴해 **상각 `O(1)`**을 달성합니다.
   * **`clear()`와 RSS 미반납 함정:** `vec.clear()`는 원소 소멸자만 호출해 `size`만 `0`으로 줄일 뿐 **`capacity`(할당된 힙 메모리)는 반납하지 않습니다.** 반복 재사용 버퍼에는 유리하지만, 일시적 스파이크로 수백 MB까지 커진 벡터를 방치하면 프로세스 RSS가 내려가지 않으므로 재사용 계획이 없다면 `shrink_to_fit()`으로 축소를 요청해야 합니다.

2. **`std::string`과 SSO(Small String Optimization):**
   짧은 식별자·토큰마다 `malloc`을 호출하는 비용을 없애기 위해 `std::string`(`24B~32B` 스택 크기)은 내부를 `union`으로 구성합니다. 긴 문자열은 `{ptr, size, cap}`으로 힙을 가리키지만, 구현체별 임계치(**`libstdc++` `15B`, `libc++` `22B` 이하**, `'\0'` 제외) 단문자열은 **힙 할당 `0회`로 객체 자신의 스택 바이트 공간 안에 직접 저장**합니다.

3. **`std::deque<T>` — 포인터 맵 배열 + 고정 크기 청크 2단 구조:**
   중앙 포인터 배열(Map)이 고정 크기(`512B`~`4KB`) 청크 배열 여러 개를 가리킵니다. 양끝(`push_front`/`push_back`) 삽입 시 새 청크만 연결하므로 `O(1)`이며, **`vector`와 달리 `push_back` 확장 시 기존 원소의 재할당 이동이 없어 원소 포인터·참조(`T*`/`T&`)가 유지**됩니다. 단, 전체가 단일 연속 메모리가 아니므로 **`data()`가 없고** 임의 접근 시 2단 간접 참조가 발생합니다.

4. **노드 컨테이너 — `std::map` / `std::unordered_map`:**
   `std::map`(Red-Black Tree)과 표준 `std::unordered_map`(버킷 포인터 배열 + **개별 체이닝 연결 리스트 노드**)은 매 삽입마다 개별 노드를 힙에 할당하고 포인터 체이싱으로 탐색합니다. 원소 주소 안정성이 불필요한 고성능 경로에서는 연속 배열에 키·값을 인라인 배치하는 **개방 주소법 Flat Hash Map**(`absl::flat_hash_map`, `boost::unordered_flat_map`)으로 대체하는 것이 주류입니다.

```cpp
#include <cassert>
#include <cstdint>
#include <deque>
#include <string>
#include <vector>

bool is_sso_inline(const std::string& s) noexcept {
    const auto begin = reinterpret_cast<std::uintptr_t>(&s);
    const auto addr  = reinterpret_cast<std::uintptr_t>(s.data());
    return addr >= begin && addr < begin + sizeof(std::string);
}

void inspect_layouts() {
    std::vector<int> vec;
    vec.reserve(1024);
    vec.push_back(1);
    vec.clear(); // size == 0 이지만 capacity >= 1024 유지
    assert(vec.empty() && vec.capacity() >= 1024);
    vec.shrink_to_fit();

    std::string sso_str = "ord_9001";    // 8B: 힙 할당 0회(SSO 인라인)
    std::string heap_str(64, 'x');       // 64B: 연속 힙 버퍼 할당
    assert(is_sso_inline(sso_str) && !is_sso_inline(heap_str));

    std::deque<int> dq = {10, 20};
    const int* first_ptr = &dq[0];
    for (int i = 0; i < 512; ++i) dq.push_back(i); // 청크 추가 시 기존 원소 주소 유지
    assert(first_ptr == &dq[0] && *first_ptr == 10);
}
```

---

<a id="iterator-and-reference-invalidation-invariants"></a>
### `8.2` 프로덕션 크래시 1순위 — 반복자·포인터·참조 무효화 불변식 표: `vector` 재할당 참조 UAF, `unordered_map` 리해싱 시 반복자 무효화 vs 노드/포인터 안정성, 순회 중 안전 삭제(`erase_if`)

C++ 컨테이너의 반복자와 참조(`T&`/`T*`)는 생존 추적 없는 날것의 주소 핸들이므로, 물리 레이아웃이 변하는 순간 즉시 **Use-After-Free(UAF)**로 이어집니다. 아래는 면접과 실무 코드 리뷰의 기준점인 **무효화 불변식 마스터 표**입니다.

| 컨테이너 | 삽입 시 **반복자(Iterator)** | 삽입 시 **포인터·참조(`T*` / `T&`)** | 삭제(`erase`) 시 **반복자 및 `T*` / `T&`** |
| :--- | :--- | :--- | :--- |
| **`std::vector`** | 재할당 시 **전부 무효화**; 미발생 시 삽입 위치 **이후(`>= pos`, `end()` 포함)만 무효화** | 재할당 시 **전부 무효화**; 미발생 시 삽입 위치 **이후(`>= pos`)만 무효화** | 삭제 위치 **및 그 이후(`>= pos`, `end()` 포함) 전부 무효화** |
| **`std::deque`** | 양끝 삽입을 포함해 **어느 위치든 모든 반복자 전부 무효화** | **양끝 삽입 시 기존 원소 `T*`/`T&` 전부 유지!** 중간 삽입 시 **전부 무효화** | **양끝 삭제** 시 해당 원소(및 `end()`)만 무효화; **중간 삭제** 시 **전부 무효화** |
| **`std::list`** | **전부 유지** | **전부 유지** | **삭제된 노드만 무효화**, 나머지 전부 유지 |
| **`std::map`** | **전부 유지** (트리 회전은 링크만 변경) | **전부 유지** | **삭제된 노드만 무효화**, 나머지 전부 유지 |
| **`std::unordered_map`** | **리해싱 발생 시 모든 반복자 전부 무효화!** 미발생 시 유지 | **리해싱이 발생해도 노드는 재할당되지 않으므로 `V*`/`V&` 전부 유지!** | **삭제된 노드만 무효화**, 나머지 유지 (삭제는 리해싱 미유발) |

**1. `vector` 재할당 참조 UAF와 인덱스 방어:** `auto& item = vec[0];`로 원소 참조를 붙잡은 채 같은 `vec`에 `push_back`을 호출하면, 용량 초과 재할당이 터지는 순간 구 버퍼가 해제되어 `item` 접근이 즉시 UAF가 됩니다(단일 호출 `vec.push_back(vec[0])`은 표준 구현체가 복사 후 구 버퍼를 해제해 방어하지만, 외부에 쥐고 있던 `item` 참조나 다단계 조작은 무조건 깨집니다). 성장 가능한 벡터에서는 **사전 `reserve()`로 재할당을 막거나 참조 대신 정수 인덱스(`size_t`)를 보관**해야 합니다.

**2. `unordered_map` 리해싱 불변식과 행별 뮤텍스 `shared_ptr<ProductRow>` 분리:** `unordered_map`에 `insert`하다 부하율(`max_load_factor`)을 넘겨 **리해싱(Rehashing)이 일어나면 버킷 체인이 재편되어 모든 반복자는 무효화되지만, 기존 노드 객체의 힙 주소 자체는 그대로 새 버킷에 연결되므로 원소 포인터·참조(`V*`/`V&`)는 유효합니다.**
그러나 `ProductRow`처럼 복사·이동이 불가능한 `std::mutex`를 품은 행을 멀티스레드에서 다룰 때는 생 포인터 안정성만으로 부족합니다. 카탈로그 락(`catalog_mtx_`)을 풀고 행 작업을 하려는 순간 다른 스레드가 해당 키를 `erase`하면 UAF가 터지기 때문입니다. 이때 **`unordered_map<uint32_t, std::shared_ptr<ProductRow>>`**로 분리해 `catalog_mtx_` 안에서 `shared_ptr` 복사본만 꺼내 즉시 카탈로그 락을 놓아주면, 리해싱과 동시 삭제 속에서도 개별 `ProductRow`와 `row->mtx`의 수명이 안전하게 연장됩니다.

**3. 순회 중 삭제 UAF와 `it = m.erase(it)` · C++20 `std::erase_if`:** 루프 안에서 `m.erase(it); ++it;`를 실행하면 해제된 노드의 `next` 포인터를 읽는 UAF가 발생합니다. 수동 순회 시에는 다음 유효 반복자를 반환받아 **`it = m.erase(it)`**로 갱신해야 하며, C++20부터는 컨테이너별 최적 삭제(`vector`의 `remove_if`+`erase` 이디엄 실수까지 원천 제거)를 수행하는 **`std::erase_if`**를 표준으로 사용합니다.

```cpp
#include <cstdint>
#include <memory>
#include <mutex>
#include <string>
#include <unordered_map>
#include <vector>

int safe_vec_index() {
    std::vector<int> vec = {10, 20};
    // ❌ 위험: auto& item = vec[0]; 보유 중 push_back 재할당 시 item은 즉시 UAF!
    const std::size_t target_idx = 0; // 인덱스 보관은 재할당에 완전 면역
    for (int i = 0; i < 32; ++i) vec.push_back(i);
    return vec[target_idx];
}

class StockCatalog {
public:
    struct ProductRow {
        std::uint32_t id{0};
        std::int32_t stock{0};
        mutable std::mutex mtx;
        ProductRow(std::uint32_t pid, std::int32_t s) : id(pid), stock(s) {}
    };

    std::shared_ptr<ProductRow> get_or_create(std::uint32_t pid) {
        std::lock_guard<std::mutex> lk(catalog_mtx_);
        auto [it, inserted] = rows_.try_emplace(pid, nullptr);
        if (inserted) it->second = std::make_shared<ProductRow>(pid, 0);
        return it->second; // 참조 카운트 증가 후 catalog_mtx_ 즉시 해제
    }

    void add_stock(std::uint32_t pid, std::int32_t delta) {
        auto row = get_or_create(pid); // 리해싱·동시 erase에도 row 수명 보호
        std::lock_guard<std::mutex> lk(row->mtx);
        row->stock += delta;
    }

private:
    std::mutex catalog_mtx_;
    std::unordered_map<std::uint32_t, std::shared_ptr<ProductRow>> rows_;
};

struct IdleBucket { double last_active_sec{0.0}; };

std::size_t sweep_idle(std::unordered_map<std::string, IdleBucket>& m,
                       double now_sec, double ttl_sec) {
    for (auto it = m.begin(); it != m.end();) {
        if ((now_sec - it->second.last_active_sec) > ttl_sec) {
            it = m.erase(it); // 삭제된 노드 다음 반복자로 안전 갱신
        } else {
            ++it;
        }
    }
    // C++20 표준 일괄 삭제: 위 수동 루프 전체를 한 줄로 대체 가능
    return std::erase_if(m, [&](const auto& kv) {
        return (now_sec - kv.second.last_active_sec) > ttl_sec;
    });
}
```

---

<a id="emplace-try-emplace-and-intrusive-lru"></a>
### `8.5` 인플레이스 생성과 무재할당 최적화: `push_back` vs `emplace_back`, `try_emplace` 중복 할당 차단, 스택 센티넬 무재할당 LRU 리스트 설계

핫 패스 성능을 높이려면 컨테이너 슬롯에 객체를 직접 생성하고 런타임 힙 재할당을 `0회`로 묶어야 합니다.

**1. `push_back` vs `emplace_back`과 오용 주의점:** 이미 만들어진 객체를 이동할 때(`push_back(std::move(x))` vs `emplace_back(std::move(x))`)는 둘 다 이동 생성자 1회로 차이가 없습니다. `emplace_back`은 **생성자 인자(`args...`)를 직접 전달해 임시 객체 생성과 이동을 통째로 생략**할 때 빛을 발합니다.
단, 두 가지 함정을 주의해야 합니다. 첫째, `std::vector<std::unique_ptr<T>>`에 `v.emplace_back(new T)`를 호출하면 벡터 재할당 중 `std::bad_alloc` 발생 시 아직 `unique_ptr`에 감싸지지 않은 `new T`가 **영구 누수**됩니다(`v.push_back(std::make_unique<T>())` 권장). 둘째, `emplace_back`은 직접 초기화를 수행해 **`explicit` 생성자를 우회**하므로 `vector<vector<int>> vv; vv.emplace_back(100);`이 컴파일 에러 대신 크기 `100`짜리 벡터를 생성하는 버그를 부를 수 있습니다.

**2. `unordered_map`: `operator[]` vs `emplace` vs C++17 `try_emplace`:** * **`m[key] = val`:** 키가 없을 때 `V`를 기본 생성한 뒤 대입 연산을 추가로 실행합니다(기본 생성자 필수).
* **`m.emplace(key, make_heavy())`:** 키가 **이미 존재할 때도** 구현체가 임시 노드를 먼저 힙에 생성했다가 버릴 수 있으며, `std::move(arg)`로 넘긴 인자가 이미 훔침당해 원본이 훼손될 수 있습니다.
* **C++17 `m.try_emplace(key, args...)`:** 키가 이미 존재하면 **단 `1B`의 노드 할당도 하지 않고 인자(`args...`)도 절대 이동하지 않은 채** 즉시 반환합니다. 조건부 삽입의 유일한 표준입니다.

**3. 핫 패스 힙 할당 `0회` — 스택 센티넬(`NodeBase`) 무재할당 LRU 리스트:** 캐시 히트마다 노드를 재할당하면 할당자 경합으로 p99 지연이 치솟습니다. `std::list::splice`로 노드를 옮기거나, 더 나아가 객체 내부에 `prev`/`next`를 둔 침투형 리스트와 **데이터 필드가 없는 스택 보초 노드(`NodeBase head_, tail_`)**를 결합하면 간접 참조와 분기를 모두 제거할 수 있습니다.
`NodeBase`를 클래스 값 멤버로 두면 `K`, `V`에 기본 생성자가 없어도 힙 할당 없이 보초가 구성되고, 빈 리스트에서도 `head_.next == &tail_` 불변식이 유지되어 **`head == nullptr` 분기 없이 포인터 대입 6줄(`O(1)`, `noexcept`, 무재할당)**만으로 LRU 승격이 끝납니다.

```cpp
#include <cassert>
#include <cstddef>
#include <memory>
#include <optional>
#include <string>
#include <unordered_map>
#include <utility>

void check_try_emplace() {
    std::unordered_map<std::string, std::unique_ptr<int>> m;
    m.try_emplace("k1", std::make_unique<int>(10));

    auto backup = std::make_unique<int>(99);
    auto [it, ok] = m.try_emplace("k1", std::move(backup));
    assert(!ok && backup != nullptr && *backup == 99); // 중복 키일 때 인자 이동 없음!
}

template <typename K, typename V>
class SentinelLRUCache {
    struct NodeBase {
        NodeBase* prev{nullptr};
        NodeBase* next{nullptr};
    };
    struct Node : NodeBase {
        K key;
        V value;
        template <typename Val>
        Node(const K& k, Val&& v) : key(k), value(std::forward<Val>(v)) {}
    };

    void detach(NodeBase* n) noexcept {
        n->prev->next = n->next;
        n->next->prev = n->prev;
    }
    void attach_head(NodeBase* n) noexcept {
        n->next = head_.next;
        n->prev = &head_;
        head_.next->prev = n;
        head_.next = n;
    }
    void move_to_head(NodeBase* n) noexcept {
        detach(n);      // nullptr 분기 0회, 런타임 재할당 0회
        attach_head(n);
    }

    std::size_t cap_;
    NodeBase head_, tail_; // 스택(인라인) 더미 센티넬
    std::unordered_map<K, Node*> map_;

public:
    explicit SentinelLRUCache(std::size_t cap) : cap_(cap) {
        head_.next = &tail_;
        tail_.prev = &head_;
    }
    ~SentinelLRUCache() {
        for (NodeBase* cur = head_.next; cur != &tail_;) {
            NodeBase* nxt = cur->next; // delete 전 다음 포인터 선행 백업
            delete static_cast<Node*>(cur);
            cur = nxt;
        }
    }
    SentinelLRUCache(const SentinelLRUCache&) = delete;
    SentinelLRUCache& operator=(const SentinelLRUCache&) = delete;

    std::optional<V> get(const K& key) {
        auto it = map_.find(key);
        if (it == map_.end()) return std::nullopt;
        move_to_head(it->second);
        return it->second->value;
    }

    template <typename Val>
    void put(const K& key, Val&& val) {
        if (cap_ == 0) return;
        if (auto it = map_.find(key); it != map_.end()) {
            it->second->value = std::forward<Val>(val);
            move_to_head(it->second);
            return;
        }
        if (map_.size() >= cap_) {
            auto* victim = static_cast<Node*>(tail_.prev);
            detach(victim);
            map_.erase(victim->key);
            delete victim;
        }
        Node* n = new Node(key, std::forward<Val>(val));
        attach_head(n);
        map_.try_emplace(n->key, n);
    }
};
```

---

<a id="string-view-nul-pitfalls-and-cpp20-span"></a>
### `8.9` 비소유 뷰(Non-owning View)의 양날의 검: `std::string_view`(임시 문자열 바인딩 Dangling · `NUL` 비종료 C API 전달 버그)와 `std::span<T>` 연속 메모리 슬라이싱

`const std::string&` 매개변수는 SSO 한계를 넘는 C 문자열 리터럴(`"GET /api/v2/health HTTP/1.1"`)이나 부분 문자열(`substr`)을 받을 때마다 **임시 `std::string` 힙 할당과 복사를 강제**했습니다. C++17 **`std::string_view`**는 소유권 없이 `{const char* ptr, size_t len}` **`16B` 값 쌍**만 복사해 제로카피 슬라이싱(`O(1)`)을 달성하지만, 두 가지 대형 프로덕션 사고를 동반합니다.

**1. 수명 역전(Lifetime Inversion) Dangling UAF:** `const std::string&`와 달리 값 타입인 **`std::string_view`에는 임시 객체 수명 연장 규칙이 적용되지 않습니다.** 따라서 `std::string_view sv = get_header_string();`처럼 우측값 임시 문자열을 바인딩하거나 지역 `std::string`의 뷰를 함수 밖으로 반환하면, 문장·블록 종료 즉시 원본 버퍼가 해제되어 100% UAF가 발생합니다. **원칙적으로 함수 매개변수로만 값 전달**하고, 멤버·반환값 저장은 소유 주체의 수명이 더 길다는 불변식이 명확할 때만 허용해야 합니다.

**2. `NUL`(`'\0'`) 종료 불변식 파괴와 C API OOB Read:** [`languages/c.md`](./c.md) `2.5절`에서 확인했듯 `fopen`, `printf("%s")`, `atoi` 등 C API는 버퍼 끝의 `'\0'`을 전제합니다. 하지만 `sv.substr(0, 5)`나 `remove_suffix`를 거친 **`sv.data()` 끝에는 `'\0'`이 없으므로**, 이를 C API에 그대로 넘기면 인접 메모리를 줄줄이 읽는 **OOB Read / 정보 유출 사고**가 터집니다. 출력은 길이 지정 포맷 **`%.*s`**(또는 `std::format`)를 쓰고, 숫자 파싱은 `[ptr, ptr + size)`만 읽는 **`std::from_chars`**, 파일 열기 등 `NUL` 필수 경계는 명시적 `std::string(sv).c_str()` 변환을 거쳐야 합니다.

**3. C 배열 붕괴를 대체하는 C++20 `std::span<T>`:** [`languages/c.md`](./c.md) `2.1절`의 포인터+길이 쌍(`const uint8_t* buf, size_t len`) 배열 붕괴 문제는 C++20 **`std::span<T>`**(원시 바이트는 `std::span<const std::byte>`)로 완전 해결됩니다. `subspan`으로 경계 안전 슬라이싱을 수행하며, 고정 크기 헤더·해시에 **정적 범위 `std::span<const uint8_t, N>`**을 쓰면 단일 포인터(`8B`) 크기로 줄어들면서 잘못된 길이의 배열 전달을 **컴파일 타임에 차단**합니다.

```cpp
#include <cassert>
#include <charconv>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <span>
#include <string_view>
#include <system_error>
#include <vector>

bool parse_port(std::string_view line, std::string_view& host, std::uint16_t& port) {
    // ❌ 금지: std::string_view sv = get_temp_string(); -> 세미콜론 직후 UAF!
    const auto pos = line.rfind(':');
    if (pos == std::string_view::npos) return false;

    host = line.substr(0, pos); // 비-NUL 종료 뷰(뒤에 ':' 잔류), 힙 복사 0회
    auto port_sv = line.substr(pos + 1);
    auto [ptr, ec] = std::from_chars(port_sv.data(), port_sv.data() + port_sv.size(), port);
    return ec == std::errc{} && ptr == port_sv.data() + port_sv.size();
}

void log_host_safe(char* out, std::size_t cap, std::string_view host) {
    // ❌ printf("%s", host.data()) 금지 -> 반드시 %.*s로 길이 제한!
    std::snprintf(out, cap, "%.*s", static_cast<int>(host.size()), host.data());
}

bool check_magic(std::span<const std::byte, 4> hdr) noexcept { // 정적 범위 4B 강제
    return hdr[0] == std::byte{0x89} && hdr[1] == std::byte{'P'};
}

std::span<const std::byte> slice_payload(std::span<const std::byte> frame) {
    if (frame.size() < 4 || !check_magic(frame.first<4>())) return {};
    return frame.subspan(4);
}
```

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **물리 레이아웃 & SSO** | `vector`는 연속 배열 `1.5x~2x` 확장, `string`은 `15~22B` 이하 SSO 스택 저장, `deque`는 청크 맵 2단 구조 | 스파이크 후 `vec.clear()`만 호출해 대용량 `capacity`가 RSS에 영구 잔류 | 미재사용 버퍼는 `shrink_to_fit()` 반납, 연속 버퍼 `data()`가 필요하면 `vector` 사용 |
| **무효화 불변식** | `vector` 재할당 시 전부 무효화; `unordered_map` 리해싱 시 **반복자는 무효화되나 원소 `V*`/`V&`는 유지** | `vec[0]` 참조 보유 중 `push_back` UAF, 멀티스레드 맵 동시 `erase`로 생 포인터 UAF | `vector`는 `reserve()` 또는 인덱스 보관, 공유 맵 행은 `unordered_map<K, shared_ptr<Row>>` 분리 |
| **순회 중 안전 삭제** | `erase(it)` 즉시 노드가 해제되며 다음 유효 반복자를 반환 | 루프 내 `m.erase(it); ++it;` 호출로 해제된 노드 역참조 UAF | `it = m.erase(it)` 분기 적용 또는 C++20 `std::erase_if` 사용 |
| **인플레이스 & LRU** | `try_emplace`는 중복 키일 때 할당·이동을 생략; `NodeBase` 센티넬은 빈 리스트 분기를 제거 | `emplace` 중복 키 실패 시 이동 인자 유실, `emplace_back(new T)` 예외 시 누수 | `make_unique` + `push_back`/`try_emplace` 조합, 핫 패스 LRU는 스택 센티넬 포인터 조작 |
| **`string_view` & `span`** | `{ptr, len}` `16B` 비소유 값 뷰; 임시 수명 연장 없음, `data()` 끝 `'\0'` 보장 없음 | 임시 `string` 바인딩 즉시 UAF, `substr` 뒤 `sv.data()`를 C API에 넘겨 OOB Read | 매개변수 값 전달 한정, `%.*s`·`from_chars` 사용, 연속 버퍼는 `std::span<const T>` 슬라이싱 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `std::unordered_map`이 리해싱될 때 기존 반복자와 원소 포인터(`V*`)는 각각 어떻게 되나요?**
>   **A.** 새 버킷 배열로 체인이 재구성되므로 모든 반복자는 무효화되지만, 개별 체이닝 노드 객체 자체는 재할당 없이 포인터만 다시 연결되므로 원소에 대한 포인터와 참조(`V*`/`V&`)는 유효하게 유지됩니다.
> * **Q. `std::deque`는 `push_back` 시 원소 주소가 유지되는데 왜 기본 컨테이너로 `vector` 대신 쓰지 않나요?**
>   **A.** 고정 청크들의 2단 간접 구조라 단일 연속 메모리(`data()`)가 없어 C API 호환성과 캐시 지역성이 떨어지고, 양끝 삽입 시 참조는 유지돼도 반복자는 모두 무효화되기 때문입니다.
> * **Q. 해시 맵에 `std::unique_ptr`을 조건부 삽입할 때 왜 `emplace` 대신 `try_emplace`를 써야 하나요?**
>   **A.** `emplace`는 키가 이미 존재할 때도 임시 노드 생성 과정에서 `std::move`로 넘긴 인자를 훔쳐 비워 버릴 수 있지만, `try_emplace`는 중복 키일 때 할당도 인자 이동도 전혀 하지 않음을 보장하기 때문입니다.
> * **Q. `std::string_view`가 부르는 가장 치명적인 실무 버그 두 가지는 무엇인가요?**
>   **A.** 임시 `std::string` 반환값을 바인딩해 즉시 Use-After-Free가 나는 수명 역전 버그와, `'\0'` 종료가 보장되지 않는 `sv.data()`를 `fopen`이나 `printf("%s")` 같은 C API에 넘겨 인접 메모리를 읽는 OOB Read 버그입니다.

---

## 구획 7. Modern C++20 동시성 수명 규율: RAII 락 가드, `jthread`/`stop_token`, `atomic_ref` (`9.2 → 10.0`)

---

<a id="cpp-data-race-ub-and-raii-scoped-lock"></a>
### `9.2` [Bridge 6] C++ 메모리 모델의 Data Race UB와 RAII 잠금 설계: `lock_guard` · `unique_lock` · 다중 교착 회피 `scoped_lock`, 락 점유 중 외부 I/O·콜백 분리 원칙

하드웨어 원자 명령과 메모리 배리어([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cas-atomics-and-memory-barriers)(`4.0절`), Futex 수면·기상과 조건변수 원리([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#futex-mutex-and-condvar) `5.2절`), 데드락 코프만 4조건([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#deadlock-conditions-and-prevention) `5.6절`) 위에서 C++ 서버를 작성할 때 가장 먼저 직면하는 벽은 하드웨어가 아니라 **C++11~20 추상 기계(Abstract Machine)의 언어 규칙**입니다. 두 스레드가 동기화(Happens-Before) 없이 **동일한 메모리 위치(Memory Location)**에 접근하고 최소 하나가 쓰기이며 둘 다 원자 연산이 아니면, 단순히 바이트가 섞여 읽히는 '찢어진 값(Torn Read)'에 그치지 않고 **즉시 언어 차원의 Undefined Behavior(Data Race UB)**가 성립합니다.

최적화 컴파일러(`-O2`)는 적법한 코드에 Data Race가 없다고 단정하고 명령어를 변형하므로 두 가지 실무 참사가 발생합니다.
* **루프 호이스팅(Loop Hoisting) 동결:** 비원자 `bool done = false;`를 두고 워커가 `while (!done) { /* 순수 연산 */ }`을 돌면, 컴파일러는 루프 내부에 `done` 변경이나 배리어가 없음을 보고 메모리 로드를 루프 밖으로 한 번만 끌어올려 `if (!done) for (;;);` 무한 루프 기계어로 바꾸어 버립니다. 캐시 일관성이 있는 `x86-64`에서도 다른 스레드의 `done = true;` 쓰기가 레지스터만 보는 워커에 영영 도달하지 않습니다.
* **인접 비트필드(Bit-field) 단일 메모리 위치 함정:** C++ 표준에서 일반 스칼라 멤버는 각자 독립된 메모리 위치를 갖지만, **연속 선언된 0이 아닌 길이의 비트필드들은 단일 메모리 위치를 공유**합니다. `struct State { uint32_t a : 1; uint32_t b : 1; };`에서 스레드 1이 `a`만 쓰고 스레드 2가 `b`만 써도 동일한 하위 워드에 비원자 RMW가 겹쳐 즉시 **Data Race UB**가 됩니다. 동시 갱신 필드는 개별 `uint8_t`/`bool`로 쪼개거나 사이에 길이 0 비트필드(`uint32_t : 0;`) 경계를 삽입해야 합니다.

또한 예외가 존재하는 C++에서 수동 `mtx.unlock()`에 의존하면 예외로 스택이 되감길 때 락이 영구 고착되므로, 목적에 맞는 **표준 RAII 락 래퍼 4종**을 선택해야 합니다. 이때 변수 이름을 빠뜨려 `std::lock_guard<std::mutex>(mtx_);`처럼 쓰면 이름 없는 임시 객체가 만들어져 **그 줄 세미콜론(`;`)에서 즉시 잠금이 풀리는 고전 실수**가 발생하므로 반드시 지역 변수명을 붙여야 합니다.

| RAII 락 래퍼 | 이동 · 수동 선해제 | 동작 메커니즘 및 오버헤드 | 실무 표준 선택 기준 |
| :--- | :--- | :--- | :--- |
| **`std::lock_guard<M>`** | 이동·`unlock()` 불가입니다 | 뮤텍스 참조만 보유(추가 상태 `0B`)하며 스코프 진입·탈출에 잠금·해제를 일치시킵니다 | 단일 뮤텍스를 스코프 끝까지 단순 보호할 때 쓰는 최경량 기본 래퍼입니다 |
| **`std::unique_lock<M>`** | 이동·`unlock()` 가능합니다 | 소유 여부 플래그와 `defer_lock` 등을 지원하며 컨테이너(`vector`) 보관이 가능합니다 | 조건변수 대기, **임계 구역 탈출 전 명시적 `unlock()` 선해제**, 동적 다중 잠금 보관에 필수입니다 |
| **`std::scoped_lock<M...>`** | 이동·`unlock()` 불가입니다 | C++17 도입. 2개 이상 뮤텍스 전달 시 `std::lock` 교착 회피 알고리즘으로 잠급니다 | **컴파일 타임에 개수가 고정된 다중 뮤텍스**를 데드락 없이 잠글 때([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#deadlock-conditions-and-prevention) `5.6절`) 선택합니다 |
| **`std::shared_lock<SM>`** | 이동·`unlock()` 가능합니다 | `std::shared_mutex`의 읽기 공유 잠금을 획득합니다(쓰기는 `unique_lock` 등을 씁니다) | 읽기 비중이 압도적이고 임계 구역 비용이 충분히 큰 조회 경로에만 제한적으로 사용합니다 |

다중 재고 차감 후 외부 결제(PG 네트워크 I/O)를 부르는 실전 경로(`cwp:cpp/02`)에서는 `std::scoped_lock`만으로 부족합니다. `scoped_lock`은 인자 수가 컴파일 타임에 고정되어 런타임 가변 길이 장바구니(`std::vector<OrderItem>`)를 받을 수 없고, 락을 쥔 채 PG I/O나 외부 콜백(Alien Method)을 호출하면 지연 동안 전체 워커가 직렬 동결되거나 재진입 교착이 터집니다. 따라서 **① 요청 내 중복 ID를 먼저 병합해 자기 교착을 막고 `product_id` 오름차순으로 `unique_lock` 벡터를 잡은 뒤 검증·선차감(예약)만 나노초 단위로 마치고 락을 해제(`clear()`)하며, ② 락 밖에서 외부 I/O를 호출하고 실패·예외 시 동일 순서로 재잠금해 보상 복원(Compensation)**해야 합니다.

```cpp
#include <algorithm>
#include <cstdint>
#include <functional>
#include <mutex>
#include <vector>

struct Product {
    std::uint64_t id;
    std::int32_t stock;
    std::mutex mtx;
};

struct OrderLine {
    Product* product; // product->id 기준 정렬 대상
    std::int32_t qty;
};

// 2단계 예약-확정/보상: [오름차순 잠금 + 선차감] -> [락 해제 후 외부 PG I/O] -> [실패 시 재잠금 보상]
inline bool checkout_two_phase(std::vector<OrderLine> lines,
                               const std::function<bool()>& pg_request) {
    if (lines.empty()) return true;

    // 1. product_id 오름차순 정렬 후 중복 품목 병합 (동일 비재귀 mutex 이중 잠금 Self-Deadlock 차단)
    std::sort(lines.begin(), lines.end(), [](const OrderLine& a, const OrderLine& b) {
        return a.product->id < b.product->id;
    });
    std::vector<OrderLine> merged;
    merged.reserve(lines.size());
    for (const auto& line : lines) {
        if (!line.product || line.qty <= 0) return false;
        if (!merged.empty() && merged.back().product == line.product) {
            merged.back().qty += line.qty;
        } else {
            merged.push_back(line);
        }
    }

    auto compensate = [&]() noexcept {
        std::vector<std::unique_lock<std::mutex>> locks;
        locks.reserve(merged.size());
        for (const auto& m : merged) locks.emplace_back(m.product->mtx);
        for (const auto& m : merged) m.product->stock += m.qty;
    };

    // 2. 정렬 순서 잠금 후 [전수 검증] -> [선차감] 수행 뒤 즉시 row_locks 해제
    {
        std::vector<std::unique_lock<std::mutex>> row_locks;
        row_locks.reserve(merged.size());
        for (const auto& m : merged) row_locks.emplace_back(m.product->mtx);
        for (const auto& m : merged) {
            if (m.product->stock < m.qty) return false; // 부족 시 부분 차감 없이 자동 역순 해제
        }
        for (const auto& m : merged) m.product->stock -= m.qty;
        row_locks.clear(); // 외부 I/O 진입 전 명시적 선해제!
    }

    // 3. 락 밖에서 느린 외부 PG 네트워크 I/O 호출, 실패·예외 시 보상 트랜잭션 수행
    bool ok = false;
    try {
        ok = pg_request ? pg_request() : true;
    } catch (...) {
        compensate();
        throw;
    }
    if (!ok) {
        compensate();
        return false;
    }
    return true;
}
```

---

<a id="jthread-auto-join-and-stop-token"></a>
### `9.5` `std::thread` 미합류 `std::terminate()` 즉사 함정과 C++20 `std::jthread` RAII 자동 합류 · `std::stop_token` / `condition_variable_any` 협력적 취소

C++11 `std::thread`에는 치명적인 RAII 설계 결함이 있습니다. 실행 흐름이 살아 있는(`joinable() == true`) `std::thread`가 `join()`이나 `detach()` 없이 스코프를 벗어나 소멸자(`~thread()`)에 도달하면(예: 스레드 생성 직후 하위 함수가 예외를 던져 스택이 되감길 때), 런타임은 **프로세스 전체를 즉시 `std::terminate()`로 강제 사살**합니다. 그렇다고 소멸 직사를 피하려고 무심코 `detach()`를 호출하면, 호출자 함수가 반환되어 스택 프레임이 파괴된 뒤에도 백그라운드 스레드가 참조 캡처한 지역 변수를 계속 건드려 **Use-After-Free**(`systems-42:04-philo` 수명 교훈)가 터지는 진퇴양난에 빠집니다.

이를 언어 표준 RAII로 해결한 도구가 **C++20 `std::jthread`**(`<thread>`와 `<stop_token>` 헤더에 정의되며 `<jthread>`라는 헤더는 존재하지 않습니다)입니다.
* **자동 취소 요청 및 합류:** `~jthread()`는 `if (joinable()) { request_stop(); join(); }`을 자동 수행합니다. 워커 진입 함수의 첫 매개변수를 `std::stop_token`으로 선언하면 내부 `stop_source`의 토큰이 자동 전달되어 예외 되감기 시에도 안전하게 멈추고 합류합니다.
* **멤버 선언 순서의 철칙:** 클래스 멤버로 `std::jthread`를 둘 때는 워커가 접근하는 큐·뮤텍스·조건변수보다 **반드시 가장 마지막 줄에 선언**해야 합니다. C++ 소멸자는 멤버를 선언의 역순으로 파괴하므로, `jthread`가 윗줄에 있으면 큐와 뮤텍스가 먼저 파괴된 뒤에야 워커가 멈추려다 Use-After-Free를 일으킵니다.

나아가 수면 대기 중인 워커를 깨울 때도 **`std::stop_token` · `std::stop_callback` · `std::condition_variable_any`**를 결합하면 별도의 `bool stop_` 플래그가 필요 없습니다. `cv.wait(lock, stoken, [&]{ return !q.empty(); })`는 내부적으로 공유 중지 상태에 `stop_callback`을 원자적으로 등록하여, `wait` 진입 직전이나 수면 도중 `request_stop()`이 호출되면 Lost Wakeup 경쟁 없이 워커를 즉시 깨우고 `false`를 반환해 우아한 종료(Graceful Shutdown)를 완성합니다(소켓 등 외부 블로킹 핸들도 `std::stop_callback`에 `noexcept` 취소 람다를 등록해 동일하게 깨울 수 있습니다).

```cpp
#include <condition_variable>
#include <deque>
#include <functional>
#include <mutex>
#include <stop_token>
#include <thread>
#include <utility>

class GracefulWorker {
    std::mutex mtx_;
    std::condition_variable_any cv_;
    std::deque<std::function<void(std::stop_token)>> q_;
    // 반드시 가장 마지막 멤버로 선언: 소멸 시 ~jthread()가 제일 먼저 실행되어 큐·뮤텍스 파괴 전 합류 완료!
    std::jthread worker_;

public:
    GracefulWorker() : worker_([this](std::stop_token st) { loop(st); }) {}
    GracefulWorker(const GracefulWorker&) = delete;
    GracefulWorker& operator=(const GracefulWorker&) = delete;
    ~GracefulWorker() = default; // 자동 request_stop() -> cv_ 즉시 기상 -> join()

    bool post(std::function<void(std::stop_token)> task) {
        if (worker_.get_stop_token().stop_requested()) return false;
        {
            const std::scoped_lock lk(mtx_);
            q_.push_back(std::move(task));
        }
        cv_.notify_one();
        return true;
    }

private:
    void loop(std::stop_token stoken) {
        while (true) {
            std::function<void(std::stop_token)> task;
            {
                std::unique_lock<std::mutex> lk(mtx_);
                // 별도 bool stop_ 없이도 중지 요청 시 즉시 깨어나며, 큐가 비었으면 false를 반환해 종료함
                if (!cv_.wait(lk, stoken, [this] { return !q_.empty(); })) {
                    return;
                }
                task = std::move(q_.front());
                q_.pop_front();
            }
            if (task) task(stoken); // 락 밖에서 작업 실행
        }
    }
};
```

---

<a id="packaged-task-exception-ptr-latch-barrier"></a>
### `9.8` 비동기 결과·예외 파이프라인: `std::packaged_task`/`future`, 워커 스레드 예외 `std::exception_ptr` 포획·재전파, C++20 `std::latch` · `std::barrier`

C++의 예외 되감기는 단일 스레드 콜 스택 안에서만 작동합니다. 워커 스레드 진입 함수 바깥으로 미처리 예외가 빠져나가면 메인 스레드의 `try-catch`로 전달되지 않고 **그 즉시 `std::terminate()`가 호출되어 서버가 죽습니다**. 따라서 스레드 경계를 넘는 작업은 반드시 결과·예외 운반 파이프라인을 갖춰야 합니다.

단일 비동기 태스크에서는 `<future>`의 **`std::promise` / `std::packaged_task`와 `std::future`**가 공유 상태(Shared State)를 통해 반환값과 예외를 자동 전달합니다. 워커가 `packaged_task`를 실행할 때 던져진 예외는 공유 상태에 포획되었다가 소비자가 `future.get()`을 호출하는 스레드에서 그대로 재발생합니다(실행 전 태스크가 폐기되어도 `broken_promise` 예외가 설정되어 소비자가 영구 대기하지 않습니다). 단, 실무에서는 두 가지 함정을 조심해야 합니다. 첫째, `std::packaged_task`는 복사 불가능한 **이동 전용 객체**이므로 복사 가능성을 요구하는 C++20 `std::function<void()>` 큐에 넣을 때는 `std::make_shared`로 감싸 캡처해야 합니다. 둘째, `std::async`를 기본 정책(`async | deferred`)으로 쓰면 폭주 시 스레드가 무한 생성되거나 반대로 `get()` 호출 전까지 실행이 미뤄지는 지연 평가(`deferred`)에 빠져 타임아웃 제어가 깨지므로 명시적 스레드풀을 써야 합니다.

수만 개 청크를 원자 카운터로 락 없이 나눠 처리하는 데이터 병렬 루프(`systems-42:05-raytracer`, `cwp:cpp/01`)에서는 조각마다 `future` 힙 상태를 만드는 대신, 워커 내부 `catch (...)`에서 **`std::current_exception()`**으로 예외 객체를 **`std::exception_ptr`**에 포획하고 취소 신호를 전파합니다. 이때 핵심은 **반드시 모든 형제 워커들이 완전히 `join()`된 뒤에야 호출 스레드에서 `std::rethrow_exception(ep)`을 실행**하는 것입니다. 합류 전에 먼저 예외를 던지면 스택의 지역 뮤텍스와 원자 카운터가 파괴되어 아직 멈추는 중인 워커들이 Use-After-Free를 일으킵니다.

또한 수동 뮤텍스+조건변수 카운터를 대체하는 C++20 **`std::latch`**(`<latch>`, 일회성 카운트다운 기동·완료 게이트)와 **`std::barrier`**(`<barrier>`, 매 페이즈 종료 시 단 하나의 스레드가 `noexcept` 완료 콜백을 수행하고 카운트를 자동 리셋하는 다회성 장벽 — 중도 퇴장 워커는 `arrive_and_drop()` 호출 필수)를 쓰면 페이즈 동기화 버그를 깔끔히 없앨 수 있습니다.

```cpp
#include <atomic>
#include <barrier>
#include <cstddef>
#include <exception>
#include <functional>
#include <future>
#include <latch>
#include <memory>
#include <mutex>
#include <stop_token>
#include <thread>
#include <vector>

// 이동 전용 packaged_task를 std::function 작업 큐에 안전히 적재하는 헬퍼
template <typename F>
std::future<void> enqueue_packaged(std::vector<std::function<void()>>& q, F&& fn) {
    auto task = std::make_shared<std::packaged_task<void()>>(std::forward<F>(fn));
    std::future<void> fut = task->get_future();
    q.emplace_back([task] { (*task)(); });
    return fut;
}

// 기동 latch + 락프리 인덱스 분배 + 워커 예외 exception_ptr 포획 후 전수 합류 뒤 재전파
inline void parallel_for_chunks(std::size_t total, std::size_t n_workers,
                                const std::function<void(std::size_t, std::stop_token)>& fn) {
    if (total == 0) return;
    if (n_workers == 0) n_workers = 1;

    std::atomic<std::size_t> next_idx{0};
    std::stop_source stop_src;
    std::latch start_gate(static_cast<std::ptrdiff_t>(n_workers));
    std::mutex ex_mtx;
    std::exception_ptr first_ex{nullptr};

    {
        std::vector<std::jthread> workers;
        workers.reserve(n_workers);
        for (std::size_t w = 0; w < n_workers; ++w) {
            workers.emplace_back([&] {
                auto st = stop_src.get_token();
                start_gate.arrive_and_wait(); // 전 워커 준비 완료 후 동시 출발
                while (!st.stop_requested()) {
                    std::size_t i = next_idx.fetch_add(1, std::memory_order_relaxed);
                    if (i >= total) break;
                    try {
                        fn(i, st);
                    } catch (...) {
                        {
                            const std::scoped_lock lk(ex_mtx);
                            if (!first_ex) first_ex = std::current_exception();
                        }
                        stop_src.request_stop();
                        next_idx.store(total, std::memory_order_relaxed);
                        break;
                    }
                }
            });
        }
    } // <--- 모든 jthread가 100% 합류된 뒤에만 아래 줄로 진입 (지역 변수 UAF 원천 차단)

    if (first_ex) std::rethrow_exception(first_ex);
}

// 다회성 std::barrier: 페이즈마다 도착 완료 시 딱 1개 스레드가 noexcept 스왑 콜백 실행
inline std::size_t run_phased_barrier(std::size_t n_workers, std::size_t phases) {
    std::size_t swap_count = 0;
    std::barrier phase_sync(static_cast<std::ptrdiff_t>(n_workers),
                            [&]() noexcept { ++swap_count; });
    std::vector<std::jthread> workers;
    for (std::size_t w = 0; w < n_workers; ++w) {
        workers.emplace_back([&] {
            for (std::size_t p = 0; p < phases; ++p) phase_sync.arrive_and_wait();
        });
    }
    return swap_count;
}
```

---

<a id="atomic-alignas64-atomic-ref-and-steady-clock"></a>
### `10.0` `std::atomic<T>` Trivial 제약과 `alignas(64)` 통계 격리, 비원자 버퍼 위에 투사하는 C++20 `std::atomic_ref<T>` 정렬·수명 계약, `std::chrono::steady_clock` 단조 시계 강제

원자 명령과 메모리 배리어의 하드웨어 원리는 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cas-atomics-and-memory-barriers)(`4.0절`)에서 다루었으므로, 마지막 절에서는 C++ 타입 시스템이 보장하는 원자성·캐시 격리·시간 불변식을 정리합니다.

첫째, **`std::atomic<T>`의 타입 제약과 `alignas(64)` 격리**입니다. `T`는 비트 단위 복사가 가능한 **`TriviallyCopyable`**이어야 합니다. 단, `32B` 구조체처럼 CPU 단일 원자 명령 폭을 넘는 타입을 넣으면 컴파일은 통과하더라도 표준 라이브러리가 **내부 숨겨진 스핀락 테이블로 폴백**합니다. 이는 시그널 핸들러 교착과 프로세스 간 공유 메모리(`mmap`) 원자성 파괴를 부르므로, 저지연·공유 메모리 경로에서는 반드시 **`static_assert(std::atomic<T>::is_always_lock_free)`**로 컴파일 타임 검증을 걸어야 합니다. 또한 멀티스레드 워커별 통계 카운터 배열(`systems-42:05`, `cwp:cpp/01`)은 인접 슬롯이 한 캐시 라인에 묶여 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#mesi-coherence-and-false-sharing) `1.2절`의 거짓 공유가 터지지 않도록 **`alignas(64)`** 구조체로 감싸 물리 캐시 라인을 분리합니다.

둘째, **C++20 `std::atomic_ref<T>`**(`<atomic>`)입니다. 평시 `95%` 구간에서는 단일 스레드나 SIMD로 고속 처리하는 일반 배열(`std::vector<std::uint64_t>` 또는 공유 메모리 버퍼)에 대해, 복사 불가능한 `std::atomic` 래핑 없이 **특정 병렬 단계에서만 원소 참조(`T&`) 위에 원자 연산을 투사**합니다. 단, 위반 시 즉시 UB가 되는 **3대 계약**을 지켜야 합니다. ① `atomic_ref`가 하나라도 살아 있는 구간 동안 대상 객체는 **오직 `atomic_ref`를 통해서만 배타적으로 접근**해야 하며(비원자 읽기·쓰기 혼용 금지, 스레드 합류나 `barrier`로 페이즈 분리), ② 대상 주소가 `alignof(T)`보다 더 엄격할 수 있는 **`std::atomic_ref<T>::required_alignment` 정렬**을 만족해야 하고, ③ 비소유 참조이므로 대상 버퍼의 수명과 재할당 금지가 보장되어야 합니다.

셋째, 시간 측정의 마지막 철칙인 **`std::chrono::steady_clock` 단조 시계 강제**(`cwp:cpp/02`)입니다. 벽시계인 `std::chrono::system_clock`은 NTP 시간 보정, 윤초, 운영자 시각 변경 시 **과거로 역행하거나 미래로 점프**하여 토큰 버킷 잔량을 음수로 깎아 먹거나 `cv.wait_until` 타임아웃을 수십 초 동결시킵니다. 모든 경과 시간·율 제한·타임아웃 함수는 물리적 단조 증가가 보장되는 **`steady_clock::time_point`**만 받도록 타입 시그니처를 고정해 `system_clock` 오용을 컴파일 타임에 차단해야 합니다.

```cpp
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <mutex>
#include <thread>
#include <vector>

// 1. 64B 캐시 라인 격리 통계 슬롯 + 하드웨어 Lock-free 컴파일 타임 단언
struct alignas(64) WorkerStatSlot {
    std::atomic<std::uint64_t> count{0};
    static_assert(std::atomic<std::uint64_t>::is_always_lock_free);
};
static_assert(sizeof(WorkerStatSlot) == 64);

// 2. 일반 비원자 벡터 위에 병렬 페이즈 동안만 C++20 std::atomic_ref 투사
inline void accumulate_bins_atomic_ref(const std::vector<std::size_t>& inputs,
                                       std::vector<std::uint64_t>& plain_bins,
                                       std::vector<WorkerStatSlot>& stats) {
    static_assert(std::atomic_ref<std::uint64_t>::is_always_lock_free);
    static_assert(alignof(std::uint64_t) >= std::atomic_ref<std::uint64_t>::required_alignment);
    if (stats.empty() || plain_bins.empty()) return;

    {
        std::vector<std::jthread> pool;
        pool.reserve(stats.size());
        for (std::size_t w = 0; w < stats.size(); ++w) {
            pool.emplace_back([&, w] {
                std::uint64_t local = 0;
                for (std::size_t i = w; i < inputs.size(); i += stats.size()) {
                    std::atomic_ref<std::uint64_t> ref(plain_bins[inputs[i] % plain_bins.size()]);
                    ref.fetch_add(1, std::memory_order_relaxed); // 생존 구간 내 atomic_ref 배타 접근
                    ++local;
                }
                stats[w].count.fetch_add(local, std::memory_order_relaxed);
            });
        }
    } // <--- 전 워커 합류 완료 후에는 plain_bins를 다시 일반 비원자/SIMD 버퍼로 안전히 읽음
}

// 3. system_clock 전달 시 컴파일 에러를 내는 steady_clock 전용 토큰 버킷
class SteadyTokenBucket {
public:
    using Clock = std::chrono::steady_clock;
    static_assert(Clock::is_steady);

private:
    std::mutex mtx_;
    double cap_;
    double rate_;
    double tokens_;
    Clock::time_point last_;

public:
    SteadyTokenBucket(double cap, double rate, Clock::time_point now = Clock::now())
        : cap_(cap), rate_(rate), tokens_(cap), last_(now) {}

    bool allow(double* retry_after_sec = nullptr, Clock::time_point now = Clock::now()) {
        const std::scoped_lock lk(mtx_);
        const double elapsed = std::chrono::duration<double>(now - last_).count();
        if (elapsed > 0.0) {
            tokens_ = std::min(cap_, tokens_ + elapsed * rate_);
            last_ = now;
        }
        if (tokens_ >= 1.0) {
            tokens_ -= 1.0;
            if (retry_after_sec) *retry_after_sec = 0.0;
            return true;
        }
        if (retry_after_sec) *retry_after_sec = (1.0 - tokens_) / rate_;
        return false;
    }
};
```

이것으로 [`languages/c.md`](./c.md)의 비트 표현과 포인터 Provenance, 수동 `goto cleanup` 역순 해제(`0.0 → 10.0`)에서 출발해, 객체 수명과 이동 시맨틱, 결정론적 RAII, 제로 오버헤드 템플릿·Concepts, 그리고 C++20의 `jthread`/`stop_token`·`atomic_ref`·`steady_clock` 규율(`10.0`)까지 이어진 여정을 마쳤습니다. C++의 본질은 기계를 가리는 것이 아니라, C에서 사람의 주의력에 기대던 메모리·소유권·동시성·시간 불변식을 **컴파일러가 강제하는 타입과 스코프 계약**으로 승격시키는 데 있습니다.

---

### 구획 7 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **Data Race UB와 RAII 락 분리** | 비동기화 공유 쓰기(인접 비트필드 포함)는 언어 차원 UB이며, `scoped_lock`은 고정 다중 잠금 교착을 회피합니다 | `-O2` 루프 호이스팅 영구 동결, 임시 객체 `lock_guard(m);` 즉시 해제, 락 점유 중 외부 PG I/O로 전 워커가 멈춥니다 | 플래그 원자화·비트필드 분리, 동적 품목 ID 병합·정렬 `unique_lock` 선차감 후 **락 밖 I/O 및 실패 시 재잠금 보상**을 수행합니다 |
| **`std::jthread`와 협력적 취소** | 소멸 시 `request_stop()`과 `join()`을 자동 호출하며 `condition_variable_any`가 중지 콜백으로 대기 스레드를 깨웁니다 | 미합류 `std::thread` 예외 되감기 시 `std::terminate()` 즉사, `jthread`를 큐·뮤텍스보다 윗줄에 선언해 소멸 중 UAF가 터집니다 | `jthread` + `cv_any.wait(lk, stoken, pred)`를 쓰고 **클래스 가장 마지막 줄에 `jthread` 멤버를 선언**합니다 |
| **스레드 예외와 `latch`/`barrier`** | 스레드 밖 예외 탈출은 `std::terminate()`를 부르며 `exception_ptr`만이 스레드 경계 너머로 예외를 운반합니다 | 워커 예외로 프로세스 즉사, 형제 워커 합류 전 조기 `rethrow`로 지역 변수 파괴 UAF 발생, `async` 지연 실행으로 타임아웃이 깨집니다 | `packaged_task` 공유 포인터 래핑 또는 `current_exception()` 포획 후 **전 워커 합류 완료 뒤 `rethrow_exception`**을 호출합니다 |
| **`atomic_ref`와 `steady_clock`** | `atomic_ref<T>`는 비원자 객체에 임시 원자성을 투사하며, `steady_clock`은 물리적 단조 증가 시간만 표현합니다 | 큰 구조체 `atomic<T>`의 숨겨진 스핀락 폴백, `atomic_ref` 생존 중 비원자 혼용·비정렬 UB, NTP 역행 시 토큰이 음수로 붕괴합니다 | `is_always_lock_free`·`required_alignment` 정적 단언 및 `alignas(64)` 격리, 모든 타임아웃·율 제한에 `steady_clock`을 강제합니다 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. C++17 `std::scoped_lock`이 있는데도 장바구니 다중 상품 차감에서는 왜 품목 ID 정렬과 `std::vector<std::unique_lock<std::mutex>>`를 사용합니까?**
>   **A.** `std::scoped_lock`은 잠글 뮤텍스 개수가 컴파일 타임에 고정되어야 하므로 런타임 가변 개수 품목에는 중복 ID를 병합한 뒤 오름차순으로 `unique_lock` 벡터를 획득하고 외부 PG I/O 직전에 `clear()`로 선해제해야 하기 때문입니다.
> * **Q. 워커 스레드를 관리하는 클래스에서 `std::jthread` 멤버를 반드시 큐와 뮤텍스보다 가장 마지막 줄에 선언해야 하는 이유는 무엇입니까?**
>   **A.** C++ 소멸자는 멤버를 선언 역순으로 파괴하므로 `std::jthread`가 맨 아래에 있어야 큐와 뮤텍스가 파괴되기 전에 `~jthread()`가 먼저 워커를 중지·합류시켜 소멸 중 Use-After-Free를 막을 수 있기 때문입니다.
> * **Q. 병렬 루프 워커에서 `std::exception_ptr`에 예외를 포획한 뒤 모든 형제 워커가 `join()`될 때까지 재전파를 미뤄야 하는 이유는 무엇입니까?**
>   **A.** 워커 밖으로 예외를 그냥 흘리면 `std::terminate()`로 즉사하고, 형제 워커 합류 전에 호출 스레드가 먼저 예외를 던져 스택을 되감으면 아직 돌고 있는 워커들이 파괴된 지역 뮤텍스와 카운터를 참조해 Use-After-Free가 터지기 때문입니다.
> * **Q. 일반 배열 원소에 C++20 `std::atomic_ref<T>`를 씌울 때 어기면 즉시 UB가 되는 두 가지 핵심 계약은 무엇입니까?**
>   **A.** 대상 객체 주소가 `atomic_ref<T>::required_alignment` 정렬을 만족해야 하며, 그 객체를 가리키는 `atomic_ref`가 살아 있는 동안에는 어떤 스레드도 일반 비원자 접근을 섞지 않고 오직 `atomic_ref`로만 배타 접근해야 합니다.

---

## 부록 A. C++ 수명·이동·무효화·동시성 판독 퀴즈 및 Modern C++ 코드 리뷰 체크리스트

인터뷰나 프로덕션 코드 리뷰에서 가장 빈번히 놓치는 C++17/20 수명·이동·컨테이너·동시성 함정 7문항입니다. 먼저 버그 원인과 실행 결과를 예측한 뒤 해설을 확인하십시오.

### A.1 실전 수명 · 추론 · 동시성 판독 퀴즈 (7문항)

**Q1. `{}` 초기화와 `std::initializer_list` 오버로드 납치 (`0.3절`)**

```cpp
#include <cstddef>
#include <vector>

struct Sizes {
    std::size_t a;
    std::size_t b;
};

Sizes compare_vector_init() {
    std::vector<int> v1(5, 10);
    std::vector<int> v2{5, 10};
    return {v1.size(), v2.size()};
}
```

> **판독:** 반환값은 `{5, 2}`입니다. `v1(5, 10)`은 원소 `10`을 5개 채우는 생성자를 호출하지만, 중괄호 초기화 `v2{5, 10}`은 `std::initializer_list<int>` 생성자가 최우선 매칭되어 `[5, 10]` 두 원소만 담습니다. 원소 개수 예약·초기화 의도일 때는 `()` 생성자를 명시적으로 구분해야 합니다.

**Q2. 체이닝 메서드의 임시 객체 수명 연장 실패 (`1.3절`)**

```cpp
#include <string>

struct Builder {
    std::string text = "hello";
    Builder&& append_bang() && {
        text += "!";
        return static_cast<Builder&&>(*this);
    }
    const std::string& str() const { return text; }
};

void dangling_chain_demo() {
    // Builder{} 임시 객체는 세미콜론(;)에서 즉시 소멸!
    const std::string& ref = Builder{}.append_bang().str();
    (void)ref; // 이후 ref 읽기는 즉시 Use-After-Free!
}
```

> **판독:** `const T&`의 임시 객체 수명 연장은 **순수 `prvalue` 임시 객체 자체(또는 그 직접 멤버)에 직접 바인딩될 때만** 작동합니다. 중간에 멤버 함수(`str()`)를 거쳐 참조(`const std::string&`)로 반환받으면 컴파일러는 원본 임시 객체의 수명을 연장하지 않으므로, 문장 끝 세미콜론에서 `Builder{}`가 파괴되고 `ref`는 즉시 Dangling 참조가 됩니다.

**Q3. 소멸자 선언 하나가 부른 `std::vector` 재할당 성능 급락 (`1.9절`, `2.6절`)**

```cpp
#include <string>
#include <vector>

class LogBatch {
    std::vector<std::string> lines_;
public:
    LogBatch() = default;
    ~LogBatch() {} // 디버깅용으로 빈 소멸자만 추가함!
};
```

> **판독:** 사용자 정의 소멸자(`~LogBatch()`)를 선언하는 순간 C++ 표준 규칙에 의해 **암시적 이동 생성자와 이동 대입 연산자 자동 생성이 금지**됩니다(Rule of 5 위반). 그 결과 `std::vector<LogBatch>`가 용량을 2배로 늘리며 재할당할 때 `O(1)` 포인터 이동 대신 내부의 모든 `std::string`을 통째로 깊은 복사하며, 설령 이동 생성자를 직접 작성했더라도 **`noexcept`를 빼먹으면** 강한 예외 안전성을 지키기 위해 `std::vector`는 여전히 복사 생성자를 선택합니다.

**Q4. 완벽 전달 루프 안에서의 반복 `std::forward` (`6.9절`)**

```cpp
#include <string>
#include <utility>
#include <vector>

template <typename T>
void broadcast_twice_buggy(std::vector<std::string>& a,
                           std::vector<std::string>& b,
                           T&& msg) {
    a.push_back(std::forward<T>(msg));
    b.push_back(std::forward<T>(msg));
}
```

> **판독:** 호출자가 우측값(`std::string("alert")`)을 넘기면 첫 번째 `std::forward<T>(msg)`에서 `msg`의 내부 버퍼가 `a`로 이동(훔쳐짐)되어 `msg`는 빈 상태(Moved-from)가 됩니다. 직후 두 번째 `push_back`은 빈 문자열을 `b`에 넣는 데이터 유실 버그를 일으킵니다. 인자를 여러 곳에서 재사용할 때는 마지막 소비 지점 **단 한 곳에서만** `std::forward`를 호출하고 앞선 곳에서는 일반 좌측값(`msg`)으로 복사 전달해야 합니다.

**Q5. `std::vector` 참조 보유 중 `push_back` 재할당 UAF (`8.2절`)**

```cpp
#include <vector>

int self_push_bug(std::vector<int>& v) {
    v.push_back(42);
    const int& first = v[0];
    for (int i = 0; i < 100; ++i) {
        v.push_back(first); // 재할당 순간 first 참조 무효화!
    }
    return v.back();
}
```

> **판독:** `v.size() == v.capacity()`에 도달한 회차의 `v.push_back(first)` 내부에서 새 힙 버퍼가 할당되고 기존 버퍼가 해제될 수 있으며, `first`는 이미 해제될 옛 버퍼 주소를 가리키므로 재할당 이후 회차에서 **Use-After-Free**가 발생합니다. 참조 대신 값 복사본(`const int first_val = v[0];`)이나 인덱스를 보관하거나 `v.reserve()`로 예기치 않은 재할당이 일어나지 않도록 용량을 선확보해야 합니다.

**Q6. `std::string_view::substr`와 C 문자열 API(`NUL` 종료 가정) 충돌 (`8.9절`)**

```cpp
#include <cstdio>
#include <string_view>

void open_from_header_buggy(std::string_view raw_line) {
    // raw_line = "/tmp/data.bin HTTP/1.1"
    std::string_view path = raw_line.substr(0, 13); // "/tmp/data.bin"
    // 버그: path.data()는 13바이트 뒤에 NUL('\0')이 아니라 ' '이 이어짐!
    FILE* fp = std::fopen(path.data(), "rb");
    if (fp) std::fclose(fp);
}
```

> **판독:** `std::string_view::substr()`는 새 메모리를 할당하지 않고 포인터와 길이만 줄이므로, `path.data()` 뒤에는 `'\0'`이 없습니다. `NUL` 종료 문자열(`const char*`)을 요구하는 `std::fopen`에 `path.data()`를 그대로 넘기면 공백 뒤 `" HTTP/1.1"`까지 통째로 읽거나 버퍼 경계 밖까지 읽어 들어가 OOB Read 및 오동작을 일으킵니다. C API 경계에서는 명시적으로 `std::string(path).c_str()` 변환을 거쳐야 합니다.

**Q7. 클래스 멤버 선언 순서에 따른 `std::jthread` 소멸 중 UAF (`9.5절`)**

```cpp
#include <mutex>
#include <queue>
#include <stop_token>
#include <thread>

class WorkerBadOrder {
    std::jthread worker_; // 1번 선언 -> 가장 마지막에 소멸!
    std::mutex mtx_;      // 2번 선언 -> worker_보다 먼저 소멸!
    std::queue<int> q_;   // 3번 선언 -> 가장 먼저 소멸!
public:
    WorkerBadOrder()
        : worker_([this](std::stop_token st) {
              while (!st.stop_requested()) {
                  std::lock_guard<std::mutex> lk(mtx_);
                  if (!q_.empty()) q_.pop();
              }
          }) {}
};
```

> **판독:** C++ 클래스 멤버는 생성자 초기화 리스트 작성 순서와 무관하게 **클래스 내 선언의 역순(`q_` → `mtx_` → `worker_`)으로 소멸**합니다. 따라서 `WorkerBadOrder` 소멸 시 `worker_`가 정지 요청 및 `join`되기도 전에 `q_`와 `mtx_`가 먼저 파괴되어, 아직 돌고 있는 백그라운드 스레드가 파괴된 뮤텍스와 큐를 건드리는 치명적 **Use-After-Free**가 발생합니다. `std::jthread`(또는 스레드풀 핸들)는 자신이 참조하는 모든 데이터·뮤텍스 멤버보다 **반드시 클래스의 가장 마지막 멤버로 선언**해야 먼저 합류·종료된 뒤 안전하게 상태가 파괴됩니다.

---

### A.2 프로덕션 Modern C++ 코드 리뷰 10초 방어 체크리스트

| 점검 항목 | 위험 징후 (Red Flag) | 표준 교정 수칙 | 관련 절 |
| :--- | :--- | :--- | :---: |
| **소유권 표현** | 클래스 멤버나 함수 반환 타입에 소유 의도가 불분명한 원시 `T*` 및 수동 `new`/`delete` 노출 | 배타 소유는 `std::unique_ptr`, 공유 수명은 `std::shared_ptr`, 비소유 관찰만 참조(`T&`) 또는 뷰(`span`/`string_view`)로 분리 | `3.2`~`3.6`, `8.9` |
| **특수 멤버 & `noexcept`** | 소멸자만 직접 작성하고 복사/이동을 방치했거나, 이동 생성자/이동 대입에 `noexcept` 누락 | 기본은 **Rule of 0**; 직접 자원을 쥐면 **Rule of 5** 전수 명시 + 이동 연산자·소멸자에 `noexcept` 부착 | `1.9`~`2.6` |
| **다형성 계층** | `virtual` 메서드가 있는 기반 클래스에 `virtual ~Base() = default;` 누락, 또는 다형 객체를 값으로 전달 | 다형 기반 클래스는 `virtual` 소멸자(또는 `protected` 비가상 소멸자) 필수, 복사 슬라이싱 막기 위해 기반 클래스 복사 `= delete` | `5.1`~`5.5` |
| **콜백 재진입 수명** | 뮤텍스를 쥔 채 외부 콜백(`std::function`) 호출, 또는 원시 `Session*` 맵 순회 중 자기 삭제 허용 | 락 안에서 `shared_ptr`/`weak_ptr` 스냅샷만 복사한 뒤 **락을 풀고** 콜백 실행, 매 회차 연결 유효성 재검증 | `4.4`, `9.2` |
| **컨테이너 무효화** | `vector`/`unordered_map` 원소 참조·반복자를 쥔 채 `push_back`/`insert` 수행, 값 타입으로 `mutex` 직접 삽입 | 사전 `reserve` 또는 인덱스/노드 포인터(`unique_ptr<Row>`) 분리, 조건부 순회 삭제는 `std::erase_if` 일원화 | `8.2`~`8.5` |
| **스레드·시계 수명** | 수동 `std::thread` 미합류 경로 방치, `std::chrono::system_clock`으로 타임아웃·경과 시간 계산 | `std::jthread`를 클래스 최하단 멤버로 배치해 자동 취소·합류 보장, 모든 경과 시간·율 제한은 `steady_clock` 고정 | `9.5`, `10.0` |
