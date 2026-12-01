# 시스템 보안 · 샌드박싱 · 암호/인가 인터뷰·실무 가이드북

이 문서는 애플리케이션 코드 수준의 인가 검증을 넘어, 메모리 안전성과 실행 경계부터 분산 서비스 간 암호·신원 증명까지 하나의 방어 사슬로 묶는 **선형 가이드북**입니다. 스택·힙 메모리 레이아웃 오염과 커널·컴파일러의 3중 방어(`Canary · NX · ASLR`) 및 Info Leak 한계(`0.0`)에서 출발해, 공유 호스트 커널 컨테이너의 탈옥 공격 표면과 `Capabilities` · `PR_SET_NO_NEW_PRIVS` · Rootless `User Namespace` · `pivot_root` 격리(`0.6 → 1.8`), `seccomp-bpf` · `Landlock` · `gVisor`/Firecracker MicroVM/Wasm 트레이드오프(`2.4 → 3.8`)로 적대적 실행 표면을 좁힌 뒤, 메모리 내 평문 키 잔존을 차단하는 `AEAD` · `KMS/HSM` 봉투 암호화와 `Rust` RAII `Zeroize` 메모리 소거(`4.4 → 6.8`), 그리고 네트워크 전송과 분산 인가 경계를 세우는 `ECDHE`/`PKI` · `TLS 1.3` · Zero-Trust `mTLS` · `OAuth 2.1`/`OIDC`/`Passkey` · Zanzibar `ReBAC` 그래프(`7.4 → 10.0`)까지 인과 흐름에 따라 해명합니다.

## 이 문서의 사용법

- **기존 문서와의 경계:** 가상메모리 페이지 테이블·모드 전환·기본 네임스페이스/`cgroups` 기저는 `01` 권에서 다룬 원리를 전제하며 재서술하지 않습니다. C 포인터·수명 규율은 [`languages/c.md`](../../languages/c.md), `Rust` 소유권·`Drop`·RAII 경계는 [`languages/rust.md`](../../languages/rust.md), `Go` 런타임과 표준 `crypto`/`net/http` 모델은 [`languages/go.md`](../../languages/go.md), 웹 계층 OWASP 방어(XSS·CSRF·SSRF·쿠키·헤더)는 [`practice/ts/07-security-owasp-and-web-defense.md`](../../practice/ts/07-security-owasp-and-web-defense.md)를 선행 기저로 연결합니다.
- **언어 배정:** Part 1(`0.0 → 3.8`)은 커널 UAPI 구조체와 시스템 콜 플래그(`prctl`, `unshare`, `pivot_root`, `sock_filter`, `landlock_*`)가 직접 드러나는 **`C17 (Linux)`**를, Part 2(`4.4 → 6.8`)는 소유권·RAII `Drop` 시점에 비밀 버퍼를 강제 소거하는 **`Rust`**를, Part 3(`7.4 → 10.0`)은 표준 라이브러리 기반 TLS/`mTLS` 제어 평면과 `OAuth 2.1`/Zanzibar 그래프 평가기를 간결하게 표현하는 **`Go`**를 사용합니다.
- **읽는 법:** 각 구획 말미의 `10초 치트시트 & 면접 방어선`과 권말 부록을 먼저 확인하면 핵심 트레이드오프와 장애 원인을 빠르게 짚을 수 있습니다. Part 1의 모든 `c` 코드 블록은 Linux UAPI 표준으로 작성되었으며 `scripts/linux_uapi_stubs` 경로를 포함해 `clang -std=c17 -fsyntax-only` 0 에러를 검증했습니다.

---

## 목차

