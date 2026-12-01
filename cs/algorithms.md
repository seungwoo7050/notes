# 자료구조 / 알고리즘 인터뷰·실무 가이드북

이 문서는 기본 문법과 배열·해시 사용 경험이 있는 백엔드·프론트엔드 개발자를 출발선으로, 비용 모델·캐시 지역성(`0.0`)에서 출발해 상각 분석·해시·이분 탐색·정렬·균형 트리·그래프·DP를 거쳐 NP-환원과 LP 쌍대성(`10.0`)까지 하나의 선형 인과 사슬로 잇는 **인터뷰·실무 가이드북**입니다.

## 이 문서의 사용법

- **적용 언어 배정 근거:** 알고리즘 불변식과 점근·상각 분석 흐름을 잡음 없이 표현하기 위해 **Python 3.11+**을 주 언어로 배정하고, 부록과 런타임 노트에서 **TypeScript** 라이브 코딩 스켈레톤과 대조합니다.
- **언어 경계:** 본문 원리와 구현 코드는 설명 선명도를 위해 Python 3.11+를 주 언어로 사용하며, 각 구획의 `JS/TS 런타임 & 라이브 코딩 방어 노트`와 `부록 C`에서 V8·TypeScript 특화 함정 및 표준 스켈레톤을 대조합니다.
- **수식·복잡도 표기:** 모든 점근 표기(`O`, `Ω`, `Θ`)와 퍼텐셜·쌍대성 식은 환경 호환성을 위해 일반 코드/유니코드로 표기합니다.
- **읽는 법:** 시간이 없으면 각 구획 말미의 `10초 치트시트 & 면접 방어선`과 `부록 A·B` 의사결정 트리만 먼저 스캔하고, 라이브 코딩 전 `부록 C` TypeScript 스켈레톤을 빈 에디터에서 재구현해 보십시오.

## 목차

