# 분산 합의 · 레질리언스 · 결정론적 검증 인터뷰·실무 가이드북

이 문서는 단일 노드 스토리지 엔진과 네트워크·다계층 캐시 기저를 넘어, 여러 노드에 걸친 데이터 복제 지연과 일관성 해싱(`0.0 → 0.6`), 논리 시계(`Lamport` · `HLC`)와 CAP·PACELC 정합성 경계(`1.2 → 1.8`), Split-Brain 방어와 `Raft` 합의 · `Fencing Token` · 정식 `Saga` 오케스트레이터(`2.4 → 4.0`), 유량 제어와 `Circuit Breaker` · `Bulkhead` 연쇄 장애 격리(`4.6 → 5.6`)를 거쳐 속성 기반 테스트(PBT) · 변이 테스트(Mutation) · 결정론적 시뮬레이션(DST) · Shadow Traffic 대사 엔진(`6.2 → 10.0`)까지 분산 시스템의 정합성과 검증 체계를 하나의 인과 흐름으로 해부하는 **선형 가이드북**입니다.

## 이 문서의 사용법

- **선행·문서 간 경계:** 단일 DB 내부의 WAL · Buffer Pool · MVCC · 격리 수준 · 락 계층은 선행 문서 `02`(스토리지·쿼리 엔진)에, TCP 흐름·혼잡 제어 · HTTP/2·3 · L4/L7 로드밸런싱 · CDN·분산 캐시 배치 패턴은 선행 문서 `03`(네트워크·캐시)에 위임합니다. Go 런타임의 GMP 스케줄러 · 메모리 모델 · 채널 · `context` 전파 규율은 [`languages/go.md`](../../languages/go.md)를, Rust 소유권 · Typestate · 비동기 `Future`/`Pin` · `unsafe` 경계는 [`languages/rust.md`](../../languages/rust.md)를 선행 기저로 참조합니다.
- **적용 언어 배정 근거:** 분산 상태 · 동시성 · 레질리언스 영역(`Part 1 ~ Part 2` 전반)은 고루틴·채널·`context` 취소 트리와 `sync/atomic` · `sync.RWMutex` 기반 동시 상태 머신(해시 링 · HLC · Raft · Fencing · Saga · Rate Limiter · Circuit Breaker · Bulkhead)을 외부 의존성 없이 표준 라이브러리만으로 명료하게 구현할 수 있는 **`Go`**를 사용합니다. 반면 결정론적 검증 · PBT · DST 엔진 영역은 소유권과 타입 상태(Typestate), 시드 고정 의사 난수, 제어된 비동기 시뮬레이션 스케줄링, 무할당 상태 검증을 컴파일 타임 불변식으로 고정하기 유리한 **`Rust`**를 사용합니다.
- **읽는 법:** 시간이 부족할 때는 각 구획 말미의 `10초 치트시트 & 면접 방어선` 표와 꼬리질문 방어선만 먼저 확인해도 핵심 불변식을 빠르게 복기할 수 있습니다.

---

## 목차

