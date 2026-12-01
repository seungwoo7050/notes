# Go 인터뷰·실무 가이드북

이 문서는 [`languages/js-ts.md`](js-ts.md), [`web/nodejs-nestjs.md`](../web/nodejs-nestjs.md), [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md), [`03-network-and-caching.md`](../cs/systems/03-network-and-caching.md) 등 `cs/systems/` 시리즈를 읽은 백엔드 개발자를 출발선으로, 기술 인터뷰·라이브 코딩·프로덕션 장애 대응을 위해 값 메모리·복합 타입 표현·탈출 분석(`0.0 → 1.4`) → GMP 스케줄러·비동기 선점·3색 병행 GC(`1.6 → 2.9`) → 채널·`select`·메모리 모델·고루틴 누수 방어(`3.1 → 4.3`) → 동기화 프리미티브·`context`·구조적 동시성(`4.5 → 5.8`) → 에러 래핑·`io`/JSON·`net/http`·`database/sql`·무중단 종료·`synctest`·`pprof`(`6.0 → 10.0`) 순으로 앞 절이 뒤 절의 선행 개념이 되도록 엮은 **선형 가이드북**입니다.

## 이 문서의 사용법

- **적용 언어 배정 근거:** 연속 값 레이아웃, GMP 런타임 스케줄러, `hchan` 채널과 `context` 취소 트리, 표준 라이브러리 동시성·네트워크 패킷 제어를 직접 검증하기 위해 **Go (1.24~1.26)**를 적용합니다.
- **선행·프레임워크 경계:** 이 문서는 Go 언어 런타임, 동시성 모델, 프로덕션 표준 라이브러리(`net/http`, `database/sql`, `encoding/json`, `testing` 및 준표준 `golang.org/x/sync`, `pgx`, `grpc-go`)의 내부 메커니즘만 다룹니다. OS 가상메모리·커널 동기화([`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md))·MVCC([`02-storage-and-data-pipelines.md`](../cs/systems/02-storage-and-data-pipelines.md))·HTTP/2 프레임([`03-network-and-caching.md`](../cs/systems/03-network-and-caching.md))·분산 합의([`04-distributed-and-verification.md`](../cs/systems/04-distributed-and-verification.md)) 일반론은 `cs/systems/` 단권들에, 백엔드 인증·멱등성·Outbox·컨테이너 시그널 일반론은 [`web/nodejs-nestjs.md`](../web/nodejs-nestjs.md)에 위임하며 여기서는 3줄 이내의 선행 기저 참조로만 연결합니다. `Gin`, `Echo`, `GORM`, `fx` 등 서드파티 웹 프레임워크·ORM 사용법은 다루지 않습니다.
- **심화 절:** 제목에 `[심화]`가 붙은 절(4.3, 7.3, 8.8)은 스킵해도 뒤 내용을 읽는 데 지장이 없습니다.
- **버전 한정:** 런타임·컴파일러·표준 라이브러리 내부 구현 설명은 서술 시점(`Go 1.24 ~ 1.26`) 기준의 모델이며, 실무와 면접에서 자주 묻는 분기점(`Go 1.22` 루프 변수 회차별 할당·`ServeMux` 라우팅, `Go 1.23` 미정지 타이머 GC·`iter.Seq`, `Go 1.24` Swiss Table 맵, `Go 1.25+` 컨테이너 인지 `GOMAXPROCS`·`testing/synctest`·`WaitGroup.Go`)은 전후 동작 차이를 함께 명시합니다.
- **읽는 법:** 시간이 없으면 각 구획 말미의 `10초 치트시트 & 면접 방어선`과 문서 끝 부록(고루틴·채널·스케줄러 출력/데드락 예측 퀴즈)만 읽어도 됩니다.

## 목차

- Part 1. 메모리 레이아웃, 타입 내부 표현, GMP 런타임과 병행 GC
  - 구획 1. 값 시맨틱, 복합 타입 내부 표현(`slice` · `map` · `iface`), 탈출 분석 (`0.0 → 1.4`)
    - [`0.0` [Bridge 0] V8 참조 모델에서 Go 연속 값 메모리와 제로 값(Zero Value) 설계로](#go-value-semantics-and-zero-value)
    - [`0.3` 구조체 메모리 정렬(Alignment)과 캐시 라인 거짓 공유(False Sharing) 격리](#go-struct-alignment-and-false-sharing)
    - [`0.6` 슬라이스 24바이트 헤더(`Data`/`Len`/`Cap`), Backing Array 앨리어싱, 대용량 버퍼 고정 누수](#slice-header-aliasing-and-backing-leak)
    - [`0.9` 맵 내부 진화(Classic `hmap` → Go 1.24 Swiss Table), 미축소(No-Shrink) 누수, 동시 접근 Fatal Crash](#go-map-swiss-table-no-shrink-and-race)
    - [`1.2` 암묵적 인터페이스(`eface`/`iface`), 동적 디스패치(`itab`), 그리고 Typed `nil` 함정](#eface-iface-itab-and-typed-nil)
    - [`1.4` 컴파일러 탈출 분석(Escape Analysis) 4대 트리거와 제네릭(GCShape) 박싱 경계](#go-escape-analysis-and-gcshape-generics)
  - 구획 2. GMP 스케줄러, 비동기 선점, 3색 병행 GC와 메모리 조율 (`1.6 → 2.9`)
    - [`1.6` [Bridge 1] 단일 스레드 이벤트 루프(V8+libuv)에서 M:N 협력·선점 GMP 런타임으로](#gmp-scheduler-vs-single-thread-event-loop)
    - [`1.9` 고루틴 2KB 연속 스택 동적 복사(`copystack`)와 CGO `g0` 전환 비용](#goroutine-stack-growth-and-cgo-g0)
    - [`2.1` GMP 워크 스틸링, Netpoller 논블로킹 위임, 블로킹 Syscall 핸드오프(`sysmon`)](#gmp-work-stealing-netpoller-and-sysmon)
    - [`2.4` Go 1.14+ 시그널 기반 비동기 선점(`SIGURG`)과 컨테이너 `GOMAXPROCS` CFS 스로틀링](#async-preemption-sigurg-and-gomaxprocs-cfs)
    - [`2.7` 3색 병행 마크-스위프 GC와 Hybrid Write Barrier 동작 원리](#tricolor-mark-sweep-and-hybrid-write-barrier)
    - [`2.9` GC Pacer(`GOGC` vs `GOMEMLIMIT`) OOM 방어와 `sync.Pool` Victim Cache 재사용 규율](#gc-pacer-gogc-gomemlimit-and-sync-pool)
- Part 2. 동시성 프리미티브, 메모리 모델, 구조적 수명 주기 제어
  - 구획 3. 채널(`hchan`), `select` 공정성, 메모리 모델, 고루틴 누수 방어 (`3.1 → 4.3`)
    - [`3.1` 채널 런타임(`runtime.hchan`) 해부: 링 버퍼, `sudog` 대기열, Direct Stack Copy와 `close` 브로드캐스트](#hchan-ring-buffer-sudog-and-close)
    - [`3.4` `select` 런타임(`selectgo`) 의사 난수 공정성과 `nil` 채널 동적 비활성화](#selectgo-fairness-and-nil-channel)
    - [`3.7` 언버퍼드 채널 조기 반환과 고루틴 누수(Goroutine Leak) 3중 차단 패턴](#goroutine-leak-prevention-patterns)
    - [`4.0` Go 메모리 모델(Happens-Before)과 Race Detector(`-race`) 내부 동작](#go-memory-model-and-race-detector)
    - [`4.3` [심화] Go 1.22 루프 변수 스코프 전환과 Go 1.23+ 함수형 반복자(`iter.Seq`) 지연 스트리밍](#go122-loop-var-and-iter-seq)
  - 구획 4. 동기화 프리미티브 심화, `context` 취소 트리, 구조적 동시성 조합 (`4.5 → 5.8`)
    - [`4.5` [Bridge 2] 채널 통신 vs 뮤텍스 상태 보호 선택 기준, `sync.Once` 데드락·패닉 고정, `noCopy` 불변식](#channel-vs-mutex-once-and-nocopy)
    - [`4.8` `context.Context` 취소 전파 트리, 비공개 `ctxKey`, `WithoutCancel` 비동기 수명 분리](#context-cancellation-tree-and-without-cancel)
    - [`5.2` `errgroup.WithContext` Fail-Fast 취소 전파, `SetLimit` 상한 제어, 파생 `ctx` 재사용 함정](#errgroup-fail-fast-and-set-limit)
    - [`5.5` `singleflight.Group` 중복 실행 억제, 공유 결과 변이 레이스, `DoChan` + `Forget` 타임아웃 격리](#singleflight-dochan-and-forget)
    - [`5.8` 고정 크기 워커 풀, 고루틴 스코프 `defer` / `panic` / `recover` 격리와 무경합 인덱스 수집](#bounded-worker-pool-and-panic-isolation)
- Part 3. 프로덕션 표준 라이브러리, 데이터·직렬화 경계, 무중단 운영과 검증
  - 구획 5. 에러 래핑 트리, 스트리밍 `io` · 엄격 JSON 경계, 아웃바운드 `net/http` 방어 (`6.0 → 7.3`)
    - [`6.0` [Bridge 3] 예외 던지기(`throw`)에서 값으로서의 `error`와 래핑 트리(`%w` · `Is` · `As` · `Join`)로](#error-values-wrapping-is-as-join)
    - [`6.3` 단발성 `io.Reader` 스트림 수명 주기와 `LimitReader` 절단 · `NopCloser` 요청 바디 복원](#io-reader-lifecycle-and-limit-reader)
    - [`6.6` `encoding/json`의 `float64` 53비트 정밀도 손실(`UseNumber`), 3중 엄격 디코딩, HTML 이스케이프 함정](#encoding-json-precision-and-strict-decode)
    - [`7.0` 아웃바운드 `http.Client`: `WithContext` 재할당, `Transport` 세분화 타임아웃, Keep-Alive 바디 드레인(`MaxIdleConnsPerHost`)](#http-client-transport-timeouts-and-drain)
    - [`7.3` [심화] `DialContext` 리터럴 IP 고정과 `netip.Addr.Unmap()` 기반 아웃바운드 SSRF 가드](#dialcontext-ssrf-guard-and-netip-unmap)
  - 구획 6. 인바운드 `http.Server` 하드닝, `database/sql` · `pgx` 커넥션 풀과 트랜잭션 규율 (`7.5 → 8.8`)
    - [`7.5` `http.Server` 연결별 고루틴 모델, `ReadHeaderTimeout`(Slowloris 방어), `MaxBytesReader`와 Go 1.22+ `ServeMux`](#http-server-slowloris-maxbytes-servemux)
    - [`7.8` 미들웨어 체인 불변식: `ResponseWriter.Unwrap()`(`ResponseController`), 헤더 커밋 경계, `ErrAbortHandler` 재패닉](#response-writer-unwrap-and-header-commit)
    - [`8.1` `database/sql` 수명 주기: `rows.Close` · `rows.Err` 누락 장애, `defer tx.Rollback()`, `DBTx` 인터페이스](#database-sql-rows-close-err-and-tx)
    - [`8.4` `sql.DB` vs `pgxpool` 커넥션 풀 4대 파라미터 조율과 트랜잭션 밖 외부 I/O 격리](#sql-db-vs-pgxpool-sizing-and-io-isolation)
    - [`8.8` [심화] `grpc-go` 프로덕션 운영: HTTP/2 서브채널 로드밸런싱(`round_robin`), Keepalive `ENHANCE_YOUR_CALM`, Retry vs Hedging](#grpc-go-subchannels-keepalive-and-hedging)
  - 구획 7. 무중단 2단계 드레이닝(Graceful Shutdown), 결정론적 동시성 테스트·퍼징, 프로파일링 (`9.0 → 10.0`)
    - [`9.0` [Bridge 4] 시그널 수신(`signal.NotifyContext`) 함정과 Readiness 선전환 2단계 무중단 종료](#signal-notify-context-and-graceful-drain)
    - [`9.3` 서브테스트(`t.Run`)와 `t.Parallel()` 일시 정지 경계, `t.Cleanup`, `httptest` 헤더 커밋 검증](#testing-parallel-cleanup-and-httptest)
    - [`9.6` 비결정적 타이머·고루틴 테스트 격리: Go 1.25+ `testing/synctest` 가상 시계 버블](#go125-testing-synctest-virtual-clock)
    - [`9.8` 네이티브 퍼징(`testing.F`) 시드 코퍼스와 `-race` 결합 불변식 검증](#native-fuzzing-and-race-invariants)
    - [`10.0` 런타임 아키텍처의 마침표: `runtime/pprof` 5대 프로파일, Execution Tracer(`FlightRecorder`), PGO 피드백 루프](#pprof-execution-tracer-and-pgo)
- 부록 A. 고루틴·채널·스케줄러 출력/데드락 예측 퀴즈 (Go 1.24~1.26 기준, 인터뷰 직전 스캔용)

---

# Part 1. 메모리 레이아웃, 타입 내부 표현, GMP 런타임과 병행 GC

## 구획 1. 값 시맨틱, 복합 타입 내부 표현(`slice` · `map` · `iface`), 탈출 분석 (`0.0 → 1.4`)

---

<a id="go-value-semantics-and-zero-value"></a>
### `0.0` [Bridge 0] V8 참조 모델에서 Go 연속 값 메모리와 제로 값(Zero Value) 설계로

[`languages/js-ts.md`](js-ts.md) `0.0`에서 살펴본 V8 JavaScript 엔진은 원시값을 제외한 거의 모든 객체와 배열을 힙에 할당하고 변수에는 그 주소를 담는 참조 모델을 따릅니다. 반면 Go 런타임은 **값 시맨틱(Value Semantics)**을 기본으로 삼아 `int`, `bool`뿐만 아니라 고정 길이 배열(`[4]int64`)과 구조체(`struct`)까지 연속된 바이트 덩어리로 배치합니다.

Go의 모든 변수 대입(`b := a`), 함수 인자 전달(`process(order)`), 반복문 바인딩은 예외 없이 **100% 값 복사(Pass-by-Value)**로 동작합니다. 포인터(`*Order`)를 넘기는 것도 C++식 참조 전달이 아니라 **8바이트 메모리 주소 값 자체를 복사**하는 방식입니다. 덕분에 컴파일러는 수명이 현재 함수 안에 머무는 구조체를 힙 간접 참조 없이 콜 스택 프레임 위에 평탄하게 놓아 CPU 캐시 지역성을 높이고 GC 추적 대상에서 제외할 수 있습니다.

Go의 또 다른 축은 **유효한 제로 값(Zero-Value Usefulness)**입니다. 초기화하지 않은 변수가 `undefined`가 되어 `TypeError`를 일으키는 JavaScript와 달리, Go는 선언 즉시 해당 메모리를 `0` 바이트로 초기화합니다(정수 `0`, 불리언 `false`, 문자열 `""`, 포인터·슬라이스·맵·인터페이스 `nil`). 표준 라이브러리는 이 보장을 활용해 `var mu sync.Mutex`, `var buf bytes.Buffer`, `var wg sync.WaitGroup`처럼 생성자 없이 선언 직후 바로 쓸 수 있는 타입을 지향합니다. 단, `var m map[string]int`는 읽기는 안전해도 쓰기 시 패닉을 일으키며 `nil` 포인터 역참조도 패닉이 되므로, 초기화 계약이 필요한 리소스(DB 풀, 설정 검증 클라이언트)는 생성자 함수로 감싸야 합니다.

타입의 메서드를 정의할 때 **값 리시버(`func (v T)`)**와 **포인터 리시버(`func (p *T)`)**는 다음 네 가지 기준으로 선택합니다.

1. **상태 변이 여부:** 리시버 필드를 수정해 호출자에게 반영해야 하면 반드시 포인터 리시버(`*T`)를 사용합니다. 값 리시버는 복사본만 바꾸고 버리므로 상태 변경이 유실됩니다.
2. **구조체 복사 비용:** 큰 구조체나 대용량 고정 배열(`[4096]byte`)은 매 호출마다 바이트를 복사하는 비용이 크므로 8바이트 주소만 복사하는 포인터 리시버가 유리합니다. 16~32바이트 이하 불변 값(`time.Time`, `net/netip.Addr`)은 값 리시버가 힙 탈출을 줄이는 데 유리합니다.
3. **동기화 필드 포함(No-Copy Invariant):** `sync.Mutex`, `sync.RWMutex`, `sync.WaitGroup`, `sync.Once`, `atomic.*` 필드를 포함한 구조체는 복사되는 순간 락 상태가 복제되어 데이터 레이스나 데드락을 유발하므로(`go vet` `copylocks` 경고), 포인터 리시버만 사용해야 합니다.
4. **리시버 일관성:** 한 메서드라도 포인터 리시버가 필요하면 해당 타입의 나머지 메서드도 포인터 리시버로 통일해 `1.2`의 메서드 집합 및 인터페이스 충족 혼선을 막습니다.

```go
package main

import (
	"bytes"
	"fmt"
	"sync"
)

// SafeBuffer는 zero value(0바이트 초기화) 상태 그대로 즉시 사용 가능하도록 설계한 타입입니다.
// sync.Mutex를 값으로 포함하므로, 복사 시 락 상태가 복제되는 버그를 막기 위해 포인터 리시버만 사용합니다.
type SafeBuffer struct {
	mu  sync.Mutex
	buf bytes.Buffer
}

func (s *SafeBuffer) WriteText(msg string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.buf.WriteString(msg)
}

func (s *SafeBuffer) String() string {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.buf.String()
}

type Counter struct {
	Value int
}

// 값 리시버는 복사본을 수정하므로 호출자의 원본 Counter는 변하지 않습니다.
func (c Counter) IncByValue() {
	c.Value++
}

// 포인터 리시버는 주소(8B 포인터 값)를 복사받아 원본 메모리를 직접 갱신합니다.
func (c *Counter) IncByPointer() {
	c.Value++
}

func main() {
	var sb SafeBuffer // 별도 생성자 없이 zero value로 즉시 사용 가능
	sb.WriteText("zero-value ready")

	var c Counter
	c.IncByValue()
	afterVal := c.Value // 0
	c.IncByPointer()
	afterPtr := c.Value // 1

	fmt.Printf("buf=%q afterVal=%d afterPtr=%d\n", sb.String(), afterVal, afterPtr)
}
```

---

<a id="go-struct-alignment-and-false-sharing"></a>
### `0.3` 구조체 메모리 정렬(Alignment)과 캐시 라인 거짓 공유(False Sharing) 격리

> **선행 기저:** [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#mesi-coherence-and-false-sharing)(`0.8~1.2절`)에서 다룬 64B 캐시 라인 전송 단위와 MESI 캐시 일관성 프로토콜을 전제로, Go 구조체 메모리 배치와 멀티코어 카운터 설계에 나타나는 물리적 영향을 살펴봅니다.

`0.0`에서 확인했듯 Go 구조체는 필드가 메모리에 연속 배치되지만, 실제 크기는 필드 크기 단순 합과 다릅니다. CPU가 워드 경계에 정렬된 주소만 효율적으로 읽고 쓰기 때문에 Go 컴파일러가 각 필드 시작 오프셋을 해당 타입의 `unsafe.Alignof` 배수로 맞추는 **메모리 정렬(Alignment)**과 빈틈을 메우는 **패딩(Padding)**을 삽입하기 때문입니다.

64비트 아키텍처(`amd64`, `arm64`)에서 `int64`, `float64`, `uintptr`, 포인터, 슬라이스 헤더는 8바이트 정렬을, `int32`는 4바이트, `int16`은 2바이트, `bool`·`byte`는 1바이트 정렬을 요구합니다. 구조체 전체 크기(`unsafe.Sizeof`) 역시 가장 큰 필드 정렬의 배수로 끝 패딩이 붙어 `[]Order` 배열에서 다음 원소 정렬이 깨지지 않습니다. 예외로 0바이트 빈 구조체 `struct{}`는 중간 필드로는 공간을 차지하지 않지만, **맨 마지막 필드**로 오면 `&s.tail`이 바로 뒤 다른 힙 객체를 가리켜 GC 회수를 막는 일을 피하고자 컴파일러가 1바이트(및 정렬 패딩)를 추가합니다.

필드 순서가 어긋나면 대량 객체에서 심각한 메모리 낭비가 발생합니다. `Active bool`, `ID int64`, `Verified bool` 순인 `BadOrder`는 `Active`(1B) 뒤 7B, `Verified`(1B) 뒤 7B 패딩이 들어가 총 **24바이트**가 되지만, `ID int64`를 앞에 두고 `bool` 두 개를 묶은 `GoodOrder`는 6B 패딩만 붙어 **16바이트**로 33% 줄어듭니다. 수백만 건을 캐시하는 서버라면 패딩 축소만으로 기가바이트급 힙과 GC 스캔량을 절감할 수 있습니다. `fieldalignment` 분석기로 자동 탐지하되, 가독성이 중요한 단발 설정 구조체보다는 대량 할당 핫 패스 구조체에 우선 적용하는 편이 합리적입니다.

반면 멀티코어 동시성 환경에서는 조밀한 패킹과 **정반대의 설계**가 필요합니다. 여러 OS 스레드(코어)의 워커 고루틴이 `[]atomic.Uint64` 인접 슬롯을 동시에 `Add(1)`로 갱신하면, 8바이트 카운터 8개가 하나의 **64바이트 캐시 라인**에 묶입니다. 논리적 데이터 레이스는 없어도 한 코어가 쓸 때마다 MESI 프로토콜이 다른 코어의 캐시 라인 전체를 무효화해 메모리 버스가 직렬화되는 **거짓 공유(False Sharing)**가 발생합니다. 이를 막으려면 카운터마다 `[56]byte` 패딩(또는 `cpu.CacheLinePad`)을 넣어 64바이트 캐시 라인 단위로 격리해야 합니다. 단, 카운터당 메모리가 8배(8B → 64B)로 커지므로 쓰기 경합이 극심한 샤딩 카운터나 워커 로컬 상태에만 선별 적용해야 합니다.

```go
package main

import (
	"fmt"
	"sync"
	"sync/atomic"
	"unsafe"
)

// BadOrder: 작은 필드 사이에 8B 필드가 끼어 패딩 14B가 낭비됩니다 (총 24B).
type BadOrder struct {
	Active   bool  // offset 0 (1B + 7B padding)
	ID       int64 // offset 8 (8B)
	Verified bool  // offset 16 (1B + 7B padding)
}

// GoodOrder: 큰 정렬 필드부터 내림차순 배치해 패딩을 6B로 줄입니다 (총 16B).
type GoodOrder struct {
	ID       int64 // offset 0 (8B)
	Active   bool  // offset 8 (1B)
	Verified bool  // offset 9 (1B + 6B padding)
}

// PaddedCounter: 다중 고루틴이 동시에 Add 할 때 64B 캐시 라인을 독점 격리해 False Sharing을 차단합니다.
type PaddedCounter struct {
	Val atomic.Uint64
	_   [56]byte // 8B + 56B = 64B (단일 캐시 라인 크기)
}

func runIsolatedCounters(workers, iters int) uint64 {
	counters := make([]PaddedCounter, workers)
	var wg sync.WaitGroup
	for w := 0; w < workers; w++ {
		wg.Add(1)
		go func(idx int) {
			defer wg.Done()
			for i := 0; i < iters; i++ {
				counters[idx].Val.Add(1)
			}
		}(w)
	}
	wg.Wait()

	var total uint64
	for i := range counters {
		total += counters[i].Val.Load()
	}
	return total
}

func main() {
	fmt.Printf("Bad=%dB(ID@%d) Good=%dB(Active@%d) Padded=%dB\n",
		unsafe.Sizeof(BadOrder{}), unsafe.Offsetof(BadOrder{}.ID),
		unsafe.Sizeof(GoodOrder{}), unsafe.Offsetof(GoodOrder{}.Active),
		unsafe.Sizeof(PaddedCounter{}),
	)
	fmt.Println("total:", runIsolatedCounters(4, 1000))
}
```

---

<a id="slice-header-aliasing-and-backing-leak"></a>
### `0.6` 슬라이스 24바이트 헤더(`Data`/`Len`/`Cap`), Backing Array 앨리어싱, 대용량 버퍼 고정 누수

가변 길이 시퀀스인 슬라이스(`[]T`)는 JavaScript 배열과 달리 힙 참조 자체가 아니라 **`Data unsafe.Pointer`(8B), `Len int`(8B), `Cap int`(8B)**로 구성된 **24바이트 값 헤더**(`runtime.slice`)입니다.

함수 인자로 슬라이스를 넘기면 24바이트 헤더만 값 복사되므로(`0.0`), 피호출자가 `s[0] = 99`로 원소를 바꾸면 같은 기저 배열(Backing Array)을 공유하는 호출자에게도 보이지만, `s = append(s, x)`로 변경된 `Len`과 새 `Data` 포인터는 반환값을 대입하지 않으면 호출자에게 전달되지 않습니다. 용량이 부족할 때 `runtime.growslice`는 임계치(256 원소) 미만에서는 약 2배, 그 이상에서는 `newcap += (newcap + 3*256) / 4` 식으로 약 1.25배 수준까지 점진 완화해 크기 클래스에 맞춰 재할당합니다.

이 구조는 실무에서 세 가지 치명적 장애와 누수를 일으킵니다.

1. **부분 슬라이싱 `append` 덮어쓰기와 동시성 레이스:** `orig := []int{10, 20, 30, 40}`에서 `sub := orig[:2]`로 자르면 `sub.Len=2`이지만 `sub.Cap`은 여전히 `4`입니다. `append(sub, 999)`를 실행하면 재할당 없이 `orig[2]`를 덮어씁니다. 두 고루틴이 `base[:2]`에 동시에 `append`하면 같은 `base[2]` 주소에 동시 쓰기가 일어나 데이터 레이스가 터집니다. 세 번째 인덱스 `max`를 지정하는 **Full Slice Expression(`orig[low:high:max]`)**으로 `orig[:2:2]`처럼 `Cap = max - low = 2`로 잠그면 다음 `append`가 즉시 새 배열을 할당해 공유를 끊으며, API 경계에서는 `slices.Clone`이나 `copy`로 격리할 수 있습니다.
2. **대용량 버퍼 고정(Pinning) 누수:** 10MB 버퍼에서 앞 32바이트 헤더만 `hdr := buf[:32]`로 잘라 장기 캐시에 넣으면 `hdr.Data`가 10MB 배열을 계속 붙잡아 GC 회수가 막힙니다. 포인터 슬라이스(`[]*T`)를 `s = s[:n]`으로 줄일 때도 `s[n:cap]`에 남은 포인터가 객체를 살려 두므로, 장기 보관용 슬라이스는 새 배열에 `copy`하고 축소된 포인터 슬라이스 꼬리는 `clear(s[n:])`로 `nil` 초기화해야 합니다.
3. **`nil` vs 빈 슬라이스 & `string`/`[]byte` 변환 비용:** `var s []int`(`Data=nil`)는 할당이 없고 JSON 직렬화 시 `null`이 되며, `make([]int, 0)`/`[]int{}`(`Data=runtime.zerobase`)는 JSON `[]`가 됩니다. 내부 반환값은 `nil` 슬라이스를 쓰고 `[]`가 필요한 JSON DTO 경계에서만 빈 슬라이스를 씁니다. 한편 불변 16바이트 헤더인 `string`과 `[]byte` 간 상호 변환은 불변성 보장을 위해 `O(N)` 복사가 기본이므로(맵 키 조회 `m[string(b)]` 등 컴파일러 예외 제외), 핫 패스에서는 `strings.Builder`나 `[]byte` 일관 파이프라인으로 변환을 줄여야 합니다.

```go
package main

import (
	"encoding/json"
	"fmt"
)

func cloneHeader(packet []byte, n int) []byte {
	if n > len(packet) {
		n = len(packet)
	}
	// packet[:n] 그대로 반환하면 거대한 기저 배열 전체가 GC에서 제외되므로 새 슬라이스로 복사합니다.
	hdr := make([]byte, n)
	copy(hdr, packet[:n])
	return hdr
}

func shrinkPointers(items []*string, keep int) []*string {
	if keep >= len(items) {
		return items
	}
	// 잘려나간 꼬리 구간의 포인터를 nil로 비워야(clear) 참조된 객체가 GC로 회수됩니다.
	clear(items[keep:])
	return items[:keep]
}

func main() {
	orig := []int{10, 20, 30, 40}
	aliased := orig[:2]
	aliased = append(aliased, 999) // cap=4 여유 때문에 orig[2]가 999로 덮어써짐
	_ = aliased

	// Full Slice Expression(orig[low:high:max])으로 cap=2 고정 -> append 시 즉시 새 배열 할당
	isolated := orig[:2:2]
	isolated = append(isolated, 777)

	var nilSlice []int
	emptySlice := make([]int, 0)
	nilJSON, _ := json.Marshal(nilSlice)
	emptyJSON, _ := json.Marshal(emptySlice)

	huge := make([]byte, 1<<20)
	hdr := cloneHeader(huge, 16)

	s1, s2 := "a", "b"
	ptrs := shrinkPointers([]*string{&s1, &s2}, 1)

	fmt.Printf("orig=%v isolated=%v nil=%s empty=%s hdrLen=%d ptrs=%d\n",
		orig, isolated, nilJSON, emptyJSON, len(hdr), len(ptrs))
}
```

---

<a id="go-map-swiss-table-no-shrink-and-race"></a>
### `0.9` 맵 내부 진화(Classic `hmap` → Go 1.24 Swiss Table), 미축소(No-Shrink) 누수, 동시 접근 Fatal Crash

해시 테이블 `map[K]V` 역시 내부 해시 구조체 포인터를 값으로 전달하지만, 부분 슬라이싱이 불가하고 버킷 재구성 및 동시성 규칙을 어기면 **프로세스 전체가 복구 불능 상태로 즉시 종료**됩니다.

Go 맵의 내부 구현은 Go 1.24에서 세대 교체를 이루었습니다.
* **Classic `hmap`/`bmap` (Go 1.23 이하):** `hmap`이 `2^B`개의 `bmap`(버킷당 8슬롯, `tophash[8]`, 키 8개 후 값 8개 연속 배치, `overflow` 포인터)을 가리켰습니다. 평균 적재율(`count / 2^B`)이 `6.5`를 넘거나 오버플로 버킷이 과다해지면 `2^(B+1)` 버킷 배열을 할당해 쓰기·삭제 시마다 1~2개씩 옮기는 점진적 이주(Incremental Evacuation)를 수행했습니다.
* **Swiss Table (Go 1.24+):** `internal/runtime/maps`에 도입된 Swiss Table은 연결 오버플로 체인 대신 **8슬롯 그룹(`MapGroupSlots = 8`)**과 슬롯당 **8비트 제어 바이트(`ctrl`: 상태 비트 + 7비트 `h2` 해시)** 배열을 둡니다. 조회 시 제어 바이트 8개(64비트 `uint64` 1워드)를 CPU 레지스터(SWAR 비트 연산 및 플랫폼별 SIMD)로 한꺼번에 대조해 `h2`가 일치하는 후보만 검사하므로 캐시 지역성과 탐색 속도가 크게 향상되었습니다(8개 이하 소형 맵은 오버헤드 절감을 위한 단일 그룹 표현을 병행합니다).

두 구현 모두 재해싱 중 엔트리 주소가 이동하므로 **`&m[k]` 주소 취득이 문법적으로 금지**되며, `range m`은 삽입 순서 의존 버그를 막기 위해 시작 버킷과 오프셋을 매번 난수화합니다.

실무에서 가장 치명적인 맵 장애 세 가지는 다음과 같습니다.

1. **미축소(No-Shrink) 메모리 누수:** `delete(m, k)`나 `clear(m)`은 슬롯만 비워 내부 객체의 GC 회수를 허용할 뿐, **할당된 버킷·테이블 배열 자체를 축소하지 않습니다.** 트래픽 피크 때 수백만 키를 넣었다가 대부분 삭제해도 RSS는 고점 상태로 남습니다. 장기 캐시는 주기적으로 살아 있는 키만 새 맵으로 복사해 교체(`Compact`)하거나 상한이 있는 샤딩 캐시로 설계해야 합니다.
2. **`nil` 맵 읽기 vs 쓰기 패닉:** `nil` 맵에서 읽기(`v, ok := m[k]`)와 `len(m)`은 안전하게 제로 값과 `false`를 반환하지만, 쓰기(`m[k] = v`)는 즉시 `panic: assignment to entry in nil map`을 일으키므로 반드시 `make(map[K]V, hint)`로 초기화해야 합니다.
3. **동시 접근 시 `recover()` 불가능한 Fatal Crash:** 한 고루틴이 쓰기·삭제하는 동안 다른 고루틴이 동시에 읽거나 순회·쓰기를 수행하면 런타임은 일반 `panic` 대신 **`runtime.fatal("concurrent map read and map write")`(구 `runtime.throw`) 치명적 에러(Fatal Error)**를 호출합니다. 이 치명적 에러는 `defer` + `recover()`로 **복구할 수 없으며** 프로세스가 즉사합니다. 공유 맵은 `sync.RWMutex`나 샤딩 락으로 보호하고, 키 변경이 드물고 읽기가 90% 이상이거나 고루틴별 분리된 키만 갱신할 때만 `sync.Map`을 사용합니다.

```go
package main

import (
	"fmt"
	"sync"
)

// SafeCache는 동시 읽기/쓰기 시 recover()로도 잡을 수 없는 fatal error를 막기 위해 RWMutex로 보호합니다.
type SafeCache[K comparable, V any] struct {
	mu   sync.RWMutex
	data map[K]V
}

func NewSafeCache[K comparable, V any](hint int) *SafeCache[K, V] {
	return &SafeCache[K, V]{data: make(map[K]V, hint)}
}

func (c *SafeCache[K, V]) Get(k K) (V, bool) {
	c.mu.RLock()
	defer c.mu.RUnlock()
	v, ok := c.data[k]
	return v, ok
}

func (c *SafeCache[K, V]) Set(k K, v V) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.data[k] = v
}

// Compact는 delete 이후에도 줄어들지 않는 내부 버킷/테이블 배열을 새 맵으로 교체해 메모리를 회수합니다.
func (c *SafeCache[K, V]) Compact() {
	c.mu.Lock()
	defer c.mu.Unlock()
	dst := make(map[K]V, len(c.data))
	for k, v := range c.data {
		dst[k] = v
	}
	c.data = dst
}

func main() {
	var nilMap map[string]int
	val, ok := nilMap["missing"] // nil 맵 읽기는 0값과 false를 안전하게 반환 (쓰기는 즉시 panic)

	cache := NewSafeCache[int, string](1000)
	for i := 0; i < 1000; i++ {
		cache.Set(i, "sess")
	}
	for i := 0; i < 990; i++ {
		cache.mu.Lock()
		delete(cache.data, i)
		cache.mu.Unlock()
	}
	cache.Compact()
	got, hit := cache.Get(995)
	fmt.Printf("nilRead=(%d,%v) afterCompact=(%q,%v)\n", val, ok, got, hit)
}
```

---

<a id="eface-iface-itab-and-typed-nil"></a>
### `1.2` 암묵적 인터페이스(`eface`/`iface`), 동적 디스패치(`itab`), 그리고 Typed `nil` 함정

[`languages/js-ts.md`](js-ts.md) `5.4`에서 다룬 TypeScript의 구조적 타이핑이 컴파일 후 완전히 소거(Type Erasure)되는 것과 달리, Go 인터페이스는 `implements` 선언 없이 시그니처만으로 암묵적 충족을 검증하면서도 **런타임에 16바이트 2워드 구조체로 실체화**됩니다.

런타임(`runtime/runtime2.go`)은 메서드 유무에 따라 두 구조를 씁니다.
* **`eface` (`any` / `interface{}`):** `_type *_type`(구체 타입 메타데이터 8B)과 `data unsafe.Pointer`(값 주소 8B) 쌍입니다.
* **`iface` (`error`, `io.Reader` 등 메서드 보유 인터페이스):** `tab *itab`(8B)과 `data unsafe.Pointer`(8B) 쌍입니다. `itab`은 `(inter, _type, hash, fun [1]uintptr)`을 담아 실제 메서드 함수 포인터 테이블 `fun`을 전역 `itabTable`에 캐싱합니다. 따라서 인터페이스 호출은 매번 이름을 찾지 않고 `tab.fun[i](data, ...)` 간접 호출 한 번으로 디스패치됩니다(단, 구체 타입을 정적 확정 못 하면 인라이닝은 제한됩니다).

메서드 집합 규칙상 값 `T`는 값 리시버 `(v T)` 메서드만 구현하고, 포인터 `*T`는 값과 포인터 리시버 `(p *T)` 메서드를 모두 구현합니다. 따라서 `Close()`가 포인터 리시버라면 주소 없는 값 `Conn{}`은 `io.Closer`를 충족하지 못하며 `&Conn{}`을 넘겨야 합니다.

이 2워드 구조는 악명 높은 **Typed `nil` 장애**의 원인입니다. Go에서 인터페이스 값 `err == nil`은 **`tab`(또는 `_type`)과 `data`가 모두 `nil`일 때만** 참이 됩니다. 함수가 `error`를 반환하면서 `var err *APIError = nil`을 `return err`로 돌려주면 `iface{tab: itab(error, *APIError), data: nil}`이 생성됩니다. `data`가 `nil`이어도 `tab != nil`이므로 호출자의 `if err != nil`이 **`true`가 되어 정상 요청이 HTTP 500 에러로 빠집니다.** 성공 경로에서는 반드시 타입 없는 순수 `return nil`을 명시해야 합니다.

실무 설계 원칙도 두 가지를 지킵니다. 첫째, 이미 `data` 포인터를 품은 16바이트 인터페이스에 포인터를 붙인 `*MyInterface`는 이중 간접 참조를 강제하므로 쓰지 않습니다. 둘째, `pgrelay`의 `pkg/relay/store.go`가 호스트 DB 트랜잭션을 추상화할 때 전체 메서드가 아니라 호출부가 실제로 쓰는 최소 메서드만 묶어 `type DBTx interface { ExecContext(...); QueryRowContext(...); QueryContext(...) }`로 정의했듯이, **소비자 측 소형 인터페이스**를 선언해 `*sql.Tx`, `*sql.DB`, 테스트 모의를 느슨하게 결합해야 합니다.

```go
package main

import (
	"context"
	"fmt"
)

type APIError struct{ Msg string }

func (e *APIError) Error() string { return e.Msg }

// 나쁜 패턴: 타입이 붙은 nil 포인터(*APIError)를 error 인터페이스로 반환하면 tab!=nil 이므로 err!=nil 이 참이 됩니다.
func badCheck(fail bool) error {
	var err *APIError
	if fail {
		err = &APIError{Msg: "upstream timeout"}
	}
	return err
}

// 방어 패턴: 정상 경로에서는 타입 없는 순수 nil을 명시적으로 반환해 (tab=nil, data=nil)을 유지합니다.
func goodCheck(fail bool) error {
	if fail {
		return &APIError{Msg: "upstream timeout"}
	}
	return nil
}

// 소비자 측 소형 인터페이스: 호출부가 실제로 쓰는 최소 메서드만 선언해 *sql.Tx와 테스트 모의를 모두 수용합니다.
type DBTx interface {
	ExecContext(ctx context.Context, query string, args ...any) error
}

type fakeTx struct{ executed int }

// 포인터 리시버로 구현했으므로 *fakeTx만 DBTx를 충족하며, 값 fakeTx는 충족하지 못합니다.
func (t *fakeTx) ExecContext(_ context.Context, _ string, _ ...any) error {
	t.executed++
	return nil
}

func EnqueueOutbox(ctx context.Context, tx DBTx, eventID string) error {
	return tx.ExecContext(ctx, "INSERT INTO outbox VALUES ($1)", eventID)
}

func main() {
	tx := &fakeTx{}
	_ = EnqueueOutbox(context.Background(), tx, "evt-1")
	fmt.Printf("bad!=nil:%v good==nil:%v executed:%d\n",
		badCheck(false) != nil, goodCheck(false) == nil, tx.executed)
}
```

---

<a id="go-escape-analysis-and-gcshape-generics"></a>
### `1.4` 컴파일러 탈출 분석(Escape Analysis) 4대 트리거와 제네릭(GCShape) 박싱 경계

`1.2`에서 본 것처럼 값을 `any`나 `error` 인터페이스에 넣으려면 `data` 포인터가 가리킬 주소가 필요합니다. 다음 구획(`1.6~1.9` GMP·2KB 동적 스택과 `2.7` 3색 병행 GC)으로 넘어가기 전, 컴파일러가 변수를 스택에 둘지 힙에 올릴지 결정하는 정적 **탈출 분석(Escape Analysis)** 기준을 짚어야 합니다.

스택 할당은 스택 포인터(`SP`) 이동만으로 `O(1)` 할당·해제가 끝나며 GC 스캔 부담이 없습니다. 반면 힙으로 탈출하면 `runtime.mallocgc`, 제로화, Write Barrier, GC 마킹 비용이 따릅니다. Go 컴파일러는 댕글링 포인터를 막기 위해 수명·크기 안전성을 증명하지 못할 때 다음 **4대 트리거**에 따라 변수를 힙으로 승격시킵니다.

1. **포인터 반환·외부 수명 공유:** 지역 변수 포인터(`&u`)를 반환하거나, 전역 변수·채널·슬라이스(`[]*User`)·탈출한 힙 객체 필드에 저장할 때입니다.
2. **인터페이스 동적 박싱(`any`/`iface`):** `fmt.Printf` 등 `any` 인자나 인터페이스 메서드에 값을 넘길 때 인라이닝·역가상화로 구체 수명이 풀리지 않으면 `data` 포인터 확보를 위해 값을 힙에 박싱합니다.
3. **동적 크기 또는 스택 상한 초과:** `make([]byte, n)`의 `n`이 컴파일 타임 상수가 아니거나, 암묵적 슬라이스·로컬 객체가 스택 허용 임계치(보통 암묵적 버퍼 64KB 수준)를 넘으면 2KB 고루틴 스택 폭증을 막기 위해 힙에 할당합니다.
4. **클로저 변수 캡처:** 반환 클로저나 `go func()`가 외부 지역 변수를 참조·수정하면 함수 종료 후에도 생존해야 하므로 힙으로 승격됩니다.

핫 패스에서 `fmt.Sprintf`나 인터페이스 박싱이 섞이면 `allocs/op`와 GC CPU 부하가 치솟습니다. `go build -gcflags="-m=2"`의 `moved to heap`, `escapes to heap` 로그와 `go test -bench=. -benchmem`의 `B/op`, `allocs/op`를 함께 확인해 불필요한 탈출을 제거해야 합니다.

여기서 Go 1.18+ **제네릭(Generics)**은 탈출 경계에 큰 변화를 줍니다. C++(타입별 완전 복제)나 Java(타입 소거 후 박싱)와 달리 Go는 **GCShape 스텐실링 + 딕셔너리** 방식을 사용합니다. 메모리 크기와 포인터 레이아웃이 같은 타입들(예: 모든 포인터 타입 `*User`, `*Order`)은 하나의 머신 코드 스텐실을 공유하고 타입별 메서드 테이블은 딕셔너리로 넘깁니다. 값 컨테이너·알고리즘(`sumGeneric[T ~int64 | ~int]`)에서는 컴파일러가 `sumGeneric[go.shape.int64]` 스텐실을 만들어 `[]any` 박싱 없이 연속 값 메모리를 그대로 순회하므로 `0 allocs/op`를 달성할 수 있습니다. 다만 타입 매개변수 `T`에 인터페이스 메서드를 호출하면 여전히 딕셔너리 간접 호출 비용이 남아 일부 인라이닝이 제한되며, 서로 다른 크기 값 타입마다 스텐실이 늘어 바이너리가 커지는 트레이드오프가 있습니다. 따라서 제네릭은 `slices`·`maps`·자료구조에서 박싱을 없애는 데 집중하고, 도메인 추상화는 `1.2`의 소형 인터페이스를 유지하는 편이 균형 잡힌 선택입니다.

```go
package main

import "fmt"

type User struct{ ID int64 }

// 1) 포인터 반환 -> 호출 후에도 살아야 하므로 User가 힙으로 탈출(escapes to heap)합니다.
func newUserHeap(id int64) *User {
	u := User{ID: id}
	return &u
}

// 2) 값 반환 -> 호출자 스택에 복사되므로 힙 할당 없이 반환 가능합니다.
func newUserStack(id int64) User {
	return User{ID: id}
}

// 3) any 슬라이스 -> 정수 호출 인자를 eface로 박싱하는 과정에서 힙 탈출이 발생할 수 있습니다.
func sumAny(items []any) int64 {
	var total int64
	for _, v := range items {
		total += v.(int64)
	}
	return total
}

// 4) 제네릭 GCShape -> int64 슬라이스를 박싱 없이 연속 값 메모리 그대로 순회합니다.
func sumGeneric[T ~int64 | ~int](items []T) T {
	var total T
	for _, v := range items {
		total += v
	}
	return total
}

func fixedStackWork() byte {
	var buf [256]byte // 컴파일 타임 고정 소형 배열: 보통 스택에 유지
	buf[0] = 7
	return buf[0]
}

func main() {
	u1 := newUserHeap(1)
	u2 := newUserStack(2)
	s1 := sumAny([]any{int64(10), int64(20)})
	s2 := sumGeneric([]int64{10, 20})
	fmt.Printf("u1=%d u2=%d s1=%d s2=%d b=%d\n", u1.ID, u2.ID, s1, s2, fixedStackWork())
}
```

---

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **값 시맨틱 & 제로 값** | 100% 값 복사(`*T`는 주소 복사), 선언 시 `0` 바이트 초기화 | 값 리시버로 상태 변이 유실, `sync.Mutex` 값 복사로 락 파손 | 변이·대용량·동기화 필드 포함 시 포인터 리시버(`*T`) 통일 |
| **정렬 & False Sharing** | 워드 정렬 패딩 삽입, 64B 캐시 라인 단위 MESI 일관성 | 수백만 구조체 패딩 OOM vs 멀티코어 인접 카운터 쓰기 직렬화 | 대량 구조체는 큰 타입 순 패킹, 핫 카운터는 `[56]byte` 격리 |
| **슬라이스 24B 헤더** | `Data`/`Len`/`Cap` 값 복사, `cap` 여유 시 기저 배열 공유 | `orig[:2]` 후 `append` 덮어쓰기·레이스, 10MB 버퍼 앞 32B 고정 누수 | `orig[:2:2]` Full Slice 제한, 장기 보관 시 `copy`, 축소 시 `clear` |
| **맵 진화 & 동시성** | Classic 8슬롯 `bmap` → Go 1.24+ 8슬롯 그룹 Swiss Table | `delete` 후 버킷 미축소 RSS 고정, 동시 접근 시 `recover()` 불가 즉사 | 주기적 `Compact` 맵 교체, 공유 맵 `sync.RWMutex`·샤딩 보호 |
| **인터페이스 & Typed `nil`** | 런타임 16B `eface`/`iface`(`tab *itab` + `data`), 암묵적 충족 | `*MyError`의 `nil` 포인터 반환 시 `tab != nil`로 `err != nil` 참 | 성공 경로 명시적 `return nil`, `*Interface` 금지, 소형 `DBTx` |
| **탈출 분석 & 제네릭** | 포인터 공유·`any` 박싱·동적 크기·클로저 캡처 시 힙 승격, GCShape | 핫 패스 `fmt`/박싱 남용으로 `allocs/op` 및 GC CPU 급등 | `-gcflags="-m=2"`·`-benchmem` 진단, 값 알고리즘에 제네릭 활용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Go에서 `var err *MyError = nil`을 `error` 반환 타입으로 돌려주면 왜 `if err != nil`에 걸리나요?**
>   **A.** `error` 인터페이스(`iface`)는 `tab`과 `data`가 모두 `nil`일 때만 `nil`로 판정되는데, 타입이 지정된 `nil` 포인터를 반환하면 `data`는 `nil`이어도 `tab`에 `*MyError`의 `itab` 메타데이터가 채워져 `err != nil`이 참이 되기 때문입니다.
> * **Q. 슬라이스에서 부분 슬라이싱만 했을 뿐인데 왜 10MB 버퍼가 메모리에서 안 내려가나요?**
>   **A.** 24바이트 슬라이스 헤더의 `Data` 포인터가 여전히 10MB 기저 배열의 주소를 붙잡고 있어 GC가 배열 전체를 살아 있는 객체로 간주하기 때문이며, 장기 보관할 때는 작은 새 슬라이스에 `copy`해서 참조를 끊어야 합니다.
> * **Q. `sync.RWMutex` 없이 맵을 동시에 읽고 쓰다 터지면 `recover()`로 서버를 살릴 수 있나요?**
>   **A.** 아니요, Go 런타임은 동시 맵 접근을 일반 `panic`이 아닌 `runtime.fatal`(구 `runtime.throw`) 기반의 치명적 런타임 에러(`fatal error`)로 처리하므로 `recover()`로 복구할 수 없고 프로세스 전체가 즉시 종료됩니다.
> * **Q. Go 1.24의 Swiss Table 도입이나 `delete(m, k)` 이후에는 맵이 알아서 메모리를 줄여 주나요?**
>   **A.** 아니요, `delete`와 `clear`는 슬롯만 비워 내부 객체의 GC 회수를 허용할 뿐 버킷이나 테이블 용량 자체를 축소하지 않으므로, 대량 삭제 후 RSS를 낮추려면 살아 있는 엔트리만 새 맵으로 복사해 교체해야 합니다.

---

## 구획 2. GMP 스케줄러, 비동기 선점, 3색 병행 GC와 메모리 조율 (`1.6 → 2.9`)

---

<a id="gmp-scheduler-vs-single-thread-event-loop"></a>
### `1.6` [Bridge 1] 단일 스레드 이벤트 루프(V8+libuv)에서 M:N 협력·선점 GMP 런타임으로

> **선행 기저:** [`web/nodejs-nestjs.md`](../web/nodejs-nestjs.md#single-thread-v8-libuv-vs-thread-per-request)(`0.3절`)의 단일 스레드 이벤트 루프(V8+libuv) 모델과 [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#mode-switch-namespaces-and-cfs)(`3.6절`)의 커널 스레드 컨텍스트 스위칭 비용을 전제로 출발합니다.

구획 1(`1.4`)에서 컴파일러의 탈출 분석이 개별 함수 단위의 변수를 스택과 힙 중 어디에 배치하는지 확인했습니다. 그렇다면 수만 명의 클라이언트가 동시에 연결되는 백엔드 서버에서는 그 수많은 실행 스택을 어떤 스케줄링 단위 위에 올려 멀티코어 CPU에 배분해야 하는지가 다음 핵심 질문이 됩니다.

전통적인 OS 스레드 1:1 모델(Thread-per-Request)과 Node.js의 단일 스레드 이벤트 루프는 동시성 처리에서 서로 정반대의 한계를 드러냅니다. 요청당 커널 스레드를 하나씩 붙이는 1:1 모델은 코드 흐름을 동기식 직선 코드로 유지할 수 있지만, 스레드마다 수 MB의 가상 스택 공간과 커널 자료구조를 점유하고 수천 개 이상에서 커널 모드 전환·TLB·캐시 무효화 비용이 급증합니다. 반대로 V8 + libuv 기반의 단일 스레드 이벤트 루프는 I/O 대기를 OS 커널의 `epoll`/`kqueue`에 위임해 적은 메모리로 수만 연결을 유지하지만, 비동기 함수가 호출 체인 전체를 `async`/`await`로 물들이는 **함수 색칠(Function Coloring)** 문제를 피할 수 없고, 단 하나의 요청이라도 무거운 동기 CPU 연산(대용량 JSON 파싱·암호화·압축)에 빠지면 이벤트 루프 전체가 멈춰 다른 모든 연결의 지연 시간이 함께 치솟습니다.

Go는 두 모델의 제약을 동시에 넘기 위해 **유저 공간 M:N 스케줄러(`G`-`M`-`P`)와 런타임 내장 Netpoller를 결합한 구조**를 선택했습니다. 개발자는 `async`/`await`나 콜백 체인 없이 `conn.Read(buf)` 같은 평범한 **동기식 직선 코드**를 작성합니다. 그러나 실제 실행 시점에는 Go 런타임과 표준 `net` 패키지가 소켓을 논블로킹 모드로 열고 OS 이벤트 통지 큐(`epoll`/`kqueue`/`IOCP`)에 감시를 등록합니다. 고루틴 `G`가 아직 도착하지 않은 네트워크 데이터를 읽으려 하면 커널 스레드 `M`이 OS 수준에서 잠드는 것이 아니라, 런타임이 유저 공간에서 `G`의 실행 상태만 `_Gwaiting`으로 바꾸어 파킹(`gopark`)한 뒤 `M`에게 즉시 다른 준비된 `G`를 넘깁니다. 소켓이 읽기 가능해지면 Netpoller가 해당 `G`를 다시 실행 큐에 넣어 깨웁니다. 또한 Go 1.14 이후에는 시그널 기반 비동기 선점까지 결합되어, CPU 연산 루프가 멀티코어(`GOMAXPROCS`개의 `P`) 위에서 다른 요청을 기아 상태에 빠뜨리지 않고 공정하게 실행 시간을 나누어 가집니다.

| 비교 축 | OS 스레드 1:1 모델 | Node.js (V8 + libuv) | Go GMP (M:N + Netpoller) |
| :--- | :--- | :--- | :--- |
| **실행 단위·초기 스택** | 커널 스레드 (1~8MB 고정 스택) | 단일 JS 콜 스택 + libuv 워커 풀 | 고루틴 `G` (2KB 동적 연속 스택) |
| **네트워크 I/O 대기** | 커널 스레드 블로킹(유휴 점유) | 논블로킹 `epoll`/`kqueue` 이벤트 큐 | 런타임 Netpoller + `gopark` 유저 파킹 |
| **CPU 연산 블로킹 영향** | OS 타임슬라이스로 선점 분산 | 이벤트 루프 전체 정지(Worker 분리 필요) | 다중 `P` 분산 + 10ms 비동기 선점(`SIGURG`) |
| **제어 흐름·코드 모델** | 동기식 직선 코드 | `async`/`await` 함수 색칠(Coloring) | 동기식 직선 코드(유색 함수 없음) |
| **컨텍스트 스위칭 주체** | OS 커널(모드 전환·레지스터 전체) | 콜백/마이크로태스크 큐 전환 | Go 유저 런타임(최소 레지스터만 교환) |

물론 고루틴이 OS 스레드보다 훨씬 가볍다고 해서 무한정 생성해도 안전하다는 뜻은 아닙니다. 실무 장애는 대개 "생성 비용이 수 KB에 불과하므로 요청마다 `go func()`을 제한 없이 띄워도 괜찮다"는 착각에서 시작됩니다. 종료 신호(`context.Context`)나 수신 타임아웃 없이 외부 HTTP/DB 응답이나 채널을 영원히 기다리는 고루틴이 누적되면, 각 고루틴이 붙잡고 있는 최소 스택과 힙 참조 객체가 GC 대상에서 제외되는 **고루틴 누수(Goroutine Leak)**로 이어져 결국 `OOM`과 스케줄러 스캔 지연이 발생합니다. 따라서 M:N 모델의 이점을 안정적으로 유지하려면 동시성 경계마다 생성 상한(워커 풀·세마포어)과 취소 경로를 함께 설계해야 합니다.

```go
package main

import (
	"fmt"
	"net"
	"runtime"
	"sync"
	"time"
)

func main() {
	prev := runtime.GOMAXPROCS(2)
	defer runtime.GOMAXPROCS(prev)

	const workers = 200
	start := time.Now()
	var wg sync.WaitGroup
	wg.Add(workers)

	for i := 0; i < workers; i++ {
		go func(id int) {
			defer wg.Done()
			// 동기식 직선 코드처럼 보이지만 런타임 Netpoller와 타이머가
			// M을 재우지 않고 G만 파킹(gopark)한 뒤 다른 G를 실행합니다.
			c1, c2 := net.Pipe()
			defer c1.Close()
			defer c2.Close()

			go func() {
				_, _ = c1.Write([]byte("ping"))
			}()

			buf := make([]byte, 4)
			_, _ = c2.Read(buf)
			time.Sleep(10 * time.Millisecond)
		}(i)
	}

	activeG := runtime.NumGoroutine()
	wg.Wait()
	fmt.Printf("GOMAXPROCS=%d peakGoroutines>=%d elapsed=%v\n",
		runtime.GOMAXPROCS(0), activeG, time.Since(start).Round(time.Millisecond))
}
```

---

<a id="goroutine-stack-growth-and-cgo-g0"></a>
### `1.9` 고루틴 2KB 연속 스택 동적 복사(`copystack`)와 CGO `g0` 전환 비용

`1.6`에서 고루틴 `G`가 OS 스레드와 달리 약 2KB 크기의 아주 작은 스택으로 시작한다는 점을 확인했습니다. 그렇다면 2KB라는 좁은 공간으로 시작한 고루틴이 깊은 함수 호출 체인이나 재귀를 만났을 때 어떻게 스택 오버플로 없이 자라고 다시 줄어드는지, 그리고 왜 C 함수를 호출하는 순간 그 경량 모델이 무력화되는지가 다음 핵심 질문입니다.

OS 스레드는 생성 시점에 보통 1~8MB 크기의 가상 메모리 영역을 통째로 예약하고 끝에 Guard Page를 배치해, 이 경계를 넘으면 커널이 `SIGSEGV`로 프로세스를 종료합니다. 반면 Go 런타임의 `runtime.g`는 `_StackMin`인 **2KB(`2048`바이트)**의 연속된 메모리 공간으로 시작합니다. 초기 Go(1.2 이하)는 스택이 찰 때마다 별도의 힙 청크를 링크드 리스트로 연결하는 분할 스택(Segmented Stack)을 사용했으나, 반복문 경계에서 스택 청크를 넘나드는 호출이 반복될 때마다 할당과 해제가 되풀이되는 **Hot Split(열점 분할)** 성능 절벽을 겪었습니다. 이를 해결하기 위해 Go 1.4부터는 필요할 때 더 큰 단일 배열로 통째로 이사하는 **연속 스택(Contiguous Stack)** 방식이 표준이 되었습니다.

연속 스택의 확장과 축소는 컴파일러와 런타임의 정교한 협업으로 이루어집니다.
1. **프롤로그 스택 검사(`stackguard0`):** Go 컴파일러는 큰 스택 프레임을 쓰는 함수의 진입부(프롤로그)에 현재 스택 포인터(`SP`)와 `g.stackguard0` 값을 비교하는 몇 개의 기계어 명령을 자동 삽입합니다.
2. **스택 부족 감지와 `morestack` 진입:** 남은 여유 공간이 새 프레임 크기보다 작아 `SP < stackguard0` 조건에 걸리면 `runtime.morestack_noctxt`가 호출됩니다. 런타임은 즉시 현재 `M`의 시스템 스택 `g0`로 전환한 뒤 `runtime.newstack`을 실행합니다.
3. **2배 할당·복사(`copystack`) 및 포인터 보정:** `runtime.copystack`은 기존 크기의 **2배**인 새 연속 메모리 공간을 할당해 기존 스택 프레임을 그대로 복사합니다. 이때 지역 변수를 가리키던 스택 내부 포인터와 프레임 포인터(`BP`)가 구 주소를 가리키면 안 되므로, 런타임이 새 스택과 구 스택의 주소 차이(`delta`)를 계산해 스택 프레임 안의 모든 포인터와 업링크 주소를 일괄 보정(`adjustpointers`)한 뒤 이전 스택을 해제합니다. 이러한 일괄 보정이 안전하게 가능한 이유는 구획 1(`1.4`)의 탈출 분석이 "스택 변수 주소를 다른 고루틴의 스택이나 힙에서 직접 가리키는 상황"을 컴파일 단계에서 이미 힙 승격으로 제거해 주었기 때문입니다.
4. **GC 시점 스택 축소(`shrinkstack`):** 반대로 한때 깊게 자랐던 고루틴 스택이 이후 얕은 상태로 오래 머물면 메모리가 낭비됩니다. GC가 스택을 스캔하는 과정에서 실제 사용량이 할당된 스택 크기의 **1/4 미만**으로 확인되면, 런타임은 스택을 절반 크기로 다시 복사해 축소합니다.

하지만 고루틴이 **CGO** 경계를 넘어 C 함수를 호출하는 순간 이야기가 완전히 달라집니다. GCC나 Clang으로 컴파일된 C 코드는 함수 프롤로그에 Go의 `stackguard0` 검사 명령을 넣지 않으며, Go의 `copystack` 주소 보정 규칙이나 GC 스택 맵 역시 전혀 알지 못합니다. 따라서 `runtime.cgocall`이 호출되면 Go 런타임은 `entersyscall` 상태로 진입하고, 현재 `M`에 소속된 OS 기본 크기(보통 1~8MB)의 고정 시스템 스택 **`g0`**로 스택 포인터를 전환(`asmcgocall`)한 뒤 C ABI 규약에 맞추어 함수를 실행합니다. 이 과정 동안 OS 스레드 `M`은 C 코드에 온전히 묶이게 됩니다.

실무에서 이 두 메커니즘을 간과하면 두 가지 성능 장애를 겪게 됩니다. 첫째, 고루틴 안에서 거대한 지역 배열(예: `[32*1024]byte`)을 반복 할당하거나 깊은 재귀를 타면 2KB에서 시작해 2배씩 계속 `copystack` 복사와 포인터 보정을 수행하느라 CPU와 메모리 할당 지연이 불필요하게 커집니다. 둘째, 핫 패스 루프 안에서 짧은 C 함수(예: C 기반 해시 계산이나 소형 이미지 변환 1건)를 수만 번 호출하면 Go→C ABI 전환, `g0` 스택 스위칭, `entersyscall`/`exitsyscall` 원자 연산 비용이 실제 연산 시간보다 커져 순수 Go 구현보다 훨씬 느려집니다. 따라서 CGO 경계는 반드시 단건 루프 호출을 피하고, 슬라이스·버퍼를 **배치(Batch) 단위로 묶어 한 번의 `cgocall`에 넘기는 패턴**으로 설계해야 합니다.

```go
package main

import (
	"fmt"
	"runtime"
	"runtime/debug"
)

//go:noinline
func growStack(depth int) (byte, uint64) {
	// 프레임당 1KB 지역 배열을 두어 2KB 초기 스택의 stackguard0을 빠르게 넘깁니다.
	var frame [1024]byte
	frame[0] = byte(depth)
	if depth <= 0 {
		var peak runtime.MemStats
		runtime.ReadMemStats(&peak)
		return frame[0], peak.StackInuse
	}
	child, peakInuse := growStack(depth - 1)
	return frame[0] ^ child, peakInuse
}

func main() {
	// 과도한 재귀나 무한 스택 확장을 막기 위한 스택 상한(기본 1GB)을 8MB로 조율 예시
	prevMax := debug.SetMaxStack(8 * 1024 * 1024)
	defer debug.SetMaxStack(prevMax)

	var before runtime.MemStats
	runtime.ReadMemStats(&before)

	type result struct {
		sum       byte
		peakInuse uint64
	}
	ch := make(chan result, 1)
	go func() {
		// 2KB -> 4KB -> 8KB ... 128KB 이상으로 연속 스택 복사(copystack) 발생
		s, peak := growStack(100)
		ch <- result{sum: s, peakInuse: peak}
	}()
	res := <-ch

	fmt.Printf("checksum=%d stackInuseBefore=%dKB stackInuseAtPeak=%dKB\n",
		res.sum, before.StackInuse/1024, res.peakInuse/1024)
}
```

---

<a id="gmp-work-stealing-netpoller-and-sysmon"></a>
### `2.1` GMP 워크 스틸링, Netpoller 논블로킹 위임, 블로킹 Syscall 핸드오프(`sysmon`)

`1.9`에서 고루틴 `G`의 스택이 어떻게 동적으로 자라고 C 경계에서 `g0`로 전환되는지 살펴보았습니다. 그렇다면 Go 스케줄러는 왜 `G`를 곧장 OS 커널 스레드 `M`에 배정하지 않고, 그 중간에 논리 프로세서 **`P`**라는 추상화 계층을 하나 더 두었을까요?

Go 1.0 초기의 `G`-`M` 2계층 스케줄러는 모든 `M`이 단 하나의 전역 실행 큐와 전역 메모리 캐시를 공유했기 때문에, 멀티코어 환경에서 심각한 전역 뮤텍스 락 경합과 CPU 캐시 라인 무효화(Cache Line Bouncing)를 겪었습니다. Go 1.1에서 도입된 **`P`(Processor, 기본 개수 = `GOMAXPROCS`)**는 실행 컨텍스트의 자원을 코어 수만큼 잘게 나누어 소유함으로써 이 경합을 제거합니다. 각 `P`는 최대 **256개 슬롯**을 가진 Lock-free 순환 버퍼 형태의 **로컬 `runq`**, 방금 준비된 `G`를 L1/L2 캐시 워밍 상태로 즉시 실행하기 위한 **1슬롯 우선 큐 `runnext`**, 그리고 락 없이 소형 힙 객체를 할당하는 **`mcache`**를 보유합니다. `M`이 100개로 늘어나더라도 실제로 Go 코드를 동시에 실행할 수 있는 `M`은 `P`와 짝을 이룬 `GOMAXPROCS`개뿐이므로, 유휴 스레드들이 거대한 `mcache` 메모리를 낭비하지 않습니다.

`M`이 연결된 `P`에서 다음에 실행할 `G`를 찾는 `runtime.findRunnable` 탐색 우선순위는 지연 시간, 지역성, 공정성 사이의 균형을 정교하게 반영합니다.
1. **`P.runnext` 슬롯 확인:** 방금 `go` 문이나 채널 송신으로 깨어난 `G`가 들어 있는 최우선 슬롯을 먼저 꺼냅니다. (단, 특정 쌍이 `runnext`를 무한 핑퐁하며 로컬 큐를 굶기는 것을 막기 위해 연속 양보 횟수가 제한됩니다.)
2. **`P.runq` 로컬 큐 확인:** 현재 `P`의 256슬롯 로컬 큐에서 다른 `P`와 락 경합 없이(CAS 연산으로) `G`를 꺼냅니다.
3. **전역 `sched.runq` 주기적 확인 (매 61틱마다):** 로컬 큐 작업이 끊이지 않을 때 전역 큐에 대기 중인 `G`가 영원히 실행되지 못하는 기아(Starvation)를 막기 위해, `p.schedtick % 61 == 0` 조건이 될 때마다 로컬 큐보다 먼저 전역 `sched.runq`에서 일감을 확인합니다.
4. **Netpoller 완료 목록 조회 (`netpoll`):** `epoll`/`kqueue`/`IOCP`로부터 네트워크 소켓이나 타이머 이벤트가 준비되었다는 통지를 받은 `G`들을 회수해 실행합니다.
5. **Work Stealing (일감 훔치기):** 위 단계에서 모두 실행할 `G`를 찾지 못한 유휴 `P`는 무작위 순서로 다른 `P`를 순회하며, 상대방 로컬 `runq`에 쌓인 고루틴의 **절반**을 한 번에 훔쳐 와 코어 유휴를 최소화합니다.

실무 시스템 안정성에서 가장 결정적인 분기는 I/O 성격에 따라 스케줄러가 취하는 서로 다른 경로입니다. 네트워크 소켓 I/O(`net.Conn`, `http.Client`)는 OS 수준 논블로킹 소켓과 Netpoller를 사용하므로 `Read`/`Write`가 즉시 완료되지 않아도 OS 스레드 `M`은 전혀 블로킹되지 않고 `gopark`로 `G`만 대기 상태로 넘긴 뒤 즉시 다음 `G`를 실행합니다. 반면 일반 디스크 파일 I/O(`os.File.Read`), 일부 OS 동기 시스템 콜, 또는 CGO 함수 호출은 커널이 스레드 자체를 재울 수 있는 **블로킹 시스템 콜**입니다. 이때 `M`은 호출 직전 `entersyscall`을 통해 현재 묶여 있던 `P`의 상태를 `_Psyscall`로 변경하고 느슨하게 분리합니다. 시스템 콜이 수 마이크로초 만에 즉시 끝나면(`exitsyscall`) 방금 전의 `P`를 우선 재결합해 캐시 적중률을 보존합니다. 하지만 파일 디스크가 느리거나 NFS가 멈춰 시스템 콜이 길어지면, 백그라운드 모니터링 스레드 **`sysmon`**이 주기적으로 돌다가 `_Psyscall` 상태로 오래 머문 `P`를 감지하고 **`retake`**를 실행해 그 `P`를 빼앗아 유휴 `M`(없으면 새 `M` 생성)에 **핸드오프(Handoff)**합니다. 덕분에 하나의 블로킹 디스크 읽기가 전체 CPU 코어의 고루틴 실행을 막지 않습니다.

그러나 바로 이 Syscall 핸드오프 메커니즘 때문에 실무에서 치명적인 프로세스 패닉 장애가 터지곤 합니다. 느린 디스크 I/O, NFS 장애, 외부 CGO 라이브러리 호출, 혹은 `runtime.LockOSThread()`가 동시 요청 수만큼 무제한으로 폭주하면, 각 블로킹 호출마다 `M`이 1개씩 묶이고 `sysmon`이 계속 새 `M`을 만들어 `P`를 핸드오프하게 됩니다. 결국 생성된 OS 커널 스레드 수가 `runtime/debug.SetMaxThreads` 기본 상한인 **10,000개**를 넘는 순간 런타임이 `runtime: program exceeds 10000-thread limit` 패닉을 일으키며 서버가 즉시 다운됩니다. 따라서 네트워크 I/O와 달리 블로킹 파일 I/O나 CGO 호출 구간 앞단에는 반드시 버퍼 채널 세마포어나 고정 크기 워커 풀을 두어 동시 실행 상한을 통제해야 합니다.

```go
package main

import (
	"fmt"
	"runtime"
	"runtime/debug"
	"sync"
	"sync/atomic"
	"time"
)

func main() {
	// 기본 OS 스레드 한도는 10,000개이며, 블로킹 syscall/CGO 폭주 시 이를 초과해 패닉할 수 있습니다.
	prevMaxThreads := debug.SetMaxThreads(10000)
	defer debug.SetMaxThreads(prevMaxThreads)

	const totalTasks = 32
	const maxBlockingConcurrency = 4

	// 블로킹 파일 I/O나 CGO 호출 앞단에 세마포어를 두어 P에서 분리되는 M 폭증을 차단합니다.
	sem := make(chan struct{}, maxBlockingConcurrency)
	var active, peak atomic.Int64
	var wg sync.WaitGroup

	for i := 0; i < totalTasks; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			sem <- struct{}{}
			defer func() { <-sem }()

			cur := active.Add(1)
			for {
				old := peak.Load()
				if cur <= old || peak.CompareAndSwap(old, cur) {
					break
				}
			}
			// 블로킹 시스템 콜 또는 CGO 작업 구간을 모사합니다.
			time.Sleep(2 * time.Millisecond)
			active.Add(-1)
		}()
	}

	wg.Wait()
	fmt.Printf("GOMAXPROCS=%d maxBlockingPeak=%d\n", runtime.GOMAXPROCS(0), peak.Load())
}
```

---

<a id="async-preemption-sigurg-and-gomaxprocs-cfs"></a>
### `2.4` Go 1.14+ 시그널 기반 비동기 선점(`SIGURG`)과 컨테이너 `GOMAXPROCS` CFS 스로틀링

`2.1`에서 `sysmon`이 블로킹 시스템 콜에 빠진 `M`으로부터 `P`를 회수한다는 점을 확인했습니다. 그렇다면 이번에는 "시스템 콜도 호출하지 않고 다른 함수도 부르지 않는 순수 CPU 무한 루프가 `P` 하나를 꽉 붙잡고 놓지 않으면 어떻게 될까?"라는 질문과, 그 `P`의 개수(`GOMAXPROCS`)가 컨테이너 CPU 제한과 어긋날 때 어떤 레이턴시 장애가 터지는지를 살펴봅니다.

Go 1.13 이하 버전에서는 고루틴 선점 검사가 `1.9`에서 다룬 함수 프롤로그의 스택 가드(`stackguard0 == stackPreempt`)에만 의존하는 **협력적 선점(Cooperative Preemption)** 모델이었습니다. 따라서 `for { i++ }`처럼 함수 호출이 전혀 없는 타이트 루프에 진입하면 `sysmon`이 선점 플래그를 세워도 루프가 프롤로그를 영원히 만나지 못해 해당 `P`를 무한정 독점했습니다. 더 치명적인 문제는 GC가 Stop-The-World(STW) 단계로 들어가기 위해 모든 `P`가 안전 지점(Safe Point)에 멈추기를 기다릴 때, 타이트 루프를 도는 단 하나의 고루틴 때문에 전체 서비스가 멈춰 버리는 장애였습니다.

이를 근본적으로 개선하기 위해 Go 1.14부터 **시그널 기반 비동기 선점(Asynchronous Preemption)**이 도입되었습니다. `sysmon` 백그라운드 스레드가 특정 `G`가 **10ms(`forcePreemptNS`)** 이상 연속으로 CPU를 점유하고 있음을 감지하면, 해당 `M`에 Unix 계열 기준 **`SIGURG`** OS 시그널을 보냅니다(Windows는 `SuspendThread`/`GetThreadContext` 사용). `M`의 시그널 핸들러(`sighandler`)는 커널이 저장해 둔 스레드 컨텍스트의 명령 포인터(`PC`)를 런타임 내부 함수 **`asyncPreempt`**로 덮어쓰고 복귀합니다. 복귀 직후 `asyncPreempt`는 현재 `G`의 모든 CPU 레지스터 상태를 스택에 안전하게 밀어 넣은 뒤 스케줄러(`gopreempt_m`)에 `G`를 반납하고, `P`가 다음 대기 중인 `G`를 실행하도록 넘깁니다.

단, 비동기 선점이라고 해서 아무 명령어 위치에서나 임의로 멈출 수 있는 것은 아닙니다. 런타임 내부 락 보유 중이거나 할당기(`mallocgc`), GC Write Barrier 수행 중처럼 GC가 스택 맵을 안전하게 해석할 수 없는 **Unsafe Point**에서는 시그널을 받아도 즉시 선점하지 않고 복귀합니다. 또한 Go 런타임은 `SIGURG`를 `SA_RESTART` 플래그로 등록하지만, CGO로 링크된 외부 C 라이브러리가 시스템 콜 `EINTR` 재시도를 누락하면 간헐적 I/O 에러가 발생할 수 있습니다.

한편 **`GOMAXPROCS`와 컨테이너 Linux CFS CPU Throttling**의 충돌은 Go 백엔드에서 가장 흔한 꼬리 지연 원인입니다. 64코어 호스트 위의 Kubernetes Pod에 `limits.cpu: "2"`(cgroup v1 `cpu.cfs_quota_us` = 200ms / `cpu.cfs_period_us` = 100ms 또는 cgroup v2 `cpu.max`)가 설정된 경우를 살펴봅니다.

- **Go 1.24 이하:** `runtime.NumCPU()`와 기본 `GOMAXPROCS`는 cgroup을 보지 않고 호스트 전체 논리 코어 수(`64`)를 읽습니다. 2코어 컨테이너 안에 64개 `P`와 약 16개(25%) GC 워커가 생성되어 100ms 주기 초반 몇 ms 만에 200ms CPU 시간을 소진하면, Linux CFS가 남은 90ms 이상 컨테이너의 **모든 스레드를 강제 정지(Throttle)**시킵니다. 평균 CPU 사용률은 40% 미만인데 P99 레이턴시만 100ms 단위로 튀는 장애가 터집니다. Go 1.24 이하에서는 `go.uber.org/automaxprocs`를 `main`에 임포트해 cgroup 쿼터 기준 **내림(floor, 최소 1)** 값으로 고정합니다.
- **Go 1.25+ 내장 컨테이너 인지 (`containermaxprocs` & `updatemaxprocs`):** Go 1.25부터는 `go.mod` 버전이 1.25 이상일 때 **`GODEBUG=containermaxprocs=1,updatemaxprocs=1`**이 기본 활성화되어(1.24 이하 호환 모드는 `=0`), 런타임이 직접 `cpu.max` / `cpu.cfs_quota_us`를 읽어 `GOMAXPROCS`를 산정하고 쿼터 변경 시 최대 초당 1회 동적 갱신합니다. 단, `automaxprocs`(내림, 최소 1)와 달리 Go 1.25+ 내장 로직은 소수점 쿼터를 **올림(round up)**하고 논리 코어/어피니티가 2 이상인 한 **최소 `2`를 유지**합니다(예: `0.5`·`1.5` vCPU → `2`). 또한 환경 변수 `GOMAXPROCS`나 코드에서 `runtime.GOMAXPROCS(n)`을 수동 호출하면(`automaxprocs` 포함) 자동 갱신이 비활성화되므로(`runtime.SetDefaultGOMAXPROCS()`로 복구 가능), 업그레이드 시 `automaxprocs` 중복 여부를 반드시 점검해야 합니다.

```go
package main

