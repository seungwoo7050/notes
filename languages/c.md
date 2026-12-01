# C (C17 · POSIX) 인터뷰·실무 가이드북

이 문서는 시스템·네트워크·보안·런타임 계층을 다루는 엔지니어의 기술 인터뷰, 코드 리뷰, 메모리·동시성 장애 대응을 위한 **선형 가이드북**입니다. 출발선은 "기본 C 문법과 상위 애플리케이션 언어 경험이 있는 개발자"이며, 추상 기계·데이터 표현·포인터 레이아웃(구획 1~2) → Undefined Behavior·동적 할당자(구획 3~4) → 번역 단위·링킹/ABI·POSIX 시스템 프로그래밍(구획 5~6) 순으로 앞 절이 뒤 절의 선행 불변식이 됩니다.

## 이 문서의 사용법

- **적용 언어 배정 근거:** 하드웨어 주소 공간, 포인터 산술, Strict Aliasing, 유저 공간 할당자와 POSIX 시스템 콜 경계를 추상화 없이 직접 드러내기 위해 **C17 (POSIX)**를 단독 적용합니다.
- **하부 시스템 문서와의 경계:** CPU 캐시 계층(`64B`)·거짓 공유(`MESI`), 4단계 페이지 테이블·TLB·요구 페이징·`mmap`/`fsync`, Stack Canary·NX·ASLR 일반론, 하드웨어 `CAS`·메모리 배리어, 커널 IPC 4종 비교는 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#latency-hierarchy-and-ilp)(`0.0 → 6.4`) 및 [`05-security-and-sandboxing.md`](../cs/systems/05-security-and-sandboxing.md#memory-corruption-canary-nx-aslr)(`0.0`)에서 이미 다루었으므로 재서술하지 않고 절 링크로만 연결합니다. 이 문서는 그 하드웨어·커널 기저 위에서 **C17 표준 추상 기계, 컴파일러 최적화 규칙, 유저 공간 메모리 수명, ABI, POSIX 방어 규율**에만 집중합니다.
- **심화 절:** 제목에 `[심화]`가 붙은 절(`5.0`, `8.5`)은 첫 독서에서 건너뛰어도 뒤 절을 이해하는 데 지장이 없습니다.
- **표준 및 컴파일러 기준:** 모든 설명과 코드는 `ISO C17`(`-std=c17`) 및 `POSIX.1-2008`(`_POSIX_C_SOURCE 200809L`)을 기준으로 하며, 플랫폼 고유 확장(Linux `SO_PEERCRED`, `MADV_DONTDUMP`, macOS `LOCAL_PEERCRED` 등)은 조건부 전처리 가드로 구분합니다.
- **읽는 법:** 시간이 부족할 때는 각 구획 말미의 `10초 치트시트 & 면접 방어선`과 문서 끝 `부록 A`(C UB·메모리·POSIX 함정 판독 퀴즈 및 하드닝 플래그 치트시트)부터 스캔하십시오.

## 목차

