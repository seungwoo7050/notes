# notes 마스터 참조 색인 (`INDEX`)

이 문서는 `notes` 저장소 전 권역의 모든 최하단 절(`### \`X.Y\``)과 실습·프로젝트 장(`## N장`)을 **불변 앵커(`<a id="...">`)**, **적용 언어**, **핵심 키워드** 기준으로 색인한 마스터 참조 원장입니다. 외부 저장소(`mynote`, `pr-note`, `code-write-practice`, 개발로그)에서 특정 원리·구현 절을 직접 링크할 때 이 색인의 경로와 `#id` 슬러그를 사용합니다.

> 자동 생성 파일: `python3 scripts/sync_toc_and_index.py` 실행 시 전 문서 헤딩과 `<a id>`에서 결정론적으로 재생성됩니다.

## 도메인별 단권 요약

| 도메인 | 문서 | 적용 언어 | 수록 절 수 |
| :--- | :--- | :--- | :---: |
| CS · Foundations | [자료구조 / 알고리즘 인터뷰·실무 가이드북](cs/algorithms.md) | `Python 3.12 · TypeScript` | 25 |
| CS · Foundations | [수리통계 · 회귀 · 실험설계 인터뷰·실무 가이드북](cs/statistics.md) | `R 4.6 · Python 3.12` | 26 |
| CS · Systems | [하드웨어 · 리눅스 커널 인터뷰·실무 가이드북](cs/systems/01-hardware-and-kernel.md) | `C++20 · C17 (Linux/POSIX)` | 25 |
| CS · Systems | [스토리지 엔진 · 데이터 파이프라인 인터뷰·실무 가이드북](cs/systems/02-storage-and-data-pipelines.md) | `C++20 · PostgreSQL SQL · Rust · Go` | 19 |
| CS · Systems | [네트워크 전송 · 고성능 RPC · 분산 캐시 인터뷰·실무 가이드북](cs/systems/03-network-and-caching.md) | `Rust · Go` | 15 |
| CS · Systems | [분산 합의 · 레질리언스 · 결정론적 검증 인터뷰·실무 가이드북](cs/systems/04-distributed-and-verification.md) | `Go · Rust` | 18 |
| CS · Systems | [시스템 보안 · 샌드박싱 · 암호/인가 인터뷰·실무 가이드북](cs/systems/05-security-and-sandboxing.md) | `C17 (Linux) · Rust · Go` | 15 |
| CS · Systems | [AI · LLM 학습/서빙 · 에이전트 시스템 인터뷰·실무 가이드북](cs/systems/06-ai-systems.md) | `Python 3.12 · C++20` | 19 |
| Languages | [JavaScript / TypeScript 인터뷰·실무 가이드북](languages/js-ts.md) | `JavaScript · TypeScript` | 45 |
| Languages | [C (C17 · POSIX) 인터뷰·실무 가이드북](languages/c.md) | `C17 · POSIX` | 29 |
| Languages | [Modern C++ (C++17/20) 인터뷰·실무 가이드북](languages/cpp.md) | `C++17 · C++20` | 31 |
| Languages | [Go 인터뷰·실무 가이드북](languages/go.md) | `Go 1.24~1.26` | 37 |
| Languages | [Rust 인터뷰·실무 가이드북](languages/rust.md) | `Rust (2021 Edition)` | 36 |
| Web · Backend | [Node.js / NestJS 백엔드 인터뷰·실무 가이드북](web/nodejs-nestjs.md) | `TypeScript · Node.js · NestJS` | 38 |
| Web · Backend | [Python / FastAPI 백엔드 인터뷰·실무 가이드북](web/python-fastapi.md) | `Python 3.11+ · FastAPI` | 38 |
| Web · Frontend | [React / Next.js 인터뷰·실무 가이드북](web/react-nextjs.md) | `TypeScript · TSX · React · Next.js` | 34 |
| Practice · TypeScript | [TypeScript — 핵심 자료구조, O(1) LRU/TTL 캐시 및 비동기 동시성 제어](practice/ts/00-core-data-structures.md) | `TypeScript` | 7 |
| Practice · TypeScript | [TypeScript (NestJS) — RESTful API 설계, 런타임 입력 검증 및 표준 에러 규격화](practice/ts/01-rest-api-and-validation.md) | `TypeScript · NestJS · SQLite` | 6 |
| Practice · TypeScript | [TypeScript (NestJS · SQL) — RDBMS 쿼리 최적화, N+1 배치 로딩 및 복합 커서 페이지네이션](practice/ts/02-rdbms-query-and-pagination.md) | `TypeScript · NestJS · SQL` | 6 |
| Practice · TypeScript | [TypeScript (NestJS · PostgreSQL) — 동시성 제어, 멱등 주문 파이프라인 및 장애 격리](practice/ts/03-concurrency-and-idempotency.md) | `TypeScript · NestJS · SQL` | 8 |
| Practice · TypeScript | [TypeScript (NestJS · PostgreSQL · Node.js) — 비동기 이벤트(Outbox·SSE), 캐시 스탬피드 방어 및 회복탄력성](practice/ts/04-async-outbox-cache-and-realtime.md) | `TypeScript · NestJS · SQL` | 9 |
| Practice · TypeScript | [TypeScript (React 19 · Web Fetch) — 비동기 데이터 페칭, 동시 401 토큰 갱신, SWR 캐시 및 경합 제어](practice/ts/05-async-fetching-swr-and-race.md) | `TypeScript · TSX · React` | 10 |
| Practice · TypeScript | [TypeScript (Next.js · React 19) — SSR 렌더링 경계, 서버 캐시 무효화 및 테크니컬 SEO](practice/ts/06-ssr-cache-and-seo.md) | `TypeScript · TSX · Next.js` | 11 |
| Practice · TypeScript | [TypeScript (Node.js · Web Crypto) — OWASP 웹 보안 방어선(SSRF·경로 이탈·CSRF·CSP·상수 시간 서명)](practice/ts/07-security-owasp-and-web-defense.md) | `TypeScript · Full-stack` | 9 |
| Projects · Web Full-stack | [node-order — 독립형 커머스 백엔드·스토어프론트·백오피스·MCP 아키텍처](projects/node-order.md) | `TypeScript · NestJS · Next.js · PostgreSQL · Redis` | 11 |
| Projects · Frontend PWA | [Horang — 완전 정적 오프라인 PWA와 다국어 콘텐츠 무결성·거점역 경로 탐색 엔진 아키텍처](projects/horang.md) | `TypeScript · Next.js · Service Worker · Cloudflare Workers` | 8 |
| Projects · Browser Extension | [medi-bridge — 네이버 지도 위 무서버 4-플랫폼 비급여 최저가 비교 브릿지 아키텍처](projects/medi-bridge.md) | `TypeScript · Chrome MV3 · React · Shadow DOM · Workers` | 7 |
| Projects · Cross-Platform | [Hamkke — 장거리 커플을 위한 2인 전용 공간 격리, 다중 시간대·비행 추정 및 크로스플랫폼 컴플라이언스 아키텍처](projects/hamkke.md) | `TypeScript · Next.js · tRPC · PostgreSQL · Capacitor` | 9 |
| Projects · Realtime Server | [pong-pong — 20Hz 서버 권위 고정 틱 물리 연산, 원자적 WebSocket 티켓 인증 및 60fps 선형 보간 기반 실시간 멀티플레이어 Pong 아키텍처](projects/pong-pong.md) | `TypeScript · Fastify · WebSocket · Next.js · PostgreSQL` | 7 |
| Projects · Backend Go | [idemguard — 원자적 선점·RFC 8785 JCS SHA-256 지문 대조·채널 브로드캐스트 기반 Go HTTP 멱등성 미들웨어 및 L7 프록시 아키텍처](projects/idemguard.md) | `Go · PostgreSQL · RFC 8785 JCS` | 5 |
| Projects · Backend Go | [pgrelay — PostgreSQL 트랜잭셔널 아웃박스 · 웹훅 릴레이 엔진 아키텍처](projects/pgrelay.md) | `Go · PostgreSQL · LISTEN/NOTIFY · SKIP LOCKED` | 5 |
| Projects · Backend Go | [aigate — 컨텍스트 격리 Single-Flight, 3상태 서킷 브레이커 페일오버 및 무버퍼 SSE 게이트웨이 아키텍처](projects/aigate.md) | `Go · HTTP Proxy · Single-Flight · SSE` | 5 |
| Projects · Applied AI | [citeguard — 증분 해시 동기화, 한국어 조사 분리 Hybrid RRF 및 3중 근거 검증 RAG 아키텍처](projects/citeguard.md) | `Python · FastAPI · Hybrid RRF · RAG Verification` | 6 |
| Projects · Graphics Web | [Typography Playground — 유니코드 수학 기호 변환기, 베지어·earcut 삼각분할과 WebGL2/Web Worker 키네틱 스튜디오 아키텍처](projects/typography-playground.md) | `TypeScript · Next.js · WebGL2 · Web Worker` | 6 |
| Projects · Frontend Architecture | [portfolio-template — 3단계 Zod 검증 게이트, 공통 ViewModel · 5종 독립 렌더러 분리, URL 쿼리 SSR 테마 전환과 고정 Fixture 비주얼 회귀 아키텍처](projects/portfolio-template.md) | `TypeScript · Next.js · Zod · Visual Regression` | 6 |

---

## [자료구조 / 알고리즘 인터뷰·실무 가이드북](cs/algorithms.md)