import (
	"fmt"
	"runtime"
	"sync/atomic"
	"time"
)

func main() {
	// 단일 P 환경에서도 Go 1.14+ SIGURG 비동기 선점이 동작하는지 확인합니다.
	prev := runtime.GOMAXPROCS(1)
	defer runtime.GOMAXPROCS(prev)

	var stop atomic.Bool
	var iterations atomic.Uint64
	loopDone := make(chan struct{})

	go func() {
		defer close(loopDone)
		var local uint64
		// 함수 호출이나 명시적 runtime.Gosched()가 없는 CPU 타이트 루프
		for !stop.Load() {
			local++
		}
		iterations.Store(local)
	}()

	start := time.Now()
	// 타이트 루프가 단일 P를 점유 중이어도 sysmon이 10ms+ 경과 시 SIGURG로 선점해
	// 메인 고루틴의 타이머 복귀와 stop 플래그 설정이 차단되지 않습니다.
	time.Sleep(25 * time.Millisecond)
	stop.Store(true)
	<-loopDone

	fmt.Printf("GOMAXPROCS=%d iterations=%d elapsed=%v\n",
		runtime.GOMAXPROCS(0), iterations.Load(), time.Since(start).Round(time.Millisecond))
}
```

---

<a id="tricolor-mark-sweep-and-hybrid-write-barrier"></a>
### `2.7` 3색 병행 마크-스위프 GC와 Hybrid Write Barrier 동작 원리

> **선행 기저:** [web/nodejs-nestjs.md](../web/nodejs-nestjs.md) Ch 3.1의 V8 세대별(Generational) Scavenge·압축 GC와 달리, Go는 구획 1(1.4)의 탈출 분석으로 단명 객체 대다수를 스택에서 즉시 소거하므로 비세대(Non-generational)·비압축 병행 GC와 크기 등급별 할당기(mcache/mspan)를 채택합니다.

`2.4`에서 선점과 `GOMAXPROCS`를 다룰 때 전체 CPU의 25%가 병행 GC 마킹 워커에 배정된다는 점을 짚었습니다. 이제 Go 런타임이 애플리케이션 고루틴(Mutator)의 실행을 거의 멈추지 않고 동시에 달리면서, 어떻게 변하는 힙 참조 그래프에서 살아 있는 객체를 단 하나도 놓치지 않고 회수하는지 내부 알고리즘을 해부합니다.

Go의 메모리 할당기는 `P`별 로컬 캐시(`mcache`), 크기 등급(Size Class)별 `mspan`, 중앙 풀(`mcentral`/`mheap`)로 구성됩니다. 객체를 이동·압축하지 않는 대신 크기 등급 단위로 단편화를 억제하며, 포인터가 전혀 없는 타입(`[]byte`, `[]int64`, 순수 값 구조체)은 **`noscan` `mspan`**에 분리 배치해 GC 마킹 스캔 대상에서 완전히 제외합니다.

**3색 병행 마크-스위프** GC는 힙 객체를 **White**(미방문·회수 대상), **Gray**(방문 완료·자식 포인터 스캔 대기), **Black**(자식 스캔까지 완료·생존 확정)으로 구분합니다. 문제는 마킹 중 Mutator 고루틴이 포인터를 바꿔 **Black 객체가 White 객체를 새로 가리키는 동시에 그 White 객체로 향하던 기존 Gray 경로가 끊기면**, 살아 있는 객체가 잘못 회수된다는 점입니다. 이를 막으려면 **Strong Tri-color Invariant**(Black→White 직접 참조 금지) 또는 **Weak Tri-color Invariant**(Black→White가 있더라도 다른 Gray 경로가 남아 있음)가 성립해야 합니다.

Go 1.8+ **Hybrid Write Barrier**는 과거 Dijkstra 삽입 장벽만 쓰던 시절 Mark Termination 단계에서 전체 스택을 STW로 재스캔하던(수십 ms 정지) 비용을 없애기 위해 Yuasa 삭제 장벽과 Dijkstra 삽입 장벽을 결합했습니다. 힙 포인터 쓰기 `*slot = ptr` 시 ① 기존 `*slot`이 가리키던 대상을 Gray로 칠하고, ② 새 `ptr`도 현재 스택이 아직 스캔되지 않았을 때만 Gray로 칠합니다. 마킹 시작 시 스택을 단 한 번 스캔해 Black으로 고정하고 마킹 중 신규 할당도 Black으로 처리(Allocate Black)하므로, 스택 쓰기 장벽 비용 없이 STW 일시 정지가 보통 **수백 마이크로초 이내**로 유지됩니다.

단, 마킹 중 Black으로 할당·보호된 객체가 마킹 직전 수명을 다해도 이번 사이클에 남는 **Floating Garbage**가 생깁니다. 더 주의할 장애는 **Mark Assist**입니다. 평소 GC 워커는 CPU의 25%만 사용하려 하지만, 힙 할당 속도가 마킹 속도를 앞지르면 런타임이 **요청 고루틴을 멈춰 직접 마킹을 돕게 한 뒤에야** 할당을 허용합니다. 수백만 개 포인터를 품은 `map[string]*Session` 캐시를 들고 있으면 매 GC마다 Mark Assist가 발동해 P99 꼬리 지연이 치솟으므로, 대용량 캐시는 포인터 없는 값 타입·오프셋 인덱스(`noscan`)나 바이트 직렬화로 설계해야 합니다.

```go
package main