- Part 1. C 추상 기계, 데이터 표현, 포인터와 메모리 레이아웃
  - 구획 1. C 추상 기계, 정수 표현, 승격과 산술 오버플로 방어 (`0.0 → 1.4`)
    - [`0.0` [Bridge 0] C 추상 기계(Abstract Machine)와 객체(`Object`)·유효 바이트(`unsigned char`)의 경계](#c-abstract-machine-and-object-bytes)
    - [`0.3` 고정 폭 정수(`stdint.h`, `size_t`, `ptrdiff_t`)와 2의 보수·엔디안 직렬화 규율](#stdint-twos-complement-and-endianness)
    - [`0.7` 정수 승격(Integer Promotion)과 통상 산술 변환: `signed`와 `unsigned`가 섞일 때 벌어지는 일](#integer-promotion-and-signed-unsigned-trap)
    - [`1.0` 부호 있는 오버플로(UB) vs 부호 없는 래핑, 그리고 `SIZE_MAX` 선행 산술 가드](#signed-overflow-ub-and-size-max-guards)
    - [`1.4` 비트 시프트 UB 경계와 `IEEE 754` 부동소수점(`NaN` 전파·누적 오차·고정 스텝 결정론) 주의점](#bit-shift-ub-and-ieee754-determinism)
  - 구획 2. 포인터 산술, 배열 붕괴, 구조체 정렬과 복합 리터럴 (`1.8 → 3.2`)
    - [`1.8` [Bridge 1] 주소와 타입 스케일링의 결합: 포인터 산술 규칙과 `one-past-the-end` 뺄셈 경계 검증](#pointer-arithmetic-and-one-past-end)
    - [`2.1` 배열의 포인터 붕괴(Decay), 다차원 연속 배열(`T (*p)[N]`) vs 포인터 배열(`T *p[N]`), `sizeof` 소실 함정](#array-decay-and-multidim-sizeof)
    - [`2.5` `NUL` 종료 불변식과 버퍼 연산 계약: `memcpy` vs 중첩 안전 `memmove`, `snprintf` 절단 감지, 임베디드 `NUL` 안전 파싱](#nul-invariant-memcpy-memmove-snprintf)
    - [`2.9` 구조체 메모리 정렬(`_Alignof`/`_Alignas`), 패딩 바이트 오염(`memcmp` 실패·Info Leak), 유연 배열 멤버(`FAM`)와 `packed` 비정렬 역참조 UB](#struct-alignment-padding-fam-packed)
    - [`3.2` 함수 포인터 상태 디스패치 테이블, 지정 초기화자(Designated Initializers), 복합 리터럴의 블록 수명](#fn-pointer-dispatch-and-compound-literals)
- Part 2. Undefined Behavior, 수명·할당자 아키텍처, 번역 단위와 ABI
  - 구획 3. Strict Aliasing, Undefined Behavior(UB), 컴파일러 최적화의 역습 (`3.6 → 5.0`)
    - [`3.6` [Bridge 2] 왜 컴파일러는 UB가 절대 없다고 가정하는가: As-If 규칙과 분기·널 검사 삭제 메커니즘](#ub-as-if-rule-and-dead-branch-elimination)
    - [`4.0` 유효 타입(Effective Type)과 Strict Aliasing(`-fstrict-aliasing`): 포인터 캐스팅 타입 퍼닝 UB와 `memcpy` 합법 경로](#effective-type-strict-aliasing-and-memcpy)
    - [`4.3` 평가 순서 미지정(Unspecified)과 비순서 수정(Unsequenced) UB, 미초기화 읽기 오염 전파](#unspecified-evaluation-order-and-uninit)
    - [`4.7` `restrict` 비별칭 계약과 자기 별칭(Self-Aliasing) 슬롯 교체의 Use-After-Free 방어](#restrict-contract-and-self-aliasing-uaf)
    - [`5.0` [심화] 시큐어 코딩과 최적화 억제: 데드스토어 제거를 우회하는 비밀키 소거(`secure_explicit_zero`), 상수 시간 비교(`ct_memequal`), `volatile`의 정확한 용도](#secure-zeroing-dse-and-constant-time)
  - 구획 4. 저장 수명 주기, 동적 할당자(`malloc`/Arena), UAF·Double-Free 방어 (`5.4 → 6.8`)
    - [`5.4` [Bridge 3] 4가지 저장 기간(`automatic` · `static` · `_Thread_local` · `allocated`)과 스코프 탈출 Dangling Pointer](#storage-duration-and-dangling-pointer)
    - [`5.7` 표준 힙 API 방어 규율: `malloc(0)` 함정, `calloc` 오버플로 검증, `realloc` 임시 포인터 실패 원자성](#malloc-zero-calloc-overflow-realloc-atomicity)
    - [`6.1` 유저 공간 할당자(`ptmalloc2`/`jemalloc` 계열) 청크 헤더·Free List(`bins`) 구조와 힙 단편화](#heap-allocator-chunks-bins-fragmentation)
    - [`6.5` 시간적 메모리 오염 해부: Use-After-Free·Double-Free 청크 오염, ASan/UBSan Shadow Memory 원리, N번째 할당 실패 주입 테스트](#uaf-double-free-asan-shadow-memory)
    - [`6.8` 수명 묶음(Lifetime Grouping) 아키텍처: Arena(Bump) 할당자와 고정 슬롯 Pool 할당자 직접 구현](#arena-bump-and-fixed-pool-allocators)
- Part 3. 빌드·링킹·ABI 경계와 실전 POSIX 시스템 프로그래밍
  - 구획 5. 번역 단위, 전처리기 규율, 심볼·링킹과 ELF/ABI 경계 (`7.2 → 8.5`)
    - [`7.2` [Bridge 4] 전처리 → 컴파일 → 어셈블 → 링킹 4단계 파이프라인과 번역 단위(Translation Unit) 격리](#c-compilation-pipeline-and-translation-units)
    - [`7.5` 전처리기 방어 규율: 다중 평가 매크로 함정, `do { ... } while (0)`, `_Generic` 타입 분기와 `_Static_assert`](#preprocessor-hygiene-generic-static-assert)
    - [`7.9` 심볼 연결성(`external` vs `internal` `static`)과 불완전 타입(Opaque Pointer) 캡슐화·헤더 결합도 절단](#symbol-linkage-and-opaque-pointer-abi)
    - [`8.2` 정적 아카이브(`.a`) 해석 순서와 동적 라이브러리(`.so`/`.dylib`)의 PIC·GOT/PLT 지연 바인딩·심볼 가시성(`-fvisibility=hidden`)](#static-archive-order-pic-got-plt-relro)
    - [`8.5` [심화] System V AMD64 / AAPCS64 호출 규약(레지스터 인자·스택 `16B` 정렬·Caller/Callee-saved)과 ABI 호환성 파괴 시나리오](#sysv-amd64-aapcs64-calling-conventions)
  - 구획 6. POSIX FD 수명, 시그널 안전성, `errno`·프로토콜 파싱과 `goto cleanup` 규율 (`8.8 → 10.0`)
    - [`8.8` [Bridge 5] 프로세스 FD 테이블과 다단 `pipe`·`fork`·`dup2`·`O_CLOEXEC`: 미사용 쓰기 FD 잔존 Hang 차단과 자식 `_exit(127)` 규율](#posix-fd-table-pipe-fork-cloexec)
    - [`9.2` `errno` 스레드 로컬 보존, `EINTR`·부분 입출력 재시도 루프(`read_exact`/`write_exact`), Async-Signal-Safe 핸들러와 Self-Pipe 패턴](#errno-eintr-retry-and-self-pipe-signals)
    - [`9.6` 상태 기반 바이너리 길이 접두·CRLF 프레임 디코더(상한 선검증·피어 UID 검증)와 비밀 메모리 `mlock` 격리](#stateful-binary-crlf-parser-and-mlock)
    - [`10.0` 예외 없는 언어의 자원 회수 아키텍처: 단일 출구 `goto cleanup` 역순 해제 계단, 출력 포인터 대체 슬롯 계약, 실패 원자적 상태 전이](#goto-cleanup-ladder-and-failure-atomicity)
- 부록 A. C UB·메모리·POSIX 함정 판독 퀴즈 및 하드닝·Sanitizer 플래그 치트시트

---

# Part 1. C 추상 기계, 데이터 표현, 포인터와 메모리 레이아웃

## 구획 1. C 추상 기계, 정수 표현, 승격과 산술 오버플로 방어 (`0.0 → 1.4`)

---

<a id="c-abstract-machine-and-object-bytes"></a>
### `0.0` [Bridge 0] C 추상 기계(Abstract Machine)와 객체(`Object`)·유효 바이트(`unsigned char`)의 경계

C 시스템 프로그래밍에서 가장 위험한 착각은 **"C 코드는 하드웨어 어셈블리의 1:1 이식성 매크로다"**라는 믿음입니다. 우리가 작성하는 C 소스코드는 특정 CPU(`x86_64`, `ARM64`)에 직접 내리는 명령이 아니라, **ISO/IEC 9899:2018(C17) 표준이 정의한 추상 기계(Abstract Machine)와 맺는 의미론적 계약(Contract)**입니다.

추상 기계는 **관찰 가능한 동작(Observable Behavior)**—① `volatile` 객체 접근, ② 표준 I/O 경계 입출력, ③ 프로그램 종료 상태—만 보존된다면 컴파일러(Clang/LLVM, GCC)가 내부 연산을 자유롭게 재배치·합성·삭제하도록 허용합니다(`As-if` 규칙, C17 5.1.2.3). 만약 코드가 추상 기계가 정의하지 않은 **미정의 동작(Undefined Behavior, UB)**을 밟을 가능성이 있다면, 컴파일러는 "유효한 프로그램에서 UB는 절대 발생하지 않는다"는 전제를 공리로 삼아 방어 분기문을 삭제하거나 루프를 변형합니다. (물리 하드웨어의 메모리 계층과 캐시 인출 원리는 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#latency-hierarchy-and-ilp) `0.0절`을 참조합니다.)

이 추상 기계에서 데이터가 놓이는 단위가 **객체(`Object`)**입니다. C 표준(C17 3.15)의 `Object`는 클래스 인스턴스가 아니라 **"실행 환경에서 값을 표현할 수 있는 연속된 저장 영역(region of data storage)"**입니다. 최소 주소 단위는 바이트(`sizeof(char) == 1`은 정의상 항상 참)이며, 바이트당 비트 수는 `<limits.h>`의 `CHAR_BIT`(표준 최소 `8`, POSIX 및 Windows에서는 `8` 고정, 일부 DSP는 `16`/`32`)로 정의됩니다.

임의 타입 `T`의 객체를 해석할 때 C17은 세 가지 개념을 엄격히 구분합니다.

1. **객체 표현(Object Representation):** 객체가 차지하는 `sizeof(T)` 바이트(`CHAR_BIT * sizeof(T)` 비트) 전체입니다. `unsigned char[sizeof(T)]` 배열에 복사해 물리 비트 스냅샷을 얻을 수 있습니다.
2. **값 표현(Value Representation)과 패딩 비트(Padding Bits):** 객체 표현 중 실제 논리 값을 결정하는 비트가 값 표현이며, 정렬(Alignment)을 위해 끼어 있는 여분의 비트가 **패딩 비트**입니다(구조체 멤버 사이의 정렬 패딩, `_Bool`의 상위 비트 등).
3. **트랩 표현(Trap Representation):** 값 표현 비트 중 유효한 값을 형성하지 못해 **읽는 즉시 UB를 일으키는 금지된 비트 패턴**입니다. 미초기화 스택 변수를 읽거나, `_Bool` 메모리에 포인터 우회로 `2`를 써 넣은 뒤 읽으면 `flag`와 `!flag`가 동시에 참으로 평가되는 식의 분기 붕괴가 일어납니다.

구조체 내부 패딩 바이트는 개별 필드에 값을 대입해도 초기화되지 않은 채 이전 스택 프레임의 비밀키나 포인터 조각을 품고 있습니다. 따라서 두 구조체를 `memcmp(&a, &b, sizeof(a))`로 비교하면 필드 값이 같아도 패딩 쓰레기 비트 때문에 다르다고 판정되며, 그대로 소켓 `send()`에 넘기면 원격지에 스택 메모리를 노출하는 **정보 유출(Info Leak CVE)**로 이어집니다.

패딩 비트나 트랩 표현, 엄격한 별칭 규칙(Strict Aliasing) 위반 없이 모든 객체의 바이트를 합법적으로 들여다볼 수 있는 유일한 타입은 **`unsigned char`**입니다. `unsigned char`는 패딩 비트가 없고 모든 `2^CHAR_BIT`가지 비트 패턴(`0 ~ 255`)이 순수 값 표현임이 보장됩니다. 반면 일반 `char`는 함정입니다. C 표준에서 `char`, `signed char`, `unsigned char`는 **서로 다른 3개의 별개 타입**이며, 기본 `char`의 부호성은 **구현 정의(Implementation-defined)**입니다. 실제로 `x86_64` Linux/macOS ABI에서는 `char`가 `signed`(`-128 ~ 127`)지만 `ARM64` Linux ABI에서는 `unsigned`(`0 ~ 255`)입니다. 바이너리 버퍼를 `const char *`로 다루면 `0x80` 이상 바이트가 `x86_64`에서는 음수로 부호 확장되고 `ARM64` 이식 시 양수로 뒤바뀌므로, 원시 메모리 바이트는 항상 `unsigned char *`(또는 `uint8_t *`)로 다루어야 합니다.

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    uint8_t tag;     // 오프셋 0 (뒤이어 오프셋 1..3에 3바이트 정렬 패딩 삽입)
    uint32_t length; // 오프셋 4..7
} wire_header_t;

// 1. 스택 패딩 유출(Info Leak)을 차단하는 구조체 전체 0 초기화
void init_wire_header_safe(wire_header_t *hdr, uint8_t tag, uint32_t length) {
    if (!hdr) return;
    memset(hdr, 0, sizeof(*hdr)); // 패딩 바이트까지 먼저 0으로 소거
    hdr->tag = tag;
    hdr->length = length;
}

// 2. 트랩 표현과 부호 확장 없이 임의 객체의 바이트를 순회하는 unsigned char 뷰
uint32_t checksum_object_bytes(const void *obj, size_t size) {
    if (!obj && size > 0) return 0;
    const unsigned char *bytes = (const unsigned char *)obj;
    uint32_t acc = 0;
    for (size_t i = 0; i < size; i++) {
        acc = (acc * 33U) + (uint32_t)bytes[i];
    }
    return acc;
}
```

---

<a id="stdint-twos-complement-and-endianness"></a>
### `0.3` 고정 폭 정수(`stdint.h`, `size_t`, `ptrdiff_t`)와 2의 보수·엔디안 직렬화 규율

C의 기본 정수 타입(`short`, `int`, `long`, `long long`)은 고정 비트 폭이 아니라 최소 표현 범위와 상대적 크기(`sizeof(short) <= sizeof(int) <= sizeof(long) <= sizeof(long long)`)만 보장합니다. 크로스플랫폼 이식에서 가장 잦은 장애 원인은 64비트 Unix(`LP64`)와 64비트 Windows(`LLP64`) 사이의 **`long` 크기 괴리**입니다.

| 데이터 모델 | 대표 운영체제·ABI 환경 | `int` | `long` | `long long` | 포인터 / `size_t` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`ILP32`** | 32비트 Linux, Windows, `ARM32` | `32b` (`4B`) | `32b` (`4B`) | `64b` (`8B`) | `32b` (`4B`) |
| **`LP64`** | 64비트 Linux, macOS, BSD, iOS, Android | `32b` (`4B`) | **`64b` (`8B`)** | `64b` (`8B`) | `64b` (`8B`) |
| **`LLP64`** | 64비트 Windows (MSVC, MinGW-w64) | `32b` (`4B`) | **`32b` (`4B`)** | `64b` (`8B`) | `64b` (`8B`) |

Linux(`LP64`)에서 파일 오프셋이나 포인터 값을 `unsigned long`에 담던 코드를 64비트 Windows(`LLP64`)로 빌드하면 `long`이 `4B`로 줄어들어 `4GiB`(`2^32`) 이상에서 상위 32비트가 잘리는 절단(Truncation) 버그가 터집니다. 따라서 역할별로 `<stdint.h>`·`<stddef.h>` 타입을 명확히 분리해야 합니다.

* **고정 폭 외부 계약(`uint8_t`, `uint32_t`, `int64_t` 등):** 프로토콜 헤더·디스크 포맷·해시 상태처럼 정확히 `N`비트여야 할 때 씁니다. `intN_t`는 패딩 비트가 없는 **2의 보수(Two's Complement)** 표현임이 표준으로 보장됩니다.
* **객체 크기와 배열 인덱스(`size_t` / `ssize_t`):** `sizeof`의 반환 타입인 `size_t`는 주소 공간 내 최대 단일 객체 크기를 담는 부호 없는 정수입니다. 버퍼 길이와 인덱스는 `size_t`로 통일하고, POSIX `read`/`write`처럼 `-1` 에러 반환이 섞일 때만 `<sys/types.h>`의 `ssize_t`로 받은 뒤 음수 검사 직후 `size_t`로 변환합니다.
* **포인터 차이와 정수 왕복(`ptrdiff_t`, `uintptr_t`):** 동일 배열 내부(끝 다음 칸 one-past-the-end 포함) 두 포인터의 거리 `p2 - p1`은 부호 있는 `ptrdiff_t`입니다. 포인터 주소를 정수로 무손실 왕복 변환(`void * -> uintptr_t -> void *`)해 해시 키나 하위 비트 태깅에 쓸 때는 `uintptr_t`를 사용합니다.
* **포맷 지정자 규율(`<inttypes.h>`):** `uint64_t`는 플랫폼에 따라 `unsigned long` 또는 `unsigned long long`이므로 `%lu`/`%llu` 고정 대신 `"%" PRIu64`, `"%" PRId64` 매크로를 접합하고, `size_t`는 `%zu`, `ptrdiff_t`는 `%td`를 써야 가변 인자 스택 오독 UB를 막습니다.

또한 **2의 보수의 비대칭성**을 경계해야 합니다. `N`비트 2의 보수 범위는 `[-2^(N-1), 2^(N-1) - 1]`로 음수 최솟값의 크기가 양수 최댓값보다 `1` 더 큽니다(32비트 기준 `[-2^31, 2^31 - 1]`, 즉 `[-2147483648, 2147483647]`). 따라서 `x == INT32_MIN`일 때 단항 부정 `-x`나 `abs(x)`를 호출하면 `+2147483648`(`2^31`)이 표현 범위를 넘어 **즉시 부호 있는 오버플로 UB**가 됩니다. 특히 `INT32_MIN / -1`이나 `INT32_MIN % -1`은 UB일 뿐 아니라 `x86_64`의 `IDIV` 명령어가 하드웨어 예외(`#DE`)를 던져 프로세스가 즉시 `SIGFPE`로 죽습니다. 절댓값 크기는 `uint32_t`로 먼저 변환한 뒤 `0U - (uint32_t)x`로 구해야 전 구간에서 안전합니다.

다중 바이트 정수의 직렬화에서는 **엔디안(Endianness)**과 **메모리 정렬**을 함께 해결해야 합니다. `0x12345678`을 메모리에 놓을 때 리틀 엔디안(`x86_64`, 기본 `ARM64`)은 하위 바이트부터 `[78, 56, 34, 12]`로, 빅 엔디안(네트워크 바이트 오더)은 상위 바이트부터 `[12, 34, 56, 78]`로 배치합니다. 임의 오프셋 버퍼를 `ntohl(*(const uint32_t *)(buf + offset))`처럼 캐스팅해 역참조하면 `4B` 비정렬 접근 UB와 엄격한 별칭 위반이 동시에 터집니다. 반면 `uint8_t` 바이트 시프트 조합(`read_be32`/`write_be32`)은 ① 비정렬 버퍼에서도 100% 합법이고, ② 호스트 엔디안에 무관하게 동일한 값을 보장하며, ③ Clang/GCC `-O2`에서 단일 `bswap`(`movbe`) 명령어로 완벽히 최적화됩니다.

```c
#include <inttypes.h>
#include <limits.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

// 1. INT32_MIN(-2^31)에서도 오버플로 UB 없이 절댓값 크기를 반환
uint32_t safe_abs_to_u32(int32_t v) {
    uint32_t uv = (uint32_t)v;
    return (v < 0) ? (0U - uv) : uv;
}

// 2. 0 나누기와 x86 IDIV 크래시(INT32_MIN / -1) 동시 방어
bool safe_div_i32(int32_t a, int32_t b, int32_t *out) {
    if (b == 0 || (a == INT32_MIN && b == -1)) return false;
    if (out) *out = a / b;
    return true;
}

// 3. 비정렬 버퍼와 호스트 엔디안에 무관한 빅 엔디안 직렬화·역직렬화
uint32_t read_be32(const uint8_t *buf) {
    return ((uint32_t)buf[0] << 24) | ((uint32_t)buf[1] << 16) |
           ((uint32_t)buf[2] << 8)  | ((uint32_t)buf[3]);
}

void write_be32(uint8_t *buf, uint32_t val) {
    buf[0] = (uint8_t)((val >> 24) & 0xFFU);
    buf[1] = (uint8_t)((val >> 16) & 0xFFU);
    buf[2] = (uint8_t)((val >> 8)  & 0xFFU);
    buf[3] = (uint8_t)(val & 0xFFU);
}

// 4. LP64 / LLP64 이식성을 지키는 PRIu64, %zu, %td 포맷 규율
int format_diag(char *dst, size_t cap, uint64_t seq, const uint8_t *s, const uint8_t *p) {
    ptrdiff_t diff = p - s;
    return snprintf(dst, cap, "seq=%" PRIu64 " cap=%zu off=%td", seq, cap, diff);
}
```

---

<a id="integer-promotion-and-signed-unsigned-trap"></a>
### `0.7` 정수 승격(Integer Promotion)과 통상 산술 변환: `signed`와 `unsigned`가 섞일 때 벌어지는 일

고정 폭 타입을 선언했더라도 연산자가 개입하면 C 추상 기계의 암묵적 변환 규칙이 작동합니다. 핵심 원칙은 **"변환 랭크가 `int`보다 작은 정수 타입끼리는 직접 연산하지 않는다"**는 것입니다.

1단계는 **정수 승격(Integer Promotion, C17 6.3.1.1)**입니다. `_Bool`, `char`, `short` 계열(실무의 `uint8_t`, `int8_t`, `uint16_t`, `int16_t`)은 산술·비트·비교 연산 직전에 원래 타입의 모든 값을 `int`가 담을 수 있으면 **무조건 부호 있는 `int`로 먼저 승격**됩니다.

이 규칙이 부르는 대표적 참사가 **`uint16_t` 곱셈 UB**입니다. 32비트 `int` 플랫폼(`ILP32`, `LP64`, `LLP64`)에서 `uint16_t`(`0 ~ 65535`)는 `int` 범위 안에 들어가므로, `uint16_t a = 60000, b = 60000; uint32_t p = a * b;`를 실행하면 `a`와 `b`는 `unsigned int`가 아니라 **부호 있는 `int`**로 승격되어 `int * int`를 수행합니다. 곱셈값 `3,600,000,000`은 `INT_MAX`(`2,147,483,647`)를 초과하므로 부호 없는 래핑이 아니라 **부호 있는 오버플로 UB**가 터집니다! 단항 비트 반전 `uint8_t m = 0x0F; ~m` 역시 `int` 승격 후 반전되어 음수 `-16`(`0xFFFFFFF0`)이 됩니다. 작은 부호 없는 타입은 반드시 `(uint32_t)a * b`처럼 연산 전에 목표 부호 없는 폭으로 먼저 캐스팅해야 합니다.

정수 승격 후에도 이항 연산자의 두 피연산자 타입이 다르면 2단계 **통상 산술 변환(Usual Arithmetic Conversions, C17 6.3.1.8)**이 공통 타입을 결정합니다.

1. 부호성이 같으면 랭크가 낮은 쪽이 높은 쪽으로 확장됩니다.
2. 부호성이 다를 때 **`unsigned` 쪽의 랭크가 `signed` 쪽 랭크 이상이면, `signed` 피연산자가 `unsigned` 타입으로 변환**됩니다.
3. `signed` 쪽 랭크가 더 높고 `unsigned` 타입의 전 범위를 담을 수 있으면 `signed`로 통합되며(예: `LP64`의 64b `long`과 `uint32_t`), 담을 수 없으면(예: `LLP64`의 32b `long`과 `uint32_t`) 둘 다 대응하는 `unsigned` 타입으로 변환됩니다.

실무 버그의 온상은 **2번 규칙**입니다. `int i = -1; size_t n = 10; if (i < n)`에서 64비트 `size_t`가 32비트 `int`보다 랭크가 높으므로 `i`의 `-1`이 `size_t`로 변환되면서 `2^64`가 더해져 `SIZE_MAX`(`2^64 - 1`)로 둔갑합니다! 결국 `-1 < 10`이 `false`로 평가되어 경계 검사가 무력화됩니다. 또한 빈 배열(`size_t len = 0`)에서 `for (size_t k = 0; k < len - 1; k++)`를 돌리면 `len - 1`이 `SIZE_MAX`로 언더플로되어 무한 메모리 침범 루프가 되므로 항상 `k + 1 < len`으로 이항해야 합니다.

마지막으로 기본 `char`의 부호성과 정수 승격이 겹치는 **`<ctype.h>` 및 룩업 배열 OOB 버그**입니다. `isspace(int c)`, `isdigit(int c)` 등 `<ctype.h>` 함수 명세(C17 7.4)는 인자가 **`EOF`(`-1`) 또는 `unsigned char` 범위(`0 ~ 255`)**여야 하며 그 외 음수는 **즉시 UB**라고 규정합니다(내부적으로 257칸 배열 `table[c + 1]`을 인덱싱하기 때문). `char`가 `signed`인 `x86_64`에서 UTF-8 한글이나 상위 비트가 켜진 바이트(`0x80 ~ 0xFF`)가 든 `char c`를 `isspace(c)`에 그대로 넘기면 `-128 ~ -1`로 부호 확장되어 배열 앞쪽 메모리를 읽는 OOB 크래시나 `0xFF`(`-1`)가 `EOF`로 오인되는 장애가 납니다. 반드시 **`isspace((unsigned char)c)`**로 무부호 확장 후 넘겨야 합니다.

```c
#include <ctype.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

// 1. int 승격 오버플로 UB(60000 * 60000 > INT_MAX)를 막는 선행 캐스팅 곱셈
uint32_t mul_u16_safe(uint16_t a, uint16_t b) {
    return (uint32_t)a * (uint32_t)b;
}

// 2. int와 size_t 혼합 비교 시 음수가 SIZE_MAX로 변환되는 현상 차단
bool index_in_bounds(int idx, size_t len) {
    return idx >= 0 && (size_t)idx < len;
}

// 3. UTF-8 등 0x80..0xFF 바이트에서 음수 확장 UB를 막는 ctype 호출 규율
size_t skip_spaces_safe(const char *s) {
    if (!s) return 0;
    size_t i = 0;
    while (s[i] != '\0' && isspace((unsigned char)s[i])) {
        i++;
    }
    return i;
}

// 4. n == 0일 때 (n - 1) 언더플로를 피하는 인접 원소 순회 조건(i + 1 < n)
bool has_adjacent_equal(const uint8_t *buf, size_t n) {
    if (!buf) return false;
    for (size_t i = 0; i + 1 < n; i++) {
        if (buf[i] == buf[i + 1]) return true;
    }
    return false;
}
```

---

<a id="signed-overflow-ub-and-size-max-guards"></a>
### `1.0` 부호 있는 오버플로(UB) vs 부호 없는 래핑, 그리고 `SIZE_MAX` 선행 산술 가드

C17은 오버플로에 대해 부호 없는 정수와 부호 있는 정수에 정반대 규칙을 두지만, 방어 코드가 없으면 양쪽 모두 심각한 보안 사고를 부릅니다.

첫째, **부호 없는 정수(`size_t`, `uint32_t`, `uint64_t`)는 모듈러 래핑(`mod 2^N`)으로 정의**됩니다(C17 6.2.5p9). UB는 아니지만, **"정의된 동작"을 "메모리 안전"과 혼동하면 즉시 힙 버퍼 오버플로 CVE로 직결**됩니다.

* **할당 곱셈 래핑(`malloc(count * size)`):** 공격자가 패킷 원소 개수 `count`를 큰 값(예: 32비트 `0x40000001U`, 64비트 `0x4000000000000001ULL`)으로 조작해 `4B` 구조체 배열을 요청하면 `count * 4`가 `mod 2^N`으로 래핑되어 단 **`4`바이트**만 `malloc`됩니다. 직후 파싱 루프가 `count`개를 복사하며 힙 청크 헤더와 인접 함수 포인터를 덮어씁니다.
* **덧셈 래핑(`len + 1`):** 외부 길이 `len == SIZE_MAX`일 때 널 종료자 공간을 위해 `malloc(len + 1)`을 호출하면 `0`으로 래핑되어 최소 청크만 할당된 뒤 `memcpy`가 힙을 파괴합니다.

둘째, **부호 있는 정수(`int`, `int64_t`, `ptrdiff_t`)의 오버플로는 즉시 UB**입니다. 하드웨어 CPU가 2의 보수 래핑 덧셈기를 쓰는데도 표준이 이를 UB로 남긴 이유는 컴파일러가 `x + 1 > x`를 `true`로 단순화하고 32비트 루프 인덱스를 부호 확장 명령어 없이 64비트 주소 오프셋으로 승격해 SIMD 벡터화를 수행할 수 있게 하기 위해서입니다.

이로 인해 **사후 오버플로 검사(Post-hoc Check)가 `-O2`에서 증발**하는 치명적 현상이 일어납니다. 두 양수 `int a, b`에 대해 `if (a + b < a) return ERR;`라고 쓰면, Clang/GCC는 *"수식 `a + b`가 실행되었다면 부호 있는 오버플로 UB는 없었을 것이고, 양수 `b`를 더했는데 `a`보다 작아지는 일은 수학적으로 불가능하다"*고 추론해 **`if` 방어 분기 자체를 죽은 코드(Dead Code)로 삭제**해 버립니다(이 최적화 메커니즘은 후반부 컴파일러 최적화 구획에서 어셈블리 수준으로 다시 연결됩니다).

따라서 유일한 해법은 **연산을 실행하기 전에 안전한 이항 부등식(Pre-condition Guard)이나 컴파일러 내장 오버플로 함수로 선행 검증**하는 것입니다.

1. **`SIZE_MAX` 선행 산술 가드 (`safe_add_size`, `safe_mul_size`):** 덧셈 `a + b > SIZE_MAX`는 절대 언더플로하지 않는 **`b > SIZE_MAX - a`**로 이항해 검사합니다. 곱셈 `a * b > SIZE_MAX`는 `0` 나누기(`SIGFPE`)를 막는 단락 평가를 앞에 두어 **`a != 0 && b > SIZE_MAX / a`**로 검사합니다. 부호 있는 `int64_t` 덧셈도 연산 전 `(b > 0 && a > INT64_MAX - b) || (b < 0 && a < INT64_MIN - b)`로 상·하한을 모두 가드할 수 있습니다.
2. **컴파일러 내장 함수 (`__builtin_add_overflow`, `__builtin_mul_overflow`):** Clang/GCC 내장 함수(C23 `<stdckdint.h>`의 `ckd_add`/`ckd_mul` 전신)는 무한 정밀도로 계산한 결과가 `*out` 타입에 들어갈 때만 기록하고 CPU 캐리·오버플로 플래그(`JC`/`JO`) 명령어 한 줄로 번역됩니다. 이식성과 성능을 모두 얻으려면 `#if defined(__clang__) || defined(__GNUC__)` 분기로 빌트인과 `SIZE_MAX` 선행 가드를 결합합니다.

```c
#include <limits.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// 1. 실패 원자성을 보장하는 size_t 선행 덧셈·곱셈 가드 (빌트인 + 표준 폴백)
bool safe_add_size(size_t a, size_t b, size_t *out) {
    size_t res = 0;
#if defined(__clang__) || defined(__GNUC__)
    if (__builtin_add_overflow(a, b, &res)) return false;
#else
    if (b > SIZE_MAX - a) return false;
    res = a + b;
#endif
    if (out) *out = res;
    return true;
}

bool safe_mul_size(size_t a, size_t b, size_t *out) {
    size_t res = 0;
#if defined(__clang__) || defined(__GNUC__)
    if (__builtin_mul_overflow(a, b, &res)) return false;
#else
    if (a != 0 && b > SIZE_MAX / a) return false; // a == 0 시 0 나누기 차단
    res = a * b;
#endif
    if (out) *out = res;
    return true;
}

// 2. 부호 있는 int64_t 덧셈 선행 가드 (사후 검사 삭제 최적화 원천 방지)
bool safe_add_i64(int64_t a, int64_t b, int64_t *out) {
    if ((b > 0 && a > INT64_MAX - b) || (b < 0 && a < INT64_MIN - b)) {
        return false;
    }
    if (out) *out = a + b;
    return true;
}

// 3. 헤더 + (개수 * 원소 크기) + 널 종료(+1) 래핑 CVE를 모두 차단하는 할당기
uint8_t *alloc_packet_buf(size_t hdr_len, size_t count, size_t elem_sz) {
    size_t body = 0, total = 0, alloc_sz = 0;
    if (!safe_mul_size(count, elem_sz, &body)) return NULL;
    if (!safe_add_size(hdr_len, body, &total)) return NULL;
    if (!safe_add_size(total, 1, &alloc_sz)) return NULL;

    uint8_t *mem = (uint8_t *)malloc(alloc_sz);
    if (!mem) return NULL;
    memset(mem, 0, alloc_sz);
    return mem;
}
```

---

<a id="bit-shift-ub-and-ieee754-determinism"></a>
### `1.4` 비트 시프트 UB 경계와 `IEEE 754` 부동소수점(`NaN` 전파·누적 오차·고정 스텝 결정론) 주의점

비트마스크 연산과 실수 타이머·시뮬레이션에서는 **시프트 연산(`<<`, `>>`)의 UB 경계**와 **`IEEE 754` 부동소수점의 함정**이 프로덕션 장애의 주된 원인이 됩니다.

먼저 C17 6.5.7절의 비트 시프트 `E1 << E2`, `E1 >> E2` 규칙입니다(각 피연산자는 먼저 정수 승격되며 결과 타입은 승격된 `E1` 타입입니다).

1. **비트 폭 이상 또는 음수 시프트(`E2 < 0 || E2 >= W`)는 즉시 UB:** `uint32_t`(`W = 32`)에서 `1U << 32`는 `0`이 아니라 **UB**입니다! 실제로 `x86_64`의 32비트 `SHL` 명령어는 하드웨어 회로에서 시프트 횟수의 **하위 5비트(`count & 31`)만 마스킹**하므로, 변수 `w = 32`에 대해 `1U << w`를 실행하면 `32 & 31 == 0`비트만 밀려 `0`이 아닌 **`1`**이 남습니다. 반면 상수 폴딩 시에는 최적화기가 다른 값을 내놓아 빌드 모드마다 마스크가 달라집니다. 동적 폭 `w`(`0 <= w <= 32`) 마스크는 반드시 `w >= 32` 분기를 분리해야 합니다.
2. **부호 비트 침범 좌시프트(`1 << 31` UB):** 리터럴 `1`은 부호 있는 32비트 `int`입니다. 부호 있는 좌시프트 결과가 `INT_MAX`(`2^31 - 1`)를 넘으면 C17에서 **즉시 UB**이므로 `1 << 31`은 불법이며, `uint64_t`에 대입 시 부호 확장으로 상위 33비트가 모두 `1`(`0xFFFFFFFF80000000ULL`)로 오염됩니다. 반드시 **`1U << 31`** 또는 **`UINT64_C(1) << 63`**을 써야 합니다.
3. **음수 우시프트(`signed >> n`):** 음수의 우시프트는 **구현 정의 동작**(대부분 부호 비트를 채우는 산술 시프트라 `-1 >> 4 == -1`)이므로 비트 조작은 항상 `unsigned` 타입에서만 수행합니다.

다음으로 **`IEEE 754` 부동소수점(`float`: 부호 `1`·지수 `8`·가수 `23`비트 / `double`: 부호 `1`·지수 `11`·가수 `52`비트)**의 네 가지 주의점입니다.

* **이진 기수 표현 한계(`0.1 + 0.2 != 0.3`):** `0.1`(`1/10`)은 이진 무한 순환 소수라 가수부 끝에서 반올림 오차가 발생합니다. 화폐·수수료 정산에는 `double` 대신 최소 단위 기준 `int64_t` 정수를 써야 하며, `double`의 정밀 정수 표현 한계 역시 `2^53`까지뿐이므로 `uint64_t` ID를 `double`로 변환하면 하위 비트가 손실됩니다.
* **흡수 현상(Absorption)과 재앙적 상쇄(Catastrophic Cancellation):** 큰 수와 작은 수를 더할 때 지수 차이가 가수 폭(`float` 유효 `24`비트, `2^24 == 16,777,216`) 이상 벌어지면 작은 수의 비트가 정렬 시프트 중 증발합니다. 서버 가동 시간을 `float elapsed = 0.0f;`에 두고 매 프레임 `0.016f`를 더하면 수만 초 뒤부터 오차가 커지다가 `16,777,216.0f` 부근에서 타이머가 영구 정지합니다. 반대로 거의 같은 두 근사값을 뺄 때는 유효 상위 비트가 지워지고 하위 오차만 증폭되는 재앙적 상쇄가 일어납니다.
* **`NaN` 전파와 비교문 우회 보안 버그(`NaN != NaN`):** `0.0 / 0.0` 등으로 생성된 `NaN`은 후속 연산을 전부 `NaN`으로 오염시키며, **자기 자신을 포함한 모든 순서·동등 비교(`x == x`, `x < 0.0`, `x > 1.0`)가 `false`**를 반환합니다. 검증기를 부정형 `if (x < 0.0 || x > 1.0) return REJECT;`로 짜면 `NaN`이 두 조건을 모두 빠져나와 정상 입력으로 통과합니다! 반드시 `<math.h>`의 `isfinite(x)`로 `NaN`과 `+-INFINITY`를 먼저 차단하고 긍정 조건 부정 `!(x >= min && x <= max)`를 써야 합니다.
* **고정 스텝 누적기(Fixed-Step Accumulator)와 결정론:** 가변 프레임 시간 `dt`를 부동소수점으로 누적·적분하면 프레임 변동과 CPU FMA 명령어 차이로 시뮬레이션 결정론(Determinism)이 깨집니다. 시간을 나노초 단위 **`uint64_t` 정수**로 누적해 고정 스텝(`step_ns`) 단위로 소비하고, 일시 정지 직후 밀린 틱을 한꺼번에 처리하느라 서버가 멈추는 **죽음의 소용돌이(Spiral of Death)**를 막기 위해 프레임 유입 시간 상한 캡(`max_frame_ns`)을 두어야 합니다.

```c
#include <math.h>
#include <stdbool.h>
#include <stdint.h>

// 1. width == 0 및 width >= 32에서도 시프트 UB가 없는 하위 비트마스크 생성
uint32_t low_bits_mask_u32(unsigned int width) {
    if (width == 0U) return 0U;
    if (width >= 32U) return UINT32_MAX; // 1U << 32 UB(x86 마스킹 시 1) 회피
    return (1U << width) - 1U;           // 부호 없는 1U로 1 << 31 UB 회피
}

// 2. NaN 비교 우회와 무한대를 모두 차단하는 실수 입력 검증기
bool validate_unit_range(double val, double min_v, double max_v) {
    if (!isfinite(val)) return false;
    return (val >= min_v && val <= max_v);
}

// 3. 흡수 현상과 Spiral of Death를 차단하는 정수 기반 고정 스텝 누적기
typedef struct {
    uint64_t step_ns;
    uint64_t max_frame_ns;
    uint64_t accum_ns;
    uint64_t tick_count;
} fixed_step_clock_t;

uint32_t step_fixed_clock(fixed_step_clock_t *clk, uint64_t delta_ns) {
    if (!clk || clk->step_ns == 0ULL) return 0U;
    if (delta_ns > clk->max_frame_ns) {
        delta_ns = clk->max_frame_ns; // Spiral of Death 상한 캡
    }
    clk->accum_ns += delta_ns;
    uint32_t ticks = 0U;
    while (clk->accum_ns >= clk->step_ns) {
        clk->accum_ns -= clk->step_ns;
        clk->tick_count++;
        ticks++;
    }
    return ticks;
}
```

---

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **추상 기계와 `unsigned char`** | 관찰 가능 동작만 보존하며 UB 부재를 전제로 최적화; `unsigned char`만 패딩·트랩 표현 없는 유일한 만능 바이트 뷰 | 구조체 스택 패딩 미초기화로 인한 메모리 유출(Info Leak CVE) 및 `x86_64`/`ARM64` 간 `char` 부호 불일치 | 직렬화 구조체는 `memset(..., 0, sizeof)` 선행, 원시 바이트는 항상 `unsigned char *` / `uint8_t *` 사용 |
| **데이터 모델과 엔디안** | `LP64`(Linux `long` `8B`) vs `LLP64`(Windows `long` `4B`); 2의 보수 `-INT32_MIN`은 양수 상한 초과 | Windows 이식 시 `long` `4GiB` 절단, `INT32_MIN / -1` 실행 시 `SIGFPE` 즉사, 비정렬 포인터 역참조 UB | 역할별 `uint32_t`·`size_t`·`ptrdiff_t`·`PRIu64` 사용, 바이트 시프트 `read_be32`/`write_be32` 직렬화 |
| **정수 승격과 산술 변환** | `int`보다 작은 타입(`uint8_t`, `uint16_t`, `char`)은 연산 전 `int`로 승격; `signed`/`unsigned` 혼합 시 음수가 큰 양수로 변환 | `uint16_t * uint16_t`가 `int` 오버플로 UB 유발, `int(-1) < size_t(10)`이 `false`, `isspace(char)` 음수 확장 OOB | 곱셈 전 `(uint32_t)a * b` 캐스팅, 음수 선행 격리 후 `size_t` 비교, `<ctype.h>` 인자에 `(unsigned char)c` 강제 |
| **산술 오버플로 가드** | `unsigned`는 `mod 2^N` 래핑(정의됨), `signed` 오버플로는 즉시 UB로 사후 검사(`a + b < a`)가 `-O2`에서 삭제됨 | `malloc(count * size)` 및 `malloc(len + 1)`이 작은 크기로 래핑되어 `memcpy`가 힙 청크를 파괴하는 RCE CVE | 연산 전 `b > SIZE_MAX - a`, `a != 0 && b > SIZE_MAX / a` 선행 가드 또는 `__builtin_{add,mul}_overflow` 사용 |
| **시프트와 `IEEE 754`** | 비트 폭 이상 시프트(`1U << 32`)와 부호 침범(`1 << 31`)은 UB; `NaN`은 모든 비교가 `false`, 큰 수 누적 시 흡수 현상 발생 | `x86`에서 `1U << 32`가 `1`로 남아 마스크 파손, `NaN`이 부정형 범위 검사를 우회해 상태 오염, `float` 누적 타이머 정지 | 시프트 전 폭 분기 및 `1U`/`UINT64_C(1)` 사용, 실수 입력에 `isfinite()` 선행, 시간 누적은 `uint64_t` 고정 스텝 적용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 두 변수가 모두 부호 없는 `uint16_t`인데 `a * b`에서 왜 부호 있는 정수 오버플로(UB)가 발생하나요?**
>   **A.** 32비트 `int` 플랫폼에서 `uint16_t`의 모든 값은 `int`가 표현할 수 있어 연산 직전 정수 승격에 의해 두 피연산자가 부호 있는 `int`로 먼저 변환되며, 곱셈 결과가 `INT_MAX`(`2^31 - 1`)를 넘으면 래핑이 아닌 `int` 오버플로 UB가 터지기 때문입니다.
> * **Q. 두 양수 `int`를 더한 뒤 `if (a + b < a)`로 오버플로를 잡는 코드는 왜 `-O2` 최적화 빌드에서 작동하지 않나요?**
>   **A.** C 표준에서 부호 있는 오버플로는 절대 일어나지 않는 UB이므로, 컴파일러는 양수 `b`를 더한 `a + b`가 `a`보다 작아지는 조건을 수학적 불가능(Dead Code)으로 추론해 방어 분기문 자체를 삭제하기 때문입니다.
> * **Q. 패킷 버퍼에서 32비트 정수를 읽을 때 `ntohl(*(const uint32_t *)p)` 대신 바이트 시프트 조합을 쓰는 이유는 무엇인가요?**
>   **A.** 임의 오프셋 포인터 `p`를 `uint32_t *`로 역참조하면 비정렬 메모리 접근 UB와 엄격한 별칭 위반이 동시에 발생하지만, `uint8_t` 바이트 시프트 조립은 정렬과 호스트 엔디안에 무관하게 합법이면서도 `-O2`에서 단일 `bswap` 명령어로 최적화되기 때문입니다.
> * **Q. 실수 입력 검증을 `if (x < 0.0 || x > 1.0) return false;`로 작성하면 왜 위험한가요?**
>   **A.** `IEEE 754` 규격상 `NaN`과의 모든 대소 비교는 `false`를 반환해 `NaN`이 두 조건을 모두 빠져나와 유효 입력으로 통과하므로, 반드시 `isfinite(x)` 검사와 긍정 범위 조건(`x >= 0.0 && x <= 1.0`)을 함께 사용해야 합니다.

---

## 구획 2. 포인터 산술, 배열 붕괴, 구조체 정렬과 복합 리터럴 (`1.8 → 3.2`)

---

<a id="pointer-arithmetic-and-one-past-end"></a>
### `1.8` [Bridge 1] 주소와 타입 스케일링의 결합: 포인터 산술 규칙과 `one-past-the-end` 뺄셈 경계 검증

구획 1에서 단일 스칼라 객체의 비트 표현과 정수 오버플로 규칙을 확인했다면, 이제 객체들이 연속 메모리에 배치되고 간접 참조되는 **포인터와 배열**로 넘어갈 차례입니다. 많은 입문자가 포인터를 '단순한 64비트 부호 없는 번지수'와 동일시하지만, ISO C17에서 포인터는 평면 정수가 아니라 **대상 원소 보폭(`sizeof(*p)`)과 소속 배열 객체의 출처 정보(Provenance)가 결합된 추상 기계 위치자**입니다.

이 결합에서 첫째 규칙인 **타입 스케일링(Type Scaling)**이 도출됩니다. `uint32_t *p`에 `1`을 더한 `p + 1`은 바이트 주소에 `1`을 더하는 연산이 아니라 `sizeof(uint32_t) == 4`바이트만큼 전진한 다음 원소를 가리키며, 같은 배열 내 두 포인터의 뺄셈 `p2 - p1`은 바이트 주소 차이를 `sizeof(*p)`로 나눈 원소 개수(`ptrdiff_t`)를 반환합니다. 바로 이 원리 때문에 표준 C에서는 크기가 없는 불완전 타입인 **`void *`에 대한 직접 산술(`vp + 1`)이 제약 위반(Constraint Violation)으로 금지**됩니다. GNU C 비표준 확장이 `void *` 보폭을 `1B`처럼 취급하더라도, 표준 C17에서 바이트 단위 이동이 필요할 때는 반드시 `uint8_t *` 또는 `unsigned char *`로 변환해 산술해야 합니다.

둘째 규칙은 포인터 산술의 **유효 도메인**입니다. C17(6.5.6p8)은 포인터 덧셈·뺄셈을 **동일한 배열 객체 내부 원소들과 마지막 원소 바로 다음 위치인 `one-past-the-end`(`arr + N`)까지만** 허용합니다(단일 스칼라 변수 `T x`는 `T[1]` 배열로 취급됩니다).

1. **`one-past-the-end`(`arr + N`)의 비대칭 계약:** 루프 종료 조건(`p != arr + N`)을 위해 `arr + N` 주소를 생성하고 비교하는 것은 합법이지만, 실제 원소가 없으므로 `*(arr + N)`을 **역참조하는 순간 미정의 동작(UB)**입니다.
2. **범위 밖 포인터는 '생성 자체'가 UB:** `arr - 1`이나 `arr + N + 1`은 역참조하지 않고 주소만 계산하더라도 즉시 UB입니다. 컴파일러 최적화기는 합법적인 포인터 산술이 배열 경계를 벗어나거나 래핑되지 않는다고 전제하기 때문입니다.

이 규칙이 네트워크·바이너리 파서에서 치명적 취약점으로 폭발하는 지점이 **`if (ptr + len > end)` 형태의 덧셈 경계 검사**입니다. 외부 헤더에서 읽은 비신뢰 `len`(예: 32비트에서 `0xFFFFFFFC`, 64비트에서 거대한 `size_t`)을 커서 `ptr`에 곧바로 더하면 두 가지 재앙이 터집니다. 첫째, `ptr + len`이 `end`(`one-past-the-end`)를 벗어나 식 평가 즉시 포인터 산술 UB가 되며, 최적화기가 `ptr + len >= ptr`을 상수로 가정해 방어 분기를 삭제할 수 있습니다. 둘째, 기계어 주소 덧셈이 래핑되어 `ptr + len`이 `ptr`보다 작은 번지로 감기면 `ptr + len > end`가 거짓이 되어 검사를 우회하고 힙 Over-read가 발생합니다.

따라서 버퍼 파서는 포인터를 먼저 더하지 말고, 동일 버퍼 소속(`buf <= ptr && ptr <= end`)이 보장된 **`end - ptr` 뺄셈으로 잔여 길이를 먼저 구해 `len`과 비교**해야 합니다. `if ((size_t)(end - ptr) < len)`을 통과한 뒤에야 `ptr + len`을 계산해야 `ptr + len <= end`가 보장되어 UB를 밟지 않습니다.

또한 서로 다른 독립 객체(별개의 스택 변수나 `malloc` 블록)를 가리키는 포인터끼리 `<`, `<=`, `>`, `>=` 관계 비교를 수행하는 것도 UB입니다(`==`, `!=` 상등 비교만 합법). 잠금 순서(Lock Ordering) 결정 등을 위해 임의 주소의 대소 비교가 필요하다면 `<stdint.h>`의 `uintptr_t`로 변환해 정수 비교를 수행해야 합니다. 단, 정수로 바꾼 주소에 오프셋을 더해 다른 객체 영역으로 옮긴 뒤 포인터로 재변환해도 대상 객체의 Provenance는 생기지 않으므로 역참조에 악용해서는 안 됩니다.

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

typedef struct {
    const uint8_t *cur;
    const uint8_t *end; /* 항상 buf + cap (합법적인 one-past-the-end) */
} byte_cursor_t;

static inline void cursor_init(byte_cursor_t *c, const uint8_t *buf, size_t cap) {
    c->cur = buf;
    c->end = buf ? (buf + cap) : NULL;
}

/* ❌ 취약 패턴: if (c->cur + need > c->end) return false; -> 경계 이탈 UB 및 주소 래핑 우회!
 * ✅ 표준 패턴: 불변식(cur <= end) 아래에서 뺄셈으로 잔여 길이를 먼저 검증 */
bool cursor_read_bytes(byte_cursor_t *c, size_t need, uint8_t *out) {
    if (!c || (!c->cur && need > 0)) {
        return false;
    }
    if ((size_t)(c->end - c->cur) < need) {
        return false; /* 포인터 덧셈을 수행하기 전에 안전하게 차단 */
    }
    if (need > 0) {
        memcpy(out, c->cur, need);
        c->cur += need; /* 최대 one-past-the-end까지만 이동함이 증명됨 */
    }
    return true;
}

/* 서로 다른 객체 간 순서 비교는 포인터 `<`(UB) 대신 uintptr_t 변환 후 수행 */
bool lock_first_is_a(const void *obj_a, const void *obj_b) {
    return (uintptr_t)obj_a < (uintptr_t)obj_b;
}
```

---

<a id="array-decay-and-multidim-sizeof"></a>
### `2.1` 배열의 포인터 붕괴(Decay), 다차원 연속 배열(`T (*p)[N]`) vs 포인터 배열(`T *p[N]`), `sizeof` 소실 함정

C에서 배열 `int arr[4]`는 별도 메타데이터 헤더 없이 `16B`(`4 * sizeof(int)`)가 연속 배치된 순수 메모리 블록입니다. 그러나 C 추상 기계는 배열 값 복사 비용을 피하기 위해 대부분의 식에서 배열 타입 `T[N]`을 첫 원소 포인터 **`T *`(`&arr[0]`)로 암묵 변환하는 포인터 붕괴(Decay)** 규칙을 적용합니다(`arr[i]` 역시 `*(arr + i)`와 동치입니다).

실무와 면접에서 핵심은 배열이 포인터로 **붕괴하지 않고 배열 타입 `T[N]`을 유지하는 C17의 3가지 예외 문맥**입니다(`char s[] = "ok"` 초기화 구문 별도).

1. **`sizeof(arr)`:** 포인터 크기(`8B`)가 아니라 배열 전체 바이트 크기 `N * sizeof(T)`를 컴파일 타임에 산출합니다.
2. **`_Alignof(arr)`:** 원소 타입 `T`의 정렬 요구사항을 반환합니다.
3. **단항 `&arr`:** 첫 원소 포인터(`T *`)가 아니라 **'길이 `N`짜리 배열 전체를 가리키는 포인터'(`T (*)[N]`)**를 생성합니다.

여기서 **`arr + 1`과 `&arr + 1`의 보폭 차이**가 갈립니다. `int arr[4]`의 시작 번지가 `0x1000`일 때 두 식의 시작 주소 숫자는 같지만 타입이 달라 스케일링 보폭이 다릅니다. `arr + 1`은 `int *` 산술이므로 `+4B`인 `0x1004`(`&arr[1]`)가 되지만, `&arr + 1`은 `int (*)[4]` 산술이므로 배열 전체 크기 `+16B`를 건너뛴 `0x1010`(배열 전체의 `one-past-the-end`)이 됩니다.

이 붕괴 규칙이 가장 흔히 일으키는 장애는 **함수 매개변수 `sizeof` 소실 함정**입니다. 함수 선언부의 `void reset(int a[10])`이나 `void reset(int a[])`는 컴파일러에 의해 **예외 없이 `void reset(int *a)`로 조정**됩니다(`int a[static 10]`조차 최소 10개 원소 비널 계약을 알릴 뿐 타입은 여전히 `int *`입니다). 따라서 함수 내부에서 `memset(a, 0, sizeof(a))`를 호출하면 `40B`가 아닌 포인터 크기 `8B`만 지워져 나머지 원소에 쓰레기값이 남습니다. `ARRAY_LEN(arr)` 매크로 역시 진짜 배열 스코프에서만 써야 하며, 함수 경계를 넘을 때는 항상 `(ptr, len)` 쌍을 명시 전달해야 합니다.

2차원으로 확장하면 **진짜 2차원 연속 배열(`int mat[R][C]`)**과 **포인터 배열(`int *rows[R]`)**의 메모리 구조가 완전히 대비됩니다. 복합 선언은 식별자에서 출발해 **우선순위(`()`·`[]`가 `*`보다 높음)를 따라 시계/나선 규칙**으로 해독합니다.

- **`int *rows[3]` (`[]` 우선 결합):** 원소가 `int *`인 길이 3짜리 포인터 배열(`24B`)입니다. 각 포인터가 힙 곳곳에 흩어진 행 버퍼를 가리키므로 `rows[r][c]` 접근 시 `rows[r]` 로드 후 다시 원소를 읽는 **포인터 체이싱(이중 역참조)**과 개별 할당 단편화가 발생합니다.
- **`int mat[3][4]` → 매개변수 `int (*p)[4]` (`(*p)` 괄호 우선 결합):** `int[4]` 행 3개가 빈틈없이 붙은 **단일 `48B` 연속 블록**입니다. 함수로 넘기면 바깥 차원만 붕괴되어 `int **`가 아닌 **열 보폭 4를 보존한 배열 포인터 `int (*p)[4]`**가 됩니다(`int **`로 캐스팅하면 보폭·간접 참조 불일치로 즉시 크래시합니다). `p[r][c]`는 베이스 주소에 `(r * 4 + c) * 4B`만 더하는 단일 메모리 접근이며, 런타임 동적 행렬도 `malloc(rows * cols * sizeof(int))` 단일 연속 버퍼에 `buf[r * cols + c]`로 인덱싱하는 것이 실무 표준입니다.

```c
#include <stddef.h>
#include <stdint.h>

#define ARRAY_LEN(arr) (sizeof(arr) / sizeof((arr)[0]))

/* 1. 연속 2차원 배열 수신: 바깥 차원만 붕괴되어 열 보폭(4)을 품은 int32_t (*)[4]가 됨 */
int32_t sum_contiguous_2d(size_t rows, const int32_t (*mat)[4]) {
    int32_t total = 0;
    for (size_t r = 0; r < rows; ++r) {
        for (size_t c = 0; c < 4; ++c) {
            total += mat[r][c];
        }
    }
    return total;
}

/* 2. 동적 크기 행렬의 표준 패턴: 단일 1차원 연속 할당 + (r * cols + c) 평탄화 인덱싱 */
int32_t sum_flat_matrix(size_t rows, size_t cols, const int32_t *flat_buf) {
    int32_t total = 0;
    for (size_t r = 0; r < rows; ++r) {
        for (size_t c = 0; c < cols; ++c) {
            total += flat_buf[r * cols + c];
        }
    }
    return total;
}

void demonstrate_decay_and_stride(void) {
    int32_t arr[4] = {10, 20, 30, 40};
    ptrdiff_t elem_bytes  = (const uint8_t *)(arr + 1)  - (const uint8_t *)arr;   /* 4  */
    ptrdiff_t array_bytes = (const uint8_t *)(&arr + 1) - (const uint8_t *)&arr; /* 16 */
    (void)elem_bytes;
    (void)array_bytes;

    int32_t grid[2][4] = {{1, 2, 3, 4}, {5, 6, 7, 8}};
    (void)sum_contiguous_2d(ARRAY_LEN(grid), grid);
}
```

---

<a id="nul-invariant-memcpy-memmove-snprintf"></a>
### `2.5` `NUL` 종료 불변식과 버퍼 연산 계약: `memcpy` vs 중첩 안전 `memmove`, `snprintf` 절단 감지, 임베디드 `NUL` 안전 파싱

C는 내장 문자열 타입 대신 **첫 `'\0'`(`0x00`, `NUL`)이 나올 때까지의 연속 바이트 열**을 문자열로 약속합니다. 길이 헤더가 없는 이 관례는 `.rodata` 보호 위반, `NUL` 유실 오버리드, 임베디드 `0x00` 파서 오작동이라는 세 가지 고전 장애를 낳습니다.

첫째, **문자열 리터럴 수정 금지**입니다. `"GET /health"` 리터럴은 정적 수명(`static`) 배열로 읽기 전용 `.rodata` 섹션에 놓입니다. 수정 시 표준상 즉시 UB(`SIGSEGV`)이므로 읽기 전용 참조는 `const char *p = "GET /health";`로 묶고, 인플레이스 수정이 필요하면 스택 배열로 초기값을 복사하는 **`char buf[] = "GET /health";`**를 써야 합니다.

둘째, **레거시 문자열 API 함정과 `snprintf` 절단 감지 공식**입니다. 경계 검사가 없는 `strcpy`·`strcat`은 물론이고, 흔히 안전하다고 오해하는 **`strncpy(dst, src, cap)`도 치명적 결함**이 있습니다. 원본 길이가 `cap` 이상이면 **`dst` 끝에 `'\0'`을 붙이지 않아** 후속 `strlen`·`printf`에서 인접 메모리가 유출되며, 원본이 짧고 `cap`이 크면 남는 수만 바이트를 전부 `0`으로 채우느라 CPU를 낭비합니다.

표준 대안인 `snprintf(dst, cap, ...)`는 `cap > 0`일 때 항상 `'\0'` 종료를 보장하지만, 반환값이 '실제 기록한 길이'가 아니라 **'버퍼가 충분했다면 기록되었을 문자 수(`'\0'` 제외)'**라는 점을 놓치면 사고가 납니다(에러 시 음수 반환). `16B` 버퍼에 `100B` 문자열을 포맷하면 반환값은 `100`이므로, `pos += snprintf(buf + pos, cap - pos, ...)`처럼 누적하면 즉시 `cap - pos` 언더플로 버퍼 오버플로가 터집니다. 따라서 에러와 절단을 동시에 잡아내는 공식은 항상 **`int ret = snprintf(dst, cap, ...); if (ret < 0 || (size_t)ret >= cap)`**이어야 합니다.

셋째, **`memcpy` vs `memmove` 중첩 규칙과 길이 `0` 널 포인터 UB**입니다.

1. **중첩 구간 `memmove` 필수:** `memcpy`는 포인터에 `restrict`가 걸려 있어 원본·목적지가 1바이트라도 겹치면 UB입니다. SIMD 최적화된 `memcpy`는 복사 방향을 임의로 택하므로, 스트림 파서나 링 버퍼에서 소비한 앞 프레임을 지우고 뒷부분을 당기는 슬라이딩 컴팩션(`remaining > consumed`)에 `memcpy`를 쓰면 미소비 프레임 헤더가 덮어쓰여 파손됩니다. 중첩 가능성이 있는 이동은 무조건 `memmove`를 써야 합니다.
2. **`len == 0`일 때의 `NULL` 전달 UB (C17 7.24.1p2):** C99~C17 표준(C23에서야 완화됨)에서는 복사 길이가 `0`이더라도 `memcpy(NULL, NULL, 0)`처럼 `<string.h>` 함수에 `NULL`을 넘기면 즉시 UB입니다. `glibc`의 `nonnull` 속성 때문에 컴파일러가 후속 `if (src == NULL)` 방어 분기를 통째로 삭제해 버리므로, 빈 슬라이스가 유입될 수 있는 곳에는 반드시 **`if (len > 0) memcpy(dst, src, len);`** 가드를 두어야 합니다.

넷째, **임베디드 `NUL` 안전 라인 파싱**입니다. 네트워크 바이트 스트림에서 개행 프레임을 자를 때 `strchr`·`strlen`을 쓰면 공격자가 보낸 `"AUTH\0admin\r\n"` 중간의 `0x00`에서 스캔이 조기 종료되어 프레임 경계가 어긋나거나(Request Smuggling) 무한 대기 상태에 빠집니다. 외부 입력 파서는 반드시 수신 길이 `len`을 기준으로 **`memchr(buf, '\n', len)`**을 호출해 임베디드 `NUL`을 건너뛰며 스캔하고, 빈 줄(`"\n"`, `nl_idx == 0`)에서 `nl_idx - 1`이 `SIZE_MAX`로 언더플로하지 않도록 `line_len > 0` 확인 후에만 `'\r'`을 제거해야 합니다.

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

/* 1. 포맷 에러와 절단(Truncation)을 동시에 감지하는 안전한 문자열 조합 */
bool format_endpoint(char *dst, size_t cap, const char *host, uint16_t port) {
    if (!dst || cap == 0 || !host) {
        return false;
    }
    int ret = snprintf(dst, cap, "https://%s:%u/v1/frames", host, (unsigned)port);
    if (ret < 0 || (size_t)ret >= cap) {
        dst[0] = '\0';
        return false;
    }
    return true;
}

/* 2. 임베디드 NUL 안전 CRLF/LF 라인 추출 + memmove 슬라이딩 컴팩션 */
typedef enum { LINE_OK = 0, LINE_NEED_MORE, LINE_ERR_TOO_LARGE } line_status_t;

line_status_t extract_next_line(uint8_t *buf, size_t *io_len, size_t max_line,
                                uint8_t *out, size_t *out_len) {
    size_t cur_len = *io_len;
    const uint8_t *nl = (cur_len > 0) ? (const uint8_t *)memchr(buf, '\n', cur_len) : NULL;
    if (!nl) {
        return (cur_len > max_line) ? LINE_ERR_TOO_LARGE : LINE_NEED_MORE;
    }

    size_t nl_idx = (size_t)(nl - buf);
    size_t line_len = nl_idx;
    if (line_len > 0 && buf[line_len - 1] == '\r') { /* 빈 줄("\n") 언더플로 방어 */
        line_len--;
    }
    if (line_len > max_line) {
        return LINE_ERR_TOO_LARGE;
    }
    if (line_len > 0) { /* 0바이트 NULL 포인터 UB 차단 */
        memcpy(out, buf, line_len);
    }
    *out_len = line_len;

    size_t consumed = nl_idx + 1;
    size_t remaining = cur_len - consumed;
    if (remaining > 0) {
        memmove(buf, buf + consumed, remaining); /* 동일 버퍼 중첩 이동은 memmove 필수 */
    }
    *io_len = remaining;
    return LINE_OK;
}
```

---

<a id="struct-alignment-padding-fam-packed"></a>
### `2.9` 구조체 메모리 정렬(`_Alignof`/`_Alignas`), 패딩 바이트 오염(`memcmp` 실패·Info Leak), 유연 배열 멤버(`FAM`)와 `packed` 비정렬 역참조 UB

CPU `64B` 캐시 라인 인출과 거짓 공유(`MESI`) 하드웨어 메커니즘은 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cache-line-aos-soa-simd)(`0.8절·1.2절`)을 참조하며, 본 절은 C11/C17의 **구조체 정렬·패딩 규칙, 유연 배열 멤버(`FAM`), 비정렬 포인터 역참조 UB**에 집중합니다.

모든 완전 타입 `T`는 주소가 특정 2의 거듭제곱 배수여야 한다는 **자연 정렬 요구사항(`_Alignof(T)`, `<stdalign.h>`의 `alignof`)**을 가집니다(64비트 LP64 기준 `uint8_t` `1B`, `uint32_t` `4B`, `uint64_t`·포인터 `8B`). C 컴파일러는 구조체 배치 시 3가지 불변식을 따릅니다.

1. **선언 순서 고정:** C 컴파일러는 멤버 순서를 임의로 재배치하지 못하며 첫 멤버 오프셋은 항상 `0`입니다.
2. **내부 패딩(Internal Padding):** 각 멤버는 자신의 `_Alignof` 배수 오프셋에 놓이며 앞 멤버와의 빈틈에 패딩 바이트가 들어갑니다.
3. **최대 정렬 승계와 후미 패딩(Tail Padding):** 구조체 전체의 `_Alignof`는 **멤버 중 최대 정렬 값**이 되며, 배열 `struct S arr[2]`에서 `arr[1]`도 자연 정렬을 만족하도록 `sizeof(struct S)`를 최대 정렬 배수로 올림하는 후미 패딩이 붙습니다.

따라서 `uint8_t tag; uint64_t id; uint8_t flags;` 순으로 선언하면 내부 `7B` + 후미 `7B` 패딩이 붙어 **`24B`**가 되지만, 큰 정렬부터 `uint64_t id; uint8_t tag; uint8_t flags;`로 재배치하면 후미 `6B` 패딩만 남아 **`16B`(33% 절감)**로 줄어듭니다(`offsetof`·`_Static_assert`로 검증 가능하며, 강제 경계 정렬에는 `_Alignas(64)`를 씁니다).

이 이름 없는 **패딩 바이트의 미정(Unspecified) 값**은 두 가지 심각한 프로덕션 버그를 일으킵니다.

- **스택·힙 Info Leak 취약점:** 지역 구조체 `struct Msg m;`의 개별 필드만 대입(`m.tag = 1;`)하면 패딩 바이트에는 직전 스택 프레임이 남긴 암호 키나 ASLR 포인터 잔재가 그대로 남습니다. 이를 `send`/`write`로 그대로 송신하면 민감 메모리가 원격 유출됩니다.
- **`memcmp` 동등 비교 실패:** 필드 값이 완전히 같은 두 구조체라도 패딩 쓰레기값이 다르면 `memcmp(&a, &b, sizeof(a)) == 0`이 거짓을 반환합니다. C17까지는 필드 재대입 시 패딩 값이 미정이므로, 외부 송신 전에는 반드시 **`memset(&m, 0, sizeof(m))`으로 패딩까지 `0` 초기화**하고 동등성 비교는 필드 단위로 수행해야 합니다.

가변 길이 페이로드를 헤더 뒤에 붙일 때는 포인터 분리(`malloc` 2회)나 비표준 `payload[0]` 트릭 대신 C99/C17 **유연 배열 멤버(Flexible Array Member, `FAM`)**인 `uint8_t payload[];`를 구조체 마지막 멤버로 선언합니다. `sizeof(struct Frame)`은 후미 패딩까지만 계산하므로, 오버플로를 검증한 뒤 **`malloc(sizeof(struct Frame) + payload_len)`** 단 한 번의 할당으로 자연 정렬된 헤더와 페이로드를 단일 연속 힙 블록에 묶을 수 있습니다(단, 구조체 값 복사 시 `payload`가 절단되므로 항상 포인터로 다루어야 합니다).

반면 와이어 포맷 매핑을 위해 남용하는 **`__attribute__((packed))`는 비정렬 역참조 UB의 온상**입니다. `packed_hdr.seq`처럼 구조체 lvalue로 직접 접근할 때는 컴파일러가 분할 로드 명령어를 내보내지만, **`uint32_t *p = &packed_hdr.seq;`처럼 멤버 주소를 일반 포인터로 취하거나 수신 버퍼를 `*(uint32_t *)(buf + 1)`로 캐스팅해 역참조하면 `_Alignof(uint32_t) == 4` 위반으로 즉시 C17 UB**가 됩니다. 이는 ARMv7 등에서 `SIGBUS`를 일으킬 뿐 아니라, **x86-64에서도 컴파일러가 루프를 16바이트 정렬 전제 SIMD 명령어(`movdqa`)로 벡터화할 때 즉시 `SIGSEGV` 크래시**를 터뜨립니다. 와이어 포맷 정수는 반드시 `memcpy` 복사 후 엔디안을 변환하거나 바이트 시프트 조합으로 읽어야 합니다.

```c
#include <stdalign.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

struct BadLayout  { uint8_t tag; uint64_t session_id; uint8_t flags; }; /* 24B */
struct GoodLayout { uint64_t session_id; uint8_t tag; uint8_t flags; }; /* 16B */

_Static_assert(sizeof(struct BadLayout) == 24, "1 + 7(pad) + 8 + 1 + 7(tail)");
_Static_assert(sizeof(struct GoodLayout) == 16, "8 + 1 + 1 + 6(tail)");
_Static_assert(offsetof(struct GoodLayout, tag) == 8, "tag starts right after session_id");
_Static_assert(alignof(struct GoodLayout) == 8, "max member alignment is 8");

/* ✅ 유연 배열 멤버(FAM): 헤더 + 가변 페이로드 단일 할당 및 패딩 0 초기화 */
typedef struct {
    uint32_t len;
    uint16_t channel;
    uint8_t  payload[];
} packet_frame_t;

packet_frame_t *frame_create(uint16_t channel, const uint8_t *data, uint32_t len) {
    if ((size_t)len > SIZE_MAX - sizeof(packet_frame_t)) {
        return NULL;
    }
    packet_frame_t *f = (packet_frame_t *)malloc(sizeof(packet_frame_t) + (size_t)len);
    if (!f) {
        return NULL;
    }
    memset(f, 0, sizeof(packet_frame_t)); /* 숨은 패딩 바이트 Info Leak 원천 차단 */
    f->len = len;
    f->channel = channel;
    if (len > 0 && data) {
        memcpy(f->payload, data, (size_t)len);
    }
    return f;
}

/* ✅ 비정렬 역참조 UB(*(uint32_t*)(raw+1)) 및 엔디안 의존성이 없는 안전한 빅엔디안 디코더 */
uint32_t decode_be32_safe(const uint8_t *raw) {
    return ((uint32_t)raw[0] << 24) |
           ((uint32_t)raw[1] << 16) |
           ((uint32_t)raw[2] << 8)  |
           ((uint32_t)raw[3]);
}
```

---

<a id="fn-pointer-dispatch-and-compound-literals"></a>
### `3.2` 함수 포인터 상태 디스패치 테이블, 지정 초기화자(Designated Initializers), 복합 리터럴의 블록 수명

상태 머신이나 프로토콜 명령(Opcode) 분기가 비대해질 때 수백 줄의 `switch-case`를 데이터 주도(Data-Driven) 구조로 치환하는 C 아키텍처 패턴이 **함수 포인터 디스패치 테이블**, **지정 초기화자**, **복합 리터럴**의 결합입니다.

첫째, **함수 포인터 테이블과 간접 호출 방어**입니다. `typedef int (*op_handler_fn)(const rpc_opt_t *opt, const uint8_t *buf, size_t len);`처럼 시그니처 타입을 정의해 배열 테이블을 구성하면 `O(1)` 인덱싱으로 핸들러를 호출할 수 있습니다(표준 C에서 함수 포인터와 `void *` 간 변환은 이식성이 보장되지 않으므로 전용 `typedef`를 유지해야 합니다). 이때 테이블은 `static const`로 선언해 `.rodata`에 올려 함수 포인터 변조를 막고, 호출 직전 반드시 **① 범위 상한(`op < OP_MAX`)**과 **② 미등록 슬롯 `NULL` 여부(`table[op].handler != NULL`)**를 검증해 `0x0` 점프 크래시를 차단해야 합니다.

둘째, C99/C17 **지정 초기화자(`.field = val`, `[OP_PING] = ...`)**는 필드 추가나 `enum` 순서 변경 시 위치 기반 초기화가 일으키는 조용한 오배치 버그를 원천 방지합니다. 또한 **명시하지 않은 나머지 모든 구조체 멤버와 배열 슬롯을 표준이 `0`(`NULL`, `false`)으로 자동 초기화**해 주므로, 번호가 띄엄띄엄 떨어진 희소(Sparse) 명령 테이블에서도 빈 슬롯이 안전하게 `NULL`로 채워집니다.

셋째, C99/C17 **복합 리터럴(`(타입){ 초기화_목록 }`)의 블록 스코프 수명 함정**입니다. `(rpc_opt_t){ .timeout_ms = 200, .retries = 3 }`은 단순 상수가 아니라 **이름 없는 수정 가능한 lvalue 객체**를 생성하므로 `&((const rpc_opt_t){ .timeout_ms = 200 })`처럼 주소를 바로 함수에 넘길 수 있습니다. 그러나 저장 기간 규칙(C17 6.5.2.5p5)을 혼동하면 치명적인 Dangling Pointer가 발생합니다.

- **블록 자동 수명과 탈출 함정:** 파일 스코프 복합 리터럴만 `static` 수명이며, **함수 내부의 복합 리터럴은 자신을 둘러싼 가장 안쪽 블록(`{ ... }`)에 귀속된 자동 저장 기간(`automatic`) 스택 객체**입니다(`const`를 붙여도 C17에서는 정적 수명으로 바뀌지 않습니다). 따라서 `if (urgent) { opt_ptr = &(const rpc_opt_t){ .timeout_ms = 50 }; }`처럼 안쪽 블록에서 주소를 바깥 포인터에 저장하면, **`if` 블록의 닫는 `}`를 지나는 순간 객체 수명이 끝나** 이후 `opt_ptr` 역참조가 즉시 `stack-use-after-scope` UB로 폭발합니다. 조건문 바깥까지 설정을 유지하려면 바깥 블록에 명명된 구조체 변수를 선언하고 값 복사(`opt = (rpc_opt_t){ ... };`)로 대입해야 합니다.

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef enum { OP_NOP = 0, OP_PING = 1, OP_AUTH = 4, OP_MAX = 8 } opcode_t;

typedef struct {
    uint32_t timeout_ms;
    uint8_t  max_retries;
} rpc_options_t;

typedef int (*op_handler_fn)(const rpc_options_t *opt, const uint8_t *payload, size_t len);

typedef struct {
    const char   *name;
    op_handler_fn handler;
} dispatch_entry_t;

static int handle_ping(const rpc_options_t *opt, const uint8_t *payload, size_t len) {
    return (opt && opt->timeout_ms > 0) ? 0 : -1;
}

static int handle_auth(const rpc_options_t *opt, const uint8_t *payload, size_t len) {
    return (payload && len > 0) ? 0 : -1;
}

/* ✅ 지정 초기화자 + static const: 미지정 슬롯(0, 2, 3, 5..7)은 자동으로 {NULL, NULL} 초기화 */
static const dispatch_entry_t g_dispatch[OP_MAX] = {
    [OP_PING] = { .name = "PING", .handler = handle_ping },
    [OP_AUTH] = { .name = "AUTH", .handler = handle_auth },
};

int dispatch_command(uint8_t raw_op, bool urgent, const uint8_t *payload, size_t len) {
    if (raw_op >= OP_MAX || !g_dispatch[raw_op].handler) {
        return -2;
    }

    /* ❌ 금지: if (urgent) { opt_ptr = &(const rpc_options_t){ .timeout_ms = 50 }; } -> '}' 즉시 소멸!
     * ✅ 안전: 바깥 블록 변수에 값 복사로 대입하거나, 단일 호출 인자로만 즉시 전달 */
    rpc_options_t opt = urgent
        ? (rpc_options_t){ .timeout_ms = 50,  .max_retries = 1 }
        : (rpc_options_t){ .timeout_ms = 500, .max_retries = 3 };

    (void)handle_ping(&(const rpc_options_t){ .timeout_ms = 100, .max_retries = 2 }, NULL, 0);
    return g_dispatch[raw_op].handler(&opt, payload, len);
}
```

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **포인터 산술과 경계** | `p + n`은 `n * sizeof(*p)` 스케일링, 동일 배열 내부 및 `one-past-the-end`까지만 합법 | `ptr + len > end`에서 비신뢰 `len`으로 범위 밖 UB 및 주소 래핑 우회 Over-read 발생 | `ptr <= end` 불변식 확인 후 `(size_t)(end - ptr) < len` 뺄셈 검증 선행 |
| **배열 붕괴와 차원** | `sizeof`·`_Alignof`·`&arr` 외 모든 식과 함수 매개변수에서 `T[N]`이 `T *`로 붕괴 | 매개변수 `int a[10]`에 `sizeof(a)` 호출해 `8B`만 초기화, `int (*)[C]`를 `int **`로 오인해 크래시 | `(ptr, len)` 쌍 명시 전달, 동적 행렬은 단일 연속 할당 후 `buf[r * cols + c]` 인덱싱 |
| **버퍼·문자열 계약** | `snprintf`는 '기록됐을 길이' 반환, `memcpy`는 중첩 금지 및 C17에서 `len == 0`이라도 `NULL` UB | `strncpy` 널 미종료 유출, 중첩 구간 `memcpy` 프레임 파손, 임베디드 `NUL`에서 `strchr` 조기 중단 | `ret < 0 \|\| (size_t)ret >= cap` 검증, 슬라이딩은 `len > 0` 가드 + `memmove`·`memchr` 사용 |
| **정렬·패딩·`FAM`** | 멤버 `_Alignof` 배수 배치 및 최대 정렬 배수 후미 패딩, 가변 꼬리는 `FAM`(`payload[]`) 표준화 | 미초기화 패딩 `send()` 시 스택 Info Leak·`memcmp` 불일치, `packed` 멤버 포인터 역참조 시 `SIGBUS`/`SIGSEGV` | 큰 정렬 순 필드 배치, 직렬화 전 `memset` 0 초기화, 와이어 정수는 `memcpy`·바이트 시프트 해독 |
| **테이블·복합 리터럴** | 지정 초기화자가 미지정 슬롯을 `0` 초기화, 블록 내 복합 리터럴은 가장 안쪽 `{}` 자동 수명 | 미등록 명령 슬롯 `NULL` 점프, `if` 블록 안 복합 리터럴 주소를 바깥 포인터에 담아 Dangling UB 발생 | `static const` 테이블 + 상한·`NULL` 가드, 블록 너머 유지 시 바깥 변수에 값 복사로 수명 확보 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 버퍼 파서에서 `if (cur + len > end)` 대신 굳이 `if ((size_t)(end - cur) < len)`으로 빼서 비교하는 이유가 무엇인가요?**
>   **A.** 외부 입력인 `len`이 클 때 `cur + len`을 계산하는 것 자체가 배열의 `one-past-the-end`를 벗어나는 즉시 포인터 산술 UB가 되며, 하드웨어 주소 덧셈 래핑으로 `end`보다 작아져 경계 검사가 우회되는 취약점 경로를 구조적으로 배제하기 위해서입니다.
> * **Q. `int arr[4]`에서 `arr + 1`과 `&arr + 1`은 둘 다 포인터 덧셈인데 왜 결과 주소가 다른가요?**
>   **A.** `arr`는 첫 원소를 가리키는 `int *`로 붕괴되어 `+ 1` 시 `sizeof(int)`인 4바이트만 전진하지만, `&arr`는 붕괴 예외 규칙에 따라 배열 전체를 가리키는 `int (*)[4]` 타입이므로 `+ 1` 시 `sizeof(arr)` 전체인 16바이트를 건너뛰기 때문입니다.
> * **Q. x86-64는 비정렬 메모리 접근을 하드웨어가 허용하는데도 `__attribute__((packed))` 멤버 주소를 `uint32_t *`로 캐스팅하면 왜 크래시가 날 수 있나요?**
>   **A.** C 표준상 정렬 요구사항을 어긴 포인터 역참조 자체가 UB이므로, 컴파일러가 `uint32_t *`는 당연히 4바이트 정렬되어 있다고 믿고 루프를 정렬 필수 SIMD 명령어(`movdqa` 등)로 벡터화하면 x86-64에서도 즉시 `SIGSEGV`가 발생하기 때문입니다.
> * **Q. 함수 안 `if` 블록에서 `&(const Config){ .timeout = 50 }` 주소를 바깥 포인터에 저장하면 `const`인데도 왜 Dangling Pointer가 되나요?**
>   **A.** `const`는 읽기 전용 타입 한정자일 뿐 저장 기간을 `static`으로 바꾸지 않으므로, 함수 내부 복합 리터럴은 가장 안쪽 `if` 블록의 닫는 중괄호 `}`에서 자동 수명이 끝나는 스택 객체이기 때문입니다.

---

# Part 2. Undefined Behavior, 수명·할당자 아키텍처, 번역 단위와 ABI

## 구획 3. Strict Aliasing, Undefined Behavior(UB), 컴파일러 최적화의 역습 (`3.6 → 5.0`)

---

<a id="ub-as-if-rule-and-dead-branch-elimination"></a>
### `3.6` [Bridge 2] 왜 컴파일러는 UB가 절대 없다고 가정하는가: As-If 규칙과 분기·널 검사 삭제 메커니즘

Part 1에서 다룬 정수 승격, 부호 있는 산술 오버플로, 포인터 경계 규칙을 흔히 "CPU 하드웨어가 비트를 어떻게 처리하는가"의 문제로 오해하기 쉽습니다. x86-64나 ARM64의 2의 보수 가산기에서 `INT_MAX + 1`은 예외 없이 `INT_MIN`으로 래핑(Wrapping)되므로, 디버그 빌드(`-O0`)만 확인한 개발자는 자기 타겟에서는 안전하다고 단정하곤 합니다. 그러나 C 코드는 하드웨어로 직행하는 어셈블리가 아니라 **C 추상 기계(Abstract Machine)** 명세를 해석하는 최적화 컴파일러(Clang/LLVM, GCC)를 먼저 통과합니다.

C17 표준은 코드 실행 결과의 확정 수준을 세 가지 범주로 엄격히 구분합니다.

| 분류 범주 | C17 표준의 요구사항 및 문서화 의무 | 최적화기의 추론 방식 | 대표적인 사례 |
| :--- | :--- | :--- | :--- |
| **Implementation-Defined (구현 정의 동작)** | 여러 선택지 중 컴파일러·ABI 구현체가 택한 동작을 **반드시 문서화하고 일관되게 보장**해야 합니다. | 타겟 규칙으로 확정된 동작을 유지하며 분기를 임의 삭제하지 않습니다. | 기본 `char`의 부호 유무, 음수 우시프트(`-4 >> 1`) 산술 확장 여부, `sizeof(long)` 크기입니다. |
| **Unspecified (미지정 동작)** | 적법한 후보군 중에서 컴파일러가 **문서화 의무 없이** 매 평가 시점·최적화 수준마다 임의 선택합니다. | 레지스터 할당과 명령어 스케줄링에 가장 유리한 순서를 매번 고릅니다. | 함수 인자 평가 순서(`f(g(), h())`), 이항 연산자 피연산자 평가 순서, 문자열 리터럴 병합 여부입니다. |
| **Undefined Behavior (미정의 동작, UB)** | 잘못된 구문·데이터에 대해 **표준이 어떠한 요구사항도 두지 않습니다.** | **"적법한 C 프로그램에서는 절대 도달하지 않는 상태"**로 간주하고 관련 분기를 역추적해 삭제합니다. | 부호 있는 정수 오버플로, `NULL`·해제 포인터 역참조, Strict Aliasing 위반, 비순서 스칼라 수정입니다. |

컴파일러가 UB를 공격적으로 활용하는 근거는 **As-If 규칙(C17 §5.1.2.3)**과 **관측 가능한 동작(Observable Behavior)**입니다. 표준이 컴파일러에 강제하는 의무는 ① `volatile` 객체 접근 순서·횟수, ② 종료 시 파일에 기록된 데이터, ③ 대화형 I/O 장치 출력이라는 세 가지 관측 가능한 동작만 원본과 같게 보존하라는 것입니다. 이 결과만 유지된다면 중간 수식을 상수로 접거나(Constant Folding) 도달 불가능한 분기를 제거(Dead Code Elimination)해도 완전히 합법입니다.

여기서 **"적법한 프로그램에는 UB가 절대 없다"**는 전제가 중간 표현(IR) 패스와 결합하면, 마치 시간을 거슬러 올라가 방어 코드를 지우는 **시간 역행(Time-Travel)급 참사**가 벌어집니다.

1. **선행 역참조 이후의 `if (p == NULL)` 방어문 통째 삭제 (Linux 커널 `tun_chr_poll` CVE-2009-1897 원리):**
   실제 Linux 커널 드라이버(`drivers/net/tun.c`)의 권한 상승 취약점 원리입니다. 선언부에서 `struct sock *sk = tun->sk;`처럼 포인터 `tun`을 먼저 역참조한 뒤 바로 아래에 `if (!tun) return POLLERR;`를 배치했습니다. `-O2` 컴파일러는 첫 줄에서 `tun->sk` 역참조가 수행된 순간 **"만약 `tun == NULL`이었다면 이미 첫 줄에서 UB이므로, 둘째 줄에 도달한 이상 `tun != NULL`이 확정되었다"**고 추론합니다. 그 결과 `if (!tun)` 검사문 전체가 데드 코드로 삭제되었고, 공격자가 0번 가상 페이지를 매핑해 커널 코드 실행 권한을 탈취하는 참사로 이어졌습니다.
2. **부호 있는 루프 인덱스 오버플로 불가 가정(`nsw`)으로 인한 무한 루프 변질:**
   LLVM IR은 부호 있는 정수 덧셈에 `nsw`(No Signed Wrap) 속성을 부여합니다. 개발자가 오버플로를 사후 감지하려고 `if (x + 100 < x)`를 작성하면 수학적으로 항상 거짓(`false`)으로 상수 폴딩되어 증발합니다. 나아가 `for (int i = 0; i <= n; ++i)`에서 `n == INT_MAX`이거나, 루프 본문의 부호형 배열 인덱싱(`buf[i]`)으로부터 컴파일러가 `i`는 절대 오버플로하지 않는다고 추론하면, 래핑에 의존하던 종료 조건이 항상 참으로 치환되어 종료 조건 없는 무한 루프로 돌변합니다.

참고로 Linux 커널처럼 레거시 드라이버 방어가 중요한 환경에서는 `-fno-delete-null-pointer-checks`나 `-fwrapv`(부호 있는 오버플로를 2의 보수 래핑으로 강제 정의) 플래그로 최적화기를 억제하기도 하지만, 일반 유저스페이스 C 프로젝트에서는 루프 벡터화 손실을 막기 위해 표준 의미론을 준수하고 CI에서 **UBSan(`-fsanitize=undefined`)**으로 런타임 위반을 즉시 검출하는 것이 정석입니다.

```c
#include <limits.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

struct tun_ctx {
    int sock_fd;
    uint32_t flags;
};

/* [위험 1 — CVE-2009-1897 원리] 선행 역참조로 인해 뒤따르는 NULL 검사가 -O2에서 증발합니다. */
int poll_tun_broken(const struct tun_ctx *tun) {
    int fd = tun->sock_fd; /* 1. 역참조 선행 (tun == NULL이면 이미 UB) */
    if (tun == NULL) {     /* 2. 컴파일러가 항상 false로 판정해 통째로 삭제! */
        return -1;
    }
    return fd;
}

/* [방어 1] 모든 멤버 접근·역참조보다 NULL 검사가 반드시 앞서는 순서를 강제합니다. */
int poll_tun_safe(const struct tun_ctx *tun) {
    if (tun == NULL) {
        return -1;
    }
    return tun->sock_fd;
}

/* [위험 2] 부호형 산술 오버플로 불가(nsw) 가정으로 종료 조건이 무력화되는 루프입니다. */
int count_steps_broken(int start, int step) {
    int count = 0;
    /* 양수 step을 계속 더해 오버플로 음수가 되면 멈출 것이라 기대하지만 -O2에서 무한 루프가 됩니다. */
    for (int cur = start; cur > 0; cur += step) {
        count++;
    }
    return count;
}

/* [방어 2] 부호형 산술이 일어나기 '전'에 INT_MAX/INT_MIN 경계로 오버플로를 차단합니다. */
bool safe_add_int(int a, int b, int *out) {
    if (out == NULL) {
        return false;
    }
    if ((b > 0 && a > INT_MAX - b) || (b < 0 && a < INT_MIN - b)) {
        return false;
    }
    *out = a + b;
    return true;
}
```

---

<a id="effective-type-strict-aliasing-and-memcpy"></a>
### `4.0` 유효 타입(Effective Type)과 Strict Aliasing(`-fstrict-aliasing`): 포인터 캐스팅 타입 퍼닝 UB와 `memcpy` 합법 경로

두 포인터가 같은 메모리 주소를 가리키는 현상을 **별칭(Aliasing)**이라 합니다. 만약 컴파일러가 "`int *a`에 값을 쓰면 `float *b`가 가리키는 값도 바뀔 수 있다"고 가정해야 한다면 어떤 일이 벌어질까요? 루프 안에서 `*b`를 참조할 때마다 CPU 레지스터에 캐싱해 두지 못하고 매번 L1 캐시/메모리에서 다시 로드(Reload)해야 하며, 명령어 재배치와 SIMD 자동 벡터화(Auto-Vectorization)가 원천 봉쇄됩니다.

이 성능 장벽을 해결하기 위해 C 표준은 `-O2` 이상의 기본값인 **Strict Aliasing(`-fstrict-aliasing`, TBAA: 타입 기반 별칭 분석)**을 채택했습니다. **"서로 호환되지 않는 타입의 포인터(`int *`와 `float *`)는 절대 같은 객체를 가리키지 않는다"**고 전제할 수 있도록 비호환 포인터 역참조를 UB로 규정한 것입니다. 이 판단 기준이 **C17 유효 타입(Effective Type, §6.5p6–7)** 규칙입니다.

1. **선언된 변수의 유효 타입:** 지역·전역·구조체 변수처럼 선언문을 가진 객체는 **선언된 타입 자체가 영구적인 유효 타입**입니다.
2. **선언 없는 `malloc` 메모리의 유효 타입:** `malloc`/`calloc`/`realloc`으로 할당받은 힙 블록은 처음에는 유효 타입이 없으나, 문자형이 아닌 lvalue 포인터로 **첫 쓰기(Write)를 수행하는 순간 그 쓰기 타입이 유효 타입으로 결정**됩니다(`memcpy`/`memmove` 복사 시에는 원본의 유효 타입이 전이됩니다). 일단 `float`를 기록해 유효 타입이 확정된 힙 영역을 `uint32_t *`로 캐스팅해 읽으면 똑같이 Strict Aliasing UB가 발생합니다.

C17 표준(§6.5p7)이 허용하는 **Strict Aliasing 예외 3가지**는 다음과 같습니다.

- **예외 ① 호환 타입·한정자 추가·부호 변형:** 유효 타입과 호환되거나, `const`/`volatile` 한정자를 추가한 버전, 또는 부호 유무만 다른 대응 정수형(`int32_t` 객체를 `const uint32_t *`로 접근)입니다.
- **예외 ② 문자형 포인터(`char *`, `unsigned char *`) 바이트 읽기:** 임의 객체의 내부 바이트 표현(Object Representation)을 직렬화·검사하기 위해 `unsigned char *`(또는 `char *`)로 접근하는 것은 언제나 합법입니다. 단, **역방향은 예외가 아닙니다!** `unsigned char buf[64]` 배열 버퍼를 `(uint32_t *)buf`로 캐스팅해 역참조하면 유효 타입(`unsigned char`) 위반이자 정렬(Alignment) 위반 UB가 됩니다.
- **예외 ③ 해당 유효 타입을 멤버로 포함한 집합체(`struct`) 또는 공용체(`union`)** 포인터 접근입니다.

대표적인 장애 패턴인 `*(uint32_t *)&my_float` 포인터 캐스팅 타입 퍼닝(Type Punning)을 `-O2`에서 컴파일하면 어셈블리 수준에서 의존성이 끊어집니다. 예를 들어 x86-64 ABI에서 인자 `my_float`가 `xmm0` 레지스터에 담겨 들어왔을 때, `&my_float` 주소를 취했으므로 스택 슬롯에 일단 값을 내리더라도 TBAA는 "`uint32_t *`를 통한 `xorl` 메모리 수정은 `float` 객체 `my_float`와 별칭일 수 없다"고 단정합니다. 그 결과 수정된 스택 메모리를 `xmm0`로 다시 적재(`movss`)하는 명령 자체를 생략하고 초기 `xmm0` 값을 그대로 `ret`해 버려 비트 반전이 완전히 증발합니다.

합법적인 대안은 두 가지입니다. **C99/C17에서는 `union { float f; uint32_t u; }`의 한 멤버에 쓰고 다른 멤버를 읽는 공용체 교차 읽기(§6.5.2.3 각주 97)가 공식 허용**됩니다(단, C++ 표준에서는 비활성 공용체 멤버 읽기가 여전히 UB이므로 C/C++ 공용 헤더에서는 이식성 지뢰가 됩니다). 따라서 C와 C++ 모두에서 100% 호환되며 비정렬 바이트 버퍼 읽기까지 동시에 해결하는 표준 정석은 **`memcpy(&dst, &src, sizeof(dst))`**입니다. 고정 크기 `memcpy`는 컴파일러 내장 인트린식으로 처리되어 `-O2`에서 함수 호출이나 스택 경유 없이 단일 레지스터 이동 명령(`movd` / ARM64 `fmov`) 한 줄로 변환됩니다.

```c
#include <stdint.h>
#include <string.h>

/* [위험] 포인터 캐스팅 타입 퍼닝: -O2 TBAA에서 비트 반전이 무시되고 기존 x가 반환될 수 있습니다. */
float negate_float_broken(float x) {
    uint32_t *bits = (uint32_t *)&x;
    *bits ^= 0x80000000U; /* Strict Aliasing 위반 UB! */
    return x;
}

/* [C17 합법] 공용체(union) 멤버 교차 읽기 (단, C++ 번역 단위와 공유하는 헤더에서는 비권장) */
uint32_t float_bits_union_c17(float x) {
    union { float f; uint32_t u; } pun;
    pun.f = x;
    return pun.u;
}

/* [C/C++ 무비용 표준 정석] memcpy 타입 퍼닝 및 바이트 버퍼 역직렬화 (-O2에서 레지스터 이동 1줄) */
_Static_assert(sizeof(float) == sizeof(uint32_t), "IEEE-754 32-bit 크기 불일치");

float negate_float_safe(float x) {
    uint32_t bits = 0;
    memcpy(&bits, &x, sizeof(bits));
    bits ^= 0x80000000U;
    float out = 0.0f;
    memcpy(&out, &bits, sizeof(out));
    return out;
}

uint32_t read_u32_safe(const unsigned char *buf) {
    uint32_t v = 0;
    memcpy(&v, buf, sizeof(v));
    return v;
}
```

---

<a id="unspecified-evaluation-order-and-uninit"></a>
### `4.3` 평가 순서 미지정(Unspecified)과 비순서 수정(Unsequenced) UB, 미초기화 읽기 오염 전파

연산자 우선순위(Precedence)와 결합 법칙은 구문 트리의 묶임만 결정할 뿐 **런타임 평가 순서**를 보장하지 않습니다. C11/C17 표준은 시퀀스 포인트를 정교화한 **Sequenced-Before(§5.1.2.3)** 관계로 실행 순서를 정의합니다.

- **평가 순서가 보장되는 연산자:** 단락 평가 논리 연산자 **`&&`**, **`||`**, 삼항 연산자 **`?:`**, 이항 **콤마 연산자 `,`**(주의: 함수 인자 구분자 `f(a, b)`의 쉼표는 콤마 연산자가 아닙니다!), 그리고 전체 수식을 마치는 세미콜론 `;`입니다.
- **미지정(Unspecified) 평가 구간:** **함수 호출 인자들(`f(g(), h())`)과 일반 이항 산술·비교·대입 연산자(`a() + b()`)의 피연산자 평가 순서는 미지정**입니다. 이때 함수 호출 진입과 반환은 시퀀스 경계를 형성하므로 `g()`와 `h()`의 내부 실행이 서로 뒤섞이지는 않지만(*Indeterminately Sequenced*), 어느 함수가 먼저 호출될지는 최적화 수준마다 달라질 수 있습니다.
- **비순서 수정(Unsequenced) UB:** 함수 경계나 `sequenced-before` 관계가 없는 인라인 수식에서 동일한 스칼라 객체를 동시에 수정하거나 수정과 값 읽기를 섞으면(`i = i++`, `arr[i] = i++`, `++i + i`) 단순한 순서 미지정이 아니라 **즉각적인 Undefined Behavior**가 발생합니다.

이와 결합해 심각한 보안 결함을 낳는 주범이 **초기화되지 않은 자동 변수(Indeterminate Value) 읽기**입니다. 미초기화 지역 변수를 읽는 것은 단순히 "스택에 남아 있던 랜덤 쓰레기 상수가 읽히는 것"이 아닙니다. 주소조차 취하지 않은 자동 변수의 미초기화 읽기는 C17(§6.3.2.1p2)상 즉시 UB가 될 수 있으며, LLVM/GCC IR에서는 **`undef` 또는 `poison` 값**으로 취급됩니다. 최적화기는 `undef`/`poison`이 쓰이는 매 지점마다 자기에게 유리한 서로 다른 비트 값을 가정할 수 있으므로, `if (auth)`와 `if (!auth)` 양쪽 분기 조건이 뒤틀리거나 에러 경로에서 채워지지 않은 출력 플래그를 타고 **보안 권한 검증 분기 전체가 우회**될 수 있습니다. 선언 즉시 명시적 초기화(`= 0`, `= {0}`)를 수행하는 것은 물론, 프로덕션 빌드에 **`-ftrivial-auto-var-init=zero`** 완화 플래그를 켜서 모든 자동 변수를 영(0) 초기화해야 합니다.

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

static uint32_t next_id(uint32_t *seq) {
    *seq += 1U;
    return *seq;
}

/*
 * [위험 대조]
 * - i = i++; 또는 arr[i] = i++; -> 동일 스칼라 비순서 수정·참조로 즉시 Unsequenced UB! (-Wunsequenced)
 * - send_pair(next_id(&s), next_id(&s)); -> 인자 평가 순서가 Unspecified라 호출 순서가 뒤바뀔 수 있음
 */
void fill_pair_sequenced(uint32_t out[2], uint32_t *seq) {
    uint32_t a = next_id(seq); /* 세미콜론(;)으로 선행 순서를 명확히 분리합니다. */
    uint32_t b = next_id(seq);
    out[0] = a;
    out[1] = b;
}

/* 미초기화 poison 오염 전파를 막기 위해 호출자 선언부와 피호출자 진입부 모두 초기화합니다. */
static int check_token_hdr(const uint8_t *buf, size_t len, bool *out_valid) {
    if (buf == NULL || out_valid == NULL) {
        return -1;
    }
    *out_valid = false;
    if (len < 2U) {
        return -1;
    }
    *out_valid = (buf[0] == 0xAAU && buf[1] == 0x55U);
    return 0;
}

bool verify_access_safe(const uint8_t *pkt, size_t len) {
    bool valid = false; /* 미초기화 방치 금지 (-ftrivial-auto-var-init=zero 병행 권장) */
    if (check_token_hdr(pkt, len, &valid) != 0) {
        return false;
    }
    return valid;
}
```

---

<a id="restrict-contract-and-self-aliasing-uaf"></a>
### `4.7` `restrict` 비별칭 계약과 자기 별칭(Self-Aliasing) 슬롯 교체의 Use-After-Free 방어

`4.0`의 Strict Aliasing은 서로 다른 타입 간에만 작동하므로, `void add_vec(size_t n, float *out, const float *a, const float *b)`처럼 **동일 타입(`float *`)** 포인터들 사이에서는 `out`이 `a`나 `b`와 겹칠 가능성 때문에 컴파일러가 매 스토어 뒤 메모리 재적재를 수행하고 SIMD 벡터화를 주저하게 됩니다. 이때 C99/C17 **`restrict`** 한정자를 붙여 `float * restrict out`으로 선언하면, **"함수 실행 동안 `out`이 가리키는 영역은 오직 `out` 파생 포인터로만 접근되며 다른 포인터와 절대 겹치지 않는다"**고 개발자가 보증하여 불필요한 메모리 재적재를 없애고 순수 SIMD 벡터화를 끌어냅니다(`memcpy`에 `restrict`가 있고 `memmove`에는 없는 이유입니다). 단, 겹치는 포인터를 넘기는 순간 즉시 UB가 터집니다.

반면 범용 버퍼·문자열 슬롯 갱신 API에서는 호출자가 **자기 자신의 내부 포인터(Self-Aliasing)**를 넘기는 상황이 빈번해 프로덕션 단골 장애를 일으킵니다. 예를 들어 `buf_replace(Buf *b, const uint8_t *src, size_t len)`이나 문자열 슬롯 교체 함수에 호출자가 부분 슬라이스를 남기려고 **`buf_replace(b, b->data + offset, sub_len)`**을 전달했다고 해 보겠습니다.

- **기존 버퍼 선행 `free`의 참사:** 새 메모리에 복사하기 전에 `free(b->data)`를 먼저 호출하면 `src`(`b->data + offset`)가 즉시 해제된 힙을 가리켜 뒤따르는 `memcpy`에서 **Use-After-Free**가 폭발합니다.
- **선행 `realloc`의 참사:** `realloc(b->data, sub_len)`이 블록을 새 주소로 옮기며 구 블록을 해제하는 순간, 인자로 넘어온 옛 포인터 `src`가 무효화되어 역시 Use-After-Free가 터지며 할당 실패 시 원본 데이터마저 유실할 위험이 생깁니다.

정석 해법은 **Copy-Before-Free(선 복제 후 해제)**입니다. 예를 들어 `*slot`이 `"Auth: token123"`을 가리킬 때 `safe_buf_replace_copy_before_free(&slot, slot + 6)`이 호출되면, ① 오버플로를 검증해 `alloc_sz = 9`짜리 **임시 새 버퍼 `copy`를 먼저 `malloc`하고**(실패 시 기존 `"Auth: token123"` 100% 보존), ② 기존 버퍼가 온전히 살아 있는 상태에서 `"token123\0"`을 `memcpy`로 완전히 옮겨 담은 뒤, ③ **마지막에 구 버퍼를 `free`하고 슬롯 포인터를 원자적으로 교체**합니다. 이는 완전 동일 포인터(`&slot, slot`)를 넘겼을 때도 무결하게 동작합니다.

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

/* 1. restrict 비별칭 계약: 영역 비겹침을 보증해 재적재를 제거하고 SIMD 자동 벡터화를 활성화합니다. */
void add_vec(size_t n,
             float * restrict out,
             const float * restrict a,
             const float * restrict b) {
    for (size_t i = 0; i < n; ++i) {
        out[i] = a[i] + b[i];
    }
}

static bool safe_add_sz(size_t a, size_t b, size_t *out) {
    if (SIZE_MAX - a < b) {
        return false;
    }
    *out = a + b;
    return true;
}

/* 2. 바이너리 버퍼 Copy-Before-Free: buf_replace(b, b->data + offset, sub_len) 자기 별칭 완벽 방어 */
typedef struct {
    uint8_t *data;
    size_t len;
    size_t cap;
} Buf;

bool buf_replace(Buf *b, const uint8_t *src, size_t len) {
    if (b == NULL || (src == NULL && len > 0U)) {
        return false;
    }
    if (len == 0U) {
        free(b->data);
        b->data = NULL;
        b->len = 0U;
        b->cap = 0U;
        return true;
    }
    uint8_t *copy = (uint8_t *)malloc(len);
    if (copy == NULL) {
        return false; /* OOM 시 기존 b->data 무결성 보존 */
    }
    memcpy(copy, src, len); /* 구 버퍼 해제 전에 복제 완료 */
    free(b->data);          /* 복제 완료 후 구 버퍼 해제 */
    b->data = copy;
    b->len = len;
    b->cap = len;
    return true;
}

/* 3. C 문자열 슬롯 Copy-Before-Free (cwp:c/01 패턴: &slot에 slot + offset 전달 시 안전) */
bool safe_buf_replace_copy_before_free(char **slot, const char *new_str) {
    if (slot == NULL) {
        return false;
    }
    if (new_str == NULL) {
        free(*slot);
        *slot = NULL;
        return true;
    }
    size_t alloc_sz = 0;
    if (!safe_add_sz(strlen(new_str), 1U, &alloc_sz)) {
        return false;
    }
    char *copy = (char *)malloc(alloc_sz);
    if (copy == NULL) {
        return false;
    }
    memcpy(copy, new_str, alloc_sz);
    free(*slot);
    *slot = copy;
    return true;
}
```

---

<a id="secure-zeroing-dse-and-constant-time"></a>
### `5.0` [심화] 시큐어 코딩과 최적화 억제: 데드스토어 제거를 우회하는 비밀키 소거(`secure_explicit_zero`), 상수 시간 비교(`ct_memequal`), `volatile`의 정확한 용도

하드웨어 스토어 버퍼 원리와 멀티스레드 메모리 배리어(`acquire`/`release`/`seq_cst`), 그리고 `volatile`이 스레드 락을 대체하지 못하는 이유는 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cas-atomics-and-memory-barriers) `4.0절`에서 다루었으므로, 여기서는 **단일 스레드 추상 기계에서 컴파일러 최적화가 일으키는 보안 역습과 `volatile`의 정식 표준 용도**에 집중합니다.

첫째는 **Dead-Store Elimination(DSE)의 비밀키 소거 증발**입니다. 스택에 암호키나 HMAC 파생 패드(`ipad`/`opad`)를 생성해 연산한 뒤, 함수 반환 직전(또는 `free`/`munmap` 직전)에 `memset(key, 0, sizeof(key))`를 호출하면 `-O2` 컴파일러는 **"곧 파괴될 지역 배열에 마지막으로 쓴 `0`은 관측 불가능한 죽은 스토어(Dead Store)"**라고 판단해 `memset` 호출을 통째로 지워버립니다. 그 결과 스택 프레임이나 코어 덤프, 재할당 힙에 평문 비밀키가 그대로 남습니다(`mlock`된 보안 페이지 파기 시에도 반드시 **제로화 → `munlock` → `munmap`** 순서를 지켜야 스왑 유출을 막습니다).

- **DSE 우회 기법 비교:** 가장 이식성이 높은 순수 C17 해법은 `volatile unsigned char *` 포인터로 1바이트씩 `0`을 기록하는 **`secure_explicit_zero`**입니다. `volatile` 객체를 통한 쓰기는 C17 관측 가능한 동작이므로 컴파일러가 생략할 수 없습니다(GCC/Clang에서는 인라인 분석까지 차단하는 빈 어셈블리 메모리 클로버 `__asm__ __volatile__("" : : "r"(ptr) : "memory");`를 보강하기도 합니다). 표준·플랫폼 API로는 C11 Annex K의 `memset_s`(`glibc` 미구현으로 Linux 이식성 한계), BSD/`glibc 2.25+`의 `explicit_bzero`, 그리고 C23 필수 표준으로 채택된 `memset_explicit`이 있습니다.

둘째는 **타이밍 부채널(Timing Side-Channel) 방어를 위한 상수 시간 비교(`ct_memequal`)**입니다. 표준 `memcmp`는 첫 불일치 바이트에서 즉시 조기 탈출하므로, 공격자가 응답 시간 차이를 통계 측정해 HMAC 태그나 세션 토큰을 앞자리부터 1바이트씩 역추적할 수 있습니다. 일반 포인터로 `diff |= a[i] ^ b[i]` 루프를 짜더라도 `-O2` 백엔드가 불리언 반환 패턴을 인식해 조기 탈출이나 `bcmp`/`memcmp` 호출로 되돌릴 수 있으므로, **`volatile` 바이트 읽기와 `volatile unsigned char diff = 0` 누적으로 모든 바이트를 끝까지 `XOR`·`OR` 연산**하여 데이터 의존 분기(`if`) 없이 비교해야 합니다.

셋째로 C 표준에서 **`volatile`이 실제로 쓰여야 하는 유일한 정식 용도 3가지**는 다음과 같습니다.

1. **메모리 맵 하드웨어 레지스터(MMIO):** 특정 주소에 매핑된 I/O 디바이스 상태·제어 레지스터 접근 자체가 하드웨어 부수 효과를 가질 때 레지스터 캐싱·병합을 금지합니다.
2. **비동기 시그널 핸들러와의 통신:** 시그널 핸들러와 메인 루프 사이에서 찢어지지 않는 접근이 보장된 **`volatile sig_atomic_t`** 플래그를 주고받을 때 사용합니다.
3. **`setjmp`/`longjmp` 사이에서 수정된 지역 변수 보존 (C17 §7.13.2.1p3):** `setjmp` 호출 이후 수정된 비-`volatile` 자동 변수는 `longjmp` 복귀 시 레지스터 복원 여부에 따라 값이 미정(Indeterminate)이 되므로, 갱신된 값을 보존하려면 반드시 `volatile`로 선언해야 합니다.

```c
#include <setjmp.h>
#include <signal.h>
#include <stddef.h>
#include <stdint.h>

/* 1. DSE 우회 비밀키 소거 (cwp:c/03 패턴): volatile 바이트 쓰기로 소거 코드 삭제를 차단합니다. */
void secure_explicit_zero(void *ptr, size_t len) {
    volatile unsigned char *p = (volatile unsigned char *)ptr;
    if (p == NULL) {
        return;
    }
    while (len-- > 0U) {
        *p++ = 0U;
    }
}

/* 2. 상수 시간 비교 (cwp:c/01 패턴): 조기 탈출·분기 없이 전 바이트를 XOR·OR 누적합니다. */
int ct_memequal(const void *a, const void *b, size_t n) {
    volatile const unsigned char *pa = (volatile const unsigned char *)a;
    volatile const unsigned char *pb = (volatile const unsigned char *)b;
    volatile unsigned char diff = 0U;
    for (size_t i = 0; i < n; ++i) {
        diff = (unsigned char)(diff | (pa[i] ^ pb[i]));
    }
    return diff == 0U;
}

/* 3. 정식 volatile 용도 3종: MMIO 상태 폴링, 시그널 플래그(sig_atomic_t), setjmp 지역 변수 보존 */
void mmio_wait_tx_ready(volatile const uint32_t *uart_status_reg) {
    /* volatile이 없으면 최초 1회만 레지스터로 읽어 무한 루프에 빠집니다. */
    while ((*uart_status_reg & 0x01U) == 0U) {
        /* 하드웨어 상태 비트 변화 대기 */
    }
}

static volatile sig_atomic_t g_terminated = 0;

void handle_sigint(int sig) {
    (void)sig;
    g_terminated = 1;
}

int execute_recoverable(void (*op)(jmp_buf)) {
    jmp_buf env;
    volatile int stage = 0; /* volatile이 없으면 longjmp 복귀 후 값이 미정(Indeterminate)이 됩니다. */
    if (setjmp(env) == 0) {
        stage = 1;
        op(env);
        return stage;
    }
    return -stage;
}
```

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **As-If와 UB 삭제 (`3.6`)** | 관측 가능한 동작만 유지되면 적법 코드에 UB가 없다는 전제로 분기를 역추론해 삭제합니다. | 선행 역참조 뒤 `if (p == NULL)` 방어문이 삭제되거나 부호형 오버플로 가정 루프가 무한 루프가 됩니다. | 모든 역참조 전에 `NULL`을 검사하고, 부호형 산술은 연산 전에 `INT_MAX - b` 경계로 검증합니다. |
| **Strict Aliasing (`4.0`)** | 비호환 타입 포인터는 같은 객체를 가리키지 않는다고 가정해 레지스터 캐싱과 벡터화를 수행합니다. | `*(uint32_t *)&my_float` 조작이나 바이트 버퍼의 `(uint32_t *)buf` 역참조가 `-O2`에서 깨집니다. | 바이트 읽기는 단방향 `unsigned char *`만 허용하고, 타입 퍼닝·역직렬화는 무비용 `memcpy`로 통일합니다. |
| **평가 순서와 `poison` (`4.3`)** | 인자·피연산자 평가 순서는 미지정이며, 미초기화 값은 IR에서 `undef`/`poison`으로 전파됩니다. | `arr[i] = i++` 비순서 UB가 터지거나, 미초기화 플래그로 인해 보안 검증 분기가 우회됩니다. | 부수 효과 수식을 별도 문장(`;`)으로 분리하고, 선언 즉시 초기화 및 `-ftrivial-auto-var-init=zero`를 적용합니다. |
| **`restrict`와 자기 별칭 (`4.7`)** | `restrict`는 영역 비겹침을 보증하며, 일반 슬롯 교체 함수는 내부 포인터 전달 위험에 노출됩니다. | `buf_replace(b, b->data + off, len)`에서 선행 `free`나 `realloc` 시 즉시 Use-After-Free가 터집니다. | 비겹침 수치 커널에만 `restrict`를 쓰고, 슬롯·버퍼 교체는 **Copy-Before-Free**로 구현합니다. |
| **DSE 우회와 `volatile` (`5.0`)** | 수명 종료 직전 버퍼의 일반 `memset`은 DSE가 삭제하며, `memcmp`는 첫 불일치에서 조기 반환합니다. | 스택·힙에 평문 비밀키가 잔류하고, 응답 시간 차이로 HMAC 태그가 1바이트씩 역추적됩니다. | 키 소거는 `secure_explicit_zero`, 태그 비교는 `ct_memequal`을 쓰고 `volatile`은 MMIO·시그널·`setjmp`에 한정합니다. |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `malloc`으로 할당받은 메모리는 선언된 타입이 없는데, 원하는 포인터 타입으로 번갈아 캐스팅해서 읽어도 Strict Aliasing 위반이 아닌가요?**
>   **A.** 아닙니다, 선언 없는 동적 메모리라도 문자형이 아닌 포인터로 첫 번째 쓰기(Write)를 수행하는 순간 그 타입이 유효 타입(Effective Type)으로 확정되므로 이후 비호환 포인터로 역참조하면 Strict Aliasing 위반 UB가 됩니다.
> * **Q. 포인터 캐스팅 대신 `memcpy`로 4바이트 `float`를 `uint32_t`로 옮기면 매번 함수 호출 오버헤드가 발생하지 않나요?**
>   **A.** 현대 Clang과 GCC는 고정 크기 `memcpy`를 내장 인트린식으로 처리하므로 `-O2`에서 함수 호출 없이 단일 레지스터 이동 명령(`movd`) 한 줄로 최적화되면서 Strict Aliasing과 정렬 제약까지 동시에 해결합니다.
> * **Q. 버퍼 교체 함수에서 기존 버퍼를 `free`하지 않고 `realloc`으로 크기만 조절한 뒤 복사하면 자기 별칭(Self-Aliasing)이 안전해지나요?**
>   **A.** 안전하지 않습니다, `realloc`이 블록을 새 주소로 옮기며 구 블록을 해제하는 순간 인자로 넘긴 옛 내부 포인터(`b->data + offset`)가 무효화되어 Use-After-Free가 발생하므로 반드시 새 버퍼에 선 복제 후 구 버퍼를 해제(Copy-Before-Free)해야 합니다.
> * **Q. 함수 반환 직전에 스택의 개인키 배열을 `memset(key, 0, 32)`로 지웠는데 왜 릴리스 바이너리에서 키가 그대로 남나요?**
>   **A.** `-O2` 최적화기의 데드스토어 제거(DSE) 패스가 곧 수명이 끝나는 지역 배열에 대한 쓰기를 관측 불가능한 연산으로 판단해 `memset` 호출을 통째로 삭제하므로, 관측 가능한 쓰기를 강제하는 `secure_explicit_zero`나 `memset_explicit`을 사용해야 합니다.

---

## 구획 4. 저장 수명 주기, 동적 할당자(`malloc`/Arena), UAF·Double-Free 방어 (`5.4 → 6.8`)

---

<a id="storage-duration-and-dangling-pointer"></a>
### `5.4` [Bridge 3] 4가지 저장 기간(`automatic` · `static` · `_Thread_local` · `allocated`)과 스코프 탈출 Dangling Pointer

앞선 구획들이 포인터의 **공간적 경계(Spatial Bounds)**와 바이트 레이아웃을 다루었다면, 구획 4는 메모리의 생성·소멸 시점을 지배하는 **시간적 수명 주기(Temporal Lifetime)**를 다룹니다. 요구 페이징, VMA, Swap, OOM Killer, Stack Canary·NX·ASLR 일반론은 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#demand-paging-swap-and-overcommit)(`2.4절`) 및 [`05-security-and-sandboxing.md`](../cs/systems/05-security-and-sandboxing.md#memory-corruption-canary-nx-aslr)(`0.0절`)을 참조하시고, 여기서는 C17 저장 기간 규칙과 유저 공간 메모리 관리에 집중합니다.

식별자의 **스코프(Scope, 코드 가시 범위)**와 객체의 **저장 기간(Storage Duration, 물리 바이트 생존 구간)**은 별개의 축입니다. C17(`6.2.4`)은 수명을 다음 4가지로 규정합니다.

| 저장 기간 | 선언 위치 및 지정자 | 생성·소멸 시점 (수명) | 미명시 시 기본 초기화 | 멀티스레드 가시성·안전성 |
| :--- | :--- | :--- | :--- | :--- |
| **`automatic`** | 블록 내부 지역 변수(`static` 미지정), 매개변수, 함수 내 복합 리터럴 | 블록 진입 시 생성, 블록 종료 시 즉시 소멸 | **미초기화** (이전 스택 잔류 쓰레기 값) | 호출 스레드 전용 스택에 격리되나 주소를 외부로 넘기면 위험 |
| **`static`** | 파일 스코프 전역 변수, 블록 내부 `static` 변수 | 프로그램 시작 전 생성, 프로세스 종료 시 소멸 | **영초기화 보장** (`0`, 널 포인터) | 전 스레드가 **단일 주소를 공유**해 무동기화 쓰기 시 데이터 레이스 |
| **`_Thread_local`** | 파일 스코프 `_Thread_local`, 블록 내 `static _Thread_local` | 스레드 시작 시 생성, 해당 스레드 종료 시 소멸 | **스레드별 영초기화 보장** (TLS 복제) | 스레드별 독립 사본으로 무락 안전하나 동일 스레드 내 중첩 호출 주의 |
| **`allocated`** | `malloc` / `calloc` / `realloc` / `aligned_alloc` 반환 블록 | 할당 반환 시점부터 `free`(또는 재할당 이동)까지 | `calloc`만 영초기화, 나머지는 **미초기화** | 포인터 보유 스레드 모두 접근 가능하며 소유권·동기화는 호출자 책임 |

레거시 C에서 `static` 수명이 낳은 대표적 결함은 **`strtok`, `localtime`, `strerror` 같은 비재진입(Non-reentrant) 표준 함수**입니다. 이들은 호출자에게 버퍼를 받지 않으려고 함수 내부의 숨겨진 `static` 버퍼에 상태를 적고 그 주소를 반환합니다. 결과적으로 멀티스레드 동시 호출이나 중첩 루프 파싱 시 단일 `static` 버퍼가 덮어씌워져 데이터가 파손됩니다. 현대 C에서는 호출자가 문맥·출력 버퍼를 직접 주입하는 **재진입 변형(`strtok_r`, `localtime_r`)**으로 멀티스레드와 동일 스레드 중첩 호출을 동시에 격리하거나, 시그니처 변경이 어려운 스레드 상태에는 C11 **`_Thread_local`**을 써서 스레드별 TLS 슬롯을 분리합니다(블록 스코프에서 `_Thread_local`을 쓸 때는 C17 규칙상 `static` 또는 `extern` 병기가 필수입니다).

반면 `automatic` 수명에서 가장 교묘한 장애는 **Stack-Use-After-Return**과 **Stack-Use-After-Scope**입니다. 지역 배열·구조체 주소를 함수 밖으로 반환하거나 비동기 작업 큐(워커 스레드, 이벤트 루프 콜백)에 넘겨도, 스택 페이지 자체는 여전히 매핑되어 있어 즉시 `SIGSEGV`가 나지 않습니다. 대신 직후 호출된 다른 함수가 같은 스택 프레임을 재사용해 덮어쓰는 순간 데이터가 조용히 변조됩니다. 안쪽 중괄호 블록(`{ ... }`)의 지역 변수나 **블록 내부 복합 리터럴(`(cfg_t){ .port = 80 }`)** 포인터를 바깥 변수로 빼내는 것도 동일한 스코프 탈출 UB입니다.

여기에 외부 입력 크기를 그대로 받는 **가변 길이 배열(VLA, `uint8_t buf[pkt_len]`)**이 결합되면 치명적입니다. C11/C17에서 선택 지원 기능(`__STDC_NO_VLA__`)으로 격하된 VLA는 `malloc`과 달리 **할당 실패 반환값이 없습니다**. 공격자가 큰 길이를 주입하면 스택 포인터가 가드 페이지를 건너뛰며 타 메모리 영역을 침범하는 **스택 충돌(Stack Clash)**로 직결되므로, `-Wvla`로 금지하고 가변 길이는 상한 검증 후 `allocated` 수명으로 다루어야 합니다.

```c
#define _POSIX_C_SOURCE 200809L
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

// 스레드마다 독립 인스턴스를 갖는 TLS 에러 버퍼 (스레드 간 데이터 레이스 원천 차단)
static _Thread_local char g_tls_err[128];

const char *set_and_get_tls_err(const char *msg) {
    snprintf(g_tls_err, sizeof(g_tls_err), "%s", msg ? msg : "");
    return g_tls_err;
}

// 안전한 수명 주입 1: 지역 배열 반환(Stack-Use-After-Return) 대신 호출자 버퍼 + gmtime_r 사용
bool format_utc_iso(time_t raw, char *out, size_t out_sz) {
    if (!out || out_sz < 21) return false;
    struct tm snap;
    if (!gmtime_r(&raw, &snap)) return false;
    return strftime(out, out_sz, "%Y-%m-%dT%H:%M:%SZ", &snap) > 0;
}

// 안전한 수명 주입 2: strtok_r의 saveptr을 각 루프 스택에 분리해 중첩 파싱 완벽 격리
size_t count_query_kv(char *line) {
    if (!line) return 0;
    size_t count = 0;
    char *outer = NULL;
    for (char *pair = strtok_r(line, "&", &outer); pair; pair = strtok_r(NULL, "&", &outer)) {
        char *inner = NULL;
        char *k = strtok_r(pair, "=", &inner);
        char *v = strtok_r(NULL, "=", &inner);
        if (k && v) count++;
    }
    return count;
}
```

---

<a id="malloc-zero-calloc-overflow-realloc-atomicity"></a>
### `5.7` 표준 힙 API 방어 규율: `malloc(0)` 함정, `calloc` 오버플로 검증, `realloc` 임시 포인터 실패 원자성

함수 경계를 넘어 생존하거나 런타임 크기에 비례하는 객체는 `<stdlib.h>`의 힙 API로 다루되, C17 명세의 경계 조건을 방어 규율로 감싸야 합니다.

첫째, **`malloc(0)`의 구현 정의 동작과 `free(NULL)` 보장**입니다. C17(`7.22.3`)에서 `malloc(0)`은 `NULL` 또는 역참조 불가 비널 고유 포인터를 반환합니다. 이를 방치하면 빈 입력(`size == 0`)을 에러로 오판하거나 `p[0] = '\0'` 쓰기로 `0B` 청크 오버플로 UB를 일으키므로 진입부에서 `size == 0` 계약을 고정해야 합니다. 반면 **`free(NULL)`은 표준 보장 완전 무연산(No-op)**이므로 포인터를 `NULL`로 초기화해 두면 단일 `cleanup:` 라벨에서 분기 없이 일괄 해제할 수 있습니다.

둘째, **`calloc(nmemb, size)`과 `aligned_alloc(alignment, size)`의 규격**입니다. `malloc(n * sizeof(T))`은 곱셈이 `SIZE_MAX`를 넘을 때 작은 값으로 래핑되어 과소 할당(Under-allocation) 뒤 대규모 힙 오버플로를 유발합니다. `calloc(n, sizeof(T))`은 **곱셈 오버플로를 표준 차원에서 검사**해 `NULL`을 반환할 뿐 아니라, 대용량 할당 시 커널이 매핑한 제로 페이지를 활용해 불필요한 즉시 `memset` 페이지 폴트를 줄여 줍니다. 또한 캐시 라인·SIMD 정렬용 `aligned_alloc(align, size)`은 C17 표준상 `align`이 유효한 2의 거듭제곱이어야 하며 **`size`가 반드시 `align`의 정수 배수**여야 합니다(예: `aligned_alloc(64, 100)` 대신 `128`로 배수 올림 필수).

셋째, **`p = realloc(p, new_cap)` 안티패턴 차단**입니다. `realloc`은 확장에 실패해 `NULL`을 반환할 때 **기존 메모리 블록 `p`를 절대 해제하지 않고 그대로 유지**합니다. 따라서 원본 포인터 `p`에 반환값을 직접 덮어쓰면 실패 즉시 기존 블록 주소를 영구 상실해 메모리 누수가 발생합니다. 또한 확장 성공 시 블록이 새 주소로 이동하면 기존 버퍼 내부를 가리키던 포인터(Interior Pointer)들은 모두 Dangling Pointer가 되므로 위치는 반드시 정수 오프셋(`size_t`)으로 보관해야 하며, `realloc(p, 0)`은 C17 구현 정의 동작에서 **C23 명시적 Undefined Behavior로 격상**되었으므로 절대 `free` 대용으로 호출해서는 안 됩니다.

아래 코드는 오버플로 가드, 최소 `1B` 널 종료 보장, 임시 포인터(`new_data`)를 통한 **실패 원자적 2배 확장(`safe_buf_reserve`)**을 결합한 표준 동적 버퍼입니다.

```c
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    uint8_t *data;
    size_t len;
    size_t cap;
} safe_buf_t;

static inline bool safe_add_sz(size_t a, size_t b, size_t *out) {
    if (SIZE_MAX - a < b) return false;
    *out = a + b;
    return true;
}

static inline bool safe_mul_sz(size_t a, size_t b, size_t *out) {
    if (a != 0 && SIZE_MAX / a < b) return false;
    *out = a * b;
    return true;
}

void *safe_aligned_alloc(size_t align, size_t size) {
    if (align == 0 || (align & (align - 1)) != 0) return NULL;
    if (size == 0) size = align;
    size_t rem = size % align;
    size_t padded = size;
    if (rem != 0 && !safe_add_sz(size, align - rem, &padded)) return NULL;
    return aligned_alloc(align, padded);
}

bool safe_buf_init(safe_buf_t *buf, size_t initial_cap) {
    if (!buf) return false;
    size_t alloc_sz = 0;
    if (!safe_add_sz(initial_cap, 1, &alloc_sz)) return false; // 최소 1B 확보로 malloc(0) 차단
    uint8_t *mem = (uint8_t *)malloc(alloc_sz);
    if (!mem) {
        *buf = (safe_buf_t){NULL, 0, 0};
        return false;
    }
    mem[0] = '\0';
    *buf = (safe_buf_t){mem, 0, initial_cap};
    return true;
}

void safe_buf_free(safe_buf_t *buf) {
    if (!buf) return;
    free(buf->data); // NULL이어도 안전 무연산
    *buf = (safe_buf_t){NULL, 0, 0};
}

bool safe_buf_reserve(safe_buf_t *buf, size_t needed_cap) {
    if (!buf) return false;
    if (buf->cap >= needed_cap) return true;

    size_t new_cap = (buf->cap == 0) ? 16 : buf->cap;
    while (new_cap < needed_cap) {
        size_t next = 0;
        if (!safe_mul_sz(new_cap, 2, &next)) {
            new_cap = needed_cap;
            break;
        }
        new_cap = next;
    }
    if (new_cap < needed_cap) new_cap = needed_cap;

    size_t alloc_sz = 0;
    if (!safe_add_sz(new_cap, 1, &alloc_sz)) return false;

    // 실패 원자성 핵심: 임시 포인터로 검증 후 교체해 OOM 시 기존 buf->data 유실 방지
    uint8_t *new_data = (uint8_t *)realloc(buf->data, alloc_sz);
    if (!new_data) return false;

    buf->data = new_data;
    buf->cap = new_cap;
    buf->data[buf->len] = '\0';
    return true;
}

bool safe_buf_append(safe_buf_t *buf, const void *src, size_t len) {
    if (!buf) return false;
    if (len == 0) return true; // memcpy(dst, NULL, 0) UB 회피
    if (!src) return false;

    size_t new_len = 0;
    if (!safe_add_sz(buf->len, len, &new_len)) return false;
    if (new_len > buf->cap && !safe_buf_reserve(buf, new_len)) return false;

    memcpy(buf->data + buf->len, src, len);
    buf->len = new_len;
    buf->data[buf->len] = '\0';
    return true;
}
```

---

<a id="heap-allocator-chunks-bins-fragmentation"></a>
### `6.1` 유저 공간 할당자(`ptmalloc2`/`jemalloc` 계열) 청크 헤더·Free List(`bins`) 구조와 힙 단편화

`malloc(16)`을 부를 때마다 커널 시스템 콜(`brk`/`mmap`)을 호출하면 유저↔커널 모드 전환 비용이 배보다 배꼽이 커지고 페이지(`4KB`) 단위 내부 단편화가 극심해집니다([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#demand-paging-swap-and-overcommit) `2.4절·3.6절` 참조). 따라서 유저 공간 할당자(`ptmalloc2`, `jemalloc`, `mimalloc`)가 커널에서 큰 메모리 덩어리를 도매로 받아 잘라 쓰고 반납된 청크를 캐싱합니다.

여기서 핵심 질문은 **"왜 `free(p)`에는 크기 인자가 없는데도 할당자가 정확한 크기를 알고 앞뒤 빈 공간을 합치는가?"**입니다. glibc `ptmalloc2`는 반환 포인터 `p` 바로 앞에 **인라인 바운더리 태그(Boundary Tag) 헤더**를 둡니다.

```text
[ 할당 중 청크 (Allocated) ]                 [ 해제된 청크 (Freed) ]
+---------------------------------+         +---------------------------------+
| prev_size (직전 청크가 Free일 때)|         | prev_size                       |
+---------------------------------+         +---------------------------------+
| size (16B 배수)     | N | M | P |         | size (16B 배수)     | N | M | P |
+---------------------------------+ <-- p   +---------------------------------+
| 사용자 데이터 (User Payload)     |         | fd (다음 빈 청크 / tcache next) |
| (다음 청크 prev_size 공간 공유)  |         +---------------------------------+
+---------------------------------+         | bk (이전 빈 청크 / tcache key)  |
                                            +---------------------------------+
                                            | 다음 물리 청크의 prev_size 기록  |
                                            +---------------------------------+
```

모든 청크 크기가 `8B`/`16B` 정렬 배수이므로 `size` 필드의 **하위 3비트는 항상 `0`**이며, 이를 상태 비트로 활용합니다.
- **`P` (`PREV_INUSE`, `0x1`):** 직전 물리 청크가 사용 중이면 `1`, 비어 있으면 `0`입니다. `free(p)` 시 현재 헤더의 `P == 0`이면 바로 앞 `prev_size`만큼 주소를 빼서 직전 빈 청크로 점프하고, 현재 `size`만큼 더해 다음 물리 청크 헤더까지 확인하여 **전체 힙 탐색 없이 `O(1)` 시간에 인접 빈 청크를 병합(Coalescing)**합니다.
- **`M` (`IS_MMAPPED`, `0x2`):** 임계치(기본 동적 `128KB` 이상)를 넘는 대용량 요청은 힙 중간 단편화를 막기 위해 독립 `mmap`으로 할당하며, `free` 시 bin에 넣지 않고 즉시 `munmap`으로 OS에 반납합니다.
- **`N` (`NON_MAIN_ARENA`, `0x4`):** 멀티스레드 워커용 보조 Arena 소속 청크임을 표시합니다.

반납된 중소형 청크는 재할당 속도를 위해 계층형 **Free List(`bins`)**를 거칩니다. 스레드마다 크기별로 최대 7개씩 보유해 **락 없이 `O(1)`**에 꺼내 쓰는 **`tcache`**가 최전선에 서고, 그 뒤를 병합을 미룬 소형 LIFO **`fastbins`**, 병합 직후 완충지인 **`unsorted bin`**, 정확 일치 고정 크기 **`smallbins`**와 범위 정렬 **`largebins`**가 받칩니다.

그러나 장기 구동 멀티스레드 서버에서 `ptmalloc2`는 종종 **외부 단편화(External Fragmentation / RSS 고착)** 문제를 겪습니다. 락 경합을 줄이려고 스레드별 Arena를 늘리면 Arena 간 빈 청크가 공유되지 않는 데다, 힙 꼭대기(**Top Chunk**) 바로 아래에 단 1개의 작은 장수 객체(예: 영구 설정·세션)만 살아남아도 그 아래 수백 MB의 빈 공간이 OS로 반환(`brk` 축소)되지 못하기 때문입니다. 반면 **`jemalloc`**과 **`mimalloc`**은 세밀한 크기 등급(`16B, 32B, 48B ...`)별 전용 페이지 **Slab/Extent** 구조에 스레드 캐시와 주기적 `madvise(MADV_DONTNEED / MADV_FREE)` 페이지 퍼징을 결합해, Top Chunk 위치와 무관하게 비워진 중간 페이지의 물리 프레임을 커널에 즉시 돌려줍니다.

```c
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define CHUNK_PREV_INUSE     ((size_t)0x1)
#define CHUNK_IS_MMAPPED     ((size_t)0x2)
#define CHUNK_NON_MAIN_ARENA ((size_t)0x4)
#define CHUNK_FLAGS          (CHUNK_PREV_INUSE | CHUNK_IS_MMAPPED | CHUNK_NON_MAIN_ARENA)

typedef struct {
    size_t prev_size;
    size_t size_and_flags;
} boundary_tag_t;

static inline boundary_tag_t *ptr_to_tag(void *p) {
    return (boundary_tag_t *)((uint8_t *)p - sizeof(boundary_tag_t));
}

static inline size_t tag_chunk_size(const boundary_tag_t *t) {
    return t->size_and_flags & ~CHUNK_FLAGS;
}

// 크기 인자 없이도 인라인 헤더와 prev_size만으로 앞뒤 물리 청크를 O(1)에 계산하는 원리
static inline boundary_tag_t *tag_next_phys(boundary_tag_t *t) {
    return (boundary_tag_t *)((uint8_t *)t + tag_chunk_size(t));
}

static inline boundary_tag_t *tag_prev_phys(boundary_tag_t *t) {
    return (boundary_tag_t *)((uint8_t *)t - t->prev_size); // PREV_INUSE == 0 일 때 유효
}
```

---

<a id="uaf-double-free-asan-shadow-memory"></a>
### `6.5` 시간적 메모리 오염 해부: Use-After-Free·Double-Free 청크 오염, ASan/UBSan Shadow Memory 원리, N번째 할당 실패 주입 테스트

`6.1`절의 해제 청크 레이아웃은 왜 **Use-After-Free(UAF)**와 **Double-Free**가 단순 크래시가 아니라 **임의 주소 쓰기(Arbitrary Write) 및 원격 코드 실행(RCE)** 취약점이 되는지 즉시 설명해 줍니다. 할당자는 청크가 `free`되는 순간 **사용자 데이터 영역의 첫 `8~16B` 자리를 그대로 덮어써서 Free List 연결 포인터(`tcache next` 또는 `fd`/`bk`)를 기록**하기 때문입니다.
- **UAF Write (Free List Poisoning):** 해제된 청크 `p`에 남은 별칭 포인터로 첫 필드를 덮어쓰면 Free List의 `next` 포인터가 공격자 지정 주소 `target`으로 위조됩니다 (`p -> target`). 이어 같은 크기 등급 `malloc`이 두 번 호출되면 두 번째 `malloc`은 위조된 `target`(함수 포인터 테이블, 권한 구조체 등)을 정상 새 버퍼인 것처럼 반환하여 임의 주소 덮어쓰기가 달성됩니다.
- **Double-Free (`A -> B -> A` 순환 리스트):** 동일 청크 `A`가 중복 해제되어 Free List가 순환 고리를 이루면(최신 glibc의 `tcache key` 및 Safe-Linking 우회 시나리오 또는 커스텀 할당자 환경), 서로 다른 두 번의 `malloc`이 **동일한 살아 있는 주소 `A`를 두 객체에게 중복 반환**해 한쪽 버퍼 입력이 다른 객체의 함수 포인터를 직접 오염시킵니다.

흔히 쓰는 `free(p); p = NULL;` 관용구는 변수 `p`를 통한 Double-Free와 직접 역참조는 확실히 막아주지만, 해제 전에 다른 컬렉션이나 콜백 인자로 복사된 **별칭 포인터(Aliased Pointer)**의 UAF까지는 막지 못합니다. 따라서 단일 소유권 규율과 함께 컴파일러 계측 도구인 **AddressSanitizer(ASan, `-fsanitize=address`)** 및 **UBSan(`-fsanitize=undefined`)**을 CI/퍼징 필수 게이트로 결합해야 합니다.

ASan이 약 `2배` 내외의 오버헤드로 `1B` 오프셋 침범과 UAF를 결정론적으로 잡아내는 핵심은 3가지입니다.
1. **Shadow Memory (`8:1` 매핑):** 가상 메모리의 정렬된 **`8B`마다 `1B`의 Shadow Byte**(`(Mem >> 3) + Offset`)를 대응시켜 `8B` 전체 접근 가능(`0x00`), 부분 접근(`1~7`), 접근 금지 독성 상태(`0xfa`: Heap Redzone, `0xfd`: Freed Heap, `0xf8`: Stack Use-After-Scope)를 기록하고 모든 로드·스토어 직전에 검사합니다.
2. **청크 양옆 Redzone:** 할당 블록 앞뒤에 독성 `0xfa` 패딩을 배치해 인접 오버플로·언더플로를 즉시 포착합니다.
3. **Quarantine(격리 큐):** `free`된 청크를 Shadow `0xfd`로 마킹한 뒤 즉시 Free List로 재할당하지 않고 **FIFO 격리 큐**에 일정 용량 동안 가두어 두어, 빠른 재할당 때문에 UAF가 우연히 가려지는 현상을 차단합니다.

마지막으로, 평시 테스트에서는 `malloc`이 실패하지 않아 `goto cleanup;` 에러 복구 코드의 누수·UAF가 운영 한계 시점에만 터집니다. 할당 래퍼에 **'N번째 호출 실패 주입기(Fault Injector)'**를 심어 `1번째, 2번째, ..., K번째` 할당 실패 경로를 전수 순회하면 모든 부분 실패 복구 경로의 무결성을 결정론적으로 증명할 수 있습니다.

```c
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    size_t calls;
    size_t fail_at;     // N(>0)번째 fi_malloc 호출에서 결정론적으로 NULL 반환
    size_t live_blocks; // 미해제 활성 블록 카운터
} fault_injector_t;

static fault_injector_t g_fi = {0, 0, 0};

void *fi_malloc(size_t sz) {
    if (++g_fi.calls == g_fi.fail_at) return NULL;
    void *p = malloc(sz == 0 ? 1 : sz);
    if (p) g_fi.live_blocks++;
    return p;
}

void fi_free(void *p) {
    if (!p) return;
    assert(g_fi.live_blocks > 0);
    g_fi.live_blocks--;
    free(p);
}

typedef struct {
    char *name;
    uint8_t *rx_buf;
    uint32_t *offsets;
} parser_ctx_t;

void parser_ctx_destroy(parser_ctx_t *ctx) {
    if (!ctx) return;
    fi_free(ctx->offsets);
    fi_free(ctx->rx_buf);
    fi_free(ctx->name);
    fi_free(ctx);
}

parser_ctx_t *parser_ctx_create(const char *name, size_t rx_cap, size_t max_tok) {
    if (!name || rx_cap == 0 || max_tok == 0 || SIZE_MAX / sizeof(uint32_t) < max_tok) return NULL;
    parser_ctx_t *ctx = (parser_ctx_t *)fi_malloc(sizeof(*ctx));
    if (!ctx) return NULL;
    *ctx = (parser_ctx_t){NULL, NULL, NULL}; // 단일 cleanup 경로의 전제 조건

    size_t nlen = strlen(name) + 1;
    if (!(ctx->name = (char *)fi_malloc(nlen))) goto cleanup;
    memcpy(ctx->name, name, nlen);
    if (!(ctx->rx_buf = (uint8_t *)fi_malloc(rx_cap))) goto cleanup;
    if (!(ctx->offsets = (uint32_t *)fi_malloc(max_tok * sizeof(uint32_t)))) goto cleanup;
    return ctx;

cleanup:
    parser_ctx_destroy(ctx);
    return NULL;
}

// 1..4번째 부분 할당 실패 시 누수 0건, 5번째(실패 없음)에서 정상 생성·소멸 검증
bool test_all_oom_branches(void) {
    for (size_t nth = 1; nth <= 8; nth++) {
        g_fi = (fault_injector_t){0, nth, 0};
        parser_ctx_t *c = parser_ctx_create("worker", 1024, 32);
        if (c) {
            parser_ctx_destroy(c);
            return (g_fi.live_blocks == 0) && (nth == 5);
        }
        if (g_fi.live_blocks != 0) return false;
    }
    return false;
}
```

---

<a id="arena-bump-and-fixed-pool-allocators"></a>
### `6.8` 수명 묶음(Lifetime Grouping) 아키텍처: Arena(Bump) 할당자와 고정 슬롯 Pool 할당자 직접 구현

HTTP 요청 파싱, SQL/컴파일러 AST 생성, 프레임 연산처럼 **"수천 개의 작은 객체가 함께 태어나 작업 종료 시 동시에 죽는"** 워크로드에서 개별 `malloc`/`free`를 수천 번 호출하면 ① 청크 헤더·동기화 오버헤드 누적, ② 노드가 힙 전역에 흩어져 트리 순회 시 L1/L2 캐시 미스 폭증, ③ 에러 경로 부분 해제 누락 및 UAF 노출 면적 확대라는 삼중고를 겪습니다. 실무 C 엔진(Nginx `ngx_pool_t`, PostgreSQL `MemoryContext`)은 객체들을 **수명 묶음(Lifetime Grouping)** 단위로 관리하는 두 가지 커스텀 할당자로 이를 해결합니다.

| 구분 | 범용 힙 (`malloc` / `jemalloc`) | Arena (Bump / Region) 할당자 | 고정 슬롯 Pool 할당자 |
| :--- | :--- | :--- | :--- |
| **목표 수명 패턴** | 크기·수명이 불규칙한 독립 객체 | **함께 생성되어 작업 끝에 일괄 소멸**하는 가변 크기 객체 (요청, AST) | **크기는 같으나 생성·소멸 시점이 제각각**인 객체 (세션, 타이머 노드) |
| **할당 / 해제 복잡도** | 크기 등급 탐색 + 캐시/락 관리 | 포인터 전진 **`O(1)`** / 개별 해제 없음, 일괄 리셋 **`O(1)`** | 헤드 팝 **`O(1)`** / 헤드 푸시 **`O(1)`** |
| **메모리·캐시 효율** | 헤더 오버헤드, 외부 단편화 가능 | 헤더 `0B`, 연속 배치로 **최상의 캐시 공간 지역성** | 빈 슬롯 내부에 포인터 내장(오버헤드 `0B`), **외부 단편화 `0%`** |

1. **Arena(Bump) 할당자:** 거대 연속 버퍼에서 현재 오프셋만 앞으로 전진시켜 할당하고, 작업 종료 시 `arena_reset` 한 줄(`offset = 0`)로 수천 개 객체를 `O(1)`에 회수합니다. 핵심 방어선은 `uintptr_t`와 `align - 1` 비트마스크로 자연 정렬(`_Alignof`)을 맞출 때, `offset + padding + size` 덧셈 래핑이 일어나지 않도록 **남은 용량(`cap - offset`)에서 뺄셈으로 오버플로를 차단**하는 것입니다.
2. **고정 슬롯 Free-List Pool 할당자:** 연결 세션처럼 생성·소멸 주기가 제각각이면 개별 반납이 안 되는 Arena를 쓸 수 없습니다. 이때 슬롯 크기를 `max(elem_size, sizeof(void *))`의 정렬 배수로 잡은 뒤 **비어 있는 슬롯 자신의 첫 바이트에 다음 빈 슬롯 포인터(`next`)를 겹쳐 저장(Embedded Free List)**하면, 추가 메타데이터 `0B`로 외부 단편화 `0%`와 `O(1)` 할당·해제를 동시에 달성합니다.

```c
#include <stdalign.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

// --- 1. Arena (Bump) Allocator ---
typedef struct {
    uint8_t *buf;
    size_t cap;
    size_t offset;
} arena_t;

bool arena_init(arena_t *a, size_t cap) {
    if (!a || cap == 0) return false;
    a->buf = (uint8_t *)malloc(cap);
    a->cap = a->buf ? cap : 0;
    a->offset = 0;
    return a->buf != NULL;
}

void *arena_alloc_aligned(arena_t *a, size_t size, size_t align) {
    if (!a || !a->buf || align == 0 || (align & (align - 1)) != 0) return NULL;
    if (size == 0) size = 1;

    uintptr_t cur = (uintptr_t)(a->buf + a->offset);
    uintptr_t mask = (uintptr_t)(align - 1);
    if (UINTPTR_MAX - cur < mask) return NULL;

    size_t pad = (size_t)(((cur + mask) & ~mask) - cur);
    if (pad > a->cap - a->offset) return NULL; // 뺄셈 비교로 포인터 래핑 원천 차단
    size_t aligned_off = a->offset + pad;
    if (size > a->cap - aligned_off) return NULL;

    void *p = a->buf + aligned_off;
    a->offset = aligned_off + size;
    return p;
}

#define ARENA_PUSH(a, T) ((T *)arena_alloc_aligned((a), sizeof(T), _Alignof(T)))

void arena_reset(arena_t *a, bool poison) {
    if (!a || !a->buf) return;
    if (poison && a->offset > 0) memset(a->buf, 0xDD, a->offset); // 잔존 포인터 역참조 폭로
    a->offset = 0;
}

void arena_destroy(arena_t *a) {
    if (!a) return;
    free(a->buf);
    *a = (arena_t){NULL, 0, 0};
}

// --- 2. Fixed-Size Pool Allocator (Embedded Free-List, 0B Overhead) ---
typedef struct pool_node {
    struct pool_node *next;
} pool_node_t;

typedef struct {
    uint8_t *storage;
    pool_node_t *free_head;
    size_t slot_sz;
    size_t count;
} pool_t;

bool pool_init(pool_t *p, size_t elem_sz, size_t elem_align, size_t count) {
    if (!p || count == 0 || elem_align == 0 || (elem_align & (elem_align - 1)) != 0) return false;
    size_t align = elem_align < _Alignof(pool_node_t) ? _Alignof(pool_node_t) : elem_align;
    size_t base_sz = elem_sz < sizeof(pool_node_t) ? sizeof(pool_node_t) : elem_sz;
    size_t rem = base_sz % align;
    if (rem != 0 && SIZE_MAX - base_sz < align - rem) return false;
    size_t slot_sz = rem == 0 ? base_sz : base_sz + (align - rem);
    if (SIZE_MAX / slot_sz < count) return false;

    uint8_t *mem = (uint8_t *)aligned_alloc(align, slot_sz * count);
    if (!mem) return false;

    *p = (pool_t){mem, NULL, slot_sz, count};
    for (size_t i = count; i > 0; i--) {
        pool_node_t *n = (pool_node_t *)(mem + (i - 1) * slot_sz);
        n->next = p->free_head;
        p->free_head = n;
    }
    return true;
}

void *pool_alloc(pool_t *p) {
    if (!p || !p->free_head) return NULL;
    pool_node_t *n = p->free_head;
    p->free_head = n->next;
    return n;
}

bool pool_free(pool_t *p, void *ptr) {
    if (!p || !p->storage || !ptr) return false;
    uintptr_t base = (uintptr_t)p->storage;
    uintptr_t addr = (uintptr_t)ptr;
    if (addr < base || addr >= base + p->slot_sz * p->count) return false;
    if ((addr - base) % p->slot_sz != 0) return false; // 슬롯 경계 정렬 무결성 검증

    pool_node_t *n = (pool_node_t *)ptr;
    n->next = p->free_head;
    p->free_head = n;
    return true;
}

void pool_destroy(pool_t *p) {
    if (!p) return;
    free(p->storage);
    *p = (pool_t){NULL, NULL, 0, 0};
}
```

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **4대 저장 기간과 스택 탈출** | `static`/`_Thread_local`만 영초기화 보장, `automatic`은 블록 종료 즉시 수명 소멸 | `strtok`/`localtime` 내부 `static` 버퍼 멀티스레드 오염, 지역 포인터 반환 후 프레임 덮어쓰기 변조, 외부 입력 VLA 스택 충돌 | `strtok_r`/`localtime_r` 호출자 버퍼 주입 또는 `_Thread_local` 격리, `-Wvla` 차단 및 힙 전환 |
| **표준 힙 API 방어 규율** | `malloc(0)`은 구현 정의(`NULL` 또는 역참조 불가 포인터), `realloc` 실패 시 기존 블록 미해제 보존 | `p = realloc(p, sz)` 직접 대입으로 OOM 시 원본 주소 영구 누수, `malloc(n * sz)` 곱셈 래핑 과소 할당 | `void *tmp = realloc(...)` 임시 포인터 실패 원자성 보장, `calloc`/오버플로 가드 및 `free(NULL)` 단일 정리 라벨 사용 |
| **유저 공간 할당자와 단편화** | 인라인 청크 헤더 하위 3비트(`N\|M\|P`)와 `prev_size`로 `O(1)` 병합, `tcache` → `bins` 계층 캐싱 | `ptmalloc2` Top Chunk 아래 작은 장수 객체 1개가 거대 빈 영역의 OS 반환을 막는 RSS 고착 현상 | 장기 구동 멀티스레드 서버는 크기 등급 Slab·`madvise` 퍼징 기반 `jemalloc`/`mimalloc` 채택 |
| **UAF·Double-Free와 ASan** | 해제 청크의 사용자 데이터 첫 바이트에 Free List 포인터 기록, ASan은 `8:1` Shadow + Redzone + Quarantine 운용 | UAF 쓰기나 Double-Free 순환 리스트로 Free List가 위조되어 이후 `malloc`이 공격자 지정 주소를 반환(RCE) | 단일 소유권 계층화, CI에서 `-fsanitize=address,undefined` 상시 가동, N번째 할당 실패 주입기로 복구 경로 전수 검증 |
| **Arena·Pool 수명 묶음** | Arena는 정렬 올림 포인터 전진 후 일괄 리셋, Pool은 빈 슬롯 내부에 다음 빈 슬롯 포인터 내장(`0B` 오버헤드) | 요청당 수천 회 개별 `malloc`/`free`로 캐시 미스 폭증 및 중간 에러 경로 누수·UAF 발생 | 동시 소멸 워크로드(파서·요청)는 Arena, 동일 크기 개별 생성·소멸(세션·타이머)은 고정 슬롯 Pool 적용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `free(p)`에는 할당 크기를 인자로 넘기지 않는데 할당자는 어떻게 정확한 크기를 알고 앞뒤 빈 메모리와 합치나요?**
>   **A.** 반환 포인터 바로 앞 인라인 청크 헤더에 정렬로 남는 하위 3비트를 제외한 청크 크기와 `PREV_INUSE` 비트가 기록되어 있어, 포인터 산술 한 번으로 자신의 크기와 직전 빈 청크의 `prev_size`를 읽어 `O(1)`에 병합합니다.
> * **Q. `free(p); p = NULL;`만 철저히 지키면 Use-After-Free를 완전히 막을 수 있나요?**
>   **A.** 해당 소유 변수를 통한 Double-Free와 직접 역참조는 막아주지만, 해제 전에 다른 자료구조나 콜백 인자로 복사된 별칭(Aliased) 포인터는 여전히 옛 주소를 들고 있으므로 단일 소유권 설계나 Arena 수명 묶음이 함께 필요합니다.
> * **Q. 왜 Use-After-Free가 단순 `SIGSEGV` 크래시에 그치지 않고 임의 메모리 쓰기 보안 취약점이 되나요?**
>   **A.** 할당자가 해제된 청크의 사용자 페이로드 첫 바이트들에 Free List의 다음 청크 포인터(`next`/`fd`)를 저장하므로, UAF 쓰기로 이를 덮어쓰면 이후 `malloc`이 공격자가 지정한 임의 주소를 정상 버퍼인 것처럼 반환하기 때문입니다.
> * **Q. 장기 구동 서버에서 메모리 누수가 없는데도 프로세스 RSS가 줄지 않을 때 왜 Arena나 `jemalloc`이 해결책이 되나요?**
>   **A.** `ptmalloc2`에서는 단명 객체 사이에 낀 소수의 장수 객체가 힙 경계 축소를 막는 외부 단편화를 일으키지만, 단명 요청 데이터를 Arena로 격리해 일괄 리셋하거나 크기 등급별 페이지 퍼징(`madvise`)을 수행하는 `jemalloc`을 쓰면 물리 페이지 회수가 장수 객체에 가로막히지 않기 때문입니다.

---

# Part 3. 빌드·링킹·ABI 경계와 실전 POSIX 시스템 프로그래밍

## 구획 5. 번역 단위, 전처리기 규율, 심볼·링킹과 ELF/ABI 경계 (`7.2 → 8.5`)

---

<a id="c-compilation-pipeline-and-translation-units"></a>
### `7.2` [Bridge 4] 전처리 → 컴파일 → 어셈블 → 링킹 4단계 파이프라인과 번역 단위(Translation Unit) 격리

> **선행 기저:** 프로세스 가상 메모리 세그먼트 배치와 Stack Canary·NX·ASLR/PIE 커널·보안 방어 일반론은 [`05-security-and-sandboxing.md`](../cs/systems/05-security-and-sandboxing.md#memory-corruption-canary-nx-aslr)(`0.0절`)에서 다루었으므로 재서술하지 않고, 구획 5에서는 C 번역 단위와 심볼·링킹·ABI 경계에 집중합니다.

Part 2까지는 단일 소스 시야 안에서 포인터와 구조체 레이아웃을 추적했습니다. 그러나 실무 C 시스템은 수십~수백 개의 `.c`와 `.h` 파일로 나뉘어 빌드됩니다. JS(ESM)나 Python과 달리 **C에는 런타임 모듈 로더가 존재하지 않습니다.**

`clang main.c metrics.c -o app` 명령은 내부적으로 **전처리(Preprocessing) → 컴파일(Compilation) → 어셈블(Assembly) → 링킹(Linking)** 4단계를 순차 실행합니다. 핵심은 앞의 3단계가 **각 `.c` 파일마다 완전히 격리되어 독립 수행**된다는 점입니다. 전처리기가 `.c` 파일 하나에 `#include`된 헤더들을 텍스트 그대로 복사·삽입하고 매크로를 치환해 만든 단일 결과물을 **번역 단위(Translation Unit, TU)**라 부릅니다. 컴파일러는 오직 현재 번역 단위 하나만 검사할 뿐 다른 `.c` 파일의 내용은 전혀 알지 못하며, 마지막에 링커가 심볼 이름만으로 목적 파일(`.o`)들을 봉합합니다.

| 단계 및 옵션 | 입출력 산출물 | 핵심 수행 작업 | 검출되는 주요 오류 |
| :--- | :--- | :--- | :--- |
| **1. 전처리 (`-E`)** | `.c` + `.h` → `.i` | `#include` 텍스트 삽입, `#define` 치환, 조건부 컴파일 분기를 처리합니다. | 헤더 경로 누락, 닫히지 않은 `#ifndef` 오류가 발생합니다. |
| **2. 컴파일 (`-S`)** | `.i` → `.s` | 단일 TU 기준 구문·타입 검사 및 최적화 후 어셈블리 코드를 생성합니다. | 구문 에러, 단일 TU 내 타입 불일치 에러가 발생합니다. |
| **3. 어셈블 (`-c`)** | `.s` → `.o` | 기계어로 번역해 섹션(`.text`·`.data`·`.bss`), 심볼 테이블(`.symtab`), 재배치 정보를 기록합니다. | 잘못된 인라인 어셈블리 명령어 오류가 발생합니다. |
| **4. 링킹 (`ld`/`lld`)** | 복수 `.o` + 라이브러리 → 실행 파일 | 동종 섹션을 병합하고 미해결 심볼 참조(`U`)를 정의 심볼 주소로 패치합니다. | 미정의 심볼(`undefined reference`), 중복 심볼(`duplicate symbol`) 에러가 발생합니다. |

이 번역 단위 격리에서 두 가지 고전적인 장애가 발생합니다.

첫째, 헤더에서 **선언(Declaration)**과 **정의(Definition)**를 혼동해 터지는 **`duplicate symbol` 링커 에러**입니다. 선언(`extern uint64_t g_count;`, 함수 원형)은 저장 공간을 만들지 않고 외부 심볼의 타입만 알리지만, 정의(`uint64_t g_count = 0;`, 함수 본문)는 실제 섹션 공간과 전역 심볼을 발행합니다. 입문자들은 **`#ifndef` 헤더 가드가 중복 정의도 막아준다고 오해**하지만, 헤더 가드는 **단일 번역 단위(`.c` 하나)** 안에서 같은 헤더가 두 번 복사되는 것만 막을 뿐입니다. `main.c`와 `metrics.c`는 별개의 번역 단위이므로 정의가 적힌 헤더를 각각 포함하면 `main.o`와 `metrics.o` 양쪽에 전역 심볼이 생성되어 링킹이 실패합니다(GCC 10·최신 Clang부터는 `-fno-common`이 기본값이라 초기화 없는 전역 변수도 중복 정의 에러로 차단됩니다).

둘째, **C에는 이름 맹글링(Name Mangling)이 없기 때문에 벌어지는 침묵의 ABI 오염**입니다. C++와 달리 C 목적 파일에는 매개변수·반환 타입 정보가 빠진 순수 함수 이름(`metrics_record`)만 기록됩니다. 만약 두 번역 단위가 단일 헤더를 공유하지 않고 호출 측 `.c`에 잘못된 `extern` 시그니처를 수동 기입하거나, 파일마다 다른 `-D` 매크로 플래그로 구조체 레이아웃이 달라진 채 컴파일되면 **컴파일러와 링커 모두 경고 0건으로 통과**시키고 런타임에 엉뚱한 레지스터와 오프셋을 읽어 메모리를 파괴합니다.

```c
/* === [정석 규율] 정규 헤더(metrics.h)에 선언만 두고, 정의 측(.c)도 자기 헤더를 포함 === */
#ifndef METRICS_H
#define METRICS_H

#include <stdint.h>

extern uint64_t g_total_requests; /* 선언: 메모리 미할당 */

typedef struct MetricsSnapshot {
    uint64_t total_requests;
    double   error_rate;
} MetricsSnapshot;

void metrics_record(uint32_t status_code);
MetricsSnapshot metrics_capture(void); /* 인자 없음은 반드시 (void)로 명시합니다. */

#endif /* METRICS_H */

/* === metrics.c: 자기 헤더를 최상단에 #include 해야 시그니처 불일치를 컴파일러가 잡아냅니다. === */
uint64_t g_total_requests = 0; /* 단 하나의 .c에서만 정의합니다. */

void metrics_record(uint32_t status_code) {
    g_total_requests += 1U;
    (void)status_code;
}

MetricsSnapshot metrics_capture(void) {
    MetricsSnapshot snap = { .total_requests = g_total_requests, .error_rate = 0.0 };
    return snap;
}
```

```c
/* === [장애 시나리오] caller_bad.c: 공통 헤더 없이 잘못된 수동 extern 선언을 적은 다른 TU === */
#include <stdint.h>

/* 실제 정의는 void(uint32_t)이나 double 인자·int 반환으로 오기입해도 심볼명이 같아 링킹까지 통과합니다! */
extern int metrics_record(double latency_ms);

int run_broken_caller(void) {
    /* 호출자는 XMM0에 실수를 싣지만 피호출자는 초기화 안 된 RDI 정수를 읽는 레지스터 오염이 터집니다. */
    return metrics_record(12.5);
}
```

```sh
# 전처리 결과(.i)와 목적 파일 심볼 테이블(T: 코드 정의, D: 데이터 정의, U: 미해결 참조) 검증
clang -std=c17 -E metrics.c -o metrics.i
clang -std=c17 -Wall -Wextra -Wstrict-prototypes -c metrics.c -o metrics.o
nm -g metrics.o
```

따라서 외부 심볼 선언은 반드시 **단 하나의 헤더**에만 작성하고, `.c` 내부의 수동 `extern` 선언을 금지하며(`-Wmissing-declarations -Wstrict-prototypes`), 구현 `.c` 파일이 자기 `.h`를 첫 줄에 포함하도록 강제해야 합니다.

---

<a id="preprocessor-hygiene-generic-static-assert"></a>
### `7.5` 전처리기 방어 규율: 다중 평가 매크로 함정, `do { ... } while (0)`, `_Generic` 타입 분기와 `_Static_assert`

전처리기(`cpp`)는 C의 연산자 우선순위, 스코프, 타입을 전혀 모르는 **순수 토큰 치환기**입니다. 구문 분석 이전에 텍스트를 기계적으로 이어 붙이므로 함수형 매크로를 방어 규율 없이 쓰면 치명적인 버그가 발생합니다.

**매크로 텍스트 치환의 3대 함정과 방어 원칙**은 다음과 같습니다.

1. **괄호 누락 연산자 우선순위 붕괴:** `#define MUL(a, b) a * b`에 `MUL(1 + 2, 3 + 4)`를 넘기면 `1 + 2 * 3 + 4 = 11`이 되고, 바깥 괄호가 없는 `#define DBL(x) (x) + (x)`는 `10 * DBL(3)`에서 `23`이 됩니다. 수식 매크로는 **개별 인자 `(a)`와 전체 식 `((a) * (b))`를 모두 괄호로 감싸야** 합니다.
2. **인자 다중 평가(Multiple Evaluation) 부수효과:** 괄호를 완벽히 친 `#define MAX(a, b) (((a) > (b)) ? (a) : (b))`라도 `MAX(i++, read_fd())`를 전달하면 비교와 반환에서 인자가 두 번 실행되어 `i`가 `2` 증가하거나 I/O가 중복 호출됩니다. **타입이 고정된 연산은 인자를 정확히 1회만 평가하는 `static inline` 함수로 대체하는 것이 원칙**입니다.
3. **다중 문장 매크로의 매달린 `else` 에러와 `do { ... } while (0)`:** `#define FAIL(p) { log_err(); *(p) = -1; }`를 중괄호 없는 분기문 `if (bad) FAIL(&rc); else rc = 0;`에 쓰면 `{ ... }; else`로 치환되면서 세미콜론(빈 문장)이 `if`를 조기 종료시켜 `else` 구문 에러가 터집니다. 본문을 **`do { ... } while (0)`**로 감싸면 호출자의 세미콜론을 `while (0);`가 흡수해 어디서든 완벽한 단일 문장으로 작동하며, 상수 `0` 조건이므로 추가 분기 명령어도 생성되지 않습니다.

전처리기가 진가를 발휘하는 현대 C11/C17 영역은 `__FILE__`·`__LINE__` 캡처와 **`_Generic` 타입 선택식**, **`_Static_assert` 정적 검증**입니다.

* **`_Generic` 타입 안전 디스패치:** `_Generic((제어식), 타입1: 함수1, 타입2: 함수2)`는 **런타임에 제어식을 평가(실행)하지 않고 컴파일 타임 정적 타입만 판별**해 대응하는 `static inline` 함수로 연결합니다. `void *`로 타입을 지우지 않고도 오버로딩과 동일한 타입 안전성을 얻습니다(단, 제어식에는 배열→포인터 붕괴와 `const` 등 한정자 제거 변환이 적용됩니다).
* **`_Static_assert` 비용 `0` 레이아웃 검증:** 런타임 명령어를 전혀 남기지 않고 컴파일 타임에 구조체 크기(`sizeof`), 필드 오프셋(`offsetof`), 포인터 폭 가정을 검증해 패딩 혼입이나 아키텍처 불일치 시 빌드를 즉시 중단시킵니다.

```c
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

typedef struct FrameHeader {
    uint32_t magic;       /* offset 0 */
    uint16_t version;     /* offset 4 */
    uint16_t flags;       /* offset 6 */
    uint64_t payload_len; /* offset 8 -> 총 16B 무패딩 */
} FrameHeader;

/* 1. 런타임 비용 0으로 패딩 혼입 및 64비트 타깃 가정을 컴파일 타임에 고정합니다. */
_Static_assert(sizeof(FrameHeader) == 16, "FrameHeader size must be 16 bytes");
_Static_assert(offsetof(FrameHeader, payload_len) == 8, "payload_len offset mismatch");
_Static_assert(sizeof(void *) == 8, "64-bit target required");

/* 2. do { ... } while (0): if-else 세미콜론 충돌 방지 + 임시 변수 스코프 격리 + 인자 1회 저장 */
#define SET_ERR_AND_LOG(rc_ptr, code, msg)                                       \
    do {                                                                         \
        int _err_val = (code);                                                   \
        *(rc_ptr) = _err_val;                                                    \
        fprintf(stderr, "[%s:%d] err=%d: %s\n", __FILE__, __LINE__, _err_val, (msg)); \
    } while (0)

/* 3. 실제 계산은 단일 평가가 보장되는 static inline 함수에 맡기고 _Generic으로 분기합니다. */
static inline int32_t clamp_nonneg_i32(int32_t v) { return (v < 0) ? 0 : v; }
static inline int64_t clamp_nonneg_i64(int64_t v) { return (v < 0) ? 0 : v; }
static inline double  clamp_nonneg_f64(double v)  { return (v < 0.0) ? 0.0 : v; }

/* (x)는 _Generic 내부에서 실행되지 않으며, 선택된 함수의 인자로 단 1회만 평가됩니다. */
#define CLAMP_NONNEG(x)              \
    _Generic((x),                    \
        int32_t: clamp_nonneg_i32,   \
        int64_t: clamp_nonneg_i64,   \
        double:  clamp_nonneg_f64    \
    )(x)

int demo_macro_safety(int flag) {
    int rc = 0;
    if (flag < 0)
        SET_ERR_AND_LOG(&rc, -22, "negative flag");
    else
        rc = (int)CLAMP_NONNEG((int32_t)flag);
    return rc;
}
```

---

<a id="symbol-linkage-and-opaque-pointer-abi"></a>
### `7.9` 심볼 연결성(`external` vs `internal` `static`)과 불완전 타입(Opaque Pointer) 캡슐화·헤더 결합도 절단

`private`/`public` 키워드가 없는 C에서 모듈 경계를 구축하는 두 기둥은 **심볼 연결성(Linkage) 통제**와 **불완전 타입(Incomplete Type) 포인터 캡슐화**입니다.

먼저 선언 위치에 따라 의미가 달라지는 `static`과 연결성·수명 규칙을 명확히 구분해야 합니다.

| 선언 위치 및 지정자 | 심볼 연결성 | 저장 수명 및 영역 | 가시성·최적화 관점의 실무 효과 |
| :--- | :--- | :--- | :--- |
| **파일 스코프 기본 (`int g;` / `void f(void)`)** | 외부 연결성 (`External`) | 정적 수명 (`.data`/`.bss`/`.text`) | 전체 TU에 노출되어 심볼 충돌 위험이 있고 컴파일러가 임의 제거할 수 없습니다. |
| **파일 스코프 `static` (`static void f(void)`)** | **내부 연결성 (`Internal`)** | 정적 수명 (`.data`/`.bss`/`.text`) | **현재 `.c` 내부로 은닉**되며 공격적 인라이닝과 미사용 함수 완전 제거가 가능합니다. |
| **파일 스코프 `extern` (`extern int g;`)** | 외부 연결성 참조 | 공간 미할당 | 타 TU에 정의된 전역 심볼을 참조만 합니다. |
| **블록 내부 `static` (`static uint64_t seq;`)** | 연결성 없음 (`None`) | **정적 수명 (`.data`/`.bss`)** | 블록 스코프로 가시성을 좁히되 값은 영구 유지됩니다(멀티스레드 경합 주의가 필요합니다). |

외부 공개 API가 아닌 모든 파일 스코프 함수와 변수는 기본적으로 `static`으로 잠그는 것이 원칙입니다. 외부에서 호출될 가능성이 없음을 컴파일러가 확신하므로 인라이닝 후 원본 기계어 방출 자체를 생략해 바이너리 크기와 호출 비용을 함께 줄입니다.

또한 **C 헤더에 짧은 함수를 둘 때는 단독 `inline`이 아니라 반드시 `static inline`을 써야 합니다.** 중복 정의를 약한 심볼로 자동 병합해 주는 C++와 달리, **ISO C99/C17의 단독 `inline`은 인라이닝 힌트 본문만 제공할 뿐 독립적인 외부 심볼을 목적 파일에 방출하지 않습니다.** 그 결과 `-O2`에서는 인라이닝되어 통과하던 코드가 `-O0` 디버그 빌드나 함수 포인터 취득 시 외부 심볼을 찾다가 `undefined reference` 링커 에러를 냅니다(별도 `.c`에 `extern inline`을 짝지어 두어야만 동작합니다). 반면 **`static inline`**은 각 번역 단위에 독립된 내부 연결성 사본을 제공하므로 모든 최적화 단계에서 에러 없이 작동하고 미사용 사본도 자동 제거됩니다.

나아가 구조체 내부 필드까지 완벽히 감추는 아키텍처가 **불완전 타입(Incomplete Type)과 Opaque Pointer(`typedef struct EngineCtx EngineCtx;`)** 패턴입니다. 어떤 구조체든 포인터 크기는 고정(`64bit`에서 `8B`)이므로, 공개 헤더(`engine.h`)에는 필드 없는 전방 선언만 두고 실제 `struct EngineCtx { ... }` 정의는 `engine.c` 내부로 숨길 수 있습니다. 이는 두 가지 결정적 이점을 제공합니다.

1. **완벽한 캡슐화:** 클라이언트가 `ctx->count`에 직접 접근하거나 스택에 `EngineCtx c;`를 선언하려 하면 불완전 타입 컴파일 에러로 즉시 차단되어 불변식이 보호됩니다.
2. **헤더 결합도 절단 및 동적 라이브러리 ABI 보존:** `<pthread.h>`나 내부 의존 헤더가 공개 헤더로 전파되지 않아 대규모 빌드 속도가 빨라집니다. 무엇보다 `engine.c`의 `struct EngineCtx`에 새 필드를 추가·재배치해도 클라이언트는 `8B` 포인터만 다루므로 **클라이언트 재컴파일 없이 `.so`/`.dylib`만 교체해도 ABI 호환성이 완벽히 유지**됩니다(단, 힙 할당 1회와 함수 호출 경유 비용은 감수합니다).

```c
/* === [공개 헤더: engine.h] 전방 선언과 API만 노출해 내부 헤더 결합도를 절단합니다. === */
#include <stdint.h>

typedef struct EngineCtx EngineCtx; /* 불완전 타입: 외부에서는 sizeof 및 필드 역참조 불가 */

static inline uint32_t engine_round_up_pow2(uint32_t v, uint32_t align) {
    return (v + (align - 1U)) & ~(align - 1U);
}

EngineCtx *engine_create(uint32_t capacity);
int        engine_record(EngineCtx *ctx, uint64_t latency_ns);
void       engine_destroy(EngineCtx *ctx);

/* === [비공개 구현: engine.c] 필드를 추가해도 클라이언트 재컴파일 불필요 및 ABI 보존 === */
#include <stdlib.h>

struct EngineCtx {
    uint32_t capacity;
    uint32_t _pad;
    uint64_t count;
    uint64_t latency_sum_ns;
};

static int is_valid_cap(uint32_t cap) { /* 내부 연결성: 심볼 외부 비노출 */
    return (cap > 0U && cap <= (1U << 20)) ? 1 : 0;
}

EngineCtx *engine_create(uint32_t capacity) {
    uint32_t aligned = engine_round_up_pow2(capacity, 64U);
    if (!is_valid_cap(aligned)) return NULL;
    EngineCtx *ctx = (EngineCtx *)calloc(1U, sizeof(*ctx));
    if (ctx != NULL) ctx->capacity = aligned;
    return ctx;
}

int engine_record(EngineCtx *ctx, uint64_t latency_ns) {
    if (ctx == NULL || ctx->count >= (uint64_t)ctx->capacity) return -1;
    ctx->count += 1U;
    ctx->latency_sum_ns += latency_ns;
    return 0;
}

void engine_destroy(EngineCtx *ctx) {
    free(ctx);
}
```

---

<a id="static-archive-order-pic-got-plt-relro"></a>
### `8.2` 정적 아카이브(`.a`) 해석 순서와 동적 라이브러리(`.so`/`.dylib`)의 PIC·GOT/PLT 지연 바인딩·심볼 가시성(`-fvisibility=hidden`)

목적 파일들을 묶어 배포하는 **정적 아카이브(`.a`)**와 **동적 공유 라이브러리(`.so`/`.dylib`)**는 심볼 해석 시점과 메모리 공유 방식이 전혀 다릅니다.

**1. 정적 아카이브(`.a`)의 단방향 스캔 함정:** 정적 라이브러리(`libfoo.a`)는 `ar` 도구로 `.o` 파일들을 묶어둔 아카이브입니다. 전통적인 Unix/GNU `ld` 링커는 인자를 **왼쪽에서 오른쪽으로 단 1회 스캔**하며 **미해결 심볼 집합(`U`)**을 관리합니다. 일반 `.o` 파일은 무조건 병합하며 미해결 참조를 `U`에 넣지만, `.a` 아카이브를 만났을 때는 **그 순간 `U`에 등록된 심볼을 해결해 주는 `.o` 멤버만 발췌**하고 지나가며 다시 되돌아보지 않습니다.

따라서 `main.o`가 `libfoo.a`를 부르고 `libfoo.a`가 `libbar.a`를 부를 때 `cc -lbar -lfoo main.o` 순서로 빌드하면, 아카이브를 지날 때 `U`가 비어 있어 아무것도 추출되지 않고 끝에서 `main.o`의 미해결 심볼 에러(`undefined reference`)가 터집니다. **정적 링킹은 항상 의존하는 상위 모듈이 왼쪽, 제공하는 하위 라이브러리가 오른쪽(`cc main.o -lfoo -lbar`)**에 와야 합니다(macOS `ld64`는 다중 탐색을 수행해 통과하다가 Linux GNU `ld` CI에서 깨지는 단골 원인입니다).

**2. 동적 라이브러리와 `-fPIC` · GOT/PLT 간접 참조:** 수백 개 프로세스가 공유 라이브러리의 물리 코드 페이지(`.text`)를 읽기 전용(`r-x`)으로 공유하면서 각자 다른 ASLR 가상 주소에 매핑하려면([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#demand-paging-swap-and-overcommit) `2.4절` · [`05-security-and-sandboxing.md`](../cs/systems/05-security-and-sandboxing.md#memory-corruption-canary-nx-aslr) `0.0절` 참조), 로더가 적재 시점에 `.text` 기계어 안의 주소를 직접 고쳐 쓸 수 없습니다(`.text`를 수정하면 Copy-on-Write 복제가 일어나 물리 공유가 깨지고 `W^X` 원칙에 위배됩니다).

이를 해결하는 메커니즘이 **위치 독립 코드(`-fPIC`)**와 **GOT(Global Offset Table) · PLT(Procedure Linkage Table)**입니다.

* **RIP 상대 오프셋과 GOT:** 라이브러리가 어느 베이스 주소에 매핑되든, 같은 모듈 내 읽기 전용 `.text`와 프로세스별 쓰기 가능 데이터 영역(`.got`) 사이의 상대 거리는 빌드 시점에 상수로 고정됩니다. 코드는 `[rip + 고정_오프셋]`으로 자기 GOT 엔트리를 읽고, 동적 링커(`ld-linux.so`/`dyld`)는 `.text`를 건드리지 않은 채 `.got` 포인터 배열에만 실제 런타임 주소를 기록합니다.
* **PLT 지연 바인딩 vs Full RELRO:** 초기 구동 비용을 줄이기 위해 전통적 ELF는 첫 외부 함수 호출 시 `func@plt` 트램펄린이 동적 링커를 호출해 주소를 찾아 `.got.plt`에 기록하고, 두 번째 호출부터는 `.got.plt`로 직행하는 **지연 바인딩(Lazy Binding)**을 씁니다. 단, 실행 중 `.got.plt`가 쓰기 가능으로 열려 있으면 메모리 오염 시 GOT Overwrite 공격의 표적이 되므로, 현대 서버 바이너리는 시작 시 모든 심볼을 즉시 바인딩한 뒤 GOT를 읽기 전용으로 잠그는 **Full RELRO(`-Wl,-z,relro,-z,now`)**를 권장합니다.

**3. 심볼 인터포지션(`LD_PRELOAD`) 장애와 `-fvisibility=hidden`:** ELF 동적 링커는 기본적으로 공유 라이브러리 내 모든 비-`static` 전역 심볼을 외부(`.dynsym`)에 공개하며, 먼저 적재된 동명 심볼이 나중 심볼을 가로채는 **심볼 인터포지션(Symbol Interposition)**을 허용합니다(`LD_PRELOAD`로 `malloc`을 `jemalloc`으로 교체하는 원리입니다).

그러나 이 기본값을 방치하면 대형 장애가 터집니다. 예를 들어 `libpay.so` 내부의 두 `.c` 파일이 공유하려고 비-`static`으로 만든 내부 함수 `buffer_init`이 있는데, 호스트 애플리케이션이나 먼저 로드된 다른 `.so`에도 우연히 동명의 전역 함수 `buffer_init`이 존재하면, `libpay.so`가 자기 내부 함수를 부를 때 PLT/GOT를 거쳐 **호스트 앱의 엉뚱한 함수로 납치당해 즉시 크래시**납니다. 따라서 현대 C 공유 라이브러리는 **`-fvisibility=hidden`을 기본 적용해 다중 TU 내부 심볼을 모듈 안에 가두고**, 공식 공개 API에만 명시적으로 `default` 가시성을 부여해 인터포지션 사고와 PLT 간접 점프 비용을 동시에 제거합니다.

```c
#ifndef PAY_EXPORT_H
#define PAY_EXPORT_H

#include <stddef.h>
#include <stdint.h>

#if defined(_WIN32)
  #define PAY_API __declspec(dllexport)
  #define PAY_LOCAL
#elif defined(__GNUC__) || defined(__clang__)
  /* -fvisibility=hidden 빌드 시 PAY_API만 외부 동적 심볼(.dynsym)로 노출됩니다. */
  #define PAY_API   __attribute__((visibility("default")))
  #define PAY_LOCAL __attribute__((visibility("hidden")))
#else
  #define PAY_API
  #define PAY_LOCAL
#endif

PAY_API   int      pay_authorize(uint64_t merchant_id, uint64_t amount);
PAY_LOCAL uint32_t pay_crc32_internal(const uint8_t *buf, size_t len); /* 호스트 동명 심볼 가로채기 차단 */

#endif /* PAY_EXPORT_H */

uint32_t pay_crc32_internal(const uint8_t *buf, size_t len) {
    uint32_t c = 0xFFFFFFFFU;
    for (size_t i = 0; i < len; ++i) c ^= (uint32_t)buf[i];
    return ~c;
}

int pay_authorize(uint64_t merchant_id, uint64_t amount) {
    uint8_t hdr[8] = {0};
    (void)merchant_id;
    return (amount > 0U && pay_crc32_internal(hdr, sizeof(hdr)) != 0U) ? 0 : -1;
}
```

```sh
# PIC + 기본 심볼 은닉 적용 빌드 및 외부 노출 동적 심볼 검증
clang -std=c17 -O2 -fPIC -fvisibility=hidden -c pay.c -o pay.o
clang -shared pay.o -o libpay.so
nm -gU libpay.so
```

---

<a id="sysv-amd64-aapcs64-calling-conventions"></a>
### `8.5` [심화] System V AMD64 / AAPCS64 호출 규약(레지스터 인자·스택 `16B` 정렬·Caller/Callee-saved)과 ABI 호환성 파괴 시나리오

심볼이 제거된 코어 덤프(`gdb`/`lldb`)에서 크래시 직전 인자를 레지스터로 역추적하거나 FFI(Rust `extern "C"`, Python `ctypes`, Node-API) 경계를 다룰 때는 기계어 수준의 약속인 **호출 규약(Calling Convention)**과 **ABI**를 정확히 알아야 합니다.

| 비교 항목 | `x86-64 System V ABI` (Linux / Intel macOS) | `ARM64 AAPCS64` (Apple Silicon / AWS Graviton) |
| :--- | :--- | :--- |
| **정수·포인터 인자** | 앞 6개: **`RDI, RSI, RDX, RCX, R8, R9`** (7번째부터 스택 전달입니다) | 앞 8개: **`X0 ~ X7`** (9번째부터 스택으로 전달합니다) |
| **실수·SIMD 인자** | 앞 8개: **`XMM0 ~ XMM7`** 레지스터를 사용합니다. | 앞 8개: **`V0 ~ V7`** (`D0 ~ D7`) 레지스터를 사용합니다. |
| **반환값 레지스터** | 정수 `RAX` (`16B` 구조체까지 `RAX:RDX`), 실수 `XMM0`입니다. | `X0` (`16B`까지 `X0:X1`, 큰 구조체 반환 버퍼 주소는 **`X8`** 전담입니다) |
| **복귀 주소·FP** | `call`이 스택에 **`8B` `RIP`를 자동 Push**합니다 (`RBP`). | `BL`이 스택 변경 없이 **링크 레지스터 `X30(LR)`**에 저장합니다 (`X29/FP`). |
| **스택 `16B` 정렬** | **`call` 명령어 직전 `RSP`가 `16B` 배수**여야 합니다 (진입 직후 `RSP % 16 == 8`). | `SP`로 메모리에 접근하는 **모든 시점에 상시 `16B` 정렬**을 강제합니다. |
| **Red Zone** | 유저 리프 함수는 `RSP` 아래 **`128B`**를 감산 없이 사용합니다 (커널은 `-mno-red-zone` 필수입니다). | 표준 AAPCS64는 미사용합니다 (Apple ARM64 ABI만 예외적으로 허용합니다). |
| **Caller-saved** | `RAX, RCX, RDX, RSI, RDI, R8~R11, XMM0~15`는 호출 후 파괴된 것으로 간주합니다. | `X0 ~ X18` (`X18`은 플랫폼 예약이므로 조작을 금지합니다), `V0~7, V16~31`입니다. |
| **Callee-saved** | **`RBX, RBP, R12 ~ R15`**는 피호출 함수가 스택에 백업 후 복구해야 합니다. | **`X19 ~ X28`**, 비리프 함수의 **`X29(FP), X30(LR)`**, 하위 `D8 ~ D15`입니다. |

*(참고: Windows `x64` ABI는 정수 인자 레지스터가 `RCX, RDX, R8, R9` 4개뿐이고 `32B` Shadow Space를 요구하므로 크로스 플랫폼 어셈블리·FFI 작성 시 혼동하면 안 됩니다.)*

현장에서 악명 높은 버그가 **`x86-64`의 `16B` 스택 정렬 위반**입니다. 수제 어셈블리나 FFI 스텁이 `call` 직전 `RSP`를 `16B` 배수로 맞추지 않은 채(`8B` 어긋남) C 함수를 부르면, 일반 정수 명령어는 잘 돌다가 `printf`나 최적화된 구조체 복사 내부에서 컴파일러가 생성한 **`movaps`(`16B` 정렬 강제 SIMD 이동)**를 만나는 순간 **`SIGSEGV`로 즉사**합니다. `call`이 `8B` 복귀 주소를 푸시해 `RSP % 16 == 8`이 된 상태에서 함수 프롤로그 `push rbp`가 실행되어야 비로소 `16B` 정렬이 완성된다는 원리를 알아야 원인을 찾을 수 있습니다.

마지막으로 **소스 호환성(API)**과 **바이너리 호환성(ABI)**을 엄격히 구분해야 합니다. API가 호환되어도 기존 실행 파일을 **재컴파일 없이** 새 `.so`/`.dylib` 파일만 교체했을 때 프로세스를 파괴하는 **4대 ABI 브레이킹 체인지**는 다음과 같습니다.

1. **공개 구조체의 필드 삽입·순서 변경·크기 변경:** 이미 빌드된 클라이언트 기계어에는 필드 오프셋(`[rdi + 8]`)과 옛 할당 크기(`malloc(24)`)가 상수로 박혀 있습니다. 구조체 중간이나 끝에 필드를 추가해 크기가 커지면, 옛 크기를 할당해 넘긴 클라이언트 버퍼 너머를 새 라이브러리가 덮어쓰며 **힙·스택 오버플로**가 터집니다.
2. **`enum` 상수 중간 삽입·값 변경:** 에러 코드 정수값이 밀리면 구버전 바이너리에 박힌 `switch` 상수 분기가 오작동합니다.
3. **공개 구조체의 C 비트필드(`uint32_t flag:1;`) 사용:** 비트 배치 순서와 경계 패딩이 컴파일러·아키텍처 구현 정의 사항이므로 FFI·ABI 경계에서는 고정 폭 정수(`uint32_t`)와 비트마스크(`1U << 0`)로 대체해야 합니다.
4. **공개 헤더 `static inline`·매크로의 내부 필드 직접 접근:** 라이브러리를 업데이트해도 고객사 실행 파일 `.text`에는 옛 헤더에서 인라이닝된 구형 오프셋 기계어가 그대로 남아 실행됩니다.

스택 할당이 필수인 저지연 옵션 구조체에서 ABI를 방어하려면 **첫 필드 `struct_size` 버전 검증**과 **`0` 초기화 예약 패딩(`reserved`)**을 결합합니다.

```c
#include <stddef.h>
#include <stdint.h>

#define OPT_ZERO_COPY (1U << 0) /* 비트필드 대신 명시적 마스크 상수를 사용합니다. */

typedef struct CodecOptions {
    uint32_t struct_size;     /* offset 0: 호출자가 sizeof(CodecOptions)를 기록합니다. */
    uint32_t flags;           /* offset 4 */
    uint64_t max_frame_bytes; /* offset 8 */
    uint32_t worker_threads;  /* offset 16: 구 reserved 슬롯에서 승격된 v1.1 신규 필드 */
    uint32_t _reserved_u32;   /* offset 20: 8B 정렬 유지용 예약 공간 (반드시 0) */
    uint64_t reserved[5];     /* offset 24..63: 향후 확장용 40B 예약 영역 (반드시 0) */
} CodecOptions;

_Static_assert(sizeof(CodecOptions) == 64, "CodecOptions ABI size must stay 64 bytes");

int codec_init(const CodecOptions *opts) {
    if (opts == NULL || (size_t)opts->struct_size < offsetof(CodecOptions, worker_threads)) {
        return -22; /* 최소 호환 크기 미달 거부 */
    }
    uint32_t threads = 1U; /* 구버전 바이너리 호출 시 기본값 */
    if ((size_t)opts->struct_size >= offsetof(CodecOptions, worker_threads) + sizeof(opts->worker_threads)) {
        if (opts->worker_threads > 0U) threads = opts->worker_threads;
    }
    /* 예약 영역이 0이 아니면 미래 버전의 알 수 없는 옵션이므로 안전하게 거부합니다. */
    if ((size_t)opts->struct_size == sizeof(CodecOptions)) {
        if (opts->_reserved_u32 != 0U) return -95;
        for (size_t i = 0; i < 5U; ++i) {
            if (opts->reserved[i] != 0ULL) return -95;
        }
    }
    (void)threads;
    return 0;
}
```

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **번역 단위(TU)와 링킹** | 각 `.c`를 독립 컴파일한 뒤 링커가 이름만으로 결합합니다 (이름 맹글링이 없습니다). | 헤더에 정의를 넣어 중복 심볼 에러가 나거나, 수동 `extern` 타입 불일치로 레지스터가 오염됩니다. | 헤더엔 선언만 두고 정의 `.c`도 자기 `.h`를 최상단에 포함하며 `-Wstrict-prototypes`를 켭니다. |
| **전처리기 방어 규율** | AST 이전 순수 토큰 치환으로 동작하며 `_Generic`·`_Static_assert`는 컴파일 타임에 처리됩니다. | `MAX(i++, f())` 다중 평가 부수효과 및 다중 문장 매크로의 `if-else` 세미콜론 구문 에러가 납니다. | 연산 매크로는 `static inline`으로 대체하고 다중 문장 매크로는 `do { ... } while (0)`로 감쌉니다. |
| **심볼 연결성과 캡슐화** | 파일 스코프 `static`은 내부 연결성으로 격리하며 불완전 타입 포인터는 `8B` 고정 크기입니다. | 헤더에 단독 `inline` 사용 시 `-O0` 미정의 심볼 에러가 나고 공개 구조체 수정 시 ABI가 깨집니다. | 헤더 함수는 `static inline`을 쓰고 공개 객체는 Opaque Pointer(`typedef struct Ctx Ctx;`)로 숨깁니다. |
| **PIC · GOT/PLT · 가시성** | `.text` 물리 페이지 공유를 위해 주소를 GOT로 분리하며 ELF는 기본이 전역 심볼 노출입니다. | 정적 `.a` 순서 역전으로 미정의 에러가 나거나 호스트 동명 심볼이 `.so` 내부 함수를 가로챕니다. | 정적 링크는 의존 측을 왼쪽에 두고 `.so`는 `-fvisibility=hidden`과 Full RELRO를 적용합니다. |
| **호출 규약과 ABI 호환성** | SysV(`RDI..R9`)·AAPCS64(`X0..X7`) 레지스터 전달과 `16B` 스택 정렬을 기계어에서 강제합니다. | `call` 직전 `RSP` `16B` 미정렬 시 내부 `movaps`에서 `SIGSEGV`가 나거나 필드 삽입으로 힙이 깨집니다. | FFI `16B` 정렬을 준수하고 스택 할당 공개 구조체는 첫 필드 `struct_size`와 `0` 예약 패딩을 둡니다. |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 헤더 파일에 `#ifndef` 헤더 가드를 빠짐없이 넣었는데 왜 전역 변수 중복 정의(`duplicate symbol`) 링커 에러가 발생하나요?**
>   **A.** 헤더 가드는 단일 번역 단위(`.c` 하나) 안에서 같은 헤더가 중복 삽입되는 것만 막아주므로, 독립 컴파일되는 여러 `.c` 파일이 변수 정의가 적힌 헤더를 각각 포함하면 목적 파일마다 전역 심볼이 생성되어 링킹 단계에서 충돌합니다.
> * **Q. C 헤더에 짧은 인라인 함수를 작성할 때 왜 C++처럼 단독 `inline`을 쓰지 않고 `static inline`을 쓰나요?**
>   **A.** C99/C17의 단독 `inline`은 인라이닝용 본문만 제공하고 외부 심볼을 방출하지 않아 `-O0` 빌드나 함수 포인터 참조 시 미정의 심볼 에러가 발생하는 반면, `static inline`은 각 번역 단위에 안전한 내부 연결성 사본을 만들어 모든 최적화 수준에서 충돌 없이 동작하기 때문입니다.
> * **Q. 리눅스 공유 라이브러리(`.so`) 빌드 시 `-fPIC`와 `-fvisibility=hidden`을 함께 사용하는 이유는 무엇인가요?**
>   **A.** `-fPIC`는 주소 패치 대상을 프로세스별 GOT 데이터 영역으로 분리해 ASLR 환경에서도 읽기 전용 `.text` 물리 페이지를 다수 프로세스가 공유하게 해 주며, `-fvisibility=hidden`은 ELF 기본 전역 노출로 인해 라이브러리 내부 함수가 호스트 앱의 동명 심볼에 가로채이는 인터포지션 장애와 PLT 우회 비용을 막아주기 때문입니다.
> * **Q. 공유 라이브러리의 공개 구조체 맨 끝에 새 필드를 추가하는 것만으로도 기존 클라이언트 실행 파일의 ABI가 깨질 수 있나요?**
>   **A.** 네, 클라이언트가 불투명 포인터만 넘기지 않고 구조체를 직접 스택에 선언하거나 옛 `sizeof` 크기로 힙에 할당해 넘기던 바이너리라면, 재컴파일 없이는 작은 구형 버퍼만 전달되어 새 라이브러리가 끝 필드를 읽고 쓸 때 경계 밖 메모리 오염이 발생합니다.

---

## 구획 6. POSIX FD 수명, 시그널 안전성, `errno`·프로토콜 파싱과 `goto cleanup` 규율 (`8.8 → 10.0`)

---

<a id="posix-fd-table-pipe-fork-cloexec"></a>
### `8.8` [Bridge 5] 프로세스 FD 테이블과 다단 `pipe`·`fork`·`dup2`·`O_CLOEXEC`: 미사용 쓰기 FD 잔존 Hang 차단과 자식 `_exit(127)` 규율

> **선행 기저:** VFS `dentry`/`inode`, OS Page Cache, `fsync`·`rename` 영속성과 커널 IPC 4종 비교는 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#vfs-page-cache-and-mmap)(`2.8절·3.2절·6.0절`)에서 다루었습니다. 구획 6은 커널 시스템 콜 경계 너머의 FD 수명 제어, 시그널 안전성, 스트림 파싱, 예외 없는 자원 회수 규율을 C 코드 수준에서 완결합니다.

C에서 `open()`, `pipe()`, `socket()`이 돌려주는 `int fd`는 커널 객체 포인터가 아니라 프로세스별 테이블의 **정수 인덱스**입니다. `fork()`와 `dup2()`의 오프셋 공유와 파이프라인 동결 장애는 커널의 **3계층 파일 테이블 구조**에서 비롯됩니다.

1. **프로세스별 FD 테이블:** 프로세스마다 격리된 배열로, 슬롯별 **FD 플래그(`FD_CLOEXEC`)**와 2계층 포인터만 담습니다.
2. **커널 열린 파일 기술 (Open File Description, OFD):** 커널 전역 항목으로 **파일 오프셋**, **상태 플래그(`O_RDONLY`, `O_NONBLOCK`, `O_APPEND`)**, **참조 카운트(`f_count`)**, 3계층 포인터를 공유합니다.
3. **기저 `inode` / 소켓·파이프 버퍼:** 실제 데이터 블록과 커널 링버퍼가 놓이는 종착점입니다.

같은 경로를 두 번 `open()`하면 2계층 OFD가 따로 생겨 오프셋이 독립되지만, **`dup2(oldfd, newfd)`나 `fork()`는 1계층 슬롯만 복제해 동일한 2계층 OFD를 공유(`f_count` 증가)**하므로 `lseek()` 오프셋과 `O_NONBLOCK` 변경이 즉시 연동됩니다. 반면 `FD_CLOEXEC`는 1계층 속성이므로 `dup2()`의 대상 `newfd`에서는 기본 해제됩니다.

멀티스레드 서버에서 **`O_CLOEXEC` 원자적 설정 누락**은 포트 재바인딩 실패(`EADDRINUSE`)와 기밀 유출을 부릅니다. 스레드 A가 리스닝 소켓이나 기밀 파일을 연 직후 `fcntl(FD_CLOEXEC)`를 부르기 전 틈새에 스레드 B가 `fork()` + `execve()`를 호출하면, 해당 FD가 자식 프로세스로 유출됩니다. 이후 부모가 재기동해도 살아 있는 자식이 리스닝 소켓 OFD(`f_count > 0`)를 붙잡고 있어 `bind()`가 `EADDRINUSE`로 실패합니다. 따라서 `open(..., O_CLOEXEC)` 및 Linux `socket(..., SOCK_CLOEXEC)`·`accept4`·`pipe2`로 생성과 동시에 각인해야 합니다(macOS는 생성 직후 `fcntl` 폴백을 적용합니다).

`N`단계 파이프라인의 **영구 Hang 장애** 역시 2계층 OFD 참조 카운트 때문입니다. 파이프 소비자 `read()`는 **버퍼가 비고 해당 파이프 쓰기 끝(Write End) OFD의 전체 참조 수가 `0`이 될 때만 `EOF`(`0`)를 반환**합니다.

* **미사용 쓰기 FD 잔존과 버퍼 포화 교착:** `dup2()` 직후 부모와 모든 자식이 **자기가 안 쓰는 모든 파이프 쓰기 끝(복제 원본 FD 포함)을 전수 `close()`하지 않으면**, 앞단 프로세스가 종료되어도 남은 쓰기 FD 때문에 참조 카운트가 `0`이 되지 않아 소비자 `read()`와 부모 `waitpid()`가 영구 동결됩니다. 또한 부모는 대용량 출력(`16KB~64KB` 초과) 교착을 막기 위해 `waitpid()` 전에 수집 파이프를 드레인하고, 부분 실패 시 열린 FD를 회수해 `ulimit -n`(`EMFILE`) 고갈을 막아야 합니다.
* **자식 `exec` 실패 시 `_exit(127)` 규율:** `fork()`는 유저 공간 `stdio`(`FILE*`) 버퍼와 `atexit()` 목록까지 복제합니다. 자식이 실패 후 표준 `exit(127)`을 부르면 부모 버퍼가 이중 플러시되고 `atexit` 핸들러가 부모의 임시 파일·공유 자원을 파괴하므로, 반드시 커널로 직행하는 **`_exit(127)`**을 호출해야 합니다.

```c
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stddef.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

typedef struct { const char *const *argv; } pipe_stage_t;

static int make_cloexec_pipe(int fds[2]) {
    if (pipe(fds) < 0) return -1;
    for (int i = 0; i < 2; ++i) {
        int fl = fcntl(fds[i], F_GETFD);
        if (fl < 0 || fcntl(fds[i], F_SETFD, fl | FD_CLOEXEC) < 0) {
            int saved = errno;
            close(fds[0]); close(fds[1]);
            errno = saved;
            return -1;
        }
    }
    return 0;
}

static void close_pairs(int (*p)[2], size_t n) {
    for (size_t i = 0; p && i < n; ++i) { close(p[i][0]); close(p[i][1]); }
}

int execute_pipeline(const pipe_stage_t *stages, size_t n_stages,
                     char *out_buf, size_t out_cap, size_t *out_len) {
    if (!stages || n_stages == 0) { errno = EINVAL; return -1; }
    if (out_buf && out_cap > 0) out_buf[0] = '\0';
    if (out_len) *out_len = 0;

    int (*inter)[2] = NULL, cap[2] = {-1, -1};
    pid_t *pids = NULL;
    size_t opened = 0, spawned = 0;

    if (n_stages > 1) {
        inter = malloc(sizeof(int[2]) * (n_stages - 1));
        if (!inter) goto fail;
        for (; opened < n_stages - 1; ++opened)
            if (make_cloexec_pipe(inter[opened]) < 0) goto fail;
    }
    if (make_cloexec_pipe(cap) < 0) goto fail;
    pids = malloc(sizeof(pid_t) * n_stages);
    if (!pids) goto fail;

    for (; spawned < n_stages; ++spawned) {
        pid_t pid = fork();
        if (pid < 0) goto fail;
        if (pid == 0) {
            if (spawned > 0 && dup2(inter[spawned - 1][0], STDIN_FILENO) < 0) _exit(127);
            int wfd = (spawned + 1 < n_stages) ? inter[spawned][1] : cap[1];
            if (dup2(wfd, STDOUT_FILENO) < 0) _exit(127);
            close_pairs(inter, opened); /* 미사용 쓰기 FD 전수 닫기 */
            close(cap[0]); close(cap[1]);
            execvp(stages[spawned].argv[0], (char *const *)stages[spawned].argv);
            _exit(127); /* stdio 이중 플러시 및 atexit 오실행 차단 */
        }
        pids[spawned] = pid;
    }

    close_pairs(inter, opened); free(inter); inter = NULL;
    close(cap[1]); cap[1] = -1;

    size_t total = 0; char discard[256];
    while (1) { /* waitpid 전 드레인으로 파이프 버퍼 포화 교착 방지 */
        int keep = (out_buf && total + 1 < out_cap);
        ssize_t n = read(cap[0], keep ? out_buf + total : discard,
                         keep ? out_cap - 1 - total : sizeof(discard));
        if (n < 0) { if (errno == EINTR) continue; break; }
        if (n == 0) break;
        if (keep) total += (size_t)n;
    }
    if (out_buf && out_cap > 0) out_buf[total] = '\0';
    if (out_len) *out_len = total;
    close(cap[0]);

    int rc = -1;
    for (size_t i = 0; i < n_stages; ++i) {
        int st = 0;
        while (waitpid(pids[i], &st, 0) < 0 && errno == EINTR) {}
        if (i + 1 == n_stages)
            rc = WIFEXITED(st) ? WEXITSTATUS(st) : (WIFSIGNALED(st) ? 128 + WTERMSIG(st) : -1);
    }
    free(pids);
    return rc;

fail:
    {
        int saved = errno;
        for (size_t k = 0; k < spawned; ++k) {
            kill(pids[k], SIGKILL);
            while (waitpid(pids[k], NULL, 0) < 0 && errno == EINTR) {}
        }
        close_pairs(inter, opened);
        if (cap[0] >= 0) close(cap[0]);
        if (cap[1] >= 0) close(cap[1]);
        free(inter); free(pids);
        errno = saved;
        return -1;
    }
}
```

---

<a id="errno-eintr-retry-and-self-pipe-signals"></a>
### `9.2` `errno` 스레드 로컬 보존, `EINTR`·부분 입출력 재시도 루프(`read_exact`/`write_exact`), Async-Signal-Safe 핸들러와 Self-Pipe 패턴

과거 단일 스레드 UNIX의 전역 정수 `errno`는 멀티스레드 환경에서 스레드 간 경합을 일으키므로, 현대 POSIX와 C11 이후 표준에서 `errno`는 **스레드 로컬 저장소(TLS) 주소를 역참조하는 매크로**(Linux `(*__errno_location())`, macOS `(*__error())`)로 구현됩니다. 스레드 격리는 보장되지만 실무 코드에서는 다음 **두 가지 철칙**을 반드시 지켜야 합니다.

1. **반환값 선확인 원칙과 `strtol`류 예외 초기화:** POSIX 함수는 성공 시 이전 `errno`를 `0`으로 리셋하지 않습니다. 앞선 `stat()` 실패로 남은 `ENOENT`는 뒤이은 `write()`가 성공해도 유지되므로, 반드시 실패 반환값(`-1`, `NULL`, `MAP_FAILED`)을 확인한 뒤에만 `errno`를 읽어야 합니다. 단, `strtol()`·`strtod()`·`readdir()`처럼 정상 반환 범위와 에러 센티넬이 겹치는 함수만 호출 직전에 `errno = 0;`으로 초기화한 뒤 `errno != 0`을 검사합니다.
2. **복구 경로의 `saved_errno` 보존:** 에러 정리 중 호출하는 `close()`, `munmap()`, `free()`, 로깅 함수는 내부 시스템 콜로 원래 실패 `errno`를 덮어쓸 수 있습니다. 실패 직후 `int saved_errno = errno;`로 백업하고 정리 끝단에서 복원해야 근본 원인이 보존됩니다.

파이프와 스트림 소켓(`SOCK_STREAM`)의 `read`/`write`는 커널 버퍼 수위나 시그널 개입에 따라 요청량보다 적은 바이트만 처리(**Partial Read/Write**)하거나 `-1`(`errno == EINTR`)로 중단될 수 있습니다. 더 치명적인 함정은 상대가 닫은 소켓·파이프에 `write()`할 때 커널이 보내는 **`SIGPIPE` 시그널의 기본 동작이 프로세스 전체 즉사(종료 코드 `141`)**라는 점입니다. 데몬 기동 시 `sigaction(SIGPIPE, ... SIG_IGN)`(또는 Linux `MSG_NOSIGNAL`)으로 이를 무시해 평범한 `EPIPE` 에러 반환으로 격하시키고, 누적 루프인 `read_exact`/`write_exact`로 감싸야 합니다. 이때 `read_exact`는 프레임 시작 전의 정상 종료(`got == 0` → `errno = 0`)와 수신 도중 끊긴 절단 프레임(`got > 0` → `errno = EPROTO`)을 명확히 구분해야 합니다.

또한 비동기 시그널 핸들러는 스레드가 어떤 명령어를 실행 중이든 즉시 끼어들어 동일 스레드 스택 위에서 실행됩니다. 만약 메인 스레드가 `malloc()`이나 `printf()` 내부의 비재귀 락(Non-recursive Lock)을 쥔 순간 `SIGTERM`이 도착했고 핸들러 안에서 `printf()`, `malloc()`, `syslog()`를 호출하면, **자신이 이미 쥐고 멈춰 선 그 락을 다시 획득하려 대기하는 비동기 재진입 자기 교착(Self-Deadlock)**이나 힙 파손이 발생합니다. 따라서 `sigaction` 핸들러 안에서는 오직 `errno` 백업 후 `volatile sig_atomic_t` 플래그 기록, 또는 논블로킹 `FD_CLOEXEC` 파이프에 `1`바이트를 쓰는 **Self-Pipe(`write(pipe_wr, &sig, 1)`)**로 `poll`/`kqueue`/`epoll` 루프를 깨운 뒤 정상 동기 문맥에서 종료·회수를 처리해야 합니다.

```c
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <unistd.h>

int write_exact(int fd, const uint8_t *buf, size_t len) {
    for (size_t sent = 0; sent < len; ) {
        ssize_t n = write(fd, buf + sent, len - sent);
        if (n < 0) { if (errno == EINTR) continue; return -1; }
        if (n == 0) { errno = EPIPE; return -1; }
        sent += (size_t)n;
    }
    return 0;
}

int read_exact(int fd, uint8_t *buf, size_t len) {
    for (size_t got = 0; got < len; ) {
        ssize_t n = read(fd, buf + got, len - got);
        if (n < 0) { if (errno == EINTR) continue; return -1; }
        if (n == 0) { errno = (got == 0) ? 0 : EPROTO; return -1; }
        got += (size_t)n;
    }
    return 0;
}

int parse_u16_port(const char *s, uint16_t *out) {
    if (!s || !*s || !out) { errno = EINVAL; return -1; }
    char *end = NULL;
    errno = 0; /* 전 범위 반환 함수는 호출 직전 명시적 0 초기화 필수 */
    long v = strtol(s, &end, 10);
    if (errno != 0 || end == s || *end != '\0' || v < 1 || v > 65535) {
        errno = ERANGE; return -1;
    }
    *out = (uint16_t)v;
    return 0;
}

static int g_sig_pipe[2] = {-1, -1};
static volatile sig_atomic_t g_stop_flag = 0;

static void safe_sig_handler(int signo) {
    int saved = errno; /* 끼어든 스레드의 원래 errno 오염 차단 */
    if (signo == SIGTERM || signo == SIGINT) g_stop_flag = 1;
    if (g_sig_pipe[1] >= 0) {
        uint8_t b = (uint8_t)signo;
        ssize_t r = write(g_sig_pipe[1], &b, 1); /* Async-Signal-Safe */
        (void)r;
    }
    errno = saved;
}

int init_self_pipe_signals(int *out_rfd) {
    struct sigaction sa = {0};
    sa.sa_handler = SIG_IGN; sigemptyset(&sa.sa_mask);
    if (sigaction(SIGPIPE, &sa, NULL) < 0 || pipe(g_sig_pipe) < 0) return -1;

    for (int i = 0; i < 2; ++i) {
        int fd_fl = fcntl(g_sig_pipe[i], F_GETFD), st_fl = fcntl(g_sig_pipe[i], F_GETFL);
        if (fd_fl < 0 || st_fl < 0 ||
            fcntl(g_sig_pipe[i], F_SETFD, fd_fl | FD_CLOEXEC) < 0 ||
            fcntl(g_sig_pipe[i], F_SETFL, st_fl | O_NONBLOCK) < 0) goto err;
    }
    sa.sa_handler = safe_sig_handler;
    if (sigaction(SIGTERM, &sa, NULL) < 0 || sigaction(SIGCHLD, &sa, NULL) < 0) goto err;
    *out_rfd = g_sig_pipe[0];
    return 0;
err:
    {
        int saved = errno;
        close(g_sig_pipe[0]); close(g_sig_pipe[1]);
        g_sig_pipe[0] = g_sig_pipe[1] = -1;
        errno = saved;
        return -1;
    }
}

int wait_event_or_signal(int wakeup_rfd, int timeout_ms) {
    struct pollfd pfd = {.fd = wakeup_rfd, .events = POLLIN, .revents = 0};
    int rc = poll(&pfd, 1, timeout_ms);
    if (rc < 0) return (errno == EINTR) ? 0 : -1;
    if (rc > 0 && (pfd.revents & POLLIN)) {
        uint8_t drain[32];
        while (read(wakeup_rfd, drain, sizeof(drain)) > 0) {}
    }
    return g_stop_flag ? 1 : 0;
}
```

---

<a id="stateful-binary-crlf-parser-and-mlock"></a>
### `9.6` 상태 기반 바이너리 길이 접두·CRLF 프레임 디코더(상한 선검증·피어 UID 검증)와 비밀 메모리 `mlock` 격리

> **선행 기저:** 요구 페이징·Swap 메커니즘과 커널 IPC 개요는 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#demand-paging-swap-and-overcommit)(`2.4절·6.0절`)을 기저로 삼습니다.

TCP와 `AF_UNIX` `SOCK_STREAM`(macOS는 `AF_UNIX` `SOCK_SEQPACKET` 미지원) 바이트 스트림에는 메시지 경계가 없습니다. `1B`씩 쪼개져 도착하거나(**Partial Read**) 여러 프레임이 한 번의 `read()`에 뭉쳐 도착하는(**Coalesced Read**) 상황을 모두 견디려면 커넥션별 **상태 기반 프레임 디코더**가 필수이며, 핵심 보안 불변식은 **할당 전 상한 선검증(Pre-Allocation Bound Check)**입니다.

* **CRLF 구분자 및 4B 빅엔디안 길이 접두 파서의 OOM DoS 방어:** 텍스트 프로토콜에서 개행(`\r\n`) 없이 바이트를 무한 주입할 때 버퍼를 무제한 확장하면 즉시 OOM이 발생하므로, 누적 길이가 `MAX_LINE_BYTES`에 도달했는데도 `\r\n`이 없으면 즉시 연결을 끊고 연접 수신된 뒷줄 바이트는 `memmove`로 이월해야 합니다. 바이너리 프로토콜 역시 공격자가 길이 헤더에 `0xFFFFFFFF`(`4GiB`)를 적어 보낼 때 검증 없이 `malloc(len)`을 부르면 서버가 즉사하므로, 반드시 **`DEC_READ_HDR` 단계에서 고정 헤더 조립 직후 매직 넘버와 `len <= MAX_FRAME_BYTES`를 선검증**한 뒤에만 메모리를 할당해야 합니다.
* **로컬 IPC 피어 UID 검증과 비밀 메모리 `mlock` 격리:** `AF_UNIX` 제어 소켓에서 페이로드 내부의 UID 필드는 위조 가능하므로, 커널이 연결 시점에 보증한 자격을 Linux `SO_PEERCRED`(`struct ucred`) 또는 macOS `LOCAL_PEERCRED`(`struct xucred`, `XUCRED_VERSION` 확인 필수)로 검증해야 합니다. 또한 마스터 키를 일반 `malloc` 힙에 두면 인접 객체와 물리 페이지를 공유하고 디스크 스왑·코어 덤프 유출 위험에 노출되며, 파기 직전 `memset`은 컴파일러 `-O2` **Dead Store Elimination(DSE)** 최적화로 삭제될 수 있습니다. 따라서 `setrlimit(RLIMIT_CORE, {0, 0})` 설정 후 페이지 정렬 **익명 `mmap` + `mlock`**(실패 시 `errno` 보존 후 `munmap`)으로 물리 RAM에 고정하고, 해제 시에는 반드시 **`volatile` 바이트 제로화 → `munlock` → `munmap`** 순서를 지켜 스왑 유출 경로를 OS 페이지 잠금 계층에서 차단합니다.

```c
#define _POSIX_C_SOURCE 200809L
#ifdef __linux__
#define _GNU_SOURCE
#endif
#ifdef __APPLE__
#define _DARWIN_C_SOURCE
#endif

#include <arpa/inet.h>
#include <errno.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/param.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/types.h>
#ifdef __APPLE__
#include <sys/ucred.h>
#include <sys/un.h>
#endif
#include <unistd.h>

#define FRAME_MAGIC     0x55445331U
#define MAX_FRAME_BYTES 65536U /* 64KiB 상한: 0xFFFFFFFF OOM 공격 차단 */

typedef enum { DEC_READ_HDR = 0, DEC_READ_BODY = 1 } dec_state_t;

typedef struct {
    dec_state_t state;
    uint8_t hdr[8]; /* magic(4B Big-Endian) + len(4B Big-Endian) */
    size_t hdr_got, body_got;
    uint32_t body_len;
    uint8_t *body;
} frame_decoder_t;

int decoder_feed(frame_decoder_t *d, const uint8_t *src, size_t n,
                 int (*on_msg)(const uint8_t *body, uint32_t len, void *ctx), void *ctx) {
    for (size_t off = 0; off < n; ) {
        if (d->state == DEC_READ_HDR) {
            size_t take = sizeof(d->hdr) - d->hdr_got;
            if (n - off < take) take = n - off;
            memcpy(d->hdr + d->hdr_got, src + off, take);
            d->hdr_got += take; off += take;

            if (d->hdr_got == sizeof(d->hdr)) {
                uint32_t raw_m = 0, raw_l = 0;
                memcpy(&raw_m, d->hdr, 4); memcpy(&raw_l, d->hdr + 4, 4);
                uint32_t len = ntohl(raw_l);
                /* 핵심: malloc 호출 전에 매직 넘버와 MAX_FRAME_BYTES 상한 선검증 */
                if (ntohl(raw_m) != FRAME_MAGIC || len > MAX_FRAME_BYTES) {
                    errno = EBADMSG; return -1;
                }
                d->body_len = len; d->body_got = 0;
                if (len == 0) {
                    d->hdr_got = 0;
                    if (on_msg(NULL, 0, ctx) < 0) return -1;
                } else {
                    if (!(d->body = malloc(len))) return -1;
                    d->state = DEC_READ_BODY;
                }
            }
        } else {
            size_t take = (size_t)d->body_len - d->body_got;
            if (n - off < take) take = n - off;
            memcpy(d->body + d->body_got, src + off, take);
            d->body_got += take; off += take;

            if (d->body_got == d->body_len) {
                int rc = on_msg(d->body, d->body_len, ctx);
                free(d->body); d->body = NULL;
                d->hdr_got = 0; d->state = DEC_READ_HDR;
                if (rc < 0) return -1;
            }
        }
    }
    return 0;
}

int verify_uds_peer_uid(int fd, uid_t expected_uid) {
#ifdef __linux__
    struct ucred uc; socklen_t len = sizeof(uc);
    if (getsockopt(fd, SOL_SOCKET, SO_PEERCRED, &uc, &len) < 0) return -1;
    if (uc.uid != expected_uid) { errno = EACCES; return -1; }
    return 0;
#elif defined(__APPLE__)
    struct xucred xuc; socklen_t len = sizeof(xuc);
    if (getsockopt(fd, 0, LOCAL_PEERCRED, &xuc, &len) < 0) return -1;
    if (xuc.cr_version != XUCRED_VERSION) { errno = EINVAL; return -1; }
    if (xuc.cr_uid != expected_uid) { errno = EACCES; return -1; }
    return 0;
#else
    (void)fd; (void)expected_uid; errno = ENOTSUP; return -1;
#endif
}

void secure_explicit_zero(void *ptr, size_t len) {
    volatile uint8_t *p = (volatile uint8_t *)ptr;
    while (p && len--) *p++ = 0U;
}

typedef struct { uint8_t *mem; size_t map_bytes; } locked_secret_t;

int locked_secret_alloc(locked_secret_t *s, size_t min_len) {
    if (!s || min_len == 0) { errno = EINVAL; return -1; }
    struct rlimit rl = {0, 0};
    if (setrlimit(RLIMIT_CORE, &rl) < 0) return -1;

    long pg = sysconf(_SC_PAGESIZE);
    size_t psz = (pg > 0) ? (size_t)pg : 4096U;
    size_t bytes = ((min_len + psz - 1U) / psz) * psz;
    void *p = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (p == MAP_FAILED) return -1;
    if (mlock(p, bytes) != 0) {
        int saved = errno;
        munmap(p, bytes);
        errno = saved;
        return -1;
    }
    s->mem = (uint8_t *)p; s->map_bytes = bytes;
    return 0;
}

void locked_secret_free(locked_secret_t *s) {
    if (!s || !s->mem) return;
    secure_explicit_zero(s->mem, s->map_bytes); /* munlock 전 선소거 필수 */
    (void)munlock(s->mem, s->map_bytes);
    (void)munmap(s->mem, s->map_bytes);
    s->mem = NULL; s->map_bytes = 0;
}
```

---

<a id="goto-cleanup-ladder-and-failure-atomicity"></a>
### `10.0` 예외 없는 언어의 자원 회수 아키텍처: 단일 출구 `goto cleanup` 역순 해제 계단, 출력 포인터 대체 슬롯 계약, 실패 원자적 상태 전이

RAII나 `defer`가 없는 C에서 다단계 자원(`fd` → `malloc` 버퍼 → `mutex` 잠금 → 임시 파일)을 획득하는 함수 중간마다 `if (err) { close(...); free(...); return -1; }`를 복붙하면, 단계 수의 제곱으로 정리 코드가 중복되며 특정 분기에서 락·FD 해제를 누락하거나 미초기화 변수(`int fd;`의 우연한 `0`)를 `close(0)`해 표준 입력을 닫아버리는 버그가 필연적으로 발생합니다.

Linux 커널, OpenSSL, SQLite가 채택한 표준 자원 회수 아키텍처는 다음 세 가지 규율로 완성됩니다.

1. **센티넬 초기화와 역순 해제(`cleanup:` / 역순 라벨 계단):** 진입부에서 모든 자원 변수를 안전한 무효 센티넬(`int fd = -1; uint8_t *buf = NULL; int locked = 0;`)로 초기화합니다. 순차 중첩 획득에서는 `goto err_unlock;` → `err_free:` → `err_close:` **역순 라벨 계단**을, 조건부 획득이 섞인 함수에서는 센티넬을 검사하는 **단일 `cleanup:` 게이트**를 두어 획득의 역순(LIFO)으로 회수하고 `saved_errno`를 보존합니다.
2. **실패 원자성 (Failure Atomicity / Commit-at-the-End):** 함수 중간에 실패했을 때 호출자의 출력 포인터가 반쯤 오염되어 있으면 이중 해제 참사가 터집니다. 모든 작업과 검증이 성공한 맨 끝 커밋 지점에서만 **`*out_buf = buf; buf = NULL; rc = 0;`**으로 소유권을 이전해, 성공 시에는 `cleanup:`의 `free(NULL)`이 무해하게 통과하고 실패 시에는 호출자 상태가 1비트도 변하지 않게 보장합니다.
3. **출력 에러 포인터 대체 슬롯 계약 (`ErrInfo *err_out` 정규화):** 선택적 에러 출력 인자에 호출자가 `NULL`을 넘겼을 때 내부 파서가 `if (err_out && err_out->code)`에 의존하다 에러 발생 자체를 삼켜버리거나 수십 곳에서 `if (err_out)` 분기 폭발을 일으키는 결함을 막기 위해, 함수 첫머리에서 **지역 대체 슬롯(`ErrInfo local_err = {0}; if (!err_out) err_out = &local_err;`)**으로 정규화해 본문 전체에서 비-NULL 불변식을 확립합니다.

```c
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <unistd.h>

typedef struct { int code; int sys_errno; } err_info_t;

int load_blob_atomic(const char *path, size_t max_sz, pthread_mutex_t *mu,
                     uint8_t **out_buf, size_t *out_len, err_info_t *err_out) {
    /* 1. 선택적 에러 포인터 대체 슬롯 정규화: NULL 전달 시 에러 유실·분기 폭발 차단 */
    err_info_t local_err = {0, 0};
    err_out = err_out ? (*err_out = local_err, err_out) : &local_err;

    if (!path || !mu || !out_buf || !out_len || max_sz == 0) {
        err_out->code = 1; errno = EINVAL; return -1;
    }

    int rc = -1, fd = -1, locked = 0; /* 2. 무효 센티넬 초기화 */
    uint8_t *buf = NULL;

    if (pthread_mutex_lock(mu) != 0) { err_out->code = 2; goto cleanup; }
    locked = 1;

    if ((fd = open(path, O_RDONLY | O_CLOEXEC)) < 0) { err_out->code = 3; goto cleanup; }

    struct stat st;
    if (fstat(fd, &st) < 0 || st.st_size <= 0 || (size_t)st.st_size > max_sz) {
        errno = (st.st_size > (off_t)max_sz) ? EFBIG : EPROTO;
        err_out->code = 4; goto cleanup;
    }

    size_t sz = (size_t)st.st_size;
    if (!(buf = malloc(sz))) { errno = ENOMEM; err_out->code = 5; goto cleanup; }

    for (size_t got = 0; got < sz; ) {
        ssize_t n = read(fd, buf + got, sz - got);
        if (n < 0) { if (errno == EINTR) continue; err_out->code = 6; goto cleanup; }
        if (n == 0) { errno = EPROTO; err_out->code = 6; goto cleanup; }
        got += (size_t)n;
    }

    /* 3. Commit-at-the-End: 검증 완료 시점에만 소유권 원자적 이전 */
    *out_buf = buf; *out_len = sz;
    buf = NULL; rc = 0;

cleanup:
    {
        int saved = errno;
        if (rc < 0) err_out->sys_errno = saved;
        if (buf) free(buf);
        if (fd >= 0) close(fd);
        if (locked) pthread_mutex_unlock(mu);
        if (rc < 0 && saved != 0) errno = saved;
    }
    return rc;
}
```

이것으로 정수의 비트 표현과 메모리 레이아웃(`0.0`)에서 출발해 포인터 Provenance, 할당자 구조, ABI 경계, C11 메모리 순서, 그리고 커널 FD 수명과 단일 출구 `goto cleanup` 아키텍처(`10.0`)까지 C 언어 전 계층의 여정을 매듭지었습니다. C에서 개발자가 센티넬 초기화와 소유권 포인터 탈취(`buf = NULL`), 역순 해제 계단으로 직접 빚어내야 했던 이 수명 규율이, 다음 권 [`languages/cpp.md`](./cpp.md)에서는 어떻게 컴파일러의 스코프 결정론과 타입 시스템 안으로 승격되어 **RAII(Resource Acquisition Is Initialization)와 이동 시맨틱**이라는 제로 오버헤드 추상화로 완성되는지 이어서 확인하실 수 있습니다.

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **FD 3계층과 `O_CLOEXEC`** | `fork`/`dup2`는 2계층 OFD(오프셋·참조수)를 공유하며 `FD_CLOEXEC`는 1계층 FD별 슬롯에 귀속됨 | 타 스레드 `fork`+`exec`로 소켓이 유출되어 재기동 `EADDRINUSE` 발생, 미사용 파이프 쓰기 FD 잔존으로 `EOF` 영구 동결 | `O_CLOEXEC`/`SOCK_CLOEXEC` 원자적 생성, `dup2` 후 미사용 파이프 FD 전수 `close`, 자식 실패 시 `_exit(127)` 호출 |
| **`errno`와 정확 길이 I/O** | `errno`는 스레드 로컬 매크로이며 성공 시 `0`으로 초기화되지 않음. 스트림 I/O는 부분 전송·`EINTR`·`SIGPIPE` 수반 | 성공 후 잔류 `errno` 오판, 끊긴 소켓 `write` 시 `SIGPIPE` 즉사, 정리 중 `close`가 원래 `errno` 덮어씀 | `SIGPIPE` 전역 무시(`SIG_IGN`), `read_exact`/`write_exact` 루프 적용, 정리 진입 시 `saved_errno` 백업·복원 |
| **Async-Signal-Safety** | 시그널 핸들러가 유저 공간 임의 명령어(락 보유 구간 포함)에 끼어들어 동일 스레드에서 실행됨 | 핸들러 내 `printf`·`malloc`·`syslog` 호출 시 힙·`stdio` 비재귀 락 재획득 시도로 영구 자기 교착 발생 | 핸들러 내 `errno` 백업 후 `volatile sig_atomic_t` 세팅 또는 논블로킹 `Self-Pipe` 1바이트 `write`로 루프만 깨움 |
| **프레이밍과 비밀 `mlock`** | 바이트 스트림은 분할·연접 도착하며, 일반 힙은 인접 객체와 페이지를 공유하고 스왑·`-O2` DSE에 노출됨 | `0xFFFFFFFF` 길이 헤더·무개행 입력에 의한 OOM 폭주, 스왑·코어 덤프·`memset` 최적화 제거로 마스터 키 유출 | `malloc` 전 `MAX_FRAME_BYTES` 선검증, `SO_PEERCRED`/`LOCAL_PEERCRED` 검증, 익명 `mmap`+`mlock` 및 `volatile` 선소거 |
| **`goto cleanup`과 실패 원자성** | 스코프 소멸자가 없어 다단계 자원 획득 중 개별 조기 `return` 시 누수·미초기화 `fd`(`0`) 해제 참사 유발 | 표준 입력(`FD 0`) 오해제, 실패 시 호출자 출력 포인터 오염, `err_out == NULL` 전달 시 파서 에러 유실 | 센티넬 초기화(`-1`/`NULL`) + 역순 `cleanup:`, 끝단 `*out = buf; buf = NULL` 커밋, 진입부 대체 에러 슬롯 바인딩 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 다단 파이프라인에서 `dup2`로 입출력을 연결한 뒤에도 부모와 모든 자식이 원본 파이프 FD들을 전수 `close`해야 하는 이유는 무엇입니까?**
>   **A.** 커널 파이프의 `read()`는 해당 파이프 쓰기 끝 OFD의 참조 카운트가 완전히 `0`이 되어야만 `EOF`(`0`)를 반환하므로, 단 한 프로세스라도 미사용 쓰기 FD 사본을 열어 두면 소비자가 영원히 블록되기 때문입니다.
> * **Q. 자식 프로세스에서 `execvp` 실패 시 `exit(127)` 대신 반드시 `_exit(127)`을 호출해야 하는 이유는 무엇입니까?**
>   **A.** `fork()`로 복제된 유저 공간 `stdio`(`FILE*`) 버퍼가 자식에서 이중 플러시되고 부모의 `atexit` 핸들러가 실행되어 임시 파일이나 공유 자원을 파괴하는 참사를 막기 위해서입니다.
> * **Q. 시그널 핸들러 안에서 `printf`나 `malloc`을 호출하면 왜 단일 스레드인데도 데드락이 걸립니까?**
>   **A.** 메인 스레드가 `stdio`나 힙 할당자 내부의 비재귀 뮤텍스를 쥔 순간 시그널이 끼어들면, 핸들러가 이미 자기 스레드가 쥐고 있는 그 락을 다시 획득하려 대기하는 자기 교착(Self-Deadlock)에 빠지기 때문입니다.
> * **Q. 비밀 키 메모리를 파기할 때 왜 일반 `memset`이나 선행 `munlock` 대신 `volatile` 제로화 후 `munlock` 순서를 강제합니까?**
>   **A.** 일반 `memset`은 컴파일러 `-O2` Dead Store Elimination 최적화로 삭제될 수 있고, 제로화 전에 `munlock`을 먼저 호출하면 키가 지워지기 전 찰나에 OS가 평문 페이지를 스왑 디스크로 내보낼 수 있기 때문입니다.

---

## 부록 A. C UB·메모리·POSIX 함정 판독 퀴즈 및 하드닝·Sanitizer 플래그 치트시트

인터뷰 직전이나 코드 리뷰 시 아래 7개 코드를 먼저 눈으로 판독한 뒤 해설을 확인하십시오. 모든 코드는 C17 문법상 경고 없이 컴파일되지만, 최적화(`-O2`) 또는 프로덕션 경계 입력에서 치명적 오동작을 일으키는 실제 패턴입니다.

### A.1 실전 UB · 메모리 · 시스템 판독 퀴즈 (7문항)

**Q1. 부호 있는 승격과 `unsigned` 비교의 결합 (`0.7절`)**

```c
#include <stdbool.h>
#include <stddef.h>

bool has_room(int used, int total, size_t incoming) {
    return (total - used) >= incoming;
}
```

> **판독:** `used`가 비정상 경로로 `total`보다 커져 `total - used`가 `-1`이 되는 순간, 통상 산술 변환 규칙에 따라 `int`(`-1`)가 `size_t`(`SIZE_MAX`)로 변환되어 거의 모든 `incoming`에 대해 **`true`를 반환하는 버퍼 오버플로**가 터집니다. 항상 부호 없는 상태 불변식을 먼저 검증한 뒤 `incoming <= (size_t)(total - used)`로 비교해야 합니다.

**Q2. `-O2`에서 사라지는 오버플로 사후 검사 (`1.0절`, `3.6절`)**

```c
#include <limits.h>
#include <stdbool.h>

bool can_add_signed(int a, int b) {
    if (a > 0 && b > 0 && (a + b) < 0) {
        return false;
    }
    return true;
}
```

> **판독:** C17에서 부호 있는 정수(`int`) 덧셈 오버플로는 2의 보수 래핑이 아니라 **Undefined Behavior**입니다. 최적화 컴파일러(`-O2`)는 `a > 0 && b > 0`일 때 `a + b`가 음수가 되는 적법한 실행 경로는 절대 존재하지 않는다고 추론해 조건문 전체를 삭제하고 **무조건 `true`를 반환하는 기계어**를 생성합니다. 반드시 덧셈 전에 `b > INT_MAX - a`로 선행 검사해야 합니다.

**Q3. 구조체 `memcmp` 동등 비교의 배신 (`2.9절`)**

```c
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

struct PacketKey {
    uint8_t  type;   // 1B (+ 3B 내부 패딩)
    uint32_t seq_no; // 4B
};

bool same_key(uint8_t t, uint32_t s) {
    struct PacketKey a;
    a.type = t;
    a.seq_no = s;
    struct PacketKey b = { .type = t, .seq_no = s };
    return memcmp(&a, &b, sizeof(a)) == 0;
}
```

> **판독:** `b`는 지정 초기화자로 인해 3바이트 패딩이 `0`으로 채워지지만, `a`는 멤버별 개별 대입만 수행했으므로 스택의 쓰레기 바이트가 패딩 구간(`offset 1..3`)에 그대로 남습니다. 따라서 논리적 필드 값이 완전히 같아도 **`memcmp`가 `false`를 반환**할 수 있습니다. 구조체 동등 비교는 필드별로 수행하거나 생성 직후 `memset(&a, 0, sizeof(a))`로 패딩까지 초기화해야 합니다.

**Q4. 널 역참조 이후의 널 포인터 방어 코드 (`3.6절`)**

```c
#include <stddef.h>

int extract_tag_or_default(const int *pkt) {
    int tag = pkt[0];
    if (pkt == NULL) {
        return -1;
    }
    return tag;
}
```

> **판독:** 첫 줄 `pkt[0]` 역참조가 실행된 시점에 컴파일러는 "`pkt`가 `NULL`이었다면 이미 UB이므로 `pkt`는 절대 `NULL`이 아니다"라는 사실을 확정합니다. 그 결과 뒤따르는 `if (pkt == NULL)` 방어 분기는 Dead Code로 통째로 제거되어, `NULL` 인자 전달 시 `-1` 반환 대신 즉시 `SIGSEGV`(또는 인접 데이터 오염)로 이어집니다.

**Q5. 포인터 캐스팅 타입 퍼닝과 Strict Aliasing (`4.0절`)**

```c
#include <stdint.h>
#include <string.h>

uint32_t float_bits_ub(float f) {
    return *(const uint32_t *)&f; // UB: Strict Aliasing 위반!
}

uint32_t float_bits_safe(float f) {
    uint32_t out = 0;
    memcpy(&out, &f, sizeof(out)); // 합법: 단일 레지스터 이동 명령으로 최적화됨
    return out;
}
```

> **판독:** `float` 객체를 `uint32_t *` 포인터로 캐스팅해 읽는 `float_bits_ub`는 유효 타입 규칙 위반(UB)이라 인라이닝 시 이전 `float` 쓰기 명령과 순서가 뒤집혀 낡은 레지스터 값을 읽을 수 있습니다. 반면 `float_bits_safe`의 `memcpy`는 표준 합법 경로이며 현대 Clang/GCC에서 함수 호출 없이 단일 레지스터 이동(`fmov`/`movd`) 1줄로 컴파일됩니다.

**Q6. 자기 별칭(Self-Aliasing) 슬롯 교체 시 Use-After-Free (`4.7절`, `5.7절`)**

```c
#include <stdlib.h>
#include <string.h>

struct Slot {
    char  *data;
    size_t len;
};

int slot_replace_buggy(struct Slot *s, const char *src, size_t n) {
    free(s->data);
    s->data = (char *)malloc(n);
    if (s->data == NULL) return -1;
    memcpy(s->data, src, n);
    s->len = n;
    return 0;
}
```

> **판독:** 두 가지 치명적 결함이 겹쳐 있습니다. 첫째, 호출자가 `slot_replace_buggy(s, s->data + 2, 4)`처럼 기존 버퍼의 부분 슬라이스를 `src`로 넘기면 첫 줄 `free(s->data)` 직후 `memcpy`가 해제된 메모리를 읽는 **Use-After-Free**가 터집니다. 둘째, `malloc`이 실패하면 기존 데이터까지 이미 날아간 뒤 `s->data == NULL`이지만 `s->len`은 옛 길이를 가리키는 불일치 상태가 됩니다. 반드시 새 버퍼 할당 + `memcpy` 복사를 먼저 완료한 뒤에 기존 `s->data`를 해제(**Copy-Before-Free**)해야 합니다.

**Q7. 파이프라인 자식 생성 후 부모의 `waitpid` 영구 정지 (`8.8절`)**

```c
#define _POSIX_C_SOURCE 200809L
#include <sys/wait.h>
#include <unistd.h>

int pipe_hang_demo(void) {
    int pfd[2];
    if (pipe(pfd) == -1) return -1;

    pid_t reader = fork();
    if (reader == 0) {
        char buf[64];
        close(pfd[1]);
        while (read(pfd[0], buf, sizeof(buf)) > 0) {}
        _exit(0);
    }
    // 부모가 pfd[1](쓰기 끝)을 닫지 않은 채 곧장 자식 종료를 대기!
    close(pfd[0]);
    waitpid(reader, NULL, 0);
    close(pfd[1]);
    return 0;
}
```

> **판독:** 커널 파이프의 `read()`가 `0`(`EOF`)을 반환하려면 시스템 전체에서 해당 파이프의 쓰기 디스크립터(`pfd[1]`) 참조 카운트가 `0`이 되어야 합니다. 자식이 자기 `pfd[1]`을 닫았더라도 **부모 프로세스가 `pfd[1]`을 열어둔 채 `waitpid`에 진입**했으므로, 자식은 영원히 `read`에서 깨어나지 못하고 부모는 영원히 `waitpid`에서 깨어나지 못하는 데드락(Hang)에 빠집니다. `waitpid` 호출 전에 반드시 부모의 `close(pfd[1])`이 선행되어야 합니다.

---

### A.2 프로덕션 C 빌드 하드닝 및 Sanitizer 플래그 치트시트

| 목적 구분 | 권장 컴파일·링커 플래그 (Clang / GCC) | 포착·차단하는 결함 | 운영 배포 적용 여부 |
| :--- | :--- | :--- | :--- |
| **정적 경고 극대화** | `-std=c17 -Wall -Wextra -Wconversion -Wsign-conversion -Wshadow -Wstrict-prototypes -Werror` | 암시적 부호 변환(`signed ↔ unsigned`), 변수 섀도잉, 구식 무인자 원형(`int f()`) 오용 | **전 구간 필수** (CI 빌드 게이트) |
| **스택·포맷·RELRO 하드닝** | `-fstack-protector-strong -D_FORTIFY_SOURCE=2 -Wformat -Wformat-security -fPIE -pie` (+ Linux `-Wl,-z,relro,-z,now`) | 스택 버퍼 오버플로, 포맷 스트링 공격, GOT 덮어쓰기, 고정 주소 ROP ([`05-security-and-sandboxing.md`](../cs/systems/05-security-and-sandboxing.md#memory-corruption-canary-nx-aslr) `0.0`절) | **프로덕션 기본 활성화** |
| **AddressSanitizer + Leak** | `-fsanitize=address,leak -fno-omit-frame-pointer -g -O1` | Heap/Stack/Global OOB, Use-After-Free, Double-Free, 메모리 누수 (`~2x` 속도·메모리 오버헤드) | **테스트 · 퍼징 · 스테이징 필수** |
| **UndefinedBehaviorSanitizer** | `-fsanitize=undefined -fno-sanitize-recover=all -g -O1` | 부호 있는 오버플로, 비정렬 포인터 역참조, 잘못된 시프트, `NULL` 역참조 즉시 중단 | **테스트 · 퍼징 필수** (경량 트랩 모드는 운영 가능) |
| **ThreadSanitizer** | `-fsanitize=thread -g -O1` (ASan과 동시 사용 불가, 별도 타깃 분리) | 비원자 공유 메모리 동시 읽기/쓰기 데이터 레이스, 잠금 순서 역전(Lock-Order Inversion) | **멀티스레드 통합 테스트 필수** |
