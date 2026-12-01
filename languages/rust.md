# Rust 인터뷰·실무 가이드북

이 문서는 시스템·백엔드·보안 엔지니어의 기술 인터뷰, 코드 리뷰, 프로덕션 장애 대응을 위한 **선형 가이드북**입니다. 출발선은 "[`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md) 등 `cs/systems/` 시리즈의 하드웨어·커널 기저와 C/C++의 수동 메모리·RAII·`vptr` 모델([`languages/c.md`](./c.md) · [`languages/cpp.md`](./cpp.md)), 그리고 [`languages/js-ts.md`](./js-ts.md)의 비동기·타입 모델을 읽은 개발자"이며, 소유권·타입·에러 경계(구획 1~4) → 비동기 `Future` 상태 머신과 Tokio 런타임(구획 5~6) → 메모리 보안·`unsafe` 건전성·FFI 경계(구획 7) 순으로 앞 절이 뒤 절의 필연적인 선행 조건이 됩니다.

## 이 문서의 사용법

- **적용 언어 배정 근거:** Affine 이동 시맨틱, 대여 검사기(NLL), `Future`/`Pin` 상태 머신, `Drop` 메모리 소거와 `unsafe` 건전성 계약을 언어 규칙 그대로 검증하기 위해 **Rust (2021 Edition)**를 적용합니다.
- **선행·프레임워크 경계:** 이 문서는 Rust 언어의 메모리 모델, 타입 시스템, 비동기 상태 머신, 런타임·보안 불변식에 집중합니다. CPU 캐시 일관성(MESI)·가상메모리·Futex/CAS([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md)), WAL·LSM([`02-storage-and-data-pipelines.md`](../cs/systems/02-storage-and-data-pipelines.md)), AEAD/KMS([`05-security-and-sandboxing.md`](../cs/systems/05-security-and-sandboxing.md)) 등 기커버 주제는 해당 시스템 단권의 절 참조로만 연결하며, 웹·DB 프레임워크(Axum, SQLx 등)는 언어 원리가 프로덕션 코드에서 어떻게 발현되는지 보여주는 최소 사례로만 인용합니다.
- **심화 절:** 제목에 `[심화]`가 붙은 절(`3.0`, `7.2`)은 첫 독해 시 건너뛰어도 이후 구획을 따라가는 데 지장이 없습니다.
- **버전 한정:** 본문의 예제 코드는 `Rust 2021 Edition`(`rustc 1.79~1.97+`, 인라인 `const { ... }` 및 RPITIT 안정화 기준)과 `Tokio 1.x`를 기준으로 컴파일 검증되었으며, `Rust 2024 Edition`에서는 외부 ABI 블록과 심볼 속성에 `unsafe extern "C"`·`#[unsafe(no_mangle)]` 명시가 강제됩니다.
- **읽는 법:** 시간이 부족할 때는 각 구획 말미의 `10초 치트시트 & 면접 방어선`과 문서 끝 `부록 A`(대여 검사기 · `Pin` · `select!` 취소 안전성 판정 퀴즈)만 모아 읽어도 핵심 방어선을 빠르게 복기할 수 있습니다.

## 목차