import (
	"fmt"
	"runtime"
	"time"
)

type ptrNode struct {
	val  int64
	next *ptrNode
}

type valNode struct {
	val  int64
	next int32 // 포인터 대신 슬라이스 오프셋 사용 -> noscan mspan 배치
}

func benchPtrGC(n int) time.Duration {
	ptrs := make([]*ptrNode, n)
	for i := range ptrs {
		ptrs[i] = &ptrNode{val: int64(i)}
	}
	start := time.Now()
	runtime.GC()
	d := time.Since(start)
	runtime.KeepAlive(ptrs)
	return d
}

func benchValGC(n int) time.Duration {
	vals := make([]valNode, n)
	for i := range vals {
		vals[i] = valNode{val: int64(i), next: int32(i + 1)}
	}
	start := time.Now()
	runtime.GC()
	d := time.Since(start)
	runtime.KeepAlive(vals)
	return d
}

func main() {
	const n = 500_000
	dPtr := benchPtrGC(n)
	runtime.GC() // 직전 포인터 힙 정리 후 순수 noscan 비교
	dVal := benchValGC(n)
	fmt.Printf("ptrGC=%v valGC(noscan)=%v\n",
		dPtr.Round(time.Microsecond), dVal.Round(time.Microsecond))
}
```

---

<a id="gc-pacer-gogc-gomemlimit-and-sync-pool"></a>
### `2.9` GC Pacer(`GOGC` vs `GOMEMLIMIT`) OOM 방어와 `sync.Pool` Victim Cache 재사용 규율

`2.7`에서 GC 마킹 원리와 포인터 밀도의 영향을 확인했다면, 이제 남은 질문은 **"GC 발동 주기를 어떻게 조율해 컨테이너 `OOMKilled`를 막고, 아예 GC로 가는 임시 할당 자체를 어떻게 안전하게 재사용할 것인가"**입니다.

첫 번째 축인 **`GOGC`**(`debug.SetGCPercent`, 기본 `100`)는 직전 생존 힙(`live heap`) 대비 허용할 신규 할당 비율을 정합니다. `GOGC=100`에서 생존 힙이 200MB면 다음 GC 목표는 `400MB`가 됩니다. `GOGC`를 `200~400`으로 높이면 GC 빈도는 줄지만, 평소 생존 힙이 400MB인 서비스가 트래픽 스파이크로 600MB를 찍는 순간 목표 힙이 `1.2GB`로 튀어 `1GiB` 컨테이너에서 **`OOMKilled`**로 죽습니다.

이를 막는 Go 1.19+ **`GOMEMLIMIT`**(`debug.SetMemoryLimit`)은 런타임 관리 총 메모리(`MemStats.Sys - MemStats.HeapReleased`; CGO C 메모리·직접 `mmap`·바이너리 제외)의 **Soft Limit**을 지정합니다. 실무에서는 컨테이너 한도의 **80~85%**(예: `1GiB` → `850MiB`)를 `GOMEMLIMIT`으로 두고 `GOGC`를 `200~400`으로 높여 GC 횟수와 피크 메모리를 함께 제어합니다. 만약 생존 힙이 `GOMEMLIMIT` 코앞까지 차오르면 매 할당마다 GC가 도는 **GC Thrashing**이 우려되는데, 런타임은 `GOMEMLIMIT`에 의한 추가 GC CPU 사용량을 전체의 **최대 50%**로 제한해 애플리케이션이 완전히 멈추지 않도록 방어합니다(Soft Limit인 이유입니다).

할당 자체를 줄이는 **`sync.Pool`**은 `P`별 `poolLocal`을 두어 경합을 줄입니다. `Get()`은 ① 현재 `P`의 `private`(락 불필요) → ② `shared` 큐(Lock-free Pop) → ③ 타 `P`의 `shared` Steal → ④ 직전 GC의 **`victim` 풀** → ⑤ `New()` 순으로 찾습니다. Go 1.13+ **Victim Cache**는 GC 시 기존 `local` 풀을 바로 비우지 않고 `victim`으로 1세대 강등해 GC 직후 Cold Start 스파이크를 완화합니다. 단, 실무에서는 다음 3대 규율을 반드시 지켜야 합니다.
1. **사용 전·후 `Reset()` 필수:** `bytes.Buffer` 등을 초기화 없이 반납·재사용하면 이전 사용자의 민감 데이터가 다음 요청에 유출됩니다.
2. **거대 버퍼 반환 상한선 강제:** 16MB 스파이크로 커진 버퍼를 그대로 `Put`하면 평상시에도 16MB가 풀에 상주하므로, `buf.Cap() <= 64*1024`처럼 상한을 넘긴 버퍼는 버려야 합니다.
3. **포인터 슬라이스 `clear(s)` 후 `s[:0]`:** `[]*Entry`를 `s[:0]`만 하면 backing array에 남은 포인터가 GC 회수를 막으므로 Go 1.21+ **`clear(s)`**로 먼저 비워야 합니다.

한편 비메모리 자원(OS FD 등)을 GC에 연동해 정리해야 한다면 순환 참조에 취약한 `runtime.SetFinalizer` 대신 **Go 1.24+ `runtime.AddCleanup`**을 사용하며(`ptr` 역참조 금지), 함수 인자가 마지막 언급 직후 조기 회수되지 않도록 리소스 전달 직후 **`runtime.KeepAlive`**를 호출합니다. 이렇게 스택·힙과 GC 조율을 마쳤다면, 구획 3에서는 여러 고루틴이 **채널(`hchan`)과 `select`, 메모리 모델**로 안전하게 협업하는 원리를 해부합니다.

```go
package main

import (
	"bytes"
	"fmt"
	"runtime"
	"runtime/debug"
	"sync"
)

type item struct{ id int }

var bufPool = sync.Pool{
	New: func() any { return new(bytes.Buffer) },
}

func processPayload(payload []byte) []byte {
	buf := bufPool.Get().(*bytes.Buffer)
	buf.Reset() // 1) 이전 요청 잔여 데이터 오염 차단
	defer func() {
		// 2) 64KB 초과 버퍼는 반환하지 않고 버려 풀의 메모리 비대화(Bloat) 방지
		if buf.Cap() <= 64*1024 {
			buf.Reset()
			bufPool.Put(buf)
		}
	}()

	buf.Write(payload)
	out := make([]byte, buf.Len())
	copy(out, buf.Bytes())
	return out
}

func resetPointerSlice(entries []*item) []*item {
	// 3) s[:0]만 하면 backing array의 포인터가 남아 GC 회수를 막으므로 clear 필수
	clear(entries)
	return entries[:0]
}

func main() {
	prevLimit := debug.SetMemoryLimit(850 * 1024 * 1024)
	defer debug.SetMemoryLimit(prevLimit)
	prevGOGC := debug.SetGCPercent(200)
	defer debug.SetGCPercent(prevGOGC)

	res := processPayload([]byte("hello-pool"))
	batch := resetPointerSlice([]*item{{id: 1}, {id: 2}})

	// Go 1.24+ runtime.AddCleanup: 순환 참조 안전·병렬 정리 (KeepAlive로 조기 회수 방지)
	holder := &item{id: 99}
	runtime.AddCleanup(holder, func(id int) {
		_ = id
	}, holder.id)
	runtime.KeepAlive(holder)

	fmt.Printf("len=%d batchLen=%d\n", len(res), len(batch))
}
```

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **M:N GMP & Netpoller** | 동기식 직선 코드를 런타임 Netpoller와 결합해 `gopark`로 `G`만 파킹 | 종료 신호/타임아웃 없는 대기 고루틴 누적으로 고루틴 누수·OOM 발생 | 동시성 경계마다 `context.Context` 취소·타임아웃 및 워커 상한 배치 |
| **2KB 연속 스택 & CGO** | `stackguard0` 초과 시 `copystack` 2배 복사·포인터 보정(CGO는 `g0` 전환) | 깊은 재귀/대형 지역 배열 반복 복사, 루프 내 단건 CGO 호출로 성능 급락 | 핫 패스 대형 지역 배열 회피 및 CGO 경계 호출을 배치(Batch) 단위로 통합 |
| **워크 스틸링 & `sysmon`** | `P` 로컬 `runq`(256)+`runnext` 우선 탐색, 61틱마다 전역 큐, 블로킹 시 `retake` | 블로킹 파일 I/O·CGO 폭주 시 분리된 `M`이 `SetMaxThreads`(10,000) 초과 패닉 | 디스크 I/O·CGO 앞단에 세마포어/고정 워커 풀 배치로 동시 `M` 생성 제한 |
| **비동기 선점 & `GOMAXPROCS`** | 10ms+ 점유 시 `SIGURG` → `asyncPreempt`, Go 1.25+ `containermaxprocs` 기본 인지 | Go 1.24 이하 컨테이너 `GOMAXPROCS` 과다로 Linux CFS Throttling P99 급등 | Go 1.24 이하 `automaxprocs` 적용, Go 1.25+ 수동 호출 충돌 및 최소 2 보정 점검 |
| **3색 GC & Write Barrier** | Hybrid Write Barrier로 스택 재스캔 STW 제거, `noscan` span 스캔 생략 | 포인터 밀집 대형 캐시로 마킹 워커(25%)+Mark Assist 발동해 꼬리 지연 급증 | 대용량 캐시는 포인터 없는 값 타입/오프셋 인덱스(`noscan`) 또는 직렬화 저장 |
| **`GOMEMLIMIT` & `sync.Pool`** | Soft Limit 도달 시 GC Pacer 앞당김(CPU 50% 상한), `P` 로컬+Victim Cache 재사용 | `GOGC` 단독 사용 시 스파이크 OOM, `sync.Pool` 미초기화 시 데이터 유출·메모리 비대화 | `GOMEMLIMIT`을 한도 80~85%로 설정, `Reset()`+`Cap()` 상한+포인터 슬라이스 `clear()` |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 네트워크 I/O와 디스크 파일 I/O를 만났을 때 Go GMP 스케줄러의 동작은 어떻게 다른가요?**
>   **A.** 네트워크 I/O는 논블로킹 소켓과 Netpoller를 통해 `gopark`로 고루틴 `G`만 대기 상태로 빼고 스레드 `M`은 즉시 다른 `G`를 실행하지만, 블로킹 파일 I/O는 `M` 자체가 잠들므로 `entersyscall`로 `M`과 `P`를 분리한 뒤 `sysmon`이 `retake`로 `P`를 회수해 다른 `M`에 핸드오프합니다.
> * **Q. Go 1.25+ 컨테이너 환경으로 올렸는데도 `GOMAXPROCS` 설정을 신경 써야 하는 이유가 무엇인가요?**
>   **A.** Go 1.25+ 내장 `containermaxprocs`는 소수점 cgroup CPU 쿼터를 올림하고 논리 코어가 2 이상이면 최소 `2`로 고정하며, 기존 `uber-go/automaxprocs`나 `runtime.GOMAXPROCS` 수동 호출이 남아 있으면 자동 동적 갱신이 즉시 비활성화되기 때문입니다.
> * **Q. Go 1.8+ Hybrid Write Barrier가 STW 시간을 획기적으로 줄인 핵심 원리는 무엇인가요?**
>   **A.** 마킹 시작 시 스택을 한 번만 Black으로 스캔하고 힙 포인터 쓰기에만 삭제·삽입 장벽을 결합해 스택 쓰기 장벽 비용을 없애면서도 Mark Termination 단계의 전체 스택 재스캔 STW를 제거했기 때문입니다.
> * **Q. `sync.Pool`에 `bytes.Buffer`나 포인터 슬라이스를 반납할 때 `s = s[:0]`만 하면 왜 위험한가요?**
>   **A.** `bytes.Buffer`는 `Reset()` 없이 반납하면 이전 요청의 민감 데이터가 다음 요청에 노출되고 스파이크로 커진 버퍼가 메모리를 영구 점유할 수 있으며, 포인터 슬라이스는 `clear(s)` 없이 길이만 줄이면 backing array에 남은 포인터가 객체의 GC 회수를 막기 때문입니다.

---

# Part 2. 동시성 프리미티브, 메모리 모델, 구조적 수명 주기 제어

## 구획 3. 채널(`hchan`), `select` 공정성, 메모리 모델, 고루틴 누수 방어 (`3.1 → 4.3`)

---

<a id="hchan-ring-buffer-sudog-and-close"></a>
### `3.1` 채널 런타임(`runtime.hchan`) 해부: 링 버퍼, `sudog` 대기열, Direct Stack Copy와 `close` 브로드캐스트

구획 2(`2.1`)에서 고루틴이 I/O나 동기화 대기를 만나면 `gopark`로 OS 스레드(`M`)에서 분리되고, 조건이 충족되면 `goready`로 다시 런큐에 복귀하는 스케줄러 양보 메커니즘을 살펴보았습니다. Go가 "메모리를 공유해 통신하지 말고, 통신으로 메모리를 공유하라"는 CSP 모델을 실행할 때, 바로 이 `gopark`/`goready` 위에서 고루틴 간 데이터 전달과 대기열 관리를 직접 중재하는 런타임 핵심 구조체가 `runtime.hchan`입니다.

`make(chan T, size)`를 호출하면 Go 런타임은 힙(Heap) 메모리에 `runtime.hchan` 구조체를 할당하고, `size > 0`인 경우 원형 링 버퍼(`buf`) 공간을 함께 확보합니다. 이때 원소 타입 `T`가 포인터를 포함하지 않는 값 타입이라면 `hchan` 헤더와 버퍼 배열을 단일 힙 블록에 연속 할당해 캐시 지역성을 높이고 가비지 컬렉터(GC)의 포인터 스캔 비용을 줄입니다. `hchan`이 채널 연산을 조율하기 위해 유지하는 핵심 필드는 다음과 같습니다.

* **`buf`와 `dataqsiz`, `qcount`:** `buf`(`unsafe.Pointer`)는 최대 `dataqsiz`(`cap(ch)`)개의 원소를 순환 저장하는 고정 길이 링 버퍼 배열이며, `qcount`는 현재 버퍼에 적재된 원소 개수(`len(ch)`)를 추적합니다.
* **`sendx`와 `recvx`:** 다음 송신 쓰기가 기록될 슬롯 인덱스와 다음 수신 읽기가 꺼내 갈 슬롯 인덱스입니다. 배열 끝에 도달하면 다시 `0`으로 되감겨 할당 없이 `O(1)` 순환을 유지합니다.
* **`recvq`와 `sendq` (`waitq`):** 채널이 비어 있거나 가득 차서 당장 진행하지 못한 고루틴(`G`)과 송수신 데이터 슬롯 포인터(`elem`)를 함께 감싼 `sudog` 노드의 양방향 연결 리스트입니다.
* **`lock`과 `closed`:** `lock`은 `hchan` 내부의 링 버퍼 인덱스와 `recvq`/`sendq` 조작을 직렬화하는 런타임 내부 경량 뮤텍스이며(`sync.Mutex`와는 별개의 런타임 전용 락), `closed`는 채널이 닫혔는지 기록하는 상태 플래그입니다.

채널 송신(`ch <- v`) 경로에서 가장 주목해야 할 런타임 최적화는 **`sendDirect`(Direct Stack Copy)**입니다. 송신 측이 `hchan.lock`을 획득해 `recvq`를 확인했을 때 이미 대기 중인 수신 고루틴(`sudog`)이 존재하면, 런타임은 링 버퍼(`buf`)를 아예 거치지 않습니다. 일반적인 버퍼 경로처럼 송신자 값을 힙의 `buf`에 복사한 뒤 수신자가 깨어나 다시 자신의 스택으로 복사하는 2단계 비용 대신, `sendDirect`가 송신 측 변수의 값을 대기 중인 수신자 고루틴의 스택 슬롯 주소(`sudog.elem`)에 **`memmove`로 단 1회 직접 복사**합니다. 이는 Go 메모리 안전 모델에서 한 고루틴이 다른 고루틴의 스택 메모리에 직접 기록하는 유일한 예외적 안전 경로이며, `hchan.lock` 보호와 GC 쓰기 장벽(Write Barrier)을 동반해 힙·스택 참조 불변식을 유지합니다.

반대로 `recvq`가 비어 있고 `qcount < dataqsiz`라면 송신 값은 `buf[sendx]`에 복사된 뒤 `sendx`와 `qcount`만 갱신하고 블로킹 없이 즉시 반환합니다. 언버퍼드 채널(`dataqsiz == 0`)이거나 버퍼가 가득 찬 상태(`qcount == dataqsiz`)라면, 현재 고루틴 `G`를 `sudog`로 감싸 `sendq`에 연결한 뒤 `lock`을 풀고 `gopark`를 호출해 CPU를 반납합니다.

| 채널 상태 | 송신(`ch <- v`) | 수신(`v, ok := <-ch`) | `close(ch)` | 실무 설계 원칙 |
| :--- | :--- | :--- | :--- | :--- |
| **`nil` 채널** | 영구 블로킹(`gopark`) | 영구 블로킹(`gopark`) | `panic` 발생 | `select` 동적 비활성화에 활용 |
| **열린 채널** | 버퍼/대기자 없으면 블로킹 | 버퍼/송신자 없으면 블로킹 | `closed=1`, `recvq` 전원 기상 | 기본 크기 `0` 또는 `1` 유지 |
| **닫힌 채널** | 즉시 `panic` 발생 | 잔여 버퍼 소진 후 제로 값(`ok=false`) 즉시 반환 | 즉시 `panic` 발생 | 반드시 송신자 단독 닫기 준수 |

실무에서 자주 터지는 설계 오류는 두 가지입니다. 첫째, 대기열이 넘칠 것을 우려해 `make(chan Job, 10000)`처럼 근거 없는 대형 버퍼를 두는 습관입니다. 소비자가 느려져도 생산자가 버퍼를 채우기 전까지 막히지 않으므로 **백프레셔(Backpressure)**가 사라지고, 수만 건의 요청 객체가 힙에 쌓여 GC 부하와 타임아웃 연쇄 장애로 번집니다. 기본 크기는 **`0`(동기 핸드오프) 또는 `1`(신호/단일 소유권 전달)**로 두고, 상한이 검증된 구간에서만 제한적 크기 `N`을 둡니다. 둘째, 닫힌 채널에 송신하거나 중복 `close`를 호출하면 즉시 `panic`이 발생하므로, 채널 닫기는 항상 **송신자(또는 모든 송신자 종료 후 단일 조율자)의 단독 책임**으로 제한해야 합니다.

한편 `close(done)`은 Go에서 가장 간결한 **1:N 브로드캐스트** 수단입니다. 값 송신은 `recvq`에서 `sudog` 단 `1`개만 깨우지만, `close(done)`은 `recvq`에 매달린 **`N`개의 팔로워 `sudog`를 락 경합 없이 `O(1)`에 모두 분리해 `goready`로 일제히 깨웁니다**. 실제로 멱등성 미들웨어(`idemguard` 패턴)의 `PolicyWaitAndReplay` 모드에서 리더 고루틴이 결과 저장 후 `once.Do`나 `!entry.closed` 가드 아래 `close(entry.done)`을 1회 실행하면 `<-waitCh`에서 잠들었던 팔로워들이 폴링 없이 즉시 깨어나 캐시된 응답을 리플레이합니다.

```go
package main

import (
	"fmt"
	"sync"
)

type Coalescer struct {
	mu     sync.Mutex
	once   sync.Once
	done   chan struct{}
	result string
}

func NewCoalescer() *Coalescer {
	return &Coalescer{done: make(chan struct{})}
}

// Complete는 결과를 기록한 뒤 close(done)으로 대기 중인 모든 팔로워를 일제히 깨움
func (c *Coalescer) Complete(val string) {
	c.mu.Lock()
	c.result = val
	c.mu.Unlock()

	// 중복 close 패닉을 막기 위해 단 1회만 닫음 (close 이후 모든 <-done 즉시 반환)
	c.once.Do(func() {
		close(c.done)
	})
}

func (c *Coalescer) Wait() string {
	<-c.done // close(done) 완료 후 깨어나므로 앞서 기록된 result를 안전하게 관측
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.result
}

func main() {
	handoff := make(chan string) // 크기 0: 수신자가 준비될 때까지 송신 측에 백프레셔 전달
	c := NewCoalescer()

	var wg sync.WaitGroup
	for id := range 3 {
		wg.Add(1)
		go func(workerID int) {
			defer wg.Done()
			fmt.Printf("follower-%d got %s\n", workerID, c.Wait())
		}(id)
	}

	go func() {
		// 수신 고루틴이 대기 중이면 sendDirect가 링 버퍼 없이 스택으로 직접 복사
		handoff <- "leader-payload"
	}()

	c.Complete(<-handoff)
	wg.Wait()
}
```

---

<a id="selectgo-fairness-and-nil-channel"></a>
### `3.4` `select` 런타임(`selectgo`) 의사 난수 공정성과 `nil` 채널 동적 비활성화

단일 채널의 송수신과 닫힘 전파가 `hchan` 내부 락 아래 처리된다면, 실제 프로덕션 워커와 네트워크 핸들러는 작업 큐, 취소 신호(`ctx.Done()`), 주기 타이머(`ticker.C`) 등 **여러 채널을 동시에 감시**해야 합니다. Go에서 다중 채널 경합을 조율하는 구문이 `select`이며, 컴파일러는 이를 런타임의 `runtime.selectgo` 호출로 낮춥니다.

`selectgo`는 다중 채널 간 교차 데드락과 특정 채널 기아를 동시에 막기 위해 정교한 4단계 알고리즘으로 동작합니다.

1. **주소 기반 락 순서 정규화(`lockorder`):** 고루틴 A가 `select { case <-ch1: case <-ch2: }`를 실행하고 동시에 고루틴 B가 `select { case <-ch2: case <-ch1: }`를 실행할 때, 각자 선언 순서대로 `hchan.lock`을 잡으면 고전적인 AB-BA 교차 데드락이 발생합니다. `selectgo`는 데드락 순환 대기를 방지하기 위해 참여한 모든 `scase` 채널 포인터의 **메모리 주소(`uintptr`)를 힙 정렬(Heapsort)로 오름차순 정렬**하고 중복 채널을 정리한 뒤 고정된 전역 순서로 일괄 잠급니다.
2. **의사 난수 셔플(`pollorder`와 `cheaprandn`):** 여러 `case`가 동시에 준비되어 있을 때 소스 코드 위에서 아래 순서로 검사하면 상위 `case`만 반복 선택되어 하위 채널이 굶는 **기아(Starvation)**가 일어납니다. `selectgo`는 `cheaprandn`(구 `fastrandn`) 기반의 Fisher-Yates 셔플로 `pollorder` 배열을 매 호출마다 무작위로 섞어, 모든 준비된 분기가 균등한 확률로 선택되게 만듭니다.
3. **다중 큐 동시 등록 및 `gopark`:** `pollorder`를 순회해도 즉시 실행할 수 있는 `case`가 없고 `default` 절도 없다면, 현재 고루틴 `G`는 감시 대상인 **모든 유효 채널의 `recvq`/`sendq`에 자신의 `sudog` 노드를 동시에 연결**하고 `lockorder` 역순으로 락을 푼 뒤 `gopark`로 잠듭니다. (`default`가 있으면 잠들지 않고 곧바로 `default` 분기를 실행합니다.)
4. **기상과 잔여 `sudog` 일괄 정리:** 대기 중이던 채널 가운데 어느 하나가 송수신 또는 `close`로 `goready`를 호출해 깨어나면, `selectgo`는 다시 `lockorder` 순으로 락을 잡은 뒤 선택된 1개 채널을 제외한 **나머지 모든 채널 대기열에서 앞서 매달았던 `sudog`를 `dequeueSudoG`로 제거**하고 해당 `case` 인덱스를 반환합니다.

이 동작 원리를 이해하면 실무 Fan-in 병합 루프에서 왜 CPU 100% 장애가 터지는지 한눈에 보입니다. 두 채널 `ch1`, `ch2`의 이벤트를 하나로 합치는 `for { select { ... } }` 루프에서, `ch1`이 먼저 닫혀 `v, ok := <-ch1`이 `ok == false`를 반환했다고 가정합니다. 표 `3.1`에서 확인했듯이 **닫힌 채널은 블로킹하지 않고 제로 값과 `false`를 즉시 반환**합니다. 만약 `!ok` 분기에서 `ch1`을 그대로 두면, 다음 루프의 `select`에서도 `ch1`이 항상 준비된 상태로 판정되어 0나노초 간격으로 `ch1`만 반복 선택하며 CPU 코어 하나를 100% 점유하는 무한 스핀 루프에 빠집니다.

해법은 `nil` 채널의 성질을 이용한 **동적 케이스 비활성화**입니다. Go에서 `nil` 채널에 대한 송신과 수신은 영구 블로킹으로 정의되어 있으므로 `selectgo`가 준비된 후보에서 제외합니다. 따라서 `!ok`를 감지한 즉시 지역 변수에 **`ch1 = nil`**을 대입하면 다음 반복부터 해당 `case`만 깔끔하게 꺼지며, 루프 조건을 `for ch1 != nil || ch2 != nil`로 두면 모든 채널이 닫히는 순간 안전하게 종료됩니다.

한편 이벤트 알림처럼 "새 작업이 도착했다"는 사실만 알리면 되고 횟수 누적이 불필요할 때는 **크기 `1` `chan struct{}` 비블로킹 신호 병합(Coalescing)**이 유용합니다. `pgrelay` 아웃박스 릴레이의 `BroadcastNotifier`가 DB `NOTIFY` 이벤트와 백업 폴링 결과를 단일 워커 깨우기 신호로 모을 때처럼, `make(chan struct{}, 1)` 채널에 `select { case ch <- struct{}{}: default: }`로 송신합니다. 이미 미처리 신호 `1`개가 버퍼에 있으면 `default`로 빠져나가 추가 신호를 버리고 하나로 병합하므로, 알림 폭주 상황에서도 송신 고루틴이 막히거나 불필요한 버퍼 메모리가 늘어나지 않습니다.

마지막으로 타이머 누수 규율의 버전별 변화를 구분해야 합니다. Go 1.22 이하에서는 `for` 루프 내 `select`에 `case <-time.After(5 * time.Second):`를 두면, 다른 `case`가 먼저 선택되어도 매번 만든 `time.Timer`가 **만료 시간까지 GC에 회수되지 않고 누적**되어 고빈도 루프에서 OOM을 유발했습니다. **Go 1.23+에서는 미참조 `time.After`, `time.NewTimer`, `time.NewTicker`가 `Stop()` 없이도 즉시 GC 대상이 되며 `Stop`/`Reset` 시 오래된 틱이 남던 문제도 해소되었습니다.** 다만 이 개선은 참조가 끊긴 일회성 타이머에 한합니다. **장기 실행 루프나 구조체가 `time.NewTicker` 참조를 계속 들고 있는 경우**에는 여전히 회수되지 않으므로 `defer ticker.Stop()` 규율을 반드시 지켜야 합니다.

```go
package main

import (
	"fmt"
	"time"
)

// SignalCoalescer는 폭주하는 알림을 크기 1 버퍼에 병합(Coalescing)해 백프레셔 없이 전달
type SignalCoalescer struct {
	ch chan struct{}
}