- Part 1. 선형 메모리, 해시, 단조 탐색과 정렬의 한계
  - 구획 1. 선형 메모리와 상각 최적화 (`0.0 → 1.5`)
    - [`0.0` [Bridge 0] 출발선: 점근 비용 모델, 캐시 지역성, 그리고 불변식](#cost-model-cache-locality-and-invariants)
    - [`0.5` [Bridge 1] 연속 배열의 양끝 병목과 원형 버퍼 기반 데크(Deque)](#ring-buffer-deque)
    - [`1.0` 상각 복잡도와 퍼텐셜 기법(Amortized Analysis)](#amortized-analysis-and-potential-method)
    - [`1.5` 단조 스택과 단조 데크(Monotonic Stack & Deque)](#monotonic-stack-and-deque)
  - 구획 2. 해시 내부 구조와 확률적 필터 (`2.0 → 3.2`)
    - [`2.0` [Bridge 2] 직접 주소 지정에서 해시 함수와 적재율(α)로](#direct-addressing-and-load-factor)
    - [`2.4` 충돌 해결의 두 축: 분리 연결법 vs 개방 주소법과 Tombstone](#chaining-vs-open-addressing-tombstone)
    - [`2.8` 결정론적 해시의 역습: Hash Flooding DoS와 시드 해시 방어](#hash-flooding-dos-and-siphash)
    - [`3.2` 공간을 압축한 존재 판별: 블룸 필터(Bloom Filter)](#bloom-filter-probabilistic-membership)
  - 구획 3. 단조 결정 탐색과 분할 정복 (`3.6 → 4.6`)
    - [`3.6` [Bridge 3] 해시 조회의 한계와 콜 스택 프레임 비용 모델](#hash-limits-and-call-stack-cost)
    - [`4.1` 매개변수 탐색과 반열린 구간 이분 탐색(Parametric Binary Search)](#parametric-binary-search-half-open)
    - [`4.6` 분할 정복과 마스터 정리(Divide & Conquer and Master Theorem)](#divide-and-conquer-master-theorem)
  - 구획 4. 힙, 정렬의 한계와 선택 (`5.0 → 6.0`)
    - [`5.0` [Bridge 4] 배열 기반 완전 이진 트리와 이진 힙(Binary Heap) 불변식](#array-binary-heap-invariants)
    - [`5.5` 비교 정렬의 하한 Ω(N log N), TimSort, 그리고 외부 정렬](#comparison-sort-lower-bound-timsort-external)
    - [`6.0` 전체 정렬의 낭비 제거: 스트리밍 Top-K 최소 힙 vs 3-Way Quickselect](#streaming-topk-heap-vs-quickselect)
- Part 2. 균형 탐색, 그래프 의존성, 최적화와 계산 한계
  - 구획 5. 균형 탐색과 문자열 오토마타 (`6.4 → 7.2`)
    - [`6.4` [Bridge 5] 동적 순서 유지와 이진 탐색 트리(BST)의 O(N) 퇴화](#bst-degeneration-to-linear)
    - [`6.8` 자가 균형 탐색 구조: AVL vs Red-Black Tree vs SkipList](#avl-vs-red-black-vs-skiplist)
    - [`7.2` 문자열 탐색의 두 축: 접두사 트라이(기수 트리) vs KMP 실패 함수](#trie-radix-vs-kmp-failure-function)
  - 구획 6. 그래프 의존성과 최단 경로 (`7.6 → 8.8`)
    - [`7.6` [Bridge 6] 트리에서 일반 그래프로: 인접 리스트와 기본 탐색 O(V + E)](#adjacency-list-and-graph-traversal)
    - [`8.0` 동적 연결성 판별: 서로소 집합(Union-Find)의 경로 압축과 랭크 합치기](#union-find-path-compression-and-rank)
    - [`8.4` 방향 그래프 의존성과 순환 탐지: Kahn 진입차수 vs 3색 DFS](#dag-cycle-detection-kahn-vs-dfs)
    - [`8.8` 가중치 최단 경로와 완화: Dijkstra 불변식 vs Bellman-Ford](#shortest-path-dijkstra-vs-bellman-ford)
  - 구획 7. 최적화 설계와 계산 한계 돌파 (`9.1 → 10.0`)
    - [`9.1` [Bridge 7] 상태 공간 DAG 위상 완화와 의사 다항 시간(Pseudo-polynomial Time)의 함정](#state-space-dag-and-pseudo-polynomial)
    - [`9.4` 동적 계획법(DP) vs 탐욕 알고리즘(Greedy), 그리고 교환 논증](#dp-vs-greedy-exchange-argument)
    - [`9.7` 계산 한계의 식별: P, NP, NP-Hard 다항시간 환원과 근사 전략](#p-np-nphard-reductions-and-approximation)
    - [`10.0` 종착점: 정수 계획법(ILP)의 LP 완화와 약쌍대성·강쌍대성 인증서](#ilp-lp-relaxation-and-duality)
- 부록 A. 요구사항 제약 기반 10초 알고리즘 선택 의사결정 트리
- 부록 B. 프로덕션 7대 알고리즘 장애 패턴 & 방어 불변식 대조표
- 부록 C. 웹 개발자 코딩 테스트 & Node.js 실무용 표준 스켈레톤 (TypeScript)

---

# Part 1. 선형 메모리, 해시, 단조 탐색과 정렬의 한계

## 구획 1. 선형 메모리와 상각 최적화 (`0.0 → 1.5`)

---

<a id="cost-model-cache-locality-and-invariants"></a>
### `0.0` [Bridge 0] 출발선: 점근 비용 모델, 캐시 지역성, 그리고 불변식

알고리즘의 성능을 코드 줄 수나 단순 반복문 중첩 횟수로 어림잡으면 대규모 트래픽이나 악의적 입력 앞에서 심각한 병목이 발생합니다. 이후 모든 장의 기반이 되는 세 가지 분석 도구를 먼저 고정합니다.

1. **점근 표기법 (Asymptotic Notation):** 입력 크기 `N`이 커질 때 연산 횟수(시간)나 메모리 사용량(공간)의 증가 추세를 상수 계수와 저차항을 덜어내고 표현하는 규약입니다.
   - **`O(g(N))` (Big-O, 점근적 상한):** 입력이 아무리 불리하게 들어와도 비용이 `c · g(N)`을 넘지 않는다는 **최악 보증서(SLA 상한)**입니다.
   - **`Ω(g(N))` (Big-Omega, 점근적 하한):** 어떤 알고리즘을 가져오더라도 최소 `c · g(N)` 이상은 쓸 수밖에 없다는 **이론적 바닥**입니다. 문제 자체의 전제를 바꾸지 않는 한 이 벽 아래로 최적화하려는 시도는 무의미하다는 사실을 증명할 때 씁니다.
   - **`Θ(g(N))` (Big-Theta, 점근적 일치):** 상한(`O`)과 하한(`Ω`)이 동일한 증가율을 가질 때, 즉 알고리즘의 정확한 차수를 가리킵니다.
2. **하드웨어 현실 — 연속 메모리와 캐시 지역성 (Cache Locality):** 점근 복잡도가 같은 `O(N)`이라도 실제 실행 시간은 메모리 배치에 따라 수배에서 수십 배까지 벌어집니다. CPU는 RAM에서 데이터를 1바이트씩 읽지 않고 **캐시 라인(통상 64바이트)** 단위로 인접 메모리를 한꺼번에 L1/L2 캐시로 끌어올립니다.
   - **연속 배열 (Contiguous Array):** 원소들이 가상 메모리상에 빈틈없이 붙어 있어 `arr[0]`을 읽는 순간 `arr[1..15]`(4바이트 정수 기준)가 이미 CPU 캐시에 올라와 있으며, 하드웨어 프리페처(Prefetcher)가 다음 캐시 라인을 미리 적재합니다.
   - **포인터 연결 구조 (Pointer Chasing):** 노드를 힙 메모리에 개별 할당해 포인터로 이으면, 다음 노드의 주소를 알기 위해 현재 노드를 먼저 읽어야 하고 그 주소가 메모리 곳곳에 흩어져 있어 매 단계 CPU 캐시 미스(Cache Miss)가 발생합니다.
3. **불변식 (Invariant):** 알고리즘 설계는 조건문과 반복문을 감으로 끼워 맞추는 작업이 아니라 **루프나 상태 전이 전후에 항상 참으로 유지되는 조건(불변식)**을 세우고 보존하는 작업입니다. 불변식이 명확하면 경계값(`0`, `1`, 중복 원소)에서 조건문이 흔들리지 않고, 불변식이 깨지는 지점을 역추적해 반례를 즉시 찾아낼 수 있습니다.

---

<a id="ring-buffer-deque"></a>
### `0.5` [Bridge 1] 연속 배열의 양끝 병목과 원형 버퍼 기반 데크(Deque)

연속 배열은 시작 주소 `base`에 오프셋만 더하면(`base + i * sizeof(T)`) 임의 인덱스 `arr[i]`에 `O(1)`로 접근합니다. 여유 용량이 남아 있다면 맨 뒤(`tail`)에 원소를 추가(`push`)하거나 빼는(`pop`) 스택 연산 역시 끝 인덱스만 증감하므로 `O(1)`입니다.

문제는 **맨 앞(`index 0`)에서의 삽입과 삭제**입니다. 연속 배열 불변식("빈칸 없이 0번부터 차례대로 채웁니다")을 지키려면 `arr[0]`을 지울 때마다 뒤에 남은 `N - 1`개의 원소를 전부 한 칸씩 앞으로 당겨 복사해야 하므로 단일 삭제가 `O(N)`이 됩니다. 큐(Queue)나 슬라이딩 윈도우처럼 앞쪽 제거와 뒤쪽 삽입이 `N`번 반복되는 작업에 일반 배열 앞쪽 삭제를 쓰면 전체 시간이 `O(N^2)`으로 폭증합니다.

배열의 캐시 지역성을 포기하지 않으면서 양끝(`front`, `back`) 삽입·삭제를 모두 `O(1)`로 만드는 해법은 **데이터를 물리적으로 당기는 대신 논리적 시작점(`head`)과 끝점(`tail`) 인덱스를 이동**시키는 것입니다. 고정 용량 `C`(`2`의 거듭제곱 권장) 배열에서 인덱스가 끝에 닿으면 모듈로 연산(`(idx + 1) % C` 또는 비트마스크 `(idx + 1) & (C - 1)`)으로 배열의 `0`번 인덱스로 감싸 돌리는 **원형 버퍼(Ring Buffer)**를 구성합니다(Python 표준 라이브러리의 `collections.deque`는 이 아이디어에 고정 크기 연속 메모리 블록들의 이중 연결을 결합해 중간 재할당 비용까지 없앤 구조입니다).

- **불변식:** 활성 원소들은 물리적 인덱스 `0`이 아니라 논리적 구간 `[head, head + size)`를 모듈로 `C`로 감싼 영역에 연속 존재합니다.
- **연산 비용:** `append`(뒤 추가), `pop`(뒤 제거), `appendleft`(앞 추가), `popleft`(앞 제거) 모두 원소 이동 없이 인덱스 갱신만으로 **`O(1)`**에 끝납니다.

---

<a id="amortized-analysis-and-potential-method"></a>
### `1.0` 상각 복잡도와 퍼텐셜 기법(Amortized Analysis)

연속 배열이나 원형 버퍼는 미리 잡아둔 용량 `C`가 가득 차는 순간(`n == C`) 더 큰 연속 메모리를 새로 할당하고 기존 `n`개 원소를 통째로 복사해야 하므로 단일 연산 비용이 `O(N)`으로 튑니다. 두 개의 스택(`in_stack`, `out_stack`)으로 큐를 구현할 때도 평소 `enqueue`는 `O(1)`이지만, `out_stack`이 비어 있을 때 호출된 `dequeue`는 `in_stack`의 원소 `N`개를 전부 꺼내 옮겨 담느라 `O(N)`을 소모합니다.

단순 최악 복잡도 분석만 적용하면 "`M`번 호출했으니 최악 `O(MN)`입니다"라는 과도하게 비관적인 결론이 나옵니다. 하지만 `O(N)` 복사는 매번 터질 수 없고 반드시 앞선 `O(1)` 연산들이 충분히 쌓인 뒤에만 1회 발생합니다. **연속된 `M`회 연산 전체의 실제 총합 상한**을 수학적으로 엄밀하게 증명하는 도구가 **상각 분석(Amortized Analysis)**입니다.

퍼텐셜 기법(Potential Method)은 자료구조의 현재 상태 `D_i`에 축적된 '선불 적립금(여유 에너지)'을 비음수 실수 함수 `Φ(D_i)`로 정의합니다. `i`번째 연산의 실제 하드웨어 비용이 `c_i`일 때, 상각 비용 `ĉ_i`는 다음과 같이 정의됩니다.

> `ĉ_i = c_i + Φ(D_i) - Φ(D_{i-1})`

이를 `1`번째부터 `M`번째 연산까지 모두 더하면 중간 퍼텐셜 항들이 망원 급수(Telescoping Sum)로 깔끔하게 소거됩니다.

> `∑_{i=1..M} ĉ_i = ∑_{i=1..M} c_i + Φ(D_M) - Φ(D_0)  =>  ∑_{i=1..M} c_i = ∑_{i=1..M} ĉ_i - (Φ(D_M) - Φ(D_0))`

여기서 **모든 상태 `i`에 대해 `Φ(D_i) >= Φ(D_0)`라는 불변식**이 유지되도록 `Φ`를 설계하면 `Φ(D_M) - Φ(D_0) >= 0`이므로 항상 `∑ c_i <= ∑ ĉ_i`가 성립합니다. 즉, 평소의 저렴한 연산에서 비용을 조금 더 부과해 저축(`ΔΦ > 0`)해 두었다가, 가끔 터지는 고비용 재구성 연산에서 저축분을 꺼내 상쇄(`ΔΦ < 0`)함으로써 총비용 상한을 확정합니다.

**증명 1: 동적 배열 2배 확장 (`Φ = 2n - C`)**

원소 수 `n`, 현재 용량 `C`일 때 퍼텐셜 함수를 `Φ = 2n - C`로 둡니다(초기 상태나 확장 직후 절반이 찬 상태 `n = C / 2`에서 `Φ = 0`이며, 절반 이상 차 있는 동안 항상 `Φ >= 0`입니다).

1. **일반 삽입 (`n < C`):** 배열 복사 없이 원소 1개만 기록하므로 실제 비용 `c_i = 1`입니다. `n`만 `1` 증가하고 `C`는 그대로이므로 `ΔΦ = (2(n + 1) - C) - (2n - C) = +2`입니다. 따라서 상각 비용은 `ĉ_i = 1 + 2 = 3 = O(1)`입니다.
2. **만석 확장 삽입 (`n = C -> C' = 2C`):** 기존 `n`개 원소를 새 배열로 복사하고 새 원소 1개를 쓰므로 실제 비용 `c_i = n + 1`입니다. 확장 직전 `Φ_{i-1} = 2n - n = n`이던 퍼텐셜이 확장 직후 `Φ_i = 2(n + 1) - 2n = 2`로 떨어지면서 `ΔΦ = 2 - n`이 됩니다. 따라서 상각 비용은 `ĉ_i = (n + 1) + (2 - n) = 3 = O(1)`입니다.

어떤 경우든 연산당 상각 비용이 상수 `3` 이하이므로, `M`회 연속 삽입의 실제 총비용은 `3M`을 넘지 못하는 `O(M)`, 즉 연산당 **상각 `O(1)`**임이 증명됩니다.

**증명 2: 2-스택 큐 (`Φ = |in_stack|`)**

입력 전용 `in_stack`과 출력 전용 `out_stack`으로 큐를 만들고 `Φ = len(in_stack)`으로 둡니다(`Φ_0 = 0, Φ_i >= 0`).

1. **`enqueue(x)`:** `in_stack`에 `push`(`c_i = 1`)하면서 `ΔΦ = +1`을 적립해 `ĉ_i = 2 = O(1)`이 됩니다.
2. **`dequeue()`:** `out_stack`에 원소가 있으면 바로 `pop`(`c_i = 1, ΔΦ = 0 => ĉ_i = 1`)합니다. `out_stack`이 비어 있어 `in_stack`에 쌓인 `k`개를 모두 꺼내 `out_stack`으로 뒤집어 옮긴 뒤 1개를 반환하면 실제 비용은 `c_i = k + 1`이지만, `in_stack`이 비워지며 `ΔΦ = -k`가 방출되어 `ĉ_i = (k + 1) - k = 1 = O(1)`로 상쇄됩니다.

실무 프로덕션 환경에서는 다음 두 가지 장애 시나리오와 트레이드오프를 반드시 고려해야 합니다.

- **경계 스래싱(Boundary Thrashing) 장애와 히스테리시스(Hysteresis):** 메모리를 아끼겠다며 `n == C`일 때 2배로 늘리고, 삭제되어 절반(`n == C // 2`)이 되자마자 즉시 용량을 절반으로 줄이면 치명적인 퇴화가 일어납니다. 용량 경계(`n = C`)에서 `push`와 `pop`이 번갈아 들어올 때마다 매 호출마다 전체 배열 복사가 터져 상각 복잡도가 `O(N)`으로 무너집니다. 이를 막으려면 확장은 `100%`(`n == C`)에서 하되 축소는 **`25%` 이하(`n <= C // 4`)일 때만 절반(`C // 2`)으로 줄이는 히스테리시스 여유 구간**을 두어야 합니다. 축소 직후 적재율이 `50%`가 되어 다음 확장이나 재축소 전까지 최소 `C / 4`번의 연산 여유가 보장됩니다.
- **평균 처리량(Throughput) vs 꼬리 지연(p99 Tail Latency):** 상각 `O(1)`은 "100만 건을 처리한 총시간이 빠르다"는 처리량 보장일 뿐, **특정 단일 요청이 `O(N)` 복사에 당첨되어 멈추는 현상 자체는 막지 못합니다**. 수천만 개 원소를 가진 인메모리 버퍼가 요청 스레드 위에서 한 번에 리사이징하면 해당 요청의 p99.9 응답 지연이 수백 ms로 튑니다. 엄격한 실시간 SLA가 걸린 경로에서는 새 배열을 옆에 할당해 두고 매 연산마다 상수 `k`개씩만 점진적으로 옮기는 **점진적 재할당/재해싱(Incremental Resizing/Rehashing)** 설계가 필수입니다.

```python
class HysteresisBuffer:
    """100% 확장 / 25% 축소 불변식으로 경계 스래싱을 차단한 상각 O(1) 동적 버퍼."""

    def __init__(self) -> None:
        self.cap = 4
        self.size = 0
        self.buf: list[int | None] = [None] * self.cap

    def push(self, val: int) -> None:
        if self.size == self.cap:
            self._resize(self.cap * 2)  # 100% 도달 시 2배 확장
        self.buf[self.size] = val
        self.size += 1

    def pop(self) -> int:
        if self.size == 0:
            raise IndexError("pop from empty buffer")
        self.size -= 1
        val = self.buf[self.size]
        self.buf[self.size] = None
        if self.cap > 4 and self.size <= self.cap // 4:
            self._resize(self.cap // 2)  # 25% 이하일 때만 축소하여 경계 Thrashing 차단
        assert val is not None
        return val

    def _resize(self, new_cap: int) -> None:
        next_buf: list[int | None] = [None] * new_cap
        for i in range(self.size):
            next_buf[i] = self.buf[i]
        self.buf = next_buf
        self.cap = new_cap


class TwoStackQueue:
    """덱 없이 두 개의 동적 배열 스택만으로 상각 O(1) FIFO를 달성하는 큐."""

    def __init__(self) -> None:
        self._in: list[int] = []
        self._out: list[int] = []

    def enqueue(self, val: int) -> None:
        self._in.append(val)

    def dequeue(self) -> int:
        if not self._out:
            if not self._in:
                raise IndexError("dequeue from empty queue")
            while self._in:
                self._out.append(self._in.pop())
        return self._out.pop()
```

---

<a id="monotonic-stack-and-deque"></a>
### `1.5` 단조 스택과 단조 데크(Monotonic Stack & Deque)

길이 `N`인 시계열 지표 배열에서 (1) 각 시점 이후 처음으로 현재 값보다 커지는 시점(Next Greater Element)을 찾거나, (2) 크기 `W`인 슬라이딩 윈도우가 한 칸씩 이동할 때마다 구간 최댓값을 실시간 산출해야 하는 상황을 가정합니다.

윈도우가 움직일 때마다 `W`개 구간을 매번 다시 훑으면 `O(NW)`이 걸려 `N = 10^6, W = 10^5` 규모에서 즉시 타임아웃이 납니다. 최댓값을 `O(log N)`에 관리하는 우선순위 트리(이진 힙 — 내부 동작은 구획 4에서 다룹니다)를 쓰더라도 만료된 인덱스를 지연 삭제하는 비용 때문에 `O(N log N)`이 듭니다. 앞 절의 **데크 양끝 `O(1)` 연산(`0.5`)**과 **상각 분석(`1.0`)**을 결합하면 이 문제를 비교 정렬이나 트리 없이 정확히 **`O(N)` 선형 시간**에 끝낼 수 있습니다.

핵심 아이디어는 **"미래의 어떤 순간에도 정답이 될 수 없는 열등한 후보를 발견 즉시 영구 폐기한다"**는 **지배 불변식(Dominance Invariant)**입니다. 길이 `W` 슬라이딩 윈도우 최댓값을 구할 때 두 인덱스 `j < i`를 비교해 봅니다. `j`는 `i`보다 과거에 들어왔으므로 윈도우가 오른쪽으로 이동할 때 무조건 `i`보다 **먼저 만료**됩니다. 그런데 값마저 `nums[j] <= nums[i]`라면, `i`가 윈도우에 들어온 지금부터 `j`가 윈도우에서 빠져나갈 때까지 최댓값 자리는 항상 `i`(혹은 그 뒤의 더 큰 값)가 차지합니다. 즉 `nums[j]`는 영구히 가려져 보존할 가치가 0입니다.

단조 감소 데크(Monotonic Decreasing Deque)는 매 인덱스 `i`마다 다음 3단계를 수행해 **데크 내부 인덱스가 가리키는 값이 앞에서 뒤로 갈수록 엄격히 감소하는 불변식**을 유지합니다.

1. **앞쪽(`front`) 만료 정리:** `dq[0] <= i - W`이면 윈도우 범위를 벗어난 인덱스이므로 `popleft()`로 제거합니다.
2. **뒤쪽(`back`) 열등 후보 제거:** `nums[dq[-1]] <= nums[i]`인 동안 `pop()`을 반복해 현재 원소에 지배당하는 과거 후보들을 모두 쳐냅니다.
3. **삽입 및 최댓값 조회:** 현재 인덱스 `i`를 뒤에 추가(`append`)하면, 불변식에 의해 현재 윈도우의 최댓값 인덱스는 항상 `dq[0]`에 `O(1)`로 놓여 있습니다.

> **중첩 루프인데 왜 `O(N^2)`이 아니라 `O(N)`인가?**
> `for` 루프 안에 `while dq and ...: dq.pop()`이 들어 있어 언뜻 `O(N^2)`처럼 보이지만, `1.0`의 퍼텐셜 함수 `Φ = |dq|`를 대입하면 단번에 풀립니다. `0`번부터 `N - 1`번까지 모든 인덱스는 데크에 **딱 한 번 삽입(`append`)되고, 평생 최대 한 번만 제거(`pop` 또는 `popleft`)**됩니다. 한 스텝에서 `while`이 `k`번 돌았다면 그만큼 데크에 쌓여 있던 퍼텐셜이 소진된 것이므로 전체 `N`회 순회를 통틀어 원소 연산 총합은 최대 **`2N = O(N)`**으로 엄격히 묶입니다.

실무 적용 시에는 다음 두 가지 함정을 반드시 점검해야 합니다.

- **값이 아닌 '인덱스' 저장 원칙:** 데크에 원소 값(`nums[i]`)만 넣으면 맨 앞의 최댓값이 현재 윈도우 `[i - W + 1, i]` 안에 아직 살아있는 값인지, 이미 만료되어야 할 과거의 중복 값인지 `O(1)`에 구별할 방법이 없습니다. 반드시 **인덱스**를 저장하고 값은 `nums[dq[0]]`으로 역참조해야 합니다.
- **단조 스택 구간 분할 시 중복 값 대칭 깨기 (`<` vs `<=`):** 히스토그램 최대 직사각형 넓이나 부분 배열 최솟값의 총합처럼 단조 스택으로 각 원소가 '최솟값으로 군림하는 좌우 최대 구간'을 구할 때 가장 흔히 터지는 버그가 동일 값(Plateau) 경계 처리입니다. 좌우 양쪽 모두 엄격 부등호(`<`)나 비엄격 부등호(`<=`)로 대칭 설정하면 동일 높이 구간이 중복 합산되거나 통째로 누락됩니다. 반드시 **한쪽 경계는 엄격 부등호(`<`), 반대쪽 경계는 비엄격 부등호(`<=`)로 대칭을 깨야** 중복 원소가 포함된 구간들이 겹침이나 누락 없이 정확히 1회씩 분할 계산됩니다.

```python
from collections import deque


def sliding_window_max(nums: list[int], window_size: int) -> list[int]:
    """단조 감소 데크로 길이 window_size 슬라이딩 윈도우 최댓값을 O(N)에 산출."""
    if window_size <= 0 or not nums:
        return []
    dq: deque[int] = deque()  # nums[idx] 기준 단조 감소하는 인덱스 유지
    result: list[int] = []

    for i, val in enumerate(nums):
        # 1. 윈도우 왼쪽 경계(i - window_size) 이하의 만료 인덱스 제거
        while dq and dq[0] <= i - window_size:
            dq.popleft()
        # 2. 현재 값 이하인 열등한 과거 후보 뒤에서 즉시 폐기 (지배 불변식)
        while dq and nums[dq[-1]] <= val:
            dq.pop()
        dq.append(i)
        if i >= window_size - 1:
            result.append(nums[dq[0]])
    return result


def largest_rectangle_histogram(heights: list[int]) -> int:
    """단조 증가 스택과 비대칭 경계로 히스토그램 최대 직사각형 넓이를 O(N)에 산출."""
    stack: list[int] = []  # 높이 기준 단조 증가 인덱스 스택
    max_area = 0
    # 끝에 높이 0 보초(Sentinel)를 붙여 잔여 스택 정리를 단일 루프로 통합
    for right, h in enumerate(heights + [0]):
        # 오른쪽 경계는 엄격 감소(heights[top] > h), 왼쪽 경계는 이전 작은/같은 값으로 대칭 분리
        while stack and heights[stack[-1]] > h:
            height = heights[stack.pop()]
            left_bound = stack[-1] if stack else -1
            width = right - left_bound - 1
            if height * width > max_area:
                max_area = height * width
        stack.append(right)
    return max_area
```

---

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **원형 버퍼 / 데크** (`collections.deque`) | 논리적 `[head, tail)` 구간을 모듈로 감싸 양끝 삽입·삭제 **`O(1)`**, 공간 `O(N)` | 큐·슬라이딩 윈도우에서 일반 배열 `pop(0)`(`O(N)` 시프트) 사용 시 루프 전체 `O(N^2)` 병목 | 일반 배열 `pop(0)` 대신 원형 버퍼나 `collections.deque`로 대체 필수 |
| **동적 배열 리사이징** (퍼텐셜 `Φ = 2n - C`) | `100%` 도달 시 `× 2` 확장, `25%` 이하 시 `÷ 2` 축소 (상각 **`O(1)`**, 단일 최악 `O(N)`, 공간 `O(N)`) | 절반 도달 즉시 축소 시 경계 스래싱(`O(N)` 퇴화) 및 일괄 복사로 인한 p99 꼬리 지연 급등 | 경계 스래싱 방지를 위해 축소 임계치를 `C / 4`로 설정하고, p99 지연 민감 시 점진적 재할당 적용 |
| **2-스택 큐** (퍼텐셜 `Φ = \|in\|`) | `out`이 비었을 때만 `in` 전체를 역순 이동 (상각 **`O(1)`**, 단일 최악 `O(N)`, 공간 `O(N)`) | `dequeue` 시 `out`이 비어 있으면 `in` 전체 이동으로 단일 호출이 `O(N)`까지 일시 지연 | 데크 라이브러리가 없는 런타임에서 배열 스택 2개만으로 상각 `O(1)` 큐 즉석 구현 |
| **단조 스택 / 데크** (지배 불변식) | 늦게 만료되면서 값도 우월한 새 원소가 기존 열등 원소를 즉시 제거 (전체 순회 **`O(N)`**, 총 연산 `<= 2N`, 공간 `O(W)` 또는 `O(N)`) | 값 자체 저장 시 만료 판별 불가, 양방향 스팬·히스토그램에서 부등호 대칭 설정 시 중복 합산·누락 발생 | 반드시 **인덱스**를 저장해 역참조하고, 양방향 스팬/히스토그램에서는 `<`와 `<=` 비대칭 적용으로 중복·누락 차단 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 동적 배열이 가끔 `O(N)` 복사를 하는데 어떻게 `O(1)`이라고 부를 수 있나요? 평균(Average-case) 복잡도와 같은 말인가요?**
>   **A.** 평균 복잡도는 입력 데이터의 확률 분포를 가정한 기댓값이지만, **상각 `O(1)`은 입력 분포나 확률과 무관하게 퍼텐셜 함수(`Φ = 2n - C`)를 통해 어떤 최악의 순서로 연산을 호출하더라도 연속 `M`회 연산의 총합이 `O(M)`을 넘지 않음을 보장하는 결정론적 상한**입니다.
> * **Q. 단조 데크 슬라이딩 윈도우 코드에는 `for`문 안에 `while`문이 중첩되어 있는데 왜 `O(NW)`가 아닌가요?**
>   **A.** 각 인덱스는 전체 실행 동안 데크에 정확히 1번 `append`되고 최대 1번만 `pop`/`popleft`되므로, 내부 `while`문의 총 반복 횟수를 전 구간에 걸쳐 합산해도 `N`을 넘지 않아 총 연산량이 `2N = O(N)`으로 수렴합니다.

> **JS/TS 런타임 & 라이브 코딩 방어 노트**
> 1. **`Array.prototype.shift()`가 부르는 조용한 `O(N^2)` 장애:** JS/TS에는 내장 `Deque`가 없습니다. 라이브 코딩이나 Node.js 워커에서 큐나 슬라이딩 윈도우를 짤 때 `arr.push(x)`와 `arr.shift()`를 함께 쓰면, `shift()`가 호출될 때마다 V8 내부 배열 요소를 메모리에서 밀어 당기며 루프 전체가 `O(N^2)`으로 멈춥니다. 코딩 테스트에서는 본문의 `TwoStackQueue`를 10줄로 짜거나 배열 위에 `let head = 0` 인덱스만 증가시키며 읽고, 장기 실행 서버에서는 원형 버퍼(Ring Buffer) 클래스를 써야 합니다.
> 2. **V8 Elements Kind 강등과 구멍(Hole) 회피:** JS 배열을 `new Array(cap)`으로 빈 슬롯(Hole) 상태로 만들거나 숫자 배열에 `null`/`undefined`를 섞어 넣으면, V8 엔진의 내부 표현이 연속 원시 정수 배열(`PACKED_SMI_ELEMENTS`)에서 포인터 박싱 및 프로토타입 체인 조회가 개입하는 `HOLEY_ELEMENTS`로 영구 강등되어 캐시 지역성 이점이 사라집니다. 고정 크기 수치 버퍼가 필요할 때는 `Int32Array` / `Float64Array` 같은 TypedArray를 사용해야 C/C++ 배열과 동일한 연속 메모리 성능을 얻습니다.

---

## 구획 2. 해시 내부 구조와 확률적 필터 (`2.0 → 3.2`)

---

<a id="direct-addressing-and-load-factor"></a>
### `2.0` [Bridge 2] 직접 주소 지정에서 해시 함수와 적재율(α)로

구획 1에서 연속 배열은 정수 인덱스 `0..C-1`만 주어지면 시작 주소에 오프셋을 더해 `O(1)`에 데이터를 읽고 썼습니다. 만약 다루려는 데이터의 키가 `0`부터 `999` 사이의 고정된 회원 번호라면, 크기 `1,000`짜리 배열을 만들어 키 자체를 인덱스로 쓰는 **직접 주소 테이블(Direct-Address Table)**만으로 순수한 `O(1)` 조회가 완료됩니다.

하지만 실무의 키는 임의 길이 문자열(URL, 이메일, 세션 토큰, JSON 프로퍼티)이거나 64비트 정수(`2^64`) 공간에 흩어져 있습니다. 가능한 모든 키 공간 크기만큼 연속 배열을 할당하면 단 몇 개의 원소를 저장하기 위해 수십 테라바이트의 RAM을 요구하게 되어 물리적으로 성립하지 않습니다.

이 간극을 메우는 장치가 **해시 함수(Hash Function)**입니다. 임의 크기의 키 `k`를 결정론적 연산에 통과시켜 고정 범위의 정수로 변환한 뒤, 유한한 버킷 배열 크기 `M`으로 나눈 나머지(`hash(k) % M`, `M`이 `2`의 거듭제곱일 때는 고속 비트마스크 `hash(k) & (M - 1)`)를 배열 인덱스로 삼습니다.

- **비둘기집 원리와 충돌의 필연성:** 무한에 가까운 입력 키 우주를 유한한 `M`칸의 배열로 압축하므로, 서로 다른 두 키 `k_1 != k_2`가 동일한 버킷 인덱스를 가리키는 **해시 충돌(Collision)**은 수학적으로 피할 수 없습니다.
- **적재율(Load Factor) 불변식:** 현재 저장된 원소 수 `N`과 전체 버킷 수 `M`의 비율을 **적재율 `α = N / M`**이라 정의합니다. 해시 함수가 키를 균등하게 뿌려준다는 가정 아래 `α`를 일정 상수 임계치 이하로 유지하고, 임계치 도달 시 구획 1의 동적 배열처럼 버킷 크기를 2배로 늘려 전체 키의 위치를 다시 잡는 **재해싱(Rehashing)**을 수행하면 조회·삽입·삭제의 **기대 상각 복잡도를 `O(1)`**로 묶어둘 수 있습니다.

---

<a id="chaining-vs-open-addressing-tombstone"></a>
### `2.4` 충돌 해결의 두 축: 분리 연결법 vs 개방 주소법과 Tombstone

서로 다른 키들이 같은 버킷 인덱스로 충돌했을 때, 이 원소들을 메모리 어디에 어떻게 배치하느냐에 따라 CPU 캐시 효율과 삭제 메커니즘이 완전히 갈립니다.

해시 테이블의 충돌 해결은 메모리 레이아웃 관점에서 두 가지 방식으로 나뉩니다.

1. **분리 연결법 (Separate Chaining):** 버킷 배열의 각 슬롯은 포인터만 들고 있고, 충돌하는 키-값 노드들을 힙 메모리에 개별 할당해 연결 리스트로 매답니다. 적재율 `α`가 `1.0`에 가까워지거나 이를 약간 넘더라도 성능이 완만하게 저하되지만, 조회할 때마다 힙 곳곳에 흩어진 노드의 포인터를 따라가야 하므로(구획 1의 포인터 체이싱) **CPU 캐시 미스와 메모리 할당 오버헤드**가 큽니다.
2. **개방 주소법 (Open Addressing):** 별도의 노드 포인터 없이 **모든 키와 값을 단일 연속 배열 슬롯 안에 직접 구겨 넣습니다**(선형 탐사, 이차 탐사, 현대 C++/Rust 표준인 Swiss Table 등). 버킷 `idx`가 이미 차 있으면 정해진 탐사 규칙(예: 선형 탐사 `(idx + 1) & (M - 1)`)에 따라 인접한 다음 슬롯을 확인해 빈칸에 기록합니다. 인접 슬롯들이 동일한 64바이트 CPU 캐시 라인 안에 들어와 있어 **하드웨어 캐시 히트율이 압도적으로 높습니다**.

**왜 개방 주소법에서는 원소를 그냥 지우면 안 되는가 (`TOMBSTONE` 불변식)**

개방 주소법의 조회(`get`) 불변식은 **"시작 해시 버킷부터 출발해 목표 키를 찾거나, 태초부터 한 번도 쓰인 적 없는 빈 슬롯(`EMPTY`)을 만날 때까지 탐사를 멈추지 않는다"**는 것입니다.

만약 동일 해시값을 갖는 `K1 → K2 → K3`가 연속 슬롯 `4, 5, 6`번에 차례로 밀려 저장된 상태에서 중간의 `K2`(`5`번 슬롯)를 삭제하며 그 자리를 `EMPTY`로 덮어썼다고 가정해 봅니다. 직후 `get(K3)`를 호출하면 `4`번 확인 후 `5`번에서 `EMPTY`를 만나는 순간 "이 해시 사슬에는 `K3`가 없다"고 오판하고 탐색을 조기 종료해 버려, 멀쩡히 살아 있는 `6`번의 `K3`가 영구 실종됩니다.

따라서 개방 주소법의 삭제는 반드시 빈칸(`EMPTY`)과 구별되는 지연 삭제 표식 **`TOMBSTONE`**을 남겨 탐사 사슬(Probe Chain)의 연결 고리를 보존해야 합니다.

- **조회(`get`) 및 삭제(`delete`):** `TOMBSTONE` 슬롯을 만나면 멈추지 않고 건너뛰어 다음 슬롯까지 탐사를 이어갑니다.
- **삽입(`put`):** 탐사 도중 마주친 **첫 번째 `TOMBSTONE` 인덱스**를 기억해 두되, 뒤에 동일한 키가 이미 존재하는지 확인하기 위해 `EMPTY`나 기존 키를 만날 때까지 탐사를 계속한 뒤 중복이 없을 때 기억해 둔 `TOMBSTONE` 슬롯을 재사용해 덮어씁니다.

개방 주소법을 인메모리 엔진에 직접 도입하거나 튜닝할 때는 다음 두 가지 함정을 반드시 방어해야 합니다.

- **고적재율 1차 군집화 (Primary Clustering):** 선형 탐사는 적재율 `α`가 `0.7~0.8`을 넘어서는 순간 연속으로 점유된 슬롯들이 거대한 덩어리로 합쳐져 새 키가 그 덩어리 끝에 달라붙는 군집화가 가속됩니다. 이때 평균 탐사 길이는 `(1 / 2) * (1 + 1 / (1 - α)^2)`에 비례해 비선형적으로 치솟으므로 반드시 적재율 `0.7` 전후에서 여유 있게 확장해야 합니다.
- **Tombstone 누적으로 인한 `O(M)` 전체 순회 퇴화:** 세션 스토어처럼 삽입과 삭제가 대량으로 반복되는 워크로드에서 **살아 있는 활성 원소 수(`size`)만 기준으로 리해싱 여부를 판단하면 대형 장애**가 납니다. 활성 원소는 소수라 `size / M`은 낮게 보이지만 배열의 빈칸(`EMPTY`)이 전멸하고 온통 `TOMBSTONE`으로 뒤덮여 버리면, 존재하지 않는 키를 조회할 때마다 종료 조건인 `EMPTY`를 찾지 못해 배열 전체 크기인 **`O(M)`**을 끝까지 도는 퇴화가 발생합니다. 따라서 리사이징 임계치는 반드시 **`활성 원소 수 + TOMBSTONE 수`(`used`)** 합계를 기준으로 걸어 재해싱 시 `TOMBSTONE`을 일괄 수거해야 합니다.

```python
_EMPTY = object()
_TOMBSTONE = object()


class LinearProbingMap:
    """연속 배열 캐시 지역성을 살리고 used(활성 + Tombstone) 기준으로 퇴화를 막는 개방 주소 해시 맵."""

    def __init__(self, cap: int = 8) -> None:
        if cap <= 0 or (cap & (cap - 1)) != 0:
            raise ValueError("cap must be a power of two")
        self.cap = cap
        self.keys: list[object] = [_EMPTY] * cap
        self.vals: list[int | None] = [None] * cap
        self.size = 0  # 실제 활성 원소 수
        self.used = 0  # size + tombstones (리해싱 판정 기준)

    def put(self, key: str, val: int) -> None:
        # 적재율 0.7 이상(Tombstone 포함) 도달 시 2배 확장 및 Tombstone 일괄 청소
        if (self.used + 1) * 10 >= self.cap * 7:
            self._rehash(self.cap * 2)

        idx = hash(key) & (self.cap - 1)
        first_tomb: int | None = None

        while self.keys[idx] is not _EMPTY:
            if self.keys[idx] is _TOMBSTONE:
                if first_tomb is None:
                    first_tomb = idx
            elif self.keys[idx] == key:
                self.vals[idx] = val
                return
            idx = (idx + 1) & (self.cap - 1)

        target = first_tomb if first_tomb is not None else idx
        if first_tomb is None:
            self.used += 1  # 새 EMPTY 슬롯을 소비했을 때만 used 증가
        self.keys[target] = key
        self.vals[target] = val
        self.size += 1

    def get(self, key: str) -> int | None:
        idx = hash(key) & (self.cap - 1)
        while self.keys[idx] is not _EMPTY:
            if self.keys[idx] is not _TOMBSTONE and self.keys[idx] == key:
                return self.vals[idx]
            idx = (idx + 1) & (self.cap - 1)
        return None

    def delete(self, key: str) -> bool:
        idx = hash(key) & (self.cap - 1)
        while self.keys[idx] is not _EMPTY:
            if self.keys[idx] is not _TOMBSTONE and self.keys[idx] == key:
                self.keys[idx] = _TOMBSTONE
                self.vals[idx] = None
                self.size -= 1  # size만 줄이고 used는 유지해 Tombstone 오염도 추적
                return True
            idx = (idx + 1) & (self.cap - 1)
        return False

    def _rehash(self, new_cap: int) -> None:
        old_k, old_v = self.keys, self.vals
        self.cap = new_cap
        self.keys = [_EMPTY] * new_cap
        self.vals = [None] * new_cap
        self.size = 0
        self.used = 0
        for k, v in zip(old_k, old_v):
            if k is not _EMPTY and k is not _TOMBSTONE and v is not None:
                self.put(str(k), v)
```

---

<a id="hash-flooding-dos-and-siphash"></a>
### `2.8` 결정론적 해시의 역습: Hash Flooding DoS와 시드 해시 방어

앞 절까지의 모든 "기대 `O(1)`" 설명에는 치명적인 숨은 전제가 하나 깔려 있습니다. 바로 **"입력되는 키가 해시 함수의 내부 동작과 무관하게(독립적으로) 들어온다"**는 가정입니다. 만약 외부의 악의적인 클라이언트가 서버의 해시 공식을 미리 알고 의도적으로 충돌하는 키만 골라 보낸다면 해시 테이블은 가장 느린 선형 탐색 배열로 전락합니다.

공격자가 FNV, DJB2, 또는 시드가 고정된 MurmurHash처럼 알고리즘이 공개된 결정론적 비암호화 해시에 대해 오프라인 역산이나 Meet-in-the-Middle 기법을 돌리면, **동일한 버킷 인덱스로 매핑되는 서로 다른 문자열 수만 개**를 손쉽게 뽑아낼 수 있습니다.

이 수만 개의 키를 단일 HTTP 요청의 쿼리 파라미터나 JSON 객체 본문(불과 수백 KB 크기)에 담아 웹 서버로 전송하면, 파서가 키를 하나씩 해시 맵에 삽입할 때마다 기존 충돌 키들과 문자열 동등 비교를 수행하느라 `1 + 2 + ... + N = N(N - 1) / 2`번의 연산이 터집니다. 즉 `N`개 키 파싱 비용이 `O(N)`에서 **`O(N^2)`**으로 폭증해, 초당 몇 건의 가벼운 요청만으로 서버 CPU 코어 전체를 수십 초씩 잠가버리는 **Hash Flooding(HashDoS)** 공격이 성립합니다.

이를 구조적으로 차단하는 불변식은 **해시 함수를 외부에서 예측 불가능한 확률 변수로 만드는 것**입니다.

- **프로세스별 난수 시드 주입 (Keyed Hash):** 현대 언어 런타임(Python, Rust, Go 등)은 프로세스가 기동될 때 OS의 암호학적 난수 생성기(CSPRNG, `/dev/urandom` 등)에서 128비트 비밀 키를 뽑아 **SipHash** 같은 키 기반 의사난수 함수(PRF)의 시드로 주입합니다.
- 공격자가 로컬에서 아무리 충돌 키 세트를 계산해 와도 타깃 서버 메모리에 올라간 비밀 시드를 알 수 없으므로, 서버에 도달한 키들은 다시 모든 버킷으로 균등하게 흩어집니다.

런타임 기본 맵이 안전하다고 안심했다가 실무 아키텍처 계층에서 재발하기 쉬운 두 가지 보안·성능 포인트도 함께 점검해야 합니다.

- **커스텀 라우터·집계기의 무시드 고속 해시 오용:** 로그 수집기, 레이트 리미터(Rate Limiter), 인메모리 캐시 샤딩 계층을 직접 구현하면서 CPU 사이클을 아끼겠다며 외부 사용자 입력(`user_id`, URL 경로, 헤더 키)에 시드 없는 CRC32나 고정 시드 `xxHash`를 그대로 먹여 버킷을 나누는 경우가 흔합니다. 이 경우 공격자가 특정 샤드나 단일 워커 스레드에만 모든 부하를 꽂아 넣는 표적 핫스팟(Hotspot) DoS가 그대로 재현되므로, 신뢰할 수 없는 외부 입력 경계에서는 반드시 비밀 시드가 결합된 해시를 써야 합니다.
- **심층 방어 (파서 상한 + 버킷 트리 승격):** 키드 해시만 믿지 않고 웹 프레임워크와 API 게이트웨이 단에서 **요청당 최대 파라미터 개수 및 JSON 페이로드 크기 상한**을 강제해야 합니다. 또한 분리 연결법을 쓰는 런타임(대표적으로 Java `HashMap`)은 단일 버킷에 매달린 노드 수가 임계치(예: `8`개)를 넘으면 연결 리스트를 비교 기반 균형 이진 탐색 트리(구획 5에서 해부할 Red-Black Tree — 최악 탐색 `O(log N)` 보장)로 즉각 변환(Treeification)해, 설령 전체 충돌이 발생하더라도 전체 파싱 비용 상한을 `O(N^2)`이 아닌 **`O(N log N)`**으로 방어합니다.

```python
import hashlib
import hmac
import os


class SeededBucketRouter:
    """프로세스 기동 시 CSPRNG 비밀 시드를 주입해 외부 충돌 역산을 원천 차단하는 버킷 라우터."""

    def __init__(self, num_buckets: int) -> None:
        if num_buckets <= 0 or (num_buckets & (num_buckets - 1)) != 0:
            raise ValueError("num_buckets must be a power of two")
        self._secret = os.urandom(16)  # 외부 예측이 불가능한 128-bit 비밀 시드
        self._mask = num_buckets - 1

    def bucket_for(self, untrusted_key: str) -> int:
        # 고정 비암호화 해시 대신 비밀 키가 결합된 고속 BLAKE2s 다이제스트로 버킷 산출
        digest = hmac.digest(self._secret, untrusted_key.encode("utf-8"), hashlib.blake2s)
        return int.from_bytes(digest[:8], "little") & self._mask
```

---

<a id="bloom-filter-probabilistic-membership"></a>
### `3.2` 공간을 압축한 존재 판별: 블룸 필터(Bloom Filter)

개방 주소법 해시 테이블조차 충돌 시 "내가 찾던 그 키가 맞는가?"를 최종 확인하려면 **원본 키 자체(`key`)를 메모리에 온전히 저장**해야 합니다. 만약 가입 여부 확인이나 악성 URL 차단, DB에 없는 키 조회 방어를 위해 1억 개의 문자열(평균 64바이트) 집합을 메모리에 띄운다면 해시 테이블 오버헤드를 포함해 최소 8~10GB 이상의 RAM이 소모됩니다.

이때 질문을 살짝 비틀어 봅니다. **"값을 꺼낼 필요 없이 존재 여부만 알면 되고, '없다'고 답할 때만 100% 정확하면 되며, 가끔 없는 키를 '있을 수도 있다'고 하는 소량의 오탐만 감수한다면 원본 키 저장을 아예 없앨 수 있지 않을까?"** 이 트레이드오프로 메모리를 원소당 **단 몇 비트** 수준으로 깎아내는 확률적 자료구조가 **블룸 필터(Bloom Filter)**입니다.

블룸 필터는 길이 `m`인 비트 배열(초기값 전부 `0`)과 서로 독립적인 `k`개의 해시 함수로 구성됩니다.

- **삽입 `add(key)`:** 키를 `k`개 해시 함수에 넣어 나온 `k`개 위치의 비트를 모두 `1`로 켭니다.
- **조회 `might_contain(key)`:** 동일한 `k`개 위치의 비트를 읽어 **단 하나라도 `0`이면 "절대 삽입된 적 없음(100% 부재)"**을 확정 반환하고, `k`개 모두 `1`이면 "존재할 가능성 높음"을 반환합니다.

**1) 비대칭 오류 불변식과 단순 삭제 불가 이유**

한 번 삽입된 원소가 켠 비트들은 절대 꺼지지 않으므로, 실제로 넣은 원소를 없다고 판정하는 **위음성(False Negative)은 수학적으로 0건**입니다. 반면 여러 원소가 삽입되면서 켠 비트들이 우연히 겹쳐, 넣은 적 없는 새 키의 `k`개 비트가 이미 전부 `1`로 채워져 있는 **위양성(False Positive)**은 일정 확률 `p`로 발생합니다.

이 비트 공유 구조 때문에 블룸 필터에서는 **특정 원소의 단순 비트 삭제가 불가능**합니다. 원소 `A`를 지우겠다며 `A`의 `k`개 비트를 `0`으로 내려버리면, 그 비트를 함께 밟고 있던 다른 정상 원소 `B`를 조회할 때 `0`이 읽히면서 "있는 원소를 없다"고 답하는 위음성이 터져 블룸 필터의 존재 이유 자체가 무너집니다.

**2) 용량 산정 수식과 이중 해싱 최적화**

길이 `m` 비트 배열에 `n`개 원소를 `k`개 해시로 넣었을 때 특정 비트가 여전히 `0`으로 남아 있을 확률은 `(1 - 1 / m)^(kn) ≈ e^(-kn/m)`입니다. 따라서 존재하지 않는 키의 `k`개 비트가 전부 `1`일 위양성 확률은 `p ≈ (1 - e^(-kn/m))^k`가 됩니다.

이 식을 `k`에 대해 미분해 위양성률을 최소화하는 최적 해시 함수 개수와 목표 오탐률 `p`를 달성하기 위한 필요 비트 수 `m`을 구하면 다음과 같습니다.

> `k = (m / n) * ln 2,   m = -(n * ln p) / (ln 2)^2 ≈ 1.44 * n * log_2(1 / p)`

예를 들어 **1% 오탐률(`p = 0.01`)**을 원한다면 원본 문자열이 10바이트든 10KB든 상관없이 **원소당 약 `9.6비트`**(`k = 7`개 해시)만 할당하면 됩니다(1억 개 원소 기준 약 115MB로 8GB 해시 셋 대비 98% 이상 메모리 절감). 실무 구현에서는 무거운 해시 함수를 `k`번 따로 호출하는 대신, 1회의 해시 다이제스트를 상·하위 64비트 두 개(`h1`, `h2`)로 쪼갠 뒤 **`pos_i = (h1 + i * h2) % m` 이중 해싱(Double Hashing)**으로 `k`개 인덱스를 `O(k)` 산술 연산만으로 뽑아냅니다.

스토리지 엔진과 캐시 앞단에 블룸 필터를 배치할 때 발생하는 대표적인 운영 이슈와 대안은 다음과 같습니다.

- **예상 원소 수(`n`) 초과 적재와 Cache Penetration 방어 붕괴:** 블룸 필터는 원본 키를 버렸기 때문에 동적 배열이나 해시 테이블처럼 스스로 크기를 2배로 늘려 재해싱할 수 없습니다. 초기 설계치 `n`을 훌쩍 넘겨 원소를 계속 밀어 넣으면 비트 배열 전체가 `1`로 포화되어 위양성률 `p`가 급격히 `100%`에 수렴합니다. 이 상태가 되면 존재하지 않는 키를 걸러주던 필터가 모든 요청에 `True`를 반환해, 악의적인 미존재 키 조회 트래픽이 캐시를 뚫고 뒤쪽 디스크(RocksDB/Cassandra의 SSTable)나 RDBMS를 직접 강타하는 **Cache Penetration 장애**로 직결됩니다.
- **삭제 지원이 필수인 경우의 대안 선택:** 블랙리스트 해제나 TTL 만료처럼 동적 삭제가 반드시 필요하다면 각 슬롯을 1비트 대신 3~4비트 카운터로 확장해 증감하는 **Counting Bloom Filter**(메모리 3~4배 사용)를 쓰거나, 해시 버킷에 짧은 지문(Fingerprint)을 직접 저장해 삭제를 지원하면서도 낮은 오탐률 영역에서 표준 블룸 필터보다 공간 효율이 더 높은 **Cuckoo Filter**를 채택해야 합니다.

```python
import hashlib
import math


class BloomFilter:
    """목표 예상 원소 수와 오탐률로부터 최적 m, k를 산출하고 이중 해싱으로 동작하는 블룸 필터."""

    def __init__(self, expected_items: int, false_positive_rate: float = 0.01) -> None:
        if expected_items <= 0 or not (0.0 < false_positive_rate < 1.0):
            raise ValueError("Invalid capacity or false_positive_rate")
        ln2 = math.log(2.0)
        self.num_bits = max(64, math.ceil(-expected_items * math.log(false_positive_rate) / (ln2 * ln2)))
        self.num_hashes = max(1, round((self.num_bits / expected_items) * ln2))
        self.bits = bytearray((self.num_bits + 7) // 8)

    def _positions(self, key: str) -> list[int]:
        # 단일 SHA-256 다이제스트에서 두 개의 64비트 정수를 추출해 k개 해시 위치를 선형 생성
        digest = hashlib.sha256(key.encode("utf-8")).digest()
        h1 = int.from_bytes(digest[:8], "little")
        h2 = int.from_bytes(digest[8:16], "little") | 1  # 홀수 보장으로 주기 퇴화 방지
        return [(h1 + i * h2) % self.num_bits for i in range(self.num_hashes)]

    def add(self, key: str) -> None:
        for pos in self._positions(key):
            self.bits[pos >> 3] |= 1 << (pos & 7)

    def might_contain(self, key: str) -> bool:
        return all(self.bits[pos >> 3] & (1 << (pos & 7)) for pos in self._positions(key))
```

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **분리 연결법** (Separate Chaining) | 버킷마다 독립 연결 리스트(또는 트리)로 충돌 수용 (기대 **`O(1)`**, 트리 승격 시 최악 `O(log N)`, 노드 포인터 오버헤드 발생) | 적재율 변화에 둔감하나 포인터 추적으로 CPU 캐시 미스가 빈번하고, 단일 버킷 집중 충돌 시 탐색 성능 저하 | 버킷 노드 수가 임계치 초과 시 균형 트리(Red-Black Tree)로 승격해 최악 `O(log N)` 보장 |
| **개방 주소법** (Open Addressing) | 단일 연속 배열 내 탐사 사슬 유지 + 삭제 시 `TOMBSTONE` 마킹 (기대 **`O(1)`**, `α >= 0.8` 시 급증, 포인터 없는 최고 캐시 지역성) | 고적재율 1차 군집화 및 `TOMBSTONE` 누적으로 미존재 키 조회가 `O(M)` 전체 순회로 퇴화 | 적재율 `0.7` 전후에서 확장하고, 리해싱 임계치를 반드시 **`활성 원소 + TOMBSTONE`** 합계로 계산해 `O(M)` 퇴화 차단 |
| **키 기반 시드 해시** (SipHash / HMAC) | 프로세스 기동 시 CSPRNG 난수 시드로 버킷 위치 은닉 (키 길이에 비례 **`O(L)`**, 시드 16바이트 고정) | 무시드·고정 시드 해시 오용 시 외부 충돌 역산으로 Hash Flooding(`O(N^2)` CPU 마비) 및 표적 핫스팟 DoS 유발 | 외부 입력이 유입되는 라우터·파서·집계기에 비밀 시드 해시 적용, 요청 크기·파라미터 수 상한 병행 |
| **블룸 필터** (Bloom Filter) | `k`개 비트 모두 `1`일 때만 후보 통과 (**위음성 0%**, 단순 삭제 불가, 삽입·조회 **`O(k)`**, 1% 오탐 기준 원소당 **~9.6 bit**) | 예상 원소 수(`n`) 초과 적재로 비트 포화 시 오탐률 `100%` 수렴 및 DB/디스크 Cache Penetration 장애 유발 | DB/디스크 앞단 미존재 키 필터링 표준으로 활용하고 정원 초과 포화를 감시하며, 삭제 필요 시 Counting/Cuckoo Filter 전환 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 개방 주소법 해시 테이블에서 원소를 넣고 지우기를 반복해 현재 남은 원소 수가 아주 적은데도 갑자기 조회 성능이 `O(M)`으로 느려졌다면 원인이 무엇인가요?**
>   **A.** 삭제된 슬롯에 남긴 `TOMBSTONE`이 배열 전체의 `EMPTY` 슬롯을 잠식해 미존재 키 조회 시 탐사 종료 조건을 만나지 못하고 전체 버킷을 순회하게 된 것이며, 리해싱 트리거를 활성 원소 수가 아닌 **`활성 원소 + TOMBSTONE` 합계**로 잡아 주기적으로 배열을 재구축해야 해결됩니다.
> * **Q. 블룸 필터가 '있다'고 답했을 때와 '없다'고 답했을 때 시스템은 각각 어떻게 행동해야 하며, 원소 삭제는 어떻게 처리하나요?**
>   **A.** 위음성이 0%이므로 **'없다(`False`)'면 즉시 디스크/DB 조회를 생략해 반환**하고 위양성이 존재하므로 **'있다(`True`)'면 실제 스토리지를 조회해 최종 확인**하며, 여러 원소가 비트를 공유해 단순 0 초기화 시 위음성이 발생하므로 삭제가 필요하면 Counting Bloom Filter나 Cuckoo Filter를 사용해야 합니다.

> **JS/TS 런타임 & 라이브 코딩 방어 노트**
> 1. **동적 해시 테이블로 일반 객체(`{}`) 대신 `Map`/`Set`을 써야 하는 이유:** JS에서 `{}`를 해시 맵 대용으로 쓰면 두 가지 문제가 터집니다. 첫째, 외부 JSON이나 쿼리 키로 `"__proto__"`, `"constructor"`, `"toString"`이 들어올 때 `Object.prototype` 프로퍼티와 충돌해 오동작하거나 **Prototype Pollution** 보안 사고로 이어집니다. 둘째, V8 엔진은 `{}`를 고정 스키마 구조체(Hidden Class / Shape)로 가정하고 인라인 캐싱을 거는데, 런타임에 임의 키를 계속 추가·삭제(`delete obj[k]`)하면 최적화를 포기하고 느린 Dictionary Mode로 강등시킵니다. 동적 키-값 삽입·삭제 워크로드는 처음부터 해시 테이블 전용으로 설계된 `new Map()`과 `new Set()`을 사용하는 것이 정석입니다.
> 2. **V8 `Map`과 Python `dict`의 결정론적 해시 테이블 레이아웃:** 현대 V8의 `Map`과 Python 3.7+의 `dict`는 고전적인 분리 연결법이 아니라, 가벼운 해시 인덱스 배열(`buckets`)과 실제 `[key, value]` 엔트리를 삽입 순서대로 빽빽하게 쌓는 연속 배열(`entries`)을 2단으로 분리한 구조(Close Table 변형)를 씁니다. 이 덕분에 개방 주소법의 **CPU 캐시 지역성**과 **삽입 순서 `O(N)` 순회 보장**을 동시에 챙기지만, 키를 대량 삭제하면 `entries` 배열 내부에 빈 구멍(`TOMBSTONE`)이 남으므로 거대한 `Map`에서 원소 대부분을 `delete`한 뒤 메모리를 즉시 회수해야 한다면 새 `Map` 인스턴스로 살아남은 엔트리만 옮겨 담는 편이 확실합니다.

---

## 구획 3. 단조 결정 탐색과 분할 정복 (`3.6 → 4.6`)

---

<a id="hash-limits-and-call-stack-cost"></a>
### `3.6` [Bridge 3] 해시 조회의 한계와 콜 스택 프레임 비용 모델

구획 2의 해시 테이블과 블룸 필터는 **"정확히 키 `X`가 존재하는가?"(Exact Match)**라는 질문에는 기대 `O(1)`이라는 압도적인 속도로 답합니다. 하지만 해시 함수는 입력의 대소 관계와 순서를 완전히 뒤섞어 파괴하는 장치입니다. 따라서 **"지연 시간이 50ms 이하인 첫 지점은 어디인가?"**, **"주어진 트래픽을 감당할 최소 서버 대수는 몇 대인가?"** 같은 **경계·범위·최적값 탐색**에서는 해시가 제 역할을 하지 못하며, 다시 순서(Order)와 분할(Partition)의 세계로 돌아와야 합니다.

본격적인 분할 탐색에 앞서, 문제를 작은 하위 문제로 쪼개 풀 때 하드웨어에서 실제로 소비되는 **재귀 호출(Recursion)의 메모리·CPU 비용 모델**을 먼저 짚고 넘어가야 합니다.

함수가 자기 자신을 호출할 때마다 스레드의 **콜 스택(Call Stack)** 영역에는 복귀 주소(Return Address), 매개변수, 지역 변수를 담은 **스택 프레임(Stack Frame)**이 차곡차곡 쌓입니다.

* **시간 비용(`T(N)`) vs 공간 비용(재귀 깊이 `D`):** 재귀 알고리즘의 총 실행 시간은 재귀 트리에 생성된 **전체 노드의 작업량 합**에 비례하지만, 동시에 점유하는 콜 스택 메모리는 트리의 전체 크기가 아니라 **루트에서 리프까지 내려가는 단일 최장 경로의 깊이(Height `D`)**에 비례합니다.
* **꼬리 호출 제거(Tail-Call Elimination):** 함수의 마지막 동작이 자기 자신에 대한 단일 재귀 호출뿐이라면, 새 스택 프레임을 쌓을 필요 없이 지역 변수만 갱신하며 `while` 루프로 1:1 치환할 수 있습니다. 이 원리를 적용하면 `O(log N)` 깊이의 단일 갈래 재귀는 공간 `O(1)` 반복문으로 압축되고, 두 갈래 재귀에서도 스택 깊이를 강제로 묶어둘 수 있습니다.

---

<a id="parametric-binary-search-half-open"></a>
### `4.1` 매개변수 탐색과 반열린 구간 이분 탐색(Parametric Binary Search)

작업자 배정 최소 소요 시간 산출이나 클라우드 서버 최소 용량 산정처럼 **"조건을 만족하는 최소(또는 최대) 비용 `X*`를 구하라"**는 최적화 문제는 정답을 단번에 계산하는 닫힌 수식이 없는 경우가 많습니다. 가능한 해 공간의 범위가 `[1, 10^12]`일 때 1부터 차례대로 대입해 보는 선형 탐색은 `10^12`번의 검증이 필요해 실행 자체가 불가능합니다.

이때 질문을 뒤집어 **"임의의 후보 용량 `x`가 주어졌을 때 제한 시간 내에 처리가 가능한가(`feasible(x)`)?"**라는 **Yes/No 결정 문제(Decision Problem)**로 변환하면, 거대한 최적화 문제가 단순한 경계 찾기 문제로 바뀝니다.

**결정 함수의 단조성과 반열린 구간 불변식**

매개변수 탐색이 성립하려면 해 공간 전체에서 결정 함수 `feasible(x)`의 결과가 **`[False, ..., False, True, ..., True]`처럼 단 한 번만 전이되는 단조성(Monotonicity)**을 가져야 합니다. 용량 `x`로 처리가 가능하다면 그보다 큰 용량 `x' > x`로도 당연히 처리가 가능하므로, 중간 값 `mid` 하나만 판정해도 절반의 구간 전체를 논리적 모순 없이 통째로 버릴 수 있습니다. 판정 함수 1회 실행에 `O(N)`이 걸리고 탐색 범위가 `R`일 때 전체 시간 복잡도는 **`O(N log R)`**로 압축됩니다(`R = 10^12`여도 `log_2(10^12) ≈ 40`회 판정으로 종료됩니다).

이분 탐색 구현에서 무한 루프와 인덱스 오차(Off-by-one)가 끊이지 않는 이유는 닫힌 구간 `[lo, hi]`와 반열린 구간 `[lo, hi)`, 내림 중점과 올림 중점을 일관성 없이 섞어 쓰기 때문입니다. **`feasible(x) == True`가 되는 최초의 정수(`lower_bound`)**를 찾을 때는 다음 세 가지 규칙을 한 세트로 고정합니다.

1. **구간 정의 `[lo, hi)`:** 탐색 범위의 시작 `lo`는 포함하고 끝 `hi`는 미포함(정답이 존재하지 않을 때 반환될 상한 바깥 경계 `max_possible + 1`)으로 잡습니다.
2. **오버플로 없는 내림 중점:** `mid = lo + (hi - lo) // 2`로 계산합니다. `lo < hi`인 동안 `mid`는 항상 **`lo <= mid < hi`**를 엄격히 만족합니다.
3. **불변식 보존 갱신:** 루프 불변식을 **"정답 경계는 항상 `[lo, hi)` 내부(또는 `hi` 위치)에 있다"**로 둡니다.
   * `feasible(mid)`가 **`True`**이면 `mid` 자체가 최초의 `True`일 수 있으므로 버리지 않고 상한을 당겨 **`hi = mid`**로 갱신합니다(`mid < hi`였으므로 구간이 반드시 줄어듭니다).
   * `feasible(mid)`가 **`False`**이면 `mid` 이하의 모든 값은 불가능하므로 하한을 밀어 올려 **`lo = mid + 1`**로 갱신합니다(`lo <= mid`였으므로 구간이 반드시 줄어듭니다).

매 반복마다 구간 길이 `hi - lo`가 최소 1 이상 엄격하게 감소하므로 무한 루프가 구조적으로 차단되며, `lo == hi`가 되어 루프가 종료되는 순간의 `lo`가 곧 최초의 `True` 위치가 됩니다.

**프로덕션 장애 시나리오와 트레이드오프**

* **1칸 차이 구간에서의 영구 멈춤 (Infinite Loop):** 반대로 `[True, ..., True, False, ..., False]` 형태에서 마지막 `True`(`upper_bound - 1`)를 찾겠다며 닫힌 구간 `[lo, hi]`에서 `if feasible(mid): lo = mid` 갱신과 내림 나눗셈 `(lo + hi) // 2`를 그대로 결합하면 프로세스가 예외 없이 멈춥니다. 구간이 `lo = 4, hi = 5`(`hi == lo + 1`)로 좁혀졌을 때 `mid`가 계속 `4`(`lo`)로 계산되고, `feasible(4)`가 `True`이면 `lo = 4`가 무한 반복되기 때문입니다. 최댓값 경계 문제 역시 별도 공식을 외우지 말고 `!feasible(x)`로 조건을 뒤집어 최초의 `False` 위치(`upper_bound`)를 반열린 구간 `[lo, hi)`로 찾은 뒤 **`lo - 1`**을 반환하면 단 하나의 템플릿으로 모든 경계 탐색이 통일됩니다.
* **고정밀 부동소수점(Float) 탐색의 가수부 한계:** 실수 도메인 이분 탐색에서 `while hi - lo > 1e-9:` 같은 고정 앱실론(`eps`) 종료 조건만 믿고 돌리면 큰 실수 값(예: `10^10` 이상)에서 장애가 발생합니다. IEEE-754 64비트 부동소수점은 유효숫자(가수부 53비트)가 제한되어 있어 숫자가 클수록 표현 가능한 인접 실수 간격(ULP)이 `1e-9`보다 넓어지며, 결국 `mid`가 `lo`나 `hi`와 비트 단위로 똑같은 값으로 반올림되어 영구 루프에 빠집니다. 따라서 실수 이분 탐색은 반드시 **`for _ in range(80):`처럼 고정 반복 횟수(`80~100`회, 구간이 `2^-80`으로 축소)**로 루프를 묶어야 안전합니다.

```python
from typing import Callable


def binary_search_first_true(lo: int, hi: int, feasible: Callable[[int], bool]) -> int:
    """반열린 구간 [lo, hi)에서 feasible(x) == True인 최소 정수 x 반환 (모두 False면 hi 반환)."""
    while lo < hi:
        mid = lo + (hi - lo) // 2
        if feasible(mid):
            hi = mid  # mid가 정답 후보이므로 보존 (mid < hi 이므로 구간 엄격 감소)
        else:
            lo = mid + 1  # mid 이하는 불가능하므로 배제 (lo <= mid 이므로 구간 엄격 감소)
    return lo


def min_worker_capacity(workloads: list[int], max_shifts: int) -> int:
    """max_shifts 회차 안에 모든 순서대로의 작업을 끝내기 위한 최소 단일 처리 용량 산출."""
    if not workloads or max_shifts <= 0:
        raise ValueError("Invalid workloads or max_shifts")

    def can_finish(cap: int) -> bool:
        shifts_used = 1
        current_load = 0
        for w in workloads:
            if current_load + w > cap:
                shifts_used += 1
                current_load = w
                if shifts_used > max_shifts:
                    return False
            else:
                current_load += w
        return True

    # 최소 하한은 가장 무거운 단일 작업, 반열린 상한 hi는 전체 합 + 1
    lower = max(workloads)
    upper_exclusive = sum(workloads) + 1
    return binary_search_first_true(lower, upper_exclusive, can_finish)


def binary_search_float(lo: float, hi: float, feasible: Callable[[float], bool], steps: int = 80) -> float:
    """부동소수점 가수부 정밀도 무한 루프를 원천 차단하는 고정 횟수 실수 이분 탐색."""
    for _ in range(steps):
        mid = lo + (hi - lo) * 0.5
        if feasible(mid):
            hi = mid
        else:
            lo = mid
    return hi
```

---

<a id="divide-and-conquer-master-theorem"></a>
### `4.6` 분할 정복과 마스터 정리(Divide & Conquer and Master Theorem)

`4.1`의 이분 탐색은 크기 `n` 문제를 절반(`n/2`)으로 쪼갠 뒤 **단 1개의 하위 문제**만 선택해 내려갑니다(`T(n) = 1 * T(n/2) + Θ(1)`). 그러나 정렬이나 대규모 행렬 연산, 공간 분할 인덱스에서는 버린 반대쪽 절반도 함께 처리해야 하므로 하위 문제가 **여러 갈래(`a >= 2`)로 증식**하고 쪼갠 결과를 다시 합치는 병합 비용 `f(n)`이 추가됩니다.

이렇게 분기하는 재귀 알고리즘을 설계할 때마다 재귀 트리를 일일이 전개해 실행 시간을 구하는 대신, 점화식의 형태만으로 병목이 트리의 **루트(분할·병합)**에 있는지 **리프(하위 문제 개수 폭증)**에 있는지 즉시 판별하는 도구가 **마스터 정리(Master Theorem)**입니다.

**리프 증식률 vs 단계별 병합 비용의 줄다리기**

크기 `n`인 문제를 크기 `n/b`(`b > 1`)인 하위 문제 `a`개(`a >= 1`)로 분할하고, 분할 및 결과 병합에 `f(n)`의 비용을 쓰는 점화식 `T(n) = a * T(n/b) + f(n)`을 살펴보겠습니다.

재귀 트리의 높이는 `k = log_b(n)`이며, 바닥(리프 층)에 도달했을 때 생겨나는 최소 단위 하위 문제의 총개수는 **`a^(log_b n) = n^(log_b a)`**개입니다. 마스터 정리는 이 **리프 작업량 기준선 `n^(log_b a)`**과 **루트 단계 작업량 `f(n)`** 중 어느 쪽이 다항식 차수(`ε > 0`)만큼 더 무거운지 비교해 전체 복잡도를 3가지로 확정합니다.

1. **Case 1 — 리프 지배 (`f(n) = O(n^(log_b a - ε))`):** 트리를 내려갈수록 하위 문제 개수가 불어나는 속도가 분할·병합 비용 감소 속도보다 빨라 바닥 리프들의 총합이 전체 시간을 지배합니다. 따라서 **`T(n) = Θ(n^(log_b a))`**가 됩니다(예: Strassen 행렬 곱셈 `T(n) = 7T(n/2) + Θ(n^2) => Θ(n^(log_2 7)) ≈ Θ(n^2.81)`).
2. **Case 2 — 전 계층 균등 분포 (`f(n) = Θ(n^(log_b a))`):** 하위 문제가 늘어나는 비율과 문제 크기가 줄어드는 비율이 정확히 상쇄되어 재귀 트리의 **모든 층이 똑같이 `Θ(n^(log_b a))`의 비용**을 냅니다. 여기에 트리의 층수 `log n`이 곱해져 **`T(n) = Θ(n^(log_b a) log n)`**이 됩니다(예: MergeSort `2T(n/2) + Θ(n) = Θ(n log n)`, 이분 탐색 `1T(n/2) + Θ(1) = Θ(log n)`).
3. **Case 3 — 루트 지배 (`f(n) = Ω(n^(log_b a + ε))` 및 정칙 조건 `a * f(n/b) <= c * f(n)`):** 맨 위 루트 단계에서 수행하는 분할·병합 작업 하나가 아래쪽 모든 하위 계층의 작업량 합을 압도하므로 **`T(n) = Θ(f(n))`**으로 수렴합니다.

> **실전 아키텍처 해석:** 내가 작성한 분할 정복 알고리즘이 느릴 때 Case 1에 해당한다면 병합 로직 `f(n)`을 아무리 튜닝해도 점근 차수는 줄지 않으며 **분기 수 `a` 자체를 줄여야(예: `8`번 곱셈을 `7`번으로 축소)** 차수가 내려갑니다. 반대로 Case 3에 해당한다면 분기 수를 줄일 것이 아니라 **분할·병합 단계 `f(n)`의 루프 병목**을 깎아야 전체 차수가 개선됩니다.

**프로덕션 장애 시나리오와 물리적 한계**

점근 복잡도가 최적인 `Θ(N log N)` 분할 정복 코드도 하드웨어 위에서 그대로 돌리면 다음 두 가지 물리적 한계에 부딪힙니다.

* **소규모 리프 구간의 함수 호출·분기 예측 오버헤드:** 원소 1개(`n = 1`)가 남을 때까지 끝까지 재귀 분할하면 리프 근처의 수많은 초소형 배열(`n <= 32`)을 처리하느라 스택 프레임 생성·해제와 CPU 분기 예측 실패 비용이 실제 원소 비교 비용을 압도합니다. 따라서 프로덕션 정렬기나 수치 라이브러리는 `n <= 32` 같은 임계치(Base-case Cutoff) 이하로 내려가면 재귀를 즉시 멈추고 캐시 친화적인 단순 반복 루프(예: 삽입 정렬)로 전환해 상수 계수를 걷어냅니다.
* **비대칭 분할 시 `O(N)` 콜 스택 오버플로와 작은 파티션 우선 재귀:** MergeSort는 항상 정확히 절반(`n/2`)씩 쪼개지므로 콜 스택 깊이가 `log_2 N`을 넘지 않습니다. 그러나 QuickSort처럼 데이터 값(피벗)을 기준으로 분할하는 알고리즘은 최악의 경우 `1`개와 `N - 1`개로 비대칭 분할이 연속 발생해 **콜 스택 깊이가 `O(N)`으로 치솟으며 `StackOverflow`로 서버 프로세스가 비정상 종료**할 수 있습니다. 이를 구조적으로 차단하는 불변식은 분할 직후 양쪽 파티션 크기를 비교해 **항상 더 작은 쪽 파티션(최대 현재 크기의 절반 이하)에만 재귀 호출을 걸고, 더 큰 쪽 파티션은 `while` 루프 변수(`low`, `high`) 갱신으로 꼬리 호출 제거 처리**하는 것입니다. 이렇게 구현하면 분할이 아무리 극단적으로 쏠려도 매 재귀 프레임마다 데이터 크기가 최소 절반 이하로 줄어들어 **콜 스택 깊이가 어떤 입력에서도 최악 `O(log N)` 이하로 엄격히 보장**됩니다.

```python
import random

_INSERTION_CUTOFF = 16


def _insertion_sort_range(arr: list[int], low: int, high: int) -> None:
    for i in range(low + 1, high + 1):
        key = arr[i]
        j = i - 1
        while j >= low and arr[j] > key:
            arr[j + 1] = arr[j]
            j -= 1
        arr[j + 1] = key


def _partition(arr: list[int], low: int, high: int) -> int:
    pivot_idx = random.randint(low, high)
    arr[pivot_idx], arr[high] = arr[high], arr[pivot_idx]
    pivot = arr[high]
    store = low
    for i in range(low, high):
        if arr[i] < pivot:
            arr[store], arr[i] = arr[i], arr[store]
            store += 1
    arr[store], arr[high] = arr[high], arr[store]
    return store


def bounded_stack_quicksort(arr: list[int], low: int, high: int) -> None:
    """소규모 구간 Cutoff와 작은 파티션 우선 재귀로 최악 콜 스택 깊이를 O(log N)으로 강제한 정렬."""
    while low < high:
        # 1. 리프 구간 함수 호출 오버헤드 제거: 작은 부분 문제는 연속 메모리 삽입 정렬로 마감
        if high - low + 1 <= _INSERTION_CUTOFF:
            _insertion_sort_range(arr, low, high)
            return

        pivot_idx = _partition(arr, low, high)

        # 2. 항상 더 작은 파티션만 재귀 호출하고, 큰 파티션은 while 루프로 꼬리 재귀 제거 -> 스택 O(log N) 보장
        if pivot_idx - low < high - pivot_idx:
            bounded_stack_quicksort(arr, low, pivot_idx - 1)
            low = pivot_idx + 1
        else:
            bounded_stack_quicksort(arr, pivot_idx + 1, high)
            high = pivot_idx - 1
```

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **매개변수 이분 탐색 (`lower_bound`)** | 단조 전이 `[F..F, T..T]` + 반열린 구간 `[lo, hi)` + 내림 중점 (시간 `O(N log R)` — `R`: 해 공간 폭, 공간 `O(1)`) | 닫힌 구간에서 내림 중점과 `lo = mid` 혼용 시 무한 루프, 실수 고정 `eps` 비교 시 ULP 정밀도 한계로 멈춤 | `hi = mid`·`lo = mid + 1` 템플릿 고정, 실수 도메인은 `eps` 대신 고정 `80~100`회 루프 사용 |
| **마스터 정리 (`a * T(n/b) + f(n)`)** | 리프 증식률 `n^(log_b a)`와 분할·병합 비용 `f(n)` 비교: Case 1 `Θ(n^(log_b a))`, Case 2 `Θ(n^(log_b a) log n)`, Case 3 `Θ(f(n))` (재귀 깊이 `O(log_b n)`) | 병목 계층 오판으로 인한 무의미한 최적화(Case 1에서 `f(n)` 튜닝, Case 3에서 분기 수 축소 시도) | Case 1은 하위 분기 수(`a`) 축소, Case 3은 병합 루프(`f(n)`) 튜닝에 엔지니어링 집중 |
| **제한 스택 분할 정복 (Cutoff + Tail Loop)** | `n <= 32` 반복문 전환 + 작은 파티션만 재귀 호출 (기대 시간 `Θ(N log N)`, 최악 콜 스택 `O(log N)`) | 소규모 리프 구간의 호출·분기 예측 오버헤드 누적 및 최악 피벗 편향 입력 시 `O(N)` `StackOverflow` 발생 | Base-case Cutoff 삽입 정렬 전환 및 큰 파티션 `while` 루프 처리로 스택 `O(log N)` 제한 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 이분 탐색 코드를 짤 때 `hi == lo + 1` 경계에서 무한 루프가 도는 현상은 왜 발생하며 어떻게 구조적으로 방지하나요?**
>   **A.** 내림 나눗셈 `mid = lo + (hi - lo) // 2` 환경에서 `lo = mid` 갱신을 섞어 쓰면 `hi == lo + 1`일 때 `mid == lo`가 되어 구간이 줄지 않기 때문이며, 반열린 구간 `[lo, hi)`에서 **`hi = mid`와 `lo = mid + 1`만 사용하도록 고정**하면 매 스텝 구간 길이가 엄격히 감소해 무한 루프가 구조적으로 차단됩니다.
> * **Q. QuickSort가 최악의 경우 `O(N^2)` 시간이 걸리는 것 외에 메모리 관점에서도 서버를 죽일 수 있는 이유가 무엇이고 어떻게 막나요?**
>   **A.** 매번 `1 : N-1`로 편향 분할되면 재귀 호출 스택이 `O(N)`까지 쌓여 스택 오버플로가 터지므로, 분할 후 **항상 크기가 작은 쪽 파티션에만 재귀 호출하고 큰 쪽은 `while` 루프로 처리**해 최악 시간에서도 스택 메모리는 `O(log N)`을 넘지 않게 묶어야 합니다.

> **JS/TS 런타임 & 라이브 코딩 방어 노트**
> 1. **비트 시프트 중점 계산 `(lo + hi) >> 1`의 32비트 정수 절단 버그:** JS 코딩 테스트 풀이에 `const mid = (lo + hi) >> 1`이나 `(lo + hi) | 0`을 관성적으로 쓰는 경우가 많습니다. JS의 `number`는 최대 `2^53 - 1`(약 `9 * 10^15`)까지 정밀하게 담지만, **모든 비트 연산자(`>>`, `>>>`, `|`)는 피연산자를 즉시 32비트 부호 있는 정수(`Int32`, 상한 약 21억 `2,147,483,647`)로 강제 절단**합니다. 따라서 타임스탬프(밀리초)나 누적 합 매개변수 탐색처럼 해 공간이 10억을 넘어서는 순간 `(lo + hi) >> 1`은 음수로 뒤집히며 무한 루프나 오답을 냅니다. JS/TS에서는 반드시 **`lo + Math.floor((hi - lo) / 2)`**를 쓰고, `2^53 - 1`을 넘는 범위는 `BigInt`(`(lo + hi) / 2n`)로 처리해야 합니다.
> 2. **V8 엔진의 꼬리 호출 최적화(TCO) 미지원과 얕은 콜 스택 한계:** ES2015 명세에는 Proper Tail Calls가 포함되었으나 Chrome과 Node.js가 사용하는 **V8 엔진은 꼬리 호출 최적화를 지원하지 않습니다**(Safari의 JavaScriptCore만 지원합니다). 게다가 V8의 기본 콜 스택 한계는 약 `10,000` 프레임 안팎으로 얕아서 편향 재귀가 조금만 깊어져도 즉시 `RangeError: Maximum call stack size exceeded`로 워커가 종료됩니다. 따라서 Node.js 백엔드나 프론트엔드에서 분할 정복·트리 탐색을 구현할 때는 언어 컴파일러의 TCO를 기대하지 말고 본문 코드처럼 직접 `while` 루프나 명시적 배열 스택으로 풀어써야 합니다.

---

## 구획 4. 힙, 정렬의 한계와 선택 (`5.0 → 6.0`)

---

<a id="array-binary-heap-invariants"></a>
### `5.0` [Bridge 4] 배열 기반 완전 이진 트리와 이진 힙(Binary Heap) 불변식

구획 3의 이분 탐색과 분할 정복은 정적 배열이나 일괄 처리에는 강력하지만, 원소가 실시간으로 추가되고 빠지는 와중에 **"현재 가장 작은(또는 가장 큰) 원소 하나를 즉시 꺼내야 하는"** 동적 우선순위 작업에서는 한계를 드러냅니다. 배열을 매번 정렬된 상태로 유지하면 최솟값 조회는 `O(1)`이지만 새 원소를 끼워 넣을 때마다 데이터를 밀어내느라 `O(N)`이 듭니다. 반대로 노드를 포인터로 연결한 트리를 쓰면 구획 1에서 확인했듯 포인터 체이싱으로 인한 CPU 캐시 미스와 메모리 오버헤드가 따라붙습니다.

전체 순서를 완전히 줄 세우는 대신 **'부모와 자식 간의 상하 관계'만 느슨하게 유지하고, 트리 전체를 포인터 없이 연속 배열 하나에 압축**한 자료구조가 **이진 힙(Binary Heap)**입니다. 이진 힙은 이번 구획의 외부 병합 정렬과 스트리밍 Top-K는 물론, 구획 6의 최단 경로(Dijkstra)까지 지탱하는 핵심 엔진입니다.

이진 힙은 마지막 층을 제외한 모든 층이 꽉 차 있고 마지막 층도 왼쪽부터 빈틈없이 채워진 **완전 이진 트리(Complete Binary Tree)** 형태를 유지합니다. 빈 구멍이 없으므로 `left`/`right` 포인터를 저장할 필요 없이 `0`-기반 연속 배열 인덱스 산술만으로 부모와 자식을 `O(1)`에 오갑니다.

* **인덱스 매핑:** 인덱스 `i` 노드의 부모는 `(i - 1) // 2`, 왼쪽 자식은 `2 * i + 1`, 오른쪽 자식은 `2 * i + 2`입니다.
* **최소 힙 순서 불변식(Heap-Order Invariant):** 모든 노드에 대해 항상 `heap[parent] <= heap[child]`가 성립합니다(형제 노드끼리의 대소 관계는 신경 쓰지 않습니다). 따라서 전역 최솟값은 언제나 루트인 **`heap[0]`**에 `O(1)`로 놓여 있습니다.
* **삽입(`heappush`)과 삭제(`heappop`) — `O(log N)`:** 새 원소는 완전 이진 트리 모양을 지키기 위해 배열 맨 끝에 붙인 뒤 부모보다 작으면 위로 끌어올립니다(`sift-up`). 최솟값 `heap[0]`을 꺼낼 때는 배열 맨 끝 원소를 `heap[0]` 자리로 덮어씌운 뒤 두 자식 중 더 작은 쪽과 비교하며 아래로 내려보냅니다(`sift-down`). 완전 이진 트리의 높이는 정확히 `floor(log_2 N)`이므로 두 연산 모두 최악 **`O(log N)`**을 넘지 않습니다.

> **선형 시간 일괄 구축(`heapify`가 `O(N log N)`이 아닌 `O(N)`인 이유):**
> 빈 힙에 원소 `N`개를 하나씩 `heappush`하면 `O(N log N)`이 걸리지만, 이미 주어진 배열에서 리프가 아닌 마지막 내부 노드(`N // 2 - 1`)부터 역순으로 루트(`0`)까지 `sift-down`을 돌리는 **하향식 `heapify`는 정확히 `O(N)`에 끝납니다**. 전체 노드의 절반인 바닥 리프들은 이동 거리가 `0`이고, 루트에 가까운 극소수 노드만 최대 `log N`칸 내려가므로 전체 비용 합이 `Σ_{h=0}^{log N} (N / 2^(h+1)) * O(h) = O(N)`으로 수렴하기 때문입니다.

---

<a id="comparison-sort-lower-bound-timsort-external"></a>
### `5.5` 비교 정렬의 하한 Ω(N log N), TimSort, 그리고 외부 정렬

구획 3(`4.6`)에서 마스터 정리로 확인한 MergeSort와 평균 QuickSort는 모두 `Θ(N log N)`에 수렴합니다. 여기서 두 가지 근본적인 질문이 남습니다. 첫째, 알고리즘을 더 정교하게 짜면 두 원소 비교만으로 `O(N)`에 범용 정렬을 해낼 수 있을까요? 둘째, 정렬해야 할 로그 파일이 100GB인데 컨테이너 RAM이 4GB뿐이라면 어떻게 정렬해야 할까요?

**비교 정렬의 정보이론적 하한 `Ω(N log N)`**

서로 다른 `N`개 원소가 만들어낼 수 있는 가능한 초기 순열의 가짓수는 총 **`N!`개**입니다. 두 원소의 대소를 비교하는 연산(`a < b`) 한 번은 예/아니오 두 갈래로만 분기하므로 남은 순열 후보군을 최대 절반으로만 줄입니다.

모든 `N!`개의 순열을 서로 다른 리프 노드로 구별해 내는 이진 비교 결정 트리(Decision Tree)의 높이를 `h`라 하면, 리프 개수 상한 `2^h`는 반드시 `N!` 이상이어야 합니다. 스털링 근사(`ln(N!) ≈ N ln N - N`)를 적용해 양변에 로그를 취하면 최악 비교 횟수 하한이 도출됩니다.

> `2^h >= N! => h >= log_2(N!) = Θ(N log N)`

즉, 원소 간 대소 비교에만 의존하는 어떤 정렬 알고리즘도 최악의 경우 **`Ω(N log N)` 벽을 넘을 수 없습니다**. 이 벽을 우회해 `O(N + K)` 선형 시간을 달성하는 계수 정렬(Counting Sort)과 기수 정렬(Radix Sort)은 두 원소를 비교하지 않고 **키 값 자체를 배열 인덱스나 버킷 번호로 직접 변환(구획 2의 직접 주소 지정 활용)**하기 때문에 결정 트리 제약 바깥에서 동작합니다.

**인메모리 표준 정렬의 선택: Introsort vs TimSort**

이론적 점근 차수가 같은 `O(N log N)`이라도 메모리 접근 패턴과 안정성(Stability — 동일 키를 가진 원소들의 기존 상대 순서 보존 여부)에 따라 언어 표준 라이브러리의 선택이 갈립니다.

* **QuickSort와 Introsort (C++ `std::sort` 표준):** 추가 배열 할당 없이 제자리(In-place, 구획 3(`4.6`)의 작은 파티션 우선 재귀 시 콜 스택 `O(log N)`)에서 연속 메모리를 순차 스캔하므로 CPU 캐시 히트율이 가장 높습니다. 다만 동일 키의 순서가 뒤섞이는 **불안정 정렬(Unstable)**이며 피벗 선택 실패 시 `O(N^2)`으로 퇴화할 위험이 있어, 실무 표준 라이브러리는 재귀 깊이가 `2 * floor(log_2 N)`을 넘으면 즉시 **HeapSort**로 전환해 최악 `O(N log N)`을 방어하고 소규모 구간에서는 삽입 정렬을 쓰는 **Introsort**를 사용합니다.
* **MergeSort와 TimSort (Python `sort`, Java 객체 정렬, V8 표준):** 순수 MergeSort는 최악 `O(N log N)`과 안정성을 보장하지만 `O(N)` 보조 메모리가 듭니다. 실세계 데이터가 완전히 무작위가 아니라 **이미 부분적으로 정렬된 연속 구간(Natural Run)**을 다수 포함한다는 점에 착안한 **TimSort**는 기존 Run을 탐지(짧으면 이진 삽입 정렬로 확장)한 뒤 스택 불변식에 따라 병합함으로써 **이미 정렬된 입력에서 최선 `O(N)`, 최악 `O(N log N)`, 그리고 안정적인 순서 보존**을 동시에 달성합니다.

**RAM 한계를 돌파하는 외부 정렬(External K-way Merge Sort)**

데이터 크기 `N`이 물리 메모리를 초과할 때는 전체 배열을 메모리에 올릴 수 없으므로 디스크 임의 접근(Random I/O)을 없애고 **순차 읽기/쓰기(Sequential I/O)**만으로 처리해야 합니다.

1. **청크 분할 정렬(Run Generation):** 전체 100GB 데이터를 가용 메모리에 들어가는 크기(예: 512MB)씩 끊어 읽어 인메모리 정렬한 뒤, 정렬된 임시 파일(Sorted Run) `K`개(`K = 200`)로 디스크에 기록합니다.
2. **크기 `K` 최소 힙 병합(K-way Merge):** `K`개 파일 전체를 올리는 대신 각 파일 스트림의 **맨 앞 원소 1개씩만 읽어 크기 `K`인 최소 힙**을 구성합니다. 힙에서 전역 최솟값 `(val, run_id)`를 `heappop`해 출력 버퍼에 적재하고, 방금 값을 꺼낸 `run_id`번 파일에서만 다음 원소 1개를 읽어 힙에 채워 넣습니다. 메모리 공간 **`O(K)`**(입출력 버퍼 포함 상수 메모리)만으로 전체 `N`개 원소를 **`O(N log K)`** 시간에 모두 정렬해 냅니다.

**프로덕션 장애 시나리오와 트레이드오프**

대용량 배치 워커와 다중 조건 UI/백엔드 정렬에서 자주 발생하는 두 가지 사고가 있습니다.

* **스트림 일괄 적재로 인한 컨테이너 OOM Kill:** 4GB 메모리 제한이 걸린 컨테이너에서 대용량 CSV나 로그 파일 전체를 `readlines()`나 단일 리스트로 끌어올려 `sort()`를 호출하면 OS OOM Killer가 프로세스를 강제 종료합니다. 대용량 파이프라인은 반드시 이터레이터(제너레이터) 기반 청크 분할과 `heapq` 스트림 병합으로 메모리 상한을 고정해야 합니다.
* **불안정 정렬로 인한 다중 컬럼 정렬 순서 붕괴:** 주문 내역을 `생성 시각` 순으로 먼저 정렬한 뒤 `주문 상태` 순으로 다시 정렬할 때 불안정 정렬(QuickSort/Introsort)을 쓰면, 같은 주문 상태 안에서 앞서 맞춰둔 생성 시각 순서가 무작위로 깨집니다. 다단계 정렬 파이프라인에서는 반드시 TimSort 같은 **안정 정렬(Stable Sort)**을 쓰거나 복합 비교 키(`(status, created_at)`)를 단일 패스로 묶어야 합니다.

```python
import heapq
from typing import Iterable, Iterator


def external_k_way_merge(sorted_runs: list[Iterable[int]]) -> Iterator[int]:
    """K개의 정렬된 디스크/네트워크 스트림에서 헤드 1개씩만 유지해 O(K) 메모리로 전체 병합."""
    # 튜플 (값, 스트림_ID, 이터레이터) 저장: 값이 같을 때 이터레이터 직접 비교 에러 방지용 run_id 포함
    min_heap: list[tuple[int, int, Iterator[int]]] = []

    for run_id, run in enumerate(sorted_runs):
        it = iter(run)
        first = next(it, None)
        if first is not None:
            heapq.heappush(min_heap, (first, run_id, it))

    while min_heap:
        val, run_id, it = heapq.heappop(min_heap)
        yield val
        nxt = next(it, None)
        if nxt is not None:
            heapq.heappush(min_heap, (nxt, run_id, it))
```

---

<a id="streaming-topk-heap-vs-quickselect"></a>
### `6.0` 전체 정렬의 낭비 제거: 스트리밍 Top-K 최소 힙 vs 3-Way Quickselect

실시간 검색어 상위 100개 집계나 수천만 건의 응답 시간 중 상위 `K`개 이상치(Outlier) 추출에서 `sorted(data, reverse=True)[:k]`처럼 전체 정렬을 호출하는 것은 전형적인 리소스 낭비입니다. 우리가 원하는 것은 상위 `K`개뿐인데, 전혀 궁금하지도 않은 하위 `N - K`개 원소끼리의 정밀한 순서를 정하느라 `O(N log N)`의 CPU와 `O(N)`의 메모리를 태우고 있기 때문입니다.

데이터가 **무한히 흘러 들어오는 스트림(`K << N`)인지**, 아니면 **이미 메모리에 올라와 있는 정적 배열인지**에 따라 최적의 무기가 두 갈래로 나뉩니다.

**무한 스트림(`O(K)` 최소 힙) vs 정적 배열(기대 `O(N)` 3-Way Quickselect)**

1. **무한 스트림 및 `K << N` 환경 — 크기 `K` 최소 힙 (`O(K)` 공간, `O(N log K)` 시간):** 가장 큰 원소 `K`개를 남기려면 직관과 반대로 최대 힙이 아니라 **크기 `K`짜리 최소 힙(Min-Heap)**을 써야 합니다.
   * **문지기(Gatekeeper) 불변식:** 크기 `K` 최소 힙에 현재까지 본 원소 중 상위 `K`개가 들어 있다면, 그중 가장 작은 값(즉 전체 제 `K`번째 큰 값)이 정확히 루트 **`heap[0]`**에 위치합니다.
   * 새 원소 `item`이 들어왔을 때 `item <= heap[0]`이면 상위 `K`위 안에 들 자격이 없으므로 `O(1)` 비교 한 번으로 즉시 버립니다. `item > heap[0]`일 때만 기존 꼴찌(`heap[0]`)를 밀어내고 새 원소를 넣어 `sift-down` 1회(`heapreplace`)로 `O(log K)`에 갱신합니다. 데이터가 10억 건 흘러와도 메모리는 오직 **`O(K)`**만 점유합니다.
2. **인메모리 정적 배열 환경 — 무작위 3-Way Quickselect (`O(1)` 공간, 기대 `O(N)` 시간):** 전체 배열이 이미 메모리에 있고 `K`번째 큰 값(또는 상위 `K`개 집합)을 단번에 뽑아야 한다면 힙의 `log K` 계수조차 걷어낼 수 있습니다. QuickSort는 피벗 분할 후 좌우 **양쪽 파티션 모두**를 재귀 호출해 `O(N log N)`이 되지만, **Quickselect**는 목표 인덱스 `target = N - K`가 속한 **단 한쪽 파티션으로만 진입**하고 반대쪽 파티션은 영구히 버립니다.
   무작위 피벗이 배열을 평균적으로 절반 근처로 쪼개면 탐색 크기가 등비급수로 줄어듭니다.

   > `N + N/2 + N/4 + N/8 + ... <= 2N = O(N)`

   구획 3(`4.6`)의 마스터 정리 관점에서도 하위 분기 `a = 1`(균등 분할 가정 시 `T(n) = T(n/2) + Θ(n)`)인 **Case 3(루트 지배)**에 해당하므로 첫 파티션 스캔 비용 `Θ(N)`이 전체 기대 시간을 결정하며, 루프로 구현 시 추가 공간은 **`O(1)`**입니다.

**프로덕션 장애 시나리오와 트레이드오프**

* **전체 최대 힙 구축 오용으로 인한 OOM:** 상위 `K`개를 뽑겠다며 `N`개 원소 전체에 음수 부호를 붙여 최대 힙으로 `heapify`한 뒤 `K`번 `heappop`하는 코드가 자주 목격됩니다. 시간은 `O(N + K log N)`으로 준수해 보이지만 `N`개 전체를 메모리에 적재해야 하므로 무한 스트림이나 대용량 로그 처리에서 즉시 `O(N)` 메모리 고갈(OOM)을 일으킵니다. 스트리밍 환경은 반드시 크기 `K` 최소 힙으로 상한을 잠가야 합니다.
* **중복 원소 폭탄과 2-Way Quickselect의 `O(N^2)` 퇴화:** Quickselect에서 첫 번째나 마지막 원소를 고정 피벗으로 잡으면 이미 정렬된 배열에서 `O(N^2)`으로 느려집니다. 더 교묘한 함정은 **무작위 피벗을 쓰더라도 모든 원소가 똑같은 값(예: 상태 코드 `200`만 백만 개)인 배열에 일반 2-Way 파티션을 적용할 때**입니다. 같은 값들이 한쪽 파티션으로 몽땅 쏠리면서 매 단계 원소가 1개씩만 줄어 기대 `O(N)` 보장이 깨지고 **`O(N^2)` 최악 지연**이 발생합니다. 따라서 실무 Quickselect는 반드시 **무작위 피벗**과 함께 배열을 `< pivot`, `== pivot`, `> pivot` 세 구간으로 한 번에 가르는 **3-Way 파티션(Dutch National Flag)**을 결합해 중복 원소 구간 전체를 단번에 건너뛰어야 합니다.

```python
import heapq
import random
from typing import Iterable


def top_k_stream(stream: Iterable[int], k: int) -> list[int]:
    """무한 스트림에서 O(K) 메모리와 O(N log K) 시간으로 상위 K개를 추출하는 최소 힙."""
    if k <= 0:
        return []
    min_heap: list[int] = []
    for item in stream:
        if len(min_heap) < k:
            heapq.heappush(min_heap, item)
        elif item > min_heap[0]:
            # pop 후 push를 따로 호출하지 않고 단일 sift-down 1회로 교체
            heapq.heapreplace(min_heap, item)
    return sorted(min_heap, reverse=True)


def quickselect_kth_largest(nums: list[int], k: int) -> int:
    """무작위 피벗 + 3-Way 파티션으로 중복 원소 O(N^2) 퇴화를 차단한 기대 O(N) 선택."""
    if not (1 <= k <= len(nums)):
        raise ValueError("k out of bounds")
    arr = list(nums)
    target = len(arr) - k  # 오름차순 기준 (N - K)번째 인덱스가 K번째 큰 값
    lo, hi = 0, len(arr) - 1

    while lo <= hi:
        pivot = arr[random.randint(lo, hi)]
        # [lo .. lt-1]: < pivot | [lt .. gt]: == pivot | [gt+1 .. hi]: > pivot
        lt, i, gt = lo, lo, hi
        while i <= gt:
            if arr[i] < pivot:
                arr[lt], arr[i] = arr[i], arr[lt]
                lt += 1
                i += 1
            elif arr[i] > pivot:
                arr[gt], arr[i] = arr[i], arr[gt]
                gt -= 1
            else:
                i += 1

        if target < lt:
            hi = lt - 1  # 왼쪽 파티션만 탐색 (오른쪽 영구 폐기)
        elif target > gt:
            lo = gt + 1  # 오른쪽 파티션만 탐색 (왼쪽 영구 폐기)
        else:
            return pivot  # [lt .. gt] 동일 값 구간 안에 target 적중 시 즉시 종료
    raise RuntimeError("Unreachable")
```

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **Introsort (Quick + Heap + Insertion)** | 재귀 깊이 한계 초과 시 HeapSort 전환 (평균·최악 시간 `Θ(N log N)`, 추가 공간 `O(log N)`) | 불안정 정렬 특성으로 다중 컬럼 연속 정렬 시 이전 정렬 순서 붕괴 | 원시 타입 인메모리 최고속 정렬에 활용, 다중 조건 정렬 시 주의 |
| **TimSort (Natural Run + Merge)** | 기존 정렬 구간(Run) 탐지 및 안정 병합 (최선 `O(N)`, 최악 `O(N log N)`, 추가 공간 `O(N)`) | 대용량 입력에서 보조 메모리 `O(N)` 소비 | Python/Java/V8 객체 표준; 부분 정렬된 실무 데이터와 **안정성(순서 보존)** 필수 환경에 사용 |
| **외부 K-way 병합 정렬 (External Sort)** | 청크별 정렬 파일 생성 후 크기 `K` 최소 힙 스트림 병합 (시간 `O(N log K)`, 추가 공간 `O(K)`) | 대용량 파일을 단일 리스트에 일괄 적재해 `sort()` 호출 시 컨테이너 OOM Kill 발생 | 이터레이터 청크 분할 + `K` 크기 최소 힙 병합으로 RAM 초과 파일의 OOM 및 랜덤 디스크 I/O 차단 |
| **스트리밍 Top-K (크기 `K` 최소 힙)** | `heap[0]`이 현재 상위 `K`개 중 최솟값(문지기) 유지 (시간 `O(N log K)`, 추가 공간 `O(K)`) | `N`개 전체 최대 힙 구축(`O(N)` 메모리) 오용 시 무한 스트림에서 OOM 발생 | 무한 스트림 또는 `K << N` 환경에서 크기 `K` 최소 힙으로 메모리 상한 잠금 |
| **3-Way Quickselect (무작위 단방향 분할)** | `<, ==, >` 3분할 후 `target` 포함 단일 구간만 루프 진입 (기대 `O(N)`, 최악 `O(N^2)`, In-place `O(1)`) | 고정 피벗 또는 2-Way 분할 사용 시 정렬 입력·대량 중복 원소에서 `O(N^2)` 지연 | 정적 배열 내 `K`번째 원소/중앙값 고속 추출 시 무작위 피벗 + 3-Way 파티션 결합 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 왜 어떤 비교 기반 정렬 알고리즘도 최악 시간 복잡도를 `O(N log N)` 밑으로 내릴 수 없나요? 기수 정렬(Radix Sort)은 어떻게 `O(N)`이 가능한가요?**
>   **A.** `N!`개의 가능한 순열을 예/아니오 이진 비교 결정 트리의 리프로 모두 구별하려면 트리 높이 `h`가 `2^h >= N! => h = Ω(N log N)`이어야 하기 때문이며, 기수 정렬은 두 원소를 비교하지 않고 자릿수 값을 버킷 배열 인덱스로 직접 매핑해 결정 트리 모델을 우회하므로 선형 시간이 가능합니다.
> * **Q. 실시간 로그에서 가장 큰 값 100개를 뽑을 때 왜 최대 힙이 아니라 최소 힙을 쓰며, Quickselect 대신 힙을 골라야 하는 기준은 무엇인가요?**
>   **A.** 크기 100인 **최소 힙**을 써야 루트(`heap[0]`)가 상위 100개 중 최솟값 문지기가 되어 새 원소 진입 여부를 `O(1)`에 판별하고 `O(log K)`에 교체할 수 있으며, 정적 인메모리 배열에서는 기대 `O(N)`인 Quickselect가 가장 빠르지만 전체 데이터를 메모리에 담을 수 없는 스트림 환경에서는 `O(K)` 메모리만 쓰는 최소 힙이 유일한 해법입니다.

> **JS/TS 런타임 & 라이브 코딩 방어 노트**
> 1. **`Array.prototype.sort()`의 UTF-16 사전순 강제 변환 함정과 V8 TimSort:** JS에서 비교 함수를 생략하고 `[10, 2, 30, 5].sort()`를 호출하면 숫자 크기 순이 아니라 **모든 원소를 문자열로 바꾼 뒤 UTF-16 코드 유닛 사전순으로 정렬해 `[10, 2, 30, 5]`라는 치명적 버그**를 냅니다. 수치 정렬에는 반드시 `arr.sort((a, b) => a - b)`를 명시해야 합니다(단, 문자열 정렬 시 `localeCompare`는 로케일 테이블 조회로 매우 느리므로 단순 ASCII/코드 순 정렬이 목적이면 `(a < b ? -1 : a > b ? 1 : 0)`이 수배 빠릅니다). 한편 ES2019(Node.js 12+)부터 명세 차원에서 `Array.prototype.sort()`의 **안정 정렬(TimSort)**이 강제되었으므로 최신 런타임에서는 다중 조건 안정 정렬을 안심하고 쓸 수 있습니다.
> 2. **표준 힙(PriorityQueue) 부재 대응 — 라이브 코딩용 최소 힙 스켈레톤:** JS/TS 표준 라이브러리에는 `heapq`나 `PriorityQueue`가 없습니다. 코딩 테스트나 Node.js 워커에서 Top-K, 외부 병합, 다음 구획의 Dijkstra를 만났을 때 매번 `arr.sort()`를 루프 안에서 돌리면 `O(N^2 log N)`으로 즉시 시간 초과가 납니다. 노드 클래스를 만들지 말고 1차원 배열 위에 `push`(끝에 넣고 `while (i > 0)` 부모 `(i - 1) >> 1`과 스왑)와 `pop`(맨 끝 원소를 `0`번에 덮어쓰고 `2 * i + 1` 자식과 스왑) 두 메서드만 가진 20줄짜리 `MinHeap` 헬퍼를 손에 익혀 두는 것이 웹 개발자 알고리즘 면접의 필수 기본기입니다.

---

# Part 2. 균형 탐색, 그래프 의존성, 최적화와 계산 한계

## 구획 5. 균형 탐색과 문자열 오토마타 (`6.4 → 7.2`)

---

<a id="bst-degeneration-to-linear"></a>
### `6.4` [Bridge 5] 동적 순서 유지와 이진 탐색 트리(BST)의 O(N) 퇴화

앞선 구획들에서 다룬 자료구조들은 저마다 명확한 빈틈을 하나씩 안고 있습니다.

* **해시 테이블(구획 2):** 단일 키 일치 조회는 기대 `O(1)`이지만 키 순서가 보존되지 않아 범위 조회(`100 <= key <= 500`)나 직전·직후 키 탐색(`floor`, `ceiling`)을 수행하기 어렵습니다.
* **정렬된 연속 배열 + 이분 탐색(구획 3):** 범위 조회와 순위 탐색은 `O(log N)`에 수행하지만, 실시간으로 새 원소가 끼어들거나 삭제될 때마다 연속 메모리를 밀고 당기느라 **`O(N)` 쓰기 병목**이 발생합니다.
* **이진 힙(구획 4):** 동적 삽입·삭제가 `O(log N)`이지만 오직 최솟값(또는 최댓값) 끝단 하나만 보여 줄 뿐 임의 키 탐색이나 정렬 순회를 지원하지 않습니다.

실시간 삽입과 삭제가 쏟아지는 와중에도 **전체 키의 정렬 순서를 상시 유지**해 탐색·삽입·삭제·범위 스캔을 모두 `O(log N)`에 처리하려는 시도가 **이진 탐색 트리(Binary Search Tree, BST)**입니다.

BST는 모든 노드 `u`에 대해 **"왼쪽 서브트리의 모든 키 < u.key < 오른쪽 서브트리의 모든 키"**라는 단순한 순서 불변식을 유지합니다. 이 불변식 덕분에 루트부터 대소를 비교하며 내려가면 이분 탐색처럼 탐색 공간을 잘라낼 수 있고, 중위 순회(In-order Traversal)만으로 전체 원소를 오름차순 열거할 수 있습니다.

그러나 BST의 모든 연산 비용은 원소 수 `N`이 아니라 **트리의 높이 `H`에 비례(`O(H)`)**한다는 치명적인 약점이 있습니다. 무작위 순서로 키가 들어오면 평균 높이가 `O(log N)` 근처에 머물지만, 실무에서 가장 흔한 **자동 증가 ID(Auto-increment PK)나 타임스탬프처럼 이미 정렬된 순서(`1 → 2 → 3 → 4 ...`)로 데이터가 유입되면** 모든 새 노드가 오른쪽 끝 자식으로만 매달립니다. 트리가 단방향 연결 리스트로 완전히 찌그러지면서 높이 `H = N`이 되고, 모든 조회와 삽입이 **`O(N)` 선형 탐색으로 퇴화**하는 편향(Skew) 장애로 이어집니다.

---

<a id="avl-vs-red-black-vs-skiplist"></a>
### `6.8` 자가 균형 탐색 구조: AVL vs Red-Black Tree vs SkipList

어떤 악의적이거나 정렬된 순서로 키가 삽입·삭제되더라도 트리 높이를 강제로 **`O(log N)` 상한 안에 가두는 재균형(Rebalancing) 메커니즘**이 필수적입니다. 이때 높이 불변식을 얼마나 엄격하게 조이느냐, 그리고 포인터 회전을 전역으로 수행할지 국소 확률에 맡길지에 따라 읽기 속도, 쓰기 비용, 멀티스레드 동시성 특성이 세 갈래로 갈립니다.

실무 인메모리 엔진을 양분하는 세 가지 동적 정렬 구조는 서로 다른 균형 불변식을 채택합니다.

* **AVL Tree (엄격한 높이 균형):** 모든 노드에서 왼쪽 서브트리와 오른쪽 서브트리의 높이 차(`Balance Factor`)를 **`{-1, 0, +1}`** 이내로 강제합니다. 트리 높이가 최대 약 `1.44 log2 N` 이하로 빽빽하게 눌려 있어 **순수 읽기 탐색 속도가 세 구조 중 가장 빠릅니다**. 대신 불변식이 너무 엄격해 원소 삭제 시 균형이 깨지면 리프부터 루트까지 **최악 `O(log N)`번의 포인터 회전(Rotation)**이 연쇄 전파됩니다.
* **Red-Black Tree (색상 불변식과 `O(1)` 회전 상한):** 노드에 1비트 색상(Red/Black)을 부여하고 ① 루트와 리프(`NIL`)는 Black, ② Red 노드의 자식은 반드시 Black(연속 Red 금지), ③ 임의 노드에서 리프까지 내려가는 모든 경로의 Black 노드 수(`Black-Height`) 동일이라는 세 규칙을 강제합니다. 최장 경로(Red-Black 교차)가 최단 경로(전부 Black)의 **2배를 넘지 못하므로 높이가 `2 log2(N + 1)` 이하로 보장**됩니다. AVL보다 트리가 미세하게 높아질 수 있는 대신, 균형 복구 대부분이 가벼운 색상 반전(Color Flip)으로 흡수되고 실제 포인터 구조를 뜯어고치는 **회전 횟수가 삽입 시 최대 2회, 삭제 시 최대 3회라는 `O(1)` 상수로 엄격히 제한**되어 Linux 커널(`epoll` 파일 디스크립터 관리, CFS 스케줄러)과 C++ `std::map`의 표준으로 쓰입니다.
* **SkipList (확률적 다층 연결 리스트):** 결정론적 트리 회전이라는 복잡한 규칙을 아예 버리고, 바닥층(`Level 1`)의 정렬된 연결 리스트 위에 동전 던지기 확률 `p`(예: `p = 0.25`)로 상위 레벨 고속도로 포인터를 쌓아 올린 구조입니다. 상위 레벨에서 큼직하게 건너뛰며 내려오므로 전역 재균형 없이도 **평균 탐색·삽입·삭제 `O(log N)`**을 달성하며 Redis `ZSET`(정렬 집합)과 LevelDB/RocksDB의 인메모리 버퍼(`MemTable`) 표준으로 채택되어 있습니다.

프로덕션 환경에서는 이 구조들의 메모리·동시성 한계도 반드시 함께 검토해야 합니다.

* **멀티스레드 동시 쓰기에서의 트리 회전 락 경합(Lock Contention):** 고동시성 인메모리 인덱스에 Red-Black Tree나 AVL Tree를 그대로 올리면 쓰기 처리량이 급락합니다. 리프 근처에 노드 하나를 끼워 넣더라도 트리 회전과 색상 전파가 부모·조부모·삼촌 노드의 포인터를 동시에 뒤흔들기 때문에 넓은 서브트리 범위에 뮤텍스 락을 잡아야 하기 때문입니다. 반면 **SkipList**는 노드 삽입 시 높이가 확률적으로 즉시 결정되고 오직 **삽입 지점 바로 앞뒤 노드의 포인터만 국소적으로 수정**하므로, 원자적 연산인 **CAS(Compare-And-Swap)**만으로 락프리(Lock-free) 동시성 구현이 가능해 멀티코어 쓰기 확장성에서 압도적으로 유리합니다.
* **디스크 스토리지에서의 랜덤 I/O 병목과 B+Tree 전환:** AVL, Red-Black Tree, SkipList는 모두 인메모리 전용 구조입니다. 이 구조들을 디스크 기반 데이터베이스 인덱스에 그대로 쓰면 트리를 한 칸 내려갈 때마다 디스크 곳곳에 흩어진 개별 노드를 읽는 **랜덤 디스크 I/O**가 `log2 N`번 발생해 성능이 마비됩니다. 디스크나 SSD 환경에서는 하나의 노드를 OS/스토리지 페이지 크기(예: 4KB~16KB)에 맞춰 수백 개의 키를 연속 배열로 꽉 채워 담고 높이를 3~4단으로 압축한 다진 균형 트리인 **B+Tree**를 선택해야 합니다.

```python
import random


class _SkipNode:
    __slots__ = ("key", "val", "forward")

    def __init__(self, key: int, val: str, level: int) -> None:
        self.key = key
        self.val = val
        self.forward: list[_SkipNode | None] = [None] * level


class SkipListMap:
    """전역 트리 회전 없이 국소 포인터 갱신만으로 기대 O(log N) 정렬 탐색을 수행하는 SkipList."""

    def __init__(self, max_level: int = 16, p: float = 0.25) -> None:
        self.max_level = max_level
        self.p = p  # Redis ZSET 표준 확률 (평균 포인터 수 1 / (1 - 0.25) = 1.33개)
        self.level = 1
        self.head = _SkipNode(-1, "", max_level)

    def _random_level(self) -> int:
        lvl = 1
        while random.random() < self.p and lvl < self.max_level:
            lvl += 1
        return lvl

    def get(self, key: int) -> str | None:
        curr = self.head
        for i in range(self.level - 1, -1, -1):
            while curr.forward[i] is not None and curr.forward[i].key < key:
                curr = curr.forward[i]  # type: ignore[assignment]
        target = curr.forward[0]
        if target is not None and target.key == key:
            return target.val
        return None

    def put(self, key: int, val: str) -> None:
        # 삽입 지점 직전 노드들을 레벨별로 기록 (전역 회전 없이 이 포인터들만 국소 갱신)
        update: list[_SkipNode] = [self.head] * self.max_level
        curr = self.head
        for i in range(self.level - 1, -1, -1):
            while curr.forward[i] is not None and curr.forward[i].key < key:
                curr = curr.forward[i]  # type: ignore[assignment]
            update[i] = curr

        target = curr.forward[0]
        if target is not None and target.key == key:
            target.val = val
            return

        new_lvl = self._random_level()
        if new_lvl > self.level:
            self.level = new_lvl

        node = _SkipNode(key, val, new_lvl)
        for i in range(new_lvl):
            node.forward[i] = update[i].forward[i]
            update[i].forward[i] = node
```

---

<a id="trie-radix-vs-kmp-failure-function"></a>
### `7.2` 문자열 탐색의 두 축: 접두사 트라이(기수 트리) vs KMP 실패 함수

정수 키와 달리 길이가 `L`인 문자열에서는 비교 연산(`s1 < s2`) 한 번이 `O(1)`이 아니라 최악 `O(L)`입니다. 따라서 백만 개의 단어가 든 Red-Black Tree에서 `"apple"`로 시작하는 자동완성 후보를 찾으면 단계마다 문자열을 재비교하며 `O(L log N)`이 듭니다. 또한 길이가 `N`인 거대한 본문 안에서 길이 `M`인 특정 패턴 문자열을 찾을 때, 정렬 트리는 아무런 도움을 주지 못하며 단순 이중 루프 브루트포스는 매번 끝 글자만 틀리는 반복 입력(`"aaaa...ab"`에서 `"aaaab"` 검색)을 만나면 텍스트 인덱스를 뒤로 물리며 **`O(NM)`**으로 폭주합니다.

**'수많은 단어 사전에 대한 접두사(Prefix) 탐색'**과 **'긴 본문 안에서의 단일/다중 패턴 매칭'**은 문자열의 구조적 중복을 각각 트리와 상태 전이 배열로 치환해 선형 시간에 해결합니다.

1. **다중 접두사 탐색 — 트라이(Trie)와 압축 기수 트리(Radix Tree):** 트라이(Trie)는 키 전체를 노드에 저장하는 대신 **간선 하나가 문자 1개를 나타내도록 쪼개어 공통 접두사를 단일 트리 경로로 공유**합니다. 사전에 단어가 100개 있든 1억 개(`N`) 있든 상관없이, 찾으려는 검색어의 길이 `L`만큼만 위에서 아래로 따라 내려가면 되므로 접두사 매칭과 자동완성 후보 탐색이 사전 크기와 무관한 **`O(L)`**에 끝납니다.
2. **단일 패턴 선형 매칭 — KMP 알고리즘과 `LPS` 실패 함수:** 본문 `text`(길이 `N`)에서 `pattern`(길이 `M`)을 찾을 때 브루트포스가 `O(NM)`으로 느려지는 근본 원인은 `j`번째 글자에서 불일치가 났을 때 **이미 읽었던 본문 포인터 `i`를 다시 뒤로 되감아(`i = start + 1`) 처음부터 재비교**하기 때문입니다. KMP(Knuth-Morris-Pratt) 알고리즘의 불변식은 **"본문 인덱스 `i`는 단 한 번도 뒤로 물러서지 않고 오직 앞으로만 전진한다"**는 것입니다. 불일치가 발생한 시점에 우리는 이미 직전 구간 `pattern[0 .. j-1]`이 본문 끝부분과 정확히 일치했다는 사실을 알고 있습니다. 따라서 패턴 자체에 대해 각 부분 문자열의 **진접두사(자기 자신 제외 앞부분)이면서 동시에 진접미사(뒷부분)가 되는 최대 일치 길이 배열 `LPS`(Longest Proper Prefix which is also Suffix)**를 `O(M)`에 미리 구해 두면, 불일치 시 본문 포인터는 가만히 둔 채 패턴 인덱스만 **`j = lps[j - 1]`**로 미끄러뜨려 이미 검증된 접두사 비교를 통째로 건너뜁니다.

> **구획 1 상각 분석(`1.0`)으로 보는 KMP의 `O(N + M)` 증명:**
> `kmp_search`의 `for i` 루프 안에도 `while j > 0 and ch != pattern[j]: j = lps[j - 1]`이라는 중첩 루프가 들어 있습니다. 퍼텐셜 함수를 현재 일치 길이 **`Phi = j >= 0`**으로 둡니다. 바깥 `for` 루프 한 스텝에서 `j`는 `if ch == pattern[j]: j += 1`을 통해 **최대 `1`만큼만 증가(`Delta Phi <= +1`)**합니다. 반면 안쪽 `while` 루프가 한 번 돌 때마다 `lps[j - 1] < j` 성질에 의해 `j`는 **최소 `1` 이상 엄격하게 감소(`Delta Phi <= -1`)**합니다. 전체 `N`번의 스텝 동안 `j`가 증가한 총량이 최대 `N`이고 `j`는 음수가 될 수 없으므로, 안쪽 `while` 루프가 실행되는 총횟수 역시 전 구간 합산 최대 `N`회를 구조적으로 넘지 못합니다. 따라서 전처리 `O(M)`과 탐색 `O(N)`을 합쳐 어떤 최악의 반복 문자열에서도 정확히 **`O(N + M)`**이 보장됩니다.

실무 문자열 처리에서는 메모리 폭발과 다중 패턴 확장성 함정을 피해야 합니다.

* **유니코드 트라이의 희소 포인터 메모리 폭발과 기수 트리(Radix Tree):** 다국어 유니코드나 URL 문자열 환경에서 표준 트라이 노드가 알파벳 크기만큼 고정 자식 배열(또는 개별 해시 맵)을 들고 있으면, 자식이 1개뿐인 긴 외길 문자열(`"/api/v1/users/profile/settings"`)을 저장할 때도 글자 수만큼 빈 포인터 노드가 줄줄이 생성되어 수백만 단어 적재 시 수 GB의 RAM이 고갈되고 캐시 미스가 속출합니다. 따라서 프로덕션 검색 엔진과 고성능 웹 라우터는 분기가 없는 단일 자식 체인을 하나의 부분 문자열 간선(`"users/profile/"`)으로 압축 병합하는 **기수 트리(Radix Tree / Compact Prefix Tree)**를 사용해 노드 수와 메모리를 극적으로 줄입니다.
* **다중 금칙어 필터링에서 KMP 반복 호출 병목과 Aho-Corasick 전환:** 채팅 서버나 WAF(웹 방화벽)에서 금지어 `10,000`개(`K`)가 본문(길이 `N`)에 포함되어 있는지 검사할 때 단일 KMP를 `10,000`번 따로 돌리면 `O(K * N)`이 되어 실시간 처리가 불가능해집니다. 다중 패턴 매칭에서는 `10,000`개 금지어를 하나의 **트라이**로 묶은 뒤 그 위에 KMP의 실패 링크(Failure Link)를 연결한 **Aho-Corasick 오토마타**를 구축해야 본문을 단 **1회 스캔(`O(N + sum(M_k) + 매칭 수)`)**하는 것만으로 모든 금지어를 동시에 잡아낼 수 있습니다.

```python
def build_lps(pattern: str) -> list[int]:
    """패턴의 각 인덱스까지 진접두사와 진접미사가 일치하는 최대 길이(LPS) 배열을 O(M)에 생성."""
    lps = [0] * len(pattern)
    length = 0  # 직전까지 일치한 접두사 길이 (퍼텐셜 역할)
    i = 1
    while i < len(pattern):
        if pattern[i] == pattern[length]:
            length += 1
            lps[i] = length
            i += 1
        elif length > 0:
            length = lps[length - 1]
        else:
            lps[i] = 0
            i += 1
    return lps


def kmp_search(text: str, pattern: str) -> list[int]:
    """텍스트 포인터 역행 없이 최악 O(N + M) 선형 시간을 보장하는 KMP 패턴 매칭."""
    if not pattern:
        return [0]
    lps = build_lps(pattern)
    matches: list[int] = []
    j = 0  # 패턴 포인터 (퍼텐셜 함수 Phi = j >= 0)

    for i, ch in enumerate(text):  # 텍스트 인덱스 i는 단조 증가만 수행
        while j > 0 and ch != pattern[j]:
            j = lps[j - 1]  # 이미 검증된 접두사 길이로 즉시 점프
        if ch == pattern[j]:
            j += 1
            if j == len(pattern):
                matches.append(i - j + 1)
                j = lps[j - 1]  # 중첩 매칭(예: "aaaa"에서 "aa") 누락 방지
    return matches


class RadixNode:
    """단일 자식 체인을 문자열 라벨 간선으로 압축해 트라이 메모리 병목을 해소하는 기수 트리 노드."""

    __slots__ = ("label", "children", "is_end")

    def __init__(self, label: str = "", is_end: bool = False) -> None:
        self.label = label
        self.children: dict[str, RadixNode] = {}  # 첫 글자 -> 압축된 자식 노드
        self.is_end = is_end


class RadixTree:
    def __init__(self) -> None:
        self.root = RadixNode()

    def insert(self, word: str) -> None:
        curr = self.root
        idx = 0
        while idx < len(word):
            first_ch = word[idx]
            if first_ch not in curr.children:
                curr.children[first_ch] = RadixNode(word[idx:], is_end=True)
                return

            child = curr.children[first_ch]
            # 기존 간선 라벨과 새 문자열의 공통 접두사 길이 산출
            common = 0
            max_len = min(len(child.label), len(word) - idx)
            while common < max_len and child.label[common] == word[idx + common]:
                common += 1

            # 기존 라벨 전체가 일치하면 다음 자식으로 전진
            if common == len(child.label):
                curr = child
                idx += common
            else:
                # 중간에서 갈라지면 기존 간선을 분할(Split)해 메모리 낭비 없이 분기 생성
                split_node = RadixNode(child.label[:common], is_end=False)
                curr.children[first_ch] = split_node
                child.label = child.label[common:]
                split_node.children[child.label[0]] = child

                rem = word[idx + common :]
                if rem:
                    split_node.children[rem[0]] = RadixNode(rem, is_end=True)
                else:
                    split_node.is_end = True
                return
        curr.is_end = True

    def has_prefix(self, prefix: str) -> bool:
        curr = self.root
        idx = 0
        while idx < len(prefix):
            child = curr.children.get(prefix[idx])
            if child is None:
                return False
            rem = prefix[idx:]
            if rem.startswith(child.label):
                curr = child
                idx += len(child.label)
            elif child.label.startswith(rem):
                return True
            else:
                return False
        return True
```

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **AVL Tree** | 모든 노드 좌우 높이 차 `{-1, 0, +1}` 유지, 탐색·갱신 **`O(log N)`** (노드당 포인터 2 + 높이) | 삭제 시 리프에서 루트까지 최대 `log N`번 포인터 회전 연쇄 및 멀티스레드 쓰기 락 경합, 디스크 적용 시 랜덤 I/O 병목 | 쓰기가 드물고 **읽기 지연 최소화**가 최우선인 단일 스레드 인메모리 색인에 채택 (디스크 색인은 B+Tree 사용) |
| **Red-Black Tree** | 연속 Red 금지 + 모든 경로 Black-Height 동일, 탐색·갱신 **`O(log N)`** (삽입 `<= 2`, 삭제 `<= 3` 회전, `O(1)` 상한, 포인터 3 + 1bit 색) | 삽입·삭제 회전 시 부모·조부모·삼촌 포인터 동시 변경으로 멀티스레드 환경에서 넓은 서브트리 락 경합 발생 | 쓰기 회전 상한이 `O(1)`로 묶인 범용 표준(`epoll`, `std::map`); 고동시성 쓰기 워크로드에서는 경합 주의 |
| **SkipList** | 확률 `p` 기반 다층 지름길 연결 리스트, 기대 **`O(log N)`** (노드당 평균 `1 / (1 - p)` 포인터) | 디스크 스토리지에 직접 배치 시 노드 분산으로 랜덤 I/O `log2 N`회 발생 | 전역 회전 없이 국소 포인터만 CAS 수정 가능해 **락프리 동시성** 및 정렬 집합(`ZSET`), 인메모리 `MemTable`에 최적 |
| **트라이 / 기수 트리 (Radix Tree)** | 공통 접두사 경로 공유 + 외길 체인 간선 압축, 문자열 길이 **`O(L)`** (사전 크기 `N` 무관) | 표준 트라이에 유니코드/긴 URL 적재 시 희소 포인터 노드로 수 GB RAM 고갈 및 캐시 미스 속출 | 자동완성, IP 라우팅(LPM), HTTP URL 라우터에 기수 트리 표준 채택; 다중 패턴 매칭은 Aho-Corasick 결합 |
| **KMP 패턴 매칭** | `LPS` 배열로 텍스트 포인터 역행을 구조적으로 차단, 전처리 `O(M)` + 탐색 **`O(N)`**, 공간 `O(M)` | 다중 금칙어 `K`개에 KMP를 각각 반복 호출하면 `O(K * N)`으로 실시간 필터링 병목 발생 | 반복 패턴 최악 입력에서 브루트포스 `O(NM)` 퇴화를 막는 결정론적 선형 매칭에 사용; 다중 패턴은 Aho-Corasick으로 전환 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. AVL 트리가 Red-Black 트리보다 높이가 더 낮아 탐색이 빠른데, 왜 Linux 커널이나 표준 라이브러리의 맵은 Red-Black 트리를 쓰고 Redis나 RocksDB는 SkipList를 쓰나요?**
>   **A.** Red-Black 트리는 높이 상한을 `2 log2(N + 1)`로 살짝 완화하는 대신 삭제 시 `O(log N)`번 회전하는 AVL과 달리 **회전 횟수를 최대 3회(`O(1)`)로 제한해 빈번한 삽입·삭제 균형이 우수**하며, 멀티스레드 쓰기나 범위 순회가 잦은 엔진은 트리 회전으로 인한 넓은 서브트리 락 경합을 피하기 위해 **국소 포인터만 CAS로 연결하는 SkipList**를 채택합니다.
> * **Q. KMP 알고리즘이 불일치 발생 시 정답 후보를 놓치지 않으면서 텍스트 포인터를 단 한 번도 되돌리지 않을 수 있는 근거는 무엇인가요?**
>   **A.** 불일치 직전까지 일치했던 부분 문자열 `pattern[0..j-1]`의 최대 진접두사-진접미사 길이(`LPS[j-1]`)만큼만 패턴을 밀면 그보다 짧은 이동에서는 접두사가 맞지 않음이 이미 보장되고, 퍼텐셜 `j`가 전체 탐색 동안 최대 `N`번만 증가하므로 중첩 `while`문까지 합쳐 정확히 `O(N + M)`에 완료됩니다.

> **JS/TS 런타임 & 라이브 코딩 방어 노트**
> 1. **HTTP 프레임워크 라우터 병목 (Express 선형 정규식 vs Fastify 기수 트리)과 표준 정렬 트리 부재:** Express(및 기본 Express 어댑터 위에서 도는 NestJS)는 등록된 라우트 수백 개를 배열로 들고 위에서부터 차례대로 정규식을 대조하는 `O(R * L)` 선형 탐색을 수행해 엔드포인트가 늘어날수록 라우팅 오버헤드가 커집니다. 반면 Fastify(`find-my-way` 어댑터)는 본문의 **기수 트리(Radix Tree)**로 모든 URL 경로를 압축 인덱싱해 라우트가 수천 개여도 URL 길이 `O(L)` 만에 핸들러를 찾습니다. 또한 JS/TS 표준 라이브러리에는 Red-Black Tree 기반의 `TreeMap`이 없으므로(`Map`은 키 정렬이 아닌 삽입 순서만 보존), 라이브 코딩에서 동적 순서 통계가 필요하면 입력 키들을 먼저 모은 뒤 중복 제거 정렬 배열 + 이분 탐색(좌표 압축)으로 우회할 수 있는지부터 먼저 점검하는 것이 실전 팁입니다.
> 2. **정규표현식 백트래킹(`ReDoS`)으로 인한 Node.js 이벤트 루프 마비와 선형 오토마타:** V8의 단순 문자열 검색 `str.includes(pat)` / `str.indexOf(pat)`는 내부적으로 최적화된 선형/준선형 알고리즘을 써서 안전하지만, 이메일·로그 검증용 `RegExp`에 중첩 수량자(예: `/(a+)+$/`)를 쓰면 V8의 기본 백트래킹 NFA 엔진이 브루트포스보다 훨씬 치명적인 **`O(2^N)` 지수 시간 역행(Catastrophic Backtracking)**에 빠져 악의적 문자열 수십 글자 한 건에 단일 스레드 이벤트 루프 전체가 수십 초간 멈춥니다(ReDoS 장애). 사용자 입력을 받는 복잡한 패턴 매칭에는 KMP/유한 오토마타 원리처럼 텍스트 포인터 역행 없이 무조건 `O(N)` 선형 시간을 보장하는 `google/re2` 바인딩(`node-re2`)을 쓰거나 다중 키워드는 Aho-Corasick으로 처리해야 합니다.

---

## 구획 6. 그래프 의존성과 최단 경로 (`7.6 → 8.8`)

---

<a id="adjacency-list-and-graph-traversal"></a>
### `7.6` [Bridge 6] 트리에서 일반 그래프로: 인접 리스트와 기본 탐색 O(V + E)

구획 5에서 다룬 트리는 계층적 포함 관계를 표현하기에 이상적이지만, 현실의 시스템 연결망을 담기에는 엄격한 제약에 묶여 있습니다. 트리는 정점 `V`개에 대해 간선이 정확히 `V - 1`개뿐이고, 모든 노드가 단 하나의 부모만 가지며, 순환(Cycle)이 존재하지 않습니다.

반면 마이크로서비스 간 RPC 호출망, 빌드 시스템의 패키지 의존성, 네트워크 라우팅 토폴로지에서는 두 경로가 하나로 합쳐지는 다이아몬드 합류(`A → B → D`, `A → C → D`)가 일상적으로 일어나고 잘못된 설정으로 인한 순환 참조(`A → B → C → A`)도 수시로 유입됩니다. 이처럼 임의의 정점 집합 `V`와 간선 집합 `E`의 관계를 일반화한 모델이 **그래프 `G = (V, E)`**입니다.

그래프를 메모리에 올릴 때는 인접 행렬(`O(V^2)`)의 메모리 폭발을 피하고 인접 리스트(`O(V + E)`)를 선택하는 것이 기본 원칙입니다.

* **인접 행렬(Adjacency Matrix):** `V x V` 2차원 배열 `mat[u][v]`에 간선 유무나 가중치를 기록합니다. 두 정점의 연결 여부를 `O(1)`에 확인하지만 간선 개수와 무관하게 무조건 **`O(V^2)` 공간**을 점유합니다. 정점이 `V = 100,000`개이고 정점당 평균 연결 간선이 5개뿐인 희소 그래프(Sparse Graph — 실무 데이터의 99%가 여기에 해당)에서도 `10^10`개 셀(수십 GB RAM)을 요구해 생성 즉시 OOM이 발생합니다.
* **인접 리스트(Adjacency List):** 크기 `V`인 배열의 각 슬롯 `adj[u]`마다 실제 연결된 이웃 정점들의 동적 배열만 매답니다. 실제 존재하는 간선만큼만 메모리를 쓰므로 공간 복잡도가 **`O(V + E)`**로 압축되며, 특정 정점 `u`에서 나가는 간선들을 순회할 때도 구획 1의 연속 배열 캐시 지역성을 그대로 누립니다.

무가중치 그래프의 기본 탐색인 BFS와 DFS 역시 `O(V + E)` 기반선을 따릅니다. 트리를 순회할 때는 아래로만 내려가면 되지만, 일반 그래프에서는 이미 거친 정점을 다시 밟아 무한 루프에 빠지지 않도록 **방문 상태(`visited`) 불변식**을 반드시 함께 유지해야 합니다.

* **너비 우선 탐색(BFS):** 구획 1의 **데크(`deque`)**를 큐로 사용해 시작점으로부터 간선 개수(Hop)가 `1`인 정점들, `2`인 정점들을 동심원 물결처럼 차례대로 방문합니다. 모든 간선의 비용이 동일할 때 시작점으로부터의 **최소 홉 최단 거리**를 `O(V + E)`에 보장합니다.
* **깊이 우선 탐색(DFS):** 구획 3의 **콜 스택(또는 명시적 배열 스택)**을 이용해 갈 수 있는 끝까지 파고든 뒤 막히면 직전 분기점으로 되돌아옵니다(Backtracking). 경로 추적과 조상-자손 관계 판별의 뼈대가 되며 시간 복잡도는 동일하게 `O(V + E)`입니다.

---

<a id="union-find-path-compression-and-rank"></a>
### `8.0` 동적 연결성 판별: 서로소 집합(Union-Find)의 경로 압축과 랭크 합치기

네트워크 회선이 실시간으로 하나씩 개통되거나 클러스터 노드가 동적으로 묶이는 환경에서는 **"현재 노드 `A`와 노드 `B`가 직간접적으로 같은 망(연결 요소)에 속해 있는가?"**를 수시로 판정해야 합니다.

간선이 추가될 때마다 `7.6`의 BFS나 DFS를 돌리면 질의 한 번에 `O(V + E)`가 소모되어 백만 건의 연결·조회 스트림을 감당할 수 없습니다. 경로 자체를 구할 필요 없이 **'어느 집합에 속하는가(`find`)'**와 **'두 집합을 하나로 합친다(`union`)'**라는 두 연산에만 집중해 비용을 사실상 상수 시간인 **`O(alpha(N))`**으로 극한 압축한 자료구조가 **서로소 집합(Disjoint Set / Union-Find)**입니다.

각 원소가 자기 부모 인덱스를 가리키는 1차원 정수 배열 `parent` 하나로 숲(Forest)을 표현하며, 자기 자신이 곧 부모인 노드(`parent[r] == r`)가 해당 집합 전체를 대표하는 **루트(대표자)**가 됩니다. 두 원소의 루트가 같으면 같은 집합입니다.

문제는 아무 규칙 없이 `parent[ra] = rb`로 합치면 구획 5의 편향 이진 탐색 트리처럼 트리가 일렬 사슬로 길어져 `find`가 **`O(N)`**으로 느려진다는 점입니다. 이를 두 가지 상호 보완 불변식으로 해결합니다.

* **랭크 합치기(Union by Rank):** 각 루트마다 트리 높이의 상한선인 `rank`(또는 집합 원소 수 `size`)를 기록하고, 두 집합을 합칠 때 **항상 `rank`가 작은 트리를 `rank`가 큰 트리의 루트 밑에 자식으로 붙입니다**(`rank`가 서로 같을 때만 새 루트의 `rank`가 `1` 증가합니다). 높이가 `h`인 트리가 만들어지려면 최소 `2^h`개의 노드가 합쳐져야 하므로 경로 압축이 없어도 모든 트리의 높이가 **`O(log N)` 이하**로 묶입니다.
* **경로 압축(Path Compression):** `find(x)`를 호출해 루트 `root`를 찾아 올라간 뒤, **방금 거쳐 온 경로 위의 모든 중간 노드들의 `parent`를 `root`로 직접 고쳐 연결**합니다. 한 번 탐색된 경로가 납작한 부채꼴(Star) 형태로 짜부러지므로 다음 조회부터는 단 한 번의 배열 참조로 루트에 직행합니다.

이 두 기법을 결합하면 `M`회 연속 연산의 상각 복잡도는 **`O(alpha(N))`**이 됩니다. 여기서 `alpha(N)`은 역 아커만 함수(Inverse Ackermann Function)로, 우주의 모든 원자 수를 넣어도 `4`를 넘지 않는 사실상의 상수(`O(1)`)입니다. 비용이 낮은 간선부터 정렬해 사이클을 만들지 않는 간선만 골라 담는 **Kruskal 최소 신장 트리(MST)** 알고리즘이 간선 정렬 이후 거의 선형 시간에 끝나는 비결이 바로 이 구조입니다.

프로덕션 적용 시에는 재귀 깊이와 삭제 연산의 제약을 반드시 경계해야 합니다.

* **재귀 `find`의 콜 스택 오버플로와 2-패스 반복문 방어:** 경로 압축을 간결하게 짠다며 `parent[x] = find(parent[x])` 형태의 재귀 함수를 쓰면, 외부 데이터로 초기 편향 체인이 길게 형성된 경우 첫 `find` 호출에서 콜 스택 한계를 넘겨 프로세스가 죽을 수 있습니다. 또한 경로 압축만 믿고 랭크 합치기를 빼먹으면 특정 병합 순서에서 `O(log N)` 높이가 반복 재형성되므로, 실무 구현은 반드시 **랭크 합치기와 2-패스 `while` 반복문 기반 경로 압축**을 세트로 묶어야 합니다.
* **간선 삭제(분리) 불가 한계와 오프라인 롤백 설계:** Union-Find는 집합을 합치는 단방향 연산만 상각 `O(alpha(N))`에 지원할 뿐, **한 번 합친 간선을 끊어 집합을 다시 쪼개는 삭제 연산은 구조적으로 지원되지 않습니다**. 경로 압축이 원래 누가 누구를 거쳐 연결되었는지에 대한 트리 이력을 완전히 덮어써 파괴하기 때문입니다. 시점별 상태 복구(Undo/Rollback)가 필요한 오프라인 쿼리 엔진에서는 **의도적으로 경로 압축을 제거**하고 `rank` 합치기만으로 높이를 `O(log N)`으로 유지하면서, 변경된 `(노드, 이전 부모, 이전 랭크)` 기록을 스택에 쌓아 역순으로 되돌리는 **`O(log N)` 롤백 Union-Find**를 구현해야 합니다.

```python
class DisjointSet:
    """2-패스 반복문 경로 압축과 랭크 합치기로 스택 오버플로 없이 상각 O(alpha(N))을 보장하는 Union-Find."""

    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.rank = [0] * n
        self.components = n

    def find(self, x: int) -> int:
        # 1패스: 루트 정점 탐색
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        # 2패스: 거쳐온 모든 노드를 루트에 직결 (재귀 호출 스택 없는 경로 압축)
        while self.parent[x] != root:
            nxt = self.parent[x]
            self.parent[x] = root
            x = nxt
        return root

    def union(self, a: int, b: int) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False  # 이미 같은 연결 요소 (이 간선을 추가하면 무방향 사이클 형성)
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        self.components -= 1
        return True


def kruskal_mst_cost(num_vertices: int, edges: list[tuple[int, int, int]]) -> int:
    """간선 가중치 오름차순 정렬 후 Union-Find로 사이클 없는 최소 신장 트리 비용 산출."""
    dsu = DisjointSet(num_vertices)
    total_cost = 0
    for u, v, weight in sorted(edges, key=lambda e: e[2]):
        if dsu.union(u, v):
            total_cost += weight
            if dsu.components == 1:
                return total_cost
    if dsu.components > 1:
        raise ValueError("Graph is disconnected; spanning tree does not exist")
    return total_cost
```

---

<a id="dag-cycle-detection-kahn-vs-dfs"></a>
### `8.4` 방향 그래프 의존성과 순환 탐지: Kahn 진입차수 vs 3색 DFS

Union-Find는 간선에 방향이 없는 대칭 관계(`A — B`) 전용입니다. 패키지 설치 순서, DB 스키마 마이그레이션, CI/CD 파이프라인처럼 **`u`가 끝나야만 `v`를 시작할 수 있는 방향 의존성(`u → v`)**에서는 Union-Find를 쓰면 정상적인 다이아몬드 의존성(`A → B → D`, `A → C → D`)조차 사이클로 오판합니다.

모든 선행 작업이 후행 작업보다 앞에 오도록 일렬(또는 병렬 계층)로 줄 세우는 **위상 정렬(Topological Sort)**은 오직 순환이 없는 **방향 비순환 그래프(DAG, Directed Acyclic Graph)**에서만 성립합니다. 따라서 실무 의존성 해석기는 위상 순서 산출과 **순환 참조(Cycle) 격리**를 동시에 수행해야 하며, 이를 구현하는 두 알고리즘은 불변식과 활용처가 명확히 다릅니다.

1. **Kahn 알고리즘 — 진입차수(`in_degree == 0`) 큐 소거:** DAG에는 선행 조건이 하나도 없는 시작 정점(`in_degree == 0`)이 반드시 최소 1개 이상 존재합니다.
   * 진입차수가 `0`인 정점들을 모두 큐에 넣고 꺼내면서 그 정점에서 나가는 간선들을 지워 이웃들의 `in_degree`를 `1`씩 깎습니다. 새롭게 `in_degree == 0`이 된 정점을 연쇄적으로 큐에 넣으면 정확히 **`O(V + E)`** 시간에 위상 순서가 완성됩니다.
   * **사이클 판정 불변식:** 순환 고리(`B → C → B`)에 묶인 정점들과 그 하류 정점들은 서로가 서로의 선행 완료를 기다리므로 진입차수가 영원히 `0`이 되지 못해 큐에 들어갈 수 없습니다. 따라서 큐가 비어 루프가 끝났을 때 **꺼낸 정점 총수(`visited_count`)가 전체 정점 수(`|V|`)보다 작다면 그래프 어딘가에 사이클이 존재함이 수학적으로 확정됩니다**.
   * 또한 큐에 동시에 들어 있는 정점들을 회차(Wave) 단위로 묶어 꺼내면 상호 의존성이 전혀 없어 **워커 스레드 풀에 동시에 던져 병렬 실행할 수 있는 계층(`levels`)**이 그대로 추출됩니다.
2. **3색 DFS — 호출 스택 조상(`GRAY`) 역방향 간선 포착:** DFS로 방향 사이클을 잡으려면 정점의 상태를 단순 방문 유무 2가지가 아니라 **3가지 색상**으로 엄격히 분리해야 합니다.
   * `0 (WHITE)`: 아직 한 번도 방문하지 않은 정점입니다.
   * `1 (GRAY)`: **현재 탐색 경로(호출 스택) 위에 살아 있는 미완료 조상 정점**입니다.
   * `2 (BLACK)`: 자신과 모든 하위 자손 정점 탐색을 마치고 호출 스택에서 완전히 빠져나간 완료 정점입니다.
   * 탐색 도중 이미 완료된 `BLACK` 정점으로 향하는 간선(교차·순방향 간선)을 만나는 것은 다이아몬드 합류일 뿐 사이클이 아닙니다. 오직 **현재 내 상위 호출 스택에 걸려 있는 `GRAY` 정점으로 되돌아가는 역방향 간선(Back Edge)을 마주치는 순간** 순환 경로(`GRAY 조상 → ... → 현재 정점 → GRAY 조상`)가 확정되며, 부모 포인터를 따라가면 **어떤 모듈들이 순환 참조를 일으켰는지 정확한 에러 경로를 즉시 복원**할 수 있습니다.

실무 의존성 스케줄러를 구현할 때는 두 가지 함정을 주의해야 합니다.

* **단일 `visited` 불리언 사용으로 인한 다이아몬드 DAG 오탐 버그:** 무방향 그래프 습관대로 `visited: set[int]` 하나만 두고 "이미 방문한 노드를 다시 만나면 사이클이다"라고 짜면 프로덕션에서 대형 오탐 사고가 납니다. 공통 유틸리티 모듈 `D`를 두 서비스 `B`, `C`가 함께 참조하는 지극히 정상적인 다이아몬드 구조(`A → B → D`, `A → C → D`)에서 `B` 탐색 후 `D`가 `visited`에 남는데, 이어진 `C` 탐색이 `D`를 보는 순간 순환 참조 예외를 던져 빌드를 멈추기 때문입니다. 방향 그래프에서는 반드시 `GRAY`(탐색 중)와 `BLACK`(탐색 완료)을 분리해야 합니다.
* **깊은 의존성 체인의 콜 스택 오버플로:** 수만 개의 태스크가 직렬로 이어진 마이그레이션이나 빌드 그래프에 재귀 3색 DFS를 그대로 돌리면 구획 3에서 짚었듯 런타임 콜 스택 한계를 뚫고 크래시가 납니다. 따라서 일반 스케줄링 실행기는 **반복문 기반 Kahn 알고리즘**을 주력으로 써서 스택 오버플로를 구조적으로 배제하고 병렬 실행 배치까지 얻는 편이 안전하며, 에러 리포팅을 위해 구체적인 순환 고리 경로 문자열이 필요할 때만 실패 잔여 정점들에 대해 반복 스택 기반 3색 추적을 돌리는 하이브리드 설계가 이상적입니다.

```python
from collections import deque


def kahn_topological_levels(num_nodes: int, edges: list[tuple[int, int]]) -> list[list[int]]:
    """반복문 기반 Kahn 알고리즘으로 사이클을 검증하고 동시 병렬 실행 가능한 계층(Level) 목록을 반환."""
    adj: list[list[int]] = [[] for _ in range(num_nodes)]
    in_deg = [0] * num_nodes
    for u, v in edges:
        adj[u].append(v)
        in_deg[v] += 1

    queue = deque(i for i, d in enumerate(in_deg) if d == 0)
    levels: list[list[int]] = []
    visited_count = 0

    while queue:
        # 현재 큐에 담긴 정점들은 서로 의존성이 없어 병렬 워커에서 동시 실행 가능
        batch = [queue.popleft() for _ in range(len(queue))]
        visited_count += len(batch)
        levels.append(batch)
        for u in batch:
            for v in adj[u]:
                in_deg[v] -= 1
                if in_deg[v] == 0:
                    queue.append(v)

    if visited_count != num_nodes:
        raise ValueError("Cycle detected in dependency graph")
    return levels


def find_directed_cycle_3color(num_nodes: int, edges: list[tuple[int, int]]) -> list[int] | None:
    """3색 상태(WHITE=0, GRAY=1, BLACK=2)와 명시적 스택으로 콜 스택 폭발 없이 정확한 순환 경로를 추출."""
    adj: list[list[int]] = [[] for _ in range(num_nodes)]
    for u, v in edges:
        adj[u].append(v)

    color = [0] * num_nodes  # 0: WHITE, 1: GRAY(활성 조상), 2: BLACK(완료)
    parent = [-1] * num_nodes

    for start in range(num_nodes):
        if color[start] != 0:
            continue
        # 명시적 스택: (정점, 다음 탐색할 이웃 인덱스)
        stack: list[tuple[int, int]] = [(start, 0)]
        color[start] = 1

        while stack:
            u, idx = stack[-1]
            if idx < len(adj[u]):
                stack[-1] = (u, idx + 1)
                v = adj[u][idx]
                if color[v] == 1:  # GRAY 조상 재방문(Back Edge) -> 사이클 경로 복원
                    cycle = [v, u]
                    curr = u
                    while curr != v:
                        curr = parent[curr]
                        cycle.append(curr)
                    cycle.reverse()
                    return cycle
                if color[v] == 0:
                    parent[v] = u
                    color[v] = 1
                    stack.append((v, 0))
            else:
                color[u] = 2  # 모든 하위 경로 검증 완료 -> BLACK 전환
                stack.pop()
    return None
```

---

<a id="shortest-path-dijkstra-vs-bellman-ford"></a>
### `8.8` 가중치 최단 경로와 완화: Dijkstra 불변식 vs Bellman-Ford

`7.6`의 BFS는 모든 간선의 통과 비용이 `1`로 같을 때만 최단 경로를 보장합니다. 간선마다 네트워크 지연 시간(ms), 도로 통행료, 환율 로그 변환값 같은 서로 다른 가중치 `w(u, v)`가 붙으면 간선 개수가 3개인 우회로(`1 + 1 + 1 = 3`)가 직통 간선 1개(`10`)보다 훨씬 빠를 수 있습니다.

가중치 최단 경로 알고리즘들은 시작점 `src`로부터 각 정점까지의 현재 최단 거리 상한 추정치 `dist[v]`를 유지하며, 간선 `(u, v, w)`를 지나는 것이 기존 값보다 짧을 때 `dist[v] = min(dist[v], dist[u] + w)`로 조이는 **간선 완화(Edge Relaxation)**를 수행합니다. 이때 **간선에 음수 가중치가 단 하나라도 존재할 수 있는가**에 따라 비음수 단조 확정 모델과 `|V| - 1`회 전역 완화 모델로 선택이 완전히 갈립니다.

1. **Dijkstra 알고리즘과 비음수 단조성 불변식 (`w(u, v) >= 0`):** 이진 최소 힙(구획 4)을 쓰는 Dijkstra는 아직 최단 거리가 확정되지 않은 정점들 중 **`dist[u]`가 가장 작은 정점 `u`를 꺼내 "이 정점의 최단 거리는 영구 확정되었다"고 선언**하고 인접 간선을 완화합니다(`O((V + E) log V)`).
   * **왜 음수 간선 하나에 이 불변식이 무너지는가:** Dijkstra가 `u`를 꺼내는 순간 최소 힙의 성질에 의해 아직 확정되지 않은 나머지 모든 정점 `x`는 `d[x] >= d[u]`를 만족합니다. **모든 간선의 가중치가 `0` 이상(`w >= 0`)이라면**, `x`를 거쳐 어떤 우회 경로로 `u`에 돌아오더라도 거리 합이 `d[x] + (>= 0) >= d[u]`이므로 이미 확정된 `d[u]`보다 짧아질 가능성은 수학적으로 `0`입니다. 그러나 그래프 어딘가에 음수 간선(예: `-10`)이 끼어 있으면, 당장은 멀어 보였던 정점 `x`(`d[x] = 8 > d[u] = 5`)를 거친 뒤 음수 간선을 타서 `8 + (-10) = -2 < 5`라는 더 짧은 경로가 뒤늦게 나타나 **조기 확정(Premature Settlement) 오류**가 발생합니다.
2. **Bellman-Ford 알고리즘과 음수 사이클 탐지:** 음수 가중치가 허용되는 환경에서는 탐욕적 조기 확정을 포기해야 합니다. 정점이 `|V|`개인 그래프에서 사이클을 돌지 않는 모든 단순 최단 경로는 **최대 `|V| - 1`개의 간선**으로만 이루어집니다.
   * 따라서 모든 간선 `E`를 순회하며 완화하는 작업을 **`|V| - 1`라운드 반복**하면(중간에 한 번이라도 갱신이 전혀 일어나지 않은 라운드가 있으면 즉시 조기 종료), 음수 간선이 섞여 있더라도 매 라운드마다 최단 경로의 확정 간선 길이가 최소 1씩 전진해 **`O(VE)`** 시간에 정확한 최단 거리가 수렴합니다.
   * **`|V|`번째 완화와 음수 사이클 판정 불변식:** `|V| - 1`번의 라운드를 모두 마쳤는데도 **`|V|`번째 추가 순회에서 여전히 값이 줄어드는 간선(`dist[u] + w < dist[v]`)이 발견된다면**, 이는 한 바퀴 돌 때마다 총비용이 계속 깎여 최단 거리가 `-∞`로 발산하는 **도달 가능한 음수 사이클(Negative-Weight Cycle)**이 존재한다는 필요충분조건입니다.

프로덕션 라우팅과 비용 최적화 파이프라인에서는 다음 두 가지 장애 패턴을 반드시 방어해야 합니다.

* **음수 간선에 방문 확정 체크를 푼 변형 Dijkstra 투입 시 지수 시간(`O(2^V)`) 워커 마비:** 프로모션 할인액이나 보정 오프셋 때문에 음수 가중치가 섞인 그래프에 표준 Dijkstra를 넣으면 틀린 경로가 반환됩니다. 더 위험한 실수는 이를 고치겠다며 확정 체크를 지우고 "더 짧은 거리가 발견될 때마다 정점을 힙에 다시 넣게(재방문 허용)" 수정하는 것입니다. 음수 간선이 얽힌 특정 입력 패턴을 만나는 순간 동일 정점들이 수억 번 힙에 재삽입되며 **시간 복잡도가 `O(2^V)` 지수 시간으로 폭발해 라우팅 워커가 영구 프리즈**됩니다. 음수 가중치가 가능하면 반드시 Bellman-Ford로 전환하고, 모든 간선이 비음수임이 보장될 때는 입력 경계에서 `if w < 0: raise ValueError` 가드를 걸어 방어해야 합니다.
* **이진 힙 지연 삭제(Lazy Deletion) 누락과 음수 사이클 발산 방어:** Python `heapq`나 표준 최소 힙은 힙 내부에 이미 들어 있는 원소의 우선순위를 직접 낮추는 `decrease_key` 연산을 제공하지 않으므로 더 짧은 거리를 찾을 때마다 `(new_dist, v)`를 힙에 중복 삽입합니다. 이때 `heappop` 직후 **`if d > dist[u]: continue` 한 줄로 구식(Stale) 엔트리를 즉시 버리지 않으면** 이미 처리된 정점의 모든 간선을 중복 스캔해 밀집 그래프에서 성능이 급락합니다. 또한 외환 차익 거래(환율 곱 최대화를 `-log(환율)` 합 최소화로 변환)나 지연 제약 그래프에서는 음수 사이클이 곧 무한 루프 장애를 뜻하므로 반드시 Bellman-Ford의 `|V|`번째 검사를 통과시켜 비정상 사이클을 격리해야 합니다.

```python
import heapq
from math import inf


def dijkstra_shortest_path(
    num_vertices: int,
    edges: list[tuple[int, int, float]],
    src: int,
) -> list[float]:
    """비음수 가중치 불변식 검증과 힙 지연 삭제(Lazy Deletion)로 O((V + E) log V)를 보장하는 Dijkstra."""
    adj: list[list[tuple[int, float]]] = [[] for _ in range(num_vertices)]
    for u, v, w in edges:
        if w < 0:
            raise ValueError("Dijkstra requires non-negative edge weights; use bellman_ford instead")
        adj[u].append((v, w))

    dist = [inf] * num_vertices
    dist[src] = 0.0
    min_heap: list[tuple[float, int]] = [(0.0, src)]

    while min_heap:
        d, u = heapq.heappop(min_heap)
        # 힙에 중복 적재된 구식(Stale) 거리 레코드 즉시 폐기
        if d > dist[u]:
            continue
        for v, w in adj[u]:
            cand = d + w
            if cand < dist[v]:
                dist[v] = cand
                heapq.heappush(min_heap, (cand, v))
    return dist


def bellman_ford(
    num_vertices: int,
    edges: list[tuple[int, int, float]],
    src: int,
) -> list[float]:
    """|V|-1회 완화로 음수 간선을 수용하고 |V|번째 순회로 도달 가능한 음수 사이클을 격리하는 Bellman-Ford."""
    dist = [inf] * num_vertices
    dist[src] = 0.0

    for _ in range(num_vertices - 1):
        updated = False
        for u, v, w in edges:
            if dist[u] != inf and dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                updated = True
        if not updated:
            break  # 더 이상 완화가 없으면 조기 수렴 종료

    # |V|번째 완화에서도 거리가 줄어들면 최단 거리가 -inf로 발산하는 음수 사이클 존재
    for u, v, w in edges:
        if dist[u] != inf and dist[u] + w < dist[v]:
            raise ValueError("Negative-weight cycle detected")

    return dist
```

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **Union-Find (경로 압축 + 랭크)** | 작은 트리를 큰 루트 아래 병합 + 탐색 경로 루트 직결, 시간 상각 **`O(alpha(N))`**, 공간 `O(N)` | 재귀 `find` 사용 시 편향 체인에서 스택 오버플로 크래시, 한 번 합친 간선 삭제 불가 | 2-패스 반복문 경로 압축 + 랭크 합치기 세트로 무방향 연결성·Kruskal MST 처리(롤백 필요 시 경로 압축 제외) |
| **Kahn 위상 정렬 (In-degree 큐)** | `in_degree == 0` 정점 연쇄 제거 후 `처리 수 < \|V\|`면 사이클 확정, 시간 **`O(V + E)`**, 공간 `O(V + E)` | 의존성 그래프 내 순환 고리 유입 시 잔여 정점의 진입차수가 `0`이 되지 못해 빌드/파이프라인 교착 | 콜 스택 폭발 없는 프로덕션 의존성 스케줄러 표준; 회차별 동시 병렬 실행 배치 추출 및 `visited_count != \|V\|` 검증 |
| **3색 DFS (`WHITE/GRAY/BLACK`)** | 활성 조상(`GRAY`)으로 향하는 역방향 간선 발견 시 사이클 확정, 시간 **`O(V + E)`**, 공간 `O(V + E)` | 단일 `visited` 불리언만 쓰면 정상 다이아몬드 DAG(`BLACK` 합류)를 사이클로 오탐, 재귀 시 스택 오버플로 | 다이아몬드 DAG 오탐 차단 및 구체적 순환 에러 경로 리포팅; 명시적 스택 기반 반복문 구현 권장 |
| **Dijkstra (이진 최소 힙)** | 비음수 가중치(`w >= 0`) 단조성에 기반한 최소 정점 조기 확정, 시간 **`O((V + E) log V)`**, 공간 `O(V + E)` | 음수 간선 투입 시 조기 확정 오류, 재방문 허용 변형 시 `O(2^V)` 지수 시간 프리즈, 지연 삭제 누락 시 중복 스캔으로 성능 급락 | 지연 시간·거리 라우팅 표준; 입력 경계 `w < 0` 가드 및 `if d > dist[u]: continue` 지연 삭제 필수 적용 |
| **Bellman-Ford** | 단순 경로 최대 간선 수(`\|V\| - 1`) 반복 완화 + `\|V\|`번째 갱신 검사, 시간 **`O(VE)`**, 공간 `O(V)` | 도달 가능한 음수 사이클 방치 시 최단 거리가 `-∞`로 발산해 무한 루프 장애 유발 | 음수 가중치 허용 경로 및 환율 차익·제약 그래프의 **음수 사이클(`-∞` 발산) 탐지** 유일 해법으로 활용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 방향 그래프에서 순환 참조를 찾을 때 왜 일반 `visited` 집합으로 안 되고 3색 상태가 필요하며, 실무 빌드 스케줄러는 왜 Kahn 알고리즘을 더 선호하나요?**
>   **A.** 단일 `visited`만 쓰면 이미 완료된 정점으로 두 경로가 합류하는 정상 다이아몬드 DAG를 사이클로 오탐하므로 현재 호출 스택 위의 조상(`GRAY`)과 완료 정점(`BLACK`)을 분리해야 하며, Kahn 알고리즘은 재귀 스택 오버플로 위험이 없고 진입차수 `0` 배치를 묶어 병렬 실행 계층까지 즉시 뽑아 주기 때문입니다.
> * **Q. 음수 간선이 딱 하나 있는 그래프에서 Dijkstra의 방문 확정 체크를 풀고 더 짧은 거리가 나올 때마다 큐에 다시 넣게 고치면 어떻게 되나요?**
>   **A.** 비음수 단조성 불변식이 깨진 상태에서 재방문을 허용하면 음수 간선 구간에서 이미 처리한 하위 서브그래프 전체를 거리가 갱신될 때마다 반복 재탐색하게 되어 최악 시간 복잡도가 `O(2^V)` 지수 시간으로 폭발하므로 반드시 `O(VE)`인 Bellman-Ford를 써야 합니다.
> * **Q. Union-Find에서 간선 삭제(집합 분리)가 불가능한 이유와 오프라인 쿼리에서 되돌리기(Rollback)를 구현하는 방법은 무엇인가요?**
>   **A.** 경로 압축이 기존 부모-자식 연결 계층을 루트 직결로 덮어써 버려 원복할 수 없기 때문이며, 롤백이 필요할 때는 경로 압축을 빼고 랭크 합치기만 적용해 높이를 `O(log N)`으로 묶은 뒤 수정 이력 스택을 역순 복원해야 합니다.

> **JS/TS 런타임 & 라이브 코딩 방어 노트**
> 1. **인접 리스트 초기화 시 `new Array(n).fill([])` 참조 공유 참사:** JS/TS 코딩 테스트에서 그래프 인접 리스트를 만들며 `const adj = new Array(n).fill([])`를 치는 순간 **모든 `n`개의 정점이 단 하나의 똑같은 빈 배열 인스턴스 레퍼런스를 공유**하게 되어 `adj[0].push(1)` 한 번에 모든 정점에 간선이 생기는 대형 버그가 터집니다. 반드시 **`Array.from({ length: n }, () => [])`**로 슬롯마다 독립 배열을 생성해야 하며, 정점 번호가 `0..V-1` 연속 정수일 때는 `Map<number, number[]>`보다 배열 기반 리스트와 `Int32Array`(`inDeg`, `parent`, `color` 배열)를 쓰는 편이 V8 가비지 컬렉터(GC) 압박과 메모리 사용량을 절반 이하로 줄입니다.
> 2. **웹 번들러·NestJS DI 컨테이너의 모듈 순환 참조와 의존성 그래프:** Webpack/Vite 번들러나 NestJS의 의존성 주입(DI) 컨테이너가 부팅 시 모듈 로딩 순서를 결정하는 내부 엔진이 바로 본문의 **방향 그래프 위상 정렬과 3색 순환 탐지**입니다. TS 파일 간 `A.ts → B.ts → A.ts` 순환 `import`가 생기면 위상 정렬이 깨져 런타임에 클래스나 상수가 `undefined`로 평가되는 초기화 순서 장애가 발생합니다(NestJS의 `forwardRef()`는 평가 시점을 클로저로 지연시키는 미봉책일 뿐입니다). 근본적인 해결책은 Kahn/3색 DFS 관점과 동일하게 공통 인터페이스를 제3의 하위 모듈 `C.ts`(`A → C`, `B → C`, 진입차수 분리)로 추출해 의존성 그래프를 순수 **DAG**로 복원하는 것입니다.

---

## 구획 7. 최적화 설계와 계산 한계 돌파 (`9.1 → 10.0`)

---

<a id="state-space-dag-and-pseudo-polynomial"></a>
### `9.1` [Bridge 7] 상태 공간 DAG 위상 완화와 의사 다항 시간(Pseudo-polynomial Time)의 함정

구획 6에서 우리는 방향 비순환 그래프(DAG)의 위상 정렬(`8.4`)과 최단 경로의 간선 완화(`dist[v] = min(dist[v], dist[u] + w)`, `8.8`)를 다뤘습니다. 얼핏 그래프와 무관해 보이는 배열·수열·자원 배분 최적화 문제들도 한 꺼풀만 벗겨내면 구획 6과 동일한 구조로 환원됩니다.

실제로 **모든 동적 계획법(Dynamic Programming, DP)은 '문제의 부분 상태(State)를 정점으로, 한 상태에서 다음 상태로 넘어가는 선택(Decision)을 가중치 방향 간선으로 삼은 암묵적 DAG 위에서 위상 정렬 순서대로 간선 완화를 수행하는 알고리즘'**입니다. 순환 없는 상태 전이와 비트 길이 기준 복잡도의 핵심 원리는 두 가지로 정리됩니다.

1. **상태 전이 불변식 (DAG 선행 조건):** 점화식 `dp[s]`가 올바른 최적해를 내려면 `dp[s]`를 계산하는 시점에 참조하는 모든 이전 상태 `dp[prev]`들의 최적값이 이미 영구 확정되어 있어야 합니다. 즉 상태 전이 그래프에 순환(Cycle)이 없어야 하며, 작은 부분 문제부터 차례로 테이블을 채우는 상향식(Bottom-up) 반복문 순서는 곧 **상태 DAG의 위상 정렬 순서**와 1:1로 대응합니다.
2. **다항 시간의 착시 — 의사 다항 시간(Pseudo-polynomial Time):** 물건 개수 `N`개와 배낭 용량 `W`가 주어졌을 때 흔히 `O(N · W)` 알고리즘을 보고 "다항 시간이니 빠르다"고 착각합니다. 하지만 계산 복잡도 이론에서 입력 크기는 숫자의 **수치 값(`W`)이 아니라 그 숫자를 메모리에 기록하는 데 필요한 비트 길이(`B = ⌊log₂ W⌋ + 1`)**로 측정합니다. 용량 정수 하나를 입력으로 넘길 때 `W = 1,000`이면 약 10비트, `W = 10^12`이면 불과 40비트에 지나지 않습니다. 비트 길이 `B`를 기준으로 `O(N · W)`를 다시 쓰면 **`O(N · 2^B)`**가 되어, 입력 자릿수가 조금만 늘어나도 실행 시간과 메모리가 **지수 함수로 폭발하는 의사 다항 시간**임이 드러납니다.

이 구조적 한계를 이해해야 비로소 DP로 풀 수 있는 영역(`9.4`)과 다항 시간 엄밀해 탐색을 즉시 포기해야 하는 `NP-Hard` 경계(`9.7`), 그리고 연속 완화와 쌍대성으로 해의 품질을 보증하는 최적화의 종착점(`10.0`)이 하나의 선으로 연결됩니다.

---

<a id="dp-vs-greedy-exchange-argument"></a>
### `9.4` 동적 계획법(DP) vs 탐욕 알고리즘(Greedy), 그리고 교환 논증

암묵적 상태 DAG의 모든 정점과 간선을 빠짐없이 전개해 기록하는 DP는 전역 최적해를 확실히 보장하지만 상태 차원에 비례하는 시간과 메모리를 요구합니다. 반면 매 단계에서 미래의 다른 갈래를 돌아보지 않고 당장 눈앞의 가장 이득이 큰 간선 딱 하나만 골라 단일 경로로 내려가는 **탐욕 알고리즘(Greedy)**이 성립한다면, 테이블 할당 없이 `O(N log N)`이나 `O(N)`에 문제가 끝납니다.

실무와 면접의 핵심은 **"감이 아니라 어떤 수학적 조건이 충족될 때만 Greedy로 직진해도 안전하며, 언제 반드시 DP 상태 테이블을 펼쳐야 하는가"**를 엄밀히 가려내는 것입니다. 두 설계 패러다임을 가르는 구조적 성질과 교환 논증(Exchange Argument) 검증 원리는 세 단계로 정리됩니다.

* **공통 기반 — 최적 부분 구조 (Optimal Substructure):** 전체 문제의 최적해가 그 하위 부분 문제들의 최적해로부터 구성되는 성질로, Greedy와 DP 모두가 성립하기 위한 필수 전제입니다.
* **Greedy 성립 조건 — 탐욕 선택 속성 (Greedy Choice Property)과 교환 논증:** 현재 단계의 지역 최적 선택이 미래 하위 문제의 가능 영역을 비선형적으로 일그러뜨리지 않아 한 번 내린 결정을 번복할 필요가 없을 때만 Greedy가 성립합니다(예: 가장 일찍 끝나는 회의를 먼저 배정하는 구간 스케줄링, 물건을 쪼갤 수 있는 분할 가능 배낭 문제). 이를 직관이 아닌 수학으로 증명하는 표준 기법이 **교환 논증(Exchange Argument)**입니다. 임의의 전역 최적해 `O`가 존재한다고 가정한 뒤, `O`에서 내 탐욕 선택 `g`와 달랐던 첫 번째 요소를 `g`로 치환해 만든 새로운 해 `O'`가 실행 가능성을 유지하면서 목적함수 값이 `O`보다 나빠지지 않음(`val(O') >= val(O)`)을 보이면 탐욕 선택이 전역 최적해의 일부임이 확정됩니다.
* **DP 필수 조건 — 중복 부분 문제 (Overlapping Subproblems):** 물건을 쪼갤 수 없는 **0-1 배낭 문제**나 비표준 화폐 단위의 동전 거스름돈(`{1, 3, 4}`원으로 `6`원 만들기)에서는 앞선 선택이 남은 용량을 비선형적으로 제약합니다. 당장 가장 큰 단위나 단위 무게당 가치가 높은 물건을 덥석 고르면 뒤쪽 조합이 망가지므로, 갈라진 하위 경로들이 반복해서 마주치는 중복 부분 문제들의 최적값을 테이블에 메모이제이션해 전이해야 합니다.

리소스 배분 엔진이나 배치 스케줄러에 최적화 로직을 탑재할 때 발생하는 대표적인 함정은 두 가지입니다.

* **정당성 증명 없는 휴리스틱 Greedy의 반례 오차:** 교환 논증 검증 없이 직관만으로 짠 Greedy를 프로덕션 패킹이나 비용 최적화에 투입하면 특정 입력 분포에서 오답을 냅니다. 예를 들어 `{1, 3, 4}`원 동전으로 `6`원을 만들 때 큰 동전부터 고르는 Greedy는 `4 + 1 + 1`(3개)을 반환하지만 실제 최적해는 `3 + 3`(2개)이며, 용량 `6`인 0-1 배낭에 `(무게, 가치)`가 `(4, 5), (3, 3), (3, 3)`인 물건을 넣을 때도 단위 가치가 가장 높은 `(4, 5)`(`1.25`)를 먼저 집으면 총가치가 `5`에 그쳐 최적해 `(3, 3) + (3, 3) = 6`을 놓칩니다.
* **DP 차원의 저주(OOM)와 역순 롤링 배열(`O(W)`) 압축:** DP는 상태 변수가 늘어날수록 메모리와 시간이 기하급수적으로 불어납니다. 0-1 배낭에서 2차원 배열 `dp[N + 1][W + 1]`을 그대로 잡으면 `O(N · W)` 메모리를 쓰다가 쉽게 OOM이 터집니다. 전이식 `dp[i][cap] = max(dp[i-1][cap], dp[i-1][cap - w] + v)`가 오직 **직전 행(`i - 1`)에만 의존**한다는 불변식을 이용하면 1차원 **롤링 배열(Rolling Array)** `dp[0..W]` 하나로 공간을 **`O(W)`**로 압축할 수 있습니다. 단, 내부 루프에서 용량 `cap`을 정방향(`w -> capacity`)으로 순회하면 **방금 이번 턴에 물건을 넣은 상태를 같은 턴에서 또 참조해 같은 물건을 무한 중복 선택하는 치명적 버그**가 발생하므로, 반드시 **역순(`capacity -> w`)으로 순회**해 아직 오염되지 않은 직전 행의 값을 읽어야 합니다.

```python
def zero_one_knapsack_1d(weights: list[int], values: list[int], capacity: int) -> int:
    """역순 롤링 배열로 중복 선택 버그를 막고 공간을 O(N*W)에서 O(W)로 압축한 0-1 배낭 DP."""
    dp = [0] * (capacity + 1)
    for w, v in zip(weights, values):
        # 반드시 capacity부터 w까지 역순 순회해야 직전 행(i-1) 상태만 참조됨
        for cap in range(capacity, w - 1, -1):
            cand = dp[cap - w] + v
            if cand > dp[cap]:
                dp[cap] = cand
    return dp[capacity]


def max_non_overlapping_intervals(intervals: list[tuple[int, int]]) -> int:
    """종료 시각 오름차순 탐욕 선택: 교환 논증으로 전역 최적해가 보장되는 O(N log N) 스케줄링."""
    if not intervals:
        return 0
    # 가장 일찍 끝나는 작업을 선택해야 남은 시간 구간 [end, inf)가 항상 최대화됨 (교환 논증 성립)
    sorted_iv = sorted(intervals, key=lambda x: x[1])
    count = 0
    last_end = -10**18
    for start, end in sorted_iv:
        if start >= last_end:
            count += 1
            last_end = end
    return count


# 단위 가치 Greedy(5/4 = 1.25 선택 시 가치 5)가 실패하는 반례에서도 DP는 정확히 최적해 6 산출
assert zero_one_knapsack_1d([3, 3, 4], [3, 3, 5], 6) == 6
```

---

<a id="p-np-nphard-reductions-and-approximation"></a>
### `9.7` 계산 한계의 식별: P, NP, NP-Hard 다항시간 환원과 근사 전략

`9.1` 브리지에서 확인했듯 0-1 배낭 용량이 64비트 정수 단위(`W = 10^12`)로 커지거나 다중 제약이 붙으면 롤링 배열 DP조차 수 테라바이트의 메모리를 요구하며 멈춰 섭니다. 실무 시스템 설계에서 가장 값비싼 의사결정 실패는 **본질적으로 다항 시간 엄밀해가 존재할 수 없는(것으로 학계가 보는) `NP-Hard` 요구사항을 만나고도 이를 눈치채지 못한 채 백트래킹 가지치기나 DP 변형에 매달리다 프로덕션 서버를 멈추게 하는 것**입니다.

계산 복잡도 계층의 정확한 정의와 환원(`A <=_p B`)의 방향 불변식은 다음과 같습니다.

* **`P`와 `NP`의 정확한 구분:** `P`는 결정론적 알고리즘으로 다항 시간 내에 직접 **해결(Solve)**할 수 있는 판정 문제(Yes/No 문제)의 집합입니다. 반면 `NP`(Nondeterministic Polynomial)는 흔한 오해처럼 '비다항 시간(Not Polynomial)'의 약자가 아니라, **누군가 정답 후보(증인, Certificate)를 제시했을 때 그것이 맞는지 다항 시간 내에 검증(Verify)할 수 있는 판정 문제의 집합**입니다(직접 다항 시간에 풀 수 있으면 당연히 검증도 가능하므로 `P ⊆ NP`).
* **`NP-Hard`와 `NP-Complete`:** `NP`에 속하는 **모든** 문제를 다항 시간 안에 문제 `H`로 변환할 수 있다면(`∀X ∈ NP, X <=_p H`), `H`는 적어도 모든 `NP` 문제만큼이나 어려운 **NP-Hard**입니다(판정 문제뿐 아니라 "최소 비용을 구하라"는 최적화 문제도 포함됩니다). `NP-Hard`이면서 동시에 자기 자신도 다항 시간 검증이 가능한(`NP`에 속하는) 판정 문제를 **NP-Complete**라 부릅니다(대표 예: 3-SAT, 정점 덮개, 해밀턴 경로, 부분집합 합).
* **다항시간 환원(`A <=_p B`)의 방향 불변식:** 내가 설계 중인 신규 비즈니스 요구사항 `B`가 어렵다는 사실을 증명할 때 환원 화살표 방향을 거꾸로 잡는 실수가 잦습니다. 내 문제 `B`를 알려진 어려운 문제 `A`로 번역하는 것은 아무것도 증명하지 못합니다(쉬운 문제도 어려운 솔버에 넣어 풀 수 있기 때문입니다). 반드시 **이미 검증된 NP-Complete 문제 `A`의 임의 입력 인스턴스를 다항 시간 안에 내 문제 `B`의 입력으로 변환(`A <=_p B`)**해 보여야 합니다. 그래야 "만약 누군가 내 문제 `B`를 다항 시간에 푸는 알고리즘을 짠다면, 이 변환기를 거쳐 난공불락인 `A`까지 다항 시간에 풀려버린다"는 대우 증명이 성립합니다.

클라우드 컨테이너 파드 빈 패킹(Bin Packing), 다중 경유지 배송 라우팅(TSP/VRP), 패키지 매니저의 버전 충돌 해결(SAT)은 모두 대표적인 `NP-Hard`/`NP-Complete` 문제입니다. 이를 모른 채 백트래킹 완전 탐색을 API 워커에 배포하면 QA 테스트 데이터(`N = 15`)에서는 1ms 만에 통과하다가, 실사용자 한 명이 `N = 60`짜리 요청을 보내는 순간 탐색 트리가 지수적으로 폭발해 워커 CPU 코어가 수 시간 동안 100%로 잠기는 대형 장애가 발생합니다.

요구사항이 기존 `NP-Complete` 문제로부터 환원됨을 확인하는 순간, **임의 입력에 대한 다항 시간 엄밀해 찾기를 즉시 중단**하고 다음 세 가지 아키텍처 중 하나로 설계를 틀어야 합니다.

1. **입력 그래프·도메인 구조 제약 축소:** 일반 그래프에서는 `NP-Hard`인 문제(예: 최장 경로)도 비즈니스 규칙상 순환이 없는 트리나 **DAG**로 입력 구조를 제한할 수 있다면 구획 6·7의 위상 정렬 DP를 통해 즉시 선형 시간(`O(V + E)`)에 정확한 해가 풀립니다.
2. **오차 한계가 보장된 다항 시간 근사 알고리즘 (Approximation):** 정확한 최적해 대신 수학적으로 상한 오차율이 증명된 고속 근사해를 채택합니다. 예를 들어 빈 패킹(Bin Packing)에서 무거운 아이템부터 내림차순 정렬한 뒤 들어갈 수 있는 첫 번째 통에 넣는 **First-Fit Decreasing(FFD)**은 `O(N log N + N · B)` 다항 시간에 동작하면서도 최악의 경우에도 최적 통 개수의 `(11 / 9) · OPT + 1`개를 넘지 않음이 보장됩니다.
3. **엄격한 시간 예산(`timeout`)이 걸린 솔버 및 메타휴리스틱:** 별도의 비동기 워커로 격리하고 ILP 솔버나 지역 탐색(Local Search)에 강제 타임아웃을 걸어 제한 시간 내 가장 좋은 가능해를 반환하도록 SLA를 방어합니다.

```python
import bisect


def ffd_bin_packing(items: list[int], bin_capacity: int) -> list[list[int]]:
    """NP-Hard인 Bin Packing에 대해 완전 탐색 대신 O(N log N + N*B)로 동작하는 First-Fit Decreasing 근사."""
    if bin_capacity <= 0:
        raise ValueError("bin_capacity must be positive")
    bins: list[list[int]] = []
    remaining: list[int] = []

    # 큰 물건부터 먼저 배치해야 자투리 공간 파편화가 최소화됨
    for weight in sorted(items, reverse=True):
        if weight > bin_capacity:
            raise ValueError(f"Item weight {weight} exceeds bin capacity {bin_capacity}")
        placed = False
        for idx, rem in enumerate(remaining):
            if rem >= weight:
                bins[idx].append(weight)
                remaining[idx] -= weight
                placed = True
                break
        if not placed:
            bins.append([weight])
            remaining.append(bin_capacity - weight)
    return bins
```

---

<a id="ilp-lp-relaxation-and-duality"></a>
### `10.0` 종착점: 정수 계획법(ILP)의 LP 완화와 약쌍대성·강쌍대성 인증서

`9.7`에서 `NP-Hard` 문제를 만나 근사 알고리즘을 돌리거나 솔버를 타임아웃 직전에 멈추면 마지막 실무적 딜레마에 직면합니다. **"전역 최적해(`OPT`)가 얼마인지 계산할 수 없는데, 지금 내 근사 알고리즘이 내놓은 비용 `104`가 사실상 최적해(`102`)와 다름없는 훌륭한 결과인지, 아니면 최적해(`20`) 대비 5배나 자원을 낭비 중인 형편없는 해인지 런타임에 어떻게 알 수 있는가?"**

실제 최적해를 구하지 않고도 최적해가 절대 내려갈 수 없는 **수학적 바닥선(Lower Bound)**을 다항 시간 안에 뽑아내어 현재 해의 근사 품질을 보증(Certificate of Optimality)하는 최종 무기가 **선형 계획법 완화(LP Relaxation)와 쌍대성(Duality)**입니다. 이산 최적화 문제를 선형 대수 경계로 감싸 안는 메커니즘은 세 단계로 완성됩니다.

* **정수 계획법(ILP)의 LP 완화 (LP Relaxation):** 많은 조합 최적화 문제(정점 덮개, 배낭, 설비 배치, 컨테이너 스케줄링)는 결정 변수에 `x_i ∈ {0, 1}` 같은 정수 제약을 건 **정수 선형 계획법(ILP)**으로 정식화되며 이는 `NP-Hard`입니다. 여기서 정수 제약을 연속 실수 구간 **`0 <= x_i <= 1`로 느슨하게 풀어주는 LP 완화**를 적용하면 다항 시간 안에 풀 수 있는 선형 계획법이 됩니다. 선택 가능한 해 집합이 원래 ILP를 포함하는 더 넓은 영역으로 확장되었으므로, 최소화 문제에서 LP 완화 최적값은 항상 원래 ILP 전역 최적해의 **절대 하한선(`OPT_LP <= OPT_ILP`)**이 됩니다.
* **원문제(Primal)와 쌍대 문제(Dual), 그리고 약쌍대성 (Weak Duality):** 최소화 원문제(Primal LP) `min c^T x  s.t.  Ax >= b, x >= 0`의 각 제약식에 비음수 가중치 승수 `y >= 0`을 곱해 선형 결합하면 하한을 끌어올리는 최대화 **쌍대 문제(Dual LP)** `max b^T y  s.t.  A^T y <= c, y >= 0`가 유도됩니다. 모든 원문제 가능해 `x`와 쌍대 가능해 `y`에 대해 `b^T y <= (Ax)^T y = x^T (A^T y) <= c^T x`가 성립하므로, **약쌍대성(`b^T y <= c^T x`)**이 항상 보장됩니다. 즉 최적해를 끝까지 구하지 않아도 쌍대 제약식을 만족하는 아무 가능해 `y` 하나만 제시하면, 그 목적값 `b^T y` 자체가 "원문제의 어떤 해도 이 비용 밑으로는 절대 내려갈 수 없다"는 **검증 가능한 하한 인증서(Certificate)** 역할을 합니다.
* **강쌍대성 (Strong Duality)과 상보적 여유 정리 (Complementary Slackness):** 선형 계획법에서 원문제와 쌍대 문제 모두 유한한 가능해를 가지면 두 문제의 최적값이 오차 없이 정확히 일치(**`b^T y* = c^T x*`**, Duality Gap = `0`)하며 이를 **강쌍대성**이라 부릅니다. 이때 최적해 쌍 `(x*, y*)`에서는 여유가 남아 느슨한 부등식 제약의 쌍대 변수는 반드시 `0`이 되고 양수인 쌍대 변수에 대응하는 원문제 제약식은 등호로 꽉 조여진다는 **상보적 여유 정리**가 성립합니다.

대규모 물류 배차나 수천 대 서버의 클라우드 컨테이너 재배치 문제를 순수 분기한정법(Branch-and-Bound) ILP로만 풀면 최악의 입력에서 탐색 트리가 지수적으로 커져 API나 배치 SLA 타임아웃이 터집니다.

실무 최적화 파이프라인은 LP 완화와 쌍대성을 결합해 지수 시간 폭발을 정면 돌파합니다. 먼저 다항 시간에 LP 완화 해 `x*`를 구한 뒤 결정론적 임계치 반올림이나 **확률적 반올림(Randomized Rounding — `x_i*`를 확률로 삼아 `0` 또는 `1` 선택)**으로 실제 실행 가능한 정수 해 `x_hat`을 얻습니다. 동시에 쌍대 가능해 `y`의 하한값과 비교하면 다음 부등식 사슬이 완성됩니다.

    b^T y <= OPT_LP <= OPT_ILP <= c^T x_hat

따라서 진짜 전역 최적값 `OPT_ILP`가 얼마인지 몰라도, 두 관측값의 비율인 **`α = (c^T x_hat) / (b^T y)`**를 계산하는 순간 현재 정수 해 `x_hat`이 이론적 전역 최적해 대비 **최대 `α`배 이내(`α`-근사율 보장)**임이 수학적으로 확정됩니다. 예를 들어 `α <= 1.02`(오차 2% 이하)에 도달하는 즉시 남은 수백만 개의 분기 탐색 노드를 미련 없이 버리고 **조기 종료(Early Stopping)**함으로써 결정론적 응답 시간과 해의 품질 보증을 동시에 달성합니다.

```python
def verify_duality_and_approx_gap(
    A: list[list[float]],
    b: list[float],
    c: list[float],
    x_int_candidate: list[int],
    y_dual: list[float],
    tol: float = 1e-9,
) -> tuple[float, float, float, float]:
    """
    최소화 ILP(Ax >= b, x >= 0)의 정수 후보해 x_int_candidate와 쌍대 가능해 y_dual(A^T y <= c, y >= 0)을 검증하고,
    전역 최적해를 모르는 상태에서 수학적으로 보장되는 최대 근사 배율(approx_ratio)과 Duality Gap을 산출한다.
    """
    num_constraints = len(b)
    num_vars = len(c)

    # 1. 원문제 정수 후보해 가능성(Ax >= b, x >= 0) 검증
    if any(xi < 0 for xi in x_int_candidate):
        raise ValueError("Primal candidate violates non-negativity (x >= 0)")
    for row_idx in range(num_constraints):
        lhs = sum(A[row_idx][j] * x_int_candidate[j] for j in range(num_vars))
        if lhs + tol < b[row_idx]:
            raise ValueError(f"Primal constraint {row_idx} violated: {lhs} < {b[row_idx]}")

    # 2. 쌍대 해 가능성(A^T y <= c, y >= 0) 검증 -> 하한 인증서(Certificate) 자격 확인
    if any(yi < -tol for yi in y_dual):
        raise ValueError("Dual candidate violates non-negativity (y >= 0)")
    for col_idx in range(num_vars):
        dual_lhs = sum(A[i][col_idx] * y_dual[i] for i in range(num_constraints))
        if dual_lhs - tol > c[col_idx]:
            raise ValueError(f"Dual constraint {col_idx} violated: {dual_lhs} > {c[col_idx]}")

    # 3. 약쌍대성(b^T y <= OPT_LP <= OPT_ILP <= c^T x) 기반 Duality Gap 및 근사 상한 산출
    primal_obj = sum(ci * xi for ci, xi in zip(c, x_int_candidate))
    dual_obj = sum(bi * yi for bi, yi in zip(b, y_dual))
    gap = primal_obj - dual_obj
    if gap < -tol:
        raise AssertionError(f"Weak duality violated: gap={gap}")

    approx_ratio = primal_obj / dual_obj if dual_obj > 0 else float("inf")
    return primal_obj, dual_obj, gap, approx_ratio


# 예시: 정점 덮개(Weighted Vertex Cover) 인스턴스
# 간선 (0,1), (1,2)를 모두 덮어야 함 -> x0 + x1 >= 1, x1 + x2 >= 1 | 정점 비용 c = [2, 3, 2]
# 정수 후보해 x = [0, 1, 0] (정점 1번 단독 선택, 비용 3) / 쌍대 가능해 y = [1.5, 1.5] (하한 3.0)
_, _, gap_val, ratio = verify_duality_and_approx_gap(
    A=[[1.0, 1.0, 0.0], [0.0, 1.0, 1.0]],
    b=[1.0, 1.0],
    c=[2.0, 3.0, 2.0],
    x_int_candidate=[0, 1, 0],
    y_dual=[1.5, 1.5],
)
assert gap_val == 0.0 and ratio == 1.0  # Gap == 0 이므로 전역 최적해임이 탐색 없이 즉시 증명됨
```

---

### 구획 7 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **Greedy + 교환 논증**<br>(탐욕 선택 속성) | 최적해 `O`의 첫 차이를 탐욕 선택 `g`로 치환해도 해가 악화되지 않음을 증명 (정렬 후 **`O(N log N)`**) | 교환 논증 증명 없이 직관으로 적용 시 비선형 제약 반례(0-1 배낭 등)에서 최적해 이탈 | 교환 논증 성립 여부를 선행 검증하고, 비선형 제약으로 불성립 시 DP로 전환 |
| **DP + 롤링 배열**<br>(중복 부분 문제) | 상태 DAG 위상 순서 전이 + 1차원 배열 역순(`capacity -> w`) 갱신 (시간 `O(N · W)`, 비트 기준 의사 다항) | 2차원 테이블 할당 시 OOM 발생; 역순 대신 정방향 순회 시 같은 물건 중복 선택 버그 | 공간을 `O(N · W) -> O(W)`로 압축해 OOM을 방지하며 반드시 역순 순회 고정 |
| **NP-Hard 환원과 근사**<br>(`A <=_p B`) | 알려진 `NP-Complete` 문제 `A`를 내 문제 `B`로 다항 시간 변환 증명 (엄밀해 지수 폭발 → 근사 **`O(N log N)`** 등) | 백트래킹 완전 탐색 배포 시 입력 증가에 따라 워커 CPU 코어가 수 시간 동안 100%로 고정 | `NP-Hard` 확인 즉시 완전 탐색을 폐기하고 DAG 제약 축소·FFD 근사·타임아웃 솔버로 전환 |
| **LP 완화와 쌍대성**<br>(`b^T y <= OPT <= c^T x_hat`) | 연속 완화(`0 <= x_i <= 1`) + 쌍대 가능해 `y`가 최적값 하한 인증서 제공 (LP 다항 시간 해법 + 반올림 근사) | 순수 분기한정법 ILP만 사용 시 탐색 트리 폭발로 API·배치 SLA 타임아웃 발생 | 전역 최적해를 몰라도 비율 `c^T x_hat / b^T y <= α`로 오차 상한을 증명하며 솔버 조기 종료 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Greedy와 DP 모두 최적 부분 구조를 가지는데 둘을 가르는 기준은 무엇이며, 0-1 배낭 1차원 DP에서 왜 용량을 역순으로 순회해야 하나요?**
>   **A.** 현재 선택이 미래 하위 제약을 바꾸지 않음을 **교환 논증**으로 증명할 수 있을 때만 Greedy가 성립하고 부분 문제가 중첩될 때는 DP를 써야 하며, 1차원 롤링 배열에서 정방향으로 돌면 이번 행에서 이미 물건을 넣은 값이 같은 행에서 재참조되어 무한 중복 배낭(Unbounded)으로 변질되므로 반드시 역순으로 돌아야 직전 행 상태만 읽힙니다.
> * **Q. `NP`가 '다항 시간에 못 푸는 문제'라는 설명은 왜 틀렸으며, 신규 요구사항 `B`가 `NP-Hard`임을 증명할 때 환원 방향은 어떻게 잡아야 하나요?**
>   **A.** `NP`는 후보 해가 주어졌을 때 **다항 시간 내에 정답 여부를 검증(Verify)할 수 있는 판정 문제 집합**(`P ⊆ NP`)이며, 난이도 증명은 기존 `NP-Complete` 문제 `A`의 임의 인스턴스를 다항 시간 내에 `B`로 변환(`A <=_p B`)해 "`B`가 쉬우면 `A`도 쉬워진다"는 대우를 보여야 성립합니다.
> * **Q. 대규모 스케줄링에서 실제 전역 최적해를 구할 시간이 없는데도 현재 구한 해가 최적해 대비 3% 이내임을 어떻게 수학적으로 보증할 수 있나요?**
>   **A.** 정수 제약을 연속 구간으로 푼 LP 완화의 **쌍대 문제(Dual LP) 가능해 `y`**를 구하면 약쌍대성에 의해 `b^T y <= OPT_LP <= OPT_ILP`가 항상 성립하므로, 현재 정수 해 비용과의 비율 `c^T x_hat / b^T y <= 1.03`만 확인하면 전역 최적해를 몰라도 3% 이내 근사임이 증명됩니다.

> **JS/TS 런타임 & 라이브 코딩 방어 노트**
> 1. **DP 테이블 초기화 참조 공유와 `TypedArray` 롤링 버퍼 최적화:** 구획 6의 인접 리스트와 마찬가지로 2차원 DP 테이블을 `Array(n + 1).fill(Array(w + 1).fill(0))`로 만들면 모든 행이 단일 배열 레퍼런스를 공유해 값이 전부 덮어써집니다(`Array.from({ length: n + 1 }, () => new Int32Array(w + 1))` 필수). 특히 `0-1 배낭`이나 편집 거리처럼 내부 루프가 수천만 번 도는 1차원 롤링 배열 DP에서는 일반 `number[]` 대신 **`Int32Array`나 `Float64Array`**를 쓰면 초기 `0` 채우기가 OS/런타임 연속 제로 메모리 할당으로 즉시 끝나고, V8의 포인터 박싱(SMI 범위를 넘을 때의 HeapNumber 객체 할당)이 제거되어 C++에 근접한 루프 속도가 나옵니다.
> 2. **Node.js 단일 이벤트 루프에서의 `NP-Hard`·LP 솔버 격리 아키텍처:** 백엔드 API 서버(Node.js/NestJS)의 메인 이벤트 루프 안에서 배차 최적화, 시간표 생성, 무거운 DP/분기한정 루프를 동기 실행하면 단 한 건의 요청이 도는 수백 ms~수 초 동안 서버 전체의 다른 모든 HTTP 요청과 헬스체크가 멈춰 쿠버네티스 파드가 재시작됩니다. 계산 집약적 근사 알고리즘이나 WebAssembly 기반 LP/MIP 솔버(예: `highs-js`)는 반드시 **`worker_threads` 풀이나 별도 작업 큐 워커로 오프로딩**하고, 솔버 옵션에 쌍대 경계 오차율(`mip_rel_gap = 0.02`)과 강제 시간 상한(`time_limit`)을 함께 걸어 응답 지연을 상수로 통제해야 합니다.

---

## 부록 A. 요구사항 제약 기반 10초 알고리즘 선택 의사결정 트리

새로운 코딩 테스트 문제나 프로덕션 병목을 마주했을 때, 직관이 아니라 **입력 제약과 불변식 질문**을 순서대로 통과시켜 해법을 좁힙니다.

1. **키 일치·집합 소속 여부만 필요한가? (순서·범위 불필요)**
   * 값 조회 필요 + 인메모리 캐시 효율 중시 → **개방 주소법 해시 테이블** (`TOMBSTONE` 지연 삭제 + `used` 기준 리해싱)
   * 외부 비신뢰 키 유입 경계 → **키 기반 시드 해시 (SipHash / HMAC)** 또는 버킷 트리 승격
   * 원본 키 저장 없이 메모리 극한 압축 + 부재 100% 판별(위음성 0%) → **블룸 필터** (삭제 필요 시 Counting/Cuckoo Filter)

2. **선형 시계열·구간에서 최댓값/최솟값 또는 경계값을 찾는가?**
   * 고정 길이 `W` 슬라이딩 윈도우 최댓값 / 다음 큰 원소 → **단조 데크 / 단조 스택** (인덱스 저장, 지배 불변식으로 `O(N)`)
   * 최적화 목표값 `X`를 대입했을 때 가능 여부 `feasible(X)`가 `[F..F, T..T]` 단조 전이 → **매개변수 이분 탐색** (반열린 구간 `[lo, hi)`, 실수는 고정 80~100회 반복)

3. **정렬 또는 상위 `K`개(Top-K) 추출이 필요한가?**
   * 인메모리 원시 배열 최고속 정렬(순서 보존 불필요) → **Introsort** (작은 파티션 우선 재귀로 콜 스택 `O(log N)` 제한)
   * 객체 다중 조건 정렬(안정성 필수) 및 부분 정렬 실무 데이터 → **TimSort**
   * 컨테이너 RAM 초과 대용량 파일 정렬 → **외부 K-way 병합 정렬** (청크 분할 정렬 후 크기 `K` 최소 힙 스트림 병합)
   * 무한 스트림에서 상위 `K`개 유지 → **크기 `K` 최소 힙** (`heap[0]` 문지기, `O(K)` 메모리)
   * 정적 인메모리 배열에서 `K`번째 원소 즉시 추출 → **무작위 3-Way Quickselect** (기대 `O(N)` 시간, `O(1)` 공간)

4. **실시간 삽입·삭제 와중에 정렬 순서 유지 또는 문자열 매칭이 필요한가?**
   * 단일 스레드 읽기 탐색 최우선 → **AVL Tree** / 빈번한 삽입·삭제 회전 상한(`<= 3`회) 제어 → **Red-Black Tree**
   * 멀티스레드 락프리(CAS) 동시 쓰기 및 범위 순회 → **SkipList** (디스크 스토리지는 페이지 기반 **B+Tree**)
   * 사전 크기 무관 문자열 접두사·라우트 매칭 → **압축 기수 트리 (Radix Tree)**
   * 긴 본문 내 단일 패턴 선형 검색 → **KMP (`LPS` 배열)** / 다중 금칙어 동시 스캔 → **Aho-Corasick**

5. **정점 간 연결성, 실행 순서 의존성, 최단 경로를 구하는가?**
   * 무방향 동적 간선 추가 및 연결 요소 판별 / Kruskal MST → **Union-Find** (랭크 합치기 + 반복문 경로 압축; 롤백 필요 시 경로 압축 제외)
   * 방향 그래프(DAG) 작업 스케줄링 및 병렬 실행 배치 추출 → **Kahn 진입차수 위상 정렬** (`처리 수 < |V|` 시 사이클)
   * 방향 그래프에서 다이아몬드 합류 오탐 없이 정확한 순환 고리 경로 추적 → **3색 DFS** (`GRAY` 활성 조상 역방향 간선 포착)
   * 가중치 그래프 최단 경로: 모든 간선 `w >= 0` → **이진 힙 Dijkstra** / 음수 간선 포함 또는 음수 사이클 탐지 → **Bellman-Ford** (`|V|`번째 완화 검사)

6. **다단계 의사결정 최적화 및 지수 시간(`NP-Hard`) 장벽에 부딪혔는가?**
   * 지역 최적 선택을 넣어도 해가 나빠지지 않음을 **교환 논증**으로 증명 가능 → **Greedy**
   * 현재 선택이 미래 제약을 비선형적으로 바꿔 부분 문제가 중첩됨 → **DP** (직전 행만 참조 시 역순 **롤링 배열**로 공간 압축)
   * 알려진 `NP-Complete` 문제 `A`가 내 문제 `B`로 환원(`A <=_p B`)됨 → 엄밀해 완전 탐색 즉시 중단 후 **트리/DAG 제약 축소, FFD 등 보장된 근사, 또는 LP 완화 + 쌍대성(`b^T y <= OPT <= c^T x_hat`) 기반 조기 종료 솔버**로 전환

---

## 부록 B. 프로덕션 7대 알고리즘 장애 패턴 & 방어 불변식 대조표

실무 코드 리뷰와 시스템 설계 면접에서 가장 빈번하게 지적되는 치명적 안티패턴과 방어선입니다.

| 장애 증상 | 근본 발생 메커니즘 (안티패턴) | 결정적 방어 불변식 |
| :--- | :--- | :--- |
| **경계 스래싱 (`O(N)` 연속 복사)** | 동적 배열을 `100%`에 2배 확장하고 `50%` 되자마자 즉시 절반 축소 | 축소 임계치를 **`25%` (`size <= cap // 4`)**로 낮춰 히스테리시스 여유 확보 |
| **해시 맵 `O(M)` 전체 순회 퇴화** | 개방 주소법에서 활성 원소(`size`)만 보고 리해싱해 배열이 `TOMBSTONE`으로 포화 | 리해싱 임계치를 반드시 **`활성 원소 + TOMBSTONE` (`used`)** 합계로 산정 |
| **단일 요청 CPU 코어 마비 (DoS)** | 무시드 해시 테이블에 충돌 키 대량 주입(HashDoS) 또는 음수 간선 그래프에 재방문 허용 변형 Dijkstra 투입(`O(2^V)`) | 프로세스 기동 시 **CSPRNG 난수 시드 해시** 강제, 음수 가중치 가능 시 즉시 **Bellman-Ford** 전환 |
| **1칸 구간 영구 무한 루프** | 닫힌 구간 `[lo, hi]` 이분 탐색에서 내림 중점과 `lo = mid` 갱신 혼용 (또는 실수 고정 `eps` 비교) | **반열린 구간 `[lo, hi)` + `hi = mid` / `lo = mid + 1`** 고정, 실수 탐색은 고정 횟수 루프 |
| **컨테이너 OOM Kill** | 스트림 Top-K에서 `N`개 전체 최대 힙 생성, 100GB 파일 인메모리 정렬, 2차원 DP 테이블 전체 할당 | **크기 `K` 최소 힙**(`O(K)`), **외부 K-way 병합**, **1차원 역순 롤링 배열**(`O(W)`) 적용 |
| **런타임 `StackOverflow` 즉사** | 비대칭 피벗 QuickSort, 수만 노드 재귀 DFS 위상 정렬·재귀 `find` 경로 압축 | **작은 파티션만 재귀 호출**(큰 쪽 루프 처리), **반복문 Kahn 알고리즘 및 2-패스 반복 `find`** 사용 |
| **다중 중복 원소 `O(N^2)` 퇴화** | 동일 값이 대량 포함된 배열에 고정 피벗 또는 2-Way 파티션 Quickselect 적용 | **무작위 피벗 + 3-Way 파티션 (`<, ==, >`)** 결합으로 중복 구간 일괄 점프 |

---

## 부록 C. 웹 개발자 코딩 테스트 & Node.js 실무용 표준 스켈레톤 (TypeScript)

Python에는 `collections.deque`와 `heapq`가 내장되어 있지만 JS/TS에는 두 구조가 표준 라이브러리에 없습니다. 프론트엔드/Node.js 라이브 코딩 면접과 워커 구현에서 즉시 복사·작성할 수 있는 최소 표준 구현체입니다.

```typescript
/**
 * 1. 상각 O(1) 양끝 연산을 보장하는 2의 거듭제곱 원형 버퍼 데크 (Array.shift() O(N) 대체용)
 * - BFS 큐, Kahn 위상 정렬, 단조 데크 슬라이딩 윈도우에 공통 사용
 */
export class RingDeque<T> {
  private buf: (T | undefined)[];
  private head = 0;
  private size = 0;

  constructor(initialCap = 16) {
    let cap = 4;
    while (cap < initialCap) cap <<= 1;
    this.buf = new Array<T | undefined>(cap);
  }

  get length(): number {
    return this.size;
  }

  pushBack(val: T): void {
    if (this.size === this.buf.length) this.resize(this.buf.length * 2);
    const tail = (this.head + this.size) & (this.buf.length - 1);
    this.buf[tail] = val;
    this.size++;
  }

  popFront(): T {
    if (this.size === 0) throw new RangeError("popFront from empty RingDeque");
    const val = this.buf[this.head]!;
    this.buf[this.head] = undefined; // GC 참조 해제
    this.head = (this.head + 1) & (this.buf.length - 1);
    this.size--;
    if (this.buf.length > 16 && this.size <= this.buf.length >> 2) {
      this.resize(this.buf.length >> 1); // 25% 이하 시 축소 (히스테리시스)
    }
    return val;
  }

  popBack(): T {
    if (this.size === 0) throw new RangeError("popBack from empty RingDeque");
    this.size--;
    const tail = (this.head + this.size) & (this.buf.length - 1);
    const val = this.buf[tail]!;
    this.buf[tail] = undefined;
    if (this.buf.length > 16 && this.size <= this.buf.length >> 2) {
      this.resize(this.buf.length >> 1);
    }
    return val;
  }

  peekFront(): T {
    if (this.size === 0) throw new RangeError("Empty RingDeque");
    return this.buf[this.head]!;
  }

  peekBack(): T {
    if (this.size === 0) throw new RangeError("Empty RingDeque");
    return this.buf[(this.head + this.size - 1) & (this.buf.length - 1)]!;
  }

  private resize(newCap: number): void {
    const next = new Array<T | undefined>(newCap);
    const mask = this.buf.length - 1;
    for (let i = 0; i < this.size; i++) {
      next[i] = this.buf[(this.head + i) & mask];
    }
    this.buf = next;
    this.head = 0;
  }
}

/**
 * 2. 비교 함수 주입형 배열 기반 이진 최소 힙 (O(log N) push / pop / replace)
 * - 스트리밍 Top-K, 외부 K-way 병합, Dijkstra 우선순위 큐에 공통 사용
 */
export class MinHeap<T> {
  private data: T[] = [];

  constructor(private readonly compare: (a: T, b: T) => number) {}

  get size(): number {
    return this.data.length;
  }

  peek(): T | undefined {
    return this.data[0];
  }

  push(val: T): void {
    this.data.push(val);
    this.siftUp(this.data.length - 1);
  }

  pop(): T {
    if (this.data.length === 0) throw new RangeError("pop from empty MinHeap");
    const top = this.data[0];
    const last = this.data.pop()!;
    if (this.data.length > 0) {
      this.data[0] = last;
      this.siftDown(0);
    }
    return top;
  }

  replaceTop(val: T): T {
    if (this.data.length === 0) throw new RangeError("replaceTop on empty MinHeap");
    const top = this.data[0];
    this.data[0] = val;
    this.siftDown(0); // pop + push 대신 단일 sift-down 1회로 최적화
    return top;
  }

  private siftUp(idx: number): void {
    while (idx > 0) {
      const parent = (idx - 1) >>> 1;
      if (this.compare(this.data[idx], this.data[parent]) >= 0) break;
      [this.data[idx], this.data[parent]] = [this.data[parent], this.data[idx]];
      idx = parent;
    }
  }

  private siftDown(idx: number): void {
    const n = this.data.length;
    while (true) {
      let smallest = idx;
      const left = idx * 2 + 1;
      const right = left + 1;
      if (left < n && this.compare(this.data[left], this.data[smallest]) < 0) {
        smallest = left;
      }
      if (right < n && this.compare(this.data[right], this.data[smallest]) < 0) {
        smallest = right;
      }
      if (smallest === idx) break;
      [this.data[idx], this.data[smallest]] = [this.data[smallest], this.data[idx]];
      idx = smallest;
    }
  }
}
```