- Part 1. 분산 복제·샤딩, 논리 시계(`HLC`), 정족수 합의(`Raft`)와 `Saga`
  - 구획 1. 복제 지연 이상현상, 가상 노드 해싱 링, `Lamport`/`HLC`와 CAP/PACELC (`0.0 → 1.8`)
    - [`0.0` [Bridge 0] 비동기 복제 지연 이상현상(Read-Your-Writes · Monotonic Reads 위반과 LSN 세션 피닝)](#replication-lag-anomalies-and-lsn-pinning)
    - [`0.6` 가상 노드(Virtual Nodes) 일관성 해싱 링과 Bounded Load 핫스팟 완화 구현](#consistent-hashing-virtual-nodes-bounded-load)
    - [`1.2` 물리 시계 역행 한계와 단조/벽시계 분리, `Lamport` · `HLC`(Hybrid Logical Clock) 멀티코어 안전 구현](#physical-clocks-lamport-and-hlc)
    - [`1.8` 선형성(Linearizability) 비용과 CAP · PACELC 정리의 실무 설계 적용](#linearizability-cap-and-pacelc)
  - 구획 2. Split-Brain · 정족수 · `Raft` 합의 모델과 `Fencing Token` · 정식 `Saga` (`2.4 → 4.0`)
    - [`2.4` [Bridge 1] Split-Brain 방어와 정족수(`W + R > N`) 정합성 한계(Sloppy Quorum · Read Repair)](#split-brain-and-quorum-limits)
    - [`3.0` `Raft` 합의 상태 머신: Term 단조 불변식, Leader Election 로그 최신성 검증, Log Matching 과반 커밋 구현](#raft-consensus-state-machine)
    - [`3.5` 분산 락의 착각(GC/스케줄링 지연 만료)과 단조 증가 `Fencing Token` 스토리지 원자 검증](#distributed-lock-fallacy-and-fencing-token)
    - [`4.0` 2PC 블로킹 한계와 영속 상태 로그 기반 정식 `Saga` 오케스트레이터(순방향 재시도 · 역방향 멱등 보상 · Pivot 단계)](#saga-orchestrator-and-compensating-tx)
- Part 2. 연쇄 장애 격리와 멀티코어 레질리언스
  - 구획 3. 유량 제어(`Rate Limit`)와 `Circuit Breaker` · `Bulkhead` (`4.6 → 5.6`)
    - [`4.6` [Bridge 2] 재시도 폭풍(Retry Storm), 지수 백오프 Full Jitter, 계층형 `context` 데드라인 예산](#retry-storm-jitter-and-deadline-budget)
    - [`5.1` 유량 제어 알고리즘(고정/슬라이딩 윈도우 vs Token Bucket · GCRA) 멀티코어 안전 구현](#rate-limiting-token-bucket-and-gcra)
    - [`5.6` `sync/atomic` · `RWMutex` · `context` 기반 `CircuitBreaker`(Half-Open 단일 프로브 제한)와 세마포어 `Bulkhead` 구현](#circuit-breaker-and-bulkhead-isolation)
- Part 3. 결정론적 검증 공학(Deterministic Verification Engineering)
  - 구획 4. 상태 머신 정형 불변식, 속성 기반 테스트(PBT + Shrinking), 변이 테스트·퍼징 (`6.2 → 7.8`)
    - [`6.2` [Bridge 3] 예제 기반 테스트의 한계와 상태 머신 정형 불변식(Safety vs Liveness, LTL 직관, 참조 모델 동치성)](#formal-invariants-safety-vs-liveness)
    - [`7.0` 속성 기반 테스트(Property-Based Testing) 생성기와 최소 반례 자동 축소(Shrinking 트리 탐색) 엔진 구현](#property-based-testing-and-shrinking)
    - [`7.8` 테스트 감사 공학: 변이 테스트(Mutation Testing으로 AI/개발자의 약화된 Assertion 감사) 및 구조 인지 Fuzzing](#mutation-testing-and-structure-fuzzing)
  - 구획 5. 단일 스레드 결정론적 시뮬레이션 테스팅(DST) 재현 엔진 (`8.4 → 9.2`)
    - [`8.4` [Bridge 4] 비결정성 3요소(벽시계 · 스케줄러 · 소켓) 박리와 FoundationDB/TigerBeetle식 DST 설계 원리](#deterministic-simulation-testing-principles)
    - [`9.2` 단일 스레드 결정론적 시뮬레이션 테스팅(DST) 엔진 구현: 가상 시계 · 시드 PRNG · 네트워크 분할/드롭/재정렬 주입 및 `u64` 시드 재현](#single-threaded-dst-engine-implementation)
  - 구획 6. 무중단 마이그레이션과 Shadow Traffic 동등성 대사 (`9.6 → 10.0`)
    - [`9.6` 무중단 마이그레이션 본선 무영향 Shadow Traffic 미러링(Bounded 비동기 드롭 채널 · 타임아웃 · 부수효과 격리)](#shadow-traffic-tap-isolation)
    - [`10.0` 비결정 필드 정규화 기반 Shadow Traffic 동등성 대사기(Reconciler)와 점진적 Cutover 판정 게이트 구현](#shadow-diff-equivalence-reconciler)
- 부록 A. 분산 정합성 · 레질리언스 · 결정론적 검증(PBT/Mutation/DST/Shadow) 아키텍처 매트릭스

---

# Part 1. 분산 복제·샤딩, 논리 시계(`HLC`), 정족수 합의(`Raft`)와 `Saga`

## 구획 1. 복제 지연 이상현상, 가상 노드 해싱 링, `Lamport`/`HLC`와 CAP/PACELC (`0.0 → 1.8`)

<a id="replication-lag-anomalies-and-lsn-pinning"></a>
### `0.0` [Bridge 0] 비동기 복제 지연 이상현상(Read-Your-Writes · Monotonic Reads 위반과 LSN 세션 피닝)

선행 문서 `02`에서 다룬 WAL · MVCC · 격리 수준은 단일 데이터베이스 노드 내부에서 성립하는 물리적 순서와 정합성 보장입니다. 또한 `03`에서 살펴본 다계층 캐시와 L7 라우팅을 넘어, 읽기·쓰기 한계를 돌파하려고 데이터를 여러 노드로 복제·분할하는 순간 단일 진실 공급원(Single Source of Truth)과 시간 순서가 깨지는 분산 시스템 고유의 이상현상이 등장합니다.

단일 DB의 읽기 부하를 분산하려고 비동기 읽기 전용 레플리카(Read Replica)를 추가하면, 사용자가 프로필을 수정하고 화면을 새로고침했을 때 방금 바꾼 내용이 이전 값으로 되돌아가는 유실 착시가 발생합니다. 리더가 모든 쓰기를 처리한 뒤 WAL/Binlog 스트림을 팔로워(레플리카)에 비동기로 전송하면 평시에는 수 밀리초 이내에 따라잡지만, 대량 배치 작업이나 네트워크 지연이 겹치면 **복제 지연(Replication Lag)**이 수 초 이상 벌어지기 때문입니다.

**Single-Leader 비동기 복제의 2대 읽기 이상현상과 실무 해법**

1. **Read-after-Write (Read-Your-Writes) 불일치:** 작성자가 리더에 글을 쓴 직후 이어진 조회 요청이 아직 WAL 변경분을 적용하지 못한 팔로워로 라우팅되어 방금 저장한 데이터가 없는 것처럼 보이는 현상입니다.
   * **해법:** 본인이 데이터를 수정한 뒤 일정 시간(예: `5초`) 동안은 해당 사용자의 조회만 리더로 고정 라우팅하거나, 쓰기 직후 리더가 반환한 **WAL LSN(또는 MySQL GTID) 워터마크**를 클라이언트 세션·토큰에 실어 보냅니다. 이후 조회 시 팔로워가 자신의 적용 완료 LSN이 그 워터마크 이상에 도달했을 때만 응답하게 하며, 짧은 대기 한계 내에 따라잡지 못하면 리더로 폴백합니다.
2. **Monotonic Reads(단조 읽기) 위반:** 사용자가 새로고침을 두 번 눌렀을 때 첫 요청은 지연이 `10ms`인 팔로워 A에서 최신 댓글을 읽었는데, 두 번째 요청은 지연이 `2초`인 팔로워 B로 배정되어 이미 봤던 댓글이 사라지며 시간이 거꾸로 흐르는 현상입니다.
   * **해법:** 조회 요청을 무작위 라운드 로빈으로 분산하지 않고 `userId`나 세션 키 해시를 기준으로 **동일 사용자는 항상 같은 팔로워 노드를 바라보도록(Sticky Routing)** 고정합니다.

```go
package main

import (
	"context"
	"fmt"
	"hash/fnv"
	"sync/atomic"
	"time"
)

// ReplicaNode는 비동기 WAL 스트림을 적용하는 읽기 전용 팔로워 노드를 모델링합니다.
type ReplicaNode struct {
	ID         string
	appliedLSN atomic.Uint64
}

// LSNReplicaRouter는 Read-Your-Writes(WAL LSN 워터마크)와
// Monotonic Reads(세션 해시 기반 Sticky Routing)를 결합한 라우터입니다.
type LSNReplicaRouter struct {
	leaderID string
	replicas []*ReplicaNode
}

func NewLSNReplicaRouter(leaderID string, replicas []*ReplicaNode) *LSNReplicaRouter {
	return &LSNReplicaRouter{leaderID: leaderID, replicas: replicas}
}

// pickStickyReplica는 동일 사용자 세션이 항상 같은 팔로워를 보게 하여 시간 역행(Monotonic Reads 위반)을 막습니다.
func (r *LSNReplicaRouter) pickStickyReplica(sessionKey string) *ReplicaNode {
	h := fnv.New32a()
	_, _ = h.Write([]byte(sessionKey))
	idx := int(h.Sum32()) % len(r.replicas)
	return r.replicas[idx]
}

// RouteRead는 세션이 요구하는 minLSN 이상을 적용한 팔로워를 반환하며,
// 대기 한계(ctx) 내에 따라잡지 못하면 리더 노드로 폴백합니다.
func (r *LSNReplicaRouter) RouteRead(ctx context.Context, sessionKey string, minLSN uint64) string {
	if len(r.replicas) == 0 {
		return r.leaderID
	}

	target := r.pickStickyReplica(sessionKey)
	if minLSN == 0 || target.appliedLSN.Load() >= minLSN {
		return target.ID
	}

	// 팔로워가 워터마크에 도달할 때까지 짧게 폴링 대기 후, 시간 초과 시 리더로 폴백합니다.
	ticker := time.NewTicker(2 * time.Millisecond)
	defer ticker.Stop()

	for {
		select {
		case <-ctx.Done():
			return r.leaderID
		case <-ticker.C:
			if target.appliedLSN.Load() >= minLSN {
				return target.ID
			}
		}
	}
}

func main() {
	repA := &ReplicaNode{ID: "replica-a"}
	repB := &ReplicaNode{ID: "replica-b"}
	repA.appliedLSN.Store(100)
	repB.appliedLSN.Store(95)

	router := NewLSNReplicaRouter("leader-primary", []*ReplicaNode{repA, repB})

	// 방금 리더에서 LSN=105를 쓴 직후 조회 시, 지연된 팔로워 대신 리더로 안전하게 폴백합니다.
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Millisecond)
	defer cancel()

	selected := router.RouteRead(ctx, "user:42", 105)
	fmt.Printf("lagging replica fallback -> %s\n", selected)

	// 팔로워가 워터마크 이상으로 따라잡으면 다시 Sticky 팔로워가 처리합니다.
	repA.appliedLSN.Store(105)
	repB.appliedLSN.Store(105)
	selected = router.RouteRead(context.Background(), "user:42", 105)
	fmt.Printf("caught-up sticky replica -> %s\n", selected)
}
```

**면접·실무 함정 (레플리카를 백업으로 착각하는 실수)**

개발자가 실수로 리더 DB에서 `WHERE` 절 없는 `DELETE FROM users`를 실행하면, 복제 스트림을 타고 `0.1초` 만에 모든 읽기 레플리카의 데이터도 함께 삭제됩니다. 레플리카는 **노드 장애 대비 고가용성(HA)** 수단일 뿐 인적·논리적 재해 복구 수단이 아니므로, 반드시 스냅샷 백업과 WAL 아카이빙을 결합한 시점 복구(**PITR**, Point-In-Time Recovery) 체계를 별도로 갖추어야 합니다.

---

<a id="consistent-hashing-virtual-nodes-bounded-load"></a>
### `0.6` 가상 노드(Virtual Nodes) 일관성 해싱 링과 Bounded Load 핫스팟 완화 구현

읽기 분산에 이어 쓰기 용량까지 단일 노드의 한계에 도달해 `hash(userId) % N` 공식으로 데이터를 `N`대의 샤드에 나누어 담으면, 장애나 증설로 노드 수 `N`이 `N + 1`로 바뀌는 순간 기존 키의 대다수(`N / (N + 1)` 비율)가 일제히 소속 노드가 뒤바뀌며 대규모 데이터 이주 폭풍이 터집니다. 데이터를 여러 샤드로 분할할 때는 먼저 샤딩 키 설계 방식을 정확히 구분해야 합니다.

**샤딩(파티셔닝) 키 설계 — Range vs Hash**

| 분할 방식 | 라우팅 기준 | 강점 | 구조적 약점 및 장애 패턴 |
| :--- | :--- | :--- | :--- |
| **Range 기반** | 정렬된 연속 키 구간 (`일자`, `지역`, `ID 구간`) | 기간·범위 스캔(`BETWEEN`)을 단일 또는 인접 샤드 안에서 처리 가능 | **시간축 쓰기 핫스팟:** 오늘 날짜 로그·주문이 오직 최신 구간을 맡은 샤드 1대에만 집중되어 나머지 노드가 놀아도 병목 발생 |
| **Hash 기반** | 키에 해시 함수를 적용해 균등 분산 | 순차 ID나 타임스탬프가 들어와도 전체 샤드에 쓰기 부하가 고르게 퍼짐 | **범위 조회 파괴:** 정렬 순서가 흩어지므로 범위 조건 쿼리는 모든 샤드에 동시에 물어보고 병합하는 **Scatter-Gather** 비용 지불 |

**노드 증감 충격을 흡수하는 Consistent Hashing(안정 해시)과 핫키 편중 방어**

단순 나머지 연산(`hash % N`) 대신 해시 출력 공간(`0 ~ 2^32 - 1`)을 둥근 고리(Ring)로 이어 붙이고, 서버 노드와 데이터 키를 동일한 해시 함수로 고리 위에 배치한 뒤 **키 위치에서 시계 방향으로 가장 먼저 만나는 노드**에 데이터를 할당합니다.

1. **가상 노드(Virtual Nodes, `vnodes`):** 물리 노드 수가 적으면 고리 위 간격이 불균등하게 쪼개지고 특정 노드가 죽었을 때 바로 다음 노드 하나가 부하를 전부 떠안게 됩니다. 물리 노드 1대당 `100 ~ 200개`의 가상 토큰(`nodeA#vnode-0` ... `nodeA#vnode-149`)을 고리 전역에 고르게 흩뿌리면 데이터 편차가 사라지고, 노드 1대 추가·제거 시 전체 데이터 중 **이론적 최소치인 약 `1 / N` 분량만 인접 노드로 이동**합니다.
2. **유명인(Celebrity) 핫키 한계와 Salted Write Sharding:** 안정 해시를 써도 특정 유명인의 단일 게시물 키(`post:777`) 하나에 초당 50만 건의 좋아요·조회가 몰리면 결국 동일 해시값을 가지므로 특정 샤드 1대가 과부하로 죽습니다. 쓰기 부하 자체를 분산해야 하는 카운터성 데이터는 애플리케이션에서 핫키 뒤에 `0 ~ 15` 사이의 난수 접미사(`post:777#0` ~ `post:777#15`)를 붙여 **쓰기를 16개 샤드로 강제 분산(Salted Write Sharding)**하고, 읽을 때만 16개 부분 합을 모아 합산하는 계층적 우회를 사용합니다.
3. **Bounded Load(유계 부하) 일관성 해싱:** 무상태 라우팅이나 분산 캐시 계층에서 특정 핫키가 쏠릴 때는 각 노드의 동시 부하(`activeLoad`)가 클러스터 평균 부하의 일정 배수(예: `loadFactor = 1.25`, `cap = ceil((totalLoad + 1) * loadFactor / nodeCount)`)를 넘지 않도록 제한합니다. 1차 대상 노드가 이미 용량 상한에 도달했다면 시계 방향으로 다음 가용 노드를 선택해 우회함으로써 연쇄 과부하를 차단합니다(단, 상태 저장 샤드에 적용할 때는 읽기 경로가 우회 노드를 포함하도록 복제·탐색 범위를 함께 설계해야 합니다).

```go
package main

import (
	"crypto/sha256"
	"encoding/binary"
	"errors"
	"fmt"
	"math"
	"slices"
	"sort"
	"strconv"
	"sync"
)

var ErrNoNodesAvailable = errors.New("hash ring: no nodes available")

type ringEntry struct {
	hash   uint32
	nodeID string
}

// BoundedHashRing은 가상 노드(vnodes)와 Bounded Load(유계 부하) 우회를 결합한
// 스레드 안전 일관성 해시 링 라우터입니다.
type BoundedHashRing struct {
	mu          sync.RWMutex
	vnodes      int
	loadFactor  float64 // 예: 1.25 -> 노드당 평균 부하의 125% 초과 시 다음 노드로 우회
	ring        []ringEntry
	nodes       map[string]struct{}
	activeLoads map[string]int64
	totalLoad   int64
}

func NewBoundedHashRing(vnodes int, loadFactor float64) *BoundedHashRing {
	if vnodes <= 0 {
		vnodes = 150
	}
	if loadFactor < 1.0 {
		loadFactor = 1.25
	}
	return &BoundedHashRing{
		vnodes:      vnodes,
		loadFactor:  loadFactor,
		nodes:       make(map[string]struct{}),
		activeLoads: make(map[string]int64),
	}
}

func hashUint32(key string) uint32 {
	sum := sha256.Sum256([]byte(key))
	return binary.BigEndian.Uint32(sum[:4])
}

func (r *BoundedHashRing) AddNode(nodeID string) {
	r.mu.Lock()
	defer r.mu.Unlock()

	if _, exists := r.nodes[nodeID]; exists {
		return
	}
	r.nodes[nodeID] = struct{}{}
	r.activeLoads[nodeID] = 0

	for i := range r.vnodes {
		vkey := nodeID + "#vnode-" + strconv.Itoa(i)
		r.ring = append(r.ring, ringEntry{hash: hashUint32(vkey), nodeID: nodeID})
	}
	slices.SortFunc(r.ring, func(a, b ringEntry) int {
		if a.hash < b.hash {
			return -1
		}
		if a.hash > b.hash {
			return 1
		}
		return 0
	})
}

func (r *BoundedHashRing) RemoveNode(nodeID string) {
	r.mu.Lock()
	defer r.mu.Unlock()

	if _, exists := r.nodes[nodeID]; !exists {
		return
	}
	delete(r.nodes, nodeID)
	r.totalLoad -= r.activeLoads[nodeID]
	delete(r.activeLoads, nodeID)

	filtered := r.ring[:0]
	for _, e := range r.ring {
		if e.nodeID != nodeID {
			filtered = append(filtered, e)
		}
	}
	r.ring = filtered
}

// AcquireNode는 핫키 편중으로 특정 노드가 상한(cap)을 초과하면 시계 방향 다음 노드로 우회합니다.
func (r *BoundedHashRing) AcquireNode(routingKey string) (string, error) {
	r.mu.Lock()
	defer r.mu.Unlock()

	n := len(r.nodes)
	if n == 0 || len(r.ring) == 0 {
		return "", ErrNoNodesAvailable
	}

	target := hashUint32(routingKey)
	start := sort.Search(len(r.ring), func(i int) bool {
		return r.ring[i].hash >= target
	})
	if start == len(r.ring) {
		start = 0 // 링 끝을 넘으면 0번 인덱스로 순환(Wrap-around)
	}

	// Mirrokni et al. Bounded Load 상한: ceil((totalLoad + 1) * loadFactor / N)
	maxCap := int64(math.Ceil(float64(r.totalLoad+1) * r.loadFactor / float64(n)))
	fallback := r.ring[start].nodeID

	seen := make(map[string]struct{}, n)
	for offset := range len(r.ring) {
		idx := (start + offset) % len(r.ring)
		cand := r.ring[idx].nodeID
		if _, checked := seen[cand]; checked {
			continue
		}
		seen[cand] = struct{}{}

		if r.activeLoads[cand] < maxCap {
			r.activeLoads[cand]++
			r.totalLoad++
			return cand, nil
		}
		if len(seen) == n {
			break
		}
	}

	// 경계 조건 방어를 위해 1차 노드로 폴백합니다.
	r.activeLoads[fallback]++
	r.totalLoad++
	return fallback, nil
}

func (r *BoundedHashRing) ReleaseNode(nodeID string) {
	r.mu.Lock()
	defer r.mu.Unlock()

	if load, ok := r.activeLoads[nodeID]; ok && load > 0 {
		r.activeLoads[nodeID]--
		r.totalLoad--
	}
}

func main() {
	ring := NewBoundedHashRing(150, 1.25)
	ring.AddNode("shard-1")
	ring.AddNode("shard-2")
	ring.AddNode("shard-3")

	dist := make(map[string]int)
	for range 12 {
		node, err := ring.AcquireNode("post:777") // 동일 핫키 집중 요청 시뮬레이션
		if err != nil {
			panic(err)
		}
		dist[node]++
	}
	fmt.Printf("bounded load distribution for hotkey: %v\n", dist)
}
```

**트레이드오프 및 실무 선택 기준**

* **트레이드오프:** 샤딩은 단일 노드의 디스크·쓰기 한계를 수평으로 확장해 주지만, 샤드를 넘어서는 **교차 조인(Cross-Shard Join), 외래키 제약, 단일 로컬 ACID 트랜잭션**을 모두 포기하게 만듭니다. 샤딩 키와 무관한 보조 조건(예: `userId`로 샤딩된 주문 테이블을 `merchantId`로 조회)으로 검색하려면 모든 샤드를 찌르는 Scatter-Gather 지연을 감수하거나, 메시지 큐(CDC)를 통해 `merchantId` 기준으로 재파티셔닝된 별도 조회 전용 저장소를 이중 구축해야 합니다.
* **실무 선택 기준:** 데이터가 수 테라바이트 미만이거나 쓰기 IOPS가 단일 고사양 노드로 감당된다면 **섣부른 애플리케이션 샤딩 대신 읽기 레플리카 분리 + 다계층 캐시(`03`) + 단일 노드 내 월별 테이블 파티셔닝**을 먼저 끝까지 활용하는 것이 운영 복잡도 면에서 훨씬 유리합니다.

---

<a id="physical-clocks-lamport-and-hlc"></a>
### `1.2` 물리 시계 역행 한계와 단조/벽시계 분리, `Lamport` · `HLC`(Hybrid Logical Clock) 멀티코어 안전 구현

데이터를 여러 노드에 복제·분할하는 라우팅 구조를 갖추면, 다음으로 다중 노드나 멀티 리전에서 동시에 수정된 데이터의 충돌을 해결할 때 마주치는 시간 순서의 함정이 드러납니다. 충돌 해결을 위해 타임스탬프가 더 큰 쪽을 남기는 **LWW(Last-Write-Wins)** 전략을 흔히 사용하는데, 서버 A의 물리 시계가 실제 시각보다 `50ms` 앞서 있는 상태에서 서버 A가 먼저 기록(`T = 1050ms`)하고 실제 물리 시간으로 `20ms` 뒤에 서버 B가 최신 수정본을 기록(`T = 1020ms`)하면, 나중에 실행된 서버 B의 쓰기가 과거 데이터로 판정되어 조용히 버려집니다.

**단일 노드 안에서도 분리해야 할 두 종류의 시계**

* **Time-of-Day 시계 (`CLOCK_REALTIME`, Go `time.Now().UnixMilli()`):** NTP(Network Time Protocol) 데몬이 외부 원자시계 서버와 동기화할 때 오차가 크면 시계를 강제로 뒤로 되감거나(Step backward) 건너뛸 수 있습니다. 따라서 요청 경과 시간이나 타임아웃을 벽시계 타임스탬프 차이로 재면 음수가 나오거나 만료 판정이 오작동합니다.
* **Monotonic 시계 (`CLOCK_MONOTONIC`, Go `time.Time` 내부 단조 판독값):** 부팅 이후 임의 기준점으로부터 **오직 앞으로만 흐르는 것이 보장되는 시계**입니다. Go의 `time.Now()`는 벽시계와 단조 시계 판독값을 하나의 `time.Time` 구조체에 함께 담아 반환하므로 `time.Since(start)`나 `t2.Sub(t1)` 연산은 자동으로 단조 시계를 사용합니다(단, `t.Round(0)` 호출이나 JSON/DB 직렬화·역직렬화를 거치면 단조 시계 부분이 제거되며, 부팅 기준점이 서버마다 다르므로 서로 다른 두 서버 간 비교에는 쓸 수 없습니다).

**분산 인과 순서 추적을 위한 시계 모델 진화**

서로 다른 물리 서버의 수정체 발진기 오차(Clock Drift)와 비대칭 네트워크 지연 때문에 NTP를 켜두어도 노드 간 수~수십 밀리초의 **Clock Skew**는 피할 수 없습니다.

1. **Lamport 논리 시계:** 물리 시간 대신 정수 카운터 `L`을 두어 이벤트마다 `1`씩 올리고, 메시지 수신 시 `max(내 카운터, 수신 카운터) + 1`로 갱신합니다. 이벤트 A가 B의 원인이 되었다면(`A → B`, Happens-before) `L(A)`가 `L(B)`보다 작음이 보장되지만, 역으로 숫자 대소만 보고 두 이벤트가 인과관계인지 동시(Concurrent) 발생인지 판별할 수는 없습니다(동시 충돌 감지가 필요할 때는 노드별 카운터 배열을 주고받는 **Vector Clock**을 씁니다).
2. **HLC (Hybrid Logical Clock — CockroachDB, MongoDB, YugabyteDB 표준):** 물리 벽시계(`wallMs`)와 논리 카운터(`logical`)를 하나의 튜플로 결합한 실무 표준 시계입니다. 물리 시계가 정상 전진할 때는 `wallMs`를 따라가 스냅샷 시점 조회에 활용하면서도, NTP 역행이나 동일 밀리초 내 다중 이벤트가 겹칠 때는 `logical` 카운터를 밀어 올려 **물리 시계가 흔들려도 인과적 단조 증가성을 잃지 않습니다.** *(단, 인과관계 없이 완전히 독립된 두 노드에서 동시에 발생한 쓰기까지 물리적 선후를 가려주지는 못하며, 그 영역까지 보장하려면 Google Spanner의 TrueTime처럼 GPS·원자시계의 오차 상한 구간 `ε`만큼 커밋 후 강제로 대기하는 하드웨어 동기화가 필요합니다.)*

**멀티코어 안전 64비트 패킹 Lock-free `HLC` 구현**

실무 고처리량 노드에서는 여러 고루틴이 동시에 타임스탬프를 발급하므로 `wallMs`(상위 `48bit`, 밀리초 기준 서기 10,889년까지 표현)와 `logical`(하위 `16bit`, 밀리초당 최대 `65,535`회)을 하나의 `uint64` 워드에 패킹해 `atomic.Uint64`의 `CompareAndSwap` 루프로 락 경합 없이 원자적 단조 증가를 보장합니다. 원격 메시지가 허용 오차(`maxAllowedDrift`)를 초과한 미래 시각을 달고 오면 로컬 시계가 오염되지 않도록 즉시 거부합니다.

```go
package main

import (
	"errors"
	"fmt"
	"strings"
	"sync/atomic"
	"time"
)

const (
	logicalBits = 16
	logicalMask = (1 << logicalBits) - 1 // 최대 65,535
)

var (
	ErrDriftExceeded = errors.New("hlc: remote wall clock drift exceeded safety bound")
	ErrClockOverflow = errors.New("hlc: physical clock exceeds 48-bit millisecond range")
)

// HLCTimestamp는 물리 벽시계(48bit ms) + 논리 카운터(16bit) + 타이브레이커 노드 ID로 구성됩니다.
type HLCTimestamp struct {
	WallMs  uint64
	Logical uint16
	NodeID  string
}

// Compare는 두 HLC 타임스탬프의 전역 전순서(Total Order)를 결정합니다.
func (t HLCTimestamp) Compare(other HLCTimestamp) int {
	if t.WallMs != other.WallMs {
		if t.WallMs < other.WallMs {
			return -1
		}
		return 1
	}
	if t.Logical != other.Logical {
		if t.Logical < other.Logical {
			return -1
		}
		return 1
	}
	return strings.Compare(t.NodeID, other.NodeID)
}

func packHLC(wallMs uint64, logical uint16) uint64 {
	return (wallMs << logicalBits) | uint64(logical)
}

func unpackHLC(packed uint64) (wallMs uint64, logical uint16) {
	return packed >> logicalBits, uint16(packed & logicalMask)
}

func bumpLogical(wall uint64, logical uint16) (uint64, uint16) {
	if logical == logicalMask {
		// 1ms 내 65,536회 초과 시 다음 밀리초로 올림(overflow 방지)
		return wall + 1, 0
	}
	return wall, logical + 1
}

// AtomicHLC는 상위 48비트 wallMs와 하위 16비트 logical을 단일 uint64에 패킹해
// CAS 루프로 멀티코어 락프리 단조 증가를 보장하는 Hybrid Logical Clock입니다.
type AtomicHLC struct {
	nodeID          string
	maxAllowedDrift uint64
	state           atomic.Uint64
	physicalNowMs   func() uint64
}

func NewAtomicHLC(nodeID string, maxAllowedDriftMs uint64, nowFn func() uint64) *AtomicHLC {
	if nowFn == nil {
		nowFn = func() uint64 {
			ms := time.Now().UnixMilli()
			if ms < 0 {
				return 0
			}
			return uint64(ms)
		}
	}
	return &AtomicHLC{
		nodeID:          nodeID,
		maxAllowedDrift: maxAllowedDriftMs,
		physicalNowMs:   nowFn,
	}
}

func (c *AtomicHLC) Now() (HLCTimestamp, error) {
	for {
		cur := c.state.Load()
		lastWall, lastLogical := unpackHLC(cur)
		phys := c.physicalNowMs()
		if phys > (1<<48 - 1) {
			return HLCTimestamp{}, ErrClockOverflow
		}

		nextWall, nextLogical := phys, uint16(0)
		if phys <= lastWall {
			// OS 벽시계가 멈췄거나 NTP 역행 시에도 논리 카운터를 올려 단조 증가 보존
			nextWall, nextLogical = bumpLogical(lastWall, lastLogical)
		}

		if c.state.CompareAndSwap(cur, packHLC(nextWall, nextLogical)) {
			return HLCTimestamp{WallMs: nextWall, Logical: nextLogical, NodeID: c.nodeID}, nil
		}
	}
}

func (c *AtomicHLC) Receive(remote HLCTimestamp) (HLCTimestamp, error) {
	for {
		cur := c.state.Load()
		lastWall, lastLogical := unpackHLC(cur)
		phys := c.physicalNowMs()
		if remote.WallMs > phys && remote.WallMs-phys > c.maxAllowedDrift {
			return HLCTimestamp{}, fmt.Errorf("%w: delta=%dms", ErrDriftExceeded, remote.WallMs-phys)
		}

		nextWall := max(lastWall, remote.WallMs, phys)
		var nextLogical uint16

		switch {
		case nextWall == lastWall && nextWall == remote.WallMs:
			nextWall, nextLogical = bumpLogical(nextWall, max(lastLogical, remote.Logical))
		case nextWall == lastWall:
			nextWall, nextLogical = bumpLogical(nextWall, lastLogical)
		case nextWall == remote.WallMs:
			nextWall, nextLogical = bumpLogical(nextWall, remote.Logical)
		default:
			nextLogical = 0
		}

		if c.state.CompareAndSwap(cur, packHLC(nextWall, nextLogical)) {
			return HLCTimestamp{WallMs: nextWall, Logical: nextLogical, NodeID: c.nodeID}, nil
		}
	}
}

func main() {
	// NTP 시계가 50ms 역행하는 상황을 결정론적으로 재현
	var fakeNow atomic.Uint64
	fakeNow.Store(1000)

	hlc := NewAtomicHLC("node-a", 500, fakeNow.Load)
	t1, _ := hlc.Now()
	fakeNow.Store(950) // NTP step backward -50ms
	t2, _ := hlc.Now()

	remote := HLCTimestamp{WallMs: 1000, Logical: 4, NodeID: "node-b"}
	t3, _ := hlc.Receive(remote)

	fmt.Printf("t1=%+v t2=%+v t3=%+v (t1<t2: %v, t2<t3: %v)\n",
		t1, t2, t3, t1.Compare(t2) < 0, t2.Compare(t3) < 0)
}
```

**면접·실무 함정 (Snowflake ID 생성기와 NTP 시계 역행)**

타임스탬프 비트를 상위에 넣는 분산 ID 생성기(Twitter Snowflake류)를 직접 구현할 때 서버 OS에서 NTP가 시계를 `10ms` 뒤로 되감으면, 방금 발급했던 타임스탬프+시퀀스 조합이 **중복 발급되어 PK 충돌 장애**가 터집니다. 반드시 마지막 발급 시각(`lastMs`)을 메모리에 기억해 현재 시각이 그보다 작으면 시계가 따라잡을 때까지 짧게 대기하거나 논리 시퀀스를 연장하는 방어 로직을 넣어야 하며, 리눅스 인프라에서는 시계를 점프시키는 Step 대신 속도를 미세 조절하는 **`chrony` Slew 모드**를 사용해야 합니다.

---

<a id="linearizability-cap-and-pacelc"></a>
### `1.8` 선형성(Linearizability) 비용과 CAP · PACELC 정리의 실무 설계 적용

분산 네트워크에서 스위치 단절이나 패킷 유실로 인한 **네트워크 분단(`P`, Partition)은 설계자가 선택해서 뺄 수 있는 옵션이 아니라 언제든 발생하는 물리적 상수**입니다(따라서 분산 환경에서 `'CA 시스템'`이라는 분류는 성립하지 않습니다).

**선형성(Linearizability)의 정의와 비용**

선형성(최신성 보장)은 모든 쓰기와 읽기가 물리적 시간축 위 어느 한 순간에 원자적으로 일어난 것처럼 관측되어야 한다는 단일 객체의 가장 강한 일관성 모델입니다. 쓰기 A가 완료된 시점 이후에 시작된 모든 읽기 B는 반드시 A의 값(또는 그 이후의 더 새로운 값)을 반환해야 하며, 이를 보장하려면 모든 쓰기와 선형 읽기마다 복제본 간 네트워크 왕복(RTT)과 합의·직렬화 지연을 지불해야 합니다. 반면 인과 일관성(Causal Consistency)이나 결과적 일관성(Eventual Consistency)은 지연과 가용성을 얻는 대신 일시적인 역전·구버전 관측을 허용합니다.

**CAP 정리의 정확한 독해와 PACELC 정리**

* **CAP의 진짜 질문:** 두 노드 사이 네트워크가 끊겼을 때(`P` 발생 시), 정합성이 깨질 바에 에러를 반환하고 쓰기·읽기를 거부할 것인가(**CP — 선형성 `Linearizability` 수호**), 아니면 연결된 노드끼리라도 구버전 응답과 개별 쓰기를 계속 허용할 것인가(**AP — 가용성 `Availability` 수호**)의 선택입니다.
* **PACELC 정리 (평시 트레이드오프 보완):** CAP는 장애(`P`) 순간만 말할 뿐 네트워크가 멀쩡한 **99.9%의 평시(`E`, Else)** 설계를 설명하지 못합니다. PACELC는 이를 확장해 **"분단(`P`) 시에는 가용성(`A`)과 일관성(`C`) 중 택일하고, 그렇지 않은 평시(`E`)에는 응답 지연(`L`, Latency)과 일관성(`C`) 중 택일한다"**고 정식화합니다.

| 대표 시스템 유형 | PACELC 분류 | 장애(`P`) 시 동작 | 평시(`E`) 동작 및 지연 특성 |
| :--- | :---: | :--- | :--- |
| **etcd, Raft 기반 메타 저장소, 동기 복제 RDBMS** | **`PC / EC`** | 과반수와 단절된 소수파 노드는 쓰기·선형 읽기 즉시 거부(`C`) | 커밋마다 원격 노드 복제 확인을 기다리므로 **네트워크 RTT만큼 지연(`L`) 감수하고 일관성(`C`) 확보** |
| **Cassandra, Dynamo 계열 (`Quorum` 미적용 시)** | **`PA / EL`** | 단절된 노드도 로컬 쓰기·읽기를 계속 수용(`A`, 추후 정합성 수렴) | 로컬 노드가 즉시 응답해 **초저지연(`L`) 달성**, 대신 복제 지연 동안 구버전 조회 허용 |
| **기본 비동기 복제 RDBMS (MySQL/PG 기본 구성)** | **`PA`(또는 수동 페일오버) `/ EL`** | 비동기 구조상 리더 급사 시 미전송 로그 유실 가능 | 리더 로컬 WAL 기록 즉시 커밋 응답하여 평시 지연 최소화(`L`) |

**트레이드오프 및 실무 선택 기준**

* **도메인별 차등 배치:** 단일 시스템 안에서도 모든 API가 하나의 PACELC 선택지를 고집할 필요는 없습니다. 좌석 배정·결제 차감·재고 확정 도메인은 지연(`L`)과 부분 장애 거부를 감수하더라도 `PC/EC` 저장소에 배치하고, 상품 조회수·추천 피드·장바구니 담기는 결제가 막히지 않도록 높은 가용성과 낮은 지연을 보장하는 `PA/EL` 계층으로 분리하는 도메인별 차등 설계가 실무 표준입니다.
* **시계·정렬 선택 기준:** 분산 환경에서 이벤트 정렬이나 낙관적 충돌 해결이 필요할 때는 서버별 `time.Now().UnixMilli()` 비교(LWW)를 피하고, 단일 DB 시퀀스·버전 번호를 쓰거나 분산 코디네이터 없이 정렬해야 할 경우 **HLC 또는 인과 버전 벡터(CRDT/Vector Clock)**를 사용해야 합니다.

---

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **비동기 복제 지연** | WAL LSN/GTID 워터마크 세션 피닝(Read-Your-Writes), `userId` 해시 Sticky Routing(Monotonic Reads) | 글 수정 직후 새로고침 시 증발, 팔로워 간 시간 역행, `WHERE` 없는 `DELETE` 전 레플리카 동반 삭제 | 워터마크 미달 시 짧은 폴링 후 리더 폴백, HA용 레플리카와 별도로 스냅샷+WAL 기반 **PITR** 분리 |
| **안정 해시·샤딩** | `0 ~ 2^32 - 1` 가상 노드(`150개`) 링 이진 탐색으로 키 이동 `1 / N` 축소, Bounded Load(`ceil((load+1)*c/N)`) 우회 | `hash % N` 증설 시 `N/(N+1)` 이주 폭풍, 유명인 핫키 단일 샤드 마비, Range 시간축 쓰기 집중 | 카운터는 Salted Write Sharding(`#0~15`), 라우팅은 Bounded Load, 수 TB 미만은 단일 노드 파티셔닝 우선 |
| **시계와 HLC** | 벽시계(`CLOCK_REALTIME`)와 단조 시계(`CLOCK_MONOTONIC`) 분리, 64비트 패킹(`48b wall + 16b logical`) `atomic.Uint64` HLC | 서버 간 LWW로 최신 쓰기 증발, NTP `10ms` 역행 시 Snowflake ID 중복 PK 충돌 | 로컬 지연 측정은 `time.Since` 단조 시계 고정, `maxAllowedDrift` 초과 오염 노드 차단, `chrony Slew` 모드 |
| **선형성과 PACELC** | 분단(`P`)은 물리적 상수(CA 불가), 장애 시 `A vs C` · 평시(`E`)에는 `L vs C` 분리 평가 | 모든 API를 `PC/EC`로 묶어 원격 리전 지연에 서비스 전체 응답 지연, 반대로 결제에 `PA/EL` 적용해 이중 차감 | 좌석·결제는 `PC/EC`, 피드·조회수는 `PA/EL`로 도메인 경계별 차등 배치 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 읽기 레플리카가 3대나 있는데 왜 별도 DB 백업(PITR)이 필요한가요?**
>   **A.** 비동기 복제는 노드 장애 대비 고가용성(HA) 수단일 뿐이라서, 리더에 `WHERE` 절 없는 `DELETE`가 실행되면 복제 스트림을 타고 `0.1초` 만에 모든 레플리카에서도 데이터가 함께 지워지므로 스냅샷+WAL 아카이빙 기반의 시점 복구(PITR)가 반드시 필요합니다.
> * **Q. 안정 해시에 가상 노드(`vnodes`)를 150개씩 두면 유명한 핫키 문제도 함께 해결되나요?**
>   **A.** 아니요, 가상 노드는 전체 키 공간과 노드 장애 부하를 균등하게 나눌 뿐 단일 핫키(`post:777`) 자체는 여전히 하나의 해시 위치로 수렴하므로, 쓰기 키에는 Salted Sharding(`#0~15`)을, 무상태 라우팅에는 Bounded Load 우회를 추가해야 합니다.
> * **Q. Go의 `time.Now()`로 구한 두 타임스탬프를 JSON으로 직렬화해 다른 서버에 보낸 뒤 경과 시간을 재도 되나요?**
>   **A.** 아니요, 직렬화를 거치면 `time.Time` 내부의 단조 시계 판독값(Monotonic reading)이 제거되어 NTP 역행과 서버 간 Clock Skew에 그대로 노출되므로, 로컬 경과 시간은 같은 프로세스의 `time.Since`로만 재고 분산 선후 비교는 HLC를 써야 합니다.
> * **Q. 마이크로서비스에 HLC를 도입하면 Google Spanner처럼 물리적으로 동시 발생한 무관한 두 쓰기의 실제 선후까지 정확히 가려낼 수 있나요?**
>   **A.** 아니요, HLC는 인과관계(`Happens-before`)와 단조 증가만 보장할 뿐 서로 통신하지 않은 독립 노드의 물리적 선후까지 판별하려면 TrueTime처럼 GPS·원자시계 오차 상한 `ε`만큼 커밋을 대기하는 하드웨어 동기화가 필요합니다.

---

## 구획 2. Split-Brain · 정족수 · `Raft` 합의 모델과 `Fencing Token` · 정식 `Saga` (`2.4 → 4.0`)

<a id="split-brain-and-quorum-limits"></a>
### `2.4` [Bridge 1] Split-Brain 방어와 정족수(`W + R > N`) 정합성 한계(Sloppy Quorum · Read Repair)

구획 1에서 다룬 물리 시계 한계와 `PC/EC` 선택의 필요성은 결국 분산 클러스터가 "누가 정당한 단일 리더인가"를 합의하는 문제로 이어집니다. 리더-팔로워 구조에서 네트워크 스위치 순단이나 긴 GC 일시 정지로 리더의 하트비트가 `5초`간 끊기자 모니터링 시스템이 팔로워를 새 리더로 승격시켰다고 가정합니다. 그런데 실제로는 죽지 않았던 구 리더가 네트워크 일부 구간과 여전히 연결된 채 자신도 리더라고 믿고 쓰기를 계속 받아들이면, 두 노드가 각자 다른 주문을 확정하고 고유 번호를 중복 발급하는 **Split-Brain(뇌 분열)** 재앙이 발생합니다.

**리더 없는 정족수(Leaderless Quorum)의 원리와 오해**

단일 리더를 두지 않고 전체 복제본 `N`개 중 쓰기 성공 확인 수 `W`와 읽기 질의 수 `R`의 합이 `N`을 초과하도록(예: `N = 3, W = 2, R = 2` → `W + R >= N + 1`) 설정하면, 쓰기 집합과 읽기 집합 사이에 **최소 1개 이상의 노드가 반드시 겹치므로** 최신 값을 포함한 응답을 읽을 수 있습니다.

* **주의할 한계 (`Quorum != 선형성`):** 흔히 `W + R`이 `N`보다 크면 강한 일관성(Linearizability)이 보장된다고 오해하지만 그렇지 않습니다.
  1. 쓰기가 진행되는 도중(`노드 1`에는 반영 완료, `노드 2`에는 아직 미반영) 동시에 두 클라이언트가 읽으면 시점에 따라 새 값과 옛 값이 번갈아 관측될 수 있습니다.
  2. 쓰기가 `W`개를 채우지 못해 실패했을 때 이미 `노드 1`에 기록된 값은 자동 롤백되지 않습니다.
  3. 가용성을 위해 원래 담당 노드 대신 임시 노드에 대리 기록하고 복구 시 되돌려주는 **Sloppy Quorum (+ Hinted Handoff)**이 켜져 있으면 교집합 보장 자체가 깨집니다.

**Read Repair와 Anti-Entropy 복구**

리더 없는 정족수 클러스터는 구버전 노드가 뒤처진 채 방치되지 않도록 두 가지 수렴 장치를 병행합니다.
* **Read Repair(읽기 시점 보정):** 읽기 요청 시 `R`개 이상 노드에서 버전(또는 HLC)이 서로 다른 응답을 받으면, 클라이언트에 가장 최신 버전을 반환하는 동시에 구버전을 응답한 노드에 최신 값을 보정 전송합니다.
* **Anti-Entropy(백그라운드 대사):** 거의 읽히지 않는 콜드 데이터의 불일치는 Read Repair로 고쳐지지 않으므로 백그라운드 프로세스가 **Merkle Tree** 해시 트리를 비교해 차이 나는 키 구간만 동기화합니다.

```go
package main

import (
	"context"
	"errors"
	"fmt"
	"sync"
)

var ErrQuorumNotReached = errors.New("quorum: insufficient replica acknowledgements")

type VersionedValue struct {
	Value   string
	Version uint64
}

type QuorumNode struct {
	mu   sync.RWMutex
	id   string
	up   bool
	data map[string]VersionedValue
}

func NewQuorumNode(id string) *QuorumNode {
	return &QuorumNode{id: id, up: true, data: make(map[string]VersionedValue)}
}

func (n *QuorumNode) put(key string, v VersionedValue) error {
	n.mu.Lock()
	defer n.mu.Unlock()
	if !n.up {
		return errors.New("node unreachable")
	}
	if cur, ok := n.data[key]; !ok || v.Version > cur.Version {
		n.data[key] = v
	}
	return nil
}

func (n *QuorumNode) get(key string) (VersionedValue, bool, error) {
	n.mu.RLock()
	defer n.mu.RUnlock()
	if !n.up {
		return VersionedValue{}, false, errors.New("node unreachable")
	}
	v, ok := n.data[key]
	return v, ok, nil
}

// QuorumCluster는 W + R > N 정족수 읽기와 Read Repair(뒤처진 복제본 비동기 보정)를 수행합니다.
type QuorumCluster struct {
	nodes []*QuorumNode
	w, r  int
}

func (c *QuorumCluster) Write(key string, val VersionedValue) error {
	acks := 0
	for _, n := range c.nodes {
		if err := n.put(key, val); err == nil {
			acks++
		}
	}
	if acks < c.w {
		// 주의: W개를 못 채워 실패해도 이미 기록된 노드(acks > 0)의 값은 자동 롤백되지 않습니다.
		return fmt.Errorf("%w: got=%d need=%d", ErrQuorumNotReached, acks, c.w)
	}
	return nil
}

func (c *QuorumCluster) ReadWithRepair(ctx context.Context, key string) (VersionedValue, error) {
	type reply struct {
		node *QuorumNode
		val  VersionedValue
		ok   bool
	}
	var replies []reply
	for _, n := range c.nodes {
		if v, ok, err := n.get(key); err == nil {
			replies = append(replies, reply{node: n, val: v, ok: ok})
		}
	}
	if len(replies) < c.r {
		return VersionedValue{}, fmt.Errorf("%w: got=%d need=%d", ErrQuorumNotReached, len(replies), c.r)
	}

	var latest VersionedValue
	found := false
	for _, rep := range replies {
		if rep.ok && (!found || rep.val.Version > latest.Version) {
			latest = rep.val
			found = true
		}
	}
	if !found {
		return VersionedValue{}, nil
	}

	// Read Repair: 더 낮은 버전을 반환한 노드에 최신 값을 보정 전송합니다.
	var wg sync.WaitGroup
	for _, rep := range replies {
		if !rep.ok || rep.val.Version < latest.Version {
			wg.Go(func() {
				if ctx.Err() == nil {
					_ = rep.node.put(key, latest)
				}
			})
		}
	}
	wg.Wait()
	return latest, nil
}

func main() {
	n1, n2, n3 := NewQuorumNode("n1"), NewQuorumNode("n2"), NewQuorumNode("n3")
	cluster := &QuorumCluster{nodes: []*QuorumNode{n1, n2, n3}, w: 2, r: 2}

	_ = cluster.Write("order:1", VersionedValue{Value: "CREATED", Version: 1})

	// n3이 일시 단절된 동안 v2 쓰기가 성공(n1, n2에 반영)
	n3.up = false
	_ = cluster.Write("order:1", VersionedValue{Value: "PAID", Version: 2})

	// n3 복구 직후 읽기 시 Read Repair로 n3의 v1이 v2로 자동 보정됨
	n3.up = true
	got, err := cluster.ReadWithRepair(context.Background(), "order:1")
	repaired, _, _ := n3.get("order:1")
	fmt.Printf("read=%+v err=%v n3_repaired=%+v\n", got, err, repaired)
}
```

---

<a id="raft-consensus-state-machine"></a>
### `3.0` `Raft` 합의 상태 머신: Term 단조 불변식, Leader Election 로그 최신성 검증, Log Matching 과반 커밋 구현

etcd(Kubernetes 상태 저장소), Kafka KRaft, CockroachDB, Consul 등이 채택한 **Raft**는 과반수 정족수(`Majority = floor(N / 2) + 1`)와 단조 증가하는 논리적 임기 번호인 **Term**을 결합해 언제나 단 하나의 정당한 리더와 동일한 상태 머신 로그 순서를 강제합니다.

| Raft 3대 메커니즘 | 핵심 규칙 및 불변식 | Split-Brain 및 데이터 유실 방어 원리 |
| :--- | :--- | :--- |
| **1. 리더 선출과 `Term`** | 리더 하트비트가 무작위 선거 타임아웃(예: `150~300ms`) 동안 끊기면 팔로워가 `Term`을 `1` 올리고 후보자(Candidate)로 출마, **과반수 득표 시에만 당선** | 각 노드는 동일 `Term`에서 단 1표만 행사하고 더 큰 `Term`을 보면 즉시 Follower로 강등되므로 **한 `Term`에 2명의 리더가 동시에 당선되는 것이 구조적으로 불가능** |
| **2. 과반수 로그 복제** | 모든 상태 변경은 리더의 `AppendEntries` RPC를 통해 전파되며, `PrevLogIndex`/`PrevLogTerm` 일치(Log Matching) 확인 후 **과반수 노드의 디스크 로그에 기록된 직후에만 `Committed`(확정)** 상태로 승격 | 네트워크가 `2 대 3`으로 쪼개져 구 리더가 `2개` 노드의 소수파 섬에 갇히면, 과반수(`3개`) 확인을 받을 수 없어 **구 리더의 모든 쓰기가 커밋 불능으로 차단됨** |
| **3. 선출 안전성 제한** | 투표 요청을 받은 노드는 후보자의 마지막 로그(`lastLogTerm`, `lastLogIndex`)가 **자신의 로그보다 뒤처져 있으면 투표를 거부**함 | 과반수에 이미 기록된 커밋 로그는 새 과반수 투표단 중 최소 1명 이상이 반드시 보유하므로, **커밋된 로그가 없는 뒤처진 노드는 새 리더로 선출될 수 없음** |

**`RaftNode` 핵심 상태 머신 구현**

실제 Raft 안전성은 `Term` 단조 불변식, `RequestVote`의 로그 최신성(Up-to-date) 검사, `AppendEntries`의 Log Matching 충돌 절단, 그리고 리더가 이전 임기의 로그를 직접 커밋하지 않고 **반드시 현재 `Term`의 로그를 과반수 복제했을 때만** `commitIndex`를 전진시키는 불변식(Raft Figure 8 안전성)에서 나옵니다.

```go
package main

import (
	"fmt"
	"slices"
	"sync"
)

type Role uint8

const (
	Follower Role = iota
	Candidate
	Leader
)

type LogEntry struct {
	Term    uint64
	Command string
}

type RequestVoteArgs struct {
	Term         uint64
	CandidateID  string
	LastLogIndex int
	LastLogTerm  uint64
}

type RequestVoteReply struct {
	Term        uint64
	VoteGranted bool
}

type AppendEntriesArgs struct {
	Term         uint64
	LeaderID     string
	PrevLogIndex int
	PrevLogTerm  uint64
	Entries      []LogEntry
	LeaderCommit int
}

type AppendEntriesReply struct {
	Term    uint64
	Success bool
}

// RaftNode는 Term 단조 불변식, 로그 최신성 검증, Log Matching 및 과반수 커밋을 구현합니다.
type RaftNode struct {
	mu          sync.Mutex
	id          string
	peers       []string
	role        Role
	currentTerm uint64
	votedFor    string
	log         []LogEntry // 인덱스 0은 더미 센티넬(Term=0)로 경계 처리를 단순화합니다.
	commitIndex int
	matchIndex  map[string]int
}

func NewRaftNode(id string, peers []string) *RaftNode {
	match := make(map[string]int, len(peers))
	for _, p := range peers {
		match[p] = 0
	}
	return &RaftNode{
		id:         id,
		peers:      peers,
		role:       Follower,
		log:        []LogEntry{{Term: 0}},
		matchIndex: match,
	}
}

func (rn *RaftNode) lastLogInfo() (int, uint64) {
	idx := len(rn.log) - 1
	return idx, rn.log[idx].Term
}

func (rn *RaftNode) stepDownLocked(newTerm uint64) {
	rn.currentTerm = newTerm
	rn.role = Follower
	rn.votedFor = ""
}

// HandleRequestVote는 Term 당 1표 불변식과 후보자 로그 최신성(Up-to-date)을 검증합니다.
func (rn *RaftNode) HandleRequestVote(args RequestVoteArgs) RequestVoteReply {
	rn.mu.Lock()
	defer rn.mu.Unlock()

	if args.Term < rn.currentTerm {
		return RequestVoteReply{Term: rn.currentTerm, VoteGranted: false}
	}
	if args.Term > rn.currentTerm {
		rn.stepDownLocked(args.Term)
	}

	myLastIdx, myLastTerm := rn.lastLogInfo()
	logUpToDate := args.LastLogTerm > myLastTerm ||
		(args.LastLogTerm == myLastTerm && args.LastLogIndex >= myLastIdx)

	canVote := rn.votedFor == "" || rn.votedFor == args.CandidateID
	if canVote && logUpToDate {
		rn.votedFor = args.CandidateID
		return RequestVoteReply{Term: rn.currentTerm, VoteGranted: true}
	}
	return RequestVoteReply{Term: rn.currentTerm, VoteGranted: false}
}

// HandleAppendEntries는 Log Matching 속성(prevLog 일치)을 검증하고 충돌 로그를 절단 후 이어 붙입니다.
func (rn *RaftNode) HandleAppendEntries(args AppendEntriesArgs) AppendEntriesReply {
	rn.mu.Lock()
	defer rn.mu.Unlock()

	if args.Term < rn.currentTerm {
		return AppendEntriesReply{Term: rn.currentTerm, Success: false}
	}
	if args.Term > rn.currentTerm || rn.role != Follower {
		rn.stepDownLocked(args.Term)
	}

	// 1. Log Matching 검사: prevLogIndex와 prevLogTerm이 로컬 로그와 일치해야 합니다.
	if args.PrevLogIndex >= len(rn.log) || rn.log[args.PrevLogIndex].Term != args.PrevLogTerm {
		return AppendEntriesReply{Term: rn.currentTerm, Success: false}
	}

	// 2. 충돌하는 후속 엔트리가 있으면 잘라내고 새 엔트리를 추가합니다.
	insertAt := args.PrevLogIndex + 1
	for i, entry := range args.Entries {
		pos := insertAt + i
		if pos < len(rn.log) {
			if rn.log[pos].Term != entry.Term {
				rn.log = rn.log[:pos]
				rn.log = append(rn.log, args.Entries[i:]...)
				break
			}
		} else {
			rn.log = append(rn.log, args.Entries[i:]...)
			break
		}
	}

	// 3. 리더의 commitIndex에 맞춰 로컬 commitIndex를 전진시킵니다.
	if args.LeaderCommit > rn.commitIndex {
		lastIdx := len(rn.log) - 1
		rn.commitIndex = min(args.LeaderCommit, lastIdx)
	}
	return AppendEntriesReply{Term: rn.currentTerm, Success: true}
}

// AdvanceCommitIndex는 리더가 과반수 노드 확인 + 현재 Term 로그만 커밋(Figure 8 안전성)하도록 전진시킵니다.
func (rn *RaftNode) AdvanceCommitIndex() int {
	rn.mu.Lock()
	defer rn.mu.Unlock()

	if rn.role != Leader {
		return rn.commitIndex
	}

	indices := make([]int, 0, len(rn.peers)+1)
	indices = append(indices, len(rn.log)-1)
	for _, p := range rn.peers {
		indices = append(indices, rn.matchIndex[p])
	}
	slices.Sort(indices)

	// 정렬된 matchIndex 중 과반수가 보유한 최댓값 인덱스를 찾습니다.
	majorityPos := len(indices) - (len(indices)/2 + 1)
	candidate := indices[majorityPos]
	if candidate > rn.commitIndex && rn.log[candidate].Term == rn.currentTerm {
		rn.commitIndex = candidate
	}
	return rn.commitIndex
}

func main() {
	node := NewRaftNode("n2", []string{"n1", "n3"})
	appRep := node.HandleAppendEntries(AppendEntriesArgs{
		Term:         2,
		LeaderID:     "n1",
		PrevLogIndex: 0,
		PrevLogTerm:  0,
		Entries:      []LogEntry{{Term: 2, Command: "set x=10"}},
		LeaderCommit: 1,
	})

	// 뒤처진 로그(Term=1, Index=1)를 가진 후보자는 선출 안전성 규칙에 의해 투표가 거부됩니다.
	staleVote := node.HandleRequestVote(RequestVoteArgs{
		Term: 3, CandidateID: "n3", LastLogIndex: 1, LastLogTerm: 1,
	})
	freshVote := node.HandleRequestVote(RequestVoteArgs{
		Term: 3, CandidateID: "n1", LastLogIndex: 1, LastLogTerm: 2,
	})
	fmt.Printf("appendOk=%v staleVote=%v freshVote=%v\n", appRep.Success, staleVote.VoteGranted, freshVote.VoteGranted)
}
```

**구 리더의 '오래된 읽기(Stale Read)' 함정과 `ReadIndex` · `Lease Read`**

쓰기는 과반수 복제로 막았더라도 **읽기**에서 허점이 남습니다. 소수파 섬에 고립된 구 리더는 바깥세상에서 이미 더 높은 `Term`의 새 리더가 선출된 사실을 아직 모른 채, 자기 로컬 메모리의 낡은 데이터를 클라이언트 조회 요청에 그대로 응답해 버릴 수 있습니다. 따라서 선형성(Linearizability)을 보장하는 읽기 요청을 처리할 때 리더는 로컬 값을 바로 내려주지 않고, 현재 커밋 인덱스를 기록한 뒤 **과반수 노드와 짧은 하트비트를 주고받아 자신이 여전히 현직 리더임을 재확인(`ReadIndex` 프로토콜)**하거나 시계 오차 상한이 보증된 짧은 리더 리스(**Lease Read**) 기간 안에서만 응답합니다.

**트레이드오프: 왜 합의 클러스터는 항상 홀수(`3` 또는 `5`) 노드로 구성하는가**

Raft 클러스터는 모든 쓰기 커밋마다 과반수 노드의 디스크 `fsync`와 네트워크 왕복(`1-RTT`)을 기다려야 하므로 노드 수가 늘어날수록 통신 오버헤드가 커집니다. 특히 **짝수 노드 배치는 비용만 늘고 내결함성 이득이 없습니다.**

* **3노드 클러스터:** 과반수는 `2` → **최대 `1대` 장애**까지 무중단 허용합니다.
* **4노드 클러스터:** 과반수는 `3` → 여전히 **최대 `1대` 장애**만 허용하며(`2대`가 죽으면 남은 `2대`로 과반수 `3`을 채울 수 없어 클러스터 전체가 정지됩니다), 쓰기 확인 대상만 2대에서 3대로 늘어 오히려 가용성과 성능이 3노드보다 불리합니다.
* **5노드 클러스터:** 과반수는 `3` → **최대 `2대` 동시 장애**를 허용합니다(따라서 프로덕션 표준은 단일 리전 내 3개 가용 영역(AZ)에 걸친 `3노드` 또는 `5노드` 구성입니다).

**실무 선택 기준 및 함정**

* **Multi-Raft 샤딩:** 대용량 비즈니스 트래픽 전체를 단일 Raft 그룹 하나에 밀어 넣으면 리더 1대의 처리량이 전체 상한선이 됩니다. 대규모 분산 DB(CockroachDB, TiKV)는 데이터를 수만 개의 작은 범위 조각(Range/Region)으로 쪼갠 뒤 **조각마다 독립된 Raft 그룹(Multi-Raft)**을 띄워 리더 역할을 전체 노드에 고르게 분산합니다.
* **선거 라이브락 방어 (Randomized Election Timeout):** 리더가 죽은 직후 남은 팔로워들이 정확히 같은 밀리초에 동시에 후보자로 출마해 자기 자신에게 투표하면 아무도 과반수를 얻지 못하는 분할 투표(**Split Vote**)가 무한 반복되는 라이브락에 빠집니다. Raft는 노드마다 매번 무작위로 다르게 뽑는 **Randomized Election Timeout**으로 한 노드가 먼저 타임아웃을 맞아 과반수 표를 모으도록 해 라이브락을 깨뜨립니다.

---

<a id="distributed-lock-fallacy-and-fencing-token"></a>
### `3.5` 분산 락의 착각(GC/스케줄링 지연 만료)과 단조 증가 `Fencing Token` 스토리지 원자 검증

배치 중복 실행이나 정산 충돌을 막으려고 Redis에 `TTL = 5초`짜리 분산 락을 건 뒤 스토리지를 수정하는 코드는 평시엔 잘 돌아갑니다. 그러나 락을 잡은 워커 1이 스토리지에 쓰기 직전 런타임 GC STW(Mark Termination)나 OS 스케줄링 지연, 컨테이너 cgroups CPU 스로틀링으로 `6초`간 멈춰버리면, `5초` 시점에 이미 락이 만료되어 워커 2가 새 락을 잡고 최신 값을 기록한 뒤, 뒤늦게 깨어난 워커 1이 **자신은 여전히 락 보유자라고 착각한 채 워커 2의 결과를 옛 값으로 덮어씁니다.**

**분산 락의 두 가지 목적 분리와 Fencing Token 검증**

분산 락을 도입할 때는 먼저 목적을 명확히 갈라야 합니다(Martin Kleppmann의 분류).

1. **효율성(Efficiency) 목적:** 캐시 백그라운드 갱신처럼 어쩌다 한 번 락이 뚫려 두 번 실행되어도 비용만 조금 낭비될 뿐 데이터는 깨지지 않는 경우입니다. 이때는 단일 Redis의 `SET key ownerUuid NX PX 5000`과 해제 시 소유자 일치 여부를 원자적으로 확인하는 Lua 스크립트만으로 충분합니다(소유자 확인 없이 단순 `DEL`을 호출하면 지연된 워커 1이 다른 워커의 락을 지워버립니다).
2. **정합성(Correctness) 목적:** 두 워커의 교차 쓰기가 허용되어서는 안 되는 경우, 다중 Redis 노드에 걸친 Redlock 알고리즘조차 위에서 본 **프로세스 일시 정지(Process Pause)나 네트워크 지연 패킷**을 막지 못합니다. 진짜 안전성을 확보하려면 락 서버가 잠금을 부여할 때마다 `1`씩 단조 증가하는 **Fencing Token(펜싱 토큰)** 번호를 발급하고, **최종 저장소(DB·파일 서버)가 자신이 지금까지 처리한 최대 토큰 번호보다 작거나 같은 번호를 달고 뒤늦게 도착한 쓰기 요청을 원자적으로 직접 거부**해야 합니다.

```go
package main

import (
	"errors"
	"fmt"
	"sync"
	"sync/atomic"
)

var ErrStaleFenceToken = errors.New("fenced store: incoming fencing token is older than or equal to highest seen")

// FencingLockService는 잠금을 발급할 때마다 단조 증가하는 펜싱 토큰을 부여합니다.
type FencingLockService struct {
	seq atomic.Uint64
}

func (s *FencingLockService) Acquire() uint64 {
	return s.seq.Add(1)
}

type fencedRecord[T any] struct {
	value        T
	highestToken uint64
}

// FencedStore는 최종 저장소 계층에서 펜싱 토큰을 원자적으로 대조해
// GC STW나 스케줄링 지연으로 뒤늦게 깨어난 좀비 워커의 덮어쓰기를 차단합니다.
type FencedStore[T any] struct {
	mu      sync.RWMutex
	records map[string]fencedRecord[T]
}

func NewFencedStore[T any]() *FencedStore[T] {
	return &FencedStore[T]{records: make(map[string]fencedRecord[T])}
}

func (s *FencedStore[T]) WriteWithFence(key string, token uint64, val T) error {
	s.mu.Lock()
	defer s.mu.Unlock()

	if cur, exists := s.records[key]; exists && token <= cur.highestToken {
		return fmt.Errorf("%w: got=%d current=%d", ErrStaleFenceToken, token, cur.highestToken)
	}
	s.records[key] = fencedRecord[T]{value: val, highestToken: token}
	return nil
}

func (s *FencedStore[T]) Read(key string) (T, uint64, bool) {
	s.mu.RLock()
	defer s.mu.RUnlock()

	cur, ok := s.records[key]
	return cur.value, cur.highestToken, ok
}

func main() {
	lockSvc := &FencingLockService{}
	store := NewFencedStore[string]()

	// 워커 1이 토큰 1을 받아 작업하던 중 긴 STW/CPU 스로틀링으로 락 TTL을 넘겨 멈춤
	tokenW1 := lockSvc.Acquire()

	// 임대 만료 후 워커 2가 새 토큰 2를 받아 정상 기록
	tokenW2 := lockSvc.Acquire()
	if err := store.WriteWithFence("settlement:2026-12", tokenW2, "worker-2-final"); err != nil {
		panic(err)
	}

	// 뒤늦게 깨어난 워커 1이 토큰 1로 덮어쓰기를 시도하지만 저장소가 직접 거부합니다.
	err := store.WriteWithFence("settlement:2026-12", tokenW1, "worker-1-stale")
	val, highest, _ := store.Read("settlement:2026-12")
	fmt.Printf("worker1 err=%v | stored=%q token=%d\n", err, val, highest)
}
```

**실무 선택 기준**

RDBMS가 이미 있는 환경에서 정합성 목적의 동시 제어가 필요하다면 별도 분산 락 인프라를 띄우기보다 **원본 RDBMS 행 잠금(`FOR UPDATE`)이나 조건부 버전 증가(`UPDATE ... SET fence = fence + 1 WHERE fence = ?`)**를 쓰는 편이 저장소와 잠금이 일체화된 가장 견고한 펜싱 수단입니다.

---

<a id="saga-orchestrator-and-compensating-tx"></a>
### `4.0` 2PC 블로킹 한계와 영속 상태 로그 기반 정식 `Saga` 오케스트레이터(순방향 재시도 · 역방향 멱등 보상 · Pivot 단계)

전통적인 **2PC(Two-Phase Commit)**는 코디네이터가 모든 참여 DB에 준비(Prepare) 잠금을 걸어둔 채 최종 결정을 내리므로, 도중에 코디네이터가 죽으면 참여 서비스들이 행 락을 쥔 채 멈춰 가용성이 무너집니다. **Saga 패턴**은 긴 전역 잠금 대신 각 서비스의 로컬 트랜잭션(`T1 → T2 → T3`)을 순차 커밋하고, 중간에 `T3`가 실패하면 이미 커밋된 앞 단계들을 역순의 **보상 트랜잭션(`C2 → C1`)**으로 논리 취소합니다.

| 조율 방식 | 동작 구조 | 적합한 규모 및 한계 |
| :--- | :--- | :--- |
| **Choreography** *(이벤트 연쇄)* | 중앙 제어기 없이 각 서비스가 상대의 도메인 이벤트를 구독해 다음 동작과 보상을 자율 수행 | **2~3개 서비스 이하의 단순 흐름에 적합.** 참여 서비스가 늘어나면 전체 진행 상태 파악이 어렵고 서비스 간 순환 이벤트 의존성이 생기기 쉬움 |
| **Orchestration** *(중앙 상태 머신)* | 전용 **Saga Orchestrator**가 상태 테이블을 영속화하며 각 서비스에 명시적 커맨드 전송 및 실패 시 역순 보상 지시 | **결제·주문·물류 등 복잡한 핵심 비즈니스 표준.** 타임아웃·재시도·현재 단계 추적이 한곳에 모이나 오케스트레이터 자체의 고가용성(Outbox 결합) 설계 필수 |

**Saga의 치명적 약점 — `ACID` 중 격리성(`I`)의 실종과 3대 방어 기법**

Saga에서 `T1`(포인트 차감)이 로컬 DB에 커밋된 직후 아직 `T2`(재고 확정)가 끝나지 않은 시점에 다른 트랜잭션이 계좌를 조회하거나 환불 Saga를 동시에 실행하면, 확정되지 않은 중간 상태를 읽거나 덮어쓰는 **Dirty Read / Lost Update**가 발생합니다. 이를 막는 3대 방어 기법은 다음과 같습니다.

1. **시맨틱 락(Semantic Lock):** `T1` 단계에서 잔액을 바로 확정 차감하지 않고 애플리케이션 수준의 상태 플래그(`status = 'PENDING_ORDER'` 또는 `frozen_amount` 별도 적립)를 세워 타 Saga가 해당 자원을 건드리지 못하게 표시한 뒤, 전체 Saga가 성공하거나 보상될 때 해제합니다.
2. **피벗 트랜잭션(Pivot Transaction) 배치와 Retryable 단계 분리:** 성공 여부가 갈리는 가장 실패 확률이 높은 검증·결제 승인 단계(Pivot)를 앞쪽에 두고, 실패 시 그 앞의 `Compensatable` 단계만 역순 보상합니다. 반면 취소할 수 없거나 외부 파급이 큰 작업(알림 발송, 외부 정산 확정)은 반드시 피벗 성공 이후의 **순방향 재시도 전용 단계(Retryable Steps)**로 배치합니다.
3. **교환 법칙 및 멱등성 강제:** 네트워크 타임아웃으로 인해 오케스트레이터는 커맨드와 보상 요청을 **최소 1회 이상(At-Least-Once)** 재전송할 수 있으며, 때로는 지연된 정방향 요청보다 취소 보상 요청이 먼저 도착할 수도 있으므로 각 참여 서비스는 요청 ID 기준 멱등성과 선취소 마킹 방어를 구현해야 합니다.

**영속 상태 로그 기반 정식 `Saga` 오케스트레이터 구현**

실무 프로덕션에서는 오케스트레이터 파드가 실행 도중 재시작되어도 중단 지점부터 재시도나 역순 보상을 이어갈 수 있도록 각 단계의 전이(`STARTED` → `COMPLETED` / `COMPENSATED` / `RECONCILIATION_REQUIRED`)를 `SagaLogStore`에 영속 기록합니다.

```go
package main

import (
	"context"
	"errors"
	"fmt"
	"sync"
	"time"
)

type StepKind uint8

const (
	StepCompensatable StepKind = iota // 실패 시 역방향 보상 대상
	StepPivot                         // 성공/실패 분기점(Pivot)
	StepRetryable                     // Pivot 이후 취소 불가: 성공할 때까지 순방향 재시도
)

type SagaStatus string

const (
	StatusStarted                SagaStatus = "STARTED"
	StatusCompleted              SagaStatus = "COMPLETED"
	StatusCompensated            SagaStatus = "COMPENSATED"
	StatusReconciliationRequired SagaStatus = "RECONCILIATION_REQUIRED"
)

type SagaLogEntry struct {
	SagaID string
	Step   string
	Status SagaStatus
}

// SagaLogStore는 파드 재시작 시에도 진행·보상 상태를 복구할 수 있도록 영속 로그를 기록합니다.
type SagaLogStore interface {
	Append(ctx context.Context, entry SagaLogEntry) error
}

type InMemorySagaLog struct {
	mu      sync.Mutex
	entries []SagaLogEntry
}

func (l *InMemorySagaLog) Append(_ context.Context, entry SagaLogEntry) error {
	l.mu.Lock()
	defer l.mu.Unlock()
	l.entries = append(l.entries, entry)
	return nil
}

type SagaStep[T any] struct {
	Name       string
	Kind       StepKind
	Execute    func(ctx context.Context, data T) error
	Compensate func(ctx context.Context, data T) error // 반드시 멱등(Idempotent)하게 구현해야 함
}

type SagaOrchestrator[T any] struct {
	log        SagaLogStore
	maxRetries int
}

func NewSagaOrchestrator[T any](log SagaLogStore, maxRetries int) *SagaOrchestrator[T] {
	if maxRetries <= 0 {
		maxRetries = 3
	}
	return &SagaOrchestrator[T]{log: log, maxRetries: maxRetries}
}

func (o *SagaOrchestrator[T]) Run(ctx context.Context, sagaID string, steps []SagaStep[T], data T) error {
	var compensatable []SagaStep[T]

	for _, step := range steps {
		_ = o.log.Append(ctx, SagaLogEntry{SagaID: sagaID, Step: step.Name, Status: StatusStarted})

		if step.Kind == StepRetryable {
			if err := o.retry(ctx, func() error { return step.Execute(ctx, data) }); err != nil {
				_ = o.log.Append(ctx, SagaLogEntry{SagaID: sagaID, Step: step.Name, Status: StatusReconciliationRequired})
				return fmt.Errorf("retryable step %s exhausted: %w", step.Name, err)
			}
			_ = o.log.Append(ctx, SagaLogEntry{SagaID: sagaID, Step: step.Name, Status: StatusCompleted})
			continue
		}

		if err := step.Execute(ctx, data); err != nil {
			// Pivot 이전(또는 Pivot 자체) 실패: 완료된 Compensatable 단계만 역순(LIFO)으로 멱등 보상합니다.
			for i := len(compensatable) - 1; i >= 0; i-- {
				compStep := compensatable[i]
				if compStep.Compensate == nil {
					continue
				}
				if compErr := o.retry(ctx, func() error { return compStep.Compensate(ctx, data) }); compErr != nil {
					_ = o.log.Append(ctx, SagaLogEntry{
						SagaID: sagaID,
						Step:   compStep.Name,
						Status: StatusReconciliationRequired,
					})
					return fmt.Errorf("compensation failed at %s (cause=%w): %w", compStep.Name, err, compErr)
				}
				_ = o.log.Append(ctx, SagaLogEntry{SagaID: sagaID, Step: compStep.Name, Status: StatusCompensated})
			}
			return fmt.Errorf("saga compensated after %s failure: %w", step.Name, err)
		}

		_ = o.log.Append(ctx, SagaLogEntry{SagaID: sagaID, Step: step.Name, Status: StatusCompleted})
		if step.Kind == StepCompensatable {
			compensatable = append(compensatable, step)
		}
	}
	return nil
}

func (o *SagaOrchestrator[T]) retry(ctx context.Context, op func() error) error {
	var lastErr error
	for attempt := range o.maxRetries {
		if err := ctx.Err(); err != nil {
			return err
		}
		if lastErr = op(); lastErr == nil {
			return nil
		}
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(time.Duration(attempt+1) * 5 * time.Millisecond):
		}
	}
	return lastErr
}

func main() {
	logStore := &InMemorySagaLog{}
	orch := NewSagaOrchestrator[string](logStore, 3)

	steps := []SagaStep[string]{
		{
			Name: "hold-points",
			Kind: StepCompensatable,
			Execute: func(_ context.Context, id string) error {
				fmt.Printf("[%s] points held (PENDING)\n", id)
				return nil
			},
			Compensate: func(_ context.Context, id string) error {
				fmt.Printf("[%s] points released (compensating tx)\n", id)
				return nil
			},
		},
		{
			Name: "authorize-payment",
			Kind: StepPivot,
			Execute: func(_ context.Context, _ string) error {
				return errors.New("insufficient card balance")
			},
		},
		{
			Name: "dispatch-receipt",
			Kind: StepRetryable,
			Execute: func(_ context.Context, id string) error {
				fmt.Printf("[%s] receipt sent\n", id)
				return nil
			},
		},
	}

	err := orch.Run(context.Background(), "saga-901", steps, "order-901")
	fmt.Printf("outcome=%v | loggedEvents=%d\n", err, len(logStore.entries))
}
```

**트레이드오프 및 면접·실무 함정**

* **트레이드오프:** 단일 DB 트랜잭션을 마이크로서비스 Saga로 쪼개는 순간 개발 복잡도는 몇 배로 치솟습니다(시맨틱 락 상태 관리, 역순 보상 로직, 보상 실패 대비 정산 대사 배치까지 모두 직접 구현해야 합니다). 따라서 도메인 경계가 아직 유동적이거나 강한 원자적 일관성이 핵심인 두 테이블은 섣불리 마이크로서비스로 분리하기보다 같은 DB 안에 두어 선행 문서 `02`의 로컬 트랜잭션을 활용하는 편이 훨씬 견고합니다.
* **면접·실무 함정 (보상 트랜잭션은 `ROLLBACK`이 아닙니다):** DB 롤백은 흔적을 지우지만 Saga의 보상은 **이미 외부에 커밋된 이력 위에 반대 방향의 새 거래(취소 전표)를 추가 기록**하는 행위입니다. 또한 보상 API 호출이 일시적 네트워크 장애로 실패할 경우 데이터 불일치가 고착되므로, 보상 단계는 포기하지 않고 백그라운드 워커가 지수 백오프로 끝까지 재시도하되 한계 초과 시 대사(Reconciliation) 큐와 알람으로 에스컬레이션하도록 설계해야 합니다.

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **Split-Brain · Quorum** | `W + R >= N + 1`로 쓰기/읽기 집합 교집합 확보, Read Repair와 Merkle Tree Anti-Entropy로 수렴 | 구 리더 살아남아 중복 주문 확정, 과도기 동시 읽기 값 역전, 부분 실패 쓰기 미롤백, Sloppy Quorum 교집합 붕괴 | 선형성 필요 시 Quorum 대신 Raft 합의 전환, 비동기 Read Repair + 백그라운드 Anti-Entropy 병행 |
| **Raft 합의 모델** | `Term` 단일 투표 + 과반수(`floor(N/2)+1`) Log Matching 복제 + 현재 `Term` 커밋 + 선출 안전성 제한 | 소수파 고립 구 리더 Stale Read, 짝수(4노드) 배치로 가용성·지연 동반 악화, 동시 출마 Split Vote | `ReadIndex` / `Lease Read` 적용, `3` 또는 `5` 홀수 AZ 배치, Randomized Election Timeout, Multi-Raft |
| **분산 락 · Fencing** | 효율성 락(`NX PX`+Lua)과 정합성 락 분리, 락 서버 단조 증가 Fencing Token을 최종 저장소가 검증 | GC STW/CPU 스로틀링으로 TTL 만료 후 깨어난 워커 1이 워커 2 결과를 옛 값으로 덮어쓰기 | 저장소 계층에서 `token <= highestToken` 원자 거부, RDBMS가 있다면 `FOR UPDATE`/버전 증가 우선 |
| **2PC vs 정식 Saga** | 영속 로그 기반 `Compensatable`(LIFO 멱등 보상) · `Pivot` · `Retryable`(순방향 재시도) 분리 | 2PC 코디네이터 장애로 전역 행 락 정지, Saga 중간 Dirty Read, 보상 실패로 불일치 고착 | 시맨틱 락(`PENDING`)으로 격리성 보완, Pivot 이후만 Retryable 배치, 보상 소진 시 대사 큐 에스컬레이션 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Quorum 설정에서 `W + R > N`이면 강한 일관성(Linearizability)이 보장되나요?**
>   **A.** 아니요, 쓰기가 일부 노드에만 반영된 과도기 동시 읽기에서 옛 값과 새 값이 번갈아 보일 수 있고 부분 실패 쓰기의 자동 롤백도 없으며 Sloppy Quorum 활성화 시 교집합 자체가 깨지므로, 선형성이 필요하면 Raft 같은 합의와 `ReadIndex`를 써야 합니다.
> * **Q. Raft 클러스터를 3대 대신 4대로 늘리면 내결함성이 더 높아지나요?**
>   **A.** 아니요, 3노드의 과반수는 2(1대 장애 허용)이고 4노드의 과반수는 3(여전히 1대 장애만 허용)이므로 내결함성은 전혀 늘지 않은 채 쓰기 확인 대상만 늘어 지연과 장애 확률만 커지므로 항상 `3` 또는 `5` 같은 홀수로 구성합니다.
> * **Q. Redis Redlock을 도입하면 분산 락으로 데이터 정합성을 항상 안전하게 지킬 수 있나요?**
>   **A.** 아니요, 락을 쥔 워커가 GC STW나 CPU 스로틀링으로 TTL 이상 멈췄다 깨어나는 Process Pause는 막지 못하므로, 최종 저장소가 단조 증가하는 Fencing Token을 비교해 구 토큰의 지연 쓰기를 직접 거부해야 안전합니다.
> * **Q. Saga에서 Pivot 단계 이후의 작업이 실패하면 앞 단계들을 보상 트랜잭션으로 롤백하면 되지 않나요?**
>   **A.** 아니요, 결제 승인이나 외부 정산 같은 Pivot 단계를 통과한 뒤에는 이미 돌이킬 수 없는 상태 전이가 발생했으므로 앞선 단계를 보상 취소할 수 없으며, Pivot 이후 단계(`Retryable Steps`)는 멱등성을 보장한 채 성공할 때까지 순방향으로 재시도해야 합니다.

---

# Part 2. 연쇄 장애 격리와 멀티코어 레질리언스

## 구획 3. 유량 제어(`Rate Limit`)와 `Circuit Breaker` · `Bulkhead` (`4.6 → 5.6`)

<a id="retry-storm-jitter-and-deadline-budget"></a>
### `4.6` [Bridge 2] 재시도 폭풍(Retry Storm), 지수 백오프 Full Jitter, 계층형 `context` 데드라인 예산

Part 1에서 분산 합의와 복제, 분산 락을 통해 데이터 정합성의 바닥을 다졌다면, Part 2에서는 부분 지연이 서비스 전체 붕괴로 번지지 않게 자르는 레질리언스 방어 체계를 다룹니다. 분산 환경에서 가장 치명적인 장애는 하위 서버가 깔끔하게 죽어 `Connection Refused`를 즉시 반환하는 경우가 아니라, 응답 시간이 평소 `20ms`에서 `15초`로 늘어지는 **회색 장애(Gray Failure / Slow Dependency)**입니다. 메인 API 게이트웨이가 상품 상세 응답에 부가 추천 목록을 합쳐 내려주느라 `15초`씩 대기하기 시작하면, 수초 만에 게이트웨이의 비동기 동시 요청 한도와 소켓·메모리 풀이 추천 대기 요청들로 가득 차버립니다. 결국 추천과 전혀 무관한 로그인·결제 API까지 동반 질식하며 전 서비스가 `503`을 반환하는 **연쇄 장애(Cascading Failure)**가 발생합니다.

여기에 각 마이크로서비스 계층이 선의로 넣은 무분별한 재시도가 겹치면 피해는 기하급수적으로 커집니다. API 게이트웨이가 `3회` 재시도하고, 중간 주문 서비스가 `3회` 재시도하며, 하위 결제 어댑터가 `3회` 재시도하도록 설정되어 있으면 말단 DB가 흔들리는 순간 클라이언트 요청 1건당 **`3 × 3 × 3 = 27배`로 증폭된 트래픽 폭탄(Retry Storm)**이 꽂혀 복구를 사실상 마비시킵니다. 또한 모든 클라이언트가 동일한 고정 간격(`1s`, `2s`, `4s`)으로 재시도를 수행하면 트래픽 파도가 동시에 몰리는 군집 현상(Thundering Herd)이 반복됩니다.

이를 막기 위한 3가지 실무 방어 원칙은 다음과 같습니다.

* **단일 계층 재시도와 Retry Budget:** 재시도는 장애 지점과 직접 맞닿은 단일 계층(보통 최상단 게이트웨이 또는 말단 클라이언트 중 한 곳)에서만 수행하고 나머지 계층은 에러를 즉시 상위로 전파합니다. 아울러 전체 프로세스 단위로 정상 요청의 최대 `10%`까지만 재시도를 허용하는 **Retry Budget**을 두어 대규모 장애 시 재시도 자체를 차단합니다.
* **지수 백오프 Full Jitter:** 대기 시간 상한을 지수적으로 늘리되(`min(cap, base * 2^attempt)`), 실제 대기 시간은 `0`과 해당 상한 사이에서 균등 난수로 뽑아(`rand(0, upper)`) 동시 재시도 파도를 시간 축으로 평탄하게 흩뿌립니다.
* **계층형 `context` 데드라인 예산(Deadline Budget):** 게이트웨이 진입 시 전체 SLA 예산(예: `1500ms`)을 `context.WithTimeout`으로 부여하고, 하위 호출 직전 `ctx.Deadline()` 잔여 시간을 검사합니다. 남은 시간이 최소 처리 하한(예: `50ms`)보다 적으면 네트워크 I/O를 시작조차 하지 않고 즉시 조기 실패(Fail-Fast)하며, 충분할 경우 직렬화·전파 마진을 차감한 예산만 하위 `context`로 전파합니다.

```go
package retrybudget

import (
	"context"
	"errors"
	"fmt"
	"math/rand/v2"
	"sync/atomic"
	"time"
)

var (
	ErrBudgetExhausted    = errors.New("retry budget exhausted")
	ErrInsufficientBudget = errors.New("remaining deadline budget below hop minimum")
)

// RetryBudget은 전체 정상 요청 대비 재시도 비율 상한(예: 10%)을 락 없이 강제합니다.
// scale=1000 기준으로 1차 요청은 ratioPermille(100)만큼 크레딧을 적립하고, 재시도는 1000을 차감합니다.
type RetryBudget struct {
	tokens        atomic.Int64
	ratioPermille int64
	maxReserve    int64
}

func NewRetryBudget(ratioPermille, initialReserve, maxReserve int64) *RetryBudget {
	b := &RetryBudget{
		ratioPermille: ratioPermille,
		maxReserve:    maxReserve * 1000,
	}
	b.tokens.Store(initialReserve * 1000)
	return b
}

func (b *RetryBudget) RecordPrimary() {
	for {
		cur := b.tokens.Load()
		next := cur + b.ratioPermille
		if next > b.maxReserve {
			next = b.maxReserve
		}
		if next == cur || b.tokens.CompareAndSwap(cur, next) {
			return
		}
	}
}

func (b *RetryBudget) TryAcquireRetry() bool {
	for {
		cur := b.tokens.Load()
		if cur < 1000 {
			return false
		}
		if b.tokens.CompareAndSwap(cur, cur-1000) {
			return true
		}
	}
}

// FullJitterBackoff는 [0, min(cap, base * 2^attempt)) 범위에서 균등 난수를 선택해
// 동시 다발적인 재시도 파도를 분산시킵니다.
func FullJitterBackoff(attempt int, base, maxCap time.Duration) time.Duration {
	if attempt < 0 {
		attempt = 0
	}
	shift := min(attempt, 30)
	upper := base << shift
	if upper <= 0 || upper > maxCap {
		upper = maxCap
	}
	if upper <= 1 {
		return upper
	}
	return time.Duration(rand.Int64N(int64(upper)))
}

// WithHopBudget은 상위 context의 잔여 데드라인이 최소 요구 시간(minRequired) 미만이면
// 하위 호출을 시작하지 않고 조기 실패시키며, 직렬화 마진을 제외한 예산을 하위로 전달합니다.
func WithHopBudget(ctx context.Context, minRequired, safetyMargin time.Duration) (context.Context, context.CancelFunc, error) {
	deadline, ok := ctx.Deadline()
	if !ok {
		hopCtx, cancel := context.WithTimeout(ctx, minRequired+safetyMargin)
		return hopCtx, cancel, nil
	}
	remaining := time.Until(deadline)
	if remaining < minRequired {
		return nil, func() {}, fmt.Errorf("%w: remaining=%s min=%s", ErrInsufficientBudget, remaining, minRequired)
	}
	budget := max(remaining-safetyMargin, minRequired)
	hopCtx, cancel := context.WithTimeout(ctx, budget)
	return hopCtx, cancel, nil
}

func RetryWithBudget(
	ctx context.Context,
	budget *RetryBudget,
	maxAttempts int,
	base, maxCap time.Duration,
	isRetryable func(error) bool,
	fn func(context.Context) error,
) error {
	budget.RecordPrimary()

	var lastErr error
	for attempt := 0; attempt < maxAttempts; attempt++ {
		if err := ctx.Err(); err != nil {
			return err
		}
		hopCtx, cancel, err := WithHopBudget(ctx, 50*time.Millisecond, 20*time.Millisecond)
		if err != nil {
			if lastErr != nil {
				return fmt.Errorf("%w (last=%v)", err, lastErr)
			}
			return err
		}
		lastErr = fn(hopCtx)
		cancel()
		if lastErr == nil {
			return nil
		}
		if !isRetryable(lastErr) || attempt == maxAttempts-1 {
			return lastErr
		}
		if !budget.TryAcquireRetry() {
			return fmt.Errorf("%w: %v", ErrBudgetExhausted, lastErr)
		}

		wait := FullJitterBackoff(attempt, base, maxCap)
		if dl, ok := ctx.Deadline(); ok && time.Until(dl) <= wait+50*time.Millisecond {
			return fmt.Errorf("%w: backoff(%s) exceeds deadline", ErrInsufficientBudget, wait)
		}
		timer := time.NewTimer(wait)
		select {
		case <-ctx.Done():
			timer.Stop()
			return ctx.Err()
		case <-timer.C:
		}
	}
	return lastErr
}
```

---

<a id="rate-limiting-token-bucket-and-gcra"></a>
### `5.1` 유량 제어 알고리즘(고정/슬라이딩 윈도우 vs Token Bucket · GCRA) 멀티코어 안전 구현

**Rate Limiting(인바운드 유량 제한 — 상위로부터 나를 보호)**은 클라이언트나 특정 테넌트의 과도한 호출이 서버 처리 용량을 넘지 못하게 입구에서 `429 Too Many Requests`로 잘라내는 방어벽입니다.

| 알고리즘 | 내부 동작 원리 | 버스트 허용 및 경계 문제 | 메모리 · 멀티코어 연산 특성 |
| :--- | :--- | :--- | :--- |
| **Token Bucket** *(업계 표준)* | 최대 용량 `B`인 버킷에 초당 `R`개씩 토큰이 충전됨. 요청마다 토큰 `1개` 차감 | 용량 `B`만큼 **자연스러운 단기 버스트 허용** 후 평균 속도 `R`로 수렴 | 키당 `(남은 토큰 수, 마지막 갱신 시각)` 숫자 2개 저장 (`O(1)`), 다중 변수 갱신 시 락 필요 |
| **Leaky Bucket** | 구멍 뚫린 양동이(큐)에 요청을 담고 **항상 일정한 고정 속도**로만 배출 | 버스트를 허용하지 않고 평탄화(Smoothing) 강제, 큐 초과 시 드롭 | 외부 결제 · 레거시 API처럼 일정한 호출 간격이 요구될 때 유리 |
| **Fixed Window Counter** | `1분` 고정 시간 창(`12:00`, `12:01`)마다 카운터 증가 | **창 경계 `2배` 폭주 취약점:** 분당 `100건` 제한이어도 `12:00:59`에 `100건` + `12:01:00`에 `100건`이 몰리면 **`2초` 동안 `200건` 통과** | 가장 단순하나 경계 스파이크 방어 불가 |
| **Sliding Window Counter** | 모든 요청 시각을 저장하는 Log 방식(`O(N)` 메모리 폭발) 대신, **`이전 창 카운트 × 겹치는 시간 비율 + 현재 창 카운트`**로 근사 계산 | 창 경계 `2배` 폭주를 매끄럽게 억제 | 키당 카운터 2개만으로 높은 정확도 달성 (`O(1)`) |
| **GCRA** *(Generic Cell Rate Algorithm)* | **이론적 도달 시각(`TAT`: Theoretical Arrival Time)** 단일 타임스탬프를 갱신해 토큰 충전과 소비를 등가 계산 | 용량 `B`만큼 버스트 허용 후 평균 속도 `R`로 수렴(Token Bucket과 수학적 동치) | 키당 `int64` 값 **단 1개**만 저장하므로 **락 없는 단일 `atomic.Int64` CAS 루프**로 멀티코어 선형화 가능 |

멀티코어 Go 서버에서 Token Bucket은 `tokens`와 `lastRefill` 2개 변수를 동시에 갱신해야 하므로 `sync.Mutex`를 잡거나 64비트 워드에 패킹해야 합니다. 반면 **GCRA**는 `TAT` 단 하나의 `int64` 나노초 타임스탬프만 유지하므로, `emissionInterval = 1s / rate`와 `burstOffset = (burst - 1) * emissionInterval` 상수를 이용해 락 없이 `CompareAndSwap` 루프만으로 경합을 해소합니다. 한편 분산 API 게이트웨이 여러 대가 단일 제한량을 공유해야 할 때는, Redis에서 읽기 후 쓰기 경쟁 상태(Race Condition)를 피하기 위해 토큰 차감 수식이나 GCRA `TAT` 계산을 **단일 Redis Lua 스크립트**로 묶어 원자적으로 실행합니다.

```go
package ratelimit

import (
	"sync"
	"sync/atomic"
	"time"
)

// GCRALimiter는 TAT(Theoretical Arrival Time) 단일 int64 타임스탬프와 CAS 루프만으로
// 멀티코어 환경에서 락 없이 Token Bucket과 수학적으로 동치인 유량 제어를 수행합니다.
type GCRALimiter struct {
	emissionInterval int64 // 토큰 1개 간격(ns) = 1s / rate
	burstOffset      int64 // (burst - 1) * emissionInterval
	tatNano          atomic.Int64
}

func NewGCRALimiter(ratePerSec float64, burst int64) *GCRALimiter {
	if ratePerSec <= 0 {
		ratePerSec = 1
	}
	if burst < 1 {
		burst = 1
	}
	interval := int64(float64(time.Second) / ratePerSec)
	return &GCRALimiter{
		emissionInterval: interval,
		burstOffset:      (burst - 1) * interval,
	}
}

func (g *GCRALimiter) AllowAt(now time.Time) (allowed bool, retryAfter time.Duration) {
	nowNano := now.UnixNano()
	for {
		curTAT := g.tatNano.Load()
		allowAt := curTAT - g.burstOffset
		if nowNano < allowAt {
			return false, time.Duration(allowAt - nowNano)
		}
		base := curTAT
		if nowNano > base {
			base = nowNano
		}
		newTAT := base + g.emissionInterval
		if g.tatNano.CompareAndSwap(curTAT, newTAT) {
			return true, 0
		}
	}
}

// SlidingWindowLimiter는 키당 카운터 2개(이전 창, 현재 창)만으로
// O(N) 로그 메모리 폭발 없이 창 경계 2배 폭주를 억제합니다.
type SlidingWindowLimiter struct {
	mu              sync.Mutex
	windowNs        int64
	limit           int64
	currWindowStart int64
	prevCount       int64
	currCount       int64
}

func NewSlidingWindowLimiter(window time.Duration, limit int64, start time.Time) *SlidingWindowLimiter {
	wNs := window.Nanoseconds()
	nowNs := start.UnixNano()
	return &SlidingWindowLimiter{
		windowNs:        wNs,
		limit:           limit,
		currWindowStart: nowNs - (nowNs % wNs),
	}
}

func (s *SlidingWindowLimiter) AllowAt(now time.Time) bool {
	s.mu.Lock()
	defer s.mu.Unlock()

	nowNs := now.UnixNano()
	windowStart := nowNs - (nowNs % s.windowNs)
	if windowStart > s.currWindowStart {
		steps := (windowStart - s.currWindowStart) / s.windowNs
		if steps == 1 {
			s.prevCount = s.currCount
		} else {
			s.prevCount = 0
		}
		s.currCount = 0
		s.currWindowStart = windowStart
	}

	elapsed := nowNs - s.currWindowStart
	overlapWeight := float64(s.windowNs-elapsed) / float64(s.windowNs)
	estimated := float64(s.prevCount)*overlapWeight + float64(s.currCount)
	if estimated+1 > float64(s.limit) {
		return false
	}
	s.currCount++
	return true
}
```

---

<a id="circuit-breaker-and-bulkhead-isolation"></a>
### `5.6` `sync/atomic` · `RWMutex` · `context` 기반 `CircuitBreaker`(Half-Open 단일 프로브 제한)와 세마포어 `Bulkhead` 구현

Rate Limiting이 인바운드 트래픽으로부터 서버를 지킨다면, 아웃바운드 호출에서 죽어가는 하위 서비스를 조기 차단하고 장애 반경을 물리적으로 격리하는 장치가 **Circuit Breaker**와 **Bulkhead**입니다.

**1. Circuit Breaker (서킷 브레이커 — 죽어가는 하위 서비스 호출 조기 차단)**

전기 차단기처럼 하위 의존성의 실패율이나 타임아웃(`Slow Call`) 비율이 임계치를 넘으면 아웃바운드 호출 회로를 열어 무의미한 대기와 재시도 공격을 동시에 끊어냅니다.

* **`CLOSED` (정상 닫힘):** 요청을 정상 통과시키며 실패·타임아웃 비율을 집계합니다. 표본이 너무 적을 때 단 1건의 에러로 회로가 열리는 오탐을 막기 위해 **최소 호출 표본 수(`MinimumCalls`, 예: `20`)** 이상이 쌓인 뒤에만 임계 실패율(예: `0.5` = `50%`)을 판정합니다. 또한 오래된 표본이 현재 상태를 왜곡하지 않도록 `MinimumCalls * 2`에 도달하면 카운터를 절반 감쇠(Decay)시킵니다.
* **`OPEN` (차단 열림):** 임계치 초과 시 진입합니다. 지정된 휴식 시간(`OpenDuration`, 예: `10s`) 동안 **네트워크 호출을 아예 시도하지 않고 `0ms` 만에 즉시 에러를 반환하거나 기본 대체값(Fallback — 예: 빈 추천 배열 `[]`)을 돌려주어** 상위 서버 자원을 보호하고 하위 서버에 복구 시간을 줍니다.
* **`HALF_OPEN` (반열림 탐색):** 휴식 시간이 지나면 회로를 한꺼번에 활짝 열지 않습니다. 대기하던 수만 요청이 한꺼번에 쏟아지면 갓 살아난 하위 서버가 다시 즉사하기 때문입니다. 따라서 `sync/atomic`과 `epoch` 세대 번호로 보호된 **엄격한 단일 프로브(`HalfOpenMaxProbes = 1`, 또는 `2~3건` 제한)만 통과**시킵니다. 탐색 요청이 모두 성공하면 `CLOSED`로 복귀하고, 단 1건이라도 실패하면 즉시 다시 `OPEN`으로 되돌아갑니다.

**2. Bulkhead (벌크헤드 격벽 — 장애 반경의 물리적 칸막이)**

선박 밑바닥 한 구획이 침수되더라도 배 전체가 가라앉지 않도록 격벽으로 칸을 나누는 원리입니다. 서킷 브레이커가 실패율을 감지해 열리기 전까지의 수 초 동안에도 공용 커넥션 풀과 고루틴 동시성 한도가 고갈될 수 있습니다. 이를 막기 위해 **호출 대상 서비스나 중요도별로 버퍼드 채널 세마포어(`chan struct{}`)를 격리 배정**합니다(예: 전체 한도 `100` 중 결제 전용 `50`, 주문 전용 `35`, 추천 전용 `15`). 추천 서버가 `15초` 회색 장애에 빠져도 최대 `15개` 슬롯만 잠길 뿐, 결제와 주문의 `85개` 슬롯은 영향을 받지 않습니다.

**트레이드오프 및 실무 선택 기준**

* **자해 장애(False Positive)와 예외 필터링:** 서킷 브레이커와 타임아웃(`CallTimeout`, 예: `1500ms`)을 지나치게 민감하게 설정하면 일시적인 네트워크 지터에도 회로가 열려 정상 요청까지 실패시키는 자해 장애가 발생합니다. 특히 모든 에러를 실패로 집계하면 사용자가 잘못된 입력을 보내 발생한 정상 비즈니스 에러(`400 Bad Request`, `404 Not Found`) 때문에 회로가 열리는 참사가 벌어지므로, **반드시 `IsFailure` 필터로 `context.DeadlineExceeded`와 `5xx` 서버 오류만 실패 지표에 반영**해야 합니다.
* **자원 활용률 트레이드오프:** Bulkhead로 자원 풀을 잘게 나누면 평시에 남는 유휴 슬롯을 다른 경로가 빌려 쓰지 못해 전체 자원 활용 효율이 다소 낮아집니다. 그럼에도 외부 서드파티 API나 비핵심 내부 마이크로서비스를 호출할 때는 **`CircuitBreaker(OPEN 시 즉시 차단·Fallback) → Bulkhead(동시성 격벽) → 엄격한 context 타임아웃`** 순으로 감싸는 것이 안전합니다. 이미 열린 서킷에서 Bulkhead 슬롯을 불필요하게 소모하지 않기 위해서입니다.

```go
package isolation

import (
	"context"
	"errors"
	"fmt"
	"sync"
	"sync/atomic"
	"time"
)

var (
	ErrCircuitOpen      = errors.New("circuit breaker is open; failing fast")
	ErrBulkheadRejected = errors.New("bulkhead partition saturated")
)

type CircuitState int32

const (
	StateClosed CircuitState = iota
	StateOpen
	StateHalfOpen
)

type CircuitBreakerOptions struct {
	MinimumCalls          int64
	FailureThresholdRatio float64
	OpenDuration          time.Duration
	HalfOpenMaxProbes     int32 // 1이면 엄격한 단일 프로브 제한
	CallTimeout           time.Duration
	IsFailure             func(error) bool // 4xx 비즈니스 에러를 제외하고 5xx·타임아웃만 true 반환
}

type BreakerSnapshot struct {
	State       CircuitState
	TotalCalls  int64
	FailedCalls int64
	Epoch       uint64
}

type CircuitBreaker struct {
	opts             CircuitBreakerOptions
	state            atomic.Int32
	openedAtNano     atomic.Int64
	halfOpenInFlight atomic.Int32
	halfOpenSuccess  atomic.Int32
	epoch            atomic.Uint64

	mu          sync.RWMutex
	totalCalls  int64
	failedCalls int64
}

func NewCircuitBreaker(opts CircuitBreakerOptions) *CircuitBreaker {
	if opts.HalfOpenMaxProbes <= 0 {
		opts.HalfOpenMaxProbes = 1
	}
	if opts.MinimumCalls <= 0 {
		opts.MinimumCalls = 20
	}
	if opts.FailureThresholdRatio <= 0 {
		opts.FailureThresholdRatio = 0.5
	}
	if opts.CallTimeout <= 0 {
		opts.CallTimeout = 1500 * time.Millisecond
	}
	if opts.IsFailure == nil {
		opts.IsFailure = func(err error) bool { return err != nil }
	}
	return &CircuitBreaker{opts: opts}
}

func (cb *CircuitBreaker) State() CircuitState {
	return CircuitState(cb.state.Load())
}

func (cb *CircuitBreaker) Snapshot() BreakerSnapshot {
	cb.mu.RLock()
	defer cb.mu.RUnlock()
	return BreakerSnapshot{
		State:       CircuitState(cb.state.Load()),
		TotalCalls:  cb.totalCalls,
		FailedCalls: cb.failedCalls,
		Epoch:       cb.epoch.Load(),
	}
}

func (cb *CircuitBreaker) Execute(
	ctx context.Context,
	action func(context.Context) error,
	fallback func(error) error,
) error {
	rejectOrFallback := func(err error) error {
		if fallback != nil {
			return fallback(err)
		}
		return err
	}

	// 빠른 경로: OPEN 상태이며 휴식 시간이 아직 남았으면 락 없이 0ms 즉시 거부합니다.
	if CircuitState(cb.state.Load()) == StateOpen {
		if time.Now().UnixNano()-cb.openedAtNano.Load() < cb.opts.OpenDuration.Nanoseconds() {
			return rejectOrFallback(ErrCircuitOpen)
		}
	}

	isHalfOpenProbe := false
	var probeEpoch uint64

	if CircuitState(cb.state.Load()) != StateClosed {
		// OPEN -> HALF_OPEN 전이 및 프로브 슬롯 획득을 단일 임계 구역에서 원자적으로 직렬화해
		// ABA 경합 없이 HalfOpenMaxProbes(기본 1건) 초과 탐색을 엄격히 차단합니다.
		cb.mu.Lock()
		now := time.Now().UnixNano()
		if CircuitState(cb.state.Load()) == StateOpen {
			if now-cb.openedAtNano.Load() < cb.opts.OpenDuration.Nanoseconds() {
				cb.mu.Unlock()
				return rejectOrFallback(ErrCircuitOpen)
			}
			cb.halfOpenInFlight.Store(0)
			cb.halfOpenSuccess.Store(0)
			cb.epoch.Add(1)
			cb.state.Store(int32(StateHalfOpen))
		}
		if CircuitState(cb.state.Load()) == StateHalfOpen {
			if cb.halfOpenInFlight.Load() >= cb.opts.HalfOpenMaxProbes {
				cb.mu.Unlock()
				return rejectOrFallback(ErrCircuitOpen)
			}
			cb.halfOpenInFlight.Add(1)
			isHalfOpenProbe = true
			probeEpoch = cb.epoch.Load()
		}
		cb.mu.Unlock()
	}

	callCtx, cancel := context.WithTimeout(ctx, cb.opts.CallTimeout)
	defer cancel()

	err := action(callCtx)
	if err == nil || !cb.opts.IsFailure(err) {
		cb.onSuccess(isHalfOpenProbe, probeEpoch)
		return err
	}

	cb.onFailure(isHalfOpenProbe, probeEpoch)
	if fallback != nil {
		return fallback(err)
	}
	return err
}

func (cb *CircuitBreaker) onSuccess(isHalfOpenProbe bool, probeEpoch uint64) {
	if isHalfOpenProbe {
		cb.mu.Lock()
		defer cb.mu.Unlock()
		cb.halfOpenInFlight.Add(-1)
		if cb.epoch.Load() != probeEpoch || CircuitState(cb.state.Load()) != StateHalfOpen {
			return
		}
		if cb.halfOpenSuccess.Add(1) >= cb.opts.HalfOpenMaxProbes {
			cb.totalCalls = 0
			cb.failedCalls = 0
			cb.epoch.Add(1)
			cb.state.Store(int32(StateClosed))
		}
		return
	}
	cb.recordClosedOutcome(false)
}

func (cb *CircuitBreaker) onFailure(isHalfOpenProbe bool, probeEpoch uint64) {
	if isHalfOpenProbe {
		cb.mu.Lock()
		defer cb.mu.Unlock()
		cb.halfOpenInFlight.Add(-1)
		if cb.epoch.Load() != probeEpoch || CircuitState(cb.state.Load()) != StateHalfOpen {
			return
		}
		cb.openedAtNano.Store(time.Now().UnixNano())
		cb.epoch.Add(1)
		cb.state.Store(int32(StateOpen))
		return
	}
	cb.recordClosedOutcome(true)
}

func (cb *CircuitBreaker) recordClosedOutcome(isFailure bool) {
	cb.mu.Lock()
	defer cb.mu.Unlock()

	if CircuitState(cb.state.Load()) != StateClosed {
		return
	}
	cb.totalCalls++
	if isFailure {
		cb.failedCalls++
	}
	if cb.totalCalls >= cb.opts.MinimumCalls {
		ratio := float64(cb.failedCalls) / float64(cb.totalCalls)
		if ratio >= cb.opts.FailureThresholdRatio {
			cb.openedAtNano.Store(time.Now().UnixNano())
			cb.epoch.Add(1)
			cb.state.Store(int32(StateOpen))
			return
		}
		if cb.totalCalls >= cb.opts.MinimumCalls*2 {
			// 윈도우 노후화 방지를 위한 절반 감쇠(Decay)
			cb.totalCalls /= 2
			cb.failedCalls /= 2
		}
	}
}

// BulkheadRegistry는 서비스별 동시 실행 세마포어 풀을 격리해
// 한 구획(예: 추천 15)의 지연이 핵심 구획(예: 결제 50, 주문 35)으로 번지지 않게 차단합니다.
type BulkheadRegistry struct {
	mu    sync.RWMutex
	pools map[string]chan struct{}
}

func NewBulkheadRegistry(quotas map[string]int) *BulkheadRegistry {
	pools := make(map[string]chan struct{}, len(quotas))
	for name, limit := range quotas {
		if limit > 0 {
			pools[name] = make(chan struct{}, limit)
		}
	}
	return &BulkheadRegistry{pools: pools}
}

func (r *BulkheadRegistry) Execute(
	ctx context.Context,
	partition string,
	waitLimit time.Duration,
	fn func(context.Context) error,
) error {
	r.mu.RLock()
	sem, ok := r.pools[partition]
	r.mu.RUnlock()
	if !ok {
		return fmt.Errorf("unknown bulkhead partition: %s", partition)
	}

	if waitLimit <= 0 {
		select {
		case sem <- struct{}{}:
			defer func() { <-sem }()
			return fn(ctx)
		default:
			return fmt.Errorf("%w: partition=%s", ErrBulkheadRejected, partition)
		}
	}

	acquireCtx, cancel := context.WithTimeout(ctx, waitLimit)
	defer cancel()
	select {
	case sem <- struct{}{}:
		defer func() { <-sem }()
		return fn(ctx)
	case <-acquireCtx.Done():
		return fmt.Errorf("%w: partition=%s (%v)", ErrBulkheadRejected, partition, acquireCtx.Err())
	}
}

// ResilientCall은 CircuitBreaker -> Bulkhead -> CallTimeout 순으로 방어벽을 조합합니다.
func ResilientCall(
	ctx context.Context,
	cb *CircuitBreaker,
	bh *BulkheadRegistry,
	partition string,
	fn func(context.Context) error,
	fallback func(error) error,
) error {
	return cb.Execute(ctx, func(cbCtx context.Context) error {
		return bh.Execute(cbCtx, partition, 0, fn)
	}, fallback)
}
```

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **재시도 폭풍과 데드라인 예산** | 단일 계층 재시도 + Retry Budget(`10%` 상한) + Full Jitter(`rand(0, min(cap, base * 2^k))`) + 계층별 `context` 잔여 예산 전파 | 게이트웨이·주문·결제 각 `3회` 재시도로 `27배` 트래픽 폭탄, 고정 간격 Thundering Herd, 이미 만료된 요청에 하위 DB I/O 착수 | 재시도 계층 단일화, `atomic` 크레딧 기반 Retry Budget, 최소 예산 미달 시 I/O 전 조기 실패 |
| **유량 제어(`Rate Limit`)** | Token Bucket(`B`, `R`, `O(1)`), Sliding Window(`이전 창 × 겹침 비율 + 현재 창`), GCRA(단일 `TAT` `atomic.Int64` CAS) | Fixed Window 경계(`12:00:59` + `12:01:00`) `2배` 스파이크(`200건` 통과), Log 방식 `O(N)` 메모리 고갈, 분산 게이트웨이 경쟁 상태 | 멀티코어 로컬은 락 없는 `GCRA` CAS 루프, 분산 공유 한도는 단일 Redis Lua 스크립트 원자 실행 |
| **`Circuit Breaker`** | `CLOSED`(표본 `minimumCalls` 이상 시 실패율 판정, `2x` 도달 시 절반 감쇠) ↔ `OPEN`(즉시 차단/Fallback) ↔ `HALF_OPEN`(단일·소수 프로브 제한) | 하위 `15초` 회색 장애로 전 서비스 `503` 연쇄 붕괴, `400`/`404` 비즈니스 에러 집계로 정상 서비스 서킷 오픈, 복구 직후 동시 요청 폭주로 재사망 | `IsFailure`로 `5xx`·타임아웃만 필터링, `epoch` 기반 `HALF_OPEN` 단일 프로브 직렬화, Fallback 제공 |
| **`Bulkhead` 격벽** | 서비스·중요도별 독립 세마포어(`chan struct{}`) 배정(전체 `100` 중 결제 `50` · 주문 `35` · 추천 `15`) | 서킷 브레이커가 열리기 전 수 초간 공용 커넥션 풀·고루틴이 비핵심 추천 지연에 점유되어 로그인·결제 동반 질식 | `CircuitBreaker → Bulkhead → Timeout` 3종 세트 결합, `context` 취소 연동으로 대기 고루틴 누수 방지 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 서킷 브레이커와 재시도(Retry)를 모든 마이크로서비스 계층에 다 넣으면 더 안정적이지 않나요?**
>   **A.** 반대로 게이트웨이·중간·말단 계층이 각각 `3회`씩 재시도하면 장애 순간 하위 DB에 `27배`의 트래픽 폭탄(Retry Storm)이 꽂혀 복구를 마비시키므로, 재시도는 직접 맞닿은 단일 계층에만 두고 Retry Budget과 `5xx`/타임아웃 필터링된 서킷 브레이커를 결합해야 합니다.
> * **Q. 멀티코어 Go 서버에서 Token Bucket 대신 GCRA를 쓰는 이유는 무엇인가요?**
>   **A.** Token Bucket은 남은 토큰과 마지막 갱신 시각 두 변수를 동시에 갱신해야 해 락이나 비트 패킹이 필요하지만, GCRA는 단일 `TAT`(`int64` 나노초) 값만으로 Token Bucket과 수학적 동치를 이루므로 `atomic.Int64` CAS 루프만으로 락 없이 선형화된 속도 제한이 가능합니다.
> * **Q. 서킷 브레이커를 도입했는데도 사용자가 잘못된 입력을 보낼 때마다 전체 장애로 번지는 이유는 무엇인가요?**
>   **A.** `400 Bad Request`나 `404 Not Found` 같은 정상 비즈니스 예외를 실패 카운트에 포함시켰기 때문이며, `IsFailure` 필터로 네트워크 타임아웃(`context.DeadlineExceeded`)과 `5xx` 서버 오류만 실패로 집계해야 자해 장애(False Positive)를 막을 수 있습니다.
> * **Q. Bulkhead로 동시성 풀을 격리할 때 생기는 트레이드오프와 서킷 브레이커와의 결합 순서는 어떻게 되나요?**
>   **A.** 추천 풀(`15`)의 유휴 슬롯을 결제(`50`)가 평시에 빌려 쓰지 못해 전체 자원 활용 효율은 다소 낮아지지만 장애 전염을 물리적으로 차단하며, 호출 시에는 이미 `OPEN`된 회로가 격벽 슬롯을 점유하지 않도록 `CircuitBreaker → Bulkhead → Timeout` 순으로 감싸야 합니다.

---

# Part 3. 결정론적 검증 공학(Deterministic Verification Engineering)

## 구획 4. 상태 머신 정형 불변식, 속성 기반 테스트(PBT + Shrinking), 변이 테스트·퍼징 (`6.2 → 7.8`)

<a id="formal-invariants-safety-vs-liveness"></a>
### `6.2` [Bridge 3] 예제 기반 테스트의 한계와 상태 머신 정형 불변식(Safety vs Liveness, LTL 직관, 참조 모델 동치성)

Part 2에서 설계한 `CircuitBreaker`나 `RetryBudget`, `Bulkhead`는 평상시보다 장애와 동시성 경합이 겹치는 극단적 인터리빙 상황에서만 버그가 드러납니다. 사람이 손으로 몇 개의 정상 경로(Happy Path)와 경계값(`n=0`, `n=1`)만 작성하는 **예제 기반 테스트(Example-Based Testing)**는 작성자가 이미 상상한 시나리오만 검증할 뿐, `CLOSED → OPEN → HALF_OPEN` 상태 전이와 시간 경과·부분 실패가 뒤섞이는 조합 폭발 공간을 다루지 못합니다.

복잡한 분산·동시성 상태 머신을 검증하려면 "이 입력에 이 출력이 나온다"는 개별 사례 대신, 시스템 전체 생애주기 동안 항상 성립해야 하는 **정형 불변식(Formal Invariant)**을 선형 시제 논리(LTL, Linear Temporal Logic) 직관으로 분리해 정의해야 합니다.

* **Safety ("나쁜 일은 절대 일어나지 않는다", `G ¬bad` / Always):** 어떤 상태 전이 경로에서도 단 한 번도 깨져서는 안 되는 불변식입니다. 예를 들어 "`HALF_OPEN` 상태에서 동시 탐색 수 `in_flight`는 절대 `max_probes`를 넘지 않는다", "`failed` 건수는 `total` 건수를 초과하지 않는다", "`OPEN` 상태의 휴식 시간 내에는 하위 호출을 실행하지 않는다"가 Safety에 해당합니다. Safety 위반은 **유한한 길이의 반례 실행 트레이스(Counterexample Trace)** 단 하나로 즉시 증명할 수 있습니다.
* **Liveness ("좋은 일은 결국 일어난다", `G (req -> F resp)` / Eventually):** 시스템이 교착 상태(Deadlock)나 영구 고착에 빠지지 않고 언젠가는 전진한다는 속성입니다. 예를 들어 "`OPEN` 상태에 빠진 서킷 브레이커라도 휴식 시간(`open_duration`)이 지나고 후속 탐색이 모두 성공하면 결국 `CLOSED`로 복구된다"가 Liveness입니다. 무한 실행을 요구하는 Liveness는 유한 테스트에서 직접 반증하기 어렵기 때문에, 실무에서는 최대 스텝 또는 시간 상한을 명시한 **유계 활성(Bounded Liveness)** 형태로 변환해 Safety처럼 검증합니다.
* **참조 모델 동치성(Reference Model / Differential Oracle):** `atomic` CAS나 절반 감쇠(Decay)처럼 최적화된 프로덕션 구현체와, 성능은 느리지만 로직이 단순명쾌한 순수 참조 모델(`VecDeque` 기반 사양 오라클)을 나란히 두고 동일한 연산 시퀀스를 적용합니다. 매 스텝마다 두 모델의 외부 관측 결과와 상태 불변식이 100% 일치하는지 대조하면 별도의 기대값 하드코딩 없이도 구현 결함을 정확히 포착합니다.

```rust
use std::collections::VecDeque;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BreakerState {
    Closed,
    Open,
    HalfOpen,
}

#[derive(Clone, Copy, Debug)]
pub enum Step {
    CallOk,
    CallErr,
    AdvanceMs(u64),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CallOutcome {
    ExecutedOk,
    ExecutedErr,
    RejectedOpen,
}

/// 검증 대상 상태 머신 (구현체 모델)
#[derive(Clone, Debug)]
pub struct BreakerUnderTest {
    pub state: BreakerState,
    pub total: u32,
    pub failed: u32,
    pub min_calls: u32,
    pub failure_pct: u32,
    pub open_duration_ms: u64,
    pub opened_at_ms: u64,
    pub now_ms: u64,
    pub half_open_in_flight: u32,
    pub max_probes: u32,
    pub half_open_success: u32,
}

impl BreakerUnderTest {
    pub fn new(min_calls: u32, failure_pct: u32, open_duration_ms: u64, max_probes: u32) -> Self {
        Self {
            state: BreakerState::Closed,
            total: 0,
            failed: 0,
            min_calls,
            failure_pct,
            open_duration_ms,
            opened_at_ms: 0,
            now_ms: 0,
            half_open_in_flight: 0,
            max_probes: max_probes.max(1),
            half_open_success: 0,
        }
    }

    pub fn apply(&mut self, step: Step) -> Option<CallOutcome> {
        match step {
            Step::AdvanceMs(dt) => {
                self.now_ms = self.now_ms.saturating_add(dt);
                None
            }
            Step::CallOk | Step::CallErr => {
                if self.state == BreakerState::Open {
                    if self.now_ms.saturating_sub(self.opened_at_ms) < self.open_duration_ms {
                        return Some(CallOutcome::RejectedOpen);
                    }
                    self.state = BreakerState::HalfOpen;
                    self.half_open_in_flight = 0;
                    self.half_open_success = 0;
                }

                if self.state == BreakerState::HalfOpen {
                    if self.half_open_in_flight >= self.max_probes {
                        return Some(CallOutcome::RejectedOpen);
                    }
                    self.half_open_in_flight += 1;
                    let ok = matches!(step, Step::CallOk);
                    self.half_open_in_flight -= 1;
                    if ok {
                        self.half_open_success += 1;
                        if self.half_open_success >= self.max_probes {
                            self.state = BreakerState::Closed;
                            self.total = 0;
                            self.failed = 0;
                        }
                        return Some(CallOutcome::ExecutedOk);
                    }
                    self.state = BreakerState::Open;
                    self.opened_at_ms = self.now_ms;
                    return Some(CallOutcome::ExecutedErr);
                }

                let is_err = matches!(step, Step::CallErr);
                self.total += 1;
                if is_err {
                    self.failed += 1;
                }
                if self.total >= self.min_calls && self.failed * 100 >= self.total * self.failure_pct
                {
                    self.state = BreakerState::Open;
                    self.opened_at_ms = self.now_ms;
                }
                Some(if is_err {
                    CallOutcome::ExecutedErr
                } else {
                    CallOutcome::ExecutedOk
                })
            }
        }
    }
}

/// 단순한 순수 참조 모델(Oracle): 최근 결과를 VecDeque에 직접 기록해 동치성을 비교합니다.
pub struct SpecOracle {
    window: VecDeque<bool>,
    min_calls: usize,
    failure_pct: usize,
    open_duration_ms: u64,
    max_probes: usize,
    state: BreakerState,
    opened_at_ms: u64,
    now_ms: u64,
    probes_ok: usize,
}

impl SpecOracle {
    pub fn new(min_calls: usize, failure_pct: usize, open_duration_ms: u64, max_probes: usize) -> Self {
        Self {
            window: VecDeque::new(),
            min_calls,
            failure_pct,
            open_duration_ms,
            max_probes: max_probes.max(1),
            state: BreakerState::Closed,
            opened_at_ms: 0,
            now_ms: 0,
            probes_ok: 0,
        }
    }

    pub fn apply(&mut self, step: Step) -> Option<CallOutcome> {
        match step {
            Step::AdvanceMs(dt) => {
                self.now_ms = self.now_ms.saturating_add(dt);
                None
            }
            Step::CallOk | Step::CallErr => {
                if self.state == BreakerState::Open {
                    if self.now_ms.saturating_sub(self.opened_at_ms) < self.open_duration_ms {
                        return Some(CallOutcome::RejectedOpen);
                    }
                    self.state = BreakerState::HalfOpen;
                    self.probes_ok = 0;
                }
                let ok = matches!(step, Step::CallOk);
                if self.state == BreakerState::HalfOpen {
                    if ok {
                        self.probes_ok += 1;
                        if self.probes_ok >= self.max_probes {
                            self.state = BreakerState::Closed;
                            self.window.clear();
                        }
                        return Some(CallOutcome::ExecutedOk);
                    }
                    self.state = BreakerState::Open;
                    self.opened_at_ms = self.now_ms;
                    return Some(CallOutcome::ExecutedErr);
                }
                self.window.push_back(ok);
                let total = self.window.len();
                let failed = self.window.iter().filter(|&&v| !v).count();
                if total >= self.min_calls && failed * 100 >= total * self.failure_pct {
                    self.state = BreakerState::Open;
                    self.opened_at_ms = self.now_ms;
                }
                Some(if ok {
                    CallOutcome::ExecutedOk
                } else {
                    CallOutcome::ExecutedErr
                })
            }
        }
    }
}

/// 매 스텝마다 Safety 불변식, 참조 모델 동치성, 유계 Liveness를 일괄 검증합니다.
pub fn verify_trace(trace: &[Step]) -> Result<(), String> {
    let mut dut = BreakerUnderTest::new(4, 50, 1_000, 2);
    let mut oracle = SpecOracle::new(4, 50, 1_000, 2);

    for (idx, &step) in trace.iter().enumerate() {
        let out_dut = dut.apply(step);
        let out_ref = oracle.apply(step);

        // Safety 1: Half-Open 탐색 동시 수는 max_probes를 넘지 않습니다.
        if dut.half_open_in_flight > dut.max_probes {
            return Err(format!("step {idx}: half_open_in_flight exceeded max_probes"));
        }
        // Safety 2: 실패 횟수는 총 호출 횟수를 넘을 수 없습니다.
        if dut.failed > dut.total {
            return Err(format!("step {idx}: failed > total"));
        }
        // Safety 3: 구현체와 참조 모델의 관측 결과는 항상 일치해야 합니다.
        if out_dut != out_ref {
            return Err(format!("step {idx}: oracle mismatch dut={out_dut:?} ref={out_ref:?}"));
        }
    }

    // Bounded Liveness: OPEN 상태라도 open_duration 경과 후 max_probes 연속 성공 시 CLOSED 복귀
    dut.apply(Step::AdvanceMs(dut.open_duration_ms));
    for _ in 0..dut.max_probes {
        dut.apply(Step::CallOk);
    }
    if dut.state != BreakerState::Closed {
        return Err(format!("bounded liveness violated: state={:?}", dut.state));
    }
    Ok(())
}
```

---

<a id="property-based-testing-and-shrinking"></a>
### `7.0` 속성 기반 테스트(Property-Based Testing) 생성기와 최소 반례 자동 축소(Shrinking 트리 탐색) 엔진 구현

정형 불변식과 참조 모델이 준비되었다면, 그 위에 수백~수천 개의 무작위 연산 시퀀스를 자동으로 쏟아붓는 **속성 기반 테스트(PBT, Property-Based Testing)** 엔진을 결합할 수 있습니다. PBT의 핵심 구성 요소는 두 가지입니다.

* **결정론적 시드 기반 생성기(Seeded PRNG Generator):** `SplitMix64` 같은 결정론적 의사난수 생성기에 고정 `seed`를 주입해 입력 시퀀스를 생성합니다. CI 파이프라인에서 테스트가 실패하더라도 로그에 찍힌 `seed` 숫자 하나만 로컬에 넣으면 동일한 실패 시퀀스를 `100%` 결정론적으로 재현할 수 있습니다.
* **최소 반례 자동 축소(Shrinking Tree Search):** 무작위 생성기가 길이 `50`짜리 명령열에서 버그를 잡았을 때, 그 안에는 버그와 무관한 잡음 명령 `47개`가 섞여 있을 수 있습니다. Shrinker는 실패한 입력을 루트 노드로 삼아 **이진 청크 제거(Delta Debugging — 절반 삭제, 1/4 삭제, 단일 원소 삭제)**와 **개별 값 축소(`x → 0`, `x / 2` 이진 탐색)**로 후보 자식 트리를 전개합니다. 후보 중 여전히 동일한 속성을 깨뜨리는(Fail을 유지하는) 더 작은 입력을 발견하면 그 노드로 그리디하게 하강하며, 더 이상 축소할 수 없는 최소 반례(Minimal Counterexample — 예: 길이 `50` → `[Reserve(11)]` 길이 `1`)를 보고합니다.

```rust
#[derive(Clone, Copy)]
pub struct SplitMix64(u64);

impl SplitMix64 {
    pub fn new(seed: u64) -> Self {
        Self(seed)
    }

    pub fn next_u64(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }

    pub fn gen_range(&mut self, upper: u64) -> u64 {
        if upper == 0 {
            return 0;
        }
        self.next_u64() % upper
    }
}

/// 실패 입력의 더 작은 후보들을 생성하는 Shrinking 인터페이스
pub trait Shrink: Clone {
    fn shrink(&self) -> Vec<Self>;
}

impl Shrink for u64 {
    fn shrink(&self) -> Vec<Self> {
        if *self == 0 {
            return Vec::new();
        }
        let mut out = vec![0];
        let mut half = *self / 2;
        while half > 0 {
            out.push(*self - half);
            half /= 2;
        }
        out.sort_unstable();
        out.dedup();
        out.retain(|&v| v < *self);
        out
    }
}

impl<T: Shrink> Shrink for Vec<T> {
    fn shrink(&self) -> Vec<Self> {
        let mut candidates = Vec::new();
        if self.is_empty() {
            return candidates;
        }
        // 1단계: 이진 청크 제거(Delta Debugging)로 무관한 명령 블록을 빠르게 도려냅니다.
        let mut chunk = (self.len() / 2).max(1);
        while chunk >= 1 {
            let mut offset = 0;
            while offset < self.len() {
                let end = (offset + chunk).min(self.len());
                let mut next = Vec::with_capacity(self.len() - (end - offset));
                next.extend_from_slice(&self[..offset]);
                next.extend_from_slice(&self[end..]);
                candidates.push(next);
                offset += chunk;
            }
            if chunk == 1 {
                break;
            }
            chunk /= 2;
        }
        // 2단계: 남은 각 원소 내부의 숫자 크기를 0에 가깝게 축소합니다.
        for i in 0..self.len() {
            for shrunk_elem in self[i].shrink() {
                let mut next = self.clone();
                next[i] = shrunk_elem;
                candidates.push(next);
            }
        }
        candidates
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum QuotaOp {
    Reserve(u64),
    Release(u64),
}

impl Shrink for QuotaOp {
    fn shrink(&self) -> Vec<Self> {
        match *self {
            QuotaOp::Reserve(n) => n.shrink().into_iter().map(QuotaOp::Reserve).collect(),
            QuotaOp::Release(n) => n.shrink().into_iter().map(QuotaOp::Release).collect(),
        }
    }
}

#[derive(Debug)]
pub struct PbtFailure<T> {
    pub seed: u64,
    pub initial: T,
    pub minimal: T,
    pub shrink_steps: usize,
    pub reason: String,
}

/// 표준 라이브러리만으로 동작하는 결정론적 PBT + Shrinking 탐색기
pub fn check_property<T, G, P>(
    seed: u64,
    iterations: usize,
    mut generator: G,
    mut property: P,
) -> Result<(), PbtFailure<T>>
where
    T: Shrink,
    G: FnMut(&mut SplitMix64) -> T,
    P: FnMut(&T) -> Result<(), String>,
{
    let mut rng = SplitMix64::new(seed);
    for _ in 0..iterations {
        let initial = generator(&mut rng);
        if let Err(reason) = property(&initial) {
            let mut current = initial.clone();
            let mut current_reason = reason;
            let mut shrink_steps = 0;

            loop {
                let mut improved = false;
                for candidate in current.shrink() {
                    if let Err(next_reason) = property(&candidate) {
                        current = candidate;
                        current_reason = next_reason;
                        shrink_steps += 1;
                        improved = true;
                        break;
                    }
                }
                if !improved {
                    break;
                }
            }

            return Err(PbtFailure {
                seed,
                initial,
                minimal: current,
                shrink_steps,
                reason: current_reason,
            });
        }
    }
    Ok(())
}
```

---

<a id="mutation-testing-and-structure-fuzzing"></a>
### `7.8` 테스트 감사 공학: 변이 테스트(Mutation Testing으로 AI/개발자의 약화된 Assertion 감사) 및 구조 인지 Fuzzing

라인 커버리지(Line Coverage) `100%`는 테스트 품질의 충분조건이 아닙니다. 코드의 모든 줄을 한 번씩 실행했더라도, 정작 결과를 검증하는 단언문(Assertion)이 `assert!(res.is_ok())`처럼 헐겁게 작성되어 있다면 실제 논리 결함을 단 하나도 막지 못합니다. 특히 AI 코딩 도구나 급한 핫픽스 과정에서 테스트를 통과시키기 위해 Assertion을 약화시킨 경우, 기존 테스트 스위트는 초록불을 유지한 채 조용히 무력화됩니다.

**1. 변이 테스트(Mutation Testing) 기반 테스트 감사**

변이 테스트는 "테스트를 테스트하는(Testing the Tests)" 메타 검증 기법입니다. 프로덕션 코드의 연산자와 분기 조건에 의도적인 미세 결함(Mutant)을 주입한 뒤 기존 테스트 스위트를 다시 실행합니다.

* **`>=` → `>` (`GeToGt`):** 경계값 1건 초과 허용 결함
* **`&&` → `\|\|` (`AndToOr`):** 비활성 테넌트 차단 누락 결함
* **연산 치환 (`SubClampZero`, 상수 `0` 반환):** 잔여 한도 계산 오류 결함

테스트 스위트가 결함을 감지하고 실패하면 **Mutant Killed(사살)**, 결함이 들어갔는데도 테스트가 그대로 통과해 버리면 **Mutant Survived(생존)**로 판정합니다. `Mutation Score = Killed / (Total - Equivalent Mutants)`를 측정하면, 약화된 Assertion으로 부풀려진 가짜 커버리지를 즉시 적발할 수 있습니다.

**2. 구조 인지 퍼징(Structure-Aware Fuzzing)**

Coverage-guided Fuzzing(LibFuzzer, `cargo-fuzz`)은 런타임 분기 커버리지 피드백을 수집해 새로운 코드 경로를 여는 바이트 변이를 진화시킵니다. 그러나 프로토콜 파서나 RPC 프레임 디코더에 완전히 무작위한 바이트열(`&[u8]`)만 던지면, 첫 2바이트의 버전 검증이나 길이 접두사(`length-prefix`) 체크에서 `99%`가 즉시 거부되어 깊은 상태 머신까지 도달하지 못합니다.

**구조 인지 퍼징**은 퍼저가 생성한 무작위 바이트 스트림을 **비구조적 커서(`ByteCursor`)**를 통해 유효한 프레임 구조(`version`, `kind`, `seq`, `payload`)로 소비·조립한 뒤 인코딩→디코딩 라운드트립 불변식과 비정형 디코더의 패닉/정수 오버플로(`checked_add`) 부재를 동시에 타격합니다. 이를 통해 구문 오류를 뚫고 애플리케이션 핵심 파싱 경계와 상태 전이 결함을 깊이 있게 탐색합니다.

```rust
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum FrameKind {
    Heartbeat = 1,
    Command = 2,
    Ack = 3,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ProtocolFrame {
    pub version: u8,
    pub kind: FrameKind,
    pub seq: u32,
    pub payload: Vec<u8>,
}

/// 퍼저가 공급한 raw 바이트열(&[u8])을 구조화된 도메인 입력으로 소비하는 커서
pub struct ByteCursor<'a> {
    bytes: &'a [u8],
    pos: usize,
}

impl<'a> ByteCursor<'a> {
    pub fn new(bytes: &'a [u8]) -> Self {
        Self { bytes, pos: 0 }
    }

    pub fn next_u8(&mut self) -> Option<u8> {
        let b = *self.bytes.get(self.pos)?;
        self.pos += 1;
        Some(b)
    }

    pub fn next_u32_be(&mut self) -> Option<u32> {
        let end = self.pos.checked_add(4)?;
        let slice = self.bytes.get(self.pos..end)?;
        self.pos = end;
        Some(u32::from_be_bytes([slice[0], slice[1], slice[2], slice[3]]))
    }

    pub fn next_bytes(&mut self, max_len: usize) -> Option<&'a [u8]> {
        let raw_len = self.next_u8()? as usize;
        let len = raw_len.min(max_len);
        let end = self.pos.checked_add(len)?;
        let slice = self.bytes.get(self.pos..end)?;
        self.pos = end;
        Some(slice)
    }
}

impl ProtocolFrame {
    pub fn from_fuzz_bytes(data: &[u8]) -> Option<Self> {
        let mut cursor = ByteCursor::new(data);
        let version = (cursor.next_u8()? % 3) + 1;
        let kind = match cursor.next_u8()? % 3 {
            0 => FrameKind::Heartbeat,
            1 => FrameKind::Command,
            _ => FrameKind::Ack,
        };
        let seq = cursor.next_u32_be()?;
        let payload = cursor.next_bytes(64)?.to_vec();
        Some(Self {
            version,
            kind,
            seq,
            payload,
        })
    }

    pub fn encode(&self) -> Result<Vec<u8>, &'static str> {
        let len_u16 = u16::try_from(self.payload.len()).map_err(|_| "payload too large")?;
        let cap = 8usize
            .checked_add(self.payload.len())
            .ok_or("frame size overflow")?;
        let mut out = Vec::with_capacity(cap);
        out.push(self.version);
        out.push(self.kind as u8);
        out.extend_from_slice(&self.seq.to_be_bytes());
        out.extend_from_slice(&len_u16.to_be_bytes());
        out.extend_from_slice(&self.payload);
        Ok(out)
    }

    pub fn decode(raw: &[u8]) -> Result<Self, &'static str> {
        if raw.len() < 8 {
            return Err("truncated header");
        }
        let version = raw[0];
        if !(1..=3).contains(&version) {
            return Err("unsupported version");
        }
        let kind = match raw[1] {
            1 => FrameKind::Heartbeat,
            2 => FrameKind::Command,
            3 => FrameKind::Ack,
            _ => return Err("unknown kind"),
        };
        let seq = u32::from_be_bytes([raw[2], raw[3], raw[4], raw[5]]);
        let declared_len = u16::from_be_bytes([raw[6], raw[7]]) as usize;
        let expected_total = 8usize.checked_add(declared_len).ok_or("length overflow")?;
        if raw.len() != expected_total {
            return Err("payload length mismatch");
        }
        Ok(Self {
            version,
            kind,
            seq,
            payload: raw[8..].to_vec(),
        })
    }
}

/// 구조 인지 퍼즈 타깃: 유효 구조의 라운드트립 동치성과 비정형 바이트의 무패닉을 동시 검증합니다.
pub fn fuzz_target_protocol(data: &[u8]) {
    if let Some(frame) = ProtocolFrame::from_fuzz_bytes(data) {
        if let Ok(encoded) = frame.encode() {
            let decoded = ProtocolFrame::decode(&encoded).expect("valid encoded frame must decode");
            assert_eq!(frame, decoded);
        }
    }
    let _ = ProtocolFrame::decode(data);
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MutantKind {
    Original,
    GeToGt,       // >= 를 > 로 변이 (경계값 1건 초과 허용)
    AndToOr,      // 활성 테넌트 && 한도 미만 조건 결함
    SubClampZero, // 잔여 한도 계산 대신 0 반환
}

pub fn evaluate_rate_admission(used: u32, limit: u32, is_active: bool, mutant: MutantKind) -> Option<u32> {
    match mutant {
        MutantKind::Original => {
            if !is_active || used >= limit {
                return None;
            }
            Some(limit - used - 1)
        }
        MutantKind::GeToGt => {
            if !is_active || used > limit {
                return None;
            }
            Some(limit.saturating_sub(used).saturating_sub(1))
        }
        MutantKind::AndToOr => {
            if !is_active && used >= limit {
                return None;
            }
            Some(limit.saturating_sub(used).saturating_sub(1))
        }
        MutantKind::SubClampZero => {
            if !is_active || used >= limit {
                return None;
            }
            Some(0)
        }
    }
}

#[derive(Debug, PartialEq, Eq)]
pub struct MutationReport {
    pub total_mutants: usize,
    pub killed: usize,
    pub survived: usize,
}

/// 변이 주입 함수를 받아 테스트 스위트(약한 Assertion vs 강한 Assertion)의 결함 사살률을 감사합니다.
pub fn audit_test_suite<F>(mut suite: F) -> MutationReport
where
    F: FnMut(MutantKind) -> bool, // true: 테스트 통과(생존), false: 테스트 실패(사살)
{
    let mutants = [
        MutantKind::GeToGt,
        MutantKind::AndToOr,
        MutantKind::SubClampZero,
    ];
    let mut killed = 0;
    for m in mutants {
        if !suite(m) {
            killed += 1;
        }
    }
    MutationReport {
        total_mutants: mutants.len(),
        killed,
        survived: mutants.len() - killed,
    }
}
```

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 검증 공백 · 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **정형 불변식 · 참조 모델** | Safety(`G ¬bad`)와 Bounded Liveness 분리 정의, 순수 `SpecOracle`과 연산별 출력 1:1 대조 | 예제 기반 Happy Path 테스트만 통과하고 `HALF_OPEN` 동시 탐색 초과나 상태 역전 엣지 케이스 누락 | 매 전이 스텝마다 불변식 단언 + 단순 참조 모델 동치성 검사 |
| **PBT & Shrinking** | 결정론적 `seed` PRNG로 명령열 생성 후, 실패 시 이진 청크 제거·값 축소로 최소 반례 하강 탐색 | 길이 `50+` 무작위 반례에 잡음이 섞여 원인 파악 지연, 비결정적 랜덤 테스트로 재현 불가 | 실패 `seed` 로깅으로 100% 재현 확보, `Shrink` 트리로 최소 반례 자동 축소 |
| **변이 테스트(Mutation)** | 코드에 미세 결함(`>=`→`>`, `&&`→`\|\|`)을 주입해 테스트 스위트의 Mutant 사살률(`Mutation Score`) 측정 | 라인 커버리지 `100%`이나 `is_ok()` 같은 약화된 Assertion 때문에 실제 로직 결함을 전혀 못 잡음 | 경계값·오류 분기·정확한 반환값을 검증해 Mutant 생존율 최소화 |
| **구조 인지 Fuzzing** | `ByteCursor`로 raw `&[u8]`를 유효 프레임 구조로 소비해 깊은 상태 타격 + 라운드트립·오버플로 검증 | 단순 랜덤 바이트 퍼징은 헤더·체크섬 체크에서 `99%` 조기 탈락해 핵심 파서 버그 미도달 | 구조체 변환 커서 + `checked_add` 경계 방어 + `encode`/`decode` 라운드트립 단언 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 예제 기반 단위 테스트 커버리지가 100%인데 왜 정형 불변식과 참조 모델 동치성이 필요한가요?**
>   **A.** 단위 테스트는 개발자가 미리 떠올린 소수의 입력만 확인하므로 동시성·상태 머신의 조합 폭발 구간을 놓치기 쉬우며, Safety 불변식과 단순 참조 모델(`SpecOracle`)을 결합해야 임의의 상태 전이 순서에서도 동작 일관성을 검증할 수 있습니다.
> * **Q. PBT에서 Shrinking(반례 축소)이 없으면 실무 디버깅에 어떤 문제가 생기나요?**
>   **A.** 무작위 탐색이 수십~수백 단계짜리 명령열에서 버그를 발견했을 때 버그와 무관한 연산이 대부분이라 원인 추적이 어렵지만, Delta Debugging 기반 Shrinking 트리로 반례를 `1~3개` 연산 수준까지 자동 축소하면 핵심 결함 조건을 즉시 드러낼 수 있습니다.
> * **Q. 코드 커버리지 100%인 테스트 스위트가 버그를 놓치는 이유를 변이 테스트로 어떻게 적발하나요?**
>   **A.** 커버리지는 코드 실행 여부만 측정하므로 `is_ok()`처럼 약화된 Assertion을 걸러내지 못하며, 연산자 변이(`>=`를 `>`로 바꿈)를 주입했을 때 테스트가 실패하지 않고 통과(Mutant Survived)하는 지점을 찾아 Assertion 보강 대상을 정확히 짚어낼 수 있습니다.
> * **Q. 프로토콜 파서에 무작위 바이트를 넣는 일반 퍼징 대신 구조 인지 퍼징을 쓰는 이유는 무엇인가요?**
>   **A.** 일반 무작위 바이트는 버전·헤더·길이 검증 입구에서 대부분 거부되어 깊은 분기에 도달하지 못하므로, `ByteCursor`로 raw 바이트를 유효한 구조체 입력으로 디코딩해 공급해야 깊은 상태 머신과 정수 오버플로·라운드트립 결함까지 탐색할 수 있습니다.

---

## 구획 5. 단일 스레드 결정론적 시뮬레이션 테스팅(DST) 재현 엔진 (`8.4 → 9.2`)

---

<a id="deterministic-simulation-testing-principles"></a>
### `8.4` [Bridge 4] 비결정성 3요소(벽시계 · 스케줄러 · 소켓) 박리와 FoundationDB/TigerBeetle식 DST 설계 원리

앞선 구획 4까지에서 단위 수준 불변식 검증(Property-Based Testing)과 테스트 스위트 자체의 결함 탐지력 검증(Mutation Testing)을 구축했습니다. 그러나 분산 합의나 복제 스토리지 시스템에서 실제로 대형 장애를 일으키는 버그는 단일 함수 내부가 아니라 **여러 노드가 네트워크 지터·패킷 손실·타이머 만료·리더 전환을 동시에 겪는 교차 시점(Interleaving)**에서 발생합니다. 이런 분산 버그를 기존 방식처럼 실제 Docker 컨테이너 5대를 띄워 무작위 카오스 테스트(Chaos Test)로 재현하려 들면 두 가지 벽에 부딪힙니다.

1. **재현 불가능성(Heisenbug):** 어제 밤 10만 번 중 1번 터진 Split-Brain 버그를 오늘 같은 테스트로 다시 실행해도 OS 스레드 스케줄링 타이밍과 NIC 패킷 지연이 달라져 버그가 재현되지 않습니다.
2. **실제 벽시계(Wall-Clock) 병목:** Raft의 선거 타임아웃(`300ms`)과 네트워크 분할 회복(`30s`)을 실제 시간(`std::time::Instant`, `sleep`)으로 기다리면 시나리오 하나에 수십 초가 걸려, 하루 동안 탐색할 수 있는 장애 조합의 수가 극도로 제한됩니다.

**비결정성 3요소(Three Sources of Non-Determinism)의 물리적 박리**

**결정론적 시뮬레이션 테스팅(DST, Deterministic Simulation Testing)**은 FoundationDB와 TigerBeetle이 프로덕션급 분산 스토리지 엔진의 정합성을 검증하기 위해 정립한 아키텍처입니다. 핵심 원리는 간단합니다. 프로세스 내부에서 **비결정성을 만들어내는 3가지 원천**을 애플리케이션 코어 로직으로부터 완전히 잘라내어 추상 트레이트(또는 시뮬레이션 어댑터) 뒤로 밀어 넣고, 전체 클러스터를 **단일 OS 스레드 위의 결정론적 상태 머신**으로 실행하는 것입니다.

| 비결정성 원천 | 일반 프로덕션 환경의 동작 | DST 시뮬레이션 환경의 대체 및 박리 기법 |
| :--- | :--- | :--- |
| **1. 벽시계와 타이머 (`Clock`)** | OS 커널이 제공하는 `CLOCK_REALTIME` · `Instant::now()` · 비동기 `sleep`이 매 실행마다 미세하게 달라짐 | **가상 시계(`VirtualClock`)**로 대체. 우선순위 큐의 다음 이벤트 시각으로 시간을 즉시 점프(`O(1)` 가속)하므로 `10분` 분량의 장애 시나리오를 수 밀리초 만에 실행 |
| **2. 스레드·태스크 스케줄러 (`Scheduler`)** | 멀티코어 OS 스케줄러와 비동기 런타임(`tokio` 등)의 작업 선점(Preemption) 순서가 매번 달라짐 | 클러스터 내 모든 노드와 타이머를 **단일 스레드 이벤트 루프**로 직렬화하고, 이벤트 큐의 동일 시각 충돌은 단조 증가 `seq` 타이브레이커로 고정 |
| **3. 네트워크·디스크 I/O와 난수 (`I/O & RNG`)** | 커널 소켓 버퍼 지연, 패킷 드롭/재정렬, OS 엔트로피(`/dev/urandom`), 심지어 언어 런타임의 해시 시드(`RandomState`)까지 매번 바뀜 | 모든 패킷 송수신을 **인메모리 시뮬레이션 버스**로 라우팅하고, 모든 지연·드롭·지터·해시 순서를 단 하나의 **`u64` 시드 PRNG**와 `BTreeMap`으로 통제 |

```text
  [실제 분산 클러스터: 비결정적 실행]
    Node A (OS Thread 1, Clock A) ──▶ Kernel TCP Socket ──▶ Node B (OS Thread 2, Clock B)
    * 재현 불가 (OS 스케줄링 + 실제 시간 + 패킷 지터가 매번 달라짐)

  [DST 단일 스레드 엔진: 단일 u64 시드 100% 비트 재현]
    ┌───────────────────────────────────────────────────────────────────────┐
    │ Single-Thread Event Loop (BinaryHeap<Reverse<ScheduledEvent>>)        │
    │   VirtualClock(now_ms) ◀─── XorShift64*(seed) ───▶ Fault Injector     │
    │         │                                             (Drop/Partition │
    │         ▼                                              /Dup/Reorder)  │
    │   [SimNode 0] ◀─── In-Memory Event Bus ───▶ [SimNode 1..N-1]          │
    │         └───────── 매 스텝 Safety Invariant 검사 ──────────┘          │
    └───────────────────────────────────────────────────────────────────────┘
```

**FoundationDB와 TigerBeetle식 DST가 실무에서 강한 이유**

* **시간 압축(Time Compression):** 노드들이 `500ms` 동안 하트비트가 없어 타임아웃을 기다려야 할 때 실제 CPU는 잠들지 않습니다. 이벤트 큐가 비어 있는 구간은 `virtual_now_ms`를 다음 이벤트의 `deliver_at_ms`로 곧바로 덮어써 버리므로, 수 시간 분량의 네트워크 분할·재결합·디스크 지연 시나리오를 단일 코어에서 수 초 안에 수천 회 반복할 수 있습니다.
* **단일 `u64` 시드 보고서:** 야간 CI 파이프라인에서 100,000개의 시드를 병렬로 돌리다 `seed = 0xDEAD_BEEF_CAFE_0042`에서 Safety 불변식 위반이 발견되면, 개발자는 로컬 노트북에서 **정확히 그 `u64` 숫자 하나**만 넘겨 동일한 패킷 드롭·재정렬·분할 타이밍을 100% 똑같이 다시 재생하고 디버거를 걸 수 있습니다.
* **언어 런타임 내부 비결정성까지 차단:** Rust의 표준 `std::collections::HashMap`은 Hash Flooding DoS를 방어하기 위해 프로세스를 띄울 때마다 OS 엔트로피로 `RandomState` 해시 시드를 새로 뽑습니다. 따라서 노드 상태나 라우팅 테이블에 `HashMap`을 쓰고 그 이터레이터 순서에 의존하는 코드가 한 줄이라도 섞이면, 같은 `u64` 시드를 주어도 실행마다 메시지 전송 순서가 달라져 결정론이 깨집니다. DST 코어에서는 반드시 **`BTreeMap`/`BTreeSet`**처럼 순회 순서가 키의 전순서(Total Order)로 고정된 자료구조를 사용하거나, 명시적으로 결정론적 `BuildHasher`를 주입해야 합니다.

**트레이드오프:** DST를 적용하려면 비즈니스·합의 코어가 `std::time::Instant::now()`, `std::net::TcpStream`, `std::thread::spawn`, OS 난수를 직접 호출하지 못하도록 설계 초기부터 I/O 경계를 추상화해야 합니다. 이미 수만 줄의 레거시 코드에 `tokio::spawn`과 `SystemTime::now()`가 깊이 박혀 있다면 사후에 DST를 얹는 비용이 매우 큽니다(이 경우에는 9.6절의 Shadow Traffic 검증이 현실적인 대안이 됩니다).

**실무 선택 기준 및 함정**
* **선택 기준:** 분산 합의(Raft/Paxos), 분산 락 매니저, 스토리지 엔진 WAL 복구, 결제 원장 상태 머신처럼 **"10만 번 중 1번 발생하는 순서 꼬임이 데이터 유실·이중 지불로 직결되는 코어 엔진"**에는 초기 설계 단계부터 단일 스레드 DST 하네스를 결합하는 편이 장기 검증 비용을 크게 줄여 줍니다.
* **면접·실무 함정 (이벤트 큐 타이브레이킹 누락):** `BinaryHeap`에서 `deliver_at_ms`만 비교하고 `seq` 타이브레이커를 두지 않으면, 같은 가상 시각에 예약된 두 이벤트의 꺼내는 순서가 힙 내부 배열 배치에 따라 흔들리거나 리팩터링만으로 바뀌어 시드 재현성이 깨질 수 있습니다. 반드시 `(deliver_at_ms, monotonic_seq)` 복합 키로 전순서를 강제해야 합니다.

---

<a id="single-threaded-dst-engine-implementation"></a>
### `9.2` 단일 스레드 결정론적 시뮬레이션 테스팅(DST) 엔진 구현: 가상 시계 · 시드 PRNG · 네트워크 분할/드롭/재정렬 주입 및 `u64` 시드 재현

이제 `8.4절`에서 정리한 원칙을 외부 크레이트 없이 **Rust 표준 라이브러리(`std`)**만으로 자급자족 가능한 단일 스레드 DST 엔진으로 구현합니다. 이 구현체는 다음 5가지 핵심 컴포넌트를 하나로 통합합니다.

1. **`XorShift64Star` 결정론적 PRNG:** `u64` 시드 하나로 선거 지터, 패킷 드롭, 패킷 중복, 네트워크 지연 편차를 모두 파생합니다(상태 `0` 고착을 막는 비영 보정 포함).
2. **`BinaryHeap<Reverse<ScheduledEvent>>` 가상 시계 큐:** `(deliver_at_ms, seq)` 복합 전순서로 최소 힙을 유지하여, 동일 밀리초에 예약된 이벤트도 100% 고정된 순서로 꺼내며 유휴 시간을 `O(1)`로 건너뜁니다.
3. **결함 주입기 (`FaultConfig` & `SetPartition`):** 확률적 패킷 드롭(`drop_pct`), 중복 전달(`duplicate_pct`), 패킷별 가변 지연에 의한 **자연스러운 패킷 재정렬(`reorder_jitter_ms`)**, 그리고 대칭 네트워크 분할 행렬(`partitioned[a][b]`)을 시뮬레이션 도중 동적으로 켜고 끕니다.
4. **Raft 유사 복제 KV 상태 머신 (`SimNode`):** `RequestVote` 리더 선출, `AppendEntries` 로그 복제·불일치 절단(Log Truncation), 과반수 정족수(`cluster_size / 2 + 1`) 커밋 전진, 그리고 `BTreeMap` 기반 상태 머신 적용을 수행합니다.
5. **스텝별 불변식 검증기 (`verify_safety`)와 상태 다이제스트:** 이벤트 1건을 처리할 때마다 즉시 **Election Safety(Term당 리더 최대 1명)**, **Log Matching Safety**, **State Machine Safety(커밋 접두사 일치)**를 검증하고, 종료 시 클러스터 전체 상태의 FNV-1a 64비트 다이제스트를 산출해 동일 시드 재실행 시 비트 단위 일치를 검증합니다.

```rust
use std::cmp::Ordering;
use std::cmp::Reverse;
use std::collections::{BTreeMap, BinaryHeap};

/// 결정론적 의사난수 생성기 (XorShift64*)
#[derive(Debug, Clone)]
pub struct XorShift64Star {
    state: u64,
}

impl XorShift64Star {
    pub fn new(seed: u64) -> Self {
        // XorShift 상태가 0이면 영구히 0만 생성되므로 비영(non-zero) 상수로 보정
        let state = if seed == 0 { 0x9E37_79B9_7F4A_7C15 } else { seed };
        Self { state }
    }

    pub fn next_u64(&mut self) -> u64 {
        let mut x = self.state;
        x ^= x >> 12;
        x ^= x << 25;
        x ^= x >> 27;
        self.state = x;
        x.wrapping_mul(0x2545_F491_4F6C_DD1D)
    }

    pub fn next_range(&mut self, upper_exclusive: u64) -> u64 {
        if upper_exclusive == 0 {
            return 0;
        }
        self.next_u64() % upper_exclusive
    }

    pub fn chance(&mut self, pct: u64) -> bool {
        if pct == 0 {
            return false;
        }
        if pct >= 100 {
            return true;
        }
        self.next_range(100) < pct
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LogEntry {
    pub term: u64,
    pub index: u64,
    pub key: String,
    pub value: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum NodeMsg {
    RequestVote {
        term: u64,
        candidate_id: usize,
        last_log_index: u64,
        last_log_term: u64,
    },
    RequestVoteResp {
        term: u64,
        from: usize,
        vote_granted: bool,
    },
    AppendEntries {
        term: u64,
        leader_id: usize,
        prev_log_index: u64,
        prev_log_term: u64,
        entries: Vec<LogEntry>,
        leader_commit: u64,
    },
    AppendEntriesResp {
        term: u64,
        from: usize,
        match_index: u64,
        success: bool,
    },
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum EventKind {
    NetMessage {
        from: usize,
        to: usize,
        msg: NodeMsg,
    },
    ElectionTimer {
        node: usize,
    },
    HeartbeatTimer {
        node: usize,
    },
    ClientWrite {
        key: String,
        value: String,
    },
    SetPartition {
        a: usize,
        b: usize,
        isolated: bool,
    },
}

#[derive(Debug, Clone, Eq, PartialEq)]
pub struct ScheduledEvent {
    pub deliver_at_ms: u64,
    /// 동일 시각 이벤트 간 Heap 순서 비결정성을 차단하는 단조 시퀀스 타이브레이커
    pub seq: u64,
    pub kind: EventKind,
}

impl Ord for ScheduledEvent {
    fn cmp(&self, other: &Self) -> Ordering {
        self.deliver_at_ms
            .cmp(&other.deliver_at_ms)
            .then_with(|| self.seq.cmp(&other.seq))
    }
}

impl PartialOrd for ScheduledEvent {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Role {
    Follower,
    Candidate,
    Leader,
}

#[derive(Debug, Clone)]
pub struct SimNode {
    pub id: usize,
    pub role: Role,
    pub current_term: u64,
    pub voted_for: Option<usize>,
    pub votes_received: Vec<bool>,
    pub log: Vec<LogEntry>,
    pub commit_index: u64,
    /// Rust HashMap의 프로세스별 RandomState 해시 시드 비결정성을 피하기 위해 BTreeMap 고정
    pub kv: BTreeMap<String, String>,
    pub next_index: Vec<u64>,
    pub match_index: Vec<u64>,
}

impl SimNode {
    pub fn new(id: usize, cluster_size: usize) -> Self {
        Self {
            id,
            role: Role::Follower,
            current_term: 0,
            voted_for: None,
            votes_received: vec![false; cluster_size],
            // 인덱스 1 기반 직관성과 경계 조건 단순화를 위해 0번 더미 엔트리 배치
            log: vec![LogEntry {
                term: 0,
                index: 0,
                key: String::new(),
                value: String::new(),
            }],
            commit_index: 0,
            kv: BTreeMap::new(),
            next_index: vec![1; cluster_size],
            match_index: vec![0; cluster_size],
        }
    }

    fn last_log_index(&self) -> u64 {
        self.log.last().map(|e| e.index).unwrap_or(0)
    }

    fn last_log_term(&self) -> u64 {
        self.log.last().map(|e| e.term).unwrap_or(0)
    }

    fn apply_committed(&mut self) {
        let target = (self.commit_index as usize).min(self.log.len().saturating_sub(1));
        self.kv.clear();
        for entry in self.log.iter().skip(1).take(target) {
            self.kv.insert(entry.key.clone(), entry.value.clone());
        }
    }
}

#[derive(Debug, Clone)]
pub struct FaultConfig {
    pub drop_pct: u64,
    pub duplicate_pct: u64,
    pub base_latency_ms: u64,
    pub reorder_jitter_ms: u64,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SimReport {
    pub seed: u64,
    pub final_virtual_ms: u64,
    pub events_processed: u64,
    pub messages_dropped: u64,
    pub messages_duplicated: u64,
    pub max_committed_index: u64,
    pub state_digest: u64,
}

pub struct DstSimulator {
    pub seed: u64,
    pub virtual_now_ms: u64,
    next_seq: u64,
    prng: XorShift64Star,
    queue: BinaryHeap<Reverse<ScheduledEvent>>,
    pub nodes: Vec<SimNode>,
    partitioned: Vec<Vec<bool>>,
    faults: FaultConfig,
    events_processed: u64,
    messages_dropped: u64,
    messages_duplicated: u64,
}

impl DstSimulator {
    pub fn new(seed: u64, cluster_size: usize, faults: FaultConfig) -> Self {
        let mut sim = Self {
            seed,
            virtual_now_ms: 0,
            next_seq: 0,
            prng: XorShift64Star::new(seed),
            queue: BinaryHeap::new(),
            nodes: (0..cluster_size)
                .map(|id| SimNode::new(id, cluster_size))
                .collect(),
            partitioned: vec![vec![false; cluster_size]; cluster_size],
            faults,
            events_processed: 0,
            messages_dropped: 0,
            messages_duplicated: 0,
        };

        // 초기 선거 타임아웃을 시드 PRNG로 지터링해 Split Vote 교착 방지
        for id in 0..cluster_size {
            let jitter = 80 + sim.prng.next_range(120);
            sim.schedule(jitter, EventKind::ElectionTimer { node: id });
        }
        sim
    }

    pub fn schedule(&mut self, delay_ms: u64, kind: EventKind) {
        let seq = self.next_seq;
        self.next_seq += 1;
        self.queue.push(Reverse(ScheduledEvent {
            deliver_at_ms: self.virtual_now_ms + delay_ms,
            seq,
            kind,
        }));
    }

    fn send_net(&mut self, from: usize, to: usize, msg: NodeMsg) {
        if from == to || self.partitioned[from][to] {
            self.messages_dropped += 1;
            return;
        }
        if self.prng.chance(self.faults.drop_pct) {
            self.messages_dropped += 1;
            return;
        }
        // 패킷마다 다른 지터 지연을 부여해 네트워크 재정렬(Reorder) 유도
        let delay = self.faults.base_latency_ms
            + self.prng.next_range(self.faults.reorder_jitter_ms + 1);
        self.schedule(
            delay,
            EventKind::NetMessage {
                from,
                to,
                msg: msg.clone(),
            },
        );

        if self.prng.chance(self.faults.duplicate_pct) {
            self.messages_duplicated += 1;
            let dup_delay = delay + 1 + self.prng.next_range(self.faults.reorder_jitter_ms + 1);
            self.schedule(dup_delay, EventKind::NetMessage { from, to, msg });
        }
    }

    pub fn run_until(&mut self, max_ms: u64) -> Result<SimReport, String> {
        while let Some(Reverse(ev)) = self.queue.peek() {
            if ev.deliver_at_ms > max_ms {
                break;
            }
            let Reverse(ev) = self.queue.pop().expect("peeked event must exist");
            self.virtual_now_ms = ev.deliver_at_ms;
            self.events_processed += 1;
            self.dispatch(ev.kind);
            self.verify_safety()?;
        }

        let max_committed = self
            .nodes
            .iter()
            .map(|n| n.commit_index)
            .max()
            .unwrap_or(0);

        Ok(SimReport {
            seed: self.seed,
            final_virtual_ms: self.virtual_now_ms,
            events_processed: self.events_processed,
            messages_dropped: self.messages_dropped,
            messages_duplicated: self.messages_duplicated,
            max_committed_index: max_committed,
            state_digest: self.compute_state_digest(),
        })
    }

    fn dispatch(&mut self, kind: EventKind) {
        match kind {
            EventKind::SetPartition { a, b, isolated } => {
                if a < self.nodes.len() && b < self.nodes.len() {
                    self.partitioned[a][b] = isolated;
                    self.partitioned[b][a] = isolated;
                }
            }
            EventKind::ElectionTimer { node } => {
                let cluster_size = self.nodes.len();
                if self.nodes[node].role == Role::Leader {
                    let next_delay = 150 + self.prng.next_range(100);
                    self.schedule(next_delay, EventKind::ElectionTimer { node });
                    return;
                }
                let (term, last_idx, last_term) = {
                    let n = &mut self.nodes[node];
                    n.role = Role::Candidate;
                    n.current_term += 1;
                    n.voted_for = Some(node);
                    n.votes_received.fill(false);
                    n.votes_received[node] = true;
                    (n.current_term, n.last_log_index(), n.last_log_term())
                };

                for peer in 0..cluster_size {
                    if peer != node {
                        self.send_net(
                            node,
                            peer,
                            NodeMsg::RequestVote {
                                term,
                                candidate_id: node,
                                last_log_index: last_idx,
                                last_log_term: last_term,
                            },
                        );
                    }
                }
                let next_delay = 140 + self.prng.next_range(140);
                self.schedule(next_delay, EventKind::ElectionTimer { node });
            }
            EventKind::HeartbeatTimer { node } => {
                if self.nodes[node].role == Role::Leader {
                    self.broadcast_append_entries(node);
                    self.schedule(40, EventKind::HeartbeatTimer { node });
                }
            }
            EventKind::ClientWrite { key, value } => {
                if let Some(leader_id) = self.nodes.iter().position(|n| n.role == Role::Leader) {
                    let term = self.nodes[leader_id].current_term;
                    let idx = self.nodes[leader_id].last_log_index() + 1;
                    self.nodes[leader_id].log.push(LogEntry {
                        term,
                        index: idx,
                        key,
                        value,
                    });
                    self.nodes[leader_id].match_index[leader_id] = idx;
                    self.broadcast_append_entries(leader_id);
                }
            }
            EventKind::NetMessage { from, to, msg } => {
                self.handle_message(from, to, msg);
            }
        }
    }

    fn broadcast_append_entries(&mut self, leader_id: usize) {
        let cluster_size = self.nodes.len();
        for peer in 0..cluster_size {
            if peer == leader_id {
                continue;
            }
            let (term, prev_idx, prev_term, entries, leader_commit) = {
                let leader = &self.nodes[leader_id];
                let next_idx = leader.next_index[peer].max(1);
                let prev_idx = next_idx - 1;
                let prev_term = leader
                    .log
                    .get(prev_idx as usize)
                    .map(|e| e.term)
                    .unwrap_or(0);
                let entries = leader
                    .log
                    .iter()
                    .skip(next_idx as usize)
                    .cloned()
                    .collect::<Vec<_>>();
                (
                    leader.current_term,
                    prev_idx,
                    prev_term,
                    entries,
                    leader.commit_index,
                )
            };
            self.send_net(
                leader_id,
                peer,
                NodeMsg::AppendEntries {
                    term,
                    leader_id,
                    prev_log_index: prev_idx,
                    prev_log_term: prev_term,
                    entries,
                    leader_commit,
                },
            );
        }
    }

    fn handle_message(&mut self, from: usize, to: usize, msg: NodeMsg) {
        let cluster_size = self.nodes.len();
        let quorum = cluster_size / 2 + 1;

        match msg {
            NodeMsg::RequestVote {
                term,
                candidate_id,
                last_log_index,
                last_log_term,
            } => {
                let n = &mut self.nodes[to];
                if term > n.current_term {
                    n.current_term = term;
                    n.role = Role::Follower;
                    n.voted_for = None;
                }
                let log_ok = (last_log_term > n.last_log_term())
                    || (last_log_term == n.last_log_term()
                        && last_log_index >= n.last_log_index());
                let can_vote = term == n.current_term
                    && (n.voted_for.is_none() || n.voted_for == Some(candidate_id))
                    && log_ok;
                if can_vote {
                    n.voted_for = Some(candidate_id);
                }
                let resp_term = n.current_term;
                self.send_net(
                    to,
                    from,
                    NodeMsg::RequestVoteResp {
                        term: resp_term,
                        from: to,
                        vote_granted: can_vote,
                    },
                );
            }
            NodeMsg::RequestVoteResp {
                term,
                from: voter,
                vote_granted,
            } => {
                let became_leader = {
                    let n = &mut self.nodes[to];
                    if term > n.current_term {
                        n.current_term = term;
                        n.role = Role::Follower;
                        n.voted_for = None;
                        false
                    } else if n.role == Role::Candidate && term == n.current_term && vote_granted {
                        n.votes_received[voter] = true;
                        let count = n.votes_received.iter().filter(|&&v| v).count();
                        if count >= quorum {
                            n.role = Role::Leader;
                            let next = n.last_log_index() + 1;
                            n.next_index.fill(next);
                            n.match_index.fill(0);
                            n.match_index[to] = n.last_log_index();
                            true
                        } else {
                            false
                        }
                    } else {
                        false
                    }
                };
                if became_leader {
                    self.broadcast_append_entries(to);
                    self.schedule(40, EventKind::HeartbeatTimer { node: to });
                }
            }
            NodeMsg::AppendEntries {
                term,
                leader_id: _,
                prev_log_index,
                prev_log_term,
                entries,
                leader_commit,
            } => {
                let (resp_term, match_idx, success) = {
                    let n = &mut self.nodes[to];
                    if term < n.current_term {
                        (n.current_term, 0, false)
                    } else {
                        if term > n.current_term || n.role != Role::Follower {
                            n.current_term = term;
                            n.role = Role::Follower;
                            n.voted_for = None;
                        }
                        let prev_ok = n
                            .log
                            .get(prev_log_index as usize)
                            .map(|e| e.term == prev_log_term)
                            .unwrap_or(false);
                        if !prev_ok {
                            (n.current_term, 0, false)
                        } else {
                            for entry in entries {
                                let pos = entry.index as usize;
                                if pos < n.log.len() {
                                    if n.log[pos].term != entry.term {
                                        n.log.truncate(pos);
                                        n.log.push(entry);
                                    }
                                } else if pos == n.log.len() {
                                    n.log.push(entry);
                                }
                            }
                            if leader_commit > n.commit_index {
                                n.commit_index = leader_commit.min(n.last_log_index());
                                n.apply_committed();
                            }
                            (n.current_term, n.last_log_index(), true)
                        }
                    }
                };
                self.send_net(
                    to,
                    from,
                    NodeMsg::AppendEntriesResp {
                        term: resp_term,
                        from: to,
                        match_index: match_idx,
                        success,
                    },
                );
            }
            NodeMsg::AppendEntriesResp {
                term,
                from: follower,
                match_index,
                success,
            } => {
                let n = &mut self.nodes[to];
                if term > n.current_term {
                    n.current_term = term;
                    n.role = Role::Follower;
                    n.voted_for = None;
                    return;
                }
                if n.role != Role::Leader || term != n.current_term {
                    return;
                }
                if success {
                    if match_index > n.match_index[follower] {
                        n.match_index[follower] = match_index;
                    }
                    n.next_index[follower] = n.match_index[follower] + 1;

                    let last_idx = n.last_log_index();
                    for candidate_idx in (n.commit_index + 1)..=last_idx {
                        if n.log[candidate_idx as usize].term == n.current_term {
                            let acks = n
                                .match_index
                                .iter()
                                .filter(|&&m| m >= candidate_idx)
                                .count();
                            if acks >= quorum {
                                n.commit_index = candidate_idx;
                            }
                        }
                    }
                    n.apply_committed();
                } else if n.next_index[follower] > n.match_index[follower] + 1 {
                    n.next_index[follower] -= 1;
                } else if n.match_index[follower] == 0 && n.next_index[follower] > 1 {
                    n.next_index[follower] -= 1;
                }
            }
        }
    }

    /// 매 스텝마다 검사하는 3대 Safety 불변식
    pub fn verify_safety(&self) -> Result<(), String> {
        // 1. Election Safety: 동일 Term 내 리더는 최대 1명
        let mut leaders_per_term: BTreeMap<u64, Vec<usize>> = BTreeMap::new();
        for n in &self.nodes {
            if n.role == Role::Leader {
                leaders_per_term.entry(n.current_term).or_default().push(n.id);
            }
        }
        for (term, leaders) in &leaders_per_term {
            if leaders.len() > 1 {
                return Err(format!(
                    "Election Safety 위반: term={}에서 복수 리더 {:?} 선출 (seed={})",
                    term, leaders, self.seed
                ));
            }
        }

        // 2. Log Matching Safety: 동일 (index, term) 엔트리는 내용도 일치
        for i in 0..self.nodes.len() {
            for j in (i + 1)..self.nodes.len() {
                let shared_len = self.nodes[i].log.len().min(self.nodes[j].log.len());
                for idx in 1..shared_len {
                    let a = &self.nodes[i].log[idx];
                    let b = &self.nodes[j].log[idx];
                    if a.term == b.term && (a.key != b.key || a.value != b.value) {
                        return Err(format!(
                            "Log Matching 위반: idx={} term={}에서 노드 {}와 {} 불일치",
                            idx, a.term, i, j
                        ));
                    }
                }
            }
        }

        // 3. State Machine Safety: 커밋된 인덱스 범위의 로그는 모든 노드에서 동일
        for i in 0..self.nodes.len() {
            for j in (i + 1)..self.nodes.len() {
                let common_commit = self.nodes[i]
                    .commit_index
                    .min(self.nodes[j].commit_index) as usize;
                for idx in 1..=common_commit {
                    if self.nodes[i].log.get(idx) != self.nodes[j].log.get(idx) {
                        return Err(format!(
                            "State Machine Safety 위반: committed idx={}에서 노드 {}와 {} 분기",
                            idx, i, j
                        ));
                    }
                }
            }
        }
        Ok(())
    }

    fn compute_state_digest(&self) -> u64 {
        // FNV-1a 64-bit 해시로 클러스터 전체 상태를 단일 다이제스트로 요약
        let mut h: u64 = 0xcbf2_9ce4_8422_2325;
        let mix = |hash: &mut u64, bytes: &[u8]| {
            for &b in bytes {
                *hash ^= b as u64;
                *hash = hash.wrapping_mul(0x0100_0000_01b3);
            }
        };
        for n in &self.nodes {
            mix(&mut h, &n.current_term.to_le_bytes());
            mix(&mut h, &n.commit_index.to_le_bytes());
            for (k, v) in &n.kv {
                mix(&mut h, k.as_bytes());
                mix(&mut h, v.as_bytes());
            }
        }
        h
    }
}

pub fn run_fault_scenario(seed: u64) -> Result<SimReport, String> {
    let faults = FaultConfig {
        drop_pct: 12,
        duplicate_pct: 8,
        base_latency_ms: 5,
        reorder_jitter_ms: 18,
    };
    let mut sim = DstSimulator::new(seed, 5, faults);

    // 시나리오: 클라이언트 쓰기 -> 노드 0 네트워크 분할 -> 쓰기 지속 -> 분할 복구
    sim.schedule(
        300,
        EventKind::ClientWrite {
            key: "acct:1".into(),
            value: "100".into(),
        },
    );
    for peer in 1..5 {
        sim.schedule(
            500,
            EventKind::SetPartition {
                a: 0,
                b: peer,
                isolated: true,
            },
        );
    }
    sim.schedule(
        700,
        EventKind::ClientWrite {
            key: "acct:1".into(),
            value: "250".into(),
        },
    );
    for peer in 1..5 {
        sim.schedule(
            1_400,
            EventKind::SetPartition {
                a: 0,
                b: peer,
                isolated: false,
            },
        );
    }
    sim.schedule(
        1_800,
        EventKind::ClientWrite {
            key: "acct:2".into(),
            value: "900".into(),
        },
    );

    sim.run_until(3_500)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn identical_seed_reproduces_bit_exact_simulation() {
        let seed = 0xDEAD_BEEF_CAFE_0042;
        let run1 = run_fault_scenario(seed).expect("run 1 must satisfy safety");
        let run2 = run_fault_scenario(seed).expect("run 2 must satisfy safety");
        assert_eq!(run1, run2);
        assert!(run1.max_committed_index >= 1);
    }

    #[test]
    fn multiple_seeds_preserve_raft_safety_under_faults() {
        for seed in 1..=25 {
            let report = run_fault_scenario(seed * 7919).expect("safety invariant must hold");
            assert!(report.events_processed > 0);
        }
    }
}
```

**코드 설계 핵심 포인트**
* **`seq` 타이브레이커와 `Reverse` 최소 힙:** Rust 표준 `BinaryHeap`은 최대 힙이므로 `std::cmp::Reverse`로 감싸 가장 빠른 `deliver_at_ms`가 먼저 나오도록 뒤집었습니다. 또한 동일 밀리초에 예약된 두 이벤트가 힙 내부에서 뒤섞이는 것을 막기 위해 `ScheduledEvent::cmp`가 `(deliver_at_ms, seq)`를 비교합니다.
* **`BTreeMap` 고정의 결정론적 의미:** 만약 `SimNode::kv`나 `leaders_per_term`을 `HashMap`으로 두고 순회 결과를 상태 다이제스트나 메시지 발송 순서에 반영했다면, 프로세스를 다시 실행하는 순간 `RandomState` 시드가 바뀌어 같은 `u64` 시드로도 재현이 깨졌을 것입니다.
* **매 스텝 불변식 검증:** 장애가 끝난 뒤에 최종 상태만 점검하는 대신, `run_until` 루프가 이벤트 1건을 처리할 때마다 `verify_safety()`를 호출하므로 중간 과도기(예: 구 리더가 분할에서 복구되며 로그를 덮어쓰기 직전)에 잠깐이라도 Safety가 무너지는 버그까지 즉시 포착합니다.

**트레이드오프:** 단일 스레드 이벤트 루프는 OS 멀티스레드 기반의 진짜 메모리 가시성 버그(예: 락 없는 원자 연산의 `Acquire`/`Release` 메모리 오더링 실수나 데이터 레이스)까지는 탐지하지 못합니다. 따라서 저수준 동시성 프리미티브의 메모리 오더링 검증은 Loom·Miri·TSan(ThreadSanitizer) 같은 모델 체커에 맡기고, 분산 프로토콜·시간·네트워크 상태 머신 검증은 DST에 맡기는 **계층 분리**가 정석입니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 시뮬레이션 하네스의 가치는 불변식의 정밀도에 비례합니다. 단순히 "패닉이 안 났다"가 아니라 **선형성(Linearizability) 이력 검사기**, **단일 리더 불변식**, **부기 대차 일치(`sum(debits) == sum(credits)`)** 같은 도메인 불변식을 `verify_safety`에 심어야 수만 시드 탐색이 진짜 버그를 잡아냅니다.
* **면접·실무 함정 (Bug Swallowing과 Liveness 착시):** 네트워크 드롭을 `90%`로 주입하면 Safety(데이터 안 깨짐)는 당연히 통과하지만 클러스터가 아예 아무 커밋도 진행하지 못하는 **Liveness 정지** 상태에 빠질 수 있습니다. 따라서 DST 시나리오 후반부에는 반드시 네트워크 분할과 드롭을 **정상 구간으로 회복(Heal)**시킨 뒤 `max_committed_index`와 클러스터 수렴 여부를 함께 단언해야 "죽어 있어서 안전한 가짜 통과"를 걸러낼 수 있습니다.

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **비결정성 3요소 박리** | 벽시계(`VirtualClock`), 스케줄러(단일 스레드 이벤트 루프), I/O·난수(인메모리 버스 + 단일 `u64` 시드)를 코어 로직에서 분리 | 실제 멀티노드 카오스 테스트에서 10만 회 중 1회 터진 Split-Brain 버그가 로컬에서 재현 안 됨 | I/O·시간 트레이트 경계 주입, `Instant::now()`·`HashMap(RandomState)` 직접 호출 금지 |
| **가상 시계 & 힙 큐** | `BinaryHeap<Reverse<ScheduledEvent>>`에서 `(deliver_at_ms, seq)` 순으로 꺼내며 유휴 구간을 `O(1)` 점프 | 실제 벽시계 `sleep`으로 인해 장애 시나리오 1건에 수십 초 소요, 동일 시각 이벤트 순서 흔들림 | `seq` 단조 타이브레이커 강제, 시간 압축으로 CI에서 시드 수만 개 고속 탐색 |
| **결정론적 결함 주입** | `XorShift64*` PRNG로 패킷 드롭(`drop_pct`), 중복(`duplicate_pct`), 지터 재정렬(`reorder_jitter_ms`), 분할 행렬 제어 | 간헐적 패킷 재정렬로 `AppendEntries` 응답이 역전 도착해 리더의 `next_index`가 `0`으로 퇴행 | `(next_index - 1).max(match_index + 1)` 하한 방어, 중복 패킷 멱등 처리 |
| **스텝별 Safety & Replay** | 매 이벤트 처리 직후 Election·Log Matching·State Machine Safety 검사 및 종료 시 FNV-1a 다이제스트 비교 | 장애 복구 과도기에 잠깐 2명의 리더가 공존했다가 사라지는 순간적 데이터 오염 미탐지 | 스텝 단위 불변식 검사, CI 실패 시 `u64` 시드 로그만 저장해 로컬 100% 비트 재현 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Rust에서 모든 난수를 `u64` 시드로 고정했는데도 시뮬레이션 실행 결과가 가끔씩 달라지는 가장 흔한 원인은 무엇인가요?**
>   **A.** `std::collections::HashMap`이 Hash Flooding 방어를 위해 프로세스 시작마다 `RandomState` 해시 시드를 무작위로 초기화하므로, `HashMap` 순회 순서가 네트워크 발송 순서나 상태 해시에 개입하면 비결정성이 생기며 이를 막으려면 `BTreeMap`이나 고정 시드 해셔를 써야 합니다.
> * **Q. DST에서 가상 시계를 쓰면 실제 시간보다 테스트가 빨라지는 것 외에 어떤 구조적 이점이 있나요?**
>   **A.** CPU 점유율이나 GC·스왑 지터 때문에 테스트 타이머가 밀려 오탐(Flaky Test)이 나는 현상이 사라지고, 모든 타임아웃과 네트워크 지터가 단일 시드에서 파생되므로 수만 가지 장애 교차 시점 중 실패한 단 하나의 케이스를 `u64` 시드 값만으로 정확히 재현할 수 있습니다.
> * **Q. DST가 통과하면 멀티스레드 동시성 버그까지 모두 잡혔다고 봐도 되나요?**
>   **A.** 아니요, 단일 스레드 DST는 프로토콜·타이머·네트워크 교차 시점의 논리적 결함을 잡는 데 특화되어 있으므로, 실제 멀티스레드 락프리 코드의 메모리 가시성(`Acquire`/`Release`)과 데이터 레이스는 Loom이나 TSan(ThreadSanitizer)으로 별도 검증해야 합니다.
> * **Q. DST에서 결함(패킷 드롭·분할)을 주입할 때 Safety 검증만 돌리면 어떤 맹점이 생기나요?**
>   **A.** 클러스터가 아무 쓰기도 처리하지 못하고 영원히 멈춰 있어도 Safety 불변식은 통과하므로, 반드시 시나리오 후반에 장애를 복구(Heal)시킨 뒤 클러스터가 정상적으로 새 로그를 커밋하고 수렴하는지 Liveness 조건을 함께 확인해야 합니다.

---

## 구획 6. 무중단 마이그레이션과 Shadow Traffic 동등성 대사 (`9.6 → 10.0`)

---

<a id="shadow-traffic-tap-isolation"></a>
### `9.6` 무중단 마이그레이션 본선 무영향 Shadow Traffic 미러링(Bounded 비동기 드롭 채널 · 타임아웃 · 부수효과 격리)

구획 5의 DST가 코드 내부의 시뮬레이션 환경에서 정합성을 검증하는 도구라면, 이미 수백만 줄의 레거시 모놀리스나 구형 결제·검색 엔진을 신규 언어·신규 스키마의 서비스로 **무중단 교체(Strangler Fig Migration)**할 때는 실제 프로덕션 트래픽 앞단에서 두 시스템의 동작이 진짜 같은지 증명해야 합니다. 이때 운영 중인 **본선(Primary) 트래픽을 복제해 신규(Shadow) 서버로 흘려보내고 응답은 사용자에게 반환하지 않은 채 비교만 수행하는 기법이 Shadow Traffic(Dark Launch)**입니다.

잘못 설계된 Shadow Traffic 미러링은 새 시스템을 안전하게 검증하려다 **본선 서비스까지 동반 마비시키는 대형 장애**를 냅니다. 실무에서 가장 자주 터지는 3가지 사고 원인은 다음과 같습니다.

1. **무제한 큐(Unbounded Queue)와 동기 대기 전염:** 미러링 채널에 용량 상한이 없거나 본선 핸들러가 Shadow 응답을 기다리면(`await`), 신규 서버가 느려지는 순간 본선 서버의 메모리 OOM과 스레드풀 고갈로 이어집니다.
2. **비격리 부수효과(Leaked Side Effects):** Shadow 요청이 신규 서버에 들어갔을 때 신규 코드가 결제 PG 웹훅을 다시 쏘거나, 고객에게 주문 확인 푸시 알림을 1번 더 보내거나, 본선과 같은 프로덕션 DB의 재고를 한 번 더 차감해 버리는 치명적 이중 실행 사고가 발생합니다.
3. **고장 난 Shadow 대상에 대한 무한 재타격:** Shadow 서버가 이미 장애 상태인데도 본선 요청마다 복제 트래픽을 계속 쏘면 복구 중인 Shadow 인스턴스에 부하가 누적됩니다.

**본선 무영향(Zero Impact on Primary)을 강제하는 4대 격리 원칙**

| 격리 계층 | 핵심 설계 규칙 | 위반 시 발생하는 프로덕션 사고 |
| :--- | :--- | :--- |
| **1. 유계 비차단 채널 (`Bounded Ring Buffer`)** | 고정 용량(`capacity`) 원형 버퍼를 사전 할당하고, 큐가 가득 차면 대기(Backpressure) 대신 **즉시 드롭(`Drop-New`) 및 카운터 증가** | 신규 서버 지연 시 본선 요청 스레드 블로킹, 큐 무한 적재로 본선 OOM Kill |
| **2. 엄격한 데드라인 (`Deadline Budget`)** | 복제 시점의 `now_ms + timeout_ms`를 봉투(`Envelope`)에 박아두고, 워커가 꺼낸 시점에 이미 만료되었다면 실행 자체를 건너뜀 | 큐 체류 시간 동안 이미 낡은 요청이 뒤늦게 Shadow를 때리는 Thundering Herd 발생 |
| **3. Shadow 서킷 킬스위치 (`Kill-Switch`)** | Shadow 연속 실패·타임아웃이 임계치를 넘으면 쿨다운 동안 미러링 자체를 `O(1)`로 우회 | 장애로 죽어 있는 Shadow 클러스터에 본선 트래픽이 계속 꽂혀 회복 지연 |
| **4. 부수효과 차단 가드 (`SideEffectGuard`)** | 요청 컨텍스트에 `ExecutionMode::Shadow`를 전파하고, 읽기 쿼리 외 **모든 DB 쓰기·외부 웹훅·알림 발송을 어댑터 계층에서 차단** | 고객 이중 결제, 중복 문자/이메일 발송, 본선 DB 재고 이중 차감 |

```text
  Client ──▶ [Primary Handler] ──────────────────────────▶ User Response (절대 지연 없음)
                    │
                    │  try_push() O(1) — 가득 차면 즉시 Drop (본선 블로킹 금지)
                    ▼
           [BoundedRingBuffer] ──▶ [Shadow Worker] ──▶ [SideEffectGuard]
            (Cap=N, Deadline)        (타임아웃 초과 폐기)    ├─ ReadOnlyQuery : 허용
                                                            └─ DB쓰기/웹훅   : 차단(No-Op)
```

아래의 Rust 구현은 본선 요청 스레드에서 `O(1)` 비차단으로 동작하는 `BoundedRingBuffer`, 킬스위치와 샘플링을 내장한 `ShadowTap`, 그리고 Shadow 실행 경로에서 외부 부수효과 호출을 정책 계층에서 격리·거부하는 `SideEffectGuard`를 표준 라이브러리만으로 구현한 코드입니다.

```rust
/// 고정 용량 원형 버퍼(Ring Buffer): 힙 재할당 없이 O(1) 비차단 push/pop 수행
#[derive(Debug)]
pub struct BoundedRingBuffer<T> {
    slots: Vec<Option<T>>,
    head: usize,
    tail: usize,
    len: usize,
    capacity: usize,
}

impl<T> BoundedRingBuffer<T> {
    pub fn with_capacity(capacity: usize) -> Self {
        assert!(capacity > 0, "링 버퍼 용량은 1 이상이어야 합니다");
        let mut slots = Vec::with_capacity(capacity);
        slots.resize_with(capacity, || None);
        Self {
            slots,
            head: 0,
            tail: 0,
            len: 0,
            capacity,
        }
    }

    /// 큐가 가득 차면 호출 스레드를 절대 블로킹하지 않고 즉시 Err(item)으로 드롭
    pub fn try_push(&mut self, item: T) -> Result<(), T> {
        if self.len == self.capacity {
            return Err(item);
        }
        self.slots[self.tail] = Some(item);
        self.tail = (self.tail + 1) % self.capacity;
        self.len += 1;
        Ok(())
    }

    pub fn try_pop(&mut self) -> Option<T> {
        if self.len == 0 {
            return None;
        }
        let item = self.slots[self.head].take();
        self.head = (self.head + 1) % self.capacity;
        self.len -= 1;
        item
    }

    pub fn len(&self) -> usize {
        self.len
    }

    pub fn is_empty(&self) -> bool {
        self.len == 0
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ExecutionMode {
    Primary,
    Shadow,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SideEffectKind {
    ReadOnlyQuery,
    PrimaryDbMutation,
    ExternalPaymentWebhook,
    EmailOrPushDispatch,
}

/// Shadow 경로에서 본선 데이터 오염·이중 과금·중복 알림을 차단하는 부수효과 가드
#[derive(Debug)]
pub struct SideEffectGuard {
    mode: ExecutionMode,
    pub blocked_count: u64,
}

impl SideEffectGuard {
    pub fn new(mode: ExecutionMode) -> Self {
        Self {
            mode,
            blocked_count: 0,
        }
    }

    pub fn authorize(&mut self, kind: SideEffectKind) -> Result<(), &'static str> {
        match (self.mode, kind) {
            (ExecutionMode::Primary, _) => Ok(()),
            (ExecutionMode::Shadow, SideEffectKind::ReadOnlyQuery) => Ok(()),
            (ExecutionMode::Shadow, _) => {
                self.blocked_count += 1;
                Err("SHADOW_SIDE_EFFECT_BLOCKED")
            }
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ShadowEnvelope<Req> {
    pub request_id: u64,
    pub enqueued_at_ms: u64,
    pub deadline_ms: u64,
    pub payload: Req,
}

#[derive(Debug, Default, Clone, PartialEq, Eq)]
pub struct ShadowTapMetrics {
    pub total_requests: u64,
    pub enqueued: u64,
    pub dropped_queue_full: u64,
    pub dropped_circuit_open: u64,
    pub skipped_sampling: u64,
    pub expired_before_exec: u64,
    pub shadow_failures: u64,
    pub side_effects_blocked: u64,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MirrorDecision {
    Enqueued,
    DroppedQueueFull,
    SkippedCircuitOpen,
    SkippedSampling,
}

pub struct ShadowTap<Req> {
    queue: BoundedRingBuffer<ShadowEnvelope<Req>>,
    sample_rate_pct: u64,
    timeout_ms: u64,
    consecutive_failures: u32,
    failure_trip_threshold: u32,
    circuit_open_until_ms: u64,
    cooldown_ms: u64,
    pub metrics: ShadowTapMetrics,
}

impl<Req> ShadowTap<Req> {
    pub fn new(
        queue_capacity: usize,
        sample_rate_pct: u64,
        timeout_ms: u64,
        failure_trip_threshold: u32,
        cooldown_ms: u64,
    ) -> Self {
        Self {
            queue: BoundedRingBuffer::with_capacity(queue_capacity),
            sample_rate_pct: sample_rate_pct.min(100),
            timeout_ms,
            consecutive_failures: 0,
            failure_trip_threshold: failure_trip_threshold.max(1),
            circuit_open_until_ms: 0,
            cooldown_ms,
            metrics: ShadowTapMetrics::default(),
        }
    }

    /// 본선 요청 스레드에서 호출: 어떤 경우에도 대기·패닉·오류 전파 없이 즉시 반환
    pub fn mirror_non_blocking(
        &mut self,
        now_ms: u64,
        request_id: u64,
        payload: Req,
    ) -> MirrorDecision {
        self.metrics.total_requests += 1;

        if now_ms < self.circuit_open_until_ms {
            self.metrics.dropped_circuit_open += 1;
            return MirrorDecision::SkippedCircuitOpen;
        }

        // request_id 기반 결정론적 모듈로 샘플링 (0~99)
        if self.sample_rate_pct < 100 && (request_id % 100) >= self.sample_rate_pct {
            self.metrics.skipped_sampling += 1;
            return MirrorDecision::SkippedSampling;
        }

        let env = ShadowEnvelope {
            request_id,
            enqueued_at_ms: now_ms,
            deadline_ms: now_ms + self.timeout_ms,
            payload,
        };

        match self.queue.try_push(env) {
            Ok(()) => {
                self.metrics.enqueued += 1;
                MirrorDecision::Enqueued
            }
            Err(_) => {
                self.metrics.dropped_queue_full += 1;
                MirrorDecision::DroppedQueueFull
            }
        }
    }

    /// 별도 비동기 Shadow 워커 풀에서 항목을 꺼내 타임아웃 및 부수효과 가드 아래 실행
    pub fn drain_one_with<F>(&mut self, now_ms: u64, mut handler: F) -> Option<Result<(), &'static str>>
    where
        F: FnMut(ShadowEnvelope<Req>, &mut SideEffectGuard) -> Result<(), &'static str>,
    {
        let env = self.queue.try_pop()?;
        if now_ms > env.deadline_ms {
            self.metrics.expired_before_exec += 1;
            self.record_shadow_failure(now_ms);
            return Some(Err("SHADOW_DEADLINE_EXCEEDED"));
        }

        let mut guard = SideEffectGuard::new(ExecutionMode::Shadow);
        let res = handler(env, &mut guard);
        self.metrics.side_effects_blocked += guard.blocked_count;

        match res {
            Ok(()) => {
                self.consecutive_failures = 0;
                Some(Ok(()))
            }
            Err(err) => {
                self.record_shadow_failure(now_ms);
                Some(Err(err))
            }
        }
    }

    fn record_shadow_failure(&mut self, now_ms: u64) {
        self.metrics.shadow_failures += 1;
        self.consecutive_failures += 1;
        if self.consecutive_failures >= self.failure_trip_threshold {
            self.circuit_open_until_ms = now_ms + self.cooldown_ms;
            self.consecutive_failures = 0;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bounded_tap_drops_overflow_without_blocking_primary() {
        let mut tap = ShadowTap::new(2, 100, 50, 3, 500);
        assert_eq!(tap.mirror_non_blocking(10, 1, "r1"), MirrorDecision::Enqueued);
        assert_eq!(tap.mirror_non_blocking(10, 2, "r2"), MirrorDecision::Enqueued);
        assert_eq!(
            tap.mirror_non_blocking(10, 3, "r3"),
            MirrorDecision::DroppedQueueFull
        );
        assert_eq!(tap.metrics.dropped_queue_full, 1);
    }

    #[test]
    fn shadow_guard_blocks_mutations_and_opens_circuit_on_timeouts() {
        let mut tap = ShadowTap::new(4, 100, 20, 2, 1_000);
        tap.mirror_non_blocking(0, 1, "pay");
        tap.mirror_non_blocking(0, 2, "expire");

        // 1차: Shadow 내부에서 외부 결제 웹훅 호출 시 가드가 차단
        let res1 = tap.drain_one_with(5, |_env, guard| {
            guard.authorize(SideEffectKind::ReadOnlyQuery)?;
            guard.authorize(SideEffectKind::ExternalPaymentWebhook)
        });
        assert_eq!(res1, Some(Err("SHADOW_SIDE_EFFECT_BLOCKED")));
        assert_eq!(tap.metrics.side_effects_blocked, 1);

        // 2차: 데드라인(20ms) 초과 시 실행 전 폐기 후 서킷 오픈
        let res2 = tap.drain_one_with(25, |_env, _guard| Ok(()));
        assert_eq!(res2, Some(Err("SHADOW_DEADLINE_EXCEEDED")));
        assert_eq!(
            tap.mirror_non_blocking(30, 3, "blocked_by_circuit"),
            MirrorDecision::SkippedCircuitOpen
        );
    }
}
```

**트레이드오프:** Shadow 경로에서 쓰기(Mutation)와 외부 웹훅을 차단하면 **쓰기 이후 즉시 조회(Read-After-Write)하는 상태 변경 API**는 Shadow DB가 본선 DB의 상태를 따라가지 못해 후속 조회가 불일치할 수 있습니다. 이를 해결하려면 미러링 대상을 먼저 **순수 멱등 읽기(`GET`) 및 무상태 계산 경로**로 좁혀 검증하거나, Shadow 전용 격리 DB(또는 트랜잭션 롤백 샌드박스)에 쓰기 복제를 별도로 태우는 Dual-Write 계층을 분리해야 합니다.

**실무 선택 기준 및 함정**
* **선택 기준:** 초기 배포 시에는 `sample_rate_pct`를 `1% → 5% → 25% → 100%` 순으로 점진 상향하여 Shadow DB 커넥션 풀과 CPU 헤드룸이 버티는지부터 확인해야 합니다.
* **면접·실무 함정 (HTTP 요청 바디 스트림 1회 소비 소진):** API 게이트웨이나 미들웨어에서 본선 요청의 HTTP 바디 스트림을 읽어 Shadow로 복제한 뒤 스트림 포인터를 되감지 않거나 버퍼 복사를 빠뜨리면, 정작 본선 핸들러가 빈 바디(`EOF`)를 받는 장애가 발생합니다. 반드시 본선 요청 직렬화 직전 바이트 슬라이스를 비동기 복제하거나, 본선이 성공 응답을 내린 직후 이미 메모리에 확보된 요청·응답 쌍을 원형 버퍼에 넣어야 안전합니다.

---

<a id="shadow-diff-equivalence-reconciler"></a>
### `10.0` 비결정 필드 정규화 기반 Shadow Traffic 동등성 대사기(Reconciler)와 점진적 Cutover 판정 게이트 구현

Shadow Traffic을 안전하게 복제해 응답까지 받아냈더라도, 구 시스템(Primary)과 신 시스템(Shadow)의 JSON 바이트열을 그대로 `primary_bytes == shadow_bytes`로 비교하면 거의 모든 요청이 **거짓 불일치(False Positive)**로 쏟아집니다. 실제 서비스 응답에는 매 호출마다 달라지는 비결정적 노이즈가 섞여 있기 때문입니다.

* **실시간 타임스탬프·트레이스 ID:** `generated_at`, `request_id`, `trace_id`는 두 서버가 몇 밀리초 차이로 처리하므로 언제나 다릅니다.
* **JSON 객체 키 직렬화 순서 및 배열 정렬 편차:** HashMap 기반 언어(Python 딕셔너리·Go 맵 등)나 `ORDER BY` 타이브레이커가 없는 SQL 조인은 동일 집합이라도 원소 순서를 바꿔 내보냅니다.
* **부동소수점 반올림·신규 메타 필드:** 마이그레이션 중 신규 응답에만 `shadow_build_sha` 같은 디버그 필드가 붙거나 소수점 15번째 자리 오차가 생길 수 있습니다.

따라서 신뢰할 수 있는 동등성 대사기(Reconciler)는 원시 문자열이 아니라 **정규화 파이프라인(Normalization Pipeline)**을 거친 구조화 트리를 비교해 진짜 의미적 회귀(Semantic Drift)만 추출하고, 그 지표를 **자동 점진 Cutover 게이트(`Shadow 0% → Canary 1% → 10% → 50% → 100%`)**에 연결해야 합니다.

```text
  [Primary Response] ──┐
                       ▼
              [ResponseNormalizer]  (1. 비결정 키 마스킹 · 2. 메타 키 무시
                       ▲             3. 부동소수점 반올림 · 4. 배열 기준키 정렬)
  [Shadow Response]  ──┘
                       │
                       ▼
               [diff_responses()] ──▶ 정확한 필드 경로 추출 (예: root.body.balance)
                       │
                       ▼
                [CutoverGate]
                 ├─ 표본 부족 (< min_samples)          ──▶ Hold
                 ├─ 오류율 / 불일치율 / P95 지연 초과   ──▶ Rollback
                 └─ 모든 기준 통과                     ──▶ Promote (다음 카나리 단계)
```

아래 Rust 구현은 `BTreeMap`으로 키 순서를 자동 정규화한 `PayloadValue` AST 위에 규칙 기반 `ResponseNormalizer`, 경로 단위 `diff_responses`, 그리고 최소 표본 수·의미적 불일치율·오류율·P95 지연 비율을 동시에 검증하는 `CutoverGate`를 구축한 코드입니다.

```rust
use std::collections::BTreeMap;

/// 외부 JSON 크레이트 없이 구조화 응답을 결정론적 키 순서(BTreeMap)로 표현
#[derive(Debug, Clone, PartialEq)]
pub enum PayloadValue {
    Null,
    Bool(bool),
    Int(i64),
    Float(f64),
    Str(String),
    Array(Vec<PayloadValue>),
    Object(BTreeMap<String, PayloadValue>),
}

#[derive(Debug, Clone, PartialEq)]
pub struct ServiceResponse {
    pub status_code: u16,
    pub latency_ms: u64,
    pub body: PayloadValue,
}

#[derive(Debug, Clone)]
pub enum NormalizationRule {
    /// 타임스탬프·요청 ID·트레이스 ID 같은 비결정 필드를 고정 센티넬로 마스킹
    MaskKey(String),
    /// 마이그레이션 중 신규 응답에만 추가된 보조 메타 키를 비교 대상에서 제외
    IgnoreKey(String),
    /// 부동소수점 반올림 오차를 허용하기 위해 소수점 자릿수 반올림(예: 100.0 -> 소수 둘째 자리)
    RoundFloatKey { key: String, scale: f64 },
    /// SQL ORDER BY 미지정 등으로 순서가 흔들리는 객체 배열을 특정 기준 키로 정렬
    SortObjectArrayByKey { array_key: String, sort_by: String },
}

pub struct ResponseNormalizer {
    rules: Vec<NormalizationRule>,
}

impl ResponseNormalizer {
    pub fn new(rules: Vec<NormalizationRule>) -> Self {
        Self { rules }
    }

    pub fn normalize(&self, val: &PayloadValue) -> PayloadValue {
        self.normalize_node(None, val)
    }

    fn normalize_node(&self, current_key: Option<&str>, val: &PayloadValue) -> PayloadValue {
        if let Some(k) = current_key {
            for rule in &self.rules {
                match rule {
                    NormalizationRule::MaskKey(target) if target == k => {
                        return PayloadValue::Str("<MASKED>".to_string());
                    }
                    NormalizationRule::RoundFloatKey { key, scale } if key == k => {
                        if let PayloadValue::Float(f) = val {
                            let rounded = (f * scale).round() / scale;
                            return PayloadValue::Float(rounded);
                        }
                    }
                    _ => {}
                }
            }
        }

        match val {
            PayloadValue::Array(items) => {
                let mut normalized: Vec<PayloadValue> = items
                    .iter()
                    .map(|item| self.normalize_node(None, item))
                    .collect();

                if let Some(k) = current_key {
                    for rule in &self.rules {
                        if let NormalizationRule::SortObjectArrayByKey { array_key, sort_by } = rule
                        {
                            if array_key == k {
                                normalized.sort_by(|a, b| {
                                    extract_sort_token(a, sort_by).cmp(&extract_sort_token(b, sort_by))
                                });
                            }
                        }
                    }
                }
                PayloadValue::Array(normalized)
            }
            PayloadValue::Object(map) => {
                let mut out = BTreeMap::new();
                for (k, v) in map {
                    let ignored = self.rules.iter().any(|r| match r {
                        NormalizationRule::IgnoreKey(target) => target == k,
                        _ => false,
                    });
                    if ignored {
                        continue;
                    }
                    out.insert(k.clone(), self.normalize_node(Some(k), v));
                }
                PayloadValue::Object(out)
            }
            other => other.clone(),
        }
    }
}

fn extract_sort_token(val: &PayloadValue, sort_by: &str) -> String {
    match val {
        PayloadValue::Object(map) => match map.get(sort_by) {
            Some(PayloadValue::Str(s)) => s.clone(),
            Some(PayloadValue::Int(n)) => format!("{:020}", n),
            Some(other) => format!("{:?}", other),
            None => String::new(),
        },
        other => format!("{:?}", other),
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FieldDiff {
    pub path: String,
    pub primary_repr: String,
    pub shadow_repr: String,
}

pub fn diff_responses(
    normalizer: &ResponseNormalizer,
    primary: &ServiceResponse,
    shadow: &ServiceResponse,
) -> Vec<FieldDiff> {
    let mut diffs = Vec::new();
    if primary.status_code != shadow.status_code {
        diffs.push(FieldDiff {
            path: "root.status_code".to_string(),
            primary_repr: primary.status_code.to_string(),
            shadow_repr: shadow.status_code.to_string(),
        });
    }
    let norm_p = normalizer.normalize(&primary.body);
    let norm_s = normalizer.normalize(&shadow.body);
    diff_value("root.body", &norm_p, &norm_s, &mut diffs);
    diffs
}

fn diff_value(path: &str, p: &PayloadValue, s: &PayloadValue, out: &mut Vec<FieldDiff>) {
    match (p, s) {
        (PayloadValue::Null, PayloadValue::Null) => {}
        (PayloadValue::Bool(a), PayloadValue::Bool(b)) if a == b => {}
        (PayloadValue::Int(a), PayloadValue::Int(b)) if a == b => {}
        (PayloadValue::Float(a), PayloadValue::Float(b)) if (a - b).abs() < 1e-9 => {}
        (PayloadValue::Str(a), PayloadValue::Str(b)) if a == b => {}
        (PayloadValue::Array(a), PayloadValue::Array(b)) => {
            let max_len = a.len().max(b.len());
            for i in 0..max_len {
                let elem_path = format!("{}[{}]", path, i);
                match (a.get(i), b.get(i)) {
                    (Some(va), Some(vb)) => diff_value(&elem_path, va, vb, out),
                    (Some(va), None) => out.push(FieldDiff {
                        path: elem_path,
                        primary_repr: format!("{:?}", va),
                        shadow_repr: "<MISSING>".to_string(),
                    }),
                    (None, Some(vb)) => out.push(FieldDiff {
                        path: elem_path,
                        primary_repr: "<MISSING>".to_string(),
                        shadow_repr: format!("{:?}", vb),
                    }),
                    (None, None) => {}
                }
            }
        }
        (PayloadValue::Object(a), PayloadValue::Object(b)) => {
            for (k, va) in a {
                let child_path = format!("{}.{}", path, k);
                match b.get(k) {
                    Some(vb) => diff_value(&child_path, va, vb, out),
                    None => out.push(FieldDiff {
                        path: child_path,
                        primary_repr: format!("{:?}", va),
                        shadow_repr: "<MISSING>".to_string(),
                    }),
                }
            }
            for (k, vb) in b {
                if !a.contains_key(k) {
                    out.push(FieldDiff {
                        path: format!("{}.{}", path, k),
                        primary_repr: "<MISSING>".to_string(),
                        shadow_repr: format!("{:?}", vb),
                    });
                }
            }
        }
        _ => out.push(FieldDiff {
            path: path.to_string(),
            primary_repr: format!("{:?}", p),
            shadow_repr: format!("{:?}", s),
        }),
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TrafficStage {
    Shadow0Pct,
    Canary1Pct,
    Canary10Pct,
    Canary50Pct,
    FullCutover100Pct,
}

impl TrafficStage {
    pub fn next(self) -> Option<Self> {
        match self {
            Self::Shadow0Pct => Some(Self::Canary1Pct),
            Self::Canary1Pct => Some(Self::Canary10Pct),
            Self::Canary10Pct => Some(Self::Canary50Pct),
            Self::Canary50Pct => Some(Self::FullCutover100Pct),
            Self::FullCutover100Pct => None,
        }
    }
}

#[derive(Debug, Clone)]
pub struct CutoverPolicy {
    pub min_samples: u64,
    pub max_mismatch_rate: f64,
    pub max_shadow_error_rate: f64,
    pub max_p95_latency_ratio: f64,
}

#[derive(Debug, Clone, PartialEq)]
pub enum CutoverDecision {
    HoldInsufficientSamples,
    Promote(TrafficStage),
    Completed,
    Rollback(&'static str),
}

pub struct CutoverGate {
    stage: TrafficStage,
    policy: CutoverPolicy,
    normalizer: ResponseNormalizer,
    total_compared: u64,
    mismatched_requests: u64,
    shadow_errors: u64,
    primary_latencies_ms: Vec<u64>,
    shadow_latencies_ms: Vec<u64>,
}

impl CutoverGate {
    pub fn new(
        stage: TrafficStage,
        policy: CutoverPolicy,
        normalizer: ResponseNormalizer,
    ) -> Self {
        Self {
            stage,
            policy,
            normalizer,
            total_compared: 0,
            mismatched_requests: 0,
            shadow_errors: 0,
            primary_latencies_ms: Vec::new(),
            shadow_latencies_ms: Vec::new(),
        }
    }

    pub fn record_pair(&mut self, primary: &ServiceResponse, shadow: Option<&ServiceResponse>) -> Vec<FieldDiff> {
        self.total_compared += 1;
        self.primary_latencies_ms.push(primary.latency_ms);

        let Some(shadow_resp) = shadow else {
            self.shadow_errors += 1;
            return vec![FieldDiff {
                path: "root.shadow".to_string(),
                primary_repr: "OK".to_string(),
                shadow_repr: "TIMEOUT_OR_DROPPED".to_string(),
            }];
        };

        self.shadow_latencies_ms.push(shadow_resp.latency_ms);
        if shadow_resp.status_code >= 500 && primary.status_code < 500 {
            self.shadow_errors += 1;
        }

        let diffs = diff_responses(&self.normalizer, primary, shadow_resp);
        if !diffs.is_empty() {
            self.mismatched_requests += 1;
        }
        diffs
    }

    pub fn evaluate(&self) -> CutoverDecision {
        if self.total_compared == 0 {
            return CutoverDecision::HoldInsufficientSamples;
        }

        let error_rate = self.shadow_errors as f64 / self.total_compared as f64;
        let mismatch_rate = self.mismatched_requests as f64 / self.total_compared as f64;

        // 위험 임계치 초과는 최소 표본 도달 전이라도 즉시 롤백 판정
        if error_rate > self.policy.max_shadow_error_rate {
            return CutoverDecision::Rollback("SHADOW_ERROR_RATE_EXCEEDED");
        }
        if self.total_compared >= self.policy.min_samples
            && mismatch_rate > self.policy.max_mismatch_rate
        {
            return CutoverDecision::Rollback("SEMANTIC_MISMATCH_RATE_EXCEEDED");
        }
        if self.total_compared < self.policy.min_samples {
            return CutoverDecision::HoldInsufficientSamples;
        }

        if let (Some(p95_p), Some(p95_s)) = (
            percentile_95(&self.primary_latencies_ms),
            percentile_95(&self.shadow_latencies_ms),
        ) {
            if p95_p > 0 && (p95_s as f64 / p95_p as f64) > self.policy.max_p95_latency_ratio {
                return CutoverDecision::Rollback("SHADOW_P95_LATENCY_REGRESSION");
            }
        }

        match self.stage.next() {
            Some(next_stage) => CutoverDecision::Promote(next_stage),
            None => CutoverDecision::Completed,
        }
    }
}

fn percentile_95(samples: &[u64]) -> Option<u64> {
    if samples.is_empty() {
        return None;
    }
    let mut sorted = samples.to_vec();
    sorted.sort_unstable();
    let idx = ((sorted.len() * 95) / 100).min(sorted.len() - 1);
    Some(sorted[idx])
}

#[cfg(test)]
mod tests {
    use super::*;

    fn obj(pairs: Vec<(&str, PayloadValue)>) -> PayloadValue {
        let mut map = BTreeMap::new();
        for (k, v) in pairs {
            map.insert(k.to_string(), v);
        }
        PayloadValue::Object(map)
    }

    fn sample_normalizer() -> ResponseNormalizer {
        ResponseNormalizer::new(vec![
            NormalizationRule::MaskKey("request_id".into()),
            NormalizationRule::MaskKey("generated_at".into()),
            NormalizationRule::IgnoreKey("shadow_build_sha".into()),
            NormalizationRule::SortObjectArrayByKey {
                array_key: "items".into(),
                sort_by: "sku".into(),
            },
        ])
    }

    #[test]
    fn normalizer_eliminates_non_deterministic_noise_and_array_order() {
        let primary = ServiceResponse {
            status_code: 200,
            latency_ms: 12,
            body: obj(vec![
                ("request_id", PayloadValue::Str("req-old-1".into())),
                ("generated_at", PayloadValue::Str("2026-12-01T10:00:00Z".into())),
                ("total", PayloadValue::Int(3000)),
                (
                    "items",
                    PayloadValue::Array(vec![
                        obj(vec![("sku", PayloadValue::Str("B2".into()))]),
                        obj(vec![("sku", PayloadValue::Str("A1".into()))]),
                    ]),
                ),
            ]),
        };
        let shadow = ServiceResponse {
            status_code: 200,
            latency_ms: 14,
            body: obj(vec![
                ("request_id", PayloadValue::Str("req-new-99".into())),
                ("generated_at", PayloadValue::Str("2026-12-01T10:00:01Z".into())),
                ("shadow_build_sha", PayloadValue::Str("abc1234".into())),
                ("total", PayloadValue::Int(3000)),
                (
                    "items",
                    PayloadValue::Array(vec![
                        obj(vec![("sku", PayloadValue::Str("A1".into()))]),
                        obj(vec![("sku", PayloadValue::Str("B2".into()))]),
                    ]),
                ),
            ]),
        };

        let diffs = diff_responses(&sample_normalizer(), &primary, &shadow);
        assert!(diffs.is_empty(), "예상치 못한 diff 발견: {:?}", diffs);
    }

    #[test]
    fn cutover_gate_promotes_when_clean_and_rolls_back_on_semantic_drift() {
        let policy = CutoverPolicy {
            min_samples: 4,
            max_mismatch_rate: 0.05,
            max_shadow_error_rate: 0.02,
            max_p95_latency_ratio: 1.5,
        };
        let mut gate = CutoverGate::new(TrafficStage::Shadow0Pct, policy.clone(), sample_normalizer());

        let clean_p = ServiceResponse {
            status_code: 200,
            latency_ms: 20,
            body: obj(vec![("balance", PayloadValue::Int(500))]),
        };
        let clean_s = ServiceResponse {
            status_code: 200,
            latency_ms: 22,
            body: obj(vec![("balance", PayloadValue::Int(500))]),
        };

        for _ in 0..3 {
            assert!(gate.record_pair(&clean_p, Some(&clean_s)).is_empty());
        }
        assert_eq!(gate.evaluate(), CutoverDecision::HoldInsufficientSamples);

        assert!(gate.record_pair(&clean_p, Some(&clean_s)).is_empty());
        assert_eq!(gate.evaluate(), CutoverDecision::Promote(TrafficStage::Canary1Pct));

        // 의미적 불일치 1건 유입 시 불일치율 20% (> 5%)로 즉시 롤백 판정
        let drifted_s = ServiceResponse {
            status_code: 200,
            latency_ms: 21,
            body: obj(vec![("balance", PayloadValue::Int(450))]),
        };
        let diffs = gate.record_pair(&clean_p, Some(&drifted_s));
        assert_eq!(diffs.len(), 1);
        assert_eq!(diffs[0].path, "root.body.balance");
        assert_eq!(
            gate.evaluate(),
            CutoverDecision::Rollback("SEMANTIC_MISMATCH_RATE_EXCEEDED")
        );
    }
}
```

**트레이드오프:** 비결정 필드를 마스킹하거나 제외하는 규칙(`IgnoreKey`, `MaskKey`)이 지나치게 넓으면 실제 결함(예: `total` 금액 불일치나 `items` 누락)까지 실수로 가려 버리는 **미탐(False Negative)** 위험이 커집니다. 반대로 규칙을 빠뜨리면 거짓 경보 피로 때문에 운영자가 Diff 알람을 꺼버립니다. 따라서 **정규화 규칙에는 반드시 만료 시한과 소유자·사유를 기록하고, HTTP 상태 코드 및 금전·권한 핵심 필드는 예외 없이 엄격 비교**하도록 제한해야 합니다.

**실무 선택 기준 및 함정**
* **선택 기준:** Cutover 단계 승격 시에는 단순 평균 레이턴시 대신 **P95/P99 꼬리 지연(Tail Latency)**과 **오류율**, **의미적 불일치율**을 모두 게이트 조건으로 걸어야 합니다. 평균이 같아도 신규 시스템의 GC·커넥션 풀 경합으로 P99가 3배 튀면 `Canary 10% → 50%` 구간에서 장애가 터집니다.
* **면접·실무 함정 (카나리 전환 직전 본선 DB 스키마 결합 사고):** Shadow 100% 대사를 통과한 뒤 트래픽을 신규 서비스로 전환(`Canary 10%`)하는 순간, 구 서비스와 신 서비스가 서로 다른 스키마나 캐시 직렬화 포맷으로 같은 Redis·DB를 쓰기 시작하면 역직렬화 충돌이 일어납니다. 따라서 Cutover 전에는 반드시 **Expand-and-Contract(이중 쓰기·하위 호환 스키마 유지 후 구 컬럼 제거)** 전략으로 저장소 계약을 먼저 정렬해야 합니다.

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **본선 무영향 미러링** | 고정 용량 `BoundedRingBuffer`에 `O(1)` 비차단 적재(`Drop-New`), 봉투 `deadline_ms` 검사 및 Shadow 서킷 킬스위치 적용 | 무제한 큐·동기 대기로 Shadow 지연 시 본선 워커 OOM Kill 및 전체 응답 `504` 전염 | 고정 큐 + 즉시 드롭 카운터, 엄격한 타임아웃, 연속 실패 시 킬스위치 자동 오픈 |
| **부수효과 격리** | 요청 컨텍스트의 `ExecutionMode::Shadow` 전파 및 `SideEffectGuard`로 DB 쓰기·외부 웹훅·알림 차단 | Shadow 트래픽이 결제 PG 웹훅과 재고 차감을 중복 실행해 고객 이중 과금 발생 | 읽기 전용(Read-Only) 우선 검증, 어댑터 레벨 쓰기/웹훅 차단(No-Op) 및 샌드박스 DB 분리 |
| **비결정 응답 정규화** | `MaskKey`(타임스탬프·ID), `IgnoreKey`, `RoundFloatKey`, `SortObjectArrayByKey`로 노이즈 제거 후 트리 비교 | `request_id`·배열 순서 차이로 매 요청마다 거짓 불일치가 쏟아져 진짜 버그가 묻힘 | `BTreeMap` 정규화 파이프라인 적용, 핵심 금전·상태 코드 필드는 마스킹 금지 |
| **점진적 Cutover 게이트** | `Shadow 0% → Canary 1% → 10% → 50% → 100%` 단계마다 최소 표본·오류율·불일치율·P95 지연 게이트 판정 | 소수 표본만으로 조기 승격하거나 평균 지연만 보고 Cutover해 P99 급등 장애 발생 | `min_samples` 하한 + 오류/불일치율 즉시 롤백 + P95/P99 꼬리 지연 상한 + Expand-and-Contract |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Shadow Traffic 큐가 가득 찼을 때 배압(Backpressure)을 걸지 않고 그냥 요청을 버리는 이유는 무엇인가요?**
>   **A.** Shadow 경로의 목적은 본선 무영향 검증이므로, Shadow 서버가 느려졌을 때 배압을 본선 핸들러로 역전파하면 본선 스레드풀과 메모리가 함께 마비되기 때문에 즉시 드롭(`Drop-New`)과 드롭률 메트릭 관측을 선택해야 합니다.
> * **Q. Shadow 경로에서 DB 쓰기나 외부 결제 API 호출이 중복 실행되는 사고는 코드 구조상 어디서 막아야 하나요?**
>   **A.** 개별 비즈니스 핸들러의 `if (!isShadow)` 분기에 맡기면 누락이 발생하므로, 요청 컨텍스트의 `ExecutionMode`를 읽는 최하단 인프라 어댑터(DB Writer, HTTP Webhook Client, Message Producer) 경계에 `SideEffectGuard`를 강제 배치해 차단해야 합니다.
> * **Q. Shadow 응답과 본선 응답이 다를 때 원시 JSON 문자열 비교 대신 정규화 트리를 쓰는 이유는 무엇인가요?**
>   **A.** `trace_id`, 생성 시각, 해시맵 키 순서, `ORDER BY` 미지정 배열 순서 같은 비결정적 노이즈가 모든 요청을 오탐으로 만들어 운영 알람을 마비시키므로, 비결정 필드만 좁게 마스킹·정렬한 뒤 구조적 Diff 경로(`root.body.balance`)로 의미적 회귀만 걸러내야 합니다.
> * **Q. Shadow Traffic 대사가 `0%` 불일치로 통과했다면 곧바로 전체 트래픽을 `100%` 전환(Big-Bang Cutover)해도 안전한가요?**
>   **A.** 아니요, Shadow 단계에서는 주로 읽기나 쓰기 격리 경로만 검증되고 실제 부하가 걸릴 때의 DB 락 경합·캐시 포맷 호환성·P99 꼬리 지연은 다를 수 있으므로 `1% → 10% → 50% → 100%` 카나리 게이트와 Expand-and-Contract 스키마 호환을 거쳐야 합니다.

---

## 부록 A. 분산 정합성 · 레질리언스 · 결정론적 검증(PBT/Mutation/DST/Shadow) 아키텍처 매트릭스

분산 시스템은 **런타임에서의 합의·격리(정합성 + 레질리언스)**와 **배포 전·중의 결정론적 검증(PBT · Mutation · DST · Shadow)**이 맞물릴 때 비로소 운영 사고를 구조적으로 통제할 수 있습니다. 아래 매트릭스는 전체 계층에서 장애를 역추적하고 적절한 검증 도구를 선택하기 위한 실무 기준표입니다.

**1. 검증 계층별 적용 범위 · 결함 탐지 대상 · 실행 비용 매트릭스**

| 검증 계층 | 핵심 원리 및 입력 공간 | 가장 잘 잡는 결함 유형 | 실행 비용 및 피드백 속도 | 한계와 보완 계층 |
| :--- | :--- | :--- | :--- | :--- |
| **PBT (Property-Based Testing)** | 타입·도메인 생성기와 Shrinking으로 경계값·불변식(`encode/decode`, 교환·결합법칙) 자동 탐색 | 직렬화 왕복 깨짐, 정수 오버플로, 경계 조건 누락, 멱등성 위반 | 밀리초~초 단위 (단위 CI 매 커밋 실행) | 단일 함수 내부 상태만 검증하며 다중 노드 시간·네트워크 교차 시점은 보지 못함 (`DST`로 보완) |
| **Mutation Testing** | AST 연산자 변이(`+ → -`, `>= → >`)로 돌연변이를 심고 기존 테스트가 죽이는지(Kill Rate) 측정 | Assertion 없는 가짜 테스트, 도달하지 않는 데드 브랜치, 경계값(`>` vs `>=`) 테스트 공백 | 분 단위 (PR 머지 게이트 또는 야간 증분 실행) | 코드 변이 비용이 커서 핵심 도메인·합의·결제 모듈에 선별 적용해야 함 |
| **단일 스레드 DST (Deterministic Simulation)** | 벽시계·스케줄러·소켓을 단일 스레드 이벤트 힙과 `u64` 시드 PRNG로 대체해 장애 교차 실행 | Split-Brain, 패킷 재정렬·드롭에 의한 로그 불일치, 타이머 경합, 복구 중 상태 오염 | 초~분 단위 (수만 시드 병렬 탐색, `u64` 100% 재현) | 실제 멀티스레드 메모리 오더링·OS 소켓 버그·외부 레거시 DB 호환성은 잡지 못함 (`Loom/TSan` + `Shadow` 보완) |
| **Shadow Traffic & Reconciler** | 프로덕션 트래픽을 유계 비차단 큐로 복제하고 부수효과를 격리한 뒤 정규화 Diff로 게이팅 | 실제 트래픽 분포 편향(Skew), 레거시와 신규 엔진 간 미묘한 스키마·비즈니스 규칙 불일치, P99 지연 회귀 | 실시간 운영 트래픽 상시 대사 (`Shadow → Canary` 승격 게이트) | 본선 부하 변경 없이 검증할 수 있으나, 상태를 바꾸는 쓰기 API는 격리 저장소 없이는 완전 대사가 어려움 |

**2. 장애 증상별 계층 관통 역추적 치트시트**

| 관측된 프로덕션 장애 증상 | 의심 원인 계층 체인 | 즉시 점검할 지표 · 아티팩트 | 구조적 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **단위 테스트 100% 통과에도 배포 직후 경계값·역직렬화 오류 발생** | PBT 부재(예시 기반 테스트 편향) → Mutation 미검증(약한 단언) | 변이 생존 보고서(Survived Mutants), 경계 입력(`0`, `MAX`, 빈 배열) 커버리지 | 핵심 도메인 불변식 PBT 전환 및 Shrinking 최소 반례 회귀 테스트화, PR 단위 증분 Mutation 게이트 |
| **분산 락·합의 클러스터에서 수 주마다 1회 Split-Brain 또는 이중 커밋 발생** | 비결정 환경 의존(벽시계·OS 스케줄링·`HashMap`) → 동시 장애 교차 미탐지 | 실패 시점의 노드 로그 타임라인, 네트워크 파티션·패킷 드롭 타이밍 | `Clock`/`Net`/`PRNG` 경계 박리 후 단일 스레드 DST 구축, `BTreeMap` 및 `seq` 타이브레이커 강제, 스텝별 Safety 검증 |
| **하위 서비스 지연 시 전체 API 게이트웨이 `504` 연쇄 마비** | 무제한 재시도(Retry Storm) → 타임아웃·Bulkhead 격벽 누락 → 서킷 오픈 지연 | 재시도율 대비 정상 요청 비율, 커넥션 풀 대기 큐 길이, P99 레이턴시 스파이크 | 단일 계층 재시도 + Retry Budget, `5xx`/타임아웃 필터링 서킷 브레이커, 도메인별 Bulkhead 격벽 |
| **무중단 마이그레이션 Shadow 미러링 적용 직후 본선 서버 OOM 또는 고객 이중 결제** | 무제한 큐/동기 `await` 전파 → `SideEffectGuard` 누락 | 본선 힙 메모리·큐 드롭률, Shadow 경로의 외부 웹훅·쓰기 호출 감사 로그 | 고정 용량 `BoundedRingBuffer`(`Drop-New`), 엄격한 데드라인 및 서킷 킬스위치, 어댑터 최하단 부수효과 차단 |
| **Shadow 대사 알람이 수만 건 쏟아진 뒤 실제 장애를 놓치고 Cutover 실패** | 비결정 필드(`trace_id`·배열 순서) 미정규화 → `min_samples`/P95 게이트 부재 | `FieldDiff` 경로별 빈도 분포, `Primary` 대비 `Shadow` P95/P99 레이턴시 비율 | `ResponseNormalizer`로 노이즈만 제한적 마스킹·정렬, `CutoverGate`로 최소 표본·불일치율·P95 지연 자동 롤백 |

**3. 상황별 아키텍처 선택 의사결정 요약**

1. **신규 분산 상태 머신·합의·정산 원장을 설계하는가?**
   코드 첫 줄부터 시간·난수·I/O를 트레이트 경계로 분리하여 **단일 스레드 DST + PBT**를 코어 테스트 하네스로 고정하십시오.
2. **이미 운영 중인 대규모 레거시 서비스를 신규 아키텍처로 무중단 교체하는가?**
   코드 내부 리라이트와 동시에 앞단에 **`BoundedRingBuffer` + `SideEffectGuard` 기반 Shadow Tap**을 세우고, **`ResponseNormalizer` + `CutoverGate`**를 통과한 경로만 `1% → 10% → 50% → 100%` 순으로 승격하십시오.
3. **테스트 커버리지는 `90%`를 넘는데 자꾸 엣지 케이스 버그가 새어 나오는가?**
   단순 라인 커버리지 지표를 버리고 핵심 모듈에 **Mutation Testing**을 돌려 살아남은 변이(Survived Mutant)부터 사살한 뒤, 반례를 **PBT 불변식**으로 승격하십시오.