func NewSignalCoalescer() *SignalCoalescer {
	return &SignalCoalescer{ch: make(chan struct{}, 1)}
}

func (s *SignalCoalescer) Notify() {
	select {
	case s.ch <- struct{}{}:
	default: // 이미 미처리 신호 1개가 대기 중이면 중복 신호를 병합해 드롭
	}
}

func mergeAndWatch(a, b <-chan int, sig *SignalCoalescer) []int {
	ticker := time.NewTicker(10 * time.Millisecond)
	defer ticker.Stop() // 장기 루프/구조체 참조 시 명시적 정지로 타이머 누수 차단

	var out []int
	for a != nil || b != nil {
		select {
		case v, ok := <-a:
			if !ok {
				a = nil // nil 채널 수신은 영구 블로킹 -> 닫힌 채널의 제로 값 스핀 루프 차단
				continue
			}
			out = append(out, v)
			sig.Notify()
		case v, ok := <-b:
			if !ok {
				b = nil
				continue
			}
			out = append(out, v)
			sig.Notify()
		case <-ticker.C:
		}
	}
	return out
}

func main() {
	a, b := make(chan int, 2), make(chan int, 2)
	a <- 1
	a <- 2
	b <- 10
	close(a)
	close(b)

	sig := NewSignalCoalescer()
	fmt.Println("merged:", mergeAndWatch(a, b, sig))
	<-sig.ch // 여러 번 Notify 되어도 병합된 단일 신호 1건만 소비
}
```

---

<a id="goroutine-leak-prevention-patterns"></a>
### `3.7` 언버퍼드 채널 조기 반환과 고루틴 누수(Goroutine Leak) 3중 차단 패턴

`3.4`에서 살펴본 `select`는 가장 먼저 준비된 단 하나의 분기만 선택하고 나머지 분기를 떠납니다. 문제는 `select`가 타임아웃(`<-ctx.Done()`)이나 에러 반환으로 먼저 종료한 뒤, **선택되지 못한 채널에 값을 보내려던 자식 고루틴이 언버퍼드 채널의 `sendq`에서 영원히 깨어나지 못할 때** 발생합니다. 이 구조는 Go 프로덕션 서버에서 가장 흔하고 치명적인 메모리 누수 원인입니다.

여기서 반드시 짚고 넘어가야 할 런타임의 핵심 전제는 **고루틴은 가비지 컬렉터(GC)가 자동 수거하지 않는다**는 사실입니다. 일반 힙 객체나 사용이 끝난 채널은 참조가 끊기면 GC가 회수하지만, 실행 중인 고루틴은 스스로 함수를 `return`하거나 프로세스가 종료될 때만 소멸합니다. 부모 고루틴이 타임아웃으로 함수를 빠져나가면 언버퍼드 채널 `ch := make(chan Result)`를 읽을 수신자는 영원히 사라집니다. 그런데 자식 고루틴이 `ch <- res`를 실행하는 순간 `recvq`가 비어 있으므로 자신의 `sudog`를 `sendq`에 매단 채 `gopark` 상태로 들어갑니다. 결과적으로 이 고루틴의 스택(최소 `2KB` 이상)은 물론이고 **클로저가 캡처한 요청 컨텍스트, 응답 페이로드 버퍼, DB 커넥션 참조 등 연결된 힙 그래프 전체가 프로세스 종료 시까지 GC 루트에서 살아남습니다**.

프로덕션 장애 시나리오를 계산해 보면 위험성이 뚜렷합니다. 외부 결제 API나 다운스트림 gRPC가 느려져 `500ms` 타임아웃이 연쇄 발생할 때, 초당 `500`건의 요청마다 `1`개의 언버퍼드 결과 고루틴이 누수되면 단 `10`분 만에 `300,000`개의 좀비 고루틴이 `gopark`에 누적됩니다. `runtime.NumGoroutine()`이 수십만 단위로 치솟으면 스택·힙 메모리 고갈(OOM)뿐 아니라 GC 마킹과 스케줄러 스캔 지연이 커져 정상 요청의 꼬리 지연 시간(Tail Latency)까지 무너집니다.

이를 구조적으로 차단하려면 동시성 패턴의 형태에 따라 다음 **3중 방어 패턴**을 빠짐없이 적용해야 합니다.

1. **단발성 비동기 결과 반환 → `make(chan Result, 1)` 버퍼 `1` 보장:** 자식 고루틴이 단 하나의 결과만 보내고 종료하는 구조라면 채널 용량을 `1`로 할당합니다. 부모가 타임아웃으로 먼저 떠나 수신자가 사라지더라도, 자식 고루틴은 백그라운드 작업 완료 후 `buf`의 빈 슬롯 `1`칸에 결과를 써넣고 `gopark` 없이 즉시 함수를 반환할 수 있습니다. 고루틴이 종료되면 더 이상 참조되지 않는 채널과 버퍼 안의 결과 객체는 다음 GC 사이클에서 안전하게 회수됩니다.
2. **다건 스트리밍 송신 → 송신 측 `select` + `ctx.Done()` 감시:** 워커 고루틴이 루프를 돌며 여러 건의 결과를 채널로 밀어 넣는 파이프라인에서는 버퍼 크기 `1`만으로 누수를 막을 수 없습니다. 첫 번째 송신 뒤 소비자가 떠나면 두 번째 송신에서 즉시 다시 막히기 때문입니다. 따라서 다건 송신 측은 반드시 `select { case out <- item: case <-ctx.Done(): return }` 형태로 취소 신호를 함께 감시해 소비자가 떠나는 즉시 생산자도 루프를 탈출하게 해야 합니다.
3. **백그라운드 워커 수명 주기 관리 → 종료 신호 + `sync.WaitGroup` 합류 대기:** 요청 범위를 넘어 백그라운드에서 상시 동작하는 워커나 릴레이 엔진은 종료 신호(`ctx.Done()` 또는 `done` 채널)를 보낸 뒤, 모든 워커가 정리 작업을 마치고 실제로 반환할 때까지 `sync.WaitGroup`으로 합류(Join)를 기다려야 합니다. 특히 Go 1.25부터는 `wg.Add(1)`과 `defer wg.Done()` 짝 맞추기 실수를 API 구조상 배제해 주는 `wg.Go(func() { ... })` 메서드가 표준 라이브러리에 추가되어, 고루틴 생성과 합류 등록을 한 번에 안전하게 묶을 수 있습니다.

코드 작성 뒤에는 테스트와 CI에서 누수 여부를 기계적으로 검증해야 합니다. 단위 테스트에 `go.uber.org/goleak`의 `goleak.VerifyTestMain(m)`을 연결하거나 테스트 종료 직전 `runtime.NumGoroutine()` 복귀를 확인하면 누수를 배포 전에 차단할 수 있습니다. 단, 직접 수 비교는 스케줄러 정리 시간차로 간헐적 실패(Flake)가 날 수 있으므로 짧은 데드라인 폴링이나 `goleak`을 함께 쓰는 편이 안정적입니다.

```go
package leak_test

import (
	"context"
	"runtime"
	"sync"
	"testing"
	"time"
)

// 1. 단발성 결과: 버퍼 1로 부모가 타임아웃으로 먼저 떠나도 자식 고루틴이 영구 블로킹되지 않음
func fetchWithBuffer1(ctx context.Context) (string, error) {
	ch := make(chan string, 1)
	go func() {
		time.Sleep(15 * time.Millisecond)
		ch <- "ok"
	}()
	select {
	case res := <-ch:
		return res, nil
	case <-ctx.Done():
		return "", ctx.Err()
	}
}

// 2·3. 다건 스트리밍 + 수명 주기 합류: 송신 측 ctx.Done() 감시와 WaitGroup 합류 대기
func streamUntilCancel(ctx context.Context) <-chan int {
	out := make(chan int)
	var wg sync.WaitGroup
	wg.Go(func() {
		for i := range 100 {
			select {
			case out <- i:
			case <-ctx.Done():
				return // 소비자가 떠나면 송신 고루틴도 즉시 탈출
			}
		}
	})
	go func() {
		wg.Wait()
		close(out) // 모든 생산자 고루틴이 반환된 뒤 단 1회 안전하게 닫음
	}()
	return out
}

func TestGoroutineLeakDefenses(t *testing.T) {
	before := runtime.NumGoroutine()

	ctx1, cancel1 := context.WithTimeout(context.Background(), 2*time.Millisecond)
	defer cancel1()
	_, _ = fetchWithBuffer1(ctx1)

	ctx2, cancel2 := context.WithCancel(context.Background())
	stream := streamUntilCancel(ctx2)
	<-stream
	cancel2()
	for range stream {
	}

	deadline := time.Now().Add(300 * time.Millisecond)
	for runtime.NumGoroutine() > before && time.Now().Before(deadline) {
		time.Sleep(5 * time.Millisecond)
	}
	if after := runtime.NumGoroutine(); after > before {
		t.Fatalf("goroutine leak detected: before=%d after=%d", before, after)
	}
}
```

---

<a id="go-memory-model-and-race-detector"></a>
### `4.0` Go 메모리 모델(Happens-Before)과 Race Detector(`-race`) 내부 동작

> **선행 기저:** [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#cas-atomics-and-memory-barriers)(`4.0절`)의 CPU 스토어 버퍼·명령어 재배치·캐시 가시성 기저 위에서, Go 컴파일러와 런타임이 고루틴 간 메모리 관측 순서를 보장하는 명세 계약을 다룹니다.

`3.1`~`3.7`에서 채널과 고루틴이 잠들고 깨어나는 구조를 다루었지만, 두 고루틴이 채널이나 락을 거치지 않고 **공유 메모리 변수를 직접 읽고 쓰면** 여전히 비결정적인 데이터 레이스(Data Race)가 발생합니다. Go에서 고루틴 A가 `data = 42; ready = true`를 실행하고 고루틴 B가 `for !ready {}`로 기다린 뒤 `data`를 읽는 코드는 두 계층에서 동시에 깨집니다.

첫째, **컴파일러의 SSA 최적화** 계층입니다. 고루틴 B의 `for !ready {}` 루프 안에는 `ready`를 변경하는 코드가 없으므로, 동기화 장벽이 없는 한 컴파일러는 `ready`를 루프 불변식으로 간주해 최초 1회만 읽은 값을 CPU 레지스터에 고정(Hoisting)하고 `if !ready { for {} }` 형태의 무한 루프로 변환할 수 있습니다. 둘째, **하드웨어 명령어 재배치와 스토어 버퍼** 계층입니다. 고루틴 A가 실행되는 코어가 `data = 42` 쓰기를 스토어 버퍼에 보류한 채 `ready = true`를 먼저 캐시 일관성 버스로 내보내면, 고루틴 B는 `ready == true`를 보고도 초기화되지 않은 반쪽짜리 값 `data == 0`을 관측하게 됩니다.

Go 언어 명세는 이러한 재배치 속에서 "언제 한 고루틴의 쓰기를 다른 고루틴이 반드시 올바르게 관측할 수 있는가"를 **Synchronizes-Before(Happens-Before)** 부분 순서로 엄격히 규정합니다. Go 컴파일러와 런타임은 아래 동기화 연산 쌍을 경계로 최적화 재배치를 금지하고 아키텍처별 메모리 배리어를 배치합니다.

1. **고루틴 생성 (`go f()`):** `go` 문 실행은 새 고루틴 `f`의 실행 시작보다 선행(Happens-Before)합니다. 단, 고루틴의 종료는 어떤 이벤트와도 자동 동기화되지 않으므로 완료 관측에는 반드시 채널이나 `WaitGroup`이 필요합니다.
2. **버퍼드 채널 (`cap > 0`):** 채널에 대한 `k`번째 송신 완료는 해당 채널로부터의 `k`번째 수신 완료보다 선행합니다. 또한 용량 `C`인 채널에서 `k`번째 수신은 `(k + C)`번째 송신 완료보다 선행합니다.
3. **언버퍼드 채널 (`cap == 0`):** 언버퍼드 채널에서는 반대로 **수신 시작이 송신 완료보다 선행(Receive Happens-Before Send Completes)**합니다. 송신자와 수신자가 직접 핸드오프(`sendDirect` 포함)로 맞물리므로, 송신 측 `ch <- x`가 반환된 시점에는 이미 수신 측이 값을 수령했고 그 이전에 수행한 작업까지 송신 측에 가시화되었음이 보장됩니다.
4. **채널 닫기 (`close(ch)`):** `close(ch)` 호출은 채널이 닫혔기 때문에 발생하는 제로 값(`ok == false`) 수신보다 선행합니다. `3.1`에서 본 `close(done)` 브로드캐스트 패턴에서 리더가 `close(done)` 이전에 기록한 모든 데이터를 `<-done`을 통과한 모든 팔로워가 레이스 없이 안전하게 읽을 수 있는 근거가 바로 이 규칙입니다.
5. **`sync` 프리미티브와 `sync/atomic`:** `sync.Mutex`/`sync.RWMutex`의 `n`번째 `Unlock()`은 이후 `m`번째(`n < m`) `Lock()` 반환보다 선행합니다. `sync.Once.Do(f)`에서는 유일하게 실행된 `f()`의 반환이 모든 `Do(f)` 호출 반환보다 선행합니다. 또한 Go 1.19+ 메모리 모델 개정으로 `sync/atomic` 패키지 연산이 명시적인 순차 일관성(Sequentially Consistent) 동기화 이벤트를 형성하므로, `atomic.Store`와 이를 관측한 `atomic.Load` 사이에도 Happens-Before 간선이 성립합니다.

이러한 메모리 모델 계약을 개발자가 실수로 어겼을 때 런타임에 즉시 잡아내는 도구가 `go test -race`(Race Detector)입니다. `-race` 플래그로 빌드하면 Go 컴파일러는 모든 메모리 읽기·쓰기 연산과 함수 진입/탈출 지점에 C/C++ 기반 **ThreadSanitizer(TSan)** 계측 코드를 삽입합니다. TSan 런타임은 각 고루틴마다 논리 시계 배열인 **Vector Clock**을 유지하고, 프로그램이 접근하는 메모리 8바이트당 **Shadow Memory**(최근 4회 접근의 고루틴 ID, Vector Clock 값, 접근 오프셋·읽기/쓰기 유형 기록)를 할당해 감시합니다. 두 고루틴이 겹치는 메모리 바이트에 접근할 때 적어도 하나가 쓰기이고, 두 접근의 Vector Clock 사이에 앞서 정리한 Happens-Before 순서가 성립하지 않으면 즉시 `WARNING: DATA RACE` 리포트와 양측 스택 트레이스를 출력합니다.

실무에서 `-race` 운용 시 감안할 점은 비용과 탐지 범위의 트레이드오프입니다. TSan 계측 바이너리는 일반 빌드보다 **메모리를 `5~10`배, CPU 연산을 `2~20`배** 더 소모하며, 정적 분석이 아니라 실제 실행된 경로의 경합만 포착합니다. 따라서 프로덕션에 상시 배포하는 대신 **CI의 모든 단위·통합 테스트(`go test -race ./...`)를 필수 관문으로 걸고**, 필요시 스테이징이나 카나리 인스턴스 일부에 제한적으로 배치해 실트래픽 경합을 잡아내는 것이 표준 전략입니다.

```go
package memmodel_test

import (
	"sync/atomic"
	"testing"
)

func TestHappensBeforeContracts(t *testing.T) {
	// 1. close(done) 선행 규칙: 쓰기 완료 -> close(done) -> <-done -> 안전 관측
	payload := 0
	done := make(chan struct{})
	go func() {
		payload = 42
		close(done)
	}()
	<-done
	if payload != 42 {
		t.Fatalf("unexpected payload: %d", payload)
	}

	// 2. 언버퍼드 채널 규칙: 수신 시작(<-ack) -> 송신 완료(ack <- ...)
	var msg string
	ack := make(chan struct{})
	go func() {
		msg = "ready"
		<-ack // 이 수신이 아래 송신 반환보다 Happens-Before
	}()
	ack <- struct{}{}
	if msg != "ready" {
		t.Fatalf("unexpected msg: %q", msg)
	}

	// 3. atomic 연산 동기화: 일반 bool 폴링 대신 atomic.Bool로 가시성과 순서 보장
	var ready atomic.Bool
	var config int
	published := make(chan struct{})
	go func() {
		config = 1024
		ready.Store(true)
		close(published)
	}()
	<-published
	if !ready.Load() || config != 1024 {
		t.Fatalf("atomic visibility failed: ready=%v config=%d", ready.Load(), config)
	}
}
```

---

<a id="go122-loop-var-and-iter-seq"></a>
### `4.3` [심화] Go 1.22 루프 변수 스코프 전환과 Go 1.23+ 함수형 반복자(`iter.Seq`) 지연 스트리밍

> **선행 기저:** [languages/js-ts.md](js-ts.md) 구획 1(1.2)의 var/let 루프 클로저 캡처 및 구획 5(4.8)의 Generator 상수 메모리 지연 스트리밍에 대응하는 현대 Go(1.22~1.23+)의 언어 진화를 살펴봅니다.

현대 Go(1.22~1.23+)는 과거 개발자들이 매번 수동 관용구로 방어해야 했던 두 가지 고전적 함정, 즉 **반복문 클로저 캡처 버그**와 **채널 기반 지연 스트리밍의 고루틴 누수**를 언어 스펙 차원에서 정면으로 해결했습니다.

먼저 루프 변수 스코프 전환입니다. Go 1.21 이하 버전에서는 `for _, item := range items`나 `for i := 0; i < n; i++` 헤더에 선언된 제어 변수가 루프 전체에 걸쳐 **단 하나의 메모리 주소를 재사용**했습니다. 이 때문에 루프 본문에서 `go func() { process(item) }()`처럼 고루틴 클로저로 변수를 캡처하거나 `&item` 포인터를 슬라이스에 모아 두면, 루프가 끝난 뒤 모든 고루틴과 포인터가 마지막 반복 회차의 값만 가리키는 사고가 프로덕션에서 끊이지 않았습니다. 이를 피하려면 매 반복 첫 줄에 `item := item`처럼 동일 이름의 지역 변수를 섀도잉(Shadowing)하는 관용구를 강제해야 했습니다.

**Go 1.22+(및 `go.mod`의 `go 1.22` 이상 선언 시)부터는 `for` 문 헤더에서 `:=`로 선언한 루프 변수가 매 반복 회차마다 독립된 변수로 생성**됩니다. 탈출 분석 결과 주소가 외부로 새어 나가지 않는 일반 루프는 레지스터나 단일 스택 슬롯을 재사용해 비용을 아끼고, 클로저 캡처나 포인터 취합 대상만 회차별 독립 슬롯으로 분리합니다. 다만 **여전히 남아 있는 함정**은 `idx := 0; for ; idx < 3; idx++`처럼 **루프 바깥 변수를 `for` 헤더에서 `=`로 갱신하는 경우**입니다. 이때는 Go 1.22+에서도 단일 주소를 공유하며, `go.mod` 지시자가 `1.21` 이하인 경우에도 구식 공유 규칙이 유지됩니다.

두 번째 진화는 **Go 1.23+의 함수형 반복자(`iter.Seq`, `range-over-func`)**입니다. 대용량 DB 커서 결과나 수백만 건의 스트림 데이터를 메모리에 한꺼번에 적재하지 않고 지연 평가(Lazy Evaluation)로 소비할 때, 과거 Go에서는 흔히 **생산자 고루틴 + 언버퍼드 채널**로 제너레이터를 흉내 냈습니다. 그러나 이 방식은 두 가지 구조적 비용을 피할 수 없었습니다. 첫째, 값을 1건 주고받을 때마다 채널의 `hchan.lock` 경합과 `gopark`/`goready` 컨텍스트 전환 비용이 누적됩니다. 둘째, 소비자가 원하는 만큼만 읽고 루프에서 `break`로 조기 탈출하면 생산자 고루틴이 채널 송신에 묶여 **`3.7`에서 다룬 고루틴 누수**로 직결되므로 매번 별도의 `done` 채널까지 추가해 취소 신호를 배선해야 했습니다.

Go 1.23+에서는 `for ... range` 구문이 표준 `iter` 패키지의 함수 시그니처를 직접 순회하도록 언어가 확장되었습니다.

* **`type Seq[V any] func(yield func(V) bool)`:** 단일 값을 방출하는 지연 반복자입니다.
* **`type Seq2[K, V any] func(yield func(K, V) bool)`:** 인덱스/키·값 또는 값·에러 쌍을 방출하는 2인자 반복자입니다.

이 모델은 JS Generator처럼 실행 컨텍스트를 멈췄다 재개하는 코루틴(Pull) 방식이 아니라, 반복자 함수가 루프를 돌며 소비자의 루프 본문에 해당하는 `yield` 콜백을 동기적으로 호출하는 **Push 방식의 일반 함수 호출**입니다. 따라서 **고루틴 생성도 채널 락도 전혀 없는 제로 고루틴(Zero-Goroutine) 실행**이 가능하며, 컴파일러가 `yield` 콜백을 인라인(Inlining) 최적화할 수 있어 일반 `for` 루프에 근접한 처리량을 냅니다. 소비자가 루프 내부에서 `break`, `return`, 혹은 패닉으로 조기 중단하면 컴파일러가 생성한 `yield` 래퍼 함수가 즉시 **`false`를 반환**합니다. 따라서 반복자 구현체는 반드시 **`if !yield(v) { return }` 규약을 지켜 즉시 함수를 반환**함으로써 `defer`로 등록한 파일 핸들이나 DB 커서 정리 코드가 누수 없이 동기적으로 실행되게 해야 합니다. 만약 `yield`가 `false`를 반환한 뒤에도 반복자가 무시하고 `yield`를 한 번 더 호출하면 런타임이 즉시 패닉(`range function continued iteration after function for loop body returned false`)을 일으켜 계약 위반을 차단합니다.

```go
package main

import (
	"fmt"
	"iter"
	"sync"
)

// Go 1.23+ Push 반복자: 고루틴·채널 없이 단일 스택에서 지연 스트리밍
func fibonacciStream(limit int) iter.Seq[int] {
	return func(yield func(int) bool) {
		defer fmt.Println("iterator cleanup: released resources")
		a, b := 0, 1
		for a <= limit {
			// 소비자가 break/return으로 조기 탈출하면 yield가 false를 반환함
			if !yield(a) {
				return
			}
			a, b = b, a+b
		}
	}
}

func main() {
	// 1. Go 1.22+: 루프 헤더 변수(i)는 매 회차 독립 할당되어 클로저 캡처가 안전함
	var wg sync.WaitGroup
	captured := make([]int, 3)
	for i := range 3 {
		wg.Go(func() {
			captured[i] = i * 10
		})
	}
	wg.Wait()
	fmt.Println("go1.22+ loop capture:", captured) // [0 10 20]

	// 2. 주의: 루프 바깥에 선언한 변수를 '='로 갱신하면 여전히 단일 주소를 공유함
	var ptrs []*int
	idx := 0
	for ; idx < 3; idx++ {
		ptrs = append(ptrs, &idx)
	}
	fmt.Println("outer var shared:", *ptrs[0], *ptrs[1], *ptrs[2]) // 3 3 3

	// 3. iter.Seq 지연 순회 중 조기 break 시 defer 정리가 동기적으로 즉시 실행됨
	for n := range fibonacciStream(100) {
		if n > 10 {
			break
		}
		fmt.Print(n, " ")
	}
	fmt.Println()
}
```

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`hchan`과 `sendDirect`** | `buf` 링 버퍼 + `recvq`/`sendq`(`sudog`) 관리, 대기자 있으면 `sendDirect`로 스택에 1회 직접 복사 | 대형 버퍼(`make(chan T, 10000)`)로 백프레셔 상실 후 OOM, 수신자 측 중복 `close` 패닉 | 채널 크기 `0` 또는 `1` 기본 유지, 송신자 단독 `close`, `close(done)` 1:N 기상 활용 |
| **`selectgo` & `nil` 채널** | `uintptr` 주소 정렬 잠금으로 교차 데드락 방지, `cheaprandn` 셔플로 기아 차단 | Fan-in 루프에서 닫힌 채널이 제로 값을 무한 반환해 CPU 100% 스핀 루프 유발 | `!ok` 감지 시 `ch = nil`로 동적 비활성화, 알림 병합은 크기 `1` + `default`, 장기 `Ticker`는 `defer Stop` |
| **고루틴 누수 3중 차단** | 고루틴은 GC 수거 대상이 아니며 스스로 `return` 전까지 스택과 힙 참조 고정 | 타임아웃 조기 반환 시 자식 고루틴이 언버퍼드 `sendq`에 영구 고정되어 OOM 유발 | 단발 결과 버퍼 `1`, 스트림 송신 `select`+`ctx.Done()`, 워커 `wg.Go`/`Wait()` 합류 + `goleak` 검증 |
| **메모리 모델 & `-race`** | 채널·`close`·`Mutex`·`atomic`이 Happens-Before 보장, `-race`는 TSan Vector Clock 대조 | 무동기화 `bool` 폴링 시 컴파일러 호이스팅 무한 루프 또는 부분 초기화 데이터 관측 | `atomic`/`Mutex`/채널로 동기화, `-race`는 `5~10x` 메모리 비용 고려해 CI·카나리에 배치 |
| **루프 스코프 & `iter.Seq`** | Go 1.22+ 회차별 루프 변수 할당, Go 1.23+ Push 반복자로 제로 고루틴 지연 평가 | `go 1.21` 설정 잔존이나 외부 변수 `=` 재사용 시 마지막 값 공유, `yield` 무시 시 패닉 | `go.mod` `1.22+` 유지 및 `:=` 선언, `iter.Seq` 구현 시 `if !yield(v) { return }` 준수 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 채널 크기를 10,000으로 크게 잡으면 송신자가 안 막혀서 성능이 더 좋아지지 않나요?**
>   **A.** 소비 속도보다 생산 속도가 빠를 때 백프레셔(Backpressure)가 작동하지 않아 수만 건의 요청 페이로드가 힙에 누적되다가 GC 지연과 OOM 장애로 번지므로, 기본 크기는 `0`이나 `1`로 두고 측정된 상한이 있을 때만 제한적으로 버퍼를 둡니다.
> * **Q. Fan-in `select` 루프에서 한쪽 채널이 닫혔을 때 `ch = nil`을 대입하지 않으면 어떤 일이 벌어지나요?**
>   **A.** 닫힌 채널은 대기 없이 제로 값과 `ok=false`를 즉시 반환하기 때문에 `select`가 매 반복마다 그 분기만 0ns 간격으로 선택하면서 CPU 100% 스핀 루프에 빠지며, `nil` 채널로 바꾸면 해당 분기가 영구 블로킹되어 안전하게 비활성화됩니다.
> * **Q. 부모 고루틴이 타임아웃으로 함수를 나가면 채널을 읽을 대상이 없으니 자식 고루틴도 GC가 회수하지 않나요?**
>   **A.** 아니요, Go 런타임에서 고루틴은 GC 대상이 아니므로 언버퍼드 채널 `sendq`에 걸린 자식 고루틴과 그 클로저가 붙잡은 힙 객체들이 프로세스 종료 시까지 영구 누수되며, 단발 결과는 버퍼 `1`로, 다건 스트림은 송신 측 `select` + `ctx.Done()`으로 탈출구를 보장해야 합니다.
> * **Q. `go test -race`는 정적 분석인가요, 그리고 프로덕션 바이너리에 항상 켜도 되나요?**
>   **A.** `-race`는 ThreadSanitizer 기반의 동적 분석기로 실제 실행된 경로의 Vector Clock과 Shadow Memory를 대조하며, 메모리를 5~10배, CPU를 2~20배 더 소모하므로 프로덕션 상시 활성화 대신 CI 테스트와 스테이징·카나리 검증에 배치합니다.

---

## 구획 4. 동기화 프리미티브 심화, `context` 취소 트리, 구조적 동시성 조합 (`4.5 → 5.8`)

---

<a id="channel-vs-mutex-once-and-nocopy"></a>
### `4.5` [Bridge 2] 채널 통신 vs 뮤텍스 상태 보호 선택 기준, `sync.Once` 데드락·패닉 고정, `noCopy` 불변식

> **선행 기저:** [`01-hardware-and-kernel.md`](../cs/systems/01-hardware-and-kernel.md#futex-mutex-and-condvar)(`5.2~5.6절`)의 커널 Futex 블로킹과 데드락 성립 4조건을 전제로, Go 표준 동기화 타입의 런타임 상태 전이와 선택 경계를 다룹니다.

구획 3에서 채널(`hchan` 링 버퍼·`sudog` 대기 큐)의 Happens-Before 보장과 조기 탈출 시 고루틴 누수를 살펴보았습니다. 이후 실무에서는 "메모리를 공유해 통신하지 말고, 통신으로 메모리를 공유하라"는 격언을 과도하게 해석해 단순 인메모리 맵이나 `LRUCache`까지 단일 액터 고루틴과 요청/응답 채널로 감싸려는 경우가 많습니다. 그러나 매 조회(`Get`)마다 요청 채널 송신, 스케줄러 문맥 전환, 임시 응답 채널 할당을 거치면 `sync.Mutex`로 수십 나노초 만에 끝날 임계 영역에 불필요한 지연과 할당이 쌓여 처리량이 떨어집니다.

따라서 Go 동시성 설계에서는 **채널(`chan` + `select`)**과 **뮤텍스(`sync.Mutex` / `sync.RWMutex`)**의 역할을 구분해야 합니다. 채널은 작업이나 데이터의 **소유권 이전(Ownership Transfer)**, 생산자-소비자 파이프라인, 그리고 여러 비동기 사건과 타임아웃의 다중화(`select`)에 적합합니다. 반면 구조체 내부 불변식 유지나 인메모리 캐시·카운터 보호처럼 짧은 임계 영역만 원자적으로 잠글 때는 뮤텍스가 훨씬 단순하고 빠릅니다. 특히 `LRUCache.Get`처럼 겉보기에는 읽기 API지만 내부에서 이중 연결 리스트 노드를 맨 앞으로 옮기는(`moveToFront`) 포인터 갱신이 일어난다면 `sync.RWMutex`의 `RLock()`을 쓸 수 없습니다. 여러 고루틴이 동시에 `prev`/`next` 포인터를 덮어써 즉시 `go test -race` 데이터 레이스가 터지므로 반드시 배타적 `sync.Mutex.Lock()`을 써야 합니다.

| 선택 축 | 채널 (`chan` + `select`) | 뮤텍스 (`sync.Mutex` / `sync.RWMutex`) |
| :--- | :--- | :--- |
| **핵심 역할** | 작업 소유권 이전, 파이프라인 조율, 이벤트·타임아웃 다중화 | 구조체 내부 상태 불변식 보호, 짧은 임계 영역 상호 배제 |
| **취소·타임아웃 결합** | `select`와 `<-ctx.Done()`을 직접 결합 가능 | 락 대기 중 `ctx` 취소 불가(`TryLock`은 즉시 반환) |
| **자주 겪는 오용** | 단순 맵/LRU 캐시를 액터 채널로 감싸 지연·할당 급증 | `LRU.Get`처럼 내부 상태를 변이시키는 읽기 경로에 `RLock()` 오용 |

`sync.Mutex`를 배치할 때는 캡슐화와 값 복사 금지를 지켜야 합니다. 첫째, 구조체에 `sync.Mutex`를 익명 임베딩하면 외부 호출자가 `cache.Lock()`을 직접 부를 수 있어 내부 불변식과 잠금 순서가 노출됩니다. 반드시 비공개 필드(`mu sync.Mutex`)로 감추고 제로 값으로 초기화하며 포인터 리시버(`*SafeCache`)로만 접근해야 합니다. 둘째, `sync.Mutex`와 `sync.Once`는 내부에 `_ noCopy` 필드를 두어 값 복사를 `go vet`의 `copylocks` 검사로 경고합니다. 이미 잠긴 `Mutex`의 `state` 비트까지 값으로 복제되면 사본에 락을 거는 고루틴은 영구 데드락에 빠지고, 열린 사본은 각자 따로 잠겨 상호 배제가 무너집니다. 셋째, `RWMutex`에서 `RLock()` 해제 후 `Lock()`으로 승격하는 사이 다른 고루틴이 먼저 값을 채울 수 있으므로 `Lock()` 획득 직후 반드시 조건을 재확인하는 **Double-Check**가 필요합니다.

지연 초기화에 쓰이는 `sync.Once`는 `_ noCopy`, `done atomic.Bool`, `m Mutex`로 구성됩니다. `Do(f func())`는 Fast Path에서 `!o.done.Load()`를 확인해 완료 상태면 락 없이 반환하고, 미완료일 때만 `o.doSlow(f)`에서 `o.m.Lock()`을 잡은 뒤 다시 `!o.done.Load()`를 검사하고 **`defer o.done.Store(true)`** 후 `f()`를 실행합니다. 이 구조 때문에 두 가지 함정이 생깁니다.

1. **재귀 `Do` 데드락:** `f()` 내부에서 같은 `Once`의 `Do()`를 다시 호출하면 `o.done`이 아직 `false`라 `doSlow`가 비재진입 `o.m.Lock()`을 재획득하려다 영구 데드락에 걸립니다.
2. **패닉 고정(Panic Latching):** `defer o.done.Store(true)` 때문에 `f()`가 패닉을 일으켜 상위 `recover()`로 잡혀도 `done`이 `true`로 고정되어 이후 `Do` 호출에서 재시도되지 않습니다.

따라서 DB 연결처럼 일시 장애 시 재시도가 필요한 초기화에는 `sync.Mutex` + `done bool` 가드를 써야 하며, 실패 결과까지 포함해 1회성 지연 계산만 캐싱해도 될 때 Go 1.21+의 `sync.OnceValue`·`sync.OnceValues`를 선택합니다.

```go
package main

import (
	"errors"
	"fmt"
	"sync"
)

type SafeCache struct {
	mu   sync.RWMutex // 비공개 필드로 캡슐화하며 익명 임베딩 및 값 복사를 금지
	data map[string]string
}

func (c *SafeCache) GetOrLoad(key string, load func() string) string {
	c.mu.RLock()
	if val, ok := c.data[key]; ok {
		c.mu.RUnlock()
		return val
	}
	c.mu.RUnlock()

	c.mu.Lock()
	defer c.mu.Unlock()
	// RLock 해제 후 Lock 재획득 사이의 경합을 막기 위해 반드시 조건 재확인(Double-Check)
	if val, ok := c.data[key]; ok {
		return val
	}
	if c.data == nil {
		c.data = make(map[string]string)
	}
	c.data[key] = load()
	return c.data[key]
}

type RetryableInit struct {
	mu   sync.Mutex
	done bool
}

func (r *RetryableInit) Ensure(fn func() error) error {
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.done {
		return nil
	}
	if err := fn(); err != nil {
		return err
	}
	r.done = true
	return nil
}

