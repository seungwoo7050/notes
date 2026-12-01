# TypeScript — 핵심 자료구조, O(1) LRU/TTL 캐시 및 비동기 동시성 제어

> **기준 환경**: TypeScript 5.7+ · Node.js 22+ · Vitest 3
> **선행 원리 노트**: [js-ts.md](../../languages/js-ts.md#value-vs-reference-memory-boundary) (구획 1~5) · [algorithms.md](../../cs/algorithms.md#cost-model-cache-locality-and-invariants)

## 이 문서의 목적

**프레임워크 없이 TypeScript만으로 자료구조와 비동기 제어를 직접 구현하고, 각 방어가 어떤 장애를 막는지 설명할 수 있게 되는 것이 목적이다.** 연결 리스트와 구간 병합부터 LRU·TTL 캐시, 진행 중 요청 공유, 동시성 제한 풀, 트리 변환까지 순수 TypeScript 모듈로 만들고, 같은 원칙이 테스트·운영 환경에서 어떻게 달라지는지 비교한다.

| 용도 | 읽는 방법 |
| :--- | :--- |
| 기본기 학습 | 0장부터 순서대로 읽고, 코드를 파일로 옮겨 테스트를 돌린다. |
| 라이브 코딩·면접 대비 | 각 장의 한 줄 요약, 오답 해부, 확인 문제를 읽고 코드를 보지 않고 다시 구현한다. 종합 실습과 면접 꼬리질문으로 마무리한다. |
| 실무 참고 | [선택 치트시트](#선택-치트시트)에서 상황을 찾아 해당 절로 이동한다. |

**대상 독자**: 프로그래밍 경험은 있지만 TypeScript나 이 주제가 처음이거나 한동안 쓰지 않아 잊은 사람. 변수·함수·클래스 문법은 설명하지 않는다. 이미 아는 장은 건너뛰어도 된다.

### 채용 공고의 문구가 실제로 묻는 것

- `"JS/TS 자료구조·알고리즘 기반 문제 해결 및 라이브 코딩"`
- `"`O(1)` 인메모리 캐시(LRU/TTL), 비동기 워커 풀·백오프 제어 및 재현 테스트"`

이런 과제에서 자주 실패하는 지점은 문법이 아니라 **시간 복잡도, 메모리 누수, 경계값**이다. 예를 들어 캐시 순서를 배열 `indexOf` + `splice`로 관리하면 용량이 커질수록 한 번의 조회가 선형으로 느려진다. `Date.now()`를 클래스 안에 박아 둔 TTL 저장소는 테스트가 `setTimeout` 대기에 묶이고 만료 경계(`now >= expiresAt`)가 흔들린다. 비동기 결과를 완료 후에야 캐시에 넣으면 동시 요청이 모두 원본 API를 호출하고, `PATCH` 검증에서 `if (patch.age)`를 쓰면 유효한 값 `0`이 검증을 건너뛴다. 따라서 공고의 `"자료구조 및 비동기 동시성 제어 기본기"`는 다음 네 가지 방어선을 즉시 세울 수 있는지를 묻는다.

1. **`O(1)` LRU와 시계 주입 TTL 캐시**: `Map` 삽입 순서(`MapLRU`)와 보초 노드(Sentinel) 이중 연결 리스트(`LinkedLRU`)로 조회·갱신·축출을 `O(1)`에 끝낸다. `TtlStore`는 가상 시계 `now()`를 주입받아 슬라이딩 만료와 용량 상한 축출을 결정론적으로 검증한다.
2. **진행 중 Promise 공유와 동시성·타이머 정리**: `fixedMemoizeAsync`는 실행 직후 `entry.promise`를 캐시에 넣어 동시 요청을 1건으로 합치고, 실패하면 같은 항목만 삭제한다. `promisePool`·`retry`는 동시성 상한과 `AbortSignal` 취소를, `debounce`·`throttle`은 `cancel()` 시 클로저 참조(`lastArgs`, `lastThis`) 해제를 보장한다.
3. **2-Pass 트리 변환과 보조 스택 압축**: `listToTree`는 1차로 `Map`에 색인하고 순환 참조(`Cycle detected`)를 검사한 뒤 2차로 부모와 자식을 연결한다. `MinStack`은 중복 최솟값을 `{ value, count }`로 압축해 최솟값·최댓값 조회를 `O(1)`로 유지한다.
4. **반열림 경계 이분 탐색·구간 병합과 방어적 복사**: `fixedLowerBound`, `fixedUpperBound`, `merge`, `insert`는 반열림 구간(`[lo, hi)`, `[s, e)`)과 `!(s <= e)` 검사로 빈 구간·역전·`NaN`을 차단한다. 2단계 튜플 복사와 화이트리스트 기반 `fixedApplyPatch`는 호출자의 원본 객체 오염을 막는다.

| 흔한 실수 | 결과 | 다루는 곳 |
| :--- | :--- | :--- |
| 캐시 순서를 배열 `indexOf` + `splice`로 관리 | 용량이 커질수록 조회가 느려진다 | 3장 |
| TTL 저장소에 `Date.now()`를 하드코딩 | 테스트가 느려지고 만료 경계가 흔들린다 | 3장, 6장 |
| 비동기 결과를 완료 후에야 캐시에 저장 | 동시 요청이 모두 원본 API를 호출한다 | 4장 |
| `if (patch.age)`로 필드 존재를 검사 | 유효한 값 `0`이 무시된다 | 2장 |
| 구간의 끝점 포함 여부를 정하지 않음 | 맞닿은 구간이 잘못 합쳐지거나 갈라진다 | 1장, 6장 |

## 목차

- [0장. 시작하기](#0장-시작하기)
- [1장. 기본 컬렉션, 스택, 구간](#1장-기본-컬렉션-스택-구간)
- [2장. 이분 탐색, 불변성, QA](#2장-이분-탐색-불변성-qa)
- [3장. 캐시: LRU와 TTL](#3장-캐시-lru와-ttl)
- [4장. 비동기와 동시성 제어](#4장-비동기와-동시성-제어)
- [5장. 트리와 객체 순회](#5장-트리와-객체-순회)
- [6장. 환경별 변주: 같은 원칙, 다른 환경](#6장-환경별-변주-같은-원칙-다른-환경)
- [종합 실습: `TtlLruCache`](#종합-실습-ttllrucache)
- [면접 꼬리질문](#면접-꼬리질문)
- [선택 치트시트](#선택-치트시트)

---

<a id="ch0-getting-started"></a>
## 0장. 시작하기

### 0.1 설정 파일, 검증 명령, 도구가 해 주지 않는 것

```bash
mkdir ts-core
cd ts-core
npm init -y
npm pkg set 'type=module' 'scripts.typecheck=tsc --noEmit' 'scripts.test=vitest run' 'scripts.test:watch=vitest' 'scripts.bench=tsx bench/lru-bench.ts'
npm install -D typescript@^5.7.0 vitest@^3.0.0 tsx@^4.0.0 @types/node@^22.0.0
mkdir -p src test bench
```

```text
ts-core/
├── package.json
├── tsconfig.json
├── src/        # 구현
├── test/       # Vitest 테스트
└── bench/      # 성능 비교 스크립트
```

```json
{
  "name": "ts-core",
  "private": true,
  "type": "module",
  "scripts": {
    "typecheck": "tsc --noEmit",
    "test": "vitest run",
    "test:watch": "vitest",
    "bench": "tsx bench/lru-bench.ts"
  },
  "devDependencies": {
    "@types/node": "^22.0.0",
    "tsx": "^4.0.0",
    "typescript": "^5.7.0",
    "vitest": "^3.0.0"
  }
}
```

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022"],
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "types": ["node"],
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "noEmit": true,
    "skipLibCheck": true
  },
  "include": ["src", "test", "bench"]
}
```

```bash
npm install
npm run typecheck && npm test
```

- Vitest는 TypeScript를 실행할 때 타입 표기를 제거할 뿐 **타입 검사를 하지 않는다**. 그래서 `typecheck`를 따로 돌린다.
- `noUncheckedIndexedAccess`를 켜면 `arr[i]`의 타입이 `T | undefined`가 된다. 코드의 `!`는 "앞의 조건 때문에 값이 반드시 있다"는 표시다.
- 타입은 실행 중에는 사라진다. 외부에서 들어오는 값은 `Number.isInteger`, `'age' in patch` 같은 **런타임 검사**가 필요하다.
- 타입 검사기는 `0`, `NaN`, 빈 문자열 같은 경계값이 들어왔을 때의 동작을 대신 검증해 주지 않는다. 경계값은 테스트로 고정한다.

### 0.2 용어

| 용어 | 뜻 |
| :--- | :--- |
| `O(1)` | 데이터가 늘어도 작업량이 거의 일정하다. |
| `O(log N)` | 데이터가 2배가 되면 작업이 한 단계 늘어난다. |
| `O(N)` | 데이터에 비례해 작업이 늘어난다. |
| `Map` | 키-값 저장소. 키를 **넣은 순서**를 기억한다. 조회·삽입·삭제는 평균적으로 데이터 크기에 거의 영향받지 않는다. |
| `Set` | 중복 없는 값의 모음. 포함 여부를 빠르게 확인한다. |
| `#field` | 클래스 밖에서 접근할 수 없는 비공개 필드. |
| 반열림 구간 `[s, e)` | `s`는 포함하고 `e`는 포함하지 않는 구간. 길이는 `e - s`다. |
| Promise | 나중에 성공(resolve)하거나 실패(reject)하는 작업을 나타내는 객체. |
| 클로저 | 함수가 기억하는 바깥 변수. 참조가 남아 있으면 가비지 컬렉터가 회수하지 못한다. |

---

<a id="ch1-collections-stack-intervals"></a>
## 1장. 기본 컬렉션, 스택, 구간

> **한 줄 요약**: 필요한 조회가 무엇인지 먼저 정하고, 그 조회를 싸게 만드는 구조를 고른다.

### 1.1 연결 리스트

배열은 맨 앞 원소를 빼면 나머지를 당겨야 한다. 연결 리스트는 각 원소(노드)가 다음 노드를 가리키므로 **포인터만 바꿔** 앞에서 빼거나 뒤에 붙인다.

```ts
// src/linked-list.ts
type ListNode<T> = { value: T; next: ListNode<T> | null };

export class LinkedList<T> {
  #head: ListNode<T> | null = null;
  #tail: ListNode<T> | null = null;
  #size = 0;

  get size(): number {
    return this.#size;
  }

  pushFront(value: T): void {
    const node: ListNode<T> = { value, next: this.#head };
    this.#head = node;
    this.#tail ??= node;
    this.#size++;
  }

  pushBack(value: T): void {
    const node: ListNode<T> = { value, next: null };
    if (this.#tail) this.#tail.next = node;
    else this.#head = node;
    this.#tail = node;
    this.#size++;
  }

  popFront(): T | undefined {
    const node = this.#head;
    if (!node) return undefined;
    this.#head = node.next;
    if (!this.#head) this.#tail = null;
    this.#size--;
    return node.value;
  }

  reverse(): void {
    let prev: ListNode<T> | null = null;
    let cur = this.#head;
    this.#tail = this.#head;
    while (cur) {
      const next: ListNode<T> | null = cur.next;
      cur.next = prev;
      prev = cur;
      cur = next;
    }
    this.#head = prev;
  }

  toArray(): T[] {
    const out: T[] = [];
    for (let n = this.#head; n; n = n.next) out.push(n.value);
    return out;
  }
}
```

**함정**: 마지막 원소를 뺄 때 `#tail`을 `null`로 돌리지 않으면, 다음 `pushBack`이 이미 빠진 노드에 연결되어 값이 사라진다.

### 1.2 목록 비교, 애너그램, 연속 문자 압축

세 문제 모두 **"무엇을 키로 삼을 것인가"** 가 핵심이다.

```ts
// src/collections.ts
export function diffLists<T>(before: readonly T[], after: readonly T[]) {
  const a = new Set(before);
  const b = new Set(after);
  return {
    added: [...b].filter((x) => !a.has(x)),
    removed: [...a].filter((x) => !b.has(x)),
    common: [...a].filter((x) => b.has(x)),
  };
}

export function groupAnagrams(words: readonly string[]): string[][] {
  const groups = new Map<string, string[]>();
  for (const word of words) {
    const key = [...word.normalize('NFC')].sort().join('');
    const group = groups.get(key);
    if (group) group.push(word);
    else groups.set(key, [word]);
  }
  return [...groups.values()];
}

export type Run = [char: string, count: number];

export function encodeRuns(text: string): Run[] {
  const runs: Run[] = [];
  for (const ch of text) {
    const last = runs[runs.length - 1];
    if (last && last[0] === ch) last[1]++;
    else runs.push([ch, 1]);
  }
  return runs;
}

export function decodeRuns(runs: readonly Run[]): string {
  return runs.map(([ch, n]) => ch.repeat(n)).join('');
}
```

| 함수 | 복잡도 | 주의점 |
| :--- | :--- | :--- |
| `diffLists` | `O(N + M)` | 중복은 하나로 합쳐진다. 객체는 내용이 아니라 **참조**로 비교한다. |
| `groupAnagrams` | 단어 수 W, 길이 L일 때 `O(W · L log L)` | `normalize('NFC')`로 조합형과 완성형 한글을 같은 글자로 맞춘다. |
| `encodeRuns` | `O(N)` | `"a3"` 같은 문자열 대신 튜플을 써서 입력에 숫자가 있어도 모호하지 않다. |

`for...of`와 `[...word]`는 코드 포인트 단위로 순회하므로 대부분의 이모지가 반으로 쪼개지지 않는다. 다만 여러 코드 포인트로 된 결합 이모지는 나뉜다.

### 1.3 최솟값·최댓값을 바로 주는 스택 `MinStack`

스택의 최솟값을 매번 훑으면 `O(N)`이다. **최솟값 기록용 보조 스택**을 두면 `O(1)`에 읽는다. 같은 값이 반복되면 새 기록을 쌓지 않고 `count`만 올려 공간을 아낀다. 최댓값도 같은 방식의 보조 스택으로 관리한다.

```ts
// src/min-stack.ts
export type StackRecord = { value: number; count: number };

export class MinStack {
  #items: number[] = [];
  #mins: StackRecord[] = [];
  #maxs: StackRecord[] = [];

  get size(): number {
    return this.#items.length;
  }

  get minHistorySize(): number {
    return this.#mins.length;
  }

  static #record(stack: StackRecord[], value: number, better: (a: number, b: number) => boolean): void {
    const last = stack[stack.length - 1];
    if (last === undefined || better(value, last.value)) {
      stack.push({ value, count: 1 });
    } else if (value === last.value) {
      last.count++;
    }
  }

  static #unrecord(stack: StackRecord[], value: number): void {
    const last = stack[stack.length - 1];
    if (last !== undefined && last.value === value && --last.count === 0) {
      stack.pop();
    }
  }

  push(value: number): void {
    // NaN은 자기 자신과도 같지 않아 pop 때 기록을 지울 수 없으므로 입구에서 막는다.
    if (Number.isNaN(value)) throw new RangeError('NaN is not allowed');
    this.#items.push(value);
    MinStack.#record(this.#mins, value, (a, b) => a < b);
    MinStack.#record(this.#maxs, value, (a, b) => a > b);
  }

  pop(): number | undefined {
    if (this.#items.length === 0) return undefined;
    const value = this.#items.pop()!;
    MinStack.#unrecord(this.#mins, value);
    MinStack.#unrecord(this.#maxs, value);
    return value;
  }

  getMin(): number | undefined {
    return this.#mins[this.#mins.length - 1]?.value;
  }

  getMax(): number | undefined {
    return this.#maxs[this.#maxs.length - 1]?.value;
  }
}
```

**추적**: `push(5), push(2), push(7), push(2)` 뒤에 `pop()`

| 단계 | `#mins` (값×횟수) | `#maxs` | `getMin()` |
| :--- | :--- | :--- | :--- |
| `push(5)` | 5×1 | 5×1 | 5 |
| `push(2)` | 5×1, 2×1 | 5×1 | 2 |
| `push(7)` | 5×1, 2×1 | 5×1, 7×1 | 2 |
| `push(2)` | 5×1, 2×2 | 5×1, 7×1 | 2 |
| `pop()` | 5×1, 2×1 | 5×1, 7×1 | 2 |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `last.count++` | 중복된 `2` 중 하나만 빠졌는데 `#mins`에서 `2`가 통째로 사라져 `getMin()`이 `5`를 반환한다. |
| `--last.count === 0`일 때만 `pop` | 무조건 기록을 지우면 위와 같은 증상이 생긴다. |
| `{ value, count }` 압축 | 같은 최솟값이 1만 번 들어오면 보조 스택에도 1만 개가 쌓인다. 압축하면 `minHistorySize`는 `1`이다. |
| `NaN` 입력 차단 | `NaN`은 기록에 들어가면 `value === last.value`가 항상 거짓이라 `pop`으로 지울 수 없다. |

### 1.4 구간 병합과 삽입

예약 시간처럼 겹치는 구간을 합치는 문제다. **끝점이 맞닿으면 겹치는가**를 먼저 정해야 한다.

- 닫힌 구간: `[1, 3]`과 `[3, 5]`는 `3`을 공유하므로 합친다.
- 반열림 구간: `[1, 3)`과 `[3, 5)`는 공유하는 점이 없으므로 합치지 않는다. `[4, 4)`는 원소가 없는 빈 구간이다.

```ts
// src/intervals.ts
export type Interval = [start: number, end: number];
export type IntervalOptions = { halfOpen?: boolean };

function validate(intervals: Interval[]): void {
  for (const [s, e] of intervals) {
    if (!(s <= e)) throw new RangeError(`invalid interval [${s}, ${e}]`);
  }
}

function overlaps(a: Interval, b: Interval, halfOpen: boolean): boolean {
  return halfOpen ? b[0] < a[1] : b[0] <= a[1];
}

export function merge(intervals: Interval[], options: IntervalOptions = {}): Interval[] {
  const halfOpen = options.halfOpen === true;
  validate(intervals);
  const sorted = intervals
    .filter(([s, e]) => !(halfOpen && s === e))
    .map(([s, e]): Interval => [s, e])
    .sort((a, b) => a[0] - b[0]);

  const result: Interval[] = [];
  for (const cur of sorted) {
    const last = result[result.length - 1];
    if (last !== undefined && overlaps(last, cur, halfOpen)) {
      last[1] = Math.max(last[1], cur[1]);
    } else {
      result.push(cur);
    }
  }
  return result;
}

/** 전제: intervals는 시작점 순으로 정렬되어 있고 서로 겹치지 않는다. O(N) */
export function insert(intervals: Interval[], next: Interval, options: IntervalOptions = {}): Interval[] {
  const halfOpen = options.halfOpen === true;
  validate(intervals);
  validate([next]);

  const isEmpty = ([s, e]: Interval) => halfOpen && s === e;
  const source = intervals.filter((i) => !isEmpty(i));
  if (isEmpty(next)) return source.map(([s, e]): Interval => [s, e]);

  let [start, end] = next;
  const before: Interval[] = [];
  const after: Interval[] = [];

  for (const [s, e] of source) {
    if (halfOpen ? e <= start : e < start) before.push([s, e]);
    else if (halfOpen ? end <= s : end < s) after.push([s, e]);
    else {
      start = Math.min(start, s);
      end = Math.max(end, e);
    }
  }
  return [...before, [start, end], ...after];
}
```

**추적**: `merge([[1, 3], [3, 5], [4, 4]], { halfOpen: true })`

1. 검증을 통과한다.
2. `[4, 4)`는 빈 구간이므로 `filter`에서 제거된다.
3. `[1, 3)`과 `[3, 5)`는 `overlaps`가 `3 < 3`, 곧 `false`를 반환하므로 합쳐지지 않는다.
4. 결과는 `[[1, 3], [3, 5]]`다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `s > e` 대신 `!(s <= e)` | `NaN`과의 크기 비교는 모두 `false`라서 `s > e`는 `[NaN, 3]`을 통과시킨다. |
| `.map(([s, e]) => [s, e])`로 안쪽 튜플까지 복사 | 바깥 배열만 복사하면 `last[1] = ...` 대입이 호출자의 원본 튜플을 바꾼다. |
| 반열림 모드에서 빈 구간 제거 | `[4, 4)` 같은 길이 0 구간이 결과에 남아 슬롯 계산이 틀어진다. |

### 1.5 오답 해부: 얕은 복사와 빈 구간

```ts
// 잘못된 코드: 바깥 배열만 복사하고, 빈 구간도 거르지 않는다
function buggyMergeHalfOpen(intervals: [number, number][]): [number, number][] {
  const sorted = [...intervals].sort((a, b) => a[0] - b[0]);
  const res: [number, number][] = [];
  for (const cur of sorted) {
    const last = res[res.length - 1];
    if (last && cur[0] < last[1]) {
      last[1] = Math.max(last[1], cur[1]); // 원본 튜플 [1, 3]까지 함께 변경된다
    } else {
      res.push(cur);
    }
  }
  return res;
}
```

장애 순서는 다음과 같다.

| 시점 | 벌어지는 일 |
| :--- | :--- |
| t0 | 호출자가 `const orig = [[1, 3], [2, 6], [8, 8]]`를 넘긴다. |
| t1 | `last[1] = 6`이 실행되면서 호출자의 `orig[0]`이 `[1, 6]`으로 바뀐다. |
| t2 | 결과는 `[[1, 6], [8, 8]]`이다. 빈 구간 `[8, 8)`이 남아 예약 슬롯 계산이 깨진다. |

### 1.6 테스트

```ts
// test/chapter1.test.ts
import { describe, expect, test } from 'vitest';
import { LinkedList } from '../src/linked-list';
import { decodeRuns, encodeRuns, groupAnagrams } from '../src/collections';
import { MinStack } from '../src/min-stack';
import { insert, merge, type Interval } from '../src/intervals';

describe('chapter 1', () => {
  test('LinkedList: 비운 뒤에도 다시 쓸 수 있다', () => {
    const list = new LinkedList<number>();
    list.pushBack(1);
    list.popFront();
    list.pushBack(2);
    list.pushBack(3);
    list.reverse();
    expect(list.toArray()).toEqual([3, 2]);
  });

  test('애너그램과 압축', () => {
    expect(groupAnagrams(['eat', 'tea', 'tan'])).toEqual([['eat', 'tea'], ['tan']]);
    expect(decodeRuns(encodeRuns('aaa11b'))).toBe('aaa11b');
  });

  test('MinStack: 중복 최솟값', () => {
    const s = new MinStack();
    [5, 2, 7, 2].forEach((v) => s.push(v));
    s.pop();
    expect(s.getMin()).toBe(2);
    expect(s.getMax()).toBe(7);
    expect(() => s.push(NaN)).toThrow(RangeError);
  });

  test('merge: 경계와 원본 불변', () => {
    const input: Interval[] = [[1, 3], [3, 5], [4, 4]];
    expect(merge(input)).toEqual([[1, 5]]);
    expect(merge(input, { halfOpen: true })).toEqual([[1, 3], [3, 5]]);
    expect(input).toEqual([[1, 3], [3, 5], [4, 4]]);
    expect(() => merge([[NaN, 3]])).toThrow(RangeError);
  });

  test('insert: 걸치는 구간을 하나로', () => {
    expect(insert([[1, 2], [5, 7], [9, 10]], [2, 6])).toEqual([[1, 7], [9, 10]]);
  });
});
```

<details>
<summary><strong>확인 문제 (1장)</strong></summary>

1. `merge([[1, 3], [3, 5]])`는 `halfOpen` 값에 따라 어떻게 달라지는가?
2. `validate`에서 `if (!(s <= e))`를 쓰는 이유는 무엇인가?
3. `MinStack`에 `3`을 1만 번 넣으면 `minHistorySize`는 얼마인가?

**해답**

1. `false`(기본)면 `[[1, 5]]`, `true`면 `[[1, 3], [3, 5]]`다.
2. `NaN` 비교는 항상 `false`이므로 부정 조건이어야 `NaN`이 걸린다.
3. `1`이다. 기록 하나의 `count`가 10000이 된다.

</details>

---

<a id="ch2-binary-search-immutability-qa"></a>
## 2장. 이분 탐색, 불변성, QA

> **한 줄 요약**: 경계의 포함 여부를 하나로 고정하고, 호출자의 데이터는 바꾸지 않는다.

### 2.1 lower bound와 upper bound

**정렬된 배열**에서 탐색 범위를 절반씩 줄이면 `O(log N)`이다.

- `fixedLowerBound`: `target` **이상**인 첫 위치
- `fixedUpperBound`: `target`보다 **큰** 첫 위치

```ts
// src/search.ts
export function fixedLowerBound<T>(arr: T[], target: T): number {
  let lo = 0;
  let hi = arr.length;
  while (lo < hi) {
    const mid = lo + Math.floor((hi - lo) / 2);
    if (arr[mid]! < target) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

export function fixedUpperBound<T>(arr: T[], target: T): number {
  let lo = 0;
  let hi = arr.length;
  while (lo < hi) {
    const mid = lo + Math.floor((hi - lo) / 2);
    if (arr[mid]! <= target) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

/** 닫힌 범위 [from, to]에 속한 원소 수 */
export function countInRange<T>(arr: T[], from: T, to: T): number {
  if (from > to) return 0;
  return fixedUpperBound(arr, to) - fixedLowerBound(arr, from);
}
```

탐색 범위를 `[lo, hi)`로 잡았기 때문에 빈 배열은 바로 `0`을, 모든 원소보다 큰 값은 `arr.length`를 반환한다. 두 함수의 차이는 `<`와 `<=` 하나뿐이다.

```text
index:  0  1  2  3  4  5  6
value:  1  2  4  4  4  6  9
              ↑        ↑
     lowerBound(4)=2   upperBound(4)=5   → 개수 5 - 2 = 3
```

### 2.2 응용: 접속 기록 `AccessLog`

"어떤 사용자가 `[from, to)` 사이에 몇 번 접속했는가"를 묻는다. 사용자별로 시각을 순서대로 쌓으면 이분 탐색으로 셀 수 있다.

```ts
// src/access-log.ts
import { fixedLowerBound } from './search';

export class AccessLog {
  #byUser = new Map<string, number[]>();

  /** 전제: 같은 사용자의 기록은 시간순으로 들어온다. */
  record(userId: string, at: number): void {
    if (!Number.isFinite(at)) throw new RangeError(`at: ${at}`);
    const times = this.#byUser.get(userId) ?? [];
    const last = times[times.length - 1];
    if (last !== undefined && at < last) throw new RangeError('out-of-order record');
    times.push(at);
    this.#byUser.set(userId, times);
  }

  count(userId: string, from: number, to: number): number {
    const times = this.#byUser.get(userId) ?? [];
    return Math.max(0, fixedLowerBound(times, to) - fixedLowerBound(times, from));
  }

  top(k: number): Array<{ userId: string; total: number }> {
    return [...this.#byUser]
      .map(([userId, times]) => ({ userId, total: times.length }))
      .sort((a, b) => b.total - a.total || a.userId.localeCompare(b.userId))
      .slice(0, Math.max(0, k));
  }
}
```

- `record`는 `O(1)`, `count`는 `O(log N)`, `top`은 사용자 수 U에 대해 `O(U log U)`다.
- 순서가 보장되지 않는 환경이라면 `fixedUpperBound` 위치에 `splice`로 삽입한다. 삽입은 `O(N)`이 된다.

### 2.3 원본을 지키는 부분 수정 `fixedApplyPatch`

HTTP `PATCH`는 **보낸 필드만** 수정한다. 따라서 "값이 참인가"가 아니라 "필드가 있는가"를 검사해야 한다. 먼저 잘못된 코드를 본다.

```ts
// 잘못된 코드
export function buggyApplyPatch(user: User, patch: Record<string, unknown>): User {
  const next = Object.assign(user, patch) as User; // ① 검증 전에 원본을 덮어쓴다

  if (patch.email) {                               // ② '' 는 검사를 건너뛴다
    const email = String(patch.email);
    if (!email.includes('@')) throw new ValidationError('email');
    next.email = email.toLowerCase();
  }

  if (patch.age) {                                 // ③ 0, null, NaN 같은 falsy 값은 건너뛴다
    const age = patch.age as number;
    if (!Number.isInteger(age) || age < 0 || age > 150) throw new ValidationError('age');
  }
  return next;
}
```

장애 순서는 다음과 같다.

| 시점 | 벌어지는 일 |
| :--- | :--- |
| t0 | `{ id: 999, age: 0, email: '' }` 패치가 들어온다. |
| t1 | `Object.assign(user, patch)`가 원본 `user.id`를 `999`로 즉시 덮어쓴다. |
| t2 | `patch.email`이 빈 문자열이라 검사를 건너뛰고, 빈 이메일이 저장된다. |
| t3 | 이후 `{ age: -5 }`나 `{ email: 'bad' }`로 예외가 나도, 그때는 이미 원본에 값이 들어간 뒤다. |

`age: 0`과 `age: NaN`은 falsy라서 검사 없이 지나간다. 고친 코드는 다음과 같다.

```ts
// src/patch.ts
export type User = {
  id: number;
  name: string;
  email: string;
  age: number | null;
  tags: string[];
  updatedAt: number;
};

export class ValidationError extends Error {
  constructor(field: string) {
    super(`invalid field: ${field}`);
    this.name = 'ValidationError';
  }
}

export function fixedApplyPatch(user: User, patch: Record<string, unknown>, now = Date.now()): User {
  const updated: User = {
    ...user,
    tags: [...user.tags],
    updatedAt: now,
  };

  if ('name' in patch) {
    const name = patch.name;
    if (typeof name !== 'string') throw new ValidationError('name');
    const trimmed = name.trim();
    if (trimmed.length < 1 || trimmed.length > 20) throw new ValidationError('name');
    updated.name = trimmed;
  }

  if ('email' in patch) {
    const email = patch.email;
    if (typeof email !== 'string' || !email.includes('@')) {
      throw new ValidationError('email');
    }
    updated.email = email.toLowerCase().trim();
  }

  if ('age' in patch) {
    const age = patch.age;
    if (age !== null && (!Number.isInteger(age) || (age as number) < 0 || (age as number) > 150)) {
      throw new ValidationError('age');
    }
    updated.age = age as number | null;
  }

  if ('tags' in patch) {
    const tags = patch.tags;
    if (!Array.isArray(tags) || !tags.every((t) => typeof t === 'string')) {
      throw new ValidationError('tags');
    }
    updated.tags = [...new Set(tags)];
  }

  return updated;
}
```

**추적**: `{ age: 0, id: 999 }`가 들어오면 허용 필드가 아닌 `id`는 읽지 않는다. `'age' in patch`가 참이므로 `0`이 검증을 통과해 `updated.age`에 반영된다. 원본 `user`는 바뀌지 않는다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 먼저 복사하고 복사본만 수정 | 중간에 예외가 나도 원본이 이미 오염된다. |
| `tags`까지 따로 복사 | `{ ...user }`는 한 단계만 복사하므로 복사본과 원본이 같은 `tags` 배열을 공유한다. |
| 허용 필드만 하나씩 대입(화이트리스트) | `id` 같은 필드를 임의로 바꿀 수 있다. |
| `'age' in patch` | `age: 0`, `age: null`, `email: ''`이 "보내지 않은 값"으로 취급되어 검증을 건너뛴다. |

> 이메일 검사의 `includes('@')`는 예제를 위한 최소 조건이다. 실서비스에는 더 엄격한 검증이 필요하다.

### 2.4 불변 상태로 만드는 Undo/Redo

상태를 직접 고치지 않고 **새 객체를 만들면**, 이전 객체를 보관하는 것만으로 되돌리기가 된다.

```ts
// src/editor.ts
export type History<T> = {
  readonly past: readonly T[];
  readonly present: T;
  readonly future: readonly T[];
};

export const createHistory = <T>(present: T): History<T> => ({ past: [], present, future: [] });

export function commit<T>(h: History<T>, next: T, limit = 100): History<T> {
  if (!Number.isInteger(limit) || limit < 1) throw new RangeError(`limit: ${limit}`);
  if (Object.is(h.present, next)) return h;
  return { past: [...h.past, h.present].slice(-limit), present: next, future: [] };
}

export function undo<T>(h: History<T>): History<T> {
  if (h.past.length === 0) return h;
  return {
    past: h.past.slice(0, -1),
    present: h.past[h.past.length - 1] as T,
    future: [h.present, ...h.future],
  };
}

export function redo<T>(h: History<T>): History<T> {
  if (h.future.length === 0) return h;
  return {
    past: [...h.past, h.present],
    present: h.future[0] as T,
    future: h.future.slice(1),
  };
}
```

- 새로 `commit`하면 `future`를 비운다. 과거로 돌아가 다른 편집을 하면 이전의 "다시 실행" 경로는 의미가 없다.
- 이 코드는 상태 객체를 복사하지 않는다. 호출자가 `present`를 직접 수정하면 기록도 오염된다.
- 배열 복사 때문에 각 연산은 기록 길이에 비례한다. 그래서 `limit`을 둔다.

### 2.5 장바구니 계산 파이프라인

계산을 **소계, 할인, 배송비, 합계** 순서의 작은 순수 함수로 나누면 각 경계를 따로 검증할 수 있다. 금액은 원 단위 **정수**로 다뤄 부동소수점 오차를 피한다.

이 예제의 규칙은 다음과 같다. 할인은 퍼센트이며 원 미만은 버린다. 할인 후 금액이 50,000원 이상이면 무료 배송, 아니면 3,000원이다. 빈 장바구니는 배송비가 없다.

```ts
// src/cart.ts
export type CartItem = { price: number; quantity: number };
export type CartTotal = { subtotal: number; discount: number; shipping: number; total: number };

export const FREE_SHIPPING_FROM = 50_000;
export const SHIPPING_FEE = 3_000;

function subtotalOf(items: readonly CartItem[]): number {
  return items.reduce((sum, { price, quantity }) => {
    if (!Number.isSafeInteger(price) || price < 0) throw new RangeError(`price: ${price}`);
    if (!Number.isSafeInteger(quantity) || quantity < 1) throw new RangeError(`quantity: ${quantity}`);
    return sum + price * quantity;
  }, 0);
}

function discountOf(subtotal: number, percent: number): number {
  if (!Number.isInteger(percent) || percent < 0 || percent > 100) {
    throw new RangeError(`discountPercent: ${percent}`);
  }
  return Math.floor((subtotal * percent) / 100);
}

function shippingOf(amount: number, itemCount: number): number {
  if (itemCount === 0 || amount >= FREE_SHIPPING_FROM) return 0;
  return SHIPPING_FEE;
}

export function calculateCartTotal(items: readonly CartItem[], discountPercent = 0): CartTotal {
  const subtotal = subtotalOf(items);
  const discount = discountOf(subtotal, discountPercent);
  const discounted = subtotal - discount;
  const shipping = shippingOf(discounted, items.length);
  return { subtotal, discount, shipping, total: discounted + shipping };
}
```

### 2.6 쇼핑몰 QA: 테스트할 값 고르기

좋은 QA는 정상 값 하나가 아니라 **규칙이 바뀌는 지점**을 고른다.

| 분류 | 입력 | 기대 결과 |
| :--- | :--- | :--- |
| 빈 입력 | 상품 없음 | 모든 금액 `0` |
| 경계 바로 아래 | 49,999원 | 배송비 3,000원 |
| 경계 정각 | 50,000원 | 배송비 0원 |
| 규칙의 순서 | 50,000원에 10% 할인 | 할인 후 45,000원이므로 배송비 3,000원 |
| 반올림 | 999원에 10% 할인 | 할인 99원 |
| 잘못된 값 | 수량 `0`, 가격 `1.5`, 할인 `101` | `RangeError` |

### 2.7 테스트

```ts
// test/chapter2.test.ts
import { describe, expect, test } from 'vitest';
import { countInRange, fixedLowerBound, fixedUpperBound } from '../src/search';
import { AccessLog } from '../src/access-log';
import { fixedApplyPatch, ValidationError, type User } from '../src/patch';
import { commit, createHistory, redo, undo } from '../src/editor';
import { calculateCartTotal } from '../src/cart';

const user: User = { id: 1, name: 'Kim', email: 'k@a.com', age: 20, tags: ['a'], updatedAt: 0 };

describe('chapter 2', () => {
  test('이분 탐색 경계', () => {
    const arr = [1, 2, 4, 4, 4, 6, 9];
    expect([fixedLowerBound(arr, 4), fixedUpperBound(arr, 4), countInRange(arr, 4, 4)]).toEqual([2, 5, 3]);
    expect(fixedLowerBound([], 1)).toBe(0);
  });

  test('AccessLog는 [from, to)를 센다', () => {
    const log = new AccessLog();
    [10, 20, 30].forEach((t) => log.record('u', t));
    expect(log.count('u', 10, 30)).toBe(2);
  });

  test('PATCH: 0은 반영하고 id는 무시하며 원본은 불변', () => {
    const next = fixedApplyPatch(user, { age: 0, id: 999 }, 5);
    expect(next).toMatchObject({ id: 1, age: 0, updatedAt: 5 });
    expect(user.age).toBe(20);
    expect(() => fixedApplyPatch(user, { name: 'Lee', email: '' })).toThrow(ValidationError);
    expect(user.name).toBe('Kim');
  });

  test('undo / redo', () => {
    const h = commit(createHistory('a'), 'b');
    expect(undo(h).present).toBe('a');
    expect(redo(undo(h)).present).toBe('b');
    expect(commit(undo(h), 'c').future).toEqual([]);
  });

  test.each([
    [49_999, 0, 3_000],
    [50_000, 0, 0],
    [50_000, 10, 3_000],
  ])('가격 %i, 할인 %i%% → 배송비 %i', (price, percent, shipping) => {
    expect(calculateCartTotal([{ price, quantity: 1 }], percent).shipping).toBe(shipping);
  });
});
```

<details>
<summary><strong>확인 문제 (2장)</strong></summary>

1. `fixedLowerBound([1, 2, 4, 4, 4, 6, 9], 5)`의 반환값은?
2. `fixedApplyPatch`에서 `{ ...user }`만 하고 `tags`를 따로 복사하지 않으면 무엇이 위험한가?

**해답**

1. `5`다. `5` 이상인 첫 원소 `6`의 위치다.
2. 복사본과 원본이 같은 `tags` 배열을 가리켜, 한쪽의 `push`가 다른 쪽에도 보인다.

</details>

---

<a id="ch3-lru-and-ttl-cache"></a>
## 3장. 캐시: LRU와 TTL

> **한 줄 요약**: LRU는 "오래 안 쓴 것"을, TTL은 "시간이 지난 것"을 버린다.

- **LRU(Least Recently Used)**: 용량이 차면 가장 오래 사용하지 않은 항목을 내보낸다.
- **MRU(Most Recently Used)**: 가장 최근에 사용한 위치다.
- **TTL(Time To Live)**: 항목이 유효한 시간이다.

### 3.1 가장 간단한 구현 `MapLRU`

`Map`은 삽입 순서를 보존한다. 키를 **지우고 다시 넣으면 맨 뒤(MRU)** 로 가고, 맨 앞 키가 항상 LRU다.

```ts
// src/lru-cache.ts
export interface Cache<K, V> {
  readonly size: number;
  get(key: K): V | undefined;
  put(key: K, value: V): void;
}

function assertCapacity(capacity: number): void {
  if (!Number.isInteger(capacity) || capacity < 1) {
    throw new RangeError(`capacity must be a positive integer: ${capacity}`);
  }
}

export class MapLRU<K, V> implements Cache<K, V> {
  #capacity: number;
  #map = new Map<K, V>();

  constructor(capacity: number) {
    assertCapacity(capacity);
    this.#capacity = capacity;
  }

  get size(): number {
    return this.#map.size;
  }

  get(key: K): V | undefined {
    if (!this.#map.has(key)) return undefined;
    const value = this.#map.get(key)!;
    this.#map.delete(key);
    this.#map.set(key, value);
    return value;
  }

  put(key: K, value: V): void {
    this.#map.delete(key);
    this.#map.set(key, value);
    if (this.#map.size > this.#capacity) {
      const oldest = this.#map.keys().next().value!;
      this.#map.delete(oldest);
    }
  }
}
```

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `has`로 존재 검사 | `if (!this.#map.get(key))`로 검사하면 저장된 `0`, `false`, `""`를 캐시 미스로 착각해 재조회한다. |
| `delete` 후 `set` | 재삽입하지 않으면 읽은 키의 순서가 갱신되지 않아 자주 쓰는 항목이 먼저 축출된다. |

### 3.2 포인터로 직접 만드는 `LinkedLRU`

면접에서 "`Map`의 순서에 기대지 말라"고 하면 **해시맵 + 이중 연결 리스트**를 쓴다. 맵은 노드를 바로 찾고, 리스트는 순서를 바꾼다.

> **보초 노드(Sentinel Node)**: 리스트 양 끝에 두는 빈 가짜 노드(`#head`, `#tail`)다. 모든 실제 노드에 앞뒤 이웃이 생기므로, 첫 삽입이나 마지막 삭제를 위한 `null` 분기가 필요 없다. `capacity === 1`에서도 앞뒤 노드가 `null`이 되는 일이 없다.

같은 파일 `src/lru-cache.ts`에 이어서 작성한다.

```ts
type Node<K, V> = { key: K; value: V; prev: Node<K, V> | null; next: Node<K, V> | null };

export class LinkedLRU<K, V> implements Cache<K, V> {
  #capacity: number;
  #map = new Map<K, Node<K, V>>();
  #head: Node<K, V>;
  #tail: Node<K, V>;

  constructor(capacity: number) {
    assertCapacity(capacity);
    this.#capacity = capacity;
    this.#head = { key: undefined as unknown as K, value: undefined as unknown as V, prev: null, next: null };
    this.#tail = { key: undefined as unknown as K, value: undefined as unknown as V, prev: null, next: null };
    this.#head.next = this.#tail;
    this.#tail.prev = this.#head;
  }

  get size(): number {
    return this.#map.size;
  }

  #unlink(node: Node<K, V>): void {
    node.prev!.next = node.next;
    node.next!.prev = node.prev;
  }

  #pushFront(node: Node<K, V>): void {
    node.prev = this.#head;
    node.next = this.#head.next;
    this.#head.next!.prev = node;
    this.#head.next = node;
  }

  get(key: K): V | undefined {
    const node = this.#map.get(key);
    if (!node) return undefined;
    this.#unlink(node);
    this.#pushFront(node);
    return node.value;
  }

  put(key: K, value: V): void {
    const found = this.#map.get(key);
    if (found) {
      found.value = value;
      this.#unlink(found);
      this.#pushFront(found);
      return;
    }

    const node: Node<K, V> = { key, value, prev: null, next: null };
    this.#map.set(key, node);
    this.#pushFront(node);

    if (this.#map.size > this.#capacity) {
      const oldest = this.#tail.prev!;
      this.#unlink(oldest);
      this.#map.delete(oldest.key);
    }
  }
}
```

**추적**: `capacity = 2`

| 호출 | 리스트(왼쪽이 MRU) |
| :--- | :--- |
| 초기 | `head ↔ tail` |
| `put("a", 1)` | `head ↔ a ↔ tail` |
| `put("b", 2)` | `head ↔ b ↔ a ↔ tail` |
| `get("a")` | `head ↔ a ↔ b ↔ tail` |
| `put("c", 3)` | `head ↔ c ↔ a ↔ tail` (`b` 축출) |

`put("c", 3)`에서 `size`가 `3 > 2`가 되면 `#tail.prev`가 정확히 `b`를 가리킨다. `b`를 리스트에서 떼고 `#map.delete("b")`로 맵에서도 지운다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 기존 키 갱신 분기의 `return` | 같은 키의 노드가 하나 더 만들어지고 용량 초과 축출이 잘못 일어난다. |
| `#map.delete(oldest.key)` | 리스트에서는 사라졌지만 맵에는 남아 메모리가 샌다. |
| `#head`, `#tail` 보초 노드 | 첫 삽입과 마지막 삭제마다 `null` 분기가 필요해 코드가 길어지고 틀리기 쉽다. |

### 3.3 비교 대상 `ArrayLRU`와 벤치마크

배열로도 동작은 같지만, `indexOf`와 `splice`가 `O(N)`이다. 같은 파일에 이어서 작성한다.

```ts
export class ArrayLRU<K, V> implements Cache<K, V> {
  #capacity: number;
  #keys: K[] = []; // 앞이 LRU, 뒤가 MRU
  #values = new Map<K, V>();

  constructor(capacity: number) {
    assertCapacity(capacity);
    this.#capacity = capacity;
  }

  get size(): number {
    return this.#values.size;
  }

  #touch(key: K): void {
    const index = this.#keys.indexOf(key);
    if (index !== -1) this.#keys.splice(index, 1);
    this.#keys.push(key);
  }

  get(key: K): V | undefined {
    if (!this.#values.has(key)) return undefined;
    this.#touch(key);
    return this.#values.get(key);
  }

  put(key: K, value: V): void {
    this.#touch(key);
    this.#values.set(key, value);
    if (this.#values.size > this.#capacity) {
      this.#values.delete(this.#keys.shift()!);
    }
  }
}
```

```ts
// bench/lru-bench.ts
import { ArrayLRU, LinkedLRU, MapLRU, type Cache } from '../src/lru-cache';

const OPS = 100_000;
const implementations: Array<[string, (capacity: number) => Cache<number, number>]> = [
  ['ArrayLRU', (c) => new ArrayLRU(c)],
  ['MapLRU', (c) => new MapLRU(c)],
  ['LinkedLRU', (c) => new LinkedLRU(c)],
];

for (const capacity of [1_000, 4_000, 16_000]) {
  for (const [name, create] of implementations) {
    const cache = create(capacity);
    for (let i = 0; i < capacity; i++) cache.put(i, i);

    const start = performance.now();
    for (let i = 0; i < OPS; i++) {
      const key = (i * 7919) % (capacity * 2); // 적중과 미적중을 섞는다
      if (cache.get(key) === undefined) cache.put(key, i);
    }
    console.log(`${name}\t${capacity}\t${(performance.now() - start).toFixed(1)}ms`);
  }
}
```

`npm run bench`로 실행한다. 용량이 늘 때 `ArrayLRU`의 시간이 뚜렷하게 늘어나는지, 나머지 둘은 상대적으로 완만한지 본다. 수치는 기기와 런타임에 따라 다르며, 메모리 캐시 효과 때문에 `O(1)` 구현도 완전히 일정하지는 않다.

### 3.4 시계를 주입하는 `TtlStore`

키마다 `setTimeout`을 거는 대신, **읽을 때 만료를 확인**한다(지연 만료, Lazy Expiration). 현재 시각을 함수 `now`로 받으면 테스트에서 시간을 마음대로 움직일 수 있다.

- **슬라이딩 만료**: 읽을 때마다 만료 시각을 `현재 + ttlMs`로 연장한다.
- **용량 초과**: 만료된 항목을 먼저 청소하고, 그래도 부족하면 만료가 가장 임박한 항목을 내보낸다.

```ts
// src/ttl-store.ts
type TtlEntry<V> = { value: V; ttlMs: number; expiresAt: number };

export type TtlOptions = { now?: () => number; maxSize?: number; sliding?: boolean };

export class TtlStore<V> {
  #map = new Map<string, TtlEntry<V>>();
  #now: () => number;
  #maxSize: number;
  #sliding: boolean;

  constructor(options: TtlOptions = {}) {
    const maxSize = options.maxSize ?? Infinity;
    if (maxSize !== Infinity && (!Number.isInteger(maxSize) || maxSize < 1)) {
      throw new RangeError(`maxSize must be a positive integer: ${maxSize}`);
    }
    this.#now = options.now ?? Date.now;
    this.#maxSize = maxSize;
    this.#sliding = options.sliding ?? false;
  }

  #live(key: string): TtlEntry<V> | undefined {
    const entry = this.#map.get(key);
    if (entry === undefined) return undefined;
    if (this.#now() >= entry.expiresAt) {
      this.#map.delete(key);
      return undefined;
    }
    return entry;
  }

  #makeRoom(): void {
    if (this.#map.size < this.#maxSize) return;
    this.#purge();
    if (this.#map.size < this.#maxSize) return;
    let victim: string | undefined;
    let earliest = Infinity;
    for (const [key, entry] of this.#map) {
      if (entry.expiresAt < earliest) {
        earliest = entry.expiresAt;
        victim = key;
      }
    }
    if (victim !== undefined) this.#map.delete(victim);
  }

  #purge(): void {
    const now = this.#now();
    for (const [key, entry] of this.#map) {
      if (now >= entry.expiresAt) this.#map.delete(key);
    }
  }

  set(key: string, value: V, ttlMs: number): void {
    if (!Number.isFinite(ttlMs) || ttlMs <= 0) {
      throw new RangeError(`ttlMs must be a positive finite number: ${ttlMs}`);
    }
    const exists = this.#live(key) !== undefined;
    this.#map.delete(key);
    if (!exists) this.#makeRoom();
    this.#map.set(key, { value, ttlMs, expiresAt: this.#now() + ttlMs });
  }

  get(key: string): V | undefined {
    const entry = this.#live(key);
    if (entry === undefined) return undefined;
    if (this.#sliding) entry.expiresAt = this.#now() + entry.ttlMs;
    return entry.value;
  }

  get size(): number {
    this.#purge();
    return this.#map.size;
  }
}
```

**추적**: `sliding: true`, 가상 시계 `t`

| 시각 | 동작 | `a`의 만료 시각 |
| :--- | :--- | :--- |
| 1000 | `set("a", "alpha", 100)` | 1100 |
| 1050 | `get("a")` → `"alpha"` | 1150 |
| 1150 | `get("a")` → `undefined` | 삭제 |

**복잡도**: `get`은 `O(1)`이다. 하지만 `size`와, 가득 찬 상태의 새 키 `set`은 전체를 훑으므로 `O(N)`이다. 대량의 항목에는 만료 시각 기준의 최소 힙 같은 별도 구조를 검토한다. 지연 만료는 읽히지 않는 항목이 청소 전까지 메모리에 남는다는 점도 감수한다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `size`의 `#purge()` | 이미 만료된 키가 `size`에 그대로 합산된다. |
| `set`의 `if (!exists)` 조건 | 기존 키를 덮어쓰는데도 살아 있는 다른 키가 축출된다. |
| `now`를 주입 | `Date.now()`가 고정되어 테스트가 실제 시간 경과를 기다려야 하고 만료 경계를 재현하기 어렵다. |
| `>=` 비교 | 만료 시각 정각에 값이 한 번 더 살아 있는 것처럼 보인다. |

### 3.5 테스트

```ts
// test/chapter3.test.ts
import { describe, expect, test } from 'vitest';
import { ArrayLRU, LinkedLRU, MapLRU, type Cache } from '../src/lru-cache';
import { TtlStore } from '../src/ttl-store';

const factories: Array<[string, (capacity: number) => Cache<string, number>]> = [
  ['MapLRU', (c) => new MapLRU(c)],
  ['LinkedLRU', (c) => new LinkedLRU(c)],
  ['ArrayLRU', (c) => new ArrayLRU(c)],
];

describe.each(factories)('%s 공통 계약', (_name, create) => {
  test('기존 키를 put하면 값을 바꾸고 MRU가 된다', () => {
    const cache = create(2);
    cache.put('a', 1);
    cache.put('b', 2);
    cache.put('a', 10);
    expect(cache.size).toBe(2);
    cache.put('c', 3);
    expect(cache.get('b')).toBeUndefined();
    expect(cache.get('a')).toBe(10);
  });

  test('잘못된 용량', () => {
    expect(() => create(0)).toThrow(RangeError);
  });
});

describe('TtlStore', () => {
  test('슬라이딩 만료와 정각 경계', () => {
    let t = 1000;
    const store = new TtlStore<string>({ now: () => t, sliding: true });
    store.set('a', 'alpha', 100);
    t = 1050;
    expect(store.get('a')).toBe('alpha');
    t = 1149;
    expect(store.size).toBe(1);
    t = 1150;
    expect(store.get('a')).toBeUndefined();
  });
});
```

<details>
<summary><strong>확인 문제 (3장)</strong></summary>

1. `LinkedLRU(2)`에서 `put("a", 1)` → `put("b", 2)` → `put("a", 10)` → `put("c", 3)` 후 남는 키는?
2. 슬라이딩이 꺼진 `TtlStore`에 `t = 1000`에 `set("x", 1, 100)`을 했다. `t = 1100`의 `get("x")`는?

**해답**

1. `a`(값 10)와 `c`(값 3)다. `put("a", 10)`이 `found` 분기로 `a`를 MRU로 옮기므로 `b`가 가장 오래되어 축출된다.
2. `undefined`다. 만료 조건이 `now >= expiresAt`이므로 정각(`1100 >= 1100`)부터 만료다.

</details>

---

<a id="ch4-async-concurrency-control"></a>
## 4장. 비동기와 동시성 제어

> **한 줄 요약**: 진행 중인 작업도 상태다. 공유하고, 개수를 제한하고, 취소하고, 참조를 정리한다.

JavaScript 코드는 한 번에 한 줄씩 실행되지만, `await`에서 멈춘 작업은 **여러 개가 동시에 대기**할 수 있다. 이 장의 문제는 모두 여기서 생긴다.

```mermaid
flowchart LR
    Req["동시 요청"] --> Memo["fixedMemoizeAsync: 진행 중 요청 공유"]
    Memo -->|있음| Hit["같은 Promise 반환"]
    Memo -->|없음| Pool["promisePool: 동시 실행 수 제한"]
    Pool --> Retry["retry: 실패 시 대기 후 재시도"]
    Retry --> Origin["원본 API"]
```

### 4.1 중복 호출을 합치는 `fixedMemoizeAsync`

먼저 잘못된 코드를 본다. 결과가 **완료된 뒤에야** 저장된다.

```ts
// 잘못된 코드: 완료된 뒤에야 저장하고, 키를 args.join(',')으로 만든다
export function buggyMemoizeAsync<A extends unknown[], R>(
  fn: (...args: A) => Promise<R>,
  { ttlMs = Infinity, now = () => performance.now() }: { ttlMs?: number; now?: () => number } = {},
): (...args: A) => Promise<R> {
  const cache = new Map<string, { value: R; at: number }>();

  return async (...args: A): Promise<R> => {
    const key = args.join(',');
    const hit = cache.get(key);
    if (hit && now() - hit.at <= ttlMs) return hit.value;

    const value = await fn(...args);
    cache.set(key, { value, at: now() });
    return value;
  };
}
```

| 시점 | 벌어지는 일 |
| :--- | :--- |
| t0 | `memoized(42)` 3건이 동시에 들어온다. |
| t1 | 아직 저장된 값이 없어 3건 모두 `await fn(42)`를 실행한다. |
| t2 | 원본 API 부하가 3배가 된다. |

키도 문제다. `args.join(',')`는 `{ id: 1 }`과 `{ id: 2 }`를 모두 `"[object Object]"`로 만들어 다른 데이터를 돌려준다.

**해결**: 결과가 아니라 **Promise를 즉시 저장**한다.

```ts
// src/memoize.ts
export type FixedMemoOptions = { ttlMs?: number; now?: () => number; maxSize?: number };

export function fixedMemoizeAsync<A extends unknown[], R>(
  fn: (...args: A) => Promise<R>,
  { ttlMs = Infinity, now = () => performance.now(), maxSize = Infinity }: FixedMemoOptions = {},
): (...args: A) => Promise<R> {
  if (typeof ttlMs !== 'number' || !(ttlMs >= 0)) throw new RangeError(`ttlMs: ${ttlMs}`);
  if (maxSize !== Infinity && (!Number.isInteger(maxSize) || maxSize < 1)) {
    throw new RangeError(`maxSize: ${maxSize}`);
  }

  const cache = new Map<string, { promise: Promise<R>; expiresAt: number }>();

  return (...args: A): Promise<R> => {
    const key = JSON.stringify(args);
    const hit = cache.get(key);

    if (hit && now() < hit.expiresAt) {
      cache.delete(key);
      cache.set(key, hit); // LRU 순서 갱신
      return hit.promise;
    }
    if (hit) cache.delete(key);

    const entry = {
      promise: (async () => fn(...args))(),
      expiresAt: Infinity, // 진행 중에는 만료되지 않는다
    };
    cache.set(key, entry);

    if (cache.size > maxSize) {
      cache.delete(cache.keys().next().value!);
    }

    entry.promise.then(
      () => { entry.expiresAt = now() + ttlMs; },
      () => { if (cache.get(key) === entry) cache.delete(key); },
    );

    return entry.promise;
  };
}
```

**추적**: `memoized(42)`를 3건 동시에 호출한다.

1. 1번 호출이 `JSON.stringify([42])`를 키로 만든다. `(async () => fn(...args))()`로 동기 예외까지 rejected Promise로 바꾼 뒤, `expiresAt: Infinity` 상태로 즉시 `cache.set`한다.
2. 2번, 3번 호출은 `now() < Infinity`가 참이므로 같은 `entry.promise`를 재사용하고 LRU 순서만 갱신한다.
3. 성공하면 `expiresAt`이 `now() + ttlMs`로 확정된다. 실패하면 `cache.get(key) === entry`로 참조 동일성을 확인한 뒤 삭제한다.

| 코드 | 빼면 생기는 일 |
| :--- | :--- |
| `(async () => fn(...args))()` | `fn`이 동기적으로 `throw`하면 호출부에서 예외가 바로 터지고 정리 경로를 타지 못한다. |
| `expiresAt: Infinity` | 진행 중인 요청을 공유하지 못한다. TTL은 성공한 시점부터 잰다. |
| 실패 시 삭제 | 실패 결과가 캐시에 남아 다음 호출도 같은 실패를 받는다. |
| `cache.get(key) === entry` | 느린 **이전** 요청이 뒤늦게 실패했을 때 같은 키의 **새** 항목까지 지워진다. |
| `JSON.stringify(args)` 키 | `args.join(',')`는 객체 인자를 모두 `"[object Object]"`로 충돌시킨다. |

**키 직렬화의 한계**: `JSON.stringify`는 객체의 키 순서가 다르면 다른 키를 만든다. `NaN`, 배열 속 `undefined`, 함수는 `null`이 되어 충돌하고, `Map`·`Set`은 `{}`가 된다. 순환 참조와 `BigInt`는 예외를 던진다. 이런 인자가 가능하면 키 생성 함수를 따로 받는 설계가 필요하다.

### 4.2 `debounce`와 `throttle`

| 구분 | 동작 | 예 |
| :--- | :--- | :--- |
| debounce | 입력이 **멈춘 뒤** `wait`가 지나면 마지막 호출 1번 실행 | 검색어 자동완성 |
| throttle | `wait` 간격 안에서는 **최대 1번** 실행 | 스크롤 위치 전송 |

두 함수 모두 대기 중인 인자와 `this`를 클로저에 보관한다. 실행하거나 취소한 뒤에는 **참조를 비워야** 가비지 컬렉터가 회수할 수 있다.

```ts
// src/timing.ts
export type DebouncedFunction<T extends (...args: any[]) => any> = {
  (this: any, ...args: Parameters<T>): void;
  cancel(): void;
  flush(): ReturnType<T> | undefined;
};
export type ThrottledFunction<T extends (...args: any[]) => any> = DebouncedFunction<T>;

export function debounce<T extends (...args: any[]) => any>(
  fn: T,
  wait: number,
): DebouncedFunction<T> {
  let timer: NodeJS.Timeout | null = null;
  let lastArgs: Parameters<T> | null = null;
  let lastThis: any = null;
  let lastResult: ReturnType<T> | undefined;

  // 인자를 먼저 꺼내고 비운 뒤 fn을 호출한다. fn 안에서 다시 호출해도 새 인자가 지워지지 않는다.
  const invoke = () => {
    const args = lastArgs!;
    const self = lastThis;
    lastArgs = null;
    lastThis = null;
    lastResult = fn.apply(self, args);
  };

  const debounced = function (this: any, ...args: Parameters<T>) {
    lastArgs = args;
    lastThis = this;
    if (timer !== null) clearTimeout(timer);
    timer = setTimeout(() => {
      timer = null;
      invoke();
    }, wait);
  } as DebouncedFunction<T>;

  debounced.cancel = () => {
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
    }
    lastArgs = null;
    lastThis = null;
  };

  debounced.flush = () => {
    if (timer !== null) {
      clearTimeout(timer);
      timer = null;
      invoke();
    }
    return lastResult;
  };

  return debounced;
}

/** 첫 호출은 바로 실행하고, 대기 중 호출은 마지막 것만 구간 끝에 실행한다. */
export function throttle<T extends (...args: any[]) => any>(
  fn: T,
  wait: number,
): ThrottledFunction<T> {
  let timer: NodeJS.Timeout | null = null;
  let lastArgs: Parameters<T> | null = null;
  let lastThis: any = null;
  let lastResult: ReturnType<T> | undefined;

  const invoke = () => {
    if (lastArgs === null) return;
    const args = lastArgs;
    const self = lastThis;
    lastArgs = null;
    lastThis = null;
    lastResult = fn.apply(self, args);
  };

  const startWindow = () => {
    timer = setTimeout(() => {
      timer = null;
      if (lastArgs !== null) {
        startWindow();
        invoke();
      }
    }, wait);
  };

  const throttled = function (this: any, ...args: Parameters<T>) {
    lastArgs = args;
    lastThis = this;
    if (timer === null) {
      startWindow();
      invoke();
    }
  } as ThrottledFunction<T>;

  throttled.cancel = () => {
    if (timer !== null) clearTimeout(timer);
    timer = null;
    lastArgs = null;
    lastThis = null;
  };

  throttled.flush = () => {
    invoke(); // 진행 중인 구간은 유지한다
    return lastResult;
  };

  return throttled;
}
```

**추적**: `fn(1); fn(2); fn(3);`

- `debounce`: 호출할 때마다 이전 타이머를 지우고 마지막 인자 `3`만 남긴다. `wait`가 지나면 `fn(3)`이 한 번 실행된다.
- `throttle`: `fn(1)`은 즉시 실행된다. `2`와 `3`은 대기 중 인자를 덮어쓰고, 구간이 끝나면 마지막 값 `3`이 실행된다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `cancel()`의 `lastArgs = null; lastThis = null` | 컴포넌트나 요청 객체가 파괴된 뒤에도 디바운스 함수가 살아 있는 한 이전 인자가 메모리에 남는다. |
| `flush()`에서도 참조 비우기 | 즉시 실행한 뒤에도 인자가 클로저에 남는다. |
| `invoke`가 인자를 먼저 비움 | `fn` 안에서 다시 호출한 새 인자가 실행 직후 `null`로 지워진다. |
| `throttle`의 구간 유지 | `flush()`가 구간을 끝내 버리면 직후 호출이 한도를 넘겨 실행된다. |

### 4.3 동시 실행 수를 제한하는 `promisePool`

1,000개의 요청을 한꺼번에 보내면 상대 서버나 연결 수가 버티지 못한다. **작업자(worker)를 `limit`개만** 만들고, 각 작업자가 끝나는 대로 다음 작업을 가져가게 한다.

작업은 Promise가 아니라 **Promise를 만드는 함수**로 받는다. Promise는 만들어지는 순간 이미 작업이 시작되기 때문이다.

```ts
// src/pool.ts
export type Task<T> = (signal?: AbortSignal) => Promise<T>;

export async function promisePool<T>(
  tasks: readonly Task<T>[],
  limit: number,
  { signal }: { signal?: AbortSignal } = {},
): Promise<T[]> {
  if (!Number.isInteger(limit) || limit < 1) throw new RangeError(`limit: ${limit}`);
  signal?.throwIfAborted();

  const results = new Array<T>(tasks.length);
  let next = 0;
  let failed = false;

  async function worker(): Promise<void> {
    while (!failed && next < tasks.length) {
      signal?.throwIfAborted();
      const index = next++; // await 전에 번호를 확보한다
      try {
        results[index] = await tasks[index]!(signal);
      } catch (error) {
        failed = true;
        throw error;
      }
    }
  }

  await Promise.all(Array.from({ length: Math.min(limit, tasks.length) }, () => worker()));
  return results;
}

/** 일부가 실패해도 모두 실행하고, 입력 순서대로 성공·실패를 돌려준다. */
export function promisePoolSettled<T>(
  tasks: readonly Task<T>[],
  limit: number,
  options: { signal?: AbortSignal } = {},
): Promise<PromiseSettledResult<T>[]> {
  const wrapped = tasks.map(
    (task): Task<PromiseSettledResult<T>> =>
      async (signal) => {
        try {
          return { status: 'fulfilled', value: await task(signal) };
        } catch (reason) {
          return { status: 'rejected', reason };
        }
      },
  );
  return promisePool(wrapped, limit, options);
}
```

- 결과는 **완료 순서가 아니라 입력 순서**다.
- `promisePool`은 하나가 실패하면 reject하고 새 작업을 시작하지 않는다. 이미 실행 중인 작업은 멈추지 않는다.
- `AbortSignal` 취소는 **협력 방식**이다. 풀은 다음 작업을 시작하지 않을 뿐이고, 실행 중인 작업은 전달받은 `signal`을 직접 확인해야 멈춘다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `const index = next++`를 `await` 앞에서 | 두 작업자가 같은 번호를 가져가 한 작업이 두 번 실행되고 다른 작업이 빠진다. |
| `results[index]`에 저장 | 완료 순서대로 `push`하면 입력 순서가 깨진다. |
| 함수 배열을 받음 | Promise 배열은 이미 시작된 작업이라 동시 실행 수를 제한할 수 없다. |
| `failed` 플래그 | 실패한 뒤에도 다른 작업자가 새 작업을 계속 시작한다. |

### 4.4 백오프와 지터를 갖춘 `retry`

- **지수 백오프**: 대기 시간을 `base, base×2, base×4 …`로 늘린다.
- **Full Jitter**: `0`부터 그 상한 사이의 무작위 시간만큼 기다린다. 많은 클라이언트가 동시에 재시도하는 것을 흩어 놓는다.
- `retries: 3`은 최초 1회 + 재시도 3회, 최대 4회 실행이다.

```ts
// src/retry.ts
export function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) return reject(signal.reason);
    const onAbort = () => {
      clearTimeout(timer);
      reject(signal!.reason);
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort);
      resolve();
    }, ms);
    signal?.addEventListener('abort', onAbort, { once: true });
  });
}

export type RetryOptions = {
  retries?: number;
  baseMs?: number;
  maxMs?: number;
  jitter?: boolean;
  random?: () => number;
  isRetryable?: (error: unknown) => boolean;
  signal?: AbortSignal;
};

export async function retry<T>(
  fn: (signal?: AbortSignal) => Promise<T>,
  {
    retries = 3,
    baseMs = 100,
    maxMs = 10_000,
    jitter = true,
    random = Math.random,
    isRetryable = () => true,
    signal,
  }: RetryOptions = {},
): Promise<T> {
  if (!Number.isInteger(retries) || retries < 0) throw new RangeError(`retries: ${retries}`);

  for (let attempt = 0; ; attempt++) {
    signal?.throwIfAborted();
    try {
      return await fn(signal);
    } catch (error) {
      if (attempt >= retries || !isRetryable(error)) throw error;
      const cap = Math.min(maxMs, baseMs * 2 ** attempt);
      await sleep(jitter ? random() * cap : cap, signal);
    }
  }
}
```

**실무 주의**: 잘못된 요청처럼 다시 해도 실패할 오류는 `isRetryable`에서 거른다. 결제처럼 두 번 실행되면 안 되는 작업은 멱등성(여러 번 해도 결과가 같음) 보장 없이 재시도하지 않는다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `maxMs` 상한 | 시도 횟수가 늘수록 대기 시간이 끝없이 커진다. |
| `jitter` | 같은 시각에 실패한 많은 클라이언트가 같은 시각에 다시 몰린다. |
| `sleep`이 `signal`을 받음 | 취소 신호를 보내도 대기가 끝날 때까지 기다린다. |
| `isRetryable` | 다시 해도 소용없는 오류에도 대기와 재시도를 반복한다. |

### 4.5 타입이 있는 `EventEmitter`

"이런 일이 생기면 알려 달라"고 함수를 등록하고, 사건이 생기면 등록된 함수를 부른다. 이벤트 이름별 인자 타입을 지정하면 잘못된 호출을 컴파일 단계에서 막는다.

```ts
// src/event-emitter.ts
type EventMap<E> = { [K in keyof E]: unknown[] };
type Listener<A extends unknown[]> = (...args: A) => void;
type Registration = { listener: unknown; once: boolean };

export class EventEmitter<E extends EventMap<E>> {
  #events = new Map<keyof E, Registration[]>();

  on<K extends keyof E>(event: K, listener: Listener<E[K]>): () => void {
    return this.#add(event, { listener, once: false });
  }

  once<K extends keyof E>(event: K, listener: Listener<E[K]>): () => void {
    return this.#add(event, { listener, once: true });
  }

  off<K extends keyof E>(event: K, listener: Listener<E[K]>): void {
    const found = this.#events.get(event)?.find((r) => r.listener === listener);
    if (found) this.#remove(event, found);
  }

  emit<K extends keyof E>(event: K, ...args: E[K]): boolean {
    const snapshot = [...(this.#events.get(event) ?? [])];
    const errors: unknown[] = [];

    for (const registration of snapshot) {
      if (registration.once) {
        if (!this.#events.get(event)?.includes(registration)) continue;
        this.#remove(event, registration); // 실행 전에 제거해 중복 실행을 막는다
      }
      try {
        (registration.listener as Listener<E[K]>)(...args);
      } catch (error) {
        errors.push(error);
      }
    }

    if (errors.length > 0) throw new AggregateError(errors, `listener failed: ${String(event)}`);
    return snapshot.length > 0;
  }

  listenerCount(event: keyof E): number {
    return this.#events.get(event)?.length ?? 0;
  }

  #add(event: keyof E, registration: Registration): () => void {
    this.#events.set(event, [...(this.#events.get(event) ?? []), registration]);
    return () => this.#remove(event, registration);
  }

  #remove(event: keyof E, registration: Registration): void {
    const rest = (this.#events.get(event) ?? []).filter((r) => r !== registration);
    if (rest.length > 0) this.#events.set(event, rest);
    else this.#events.delete(event);
  }
}
```

| 설계 선택 | 의미 |
| :--- | :--- |
| 목록의 복사본(snapshot)을 순회 | `emit` 도중 등록·해제해도 순회가 꼬이지 않는다. 새 리스너는 다음 `emit`부터 실행된다. |
| 오류를 모아 마지막에 던짐 | 한 리스너의 실패가 다른 리스너를 막지 않는다. |
| `on`이 해제 함수를 반환 | 해제를 잊어 생기는 누수를 줄인다. |

리스너는 동기 함수를 전제한다. `async` 리스너의 실패는 `emit`이 잡지 못한다.

### 4.6 테스트

타이머 테스트는 Vitest의 가짜 타이머를 써서 실제로 기다리지 않는다.

```ts
// test/chapter4.test.ts
import { afterEach, describe, expect, test, vi } from 'vitest';
import { fixedMemoizeAsync } from '../src/memoize';
import { debounce, throttle } from '../src/timing';
import { promisePool } from '../src/pool';
import { retry } from '../src/retry';
import { EventEmitter } from '../src/event-emitter';

afterEach(() => {
  vi.useRealTimers();
});

describe('chapter 4', () => {
  test('fixedMemoizeAsync: 동시 호출은 1번, 실패는 캐시하지 않는다', async () => {
    const api = vi.fn(async (id: number) => `result-${id}`);
    const memo = fixedMemoizeAsync(api);
    await Promise.all([memo(42), memo(42), memo(42)]);
    expect(api).toHaveBeenCalledTimes(1);

    const failing = vi.fn(async (): Promise<string> => { throw new Error('API failure'); });
    const memoFail = fixedMemoizeAsync(failing);
    await expect(memoFail()).rejects.toThrow('API failure');
    await expect(memoFail()).rejects.toThrow('API failure');
    expect(failing).toHaveBeenCalledTimes(2);
  });

  test('debounce는 마지막 인자로 1번', () => {
    vi.useFakeTimers();
    const fn = vi.fn();
    const d = debounce(fn, 100);
    d(1); d(2); d(3);
    vi.advanceTimersByTime(100);
    expect(fn.mock.calls).toEqual([[3]]);
  });

  test('throttle은 처음과 마지막', () => {
    vi.useFakeTimers();
    const fn = vi.fn();
    const t = throttle(fn, 100);
    t(1); t(2); t(3);
    vi.advanceTimersByTime(100);
    expect(fn.mock.calls).toEqual([[1], [3]]);
    t.cancel();
  });

  test('promisePool: 빈 자리를 바로 채우고 순서를 보존한다', async () => {
    vi.useFakeTimers();
    const log: string[] = [];
    const task = (id: number, ms: number) => async () => {
      log.push(`start ${id}`);
      await new Promise((r) => setTimeout(r, ms));
      log.push(`end ${id}`);
      return id * 10;
    };
    const pending = promisePool([task(1, 30), task(2, 10), task(3, 20)], 2);
    await vi.runAllTimersAsync();
    await expect(pending).resolves.toEqual([10, 20, 30]);
    expect(log.slice(0, 4)).toEqual(['start 1', 'start 2', 'end 2', 'start 3']);
  });

  test('retry: 세 번째에 성공', async () => {
    let count = 0;
    const value = await retry(async () => {
      if (++count < 3) throw new Error('temporary');
      return 'ok';
    }, { baseMs: 0 });
    expect([value, count]).toEqual(['ok', 3]);
  });

  test('EventEmitter: once는 한 번만', () => {
    const bus = new EventEmitter<{ paid: [amount: number] }>();
    const fn = vi.fn();
    bus.once('paid', fn);
    bus.emit('paid', 1);
    bus.emit('paid', 2);
    expect(fn.mock.calls).toEqual([[1]]);
  });
});
```

`promisePool` 테스트의 `log.slice(0, 4)`는 작업 1과 2가 동시에 시작되고, 빠른 작업 2가 끝난 직후(`end 2`) 작업 3이 빈 슬롯을 채우는지(`start 3`) 실행 순서까지 고정한다.

<details>
<summary><strong>확인 문제 (4장)</strong></summary>

1. `fixedMemoizeAsync`에서 실패 시 비교 없이 `cache.delete(key)`를 하면 언제 문제가 되는가?
2. `promisePool`이 `Promise<T>[]`가 아니라 함수 배열을 받는 이유는?

**해답**

1. 이전 항목이 축출된 뒤 같은 키로 새 요청이 등록되었는데, 이전 요청이 늦게 실패하면 새 항목까지 지운다.
2. Promise는 생성 시점에 작업이 시작되어, 받은 뒤에는 동시 실행 수를 제한할 수 없다.

</details>

---

<a id="ch5-trees-and-object-traversal"></a>
## 5장. 트리와 객체 순회

> **한 줄 요약**: 먼저 색인을 만들고, 순환 참조를 반드시 고려한다.

### 5.1 평면 목록을 트리로: `listToTree`

DB의 댓글·메뉴·조직도는 보통 `{ id, parentId }` 목록이다. 자식마다 부모를 배열에서 찾으면 `O(N²)`이다. **두 번 훑는 방식**은 연결 단계가 `O(N)`이다.

1. 모든 항목을 `Map`에 등록한다.
2. 순환 참조를 검사한다.
3. 각 노드를 부모의 `children`에 연결한다.

```ts
// src/tree.ts
export type FlatItem = { id: string | number; parentId: string | number | null };
export type TreeNode<T extends FlatItem> = T & { children: TreeNode<T>[] };
export type ListToTreeOptions<T extends FlatItem> = {
  onOrphan?: 'root' | 'drop';
  compare?: (a: TreeNode<T>, b: TreeNode<T>) => number;
};

export function listToTree<T extends FlatItem>(
  items: T[],
  options: ListToTreeOptions<T> = {},
): TreeNode<T>[] {
  const { onOrphan = 'root', compare } = options;

  const nodeMap = new Map<string | number, TreeNode<T>>();
  const roots: TreeNode<T>[] = [];

  for (const item of items) {
    nodeMap.set(item.id, { ...item, children: [] });
  }

  const detectCycle = (startId: string | number): void => {
    const visited = new Set<string | number>();
    let currentId: string | number | null = startId;
    const path: (string | number)[] = [];

    while (currentId !== null && nodeMap.has(currentId)) {
      if (visited.has(currentId)) {
        path.push(currentId);
        throw new Error(`Cycle detected: ${path.join(' -> ')}`);
      }
      visited.add(currentId);
      path.push(currentId);
      const parent = nodeMap.get(currentId)?.parentId;
      currentId = parent !== undefined ? parent : null;
    }
  };

  for (const item of items) {
    detectCycle(item.id);
  }

  for (const item of items) {
    const node = nodeMap.get(item.id)!;
    if (node.parentId === null) {
      roots.push(node);
    } else {
      const parent = nodeMap.get(node.parentId);
      if (parent) {
        parent.children.push(node);
      } else {
        if (onOrphan === 'root') {
          roots.push(node);
        }
      }
    }
  }

  if (compare) {
    const sortTree = (nodes: TreeNode<T>[]) => {
      nodes.sort(compare);
      for (const child of nodes) {
        if (child.children.length > 0) sortTree(child.children);
      }
    };
    sortTree(roots);
  }

  return roots;
}
```

**추적**: `[1(루트), 2→1, 3→2, 4→99]`

1. 1차 순회에서 4개 노드를 모두 `{ ...item, children: [] }`로 만들어 `nodeMap`에 등록한다.
2. `detectCycle`이 각 노드에서 조상을 따라 올라가며, 이미 방문한 노드를 다시 만나는지 본다. 이 입력에는 순환이 없다.
3. 2차 순회에서 `parentId: 99`처럼 부모가 없는 고아 노드는 `onOrphan: 'root'`이면 루트 배열에 넣고, `'drop'`이면 제외한다.

```text
roots
├── 1
│   └── 2
│       └── 3
└── 4   (부모 99가 없는 고아. onOrphan: 'drop'이면 제외)
```

> **용어**: **2-Pass 트리 조립** — 평면 배열을 정렬 순서에 의존하지 않고 1회 순회로 모든 노드를 `Map`에 적재한 뒤, 2회 순회에서 부모 참조를 연결하는 기법이다. 중첩 `for`문의 `O(N²)` 탐색을 연결 단계에서 `O(N)`으로 줄인다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 1차 순회로 모든 노드를 먼저 등록 | 자식이 부모보다 앞에 있는 입력에서 부모를 찾지 못한다. |
| `detectCycle` | `1 → 2 → 1`인 노드들은 어떤 루트에서도 닿지 않아 **오류 없이 결과에서 사라진다**. |
| `onOrphan` 옵션 | 부모가 없는 항목이 조용히 사라지거나 의도치 않게 루트로 올라간다. |

- 자식이 부모보다 앞에 있어도 동작한다. 연결하기 전에 모든 노드를 만들었기 때문이다.
- `'drop'`은 고아의 하위 노드도 함께 결과에서 빠진다.
- 위 `detectCycle`은 노드마다 루트까지 올라가므로 한 줄로 늘어선 트리에서는 최악 `O(N²)`다. 개선 방법은 [면접 꼬리질문](#면접-꼬리질문)의 Q4에 있다.
- `compare`를 쓰는 재귀 정렬은 트리가 매우 깊으면 호출 스택 한계를 넘을 수 있다. 그런 입력에는 명시적 스택을 쓴다.

### 5.2 깊은 복사 `deepClone`

`{ ...obj }`는 한 단계만 복사한다. 깊은 복사는 안쪽까지 새로 만든다. `WeakMap`에 "원본 → 복사본"을 기록하면 **순환 참조**에서 무한 재귀를 피하고, 같은 객체를 두 번 가리키는 관계도 유지한다.

```ts
// src/deep.ts
export function deepClone<T>(value: T, seen = new WeakMap<object, unknown>()): T {
  if (typeof value !== 'object' || value === null) return value; // 함수는 참조 그대로
  const source = value as object;
  if (seen.has(source)) return seen.get(source) as T;

  if (source instanceof WeakMap || source instanceof WeakSet || source instanceof Promise ||
      ArrayBuffer.isView(source) || source instanceof ArrayBuffer) {
    throw new TypeError('unsupported type');
  }
  if (source instanceof Date) return new Date(source.getTime()) as T;
  if (source instanceof RegExp) {
    const regex = new RegExp(source.source, source.flags);
    regex.lastIndex = source.lastIndex;
    return regex as T;
  }
  if (source instanceof Map) {
    const map = new Map<unknown, unknown>();
    seen.set(source, map);
    for (const [k, v] of source) map.set(deepClone(k, seen), deepClone(v, seen));
    return map as T;
  }
  if (source instanceof Set) {
    const set = new Set<unknown>();
    seen.set(source, set);
    for (const v of source) set.add(deepClone(v, seen));
    return set as T;
  }

  const target: object = Array.isArray(source)
    ? new Array(source.length)
    : Object.create(Object.getPrototypeOf(source));
  seen.set(source, target); // 재귀 전에 등록해야 순환이 끊긴다

  for (const key of Reflect.ownKeys(source)) {
    if (Array.isArray(source) && key === 'length') continue;
    const descriptor = Object.getOwnPropertyDescriptor(source, key)!;
    if ('value' in descriptor) descriptor.value = deepClone(descriptor.value, seen);
    Object.defineProperty(target, key, descriptor);
  }
  return target as T;
}
```

내장 `structuredClone`으로 충분하면 그것을 먼저 쓴다. 다만 함수가 있으면 실패하고 클래스의 프로토타입이 보존되지 않는다. 위 구현도 클래스의 `#비공개` 필드는 복사하지 못한다.

### 5.3 깊은 비교 `deepEqual`

비교의 출발점은 `Object.is`다. `===`와 두 가지가 다르다.

| 비교 | `===` | `Object.is` |
| :--- | :--- | :--- |
| `NaN`, `NaN` | `false` | `true` |
| `0`, `-0` | `true` | `false` |

같은 파일 `src/deep.ts`에 이어서 작성한다.

```ts
export function deepEqual(
  a: unknown,
  b: unknown,
  seen = new WeakMap<object, WeakSet<object>>(),
): boolean {
  if (Object.is(a, b)) return true;
  if (typeof a !== 'object' || a === null || typeof b !== 'object' || b === null) return false;
  if (Object.getPrototypeOf(a) !== Object.getPrototypeOf(b)) return false;

  if (seen.get(a)?.has(b)) return true; // 비교 중인 쌍을 다시 만남: 순환
  const partners = seen.get(a) ?? new WeakSet<object>();
  partners.add(b);
  seen.set(a, partners);

  if (a instanceof Date) return Object.is(a.getTime(), (b as Date).getTime());
  if (a instanceof RegExp) return String(a) === String(b);
  if (a instanceof Map) {
    const other = b as Map<unknown, unknown>;
    return a.size === other.size &&
      [...a].every(([k, v]) => other.has(k) && deepEqual(v, other.get(k), seen));
  }
  if (a instanceof Set) {
    const other = b as Set<unknown>;
    return a.size === other.size && [...a].every((v) => other.has(v));
  }
  if (a instanceof WeakMap || a instanceof WeakSet || a instanceof Promise ||
      ArrayBuffer.isView(a) || a instanceof ArrayBuffer) {
    return false;
  }
  if (Array.isArray(a) && a.length !== (b as unknown[]).length) return false;

  const enumerableKeys = (o: object) =>
    Reflect.ownKeys(o).filter((k) => Object.prototype.propertyIsEnumerable.call(o, k));
  const keys = enumerableKeys(a);
  if (keys.length !== enumerableKeys(b).length) return false;

  return keys.every(
    (key) =>
      Object.prototype.propertyIsEnumerable.call(b, key) &&
      deepEqual(Reflect.get(a, key), Reflect.get(b, key), seen),
  );
}
```

**한계**: `Map`의 키와 `Set`의 원소는 참조로 비교한다. 따라서 `new Set([{ x: 1 }])` 두 개는 다르다고 판정한다. 테스트 코드에서는 Vitest의 `toEqual`, `toStrictEqual`을 쓰면 된다.

### 5.4 테스트

```ts
// test/chapter5.test.ts
import { describe, expect, test } from 'vitest';
import { listToTree } from '../src/tree';
import { deepClone, deepEqual } from '../src/deep';

describe('chapter 5', () => {
  test('트리 조립, 고아, 순환', () => {
    const flat = [
      { id: 3, parentId: 2 },
      { id: 1, parentId: null },
      { id: 2, parentId: 1 },
      { id: 4, parentId: 99 },
    ];
    const tree = listToTree(flat);
    expect(tree.map((n) => n.id)).toEqual([1, 4]);
    expect(tree[0]!.children[0]!.children[0]!.id).toBe(3);
    expect(listToTree(flat, { onOrphan: 'drop' })).toHaveLength(1);
    expect(() => listToTree([{ id: 1, parentId: 2 }, { id: 2, parentId: 1 }])).toThrow('Cycle detected');
  });

  test('순환 객체의 복사와 비교', () => {
    const a: { n: number; self?: unknown } = { n: 1 };
    a.self = a;
    const b = deepClone(a);
    expect(b).not.toBe(a);
    expect(b.self).toBe(b);
    expect(deepEqual(a, b)).toBe(true);
    expect(deepEqual(0, -0)).toBe(false);
    expect(deepEqual(NaN, NaN)).toBe(true);
  });
});
```

<details>
<summary><strong>확인 문제 (5장)</strong></summary>

1. 자식이 부모보다 앞에 있어도 2-Pass 방식이 동작하는 이유는?
2. `deepClone`에서 `seen.set`을 재귀 호출 **뒤**에 하면 어떻게 되는가?

**해답**

1. 첫 순회에서 모든 노드를 `Map`에 만든 뒤 연결하므로 입력 순서와 무관하다.
2. 순환 참조에서 아직 등록되지 않은 객체를 계속 다시 복사해 호출 스택이 넘친다.

</details>

---

<a id="ch6-environment-variations"></a>
## 6장. 환경별 변주: 같은 원칙, 다른 환경

> **한 줄 요약**: 경계값을 검증하고, 시간과 외부 입력을 주입하고, 비용이 큰 작업을 한 번만 한다는 원칙은 같다. 환경에 따라 시계, 구조, 입력 검증, 구간 의미가 달라진다.

앞의 다섯 장은 같은 원칙을 서로 다른 환경에서 구현했다. 아래 표는 그 차이를 한눈에 비교한다.

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| 단위 테스트 | 시계를 변수로 만든 가상 시계를 `now`로 주입하고, 타이머는 Vitest 가짜 타이머로 움직인다. | 실제 시간을 기다리지 않고 만료 경계(`now >= expiresAt`)를 정확히 재현해야 하기 때문이다. |
| 운영 프로세스 안의 경과 시간 | `performance.now()` 같은 단조 증가 시계를 주입한다. 만료 시각을 저장하거나 서버끼리 공유할 때는 `Date.now()` 같은 달력 시각을 쓴다. | 달력 시각은 시각 동기화로 뒤로 갈 수 있어 만료가 역전된다. 반대로 단조 시계 값은 프로세스를 벗어나면 의미가 없다. |
| 작은 용량과 큰 용량의 LRU | 작은 용량은 단순한 `ArrayLRU`로도 충분할 수 있고, 큰 용량은 `MapLRU`나 `LinkedLRU`를 쓴다. | `indexOf`와 `splice`는 `O(N)`이라 용량이 커질수록 한 번의 접근 비용이 늘어난다. 기준 크기는 측정으로 정한다. |
| 외부에서 오는 설정(환경 변수, JSON) | 타입이 아니라 런타임 검사로 값을 확인한다. 환경 변수는 항상 문자열이라 숫자로 바꾼 뒤 검사한다. | 타입은 실행 중에 사라지고, `Number('')`가 `0`이 되는 것처럼 변환이 경계값을 만들기 때문이다. |
| 구간 데이터의 의미 | 날짜 단위 휴가처럼 끝날을 포함하면 닫힌 구간, 시각 슬롯처럼 끝이 다음 시작이면 반열림 구간으로 `merge`를 호출한다. | 같은 `[1, 3]`과 `[3, 5]`라도 끝점이 겹치는지에 따라 합칠지 말지가 달라지기 때문이다. |

같은 모듈이 환경에 따라 어떻게 연결되는지 코드로 본다.

```ts
// src/environments.ts
import { ArrayLRU, MapLRU, type Cache } from './lru-cache';
import { TtlStore } from './ttl-store';

// ① 테스트: 시간을 변수로 움직이는 가상 시계
export function createFakeClock(start = 0) {
  let t = start;
  return {
    now: () => t,
    advance: (ms: number) => {
      t += ms;
    },
  };
}

// ② 운영: 한 프로세스 안의 경과 시간은 단조 시계로 잰다.
export const monotonicNow = () => performance.now();
// 만료 시각을 저장하거나 서버끼리 공유해야 하면 달력 시각이 필요하다.
export const calendarNow = () => Date.now();

export function createSessionStore(now: () => number = monotonicNow): TtlStore<string> {
  return new TtlStore<string>({ now, sliding: true, maxSize: 10_000 });
}

// ③ 용량에 따른 LRU 선택. 기준값 64는 예시이며 실제 기준은 측정으로 정한다.
const SMALL_CAPACITY = 64;

export function createLru<K, V>(capacity: number): Cache<K, V> {
  return capacity <= SMALL_CAPACITY ? new ArrayLRU<K, V>(capacity) : new MapLRU<K, V>(capacity);
}

// ④ 외부 설정: 환경 변수는 문자열이므로 변환한 뒤에도 경계값을 검사한다.
export function parseCapacity(raw: unknown): number {
  const value = typeof raw === 'string' && raw.trim() !== '' ? Number(raw) : raw;
  if (typeof value !== 'number' || !Number.isInteger(value) || value < 1) {
    throw new RangeError(`capacity must be a positive integer: ${String(raw)}`);
  }
  return value;
}
```

```ts
// test/chapter6.test.ts
import { describe, expect, test } from 'vitest';
import { createFakeClock, createLru, createSessionStore, parseCapacity } from '../src/environments';
import { merge } from '../src/intervals';

describe('chapter 6', () => {
  test('테스트 환경: 가상 시계로 만료 정각을 재현한다', () => {
    const clock = createFakeClock(1000);
    const store = createSessionStore(clock.now);
    store.set('token', 'abc', 100);
    clock.advance(99);
    expect(store.get('token')).toBe('abc'); // 읽으면 슬라이딩 만료로 연장된다
    clock.advance(100);
    expect(store.get('token')).toBeUndefined();
  });

  test('용량에 따라 같은 계약의 다른 구현을 고른다', () => {
    for (const capacity of [2, 1_000]) {
      const cache = createLru<string, number>(capacity);
      cache.put('a', 0);
      expect(cache.get('a')).toBe(0);
    }
  });

  test('설정 입력: 빈 문자열과 undefined는 0이나 NaN이 되어 통과하지 못한다', () => {
    expect(parseCapacity('64')).toBe(64);
    for (const bad of ['', undefined, '1.5', 0, 'abc']) {
      expect(() => parseCapacity(bad)).toThrow(RangeError);
    }
  });

  test('구간 의미: 같은 입력도 닫힌 구간과 반열림 구간의 결과가 다르다', () => {
    expect(merge([[1, 3], [3, 5]])).toEqual([[1, 5]]); // 날짜 단위 휴가
    expect(merge([[9, 10], [10, 11]], { halfOpen: true })).toEqual([[9, 10], [10, 11]]); // 시각 슬롯
  });
});
```

<details>
<summary><strong>확인 문제 (6장)</strong></summary>

1. 운영 환경에서 한 프로세스 안의 TTL을 `Date.now()`로 재면 어떤 위험이 있는가?
2. `parseCapacity`가 빈 문자열을 `Number()`에 넘기지 않고 문자열 그대로 두는 이유는?

**해답**

1. 시각 동기화로 시계가 뒤로 가면 만료 시각이 역전되어 항목이 예상보다 오래 살아 있거나 만료 판정이 흔들린다.
2. `Number("")`는 `0`이라서 "값이 없음"이 숫자 `0`처럼 보이게 된다. 문자열 그대로 두면 `typeof` 검사에서 바로 거절되어 오류 메시지가 실제 원인(누락)을 가리킨다.

</details>

---

## 종합 실습: `TtlLruCache`

3장의 LRU와 TTL을 합친다. 먼저 직접 구현한 뒤 해답을 펼친다.

**요구사항**

1. `capacity`가 1 이상의 정수가 아니면 생성 시 `RangeError`를 던진다. `ttlMs`가 양의 유한수가 아니면 `put`에서 `RangeError`를 던진다.
2. `get(key)`는 만료(`now() >= expiresAt`)된 항목을 지우고 `undefined`를 반환한다. 살아 있으면 가장 최근 사용 순서(MRU)로 갱신하고 값을 반환한다.
3. `put(key, value, ttlMs)`는 기존 키를 갱신할 때 용량 초과 축출을 일으키지 않고 MRU로 올린다. 새 키를 넣어 용량을 넘으면 만료된 항목을 먼저 청소하고, 그래도 `size > capacity`이면 가장 오래된 항목(LRU)을 축출한다.
4. `size`는 살아 있는 항목 수다.

```ts
// src/ttl-lru-cache.ts
export class TtlLruCache<K, V> {
  #map = new Map<K, { value: V; expiresAt: number }>();
  #capacity: number;
  #now: () => number;

  constructor(capacity: number, now: () => number = Date.now) {
    if (!Number.isInteger(capacity) || capacity < 1) {
      throw new RangeError(`capacity must be a positive integer: ${capacity}`);
    }
    this.#capacity = capacity;
    this.#now = now;
  }

  get size(): number {
    // TODO 1: 만료된 항목을 정리한 뒤 현재 살아있는 항목 수 반환
    throw new Error('Not implemented');
  }

  get(key: K): V | undefined {
    // TODO 2: 만료 시 삭제 후 undefined, 유효 시 delete+set으로 MRU 갱신 후 value 반환
    throw new Error('Not implemented');
  }

  put(key: K, value: V, ttlMs: number): void {
    // TODO 3: ttlMs 검증 후 기존 키 여부와 무관하게 MRU 위치로 저장하고, 용량 초과 시 만료 청소 -> LRU 축출
    throw new Error('Not implemented');
  }
}
```

```ts
// test/ttl-lru-cache.test.ts
import { expect, test } from 'vitest';
import { TtlLruCache } from '../src/ttl-lru-cache';

test('만료 항목을 LRU보다 먼저 버린다', () => {
  let t = 0;
  const cache = new TtlLruCache<string, number>(2, () => t);
  cache.put('old', 0, 1_000);
  cache.put('short', 2, 10);
  t = 10;
  cache.put('new', 3, 1_000);
  expect(cache.get('old')).toBe(0);
  expect(cache.get('short')).toBeUndefined();
  expect(cache.size).toBe(2);
});
```

<details>
<summary><strong>모범 구현과 채점 기준</strong></summary>

```ts
// src/ttl-lru-cache.ts
export class TtlLruCache<K, V> {
  #map = new Map<K, { value: V; expiresAt: number }>();
  #capacity: number;
  #now: () => number;

  constructor(capacity: number, now: () => number = Date.now) {
    if (!Number.isInteger(capacity) || capacity < 1) {
      throw new RangeError(`capacity must be a positive integer: ${capacity}`);
    }
    this.#capacity = capacity;
    this.#now = now;
  }

  #purgeExpired(): void {
    const t = this.#now();
    for (const [k, entry] of this.#map) {
      if (t >= entry.expiresAt) {
        this.#map.delete(k);
      }
    }
  }

  get size(): number {
    this.#purgeExpired();
    return this.#map.size;
  }

  get(key: K): V | undefined {
    const entry = this.#map.get(key);
    if (!entry) return undefined;
    if (this.#now() >= entry.expiresAt) {
      this.#map.delete(key);
      return undefined;
    }
    this.#map.delete(key);
    this.#map.set(key, entry);
    return entry.value;
  }

  put(key: K, value: V, ttlMs: number): void {
    if (!Number.isFinite(ttlMs) || ttlMs <= 0) {
      throw new RangeError(`ttlMs must be a positive finite number: ${ttlMs}`);
    }
    const expiresAt = this.#now() + ttlMs;
    this.#map.delete(key);
    this.#map.set(key, { value, expiresAt });

    if (this.#map.size > this.#capacity) {
      this.#purgeExpired();
      if (this.#map.size > this.#capacity) {
        const oldestKey = this.#map.keys().next().value!;
        this.#map.delete(oldestKey);
      }
    }
  }
}
```

| 채점 기준 | 확인할 것 |
| :--- | :--- |
| 만료 경계 `>=` | `now() >= entry.expiresAt`로 정각을 만료 처리하고, `get`과 `size` 모두 죽은 항목을 정리했는가? |
| MRU 이동과 falsy 값 | `!entry`로 **항목 객체**의 존재만 검사해 값 `0`, `false`, `""`도 반환하고, `delete` + `set`으로 맨 뒤로 옮겼는가? |
| 만료 우선 축출 | `size > capacity`일 때 살아 있는 LRU 키를 바로 버리지 않고 먼저 `#purgeExpired()`로 죽은 키를 비웠는가? |
| 복잡도 설명 | 용량 초과 시의 청소가 `O(N)`임을 말할 수 있는가? |

</details>

---

## 면접 꼬리질문

<details>
<summary><strong>Q1. <code>MapLRU</code>와 <code>LinkedLRU</code> 중 무엇을 먼저 선택하는가?</strong></summary>

실무에서는 코드가 짧고 구현이 쉬운 `MapLRU`를 먼저 검토한다. 언어 내장 `Map` 순서에 기대지 않고 포인터로 순서를 직접 설계해야 하는 면접이나, 노드 참조를 들고 있다가 바로 제거해야 할 때는 `#head`/`#tail` 보초 노드를 둔 `LinkedLRU`를 쓴다. 성능 차이는 대상 환경에서 측정해 판단한다.

</details>

<details>
<summary><strong>Q2. <code>TtlStore</code>에서 <code>now: () =&gt; number</code>를 주입할 때, 운영 환경에서는 어떤 시계를 쓰는가?</strong></summary>

테스트에서는 결정론적 가상 시계를 주입한다. 한 프로세스 안의 경과 시간은 단조 증가 시계인 `performance.now()`를 쓰는 편이 안전하다. `Date.now()`는 시각 동기화로 뒤로 이동해 만료가 역전될 수 있기 때문이다. 만료 시각을 저장하거나 서버끼리 공유해야 하면 `performance.now()` 값은 의미가 없으므로 달력 시각이 필요하다.

</details>

<details>
<summary><strong>Q3. <code>fixedMemoizeAsync</code>의 <code>JSON.stringify(args)</code> 키 직렬화는 어떤 입력에서 깨지는가?</strong></summary>

객체 키 순서가 다르면 다른 키가 되고, `NaN`·배열 속 `undefined`·함수는 `null`로 충돌하며 `Map`·`Set`은 `{}`가 된다. 순환 참조와 `BigInt`는 `TypeError`를 낸다. 키를 정렬해 직렬화하거나, 호출자가 키 생성 함수를 넘기게 하거나, 참조 기반의 `WeakMap` 캐시를 쓴다.

</details>

<details>
<summary><strong>Q4. <code>listToTree</code>의 <code>detectCycle</code>을 모든 노드에 호출하면 최악 <code>O(N²)</code>인데, 어떻게 <code>O(N)</code>으로 줄이는가?</strong></summary>

지금 구현은 노드마다 새 `Set`을 만들어 루트까지 올라가므로 한 줄로 늘어선 트리에서 `O(N²)`다. 검사 사이에 상태를 공유해 `방문 중`인 노드를 다시 만나면 순환으로, `완료`된 노드를 만나면 더 올라가지 않고 멈추면 각 노드를 한 번만 확정해 `O(N)`이 된다.

```ts
// listToTree 안에서 detectCycle 반복문을 대체하는 코드
const state = new Map<string | number, 'visiting' | 'done'>();
for (const start of nodeMap.keys()) {
  const path: (string | number)[] = [];
  let id: string | number | null = start;
  while (id !== null && nodeMap.has(id) && state.get(id) !== 'done') {
    if (state.get(id) === 'visiting') throw new Error(`Cycle detected: ${[...path, id].join(' -> ')}`);
    state.set(id, 'visiting');
    path.push(id);
    id = nodeMap.get(id)!.parentId;
  }
  for (const visited of path) state.set(visited, 'done');
}
```

</details>

<details>
<summary><strong>Q5. <code>AbortSignal</code>을 넘겼는데 작업이 멈추지 않는 이유는?</strong></summary>

취소는 신호를 보낼 뿐이다. 실행 중인 작업이 `signal`을 확인하거나, `signal`을 지원하는 API에 전달해야 실제로 멈춘다. 풀과 `retry`는 다음 작업이나 다음 시도를 시작하지 않을 뿐이다.

</details>

---

## 선택 치트시트

| 상황 | 선택 | 위치 |
| :--- | :--- | :--- |
| 앞에서 자주 빼는 순차 데이터 | `LinkedList` (head·tail 포인터) | 1.1 |
| 두 목록의 차이, 기준이 같은 항목 묶기 | `diffLists`, `groupAnagrams` (`Set`, 정규화한 키 + `Map`) | 1.2 |
| 스택의 최솟값·최댓값 | `MinStack` (`{ value, count }` 보조 스택) | 1.3 |
| 겹치는 예약 시간 | `merge`, `insert` (반열림 구간, 튜플 복사) | 1.4 |
| 정렬된 데이터의 범위 개수 | `fixedLowerBound`, `fixedUpperBound` (탐색 범위 `[lo, hi)`) | 2.1 |
| 부분 수정 API | `fixedApplyPatch` (`'field' in patch`, 화이트리스트) | 2.3 |
| 되돌리기 | `History` (불변 상태) | 2.4 |
| 용량 제한 캐시 | `MapLRU` (삭제 후 재삽입), `LinkedLRU` (보초 노드) | 3.1, 3.2 |
| 시간 제한 캐시 | `TtlStore` (시계 주입, 지연 만료) | 3.4 |
| 같은 요청의 중복 호출 방지 | `fixedMemoizeAsync` (진행 중 Promise 공유) | 4.1 |
| 연속 이벤트 줄이기 | `debounce`, `throttle` (`cancel`, `flush`, 참조 해제) | 4.2 |
| 동시 실행 수 제한 | `promisePool` (worker N개) | 4.3 |
| 일시적 실패 복구 | `retry` (백오프, 지터, 취소) | 4.4 |
| 모듈 간 알림 | `EventEmitter` (타입 맵, snapshot 순회) | 4.5 |
| 목록을 계층 구조로 | `listToTree` (`Map` 색인, 순환 검사) | 5.1 |
| 중첩 객체 복사·비교 | `deepClone`, `deepEqual` (`WeakMap`) | 5.2, 5.3 |
| 테스트와 운영의 시계가 다름 | 가상 시계 주입 / `performance.now()` / `Date.now()` | 6장 |
| 큰 용량 캐시와 작은 용량 캐시 | `createLru` (`ArrayLRU` 또는 `MapLRU`) | 6장 |
| 환경 변수·JSON 설정 | `parseCapacity` (변환 후 런타임 검사) | 6장 |
| 끝점 포함 여부가 다른 구간 | `merge`의 `halfOpen` 옵션 | 1.4, 6장 |