- Part 1. 메모리 오염 방어와 적대적 코드 실행 샌드박싱
  - 구획 1. 메모리 방어 3종, 컨테이너 탈옥 한계, `Capabilities` · `User Namespace` · `pivot_root` (`0.0 → 1.8`)
    - [`0.0` [Bridge 0] 메모리 레이아웃 오염과 커널·컴파일러 방어 3종(Stack Canary · NX/`W^X` · ASLR/PIE) 및 Info Leak 한계](#memory-corruption-canary-nx-aslr)
    - [`0.6` 공유 호스트 커널 컨테이너의 탈옥(Escape) 공격 표면과 왜 기본 컨테이너는 적대적 코드 샌드박스가 아닌가](#shared-kernel-container-escape-limits)
    - [`1.2` Linux `Capabilities` 최소 권한 절단(`CAP_SYS_ADMIN` 박탈 · `PR_SET_NO_NEW_PRIVS`) 구현](#linux-capabilities-and-no-new-privs)
    - [`1.8` Rootless `User Namespace` UID/GID 매핑 격리와 `mount` 네임스페이스 + `pivot_root`(`chroot` 탈출 방어) 구현](#user-namespace-and-pivot-root)
  - 구획 2. `seccomp-bpf` · Landlock/LSM과 `gVisor` vs `Firecracker MicroVM` vs `Wasm/WASI` (`2.4 → 3.8`)
    - [`2.4` `seccomp-bpf` 아키텍처 검증(`AUDIT_ARCH_*`)과 시스콜 화이트리스트 BPF 필터 직접 구현](#seccomp-bpf-syscall-allowlist)
    - [`3.1` LSM 계층(AppArmor/SELinux)과 비특권 프로세스 자가 파일시스템 샌드박싱 `Landlock` 시스콜 구현](#landlock-and-lsm-isolation)
    - [`3.8` 적대적 멀티테넌트 격리 트레이드오프(`gVisor` vs `Firecracker MicroVM`/KVM vs `Wasm/WASI`) 및 사이드채널 · 네트워크 Egress 통제](#gvisor-firecracker-wasm-sandbox-tradeoffs)
- Part 2. AEAD 대칭 암호와 KMS 봉투 암호화 · 결정론적 메모리 소거
  - 구획 3. 대칭 암호 모드와 `AES-256-GCM` AEAD 불변식 (`4.4 → 5.4`)
    - [`4.4` [Bridge 1] ECB 패턴 노출 · CBC Padding Oracle 취약점과 기밀성+무결성 결합 AEAD로의 수렴](#block-cipher-modes-to-aead)
    - [`5.4` `AES-256-GCM` Nonce 재사용 참사 방지(Affine 일회성 논스 래퍼), AAD(`tenant_id`) 문맥 바인딩, 키 회전 버전 헤더 구현](#aes-256-gcm-nonce-and-aad-binding)
  - 구획 4. KMS/HSM 신뢰 경계와 `Drop` 메모리 제로화(`Zeroize`) 봉투 암호화 (`6.0 → 6.8`)
    - [`6.0` KMS/HSM 마스터 키(KEK) 비노출 불변식과 봉투 암호화(Envelope Encryption) 수명 주기](#kms-hsm-and-envelope-encryption)
    - [`6.8` 복호화된 평문 DEK의 RAII `Drop` 결정론적 메모리 제로화(`write_volatile` + 컴파일러 펜스 `Zeroize`) 및 상수 시간 검증 봉투 암호화 엔진](#dek-raii-zeroize-and-constant-time)
- Part 3. TLS 1.3 · Zero-Trust `mTLS`와 현대 인증 · Zanzibar `ReBAC` 인가
  - 구획 5. ECDHE · PKI · TLS 1.3(`0-RTT` 위험)과 서비스 간 `mTLS` (`7.4 → 8.6`)
    - [`7.4` [Bridge 2] ECDHE 순방향 비밀성, PKI 인증서 체인 검증, TLS 1.3 핸드셰이크와 `0-RTT` 재전송 방어 게이트](#ecdhe-pki-and-tls13-0rtt-risk)
    - [`8.6` 성곽 모델 붕괴와 Zero-Trust 내부망: 단기 인증서 자동 회전 및 SPIFFE SAN 검증 서비스 간 `mTLS` 구현](#zero-trust-and-service-mtls)
  - 구획 6. `OAuth 2.1 + PKCE` · `OIDC` · Passkey와 `RBAC` · `ABAC` · Zanzibar `ReBAC`(`Zookie`) (`9.3 → 10.0`)
    - [`9.3` `OAuth 2.1 + PKCE(S256)` · Refresh Token 재사용 탐지, `OIDC` 클레임 검증, WebAuthn Passkey 피싱 저항 원리](#oauth21-pkce-oidc-and-passkey)
    - [`10.0` `RBAC`/`ABAC` 한계와 Zanzibar식 그래프 인가(`ReBAC` Relation Tuple · New Enemy 문제 차단 스냅샷 토큰 `Zookie`) 인가 엔진 구현](#rbac-abac-and-zanzibar-rebac-zookie)
- 부록 A. 샌드박스 격리 · 암호/키 수명 · Zero-Trust 인증/인가 감사 치트시트

---

# Part 1. 메모리 오염 방어와 적대적 코드 실행 샌드박싱

## 구획 1. 메모리 방어 3종, 컨테이너 탈옥 한계, `Capabilities` · `User Namespace` · `pivot_root` (`0.0 → 1.8`)

<a id="memory-corruption-canary-nx-aslr"></a>
### `0.0` [Bridge 0] 메모리 레이아웃 오염과 커널·컴파일러 방어 3종(Stack Canary · NX/`W^X` · ASLR/PIE) 및 Info Leak 한계

> **선행 기저:** `01` 권의 가상 주소 공간·페이지 테이블 권한 비트(`R/W/X`) 기저와 [`languages/c.md`](../../languages/c.md)의 포인터·스택 프레임 모델을 출발선으로 삼습니다.

가상 주소 공간의 각 세그먼트와 페이지 권한 비트를 이해했다면, 이제 **데이터와 제어 흐름 메타데이터의 동거**가 어떻게 메모리 오염 보안 취약점으로 이어지는지 살펴볼 차례입니다. 프로세스의 가상 주소 공간에서 함수 호출을 추적하는 **스택(Stack)**은 높은 주소에서 낮은 주소 방향으로 자라며, 함수 내 지역 버퍼는 낮은 주소에서 높은 주소 방향으로 데이터를 채웁니다. 그 결과 사용자가 입력한 바이트 배열 바로 위(높은 주소)에 함수가 끝난 뒤 돌아갈 **복귀 주소(Return Address, `RIP`)**가 나란히 놓입니다. 길이 검증 없는 메모리 복사가 버퍼 경계를 넘어 복귀 주소를 덮어쓰면, 공격자는 프로그램의 다음 실행 흐름을 원하는 명령어 주소로 납치(Control-Flow Hijacking)할 수 있습니다.

`Linux x86-64` 프로세스의 사용자 가상 주소 공간과 단일 스택 프레임의 배치는 다음과 같습니다.

| 주소 방향 | 프로세스 가상 메모리 세그먼트 | 스택 프레임 내부 상세 배치 (높은 주소 → 낮은 주소) |
| :--- | :--- | :--- |
| **높은 주소** | `Stack` (함수 호출마다 아래로 성장) | **1. 호출자 스택 프레임** (인자 및 이전 문맥) |
| ↑ | `mmap` 영역 (공유 라이브러리 `.so`, 익명 매핑) | **2. 복귀 주소 (`Saved RIP`)** — 함수 `ret` 시 점프할 코드 주소 |
| \| | `Heap` (동적 할당 시 위로 성장) | **3. 이전 프레임 포인터 (`Saved RBP`)** |
| ↓ | `.bss` (초기화되지 않은 전역·정적 변수, `0` 채움) | **4. Stack Canary** — 컴파일러가 삽입한 무작위 검증 값 |
| **낮은 주소** | `.data` (초기화된 변수) / `.rodata` · `.text` (기계어 코드) | **5. 지역 버퍼 (`buf[0 ... 63]`)** — 쓰기 시 **위로(4 → 3 → 2 순서)** 덮어씀 |

단일 취약점이 곧바로 원격 코드 실행(RCE)으로 이어지지 않도록 현대 컴파일러와 OS 커널, CPU 하드웨어는 서로 다른 단계에서 작동하는 **심층 방어(Defense in Depth) 3종**을 겹쳐 적용합니다.

1. **Stack Canary (컴파일러 방어, `-fstack-protector-strong`):**
   함수 진입 시 스레드 로컬 영역(Linux `x86-64` 기준 `fs:0x28`)에서 읽어온 비밀 난수(Canary)를 지역 버퍼와 `Saved RBP`/`Saved RIP` 사이에 심어두고, 함수가 `ret` 명령어로 복귀하기 직전에 이 값이 변조되었는지 검사합니다. 연속적인 스택 오버플로가 복귀 주소에 도달하려면 반드시 Canary를 먼저 덮어써야 하므로 변조 즉시 프로세스를 강제 종료(`__stack_chk_fail` → `SIGABRT`)시켜 제어 흐름 탈취를 차단합니다.
   * **깨지는 조건:** 연속 복사가 아닌 인덱스 계산 오류로 특정 오프셋만 골라 덮어쓰는 임의 위치 쓰기(Arbitrary Write), 힙 영역 오버플로(함수 포인터·vtable 변조), 또는 선행 메모리 읽기 취약점으로 Canary 값 자체가 먼저 유출된 경우에는 우회됩니다.
2. **DEP / NX Bit (하드웨어·커널 방어, `W^X` — Write XOR Execute):**
   공격자가 스택이나 힙 버퍼에 기계어 쉘코드를 심어두고 그 주소로 점프시키지 못하도록, 페이지 테이블 엔트리(PTE)의 **`NX`(No-Execute) 비트**를 켜서 데이터 영역(스택, 힙, `.data`, `.bss`)의 실행 권한을 박탈하고 `.text` 코드 영역은 읽기 전용으로 잠급니다. 스택 주소로 `RIP`가 점프하는 순간 CPU가 즉시 페이지 폴트(`SIGSEGV`)를 발생시킵니다. JIT 컴파일러처럼 런타임에 기계어를 생성해야 하는 경우에도 쓰기(`PROT_WRITE`)와 실행(`PROT_EXEC`) 권한을 동시에 주지 않고, 쓰기 완료 후 `mprotect()`로 쓰기 비트를 제거하고 실행 비트만 켜는 **`W^X` 상태 전이**를 지켜야 합니다.
   * **깨지는 조건:** 공격자는 새 기계어를 주입하는 대신 이미 실행 권한이 있는 `.text`나 표준 라이브러리(`libc`) 내부의 기존 명령어 조각들(`ret`으로 끝나는 **Gadget**)의 주소를 스택에 연달아 쌓아 올려 `system("/bin/sh")` 같은 동작을 조립하는 **ROP(Return-Oriented Programming)** 기법으로 `NX`를 우회합니다.
3. **ASLR (커널·로더 방어, Address Space Layout Randomization, PIE 포함):**
   ROP 공격이 성공하려면 프로세스 메모리에 적재된 `libc` 함수나 가젯의 정확한 가상 주소를 공격자가 미리 알아야 합니다. 커널은 프로그램이 실행될 때마다 스택, 힙, 공유 라이브러리(`mmap`), 그리고 PIE(Position Independent Executable)로 빌드된 실행 파일 본체의 시작 주소를 무작위로 배치하여 고정 주소 기반 공격을 무력화합니다.
   * **깨지는 조건:** **메모리 정보 유출(Info Leak) 버그에 취약합니다.** 초기화되지 않은 버퍼나 경계 밖 읽기(Out-of-Bounds Read)를 통해 라이브러리 내부 포인터 단 하나만 응답에 섞여 외부로 유출되면(`../../web/nodejs-nestjs.md §3.2`에서 다룬 `Buffer.allocUnsafe` 잔해 노출이나 Heartbleed류 취약점이 치명적인 이유입니다), 공격자는 유출된 주소에서 오프셋을 빼서 모듈 전체의 베이스 주소를 역산해 ASLR을 무력화할 수 있습니다. (또한 마스터 프로세스를 한 번만 띄우고 `fork()`로 워커만 복제해 재사용하는 서버 구조에서는 자식 프로세스들이 부모와 동일한 ASLR 메모리 배치를 공유한다는 한계도 존재합니다.)

언어 차원의 **메모리 안전성(Memory Safety)** 모델 선택 또한 중요한 트레이드오프입니다. 커널과 컴파일러의 3중 방어는 공격 성공 난이도를 높이는 완화책(Mitigation)일 뿐 메모리 오염 버그 자체를 없애지 못합니다. 근본 원인인 **공간 안전성 위반**(경계 밖 접근)과 **시간 안전성 위반**(`Use-After-Free`, 해제된 메모리를 남은 포인터로 재참조)을 다루는 언어별 트레이드오프는 세 갈래로 나뉩니다.

| 모델 및 대표 언어 | 공간·시간 안전성 확보 방식 | 런타임·엔지니어링 트레이드오프 |
| :--- | :--- | :--- |
| **수동 제어 (`C`, `C++`)** | 런타임 강제 검증 없음 (RAII·스마트 포인터 규율 및 테스트 단계 ASan 등 의존) | 런타임 오버헤드 최소·하드웨어 직접 제어 가능, 단 한 곳의 수명·경계 실수가 보안 취약점으로 직결 |
| **추적형 GC (`JS/TS`, `Go`, `Java`)** | 배열 경계 런타임 검사 + 도달 가능한 객체는 회수하지 않아 `Use-After-Free`를 구조적으로 방지 | 높은 개발 생산성·시간적 메모리 안전 보장, 대신 GC 일시 정지(Pause)·CPU 스캔 비용과 여유 힙 메모리 오버헤드 지불 |
| **소유권·대여 (`Rust`)** | 컴파일 타임에 `'가변 참조 1개 XOR 불변 참조 N개'`와 수명(Lifetime) 규칙 강제 + 경계 검사 | GC 없이 메모리 안전성과 예측 가능한 지연 달성, 대신 양방향 그래프·복잡한 공유 구조 설계 난이도 상승 및 `unsafe` 블록 내부는 수동 검증 책임 잔존 |

**실무 선택 기준 및 함정**
* **선택 기준:** 신뢰할 수 없는 외부 바이트 스트림(이미지·미디어 코덱, 압축 해제, 네트워크 프로토콜 파서)을 직접 파싱하는 모듈은 C/C++ 네이티브 애드온을 직접 노출하기보다 메모리 안전 언어(Rust/Go/TS)로 구현하거나 샌드박스 프로세스로 격리하는 것이 현대 보안 아키텍처의 기본 원칙입니다.
* **면접·실무 함정:** *"GC 기반 언어(Node.js, Java)를 쓰면 메모리 관련 보안 취약점으로부터 완전히 안전한가요?"* → 그렇지 않습니다. 첫째, GC 언어는 `Use-After-Free`나 네이티브 스택 오버플로는 방지해 주지만 Node.js의 이미지 처리(`sharp`/`libvips`), 암호화(`OpenSSL`), DB 드라이버 등 **하부 C/C++ 네이티브 바인딩 계층**의 메모리 오염에는 그대로 노출됩니다. 둘째, GC 위에서도 객체 참조를 해제하지 않는 논리적 메모리 누수(DoS로 이어짐)와 미초기화 슬랩 메모리 노출(`Buffer.allocUnsafe`), 프로토타입 오염 같은 런타임 고유 취약점은 여전히 발생합니다.

아래 `C17` 코드는 `W^X` 페이지 권한 전이, 스택 성장 방향 확인, 그리고 컴파일러의 Dead-Store Elimination(DSE) 최적화를 피하면서 잔존 민감 데이터를 소거해 Info Leak을 막는 최소 경계 패턴을 보여줍니다.

```c
#define _GNU_SOURCE
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

/* 컴파일러의 Dead-Store Elimination(DSE) 최적화를 차단해 비밀 버퍼를 강제 소거 */
static void secure_zero_mem(void *ptr, size_t len) {
    volatile unsigned char *p = (volatile unsigned char *)ptr;
    while (len--) {
        *p++ = 0;
    }
}

/* 스택 프레임 성장 방향(높은 주소 -> 낮은 주소) 검증 */
static bool check_stack_grows_down(uintptr_t caller_addr) {
    volatile char local_buf[64];
    local_buf[0] = 'A';
    return (uintptr_t)&local_buf[0] < caller_addr;
}

int verify_wx_and_zeroize(void) {
    long page_sz = sysconf(_SC_PAGESIZE);
    if (page_sz <= 0) {
        return -1;
    }

    /* 1. W^X 원칙: 쓰기 가능한 페이지는 처음부터 PROT_EXEC 없이 할당 */
    void *jit_page = mmap(NULL, (size_t)page_sz,
                          PROT_READ | PROT_WRITE,
                          MAP_PRIVATE | MAP_ANON, -1, 0);
    if (jit_page == MAP_FAILED) {
        perror("mmap");
        return -1;
    }

    /* 쓰기 단계: x86-64 'ret' (0xC3) 명령어 기록 가정 */
    uint8_t *code = (uint8_t *)jit_page;
    code[0] = 0xC3;

    /* 2. 쓰기 완료 후 쓰기 비트를 제거하고 실행 권한만 부여 (W -> X 전이) */
    if (mprotect(jit_page, (size_t)page_sz, PROT_READ | PROT_EXEC) != 0) {
        perror("mprotect W^X");
        munmap(jit_page, (size_t)page_sz);
        return -1;
    }

    /* 3. Info Leak 방지: 응답 버퍼나 스택 잔여 민감 데이터는 반환 전 강제 0 초기화 */
    char secret_scratch[64];
    memset(secret_scratch, 0x5A, sizeof(secret_scratch));
    secure_zero_mem(secret_scratch, sizeof(secret_scratch));

    bool grows_down = check_stack_grows_down((uintptr_t)&secret_scratch[0]);
    printf("stack grows down: %s\n", grows_down ? "true" : "false");

    munmap(jit_page, (size_t)page_sz);
    return 0;
}
```

<a id="shared-kernel-container-escape-limits"></a>
### `0.6` 공유 호스트 커널 컨테이너의 탈옥(Escape) 공격 표면과 왜 기본 컨테이너는 적대적 코드 샌드박스가 아닌가

메모리 보호 3종(`Canary · NX · ASLR`)이 단일 프로세스의 메모리 변조를 늦추는 장치라면, 운영체제 수준의 샌드박싱은 이미 프로세스 내부에서 임의 코드 실행(RCE)을 달성한 공격자나 아예 처음부터 악의적인 코드를 업로드해 실행하는 **적대적 멀티테넌트(Adversarial Multi-Tenant)**를 호스트로부터 가두는 문제입니다. 여기서 흔히 빠지는 설계 착각이 *"Docker/OCI 컨테이너로 띄웠으니 안전하다"*는 믿음입니다.

기본 OCI 컨테이너는 게스트 OS를 따로 부팅하는 가상머신이 아니라, 호스트 리눅스 커널 위에서 **`Namespace`(시야 격리)**와 **`cgroup`(CPU·메모리·PID 상한)**만 씌운 일반 프로세스입니다. 모든 컨테이너는 `Ring 0`에서 동작하는 **단일 호스트 커널 바이너리와 커널 메모리 공간을 공유**합니다.

* **광대한 시스콜 공격 표면(Attack Surface):** 현대 리눅스 커널은 `300~400`개 이상의 시스템 콜(`ioctl`, `bpf`, `io_uring`, `userfaultfd`, `keyctl`, `mount`, `ptrace`, 다수의 소켓 프로토콜 패밀리)과 파일시스템·네트워크 패킷 파서, 디바이스 드라이버를 `Ring 0`에 노출합니다. 컨테이너 내부에서 커널 메모리 오염 취약점(예: Dirty COW, Dirty Pipe, `io_uring` 또는 `nf_tables` `Use-After-Free` 등)을 단 하나라도 발현시키면, 공격자는 커널 내 자신의 `task_struct->cred` 포인터를 덮어써 즉시 호스트 전체의 `root` 권한을 탈취합니다.
* **기본 컨테이너가 적대적 코드 샌드박스가 아닌 구체적 탈옥(Escape) 경로 4가지:**
  1. **과도한 기본 `Capabilities`와 `--privileged` 오용:** 기본 컨테이너가 `UID 0`으로 시작하면 `CAP_NET_RAW`, `CAP_SYS_CHROOT` 등 다수 권한이 남습니다. 특히 빌드나 디버깅 편의로 `CAP_SYS_ADMIN` 또는 `--privileged`를 부여하면 컨테이너 안에서 호스트 디스크 디바이스(`/dev/sda1`)를 직접 `mount`하거나 `cgroup v1`의 `release_agent` / `core_pattern` 후크를 변조해 호스트에서 임의 명령을 실행할 수 있습니다.
  2. **네임스페이스화되지 않은 `/proc` · `/sys` 및 소켓 마운트:** `procfs`와 `sysfs` 일부 경로는 전역 커널 상태를 반영하므로 읽기 전용 마운트나 마스킹이 빠지면 정보 유출·조작 통로가 됩니다. 특히 Docker-in-Docker를 위해 호스트 `/var/run/docker.sock`을 컨테이너에 바인드 마운트하는 구성은 호스트 `root` 권한을 그대로 넘기는 것과 동일합니다.
  3. **호스트 `User Namespace` 미적용(`UID 0` 동일성):** 별도 `User Namespace` 매핑 없이 컨테이너 내부 `UID 0`으로 동작하면, 호스트 커널이 기록하는 프로세스 실제 소유자(`kuid`) 역시 호스트 `UID 0`입니다. 볼륨 마운트 오설정이나 커널 경로 우회가 발생할 때 곧바로 호스트 `root` 소유 파일과 프로세스에 접근합니다.
  4. **공유 자원 DoS 및 하드웨어 사이드채널:** 동일 커널의 `dentry`/`inode` 슬랩 캐시, 소켓 버퍼, 페이지 캐시, CPU 분기 예측기(Spectre류)를 공유하므로 한 컨테이너가 다른 테넌트의 데이터를 추론하거나 호스트 커널 패닉·자원 기아를 유발할 수 있습니다.

따라서 신뢰할 수 없는 코드를 다루는 서비스에서는 기본 컨테이너를 최종 방벽으로 보지 않고, **권한 절단(`Capabilities` + `PR_SET_NO_NEW_PRIVS`) → 신원·루트 격리(Rootless `User Namespace` + `pivot_root`) → 시스콜·경로 축소(`seccomp-bpf` + `Landlock`) → 커널 경계 분리(`gVisor` / `Firecracker MicroVM`)**로 이어지는 다층 방어 사다리를 쌓아야 합니다.

<a id="linux-capabilities-and-no-new-privs"></a>
### `1.2` Linux `Capabilities` 최소 권한 절단(`CAP_SYS_ADMIN` 박탈 · `PR_SET_NO_NEW_PRIVS`) 구현

전통적인 UNIX 권한 모델은 모든 권한을 가진 `UID 0(root)`과 비특권 사용자(`UID != 0`)의 이분법으로 동작했습니다. 웹 서버가 `80`/`443` 포트만 열기 위해 `root`로 기동했다가 RCE를 당하면 호스트 전체 파일과 커널 모듈을 장악당하는 문제를 줄이기 위해, 리눅스 커널은 `root`의 특권을 기능별 비트마스크로 쪼갠 **Linux Capabilities**(`CAP_*`)를 도입했습니다.

커널은 스레드마다 다음 **5종 Capability 집합**(실무 권한 제어의 핵심은 아래 4개 집합과 `Ambient`)을 유지하며 권한을 판정합니다.

| Capability 집합 | 커널 내 역할 | `execve()` 전이 및 방어 핵심 |
| :--- | :--- | :--- |
| **`Effective` (`E`)** | 커널이 권한 검사 시 실제로 확인하는 활성 비트 | 실제 실행 시점에는 반드시 필요한 최소 비트만 유지(가능하면 `0`) |
| **`Permitted` (`P`)** | 프로세스가 `Effective`로 끌어올릴 수 있는 권한 상한 | 한 번 `P`에서 비트를 지우면 비특권 프로세스는 다시 복구 불가 |
| **`Inheritable` (`I`)** | `execve()` 시 파일의 `Inheritable` 비트와 AND 결합될 후보 집합 | `Ambient` 집합과 결합해 자식 바이너리로 최소 권한을 물려줄 때 사용 |
| **`Bounding` (`B`)** | 프로세스와 모든 후손이 절대 초과할 수 없는 영구 상한 | `PR_CAPBSET_DROP`으로 제거하면 SUID 바이너리·파일 Caps로도 복구 불가 |

**`CAP_SYS_ADMIN`이 사실상 '새로운 root'인 이유와 절단 원칙**
* `CAP_SYS_ADMIN`은 파일시스템 `mount`, `umount`, `setns` 네임스페이스 진입, `bpf` 풀 권한, 커널 키링, 각종 디바이스 `ioctl` 등 수십 개의 서로 다른 커널 하위 시스템 권한 검사를 한데 묶어 둔 만능 비트입니다. 컨테이너나 워커 프로세스에 `CAP_SYS_ADMIN`이 남아 있으면 나머지 네임스페이스 격리가 쉽게 무력화되므로, 초기화 직후 가장 먼저 Bounding Set과 Permitted/Effective 집합에서 박탈해야 합니다.
* **`PR_SET_DUMPABLE = 0` 및 `PR_SET_NO_NEW_PRIVS = 1` 잠금:** 권한을 내려놓은 뒤에도 코어 덤프나 `/proc/pid/mem` 접근으로 키가 새는 것을 막기 위해 `PR_SET_DUMPABLE`을 `0`으로 끕니다. 이어서 **`prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)`**을 호출해 프로세스와 모든 자식 프로세스가 이후 `execve()`를 통해 Set-UID/Set-GID 바이너리(`sudo`, `su`, `passwd`)나 파일 Capabilities(`setcap`)를 실행하더라도 **새로운 권한을 절대 획득하지 못하도록** 비가역적으로 잠급니다.
* **왜 `PR_SET_NO_NEW_PRIVS`가 `seccomp`/`Landlock`의 필수 선행 조건인가:** 만약 `PR_SET_NO_NEW_PRIVS` 없이 비특권 부모 프로세스가 자식에게 시스콜 필터(`seccomp`)를 씌운 뒤 Set-UID `root` 바이너리를 `execve`할 수 있다면, 부모가 `openat`이나 `setuid` 에러를 조작해 SUID 바이너리가 권한을 내리는 코드를 건너뛰거나 잘못된 경로를 열게 만드는 **Confused Deputy 공격**이 성립합니다. 이 권한 상승 경로를 구조적으로 막기 위해 커널은 `CAP_SYS_ADMIN` 없는 프로세스의 `seccomp`/`Landlock` 적용 전 `PR_SET_NO_NEW_PRIVS` 활성화를 강제합니다.

```c
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <sys/capability.h>
#include <sys/prctl.h>

/* 워커 프로세스 초기화 직후 위험한 Capability와 권한 재획득 경로를 비가역적으로 차단 */
int drop_worker_privileges(bool keep_net_bind) {
    static const cap_value_t drop_caps[] = {
        CAP_SYS_ADMIN,
        CAP_SYS_PTRACE,
        CAP_SYS_CHROOT,
        CAP_NET_ADMIN,
        CAP_SETUID,
        CAP_SETGID
    };

    /* 1. Bounding Set에서 고위험 Capability를 영구 제거 (execve 이후에도 복구 불가) */
    for (size_t i = 0; i < sizeof(drop_caps) / sizeof(drop_caps[0]); ++i) {
        if (prctl(PR_CAPBSET_DROP, (unsigned long)drop_caps[i], 0L, 0L, 0L) != 0) {
            if (errno != EINVAL && errno != EPERM) {
                perror("PR_CAPBSET_DROP");
                return -1;
            }
        }
    }

    /* 2. 빈 Capability 집합으로 초기화하고, 필요한 경우에만 CAP_NET_BIND_SERVICE 유지 */
    cap_t caps = cap_init();
    if (!caps) {
        perror("cap_init");
        return -1;
    }

    if (keep_net_bind) {
        const cap_value_t allow[] = { CAP_NET_BIND_SERVICE };
        if (cap_set_flag(caps, CAP_PERMITTED, 1, allow, CAP_SET) != 0 ||
            cap_set_flag(caps, CAP_EFFECTIVE, 1, allow, CAP_SET) != 0) {
            perror("cap_set_flag");
            cap_free(caps);
            return -1;
        }
    }

    if (cap_set_proc(caps) != 0) {
        perror("cap_set_proc");
        cap_free(caps);
        return -1;
    }
    cap_free(caps);

    /* 3. 코어 덤프 및 비특권 /proc/pid/mem, ptrace 접근 차단 */
    if (prctl(PR_SET_DUMPABLE, 0L, 0L, 0L, 0L) != 0) {
        perror("PR_SET_DUMPABLE");
        return -1;
    }

    /* 4. SUID/SGID/파일 Capabilities에 의한 권한 상승을 영구 봉인 */
    if (prctl(PR_SET_NO_NEW_PRIVS, 1L, 0L, 0L, 0L) != 0) {
        perror("PR_SET_NO_NEW_PRIVS");
        return -1;
    }
    return 0;
}
```

<a id="user-namespace-and-pivot-root"></a>
### `1.8` Rootless `User Namespace` UID/GID 매핑 격리와 `mount` 네임스페이스 + `pivot_root`(`chroot` 탈출 방어) 구현

`Capabilities`를 비운 뒤에도 컨테이너 내부 프로세스가 호스트의 실제 `UID 0`이나 호스트 파일시스템 트리에 닿아 있다면 한 번의 파일 권한 오설정으로 호스트가 노출됩니다. 이를 막기 위해 Rootless **User Namespace(`CLONE_NEWUSER`)**와 **Mount Namespace(`CLONE_NEWNS`) + `pivot_root`**를 결합해 신원과 파일시스템 루트를 동시에 격리합니다.

**Rootless `User Namespace`와 `/proc/self/setgroups` `"deny"` 불변식**
* **신원 매핑 원리:** 비특권 호스트 사용자(예: `UID 1000`, `GID 1000`)가 `unshare(CLONE_NEWUSER | CLONE_NEWNS)`를 호출하면, 새로 열린 User Namespace 내부에서는 가상 `UID 0`과 네임스페이스 내 Capabilities를 행사해 `mount`·`pivot_root`를 수행할 수 있으면서도 **호스트 커널 관점에서는 여전히 `UID 1000` 비특권 프로세스**로 취급됩니다.
* **왜 `gid_map` 쓰기 전 `/proc/self/setgroups`에 `"deny"`를 먼저 써야 하는가 (CVE-2014-8989 방어):** 과거 리눅스에서는 비특권 사용자가 User Namespace 안에서 `gid_map`을 설정한 뒤 `setgroups(0, NULL)`를 호출해 보조 그룹(Supplementary Groups) 목록을 비울 수 있었습니다. 호스트 파일이 특정 그룹에게만 접근을 금지하는 음수 ACL(예: `rwx---r-x`, 소유 그룹은 접근 차단)로 보호된 경우, 보조 그룹을 비운 프로세스가 오히려 파일에 접근할 수 있는 권한 우회가 발생했습니다. 이를 막기 위해 Linux 3.19 이후 커널은 `CAP_SETGID` 없는 프로세스가 `/proc/self/gid_map`을 기록하기 전에 반드시 `/proc/self/setgroups`에 `"deny"`를 써서 해당 네임스페이스 내 `setgroups()` 호출을 영구 금지하도록 강제하며, 이를 누락하면 `gid_map` 쓰기가 `EPERM`으로 실패합니다.
* **트레이드오프와 주의점:** `User Namespace`는 내부적으로 가짜 `CAP_SYS_ADMIN`을 생성해 `overlayfs`나 `netfilter` 등 평소 비특권 사용자에게 닫혀 있던 커널 코드 경로를 열어줄 수 있습니다. 따라서 Rootless 환경에서는 반드시 다음 구획의 `seccomp-bpf`를 결합해 `mount` 외의 불필요한 커널 시스콜 진입로를 닫아야 합니다.

**왜 `chroot`는 보안 경계가 아니며 `pivot_root`가 필요한가**
* **`chroot` 탈출 경로:** `chroot("/new_root")`는 프로세스의 루트 디렉터리 포인터만 변경할 뿐, 프로세스가 이미 쥐고 있는 상위 디렉터리 파일 디스크립터(`dirfd`)나 현재 작업 디렉터리(`cwd`)를 닫지 않으며 마운트 테이블 자체를 분리하지도 않습니다. 공격자가 `open("/")`로 구 루트 FD를 유지한 채 `chroot` 안으로 들어간 뒤 `fchdir(old_root_fd); chdir("../../../../"); chroot(".");`를 호출하면 즉시 호스트 파일시스템 전체로 탈출합니다.
* **`pivot_root` + `MS_PRIVATE`의 구조적 방어:**
  1. `unshare(CLONE_NEWNS)` 후 `mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL)`로 마운트 전파 속성을 `MS_PRIVATE`로 바꿉니다. (`systemd` 기반 호스트는 기본이 `MS_SHARED`이므로, 이 단계를 빠뜨리면 컨테이너 내부 마운트/언마운트 이벤트가 호스트 마운트 테이블로 역전파되는 장애가 발생합니다.)
  2. `new_root`를 자기 자신에게 `MS_BIND | MS_REC`로 바인드 마운트해 독립 마운트 포인트로 승격시킵니다(`pivot_root`의 커널 요구 조건).
  3. `chdir(new_root)` 후 `pivot_root(".", ".")`를 호출하면, 커널 VFS가 네임스페이스 루트를 `new_root`로 교체하고 구 루트 마운트를 현재 디렉터리(`.`) 위에 겹쳐 놓습니다.
  4. 직후 `umount2(".", MNT_DETACH)`를 호출하면 맨 위에 겹쳐진 **구 루트 마운트 트리 전체가 분리(Detach)**되고, `chdir("/")`로 이동한 뒤에는 호스트 루트로 거슬러 올라갈 참조 자체가 네임스페이스에서 완전히 소멸합니다.

```c
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <sched.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/syscall.h>
#include <unistd.h>

static int write_proc_mapping(const char *path, const char *data) {
    int fd = open(path, O_WRONLY | O_CLOEXEC);
    if (fd < 0) {
        return -1;
    }
    size_t total = strlen(data);
    size_t off = 0;
    while (off < total) {
        ssize_t n = write(fd, data + off, total - off);
        if (n < 0) {
            if (errno == EINTR) {
                continue;
            }
            int saved = errno;
            close(fd);
            errno = saved;
            return -1;
        }
        off += (size_t)n;
    }
    return close(fd);
}

/* 비특권 프로세스가 User/Mount Namespace를 열고 pivot_root로 호스트 루트를 완전 분리 */
int enter_rootless_rootfs(const char *new_root) {
    uid_t uid = getuid();
    gid_t gid = getgid();

    if (unshare(CLONE_NEWUSER | CLONE_NEWNS) != 0) {
        perror("unshare");
        return -1;
    }

    /* Linux 3.19+: 비특권 gid_map 작성 전 setgroups 비활성화 필수 (CVE-2014-8989) */
    if (write_proc_mapping("/proc/self/setgroups", "deny") != 0 && errno != ENOENT) {
        perror("setgroups");
        return -1;
    }

    char map_buf[64];
    int n = snprintf(map_buf, sizeof(map_buf), "0 %u 1\n", (unsigned int)uid);
    if (n <= 0 || (size_t)n >= sizeof(map_buf) ||
        write_proc_mapping("/proc/self/uid_map", map_buf) != 0) {
        perror("uid_map");
        return -1;
    }

    n = snprintf(map_buf, sizeof(map_buf), "0 %u 1\n", (unsigned int)gid);
    if (n <= 0 || (size_t)n >= sizeof(map_buf) ||
        write_proc_mapping("/proc/self/gid_map", map_buf) != 0) {
        perror("gid_map");
        return -1;
    }

    /* 호스트 MS_SHARED 마운트 전파 차단 */
    if (mount(NULL, "/", NULL, MS_REC | MS_PRIVATE, NULL) != 0) {
        perror("mount MS_PRIVATE");
        return -1;
    }

    /* pivot_root는 new_root가 독립 마운트 포인트일 것을 요구 */
    if (mount(new_root, new_root, NULL, MS_BIND | MS_REC, NULL) != 0) {
        perror("mount bind new_root");
        return -1;
    }

    if (chdir(new_root) != 0) {
        perror("chdir new_root");
        return -1;
    }

    /* "." 위에 구 루트를 겹친 뒤 즉시 MNT_DETACH로 분리해 put_old 디렉터리 없이 탈출 차단 */
    if (pivot_root(".", ".") != 0) {
        perror("pivot_root");
        return -1;
    }

    if (umount2(".", MNT_DETACH) != 0) {
        perror("umount2 old_root");
        return -1;
    }

    if (chdir("/") != 0) {
        perror("chdir /");
        return -1;
    }

    return 0;
}
```

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **메모리 방어 3종 (`0.0`)** | Canary(스택 변조 탐지) · `NX`/`W^X`(실행/쓰기 배타) · ASLR/PIE(주소 무작위화) 중첩 | 경계 밖 읽기 Info Leak으로 `libc` 베이스 주소 역산 후 ROP 연쇄 실행, `fork()` 워커의 ASLR 공유 | 신뢰 불가 입력 파서는 메모리 안전 언어·샌드박스 격리, 미초기화 버퍼 노출 차단 및 `volatile` 강제 소거 |
| **공유 커널 컨테이너 한계 (`0.6`)** | OCI 컨테이너는 호스트 커널(`Ring 0`)을 공유하며 Namespace·`cgroup`만 씌운 프로세스 | `--privileged`/`CAP_SYS_ADMIN` 또는 `docker.sock` 마운트, 커널 시스콜 취약점으로 호스트 `root` 탈취 | 기본 컨테이너를 적대적 코드 샌드박스로 취급하지 않고 최소 권한·시스콜 축소·VM 경계 중첩 |
| **Capabilities · `NO_NEW_PRIVS` (`1.2`)** | `PR_CAPBSET_DROP`으로 Bounding Set 절단 + `cap_set_proc` + `PR_SET_NO_NEW_PRIVS` 봉인 | `CAP_SYS_ADMIN` 잔존으로 `mount`/`bpf` 우회, `PR_SET_NO_NEW_PRIVS` 누락 시 SUID Confused Deputy 위험 | 워커는 모든 Capability 제거(또는 `CAP_NET_BIND_SERVICE`만) 후 `PR_SET_DUMPABLE=0`과 `NO_NEW_PRIVS` 적용 |
| **UserNS · `pivot_root` (`1.8`)** | `CLONE_NEWUSER` 매핑(내부 0 ↔ 호스트 비특권 UID) + `CLONE_NEWNS` + `pivot_root(".", ".")` + `umount2` | `setgroups "deny"` 누락 시 `gid_map` `EPERM`, `MS_PRIVATE` 누락 시 마운트 역전파, `chroot` FD 잔존 탈출 | `setgroups "deny"` → `uid_map`/`gid_map` → `MS_PRIVATE` → `pivot_root` + `MNT_DETACH` 순서 준수 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `NX(W^X)`와 `ASLR`이 모두 켜진 서버에서도 왜 Info Leak 취약점 하나가 곧바로 RCE로 이어지나요?**
>   **A.** `NX`는 쉘코드 직접 실행만 막을 뿐 기존 `libc`/`.text` 가젯을 조합하는 ROP는 허용하며, `ASLR`은 그 가젯의 주소를 숨길 뿐이므로 포인터 단 하나만 외부에 유출되어도 모듈 베이스 주소를 역산해 ROP 체인을 완성할 수 있기 때문입니다.
> * **Q. 왜 `chroot`만으로는 샌드박스 파일시스템 탈출을 막지 못하고 `pivot_root`를 써야 하나요?**
>   **A.** `chroot`는 이미 열려 있는 상위 디렉터리 FD와 `cwd`, 호스트 마운트 트리를 제거하지 않아 `fchdir` + `chdir("..")`로 탈출할 수 있지만, `CLONE_NEWNS` 안에서 `pivot_root` 후 `umount2(..., MNT_DETACH)`를 호출하면 구 루트 마운트 자체가 네임스페이스에서 소멸하기 때문입니다.
> * **Q. Rootless `User Namespace`에서 `gid_map`을 쓰기 전에 `/proc/self/setgroups`에 `"deny"`를 기록하는 이유는 무엇인가요?**
>   **A.** 비특권 프로세스가 `setgroups(0, NULL)`로 보조 그룹을 비워 호스트 파일의 그룹 기반 접근 거부(음수 ACL)를 우회하던 취약점(CVE-2014-8989)을 막기 위해 커널이 `gid_map` 작성 전 `setgroups` 차단을 강제하기 때문입니다.
> * **Q. 비특권 프로세스가 `seccomp`나 `Landlock`을 적용하려면 왜 반드시 `PR_SET_NO_NEW_PRIVS`를 먼저 켜야 하나요?**
>   **A.** 필터가 걸린 부모가 SUID `root` 바이너리를 `execve`할 때 시스콜 동작을 변조해 권한 상승을 유도하는 Confused Deputy 공격을 막기 위해, 커널이 `execve` 시 일체의 추가 권한 획득을 봉인하도록 요구하기 때문입니다.

---

## 구획 2. `seccomp-bpf` · Landlock/LSM과 `gVisor` vs `Firecracker MicroVM` vs `Wasm/WASI` (`2.4 → 3.8`)

<a id="seccomp-bpf-syscall-allowlist"></a>
### `2.4` `seccomp-bpf` 아키텍처 검증(`AUDIT_ARCH_*`)과 시스콜 화이트리스트 BPF 필터 직접 구현

`Capabilities`를 전부 제거하고 `User Namespace`와 `pivot_root`로 루트를 격리했더라도, 프로세스가 여전히 `Ring 0` 커널에 `300`여 개의 시스템 콜을 호출할 수 있다면 호스트 커널 공격 표면은 넓게 열려 있습니다. **`seccomp-bpf`**(Secure Computing with classic BPF)는 스레드가 `syscall` 명령어로 커널에 진입할 때, 커널 시스콜 디스패처가 실제 핸들러를 호출하기 직전 불변 구조체 `struct seccomp_data`를 BPF 가상 머신으로 평가해 허용(`SECCOMP_RET_ALLOW`), 에러 반환(`SECCOMP_RET_ERRNO`), 프로세스 즉시 종료(`SECCOMP_RET_KILL_PROCESS`)를 결정하는 시스콜 방화벽입니다.

직접 `sock_filter`를 작성할 때 실무에서 가장 자주 발생하는 치명적 결함은 다음 세 가지입니다.

1. **`seccomp_data.arch` 아키텍처 검증 누락 (ABI 혼동 우회):**
   Linux `x86-64` 커널은 하위 호환을 위해 `64비트` 시스콜(`syscall`)뿐 아니라 `32비트` 에뮬레이션(`int 0x80`, `AUDIT_ARCH_I386`)과 `x32 ABI`(`__X32_SYSCALL_BIT = 0x40000000`) 진입점도 처리합니다. 문제는 아키텍처마다 시스콜 번호표가 완전히 다르다는 점입니다. 예컨대 `x86-64`에서 `1`은 `write`이지만 `i386`에서 `1`은 `exit`이고 `i386`의 `11`은 `execve`입니다. BPF 필터가 `nr`만 보고 `arch`를 검사하지 않으면, 공격자가 `32비트` 모드로 진입해 허용된 번호로 `execve`를 실행할 수 있습니다. 따라서 필터 첫머리에 반드시 `AUDIT_ARCH_X86_64`(또는 `AUDIT_ARCH_AARCH64`) 일치 여부를 검사하고 `x86-64`에서는 `nr >= 0x40000000U`인 x32 비트도 거부해야 합니다.
2. **Blacklist가 아닌 Allowlist + Default Deny:**
   커널 버전이 오를 때마다 새 시스콜(`io_uring_setup`, `openat2`, `clone3` 등)이 추가되므로 "위험한 시스콜 몇 개만 막는 Blacklist"는 새 커널에서 무력화됩니다. 적대적 코드 실행 샌드박스는 프로세스가 실제로 사용하는 최소 시스콜 집합(`read`, `write`, `close`, `fstat`, `mmap`, `brk`, `futex`, `exit_group` 등)만 화이트리스트로 허용하고 나머지는 `SECCOMP_RET_ERRNO | EPERM` 또는 `SECCOMP_RET_KILL_PROCESS`로 기본 차단해야 합니다.
3. **포인터 역참조 불가와 TOCTOU 경쟁 조건:**
   `seccomp-bpf`의 커널 검증기는 안전을 위해 `struct seccomp_data`의 스칼라 값(`nr`, `arch`, `instruction_pointer`, 레지스터 값 `args[0..5]`)만 읽도록 제한합니다. 즉, `openat(dirfd, pathname, flags)`의 **`pathname` 문자열 포인터를 따라가서 파일 경로를 검사할 수 없습니다.** 설령 유저 공간 포인터를 읽는다 해도 검사 직후 다른 스레드가 해당 메모리 버퍼를 덮어쓰는 **TOCTOU(Time-of-Check to Time-of-Use)** 경쟁 조건에 노출됩니다. 따라서 경로·파일 단위 접근 통제는 `seccomp-bpf`가 아니라 커널 VFS 내부 `inode`/`dentry`를 직접 검사하는 **Landlock / LSM(`3.1절`)**에 맡겨야 합니다.

```c
#include <errno.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/prctl.h>
#include <sys/syscall.h>

#if defined(__x86_64__)
#define EXPECTED_AUDIT_ARCH AUDIT_ARCH_X86_64
#elif defined(__aarch64__)
#define EXPECTED_AUDIT_ARCH AUDIT_ARCH_AARCH64
#else
#error "Unsupported architecture for seccomp-bpf example"
#endif

/* 아키텍처 검증 + x32 ABI 차단 + 최소 시스콜 화이트리스트 seccomp-bpf 필터 설치 */
int install_seccomp_allowlist(void) {
    struct sock_filter filter[] = {
        /* [0] 아키텍처 로드 (seccomp_data.arch) */
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, (uint32_t)offsetof(struct seccomp_data, arch)),
        /* [1] 기대 아키텍처와 일치하면 [3]으로 점프, 불일치 시 [2]에서 즉시 종료 */
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, EXPECTED_AUDIT_ARCH, 1, 0),
        /* [2] 32비트 호환 시스콜(int 0x80) 등 ABI 혼동 우회 시도 차단 */
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS),

        /* [3] 시스콜 번호 로드 (seccomp_data.nr) */
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, (uint32_t)offsetof(struct seccomp_data, nr)),
        /* [4] x32 ABI 비트(0x40000000 이상) 차단 */
        BPF_JUMP(BPF_JMP | BPF_JGE | BPF_K, 0x40000000U, 0, 1),
        /* [5] */
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS),

        /* [6..13] 최소 허용 화이트리스트: 일치 시 [15] ALLOW로 점프 */
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_read,       8, 0),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_write,      7, 0),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_close,      6, 0),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_fstat,      5, 0),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_mmap,       4, 0),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_brk,        3, 0),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_futex,      2, 0),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, __NR_exit_group, 1, 0),

        /* [14] Default Deny: 화이트리스트 외 시스콜은 EPERM 반환 (운영 정책에 따라 KILL 가능) */
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | (EPERM & SECCOMP_RET_DATA)),
        /* [15] 허용 */
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
    };

    struct sock_fprog prog = {
        .len = (unsigned short)(sizeof(filter) / sizeof(filter[0])),
        .filter = filter,
    };

    /* 비특권 프로세스 seccomp 적용의 필수 선행 조건 */
    if (prctl(PR_SET_NO_NEW_PRIVS, 1L, 0L, 0L, 0L) != 0) {
        perror("PR_SET_NO_NEW_PRIVS");
        return -1;
    }

    /* 참고: 멀티스레드 동기화(SECCOMP_FILTER_FLAG_TSYNC)가 필요하면 seccomp(2) 직접 호출 */
    if (prctl(PR_SET_SECCOMP, (unsigned long)SECCOMP_MODE_FILTER, &prog) != 0) {
        perror("PR_SET_SECCOMP");
        return -1;
    }
    return 0;
}
```

<a id="landlock-and-lsm-isolation"></a>
### `3.1` LSM 계층(AppArmor/SELinux)과 비특권 프로세스 자가 파일시스템 샌드박싱 `Landlock` 시스콜 구현

`seccomp-bpf`는 프로세스가 부를 수 있는 시스콜 *종류*를 줄여 주지만, 정상 동작을 위해 `openat`이나 `read`를 허용하는 순간 그 시스콜이 `/etc/passwd`, `~/.ssh/id_rsa`, `/proc/self/environ`을 여는 것까지 막지 못합니다. 전통적인 UNIX `rwx` 파일 권한(**DAC**, Discretionary Access Control) 역시 프로세스 소유자가 같은 사용자라면 다른 디렉터리의 비밀 파일 접근을 차단하지 못합니다.

이를 해결하기 위해 리눅스 커널은 DAC 검사 이후 VFS `inode` · 경로 해석 시점에 추가 정책을 집행하는 **LSM(Linux Security Modules)** 훅 계층을 제공합니다.

| 접근 제어 계층 | 대표 구현 | 정책 주체와 시점 | 실무 적용 한계 및 강점 |
| :--- | :--- | :--- | :--- |
| **전역 시스템 MAC** | **SELinux** (라벨/타입), **AppArmor** (경로) | 호스트 관리자(`root`)가 부팅/배포 시 전역 정책 적재 | 컨테이너 엔진·호스트 데몬 보호에 강력하나 애플리케이션이 런타임 동적으로 작업 디렉터리만 좁히기 어려움 |
| **자가 샌드박싱 LSM** | **Landlock** (Linux 5.13+, Stackable LSM) | **비특권 프로세스 스스로** 초기화 완료 후 자기 자신과 후손을 제한 | `CAP_SYS_ADMIN` 없이 애플리케이션 코드 내부에서 작업 디렉터리(`workdir`) 단위로 권한 절단 가능, TOCTOU 없음 |

**Landlock 자가 샌드박싱 3단계와 ABI 호환 설계**
1. **커널 ABI 버전 조회 및 Ruleset 생성 (`landlock_create_ruleset`):** `flags = 1U`(`LANDLOCK_CREATE_RULESET_VERSION`)로 커널이 지원하는 Landlock ABI 버전을 먼저 조회해 상위 버전 플래그(`LANDLOCK_ACCESS_FS_REFER` v2, `LANDLOCK_ACCESS_FS_TRUNCATE` v3)를 마스킹하면 구버전 커널에서도 `EINVAL` 없이 안전하게 동작합니다. `handled_access_fs` 필드에 **"이번 규칙 집합으로 통제(기본 거부)할 파일 연산 비트"**를 모두 명시해야 하며, 여기에 빠진 연산은 Landlock이 제한하지 않고 통과시킵니다.
2. **경로 규칙 바인딩 (`landlock_add_rule`):** 허용할 디렉터리나 파일을 `open(path, O_PATH | O_CLOEXEC)`로 열어 `parent_fd`로 전달하면(`LANDLOCK_RULE_PATH_BENEATH`), 커널이 문자열 경로가 아니라 VFS `path`/`inode` 참조에 직접 허용 마스크(`allowed_access`)를 연결합니다. 따라서 심볼릭 링크나 `rename` 기반 TOCTOU 레이스로 규칙을 우회할 수 없습니다.
3. **영구 중첩 적용 (`PR_SET_NO_NEW_PRIVS` + `landlock_restrict_self`):** `PR_SET_NO_NEW_PRIVS` 설정 후 `landlock_restrict_self`를 호출하면 현재 스레드와 이후 `fork`/`execve`로 생성되는 모든 자식에게 규칙이 비가역적으로 **중첩(Stacking)**됩니다. 이미 더 엄격한 규칙이 걸려 있으면 이후 규칙은 교집합으로만 좁힐 수 있고 절대 넓힐 수 없습니다.

```c
#include <errno.h>
#include <fcntl.h>
#include <linux/landlock.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <unistd.h>

#ifndef O_PATH
#define O_PATH 010000000
#endif

static int landlock_create_ruleset_raw(const struct landlock_ruleset_attr *attr,
                                       size_t size, uint32_t flags) {
    return (int)syscall(__NR_landlock_create_ruleset, attr, size, flags);
}

static int landlock_add_rule_raw(int ruleset_fd, enum landlock_rule_type type,
                                 const void *attr, uint32_t flags) {
    return (int)syscall(__NR_landlock_add_rule, ruleset_fd, type, attr, flags);
}

static int landlock_restrict_self_raw(int ruleset_fd, uint32_t flags) {
    return (int)syscall(__NR_landlock_restrict_self, ruleset_fd, flags);
}

static int allow_path_beneath(int ruleset_fd, const char *path, uint64_t access_mask) {
    int fd = open(path, O_PATH | O_CLOEXEC);
    if (fd < 0) {
        return -1;
    }
    struct landlock_path_beneath_attr attr = {
        .allowed_access = access_mask,
        .parent_fd = fd,
    };
    int rc = landlock_add_rule_raw(ruleset_fd, LANDLOCK_RULE_PATH_BENEATH, &attr, 0);
    int saved = errno;
    close(fd);
    errno = saved;
    return rc;
}

/* 비특권 워커가 /usr(읽기+실행)과 workdir(읽기+쓰기) 외 모든 파일시스템 접근을 자가 차단 */
int enforce_landlock_fs(const char *workdir) {
    /* flags = 1U (LANDLOCK_CREATE_RULESET_VERSION): 지원 ABI 버전 질의 */
    long abi = landlock_create_ruleset_raw(NULL, 0, 1U);
    if (abi < 0) {
        perror("landlock abi");
        return -1;
    }

    struct landlock_ruleset_attr ruleset_attr = {
        .handled_access_fs =
            LANDLOCK_ACCESS_FS_EXECUTE |
            LANDLOCK_ACCESS_FS_WRITE_FILE |
            LANDLOCK_ACCESS_FS_READ_FILE |
            LANDLOCK_ACCESS_FS_READ_DIR |
            LANDLOCK_ACCESS_FS_REMOVE_DIR |
            LANDLOCK_ACCESS_FS_REMOVE_FILE |
            LANDLOCK_ACCESS_FS_MAKE_CHAR |
            LANDLOCK_ACCESS_FS_MAKE_DIR |
            LANDLOCK_ACCESS_FS_MAKE_REG |
            LANDLOCK_ACCESS_FS_MAKE_SOCK |
            LANDLOCK_ACCESS_FS_MAKE_FIFO |
            LANDLOCK_ACCESS_FS_MAKE_BLOCK |
            LANDLOCK_ACCESS_FS_MAKE_SYM |
            LANDLOCK_ACCESS_FS_REFER |
            LANDLOCK_ACCESS_FS_TRUNCATE,
        .handled_access_net = 0,
    };

    /* 커널 ABI 버전에 따라 미지원 비트 마스킹 (호환성 확보) */
    if (abi < 2) {
        ruleset_attr.handled_access_fs &= ~LANDLOCK_ACCESS_FS_REFER;
    }
    if (abi < 3) {
        ruleset_attr.handled_access_fs &= ~LANDLOCK_ACCESS_FS_TRUNCATE;
    }

    int ruleset_fd = landlock_create_ruleset_raw(&ruleset_attr, sizeof(ruleset_attr), 0);
    if (ruleset_fd < 0) {
        perror("landlock_create_ruleset");
        return -1;
    }

    const uint64_t ro_exec =
        LANDLOCK_ACCESS_FS_READ_FILE | LANDLOCK_ACCESS_FS_READ_DIR | LANDLOCK_ACCESS_FS_EXECUTE;
    const uint64_t rw_work =
        LANDLOCK_ACCESS_FS_READ_FILE | LANDLOCK_ACCESS_FS_READ_DIR |
        LANDLOCK_ACCESS_FS_WRITE_FILE | LANDLOCK_ACCESS_FS_MAKE_REG |
        LANDLOCK_ACCESS_FS_REMOVE_FILE |
        (ruleset_attr.handled_access_fs & LANDLOCK_ACCESS_FS_TRUNCATE);

    if (allow_path_beneath(ruleset_fd, "/usr", ro_exec) != 0 ||
        allow_path_beneath(ruleset_fd, workdir, rw_work) != 0) {
        perror("landlock_add_rule");
        close(ruleset_fd);
        return -1;
    }

    if (prctl(PR_SET_NO_NEW_PRIVS, 1L, 0L, 0L, 0L) != 0) {
        perror("PR_SET_NO_NEW_PRIVS");
        close(ruleset_fd);
        return -1;
    }

    if (landlock_restrict_self_raw(ruleset_fd, 0) != 0) {
        perror("landlock_restrict_self");
        close(ruleset_fd);
        return -1;
    }

    close(ruleset_fd);
    return 0;
}
```

<a id="gvisor-firecracker-wasm-sandbox-tradeoffs"></a>
### `3.8` 적대적 멀티테넌트 격리 트레이드오프(`gVisor` vs `Firecracker MicroVM`/KVM vs `Wasm/WASI`) 및 사이드채널 · 네트워크 Egress 통제

`User Namespace` + `pivot_root` + `seccomp-bpf` + `Landlock`을 모두 쌓아도, 남아 있는 `read`/`write`/`mmap`/`futex`와 네트워크 소켓 경로는 여전히 **호스트 리눅스 커널 코드**를 직접 탑니다. 외부 사용자가 제출한 임의 바이너리나 AI가 생성한 스크립트를 실행하는 **적대적 멀티테넌트 샌드박스**를 설계할 때는, 커널 공격 표면과 콜드 스타트·밀도·성능 사이의 트레이드오프를 기준으로 격리 런타임을 선택해야 합니다.

| 격리 아키텍처 | 핵심 격리 경계 | 콜드 스타트 · 메모리 오버헤드 | 시스콜 · 연산 성능 특성 | 적합한 실무 워크로드 |
| :--- | :--- | :--- | :--- | :--- |
| **강화 OCI 컨테이너** (`UserNS`+`seccomp`+`Landlock`) | 호스트 커널 공유 (시스콜 필터 + LSM) | `~10–50 ms` · 수 MB | 네이티브 성능 (커널 트랩 외 추가 비용 없음) | 신뢰할 수 있는 자사 마이크로서비스, 내부 CI 1차 격리 |
| **`gVisor` (`runsc`)** | **Go 기반 유저 공간 커널(`Sentry`)**이 시스콜 대부분을 가로채 에뮬레이션 (`systrap`/`KVM`), 파일 I/O는 별도 `Gofer` 프로세스로 분리 | `~50–150 ms` · 샌드박스당 `~15–30 MB` | CPU 바운드는 네이티브에 근접하나, `stat`/`open`/소켓 등 시스콜·메타데이터 집약 I/O에서 지연 증가 | 기존 Linux ELF/컨테이너 이미지를 그대로 격리하는 멀티테넌트 FaaS (Cloud Run, GKE Sandbox) |
| **`Firecracker MicroVM` (KVM)** | **하드웨어 가상화(VT-x/AMD-V)** + 게스트 전용 경량 Linux 커널 + Rust 기반 최소 VMM(`virtio` 장치만 유지, 레거시 BIOS/PCI 제거) | `~125 ms` (스냅샷 복원 시 수 ms) · VM당 `~5 MB` VMM + 게스트 커널 | CPU·메모리 네이티브에 근접, `virtio-net`/`virtio-block` 가상화 I/O 소폭 오버헤드 | 비신뢰 임의 코드·임의 언어 런타임 격리 표준 (AWS Lambda·Fargate, 코드 저지, AI 샌드박스) |
| **`Wasm / WASI`** | **소프트웨어 Fault Isolation**(선형 메모리 경계 검사 + CFI) + **Capability 기반 WASI 핸들**(명시적으로 주입한 함수·디렉터리 외 접근 불가) | `~0.1–2 ms` · 인스턴스당 수백 KB | CPU 연산은 네이티브 대비 약 10~30% 오버헤드, 호스트 호출은 경계 검증 비용만 발생 | 초고밀도 CDN 엣지 함수, 프록시/DB 플러그인(Envoy Proxy-Wasm), 단기 스크립트 샌드박스 |

**하드웨어 사이드채널과 네트워크 Egress 통제**
* **CPU 투기적 실행 · SMT 사이드채널 방어:** 소프트웨어 샌드박스가 뚫리지 않더라도 같은 물리 CPU 코어의 하이퍼스레딩(SMT) 형제 스레드에서 적대적 코드와 암호 연산 프로세스가 동시 실행되면 L1 캐시·분기 예측기 경합(Spectre/Meltdown/Retbleed)으로 비밀 키 비트가 추론될 수 있습니다. 멀티테넌트 고위험 노드에서는 Linux `Core Scheduling`(`PR_SET_CORE_SCHED`)으로 동일 신뢰 그룹만 같은 물리 코어에 스케줄링하거나 SMT 비활성화(`nosmt`)·KPTI를 적용하며, `Wasm` 런타임은 선형 메모리 경계 외에 **Guard Page(`4GB` 예약) + 인덱스 비트 마스킹**으로 투기적 경계 밖 읽기를 무력화합니다.
* **네트워크 Egress 통제(SSRF 및 내부망 침투 차단):** 적대적 코드가 샌드박스 탈출에 실패해도 호스트의 VPC 네트워크에 직접 아웃바운드 연결을 열 수 있다면 클라우드 메타데이터 엔드포인트(`169.254.169.254`)에서 IAM 자격 증명을 탈취하거나 내부 DB/Redis를 스캔할 수 있습니다. 따라서 샌드박스 내부에는 `CLONE_NEWNET`으로 루프백만 남기거나 네트워크 인터페이스를 제거하고, 외부 통신이 필요할 때는 `Unix Domain Socket` 또는 `vsock`을 거쳐 호스트의 **Egress 제어 프록시**(도메인 화이트리스트 + DNS 해석 후 사설·링크로컬 대역 `169.254.0.0/16`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` 차단)를 반드시 통과하도록 강제해야 합니다. (애플리케이션 계층의 URL 파서 불일치 및 DNS Rebinding 방어 상세는 [`practice/ts/07-security-owasp-and-web-defense.md`](../../practice/ts/07-security-owasp-and-web-defense.md)를 참고하십시오.)

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`seccomp-bpf` (`2.4`)** | `Ring 0` 진입 직전 `seccomp_data`를 cBPF로 평가해 시스콜 허용·차단 | `arch` 검사 누락 시 32비트 `int 0x80` / x32 ABI 번호 혼동 우회, `openat` 포인터 TOCTOU | 필터 첫 줄에 `AUDIT_ARCH_*` 검증 + x32 차단 + 최소 Allowlist 적용, 경로 검사는 Landlock 위임 |
| **`Landlock` / LSM (`3.1`)** | VFS `inode`/경로 해석 시점에 MAC 훅 집행, `Landlock`은 비특권 자가 적용·상속 | `handled_access_fs`에 누락된 연산 비트가 제한 없이 통과, 신버전 플래그 구커널 `EINVAL` | `LANDLOCK_CREATE_RULESET_VERSION` 질의 후 미지원 비트 마스킹 + `NO_NEW_PRIVS` 선행 + 중첩 적용 |
| **`gVisor` vs `Firecracker` (`3.8`)** | `gVisor`는 유저 공간 Go 커널 에뮬레이션, `Firecracker`는 KVM + 게스트 커널 + 최소 Rust VMM | 파일·시스콜 폭증 워크로드에서 `gVisor` 지연 급증, VM 스냅샷 미적용 시 콜드 스타트 병목 | 기존 컨테이너 이미지 유지 시 `gVisor`, 비신뢰 임의 코드와 강한 격리는 `Firecracker` 스냅샷 풀 사용 |
| **`Wasm` · 사이드채널 · Egress (`3.8`)** | 선형 메모리 경계 + Capability WASI, SMT 격리 및 무네트워크/`vsock` 프록시 | 같은 물리 코어 SMT 공유 시 Spectre 정보 누설, 샌드박스 내부에서 `169.254.169.254` SSRF 탈취 | `Core Scheduling`/`nosmt`, `CLONE_NEWNET` 차단 후 `UDS`/`vsock` + 사설 대역 차단 Egress 프록시 경유 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `seccomp-bpf` 필터에서 시스콜 번호만 화이트리스트로 검사하면 왜 우회될 수 있나요?**
>   **A.** `x86-64` 커널은 32비트 `int 0x80`과 x32 ABI 시스콜 번호표를 별도로 해석하므로 `seccomp_data.arch`가 기대 아키텍처(`AUDIT_ARCH_X86_64`)인지 먼저 검증하지 않으면 32비트 시스콜 번호로 `execve` 등을 우회 호출할 수 있기 때문입니다.
> * **Q. `seccomp-bpf`로 특정 파일 경로(`/etc/shadow`)에 대한 `openat`만 막을 수 없는 이유와 대안은 무엇인가요?**
>   **A.** cBPF는 `seccomp_data`의 레지스터 스칼라 값만 읽고 유저 포인터가 가리키는 경로 문자열을 역참조할 수 없으며 TOCTOU 경쟁 조건에 노출되므로, 커널 VFS `inode` 참조에 직접 허용 규칙을 거는 비특권 LSM인 `Landlock`을 함께 적용해야 합니다.
> * **Q. 왜 `Firecracker MicroVM`은 기존 QEMU VM보다 훨씬 빠르고 가벼운데도 컨테이너보다 안전한가요?**
>   **A.** 레거시 BIOS·PCI·USB 에뮬레이션을 걷어낸 최소 `Rust` VMM과 `virtio` 장치만 남겨 `~125 ms` 부팅·수 MB 오버헤드를 달성하면서도, 게스트 전용 커널과 KVM 하드웨어 가상화 경계를 유지해 호스트 커널 공유 탈옥을 막기 때문입니다.
> * **Q. 샌드박스 내부 프로세스가 탈옥하지 않고도 클라우드 환경에서 치명적 사고를 일으킬 수 있는 대표 경로는 무엇인가요?**
>   **A.** 네트워크 격리(`CLONE_NEWNET` 및 Egress 프록시)가 없으면 샌드박스 내부 코드가 `169.254.169.254` 클라우드 메타데이터 서버로 SSRF 요청을 보내 호스트 인스턴스의 IAM 역할 자격 증명을 그대로 탈취할 수 있습니다.

---

# Part 2. AEAD 대칭 암호와 KMS 봉투 암호화 · 결정론적 메모리 소거

## 구획 3. 대칭 암호 모드와 `AES-256-GCM` AEAD 불변식 (`4.4 → 5.4`)

<a id="block-cipher-modes-to-aead"></a>
### `4.4` [Bridge 1] ECB 패턴 노출 · CBC Padding Oracle 취약점과 기밀성+무결성 결합 AEAD로의 수렴

선행 문서인 [nodejs-nestjs.md](../../web/nodejs-nestjs.md) `§5.2`에서는 비밀번호 저장을 위한 단방향 키 파생 함수(`scrypt` 등 KDF)와 솔트, 상수 시간 비교를 다루었습니다. 이제부터는 복호화가 필요한 민감 데이터를 보호하는 양방향 대칭 암호(`AEAD`), 암호화 키 자체의 수명을 통제하는 KMS 봉투 암호화(구획 4), 그리고 결정론적 메모리 소거 패턴을 차례로 해부합니다.

데이터베이스에 주민등록번호나 외부 API 토큰을 저장할 때 단순히 `'AES로 암호화했다'`고만 설계하면 두 가지 치명적 취약점에 노출됩니다. 블록 암호인 AES는 한 번에 고정 크기(`16B = 128bit`) 블록 하나만 변환할 수 있으므로 긴 데이터를 쪼개어 연결하는 **운용 모드(Block Cipher Mode)**가 필요합니다. 잘못된 모드를 선택하면 암호문에서 평문 패턴이 그대로 읽히거나, 공격자가 암호문 비트를 조작해 서버의 에러 응답 차이만으로 비밀키 없이 평문을 역산해 냅니다.

| 운용 모드 | 동작 원리 | 무결성(변조 탐지) 보장 | 핵심 보안 한계 및 실무 판정 |
| :--- | :--- | :---: | :--- |
| **`AES-ECB`** | 각 `16B` 평문 블록을 동일한 키로 독립 암호화 | **없음** | **사용 금지:** 동일한 평문 블록은 언제나 동일한 암호문 블록을 출력하므로 데이터 반복 패턴과 구조가 그대로 노출됩니다. |
| **`AES-CBC`** | 이전 암호문 블록을 현재 평문 블록에 `XOR`한 뒤 암호화 (첫 블록은 `16B` IV 사용) | **없음** *(별도 HMAC 결합 필수)* | `16B` 배수를 맞추기 위한 가변 패딩 검증 과정에서 에러 분기가 노출될 경우 비밀키 없이 평문이 복원되는 **Padding Oracle 공격**에 취약합니다. |
| **`AES-GCM`** *(실무 표준)* | 카운터(`CTR`) 기반 스트림 암호화 + 갈루아 체(`GHASH`) 인증 태그 결합 | **내장 (`AEAD`)** | 하드웨어 가속(`AES-NI`) 지원으로 높은 처리량으로 동작합니다. 단, **동일 키에서 `12B` Nonce가 단 한 번이라도 재사용되면 기밀성과 무결성이 동시에 붕괴**합니다. |
| **`ChaCha20-Poly1305`** | ARX 연산 기반 스트림 암호 + `Poly1305` MAC 결합 | **내장 (`AEAD`)** | 전용 하드웨어 가속이 없는 저전력 모바일·임베디드 CPU에서도 상수 시간 고성능을 보장합니다(`XChaCha20` 변형은 `24B` 확장 Nonce 지원). |

**왜 현대 표준은 단독 암호화가 아닌 `AEAD`(Authenticated Encryption with Associated Data)인가:**
암호화는 **기밀성(남이 읽지 못함)**만 제공할 뿐 **무결성(남이 몰래 고치지 못함)**을 보장하지 않습니다. 무결성 검증이 없는 `AES-CBC` 암호문을 공격자가 조금 변조해 서버로 계속 전송하면서 `'패딩 형식 오류(500)'`가 나는지 `'비즈니스 파싱 오류(400)'`가 나는지만 관찰하면, 수학적 역산을 통해 비밀키를 전혀 모른 채 전체 평문을 바이트 단위로 복원할 수 있습니다(**Padding Oracle Attack**).
**`AEAD`(`AES-256-GCM`)**는 암호화 과정에서 `16B`(`128bit`) 크기의 **인증 태그(`AuthTag`)**를 함께 산출하고, 복호화 시 **평문을 출력하기 전에 인증 태그부터 상수 시간으로 검증**하여 단 `1bit`라도 변조되었다면 패딩이나 평문 파싱 단계로 진입하기 전에 즉시 복호화를 거부합니다. 이때 복호화 측이 짧은 위조 태그(예: `4B`)를 허용하지 않도록 태그 길이를 `16B`로 고정해 태그 절단(Truncation) 공격을 함께 차단해야 합니다.

**`AAD`(Additional Authenticated Data — 추가 인증 데이터)를 통한 문맥 위조 방어:**
공격자가 자신의 계좌(`tenant_id = "t-99"`, `user_id = 99`)에 저장된 암호화된 카드 번호 행을 복사해 타인이나 다른 테넌트의 행(`tenant_id = "t-1"`, `user_id = 1`)에 덮어쓰기(Cut-and-Paste)했다고 가정합니다. 같은 서버 키로 암호화된 정상 암호문이므로 단순 `AES-GCM` 복호화는 에러 없이 통과됩니다. 이를 막기 위해 암호화할 때 평문에는 넣지 않지만 인증 태그 계산에만 포함시키는 공개 문맥 정보인 **`AAD`(예: `tenant_id`, 테이블명, 레코드 식별자)**를 바인딩합니다. 복호화 시 동일한 `AAD`를 제시하지 못하면 상수 시간 태그 검증이 실패하여 레코드 바꿔치기와 교차 테넌트 이식 공격이 차단됩니다.

**`AES-GCM`의 치명적 실패 조건 — Nonce(`IV`) 재사용 금지와 생일 역설:**
1. `AES-GCM`의 표준 Nonce 크기는 **`12B`(`96bit`)**입니다(`12B`가 아닌 길이를 넣으면 내부적으로 추가 GHASH 해싱 비용이 발생합니다).
2. `GCM` 내부의 암호화는 키와 Nonce로 의사 난수 키스트림(`Keystream`)을 만들어 평문과 `XOR`하는 방식입니다. 만약 **같은 비밀키(`K`) 아래에서 동일한 Nonce(`N`)로 서로 다른 두 평문 `P1`, `P2`를 암호화**하면, 두 암호문 `C1 = P1 XOR Keystream`과 `C2 = P2 XOR Keystream`을 단순히 `XOR`하는 것만으로 키스트림이 상쇄되어 `P1 XOR P2`가 노출됩니다. 더 심각하게는 두 인증 태그의 차이를 이용해 내부 GHASH 인증 해시키(`H`)까지 대수적으로 복원할 수 있어, 이후 공격자가 임의의 가짜 암호문과 유효한 인증 태그를 마음대로 위조할 수 있게 됩니다.
3. 무작위 난수로 `96bit` Nonce를 생성할 경우 생일 역설(Birthday Bound)에 의해 단일 키당 암호화 횟수가 약 **`2^32`회(약 42억 건)**에 근접하면 Nonce 충돌 확률이 무시할 수 없는 수준으로 커집니다. 따라서 대량 레코드 암호화 시에는 `6.0~6.8`절의 데이터별 파생 키(`DEK`) 분리, 단조 증가 카운터 기반 Nonce 할당, 또는 주기적 키 회전을 결합해야 합니다.

**확률적 암호화와 블라인드 인덱스(Blind Index) 이중 컬럼 설계:**
`AES-GCM`을 비롯한 표준 AEAD는 매번 유일한 Nonce를 사용하므로 동일한 평문(`"010-1234-5678"`)을 암호화할 때마다 매번 전혀 다른 암호문이 나옵니다(**확률적 암호화**). 이는 빈도 분석 공격을 막아주지만, 반대로 DB에서 암호화된 컬럼에 일반 B+Tree 인덱스를 걸어 **`WHERE phone_enc = ?` 동등 검색을 수행하는 것이 불가능**해집니다. 실무에서 암호화 컬럼의 동등 조회가 필요할 때는 암호문 옆에 별도의 비밀 페퍼(Pepper) 키를 사용한 **`HMAC-SHA256` 결정론적 블라인드 인덱스(Blind Index) 컬럼**을 나란히 두어 인덱싱하고, 실제 원본 복원은 `AES-GCM` 컬럼에서 수행하는 이중 컬럼 구조를 택합니다(단, 블라인드 인덱스는 동일 값 여부가 드러나므로 성별처럼 카디널리티가 낮은 컬럼에는 적용하지 않습니다).

<a id="aes-256-gcm-nonce-and-aad-binding"></a>
### `5.4` `AES-256-GCM` Nonce 재사용 참사 방지(Affine 일회성 논스 래퍼), AAD(`tenant_id`) 문맥 바인딩, 키 회전 버전 헤더 구현

동적 타입 언어나 `Buffer`·슬라이스 기반 API에서는 개발자 실수로 동일한 `nonce` 변수를 `seal()` 함수에 두 번 넘기더라도 런타임까지 오류가 드러나지 않습니다. Rust에서는 **`Copy`와 `Clone`을 구현하지 않은 Affine 일회성 래퍼 타입 `OneTimeNonce`**를 정의하고 `KeyRing::seal`이 `nonce`를 값으로 소유권 이전(Move)받아 소비하도록 강제하면, 동일 논스를 두 번 사용하려는 코드 자체가 컴파일 단계에서 `use of moved value` 오류로 거부됩니다.

아래 코드는 외부 크레이트 없이 Rust 표준 라이브러리(`std`)만으로 자급자족하게 구현한 AEAD 상태 모델입니다. 실무 프로덕션에서는 암·복호화 기본 연산을 하드웨어 가속(`AES-NI`)이 적용된 `aes-gcm`이나 `ring` 크레이트로 대체하되, **일회성 Nonce 소비 시맨틱, 길이 접두사 기반 모호성 없는 `AAD`(`tenant_id`) 프레이밍, 키 회전을 지원하는 버전 헤더(`[버전(1B) || 키ID(4B) || Nonce(12B) || AuthTag(16B) || Ciphertext]`), 그리고 평문 복원 전 상수 시간 `16B` 태그 검증 불변식**을 동일한 아키텍처로 유지합니다.

```rust
use std::collections::BTreeMap;
use std::hint::black_box;

pub const KEY_LEN: usize = 32;
pub const NONCE_LEN: usize = 12;
pub const TAG_LEN: usize = 16;
pub const ENVELOPE_VERSION_V1: u8 = 1;

#[derive(Debug, PartialEq, Eq)]
pub enum CryptoError {
    NonceExhausted,
    UnknownKeyVersion(u32),
    UnsupportedEnvelopeVersion(u8),
    MalformedEnvelope,
    AuthenticationFailed,
}

/// Affine 일회성 논스 래퍼: `Copy`·`Clone`을 구현하지 않아 이동(Move) 후 재사용이 컴파일 타임에 차단됩니다.
pub struct OneTimeNonce([u8; NONCE_LEN]);

impl OneTimeNonce {
    pub fn as_bytes(&self) -> &[u8; NONCE_LEN] {
        &self.0
    }
}

/// 인스턴스 접두사(4B) + 단조 증가 카운터(8B)로 96-bit Nonce 충돌(생일 역설)을 원천 차단합니다.
pub struct NonceAllocator {
    instance_prefix: [u8; 4],
    counter: u64,
}

impl NonceAllocator {
    pub fn new(instance_prefix: [u8; 4]) -> Self {
        Self {
            instance_prefix,
            counter: 0,
        }
    }

    pub fn next_nonce(&mut self) -> Result<OneTimeNonce, CryptoError> {
        let current = self.counter;
        self.counter = self
            .counter
            .checked_add(1)
            .ok_or(CryptoError::NonceExhausted)?;

        let mut raw = [0u8; NONCE_LEN];
        raw[..4].copy_from_slice(&self.instance_prefix);
        raw[4..].copy_from_slice(&current.to_be_bytes());
        Ok(OneTimeNonce(raw))
    }
}

/// AAD(Additional Authenticated Data): 평문에는 없지만 인증 태그 계산에 포함되는 소유권·테넌트 문맥입니다.
pub struct AadContext<'a> {
    pub tenant_id: &'a str,
    pub resource: &'a str,
    pub record_id: &'a str,
}

impl<'a> AadContext<'a> {
    /// 길이 접두사 프레이밍으로 필드 경계 모호성(("ab","c") vs ("a","bc"))을 제거합니다.
    pub fn encode(&self) -> Vec<u8> {
        let fields = [
            self.tenant_id.as_bytes(),
            self.resource.as_bytes(),
            self.record_id.as_bytes(),
        ];
        let total = fields.iter().map(|f| 4 + f.len()).sum();
        let mut out = Vec::with_capacity(total);
        for field in fields {
            out.extend_from_slice(&(field.len() as u32).to_be_bytes());
            out.extend_from_slice(field);
        }
        out
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct EnvelopeHeader {
    pub version: u8,
    pub key_id: u32,
    pub nonce: [u8; NONCE_LEN],
    pub tag: [u8; TAG_LEN],
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SealedEnvelope {
    pub header: EnvelopeHeader,
    pub ciphertext: Vec<u8>,
}

impl SealedEnvelope {
    const HEADER_LEN: usize = 1 + 4 + NONCE_LEN + TAG_LEN;

    /// 저장·전송 포맷: [버전(1B) || 키ID(4B BE) || Nonce(12B) || AuthTag(16B) || Ciphertext]
    pub fn to_bytes(&self) -> Vec<u8> {
        let mut out = Vec::with_capacity(Self::HEADER_LEN + self.ciphertext.len());
        out.push(self.header.version);
        out.extend_from_slice(&self.header.key_id.to_be_bytes());
        out.extend_from_slice(&self.header.nonce);
        out.extend_from_slice(&self.header.tag);
        out.extend_from_slice(&self.ciphertext);
        out
    }

    pub fn from_bytes(raw: &[u8]) -> Result<Self, CryptoError> {
        if raw.len() < Self::HEADER_LEN {
            return Err(CryptoError::MalformedEnvelope);
        }
        let version = raw[0];
        if version != ENVELOPE_VERSION_V1 {
            return Err(CryptoError::UnsupportedEnvelopeVersion(version));
        }
        let key_id = u32::from_be_bytes([raw[1], raw[2], raw[3], raw[4]]);
        let mut nonce = [0u8; NONCE_LEN];
        nonce.copy_from_slice(&raw[5..17]);
        let mut tag = [0u8; TAG_LEN];
        tag.copy_from_slice(&raw[17..33]);
        let ciphertext = raw[33..].to_vec();

        Ok(Self {
            header: EnvelopeHeader {
                version,
                key_id,
                nonce,
                tag,
            },
            ciphertext,
        })
    }
}

/// 키 회전(Key Rotation) 지원 키 링: 신규 암호화는 활성 키로, 복호화는 헤더의 `key_id`로 수행합니다.
pub struct KeyRing {
    active_key_id: u32,
    keys: BTreeMap<u32, [u8; KEY_LEN]>,
}

impl KeyRing {
    pub fn new(active_key_id: u32, key: [u8; KEY_LEN]) -> Self {
        let mut keys = BTreeMap::new();
        keys.insert(active_key_id, key);
        Self { active_key_id, keys }
    }

    pub fn rotate_to(&mut self, new_key_id: u32, new_key: [u8; KEY_LEN]) {
        self.keys.insert(new_key_id, new_key);
        self.active_key_id = new_key_id;
    }

    /// `nonce`를 값(move)으로 소비해 동일 논스가 두 번째 `seal` 호출로 전달되는 것을 차단합니다.
    pub fn seal(
        &self,
        nonce: OneTimeNonce,
        plaintext: &[u8],
        aad: &AadContext<'_>,
    ) -> Result<SealedEnvelope, CryptoError> {
        let key = self
            .keys
            .get(&self.active_key_id)
            .ok_or(CryptoError::UnknownKeyVersion(self.active_key_id))?;

        let nonce_bytes = *nonce.as_bytes();
        // 표준 라이브러리 단독 자급자족 AEAD 상태 모델 (실무에서는 `aes-gcm` / `ring`의 AES-NI + GHASH 사용)
        let ciphertext = xor_keystream(key, &nonce_bytes, plaintext);
        let aad_bytes = aad.encode();
        let tag = compute_tag(
            key,
            ENVELOPE_VERSION_V1,
            self.active_key_id,
            &nonce_bytes,
            &aad_bytes,
            &ciphertext,
        );

        Ok(SealedEnvelope {
            header: EnvelopeHeader {
                version: ENVELOPE_VERSION_V1,
                key_id: self.active_key_id,
                nonce: nonce_bytes,
                tag,
            },
            ciphertext,
        })
    }

    pub fn open(
        &self,
        envelope: &SealedEnvelope,
        aad: &AadContext<'_>,
    ) -> Result<Vec<u8>, CryptoError> {
        if envelope.header.version != ENVELOPE_VERSION_V1 {
            return Err(CryptoError::UnsupportedEnvelopeVersion(
                envelope.header.version,
            ));
        }
        let key = self
            .keys
            .get(&envelope.header.key_id)
            .ok_or(CryptoError::UnknownKeyVersion(envelope.header.key_id))?;

        let aad_bytes = aad.encode();
        let expected_tag = compute_tag(
            key,
            envelope.header.version,
            envelope.header.key_id,
            &envelope.header.nonce,
            &aad_bytes,
            &envelope.ciphertext,
        );

        // 중요: 평문을 복원하기 전에 16B 인증 태그부터 상수 시간으로 검증해 Padding/Oracle 공격을 차단합니다.
        if !ct_eq_tag(&envelope.header.tag, &expected_tag) {
            return Err(CryptoError::AuthenticationFailed);
        }

        Ok(xor_keystream(
            key,
            &envelope.header.nonce,
            &envelope.ciphertext,
        ))
    }
}

fn ct_eq_tag(a: &[u8; TAG_LEN], b: &[u8; TAG_LEN]) -> bool {
    let mut diff = 0u8;
    for i in 0..TAG_LEN {
        diff |= black_box(a[i]) ^ black_box(b[i]);
    }
    black_box(diff) == 0
}

fn mix_block(key: &[u8; KEY_LEN], nonce: &[u8; NONCE_LEN], counter: u64, domain: u8) -> [u8; 16] {
    let mut s0 = u64::from_le_bytes(key[0..8].try_into().unwrap())
        ^ u64::from_le_bytes(nonce[0..8].try_into().unwrap());
    let mut s1 = u64::from_le_bytes(key[8..16].try_into().unwrap())
        ^ (u32::from_le_bytes(nonce[8..12].try_into().unwrap()) as u64);
    let mut s2 = u64::from_le_bytes(key[16..24].try_into().unwrap()) ^ counter;
    let mut s3 = u64::from_le_bytes(key[24..32].try_into().unwrap()) ^ (domain as u64);

    for round in 0..12u64 {
        s0 = s0.wrapping_add(s1).wrapping_add(round);
        s3 = (s3 ^ s0).rotate_left(16);
        s2 = s2.wrapping_add(s3);
        s1 = (s1 ^ s2).rotate_left(12);
        s0 = s0.wrapping_add(s1);
        s3 = (s3 ^ s0).rotate_left(8);
        s2 = s2.wrapping_add(s3);
        s1 = (s1 ^ s2).rotate_left(7);
    }

    let mut block = [0u8; 16];
    block[..8].copy_from_slice(&(s0 ^ s2).to_le_bytes());
    block[8..].copy_from_slice(&(s1 ^ s3).to_le_bytes());
    block
}

fn xor_keystream(key: &[u8; KEY_LEN], nonce: &[u8; NONCE_LEN], input: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(input.len());
    for (idx, chunk) in input.chunks(16).enumerate() {
        let block = mix_block(key, nonce, (idx as u64) + 1, 0x01);
        for (i, &b) in chunk.iter().enumerate() {
            out.push(b ^ block[i]);
        }
    }
    out
}

fn compute_tag(
    key: &[u8; KEY_LEN],
    version: u8,
    key_id: u32,
    nonce: &[u8; NONCE_LEN],
    aad: &[u8],
    ciphertext: &[u8],
) -> [u8; TAG_LEN] {
    let auth_key = mix_block(key, nonce, 0, 0x02);
    let mut acc0 = u64::from_le_bytes(auth_key[..8].try_into().unwrap());
    let mut acc1 = u64::from_le_bytes(auth_key[8..].try_into().unwrap());

    let mut absorb = |bytes: &[u8]| {
        for chunk in bytes.chunks(8) {
            let mut buf = [0u8; 8];
            buf[..chunk.len()].copy_from_slice(chunk);
            let v = u64::from_le_bytes(buf);
            acc0 = acc0.wrapping_add(v).rotate_left(13) ^ acc1;
            acc1 = acc1.wrapping_mul(0x9E37_79B9_7F4A_7C15).wrapping_add(acc0);
        }
    };

    absorb(&[version]);
    absorb(&key_id.to_be_bytes());
    absorb(aad);
    absorb(&(aad.len() as u64).to_be_bytes());
    absorb(ciphertext);
    absorb(&(ciphertext.len() as u64).to_be_bytes());

    let mut tag = [0u8; TAG_LEN];
    tag[..8].copy_from_slice(&acc0.to_le_bytes());
    tag[8..].copy_from_slice(&acc1.to_le_bytes());
    tag
}
```

**실무 선택 기준 및 함정:**
* **선택 기준:** 신규 백엔드 시스템의 대칭 암호화는 원칙적으로 **`AES-256-GCM`(서버 x86/ARM 하드웨어 가속 환경) 또는 `XChaCha20-Poly1305`(단일 키로 수십억 건 이상 난수 Nonce 암호화가 필요한 환경)** 중 하나로 표준화하고, 반드시 테넌트·테이블·레코드 식별자를 길이 접두사 `AAD`로 묶습니다.
* **면접·실무 함정 (`Nonce/IV`는 비밀값인가?):** 면접에서 *"암호화할 때 생성한 `IV(Nonce)`를 어디에 숨겨야 하는가?"*라고 물으면 숨길 필요가 없다고 답해야 합니다. `Nonce`의 요구 조건은 기밀성이 아니라 **동일 키 내에서의 유일성(Uniqueness)**이며, DB 컬럼이나 파일 저장 시 `[버전(1B) || 키ID(4B) || Nonce(12B) || AuthTag(16B) || Ciphertext]` 형태로 암호문 앞에 평문 바이트로 이어 붙여 함께 보관합니다.

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **운용 모드 선택 (`ECB`/`CBC`/`AEAD`)** | `AEAD`는 스트림 암호화 + `16B` 인증 태그를 결합해 기밀성과 무결성을 단일 연산으로 보장함 | `ECB` 패턴 노출, `CBC` 패딩 에러(`500`) vs 파싱 에러(`400`) 차이로 **Padding Oracle** 평문 복원 사고 | 신규 시스템은 `AES-256-GCM` 또는 `XChaCha20-Poly1305` 사용, 복호화 전 `16B` 태그 고정 길이 상수 시간 검증 |
| **`Nonce` 유일성과 Affine 타입** | `12B(96bit)` Nonce가 동일 키에서 중복되면 키스트림 상쇄 및 GHASH 키 `H` 탈취 발생 | 무작위 난수 Nonce가 `2^32`건 근접 시 생일 역설 충돌, 루프 내 동일 Nonce 변수 재전달 | Rust `Copy`/`Clone` 없는 `OneTimeNonce` 이동 소비 + `4B` 접두사/`8B` 단조 카운터(`checked_add`) + 키 회전 |
| **`AAD` 문맥 바인딩 · 헤더** | 평문에 포함되지 않는 공개 메타데이터(`tenant_id`, 레코드 ID)를 태그 MAC 계산에 포함함 | 공격자가 타 테넌트·타 사용자 행의 암호문을 복사해 자기 행에 덮어쓰는 Cut-and-Paste 위조 | `[버전(1B) \|\| 키ID(4B) \|\| Nonce(12B) \|\| AuthTag(16B) \|\| Ciphertext]` 헤더 + 길이 접두사 `AAD` 바인딩 |
| **확률적 암호화와 조회 인덱스** | 유일 Nonce로 동일 평문도 매번 다른 암호문이 출력되어 일반 B+Tree 동등 비교가 불가함 | 암호화 컬럼에 인덱스를 걸어도 `WHERE col = ?` 조회 실패, 혹은 결정론적 암호화로 빈도 분석 노출 | 별도 페퍼 키 기반 `HMAC-SHA256` 블라인드 인덱스 컬럼 병행(저카디널리티 컬럼 제외) + `AEAD` 본문 복원 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `AES-CBC` 암호화가 수학적으로 깨진 것도 아닌데 왜 실무에서 단독 사용을 금지하고 `AES-GCM` 같은 AEAD를 강제하나요?**
>   **A.** `AES-CBC`는 기밀성만 제공할 뿐 무결성 태그가 없어, 공격자가 변조한 암호문을 보냈을 때 패딩 오류와 비즈니스 오류의 응답 차이(Padding Oracle)를 관찰해 비밀키 없이 평문을 한 바이트씩 역산할 수 있기 때문입니다.
> * **Q. `AES-256-GCM`에서 동일한 비밀키로 `12B` Nonce를 단 한 번만 재사용해도 왜 서비스 전체 암호화가 무너지나요?**
>   **A.** 두 암호문을 `XOR`하면 동일한 키스트림이 상쇄되어 `P1 XOR P2` 평문 차이가 드러날 뿐만 아니라, 두 인증 태그의 대수적 차이로부터 내부 GHASH 인증 해시키(`H`)까지 복원되어 공격자가 임의의 위조 암호문과 유효한 태그를 직접 생성할 수 있기 때문입니다.
> * **Q. 같은 서버 키로 암호화된 레코드를 DB의 다른 사용자 행이나 다른 테넌트 행에 복사해 붙여넣는 공격은 어떻게 막나요?**
>   **A.** 암호화 시 `tenant_id`, 테이블명, 레코드 ID 같은 소유권 문맥을 길이 접두사로 직렬화해 `AAD(Additional Authenticated Data)`로 태그 계산에 바인딩하면, 복호화 시 동일한 문맥이 제시되지 않을 때 인증 태그 검증이 즉시 실패하여 레코드 바꿔치기가 차단됩니다.
> * **Q. 암호화 시 생성한 `Nonce(IV)`를 DB나 패킷 앞단에 평문으로 그대로 저장해도 보안상 문제가 없나요?**
>   **A.** `Nonce`에 필요한 보안 속성은 기밀성이 아니라 동일 키 아래에서의 유일성이므로 평문으로 보관해도 안전하며, 실제 저장 포맷에서는 `[버전(1B) || 키ID(4B) || Nonce(12B) || AuthTag(16B) || Ciphertext]`처럼 헤더에 붙여 복호화 측이 키 버전과 논스를 식별하게 합니다.

---

## 구획 4. KMS/HSM 신뢰 경계와 `Drop` 메모리 제로화(`Zeroize`) 봉투 암호화 (`6.0 → 6.8`)

<a id="kms-hsm-and-envelope-encryption"></a>
### `6.0` KMS/HSM 마스터 키(KEK) 비노출 불변식과 봉투 암호화(Envelope Encryption) 수명 주기

구획 3의 기법으로 DB 컬럼을 안전하게 암호화했더라도 정작 그 `32B` 비밀키를 애플리케이션 컨테이너 환경변수(`DATA_KEY`)나 설정 파일에 넣어두면, SSRF나 원격 코드 실행(RCE)으로 파드 메모리가 탈취되는 순간 암호문과 비밀키가 한꺼번에 유출됩니다. 그렇다고 모든 개인정보나 `10MB`짜리 계약서 PDF를 매번 클라우드 **KMS(Key Management Service)** API로 보내 암복호화하려 하면, 페이로드 크기 상한(AWS KMS 기준 단 **`4KB`** 제한)에 막힐 뿐 아니라 매 조회마다 외부 네트워크 왕복 지연과 API 호출 할당량(Quota) 초과로 서비스가 멈춰 섭니다.

**HSM(Hardware Security Module)과 KMS의 핵심 보장:**
클라우드 KMS(AWS KMS, GCP Cloud KMS, HashiCorp Vault) 배후의 **HSM**은 물리적 침투 시 스스로 메모리를 소거하는 내탬퍼성(Tamper-resistant) 전용 보안 하드웨어입니다. 가장 중요한 설계 불변식은 **최상위 마스터 키(`KEK`)가 생성부터 폐기까지 HSM 바깥(애플리케이션 메모리 포함)으로 평문 추출되지 않도록 하드웨어 수준에서 격리된다**는 점입니다. 애플리케이션은 오직 IAM 권한 검증과 감사 로그(CloudTrail 등)를 거쳐 작은 바이트 조각(`DEK`)의 암복호화 요청만 KMS에 위임할 수 있습니다.

**봉투 암호화(Envelope Encryption — `KEK`와 `DEK`의 역할 분담):**
KMS의 격리 보안성과 로컬 CPU(`AES-NI`)의 처리 속도를 모두 얻기 위해 키를 2계층으로 분리합니다.
1. **`KEK` (Key Encryption Key — KMS 내부 마스터 키):** 오직 하위 데이터 키를 감싸고(`Wrap`) 푸는(`Unwrap`) 용도로만 쓰이며 KMS 바깥으로 평문 반출되지 않습니다.
2. **`DEK` (Data Encryption Key — 로컬 일회성·단기 데이터 키):**
   * **암호화 흐름:** 애플리케이션이 KMS `GenerateDataKey`(또는 로컬 CSPRNG 생성 후 KMS `Encrypt`)를 호출해 **평문 `DEK`와 KMS로 암호화된 `Encrypted DEK` 쌍**을 얻습니다. 대용량 원본 데이터는 애플리케이션 메모리에서 평문 `DEK`와 `5.4`절의 `AES-256-GCM`으로 나노초~마이크로초 단위로 직접 암호화합니다. 사용이 끝난 메모리상의 **평문 `DEK` 버퍼는 스코프를 벗어나는 즉시 `0`으로 덮어써(Zeroization) 파기**하고, 디스크·DB에는 **`Encrypted DEK`와 데이터 암호문을 한 봉투에 묶어 저장**합니다.
   * **복호화 흐름:** 봉투에서 꺼낸 작은 `Encrypted DEK`(`수십~수백 B`)만 KMS `Decrypt` API에 `encryption_context`(KMS 측 AAD)와 함께 보내 평문 `DEK`를 잠깐 복원한 뒤, 로컬에서 본문 암호문을 풀고 다시 평문 `DEK`를 즉시 소거합니다.

**무중단 키 로테이션(Key Rotation)과 지연 재암호화(Lazy Re-encryption):**
규제 준수나 침해 의심으로 `KEK`를 `v1 → v2`로 교체할 때 수억 건의 대용량 파일 본문(`Ciphertext`)을 즉시 전부 다시 암호화할 필요가 없습니다.
* KMS는 이전 키 버전(`KEK v1`)을 비활성화하지 않고 **복호화 전용으로 보존**하면서 신규 암호화 요청에만 자동으로 `KEK v2`를 사용합니다.
* 기존 데이터를 새 마스터 키로 완전히 이관(Re-keying)해야 할 때도 수 기가바이트의 원본 파일을 건드리지 않고, 레코드 헤더에 적힌 작은 **`Encrypted DEK`만 `KEK v1`으로 풀어 `KEK v2`로 다시 감싸 저장(`Re-wrap`)**하거나 사용자가 해당 데이터를 수정·조회할 때 점진적으로 갱신(**Lazy Re-encryption**)하면 무중단으로 전환됩니다.

**레코드별 고유 `DEK` vs 짧은 수명의 `DEK` 캐싱(Data Key Caching) 트레이드오프:**
모든 DB 행을 읽고 쓸 때마다 매번 KMS `unwrapKey` 네트워크 호출을 수행하면 초당 수만 건 트래픽에서 KMS API 비용 급증과 처리량 상한(리전당 초당 수만 요청 제한)에 부딪힙니다. 따라서 고성능 프로덕션 환경에서는 테넌트·파티션 단위로 발급받은 `DEK`를 프로세스 로컬 메모리에 **엄격한 상한(예: 최대 `5분` 수명 또는 최대 `100만 건` 암호화 횟수 도달 시 강제 폐기·제로화)**을 걸어 캐싱(**Data Key Caching**)합니다. 이는 KMS 호출을 `99%` 이상 줄여주지만, 파드 메모리가 덤프되는 그 `5분` 동안 캐시에 올라와 있던 활성 `DEK` 범위만큼 노출 반경(Blast Radius)이 넓어지는 트레이드오프를 수반합니다.

<a id="dek-raii-zeroize-and-constant-time"></a>
### `6.8` 복호화된 평문 DEK의 RAII `Drop` 결정론적 메모리 제로화(`write_volatile` + 컴파일러 펜스 `Zeroize`) 및 상수 시간 검증 봉투 암호화 엔진

Java·Go·Node.js 같은 가비지 컬렉터(GC) 기반 언어에서는 평문 키를 다룰 때 두 가지 구조적 한계에 부딪힙니다. 첫째, 예외나 조기 반환이 겹치는 경로에서 `finally` 정리를 누락하면 다음 GC 사이클까지 힙에 키가 잔존합니다. 둘째, 원시 바이트 버퍼를 한 번이라도 불변 문자열(`String`)로 변환하는 순간 GC가 힙 압축(Compaction) 과정에서 복사본을 여러 메모리 페이지에 복제해 소거가 불가능해집니다.

Rust에서는 **소유권(Ownership)과 RAII `Drop`**으로 이 문제를 결정론적으로 해결합니다. `PlaintextDek`에 `Copy`·`Clone`을 금지해 키 복사본 생성을 컴파일러가 막고, `Debug` 트레이트 출력은 `[REDACTED]`로 마스킹해 로그 유출을 차단합니다. 특히 `Drop::drop` 내부에서는 단순 `.fill(0)` 대신 **`std::ptr::write_volatile`과 `std::sync::atomic::compiler_fence(Ordering::SeqCst)`**를 반드시 결합해야 합니다. 컴파일러 최적화(LLVM **Dead Store Elimination, DSE**)는 `Drop` 직후 해당 메모리가 다시 읽히지 않는다는 사실을 증명해 일반 `0` 채우기 명령을 통째로 삭제해 버릴 수 있는데, `write_volatile`과 `compiler_fence`가 이 최적화 삭제를 강제로 우회하여 정상 반환, `?` 에러 조기 전파, 스택 풀기(Unwind) 어느 경로에서든 평문 `DEK`를 물리 메모리에서 즉시 소거합니다.

```rust
use std::collections::HashMap;
use std::fmt;
use std::hint::black_box;
use std::ptr;
use std::sync::atomic::{compiler_fence, Ordering};
use std::time::{Duration, Instant};

pub const DEK_LEN: usize = 32;
pub const NONCE_LEN: usize = 12;
pub const TAG_LEN: usize = 16;

#[derive(Debug, PartialEq, Eq)]
pub enum EnvelopeError {
    KmsRejected(String),
    AuthenticationFailed,
    NonceExhausted,
}

/// 평문 DEK 래퍼: `Copy`·`Clone`을 금지해 힙/스택 복사본 확산을 막고, 스코프 이탈 시 결정론적으로 소거합니다.
pub struct PlaintextDek([u8; DEK_LEN]);

impl PlaintextDek {
    pub fn from_bytes(bytes: [u8; DEK_LEN]) -> Self {
        Self(bytes)
    }

    pub fn as_bytes(&self) -> &[u8; DEK_LEN] {
        &self.0
    }
}

impl fmt::Debug for PlaintextDek {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str("PlaintextDek([REDACTED])")
    }
}

impl Drop for PlaintextDek {
    fn drop(&mut self) {
        // 일반 `.fill(0)`은 이후 읽기가 없음을 증명한 LLVM DSE(Dead Store Elimination)에 의해 제거될 수 있습니다.
        // `write_volatile`로 바이트별 쓰기 명령 생성을 강제하고 `compiler_fence`로 재배치·삭제를 차단합니다.
        for byte in &mut self.0 {
            // SAFETY: `byte`는 `self`가 독점 소유(`&mut`)하는 유효한 정렬 메모리입니다.
            unsafe {
                ptr::write_volatile(byte, 0);
            }
        }
        compiler_fence(Ordering::SeqCst);
    }
}

/// 상수 시간 바이트 슬라이스 비교: 조기 반환 분기를 없애 인증 태그 타이밍 부채널을 차단합니다.
pub fn ct_eq(a: &[u8], b: &[u8]) -> bool {
    if a.len() != b.len() {
        return false;
    }
    let mut diff = 0u8;
    for (&x, &y) in a.iter().zip(b.iter()) {
        diff |= black_box(x) ^ black_box(y);
    }
    black_box(diff) == 0
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WrappedDek {
    pub kek_version_id: String,
    pub ciphertext_dek: Vec<u8>,
}

/// 클라우드 KMS / HSM 신뢰 경계 추상화: KEK 평문은 HSM 바깥으로 반출되지 않습니다.
pub trait KmsClient {
    fn generate_data_key(
        &self,
        encryption_context: &str,
    ) -> Result<(PlaintextDek, WrappedDek), EnvelopeError>;

    fn wrap_key(
        &self,
        dek: &PlaintextDek,
        encryption_context: &str,
    ) -> Result<WrappedDek, EnvelopeError>;

    fn unwrap_key(
        &self,
        wrapped: &WrappedDek,
        encryption_context: &str,
    ) -> Result<PlaintextDek, EnvelopeError>;

    /// 무중단 KEK 로테이션용 Re-wrap: 본문 암호문은 건드리지 않고 작은 `WrappedDek`만 새 KEK로 다시 감쌉니다.
    fn rewrap_key(
        &self,
        old_wrapped: &WrappedDek,
        encryption_context: &str,
    ) -> Result<WrappedDek, EnvelopeError> {
        let plaintext_dek = self.unwrap_key(old_wrapped, encryption_context)?;
        self.wrap_key(&plaintext_dek, encryption_context)
        // 함수 종료 시 성공/실패(`?`) 여부와 무관하게 `plaintext_dek`가 `Drop`되며 메모리에서 즉시 소거됩니다.
    }
}

#[derive(Debug, Clone)]
pub struct EnvelopeRecord {
    pub wrapped_dek: WrappedDek,
    pub nonce: [u8; NONCE_LEN],
    pub auth_tag: [u8; TAG_LEN],
    pub ciphertext: Vec<u8>,
}

struct CachedDekEntry {
    dek: PlaintextDek,
    wrapped_dek: WrappedDek,
    expires_at: Instant,
    remaining_uses: u32,
}

/// 짧은 TTL과 최대 사용 횟수 상한으로 KMS 호출량과 메모리 노출 반경(Blast Radius)의 균형을 맞춘 봉투 암호화 엔진입니다.
pub struct EnvelopeEncryptionEngine<K: KmsClient> {
    kms: K,
    cache_ttl: Duration,
    max_uses_per_dek: u32,
    instance_prefix: [u8; 4],
    nonce_counter: u64,
    cache: HashMap<String, CachedDekEntry>,
}

impl<K: KmsClient> EnvelopeEncryptionEngine<K> {
    pub fn new(
        kms: K,
        cache_ttl: Duration,
        max_uses_per_dek: u32,
        instance_prefix: [u8; 4],
    ) -> Self {
        Self {
            kms,
            cache_ttl,
            max_uses_per_dek,
            instance_prefix,
            nonce_counter: 0,
            cache: HashMap::new(),
        }
    }

    pub fn encrypt_record(
        &mut self,
        tenant_context: &str,
        plaintext: &[u8],
    ) -> Result<EnvelopeRecord, EnvelopeError> {
        let nonce = self.next_nonce()?;
        let now = Instant::now();

        let needs_refresh = match self.cache.get(tenant_context) {
            Some(entry) => now >= entry.expires_at || entry.remaining_uses == 0,
            None => true,
        };

        if needs_refresh {
            // 기존 엔트리가 덮어써지거나 제거될 때 내부 `PlaintextDek`의 `Drop`이 즉시 실행됩니다.
            let (dek, wrapped_dek) = self.kms.generate_data_key(tenant_context)?;
            self.cache.insert(
                tenant_context.to_owned(),
                CachedDekEntry {
                    dek,
                    wrapped_dek,
                    expires_at: now + self.cache_ttl,
                    remaining_uses: self.max_uses_per_dek,
                },
            );
        }

        let entry = self
            .cache
            .get_mut(tenant_context)
            .expect("refreshed cache entry must exist");
        entry.remaining_uses -= 1;

        let (ciphertext, auth_tag) =
            seal_with_dek(&entry.dek, &nonce, tenant_context.as_bytes(), plaintext);
        let wrapped_dek = entry.wrapped_dek.clone();

        if entry.remaining_uses == 0 {
            self.cache.remove(tenant_context);
        }

        Ok(EnvelopeRecord {
            wrapped_dek,
            nonce,
            auth_tag,
            ciphertext,
        })
    }

    pub fn decrypt_record(
        &self,
        tenant_context: &str,
        record: &EnvelopeRecord,
    ) -> Result<Vec<u8>, EnvelopeError> {
        // KMS에는 작은 `WrappedDek`만 전달하며, 반환된 `PlaintextDek`는 함수 끝에서 무조건 제로화됩니다.
        let dek = self.kms.unwrap_key(&record.wrapped_dek, tenant_context)?;
        open_with_dek(
            &dek,
            &record.nonce,
            tenant_context.as_bytes(),
            &record.ciphertext,
            &record.auth_tag,
        )
    }

    pub fn lazy_rewrap(
        &self,
        tenant_context: &str,
        record: &EnvelopeRecord,
    ) -> Result<WrappedDek, EnvelopeError> {
        self.kms.rewrap_key(&record.wrapped_dek, tenant_context)
    }

    fn next_nonce(&mut self) -> Result<[u8; NONCE_LEN], EnvelopeError> {
        let seq = self.nonce_counter;
        self.nonce_counter = self
            .nonce_counter
            .checked_add(1)
            .ok_or(EnvelopeError::NonceExhausted)?;
        let mut nonce = [0u8; NONCE_LEN];
        nonce[..4].copy_from_slice(&self.instance_prefix);
        nonce[4..].copy_from_slice(&seq.to_be_bytes());
        Ok(nonce)
    }
}

fn seal_with_dek(
    dek: &PlaintextDek,
    nonce: &[u8; NONCE_LEN],
    aad: &[u8],
    plaintext: &[u8],
) -> (Vec<u8>, [u8; TAG_LEN]) {
    let ciphertext = apply_keystream(dek.as_bytes(), nonce, plaintext);
    let tag = compute_envelope_tag(dek.as_bytes(), nonce, aad, &ciphertext);
    (ciphertext, tag)
}

fn open_with_dek(
    dek: &PlaintextDek,
    nonce: &[u8; NONCE_LEN],
    aad: &[u8],
    ciphertext: &[u8],
    provided_tag: &[u8; TAG_LEN],
) -> Result<Vec<u8>, EnvelopeError> {
    let expected_tag = compute_envelope_tag(dek.as_bytes(), nonce, aad, ciphertext);
    if !ct_eq(provided_tag, &expected_tag) {
        return Err(EnvelopeError::AuthenticationFailed);
    }
    Ok(apply_keystream(dek.as_bytes(), nonce, ciphertext))
}

fn keystream_block(key: &[u8; DEK_LEN], nonce: &[u8; NONCE_LEN], counter: u64, domain: u8) -> [u8; 16] {
    let mut s0 = u64::from_le_bytes(key[0..8].try_into().unwrap())
        ^ u64::from_le_bytes(nonce[0..8].try_into().unwrap());
    let mut s1 = u64::from_le_bytes(key[8..16].try_into().unwrap())
        ^ (u32::from_le_bytes(nonce[8..12].try_into().unwrap()) as u64);
    let mut s2 = u64::from_le_bytes(key[16..24].try_into().unwrap()) ^ counter;
    let mut s3 = u64::from_le_bytes(key[24..32].try_into().unwrap()) ^ (domain as u64);

    for round in 0..12u64 {
        s0 = s0.wrapping_add(s1).wrapping_add(round);
        s3 = (s3 ^ s0).rotate_left(16);
        s2 = s2.wrapping_add(s3);
        s1 = (s1 ^ s2).rotate_left(12);
        s0 = s0.wrapping_add(s1);
        s3 = (s3 ^ s0).rotate_left(8);
        s2 = s2.wrapping_add(s3);
        s1 = (s1 ^ s2).rotate_left(7);
    }

    let mut out = [0u8; 16];
    out[..8].copy_from_slice(&(s0 ^ s2).to_le_bytes());
    out[8..].copy_from_slice(&(s1 ^ s3).to_le_bytes());
    out
}

fn apply_keystream(key: &[u8; DEK_LEN], nonce: &[u8; NONCE_LEN], input: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(input.len());
    for (idx, chunk) in input.chunks(16).enumerate() {
        let block = keystream_block(key, nonce, (idx as u64) + 1, 0x11);
        for (i, &b) in chunk.iter().enumerate() {
            out.push(b ^ block[i]);
        }
    }
    out
}

fn compute_envelope_tag(
    key: &[u8; DEK_LEN],
    nonce: &[u8; NONCE_LEN],
    aad: &[u8],
    ciphertext: &[u8],
) -> [u8; TAG_LEN] {
    let auth_key = keystream_block(key, nonce, 0, 0x22);
    let mut acc0 = u64::from_le_bytes(auth_key[..8].try_into().unwrap());
    let mut acc1 = u64::from_le_bytes(auth_key[8..].try_into().unwrap());

    let mut absorb = |bytes: &[u8]| {
        for chunk in bytes.chunks(8) {
            let mut buf = [0u8; 8];
            buf[..chunk.len()].copy_from_slice(chunk);
            let v = u64::from_le_bytes(buf);
            acc0 = acc0.wrapping_add(v).rotate_left(13) ^ acc1;
            acc1 = acc1.wrapping_mul(0x9E37_79B9_7F4A_7C15).wrapping_add(acc0);
        }
    };

    absorb(aad);
    absorb(&(aad.len() as u64).to_be_bytes());
    absorb(ciphertext);
    absorb(&(ciphertext.len() as u64).to_be_bytes());

    let mut tag = [0u8; TAG_LEN];
    tag[..8].copy_from_slice(&acc0.to_le_bytes());
    tag[8..].copy_from_slice(&acc1.to_le_bytes());
    tag
}
```

**실무 선택 기준 및 함정:**
* **선택 기준:** 대용량 파일(S3 업로드 전 클라이언트 사이드 암호화)은 파일당 `1개`의 독립 `DEK`를 사용해 KMS 호출 부담 없이 격리성을 높이고, 초당 수천 건 조회되는 DB 컬럼 암호화는 **봉투 암호화 + 짧은 TTL(`1~5분`) 및 사용 횟수 상한이 걸린 인메모리 `DEK` 캐시 + KMS `Encryption Context` 검증**을 조합합니다.
* **면접·실무 함정 (KMS 마스터 키 삭제 사고와 DSE 최적화 우회):**
  1. 퇴사자 정리나 인프라 청소 중 KMS의 과거 `KEK`를 즉시 삭제하면 그 키로 감싸진 수년 치 백업과 DB 암호문 수억 건이 영구적인 해독 불가 바이트로 변해 서비스가 마비됩니다(따라서 클라우드 KMS는 키 삭제 요청 시 최소 `7~30일`의 유예 대기 기간을 강제하며, 그 기간 동안 `Decrypt` 호출 알람이 울리는지 반드시 감시해야 합니다).
  2. 메모리 제로화(`Zeroize`)를 구현할 때 단순히 `Drop` 안에서 `.fill(0)`만 호출하면 컴파일러가 `Dead Store Elimination`으로 해당 쓰기 연산을 최적화 제거할 수 있으므로, 반드시 `write_volatile`과 `compiler_fence`를 조합(실무에서는 `zeroize::ZeroizeOnDrop` 크레이트 활용)해야 합니다.

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **HSM · KMS 신뢰 경계** | `KEK`는 내탬퍼성 HSM 내부에 격리되어 평문 반출 없이 `DEK` 암·복호화만 IAM 감사 하에 대행함 | 앱 환경변수에 키 저장 시 SSRF/RCE 1회로 키·암호문 동시 탈취, 본문 전체 KMS 전송 시 `4KB` 상한·RTT 지연으로 장애 | `KEK`는 HSM에 가두고 작은 `DEK`만 KMS `Wrap`/`Unwrap` 위임, 본문은 로컬 CPU `AEAD` 처리 |
| **키 회전과 Re-wrap** | `KEK v1`을 복호화 전용으로 유지하고 신규 `DEK`만 `KEK v2`로 발급해 무중단 전환함 | 과거 `KEK` 즉시 삭제로 수억 건 백업 영구 유실, 키 교체 시 수 TB 본문 전체 재암호화로 I/O 포화 | `7~30일` 삭제 유예 및 `Decrypt` 알람 감시, 본문 유지한 채 `WrappedDek`만 `Lazy Re-encryption` / `Re-wrap` |
| **`DEK` 캐싱 트레이드오프** | 테넌트·파티션별 `DEK`에 짧은 TTL(`1~5분`)과 사용 횟수 상한을 두어 KMS 호출을 `99%+` 절감함 | 캐시 미사용 시 KMS RPS 할당량 초과, 무기한 캐싱 시 파드 메모리 덤프 시 노출 반경 확대 | 대용량 파일은 파일당 1 `DEK`, 고QPS DB 컬럼은 TTL(`1~5분`) + 횟수 상한 캐시 + `Encryption Context` 검증 |
| **RAII `Drop` 메모리 소거** | `PlaintextDek`의 `Copy`/`Clone`을 금지하고 `Drop` 시 `write_volatile` + `compiler_fence`로 소거함 | GC 힙 복사본 잔존, `?` 조기 반환 경로 키 누수, LLVM DSE에 의한 `.fill(0)` 최적화 삭제 | `PlaintextDek` RAII `Zeroize` + `Debug` 마스킹 + `black_box` 기반 상수 시간 태그 비교(`ct_eq`) |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 모든 DB 레코드나 대용량 파일을 KMS API에 직접 보내 암호화하지 않고 굳이 `KEK`와 `DEK`를 나누는 봉투 암호화를 쓰는 이유는 무엇인가요?**
>   **A.** KMS는 페이로드 크기 상한(`4KB`)과 네트워크 왕복 지연·초당 호출 할당량 제한이 있어 대용량·고트래픽을 감당할 수 없으므로, 작은 `DEK` 암복호화만 KMS(HSM)에 위임해 마스터 키 `KEK` 비노출 불변식을 지키고 대용량 본문은 로컬 CPU에서 `AES-256-GCM`으로 처리하기 위함입니다.
> * **Q. KMS 마스터 키(`KEK`)를 `v1`에서 `v2`로 교체할 때 기존에 암호화된 수억 건의 대용량 데이터를 무중단으로 어떻게 이관하나요?**
>   **A.** `KEK v1`을 즉시 폐기하지 않고 복호화 전용으로 남긴 채 신규 데이터에만 `v2`를 적용하며, 기존 데이터는 본문 암호문을 건드리지 않고 봉투 헤더의 작은 `Encrypted DEK`만 `v1`으로 풀어 `v2`로 다시 감싸는 `Re-wrap` 또는 조회·수정 시점의 `Lazy Re-encryption`으로 무중단 전환합니다.
> * **Q. Rust에서 평문 `DEK`를 `Drop` 트레이트 안에서 단순히 `self.0.fill(0)`으로 덮어쓰면 왜 불충분한가요?**
>   **A.** 컴파일러(LLVM)의 `Dead Store Elimination(DSE)` 패스가 객체 소멸 직전 메모리에 대한 후속 읽기가 없음을 증명해 `0` 덮어쓰기 명령을 통째로 제거할 수 있으므로, `ptr::write_volatile`과 `compiler_fence(Ordering::SeqCst)`를 결합해 물리적 소거 명령 생성을 강제해야 합니다.
> * **Q. 프로덕션에서 `DEK`를 메모리에 캐싱(Data Key Caching)할 때 반드시 걸어야 하는 두 가지 상한과 그 트레이드오프는 무엇인가요?**
>   **A.** 짧은 생존 시간(`TTL 1~5분`)과 최대 암호화 횟수 상한(`예: 100만 건`)을 동시에 걸어 Nonce/키 수명을 통제해야 하며, 이를 통해 KMS 비용과 API 할당량 압박을 `99%` 이상 줄이는 대신 캐시 유효 창 동안 메모리 덤프 시 노출 반경(Blast Radius)이 커지는 트레이드오프를 수용합니다.

---

# Part 3. TLS 1.3 · Zero-Trust `mTLS`와 현대 인증 · Zanzibar `ReBAC` 인가

## 구획 5. ECDHE · PKI · TLS 1.3(`0-RTT` 위험)과 서비스 간 `mTLS` (`7.4 → 8.6`)

<a id="ecdhe-pki-and-tls13-0rtt-risk"></a>
### `7.4` [Bridge 2] ECDHE 순방향 비밀성, PKI 인증서 체인 검증, TLS 1.3 핸드셰이크와 `0-RTT` 재전송 방어 게이트

앞선 구획에서 다룬 대칭 인증 암호(`AES-256-GCM`, AEAD)를 클라이언트와 서버가 사용하려면 먼저 네트워크 너머로 동일한 대칭 세션 키를 안전하게 합의해야 합니다. 과거 방식(`TLS 1.2`의 정적 RSA 키 교환)처럼 클라이언트가 대칭 키를 만들어 서버 인증서의 공개키로 암호화해 보내면 당장은 도청자가 해독할 수 없지만, **공격자가 암호화된 네트워크 패킷을 디스크에 수년간 녹화해 두었다가 훗날 서버 침해나 관리 실수로 서버의 정적 개인키(`server.key`) 하나만 확보하는 순간 과거 수년 치 통신 내역이 한꺼번에 복호화(Harvest Now, Decrypt Later)됩니다.**

* **1. 순방향 비밀성(PFS — Perfect Forward Secrecy)과 `ECDHE`(`X25519`):**
  서버의 정적 인증서 개인키를 **세션 키 암호화에 직접 사용하지 않고 오직 서버 신원을 증명하는 전자서명에만 사용**하도록 역할을 분리합니다.
  실제 대칭 키 합의는 매 연결이 맺어질 때마다 양쪽이 RAM에서 즉석 생성한 **임시(Ephemeral) 타원곡선 키쌍(`ECDHE`, 주로 `X25519`)**으로 수행합니다. 클라이언트와 서버가 임시 공개키만 교환하면 타원곡선 이산대수 성질에 의해 양쪽만 동일한 공유 비밀값을 계산해 내며, 핸드셰이크가 끝나 대칭 세션 키(`AES-GCM` 키)가 파생된 즉시 **양쪽 모두 RAM에서 임시 개인키를 삭제**합니다. 따라서 1시간 뒤 서버 디스크가 통째로 탈취되어 정적 서버 개인키가 유출되더라도 이미 소멸한 과거 연결의 세션 키는 복구할 방법이 없습니다.

* **2. 중간자 공격(MITM)을 막는 PKI 인증서 체인 (`Root → Intermediate → Leaf`):**
  `ECDHE`만으로는 내가 공개키를 교환한 상대가 진짜 은행 서버인지 중간에 끼어든 공유기 공격자인지 구별할 수 없습니다. 이를 보증하는 체계가 X.509 **인증서 신뢰 사슬**입니다.
  * **Root CA:** 운영체제와 브라우저 신뢰 저장소(Trust Store)에 기본 내장된 최상위 인증 기관입니다. 루트 개인키가 유출되면 신뢰 체계 전체가 흔들리므로 네트워크가 물리적으로 단절된 오프라인 HSM(Air-gapped HSM)에 보관하고 실무 발급에는 직접 쓰지 않습니다.
  * **Intermediate CA (중간 인증 기관):** 오프라인 Root CA가 서명해 권한을 위임한 대리 기관으로, 실제 도메인 소유권을 검증하고 서버용 **Leaf(End-entity) 인증서**에 전자서명을 찍어 발급합니다(침해 사고 시 해당 중간 CA만 폐기하면 됩니다).
  * **체인 검증과 폐기 확인의 딜레마:** 서버는 핸드셰이크 시 **`Leaf 인증서 + Intermediate 인증서 묶음(Fullchain)`**을 함께 내려보내야 합니다(서버 설정 실수로 Leaf 단품만 올리면, 중간 인증서를 이미 캐싱해 둔 데스크톱 브라우저는 열리지만 캐시가 없는 Go/Node.js HTTP 클라이언트나 모바일 앱에서만 `x509: certificate signed by unknown authority` 또는 `UNABLE_TO_VERIFY_LEAF_SIGNATURE` 장애가 발생합니다). 만료 전 유출된 인증서를 무효화하려고 브라우저가 매번 CA의 OCSP 서버에 실시간 조회를 날리면 핸드셰이크 지연이 커지고 접속 사이트가 CA에 노출되는 프라이버시 문제가 생기므로, **서버가 미리 CA로부터 받아둔 단기 유효 상태 서명표를 핸드셰이크에 동봉하는 OCSP Stapling**과 **짧은 인증서 수명 자동 갱신(ACME / Let's Encrypt)**이 현대 표준입니다.

* **3. `TLS 1.2` 대 `TLS 1.3`(RFC 8446)의 구조 혁신과 `0-RTT` 재전송 위험:**

| 비교 항목 | `TLS 1.2` | `TLS 1.3` *(현대 웹 표준)* |
| :--- | :--- | :--- |
| **전체 핸드셰이크 왕복** | **`2-RTT`** (알고리즘 협상 1회 + 키 교환·마무리 1회) | **`1-RTT`** (`ClientHello` 첫 패킷에 임시 공개키 `key_share`를 미리 예측해 동봉) |
| **취약 알고리즘 지원** | 정적 RSA 키 교환, `AES-CBC`, `SHA-1` 등 레거시 허용 (다운그레이드 공격 표면) | 레거시 전면 퇴출 — **오직 `ECDHE`(PFS 강제) + `AEAD` 암호군만 허용** |
| **메타데이터 암호화** | 서버 인증서 등이 평문으로 전송되어 감청 가능 | `ServerHello` 직후부터 서버 인증서를 포함한 핸드셰이크 전체 암호화 (단, 도메인 지시자인 `SNI`는 별도 `ECH` 확장 미적용 시 평문 노출) |
| **세션 재개 속도** | Session ID / Ticket 기반 **`1-RTT`** | PSK(Pre-Shared Key) 기반 **`0-RTT` Early Data** 지원 |

*(참고: `TLS 1.3`에서도 클라이언트가 첫 `ClientHello`에 실어 보낸 타원곡선 그룹 예: `X25519`를 서버가 지원하지 않는 드문 경우에는 서버가 `HelloRetryRequest`를 반환해 `2-RTT`로 폴백됩니다.)*

* **`TLS 1.3 0-RTT`(Early Data)의 재전송(Replay) 공격 한계:**
  이전에 접속했던 서버와 재연결할 때 클라이언트는 앞서 합의해 둔 비밀 티켓(`PSK`)으로 암호화한 **실제 HTTP 요청(`POST /api/transfer` 등)을 첫 번째 `ClientHello` 패킷에 곧바로 실어(`0-RTT`)** 보낼 수 있습니다.
  문제는 아직 서버가 생성한 신선한 난수(`ServerHello` 랜덤)가 섞이기 전이라는 점입니다. 네트워크 중간에 위치한 공격자가 이 `0-RTT` 암호화 패킷의 내용은 해독하지 못하더라도 **패킷 바이트를 그대로 복사해 서버에 10번 연속 재전송(Replay)**하면, 서버는 이를 적법한 세션 재개 요청으로 받아들여 동일한 송금·주문 로직을 10번 중복 실행하게 됩니다.

`TLS 1.3 0-RTT`는 첫 바이트 도달 시간(TTFB)에서 `1-RTT`를 줄여 모바일 웹 체감 속도를 높이지만, 전송 계층이 기본적으로 보장하던 **재전송 공격 방어(Anti-Replay) 성질을 애플리케이션에 넘기는 대가**를 치릅니다. Go 표준 라이브러리 `crypto/tls` 서버는 기본적으로 `0-RTT` Early Data를 수락하지 않지만, 앞단에 둔 Nginx·Envoy·CDN이 `0-RTT`를 종단한 뒤 `Early-Data: 1` 헤더(RFC 8470)를 붙여 백엔드로 넘기는 구성에서는 **부작용이 없는 멱등한 조회(`GET`, `HEAD`, `OPTIONS`) 요청만 통과시키고** 상태 변경 요청은 `425 Too Early`로 거절해 정식 `1-RTT` 핸드셰이크 완료 후 재전송하게 해야 합니다.

```go
package tls13gate

import (
	"crypto/tls"
	"crypto/x509"
	"errors"
	"net/http"
	"strings"
	"time"
)

// NewStrictTLS13Config는 PFS(ECDHE)와 AEAD만 강제하는 TLS 1.3 서버 설정을 생성합니다.
// TLS 1.3에서는 정적 RSA 키 교환, AES-CBC, SHA-1 같은 레거시 암호군이 명세 차원에서 제거됩니다.
func NewStrictTLS13Config(fullchain tls.Certificate) *tls.Config {
	return &tls.Config{
		MinVersion:   tls.VersionTLS13,
		Certificates: []tls.Certificate{fullchain},
		// 임시 키 합의 곡선 우선순위(X25519 우선)를 명시해 매 핸드셰이크마다 임시 키쌍을 생성·파기합니다.
		CurvePreferences: []tls.CurveID{
			tls.X25519,
			tls.CurveP256,
		},
	}
}

// VerifyFullchain은 Leaf 인증서가 Intermediate와 Root 신뢰 사슬을 거쳐 검증되는지 확인합니다.
// 서버가 Intermediate 인증서를 누락하고 Leaf만 배포하면 x509.UnknownAuthorityError가 발생합니다.
func VerifyFullchain(leaf *x509.Certificate, intermediatesPEM, rootsPEM []byte, dnsName string, now time.Time) error {
	if leaf == nil {
		return errors.New("leaf certificate is nil")
	}
	roots := x509.NewCertPool()
	if !roots.AppendCertsFromPEM(rootsPEM) {
		return errors.New("failed to parse root CA PEM")
	}
	intermediates := x509.NewCertPool()
	if len(intermediatesPEM) > 0 {
		intermediates.AppendCertsFromPEM(intermediatesPEM)
	}
	opts := x509.VerifyOptions{
		DNSName:       dnsName,
		Roots:         roots,
		Intermediates: intermediates,
		CurrentTime:   now,
		KeyUsages:     []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
	}
	_, err := leaf.Verify(opts)
	return err
}

// EarlyDataReplayGate는 앞단 L7 프록시/CDN이 TLS 1.3 0-RTT Early Data로 전달한 요청(RFC 8470)을 검사합니다.
// 서버 난수가 섞이기 전 전송된 0-RTT 패킷은 네트워크 재전송 공격에 취약하므로 비멱등 메서드를 차단합니다.
func EarlyDataReplayGate(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		// 캐시 프록시가 0-RTT 거절 응답과 일반 응답을 섞지 않도록 Vary 헤더를 고정합니다.
		w.Header().Add("Vary", "Early-Data")

		if strings.TrimSpace(r.Header.Get("Early-Data")) == "1" {
			switch r.Method {
			case http.MethodGet, http.MethodHead, http.MethodOptions:
				// 읽기 전용 멱등 요청이라도 애플리케이션 단에서 부작용이 없음을 전제로만 통과시킵니다.
			default:
				// POST/PUT/PATCH/DELETE 등 상태 변경 요청은 425 Too Early로 1-RTT 완료 후 재전송을 유도합니다.
				http.Error(w, "0-RTT early data is rejected for non-idempotent requests", http.StatusTooEarly)
				return
			}
		}
		next.ServeHTTP(w, r)
	})
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 외부 인그레스 TLS 설정은 **`TLS 1.2`(ECDHE + AEAD 암호군으로만 엄격 제한) 및 `TLS 1.3` 활성화**를 기본으로 삼고, 인증서 만료로 인한 전사 장애를 없애기 위해 수동 교체 대신 `cert-manager` 등을 통한 만료 30일 전 자동 갱신 파이프라인을 필수로 구축합니다.
* **면접·실무 함정 (`HTTPS`를 쓰면 URL 쿼리스트링과 접속 도메인도 도청자로부터 숨겨지는가?):**
  1. **URL 경로와 쿼리스트링(`/reset?token=secret`):** TLS 터널이 열린 뒤에 전송되므로 **네트워크 중간 도청자에게는 암호화되어 보이지 않습니다.** 그러나 브라우저 방문 기록, 앞단 L7 프록시·CDN 액세스 로그, 외부 링크 클릭 시 `Referer` 헤더에 평문으로 찍혀 유출되므로 민감 토큰을 쿼리스트링에 넣지 않아야 합니다.
  2. **접속 대상 도메인 이름(`api.bank.com`):** 하나의 IP에서 여러 도메인 인증서를 분기하기 위해 클라이언트가 첫 평문 `ClientHello`에 적어 보내는 **`SNI`(Server Name Indication)** 확장 필드에 담기므로, 암호화된 `ECH`(Encrypted Client Hello)가 양단에 모두 배포되지 않은 일반 HTTPS 환경에서는 통신사나 방화벽이 사용자가 **어느 도메인에 접속했는지**는 여전히 볼 수 있습니다.

---

<a id="zero-trust-and-service-mtls"></a>
### `8.6` 성곽 모델 붕괴와 Zero-Trust 내부망: 단기 인증서 자동 회전 및 SPIFFE SAN 검증 서비스 간 `mTLS` 구현

[nodejs-nestjs.md](../../web/nodejs-nestjs.md) `§5.1`은 클라우드 메타데이터 탈취를 노리는 SSRF 방어를, `§5.3`은 자체 로그인 환경의 세션 대 JWT, Refresh Token 로테이션, BOLA/IDOR 및 CSRF/XSS 방어를 다루었습니다(SPA·SSR 경계 인증 맥락은 [react-nextjs.md](../../web/react-nextjs.md)와 이어집니다). 전체 여정의 마지막 축인 `8.6~10.0절`에서는 사내망이라는 물리적 경계 불신을 전제로 한 **서비스 간 Zero-Trust(`mTLS`)**, 서드파티·모바일·SPA 환경을 통합하는 **표준 위임 인증·인가(`OAuth 2.1` · `OIDC` · Passkey)**, 그리고 대규모 협업 시스템의 **관계 기반 인가(`ReBAC`)**까지 신뢰 아키텍처를 완성합니다.

전통적인 **성곽과 해자(Castle-and-Moat) 보안 모델**은 외부 인터넷과 맞닿은 최전방 API 게이트웨이에서만 엄격히 토큰을 검사하고, 일단 방화벽 안쪽 사설망(`10.0.x.x` VPC)으로 들어온 내부 마이크로서비스 간 호출(East-West 트래픽)은 사설 IP 대역이라는 이유만으로 별도 인증이나 암호화 없이 평문 HTTP로 신뢰합니다. 이 구조에서는 외부 웹 파드 단 한 대가 SSRF([nodejs-nestjs.md](../../web/nodejs-nestjs.md) `§5.1`)나 의존성 패키지 공급망 공격으로 침해되는 순간, 공격자가 내부 결제·회원 마이크로서비스의 관리자 엔드포인트를 제약 없이 횡적 이동(**Lateral Movement**)하며 전사 데이터를 장악합니다.

* **Zero-Trust 아키텍처(NIST SP 800-207)의 핵심 공리:**
  **"네트워크 위치(사내망 IP, VPN 접속 여부)는 그 자체로 어떠한 신뢰도 부여하지 않습니다(Never Trust, Always Verify)."**
  1. **요청 단위 상호 검증:** 북남(외부→내부) 트래픽뿐 아니라 동서(내부 서비스↔서비스) 모든 개별 요청마다 호출 주체의 암호학적 정체성과 워크로드 맥락을 검증하고 전 구간을 암호화합니다.
  2. **최소 권한과 침해 가정(Assume Breach):** 공격자가 이미 내부 서브넷 어딘가에 들어와 패킷을 스니핑하고 있다고 가정하고, 서비스 A가 서비스 B의 특정 메서드만 호출할 수 있도록 세밀한 접근 제어 정책을 강제합니다.

* **서비스 간 상호 인증 표준 — `mTLS`(Mutual TLS)와 단기 워크로드 인증서(SPIFFE):**
  `7.4절`의 일반 TLS에서는 서버만 인증서를 제시하고 클라이언트는 익명으로 남습니다. 반면 **`mTLS`**에서는 서버가 `CertificateRequest`를 보내 **클라이언트 파드 역시 사내 전용 사설 CA가 서명한 자신의 X.509 클라이언트 인증서를 제시하고 개인키 소유를 증명**해야만 핸드셰이크가 성립합니다.
  * **IP 대신 암호학적 워크로드 ID (`SPIFFE ID`):** 오토스케일링되는 컨테이너 환경에서 파드 IP는 수분마다 바뀌고 재사용되므로 IP 기반 방화벽 규칙은 실효성이 떨어집니다. 대신 클라우드·서비스 메시 컨트롤 플레인(Istio, Linkerd, SPIRE)이 쿠버네티스 API 서버와 대조해 파드가 뜰 때 X.509 인증서의 `SAN URI` 필드에 **`spiffe://prod.corp/ns/checkout/sa/order-service` 형태의 암호학적으로 검증 가능한 워크로드 신분증**을 발급합니다.
  * **초단기 수명 자동 갱신:** 내부 워크로드 인증서는 유효기간을 `1년`이 아닌 **`1시간 ~ 24시간`**으로 매우 짧게 발급하고 메모리(`tmpfs`/SDS 소켓)에서 무중단 자동 교체하여, 번거로운 CRL/OCSP 폐기 목록 없이도 탈취된 인증서가 수 시간 내에 자연 소멸하게 만듭니다.

* **정적 환경변수의 종말과 동적 시크릿(Dynamic Secrets) · 클라우드 워크로드 아이덴티티:**
  Git 저장소나 CI/CD 변수에 수년째 바뀌지 않는 공용 DB 마스터 비밀번호(`DB_PASS=...`)나 장기 클라우드 액세스 키(`AKIA...`)를 넣어두면 유출 시 어느 서비스에서 샜는지 추적조차 어려우며 키 교체 시 전 서버를 재배포해야 합니다.
  현대 인프라는 파드에 부여된 단기 서명 토큰(OIDC JWT)을 클라우드 IAM(AWS IRSA/Pod Identity)이나 HashiCorp Vault에 제시해 **해당 파드 전용의 짧은 임대 수명(`Lease`, 예: `1시간`)을 가진 임시 DB 계정이나 임시 클라우드 자격 증명을 동적으로 발급**받습니다. 침해 감지 시 해당 파드의 Lease ID만 즉시 직권 취소(`Revoke`)하면 다른 서비스 중단 없이 침해 경로만 정밀 차단됩니다.

| 구분 | 정적 공유 API Key / `.env` 비밀번호 | 서비스 간 `mTLS` (단기 워크로드 인증서) |
| :--- | :--- | :--- |
| **전송 구간 보호** | 별도 TLS 없으면 헤더 스니핑 가능, 키 자체가 네트워크로 매번 전송됨 | 핸드셰이크 시 개인키는 네트워크로 전송되지 않으며 **전송 암호화(`TLS 1.3`)와 상호 신원 증명이 동시에 결합**됨 |
| **호출자 식별 정밀도** | 키 공유 시 어느 워크로드가 호출했는지 구분 불가 | 인증서 `SAN`(`SPIFFE ID`)을 통해 호출 네임스페이스·서비스 계정 단위로 정확히 식별 및 인가 |
| **유출 및 교체 비용** | 수동 교체 시 배포 동기화 필요(실수 시 장애 유발) | 데몬·사이드카가 백그라운드에서 매시간 자동 갱신하므로 운영자 수동 개입이 불필요 |

* **사용자 맥락(`User JWT`)과 서비스 신원(`mTLS`)의 이중 전파 및 프록시 비용 트레이드오프:**
  사이드카 프록시 기반 서비스 메시로 전 구간 `mTLS`를 켜면 애플리케이션 코드를 고치지 않고도 동서 암호화와 서비스 간 접근 제어를 얻을 수 있지만, **모든 내부 홉마다 프록시 두 번(`송신 Envoy → 수신 Envoy`)을 거치며 발생하는 추가 지연(`~1~2ms`)과 사이드카 메모리·CPU 비용**을 감수해야 합니다(최근에는 이를 줄이기 위해 노드 단위 프록시나 eBPF 결합 Ambient 모드로 진화하고 있습니다).
  또한 **`mTLS`는 '주문 서비스가 결제 서비스를 호출했다'는 서버 신원만 증명할 뿐, '그 요청의 원래 주인이 고객 철수인가 영희인가'는 알려주지 않습니다.** 만약 결제 서비스가 `order-service`의 `mTLS` 신원만 믿고 아무 계좌나 출금해 주면 주문 서비스가 오염되었을 때 혼란된 대리인(**Confused Deputy**) 공격이 성립하므로, 핵심 자원 접근 시에는 **전송 계층의 `mTLS`(서비스 신원) 위에 애플리케이션 계층의 단기 사용자·트랜잭션 토큰(예: 범위가 축소된 내부 JWT Token Exchange)을 함께 검증**하는 이중 방어가 정석입니다.

```go
package mtls

import (
	"context"
	"crypto/tls"
	"crypto/x509"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"sync"
	"time"
)

type ctxKey string

const callerSPIFFEKey ctxKey = "caller_spiffe_id"

// WorkloadCertReloader는 무중단 단기 인증서(1~24h) 교체를 위해 최신 키쌍을 메모리에 보관합니다.
type WorkloadCertReloader struct {
	mu   sync.RWMutex
	cert *tls.Certificate
}

func NewWorkloadCertReloader(initial tls.Certificate) *WorkloadCertReloader {
	return &WorkloadCertReloader{cert: &initial}
}

func (r *WorkloadCertReloader) Rotate(next tls.Certificate) {
	r.mu.Lock()
	defer r.mu.Unlock()
	r.cert = &next
}

func (r *WorkloadCertReloader) GetCertificate(_ *tls.ClientHelloInfo) (*tls.Certificate, error) {
	r.mu.RLock()
	defer r.mu.RUnlock()
	if r.cert == nil {
		return nil, errors.New("workload certificate not loaded")
	}
	return r.cert, nil
}

// NewSPIFFEMTLSConfig는 클라이언트 인증서 서명 검증에 더해 SPIFFE URI SAN과 단기 수명 상한을 강제합니다.
func NewSPIFFEMTLSConfig(
	clientCAs *x509.CertPool,
	reloader *WorkloadCertReloader,
	allowedSPIFFE map[string]struct{},
	maxCertTTL time.Duration,
) *tls.Config {
	return &tls.Config{
		MinVersion:     tls.VersionTLS13,
		ClientCAs:      clientCAs,
		ClientAuth:     tls.RequireAndVerifyClientCert,
		GetCertificate: reloader.GetCertificate,
		VerifyPeerCertificate: func(_ [][]byte, verifiedChains [][]*x509.Certificate) error {
			if len(verifiedChains) == 0 || len(verifiedChains[0]) == 0 {
				return errors.New("missing verified peer certificate chain")
			}
			leaf := verifiedChains[0][0]

			// 단기 워크로드 인증서 정책(예: 최대 24시간)을 넘어선 장기 인증서 유입을 차단합니다.
			if maxCertTTL > 0 && leaf.NotAfter.Sub(leaf.NotBefore) > maxCertTTL {
				return fmt.Errorf("peer certificate lifetime %v exceeds max %v", leaf.NotAfter.Sub(leaf.NotBefore), maxCertTTL)
			}

			spiffeID, err := extractSingleSPIFFE(leaf)
			if err != nil {
				return err
			}
			if _, ok := allowedSPIFFE[spiffeID]; !ok {
				return fmt.Errorf("unauthorized SPIFFE workload: %s", spiffeID)
			}
			return nil
		},
	}
}

func extractSingleSPIFFE(leaf *x509.Certificate) (string, error) {
	var found string
	for _, u := range leaf.URIs {
		if u.Scheme == "spiffe" {
			if found != "" {
				return "", errors.New("multiple SPIFFE URI SANs are not allowed")
			}
			found = u.String()
		}
	}
	if found == "" {
		return "", errors.New("missing SPIFFE URI SAN in peer certificate")
	}
	return found, nil
}

// SPIFFEContextMiddleware는 mTLS로 검증된 서비스 신원을 컨텍스트에 주입합니다.
// 이후 핸들러는 서비스 신원(mTLS)과 사용자 위임 토큰(User Subject)을 모두 대조해 Confused Deputy를 막습니다.
func SPIFFEContextMiddleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.TLS == nil || len(r.TLS.VerifiedChains) == 0 || len(r.TLS.VerifiedChains[0]) == 0 {
			http.Error(w, "mTLS client identity required", http.StatusUnauthorized)
			return
		}
		spiffeID, err := extractSingleSPIFFE(r.TLS.VerifiedChains[0][0])
		if err != nil || !strings.HasPrefix(spiffeID, "spiffe://") {
			http.Error(w, "invalid workload identity", http.StatusForbidden)
			return
		}
		ctx := context.WithValue(r.Context(), callerSPIFFEKey, spiffeID)
		next.ServeHTTP(w, r.WithContext(ctx))
	})
}

func CallerSPIFFE(ctx context.Context) (string, bool) {
	v, ok := ctx.Value(callerSPIFFEKey).(string)
	return v, ok
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 파드 수가 적고 단일 클라우드 관리형 서비스 위주인 초기 팀은 무거운 서비스 메시부터 도입하기보다 **클라우드 네이티브 워크로드 IAM(장기 액세스 키 전면 제거) + 내부 L7 LB HTTPS 강제 + 최소 권한 보안 그룹**부터 적용하고, 수십 개 마이크로서비스 간 동서 호출 통제가 복잡해지는 시점에 `mTLS` 메시를 도입합니다.
* **면접·실무 함정 (L7 인그레스 TLS 종단 구간의 평문 사각지대):** 외부 클라이언트가 `HTTPS`로 접속하더라도 앞단 L7 로드밸런서(ALB/Nginx)에서 TLS를 종단(Termination)한 뒤 클러스터 내부 파드까지는 평문 `HTTP`로 넘기는 구성이 흔합니다. 금융·의료 규제 환경이나 멀티테넌트 클러스터에서는 같은 물리 노드를 공유하는 다른 파드·네트워크 계층에서의 스니핑과 위장을 막기 위해 인그레스 컨트롤러부터 애플리케이션 파드 끝단까지 다시 암호화하는 **Re-encryption(End-to-End TLS / `mTLS`)**을 구성해야 합니다.

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`ECDHE`(PFS) & PKI 체인** | 매 연결마다 `X25519` 임시 키쌍을 생성·파기해 PFS를 보장하고 `Leaf + Intermediate` Fullchain과 OCSP Stapling으로 신뢰 사슬 검증 | 정적 RSA 키 교환 사용 시 추후 서버 키 유출로 과거 트래픽 일괄 복호화, Leaf 단품 배포 시 백엔드·모바일에서 `x509: unknown authority` 장애 | `ECDHE + AEAD` 강제, `Fullchain` 번들 배포, `cert-manager` 30일 전 자동 갱신, 쿼리스트링에 민감 토큰 금지 |
| **`TLS 1.3` & `0-RTT` Early Data** | `ClientHello`에 `key_share`를 실어 `1-RTT` 연결 수립, 세션 재개 시 PSK 기반 `0-RTT`로 첫 패킷부터 요청 전송 | `0-RTT`로 들어온 `POST /api/transfer` 패킷을 중간 공격자가 복사·재전송해 중복 결제·송금 실행 | `0-RTT`는 부작용 없는 `GET`/`HEAD`/`OPTIONS`만 허용하고 비멱등 요청은 `Early-Data: 1` 검사 후 `425 Too Early` 반환 |
| **Zero-Trust `mTLS` & `SPIFFE`** | 사내망 위치 신뢰를 폐기하고 `RequireAndVerifyClientCert` + X.509 `SAN URI`(`spiffe://...`)로 워크로드 단위 상호 인증 수행 | 사설 VPC 내부 평문 신뢰로 SSRF 1건에 내부 관리자 API로 횡적 이동(Lateral Movement), 장기 인증서 유출 | `1~24h` 단기 인증서 `GetCertificate` 무중단 회전 + `VerifyPeerCertificate`에서 수명 상한·`SPIFFE ID` 허용 목록 검증 |
| **동적 시크릿 & 이중 전파** | 워크로드 OIDC 토큰으로 Vault/IAM 단기 `Lease` 발급, 서비스 신원(`mTLS`) 위에 축소된 사용자 토큰을 함께 전달 | 정적 `.env` 비밀번호 유출 시 전체 재배포 필요, 결제 API가 `order-service`의 `mTLS`만 믿고 타인 계좌 출금(`Confused Deputy`) | 워크로드 IAM `Lease` 직권 취소(`Revoke`) + L7 종단 이후 `End-to-End mTLS` + 서비스 신원과 사용자 주체 이중 검증 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `HTTPS`와 `TLS 1.3`을 적용했는데 왜 `0-RTT` Early Data 경로에서 중복 결제 사고가 날 수 있나요?**
>   **A.** `TLS 1.3 0-RTT`는 서버의 신선한 난수가 섞이기 전 첫 `ClientHello` 패킷에 PSK로 암호화한 요청을 함께 실어 보내므로 공격자가 패킷 바이트를 복사해 재전송(Replay)해도 서버가 적법한 요청으로 수락하기 때문이며, 따라서 비멱등 변경 요청은 `0-RTT`를 차단하거나 `425 Too Early`로 정식 `1-RTT` 완료 후 재전송하게 해야 합니다.
> * **Q. 데스크톱 브라우저에서는 잘 열리는 HTTPS API가 왜 Go 서버나 Node.js 클라이언트에서만 인증서 검증 실패를 일으키나요?**
>   **A.** 서버가 핸드셰이크 시 중간 인증서(`Intermediate CA`)를 빠뜨린 채 `Leaf` 인증서 단품만 내려보내면 중간 인증서를 이미 캐싱해 둔 브라우저는 검증에 성공하지만 캐시가 없는 서버·모바일 클라이언트는 `Root CA`까지의 신뢰 사슬을 잇지 못하기 때문이며, 항상 `Leaf + Intermediate` Fullchain을 함께 배포해야 합니다.
> * **Q. 마이크로서비스 간 `mTLS`를 전면 적용했는데도 왜 내부 결제 API가 `Confused Deputy` 공격을 당할 수 있나요?**
>   **A.** `mTLS`는 '호출한 워크로드가 정상 `order-service` 파드인가'라는 서비스 신원만 검증할 뿐 '원래 요청 주체인 특정 사용자의 권한'까지는 보증하지 못하므로, `mTLS` 전송 보안 위에 축소된 범위의 내부 사용자 JWT나 트랜잭션 토큰을 함께 검증해야 합니다.

---

## 구획 6. `OAuth 2.1 + PKCE` · `OIDC` · Passkey와 `RBAC` · `ABAC` · Zanzibar `ReBAC`(`Zookie`) (`9.3 → 10.0`)

<a id="oauth21-pkce-oidc-and-passkey"></a>
### `9.3` `OAuth 2.1 + PKCE(S256)` · Refresh Token 재사용 탐지, `OIDC` 클레임 검증, WebAuthn Passkey 피싱 저항 원리

소셜 로그인을 붙이면서 `OAuth 2.0`과 `OIDC`의 차이를 모른 채 클라이언트가 받은 `Access Token` 문자열만 백엔드에 던져 로그인 세션을 발급하면, 공격자가 완전히 다른 악성 앱에서 발급받은 같은 사용자의 `Access Token`을 내 서비스에 밀어 넣어 타인 계정으로 로그인하는 **토큰 치환 공격**에 뚫립니다. 또한 장기 세션을 유지하는 `Refresh Token`에 회전과 재사용 탐지를 빠뜨리면 탈취된 토큰 하나로 공격자와 정상 사용자가 동시에 세션을 영구 유지하는 사각지대가 생깁니다.

* **1. `OAuth 2.1` 표준 흐름 — Authorization Code + `PKCE`(`S256`) 강제:**
  과거 브라우저 URL 해시(`#access_token=...`)로 토큰을 바로 내려주던 **Implicit Flow**는 브라우저 히스토리·리퍼러·XSS 노출 위험 때문에 **`OAuth 2.1` 명세에서 제거**되었습니다. 현재는 모바일·SPA(Public Client)뿐 아니라 백엔드 웹 서버(Confidential Client)까지 모든 클라이언트가 **Authorization Code + `PKCE`(Proof Key for Code Exchange, RFC 7636)**를 사용하는 것으로 통합되었습니다.
  * **동작 원리:** 클라이언트가 로그인 시작 시 고엔트로피 난수 비밀값인 **`code_verifier`**를 메모리에 생성하고, 이를 단방향 해싱한 **`code_challenge = BASE64URL(SHA256(code_verifier))`**만 인가 서버로 먼저 보냅니다. 브라우저 리다이렉트 과정에서 악성 앱이나 확장 프로그램이 일회용 인가 코드(`code`)를 가로채더라도, 뒷단 토큰 교환(`POST /token`) 시 원본 **`code_verifier`**를 함께 제출해 상수 시간 해시 일치 여부를 통과하지 못하면 토큰 발급이 즉시 거부됩니다(동시에 CSRF성 세션 고정 공격을 막기 위한 `state` 파라미터 검증도 함께 수행합니다).

* **2. `Refresh Token` 회전(Rotation) 및 재사용 탐지(Reuse Detection) 계보 회수:**
  `OAuth 2.1`에서는 브라우저·모바일처럼 비밀키를 안전하게 보관하기 어려운 클라이언트용 `Refresh Token`을 반드시 **1회용 회전 토큰**으로 운용하거나 발신자 제약(`DPoP`/`mTLS`)을 걸도록 권고합니다.
  * 로그인 시 최초 `Refresh Token`에 고유 계보 식별자(`FamilyID`)를 부여하고, 갱신 요청(`grant_type=refresh_token`)마다 기존 토큰을 `Used=true`로 소모한 뒤 새 토큰을 같은 `FamilyID`로 발급합니다.
  * 만약 공격자가 탈취해 둔 옛 `Refresh Token`으로 재발급을 시도하거나, 공격자가 먼저 회전시켜 버린 뒤 정상 클라이언트가 직전 토큰으로 다시 갱신을 요청해 **이미 `Used=true`인 토큰이 재제출되면 서버는 즉시 토큰 유출로 판단하고 해당 `FamilyID` 전체 세션을 일괄 폐기(Revoke)**해 재인증을 강제합니다.

* **3. `OIDC`(인증)와 `OAuth`(인가) 토큰의 엄격한 수신자(`aud`) 분리 + Passkey(`WebAuthn`):**
  * **`ID Token` (OIDC — 인증용 신분증):** *"지금 로그인한 사람이 누구인가?"*를 **클라이언트 앱(`aud = 내 앱의 client_id`)**에 알려주기 위해 발급되는 서명된 JWT입니다. 반드시 서명(JWKS 공개키)과 허용 알고리즘(`alg` 고정), 발급자(`iss`), **수신자(`aud`가 정확히 내 `client_id`와 일치하는지)**, 만료 시각(`exp`), 재전송 방지용 `nonce`를 모두 검증해야 하며, **외부 API 호출용 Bearer 헤더에 실어 보내지 않습니다.**
  * **`Access Token` (OAuth — 인가용 출입증):** *"이 앱이 리소스 API에서 무엇을 할 수 있는가?"*를 **리소스 서버(`aud = https://api.example.com`)**에 증명하는 토큰입니다. 클라이언트는 이 토큰의 내부 포맷을 파싱하려 해서는 안 되며(불투명 문자열로 취급), 리소스 API 서버가 수신자(`aud`)와 권한 범위(`scope`)를 검증합니다.
  * **Passkey (`FIDO2 / WebAuthn` — 피싱 저항 인증):** 사용자가 공격자가 만든 가짜 피싱 사이트(`paypa1-login.com`)에 속아 비밀번호와 실시간 6자리 OTP 번호까지 직접 입력하면 기존 MFA는 그대로 뚫립니다. 반면 **Passkey**는 사용자 기기 보안 칩(Secure Enclave / TPM) 내부에서 도메인별로 생성된 비대칭 개인키를 사용하며, 서명 시 **브라우저·OS가 현재 실제 접속 중인 도메인(`rpId`)을 서명 대상 데이터(`clientDataJSON`의 `origin`)에 강제로 포함**시킵니다. 사용자가 아무리 속아서 지문을 찍어도 가짜 도메인에서는 원래 사이트용 개인키가 선택되지도 않고 서명도 일치하지 않아 실시간 중계 피싱(AiTM)이 구조적으로 무력화됩니다.

* **4. 브라우저 SPA 토큰 보관 전략 (`BFF` 패턴):**
  `localStorage`에 토큰을 넣으면 XSS 한 줄에 모든 토큰이 탈취되고, 메모리에만 두면 새로고침 시 세션이 끊깁니다. 그래서 현대 보안 표준은 브라우저에는 토큰 값 자체를 직접 노출하지 않고, 얇은 백엔드 프록시인 **BFF(Backend-For-Frontend)**가 인가 서버와 `OAuth 2.1 + PKCE` 교환을 대행한 뒤 브라우저와는 `HttpOnly + Secure + SameSite=Lax` 세션 쿠키로만 통신하는 구조로 수렴하고 있습니다([nodejs-nestjs.md](../../web/nodejs-nestjs.md) `§5.3`의 쿠키 하드닝과 직결되며, [react-nextjs.md](../../web/react-nextjs.md)의 프론트엔드 인증 경계와 맞물립니다).

```go
package oauth21

import (
	"crypto/rand"
	"crypto/sha256"
	"crypto/subtle"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"fmt"
	"sync"
	"time"
)

// GeneratePKCEPair는 RFC 7636 규격(43~128자)을 만족하는 code_verifier와 S256 code_challenge를 생성합니다.
func GeneratePKCEPair() (codeVerifier, codeChallenge string, err error) {
	buf := make([]byte, 32) // 32B 난수 -> 패딩 없는 Base64URL 인코딩 시 43자
	if _, err := rand.Read(buf); err != nil {
		return "", "", err
	}
	codeVerifier = base64.RawURLEncoding.EncodeToString(buf)
	sum := sha256.Sum256([]byte(codeVerifier))
	codeChallenge = base64.RawURLEncoding.EncodeToString(sum[:])
	return codeVerifier, codeChallenge, nil
}

// VerifyPKCES256은 인가 서버가 토큰 교환 단계에서 code_verifier를 상수 시간으로 대조합니다.
func VerifyPKCES256(receivedVerifier, storedChallenge string) bool {
	if len(receivedVerifier) < 43 || len(receivedVerifier) > 128 {
		return false
	}
	sum := sha256.Sum256([]byte(receivedVerifier))
	computed := base64.RawURLEncoding.EncodeToString(sum[:])
	return subtle.ConstantTimeCompare([]byte(computed), []byte(storedChallenge)) == 1
}

// RefreshRecord는 단일 Refresh Token과 소속 패밀리 계보를 추적합니다.
type RefreshRecord struct {
	TokenHash string
	FamilyID  string
	UserID    string
	Used      bool
	ExpiresAt time.Time
}

// RefreshTokenStore는 회전(Rotation) 및 재사용 탐지(Reuse Detection) 기반 패밀리 회수를 수행합니다.
type RefreshTokenStore struct {
	mu              sync.Mutex
	records         map[string]*RefreshRecord
	revokedFamilies map[string]bool
}

func NewRefreshTokenStore() *RefreshTokenStore {
	return &RefreshTokenStore{
		records:         make(map[string]*RefreshRecord),
		revokedFamilies: make(map[string]bool),
	}
}

func hashToken(raw string) string {
	sum := sha256.Sum256([]byte(raw))
	return hex.EncodeToString(sum[:])
}

func newRandomToken() (string, error) {
	b := make([]byte, 32)
	if _, err := rand.Read(b); err != nil {
		return "", err
	}
	return base64.RawURLEncoding.EncodeToString(b), nil
}

// IssueInitial은 로그인 직후 새 패밀리 ID를 갖는 최초 Refresh Token을 발급합니다.
func (s *RefreshTokenStore) IssueInitial(userID, familyID string, ttl time.Duration, now time.Time) (string, error) {
	raw, err := newRandomToken()
	if err != nil {
		return "", err
	}
	h := hashToken(raw)

	s.mu.Lock()
	defer s.mu.Unlock()
	s.records[h] = &RefreshRecord{
		TokenHash: h,
		FamilyID:  familyID,
		UserID:    userID,
		ExpiresAt: now.Add(ttl),
	}
	return raw, nil
}

var (
	ErrRefreshTokenReused   = errors.New("refresh token reuse detected: entire token family revoked")
	ErrRefreshTokenInvalid  = errors.New("invalid or expired refresh token")
	ErrRefreshFamilyRevoked = errors.New("token family already revoked")
)

// Rotate는 1회용 Refresh Token을 새 토큰으로 교체하고, 이미 사용된 토큰 재제출 시 패밀리 전체를 폐기합니다.
func (s *RefreshTokenStore) Rotate(presentedRaw string, ttl time.Duration, now time.Time) (newRaw, userID string, err error) {
	h := hashToken(presentedRaw)

	s.mu.Lock()
	defer s.mu.Unlock()

	rec, ok := s.records[h]
	if !ok {
		return "", "", ErrRefreshTokenInvalid
	}
	if s.revokedFamilies[rec.FamilyID] {
		return "", "", ErrRefreshFamilyRevoked
	}
	// 이미 회전 소모된 토큰이 다시 들어오면 탈취·재전송 사고로 간주하고 동일 FamilyID 세션을 전부 무효화합니다.
	if rec.Used {
		s.revokedFamilies[rec.FamilyID] = true
		return "", "", ErrRefreshTokenReused
	}
	if now.After(rec.ExpiresAt) {
		return "", "", ErrRefreshTokenInvalid
	}

	nextRaw, err := newRandomToken()
	if err != nil {
		return "", "", err
	}
	rec.Used = true
	nextHash := hashToken(nextRaw)
	s.records[nextHash] = &RefreshRecord{
		TokenHash: nextHash,
		FamilyID:  rec.FamilyID,
		UserID:    rec.UserID,
		ExpiresAt: now.Add(ttl),
	}
	return nextRaw, rec.UserID, nil
}

// IDTokenHeaderAndClaims는 OIDC ID Token의 서명 알고리즘과 핵심 클레임 검증 대상 모델입니다.
type IDTokenHeaderAndClaims struct {
	Alg      string
	Issuer   string
	Audience string
	Subject  string
	Nonce    string
	Exp      time.Time
}

// ValidateOIDCClaims는 알고리즘 혼동(alg=none/HS256) 및 타 서비스용 토큰 치환(aud 누락)을 차단합니다.
func ValidateOIDCClaims(
	tok IDTokenHeaderAndClaims,
	allowedAlg string,
	expectedIssuer string,
	expectedClientID string,
	expectedNonce string,
	now time.Time,
) error {
	if tok.Alg == "" || tok.Alg != allowedAlg {
		return fmt.Errorf("disallowed JWT algorithm: %q (want %q)", tok.Alg, allowedAlg)
	}
	if tok.Issuer != expectedIssuer {
		return errors.New("unexpected OIDC issuer")
	}
	if tok.Audience != expectedClientID {
		return errors.New("OIDC aud claim mismatch: token substitution blocked")
	}
	if tok.Subject == "" {
		return errors.New("empty subject")
	}
	if !now.Before(tok.Exp) {
		return errors.New("ID token expired")
	}
	if subtle.ConstantTimeCompare([]byte(tok.Nonce), []byte(expectedNonce)) != 1 {
		return errors.New("OIDC nonce mismatch")
	}
	return nil
}
```

---

<a id="rbac-abac-and-zanzibar-rebac-zookie"></a>
### `10.0` `RBAC`/`ABAC` 한계와 Zanzibar식 그래프 인가(`ReBAC` Relation Tuple · New Enemy 문제 차단 스냅샷 토큰 `Zookie`) 인가 엔진 구현

인증을 통과한 뒤 권한을 검사하는 인가(Authorization) 계층에서 전통적인 역할 기반(`ADMIN`, `MEMBER`) 모델만 고집하면, 구글 드라이브나 노션처럼 *"상위 폴더 편집자는 하위 문서도 볼 수 있되 특정 비공개 문서는 제외한다"*는 요구사항 앞에서 역할 조합이 수만 개로 폭발합니다.

* **인가(Authorization) 아키텍처의 3단계 진화 (`RBAC → ABAC → ReBAC`):**

| 인가 모델 | 권한 판정 질문 | 강점 | 구조적 한계 및 전환 시점 |
| :--- | :--- | :--- | :--- |
| **`RBAC`** *(역할 기반)* | *"주체가 `BILLING_ADMIN` 역할을 가졌는가?"* | 구조가 직관적이며 권한 감사·온보딩 관리가 단순합니다 (백오피스 기본 표준). | 리소스 인스턴스별 예외 권한이나 계층 상속이 들어가는 순간 `ROLE_PROJECT_42_EDITOR` 같은 **역할 폭발(Role Explosion)**이 발생합니다. |
| **`ABAC`** *(속성 기반 — OPA/Cedar)* | *"주체의 부서 == 문서의 부서 AND 요청 시각이 업무 시간 내이며 기기가 사내 보안 단말인가?"* | 사용자·리소스·환경의 동적 속성을 조합해 코드 수정 없이 세밀한 정책 표현이 가능합니다. | *"특정 문서에 현재 접근 가능한 전체 사용자 목록을 뽑아라"* 같은 **역방향 조회(Reverse Index Lookup)**가 매우 비효율적입니다. |
| **`ReBAC`** *(관계 기반 — Google Zanzibar)* | *"사용자 `alice`로부터 대상 `doc:spec`의 `viewer`에 도달하는 유효한 관계 그래프 경로가 존재하는가?"* | 폴더→하위 폴더→문서 계층 상속, 조직 그룹 중첩, 개별 공유를 **`(객체, 관계, 주체)` 단일 튜플 그래프**로 일관되게 해결합니다. | 관계 튜플 변경과 원본 DB 간의 정합성 동기화(New Enemy 문제 방어용 스냅샷 토큰 `Zookie` 활용) 설계가 필요합니다. |

* **ReBAC 분산 캐시와 새 적(New Enemy) 정합성 트레이드오프:**
  앨리스가 비공개 문서에서 밥의 접근 권한을 먼저 박탈(`T1`)한 직후 문서에 기밀 내용을 기록(`T2`)했는데, 권한 서버의 읽기 레플리카·캐시 지연([04-distributed-and-verification.md](./04-distributed-and-verification.md#replication-lag-anomalies-and-lsn-pinning)의 복제 지연과 선형성 트레이드오프) 때문에 밥의 조회 요청이 최신 문서 본문(`T2`)을 읽으면서 권한 판정만 `T1` 이전의 옛 스냅샷으로 통과시켜 기밀이 유출되는 현상을 **New Enemy 문제**라 부릅니다. 이를 막기 위해 문서 수정 시점의 인과 스냅샷 토큰(`Zookie` — 단조 증가 논리·물리 시계 HLC·LSN 원리)을 문서 행에 함께 저장하고, 권한 엔진에게 **"최소 이 스냅샷 버전 이상으로 최신화된 상태에서만 인가 판정을 내려라"**고 강제해야 합니다.

아래 Go 구현체는 `sync.RWMutex`로 동시 읽기·쓰기를 제어하고, `Zookie` 스냅샷 버전으로 New Enemy 문제를 차단하며, `context.Context` 취소와 `visited` 집합·최대 탐색 깊이(`12`)로 순환 그룹 참조 무한 루프를 방어하는 Zanzibar 계열 `ReBAC` 그래프 인가 엔진입니다.

```go
package rebac

import (
	"context"
	"errors"
	"strings"
	"sync"
)

// Zookie는 관계 튜플 변경 시점의 단조 증가 인과 스냅샷 버전입니다.
// 권한 회수 직후 문서 갱신 시 캐시 지연으로 옛 권한이 읽히는 New Enemy 문제를 차단합니다.
type Zookie uint64

// RelationTuple은 Zanzibar식 (객체, 관계, 주체) 간선 모델입니다.
// 예: (Object="doc:roadmap", Relation="parent", Subject="folder:eng")
// 예: (Object="folder:eng",  Relation="viewer", Subject="group:backend#member")
// 예: (Object="group:backend", Relation="member", Subject="user:kim")
type RelationTuple struct {
	Object   string
	Relation string
	Subject  string
}

var ErrStaleSnapshot = errors.New("rebac replica revision is behind required zookie")

type Engine struct {
	mu        sync.RWMutex
	revision  Zookie
	tuples    []RelationTuple
	impliedBy map[string][]string
	maxDepth  int
}

func NewEngine() *Engine {
	return &Engine{
		impliedBy: map[string][]string{
			"viewer": {"editor", "owner"},
			"editor": {"owner"},
		},
		maxDepth: 12,
	}
}

// WriteTuple은 새 관계 튜플을 추가하고 상승한 인과 스냅샷 토큰(Zookie)을 반환합니다.
func (e *Engine) WriteTuple(t RelationTuple) Zookie {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.tuples = append(e.tuples, t)
	e.revision++
	return e.revision
}

// DeleteTuple은 기존 관계 튜플을 제거하고 상승한 Zookie를 반환합니다.
func (e *Engine) DeleteTuple(target RelationTuple) Zookie {
	e.mu.Lock()
	defer e.mu.Unlock()
	filtered := e.tuples[:0]
	for _, t := range e.tuples {
		if t != target {
			filtered = append(filtered, t)
		}
	}
	e.tuples = filtered
	e.revision++
	return e.revision
}

// Check는 최소 minZookie 이상의 최신 스냅샷 상태에서만 인가 그래프 탐색을 수행합니다.
func (e *Engine) Check(ctx context.Context, targetObj, requiredRel, actorUser string, minZookie Zookie) (bool, Zookie, error) {
	if err := ctx.Err(); err != nil {
		return false, 0, err
	}

	e.mu.RLock()
	defer e.mu.RUnlock()

	// New Enemy 방어: 현재 복제본/캐시 스냅샷이 문서에 기록된 minZookie보다 뒤처져 있으면 판정을 거부합니다.
	if e.revision < minZookie {
		return false, e.revision, ErrStaleSnapshot
	}

	visited := make(map[string]struct{})
	allowed, err := e.search(ctx, targetObj, requiredRel, actorUser, visited, 0)
	return allowed, e.revision, err
}

func (e *Engine) search(
	ctx context.Context,
	obj, rel, actor string,
	visited map[string]struct{},
	depth int,
) (bool, error) {
	if err := ctx.Err(); err != nil {
		return false, err
	}
	// 순환 그룹 참조로 인한 무한 재귀를 차단하기 위해 최대 깊이와 방문 상태를 함께 검사합니다.
	stateKey := obj + "#" + rel
	if depth > e.maxDepth {
		return false, nil
	}
	if _, seen := visited[stateKey]; seen {
		return false, nil
	}
	visited[stateKey] = struct{}{}

	// 1. 직접 매칭 및 Userset 간접 그룹 확장 검사(예: group:backend#member)
	for _, t := range e.tuples {
		if t.Object != obj || t.Relation != rel {
			continue
		}
		if t.Subject == actor {
			return true, nil
		}
		if subObj, subRel, hasUserset := strings.Cut(t.Subject, "#"); hasUserset {
			ok, err := e.search(ctx, subObj, subRel, actor, visited, depth+1)
			if err != nil {
				return false, err
			}
			if ok {
				return true, nil
			}
		}
	}

	// 2. 동일 객체 내 상위 역할 상속 검사(viewer 요구 시 editor/owner 보유 여부 확인)
	for _, higherRel := range e.impliedBy[rel] {
		ok, err := e.search(ctx, obj, higherRel, actor, visited, depth+1)
		if err != nil {
			return false, err
		}
		if ok {
			return true, nil
		}
	}

	// 3. 부모 폴더(parent) 계층 상속 검사
	for _, t := range e.tuples {
		if t.Object == obj && t.Relation == "parent" {
			ok, err := e.search(ctx, t.Subject, rel, actor, visited, depth+1)
			if err != nil {
				return false, err
			}
			if ok {
				return true, nil
			}
		}
	}

	return false, nil
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 사내 관리자 툴이나 권한 구조가 고정된 일반 커머스·핀테크 서비스는 **단순 명료한 `RBAC` + 리소스 소유자(`owner_id == currentUser.ID`) 필드 검사**만으로 충분하며 섣불리 별도 ReBAC 인프라를 띄우지 않습니다. 조직·팀·폴더·문서 단위의 다단계 공유와 외부 게스트 초대가 핵심 도메인인 B2B SaaS·협업 플랫폼을 설계할 때 **OpenFGA / SpiceDB 같은 Zanzibar 계열 `ReBAC` 모델**을 채택합니다.
* **면접·실무 함정 (JWT 검증 시 `alg` 헤더 신뢰 및 `aud` 검증 누락):**
  1. 토큰 검증 라이브러리를 직접 감쌀 때 토큰 헤더에 적힌 알고리즘(`alg`)을 그대로 믿으면 공격자가 비대칭 공개키 문자열을 대칭 `HS256` 비밀키처럼 악용해 위조 서명을 통과시키는 알고리즘 혼동 취약점이 발생하므로, 검증 코드에는 반드시 서버가 허용하는 단일 알고리즘(`EdDSA` 또는 `RS256`)을 명시적으로 고정해야 합니다.
  2. 마이크로서비스 여러 개가 같은 사내 IdP(Keycloak, Auth0 등)를 공유할 때 서명과 만료 시각만 검사하고 **`aud`(Audience) 클레임 검사를 빼먹으면**, 권한이 낮은 알림 서비스용으로 발급된 Access Token을 들고 핵심 정산 API를 그대로 통과할 수 있으므로 리소스 서버마다 고유 `aud` 검증을 강제해야 합니다.

앞선 [01-hardware-and-kernel.md](./01-hardware-and-kernel.md)의 CPU `64B` 캐시 라인과 커널 가상메모리에서 출발한 물리적 제약은, [02-storage-and-data-pipelines.md](./02-storage-and-data-pipelines.md#wal-and-buffer-pool)의 순차 로그·스냅샷 격리, [03-network-and-caching.md](./03-network-and-caching.md)의 전송 윈도우·다계층 캐시, [04-distributed-and-verification.md](./04-distributed-and-verification.md#replication-lag-anomalies-and-lsn-pinning)의 시계 불확실성·정족수 합의를 거쳐 본 문서의 샌드박스 격리, 암호학적 신원 증명, 관계 그래프 인가(`10.0절`)까지 하나의 연속된 인과 사슬로 이어집니다. 상위 프레임워크나 클라우드 관리형 서비스가 추상화 뒤로 감춘 블랙박스에서 예기치 못한 지연과 정합성·보안 장애가 발생할 때, 이 계층별 의존 사슬을 거슬러 내려가 어느 불변식이 깨졌는지 짚어내는 역량이 시스템 엔지니어링의 핵심입니다.

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`OAuth 2.1 + PKCE(S256)`** | Implicit Flow를 제거하고 `code_verifier` → `BASE64URL(SHA256)` 해시 바인딩 + `state`로 인가 코드 가로채기 차단 | 브라우저 해시·히스토리·`Referer`를 통한 토큰 유출, 중간 가로챈 `code`로 타 클라이언트 토큰 교환 | 모든 클라이언트에 `PKCE(S256)` 강제 + 상수 시간(`subtle.ConstantTimeCompare`) 검증 + SPA는 `BFF` + `HttpOnly` 쿠키 사용 |
| **Refresh Token 회전 & `OIDC`/`Passkey`** | 1회용 RT 회전 및 `FamilyID` 추적, `ID Token`(`aud=client_id`)과 `Access Token`(`aud=API`) 분리, 기기 보안칩 `rpId` 서명 | 탈취된 RT 재사용 방치로 영구 세션 유지, JWT `alg` 혼동·`aud` 누락 토큰 치환, 실시간 중계 피싱(AiTM) | 이미 소모된 RT 재제출 시 동일 `FamilyID` 전체 회수, 허용 `alg`·`iss`·`aud`·`nonce` 고정 검증, WebAuthn Passkey 도입 |
| **`RBAC` → `ABAC` → `ReBAC` (`Zookie`)** | `(객체, 관계, 주체)` 튜플 그래프 탐색(Userset·역할 상속·`parent` 계층) 및 인과 스냅샷 토큰 `Zookie` 동기화 | 폴더 예외 공유 시 `RBAC` 역할 폭발, `ABAC` 역방향 조회 지연, 레플리카 지연으로 권한 박탈 직후 비밀 노출(`New Enemy`) | 고정 권한은 `RBAC`, 계층 공유는 `ReBAC` + 순환 방어(`visited`, 깊이 상한) + `e.revision >= minZookie` 강제 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `OAuth 2.0` 소셜 로그인 연동 시 클라이언트가 넘겨준 `Access Token`만으로 백엔드 로그인 세션을 바로 발급하면 왜 위험한가요?**
>   **A.** `Access Token`은 리소스 API 접근 권한용 토큰이라 내 서비스(`client_id`) 전용 `aud` 보증이 없을 수 있어 공격자가 타사 앱에서 발급받은 같은 사용자의 토큰을 밀어 넣는 토큰 치환 공격에 뚫리므로, 인증에는 반드시 `alg`·`iss`·`aud`·`nonce`를 검증한 `OIDC ID Token`이나 백엔드 직접 `PKCE` 코드 교환을 사용해야 합니다.
> * **Q. 비밀번호와 6자리 SMS/TOTP OTP까지 적용했는데도 왜 최신 피싱 공격(AiTM)을 막지 못하며, Passkey는 어떻게 이를 해결하나요?**
>   **A.** 기존 OTP는 사용자가 가짜 중계 프록시 사이트에 직접 입력하면 공격자가 실시간으로 정상 서버에 대리 로그인해 세션을 탈취할 수 있지만, Passkey(`WebAuthn`)는 기기 보안 칩이 실제 접속 도메인(`rpId`·`origin`)을 서명 데이터에 강제 포함하므로 가짜 도메인에서는 올바른 서명 자체가 생성되지 않습니다.
> * **Q. `ReBAC` 권한 모델에서 사용자의 접근 권한을 회수한 직후 오히려 새 비밀 데이터가 노출되는 `New Enemy` 문제는 어떻게 막나요?**
>   **A.** 권한 회수(`T1`)와 문서 수정(`T2`) 사이에 읽기 레플리카·캐시 지연이 겹쳐 옛 권한 스냅샷으로 최신 본문을 읽는 것이 원인이므로, 문서 갱신 시 인과 스냅샷 토큰(`Zookie`)을 함께 기록해 두고 권한 엔진이 최소 그 토큰 버전 이상으로 동기화된 상태에서만 판정을 내리도록 강제합니다.

---

## 부록 A. 샌드박스 격리 · 암호/키 수명 · Zero-Trust 인증/인가 감사 치트시트

<a id="appendix-security-audit-checklist"></a>
### A.1 계층별 프로덕션 보안 감사 체크리스트

1. **실행 격리 및 샌드박스 감사 (Part 1: 구획 1~2)**

| 점검 항목 | 취약 징후 (Red Flag) | 프로덕션 하드닝 기준 |
| :--- | :--- | :--- |
| **컨테이너 권한 모델** | `privileged: true`, `root(UID 0)` 실행, `CAP_SYS_ADMIN`·`CAP_NET_RAW` 유지 | `non-root` UID, `CAP_DROP=ALL`, `no_new_privs` 설정 및 쓰기 경로 외 `read-only rootfs` 강제 |
| **시스템 콜·자원 경계** | 기본 무제한 `seccomp` 비활성화, `cgroup` 메모리/PID 상한 미설정 | 최소 허용 목록 기반 `seccomp-bpf` 필터 적용, `cgroup v2` 메모리·CPU·`pids.max` 격리 |
| **다중 테넌트·비신뢰 코드** | 공유 커널 컨테이너 위에서 임의 사용자 코드·플러그인 직접 실행 | 커널 취약점 노출면 축소를 위해 microVM(Firecracker 등) 또는 WebAssembly(WASI) 샌드박스 경계 분리 |

2. **데이터 암호화 및 키 수명주기 감사 (Part 2: 구획 3~4)**

| 점검 항목 | 취약 징후 (Red Flag) | 프로덕션 하드닝 기준 |
| :--- | :--- | :--- |
| **인증 암호(`AEAD`) 운용** | `AES-CBC`/`ECB` 사용, 고정·카운터 충돌 `Nonce`, `AAD` 미바인딩 | `AES-256-GCM`(`12B` 유일 Nonce + `16B` 태그) 또는 `XChaCha20-Poly1305` 사용 및 행 ID `AAD` 결합 |
| **비밀번호 저장 및 색인** | 빠른 해시(`SHA-256` 단발) 저장, 암호화 컬럼 직접 검색용 평문 복제 | 메모리 경화 KDF(`Argon2id`) + 개별 솔트 적용, 동등 검색은 별도 키 기반 `HMAC` 블라인드 인덱스로 분리 |
| **봉투 암호화(`KEK`/`DEK`)** | `.env` 정적 마스터 키 하드코딩, 과거 `KEK` 즉시 영구 삭제 | HSM/KMS 내부 `KEK` 비반출, 단기 TTL·횟수 상한 `DEK` 캐시 후 메모리 소거, `KEK` 삭제 유예 `7~30일` 유지 |

3. **전송 · 워크로드 신원 · 위임 인증/인가 감사 (Part 3: 구획 5~6)**

| 점검 항목 | 취약 징후 (Red Flag) | 프로덕션 하드닝 기준 |
| :--- | :--- | :--- |
| **전송 암호화(`TLS 1.3`)** | `TLS 1.0/1.1` 또는 정적 RSA 허용, `Leaf` 단품 배포, `0-RTT` POST 허용 | `TLS 1.3`(및 엄격 제한 `TLS 1.2`) + `Fullchain` + `0-RTT` 비멱등 `425 Too Early` 차단 |
| **내부망 `mTLS`·워크로드 신원** | VPC 내부 평문 HTTP 신뢰, L7 종단 후 평문 전달, 정적 `.env` DB 비밀번호 | `SPIFFE SAN` + 단기 인증서(`1~24h`) `mTLS` Re-encryption, 동적 IAM `Lease` 및 사용자 토큰 이중 검증 |
| **현대 인증·그래프 인가** | Implicit Flow, SPA `localStorage` JWT 저장, JWT `aud` 미검증, 캐시 무시 `ReBAC` | `OAuth 2.1 + PKCE(S256)` + `BFF` 쿠키, RT `FamilyID` 재사용 회수, `OIDC` 클레임 고정, `Zookie` 버전 검사 |

<a id="appendix-credential-lifecycle-matrix"></a>
### A.2 자격 증명 · 암호 키 권장 수명 및 폐기 매트릭스

| 자격 증명 / 키 종류 | 권장 수명 (TTL) | 회전·폐기 메커니즘 | 유출 시 폭발 반경 통제 |
| :--- | :--- | :--- | :--- |
| **`ECDHE` 임시 키쌍 (`X25519`)** | **단일 연결 핸드셰이크** | 세션 키 파생 즉시 RAM에서 소멸 | 정적 서버 키가 훗날 유출되어도 과거 트래픽 복호화 불가 (PFS) |
| **`TLS 1.3` 세션 티켓 (`PSK`)** | **수 시간 ~ 24시간** | 티켓 암호화 키(STE) 자동 순환 및 `0-RTT` 비멱등 차단 | 티켓 키 유출 시 해당 수명 창 내의 세션 재개 트래픽만 제한 |
| **워크로드 `mTLS` 인증서 (`SPIFFE`)** | **1시간 ~ 24시간** | `GetCertificate` 콜백 또는 SDS 소켓으로 무중단 메모리 교체 | CRL/OCSP 없이도 수 시간 내 자동 만료 + 허용 목록 즉시 제외 |
| **`OIDC ID Token` / `Access Token`** | **5분 ~ 15분** | 단기 만료 유지 및 `aud`·`scope` 최소 권한 스코핑 | 서명 검증 생략 없이 단기 만료로 탈취 토큰 유효 창 최소화 |
| **`OAuth 2.1 Refresh Token`** | **수일 ~ 수주** *(회전)* | 매 갱신 1회용 교체 및 `FamilyID` 계보 추적 | 소모된 토큰 재제출 탐지 시 해당 패밀리 세션 전체 즉시 회수 |
| **로컬 `DEK` 캐시** | **1분 ~ 5분** *(또는 횟수 상한)* | 메모리 내 `[]byte` 유지 후 만료 시 제로화 | KMS 호출 지연 완화와 메모리 덤프 노출 시간 축소 균형 |
| **KMS `KEK` 마스터 키** | **1년** *(또는 규정 주기)* | 키 버전(`v1 → v2`) 순환 및 삭제 유예 `7~30일` 감시 | HSM 외부 반출 차단 및 구버전 복호화 경로 보존으로 데이터 유실 방지 |

<a id="appendix-incident-response-playbook"></a>
### A.3 고위험 인시던트 60초 초기 대응 플레이북

1. **워크로드 침해 / SSRF 의심 시:** 침해 파드의 클라우드 IAM/Vault 동적 `Lease`를 즉시 `Revoke`하고, `mTLS` 허용 목록(`allowedSPIFFE`)에서 해당 워크로드 ID를 제거해 횡적 이동을 차단합니다.
2. **Refresh Token 재사용 경보 발생 시:** `ErrRefreshTokenReused` 로그에 기록된 `FamilyID`와 `UserID`의 모든 활성 세션을 즉시 무효화하고, 사용자에게 Passkey/MFA 재인증을 요구합니다.
3. **인증서 체인 장애 또는 `KEK` 키 유출 의심 시:** 인증서 누락 장애는 즉시 `Leaf + Intermediate` Fullchain 재배포로 복구하며, `KEK` 유출 의심 시에는 새 `KEK` 버전을 활성화해 신규·기존 `DEK` 재래핑(Re-wrap)을 수행한 뒤 액세스 감사를 진행합니다.
4. **권한 회수 직후 `ReBAC` 캐시 지연 의심 시:** 문서 수정 트랜잭션이 반환한 최신 `Zookie`를 조회 요청의 `minZookie`로 전달하고, 복제본이 따라잡지 못한 경우 `ErrStaleSnapshot`을 반환해 프라이머리 스토어 조회로 승격합니다.