func main() {
	var once sync.Once
	func() {
		defer func() { _ = recover() }()
		once.Do(func() { panic("boom") }) // 패닉이 발생해도 defer done.Store(true)로 완료 상태가 고정됨
	}()
	retried := false
	once.Do(func() { retried = true })

	cache := &SafeCache{}
	ri := &RetryableInit{}
	_ = ri.Ensure(func() error { return errors.New("transient") })
	fmt.Println(cache.GetOrLoad("cfg", func() string { return "v1" }), "onceRetried:", retried, "retryErr:", ri.Ensure(func() error { return nil }))
}
```

---

<a id="context-cancellation-tree-and-without-cancel"></a>
### `4.8` `context.Context` 취소 전파 트리, 비공개 `ctxKey`, `WithoutCancel` 비동기 수명 분리

> **선행 기저:** [languages/js-ts.md](js-ts.md) 구획 4(3.7)의 AbortSignal 취소 신호와 [web/nodejs-nestjs.md](../web/nodejs-nestjs.md) Ch 4.3의 AsyncLocalStorage 요청 문맥 전파를 Go는 암묵적 스레드 로컬 저장소 없이 명시적 첫 번째 인자 ctx 하나로 통합합니다.

`4.5`에서 확인했듯 뮤텍스 대기는 외부 취소에 반응하지 못합니다. Go는 암묵적 스레드 로컬 저장소 대신 함수의 첫 번째 인자 `ctx context.Context`를 명시적으로 내려보내는 단일 규약으로 취소 신호, 데드라인, 요청 범위 값 전파를 통합합니다.

`context.WithCancel`·`WithTimeout`·`WithDeadline`을 호출하면 내부에 `cancelCtx` 구조체(`Context`, `mu sync.Mutex`, `done atomic.Value`, `children map[canceler]struct{}`, `err atomic.Value`, `cause error`)가 만들어집니다. 생성 시 `propagateCancel`은 부모 체인을 거슬러 올라가(`parentCancelCtx`) 가장 가까운 조상 `*cancelCtx`의 `children` 맵에 자신을 등록합니다. 이후 부모 `cancel()`이 호출되면 락 안에서 `done` 채널(`chan struct{}`)을 `close`해 1:N 브로드캐스트로 대기자들을 깨우고, `children`의 모든 자식 `cancel`을 재귀 호출한 뒤 `c.children = nil`로 참조를 끊습니다.

여기서 프로덕션 누수의 주원인이 **`defer cancel()` 누락**입니다. `WithTimeout(parent, 5*time.Second)`로 만든 컨텍스트는 하위 쿼리가 `10ms` 만에 끝나도 `cancel()`을 부르기 전까지 런타임 `time.Timer`와 `parent.children` 엔트리에 매달려 있습니다. 특히 `parent`가 `context.Background()`나 장기 세션이라면 만료 시점까지 타이머·메모리가 누적되므로(또는 `WithCancel`은 영구 누수), 생성 직후 다음 줄에 항상 `defer cancel()`을 두어야 합니다.

요청 추적용 `context.WithValue(parent, key, val)`은 부모 위에 `valueCtx{Context, key, val}` 노드를 덧붙이는 단방향 연결 리스트이므로 `ctx.Value(k)` 조회 비용이 깊이 `D`에 비례하는 `O(D)`입니다. 또한 키로 `"traceID"` 같은 `string`을 쓰면 서드파티 패키지 간 키 충돌이 발생하므로, 반드시 **패키지 비공개 빈 구조체 타입(`type traceKey struct{}`)**을 키로 정의하고 전용 접근자 함수로만 읽고 써야 타입 수준에서 충돌을 차단합니다.

백엔드 실무에서 자주 겪는 장애는 요청 종료 후 비동기 후처리 수명 충돌입니다. `net/http` 서버는 응답을 보내거나 클라이언트 연결이 끊기면 요청 `reqCtx`를 즉시 취소합니다. 이때 비동기 감사 로그나 `idemguard` 사례처럼 `5xx`/패닉 직후 `IN_FLIGHT` 잠금을 삭제하는 보상 정리에 `reqCtx`를 그대로 넘기면 DB 호출이 `context canceled`로 실패하고, 반대로 `context.Background()`를 쓰면 `TraceID`가 끊깁니다. 해법은 **Go 1.21+ `context.WithoutCancel(reqCtx)`**로 `Value()` 체인은 보존한 채 취소·데드라인만 분리하고, 그 위에 짧은 **`context.WithTimeout(..., 2*time.Second)`**을 덧씌워 무한 행(Hang)까지 막는 것입니다. 추가로 Go 1.21+ **`context.AfterFunc(ctx, cleanup)`**은 별도 대기 고루틴 없이 종료 정리 콜백을 1회 등록하고, 정상 완료 시 반환된 `stop()`으로 콜백을 해지할 수 있게 합니다.

```go
package main

import (
	"context"
	"fmt"
	"sync"
	"time"
)

// 비공개 빈 구조체 타입을 키로 사용하여 패키지 간 valueCtx 키 충돌을 원천 차단
type traceKey struct{}

func withTraceID(ctx context.Context, id string) context.Context {
	return context.WithValue(ctx, traceKey{}, id)
}

func traceIDFrom(ctx context.Context) string {
	v, _ := ctx.Value(traceKey{}).(string)
	return v
}

func flushAuditAsync(reqCtx context.Context, wg *sync.WaitGroup, event string) {
	wg.Add(1)
	go func() {
		defer wg.Done()
		// TraceID 체인은 보존한 채 부모 취소 신호만 분리하고 독립적인 상한 타임아웃 부여
		bgCtx, cancel := context.WithTimeout(context.WithoutCancel(reqCtx), 200*time.Millisecond)
		defer cancel()

		select {
		case <-time.After(15 * time.Millisecond):
			fmt.Printf("audit ok trace=%s event=%s reqErr=%v bgErr=%v\n",
				traceIDFrom(bgCtx), event, reqCtx.Err(), bgCtx.Err())
		case <-bgCtx.Done():
			fmt.Printf("audit aborted: %v\n", bgCtx.Err())
		}
	}()
}

func main() {
	reqCtx, cancelReq := context.WithTimeout(withTraceID(context.Background(), "tr-9042"), time.Second)
	defer cancelReq()

	stopCleanup := context.AfterFunc(reqCtx, func() {
		fmt.Println("afterFunc: request context closed, releasing ephemeral handle")
	})
	defer stopCleanup() // 이미 실행되었다면 안전한 No-op이며, 취소 전 호출되면 콜백을 해지함

	var wg sync.WaitGroup
	flushAuditAsync(reqCtx, &wg, "payment-authorized")
	cancelReq() // 비동기 감사 로그가 끝나기 전에 HTTP 응답 반환으로 요청 컨텍스트가 취소된 상황 모사
	wg.Wait()
}
```

---

<a id="errgroup-fail-fast-and-set-limit"></a>
### `5.2` `errgroup.WithContext` Fail-Fast 취소 전파, `SetLimit` 상한 제어, 파생 `ctx` 재사용 함정

`4.8`의 `context` 트리로 수동 `sync.WaitGroup`과 `WithCancel`을 엮을 수도 있지만, 에러 수집 경합이나 취소 전파 누락이 생기기 쉽습니다. [`languages/js-ts.md`](js-ts.md) `3.4`의 `Promise.all`은 첫 실패 시 반환만 단락할 뿐 진행 중인 형제 작업을 취소하지 못해 별도 `AbortController`가 필요했습니다. 반면 `golang.org/x/sync/errgroup`은 대기, 첫 에러 캡처, 파생 컨텍스트 자동 취소, 동시성 상한 제어를 하나로 결합합니다.

`errgroup.Group`은 `cancel func(error)`, `wg sync.WaitGroup`, `sem chan token`, `errOnce sync.Once`, `err error` 필드로 동작합니다. `g, egCtx := errgroup.WithContext(parentCtx)`는 내부적으로 `context.WithCancelCause(parentCtx)`를 생성해 취소 함수를 `g.cancel`에 저장합니다. `g.Go(fn)`으로 실행된 고루틴 중 하나가 첫 비-`nil` 에러를 반환하면 `g.errOnce.Do`가 단 1회 `g.err`를 기록하고 즉시 `g.cancel(g.err)`를 호출합니다. 이로써 파생 `egCtx.Done()`이 즉시 닫혀(Fail-Fast) 형제 RPC·DB 쿼리를 조기에 중단할 수 있으며, `g.Wait()`는 모든 고루틴이 끝난 뒤 첫 에러를 반환합니다.

대량 팬아웃 작업에서는 `g.SetLimit(n)`으로 고루틴 폭주를 막아야 합니다. `SetLimit(n)`은 크기 `n`의 세마포어 채널 `sem`을 만들고, **`g.Go()`가 `g.wg.Add(1)`과 새 고루틴을 생성하기 *전*에 호출부에서 `g.sem <- token{}` 획득을 기다리며 먼저 블로킹**합니다. 따라서 활성 고루틴 수 자체가 `n`개를 넘지 않아 스택 메모리와 커넥션 풀을 보호합니다. 포화 시 대기 대신 즉시 건너뛰어야 할 때는 `false`를 반환하는 `g.TryGo(fn)`을 씁니다(단, `SetLimit`은 활성 고루틴이 없을 때만 변경해야 합니다).

실무 최다 빈출 버그는 **파생 `egCtx`의 변수명 덮어쓰기와 `g.Wait()` 이후 재사용**입니다. `g, ctx := errgroup.WithContext(ctx)`처럼 부모 `ctx`를 섀도잉하면 치명적 오류가 발생합니다. `errgroup.Group.Wait()`는 내부 자원 정리를 위해 **모든 고루틴이 에러 없이 성공한 정상 종료 시점에도 `g.cancel(g.err)`를 호출해 파생 컨텍스트를 닫아 버리기 때문**입니다. 그 결과 `g.Wait()` 아래 후속 DB 커밋이 이미 취소된 `ctx`를 받아 `context canceled`로 실패합니다. 반드시 `g, egCtx := errgroup.WithContext(parentCtx)`로 분리하고 `g.Wait()` 이후에는 원본 `parentCtx`를 써야 합니다. 또한 작업 함수가 `egCtx.Done()`을 무시하고 블로킹 I/O를 돌면 첫 에러 시에도 `g.Wait()`가 끝나지 않으므로 모든 하위 호출에 `egCtx`를 전달해야 합니다.

```go
package main

import (
	"context"
	"errors"
	"fmt"
	"time"

	"golang.org/x/sync/errgroup"
)

func fetchAll(parentCtx context.Context, ids []int, failID int) error {
	// Wait()는 정상 성공 시에도 egCtx를 취소하므로 parentCtx 변수명을 절대 덮어쓰지 않음
	g, egCtx := errgroup.WithContext(parentCtx)
	g.SetLimit(3) // 활성 고루틴이 3개에 도달하면 고루틴 생성 전에 호출부에서 먼저 블로킹

	for _, id := range ids {
		g.Go(func() error {
			delay := 20 * time.Millisecond
			if id == failID {
				delay = 5 * time.Millisecond
			}
			select {
			case <-time.After(delay):
				if id == failID {
					return fmt.Errorf("upstream failed for id=%d", id)
				}
				return nil
			case <-egCtx.Done():
				return egCtx.Err()
			}
		})
	}

	if err := g.Wait(); err != nil {
		return err
	}
	// 이 시점에 egCtx는 이미 취소 상태이므로 후속 DB 커밋 등에는 원본 parentCtx를 사용해야 함
	if !errors.Is(egCtx.Err(), context.Canceled) || parentCtx.Err() != nil {
		return errors.New("unexpected context state after Wait")
	}
	return nil
}

func main() {
	parentCtx := context.Background()
	fmt.Println("success batch:", fetchAll(parentCtx, []int{1, 2, 3, 4}, -1))
	fmt.Println("fail-fast batch:", fetchAll(parentCtx, []int{1, 2, 3, 4}, 2))
}
```

---

<a id="singleflight-dochan-and-forget"></a>
### `5.5` `singleflight.Group` 중복 실행 억제, 공유 결과 변이 레이스, `DoChan` + `Forget` 타임아웃 격리

> **선행 기저:** [`03-network-and-caching.md`](../cs/systems/03-network-and-caching.md#multicore-singleflight-cache-coordinator)(`10.0절`)에서 정의한 캐시 스탬피드(Cache Stampede) 현상을 단일 프로세스 메모리 계층에서 흡수하는 Go 준표준 메커니즘을 다룹니다.

인기 캐시 키가 만료되는 찰나 수백 개 요청이 동시에 DB를 두드리는 캐시 스탬피드를 단일 프로세스 안에서 흡수하는 도구가 `golang.org/x/sync/singleflight.Group`입니다. 내부적으로 `mu sync.Mutex`와 `m map[string]*call`을 유지하며, 동일 `key`의 첫 호출(Leader)이 새 `call`(`wg sync.WaitGroup`, `val`, `err`, `dups`, `chans`)을 맵에 등록하고 `doCall`을 실행하는 동안 후속 중복 호출(Followers)은 `c.dups++` 후 **`c.wg.Wait()`**로 대기합니다. Leader가 끝나면 `defer`에서 `c.wg.Done()`을 호출하고 `g.m[key] == c`일 때 키를 삭제해 모든 대기자에게 결과를 공유합니다.

이 메커니즘에는 프로덕션 장애로 직결되는 **두 가지 함정**이 있습니다.

* **함정 ① 공유 결과 객체 변이 레이스 (`shared == true`):** `Do`와 `DoChan`이 돌려주는 `val`은 깊은 복사가 아니라 Leader가 만든 **동일한 포인터·슬라이스·맵 참조**입니다. 호출자 중 한 고루틴이라도 반환받은 `[]byte`에 `append`하거나 구조체 필드를 수정하면 동시에 같은 객체를 읽는 다른 요청들과 즉시 데이터 레이스(`go test -race` 실패) 및 응답 오염이 발생합니다. 반환값은 불변으로 다루거나 호출부에서 **`bytes.Clone` / `slices.Clone`**(Go 1.21+)으로 복사본을 만들어 써야 합니다.
* **함정 ② 리더 지연 전파와 `DoChan` + `Forget` 격리:** `g.Do(key, fn)`은 `context.Context`를 받지 않으므로 Leader 하나가 느린 DB I/O에 10초 동안 묶이면 모든 Follower가 각자의 짧은 API 타임아웃도 지키지 못한 채 동반 정체됩니다(또한 Leader의 `panic`은 `panicError`로 래핑되어 대기자에게 재전파됩니다). 해법은 버퍼 1짜리 채널을 반환하는 **`g.DoChan(key, fn)`**을 `select`에서 `<-ctx.Done()`과 경합시켜 개별 요청을 타임아웃으로 탈출시키는 것입니다. 이때 `<-ctx.Done()`으로 빠진 것은 Leader가 아직 `g.m[key]`를 붙잡고 지연 중이라는 뜻이므로, **`g.Forget(key)`**를 호출해 맵 매핑을 끊어야 후속 요청이 새 시도를 열 수 있습니다(단, 극심한 과부하 시 짧은 타임아웃마다 일괄적으로 `Forget`을 남발하면 중복 억제 효과가 약해지므로 임계값 기준과 함께 조절해야 합니다).

```go
package main

import (
	"bytes"
	"context"
	"fmt"
	"sync"
	"sync/atomic"
	"time"

	"golang.org/x/sync/singleflight"
)

func loadProfile(ctx context.Context, g *singleflight.Group, key string, fn func() ([]byte, error)) ([]byte, error) {
	ch := g.DoChan(key, func() (any, error) {
		return fn()
	})

	select {
	case res := <-ch:
		if res.Err != nil {
			return nil, res.Err
		}
		// 공유 슬라이스를 그대로 반환하면 호출자 간 변이 레이스가 발생하므로 복사본 반환
		raw, _ := res.Val.([]byte)
		return bytes.Clone(raw), nil
	case <-ctx.Done():
		// 지연 중인 리더 엔트리를 맵에서 분리해 후속 요청이 새 시도를 열 수 있도록 격리
		g.Forget(key)
		return nil, ctx.Err()
	}
}

func main() {
	var g singleflight.Group
	var dbCalls atomic.Int32
	var wg sync.WaitGroup

	for i := range 5 {
		wg.Add(1)
		go func(id int) {
			defer wg.Done()
			ctx, cancel := context.WithTimeout(context.Background(), 100*time.Millisecond)
			defer cancel()
			val, err := loadProfile(ctx, &g, "user:42", func() ([]byte, error) {
				dbCalls.Add(1)
				time.Sleep(15 * time.Millisecond)
				return []byte("profile-v1"), nil
			})
			if err == nil && len(val) > 0 {
				val[0] = byte('A' + id) // 각 호출자가 복제된 슬라이스를 받으므로 변이해도 레이스 없음
			}
		}(i)
	}
	wg.Wait()
	fmt.Println("dbCalls:", dbCalls.Load())
}
```

---

<a id="bounded-worker-pool-and-panic-isolation"></a>
### `5.8` 고정 크기 워커 풀, 고루틴 스코프 `defer` / `panic` / `recover` 격리와 무경합 인덱스 수집

`5.2`의 `errgroup`은 첫 실패 시 그룹 전체를 취소하지만, 배치 웹훅이나 대량 검증에서는 **동시 실행 수를 고정 상한으로 묶되 개별 에러나 `panic`이 다른 작업과 프로세스를 쓰러뜨리지 않게 격리하고, 완료 순서와 무관하게 원본 입력 순서대로 결과를 수집**해야 합니다. 이때 쓰는 구조가 **고정 크기 워커 풀(Bounded Worker Pool)**입니다.

가장 중요한 런타임 규칙은 **`panic`/`recover`의 고루틴 스코프 격리**입니다. JS/TS의 `try/catch`나 전역 `unhandledRejection`과 달리 Go에서 `panic`은 **오직 발생한 현재 고루틴의 콜 스택만 타고 올라가며**, 부모 고루틴이나 `main()`에 걸어 둔 `defer recover()`는 자식 워커 고루틴의 패닉을 포착하지 못합니다. 워커 고루틴에서 복구되지 않은 패닉이 스택 최상단에 닿으면 프로세스 전체가 즉시 비정상 종료(`SIGABRT`)됩니다.

이를 봉쇄하려면 `defer`의 3대 동작 규칙을 정확히 지켜야 합니다.

1. **LIFO 역순 실행:** 한 함수 내 여러 `defer`는 등록 역순으로 실행되어 락·파일 자원을 의존 순서 반대로 안전하게 풉니다.
2. **등록 시점 인자 즉시 평가:** `defer fn(x)`의 인자 `x`는 선언 순간 값이 복사되므로, 최신 상태나 에러를 다루려면 인자 없는 클로저 `defer func() { ... }()`로 감싸야 합니다.
3. **루프 안 `defer` 누적 위험:** `for` 루프 안에 직접 `defer recover()`나 `defer f.Close()`를 쓰면 반복마다 실행되지 않고 바깥 함수가 끝날 때까지 누적됩니다.

따라서 프로덕션 `WorkerPool`은 네 가지 불변식을 결합합니다. 첫째, `min(limit, len(tasks))`로 워커 고루틴 수 상한을 클램핑합니다. 둘째, 워커 루프의 각 작업을 **즉시 실행 익명 함수 `func() { ... }()`**로 감싸 그 안에서 `defer recover()`를 걸어 패닉이 발생해도 해당 슬롯의 `error`로 변환하고(`idemguard` 미들웨어가 `defer recover()`로 `IN_FLIGHT` 잠금을 즉시 해제하는 패턴과 동일) 워커 고루틴은 다음 작업을 이어갑니다. 셋째, 구획 3(`4.0`) Go 메모리 모델상 서로 다른 슬라이스 원소(`results[job.index]`, `errs[job.index]`)는 독립된 메모리 위치이므로 사전 할당 슬라이스의 자기 인덱스에 직접 기록하면 락 없이 데이터 레이스 안전성과 입력 순서 보존을 동시에 확보합니다. 넷째, 작업 실행 직전 `ctx.Err()`를 검사해 이미 취소된 컨텍스트의 대기 작업은 건너뜁니다.

```go
package main

import (
	"context"
	"errors"
	"fmt"
	"sync"
)

type Task[T any] func(ctx context.Context) (T, error)

type taskJob[T any] struct {
	index int
	fn    Task[T]
}

func RunPool[T any](ctx context.Context, limit int, tasks []Task[T]) ([]T, []error) {
	results, errs := make([]T, len(tasks)), make([]error, len(tasks))
	if len(tasks) == 0 || limit <= 0 {
		return results, errs
	}
	jobs := make(chan taskJob[T], len(tasks))
	for i, fn := range tasks {
		jobs <- taskJob[T]{index: i, fn: fn}
	}
	close(jobs)

	var wg sync.WaitGroup
	workerCount := min(limit, len(tasks))
	wg.Add(workerCount)
	for range workerCount {
		go func() {
			defer wg.Done()
			for job := range jobs {
				if err := ctx.Err(); err != nil {
					errs[job.index] = err
					continue
				}
				// 작업 단위로 익명 함수를 감싸 defer/recover 수명을 단일 작업 안으로 격리
				func() {
					defer func() {
						if r := recover(); r != nil {
							errs[job.index] = fmt.Errorf("panic recovered: %v", r)
						}
					}()
					results[job.index], errs[job.index] = job.fn(ctx)
				}()
			}
		}()
	}
	wg.Wait()
	return results, errs
}

func main() {
	tasks := []Task[string]{
		func(context.Context) (string, error) { return "ok-0", nil },
		func(context.Context) (string, error) { panic("corrupt frame") },
		func(context.Context) (string, error) { return "", errors.New("timeout") },
		func(context.Context) (string, error) { return "ok-3", nil },
	}
	res, errs := RunPool(context.Background(), 2, tasks)
	fmt.Printf("results=%v errs=%v\n", res, errs)
}
```

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **채널 vs 뮤텍스 / `Once`** | 소유권 이전·다중화는 `chan`, 내부 불변식은 `Mutex`; `Once`는 `done` Fast Path + `defer Store(true)` | `LRU.Get`에 `RLock` 사용 시 레이스, `Once` 재귀 데드락·패닉 고정, `Mutex` 복사 | 비공개 `mu` + 포인터 리시버, 승격 시 Double-Check, 실패 재시도는 `Mutex`+`bool` |
| **`context.Context` 트리** | `cancelCtx`는 `children` 맵 재귀 `close(done)`, `valueCtx`는 `O(D)` 연결 리스트 | `defer cancel()` 누락 시 타이머/엔트리 누수, 비동기 후처리에 `reqCtx` 넘겨 실패 | 비공개 `struct{}` 키 사용, `WithoutCancel(ctx)` + 짧은 `WithTimeout` 및 `AfterFunc` |
| **`errgroup.WithContext`** | 첫 비-`nil` 에러 시 `errOnce` 기록 후 파생 `ctx` 취소, `SetLimit`은 생성 전 블로킹 | `g, ctx` 섀도잉 후 `g.Wait()` 뒤 후속 쿼리가 `context canceled`로 전멸 | `g, egCtx`로 변수 분리하고 후속 작업에는 `parentCtx` 전달, `SetLimit(n)` 상한 설정 |
| **`singleflight.Group`** | 동일 `key` 호출을 `call.wg`로 병합해 단 1회 실행 후 결과 참조 공유 | 호출자가 반환 슬라이스 변이 시 데이터 레이스, 느린 리더에 수백 요청 동반 행 | 반환값 불변 규약 또는 `bytes.Clone` 복사, `DoChan` + `select <-ctx.Done()` + `Forget` |
| **워커 풀 & `defer`/`recover`** | `panic`은 현재 고루틴 스택만 전파, `defer`는 LIFO·인자 즉시 평가 | 자식 워커 미복구 `panic`으로 전체 프로세스 크래시, 루프 안 `defer` 자원 누적 | `min(limit, len)` 워커 + 작업별 익명 함수 `defer recover()` + `results[idx]` 직접 쓰기 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `LRUCache.Get`은 값을 조회하는 메서드인데 왜 `sync.RWMutex`의 `RLock()`을 쓰면 안 되나요?**
>   **A.** `LRUCache.Get`은 조회와 동시에 내부 이중 연결 리스트에서 해당 노드를 맨 앞(MRU)으로 옮기는 포인터 변이(`moveToFront`)를 수행하므로, 여러 고루틴이 `RLock()`으로 동시 진입하면 링크 포인터가 깨져 즉시 데이터 레이스가 발생하기 때문입니다.
> * **Q. HTTP 요청이 끝난 뒤 실행하는 비동기 감사 로그에 원본 `reqCtx`나 `context.Background()` 대신 `context.WithoutCancel(reqCtx)`를 쓰는 이유는 무엇인가요?**
>   **A.** 원본 `reqCtx`를 그대로 넘기면 응답 완료 즉시 컨텍스트가 취소되어 DB 기록이 실패하고 `context.Background()`를 쓰면 `TraceID` 등 요청 메타데이터가 끊기므로, `WithoutCancel`로 값 체인은 보존한 채 취소 신호만 분리하고 별도 `WithTimeout`으로 상한을 거는 것입니다.
> * **Q. `g, ctx := errgroup.WithContext(ctx)`처럼 변수명을 덮어쓰고 `g.Wait()`가 에러 없이 성공한 뒤에도 후속 DB 쿼리가 `context canceled`로 실패하는 이유는 무엇인가요?**
>   **A.** `errgroup.Group.Wait()`는 내부 자원 정리를 위해 모든 고루틴이 에러 없이 끝난 정상 반환 시점에도 파생 `ctx`의 `cancel` 함수를 호출해 닫아 버리므로, 반드시 `g, egCtx`로 변수명을 분리해 후속 작업에는 원본 `parentCtx`를 넘겨야 합니다.
> * **Q. `singleflight.Group` 적용 후 반환된 `[]byte`를 수정할 때 레이스가 나고, 한 요청이 느려질 때 전체가 멈추는 문제는 어떻게 막나요?**
>   **A.** `singleflight`는 동일한 슬라이스·포인터 참조를 공유하므로 호출자 측에서 `bytes.Clone` 등으로 복사본을 만들어 변이 레이스를 막고, `Do` 대신 `DoChan`을 `select <-ctx.Done()`과 경합시키며 타임아웃 시 `Forget(key)`를 호출해 후속 요청을 격리합니다.
> * **Q. 부모 함수에 `defer recover()`를 두어도 자식 워커 고루틴의 `panic`이 프로세스를 죽이는 이유와 방어 방법은 무엇인가요?**
>   **A.** Go에서 `panic`은 발생한 해당 고루틴의 호출 스택만 거슬러 올라가며 부모 고루틴의 `recover()`로는 포착할 수 없으므로, 워커 루프 내부의 각 작업 실행을 즉시 실행 익명 함수로 감싸 그 안에서 `defer recover()`로 에러 변환을 마쳐야 합니다.

---

# Part 3. 프로덕션 표준 라이브러리, 데이터·직렬화 경계, 무중단 운영과 검증

## 구획 5. 에러 래핑 트리, 스트리밍 `io` · 엄격 JSON 경계, 아웃바운드 `net/http` 방어 (`6.0 → 7.3`)

---

<a id="error-values-wrapping-is-as-join"></a>
### `6.0` [Bridge 3] 예외 던지기(`throw`)에서 값으로서의 `error`와 래핑 트리(`%w` · `Is` · `As` · `Join`)로

구획 4(`5.8`)에서 `panic`은 배열 경계 초과나 초기화 불변식 파손 같은 복구 불능 결함에만 쓰고, 네트워크 타임아웃·레코드 미존재·입력 실패 같은 일반 오류는 값(`error`)으로 반환한다는 원칙을 세웠습니다. 그렇다면 이제 **"정상 제어 흐름의 일부로 반환된 `error` 값에 호출 계층의 문맥을 덧붙여 전파하면서도, 최초 원인의 정체성과 구체 타입을 어떻게 잃지 않고 판별하는가"**라는 질문이 이어집니다.

JavaScript/TypeScript의 `throw`는 예외가 던져진 순간 현재 함수를 즉시 이탈해 가장 가까운 `try/catch`가 나올 때까지 콜 스택을 보이지 않게 거슬러 올라가는(Stack Unwinding) 제어 흐름 점프입니다. 함수 시그니처만으로는 어떤 예외가 튀어나올지 컴파일러가 강제하지 못하며, `catch (err: unknown)` 경계에서야 `instanceof`로 타입을 좁혀야 합니다. 반면 Go의 `error`는 `Error() string` 메서드 하나만 요구하는 내장 인터페이스(`iface`: `itab` + `data` 2워드)이므로 실패 가능성 자체가 반환 타입에 드러납니다. 에러 역시 일반 값이기 때문에 변수에 담고 조건문으로 분기하며 트리로 감싸는 모든 동작이 런타임 예외 테이블 없이 평탄한 코드 흐름으로 처리됩니다.

실무에서 Go 에러 값을 표현하는 방식은 두 축으로 나뉩니다. 첫째는 전역 변수로 선언하는 **센티널 에러(Sentinel Error)**(`var ErrNotFound = errors.New("not found")`)입니다. `errors.New`는 호출마다 고유한 힙 주소를 가진 `*errors.errorString` 포인터를 돌려주므로, 문자열이 같더라도 서로 다른 인스턴스로 구분되어 정체성 비교에 쓰입니다. 둘째는 실패 필드·재시도 가능 여부 같은 문맥 데이터를 담는 **구조체 에러 타입**(`type ValidationError struct { Field string }`)입니다. 단일 상태 여부가 아니라 어느 필드가 왜 깨졌는지 호출자가 꺼내 써야 할 때 포인터 리시버(`*ValidationError`)로 `Error() string`을 구현해 반환합니다.

문제는 리포지토리 계층이 디버깅 문맥을 남기려고 `fmt.Errorf("repo.findUser(%d): %w", id, sql.ErrNoRows)`처럼 원인 에러를 감싸서(Wrapping) 올릴 때 생깁니다. `%w`를 만난 `fmt.Errorf`는 내부적으로 `Unwrap() error` 메서드를 구현한 `*fmt.wrapError` 래퍼 객체를 새로 만듭니다. 이 순간부터 바깥 `err`의 동적 타입은 더 이상 `sql.ErrNoRows`도 `*ValidationError`도 아닙니다. 따라서 상위 서비스나 핸들러가 습관적으로 `err == sql.ErrNoRows` 비교나 단순 타입 단언(`ve, ok := err.(*ValidationError)`)으로 검사하면 모두 `false`가 됩니다. 그 결과 `404 Not Found`나 `400 Bad Request`로 내려야 할 정상 실패가 미처리 오류로 분류되어 `500 Internal Server Error`로 둔갑하는 장애가 벌어집니다.

이 래핑 체인을 안전하게 관통하기 위해 Go 표준 라이브러리는 `errors.Is`와 `errors.As`를 제공합니다. 두 함수는 `Unwrap() error` 단일 체인뿐 아니라 Go 1.20의 `errors.Join(errs...)` 및 다중 `%w` 포맷이 생성하는 `Unwrap() []error` 다중 에러 트리까지 **깊이 우선 탐색(DFS)**으로 순회합니다. `errors.Is(err, target)`은 각 노드에서 `err == target`이 성립하거나 커스텀 `Is(error) bool`이 `true`를 반환할 때까지 하강하며, `errors.As(err, &target)`은 각 노드의 구체 타입이 `target` 포인터에 할당 가능한지 또는 커스텀 `As(any) bool`을 통과하는지 검사해 첫 일치 값을 채웁니다. 여러 입력 검증 실패를 한꺼번에 수집해야 하는 경로에서는 `errors.Join`으로 에러 트리를 묶어 호출자가 개별 원인을 `Is`와 `As`로 누락 없이 조회하게 만듭니다.

다만 `%w` 래핑은 내부 구현을 호출자에게 노출하는 양날의 검입니다. 외부 공개 패키지나 API 경계에서 `*pgconn.PgError`, `sql.ErrNoRows` 같은 저수준 DB 드라이버 에러를 그대로 `%w`로 감싸 내보내면 호출자가 내부 저장소 타입에 직접 결합(Coupling)되어 저장소 교체 시 호출부까지 깨집니다. 따라서 모듈이나 API 경계에서는 의도적으로 **`%v` 포맷팅으로 `Unwrap` 체인을 끊거나**, 내부 원인은 로그에만 남기고 도메인 센티널 에러(`ErrNotFound`, `ErrConflict`)로 변환해 반환해야 합니다.

```go
package main

import (
	"database/sql"
	"errors"
	"fmt"
)

type ValidationError struct {
	Field string
}

func (e *ValidationError) Error() string { return "invalid field: " + e.Field }

func findUser(id int) error {
	if id <= 0 {
		return errors.Join(&ValidationError{Field: "id"}, sql.ErrNoRows)
	}
	return fmt.Errorf("repo.findUser(%d): %w", id, sql.ErrNoRows)
}

func hideDriverBoundary(id int) error {
	// %v로 포맷팅하면 Unwrap 체인이 끊겨 호출자가 내부 sql.ErrNoRows에 결합되지 않음
	return fmt.Errorf("public.Lookup(%d): %v", id, findUser(id))
}

func main() {
	err := findUser(42)
	fmt.Println("direct ==:", err == sql.ErrNoRows)         // false
	fmt.Println("errors.Is:", errors.Is(err, sql.ErrNoRows)) // true

	joined := findUser(0)
	var ve *ValidationError
	fmt.Println("joined Is:", errors.Is(joined, sql.ErrNoRows)) // true
	fmt.Println("joined As:", errors.As(joined, &ve), ve.Field) // true id

	masked := hideDriverBoundary(42)
	fmt.Println("masked Is:", errors.Is(masked, sql.ErrNoRows)) // false
}
```

---

<a id="io-reader-lifecycle-and-limit-reader"></a>
### `6.3` 단발성 `io.Reader` 스트림 수명 주기와 `LimitReader` 절단 · `NopCloser` 요청 바디 복원

에러가 제어 흐름과 분리되지 않고 값으로 전파되듯, Go의 I/O 역시 데이터를 한 번에 메모리에 적재하지 않고 바이트 청크와 에러 상태를 함께 건네는 `io.Reader` 추상화 위에 서 있습니다. `6.0`의 에러 판별 규칙이 스트림 끝(`io.EOF`) 경계에서 어긋나면 데이터 유실이나 메모리 고갈로 직결됩니다.

`io.Reader`의 유일한 메서드 `Read(p []byte) (n int, err error)`는 버퍼 `p`에 최대 `len(p)`바이트를 채우고 실제로 읽은 바이트 수 `n`(`0 <= n <= len(p)`)과 에러를 반환합니다. 여기서 Go 표준이 규정하는 핵심 계약은 **"마지막 바이트를 읽는 바로 그 호출에서 `n > 0`과 `err == io.EOF`가 동시에 반환될 수 있다"**는 점입니다. 구현체에 따라 남은 바이트를 복사하며 곧바로 `io.EOF`를 함께 돌려주기도 하고, 먼저 `(n, nil)`을 반환한 뒤 다음 호출에서 `(0, io.EOF)`를 돌려주기도 합니다. 만약 호출자가 `if err != nil`을 먼저 검사해 탈출하면 마지막 `p[:n]` 데이터가 조용히 유실됩니다. 따라서 스트림을 직접 읽을 때는 반드시 **`if n > 0` 바이트를 먼저 소비한 뒤 `err == io.EOF` 여부를 판정**해야 합니다.

이 스트림 위에서 가장 흔히 터지는 장애는 `io.ReadAll`의 무방비 호출입니다. `io.ReadAll(r)`은 `io.EOF`를 만날 때까지 슬라이스 버퍼를 계속 확장하며 바이트를 힙에 누적합니다. `Content-Length`가 없는 청크(Chunked) 요청이나 악의적 업스트림이 수백 MB~수 GB의 무한 스트림을 밀어 넣을 때 `io.ReadAll`을 그대로 부르면, 몇 개의 요청만으로 힙이 팽창해 프로세스 OOM Kill이 발생합니다. 이를 막는 표준 래퍼가 `io.LimitReader(r, n)`입니다. `LimitedReader{R: r, N: n}`은 매 `Read`마다 `N`을 차감하다 `N <= 0`이 되면 즉시 `(0, io.EOF)`를 반환해 기저 소켓에서 더는 바이트를 퍼 올리지 못하도록 절단합니다.

여기서 정확한 상한 판별을 위해 한도 값은 `maxBytes`가 아닌 **`maxBytes + 1`**로 주어야 합니다. `io.LimitReader(r, maxBytes)`만 쓰면 딱 `maxBytes` 바이트인 정상 본문과 `maxBytes`를 넘어 잘린 악성 본문 모두 길이 `maxBytes`와 `err == nil`로 반환되어 구별할 수 없습니다. 반면 `maxBytes + 1`까지 읽은 뒤 `int64(len(buf)) > maxBytes`를 검사하면 정상 한도 요청은 통과시키고 1바이트라도 초과한 요청만 오탐 없이 `ErrBodyTooLarge`(`413`)로 거절할 수 있습니다. (HTTP 서버 핸들러에서 초과 시 잔여 스트림을 끊고 TCP 연결까지 닫아야 한다면 `http.MaxBytesReader(w, r.Body, maxBytes)`를 우선 사용합니다.)

또 하나의 실무 함정은 `http.Request.Body`(`io.ReadCloser`)가 **한 번만 앞으로 읽을 수 있는 단발성 스트림**이라는 사실입니다. 웹훅 서명 검증 미들웨어(`pgrelay`)가 HMAC-SHA256 상수 시간 비교(`hmac.Equal`)로 위변조를 확인하거나 멱등성 미들웨어(`idemguard`)가 본문 SHA-256 지문을 뜨기 위해 `r.Body`를 먼저 읽어 버리면, 내부 커서가 `io.EOF`에 도달합니다. 이어지는 비즈니스 핸들러가 `json.NewDecoder(r.Body)`를 호출해도 빈 `io.EOF`만 돌아와 모든 요청이 실패합니다. 이를 막으려면 `maxBytes + 1` 상한 검사와 서명 검증을 통과한 버퍼 `buf`로 **`r.Body = io.NopCloser(bytes.NewReader(buf))`**를 재대입해야 합니다. `bytes.NewReader(buf)`는 추가 복사 없이 `buf`를 처음부터 다시 읽는 `io.Reader`를 만들고, `io.NopCloser`는 아무 일도 하지 않는 `Close()`를 붙여 `io.ReadCloser` 계약을 복원합니다. 단, 본문 전체를 메모리에 복제하는 비용이 따르므로 `maxBytes` 상한이 작은(예: 64KB~1MB) JSON·서명 검증 미들웨어에만 적용하고 대용량 파일 업로드 경로에는 쓰지 않아야 합니다.

```go
package streamguard

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"io"
	"net/http"
)

