# 네트워크 전송 · 고성능 RPC · 분산 캐시 인터뷰·실무 가이드북

이 문서는 두 노드가 네트워크 소켓으로 연결된 이후 데이터가 흐르고 캐시되기까지의 전 구간을 `0.0 → 10.0`의 단일 인과 축으로 해부합니다. 출발점인 `0.0`에서는 커널 TCP 창 제어(`RWND`·`CWND`)와 BBR, HTTP/2·QUIC 멀티플렉싱이 만드는 전송 계층 처리량과 지연 구조를 다루고, 이어서 `2.6 → 4.2` 구간에서는 L4/L7 로드밸런서 절단선과 `&[u8]` 제로카피 HTTP/1.1 파서를 통해 프록시·백엔드 경계의 상태 편중과 Request Smuggling을 차단합니다. 그 뒤를 잇는 중·후반부에서는 이 바이트 스트림 위에 놓이는 고성능 RPC·FFI 직렬화 경계, 커넥션 풀·Tail Latency Hedging, HTTP 캐시 제어·CDN, 그리고 멀티코어 분산 캐시 코디네이터(`singleflight`·스탬피드 방어)까지 하나의 연속된 설계 원리로 연결하여 `10.0`에 도달합니다.

## 이 문서의 사용법

* **선행 경계와 역할 분담:** CPU 캐시 일관성과 락 프리 동시성 제어는 `01-hardware-and-kernel.md`에, 커널 I/O 멀티플렉싱(`epoll`/`io_uring`)과 페이지 캐시·`fsync` 영속성은 `01-hardware-and-kernel.md`에 위임합니다. 또한 TCP 3-Way Handshake, `TIME_WAIT`와 임시 포트 고갈, HTTP/1.1 `Keep-Alive`, DNS 조회 경로는 선행 문서인 `../../web/nodejs-nestjs.md` §2.1에서 다뤘으므로 이 문서는 소켓이 성립한 직후의 바이트 흐름과 분산 제어에 집중합니다.
* **적용 언어 배정 근거:**
  * **`Rust` (`&[u8]` 제로카피 슬라이스 및 수명 경계):** L7 HTTP/1.1 상태 머신 파서나 RPC/FFI 프레이밍처럼 불신 입력 버퍼를 힙 할당 없이 검증·절단해야 하는 프로토콜 경계에 배치합니다. 소유권과 라이프타임(`'a`)으로 버퍼 수명 역전과 경계 초과 읽기를 컴파일 타임에 차단합니다.
  * **`Go` (고루틴 · `sync` · `singleflight` 동시성 제어):** TCP 혼잡 상태 추적, QUIC 독립 스트림 스케줄링, 커넥션 풀·Hedging, 멀티코어 캐시 코디네이터처럼 다수 네트워크 흐름과 타이머를 병행 조율하는 제어 평면(Control Plane)에 배치합니다.
* **읽는 법:** 각 절의 번호(`0.0`, `0.9`, `1.8`, …)는 추상화 계층과 실무 난이도의 연속 눈금입니다. `[Bridge]` 절에서 하위 커널·전송 제약이 상위 아키텍처 장애로 전이되는 지점을 먼저 확인한 뒤 구현 코드를 읽고, 각 구획 말미의 **10초 치트시트 & 면접 방어선**으로 핵심 수치와 방어 논리를 압축 점검하시기 바랍니다.

---

## 목차