- **분류:** CS · Foundations · **적용 언어:** `Python 3.12 · TypeScript`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 선형 메모리와 상각 최적화 | [`0.0` [Bridge 0] 출발선: 점근 비용 모델, 캐시 지역성, 그리고 불변식](cs/algorithms.md#cost-model-cache-locality-and-invariants) | `#cost-model-cache-locality-and-invariants` | — |
| 구획 1. 선형 메모리와 상각 최적화 | [`0.5` [Bridge 1] 연속 배열의 양끝 병목과 원형 버퍼 기반 데크(Deque)](cs/algorithms.md#ring-buffer-deque) | `#ring-buffer-deque` | `Deque` |
| 구획 1. 선형 메모리와 상각 최적화 | [`1.0` 상각 복잡도와 퍼텐셜 기법(Amortized Analysis)](cs/algorithms.md#amortized-analysis-and-potential-method) | `#amortized-analysis-and-potential-method` | `Amortized`, `Analysis` |
| 구획 1. 선형 메모리와 상각 최적화 | [`1.5` 단조 스택과 단조 데크(Monotonic Stack & Deque)](cs/algorithms.md#monotonic-stack-and-deque) | `#monotonic-stack-and-deque` | `Monotonic`, `Stack`, `Deque` |
| 구획 2. 해시 내부 구조와 확률적 필터 | [`2.0` [Bridge 2] 직접 주소 지정에서 해시 함수와 적재율(α)로](cs/algorithms.md#direct-addressing-and-load-factor) | `#direct-addressing-and-load-factor` | — |
| 구획 2. 해시 내부 구조와 확률적 필터 | [`2.4` 충돌 해결의 두 축: 분리 연결법 vs 개방 주소법과 Tombstone](cs/algorithms.md#chaining-vs-open-addressing-tombstone) | `#chaining-vs-open-addressing-tombstone` | `vs`, `Tombstone` |
| 구획 2. 해시 내부 구조와 확률적 필터 | [`2.8` 결정론적 해시의 역습: Hash Flooding DoS와 시드 해시 방어](cs/algorithms.md#hash-flooding-dos-and-siphash) | `#hash-flooding-dos-and-siphash` | `Hash`, `Flooding` |
| 구획 2. 해시 내부 구조와 확률적 필터 | [`3.2` 공간을 압축한 존재 판별: 블룸 필터(Bloom Filter)](cs/algorithms.md#bloom-filter-probabilistic-membership) | `#bloom-filter-probabilistic-membership` | `Bloom`, `Filter` |
| 구획 3. 단조 결정 탐색과 분할 정복 | [`3.6` [Bridge 3] 해시 조회의 한계와 콜 스택 프레임 비용 모델](cs/algorithms.md#hash-limits-and-call-stack-cost) | `#hash-limits-and-call-stack-cost` | — |
| 구획 3. 단조 결정 탐색과 분할 정복 | [`4.1` 매개변수 탐색과 반열린 구간 이분 탐색(Parametric Binary Search)](cs/algorithms.md#parametric-binary-search-half-open) | `#parametric-binary-search-half-open` | `Parametric`, `Binary`, `Search` |
| 구획 3. 단조 결정 탐색과 분할 정복 | [`4.6` 분할 정복과 마스터 정리(Divide & Conquer and Master Theorem)](cs/algorithms.md#divide-and-conquer-master-theorem) | `#divide-and-conquer-master-theorem` | `Divide`, `Conquer`, `and`, `Master`, `Theorem` |
| 구획 4. 힙, 정렬의 한계와 선택 | [`5.0` [Bridge 4] 배열 기반 완전 이진 트리와 이진 힙(Binary Heap) 불변식](cs/algorithms.md#array-binary-heap-invariants) | `#array-binary-heap-invariants` | `Binary`, `Heap` |
| 구획 4. 힙, 정렬의 한계와 선택 | [`5.5` 비교 정렬의 하한 Ω(N log N), TimSort, 그리고 외부 정렬](cs/algorithms.md#comparison-sort-lower-bound-timsort-external) | `#comparison-sort-lower-bound-timsort-external` | `log`, `TimSort` |
| 구획 4. 힙, 정렬의 한계와 선택 | [`6.0` 전체 정렬의 낭비 제거: 스트리밍 Top-K 최소 힙 vs 3-Way Quickselect](cs/algorithms.md#streaming-topk-heap-vs-quickselect) | `#streaming-topk-heap-vs-quickselect` | `Top-K`, `vs`, `Way`, `Quickselect` |
| 구획 5. 균형 탐색과 문자열 오토마타 | [`6.4` [Bridge 5] 동적 순서 유지와 이진 탐색 트리(BST)의 O(N) 퇴화](cs/algorithms.md#bst-degeneration-to-linear) | `#bst-degeneration-to-linear` | `BST` |
| 구획 5. 균형 탐색과 문자열 오토마타 | [`6.8` 자가 균형 탐색 구조: AVL vs Red-Black Tree vs SkipList](cs/algorithms.md#avl-vs-red-black-vs-skiplist) | `#avl-vs-red-black-vs-skiplist` | `AVL`, `vs`, `Red-Black`, `Tree`, `SkipList` |
| 구획 5. 균형 탐색과 문자열 오토마타 | [`7.2` 문자열 탐색의 두 축: 접두사 트라이(기수 트리) vs KMP 실패 함수](cs/algorithms.md#trie-radix-vs-kmp-failure-function) | `#trie-radix-vs-kmp-failure-function` | `vs`, `KMP` |
| 구획 6. 그래프 의존성과 최단 경로 | [`7.6` [Bridge 6] 트리에서 일반 그래프로: 인접 리스트와 기본 탐색 O(V + E)](cs/algorithms.md#adjacency-list-and-graph-traversal) | `#adjacency-list-and-graph-traversal` | — |
| 구획 6. 그래프 의존성과 최단 경로 | [`8.0` 동적 연결성 판별: 서로소 집합(Union-Find)의 경로 압축과 랭크 합치기](cs/algorithms.md#union-find-path-compression-and-rank) | `#union-find-path-compression-and-rank` | `Union-Find` |
| 구획 6. 그래프 의존성과 최단 경로 | [`8.4` 방향 그래프 의존성과 순환 탐지: Kahn 진입차수 vs 3색 DFS](cs/algorithms.md#dag-cycle-detection-kahn-vs-dfs) | `#dag-cycle-detection-kahn-vs-dfs` | `Kahn`, `vs`, `DFS` |
| 구획 6. 그래프 의존성과 최단 경로 | [`8.8` 가중치 최단 경로와 완화: Dijkstra 불변식 vs Bellman-Ford](cs/algorithms.md#shortest-path-dijkstra-vs-bellman-ford) | `#shortest-path-dijkstra-vs-bellman-ford` | `Dijkstra`, `vs`, `Bellman-Ford` |
| 구획 7. 최적화 설계와 계산 한계 돌파 | [`9.1` [Bridge 7] 상태 공간 DAG 위상 완화와 의사 다항 시간(Pseudo-polynomial Time)의 함정](cs/algorithms.md#state-space-dag-and-pseudo-polynomial) | `#state-space-dag-and-pseudo-polynomial` | `DAG`, `Pseudo-polynomial`, `Time` |
| 구획 7. 최적화 설계와 계산 한계 돌파 | [`9.4` 동적 계획법(DP) vs 탐욕 알고리즘(Greedy), 그리고 교환 논증](cs/algorithms.md#dp-vs-greedy-exchange-argument) | `#dp-vs-greedy-exchange-argument` | `DP`, `vs`, `Greedy` |
| 구획 7. 최적화 설계와 계산 한계 돌파 | [`9.7` 계산 한계의 식별: P, NP, NP-Hard 다항시간 환원과 근사 전략](cs/algorithms.md#p-np-nphard-reductions-and-approximation) | `#p-np-nphard-reductions-and-approximation` | `NP`, `NP-Hard` |
| 구획 7. 최적화 설계와 계산 한계 돌파 | [`10.0` 종착점: 정수 계획법(ILP)의 LP 완화와 약쌍대성·강쌍대성 인증서](cs/algorithms.md#ilp-lp-relaxation-and-duality) | `#ilp-lp-relaxation-and-duality` | `ILP`, `LP` |

## [수리통계 · 회귀 · 실험설계 인터뷰·실무 가이드북](cs/statistics.md)

- **분류:** CS · Foundations · **적용 언어:** `R 4.6 · Python 3.12`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 원자 벡터, 3값 논리, Copy-on-Modify와 벡터화 비용 모델 | [`0.0` [Bridge 0] 멘탈 모델 브리지: 스칼라 없는 세계(Atomic Vector), 1-based 인덱싱, 묵시적 강제 형변환 계층](cs/statistics.md#r-atomic-vectors-and-coercion) | `#r-atomic-vectors-and-coercion` | `Atomic`, `Vector`, `based` |
| 구획 1. 원자 벡터, 3값 논리, Copy-on-Modify와 벡터화 비용 모델 | [`0.4` 묵시적 재활용(Vector Recycling) 함정과 IEEE 754 부동소수점 비교 규율](cs/statistics.md#vector-recycling-and-ieee754) | `#vector-recycling-and-ieee754` | `Vector`, `Recycling`, `IEEE` |
| 구획 1. 원자 벡터, 3값 논리, Copy-on-Modify와 벡터화 비용 모델 | [`0.8` 결측과 부재의 분리: NA 3값 논리(Kleene Logic) vs NULL vs NaN/Inf 전파](cs/statistics.md#na-kleene-logic-vs-null-nan) | `#na-kleene-logic-vs-null-nan` | `NA`, `Kleene`, `Logic`, `vs`, `NULL`, `NaN/Inf` |
| 구획 1. 원자 벡터, 3값 논리, Copy-on-Modify와 벡터화 비용 모델 | [`1.2` Copy-on-Modify(참조 카운트) 메모리 모델, 사전 할당, 벡터화 vs 루프의 진실](cs/statistics.md#copy-on-modify-and-vectorization) | `#copy-on-modify-and-vectorization` | `Copy-on-Modify`, `vs` |
| 구획 2. 열 지향 데이터 프레임, 지연 평가(NSE), 수식(`formula`)과 설계 행렬 | [`1.6` [Bridge 1] 동종 버퍼 너머의 테이블 구조: list 포인터 배열, 열 우선 matrix, 열 지향 data.frame](cs/statistics.md#list-matrix-and-dataframe-memory) | `#list-matrix-and-dataframe-memory` | `list`, `matrix`, `data`, `frame` |
| 구획 2. 열 지향 데이터 프레임, 지연 평가(NSE), 수식(`formula`)과 설계 행렬 | [`2.0` 부분집합 추출 불변식(`[` vs `[[` vs `$`)과 factor 정수 레벨 인코딩 함정](cs/statistics.md#subsetting-brackets-and-factor-pitfalls) | `#subsetting-brackets-and-factor-pitfalls` | `$`, `vs`, `factor` |
| 구획 2. 열 지향 데이터 프레임, 지연 평가(NSE), 수식(`formula`)과 설계 행렬 | [`2.4` 렉시컬 스코핑, 약속 객체(Promise) 지연 평가, 그리고 비표준 평가(NSE)의 원리와 경계](cs/statistics.md#lexical-scoping-promises-and-nse) | `#lexical-scoping-promises-and-nse` | `Promise`, `NSE` |
| 구획 2. 열 지향 데이터 프레임, 지연 평가(NSE), 수식(`formula`)과 설계 행렬 | [`2.8` 통계 모델링의 컴파일러: Wilkinson-Rogers 수식(y ~ x1 * x2)과 설계 행렬(model.matrix)](cs/statistics.md#wilkinson-rogers-formula-and-model-matrix) | `#wilkinson-rogers-formula-and-model-matrix` | `Wilkinson-Rogers`, `x1`, `x2`, `model`, `matrix` |
| 구획 3. 표본 분포, 수치 안정 온라인 집계, 베이즈 추론과 MLE/MAP 정규화 | [`3.2` [Bridge 2] 데이터 행렬에서 확률 생성 모델로: 대수의 법칙(LLN), 중심극한정리(CLT), 95% 신뢰구간의 불변식](cs/statistics.md#lln-clt-and-confidence-intervals) | `#lln-clt-and-confidence-intervals` | `LLN`, `CLT` |
| 구획 3. 표본 분포, 수치 안정 온라인 집계, 베이즈 추론과 MLE/MAP 정규화 | [`3.6` 자유도 소모와 베셀 보정(n - 1), 유효숫자 소실(Catastrophic Cancellation), Welford 온라인 분산](cs/statistics.md#bessel-correction-and-welford-variance) | `#bessel-correction-and-welford-variance` | `Catastrophic`, `Cancellation`, `Welford` |
| 구획 3. 표본 분포, 수치 안정 온라인 집계, 베이즈 추론과 MLE/MAP 정규화 | [`4.0` 조건부 확률의 역전: 베이즈 기저율 함정(Base Rate Fallacy)과 희귀 이상 탐지 아키텍처](cs/statistics.md#bayes-base-rate-fallacy) | `#bayes-base-rate-fallacy` | `Base`, `Rate`, `Fallacy` |
| 구획 3. 표본 분포, 수치 안정 온라인 집계, 베이즈 추론과 MLE/MAP 정규화 | [`4.4` 점추정에서 정규화로: 최대우도 추정(MLE) 과적합과 MAP(L2 Ridge · L1 Lasso 사전분포 동치성)](cs/statistics.md#mle-overfitting-and-map-ridge-lasso) | `#mle-overfitting-and-map-ridge-lasso` | `MLE`, `MAP`, `L2`, `Ridge`, `L1`, `Lasso` |
| 구획 4. 선형 회귀(OLS) 투영 기하학, 교란 통제, 4대 잔차 진단과 일반화선형모형(GLM) | [`4.8` [Bridge 3] OLS 선형 회귀의 열공간 직교 투영 기하학(H = X(X^T X)^-1 X^T)과 분산 분해](cs/statistics.md#ols-orthogonal-projection-geometry) | `#ols-orthogonal-projection-geometry` | `OLS` |
| 구획 4. 선형 회귀(OLS) 투영 기하학, 교란 통제, 4대 잔차 진단과 일반화선형모형(GLM) | [`5.2` 편회귀 계수의 추론(t · 부분 F 검정), Frisch-Waugh-Lovell 정리, 심슨의 역설 방어](cs/statistics.md#fwl-theorem-and-simpsons-paradox) | `#fwl-theorem-and-simpsons-paradox` | `Frisch-Waugh-Lovell` |
| 구획 4. 선형 회귀(OLS) 투영 기하학, 교란 통제, 4대 잔차 진단과 일반화선형모형(GLM) | [`5.6` OLS 4대 가정 파괴와 잔차 진단 체계: 이분산성(HC3), 정규성, 레버리지·Cook's D, 다중공선성(VIF)](cs/statistics.md#ols-diagnostics-hc3-leverage-vif) | `#ols-diagnostics-hc3-leverage-vif` | `OLS`, `HC3`, `Cook`, `VIF` |
| 구획 4. 선형 회귀(OLS) 투영 기하학, 교란 통제, 4대 잔차 진단과 일반화선형모형(GLM) | [`6.0` 정규 오차 너머의 일반화선형모형(GLM): 로지스틱·포아송 회귀, IRLS, 이탈도(Deviance)와 과산포](cs/statistics.md#glm-logistic-poisson-irls-deviance) | `#glm-logistic-poisson-irls-deviance` | `GLM`, `IRLS`, `Deviance` |
| 구획 5. 온라인 A/B 테스트 설계, Peeking 위양성 통제, 다중 가설 검정(FDR) | [`6.4` [Bridge 4] 상관관계에서 인과 실험으로: 가설 검정 구조, 효과 크기, 최소 감지 효과(MDE)와 검정력(Power) 설계](cs/statistics.md#ab-testing-mde-and-statistical-power) | `#ab-testing-mde-and-statistical-power` | `MDE`, `Power` |
| 구획 5. 온라인 A/B 테스트 설계, Peeking 위양성 통제, 다중 가설 검정(FDR) | [`6.8` 2표본·비모수 검정의 실무 표준: Welch t-검정, 분할표 검정, 순위합·치환(Permutation)·부트스트랩](cs/statistics.md#welch-t-test-permutation-and-bootstrap) | `#welch-t-test-permutation-and-bootstrap` | `Welch`, `t-`, `Permutation` |
| 구획 5. 온라인 A/B 테스트 설계, Peeking 위양성 통제, 다중 가설 검정(FDR) | [`7.2` 온라인 A/B 테스트의 치명적 함정: 반복 조회(Peeking) 위양성 폭발과 순차 검정·SRM 게이트](cs/statistics.md#ab-peeking-sequential-testing-and-srm) | `#ab-peeking-sequential-testing-and-srm` | `A/B`, `Peeking`, `SRM` |
| 구획 5. 온라인 A/B 테스트 설계, Peeking 위양성 통제, 다중 가설 검정(FDR) | [`7.6` 다중 가설 검정 폭발 방어: FWER(Bonferroni · Holm) vs 위발견율(Benjamini-Hochberg FDR)](cs/statistics.md#multiple-testing-fwer-vs-bh-fdr) | `#multiple-testing-fwer-vs-bh-fdr` | `FWER`, `Bonferroni`, `Holm`, `vs`, `Benjamini-Hochberg`, `FDR` |
| 구획 6. 수치 선형대수 안정성, PCA, 볼록 최적화·ELBO, 강건 분포 드리프트 감시 | [`8.0` [Bridge 5] 수식과 부동소수점 하드웨어의 단층: 정규방정식 solve(t(X) %*% X)의 조건수 제곱 붕괴](cs/statistics.md#normal-equations-condition-number-collapse) | `#normal-equations-condition-number-collapse` | `solve` |
| 구획 6. 수치 선형대수 안정성, PCA, 볼록 최적화·ELBO, 강건 분포 드리프트 감시 | [`8.4` 수치 선형대수 표준 해법: Householder QR 분해(lm.fit)와 SVD 의사역행렬·스펙트럼 Ridge 감쇠](cs/statistics.md#householder-qr-and-svd-pseudoinverse) | `#householder-qr-and-svd-pseudoinverse` | `Householder`, `QR`, `lm`, `fit`, `SVD`, `Ridge` |
| 구획 6. 수치 선형대수 안정성, PCA, 볼록 최적화·ELBO, 강건 분포 드리프트 감시 | [`8.8` 주성분 분석(PCA)의 스펙트럼 분해·Eckart-Young 최적 근사와 스케일 독점·데이터 누수 방어](cs/statistics.md#pca-eckart-young-and-scaling-leakage) | `#pca-eckart-young-and-scaling-leakage` | `PCA`, `Eckart-Young` |
| 구획 6. 수치 선형대수 안정성, PCA, 볼록 최적화·ELBO, 강건 분포 드리프트 감시 | [`9.2` 볼록 최적화 기하학: 헤시안 양반정치(PSD) 전역 최적성과 이방성 곡률 경사하강법 발산 임계 조건](cs/statistics.md#convex-optimization-hessian-and-gd-step) | `#convex-optimization-hessian-and-gd-step` | `PSD` |
| 구획 6. 수치 선형대수 안정성, PCA, 볼록 최적화·ELBO, 강건 분포 드리프트 감시 | [`9.6` 잠재 변수 추론과 발산의 비대칭성: 젠센 부등식(ELBO) 기반 EM 알고리즘과 Forward vs Reverse KL](cs/statistics.md#elbo-em-and-kl-divergence-asymmetry) | `#elbo-em-and-kl-divergence-asymmetry` | `ELBO`, `EM`, `Forward`, `vs`, `Reverse`, `KL` |
| 구획 6. 수치 선형대수 안정성, PCA, 볼록 최적화·ELBO, 강건 분포 드리프트 감시 | [`10.0` 종착점 — 두터운 꼬리(Heavy-Tail) 강건 이상 탐지(MAD)와 1차원 Wasserstein-1 드리프트 파이프라인](cs/statistics.md#mad-robust-anomaly-and-wasserstein-drift) | `#mad-robust-anomaly-and-wasserstein-drift` | `Heavy-Tail`, `MAD`, `Wasserstein-1` |

## [하드웨어 · 리눅스 커널 인터뷰·실무 가이드북](cs/systems/01-hardware-and-kernel.md)

- **분류:** CS · Systems · **적용 언어:** `C++20 · C17 (Linux/POSIX)`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 파이프라인·분기 예측·SIMD 벡터화와 캐시 일관성·무할당 설계 | [`0.0` [Bridge 0] 지연 시간 위계, 슈퍼스칼라 파이프라인, 데이터 의존성 사슬 해체(ILP)](cs/systems/01-hardware-and-kernel.md#latency-hierarchy-and-ilp) | `#latency-hierarchy-and-ilp` | `ILP` |
| 구획 1. 파이프라인·분기 예측·SIMD 벡터화와 캐시 일관성·무할당 설계 | [`0.4` 분기 예측기(BTB/PHT) 실패 페널티와 Branchless(`cmov`) 조건부 선택 설계](cs/systems/01-hardware-and-kernel.md#branch-prediction-and-cmov) | `#branch-prediction-and-cmov` | `cmov`, `BTB/PHT`, `Branchless` |
| 구획 1. 파이프라인·분기 예측·SIMD 벡터화와 캐시 일관성·무할당 설계 | [`0.8` 캐시 라인(`64B`) 공간 지역성과 `AoS → SoA` 레이아웃 변환 · SIMD 벡터화](cs/systems/01-hardware-and-kernel.md#cache-line-aos-soa-simd) | `#cache-line-aos-soa-simd` | `64B`, `AoS → SoA`, `SIMD` |
| 구획 1. 파이프라인·분기 예측·SIMD 벡터화와 캐시 일관성·무할당 설계 | [`1.2` 캐시 일관성(MESI · Store Buffer)과 거짓 공유(`alignas(64)`) 격리](cs/systems/01-hardware-and-kernel.md#mesi-coherence-and-false-sharing) | `#mesi-coherence-and-false-sharing` | `alignas(64`, `MESI`, `Store`, `Buffer` |
| 구획 1. 파이프라인·분기 예측·SIMD 벡터화와 캐시 일관성·무할당 설계 | [`1.6` Roofline 모델(`FLOPs/Byte` 산술 강도)과 핫 패스 무할당(Arena / `thread_local` Bump 할당자)](cs/systems/01-hardware-and-kernel.md#roofline-model-and-arena-allocator) | `#roofline-model-and-arena-allocator` | `FLOPs/Byte`, `thread_local`, `Roofline`, `Arena`, `Bump` |
| 구획 2. 가상메모리, TLB, 요구 페이징·오버커밋, VFS·`mmap`·`fsync` | [`2.0` [Bridge 1] 가상↔물리 주소 변환(4단계 페이지 테이블)과 TLB · Huge Pages](cs/systems/01-hardware-and-kernel.md#page-table-tlb-and-hugepages) | `#page-table-tlb-and-hugepages` | `TLB`, `Huge`, `Pages` |
| 구획 2. 가상메모리, TLB, 요구 페이징·오버커밋, VFS·`mmap`·`fsync` | [`2.4` 요구 페이징, Swap 스래싱, 리눅스 메모리 오버커밋과 OOM Killer](cs/systems/01-hardware-and-kernel.md#demand-paging-swap-and-overcommit) | `#demand-paging-swap-and-overcommit` | `Swap`, `OOM`, `Killer` |
| 구획 2. 가상메모리, TLB, 요구 페이징·오버커밋, VFS·`mmap`·`fsync` | [`2.8` VFS(`dentry`/`inode`), OS Page Cache, `mmap` 페이지 폴트와 `O_DIRECT` 경계](cs/systems/01-hardware-and-kernel.md#vfs-page-cache-and-mmap) | `#vfs-page-cache-and-mmap` | `dentry`, `inode`, `mmap`, `O_DIRECT`, `VFS`, `OS` |
| 구획 2. 가상메모리, TLB, 요구 페이징·오버커밋, VFS·`mmap`·`fsync` | [`3.2` `write()` 완료의 착각: `fsync`/`fdatasync` 내구성 배리어와 원자적 `rename` 디렉터리 동기화](cs/systems/01-hardware-and-kernel.md#fsync-durability-and-atomic-rename) | `#fsync-durability-and-atomic-rename` | `write`, `fsync`, `fdatasync`, `rename` |
| 구획 3. 모드 전환, `cgroups` CFS, 하드웨어 `CAS`·메모리 배리어·ABA | [`3.6` [Bridge 2] 유저↔커널 모드 전환(Syscall/vDSO)과 컨테이너 자원 경계(`Namespaces` 개요 · `cgroups v2` CFS 스로틀링)](cs/systems/01-hardware-and-kernel.md#mode-switch-namespaces-and-cfs) | `#mode-switch-namespaces-and-cfs` | `Namespaces`, `cgroups v2`, `Syscall/vDSO`, `CFS` |
| 구획 3. 모드 전환, `cgroups` CFS, 하드웨어 `CAS`·메모리 배리어·ABA | [`4.0` 하드웨어 원자 연산(`CAS`)과 C++20 메모리 배리어(`relaxed` · `acquire-release` · `seq_cst`)](cs/systems/01-hardware-and-kernel.md#cas-atomics-and-memory-barriers) | `#cas-atomics-and-memory-barriers` | `CAS`, `relaxed`, `acquire-release`, `seq_cst`, `C++20` |
| 구획 3. 모드 전환, `cgroups` CFS, 하드웨어 `CAS`·메모리 배리어·ABA | [`4.4` Lock-free의 함정: ABA 문제(세대 카운터 패킹)와 지연 회수(Epoch/Hazard 원리)](cs/systems/01-hardware-and-kernel.md#lockfree-aba-and-reclamation) | `#lockfree-aba-and-reclamation` | `Lock-`, `ABA`, `Epoch/Hazard` |
| 구획 3. 모드 전환, `cgroups` CFS, 하드웨어 `CAS`·메모리 배리어·ABA | [`4.8` 경쟁 강도별 동기화 비용 역전: TTAS Spinlock(`pause`/백오프) vs Adaptive Mutex 손익분기](cs/systems/01-hardware-and-kernel.md#spinlock-ttas-vs-adaptive-mutex) | `#spinlock-ttas-vs-adaptive-mutex` | `pause`, `TTAS`, `Spinlock`, `vs`, `Adaptive`, `Mutex` |
| 구획 4. 블로킹 동기화(Futex/CondVar), 데드락 4조건, 단일 호스트 IPC | [`5.2` 블로킹 동기화 체계: Linux `futex` 2단계 경로, Mutex, Semaphore, Condition Variable `while` 재검사](cs/systems/01-hardware-and-kernel.md#futex-mutex-and-condvar) | `#futex-mutex-and-condvar` | `futex`, `while`, `Linux`, `Mutex`, `Semaphore`, `Condition` |
| 구획 4. 블로킹 동기화(Futex/CondVar), 데드락 4조건, 단일 호스트 IPC | [`5.6` 데드락 성립 4조건과 실무 타파 전략(락 순서 정규화 · `std::scoped_lock` · 타임아웃)](cs/systems/01-hardware-and-kernel.md#deadlock-conditions-and-prevention) | `#deadlock-conditions-and-prevention` | `std::scoped_lock` |
| 구획 4. 블로킹 동기화(Futex/CondVar), 데드락 4조건, 단일 호스트 IPC | [`6.0` 단일 호스트 커널 IPC 트레이드오프: Pipe, UDS(`SCM_RIGHTS` FD 전달), POSIX Shared Memory](cs/systems/01-hardware-and-kernel.md#kernel-ipc-pipe-uds-shm) | `#kernel-ipc-pipe-uds-shm` | `SCM_RIGHTS`, `IPC`, `Pipe`, `UDS`, `FD`, `POSIX` |
| 구획 4. 블로킹 동기화(Futex/CondVar), 데드락 4조건, 단일 호스트 IPC | [`6.4` 공유 메모리 무잠금 SPSC 링 버퍼 설계: 캐시 라인 경계 인덱스 캐싱과 배치 커밋](cs/systems/01-hardware-and-kernel.md#shm-lockfree-spsc-ring-buffer) | `#shm-lockfree-spsc-ring-buffer` | `SPSC` |
| 구획 5. `epoll` 한계와 `io_uring` 공유 링 버퍼(SQ/CQ) · Zero-Copy 전송 | [`6.8` [Bridge 3] `epoll`(LT vs ET · `EPOLLEXCLUSIVE`) 레디니스 모델과 시스콜·유저 복사 병목의 한계](cs/systems/01-hardware-and-kernel.md#epoll-readiness-limits) | `#epoll-readiness-limits` | `epoll`, `EPOLLEXCLUSIVE`, `LT`, `vs`, `ET` |
| 구획 5. `epoll` 한계와 `io_uring` 공유 링 버퍼(SQ/CQ) · Zero-Copy 전송 | [`7.3` `io_uring` 공유 링 버퍼(SQ/CQ) 메모리 배리어 프로토콜, Registered Buffers/Files, `SQPOLL`](cs/systems/01-hardware-and-kernel.md#io-uring-sq-cq-architecture) | `#io-uring-sq-cq-architecture` | `io_uring`, `SQPOLL`, `SQ/CQ`, `Registered`, `Buffers/Files` |
| 구획 5. `epoll` 한계와 `io_uring` 공유 링 버퍼(SQ/CQ) · Zero-Copy 전송 | [`7.8` Zero-Copy 데이터 경로: `sendfile`, `splice` 파이프 페이지 이동, `MSG_ZEROCOPY` 완료 알림 핀 수명](cs/systems/01-hardware-and-kernel.md#zero-copy-splice-and-msg-zerocopy) | `#zero-copy-splice-and-msg-zerocopy` | `sendfile`, `splice`, `MSG_ZEROCOPY`, `Zero-Copy` |
| 구획 5. `epoll` 한계와 `io_uring` 공유 링 버퍼(SQ/CQ) · Zero-Copy 전송 | [`8.2` 고성능 I/O 엔진 선택 기준: Reactor(`epoll`) vs Proactor(`io_uring`) 손익분기와 배압 설계](cs/systems/01-hardware-and-kernel.md#reactor-vs-proactor-backpressure) | `#reactor-vs-proactor-backpressure` | `epoll`, `io_uring`, `I/O`, `Reactor`, `vs`, `Proactor` |
| 구획 6. `eBPF` 검증기·JIT·Maps와 `XDP` 패킷 가속 · 커널 관측 | [`8.6` [Bridge 4] 커널 모듈 크래시 위험을 넘어: `eBPF` 정적 검증기(Verifier) 안전성 증명과 JIT 실행 모델](cs/systems/01-hardware-and-kernel.md#ebpf-verifier-and-jit) | `#ebpf-verifier-and-jit` | `eBPF`, `Verifier`, `JIT` |
| 구획 6. `eBPF` 검증기·JIT·Maps와 `XDP` 패킷 가속 · 커널 관측 | [`9.1` `eBPF` Maps(`PERCPU_ARRAY` · `RINGBUF`) 무잠금 집계와 `kprobe`/`tracepoint`/`uprobe` 계측](cs/systems/01-hardware-and-kernel.md#ebpf-maps-and-probes) | `#ebpf-maps-and-probes` | `eBPF`, `PERCPU_ARRAY`, `RINGBUF`, `kprobe`, `tracepoint`, `uprobe` |
| 구획 6. `eBPF` 검증기·JIT·Maps와 `XDP` 패킷 가속 · 커널 관측 | [`9.6` 네트워크 드라이버 최전선: `XDP`(`XDP_DROP`/`XDP_REDIRECT`) 초고속 패킷 필터링 아키텍처](cs/systems/01-hardware-and-kernel.md#xdp-packet-processing) | `#xdp-packet-processing` | `XDP`, `XDP_DROP`, `XDP_REDIRECT` |
| 구획 6. `eBPF` 검증기·JIT·Maps와 `XDP` 패킷 가속 · 커널 관측 | [`10.0` 하드웨어 PMC(`perf`) · Off-CPU 분석 · `eBPF` 지연 히스토그램 통합 테일 레이턴시 진단](cs/systems/01-hardware-and-kernel.md#perf-offcpu-and-ebpf-histograms) | `#perf-offcpu-and-ebpf-histograms` | `perf`, `eBPF`, `PMC`, `Off-CPU` |

## [스토리지 엔진 · 데이터 파이프라인 인터뷰·실무 가이드북](cs/systems/02-storage-and-data-pipelines.md)

- **분류:** CS · Systems · **적용 언어:** `C++20 · PostgreSQL SQL · Rust · Go`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. WAL, Buffer Pool, Slotted Page, B+Tree vs LSM-Tree | [`0.0` [Bridge 0] OS Page Cache의 한계와 WAL(LSN · Steal/No-Force) · Buffer Pool Pin/Dirty 관리](cs/systems/02-storage-and-data-pipelines.md#wal-and-buffer-pool) | `#wal-and-buffer-pool` | `OS`, `Page`, `WAL`, `LSN`, `Steal/No-Force`, `Buffer` |
| 구획 1. WAL, Buffer Pool, Slotted Page, B+Tree vs LSM-Tree | [`0.6` Slotted Page 물리 레이아웃(헤더↔튜플 역방향 성장 · Line Pointer · Torn Page 방어)](cs/systems/02-storage-and-data-pipelines.md#slotted-page-and-torn-page-defense) | `#slotted-page-and-torn-page-defense` | `Slotted`, `Page`, `Line`, `Pointer`, `Torn` |
| 구획 1. WAL, Buffer Pool, Slotted Page, B+Tree vs LSM-Tree | [`1.2` B+Tree(제자리 갱신·페이지 분할) vs LSM-Tree(MemTable·SSTable·Bloom Filter·Compaction)](cs/systems/02-storage-and-data-pipelines.md#btree-vs-lsm-tree) | `#btree-vs-lsm-tree` | `B+Tree`, `vs`, `LSM-Tree`, `MemTable`, `SSTable`, `Bloom` |
| 구획 1. WAL, Buffer Pool, Slotted Page, B+Tree vs LSM-Tree | [`1.8` 3대 증폭(Write · Read · Space Amplification) 정량 비교와 워크로드별 엔진 선택](cs/systems/02-storage-and-data-pipelines.md#storage-amplification-tradeoffs) | `#storage-amplification-tradeoffs` | `Write`, `Read`, `Space`, `Amplification` |
| 구획 2. MVCC 2종 구현, 격리 수준 4단계, Record/Gap/Next-Key Lock, CBO | [`2.4` [Bridge 1] MVCC 두 가지 물리 구현(Undo Log 체인 vs Append-only 버저닝과 `VACUUM` Bloat)](cs/systems/02-storage-and-data-pipelines.md#mvcc-undo-vs-append-vacuum) | `#mvcc-undo-vs-append-vacuum` | `VACUUM`, `MVCC`, `Undo`, `Log`, `vs`, `Append-only` |
| 구획 2. MVCC 2종 구현, 격리 수준 4단계, Record/Gap/Next-Key Lock, CBO | [`3.0` 격리 수준 4단계와 이상현상 해부(Lost Update · Write Skew · SSI 직렬화 충돌 감지)](cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies) | `#isolation-levels-and-anomalies` | `Lost`, `Update`, `Write`, `Skew`, `SSI` |
| 구획 2. MVCC 2종 구현, 격리 수준 4단계, Record/Gap/Next-Key Lock, CBO | [`3.6` DB 락 계층과 인덱스 종속성(Record · Gap · Next-Key Lock, 무인덱스 전범위 잠금 장애)](cs/systems/02-storage-and-data-pipelines.md#record-gap-and-next-key-locks) | `#record-gap-and-next-key-locks` | `DB`, `Record`, `Gap`, `Next-Key`, `Lock` |
| 구획 2. MVCC 2종 구현, 격리 수준 4단계, Record/Gap/Next-Key Lock, CBO | [`4.2` 조인 물리 연산자(NLJ · Hash · Merge Join)와 복합·커버링 인덱스(`INCLUDE`) 설계](cs/systems/02-storage-and-data-pipelines.md#physical-join-operators-and-covering-index) | `#physical-join-operators-and-covering-index` | `INCLUDE`, `NLJ`, `Hash`, `Merge`, `Join` |
| 구획 2. MVCC 2종 구현, 격리 수준 4단계, Record/Gap/Next-Key Lock, CBO | [`4.8` 비용 기반 옵티마이저(CBO) 통계 추정 오차와 `EXPLAIN (ANALYZE, BUFFERS)` 판독](cs/systems/02-storage-and-data-pipelines.md#cbo-statistics-and-explain-analyze) | `#cbo-statistics-and-explain-analyze` | `EXPLAIN (ANALYZE, BUFFERS`, `CBO` |
| 구획 3. 행 기반(NSM) vs 컬럼형(DSM/PAX) 물리 구조와 Parquet 인코딩 | [`5.3` [Bridge 2] OLTP 행 스토어(NSM)의 분석 쿼리 캐시 낭비와 Parquet(Row Group · Column Chunk · Page) 구조](cs/systems/02-storage-and-data-pipelines.md#oltp-row-vs-olap-columnar-parquet) | `#oltp-row-vs-olap-columnar-parquet` | `OLTP`, `NSM`, `Parquet`, `Row`, `Group`, `Column` |
| 구획 3. 행 기반(NSM) vs 컬럼형(DSM/PAX) 물리 구조와 Parquet 인코딩 | [`5.9` 컬럼형 경량 압축 인코딩 구현: Dictionary 인코딩, Run-Length Encoding(`RLE`), Bit-Packing/Delta](cs/systems/02-storage-and-data-pipelines.md#columnar-dictionary-rle-bitpacking) | `#columnar-dictionary-rle-bitpacking` | `RLE`, `Dictionary`, `Run-Length`, `Encoding`, `Bit-Packing/Delta` |
| 구획 3. 행 기반(NSM) vs 컬럼형(DSM/PAX) 물리 구조와 Parquet 인코딩 | [`6.5` Zone Map(Min/Max) · Page Index 프루닝과 압축 상태 직접 조건 평가(Predicate Pushdown)](cs/systems/02-storage-and-data-pipelines.md#zonemap-pruning-and-predicate-pushdown) | `#zonemap-pruning-and-predicate-pushdown` | `Zone`, `Map`, `Min/Max`, `Page`, `Index`, `Predicate` |
| 구획 4. Late Materialization과 벡터화 배치 실행 엔진 | [`7.0` Tuple-at-a-Time 가상 호출 병목 타파: Arrow식 컬럼형 고정 배치 버퍼와 Validity Bitmap](cs/systems/02-storage-and-data-pipelines.md#vectorized-batch-and-validity-bitmap) | `#vectorized-batch-and-validity-bitmap` | `Tuple-at-a-Time`, `Validity`, `Bitmap` |
| 구획 4. Late Materialization과 벡터화 배치 실행 엔진 | [`7.8` Selection Vector 분기 없는 필터링과 Late Materialization(지연 컬럼 조립) 실행 엔진 구현](cs/systems/02-storage-and-data-pipelines.md#selection-vector-and-late-materialization) | `#selection-vector-and-late-materialization` | `Selection`, `Vector`, `Late`, `Materialization` |
| 구획 5. 분산 로그 세그먼트 물리 구조와 파티션 순서·내구성 불변식 | [`8.3` [Bridge 3] 불변 Append-Only 로그 세그먼트(`.log` + 희소 오프셋 인덱스 이분 탐색 + 보존/컴팩션)](cs/systems/02-storage-and-data-pipelines.md#append-only-log-segments-and-sparse-index) | `#append-only-log-segments-and-sparse-index` | `log`, `Append-Only` |
| 구획 5. 분산 로그 세그먼트 물리 구조와 파티션 순서·내구성 불변식 | [`8.7` 파티션 키 해싱 전순서 불변식과 ISR(In-Sync Replicas) High Watermark 가시성 경계](cs/systems/02-storage-and-data-pipelines.md#partition-ordering-and-isr-watermark) | `#partition-ordering-and-isr-watermark` | `ISR`, `In-Sync`, `Replicas`, `High`, `Watermark` |
| 구획 5. 분산 로그 세그먼트 물리 구조와 파티션 순서·내구성 불변식 | [`9.1` 멱등 프로듀서(`PID + Seq`) 중복 차단과 전달 보장(At-least-once + 멱등 소비 vs EOS 경계)](cs/systems/02-storage-and-data-pipelines.md#idempotent-producer-and-delivery-semantics) | `#idempotent-producer-and-delivery-semantics` | `PID + Seq`, `At-least-once`, `vs`, `EOS` |
| 구획 6. 컨슈머 그룹 리밸런싱과 End-to-End 배압 · 부하 차단 | [`9.5` 컨슈머 리밸런싱 프로토콜(Eager STW 폭풍 vs Cooperative Sticky 점진 이관)과 오프셋 커밋 순서](cs/systems/02-storage-and-data-pipelines.md#consumer-group-cooperative-rebalancing) | `#consumer-group-cooperative-rebalancing` | `Eager`, `STW`, `vs`, `Cooperative`, `Sticky` |
| 구획 6. 컨슈머 그룹 리밸런싱과 End-to-End 배압 · 부하 차단 | [`10.0` 대규모 텔레메트리 수집 생존술: Bounded 큐, 마이크로 배칭, End-to-End 배압 전파와 우선순위 Load Shedding](cs/systems/02-storage-and-data-pipelines.md#telemetry-backpressure-and-load-shedding) | `#telemetry-backpressure-and-load-shedding` | `Bounded`, `End-to-End`, `Load`, `Shedding` |

## [네트워크 전송 · 고성능 RPC · 분산 캐시 인터뷰·실무 가이드북](cs/systems/03-network-and-caching.md)

- **분류:** CS · Systems · **적용 언어:** `Rust · Go`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. TCP 흐름/혼잡 제어(`RWND`/`CWND`/BBR)와 HTTP/2 · HTTP/3(QUIC) | [`0.0` [Bridge 0] BDP, TCP 흐름 제어(`RWND`)와 혼잡 제어(`CWND` · CUBIC vs BBR 파이프 처리량 모델)](cs/systems/03-network-and-caching.md#tcp-rwnd-cwnd-and-bbr-model) | `#tcp-rwnd-cwnd-and-bbr-model` | `RWND`, `CWND`, `BDP`, `TCP`, `CUBIC`, `vs` |
| 구획 1. TCP 흐름/혼잡 제어(`RWND`/`CWND`/BBR)와 HTTP/2 · HTTP/3(QUIC) | [`0.9` HOL Blocking의 계층 이동: HTTP/1.1 파이프라이닝 한계와 HTTP/2 단일 TCP 멀티플렉싱 손실 전파](cs/systems/03-network-and-caching.md#hol-blocking-http1-to-http2) | `#hol-blocking-http1-to-http2` | `HOL`, `HTTP/1`, `HTTP/2`, `TCP` |
| 구획 1. TCP 흐름/혼잡 제어(`RWND`/`CWND`/BBR)와 HTTP/2 · HTTP/3(QUIC) | [`1.8` QUIC / HTTP/3: UDP 위 독립 스트림 공간, Connection ID 망 전환 무중단 유지, 1-RTT/0-RTT 통합](cs/systems/03-network-and-caching.md#quic-http3-streams-and-migration) | `#quic-http3-streams-and-migration` | `QUIC`, `HTTP/3`, `UDP`, `Connection`, `ID`, `RTT/0-RTT` |
| 구획 2. L4 vs L7 로드밸런싱과 제로카피 HTTP/1.1 상태 머신 파서 | [`2.6` [Bridge 1] L4(DSR/Maglev 해싱) vs L7 프록시 절단선과 Stateful 연결(WebSocket/gRPC) 수평 확장](cs/systems/03-network-and-caching.md#l4-vs-l7-load-balancing-stateful) | `#l4-vs-l7-load-balancing-stateful` | `L4`, `DSR/Maglev`, `vs`, `L7`, `Stateful`, `WebSocket/gRPC` |
| 구획 2. L4 vs L7 로드밸런싱과 제로카피 HTTP/1.1 상태 머신 파서 | [`3.4` HTTP/1.1 바이트 스트림 경계 모호성(`Content-Length` vs `Transfer-Encoding`)과 Request Smuggling(`CL.TE`/`TE.CL`)](cs/systems/03-network-and-caching.md#http11-framing-and-request-smuggling) | `#http11-framing-and-request-smuggling` | `Content-Length`, `Transfer-Encoding`, `CL.TE`, `TE.CL`, `HTTP/1`, `vs` |
| 구획 2. L4 vs L7 로드밸런싱과 제로카피 HTTP/1.1 상태 머신 파서 | [`4.2` `&[u8]` 제로카피 슬라이스 기반 RFC 9112 엄격 HTTP/1.1 상태 머신 파서 구현(이중 CL·CL+TE 즉시 거부)](cs/systems/03-network-and-caching.md#rust-zerocopy-http11-parser) | `#rust-zerocopy-http11-parser` | `&[u8`, `RFC`, `HTTP/1`, `CL`, `CL+TE` |
| 구획 3. 고성능 RPC 프레이밍과 직렬화 · 프로세스/FFI 경계 병목 진단 | [`4.8` [Bridge 2] 스키마 진화(Protobuf TLV Varint) vs Zero-Copy 버퍼(FlatBuffers/Cap'n Proto 오프셋 테이블) 원리](cs/systems/03-network-and-caching.md#binary-serialization-tlv-vs-zerocopy) | `#binary-serialization-tlv-vs-zerocopy` | `Protobuf`, `TLV`, `Varint`, `vs`, `Zero-Copy`, `FlatBuffers/Cap` |
| 구획 3. 고성능 RPC 프레이밍과 직렬화 · 프로세스/FFI 경계 병목 진단 | [`5.4` 길이 접두 멀티플렉싱 RPC 프레임 코덱과 Allocation Bomb 상한 방어 구현](cs/systems/03-network-and-caching.md#rpc-framing-codec-and-allocation-bomb) | `#rpc-framing-codec-and-allocation-bomb` | `RPC`, `Allocation`, `Bomb` |
| 구획 3. 고성능 RPC 프레이밍과 직렬화 · 프로세스/FFI 경계 병목 진단 | [`6.0` 아키텍처 절단선 정량 진단: FFI(C ABI / CGO / PyO3 경계 마샬링 비용) vs 로컬 IPC vs 네트워크 RPC 손익분기](cs/systems/03-network-and-caching.md#ffi-ipc-rpc-architecture-cutline) | `#ffi-ipc-rpc-architecture-cutline` | `FFI`, `ABI`, `CGO`, `PyO3`, `vs`, `IPC` |
| 구획 4. 커넥션 풀 수명 주기와 Tail Latency Hedging | [`6.6` 커넥션 풀 내부 불변식: Stale Idle 반쪽 종료 레이스, Max Lifetime 지터 회전, 획득 대기 데드라인](cs/systems/03-network-and-caching.md#connection-pool-lifecycle-invariants) | `#connection-pool-lifecycle-invariants` | `Stale`, `Idle`, `Max`, `Lifetime` |
| 구획 4. 커넥션 풀 수명 주기와 Tail Latency Hedging | [`7.4` 팬아웃 `p99` 지연 증폭 수리 모델과 `context` 취소 연동 Tail Latency Hedging + Retry Budget 토큰 제어 구현](cs/systems/03-network-and-caching.md#tail-latency-hedging-and-retry-budget) | `#tail-latency-hedging-and-retry-budget` | `p99`, `context`, `Tail`, `Latency`, `Hedging`, `Retry` |
| 구획 5. HTTP 캐시 제어 규약과 CDN 엣지 무효화 | [`8.0` [Bridge 3] `Cache-Control`(`s-maxage` · `stale-while-revalidate`), `ETag`/`304` 재검증, 불변 에셋 해싱](cs/systems/03-network-and-caching.md#http-cache-control-and-revalidation) | `#http-cache-control-and-revalidation` | `Cache-Control`, `s-maxage`, `stale-while-revalidate`, `ETag` |
| 구획 5. HTTP 캐시 제어 규약과 CDN 엣지 무효화 | [`8.8` CDN 캐시 키 정규화(`Vary` 파편화 · Cache Poisoning 방어), Origin Shield, Surrogate-Key 즉시 무효화](cs/systems/03-network-and-caching.md#cdn-cache-key-poisoning-and-purge) | `#cdn-cache-key-poisoning-and-purge` | `Vary`, `CDN`, `Cache`, `Poisoning`, `Origin`, `Shield` |
| 구획 6. 분산 캐시 배치 패턴과 3대 캐시 장애 방어 코디네이터 | [`9.4` Cache-Aside(Delete vs Set 경합과 지연 이중 삭제), Read/Write-Through, Write-Behind 유실 경계](cs/systems/03-network-and-caching.md#distributed-cache-topologies-and-races) | `#distributed-cache-topologies-and-races` | `Cache-Aside`, `Delete`, `vs`, `Set`, `Read/Write-Through`, `Write-Behind` |
| 구획 6. 분산 캐시 배치 패턴과 3대 캐시 장애 방어 코디네이터 | [`10.0` 3대 캐시 장애(Stampede · Penetration · Avalanche) 방어 코디네이터: 샤딩 `singleflight` + `context` 취소 분리 + Soft/Hard TTL 지터 + Negative Cache 구현](cs/systems/03-network-and-caching.md#multicore-singleflight-cache-coordinator) | `#multicore-singleflight-cache-coordinator` | `singleflight`, `context`, `Stampede`, `Penetration`, `Avalanche`, `Soft/Hard` |

## [분산 합의 · 레질리언스 · 결정론적 검증 인터뷰·실무 가이드북](cs/systems/04-distributed-and-verification.md)

- **분류:** CS · Systems · **적용 언어:** `Go · Rust`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 복제 지연 이상현상, 가상 노드 해싱 링, `Lamport`/`HLC`와 CAP/PACELC | [`0.0` [Bridge 0] 비동기 복제 지연 이상현상(Read-Your-Writes · Monotonic Reads 위반과 LSN 세션 피닝)](cs/systems/04-distributed-and-verification.md#replication-lag-anomalies-and-lsn-pinning) | `#replication-lag-anomalies-and-lsn-pinning` | `Read-Your-Writes`, `Monotonic`, `Reads`, `LSN` |
| 구획 1. 복제 지연 이상현상, 가상 노드 해싱 링, `Lamport`/`HLC`와 CAP/PACELC | [`0.6` 가상 노드(Virtual Nodes) 일관성 해싱 링과 Bounded Load 핫스팟 완화 구현](cs/systems/04-distributed-and-verification.md#consistent-hashing-virtual-nodes-bounded-load) | `#consistent-hashing-virtual-nodes-bounded-load` | `Virtual`, `Nodes`, `Bounded`, `Load` |
| 구획 1. 복제 지연 이상현상, 가상 노드 해싱 링, `Lamport`/`HLC`와 CAP/PACELC | [`1.2` 물리 시계 역행 한계와 단조/벽시계 분리, `Lamport` · `HLC`(Hybrid Logical Clock) 멀티코어 안전 구현](cs/systems/04-distributed-and-verification.md#physical-clocks-lamport-and-hlc) | `#physical-clocks-lamport-and-hlc` | `Lamport`, `HLC`, `Hybrid`, `Logical`, `Clock` |
| 구획 1. 복제 지연 이상현상, 가상 노드 해싱 링, `Lamport`/`HLC`와 CAP/PACELC | [`1.8` 선형성(Linearizability) 비용과 CAP · PACELC 정리의 실무 설계 적용](cs/systems/04-distributed-and-verification.md#linearizability-cap-and-pacelc) | `#linearizability-cap-and-pacelc` | `Linearizability`, `CAP`, `PACELC` |
| 구획 2. Split-Brain · 정족수 · `Raft` 합의 모델과 `Fencing Token` · 정식 `Saga` | [`2.4` [Bridge 1] Split-Brain 방어와 정족수(`W + R > N`) 정합성 한계(Sloppy Quorum · Read Repair)](cs/systems/04-distributed-and-verification.md#split-brain-and-quorum-limits) | `#split-brain-and-quorum-limits` | `W + R > N`, `Split-Brain`, `Sloppy`, `Quorum`, `Read`, `Repair` |
| 구획 2. Split-Brain · 정족수 · `Raft` 합의 모델과 `Fencing Token` · 정식 `Saga` | [`3.0` `Raft` 합의 상태 머신: Term 단조 불변식, Leader Election 로그 최신성 검증, Log Matching 과반 커밋 구현](cs/systems/04-distributed-and-verification.md#raft-consensus-state-machine) | `#raft-consensus-state-machine` | `Raft`, `Term`, `Leader`, `Election`, `Log`, `Matching` |
| 구획 2. Split-Brain · 정족수 · `Raft` 합의 모델과 `Fencing Token` · 정식 `Saga` | [`3.5` 분산 락의 착각(GC/스케줄링 지연 만료)과 단조 증가 `Fencing Token` 스토리지 원자 검증](cs/systems/04-distributed-and-verification.md#distributed-lock-fallacy-and-fencing-token) | `#distributed-lock-fallacy-and-fencing-token` | `Fencing Token`, `GC/` |
| 구획 2. Split-Brain · 정족수 · `Raft` 합의 모델과 `Fencing Token` · 정식 `Saga` | [`4.0` 2PC 블로킹 한계와 영속 상태 로그 기반 정식 `Saga` 오케스트레이터(순방향 재시도 · 역방향 멱등 보상 · Pivot 단계)](cs/systems/04-distributed-and-verification.md#saga-orchestrator-and-compensating-tx) | `#saga-orchestrator-and-compensating-tx` | `Saga`, `Pivot` |
| 구획 3. 유량 제어(`Rate Limit`)와 `Circuit Breaker` · `Bulkhead` | [`4.6` [Bridge 2] 재시도 폭풍(Retry Storm), 지수 백오프 Full Jitter, 계층형 `context` 데드라인 예산](cs/systems/04-distributed-and-verification.md#retry-storm-jitter-and-deadline-budget) | `#retry-storm-jitter-and-deadline-budget` | `context`, `Retry`, `Storm`, `Full`, `Jitter` |
| 구획 3. 유량 제어(`Rate Limit`)와 `Circuit Breaker` · `Bulkhead` | [`5.1` 유량 제어 알고리즘(고정/슬라이딩 윈도우 vs Token Bucket · GCRA) 멀티코어 안전 구현](cs/systems/04-distributed-and-verification.md#rate-limiting-token-bucket-and-gcra) | `#rate-limiting-token-bucket-and-gcra` | `vs`, `Token`, `Bucket`, `GCRA` |
| 구획 3. 유량 제어(`Rate Limit`)와 `Circuit Breaker` · `Bulkhead` | [`5.6` `sync/atomic` · `RWMutex` · `context` 기반 `CircuitBreaker`(Half-Open 단일 프로브 제한)와 세마포어 `Bulkhead` 구현](cs/systems/04-distributed-and-verification.md#circuit-breaker-and-bulkhead-isolation) | `#circuit-breaker-and-bulkhead-isolation` | `sync/atomic`, `RWMutex`, `context`, `CircuitBreaker`, `Bulkhead`, `Half-Open` |
| 구획 4. 상태 머신 정형 불변식, 속성 기반 테스트(PBT + Shrinking), 변이 테스트·퍼징 | [`6.2` [Bridge 3] 예제 기반 테스트의 한계와 상태 머신 정형 불변식(Safety vs Liveness, LTL 직관, 참조 모델 동치성)](cs/systems/04-distributed-and-verification.md#formal-invariants-safety-vs-liveness) | `#formal-invariants-safety-vs-liveness` | `Safety`, `vs`, `Liveness`, `LTL` |
| 구획 4. 상태 머신 정형 불변식, 속성 기반 테스트(PBT + Shrinking), 변이 테스트·퍼징 | [`7.0` 속성 기반 테스트(Property-Based Testing) 생성기와 최소 반례 자동 축소(Shrinking 트리 탐색) 엔진 구현](cs/systems/04-distributed-and-verification.md#property-based-testing-and-shrinking) | `#property-based-testing-and-shrinking` | `Property-Based`, `Testing`, `Shrinking` |
| 구획 4. 상태 머신 정형 불변식, 속성 기반 테스트(PBT + Shrinking), 변이 테스트·퍼징 | [`7.8` 테스트 감사 공학: 변이 테스트(Mutation Testing으로 AI/개발자의 약화된 Assertion 감사) 및 구조 인지 Fuzzing](cs/systems/04-distributed-and-verification.md#mutation-testing-and-structure-fuzzing) | `#mutation-testing-and-structure-fuzzing` | `Mutation`, `AI/`, `Assertion`, `Fuzzing` |
| 구획 5. 단일 스레드 결정론적 시뮬레이션 테스팅(DST) 재현 엔진 | [`8.4` [Bridge 4] 비결정성 3요소(벽시계 · 스케줄러 · 소켓) 박리와 FoundationDB/TigerBeetle식 DST 설계 원리](cs/systems/04-distributed-and-verification.md#deterministic-simulation-testing-principles) | `#deterministic-simulation-testing-principles` | `FoundationDB/`, `DST` |
| 구획 5. 단일 스레드 결정론적 시뮬레이션 테스팅(DST) 재현 엔진 | [`9.2` 단일 스레드 결정론적 시뮬레이션 테스팅(DST) 엔진 구현: 가상 시계 · 시드 PRNG · 네트워크 분할/드롭/재정렬 주입 및 `u64` 시드 재현](cs/systems/04-distributed-and-verification.md#single-threaded-dst-engine-implementation) | `#single-threaded-dst-engine-implementation` | `u64`, `DST`, `PRNG` |
| 구획 6. 무중단 마이그레이션과 Shadow Traffic 동등성 대사 | [`9.6` 무중단 마이그레이션 본선 무영향 Shadow Traffic 미러링(Bounded 비동기 드롭 채널 · 타임아웃 · 부수효과 격리)](cs/systems/04-distributed-and-verification.md#shadow-traffic-tap-isolation) | `#shadow-traffic-tap-isolation` | `Shadow`, `Traffic`, `Bounded` |
| 구획 6. 무중단 마이그레이션과 Shadow Traffic 동등성 대사 | [`10.0` 비결정 필드 정규화 기반 Shadow Traffic 동등성 대사기(Reconciler)와 점진적 Cutover 판정 게이트 구현](cs/systems/04-distributed-and-verification.md#shadow-diff-equivalence-reconciler) | `#shadow-diff-equivalence-reconciler` | `Shadow`, `Traffic`, `Reconciler`, `Cutover` |

## [시스템 보안 · 샌드박싱 · 암호/인가 인터뷰·실무 가이드북](cs/systems/05-security-and-sandboxing.md)

- **분류:** CS · Systems · **적용 언어:** `C17 (Linux) · Rust · Go`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 메모리 방어 3종, 컨테이너 탈옥 한계, `Capabilities` · `User Namespace` · `pivot_root` | [`0.0` [Bridge 0] 메모리 레이아웃 오염과 커널·컴파일러 방어 3종(Stack Canary · NX/`W^X` · ASLR/PIE) 및 Info Leak 한계](cs/systems/05-security-and-sandboxing.md#memory-corruption-canary-nx-aslr) | `#memory-corruption-canary-nx-aslr` | `W^X`, `Stack`, `Canary`, `NX`, `ASLR/PIE`, `Info` |
| 구획 1. 메모리 방어 3종, 컨테이너 탈옥 한계, `Capabilities` · `User Namespace` · `pivot_root` | [`0.6` 공유 호스트 커널 컨테이너의 탈옥(Escape) 공격 표면과 왜 기본 컨테이너는 적대적 코드 샌드박스가 아닌가](cs/systems/05-security-and-sandboxing.md#shared-kernel-container-escape-limits) | `#shared-kernel-container-escape-limits` | `Escape` |
| 구획 1. 메모리 방어 3종, 컨테이너 탈옥 한계, `Capabilities` · `User Namespace` · `pivot_root` | [`1.2` Linux `Capabilities` 최소 권한 절단(`CAP_SYS_ADMIN` 박탈 · `PR_SET_NO_NEW_PRIVS`) 구현](cs/systems/05-security-and-sandboxing.md#linux-capabilities-and-no-new-privs) | `#linux-capabilities-and-no-new-privs` | `Capabilities`, `CAP_SYS_ADMIN`, `PR_SET_NO_NEW_PRIVS`, `Linux` |
| 구획 1. 메모리 방어 3종, 컨테이너 탈옥 한계, `Capabilities` · `User Namespace` · `pivot_root` | [`1.8` Rootless `User Namespace` UID/GID 매핑 격리와 `mount` 네임스페이스 + `pivot_root`(`chroot` 탈출 방어) 구현](cs/systems/05-security-and-sandboxing.md#user-namespace-and-pivot-root) | `#user-namespace-and-pivot-root` | `User Namespace`, `mount`, `pivot_root`, `chroot`, `Rootless`, `UID/GID` |
| 구획 2. `seccomp-bpf` · Landlock/LSM과 `gVisor` vs `Firecracker MicroVM` vs `Wasm/WASI` | [`2.4` `seccomp-bpf` 아키텍처 검증(`AUDIT_ARCH_*`)과 시스콜 화이트리스트 BPF 필터 직접 구현](cs/systems/05-security-and-sandboxing.md#seccomp-bpf-syscall-allowlist) | `#seccomp-bpf-syscall-allowlist` | `seccomp-bpf`, `AUDIT_ARCH_*`, `BPF` |
| 구획 2. `seccomp-bpf` · Landlock/LSM과 `gVisor` vs `Firecracker MicroVM` vs `Wasm/WASI` | [`3.1` LSM 계층(AppArmor/SELinux)과 비특권 프로세스 자가 파일시스템 샌드박싱 `Landlock` 시스콜 구현](cs/systems/05-security-and-sandboxing.md#landlock-and-lsm-isolation) | `#landlock-and-lsm-isolation` | `Landlock`, `LSM`, `AppArmor/SELinux` |
| 구획 2. `seccomp-bpf` · Landlock/LSM과 `gVisor` vs `Firecracker MicroVM` vs `Wasm/WASI` | [`3.8` 적대적 멀티테넌트 격리 트레이드오프(`gVisor` vs `Firecracker MicroVM`/KVM vs `Wasm/WASI`) 및 사이드채널 · 네트워크 Egress 통제](cs/systems/05-security-and-sandboxing.md#gvisor-firecracker-wasm-sandbox-tradeoffs) | `#gvisor-firecracker-wasm-sandbox-tradeoffs` | `gVisor`, `Firecracker MicroVM`, `Wasm/WASI`, `vs`, `KVM`, `Egress` |
| 구획 3. 대칭 암호 모드와 `AES-256-GCM` AEAD 불변식 | [`4.4` [Bridge 1] ECB 패턴 노출 · CBC Padding Oracle 취약점과 기밀성+무결성 결합 AEAD로의 수렴](cs/systems/05-security-and-sandboxing.md#block-cipher-modes-to-aead) | `#block-cipher-modes-to-aead` | `ECB`, `CBC`, `Padding`, `Oracle` |
| 구획 3. 대칭 암호 모드와 `AES-256-GCM` AEAD 불변식 | [`5.4` `AES-256-GCM` Nonce 재사용 참사 방지(Affine 일회성 논스 래퍼), AAD(`tenant_id`) 문맥 바인딩, 키 회전 버전 헤더 구현](cs/systems/05-security-and-sandboxing.md#aes-256-gcm-nonce-and-aad-binding) | `#aes-256-gcm-nonce-and-aad-binding` | `AES-256-GCM`, `tenant_id`, `Nonce`, `Affine`, `AAD` |
| 구획 4. KMS/HSM 신뢰 경계와 `Drop` 메모리 제로화(`Zeroize`) 봉투 암호화 | [`6.0` KMS/HSM 마스터 키(KEK) 비노출 불변식과 봉투 암호화(Envelope Encryption) 수명 주기](cs/systems/05-security-and-sandboxing.md#kms-hsm-and-envelope-encryption) | `#kms-hsm-and-envelope-encryption` | `KMS/HSM`, `KEK`, `Envelope`, `Encryption` |
| 구획 4. KMS/HSM 신뢰 경계와 `Drop` 메모리 제로화(`Zeroize`) 봉투 암호화 | [`6.8` 복호화된 평문 DEK의 RAII `Drop` 결정론적 메모리 제로화(`write_volatile` + 컴파일러 펜스 `Zeroize`) 및 상수 시간 검증 봉투 암호화 엔진](cs/systems/05-security-and-sandboxing.md#dek-raii-zeroize-and-constant-time) | `#dek-raii-zeroize-and-constant-time` | `Drop`, `write_volatile`, `Zeroize`, `RAII` |
| 구획 5. ECDHE · PKI · TLS 1.3(`0-RTT` 위험)과 서비스 간 `mTLS` | [`7.4` [Bridge 2] ECDHE 순방향 비밀성, PKI 인증서 체인 검증, TLS 1.3 핸드셰이크와 `0-RTT` 재전송 방어 게이트](cs/systems/05-security-and-sandboxing.md#ecdhe-pki-and-tls13-0rtt-risk) | `#ecdhe-pki-and-tls13-0rtt-risk` | `0-RTT`, `ECDHE`, `PKI`, `TLS` |
| 구획 5. ECDHE · PKI · TLS 1.3(`0-RTT` 위험)과 서비스 간 `mTLS` | [`8.6` 성곽 모델 붕괴와 Zero-Trust 내부망: 단기 인증서 자동 회전 및 SPIFFE SAN 검증 서비스 간 `mTLS` 구현](cs/systems/05-security-and-sandboxing.md#zero-trust-and-service-mtls) | `#zero-trust-and-service-mtls` | `mTLS`, `Zero-Trust`, `SPIFFE`, `SAN` |
| 구획 6. `OAuth 2.1 + PKCE` · `OIDC` · Passkey와 `RBAC` · `ABAC` · Zanzibar `ReBAC`(`Zookie`) | [`9.3` `OAuth 2.1 + PKCE(S256)` · Refresh Token 재사용 탐지, `OIDC` 클레임 검증, WebAuthn Passkey 피싱 저항 원리](cs/systems/05-security-and-sandboxing.md#oauth21-pkce-oidc-and-passkey) | `#oauth21-pkce-oidc-and-passkey` | `OAuth 2.1 + PKCE(S256`, `OIDC`, `Refresh`, `Token`, `WebAuthn`, `Passkey` |
| 구획 6. `OAuth 2.1 + PKCE` · `OIDC` · Passkey와 `RBAC` · `ABAC` · Zanzibar `ReBAC`(`Zookie`) | [`10.0` `RBAC`/`ABAC` 한계와 Zanzibar식 그래프 인가(`ReBAC` Relation Tuple · New Enemy 문제 차단 스냅샷 토큰 `Zookie`) 인가 엔진 구현](cs/systems/05-security-and-sandboxing.md#rbac-abac-and-zanzibar-rebac-zookie) | `#rbac-abac-and-zanzibar-rebac-zookie` | `RBAC`, `ABAC`, `ReBAC`, `Zookie`, `Relation`, `Tuple` |

## [AI · LLM 학습/서빙 · 에이전트 시스템 인터뷰·실무 가이드북](cs/systems/06-ai-systems.md)

- **분류:** CS · Systems · **적용 언어:** `Python 3.12 · C++20`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 시점 데이터 누수, 불균형 평가(PR-AUC · 보정), 분포 드리프트(PSI · Wasserstein-1) | [`0.0` [Bridge 0] 편향-분산 분해와 프로덕션 3대 시점 데이터 누수(Point-in-Time Join 위반 · 전처리 Fit 누수 · 타깃 누수) 차단 검증기](cs/systems/06-ai-systems.md#temporal-data-leakage-and-point-in-time-join) | `#temporal-data-leakage-and-point-in-time-join` | `Point-in-Time`, `Join`, `Fit` |
| 구획 1. 시점 데이터 누수, 불균형 평가(PR-AUC · 보정), 분포 드리프트(PSI · Wasserstein-1) | [`0.7` 클래스 불균형에서 ROC-AUC의 착시 vs PR-AUC, 비용 행렬 임계값 최적화, 확률 보정(ECE · Temperature Scaling)](cs/systems/06-ai-systems.md#imbalanced-pr-auc-and-calibration) | `#imbalanced-pr-auc-and-calibration` | `ROC-`, `vs`, `PR-AUC`, `ECE`, `Temperature`, `Scaling` |
| 구획 1. 시점 데이터 누수, 불균형 평가(PR-AUC · 보정), 분포 드리프트(PSI · Wasserstein-1) | [`1.4` 배포 후 무소음 성능 저하(Silent Failure): 공변량·개념 드리프트와 온라인 PSI · 1차원 Wasserstein-1 감시 게이트](cs/systems/06-ai-systems.md#distribution-drift-psi-and-wasserstein) | `#distribution-drift-psi-and-wasserstein` | `Silent`, `Failure`, `PSI`, `Wasserstein-1` |
| 구획 2. 메모리 4대 요소, 혼합 정밀도(`FP16`/`BF16`/`FP8`), 체크포인팅, 분산 학습(`DDP`/`ZeRO`) | [`2.0` [Bridge 1] GPU 학습 메모리 4대 요소 정량 산식(가중치·그래디언트·AdamW 상태·활성화)과 Decoupled Weight Decay(`AdamW`) · Cosine Warmup](cs/systems/06-ai-systems.md#gpu-training-memory-and-adamw) | `#gpu-training-memory-and-adamw` | `AdamW`, `GPU`, `Decoupled`, `Weight`, `Decay`, `Cosine` |
| 구획 2. 메모리 4대 요소, 혼합 정밀도(`FP16`/`BF16`/`FP8`), 체크포인팅, 분산 학습(`DDP`/`ZeRO`) | [`2.5` 혼합 정밀도 물리학: `FP16` 지수 언더플로와 Dynamic Loss Scaling 상태 머신 vs `BF16` vs `FP8` 블록 스케일링](cs/systems/06-ai-systems.md#mixed-precision-fp16-bf16-fp8) | `#mixed-precision-fp16-bf16-fp8` | `FP16`, `BF16`, `FP8`, `Dynamic`, `Loss`, `Scaling` |
| 구획 2. 메모리 4대 요소, 혼합 정밀도(`FP16`/`BF16`/`FP8`), 체크포인팅, 분산 학습(`DDP`/`ZeRO`) | [`3.0` 연산↔메모리 교환: 활성화 재계산(Activation Checkpointing)과 Gradient Accumulation 실효 배치 동치성](cs/systems/06-ai-systems.md#activation-checkpointing-and-grad-accum) | `#activation-checkpointing-and-grad-accum` | `Activation`, `Checkpointing`, `Gradient`, `Accumulation` |
| 구획 2. 메모리 4대 요소, 혼합 정밀도(`FP16`/`BF16`/`FP8`), 체크포인팅, 분산 학습(`DDP`/`ZeRO`) | [`3.5` 분산 학습 통신·메모리 절단선: `DDP` Ring All-Reduce 버킷 중첩 vs `ZeRO Stage 1/2/3`(FSDP) 상태 샤딩 · TP/PP 경계](cs/systems/06-ai-systems.md#distributed-training-ddp-and-zero) | `#distributed-training-ddp-and-zero` | `DDP`, `ZeRO Stage 1/2/3`, `Ring`, `All-Reduce`, `vs`, `FSDP` |
| 구획 3. Byte-Level BPE, Causal Self-Attention, RoPE, GQA, LoRA | [`4.0` [Bridge 2] UTF-8 Byte-Level BPE 병합 알고리즘 구현과 토큰 단편화 · Special Token 인젝션 경계](cs/systems/06-ai-systems.md#byte-level-bpe-tokenization) | `#byte-level-bpe-tokenization` | `UTF-8`, `Byte-Level`, `BPE`, `Special`, `Token` |
| 구획 3. Byte-Level BPE, Causal Self-Attention, RoPE, GQA, LoRA | [`4.5` Causal Self-Attention(`1/sqrt(d_k)` · 마스킹 · `O(S^2)` 장벽)과 Pre-RMSNorm · SwiGLU 블록](cs/systems/06-ai-systems.md#causal-self-attention-rmsnorm-swiglu) | `#causal-self-attention-rmsnorm-swiglu` | `1/sqrt(d_k`, `O(S^2`, `Causal`, `Self-Attention`, `Pre-RMSNorm`, `SwiGLU` |
| 구획 3. Byte-Level BPE, Causal Self-Attention, RoPE, GQA, LoRA | [`5.0` 상대 위치 회전 인코딩(`RoPE` 주파수 스케일링)과 KV 대역폭 절감 `MHA → MQA → GQA` 구현](cs/systems/06-ai-systems.md#rope-and-grouped-query-attention) | `#rope-and-grouped-query-attention` | `RoPE`, `MHA → MQA → GQA`, `KV` |
| 구획 3. Byte-Level BPE, Causal Self-Attention, RoPE, GQA, LoRA | [`5.5` 저랭크 적응 `LoRA`(`ΔW = (α/r)B·A`, `B=0` 초기화 불변식, 추론 가중치 병합 지연 `0`, 멀티 어댑터 서빙)](cs/systems/06-ai-systems.md#lora-low-rank-adaptation-and-merging) | `#lora-low-rank-adaptation-and-merging` | `LoRA`, `ΔW = (α/r)B·A`, `B=0` |
| 구획 4. HBM↔SRAM 장벽과 Online Softmax 타일링(`C++20`), `PagedAttention`, Continuous Batching, Speculative Decoding | [`6.0` [Bridge 3] Compute-Bound Prefill(TTFT) vs Memory-Bandwidth-Bound Decode(ITL) 산술 강도와 Roofline 병목 전환](cs/systems/06-ai-systems.md#prefill-compute-vs-decode-memory-wall) | `#prefill-compute-vs-decode-memory-wall` | `Compute-Bound`, `Prefill`, `TTFT`, `vs`, `Memory-Bandwidth-Bound`, `Decode` |
| 구획 4. HBM↔SRAM 장벽과 Online Softmax 타일링(`C++20`), `PagedAttention`, Continuous Batching, Speculative Decoding | [`6.5` HBM↔SRAM 장벽과 FlashAttention 핵심 원리: Online Softmax 타일링(`Python 3.12` 모델 vs `C++20` 캐시 타일 무할당 핫루프 대조)](cs/systems/06-ai-systems.md#hbm-sram-wall-and-online-softmax-tiling) | `#hbm-sram-wall-and-online-softmax-tiling` | `Python 3.12`, `C++20`, `HBM`, `SRAM`, `FlashAttention`, `Online` |
| 구획 4. HBM↔SRAM 장벽과 Online Softmax 타일링(`C++20`), `PagedAttention`, Continuous Batching, Speculative Decoding | [`7.1` `KV-Cache` 단편화와 `PagedAttention` 고정 크기 블록 할당기 · Copy-on-Write Prefix 공유(`Python 3.12` + `C++20` 대조)](cs/systems/06-ai-systems.md#kv-cache-fragmentation-and-paged-attention) | `#kv-cache-fragmentation-and-paged-attention` | `KV-Cache`, `PagedAttention`, `Python 3.12`, `C++20`, `Copy-on-Write`, `Prefix` |
| 구획 4. HBM↔SRAM 장벽과 Online Softmax 타일링(`C++20`), `PagedAttention`, Continuous Batching, Speculative Decoding | [`7.6` Iteration-Level Continuous Batching(Chunked Prefill 스케줄러)과 무손실 분포 보존 Speculative Decoding(거부 샘플링 수락 확률 증명·구현)](cs/systems/06-ai-systems.md#continuous-batching-and-speculative-decoding) | `#continuous-batching-and-speculative-decoding` | `Iteration-Level`, `Continuous`, `Batching`, `Chunked`, `Prefill`, `Speculative` |
| 구획 5. 하이브리드 RAG(`BM25 + Dense + RRF`)와 간접 프롬프트 인젝션 권한 격리 | [`8.1` [Bridge 4] 하이브리드 검색 파이프라인: `BM25` 역색인 + 밀집 벡터 코사인 검색 + 스케일 불변 `RRF`(Reciprocal Rank Fusion) 구현](cs/systems/06-ai-systems.md#hybrid-rag-bm25-dense-rrf) | `#hybrid-rag-bm25-dense-rrf` | `BM25`, `RRF`, `Reciprocal`, `Rank`, `Fusion` |
| 구획 5. 하이브리드 RAG(`BM25 + Dense + RRF`)와 간접 프롬프트 인젝션 권한 격리 | [`8.8` 에이전트 ReAct 루프 예산 통제와 간접 프롬프트 인젝션(Indirect Prompt Injection) 방어: 비신뢰 컨텍스트 격리 · Capability 최소 권한 · Policy Gate](cs/systems/06-ai-systems.md#agent-loop-and-indirect-prompt-injection) | `#agent-loop-and-indirect-prompt-injection` | `ReAct`, `Indirect`, `Prompt`, `Injection`, `Capability`, `Policy` |
| 구획 6. 강화학습 보상 해킹(Reward Hacking) 방어와 다계층 결정론적 Eval 하네스 | [`9.4` 사후 정렬(PPO/DPO/GRPO)의 Goodhart 함정 — Reward Hacking(길이 폭발 · 아첨 · 검증기 우회) 메커니즘과 KL 페널티 · Verifiable Rewards 방어](cs/systems/06-ai-systems.md#rl-alignment-and-reward-hacking-defense) | `#rl-alignment-and-reward-hacking-defense` | `PPO/DPO/GRPO`, `Goodhart`, `Reward`, `Hacking`, `KL`, `Verifiable` |
| 구획 6. 강화학습 보상 해킹(Reward Hacking) 방어와 다계층 결정론적 Eval 하네스 | [`10.0` 비결정론적 모델의 프로덕션 배포 게이트: 결정론적 AST/불변식 채점기 + 위치 편향 교정(`Swap-Position`) LLM Judge + `pass@k` / `pass^k` 신뢰구간 회귀 하네스](cs/systems/06-ai-systems.md#deterministic-eval-harness-for-llms) | `#deterministic-eval-harness-for-llms` | `Swap-Position`, `pass@k`, `pass^k`, `AST/`, `LLM`, `Judge` |

## [JavaScript / TypeScript 인터뷰·실무 가이드북](languages/js-ts.md)

- **분류:** Languages · **적용 언어:** `JavaScript · TypeScript`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 메모리 기준선, 실행 컨텍스트, 클로저 수명 주기 | [`0.0` [Bridge 0] 값과 참조의 메모리 경계, 그리고 런타임 타입의 기초](languages/js-ts.md#value-vs-reference-memory-boundary) | `#value-vs-reference-memory-boundary` | — |
| 구획 1. 메모리 기준선, 실행 컨텍스트, 클로저 수명 주기 | [`0.3` 실행 컨텍스트와 렉시컬 환경: 식별자는 어떻게 탐색되는가](languages/js-ts.md#execution-context-and-lexical-env) | `#execution-context-and-lexical-env` | — |
| 구획 1. 메모리 기준선, 실행 컨텍스트, 클로저 수명 주기 | [`0.6` 바인딩 시점의 분기: `var` 호이스팅과 `let`/`const`의 TDZ](languages/js-ts.md#var-hoisting-and-let-const-tdz) | `#var-hoisting-and-let-const-tdz` | `var`, `let`, `const`, `TDZ` |
| 구획 1. 메모리 기준선, 실행 컨텍스트, 클로저 수명 주기 | [`0.9` 클로저의 힙 승격 메커니즘과 V8 공유 Context 메모리 누수](languages/js-ts.md#closure-heap-context-and-v8-leak) | `#closure-heap-context-and-v8-leak` | `V8`, `Context` |
| 구획 1. 메모리 기준선, 실행 컨텍스트, 클로저 수명 주기 | [`1.2` 반복문과 비동기 경계의 스코프 격리: 루프 클로저 캡처](languages/js-ts.md#loop-closure-per-iteration-env) | `#loop-closure-per-iteration-env` | — |
| 구획 2. 프로토타입 위임, 동적 `this` 바인딩, 객체 복제와 `WeakMap` | [`1.3` [Bridge 1] 정적 스코프 너머의 세계: 왜 프로토타입 위임과 동적 `this`가 필요한가](languages/js-ts.md#prototype-delegation-and-dynamic-this) | `#prototype-delegation-and-dynamic-this` | `this` |
| 구획 2. 프로토타입 위임, 동적 `this` 바인딩, 객체 복제와 `WeakMap` | [`1.6` 프로토타입 체인 탐색과 `Object.create(null)` 오염 방어](languages/js-ts.md#prototype-chain-and-null-prototype) | `#prototype-chain-and-null-prototype` | `Object.create(null` |
| 구획 2. 프로토타입 위임, 동적 `this` 바인딩, 객체 복제와 `WeakMap` | [`1.9` `this` 바인딩 4단계 우선순위와 화살표 함수의 렉시컬 캡처](languages/js-ts.md#this-binding-priority-and-arrow-fn) | `#this-binding-priority-and-arrow-fn` | `this` |
| 구획 2. 프로토타입 위임, 동적 `this` 바인딩, 객체 복제와 `WeakMap` | [`2.1` `new` 연산자와 `bind`의 내부 구현 및 결합 우선순위](languages/js-ts.md#new-operator-and-bind-precedence) | `#new-operator-and-bind-precedence` | `new`, `bind` |
| 구획 2. 프로토타입 위임, 동적 `this` 바인딩, 객체 복제와 `WeakMap` | [`2.4` 얕은/깊은 복사의 함정과 `WeakMap` 기반 순환 참조·GC 방어](languages/js-ts.md#deep-clone-and-weakmap-cycle-guard) | `#deep-clone-and-weakmap-cycle-guard` | `WeakMap`, `GC` |
| 구획 3. 이벤트 루프, 비동기 스케줄링, 유량 제어 | [`2.5` [Bridge 2] 단일 스레드 블로킹 한계와 `Promise` 불변 정착 모델](languages/js-ts.md#single-thread-blocking-and-promise-model) | `#single-thread-blocking-and-promise-model` | `Promise` |
| 구획 3. 이벤트 루프, 비동기 스케줄링, 유량 제어 | [`2.8` 이벤트 루프의 실행 우선순위: Call Stack, Microtask, Macrotask](languages/js-ts.md#event-loop-callstack-microtask-macrotask) | `#event-loop-callstack-microtask-macrotask` | `Call`, `Stack`, `Microtask`, `Macrotask` |
| 구획 3. 이벤트 루프, 비동기 스케줄링, 유량 제어 | [`3.1` `async`/`await`의 내부 동작과 직렬 워터폴의 함정](languages/js-ts.md#async-await-and-serial-waterfall) | `#async-await-and-serial-waterfall` | `async`, `await` |
| 구획 3. 이벤트 루프, 비동기 스케줄링, 유량 제어 | [`3.4` Promise 4대 조합기의 단락 평가와 부분 실패 제어](languages/js-ts.md#promise-combinators-short-circuit) | `#promise-combinators-short-circuit` | `Promise` |
| 구획 3. 이벤트 루프, 비동기 스케줄링, 유량 제어 | [`3.6` 연속 이벤트 유량 제어: Debounce vs Throttle과 문맥 보존 구현](languages/js-ts.md#debounce-vs-throttle-context-safe) | `#debounce-vs-throttle-context-safe` | `Debounce`, `vs` |
| 구획 4. 실전 동시성 제어, 작업 취소, 자원 수명 주기 | [`3.7` `AbortController` 일괄 취소와 DOM 이벤트 전파·위임 제어](languages/js-ts.md#abort-controller-and-dom-delegation) | `#abort-controller-and-dom-delegation` | `AbortController`, `DOM` |
| 구획 4. 실전 동시성 제어, 작업 취소, 자원 수명 주기 | [`3.9` 키별 Promise 체인 직렬화 큐(Per-Key Async Mutex)와 체인 오염 격리](languages/js-ts.md#per-key-promise-serialization-mutex) | `#per-key-promise-serialization-mutex` | `Promise`, `Per-Key`, `Async`, `Mutex` |
| 구획 4. 실전 동시성 제어, 작업 취소, 자원 수명 주기 | [`4.1` 명시적 자원 관리(`using` / `await using`)와 `SuppressedError` 보존](languages/js-ts.md#explicit-resource-management-using) | `#explicit-resource-management-using` | `using`, `await using`, `SuppressedError` |
| 구획 4. 실전 동시성 제어, 작업 취소, 자원 수명 주기 | [`4.3` [심화] 동기·콜백 이중 모드 API의 통합 Error-First 경계 설계](languages/js-ts.md#dual-sync-callback-error-first-api) | `#dual-sync-callback-error-first-api` | `Error-First` |
| 구획 4. 실전 동시성 제어, 작업 취소, 자원 수명 주기 | [`4.5` 비동기 타이머 검증: Fake Timer의 마이크로태스크 교착과 비동기 플러시](languages/js-ts.md#fake-timers-microtask-deadlock) | `#fake-timers-microtask-deadlock` | `Fake` |
| 구획 5. 모듈 그래프, 지연 평가 스트리밍, 메타프로그래밍 | [`4.6` 모듈 그래프의 두 세계: CommonJS 값 복사와 ES Modules Live Binding](languages/js-ts.md#commonjs-copy-vs-esm-live-binding) | `#commonjs-copy-vs-esm-live-binding` | `CommonJS`, `ES`, `Modules`, `Live`, `Binding` |
| 구획 5. 모듈 그래프, 지연 평가 스트리밍, 메타프로그래밍 | [`4.8` 지연 평가와 상수 메모리 스트리밍: Iterator, Generator, `for await...of`](languages/js-ts.md#iterators-generators-and-async-streams) | `#iterators-generators-and-async-streams` | `for await...of`, `Iterator`, `Generator` |
| 구획 5. 모듈 그래프, 지연 평가 스트리밍, 메타프로그래밍 | [`5.0` [심화] 반응형 시스템과 메타프로그래밍: `Proxy`와 `Reflect`의 `receiver` 바인딩](languages/js-ts.md#proxy-reflect-receiver-binding) | `#proxy-reflect-receiver-binding` | `Proxy`, `Reflect`, `receiver` |
| 구획 6. 타입 소거 경계, 구조적 계약, 제어 흐름 좁히기 | [`5.1` [Bridge 3] 타입 소거(Type Erasure) 경계와 집합론적 멘탈 모델](languages/js-ts.md#type-erasure-and-set-theory-model) | `#type-erasure-and-set-theory-model` | `Type`, `Erasure` |
| 구획 6. 타입 소거 경계, 구조적 계약, 제어 흐름 좁히기 | [`5.4` 구조적 타이핑(Structural Typing)과 신선한 리터럴의 잉여 속성 검사](languages/js-ts.md#structural-typing-and-excess-property-check) | `#structural-typing-and-excess-property-check` | `Structural`, `Typing` |
| 구획 6. 타입 소거 경계, 구조적 계약, 제어 흐름 좁히기 | [`5.7` 객체 계약의 두 도구: `interface` 선언 병합·캐싱과 `type` 별칭의 선택 기준](languages/js-ts.md#interface-merging-vs-type-alias) | `#interface-merging-vs-type-alias` | `interface`, `type` |
| 구획 6. 타입 소거 경계, 구조적 계약, 제어 흐름 좁히기 | [`6.0` 시스템 경계 방어: `unknown` vs `any`와 내장 타입 가드의 한계](languages/js-ts.md#unknown-vs-any-and-type-guard-limits) | `#unknown-vs-any-and-type-guard-limits` | `unknown`, `any`, `vs` |
| 구획 6. 타입 소거 경계, 구조적 계약, 제어 흐름 좁히기 | [`6.3` 판별된 유니온(Discriminated Union)과 `never` 완전성 검사](languages/js-ts.md#discriminated-union-and-never-exhaustiveness) | `#discriminated-union-and-never-exhaustiveness` | `never`, `Discriminated`, `Union` |
| 구획 6. 타입 소거 경계, 구조적 계약, 제어 흐름 좁히기 | [`6.5` 런타임 검증과 정적 흐름의 계약: `is` 타입 서술어와 `asserts` 함수](languages/js-ts.md#type-predicates-is-and-asserts) | `#type-predicates-is-and-asserts` | `is`, `asserts` |
| 구획 7. 불변성 제어, 변성(Variance), 제네릭 제약과 추론 통제 | [`6.6` [Mini Bridge] 서브타이핑 방향성과 컨테이너의 변성(Variance)](languages/js-ts.md#subtyping-and-container-variance) | `#subtyping-and-container-variance` | `Variance` |
| 구획 7. 불변성 제어, 변성(Variance), 제네릭 제약과 추론 통제 | [`6.8` `Readonly<T>`와 `as const`의 불변성 범위, 그리고 가변 배열 공변성의 함정](languages/js-ts.md#readonly-as-const-and-array-covariance) | `#readonly-as-const-and-array-covariance` | `Readonly<T>`, `as const` |
| 구획 7. 불변성 제어, 변성(Variance), 제네릭 제약과 추론 통제 | [`7.1` 스키마 검증과 추론 보존의 균형: `: T` vs `as T` vs `satisfies T`](languages/js-ts.md#annotation-vs-as-vs-satisfies) | `#annotation-vs-as-vs-satisfies` | ` T`, `as T`, `satisfies T`, `vs` |
| 구획 7. 불변성 제어, 변성(Variance), 제네릭 제약과 추론 통제 | [`7.3` 함수의 변성(`strictFunctionTypes`)과 메서드 단축 구문의 이변성 함정](languages/js-ts.md#function-variance-and-method-bivariance) | `#function-variance-and-method-bivariance` | `strictFunctionTypes` |
| 구획 7. 불변성 제어, 변성(Variance), 제네릭 제약과 추론 통제 | [`7.6` 제네릭 제약(`extends keyof`)을 활용한 `Pick`과 `StrictOmit` 설계](languages/js-ts.md#generic-constraints-pick-and-strict-omit) | `#generic-constraints-pick-and-strict-omit` | `extends keyof`, `Pick`, `StrictOmit` |
| 구획 7. 불변성 제어, 변성(Variance), 제네릭 제약과 추론 통제 | [`7.8` 다중 인자 제네릭 추론 오염 차단과 `NoInfer<T>`](languages/js-ts.md#multi-param-inference-and-noinfer) | `#multi-param-inference-and-noinfer` | `NoInfer<T>` |
| 구획 8. 타입 레벨 변환과 재귀 메타프로그래밍 | [`7.9` 매핑된 타입의 수식어 제어(`+/-`)와 `as` 키 리매핑](languages/js-ts.md#mapped-types-modifiers-and-key-remapping) | `#mapped-types-modifiers-and-key-remapping` | `+/-`, `as` |
| 구획 8. 타입 레벨 변환과 재귀 메타프로그래밍 | [`8.2` 분배적 조건부 타입(Distributive Conditional Types)과 `[T] extends [never]` 차단](languages/js-ts.md#distributive-conditional-types-and-never) | `#distributive-conditional-types-and-never` | `T] extends [never`, `Distributive`, `Conditional`, `Types` |
| 구획 8. 타입 레벨 변환과 재귀 메타프로그래밍 | [`8.5` `infer` 패턴 매칭을 이용한 타입 추출과 재귀적 `Awaited`](languages/js-ts.md#infer-pattern-matching-and-awaited) | `#infer-pattern-matching-and-awaited` | `infer`, `Awaited` |
| 구획 8. 타입 레벨 변환과 재귀 메타프로그래밍 | [`8.8` 재귀적 `DeepReadonly<T>` 구현과 함수·내장 객체 기저 조건 분기](languages/js-ts.md#recursive-deep-readonly-base-cases) | `#recursive-deep-readonly-base-cases` | `DeepReadonly<T>` |
| 구획 8. 타입 레벨 변환과 재귀 메타프로그래밍 | [`9.0` 템플릿 리터럴 타입과 `infer` 재귀 파싱, 그리고 조합 폭발 한계](languages/js-ts.md#template-literal-types-and-recursion) | `#template-literal-types-and-recursion` | `infer` |
| 구획 9. 도메인 명목 격리, 라이브러리 시그니처 심화, 정적 회귀 검증 | [`9.1` 구조적 타이핑 너머의 명목적 격리: `unique symbol` 기반 Branded Types](languages/js-ts.md#nominal-branding-with-unique-symbol) | `#nominal-branding-with-unique-symbol` | `unique symbol`, `Branded`, `Types` |
| 구획 9. 도메인 명목 격리, 라이브러리 시그니처 심화, 정적 회귀 검증 | [`9.3` [심화] 선택적 옵션 플래그 API 설계: 함수 오버로드 vs 조건부 반환 타입](languages/js-ts.md#overloads-vs-conditional-return-types) | `#overloads-vs-conditional-return-types` | `API`, `vs` |
| 구획 9. 도메인 명목 격리, 라이브러리 시그니처 심화, 정적 회귀 검증 | [`9.5` [심화] 내장 `NoInfer`의 비분배 특성과 신선한 리터럴 잉여 속성 충돌 해법](languages/js-ts.md#noinfer-non-distributive-excess-property) | `#noinfer-non-distributive-excess-property` | `NoInfer` |
| 구획 9. 도메인 명목 격리, 라이브러리 시그니처 심화, 정적 회귀 검증 | [`9.8` [심화] 이중 반공변 제네릭을 활용한 어휘적 스코프 강제: SQL `JOIN` vs `LATERAL JOIN`](languages/js-ts.md#double-contravariant-sql-scope-safety) | `#double-contravariant-sql-scope-safety` | `JOIN`, `LATERAL JOIN`, `SQL`, `vs` |
| 구획 9. 도메인 명목 격리, 라이브러리 시그니처 심화, 정적 회귀 검증 | [`10.0` 정적 아키텍처의 마침표: `@ts-expect-error`와 `expectTypeOf` 타입 회귀 검증](languages/js-ts.md#ts-expect-error-and-type-regression-tests) | `#ts-expect-error-and-type-regression-tests` | `@ts-expect-error`, `expectTypeOf` |

## [C (C17 · POSIX) 인터뷰·실무 가이드북](languages/c.md)

- **분류:** Languages · **적용 언어:** `C17 · POSIX`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. C 추상 기계, 정수 표현, 승격과 산술 오버플로 방어 | [`0.0` [Bridge 0] C 추상 기계(Abstract Machine)와 객체(`Object`)·유효 바이트(`unsigned char`)의 경계](languages/c.md#c-abstract-machine-and-object-bytes) | `#c-abstract-machine-and-object-bytes` | `Object`, `unsigned char`, `Abstract`, `Machine` |
| 구획 1. C 추상 기계, 정수 표현, 승격과 산술 오버플로 방어 | [`0.3` 고정 폭 정수(`stdint.h`, `size_t`, `ptrdiff_t`)와 2의 보수·엔디안 직렬화 규율](languages/c.md#stdint-twos-complement-and-endianness) | `#stdint-twos-complement-and-endianness` | `stdint.h`, `size_t`, `ptrdiff_t` |
| 구획 1. C 추상 기계, 정수 표현, 승격과 산술 오버플로 방어 | [`0.7` 정수 승격(Integer Promotion)과 통상 산술 변환: `signed`와 `unsigned`가 섞일 때 벌어지는 일](languages/c.md#integer-promotion-and-signed-unsigned-trap) | `#integer-promotion-and-signed-unsigned-trap` | `signed`, `unsigned`, `Integer`, `Promotion` |
| 구획 1. C 추상 기계, 정수 표현, 승격과 산술 오버플로 방어 | [`1.0` 부호 있는 오버플로(UB) vs 부호 없는 래핑, 그리고 `SIZE_MAX` 선행 산술 가드](languages/c.md#signed-overflow-ub-and-size-max-guards) | `#signed-overflow-ub-and-size-max-guards` | `SIZE_MAX`, `UB`, `vs` |
| 구획 1. C 추상 기계, 정수 표현, 승격과 산술 오버플로 방어 | [`1.4` 비트 시프트 UB 경계와 `IEEE 754` 부동소수점(`NaN` 전파·누적 오차·고정 스텝 결정론) 주의점](languages/c.md#bit-shift-ub-and-ieee754-determinism) | `#bit-shift-ub-and-ieee754-determinism` | `IEEE 754`, `NaN`, `UB` |
| 구획 2. 포인터 산술, 배열 붕괴, 구조체 정렬과 복합 리터럴 | [`1.8` [Bridge 1] 주소와 타입 스케일링의 결합: 포인터 산술 규칙과 `one-past-the-end` 뺄셈 경계 검증](languages/c.md#pointer-arithmetic-and-one-past-end) | `#pointer-arithmetic-and-one-past-end` | `one-past-the-end` |
| 구획 2. 포인터 산술, 배열 붕괴, 구조체 정렬과 복합 리터럴 | [`2.1` 배열의 포인터 붕괴(Decay), 다차원 연속 배열(`T (*p)[N]`) vs 포인터 배열(`T *p[N]`), `sizeof` 소실 함정](languages/c.md#array-decay-and-multidim-sizeof) | `#array-decay-and-multidim-sizeof` | `T (*p)[N`, `T *p[N`, `sizeof`, `Decay`, `vs` |
| 구획 2. 포인터 산술, 배열 붕괴, 구조체 정렬과 복합 리터럴 | [`2.5` `NUL` 종료 불변식과 버퍼 연산 계약: `memcpy` vs 중첩 안전 `memmove`, `snprintf` 절단 감지, 임베디드 `NUL` 안전 파싱](languages/c.md#nul-invariant-memcpy-memmove-snprintf) | `#nul-invariant-memcpy-memmove-snprintf` | `NUL`, `memcpy`, `memmove`, `snprintf`, `vs` |
| 구획 2. 포인터 산술, 배열 붕괴, 구조체 정렬과 복합 리터럴 | [`2.9` 구조체 메모리 정렬(`_Alignof`/`_Alignas`), 패딩 바이트 오염(`memcmp` 실패·Info Leak), 유연 배열 멤버(`FAM`)와 `packed` 비정렬 역참조 UB](languages/c.md#struct-alignment-padding-fam-packed) | `#struct-alignment-padding-fam-packed` | `_Alignof`, `_Alignas`, `memcmp`, `FAM`, `packed`, `Info` |
| 구획 2. 포인터 산술, 배열 붕괴, 구조체 정렬과 복합 리터럴 | [`3.2` 함수 포인터 상태 디스패치 테이블, 지정 초기화자(Designated Initializers), 복합 리터럴의 블록 수명](languages/c.md#fn-pointer-dispatch-and-compound-literals) | `#fn-pointer-dispatch-and-compound-literals` | `Designated`, `Initializers` |
| 구획 3. Strict Aliasing, Undefined Behavior(UB), 컴파일러 최적화의 역습 | [`3.6` [Bridge 2] 왜 컴파일러는 UB가 절대 없다고 가정하는가: As-If 규칙과 분기·널 검사 삭제 메커니즘](languages/c.md#ub-as-if-rule-and-dead-branch-elimination) | `#ub-as-if-rule-and-dead-branch-elimination` | `As-If` |
| 구획 3. Strict Aliasing, Undefined Behavior(UB), 컴파일러 최적화의 역습 | [`4.0` 유효 타입(Effective Type)과 Strict Aliasing(`-fstrict-aliasing`): 포인터 캐스팅 타입 퍼닝 UB와 `memcpy` 합법 경로](languages/c.md#effective-type-strict-aliasing-and-memcpy) | `#effective-type-strict-aliasing-and-memcpy` | `-fstrict-aliasing`, `memcpy`, `Effective`, `Type`, `Strict`, `Aliasing` |
| 구획 3. Strict Aliasing, Undefined Behavior(UB), 컴파일러 최적화의 역습 | [`4.3` 평가 순서 미지정(Unspecified)과 비순서 수정(Unsequenced) UB, 미초기화 읽기 오염 전파](languages/c.md#unspecified-evaluation-order-and-uninit) | `#unspecified-evaluation-order-and-uninit` | `Unspecified`, `Unsequenced`, `UB` |
| 구획 3. Strict Aliasing, Undefined Behavior(UB), 컴파일러 최적화의 역습 | [`4.7` `restrict` 비별칭 계약과 자기 별칭(Self-Aliasing) 슬롯 교체의 Use-After-Free 방어](languages/c.md#restrict-contract-and-self-aliasing-uaf) | `#restrict-contract-and-self-aliasing-uaf` | `restrict`, `Self-Aliasing`, `Use-After-Free` |
| 구획 3. Strict Aliasing, Undefined Behavior(UB), 컴파일러 최적화의 역습 | [`5.0` [심화] 시큐어 코딩과 최적화 억제: 데드스토어 제거를 우회하는 비밀키 소거(`secure_explicit_zero`), 상수 시간 비교(`ct_memequal`), `volatile`의 정확한 용도](languages/c.md#secure-zeroing-dse-and-constant-time) | `#secure-zeroing-dse-and-constant-time` | `secure_explicit_zero`, `ct_memequal`, `volatile` |
| 구획 4. 저장 수명 주기, 동적 할당자(`malloc`/Arena), UAF·Double-Free 방어 | [`5.4` [Bridge 3] 4가지 저장 기간(`automatic` · `static` · `_Thread_local` · `allocated`)과 스코프 탈출 Dangling Pointer](languages/c.md#storage-duration-and-dangling-pointer) | `#storage-duration-and-dangling-pointer` | `automatic`, `static`, `_Thread_local`, `allocated`, `Dangling`, `Pointer` |
| 구획 4. 저장 수명 주기, 동적 할당자(`malloc`/Arena), UAF·Double-Free 방어 | [`5.7` 표준 힙 API 방어 규율: `malloc(0)` 함정, `calloc` 오버플로 검증, `realloc` 임시 포인터 실패 원자성](languages/c.md#malloc-zero-calloc-overflow-realloc-atomicity) | `#malloc-zero-calloc-overflow-realloc-atomicity` | `malloc(0`, `calloc`, `realloc`, `API` |
| 구획 4. 저장 수명 주기, 동적 할당자(`malloc`/Arena), UAF·Double-Free 방어 | [`6.1` 유저 공간 할당자(`ptmalloc2`/`jemalloc` 계열) 청크 헤더·Free List(`bins`) 구조와 힙 단편화](languages/c.md#heap-allocator-chunks-bins-fragmentation) | `#heap-allocator-chunks-bins-fragmentation` | `ptmalloc2`, `jemalloc`, `bins`, `Free`, `List` |
| 구획 4. 저장 수명 주기, 동적 할당자(`malloc`/Arena), UAF·Double-Free 방어 | [`6.5` 시간적 메모리 오염 해부: Use-After-Free·Double-Free 청크 오염, ASan/UBSan Shadow Memory 원리, N번째 할당 실패 주입 테스트](languages/c.md#uaf-double-free-asan-shadow-memory) | `#uaf-double-free-asan-shadow-memory` | `Use-After-Free`, `Double-Free`, `ASan/UBSan`, `Shadow`, `Memory` |
| 구획 4. 저장 수명 주기, 동적 할당자(`malloc`/Arena), UAF·Double-Free 방어 | [`6.8` 수명 묶음(Lifetime Grouping) 아키텍처: Arena(Bump) 할당자와 고정 슬롯 Pool 할당자 직접 구현](languages/c.md#arena-bump-and-fixed-pool-allocators) | `#arena-bump-and-fixed-pool-allocators` | `Lifetime`, `Grouping`, `Arena`, `Bump`, `Pool` |
| 구획 5. 번역 단위, 전처리기 규율, 심볼·링킹과 ELF/ABI 경계 | [`7.2` [Bridge 4] 전처리 → 컴파일 → 어셈블 → 링킹 4단계 파이프라인과 번역 단위(Translation Unit) 격리](languages/c.md#c-compilation-pipeline-and-translation-units) | `#c-compilation-pipeline-and-translation-units` | `Translation`, `Unit` |
| 구획 5. 번역 단위, 전처리기 규율, 심볼·링킹과 ELF/ABI 경계 | [`7.5` 전처리기 방어 규율: 다중 평가 매크로 함정, `do { ... } while (0)`, `_Generic` 타입 분기와 `_Static_assert`](languages/c.md#preprocessor-hygiene-generic-static-assert) | `#preprocessor-hygiene-generic-static-assert` | `do { ... } while (0`, `_Generic`, `_Static_assert` |
| 구획 5. 번역 단위, 전처리기 규율, 심볼·링킹과 ELF/ABI 경계 | [`7.9` 심볼 연결성(`external` vs `internal` `static`)과 불완전 타입(Opaque Pointer) 캡슐화·헤더 결합도 절단](languages/c.md#symbol-linkage-and-opaque-pointer-abi) | `#symbol-linkage-and-opaque-pointer-abi` | `external`, `internal`, `static`, `vs`, `Opaque`, `Pointer` |
| 구획 5. 번역 단위, 전처리기 규율, 심볼·링킹과 ELF/ABI 경계 | [`8.2` 정적 아카이브(`.a`) 해석 순서와 동적 라이브러리(`.so`/`.dylib`)의 PIC·GOT/PLT 지연 바인딩·심볼 가시성(`-fvisibility=hidden`)](languages/c.md#static-archive-order-pic-got-plt-relro) | `#static-archive-order-pic-got-plt-relro` | `a`, `so`, `dylib`, `-fvisibility=hidden`, `PIC`, `GOT/PLT` |
| 구획 5. 번역 단위, 전처리기 규율, 심볼·링킹과 ELF/ABI 경계 | [`8.5` [심화] System V AMD64 / AAPCS64 호출 규약(레지스터 인자·스택 `16B` 정렬·Caller/Callee-saved)과 ABI 호환성 파괴 시나리오](languages/c.md#sysv-amd64-aapcs64-calling-conventions) | `#sysv-amd64-aapcs64-calling-conventions` | `16B`, `System`, `AMD64`, `AAPCS64`, `Caller/Callee-saved`, `ABI` |
| 구획 6. POSIX FD 수명, 시그널 안전성, `errno`·프로토콜 파싱과 `goto cleanup` 규율 | [`8.8` [Bridge 5] 프로세스 FD 테이블과 다단 `pipe`·`fork`·`dup2`·`O_CLOEXEC`: 미사용 쓰기 FD 잔존 Hang 차단과 자식 `_exit(127)` 규율](languages/c.md#posix-fd-table-pipe-fork-cloexec) | `#posix-fd-table-pipe-fork-cloexec` | `pipe`, `fork`, `dup2`, `O_CLOEXEC`, `_exit(127`, `FD` |
| 구획 6. POSIX FD 수명, 시그널 안전성, `errno`·프로토콜 파싱과 `goto cleanup` 규율 | [`9.2` `errno` 스레드 로컬 보존, `EINTR`·부분 입출력 재시도 루프(`read_exact`/`write_exact`), Async-Signal-Safe 핸들러와 Self-Pipe 패턴](languages/c.md#errno-eintr-retry-and-self-pipe-signals) | `#errno-eintr-retry-and-self-pipe-signals` | `errno`, `EINTR`, `read_exact`, `write_exact`, `Async-Signal-Safe`, `Self-Pipe` |
| 구획 6. POSIX FD 수명, 시그널 안전성, `errno`·프로토콜 파싱과 `goto cleanup` 규율 | [`9.6` 상태 기반 바이너리 길이 접두·CRLF 프레임 디코더(상한 선검증·피어 UID 검증)와 비밀 메모리 `mlock` 격리](languages/c.md#stateful-binary-crlf-parser-and-mlock) | `#stateful-binary-crlf-parser-and-mlock` | `mlock`, `CRLF`, `UID` |
| 구획 6. POSIX FD 수명, 시그널 안전성, `errno`·프로토콜 파싱과 `goto cleanup` 규율 | [`10.0` 예외 없는 언어의 자원 회수 아키텍처: 단일 출구 `goto cleanup` 역순 해제 계단, 출력 포인터 대체 슬롯 계약, 실패 원자적 상태 전이](languages/c.md#goto-cleanup-ladder-and-failure-atomicity) | `#goto-cleanup-ladder-and-failure-atomicity` | `goto cleanup` |

## [Modern C++ (C++17/20) 인터뷰·실무 가이드북](languages/cpp.md)

- **분류:** Languages · **적용 언어:** `C++17 · C++20`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 참조, `const`/`constexpr` 컴파일 타임 모델, Value Category | [`0.0` [Bridge 0] C 포인터 너머의 타입 안전 별칭: 참조(Reference)의 불변식, 오버로딩 이름 맹글링과 `extern "C"` ABI 경계](languages/cpp.md#cpp-references-mangling-and-extern-c) | `#cpp-references-mangling-and-extern-c` | `extern "C"`, `Reference`, `ABI` |
| 구획 1. 참조, `const`/`constexpr` 컴파일 타임 모델, Value Category | [`0.3` 초기화 문법의 진화와 함정: Most Vexing Parse, `{}` 중괄호 축소 변환 차단과 `std::initializer_list` 오버로드 납치, `auto`/`decltype` 추론 규칙](languages/cpp.md#brace-initialization-initializer-list-auto) | `#brace-initialization-initializer-list-auto` | `{}`, `std::initializer_list`, `auto`, `decltype`, `Most`, `Vexing` |
| 구획 1. 참조, `const`/`constexpr` 컴파일 타임 모델, Value Category | [`0.7` 비트 수준 vs 논리적(`mutable`) `const` 계약, 그리고 `constexpr` · `consteval` · `constinit`(정적 초기화 순서 참사 차단)](languages/cpp.md#mutable-const-constexpr-consteval-constinit) | `#mutable-const-constexpr-consteval-constinit` | `mutable`, `const`, `constexpr`, `consteval`, `constinit`, `vs` |
| 구획 1. 참조, `const`/`constexpr` 컴파일 타임 모델, Value Category | [`1.0` C++17 Value Category 정밀 해부: `lvalue` · `prvalue` · `xvalue` 2축 분류와 보장된 복사 생략(Guaranteed Copy Elision / NRVO)](languages/cpp.md#value-categories-and-guaranteed-copy-elision) | `#value-categories-and-guaranteed-copy-elision` | `lvalue`, `prvalue`, `xvalue`, `C++17`, `Value`, `Category` |
| 구획 1. 참조, `const`/`constexpr` 컴파일 타임 모델, Value Category | [`1.3` 임시 객체 물질화(Temporary Materialization)와 수명 연장의 함정: 체이닝 메서드·범위 기반 `for`·람다 `[&]` 캡처 Dangling](languages/cpp.md#temporary-materialization-and-lifetime-dangling) | `#temporary-materialization-and-lifetime-dangling` | `for`, `&`, `Temporary`, `Materialization`, `Dangling` |
| 구획 2. RAII 결정론적 소멸, 복사·이동 시맨틱(Rule of 0/5), 예외 안전성 3단계 보장 | [`1.6` [Bridge 1] `goto cleanup`에서 결정론적 소멸로: 스택 되감기(Stack Unwinding)와 RAII 불변식](languages/cpp.md#stack-unwinding-and-raii-invariants) | `#stack-unwinding-and-raii-invariants` | `goto cleanup`, `Stack`, `Unwinding`, `RAII` |
| 구획 2. RAII 결정론적 소멸, 복사·이동 시맨틱(Rule of 0/5), 예외 안전성 3단계 보장 | [`1.9` 특수 멤버 함수 자동 생성 표와 Rule of 0 / Rule of 5: 사용자 정의 소멸자가 암시적 이동을 비활성화하는 이유](languages/cpp.md#special-member-functions-rule-of-0-5) | `#special-member-functions-rule-of-0-5` | `Rule`, `of` |
| 구획 2. RAII 결정론적 소멸, 복사·이동 시맨틱(Rule of 0/5), 예외 안전성 3단계 보장 | [`2.2` 우측값 참조(`T&&`)와 `std::move`의 실체: 캐스트로서의 `std::move`, Moved-from 객체의 유효-미지정 불변식, `std::scoped_lock` 이동 대입 규율](languages/cpp.md#rvalue-ref-std-move-and-moved-from-state) | `#rvalue-ref-std-move-and-moved-from-state` | `T&&`, `std::move`, `std::scoped_lock`, `Moved-from` |
| 구획 2. RAII 결정론적 소멸, 복사·이동 시맨틱(Rule of 0/5), 예외 안전성 3단계 보장 | [`2.6` 예외 안전성 3단계 보장(Basic · Strong · Nothrow)과 Copy-and-Swap, 그리고 이동 생성자 `noexcept` 누락 시 `std::vector` 복사 퇴보 메커니즘](languages/cpp.md#exception-safety-guarantees-and-noexcept-move) | `#exception-safety-guarantees-and-noexcept-move` | `noexcept`, `std::vector`, `Basic`, `Strong`, `Nothrow`, `Copy-and-Swap` |
| 구획 2. RAII 결정론적 소멸, 복사·이동 시맨틱(Rule of 0/5), 예외 안전성 3단계 보장 | [`2.9` [심화] 테이블 기반 제로 비용 예외(Itanium ABI)의 실패 경로 비용, 생성자 부분 실패 시 서브오브젝트 자동 해체, `std::optional` / 값 기반 에러 경계](languages/cpp.md#itanium-zero-cost-exceptions-and-expected-values) | `#itanium-zero-cost-exceptions-and-expected-values` | `std::optional`, `Itanium`, `ABI` |
| 구획 3. 스마트 포인터 내부 구조, 제어 블록(Control Block), 재진입 UAF 방어 | [`3.2` [Bridge 2] 배타적 소유권과 제로 오버헤드: `std::unique_ptr<T, Deleter>`의 EBO 레이아웃과 C 핸들(`FILE*`, POSIX FD) RAII 래핑](languages/cpp.md#unique-ptr-ebo-and-c-handle-raii) | `#unique-ptr-ebo-and-c-handle-raii` | `std::unique_ptr<T, Deleter>`, `FILE*`, `EBO`, `POSIX`, `FD`, `RAII` |
| 구획 3. 스마트 포인터 내부 구조, 제어 블록(Control Block), 재진입 UAF 방어 | [`3.6` 공유 소유권 `std::shared_ptr`의 두 포인터와 Control Block 해부: 원자적 참조 카운팅 비용, `make_shared` 단일 할당의 이점과 `weak_ptr` 메모리 잔류 함정](languages/cpp.md#shared-ptr-control-block-make-shared-weak) | `#shared-ptr-control-block-make-shared-weak` | `std::shared_ptr`, `make_shared`, `weak_ptr`, `Control`, `Block` |
| 구획 3. 스마트 포인터 내부 구조, 제어 블록(Control Block), 재진입 UAF 방어 | [`4.0` 순환 참조 누수 타파와 `std::weak_ptr::lock()` 승격 원자성: `expired()` TOCTOU 금지와 `enable_shared_from_this` 이중 제어 블록 크래시 차단](languages/cpp.md#weak-ptr-lock-and-enable-shared-from-this) | `#weak-ptr-lock-and-enable-shared-from-this` | `std::weak_ptr::lock`, `expired`, `enable_shared_from_this`, `TOCTOU` |
| 구획 3. 스마트 포인터 내부 구조, 제어 블록(Control Block), 재진입 UAF 방어 | [`4.4` 실전 수명 재진입(Re-entrancy) 장애 해부: 이벤트 루프·세션 레지스트리 콜백 중 자기 삭제로 터지는 `Session*` Use-After-Free와 스냅샷/`shared_ptr` 방어](languages/cpp.md#reentrancy-callback-uaf-and-snapshot-defense) | `#reentrancy-callback-uaf-and-snapshot-defense` | `Session*`, `shared_ptr`, `Re-entrancy`, `Use-After-` |
| 구획 4. 객체 메모리 레이아웃, 동적 다형성(`vtable`/`vptr`), 비가상 인터페이스와 정적 다형성 | [`4.7` [Bridge 3] C 구조체 호환성 경계: Trivial · Standard-Layout 조건, `[[no_unique_address]]`, 파생 클래스 서브오브젝트 배치](languages/cpp.md#trivial-standard-layout-no-unique-address) | `#trivial-standard-layout-no-unique-address` | `no_unique_address`, `Trivial`, `Standard-Layout` |
| 구획 4. 객체 메모리 레이아웃, 동적 다형성(`vtable`/`vptr`), 비가상 인터페이스와 정적 다형성 | [`5.1` 동적 다형성의 물리적 비용: `vptr`·`vtable` 간접 점프, 생성자·소멸자 내 `virtual` 호출 정적 바인딩 이유, 가상 소멸자 필수 규칙](languages/cpp.md#vptr-vtable-dispatch-and-virtual-destructor) | `#vptr-vtable-dispatch-and-virtual-destructor` | `vptr`, `vtable`, `virtual` |
| 구획 4. 객체 메모리 레이아웃, 동적 다형성(`vtable`/`vptr`), 비가상 인터페이스와 정적 다형성 | [`5.5` 객체 슬라이싱(Object Slicing), 다중 상속 `this` 포인터 오프셋 조정(Thunk), 비가상 인터페이스(NVI) 패턴을 통한 불변식 강제](languages/cpp.md#object-slicing-multiple-inheritance-and-nvi) | `#object-slicing-multiple-inheritance-and-nvi` | `this`, `Object`, `Slicing`, `Thunk`, `NVI` |
| 구획 4. 객체 메모리 레이아웃, 동적 다형성(`vtable`/`vptr`), 비가상 인터페이스와 정적 다형성 | [`5.9` [심화] `vtable` 없는 다형성 아키텍처: `std::variant` + `std::visit`, CRTP 정적 다형성, Type Erasure(`std::function` SBO 경계와 힙 할당 차단)](languages/cpp.md#variant-visit-crtp-and-type-erasure-sbo) | `#variant-visit-crtp-and-type-erasure-sbo` | `vtable`, `std::variant`, `std::visit`, `std::function`, `CRTP`, `Type` |
| 구획 5. 템플릿 타입 추론, 완벽 전달(`std::forward`), SFINAE에서 C++20 `Concepts`까지 | [`6.2` [Bridge 4] 템플릿 인스턴스화와 2단계 이름 탐색(Two-Phase Lookup): 코드 비대화(Code Bloat) 억제와 헤더 `inline` ODR 규율](languages/cpp.md#template-two-phase-lookup-and-odr) | `#template-two-phase-lookup-and-odr` | `inline`, `Two-Phase`, `Lookup`, `Code`, `Bloat`, `ODR` |
| 구획 5. 템플릿 타입 추론, 완벽 전달(`std::forward`), SFINAE에서 C++20 `Concepts`까지 | [`6.5` 템플릿 타입 추론과 참조 붕괴(Reference Collapsing): 전달 참조(Forwarding Reference `T&&`) vs 우측값 참조 판별법](languages/cpp.md#forwarding-reference-and-reference-collapsing) | `#forwarding-reference-and-reference-collapsing` | `T&&`, `Reference`, `Collapsing`, `Forwarding`, `vs` |
| 구획 5. 템플릿 타입 추론, 완벽 전달(`std::forward`), SFINAE에서 C++20 `Concepts`까지 | [`6.9` 완벽 전달(`std::forward<T>`)의 원리와 함정: 루프 내 다중 `forward` 금지, 완벽 전달 생성자의 복사 생성자 가로채기 방어](languages/cpp.md#std-forward-and-perfect-forwarding-traps) | `#std-forward-and-perfect-forwarding-traps` | `std::forward<T>`, `forward` |
| 구획 5. 템플릿 타입 추론, 완벽 전달(`std::forward`), SFINAE에서 C++20 `Concepts`까지 | [`7.2` 가변 인자 템플릿(Parameter Pack), C++17 Fold Expressions, `if constexpr` 컴파일 타임 분기 폐기](languages/cpp.md#variadic-templates-fold-and-if-constexpr) | `#variadic-templates-fold-and-if-constexpr` | `if constexpr`, `Parameter`, `Pack`, `C++17`, `Fold`, `Expressions` |
| 구획 5. 템플릿 타입 추론, 완벽 전달(`std::forward`), SFINAE에서 C++20 `Concepts`까지 | [`7.5` 제약 조건의 진화: SFINAE(`enable_if` · `void_t`)의 한계와 C++20 `Concepts` · `requires` 절의 부분 순서화(Subsumption)](languages/cpp.md#sfinae-to-cpp20-concepts-subsumption) | `#sfinae-to-cpp20-concepts-subsumption` | `enable_if`, `void_t`, `Concepts`, `requires`, `SFINAE`, `C++20` |
| 구획 6. STL 컨테이너 내부 구조, 반복자·참조 무효화 불변식, `string_view`/`span` 수명 함정 | [`7.8` [Bridge 5] STL 컨테이너 물리 구조 해부: `std::vector` 기하급수 확장·`std::string` SSO vs `std::deque` 청크 맵 vs 노드 컨테이너(`map`/`unordered_map`)](languages/cpp.md#stl-containers-vector-sso-deque-node-maps) | `#stl-containers-vector-sso-deque-node-maps` | `std::vector`, `std::string`, `std::deque`, `map`, `unordered_map`, `STL` |
| 구획 6. STL 컨테이너 내부 구조, 반복자·참조 무효화 불변식, `string_view`/`span` 수명 함정 | [`8.2` 프로덕션 크래시 1순위 — 반복자·포인터·참조 무효화 불변식 표: `vector` 재할당 참조 UAF, `unordered_map` 리해싱 시 반복자 무효화 vs 노드/포인터 안정성, 순회 중 안전 삭제(`erase_if`)](languages/cpp.md#iterator-and-reference-invalidation-invariants) | `#iterator-and-reference-invalidation-invariants` | `vector`, `unordered_map`, `erase_if`, `UAF`, `vs` |
| 구획 6. STL 컨테이너 내부 구조, 반복자·참조 무효화 불변식, `string_view`/`span` 수명 함정 | [`8.5` 인플레이스 생성과 무재할당 최적화: `push_back` vs `emplace_back`, `try_emplace` 중복 할당 차단, 스택 센티넬 무재할당 LRU 리스트 설계](languages/cpp.md#emplace-try-emplace-and-intrusive-lru) | `#emplace-try-emplace-and-intrusive-lru` | `push_back`, `emplace_back`, `try_emplace`, `vs`, `LRU` |
| 구획 6. STL 컨테이너 내부 구조, 반복자·참조 무효화 불변식, `string_view`/`span` 수명 함정 | [`8.9` 비소유 뷰(Non-owning View)의 양날의 검: `std::string_view`(임시 문자열 바인딩 Dangling · `NUL` 비종료 C API 전달 버그)와 `std::span<T>` 연속 메모리 슬라이싱](languages/cpp.md#string-view-nul-pitfalls-and-cpp20-span) | `#string-view-nul-pitfalls-and-cpp20-span` | `std::string_view`, `NUL`, `std::span<T>`, `Non-owning`, `View`, `Dangling` |
| 구획 7. Modern C++20 동시성 수명 규율: RAII 락 가드, `jthread`/`stop_token`, `atomic_ref` | [`9.2` [Bridge 6] C++ 메모리 모델의 Data Race UB와 RAII 잠금 설계: `lock_guard` · `unique_lock` · 다중 교착 회피 `scoped_lock`, 락 점유 중 외부 I/O·콜백 분리 원칙](languages/cpp.md#cpp-data-race-ub-and-raii-scoped-lock) | `#cpp-data-race-ub-and-raii-scoped-lock` | `lock_guard`, `unique_lock`, `scoped_lock`, `Data`, `Race`, `RAII` |
| 구획 7. Modern C++20 동시성 수명 규율: RAII 락 가드, `jthread`/`stop_token`, `atomic_ref` | [`9.5` `std::thread` 미합류 `std::terminate()` 즉사 함정과 C++20 `std::jthread` RAII 자동 합류 · `std::stop_token` / `condition_variable_any` 협력적 취소](languages/cpp.md#jthread-auto-join-and-stop-token) | `#jthread-auto-join-and-stop-token` | `std::thread`, `std::terminate`, `std::jthread`, `std::stop_token`, `condition_variable_any`, `C++20` |
| 구획 7. Modern C++20 동시성 수명 규율: RAII 락 가드, `jthread`/`stop_token`, `atomic_ref` | [`9.8` 비동기 결과·예외 파이프라인: `std::packaged_task`/`future`, 워커 스레드 예외 `std::exception_ptr` 포획·재전파, C++20 `std::latch` · `std::barrier`](languages/cpp.md#packaged-task-exception-ptr-latch-barrier) | `#packaged-task-exception-ptr-latch-barrier` | `std::packaged_task`, `future`, `std::exception_ptr`, `std::latch`, `std::barrier`, `C++20` |
| 구획 7. Modern C++20 동시성 수명 규율: RAII 락 가드, `jthread`/`stop_token`, `atomic_ref` | [`10.0` `std::atomic<T>` Trivial 제약과 `alignas(64)` 통계 격리, 비원자 버퍼 위에 투사하는 C++20 `std::atomic_ref<T>` 정렬·수명 계약, `std::chrono::steady_clock` 단조 시계 강제](languages/cpp.md#atomic-alignas64-atomic-ref-and-steady-clock) | `#atomic-alignas64-atomic-ref-and-steady-clock` | `std::atomic<T>`, `alignas(64`, `std::atomic_ref<T>`, `std::chrono::steady_clock`, `Trivial`, `C++20` |

## [Go 인터뷰·실무 가이드북](languages/go.md)

- **분류:** Languages · **적용 언어:** `Go 1.24~1.26`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 값 시맨틱, 복합 타입 내부 표현(`slice` · `map` · `iface`), 탈출 분석 | [`0.0` [Bridge 0] V8 참조 모델에서 Go 연속 값 메모리와 제로 값(Zero Value) 설계로](languages/go.md#go-value-semantics-and-zero-value) | `#go-value-semantics-and-zero-value` | `V8`, `Go`, `Zero`, `Value` |
| 구획 1. 값 시맨틱, 복합 타입 내부 표현(`slice` · `map` · `iface`), 탈출 분석 | [`0.3` 구조체 메모리 정렬(Alignment)과 캐시 라인 거짓 공유(False Sharing) 격리](languages/go.md#go-struct-alignment-and-false-sharing) | `#go-struct-alignment-and-false-sharing` | `Alignment`, `False`, `Sharing` |
| 구획 1. 값 시맨틱, 복합 타입 내부 표현(`slice` · `map` · `iface`), 탈출 분석 | [`0.6` 슬라이스 24바이트 헤더(`Data`/`Len`/`Cap`), Backing Array 앨리어싱, 대용량 버퍼 고정 누수](languages/go.md#slice-header-aliasing-and-backing-leak) | `#slice-header-aliasing-and-backing-leak` | `Data`, `Len`, `Cap`, `Backing`, `Array` |
| 구획 1. 값 시맨틱, 복합 타입 내부 표현(`slice` · `map` · `iface`), 탈출 분석 | [`0.9` 맵 내부 진화(Classic `hmap` → Go 1.24 Swiss Table), 미축소(No-Shrink) 누수, 동시 접근 Fatal Crash](languages/go.md#go-map-swiss-table-no-shrink-and-race) | `#go-map-swiss-table-no-shrink-and-race` | `hmap`, `Classic`, `Go`, `Swiss`, `Table`, `No-Shrink` |
| 구획 1. 값 시맨틱, 복합 타입 내부 표현(`slice` · `map` · `iface`), 탈출 분석 | [`1.2` 암묵적 인터페이스(`eface`/`iface`), 동적 디스패치(`itab`), 그리고 Typed `nil` 함정](languages/go.md#eface-iface-itab-and-typed-nil) | `#eface-iface-itab-and-typed-nil` | `eface`, `iface`, `itab`, `nil`, `Typed` |
| 구획 1. 값 시맨틱, 복합 타입 내부 표현(`slice` · `map` · `iface`), 탈출 분석 | [`1.4` 컴파일러 탈출 분석(Escape Analysis) 4대 트리거와 제네릭(GCShape) 박싱 경계](languages/go.md#go-escape-analysis-and-gcshape-generics) | `#go-escape-analysis-and-gcshape-generics` | `Escape`, `Analysis`, `GCShape` |
| 구획 2. GMP 스케줄러, 비동기 선점, 3색 병행 GC와 메모리 조율 | [`1.6` [Bridge 1] 단일 스레드 이벤트 루프(V8+libuv)에서 M:N 협력·선점 GMP 런타임으로](languages/go.md#gmp-scheduler-vs-single-thread-event-loop) | `#gmp-scheduler-vs-single-thread-event-loop` | `V8+libuv`, `GMP` |
| 구획 2. GMP 스케줄러, 비동기 선점, 3색 병행 GC와 메모리 조율 | [`1.9` 고루틴 2KB 연속 스택 동적 복사(`copystack`)와 CGO `g0` 전환 비용](languages/go.md#goroutine-stack-growth-and-cgo-g0) | `#goroutine-stack-growth-and-cgo-g0` | `copystack`, `g0`, `CGO` |
| 구획 2. GMP 스케줄러, 비동기 선점, 3색 병행 GC와 메모리 조율 | [`2.1` GMP 워크 스틸링, Netpoller 논블로킹 위임, 블로킹 Syscall 핸드오프(`sysmon`)](languages/go.md#gmp-work-stealing-netpoller-and-sysmon) | `#gmp-work-stealing-netpoller-and-sysmon` | `sysmon`, `GMP`, `Netpoller`, `Syscall` |
| 구획 2. GMP 스케줄러, 비동기 선점, 3색 병행 GC와 메모리 조율 | [`2.4` Go 1.14+ 시그널 기반 비동기 선점(`SIGURG`)과 컨테이너 `GOMAXPROCS` CFS 스로틀링](languages/go.md#async-preemption-sigurg-and-gomaxprocs-cfs) | `#async-preemption-sigurg-and-gomaxprocs-cfs` | `SIGURG`, `GOMAXPROCS`, `Go`, `CFS` |
| 구획 2. GMP 스케줄러, 비동기 선점, 3색 병행 GC와 메모리 조율 | [`2.7` 3색 병행 마크-스위프 GC와 Hybrid Write Barrier 동작 원리](languages/go.md#tricolor-mark-sweep-and-hybrid-write-barrier) | `#tricolor-mark-sweep-and-hybrid-write-barrier` | `Hybrid`, `Write`, `Barrier` |
| 구획 2. GMP 스케줄러, 비동기 선점, 3색 병행 GC와 메모리 조율 | [`2.9` GC Pacer(`GOGC` vs `GOMEMLIMIT`) OOM 방어와 `sync.Pool` Victim Cache 재사용 규율](languages/go.md#gc-pacer-gogc-gomemlimit-and-sync-pool) | `#gc-pacer-gogc-gomemlimit-and-sync-pool` | `GOGC`, `GOMEMLIMIT`, `sync.Pool`, `GC`, `Pacer`, `vs` |
| 구획 3. 채널(`hchan`), `select` 공정성, 메모리 모델, 고루틴 누수 방어 | [`3.1` 채널 런타임(`runtime.hchan`) 해부: 링 버퍼, `sudog` 대기열, Direct Stack Copy와 `close` 브로드캐스트](languages/go.md#hchan-ring-buffer-sudog-and-close) | `#hchan-ring-buffer-sudog-and-close` | `runtime.hchan`, `sudog`, `close`, `Direct`, `Stack` |
| 구획 3. 채널(`hchan`), `select` 공정성, 메모리 모델, 고루틴 누수 방어 | [`3.4` `select` 런타임(`selectgo`) 의사 난수 공정성과 `nil` 채널 동적 비활성화](languages/go.md#selectgo-fairness-and-nil-channel) | `#selectgo-fairness-and-nil-channel` | `select`, `selectgo`, `nil` |
| 구획 3. 채널(`hchan`), `select` 공정성, 메모리 모델, 고루틴 누수 방어 | [`3.7` 언버퍼드 채널 조기 반환과 고루틴 누수(Goroutine Leak) 3중 차단 패턴](languages/go.md#goroutine-leak-prevention-patterns) | `#goroutine-leak-prevention-patterns` | `Goroutine`, `Leak` |
| 구획 3. 채널(`hchan`), `select` 공정성, 메모리 모델, 고루틴 누수 방어 | [`4.0` Go 메모리 모델(Happens-Before)과 Race Detector(`-race`) 내부 동작](languages/go.md#go-memory-model-and-race-detector) | `#go-memory-model-and-race-detector` | `-race`, `Go`, `Happens-Before`, `Race`, `Detector` |
| 구획 3. 채널(`hchan`), `select` 공정성, 메모리 모델, 고루틴 누수 방어 | [`4.3` [심화] Go 1.22 루프 변수 스코프 전환과 Go 1.23+ 함수형 반복자(`iter.Seq`) 지연 스트리밍](languages/go.md#go122-loop-var-and-iter-seq) | `#go122-loop-var-and-iter-seq` | `iter.Seq`, `Go` |
| 구획 4. 동기화 프리미티브 심화, `context` 취소 트리, 구조적 동시성 조합 | [`4.5` [Bridge 2] 채널 통신 vs 뮤텍스 상태 보호 선택 기준, `sync.Once` 데드락·패닉 고정, `noCopy` 불변식](languages/go.md#channel-vs-mutex-once-and-nocopy) | `#channel-vs-mutex-once-and-nocopy` | `sync.Once`, `noCopy`, `vs` |
| 구획 4. 동기화 프리미티브 심화, `context` 취소 트리, 구조적 동시성 조합 | [`4.8` `context.Context` 취소 전파 트리, 비공개 `ctxKey`, `WithoutCancel` 비동기 수명 분리](languages/go.md#context-cancellation-tree-and-without-cancel) | `#context-cancellation-tree-and-without-cancel` | `context.Context`, `ctxKey`, `WithoutCancel` |
| 구획 4. 동기화 프리미티브 심화, `context` 취소 트리, 구조적 동시성 조합 | [`5.2` `errgroup.WithContext` Fail-Fast 취소 전파, `SetLimit` 상한 제어, 파생 `ctx` 재사용 함정](languages/go.md#errgroup-fail-fast-and-set-limit) | `#errgroup-fail-fast-and-set-limit` | `errgroup.WithContext`, `SetLimit`, `ctx`, `Fail-Fast` |
| 구획 4. 동기화 프리미티브 심화, `context` 취소 트리, 구조적 동시성 조합 | [`5.5` `singleflight.Group` 중복 실행 억제, 공유 결과 변이 레이스, `DoChan` + `Forget` 타임아웃 격리](languages/go.md#singleflight-dochan-and-forget) | `#singleflight-dochan-and-forget` | `singleflight.Group`, `DoChan`, `Forget` |
| 구획 4. 동기화 프리미티브 심화, `context` 취소 트리, 구조적 동시성 조합 | [`5.8` 고정 크기 워커 풀, 고루틴 스코프 `defer` / `panic` / `recover` 격리와 무경합 인덱스 수집](languages/go.md#bounded-worker-pool-and-panic-isolation) | `#bounded-worker-pool-and-panic-isolation` | `defer`, `panic`, `recover` |
| 구획 5. 에러 래핑 트리, 스트리밍 `io` · 엄격 JSON 경계, 아웃바운드 `net/http` 방어 | [`6.0` [Bridge 3] 예외 던지기(`throw`)에서 값으로서의 `error`와 래핑 트리(`%w` · `Is` · `As` · `Join`)로](languages/go.md#error-values-wrapping-is-as-join) | `#error-values-wrapping-is-as-join` | `throw`, `error`, `%w`, `Is`, `As`, `Join` |
| 구획 5. 에러 래핑 트리, 스트리밍 `io` · 엄격 JSON 경계, 아웃바운드 `net/http` 방어 | [`6.3` 단발성 `io.Reader` 스트림 수명 주기와 `LimitReader` 절단 · `NopCloser` 요청 바디 복원](languages/go.md#io-reader-lifecycle-and-limit-reader) | `#io-reader-lifecycle-and-limit-reader` | `io.Reader`, `LimitReader`, `NopCloser` |
| 구획 5. 에러 래핑 트리, 스트리밍 `io` · 엄격 JSON 경계, 아웃바운드 `net/http` 방어 | [`6.6` `encoding/json`의 `float64` 53비트 정밀도 손실(`UseNumber`), 3중 엄격 디코딩, HTML 이스케이프 함정](languages/go.md#encoding-json-precision-and-strict-decode) | `#encoding-json-precision-and-strict-decode` | `encoding/json`, `float64`, `UseNumber`, `HTML` |
| 구획 5. 에러 래핑 트리, 스트리밍 `io` · 엄격 JSON 경계, 아웃바운드 `net/http` 방어 | [`7.0` 아웃바운드 `http.Client`: `WithContext` 재할당, `Transport` 세분화 타임아웃, Keep-Alive 바디 드레인(`MaxIdleConnsPerHost`)](languages/go.md#http-client-transport-timeouts-and-drain) | `#http-client-transport-timeouts-and-drain` | `http.Client`, `WithContext`, `Transport`, `MaxIdleConnsPerHost`, `Keep-Alive` |
| 구획 5. 에러 래핑 트리, 스트리밍 `io` · 엄격 JSON 경계, 아웃바운드 `net/http` 방어 | [`7.3` [심화] `DialContext` 리터럴 IP 고정과 `netip.Addr.Unmap()` 기반 아웃바운드 SSRF 가드](languages/go.md#dialcontext-ssrf-guard-and-netip-unmap) | `#dialcontext-ssrf-guard-and-netip-unmap` | `DialContext`, `netip.Addr.Unmap`, `IP`, `SSRF` |
| 구획 6. 인바운드 `http.Server` 하드닝, `database/sql` · `pgx` 커넥션 풀과 트랜잭션 규율 | [`7.5` `http.Server` 연결별 고루틴 모델, `ReadHeaderTimeout`(Slowloris 방어), `MaxBytesReader`와 Go 1.22+ `ServeMux`](languages/go.md#http-server-slowloris-maxbytes-servemux) | `#http-server-slowloris-maxbytes-servemux` | `http.Server`, `ReadHeaderTimeout`, `MaxBytesReader`, `ServeMux`, `Slowloris`, `Go` |
| 구획 6. 인바운드 `http.Server` 하드닝, `database/sql` · `pgx` 커넥션 풀과 트랜잭션 규율 | [`7.8` 미들웨어 체인 불변식: `ResponseWriter.Unwrap()`(`ResponseController`), 헤더 커밋 경계, `ErrAbortHandler` 재패닉](languages/go.md#response-writer-unwrap-and-header-commit) | `#response-writer-unwrap-and-header-commit` | `ResponseWriter.Unwrap`, `ResponseController`, `ErrAbortHandler` |
| 구획 6. 인바운드 `http.Server` 하드닝, `database/sql` · `pgx` 커넥션 풀과 트랜잭션 규율 | [`8.1` `database/sql` 수명 주기: `rows.Close` · `rows.Err` 누락 장애, `defer tx.Rollback()`, `DBTx` 인터페이스](languages/go.md#database-sql-rows-close-err-and-tx) | `#database-sql-rows-close-err-and-tx` | `database/sql`, `rows.Close`, `rows.Err`, `defer tx.Rollback`, `DBTx` |
| 구획 6. 인바운드 `http.Server` 하드닝, `database/sql` · `pgx` 커넥션 풀과 트랜잭션 규율 | [`8.4` `sql.DB` vs `pgxpool` 커넥션 풀 4대 파라미터 조율과 트랜잭션 밖 외부 I/O 격리](languages/go.md#sql-db-vs-pgxpool-sizing-and-io-isolation) | `#sql-db-vs-pgxpool-sizing-and-io-isolation` | `sql.DB`, `pgxpool`, `vs`, `I/O` |
| 구획 6. 인바운드 `http.Server` 하드닝, `database/sql` · `pgx` 커넥션 풀과 트랜잭션 규율 | [`8.8` [심화] `grpc-go` 프로덕션 운영: HTTP/2 서브채널 로드밸런싱(`round_robin`), Keepalive `ENHANCE_YOUR_CALM`, Retry vs Hedging](languages/go.md#grpc-go-subchannels-keepalive-and-hedging) | `#grpc-go-subchannels-keepalive-and-hedging` | `grpc-go`, `round_robin`, `ENHANCE_YOUR_CALM`, `HTTP/2`, `Keepalive`, `Retry` |
| 구획 7. 무중단 2단계 드레이닝(Graceful Shutdown), 결정론적 동시성 테스트·퍼징, 프로파일링 | [`9.0` [Bridge 4] 시그널 수신(`signal.NotifyContext`) 함정과 Readiness 선전환 2단계 무중단 종료](languages/go.md#signal-notify-context-and-graceful-drain) | `#signal-notify-context-and-graceful-drain` | `signal.NotifyContext`, `Readiness` |
| 구획 7. 무중단 2단계 드레이닝(Graceful Shutdown), 결정론적 동시성 테스트·퍼징, 프로파일링 | [`9.3` 서브테스트(`t.Run`)와 `t.Parallel()` 일시 정지 경계, `t.Cleanup`, `httptest` 헤더 커밋 검증](languages/go.md#testing-parallel-cleanup-and-httptest) | `#testing-parallel-cleanup-and-httptest` | `t.Run`, `t.Parallel`, `t.Cleanup`, `httptest` |
| 구획 7. 무중단 2단계 드레이닝(Graceful Shutdown), 결정론적 동시성 테스트·퍼징, 프로파일링 | [`9.6` 비결정적 타이머·고루틴 테스트 격리: Go 1.25+ `testing/synctest` 가상 시계 버블](languages/go.md#go125-testing-synctest-virtual-clock) | `#go125-testing-synctest-virtual-clock` | `testing/synctest`, `Go` |
| 구획 7. 무중단 2단계 드레이닝(Graceful Shutdown), 결정론적 동시성 테스트·퍼징, 프로파일링 | [`9.8` 네이티브 퍼징(`testing.F`) 시드 코퍼스와 `-race` 결합 불변식 검증](languages/go.md#native-fuzzing-and-race-invariants) | `#native-fuzzing-and-race-invariants` | `testing.F`, `-race` |
| 구획 7. 무중단 2단계 드레이닝(Graceful Shutdown), 결정론적 동시성 테스트·퍼징, 프로파일링 | [`10.0` 런타임 아키텍처의 마침표: `runtime/pprof` 5대 프로파일, Execution Tracer(`FlightRecorder`), PGO 피드백 루프](languages/go.md#pprof-execution-tracer-and-pgo) | `#pprof-execution-tracer-and-pgo` | `runtime/pprof`, `FlightRecorder`, `Execution`, `Tracer`, `PGO` |

## [Rust 인터뷰·실무 가이드북](languages/rust.md)

- **분류:** Languages · **적용 언어:** `Rust (2021 Edition)`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 소유권·이동(Move) 시맨틱, Aliasing XOR Mutability, NLL 생애주기 | [`0.0` [Bridge 0] C 수동 해제와 C++ 이동 생성자 너머: 왜 Affine 이동(Move) 시맨틱이 도출되는가](languages/rust.md#affine-move-semantics-and-ownership) | `#affine-move-semantics-and-ownership` | `Affine`, `Move` |
| 구획 1. 소유권·이동(Move) 시맨틱, Aliasing XOR Mutability, NLL 생애주기 | [`0.3` Aliasing XOR Mutability와 LLVM `noalias`: 공유 참조(`&T`)와 배타 참조(`&mut T`)의 불변식](languages/rust.md#aliasing-xor-mutability-and-noalias) | `#aliasing-xor-mutability-and-noalias` | `noalias`, `&T`, `&mut T`, `Aliasing`, `XOR`, `LLVM` |
| 구획 1. 소유권·이동(Move) 시맨틱, Aliasing XOR Mutability, NLL 생애주기 | [`0.6` 어휘적 블록에서 제어 흐름 그래프(CFG)로: NLL(Non-Lexical Lifetimes), 재차용(`&mut *tx`), `Drop` 롤백 가드](languages/rust.md#nll-cfg-reborrow-and-drop-guard) | `#nll-cfg-reborrow-and-drop-guard` | `&mut *tx`, `Drop`, `CFG`, `NLL`, `Non-Lexical`, `Lifetimes` |
| 구획 1. 소유권·이동(Move) 시맨틱, Aliasing XOR Mutability, NLL 생애주기 | [`1.0` 구조체 분할 대여(Split Borrows)와 슬라이스 분리(`split_at_mut`), 그리고 방어적 `.clone()` 제거(`mem::take` / `mem::replace`)](languages/rust.md#split-borrows-and-mem-take-replace) | `#split-borrows-and-mem-take-replace` | `split_at_mut`, `clone`, `mem::take`, `mem::replace`, `Split`, `Borrows` |
| 구획 1. 소유권·이동(Move) 시맨틱, Aliasing XOR Mutability, NLL 생애주기 | [`1.4` 포인터 사슬 없는 자기 완결 자료구조: `Vec` 인덱스 아레나와 `free_indices` 슬롯 재사용](languages/rust.md#vec-index-arena-without-pointer-cycles) | `#vec-index-arena-without-pointer-cycles` | `Vec`, `free_indices` |
| 구획 2. 내부 가변성, 스레드 안전성 마커(`Send`/`Sync`), 영크기 타입 상태(Typestate) | [`1.6` [Bridge 1] 정적 대여 검사의 예외 창구: 왜 `UnsafeCell<T>`만이 `&T` 내부 변이를 허용하는가](languages/rust.md#unsafe-cell-interior-mutability-boundary) | `#unsafe-cell-interior-mutability-boundary` | `UnsafeCell<T>`, `&T` |
| 구획 2. 내부 가변성, 스레드 안전성 마커(`Send`/`Sync`), 영크기 타입 상태(Typestate) | [`2.0` 단일 스레드 내부 가변성: `Cell<T>` 값 교체 vs `RefCell<T>` 런타임 대여 카운터와 재진입 패닉](languages/rust.md#cell-vs-refcell-runtime-borrow-panic) | `#cell-vs-refcell-runtime-borrow-panic` | `Cell<T>`, `RefCell<T>`, `vs` |
| 구획 2. 내부 가변성, 스레드 안전성 마커(`Send`/`Sync`), 영크기 타입 상태(Typestate) | [`2.3` 멀티스레드 데이터 결속 락: `Mutex`/`RwLock` Poisoning 메커니즘과 최소 임계 스코프](languages/rust.md#mutex-rwlock-poisoning-and-lock-scope) | `#mutex-rwlock-poisoning-and-lock-scope` | `Mutex`, `RwLock`, `Poisoning` |
| 구획 2. 내부 가변성, 스레드 안전성 마커(`Send`/`Sync`), 영크기 타입 상태(Typestate) | [`2.6` 스레드 경계의 정적 증명: `Send`/`Sync` 자동 트레잇과 `Rc<T>` vs `Arc<T>`(`Weak<T>`)](languages/rust.md#send-sync-markers-and-rc-vs-arc) | `#send-sync-markers-and-rc-vs-arc` | `Send`, `Sync`, `Rc<T>`, `Arc<T>`, `Weak<T>`, `vs` |
| 구획 2. 내부 가변성, 스레드 안전성 마커(`Send`/`Sync`), 영크기 타입 상태(Typestate) | [`3.0` [심화] 0바이트 마커의 정적 통제: `PhantomData<T>` 변성(Variance) 제어와 Typestate 상태 머신](languages/rust.md#phantom-data-variance-and-typestate) | `#phantom-data-variance-and-typestate` | `PhantomData<T>`, `Variance`, `Typestate` |
| 구획 3. 정적·동적 다형성(`dyn Trait`), 고아 규칙, 메모리 레이아웃과 `Cow` | [`3.2` [Bridge 2] C++ 객체 내장 `vptr`에서 Rust 분리형 Fat Pointer로: 데이터와 행동의 직교 분리](languages/rust.md#rust-fat-pointer-vs-cpp-vptr) | `#rust-fat-pointer-vs-cpp-vptr` | `vptr`, `Rust`, `Fat` |
| 구획 3. 정적·동적 다형성(`dyn Trait`), 고아 규칙, 메모리 레이아웃과 `Cow` | [`3.5` 단형화(`impl Trait` / 제네릭) vs `dyn Trait` Fat Pointer(`16B`)와 Object Safety 규칙](languages/rust.md#monomorphization-vs-dyn-trait-object-safety) | `#monomorphization-vs-dyn-trait-object-safety` | `impl Trait`, `dyn Trait`, `16B`, `vs`, `Fat`, `Pointer` |
| 구획 3. 정적·동적 다형성(`dyn Trait`), 고아 규칙, 메모리 레이아웃과 `Cow` | [`3.8` 크레이트 간 일관성(Coherence): Orphan Rule(고아 규칙)과 Newtype 도메인 격리](languages/rust.md#coherence-orphan-rule-and-newtype) | `#coherence-orphan-rule-and-newtype` | `Coherence`, `Orphan`, `Rule`, `Newtype` |
| 구획 3. 정적·동적 다형성(`dyn Trait`), 고아 규칙, 메모리 레이아웃과 `Cow` | [`4.1` 메모리 배치와 ABI 통제: `#[repr(Rust)]` 니치 최적화 vs `#[repr(C)]` vs `#[repr(transparent)]`](languages/rust.md#repr-rust-niche-repr-c-transparent) | `#repr-rust-niche-repr-c-transparent` | `#[repr(Rust`, `#[repr(C`, `#[repr(transparent`, `ABI`, `vs` |
| 구획 3. 정적·동적 다형성(`dyn Trait`), 고아 규칙, 메모리 레이아웃과 `Cow` | [`4.4` 읽기 경로 Zero-Copy와 쓰기 시점 복제: `AsRef`/`Borrow` 경계와 `Cow<'a, B>`](languages/rust.md#asref-borrow-and-cow-zero-copy) | `#asref-borrow-and-cow-zero-copy` | `AsRef`, `Borrow`, `Cow<'a, B>`, `Zero-` |
| 구획 4. 대수적 에러 계층, 정수·형변환·UTF-8 안전성, 직렬화 신뢰 경계 | [`4.6` [Bridge 3] 무시되는 에러 코드(C)와 숨겨진 예외 경로(C++/JS)를 넘어서: `Result<T, E>`와 `panic!`의 경계](languages/rust.md#result-vs-panic-boundary) | `#result-vs-panic-boundary` | `Result<T, E>`, `panic!`, `C++/JS` |
| 구획 4. 대수적 에러 계층, 정수·형변환·UTF-8 안전성, 직렬화 신뢰 경계 | [`4.9` 라이브러리 `thiserror` 구조화 열거형 vs 애플리케이션 `anyhow` 컨텍스트 체인](languages/rust.md#thiserror-library-vs-anyhow-application) | `#thiserror-library-vs-anyhow-application` | `thiserror`, `anyhow`, `vs` |
| 구획 4. 대수적 에러 계층, 정수·형변환·UTF-8 안전성, 직렬화 신뢰 경계 | [`5.2` 빌드 프로필에 따른 두 얼굴: 정수 오버플로 Release Wrapping과 `checked_` / `saturating_` / `wrapping_`](languages/rust.md#integer-overflow-release-wrapping-checked) | `#integer-overflow-release-wrapping-checked` | `checked_`, `saturating_`, `wrapping_`, `Release` |
| 구획 4. 대수적 에러 계층, 정수·형변환·UTF-8 안전성, 직렬화 신뢰 경계 | [`5.5` `as` 캐스팅의 묵시적 절단·부호 반전 차단(`TryFrom`)과 UTF-8 바이트 슬라이싱 패닉 방어](languages/rust.md#try-from-casts-and-utf8-slice-safety) | `#try-from-casts-and-utf8-slice-safety` | `as`, `TryFrom`, `UTF-8` |
| 구획 4. 대수적 에러 계층, 정수·형변환·UTF-8 안전성, 직렬화 신뢰 경계 | [`5.8` 직렬화 신뢰 경계: `serde` 태그 분기(`untagged` 백트래킹 함정)와 `deny_unknown_fields` 호환성 트레이드오프](languages/rust.md#serde-trust-boundary-and-untagged-pitfalls) | `#serde-trust-boundary-and-untagged-pitfalls` | `serde`, `untagged`, `deny_unknown_fields` |
| 구획 5. Poll 기반 지연 `Future` 상태 머신, `Waker` 계약, 자기참조 프레임과 `Pin` | [`6.0` [Bridge 4] JS Eager `Promise`에서 Rust Zero-Cost Pull `Future`로: `.await`는 어떤 상태 머신으로 컴파일되는가](languages/rust.md#pull-future-state-machine-compilation) | `#pull-future-state-machine-compilation` | `Promise`, `Future`, `await`, `JS`, `Eager`, `Rust` |
| 구획 5. Poll 기반 지연 `Future` 상태 머신, `Waker` 계약, 자기참조 프레임과 `Pin` | [`6.3` `Future::poll`과 `Waker` 깨움 계약: Lost Wakeup(영구 행)과 Spurious Wakeup(CPU 100%) 방어](languages/rust.md#future-poll-waker-lost-and-spurious-wakeup) | `#future-poll-waker-lost-and-spurious-wakeup` | `Future::poll`, `Waker`, `Lost`, `Wakeup`, `Spurious`, `CPU` |
| 구획 5. Poll 기반 지연 `Future` 상태 머신, `Waker` 계약, 자기참조 프레임과 `Pin` | [`6.6` 자기참조(Self-Referential) 비동기 프레임과 `Pin<P>` / `Unpin`의 메모리 고정 불변식](languages/rust.md#self-referential-futures-and-pin-unpin) | `#self-referential-futures-and-pin-unpin` | `Pin<P>`, `Unpin`, `Self-Referential` |
| 구획 5. Poll 기반 지연 `Future` 상태 머신, `Waker` 계약, 자기참조 프레임과 `Pin` | [`6.9` `.await` 경계의 `Send` 전파와 락 수명: `std::sync::MutexGuard` 보유 금지와 `tokio::sync::Mutex`(`lock_owned`)](languages/rust.md#send-across-await-and-tokio-mutex) | `#send-across-await-and-tokio-mutex` | `await`, `Send`, `std::sync::MutexGuard`, `tokio::sync::Mutex`, `lock_owned` |
| 구획 5. Poll 기반 지연 `Future` 상태 머신, `Waker` 계약, 자기참조 프레임과 `Pin` | [`7.2` [심화] 트레잇 내 비동기 디스패치: 정적 RPITIT(`async fn`) vs 동적 `BoxFuture`(`async-trait`)](languages/rust.md#async-trait-rpitit-vs-box-future) | `#async-trait-rpitit-vs-box-future` | `async fn`, `BoxFuture`, `async-trait`, `RPITIT`, `vs` |
| 구획 6. Tokio 협력적 스케줄링, `select!` 취소 안전성, 배압과 구조적 종료 | [`7.4` [Bridge 5] 커널 선점 스레드에서 M:N Work-Stealing 협력적 실행기로: Tokio 런타임 내부 토폴로지](languages/rust.md#tokio-work-stealing-runtime-topology) | `#tokio-work-stealing-runtime-topology` | `Work-Stealing`, `Tokio` |
| 구획 6. Tokio 협력적 스케줄링, `select!` 취소 안전성, 배압과 구조적 종료 | [`7.7` 협력적 예산(Coop Budget)의 사각지대와 워커 기아(Starvation): `spawn_blocking` vs `rayon` 격리](languages/rust.md#coop-budget-spawn-blocking-and-rayon) | `#coop-budget-spawn-blocking-and-rayon` | `spawn_blocking`, `rayon`, `Coop`, `Budget`, `Starvation`, `vs` |
| 구획 6. Tokio 협력적 스케줄링, `select!` 취소 안전성, 배압과 구조적 종료 | [`8.0` `tokio::select!` 패배 분기 즉시 드롭과 Cancellation Safety(취소 안전성) 판정](languages/rust.md#tokio-select-and-cancellation-safety) | `#tokio-select-and-cancellation-safety` | `tokio::select!`, `Cancellation`, `Safety` |
| 구획 6. Tokio 협력적 스케줄링, `select!` 취소 안전성, 배압과 구조적 종료 | [`8.3` 비동기 배압(Backpressure)과 동시성 상한: Bounded `mpsc` 2단계 `reserve()`, `Semaphore` 지연 팩토리, `unbounded` OOM 차단](languages/rust.md#bounded-mpsc-reserve-and-semaphore-backpressure) | `#bounded-mpsc-reserve-and-semaphore-backpressure` | `mpsc`, `reserve`, `Semaphore`, `unbounded`, `Backpressure`, `Bounded` |
| 구획 6. Tokio 협력적 스케줄링, `select!` 취소 안전성, 배압과 구조적 종료 | [`8.6` 구조적 동시성과 우아한 종료(Graceful Shutdown): `JoinSet` 수명 귀속과 `CancellationToken` 드레이닝](languages/rust.md#joinset-and-cancellation-token-shutdown) | `#joinset-and-cancellation-token-shutdown` | `JoinSet`, `CancellationToken`, `Graceful`, `Shutdown` |
| 구획 7. 비밀 메모리 소거, 상수 시간 연산, `unsafe`/Miri 불변식, 파서·FFI 방어 | [`8.8` [Bridge 6] 메모리 안전성(Memory Safety) 너머의 위협 모델: Safe Rust가 보장하지 않는 6가지 경계](languages/rust.md#beyond-memory-safety-threat-model) | `#beyond-memory-safety-threat-model` | `Memory`, `Safety`, `Safe` |
| 구획 7. 비밀 메모리 소거, 상수 시간 연산, `unsafe`/Miri 불변식, 파서·FFI 방어 | [`9.0` `Drop` 실행이 보장되지 않는 경로(`mem::forget` · `Rc` 순환 · `panic=abort`)와 Leakpocalypse의 교훈](languages/rust.md#drop-not-guaranteed-forget-cycle-abort) | `#drop-not-guaranteed-forget-cycle-abort` | `Drop`, `mem::forget`, `Rc`, `panic=abort` |
| 구획 7. 비밀 메모리 소거, 상수 시간 연산, `unsafe`/Miri 불변식, 파서·FFI 방어 | [`9.2` 비밀 데이터의 물리적 수명: Dead Store Elimination과 `zeroize`, Move 스택 사본(`SecretBox`), 일회성 Affine 논스](languages/rust.md#secret-zeroize-dse-and-affine-nonce) | `#secret-zeroize-dse-and-affine-nonce` | `zeroize`, `SecretBox`, `Dead`, `Store`, `Move`, `Affine` |
| 구획 7. 비밀 메모리 소거, 상수 시간 연산, `unsafe`/Miri 불변식, 파서·FFI 방어 | [`9.5` 마이크로아키텍처 타이밍 부채널 방어: 조기 종료·분기 예측·캐시 인덱싱 차단과 `subtle::Choice` / `cmov`](languages/rust.md#constant-time-subtle-cmov-side-channel) | `#constant-time-subtle-cmov-side-channel` | `subtle::Choice`, `cmov` |
| 구획 7. 비밀 메모리 소거, 상수 시간 연산, `unsafe`/Miri 불변식, 파서·FFI 방어 | [`9.8` `unsafe` 건전성(Soundness) 계약(`// SAFETY:`), `MaybeUninit`, 그리고 Miri(Stacked/Tree Borrows) UB 검증](languages/rust.md#unsafe-soundness-maybeuninit-and-miri) | `#unsafe-soundness-maybeuninit-and-miri` | `unsafe`, `// SAFETY`, `MaybeUninit`, `Soundness`, `Miri`, `Stacked/Tree` |
| 구획 7. 비밀 메모리 소거, 상수 시간 연산, `unsafe`/Miri 불변식, 파서·FFI 방어 | [`10.0` 비신뢰 경계의 마침표: 파서 Allocation Bomb·퍼징(`cargo-fuzz`)과 C FFI(`catch_unwind` · 할당자 대칭) 규약](languages/rust.md#parser-allocation-bomb-fuzzing-and-ffi) | `#parser-allocation-bomb-fuzzing-and-ffi` | `cargo-fuzz`, `catch_unwind`, `Allocation`, `Bomb`, `FFI` |

## [Node.js / NestJS 백엔드 인터뷰·실무 가이드북](web/nodejs-nestjs.md)

- **분류:** Web · Backend · **적용 언어:** `TypeScript · Node.js · NestJS`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 런타임 부트스트랩과 단일 스레드의 전제 | [`0.0` 백엔드 서버의 물리적 실체: 프로세스, 소켓, HTTP 바이트 흐름](web/nodejs-nestjs.md#process-sockets-and-http-bytes) | `#process-sockets-and-http-bytes` | `HTTP` |
| 구획 1. 런타임 부트스트랩과 단일 스레드의 전제 | [`0.3` 왜 단일 스레드인가: Thread-per-Request의 한계와 V8 + libuv 모델](web/nodejs-nestjs.md#single-thread-v8-libuv-vs-thread-per-request) | `#single-thread-v8-libuv-vs-thread-per-request` | `Thread-per-`, `V8`, `libuv` |
| 구획 1. 런타임 부트스트랩과 단일 스레드의 전제 | [`0.6` 모듈 해석 경계(CJS vs ESM)와 `fileURLToPath` 경로 검증](web/nodejs-nestjs.md#cjs-vs-esm-and-fileurltopath-safety) | `#cjs-vs-esm-and-fileurltopath-safety` | `fileURLToPath`, `CJS`, `vs`, `ESM` |
| 구획 2. libuv 이벤트 루프 스케줄링과 블로킹 방어 | [`0.9` libuv 이벤트 루프 6단계와 마이크로태스크 큐 실행 시점](web/nodejs-nestjs.md#libuv-event-loop-phases-and-microtasks) | `#libuv-event-loop-phases-and-microtasks` | `libuv` |
| 구획 2. libuv 이벤트 루프 스케줄링과 블로킹 방어 | [`1.2` `setImmediate` vs `setTimeout(fn, 0)`과 `process.nextTick` 재귀 기아](web/nodejs-nestjs.md#setimmediate-vs-settimeout-and-nexttick) | `#setimmediate-vs-settimeout-and-nexttick` | `setImmediate`, `setTimeout(fn, 0`, `process.nextTick`, `vs` |
| 구획 2. libuv 이벤트 루프 스케줄링과 블로킹 방어 | [`1.5` `EventEmitter.emit`의 동기 실행 특성과 리스너 메모리 누수 방지](web/nodejs-nestjs.md#event-emitter-sync-and-listener-leaks) | `#event-emitter-sync-and-listener-leaks` | `EventEmitter.emit` |
| 구획 2. libuv 이벤트 루프 스케줄링과 블로킹 방어 | [`1.8` ReDoS 정규식과 대용량 동기 JSON 처리로 인한 이벤트 루프 블로킹 방어](web/nodejs-nestjs.md#redos-and-sync-json-event-loop-blocking) | `#redos-and-sync-json-event-loop-blocking` | `ReDoS`, `JSON` |
| 구획 3. 비동기 I/O 위임, 스트림 백프레셔, 멀티코어 확장 | [`2.1` 시스템 콜의 두 얼굴과 libuv 스레드풀 경합 (`dns.lookup` vs `dns.resolve`)](web/nodejs-nestjs.md#libuv-threadpool-dns-lookup-vs-resolve) | `#libuv-threadpool-dns-lookup-vs-resolve` | `dns.lookup`, `dns.resolve`, `libuv`, `vs` |
| 구획 3. 비동기 I/O 위임, 스트림 백프레셔, 멀티코어 확장 | [`2.4` 버퍼링 vs 스트리밍과 Stream Backpressure (`pipeline` vs `pipe`)](web/nodejs-nestjs.md#stream-backpressure-pipeline-vs-pipe) | `#stream-backpressure-pipeline-vs-pipe` | `pipeline`, `pipe`, `vs`, `Stream`, `Backpressure` |
| 구획 3. 비동기 I/O 위임, 스트림 백프레셔, 멀티코어 확장 | [`2.7` 외부 프로세스 실행(`spawn`, `exec`, `fork`)과 셸 인젝션 방지](web/nodejs-nestjs.md#child-process-spawn-exec-shell-injection) | `#child-process-spawn-exec-shell-injection` | `spawn`, `exec`, `fork` |
| 구획 3. 비동기 I/O 위임, 스트림 백프레셔, 멀티코어 확장 | [`3.0` 동시성 vs 병렬성: `cluster` 모듈과 `worker_threads` 선택 기준](web/nodejs-nestjs.md#cluster-vs-worker-threads) | `#cluster-vs-worker-threads` | `cluster`, `worker_threads`, `vs` |
| 구획 4. V8 메모리 모델, 오프힙(Buffer), GC와 누수 진단 | [`3.3` 프로세스 메모리 지도와 V8 세대별 GC (Scavenge vs Mark-Sweep-Compact)](web/nodejs-nestjs.md#v8-process-memory-and-generational-gc) | `#v8-process-memory-and-generational-gc` | `V8`, `GC`, `Scavenge`, `vs`, `Mark-Sweep-Compact` |
| 구획 4. V8 메모리 모델, 오프힙(Buffer), GC와 누수 진단 | [`3.6` `Buffer` 오프힙 할당 원리와 `alloc` vs `allocUnsafe` 보안 경계](web/nodejs-nestjs.md#buffer-offheap-alloc-vs-allocunsafe) | `#buffer-offheap-alloc-vs-allocunsafe` | `Buffer`, `alloc`, `allocUnsafe`, `vs` |
| 구획 4. V8 메모리 모델, 오프힙(Buffer), GC와 누수 진단 | [`3.9` JIT 코드 생성(`new Function`) 상각과 `WeakMap` + 상한 `Map` 캐싱](web/nodejs-nestjs.md#jit-caching-weakmap-and-bounded-map) | `#jit-caching-weakmap-and-bounded-map` | `new Function`, `WeakMap`, `Map`, `JIT` |
| 구획 4. V8 메모리 모델, 오프힙(Buffer), GC와 누수 진단 | [`4.2` 컨테이너(cgroup) 메모리 한계와 `--max-old-space-size` 산정](web/nodejs-nestjs.md#cgroup-memory-limits-and-max-old-space-size) | `#cgroup-memory-limits-and-max-old-space-size` | `--max-old-space-size`, `cgroup` |
| 구획 4. V8 메모리 모델, 오프힙(Buffer), GC와 누수 진단 | [`4.5` 프로덕션 메모리 누수 원인과 힙 스냅샷(Heap Snapshot) 비교 진단](web/nodejs-nestjs.md#production-memory-leaks-and-heap-snapshot) | `#production-memory-leaks-and-heap-snapshot` | `Heap`, `Snapshot` |
| 구획 5. NestJS 실행 파이프라인과 비동기 컨텍스트·관측성 | [`4.8` 원시 HTTP 서버의 한계와 NestJS IoC/DI 아키텍처](web/nodejs-nestjs.md#nestjs-ioc-di-architecture) | `#nestjs-ioc-di-architecture` | `HTTP`, `NestJS`, `IoC/DI` |
| 구획 5. NestJS 실행 파이프라인과 비동기 컨텍스트·관측성 | [`5.1` NestJS 요청 실행 파이프라인과 프로바이더 스코프의 함정](web/nodejs-nestjs.md#nestjs-lifecycle-and-provider-scope-bubbling) | `#nestjs-lifecycle-and-provider-scope-bubbling` | `NestJS` |
| 구획 5. NestJS 실행 파이프라인과 비동기 컨텍스트·관측성 | [`5.4` `AsyncLocalStorage`를 이용한 비동기 요청 컨텍스트 전파](web/nodejs-nestjs.md#async-local-storage-context-propagation) | `#async-local-storage-context-propagation` | `AsyncLocalStorage` |
| 구획 5. NestJS 실행 파이프라인과 비동기 컨텍스트·관측성 | [`5.7` 구조화 로깅(JSON), W3C `traceparent` 전파 및 RED 관측 설계](web/nodejs-nestjs.md#structured-logging-traceparent-and-red) | `#structured-logging-traceparent-and-red` | `traceparent`, `JSON`, `W3C`, `RED` |
| 구획 6. 입력 검증 하드닝과 인증·인가 아키텍처 (Pipes & Guards) | [`6.0` DTO 스키마 검증(`ValidationPipe`)과 Prototype Pollution · SSRF 방어](web/nodejs-nestjs.md#validation-pipe-prototype-pollution-ssrf) | `#validation-pipe-prototype-pollution-ssrf` | `ValidationPipe`, `DTO`, `Prototype`, `Pollution`, `SSRF` |
| 구획 6. 입력 검증 하드닝과 인증·인가 아키텍처 (Pipes & Guards) | [`6.3` HTTP 무상태성, 비밀번호 KDF 해싱(`scrypt`/`bcrypt`)과 세션 쿠키 하드닝](web/nodejs-nestjs.md#kdf-scrypt-bcrypt-and-session-cookies) | `#kdf-scrypt-bcrypt-and-session-cookies` | `scrypt`, `bcrypt`, `HTTP`, `KDF` |
| 구획 6. 입력 검증 하드닝과 인증·인가 아키텍처 (Pipes & Guards) | [`6.6` 세션 vs JWT 트레이드오프, 즉시 폐기(`jti`) 및 Refresh Token 로테이션 (`AuthGuard`)](web/nodejs-nestjs.md#session-vs-jwt-jti-and-refresh-rotation) | `#session-vs-jwt-jti-and-refresh-rotation` | `jti`, `AuthGuard`, `vs`, `JWT`, `Refresh`, `Token` |
| 구획 7. 도메인 계층 분리, 커넥션 풀링과 읽기 최적화 | [`6.9` 계층형 아키텍처, NestJS 인터페이스 DI와 Active Record vs Data Mapper](web/nodejs-nestjs.md#layered-di-active-record-vs-data-mapper) | `#layered-di-active-record-vs-data-mapper` | `NestJS`, `Active`, `Record`, `vs`, `Data`, `Mapper` |
| 구획 7. 도메인 계층 분리, 커넥션 풀링과 읽기 최적화 | [`7.2` 백엔드-DB TCP 통신 구조, 커넥션 풀 사이징 및 계층별 타임아웃](web/nodejs-nestjs.md#db-tcp-connection-pool-and-timeouts) | `#db-tcp-connection-pool-and-timeouts` | `DB`, `TCP` |
| 구획 7. 도메인 계층 분리, 커넥션 풀링과 읽기 최적화 | [`7.5` ORM의 역할, 지연 로딩 함정과 N+1 쿼리 해결 전략](web/nodejs-nestjs.md#orm-lazy-loading-and-n-plus-one-queries) | `#orm-lazy-loading-and-n-plus-one-queries` | `N+1` |
| 구획 8. 트랜잭션 경계, 동시성 제어와 분산 정합성 | [`7.8` DB 트랜잭션(ACID)의 물리적 실체와 CLS 기반 트랜잭션 전파](web/nodejs-nestjs.md#acid-transactions-and-cls-propagation) | `#acid-transactions-and-cls-propagation` | `DB`, `ACID`, `CLS` |
| 구획 8. 트랜잭션 경계, 동시성 제어와 분산 정합성 | [`8.1` 트랜잭션 경계 설계와 내부 외부 HTTP I/O 배제 원칙](web/nodejs-nestjs.md#transaction-boundaries-no-external-io) | `#transaction-boundaries-no-external-io` | `HTTP`, `I/O` |
| 구획 8. 트랜잭션 경계, 동시성 제어와 분산 정합성 | [`8.4` 동시성 경합과 멱등성(`Idempotency-Key`) · 원자적 상태 전이](web/nodejs-nestjs.md#concurrency-idempotency-key-and-cas-update) | `#concurrency-idempotency-key-and-cas-update` | `Idempotency-Key` |
| 구획 8. 트랜잭션 경계, 동시성 제어와 분산 정합성 | [`8.7` Dual Write 유실 문제와 Transactional Outbox 패턴](web/nodejs-nestjs.md#dual-write-and-transactional-outbox) | `#dual-write-and-transactional-outbox` | `Dual`, `Write`, `Transactional`, `Outbox` |
| 구획 9. 전 계층 예외 처리 파이프라인과 어댑터 경계 방어 | [`9.0` HTTP 상태 코드 설계, Operational vs Programmer Error와 Fail-Fast](web/nodejs-nestjs.md#operational-vs-programmer-errors-fail-fast) | `#operational-vs-programmer-errors-fail-fast` | `HTTP`, `Operational`, `vs`, `Programmer`, `Fail-Fast` |
| 구획 9. 전 계층 예외 처리 파이프라인과 어댑터 경계 방어 | [`9.2` NestJS 전역 `ExceptionFilter`와 프로덕션 에러 정보 마스킹](web/nodejs-nestjs.md#nestjs-exception-filter-and-masking) | `#nestjs-exception-filter-and-masking` | `ExceptionFilter`, `NestJS` |
| 구획 9. 전 계층 예외 처리 파이프라인과 어댑터 경계 방어 | [`9.4` 브라우저 CORS 원리와 라우터 전처리(`400`/`414`) 수명주기 우회 방어](web/nodejs-nestjs.md#cors-and-router-precheck-400-414-bypass) | `#cors-and-router-precheck-400-414-bypass` | `CORS` |
| 구획 10. 결정론적 통합 테스트와 외부 의존성 격리 | [`9.5` 백엔드 테스트 피라미드, 전역 시드 배제와 동적 포트(`listen(0)`) 격리](web/nodejs-nestjs.md#test-pyramid-and-ephemeral-port-isolation) | `#test-pyramid-and-ephemeral-port-isolation` | `listen(0` |
| 구획 10. 결정론적 통합 테스트와 외부 의존성 격리 | [`9.6` 네트워크 계층 HTTP 인터셉션(`nock`)과 Contract 테스트 보완](web/nodejs-nestjs.md#http-interception-nock-and-contract-tests) | `#http-interception-nock-and-contract-tests` | `nock`, `HTTP`, `Contract` |
| 구획 11. 컨테이너 무중단 종료(Graceful Shutdown)와 연결 복원력 | [`9.7` 컨테이너 격리, 리눅스 PID 1 시그널 전달과 `npm start` 안티패턴](web/nodejs-nestjs.md#container-pid1-signals-and-npm-start) | `#container-pid1-signals-and-npm-start` | `npm start`, `PID` |
| 구획 11. 컨테이너 무중단 종료(Graceful Shutdown)와 연결 복원력 | [`9.8` 헬스체크(Liveness vs Readiness)와 무중단 Graceful Shutdown 순서](web/nodejs-nestjs.md#liveness-readiness-and-graceful-shutdown) | `#liveness-readiness-and-graceful-shutdown` | `Liveness`, `vs`, `Readiness`, `Graceful`, `Shutdown` |
| 구획 11. 컨테이너 무중단 종료(Graceful Shutdown)와 연결 복원력 | [`10.0` 재연결 상태 머신의 `manuallyClosing` 함정과 의도적 종료 RefCount 분리](web/nodejs-nestjs.md#reconnect-state-machine-closing-refcount) | `#reconnect-state-machine-closing-refcount` | `manuallyClosing`, `RefCount` |

## [Python / FastAPI 백엔드 인터뷰·실무 가이드북](web/python-fastapi.md)

- **분류:** Web · Backend · **적용 언어:** `Python 3.11+ · FastAPI`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. Python 런타임·문법·타입 어노테이션 최소 기반 | [`0.0` [Bridge 0] 멘탈 모델 브리지: JS/TS(Node.js) → Python 3.11+(CPython)](web/python-fastapi.md#cpython-object-model-vs-js-ts) | `#cpython-object-model-vs-js-ts` | `JS/TS`, `Node`, `js`, `Python`, `CPython` |
| 구획 1. Python 런타임·문법·타입 어노테이션 최소 기반 | [`0.3` 모듈 실행 모델, 명시적 바인딩(cls/self), 데코레이터](web/python-fastapi.md#python-module-binding-and-decorators) | `#python-module-binding-and-decorators` | `cls/self` |
| 구획 1. Python 런타임·문법·타입 어노테이션 최소 기반 | [`0.6` 결정적 리소스 관리 프로토콜 (with / async with & yield)](web/python-fastapi.md#deterministic-with-async-with-yield) | `#deterministic-with-async-with-yield` | `with`, `async`, `yield` |
| 구획 1. Python 런타임·문법·타입 어노테이션 최소 기반 | [`0.9` 지연 코루틴(Cold Coroutine)과 예외 계층 분리 (BaseException vs Exception)](web/python-fastapi.md#cold-coroutines-and-baseexception-split) | `#cold-coroutines-and-baseexception-split` | `Cold`, `Coroutine`, `BaseException`, `vs`, `Exception` |
| 구획 1. Python 런타임·문법·타입 어노테이션 최소 기반 | [`1.2` 런타임에 살아남는 타입 어노테이션 (__annotations__와 Annotated)](web/python-fastapi.md#runtime-annotations-and-annotated) | `#runtime-annotations-and-annotated` | `Annotated` |
| 구획 2. CPython GIL과 asyncio 이벤트 루프·구조적 동시성 | [`1.5` [Bridge 1] 멘탈 모델 브리지: 단일 스레드 V8 → CPython GIL과 asyncio](web/python-fastapi.md#cpython-gil-and-asyncio-vs-v8) | `#cpython-gil-and-asyncio-vs-v8` | `V8`, `CPython`, `asyncio` |
| 구획 2. CPython GIL과 asyncio 이벤트 루프·구조적 동시성 | [`1.8` GIL과 asyncio 블로킹 격리 경계 (to_thread vs ProcessPoolExecutor)](web/python-fastapi.md#gil-offloading-to-thread-vs-process-pool) | `#gil-offloading-to-thread-vs-process-pool` | `asyncio`, `to_thread`, `vs`, `ProcessPoolExecutor` |
| 구획 2. CPython GIL과 asyncio 이벤트 루프·구조적 동시성 | [`2.1` 구조적 동시성: asyncio.gather의 한계와 TaskGroup (Python 3.11+)](web/python-fastapi.md#structural-concurrency-taskgroup) | `#structural-concurrency-taskgroup` | `asyncio`, `TaskGroup`, `Python` |
| 구획 2. CPython GIL과 asyncio 이벤트 루프·구조적 동시성 | [`2.4` 실행 컨텍스트 격리 전파 (contextvars.ContextVar)](web/python-fastapi.md#contextvars-isolation-in-asyncio) | `#contextvars-isolation-in-asyncio` | `contextvars`, `ContextVar` |
| 구획 2. CPython GIL과 asyncio 이벤트 루프·구조적 동시성 | [`2.7` 비동기 제너레이터의 조기 종료 누수와 contextlib.aclosing](web/python-fastapi.md#async-generator-leak-and-aclosing) | `#async-generator-leak-and-aclosing` | `contextlib`, `aclosing` |
| 구획 3. Pydantic v2 검증 파이프라인과 배치 직렬화 성능 | [`3.0` [Bridge 2] 멘탈 모델 브리지: Zod 스키마 → Pydantic v2(pydantic-core)](web/python-fastapi.md#pydantic-v2-rust-core-vs-zod) | `#pydantic-v2-rust-core-vs-zod` | `Zod`, `Pydantic`, `v2`, `pydantic-core` |
| 구획 3. Pydantic v2 검증 파이프라인과 배치 직렬화 성능 | [`3.3` 입력 경계 무결성: 기본 lax 강제 변환의 함정과 strict=True](web/python-fastapi.md#pydantic-lax-coercion-vs-strict-mode) | `#pydantic-lax-coercion-vs-strict-mode` | `lax`, `strict`, `True` |
| 구획 3. Pydantic v2 검증 파이프라인과 배치 직렬화 성능 | [`3.6` 다형성 O(1) 디스패치: 일반 Union의 트랩과 Discriminated Union](web/python-fastapi.md#pydantic-discriminated-union-dispatch) | `#pydantic-discriminated-union-dispatch` | `Discriminated`, `Union` |
| 구획 3. Pydantic v2 검증 파이프라인과 배치 직렬화 성능 | [`3.9` 검증 파이프라인 실행 순서와 모델 설정 (model_validator & ConfigDict)](web/python-fastapi.md#pydantic-model-validator-and-configdict) | `#pydantic-model-validator-and-configdict` | `model_validator`, `ConfigDict` |
| 구획 3. Pydantic v2 검증 파이프라인과 배치 직렬화 성능 | [`4.2` 대량 배치 처리와 TypeAdapter 모듈 레벨 캐싱](web/python-fastapi.md#pydantic-batch-typeadapter-caching) | `#pydantic-batch-typeadapter-caching` | `TypeAdapter` |
| 구획 4. SQLAlchemy 2.0 비동기 ORM(greenlet)과 연관 로딩 | [`4.5` [Bridge 3] 멘탈 모델 브리지: Prisma/TypeORM → SQLAlchemy 2.0](web/python-fastapi.md#sqlalchemy-2-uow-and-greenlet-bridge) | `#sqlalchemy-2-uow-and-greenlet-bridge` | `Prisma/TypeORM`, `SQLAlchemy` |
| 구획 4. SQLAlchemy 2.0 비동기 ORM(greenlet)과 연관 로딩 | [`4.8` SQLAlchemy 2.0 기반 모델: 선언형 매핑, Unit of Work, greenlet 브리지](web/python-fastapi.md#sqlalchemy-declarative-mapping-and-uow) | `#sqlalchemy-declarative-mapping-and-uow` | `SQLAlchemy`, `Unit`, `of`, `Work`, `greenlet` |
| 구획 4. SQLAlchemy 2.0 비동기 ORM(greenlet)과 연관 로딩 | [`5.1` MissingGreenlet 예외 원인과 해결 3원칙](web/python-fastapi.md#missing-greenlet-causes-and-rules) | `#missing-greenlet-causes-and-rules` | `MissingGreenlet` |
| 구획 4. SQLAlchemy 2.0 비동기 ORM(greenlet)과 연관 로딩 | [`5.4` AsyncSession 동시 공유 금지와 태스크별 세션 격리](web/python-fastapi.md#async-session-per-task-isolation) | `#async-session-per-task-isolation` | `AsyncSession` |
| 구획 4. SQLAlchemy 2.0 비동기 ORM(greenlet)과 연관 로딩 | [`5.7` 1:N 연관 로딩 전략: selectinload vs joinedload](web/python-fastapi.md#sqlalchemy-selectinload-vs-joinedload) | `#sqlalchemy-selectinload-vs-joinedload` | `selectinload`, `vs`, `joinedload` |
| 구획 5. 비동기 트랜잭션·행 잠금과 Alembic 무중단 스키마 진화 | [`6.0` [Bridge 4] 멘탈 모델 브리지: Prisma/Knex → SQLAlchemy 트랜잭션 & Alembic](web/python-fastapi.md#sqlalchemy-transactions-and-alembic-bridge) | `#sqlalchemy-transactions-and-alembic-bridge` | `Prisma/Knex`, `SQLAlchemy`, `Alembic` |
| 구획 5. 비동기 트랜잭션·행 잠금과 Alembic 무중단 스키마 진화 | [`6.3` 비동기 트랜잭션 경계(`session.begin`)와 행 잠금(`with_for_update`)](web/python-fastapi.md#session-begin-and-with-for-update) | `#session-begin-and-with-for-update` | `session.begin`, `with_for_update` |
| 구획 5. 비동기 트랜잭션·행 잠금과 Alembic 무중단 스키마 진화 | [`6.6` Alembic 비동기 실행 브리지(`run_sync`)와 메타데이터 임포트 함정](web/python-fastapi.md#alembic-async-run-sync-and-metadata) | `#alembic-async-run-sync-and-metadata` | `run_sync`, `Alembic` |
| 구획 5. 비동기 트랜잭션·행 잠금과 Alembic 무중단 스키마 진화 | [`6.9` `autogenerate` 맹점과 무중단 Expand-Contract 마이그레이션](web/python-fastapi.md#autogenerate-blindspots-and-expand-contract) | `#autogenerate-blindspots-and-expand-contract` | `autogenerate`, `Expand-Contract` |
| 구획 6. ASGI 서버 모델, FastAPI 실행 경로와 수명주기·DI | [`7.2` [Bridge 5] 멘탈 모델 브리지: Node HTTP / NestJS → ASGI / FastAPI](web/python-fastapi.md#asgi-fastapi-vs-node-http-nestjs) | `#asgi-fastapi-vs-node-http-nestjs` | `Node`, `HTTP`, `NestJS`, `ASGI`, `FastAPI` |
| 구획 6. ASGI 서버 모델, FastAPI 실행 경로와 수명주기·DI | [`7.4` ASGI 3-튜플 인터페이스와 Uvicorn 멀티 워커 아키텍처](web/python-fastapi.md#asgi-3-tuple-and-uvicorn-workers) | `#asgi-3-tuple-and-uvicorn-workers` | `ASGI`, `Uvicorn` |
| 구획 6. ASGI 서버 모델, FastAPI 실행 경로와 수명주기·DI | [`7.7` `async def` vs `def` 실행 경로 분기와 AnyIO 40-스레드풀 경계](web/python-fastapi.md#async-def-vs-def-anyio-threadpool) | `#async-def-vs-def-anyio-threadpool` | `async def`, `def`, `vs`, `AnyIO` |
| 구획 6. ASGI 서버 모델, FastAPI 실행 경로와 수명주기·DI | [`8.0` 애플리케이션 수명주기(`lifespan`): 리소스 초기화와 역순 드레이닝](web/python-fastapi.md#fastapi-lifespan-init-and-drain) | `#fastapi-lifespan-init-and-drain` | `lifespan` |
| 구획 6. ASGI 서버 모델, FastAPI 실행 경로와 수명주기·DI | [`8.2` 요청 수명주기(`Depends` `yield`): 종료 타이밍(`scope`), 예외 전파, 캐싱](web/python-fastapi.md#depends-yield-scope-and-exception-flow) | `#depends-yield-scope-and-exception-flow` | `Depends`, `yield`, `scope` |
| 구획 7. 실시간 SSE 스트리밍, 비동기 브로커와 프로덕션 프로브 | [`8.4` [Bridge 6] 멘탈 모델 브리지: 실시간 취소 전파 · 브로커 분리 · 프로브](web/python-fastapi.md#sse-cancellation-broker-and-probes) | `#sse-cancellation-broker-and-probes` | — |
| 구획 7. 실시간 SSE 스트리밍, 비동기 브로커와 프로덕션 프로브 | [`8.6` 실시간 SSE 스트리밍과 클라이언트 이탈 시 업스트림 취소 전파](web/python-fastapi.md#sse-streaming-and-client-disconnect) | `#sse-streaming-and-client-disconnect` | `SSE` |
| 구획 7. 실시간 SSE 스트리밍, 비동기 브로커와 프로덕션 프로브 | [`8.8` 인메모리 BackgroundTasks의 한계와 비동기 브로커(FastStream) 분리](web/python-fastapi.md#background-tasks-vs-faststream-broker) | `#background-tasks-vs-faststream-broker` | `FastStream` |
| 구획 7. 실시간 SSE 스트리밍, 비동기 브로커와 프로덕션 프로브 | [`9.0` 프로덕션 관측·제어 프로브 3종 분리 (/healthz, /readyz, /metrics)](web/python-fastapi.md#healthz-readyz-metrics-probes) | `#healthz-readyz-metrics-probes` | `healthz`, `readyz`, `metrics` |
| 구획 8. pytest-asyncio 비동기 통합 테스트와 상태 완전 격리 | [`9.2` [Bridge 7] 멘탈 모델 브리지: Jest/Supertest → pytest-asyncio / httpx](web/python-fastapi.md#pytest-asyncio-httpx-vs-supertest) | `#pytest-asyncio-httpx-vs-supertest` | `Jest/Supertest`, `pytest-asyncio`, `httpx` |
| 구획 8. pytest-asyncio 비동기 통합 테스트와 상태 완전 격리 | [`9.4` pytest Fixture 실행 모델: 시그니처 주입, yield Teardown, 스코프 계층](web/python-fastapi.md#pytest-fixture-yield-and-scopes) | `#pytest-fixture-yield-and-scopes` | `pytest`, `Fixture`, `yield`, `Teardown` |
| 구획 8. pytest-asyncio 비동기 통합 테스트와 상태 완전 격리 | [`9.6` 이벤트 루프 스코프 불일치(Future attached to a different loop)와 정렬 전략](web/python-fastapi.md#event-loop-scope-mismatch-alignment) | `#event-loop-scope-mismatch-alignment` | `Future`, `attached`, `to`, `different`, `loop` |
| 구획 8. pytest-asyncio 비동기 통합 테스트와 상태 완전 격리 | [`9.8` app.dependency_overrides 메커니즘과 테스트 간 오염 차단 규율](web/python-fastapi.md#dependency-overrides-isolation) | `#dependency-overrides-isolation` | `app`, `dependency_overrides` |
| 구획 8. pytest-asyncio 비동기 통합 테스트와 상태 완전 격리 | [`10.0` 완결 아키텍처: 인메모리 ASGITransport와 create_savepoint 롤백 격리](web/python-fastapi.md#asgi-transport-and-savepoint-rollback) | `#asgi-transport-and-savepoint-rollback` | `create_savepoint` |

## [React / Next.js 인터뷰·실무 가이드북](web/react-nextjs.md)

- **분류:** Web · Frontend · **적용 언어:** `TypeScript · TSX · React · Next.js`

| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- | :--- |
| 구획 1. 브라우저 런타임 기저: 객체 트리, 이벤트, 프레임 파이프라인 | [`0.0` 가변 객체 트리 DOM과 브라우저 렌더링 파이프라인 (Layout · Paint · CLS/INP)](web/react-nextjs.md#dom-rendering-pipeline-cls-inp) | `#dom-rendering-pipeline-cls-inp` | `Layout`, `Paint`, `CLS/INP` |
| 구획 1. 브라우저 런타임 기저: 객체 트리, 이벤트, 프레임 파이프라인 | [`0.2` 네이티브 DOM 이벤트 3단계 전파와 접근성 트리 (WAI-ARIA)](web/react-nextjs.md#native-dom-events-and-wai-aria) | `#native-dom-events-and-wai-aria` | `DOM`, `WAI-ARIA` |
| 구획 1. 브라우저 런타임 기저: 객체 트리, 이벤트, 프레임 파이프라인 | [`0.3` 16.6ms 프레임 예산과 이벤트 루프 (`Microtask` vs `MessageChannel`)](web/react-nextjs.md#frame-budget-microtask-vs-messagechannel) | `#frame-budget-microtask-vs-messagechannel` | `Microtask`, `MessageChannel`, `vs` |
| 구획 1. 브라우저 런타임 기저: 객체 트리, 이벤트, 프레임 파이프라인 | [`0.4` 렉시컬 스냅샷(Closure)과 `Object.is` 참조 동일성](web/react-nextjs.md#lexical-snapshot-and-object-is) | `#lexical-snapshot-and-object-is` | `Object.is`, `Closure` |
| 구획 2. 선언적 React 프리미티브와 Stack Reconciler의 한계 | [`1.1` 명령형 DOM의 한계와 선언적 UI 값 객체 (`JSX` → `ReactElement`)](web/react-nextjs.md#declarative-jsx-and-react-element) | `#declarative-jsx-and-react-element` | `JSX`, `ReactElement`, `UI` |
| 구획 2. 선언적 React 프리미티브와 Stack Reconciler의 한계 | [`1.2` 컴포넌트 함수, 읽기 전용 `Props`·`children` 합성, 마운트 생명주기](web/react-nextjs.md#readonly-props-children-and-mount) | `#readonly-props-children-and-mount` | `Props`, `children` |
| 구획 2. 선언적 React 프리미티브와 Stack Reconciler의 한계 | [`1.3` `useState` 표면 계약과 제어(Controlled) vs 비제어(Uncontrolled) 입력](web/react-nextjs.md#usestate-controlled-vs-uncontrolled) | `#usestate-controlled-vs-uncontrolled` | `useState`, `Controlled`, `vs`, `Uncontrolled` |
| 구획 2. 선언적 React 프리미티브와 Stack Reconciler의 한계 | [`1.4` 일회용 설명서(`ReactElement`)의 한계와 구형 Stack Reconciler의 병목](web/react-nextjs.md#stack-reconciler-bottleneck) | `#stack-reconciler-bottleneck` | `ReactElement`, `Stack` |
| 구획 3. Fiber 아키텍처, 재조정(Reconciliation), 동시성 스케줄링 | [`2.1` Fiber 연결 리스트(`child` / `sibling` / `return`) WorkLoop와 Double Buffering](web/react-nextjs.md#fiber-linked-list-and-double-buffering) | `#fiber-linked-list-and-double-buffering` | `child`, `sibling`, `return`, `Fiber`, `Double`, `Buffering` |
| 구획 3. Fiber 아키텍처, 재조정(Reconciliation), 동시성 스케줄링 | [`2.2` O(n) 휴리스틱 Diffing 2원칙과 동적 리스트 `key={index}` 상태 오염](web/react-nextjs.md#reconciliation-heuristics-and-key-index) | `#reconciliation-heuristics-and-key-index` | `key={index}`, `Diffing` |
| 구획 3. Fiber 아키텍처, 재조정(Reconciliation), 동시성 스케줄링 | [`2.3` 중단 가능한 순수 Render Phase(`flags` 수집)와 동기 Commit Phase(3단계 DOM 반영)](web/react-nextjs.md#render-phase-flags-vs-commit-phase) | `#render-phase-flags-vs-commit-phase` | `flags`, `Render`, `Phase`, `Commit`, `DOM` |
| 구획 3. Fiber 아키텍처, 재조정(Reconciliation), 동시성 스케줄링 | [`2.4` `useTransition` 표면 계약과 31비트 `Lane` · `Scheduler` Time Slicing](web/react-nextjs.md#usetransition-lanes-and-time-slicing) | `#usetransition-lanes-and-time-slicing` | `useTransition`, `Lane`, `Scheduler`, `Time`, `Slicing` |
| 구획 4. 렌더별 스코프 격리, Hooks 연결 리스트, 부수 효과 타이밍 | [`3.1` 선행 프리미티브 표면 계약: 렌더별 스코프와 `useRef` · `useEffect`](web/react-nextjs.md#render-scope-useref-and-useeffect) | `#render-scope-useref-and-useeffect` | `useRef`, `useEffect` |
| 구획 4. 렌더별 스코프 격리, Hooks 연결 리스트, 부수 효과 타이밍 | [`3.2` `Fiber.memoizedState` 단방향 연결 리스트와 Hooks 호출 불변식](web/react-nextjs.md#hooks-memoized-state-linked-list) | `#hooks-memoized-state-linked-list` | `Fiber.memoizedState`, `Hooks` |
| 구획 4. 렌더별 스코프 격리, Hooks 연결 리스트, 부수 효과 타이밍 | [`3.3` Stale Closure 발생 원리와 함수형 업데이터 · `useRef` 최신 참조 패턴](web/react-nextjs.md#stale-closure-functional-updater-ref) | `#stale-closure-functional-updater-ref` | `useRef`, `Stale`, `Closure` |
| 구획 4. 렌더별 스코프 격리, Hooks 연결 리스트, 부수 효과 타이밍 | [`3.4` `useLayoutEffect` vs `useEffect`: 페인트 전후 타이밍과 시각적 깜빡임(CLS) 제어](web/react-nextjs.md#uselayouteffect-vs-useeffect-cls) | `#uselayouteffect-vs-useeffect-cls` | `useLayoutEffect`, `useEffect`, `vs`, `CLS` |
| 구획 5. 입력부터 렌더링 건너뛰기(Bailout)와 외부 상태 연결까지의 불변식 | [`4.1` React 17+ 루트 컨테이너 `SyntheticEvent` 위임과 네이티브 리스너 실행 순서 방어](web/react-nextjs.md#synthetic-event-root-delegation) | `#synthetic-event-root-delegation` | `SyntheticEvent`, `React` |
| 구획 5. 입력부터 렌더링 건너뛰기(Bailout)와 외부 상태 연결까지의 불변식 | [`4.2` React 18 Automatic Batching(`flushSync`)과 메모이제이션 손익분기점](web/react-nextjs.md#automatic-batching-flushsync-and-memo) | `#automatic-batching-flushsync-and-memo` | `flushSync`, `React`, `Automatic`, `Batching` |
| 구획 5. 입력부터 렌더링 건너뛰기(Bailout)와 외부 상태 연결까지의 불변식 | [`4.3` 브리지: Fiber Bailout(리렌더링 건너뛰기) 성립 3조건 + 1분기와 `children` 슬롯 원리](web/react-nextjs.md#fiber-bailout-conditions-and-children-slot) | `#fiber-bailout-conditions-and-children-slot` | `children`, `Fiber`, `Bailout` |
| 구획 5. 입력부터 렌더링 건너뛰기(Bailout)와 외부 상태 연결까지의 불변식 | [`4.4` `Context` 표면 계약, `propagateContextChange` 관통 원리, 상태·디스패치 분할 패턴](web/react-nextjs.md#context-propagation-and-state-dispatch-split) | `#context-propagation-and-state-dispatch-split` | `Context`, `propagateContextChange` |
| 구획 5. 입력부터 렌더링 건너뛰기(Bailout)와 외부 상태 연결까지의 불변식 | [`4.5` 동시성 Tearing과 `useSyncExternalStore` 스냅샷 Bailout · `aria-current` 분리](web/react-nextjs.md#concurrent-tearing-usesyncexternalstore) | `#concurrent-tearing-usesyncexternalstore` | `useSyncExternalStore`, `aria-current`, `Bailout` |
| 구획 6. 비동기 렌더링과 장애 격리 경계 (`Suspense` · `Offscreen` · `ErrorBoundary`) | [`5.1` 비동기 페칭 패러다임과 `Suspense` Promise 포착 · `ErrorBoundary` 격리](web/react-nextjs.md#suspense-promise-capture-and-error-boundary) | `#suspense-promise-capture-and-error-boundary` | `Suspense`, `ErrorBoundary`, `Promise` |
| 구획 6. 비동기 렌더링과 장애 격리 경계 (`Suspense` · `Offscreen` · `ErrorBoundary`) | [`5.2` `Suspense` Primary(`Offscreen`)와 Fallback의 언마운트 비대칭성 및 최소 노출 게이트](web/react-nextjs.md#suspense-offscreen-asymmetry-and-delay-gate) | `#suspense-offscreen-asymmetry-and-delay-gate` | `Suspense`, `Offscreen`, `Primary` |
| 구획 7. 서버와 클라이언트의 접합: Streaming SSR과 Selective Hydration | [`6.1` CSR vs SSR의 한계, Streaming SSR(Selective Hydration), Hydration Mismatch 방어](web/react-nextjs.md#streaming-ssr-selective-hydration-mismatch) | `#streaming-ssr-selective-hydration-mismatch` | `CSR`, `vs`, `Streaming`, `SSR`, `Selective`, `Hydration` |
| 구획 7. 서버와 클라이언트의 접합: Streaming SSR과 Selective Hydration | [`6.2` Selective Hydration과 비동기 영속 캐시 복원(`isRestoring`) 충돌 가드](web/react-nextjs.md#selective-hydration-and-isrestoring-guard) | `#selective-hydration-and-isrestoring-guard` | `isRestoring`, `Selective` |
| 구획 8. 서버 전용 실행 계층과 풀스택 웹 경계 엔지니어링 | [`7.1` SSR vs RSC 아키텍처 분리와 Flight 직렬화 경계 · `children` 슬롯 합성](web/react-nextjs.md#ssr-vs-rsc-flight-serialization-boundary) | `#ssr-vs-rsc-flight-serialization-boundary` | `children`, `SSR`, `vs`, `RSC`, `Flight` |
| 구획 8. 서버 전용 실행 계층과 풀스택 웹 경계 엔지니어링 | [`7.2` 요청 내 중복 제거(`React.cache`) vs 교차 요청 태그 캐시(`cacheTag`)와 에러 캐시 오염 방지](web/react-nextjs.md#react-cache-vs-cachetag-and-error-cache) | `#react-cache-vs-cachetag-and-error-cache` | `React.cache`, `cacheTag`, `vs` |
| 구획 8. 서버 전용 실행 계층과 풀스택 웹 경계 엔지니어링 | [`7.3` `"use server"` Server Action 보안 위협 모델과 점진적 향상 (`303 See Other`)](web/react-nextjs.md#server-actions-security-and-303-redirect) | `#server-actions-security-and-303-redirect` | `"use server"`, `303 See Other`, `Server`, `Action` |
| 구획 8. 서버 전용 실행 계층과 풀스택 웹 경계 엔지니어링 | [`7.4` SSR 검색엔진 규약(Soft 404 · `noindex` · `canonical`)과 JSON-LD Stored XSS 차단](web/react-nextjs.md#ssr-seo-soft-404-canonical-jsonld-xss) | `#ssr-seo-soft-404-canonical-jsonld-xss` | `noindex`, `canonical`, `SSR`, `Soft`, `JSON-LD`, `Stored` |
| 구획 9. 프론트엔드 시스템 설계 프레임워크(RADIO)와 상태 책임 분리 | [`8.1` UI State vs Server State 분리와 RADIO 프레임워크 5단계 설계 표준](web/react-nextjs.md#ui-vs-server-state-and-radio-framework) | `#ui-vs-server-state-and-radio-framework` | `UI`, `State`, `vs`, `Server`, `RADIO` |
| 구획 10. 비동기 네트워크 제어와 클라이언트 캐시 · 자동완성 엔지니어링 | [`9.1` 명령형 `mutate`와 선언형 `dedupingInterval` 통합 (`seq` 단조 카운터 + `populatedAt` 벽시계)](web/react-nextjs.md#swr-mutate-and-deduping-interval-seq) | `#swr-mutate-and-deduping-interval-seq` | `mutate`, `dedupingInterval`, `seq`, `populatedAt` |
| 구획 10. 비동기 네트워크 제어와 클라이언트 캐시 · 자동완성 엔지니어링 | [`9.2` 검색 Autocomplete(자동완성) 실전 설계: Debounce, `AbortController`, LRU 캐시, `combobox` ARIA](web/react-nextjs.md#autocomplete-debounce-abort-lru-combobox) | `#autocomplete-debounce-abort-lru-combobox` | `AbortController`, `combobox`, `Autocomplete`, `Debounce`, `LRU`, `ARIA` |
| 구획 11. 대용량 실시간 피드 정규화와 가상 스크롤(Virtualization) | [`9.7` 클라이언트 상태 정규화(`byId` / `allIds`)와 `IntersectionObserver` Cursor Pagination](web/react-nextjs.md#normalized-feed-and-cursor-pagination) | `#normalized-feed-and-cursor-pagination` | `byId`, `allIds`, `IntersectionObserver`, `Cursor`, `Pagination` |
| 구획 11. 대용량 실시간 피드 정규화와 가상 스크롤(Virtualization) | [`10.0` 대용량 리스트 Virtualization(가상 스크롤) 원리와 가변 높이 이진 탐색](web/react-nextjs.md#list-virtualization-and-binary-search) | `#list-virtualization-and-binary-search` | `Virtualization` |

## 실습 트랙 (`practice/ts/`)

### [TypeScript — 핵심 자료구조, O(1) LRU/TTL 캐시 및 비동기 동시성 제어](practice/ts/00-core-data-structures.md)

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시작하기](practice/ts/00-core-data-structures.md#ch0-getting-started) | `#ch0-getting-started` | — |
| [1장. 기본 컬렉션, 스택, 구간](practice/ts/00-core-data-structures.md#ch1-collections-stack-intervals) | `#ch1-collections-stack-intervals` | — |
| [2장. 이분 탐색, 불변성, QA](practice/ts/00-core-data-structures.md#ch2-binary-search-immutability-qa) | `#ch2-binary-search-immutability-qa` | `QA` |
| [3장. 캐시: LRU와 TTL](practice/ts/00-core-data-structures.md#ch3-lru-and-ttl-cache) | `#ch3-lru-and-ttl-cache` | `TTL` |
| [4장. 비동기와 동시성 제어](practice/ts/00-core-data-structures.md#ch4-async-concurrency-control) | `#ch4-async-concurrency-control` | — |
| [5장. 트리와 객체 순회](practice/ts/00-core-data-structures.md#ch5-trees-and-object-traversal) | `#ch5-trees-and-object-traversal` | — |
| [6장. 환경별 변주: 같은 원칙, 다른 환경](practice/ts/00-core-data-structures.md#ch6-environment-variations) | `#ch6-environment-variations` | — |

### [TypeScript (NestJS) — RESTful API 설계, 런타임 입력 검증 및 표준 에러 규격화](practice/ts/01-rest-api-and-validation.md)

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시작하기](practice/ts/01-rest-api-and-validation.md#ch0-getting-started) | `#ch0-getting-started` | — |
| [1장. 원형: 프레임워크 없이 검증하기](practice/ts/01-rest-api-and-validation.md#ch1-frameworkless-validation) | `#ch1-frameworkless-validation` | — |
| [2장. NestJS 상품 API: DTO 검증과 SQLite 영속 계층](practice/ts/01-rest-api-and-validation.md#ch2-nestjs-product-api-dto-sqlite) | `#ch2-nestjs-product-api-dto-sqlite` | `NestJS`, `API`, `DTO`, `SQLite` |
| [3장. 전역 생명주기와 Problem Details 에러 계약](practice/ts/01-rest-api-and-validation.md#ch3-global-lifecycle-problem-details) | `#ch3-global-lifecycle-problem-details` | `Problem`, `Details` |
| [4장. 외부 LLM 응답과 페이지네이션 경계](practice/ts/01-rest-api-and-validation.md#ch4-external-llm-and-pagination) | `#ch4-external-llm-and-pagination` | `LLM` |
| [5장. 환경별 변주: 같은 검증 원칙, 다른 환경](practice/ts/01-rest-api-and-validation.md#ch5-environment-variations) | `#ch5-environment-variations` | — |

### [TypeScript (NestJS · SQL) — RDBMS 쿼리 최적화, N+1 배치 로딩 및 복합 커서 페이지네이션](practice/ts/02-rdbms-query-and-pagination.md)

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시작하기](practice/ts/02-rdbms-query-and-pagination.md#ch0-getting-started) | `#ch0-getting-started` | — |
| [1장. 원형: 프레임워크 없이 배치 조립과 커서 만들기](practice/ts/02-rdbms-query-and-pagination.md#ch1-frameworkless-batch-and-cursor) | `#ch1-frameworkless-batch-and-cursor` | — |
| [2장. 부모-자식 로딩: N+1, Eager JOIN, `WHERE IN` 배치](practice/ts/02-rdbms-query-and-pagination.md#ch2-parent-child-n-plus-one-batching) | `#ch2-parent-child-n-plus-one-batching` | `WHERE IN`, `N+1`, `Eager`, `JOIN` |
| [3장. 복합 Keyset 커서 페이지네이션](practice/ts/02-rdbms-query-and-pagination.md#ch3-composite-keyset-pagination) | `#ch3-composite-keyset-pagination` | `Keyset` |
| [4장. SARGable 월별 리포트와 오프셋 경계](practice/ts/02-rdbms-query-and-pagination.md#ch4-sargable-reports-and-offset-limits) | `#ch4-sargable-reports-and-offset-limits` | `SARGable` |
| [5장. 환경별 변주: 같은 원칙, 다른 환경](practice/ts/02-rdbms-query-and-pagination.md#ch5-environment-variations) | `#ch5-environment-variations` | — |

### [TypeScript (NestJS · PostgreSQL) — 동시성 제어, 멱등 주문 파이프라인 및 장애 격리](practice/ts/03-concurrency-and-idempotency.md)

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시작하기](practice/ts/03-concurrency-and-idempotency.md#ch0-getting-started) | `#ch0-getting-started` | — |
| [1장. 원형: 프레임워크 없이 만드는 동시 주문 파이프라인](practice/ts/03-concurrency-and-idempotency.md#ch1-frameworkless-concurrent-orders) | `#ch1-frameworkless-concurrent-orders` | — |
| [2장. 단건 재고 차감과 조건부 UPDATE](practice/ts/03-concurrency-and-idempotency.md#ch2-conditional-update-stock-deduction) | `#ch2-conditional-update-stock-deduction` | `UPDATE` |
| [3장. 멱등키 선점과 P2002 재생](practice/ts/03-concurrency-and-idempotency.md#ch3-idempotency-key-and-p2002-replay) | `#ch3-idempotency-key-and-p2002-replay` | `P2002` |
| [4장. 번들 주문의 오름차순 FOR UPDATE와 주문 취소](practice/ts/03-concurrency-and-idempotency.md#ch4-ordered-for-update-bundle-cancel) | `#ch4-ordered-for-update-bundle-cancel` | `FOR` |
| [5장. 외부 결제 연동 장애 격리](practice/ts/03-concurrency-and-idempotency.md#ch5-payment-gateway-fault-isolation) | `#ch5-payment-gateway-fault-isolation` | — |
| [6장. 낙관적 락과 일회용 코드와 세션 풀 정화](practice/ts/03-concurrency-and-idempotency.md#ch6-optimistic-lock-tokens-and-sessions) | `#ch6-optimistic-lock-tokens-and-sessions` | — |
| [7장. 환경별 변주: 같은 원칙, 다른 환경](practice/ts/03-concurrency-and-idempotency.md#ch7-environment-variations) | `#ch7-environment-variations` | — |

### [TypeScript (NestJS · PostgreSQL · Node.js) — 비동기 이벤트(Outbox·SSE), 캐시 스탬피드 방어 및 회복탄력성](practice/ts/04-async-outbox-cache-and-realtime.md)

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시작하기](practice/ts/04-async-outbox-cache-and-realtime.md#ch0-getting-started) | `#ch0-getting-started` | — |
| [1장. 조감도와 세 가지 원형](practice/ts/04-async-outbox-cache-and-realtime.md#ch1-overview-and-three-primitives) | `#ch1-overview-and-three-primitives` | — |
| [2장. 워커 풀과 재시도](practice/ts/04-async-outbox-cache-and-realtime.md#ch2-worker-pool-and-retry) | `#ch2-worker-pool-and-retry` | — |
| [3장. 캐시 스탬피드 방어](practice/ts/04-async-outbox-cache-and-realtime.md#ch3-cache-stampede-defense) | `#ch3-cache-stampede-defense` | — |
| [4장. 슬라이딩 윈도우 레이트 리미터와 프록시 가드](practice/ts/04-async-outbox-cache-and-realtime.md#ch4-sliding-window-rate-limiter) | `#ch4-sliding-window-rate-limiter` | — |
| [5장. Transactional Outbox](practice/ts/04-async-outbox-cache-and-realtime.md#ch5-transactional-outbox) | `#ch5-transactional-outbox` | `Transactional`, `Outbox` |
| [6장. 웹훅 서명 검증과 중복 제거](practice/ts/04-async-outbox-cache-and-realtime.md#ch6-webhook-hmac-and-deduplication) | `#ch6-webhook-hmac-and-deduplication` | — |
| [7장. SSE 재연결과 리플레이](practice/ts/04-async-outbox-cache-and-realtime.md#ch7-sse-reconnect-and-replay) | `#ch7-sse-reconnect-and-replay` | `SSE` |
| [8장. 환경별 변주: 같은 원형, 다른 저장소](practice/ts/04-async-outbox-cache-and-realtime.md#ch8-environment-variations) | `#ch8-environment-variations` | — |

### [TypeScript (React 19 · Web Fetch) — 비동기 데이터 페칭, 동시 401 토큰 갱신, SWR 캐시 및 경합 제어](practice/ts/05-async-fetching-swr-and-race.md)

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시작하기](practice/ts/05-async-fetching-swr-and-race.md#ch0-getting-started) | `#ch0-getting-started` | — |
| [1장. 공고 문구와 코드 실체 번역](practice/ts/05-async-fetching-swr-and-race.md#ch1-requirements-to-code) | `#ch1-requirements-to-code` | — |
| [2장. 경합 제어의 원형](practice/ts/05-async-fetching-swr-and-race.md#ch2-race-control-primitives) | `#ch2-race-control-primitives` | — |
| [3장. SPA 인증 클라이언트와 SWR 캐시](practice/ts/05-async-fetching-swr-and-race.md#ch3-spa-auth-client-and-swr-cache) | `#ch3-spa-auth-client-and-swr-cache` | `SPA`, `SWR` |
| [4장. 자동완성, 무한 스크롤, 낙관적 토글](practice/ts/05-async-fetching-swr-and-race.md#ch4-autocomplete-infinite-scroll-optimistic) | `#ch4-autocomplete-infinite-scroll-optimistic` | — |
| [5장. 브라우저 확장 브릿지의 차등 TTL과 쓰기 큐](practice/ts/05-async-fetching-swr-and-race.md#ch5-extension-bridge-ttl-write-queue) | `#ch5-extension-bridge-ttl-write-queue` | — |
| [6장. 환경별 변주](practice/ts/05-async-fetching-swr-and-race.md#ch6-environment-variations) | `#ch6-environment-variations` | — |
| [7장. 종합 실습](practice/ts/05-async-fetching-swr-and-race.md#ch7-capstone-practice) | `#ch7-capstone-practice` | — |
| [8장. 면접 꼬리질문](practice/ts/05-async-fetching-swr-and-race.md#ch8-interview-followups) | `#ch8-interview-followups` | — |
| [9장. 선택 치트시트](practice/ts/05-async-fetching-swr-and-race.md#ch9-quick-cheatsheet) | `#ch9-quick-cheatsheet` | — |

### [TypeScript (Next.js · React 19) — SSR 렌더링 경계, 서버 캐시 무효화 및 테크니컬 SEO](practice/ts/06-ssr-cache-and-seo.md)

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시작하기](practice/ts/06-ssr-cache-and-seo.md#ch0-getting-started) | `#ch0-getting-started` | — |
| [1장. 전체 흐름과 원형](practice/ts/06-ssr-cache-and-seo.md#ch1-flow-and-primitives) | `#ch1-flow-and-primitives` | — |
| [2장. 데이터 계층과 서버 캐시](practice/ts/06-ssr-cache-and-seo.md#ch2-data-layer-and-server-cache) | `#ch2-data-layer-and-server-cache` | — |
| [3장. Server Action과 폼](practice/ts/06-ssr-cache-and-seo.md#ch3-server-actions-and-forms) | `#ch3-server-actions-and-forms` | `Server` |
| [4장. 상세 조회와 HTTP 404](practice/ts/06-ssr-cache-and-seo.md#ch4-detail-routes-and-http-404) | `#ch4-detail-routes-and-http-404` | `HTTP` |
| [5장. 테크니컬 SEO](practice/ts/06-ssr-cache-and-seo.md#ch5-technical-seo) | `#ch5-technical-seo` | `SEO` |
| [6장. 하이드레이션과 직렬화 경계](practice/ts/06-ssr-cache-and-seo.md#ch6-hydration-and-serialization-boundary) | `#ch6-hydration-and-serialization-boundary` | — |
| [7장. 실브라우저 통합 검증](practice/ts/06-ssr-cache-and-seo.md#ch7-real-browser-verification) | `#ch7-real-browser-verification` | — |
| [8장. 종합 실습](practice/ts/06-ssr-cache-and-seo.md#ch8-capstone-practice) | `#ch8-capstone-practice` | — |
| [9장. 면접 꼬리질문](practice/ts/06-ssr-cache-and-seo.md#ch9-interview-followups) | `#ch9-interview-followups` | — |
| [10장. 선택 치트시트](practice/ts/06-ssr-cache-and-seo.md#ch10-quick-cheatsheet) | `#ch10-quick-cheatsheet` | — |

### [TypeScript (Node.js · Web Crypto) — OWASP 웹 보안 방어선(SSRF·경로 이탈·CSRF·CSP·상수 시간 서명)](practice/ts/07-security-owasp-and-web-defense.md)

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시작하기](practice/ts/07-security-owasp-and-web-defense.md#ch0-getting-started) | `#ch0-getting-started` | — |
| [1장. 신뢰 경계와 네 가지 방어 규칙](practice/ts/07-security-owasp-and-web-defense.md#ch1-trust-boundaries-and-rules) | `#ch1-trust-boundaries-and-rules` | — |
| [2장. SSRF: 아웃바운드 URL 검증](practice/ts/07-security-owasp-and-web-defense.md#ch2-ssrf-outbound-url-validation) | `#ch2-ssrf-outbound-url-validation` | `SSRF`, `URL` |
| [3장. 업로드 디렉터리 경로 격리](practice/ts/07-security-owasp-and-web-defense.md#ch3-upload-directory-path-isolation) | `#ch3-upload-directory-path-isolation` | — |
| [4장. CSRF: Fetch Metadata, Origin, 세션 바인딩 토큰](practice/ts/07-security-owasp-and-web-defense.md#ch4-csrf-fetch-metadata-origin-token) | `#ch4-csrf-fetch-metadata-origin-token` | `CSRF`, `Fetch`, `Metadata`, `Origin` |
| [5장. 업로드 위장, CSP 해시, 일회용 OAuth 코드](practice/ts/07-security-owasp-and-web-defense.md#ch5-upload-magic-csp-oauth-one-time-code) | `#ch5-upload-magic-csp-oauth-one-time-code` | `CSP`, `OAuth` |
| [6장. 웹훅 서명: 타임스탬프 결합과 상수 시간 비교](practice/ts/07-security-owasp-and-web-defense.md#ch6-webhook-signature-constant-time) | `#ch6-webhook-signature-constant-time` | — |
| [7장. 변이 게이트로 테스트의 빈틈 확인](practice/ts/07-security-owasp-and-web-defense.md#ch7-mutation-gate-test-audit) | `#ch7-mutation-gate-test-audit` | — |
| [8장. 환경별 변주](practice/ts/07-security-owasp-and-web-defense.md#ch8-environment-variations) | `#ch8-environment-variations` | — |

## 프로젝트 아키텍처 단권 (`projects/`)

### [node-order — 독립형 커머스 백엔드·스토어프론트·백오피스·MCP 아키텍처](projects/node-order.md)

- **분류:** Projects · Web Full-stack · **적용 언어:** `TypeScript · NestJS · Next.js · PostgreSQL · Redis`

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 전체 아키텍처와 모듈 전수 매핑](projects/node-order.md#ch0-architecture-and-module-map) | `#ch0-architecture-and-module-map` | — |
| [1장. 다중 옵션 카탈로그, ID 오름차순 비관적 잠금, 쿠폰 배분과 회원·비회원 주문 통합](projects/node-order.md#ch1-catalog-locking-and-orders) | `#ch1-catalog-locking-and-orders` | `ID` |
| [2장. 외부 PG 트랜잭션 분리, 사가 보상, 멱등키 지문 대조와 2단계 환불·웹훅 검증](projects/node-order.md#ch2-pg-isolation-idempotency-and-refunds) | `#ch2-pg-isolation-idempotency-and-refunds` | `PG` |
| [3장. Transactional Outbox 릴레이, BullMQ 메일, 단일 리더 선출, PG 일일 대사와 이행 상태 머신](projects/node-order.md#ch3-outbox-leader-reconciliation-and-fulfillment) | `#ch3-outbox-leader-reconciliation-and-fulfillment` | `Transactional`, `Outbox`, `BullMQ`, `PG` |
| [4장. RTR 재사용 감지·Single-Flight 갱신, OAuth 일회용 코드, 전 테이블 RLS와 PII 익명화](projects/node-order.md#ch4-auth-rtr-rls-and-privacy) | `#ch4-auth-rtr-rls-and-privacy` | `RTR`, `Single-Flight`, `OAuth`, `PII` |
| [5장. Redis 8종 키스페이스, 카탈로그 캐시 격리, Keyset 페이징, Trigram 검색, 리뷰·주소 폴백과 S3 매직 바이트](projects/node-order.md#ch5-cache-search-and-storage) | `#ch5-cache-search-and-storage` | `Redis`, `Keyset`, `Trigram`, `S3` |
| [6장. Next.js 16 스토어프론트·콘솔 경계, 공통 ViewModel 3종 테마와 공용 PC 배송지 격리](projects/node-order.md#ch6-console-viewmodel-themes-and-client-state) | `#ch6-console-viewmodel-themes-and-client-state` | `Next`, `js`, `ViewModel`, `PC` |
| [7장. AES-256-GCM 암호화 금고, 무과금 폴백, 사업자 체크섬, 낙관적 락과 일일 데모 초기화](projects/node-order.md#ch7-admin-vault-optimistic-lock-and-seed-reset) | `#ch7-admin-vault-optimistic-lock-and-seed-reset` | `AES-256-GCM` |
| [8장. 판매자 LLM 초안, Stateless Streamable HTTP MCP 서버와 에이전트 작업 하네스](projects/node-order.md#ch8-llm-mcp-and-agent-harness) | `#ch8-llm-mcp-and-agent-harness` | `LLM`, `Stateless`, `Streamable`, `HTTP`, `MCP` |
| [9장. 2GB EC2 Caddy Blue/Green 무중단 배포, 4단계 스키마 진화, PII 마스킹 관측성과 다중 노드 확장](projects/node-order.md#ch9-deploy-expand-contract-and-observability) | `#ch9-deploy-expand-contract-and-observability` | `EC2`, `Caddy`, `Blue/Green`, `PII` |
| [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](projects/node-order.md#appendix-subsystem-cheatsheet) | `#appendix-subsystem-cheatsheet` | — |

### [Horang — 완전 정적 오프라인 PWA와 다국어 콘텐츠 무결성·거점역 경로 탐색 엔진 아키텍처](projects/horang.md)

- **분류:** Projects · Frontend PWA · **적용 언어:** `TypeScript · Next.js · Service Worker · Cloudflare Workers`

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 전체 아키텍처와 코드베이스 전수 매핑](projects/horang.md#ch0-architecture-and-module-map) | `#ch0-architecture-and-module-map` | — |
| [1장. 완전 정적 오프라인 PWA, Service Worker 수명주기와 SHA-256 CSP](projects/horang.md#ch1-static-pwa-sw-csp) | `#ch1-static-pwa-sw-csp` | `PWA`, `Service`, `Worker`, `SHA-256`, `CSP` |
| [2장. 근거 등급(A/B/C) 검증 파이프라인과 외부 출처 드리프트 감시](projects/horang.md#ch2-claims-zod-drift-audit) | `#ch2-claims-zod-drift-audit` | `A/B/C` |
| [3장. 무라이브러리 7개 국어 정적 사전, TypeScript AST 검출과 다국어 조판·SEO](projects/horang.md#ch3-i18n-ast-typography-seo) | `#ch3-i18n-ast-typography-seo` | `TypeScript`, `AST`, `SEO` |
| [4장. 5대 거점역 환승 그래프·정적 SVG, KST 시간표 계산과 도메인 모델링](projects/horang.md#ch4-station-graph-kst-domain) | `#ch4-station-graph-kst-domain` | `SVG`, `KST` |
| [5장. `useSyncExternalStore` 히스토리 상태 머신, Portal·이분 탐색과 다크 토큰](projects/horang.md#ch5-ui-history-portal-tokens) | `#ch5-ui-history-portal-tokens` | `useSyncExternalStore`, `Portal` |
| [6장. 진짜 오프라인 E2E·접근성 게이트, 번들 예산과 무재빌드 승격 배포](projects/horang.md#ch6-offline-e2e-budget-deploy) | `#ch6-offline-e2e-budget-deploy` | `E2E` |
| [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](projects/horang.md#appendix-subsystem-cheatsheet) | `#appendix-subsystem-cheatsheet` | — |

### [medi-bridge — 네이버 지도 위 무서버 4-플랫폼 비급여 최저가 비교 브릿지 아키텍처](projects/medi-bridge.md)

- **분류:** Projects · Browser Extension · **적용 언어:** `TypeScript · Chrome MV3 · React · Shadow DOM · Workers`

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 전체 아키텍처, 의도적 범위 절삭 및 모듈 전수 매핑](projects/medi-bridge.md#ch0-architecture-and-module-map) | `#ch0-architecture-and-module-map` | — |
| [1장. 온디맨드 다중 플랫폼 병렬 수집 오케스트레이션과 캐시 오염 방지](projects/medi-bridge.md#ch1-ondemand-fanout-and-cache-isolation) | `#ch1-ondemand-fanout-and-cache-isolation` | — |
| [2장. 4종 이종 플랫폼 파서 정규화 · 지역 교차 검증 · VAT 실결제가 정렬](projects/medi-bridge.md#ch2-heterogeneous-parsers-and-vat-ranking) | `#ch2-heterogeneous-parsers-and-vat-ranking` | `VAT` |
| [3장. Chrome MV3 멀티 컨텍스트 쓰기 직렬화 · 네이버 지도 DOM 어댑터 · Shadow DOM 격리](projects/medi-bridge.md#ch3-mv3-serialization-and-shadow-dom-adapter) | `#ch3-mv3-serialization-and-shadow-dom-adapter` | `Chrome`, `MV3`, `DOM`, `Shadow` |
| [4장. 정적 쇼케이스 웹 · Cloudflare Workers 엣지 가드 · 체험 ZIP 번들 파이프라인](projects/medi-bridge.md#ch4-static-web-cf-workers-and-zip-bundle) | `#ch4-static-web-cf-workers-and-zip-bundle` | `Cloudflare`, `Workers`, `ZIP` |
| [5장. 플랫폼 파서 픽스처 회귀 검증과 워커 모킹 기반 E2E 통합 하네스](projects/medi-bridge.md#ch5-fixture-regression-and-e2e-harness) | `#ch5-fixture-regression-and-e2e-harness` | `E2E` |
| [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](projects/medi-bridge.md#appendix-subsystem-cheatsheet) | `#appendix-subsystem-cheatsheet` | — |

### [Hamkke — 장거리 커플을 위한 2인 전용 공간 격리, 다중 시간대·비행 추정 및 크로스플랫폼 컴플라이언스 아키텍처](projects/hamkke.md)

- **분류:** Projects · Cross-Platform · **적용 언어:** `TypeScript · Next.js · tRPC · PostgreSQL · Capacitor`

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식](projects/hamkke.md#ch0-architecture-and-module-map) | `#ch0-architecture-and-module-map` | — |
| [1장. 2인 공간 격리, 원자적 페어링 잠금 및 전 테이블 RLS 방어선](projects/hamkke.md#ch1-space-isolation-rls-ratelimit) | `#ch1-space-isolation-rls-ratelimit` | `RLS` |
| [2장. ES256 공간 토큰, 토픽 분리형 Realtime RLS 및 비동기 도메인 불변식](projects/hamkke.md#ch2-realtime-tokens-and-domain-invariants) | `#ch2-realtime-tokens-and-domain-invariants` | `ES256`, `Realtime`, `RLS` |
| [3장. 탑승권 BCBP PII 즉시 폐기 파서, 대권 비행 추정 및 태양시 하늘](projects/hamkke.md#ch3-bcbp-great-circle-solar-sky) | `#ch3-bcbp-great-circle-solar-sky` | `BCBP`, `PII` |
| [4장. 순수 시간대 오프셋 하이드레이션, Provider 스코프 상태 격리 및 무라우트 다국어](projects/hamkke.md#ch4-timezone-hydration-stores-i18n) | `#ch4-timezone-hydration-stores-i18n` | `Provider` |
| [5장. 위치정보법(LBS) 동의·즉시 파기 원자성, 1시간 버킷 업서트 및 지오펜스](projects/hamkke.md#ch5-lbs-compliance-geofence-meetup) | `#ch5-lbs-compliance-geofence-meetup` | `LBS` |
| [6장. Advisory Lock 구독 직렬화, Google Play 대체 결제·Glance 위젯 및 R2 승격](projects/hamkke.md#ch6-billing-play-widget-r2) | `#ch6-billing-play-widget-r2` | `Advisory`, `Lock`, `Google`, `Play`, `Glance`, `R2` |
| [7장. 전 런타임 PII 스크러빙, 로컬 Stripe 시뮬레이터 및 무중단 승격 배포](projects/hamkke.md#ch7-observability-stripe-sim-deploy) | `#ch7-observability-stripe-sim-deploy` | `PII`, `Stripe` |
| [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](projects/hamkke.md#appendix-subsystem-cheatsheet) | `#appendix-subsystem-cheatsheet` | — |

### [pong-pong — 20Hz 서버 권위 고정 틱 물리 연산, 원자적 WebSocket 티켓 인증 및 60fps 선형 보간 기반 실시간 멀티플레이어 Pong 아키텍처](projects/pong-pong.md)

- **분류:** Projects · Realtime Server · **적용 언어:** `TypeScript · Fastify · WebSocket · Next.js · PostgreSQL`

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식](projects/pong-pong.md#ch0-architecture-and-module-map) | `#ch0-architecture-and-module-map` | — |
| [1장. 서버 권위 물리 연산, 50ms 고정 스텝 누산기와 시드 결정론 AI](projects/pong-pong.md#ch1-physics-scheduler-ai) | `#ch1-physics-scheduler-ai` | `AI` |
| [2장. 일회용 WebSocket 티켓 원자적 소비, 초기 프레임 버퍼링 및 재접속·게스트 격리](projects/pong-pong.md#ch2-ws-auth-buffering-resilience) | `#ch2-ws-auth-buffering-resilience` | `WebSocket` |
| [3장. 매칭메이커, 토너먼트 브래킷 상태 머신, 채팅 및 이중 멱등 경기 결산](projects/pong-pong.md#ch3-matchmaking-tournament-finalization) | `#ch3-matchmaking-tournament-finalization` | — |
| [4장. 프론트엔드 60fps 스냅샷 선형 보간, 소켓 상태 머신 및 React Query·데모 경계 동기화](projects/pong-pong.md#ch4-client-interpolation-and-ui-sync) | `#ch4-client-interpolation-and-ui-sync` | `React`, `Query` |
| [5장. SIGTERM 무중단 경기 드레이닝, 구조화 관측성 및 부하·장애 검증](projects/pong-pong.md#ch5-drain-observability-verification) | `#ch5-drain-observability-verification` | `SIGTERM` |
| [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](projects/pong-pong.md#appendix-subsystem-cheatsheet) | `#appendix-subsystem-cheatsheet` | — |

### [idemguard — 원자적 선점·RFC 8785 JCS SHA-256 지문 대조·채널 브로드캐스트 기반 Go HTTP 멱등성 미들웨어 및 L7 프록시 아키텍처](projects/idemguard.md)

- **분류:** Projects · Backend Go · **적용 언어:** `Go · PostgreSQL · RFC 8785 JCS`

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식](projects/idemguard.md#ch0-architecture-and-module-map) | `#ch0-architecture-and-module-map` | — |
| [1장. 원자적 키 선점, RFC 8785 JCS SHA-256 지문 대조 및 요청 바디 복원](projects/idemguard.md#ch1-atomic-acquire-jcs-fingerprint) | `#ch1-atomic-acquire-jcs-fingerprint` | `RFC`, `JCS`, `SHA-256` |
| [2장. In-Flight 채널 브로드캐스트 응답 공유와 MaxCaptureBytes 응답 레코더](projects/idemguard.md#ch2-inflight-broadcast-and-recorder) | `#ch2-inflight-broadcast-and-recorder` | `In-Flight`, `MaxCaptureBytes` |
| [3장. 5xx·패닉 시 잠금 즉시 회수, L7 프록시 데몬 및 고경합 레이스 검증](projects/idemguard.md#ch3-failure-recovery-l7-proxy-and-race) | `#ch3-failure-recovery-l7-proxy-and-race` | `L7` |
| [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](projects/idemguard.md#appendix-subsystem-cheatsheet) | `#appendix-subsystem-cheatsheet` | — |

### [pgrelay — PostgreSQL 트랜잭셔널 아웃박스 · 웹훅 릴레이 엔진 아키텍처](projects/pgrelay.md)

- **분류:** Projects · Backend Go · **적용 언어:** `Go · PostgreSQL · LISTEN/NOTIFY · SKIP LOCKED`

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 전체 아키텍처와 모듈 전수 매핑](projects/pgrelay.md#ch0-architecture-and-module-map) | `#ch0-architecture-and-module-map` | — |
| [1장. 호스트 트랜잭션 원자적 적재, SKIP LOCKED 배치 선점과 고아 잠금 회수](projects/pgrelay.md#ch1-outbox-skip-locked-and-reaper) | `#ch1-outbox-skip-locked-and-reaper` | `SKIP`, `LOCKED` |
| [2장. 하이브리드 깨움 대기기, Full Jitter 지수 백오프와 DLQ 격리](projects/pgrelay.md#ch2-hybrid-notifier-backoff-and-dlq) | `#ch2-hybrid-notifier-backoff-and-dlq` | `Full`, `Jitter`, `DLQ` |
| [3장. 멱등 헤더, 타임스탬프 결합 HMAC-SHA256 서명, 바디 드레인 방어와 데몬 수명주기](projects/pgrelay.md#ch3-idempotent-hmac-dispatcher-and-daemon) | `#ch3-idempotent-hmac-dispatcher-and-daemon` | `HMAC-SHA256` |
| [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](projects/pgrelay.md#appendix-subsystem-cheatsheet) | `#appendix-subsystem-cheatsheet` | — |

### [aigate — 컨텍스트 격리 Single-Flight, 3상태 서킷 브레이커 페일오버 및 무버퍼 SSE 게이트웨이 아키텍처](projects/aigate.md)

- **분류:** Projects · Backend Go · **적용 언어:** `Go · HTTP Proxy · Single-Flight · SSE`

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 전체 아키텍처와 코드베이스 전수 매핑](projects/aigate.md#ch0-architecture-and-module-map) | `#ch0-architecture-and-module-map` | — |
| [1장. 컨텍스트 격리 Single-Flight와 참조 카운팅 취소 전파](projects/aigate.md#ch1-context-isolated-singleflight) | `#ch1-context-isolated-singleflight` | `Single-` |
| [2장. 테넌트별 토큰 버킷 레이트 리미터, Half-Open 단일 프로브 서킷 브레이커 및 Failover 라우터](projects/aigate.md#ch2-ratelimit-breaker-failover) | `#ch2-ratelimit-breaker-failover` | `Half-Open`, `Failover` |
| [3장. `http.Flusher` 무버퍼 SSE 스트리밍 패스스루, 청크 단위 토큰 집계 및 데몬 런타임](projects/aigate.md#ch3-sse-streaming-and-runtime) | `#ch3-sse-streaming-and-runtime` | `http.Flusher`, `SSE` |
| [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](projects/aigate.md#appendix-subsystem-cheatsheet) | `#appendix-subsystem-cheatsheet` | — |

### [citeguard — 증분 해시 동기화, 한국어 조사 분리 Hybrid RRF 및 3중 근거 검증 RAG 아키텍처](projects/citeguard.md)

- **분류:** Projects · Applied AI · **적용 언어:** `Python · FastAPI · Hybrid RRF · RAG Verification`

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식](projects/citeguard.md#ch0-architecture-and-module-map) | `#ch0-architecture-and-module-map` | — |
| [1장. HTML 표 보존 변환, 상위 경로 프리픽스 청킹 및 SHA-256 증분 동기화·소거](projects/citeguard.md#ch1-incremental-chunk-sync) | `#ch1-incremental-chunk-sync` | `HTML`, `SHA-256` |
| [2장. 한국어 조사 분리 BM25와 밀집 벡터 코사인 검색의 RRF(k=60) 결합](projects/citeguard.md#ch2-hybrid-rrf-retrieval) | `#ch2-hybrid-rrf-retrieval` | `RRF` |
| [3장. 3중 근거 검증기(GroundingVerifier)와 원문 발췌 폴백 아키텍처](projects/citeguard.md#ch3-grounding-verifier-fallback) | `#ch3-grounding-verifier-fallback` | `GroundingVerifier` |
| [4장. FastAPI 비동기 서빙, Typer CLI 및 정량 RAG 평가 하네스](projects/citeguard.md#ch4-api-cli-and-eval-harness) | `#ch4-api-cli-and-eval-harness` | `FastAPI`, `Typer`, `CLI`, `RAG` |
| [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](projects/citeguard.md#appendix-subsystem-cheatsheet) | `#appendix-subsystem-cheatsheet` | — |

### [Typography Playground — 유니코드 수학 기호 변환기, 베지어·earcut 삼각분할과 WebGL2/Web Worker 키네틱 스튜디오 아키텍처](projects/typography-playground.md)

- **분류:** Projects · Graphics Web · **적용 언어:** `TypeScript · Next.js · WebGL2 · Web Worker`

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 전체 아키텍처와 코드베이스 전수 매핑](projects/typography-playground.md#ch0-architecture-and-module-map) | `#ch0-architecture-and-module-map` | — |
| [1장. 18종 유니코드 스타일 변환기: 연속 코드포인트 오프셋, 예외 테이블과 결합 분음 부호](projects/typography-playground.md#ch1-unicode-math-offset-and-combining) | `#ch1-unicode-math-offset-and-combining` | — |
| [2장. 이중 폰트 파이프라인, Single-Flight 폰트 로더와 베지어 윤곽선·귀 자르기 삼각분할](projects/typography-playground.md#ch2-font-loader-bezier-triangulation) | `#ch2-font-loader-bezier-triangulation` | `Single-Flight` |
| [3장. 4종 키네틱 이펙트 레지스트리, 이중 캔버스 전환과 GPU 리소스 수명 관리](projects/typography-playground.md#ch3-kinetic-effects-webgl-lifecycle) | `#ch3-kinetic-effects-webgl-lifecycle` | `GPU` |
| [4장. PNG/투명 GIF 내보내기 워커 파이프라인, Transferable 무복사 이관과 정적 배포·E2E 검증](projects/typography-playground.md#ch4-export-worker-transparent-gif-deploy) | `#ch4-export-worker-transparent-gif-deploy` | `PNG/`, `GIF`, `Transferable`, `E2E` |
| [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](projects/typography-playground.md#appendix-subsystem-cheatsheet) | `#appendix-subsystem-cheatsheet` | — |

### [portfolio-template — 3단계 Zod 검증 게이트, 공통 ViewModel · 5종 독립 렌더러 분리, URL 쿼리 SSR 테마 전환과 고정 Fixture 비주얼 회귀 아키텍처](projects/portfolio-template.md)

- **분류:** Projects · Frontend Architecture · **적용 언어:** `TypeScript · Next.js · Zod · Visual Regression`

| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |
| :--- | :--- | :--- |
| [0장. 전체 아키텍처와 코드베이스 전수 매핑](projects/portfolio-template.md#ch0-architecture-and-module-map) | `#ch0-architecture-and-module-map` | — |
| [1장. 빌드 전 · 배포 준비 · 런타임 3단계 Zod 검증 게이트](projects/portfolio-template.md#ch1-three-stage-zod-readiness-gate) | `#ch1-three-stage-zod-readiness-gate` | `Zod` |
| [2장. 공통 페이지 ViewModel과 5종 독립 디자인 렌더러 분리 아키텍처](projects/portfolio-template.md#ch2-viewmodel-five-design-separation) | `#ch2-viewmodel-five-design-separation` | — |
| [3장. URL 쿼리 기반 SSR 테마 렌더링, 하이드레이션 경합 해결과 로컬 폰트·SEO](projects/portfolio-template.md#ch3-ssr-theme-hydration-seo) | `#ch3-ssr-theme-hydration-seo` | `URL`, `SSR`, `SEO` |
| [4장. 클린 체크아웃 CSS 복구, 고정 Fixture 60장 비주얼 회귀와 번들 예산·조건부 CI 배포](projects/portfolio-template.md#ch4-visual-regression-budgets-ci-deploy) | `#ch4-visual-regression-budgets-ci-deploy` | `CSS`, `Fixture`, `CI` |
| [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](projects/portfolio-template.md#appendix-subsystem-cheatsheet) | `#appendix-subsystem-cheatsheet` | — |