var (
	ErrBodyTooLarge     = errors.New("request body exceeds limit")
	ErrInvalidSignature = errors.New("invalid webhook signature")
)

func readStreamSafely(r io.Reader) ([]byte, error) {
	var out []byte
	buf := make([]byte, 64)
	for {
		n, err := r.Read(buf)
		if n > 0 { // io.EOF와 함께 마지막 바이트가 반환될 수 있으므로 먼저 소비
			out = append(out, buf[:n]...)
		}
		if err == io.EOF {
			return out, nil
		}
		if err != nil {
			return nil, err
		}
	}
}

func ReadAndVerifyBody(r *http.Request, secret []byte, sigHex string, maxBytes int64) ([]byte, error) {
	if r.Body == nil {
		return nil, nil
	}
	defer r.Body.Close()

	// maxBytes+1까지 읽어 상한 이하 요청과 초과 요청을 오탐 없이 판별
	buf, err := readStreamSafely(io.LimitReader(r.Body, maxBytes+1))
	if err != nil {
		return nil, err
	}
	if int64(len(buf)) > maxBytes {
		return nil, ErrBodyTooLarge
	}

	mac := hmac.New(sha256.New, secret)
	mac.Write(buf)
	gotSig, err := hex.DecodeString(sigHex)
	if err != nil || !hmac.Equal(gotSig, mac.Sum(nil)) {
		return nil, ErrInvalidSignature
	}

	// 소진된 단발성 r.Body를 NopCloser로 복원해 하위 핸들러의 EOF 장애 방지
	r.Body = io.NopCloser(bytes.NewReader(buf))
	return buf, nil
}
```

---

<a id="encoding-json-precision-and-strict-decode"></a>
### `6.6` `encoding/json`의 `float64` 53비트 정밀도 손실(`UseNumber`), 3중 엄격 디코딩, HTML 이스케이프 함정

`io.LimitReader`와 `http.MaxBytesReader`로 스트림 크기 경계를 잠갔다면, 이제 바이트열을 Go 타입으로 파싱하고 직렬화하는 `encoding/json` 경계에서 데이터가 조용히 변조되는 세 가지 지뢰를 해부할 차례입니다.

첫 번째 지뢰는 **`any` 또는 `map[string]any` 디코딩 시 발생하는 64비트 정수 정밀도 손실**입니다. 대상 타입이 `int64`가 아닌 빈 인터페이스(`any`)로 주어지면, `encoding/json`은 JSON 숫자를 모두 IEEE 754 `float64`로 기본 변환합니다. `float64`의 가수부(Significand)는 53비트이므로 정확히 표현 가능한 정수는 **`2^53 = 9,007,199,254,740,992`**까지입니다. Snowflake ID나 64비트 시퀀스(예: `9007199254740993`)를 `map[string]any`로 잠깐 파싱했다가 다시 마샬링하면 하위 비트가 조용히 반올림되어 `9007199254740992`로 변조됩니다. API 프록시나 감사 로그 미들웨어에서 에러 없이 ID가 바뀌는 치명적 장애입니다. 이를 막으려면 `dec := json.NewDecoder(r); dec.UseNumber()`를 설정해 숫자를 원문 문자열 래퍼인 **`json.Number`**로 보존한 뒤 `.Int64()`로 무손실 변환해야 합니다.

두 번째 지뢰는 **기본 디코더의 미지 필드 무시와 다중 객체 밀수(JSON Smuggling)**입니다. 기본 `json.Unmarshal`은 구조체에 없는 필드(`{"event_id":1,"role":"admin"}`)나 오타(`"emial"`)를 에러 없이 무시합니다. 게다가 `json.NewDecoder`는 스트림 파서여서 `{"event_id":1}{"event_id":2}`처럼 두 객체가 붙어 들어와도 첫 객체만 읽고 즉시 `nil`을 반환합니다. 따라서 인바운드 API 경계에서는 다음 **3중 엄격 디코딩**이 표준 방어선입니다.

1. **`Content-Type`과 크기 상한 분리:** `mime.ParseMediaType`으로 `"application/json"` 여부를 검사(`415`)하고, `http.MaxBytesReader` 초과(`*http.MaxBytesError` → `413`)를 일반 파싱 오류(`400`)와 분리합니다.
2. **미지 필드 차단:** `dec.DisallowUnknownFields()`를 켜고 1차 `dec.Decode(&dst)`를 호출해 정의되지 않은 필드와 오타를 즉시 거절합니다.
3. **후행 토큰 차단:** 1차 디코딩 직후 `var extra any; if err := dec.Decode(&extra); !errors.Is(err, io.EOF)`를 한 번 더 검증해 뒤에 붙은 밀수 객체나 쓰레기 토큰을 `400`으로 차단합니다.

단, 외부 웹훅 수신기나 클라이언트 SDK처럼 공급자가 새 필드를 추가해도 호환성을 유지해야 하는 경로에서는 `DisallowUnknownFields()`를 의도적으로 생략하는 트레이드오프를 택합니다.

세 번째 지뢰는 **기본 HTML 이스케이프와 제로 값(`0`, `""`)·`null`·누락 구분**입니다. `json.Marshal`과 기본 `json.Encoder`는 JSON을 `<script>` 태그에 넣던 초기 웹 관행 때문에 `<`, `>`, `&`를 `\u003c`, `\u003e`, `\u0026`으로 이스케이프합니다. 이로 인해 사전 서명된 URL(`https://ex.com?a=1&b=2`)이나 웹훅 서명용 JSON 원문이 변조되어 서명 검증이 깨지므로, 원문 보존이 필요할 때는 `enc := json.NewEncoder(&buf); enc.SetEscapeHTML(false)`를 써야 합니다. 또한 Go 구조체 필드는 기본 제로 값(`0`, `""`)을 가지므로 `PATCH` 요청에서 `"limit": 0`(명시적 0)과 누락·`null`을 구분하려면 `*int` 포인터가 필요합니다. 기존 `omitempty` 태그는 포인터 `nil`뿐 아니라 값 타입 `0`이나 빈 문자열까지 일괄적으로 생략하고 `time.Time{}`은 생략하지 못하는 한계가 있었으나, **Go 1.24에 추가된 `omitzero` 태그**는 `IsZero() bool` 또는 타입 제로 값을 기준으로 생략 여부를 결정하므로 `*int`와 결합해 `nil`만 생략하고 `&0`은 `"limit":0`으로 보존할 수 있습니다.

```go
package jsoncodec

import (
	"bytes"
	"encoding/json"
	"errors"
	"io"
	"strings"
)

type WebhookPayload struct {
	EventID int64  `json:"event_id"`
	URL     string `json:"url"`
	Limit   *int   `json:"limit,omitzero"` // nil이면 생략, 포인터로 0과 누락 구분
}

func DecodeStrictJSON(r io.Reader, dst any) error {
	dec := json.NewDecoder(r)
	dec.DisallowUnknownFields() // 1차: 구조체에 없는 미지/오타 필드 차단
	if err := dec.Decode(dst); err != nil {
		return err
	}
	var extra any
	if err := dec.Decode(&extra); !errors.Is(err, io.EOF) {
		return errors.New("trailing JSON data after first object") // 2차: 다중 객체 밀수 차단
	}
	return nil
}

func DecodeDynamicID(raw string) (int64, error) {
	dec := json.NewDecoder(strings.NewReader(raw))
	dec.UseNumber() // any/map 디코딩 시 float64(53비트) 정밀도 손실 방지
	var m map[string]any
	if err := dec.Decode(&m); err != nil {
		return 0, err
	}
	num, ok := m["id"].(json.Number)
	if !ok {
		return 0, errors.New("missing json.Number id")
	}
	return num.Int64()
}

func MarshalUnescaped(v any) ([]byte, error) {
	var buf bytes.Buffer
	enc := json.NewEncoder(&buf)
	enc.SetEscapeHTML(false) // URL 쿼리의 '&', '<', '>' 변조 방지
	if err := enc.Encode(v); err != nil {
		return nil, err
	}
	return bytes.TrimSuffix(buf.Bytes(), []byte("\n")), nil
}
```

---

<a id="http-client-transport-timeouts-and-drain"></a>
### `7.0` 아웃바운드 `http.Client`: `WithContext` 재할당, `Transport` 세분화 타임아웃, Keep-Alive 바디 드레인(`MaxIdleConnsPerHost`)

인바운드 요청의 바디 크기와 JSON 경계를 잠갔다면, 이제 외부 결제사나 웹훅 수신처로 요청을 내보내는 아웃바운드 `net/http` 경계로 넘어갑니다. 아웃바운드 장애의 상당수는 네트워크 단절보다도 `http.Client`와 `http.Transport`가 소켓과 고루틴을 붙잡고 재사용하는 규칙을 놓쳐 기본값을 그대로 둔 데서 비롯됩니다.

첫 번째 함정은 **`http.Request.WithContext(ctx)`의 반환값 재할당 누락**입니다. 표준 구현에서 `r.WithContext(ctx)`는 리시버 `r`을 제자리 수정하지 않고 `r2 := new(Request); *r2 = *r; r2.ctx = ctx; return r2` 형태로 얕은 복사본을 반환합니다. `req.WithContext(ctx)`만 호출하고 반환값을 받지 않으면 `client.Do(req)`에 넘어가는 원본 `req`는 여전히 `context.Background()`를 유지하므로, 상위 요청이 취소되어도 아웃바운드 호출이 중단되지 않습니다. 반드시 `req = req.WithContext(ctx)`로 재할당하거나 `http.NewRequestWithContext(ctx, ...)`를 써야 합니다.

두 번째 함정은 **타임아웃이 `0`(무제한)인 `http.DefaultClient` 방치**입니다. 패키지 전역 `http.Get`이나 `&http.Client{}`는 연결부터 응답 대기까지 상한이 없어, 업스트림이 소켓만 열어 두고 응답을 멈추면 호출 고루틴과 파일 디스크립터(FD)가 무기한 묶입니다. 프로덕션에서는 전용 `http.Client`와 `http.Transport`를 만들어 단계별 타임아웃을 분리해야 합니다.

* **`(&net.Dialer{Timeout: 5 * time.Second}).DialContext`:** TCP 3-way 핸드셰이크 완료 상한입니다.
* **`Transport.TLSHandshakeTimeout`:** TLS 협상 완료 상한입니다.
* **`Transport.ResponseHeaderTimeout`:** 요청 전송 후 첫 응답 헤더 바이트 수신까지의 상한입니다.
* **`Transport.IdleConnTimeout`:** 유휴 Keep-Alive 소켓 유지 시간입니다.
* **`http.Client.Timeout`:** Dial부터 `resp.Body`를 끝까지 읽을 때까지의 총 시간 상한입니다. 대용량 스트리밍이나 SSE 응답에서는 정상 수신까지 끊기지 않도록 `Client.Timeout`을 `0`으로 두고 `ResponseHeaderTimeout`과 요청 `ctx`로 수명을 제어합니다.

세 번째 함정은 **HTTP/1.1 Keep-Alive 커넥션 풀 파손과 로컬 포트 `TIME_WAIT` 고갈**입니다. `net/http.Transport` 내부의 `persistConn.readLoop`는 하나의 TCP 연결을 재사용할 때 이전 응답의 잔여 바이트가 다음 응답 헤더를 오염시키지 않도록, **`resp.Body`가 `io.EOF`까지 완전히 읽힌 경우에만 소켓을 유휴 풀로 되돌립니다**. 에러 상태 코드(`4xx`/`5xx`)만 확인하고 본문을 읽지 않은 채 `defer resp.Body.Close()`로 빠져나가면, `persistConn`은 스트림에 바이트가 남아 있다고 판단해 해당 TCP 소켓을 즉시 닫아(`Close()`) 버립니다. 게다가 `http.DefaultTransport`는 전체 풀 `MaxIdleConns`는 `100`이면서도 호스트당 유휴 상한인 **`DefaultMaxIdleConnsPerHost` 기본값이 단 `2`개**입니다. 단일 업스트림으로 초당 수백 건을 호출할 때 본문 드레인을 빼먹거나 호스트당 풀을 늘리지 않으면 매 요청마다 새 TCP + TLS 핸드셰이크와 소켓 종료가 반복되어 커널 Ephemeral Port가 `TIME_WAIT` 상태로 고갈됩니다.

따라서 응답 성공·실패와 무관하게 `defer`에서 **`io.Copy(io.Discard, io.LimitReader(resp.Body, 1<<20))`**로 상한(1MB)을 두고 드레인한 뒤 `resp.Body.Close()`를 호출해야 Keep-Alive 풀 재사용이 보장됩니다. 상한을 두었으므로 비정상적으로 큰 응답은 1MB만 비우고 차라리 소켓을 닫아 대역폭 낭비를 막을 수 있으며, 집중 트래픽을 받는 클라이언트는 `MaxIdleConnsPerHost`를 동시 요청 수준(예: 20~100)으로 올려야 합니다.

```go
package httpclient

import (
	"context"
	"io"
	"net"
	"net/http"
	"time"
)

func NewProdHTTPClient() *http.Client {
	tr := &http.Transport{
		DialContext: (&net.Dialer{
			Timeout:   5 * time.Second,
			KeepAlive: 30 * time.Second,
		}).DialContext,
		TLSHandshakeTimeout:   5 * time.Second,
		ResponseHeaderTimeout: 10 * time.Second,
		IdleConnTimeout:       90 * time.Second,
		MaxIdleConns:          100,
		MaxIdleConnsPerHost:   32, // DefaultMaxIdleConnsPerHost(2) TIME_WAIT 고갈 방지
	}
	return &http.Client{Transport: tr, Timeout: 30 * time.Second}
}

func FetchAndReuseConn(ctx context.Context, client *http.Client, url string) ([]byte, int, error) {
	req, err := http.NewRequest(http.MethodGet, url, nil)
	if err != nil {
		return nil, 0, err
	}
	req = req.WithContext(ctx) // 새 얕은 복사본을 반환하므로 반드시 재할당

	resp, err := client.Do(req)
	if err != nil {
		return nil, 0, err
	}
	defer func() {
		// 4xx/5xx 포함 잔여 바디(상한 1MB)를 EOF까지 비워야 persistConn이 풀로 반환됨
		_, _ = io.Copy(io.Discard, io.LimitReader(resp.Body, 1<<20))
		_ = resp.Body.Close()
	}()

	body, err := io.ReadAll(io.LimitReader(resp.Body, 4<<20))
	return body, resp.StatusCode, err
}
```

---

<a id="dialcontext-ssrf-guard-and-netip-unmap"></a>
### `7.3` [심화] `DialContext` 리터럴 IP 고정과 `netip.Addr.Unmap()` 기반 아웃바운드 SSRF 가드

> **선행 기저:** [web/nodejs-nestjs.md](../web/nodejs-nestjs.md) Ch 5.1에서 다룬 SSRF 공격 원리와 클라우드 메타데이터(169.254.169.254) 탈취 시나리오를 전제로, Go 네트워크 스택 수준에서 TOCTOU 빈틈을 닫는 구현만 다룹니다.

`7.0`에서 확인했듯 아웃바운드 `http.Client`가 TCP 소켓을 여는 실제 관문은 `http.Transport.DialContext`입니다. 사용자가 입력한 웹훅 URL을 서버가 대신 페치할 때, 핸들러 앞단에서 URL 문자열이나 `net.LookupIP`를 선검사하고 `client.Do`를 호출하는 패턴은 Go 네트워크 스택의 동작 방식 때문에 구조적인 우회 틈을 남깁니다.

먼저 IP 검증 타입부터 구형 `net.IP`가 아닌 Go 1.18+의 **`net/netip.Addr`**를 사용해야 합니다. `net.IP`는 `[]byte` 슬라이스여서 파싱마다 힙 할당이 생기고 비교 연산이 불편할 뿐 아니라, 16바이트 IPv4-매핑 IPv6 표현과 4바이트 IPv4 표현이 섞일 때 대역 필터가 어긋나기 쉽습니다. 반면 `netip.Addr`은 비교 가능한 불변 값 타입(제로 힙 할당)이며, 듀얼스택 커널의 단골 우회 벡터인 **IPv4-매핑 IPv6(`::ffff:169.254.169.254`, `::ffff:127.0.0.1`)**를 순수 IPv4로 벗겨내는 **`addr.Unmap()`** 메서드를 제공합니다. `Unmap()`을 누락하면 `::ffff:169.254.169.254`에 대해 `IsLoopback()`이나 `IsLinkLocalUnicast()`가 `false`를 반환하지만, 커널 듀얼스택 소켓은 실제 `169.254.169.254`로 연결해 버립니다. `ip := addr.Unmap()`으로 먼저 정규화한 뒤에야 표준 대역 메서드와 CGNAT·클라우드 VPC 내부 대역(`100.64.0.0/10` 등 `netip.Prefix`) 차단이 정확히 동작합니다.

더 치명적인 결함은 **DNS Rebinding TOCTOU(Time-of-Check to Time-of-Use)**입니다. 핸들러가 먼저 `net.LookupIP`로 공인 IP를 확인한 뒤 `client.Do`를 실행하면, `Transport` 기본 `Dialer`가 두 번째 DNS 조회를 수행하는 짧은 사이에 TTL=0 공격자 DNS가 응답을 `169.254.169.254`로 바꿔칠 수 있습니다. 또한 공격자 DNS가 `[93.184.216.34, 169.254.169.254]` 복합 레코드를 돌려줄 때 첫 IP만 검사하면 폴백 연결로 내부망이 열립니다. Go 표준 `net/http`에서 이 빈틈을 닫으려면 다섯 가지 방어를 결합해야 합니다.

1. **`Proxy: nil` 명시:** 기본 `http.ProxyFromEnvironment`가 `HTTP_PROXY` 환경변수를 읽어 커스텀 `DialContext` 검사를 우회하는 경로를 차단합니다.
2. **`DialContext` 내부 단일 DNS 해석 및 전수 검사:** 리터럴 IP가 아닌 호스트명은 `DialContext` 안에서 `LookupNetIP`를 **단 1회**만 호출하고, 반환된 **모든 IP**를 순회 검사해 하나라도 차단 대역이면 즉시 `ErrSSRFBlocked`를 반환합니다.
3. **검증된 리터럴 IP 고정 연결 + TLS SNI 유지:** 검사를 통과한 `net.JoinHostPort(ips[0].Unmap().String(), port)` 리터럴 IP로 `dialer.DialContext`를 호출해 두 번째 DNS 조회 자체를 없앱니다. 이때 하위 TCP 연결이 리터럴 IP로 열려도 `http.Transport`는 TLS 핸드셰이크의 `ServerName`(SNI 및 인증서 SAN 검증)에 원래 요청 URL 호스트명을 유지하므로 정상 HTTPS 인증서 검증은 깨지지 않습니다.
4. **`net.Dialer.Control` 커널 직전 재검증:** `connect(2)` 직전 OS 소켓 수준에서 피어 주소를 한 번 더 `SafeSocketControl`로 검증합니다.
5. **`CheckRedirect` 매 홉 검증:** `302 Location: http://169.254.169.254/`나 `file://` 리다이렉트 우회를 막기 위해 최대 홉 수와 스킴(`http`/`https`)을 매 홉 검사하고, 후속 연결은 다시 `DialContext`가 차단하도록 묶습니다.

```go
package ssrfguard

import (
	"context"
	"errors"
	"fmt"
	"net"
	"net/http"
	"net/netip"
	"syscall"
	"time"
)

var (
	ErrSSRFBlocked = errors.New("outbound address blocked by SSRF guard")
	cgnatPrefix    = netip.MustParsePrefix("100.64.0.0/10")
)

func IsBlockedIP(addr netip.Addr) bool {
	if !addr.IsValid() {
		return true
	}
	ip := addr.Unmap() // ::ffff:169.254.169.254 -> 169.254.169.254 정규화
	return ip.IsLoopback() || ip.IsPrivate() || ip.IsLinkLocalUnicast() ||
		ip.IsLinkLocalMulticast() || ip.IsMulticast() || ip.IsUnspecified() ||
		cgnatPrefix.Contains(ip)
}

func SafeSocketControl(_, address string, _ syscall.RawConn) error {
	host, _, err := net.SplitHostPort(address)
	if err != nil {
		return fmt.Errorf("%w: invalid peer address", ErrSSRFBlocked)
	}
	if ip, err := netip.ParseAddr(host); err != nil || IsBlockedIP(ip) {
		return fmt.Errorf("%w: peer %s forbidden", ErrSSRFBlocked, host)
	}
	return nil
}

func NewSSRFGuardedClient(lookup func(context.Context, string, string) ([]netip.Addr, error)) *http.Client {
	if lookup == nil {
		lookup = net.DefaultResolver.LookupNetIP
	}
	dialer := &net.Dialer{Timeout: 4 * time.Second, Control: SafeSocketControl}
	tr := &http.Transport{
		Proxy: nil, // HTTP_PROXY 환경변수로 인한 DialContext 우회 차단
		DialContext: func(ctx context.Context, network, addr string) (net.Conn, error) {
			host, port, err := net.SplitHostPort(addr)
			if err != nil {
				return nil, err
			}
			var ips []netip.Addr
			if literal, err := netip.ParseAddr(host); err == nil {
				ips = []netip.Addr{literal}
			} else if ips, err = lookup(ctx, "ip", host); err != nil || len(ips) == 0 {
				return nil, fmt.Errorf("dns lookup failed: %w", err)
			}
			for _, ip := range ips { // 복합 레코드 내 모든 IP 전수 검증
				if IsBlockedIP(ip) {
					return nil, fmt.Errorf("%w: %s", ErrSSRFBlocked, ip.Unmap())
				}
			}
			return dialer.DialContext(ctx, network, net.JoinHostPort(ips[0].Unmap().String(), port))
		},
		ResponseHeaderTimeout: 4 * time.Second,
	}
	return &http.Client{
		Transport: tr,
		Timeout:   5 * time.Second,
		CheckRedirect: func(req *http.Request, via []*http.Request) error {
			if len(via) >= 3 || (req.URL.Scheme != "http" && req.URL.Scheme != "https") {
				return ErrSSRFBlocked
			}
			return nil
		},
	}
}
```

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **에러 래핑 트리** | `%w`는 `Unwrap() error` 생성, `errors.Join`은 `Unwrap() []error` 트리 구성 후 `Is`/`As`가 DFS 순회 | `%w` 에러에 `==` 또는 직접 타입 단언 시 404/400이 500으로 둔갑, 공개 경계 `%w` 남용 시 DB 결합 | 내부 판별은 `errors.Is`/`errors.As`, 공개 패키지·API 경계는 `%v` 차단 또는 도메인 에러 변환 |
| **스트리밍 `io` 경계** | `io.Reader.Read`는 `n > 0`과 `io.EOF` 동시 반환 가능, `r.Body`는 단발성 커서 스트림 | 무방비 `io.ReadAll`로 힙 OOM, 서명 검증 미들웨어 선독 후 하위 핸들러 빈 `EOF` | `n > 0` 선소비 후 `err` 판정, `io.LimitReader(r, max+1)` 절단 및 `io.NopCloser(bytes.NewReader(buf))` 복원 |
| **엄격 `encoding/json`** | `any` 숫자는 `float64`(53비트) 변환, 기본 `Decoder`는 미지 필드 및 후행 객체 통과 | `2^53` 초과 64비트 ID 변조, 권한 필드 주입 및 다중 객체 밀수, `&`의 `\u0026` 이스케이프 | `dec.UseNumber()`, `DisallowUnknownFields()` + 2차 `Decode(&extra)` `io.EOF` 검증, `SetEscapeHTML(false)`·`omitzero` |
| **아웃바운드 `http.Client`** | `req.WithContext`는 새 복사본 반환, `persistConn`은 본문 `EOF`까지 읽힌 경우만 풀 반환 | 재할당 누락 시 취소 무력화, `DefaultClient` 무한 대기, 드레인 누락 및 `MaxIdleConnsPerHost=2`로 `TIME_WAIT` 고갈 | `req = req.WithContext(ctx)`, `Transport` 단계별 타임아웃 분리, `io.LimitReader` 드레인 후 `Close`, `MaxIdleConnsPerHost` 상향 |
| **네트워크 SSRF 가드** | `netip.Addr.Unmap()`으로 `::ffff:` 정규화 후 `DialContext` 내부 단일 DNS 해석·리터럴 IP 고정 | 사전 `LookupIP` 후 `client.Do` 사이 DNS Rebinding TOCTOU, 복합 레코드 폴백, `::ffff:169.254.169.254` 우회 | `Proxy: nil`, `DialContext` 전수 검사·리터럴 다이얼, `net.Dialer.Control` 재검증, `CheckRedirect` 매 홉 검사 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `errors.Is`가 있는데도 왜 함수 경계에서 `%w` 대신 `%v`로 에러를 감싸야 하는 경우가 있나요?**
>   **A.** `%w`는 내부 원인 에러를 호출자에게 노출해 패키지 공개 계약의 일부로 만들어 버리므로, 외부 API나 라이브러리 경계에서 내부 DB 드라이버 에러 결합을 끊으려면 의도적으로 `%v`로 체인을 단절하거나 도메인 에러로 치환해야 합니다.
> * **Q. 미들웨어에서 `r.Body`를 읽고 HMAC 검증을 한 뒤 `io.NopCloser(bytes.NewReader(buf))`로 복원할 때 주의할 점은 무엇인가요?**
>   **A.** `io.LimitReader(r.Body, maxBytes+1)` 같은 크기 상한 없이 `r.Body`를 읽어 버퍼에 복제하면 대용량 업로드 요청 한 번에 힙 OOM이 발생할 수 있으므로, 반드시 바디 크기 상한을 먼저 강제한 경로에서만 복원 패턴을 사용해야 합니다.
> * **Q. `http.Client`에서 `defer resp.Body.Close()`를 꼭 썼는데도 왜 `TIME_WAIT` 포트 고갈이 발생하나요?**
>   **A.** `http.Transport`의 `persistConn`은 HTTP/1.1 스트림 오염을 막기 위해 응답 본문이 `io.EOF`까지 완전히 소비된 경우에만 소켓을 풀로 돌려보내고 그렇지 않으면 즉시 소켓을 닫아 버리며, 여기에 호스트당 기본 유휴 연결 상한인 `DefaultMaxIdleConnsPerHost`가 단 2개로 제한되어 있기 때문입니다.
> * **Q. `DialContext`에서 도메인명 대신 리터럴 IP로 `dialer.DialContext`를 호출하면 HTTPS 요청의 TLS 인증서 검증이 깨지지 않나요?**
>   **A.** Go의 `http.Transport`는 하위 TCP 연결이 리터럴 IP로 수립되더라도 TLS 핸드셰이크의 `ServerName`(SNI 및 인증서 SAN 대조 기준)에는 원래 요청 URL의 호스트명을 그대로 사용하므로, DNS Rebinding 차단과 정상적인 HTTPS 검증을 동시에 만족할 수 있습니다.

---

## 구획 6. 인바운드 `http.Server` 하드닝, `database/sql` · `pgx` 커넥션 풀과 트랜잭션 규율 (`7.5 → 8.8`)

---

<a id="http-server-slowloris-maxbytes-servemux"></a>
### `7.5` `http.Server` 연결별 고루틴 모델, `ReadHeaderTimeout`(Slowloris 방어), `MaxBytesReader`와 Go 1.22+ `ServeMux`

직전 구획 5(`7.0~7.3`)에서 아웃바운드 `http.Client`와 `http.Transport`의 단계별 타임아웃 및 본문 드레인 규율을 다루었다면, 이제는 반대편 인바운드 경계인 `net/http.Server`가 TCP 연결을 어떤 고루틴 모델로 처리하며 저속 공격과 대용량 요청을 어떻게 방어하는지 살펴볼 차례입니다.

`net/http.Server`의 `Serve` 루프는 `Accept`로 새 TCP 연결을 수락할 때마다 내부 `conn` 객체를 만들고 `go c.serve(connCtx)`로 **연결당 하나의 고루틴**을 띄웁니다. HTTP/1.1에서는 이 고루틴이 Keep-Alive 루프를 돌며 요청을 순차 파싱해 `Handler.ServeHTTP`를 호출하고, HTTP/2에서는 동시 스트림마다 별도 고루틴을 파생시킵니다. 고루틴 초기 스택은 2KB로 가볍지만, 연결마다 커널 TCP 소켓 FD와 `bufio.Reader`/`bufio.Writer` 버퍼, TLS 상태가 묶여 있으므로 멈추거나 유휴 상태로 방치된 연결이 누적되면 곧바로 프로세스 FD 한도 초과(`too many open files`)와 힙 고갈로 이어집니다.

프로덕션에서 가장 위험한 실수는 `http.ListenAndServe(":8080", mux)`나 필드를 비운 `&http.Server{}`를 그대로 배포하는 것입니다. 기본 `http.Server`의 타임아웃 필드(`ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout`, `IdleTimeout`)는 전부 `0`(무제한)입니다. 공격자가 TCP 연결만 맺고 헤더 끝 빈 줄(`\r\n\r\n`)을 보내지 않은 채 몇 초에 1바이트씩만 흘려보내는 **Slowloris 공격**을 걸면, 핸들러에 진입조차 못 한 채 서버의 `conn.serve` 고루틴과 FD가 모두 소진됩니다. 따라서 인바운드 서버는 역할을 분리한 3단계 타임아웃 계층으로 설계해야 합니다.

1. **`ReadHeaderTimeout`(예: `5 * time.Second`):** TCP 수락 후 요청 라인과 HTTP 헤더 읽기 완료까지만 제한합니다. `ReadTimeout`은 헤더와 요청 본문(`r.Body`) 전체 읽기 시간을 제한해 대용량 업로드까지 끊을 수 있지만, `ReadHeaderTimeout`은 Slowloris 헤더 지연만 차단하면서 정상 스트리밍 업로드와 공존합니다.
2. **`IdleTimeout`(예: `60 * time.Second`):** Keep-Alive 연결에서 다음 요청 헤더가 도착할 때까지 유휴 소켓을 유지할 상한입니다(`0`이면 `ReadTimeout`을 따르고 둘 다 `0`이면 무제한).
3. **`WriteTimeout`(예: `15 * time.Second`):** 헤더 읽기 종료부터 응답 쓰기 완료까지의 상한입니다. 핸들러 내부 컨텍스트 타임아웃(예: 10초)보다 여유 있게 설정해야 핸들러가 정상적으로 `504` JSON 에러를 쓰기 전에 소켓이 끊기는 경합을 피할 수 있습니다.

요청 본문 제한에서도 구획 5(`6.3`)의 `io.LimitReader`와 중요한 차이가 있습니다. `io.LimitReader(r.Body, limit)`은 한도에 닿으면 조용히 `io.EOF`를 반환해 정상 종료처럼 보이고 Keep-Alive 연결도 살려 둡니다. 반면 **`http.MaxBytesReader(w, r.Body, limit)`**는 초과 시 `*http.MaxBytesError`를 반환해 `413 Payload Too Large` 분기를 가능하게 할 뿐 아니라, 내부 `ResponseWriter`의 `requestTooLarge` 플래그를 세워 **응답 전송 직후 서버가 해당 TCP 연결을 닫도록 지시**합니다. 공격자가 수백 MB의 잔여 데이터를 계속 보내도 서버가 드레인에 자원을 쓰지 않도록 연결 단위로 끊어 내는 장치입니다.

라우팅 계층에서는 Go 1.22부터 표준 `http.ServeMux`만으로 외부 라우터 없이 프로덕션 패턴을 구현할 수 있습니다. `"GET /orders/{id}"`처럼 메서드·경로 파라미터(`r.PathValue("id")`), 나머지 전체 와일드카드(`{path...}`), 정확한 루트(`{$}`)를 지원합니다. 매칭 우선순위는 등록 순서가 아니라 **더 구체적인 패턴이 항상 우선**하며, 모호하게 겹치는 패턴 쌍은 부팅 시 `panic`으로 조기 노출됩니다. 또한 `GET` 등록 시 `HEAD`가 자동 매칭되고, 다른 메서드로 요청하면 `405 Method Not Allowed`와 `Allow` 헤더를 자동 생성합니다.

```go
package main

import (
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func newHardenedServer(addr string, maxBody int64) *http.Server {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /orders/{id}", func(w http.ResponseWriter, r *http.Request) {
		_, _ = fmt.Fprintf(w, "id=%s", r.PathValue("id"))
	})
	mux.HandleFunc("POST /orders", func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, maxBody)
		defer r.Body.Close()
		if _, err := io.ReadAll(r.Body); err != nil {
			var maxErr *http.MaxBytesError
			if errors.As(err, &maxErr) {
				http.Error(w, "payload too large", http.StatusRequestEntityTooLarge)
				return
			}
			http.Error(w, "bad request", http.StatusBadRequest)
			return
		}
		w.WriteHeader(http.StatusCreated)
	})
	return &http.Server{
		Addr:              addr,
		Handler:           mux,
		ReadHeaderTimeout: 5 * time.Second,  // Slowloris 방어 (업로드 바디 미차단)
		WriteTimeout:      15 * time.Second, // 핸들러 ctx 타임아웃보다 여유 있게 설정
		IdleTimeout:       60 * time.Second,
	}
}

func TestHardenedServer(t *testing.T) {
	srv := newHardenedServer(":0", 16)
	ts := httptest.NewServer(srv.Handler)
	defer ts.Close()

	resp, err := ts.Client().Post(ts.URL+"/orders", "application/json", strings.NewReader(strings.Repeat("a", 32)))
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusRequestEntityTooLarge {
		t.Fatalf("got %d, want 413", resp.StatusCode)
	}

	getResp, err := ts.Client().Get(ts.URL + "/orders/ord-42")
	if err != nil {
		t.Fatal(err)
	}
	defer getResp.Body.Close()
	if body, _ := io.ReadAll(getResp.Body); string(body) != "id=ord-42" {
		t.Fatalf("got %q, want id=ord-42", body)
	}
}
```

---

<a id="response-writer-unwrap-and-header-commit"></a>
### `7.8` 미들웨어 체인 불변식: `ResponseWriter.Unwrap()`(`ResponseController`), 헤더 커밋 경계, `ErrAbortHandler` 재패닉

`http.Server`와 `ServeMux`로 진입 경계를 세웠다면, 다음은 로깅·메트릭·패닉 복구용 `func(http.Handler) http.Handler` 양파껍질 미들웨어 체인을 겹칠 때 깨지기 쉬운 세 가지 런타임 불변식을 짚어 볼 차례입니다.

첫 번째 불변식은 **`http.ResponseWriter` 래핑 시 발생하는 선택적 인터페이스 소실**입니다. `net/http`가 넘기는 실제 응답 객체 `*http.response`는 `http.ResponseWriter` 외에 `http.Flusher`, `http.Hijacker`, `SetWriteDeadline` 같은 선택적 인터페이스를 구현합니다. 그런데 로깅·메트릭용으로 `type statusRecorder struct { http.ResponseWriter; status int }`처럼 감싸면, 새 래퍼 타입의 `itab`에 원본 메서드가 노출되지 않거나 다중 래핑이 겹치며 하위 SSE·WebSocket 핸들러의 `w.(http.Flusher)` 타입 단언(`1.2`절 `iface`)이 실패합니다.

Go 1.20부터는 **`Unwrap() http.ResponseWriter` 메서드와 `http.NewResponseController(w)`**가 표준 해법입니다. 래퍼가 `Unwrap()`을 구현해 두면 `http.NewResponseController(w).Flush()`나 `SetWriteDeadline()`이 `Unwrap()` 체인을 따라 내려가 원본 `Flusher`나 데드라인 구현체를 자동으로 찾습니다. 또한 감사 로그용으로 응답 본문을 캡처할 때는 무제한 `bytes.Buffer`가 대용량 응답에서 OOM을 일으키지 않도록 반드시 **`MaxCaptureBytes`** 상한을 두고 초과 바이트는 소켓으로만 통과시켜야 합니다.