- Part 1. 전송 계층 제어 모델(TCP/QUIC)과 L4/L7 프레이밍 · 파서 보안
  - 구획 1. TCP 흐름/혼잡 제어(`RWND`/`CWND`/BBR)와 HTTP/2 · HTTP/3(QUIC) (`0.0 → 1.8`)
    - [`0.0` [Bridge 0] BDP, TCP 흐름 제어(`RWND`)와 혼잡 제어(`CWND` · CUBIC vs BBR 파이프 처리량 모델)](#tcp-rwnd-cwnd-and-bbr-model)
    - [`0.9` HOL Blocking의 계층 이동: HTTP/1.1 파이프라이닝 한계와 HTTP/2 단일 TCP 멀티플렉싱 손실 전파](#hol-blocking-http1-to-http2)
    - [`1.8` QUIC / HTTP/3: UDP 위 독립 스트림 공간, Connection ID 망 전환 무중단 유지, 1-RTT/0-RTT 통합](#quic-http3-streams-and-migration)
  - 구획 2. L4 vs L7 로드밸런싱과 제로카피 HTTP/1.1 상태 머신 파서 (`2.6 → 4.2`)
    - [`2.6` [Bridge 1] L4(DSR/Maglev 해싱) vs L7 프록시 절단선과 Stateful 연결(WebSocket/gRPC) 수평 확장](#l4-vs-l7-load-balancing-stateful)
    - [`3.4` HTTP/1.1 바이트 스트림 경계 모호성(`Content-Length` vs `Transfer-Encoding`)과 Request Smuggling(`CL.TE`/`TE.CL`)](#http11-framing-and-request-smuggling)
    - [`4.2` `&[u8]` 제로카피 슬라이스 기반 RFC 9112 엄격 HTTP/1.1 상태 머신 파서 구현(이중 CL·CL+TE 즉시 거부)](#rust-zerocopy-http11-parser)
- Part 2. 고성능 RPC 직렬화·FFI 절단선과 커넥션 풀 · Tail Latency 제어
  - 구획 3. 고성능 RPC 프레이밍과 직렬화 · 프로세스/FFI 경계 병목 진단 (`4.8 → 6.0`)
    - [`4.8` [Bridge 2] 스키마 진화(Protobuf TLV Varint) vs Zero-Copy 버퍼(FlatBuffers/Cap'n Proto 오프셋 테이블) 원리](#binary-serialization-tlv-vs-zerocopy)
    - [`5.4` 길이 접두 멀티플렉싱 RPC 프레임 코덱과 Allocation Bomb 상한 방어 구현](#rpc-framing-codec-and-allocation-bomb)
    - [`6.0` 아키텍처 절단선 정량 진단: FFI(C ABI / CGO / PyO3 경계 마샬링 비용) vs 로컬 IPC vs 네트워크 RPC 손익분기](#ffi-ipc-rpc-architecture-cutline)
  - 구획 4. 커넥션 풀 수명 주기와 Tail Latency Hedging (`6.6 → 7.4`)
    - [`6.6` 커넥션 풀 내부 불변식: Stale Idle 반쪽 종료 레이스, Max Lifetime 지터 회전, 획득 대기 데드라인](#connection-pool-lifecycle-invariants)
    - [`7.4` 팬아웃 `p99` 지연 증폭 수리 모델과 `context` 취소 연동 Tail Latency Hedging + Retry Budget 토큰 제어 구현](#tail-latency-hedging-and-retry-budget)
- Part 3. HTTP/CDN 캐시 무효화와 멀티코어 분산 캐시 방어
  - 구획 5. HTTP 캐시 제어 규약과 CDN 엣지 무효화 (`8.0 → 8.8`)
    - [`8.0` [Bridge 3] `Cache-Control`(`s-maxage` · `stale-while-revalidate`), `ETag`/`304` 재검증, 불변 에셋 해싱](#http-cache-control-and-revalidation)
    - [`8.8` CDN 캐시 키 정규화(`Vary` 파편화 · Cache Poisoning 방어), Origin Shield, Surrogate-Key 즉시 무효화](#cdn-cache-key-poisoning-and-purge)
  - 구획 6. 분산 캐시 배치 패턴과 3대 캐시 장애 방어 코디네이터 (`9.4 → 10.0`)
    - [`9.4` Cache-Aside(Delete vs Set 경합과 지연 이중 삭제), Read/Write-Through, Write-Behind 유실 경계](#distributed-cache-topologies-and-races)
    - [`10.0` 3대 캐시 장애(Stampede · Penetration · Avalanche) 방어 코디네이터: 샤딩 `singleflight` + `context` 취소 분리 + Soft/Hard TTL 지터 + Negative Cache 구현](#multicore-singleflight-cache-coordinator)
- 부록 A. 전송 지연 · 프록시 파싱 불일치 · FFI/RPC 병목 · 캐시 붕괴 역추적 치트시트

---

# Part 1. 전송 계층 제어 모델(TCP/QUIC)과 L4/L7 프레이밍 · 파서 보안

## 구획 1. TCP 흐름/혼잡 제어(`RWND`/`CWND`/BBR)와 HTTP/2 · HTTP/3(QUIC) (`0.0 → 1.8`)

<a id="tcp-rwnd-cwnd-and-bbr-model"></a>
### `0.0` [Bridge 0] BDP, TCP 흐름 제어(`RWND`)와 혼잡 제어(`CWND` · CUBIC vs BBR 파이프 처리량 모델)

선행 문서 `../../web/nodejs-nestjs.md` §2.1에서는 TCP 3-Way Handshake, `TIME_WAIT`와 임시 포트 고갈, HTTP/1.1 `Keep-Alive`, DNS 조회 경로를 다뤘습니다. 이 절은 연결이 수립된 이후 실제 바이트가 흐를 때 대역폭을 제한하는 커널 전송 창(`RWND`·`CWND`) 원리를 시작으로, 이후 절들에서 HTTP/2·3 멀티플렉싱 진화와 L4/L7 로드밸런서 경계의 트래픽 왜곡 및 파싱 취약점까지 이어지는 출발점입니다.

서버 네트워크 카드 대역폭이 `10Gbps`로 넉넉하고 CPU가 한가한데도 서울 리전과 미국 동부 리전(`RTT ~180ms`) 사이에서 대용량 단일 파일이나 응답을 주고받으면 처리량이 기대치의 수십 분의 일인 수 `Mbps`에 묶이는 현상이 발생합니다. TCP는 연결 직후부터 회선 최대 속도로 패킷을 쏘지 않으며, 확인 응답(`ACK`) 없이 네트워크 파이프 위에 동시에 띄워 보낼 수 있는 비행 데이터양(**In-flight Bytes**)을 엄격히 제한하기 때문입니다.

송신 측 커널이 `ACK`를 기다리지 않고 연속으로 내보낼 수 있는 최대 바이트 수는 언제나 비행 한도 공식 **`min(CWND, RWND)`**, 즉 **수신 측 여유 공간(`RWND`)과 네트워크 경로 추정치(`CWND`) 중 더 작은 값**으로 결정됩니다.

* **흐름 제어 (Flow Control — `RWND`, 수신자 보호):**
  수신 측 애플리케이션(예: 무거운 동기 연산으로 이벤트 루프나 워커 스레드가 막힌 Node.js/백엔드 프로세스)이 소켓 수신 버퍼(`SO_RCVBUF`)에서 데이터를 제때 퍼가지 못하면 버퍼가 차오릅니다. 수신 커널은 매 `ACK` 헤더마다 남은 여유 공간인 **`RWND`(Receive Window)** 크기를 실어 보내 송신 속도를 늦춥니다.
  * **`ZeroWindow`와 Window Scale:** `RWND`가 `0`이 되면 송신자는 전송을 멈추고 수신 버퍼가 비워졌는지 확인하는 작은 탐색 패킷(**Zero Window Probe**)만 주기적으로 보냅니다. 기본 TCP 헤더의 윈도우 필드는 `16bit`(`최대 64KiB`)뿐이므로, 현대 서버는 `SYN` 핸드셰이크 시점에 **TCP Window Scale 옵션**을 협상해 윈도우 크기를 최대 `1GiB`까지 확장합니다. 중간 방화벽이나 미들박스 설정 오류로 이 옵션이 누락되면 아무리 빠른 망이라도 단일 연결 처리량이 `64KiB / RTT`에 영구 고정됩니다.
* **혼잡 제어 (Congestion Control — `CWND`, 네트워크 경로 보호):**
  중간 라우터 큐가 넘쳐 패킷이 유실되는 현상을 막기 위해 송신 측 커널이 스스로 유지하는 가상 창이 **`CWND`(Congestion Window)**입니다.
  1. **Slow Start (지수 증가 구간):** 새 연결이 열리면 송신자는 네트워크 용량을 모르므로 작은 초기 창(`initcwnd`, 리눅스 기본 `10 MSS ≈ 14.6KB`)에서 출발합니다. 매 `RTT`마다 `ACK`가 정상 도착하면 `CWND`를 2배씩(`10 → 20 → 40 → 80 MSS`) 늘립니다. 이 때문에 짧은 API 요청을 매번 새 TCP 연결로 처리하면 `CWND`가 커지기도 전에 전송이 끝나버려 여러 번의 `RTT` 대기를 고스란히 치르게 되며, 이것이 `Keep-Alive` 연결 재사용이 필수인 전송 계층 이유입니다.
  2. **대역폭-지연 곱 (`BDP = Bandwidth × RTT`):** 회선을 놀리지 않고 꽉 채우려면 파이프 안에 최소 `BDP`만큼의 데이터가 항상 떠 있어야 합니다. 예를 들어 `1Gbps` 대역폭에 `RTT 100ms` 경로라면 `BDP`는 약 `12.5MB`이며, 송신 측 `CWND`와 수신 측 `RWND`(`net.ipv4.tcp_rmem`) 모두 `12.5MB` 이상으로 열려 있어야 이론상 최대 속도가 나옵니다.
  3. **패킷 손실에 대처하는 두 철학 — CUBIC vs BBR:**

| 구분 | 손실 기반 제어 (**CUBIC** — Linux 기본값) | 모델 기반 제어 (**BBR** — Google 설계) |
| :--- | :--- | :--- |
| **혼잡 판단 신호** | **패킷 손실**(중복 `ACK` 3회 또는 타임아웃)을 곧 경로 포화로 간주합니다 | 최근 관측된 **최대 대역폭(`BtlBw`)과 최소 왕복 지연(`RTprop`)**을 지속 측정합니다 |
| **동작 특성** | 손실이 날 때까지 라우터 버퍼를 끝까지 채운 뒤(지연 증가 유발), 손실 즉시 `CWND`를 약 `30%` 삭감합니다 | 라우터 큐가 쌓이기 시작하기 직전의 최적 변곡점(`BDP`)에 맞춰 송신 속도(Pacing)를 조율합니다 |
| **치명적 약점** | 장거리(고 `RTT`) 구간이나 무선망에서 **단순 노이즈로 패킷이 `0.1~1%`만 유실되어도** 혼잡으로 오판해 `CWND`를 반복 삭감하여 처리량이 폭락합니다 | 얕은 버퍼 환경(구형 BBRv1 기준)에서 공격적인 전송으로 인해 같은 회선을 쓰는 CUBIC 트래픽을 굶주리게 할 수 있습니다(BBRv3에서 개선) |

다음 Go 코드는 단일 TCP 연결의 BDP와 `RWND`·손실률 기반 이론 처리량 상한(Mathis 근사식 `(MSS × 8 / RTT) × (1 / sqrt(p))`)을 산출하고, 고루틴 안전한 `PipeController`를 통해 `min(CWND, RWND)` 비행 한도와 CUBIC/BBR 혼잡 창 상태 전이를 모델링합니다.

```go
package tcpmodel

import (
	"math"
	"sync"
)

// CongestionAlgo는 커널 송신 측 혼잡 제어 알고리즘을 구분합니다.
type CongestionAlgo uint8

const (
	AlgoCUBIC CongestionAlgo = iota
	AlgoBBR
)

// LinkProfile은 단일 TCP 연결이 통과하는 네트워크 경로의 물리·커널 제약을 나타냅니다.
type LinkProfile struct {
	BandwidthMbps       float64
	RTTMs               float64
	AdvertisedRWNDBytes uint64  // 수신 커널 SO_RCVBUF 및 Window Scale 상한
	PacketLossRate      float64 // 0.0 ~ 1.0 (예: 0.005 = 0.5% 손실)
	MSSBytes            uint64  // 기본 이더넷 TCP MSS = 1460B
}

// ThroughputEstimate는 BDP와 각 병목 요인별 이론적 최대 처리량(Mbps)을 담습니다.
type ThroughputEstimate struct {
	BDPBytes         uint64
	RWNDLimitedMbps  float64
	LossLimitedMbps  float64
	EffectiveMaxMbps float64
}

// EstimateSingleTCPThroughput은 BDP, RWND, 손실 기반 상한 중 최솟값을 계산합니다.
// 예: 1000Mbps 회선이라도 RTT 180ms + 패킷 손실 0.5% 환경에서는 손실 기반 처리량이 ~0.9Mbps 수준으로 떨어집니다.
func EstimateSingleTCPThroughput(link LinkProfile) ThroughputEstimate {
	mss := link.MSSBytes
	if mss == 0 {
		mss = 1460
	}
	rttSec := link.RTTMs / 1000.0
	if rttSec <= 0 {
		return ThroughputEstimate{}
	}

	// 1. 회선을 유휴 시간 없이 채우기 위해 필요한 최소 비행 바이트 수(BDP)
	bdpBytes := uint64(math.Ceil(((link.BandwidthMbps * 1_000_000) / 8.0) * rttSec))

	// 2. 수신 측 RWND에 의해 제한되는 단일 연결 상한 속도
	rwndLimitedMbps := (float64(link.AdvertisedRWNDBytes) * 8.0 / rttSec) / 1_000_000.0

	// 3. 손실 기반(CUBIC 등) 환경에서 패킷 손실률(p)이 만드는 Mathis 근사 상한
	lossLimitedMbps := link.BandwidthMbps
	if link.PacketLossRate > 0 {
		lossLimitedMbps = (((float64(mss) * 8.0) / rttSec) * (1.0 / math.Sqrt(link.PacketLossRate))) / 1_000_000.0
	}

	effective := math.Min(link.BandwidthMbps, math.Min(rwndLimitedMbps, lossLimitedMbps))
	return ThroughputEstimate{
		BDPBytes:         bdpBytes,
		RWNDLimitedMbps:  rwndLimitedMbps,
		LossLimitedMbps:  lossLimitedMbps,
		EffectiveMaxMbps: effective,
	}
}

// PipeController는 고루틴 안전하게 CWND와 RWND의 동적 비행 한도를 추적합니다.
type PipeController struct {
	mu       sync.RWMutex
	algo     CongestionAlgo
	mss      uint64
	cwnd     uint64
	rwnd     uint64
	ssthresh uint64
	btlBwBps float64 // BBR용 추정 병목 대역폭 (Bytes/sec)
	minRTTMs float64 // BBR용 최소 관측 RTT
}

// NewPipeController는 리눅스 기본 initcwnd(10 MSS)로 송신 제어 상태를 초기화합니다.
func NewPipeController(algo CongestionAlgo, mss, initialRWND uint64, initRTTMs float64) *PipeController {
	if mss == 0 {
		mss = 1460
	}
	return &PipeController{
		algo:     algo,
		mss:      mss,
		cwnd:     10 * mss, // initcwnd = 10 MSS (~14.6KB)
		rwnd:     initialRWND,
		ssthresh: math.MaxUint64 / 2,
		minRTTMs: initRTTMs,
	}
}

// InFlightLimit은 현재 ACK 없이 파이프에 띄울 수 있는 최대 바이트 수 min(CWND, RWND)를 반환합니다.
func (p *PipeController) InFlightLimit() uint64 {
	p.mu.RLock()
	defer p.mu.RUnlock()
	if p.cwnd < p.rwnd {
		return p.cwnd
	}
	return p.rwnd
}

// OnAckRTT는 정상 ACK 수신 시 Slow Start 또는 혼잡 회피 규칙에 따라 CWND를 갱신합니다.
func (p *PipeController) OnAckRTT(observedBWBytesPerSec float64, rttMs float64, peerRWND uint64) {
	p.mu.Lock()
	defer p.mu.Unlock()

	p.rwnd = peerRWND
	if observedBWBytesPerSec > p.btlBwBps {
		p.btlBwBps = observedBWBytesPerSec
	}
	if rttMs > 0 && (p.minRTTMs == 0 || rttMs < p.minRTTMs) {
		p.minRTTMs = rttMs
	}

	if p.algo == AlgoBBR && p.btlBwBps > 0 && p.minRTTMs > 0 {
		// BBR은 추정 BDP(BtlBw * RTprop)의 2배 수준으로 게인을 조절하며 큐 적체를 억제합니다.
		target := uint64(p.btlBwBps * (p.minRTTMs / 1000.0) * 2.0)
		if target < 4*p.mss {
			target = 4 * p.mss
		}
		p.cwnd = target
		return
	}

	// CUBIC/Reno 계열: Slow Start 구간에서는 매 RTT마다 CWND를 2배로 확장합니다.
	if p.cwnd < p.ssthresh {
		p.cwnd *= 2
		return
	}
	p.cwnd += p.mss
}

// OnPacketLoss는 중복 ACK 3회 등 손실 신호 수신 시 알고리즘별 창 축소 정책을 적용합니다.
func (p *PipeController) OnPacketLoss(randomNoise bool) {
	p.mu.Lock()
	defer p.mu.Unlock()

	if p.algo == AlgoBBR && randomNoise {
		// 모델 기반 제어는 일회성 무선 노이즈 손실을 혼잡 신호로 오판하지 않고 페이싱을 유지합니다.
		return
	}

	// 손실 기반 제어(CUBIC)는 손실 발생 시 CWND를 약 30% 즉시 삭감합니다.
	reduced := uint64(float64(p.cwnd) * 0.7)
	if reduced < 2*p.mss {
		reduced = 2 * p.mss
	}
	p.ssthresh = reduced
	p.cwnd = reduced
}
```

트레이드오프 측면에서 커널 소켓 버퍼(`tcp_rmem`, `tcp_wmem`) 최대치를 수십 `MB`로 키우면 장거리 고대역폭 구간의 처리량은 올라가지만, 수만 개의 유휴·저속 클라이언트 연결을 동시에 유지하는 웹·채팅 게이트웨이에서는 연결당 커널 메모리 점유량이 급증해 소켓 메모리 고갈을 부를 수 있습니다. 또한 손실 기반인 CUBIC은 사내 데이터센터처럼 `RTT`가 `1ms` 미만이고 패킷 손실이 거의 없는 유선망에서는 공정하고 안정적이지만, 모바일·글로벌 엣지 구간에서는 라우터 버퍼를 가득 채워 지연이 치솟는 **Bufferbloat**와 손실 감속에 취약합니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 글로벌 사용자에게 정적 에셋이나 미디어 스트림을 서빙하는 외부 엣지 서버·CDN 리눅스 노드에는 커널 혼잡 제어를 **`BBR`(`net.ipv4.tcp_congestion_control = bbr` + `fq` 큐 규율)**로 전환하는 것이 실무 표준입니다. 또한 물리적 빛의 속도 한계로 인한 높은 `RTT` 자체는 커널 튜닝으로 줄일 수 없으므로, 핸드셰이크와 Slow Start 거리를 물리적으로 단축하려면 사용자 가까이에 엣지 PoP(CDN/리버스 프록시)를 배치해 연결을 조기 종단해야 합니다.
* **면접·실무 함정 (Nagle 알고리즘과 Delayed ACK의 `40ms` 교착 지연):** 작은 패킷을 모아서 보내려는 송신 측 **Nagle 알고리즘**과, 응답 데이터에 `ACK`를 얹어 보내려고 잠시 기다리는 수신 측 **Delayed ACK**가 맞물리면, 작은 청크를 연속 전송하는 API나 RPC에서 송신자는 이전 `ACK`를 기다리고 수신자는 다음 패킷을 기다리느라 요청마다 리눅스 기준 **`~40ms`의 고정 지연 스파이크**가 발생합니다. 저지연 HTTP/RPC 서버 소켓에는 반드시 `TCP_NODELAY`(Go의 `(*net.TCPConn).SetNoDelay(true)`, 표준 런타임 HTTP 서버 외 커스텀 TCP 소켓 작성 시 직접 호출)를 켜서 Nagle을 비활성화해야 합니다.

<a id="hol-blocking-http1-to-http2"></a>
### `0.9` HOL Blocking의 계층 이동: HTTP/1.1 파이프라이닝 한계와 HTTP/2 단일 TCP 멀티플렉싱 손실 전파

HTTP/1.1의 직렬 요청 한계를 극복하려고 단일 연결 위에서 수십 개 요청을 동시에 주고받는 HTTP/2를 도입했더니, 지하철과 같은 패킷 손실이 잦은 불안정한 무선망에서는 과거 브라우저가 TCP 연결 6개를 병렬로 열던 HTTP/1.1 시절보다 페이지 로딩 지연이 오히려 악화되는 역설이 나타납니다. 애플리케이션 계층의 막힘은 풀었지만, 그 아래 **OS 커널의 TCP 바이트 순서 보장 제약**이 단일 연결 전체를 볼모로 잡기 때문입니다.

**HOL(Head-of-Line) Blocking**이란 줄 맨 앞의 패킷이나 요청 하나가 지연될 때, 그와 무관하게 이미 도착했거나 처리 가능한 뒤쪽 작업들까지 함께 대기열에 갇히는 현상입니다. 웹 프로토콜의 진화는 애플리케이션 HOL에서 커널 TCP HOL을 거쳐 QUIC 독립 스트림과 연결 ID로 이 병목이 어느 계층으로 이동하고 제거되는지를 추적하면 하나의 인과로 관통됩니다.

| 프로토콜 | 전송 기저 | 연결 및 멀티플렉싱 구조 | HOL Blocking 발생 지점 | 핸드셰이크 및 네트워크 전환 특성 |
| :--- | :--- | :--- | :--- | :--- |
| **HTTP/1.1** | TCP (연결 6개 병렬) | 연결당 한 번에 1개 요청-응답 직렬 처리입니다 (Pipelining은 프록시 호환성 문제로 사장됨) | **애플리케이션 계층 HOL** (앞선 무거운 응답이 끝날 때까지 해당 소켓 뒤 요청이 대기합니다) | 연결 6개 × (`TCP 1-RTT` + `TLS 1.3 1-RTT`) 중복 비용 및 6벌의 독립 Slow Start가 발생합니다 |
| **HTTP/2** *(RFC 9113)* | **단일 TCP 연결** | 바이너리 프레이밍(`Frame` → `Stream`), 스트림 인터리빙, **HPACK** 헤더 압축을 사용합니다 | 애플리케이션 HOL은 해결했으나 **커널 TCP 계층 HOL이 잔존**합니다 (패킷 1개 유실 시 전 스트림이 동시 정지) | 단일 연결로 핸드셰이크를 절감하지만, Wi-Fi → 5G 전환 시 IP 변경으로 연결이 끊깁니다 |
| **HTTP/3** *(QUIC, RFC 9000)* | **UDP + 유저 공간 QUIC** | 스트림별 독립 재전송·순서 보장, **QPACK** 헤더 압축을 사용합니다 | **스트림 간 HOL을 제거**합니다 (유실된 패킷이 속한 해당 스트림 1개만 대기) | 전송+TLS 1.3 통합 **`1-RTT`**(재개 시 `0-RTT`), **Connection ID**로 망 전환 시 무중단 유지합니다 |

* **왜 HTTP/2는 패킷 손실 앞에서 취약해지는가:**
  HTTP/2는 이미지(`Stream 1`), CSS(`Stream 3`), API JSON(`Stream 5`)을 잘게 쪼갠 바이너리 프레임으로 섞어 **단 하나의 TCP 소켓**에 흘려보냅니다. 문제는 운영체제 커널의 TCP 스택은 상위 계층에 HTTP/2 스트림이라는 개념이 있는지 전혀 모른 채, 오직 **단일 연속 바이트 스트림의 일련번호(`Seq`) 순서 전달**만 책임진다는 점입니다.
  만약 `Stream 1` 조각이 담긴 `TCP 패킷 #10` 하나만 유실되고 `Stream 3`과 `Stream 5`가 담긴 `패킷 #11, #12`는 서버에 무사히 도착했다고 가정해 보겠습니다. 커널은 `#10`이 재전송되어 빈칸이 메워질 때까지 이미 도착해 있는 `#11, #12`를 소켓 수신 버퍼에 가둬두고 유저 공간(서버/브라우저)으로 올려주지 않습니다. 패킷 손실률이 `2%`를 넘어가는 열악한 무선망에서는 6개의 독립된 파이프로 위험을 분산하던 HTTP/1.1보다 모든 달걀을 한 바구니에 담은 HTTP/2 단일 연결이 더 자주 멈춰 서게 됩니다.
* **면접·실무 함정 (HTTP/2 Server Push의 퇴출):**
  과거 면접 단골이었던 HTTP/2 **Server Push**(클라이언트가 요청하기 전에 CSS/JS를 미리 밀어 넣는 기능)는 이미 브라우저 캐시에 있는 파일까지 중복 전송해 대역폭을 낭비하는 한계 때문에 Chrome 등 주요 브라우저와 최신 표준에서 사실상 폐기되었습니다. 현재 실무 대안은 서버가 본 응답 전에 `103 Early Hints` 상태 코드로 필요한 리소스 링크만 먼저 알려주어 브라우저가 스스로 캐시를 확인한 뒤 병렬 프리로드하게 만드는 방식입니다.

<a id="quic-http3-streams-and-migration"></a>
### `1.8` QUIC / HTTP/3: UDP 위 독립 스트림 공간, Connection ID 망 전환 무중단 유지, 1-RTT/0-RTT 통합

**QUIC(HTTP/3)이 TCP 대신 UDP를 택한 진짜 이유**는 신뢰성과 혼잡 제어를 포기하려는 것이 아닙니다. 전 세계 수십억 대의 구형 라우터·방화벽(Middlebox)과 OS 커널에 굳어진 TCP 구현을 일제히 수정하는 것(**프로토콜 화석화, Ossification**)이 현실적으로 불가능하기 때문에, 최소한의 껍데기인 UDP 페이로드 안에 **TCP의 신뢰성·혼잡 제어 + TLS 1.3 암호화 + 독립 멀티플렉싱 스트림을 유저 공간 라이브러리로 새로 구현**한 것입니다.

1. **스트림별 격리 복구:** QUIC 패킷 헤더와 프레임 자체가 암호화되어 있으며 각 프레임에 스트림 ID와 오프셋이 명시됩니다. `Stream 1` 패킷이 유실되어도 이미 도착한 `Stream 3, 5` 데이터는 즉시 애플리케이션에 전달됩니다. 헤더 압축 역시 동적 테이블 갱신 순서를 강제하던 HPACK 대신 비순차 전달을 허용하는 **QPACK**으로 교체되었습니다.
2. **Connection ID 기반 연결 마이그레이션:** TCP 연결은 `(송신 IP, 송신 Port, 수신 IP, 수신 Port)` 4-튜플에 종속되므로 스마트폰을 들고 엘리베이터를 타 Wi-Fi에서 셀룰러(5G)로 바뀌는 순간 클라이언트 IP가 변해 연결이 즉시 끊어집니다. QUIC은 IP·포트와 무관한 고유 식별자인 **Connection ID(CID)**로 세션을 식별하므로 네트워크 인터페이스가 바뀌어도 핸드셰이크나 스트림 중단 없이 기존 통신을 그대로 이어갑니다.
3. **1-RTT 및 0-RTT 핸드셰이크 통합:** 전송 계층 협상과 TLS 1.3 암호화 협상을 단일 핸드셰이크로 결합해 최초 연결 시 **`1-RTT`** 만에 암호화된 애플리케이션 데이터를 보냅니다. 이전 세션 티켓을 재개할 때는 **`0-RTT`** Early Data 전송도 가능하지만, 재전송 공격(Replay Attack)에 노출될 수 있으므로 `0-RTT`에는 상태 변경 없는 멱등 요청(`GET` 등)만 허용해야 합니다.

아래 Go 코드는 동일한 프레임 손실 시나리오(`Seq 10` 유실, `Seq 11·12` 도착)에서 단일 순번에 묶이는 `TCPOrderedReceiver`와 스트림별 독립 오프셋·CID 마이그레이션을 수행하는 `QUICEndpoint`의 구조적 차이를 모델링합니다.

```go
package quicmodel

import (
	"errors"
	"sync"
)

// Frame은 멀티플렉싱 전송 계층을 흐르는 최소 데이터 단위입니다.
type Frame struct {
	TransportSeq uint64 // TCP 관점의 단일 연결 순번
	StreamID     uint64 // 애플리케이션 논리 스트림 ID (1: 이미지, 3: CSS, 5: API JSON)
	StreamOffset uint64 // 해당 스트림 내부 바이트 오프셋
	Payload      []byte
}

// TCPOrderedReceiver는 스트림 개념 없이 단일 연속 순번(Seq)만 보장하는 커널 TCP 수신 버퍼 모델입니다.
type TCPOrderedReceiver struct {
	mu      sync.Mutex
	nextSeq uint64
	buffer  map[uint64]Frame
}

func NewTCPOrderedReceiver(initialSeq uint64) *TCPOrderedReceiver {
	return &TCPOrderedReceiver{
		nextSeq: initialSeq,
		buffer:  make(map[uint64]Frame),
	}
}

// Receive는 선행 Seq가 비어 있으면 다른 StreamID 프레임도 유저 공간에 올리지 않고 가둡니다(TCP HOL).
func (r *TCPOrderedReceiver) Receive(f Frame) (delivered []Frame, blocked bool) {
	r.mu.Lock()
	defer r.mu.Unlock()

	if f.TransportSeq < r.nextSeq {
		return nil, false
	}
	r.buffer[f.TransportSeq] = f

	for {
		next, ok := r.buffer[r.nextSeq]
		if !ok {
			break
		}
		delete(r.buffer, r.nextSeq)
		delivered = append(delivered, next)
		r.nextSeq++
	}
	return delivered, len(r.buffer) > 0
}

type quicStreamState struct {
	nextOffset uint64
	pending    map[uint64]Frame
}

type quicSession struct {
	peerAddr string // Wi-Fi -> 5G 전환 시 IP:Port가 바뀌어도 세션은 유지됩니다.
	streams  map[uint64]*quicStreamState
}

// QUICEndpoint는 스트림별 독립 순서를 보장하고 4-튜플 대신 Connection ID로 세션을 식별합니다.
type QUICEndpoint struct {
	mu       sync.Mutex
	sessions map[string]*quicSession // key: Connection ID
}

func NewQUICEndpoint() *QUICEndpoint {
	return &QUICEndpoint{
		sessions: make(map[string]*quicSession),
	}
}

func (q *QUICEndpoint) RegisterSession(cid, peerAddr string) {
	q.mu.Lock()
	defer q.mu.Unlock()
	q.sessions[cid] = &quicSession{
		peerAddr: peerAddr,
		streams:  make(map[uint64]*quicStreamState),
	}
}

// MigratePeer는 클라이언트 IP:Port 변경 시 핸드셰이크 없이 CID 매핑만 갱신합니다(Connection Migration).
func (q *QUICEndpoint) MigratePeer(cid, newPeerAddr string) error {
	q.mu.Lock()
	defer q.mu.Unlock()
	sess, ok := q.sessions[cid]
	if !ok {
		return errors.New("unknown connection ID")
	}
	sess.peerAddr = newPeerAddr
	return nil
}

// ReceiveFrame은 유실된 스트림만 대기시키고 이미 도착한 타 스트림 프레임은 즉시 애플리케이션에 전달합니다.
func (q *QUICEndpoint) ReceiveFrame(cid, srcAddr string, f Frame) ([]Frame, error) {
	q.mu.Lock()
	defer q.mu.Unlock()

	sess, ok := q.sessions[cid]
	if !ok {
		return nil, errors.New("unknown connection ID")
	}
	// 실제 프로덕션에서는 Path Validation(PATH_CHALLENGE/RESPONSE) 완료 후 peerAddr를 공식 전환합니다.
	if sess.peerAddr != srcAddr {
		sess.peerAddr = srcAddr
	}

	st, exists := sess.streams[f.StreamID]
	if !exists {
		st = &quicStreamState{pending: make(map[uint64]Frame)}
		sess.streams[f.StreamID] = st
	}
	if f.StreamOffset < st.nextOffset {
		return nil, nil
	}
	st.pending[f.StreamOffset] = f

	var delivered []Frame
	for {
		cur, ready := st.pending[st.nextOffset]
		if !ready {
			break
		}
		delete(st.pending, st.nextOffset)
		delivered = append(delivered, cur)
		st.nextOffset += uint64(len(cur.Payload))
	}
	return delivered, nil
}
```

트레이드오프 측면에서 HTTP/3(QUIC)는 모바일 망 전환과 손실 환경의 지연 시간을 크게 단축하지만 서버 자원에서는 뚜렷한 비용을 요구합니다. 수십 년간 커널과 네트워크 카드(NIC 하드웨어 오프로딩 `TSO`/`LRO`)에 최적화된 TCP와 달리, QUIC은 유저 공간에서 패킷 단위 암호화와 상태 추적을 수행하므로 동일 대역폭 처리 시 **서버 CPU 소모량이 TCP/TLS 대비 약 `1.5~2배` 높게** 나타납니다(`sendmmsg`·UDP `GSO` 등 최신 커널 배치 콜로 완화 중입니다). 또한 일부 사내 방화벽이나 공용 망이 DDoS 방어를 이유로 `UDP 443` 포트를 차단하거나 대역폭을 제한하므로, 브라우저는 첫 응답의 `Alt-Svc` 헤더로 QUIC 지원 여부를 확인하고 UDP 경로가 막혀 있으면 자동으로 HTTP/2(TCP)로 폴백(Fallback)하는 이중 스택을 유지해야 합니다.

**실무 선택 기준**
* 외부 모바일·글로벌 브라우저와 맞닿는 **CDN 및 최전방 L7 엣지 게이트웨이**에는 HTTP/3(QUIC)와 HTTP/2를 함께 활성화하여 첫 화면 로딩 지연(LCP)과 망 전환 끊김을 줄입니다.
* 반면 패킷 손실이 `0%`에 수렴하고 연결이 고정된 **동일 데이터센터 내부 마이크로서비스 간 통신(East-West 트래픽)**에서는 CPU 효율이 뛰어나고 성숙한 **HTTP/2 over TCP(예: gRPC)**가 여전히 실무 표준입니다.

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`RWND` · `CWND` · BDP** | 비행 한도는 `min(CWND, RWND)`로 결정되며, 파이프 포화를 위해 `BDP = Bandwidth × RTT`만큼 창이 열려야 합니다 | Window Scale 미협상 시 `64KiB / RTT` 고정, `tcp_rmem` 과다 확장 시 수만 유휴 소켓 메모리 고갈이 발생합니다 | 저지연 API 소켓은 `TCP_NODELAY`로 Nagle+Delayed ACK `~40ms` 지연을 차단하고, 장거리 엣지는 엣지 PoP 조기 종단을 적용합니다 |
| **CUBIC vs BBR** | CUBIC은 패킷 손실 시 `CWND`를 `30%` 삭감하고, BBR은 `BtlBw`·`RTprop` 측정치로 Pacing을 조율합니다 | 고 `RTT`·무선 구간 `0.1~1%` 단순 노이즈에도 CUBIC은 처리량이 폭락하며 Bufferbloat를 유발합니다 | 외부 CDN·엣지 리눅스 노드는 `bbr + fq`를 적용하고, 손실 없는 사내 DC 유선망은 CUBIC 기본값을 유지합니다 |
| **HTTP/2 over TCP** | 단일 TCP 위 바이너리 프레임 인터리빙과 HPACK 헤더 압축으로 애플리케이션 HOL을 제거합니다 | 단일 TCP `Seq` 순서 보장 때문에 패킷 `1개` 유실 시 무관한 모든 스트림이 커널 버퍼에서 정지합니다 | 데이터센터 내부 East-West(gRPC)에 적합하며, Server Push 대신 `103 Early Hints`를 사용합니다 |
| **HTTP/3 (QUIC)** | UDP 위 유저 공간 암호화·스트림별 독립 재전송·QPACK·`CID` 망 전환·`1-RTT`/`0-RTT` 통합을 제공합니다 | 커널 `TSO`/`LRO` 오프로딩 부재로 TCP/TLS 대비 서버 CPU를 `1.5~2배` 소모하며 `UDP 443` 차단 망이 존재합니다 | 최전방 엣지·모바일 접점에 배포하되 `Alt-Svc` 기반 HTTP/2 이중 스택 폴백을 유지하고 `0-RTT`는 멱등 요청에만 제한합니다 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `10Gbps` 회선과 여유로운 CPU 환경에서도 대륙 간 단일 TCP 전송 속도가 수 `Mbps`에 묶이는 이유는 무엇입니까?**
>   **A.** 단일 TCP 연결의 비행 데이터는 `min(CWND, RWND)`를 넘지 못하기 때문입니다. 장거리(`RTT ~180ms`) 구간에서는 `BDP`가 수십 `MB`에 달하는데 수신 버퍼(`SO_RCVBUF`/`RWND`)나 Window Scale이 부족하거나, CUBIC 같은 손실 기반 혼잡 제어가 `0.1~1%` 수준의 비혼잡 노이즈 손실을 포화로 오판해 `CWND`를 반복 삭감(`~0.9Mbps` 수준 붕괴)하기 때문입니다. 엣지 PoP 종단과 BBR 전환, 적정 `tcp_rmem` 튜닝으로 완화합니다.
> * **Q. HTTP/2는 멀티플렉싱을 지원하는데 왜 손실률 `2%` 이상인 무선망에서 HTTP/1.1보다 느려질 수 있습니까?**
>   **A.** HTTP/2는 애플리케이션 HOL을 해결했지만 모든 스트림 프레임을 **단일 TCP 소켓**에 태우기 때문입니다. 커널 TCP 스택은 스트림 구분 없이 연속 `Seq` 순서만 보장하므로, `Stream 1` 패킷 1개가 유실되면 이미 도착한 `Stream 3, 5` 패킷까지 커널 수신 버퍼에 갇히는 **전송 계층 HOL Blocking**이 발생하여 연결 6개를 병렬로 열던 HTTP/1.1보다 오히려 전체 대기가 길어집니다.
> * **Q. QUIC을 데이터센터 내부 마이크로서비스 간 gRPC 통신에도 기본 적용하지 않는 이유는 무엇입니까?**
>   **A.** 데이터센터 내부(East-West)는 패킷 손실률이 `0%`에 수렴하고 4-튜플이 고정되어 있어 QUIC의 스트림 격리 복구와 Connection ID 마이그레이션 이점이 거의 없습니다. 반면 유저 공간 암호화·패킷 추적에 따른 `1.5~2배`의 추가 CPU 비용은 고스란히 부담해야 하므로, 내부 망에서는 NIC 하드웨어 오프로딩(`TSO`/`LRO`)을 활용하는 **HTTP/2 over TCP**가 비용 대비 효율이 높습니다.

---

## 구획 2. L4 vs L7 로드밸런싱과 제로카피 HTTP/1.1 상태 머신 파서 (`2.6 → 4.2`)

<a id="l4-vs-l7-load-balancing-stateful"></a>
### `2.6` [Bridge 1] L4(DSR/Maglev 해싱) vs L7 프록시 절단선과 Stateful 연결(WebSocket/gRPC) 수평 확장

로드밸런서(LB)를 앞에 두면 파드를 10대로 오토스케일링했을 때 트래픽이 알아서 고르게 퍼지고 보안도 안전해질 것이라 믿기 쉽습니다. 그러나 LB가 패킷만 넘기는지(L4) 메시지를 뜯어보는지(L7)를 구분하지 못한 채 HTTP/2(gRPC)나 WebSocket을 배포하면 2대만 CPU `100%`로 장애를 겪는 등 스케일아웃이 무력화되며, 정상 프록시와 백엔드 서버의 HTTP/1.1 파서 차이를 방치하면 인증을 우회해 타 사용자의 요청과 세션을 탈취하는 치명적인 보안 사고가 발생합니다.

| 비교 축 | L4 로드밸런서 (예: AWS NLB, Linux IPVS, Maglev) | L7 로드밸런서 / 리버스 프록시 (예: AWS ALB, Envoy, Nginx) |
| :--- | :--- | :--- |
| **동작 계층 및 가시성** | 전송 계층입니다 (`IP + Port` 튜플 및 `SYN`/`FIN` 플래그만 확인하며 페이로드는 미해독합니다) | 애플리케이션 계층입니다 (**TLS 종단 후 HTTP 헤더·경로·쿠키·gRPC 프레임까지 파싱**합니다) |
| **TCP 연결 구조** | 클라이언트 ↔ 백엔드 간 **단일 논리 TCP 흐름**을 패스스루합니다 | **2개의 분리된 TCP 연결**을 유지합니다 (`클라이언트 ↔ LB` 종단 후 `LB ↔ 백엔드` 커넥션 풀을 재사용합니다) |
| **특수 최적화 / 기능** | **DSR(Direct Server Return)**으로 인바운드만 LB를 거치고 대용량 응답은 백엔드가 직접 반환 가능하며, **Maglev 일관 해싱**으로 상태 비저장 패킷 분산을 수행합니다 | 경로 기반 라우팅(`/api` vs `/static`), 카나리 가중치 분산, WAF·Rate Limiting 통합을 제공합니다 |
| **처리 비용 및 한계** | 초저지연·초고대역폭을 처리하지만, **연결 내부의 개별 요청 수는 전혀 알지 못합니다** | 복호화 및 문자열 파싱 CPU 비용이 발생하며, 프록시↔백엔드 간 파서 불일치 위험이 존재합니다 |

L4 계층의 **Maglev 일관 해싱**은 백엔드 서버 대수가 변해도 고정 크기 순열 룩업 테이블을 통해 기존 5-튜플 연결의 매핑 변동을 최소화하므로, 별도의 대규모 연결 상태 테이블을 동기화하지 않고도 다중 L4 노드 간 일관된 패킷 라우팅과 DSR(Direct Server Return) 구성을 유지할 수 있습니다. 하지만 바로 그 **연결 단위 고정성** 때문에 실무 프로덕션에서는 다음 두 가지 확장 경계 현상을 반드시 통제해야 합니다.

1. **L4 LB 위의 HTTP/2(gRPC) 불균형 함정:**
   Kubernetes의 기본 `Service (ClusterIP)`(기본 `kube-proxy` iptables/IPVS)와 클라우드 L4 LB는 요청 단위가 아니라 **새 TCP 연결이 맺어지는 순간(`SYN`)에만 백엔드를 배정**합니다. 만약 API 게이트웨이 파드 2개가 주문 서비스(gRPC/HTTP/2) 파드 2개와 각각 단일 영구 TCP 연결을 맺어 초당 1만 건의 RPC를 멀티플렉싱하고 있는 상태에서, 부하 급증으로 주문 파드가 2개에서 10개로 스케일아웃되었다고 가정해 보겠습니다. 기존 TCP 연결 2개는 끊기지 않으므로 **새로 뜬 8개의 파드에는 트래픽이 단 `1건`도 가지 않고 기존 2개 파드가 그대로 과부하로 사망**합니다.
   * **해법:** gRPC/HTTP/2 내부 통신에는 프레임을 뜯어 요청 단위로 분산하는 **L7 프록시(Envoy 등 서비스 메시)나 클라이언트 사이드 로드밸런싱(Headless Service DNS 조회)**을 쓰거나, 서버 측에 `MAX_CONNECTION_AGE`(예: 5분마다 강제로 `GOAWAY` 프레임을 보내 재연결 유도)를 설정해 새 파드로 연결이 재분배되게 만들어야 합니다.
2. **Stateful 장기 연결(WebSocket / SSE) 배포 시 재연결 폭풍:**
   인스턴스당 수만 개의 WebSocket 연결을 물고 있는 서버를 롤링 배포할 때 프로세스를 즉시 내리면 수만 클라이언트가 같은 초에 재연결을 시도하며 L7 LB와 인증 DB를 동시에 타격합니다(**Thundering Herd**). 종료 시그널 수신 시 새 연결 유입만 차단한 뒤 기존 소켓들에는 수십 초에 걸쳐 무작위 지연(Jitter)을 섞은 종료 프레임(`1001 Going Away`)을 순차 발송하는 **Connection Draining**이 필수입니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 대규모 미디어 스트리밍·게임 UDP/TCP 서버처럼 연결당 대역폭이 크고 프로토콜이 독자적인 경우 **L4 LB(필요시 DSR 결합)**를 앞단에 둡니다. 일반 REST·GraphQL·gRPC 마이크로서비스는 외부 경계에 **L4(고정 IP/초기 분산) → L7 인그레스(TLS 종단·경로 라우팅·HTTP/2 업스트림)** 2계층 토폴로지를 배치하는 것이 표준입니다.
* **면접·실무 함정 (`X-Forwarded-For` 스푸핑):** L7 LB를 거치면 백엔드 소켓에 찍히는 원격 IP는 클라이언트가 아니라 **LB의 내부 사설 IP**로 바뀝니다. 실제 클라이언트 IP로 Rate Limiting이나 감사 로그를 남기려고 `X-Forwarded-For` 헤더의 **맨 왼쪽(첫 번째) 값을 검증 없이 신뢰하면 공격자가 요청에 가짜 `X-Forwarded-For: 1.2.3.4` 헤더를 직접 심어 보내 IP 차단을 손쉽게 우회**합니다. 반드시 자신이 통제하는 신뢰 프록시 홉 수(`trust proxy` 설정)만큼 **오른쪽 끝에서부터 역산한 IP**만 채택해야 합니다.

<a id="http11-framing-and-request-smuggling"></a>
### `3.4` HTTP/1.1 바이트 스트림 경계 모호성(`Content-Length` vs `Transfer-Encoding`)과 Request Smuggling(`CL.TE`/`TE.CL`)

L7 리버스 프록시는 외부 TLS 연결을 종단한 뒤 내부 백엔드와 **하나의 `Keep-Alive` HTTP/1.1 소켓을 커넥션 풀로 재사용해 여러 사용자의 요청을 연달아 전달**합니다. 문제는 HTTP/1.1(RFC 9112)이 바이너리 길이 프레임이 아닌 텍스트 줄바꿈 기반 프로토콜이며, 메시지 바디의 끝을 알리는 헤더가 두 가지(`Content-Length` 바이트 길이 지정 vs `Transfer-Encoding: chunked` 청크 끝 `0\r\n\r\n` 지정)나 공존한다는 점입니다.

프록시 파서와 백엔드 파서가 비표준 헤더를 해석하는 규칙이 미세하게 다르면 **HTTP Request Smuggling(요청 밀수)** 취약점이 열립니다.

* **`CL.TE` (앞단 `Content-Length` 우선 · 뒷단 `Transfer-Encoding` 우선):**
  공격자가 `Content-Length`와 `Transfer-Encoding: chunked`를 동시에 넣거나 변형(`Transfer-Encoding: \tchunked` 등)해 전송할 때, **앞단 프록시는 `Content-Length` 기준으로 1개의 정상 요청이라 판단해 그대로 통과시켰는데 뒷단 백엔드 파서는 `Transfer-Encoding`을 우선시해 `0\r\n\r\n`에서 첫 요청을 끊고** 나면, 바디 뒤에 숨겨둔 절반짜리 악성 요청(`POST /admin/transfer ...`)이 백엔드 소켓 입력 버퍼에 그대로 남습니다.
* **`TE.CL` (앞단 `Transfer-Encoding` 우선 · 뒷단 `Content-Length` 우선):**
  반대로 프록시가 `Transfer-Encoding: chunked`를 보고 청크 종결자까지 전체를 정상 전달했으나 백엔드가 난독화된 `TE` 헤더를 무시하고 `Content-Length`만큼만 읽고 요청을 끝내면, 나머지 바이트가 백엔드 소켓 입력 버퍼에 잔류합니다.
* **소켓 오염과 타 사용자 세션 탈취:**
  직후 전혀 무관한 일반 사용자의 정상 요청이 그 재사용 `Keep-Alive` 소켓으로 들어오는 순간, 남아 있던 악성 프리픽스 뒤에 일반 사용자의 세션 쿠키·`Authorization` 헤더가 그대로 이어 붙어 **일반 사용자의 권한으로 공격자의 요청이 실행**됩니다.

트레이드오프 측면에서 L4 LB는 패킷 헤더만 고쳐 넘기므로 이러한 파싱 불일치가 없지만 애플리케이션 라우팅·보안 검사와 요청 단위 분산을 할 수 없습니다. 반면 L7 LB는 세밀한 트래픽 제어를 제공하는 대신 `외부 HTTP/2·3 → 내부 HTTP/1.1` 프로토콜 다운그레이드 과정에서 파서 불일치 공격 표면이 열립니다. 따라서 가장 안전한 현대 구성은 **L7 프록시와 백엔드 서버 구간까지 종단 간 HTTP/2(바이너리 `DATA` 프레임 길이 고정으로 `CL`/`TE` 모호성 자체가 존재하지 않음)로 연결**하거나, HTTP/1.1을 유지해야 하는 경계에서 프록시와 백엔드 모두 모호한 헤더를 엄격히 차단(Strict Parsing)하고 소켓을 즉시 닫는 것입니다.

<a id="rust-zerocopy-http11-parser"></a>
### `4.2` `&[u8]` 제로카피 슬라이스 기반 RFC 9112 엄격 HTTP/1.1 상태 머신 파서 구현(이중 CL·CL+TE 즉시 거부)

L7 프록시나 고성능 HTTP 게이트웨이의 파싱 경계에서는 불신 입력을 문자열 객체(`String`)로 복사·할당하지 않고 원시 소켓 버퍼(`&'a [u8]`) 위에서 직접 상태를 전이시켜야 CPU와 메모리 할당기(Allocator) 부하를 피할 수 있습니다. 동시에 헤더 이름 뒤 공백(`Content-Length : 42`), 단독 개행(`\n` without `\r`), **중복 `Content-Length`**, **`Content-Length`와 `Transfer-Encoding` 동시 존재(`CL + TE`)**를 발견하는 즉시 파싱을 중단하고 `400 Bad Request` + `Connection: close`로 소켓 재사용 자체를 끊어야 합니다.

아래 Rust 구현은 힙 할당 없이 입력 바이트 슬라이스(`&'a [u8]`)의 오프셋만 추적하는 제로카피 상태 머신 파서(`StrictHttp1Parser`)입니다. 부분 수신(`Incomplete`) 상태에서도 바이트 인덱스 스팬(`Span`)만 유지하여 증분 파싱이 안전하게 이어지며, RFC 9112 §6.3의 모든 프레이밍 모호성을 컴파일 타임 수명 보장 위에서 즉시 거부합니다.

```rust
#![forbid(unsafe_code)]

/// RFC 9112 기반 HTTP/1.1 메시지 바디 프레이밍 판정 결과입니다.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FramingMode {
    None,
    ContentLength(usize),
    Chunked,
}

/// Request Smuggling 벡터 및 비표준 문법을 차단하기 위한 엄격 파서 오류입니다.
/// 모든 오류는 프록시-백엔드 Keep-Alive 소켓 오염을 막기 위해 400 + Connection: close 대상입니다.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ParseError {
    MalformedRequestLine,
    MalformedHeaderLine,
    BareLineFeed,
    HeaderWhitespaceBeforeColon,
    EmptyHeaderName,
    DuplicateContentLength,
    ConflictingClAndTe,
    InvalidTransferEncoding,
    InvalidContentLengthValue,
    TooManyHeaders,
}

/// 부분 수신(Incomplete)과 완전한 헤더 경계(Complete)를 구분하는 파싱 결과입니다.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ParseStatus<'a> {
    Incomplete,
    Complete(ParsedRequestHead<'a>),
}

/// 힙 할당 없이 입력 버퍼(`&'a [u8]`)를 직접 참조하는 제로카피 요청 헤더 뷰입니다.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ParsedRequestHead<'a> {
    pub method: &'a [u8],
    pub target: &'a [u8],
    pub version: &'a [u8],
    pub framing: FramingMode,
    pub header_count: usize,
    pub head_len: usize, // \r\n\r\n 직후 바디 시작 오프셋
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum State {
    RequestLine,
    Headers,
    Done,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Span {
    start: usize,
    end: usize,
}

impl Span {
    fn slice<'a>(self, buf: &'a [u8]) -> &'a [u8] {
        &buf[self.start..self.end]
    }
}

const MAX_HEADERS: usize = 128;

/// `&[u8]` 바이트 스트림 위에서 RFC 9112 §6.3 모호성을 거부하는 상태 머신 파서입니다.
pub struct StrictHttp1Parser {
    state: State,
    pos: usize,
    method: Span,
    target: Span,
    version: Span,
    header_count: usize,
    content_length: Option<usize>,
    has_transfer_encoding: bool,
    final_is_chunked: bool,
}

impl StrictHttp1Parser {
    pub fn new() -> Self {
        let empty = Span { start: 0, end: 0 };
        Self {
            state: State::RequestLine,
            pos: 0,
            method: empty,
            target: empty,
            version: empty,
            header_count: 0,
            content_length: None,
            has_transfer_encoding: false,
            final_is_chunked: false,
        }
    }

    pub fn parse<'a>(&mut self, buf: &'a [u8]) -> Result<ParseStatus<'a>, ParseError> {
        loop {
            match self.state {
                State::RequestLine => {
                    let line_start = self.pos;
                    let Some(line) = next_crlf_line(buf, &mut self.pos)? else {
                        return Ok(ParseStatus::Incomplete);
                    };
                    let (m, t, v) = parse_request_line_spans(line, line_start)?;
                    self.method = m;
                    self.target = t;
                    self.version = v;
                    self.state = State::Headers;
                }
                State::Headers => {
                    let Some(line) = next_crlf_line(buf, &mut self.pos)? else {
                        return Ok(ParseStatus::Incomplete);
                    };
                    if line.is_empty() {
                        // 빈 줄(\r\n) 도달: 헤더 블록 종결 및 최종 프레이밍 판정 단계로 전이
                        self.state = State::Done;
                        continue;
                    }
                    self.header_count += 1;
                    if self.header_count > MAX_HEADERS {
                        return Err(ParseError::TooManyHeaders);
                    }
                    self.process_header_line(line)?;
                }
                State::Done => {
                    let framing = self.resolve_framing()?;
                    return Ok(ParseStatus::Complete(ParsedRequestHead {
                        method: self.method.slice(buf),
                        target: self.target.slice(buf),
                        version: self.version.slice(buf),
                        framing,
                        header_count: self.header_count,
                        head_len: self.pos,
                    }));
                }
            }
        }
    }

    fn process_header_line(&mut self, line: &[u8]) -> Result<(), ParseError> {
        let Some(colon) = line.iter().position(|&b| b == b':') else {
            return Err(ParseError::MalformedHeaderLine);
        };
        let name = &line[..colon];
        let raw_value = trim_ows(&line[colon + 1..]);

        // 1. 헤더 이름 공백("Content-Length : 42") 및 obs-fold(선행 공백) 즉시 거부
        if name.is_empty() {
            return Err(ParseError::EmptyHeaderName);
        }
        if name.iter().any(|&b| b == b' ' || b == b'\t') {
            return Err(ParseError::HeaderWhitespaceBeforeColon);
        }

        if name.eq_ignore_ascii_case(b"content-length") {
            let parsed = parse_strict_decimal(raw_value)?;
            // 2. 이중 Content-Length 헤더는 값이 동일하더라도 스머글링 방지를 위해 즉시 거부
            if self.content_length.is_some() {
                return Err(ParseError::DuplicateContentLength);
            }
            self.content_length = Some(parsed);
        } else if name.eq_ignore_ascii_case(b"transfer-encoding") {
            self.has_transfer_encoding = true;
            let mut last_coding: &[u8] = b"";
            for part in raw_value.split(|&b| b == b',') {
                let coding = trim_ows(part);
                if coding.is_empty() {
                    return Err(ParseError::InvalidTransferEncoding);
                }
                last_coding = coding;
            }
            self.final_is_chunked = last_coding.eq_ignore_ascii_case(b"chunked");
        }
        Ok(())
    }

    fn resolve_framing(&self) -> Result<FramingMode, ParseError> {
        // 3. 핵심 방어선(RFC 9112 §6.3): CL과 TE 공존 시 어느 한쪽을 임의로 고르지 않고 즉시 거부
        if self.has_transfer_encoding && self.content_length.is_some() {
            return Err(ParseError::ConflictingClAndTe);
        }
        if self.has_transfer_encoding {
            if !self.final_is_chunked {
                return Err(ParseError::InvalidTransferEncoding);
            }
            return Ok(FramingMode::Chunked);
        }
        if let Some(len) = self.content_length {
            return Ok(FramingMode::ContentLength(len));
        }
        Ok(FramingMode::None)
    }
}

impl Default for StrictHttp1Parser {
    fn default() -> Self {
        Self::new()
    }
}

/// CR 없이 단독으로 등장한 LF(\n)를 차단하면서 \r\n 경계까지 제로카피 슬라이스를 반환합니다.
fn next_crlf_line<'a>(buf: &'a [u8], pos: &mut usize) -> Result<Option<&'a [u8]>, ParseError> {
    if *pos >= buf.len() {
        return Ok(None);
    }
    let slice = &buf[*pos..];
    for (idx, &byte) in slice.iter().enumerate() {
        if byte == b'\n' {
            if idx == 0 || slice[idx - 1] != b'\r' {
                return Err(ParseError::BareLineFeed);
            }
            let line = &slice[..idx - 1];
            *pos += idx + 1;
            return Ok(Some(line));
        }
    }
    Ok(None)
}

fn parse_request_line_spans(line: &[u8], base: usize) -> Result<(Span, Span, Span), ParseError> {
    let mut parts = line.split(|&b| b == b' ');
    let m = parts
        .next()
        .filter(|s| !s.is_empty())
        .ok_or(ParseError::MalformedRequestLine)?;
    let t = parts
        .next()
        .filter(|s| !s.is_empty())
        .ok_or(ParseError::MalformedRequestLine)?;
    let v = parts
        .next()
        .filter(|&s| s == b"HTTP/1.1" || s == b"HTTP/1.0")
        .ok_or(ParseError::MalformedRequestLine)?;
    if parts.next().is_some() {
        return Err(ParseError::MalformedRequestLine);
    }
    let m_start = base;
    let m_end = m_start + m.len();
    let t_start = m_end + 1;
    let t_end = t_start + t.len();
    let v_start = t_end + 1;
    let v_end = v_start + v.len();
    Ok((
        Span { start: m_start, end: m_end },
        Span { start: t_start, end: t_end },
        Span { start: v_start, end: v_end },
    ))
}

fn trim_ows(bytes: &[u8]) -> &[u8] {
    let is_ows = |b: &u8| *b == b' ' || *b == b'\t';
    let start = bytes.iter().position(|b| !is_ows(b)).unwrap_or(bytes.len());
    let end = bytes.iter().rposition(|b| !is_ows(b)).map_or(start, |i| i + 1);
    &bytes[start..end]
}

fn parse_strict_decimal(bytes: &[u8]) -> Result<usize, ParseError> {
    if bytes.is_empty() || !bytes.iter().all(|b| b.is_ascii_digit()) {
        return Err(ParseError::InvalidContentLengthValue);
    }
    let mut acc: usize = 0;
    for &b in bytes {
        acc = acc
            .checked_mul(10)
            .and_then(|v| v.checked_add((b - b'0') as usize))
            .ok_or(ParseError::InvalidContentLengthValue)?;
    }
    Ok(acc)
}
```

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **L4 LB (DSR / Maglev)** | `SYN` 시점 5-튜플 기반 패스스루 및 Maglev 일관 해싱으로 백엔드를 배정합니다 | HTTP/2·gRPC 영구 연결 유지 중 파드를 스케일아웃해도 신규 파드에 트래픽이 `0건`입니다 | 내부 RPC는 L7 Envoy 메시, Headless DNS 클라이언트 분산, 또는 `MAX_CONNECTION_AGE`(`GOAWAY`)를 적용합니다 |
| **L7 프록시 & `XFF`** | TLS 종단 후 HTTP/gRPC를 파싱하며 백엔드와 별도 커넥션 풀을 유지합니다 | `X-Forwarded-For` 맨 왼쪽 값을 신뢰하면 위조 헤더로 IP Rate Limiting을 우회합니다 | `trust proxy`로 설정한 신뢰 프록시 홉 수만큼 **오른쪽 끝에서 역산한 IP**만 채택합니다 |
| **Stateful 장기 연결** | WebSocket/SSE는 서버 프로세스 메모리에 수만 개 소켓 상태를 점유합니다 | 롤링 배포 시 프로세스를 즉시 종료하면 수만 클라이언트가 동시 재연결해 LB·DB가 마비됩니다 | 신규 연결 차단 후 Jitter를 섞어 `1001 Going Away`를 순차 송신하는 **Connection Draining**을 수행합니다 |
| **HTTP Request Smuggling** | 프록시↔백엔드 `Keep-Alive` 소켓 재사용 중 `CL`·`TE` 해석 차이(`CL.TE`/`TE.CL`)가 악용됩니다 | 잔류 악성 프리픽스 뒤에 타 사용자의 요청과 세션 쿠키가 이어 붙어 권한이 탈취됩니다 | 프록시↔백엔드 구간을 **HTTP/2**로 전환하거나 RFC 9112 §6.3 엄격 파서(`400` + `Connection: close`)를 강제합니다 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Kubernetes 환경에서 gRPC 서비스 파드를 2대에서 10대로 늘렸는데도 기존 2대만 CPU `100%`로 장애가 나는 원인은 무엇입니까?**
>   **A.** Kubernetes 기본 `Service(ClusterIP)`가 L4 계층에서 새 TCP 연결(`SYN`) 시점에만 백엔드를 배정하기 때문입니다. gRPC는 단일 영구 TCP 연결 위에 수많은 RPC를 HTTP/2 스트림으로 멀티플렉싱하므로 기존 연결이 끊기지 않는 한 새 파드로 트래픽이 이동하지 않습니다. L7 서비스 메시(Envoy), 클라이언트 사이드 로드밸런싱, 또는 서버의 `MAX_CONNECTION_AGE`(`GOAWAY` 재연결 유도)로 해결합니다.
> * **Q. L7 프록시와 백엔드 사이에서 `Content-Length`와 `Transfer-Encoding`이 함께 올 때 왜 한쪽을 우선 선택하지 말고 즉시 연결을 끊어야 합니까?**
>   **A.** 앞단 프록시와 뒷단 백엔드의 파서가 서로 다른 우선순위나 공백 허용 규칙을 적용할 경우 `CL.TE` 또는 `TE.CL` 비대칭이 발생하여, 바디 뒤에 숨겨진 바이트가 재사용 `Keep-Alive` 소켓에 잔류해 다음 사용자의 요청을 오염시키기 때문입니다. RFC 9112 §6.3에 따라 모호한 요청은 즉시 `400 Bad Request`와 `Connection: close`로 소켓 자체를 폐기해야 합니다.
> * **Q. HTTP/1.1 엄격 파서를 Rust의 `&[u8]` 제로카피 슬라이스로 구현할 때 얻는 실무적 이점은 무엇입니까?**
>   **A.** 불신 네트워크 바이트를 `String`으로 디코딩·복사하지 않고 원본 버퍼의 오프셋 뷰(`&'a [u8]`)로만 헤더를 검증하므로 파싱 경로의 힙 할당과 GC 압력을 제거할 수 있습니다. 또한 UTF-8 유효성 강제 전 바이트 수준에서 `Content-Length : 42`, 단독 `\n`, 이중 `CL`, `CL+TE` 공존 같은 비표준 바이트 패턴을 정확히 차단하며 수명(`'a`) 검사로 버퍼 해제 후 참조(UAF)를 컴파일 타임에 방지합니다.

---

# Part 2. 고성능 RPC 직렬화·FFI 절단선과 커넥션 풀 · Tail Latency 제어

## 구획 3. 고성능 RPC 프레이밍과 직렬화 · 프로세스/FFI 경계 병목 진단 (`4.8 → 6.0`)

이 구획은 앞선 전송 계층(TCP · HTTP/2 · QUIC) 위에서 서비스 간 메시지를 주고받는 **애플리케이션 직렬화, 스트림 프레이밍, 프로세스 경계(FFI · IPC · 네트워크 RPC) 절단선**을 `Rust`(`edition 2021`) 기준으로 해부합니다.

---

<a id="binary-serialization-tlv-vs-zerocopy"></a>
### `4.8` [Bridge 2] 스키마 진화(Protobuf TLV Varint) vs Zero-Copy 버퍼(FlatBuffers/Cap'n Proto 오프셋 테이블) 원리

> **선행 기저:** 하드웨어 메모리 정렬과 캐시 라인(`64B`)은 데이터 접근 지연의 물리적 바닥을 결정하며, 텍스트 기반 JSON 파싱은 매 요청마다 키 문자열 비교, 십진수 ASCII 파싱, 다수의 힙 객체 할당을 유발합니다. 이 절은 바이트 직렬화 포맷이 **전송 크기·스키마 진화 유연성**과 **역직렬화 CPU/메모리 비용** 사이에서 어떤 구조적 트레이드오프를 선택하는지 두 가지 대표 패러다임으로 대비합니다.

고성능 내부 RPC에서 JSON 대신 바이너리 포맷을 채택하는 이유는 단순한 페이로드 압축을 넘어 **파싱 CPU 비용과 GC/할당기 부하를 제거**하기 위함입니다. 바이너리 직렬화는 크게 **순차 디코딩 기반 TLV(Protobuf)** 계열과 **메모리 레이아웃 직접 매핑 기반 Zero-Copy(FlatBuffers · Cap'n Proto · `rkyv`)** 계열로 갈립니다.

1. **Protobuf TLV(Tag-Length-Value) + LEB128 Varint + ZigZag:**
   * **태그 기반 식별과 스키마 진화:** JSON처럼 `"user_id"` 같은 필드 이름을 매번 전송하지 않고, 1바이트 이상의 정수 태그 `((field_number << 3) | wire_type)`만 기록합니다. 수신 측은 스키마에 없는 신규 `field_number`를 만나더라도 하위 3비트 `wire_type`(`0`: Varint, `1`: 64비트 고정, `2`: 길이 접두 바이트열, `5`: 32비트 고정)만 보고 해당 길이만큼 바이트를 건너뛰어 **전방·후방 호환성**을 유지합니다.
   * **LEB128 Varint 가변 길이 정수:** 각 바이트의 하위 `7비트`에 값을 담고 최상위 비트(`0x80`, MSB)를 연속 플래그로 씁니다. `0 ~ 127`의 작은 정수는 `1B`로 줄어드나 `2^64 - 1`은 최대 `10B`(`ceil(64 / 7)`)까지 늘어납니다.
   * **음수 팽창 함정과 ZigZag 부호화:** 일반 `int32`·`int64`는 음수를 2의 보수로 저장하므로 `-1`조차 상위 비트가 모두 `1`이 되어 항상 **`10B`**를 차지합니다. 음수가 빈번한 필드(`delta`, `balance_change`)에는 `(n << 1) ^ (n >> 63)` 공식으로 부호 비트를 최하위 비트로 옮기는 **ZigZag(`sint32` · `sint64`)**를 지정해야 `-1 → 1`(`1B`), `1 → 2`(`1B`)로 압축됩니다.
   * **구조적 비용:** 와이어 크기가 작고 스키마 확장이 유연하지만, 수신 측은 여전히 바이트를 1바이트씩 순차 스캔해 분기(`0x80` 검사)를 타고 힙 객체(`Vec`, `String`, 언어별 구조체)를 새로 할당해 채워야 하므로 **대용량 메시지에서는 역직렬화 CPU와 힙 할당 비용이 병목**이 됩니다.

2. **Zero-Copy 오프셋 테이블(FlatBuffers · Cap'n Proto):**
   * **와이어 포맷 = 인메모리 레이아웃:** 데이터를 직렬화할 때부터 리틀 엔디언(Little-Endian)과 정렬(Alignment) 규칙에 맞춘 이진 버퍼로 배치합니다. 수신 측은 바이트 배열을 구조체로 풀지(Unpack) 않고, 수신 버퍼 슬라이스 위에서 **오프셋 포인터 산술만으로 필드를 즉시 읽습니다**.
   * **FlatBuffers vtable 메커니즘:** 버퍼 시작(`0..4`)의 `root_offset`이 가리키는 테이블 헤더(`table_start`)에는 해당 테이블의 스키마 메타데이터인 **`vtable`까지의 부호 있는 상대 오프셋(`i32`)**이 들어 있습니다. `k`번째 필드를 읽을 때는 `vtable[k]`에서 필드 오프셋(`u16`)을 조회해 `table_start + field_offset` 위치를 `O(1)`로 바로 역참조합니다. `10MB` 메시지에서 단 하나의 `order_id`만 필요할 때도 나머지 `9.99MB`를 전혀 건드리지 않습니다.
   * **스키마 진화와 검증 비용:** 새 필드는 `vtable` 끝에 추가하며, 구버전 버퍼를 읽을 때 슬롯 범위 밖이거나 오프셋이 `0`이면 기본값을 반환합니다. 단, Varint 압축을 쓰지 않고 정렬 패딩과 오프셋 메타데이터를 포함하므로 원본 크기는 Protobuf보다 커지기 쉽고, **신뢰할 수 없는 외부 바이트열을 그대로 역참조하면 범위 밖 읽기(OOB)나 정렬 위반(UB)이 발생**하므로 반드시 사전 검증기(Verifier)로 모든 오프셋·경계·정렬을 확인한 뒤 읽어야 합니다.

| 비교 축 | JSON (텍스트) | Protobuf (`TLV` + `Varint`) | FlatBuffers (Zero-Copy `vtable`) | Cap'n Proto (고정 오프셋 + 패킹) |
| :--- | :--- | :--- | :--- | :--- |
| **와이어 크기** | 큼 (키 이름·ASCII 문자열 반복) | 작음 (Varint 압축, 태그 오버헤드 최소) | 중간 (정렬 패딩·`vtable` 포함, LZ4 병용 권장) | 중간~큼 (64비트 워드 정렬, 선택적 0-바이트 패킹) |
| **역직렬화 할당·시간** | 높음 (`O(N)` 파싱 + 다수 힙 할당) | 중간 (`O(N)` 순차 Varint 해독 + 객체 할당) | `0` 할당, 단건 필드 `O(1)` 직접 읽기 | `0` 할당, 단건 필드 `O(1)` 직접 읽기 |
| **스키마 진화** | 유연하나 타입 계약 약함 | 필드 번호(`wire_type`) 기반 양방향 호환 | `vtable` 슬롯 추가 기반 양방향 호환 | 필드 번호 순서 추가(삭제 제약 존재) |
| **신뢰 경계 안전성** | 파서 깊이·문자열 길이 상한 필요 | Varint 길이·중첩 깊이 검증 필요 | **사전 Verifier(경계·정렬·순환 오프셋) 필수** | 세그먼트 경계 및 포인터 루프 검증 필수 |

```rust
use std::convert::TryInto;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum WireError {
    UnexpectedEof,
    VarintOverflow,
    UnsupportedWireType(u8),
    InvalidAlignment,
    CorruptOffset,
    OutOfBounds,
}

/// Unsigned LEB128 Varint 인코더: 하위 7비트에 데이터를 담고 MSB(0x80)로 연속 여부를 표시합니다.
pub fn encode_varint_u64(mut value: u64, out: &mut Vec<u8>) {
    while value >= 0x80 {
        out.push(((value as u8) & 0x7F) | 0x80);
        value >>= 7;
    }
    out.push(value as u8);
}

/// Unsigned LEB128 Varint 디코더: 최대 10바이트(64비트)까지만 허용해 무한 시프트·오버플로를 차단합니다.
pub fn decode_varint_u64(buf: &[u8]) -> Result<(u64, &[u8]), WireError> {
    let mut acc: u64 = 0;
    for (idx, &byte) in buf.iter().enumerate() {
        if idx == 10 {
            return Err(WireError::VarintOverflow);
        }
        // 10번째 바이트는 64비트 중 최상위 1비트(0 또는 1)만 유효합니다.
        if idx == 9 && byte > 0x01 {
            return Err(WireError::VarintOverflow);
        }
        acc |= ((byte & 0x7F) as u64) << (idx * 7);
        if (byte & 0x80) == 0 {
            return Ok((acc, &buf[idx + 1..]));
        }
    }
    Err(WireError::UnexpectedEof)
}

/// ZigZag 매핑: 음수(-1 -> 1, -2 -> 3)가 2의 보수 때문에 10바이트로 팽창하는 현상을 방지합니다.
pub fn zigzag_encode_i64(n: i64) -> u64 {
    ((n << 1) ^ (n >> 63)) as u64
}

pub fn zigzag_decode_i64(v: u64) -> i64 {
    ((v >> 1) as i64) ^ (-((v & 1) as i64))
}

/// Protobuf TLV(Tag-Length-Value) 필드 기록 및 미지의 필드 건너뛰기(Forward Compatibility)
pub fn encode_tlv_varint(field_num: u32, raw_varint: u64, out: &mut Vec<u8>) {
    let tag = ((field_num as u64) << 3) | 0; // wire_type = 0 (Varint)
    encode_varint_u64(tag, out);
    encode_varint_u64(raw_varint, out);
}

pub fn skip_unknown_field(wire_type: u8, buf: &[u8]) -> Result<&[u8], WireError> {
    match wire_type {
        0 => {
            let (_, rest) = decode_varint_u64(buf)?;
            Ok(rest)
        }
        1 => buf.get(8..).ok_or(WireError::UnexpectedEof),
        2 => {
            let (len, rest) = decode_varint_u64(buf)?;
            let len_usize = usize::try_from(len).map_err(|_| WireError::OutOfBounds)?;
            rest.get(len_usize..).ok_or(WireError::UnexpectedEof)
        }
        5 => buf.get(4..).ok_or(WireError::UnexpectedEof),
        other => Err(WireError::UnsupportedWireType(other)),
    }
}

/// Zero-Copy 오프셋 테이블(FlatBuffers 방식): [root_offset: u32] -> [vtable_rel: i32 | fields...]
/// 역직렬화 할당 없이 바이트 슬라이스 위에서 O(1) 오프셋 산술로 원하는 필드만 즉시 읽습니다.
pub struct ZeroCopyOrderView<'a> {
    buf: &'a [u8],
    table_start: usize,
    vtable_start: usize,
    vtable_len: usize,
    table_len: usize,
}

impl<'a> ZeroCopyOrderView<'a> {
    pub fn from_bytes(buf: &'a [u8]) -> Result<Self, WireError> {
        if (buf.as_ptr() as usize) % 4 != 0 {
            return Err(WireError::InvalidAlignment);
        }
        let root_off = read_u32_le(buf, 0)? as usize;
        // table_start 위치에는 vtable까지의 부호 있는 역방향 상대 오프셋(i32)이 4바이트로 저장됩니다.
        let vtable_rel = read_i32_le(buf, root_off)?;
        let vtable_start_i64 = (root_off as i64)
            .checked_sub(vtable_rel as i64)
            .ok_or(WireError::CorruptOffset)?;
        if vtable_start_i64 < 4 {
            return Err(WireError::CorruptOffset);
        }
        let vtable_start = vtable_start_i64 as usize;

        let vtable_len = read_u16_le(buf, vtable_start)? as usize;
        let table_len = read_u16_le(buf, vtable_start + 2)? as usize;
        if vtable_len < 4 || vtable_len % 2 != 0 || table_len < 4 {
            return Err(WireError::CorruptOffset);
        }
        if vtable_start.checked_add(vtable_len).filter(|&end| end <= buf.len()).is_none() {
            return Err(WireError::OutOfBounds);
        }
        if root_off.checked_add(table_len).filter(|&end| end <= buf.len()).is_none() {
            return Err(WireError::OutOfBounds);
        }

        Ok(Self {
            buf,
            table_start: root_off,
            vtable_start,
            vtable_len,
            table_len,
        })
    }

    fn field_offset(&self, slot: usize) -> Result<Option<usize>, WireError> {
        let entry_pos = 4 + slot * 2;
        if entry_pos + 2 > self.vtable_len {
            // 구버전 송신자가 만든 버퍼에는 신규 필드가 없으므로 기본값 반환 경로로 보냅니다.
            return Ok(None);
        }
        let rel = read_u16_le(self.buf, self.vtable_start + entry_pos)? as usize;
        if rel == 0 {
            return Ok(None);
        }
        if rel < 4 || rel >= self.table_len {
            return Err(WireError::CorruptOffset);
        }
        Ok(Some(self.table_start + rel))
    }

    pub fn order_id(&self) -> Result<u64, WireError> {
        match self.field_offset(0)? {
            Some(pos) => read_u64_le(self.buf, pos),
            None => Ok(0),
        }
    }

    pub fn amount_cents(&self) -> Result<i64, WireError> {
        match self.field_offset(1)? {
            Some(pos) => Ok(read_u64_le(self.buf, pos)? as i64),
            None => Ok(0),
        }
    }
}

/// 4바이트 정렬된 Zero-Copy 버퍼 생성기 (vtable -> table 순으로 직렬 배치)
pub fn build_zero_copy_order(order_id: Option<u64>, amount_cents: Option<i64>) -> Vec<u8> {
    let mut table_body = Vec::with_capacity(20);
    // [0..4] 자리에는 나중에 vtable 상대 오프셋(table_start - vtable_start)을 채웁니다.
    table_body.extend_from_slice(&0i32.to_le_bytes());

    let slot0_off: u16 = if let Some(id) = order_id {
        while table_body.len() % 8 != 0 {
            table_body.push(0);
        }
        let off = table_body.len() as u16;
        table_body.extend_from_slice(&id.to_le_bytes());
        off
    } else {
        0
    };

    let slot1_off: u16 = if let Some(amt) = amount_cents {
        while table_body.len() % 8 != 0 {
            table_body.push(0);
        }
        let off = table_body.len() as u16;
        table_body.extend_from_slice(&amt.to_le_bytes());
        off
    } else {
        0
    };

    // vtable: [vtable_bytes: u16, table_bytes: u16, slot0: u16, slot1: u16] -> 총 8B
    let vtable_bytes: u16 = 8;
    let table_bytes: u16 = table_body.len() as u16;
    let vtable_start: usize = 4; // root_offset(4B) 바로 뒤에 배치
    let mut out = Vec::with_capacity(4 + 8 + table_body.len());
    let table_start: u32 = (vtable_start + vtable_bytes as usize) as u32;
    out.extend_from_slice(&table_start.to_le_bytes());
    out.extend_from_slice(&vtable_bytes.to_le_bytes());
    out.extend_from_slice(&table_bytes.to_le_bytes());
    out.extend_from_slice(&slot0_off.to_le_bytes());
    out.extend_from_slice(&slot1_off.to_le_bytes());

    let rel = (table_start as i32) - (vtable_start as i32);
    table_body[0..4].copy_from_slice(&rel.to_le_bytes());
    out.extend_from_slice(&table_body);
    out
}

fn read_u16_le(buf: &[u8], off: usize) -> Result<u16, WireError> {
    let bytes: [u8; 2] = buf.get(off..off + 2).ok_or(WireError::OutOfBounds)?.try_into().unwrap();
    Ok(u16::from_le_bytes(bytes))
}

fn read_u32_le(buf: &[u8], off: usize) -> Result<u32, WireError> {
    let bytes: [u8; 4] = buf.get(off..off + 4).ok_or(WireError::OutOfBounds)?.try_into().unwrap();
    Ok(u32::from_le_bytes(bytes))
}

fn read_i32_le(buf: &[u8], off: usize) -> Result<i32, WireError> {
    let bytes: [u8; 4] = buf.get(off..off + 4).ok_or(WireError::OutOfBounds)?.try_into().unwrap();
    Ok(i32::from_le_bytes(bytes))
}

fn read_u64_le(buf: &[u8], off: usize) -> Result<u64, WireError> {
    let bytes: [u8; 8] = buf.get(off..off + 8).ok_or(WireError::OutOfBounds)?.try_into().unwrap();
    Ok(u64::from_le_bytes(bytes))
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 범용 마이크로서비스 간 gRPC API처럼 스키마 진화가 잦고 네트워크 대역폭 절감이 중요하며 메시지 크기가 수백 바이트~수 킬로바이트 수준이면 **Protobuf(TLV + Varint)**가 유지보수와 생태계 면에서 가장 균형 잡혀 있습니다. 반면 인메모리 게임 상태 스냅샷, 시계열/컬럼형 배치, 공유 메모리(`mmap`) 기반 IPC에서 **대용량 배열 중 일부 필드만 지연 없이 조회**해야 할 때는 **FlatBuffers · Cap'n Proto · `rkyv`** 같은 Zero-Copy 포맷이 GC와 할당 병목을 크게 줄입니다.
* **면접·실무 함정 (Protobuf 번호 재사용 및 `sint` 누락):** Protobuf에서 기존 필드를 지운 뒤 같은 번호를 새 타입으로 재사용하면 구버전 클라이언트가 보낸 바이트를 엉뚱한 타입으로 해독해 조용한 데이터 오염이 발생하므로 삭제 번호는 반드시 `reserved`로 잠가야 합니다. 또한 Zero-Copy 버퍼(FlatBuffers)를 외부 네트워크에서 그대로 받아 `unchecked` 접근자를 호출하면 조작된 오프셋 하나로 프로세스가 패닉하거나 임의 메모리를 읽을 수 있으므로 신뢰 경계에서는 반드시 `Verifier` 검증을 선행해야 합니다.

---

<a id="rpc-framing-codec-and-allocation-bomb"></a>
### `5.4` 길이 접두 멀티플렉싱 RPC 프레임 코덱과 Allocation Bomb 상한 방어 구현

TCP 소켓은 메시지의 시작과 끝을 모르는 **연속 바이트 스트림**입니다. 애플리케이션이 100바이트 프레임을 두 번 `write()`하더라도 수신 측 `read()`는 `4바이트`만 먼저 읽거나(단편화), 두 프레임이 하나로 합쳐진 `200바이트`를 한 번에 받을 수 있습니다(병합). 따라서 바이너리 RPC 프로토콜은 바이트 스트림 위에 명확한 **프레임 경계(Framing)**와 동시 요청 다중화를 위한 **스트림 식별자(`stream_id`)**를 얹어야 합니다.

고정 12바이트 헤더(`[magic: 2B][version: 1B][flags: 1B][stream_id: 4B][payload_len: 4B]`)를 사용하는 길이 접두(Length-Prefixed) 멀티플렉싱 코덱은 세 가지 프로덕션 안정성 요건을 동시에 만족해야 합니다.

1. **멀티플렉싱과 제어 플래그(`stream_id` · `flags`):**
   단일 TCP 연결 위에서 여러 RPC 호출이 동시에 진행될 때, 각 프레임 헤더에 고유 `stream_id`를 부여하면 응답 순서를 송신 순서에 묶지 않고 준비된 응답부터 인터리빙해 내려줄 수 있습니다. `flags` 비트는 스트림 종료(`END_STREAM`), 연결 생존 확인(`PING`), 비정상 취소(`RST_STREAM`), 압축 여부(`COMPRESSED`)를 별도 파싱 없이 비트 마스크 1회로 판별합니다.
2. **Allocation Bomb(4바이트 헤더 기반 OOM DoS) 선제 차단:**
   실무에서 가장 치명적인 코덱 결함은 헤더에서 읽은 `payload_len`을 곧바로 신뢰해 `Vec::with_capacity(payload_len)`를 먼저 호출하는 패턴입니다. 공격자가 단 `12바이트` 헤더의 길이 필드에 `0xFFFF_FFFF`(`4 GiB`)를 실어 보내면, 실제 페이로드는 단 1바이트도 보내지 않은 채 서버가 `4 GiB` 힙 할당을 시도하다 즉시 **OOM Killer(`Exit 137`)**로 종료됩니다. 디코더는 본문 도착 여부를 기다리기 전에 헤더 단계에서 `payload_len <= max_frame_len`(예: gRPC 기본 `4 MiB`)을 검사해 초과 시 즉시 연결을 끊어야 합니다.
3. **Zero-Copy 차용 디코딩과 압축 해제 폭탄(Decompression Bomb) 2차 방어:**
   프레임이 완전히 도착했을 때는 페이로드를 새 `Vec<u8>`로 복제하지 않고 수신 버퍼의 `&'a [u8]` 슬라이스를 그대로 빌려 반환(`Frame<'a>`)해야 프레임당 힙 할당이 사라집니다. 아울러 `FLAG_COMPRESSED`가 켜진 프레임은 와이어 길이가 `4 MiB` 이내라도 압축 해제 후 수 기가바이트로 부풀 수 있으므로, 압축 해제 단계에서도 반드시 별도의 `max_decompressed_len` 상한 스트리밍 디코더를 적용해야 합니다.

```rust
use std::convert::TryInto;

pub const FRAME_MAGIC: [u8; 2] = [0x52, 0x50]; // "RP"
pub const FRAME_VERSION: u8 = 1;
pub const HEADER_LEN: usize = 12;

pub const FLAG_END_STREAM: u8 = 0x01;
pub const FLAG_PING: u8 = 0x02;
pub const FLAG_RST_STREAM: u8 = 0x04;
pub const FLAG_COMPRESSED: u8 = 0x08;
const KNOWN_FLAGS_MASK: u8 = FLAG_END_STREAM | FLAG_PING | FLAG_RST_STREAM | FLAG_COMPRESSED;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Frame<'a> {
    pub flags: u8,
    pub stream_id: u32,
    pub payload: &'a [u8],
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CodecError {
    InvalidMagic,
    UnsupportedVersion(u8),
    ReservedFlags(u8),
    FrameTooLarge { declared: usize, max: usize },
    LengthOverflow,
}

/// 길이 접두 멀티플렉싱 RPC 프레임 제로카피 디코더.
/// 헤더(12B)의 payload_len만 먼저 검사해 Allocation Bomb(예: 4GiB 길이 위조)을
/// 본문 수신·할당 전에 즉시 차단하고, 완성된 프레임은 버퍼를 복사 없이 빌려(&'a [u8]) 반환합니다.
pub fn decode_frame<'a>(
    buf: &'a [u8],
    max_frame_len: usize,
) -> Result<Option<(Frame<'a>, &'a [u8])>, CodecError> {
    if buf.len() < HEADER_LEN {
        return Ok(None);
    }
    if buf[0..2] != FRAME_MAGIC {
        return Err(CodecError::InvalidMagic);
    }
    let version = buf[2];
    if version != FRAME_VERSION {
        return Err(CodecError::UnsupportedVersion(version));
    }
    let flags = buf[3];
    if (flags & !KNOWN_FLAGS_MASK) != 0 {
        return Err(CodecError::ReservedFlags(flags));
    }

    let stream_id = u32::from_be_bytes(buf[4..8].try_into().unwrap());
    let payload_len = u32::from_be_bytes(buf[8..12].try_into().unwrap()) as usize;

    // Allocation Bomb 방어: 버퍼에 나머지 바이트가 다 도착했는지와 무관하게 상한 초과 시 즉시 거절합니다.
    if payload_len > max_frame_len {
        return Err(CodecError::FrameTooLarge {
            declared: payload_len,
            max: max_frame_len,
        });
    }

    let total_len = HEADER_LEN
        .checked_add(payload_len)
        .ok_or(CodecError::LengthOverflow)?;
    if buf.len() < total_len {
        return Ok(None);
    }

    let payload = &buf[HEADER_LEN..total_len];
    let rest = &buf[total_len..];
    Ok(Some((
        Frame {
            flags,
            stream_id,
            payload,
        },
        rest,
    )))
}

/// 호출자가 재사용하는 출력 버퍼에 프레임을 직렬화해 송신 측 힙 할당도 억제합니다.
pub fn encode_frame(
    frame: Frame<'_>,
    max_frame_len: usize,
    out: &mut Vec<u8>,
) -> Result<(), CodecError> {
    if frame.payload.len() > max_frame_len {
        return Err(CodecError::FrameTooLarge {
            declared: frame.payload.len(),
            max: max_frame_len,
        });
    }
    if (frame.flags & !KNOWN_FLAGS_MASK) != 0 {
        return Err(CodecError::ReservedFlags(frame.flags));
    }
    let payload_len_u32 =
        u32::try_from(frame.payload.len()).map_err(|_| CodecError::LengthOverflow)?;

    out.reserve(HEADER_LEN + frame.payload.len());
    out.extend_from_slice(&FRAME_MAGIC);
    out.push(FRAME_VERSION);
    out.push(frame.flags);
    out.extend_from_slice(&frame.stream_id.to_be_bytes());
    out.extend_from_slice(&payload_len_u32.to_be_bytes());
    out.extend_from_slice(frame.payload);
    Ok(())
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 내부 RPC 서버는 `max_frame_len`을 서비스 특성에 맞는 보수적 상한(보통 `4 MiB ~ 16 MiB`)으로 제한하고, 커넥션 수신 버퍼 역시 단일 최대 프레임 크기 이상 무제한 확장되지 않도록 읽기 타임아웃과 워터마크 기반 백프레셔를 함께 묶어야 합니다.
* **면접·실무 함정 (`Vec::drain`의 `O(N^2)` 이동 비용):** `decode_frame`으로 한 프레임을 소비할 때마다 남은 바이트(`rest`)를 매번 `buf.drain(..consumed)`로 앞당기면, 100개의 작은 프레임이 한 번에 도착했을 때 메모리 복사가 `O(N^2)`로 반복됩니다. 실무에서는 커서(`read_pos`)를 전진시키면서 루프로 가능한 프레임을 모두 꺼낸 뒤, 더 읽을 데이터가 필요할 때만 남은 꼬리 바이트를 버퍼 앞쪽으로 `copy_within` 한 번으로 당기는 링/커서 버퍼 패턴을 사용합니다.

---

<a id="ffi-ipc-rpc-architecture-cutline"></a>
### `6.0` 아키텍처 절단선 정량 진단: FFI(C ABI / CGO / PyO3 경계 마샬링 비용) vs 로컬 IPC vs 네트워크 RPC 손익분기

시스템 성능 병목을 해결하기 위해 Rust/C++ 코어를 도입하거나 마이크로서비스를 분리할 때, 많은 팀이 **"연산 자체의 시간"**만 계산하고 **"경계를 건너는 왕복 비용과 장애 전파 범위"**를 빠뜨립니다. 이 절은 동일 프로세스 내 **FFI**, 동일 호스트 내 **로컬 IPC**, 네트워크 너머 **분산 RPC** 중 어디에 아키텍처 절단선을 그어야 하는지 정량 지표로 판단하는 기준을 세웁니다.

**경계 유형별 물리적 메커니즘과 숨은 마샬링 비용**
1. **동일 프로세스 `extern "C"` FFI (`~5 ~ 15 ns`):**
   일반 함수 호출(`~1 ~ 3 ns`)과 달리 컴파일러가 언어 경계를 넘어 인라이닝하지 못하므로(Cross-Language LTO 미적용 시) 레지스터 규약(System V AMD64 / AAPCS64 ABI)에 맞춘 함수 호출 오버헤드가 발생합니다. 또한 Rust의 `Vec<T>`·`&[T]`·`enum`은 메모리 레이아웃이 안정되지 않으므로 반드시 `#[repr(C)]` 구조체와 `(ptr, len)` 쌍으로 내려야 하며, Rust 패닉이 `extern "C"` 경계를 넘어 전파되면 즉시 **미정의 동작(UB)**이므로 경계에서 `catch_unwind`로 막아야 합니다.
2. **Go CGO (`Go ↔ C`, 호출당 `~40 ~ 100+ ns`):**
   Go 고루틴은 `2 KiB`부터 동적으로 커지는 스택(`g`)에서 실행되지만 C 함수는 수 메가바이트 크기의 OS 스레드 스택(`g0`)과 이동하지 않는 포인터를 요구합니다. 따라서 Go가 `C.foo()`를 한 번 호출할 때마다 런타임은 스택을 `g → g0`로 전환하고, 스케줄러에 시스템 콜 진입(`entersyscall`/`exitsyscall`)을 알려 다른 고루틴용 OS 스레드(`M`)가 고갈되지 않게 관리하며, Go 포인터 피닝 규칙을 검사합니다. 네이티브 Go 호출 대비 `10~30배` 비싸므로 핫 루프 안에서 건당 CGO를 호출하면 오히려 순수 Go 코드보다 느려집니다.
3. **Python PyO3 / JVM JNI (`~100 ~ 500+ ns` 및 마샬링):**
   Python은 **GIL(Global Interpreter Lock)** 획득·해제(`py.allow_threads`)와 `PyObject` 참조 카운팅(`Py_INCREF`/`DECREF`), `dict`/`list`의 Rust 구조체 변환 비용이 추가됩니다. JNI 역시 배열 복사를 피하려고 `GetPrimitiveArrayCritical`을 남발하면 C 코드 실행 동안 JVM GC가 멈추는 부작용이 생깁니다.

**경계 선택 스펙트럼과 손익분기(Break-Even) 계산 모델**

| 경계 아키텍처 | 대표 왕복/호출 지연 | 메모리 복사 및 커널 개입 | 장애 격리 (Fault Domain) | 적합한 워크로드 절단선 |
| :--- | :--- | :--- | :--- | :--- |
| **동일 언어 네이티브 호출** | `~1 ~ 5 ns` | `0회` (인라이닝 가능) | 공유 (프로세스 단일 운명) | 일반 비즈니스 로직, 세밀한 루프 |
| **FFI (`C ABI` · `CGO` · `PyO3`)** | `~5 ~ 200 ns` (호출당) | `0회` (`#[repr(C)]` 슬라이스 전달 시) | **공유 (C/C++ Segfault 시 호스트 전체 즉사)** | 검증된 코어의 **배치 연산** (암호·압축·ML 추론·SIMD) |
| **공유 메모리 링 버퍼 (`shm` · `memfd`)** | `~100 ~ 500 ns` (동기화) | 데이터 `0회` 복사 (`futex`/원자 포인터 동기화) | 프로세스 분리 (단, 공유 링 오염 주의) | 초저지연 거래 체결, 대용량 IPC 스트리밍 |
| **로컬 IPC (`Unix Domain Socket`)** | `~2 ~ 10 µs` RTT | 커널 소켓 버퍼 경유 (TCP/IP 스택 생략) | **완전 격리 (크래시·OOM 독립 재시작)** | 신뢰할 수 없는 C/C++ 파서 격리, 동일 노드 사이드카 |
| **루프백/동일 AZ 네트워크 RPC (`gRPC`)** | `~15 ~ 50 µs` (로컬) / `~200 µs ~ 1.5 ms` (동일 AZ) | 직렬화 + TCP/TLS 스택 + NIC/LB 홉 | 완전 격리 + **독립 스케일아웃·배포** | 도메인 서비스 분리, 다수 호스트 수평 확장 |

경계 비용은 **배치 상각(Amortization)** 공식으로 정량화할 수 있습니다.
`항목당 평균 비용 = (경계 횡단 고정 비용 C_cross + 배치 크기 B × 항목 연산 비용 C_work) / B`

예를 들어 CGO/PyO3 경계 비용이 `C_cross = 100 ns`이고 항목당 순수 연산이 `C_work = 10 ns`일 때, 1건씩 호출(`B = 1`)하면 항목당 `110 ns`가 들어 **전체 시간의 91%를 FFI 경계 횡단에 낭비**합니다. 반면 `#[repr(C)]` 연속 배열로 `B = 1000`건을 한 번에 넘기면 `(100 + 1000 × 10) / 1000 = 10.1 ns`로 경계 비용이 **1% 수준**까지 상각됩니다. 반대로 항목당 연산 시간이 `5 µs` 미만인 미세 작업을 로컬 UDS RPC(`~5 µs`)로 쪼개면 실제 계산보다 커널 문맥 교환과 복사에 더 많은 CPU를 쓰게 되므로, 보안·격리 이유가 없다면 인프로세스 배치 FFI가 손익분기점 아래에서 명확히 유리합니다.

```rust
use std::mem::{align_of, size_of};
use std::panic::{catch_unwind, AssertUnwindSafe};

pub const FFI_OK: i32 = 0;
pub const FFI_ERR_NULL_PTR: i32 = -1;
pub const FFI_ERR_UNALIGNED: i32 = -2;
pub const FFI_ERR_SIZE_OVERFLOW: i32 = -3;
pub const FFI_ERR_PANIC: i32 = -4;

/// C ABI(Go CGO / Python ctypes·PyO3 / C++)와 메모리 레이아웃이 100% 일치하는 배치 항목입니다.
/// Rust 기본 repr은 필드 순서를 재배치할 수 있으므로 FFI 경계 타입은 반드시 #[repr(C)]를 고정합니다.
#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct FfiBatchItem {
    pub key: u64,
    pub value: i64,
    pub weight_bps: u32,
    pub flags: u32,
}

#[repr(C)]
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct FfiBatchSummary {
    pub processed: usize,
    pub weighted_sum: i64,
}

/// FFI 경계 횡단 횟수를 N번에서 1번으로 상각하는 배치 연산 진입점입니다.
///
/// # Safety
/// - `out_summary`는 유효한 정렬된 쓰기 가능 포인터여야 합니다.
/// - `len > 0`일 때 `items`는 `len`개의 초기화된 `FfiBatchItem`을 가리키는 유효한 포인터여야 합니다.
#[no_mangle]
pub unsafe extern "C" fn process_batch_ffi(
    items: *const FfiBatchItem,
    len: usize,
    out_summary: *mut FfiBatchSummary,
) -> i32 {
    if out_summary.is_null() {
        return FFI_ERR_NULL_PTR;
    }
    if (out_summary as usize) % align_of::<FfiBatchSummary>() != 0 {
        return FFI_ERR_UNALIGNED;
    }

    // C 관례상 len == 0일 때 items로 NULL을 넘기는 호출자가 많으므로 선제 처리합니다.
    if len == 0 {
        // SAFETY: out_summary의 비널·정렬·단독 쓰기 가능성을 호출 규약과 선행 검사로 보장합니다.
        unsafe {
            *out_summary = FfiBatchSummary::default();
        }
        return FFI_OK;
    }

    if items.is_null() {
        return FFI_ERR_NULL_PTR;
    }
    if (items as usize) % align_of::<FfiBatchItem>() != 0 {
        return FFI_ERR_UNALIGNED;
    }
    if len
        .checked_mul(size_of::<FfiBatchItem>())
        .filter(|&bytes| bytes <= isize::MAX as usize)
        .is_none()
    {
        return FFI_ERR_SIZE_OVERFLOW;
    }

    // Rust 패닉이 extern "C" 경계를 넘어 언와인딩되면 즉시 UB이므로 catch_unwind로 격리합니다.
    let result = catch_unwind(AssertUnwindSafe(|| {
        // SAFETY: 위에서 null, 정렬, isize::MAX 상한을 모두 검증했습니다.
        let slice = unsafe { std::slice::from_raw_parts(items, len) };
        let mut weighted_sum: i64 = 0;
        let mut processed: usize = 0;

        for item in slice {
            if (item.flags & 0x01) != 0 {
                continue; // 비활성 마킹 항목 스킵
            }
            let contrib = item
                .value
                .saturating_mul(item.weight_bps as i64)
                / 10_000;
            weighted_sum = weighted_sum.saturating_add(contrib);
            processed += 1;
        }

        FfiBatchSummary {
            processed,
            weighted_sum,
        }
    }));

    match result {
        Ok(summary) => {
            // SAFETY: out_summary는 선행 검사에서 비널 및 정렬이 검증되었습니다.
            unsafe {
                *out_summary = summary;
            }
            FFI_OK
        }
        Err(_) => FFI_ERR_PANIC,
    }
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** FFI는 **"호출 횟수는 적고(배치 단위), 데이터는 연속 메모리이며, 라이브러리 메모리 안전성이 검증된 경우"**에만 채택합니다. 반면 외부 업로드 이미지·동영상·PDF를 파싱하는 레거시 C/C++ 라이브러리(`libvips`, `ffmpeg` 등)는 메모리 오염 버그 한 번으로 메인 API 서버 전체가 즉시 크래시되므로, 몇 마이크로초의 UDS/컨테이너 격리 비용을 지불하더라도 **별도 워커 프로세스나 사이드카로 장애 도메인을 절단**해야 합니다.
* **면접·실무 함정 (PyO3 GIL 미해제 및 CGO 스레드 고갈):** Python에서 무거운 Rust 연산을 FFI로 부르면서 `py.allow_threads(|| ...)`로 GIL을 풀지 않으면 멀티스레드 서버의 다른 모든 Python 코루틴·스레드가 연산이 끝날 때까지 멈춥니다. Go 역시 CGO 안에서 블로킹 파일/네트워크 I/O를 수행하면 Go의 논블로킹 네트워크 폴러(`netpoller`)가 개입하지 못해 호출마다 OS 스레드(`M`)가 통째로 묶이며 스레드 수 폭발로 이어집니다.

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **TLV Varint vs Zero-Copy** | Protobuf는 태그·LEB128 순차 해독 후 객체 할당, FlatBuffers는 `vtable` 상대 오프셋으로 `O(1)` 직접 읽기 | `int64` 음수에 ZigZag 미적용 시 `10B` 팽창, 미검증 FlatBuffer 역참조 시 OOB 패닉·메모리 오염 | 음수는 `sint32`/`sint64` 사용, 삭제 필드 번호 `reserved` 잠금, 신뢰 경계에서 `Verifier` 선행 |
| **RPC 프레이밍 · 코덱** | 고정 헤더(`stream_id` + `payload_len`)로 TCP 바이트 스트림 경계 복원 및 Zero-Copy 슬라이스 차용 | `0xFFFF_FFFF` 길이 헤더 선할당 시 `4B` 패킷으로 OOM 즉사, `drain` 반복 시 `O(N^2)` CPU 스파이크 | 본문 할당 전 `max_frame_len` 즉시 거부, 압축 해제 상한 분리, 커서 기반 버퍼 컴팩션 |
| **FFI (`C ABI` · `CGO` · `PyO3`)** | `#[repr(C)]` 고정 레이아웃 + 스택 전환(`g→g0`)·GIL 해제·`catch_unwind` 경계 보호 | 루프 내 건당 CGO 호출로 90%+ 오버헤드, `extern "C"` 패닉 언와인딩 UB, C 라이브러리 크래시 동반 사망 | 연속 배열 배치 호출로 경계 비용 상각, `py.allow_threads` 해제, 비안전 C 파서는 UDS 프로세스 격리 |
| **IPC vs 네트워크 RPC 절단선** | 공유 메모리(`~0.3 µs`) → UDS(`~5 µs`) → 동일 AZ gRPC(`~0.5 ms`) 순으로 격리성·확장성과 지연 교환 | `<5 µs` 미세 함수를 사이드카 UDS/gRPC로 분리해 계산보다 직렬화·커널 복사가 CPU 지배 | 배치 크기·연산량 손익분기 계산 후 인프로세스 FFI, 공유 링, UDS, 독립 gRPC 중 선택 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Protobuf는 스키마에 없는 필드가 들어와도 왜 파싱이 깨지지 않고, 반대로 FlatBuffers는 왜 역직렬화 없이 필드를 읽을 수 있나요?**
>   **A.** Protobuf는 각 필드 태그 하위 3비트에 `wire_type`을 담아 모르는 필드의 바이트 길이를 계산해 건너뛰며, FlatBuffers는 직렬화 단계부터 리틀 엔디언 정렬과 `vtable` 상대 오프셋 테이블을 버퍼 안에 배치해 수신 측이 포인터 산술만으로 원하는 필드를 `O(1)`에 바로 읽기 때문입니다.
> * **Q. TCP 기반 바이너리 RPC 서버가 단 12바이트짜리 악성 패킷 한 개로 OOM(`Exit 137`)에 빠지는 전형적인 버그와 해결책은 무엇인가요?**
>   **A.** 헤더의 4바이트 `payload_len` 값만 보고 본문 도착 전에 `Vec::with_capacity(len)`으로 수 기가바이트 힙을 선할당하는 Allocation Bomb 버그이며, 헤더 파싱 직후 `payload_len > max_frame_len`을 검사해 즉시 에러를 반환하고 연결을 끊어야 합니다.
> * **Q. Rust로 짠 고성능 모듈을 Go 서비스에 붙일 때 CGO FFI와 로컬 UDS(gRPC) 중 무엇을 기준으로 고르나요?**
>   **A.** 호출당 경계 전환 비용(`CGO ~40~100ns`)을 충분히 상각할 만큼 한 번에 큰 연속 배치 배열을 넘기며 안전성이 검증된 순수 연산이면 인프로세스 FFI를 택하고, 반대로 메모리 오염 위험이 있는 C/C++ 파서이거나 독립적인 재시작·스케일아웃이 필요하면 UDS/RPC로 장애 도메인을 절단합니다.
> * **Q. Rust `extern "C"` FFI 함수 내부에서 `.unwrap()` 등으로 패닉이 발생할 수 있으면 왜 치명적인가요?**
>   **A.** Rust의 스택 언와인딩(Unwinding) 메커니즘은 C ABI 경계를 넘도록 정의되어 있지 않아 즉시 미정의 동작(Undefined Behavior)을 유발하므로, FFI 진입점 전체를 `std::panic::catch_unwind`로 감싸 정수 에러 코드로 변환해 반환해야 합니다.

---

## 구획 4. 커넥션 풀 수명 주기와 Tail Latency Hedging (`6.6 → 7.4`)

이 구획은 클라이언트 측 RPC·DB 호출 계층에서 커넥션 재사용의 안정성을 지키는 **커넥션 풀 상태 머신 불변식**과, 대규모 팬아웃 환경의 꼬리 지연을 제어하는 **Hedging + Retry Budget**을 `Go`(`1.22+`) 표준 라이브러리 동시성 프리미티브로 해부합니다.

---

<a id="connection-pool-lifecycle-invariants"></a>
### `6.6` 커넥션 풀 내부 불변식: Stale Idle 반쪽 종료 레이스, Max Lifetime 지터 회전, 획득 대기 데드라인

매 RPC·DB 쿼리마다 TCP 3-Way Handshake(`1 RTT`)와 TLS 1.3 핸드셰이크(`1~2 RTT`)를 새로 맺으면 지연과 CPU 부담이 크므로 커넥션 풀(Connection Pool)은 필수입니다. 그러나 풀 내부의 수명 주기 불변식이 어긋나면 평온하던 서비스가 트래픽 전환이나 롤링 배포 시점에 갑자기 타임아웃·`EOF`·`connection reset by peer` 폭풍을 맞습니다.

1. **Stale Idle과 TCP 반쪽 종료(Half-Open) 레이스:**
   * **발생 메커니즘:** 클라이언트가 유휴 소켓을 풀에 보관하는 사이, 서버의 `idle_timeout`이나 중간 L4 로드밸런서·NAT 게이트웨이(`conntrack`, 예: AWS NLB 기본 `350초`)가 조용히 연결 상태를 만료시키거나 `FIN`을 보냅니다.
   * **레이스 조건:** 클라이언트가 커널 수신 버퍼의 `FIN`을 아직 읽지 않은 상태(`CLOSE_WAIT`)에서 풀의 `Acquire()`가 그 소켓을 꺼내 요청을 `write()`하면 첫 쓰기 이후에야 `RST`(`ECONNRESET` / `EPIPE`)가 돌아옵니다. 중간 NAT가 `FIN` 없이 상태 테이블만 삭제한 경우에는 클라이언트가 `RST`조차 받지 못하고 **TCP 재전송 타임아웃(RTO)이 수십 초 동안 진행될 때까지 응답이 정지**합니다.
   * **불변식 1 (`MaxIdleTime < 최단 중간 장비 타임아웃` + LIFO):** 풀의 `MaxIdleTime`은 경로상 가장 짧은 LB/NAT/DB 유휴 타임아웃보다 충분히 짧게(예: LB `350초` → 풀 `60~120초`) 잡아야 합니다. 유휴 풀은 **LIFO(후입선출)** 스택으로 운영해 방금 검증된 뜨거운 연결을 우선 재사용하고, 트래픽 감소로 남는 차가운 연결이 자연스럽게 `MaxIdleTime`에 걸려 닫히게 유도합니다. 또한 꺼내기 직전 `Alive()`(비블로킹 소켓 상태 점검)로 이미 도착한 `FIN`을 걸러 내되, 요청 직전 매번 `PING`을 왕복시키면 `1 RTT`가 추가되어 풀링 이점이 퇴색하므로 주의합니다.

2. **`MaxLifetime`과 지터(Jitter) 기반 회전:**
   * 활성 연결이라도 무제한 살려 두면 DB 블루-그린 페일오버나 K8s 파드 스케일아웃 뒤에도 **구 IP에 연결이 영구 고착**되거나 서버 세션 메모리가 누적됩니다. 따라서 `MaxLifetime`(예: `30분`)이 지난 연결은 반환 시 폐기해 새 DNS/엔드포인트로 회전시켜야 합니다.
   * **균일 만료 Thundering Herd 함정:** 100개 파드가 동시에 기동하면서 모든 연결에 똑같이 `MaxLifetime = 30m`을 부여하면, 30분 뒤 같은 초에 수천 개 연결이 일제히 끊기고 TLS 재핸드셰이크가 몰려 CPU가 포화됩니다. 생성 시점에 **`MaxLifetime + rand(0, LifetimeJitter)`**를 더해 만료 시점을 분산해야 합니다.

3. **슬롯 예약 잠금 해제, 대기열 데드라인(`context`), 취소-인계 레이스 차단:**
   * **`Dial` 중 풀 락 점유 금지:** `openCount < MaxOpen`일 때 풀 뮤텍스를 쥔 채로 `Dial()`(네트워크 왕복·TLS)을 호출하면, 네트워크 지연 1건 때문에 풀 전체가 멈춰 유휴 연결 반환(`Release`)조차 대기하게 됩니다. 뮤텍스 안에서는 `openCount++`로 **슬롯만 선예약**하고 잠금을 푼 뒤 `Dial()`을 수행하며, 실패 시에만 예약을 롤백합니다.
   * **획득 대기 데드라인과 취소-인계 경합(Cancel-Handoff Race):** 풀이 `MaxOpen`으로 꽉 차면 대기자(`waiter`)가 `ctx.Done()` 데드라인까지 기다립니다. 이때 `Acquire`가 타임아웃을 감지해 대기자를 취소하는 찰나에 `Release`가 그 대기자 채널로 연결을 막 인계하는 경합이 벌어지면 연결 1개가 영구 누수됩니다. 이를 막으려면 버퍼 크기 `1`인 채널 전송을 **`p.mu` 잠금 내부에서 원자적으로** 수행해 취소 측이 채널을 확실히 회수(`Release`)할 수 있도록 보장해야 합니다.

```go
package pool

import (
	"context"
	"errors"
	"math/rand/v2"
	"sync"
	"time"
)

var (
	ErrPoolClosed = errors.New("connection pool closed")
	ErrBadConn    = errors.New("stale or unhealthy connection")
)

type RawConn interface {
	Alive() bool // 소켓 비블로킹 peek 또는 로컬 상태 기반 반쪽 종료 여부 확인
	Close() error
}

type Config struct {
	MaxOpen        int
	MaxIdle        int
	MaxIdleTime    time.Duration
	MaxLifetime    time.Duration
	LifetimeJitter time.Duration // 동시 만료 폭풍(TLS 재핸드셰이크 스파이크) 분산용 지터
}

type PooledConn struct {
	raw        RawConn
	pool       *ConnPool
	createdAt  time.Time
	lastUsedAt time.Time
	expiresAt  time.Time
	inUse      bool
}

func (c *PooledConn) Raw() RawConn { return c.raw }

type acquireResult struct {
	conn   *PooledConn
	redial bool
	err    error
}

type waiter struct {
	ch        chan acquireResult // 버퍼 1: 잠금 보유 중 논블로킹 전송으로 취소-인계 레이스를 원천 차단
	cancelled bool
}

type ConnPool struct {
	mu        sync.Mutex
	cfg       Config
	dial      func(context.Context) (RawConn, error)
	idle      []*PooledConn // LIFO 스택: 최근 사용한 뜨거운 연결 재사용, 차가운 연결 자연 만료
	waiters   []*waiter
	openCount int // idle + active + dialing 전체 합계 <= cfg.MaxOpen 불변식 유지
	closed    bool
}

func NewConnPool(cfg Config, dial func(context.Context) (RawConn, error)) *ConnPool {
	if cfg.MaxOpen <= 0 {
		cfg.MaxOpen = 16
	}
	if cfg.MaxIdle < 0 || cfg.MaxIdle > cfg.MaxOpen {
		cfg.MaxIdle = cfg.MaxOpen
	}
	return &ConnPool{cfg: cfg, dial: dial}
}

func (p *ConnPool) Acquire(ctx context.Context) (*PooledConn, error) {
	for {
		if err := ctx.Err(); err != nil {
			return nil, err
		}

		p.mu.Lock()
		if p.closed {
			p.mu.Unlock()
			return nil, ErrPoolClosed
		}

		// 1. 유휴 연결 회수(LIFO): 만료·Stale·반쪽 종료(EOF) 연결은 즉시 폐기합니다.
		now := time.Now()
		var toClose []RawConn
		var picked *PooledConn
		for len(p.idle) > 0 {
			n := len(p.idle) - 1
			pc := p.idle[n]
			p.idle[n] = nil // 슬라이스 백업 배열의 포인터 참조를 지워 GC 회수를 허용합니다.
			p.idle = p.idle[:n]

			if p.isExpiredOrStaleLocked(pc, now) || !pc.raw.Alive() {
				p.openCount--
				toClose = append(toClose, pc.raw)
				continue
			}
			pc.inUse = true
			picked = pc
			break
		}

		if picked != nil {
			p.mu.Unlock()
			closeAll(toClose)
			return picked, nil
		}

		// 2. 여유 슬롯이 있으면 잠금 밖에서 Dial (느린 TLS 핸드셰이크 동안 풀 락 차단 방지).
		if p.openCount < p.cfg.MaxOpen {
			p.openCount++
			p.mu.Unlock()
			closeAll(toClose)

			pc, err := p.dialWithReservation(ctx)
			if err != nil {
				return nil, err
			}
			return pc, nil
		}

		// 3. MaxOpen 포화 상태: 데드라인이 걸린 대기열에 등록합니다.
		w := &waiter{ch: make(chan acquireResult, 1)}
		p.waiters = append(p.waiters, w)
		p.mu.Unlock()
		closeAll(toClose)

		select {
		case res := <-w.ch:
			if res.err != nil {
				return nil, res.err
			}
			if res.redial {
				continue // 앞선 연결이 손상 폐기되어 슬롯이 비었으므로 재시도합니다.
			}
			return res.conn, nil
		case <-ctx.Done():
			p.cancelWaiter(w)
			return nil, ctx.Err()
		}
	}
}

func (p *ConnPool) dialWithReservation(ctx context.Context) (*PooledConn, error) {
	raw, err := p.dial(ctx)
	if err != nil {
		p.releaseReservationAndWake()
		return nil, err
	}

	now := time.Now()
	var jitter time.Duration
	if p.cfg.LifetimeJitter > 0 {
		jitter = time.Duration(rand.Int64N(int64(p.cfg.LifetimeJitter)))
	}
	expiresAt := time.Time{}
	if p.cfg.MaxLifetime > 0 {
		expiresAt = now.Add(p.cfg.MaxLifetime + jitter)
	}

	p.mu.Lock()
	closed := p.closed
	p.mu.Unlock()
	if closed {
		_ = raw.Close()
		p.releaseReservationAndWake()
		return nil, ErrPoolClosed
	}

	return &PooledConn{
		raw:        raw,
		pool:       p,
		createdAt:  now,
		lastUsedAt: now,
		expiresAt:  expiresAt,
		inUse:      true,
	}, nil
}

func (p *ConnPool) Release(pc *PooledConn, broken bool) {
	if pc == nil {
		return
	}

	p.mu.Lock()
	if !pc.inUse {
		p.mu.Unlock()
		return // 중복 반환 방어
	}
	pc.inUse = false
	now := time.Now()
	pc.lastUsedAt = now

	discard := broken || p.closed || (!pc.expiresAt.IsZero() && now.After(pc.expiresAt)) || !pc.raw.Alive()
	if discard {
		p.openCount--
		if w := p.popActiveWaiterLocked(); w != nil {
			w.ch <- acquireResult{redial: true}
		}
		p.mu.Unlock()
		_ = pc.raw.Close()
		return
	}

	// 대기 중인 요청이 있으면 잠금 안에서 논블로킹 채널로 즉시 인계(Hand-off)합니다.
	if w := p.popActiveWaiterLocked(); w != nil {
		pc.inUse = true
		w.ch <- acquireResult{conn: pc}
		p.mu.Unlock()
		return
	}

	if len(p.idle) >= p.cfg.MaxIdle {
		p.openCount--
		p.mu.Unlock()
		_ = pc.raw.Close()
		return
	}

	p.idle = append(p.idle, pc)
	p.mu.Unlock()
}

func (p *ConnPool) Close() {
	p.mu.Lock()
	if p.closed {
		p.mu.Unlock()
		return
	}
	p.closed = true
	idle := p.idle
	p.idle = nil
	p.openCount -= len(idle)
	for _, w := range p.waiters {
		if !w.cancelled {
			w.cancelled = true
			w.ch <- acquireResult{err: ErrPoolClosed}
		}
	}
	p.waiters = nil
	p.mu.Unlock()

	for _, pc := range idle {
		_ = pc.raw.Close()
	}
}

func (p *ConnPool) isExpiredOrStaleLocked(pc *PooledConn, now time.Time) bool {
	if !pc.expiresAt.IsZero() && now.After(pc.expiresAt) {
		return true
	}
	if p.cfg.MaxIdleTime > 0 && now.Sub(pc.lastUsedAt) > p.cfg.MaxIdleTime {
		return true
	}
	return false
}

func (p *ConnPool) popActiveWaiterLocked() *waiter {
	for len(p.waiters) > 0 {
		w := p.waiters[0]
		p.waiters[0] = nil
		p.waiters = p.waiters[1:]
		if !w.cancelled {
			return w
		}
	}
	return nil
}

func (p *ConnPool) releaseReservationAndWake() {
	p.mu.Lock()
	p.openCount--
	if !p.closed {
		if w := p.popActiveWaiterLocked(); w != nil {
			w.ch <- acquireResult{redial: true}
		}
	}
	p.mu.Unlock()
}

func (p *ConnPool) cancelWaiter(w *waiter) {
	p.mu.Lock()
	w.cancelled = true
	// Release가 잠금 안에서 이미 w.ch에 값을 넣었다면 p.mu 해제 전에 확실히 도착해 있습니다.
	select {
	case res := <-w.ch:
		p.mu.Unlock()
		if res.conn != nil {
			p.Release(res.conn, false)
		} else if res.redial {
			p.mu.Lock()
			if !p.closed {
				if next := p.popActiveWaiterLocked(); next != nil {
					next.ch <- acquireResult{redial: true}
				}
			}
			p.mu.Unlock()
		}
	default:
		p.mu.Unlock()
	}
}

func closeAll(conns []RawConn) {
	for _, c := range conns {
		_ = c.Close()
	}
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** DB·RPC 커넥션 풀에서는 `MaxOpen`으로 백엔드 최대 허용 연결 수(및 OS 파일 디스크립터 상한)를 나누어 보호하고, `MaxIdle`은 평시 동시 처리량 이상으로 유지해 잦은 재연결 스래싱을 막습니다. `MaxIdleTime`은 중간 LB/NAT 타임아웃의 `1/3 ~ 1/2` 이하로, `MaxLifetime`은 지터(`10~20%`)를 섞어 설정합니다.
* **면접·실무 함정 (비멱등 요청의 Stale 재시도 오류):** 풀에서 꺼낸 연결이 `write()` 뒤 `ECONNRESET`을 반환했다고 해서 무조건 새 연결로 자동 재시도하면 안 됩니다. 패킷이 이미 서버에 도달해 결제가 실행된 뒤 응답만 끊겼을 수 있으므로, 자동 재시도는 **바이트가 소켓에 전혀 기록되기 전 실패**했음이 보장되거나 **멱등성 키가 동반된 요청**으로만 엄격히 한정해야 합니다.

---

<a id="tail-latency-hedging-and-retry-budget"></a>
### `7.4` 팬아웃 `p99` 지연 증폭 수리 모델과 `context` 취소 연동 Tail Latency Hedging + Retry Budget 토큰 제어 구현

단일 백엔드 노드의 `p99` 지연이 `150ms`(`p50 = 5ms`)라고 해서 전체 API 응답의 `p99`만 느린 것은 아닙니다. 현대 마이크로서비스나 분산 검색·피드 API는 하나의 사용자 요청을 처리하기 위해 `N`개의 독립된 샤드나 하위 서비스에 병렬 팬아웃(Fan-out)을 수행하고 **가장 늦게 끝나는 마지막 응답**을 기다려야 합니다.

**팬아웃 `p99` 지연 증폭 수리 모델**
각 샤드의 지연이 단일 호출 `p99` 상한을 넘길 확률을 `p = 0.01`이라 두고 `N`개 샤드를 병렬 호출하면, 전체 요청 중 **적어도 1개 이상의 샤드가 꼬리 지연을 겪을 확률**은 다음과 같이 증폭됩니다.
`P(꼬리 지연 경험) = 1 - (1 - p)^N`

| 병렬 팬아웃 샤드 수 (`N`) | 단일 샤드 `p = 0.01` 기준 전체 지연 확률 | 실무 체감 영향 (`p50 = 5ms`, `p99 = 150ms` 가정) |
| :--- | :--- | :--- |
| `N = 1` | `1 - 0.99^1 = 1.0%` | 백분위 `p99`에서만 `150ms` 관측 |
| `N = 10` | `1 - 0.99^10 ≈ 9.56%` | 사용자 10명 중 1명이 `150ms+` 경험 (`p90` 악화) |
| `N = 50` | `1 - 0.99^50 ≈ 39.5%` | 요청의 40% 가까이가 단일 노드 `p99`에 묶임 |
| `N = 100` | `1 - 0.99^100 ≈ 63.4%` | **중앙값(`p50`) 사용자 경험 자체가 `150ms+`로 전락** |

**Tail Latency Hedging과 `context` 취소, 그리고 Retry Budget**
이 증폭을 꺾기 위해 *The Tail at Scale*(Dean & Barroso)이 제시한 해법이 **Hedged Requests(헤지 요청)**입니다.

1. **타이머 기반 헤징과 승자 독식 취소:**
   1차 요청을 보낸 뒤 단일 샤드의 **`p95` 지연 시간(`HedgeDelay`, 예: `15ms`)** 안에 응답이 오지 않으면, 일시적 GC Pause나 패킷 손실·노이즈 이웃에 걸렸다고 보고 **다른 건강한 레플리카로 동일한 백업 요청을 1회 추가 발사**합니다. 둘 중 먼저 성공한 응답을 취하는 즉시 패배한 요청의 `context.Context`를 취소해 백엔드 자원 낭비를 끊습니다. `HedgeDelay`를 `p95`로 잡으면 평시 추가 트래픽은 **약 `5%`**에 그치면서도 다중 샤드 `p99`를 수 배 낮출 수 있습니다.
2. **필수 전제 — 멱등성(Idempotency):**
   두 요청이 모두 서버에 도달해 실행될 수 있으므로, 헤징은 **읽기 전용 조회나 멱등키가 강제된 연산**에만 허용해야 합니다. 비멱등 쓰기(`POST /payments/charge`)에 헤징을 걸면 이중 결제 사고가 발생합니다.
3. **메타스테이블 재시도 폭풍과 Retry Budget(토큰 버짓):**
   단일 노드의 일시적 튐이 아니라 **백엔드 클러스터 전체가 과부하로 느려진 장애 상황**에서 모든 클라이언트가 제한 없이 헤징·재시도를 발사하면 전체 QPS가 순식간에 `2배`로 치솟습니다. 호출 깊이가 `k`단이면 최악의 경우 `2^k`배 트래픽 증폭(**Retry Amplification**)이 일어나 부하가 풀린 뒤에도 시스템이 회복하지 못하는 **메타스테이블 붕괴(Metastable Failure)**에 빠집니다.
   이를 막으려면 **Retry Budget(토큰 버짓)**으로 추가 요청 비율 상한을 강제해야 합니다. 1차 정상 요청 시작 시 토큰을 `1`개씩 적립(상한 `maxTokens`)하고, 헤징·재시도 1회마다 토큰 `5`개 또는 `10`개를 소모하도록 설계하면 클러스터 전체가 느려져 버짓이 바닥나는 순간 **헤징이 자동으로 비활성화(Fail-Safe)**되어 1차 요청만 조용히 대기하는 우아한 성능 저하로 전환됩니다.

```go
package hedging

import (
	"context"
	"sync/atomic"
	"time"
)

// RetryBudget은 전체 트래픽 대비 헤징·재시도 비율을 상한선 이내로 묶어
// 전체 장애 시 트래픽이 2배로 증폭되는 메타스테이블 재시도 폭풍을 차단합니다.
type RetryBudget struct {
	tokens    atomic.Int64
	maxTokens int64
	deposit   int64
	cost      int64
}

// NewRetryBudget은 예컨대 deposit=1, cost=5, maxTokens=100 설정으로
// 평상시 정상 요청 5건당 최대 1건(20%)의 헤징만 허용하는 토큰 버짓을 생성합니다.
func NewRetryBudget(deposit, cost, maxTokens, initial int64) *RetryBudget {
	b := &RetryBudget{
		maxTokens: maxTokens,
		deposit:   deposit,
		cost:      cost,
	}
	if initial > maxTokens {
		initial = maxTokens
	}
	b.tokens.Store(initial)
	return b
}

// DepositPrimary는 1차 정상 요청 시작 시 토큰을 적립합니다(상한 maxTokens 유지).
func (b *RetryBudget) DepositPrimary() {
	for {
		cur := b.tokens.Load()
		if cur >= b.maxTokens {
			return
		}
		next := cur + b.deposit
		if next > b.maxTokens {
			next = b.maxTokens
		}
		if b.tokens.CompareAndSwap(cur, next) {
			return
		}
	}
}

// TryConsumeHedge는 잔여 토큰이 cost 이상일 때만 차감하고 헤징 발사를 허가합니다.
func (b *RetryBudget) TryConsumeHedge() bool {
	for {
		cur := b.tokens.Load()
		if cur < b.cost {
			return false
		}
		if b.tokens.CompareAndSwap(cur, cur-b.cost) {
			return true
		}
	}
}

type Hedger struct {
	HedgeDelay time.Duration // 보통 단일 샤드 p95 지연 시간으로 설정
	Budget     *RetryBudget
}

type attemptResult[T any] struct {
	val T
	err error
}

// ExecuteHedged는 1차 요청이 HedgeDelay 안에 끝나지 않으면 멱등 백업 요청을 발사하고,
// 먼저 성공한 응답이 도착하는 즉시 패배한 쪽의 context를 취소해 자원 낭비를 중단합니다.
func ExecuteHedged[T any](
	ctx context.Context,
	h *Hedger,
	op func(context.Context) (T, error),
) (T, error) {
	var zero T
	if err := ctx.Err(); err != nil {
		return zero, err
	}

	if h.Budget != nil {
		h.Budget.DepositPrimary()
	}

	// 버퍼 크기 2: 승자가 먼저 반환되더라도 패배한 고루틴이 채널 전송에서 영구 블로킹(누수)되지 않습니다.
	resCh := make(chan attemptResult[T], 2)

	pCtx, pCancel := context.WithCancel(ctx)
	defer pCancel()
	hCtx, hCancel := context.WithCancel(ctx)
	defer hCancel()

	launch := func(c context.Context) {
		go func() {
			v, err := op(c)
			resCh <- attemptResult[T]{val: v, err: err}
		}()
	}

	launch(pCtx)

	timer := time.NewTimer(h.HedgeDelay)
	defer timer.Stop()
	timerC := timer.C

	inFlight := 1
	hedged := false
	var lastErr error

	tryHedge := func() {
		if hedged || (h.Budget != nil && !h.Budget.TryConsumeHedge()) {
			return
		}
		hedged = true
		inFlight++
		launch(hCtx)
	}

	for inFlight > 0 {
		select {
		case res := <-resCh:
			inFlight--
			if res.err == nil {
				// defer pCancel(), hCancel()이 즉시 실행되어 남아 있는 느린 요청을 중단합니다.
				return res.val, nil
			}
			lastErr = res.err
			// 1차 요청이 HedgeDelay 전에 빠르게 실패했고 예산이 남았다면 즉시 백업 1회를 시도합니다.
			timer.Stop()
			timerC = nil
			tryHedge()

		case <-timerC:
			timerC = nil
			tryHedge()

		case <-ctx.Done():
			return zero, ctx.Err()
		}
	}

	return zero, lastErr
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** 헤징은 **최상위 API 게이트웨이·집계 계층(Aggregator)에만 1회 적용**하고, 하위 계층까지 중첩 헤징·재시도를 걸어 트래픽이 지수적으로 증폭되는 일을 막아야 합니다. `HedgeDelay`는 `p95`(추가 비용 `~5%`) 또는 `p99`(추가 비용 `~1%`)로 설정하고, 토큰 버짓 상한을 전체 트래픽의 `10~20%` 수준으로 묶습니다.
* **면접·실무 함정 (고루틴 누수 및 `time.After` 누수):** 결과 수신 채널 `resCh`를 무버퍼(`make(chan attemptResult[T])`)로 만들면, 승자 반환 뒤 뒤늦게 끝난 패배 고루틴이 `resCh <- ...`에서 영원히 깨어나지 못해 메모리와 고루틴이 누수됩니다. 또한 루프 안에서 `time.After`를 쓰면 타이머가 만료될 때까지 가비지 컬렉터가 회수하지 못하므로 반드시 `time.NewTimer` + `defer timer.Stop()`을 사용해야 합니다.

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **Stale Idle & 반쪽 종료** | 서버·LB 유휴 만료 뒤 `CLOSE_WAIT` / NAT silent drop 소켓에 `write()` 시 오류·RTO 정지 | 트래픽 한산 시간대 직후 첫 API 호출마다 `ECONNRESET` 또는 수십 초 행(Hang) 발생 | `MaxIdleTime < LB 타임아웃`, LIFO 스택 재사용, `Alive()` 비블로킹 점검, 비멱등 자동 재시도 금지 |
| **`MaxLifetime` & 풀 락** | 연결 최대 수명 회전 + 대기열 데드라인(`ctx.Done()`) + 잠금 밖 `Dial()` 수행 | 균일 수명 만료 시 수천 건 동시 TLS 핸드셰이크 스파이크, `Dial` 중 풀 락 점유로 전체 스레드 정지 | `MaxLifetime + rand(Jitter)`, 슬롯 선예약 후 잠금 밖 `Dial`, 버퍼 1 채널을 `mu` 안에서 인계 |
| **팬아웃 `p99` 증폭** | `N`개 병렬 호출 시 꼬리 확률 `1 - (1 - p)^N` (`N=100`, `p=0.01`이면 `63.4%` 지연) | 단일 샤드 `p99`는 양호한데 피드·검색 API 전체 `p50` 응답이 `150ms+`로 폭등 | `p95` 기준 `HedgeDelay`로 백업 1회 발사, 승자 도착 즉시 패배 `context` 취소 (멱등 연산 한정) |
| **Retry Budget 제어** | 정상 요청당 토큰 적립, 헤징·재시도마다 고비용 토큰 차감으로 추가 부하 비율 제한 | 백엔드 전체 과부하 시 무제한 헤징·다단 재시도(`2^k`)로 클러스터 메타스테이블 붕괴 | 토큰 버짓(`10~20%` 상한)으로 과부하 시 자동 헤징 중단, 최상단 계층 1회 제한, 버퍼 2 채널 누수 방지 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 커넥션 풀에서 유휴 연결을 꺼낼 때 FIFO 대신 LIFO(스택) 순서를 많이 쓰는 이유와 `MaxIdleTime` 설정 기준은 무엇인가요?**
>   **A.** LIFO는 방금 사용돼 살아 있을 확률이 높은 뜨거운 연결을 우선 재사용하고 유휴 연결을 한쪽에 몰아 자연스럽게 `MaxIdleTime`으로 정리할 수 있으며, `MaxIdleTime`은 중간 L4 LB나 NAT 게이트웨이의 유휴 세션 만료 시간보다 충분히 짧게 잡아야 Stale 소켓 쓰기 실패를 막을 수 있습니다.
> * **Q. 커넥션 풀의 `MaxLifetime`을 모든 파드에서 동일하게 `30분`으로 고정하면 어떤 장애가 생기며 어떻게 해결하나요?**
>   **A.** 배포 직후 동시에 생성된 수천 개의 커넥션이 30분 뒤 같은 초에 일제히 만료되어 TLS 재핸드셰이크 폭풍(Thundering Herd)을 일으키므로, 생성 시점에 무작위 지터(`LifetimeJitter`)를 더해 만료 시점을 분산해야 합니다.
> * **Q. 단일 마이크로서비스 응답 `p99`는 `100ms`인데 이를 100개 샤드로 병렬 팬아웃하는 게이트웨이는 왜 전체 요청의 절반 이상이 `100ms`를 넘기게 되나요?**
>   **A.** 모든 샤드가 완료되어야 응답할 수 있는 팬아웃 구조에서는 `1 - 0.99^100 ≈ 63.4%`의 확률로 적어도 1개 샤드가 `p99` 구간에 걸리기 때문이며, 멱등 조회에 한해 `p95` 지연 시점에 백업 요청을 보내고 승자 확정 시 패배 `context`를 취소하는 Hedging으로 꼬리 지연을 절단합니다.
> * **Q. 장애 상황에서 Retry와 Hedging을 무조건 켜 두면 오히려 시스템이 회복하지 못하는 이유는 무엇이고 어떻게 막나요?**
>   **A.** 단일 노드 지연이 아니라 클러스터 전체 과부하일 때 무제한 헤징·재시도가 트래픽을 2배 이상 증폭시켜 메타스테이블 장애 루프를 고착화하므로, 정상 트래픽 대비 추가 요청 비율을 `10~20%` 이내로 제한하는 토큰 기반 Retry Budget으로 과부하 시 헤징을 자동 차단해야 합니다.

---

# Part 3. HTTP/CDN 캐시 무효화와 멀티코어 분산 캐시 방어

## 구획 5. HTTP 캐시 제어 규약과 CDN 엣지 무효화 (`8.0 → 8.8`)

<a id="http-cache-control-and-revalidation"></a>
### `8.0` [Bridge 3] `Cache-Control`(`s-maxage` · `stale-while-revalidate`), `ETag`/`304` 재검증, 불변 에셋 해싱

앞선 구획에서는 CPU 내부 캐시 위계와 네트워크 전송·프록시 계층(`L4/L7 LB`)을 살펴보았습니다. 클라이언트 측 메모리 정규화 캐시(TanStack Query 등)와 서버 렌더링 프레임워크 캐시(`React.cache`, `cacheTag`)가 애플리케이션 경계 내부를 담당한다면, 이 구획과 이어지는 구획 6에서는 **브라우저에서 CDN 엣지 PoP, 애플리케이션 프로세스 로컬 메모리(L1), 분산 인메모리 저장소(L2, Redis 등)를 거쳐 DB 오리진에 이르는 다계층 네트워크 캐시 파이프라인**을 다룹니다.

실무에서는 이름만 보고 `Cache-Control: no-cache`를 '캐시 저장 금지'로 오해해 개인정보 응답에 붙였다가 공유 프록시 디스크에 사본이 남거나, 반대로 정적 파일에 고정 이름(`app.js`)과 긴 만료 시간을 걸어두었다가 긴급 배포 후에도 사용자 브라우저가 며칠간 구버전 코드를 실행해 신규 API와 충돌하는 장애가 빈발합니다.

HTTP 캐시는 단일 사용자 기기에만 머무는 **Private Cache(브라우저 캐시)**와 다수 사용자가 함께 읽는 **Shared Cache(CDN 엣지 PoP, 리버스 프록시)** 두 계층으로 나뉩니다. `Cache-Control` 헤더는 이 두 계층의 수명과 재검증 규칙을 각각 지시합니다.

| 지시어 조합 | 실제 동작 의미 (혼동 주의) | 대표 적용 대상 |
| :--- | :--- | :--- |
| **`no-store`** | 브라우저·CDN **어느 곳의 메모리·디스크에도 사본을 기록하지 않도록 지시** | 계좌 내역, 민감 개인정보, 결제 토큰 응답 |
| **`private, no-cache`** | 공유 CDN 저장은 금지하고 브라우저에만 저장하되, **사용할 때마다 반드시 오리진에 변경 여부(`ETag`)를 먼저 확인** | 로그인 사용자별 맞춤형 HTML 문서, 동적 초기 상태 |
| **`public, max-age=60, s-maxage=3600`** | 브라우저는 `60초`만 신선한 것으로 간주하고, **공유 CDN(`s-maxage` 우선 적용)은 `1시간` 동안 오리진 호출 없이 즉시 응답** | 비로그인 공통 상품 목록, 공지사항·랭킹 API |
| **`stale-while-revalidate=30`** | 만료 직후 요청이 들어와도 **기존 캐시본을 즉시(`0ms` 추가 대기) 내려주고**, 백그라운드에서 비동기로 오리진을 호출해 캐시를 갱신 | 뉴스 피드, 대시보드 집계(체감 지연 제거 + 오리진 스파이크 흡수) |
| **`public, max-age=31536000, immutable`** | `1년`간 만료되지 않으며 사용자가 새로고침을 눌러도 조건부 재검증 요청조차 보내지 않음 | 파일명에 콘텐츠 해시가 박힌 빌드 산출물 (`main.9c4f12.js`) |

* **신선도 만료 후 비용 절감 — 조건부 요청 (`ETag` / `304 Not Modified`)**
  캐시 수명(`max-age`)이 끝났거나 `no-cache`가 지정된 리소스를 다시 사용할 때, 브라우저나 CDN은 전체 파일을 매번 다시 받지 않습니다. 이전 응답에서 받아둔 콘텐츠 지문(`ETag: "v2-8f9a..."`)을 **`If-None-Match` 요청 헤더**에 실어 보냅니다. 오리진 서버가 해시를 비교해 내용이 그대로라면 메시지 본문 없이 헤더만 포함한 **`304 Not Modified`**(수백 바이트)만 반환해 네트워크 대역폭을 절감하고 캐시 수명을 연장합니다.
  * `Last-Modified` 대비 `ETag`의 정확성: 파일 수정 시각 기반인 `Last-Modified`는 초(`1s`) 단위 정밀도 한계와 다중 서버·컨테이너 이미지 빌드 시각 불일치 문제가 있어, 강한 무결성이 필요할 때는 콘텐츠 해시 기반 `ETag`를 사용해야 합니다.
  * Strong `ETag` vs Weak `ETag`(`W/"..."`): 바이트 단위까지 동일함을 뜻하는 Strong `ETag`와 달리 Weak `ETag`는 의미적 동등성만 보장합니다. RFC 9110상 조건부 `GET`/`HEAD`의 `If-None-Match`에는 약한 비교(Weak Comparison)가 허용되지만, 낙관적 락(`If-Match`를 이용한 `PUT`/`PATCH`)에는 반드시 바이트 불일치를 막는 Strong `ETag`를 써야 합니다.
  * `304` 응답 헤더 규약: `304 Not Modified` 응답에는 본문을 실을 수 없으며, `Cache-Control`, `ETag`, `Expires`, `Vary` 헤더를 함께 내려야 클라이언트와 CDN이 기존 캐시 엔트리의 만료 시각을 안전하게 갱신합니다.
* **불변 에셋 해싱과 롤링 배포 과도기의 Version Skew 함정**
  JS/CSS/폰트/이미지는 빌드 산출물 파일명에 콘텐츠 해시를 삽입(`app.a1b2c3.js`)하고 `public, max-age=31536000, immutable`로 영구 캐싱한 뒤, 이를 참조하는 진입점 HTML과 API 매니페스트만 `no-cache`(또는 짧은 `s-maxage=10, stale-while-revalidate=60`)로 제어하면 Purge 없이 원자적으로 새 버전을 가리키게 됩니다.
  그러나 **롤링 배포 과도기의 버전 불일치(Version Skew)**를 간과하면 장애로 이어집니다. 이미 구버전 `index.html`을 열어둔 사용자가 페이지 이동(코드 스플리팅 동적 `import()`)을 실행했을 때, 신규 배포 파이프라인이 오브젝트 스토리지(S3)나 CDN에서 이전 해시 청크 파일을 즉시 삭제해버렸다면 `ChunkLoadError(404)`로 화면 렌더링이 실패합니다. 따라서 정적 스토리지와 CDN에는 **최소 최근 N개 배포 버전의 이전 해시 에셋을 함께 보존**해야 합니다.

아래는 표준 라이브러리(`net/http`, `crypto/sha256`)만으로 구현한 `Go` HTTP 캐시 제어 및 `ETag`/`304` 검증 미들웨어입니다. 인증 헤더(`Authorization`)나 `Set-Cookie`가 감지되면 공유 CDN 캐싱을 자동으로 차단하는 보안 가드까지 포함합니다.

```go
package httpcache

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"net/http"
	"strings"
)

// CachePolicy는 HTTP 응답에 적용할 Cache-Control 지시어와 ETag 계산 여부를 정의합니다.
type CachePolicy struct {
	Directive   string
	ComputeETag bool
}

// ComputeStrongETag는 응답 바이트의 SHA-256 앞 16바이트로 따옴표가 포함된 Strong ETag를 생성합니다.
func ComputeStrongETag(payload []byte) string {
	sum := sha256.Sum256(payload)
	return fmt.Sprintf(`"%s"`, hex.EncodeToString(sum[:16]))
}

// MatchIfNoneMatch는 RFC 9110에 따라 GET/HEAD 조건부 요청의 ETag 일치 여부를 판정합니다.
func MatchIfNoneMatch(headerVal, currentETag string) bool {
	if headerVal == "" || currentETag == "" {
		return false
	}
	normCurrent := strings.TrimPrefix(strings.TrimSpace(currentETag), "W/")
	for candidate := range strings.SplitSeq(headerVal, ",") {
		trimmed := strings.TrimSpace(candidate)
		if trimmed == "*" {
			return true
		}
		if strings.TrimPrefix(trimmed, "W/") == normCurrent {
			return true
		}
	}
	return false
}

type bufferedWriter struct {
	header http.Header
	buf    bytes.Buffer
	status int
}

func newBufferedWriter() *bufferedWriter {
	return &bufferedWriter{
		header: make(http.Header),
		status: http.StatusOK,
	}
}

func (bw *bufferedWriter) Header() http.Header         { return bw.header }
func (bw *bufferedWriter) WriteHeader(statusCode int) { bw.status = statusCode }
func (bw *bufferedWriter) Write(p []byte) (int, error) {
	return bw.buf.Write(p)
}

// WithCacheControl은 Cache-Control 정책 적용, 인증/쿠키 응답의 공유 캐시 차단,
// 그리고 If-None-Match 일치 시 304 Not Modified 반환을 처리합니다.
func WithCacheControl(policy CachePolicy, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		bw := newBufferedWriter()
		next.ServeHTTP(bw, r)

		dst := w.Header()
		for k, vals := range bw.header {
			dst[k] = append([]string(nil), vals...)
		}

		// 보안 가드: 인증 토큰이나 세션 쿠키 발급 응답은 공유 CDN에 저장되지 않도록 강제합니다.
		hasAuth := r.Header.Get("Authorization") != ""
		hasSetCookie := len(dst.Values("Set-Cookie")) > 0
		if hasAuth || hasSetCookie {
			dst.Set("Cache-Control", "private, no-store")
			dst.Del("ETag")
			w.WriteHeader(bw.status)
			if r.Method != http.MethodHead {
				_, _ = w.Write(bw.buf.Bytes())
			}
			return
		}

		if policy.Directive != "" {
			dst.Set("Cache-Control", policy.Directive)
		}

		body := bw.buf.Bytes()
		if policy.ComputeETag && (r.Method == http.MethodGet || r.Method == http.MethodHead) && bw.status == http.StatusOK {
			etag := dst.Get("ETag")
			if etag == "" {
				etag = ComputeStrongETag(body)
				dst.Set("ETag", etag)
			}
			if MatchIfNoneMatch(r.Header.Get("If-None-Match"), etag) {
				// RFC 9110: 304 응답은 본문을 생략하고 캐시 제어/검증 헤더만 유지합니다.
				dst.Del("Content-Length")
				w.WriteHeader(http.StatusNotModified)
				return
			}
		}

		w.WriteHeader(bw.status)
		if r.Method != http.MethodHead {
			_, _ = w.Write(body)
		}
	})
}
```

**실무 선택 기준 및 함정**
* **선택 기준:** JS/CSS/폰트/이미지는 **콘텐츠 해시 파일명 + `public, max-age=31536000, immutable`**로 영구 캐싱하고, 이를 참조하는 **진입점 HTML이나 API 문서만 `no-cache`(또는 짧은 `s-maxage=10, stale-while-revalidate=60`)**로 제어해 배포 즉시 새 해시 파일들을 가리키도록 설계합니다.
* **면접·실무 함정 (`Set-Cookie`와 공유 CDN 캐싱 사고):** 인증 미들웨어 실수로 로그인한 사용자의 응답이나 세션 발급용 `Set-Cookie` 헤더가 포함된 응답에 `Cache-Control: public, s-maxage=300`이 함께 내려가면, 일부 CDN 설정에서는 해당 세션 쿠키나 개인정보가 담긴 응답 본문 전체가 엣지에 캐싱되어 **뒤이어 접속한 전혀 다른 다수의 사용자에게 타인의 계정 화면과 세션 쿠키가 그대로 배포되는 대형 보안 사고(Web Cache Deception / Poisoning)**로 직결됩니다. 인증 헤더(`Authorization`, 세션 쿠키)를 탄 요청과 `Set-Cookie`가 붙는 응답에는 미들웨어 레벨에서 `private, no-store`를 강제해야 합니다.

---

<a id="cdn-cache-key-poisoning-and-purge"></a>
### `8.8` CDN 캐시 키 정규화(`Vary` 파편화 · Cache Poisoning 방어), Origin Shield, Surrogate-Key 즉시 무효화

CDN 적중률(Cache Hit Ratio)과 보안성은 오리진 서버의 캐시 헤더만큼이나 **CDN 엣지가 캐시 키(Cache Key)를 어떻게 조립하고 무효화하는지**에 달려 있습니다.

* **`Vary` 헤더 오염과 쿼리스트링 파편화**
  CDN은 기본적으로 `Method + Scheme + Host + Path + Query`를 캐시 키로 삼습니다. 여기에 응답 헤더로 `Vary: Accept-Encoding`을 붙이면 압축 방식(`br`, `gzip`, `identity`)별로 2~3개 사본만 나뉘어 안전합니다. 그러나 무심코 **`Vary: User-Agent`나 `Vary: Cookie`, 혹은 비정규화된 `Vary: Accept-Language`를 붙이는 순간 수만 가지 브라우저 버전과 사용자별 쿠키 조합마다 캐시 키가 전부 쪼개져 CDN 캐시 적중률이 `0%`로 수렴**합니다. 개인화·지역 분기가 꼭 필요하면 쿠키 전체가 아니라 CDN 엣지 워커에서 추출·정규화한 소수 헤더(예: `X-Country-Code` 2글자 코드)만 캐시 키에 포함시켜야 합니다. 마찬가지로 마케팅 트래킹 파라미터(`utm_source`, `fbclid`, `gclid`)나 순서가 뒤섞인 쿼리스트링도 CDN 캐시 키 단계에서 허용 목록(Allowlist) 필터링과 키 정렬을 거쳐야 파편화를 막을 수 있습니다.
* **Cache Poisoning(Unkeyed Header)과 Web Cache Deception 방어**
  * **Unkeyed Header Poisoning:** 백엔드 서버가 CDN 캐시 키에 포함되지 않은 헤더(`X-Forwarded-Host`, `X-Original-URL`, `X-Rewrite-URL`)를 신뢰해 리다이렉트 호스트나 `<script src="...">` URL을 동적으로 생성하면, 공격자가 `GET /landing` 요청에 `X-Forwarded-Host: evil.example`을 실어 보낸 악성 응답이 정상 키 `/landing` 아래에 캐싱되어 다른 모든 사용자에게 전달됩니다. 엣지 인그레스에서 비인가 재작성 헤더를 제거(Strip)하거나 백엔드가 해당 헤더를 신뢰하지 않도록 차단해야 합니다.
  * **Web Cache Deception:** `/account/profile/fake.css` 같은 경로 혼동(Path Confusion) 요청이 들어왔을 때 백엔드는 앞부분(`/account/profile`)만 라우팅해 개인정보 HTML을 응답하고, CDN은 URL 끝의 `.css` 확장자만 보고 정적 리소스로 오인해 공유 캐시에 저장하는 공격입니다. 이를 막으려면 CDN 캐싱 규칙이 URL 확장자가 아니라 오리진의 `Content-Type`과 `Cache-Control`을 우선하도록 설정하고, 경로 엄격 매칭을 적용해야 합니다.
* **Origin Shield (중간 집약 계층)**
  전 세계 200개 CDN 엣지 PoP에서 인기 영상이나 API가 동시에 캐시 미스를 일으키면 오리진 서버로 200개의 중복 요청이 쏟아집니다. 오리진 인접 리전에 단일 중간 캐시 계층(**Origin Shield**)을 두면, 여러 엣지 PoP의 미스 요청을 1차로 흡수하고 동일 키 동시 요청을 병합(Request Coalescing)해 오리진으로 가는 요청 수를 1건으로 압축할 수 있습니다.
* **Surrogate-Key(`Cache-Tag`) 즉시 무효화 vs 콘텐츠 해시 불변 전략**
  데이터가 바뀌었을 때 CDN 엣지에 퍼진 캐시를 지우는 **Surrogate-Key 기반 Purge API**는 상품 상세, 카테고리 목록처럼 한 데이터가 여러 URL 페이지에 걸쳐 노출될 때 유용합니다. 오리진 응답에 `Surrogate-Key: product-42 category-shoes`를 달아두면(엣지에서 클라이언트로 내려보내기 전 해당 내부 헤더는 제거), `product-42` 수정 시 연결된 모든 페이지를 한 번에 무효화할 수 있습니다.
  다만 Purge 전파에는 전 세계 PoP 기준 수백 밀리초~수 초의 시간차가 존재하며, 수만 개 키를 한 번에 **Hard Purge**(즉시 삭제)하면 모든 엣지가 동시에 오리진을 찌르는 부하 급증(Thundering Herd)을 유발합니다. 따라서 실무에서는 기존 캐시본을 즉시 삭제하지 않고 Stale 상태로만 표시해 `stale-while-revalidate`와 Origin Shield를 통해 순차 재검증하는 **Soft Purge**를 기본 전략으로 사용합니다.

아래 `Go` 코드는 추적 파라미터 제거·정렬, `Accept-Encoding` 3종 축소, Unkeyed Header Poisoning 차단, 그리고 `Surrogate-Key` 역인덱스 기반 Soft Purge를 구현합니다.

```go
package cdncache

import (
	"errors"
	"fmt"
	"net/http"
	"slices"
	"strings"
	"sync"
)

var (
	ErrCacheBypass      = errors.New("cdn: bypass shared cache for personalized request")
	ErrPoisoningAttempt = errors.New("cdn: untrusted unkeyed proxy header detected")
)

// KeyPolicy는 캐시 키에 허용할 쿼리 파라미터와 차단할 비정규(Unkeyed) 헤더 목록을 정의합니다.
type KeyPolicy struct {
	AllowedQueryParams      map[string]struct{}
	ForbiddenUnkeyedHeaders []string
}

// NormalizeAcceptEncoding은 임의의 Accept-Encoding 문자열을 최대 3가지 사본(br, gzip, identity)으로 정규화합니다.
func NormalizeAcceptEncoding(raw string) string {
	lower := strings.ToLower(raw)
	switch {
	case strings.Contains(lower, "br"):
		return "br"
	case strings.Contains(lower, "gzip"):
		return "gzip"
	default:
		return "identity"
	}
}

// NormalizeCacheKey는 추적 쿼리 제거, 쿼리 키/값 정렬, 인코딩 정규화를 통해 CDN 캐시 키를 생성하며
// Unkeyed 헤더 주입(Cache Poisoning)과 인증 요청의 공유 캐싱을 차단합니다.
func NormalizeCacheKey(r *http.Request, p KeyPolicy) (string, error) {
	for _, h := range p.ForbiddenUnkeyedHeaders {
		if r.Header.Get(h) != "" {
			return "", fmt.Errorf("%w: %s", ErrPoisoningAttempt, h)
		}
	}
	if r.Header.Get("Authorization") != "" || r.Header.Get("Cookie") != "" {
		return "", ErrCacheBypass
	}

	rawQuery := r.URL.Query()
	var keys []string
	for k := range rawQuery {
		if _, ok := p.AllowedQueryParams[k]; ok {
			keys = append(keys, k)
		}
	}
	slices.Sort(keys)

	var qParts []string
	for _, k := range keys {
		vals := slices.Clone(rawQuery[k])
		slices.Sort(vals)
		for _, v := range vals {
			qParts = append(qParts, k+"="+v)
		}
	}

	enc := NormalizeAcceptEncoding(r.Header.Get("Accept-Encoding"))
	return fmt.Sprintf("%s|%s|%s|%s|%s",
		r.Method,
		strings.ToLower(r.Host),
		r.URL.Path,
		strings.Join(qParts, "&"),
		enc,
	), nil
}

// EdgeEntry는 엣지 캐시 본문과 Soft Purge 여부를 보관합니다.
type EdgeEntry struct {
	Body  []byte
	Stale bool
}

// SurrogateRegistry는 Surrogate-Key 태그와 캐시 키를 역인덱싱해 일괄 Soft Purge를 수행합니다.
type SurrogateRegistry struct {
	mu      sync.RWMutex
	entries map[string]*EdgeEntry
	tagIdx  map[string]map[string]struct{}
}

func NewSurrogateRegistry() *SurrogateRegistry {
	return &SurrogateRegistry{
		entries: make(map[string]*EdgeEntry),
		tagIdx:  make(map[string]map[string]struct{}),
	}
}

func (sr *SurrogateRegistry) Store(cacheKey string, tags []string, body []byte) {
	sr.mu.Lock()
	defer sr.mu.Unlock()

	sr.entries[cacheKey] = &EdgeEntry{Body: slices.Clone(body), Stale: false}
	for _, tag := range tags {
		if sr.tagIdx[tag] == nil {
			sr.tagIdx[tag] = make(map[string]struct{})
		}
		sr.tagIdx[tag][cacheKey] = struct{}{}
	}
}

// SoftPurgeByTag는 태그에 연결된 키를 즉시 삭제하지 않고 Stale 상태로 전환해
// Cold Miss 동시 폭주 없이 점진적 재검증을 유도합니다.
func (sr *SurrogateRegistry) SoftPurgeByTag(tag string) int {
	sr.mu.Lock()
	defer sr.mu.Unlock()

	keys := sr.tagIdx[tag]
	purged := 0
	for k := range keys {
		if entry, ok := sr.entries[k]; ok && !entry.Stale {
			entry.Stale = true
			purged++
		}
	}
	return purged
}
```

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`Cache-Control` · `ETag`/`304`** | Private(브라우저) vs Shared(`s-maxage`) 계층 분리, `ETag` 조건부 요청으로 `304` 본문 생략 연장, `stale-while-revalidate` 비동기 갱신 | `no-cache`를 저장 금지로 오해해 민감 데이터 잔존, `Set-Cookie` 응답에 `public` 설정 시 타인 세션 유출, 이전 해시 청크 삭제 시 `ChunkLoadError` | 인증·쿠키 응답 `private, no-store` 강제, 정적 에셋 해시+`immutable`+HTML `no-cache`, 최근 N개 버전 해시 파일 보존 |
| **CDN 캐시 키 · `Vary` · Poisoning** | 정규화 캐시 키(`Method\|Host\|Path\|Query\|Encoding`), Unkeyed 헤더 차단, `Content-Type` 기반 캐싱 | `Vary: User-Agent`/`Cookie`로 적중률 `0%` 붕괴, `X-Forwarded-Host` Unkeyed Poisoning, `.css` 확장자 경로 혼동(Web Cache Deception) | 허용 쿼리만 정렬·정규화, `Accept-Encoding` 3종 축소, 비인가 프록시 재작성 헤더 제거 및 확장자 기반 일괄 캐싱 금지 |
| **Origin Shield · `Surrogate-Key`** | 오리진 인접 단일 중간 캐시 계층에서 PoP 미스 병합, 태그 역인덱스 기반 `Soft Purge` | 200개 PoP 동시 미스로 오리진 과부하, 대량 `Hard Purge` 직후 Cold Miss 스파이크, 전파 지연 동안 구버전·신버전 혼재 | Origin Shield 활성화, `Hard Purge` 대신 `Soft Purge` + `stale-while-revalidate` 결합, 내부 `Surrogate-Key` 헤더 엣지 제거 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `Cache-Control: no-cache`와 `no-store`의 결정적인 차이는 무엇인가요?**
>   **A.** `no-store`는 브라우저와 CDN 어느 저장소에도 사본 자체를 기록하지 못하게 차단하지만, `no-cache`는 사본 저장을 허용하되 사용 전 매번 오리진에 `ETag` 등으로 유효성 재검증을 거치도록 강제하므로 민감 정보 응답에는 반드시 `no-store`를 써야 합니다.
> * **Q. 정적 파일명에 콘텐츠 해시를 넣고 `immutable`을 걸었을 때 배포 중 `ChunkLoadError(404)`가 터지는 이유와 해법은 무엇인가요?**
>   **A.** 배포 직전 구버전 `index.html`을 이미 내려받은 사용자가 지연 로딩 청크를 요청할 때 스토리지에서 이전 해시 파일이 지워져 발생하므로, 배포 시 최소 최근 N개 버전의 이전 해시 에셋을 삭제하지 않고 함께 유지해야 합니다.
> * **Q. `Vary: User-Agent`나 `Vary: Cookie`가 CDN 운영에서 위험한 이유와 대안은 무엇인가요?**
>   **A.** 사용자와 브라우저 버전 조합 수만큼 캐시 키가 무한히 쪼개져 적중률이 사실상 `0%`로 떨어지므로, 분기가 꼭 필요하다면 CDN 엣지에서 `X-Country-Code`나 디바이스 등급(`mobile\|desktop`) 같은 소수 값으로 정규화한 헤더만 캐시 키에 포함시켜야 합니다.
> * **Q. CDN에서 대량 무효화를 할 때 Hard Purge 대신 Soft Purge를 권장하는 이유는 무엇인가요?**
>   **A.** Hard Purge는 캐시 엔트리를 즉시 삭제해 전 세계 엣지 PoP가 동시에 오리진으로 Cold Miss 요청을 쏟아내게 만들지만, Soft Purge는 기존 값을 Stale로 표시해 `stale-while-revalidate`로 응답 지연을 막으면서 Origin Shield를 거쳐 점진적으로 재검증하기 때문입니다.

---

## 구획 6. 분산 캐시 배치 패턴과 3대 캐시 장애 방어 코디네이터 (`9.4 → 10.0`)

<a id="distributed-cache-topologies-and-races"></a>
### `9.4` Cache-Aside(Delete vs Set 경합과 지연 이중 삭제), Read/Write-Through, Write-Behind 유실 경계

평소 캐시 적중률 `99.5%`로 평온하던 서비스에서 DB를 보호하려고 붙인 Redis의 인기 상품 캐시 TTL이 만료되는 정확한 그 `1초` 찰나, 초당 수만 건의 동시 요청이 일제히 캐시 미스를 맞고 무방비 상태의 RDBMS로 돌진해 커넥션 풀을 고갈시키고 DB를 멈춰 세우는 사고가 벌어집니다. 캐시는 단순한 `GET`/`SET` 저장소가 아니라 **정합성 경합과 동시 만료 폭주를 제어하는 분산 상태 머신**으로 다뤄야 합니다.

애플리케이션과 캐시(Redis/Memcached), 원본 DB를 연결하는 배치 토폴로지는 읽기·쓰기 주도권에 따라 다음과 같이 구분됩니다.

| 배치 패턴 | 읽기·쓰기 흐름 | 장점 | 치명적 한계 및 주의점 |
| :--- | :--- | :--- | :--- |
| **Cache-Aside** *(Lazy Loading — 실무 기본)* | 앱이 캐시 먼저 조회 → 미스 시 앱이 직접 DB 조회 후 캐시 적재 / 쓰기 시 **DB 갱신 후 캐시 무효화(`DEL`)** | 필요한 데이터만 캐시에 적재, **Redis 장애 시에도 DB 직접 조회로 서비스 생존 가능**(부하 대비 필요) | 최초 조회 미스 지연, 읽기-쓰기 경합 및 동시 만료 시 스탬피드 위험 |
| **Read / Write-Through** | 앱은 캐시 계층만 호출하고, 캐시 프로바이더가 배후 DB 조회 및 동기 쓰기를 대행 | 앱 비즈니스 코드 단순화, 읽기·쓰기 일관성 경계가 단일 계층으로 모임 | 모든 쓰기가 캐시+DB 두 번의 동기 네트워크 지연을 겪음, 미사용 데이터도 캐시 오염 |
| **Write-Behind** *(Write-Back)* | 앱은 **빠른 캐시에만 쓰고 즉시 응답**, 백그라운드 워커가 모아서 DB에 비동기 배치 반영 | 낮은 쓰기 응답 지연 및 DB 쓰기 부하 대폭 압축 (좋아요 수·조회수·게임 좌표 등) | **배치 반영 전 캐시 노드가 죽으면 데이터 영구 유실**, 장애 복구 및 순서 보장 구현 복잡도 최상 |

* **Cache-Aside 쓰기 시 왜 `SET` 덮어쓰기 대신 `DEL` 무효화를 쓰는가 (Delete vs Set 경합)**
  동시에 두 쓰기 요청 `T1(가격=1000)`과 `T2(가격=2000)`가 들어왔을 때 앱이 `'DB 수정 후 캐시 SET'` 방식을 쓰면, DB에는 `T1 → T2`(`최종 2000`) 순서로 커밋되었더라도 고루틴 스케줄링이나 네트워크 지연으로 Redis에는 `T2 → T1`(`최종 1000`) 순서로 `SET`이 도착해 **TTL이 끝날 때까지 DB와 캐시가 영구 불일치**하는 역전이 일어납니다. 반면 `'DB 커밋 완료 후 캐시 DEL'`을 쓰면 도착 순서가 뒤바뀌어도 캐시가 비워지므로 다음 읽기가 최신 DB 값을 채우게 됩니다.
* **읽기-쓰기 교차 경합(Read-Write Race)과 지연 이중 삭제(Delayed Double Delete)**
  `DEL` 무효화를 사용해도 극단적인 타이밍에는 구버전 고착이 발생할 수 있습니다.
  1. 읽기 요청 `R1`이 캐시 미스를 겪고 DB에서 구버전(`1000`)을 읽은 직후, GC 멈춤이나 스케줄링 지연으로 캐시 `SET` 직전에 잠시 멈춥니다.
  2. 그 틈에 쓰기 요청 `W1`이 DB를 신버전(`2000`)으로 커밋하고 캐시 `DEL`을 완료합니다.
  3. 깨어난 `R1`이 방금 전 읽었던 구버전(`1000`)을 뒤늦게 캐시에 `SET`하면 TTL 만료 전까지 구버전이 남습니다.
  이를 보완하는 실무 패턴은 세 가지입니다.
  * **지연 이중 삭제 (Delayed Double Delete):** 쓰기 경로에서 `DB 갱신 → 즉시 캐시 DEL → 짧은 지연(R1 읽기 지연 + Read Replica 복제 지연 여유분, 예: 300~500ms) 후 2차 캐시 DEL`을 수행해 지연 적재된 구버전을 정리합니다.
  * **단조 증가 버전 / CDC 직렬화:** 데이터에 단조 증가하는 `version` 필드를 두고 캐시 쓰기 조건(Lua 스크립트 등)으로 `incoming.version > cached.version`만 허용하거나, DB의 WAL/Binlog 변경 스트림을 구독하는 **CDC(Change Data Capture)** 워커가 단일 파이프라인으로 캐시 `DEL`을 직렬화(재시도 큐 포함)합니다.
* **Write-Behind의 유실 경계**
  Write-Behind는 캐시 메모리에만 커밋된 쓰기를 모아 DB에 배치 반영하므로, 플러시 직전 캐시 프로세스 크래시나 노드 장애 시 아직 DB로 내려가지 않은 데이터가 **영구 유실(RPO > 0)**됩니다. 따라서 결제·재고 차감·원장 기록처럼 유실이 허용되지 않는 도메인에는 사용할 수 없으며, 조회수·좋아요 집계처럼 일부 유실을 감수할 수 있는 도메인에서도 Redis AOF/복제 또는 Kafka 등 내구성 있는 로그 버퍼를 결합해 유실 창을 제한해야 합니다.

---

<a id="multicore-singleflight-cache-coordinator"></a>
### `10.0` 3대 캐시 장애(Stampede · Penetration · Avalanche) 방어 코디네이터: 샤딩 `singleflight` + `context` 취소 분리 + Soft/Hard TTL 지터 + Negative Cache 구현

실무 대규모 트래픽 환경에서 반드시 방어 코드를 심어야 하는 **3대 캐시 장애와 `Go` 멀티코어 정석 해법**은 다음과 같습니다.

1. **Cache Stampede (캐시 스탬피드 / Thundering Herd — 단일 핫키 만료 동시 폭주)**
   수만 고루틴·파드가 동시에 만료된 인기 키 1개를 재계산하려고 DB 무거운 조인 쿼리를 중복 실행하는 현상입니다.
   * **해법 1 — 64-샤드 `singleflight` + `context.WithoutCancel` 취소 분리:** 동일 프로세스 내 같은 키의 동시 미스 요청을 1개의 `originLoader` 실행으로 병합합니다. 이때 단일 전역 `sync.Mutex` 하나가 전체 키 맵을 잠그면 멀티코어 환경에서 서로 다른 키 요청까지 락 경합과 CPU 캐시라인 바운싱(False Sharing)에 갇히므로, FNV-1a 해시 기반 **64-샤드 `sync.Mutex`**로 락 도메인을 분산합니다.
     특히 `Go` 서버에서는 **호출자 `context` 취소 분리(Cancellation Isolation)**가 중요합니다. 첫 번째 요청자 `C1`의 `ctx`를 `originLoader`에 그대로 넘기면, `C1`이 브라우저를 닫아 요청이 취소(`context.Canceled`)되는 순간 같은 키를 기다리던 `C2..C1000`의 공유 작업까지 전부 중단됩니다. 이를 막기 위해 `singleflight` 내부 실행에는 **`context.WithoutCancel(ctx)`**로 부모 취소 시그널을 끊고 별도 상한 타임아웃(`LoadTimeout`)만 부여하되, 대기 중인 각 호출자는 `select { case <-call.done: ... case <-ctx.Done(): ... }`로 **자신의 `ctx` 취소에 즉시 반응해 빠져나올 수 있도록** 분리합니다.
   * **해법 2 — 논리적 만료(Soft/Hard TTL) + 분산 리스(`TryAcquireLease`) + 비동기 백그라운드 갱신:** Redis 물리 TTL(`HardTTL`, 예: `300s`) 안에 더 짧은 논리적 만료 시각(`SoftTTL`, 예: `60s`)을 `Envelope` 구조체로 함께 저장합니다. `SoftTTL`이 지나면 모든 요청에는 기존 캐시본(`Stale`)을 즉시 반환해 응답 지연을 없애고, **분산 리스(`SET lease:key token NX EX 10`)를 선점한 단 1개 워커만 `context.WithoutCancel` 기반 백그라운드 고루틴(유한 세마포어 `refreshSem`으로 동시성 상한 제어)으로 조용히 DB를 재조회해 캐시를 교체**합니다. (만료 직전 확률적으로 조기 갱신하는 **PER — Probabilistic Early Recomputation** 역시 동일한 목적을 수행합니다.)
2. **Cache Penetration (캐시 관통 — DB에도 없는 키의 무한 타격)**
   공격자나 버그 있는 클라이언트가 `product_id = -9999`나 무작위 존재하지 않는 UUID를 초당 수만 번 호출하면 캐시에 적재되지 않아 모든 요청이 DB 디스크를 직접 타격합니다.
   * **해법:** 입력 형식 선검증과 함께, DB 조회 결과가 `ErrNotFound`이더라도 캐시에 짧은 수명(`NegativeTTL`, 예: `30s`)의 **`NEGATIVE_NULL` 마커를 명시적으로 저장하는 Negative Caching**을 적용하고, 앞단에 존재하는 유효 키 집합을 담은 **Bloom Filter**와 API Rate Limit을 결합해 무작위 키 공격을 메모리에서 차단합니다.
3. **Cache Avalanche (캐시 눈사태 — 대량 키 동시 만료 및 노드 불능)**
   자정 배치 작업으로 한꺼번에 적재한 50만 개 상품 캐시에 똑같이 `TTL = 3600s`를 부여하면 정확히 1시간 뒤 `01시 00분 00초`에 50만 개 키가 동시에 만료되며 DB에 부하가 집중됩니다.
   * **해법:** 모든 캐시 저장 시 고정 TTL 대신 **`baseTTL + randomJitter(0 ~ +15%)`**(`math/rand/v2`)를 더해 만료 시점을 시간축으로 분산합니다. 또한 단일 핫키 집중으로 Redis 단일 스레드 샤드 CPU가 `100%` 포화될 때를 대비해 앞단에 **샤딩 `sync.RWMutex` 기반 초단기(`1~3초`) 로컬 L1 캐시**와 서킷 브레이커를 결합해 네트워크 홉 자체를 흡수합니다.

아래는 외부 의존성 없이 `Go` 표준 라이브러리(`context`, `encoding/json`, `hash/fnv`, `math/rand/v2`, `sync`, `time`)만으로 구성한 멀티코어 분산 캐시 방어 코디네이터 구현입니다.

```go
package cachecoord

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"hash/fnv"
	"math/rand/v2"
	"sync"
	"time"
)

// ErrNotFound는 오리진 DB에 해당 키가 존재하지 않음을 나타내는 센티넬 에러입니다.
var ErrNotFound = errors.New("origin: key not found")

// DistributedKVStore는 원격 L2 분산 캐시(예: Redis)의 최소 추상 계약입니다.
type DistributedKVStore interface {
	Get(ctx context.Context, key string) ([]byte, bool, error)
	Set(ctx context.Context, key string, value []byte, ttl time.Duration) error
	Delete(ctx context.Context, key string) error
	TryAcquireLease(ctx context.Context, lockKey string, leaseTTL time.Duration) (bool, error)
}

const numShards = 64

type flightCall[T any] struct {
	done chan struct{}
	val  T
	err  error
}

type flightShard[T any] struct {
	mu    sync.Mutex
	calls map[string]*flightCall[T]
}

// ShardedSingleflight는 64개 샤드 락으로 멀티코어 락 경합을 분산하면서
// 동일 키 동시 미스를 1회 실행으로 병합하고, 호출자 ctx 취소를 공유 작업과 분리합니다.
type ShardedSingleflight[T any] struct {
	shards      [numShards]flightShard[T]
	workTimeout time.Duration
}

func NewShardedSingleflight[T any](workTimeout time.Duration) *ShardedSingleflight[T] {
	sf := &ShardedSingleflight[T]{workTimeout: workTimeout}
	for i := range sf.shards {
		sf.shards[i].calls = make(map[string]*flightCall[T])
	}
	return sf
}

func shardIndex(key string) uint32 {
	h := fnv.New32a()
	_, _ = h.Write([]byte(key))
	return h.Sum32() % numShards
}

// Do는 키당 하나의 fn만 실행합니다. 한 호출자의 ctx가 취소되어도 해당 호출자만 즉시 반환되며
// context.WithoutCancel로 분리된 공유 작업은 나머지 대기자를 위해 끝까지 진행됩니다.
func (s *ShardedSingleflight[T]) Do(
	ctx context.Context,
	key string,
	fn func(context.Context) (T, error),
) (T, error) {
	shard := &s.shards[shardIndex(key)]
	shard.mu.Lock()
	if call, ok := shard.calls[key]; ok {
		shard.mu.Unlock()
		select {
		case <-call.done:
			return call.val, call.err
		case <-ctx.Done():
			var zero T
			return zero, ctx.Err()
		}
	}

	call := &flightCall[T]{done: make(chan struct{})}
	shard.calls[key] = call
	shard.mu.Unlock()

	// 고루틴 기동 전에 취소 시그널을 분리해 추적 값(Value)은 유지하되 클라이언트 단절 전파를 차단합니다.
	detachedCtx := context.WithoutCancel(ctx)
	go func(baseCtx context.Context) {
		defer func() {
			if r := recover(); r != nil {
				call.err = fmt.Errorf("singleflight panic: %v", r)
			}
			shard.mu.Lock()
			delete(shard.calls, key)
			shard.mu.Unlock()
			close(call.done)
		}()

		workCtx := baseCtx
		if s.workTimeout > 0 {
			var cancel context.CancelFunc
			workCtx, cancel = context.WithTimeout(baseCtx, s.workTimeout)
			defer cancel()
		}
		call.val, call.err = fn(workCtx)
	}(detachedCtx)

	select {
	case <-call.done:
		return call.val, call.err
	case <-ctx.Done():
		var zero T
		return zero, ctx.Err()
	}
}

type envelopeKind string

const (
	kindValue        envelopeKind = "VALUE"
	kindNegativeNull envelopeKind = "NEGATIVE_NULL"
)

type envelope[T any] struct {
	Kind           envelopeKind `json:"kind"`
	Data           T            `json:"data,omitempty"`
	SoftExpireAtMs int64        `json:"soft_expire_at_ms"`
}

type l1Entry[T any] struct {
	env       envelope[T]
	expiresAt time.Time
}

type l1Shard[T any] struct {
	mu    sync.RWMutex
	items map[string]l1Entry[T]
}

// CachePolicy는 L1 초단기 TTL, Soft/Hard TTL, Negative TTL, 지터 비율을 정의합니다.
type CachePolicy struct {
	L1TTL       time.Duration // 핫키 Redis CPU 포화 방어용 초단기 로컬 TTL (예: 2초)
	SoftTTL     time.Duration // 논리적 신선도 수명 (예: 60초)
	HardTTL     time.Duration // Redis 물리 보관 수명 — 반드시 SoftTTL보다 길어야 함 (예: 300초)
	NegativeTTL time.Duration // ErrNotFound 마커 보관 수명 (예: 30초)
	LoadTimeout time.Duration // 분리된 오리진 조회 상한 타임아웃 (예: 5초)
	JitterRatio float64       // Avalanche 방어용 만료 분산 비율 (기본 0.15 = 최대 +15%)
}

// ResilientCacheCoordinator는 샤딩 L1 RWMutex 캐시, 샤딩 singleflight,
// context.WithoutCancel 기반 SWR 리프레시, Negative Cache, TTL 지터를 통합합니다.
type ResilientCacheCoordinator[T any] struct {
	store      DistributedKVStore
	policy     CachePolicy
	sf         *ShardedSingleflight[T]
	l1         [numShards]l1Shard[T]
	refreshSem chan struct{}
}

func NewResilientCacheCoordinator[T any](
	store DistributedKVStore,
	policy CachePolicy,
	maxBgRefresh int,
) *ResilientCacheCoordinator[T] {
	if maxBgRefresh <= 0 {
		maxBgRefresh = 32
	}
	if policy.JitterRatio <= 0 {
		policy.JitterRatio = 0.15
	}
	c := &ResilientCacheCoordinator[T]{
		store:      store,
		policy:     policy,
		sf:         NewShardedSingleflight[T](policy.LoadTimeout),
		refreshSem: make(chan struct{}, maxBgRefresh),
	}
	for i := range c.l1 {
		c.l1[i].items = make(map[string]l1Entry[T])
	}
	return c
}

// GetOrLoad는 L1 -> L2 -> 오리진 순으로 조회하며 3대 캐시 장애를 방어합니다.
func (c *ResilientCacheCoordinator[T]) GetOrLoad(
	ctx context.Context,
	key string,
	originLoader func(context.Context) (T, error),
) (T, error) {
	if env, ok := c.getL1(key); ok {
		return unwrapEnvelope(env)
	}

	raw, found, err := c.store.Get(ctx, key)
	if err == nil && found {
		var env envelope[T]
		if jsonErr := json.Unmarshal(raw, &env); jsonErr == nil {
			nowMs := time.Now().UnixMilli()
			if nowMs < env.SoftExpireAtMs {
				c.setL1(key, env)
				return unwrapEnvelope(env)
			}
			// Soft TTL은 지났으나 Hard TTL 내인 정상 값: 기존 값을 즉시 반환하고 비동기 갱신을 시도합니다.
			if env.Kind == kindValue {
				c.triggerBackgroundRefresh(ctx, key, originLoader)
				return env.Data, nil
			}
		}
	}

	// 완전 미스, L2 조회 오류, 또는 만료된 Negative 마커는 샤딩 singleflight로 병합합니다.
	return c.sf.Do(ctx, key, func(workCtx context.Context) (T, error) {
		return c.fetchAndPopulate(workCtx, key, originLoader)
	})
}

// Invalidate는 쓰기/신규 생성 경로에서 호출해 L1과 L2의 기존 값 및 Negative 마커를 즉시 제거합니다.
func (c *ResilientCacheCoordinator[T]) Invalidate(ctx context.Context, key string) error {
	shard := &c.l1[shardIndex(key)]
	shard.mu.Lock()
	delete(shard.items, key)
	shard.mu.Unlock()
	return c.store.Delete(ctx, key)
}

func (c *ResilientCacheCoordinator[T]) triggerBackgroundRefresh(
	callerCtx context.Context,
	key string,
	originLoader func(context.Context) (T, error),
) {
	select {
	case c.refreshSem <- struct{}{}:
	default:
		return // 백그라운드 갱신 워커 풀이 가득 차면 추가 기동을 흘려보내 과부하를 막습니다.
	}

	bgCtx := context.WithoutCancel(callerCtx)
	go func() {
		defer func() { <-c.refreshSem }()

		leaseCtx, cancel := context.WithTimeout(bgCtx, 2*time.Second)
		acquired, err := c.store.TryAcquireLease(leaseCtx, "lease:"+key, 10*time.Second)
		cancel()
		if err != nil || !acquired {
			return
		}

		_, _ = c.sf.Do(bgCtx, key, func(workCtx context.Context) (T, error) {
			return c.fetchAndPopulate(workCtx, key, originLoader)
		})
	}()
}

func (c *ResilientCacheCoordinator[T]) fetchAndPopulate(
	ctx context.Context,
	key string,
	originLoader func(context.Context) (T, error),
) (T, error) {
	val, err := originLoader(ctx)
	now := time.Now()

	if errors.Is(err, ErrNotFound) {
		negEnv := envelope[T]{
			Kind:           kindNegativeNull,
			SoftExpireAtMs: now.Add(c.policy.NegativeTTL).UnixMilli(),
		}
		if payload, mErr := json.Marshal(negEnv); mErr == nil {
			_ = c.store.Set(ctx, key, payload, withJitter(c.policy.NegativeTTL, c.policy.JitterRatio))
		}
		c.setL1(key, negEnv)
		var zero T
		return zero, ErrNotFound
	}
	if err != nil {
		var zero T
		return zero, err
	}

	valEnv := envelope[T]{
		Kind:           kindValue,
		Data:           val,
		SoftExpireAtMs: now.Add(c.policy.SoftTTL).UnixMilli(),
	}
	if payload, mErr := json.Marshal(valEnv); mErr == nil {
		_ = c.store.Set(ctx, key, payload, withJitter(c.policy.HardTTL, c.policy.JitterRatio))
	}
	c.setL1(key, valEnv)
	return val, nil
}

func (c *ResilientCacheCoordinator[T]) getL1(key string) (envelope[T], bool) {
	if c.policy.L1TTL <= 0 {
		return envelope[T]{}, false
	}
	shard := &c.l1[shardIndex(key)]
	shard.mu.RLock()
	entry, ok := shard.items[key]
	shard.mu.RUnlock()
	if !ok || time.Now().After(entry.expiresAt) {
		// 읽기 경로에서 RLock->Lock 업그레이드 경합을 피하기 위해 만료 엔트리는 다음 setL1 덮어쓰기에 맡깁니다.
		return envelope[T]{}, false
	}
	return entry.env, true
}

func (c *ResilientCacheCoordinator[T]) setL1(key string, env envelope[T]) {
	if c.policy.L1TTL <= 0 {
		return
	}
	shard := &c.l1[shardIndex(key)]
	shard.mu.Lock()
	shard.items[key] = l1Entry[T]{
		env:       env,
		expiresAt: time.Now().Add(c.policy.L1TTL),
	}
	shard.mu.Unlock()
}

func unwrapEnvelope[T any](env envelope[T]) (T, error) {
	if env.Kind == kindNegativeNull {
		var zero T
		return zero, ErrNotFound
	}
	return env.Data, nil
}

func withJitter(base time.Duration, ratio float64) time.Duration {
	if base <= 0 || ratio <= 0 {
		return base
	}
	maxExtra := max(int64(1), int64(float64(base)*ratio))
	return base + time.Duration(rand.Int64N(maxExtra+1))
}
```

트레이드오프 측면에서 논리적 만료(SWR)나 로컬 L1 + 분산 L2 다계층 캐시를 도입하면 스탬피드와 Redis 단일 샤드 CPU `100%` 포화(단일 초인기 핫키에 초당 수십만 요청이 몰릴 때 DB보다 먼저 단일 스레드 기반 Redis 샤드 CPU가 포화되는 현상)까지 돌파할 수 있습니다. 그러나 계층이 늘어날수록 수정 직후 짧은 시간 동안 사용자마다 구버전 데이터를 보게 되는 **최종 정합성 지연 창(Staleness Window)**이 넓어집니다. 따라서 재고 최종 차감이나 잔액 출금 검증처럼 단 `1ms`의 오차도 허용되지 않는 판단은 캐시 값을 기준으로 내려서는 안 되며 반드시 원본 DB의 원자적 연산과 잠금에서 확정해야 합니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 읽기 대 쓰기 비율이 높고 약간의 지연 정합성이 허용되는 조회 화면은 **Cache-Aside + TTL 지터 + 샤딩 `singleflight`**를 기본 골격으로 삼습니다. 단일 속보·타임딜 상품처럼 **특정 키 1개에 트래픽이 극단적으로 쏠려 Redis 단일 샤드 네트워크/CPU조차 버거울 때**는 각 앱 프로세스 메모리에 **`1~3초`짜리 초단기 로컬 L1 캐시**를 얹어 네트워크 홉 자체를 흡수합니다.
* **면접·실무 함정 (Negative Caching 무효화 누락과 메모리 Eviction 공격):** 존재하지 않는 상품 조회를 막으려고 `NEGATIVE_NULL` 마커를 `5분`간 캐싱해 두었는데 `10초` 뒤 관리자가 실제로 그 ID의 상품을 신규 등록하면, 생성 경로에서 `Invalidate`(`DEL`) 호출을 누락했을 때 등록된 상품이 `5분` 내내 `404`로 뜨는 버그가 생깁니다. 또한 공격자가 매번 완전히 다른 난수 키 수억 개를 생성해 찌르면 Negative Caching이 오히려 Redis 메모리를 쓰레기 마커로 가득 채워 정상 키들을 축출(Eviction)시키므로, 무작위 키 공격에는 Negative Caching 단독이 아니라 앞단 **Bloom Filter**와 API 인증·Rate Limit을 결합해야 합니다.

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **분산 캐시 배치 · 정합성** | Cache-Aside(`DEL` 무효화), Read/Write-Through, Write-Behind(비동기 배치) | 동시 쓰기 `SET` 역전으로 영구 불일치, 읽기 지연 후 구버전 `SET` 고착(Read-Write Race), Write-Behind 노드 장애 시 데이터 유실 | 쓰기 시 `DEL` + 지연 이중 삭제(Delayed Double Delete) 또는 단조 버전/CDC 직렬화, 유실 불가 데이터는 Write-Behind 금지 |
| **Stampede · `singleflight`** | 64-샤드 `singleflight` + `context.WithoutCancel` 분리 + Soft/Hard TTL + 분산 리스 SWR | 인기 키 만료 찰나 동시 DB 돌진, 1번 클라이언트 취소가 공유 작업 전체를 중단시켜 1,000명 동시 실패 | 샤딩 락으로 경합 분산, `context.WithoutCancel` + `LoadTimeout` 분리, Soft 만료 시 Stale 즉시 응답 + 리스 워커 백그라운드 갱신 |
| **Penetration · Avalanche** | 입력 선검증 + Bloom Filter + Negative Caching(`ErrNotFound`), TTL 지터(`0~+15%`), 초단기 L1 | 없는 키 반복 조회로 DB 관통, 생성 시 `DEL` 누락으로 `404` 고착, 난수 키 Eviction 공격, 배치 동일 TTL 동시 만료 눈사태 | 생성 경로 `Invalidate` 강제, Bloom Filter+Rate Limit 결합, `math/rand/v2` TTL 지터 + `sync.RWMutex` 샤딩 L1(`1~3초`) |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Cache-Aside 패턴에서 데이터를 수정할 때 캐시를 바로 `SET`으로 덮어쓰지 않고 `DEL`로 지우는 이유는 무엇인가요?**
>   **A.** 동시 쓰기 요청 `T1`, `T2`가 DB에 커밋된 순서와 캐시에 `SET`이 도착하는 순서가 네트워크 지연으로 뒤바뀌면 TTL이 끝날 때까지 캐시와 DB가 영구 불일치할 수 있으므로, 커밋 후 캐시를 삭제(`DEL`)해 다음 읽기가 최신 값을 적재하게 만드는 편이 안전하기 때문입니다.
> * **Q. `DEL`을 쓰는데도 읽기-쓰기 교차 경합으로 구버전이 캐시에 고착되는 현상은 어떻게 막나요?**
>   **A.** 읽기 요청이 DB에서 구버전을 읽은 뒤 지연되었다가 쓰기 `DEL` 이후에 캐시를 채우는 역전을 정리하기 위해 DB 갱신 후 짧은 대기 뒤 한 번 더 삭제하는 지연 이중 삭제(Delayed Double Delete)를 적용하거나, 단조 증가 버전 비교·CDC 단일 파이프라인 직렬화로 덮어쓰기를 차단합니다.
> * **Q. `Go`의 `singleflight` 구현에서 첫 번째 요청자의 `context`를 그대로 공유 조회 함수에 전달하면 안 되는 이유는 무엇인가요?**
>   **A.** 첫 번째 요청자가 연결을 끊거나 타임아웃으로 `ctx`가 취소될 때 같은 키를 기다리던 나머지 수백 개의 대기 요청까지 함께 `context.Canceled`로 연쇄 실패하므로, 공유 작업은 `context.WithoutCancel`과 별도 상한 타임아웃으로 분리하고 각 대기자는 자신의 `ctx.Done()`으로만 탈출해야 합니다.
> * **Q. Negative Caching을 도입했을 때 발생할 수 있는 두 가지 실무 부작용과 대응책은 무엇인가요?**
>   **A.** 첫째로 신규 데이터 생성 시 `DEL` 무효화를 빼먹으면 `NegativeTTL` 동안 `404`가 고착되므로 쓰기·생성 경로에서 반드시 캐시를 삭제해야 하며, 둘째로 공격자가 매번 다른 난수 키를 대량 요청하면 빈 마커가 캐시 메모리를 채워 정상 키를 축출하므로 앞단에 Bloom Filter와 Rate Limit을 결합해야 합니다.

---

## 부록 A. 전송 지연 · 프록시 파싱 불일치 · FFI/RPC 병목 · 캐시 붕괴 역추적 치트시트

장애 상황에서 관측되는 증상 신호로부터 네트워크 전송, 프록시 파싱, 언어 경계/RPC, 분산 캐시 4개 축의 근본 원인을 역추적하기 위한 실무 대응표입니다.

| 장애 영역 | 관측 증상 신호 | 근본 원인 후보 | 즉시 확인 지표 · 진단 포인트 | 근본 조치 |
| :--- | :--- | :--- | :--- | :--- |
| **전송 지연** | 대역폭 대비 단일 연결 처리량 정체, 간헐적 `~40ms` P99 지연 스파이크, 무선망 로딩 급락 | TCP Window Scale 미협상(`64KiB/RTT` 상한), Nagle + Delayed ACK 충돌, 손실 기반 CUBIC의 무선 패킷 손실 과잉 감속, HTTP/2 단일 TCP HOL Blocking | `ss -ti`(cwnd·rwnd·rtt·retrans), `sysctl net.ipv4.tcp_congestion_control`, `TCP_NODELAY` 적용 여부, 패킷 손실률 | 엣지 BBR + `fq` 큐잉 디시플린 적용, 저지연 API 소켓 `TCP_NODELAY` 활성화, 외부 엣지 HTTP/3(QUIC) + HTTP/2 이중 스택 운영 |
| **프록시 파싱 불일치** | gRPC 파드 증설 후 신규 파드 트래픽 `0건`, 간헐적 타인 응답 혼입·세션 탈취, Rate Limit 우회 | L4 LB의 HTTP/2 영구 TCP 연결 고착, 프록시(`Content-Length`)와 백엔드(`Transfer-Encoding`) 파서 불일치(Request Smuggling), `X-Forwarded-For` 왼쪽 값 신뢰 | 파드별 활성 TCP 연결 수 편차, 프록시·백엔드 HTTP 버전(`1.1` vs `2`), `CL`+`TE` 동시 포함 요청 로그, `XFF` 홉 수 설정 | gRPC는 Envoy L7 프록시·클라이언트 LB·`MAX_CONNECTION_AGE`(`GOAWAY`) 적용, 백엔드 구간 HTTP/2 통일 및 `CL`+`TE` 공존 거부, `XFF` 오른쪽 신뢰 홉 역산 |
| **FFI / RPC 병목** | CPU 여유가 있는데도 RPC 처리량 정체 및 고루틴·스레드 수 급증, 메모리 할당(GC) 폭주 | `cgo`/FFI 경계 잦은 호출에 따른 OS 스레드 피닝 및 스택 전환 비용, 대용량 직렬화·복사 오버헤드, RPC 커넥션 풀 고갈 및 데드라인 미전파 | Go `pprof` CPU/Mutex/Goroutine 프로파일, `cgo` 호출 빈도, gRPC 풀 대기 시간, 직렬화 할당 바이트(`alloc_space`) | FFI 호출 배치화(호출 횟수 축소) 또는 순수 Go 전환, 직렬화 버퍼 재사용(`sync.Pool`)·스트리밍 분할, RPC 호출마다 명시적 `context.WithTimeout` 및 백프레셔 상한 부여 |
| **캐시 붕괴 역추적** | 특정 시점 DB CPU/커넥션 급등, 수정 후 구버전 영구 노출, 배포 직후 `ChunkLoadError`, 타인 화면 노출 | 핫키 만료 Stampede + `ctx` 연쇄 취소, 난수 키 Penetration, 배치 동일 TTL Avalanche, `SET` 역전/Read-Write 경합, `Set-Cookie` 응답 `public` 캐싱, 구버전 해시 조기 삭제 | Redis 키 히트율·Eviction 수·샤드 CPU, `Vary` 헤더 조합 수, `Cache-Control`·`Set-Cookie` 동시 출력 여부, DB `not found` 쿼리 비율 | 64-샤드 `singleflight` + `context.WithoutCancel` + Soft/Hard TTL 지터, Bloom Filter + Negative Cache(`Invalidate` 필수), 쓰기 `DEL` + 지연 이중 삭제, 인증 응답 `private, no-store` 강제 및 이전 N개 정적 에셋 보존 |