- Part 1. 소유권·대여 검사기와 타입·에러·데이터 경계 설계
  - 구획 1. 소유권·이동(Move) 시맨틱, Aliasing XOR Mutability, NLL 생애주기 (`0.0 → 1.4`)
    - [`0.0` [Bridge 0] C 수동 해제와 C++ 이동 생성자 너머: 왜 Affine 이동(Move) 시맨틱이 도출되는가](#affine-move-semantics-and-ownership)
    - [`0.3` Aliasing XOR Mutability와 LLVM `noalias`: 공유 참조(`&T`)와 배타 참조(`&mut T`)의 불변식](#aliasing-xor-mutability-and-noalias)
    - [`0.6` 어휘적 블록에서 제어 흐름 그래프(CFG)로: NLL(Non-Lexical Lifetimes), 재차용(`&mut *tx`), `Drop` 롤백 가드](#nll-cfg-reborrow-and-drop-guard)
    - [`1.0` 구조체 분할 대여(Split Borrows)와 슬라이스 분리(`split_at_mut`), 그리고 방어적 `.clone()` 제거(`mem::take` / `mem::replace`)](#split-borrows-and-mem-take-replace)
    - [`1.4` 포인터 사슬 없는 자기 완결 자료구조: `Vec` 인덱스 아레나와 `free_indices` 슬롯 재사용](#vec-index-arena-without-pointer-cycles)
  - 구획 2. 내부 가변성, 스레드 안전성 마커(`Send`/`Sync`), 영크기 타입 상태(Typestate) (`1.6 → 3.0`)
    - [`1.6` [Bridge 1] 정적 대여 검사의 예외 창구: 왜 `UnsafeCell<T>`만이 `&T` 내부 변이를 허용하는가](#unsafe-cell-interior-mutability-boundary)
    - [`2.0` 단일 스레드 내부 가변성: `Cell<T>` 값 교체 vs `RefCell<T>` 런타임 대여 카운터와 재진입 패닉](#cell-vs-refcell-runtime-borrow-panic)
    - [`2.3` 멀티스레드 데이터 결속 락: `Mutex`/`RwLock` Poisoning 메커니즘과 최소 임계 스코프](#mutex-rwlock-poisoning-and-lock-scope)
    - [`2.6` 스레드 경계의 정적 증명: `Send`/`Sync` 자동 트레잇과 `Rc<T>` vs `Arc<T>`(`Weak<T>`)](#send-sync-markers-and-rc-vs-arc)
    - [`3.0` [심화] 0바이트 마커의 정적 통제: `PhantomData<T>` 변성(Variance) 제어와 Typestate 상태 머신](#phantom-data-variance-and-typestate)
  - 구획 3. 정적·동적 다형성(`dyn Trait`), 고아 규칙, 메모리 레이아웃과 `Cow` (`3.2 → 4.4`)
    - [`3.2` [Bridge 2] C++ 객체 내장 `vptr`에서 Rust 분리형 Fat Pointer로: 데이터와 행동의 직교 분리](#rust-fat-pointer-vs-cpp-vptr)
    - [`3.5` 단형화(`impl Trait` / 제네릭) vs `dyn Trait` Fat Pointer(`16B`)와 Object Safety 규칙](#monomorphization-vs-dyn-trait-object-safety)
    - [`3.8` 크레이트 간 일관성(Coherence): Orphan Rule(고아 규칙)과 Newtype 도메인 격리](#coherence-orphan-rule-and-newtype)
    - [`4.1` 메모리 배치와 ABI 통제: `#[repr(Rust)]` 니치 최적화 vs `#[repr(C)]` vs `#[repr(transparent)]`](#repr-rust-niche-repr-c-transparent)
    - [`4.4` 읽기 경로 Zero-Copy와 쓰기 시점 복제: `AsRef`/`Borrow` 경계와 `Cow<'a, B>`](#asref-borrow-and-cow-zero-copy)
  - 구획 4. 대수적 에러 계층, 정수·형변환·UTF-8 안전성, 직렬화 신뢰 경계 (`4.6 → 5.8`)
    - [`4.6` [Bridge 3] 무시되는 에러 코드(C)와 숨겨진 예외 경로(C++/JS)를 넘어서: `Result<T, E>`와 `panic!`의 경계](#result-vs-panic-boundary)
    - [`4.9` 라이브러리 `thiserror` 구조화 열거형 vs 애플리케이션 `anyhow` 컨텍스트 체인](#thiserror-library-vs-anyhow-application)
    - [`5.2` 빌드 프로필에 따른 두 얼굴: 정수 오버플로 Release Wrapping과 `checked_` / `saturating_` / `wrapping_`](#integer-overflow-release-wrapping-checked)
    - [`5.5` `as` 캐스팅의 묵시적 절단·부호 반전 차단(`TryFrom`)과 UTF-8 바이트 슬라이싱 패닉 방어](#try-from-casts-and-utf8-slice-safety)
    - [`5.8` 직렬화 신뢰 경계: `serde` 태그 분기(`untagged` 백트래킹 함정)와 `deny_unknown_fields` 호환성 트레이드오프](#serde-trust-boundary-and-untagged-pitfalls)
- Part 2. 비동기 상태 머신(`Future` · `Pin`)과 Tokio 런타임 엔지니어링
  - 구획 5. Poll 기반 지연 `Future` 상태 머신, `Waker` 계약, 자기참조 프레임과 `Pin` (`6.0 → 7.2`)
    - [`6.0` [Bridge 4] JS Eager `Promise`에서 Rust Zero-Cost Pull `Future`로: `.await`는 어떤 상태 머신으로 컴파일되는가](#pull-future-state-machine-compilation)
    - [`6.3` `Future::poll`과 `Waker` 깨움 계약: Lost Wakeup(영구 행)과 Spurious Wakeup(CPU 100%) 방어](#future-poll-waker-lost-and-spurious-wakeup)
    - [`6.6` 자기참조(Self-Referential) 비동기 프레임과 `Pin<P>` / `Unpin`의 메모리 고정 불변식](#self-referential-futures-and-pin-unpin)
    - [`6.9` `.await` 경계의 `Send` 전파와 락 수명: `std::sync::MutexGuard` 보유 금지와 `tokio::sync::Mutex`(`lock_owned`)](#send-across-await-and-tokio-mutex)
    - [`7.2` [심화] 트레잇 내 비동기 디스패치: 정적 RPITIT(`async fn`) vs 동적 `BoxFuture`(`async-trait`)](#async-trait-rpitit-vs-box-future)
  - 구획 6. Tokio 협력적 스케줄링, `select!` 취소 안전성, 배압과 구조적 종료 (`7.4 → 8.6`)
    - [`7.4` [Bridge 5] 커널 선점 스레드에서 M:N Work-Stealing 협력적 실행기로: Tokio 런타임 내부 토폴로지](#tokio-work-stealing-runtime-topology)
    - [`7.7` 협력적 예산(Coop Budget)의 사각지대와 워커 기아(Starvation): `spawn_blocking` vs `rayon` 격리](#coop-budget-spawn-blocking-and-rayon)
    - [`8.0` `tokio::select!` 패배 분기 즉시 드롭과 Cancellation Safety(취소 안전성) 판정](#tokio-select-and-cancellation-safety)
    - [`8.3` 비동기 배압(Backpressure)과 동시성 상한: Bounded `mpsc` 2단계 `reserve()`, `Semaphore` 지연 팩토리, `unbounded` OOM 차단](#bounded-mpsc-reserve-and-semaphore-backpressure)
    - [`8.6` 구조적 동시성과 우아한 종료(Graceful Shutdown): `JoinSet` 수명 귀속과 `CancellationToken` 드레이닝](#joinset-and-cancellation-token-shutdown)
- Part 3. 시스템·암호 메모리 보안, `unsafe` 건전성 증명, FFI 경계
  - 구획 7. 비밀 메모리 소거, 상수 시간 연산, `unsafe`/Miri 불변식, 파서·FFI 방어 (`8.8 → 10.0`)
    - [`8.8` [Bridge 6] 메모리 안전성(Memory Safety) 너머의 위협 모델: Safe Rust가 보장하지 않는 6가지 경계](#beyond-memory-safety-threat-model)
    - [`9.0` `Drop` 실행이 보장되지 않는 경로(`mem::forget` · `Rc` 순환 · `panic=abort`)와 Leakpocalypse의 교훈](#drop-not-guaranteed-forget-cycle-abort)
    - [`9.2` 비밀 데이터의 물리적 수명: Dead Store Elimination과 `zeroize`, Move 스택 사본(`SecretBox`), 일회성 Affine 논스](#secret-zeroize-dse-and-affine-nonce)
    - [`9.5` 마이크로아키텍처 타이밍 부채널 방어: 조기 종료·분기 예측·캐시 인덱싱 차단과 `subtle::Choice` / `cmov`](#constant-time-subtle-cmov-side-channel)
    - [`9.8` `unsafe` 건전성(Soundness) 계약(`// SAFETY:`), `MaybeUninit`, 그리고 Miri(Stacked/Tree Borrows) UB 검증](#unsafe-soundness-maybeuninit-and-miri)
    - [`10.0` 비신뢰 경계의 마침표: 파서 Allocation Bomb·퍼징(`cargo-fuzz`)과 C FFI(`catch_unwind` · 할당자 대칭) 규약](#parser-allocation-bomb-fuzzing-and-ffi)
- 부록 A. 대여 검사기 · `Pin` · `select!` 취소 안전성 판정 퀴즈 (인터뷰 직전 스캔용)

---

# Part 1. 소유권·대여 검사기와 타입·에러·데이터 경계 설계

## 구획 1. 소유권·이동(Move) 시맨틱, Aliasing XOR Mutability, NLL 생애주기 (`0.0 → 1.4`)

---

<a id="affine-move-semantics-and-ownership"></a>
### `0.0` [Bridge 0] C 수동 해제와 C++ 이동 생성자 너머: 왜 Affine 이동(Move) 시맨틱이 도출되는가

가비지 컬렉터(GC)의 Stop-The-World 지연 없이 하드웨어 메모리 계층([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#latency-hierarchy-and-ilp) `0.0절·2.0절` 참조) 위에서 결정론적으로 힙 자원을 회수하려는 시도는 세 단계의 진화를 거쳤습니다. Rust의 소유권(Ownership)과 이동(Move) 시맨틱은 임의의 제약이 아니라, C의 수동 수명 관리와 C++ 이동 생성자가 런타임에서 걷어내지 못한 두 가지 구조적 결함을 컴파일 타임에 소거한 결과입니다.

첫 세대인 C([`languages/c.md`](./c.md) `5.4`, `6.5` 참조)에서는 `malloc`이 반환한 주소를 여러 포인터에 제한 없이 복사할 수 있으며, 타입 자체에 최종 해제 책임자가 기록되지 않습니다. 그 결과 해제 누락은 메모리 누수로, 에러 정리 분기에서의 중복 `free`는 할당자 Free List 오염(Double-Free)으로, 해제 후 남은 별칭 포인터 역참조는 Use-After-Free(UAF)로 이어집니다.

두 번째 세대인 C++([`languages/cpp.md`](./cpp.md) `1.6`, `2.2` 참조)은 스코프 이탈 시 소멸자(`~T()`)를 자동 실행하는 **RAII**와 C++11 `std::move`로 수동 해제 누락을 줄였으나, 여전히 두 가지 근본 한계가 남았습니다.

1. **암묵적 깊은 복사 기본값:** `auto b = a;` 대입과 값 전달이 기본적으로 복사 생성자를 호출하므로, `std::move`나 `const T&` 표기를 한 곳만 빠뜨려도 대용량 힙 버퍼 전체가 암묵적으로 복제됩니다.
2. **비파괴적 이동(Non-destructive Move)과 빈 껍데기 객체:** `auto b = std::move(a);` 이후에도 원본 변수 `a`는 스코프 끝까지 살아남아 소멸자(`~T()`)가 반드시 호출됩니다. 따라서 이동 생성자는 원본 포인터를 `nullptr`로 비워 **'유효하지만 미지정인 빈 껍데기(Valid but Unspecified State)'**로 남겨야 하며, 소멸자마다 런타임 `if (ptr != nullptr)` 분기가 강제되고 이동된 객체(`moved-from`)를 다시 역참조하는 논리적 UAF를 컴파일러가 막지 못합니다.

Rust는 모든 값을 **최대 1회(At Most Once)**만 소비할 수 있는 **Affine Type 시스템**과 **파괴적 이동(Destructive Move)**을 기본 대입 규칙으로 고정해 이를 해결했습니다. `64bit` 기준 `String`이나 `Vec<u8>`은 스택에 `(ptr, len, cap)` 3워드(**`24B` 헤더**)만 두고 실제 버퍼는 힙에 단일 소유권으로 보유합니다([`languages/js-ts.md`](./js-ts.md) `0.0`의 암묵적 참조 공유와 대조됩니다). `let s2 = s1;` 실행 시 런타임에는 스택 `24B` 헤더의 얕은 비트 단위 `memcpy`만 일어나며 원본을 `null`로 덮어쓰지도 않습니다. 대신 컴파일러가 즉시 `s1` 바인딩을 **미초기화 상태**로 전환해 이후 접근을 컴파일 에러로 차단하고, 스코프 끝에서도 최종 소유자 `s2`에만 단일 `Drop`을 생성합니다(조건부 분기 이동 시에만 컴파일러가 스택에 `1B` 드롭 플래그를 자동 삽입합니다).

반면 정수(`i32`, `usize`), 부울(`bool`), 공유 참조(`&T`)처럼 해제할 외부 자원이 없는 순수 비트 값에만 명시적 `Copy` 마커 구현을 허용하며, **`Drop`과 `Copy`의 동시 구현을 문법 수준에서 금지**해 Double-Free 가능성을 차단합니다.

```rust
use std::mem::size_of;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct PacketMeta {
    pub seq: u64,
    pub flags: u16,
}

// 힙 자원을 정리하는 Drop 구현 타입은 Copy를 절대 구현할 수 없음 (상호 배타적)
// ❌ 컴파일 에러: #[derive(Clone, Copy)] -> Copy may not be implemented for this type
pub struct FrameBuffer {
    raw: Vec<u8>, // 64-bit 스택에 (ptr, len, cap) 24B 헤더만 배치
}

impl FrameBuffer {
    pub fn with_payload(data: &[u8]) -> Self {
        Self { raw: data.to_vec() }
    }
    pub fn as_bytes(&self) -> &[u8] {
        &self.raw
    }
}

impl Drop for FrameBuffer {
    fn drop(&mut self) {
        // 최종 소유자 스코프 끝에서 단 1회만 호출됨 (런타임 null 검사 불필요)
    }
}

pub fn verify_affine_move_semantics() -> usize {
    assert_eq!(size_of::<String>(), 24); // ptr(8B) + len(8B) + cap(8B)

    let meta_a = PacketMeta { seq: 1, flags: 0x02 };
    let meta_b = meta_a; // Copy: 비트 복사 후 meta_a도 그대로 유효
    assert_eq!(meta_a.seq, meta_b.seq);

    let frame_a = FrameBuffer::with_payload(b"PING");
    let frame_b = frame_a; // Move: 24B 헤더 얕은 복사 후 frame_a 바인딩 즉시 무효화
    // ❌ 컴파일 에러: let _ = frame_a.as_bytes(); // borrow of moved value: `frame_a`

    frame_b.as_bytes().len()
}
```

---

<a id="aliasing-xor-mutability-and-noalias"></a>
### `0.3` Aliasing XOR Mutability와 LLVM `noalias`: 공유 참조(`&T`)와 배타 참조(`&mut T`)의 불변식

`0.0`의 파괴적 이동만 있다면 읽기 전용 보조 함수를 호출할 때마다 소유권을 넘기고 다시 반환받아야 합니다. 소유권 이전 없이 임시 접근권만 빌려주는 장치가 **대여(Borrowing)**이며, Rust 대여 검사기는 모든 참조에 **Aliasing XOR Mutability(별칭과 가변성의 배타적 분리)**라는 단일 불변식을 강제합니다.

- **다수의 공유 참조(`&T`):** 참조 별칭(Alias)을 몇 개든 복제(`Copy`)할 수 있으나 내부 변이는 금지됩니다(내부 가변성 타입 제외).
- **단 하나의 배타 참조(`&mut T`):** 값을 변이할 수 있으나 활성 구간 동안 다른 `&mut T`는 물론 `&T`조차 공존할 수 없는 **유일 배타 참조(Unique Reference)**입니다.

런타임 `RwLock`의 '다중 리더 XOR 단일 라이터' 규칙을 비용 `0`의 컴파일 타임 증명으로 치환한 이 공리는 두 가지 시스템 장애와 한 가지 컴파일러 최적화 장벽을 동시에 해결합니다.

첫째, **단일 스레드 반복자·포인터 무효화(Iterator Invalidation)를 차단**합니다. [`languages/cpp.md`](./cpp.md)(`8.2`절)에서 `std::vector<int> buf`의 원소 참조 `const int& head = buf[0];`를 쥔 채 `buf.push_back(99);`를 호출하면, 용량(`capacity`) 초과 시 새 힙 버퍼 재할당과 기존 버퍼 해제가 일어나 `head`가 Dangling Reference(UAF)로 전락합니다. Rust에서는 `let head = &buf[0];`가 `buf`를 공유 대여하는 동안 `buf.push(99)`의 배타 대여(`&mut buf`)를 거부합니다. 런타임에 여유 `capacity`가 남아 있어도 시그니처(`push(&mut self, ...)`) 계약만으로 재할당 위험 경로를 정적으로 봉쇄합니다.

둘째, **멀티스레드 데이터 레이스(Data Race) 성립 조건을 와해**합니다. 데이터 레이스는 동일 메모리에 대한 ① 둘 이상의 별칭(Aliasing), ② 최소 한쪽의 쓰기(Mutability), ③ 비동기화 접근이 겹쳐야 성립합니다. Safe Rust는 Aliasing과 Mutability의 동시 성립 자체를 금지하므로 구획 2(`2.6`절)의 `Send`/`Sync` 경계와 맞물려 데이터 레이스를 컴파일 타임에 배제합니다.

셋째, **LLVM 백엔드에 `noalias` 최적화 자격을 자동 부여**합니다. C([`languages/c.md`](./c.md) `4.7` 참조)에서 `void scale_add(uint64_t *out, const uint64_t *factor, size_t n)`을 컴파일할 때, 컴파일러는 `out`과 `factor`가 같은 주소를 가리킬 가능성을 배제할 수 없어 매 쓰기 직후 `*factor`를 메모리에서 반복 재로드(Reload)해야 하며 벡터화도 제약됩니다. C의 수동 `restrict`는 위반 시 즉시 미정의 동작(UB)을 일으키지만, `rustc`는 검증을 마친 `&mut T`와 `&T`에 LLVM **`noalias` 속성**을 안전하게 자동 부착하여 루프 불변 값 레지스터 캐싱(Hoisting)과 불필요한 재로드 제거를 수행합니다.

```rust
pub fn append_first_element_safely(packets: &mut Vec<u32>) {
    if packets.is_empty() {
        return;
    }

    let first_ref: &u32 = &packets[0]; // packets 공유 대여 시작
    // ❌ 컴파일 에러: packets.push(*first_ref);
    // -> push(&mut self)가 힙 재할당 시 first_ref를 무효화할 수 있으므로 배타 대여 거부

    let first_val: u32 = *first_ref; // Copy 값 추출 직후 first_ref 대여 종료
    packets.push(first_val);
}

// LLVM `noalias`: `out: &mut [u64]`와 `factor: &u64`의 비중첩이 정적으로 증명되어
// `*factor`를 레지스터에 1회만 적재한 채 루프 내 메모리 재로드를 생략함
pub fn scale_accumulate(out: &mut [u64], factor: &u64) {
    for slot in out.iter_mut() {
        *slot = slot.wrapping_add(*factor);
    }
}
```

---

<a id="nll-cfg-reborrow-and-drop-guard"></a>
### `0.6` 어휘적 블록에서 제어 흐름 그래프(CFG)로: NLL(Non-Lexical Lifetimes), 재차용(`&mut *tx`), `Drop` 롤백 가드

`0.3`의 배타 규칙이 중괄호(`{ ... }`) 끝까지 경직되게 유지된다면 참조를 다 읽은 뒤에도 인위적인 내부 블록을 계속 열어야 합니다. 이를 해결하기 위해 Rust 2018부터 도입된 정밀 수명 모델이 **NLL(Non-Lexical Lifetimes)**입니다.

현대 `rustc`는 AST를 **MIR(Mid-level Intermediate Representation)** 제어 흐름 그래프(CFG)로 낮춘 뒤 역방향 활성도 분석(Liveness Analysis)을 수행합니다. NLL에서 참조의 대여 수명은 선언된 블록 끝(`}`)이 아니라 **CFG 경로상 해당 참조가 마지막으로 실제 사용되는 지점(Last Use)**에서 즉시 종료됩니다. (단, `&mut self` 메서드가 반환한 `Option<&V>`를 `Some` 분기에서 그대로 리턴하고 `None` 분기에서 다시 `self`를 가변 수정하는 조건부 반환 패턴은 현행 NLL이 함수 시그니처 수명에 묶여 보수적으로 거부하는 경계 사례이며, 차세대 Polonius 분석기 대상이므로 실무에서는 `HashMap::entry` API로 처리합니다.)

여기서 **수명 표기(`'a`)**에 대한 흔한 오해도 바로잡아야 합니다. `fn parse_token<'a>(raw: &'a str) -> &'a str`의 `'a`는 객체의 물리적 해제 시점을 늦추는 런타임 장치가 아닙니다(컴파일 후 바이너리에서는 완전히 소거됩니다). `'a`는 **"반환 참조의 유효 구간이 입력 참조 `raw`의 유효 구간을 벗어날 수 없다(Outlives)"**는 포함 관계를 호출부와 피호출부 사이에서 검증하는 정적 계약입니다.

실무 트랜잭션 코드에서 이 시간 축 규칙과 결합되는 핵심 기법이 **재차용(Reborrowing, `&mut *tx`)**과 **`Drop` 롤백 가드**입니다. 공유 참조(`&T`)와 달리 **배타 참조(`&mut T`)는 유일성 보장을 위해 `Copy`가 아닙니다.** 그럼에도 `&mut` 참조를 여러 함수에 반복 전달할 수 있는 이유는, 컴파일러가 원본 `'a`보다 짧은 수명 `'b`(`'a: 'b`)의 파생 참조 `&'b mut *orig`를 넘기고 `'b` 동안만 원본을 일시 동결(Suspend)하는 **재차용**을 수행하기 때문입니다.

그런데 SQLx의 `Transaction<'_, Postgres>`처럼 내부 커넥션에 대해 `DerefMut`을 구현한 래퍼 구조체를 제네릭 실행자 함수에 루프마다 넘기면, 암묵적 재차용이 발동하지 않아 첫 반복에서 `tx` 자체가 이동(`Move`)되어 버립니다. 이때 **`&mut *tx`**를 명시하면 `DerefMut::deref_mut`가 노출한 내부 커넥션(`&mut DbConn`)만 매 회차 짧게 재차용되므로, `tx` 소유권을 유지한 채 루프의 모든 쿼리를 단일 트랜잭션에 묶을 수 있습니다. 나아가 루프 도중 재고 부족 등으로 `?` 조기 반환이 발생해 `tx.commit()` 호출 전에 스코프를 이탈하면, [`languages/c.md`](./c.md) `10.0`의 수동 `goto cleanup` 없이도 `Drop::drop`이 자동 실행되어 미커밋 변경분을 즉시 롤백합니다.

```rust
use std::ops::{Deref, DerefMut};

pub struct DbConn {
    executed_log: Vec<String>,
    rolled_back: bool,
}

pub struct TxGuard<'conn> {
    conn: &'conn mut DbConn,
    committed: bool,
}

impl<'conn> TxGuard<'conn> {
    pub fn begin(conn: &'conn mut DbConn) -> Self {
        conn.rolled_back = false;
        Self { conn, committed: false }
    }
    pub fn commit(mut self) {
        self.committed = true; // self를 값으로 소비하여 중복 커밋/사용 차단
    }
}

impl Deref for TxGuard<'_> {
    type Target = DbConn;
    fn deref(&self) -> &Self::Target { self.conn }
}

impl DerefMut for TxGuard<'_> {
    fn deref_mut(&mut self) -> &mut Self::Target { self.conn }
}

impl Drop for TxGuard<'_> {
    fn drop(&mut self) {
        if !self.committed {
            self.conn.executed_log.clear();
            self.conn.rolled_back = true; // commit 전 조기 `?` 이탈 시 자동 롤백
        }
    }
}

fn execute_reserve(conn: &mut DbConn, sku: &str, qty: u32) -> Result<(), &'static str> {
    if qty == 0 || qty > 100 {
        return Err("invalid stock quantity");
    }
    conn.executed_log.push(format!("RESERVE {sku}:{qty}"));
    Ok(())
}

pub fn reserve_order_items(conn: &mut DbConn, items: &[(&str, u32)]) -> Result<usize, &'static str> {
    let mut tx = TxGuard::begin(conn);
    for &(sku, qty) in items {
        // `&mut *tx`: DerefMut으로 내부 DbConn만 단기 재차용해 tx 소유권 이동 방지
        execute_reserve(&mut *tx, sku, qty)?;
    }
    let count = tx.executed_log.len(); // NLL: 불변 대여가 이 줄에서 즉시 끝나 commit 이동 허용
    tx.commit();
    Ok(count)
}
```

---

<a id="split-borrows-and-mem-take-replace"></a>
### `1.0` 구조체 분할 대여(Split Borrows)와 슬라이스 분리(`split_at_mut`), 그리고 방어적 `.clone()` 제거(`mem::take` / `mem::replace`)

`0.6`이 **시간 축**에서 대여 구간을 쪼갰다면, 네트워크 코덱·파서·상태 머신에서는 **공간 축**에서 하나의 복합 객체 내 서로 다른 두 영역을 **동시에 가변 대여**해야 합니다. 이때 컴파일러가 정적으로 증명할 수 있는 경계와 표준 API의 도움을 받아야 하는 경계가 나뉩니다.

첫째, **구조체 분할 대여(Split Borrows)와 `&mut self` 전체 잠금 충돌**입니다. MIR 대여 검사기는 구조체 필드의 투영 경로(`Place`)를 개별 추적하므로, 메모리가 겹치지 않는 서로 다른 필드(`&self.dictionary`와 `&mut self.staging_batch`)를 한 함수 안에서 동시에 대여하는 분할 대여를 허용합니다. 그러나 이를 `fn dict_view(&self) -> &[u8]` 같은 **메서드로 추출하는 순간 컴파일이 깨집니다.** 컴파일러는 캡슐화 경계 유지를 위해 메서드 본문 내부를 역추적하지 않고 오직 시그니처(`&self`, `&mut self`)만으로 **구조체 전체**가 대여된 것으로 판정하기 때문입니다. 이 충돌은 ① 필요한 필드 참조만 인자로 따로 받는 보조 함수로 분리하거나, ② 큰 구조체를 역할별 서브 구조체·뷰 구조체(View Struct)로 분해해 해결합니다.

둘째, **슬라이스의 런타임 인덱스 한계와 `split_at_mut` 캡슐화**입니다. 구조체 필드와 달리 연속 슬라이스(`&mut [u8]`)에서 `&mut packet[..4]`와 `&mut packet[4..]`를 동시에 잡으면 거부됩니다. 슬라이스 인덱스는 런타임 값이므로 대여 검사기가 두 구간의 비중첩을 산술 증명하지 못하기 때문입니다. 이때 직접 `unsafe` 포인터를 쓰는 대신 표준 **`slice::split_at_mut(mid)`**를 호출하면, 내부에서 `mid <= len` 경계 검사를 단 1회 수행한 뒤 검증된 최소 `unsafe` 블록(`from_raw_parts_mut`)으로 안전한 두 배타 슬라이스 `(&mut [T], &mut [T])`를 반환해 제로카피 동시 변이를 달성합니다.

셋째, **방어적 `.clone()` 제거와 `std::mem::take` / `std::mem::replace`**입니다. `&mut self` 뒤의 필드를 밖으로 꺼낼 수 없다는 에러 앞에서 무분별하게 `.clone()`을 호출하면 핫 패스마다 힙 할당과 메모리 복사가 누적되어 P99 지연이 급증합니다. `&mut` 뒤의 값을 그냥 빼낼 수 없는 이유는 빈자리가 미초기화 상태로 남으면 패닉 복구 시 안전성이 깨지기 때문입니다. **`std::mem::take(&mut self.buf)`**는 힙 할당이 전혀 없는 빈 기본값(`Vec::new()`, `cap = 0`인 `24B` 상수)을 그 자리에 채우고 기존 버퍼 소유권을 `O(1)`로 꺼내며, **`std::mem::replace(&mut self.state, next)`**는 새 값과 기존 값을 `O(1)` 비트 단위로 맞교환하여 할당 비용 없이 상태를 전이합니다.

```rust
use std::mem;

pub struct StreamAssembler {
    dictionary: Vec<u8>,
    staging_batch: Vec<u8>,
}

impl StreamAssembler {
    pub fn dict_slice_whole_borrow(&self) -> &[u8] {
        &self.dictionary
    }

    pub fn append_from_dict_and_flush(&mut self) -> Vec<u8> {
        // ❌ 컴파일 에러: 메서드가 `&self` 전체를 잠가 `staging_batch` 가변 대여와 충돌
        // let dict_ref = self.dict_slice_whole_borrow();
        // self.staging_batch.extend_from_slice(dict_ref);

        // 1. Split Borrow: 서로 다른 필드를 개별 참조로 분리 전달
        Self::copy_dict_prefix(&self.dictionary, &mut self.staging_batch);

        // 2. `.clone()` 대신 `mem::take`: 힙 할당 0회로 빈 Vec을 남기고 소유권 O(1) 반환
        mem::take(&mut self.staging_batch)
    }

    fn copy_dict_prefix(dict: &[u8], out: &mut Vec<u8>) {
        let n = dict.len().min(4);
        out.extend_from_slice(&dict[..n]);
    }
}

pub fn seal_frame_in_place(packet: &mut [u8], xor_mask: u8) -> Result<(), &'static str> {
    if packet.len() < 4 {
        return Err("frame shorter than 4-byte header");
    }
    // ❌ 컴파일 에러: let (hdr, body) = (&mut packet[..4], &mut packet[4..]);
    let (header, payload) = packet.split_at_mut(4); // 경계 1회 검증 후 두 가변 슬라이스 분리

    let mut checksum: u8 = 0;
    for byte in payload.iter_mut() {
        *byte ^= xor_mask;
        checksum = checksum.wrapping_add(*byte);
    }
    header[0..3].copy_from_slice(b"FRM");
    header[3] = checksum;
    Ok(())
}
```

---

<a id="vec-index-arena-without-pointer-cycles"></a>
### `1.4` 포인터 사슬 없는 자기 완결 자료구조: `Vec` 인덱스 아레나와 `free_indices` 슬롯 재사용

단일 소유권과 분할 대여는 단방향 트리 구조에는 자연스럽지만, **이중 연결 리스트(LRU 캐시)**나 정렬 테이블 커서처럼 **하나의 노드를 해시맵과 앞(`prev`)·뒤(`next`) 이웃이 동시에 가리키며 `O(1)`로 떼어 붙이는 양방향 참조 구조**에서는 정면으로 충돌합니다.

이때 흔히 시도하는 두 가지 우회 방식은 프로덕션 서버에서 뚜렷한 한계를 드러냅니다.

1. **`*mut Node` 원시 포인터 연결:** 노드 분리 경계 조건(단일 원소 리스트 등)에서 포인터 갱신 순서 실수 하나가 즉시 Dangling Pointer와 UAF 크래시로 이어집니다.
2. **`Rc<RefCell<Node>>` 사슬:** Safe Rust만으로 포인터 그래프를 흉내 내면 ① 노드가 개별 힙 할당으로 파편화되어 순회마다 `64B` 캐시 라인 미스(`~60~100ns`, [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cache-line-aos-soa-simd) `0.8절` 참조)가 누적되는 **포인터 체이싱**이 발생하고, ② 런타임 차용 플래그 검사와 중첩 차용 `panic!` 위험을 안게 되며, ③ 결정적으로 **`Rc`와 `RefCell`이 `!Send`·`!Sync`**이므로 Tokio 멀티스레드 워커 간 공유 캐시에 올리는 순간 컴파일이 거부됩니다(노드마다 `Arc<Mutex<Node>>`를 씌우면 포인터 이동마다 원자적 락 비용이 중첩됩니다).

표준 해법은 메모리 포인터 대신 **단일 연속 배열 `Vec<Slot>` 내부의 정수 오프셋(`Option<usize>`)으로 링크를 구성하는 인덱스 아레나(Index Arena)** 패턴입니다.

아레나 구조체가 `nodes: Vec<Slot<K, V>>` 전체를 단독 소유하고, `head`, `tail`, `prev`, `next`, `HashMap<K, usize>`는 모두 수명(`'a`) 제약이 없는 순수 `Copy` 값인 **`usize` 인덱스**만 보유합니다. 링크 재배치 시에만 `&mut self` 아래에서 `self.nodes[p].next = next;`로 슬롯을 갱신하므로 **`unsafe` 코드 `0`줄**로 `O(1)` 삽입·분리·축출이 완성됩니다. 동시에 모든 슬롯이 연속 버퍼에 밀집되어 CPU 캐시 지역성이 확보되고, `K, V: Send`이면 아레나 전체가 자동으로 `Send`를 충족해(`K, V: Sync`까지 만족하면 아레나 자체도 `Sync`) 단일 외부 `Mutex`(또는 샤드 락)만으로 멀티스레드 공유가 가능합니다.

인덱스 아레나 구현 시 반드시 지켜야 할 두 가지 프로덕션 불변식은 다음과 같습니다.

- **`Vec::remove` 금지와 `free_indices` 슬롯 재사용:** 삭제 시 `nodes.remove(idx)`를 호출하면 `O(N)` `memmove`뿐 아니라 뒤쪽 모든 슬롯의 인덱스가 1씩 밀려 `HashMap`과 `prev`/`next` 링크가 전부 파손됩니다. 대신 슬롯의 `key`·`value`만 `take()`로 비운 뒤 빈 번호 `idx`를 `free_indices: Vec<usize>` 스택에 `push`하고, 다음 할당 시 `pop()`으로 `O(1)` 재사용합니다(인덱스를 외부 핸들로 노출할 때는 `(index, generation)` 세대 번호를 결합한 Generational Arena로 ABA 오접근을 막습니다).
- **단조 시계(`std::time::Instant`) 만료 검사:** TTL 데드라인에 벽시계 `SystemTime::now()`를 쓰면 NTP 시간 역행([`04-distributed-and-verification.md`](../cs/systems/04-distributed-and-verification.md#physical-clocks-lamport-and-hlc) `1.2절` 참조) 시 만료 항목 잔류나 조기 축출 버그가 터지므로, 역행하지 않는 커널 단조 시계 래퍼인 `Instant`만 사용해야 합니다.

```rust
use std::collections::HashMap;
use std::hash::Hash;
use std::time::{Duration, Instant};

struct Slot<K, V> {
    key: Option<K>,
    value: Option<V>,
    prev: Option<usize>,
    next: Option<usize>,
    expires_at: Option<Instant>, // 역행 없는 단조 시계 데드라인
}

pub struct LruArena<K, V> {
    capacity: usize,
    ttl: Option<Duration>,
    map: HashMap<K, usize>,
    nodes: Vec<Slot<K, V>>,   // 단일 연속 메모리 소유 (캐시 지역성 + Send 자동 충족)
    free_indices: Vec<usize>, // 빈 슬롯 인덱스를 O(1) 재활용하는 스택
    head: Option<usize>,
    tail: Option<usize>,
}

impl<K: Clone + Eq + Hash, V: Clone> LruArena<K, V> {
    pub fn new(capacity: usize, ttl: Option<Duration>) -> Self {
        assert!(capacity > 0, "capacity must be > 0");
        Self {
            capacity,
            ttl,
            map: HashMap::with_capacity(capacity),
            nodes: Vec::with_capacity(capacity),
            free_indices: Vec::new(),
            head: None,
            tail: None,
        }
    }

    fn detach(&mut self, idx: usize) {
        let (prev, next) = (self.nodes[idx].prev.take(), self.nodes[idx].next.take());
        match prev {
            Some(p) => self.nodes[p].next = next,
            None => self.head = next,
        }
        match next {
            Some(n) => self.nodes[n].prev = prev,
            None => self.tail = prev,
        }
    }

    fn attach_to_head(&mut self, idx: usize) {
        self.nodes[idx].prev = None;
        self.nodes[idx].next = self.head;
        match self.head {
            Some(h) => self.nodes[h].prev = Some(idx),
            None => self.tail = Some(idx),
        }
        self.head = Some(idx);
    }

    pub fn get(&mut self, key: &K, now: Instant) -> Option<V> {
        let &idx = self.map.get(key)?;
        if self.nodes[idx].expires_at.is_some_and(|exp| now >= exp) {
            self.detach(idx);
            self.nodes[idx].key = None;
            self.nodes[idx].value = None;
            self.free_indices.push(idx); // 타 슬롯 인덱스를 밀지 않고 빈 번호만 회수
            self.map.remove(key);
            return None;
        }
        if self.head != Some(idx) {
            self.detach(idx);
            self.attach_to_head(idx);
        }
        self.nodes[idx].value.clone()
    }

    pub fn put(&mut self, key: K, value: V, now: Instant) {
        let expires_at = self.ttl.map(|d| now + d);
        if let Some(&idx) = self.map.get(&key) {
            self.nodes[idx].value = Some(value);
            self.nodes[idx].expires_at = expires_at;
            if self.head != Some(idx) {
                self.detach(idx);
                self.attach_to_head(idx);
            }
            return;
        }
        if self.map.len() >= self.capacity {
            if let Some(lru_idx) = self.tail {
                if let Some(old_key) = self.nodes[lru_idx].key.take() {
                    self.map.remove(&old_key);
                }
                self.nodes[lru_idx].value = None;
                self.detach(lru_idx);
                self.free_indices.push(lru_idx);
            }
        }
        let slot = Slot { key: Some(key.clone()), value: Some(value), prev: None, next: None, expires_at };
        let idx = if let Some(free_idx) = self.free_indices.pop() {
            self.nodes[free_idx] = slot;
            free_idx
        } else {
            self.nodes.push(slot);
            self.nodes.len() - 1
        };
        self.attach_to_head(idx);
        self.map.insert(key, idx);
    }
}
```

---

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **파괴적 `Move` vs `Copy`** | 기본 대입은 스택 헤더(`String` `24B`) 얕은 `memcpy` 후 원본 즉시 무효화 (`Drop`·`Copy` 상호 배타) | C++식 비파괴 이동 가정 시 moved-from 재접근, 혹은 대여 회피용 깊은 복사 남발 | 외부 자원 없는 순수 값에만 `Copy` 부여, 자원 소유 타입은 단일 소유권 이동 유지 |
| **Aliasing XOR Mutability** | 동일 메모리에 다수 `&T` 또는 단일 배타 `&mut T`만 허용, LLVM `noalias` 자동 부착 | C++ `vector::push_back` 중 원소 참조 유지 재할당 UAF 및 비동기 데이터 레이스 | 읽기 참조 소비 후 가변 연산 배치, 배타 슬라이스 인자로 레지스터 캐싱 최적화 유도 |
| **NLL · 재차용 · `Drop` 가드** | MIR CFG 마지막 사용 지점 즉시 대여 종료, `&mut *tx`로 `DerefMut` 내부 단기 재차용 | 루프 내 트랜잭션 래퍼 값 전달 시 첫 회차 소유권 소실, 조기 에러 반환 시 롤백 누락 | 루프 쿼리에 `&mut *tx` 재차용 전달, `commit(self)` 전 이탈 시 `Drop` 자동 롤백 |
| **분할 대여 & `mem::take`** | 서로소 필드는 동시 `&mut` 허용, 슬라이스는 `split_at_mut`로 경계 1회 검증 분할 | `&self`/`&mut self` 메서드가 구조체 전체를 잠근 뒤 방어적 `.clone()` 힙 할당 폭증 | 하위 필드 인자 함수/뷰 구조체 분리, 상태 추출·전이는 `mem::take` / `mem::replace` 사용 |
| **`Vec` 인덱스 아레나** | 연속 `Vec<Slot>` + `Option<usize>` 인덱스 링크 + `free_indices` 자유 슬롯 스택 | `Rc<RefCell<Node>>`의 캐시 미스·`!Send` 컴파일 거부, `Vec::remove` 시 전체 인덱스 파손 | 단일 `Vec` 아레나 + `free_indices` 재활용으로 `unsafe` 0줄 달성, TTL은 `Instant` 고정 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. C++의 `std::move`와 Rust의 기본 `Move`는 런타임과 컴파일 타임에 어떻게 다른가요?**
>   **A.** C++ `std::move`는 캐스팅일 뿐 원본이 스코프 끝까지 살아남아 포인터를 `nullptr`로 비우고 소멸자를 또 호출해야 하지만, Rust의 파괴적 `Move`는 스택 헤더만 얕게 복사한 뒤 원본 바인딩을 컴파일 타임에 즉시 미초기화 처리하여 중복 `Drop`과 moved-from 오접근을 런타임 비용 없이 차단합니다.
> * **Q. 수명 표기 `'a`를 길게 적으면 객체가 메모리에 머무는 런타임 수명도 늘어나나요?**
>   **A.** 아니요, `'a`는 컴파일 후 소거되는 정적 증명 계약으로 물리적 해제 시점을 바꾸지 못하며, 반환 참조가 입력 참조의 실제 유효 구간을 벗어나지 않는다는 포함 관계(Outlives)만 컴파일러에 검증합니다.
> * **Q. 공유 참조 `&T`는 `Copy`인데 왜 `&mut T`는 `Copy`가 아니며, 그럼에도 함수에 여러 번 넘길 수 있는 이유는 무엇인가요?**
>   **A.** `&mut T`가 `Copy`라면 단순 대입만으로 두 개의 활성 가변 별칭이 생겨 Aliasing XOR Mutability와 LLVM `noalias` 전제가 깨지기 때문이며, 함수 전달 시에는 더 짧은 수명의 파생 참조(`&mut *r`)를 만들고 그 동안 원본을 일시 동결하는 재차용(Reborrow)이 작동하기 때문입니다.
> * **Q. 멀티스레드 서버의 LRU 캐시에 `Rc<RefCell<Node>>` 대신 `Vec` 인덱스 아레나를 쓰는 이유는 무엇인가요?**
>   **A.** `Rc<RefCell<Node>>`는 노드별 파편화 할당에 따른 CPU 캐시 미스와 `!Send` 제약으로 멀티스레드 공유가 불가능한 반면, `Vec<Slot>`과 `usize` 인덱스 및 `free_indices` 스택을 결합하면 연속 메모리 지역성과 `Send` 자격을 확보하면서 `unsafe` 없이 `O(1)` 양방향 리스트 조작을 달성하기 때문입니다.

---

## 구획 2. 내부 가변성, 스레드 안전성 마커(`Send`/`Sync`), 영크기 타입 상태(Typestate) (`1.6 → 3.0`)

---

<a id="unsafe-cell-interior-mutability-boundary"></a>
### `1.6` [Bridge 1] 정적 대여 검사의 예외 창구: 왜 `UnsafeCell<T>`만이 `&T` 내부 변이를 허용하는가

구획 1의 정적 대여 규칙(Aliasing XOR Mutability)은 별칭과 변이의 충돌을 컴파일 타임에 차단하지만, 실무에서는 공유 참조(`&self`)만 노출한 채 내부 상태를 갱신해야 하는 경우가 많습니다.

1. **논리적 불변 조회와 캐싱:** `get(&self, key: &str) -> &Value`가 `&mut self`를 쓰면 상위 구조체까지 배타 대여가 전파되어 동시 읽기가 막힙니다.
2. **참조 카운팅(`Rc::clone(&self)`):** `&Rc<T>`만으로 힙 제어 블록의 `strong`을 `+1` 해야 합니다.
3. **동기화(`Mutex::lock(&self)`):** 여러 스레드가 `&Mutex<T>`를 공유해야 락 경쟁이 성립합니다.

C([`languages/c.md`](./c.md))·C++([`languages/cpp.md`](./cpp.md))처럼 `unsafe`에서 일반 `&T`를 `*mut T`로 캐스팅해 덮어쓰면 단일 스레드여도 **즉시 정의되지 않은 동작(UB)**입니다. 컴파일러는 `Freeze` 마커가 있는 일반 `&T`에 LLVM `noalias`·`readonly`를 부여해 값을 레지스터에 고정(LICM)하거나 재읽기를 삭제하므로, `opt-level=0`에서는 통과하다 `--release`에서 분기가 증발하는 오컴파일이 납니다.

이 계약의 유일한 합법적 예외 창구가 `#[lang = "unsafe_cell"]`인 **`std::cell::UnsafeCell<T>`**입니다.

- **레이아웃과 최적화 억제:** `#[repr(transparent)]`로 `T`와 크기·정렬이 같지만(`0B` 추가), 타입 트리에 포함되면 `Freeze`와 LLVM `readonly` 최적화가 해제됩니다.
- **내부 가변성의 본질:** `&UnsafeCell<T>`는 `get(&self) -> *mut T`를 열지만 검증은 하지 않으며, 상위 타입들이 배타성 검증을 위임받아 처리합니다.
  1. 내부 참조 노출 금지 및 값 통째 이동·교체 (`Cell<T>`, `2.0`)
  2. 단일 스레드 런타임 대여 카운터 추적 (`RefCell<T>`, `2.0`)
  3. 멀티스레드 OS 락 또는 하드웨어 원자 연산 (`Mutex<T>`/`RwLock<T>`/`Atomic*`, `2.3`·`2.6`)

C FFI 버퍼나 인트루시브 자료구조(Intrusive List, Arena)를 `unsafe`로 짤 때도 `&self` 뒤에서 변이되는 필드는 `UnsafeCell<T>`로 감싸고 `!Sync`를 기점으로 불변식을 설계합니다.

```rust
use std::cell::UnsafeCell;

/// 단일 스레드 전용 순차 시퀀스 발급기 (UnsafeCell 기반 최소 안전 래퍼)
/// 필드에 UnsafeCell이 포함되어 있으므로 컴파일러가 자동으로 !Sync를 부여해 멀티스레드 공유를 막음
pub struct MonotonicSeq {
    next: UnsafeCell<u64>,
}

impl MonotonicSeq {
    pub const fn new(start: u64) -> Self {
        Self { next: UnsafeCell::new(start) }
    }

    pub fn issue(&self) -> u64 {
        // ❌ 절대 금지 (즉시 UB): 일반 &u64 참조를 *mut u64로 강제 캐스팅해 덮어쓰기
        // let illegal_ptr = (&0_u64 as *const u64) as *mut u64;
        // unsafe { *illegal_ptr = 1; } // LLVM readonly 최적화 가정과 충돌!

        // 합법적 경로: UnsafeCell::get(&self) -> *mut u64 획득
        // SAFETY:
        // 1. MonotonicSeq는 !Sync이므로 여러 스레드에서 &self가 동시에 호출될 수 없음
        // 2. 생성한 &mut u64가 이 함수 블록 바깥으로 탈출하지 않고 재귀 호출도 없으므로
        //    실행 시점에 단 하나의 배타 참조만 존재함이 성립함
        unsafe {
            let slot: &mut u64 = &mut *self.next.get();
            let current = *slot;
            *slot = current + 1;
            current
        }
    }
}
```

---

<a id="cell-vs-refcell-runtime-borrow-panic"></a>
### `2.0` 단일 스레드 내부 가변성: `Cell<T>` 값 교체 vs `RefCell<T>` 런타임 대여 카운터와 재진입 패닉

`UnsafeCell<T>` 위에서 원자 연산 없이 단일 스레드 내부 가변성을 제공하는 도구가 `Cell<T>`와 `RefCell<T>`입니다. 둘 다 `!Sync`이므로 스레드 간 공유는 컴파일이 거부됩니다.

**`Cell<T>`는 내부 참조(`&T`/`&mut T`)를 내어주지 않고 값을 통째로 복사·교체합니다.**
- **오버헤드 0과 무패닉:** 외부 별칭이 없어 대여 카운터가 불필요하며(`size_of::<Cell<T>>() == size_of::<T>()`), 일반 읽기/쓰기로 인라인되고 패닉이 없습니다.
- **비-`Copy` 활용:** `T: Copy`는 `get(&self) -> T`에만 필요하며, `set`·`replace`·**`take(&self) -> T`**(`Default` 값으로 교체)는 `String`·`Vec<u8>`에도 무비용 동작합니다.

**`RefCell<T>`는 복사 없이 참조(`Ref<'_, T>`, `RefMut<'_, T>`)를 빌려주되 런타임 카운터로 대여를 검사합니다.**
- **`BorrowFlag`(`isize`):** `borrow: Cell<isize>`(`8B`)가 `0`이면 미대여, `borrow()`는 `+1`, `borrow_mut()`는 `0`일 때 `-1`로 잠급니다(가드 `Drop` 시 복원).
- **위반 시 패닉:** 읽기(`>0`)·쓰기(`-1`) 가드가 있을 때 `borrow_mut()`가 겹치면 UB 직전 `BorrowMutError` 패닉을 일으킵니다.

대표 장애는 **콜백 재진입 패닉**과 **임시 가드 수명 연장**입니다. `borrow_mut()` 가드를 쥔 채 `listener.on_change(self)`를 부르면, C++([`languages/cpp.md`](./cpp.md) `4.4`절)에서는 UAF가 되지만 Rust에서는 리스너가 `borrow()`를 부를 때 `RefMut`와 충돌해 패닉합니다. 또 `if let Some(v) = cell.borrow().get(&k) { cell.borrow_mut().remove(&k); }`는 임시 `Ref`가 블록 끝까지 살아 내부 `borrow_mut()`를 터뜨립니다.

방어 기준은 다음과 같습니다.
1. 스칼라나 `take()`/`set()`으로 처리 가능하면 패닉 없는 **`Cell<T>`**를 우선 씁니다.
2. `RefCell<T>`는 외부 호출 전 **최소 블록 `{}`이나 `drop(g)`로 가드를 먼저 해제**합니다.
3. 재진입 경로가 열려 있으면 **`try_borrow_mut()`**로 `BorrowMutError`를 에러로 격리합니다.

```rust
use std::cell::{BorrowMutError, Cell, RefCell};

pub struct EventBus {
    // 1. 스칼라 카운터와 일회성 큐 버퍼는 Cell로 두어 런타임 카운터/패닉 자체를 제거
    published_count: Cell<u64>,
    pending_batch: Cell<Vec<String>>,
    // 2. 슬라이스 참조 조회가 필요한 상태만 RefCell로 관리
    history: RefCell<Vec<String>>,
}

impl EventBus {
    pub fn new() -> Self {
        Self {
            published_count: Cell::new(0),
            pending_batch: Cell::new(Vec::new()),
            history: RefCell::new(Vec::new()),
        }
    }

    pub fn enqueue(&self, msg: String) {
        // 비-Copy 타입인 Vec<String>도 take -> 수정 -> set으로 패닉 없이 내부 변이 가능
        let mut batch = self.pending_batch.take(); // 기존 Vec을 빼내고 빈 Vec으로 교체 (O(1))
        batch.push(msg);
        self.pending_batch.set(batch);
    }

    pub fn flush_with_hook<F>(&self, on_flushed: F) -> Result<usize, BorrowMutError>
    where
        F: FnOnce(&Self),
    {
        let batch = self.pending_batch.take();
        let flushed_len = batch.len();

        // ❌ 장애 패턴: RefMut 가드를 쥔 채 아래에서 on_flushed(self)를 호출하면
        //    콜백 내부가 self.latest() -> history.borrow()를 부르는 순간 런타임 패닉 발생!
        {
            let mut hist = self.history.try_borrow_mut()?; // 외부 경계 방어용 비패닉 대여
            hist.extend(batch);
        } // <--- 콜백 진입 전에 반드시 RefMut 가드가 Drop되어 BorrowFlag가 0으로 복원됨

        self.published_count.set(self.published_count.get() + flushed_len as u64);
        on_flushed(self); // 이제 콜백이 self.latest()를 재진입 호출해도 안전함
        Ok(flushed_len)
    }

    pub fn latest(&self) -> Option<String> {
        self.history.borrow().last().cloned()
    }
}
```

---

<a id="mutex-rwlock-poisoning-and-lock-scope"></a>
### `2.3` 멀티스레드 데이터 결속 락: `Mutex`/`RwLock` Poisoning 메커니즘과 최소 임계 스코프

멀티스레드 공유 메모리 갱신에는 커널 Futex 블로킹과 데드락 4조건(상호 배제, 점유 대기, 비선점, 순환 대기 — [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#futex-mutex-and-condvar) `5.2`, `5.6`)이 적용됩니다. C(`pthread_mutex_t`, [`languages/c.md`](./c.md))·C++(`std::mutex`, [`languages/cpp.md`](./cpp.md) `9.2`절)와 달리 Rust의 `Mutex<T>`·`RwLock<T>`는 데이터 레이스를 문법적으로 막습니다.

핵심은 **데이터 결속 락(Data-Bound Lock)**입니다. C++은 뮤텍스와 보호 필드가 분리되어 주석에 의존하므로 락 누락·Use-After-Unlock을 못 막습니다. 반면 Rust `Mutex<T>`는 `UnsafeCell<T>`를 품어 `.lock()`의 `MutexGuard<'a, T>`로만 `Deref`/`DerefMut` 접근을 열며, `&mut T` 수명을 `'a`로 묶어 참조 유출을 차단합니다.

표준 `Mutex<T>`·`RwLock<T>`에는 **독성(Poisoning) 전파**가 있습니다.
- **목적:** 잠금 중 패닉이 나면 언와인딩 중 `MutexGuard::drop`이 OS 락은 풀지만 데이터는 반쯤 깨진 불변식으로 남습니다.
- **`std::thread::panicking()` 감지:** `MutexGuard::drop`이 해제 직전 패닉 시 독성 플래그를 세워, 이후 `.lock()`/`read()`/`write()`가 `Err(PoisonError<...>)`를 반환합니다.

임계 구역 설계에서는 다음 세 가지에 주의해야 합니다.
1. **`.lock().unwrap()` 연쇄 패닉:** 한 요청이 스레드를 패닉시키면 정상 스레드까지 `PoisonError`로 전멸합니다. 복구 가능 시 `unwrap_or_else(|e| e.into_inner())`로 회수하고, 원장 손상은 헬스체크 실패·재시작으로 격리합니다.
2. **`RwLock` 쓰기 기아와 `parking_lot`:** OS `pthread_rwlock_t`는 읽기 경합 중 쓰기가 밀리는 **쓰기 기아**를 부릅니다. `parking_lot`은 Poisoning 없이 `1B`(`u8`) 크기와 공정성 큐를 제공하므로(독성 미적용은 `tokio::sync::Mutex`와 동일) 상태를 마지막에 일괄 반영(Commit-at-end)해야 합니다.
3. **최소 임계 스코프와 다중 락 순서:** `MutexGuard`를 쥔 채 직렬화·I/O(또는 `async` `.await`, 구획 5 데드락)를 수행하면 처리량이 급락하므로 **`{}` 블록으로 스냅샷만 빼고 즉시 드롭**하며, 다중 락은 ID 오름차순으로 순환 대기를 막습니다([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#deadlock-conditions-and-prevention) `5.6`).

```rust
use std::cmp::Ordering;
use std::sync::Mutex;

pub struct Account {
    pub id: u64,
    pub balance: i64,
    pub dirty_check: bool,
}

impl Account {
    /// 직전 패닉으로 dirty_check가 남았다면 검증·정리 후 가드를 안전하게 회수
    fn lock_recovered(mu: &Mutex<Self>) -> std::sync::MutexGuard<'_, Self> {
        match mu.lock() {
            Ok(guard) => guard,
            Err(poisoned) => {
                let mut guard = poisoned.into_inner();
                guard.dirty_check = false; // 반쯤 진행된 플래그 복구
                guard
            }
        }
    }
}

/// 고유 ID 오름차순 락 획득(AB-BA 데드락 차단) + 최소 임계 스코프 적용 이체
pub fn transfer_and_format_receipt(
    from: &Mutex<Account>,
    to: &Mutex<Account>,
    from_id: u64,
    to_id: u64,
    amount: i64,
) -> Result<String, &'static str> {
    if amount <= 0 {
        return Err("invalid amount");
    }
    if from_id == to_id {
        return Ok("self-transfer noop".to_string()); // 동일 Mutex 이중 lock 데드락 방어!
    }

    // 1. 최소 블록 안에서만 락을 쥐고 메모리 연산 수행 후 스냅샷 값만 추출
    let (final_from, final_to) = {
        let (mut g_from, mut g_to) = match from_id.cmp(&to_id) {
            Ordering::Less => (Account::lock_recovered(from), Account::lock_recovered(to)),
            Ordering::Greater => {
                // 항상 작은 ID(to)를 먼저 잠근 뒤 큰 ID(from)를 잠가 순환 대기 원천 제거
                let g_to = Account::lock_recovered(to);
                let g_from = Account::lock_recovered(from);
                (g_from, g_to)
            }
            Ordering::Equal => unreachable!(),
        };

        if g_from.balance < amount {
            return Err("insufficient funds");
        }
        g_from.dirty_check = true;
        g_from.balance -= amount;
        g_to.balance += amount;
        g_from.dirty_check = false;
        (g_from.balance, g_to.balance)
    }; // <--- 여기서 두 MutexGuard가 모두 즉시 Drop되어 락 해제 완료!

    // 2. 문자열 포매팅, 외부 감사 로그 전송, I/O 등 무거운 후처리는 반드시 락 밖에서 수행
    Ok(format!("from({from_id})={final_from}, to({to_id})={final_to}"))
}
```

---

<a id="send-sync-markers-and-rc-vs-arc"></a>
### `2.6` 스레드 경계의 정적 증명: `Send`/`Sync` 자동 트레잇과 `Rc<T>` vs `Arc<T>`(`Weak<T>`)

Rust는 `std::thread::spawn`·`tokio::spawn`의 **`Send`**·**`Sync`**만으로 데이터 레이스를 정적 판정합니다.
- **`T: Send`:** `T`의 스레드 이동 안전(`String`, `Vec<u8>`, `Box<T>`)을 뜻하며, 획득 스레드에서만 해제해야 하는 `MutexGuard<'_, T>`나 스레드 로컬 핸들은 `!Send`입니다.
- **`T: Sync`:** `&T`의 다중 스레드 공유 안전을 뜻하며 **`T: Sync <=> &T: Send`**입니다.
- **자동 파생·옵트아웃:** 모든 필드가 만족하면 자동 구현되고, 원시 포인터·`Rc<T>`(`!Send + !Sync`), `UnsafeCell<T>`(`!Sync`) 포함 시 박탈됩니다(`unsafe impl`은 동기화 증명 시만 허용).

핵심 분기가 **`Rc<T>` vs `Arc<T>`**입니다. C++ `std::shared_ptr<T>`([`languages/cpp.md`](./cpp.md) `3.6`절)와 달리 Rust는 단일·다중 스레드를 분리했습니다.
1. **`Rc<T>` (`!Send + !Sync`):** `RcBox<T>` 카운터를 `Cell<usize>`로 비원자 증감해 동시 접근 시 UAF가 나므로 스레드 이동이 거부됩니다.
2. **`Arc<T>` (`T: Send + Sync` → `Send + Sync`):** `ArcInner<T>`의 `AtomicUsize`를 쓰며, `clone`은 `fetch_add(1, Ordering::Relaxed)`를, `drop`은 앞선 접근 완료 보장을 위해 `fetch_sub(1, Ordering::Release)` 후 카운트 `1`일 때만 `fence(Ordering::Acquire)`로 해제합니다.

**"왜 `Arc<RefCell<T>>`는 전달 불가인가?"**도 여기서 풀립니다. 공유 `Arc`가 `&T`로 동시 접근하므로 `Arc<T>: Send`는 **`T: Send + Sync`**가 필요한데, `RefCell<T>`는 `!Sync`여서 탈락하고 **`Arc<Mutex<T>>`**/`Arc<RwLock<T>>`만 통과합니다.

실무에서는 성능과 수명 주기의 두 함정에 유의해야 합니다.
- **핫 루프 `Arc::clone` 바운싱:** 내부 함수마다 `Arc<Config>`를 복제·해제하면 읽기 전용이어도 `64B` 캐시 라인의 `AtomicUsize`에 쓰기가 몰려 MESI 무효화([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#mesi-coherence-and-false-sharing) `1.2` · [`4.0`](../cs/systems/01-hardware-and-kernel.md#cas-atomics-and-memory-barriers)) 병목이 납니다. 분기 경계에서만 1회 `Arc::clone`하고 내부엔 `&Config`를 넘깁니다.
- **순환 누수와 `Weak<T>`:** Rust는 누수(`std::mem::forget`)를 허용하므로 부모·자식이 `Arc<Node>`로 상호 강참조하면 `strong_count`가 `0`이 되지 않습니다. C++ `weak_ptr`([`languages/cpp.md`](./cpp.md) `4.0`절)처럼 역방향 링크는 **`Weak<T>`**(`Arc::downgrade` / `upgrade() -> Option<Arc<T>>`)로 끊습니다.

```rust
use std::sync::{Arc, Mutex, Weak};
use std::thread;

pub struct TreeNode {
    pub name: String,
    // 자식 -> 부모 역방향은 Weak로 두어 strong_count 순환 고리(영구 Drop 누락)를 차단
    parent: Mutex<Weak<TreeNode>>,
    children: Mutex<Vec<Arc<TreeNode>>>,
}

impl TreeNode {
    pub fn new(name: &str) -> Arc<Self> {
        Arc::new(Self {
            name: name.to_string(),
            parent: Mutex::new(Weak::new()),
            children: Mutex::new(Vec::new()),
        })
    }

    pub fn add_child(parent: &Arc<Self>, child: Arc<Self>) {
        // Arc::downgrade는 strong_count를 올리지 않고 weak_count만 +1 증가시킴
        *child.parent.lock().unwrap() = Arc::downgrade(parent);
        parent.children.lock().unwrap().push(child);
    }

    /// 핫 패스 내부 함수는 Arc<TreeNode> 복제 대신 &TreeNode 참조를 받아 캐시 라인 경합 방지
    pub fn parent_name(&self) -> Option<String> {
        let weak_parent = self.parent.lock().unwrap().clone();
        // upgrade()는 부모의 strong_count > 0일 때만 원자적으로 임시 Arc를 발급함
        weak_parent.upgrade().map(|p| p.name.clone())
    }
}

pub fn verify_thread_boundary() -> Option<String> {
    // ❌ 컴파일 에러: RefCell<u32>는 !Sync이므로 Arc<RefCell<u32>>는 Send가 아님!
    // let bad = Arc::new(std::cell::RefCell::new(1_u32));
    // thread::spawn(move || { *bad.borrow_mut() += 1; });

    let root = TreeNode::new("root");
    let leaf = TreeNode::new("leaf");
    TreeNode::add_child(&root, Arc::clone(&leaf));

    // 스레드 분기 경계에서만 Arc::clone을 1회 수행해 소유권을 넘김
    let worker_leaf = Arc::clone(&leaf);
    let handle = thread::spawn(move || worker_leaf.parent_name());
    handle.join().unwrap()
}
```

---

<a id="phantom-data-variance-and-typestate"></a>
### `3.0` [심화] 0바이트 마커의 정적 통제: `PhantomData<T>` 변성(Variance) 제어와 Typestate 상태 머신

[`languages/js-ts.md`](./js-ts.md)(`6.6`·`9.1`)와 달리 Rust는 **영크기 타입(ZST, `size_of::<Z>() == 0`)**과 `PhantomData<T>`로 0바이트 비용으로 포인터 래퍼의 **수명 변성·스레드 안전성·Drop Check**와 상태 전이를 정적 통제합니다.

미사용 제네릭 `T`나 수명 `'a`를 두면 `E0392` 에러가 납니다. `RawBuf<'a, T> { ptr: *mut T, len: usize }`는 원시 포인터만 있어 `'a` 변성, `Drop` 시 `T` 접근, 스레드 안전성을 알 수 없으므로 `0B`·정렬 `1B`인 `PhantomData<...>`를 넣어 `16B` 레이아웃을 유지한 채 `'long: 'short` 서브타이핑과 자동 트레잇을 주입합니다.

| 마커 형태 | `'a`에 대한 변성 | `T`에 대한 변성 | `Send` / `Sync` 및 Drop Check 영향 | 대표 사용처 |
| :--- | :--- | :--- | :--- | :--- |
| **`PhantomData<T>`** | — | **공변 (Covariant)** | `T`의 `Send`/`Sync` 승계 + **`T` 소유 간주(Drop Check 대상)** | 자체 힙 컨테이너(`Vec<T>`류 소유 버퍼) |
| **`PhantomData<&'a T>`** | 공변 | **공변 (Covariant)** | `&'a T`와 동일 (`T: Sync`일 때 `Send + Sync`), 비소유 | 읽기 전용 슬라이스 뷰(`slice::Iter<'a, T>`) |
| **`PhantomData<&'a mut T>`** | 공변 | **불변 (Invariant)** | `&'a mut T`와 동일 (`T: Send`일 때 `Send`, `T: Sync`일 때 `Sync`), 비소유 | 가변 슬라이스 뷰(`slice::IterMut<'a, T>`) |
| **`PhantomData<fn(T) -> T>`** | — | **불변 (Invariant)** | 항상 **`Send + Sync`** 유지, `T` 비소유 | ID 핸들·트랜잭션 토큰의 불변 타입 고정 |
| **`PhantomData<*mut T>`** | — | **불변 (Invariant)** | 강제로 **`!Send + !Sync`** 옵트아웃, `T` 비소유 | 스레드 종속 FFI 핸들·비원자 포인터 래퍼 |

`unsafe` 가변 래퍼에 공변 마커(`PhantomData<T>`, `PhantomData<&'a T>`)를 쓰면 치명적입니다. `MutSlot<&'static str>`을 `&mut MutSlot<&'short str>`로 축소해 스택 문자열을 넣은 뒤 바깥에서 읽으면 **Use-After-Free(UAF)**가 터집니다([`languages/js-ts.md`](./js-ts.md) `6.8`과 동일). 가변 래퍼엔 `PhantomData<&'a mut T>`나 `PhantomData<fn(T) -> T>`(반공변+공변 = **불변성**)를 써야 합니다.

이 ZST 패턴이 **Typestate**입니다. 검증 전 변수가 남아 재사용되는 TS Branded Types([`languages/js-ts.md`](./js-ts.md) `9.1`)와 달리 Rust는 **소유권 이동**으로 구상태를 말소합니다.
1. **0B 상태 마커:** 빈 구조체(`Draft`, `Prepared`, `Committed`)와 `WalTx<State> { ..., _state: PhantomData<fn(State) -> State> }`로 단계를 표현합니다.
2. **소유권 소비(`self`):** `prepare(self) -> Result<WalTx<Prepared>, ...>`로 `self`를 소비하고 `commit(self)`는 `impl WalTx<Prepared>`에만 둡니다.
3. **정적 봉쇄·제로 비용:** `Draft`에서 `commit()`은 메서드 부재 에러, 옛 변수 재사용·이중 커밋은 `use of moved value` 에러가 나며 `if self.state != ...` 분기도 사라집니다.

단, `WalTx<Draft>`와 `WalTx<Prepared>`는 다른 타입이라 단일 `Vec`에 못 담고, 다중 상태 축에선 제네릭이 폭발합니다. 선형 API 경계엔 **Typestate**를, 동종 컬렉션엔 **`enum AnyWalTx { Draft(...), Prepared(...) }` 래퍼**를 씁니다.

```rust
use std::marker::PhantomData;

// 0바이트 상태 마커 (Zero-Sized Types)
pub struct Draft;
pub struct Prepared;

pub struct WalTx<State> {
    lsn: u64,
    // fn(State) -> State 형태를 써서 불변성(Invariance)을 확보하고
    // State 자체의 Send/Sync 여부와 무관하게 WalTx가 u64와 동일한 Send + Sync를 유지하도록 설계
    _state: PhantomData<fn(State) -> State>,
}

// 컴파일 타임 크기 검증: 상태 마커가 추가되어도 물리 크기는 u64(8바이트)와 정확히 일치함
const _: () = assert!(std::mem::size_of::<WalTx<Draft>>() == std::mem::size_of::<u64>());
const _: () = assert!(std::mem::size_of::<WalTx<Prepared>>() == std::mem::size_of::<u64>());

impl WalTx<Draft> {
    pub fn begin(lsn: u64) -> Self {
        Self { lsn, _state: PhantomData }
    }

    /// &mut self가 아닌 self 소유권을 소비해 Draft 변수의 재사용을 문법적으로 말소함
    pub fn prepare(self) -> Result<WalTx<Prepared>, &'static str> {
        if self.lsn == 0 {
            return Err("invalid LSN 0");
        }
        Ok(WalTx { lsn: self.lsn, _state: PhantomData })
    }
}

impl WalTx<Prepared> {
    /// 오직 Prepared 상태에서만 호출 가능한 커밋 연산 (이중 커밋 역시 소유권 소비로 차단)
    pub fn commit(self) -> u64 {
        self.lsn
    }
}

/// 동종 컬렉션(Vec 등) 보관이 필요한 저장소 경계용 합타입(Enum) 래퍼
pub enum AnyWalTx {
    Draft(WalTx<Draft>),
    Prepared(WalTx<Prepared>),
}

pub fn run_tx_pipeline() -> Result<Vec<AnyWalTx>, &'static str> {
    let draft = WalTx::begin(42);
    // ❌ 컴파일 에러: WalTx<Draft>에는 commit() 메서드가 정의되어 있지 않음
    // draft.commit();

    let prepared = draft.prepare()?;
    // ❌ 컴파일 에러: draft의 소유권이 prepare()에서 이미 이동(Move)되어 재호출 불가
    // let _again = draft.prepare();

    let mut pool = Vec::new();
    pool.push(AnyWalTx::Draft(WalTx::begin(43)));
    pool.push(AnyWalTx::Prepared(prepared));
    Ok(pool)
}
```

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`UnsafeCell<T>`** | LLVM `readonly` 불변 최적화를 해제하고 `&self -> *mut T` 경로를 여는 유일한 언어 원시 래퍼 (`!Sync`) | 일반 `&T`를 `*mut T`로 강제 캐스팅해 수정 시 릴리스 빌드에서 레지스터 캐싱·분기 삭제로 인한 UB 오컴파일 발생 | `&self` 뒤에서 변이되는 모든 `unsafe` 필드(FFI 출력·인트루시브 노드)는 반드시 `UnsafeCell<T>`로 감싸기 |
| **`Cell<T>` vs `RefCell<T>`** | `Cell`은 참조 노출 없이 값을 통째 교체(패닉·오버헤드 0), `RefCell`은 `isize` 카운터로 런타임 대여 추적 | `RefMut` 가드를 쥔 채 호출한 콜백·훅이 같은 `RefCell`에 재진입(`borrow`)해 워커 스레드 런타임 패닉 크래시 | 스칼라·통째 교체 버퍼는 `Cell`(`get`/`set`/`take`)을 우선 쓰고, `RefCell`은 콜백 호출 전 `{}` 블록으로 가드 조기 해제 및 `try_borrow_mut` 사용 |
| **`Mutex<T>` & Poisoning** | 데이터 `T`를 락 타입 내부에 가두고, 가드 보유 중 패닉 언와인딩 시 독성 플래그로 불변식 손상 전파 | 관성적 `.lock().unwrap()`으로 단일 스레드 패닉이 전 서버 연쇄 패닉 도미노 유발, 긴 가드 스코프로 직렬화 병목 | 불변식 검증·복구 후 `into_inner()`로 회수(또는 `parking_lot` 선택), `{}` 최소 블록으로 I/O 전 락 해제 및 다중 락 ID 오름차순 정렬 |
| **`Send`/`Sync` & `Rc` vs `Arc`** | `T: Send`(이동 안전), `T: Sync`(`&T: Send`); `Rc`는 비원자 카운터(`!Send+!Sync`), `Arc`는 원자 카운터 | 핫 루프에서 불필요한 `Arc::clone` 반복으로 멀티코어 캐시 라인 바운싱 발생, 양방향 강참조 순환으로 영구 누수 | 스레드 분기 경계에서만 `Arc::clone`하고 내부 함수는 `&T`로 전달, 역방향(자식→부모) 링크는 `Weak<T>`로 단절 |
| **`PhantomData` & Typestate** | 0바이트 필드로 수명 변성·드롭 검사를 컴파일러에 주입하고, ZST 상태 마커 + `self` 소비로 전이 순서 강제 | 가변 FFI 래퍼에 공변 `PhantomData<T>`를 써서 수명 축소(`'static -> 'short`)로 인한 Use-After-Free 발생 | 가변 포인터 래퍼에는 불변 마커(`PhantomData<&'a mut T>` / `fn(T) -> T`)를 쓰고, 동적 컬렉션 경계는 `enum` 래퍼로 절충 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `unsafe` 블록 안에서 일반 불변 참조 `&T`를 `*mut T`로 캐스팅해 값을 바꾸면 다른 스레드가 없어도 왜 즉시 정의되지 않은 동작(UB)이 되나요?**
>   **A.** 컴파일러가 `UnsafeCell`이 없는 일반 `&T`에 대해 LLVM `readonly` 및 `noalias` 불변 가정을 걸어 재읽기 제거와 레지스터 캐싱 최적화를 수행하므로, 합법적으로 최적화를 억제하는 `UnsafeCell<T>`를 거치지 않은 쓰기는 릴리스 빌드에서 오컴파일을 일으키기 때문입니다.
> * **Q. 단일 스레드 코드에서 `RefCell<T>`가 컴파일은 통과했는데 운영 중 `BorrowMutError` 패닉을 일으키는 대표 원인과 해결책은 무엇인가요?**
>   **A.** 앞선 `borrow_mut()`의 `RefMut` 가드가 스코프에 살아 있는 상태에서 이벤트 콜백이나 하위 함수가 동일 `RefCell`을 다시 대여하는 재진입 때문이며, `Cell::take`/`set`으로 대체하거나 외부 호출 직전에 중괄호 블록으로 가드를 먼저 드롭하고 `try_borrow_mut()`로 방어해야 합니다.
> * **Q. 왜 `Arc<RefCell<T>>`는 다른 스레드로 전달할 때 컴파일이 거부되며, 편의를 위해 단일 스레드 코드까지 전부 `Arc<T>`로 통일하면 어떤 손해가 생기나요?**
>   **A.** `Arc<T>`가 스레드 간 `Send`가 되려면 공유 참조 접근을 위해 `T: Send + Sync`가 모두 필요한데 `RefCell<T>`가 `!Sync`이기 때문이며, 단일 스레드에까지 `Arc`를 남발하면 복제·해제마다 원자적 명령어와 멀티코어 캐시 라인 무효화 비용을 불필요하게 지불하게 됩니다.
> * **Q. `unsafe` 가변 버퍼 래퍼를 만들 때 `PhantomData<T>` 대신 `PhantomData<&'a mut T>`나 `PhantomData<fn(T) -> T>`를 써야 하는 이유는 무엇인가요?**
>   **A.** `PhantomData<T>`는 `T`에 대해 공변이어서 긴 수명 포인터(`&'static`)를 담은 가변 버퍼를 짧은 수명(`&'short`) 문맥으로 축소 대입해 파괴될 스택 참조를 써넣는 Use-After-Free 구멍이 열리므로, 가변 대상에는 반드시 불변성(Invariance)을 강제해야 하기 때문입니다.

---

## 구획 3. 정적·동적 다형성(`dyn Trait`), 고아 규칙, 메모리 레이아웃과 `Cow` (`3.2 → 4.4`)

---

<a id="rust-fat-pointer-vs-cpp-vptr"></a>
### `3.2` [Bridge 2] C++ 객체 내장 `vptr`에서 Rust 분리형 Fat Pointer로: 데이터와 행동의 직교 분리

대수적 데이터 타입(`struct`·`enum`)으로 도메인을 모델링했다면, 다형성(Polymorphism) 구현 시 핵심 설계 질문은 **"런타임 메타데이터를 메모리의 어디에 둘 것인가"**입니다.

[`languages/cpp.md`](./cpp.md)(`5.1`, `5.5`절)의 상속 기반 가상 함수(`virtual`)는 **데이터 레이아웃과 동적 디스패치를 객체 내부에 결합**해, `virtual` 선언 시 모든 인스턴스 첫 워드(`8B`)에 숨은 `vptr`이 내장되며 세 가지 비용이 따릅니다.

1. **정적 경로의 객체 팽창과 캐시 밀도 저하:** 정적 호출 때도 인스턴스마다 `8B` `vptr`이 붙습니다. `u32`+`f32` `8B` 구조체에 가상 인터페이스를 입히면 `16B`로 배증되어 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cache-line-aos-soa-simd)(`0.8`절) `64B` 캐시 라인 적재량이 8개에서 4개로 반감됩니다.
2. **Object Slicing(객체 잘림):** `Derived`를 `Base` 값이나 `std::vector<Base>`에 복사하면 파생 필드가 잘리고 `vptr`도 `Base`로 덮어써집니다.
3. **사후 확장 불가:** 외부 구조체·원시 타입(`u64`)은 기반 클래스를 상속하게 고칠 수 없어 래퍼와 힙 할당이 강제됩니다.

Rust는 **데이터(`struct`/`enum`)와 행동(`trait`)을 직교(Orthogonal) 분리**했습니다. 트레잇을 여럿 구현해도 **인스턴스엔 `vptr`이 0B 추가**되며, 정적 경로에서는 순수 데이터만 밀집 배치되고 동적 다형성 경계에서만 **포인터(`&dyn Trait`, `Box<dyn Trait>`)에 `(data_ptr, vtable_ptr)` Fat Pointer(`16B`)**를 형성합니다. 평소 `Vec<MetricPoint>`(`8B`)를 순회하다 직렬화 경계에서만 `&dyn WireEncode`를 넘기거나 `u64`에 로컬 트레잇을 사후 부착할 수 있습니다.

```rust
#[derive(Debug, Clone, Copy)]
pub struct MetricPoint {
    pub ts_sec: u32,
    pub value: f32,
}

pub trait WireEncode {
    fn encode_into(&self, out: &mut Vec<u8>);
}

impl WireEncode for MetricPoint {
    fn encode_into(&self, out: &mut Vec<u8>) {
        out.extend_from_slice(&self.ts_sec.to_le_bytes());
        out.extend_from_slice(&self.value.to_le_bytes());
    }
}

// 상속이 아닌 분리형 계약이므로 원시 타입(u64)에도 래퍼 없이 사후 부착 가능
impl WireEncode for u64 {
    fn encode_into(&self, out: &mut Vec<u8>) {
        out.extend_from_slice(&self.to_le_bytes());
    }
}

// 트레잇을 구현해도 인스턴스 내부에 vptr(8B)이 내장되지 않아 순수 데이터 크기 8B 유지
const _: () = assert!(std::mem::size_of::<MetricPoint>() == 8);
// 동적 다형성이 필요한 참조 지점에서만 (data_ptr, vtable_ptr) 16B Fat Pointer 구성
const _: () = assert!(std::mem::size_of::<&dyn WireEncode>() == 16);
```

---

<a id="monomorphization-vs-dyn-trait-object-safety"></a>
### `3.5` 단형화(`impl Trait` / 제네릭) vs `dyn Trait` Fat Pointer(`16B`)와 Object Safety 규칙

`3.2` 위에서 Rust는 **컴파일 타임 단형화(정적 디스패치)**와 **런타임 vtable 참조(동적 디스패치)** 중 하나를 명시 선택합니다. 기계어 생성과 메모리 제약을 구분해야 성능 병목과 `E0038` 에러를 함께 제어합니다.

제네릭(`fn send<T: FrameCodec>(c: &T)`)과 인자 `impl Trait`(`fn send(c: &impl FrameCodec)`)는 **단형화(Monomorphization)**로 동작해, 구체 타입마다 전용 함수를 복제 생성하고 직접 호출(`call`)로 치환합니다. 반환 `-> impl FrameCodec`도 추상 계약만 노출하되 내부에서는 **단일 구체 반환 타입(Opaque Return Type)**으로 정적 고정됩니다(`if` 분기별 이종 타입 반환 불가). 단형화는 **인라인(Inlining)**·상수 전파·SIMD 벡터화로 핫 루프 처리량을 극대화하지만, 타입 조합이 늘면 Code Bloat로 `I-Cache` 미스와 빌드·링크 시간이 증가합니다.

`&dyn Trait`·`Box<dyn Trait>`은 런타임 **동적 디스패치**입니다. `dyn Trait`은 크기를 모르는 `!Sized`(DST)여서 반드시 참조·스마트 포인터 뒤에 놓이며, 64비트에서는 `16B` **Fat Pointer `(data_ptr, vtable_ptr)`**로 구성됩니다.

- **`data_ptr`(`8B`):** 구체 타입 인스턴스의 스택·힙 메모리 주소입니다.
- **`vtable_ptr`(`8B`):** `.rodata` 영역에 생성된 `(구체 타입, 트레잇)` 전용 vtable 주소입니다. 헤더에는 ① **`drop_in_place: unsafe fn(*mut ())`**, ② **`size: usize`**, ③ **`align: usize`**가 배치되고, 그 뒤로 메서드 함수 포인터 슬롯이 이어집니다.

단일 vtable과 호출 규약을 맞추려면 트레잇이 **Object Safety**(1.82 이후 **Dyn-Compatibility**) 3대 조건을 충족해야 합니다.

1. **`Sized` 슈퍼트레잇 금지 (`trait MyTrait: Sized` 불가):** `dyn MyTrait`이 `!Sized`이므로 `Sized` 요구와 충돌합니다(`Clone`이 `Sized`를 요구해 `dyn Clone` 불가).
2. **제네릭 메서드 금지 (`fn read_from<R: Read>(&self, r: R)` 불가):** 가능한 구체 타입 `R`이 열려 있어 고정 슬롯 vtable에 단형화 포인터를 미리 채울 수 없습니다.
3. **포인터 없는 값 `Self` 금지 (`fn duplicate(&self) -> Self` 불가):** `Self` 크기를 몰라 반환 슬롯을 예약할 수 없고 인자 `other: Self`의 타입 일치도 검증할 수 없습니다. 단, 메서드에 **`where Self: Sized` 바운드**를 붙이면 vtable 슬롯에서 제외되어 구체 타입 헬퍼와 `dyn Trait`을 공존시킬 수 있습니다.

실무 대안 두 가지를 함께 씁니다. 구현체 집합이 내부 소수 후보로 닫혀 있으면 `Box<dyn FrameCodec>` 대신 **정적 `enum` 디스패치(`match`)**로 힙 할당을 없애고 분기 최적화를 살립니다. 또 런타임 조건에 따라 파일·널 싱크를 고를 때도 `Box<dyn Write>` 대신 구체 타입 지역 변수를 분기별 지연 초기화한 뒤 **`&mut dyn std::io::Write`로 묶는 온스택 동적 디스패치**를 쓰면 힙 할당 `0회`로 처리할 수 있습니다.

```rust
use std::fs::File;
use std::io::{self, Write};
use std::path::Path;

pub trait FrameCodec {
    fn encode_payload(&self, input: &[u8], out: &mut Vec<u8>);

    // ❌ 컴파일 에러(E0038): 제네릭 메서드가 vtable 대상에 포함되면 dyn FrameCodec 생성 불가
    // fn decode_from<R: io::Read>(&self, reader: R) -> io::Result<Vec<u8>>;

    // 방어 기법: where Self: Sized로 고정 크기 vtable 슬롯에서 제외하여 dyn 호환성 유지
    fn into_boxed(self) -> Box<dyn FrameCodec>
    where
        Self: Sized + 'static,
    {
        Box::new(self)
    }
}

pub struct LengthPrefixedCodec;
impl FrameCodec for LengthPrefixedCodec {
    fn encode_payload(&self, input: &[u8], out: &mut Vec<u8>) {
        out.extend_from_slice(&(input.len() as u32).to_be_bytes());
        out.extend_from_slice(input);
    }
}

// 힙 할당(Box<dyn Write>) 없이 지연 초기화된 스택 지역 변수를 &mut dyn Write로 통합
pub fn emit_audit_frame(
    codec: &dyn FrameCodec,
    payload: &[u8],
    log_path: Option<&Path>,
) -> io::Result<()> {
    let mut file_sink;
    let mut null_sink;

    // 선택된 분기의 구체 변수만 초기화해 불필요한 파일 오픈과 Box 힙 할당을 동시에 회피
    let writer: &mut dyn Write = match log_path {
        Some(path) => {
            file_sink = File::create(path)?;
            &mut file_sink
        }
        None => {
            null_sink = io::sink();
            &mut null_sink
        }
    };

    let mut buf = Vec::with_capacity(4 + payload.len());
    codec.encode_payload(payload, &mut buf);
    writer.write_all(&buf)
}
```

---

<a id="coherence-orphan-rule-and-newtype"></a>
### `3.8` 크레이트 간 일관성(Coherence): Orphan Rule(고아 규칙)과 Newtype 도메인 격리

`3.2`처럼 사후 트레잇 구현을 무제한 허용하면 `auth_sdk`와 `billing_sdk`가 모두 외부 타입 `Vec<u8>`에 외부 트레잇 `Display`·`Hash`를 다르게 구현했을 때 링크 시 어느 심볼을 호출할지 결정할 수 없습니다. 특히 `HashMap<K, V>`를 주고받을 때 `K`의 `Hash`·`Eq`가 다르면 키 유실·불변식 붕괴(**타입 일관성(Coherence) 붕괴**)가 발생합니다.

이를 막기 위해 Rust는 **"의존성 그래프 전체에서 트레잇·구체 타입 쌍의 `impl`은 최대 1개"**라는 법칙과 **Orphan Rule(고아 규칙)**을 강제합니다. `impl Trait for Type`이 성립하려면 **`Trait` 또는 `Type` 중 최소 하나가 로컬 크레이트 소유여야 하며(`E0117`)**, 덕분에 제3자 크레이트 추가로 기존 트레잇 해석이 깨질 위험이 없습니다.

외부 타입(`Vec<u8>`, `u64`)에 외부 트레잇을 입히는 표준 해법은 단일 필드 튜플 구조체로 감싸 로컬 타입으로 만드는 **Newtype 패턴**입니다. 나아가 Newtype은 **원시 타입 집착(Primitive Obsession)** 장애를 정적 차단합니다.

- **명목적 식별자 격리:** [`languages/js-ts.md`](./js-ts.md)(`9.1절` Branded Types)에서는 `unique symbol` 교차 타입이 필요했지만, Rust는 `pub struct UserId(pub u64);`와 `pub struct OrderId(pub u64);`만으로 런타임 비용 없는 별개 명목 타입이 됩니다. `cancel_order(actor: UserId, order: OrderId)`에 인자를 뒤바꿔 넘기면 컴파일 에러(`E0308`)로 즉시 검출됩니다.
- **불변식 각인(Parse, don't validate):** 비공개 필드(`struct TenantSlug(String);`)와 검증 생성자(`try_new`)만 열면, 하위 함수는 `TenantSlug` 타입만으로 검증 통과 여부를 추가 분기 없이 신뢰할 수 있습니다.

반면 **도메인 Newtype에 `Deref`/`DerefMut`를 무분별하게 구현하는 것은 안티패턴**입니다. Deref Coercion이 `&mut TenantSlug`를 `&mut String`으로 암묵 변환하므로 `DerefMut<Target = String>`을 열면 외부에서 `clear()`·`push_str()`로 불변식을 깨뜨릴 수 있고, `Deref<Target = u64>`는 `UserId`·`OrderId`를 `&u64` 함수로 흘려보내 격리를 무력화합니다. `Deref`는 `Box<T>`·`Arc<T>`·`MutexGuard<T>` 같은 스마트 포인터에만 두고, Newtype에는 필요한 트레잇만 `#[derive]`하며 읽기는 `as_str()`·`get()`으로 명시 노출해야 합니다.

```rust
use std::fmt;

// ❌ 컴파일 에러(E0117): 외부 트레잇(Display)을 외부 타입(Vec<u8>)에 직접 구현 불가 (Orphan Rule)
// impl fmt::Display for Vec<u8> { ... }

// 1. 원시 정수(u64)를 명목적 Newtype으로 분리해 인자 순서 뒤바뀜 버그를 원천 차단
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct UserId(pub u64);

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub struct OrderId(pub u64);

pub fn verify_cancel_request(actor: UserId, target: OrderId) -> bool {
    // ❌ 만약 호출부에서 verify_cancel_request(OrderId(99), UserId(1))로 넘기면 즉시 컴파일 거부!
    actor.0 != 0 && target.0 != 0
}

// 2. 비공개 필드 Newtype: DerefMut를 구현하지 않아 검증된 도메인 불변식을 끝까지 보호
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct TenantSlug(String);

impl TenantSlug {
    pub fn try_new(raw: &str) -> Result<Self, &'static str> {
        if raw.is_empty() || raw.len() > 32 {
            return Err("tenant slug must be 1..=32 ASCII bytes");
        }
        if !raw.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-') {
            return Err("tenant slug allows only 'a'-'z', '0'-'9', and '-'");
        }
        Ok(Self(raw.to_owned()))
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}

// TenantSlug는 현재 크레이트 소유 타입이므로 외부 트레잇 Display 구현이 합법 통과
impl fmt::Display for TenantSlug {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}
```

---

<a id="repr-rust-niche-repr-c-transparent"></a>
### `4.1` 메모리 배치와 ABI 통제: `#[repr(Rust)]` 니치 최적화 vs `#[repr(C)]` vs `#[repr(transparent)]`

`3.8`의 Newtype이 무비용이어도 저수준 시스템·FFI에서는 **`size_of` 일치와 필드 오프셋·레지스터 호출 규약(ABI) 일치**를 구분해야 하며, 이는 `#[repr(...)]`로 통제합니다.

기본 **`#[repr(Rust)]`**는 [`languages/c.md`](./c.md)(`2.9절`)의 C 선언 순서 고정(`(u8, u64, u8)` → 패딩 `14B` 포함 `24B`)과 달리 **필드 순서를 재배치할 권한을 컴파일러에 위임**합니다. 따라서 `u64`(`8B`)를 오프셋 `0`에 두고 두 `u8`을 묶어 후미 패딩 `6B`만 남긴 `16B`로 압축합니다.

또 하나의 압축이 **니치 최적화(Niche Optimization)**입니다. 니치는 타입이 가질 수 없는 금지 비트 패턴으로, `&T`·`Box<T>`·`NonNull<T>`·`fn()`·`NonZeroU64`는 **`0`(`NULL`)이 금지**됩니다. 일반 `Option<u64>`는 태그+패딩으로 `16B`지만 `Option<&T>`·`Option<Box<T>>`·`Option<NonZeroU64>`는 **`0`을 `Option::None` 판별자로 재활용해 `8B`**로 압축되며, `Option<bool>`(`2..=255` 니치)도 `1B`를 유지합니다.

이 최적화는 **외부 경계에서 독**이 됩니다.

1. **`#[repr(Rust)]` 경계 노출 금지:** 컴파일러 버전·제네릭 인스턴스마다 필드 배치가 바뀔 수 있으므로 C FFI나 `mmap`·패킷 헤더로 직접 캐스팅하면 메모리 오염이 납니다.
2. **`#[repr(C)]` 오프셋 고정:** C 라이브러리·커널 구조체(`epoll_event`, `iovec`) 매핑에는 **`#[repr(C)]`**로 C17 선언 순서·패딩을 고정해야 합니다. 단, [`languages/c.md`](./c.md)(`2.9절`)처럼 패딩 바이트는 미초기화 쓰레기 값이므로 `&[u8]` 직렬화 시 패딩 제로화 없이는 정보 유출(Info Leak)과 UB가 발생합니다.
3. **`#[repr(transparent)]`와 레지스터 ABI:** 단일 필드 Newtype(`UserId(u64)`)을 어트리뷰트 없이(또는 `#[repr(C)]`로) `extern "C"`에 넘기면, [`languages/c.md`](./c.md)(`8.5절`) 규약상 `size_of`·`align_of`가 같아도 스칼라와 1필드 구조체의 레지스터/스택 ABI 분류가 달라질 수 있습니다. **`#[repr(transparent)]`**는 비제로 크기(Non-ZST) 필드 하나(`PhantomData` 등 `0B`·정렬 `1` ZST 동반 가능)만 감싼 래퍼에 적용되어 **크기·정렬과 CPU 레지스터 ABI까지 내부 필드와 일치**시키며, `NonZeroU64` 기반이면 `Option<Wrapper>`의 `8B` 니치 레이아웃도 유지합니다.

```rust
use std::marker::PhantomData;
use std::mem::{align_of, size_of};
use std::num::NonZeroU64;

// 1. #[repr(C)]: 선언 순서 고정 -> [u8(1B) + pad(7B) + u64(8B) + u8(1B) + pad(7B)] = 24B
#[repr(C)]
pub struct CFrameHeader {
    pub version: u8,
    pub seq_no: u64,
    pub flags: u8,
}

// 2. 기본 #[repr(Rust)]: 컴파일러가 [u64(8B) + u8(1B) + u8(1B) + pad(6B)]로 자동 재배치 = 16B
pub struct RustFrameHeader {
    pub version: u8,
    pub seq_no: u64,
    pub flags: u8,
}

const _: () = assert!(size_of::<CFrameHeader>() == 24 && align_of::<CFrameHeader>() == 8);
const _: () = assert!(size_of::<RustFrameHeader>() == 16 && align_of::<RustFrameHeader>() == 8);

// 3. 니치(Niche) 최적화 검증: 금지된 0 비트 패턴을 Option::None 판별자로 재활용해 8B 유지
const _: () = assert!(size_of::<Option<u64>>() == 16);       // 니치 없음 -> 태그 + 패딩 8B 추가
const _: () = assert!(size_of::<Option<&u64>>() == 8);       // NULL(0) 니치 활용 -> 1워드 압축
const _: () = assert!(size_of::<Option<Box<u64>>>() == 8);   // NULL(0) 니치 활용 -> 1워드 압축
const _: () = assert!(size_of::<Option<NonZeroU64>>() == 8); // 0 비트 패턴 활용 -> 1워드 압축

// 4. #[repr(transparent)]: ZST(PhantomData)를 동반해도 내부 NonZeroU64와 메모리·레지스터 ABI 일치
pub enum EpollSlotTag {}

#[repr(transparent)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct NativeHandle<Tag>(NonZeroU64, PhantomData<Tag>);

// Option<NativeHandle<_>>도 8B 니치 최적화가 유지되어 C 측 uint64_t(0 == NULL 핸들) ABI와 직결
const _: () = assert!(size_of::<Option<NativeHandle<EpollSlotTag>>>() == 8);

extern "C" {
    fn c_WaitHandle(handle: Option<NativeHandle<EpollSlotTag>>) -> i32;
}
```

---

<a id="asref-borrow-and-cow-zero-copy"></a>
### `4.4` 읽기 경로 Zero-Copy와 쓰기 시점 복제: `AsRef`/`Borrow` 경계와 `Cow<'a, B>`

레이아웃을 압축했더라도(`4.1`), 경계마다 `String`·`Vec<u8>`을 할당하면 할당자 경합과 캐시 오염이 지연을 지배합니다. `AsRef`·`Borrow`와 `Cow<'a, B>`는 **선행 할당을 없애고 실제 변경 시에만 복제 비용을 내는** 표준 도구입니다.

첫째는 **입력의 슬라이스 일반화**입니다. 읽기 함수가 `&String`·`&Vec<u8>`을 받으면 리터럴(`&'static str`)이나 링버퍼 슬라이스도 억지 힙 할당을 해야 하지만, **`&str`·`&[u8]`**로 받으면 `String`·`Vec<u8>`은 `Deref`로 무비용 통과하고 리터럴·스택 배열도 무할당으로 수용됩니다.

경로처럼 여러 타입(`&str`, `String`, `PathBuf`)을 받을 때는 **`AsRef<T>`**(`fn has_wal_extension<P: AsRef<Path>>(path: P)`)를 씁니다. 이때 제네릭 본문이 크면 `3.5` 단형화로 코드가 복제되므로, **다형적 얇은 래퍼(`path.as_ref()`) + 단형적 비제네릭 내부 함수(`fn inner(path: &Path)`)**로 분리해 편의성과 바이너리 크기를 함께 지킵니다.

시그니처가 같은 **`Borrow<Q>`**가 별도로 존재하는 이유는 **동치·순서·해시 보존 계약** 때문입니다. `Borrow<Q>`는 `&Q`의 **`Hash`·`Eq`·`Ord` 결과가 `Self`와 반드시 일치해야** 하며(`AsRef`는 무제약), `HashMap<String, u64>::get`이 `K: Borrow<Q>`를 요구하므로 `String` 할당 없이 `&str`만으로 `O(1)` 버킷 조회가 가능합니다.

둘째는 **"대부분 원본 통과, 간혹 수정이 필요한 경로"**를 담당하는 **`std::borrow::Cow<'a, B>`**(Clone-on-Write)입니다. HTTP 헤더 정리나 UTF-8 복구(`String::from_utf8_lossy`)처럼 대부분 무수정이지만 예외적 재할당이 필요한 경로에서 `B: 'a + ToOwned + ?Sized` 위에서 두 변형을 갖습니다.

- **`Cow::Borrowed(&'a B)`:** 원본 슬라이스(`&'a str`, `&'a [u8]`)만 참조합니다(힙 할당 **`0회`**).
- **`Cow::Owned(<B as ToOwned>::Owned)`:** 변경 시 할당된 소유 컨테이너(`String`, `Vec<u8>`)를 보유합니다.

읽기 경로에선 `Deref`로 일반 `&str`처럼 읽고, 수정 시 **`to_mut()`**를 부르면 `Borrowed`일 때만 `to_owned()`로 1회 복제해 `Owned`로 바꾼 뒤 `&mut String`을 돌려주며 이미 `Owned`면 제자리 수정합니다.

단, 두 가지 함정을 피해야 합니다.

1. **수명 `'a` 전염:** 단기 파싱 뷰엔 `Cow<'a, str>`이 맞지만 전역 캐시나 `tokio::spawn`(`'static` 요구) 모델에 넣으면 수명 `'a`가 전염되어 원본 버퍼를 붙잡습니다. 장기 상태엔 정적 문자열만 무할당 공유하는 **`Cow<'static, str>`**나 불변 공유 슬라이스 **`Arc<str>`**을 씁니다.
2. **습관적 `.into_owned()`:** 하위 함수가 `Cow::Borrowed`로 아낀 값을 읽기 전용 호출부가 `.into_owned()`로 받으면 즉시 힙 복제가 실행됩니다. 로깅·직렬화 끝단에서는 `&*cow`나 `cow.as_ref()`로 소비합니다.

```rust
use std::borrow::Cow;
use std::collections::HashMap;
use std::path::Path;

// 1. AsRef<Path> 다형적 래퍼 + 비제네릭 내부 함수 분리로 호출자 할당과 단형화 코드 팽창 동시 억제
pub fn is_segment_file<P: AsRef<Path>>(path: P) -> bool {
    fn check_inner(p: &Path) -> bool {
        p.extension().is_some_and(|ext| ext == "seg")
    }
    check_inner(path.as_ref())
}

// 2. Borrow<str>의 Hash·Eq 보존 계약 덕분에 String 키 맵을 &str만으로 무할당 조회
pub fn tenant_rate_limit(limits: &HashMap<String, u32>, tenant_key: &str) -> u32 {
    limits.get(tenant_key).copied().unwrap_or(100)
}

// 3. Cow<'a, str>: 정상 경로는 힙 할당 0회, 수정 필요 시에만 최초 1회 지연 복제(to_mut)
pub fn sanitize_header_token(raw: &str) -> Cow<'_, str> {
    // 공백 슬라이싱 자체는 원본 버퍼 부분 참조이므로 힙 할당 없음
    let mut token = Cow::Borrowed(raw.trim_matches(' '));

    // 제어 문자가 섞인 예외 입력에서만 최초 1회 String 할당 후 Owned 전환
    if token.contains(['\r', '\n']) {
        token.to_mut().retain(|c| c != '\r' && c != '\n');
    }
    // 이미 위에서 Owned로 전환되었다면 두 번째 to_mut()는 재할당 없이 제자리 소문자 변환
    if token.as_bytes().iter().any(|b| b.is_ascii_uppercase()) {
        token.to_mut().make_ascii_lowercase();
    }
    token
}
```

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **데이터·행동 직교 분리** | `struct`/`enum`에 숨은 `vptr`을 넣지 않고 동적 호출 경계 포인터에만 `vtable` 결합 | C++식 내장 `vptr`(`8B`)로 소형 구조체 배열 캐시 밀도 반감 및 값 복사 시 Object Slicing | 순수 데이터 밀집 배열(`Vec<T>`) 유지 + 필요 경계에서만 트레잇 뷰 사후 부착 |
| **단형화 vs `dyn Trait`** | 제네릭은 타입별 기계어 복제·인라인, `&dyn Trait`은 `(data_ptr, vtable_ptr)` `16B` 간접 호출 | 과도한 제네릭으로 `I-Cache` 압박·빌드 지연, 또는 루프 내 `Box<dyn>` 남발로 힙 할당 병목 | 닫힌 집합은 `enum` 분기, 조건부 I/O 싱크는 지역 변수 지연 초기화 + `&mut dyn Write` 온스택 처리 |
| **Orphan Rule & Newtype** | 트레잇·대상 타입 중 최소 하나가 로컬 크레이트 소유여야 `impl` 허용(Coherence 수호) | 원시 `u64` 식별자 인자 순서 뒤바뀜 사고, Newtype에 `DerefMut` 구현해 검증 불변식 파괴 | 명목적 `UserId(u64)` 분리, 비공개 필드 + `try_new` 생성자 + 명시적 `as_str()`만 노출 |
| **`repr` 레이아웃·ABI** | `repr(Rust)`는 필드 재배치·니치(`0` 비트 패턴) 압축, `repr(C)`는 오프셋 고정, `repr(transparent)`는 단일 필드 ABI 일치 | `repr(Rust)` 구조체를 FFI/네트워크 헤더에 직접 매핑해 오프셋 오염, Newtype FFI 레지스터 규약 불일치 | C 구조체 매핑은 `#[repr(C)]`, FFI 통과 단일 필드 Newtype(`PhantomData` 포함)은 `#[repr(transparent)]` 필수 |
| **`AsRef`/`Borrow` & `Cow`** | `Borrow`는 `Hash`·`Eq` 일치 보장, `Cow<'a, B>`는 정상 경로 `Borrowed`(`0` 할당) 후 `to_mut()` 지연 복제 | `&String` 인자 강제로 호출자 힙 할당 유발, 장기 보관 구조체에 `Cow<'a, str>` 넣어 수명 `'a` 전염 | 입력은 `&str`/`AsRef`(+ 비제네릭 내부 함수), 장기 상태는 `Arc<str>`/`Cow<'static, str>`, 소비 시 `&*cow` 유지 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 트레잇에 제네릭 메서드가 하나라도 있으면 왜 `dyn Trait`으로 만들 수 없으며, 트레잇을 쪼개지 않고 우회하는 방법은 무엇인가요?**
>   **A.** `dyn Trait`의 vtable은 컴파일 타임에 크기가 고정된 함수 포인터 배열이어야 하는데 제네릭 메서드는 호출될 구체 타입 조합이 열려 있어 슬롯을 미리 채울 수 없기 때문이며, 해당 메서드에 `where Self: Sized` 바운드를 붙이면 vtable 생성 대상에서 제외되어 `dyn Trait`과 공존할 수 있습니다.
> * **Q. 단일 필드 Newtype `struct UserId(u64);`는 이미 크기가 `8B`인데 C FFI 함수 인자로 넘길 때 왜 굳이 `#[repr(transparent)]`를 붙여야 하나요?**
>   **A.** 메모리 크기와 정렬이 같더라도 플랫폼 호출 규약(ABI)에서는 원시 스칼라 `u64`와 1필드 구조체를 전달하는 CPU 레지스터/스택 분류가 달라질 수 있으므로, 메모리 레이아웃뿐 아니라 레지스터 전달 ABI까지 내부 `u64`와 일치함을 보장하려면 `#[repr(transparent)]`가 필수입니다.
> * **Q. 도메인 검증을 거친 `TenantSlug(String)` Newtype에 편의상 `Deref`와 `DerefMut`를 구현하면 왜 위험한가요?**
>   **A.** 역참조 강제 변환으로 내부 `String`의 `clear()`나 `push_str()` 같은 모든 가변 메서드가 외부에 그대로 노출되어 `try_new` 검증 생성자가 보장하던 도메인 불변식이 우회·파괴되기 때문입니다.
> * **Q. `AsRef<str>`과 `Borrow<str>`은 메서드 시그니처가 같은데 왜 분리되어 있고 `HashMap::get`은 왜 `Borrow`를 요구하나요?**
>   **A.** `AsRef`는 단순 참조 변환만 뜻하는 반면 `Borrow`는 빌려온 참조의 `Hash`, `Eq`, `Ord` 결과가 원본 소유 타입과 동일하다는 의미론적 계약을 추가로 보장하므로, `String` 키로 저장된 버킷을 `&str` 해시값만으로 안전하게 찾으려면 `Borrow`가 필요합니다.
> * **Q. 메모리 절약을 위해 도메인 상태 구조체의 모든 문자열 필드를 `Cow<'a, str>`로 바꾸면 항상 `String`보다 유리한가요?**
>   **A.** 단기 요청 파싱 뷰에서는 힙 할당을 없애 유리하지만, 장기 보관 캐시나 `tokio::spawn`(`'static` 요구)을 거치는 구조체에 넣으면 수명 `'a`가 상위 타입 전체로 전염되어 원본 버퍼 해제를 막으므로 장기 상태에는 `Arc<str>`이나 `Cow<'static, str>`이 더 적합합니다.

---

## 구획 4. 대수적 에러 계층, 정수·형변환·UTF-8 안전성, 직렬화 신뢰 경계 (`4.6 → 5.8`)

---

<a id="result-vs-panic-boundary"></a>
### `4.6` [Bridge 3] 무시되는 에러 코드(C)와 숨겨진 예외 경로(C++/JS)를 넘어서: `Result<T, E>`와 `panic!`의 경계

소유권과 트레이트 경계로 정상 경로의 메모리 안전성을 확보했다면, 다음 질문은 **"네트워크 단절, 디스크 풀, 손상된 패킷처럼 실패가 일상인 서버에서 에러 경로는 어떤 메모리 표현과 제어 흐름을 가져야 하는가"**입니다. 선행 언어들의 해법은 크게 두 갈래로 나뉘었으나 둘 다 대규모 프로덕션에서 구조적 한계를 드러냈습니다.

첫 번째 갈래인 C([`languages/c.md`](./c.md) `9.2`, `10.0`절)는 정수 반환값(`-1`, `NULL`)과 스레드 로컬 변수 `errno`로 실패를 전달합니다. 이 방식은 **유효 결과값과 에러 상태가 타입 시스템에서 분리되지 않은 채 공존**한다는 치명적 약점을 안고 있습니다. 호출자가 반환값 검사를 빼먹어도 컴파일이 그대로 통과해 미초기화 출력 포인터(`out_ptr`)를 읽게 되고, 중간에 로깅 등 다른 시스템 콜이 끼어들면 `errno`가 덮어써져 원인이 유실됩니다. 두 번째 갈래인 C++([`languages/cpp.md`](./cpp.md) `2.6`, `2.9`절)와 JavaScript/TypeScript([`languages/js-ts.md`](./js-ts.md))의 예외 던지기(`throw` / `try-catch`)는 무시되는 반환값 문제를 피하려다 **함수 시그니처에 드러나지 않는 비지역 제어 흐름 점프(Non-local Jump)**를 끌어들였습니다. 시그니처만 보고는 내부 깊숙한 함수가 어떤 예외를 던질지 알 수 없고, 예외 발생 시 런타임이 DWARF `.eh_frame` 언와인딩 테이블을 역추적하며 콜 스택을 찢고 올라오는 동안 반쯤 수정된 객체의 불변식이 깨지기 쉽습니다.

Rust는 실패를 **예상 가능한 복구 대상 실패(`Result<T, E>`)**와 **코드 계약·불변식 위반 버그(`panic!`)**로 엄격히 이원화해 두 결함을 함께 해결합니다.

1. **복구 가능한 실패 — 합타입 `Result<T, E>`와 일반 분기 전파(`?`):** 소켓 타임아웃이나 잘못된 사용자 입력은 버그가 아니라 처리해야 할 정상 도메인 분기입니다. `Result<T, E>`는 메모리에 판별자(Discriminant)와 함께 `Ok(T)` **또는** `Err(E)` 중 하나만 배타적으로 담는 대수적 합타입(Sum Type) 값이며, `NonZeroU64`나 참조(`&T`, `Box<T>`)처럼 빈 비트 패턴(Niche)이 있으면 추가 태그 바이트조차 쓰지 않습니다. 타입 정의 자체에 `#[must_use]`가 붙어 있어 반환된 `Result`를 무시하면 즉시 컴파일 경고가 발생합니다. 또한 `?` 연산자는 스택 언와인딩이 아니라 컴파일러가 `match` 분기와 `From::from(err)` 자동 변환 조기 반환을 인라인 생성하는 문법 설탕이므로, CPU 수준에서는 예측 가능한 일반 조건 분기(`cbz`/`jne`)로 컴파일됩니다.
2. **불변식 위반 버그 — 스레드 격리·중단용 `panic!`:** 슬라이스 경계 초과나 내부 자료구조 모순처럼 **"코드 자체에 결함이 있어 실행을 이어가면 상태 오염으로 번지는 상황"**에만 `panic!`을 씁니다. 기본 설정인 `panic = "unwind"`는 현재 스레드의 스택만 역순으로 거슬러 올라가며 지역 변수의 `Drop`을 실행하고 스레드/태스크 경계(`JoinHandle`)에서 격리합니다. 반면 `panic = "abort"`는 언와인딩 테이블을 제거해 바이너리를 줄이고 즉시 프로세스를 종료시켜 상위 슈퍼바이저가 깨끗한 컨테이너를 재기동하는 크래시-온리([`02-storage-and-data-pipelines.md`](../cs/systems/02-storage-and-data-pipelines.md#wal-and-buffer-pool) WAL 복구 모델) 모델과 결합됩니다.

프로덕션 서버에서 가장 위험한 안티패턴은 **외부 입력 경계(HTTP 헤더, JSON 파서, 쿼리 파라미터)에서 편의상 `.unwrap()`이나 `.expect()`를 호출하는 것**입니다. 악성 클라이언트가 조작된 요청 한 건만 보내도 워커 태스크가 즉시 패닉하며, 패닉 당시 `std::sync::Mutex` 가드를 쥐고 있었다면 락이 중독(`PoisonError`)되어 후속 정상 요청까지 연쇄 실패(DoS)합니다. 프로덕션에서 `.expect("불변식 근거")`는 부팅 시 정적 정규식 컴파일처럼 **"실패 원인이 외부 입력이 아닌 명백한 코드 버그임이 증명된 지점"**에만 제한적으로 허용해야 합니다.

```rust
use std::num::ParseIntError;

#[derive(Debug, PartialEq, Eq)]
pub enum HeaderError {
    MissingDelimiter,
    EmptyVersion,
    InvalidNumber(ParseIntError),
}

impl From<ParseIntError> for HeaderError {
    fn from(err: ParseIntError) -> Self {
        Self::InvalidNumber(err)
    }
}

#[derive(Debug, PartialEq, Eq)]
pub struct FrameHeader {
    pub version: u8,
    pub payload_len: usize,
}

// #[must_use]인 Result 반환: 호출자가 결과를 버리면 컴파일러가 즉시 경고
pub fn parse_frame_header(raw: &str) -> Result<FrameHeader, HeaderError> {
    // ❌ 안티패턴: raw.split_once(':').unwrap() -> 악성 요청 1건에 워커 태스크 패닉!
    let (ver_str, len_str) = raw.split_once(':').ok_or(HeaderError::MissingDelimiter)?;
    if ver_str.is_empty() {
        return Err(HeaderError::EmptyVersion);
    }

    // `?`는 언와인딩 없이 From::from 변환 후 일반 분기 명령으로 조기 반환
    let version = ver_str.parse::<u8>()?;
    let payload_len = len_str.parse::<usize>()?;

    debug_assert!(ver_str.len() <= 3, "u8 파싱 통과 후 내부 계약 확인");
    Ok(FrameHeader { version, payload_len })
}
```

---

<a id="thiserror-library-vs-anyhow-application"></a>
### `4.9` 라이브러리 `thiserror` 구조화 열거형 vs 애플리케이션 `anyhow` 컨텍스트 체인

`?` 연산자가 `From::from`으로 에러를 상위 계층에 전달한다면(`4.6`), 다계층 서버에서는 곧바로 **"각 계층의 에러를 구체적인 `enum`으로 유지할 것인가, 하나의 동적 에러 객체로 지울(Type Erasure) 것인가"**라는 설계 문제가 뒤따릅니다. 기준은 명확합니다. **"호출자가 에러 종류에 따라 코드로 복구 분기(`match`)를 타야 하는가, 아니면 운영자에게 실패 맥락을 보고해야 하는가"**에 따라 라이브러리와 애플리케이션 계층을 분리합니다.

1. **라이브러리·도메인 계층 (`thiserror` 스타일 정적 `enum` 에러):** 스토리지 엔진, 인증 모듈, 프로토콜 클라이언트처럼 상위 호출자가 **일시 오류(지수 백오프 재시도)와 영구 오류(즉시 `404`/`401` 반환)를 정적으로 분기**해야 하는 계층은 구조화된 `enum`을 노출합니다. `Display`와 `std::error::Error::source()`를 구현해 하위 원인 체인을 노출하고 `From`으로 하위 에러를 감싸며, 실무에서는 `thiserror` 크레이트(`#[derive(Error)]`, `#[from]`, `#[source]`)가 이 표준 구현을 런타임 비용 없이 생성합니다. 공개 라이브러리 에러 열거형에는 **`#[non_exhaustive]`**를 붙여 두어야 차후 에러 변형을 추가해도 외부 호출자의 `match`가 깨지지 않습니다.
2. **최상위 애플리케이션·CLI·배치 계층 (`anyhow` 컨텍스트 체인):** 바이너리 진입점(`main`), 배치 워커, 마이그레이션 도구처럼 에러별 복구 분기 대신 **"어느 샤드 설정 파일을 읽다 실패했는지"** 문맥을 쌓아 로그·트레이스에 남기는 종단 계층에는 `anyhow::Result<T>`를 씁니다. `anyhow::Error`는 `16B` Fat Pointer인 `Box<dyn Error + Send + Sync>`와 달리 vtable·원인 에러·컨텍스트 체인을 단일 힙 할당에 묶고 스택에는 **단 1워드(`8B` Thin Pointer)**만 남깁니다. 이때 즉시 문자열을 만드는 `.context(format!(...))` 대신 실패 시에만 클로저를 실행하는 **`.with_context(|| format!(...))`**를 써야 성공 경로의 힙 할당을 `0`으로 유지할 수 있습니다.

실무 설계에서 특히 주의해야 할 **두 가지 핵심 함정**이 있습니다.

* **함정 ① 거대 에러 변형으로 인한 `Result` 스택 비대화(`clippy::result_large_err`):** `Result<T, E>`의 스택 크기는 `max(size_of::<T>(), size_of::<E>())`에 태그 정렬을 더한 값입니다. `Ok(u64)`(`8B`)를 반환하는 핫 루프 함수라도 `Err(HugeError)` 변형 하나가 긴 문자열·경로·스냅샷을 직접 품어 `256B`가 되면, **에러가 나지 않는 99.99%의 성공 경로에서도 매 반환마다 `256B` 이상 스택 복사**가 일어나 CPU 캐시 효율([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cache-line-aos-soa-simd))이 급락합니다. 무거운 진단 상세 데이터는 `Box<ErrorDetail>`로 감싸 에러 타입 자체를 `16B` 안팎으로 유지해야 합니다.
* **함정 ② API 응답 상태 코드 변환의 `_ => 500` 와일드카드 누락:** 도메인 에러를 HTTP 응답(예: RFC 9457 `ProblemDetails`)으로 변환하는 `match` 끝에 `_ => 500` 와일드카드를 두면, 신규 변형(`RateLimited`, `PayloadTooLarge` 등)을 추가했을 때 컴파일 경고가 전혀 뜨지 않고 프로덕션에서 클라이언트 과실 요청이 전부 `500` 에러로 둔갑해 알람 폭풍을 부릅니다. 내부 도메인 에러 변환에서는 와일드카드를 빼고 **모든 변형을 명시적으로 매칭**해 상태 코드와 헤더(`Retry-After` 등) 지정을 컴파일 타임에 강제해야 합니다.

```rust
use anyhow::Context;
use std::{error::Error, fmt, io, mem::size_of};

#[derive(Debug)]
pub struct IoDetail {
    pub path: String,
    pub source: io::Error,
}

// 1. 라이브러리 계층: 정적 분기용 enum + #[non_exhaustive] + Box 페이로드 경량화
#[non_exhaustive]
#[derive(Debug)]
pub enum StorageError {
    NotFound { key: u64 },
    RateLimited { retry_after_secs: u32 },
    Io(Box<IoDetail>), // 상세 페이로드를 힙으로 격리해 StorageError 크기를 16B로 억제
}

impl fmt::Display for StorageError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::NotFound { key } => write!(f, "key {key} not found"),
            Self::RateLimited { retry_after_secs } => write!(f, "retry after {retry_after_secs}s"),
            Self::Io(d) => write!(f, "io error on {}", d.path),
        }
    }
}

impl Error for StorageError {
    fn source(&self) -> Option<&(dyn Error + 'static)> {
        match self {
            Self::Io(d) => Some(&d.source),
            Self::NotFound { .. } | Self::RateLimited { .. } => None,
        }
    }
}

// 2. API 경계 망라적 매핑: `_ => 500` 와일드카드를 제거해 신규 에러 변형 누락을 컴파일 타임 차단
pub fn map_http_response(err: &StorageError) -> (u16, Option<(&'static str, u32)>) {
    let _ = [(); 16 - size_of::<StorageError>()];
    match err {
        StorageError::NotFound { .. } => (404, None),
        StorageError::RateLimited { retry_after_secs } => (429, Some(("Retry-After", *retry_after_secs))),
        StorageError::Io(_) => (503, None),
    }
}

// 3. 최상위 애플리케이션/배치 계층: anyhow::Result + 지연 평가 with_context 체인
pub fn bootstrap_shard(shard_id: u32, fail: Option<io::Error>) -> anyhow::Result<u64> {
    let res: Result<u64, StorageError> = match fail {
        Some(source) => Err(StorageError::Io(Box::new(IoDetail {
            path: format!("/data/shard-{shard_id}.wal"),
            source,
        }))),
        None => Ok(100),
    };
    res.with_context(|| format!("shard {shard_id} bootstrap failed"))
}
```

---

<a id="integer-overflow-release-wrapping-checked"></a>
### `5.2` 빌드 프로필에 따른 두 얼굴: 정수 오버플로 Release Wrapping과 `checked_` / `saturating_` / `wrapping_`

에러 타입 계층을 견고히 세웠더라도(`4.6`, `4.9`), 가장 일상적인 기본 산술 연산자(`+`, `-`, `*`)가 **로컬 테스트와 프로덕션 배포 바이너리에서 서로 다른 기계어로 컴파일된다**는 사실을 간과하면 심각한 보안·정합성 사고로 이어집니다.

C/C++([`languages/c.md`](./c.md) `1.0`절, [`languages/cpp.md`](./cpp.md))에서 부호 있는 정수 오버플로는 정의되지 않은 동작(UB)이라 최적화기가 방어 조건문까지 임의로 삭제하곤 합니다. Rust는 정수 오버플로를 **결코 UB로 두지 않되**, 디버깅 편의와 수치 연산 성능 사이의 타협으로 빌드 프로필별 이원 정책을 취합니다.

1. **`dev` / `test` 프로필 (`overflow-checks = true`):** `+`, `-`, `*` 연산마다 CPU 산술 플래그(`OF`/`CF`) 검사 분기를 삽입해 범위를 벗어나는 즉시 `panic!("attempt to add with overflow")`를 발생시킵니다.
2. **`release` / `bench` 프로필 (`overflow-checks = false`):** 매 연산 뒤의 패닉 분기가 루프 언롤링과 SIMD 자동 벡터화(Auto-vectorization)를 가로막지 않도록, 검사 분기를 생략하고 하드웨어 기본 명령어 그대로 **2의 보수 래핑(Wrap-around, `mod 2^N`)**으로 컴파일합니다(`255_u8 + 1 == 0`, `0_u64 - 1 == u64::MAX`).

실무 장애는 **"단위 테스트에서는 작은 입력만 들어와 통과했던 산술식이 프로덕션 `--release` 바이너리에서 악의적인 거대 입력을 만날 때"** 터집니다. 프레임 할당 크기를 `HEADER_LEN + count * elem_size`로 계산하면, 공격자가 보낸 큰 `count` 값에서 `count * elem_size`가 `usize::MAX`를 넘어 작은 양수(예: `16B`)로 조용히 래핑됩니다. 그 결과 최대 크기 검사를 우회해 과소 버퍼가 할당되거나, 결제·포인트 원장에서 부호 없는 잔액 차감 `balance - amount`가 언더플로를 일으켜 `u64::MAX`에 달하는 거대 잔액이 생성됩니다. `[profile.release]`에 `overflow-checks = true`를 전역 활성화하더라도 핫 루프 벡터화가 저하되고 래핑이 패닉(DoS)으로 바뀔 뿐 복구 가능한 `Result`가 되지는 않습니다.

따라서 핵심 경계에서는 빌드 프로필과 무관하게 동일한 동작을 보장하는 **3종 명시적 산술 API**로 의도를 고정해야 합니다.

* **`checked_add` / `checked_sub` / `checked_mul` (`-> Option<T>`):** 오버플로 자체가 거부해야 할 잘못된 입력인 경우입니다. 결제 금액·수수료 정산, 버퍼 할당 바이트 계산, WAL 프레임 길이 검증에 필수이며 `.ok_or(Error::Overflow)?`와 직결합니다.
* **`saturating_add` / `saturating_sub` / `saturating_mul` (`-> T`):** 상한(`T::MAX`)이나 하한(`T::MIN`, 부호 없는 정수는 `0`)에 값을 고정(Clamping)하는 것이 자연스러운 경우입니다. 지수 백오프 타임아웃 상한 고정이나, 희소 인덱스 이진 탐색 `partition_point(...).saturating_sub(1)`에서 `0 - 1` 언더플로를 막는 경계 연산에 적합합니다.
* **`wrapping_add` / `wrapping_mul` 및 `Wrapping<T>`:** CRC32C 체크섬, FNV-1a·SplitMix64 해시 믹서, PRNG처럼 **2의 보수 모듈로 순환 자체가 알고리즘 명세인 경우**입니다. Debug 테스트에서도 패닉하지 않으며 의도된 순환 산술임을 코드에 분명히 드러냅니다.

```rust
use std::num::Wrapping;

#[derive(Debug, PartialEq, Eq)]
pub enum FrameSizeError {
    Overflow,
    TooLarge,
}

// 1. checked_*: Release 래핑을 악용한 과소 버퍼 할당·길이 검증 우회 차단
pub fn checked_wal_frame_len(count: usize, elem_size: usize, limit: usize) -> Result<usize, FrameSizeError> {
    const HEADER_BYTES: usize = 16;
    let body = count.checked_mul(elem_size).ok_or(FrameSizeError::Overflow)?;
    let total = body.checked_add(HEADER_BYTES).ok_or(FrameSizeError::Overflow)?;
    if total > limit {
        return Err(FrameSizeError::TooLarge);
    }
    Ok(total)
}

// 2. saturating_*: 희소 인덱스 경계 클램핑(0 - 1 방지) 및 재시도 백오프 상한 고정
pub fn find_floor_block(sparse_keys: &[u64], target: u64) -> Option<usize> {
    if sparse_keys.is_empty() || target < sparse_keys[0] {
        return None;
    }
    Some(sparse_keys.partition_point(|&k| k <= target).saturating_sub(1))
}

pub fn clamp_backoff_ms(cur_ms: u64, factor: u64) -> u64 {
    cur_ms.saturating_mul(factor).min(60_000)
}

// 3. wrapping_* / Wrapping<T>: Debug 빌드에서도 패닉 없는 의도된 모듈로 해시 산술
pub fn fnv1a_64(bytes: &[u8]) -> u64 {
    let mut hash = Wrapping(0xcbf2_9ce4_8422_2325_u64);
    for &b in bytes {
        hash ^= Wrapping(u64::from(b));
        hash *= Wrapping(0x0100_0000_01b3_u64);
    }
    hash.0
}
```

---

<a id="try-from-casts-and-utf8-slice-safety"></a>
### `5.5` `as` 캐스팅의 묵시적 절단·부호 반전 차단(`TryFrom`)과 UTF-8 바이트 슬라이싱 패닉 방어

산술 오버플로를 `checked_*`로 통제했더라도(`5.2`), 정수 폭을 바꿀 때 습관적으로 쓰는 **`as` 캐스팅**과 문자열을 자르는 **바이트 슬라이싱(`&s[..n]`)**이 남아 있으면 각각 침묵의 데이터 변조와 런타임 패닉 장애를 일으킵니다.

첫째, 원시 **`as` 연산자는 범위 초과 시 아무런 경고 없이 비트를 잘라내거나 부호를 뒤집습니다.** `300_u16 as u8`(`0x012C -> 0x2C`)은 상위 비트가 절단되어 조용히 `44`가 되고, `-1_i32 as u32`는 2의 보수 비트열이 그대로 재해석되어 `u32::MAX`(`4,294,967,295`)로 둔갑합니다. 반대로 64비트 길이 `usize`를 `as i32`로 변환해 검증하면 큰 양수가 음수로 반전되어 상한 조건문(`len_i32 <= MAX`)을 그대로 통과합니다. 따라서 손실이 없음을 컴파일러가 보증하는 확대 변환(`u32::from(v_u16)`)에는 `From`을 쓰고, 축소·부호 교차 변환(`usize -> u16`, `i64 -> u64`)에는 범위 초과 시 `Err(TryFromIntError)`를 강제하는 **`TryFrom`**을 사용해야 합니다. 아울러 `clippy::cast_possible_truncation`, `clippy::cast_sign_loss` 린트로 무분별한 `as`를 CI에서 정적 차단하는 것이 안전합니다.

둘째, Rust의 `str`과 `String`은 **"내부 바이트 배열이 항상 유효한 UTF-8 시퀀스"**라는 타입 불변식을 유지합니다. 문자열 슬라이싱 `&s[..10]`은 문자 개수가 아닌 **`O(1)` 바이트 오프셋**으로 동작하되, 불변식이 깨지지 않도록 해당 오프셋이 UTF-8 문자 시작 경계인지(`10xxxxxx` 연속 바이트가 아닌지) 런타임에 검사해 어긋나면 즉시 **`panic!`**을 일으킵니다. 영문(`1B`)으로만 테스트한 `&title[..10]` 요약 로직이 프로덕션에서 한글(`3B`, 예: `'한'`)이나 이모지(`4B`, 예: `'🦀'`) 입력을 만나면 글자 중간 바이트를 찔러 워커 태스크가 패닉하는 다국어 DoS 장애가 터집니다. 고정 위치 조회에는 `Option<&str>`을 돌려주는 `s.get(..n)`을, 최대 바이트 예산 절단에는 유효 경계만 순회하는 `s.char_indices()`를 사용해야 합니다.

이와 함께 네트워크 입력 경계에서는 타입 변환 시 **표현 정규화(Canonicalization)**도 필수입니다. 듀얼 스택 소켓에서는 동일 루프백·내부망 IPv4 주소가 `::ffff:127.0.0.1` 같은 IPv4-mapped IPv6(`Ipv6Addr`)로 유입될 수 있습니다. `IpAddr::V4`만 검사하면 SSRF 차단 필터나 Rate Limit 키가 우회되므로, 수신 직후 `Ipv6Addr::to_ipv4_mapped()`로 표준 `IpAddr::V4`로 정규화해 단일 표현 위에서 정책을 판정해야 합니다.

```rust
use std::net::IpAddr;
use std::num::TryFromIntError;

// 1. TryFrom: `as u8`의 상위 비트 침묵 절단이나 부호 반전을 컴파일러 강제 Result로 차단
pub fn encode_short_len(len: usize) -> Result<u8, TryFromIntError> {
    // ❌ 위험: len as u8 -> 300바이트 입력이 패닉도 없이 44바이트로 위조됨
    u8::try_from(len)
}

// 2. UTF-8 안전 절단: .get(..max_bytes) 빠른 경로 + .char_indices() 문자 경계 탐색
pub fn safe_utf8_prefix(s: &str, max_bytes: usize) -> &str {
    if s.len() <= max_bytes {
        return s;
    }
    if let Some(aligned) = s.get(..max_bytes) {
        return aligned;
    }
    let mut end = 0;
    for (idx, ch) in s.char_indices() {
        if idx + ch.len_utf8() > max_bytes {
            break;
        }
        end = idx + ch.len_utf8();
    }
    &s[..end]
}

// 3. 듀얼 스택 IP 정규화: `::ffff:a.b.c.d`를 표준 IPv4로 변환해 SSRF·레이트리밋 우회 방어
pub fn normalize_client_ip(ip: IpAddr) -> IpAddr {
    match ip {
        IpAddr::V6(v6) => v6.to_ipv4_mapped().map(IpAddr::V4).unwrap_or(IpAddr::V6(v6)),
        v4 => v4,
    }
}
```

---

<a id="serde-trust-boundary-and-untagged-pitfalls"></a>
### `5.8` 직렬화 신뢰 경계: `serde` 태그 분기(`untagged` 백트래킹 함정)와 `deny_unknown_fields` 호환성 트레이드오프

외부 원시 바이트가 강타입 Rust 구조체로 진입하는 마지막 관문이 `serde` 역직렬화 경계입니다. `serde`는 각 타입 전용 `Visitor` 상태 머신을 정적 생성하여, 중간 AST(`Value`) 생성 없이 입력 스트림을 단일 패스로 읽어 구조체에 꽂아 넣는 Zero-Copy(`&'de str`) 파싱을 지원합니다. 그러나 다형성 태그 방식과 미지 필드 정책을 잘못 고르면 메모리 폭증이나 롤링 배포 중단 사고가 발생합니다.

첫째, **`#[serde(untagged)]`는 단일 패스와 Zero-Copy를 깨뜨리는 백트래킹 함정**입니다. 판별자 태그 없이 열거형을 파싱하려면 첫 변형 실패 시 스트림을 되감아야 하므로, `serde`는 서브트리 전체를 **`Content`라는 내부 동적 힙 버퍼에 통째로 적재**한 뒤 위에서부터 변형별 파싱을 순차 재시도합니다. 그 결과 ① 대용량 중첩 JSON에서 힙 할당이 폭증하고 원본 버퍼 대신 `Content`를 읽느라 `&'de str` Zero-Copy가 막히며, ② 상위 변형이 하위 변형의 필드 부분집합이면 항상 상위 변형으로 조용히 오매칭되어 필드가 증발하고, ③ 전부 실패하면 구체적 원인 대신 `"data did not match any variant"`라는 모호한 에러만 남습니다. 따라서 프로토콜에는 내부 태그(`#[serde(tag = "kind")]`)나 인접 태그(**`#[serde(tag = "kind", content = "payload")]`**)를 두어 첫 태그에서 `O(1)`로 분기해야 합니다.

둘째, **`#[serde(deny_unknown_fields)]`와 스트림 종료 검증의 호환성 트레이드오프**입니다. 로컬 설정 파일(TOML/YAML)이나 인증·권한 변경 명령 DTO에서는 오타(`enable_tls_verfiy`)가 기본값으로 무시되는 사고와 필드 스머글링을 막기 위해 `deny_unknown_fields`가 매우 유용합니다. 여기에 본문 읽기 전 바이트 상한(`MAX_JSON_BYTES`) 선검사와, 첫 객체 파싱 직후 `Deserializer::end()`로 `{"role":"user"}{"role":"admin"}` 같은 후행 토큰 잔존을 거절하는 단일 객체 경계 검증을 결합하면 엄격한 Fail-Closed 파서가 완성됩니다.

반면 **무중단 롤링 배포되는 일반 API DTO나 이벤트 스트림에 `deny_unknown_fields`를 무분별하게 붙이면 전방 호환성(Forward Compatibility)이 파괴됩니다.** 카나리 서버나 신규 클라이언트가 선택적 필드 하나만 먼저 추가해 보내도, 아직 떠 있는 구버전 서버들이 전부 `400 Bad Request (unknown field)`로 요청을 거부해 배포 장애가 터집니다. 따라서 **설정·보안 명령 경계**는 `deny_unknown_fields` + 바이트 상한 + `end()`로 잠그고, **진화하는 일반 API·이벤트 경계**는 명시적 태그 열거형(`#[serde(other)]` 미지 변형 폴백 포함)과 미지 필드 무시(기본값)로 분리해야 합니다.

```rust
// #[derive(Deserialize)]
// #[serde(tag = "kind", content = "payload")] -> untagged Content 힙 버퍼링 없이 O(1) 분기
#[derive(Debug, PartialEq, Eq)]
pub enum WireEvent<'de> {
    GrantRole { uid: u64, role: &'de str }, // 단일 패스 유지로 입력 슬라이스 Zero-Copy(&'de str) 차용
    Revoke { uid: u64 },
    Unknown, // #[serde(other)] 대응: 신버전이 보낸 미지 이벤트 변형을 롤링 배포 중 안전 흡수
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum BoundaryMode {
    StrictSecurity,    // 설정·인증 명령: deny_unknown_fields + 후행 토큰 차단
    RollingCompatible, // 일반 API·이벤트: 신규 필드 무시로 전방 호환성 유지
}

#[derive(Debug, PartialEq, Eq)]
pub enum ParseErr {
    TooLarge(usize),
    MissingTag,
    UnknownField(String),
    TrailingTokens,
    Malformed,
}

// 바이트 상한 선검사 + 태그 O(1) 분기 + 미지 필드 정책 + end() 후행 토큰 차단을 구현한 경계 파서
pub fn decode_frame<'de>(raw: &'de str, max_len: usize, mode: BoundaryMode) -> Result<WireEvent<'de>, ParseErr> {
    if raw.len() > max_len {
        return Err(ParseErr::TooLarge(max_len));
    }
    let (body, trailing) = raw.trim().split_once(';').ok_or(ParseErr::Malformed)?;
    if !trailing.is_empty() {
        return Err(ParseErr::TrailingTokens); // serde Deserializer::end() 대응: 다중 객체 스머글링 거절
    }

    let (mut kind, mut uid, mut role) = (None, None, None);
    for pair in body.split(',').filter(|s| !s.is_empty()) {
        let (k, v) = pair.split_once('=').ok_or(ParseErr::Malformed)?;
        match k {
            "kind" => kind = Some(v),
            "uid" => uid = Some(v.parse::<u64>().map_err(|_| ParseErr::Malformed)?),
            "role" => role = Some(v),
            extra if mode == BoundaryMode::StrictSecurity => {
                return Err(ParseErr::UnknownField(extra.to_string()));
            }
            _ => {}
        }
    }

    match kind.ok_or(ParseErr::MissingTag)? {
        "GrantRole" => Ok(WireEvent::GrantRole {
            uid: uid.ok_or(ParseErr::Malformed)?,
            role: role.ok_or(ParseErr::Malformed)?,
        }),
        "Revoke" => Ok(WireEvent::Revoke { uid: uid.ok_or(ParseErr::Malformed)? }),
        _ if mode == BoundaryMode::RollingCompatible => Ok(WireEvent::Unknown),
        _ => Err(ParseErr::Malformed),
    }
}
```

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`Result<T, E>` vs `panic!`** | 복구 대상 실패는 `#[must_use]` 합타입 값과 `?` 일반 분기로 전파, 불변식 버그만 `panic!` 격리 | 외부 입력 파서/핸들러의 `.unwrap()` 호출로 악성 요청 1건에 워커 패닉 및 `Mutex` 중독 연쇄 실패 | 입력 경계 `.unwrap()` 금지, `?` + `ok_or`로 값 수준 에러 반환 |
| **`thiserror` vs `anyhow`** | 라이브러리는 분기용 정적 `enum`(`source` 체인), 앱 진입점은 `8B` 포인터 `anyhow` 문맥 적재 | 거대 에러 변형으로 성공 경로 스택 비대화, `_ => 500` 와일드카드로 신규 에러 상태 코드 누락 | 큰 에러 페이로드는 `Box` 격리, 공개 에러 `#[non_exhaustive]`, 상태 코드 망라적 `match` |
| **정수 오버플로 프로필** | 기본 `+`/`-`/`*`가 Debug에선 패닉, `--release`에선 `2^N` 2의 보수 래핑으로 컴파일 | Release 전용 `count * size` 래핑으로 과소 버퍼 할당·상한 우회 및 잔액 언더플로 사고 | 크기·금액은 `checked_*`, 타임아웃·이진탐색 경계는 `saturating_*`, 해시·CRC는 `wrapping_*` |
| **`TryFrom` & UTF-8 경계** | `as`는 무검증 비트 절단·부호 반전, `&s[..n]`은 UTF-8 문자 경계 위반 시 즉시 런타임 패닉 | `usize as i32` 부호 반전 검증 우회, 한글(`3B`)·이모지(`4B`) 슬라이싱 시 다국어 DoS 패닉 | 축소·교차 변환에 `TryFrom` + Clippy 린트, 문자열 절단에 `.get(..n)` / `.char_indices()`, IP에 `to_ipv4_mapped` |
| **`serde` 신뢰 경계** | `untagged`는 `Content` 힙 버퍼링 후 순차 재시도, `deny_unknown_fields`는 미지 필드 즉시 거부 | `untagged` 메모리 폭증·Zero-Copy 파괴·오매칭, 공용 API에 `deny_unknown_fields` 적용 시 롤링 배포 `400` 장애 | 내부/인접 태그 `O(1)` 분기, 설정·보안 명령만 `deny_unknown_fields` + 바이트 상한 + `end()` 검증 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `Result<u64, BigError>`를 반환하는 함수가 거의 항상 `Ok`만 반환하는데도 성능이 떨어질 수 있나요?**
>   **A.** 네, 합타입인 `Result`의 스택 크기는 가장 큰 변형인 `BigError`에 맞춰 결정되므로, 성공 경로에서도 매 호출마다 큰 스택 복사가 반복되어 상세 에러 데이터는 `Box`로 감싸 콜드 패스로 격리해야 합니다.
> * **Q. 단위 테스트(`cargo test`)를 통과한 산술 코드가 왜 프로덕션(`--release`)에서만 버퍼 크기 검증 우회나 금액 오류를 일으키나요?**
>   **A.** 기본 산술 연산자는 테스트 프로필에서만 오버플로 패닉 검사를 켜고 `--release`에서는 성능과 벡터화를 위해 2의 보수 래핑으로 컴파일하므로, 크기·금액 계산에는 반드시 `checked_*`를 명시해야 합니다.
> * **Q. 문자열 앞부분을 잘라 미리보기를 만들 때 `&title[..10]`을 쓰면 왜 다국어 환경에서 서버 장애가 나나요?**
>   **A.** Rust의 문자열 슬라이싱은 바이트 오프셋 기준이며 유효 UTF-8 불변식을 지키기 위해 한글(`3B`)이나 이모지(`4B`)의 중간 바이트를 가리키면 즉시 패닉하므로, `.get(..n)`이나 `.char_indices()`로 문자 경계를 맞춰 잘라야 합니다.
> * **Q. 보안 강화를 위해 모든 API 요청 DTO에 `#[serde(deny_unknown_fields)]`를 붙이는 것이 좋은가요?**
>   **A.** 설정 파일이나 고위험 인증 명령에서는 오타와 스머글링을 막아 유용하지만, 롤링 배포되는 일반 API·이벤트 DTO에 붙이면 신버전이 추가한 필드를 구버전 서버가 전부 `400`으로 거부해 전방 호환성이 깨지므로 경계별로 분리해야 합니다.

---

# Part 2. 비동기 상태 머신(`Future` · `Pin`)과 Tokio 런타임 엔지니어링

## 구획 5. Poll 기반 지연 `Future` 상태 머신, `Waker` 계약, 자기참조 프레임과 `Pin` (`6.0 → 7.2`)

---

<a id="pull-future-state-machine-compilation"></a>
### `6.0` [Bridge 4] JS Eager `Promise`에서 Rust Zero-Cost Pull `Future`로: `.await`는 어떤 상태 머신으로 컴파일되는가

[`languages/js-ts.md`](./js-ts.md)(`2.5 ~ 3.1`)의 JS `Promise`는 **즉시 실행(Eager/Push) 힙 모델**로 (1) 첫 `await`까지 즉시 실행되고, (2) 중첩 `async`/`.then()`마다 힙 할당이 늘며, (3) V8·`libuv` 종속이라 `io_uring`·베어메탈 교체가 불가하고, (4) `Promise.race` 패배 시 `AbortSignal` 없이는 취소되지 않습니다(`3.4`).

반면 Rust `async fn`은 **지연 폴링(Lazy/Pull) 상태 머신**으로 호출 시 실행 없이 `core::future::Future` 값을 스택에 반환해 `.await`·`Future::poll` 전까지 부수 효과가 없습니다. 컴파일러(MIR 코루틴 패스)는 `.await` 휴지점별 단일 `enum`(`Unresumed`, `Suspend0`, `Suspend1`, `Returned`, `Panicked`)에 **생존 변수·하위 `Future`만** 패킹하고 비중첩 슬롯을 재사용합니다.

* **평탄화 단일 할당:** 중첩 `outer`/`mid`/`leaf`가 상위 `enum`에 인라인돼 컴파일 타임에 크기가 확정되며, `tokio::spawn` 외 추가 힙 할당은 `0`회입니다.
* **런타임 분리:** `std`는 `Future`·`Waker` 규약만 정의하므로 `no_std`(`Embassy`), 작업 훔치기(`Tokio`), 스레드 샤딩(`Glommio`/`monoio`) 모두 동일 문법을 씁니다.
* **`Drop` 즉시 취소:** `poll` 중단 후 `drop`하면 현재 배리언트의 하위 `Future`·지역 소멸자가 즉시 실행됩니다(구획 6 `tokio::select!` 토대).

첫째, `record_audit_log(req);`처럼 `.await`·`tokio::spawn` 없이 호출만 하면 즉시 드롭돼 무실행됩니다(`#[must_use]`를 `let _ =`로 덮으면 무음 유실). 둘째, `[0u8; 65536]` 배열을 쥔 채 `.await`를 넘으면 상태 머신이 `64KB` 이상으로 커져(`clippy::large_futures`) `memcpy`·스택 오버플로 위험이 크므로 `Vec<u8>`·`Box<[u8]>`(`16~24B` 포인터)로 분리합니다.

```rust
use std::future::Future;
use std::pin::Pin;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::task::{Context, Poll};

// 1회 Pending 후 Ready를 반환하는 최소 단위 리프 Future (Unpin)
struct YieldOnce {
    polled: bool,
    val: u64,
}

impl Future for YieldOnce {
    type Output = u64;
    fn poll(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<u64> {
        if self.polled {
            Poll::Ready(self.val)
        } else {
            self.polled = true;
            cx.waker().wake_by_ref();
            Poll::Pending
        }
    }
}

// 컴파일러가 `async fn calc(base: u64, hits: &AtomicUsize) -> u64`를 변환한 상태 머신의 실체
enum CalcStateMachine<'a> {
    Unresumed { base: u64, hits: &'a AtomicUsize },
    WaitingFirst { scaled: u64, sub_fut: YieldOnce }, // .await 너머 살아남는 변수만 보존
    Done,
}

impl Future for CalcStateMachine<'_> {
    type Output = u64;

    fn poll(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<u64> {
        let this = self.get_mut(); // 모든 필드가 Unpin이므로 안전하게 가변 참조 획득
        loop {
            match this {
                CalcStateMachine::Unresumed { base, hits } => {
                    hits.fetch_add(1, Ordering::Relaxed); // 첫 poll 호출 시점에야 비로소 실행 시작!
                    let scaled = *base * 2;
                    *this = CalcStateMachine::WaitingFirst {
                        scaled,
                        sub_fut: YieldOnce { polled: false, val: 10 },
                    };
                }
                CalcStateMachine::WaitingFirst { scaled, sub_fut } => {
                    match Pin::new(sub_fut).poll(cx) {
                        Poll::Pending => return Poll::Pending, // 현 상태 그대로 보존한 채 스레드 반납
                        Poll::Ready(delta) => {
                            let out = *scaled + delta;
                            *this = CalcStateMachine::Done;
                            return Poll::Ready(out);
                        }
                    }
                }
                CalcStateMachine::Done => panic!("완료된 Future를 재폴링하면 계약 위반입니다"),
            }
        }
    }
}

pub fn verify_lazy_semantics() -> usize {
    let side_effects = AtomicUsize::new(0);
    // 호출만 하고 poll(.await)하지 않으면 side_effects는 여전히 0 (JS Promise와의 결정적 차이)
    let unused_fut = CalcStateMachine::Unresumed { base: 21, hits: &side_effects };
    drop(unused_fut); // 실행 없이 즉시 취소 및 소멸
    side_effects.load(Ordering::Relaxed)
}
```

---

<a id="future-poll-waker-lost-and-spurious-wakeup"></a>
### `6.3` `Future::poll`과 `Waker` 깨움 계약: Lost Wakeup(영구 행)과 Spurious Wakeup(CPU 100%) 방어

바쁜 폴링 없이 `O(1)`로 태스크를 깨우려면 이벤트 통지가 필요합니다. `Future::poll(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Self::Output>`에서 실행기는 `Ready(T)`(완료·재폴링 금지)면 종료하고 `Pending`이면 런큐에서 빼 유휴(Parked) 전환 후 깨움 없이는 재폴링하지 않습니다.

`cx`의 `Waker`는 태스크 포인터(`*const ()`)와 `RawWakerVTable`(`clone`, `wake`, `wake_by_ref`, `drop`)로 실행기와 무관하게 `wake()`로 재진입을 요청합니다. I/O 리액터(`epoll`/`kqueue`/`io_uring`, [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#epoll-readiness-limits))는 `cx.waker().clone()`을 보관해 이벤트 시 깨우며, `select!` 등에서 바뀔 수 있어 `Pending` 전 `will_wake()`로 최신화합니다.

수동 `Future`·FFI에서는 두 장애를 막아야 합니다.

1. **Lost Wakeup(영구 행):** `ready == false` 확인 뒤 `Waker` 등록 전 생산자가 `ready = true`·빈 슬롯 `wake()`를 끝내면 신호가 증발하므로, **`Waker` 선등록 후 플래그를 재확인(Double-Check)**합니다.
2. **자가 깨움 스핀과 Spurious Wakeup:** 리액터 없이 `wake_by_ref()` 후 `Pending`을 반복하면 CPU `100%` 스핀·Tail Latency 악화가 납니다(`yield_now()`와 구분). 가짜 깨움으로 미준비 호출되므로 상태 재검사로 **멱등성**을 유지합니다.

```rust
use std::future::Future;
use std::pin::Pin;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::task::{Context, Poll, Waker};

pub struct SignalShared {
    ready: AtomicBool,
    waker: Mutex<Option<Waker>>,
}

pub struct SignalFuture {
    shared: Arc<SignalShared>,
}

impl SignalShared {
    pub fn new() -> Arc<Self> {
        Arc::new(Self {
            ready: AtomicBool::new(false),
            waker: Mutex::new(None),
        })
    }

    // 백그라운드 워커/콜백 스레드에서 완료 통지
    pub fn notify_ready(&self) {
        self.ready.store(true, Ordering::Release);
        if let Some(waker) = self.waker.lock().unwrap().take() {
            waker.wake(); // 실행기 런큐에 태스크 재진입 요청
        }
    }
}

impl Future for SignalFuture {
    type Output = ();

    fn poll(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<()> {
        // 1차 고속 경로 확인 (Spurious Wakeup 시에도 안전하게 재검사됨)
        if self.shared.ready.load(Ordering::Acquire) {
            return Poll::Ready(());
        }

        // ❌ 안티패턴 A: 상태만 보고 Waker 등록 없이 Pending 반환 -> 영구 행(Lost Wakeup)
        // ❌ 안티패턴 B: cx.waker().wake_by_ref(); return Poll::Pending; -> CPU 100% 스핀 루프

        // 정석 방어선: (1) 최신 Waker를 먼저 슬롯에 등록 (동일 대상이면 클론 생략)
        {
            let mut guard = self.shared.waker.lock().unwrap();
            match guard.as_ref() {
                Some(old) if old.will_wake(cx.waker()) => {}
                _ => *guard = Some(cx.waker().clone()),
            }
        }

        // (2) Waker 등록 직후 ready 플래그 2차 재확인 -> 등록 직전 도착한 알림 유실 원천 차단!
        if self.shared.ready.load(Ordering::Acquire) {
            Poll::Ready(())
        } else {
            Poll::Pending
        }
    }
}
```

---

<a id="self-referential-futures-and-pin-unpin"></a>
### `6.6` 자기참조(Self-Referential) 비동기 프레임과 `Pin<P>` / `Unpin`의 메모리 고정 불변식

`Future::poll`이 **`self: Pin<&mut Self>`**를 요구하는 이유는 `.await`를 넘는 지역 참조의 **자기참조 구조체**를 보호하기 위함입니다.

```rust
pub async fn read_header(stream: &mut tokio::net::TcpStream) -> std::io::Result<u8> {
    use tokio::io::AsyncReadExt;
    let mut buf = [0u8; 64];
    stream.read(&mut buf).await?; // buf에 대한 가변 참조(&mut buf)를 쥔 채 .await 진입!
    Ok(buf[0])
}
```

`read_header`에는 `buf: [u8; 64]`와 하위 `Read<'a>`의 `buf_ptr: *mut u8`가 나란히 놓여 자기 필드를 가리킵니다(컴파일러 상태 머신만 예외). 첫 `poll` 전(`Unresumed`)에는 이동이 안전하나 이후 `mem::swap`·`Option::take` 시 단순 바이트 복사([`languages/cpp.md`](./cpp.md) 보정 없음)라 **댕글링 포인터**로 UAF·스택 오염이 터집니다.

투명 래퍼 **`Pin<P>`**(`Pin<&mut T>`, `Pin<Box<T>>`)가 이동을 봉쇄합니다.

* **`Pin` 불변식:** `T: !Unpin`은 `Pin<P>`부터 `Drop::drop`까지 주소 이동을 금지하며 `get_mut()` 비활성화로 `mem::swap`·`replace`를 컴파일 차단합니다.
* **`Unpin` 자동 트레잇:** 이동 안전한 대부분 타입(`i32`, `String`, `Vec<u8>`)이 자동 구현하며, 자기참조 상태 머신과 `PhantomPinned` 포함 타입만 `!Unpin`입니다.

첫째, 루프 밖 `Sleep`·`async` 블록을 `select!`에 넘길 때 로컬 스코프면 `std::pin::pin!`(`tokio::pin!`)으로 **힙 `0`할당** 고정하고, 재귀·이동 시만 `Box::pin`을 씁니다. 둘째, 필드 투영은 수동 `map_unchecked_mut` 대신 `pin-project-lite`로 `Drop`·`Unpin` UB를 막습니다.

```rust
use std::marker::PhantomPinned;
use std::pin::{pin, Pin};

// async 상태 머신의 자기참조 레이아웃을 축소한 구조체 (!Unpin)
pub struct SelfRefBuffer {
    buf: [u8; 16],
    buf_ptr: *const u8, // 같은 구조체 내부의 buf 필드 주소를 가리킬 포인터
    _pin: PhantomPinned, // !Unpin 강제: 안전한 &mut Self 추출 봉쇄
}

impl SelfRefBuffer {
    pub fn new(seed: u8) -> Self {
        // 초기화 전(첫 poll 이전 대응): 아직 자기참조 포인터가 설정되지 않아 이동해도 안전함
        Self {
            buf: [seed; 16],
            buf_ptr: std::ptr::null(),
            _pin: PhantomPinned,
        }
    }

    // 고정(Pin)된 뒤에만 자기참조 포인터를 현재 메모리 주소로 결속
    pub fn arm_self_ref(self: Pin<&mut Self>) {
        // SAFETY: 내부 값을 밖으로 이동시키지 않고, Unique 리태깅 이후에 포인터를 파생해 Stacked Borrows 태그 유효성 보존
        let this = unsafe { self.get_unchecked_mut() };
        this.buf_ptr = this.buf.as_ptr();
    }

    pub fn verify_address_intact(self: Pin<&Self>) -> u8 {
        assert!(
            std::ptr::eq(self.buf.as_ptr(), self.buf_ptr),
            "구조체가 이동되어 자기참조 포인터가 댕글링되었습니다!"
        );
        // SAFETY: Pin에 의해 소멸 시점까지 buf 주소 불변이 보장됨
        unsafe { *self.buf_ptr }
    }
}

pub fn run_stack_pinned_demo() -> u8 {
    // 힙 할당(Box::pin) 없이 스택 프레임에 즉시 고정 + 원본 변수 섀도잉으로 이동 차단
    let mut pinned_a = pin!(SelfRefBuffer::new(0x42));
    let mut pinned_b = pin!(SelfRefBuffer::new(0x99));

    pinned_a.as_mut().arm_self_ref();
    pinned_b.as_mut().arm_self_ref();

    // ❌ 컴파일 에러: SelfRefBuffer가 !Unpin이므로 get_mut() 호출 및 mem::swap 원천 불가!
    // std::mem::swap(pinned_a.as_mut().get_mut(), pinned_b.as_mut().get_mut());

    pinned_a.as_ref().verify_address_intact()
}
```

---

<a id="send-across-await-and-tokio-mutex"></a>
### `6.9` `.await` 경계의 `Send` 전파와 락 수명: `std::sync::MutexGuard` 보유 금지와 `tokio::sync::Mutex`(`lock_owned`)

Tokio **작업 훔치기** 스케줄러는 `.await` 전후 태스크를 다른 워커로 이주시켜 `tokio::spawn`이 `Future + Send + 'static`을 요구하며, 휴지점 **생존 필드가 모두 `Send`여야 `Future: Send`**입니다.

OS 뮤텍스(`pthread_mutex_t`, [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#futex-mutex-and-condvar))는 잠근 스레드가 해제해야 해 `std::sync::MutexGuard`가 `!Send`이며 `.await`를 넘기면 `spawn`이 거부됩니다. `current_thread`·`LocalSet`에서도 락을 쥔 채 `.await` 후 타 태스크가 `.lock()`을 부르면 유일 워커가 Futex 슬립에 빠져 **영구 데드락**에 빠집니다.

임계 구역 성격별 두 해법입니다.

1. **`.await` 없는 짧은 갱신 — `{ ... }` + `std::sync::Mutex`:** `tokio::sync::Mutex`는 세마포어·Waker 큐 때문에 짧은 구간에서 수 배 느리므로 `std::sync::Mutex`(`parking_lot`)를 `{ ... }` 블록에 가둬 `.await` 전 드롭합니다(`match m.lock()...` 임시값 수명 연장 주의).
2. **다단계 비동기 잠금 — ID 정렬 + `lock_owned` + 조기 `drop`:** 동적 잠금 수집에는 `tokio::sync::Mutex`의 **`Arc::lock_owned().await`**(`OwnedMutexGuard`)를 `Vec`에 담고 ID 오름차순 정렬로 환형 대기([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#futex-mutex-and-condvar))를 막으며, PG I/O(`300ms~2s`) 전 **`drop(guards)`**(`tx.commit().await`)로 락을 끊습니다.

```rust
use std::collections::HashMap;
use std::sync::{Arc, Mutex as StdMutex};

pub struct OrderService {
    // 1. 순수 인메모리 고속 조회/갱신용 동기 Mutex
    price_cache: Arc<StdMutex<HashMap<i64, u64>>>,
    // 2. 품목별 비동기 행 잠금 레지스트리
    row_locks: Arc<tokio::sync::Mutex<HashMap<i64, Arc<tokio::sync::Mutex<()>>>>>,
}

impl OrderService {
    async fn get_row_lock(&self, product_id: i64) -> Arc<tokio::sync::Mutex<()>> {
        let mut map = self.row_locks.lock().await;
        map.entry(product_id)
            .or_insert_with(|| Arc::new(tokio::sync::Mutex::new(())))
            .clone()
    }

    pub async fn reserve_and_charge(&self, mut item_ids: Vec<i64>) -> Result<u64, &'static str> {
        // [방어선 1] 환형 대기 데드락 원천 차단: 잠금 획득 전 ID 오름차순 정렬 및 중복 제거
        item_ids.sort_unstable();
        item_ids.dedup();

        // [방어선 2] lock_owned().await로 수명 제약 없는 OwnedMutexGuard 벡터 수집
        let mut acquired_guards = Vec::with_capacity(item_ids.len());
        for &pid in &item_ids {
            let lock_arc = self.get_row_lock(pid).await;
            acquired_guards.push(lock_arc.lock_owned().await);
        }

        // [방어선 3] std::sync::Mutex는 중괄호 스코프로 감싸 .await 전에 가드 즉시 소멸!
        // ❌ 컴파일 에러 예시: let g = self.price_cache.lock().unwrap(); 를 블록 밖에 두면 !Send
        let total_amount = {
            let cache = self.price_cache.lock().unwrap();
            item_ids.iter().filter_map(|id| cache.get(id)).sum::<u64>()
        }; // <-- 여기서 StdMutexGuard 즉시 Drop (전체 Future의 Send 보존)

        // [방어선 4] 느린 외부 PG 네트워크 I/O 진입 직전에 행 잠금 일괄 조기 해제!
        drop(acquired_guards);

        call_external_payment_gateway(total_amount).await
    }
}

async fn call_external_payment_gateway(amount: u64) -> Result<u64, &'static str> {
    tokio::time::sleep(tokio::time::Duration::from_millis(50)).await;
    Ok(amount)
}

pub fn assert_spawnable(svc: Arc<OrderService>) {
    // 모든 .await 경계에 !Send 가드가 없으므로 멀티스레드 tokio::spawn 완벽 통과
    tokio::spawn(async move {
        let _ = svc.reserve_and_charge(vec![20, 10, 20]).await;
    });
}
```

---

<a id="async-trait-rpitit-vs-box-future"></a>
### `7.2` [심화] 트레잇 내 비동기 디스패치: 정적 RPITIT(`async fn`) vs 동적 `BoxFuture`(`async-trait`)

구획 3(`3.5`)의 정적 대 `dyn` 분기는 비동기에서 더 엄격합니다. Rust 1.75+ 트레잇 `async fn`(RPITIT)은 구현체별 고유 익명 `Future`(`MemEngine::get` `16B` vs `RemoteEngine::get` `256B`)를 반환하는 **정적 디스패치**입니다.

`fetch<E: KvEngine>` 제네릭은 컴파일 타임에 인라인돼 **힙 `0`할당**이나, `Arc<dyn KvEngine>`은 반환 `Future` 크기가 달라 단일 vtable 슬롯 확정이 불가해 **Object Safety**에 위배됩니다.

런타임 다형성 경계에서는 `16B` Fat Pointer로 타입을 소거하는 **`BoxFuture<'a, T>`**(`#[async_trait]` 변환 결과)를 씁니다.

* `type BoxFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;`

실무 설계의 세 가지 제약입니다.

1. **할당 vs `enum`:** `ms` 단위 I/O는 `Box::pin`·이중 분기가 무의미하나 핫 루프(`next().await`)는 할당자 경합·캐시 미스로 급락합니다. 닫힌 집합이면 정적 `enum AnyEngine { Mem(MemEngine), Disk(DiskEngine) }`가 유리합니다.
2. **수명(`'a`) 캡처:** `BoxFuture<'a, ...>`는 `&self`·`key`에 묶이므로 `tokio::spawn`(`'static`)에는 호출 전 `Arc` 복제·`key.to_owned()` 후 `async move`에서 `.await`합니다.
3. **`Send`와 계층 분리:** `async fn`만 쓰면 `+ Send` 누락으로 `spawn`이 막히고, 고정하면 `Rc`·WASM 구현이 불가합니다. 핵심 트레잇은 `impl Future + Send`로 두고 동적 경계만 `DynKvEngine`(`BoxFuture`) 블랭킷 어댑터로 분리합니다.

```rust
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;

// 1. 핫 패스용 정적 디스패치 트레잇 (RPITIT: 힙 할당 0회 + 멀티스레드 Send 명시)
pub trait KvEngine: Send + Sync {
    fn get<'a>(&'a self, key: &'a str) -> impl Future<Output = Option<Vec<u8>>> + Send + 'a;
}

// ❌ 컴파일 에러: 구현체마다 반환 Future 크기가 달라 직접 dyn 객체화 불가 (Object Safety 위반)
// pub fn reject_direct_dyn(_engine: Arc<dyn KvEngine>) {}

// 2. 플러그인/DI 경계용 동적 타입 소거 별칭 (16B Fat Pointer + Box::pin 고정)
pub type BoxFuture<'a, T> = Pin<Box<dyn Future<Output = T> + Send + 'a>>;

pub trait DynKvEngine: Send + Sync {
    fn get_dyn<'a>(&'a self, key: &'a str) -> BoxFuture<'a, Option<Vec<u8>>>;
}

// 모든 정적 KvEngine 구현체에 대해 동적 어댑터를 자동 블랭킷 구현
impl<T: KvEngine> DynKvEngine for T {
    fn get_dyn<'a>(&'a self, key: &'a str) -> BoxFuture<'a, Option<Vec<u8>>> {
        Box::pin(self.get(key))
    }
}

pub struct MemEngine;
impl KvEngine for MemEngine {
    fn get<'a>(&'a self, key: &'a str) -> impl Future<Output = Option<Vec<u8>>> + Send + 'a {
        async move { Some(key.as_bytes().to_vec()) }
    }
}

// 내부 핫 루프: 제네릭 정적 디스패치 (0 Box 할당, 인라인 상태 머신)
pub async fn fast_lookup<E: KvEngine>(engine: &E, k: &str) -> Option<Vec<u8>> {
    engine.get(k).await
}

// 외곽 서비스 레지스트리: Arc<dyn DynKvEngine> 런타임 다형성 + tokio::spawn 연동
pub fn spawn_plugin_lookup(engine: Arc<dyn DynKvEngine>, key: String) {
    tokio::spawn(async move {
        let _val = engine.get_dyn(&key).await;
    });
}
```

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **Pull `Future` 상태 머신** | `async fn` 호출 시 실행 없이 지연(Lazy) `enum` 생성, `.await` 생존 변수만 인라인 패킹 (중간 힙 할당 `0`회, `drop` 즉시 취소) | `.await` 누락 시 코드 무실행 증발, 거대 스택 배열(`[u8; 65536]`) 보유 채 `.await` 시 상태 머신 비대화 및 스택 오버플로 | `#[must_use]` 경고 엄수, `.await` 경계를 넘는 대용량 버퍼는 `Vec<u8>` / `Box<[u8]>`로 힙 분리 |
| **`poll`과 `Waker` 계약** | `Poll::Pending` 반환 시 실행기 런큐에서 제거되며, 리액터에 저장된 `Waker::wake()` 호출 시에만 런큐 재진입 | 상태 확인과 Waker 저장 사이 경합으로 영구 행(Lost Wakeup), 리액터 없이 무조건 `wake_by_ref()` 호출 시 CPU `100%` 스핀 | **최신 `Waker` 선등록 후 완료 플래그 재확인(Double-Check)**, 가짜 깨움 대비 `poll` 루프 멱등성 유지 |
| **자기참조와 `Pin` / `Unpin`** | `.await` 너머 지역 참조 보유 시 상태 머신 내부 포인터가 자기 필드를 가리킴, `Pin<P>`가 `!Unpin` 타입의 `&mut` 추출·이동 봉쇄 | 첫 `poll` 후 상태 머신 이동(`memcpy`/`swap`) 시 옛 스택 주소를 덮어쓰는 Use-After-Free, 루프 내 `Box::pin` 남발 할당 병목 | 로컬 스코프 고정은 `std::pin::pin!` / `tokio::pin!`로 0-할당 처리, 수동 `unsafe` 프로젝션 대신 `pin-project-lite` 사용 |
| **`.await` 경계 `Send`와 락** | 워커 간 태스크 이주를 위해 `.await` 생존 필드는 모두 `Send` 필수 (`std::sync::MutexGuard`는 OS 스레드 종속이라 `!Send`) | `.await` 너머 동기 가드 보유 시 컴파일 거부 또는 단일 스레드 워커 영구 데드락, 외부 PG I/O 동안 행 잠금 장기 점유 | 짧은 메모리 조작은 `{ std::sync::Mutex }` 블록으로 `.await` 전 드롭, 다중 행 잠금은 ID 정렬 + `lock_owned` + 외부 I/O 전 `drop` |
| **비동기 트레잇 디스패치** | RPITIT(`async fn`)는 구현체별 고유 크기 상태 머신을 반환해 정적 제네릭 전용, `dyn Trait`에는 `BoxFuture` 타입 소거 필요 | 내부 스토리지 핫 루프에 `#[async_trait]`(`Box::pin`) 남용 시 할당자 경합, 반환 `Future`의 `+ Send` 누락 시 `tokio::spawn` 실패 | 핫 패스는 제네릭 `impl Future + Send` 또는 정적 `enum` 분기, 플러그인 외곽 경계만 `DynTrait`(`BoxFuture`) 어댑터 분리 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. JavaScript `Promise`와 비교했을 때 Rust의 `async/await`가 '제로 코스트 추상화'라고 불리는 물리적 근거는 무엇인가요?**
>   **A.** 매 비동기 단계마다 힙 객체와 콜백 큐를 동적 할당하는 Eager `Promise`와 달리, Rust는 중첩된 `async fn` 호출 체인 전체를 컴파일 타임에 크기가 확정된 단일 평탄화 `enum` 상태 머신으로 인라인 변환하여 태스크 생성 이후 중간 힙 할당 없이 폴링하기 때문입니다.
> * **Q. 커스텀 `Future`를 직접 구현할 때 `Poll::Pending`을 반환하기 직전에 왜 상태를 먼저 보고 `Waker`를 나중에 저장하면 안 되나요?**
>   **A.** 상태가 미완료임을 확인한 직후 `Waker`를 저장하기 전의 짧은 경쟁 구간에 생산자 스레드가 완료 처리와 빈 슬롯 `wake()`를 끝내 버리면 깨움 신호가 증발해 태스크가 영구 행(Lost Wakeup)에 빠지므로, 반드시 `Waker`를 먼저 등록한 뒤 완료 플래그를 재확인해야 합니다.
> * **Q. 왜 `Future::poll`은 첫 번째 인자로 `&mut Self` 대신 `Pin<&mut Self>`를 요구하며, 아직 폴링하지 않은 `Future`는 왜 이동해도 안전한가요?**
>   **A.** 첫 `poll`이 실행되어 `.await` 휴지점에 진입하면 상태 머신 내부 필드가 같은 구조체 안의 다른 지역 변수 필드를 가리키는 자기참조 포인터를 형성하므로 이후 이동(`memcpy`) 시 포인터가 댕글링되지만, 첫 `poll` 이전(`Unresumed`)에는 아직 자기참조 포인터가 생성되지 않았기 때문입니다.
> * **Q. `async fn` 안에서 공유 해시맵의 카운터만 1 올릴 때도 비동기 환경이니 `tokio::sync::Mutex`를 써야 하나요?**
>   **A.** 아닙니다. `.await`를 걸치지 않는 짧은 인메모리 연산에는 비동기 세마포어·Waker 큐 오버헤드가 큰 `tokio::sync::Mutex` 대신 고속 `std::sync::Mutex`를 쓰되, 중괄호 스코프로 `.await` 진입 전에 가드를 즉시 드롭하여 `Future: Send`를 유지하고 워커 블로킹을 막는 것이 정석입니다.
> * **Q. Rust 1.75부터 트레잇 안에 `async fn`을 기본 문법으로 쓸 수 있는데도 여전히 `BoxFuture`(`async-trait`)가 필요한 이유는 무엇인가요?**
>   **A.** 기본 트레잇 `async fn`(RPITIT)은 구현체마다 바이트 크기가 다른 익명 상태 머신을 반환해 단일 고정 vtable을 요구하는 `dyn Trait` 객체로 만들 수 없으므로, 런타임 다형성이 필요한 플러그인·어댑터 경계에서는 `Pin<Box<dyn Future + Send>>`로 크기와 타입을 소거해야 하기 때문입니다.

---

## 구획 6. Tokio 협력적 스케줄링, `select!` 취소 안전성, 배압과 구조적 종료 (`7.4 → 8.6`)

---

<a id="tokio-work-stealing-runtime-topology"></a>
### `7.4` [Bridge 5] 커널 선점 스레드에서 M:N Work-Stealing 협력적 실행기로: Tokio 런타임 내부 토폴로지

OS 커널 스레드(`pthread`) `1:1` 모델은 수만 개 소켓을 유지할 때 두 가지 물리적 한계에 부딪힙니다(문맥 전환·`CR3`·Futex 원리는 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#page-table-tlb-and-hugepages) `2.0`, `3.6`, `5.2` 참조). 첫째, 스레드당 기본 `8MB` 가상 스택 예약과 깊이별 `4KB` 페이지 커밋 비용이 드는 반면, `.await` 생존 변수만 담는 `Future` 상태머신은 수백 바이트에 그칩니다. 둘째, 소켓 신호마다 스레드가 깨어나면 문맥 교환으로 `64B` L1/L2 캐시 라인([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cache-line-aos-soa-simd) `0.8`)이 연쇄 축출됩니다.

반면 [`languages/js-ts.md`](./js-ts.md)의 단일 스레드 이벤트 루프는 멀티코어 부하를 런타임 차원에서 분산하지 못합니다. Tokio는 `M`개 태스크(`Send + 'static`)를 논리 코어 수만큼의 `N`개 OS 워커에 다중화하는 **Work-Stealing `M:N` 토폴로지**로 이를 해결합니다.

1. **3단 런큐 계층:** 각 워커는 경합([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cas-atomics-and-memory-barriers) `4.0`)을 피하려 **1칸 LIFO 슬롯**과 `256`칸 링 버퍼로 된 로컬 큐를 가집니다. 방금 깨어난 태스크는 L1 캐시 지역성을 위해 LIFO 슬롯에 우선 배치되고(기존 슬롯은 링 버퍼로 이동), 링 버퍼 포화·외부 `spawn` 시 공유 **글로벌 인젝션 큐**로 갑니다. 워커는 `61`틱마다 글로벌 큐를 확인해 기아를 막고, 자신의 큐가 비면 형제 링 버퍼의 **절반(Half-Steal)**을 훔쳐 옵니다.
2. **반응형 드라이버 파커:** 별도 I/O 스레드 없이, 잠들려는 유휴 워커 **단 하나**가 `mio`(`epoll_wait`/`kevent`)와 `O(1)` 계층형 타이머 휠 위에서 파킹한 뒤 준비된 태스크의 `Waker::wake()`를 일괄 호출합니다.
3. **동적 `blocking` 풀:** 논블로킹 콜이 없는 `std::fs`·동기 FFI 격리용으로 필요 시 최대 `512`개까지 생성되고 유휴 `10초` 후 회수됩니다.

일반 웹·gRPC 서버는 작업 훔치기가 편차를 평탄화해 `p99`를 방어하는 `multi_thread`가 유리하지만, `SO_reuseport`와 `!Send`(`Rc`, `RefCell`) 지역 상태를 쓰는 샤드-퍼-코어 저지연 구조는 `Arc`·캐시 이동을 피하는 코어별 `current_thread`가 적합합니다.

```rust
use std::collections::VecDeque;

// Tokio 워커 로컬 런큐의 핵심 토폴로지 모형: 1칸 LIFO 슬롯 + 256칸 링 버퍼
pub struct WorkerLocalQueue<T> {
    lifo_slot: Option<T>,
    ring: VecDeque<T>,
    ticks: u32,
}

impl<T> WorkerLocalQueue<T> {
    const RING_CAP: usize = 256;
    const GLOBAL_POLL_INTERVAL: u32 = 61;

    pub fn new() -> Self {
        Self { lifo_slot: None, ring: VecDeque::with_capacity(Self::RING_CAP), ticks: 0 }
    }

    // 방금 깨어난 태스크는 L1 캐시 지역성을 살리기 위해 LIFO 슬롯에 최우선 배치
    pub fn push_woken(&mut self, task: T, global_injector: &mut VecDeque<T>) {
        if let Some(prev_hot) = self.lifo_slot.replace(task) {
            if self.ring.len() >= Self::RING_CAP {
                // 로컬 링 버퍼 포화 시 절반을 글로벌 인젝션 큐로 덜어내어 오버플로 해소
                let drain_count = Self::RING_CAP / 2;
                for _ in 0..drain_count {
                    if let Some(spilled) = self.ring.pop_front() {
                        global_injector.push_back(spilled);
                    }
                }
            }
            self.ring.push_back(prev_hot);
        }
    }

    // 폴링 우선순위: 61틱마다 글로벌 큐 공정성 확인 -> LIFO 슬롯 -> 로컬 링 버퍼
    pub fn next_task(&mut self, global_injector: &mut VecDeque<T>) -> Option<T> {
        self.ticks = self.ticks.wrapping_add(1);
        if self.ticks % Self::GLOBAL_POLL_INTERVAL == 0 {
            if let Some(g_task) = global_injector.pop_front() {
                return Some(g_task);
            }
        }
        self.lifo_slot.take().or_else(|| self.ring.pop_front())
    }

    // 유휴 형제 워커의 Work-Stealing: 대상 링 버퍼의 절반을 한 번에 가져옴(LIFO 슬롯은 보존)
    pub fn steal_half_into(&mut self, thief: &mut Self) -> usize {
        let steal_count = self.ring.len() / 2;
        for _ in 0..steal_count {
            if let Some(stolen) = self.ring.pop_front() {
                thief.ring.push_back(stolen);
            }
        }
        steal_count
    }
}
```

---

<a id="coop-budget-spawn-blocking-and-rayon"></a>
### `7.7` 협력적 예산(Coop Budget)의 사각지대와 워커 기아(Starvation): `spawn_blocking` vs `rayon` 격리

워커 `4~8`개로 수만 연결을 처리하려면 모든 태스크가 즉시 워커를 반납해야 합니다. OS 커널 스케줄러([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#mode-switch-namespaces-and-cfs) `3.6`)의 선점 인터럽트와 달리, Tokio 워커는 `.await`가 `Poll::Pending`을 반환할 때만 제어권을 넘기는 **협력적 스케줄링**입니다.

루프 안 `.await`가 매번 `Poll::Ready`를 즉시 반환하며 워커를 독점하는 일을 막기 위해, Tokio는 태스크 `poll` 진입 시 **`128` 단위 협력적 예산(Coop Budget)**을 부여하고 자사 리소스(`TcpStream`, `mpsc`, `tokio::sync::Mutex`)가 `Ready`를 반환할 때마다 `1`씩 차감해 `0`이 되면 `Waker`를 재등록하고 강제 `Pending`을 반환합니다. 그러나 이 차감은 **Tokio 리소스의 `poll` 내부에서만 동작**하므로 두 부류 앞에서는 무력화됩니다.

* **동기 블로킹 콜 및 락:** `std::fs`, `std::thread::sleep`, 동기 DB/DNS/FFI, 긴 `std::sync::Mutex` 대기는 `.await` 없이 워커 스레드를 커널 수면 상태로 재웁니다.
* **장시간 CPU 연산:** Argon2·bcrypt 해싱, 대용량 직렬화, `zstd` 압축은 `.await` 없이 예산을 `0`틱 소모하며 코어를 점유합니다.

`4`코어 서버에서 `100ms` 블로킹·해싱 요청 `4`건만 동시 유입돼도 전 워커와 `epoll` 드라이버 폴링이 멈춰 수천 건의 정상 요청과 `/healthz` 프로브가 타임아웃되어 연쇄 재시작됩니다. 따라서 단일 `.await` 구간의 동기 실행을 **`10 ~ 100 µs` 이내**로 제한하고 성격에 따라 이원화해야 합니다.

1. **블로킹 I/O·동기 FFI → `tokio::task::spawn_blocking`:** `blocking` 풀(최대 `512`개)에 격리합니다. 단, `1 µs` 미만 경량 작업은 동기화 오버헤드가 더 크며, 실행 중인 클로저는 `abort()`로 중단되지 않고 `512`개 초과 시 대기열이 고갈됩니다.
2. **지속적 CPU 연산 → 고정 풀(`rayon`) + `oneshot`:** `spawn_blocking`에 수백 건을 던지면 스레드 스래싱이 발생하므로 코어 수에 맞춘 전용 풀(`rayon::ThreadPool`)에 위임하고 `tokio::sync::oneshot`만 `.await`합니다(인메모리 루프의 보조 양보는 `tokio::task::yield_now().await`를 사용합니다).

```rust
use std::path::PathBuf;
use tokio::sync::oneshot;
use tokio::task::{spawn_blocking, JoinError};

// 실무의 rayon::ThreadPool 역할을 대변하는 고정 크기 CPU 전용 실행기 인터페이스
pub struct CpuBoundPool;
impl CpuBoundPool {
    pub fn spawn_fifo<F: FnOnce() + Send + 'static>(&self, job: F) {
        // 실제 환경에서는 코어 수만큼 미리 띄워 둔 전용 워커 큐에 작업을 투입함
        job();
    }
}

// 1. 블로킹 시스템 콜(파일 I/O, 동기 FFI) 격리 -> Tokio 동적 blocking 풀 활용
pub async fn load_cert_pem(path: PathBuf) -> Result<Vec<u8>, String> {
    // ❌ 안티패턴: std::fs::read(&path)를 직접 호출하면 해당 코어 워커 스레드가 통째로 정지함
    spawn_blocking(move || std::fs::read(&path))
        .await
        .map_err(|join_err: JoinError| format!("blocking task panicked: {join_err}"))?
        .map_err(|io_err| format!("disk read failed: {io_err}"))
}

// 2. 무거운 CPU 연산(Argon2 해싱, 압축) 격리 -> 전용 CPU 풀 + oneshot 비동기 브리지
pub async fn verify_argon2_hash(
    cpu_pool: &CpuBoundPool,
    password: Vec<u8>,
    expected_tag: [u8; 32],
) -> Result<bool, String> {
    let (tx, rx) = oneshot::channel::<bool>();

    cpu_pool.spawn_fifo(move || {
        // 수십 ms가 걸리는 CPU 집약 해싱을 Tokio 워커 및 512개 blocking 풀과 완전히 분리
        let mut derived = [0u8; 32];
        for (i, &b) in password.iter().enumerate() {
            derived[i % 32] ^= b.wrapping_mul(31);
        }
        // 요청 측 Future가 타임아웃으로 먼저 drop되어 rx가 닫혔더라도 패닉 없이 무시됨
        let _ = tx.send(derived == expected_tag);
    });

    // Tokio 워커는 즉시 Poll::Pending으로 반환되어 다른 수천 개 소켓을 계속 처리함
    rx.await.map_err(|_| "cpu worker dropped sender unexpectedly".to_string())
}
```

---

<a id="tokio-select-and-cancellation-safety"></a>
### `8.0` `tokio::select!` 패배 분기 즉시 드롭과 Cancellation Safety(취소 안전성) 판정

논블로킹 구성에서도 다중화 지점에서는 Rust의 **"Future 취소 = 상태머신 동기 `drop`"** 법칙으로 데이터 증발 버그가 발생합니다. [`languages/js-ts.md`](./js-ts.md)의 `Promise.race`는 생성 즉시 실행되는 Eager 객체라 패배 분기도 끝까지 돌지만, `tokio::select!`는 현재 태스크 스택에서 모든 분기를 번갈아(기본 의사 난수 시작, `biased;`는 고정 순서) 폴링하다 **한 분기가 `Poll::Ready`가 되면 나머지 패배 분기의 Future를 즉시 `drop`해 소멸**시킵니다.

따라서 `select!` 분기는 **`Poll::Pending` 중 `drop`될 때 이미 소비한 부분 상태가 함께 유실되는가**에 따라 나뉩니다.

* **Cancellation Safe:** `mpsc::Receiver::recv()`, `TcpListener::accept()`, `Notify::notified()`, 단일 시스템 콜 래퍼 `AsyncReadExt::read(&mut buf)` 등은 드롭돼도 큐 메시지·퍼밋·미소비 데이터가 보존됩니다.
* **Cancellation Unsafe:** 내부에 부분 상태를 축적하는 `read_exact`, `read_line`, `write_all`과 다중 `.await` 비즈니스 `async fn`(결제 승인·DB 커밋 등)이 해당합니다.

예컨대 `select!` 루프에서 `read_exact(&mut header)`가 `10바이트` 중 `4바이트`만 읽고 `Pending`인 상태에서 `ctrl_rx.recv()`가 이기면, `read_exact`가 드롭되며 **이미 소켓에서 꺼낸 `4바이트`가 영구 증발**해 이후 프레임 경계가 모두 어긋납니다(`commit().await` 타임아웃 경합도 DB 반영 불일치를 낳습니다). 또한 루프 안에 `sleep(5s)`를 직접 두면 다른 분기가 이길 때마다 **새 `5초` 타이머가 `0초`부터 재생성**되어 데드라인이 영원히 리셋됩니다.

정석은 두 가지입니다. `!Unpin`인 `Sleep` 등 상태 유지 Future는 **`loop` 밖에서 생성해 `tokio::pin!`으로 고정**한 뒤 `&mut deadline`만 폴링하고, 프레임 읽기는 루프 밖 누적 버퍼(`filled`)와 취소 안전한 단일 `stream.read(&mut buf[filled..])`로 전진시킵니다.

```rust
use tokio::io::AsyncReadExt;
use tokio::net::TcpStream;
use tokio::sync::mpsc;
use tokio::time::{sleep, Duration};

pub enum FrameOutcome {
    Frame([u8; 10]),
    Reconfigured(u32),
    PeerClosed,
    TimedOut,
}

// 프레임 부분 바이트 유실과 데드라인 리셋을 모두 차단한 취소 안전 select! 루프
pub async fn read_frame_cancel_safe(
    stream: &mut TcpStream,
    ctrl_rx: &mut mpsc::Receiver<u32>,
) -> std::io::Result<FrameOutcome> {
    // 1. 루프 바깥에 부분 수신 상태(frame + filled)를 두어 분기 drop 시에도 읽은 바이트 보존
    let mut frame = [0u8; 10];
    let mut filled = 0usize;

    // 2. !Unpin인 Sleep 타이머를 루프 바깥에서 생성 후 스택에 핀 고정(리셋 방지)
    let deadline = sleep(Duration::from_secs(5));
    tokio::pin!(deadline);

    loop {
        tokio::select! {
            // ❌ 안티패턴 1: stream.read_exact(&mut frame) -> 패배 drop 시 이미 읽은 바이트 증발
            // ❌ 안티패턴 2: _ = sleep(Duration::from_secs(5)) => ... -> 매 루프마다 데드라인 초기화

            // 단일 read()는 커널에서 읽은 만큼만 즉시 반환하므로 중간 상태를 품지 않아 취소 안전함
            read_res = stream.read(&mut frame[filled..]) => {
                let n = read_res?;
                if n == 0 {
                    return Ok(FrameOutcome::PeerClosed);
                }
                filled += n;
                if filled == frame.len() {
                    return Ok(FrameOutcome::Frame(frame));
                }
            }
            // recv()는 취소 안전: read 분기가 먼저 끝나도 큐의 제어 메시지는 그대로 유지됨
            Some(new_limit) = ctrl_rx.recv() => {
                // 제어 이벤트를 처리하되, 이미 읽어 둔 frame[..filled]와 남은 deadline은 보존 가능
                if filled == 0 {
                    return Ok(FrameOutcome::Reconfigured(new_limit));
                }
            }
            // &mut deadline을 넘겨 Pin<&mut Sleep>의 소유권을 유지한 채 누적 시간 폴링
            _ = &mut deadline => {
                return Ok(FrameOutcome::TimedOut);
            }
        }
    }
}
```

---

<a id="bounded-mpsc-reserve-and-semaphore-backpressure"></a>
### `8.3` 비동기 배압(Backpressure)과 동시성 상한: Bounded `mpsc` 2단계 `reserve()`, `Semaphore` 지연 팩토리, `unbounded` OOM 차단

비동기 서버는 수만 요청을 순식간에 수용하므로 역방향 **배압(Backpressure)**이 없으면 메모리가 급속히 폭발합니다. `.await`를 피하려 무계 `mpsc::unbounded_channel`을 쓰면 `send`가 동기 힙 청크 할당만 수행하므로, 하류 DB 지연 시 초당 수만 건이 쌓여 `cgroup` 한계를 넘고 OOM Killer(`SIGKILL`, `Exit 137`, [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#demand-paging-swap-and-overcommit) `2.4`)로 즉사합니다.

프로덕션 채널은 상한(`cap`)을 둔 유계 **`tokio::sync::mpsc::channel(cap)`**이 기본입니다. 내부 세마포어가 가득 차면 송신 `.await`가 멈추고 상위 소켓 `read`까지 정지해 커널 버퍼와 TCP 수신 윈도(`RWND = 0`, [`03-network-and-caching.md`](../cs/systems/03-network-and-caching.md#tcp-rwnd-cwnd-and-bbr-model) `0.0`)로 배압이 역전파됩니다. 단, 실무 결합 시 두 패턴이 필수입니다.

1. **`select!` 송신 유실 방지 (`reserve()` → `permit.send()`):** `tx.send(payload)`는 호출 즉시 `payload` 소유권을 Future로 옮기므로 대기 중 다른 분기에 패배·드롭되면 **데이터가 영구 파괴**됩니다. 분기에서는 취소 안전한 **`tx.reserve().await`**로 빈 슬롯(`Permit`)만 확보하고 승리 후 동기 무실패 `permit.send(payload)`를 호출해 취소 시에도 `payload`를 보존합니다.
2. **Bufferbloat 차단 (`try_send()`):** `cap`을 과도하게 키우면 큐 대기 중 타임아웃을 넘깁니다. SLA가 엄격한 입구에서는 `tx.try_send(payload)` 후 `TrySendError::Full`이면 즉시 `503 Service Unavailable`을 반환해 부하를 차단합니다([`02-storage-and-data-pipelines.md`](../cs/systems/02-storage-and-data-pipelines.md#telemetry-backpressure-and-load-shedding) `10.0` · [`04-distributed-and-verification.md`](../cs/systems/04-distributed-and-verification.md#rate-limiting-token-bucket-and-gcra) `5.1`).

```rust
use tokio::sync::{mpsc, Notify};
use tokio::sync::mpsc::error::TrySendError;

pub enum EnqueueStatus<T> {
    Sent,
    ShedOverload(T),
    ChannelClosed(T),
    CancelledWithPayloadIntact(T),
}

// 1. 지연 민감 진입점: 포화 시 대기하지 않고 즉시 503 Load Shedding 유도
pub fn try_enqueue_realtime<T>(tx: &mpsc::Sender<T>, item: T) -> EnqueueStatus<T> {
    match tx.try_send(item) {
        Ok(()) => EnqueueStatus::Sent,
        Err(TrySendError::Full(returned)) => EnqueueStatus::ShedOverload(returned),
        Err(TrySendError::Closed(returned)) => EnqueueStatus::ChannelClosed(returned),
    }
}

// 2. select! 경합 경로: 2단계 reserve()로 취소 시에도 payload 소유권 보존
pub async fn send_two_phase_cancel_safe<T>(
    tx: &mpsc::Sender<T>,
    shutdown: &Notify,
    payload: T,
) -> EnqueueStatus<T> {
    tokio::select! {
        // ❌ 안티패턴: res = tx.send(payload) => ... (패배 drop 시 payload 영구 소멸!)
        res = tx.reserve() => {
            match res {
                Ok(permit) => {
                    // 슬롯이 이미 확보되었으므로 동기·무실패로 즉시 전송 완료
                    permit.send(payload);
                    EnqueueStatus::Sent
                }
                Err(_) => EnqueueStatus::ChannelClosed(payload),
            }
        }
        _ = shutdown.notified() => {
            // reserve()만 드롭되었으므로 payload 소유권을 손실 없이 호출자에게 반환
            EnqueueStatus::CancelledWithPayloadIntact(payload)
        }
    }
}
```

한편 요청 내부 병렬 팬아웃에서는 **`Arc<tokio::sync::Semaphore>` 상한과 `tokio::time::timeout`**을 결합합니다. 이때 `timeout(dur, async { let _p = sem.acquire().await; work().await })`처럼 세마포어 밖을 감싸면 대기열 지연까지 타임아웃에 합산되어 정상 작업이 연쇄 실패합니다. 반드시 **지연 팩토리(`FnOnce() -> Fut`)**를 넘겨 **`sem.acquire().await`로 허가권을 확보한 직후** `factory()`와 `timeout`을 기동해야 하며, `JoinSet::join_next().await`의 비순차 완료를 원본 인덱스로 복원해야 합니다.

```rust
use std::future::Future;
use std::sync::Arc;
use tokio::sync::Semaphore;
use tokio::task::JoinSet;
use tokio::time::{timeout, Duration};

struct IndexedResult<T> {
    index: usize,
    value: Result<T, String>,
}

// 세마포어 대기 시간을 타임아웃에서 배제하고 원본 배열 순서를 복원하는 배치 실행기
pub async fn run_bounded_batch<F, Fut, T>(
    factories: Vec<F>,
    max_concurrency: usize,
    per_task_timeout: Duration,
) -> Vec<Result<T, String>>
where
    F: FnOnce() -> Fut + Send + 'static,
    Fut: Future<Output = Result<T, String>> + Send + 'static,
    T: Send + 'static,
{
    let total = factories.len();
    let sem = Arc::new(Semaphore::new(max_concurrency));
    let mut set = JoinSet::new();

    for (index, factory) in factories.into_iter().enumerate() {
        let sem_clone = Arc::clone(&sem);
        set.spawn(async move {
            // 1. 실행 슬롯 허가권을 얻을 때까지는 타이머를 시작하지 않음(큐 대기 지연 분리)
            let _permit = sem_clone.acquire().await.expect("semaphore never closed");

            // 2. 허가권 확보 직후에 지연 Future 생성 및 순수 실행 시간 타임아웃 측정 시작
            let value = match timeout(per_task_timeout, factory()).await {
                Ok(res) => res,
                Err(_) => Err("execution timed out".to_string()),
            };
            IndexedResult { index, value }
        });
    }

    // 3. 완료 순서와 무관하게 원본 인덱스 슬롯에 결과 복원 및 자식 패닉 격리
    let mut ordered: Vec<Option<Result<T, String>>> = (0..total).map(|_| None).collect();
    while let Some(joined) = set.join_next().await {
        if let Ok(item) = joined {
            ordered[item.index] = Some(item.value);
        }
    }

    ordered
        .into_iter()
        .map(|slot| slot.unwrap_or_else(|| Err("child task panicked or aborted".to_string())))
        .collect()
}
```

---

<a id="joinset-and-cancellation-token-shutdown"></a>
### `8.6` 구조적 동시성과 우아한 종료(Graceful Shutdown): `JoinSet` 수명 귀속과 `CancellationToken` 드레이닝

백그라운드 작업에서 `JoinHandle`을 버리는 `tokio::spawn` **Fire-and-Forget** 관행은 두 부채를 낳습니다. 상위 요청이 취소·드롭되어도 자식 태스크가 취소 신호 없이 커넥션과 메모리를 잠식하는 **고아 태스크 누수**, 그리고 `JoinHandle::await`로 전달되는 `Err(JoinError)`를 버려 자식의 `panic!`을 감추는 **패닉 은폐**입니다.

이를 막는 구조적 동시성 표준이 **`tokio::task::JoinSet`**입니다. 스폰된 자식을 단일 컬렉션에 귀속시켜 `join_next().await`로 결과와 패닉을 회수하고, 부모가 `?` 조기 반환이나 취소를 겪어 `JoinSet`이 **`Drop`될 때 잔존 자식에 자동으로 `abort()`를 발행**해 고아 태스크 방치를 구조적으로 막습니다.

단, `SIGTERM` 등 프로세스 **우아한 종료(Graceful Shutdown)** 시 즉각적인 `abort_all()`은 다음 `.await` 경계에서 DB 커밋·WAL `flush().await`·분산 락 해제를 중간 절단해 정합성을 깨뜨립니다. 따라서 **`CancellationToken` 협조 드레이닝과 데드라인 후 `abort_all()`**을 결합한 2단계 종료가 필수입니다.

1. **1단계(Cooperative Drain):** 루트 `CancellationToken`에서 파생한 `child_token()`으로 단방향 취소 트리를 구성합니다. `SIGTERM` 시 리스너 `accept`를 먼저 닫아 유입을 막고 `cancel()`을 전파하면, 워커는 작업 시작 전 유휴 지점에서만 취소를 확인하고 이미 시작한 인플라이트 트랜잭션·플러시는 완수 후 종료합니다.
2. **2단계(Bounded Force Abort):** 데드락·네트워크 불능으로 영구 대기해 오케스트레이터 `SIGKILL`을 맞지 않도록 유예 시간(`terminationGracePeriodSeconds` 미만)의 `timeout`을 걸어 `JoinSet` 소진을 기다리고, 초과한 고착 태스크만 `workers.abort_all()`로 회수합니다.

```rust
use tokio::sync::mpsc;
use tokio::task::JoinSet;
use tokio::time::{timeout, Duration};
use tokio_util::sync::CancellationToken;

// 협조적 드레이닝(CancellationToken)과 유예 시간 후 강제 중단(JoinSet::abort_all)을 결합한 워커 풀
pub async fn run_service_with_graceful_shutdown(
    mut job_rx: mpsc::Receiver<u64>,
    shutdown_signal: CancellationToken,
    drain_grace: Duration,
) -> Result<usize, String> {
    let mut workers = JoinSet::new();
    let worker_root = shutdown_signal.child_token();

    loop {
        tokio::select! {
            // 종료 신호 수신 시 즉시 신규 작업 수락 루프를 닫고 드레이닝 단계로 진입
            _ = shutdown_signal.cancelled() => break,

            maybe_job = job_rx.recv() => {
                let Some(job_id) = maybe_job else { break };
                let task_token = worker_root.child_token();

                workers.spawn(async move {
                    // 단위 작업 진입 전 취소 여부 확인
                    if task_token.is_cancelled() {
                        return Ok::<u64, String>(0);
                    }
                    // 일단 시작된 트랜잭션·플러시 구간은 강제 abort 없이 끝까지 완수해 정합성 보존
                    tokio::task::yield_now().await;
                    Ok(job_id)
                });
            }
        }
    }

    // 1단계: 하위 토큰에 종료를 알리고 유예 시간(drain_grace) 동안 진행 중 작업들의 정상 완료 대기
    worker_root.cancel();
    let mut completed = 0usize;

    let drain_outcome = timeout(drain_grace, async {
        while let Some(joined) = workers.join_next().await {
            match joined {
                Ok(Ok(_id)) => completed += 1,
                Ok(Err(biz_err)) => return Err(biz_err),
                Err(join_err) => return Err(format!("worker panicked: {join_err}")),
            }
        }
        Ok(())
    })
    .await;

    // 2단계: 유예 데드라인을 넘긴 고착 태스크만 최후 수단으로 강제 중단(SIGKILL 직전 방어)
    match drain_outcome {
        Ok(inner_res) => inner_res.map(|()| completed),
        Err(_elapsed) => {
            workers.abort_all();
            Err(format!("grace period exceeded after {completed} tasks; forced abort_all"))
        }
    }
}
```

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`M:N` 런타임 토폴로지** | 코어당 고정 워커(1칸 LIFO 슬롯 + `256` 링 버퍼) + 글로벌 큐(`61`틱 공정 확인) + 유휴 워커 절반 훔치기 및 `epoll`/타이머 파커 겸임 | OS 스레드 `1:1` 증식 시 수 `MB` 스택 비용 및 캐시 스래싱, 과도한 태스크 이동 시 원자적 참조 카운트 경합 | 일반 I/O 서버는 `multi_thread` 기본 사용, 샤드-퍼-코어 저지연 구조는 코어별 `current_thread` 검토 |
| **협력적 예산과 기아** | `.await`의 `Poll::Pending`에서만 전환; `128`-tick 예산은 Tokio 리소스 통과 시에만 차감되며 동기 콜·순수 CPU 루프엔 무효 | `4`코어 서버에서 블로킹 I/O·해싱 `4`건 동시 유입 시 전 워커 정지 및 `/healthz` 타임아웃 연쇄 재시작 | 동기 구간 `10 ~ 100 µs` 준수, 블로킹 I/O는 `spawn_blocking`, 대규모 CPU 연산은 전용 풀(`rayon`) + `oneshot` 분리 |
| **`select!` 취소 안전성** | 한 분기 `Poll::Ready` 즉시 나머지 패배 분기의 Future 상태머신을 동기 `drop` | `read_exact` 패배 드롭 시 이미 읽은 부분 바이트 영구 증발, 루프 내 `sleep` 재생성 시 데드라인 무한 리셋 | 부분 상태는 루프 바깥 버퍼 + 단일 `read()`로 누적, `!Unpin` 타이머는 루프 밖 생성 후 `tokio::pin!` + `&mut` 폴링 |
| **비동기 배압과 상한** | 유계 `mpsc(cap)`은 세마포어 대기 통해 TCP `RWND`까지 역전파; `Semaphore`는 퍼밋 획득 시점으로 동시 실행 제어 | `unbounded_channel` 사용 시 하류 지연에 OOM(`Exit 137`), `select!` 내 `tx.send(v)` 취소 시 `v` 유실, 세마포어 밖 `timeout` 시 정상 작업 연쇄 타임아웃 | 유계 채널 + 2단계 `tx.reserve().await` → `permit.send(v)` 및 `try_send`(`503`), `sem.acquire().await` 직후 지연 팩토리·`timeout` 기동 |
| **구조적 종료 아키텍처** | `JoinSet`은 자식 패닉 회수 및 부모 `Drop` 시 자동 `abort`; `CancellationToken`은 계층적 협조 취소 전파 | 분리된 `tokio::spawn`의 고아 태스크 누수·패닉 은폐, 종료 시 즉각 `abort_all()`로 진행 중 DB 커밋·파일 플러시 절단 | `JoinSet`으로 수명 귀속 + 종료 시 유입 차단 후 `CancellationToken` 드레이닝 대기, 유예 시간 초과분만 `abort_all()` |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Tokio에는 `128`-tick 협력적 스케줄링 예산(Coop Budget)이 있는데 왜 비동기 핸들러 안에서 비밀번호 해싱이나 `std::fs`를 부르면 서버 전체가 멈추나요?**
>   **A.** `128`-tick 예산은 Tokio 자체 비동기 리소스의 `poll` 내부에서만 차감될 뿐 OS 타이머 선점이 아니므로, `.await`가 없는 동기 블로킹 시스템 콜이나 수 밀리초의 CPU 연산 루프는 예산을 전혀 깎지 않은 채 코어 워커 스레드를 통째로 점유해 기아를 일으킵니다.
> * **Q. `tokio::select!` 루프에서 소켓 타임아웃과 프레임 읽기를 함께 처리할 때 가장 주의해야 할 버그 두 가지는 무엇인가요?**
>   **A.** `read_exact`처럼 내부에 부분 버퍼를 쥐는 취소 비안전 Future가 패배 드롭되면 이미 소켓에서 꺼낸 바이트가 영구 증발하고, 루프 안에서 매번 `sleep`을 새로 만들면 다른 분기가 이길 때마다 데드라인이 `0초`로 초기화되므로 바깥 버퍼 누적과 `tokio::pin!` 참조 재폴링이 필수입니다.
> * **Q. 유계 `mpsc` 채널을 쓰더라도 `select!` 분기 안에서 `tx.send(msg)`를 호출하면 왜 메시지가 사라질 수 있나요?**
>   **A.** `tx.send(msg)`는 호출 즉시 `msg`의 소유권을 Future 안으로 가져가므로 버퍼 포화로 대기하던 중 다른 분기에 패배해 드롭되면 `msg`까지 함께 파괴되기 때문이며, 이를 막으려면 취소 안전한 `tx.reserve().await`로 슬롯만 먼저 확보한 뒤 동기 `permit.send(msg)`를 호출해야 합니다.
> * **Q. `JoinSet`은 드롭될 때 자식 태스크를 자동으로 `abort`해 주는데 왜 굳이 `CancellationToken`이 추가로 필요한가요?**
>   **A.** `abort()`는 다음 `.await` 지점에서 Future를 예고 없이 강제 드롭해 진행 중인 파일 플러시나 보상 트랜잭션을 중간 절단하므로, 먼저 `CancellationToken`으로 협조적 마무리를 유도하고 유예 데드라인을 넘긴 고착 태스크에만 `abort_all()`을 써야 정합성이 지켜집니다.

---

# Part 3. 시스템·암호 메모리 보안, `unsafe` 건전성 증명, FFI 경계

## 구획 7. 비밀 메모리 소거, 상수 시간 연산, `unsafe`/Miri 불변식, 파서·FFI 방어 (`8.8 → 10.0`)

---

<a id="beyond-memory-safety-threat-model"></a>
### `8.8` [Bridge 6] 메모리 안전성(Memory Safety) 너머의 위협 모델: Safe Rust가 보장하지 않는 6가지 경계

Safe Rust는 OS 방어(Canary·NX/ASLR)·`AES-GCM`·KMS([`05-security-and-sandboxing.md`](../cs/systems/05-security-and-sandboxing.md#memory-corruption-canary-nx-aslr) `0.0`, `4.4`, `6.0`) 및 C17 UB([`languages/c.md`](./c.md) `3.6`, `6.5`)와 달리 **공간**(경계·Fat Pointer)·**시간**(UAF·Double Free)·**데이터 레이스**(`Send`/`Sync`·`&mut T`)만 막으며 **6대 위협**이 남습니다.

1. **누수·`Drop` 생략 (`9.0`):** 참조 순환·`mem::forget`으로 소거가 누락됩니다.
2. **DSE 삭제 (`9.2`):** 미사용 `0` 덮어쓰기를 Release가 지워 평문이 남습니다.
3. **Move(`memcpy`) 잔해 (`9.2`):** 이동 시 스택·`Vec` 구 버퍼에 평문이 남습니다.
4. **타이밍 부채널 (`9.5`):** `==` 조기 종료·분기·캐시 인덱싱이 비밀을 노출합니다.
5. **OOM(`Exit 137`)·스택 DoS (`10.0`):** 미검증 할당·재귀로 종료됩니다([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#demand-paging-swap-and-overcommit) `2.4`).
6. **`unsafe`·C FFI UB (`9.8`, `10.0`):** 별칭·초기화·패닉 붕괴 시 Safe가 무너집니다.

`unsafe` 없는 3결함 예시입니다.

```rust
// ❌ unsafe가 0줄인 순수 Safe Rust지만, 3가지 시스템·보안 결함이 공존하는 안티패턴
pub fn vulnerable_verify_and_read(
    master_key: [u8; 32], // 결함 1: 값 이동(Move) 시 호출자·피호출자 스택에 32B 평문 사본 잔존
    expected_tag: &[u8; 32],
    packet: &[u8],
) -> Result<Vec<u8>, &'static str> {
    if packet.len() < 36 {
        return Err("short packet");
    }
    let user_tag = &packet[0..32];

    // 결함 2: 일반 슬라이스 비교(==)는 첫 불일치 바이트에서 조기 종료되어 타이밍 부채널 노출
    if expected_tag.as_slice() != user_tag {
        return Err("invalid tag");
    }

    let declared_len = u32::from_be_bytes([packet[32], packet[33], packet[34], packet[35]]) as usize;
    // 결함 3: 4B 헤더 조작만으로 최대 4GiB 할당을 시도하는 Allocation Bomb (OOM 패닉)
    let mut payload = Vec::with_capacity(declared_len);
    payload.extend_from_slice(packet.get(36..).unwrap_or(&[]));

    let mut wipe = master_key;
    wipe.fill(0); // 결함 1-b: 이후 읽히지 않는 0 덮어쓰기는 Release 최적화(DSE)에서 삭제됨
    Ok(payload)
}
```

---

<a id="drop-not-guaranteed-forget-cycle-abort"></a>
### `9.0` `Drop` 실행이 보장되지 않는 경로(`mem::forget` · `Rc` 순환 · `panic=abort`)와 Leakpocalypse의 교훈

RAII/`Drop`은 C `goto cleanup`([`languages/c.md`](./c.md) `10.0`) 없이 회수하나 `mem::forget`·`ManuallyDrop::new`·`Box::leak`은 **Safe**입니다. 2015년 **Leakpocalypse**에서 `thread::scoped`가 `JoinGuard::drop`에 기대다 `Rc<RefCell<Option<...>>>` 순환으로 `Drop`이 생략돼 UAF가 났습니다.

> **Leakpocalypse 대원칙:** **메모리 안전성(UB 부재) 불변식은 `Drop` 실행을 전제할 수 없습니다.**

`thread::scope`는 클로저 반환 전 `join`을 강제합니다(`Pin<&mut T>`는 `unsafe` 규약). `Drop` 미실행 3경로입니다.

* **수명 분리:** `mem::forget`, `ManuallyDrop<T>`, `Box::leak`은 소멸자를 생략합니다.
* **`Rc`/`Arc` 순환:** 상호 강참조 시 해제가 막히므로 역방향은 `Weak<T>`로 끊습니다.
* **`abort`·종료:** `panic = "abort"`, `process::exit()`, `SIGKILL`(`Exit 137`)은 `ZeroizeOnDrop`·WAL을 건너뛰어 `MADV_DONTDUMP`·`RLIMIT_CORE = 0`을 씁니다.

키 폐기·플러시는 `finish(mut self) -> Result<(), E>`를 주 경로, `Drop`을 `?` 보조망으로 둡니다.

```rust
use std::cell::RefCell;
use std::rc::{Rc, Weak};
use std::thread;

// 1. Rc 순환 참조 차단: 소유 계층(children)은 Rc, 역방향 참조(parent)는 Weak로 분리
pub struct TreeNode {
    pub id: u32,
    parent: RefCell<Weak<TreeNode>>,
    children: RefCell<Vec<Rc<TreeNode>>>,
}

impl TreeNode {
    pub fn attach_child(parent: &Rc<Self>, child_id: u32) -> Rc<Self> {
        let child = Rc::new(Self {
            id: child_id,
            parent: RefCell::new(Weak::new()),
            children: RefCell::new(Vec::new()),
        });
        *child.parent.borrow_mut() = Rc::downgrade(parent); // strong_count를 올리지 않음
        parent.children.borrow_mut().push(Rc::clone(&child));
        child
    }
}

// 2. Leakpocalypse 교훈이 반영된 클로저 기반 thread::scope와 명시적 종료(commit) 이중화
pub struct AuditSession {
    buffer: Vec<u8>,
    closed: bool,
}

impl AuditSession {
    pub fn new(payload: &[u8]) -> Self {
        Self { buffer: payload.to_vec(), closed: false }
    }

    // 주 경로: 소유권(self)을 소비하며 에러를 호출자에게 정확히 보고
    pub fn close(mut self) -> Result<usize, &'static str> {
        let written = self.buffer.len();
        self.buffer.clear();
        self.closed = true;
        Ok(written)
    }
}

impl Drop for AuditSession {
    fn drop(&mut self) {
        if !self.closed {
            // 보조 방어선: 조기 '?' 탈출이나 언와인딩 시 최선의 정리 수행 (mem::forget/abort 시에는 미실행)
            self.buffer.clear();
        }
    }
}

pub fn parallel_checksum(data: &[u8]) -> u64 {
    let mid = data.len() / 2;
    let (left, right) = data.split_at(mid);
    // 클로저가 반환되기 전에 내부에서 모든 스레드 join이 강제되므로 가드 누수로 인한 UAF가 원천 차단됨
    thread::scope(|s| {
        let h1 = s.spawn(|| left.iter().map(|&b| b as u64).sum::<u64>());
        let h2 = s.spawn(|| right.iter().map(|&b| b as u64).sum::<u64>());
        h1.join().unwrap_or(0) + h2.join().unwrap_or(0)
    })
}
```

---

<a id="secret-zeroize-dse-and-affine-nonce"></a>
### `9.2` 비밀 데이터의 물리적 수명: Dead Store Elimination과 `zeroize`, Move 스택 사본(`SecretBox`), 일회성 Affine 논스

KMS DEK([`05-security-and-sandboxing.md`](../cs/systems/05-security-and-sandboxing.md#kms-hsm-and-envelope-encryption) `6.0`)·개인키는 `Drop` 후에도 DRAM에 남아 **3단계 방어**가 필요합니다.

첫째, **DSE 차단**([`languages/c.md`](./c.md) `5.0`): 미사용 `fill(0)`은 `-O2`/`-O3`에서 삭제돼 `zeroize`(`Zeroize`/`Zeroizing`)가 `write_volatile`·`compiler_fence(SeqCst)`로 소거합니다.

둘째, **Move 잔해 제거**: `Zeroizing<[u8; 32]>`만으로는 스택 인라인 값이라 `Move` 시 `memcpy` 사본이 남고 `Vec` 재할당도 구 버퍼를 남기므로, 반드시 `Zeroizing<Box<[u8; 32]>>`·`SecretBox`처럼 **힙 고정 버퍼**에 담아 `8B` 포인터만 이동시키고 `Clone` 배제·`Debug` `"[REDACTED]"`를 결합합니다.

셋째, **Affine 논스**: ECDSA·Schnorr·FROST 논스 `k` 재사용 시 개인키가 역산되므로 `Copy`/`Clone` 없는 `sign_once(self, ...)`로 재사용을 막고 실패 시 `zeroize`합니다.

```rust
use std::fmt;
use zeroize::{Zeroize, Zeroizing};

// 1. 힙 고정(Zeroizing<Box<[u8; 32]>>) + Clone 미구현 + Debug 마스킹을 결합한 장기 비밀키 래퍼
pub struct MasterSecret {
    inner: Zeroizing<Box<[u8; 32]>>, // 힙 단일 주소에 고정해 Move 시 8B 포인터만 이동 + Drop 시 volatile 소거
}

impl MasterSecret {
    pub fn from_slice(raw: &mut [u8; 32]) -> Self {
        let mut boxed = Box::new([0u8; 32]);
        boxed.copy_from_slice(raw); // 값 반환 없이 힙 버퍼에 직접 복사
        raw.zeroize();              // 입력에 사용된 호출자 버퍼도 즉시 volatile 소거
        Self {
            inner: Zeroizing::new(boxed),
        }
    }

    pub fn expose_secret(&self) -> &[u8; 32] {
        &self.inner
    }
}

impl fmt::Debug for MasterSecret {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("MasterSecret([REDACTED])") // 구조체 로깅 시 평문 노출 원천 차단
    }
}

// 2. Copy/Clone 없는 Affine 타입으로 논스 재사용(Nonce Reuse)을 컴파일 타임에 봉쇄
pub struct SigningNonce {
    k: Zeroizing<Box<[u8; 32]>>,
}

impl SigningNonce {
    pub fn generate(seed: &mut [u8; 32]) -> Self {
        let mut boxed = Box::new([0u8; 32]);
        boxed.copy_from_slice(seed);
        seed.zeroize();
        Self { k: Zeroizing::new(boxed) }
    }

    // &self가 아닌 값 소유권(self)을 통째로 소비: 호출 후 재사용 자체가 문법적으로 불가능
    pub fn sign_once(self, key: &MasterSecret, msg: &[u8]) -> [u8; 32] {
        let mut out = [0u8; 32];
        let k_bytes: &[u8; 32] = &self.k;
        let x_bytes = key.expose_secret();
        for i in 0..32 {
            let m = msg.get(i).copied().unwrap_or(0);
            out[i] = k_bytes[i].wrapping_add(x_bytes[i]) ^ m;
        }
        out // 함수 종료와 함께 self.k(Zeroizing<Box<_>>)가 Drop되며 힙 단일 버퍼가 volatile 0 소거됨
    }
}

pub fn demo_affine_nonce(key: &MasterSecret, mut entropy: [u8; 32]) -> [u8; 32] {
    let nonce = SigningNonce::generate(&mut entropy);
    let sig1 = nonce.sign_once(key, b"transfer:100");
    // ❌ 컴파일 에러 (E0382: use of moved value: `nonce`) -> 논스 재사용으로 인한 개인키 역산 차단!
    // let sig2 = nonce.sign_once(key, b"transfer:200");
    sig1
}
```

---

<a id="constant-time-subtle-cmov-side-channel"></a>
### `9.5` 마이크로아키텍처 타이밍 부채널 방어: 조기 종료·분기 예측·캐시 인덱싱 차단과 `subtle::Choice` / `cmov`

연산 시간이 비밀에 의존하면 지연으로 노출됩니다(**타이밍 부채널**, [`languages/c.md`](./c.md) `5.0`).

* **`==` 조기 종료:** `256^32` 탐색이 `32 × 256`(`8,192`)회로 줄어 HMAC이 위조됩니다.
* **비밀 분기:** 명령어 수와 분기 미스(`15~20 사이클`)가 시간 차를 만듭니다.
* **비밀 인덱스:** L1(`~1 ns`) vs L3/DRAM(`~40~100 ns`), `64B` 캐시 라인 패턴이 노출됩니다([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cache-line-aos-soa-simd) `0.8`).

수동 XOR(`diff |= a[i] ^ b[i]`)도 LLVM이 `jnz`/`jne`를 재도입해 **`subtle`**(`Choice`, `ConstantTimeEq`, `ConditionallySelectable`)·**`cmov`**(`CMOV`/`CSEL`) 비트마스크(`(a & !mask) | (b & mask)`)로 고정합니다.

`None` 즉시 거부 시 KDF 차이(`0.5 ms` vs `40 ms`)로 **계정 열거**가 되므로 `DUMMY_HASH`로 동일 KDF·`ct_eq`를 수행합니다(비밀·인증 국소 적용).

```rust
use subtle::{Choice, ConditionallySelectable, ConstantTimeEq};

const DUMMY_STORED_TAG: [u8; 32] = [0x5Au8; 32];

pub struct UserRecord {
    pub user_id: u64,
    pub password_tag: [u8; 32],
}

fn derive_password_tag(password: &[u8], rounds: u32) -> [u8; 32] {
    let mut state = [0x36u8; 32];
    for r in 0..rounds {
        for (i, slot) in state.iter_mut().enumerate() {
            let pw_byte = password.get(i % password.len().max(1)).copied().unwrap_or(0);
            *slot = slot.wrapping_mul(31).wrapping_add(pw_byte) ^ (r as u8);
        }
    }
    state
}

// 1. 상위 분기(계정 유무) + 하위 바이트 비교(MAC) + 결과 선택을 모두 상수 시간으로 평탄화
pub fn verify_login_constant_time(
    maybe_user: Option<&UserRecord>,
    password: &[u8],
) -> Option<u64> {
    // 계정이 없어도(None) 더미 태그를 선택해 동일한 KDF 라운드와 ct_eq 비교를 강제 수행
    let (target_id, expected_tag, user_exists) = match maybe_user {
        Some(u) => (u.user_id, &u.password_tag, 1u8),
        None => (0u64, &DUMMY_STORED_TAG, 0u8),
    };

    let candidate_tag = derive_password_tag(password, 2_000);
    let tag_matches: Choice = candidate_tag.ct_eq(expected_tag);
    let exists_choice: Choice = [user_exists].ct_eq(&[1u8]);

    // 두 조건이 모두 참일 때만 Choice(1): 분기 점프 없이 u64 비트마스크 선택(CMOV 동등 연산)
    let both_ok: Choice = [tag_matches.unwrap_u8() & exists_choice.unwrap_u8()].ct_eq(&[1u8]);
    let selected_id = u64::conditional_select(&0u64, &target_id, both_ok);

    if bool::from(both_ok) {
        Some(selected_id)
    } else {
        None
    }
}
```

---

<a id="unsafe-soundness-maybeuninit-and-miri"></a>
### `9.8` `unsafe` 건전성(Soundness) 계약(`// SAFETY:`), `MaybeUninit`, 그리고 Miri(Stacked/Tree Borrows) UB 검증

`unsafe`는 **5대 권한**(① 역참조, ② `unsafe fn`/`extern`, ③ `static mut`, ④ `unsafe trait`, ⑤ `union`)만 엽니다. Safe API는 적법 입력(빈 슬라이스·`usize::MAX`·패닉·`mem::forget`)에 UB가 없어야 **건전성**이 성립하며 **`// SAFETY:`**에 비중첩·`align_of::<T>()`·수명·초기화를 적습니다([`languages/c.md`](./c.md) `3.6`, `4.0`).

* **미초기화 `MaybeUninit<T>`:** 미초기화 `T`·`&mut T`는 유효성(`bool`, `NonNull`) 위반·쓰레기 `Drop`으로 UB입니다. `write()`/`as_mut_ptr()` 완료 시에만 `assume_init()`하고 부분 드롭 가드를 둡니다.
* **Provenance·별칭:** `&mut T`는 `noalias`라 `&T -> *mut T` 쓰기는 UB며, `raw = &mut x as *mut _` 뒤 `x`·`&mut x` 접근 시 `raw`가 Popped돼 `*raw`가 UB입니다.

잠재 UB는 **Miri(`cargo +nightly miri test`, `-Zmiri-tree-borrows`)**가 초기화·Stacked/Tree Borrows로 잡습니다. FFI·시스템 콜은 불가해 코어는 Miri, FFI는 ASan/UBSan·퍼징을 씁니다.

```rust
use std::mem::MaybeUninit;
use std::ptr;

// 초기화 도중 클로저 F가 패닉을 일으켜도, 이미 초기화된 0..initialized 구간만 안전하게 Drop하는 가드
struct PartialInitGuard<'a, T, const N: usize> {
    buf: &'a mut [MaybeUninit<T>; N],
    initialized: usize,
}

impl<T, const N: usize> Drop for PartialInitGuard<'_, T, N> {
    fn drop(&mut self) {
        for i in 0..self.initialized {
            // SAFETY: 0..self.initialized 인덱스는 루프에서 write()가 완료되었음이 보장됨
            unsafe { self.buf[i].assume_init_drop() };
        }
    }
}

// 외부에는 완전히 안전한(Sound) 시그니처만 노출하고 내부 불변식을 // SAFETY:로 증명
pub fn try_build_array<T, E, F, const N: usize>(mut make: F) -> Result<[T; N], E>
where
    F: FnMut(usize) -> Result<T, E>,
{
    let mut buf: [MaybeUninit<T>; N] = [const { MaybeUninit::uninit() }; N];
    let mut guard = PartialInitGuard { buf: &mut buf, initialized: 0 };

    while guard.initialized < N {
        let idx = guard.initialized;
        match make(idx) {
            Ok(val) => {
                guard.buf[idx].write(val); // 미초기화 &mut T 참조를 만들지 않고 안전하게 기록
                guard.initialized += 1;
            }
            Err(err) => {
                return Err(err); // guard가 Drop되며 앞선 0..idx 원소만 정확히 정리
            }
        }
    }

    // 모든 N개 원소 초기화가 끝났으므로 가드의 부분 Drop을 해제(소유권 이전 준비)
    guard.initialized = 0;
    drop(guard);

    // SAFETY:
    // 1) buf의 0..N 모든 슬롯이 위 루프의 write()로 유효한 T 값으로 초기화됨.
    // 2) [MaybeUninit<T>; N]과 [T; N]은 동일한 메모리 레이아웃과 정렬을 가짐이 표준으로 보장됨.
    // 3) 원본 buf는 MaybeUninit 배열이므로 함수 종료 시 T의 중복 Drop을 호출하지 않음.
    let result = unsafe { ptr::read(buf.as_ptr().cast::<[T; N]>()) };
    Ok(result)
}

// ❌ Miri(Stacked Borrows)가 즉시 적발하는 대표적 별칭 위반 패턴 (실행 금지 예시)
// let mut val = 10u32;
// let raw = &mut val as *mut u32;
// let shared_read = val;       // 원본 val에 직접 접근하는 순간 raw의 배타 쓰기 태그가 무효화됨!
// unsafe { *raw = 20 };        // UB: 무효화된 Provenance 태그로 쓰기 시도
```

---

<a id="parser-allocation-bomb-fuzzing-and-ffi"></a>
### `10.0` 비신뢰 경계의 마침표: 파서 Allocation Bomb·퍼징(`cargo-fuzz`)과 C FFI(`catch_unwind` · 할당자 대칭) 규약

첫 번째 최전선은 **비신뢰 바이너리 파서의 Allocation Bomb 방어와 커버리지 유도 퍼징(`cargo-fuzz`)**입니다. RPC·WAL 파서([`02-storage-and-data-pipelines.md`](../cs/systems/02-storage-and-data-pipelines.md#wal-and-buffer-pool) `0.0`, [`languages/c.md`](./c.md) `9.6`)는 `klen`·`vlen`이 `0xFFFF_FFFF`로 조작될 때 패닉·OOM(`Exit 137`)으로 죽거나, 중첩 재귀 미제한 시 스레드 스택(`2~8 MiB`)이 고갈됩니다.

1. **상한·잔여 검증:** `MAX_FRAME_LEN`·`checked_add`/`saturating_add`와 `offset.saturating_add(total_frame) <= available_len` 확인 후 할당합니다(스트림 청크 확장).
2. **무패닉 슬라이싱·`max_depth`:** `[a..b]`·`.unwrap()` 대신 `.get(a..b)`·`?`와 `depth_budget`을 씁니다.
3. **`proptest` & `cargo-fuzz`(`libFuzzer`):** ① `&[u8]` 무패닉·무OOM `Result` 수렴과 ② 라운드트립을 검증하고 크래시 시드를 편입합니다.

두 번째 최전선은 **Rust ↔ C FFI 경계(`extern "C"`)의 패닉 격리와 할당자 대칭성**입니다. `extern "C" fn` 연동 시 ABI 두 철칙을 지킵니다([`languages/c.md`](./c.md) `8.5`).

* **패닉 격리:** `extern "C"` 언와인딩은 UB(`extern "C-unwind"` 제외)므로 `std::panic::catch_unwind`로 `-1`/`null`을 반환합니다(`abort` 대비 `Result`).
* **할당자 대칭:** `Box::into_raw`·`CString::into_raw`는 `jemalloc`/`mimalloc`·`Layout` 불일치로 C `free()`가 금지되며 Rust `from_raw`로 회수하고 `NulError`·`CStr::from_ptr` `to_owned()`로 UAF를 막습니다.

```rust
use std::ffi::{c_char, CStr, CString};
use std::panic::{self, AssertUnwindSafe};
use std::ptr;

const FRAME_MAGIC: [u8; 4] = *b"RFRM";
const HEADER_LEN: usize = 13; // magic(4) + depth(1) + klen(4) + vlen(4)
const MAX_FRAME_BODY: usize = 64 * 1024; // 64 KiB 도메인 상한으로 Allocation Bomb 차단
const MAX_NESTING_DEPTH: u8 = 16;        // 깊은 중첩 재귀에 의한 스택 오버플로 차단

#[derive(Debug, PartialEq, Eq)]
pub struct ParsedFrame<'a> {
    pub key: &'a [u8],
    pub value: &'a [u8],
}

#[derive(Debug, PartialEq, Eq)]
pub enum ParseError {
    Truncated,
    BadMagic,
    DepthExceeded,
    PayloadTooLarge,
}

// 1. 임의 바이트 퍼징(cargo-fuzz)에서도 절대 패닉·OOM을 일으키지 않는 방어적 파서
pub fn parse_frame_safe(input: &[u8], depth_budget: u8) -> Result<ParsedFrame<'_>, ParseError> {
    if depth_budget == 0 {
        return Err(ParseError::DepthExceeded);
    }
    let hdr = input.get(0..HEADER_LEN).ok_or(ParseError::Truncated)?;
    if hdr[0..4] != FRAME_MAGIC {
        return Err(ParseError::BadMagic);
    }
    let declared_depth = hdr[4];
    if declared_depth > MAX_NESTING_DEPTH {
        return Err(ParseError::DepthExceeded);
    }

    let klen = u32::from_be_bytes([hdr[5], hdr[6], hdr[7], hdr[8]]) as usize;
    let vlen = u32::from_be_bytes([hdr[9], hdr[10], hdr[11], hdr[12]]) as usize;

    // 일반 '+' 대신 saturating_add로 오버플로를 막고 할당/슬라이싱 전에 상한부터 검증
    let body_len = klen.saturating_add(vlen);
    if body_len > MAX_FRAME_BODY {
        return Err(ParseError::PayloadTooLarge);
    }
    let total_len = HEADER_LEN.saturating_add(body_len);
    let body = input.get(HEADER_LEN..total_len).ok_or(ParseError::Truncated)?;

    let (key, value) = body.split_at(klen);
    Ok(ParsedFrame { key, value })
}

// 2. C FFI 경계: catch_unwind 패닉 방벽 + 할당자 대칭(into_raw / from_raw) 규약
pub struct EngineHandle {
    prefix: String,
}

#[no_mangle]
pub unsafe extern "C" fn engine_create(c_prefix: *const c_char) -> *mut EngineHandle {
    let result = panic::catch_unwind(|| {
        if c_prefix.is_null() {
            return ptr::null_mut();
        }
        // SAFETY: 호출자(C)가 유효한 NUL 종단 문자열 포인터를 호출 기간 동안 보장함
        let prefix_str = match unsafe { CStr::from_ptr(c_prefix) }.to_str() {
            Ok(s) => s.to_owned(), // C 버퍼 수명에 의존하지 않도록 즉시 Rust 소유 String으로 복사
            Err(_) => return ptr::null_mut(),
        };
        Box::into_raw(Box::new(EngineHandle { prefix: prefix_str }))
    });
    result.unwrap_or(ptr::null_mut()) // 패닉 발생 시에도 C 스택으로 전파하지 않고 null 반환
}

#[no_mangle]
pub unsafe extern "C" fn engine_format_tag(
    handle: *const EngineHandle,
    name: *const c_char,
) -> *mut c_char {
    let result = panic::catch_unwind(AssertUnwindSafe(|| {
        if handle.is_null() || name.is_null() {
            return ptr::null_mut();
        }
        // SAFETY: engine_create로 발급된 유효 포인터 및 NUL 종단 C 문자열을 읽기 전용으로 참조
        let engine = unsafe { &*handle };
        let Ok(name_str) = (unsafe { CStr::from_ptr(name) }).to_str() else {
            return ptr::null_mut();
        };
        // 내부 NUL 바이트가 섞여 있으면 패닉(unwrap) 대신 null 에러로 안전하게 변환
        match CString::new(format!("{}:{}", engine.prefix, name_str)) {
            Ok(c_string) => c_string.into_raw(),
            Err(_) => ptr::null_mut(),
        }
    }));
    result.unwrap_or(ptr::null_mut())
}

// C의 free() 호출 금지: 반드시 Rust가 할당한 동일한 Global Allocator로 회수해 Drop 수행
#[no_mangle]
pub unsafe extern "C" fn engine_free_string(ptr: *mut c_char) {
    let _ = panic::catch_unwind(|| {
        if !ptr.is_null() {
            // SAFETY: engine_format_tag의 CString::into_raw로 생성되어 1회만 반환된 포인터
            drop(unsafe { CString::from_raw(ptr) });
        }
    });
}

#[no_mangle]
pub unsafe extern "C" fn engine_destroy(handle: *mut EngineHandle) {
    let _ = panic::catch_unwind(|| {
        if !handle.is_null() {
            // SAFETY: engine_create의 Box::into_raw로 생성되어 1회만 반환된 포인터
            drop(unsafe { Box::from_raw(handle) });
        }
    });
}
```

---

### 구획 7 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **Safe Rust 위협 경계** | 공간·시간 메모리 오염과 데이터 레이스 UB만 정적 제거 | 누수, 평문 잔존, 타이밍 부채널, OOM DoS를 언어 기본 보장으로 오판 | 6대 시스템·암호·FFI 경계를 별도 아키텍처 계층으로 설계 |
| **`Drop` 미실행 & Leakpocalypse** | `mem::forget`은 Safe이며 `Rc` 순환·`abort` 시 소멸자 생략 | 가드 `Drop` 안전성 전제 시 UAF, `abort` 시 코어 덤프 키 노출 | 클로저 스코프(`thread::scope`) 강제 + `close(self)` 소비 메서드 병행 |
| **DSE · Move · Affine 논스** | `write_volatile`+펜스로 소거, `Move`는 물리 `memcpy`만 수행 | Release `fill(0)` 증발, 스택 키 잔존, 논스 재사용으로 개인키 역산 | `Zeroizing`/`SecretBox`+`Debug` 마스킹, `Copy` 없는 `self` 소비 논스 |
| **타이밍 부채널 & `subtle`** | `Choice` 배리어·비트마스크/`CMOV`로 분기·조기 종료 제거 | `==` 바이트별 위조, LLVM 분기 재도입, 미가입 빠른 응답으로 계정 열거 | `ConstantTimeEq`·`ConditionallySelectable` + 더미 KDF 지연 평탄화 |
| **`unsafe` 건전성 & Miri** | 5대 권한을 열되 Safe 호출 UB 부재를 `// SAFETY:`로 증명 | 미초기화 `&mut T` UB, `&T -> *mut T` 및 무효 포인터 쓰기 폭발 | `MaybeUninit<T>`+패닉 드롭 가드 및 `cargo +nightly miri test` 검증 |
| **파서 OOM & C FFI** | 길이 선검증·퍼징, `extern "C"` 패닉 격리 및 할당자 대칭 회수 | 4B 헤더 Allocation Bomb OOM, FFI 언와인딩 UB, C `free()` 힙 손상 | `MAX_LEN`·`saturating_add`·`max_depth`+`cargo-fuzz`, `catch_unwind`·전용 해제 쌍 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 왜 `std::mem::forget`은 누수를 일으키는데도 Safe 함수이며, 이것이 `std::thread::scope` 설계에 어떤 영향을 주었나요?**
>   **A.** `Rc` 순환 등 Safe 코드만으로 `Drop`을 건너뛸 수 있음이 Leakpocalypse로 증명되어 안전성 불변식은 `Drop`에 의존할 수 없으며, `thread::scope`도 가드 반환 대신 클로저 내부 `join`을 강제하도록 설계되었습니다.
> * **Q. 비밀키를 `Drop`에서 `buf.fill(0)`으로 지우고 값으로 반환하면 왜 보안 취약점이 남나요?**
>   **A.** 이후 읽히지 않는 `0` 대입은 Release DSE로 삭제되고 값 `Move`마다 이전 스택에 사본이 남으므로, `Zeroizing`/힙 고정 버퍼로 포인터만 이동시키고 `write_volatile`과 컴파일러 펜스로 소거해야 합니다.
> * **Q. 직접 XOR 누적 루프를 짜도 암호 비교에서 왜 타이밍 부채널이 다시 열릴 수 있나요?**
>   **A.** LLVM 최적화기가 루프와 `diff == 0`을 분석해 조기 분기(`jnz`)를 재도입할 수 있으므로, 최적화 배리어·`CMOV`를 보장하는 `subtle::ConstantTimeEq`와 미가입 분기 더미 KDF를 함께 적용해야 합니다.
> * **Q. 미초기화 버퍼를 채울 때 `&mut T` 대신 `MaybeUninit<T>`를 써야 하는 이유는 무엇인가요?**
>   **A.** Rust에서는 유효하지 않은 비트의 `T`나 `&mut T`를 만드는 즉시 읽지 않아도 UB로 간주되어 최적화 파괴·잘못된 `Drop`이 발생하므로, `MaybeUninit<T>`에 기록한 뒤 초기화가 증명된 시점에만 `assume_init`으로 전환해야 합니다.
> * **Q. Rust 함수를 `extern "C"`로 노출할 때 지켜야 할 두 가지 경계 규칙은 무엇인가요?**
>   **A.** 패닉이 C 스택으로 언와인딩되면 UB이므로 최외곽 `std::panic::catch_unwind`로 에러 코드를 반환해야 하며, 할당자 불일치 힙 손상을 막기 위해 `into_raw` 포인터는 반드시 Rust 전용 해제 함수(`from_raw`)로 회수해야 합니다.

---

## 부록 A. 대여 검사기 · `Pin` · `select!` 취소 안전성 판정 퀴즈 (인터뷰 직전 스캔용)

각 코드의 **컴파일 통과 여부, 런타임 동작(패닉·기아·데이터 유실), 또는 최적화 후 결과**를 먼저 판정한 뒤 답을 확인하십시오. 모든 정상 경로 코드는 `rustc --edition=2021` 기준으로 실제 검증된 형태입니다.

**Q1. NLL 마지막 사용 시점 vs 메서드 경계 분할 대여(Split Borrow)**

```rust
struct Packet {
    header: Vec<u8>,
    body: Vec<u8>,
}

impl Packet {
    fn header_slice(&self) -> &[u8] { &self.header }
    fn push_body(&mut self, b: u8) { self.body.push(b); }
}

fn check_borrows(pkt: &mut Packet) {
    // [Case A] 필드 직접 접근
    let h = &pkt.header;
    let first = h.first().copied().unwrap_or(0);
    pkt.body.push(first);

    // [Case B] 서로 다른 두 필드 동시 가변 대여
    let h_mut = &mut pkt.header;
    let b_mut = &mut pkt.body;
    h_mut.push(1);
    b_mut.push(2);

    // [Case C] 메서드를 통한 조회 참조 보유 중 다른 필드 변이 메서드 호출
    let _hdr = pkt.header_slice();
    // pkt.push_body(3); // <-- 이 줄의 주석을 해제하면 컴파일될까요?
}
```

> 답: **Case A 통과, Case B 통과, Case C 컴파일 에러(`E0502`)**. Case A는 NLL 덕분에 `h`의 수명이 `h.first()` 호출 직후 끝나므로 이후 `pkt.body.push`가 허용되고, Case B는 컴파일러가 `pkt.header`와 `pkt.body`가 겹치지 않는 별개 메모리임을 정적으로 증명할 수 있습니다(`1.0`절). 반면 Case C의 `header_slice(&self)`는 시그니처상 `Packet` **전체**를 불변 대여하므로 `_hdr`가 이후에 다시 읽히는 한 `push_body(&mut self)`와 충돌합니다.

**Q2. `RefCell` 임시 가드 수명과 한 줄 표현식의 함정**

```rust
use std::cell::RefCell;

pub fn refcell_quiz() -> (Result<(), &'static str>, usize) {
    let queue = RefCell::new(vec![10, 20]);

    // [Case A] 한 문장 안에서 borrow() 결과를 조건으로 쓰며 내부에서 borrow_mut() 시도
    let case_a = if let Some(&v) = queue.borrow().first() {
        queue.try_borrow_mut().map(|mut q| q.push(v)).map_err(|_| "already borrowed")
    } else {
        Ok(())
    };

    // [Case B] 값을 먼저 복사해 블록에서 가드를 떨어뜨린 뒤 borrow_mut() 호출
    let first_val = { queue.borrow().first().copied() };
    if let Some(v) = first_val {
        queue.borrow_mut().push(v);
    }

    let final_len = queue.borrow().len();
    (case_a, final_len)
}
```

> 답: **`(Err("already borrowed"), 3)`**. `if let Some(&v) = queue.borrow().first() { ... }`에서는 우변 표현식이 만든 임시 `Ref` 가드의 수명이 **`if let` 블록 전체가 끝날 때까지 연장**됩니다(`2.0`절). 따라서 Case A에서 `try_borrow_mut()` 대신 `borrow_mut()`를 썼다면 런타임 패닉이 발생합니다. Case B처럼 중괄호 블록으로 가드를 먼저 드롭한 뒤 가변 대여해야 안전합니다.

**Q3. `.await` 경계 너머의 `std::sync::MutexGuard`와 `!Send` 전파**

```rust
use std::sync::{Arc, Mutex};

async fn flush_log(_len: usize) {}

pub fn spawn_quiz(shared: Arc<Mutex<Vec<u64>>>) {
    // [Case A] 가드를 .await 너머까지 살아 있게 둔 경우
    // tokio::spawn(async move {
    //     let mut guard = shared.lock().unwrap();
    //     guard.push(1);
    //     flush_log(guard.len()).await;
    //     guard.push(2);
    // });

    // [Case B] 중괄호 스코프로 .await 이전에 가드를 드롭한 경우
    tokio::spawn(async move {
        let cur_len = {
            let mut guard = shared.lock().unwrap();
            guard.push(1);
            guard.len()
        };
        flush_log(cur_len).await;
        shared.lock().unwrap().push(2);
    });
}
```

> 답: **Case A는 컴파일 에러(`future cannot be sent between threads safely`), Case B는 정상 통과**. `tokio::spawn`은 작업 훔치기 스케줄링을 위해 `Future: Send + 'static`을 요구합니다(`6.9`절). Case A는 `!Send`인 `std::sync::MutexGuard`가 `flush_log(...).await` 지점을 가로질러 상태 머신 필드에 저장되므로 전체 Future가 `!Send`가 되며, Case B는 `.await` 진입 전에 가드가 드롭되어 상태 머신에 `usize`(`Send`)만 남습니다.

**Q4. 빌드 프로필별 산술 오버플로와 `as` 캐스팅 · UTF-8 슬라이싱**

```rust
pub fn arithmetic_and_str_quiz(n: u8, raw_len: i32, text: &str) -> (Option<u8>, u32, Option<&str>) {
    // 1) n = 250일 때: 일반 `n + 10`은 Debug에서 패닉, Release에서 4로 래핑됨
    let safe_sum = n.checked_add(10);

    // 2) raw_len = -1일 때: `as u32`의 결과는?
    let casted = raw_len as u32;

    // 3) text = "한글Rust" (한글 각 3B + 영문 4B = 10B)일 때 바이트 오프셋 0..4 슬라이싱
    // let bad = &text[..4]; // <-- 실행 시 어떤 일이 일어날까요?
    let safe_prefix = text.get(..4);

    (safe_sum, casted, safe_prefix)
}
```

> 답: **`(None, 4294967295, None)`이며, `&text[..4]`를 실행하면 즉시 런타임 패닉**. `250_u8.checked_add(10)`은 Release 래핑 사고를 막고 `None`을 돌려줍니다(`5.2`절). `-1_i32 as u32`는 부호 비트가 그대로 재해석되어 `u32::MAX`가 되므로 반드시 `u32::try_from(raw_len)`을 써야 하며, `"한글Rust"`에서 오프셋 `4`는 두 번째 글자 `'글'`(`3..6`)의 중간 바이트이므로 `&text[..4]`는 패닉하고 `.get(..4)`만 안전하게 `None`을 반환합니다(`5.5`절).

**Q5. 자기참조 프레임(`!Unpin`)의 이동 차단과 스택 고정(`pin!`)**

```rust
use std::future::Future;
use std::marker::PhantomPinned;
use std::pin::Pin;
use std::task::{Context, Poll};

struct SelfRefTask {
    buf: [u8; 8],
    _pin: PhantomPinned,
}

impl Future for SelfRefTask {
    type Output = u8;
    fn poll(self: Pin<&mut Self>, _cx: &mut Context<'_>) -> Poll<u8> {
        Poll::Ready(self.buf[0])
    }
}

pub async fn pin_quiz() -> u8 {
    let task_a = SelfRefTask { buf: [7; 8], _pin: PhantomPinned };
    let task_b = SelfRefTask { buf: [9; 8], _pin: PhantomPinned };

    tokio::pin!(task_a);
    tokio::pin!(task_b);

    // std::mem::swap(task_a.as_mut().get_mut(), task_b.as_mut().get_mut()); // <-- 왜 컴파일 거부될까요?
    (&mut task_a).await
}
```

> 답: **`PhantomPinned`로 인해 `SelfRefTask`가 `!Unpin`이므로 `Pin::get_mut` 호출이 컴파일 타임에 차단됩니다(`6.6`절)**. `tokio::pin!(task_a)` 이후 `task_a`의 타입은 `Pin<&mut SelfRefTask>`로 섀도잉되어 안전한 코드에서 `&mut SelfRefTask`를 꺼내 `mem::swap`으로 주소를 뒤바꿀 수 없으며, 덕분에 자기참조 상태 머신을 힙 할당(`Box::pin`) 없이 스택 위에서 안전하게 `.await`할 수 있습니다.

**Q6. `tokio::select!` 루프의 타이머 초기화 기아와 `read_exact` 취소 비안전성**

```rust
use tokio::io::AsyncReadExt;
use tokio::net::TcpStream;
use tokio::sync::mpsc;
use tokio::time::{sleep, Duration};

// [버그 코드] 3초마다 채널 메시지가 계속 들어오고, 소켓에는 16바이트 중 8바이트만 도착한 상황
pub async fn buggy_select_loop(mut sock: TcpStream, mut rx: mpsc::Receiver<u64>) {
    let mut frame = [0u8; 16];
    loop {
        tokio::select! {
            _ = sleep(Duration::from_secs(5)) => {
                break; // (1) 이 전체 데드라인 분기는 과연 발동할까요?
            }
            msg = rx.recv() => {
                if msg.is_none() { break; }
            }
            res = sock.read_exact(&mut frame) => {
                let _ = res; // (2) 8바이트만 읽은 상태에서 rx.recv()가 먼저 완료되면 어떻게 될까요?
            }
        }
    }
}
```

> 답: **(1) 데드라인이 영원히 발동하지 않으며, (2) 소켓에서 이미 읽은 앞선 8바이트가 유실됩니다(`8.0`절)**. 첫째, 매 루프 회차마다 `sleep(5s)`가 새로 생성되므로 3초마다 `rx.recv()`가 이길 때마다 기존 타이머가 드롭되고 5초가 처음부터 다시 계산됩니다(루프 밖 `let deadline = sleep(...); tokio::pin!(deadline);` 후 `_ = &mut deadline`으로 고정해야 해결). 둘째, `read_exact`는 취소 비안전(Cancellation Unsafe) Future이므로 패배하여 드롭되는 순간 지역 슬라이스에 반쯤 채워진 진행 상태를 잃고 다음 회차에 `frame[0]`부터 덮어써 프로토콜 스트림이 깨집니다.

**Q7. `Semaphore` 동시성 제한과 개별 `timeout` 결합 순서**

```rust
use std::sync::Arc;
use tokio::sync::Semaphore;
use tokio::time::{sleep, timeout, Duration};

// 동시성 상한 1, 각 작업 실제 소요 시간 20ms, 타임아웃 30ms로 작업 2개를 동시에 실행할 때:
pub async fn semaphore_timeout_quiz() -> (bool, bool) {
    let sem = Arc::new(Semaphore::new(1));

    // [방식 A] 스폰 전에 1번 허가권을 먼저 점유한 상태에서, 안쪽에서 acquire()를 대기하도록 timeout 설정
    let p1 = Arc::clone(&sem).acquire_owned().await.unwrap();
    let h1 = tokio::spawn(async move {
        let _held = p1;
        sleep(Duration::from_millis(20)).await;
    });
    let s2 = Arc::clone(&sem);
    let wrong_second = timeout(Duration::from_millis(30), async move {
        let _p = s2.acquire().await.unwrap();
        sleep(Duration::from_millis(20)).await;
    }).await.is_ok();
    let _ = h1.await;

    // [방식 B] acquire()로 허가권을 얻은 직후에만 timeout 타이머 시작
    let p3 = Arc::clone(&sem).acquire_owned().await.unwrap();
    let h3 = tokio::spawn(async move {
        let _held = p3;
        sleep(Duration::from_millis(20)).await;
    });
    let s4 = Arc::clone(&sem);
    let right_second = {
        let _p = s4.acquire().await.unwrap();
        timeout(Duration::from_millis(30), sleep(Duration::from_millis(20))).await.is_ok()
    };
    let _ = h3.await;

    (wrong_second, right_second)
}
```

> 답: **`(false, true)`**. 방식 A는 첫 번째 작업이 세마포어를 쥐고 있는 대기 시간(`20ms`)까지 두 번째 작업의 `timeout(30ms)`에서 차감되어 총 `40ms > 30ms`로 정상 작업이 억울하게 타임아웃됩니다(`8.3`절). 방식 B처럼 반드시 `sem.acquire().await` 통과 직후에 지연 팩토리로 작업 Future와 `timeout`을 시작해야 순수 실행 시간만 측정됩니다.

**Q8. `Drop` 내부의 일반 0 덮어쓰기(DSE)와 `std::mem::forget`의 안전 경계**

```rust
use zeroize::Zeroize;

pub struct NaiveKey([u8; 32]);
impl Drop for NaiveKey {
    fn drop(&mut self) {
        self.0.fill(0); // (1) --release 빌드에서 이 코드는 실행될까요?
    }
}

pub struct HardenedKey(Box<[u8; 32]>);
impl Drop for HardenedKey {
    fn drop(&mut self) {
        self.0.zeroize(); // write_volatile + compiler_fence(SeqCst)
    }
}

pub fn drop_security_quiz(k1: NaiveKey, k2: HardenedKey) {
    drop(k1);
    std::mem::forget(k2); // (2) unsafe 없이 컴파일되며, k2의 zeroize()는 호출될까요?
}
```

> 답: **(1) `NaiveKey::drop`의 `fill(0)`은 Release 최적화(Dead Store Elimination)에서 삭제될 수 있으며, (2) `mem::forget(k2)`는 Safe Rust에서 정상 컴파일되고 `HardenedKey::drop`(`zeroize`)은 호출되지 않습니다(`9.0`, `9.2`절)**. 소멸 직전 읽히지 않는 일반 메모리 쓰기는 LLVM이 제거하므로 비밀 소거에는 `zeroize`(`write_volatile` + 컴파일러 펜스)와 스택 사본을 막는 `Box` 힙 고정이 필수이며, `mem::forget`·순환 참조·`panic = "abort"`에서는 `Drop` 자체가 건너뛰어지므로 메모리 안전성(`unsafe` 불변식)을 `Drop` 실행 여부에 의존해서는 안 됩니다.