두 번째 불변식은 **헤더 커밋 경계(Header Commit Boundary)의 비가역성**입니다. HTTP 스트림에서 상태 줄과 헤더는 본문보다 먼저 직렬화됩니다. `w.WriteHeader(code)` 또는 `WriteHeader` 없는 첫 `w.Write(p)`(암묵적 `200 OK`)를 호출하는 순간 헤더가 소켓으로 커밋되므로, 그 이후에 `w.Header().Set(...)`을 수정하거나 패닉 복구 미들웨어가 `500` 상태 코드를 덮어쓰려 해도 `http: superfluous response.WriteHeader call` 경고와 함께 무시됩니다. 따라서 `statusRecorder`는 `wroteHeader bool` 가드로 중복 커밋을 막고, 에러 가능성이 있는 검증은 첫 바이트를 쓰기 전에 끝내야 합니다.

세 번째 불변식은 **패닉 복구 미들웨어의 `http.ErrAbortHandler` 재패닉 규율**입니다. 스트리밍 핸들러나 `httputil.ReverseProxy`는 이미 헤더·본문 일부를 전송한 뒤 복구할 수 없는 중단이 필요할 때(예: 업스트림 절단) 클라이언트에게 불완전한 응답이 정상 `EOF`로 오인되지 않도록 `panic(http.ErrAbortHandler)`를 던집니다. `http.Server` 최상위 `conn.serve` 복구 루프는 이 센티널을 받으면 스택 트레이스 로그 없이 TCP 소켓을 즉시 끊습니다. 만약 `WithRecover` 미들웨어가 `rec == http.ErrAbortHandler`를 걸러내지 않고 삼킨 뒤 500 JSON을 쓰면 깨진 스트림 꼬리에 JSON 조각이 붙어 프로토콜이 오염되므로, 반드시 **`if rec == http.ErrAbortHandler { panic(rec) }`**로 재패닉해야 합니다.

```go
package main

import (
	"bytes"
	"net/http"
	"net/http/httptest"
	"testing"
)

type statusRecorder struct {
	http.ResponseWriter
	status      int
	wroteHeader bool
	capture     bytes.Buffer
	maxCapture  int
}

func (r *statusRecorder) WriteHeader(code int) {
	if r.wroteHeader {
		return // 첫 커밋 이후 중복 WriteHeader 무시
	}
	r.status, r.wroteHeader = code, true
	r.ResponseWriter.WriteHeader(code)
}

func (r *statusRecorder) Write(p []byte) (int, error) {
	if !r.wroteHeader {
		r.WriteHeader(http.StatusOK)
	}
	if remain := r.maxCapture - r.capture.Len(); remain > 0 {
		r.capture.Write(p[:min(len(p), remain)])
	}
	return r.ResponseWriter.Write(p)
}

// Unwrap으로 ResponseController가 원본 Flusher/Hijacker를 탐색 가능하게 유지
func (r *statusRecorder) Unwrap() http.ResponseWriter { return r.ResponseWriter }

func withRecover(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		defer func() {
			if rec := recover(); rec != nil {
				if rec == http.ErrAbortHandler {
					panic(rec) // 깨진 스트림 500 오염 방지 위해 재패닉 필수
				}
				http.Error(w, "internal error", http.StatusInternalServerError)
			}
		}()
		next.ServeHTTP(w, r)
	})
}

func TestMiddlewareInvariants(t *testing.T) {
	rec := &statusRecorder{ResponseWriter: httptest.NewRecorder(), maxCapture: 8}
	withRecover(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		_, _ = w.Write([]byte("chunk-12345"))
		if err := http.NewResponseController(w).Flush(); err != nil {
			t.Fatalf("flush failed: %v", err)
		}
	})).ServeHTTP(rec, httptest.NewRequest("GET", "/sse", nil))
	if rec.status != http.StatusOK || rec.capture.String() != "chunk-12" {
		t.Fatalf("status=%d capture=%q", rec.status, rec.capture.String())
	}
}
```

---

<a id="database-sql-rows-close-err-and-tx"></a>
### `8.1` `database/sql` 수명 주기: `rows.Close` · `rows.Err` 누락 장애, `defer tx.Rollback()`, `DBTx` 인터페이스

> **선행 기저:** [`02-storage-and-data-pipelines.md`](../cs/systems/02-storage-and-data-pipelines.md#mvcc-undo-vs-append-vacuum)(`2.4~3.6절`)의 MVCC 격리 수준과 행 잠금 데드락 원리는 생략하고, Go `database/sql` 추상화 계층에서 커넥션과 트랜잭션 수명을 지키는 규칙에 집중합니다.

HTTP 요청이 미들웨어를 통과해 저장소 계층으로 내려오면, 이제 요청 컨텍스트 수명과 DB 커넥션·트랜잭션 수명을 맞춰야 합니다. `sql.Open`이 반환하는 `*sql.DB`는 단일 TCP 연결이 아니라 고루틴 안전 **커넥션 풀 핸들**입니다. 내부 `freeConn` 슬라이스, `connRequests` 대기 큐, `numOpen` 카운터가 뮤텍스로 보호되며, 각 쿼리마다 풀에서 물리 `driverConn`을 대여했다가 반납합니다.

이 수명 주기에서 첫 번째 누수 지점은 `db.QueryContext`가 돌려주는 `*sql.Rows`입니다. `*sql.Rows`는 결과 스트림을 읽는 동안 빌려온 **`driverConn`을 닫힐 때까지 독점**합니다. `rows.Next()`가 마지막 행까지 읽어 `false`를 반환하면 내부에서 자동으로 `Close()`를 호출하지만, `rows.Scan` 에러나 조건 분기로 루프 중간에 `return`·`break`하면 `driverConn`이 닫히지 않은 채 묶입니다. 에러 경로 한 군데만 빠져도 활성 커넥션이 점점 잠겨 `MaxOpenConns`에 도달하고 서비스 전체가 풀 대기 타임아웃으로 마비됩니다. 따라서 에러 체크 직후 **`defer rows.Close()`**를 걸어야 조기 반환·패닉 시에도 연결이 풀로 돌아갑니다.

두 번째 함정은 루프 종료 후 **`rows.Err()` 검사 누락**입니다. `rows.Next()`는 더 읽을 행이 없을 때뿐 아니라 루프 도중 네트워크 단절이나 `ctx` 타임아웃으로 스트림이 끊겼을 때도 `false`만 반환합니다. 루프 직후 `if err := rows.Err(); err != nil`을 확인하지 않으면, 100건 중 앞 15건만 읽힌 불완전한 슬라이스를 정상 결과로 응답하는 데이터 정합성 버그가 생깁니다.

트랜잭션에서는 `db.BeginTx(ctx, opts)` 직후 **`defer func() { _ = tx.Rollback() }()`** 관용구가 안전장치 역할을 합니다. 중간 에러나 패닉으로 조기 이탈하면 즉시 롤백하고 연결을 반납하며, 정상 경로에서 `tx.Commit()`이 먼저 성공하면 뒤이어 실행되는 `tx.Rollback()`은 이미 끝난 트랜잭션임을 감지해 `sql.ErrTxDone`을 반환하는 안전한 No-op으로 동작합니다. 특히 요청 `ctx`가 중간에 취소(`context.Canceled`)되어도 `database/sql`은 내부 `tx`의 독립 롤백 경로를 통해 DB에 고아 트랜잭션과 행 잠금이 남지 않도록 보장합니다.

함께 챙길 실무 패턴은 두 가지입니다. DB `NULL` 값을 일반 타입으로 `Scan`하면 에러가 나므로 Go 1.22+ 제네릭 **`sql.Null[T]`**(`Valid`, `V`)나 포인터를 써야 합니다. 또한 리포지토리 메서드가 `*sql.DB`를 직접 받으면 여러 메서드를 하나의 트랜잭션으로 묶을 수 없으므로, `ExecContext`, `QueryContext`, `QueryRowContext` 3개만 추상화한 **`DBTx` 인터페이스**를 정의해 `*sql.DB`와 `*sql.Tx` 양쪽을 그대로 주입할 수 있게 설계합니다.

```go
package main

import (
	"context"
	"database/sql"
)

// DBTx는 *sql.DB와 *sql.Tx가 공통으로 구현하는 최소 저장소 계약
type DBTx interface {
	ExecContext(ctx context.Context, query string, args ...any) (sql.Result, error)
	QueryContext(ctx context.Context, query string, args ...any) (*sql.Rows, error)
	QueryRowContext(ctx context.Context, query string, args ...any) *sql.Row
}

var (
	_ DBTx = (*sql.DB)(nil)
	_ DBTx = (*sql.Tx)(nil)
)

func listNicknames(ctx context.Context, q DBTx) ([]string, error) {
	rows, err := q.QueryContext(ctx, "SELECT nickname FROM users WHERE active = $1", true)
	if err != nil {
		return nil, err
	}
	defer rows.Close() // 조기 return 시에도 driverConn 풀 반환 보장

	var out []string
	for rows.Next() {
		var nick sql.Null[string] // Go 1.22+ NULL 안전 스캔
		if err := rows.Scan(&nick); err != nil {
			return nil, err
		}
		if nick.Valid {
			out = append(out, nick.V)
		}
	}
	if err := rows.Err(); err != nil { // 스트림 중단·ctx 취소 에러 누락 방지
		return nil, err
	}
	return out, nil
}

func debitInTx(ctx context.Context, db *sql.DB, id int64, amt int64) error {
	tx, err := db.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer func() { _ = tx.Rollback() }() // Commit 완료 시 sql.ErrTxDone 무해 반환

	if _, err := tx.ExecContext(ctx, "UPDATE accounts SET balance = balance - $1 WHERE id = $2", amt, id); err != nil {
		return err
	}
	return tx.Commit()
}

func main() {}
```

---

<a id="sql-db-vs-pgxpool-sizing-and-io-isolation"></a>
### `8.4` `sql.DB` vs `pgxpool` 커넥션 풀 4대 파라미터 조율과 트랜잭션 밖 외부 I/O 격리

> **선행 기저:** [web/nodejs-nestjs.md](../web/nodejs-nestjs.md) Ch 6.2의 풀 사이징 산식과 Ch 7.2의 트랜잭션 내부 외부 HTTP 배제 원칙을 Go `sql.DB` 및 `pgxpool` 드라이버 설정으로 구체화합니다.

개별 쿼리·트랜잭션의 누수를 막았다면, 이제 서버 인스턴스 전체가 공유하는 커넥션 풀의 4대 파라미터를 조율하고 트랜잭션 밖으로 느린 외부 I/O를 격리할 차례입니다.

표준 `sql.DB`의 기본값은 프로덕션 장애의 온상입니다. **`SetMaxOpenConns`** 기본값은 `0`(무제한)이라 슬로우 쿼리 1건이 락을 물고 밀리면 모든 요청이 새 DB 연결을 끝없이 열어 DB 서버를 뻗게 만듭니다. 반드시 `(앱 인스턴스 수 * MaxOpenConns) < DB max_connections`가 되도록 제한해야 합니다. 반면 **`SetMaxIdleConns`** 기본값은 `2`개뿐입니다. `MaxOpenConns`를 50으로 늘리고 `MaxIdleConns`를 2로 두면 피크마다 최대 48개의 TCP+TLS 연결을 맺고 끊는 Churn이 발생하므로, 변동이 큰 서버는 `MaxIdleConns`를 `MaxOpenConns`의 50~100%로 맞추는 편이 유리합니다.

여기에 **`SetConnMaxLifetime`**(예: 30분, 지터 권장)으로 Read Replica DNS 교체나 방화벽 강제 절단보다 먼저 오래된 연결을 순환시키고, **`SetConnMaxIdleTime`**(예: 5분)으로 스파이크 뒤 남는 유휴 연결만 회수합니다. 풀 크기가 너무 작으면 대기열이 쌓이고 너무 크면 DB 컨텍스트 스위칭이 늘어나므로, `db.Stats()`의 **`WaitCount`**와 **`WaitDuration`** 지표를 관측하며 튜닝해야 합니다.

PostgreSQL 서비스에서는 `database/sql` 대신 **`jackc/pgx/v5`(`pgxpool`)**을 자주 선택합니다. `database/sql`은 범용 드라이버 호환을 위해 `driver.Value` 인터페이스 박싱 할당과 텍스트 변환을 거치지만, `pgxpool`은 PostgreSQL 바이너리 프로토콜을 직접 다뤄 할당 오버헤드가 적고 `pgx.Batch`, `MaxConnLifetimeJitter`, `*pgconn.PgError` 코드(예: `23505`) 추출이 자연스럽습니다. 단, 앞단에 **PgBouncer(Transaction Pooling)**가 있다면 주의가 필요합니다. `pgx/v5` 기본 모드(`QueryExecModeCacheStatement`)는 연결 단위로 암묵적 Prepared Statement를 캐싱하는데, PgBouncer가 트랜잭션마다 다른 백엔드 세션을 배정하면 `prepared statement "..." does not exist` 에러가 터집니다. 이 경우 `DefaultQueryExecMode`를 **`pgx.QueryExecModeSimpleProtocol`**(또는 `pgx.QueryExecModeExec`)로 바꿔야 합니다.

커넥션 풀 고갈을 막는 가장 중요한 구조 원칙은 **트랜잭션(`pgx.Tx`) 내부에서 외부 HTTP 호출을 배제**하는 것입니다. `FOR UPDATE` 잠금을 잡은 채 외부 PG 결제 API를 호출하면 응답이 3초 지연되는 동안 DB 연결과 행 잠금이 그대로 묶여 `MaxConns=25`인 풀이 동시 25건만으로 전면 마비됩니다. 따라서 ① 짧은 1차 트랜잭션으로 재고 차감·`PENDING` 주문을 커밋해 락과 풀을 반납하고(`defer tx.Rollback(ctx)` — 커밋 후에는 `pgx.ErrTxClosed` 무해 No-op), ② **무트랜잭션 상태에서** 외부 HTTP를 호출한 뒤, ③ 성공 확정 또는 재고 복원·`FAILED` 보상 트랜잭션을 별도로 커밋해야 합니다.

```go
package main

import (
	"context"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

func newPgxPool(ctx context.Context, dsn string) (*pgxpool.Pool, error) {
	cfg, err := pgxpool.ParseConfig(dsn)
	if err != nil {
		return nil, err
	}
	cfg.MaxConns, cfg.MinConns = 25, 5
	cfg.MaxConnLifetime = 30 * time.Minute
	cfg.MaxConnLifetimeJitter = 3 * time.Minute // 동시 만료 재연결 스파이크 완화
	cfg.MaxConnIdleTime = 5 * time.Minute
	// PgBouncer Transaction Pooling 앞단에서는 암묵적 Prepared Statement 캐시 충돌 방지
	cfg.ConnConfig.DefaultQueryExecMode = pgx.QueryExecModeSimpleProtocol
	return pgxpool.NewWithConfig(ctx, cfg)
}

func execShortTx(ctx context.Context, pool *pgxpool.Pool, sqlStr string, args ...any) error {
	tx, err := pool.BeginTx(ctx, pgx.TxOptions{IsoLevel: pgx.ReadCommitted})
	if err != nil {
		return err
	}
	defer func() { _ = tx.Rollback(ctx) }() // Commit 이후에는 pgx.ErrTxClosed No-op
	if _, err := tx.Exec(ctx, sqlStr, args...); err != nil {
		return err
	}
	return tx.Commit(ctx)
}

func placeOrder(ctx context.Context, pool *pgxpool.Pool, orderID string, callPG func(context.Context) error) error {
	// 1. 짧은 선점 Tx 커밋 후 즉시 락·커넥션 반납
	if err := execShortTx(ctx, pool, "INSERT INTO orders (id, status) VALUES ($1, 'PENDING')", orderID); err != nil {
		return err
	}
	// 2. 무트랜잭션 외부 HTTP 호출 (느린 PG 응답이 DB 풀·행 잠금을 점유하지 않음)
	if pgErr := callPG(ctx); pgErr != nil {
		if compErr := execShortTx(ctx, pool, "UPDATE orders SET status = 'FAILED' WHERE id = $1", orderID); compErr != nil {
			return fmt.Errorf("pg=%w comp=%v", pgErr, compErr)
		}
		return pgErr
	}
	// 3. 확정 Tx
	return execShortTx(ctx, pool, "UPDATE orders SET status = 'PAID' WHERE id = $1", orderID)
}

func main() {}
```

---

<a id="grpc-go-subchannels-keepalive-and-hedging"></a>
### `8.8` [심화] `grpc-go` 프로덕션 운영: HTTP/2 서브채널 로드밸런싱(`round_robin`), Keepalive `ENHANCE_YOUR_CALM`, Retry vs Hedging

> **선행 기저:** [`03-network-and-caching.md`](../cs/systems/03-network-and-caching.md#hol-blocking-http1-to-http2)(`0.9~2.6절`)의 HTTP/2 단일 연결 멀티플렉싱과 L4 vs L7 로드밸런싱 차이를 전제로 `grpc-go` 클라이언트의 프로덕션 장애를 다룹니다.

HTTP/1.1과 DB 풀을 넘어 마이크로서비스 내부 통신에 `grpc-go`를 도입하면, HTTP/2 장기 단일 TCP 연결 특성 때문에 REST 환경과 다른 연결 고착 및 Keepalive 강제 절단 장애가 나타납니다.

첫 번째 장애는 **Kubernetes L4 `Service` 뒤의 트래픽 쏠림**입니다. HTTP/2는 하나의 TCP 연결에서 수천 개 스트림을 다중화하므로, 클라이언트가 기존 파드 2개와 TCP 연결을 맺은 뒤 서버 파드를 6개로 스케일 아웃해도 기존 연결이 유지되는 한 신규 파드 4개로는 트래픽이 전혀 분산되지 않습니다. 해법은 클라이언트 L7 Subchannel 로드밸런싱입니다. K8s **Headless Service(`clusterIP: None`)**와 **`dns:///svc.ns.svc.cluster.local:9090`** 스킴으로 `grpc-go` DNS 리졸버가 모든 파드 IP를 받아 Subchannel을 열고, ServiceConfig에 **`round_robin`**을 지정하며, 서버 `keepalive.ServerParameters`에 **`MaxConnectionAge`**(예: `5m`)를 두어 주기적으로 `GOAWAY`로 연결을 재분산하게 만듭니다(대규모 환경에서는 Envoy/xDS 프록시와 비교해 DNS 폴링 비용을 검토합니다).

두 번째 장애는 **`GOAWAY(ENHANCE_YOUR_CALM)` 연결 강제 종료**입니다. NAT/방화벽 유휴 끊김을 피하려 클라이언트 `keepalive.ClientParameters.Time`을 `10s`처럼 짧게 잡으면 문제가 생깁니다. `grpc-go` 서버 `EnforcementPolicy`의 기본 **`MinTime`은 5분**, `PermitWithoutStream`은 `false`이므로, 이보다 짧은 주기로 PING을 보내거나 유휴 상태에 PING을 쏘면 서버가 Ping Flood로 간주해 `ENHANCE_YOUR_CALM` 코드와 함께 연결을 끊습니다. 반드시 서버 `MinTime`과 클라이언트 `Time`, `PermitWithoutStream`을 양쪽에서 합의해야 합니다.

세 번째 핵심은 **Retry vs Hedging 및 `retryThrottling`**입니다. **Retry**는 `UNAVAILABLE` 등 실패 응답을 받은 뒤 지수 백오프를 거쳐 재시도하고, **Hedging**은 `hedgingDelay`(예: `50ms`) 안에 응답이 없으면 실패를 기다리지 않고 병렬 복제 요청을 추가 발송해 먼저 온 응답을 취합니다. 둘 다 중복 실행 가능성이 있으므로 **반드시 멱등성이 보장된 읽기 또는 Idempotency Key가 강제된 RPC에만** 켜야 하며, 장애 서버에 재시도 폭주가 몰리지 않도록 실패율 임계치 초과 시 재시도를 멈추는 **`retryThrottling`** 토큰 버킷을 함께 구성해야 합니다.

```go
package main

import (
	"testing"
	"time"

	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"
	"google.golang.org/grpc/keepalive"
)

const prodServiceConfig = `{
  "loadBalancingConfig": [{"round_robin": {}}],
  "retryThrottling": {"maxTokens": 10, "tokenRatio": 0.1},
  "methodConfig": [
    {
      "name": [{"service": "payment.v1.LedgerService", "method": "GetBalance"}],
      "retryPolicy": {"maxAttempts": 3, "initialBackoff": "0.1s", "maxBackoff": "1s", "backoffMultiplier": 2.0, "retryableStatusCodes": ["UNAVAILABLE"]}
    },
    {
      "name": [{"service": "payment.v1.LedgerService", "method": "GetQuote"}],
      "hedgingPolicy": {"maxAttempts": 2, "hedgingDelay": "0.05s", "nonFatalStatusCodes": ["UNAVAILABLE"]}
    }
  ]
}`

func newProdGRPCServer() *grpc.Server {
	return grpc.NewServer(
		grpc.KeepaliveParams(keepalive.ServerParameters{
			MaxConnectionAge: 5 * time.Minute, MaxConnectionAgeGrace: 30 * time.Second,
		}),
		grpc.KeepaliveEnforcementPolicy(keepalive.EnforcementPolicy{
			MinTime: 5 * time.Minute, PermitWithoutStream: false,
		}),
	)
}

func newProdGRPCClient(target string) (*grpc.ClientConn, error) {
	return grpc.NewClient(target,
		grpc.WithTransportCredentials(insecure.NewCredentials()),
		grpc.WithDefaultServiceConfig(prodServiceConfig),
		grpc.WithKeepaliveParams(keepalive.ClientParameters{
			Time: 5 * time.Minute, Timeout: 20 * time.Second, PermitWithoutStream: false,
		}),
	)
}

func TestGRPCConfigValidation(t *testing.T) {
	srv := newProdGRPCServer()
	defer srv.Stop()
	conn, err := newProdGRPCClient("dns:///127.0.0.1:9090")
	if err != nil {
		t.Fatalf("NewClient failed: %v", err)
	}
	defer conn.Close()
}
```

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`http.Server` · `MaxBytesReader`** | 연결당 1고루틴(`conn.serve`), `ReadHeaderTimeout`은 헤더만 제한, `MaxBytesReader`는 초과 시 소켓 종료 플래그 설정 | 기본 타임아웃 `0` 서버의 Slowloris FD 고갈, 무제한 바디 디코딩 시 OOM 및 잔여 드레인 폭주 | `ReadHeaderTimeout` + `IdleTimeout` + 여유 있는 `WriteTimeout`, `MaxBytesReader` + `*http.MaxBytesError` (`413`) |
| **미들웨어 `Unwrap()` · 커밋 경계** | `ResponseController`가 `Unwrap()` 체인을 타고 원본 `Flusher`/`Hijacker` 탐색, 첫 `WriteHeader`/`Write` 시 헤더 커밋 | `statusRecorder`가 `Flusher` 가려 SSE 실패, 커밋 후 `500` 쓰기로 JSON 오염, `ErrAbortHandler` 삼킴으로 스트림 오염 | `Unwrap() http.ResponseWriter` 구현, `wroteHeader` 가드 및 `MaxCaptureBytes` 상한, `ErrAbortHandler` 필수 재패닉 |
| **`database/sql` 수명 주기** | `*sql.Rows`는 `Close` 전까지 `driverConn` 독점, `rows.Next()`는 네트워크/취소 에러 시에도 `false` 반환 | 조기 반환 시 `rows.Close()` 누락으로 풀 고갈 마비, `rows.Err()` 누락으로 부분 결과 정상 반환 | `defer rows.Close()`, 루프 직후 `rows.Err()` 검사, `defer func(){ _ = tx.Rollback() }()`, `DBTx` 인터페이스 + `sql.Null[T]` |
| **`sql.DB` vs `pgxpool` 풀 · I/O 격리** | `sql.DB` 기본 `MaxOpenConns=0`/`MaxIdleConns=2`, `pgxpool`은 바이너리 프로토콜·지터 제공 | 무제한 오픈 연결로 DB CPU 100% 뻗음, PgBouncer에서 `stmtcache` 에러, `tx` 내 외부 HTTP로 락·풀 동시 고갈 | 4대 파라미터 + `WaitCount` 관측, PgBouncer 시 `QueryExecModeSimpleProtocol`, `선점 커밋 → 무트랜잭션 HTTP → 확정/보상` 분리 |
| **`grpc-go` L7 분산 · Keepalive** | HTTP/2 단일 연결 멀티플렉싱, `dns:///` + `round_robin`으로 서브채널 분산, `MaxConnectionAge`로 재분산 | L4 `Service` 스케일 아웃 후 신규 파드 쏠림 0%, 짧은 PING 주기로 `GOAWAY(ENHANCE_YOUR_CALM)` 절단 | Headless Service + `round_robin`, 서버 `MinTime` <= 클라 `Time` 합의, 멱등 RPC 한정 Retry/Hedging + `retryThrottling` |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `http.Server`에서 Slowloris 방어를 위해 `ReadHeaderTimeout` 대신 `ReadTimeout`을 5초로 걸면 어떤 문제가 생기나요?**
>   **A.** `ReadTimeout`은 헤더뿐 아니라 요청 본문(`r.Body`) 전체 읽기 시간까지 포함하므로, 느린 네트워크에서 정상 대용량 파일을 업로드하는 요청까지 중간에 강제 절단하게 됩니다.
> * **Q. 미들웨어의 `recover()`가 `http.ErrAbortHandler`까지 잡아서 500 JSON을 쓰면 왜 위험한가요?**
>   **A.** `http.ErrAbortHandler`는 스트리밍이나 프록시 핸들러가 이미 일부 응답을 보낸 뒤 치명적 중단을 알리려 던지는 센티널 패닉이므로, 이를 삼키고 500 JSON을 덧붙이면 깨진 스트림 뒤에 에러 JSON이 섞여 클라이언트가 손상된 응답을 정상 종료로 오인할 수 있습니다.
> * **Q. `database/sql`에서 `tx.Commit()` 직전에 `defer func() { _ = tx.Rollback() }()`를 두면 커밋한 트랜잭션이 취소되지 않나요?**
>   **A.** 아니요, `tx.Commit()`이 먼저 성공하면 이후 실행되는 `tx.Rollback()`은 `sql.ErrTxDone`을 반환하는 안전한 No-op으로 동작하며, 에러나 패닉으로 조기 이탈할 때만 롤백과 커넥션 반환을 수행합니다.
> * **Q. `pgxpool`을 PgBouncer Transaction Pooling 모드 앞에 붙일 때 왜 Prepared Statement 에러가 발생하나요?**
>   **A.** `pgx/v5` 기본 모드가 연결 단위로 암묵적 Prepared Statement를 캐싱하는 반면 PgBouncer는 트랜잭션마다 서로 다른 실제 PostgreSQL 세션을 배정하므로, `DefaultQueryExecMode`를 `QueryExecModeSimpleProtocol`이나 `QueryExecModeExec`로 바꿔야 합니다.
> * **Q. `grpc-go`에서 Kubernetes 파드를 늘렸는데도 트래픽이 기존 파드에만 몰리는 이유와 해법은 무엇인가요?**
>   **A.** HTTP/2는 하나의 장기 TCP 연결 위에서 스트림을 다중화해 L4 로드밸런싱이 연결 유지 중에는 재분배하지 않으므로, Headless Service와 `dns:///` 리졸버, `round_robin` 정책, 그리고 서버 측 `MaxConnectionAge`를 조합해 Subchannel을 주기적으로 재분산해야 합니다.

---

## 구획 7. 무중단 2단계 드레이닝(Graceful Shutdown), 결정론적 동시성 테스트·퍼징, 프로파일링 (`9.0 → 10.0`)

---

<a id="signal-notify-context-and-graceful-drain"></a>
### `9.0` [Bridge 4] 시그널 수신(`signal.NotifyContext`) 함정과 Readiness 선전환 2단계 무중단 종료

> **선행 기저:** [web/nodejs-nestjs.md](../web/nodejs-nestjs.md) Ch 10.1~10.2의 컨테이너 PID 1 시그널 전달과 Kubernetes EndpointSlice 전파 지연 개념을 전제로, Go 서버와 백그라운드 워커의 역순 드레이닝 구현만 다룹니다.

구획 6까지 우리는 `http.Server` 타임아웃, HTTP Keep-Alive 커넥션 풀, `sql.DB` / `pgxpool` 커넥션 생명주기, 그리고 요청 컨텍스트 취소 전파를 결합해 두었습니다. 그러나 평상시 트래픽을 안정적으로 처리하는 Go 백엔드라도, 롤링 배포나 오토스케일링 축소 시점에 `SIGTERM`을 받는 순간 종료 순서가 어긋나면 앞단 로드밸런서에서 `502 Bad Gateway`가 치솟고 진행 중이던 DB 트랜잭션이나 백그라운드 작업이 유실됩니다. 종료 경로는 평시 부하 테스트에서 거의 검증되지 않기 때문에 장애로 이어지기 쉽습니다.

Go 백엔드 무중단 종료에서 가장 흔한 치명적 실수는 두 가지입니다. 첫 번째는 `SIGTERM` 수신 직후 `srv.Shutdown(...)`을 호출해 리스너 소켓을 즉시 닫아 버리는 오류입니다. `http.Server.Shutdown`은 호출 즉시 모든 열린 리스너를 닫고 유휴 커넥션을 정리한 뒤 활성 커넥션이 반환될 때까지 대기합니다. 쿠버네티스 `EndpointSlice`나 L7 프록시의 업스트림 헬스체크 목록이 갱신되기까지는 수백 밀리초에서 수 초의 전파 지연이 존재하므로, 리스너를 먼저 닫으면 전파 지연 사이에 들어온 잔여(straggler) 요청이 `connection refused`를 만나 프록시 `502 Bad Gateway`를 유발합니다.

두 번째는 **`signal.NotifyContext` 취소 컨텍스트 함정**입니다. `sigCtx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, os.Interrupt)`로 종료 시그널을 기다리다가 `<-sigCtx.Done()` 분기에 진입한 시점에는, `sigCtx` 자체가 이미 `Canceled` 상태입니다. 이 `sigCtx`를 그대로 `srv.Shutdown(sigCtx)`에 전달하면 `Shutdown` 내부 루프가 `ctx.Err()`가 이미 `context.Canceled`임을 확인하고 활성 요청 완료를 `0ms`도 기다리지 않은 채 즉시 반환합니다. 그 결과 `main` 함수가 종료되면서 처리 중이던 인플라이트(In-flight) HTTP 요청과 DB 커밋이 커널에 의해 강제 절단됩니다.

이를 막으려면 **Readiness 선전환 + 역순 의존성 해제의 4단계 드레이닝 상태 머신**을 구축해야 합니다.

1. **Readiness(`503`) 선전환 및 Liveness(`200`) 유지:** `atomic.Bool` 드레이닝 플래그를 `true`로 전환해 `/readyz`만 `503 Service Unavailable`을 반환하게 만듭니다. 프로세스 생존 여부를 검사하는 `/healthz`(Liveness)는 반드시 `200 OK`로 유지해야 오케스트레이터가 드레이닝 중인 파드를 `SIGKILL`로 재시작하는 참사를 막습니다.
2. **`DrainDelay` 동안 리스너 유지:** Readiness를 `503`으로 내린 직후에도 인바운드 리스너는 닫지 않고 설정된 `DrainDelay` 동안 유지해, 프록시 라우팅 전파 지연 중에 인입되는 잔여 요청을 정상 수락·처리합니다.
3. **새 루트 컨텍스트 기반 `srv.Shutdown` 실행:** `DrainDelay`가 지나면 `sigCtx`가 아니라 `context.WithTimeout(context.Background(), shutdownTimeout)`으로 생성한 **독립 타임아웃 컨텍스트**를 `srv.Shutdown(shutdownCtx)`에 넘깁니다. `ListenAndServe()` 또는 `Serve()`는 정상 `Shutdown` 완료 시에도 `nil`이 아닌 `http.ErrServerClosed`를 반환하므로 `!errors.Is(err, http.ErrServerClosed)`로 실제 장애와 정상 종료를 구분해야 합니다. 참고로 `Shutdown`은 타임아웃이 만료되어도 실행 중인 핸들러의 `r.Context()`를 자동 취소하지 않으므로, 장기 요청까지 중단하려면 `http.Server.BaseContext`에 루트 취소 컨텍스트를 연결해야 합니다.
4. **백그라운드 워커 대기 후 하위 자원 역순 종료:** `srv.Shutdown`으로 인바운드 요청이 모두 끝난 뒤 비동기 릴레이·컨슈머 고루틴의 `sync.WaitGroup.Wait()`를 마치고, 마지막에 `db.Close()`(DB 풀)와 텔레메트리 익스포터를 닫습니다. HTTP 핸들러나 워커가 끝나기 전에 DB 풀을 먼저 닫으면 구획 6의 인플라이트 요청이 커밋·롤백 중 실패해 정합성이 깨집니다. 단, `DrainDelay`와 `ShutdownTimeout` 합계는 `terminationGracePeriodSeconds`보다 작아야 `SIGKILL` 전에 안전히 종료됩니다.

```go
package main

import (
	"context"
	"errors"
	"net"
	"net/http"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

type AppServer struct {
	draining atomic.Bool
	srv      *http.Server
	wg       sync.WaitGroup
	dbClosed atomic.Bool
}

func NewAppServer(workGate <-chan struct{}) *AppServer {
	app := &AppServer{}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusOK) // 라이브니스는 드레이닝 중에도 200 유지
	})
	mux.HandleFunc("GET /readyz", func(w http.ResponseWriter, _ *http.Request) {
		if app.draining.Load() {
			w.WriteHeader(http.StatusServiceUnavailable) // 레디니스만 503 선전환
			return
		}
		w.WriteHeader(http.StatusOK)
	})
	mux.HandleFunc("GET /work", func(w http.ResponseWriter, _ *http.Request) {
		<-workGate
		w.WriteHeader(http.StatusOK)
	})
	app.srv = &http.Server{Handler: mux, ReadHeaderTimeout: 2 * time.Second}
	return app
}

// GracefulShutdown은 이미 취소된 sigCtx가 아니라 새 루트 컨텍스트로 4단계 역순 종료를 수행합니다.
func (a *AppServer) GracefulShutdown(drainDelay, shutdownTimeout time.Duration) error {
	a.draining.Store(true) // 1단계: /readyz 503 전환 (리스너는 아직 유지)
	timer := time.NewTimer(drainDelay)
	<-timer.C // 2단계: EndpointSlice 전파 지연 흡수

	shutdownCtx, cancel := context.WithTimeout(context.Background(), shutdownTimeout)
	defer cancel()
	err := a.srv.Shutdown(shutdownCtx) // 3단계: 인플라이트 HTTP 요청 완료 대기
	a.wg.Wait()                        // 4단계: 백그라운드 워커 종료 대기
	a.dbClosed.Store(true)             // 마지막에 DB 풀 등 하위 자원 해제
	return err
}

func TestTwoPhaseDrainAndReverseOrder(t *testing.T) {
	gate := make(chan struct{})
	app := NewAppServer(gate)
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	serveErr := make(chan error, 1)
	go func() { serveErr <- app.srv.Serve(ln) }()

	// 워커와 인플라이트 요청이 살아 있는 상태에서 2단계 드레이닝 개시
	app.wg.Go(func() { <-gate })
	reqDone := make(chan int, 1)
	go func() {
		resp, err := http.Get("http://" + ln.Addr().String() + "/work")
		if err != nil {
			reqDone <- 0
			return
		}
		resp.Body.Close()
		reqDone <- resp.StatusCode
	}()
	time.Sleep(10 * time.Millisecond)

	shutErr := make(chan error, 1)
	go func() { shutErr <- app.GracefulShutdown(20*time.Millisecond, 200*time.Millisecond) }()
	time.Sleep(5 * time.Millisecond) // DrainDelay 구간 중 /readyz=503, /healthz=200 확인

	rReady, err := http.Get("http://" + ln.Addr().String() + "/readyz")
	if err != nil || rReady.StatusCode != http.StatusServiceUnavailable {
		t.Fatalf("expected /readyz 503 during drain, got err=%v", err)
	}
	rReady.Body.Close()

	close(gate)
	if <-reqDone != http.StatusOK || <-shutErr != nil || !errors.Is(<-serveErr, http.ErrServerClosed) || !app.dbClosed.Load() {
		t.Fatal("reverse-order graceful shutdown failed")
	}
}
```

---

<a id="testing-parallel-cleanup-and-httptest"></a>
### `9.3` 서브테스트(`t.Run`)와 `t.Parallel()` 일시 정지 경계, `t.Cleanup`, `httptest` 헤더 커밋 검증

9.0절의 드레이닝 엔드포인트와 상태 전이 로직은 자동화 테스트로 회귀 검증해야 합니다. 이때 CI 속도를 높이려 테이블 주도 테스트(`t.Run`)에 `t.Parallel()`을 붙이면, Go 테스트 러너의 내부 스케줄링 순서와 HTTP 테스트 대역의 차이 때문에 플레이키(Flaky) 실패와 거짓 통과(False Positive)가 발생하기 쉽습니다.

Go `testing` 패키지의 `t.Run` + `t.Parallel()`은 단순한 고루틴 스폰이 아닙니다. 부모 테스트 함수 안에서 `t.Run(name, fn)`이 호출되고 서브테스트가 `t.Parallel()`을 만나는 순간, 해당 서브테스트 고루틴은 내부 배리어 채널에서 **즉시 일시 정지(Pause)** 됩니다. 그리고 부모 테스트 함수의 본문이 완전히 반환된 뒤에야 일시 정지된 모든 병렬 서브테스트가 `-parallel`(기본값 `GOMAXPROCS`) 한도 내에서 동시에 재개됩니다.

이 일시 정지 경계 때문에 부모 스코프에 `defer srv.Close()`나 `defer db.Close()`를 거는 전형적인 실수가 벌어집니다. 부모 함수가 반환되는 순간 Go 런타임의 `defer`가 실행되어 서버나 DB 풀이 먼저 닫히고, 그 직후에야 병렬 서브테스트들이 재개되어 `connection refused`로 실패하기 때문입니다. 이를 해결하는 도구가 **`t.Cleanup(func())`** 입니다. `t.Cleanup`에 등록된 함수는 부모 함수 반환 시점이 아니라 **해당 테스트와 그 하위 병렬 서브테스트가 전부 종료된 뒤** 마지막 등록 순서부터 역순(LIFO)으로 실행됩니다.

병렬 테스트에서 `t.Setenv` 같은 프로세스 전역 상태 변경도 경계해야 합니다. `t.Setenv(key, value)`는 `os.Setenv`로 프로세스 전체 환경변수를 바꾼 뒤 `t.Cleanup`으로 복원합니다. 다른 병렬 테스트가 오염되는 것을 막기 위해, Go 런타임은 `t.Parallel()`이 호출된 테스트나 병렬 부모를 둔 서브테스트에서 `t.Setenv`를 실행하면 즉시 런타임 패닉을 발생시킵니다. 따라서 환경변수·패키지 전역 변수를 변경하는 테스트는 직렬로 분리하고, 부작용 없는 순수 핸들러나 요청별 독립 `httptest.NewServer`를 쓰는 테스트만 병렬화하는 것이 안전합니다.

또한 HTTP 핸들러 검증 시 `httptest.NewRecorder()`와 `httptest.NewServer`의 차이를 구분해야 합니다. `ResponseRecorder`는 실제 TCP 직렬화를 거치지 않는 인메모리 구조체(`HeaderMap`)이므로 빠르지만, 구획 6(`7.8`)에서 다룬 실제 와이어 계약을 놓칩니다. 실제 `http.ResponseWriter`는 `w.WriteHeader(status)` 또는 첫 `w.Write()` 시점에 상태 줄과 헤더를 커밋하므로, 그 이후 `w.Header().Set(...)` 호출은 클라이언트에 전송되지 않습니다. 반면 `ResponseRecorder`는 `WriteHeader` 이후에도 `w.Header()` 맵 자체를 변경하므로(Go는 `rec.Result()` 시점에 스냅샷을 떠서 완화하지만 청크 전송·Keep-Alive 바디 드레인 경계는 여전히 재현하지 못함), 와이어 계약을 검증하려면 반드시 `httptest.NewServer`와 `t.Cleanup(srv.Close)`를 결합해 실제 루프백 HTTP 통신을 수행해야 합니다.

```go
package main

import (
	"io"
	"net/http"
	"net/http/httptest"
	"testing"
)

func commitHeaderHandler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("X-Before-Commit", "visible")
	w.WriteHeader(http.StatusAccepted) // 이 시점에 HTTP 응답 헤더가 와이어로 커밋됨
	w.Header().Set("X-After-Commit", "dropped")
	_, _ = w.Write([]byte("accepted:" + r.URL.Path))
}

func TestParallelSubtestsAndHeaderCommit(t *testing.T) {
	t.Parallel()
	srv := httptest.NewServer(http.HandlerFunc(commitHeaderHandler))
	// defer srv.Close()를 쓰면 부모 함수 반환 직후(병렬 서브테스트 재개 전) 서버가 닫혀 실패함
	t.Cleanup(srv.Close)

	paths := []string{"/orders", "/payments"}
	for _, p := range paths {
		t.Run(p, func(t *testing.T) {
			t.Parallel() // 여기서 일시 정지 후, 부모 함수 반환 뒤 병렬 재개
			resp, err := srv.Client().Get(srv.URL + p)
			if err != nil {
				t.Fatalf("request failed: %v", err)
			}
			defer resp.Body.Close()
			_, _ = io.Copy(io.Discard, resp.Body)

			if resp.StatusCode != http.StatusAccepted {
				t.Fatalf("got status %d, want 202", resp.StatusCode)
			}
			if resp.Header.Get("X-Before-Commit") != "visible" {
				t.Fatal("missing X-Before-Commit header")
			}
			if got := resp.Header.Get("X-After-Commit"); got != "" {
				t.Fatalf("header mutated after WriteHeader leaked: %q", got)
			}
		})
	}
}

func TestEnvConfigSerialOnly(t *testing.T) {
	// t.Setenv는 프로세스 전역 환경을 바꾸므로 t.Parallel()과 함께 쓰면 런타임 패닉이 발생함
	t.Setenv("APP_MODE", "canary")
	if got := t.Name(); got == "" {
		t.Fatal("unexpected empty test name")
	}
}
```

---

<a id="go125-testing-synctest-virtual-clock"></a>
### `9.6` 비결정적 타이머·고루틴 테스트 격리: Go 1.25+ `testing/synctest` 가상 시계 버블

> **선행 기저:** [languages/js-ts.md](js-ts.md) 구획 4(4.5)에서 Fake Timer로 비동기 마이크로태스크와 타이머를 결정론적으로 전진시켰듯, Go 1.25+ 표준 라이브러리는 고루틴 스케줄러와 결합된 가상 시계 버블을 제공합니다.

9.3절의 `t.Parallel()`과 `t.Cleanup`으로 테스트 간 격리를 확보하더라도, 타임아웃·지수 백오프·하트비트처럼 시간 경과와 다중 고루틴 스케줄링이 얽힌 코드는 여전히 난제로 남습니다. `time.Sleep(50 * time.Millisecond)`로 타이밍을 맞추는 테스트는 CI 러너의 CPU 경합 시 간헐적으로 실패하고, 반대로 `5초` 타임아웃을 실제 벽시계로 기다리면 테스트 스위트가 지나치게 느려집니다.

Go 1.25에서 정식 표준 패키지로 승격된 **`testing/synctest`** 는 런타임 고루틴 스케줄러에 가상 시계를 결합해 이를 해결합니다. `synctest.Test(t, func(t *testing.T) { ... })`를 호출하면 격리된 실행 영역인 **버블(Bubble)** 이 생성되고, 버블 내부의 `time` 패키지는 `2000-01-01 00:00:00 UTC`에서 시작하는 독립 가상 시계를 사용합니다. 버블 안에서 생성된 모든 고루틴·채널·`time.Timer`·`time.Ticker`는 자동으로 그 버블에 귀속됩니다.

핵심 메커니즘은 **`durably blocked(영속적 블록)`** 판정입니다. 버블 내 고루틴이 "같은 버블의 다른 고루틴 동작에 의해서만 깨어날 수 있는 상태"에 들어가면 런타임은 이를 `durably blocked`로 간주합니다. 구체적으로 다음 연산이 해당합니다.

- 같은 버블 내에서 생성된 채널의 블로킹 송신·수신 및 해당 채널들로만 구성된 `select` 문
- `time.Sleep` 대기
- `sync.Cond.Wait` 및 버블 내부에서 `Add`/`Go`가 호출된 `sync.WaitGroup.Wait`

버블 안의 **모든 고루틴**이 `durably blocked` 상태가 되면, 테스트 루트가 `synctest.Wait()`를 호출해 대기 중일 때는 다른 고루틴들이 안정된 대기점에 도달했음을 보장하며 즉시 `Wait()`를 반환합니다. 그렇지 않고 타이머 만료를 기다리는 중이라면 가상 시계가 **다음 타이머 만료 시각으로 `0ms` 만에 즉시 점프**하며, 깨어날 타이머마저 없으면 데드락으로 판정해 패닉을 일으킵니다.

단, 격리 경계를 어기면 가상 시계가 멈추거나 패닉이 발생합니다. `sync.Mutex`/`sync.RWMutex` 잠금, OS 시스템 콜, 그리고 **실제 OS 루프백 네트워크 소켓 I/O는 `durably blocked`로 취급되지 않습니다**. 버블 밖 커널 이벤트로 풀릴 수 있기 때문입니다. 따라서 네트워크 타임아웃·취소 전파를 `synctest.Test` 안에서 검증할 때는 OS 소켓 대신 인메모리 채널 기반의 **`net.Pipe()`** 와 **`t.Context()`** 를 결합해야 합니다. 또한 버블에서 만든 채널·타이머를 버블 밖에서 조작하거나 패키지 전역 `var wg sync.WaitGroup`을 공유하면 버블 귀속 오류가 발생하므로 모든 동기화 원시는 버블 내부에서 생성해야 합니다.

```go
package main

import (
	"context"
	"errors"
	"net"
	"os"
	"testing"
	"testing/synctest"
	"time"
)

// readWithTimeout은 커넥션의 SetReadDeadline과 컨텍스트 취소를 결합해 대기합니다.
func readWithTimeout(ctx context.Context, conn net.Conn, timeout time.Duration) ([]byte, error) {
	done := make(chan struct{})
	defer close(done)
	go func() {
		select {
		case <-ctx.Done():
			_ = conn.SetReadDeadline(time.Unix(1, 0))
		case <-done:
		}
	}()

	_ = conn.SetReadDeadline(time.Now().Add(timeout))
	buf := make([]byte, 64)
	n, err := conn.Read(buf)
	if ctx.Err() != nil {
		return nil, ctx.Err()
	}
	return buf[:n], err
}

func TestReadWithTimeoutInBubble(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		srvConn, cliConn := net.Pipe() // OS 소켓 대신 인메모리 파이프를 써야 durably blocked 판정 가능
		defer srvConn.Close()
		defer cliConn.Close()

		ctx, cancel := context.WithCancel(t.Context())
		defer cancel()

		errCh := make(chan error, 1)
		go func() {
			_, err := readWithTimeout(ctx, cliConn, 5*time.Second)
			errCh <- err
		}()

		// 4.9초 지점: 버블 내 모든 고루틴이 대기 중이면 가상 시계가 0ms 만에 점프
		time.Sleep(4900 * time.Millisecond)
		synctest.Wait()
		select {
		case err := <-errCh:
			t.Fatalf("timed out too early: %v", err)
		default:
		}

		// 남은 100ms 경과 후 정확한 DeadlineExceeded 에러 확인 (실제 벽시계 소요 < 5ms)
		time.Sleep(100 * time.Millisecond)
		if err := <-errCh; !errors.Is(err, os.ErrDeadlineExceeded) {
			t.Fatalf("expected os.ErrDeadlineExceeded, got %v", err)
		}
	})
}
```

---

<a id="native-fuzzing-and-race-invariants"></a>
### `9.8` 네이티브 퍼징(`testing.F`) 시드 코퍼스와 `-race` 결합 불변식 검증

9.6절까지의 테스트는 모두 개발자가 미리 상정한 입력 시나리오를 검증합니다. 그러나 프로덕션 장애를 부르는 바이너리 프레임 파서 버그, 기형적 UTF-8 문자열 오류, 슬라이스 길이 계산의 정수 오버플로, 직렬화 비대칭은 대부분 예상치 못한 경계 입력에서 발생합니다.

Go 1.18부터 표준 `go test`에 통합된 **`testing.F` 네이티브 퍼징(Fuzzing)** 은 커버리지 유도 변이(Coverage-Guided Mutation)로 이 사각지대를 탐색합니다. 엔진은 컴파일 시 기본 블록마다 커버리지 카운터를 심고, `f.Add(...)`로 등록된 시드 코퍼스를 변이(비트 플립, 길이 절단·삽입, 경계 정수 치환 등)시켜 실행합니다. 새 코드 분기에 도달한 입력은 코퍼스 풀에 추가되어 다음 변이의 기점이 됩니다.

퍼즈 타깃(`f.Fuzz`)에서는 고정 기대값을 단언하기보다 모든 유효 입력이 만족해야 할 **불변식(Invariant)** 을 검증해야 합니다.

1. **패닉 부재:** 무작위 입력에도 `nil` 역참조, 슬라이스 범위 초과, 음수·오버플로 길이 할당 없이 정상 에러를 반환해야 합니다.
2. **UTF-8 및 길이 경계:** 문자열 필드 파싱 시 `utf8.ValidString`과 상한을 검증해 후속 직렬화·저장 단계의 오류를 차단합니다.
3. **왕복(Round-trip) 대칭:** `DecodeFrame`이 성공했다면 그 결과를 `EncodeFrame`에 다시 넣었을 때 원본 바이트와 일치해야 합니다.

네이티브 퍼징의 실무 강점은 **회귀 자동 박제**와 **`-race` 결합**입니다. `go test -fuzz=...` 도중 실패 입력이 발견되면 엔진이 입력을 최소 크기로 축소한 뒤 `testdata/fuzz/<FuzzTestName>/` 아래에 영구 파일로 저장합니다. 이후 일반 `go test ./...`만 실행해도 `f.Add` 시드와 `testdata/fuzz/`의 모든 크래시 입력이 회귀 테스트로 자동 재실행됩니다. 나아가 파서 캐시나 레이트 리미터처럼 내부 가변 상태를 공유하는 대상은 `go test -race`와 결합해 실행해야, 특정 파싱 에러 경로에서만 해제 누락이나 락 역전으로 터지는 데이터 레이스까지 동시에 포착할 수 있습니다. `-race` 계측은 실행 속도와 메모리 사용량을 높이므로, 장시간 변이 탐색은 일반 빌드로 돌리고 PR의 `go test -race`에서 시드·크래시 코퍼스를 전수 검증하는 이중 전략이 효율적입니다.

```go
package main

import (
	"bytes"
	"encoding/binary"
	"errors"
	"sync"
	"testing"
	"unicode/utf8"
)

var errInvalidFrame = errors.New("invalid frame")

func EncodeFrame(tag string, payload []byte) ([]byte, error) {
	if !utf8.ValidString(tag) || len(tag) > 255 || len(payload) > 4096 {
		return nil, errInvalidFrame
	}
	out := make([]byte, 0, 3+len(tag)+len(payload))
	out = append(out, byte(len(tag)))
	out = binary.BigEndian.AppendUint16(out, uint16(len(payload)))
	out = append(out, tag...)
	return append(out, payload...), nil
}

func DecodeFrame(raw []byte) (string, []byte, error) {
	if len(raw) < 3 {
		return "", nil, errInvalidFrame
	}
	tagLen := int(raw[0])
	payLen := int(binary.BigEndian.Uint16(raw[1:3]))
	if len(raw)-3 != tagLen+payLen || payLen > 4096 {
		return "", nil, errInvalidFrame
	}
	tag := string(raw[3 : 3+tagLen])
	if !utf8.ValidString(tag) {
		return "", nil, errInvalidFrame
	}
	return tag, raw[3+tagLen:], nil
}

func FuzzDecodeFrameRoundTripAndRace(f *testing.F) {
	f.Add([]byte{3, 0, 2, 'o', 'k', '!', 'h', 'i'})
	f.Add([]byte{0, 0, 0})
	f.Add([]byte{0xff, 0xff, 0xff})

	var mu sync.Mutex
	seenTags := make(map[string]int)

	f.Fuzz(func(t *testing.T, raw []byte) {
		tag, payload, err := DecodeFrame(raw)
		if err != nil {
			return
		}
		// 불변식 1: 디코딩 성공 시 재인코딩 결과가 원본 바이트와 100% 일치해야 함
		reencoded, encErr := EncodeFrame(tag, payload)
		if encErr != nil || !bytes.Equal(reencoded, raw) {
			t.Fatalf("round-trip mismatch: err=%v got=%x want=%x", encErr, reencoded, raw)
		}
		// 불변식 2: -race 실행 시 공유 상태 접근에 데이터 레이스가 없어야 함
		var wg sync.WaitGroup
		for range 2 {
			wg.Go(func() {
				mu.Lock()
				seenTags[tag]++
				mu.Unlock()
			})
		}
		wg.Wait()
	})
}
```

---

<a id="pprof-execution-tracer-and-pgo"></a>
### `10.0` 런타임 아키텍처의 마침표: `runtime/pprof` 5대 프로파일, Execution Tracer(`FlightRecorder`), PGO 피드백 루프

구획 1의 탈출 분석에서 출발해 스케줄러·GC·동시성·네트워크·DB 풀, 그리고 9.0~9.8절의 드레이닝과 결정론적 테스트까지 단권 가이드북의 전 과정을 완주했습니다. 이제 마지막 과제는 프로덕션 트래픽 아래에서 힙 할당, 고루틴 누수, 뮤텍스 경합, GC Mark Assist, 시스템 콜 블로킹 중 실제 병목이 어디인지 실측 데이터로 증명하고 컴파일러 최적화까지 연결하는 일입니다.

Go 런타임은 CPU 샘플링 기준 `1~2%` 내외의 낮은 오버헤드로 상시 수집 가능한 `runtime/pprof` 5대 프로파일 체계를 제공합니다.

1. **`cpu` 프로파일:** 주기적 OS 타이머 인터럽트로 실행 중인 고루틴 스택을 샘플링해 핫 루프와 GC Mark Assist 비중을 식별합니다.
2. **`heap` 프로파일 (`inuse_space` vs `alloc_space`):** **`inuse_space`** 는 직전 GC 이후에도 남아 있는 라이브 객체를 보여 주므로 **메모리 누수(OOM) 추적**에 씁니다. 반면 **`alloc_space`** 는 이미 수거된 단명 객체까지 누적 합산하므로, 잦은 할당으로 GC 주기와 CPU를 소모하는 **할당 압력(GC Pressure) 추적**에 필수적입니다.
3. **`goroutine` 프로파일:** 현재 살아 있는 모든 고루틴 스택을 호출 경로별로 집계해, 닫히지 않은 채널이나 미취소 컨텍스트로 인한 고루틴 누수를 즉시 지목합니다.
4. **`mutex` 프로파일:** 기본값이 꺼져(`0`) 있으므로 `runtime.SetMutexProfileFraction(rate)`를 설정해 활성화합니다. 락 경합으로 다른 고루틴을 세운 지점을 드러냅니다.
5. **`block` 프로파일:** `runtime.SetBlockProfileRate(rateNs)`로 활성화하며 평균 `rateNs` 나노초마다 채널·락·동기화 대기를 샘플링합니다(`rate=1` 전수 기록은 오버헤드가 크므로 프로덕션에서는 `100_000`(100µs) 이상 간격을 권장합니다).

샘플링 기반 `pprof`는 수십 초간의 통계 합계를 보여 줄 뿐, **"왜 방금 특정 요청 1건만 P99 레이턴시가 `300ms`로 튀었는가?"** 라는 시간축 인과관계는 복원하지 못합니다. 이를 보완하는 도구가 G/M/P 상태 전이, GC STW, 폴러 깨움 시각을 나노초 타임라인으로 기록하는 **`runtime/trace`** 입니다. 기존에는 `trace.Start`를 상시 켜 두면 로그 크기가 폭증하는 한계가 있었지만, **Go 1.25에서 표준화된 `runtime/trace.FlightRecorder`** 가 이를 해소했습니다. `FlightRecorder`는 실행 트레이스 이벤트를 메모리 내 **이동형 링 버퍼**에만 계속 덮어쓰다가(`MinAge` 및 `MaxBytes` 힌트 기준), 임계치를 넘긴 P99 스파이크를 감지한 순간 `fr.WriteTo(&buf)`를 호출해 **장애 직전 수 초간의 트레이스만 스냅샷으로 덤프**합니다(프로세스당 동시 활성 개수는 최대 1개입니다).

운영 시 보안 함정도 주의해야 합니다. `import _ "net/http/pprof"`만 선언하면 `http.DefaultServeMux`에 `/debug/pprof/`가 자동 등록되므로, 서비스 서버가 `DefaultServeMux`를 쓰면 힙 데이터·커맨드라인·CPU 프로파일링 DoS 경로가 외부 인터넷에 노출됩니다. 반드시 `http.NewServeMux()`로 분리한 내부 루프백 전용 서버(`127.0.0.1:6060` 등)에 `pprof` 핸들러를 명시 등록해야 합니다.

마지막으로, 수집된 프로덕션 데이터는 **PGO(Profile-Guided Optimization)** 피드백 루프를 통해 컴파일러 최적화로 이어집니다. 운영 CPU `pprof`를 병합해 메인 패키지 디렉터리에 `default.pgo`로 두고 빌드하면(Go 1.21+ `-pgo=auto` 기본 활성), 컴파일러는 실제 핫 패스 가중치를 바탕으로 일반 비용 예산을 넘겨 **핫 패스 인라이닝**을 확장하고 구획 1(`1.2`)의 인터페이스 `itab` 간접 호출을 **추측성 역가상화(Speculative Devirtualization)** 로 직접 호출화합니다. 코드 수정 없이 프로덕션 실측을 컴파일러에 되먹여 `2~14%` 내외의 CPU 처리량 개선을 얻는 이 피드백 루프로 Go 런타임 아키텍처의 대단원을 마무리합니다.

```go
package main

import (
	"bytes"
	"fmt"
	"net/http"
	"net/http/pprof"
	"runtime"
	"runtime/trace"
	"time"
)

// newAdminPprofServer는 공개 DefaultServeMux와 분리된 내부 루프백 전용 pprof 서버를 구성합니다.
func newAdminPprofServer() *http.Server {
	runtime.SetMutexProfileFraction(5)   // 락 경합 이벤트 평균 1/5 샘플링
	runtime.SetBlockProfileRate(100_000) // 100us 이상 블로킹 샘플링

	adminMux := http.NewServeMux()
	adminMux.HandleFunc("GET /debug/pprof/", pprof.Index)
	adminMux.HandleFunc("GET /debug/pprof/cmdline", pprof.Cmdline)
	adminMux.HandleFunc("GET /debug/pprof/profile", pprof.Profile)
	adminMux.HandleFunc("GET /debug/pprof/symbol", pprof.Symbol)
	adminMux.HandleFunc("GET /debug/pprof/trace", pprof.Trace)

	return &http.Server{
		Addr:              "127.0.0.1:6060", // 외부 NIC 바인딩 금지
		Handler:           adminMux,
		ReadHeaderTimeout: 5 * time.Second,
	}
}

func captureTraceOnLatencySpike(threshold time.Duration, fn func()) ([]byte, error) {
	fr := trace.NewFlightRecorder(trace.FlightRecorderConfig{
		MinAge:   5 * time.Second,
		MaxBytes: 1 << 20, // 최근 트레이스 윈도우 상한 1MiB 힌트
	})
	if err := fr.Start(); err != nil {
		return nil, err
	}
	defer fr.Stop()

	start := time.Now()
	fn()
	if time.Since(start) <= threshold {
		return nil, nil
	}

	var snapshot bytes.Buffer
	if _, err := fr.WriteTo(&snapshot); err != nil {
		return nil, err
	}
	return snapshot.Bytes(), nil
}

func main() {
	_ = newAdminPprofServer()
	snap, err := captureTraceOnLatencySpike(time.Millisecond, func() {
		time.Sleep(5 * time.Millisecond)
	})
	fmt.Printf("captured=%d bytes err=%v\n", len(snap), err)
}
```

---

### 구획 7 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **2단계 무중단 종료** | `atomic.Bool`로 `/readyz`만 `503` 선전환 후 `DrainDelay` 유지, 새 컨텍스트로 `Shutdown` 및 역순 해제 | `sigCtx`를 그대로 `Shutdown`에 넘겨 `0ms` 만에 강제 절단되거나 리스너 조기 종료로 `502` 폭증 | `/healthz`는 `200` 유지, `context.Background()` 타임아웃 생성, `Shutdown`→`wg.Wait`→`db.Close` 역순 |
| **병렬 테스트 & `httptest`** | `t.Parallel()`은 부모 함수 반환 시점까지 일시 정지, `t.Cleanup`은 모든 서브테스트 완료 후 LIFO 실행 | 부모 `defer srv.Close()`가 서브테스트 재개 전 서버를 닫거나, `ResponseRecorder`가 헤더 커밋 오류 은폐 | 정리는 `t.Cleanup`, `t.Setenv`는 직렬 분리, HTTP 와이어 검증은 `httptest.NewServer` 사용 |
| **`testing/synctest`** | 버블 내 모든 고루틴이 `durably blocked` 되면 가상 시계가 다음 타이머로 `0ms` 즉시 점프 | `time.Sleep` 테스트의 CI 플레이키 실패, OS 소켓 대기로 버블 시계가 정지해 타임아웃 검증 불능 | `synctest.Test` + `synctest.Wait`와 `net.Pipe()`·`t.Context()` 결합으로 결정론적 격리 |
| **네이티브 퍼징 (`testing.F`)** | 커버리지 유도 변이로 분기 탐색 후 크래시 시드를 `testdata/fuzz/`에 자동 영구 박제 | 기형적 UTF-8·정수 오버플로·에러 경로 데이터 레이스가 수동 단위 테스트를 통과해 운영 장애 유발 | `f.Add` 시드 + 왕복 불변식 검증, 상태 공유 대상은 `go test -race`로 동시성 레이스 병행 검출 |
| **`pprof` · `FlightRecorder` · PGO** | `inuse`/`alloc` 5대 프로파일, 링 버퍼 기반 `FlightRecorder` 스냅샷, `default.pgo` 인라이닝·역가상화 | `DefaultServeMux`에 `/debug/pprof/` 외부 노출, `pprof` 통계만 보다가 단발성 P99 스파이크 원인 미궁 | 루프백 전용 `adminMux` 분리, 임계치 초과 시 `fr.WriteTo` 덤프, 운영 CPU 프로파일로 PGO 빌드 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `signal.NotifyContext`로 받은 `sigCtx`를 `http.Server.Shutdown(sigCtx)`에 그대로 넘기면 왜 무중단 종료가 깨지나요?**
>   **A.** `<-sigCtx.Done()`이 풀린 시점에는 `sigCtx`가 이미 `context.Canceled` 상태이므로, `Shutdown`이 활성 커넥션 완료를 기다리지 않고 즉시 반환되어 진행 중이던 요청과 DB 트랜잭션이 강제 중단되기 때문입니다.
> * **Q. `t.Run` 안에서 `t.Parallel()`을 쓸 때 부모 함수의 `defer cleanup()` 대신 `t.Cleanup()`을 써야 하는 이유는 무엇인가요?**
>   **A.** `t.Parallel()`을 호출한 서브테스트는 부모 테스트 함수가 반환된 뒤에야 병렬로 재개되므로 부모의 `defer`는 서브테스트 시작 전에 자원을 닫아 버리지만, `t.Cleanup`은 해당 테스트와 모든 병렬 서브테스트가 완전히 끝난 뒤 역순(LIFO)으로 실행되기 때문입니다.
> * **Q. Go 1.25+ `testing/synctest` 버블 안에서 실제 루프백 TCP 소켓 대신 `net.Pipe()`를 사용해야 하는 이유는 무엇인가요?**
>   **A.** OS 네트워크 소켓 I/O는 버블 밖의 커널 이벤트에 의해 풀릴 수 있어 런타임이 `durably blocked` 상태로 판정하지 않으므로 가상 시계가 전진하지 못하지만, 인메모리 채널 기반의 `net.Pipe()`는 버블 내부 동기화로 인식되어 즉시 가상 시간을 점프시킬 수 있기 때문입니다.
> * **Q. 프로덕션에서 CPU/힙 `pprof`와 별도로 `trace.FlightRecorder`를 도입하고, 수집된 CPU 프로파일을 `default.pgo`로 빌드하면 무엇이 달라지나요?**
>   **A.** `FlightRecorder`는 링 버퍼로 장애 직전 수 초간의 고루틴·GC·스케줄러 인과관계를 낮은 오버헤드로 스냅샷 덤프해 P99 스파이크 원인을 복원해 주며, 운영 CPU 프로파일을 `default.pgo`로 컴파일러에 되먹이면 핫 패스 인라이닝 확장과 인터페이스 호출 역가상화가 자동 수행되어 처리량을 끌어올릴 수 있기 때문입니다.

---

## 부록 A. 고루틴·채널·스케줄러 출력/데드락 예측 퀴즈 (Go 1.24~1.26 기준, 인터뷰 직전 스캔용)

각 문제를 먼저 눈으로 추적해 출력·패닉·데드락 여부를 예측한 뒤 답을 확인하십시오. 아래 코드는 Go 1.26 툴체인에서 실제 실행해 검증한 결과입니다.

**Q1. 슬라이스 부분 잘라내기(`orig[:2]`)와 Full Slice Expression(`orig[:2:2]`)**

```go
package main

import "fmt"

func main() {
	orig := []int{10, 20, 30, 40}
	a := orig[:2]
	b := orig[:2:2]

	a = append(a, 99)
	b = append(b, 77)
	fmt.Println(orig, a, b)
}
```

> 답: `[10 20 99 40] [10 20 99] [10 20 77]`. `a := orig[:2]`는 `len=2, cap=4`로 기저 배열을 공유하므로 `append(a, 99)`가 재할당 없이 `orig[2]`를 덮어씁니다. 반면 `orig[:2:2]`는 `cap`까지 `2`로 잠그므로 `append(b, 77)` 시 새 배열을 할당해 원본을 보호합니다(`0.6절`).

**Q2. 커스텀 에러 포인터 반환과 Typed `nil` 인터페이스(`iface`)**

```go
package main

import "fmt"

type AppError struct{ Code int }

func (e *AppError) Error() string { return "app error" }

func validate(ok bool) error {
	var err *AppError
	if !ok {
		err = &AppError{Code: 400}
	}
	return err
}

func main() {
	err := validate(true)
	fmt.Printf("isNil=%v type=%T\n", err == nil, err)
}
```

> 답: `isNil=false type=*main.AppError`. `validate(true)`가 반환한 `error` 인터페이스(`iface`) 내부에는 `tab=*AppError`, `data=nil`이 채워집니다. 인터페이스는 `tab`과 `data`가 모두 `nil`일 때만 `== nil`이 참이므로 정상 요청도 에러 분기를 타게 되며, 성공 경로에서는 반드시 명시적 `return nil`을 반환해야 합니다(`1.2절`).

**Q3. `defer` LIFO 실행 순서, 인자 즉시 평가, 기명 반환값(Named Return) 수정**

```go
package main

import "fmt"

func calc() (res int) {
	x := 10
	defer func(v int) {
		fmt.Print(v, " ")
		res += 5
	}(x)
	defer func() {
		fmt.Print(x, " ")
	}()
	x = 20
	return x
}

func main() {
	fmt.Println(calc())
}
```

> 답: `20 10 25`. 첫 번째 `defer`의 인자 `x`(`10`)는 `defer` 문 등록 시점에 즉시 평가되어 `v`에 복사되고, 두 번째 `defer` 클로저는 변수 `x`의 참조를 캡처합니다. `return x`가 `res = 20`을 대입한 뒤 LIFO 순서로 두 번째 `defer`(`20` 출력) → 첫 번째 `defer`(`10` 출력 후 `res`를 `25`로 갱신)가 실행됩니다(`5.8절`).

**Q4. 언버퍼드 채널 자기 송신 데드락 vs 닫힌 버퍼 채널 다중 수신(`v, ok`)**

```go
package main

import "fmt"

func readClosedBuffered() {
	ch := make(chan int, 2)
	ch <- 10
	close(ch)

	v1, ok1 := <-ch
	v2, ok2 := <-ch
	fmt.Println(v1, ok1, v2, ok2)
}

func main() {
	readClosedBuffered()
	// 만약 아래 두 줄의 주석을 해제하면 어떻게 될까?
	// unbuf := make(chan int)
	// unbuf <- 1
}
```

> 답: `10 true 0 false` 출력(주석 해제 시 `fatal error: all goroutines are asleep - deadlock!`). 버퍼 채널을 `close`해도 이미 들어 있던 데이터(`10`)는 유실되지 않고 `ok=true`로 먼저 읽히며, 버퍼가 비워진 뒤부터는 블로킹 없이 제로 값과 `ok=false`를 즉시 반환합니다. 반면 대기 수신자가 없는 언버퍼드 채널에 단독 고루틴이 송신하면 즉시 `gopark`되어 데드락으로 종료됩니다(`3.1절`).

**Q5. `select` 루프에서 닫힌 채널의 즉시 반환 특성과 `nil` 채널 비활성화**

```go
package main

import "fmt"

func main() {
	ch := make(chan int, 1)
	ch <- 7
	close(ch)

	for i := 0; i < 3; i++ {
		select {
		case v, ok := <-ch:
			fmt.Printf("(%d,%v) ", v, ok)
			if !ok {
				ch = nil
			}
		default:
			fmt.Println("idle")
		}
	}
}
```

> 답: `(7,true) (0,false) idle`. 첫 회차는 버퍼의 `7`을 소비하고, 둘째 회차는 닫힌 빈 채널이 항상 수신 가능 상태이므로 `(0,false)`를 즉시 반환한 뒤 `ch = nil`로 덮어씁니다. 셋째 회차에서는 `nil` 채널 수신 케이스가 영구 블로킹으로 비활성화되어 `default` 분기(`idle`)로 빠집니다(`3.4절`).

**Q6. `sync.Once.Do` 내부 패닉 복구 후 재호출 시 실행 여부**

```go
package main

import (
	"fmt"
	"sync"
)

func main() {
	var once sync.Once
	func() {
		defer func() { _ = recover() }()
		once.Do(func() {
			fmt.Print("first ")
			panic("init boom")
		})
	}()

	once.Do(func() {
		fmt.Print("second ")
	})
	fmt.Println("done")
}
```

> 답: `first done`. `sync.Once.Do` 내부 `doSlow`는 `defer o.done.Store(true)`를 걸어 두므로 초기화 함수가 패닉을 일으켜도 완료(`done=true`)로 표시됩니다. 따라서 이후 `once.Do` 재호출은 `"second "`를 실행하지 않고 즉시 통과합니다(`4.5절`).

**Q7. Go 1.22+ `for range` 회차별 스코프 vs 외부 선언 변수를 재사용한 3절 `for`**

```go
package main

import (
	"fmt"
	"sync"
)

func main() {
	got := make([]int, 3)
	var wg sync.WaitGroup
	for i, v := range []int{10, 20, 30} {
		wg.Add(1)
		go func() {
			defer wg.Done()
			got[i] = v
		}()
	}
	wg.Wait()

	shared := 0
	readers := make([]func() int, 3)
	for shared = 0; shared < 3; shared++ {
		readers[shared] = func() int { return shared }
	}
	fmt.Println(got, readers[0](), readers[1](), readers[2]())
}
```

> 답: `[10 20 30] 3 3 3`. Go 1.22+에서 `:=`로 선언된 `for range`(및 `for i := 0; ...`) 루프 변수는 매 회차 독립된 변수가 할당되어 `[10 20 30]`이 레이스 없이 기록됩니다. 반면 루프 바깥에 선언된 `shared`를 대입(`=`)만 하며 갱신하는 3절 `for` 문은 단일 변수를 공유하므로 세 클로저 모두 종료 값 `3`을 읽습니다(`4.3절`).

**Q8. `errgroup.WithContext` 정상 `Wait()` 종료 후 파생 `ctx`의 상태**

```go
package main

import (
	"context"
	"fmt"

	"golang.org/x/sync/errgroup"
)

func main() {
	parent := context.Background()
	g, egCtx := errgroup.WithContext(parent)
	g.Go(func() error { return nil })
	_ = g.Wait()

	fmt.Println("egCtx:", egCtx.Err(), "| parent:", parent.Err())
}
```

> 답: `egCtx: context canceled | parent: <nil>`. `errgroup.WithContext`가 만든 `egCtx`는 모든 고루틴이 에러 없이 성공하더라도 `g.Wait()`가 반환되기 직전 내부 정리용 `cancel` 호출로 항상 취소됩니다. 따라서 `ctx` 변수명을 섀도잉해 `Wait()` 이후 DB·HTTP 호출에 재사용하면 정상 흐름에서도 즉시 `context canceled` 에러가 발생합니다(`5.2절`).
