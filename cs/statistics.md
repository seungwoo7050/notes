# 수리통계 · 회귀 · 실험설계 인터뷰·실무 가이드북

이 문서는 Python·TypeScript 프로그래밍 경험과 기초 확률 문법은 갖추었지만, R의 벡터화·함수형 메모리 모델과 통계적 추정·회귀 진단·실험 설계·수치 선형대수 원리는 하나의 체계로 묶이지 않은 엔지니어 및 석사 과정생을 출발선으로 삼는 **선형 가이드북**입니다. 원자 벡터·3값 논리·Copy-on-Modify·설계 행렬 컴파일(`0.0 → 2.8`)에서 출발해 Welford 온라인 집계·베이즈 기저율·MLE/MAP 정규화·OLS/GLM 잔차 진단(`3.2 → 6.0`)을 거쳐 온라인 A/B 순차 검정·BH-FDR·QR/SVD 조건수 방어·PCA·볼록 최적화·ELBO·강건 MAD 및 Wasserstein-1 분포 드리프트 파이프라인(`6.4 → 10.0`)까지 하나의 인과 사슬로 연결합니다.

## 이 문서의 사용법

- **적용 언어 배정 근거:** 통계적 가설 검정, 설계 행렬(`model.matrix`), `NA` 3값 논리, `lm`/`glm` 잔차 진단, 수치 선형대수의 원형을 직관적으로 드러내기 위해 **Base R (`4.x`)**을 주 언어로 배정하고, 프로덕션 ML/서빙 연동(`cs/systems/06-ai-systems.md`)과 비교되는 지점은 `Python (NumPy/SciPy/statsmodels)` 대조로 연결합니다.
- **언어 경계 및 실행 환경:** 본문의 모든 이론 검증과 실행 코드는 외부 CRAN 패키지 의존성 없이 어디서나 재현되는 **표준 Base R (`R 4.x`, `base` + `stats`)**을 사용합니다. 각 구획 말미의 `Python(NumPy·SciPy·statsmodels) & 프로덕션 데이터 파이프라인 방어 노트`와 `부록 C`에서 Python 수치·통계 스택과의 기본값 역전 함정(자유도 `ddof`, 2표본 `t`-검정 등분산 기본값, 정규화 활성 여부, MAD 스케일 상수 등)을 직접 대조합니다.
- **수식 및 기호 표기:** 환경 호환성을 위해 코드 펜스 바깥의 LaTeX 수식(`$...$`)을 사용하지 않으며, 그리스 문자·분수·합산·행렬식은 일반 유니코드와 인라인 코드(예: `` `E[s^2] = σ^2` ``, `` `κ(X^T X) = κ(X)^2` ``)로 표기합니다.
- **읽는 법:** 시간이 부족할 때는 각 구획 말미의 `10초 치트시트 & 면접 방어선`과 권말 `부록 A~C`부터 먼저 스캔하십시오. 본문 내 모든 ```` ```r ```` 블록은 독립 실행 가능하며 `stopifnot(...)` 단언을 포함하므로, `Rscript`로 직접 실행하며 수리적 불변식을 검증할 수 있습니다.

## 목차

- Part 1. R 벡터 런타임, 메모리 모델, 설계 행렬 컴파일 기저
  - 구획 1. 원자 벡터, 3값 논리, Copy-on-Modify와 벡터화 비용 모델 (`0.0 → 1.2`)
    - [`0.0` [Bridge 0] 멘탈 모델 브리지: 스칼라 없는 세계(Atomic Vector), 1-based 인덱싱, 묵시적 강제 형변환 계층](#r-atomic-vectors-and-coercion)
    - [`0.4` 묵시적 재활용(Vector Recycling) 함정과 IEEE 754 부동소수점 비교 규율](#vector-recycling-and-ieee754)
    - [`0.8` 결측과 부재의 분리: NA 3값 논리(Kleene Logic) vs NULL vs NaN/Inf 전파](#na-kleene-logic-vs-null-nan)
    - [`1.2` Copy-on-Modify(참조 카운트) 메모리 모델, 사전 할당, 벡터화 vs 루프의 진실](#copy-on-modify-and-vectorization)
  - 구획 2. 열 지향 데이터 프레임, 지연 평가(NSE), 수식(`formula`)과 설계 행렬 (`1.6 → 2.8`)
    - [`1.6` [Bridge 1] 동종 버퍼 너머의 테이블 구조: list 포인터 배열, 열 우선 matrix, 열 지향 data.frame](#list-matrix-and-dataframe-memory)
    - [`2.0` 부분집합 추출 불변식(`[` vs `[[` vs `$`)과 factor 정수 레벨 인코딩 함정](#subsetting-brackets-and-factor-pitfalls)
    - [`2.4` 렉시컬 스코핑, 약속 객체(Promise) 지연 평가, 그리고 비표준 평가(NSE)의 원리와 경계](#lexical-scoping-promises-and-nse)
    - [`2.8` 통계 모델링의 컴파일러: Wilkinson-Rogers 수식(y ~ x1 * x2)과 설계 행렬(model.matrix)](#wilkinson-rogers-formula-and-model-matrix)
- Part 2. 확률 추정, 정규화, 선형·일반화선형 회귀 모델링과 진단
  - 구획 3. 표본 분포, 수치 안정 온라인 집계, 베이즈 추론과 MLE/MAP 정규화 (`3.2 → 4.4`)
    - [`3.2` [Bridge 2] 데이터 행렬에서 확률 생성 모델로: 대수의 법칙(LLN), 중심극한정리(CLT), 95% 신뢰구간의 불변식](#lln-clt-and-confidence-intervals)
    - [`3.6` 자유도 소모와 베셀 보정(n - 1), 유효숫자 소실(Catastrophic Cancellation), Welford 온라인 분산](#bessel-correction-and-welford-variance)
    - [`4.0` 조건부 확률의 역전: 베이즈 기저율 함정(Base Rate Fallacy)과 희귀 이상 탐지 아키텍처](#bayes-base-rate-fallacy)
    - [`4.4` 점추정에서 정규화로: 최대우도 추정(MLE) 과적합과 MAP(L2 Ridge · L1 Lasso 사전분포 동치성)](#mle-overfitting-and-map-ridge-lasso)
  - 구획 4. 선형 회귀(OLS) 투영 기하학, 교란 통제, 4대 잔차 진단과 일반화선형모형(GLM) (`4.8 → 6.0`)
    - [`4.8` [Bridge 3] OLS 선형 회귀의 열공간 직교 투영 기하학(H = X(X^T X)^-1 X^T)과 분산 분해](#ols-orthogonal-projection-geometry)
    - [`5.2` 편회귀 계수의 추론(t · 부분 F 검정), Frisch-Waugh-Lovell 정리, 심슨의 역설 방어](#fwl-theorem-and-simpsons-paradox)
    - [`5.6` OLS 4대 가정 파괴와 잔차 진단 체계: 이분산성(HC3), 정규성, 레버리지·Cook's D, 다중공선성(VIF)](#ols-diagnostics-hc3-leverage-vif)
    - [`6.0` 정규 오차 너머의 일반화선형모형(GLM): 로지스틱·포아송 회귀, IRLS, 이탈도(Deviance)와 과산포](#glm-logistic-poisson-irls-deviance)
- Part 3. 실무 실험 설계, 수치 선형대수, 볼록 최적화와 분포 드리프트 감시
  - 구획 5. 온라인 A/B 테스트 설계, Peeking 위양성 통제, 다중 가설 검정(FDR) (`6.4 → 7.6`)
    - [`6.4` [Bridge 4] 상관관계에서 인과 실험으로: 가설 검정 구조, 효과 크기, 최소 감지 효과(MDE)와 검정력(Power) 설계](#ab-testing-mde-and-statistical-power)
    - [`6.8` 2표본·비모수 검정의 실무 표준: Welch t-검정, 분할표 검정, 순위합·치환(Permutation)·부트스트랩](#welch-t-test-permutation-and-bootstrap)
    - [`7.2` 온라인 A/B 테스트의 치명적 함정: 반복 조회(Peeking) 위양성 폭발과 순차 검정·SRM 게이트](#ab-peeking-sequential-testing-and-srm)
    - [`7.6` 다중 가설 검정 폭발 방어: FWER(Bonferroni · Holm) vs 위발견율(Benjamini-Hochberg FDR)](#multiple-testing-fwer-vs-bh-fdr)
  - 구획 6. 수치 선형대수 안정성, PCA, 볼록 최적화·ELBO, 강건 분포 드리프트 감시 (`8.0 → 10.0`)
    - [`8.0` [Bridge 5] 수식과 부동소수점 하드웨어의 단층: 정규방정식 solve(t(X) %*% X)의 조건수 제곱 붕괴](#normal-equations-condition-number-collapse)
    - [`8.4` 수치 선형대수 표준 해법: Householder QR 분해(lm.fit)와 SVD 의사역행렬·스펙트럼 Ridge 감쇠](#householder-qr-and-svd-pseudoinverse)
    - [`8.8` 주성분 분석(PCA)의 스펙트럼 분해·Eckart-Young 최적 근사와 스케일 독점·데이터 누수 방어](#pca-eckart-young-and-scaling-leakage)
    - [`9.2` 볼록 최적화 기하학: 헤시안 양반정치(PSD) 전역 최적성과 이방성 곡률 경사하강법 발산 임계 조건](#convex-optimization-hessian-and-gd-step)
    - [`9.6` 잠재 변수 추론과 발산의 비대칭성: 젠센 부등식(ELBO) 기반 EM 알고리즘과 Forward vs Reverse KL](#elbo-em-and-kl-divergence-asymmetry)
    - [`10.0` 종착점 — 두터운 꼬리(Heavy-Tail) 강건 이상 탐지(MAD)와 1차원 Wasserstein-1 드리프트 파이프라인](#mad-robust-anomaly-and-wasserstein-drift)
- 부록 A. 상황별 검정 · 회귀 · 차원축소 · 드리프트 선택 의사결정 트리
- 부록 B. 프로덕션 8대 통계 · 수치 · R 런타임 장애 패턴 & 방어 불변식 대조표
- 부록 C. Base R ↔ Python(NumPy · SciPy · statsmodels · scikit-learn) 핵심 기본값 역전 & 1:1 대조 레퍼런스

---

# Part 1. R 벡터 런타임, 메모리 모델, 설계 행렬 컴파일 기저

## 구획 1. 원자 벡터, 3값 논리, Copy-on-Modify와 벡터화 비용 모델 (`0.0 → 1.2`)

---

<a id="r-atomic-vectors-and-coercion"></a>
### `0.0` [Bridge 0] 멘탈 모델 브리지: 스칼라 없는 세계(Atomic Vector), 1-based 인덱싱, 묵시적 강제 형변환 계층

Python이나 TypeScript에 익숙한 개발자가 R 프로덕션 코드를 작성할 때 가장 먼저 겪는 장애는 **스칼라 타입의 부재**, **인덱스 `0`과 음수 인덱스의 정반대 의미**, 그리고 **배치 수집 시 묵시적 전체 형변환**입니다. R에는 단일 숫자를 뜻하는 원시 스칼라가 없습니다. 코드에 `42L`이나 `"ok"`를 적는 순간 R 인터프리터는 이를 C 구조체 `SEXP`로 감싼 **길이 `1`의 원자 벡터(Atomic Vector)**로 할당합니다. 따라서 `is.vector(42L)`과 `is.atomic(42L)`은 모두 `TRUE`이고 `length(42L)`은 `1L`입니다.

원자 벡터는 단일 원시 타입 원소들이 빈틈없이 이어진 **동질적 연속 버퍼**입니다. 이 물리적 저장 타입을 확인하는 함수가 `typeof()`이고, S3 메서드 디스패치를 위한 논리적 라벨이 `class()`입니다. 예컨대 `factor(c("a", "b"))`는 `class()`가 `"factor"`이지만 `typeof()`는 `"integer"`입니다. 4바이트 정수 인덱스 버퍼 위에 `levels` 문자열 속성(Attribute)만 덧붙인 구조이기 때문입니다. 날짜 객체 `Sys.Date()` 역시 `class()`는 `"Date"`이나 물리적 저장 타입(`typeof()`)은 유닉스 기준 일수를 담는 `"double"`입니다. 따라서 입력 스키마를 검증할 때 `class()`만 믿으면 내부 저장 형식을 오판하기 쉬우므로 `typeof()`를 함께 점검해야 합니다.

숫자 리터럴의 기본 타입도 메모리와 정확도 함정을 만듭니다. 접미사 없이 `42`를 쓰면 64비트 IEEE 754 부동소수점(`"double"`, 8바이트)으로 생성되며, 32비트 부호 있는 정수(`"integer"`, 4바이트)를 쓰려면 `42L`처럼 `L`을 붙여야 합니다. 다만 R은 32비트 정수 최솟값 `-2^31`(`-2147483648`)을 결측 센티널 `NA_integer_`로 예약해 두었습니다. 따라서 표현 범위는 `-2147483647`~`2147483647`이며, 정수 연산이 `2147483647L`을 넘으면 예외로 멈추는 대신 **경고와 함께 `NA_integer_`로 오버플로우**합니다.

원자 벡터는 단일 타입만 담을 수 있으므로 `c()`로 서로 다른 타입을 묶으면 R은 정보 손실이 적은 상위 타입으로 전체 벡터를 강제 형변환(Coercion)합니다.

> **R 강제 형변환 사다리:** `logical` → `integer` → `double` → `character` (`raw`·`complex` 포함 시 `raw → logical → integer → double → complex → character`, `list` 개입 시 `list`로 승격)

이 규칙 때문에 CSV 파싱이나 로그 배열에 `"N/A"` 또는 `"42"` 문자열이 단 한 건 섞여도 `c()`가 수백만 개의 수치 원소를 전부 `"character"`로 바꿉니다. 더 위험한 점은 `<`, `>` 비교가 오류 없이 **사전순(Lexicographical Order)**으로 실행되어 `"100" < "20"`이 `TRUE`가 되면서 임계치 필터가 조용히 뒤집히는 장애가 발생한다는 것입니다.

인덱싱 규칙 역시 Python/TS와 정반대입니다.

- **`1-based` 양끝 포함 슬라이싱:** 첫 원소는 `x[1]`이며, `x[1:3]`은 반열린 구간 `[0, 3)`이 아니라 `1`, `2`, `3`을 모두 포함하는 닫힌 구간입니다.
- **음수 인덱스는 '제외':** `x[-1]`은 마지막 원소가 아니라 **첫 번째 원소만 제외한 나머지 전체**를 반환합니다. 양수·음수 인덱스를 섞어 `x[c(1, -2)]`로 쓰면 에러가 납니다.
- **`x[0]`과 범위 초과의 무소음 처리:** `x[0]`은 IndexError 없이 길이 `0` 빈 벡터를, `x[length(x) + 1L]`은 에러 없이 `NA`를 반환합니다.
- **`1:n`의 `n == 0` 역주행 버그:** `for (i in 1:n)`은 빈 입력 `n == 0L`일 때 `1:0`을 **`c(1L, 0L)`이라는 길이 `2` 감소 수열**로 평가해 루프를 2회 돌며 배열을 오염시킵니다. 루프 인덱스 생성에는 반드시 `n == 0L`일 때 `integer(0)`을 돌려주는 **`seq_len(n)`** 또는 **`seq_along(x)`**를 써야 합니다.

```r
# 1. 스칼라 부재 및 typeof() vs class() 검증
scalar_like <- 42L
stopifnot(is.vector(scalar_like), is.atomic(scalar_like), length(scalar_like) == 1L)
stopifnot(typeof(42) == "double", typeof(42L) == "integer")

grp <- factor(c("ctrl", "treat"))
stopifnot(typeof(grp) == "integer", identical(class(grp), "factor"))

# 2. 32비트 정수 상한(2^31 - 1) 오버플로우 시 NA_integer_ 변환 경고 포착
overflow_warned <- FALSE
overflow_res <- tryCatch(
  2147483647L + 1L,
  warning = function(w) {
    overflow_warned <<- TRUE
    suppressWarnings(2147483647L + 1L)
  }
)
stopifnot(overflow_warned, is.na(overflow_res), typeof(overflow_res) == "integer")

# 3. c() 강제 형변환 사다리 & 사전순 왜곡 확인
stopifnot(typeof(c(TRUE, 1L)) == "integer")
stopifnot(typeof(c(TRUE, 1L, 2.5)) == "double")
stopifnot(typeof(c(TRUE, 1L, 2.5, "9")) == "character", "100" < "20")

# 4. 1-based 인덱싱, x[-1] 제외, x[0] 빈 벡터, seq_len(0) 불변식
v <- c(10L, 20L, 30L)
stopifnot(identical(v[1:2], c(10L, 20L)), identical(v[-1], c(20L, 30L)))
stopifnot(identical(v[0], integer(0)), is.na(v[4]))
stopifnot(identical(1:0, c(1L, 0L)), length(seq_len(0L)) == 0L)

visited <- 0L
for (idx in seq_along(numeric(0))) visited <- visited + 1L
stopifnot(visited == 0L)
```

---

<a id="vector-recycling-and-ieee754"></a>
### `0.4` 묵시적 재활용(Vector Recycling) 함정과 IEEE 754 부동소수점 비교 규율

길이가 다른 두 벡터를 연산할 때 R은 에러를 내는 대신 짧은 쪽을 앞부터 반복 복제해 긴 쪽 길이에 맞추는 **묵시적 재활용(Vector Recycling)**을 수행합니다. `prices * 1.1`처럼 길이 `1` 스칼라 브로드캐스팅을 편하게 하려는 설계지만, 파이프라인에서는 치명적 데이터 오염원입니다.

재활용은 두 벡터 길이의 배수 여부에 따라 다르게 동작합니다.

1. **비배수 재활용 (경고 후 강행):** 길이 `5` 벡터와 길이 `2` 벡터를 더하면 짧은 쪽을 잘라 맞춘 뒤 `"longer object length is not a multiple of shorter object length"` 경고를 냅니다. 기본 경고 설정(`warn == 0`)에서는 실행이 멈추지 않고 오염된 결과가 그대로 전파됩니다.
2. **배수 재활용 (무소음 침묵 오염):** 길이 `4` 매출 벡터에 필터링 실수로 길이가 `2`로 줄어든 할인율 벡터를 곱하면, `4`가 `2`의 배수이므로 **경고 없이 0건의 신호로 조용히 연산**합니다. 1·3번과 2·4번 행에 서로 다른 할인율이 반복 적용돼도 로그는 깨끗합니다.
3. **집합 비교 `==`의 재활용 버그:** `status == c("PAID", "REFUND")`는 모든 원소를 두 값에 대조하지 않고 홀수·짝수 위치마다 `"PAID"`와 `"REFUND"`를 번갈아 비교합니다. 다중 일치 검사는 반드시 **`status %in% c("PAID", "REFUND")`**를 써야 합니다.

침묵 오염을 막으려면 연산 래퍼나 파이프라인 진입점에서 **`stopifnot(length(a) == length(b) || length(b) == 1L)`**(양방향 스칼라 허용 시 `length(a) == 1L` 포함)으로 길이를 검증해야 합니다.

논리 연산자 `&`/`|`와 `&&`/`||`의 구분도 필수입니다. `&`와 `|`는 원소별 벡터 연산을 수행해 같은 길이의 논리 벡터를 반환합니다. 반면 `&&`와 `||`는 제어문(`if`) 전용 스칼라 단락 평가 연산자입니다. 과거에는 길이가 2 이상인 벡터를 넣어도 첫 원소만 평가해 버그를 숨겼으나, **R 4.3+부터는 `&&` 또는 `||` 양변 중 어느 한쪽이라도 `length(x) != 1L`이면 즉시 런타임 에러**를 발생시킵니다. 벡터 조건을 `if` 문에 넣으려면 먼저 `any()`나 `all()`로 길이 `1` 스칼라로 축약해야 합니다.

IEEE 754 부동소수점 비교에서는 64비트 `"double"`의 정밀도 53비트(명시적 가수부 52비트) 근사 오차 때문에 `0.1 + 0.2 == 0.3`이 기계 엡실론(`.Machine$double.eps`, 약 `2.22e-16`) 차이로 `FALSE`가 됩니다. 이를 피하려 `if (all.equal(a, b))`를 바로 쓰면 또 다른 크래시가 납니다. `all.equal(a, b)`는 허용 오차(`sqrt(.Machine$double.eps)`, 약 `1.49e-08`) 내에서 같을 때만 `TRUE`를 돌려주고, **다를 때는 `FALSE`가 아니라 차이 설명 문자열(`"Mean relative difference: ..."`)을 반환**해 `if` 문에서 논리 해석 에러를 일으키기 때문입니다. 스칼라 분기에서는 **`isTRUE(all.equal(a, b, tolerance = 1e-12))`**를, 벡터 원소별 근사 비교에서는 **`abs(a - b) <= tol`**을 사용해야 합니다.

```r
# 1. 비배수 재활용(경고) vs 배수 재활용(무소음 오염) 및 길이 불변식 방어
non_mult_warned <- FALSE
recycled_odd <- tryCatch(
  c(10, 20, 30, 40, 50) + c(1, 2),
  warning = function(w) {
    non_mult_warned <<- TRUE
    suppressWarnings(c(10, 20, 30, 40, 50) + c(1, 2))
  }
)
stopifnot(non_mult_warned, identical(recycled_odd, c(11, 22, 31, 42, 51)))

silent_corrupt <- c(100, 200, 300, 400) + c(1, 2) # length 4 + 2: 경고 없이 오염
stopifnot(identical(silent_corrupt, c(101, 202, 301, 402)))

safe_add <- function(a, b) {
  stopifnot(is.numeric(a), is.numeric(b))
  stopifnot(length(a) == length(b) || length(b) == 1L || length(a) == 1L)
  a + b
}
stopifnot(identical(safe_add(c(10, 20, 30, 40), 5), c(15, 25, 35, 45)))
stopifnot(tryCatch({ safe_add(c(10, 20, 30, 40), c(1, 2)); FALSE }, error = function(e) TRUE))

# 2. 집합 비교 == 재활용 함정 vs %in% 방어
statuses <- c("REFUND", "PAID", "CANCEL", "PAID")
stopifnot(identical(statuses == c("PAID", "REFUND"), c(FALSE, FALSE, FALSE, FALSE)))
stopifnot(identical(statuses %in% c("PAID", "REFUND"), c(TRUE, TRUE, FALSE, TRUE)))

# 3. 벡터 & / | vs R 4.3+ 스칼라 && / || 길이 초과 에러
stopifnot(identical(c(TRUE, FALSE) & c(TRUE, TRUE), c(TRUE, FALSE)))
stopifnot(tryCatch({ c(TRUE, FALSE) && c(TRUE, TRUE); FALSE }, error = function(e) TRUE))
stopifnot(all(c(TRUE, TRUE)) && any(c(FALSE, TRUE)))

# 4. IEEE 754 비교: == 실패, all.equal() 문자열 반환 크래시, isTRUE() / 벡터 abs() 방어
stopifnot((0.1 + 0.2 == 0.3) == FALSE, abs((0.1 + 0.2) - 0.3) <= .Machine$double.eps)
lhs_vec <- c(0.1 + 0.2, 0.2 + 0.4, 0.3 + 0.6)
rhs_vec <- c(0.3, 0.6, 0.9)
stopifnot(any(lhs_vec != rhs_vec), all(abs(lhs_vec - rhs_vec) <= 1e-12))

stopifnot(is.character(all.equal(0.1 + 0.2, 0.4)))
stopifnot(tryCatch({ if (all.equal(0.1 + 0.2, 0.4)) TRUE else FALSE }, error = function(e) TRUE))
stopifnot(isTRUE(all.equal(0.1 + 0.2, 0.3)), !isTRUE(all.equal(0.1 + 0.2, 0.4)))
```

---

<a id="na-kleene-logic-vs-null-nan"></a>
### `0.8` 결측과 부재의 분리: NA 3값 논리(Kleene Logic) vs NULL vs NaN/Inf 전파

데이터 파이프라인에서 "알 수 없는 값(Missing)", "객체 부재(Absent)", "미정의 수치(Undefined)"를 혼동하면 필터링 행 수가 왜곡되거나 분기문이 중단됩니다. R은 이 세 상태를 런타임 수준에서 엄격히 분리합니다.

먼저 `NA`는 **길이 `1`인 결측 센티널**이며 타입별로 별도 정의되어 있습니다. 기본 `NA`의 `typeof()`는 `"logical"`이고, `NA_integer_`, `NA_real_`, `NA_character_`, `NA_complex_`가 각 타입 내부 비트 패턴으로 존재합니다. 덕분에 정수 벡터에 `NA_integer_`가 들어가도 `"double"`로 승격되지 않고 4바이트 정수 버퍼를 그대로 유지합니다.

논리 연산에서 `NA`는 **클리니(Kleene) 3값 논리(`TRUE`, `FALSE`, `NA`)**를 따릅니다. 미지수가 무엇이든 결과가 하나로 확정되면 그 값을 내고, 아니면 `NA`를 유지합니다.

- `TRUE | NA`는 항상 참이므로 **`TRUE`**, `FALSE & NA`는 항상 거짓이므로 **`FALSE`**입니다.
- `TRUE & NA`, `FALSE | NA`, `!NA`, `NA == NA`는 미지수에 따라 달라지므로 모두 **`NA`**입니다. 결측 검사는 반드시 **`is.na(x)`**를 써야 합니다.

이 3값 논리가 실무에서 부르는 대표 버그가 **`x[x > 10]` 유령 `NA` 생성**입니다. 논리 인덱싱 `[`은 `FALSE` 위치만 버리고 **`NA` 위치는 결과 벡터에 `NA`를 그대로 삽입**합니다. 이를 막으려면 결측 마스크를 꺾는 **`x[!is.na(x) & x > 10]`**이나 `TRUE` 위치의 정수 인덱스만 뽑는 **`x[which(x > 10)]`**를 써야 합니다. 단, 조건 일치 원소가 0건일 때 `which()`는 `integer(0)`을 반환하므로 제외용으로 `x[-which(cond)]`를 쓰면 `-integer(0)`이 빈 벡터가 되어 **전체 벡터가 삭제되는 역함정**에 빠집니다. 또한 `sum()`, `mean()` 등이 기본값 `na.rm = FALSE`로 `NA`를 전파하는 이유는 결측이 조용히 0건 취급되어 통계를 왜곡하는 침묵 장애를 막고 명시적 처리를 강제하기 위함입니다.

반면 `NULL`은 **객체 자체의 부재**를 뜻하는 유일한 길이 `0` 객체(`length(NULL) == 0L`, `typeof(NULL) == "NULL"`)입니다. 원자 벡터 안에 들어갈 수 없어 `c(1, NULL, 2)`는 `c(1, 2)`로 소멸하며, `x == NULL`은 `logical(0)`을 반환해 `if (x == NULL)`에서 즉시 에러를 내므로 반드시 **`is.null(x)`**로 판정해야 합니다.

마지막으로 IEEE 754 수치 예외인 `NaN`(`0 / 0`, `Inf - Inf`)과 `Inf` / `-Inf`(`1 / 0`, `-1 / 0`)는 `"double"` 타입입니다. R에서는 **`is.na(NaN)`이 `TRUE`이지만 `is.nan(NA_real_)`은 `FALSE`**라는 비대칭 포함 관계가 성립합니다. 데이터 결측과 수치 발산을 구분하려면 `is.nan(x)`와 **`is.finite(x)`**(`NA`, `NaN`, `Inf`, `-Inf` 모두 `FALSE`)를 함께 써야 합니다.

```r
# 1. 타입별 NA 센티널과 Kleene 3값 논리 진리표
stopifnot(typeof(NA) == "logical", typeof(NA_integer_) == "integer")
stopifnot(typeof(NA_real_) == "double", typeof(NA_character_) == "character")
stopifnot(identical(TRUE | NA, TRUE), identical(FALSE & NA, FALSE))
stopifnot(is.na(TRUE & NA), is.na(FALSE | NA), is.na(!NA), is.na(NA == NA))

# 2. x[x > 10] 유령 NA 생성 vs 방어 패턴 및 -which() 빈 결과 함정
scores <- c(5, NA, 25, 12, NA)
stopifnot(identical(scores[scores > 10], c(NA, 25, 12, NA)))
stopifnot(identical(scores[!is.na(scores) & scores > 10], c(25, 12)))
stopifnot(identical(scores[which(scores > 10)], c(25, 12)))

none_idx <- which(scores > 999)
stopifnot(identical(none_idx, integer(0)), identical(scores[-none_idx], numeric(0)))
stopifnot(length(scores[is.na(scores) | scores <= 999]) == length(scores))

# 3. na.rm = FALSE 철학과 NULL의 소멸 및 is.null()
stopifnot(is.na(mean(scores)), identical(mean(scores, na.rm = TRUE), 14))
stopifnot(length(NULL) == 0L, identical(c(1, NULL, 2), c(1, 2)))
null_obj <- NULL
stopifnot(identical(null_obj == NULL, logical(0)), is.null(null_obj))
stopifnot(tryCatch({ if (null_obj == NULL) TRUE else FALSE }, error = function(e) TRUE))

# 4. NaN / Inf와 is.na vs is.nan vs is.finite 비대칭성
num_vals <- c(1.5, NA_real_, 0 / 0, 1 / 0, -1 / 0)
stopifnot(is.nan(0 / 0), is.na(0 / 0), !is.nan(NA_real_), is.na(NA_real_))
stopifnot(identical(is.na(num_vals), c(FALSE, TRUE, TRUE, FALSE, FALSE)))
stopifnot(identical(is.nan(num_vals), c(FALSE, FALSE, TRUE, FALSE, FALSE)))
stopifnot(identical(is.finite(num_vals), c(TRUE, FALSE, FALSE, FALSE, FALSE)))
```

---

<a id="copy-on-modify-and-vectorization"></a>
### `1.2` Copy-on-Modify(참조 카운트) 메모리 모델, 사전 할당, 벡터화 vs 루프의 진실

대규모 배치나 시뮬레이션에서 R이 급격히 느려지거나 OOM으로 종료되는 주원인은 **Copy-on-Modify 메모리 모델**과 **벡터화에 대한 오해**입니다.

R에서 `y <- x`를 실행하면 벡터를 즉시 복제하지 않고 두 심볼이 같은 `SEXP` 주소를 공유하며 헤더의 **참조 카운트(`REFCNT`)**만 `1`에서 `2`로 올립니다. 이후 `y[1] <- 99`로 한쪽을 수정하려 할 때 `REFCNT >= 2`이면, R은 `x`를 보호하기 위해 수정 직전 벡터 전체를 새 메모리에 복제하고 `y`를 새 주소에 연결합니다(Copy-on-Modify).

여기서 핵심은 **R 4.0+의 정확한 참조 카운트 기반 제자리 수정(Modify-in-Place)**입니다. 과거 R 3.x의 `NAMED` 추적은 한 번 공유되면 참조가 해제되어도 복사를 계속하는 과잉 복사가 잦았으나, R 4.0부터는 `rm(x)` 등으로 다른 바인딩이 사라지면 `REFCNT`가 다시 `1`로 내려옵니다. `REFCNT == 1`인 벡터는 수정 시 복제 없이 **제자리에서 버퍼를 직접 덮어씁니다**(`environment`와 R6 객체는 예외적으로 참조 시맨틱을 따릅니다).

반복문 안에서 `res <- c(res, val)`로 벡터를 키우면 매 단계마다 길이 `1, 2, ..., N`의 새 버퍼를 할당하고 기존 원소를 전부 복사해 총 복사량이 `N(N+1)/2`, 즉 **`O(N^2)` 시간·공간 병목**과 극심한 GC 부하가 터집니다. 길이를 아는 루프에서는 반드시 루프 진입 전 **`res <- numeric(n)`** 또는 이종 객체용 **`res <- vector("list", n)`**으로 `n`칸을 사전 할당해 `O(N)` 선형 비용을 지켜야 합니다.

또한 "`for` 루프 대신 `lapply()`를 쓰면 C로 벡터화된다"는 통념은 틀렸습니다. **`lapply()`와 `sapply()`는 C 벡터화가 아니라 매 원소마다 R 함수(`FUN`)를 콜백으로 부르는 R 레벨 루프**입니다. `c(res, val)` 루프보다 빠른 이유는 C 단에서 결과 리스트를 길이 `N`으로 사전 할당하기 때문일 뿐, `O(N)` 함수 호출 오버헤드는 그대로 남습니다. **진정한 벡터화**는 `x + y`, `rowSums()`, `colMeans()`, `cumsum()`, `tabulate()`, 행렬곱 `%*%`처럼 **반복문 제어 전체를 C/Fortran(BLAS/LAPACK) 커널로 내려** 타입 검사와 디스패치를 루프 밖에서 단 1회만 수행하고 연속 메모리 SIMD 스캔으로 처리하는 것입니다.

마지막으로 프로덕션에서 **`sapply()`는 금지**해야 합니다. `sapply()`는 반환 길이를 런타임에 추정해 벡터·리스트·행렬로 타입을 임의로 바꾸며, 특히 **빈 입력(`numeric(0)`)이 들어오면 원자 벡터가 아닌 빈 `list()`를 반환**해 다운스트림 연산을 즉시 터뜨립니다. 반환 타입과 길이를 강제하고 빈 입력에서도 지정 타입의 길이 `0` 벡터를 보장하는 **`vapply(x, fn, FUN.VALUE = numeric(1L))`**만 사용해야 합니다.

```r
# 1. R 4.0+ 참조 카운트 Copy-on-Modify vs 제자리 수정(Modify-in-Place) 검증
x <- c(10, 20, 30)
invisible(tracemem(x))
copy_log <- capture.output({ y <- x; y[1] <- 99 }) # REFCNT == 2 -> 복사 발생
untracemem(x)
stopifnot(length(copy_log) == 1L, identical(x, c(10, 20, 30)), identical(y, c(99, 20, 30)))

a <- c(10, 20, 30)
b <- a
rm(a) # REFCNT가 2 -> 1로 감소
invisible(tracemem(b))
inplace_log <- capture.output({ b[1] <- 77 }) # REFCNT == 1 -> 복사 없이 제자리 수정
untracemem(b)
stopifnot(length(inplace_log) == 0L, identical(b, c(77, 20, 30)))

# 2. c() 누적(O(N^2)) vs 사전 할당(O(N)) 결과 정합성
n <- 2000L
grow_vec <- numeric(0)
for (i in seq_len(n)) grow_vec <- c(grow_vec, i * 2)
prealloc_vec <- numeric(n)
for (i in seq_len(n)) prealloc_vec[i] <- i * 2
stopifnot(identical(grow_vec, prealloc_vec), length(prealloc_vec) == n)

list_buf <- vector("list", 3L)
for (i in seq_along(list_buf)) list_buf[[i]] <- seq_len(i)
stopifnot(identical(list_buf[[3L]], c(1L, 2L, 3L)))

# 3. C/Fortran 프리미티브(진정한 벡터화) 일치 검증
mat <- matrix(c(1, 2, 3, 4, 5, 6), nrow = 2L, ncol = 3L)
stopifnot(identical(rowSums(mat), apply(mat, 1L, sum)))
stopifnot(identical(colMeans(mat), apply(mat, 2L, mean)))
stopifnot(identical(cumsum(1:4), c(1L, 3L, 6L, 10L)))
stopifnot(identical(tabulate(c(1L, 3L, 3L), nbins = 4L), c(1L, 0L, 2L, 0L)))
stopifnot(identical(as.numeric(mat %*% c(1, 1, 1)), rowSums(mat)))

# 4. sapply() 빈 입력 list() 강등 vs vapply() 스키마 강제
empty_in <- numeric(0)
stopifnot(is.list(sapply(empty_in, function(z) z + 1)), length(sapply(empty_in, function(z) z + 1)) == 0L)
safe_vapply <- vapply(empty_in, function(z) z + 1, numeric(1L))
stopifnot(identical(safe_vapply, numeric(0)), typeof(safe_vapply) == "double")
stopifnot(tryCatch({ vapply(c(1, 2), function(z) c(z, z), numeric(1L)); FALSE }, error = function(e) TRUE))
```

---

### 구획 1 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **원자 벡터 & 형변환 사다리** (`0.0`) | 스칼라 없이 길이 1 `SEXP` 벡터, `1-based` 닫힌 슬라이스, `logical → integer → double → character` 승격 | 문자열 1건 유입 시 전체 컬럼 `"character"` 강등 후 `"100" < "20"` 사전순 왜곡, `1:0` 빈 배치 2회 실행 | 입력 파싱 시 `typeof()` 검증, 정수 상한(`2^31 - 1`) 감시, 루프에 `seq_len()` / `seq_along()` 고정 |
| **재활용 & 부동소수점 비교** (`0.4`) | 길이 불일치 시 짧은 벡터 반복, `&&` / `\|\|` 길이 > 1 에러(R 4.3+), `all.equal()` 불일치 시 문자열 반환 | **배수 재활용(`4 + 2`) 경고 없는 침묵 오염**, `x == c("A","B")` 주기 누락, `if (all.equal(a, b))` 크래시 | `stopifnot(length(a) == length(b) \|\| length(b) == 1L)`, 다중 비교 `%in%`, 조건에 `isTRUE(all.equal(...))` |
| **3값 논리 & 결측/부재** (`0.8`) | Kleene 3값 논리(`TRUE \| NA == TRUE`, `FALSE & NA == FALSE`), `NULL` 길이 `0`, `is.na(NaN) == TRUE` | `x[x > 10]` 유령 `NA` 삽입, `-which()` 0건 매칭 시 전체 삭제, `if (x == NULL)` 길이 0 에러 | `!is.na(x) & x > 10` 또는 `which()` 필터링, `is.null()`, 수치 예외 분리에 `is.nan()` + `is.finite()` |
| **메모리 & 벡터화** (`1.2`) | `REFCNT` Copy-on-Modify(단일 참조 제자리 수정), `lapply`는 R 콜백, `rowSums` 등 C 커널 벡터화 | 루프 내 `c(res, v)` 누적으로 `O(N^2)` 복사 폭증, 빈 입력 시 `sapply()`가 `list()` 반환해 실패 | `numeric(n)` / `vector("list", n)` 사전 할당(`O(N)`), C/BLAS 프리미티브 우선, `vapply(..., numeric(1L))` |

> **면접 꼬리질문 1문장 방어선**
> * **Q. R에서 `for` 루프를 피하고 `lapply()`를 쓰면 C 레벨 벡터화 성능을 얻을 수 있나요?**
>   **A.** 아닙니다. `lapply()` 역시 C 루프 안에서 매 원소마다 R 함수(`FUN`)를 콜백 호출하므로 R 레벨 디스패치 비용을 그대로 겪으며, 진정한 벡터화는 `rowSums()`, `cumsum()`, `%*%`처럼 반복문을 C/Fortran 커널 내부로 내린 프리미티브에서 나옵니다.
> * **Q. `x[x > 10]`과 `x[which(x > 10)]`은 왜 다른 결과를 냅니까?**
>   **A.** 논리 인덱싱(`[`)은 `NA` 위치에서 원소를 빼지 않고 `NA` 자체를 결과에 남겨 유령 `NA`를 만들지만, `which()`는 `TRUE`인 정수 인덱스만 추출해 `NA`를 자동 제거합니다.
> * **Q. R의 `y <- x`는 값을 즉시 복사하나요? R 4.0 이후 메모리 모델은 어떻게 달라졌나요?**
>   **A.** `y <- x`는 같은 `SEXP` 주소를 공유하고 참조 카운트만 올릴 뿐 복사하지 않으며, 수정 시점에 참조 카운트가 2 이상일 때만 복제하고 R 4.0부터는 정확한 `REFCNT` 감소로 카운트가 1이 되면 제자리 수정(Modify-in-Place)을 수행합니다.
> * **Q. 왜 실무에서는 `sapply()` 대신 `vapply()`를 강제해야 하나요?**
>   **A.** `sapply()`는 빈 입력에서 `list()`를 반환하거나 원소 길이에 따라 `matrix`로 타입을 임의 변경해 다운스트림 연산을 깨뜨리지만, `vapply()`는 `FUN.VALUE` 스키마를 검증해 지정된 원자 벡터 타입을 항상 보장하기 때문입니다.

> **Python(NumPy·SciPy·statsmodels) & 프로덕션 데이터 파이프라인 방어 노트**
> 1. **NumPy View 공유 변이 vs R Copy-on-Modify:** NumPy 슬라이스 `b = a[:3]`은 메모리를 공유하는 **View**이므로 `b[0] = 99`가 원본 `a[0]`을 오염시킵니다. 반대로 R은 `REFCNT` 기반 Copy-on-Modify로 원본을 불변 보호하므로, 파이프라인 이식 시 불필요한 방어적 복사를 빼고 단일 참조 유지로 제자리 수정을 유도하는 편이 효율적입니다.
> 2. **`0-based` 반열린 구간 vs `1-based` 닫힌 구간 및 역주행:** Python `range(0, n)`과 `a[0:n]`은 `n == 0`에서 안전히 빈 결과를 내지만, R의 `1:n`은 `n == 0`에서 `c(1L, 0L)`로 역주행하고 `x[0]`은 빈 벡터를 무소음 반환합니다. 이식 시 모든 `1:n`은 `seq_len(n)`으로, Python의 끝 원소 `x[-1]`은 `tail(x, 1L)` 또는 `x[length(x)]`로 치환해야 합니다.
> 3. **pandas `NaN` Float 승격 vs R `NA_integer_` 타입 보존:** 구형 pandas 정수 배열에 결측(`np.nan`)이 들어가면 `float64`로 강제 승격되어 53비트를 넘는 정수 ID가 손실되지만, R은 `"integer"` 내부에 `NA_integer_`(`-2^31`)를 예약해 32비트 정수 타입을 보존하므로 64비트 정밀 ID만 `2^53` 초과 여부를 점검해 `"character"`로 다루면 안전합니다.

---

## 구획 2. 열 지향 데이터 프레임, 지연 평가(NSE), 수식(`formula`)과 설계 행렬 (`1.6 → 2.8`)

---

<a id="list-matrix-and-dataframe-memory"></a>
### `1.6` [Bridge 1] 동종 버퍼 너머의 테이블 구조: list 포인터 배열, 열 우선 matrix, 열 지향 data.frame

앞선 절에서 다룬 원자 벡터(`logical`, `integer`, `double`, `character`)는 동일 타입 원소를 연속 메모리에 빈틈없이 배치해 C 벡터화 루프와 CPU 캐시 프리페칭 이점을 온전히 누립니다. 반면 실무 테이블은 사용자 ID(`integer`), 결제 금액(`double`), 고객 등급(`factor`·`character`), 활성 여부(`logical`)처럼 서로 다른 타입의 열이 한 행을 이룹니다. 이 이종(Heterogeneous) 구조를 R이 어떻게 배치하는지 이해하려면 세 컨테이너의 물리 레이아웃을 분리해야 합니다.

1. **`list` (`VECSXP` — 포인터 배열):** `list`는 연속된 `SEXP` 포인터 배열입니다. 각 슬롯이 힙에 개별 할당된 임의 타입·길이의 R 객체를 가리키므로 이종 타입과 중첩을 자유롭게 담습니다. 대신 스칼라를 하나씩 박싱하면 원소마다 `SEXP` 헤더와 포인터 역참조(Pointer Chasing)가 붙어 캐시 지역성이 떨어집니다.
2. **`matrix` (열 우선 연속 버퍼, Column-Major):** `matrix`는 물리적으로 **단일 동종 원자 벡터에 `dim = c(nrow, ncol)` 속성만 붙인 1차원 연속 버퍼**입니다. Fortran·BLAS·LAPACK 규약에 따라 **열 우선(Column-major)**으로 배치되므로 `(1, 1), (2, 1), ..., (nrow, 1)`이 연속된 뒤 다음 열 `(1, 2)`가 이어집니다. 따라서 열 집계(`colSums(m)`, `m[, j]`)는 L1/L2 캐시 라인을 순차 스캔해 극도로 빠르지만, 행 스캔(`m[i, ]`)은 매번 `nrow * sizeof(T)` 바이트를 건너뛰어 캐시 미스가 급증합니다. 또한 단일 버퍼이므로 한 셀에라도 문자열이 섞이면 행렬 전체가 `character`로 강제 변환됩니다.
3. **`data.frame` (열 지향 `list`):** `data.frame`은 내부 타입이 `typeof(df) == "list"`인 특수 `list`입니다. **모든 슬롯이 동일한 길이 `N`을 갖는 열 벡터**라는 불변식과 `row.names` 속성, `"data.frame"` 클래스가 붙습니다.
   - **열 연산 `O(N)` 지역성:** 각 열(`df[[j]]`, `df$col`)이 연속 원자 벡터이므로 열 단위 산술(`df$price * df$qty`)은 `O(N)` C 벡터 루프로 직행합니다.
   - **열 단위 Copy-on-Modify:** 열을 1개 추가·수정해도 전체 `N * P` 데이터를 복사하지 않고 길이 `P`의 포인터 배열과 변경된 열 1개만 새로 할당합니다.

프로덕션 파이프라인에서는 이 구조를 간과해 두 가지 장애가 반복 발생합니다.

- **`apply(df, 1, fn)`의 전체 문자열 변환 참사:** 행 단위 연산을 위해 `apply(df, 1, ...)`을 호출하면 내부 첫 단계로 `as.matrix(df)`가 실행됩니다. 이때 `df`에 문자열이나 `factor` 열이 1개만 있어도 **모든 수치 열까지 `character`로 강제 변환해 `N * P` 문자 행렬을 통째로 복사**한 뒤 R 인터프리터 행 루프를 돕니다. 산술 연산이 들어 있으면 타입 에러로 중단되거나, 문자열 파싱과 메모리 급증으로 지연 시간이 폭증합니다.
- **루프 내 `rbind`의 `O(N^2)` 병목:** 열 지향 구조에 `rbind(acc, row)`를 반복하면 매 회차마다 `P`개 열 전체를 재할당·복사해 `O(N^2)`으로 퇴화합니다. 대량 생성 시에는 열 벡터를 사전 할당하거나 `list`에 모은 뒤 1회 결합해야 합니다.

```r
# 1. matrix 열 우선 배치와 data.frame 열 지향 list 구조 검증
mat <- matrix(1:6, nrow = 2, ncol = 3)
stopifnot(
  typeof(mat) == "integer",
  identical(as.vector(mat), c(1L, 2L, 3L, 4L, 5L, 6L)),
  identical(mat[, 2], c(3L, 4L))
)

df <- data.frame(
  user_id = c("u01", "u02", "u03"),
  price = c(100, 250, 400),
  qty = c(2L, 1L, 3L),
  stringsAsFactors = FALSE
)
stopifnot(
  typeof(df) == "list",
  is.data.frame(df),
  identical(lengths(df), c(user_id = 3L, price = 3L, qty = 3L))
)

# 2. 장애 재현: 문자열 열이 1개 섞인 data.frame에 apply(df, 1, ...) 호출 시
#    as.matrix(df)가 전 열을 character로 변환해 산술 에러 유발
forced_mat <- as.matrix(df)
stopifnot(typeof(forced_mat) == "character")

apply_failed <- tryCatch(
  {
    apply(df, 1, function(row) sum(row[c("price", "qty")]))
    FALSE
  },
  error = function(e) nzchar(conditionMessage(e))
)
stopifnot(apply_failed)

# 3. 방어 패턴: 열 지향 벡터 연산 및 수치 열 슬라이싱 후 rowSums() 사용
df$total <- df$price * df$qty
num_only <- df[, c("price", "qty"), drop = FALSE]
stopifnot(
  identical(df$total, c(200, 250, 1200)),
  identical(unname(rowSums(num_only)), c(102, 251, 403))
)
```

---

<a id="subsetting-brackets-and-factor-pitfalls"></a>
### `2.0` 부분집합 추출 불변식(`[` vs `[[` vs `$`)과 factor 정수 레벨 인코딩 함정

컨테이너 구조 위에서 데이터를 꺼내는 세 연산자(`[`, `[[`, `$`)와 `factor`의 내부 표현은 테스트를 통과한 코드가 운영 데이터에서만 조용히 값을 변조하거나 `NULL` 크래시를 내는 주원인입니다.

1. **컨테이너 유지 `[` vs 껍질 벗김 `[[`:**
   - 리스트 스타일 `df[cols]`는 항상 바깥 `data.frame` 컨테이너를 유지합니다. `cols` 길이가 1개여도 1열짜리 `data.frame`을 반환합니다.
   - `df[[col]]`은 바깥 컨테이너를 1겹 벗겨 내부 열 벡터 자체를 꺼내며, 기본값이 정확 일치(`exact = TRUE`)입니다.
2. **`drop = TRUE` 기본값 참사와 `drop = FALSE` 불변식:**
   - 2차원 슬라이싱 `df[rows, cols]`의 기본값은 `drop = TRUE`입니다. **선택 열이 1개(`length(cols) == 1`)가 되는 순간 `data.frame` 껍질을 벗겨 1차원 원자 벡터로 차원을 붕괴**시킵니다(행렬은 `length(rows) == 1`일 때도 붕괴).
   - 동적 피처 선택으로 `cols`가 넘어올 때 평소 3개 열에서는 정상 동작하다가, 특정 입력에서 1개 열만 남으면 반환값이 벡터로 바뀌면서 후속 `nrow(sub)`는 `NULL`이 되고 `colMeans(sub)`는 차원 부족 에러를 내며 배치를 중단시킵니다. 프로그래밍 방식의 모든 2차원 슬라이싱에는 반드시 **`df[rows, cols, drop = FALSE]`**를 고정해야 합니다.
3. **`$` 연산자의 부분 일치(`exact = FALSE`) 오추출 함정:**
   - `df$col`은 부분 접두사 일치를 허용합니다. `user_id` 열만 있을 때 `df$us`를 호출하면 경고 없이 `user_id`를 꺼내다가, 추후 `user_score` 열이 추가되는 순간 접두사 충돌로 **`NULL`을 반환**하며 장애를 일으킵니다. 운영 코드에서는 정확 일치가 보장되는 `df[[col_name]]`이나 `df[, col_name, drop = FALSE]`를 사용해야 합니다.
4. **`factor` 정수 코드 인코딩과 숫자 복원 참사:**
   - `factor`는 문자열 배열이 아니라 **`typeof(f) == "integer"`인 정수 코드 벡터에 사전순으로 정렬된 문자열 테이블 `levels` 속성을 붙인 구조**입니다.
   - 숫자 문자열 `"10"`, `"20"`, `"100"`이 담긴 `factor`에 `as.numeric(f)`를 직접 호출하면 `levels`를 거치지 않고 **내부 정수 코드**를 그대로 읽습니다. 사전순에서는 `"10" < "100" < "20"`이므로 경고 한 줄 없이 **`c(1, 3, 2)`**라는 변조된 숫자가 반환됩니다.
   - 정석 복원은 `levels(f)` 문자열 테이블을 먼저 수치 변환한 뒤 정수 코드 `f`로 인덱싱하는 **`as.numeric(levels(f))[f]`**입니다. 이는 `N`개 전체 문자열 변환(`as.character(f)`)과 달리 고유 레벨 `K`개만 파싱해 메모리와 시간 모두 효율적입니다.

```r
# 1. drop = TRUE 차원 붕괴 참사와 drop = FALSE 불변식 검증
metrics <- data.frame(a = c(1, 2, 3), b = c(4, 5, 6))
dynamic_cols <- c("a")

dropped <- metrics[, dynamic_cols] # drop = TRUE 기본값 -> 벡터 붕괴
stopifnot(is.null(dim(dropped)), is.null(nrow(dropped)), is.atomic(dropped))

drop_failed <- tryCatch(
  {
    colMeans(dropped)
    FALSE
  },
  error = function(e) nzchar(conditionMessage(e))
)
stopifnot(drop_failed)

preserved <- metrics[, dynamic_cols, drop = FALSE]
stopifnot(
  is.data.frame(preserved),
  nrow(preserved) == 3L,
  identical(colnames(preserved), "a"),
  identical(unname(colMeans(preserved)), 2)
)

# 2. $ 부분 일치 오작동 vs [[ 정확 일치 검증
users <- data.frame(user_id = c(101L, 102L))
stopifnot(
  identical(users$us, c(101L, 102L)),
  is.null(users[["us"]])
)
users$user_score <- c(90, 95) # 접두사 충돌 발생 순간 기존 코드가 NULL 반환
stopifnot(is.null(users$us))

# 3. factor 내부 정수 코드 참사와 정석 복원
raw_nums <- factor(c("10", "20", "100", "20"))
stopifnot(
  typeof(raw_nums) == "integer",
  identical(levels(raw_nums), c("10", "100", "20")),
  identical(as.numeric(raw_nums), c(1, 3, 2, 3)) # 경고 없는 데이터 변조
)

restored <- as.numeric(levels(raw_nums))[raw_nums]
stopifnot(identical(restored, c(10, 20, 100, 20)))

# 비정상 문자 레벨 포함 시 강제 변환 경고 포착 검증
dirty_fac <- factor(c("10", "N/A", "100"))
warn_caught <- tryCatch(
  {
    as.numeric(levels(dirty_fac))[dirty_fac]
    FALSE
  },
  warning = function(w) nzchar(conditionMessage(w))
)
stopifnot(warn_caught)
```

---

<a id="lexical-scoping-promises-and-nse"></a>
### `2.4` 렉시컬 스코핑, 약속 객체(Promise) 지연 평가, 그리고 비표준 평가(NSE)의 원리와 경계

R의 함수 호출과 `subset()`, `with()` 같은 DSL 함수는 호출 전 인자 평가 방식이 주류 언어와 다릅니다. 이 평가 모델의 내부 메커니즘을 모르면 클로저 팩토리 루프가 마지막 값만 기억하거나 라이브러리 함수가 엉뚱한 열을 읽는 버그를 피할 수 없습니다.

1. **렉시컬 스코핑 (Lexical Scoping)과 전역 누출:**
   - R 함수는 호출 위치가 아니라 **정의된 환경(Enclosing Environment)**을 기억합니다. 본문 자유 변수는 `실행 프레임 → 정의 환경 → .GlobalEnv → 검색 경로` 순으로 조회됩니다. 함수 시그니처에 누락된 변수가 대화형 세션의 전역 환경에 우연히 존재하면 개발 PC에서는 통과하다가 격리된 워커에서 `object not found`로 실패합니다.
2. **약속 객체(`Promise`: AST + 환경 + 캐시 슬롯)와 지연 평가:**
   - R 함수 인자는 호출 시 값으로 계산되지 않고 **약속 객체(`PROMSXP`)**로 전달됩니다. `Promise`는 **(a) 미평가 표현식 AST**, **(b) 호출자 환경 포인터**, **(c) 캐시 슬롯** 세 칸으로 구성됩니다. 본문이 인자를 처음 읽는 시점에 호출자 환경에서 AST가 평가되어 캐시에 저장되고 이후 재사용됩니다.
   - **클로저 팩토리 루프의 `force()` 필수성:** `make_scaler <- function(k) function(x) x * k`를 `for (i in 1:3)`에서 호출하면 `make_scaler`가 `k`를 읽지 않고 클로저를 반환하므로 `k`가 `i`를 가리키는 **미평가 `Promise`**로 남습니다. 루프 종료로 `i`가 `3`이 된 뒤 클로저가 처음 호출되면 `Promise`가 그제야 평가되어 **모든 함수가 `k = 3`으로 고정되는 장애**가 발생합니다. 팩토리 내부에서 **`force(k)`**를 호출해야 루프 각 단계에서 `Promise`가 즉시 평가·고정됩니다.
3. **비표준 평가 (NSE: `substitute()` + `eval(..., enclos)`):**
   - 인자가 미평가 `Promise`로 넘어오므로 `substitute(arg)`는 평가 없이 **원본 표현식 AST**를 추출합니다. 이어서 `eval(ast, envir = df, enclos = parent.frame())`을 호출하면 심볼을 `df` 열에서 먼저 찾고(Data Masking), 없는 심볼만 `enclos` 환경에서 조회합니다.

NSE는 대화형 탐색에는 편리하지만 라이브러리 내부에서 사용하면 심각한 경계 충돌을 유발합니다.

- **열 이름-매개변수 그림자 가림(Shadowing):** `leaky <- function(df, threshold) subset(df, score > threshold)`처럼 작성했을 때 입력 `df`에 `threshold`라는 열이 추가되면 `subset()`이 `df`를 우선 마스킹해 인자 `threshold` 대신 **`df$threshold` 열과 비교**합니다.
- **간접 변수 전달 실패 및 SE/NSE 분리 원칙:** 조건 문자열이나 표현식 변수를 `subset(df, cond)`로 넘기면 `substitute(cond)`가 `cond` 심볼 자체를 캡처해 실패합니다. 따라서 **외부 사용자 진입점에만 NSE를 두고, 내부 모듈·라이브러리는 반드시 표준 평가(SE: `df[df[[col]] > threshold, , drop = FALSE]`)로 격리**해야 합니다.

```r
# 1. 클로저 팩토리 루프의 Promise 지연 평가 함정과 force() 방어
make_broken <- function(k) function(x) x * k
make_fixed <- function(k) {
  force(k) # 반환 전 Promise 즉시 평가로 현재 값 고정
  function(x) x * k
}

broken_list <- vector("list", 3)
fixed_list <- vector("list", 3)
for (i in 1:3) {
  broken_list[[i]] <- make_broken(i)
  fixed_list[[i]] <- make_fixed(i)
}

stopifnot(
  identical(vapply(broken_list, function(f) f(10), numeric(1)), c(30, 30, 30)),
  identical(vapply(fixed_list, function(f) f(10), numeric(1)), c(10, 20, 30))
)

# 2. substitute() + eval() NSE 구현과 열 이름 그림자 가림 장애 재현
mini_filter <- function(df, expr) {
  ast <- substitute(expr)
  keep <- eval(ast, envir = df, enclos = parent.frame())
  df[!is.na(keep) & keep, , drop = FALSE]
}

events <- data.frame(score = c(5, 15, 25), threshold = c(100, 100, 10))
limit <- 10
stopifnot(identical(mini_filter(events, score > limit)$score, c(15, 25)))

# 함수 인자(threshold = 10)가 df$threshold 열에 의해 가려지는 장애
leaky_wrapper <- function(df, threshold) subset(df, score > threshold)
shadowed <- leaky_wrapper(events, threshold = 10)
stopifnot(nrow(shadowed) == 1L, identical(shadowed$score, 25))

cond_str <- "score > 10"
nse_failed <- tryCatch(
  {
    subset(events, cond_str)
    FALSE
  },
  error = function(e) nzchar(conditionMessage(e))
)
stopifnot(nse_failed)

# 3. 방어 패턴: 내부 함수는 표준 평가(SE)로 격리
safe_filter_gt <- function(df, col_name, threshold) {
  stopifnot(is.character(col_name), length(col_name) == 1L, col_name %in% names(df))
  vals <- df[[col_name]]
  df[!is.na(vals) & vals > threshold, , drop = FALSE]
}
stopifnot(identical(safe_filter_gt(events, "score", 10)$score, c(15, 25)))
```

---

<a id="wilkinson-rogers-formula-and-model-matrix"></a>
### `2.8` 통계 모델링의 컴파일러: Wilkinson-Rogers 수식(y ~ x1 * x2)과 설계 행렬(model.matrix)

`lm()`과 `glm()` 같은 통계 추정기는 내부 QR·SVD 분해를 위해 순수 `double` 설계 행렬 `X`(`n x p`)와 반응 벡터 `y`만 받습니다. 반면 원천 `data.frame`에는 결측치 `NA`, 범주형 `factor`, 교호작용, 다항 변환이 혼재합니다. R은 이를 **`formula` → `terms()` → `model.frame()` → `model.matrix()`** 4단계 컴파일러로 변환합니다.

1. **`formula` 객체 (`~`의 NSE 캡처 및 수식 대수):**
   - `~` 연산자는 좌변·우변 표현식을 평가하지 않고 `call` AST(`class = "formula"`)와 정의 환경(`.Environment`)으로 묶습니다.
   - **핵심 연산자:** `+`는 항 추가, `:`는 교호작용(`x1:x2`), `*`는 주효과와 교호작용 전개(`x1 * x2` → `x1 + x2 + x1:x2`), `- 1` 또는 `0 +`는 절편 제거를 뜻합니다.
   - **`^` 흡수 함정과 `I()` 보호:** 수식 대수에서 `^k`는 산술 거듭제곱이 아니라 **`k`차 이하 교호작용 전개**(`(a + b)^2 == a + b + a:b`)입니다. 따라서 `y ~ x + x^2`라고 쓰면 `x^2`가 `x:x`로 해석된 뒤 자기 교호작용 멱등 법칙에 의해 `x`로 축약되어 **2차항이 경고 없이 완전히 소실**됩니다. 실제 거듭제곱이나 산술 덧셈(`I(a + b)`)을 쓰려면 반드시 `I(...)`로 감싸야 합니다.
2. **`terms()` (구문 전개 및 메타데이터 컴파일):**
   - `terms(formula, data)`는 `*`, `^`, `.`을 전개해 항을 정렬하고, 추론 시 동일 스키마를 재현하도록 변수 타입(`dataClasses`)과 변환식(`predvars`)을 기록합니다.
3. **`model.frame()` (`NA` 처리: `na.omit` vs `na.exclude`):**
   - 두 `na.action` 모두 결측 행을 제거해 `nrow(X)`를 `N_complete`로 줄입니다. 차이는 **후속 `fitted()`·`residuals()` 길이**입니다. `na.omit`은 줄어든 길이 `N_complete` 벡터를 반환해 원본 `data.frame`과 행 번호가 어긋나거나 재활용 오염을 일으킵니다. 반면 **`na.exclude`**는 제거된 행 위치 메타데이터를 남겨 `fitted()`·`residuals()`가 결측 위치에 `NA`를 복원하므로 **원본 행 길이 `N`과 1:1 정렬을 보존**합니다.
4. **`model.matrix()` (`X` 생성과 `contr.treatment`의 다중공선성 방어):**
   - 최종 설계 행렬 `X`(`double` 행렬)를 조립할 때, 절편 열(`(Intercept) = 1`)이 있는 상태에서 `K`개 범주를 `K`개 원-핫 열로 펼치면 `D_1 + ... + D_K = 1`이 성립해 **완전 다중공선성(`rank(X) < ncol(X)`)**이 발생하고 `X^T X`가 특이 행렬이 됩니다. 이를 막기 위해 R은 `contr.treatment`로 기준 범주 1개를 제거해 **`K - 1`개 가변수 열**만 생성합니다. 반대로 `0 + grp`처럼 절편을 끄면 기준 범주와 충돌할 상수 열이 없으므로 첫 범주가 `K`개 열 전체로 풀 랭크(`rank(X) == ncol(X)`) 확장됩니다.

실시간 추론 서비스에서는 **단일 범주 배치 붕괴**를 반드시 방어해야 합니다. 학습 시 `A, B, C` 3수준이던 범주가 추론 요청 배치에서 우연히 `"A"` 1종만 들어왔을 때 `model.matrix(~ grp, batch)`를 새로 컴파일하면 `2개 이상 레벨 필요` 에러로 API가 중단됩니다. 반드시 학습된 **`delete.response(terms(fit))`와 `fit$xlevels`**를 함께 직렬화해 넘겨야 동일한 `K - 1` 열 구조가 유지됩니다.

```r
# 1. y ~ x + x^2 흡수 함정 vs I(x^2) 산술 보호 검증
df_poly <- data.frame(y = c(2, 5, 10, 17), x = c(1, 2, 3, 4))
X_collapsed <- model.matrix(y ~ x + x^2, data = df_poly)
X_quadratic <- model.matrix(y ~ x + I(x^2), data = df_poly)

stopifnot(
  identical(colnames(X_collapsed), c("(Intercept)", "x")), # x^2 소실
  ncol(X_collapsed) == 2L,
  identical(colnames(X_quadratic), c("(Intercept)", "x", "I(x^2)")),
  identical(unname(X_quadratic[, "I(x^2)"]), c(1, 4, 9, 16))
)

# 2. contr.treatment(K - 1) 풀 랭크 불변식 vs K개 원-핫 + 절편 랭크 붕괴
df_cat <- data.frame(
  y = c(10, 12, 20, 22, 30, 31),
  grp = factor(c("A", "A", "B", "B", "C", "C"))
)
X_with_int <- model.matrix(~ grp, data = df_cat)
X_no_int <- model.matrix(~ 0 + grp, data = df_cat)

stopifnot(
  identical(colnames(X_with_int), c("(Intercept)", "grpB", "grpC")),
  qr(X_with_int)$rank == ncol(X_with_int),
  identical(colnames(X_no_int), c("grpA", "grpB", "grpC")),
  qr(X_no_int)$rank == ncol(X_no_int)
)

X_redundant <- cbind("(Intercept)" = 1, X_no_int)
stopifnot(ncol(X_redundant) == 4L, qr(X_redundant)$rank == 3L) # Rank 1 부족

# 3. na.omit vs na.exclude 길이 보존 및 단일 레벨 배치 방어
df_na <- data.frame(y = c(1, 2, NA, 4), x = c(1, 2, 3, 4))
fit_omit <- lm(y ~ x, data = df_na, na.action = na.omit)
fit_excl <- lm(y ~ x, data = df_na, na.action = na.exclude)

stopifnot(
  length(fitted(fit_omit)) == 3L,
  length(fitted(fit_excl)) == nrow(df_na),
  is.na(fitted(fit_excl)[3L])
)

fit_cat <- lm(y ~ grp, data = df_cat)
single_batch <- data.frame(grp = factor("A"))

lvl_failed <- tryCatch(
  {
    model.matrix(~ grp, data = single_batch)
    FALSE
  },
  error = function(e) nzchar(conditionMessage(e))
)
stopifnot(lvl_failed)

pred_terms <- delete.response(terms(fit_cat))
X_infer <- model.matrix(pred_terms, data = single_batch, xlev = fit_cat$xlevels)
stopifnot(
  identical(colnames(X_infer), c("(Intercept)", "grpB", "grpC")),
  identical(unname(X_infer[1L, ]), c(1, 0, 0))
)
```

---

### 구획 2 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **`matrix` vs `data.frame`** | `matrix`는 열 우선 단일 원자 버퍼, `data.frame`은 동일 길이 열 벡터 `list` (`O(N)` 열 연산) | 문자열 1열이 있는 `df`에 `apply(df, 1, ...)` 실행 시 전체가 `character` 행렬로 복사·변환되어 타입 에러 및 지연 급증 | 행 루프 대신 열 지향 벡터 연산 또는 수치 열만 슬라이싱한 `rowSums(df[, cols, drop = FALSE])` 사용 |
| **`[` · `[[` · `$` & `drop`** | `[`는 컨테이너 유지, `[[`는 단일 원소 껍질 벗김, `df[i, j]`는 기본 `drop = TRUE` | 동적 열 `df[, cols]`에서 `cols` 길이가 `1`이 되면 벡터로 붕괴해 `nrow()`가 `NULL`이 되고, `df$us`는 유사 열 추가 시 `NULL` 반환 | 2D 슬라이스에 **`drop = FALSE`** 강제, 열 추출은 정확 일치가 기본인 `df[[col]]` 사용 |
| **`factor` 내부 인코딩** | `integer` 코드 벡터(`1..K`) + 사전순 `levels` 문자 테이블 | `"10", "20", "100"`이 담긴 `factor`에 `as.numeric(f)` 호출 시 경고 없이 레벨 코드 `1, 3, 2`로 데이터 손상 | **`as.numeric(levels(f))[f]`**로 `levels`를 먼저 수치 파싱한 뒤 정수 인덱싱으로 복원 |
| **`Promise` 지연 평가 & `NSE`** | 인자는 `AST + 환경 + 캐시` `Promise`로 전달, `substitute()` + `eval(..., envir = df)` 마스킹 | 루프 클로저 팩토리가 마지막 루프 값을 공유하거나, `subset()` 내부에서 `df` 열 이름이 함수 인자를 가림(Shadowing) | 팩토리 내부 **`force(k)`**로 `Promise` 즉시 평가 고정, 내부 함수는 표준 평가(`df[[col]]`)로 격리 |
| **`formula` & `model.matrix`** | `formula` → `terms()` → `model.frame()` → `model.matrix()`, `contr.treatment`로 `K - 1` 가변수 생성 | `y ~ x + x^2`에서 2차항 소실, `na.omit` 사용 시 예측 길이 불일치, 단일 범주 배치에서 `contrasts` 에러로 API 중단 | 산술 식은 **`I(x^2)`** 보호, 행 정렬 보존은 **`na.exclude`**, 추론 시 학습된 `terms`와 `xlevels` 함께 전달 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `data.frame`은 내부적으로 `list`인데 왜 `apply(df, 1, sum)`만 호출하면 성능이 급락하고 숫자가 문자로 바뀌나요?**
>   **A.** `apply()`가 2차원 원자 배열을 전제하므로 내부에서 `as.matrix(df)`를 먼저 실행해 문자열 열이 1개라도 있으면 전 열을 `character` 단일 버퍼로 복사·강제 변환한 뒤 R 인터프리터 행 루프를 돌기 때문입니다.
> * **Q. `df[, cols]`에서 `drop = FALSE`를 빼먹으면 테스트를 통과하고도 운영에서 장애가 나는 이유는 무엇인가요?**
>   **A.** 기본값 `drop = TRUE`가 `length(cols) >= 2`일 때는 `data.frame`을 유지하다가 런타임 필터 결과 열이 1개로 줄어드는 순간에만 차원을 벗겨 1차원 벡터를 반환해 `nrow()`나 `colMeans()`를 깨뜨리기 때문입니다.
> * **Q. R의 `Promise` 지연 평가가 클로저 팩토리 루프에서 만드는 버그는 왜 발생하며 `force()`는 무엇을 바꾸나요?**
>   **A.** 팩토리가 인자를 읽지 않고 내부 클로저를 반환하면 인자가 루프 변수 환경을 가리키는 미평가 `Promise`로 남았다가 루프 종료 뒤 마지막 값으로 한꺼번에 평가되지만, `force()`를 호출하면 반환 전 AST를 평가해 `Promise` 캐시 슬롯에 현재 값을 즉시 고정합니다.
> * **Q. `y ~ x + x^2`가 2차항을 잃는 이유와 `model.matrix`가 `K`개 범주형 변수에서 `K - 1`개 열만 남기는 수학적 이유는 무엇인가요?**
>   **A.** 수식 파서가 `^2`를 교호작용 전개(`x:x` → `x`)로 흡수하기 때문에 `I(x^2)`로 보호해야 하며, `model.matrix`는 절편 열(`1`)과 `K`개 원-핫 열의 합이 일치하는 완전 다중공선성(`rank(X) < ncol(X)`)을 피하려 `contr.treatment`로 기준 범주 1개를 제거합니다.

> **Python(NumPy·SciPy·statsmodels) & 프로덕션 데이터 파이프라인 방어 노트**
> 1. **`pandas`의 `df[cols]` vs `df[col]` 차원 붕괴와 `axis=1` 함정:** `pandas`에서도 문자열 1개를 넘긴 `df["a"]`는 1차원 `Series`를, 리스트를 넘긴 `df[["a"]]`는 2차원 `DataFrame`을 반환해 R의 `drop = TRUE`와 같은 차원 붕괴가 일어납니다. 동적 열 슬라이싱 시 `df[list(cols)]`로 2차원 불변식을 지키고, 행 단위 Python 루프를 도는 `df.apply(fn, axis=1)` 대신 벡터 연산을 사용해야 합니다.
> 2. **`pd.get_dummies(drop_first=False)`의 가변수 함정과 스키마 드리프트:** `pd.get_dummies()`는 기본값이 `drop_first=False`여서 `K`개 열을 모두 생성합니다. 이를 절편이 포함된 무규제 OLS/GLM에 넣으면 `X^T X`가 특이 행렬이 되므로 `drop_first=True` 또는 `OneHotEncoder(drop="first")`를 쓰고, 추론 배치 누락 범주 방어를 위해 `CategoricalDtype`이나 인코더 아티팩트에 학습 `categories`를 고정해야 합니다.
> 3. **`statsmodels` 저수준 API의 절편(`add_constant`) 누락과 `has_constant="add"`:** R `lm()`이나 `patsy`/`formulaic`(`smf.ols`)은 절편 열을 자동 생성하지만 `sm.OLS(y, X)`는 절편을 넣지 않으므로 `sm.add_constant(X)`가 필수입니다. 특히 단일 행이나 상수 피처 추론 배치에서는 기본 `has_constant="skip"`이 상수 열 존재로 오판해 절편을 빠뜨리므로 반드시 `sm.add_constant(X_batch, has_constant="add")`를 명시해야 합니다.

---

# Part 2. 확률 추정, 정규화, 선형·일반화선형 회귀 모델링과 진단

## 구획 3. 표본 분포, 수치 안정 온라인 집계, 베이즈 추론과 MLE/MAP 정규화 (`3.2 → 4.4`)

---

<a id="lln-clt-and-confidence-intervals"></a>
### `3.2` [Bridge 2] 데이터 행렬에서 확률 생성 모델로: 대수의 법칙(LLN), 중심극한정리(CLT), 95% 신뢰구간의 불변식

Part 1의 정적 데이터 행렬 `X`를 실제 서비스 의사결정에 연결하려면, 관측된 `n`개의 행이 확률 생성 과정(DGP)에서 추출된 유한 표본임을 전제해야 합니다. 이를 놓치면 단일 배치 평균을 참값으로 착각하거나, 개별 데이터의 산포(`SD`)와 추정량의 불확실성(`SE`)을 혼동해 실험 조기 종료와 카나리 배포 오판 장애를 일으킵니다.

표본평균의 수렴 한계부터 표준오차의 스케일링, 그리고 빈도주의 신뢰구간의 정확한 해석까지 수식을 따라가며 차례로 살펴보겠습니다.

1. **대수의 법칙(LLN)과 코시(Cauchy) 분포의 발산 경계**
   독립 동분포(i.i.d.) 확률변수 `X_1, ..., X_n`의 1차 절대 적률이 유한(`E[|X|] < ∞`)하고 모평균이 `μ = E[X]`일 때, 표본평균 `X_bar_n = (1/n) ∑_{i=1}^n X_i`는 `n → ∞`에 따라 `μ`로 수렴합니다. 반면 **모평균 자체가 존재하지 않는 중꼬리 분포**에서는 LLN이 깨집니다. 대표적인 경계인 코시 분포 `Cauchy(x_0, γ)`의 밀도함수 `f(x) = 1 / (π γ (1 + ((x - x_0)/γ)^2))`는 꼬리가 `1/x^2`로 느리게 감쇠해 `∫_{-∞}^∞ |x| f(x) dx = ∞`로 발산합니다. 특성함수 `φ_X(t) = exp(i x_0 t - γ|t|)`를 대입하면 표본평균의 특성함수도 `(φ_X(t/n))^n = exp(i x_0 t - γ|t|)`로 동일하므로, `50,000`개를 평균 내어도 `1`개 표본과 분포가 같아 수렴하지 않고 요동칩니다.

2. **중심극한정리(CLT)와 `SD` vs `SE` 4배 법칙**
   모평균 `μ`와 분산 `σ^2`이 유한(`0 < σ^2 < ∞`)하면 지수분포 `Exp(λ)`처럼 비대칭이 극심한 모집단에서도 표본평균은 대표본에서 정규분포로 수렴합니다: `√n (X_bar_n - μ) / σ ->d N(0, 1)`, 즉 `X_bar_n ~ N(μ, σ^2 / n)`.
   여기서 **표준편차(`SD = σ`)**는 개별 관측치가 `μ` 주위에 퍼진 모집단 내재 산포로 `n`이 커져도 줄지 않지만, **표준오차(`SE = σ / √n`)**는 표본평균 추정량의 변동성입니다. `SE`가 `1 / √n`에 비례하므로 오차 한계를 절반(`0.5배`)으로 줄이려면 **표본 수 `n`을 `4배` 늘려야** 합니다.

3. **95% 신뢰구간(CI)의 빈도주의 불변식과 `t` 보정**
   신뢰구간 `[X_bar - c · SE, X_bar + c · SE]`에서 **참 모수 `μ`는 고정된 상수**이고 무작위성은 표본마다 바뀌는 구간 `[L, U]`에 있습니다. 95% 신뢰구간이란 관측된 단일 구간에 `μ`가 있을 확률이 `95%`라는 뜻이 아니라, **동일 절차를 무한 반복해 생성한 무작위 구간 중 `95%`가 고정된 참값 `μ`를 포착한다**는 빈도주의 보장입니다. 또한 미지 분산 `σ^2` 대신 표본표준편차 `s`를 쓰면 `(X_bar - μ) / (s / √n)`이 자유도 `n - 1`인 Student `t_{n-1}` 분포를 따르므로, 소표본(`n = 10`)에서 `1.96` 대신 `qt(0.975, df = n - 1)`(`≈ 2.2622`)을 써야 95% 포착률을 지킬 수 있습니다.

이 수식적 성질을 간과할 때 실제 프로덕션 환경에서 자주 발생하는 장애 시나리오와 트레이드오프는 다음과 같습니다.

- **중꼬리 지연 지표의 평균 착시**: 패킷 손실 재전송 지연이나 극단 손실이 코시·파레토(`α <= 1`) 꼬리를 띠면 수십만 건 로그의 산술 평균도 예측 불가능하게 튑니다. 이런 지표에는 평균과 CI 대신 중앙값·p99 분위수를 써야 합니다.
- **`SD`·`SE` 혼동 및 소표본 `1.96` 남용**: 대시보드에 `SD` 대신 `SE`를 그리면 트래픽이 큰 그룹의 산포가 `0`처럼 보여 사용자 체감 지연 편차를 은폐하며, 소표본(`n = 10`) 카나리 배포에 `1.96`을 하드코딩하면 실제 미포착률(오탐 위험)이 `5%`에서 `8%` 이상으로 뜁니다.

```r
set.seed(42)

# 1. LLN 수렴(정규) vs 발산(코시)
n_lln <- 50000L
x_norm <- rnorm(n_lln, mean = 5, sd = 2)
x_cauchy <- rcauchy(n_lln, location = 5, scale = 1)
idx <- c(100L, 1000L, 10000L, 50000L)
norm_run <- cumsum(x_norm)[idx] / idx
cauchy_run <- cumsum(x_cauchy)[idx] / idx
cat("Normal means:", round(norm_run, 4), "| Cauchy means:", round(cauchy_run, 4), "\n")
stopifnot(abs(norm_run[4] - 5.0) < 0.05, abs(cauchy_run[4] - 5.0) > 1.0)

# 2. 비대칭 Exp(1) CLT 수렴 및 SE 4배 규칙
n_clt <- 40L
exp_means <- replicate(5000L, mean(rexp(n_clt, rate = 1)))
cat("Exp(1) CLT mean:", round(mean(exp_means), 4), "| var:", round(var(exp_means), 4), "\n")
stopifnot(abs(mean(exp_means) - 1.0) < 0.02, abs(var(exp_means) - 1 / n_clt) < 0.002)
stopifnot(abs((2.0 / sqrt(400)) / (2.0 / sqrt(100)) - 0.5) < 1e-12)

# 3. 10,000회 몬테카를로 95% CI 포착률 검증 (n=10: z=1.96 vs Student t)
n_trials <- 10000L; n_small <- 10L; mu_true <- 10.0
t_crit <- qt(0.975, df = n_small - 1L)
sims <- matrix(rnorm(n_trials * n_small, mu_true, 3.0), nrow = n_trials)
means <- rowMeans(sims)
ses <- apply(sims, 1, sd) / sqrt(n_small)
cov_z <- mean(abs(means - mu_true) <= 1.96 * ses)
cov_t <- mean(abs(means - mu_true) <= t_crit * ses)
cat(sprintf("n=10 coverage -> z(1.96): %.4f | t(df=9): %.4f\n", cov_z, cov_t))
stopifnot(cov_z < 0.93, abs(cov_t - 0.95) < 0.01)
```

---

<a id="bessel-correction-and-welford-variance"></a>
### `3.6` 자유도 소모와 베셀 보정(n - 1), 유효숫자 소실(Catastrophic Cancellation), Welford 온라인 분산

스트리밍 지표와 분산 샤드에서 표본 분산을 계산할 때 두 가지 함정이 겹칩니다. 표본평균을 쓰면서 `n`으로 나누는 과소추정 편향과, 1-패스로 끝내려다 교과서 항등식 `mean(x^2) - mean(x)^2`가 부동소수점 유효숫자를 잃고 `0` 또는 음수 분산을 뱉는 수치 재앙입니다.

자유도 소모와 유효숫자 소실이 발생하는 원리, 그리고 이를 피하는 온라인·분산 점화식의 유도 과정은 세 단계로 정리됩니다.

1. **자유도 소모와 베셀 보정(`n - 1`) 유도**
   모평균 `μ` 기준 편차 제곱합을 표본평균 `X_bar`를 기준으로 분해하면 다음과 같습니다:
   - `∑_{i=1}^n (X_i - μ)^2 = ∑_{i=1}^n ((X_i - X_bar) + (X_bar - μ))^2`
   - `= ∑_{i=1}^n (X_i - X_bar)^2 + 2(X_bar - μ) ∑_{i=1}^n (X_i - X_bar) + n(X_bar - μ)^2`
   여기서 `∑(X_i - X_bar) = 0`이므로 교차항이 사라져 `∑(X_i - X_bar)^2 = ∑(X_i - μ)^2 - n(X_bar - μ)^2`가 됩니다. 양변에 기댓값을 취하고 `E[(X_i - μ)^2] = σ^2`, `Var(X_bar) = σ^2 / n`을 대입하면:
   - `E[∑_{i=1}^n (X_i - X_bar)^2] = n σ^2 - n(σ^2 / n) = (n - 1) σ^2`
   따라서 `n`으로 나누면 `((n - 1) / n) σ^2`만큼 작아지며, `n - 1`로 나누어야 비편향 분산 `E[s^2] = σ^2`가 됩니다. 잔차 `n`개가 `∑(X_i - X_bar) = 0`이라는 선형 제약 `1`개에 묶이므로 자유도가 `1` 소모되어 `n - 1`이 됩니다. 다만 `s^2`이 비편향이어도 제곱근 `√(·)`이 오목 함수이므로 젠센 부등식에 의해 `E[s] <= √(E[s^2]) = σ`가 되어 표본표준편차 `s` 자체는 소폭의 하향 편향을 가집니다.

2. **유효숫자 소실(Catastrophic Cancellation)**
   IEEE 754 `double`(정밀도 53비트·명시적 가수부 52비트, 약 15~17십진 자리)에서 `x = 1e9 + c(1, 2, 3)`의 제곱 `x^2`는 `1e18` 수준입니다. `1e18` 근처의 인접 표현 간격(ULP)은 `128`에 달하므로 작은 변동 `+1, +2, +3`의 제곱 항이 반올림에 묻혀 버립니다. 결국 거의 같은 두 거대 실수 `mean(x^2)`와 `mean(x)^2`를 뺄 때 유효숫자가 증발해 `0`이나 음수 분산(`-341.33`)이 발생합니다.

3. **Welford 1-패스 알고리즘과 Chan 병렬 샤드 병합**
   메모리에 전체 표본을 쌓지 않고도 오프셋을 즉시 상쇄하려면 누적 평균과의 편차만 곱하는 **Welford 점화식**을 씁니다:
   - `n <- n + 1`, `delta1 <- x - mean`, `mean <- mean + delta1 / n`, `delta2 <- x - mean`, `M2 <- M2 + delta1 * delta2` (`s^2 = M2 / (n - 1)`).
   또한 분산 처리 환경에서 두 샤드 `A(n_A, mean_A, M2_A)`, `B(n_B, mean_B, M2_B)`를 합칠 때는 **Chan 공식**을 적용합니다:
   - `n_AB = n_A + n_B`, `delta = mean_B - mean_A`, `mean_AB = mean_A + delta * (n_B / n_AB)`, `M2_AB = M2_A + M2_B + delta^2 * (n_A * n_B / n_AB)`.

이러한 수치 불안정성과 자유도 누락은 실제 데이터 파이프라인에서 다음과 같은 장애와 설계 트레이드오프로 이어집니다.

- **고기준 오프셋 파이프라인 크래시**: Unix epoch 밀리초(`~1.7e12`)나 센서 오프셋을 SQL/UDF에서 `(SUM(x^2) - SUM(x)^2 / n) / (n - 1)`로 집계하면 음수 분산이 나와 후속 `sqrt(var)`에서 `NaN`이 전파되고 이상 탐지가 멈춥니다.
- **메모리 vs 정확도 트레이드오프**: 2-패스 중앙화 계산은 전체 버퍼가 필요하지만, Welford와 Chan 병합은 `O(1)` 상태(`n, mean, M2`)만으로 스트리밍·분산 집계와 높은 수치 정확도를 동시에 만족합니다.

```r
set.seed(42)

# 1. 베셀 보정 검증 (n=5, true var = 4.0)
n_b <- 5L; reps <- 20000L
mat <- matrix(rnorm(reps * n_b, 0, 2.0), nrow = reps)
ss <- rowSums((mat - rowMeans(mat))^2)
cat(sprintf("Bessel (true=4.0) -> /n: %.4f | /(n-1): %.4f\n",
            mean(ss / n_b), mean(ss / (n_b - 1L))))
stopifnot(abs(mean(ss / n_b) - 3.2) < 0.08, abs(mean(ss / (n_b - 1L)) - 4.0) < 0.08)

# 2. Catastrophic Cancellation 및 tryCatch 경고 포착
naive_var <- function(x) {
  n <- length(x)
  (sum(x^2) - (sum(x)^2) / n) / (n - 1)
}
x_zero <- 1e9 + c(1, 2, 3)
x_neg <- 1e9 + c(1.0, 1.1, 1.2, 1.3)
nv_zero <- naive_var(x_zero)
nv_neg <- naive_var(x_neg)
cat("Naive -> zero:", nv_zero, "| neg:", nv_neg, "| true:", var(x_neg), "\n")
stopifnot(nv_zero == 0, nv_neg < 0)

sd_res <- tryCatch(sqrt(nv_neg), warning = function(w) {
  cat("Caught warning:", conditionMessage(w), "\n")
  NA_real_
})
stopifnot(is.na(sd_res))

# 3. Welford 1-패스 & Chan 병렬 샤드 병합
welford_state <- function(x) {
  n <- 0L; mu <- 0.0; m2 <- 0.0
  for (v in x) {
    n <- n + 1L
    d1 <- v - mu; mu <- mu + d1 / n
    d2 <- v - mu; m2 <- m2 + d1 * d2
  }
  list(n = n, mean = mu, m2 = m2)
}
chan_merge <- function(a, b) {
  n_ab <- a$n + b$n
  delta <- b$mean - a$mean
  list(n = n_ab,
       mean = a$mean + delta * (b$n / n_ab),
       m2 = a$m2 + b$m2 + delta^2 * (a$n * b$n / n_ab))
}

w_neg <- welford_state(x_neg)
stopifnot(abs(w_neg$m2 / (w_neg$n - 1L) - var(x_neg)) < 1e-7)

shards <- rnorm(1000, mean = 1e9, sd = 2.5)
merged <- chan_merge(welford_state(shards[1:350]), welford_state(shards[351:1000]))
merged_var <- merged$m2 / (merged$n - 1L)
cat("Chan merged var:", merged_var, "| R var():", var(shards), "\n")
stopifnot(abs(merged_var - var(shards)) < 1e-6)
```

---

<a id="bayes-base-rate-fallacy"></a>
### `4.0` 조건부 확률의 역전: 베이즈 기저율 함정(Base Rate Fallacy)과 희귀 이상 탐지 아키텍처

사기 거래나 침입 탐지처럼 실제 이상 기저율(Base Rate)이 `0.1%` 이하로 극도로 낮으면, 민감도와 특이도가 모두 `99%`인 분류기를 단일 단계 자동 차단에 투입했을 때 오탐이 정탐을 압도해 정상 고객 10명 중 9명을 차단하는 장애가 발생합니다. 모델 평가 지표 `P(+ | A)`와 운영 의사결정 지표 `P(A | +)`의 조건부 방향이 뒤집히기 때문입니다.

조건부 확률 방향이 뒤집힐 때 왜 극단적인 오탐 비율이 발생하는지 베이즈 정리와 오즈(Odds) 갱신 식으로 구체적으로 유도해 보겠습니다.

1. **베이즈 정리와 오즈(Odds) 갱신**
   실제 이상 사건을 `A`, 정상 사건을 `¬A`, 경보를 `+`라 할 때 민감도(`Sensitivity = P(+ | A)`)와 특이도(`Specificity = 1 - P(+ | ¬A)`)가 주어지면 사후 양성 예측도(`Precision = P(A | +)`)는 다음과 같습니다:
   - `P(A | +) = (P(+ | A) · P(A)) / (P(+ | A) · P(A) + P(+ | ¬A) · P(¬A))`
   이를 오즈(Odds)로 변환하면 기저율의 지배력이 직관적으로 드러납니다:
   - `Posterior Odds = Prior Odds × LR+`, 여기서 `Prior Odds = P(A) / P(¬A)`, `LR+ = Sensitivity / (1 - Specificity)`입니다.

2. **`0.1%` 기저율 수치 증명**
   기저율 `P(A) = 0.001`, 민감도 `0.99`, 특이도 `0.99`인 모델에 `100,000`건을 통과시키면 실제 사기 `100`건 중 탐지(`TP`)는 `99`건(`FN = 1`건)입니다. 반면 정상 `99,900`건 중 `1%`에서 발생하는 오탐(`FP`)은 `999`건(`TN = 98,901`건)에 달합니다. 따라서 실제 Precision은 `99 / (99 + 999) = 99 / 1,098 ≈ 0.0902`(`9.02%`)로 추락합니다. 오즈로 검산해도 `Prior Odds = 1 / 999`에 `LR+ = 0.99 / 0.01 = 99`를 곱한 `Posterior Odds = 99 / 999 ≈ 0.0991`이므로 사후확률은 `0.0991 / 1.0991 ≈ 9.02%`입니다. 즉 `LR+ = 99`라는 높은 우도비에도 불구하고 `1 : 999`라는 극단적 사전 오즈를 뒤집지 못해 양성 경보 `10`건당 `9`건 이상이 위양성으로 남습니다.

기저율 함정을 간과한 단일 단계 차단은 운영 장애로 직결되므로, 평가 지표 선택과 다단계 차단 아키텍처의 트레이드오프를 함께 고려해야 합니다.

- **자동 차단 오탐과 경보 피로(Alert Fatigue)**: Precision `9.02%`에서 계정을 자동 정지시키면 10건 중 9건이 정상 고객 오차단이 되며, 보안 관제팀도 91%의 헛경보에 시달리다 실제 공격 경보를 놓칩니다.
- **PR-AUC vs ROC-AUC 평가 기준**: 극단적 불균형에서는 `TN = 98,901`이 거대해 `FPR = FP / (FP + TN) = 0.01`이 낮게 유지되므로 **ROC-AUC**가 `0.98` 이상으로 왜곡됩니다. 오탐 분모 `TP + FP`를 직접 겨냥하는 **PR-AUC**를 핵심 게이트로 써야 합니다.
- **2단계 직렬 검증(Two-Stage Cascade)**: 1차 경량 필터(높은 재현율)로 추린 `1,098`건만 2차 정밀 검증(MFA 인증, 고정밀 앙상블)으로 넘기면 2단계 입력의 유효 기저율이 `0.1%`에서 `9.02%`로 약 `90배` 높아집니다. 조건부 독립인 2차 모델(`Sensitivity = 95%`, `Specificity = 99%`)을 직렬 연결하면 `LR+_total = 99 × 95 = 9,405`가 되어 위양성 분모가 거듭제곱 수준으로 압축되고 최종 Precision이 `90.4%`까지 회복됩니다. 다만 두 단계의 피처 중복 시 오탐 상관이 커져 기대 `LR+`가 줄고, 직렬 단계마다 전체 재현율이 곱셈(`0.99 × 0.95`)으로 감소하는 트레이드오프를 감수해야 합니다.

```r
set.seed(42)

posterior_precision <- function(prior, sens, spec) {
  tp <- sens * prior
  fp <- (1.0 - spec) * (1.0 - prior)
  tp / (tp + fp)
}

# 1. 기저율 0.1%, 민감도/특이도 99% -> 1단계 Precision ~9.02% & 오즈 검산
p1 <- posterior_precision(0.001, 0.99, 0.99)
post_odds <- (0.001 / 0.999) * (0.99 / 0.01)
p1_odds <- post_odds / (1.0 + post_odds)
cat(sprintf("Stage 1 Precision: %.4f (odds check: %.4f)\n", p1, p1_odds))
stopifnot(round(p1, 4) == 0.0902, abs(p1 - p1_odds) < 1e-12)

# 2. 2단계 직렬 검증 (2차 민감도 95%, 특이도 99%)
p2 <- posterior_precision(p1, 0.95, 0.99)
cat(sprintf("Stage 2 Cascade Precision: %.4f\n", p2))
stopifnot(round(p2, 3) == 0.904)

# 3. 100,000건 불균형 시뮬레이션: ROC-AUC vs PR-AUC
n_ev <- 100000L
y_true <- rbinom(n_ev, 1L, 0.001)
y_score <- ifelse(y_true == 1L, rnorm(n_ev, 2.8, 1.0), rnorm(n_ev, 0.0, 1.0))

ord <- order(y_score, decreasing = TRUE)
yo <- y_true[ord]
tp <- cumsum(yo == 1L); fp <- cumsum(yo == 0L)
tpr <- c(0.0, tp / sum(yo == 1L)); fpr <- c(0.0, fp / sum(yo == 0L))
roc_auc <- sum(diff(fpr) * (head(tpr, -1L) + tail(tpr, -1L)) / 2.0)
pr_auc <- sum(diff(c(0.0, tp / sum(yo == 1L))) * (tp / (tp + fp)))
cat(sprintf("0.1%% Imbalance -> ROC-AUC: %.4f | PR-AUC: %.4f\n", roc_auc, pr_auc))
stopifnot(roc_auc > 0.95, pr_auc < 0.50)
```

---

<a id="mle-overfitting-and-map-ridge-lasso"></a>
### `4.4` 점추정에서 정규화로: 최대우도 추정(MLE) 과적합과 MAP(L2 Ridge · L1 Lasso 사전분포 동치성)

표본이 적거나 공선성이 존재할 때 데이터 우도만 극대화하는 **최대우도 추정(MLE)**은 우연한 노이즈까지 외워 미관측 사건에 확률 `0`을 부여하거나 계수를 발산시킵니다. 여기에 파라미터 사전분포를 결합한 **최대사후확률 추정(MAP)**은 머신러닝의 **L2 Ridge** 및 **L1 Lasso** 정규화와 정확히 동치인 손실 함수를 유도합니다.

음의 로그 우도(NLL)에서 출발해 사전분포가 어떻게 L2·L1 규제 항과 희소성 기하학으로 변환되는지 수식으로 전개하면 다음과 같습니다.

1. **NLL 최소화와 베르누이 소표본 완화**
   연쇄 우도 곱의 언더플로를 막기 위해 음의 로그 우도(NLL)를 최소화하면 `θ_MLE = argmin_θ [ -∑_{i=1}^n log P(x_i | θ) ]`가 됩니다. 앞면 `3/3`인 소표본에서 순수 `MLE = 1.0`은 뒷면 확률을 `0`으로 단정해 신규 입력 우도를 `0`으로 붕괴시킵니다. 켤레 사전분포 `Beta(α, β)`를 곱한 사후 최빈값(MAP)은 `(heads + α - 1) / (total + α + β - 2)`이며, `Beta(2, 2)`를 적용하면 `3/3`도 `4/5 = 0.8`로 완화됩니다(라플라스 스무딩 일반화).

2. **MAP와 L2 Ridge · L1 Lasso 사전분포 동치성**
   음의 로그 사후확률 최소화는 `θ_MAP = argmin_θ [ -∑_{i=1}^n log P(y_i | x_i, θ) - log P(θ) ]`입니다. 가우시안 노이즈 선형 회귀(`σ^2`)에서 데이터 NLL은 `(1 / (2σ^2)) ||y - Xθ||_2^2 + const`입니다.
   - **가우시안 사전분포 → L2 Ridge**: `θ_j ~ N(0, τ^2)` (`P(θ_j) = (1 / √(2π τ^2)) exp(-θ_j^2 / (2τ^2))`)이면 `-log P(θ) = (1 / (2τ^2)) ||θ||_2^2 + const`가 됩니다. 전체에 `2σ^2`을 곱하면 **`||y - Xθ||_2^2 + λ ||θ||_2^2` (`λ = σ^2 / τ^2`)**라는 L2 Ridge 목적함수가 유도되며, 사전 분산 `τ^2`이 작을수록 규제 강도 `λ`가 커집니다. 닫힌 해 `(X^T X + λI)^{-1} X^T y`는 특이행렬의 역행렬도 안정화합니다.
   - **라플라스 사전분포 → L1 Lasso**: `θ_j ~ Laplace(0, b)` (`P(θ_j) = (1 / (2b)) exp(-|θ_j| / b)`)이면 `-log P(θ) = (1 / b) ||θ||_1 + const`가 되어 **`(1/2)||y - Xθ||_2^2 + λ ||θ||_1` (`λ = σ^2 / b`)**라는 L1 Lasso 목적함수로 변환됩니다.

3. **L1 희소성 기하학, Soft-Thresholding, 대표본 수렴(`n → ∞`)**
   L1 제약 영역 `||θ||_1 <= t`는 좌표축 위에 뾰족한 꼭짓점을 둔 마름모(고차원 교차 다포체)이므로, 손실 타원체가 바깥으로 확장할 때 축 위 꼭짓점과 먼저 접해 가중치를 **정확한 `0`**으로 만듭니다. 해석적으로 1차원 Lasso 문제 `(1/2)(θ - z)^2 + λ|θ|`의 부미분 최적 해는 **Soft-Thresholding 연산자** `S(z, λ) = sign(z) · max(|z| - λ, 0)`으로 `[-λ, λ]` 불감대 구간 전체를 `0`으로 접습니다(반면 L2 해 `z / (1 + λ)`는 `z != 0`인 한 비례 축소만 수행합니다). 한편 데이터 NLL은 `O(n)`으로 커지지만 사전분포 페널티는 `O(1)`이므로, `n → ∞`이면 `(-log P(θ)) / n → 0`이 되어 MAP는 자연스럽게 MLE로 수렴합니다.

실무 모델 학습에서는 정규화 부재로 인한 발산과 과도한 규제에 따른 편향 사이의 균형을 다음 기준에 따라 잡아야 합니다.

- **완전 분리·공선성 폭주 vs 과소적합 편향**: 스무딩 없는 MLE는 미등장 토큰에서 `-Inf` 로그 손실을 내고, 완전 공선성 행렬에서는 역행렬이 폭발합니다. 반대로 사전 분산 `τ^2`·`b`를 과도하게 작게(`λ` 과대) 잡으면 데이터가 충분해도 계수가 `0`에 묶여 과소적합 편향이 커집니다. 또한 상관 피처가 많을 때 L1은 하나만 남기고 나머지를 무작위로 버리므로, 피처 선택에는 L1(또는 Elastic Net), 다중공선성 안정화에는 L2를 선택합니다.

```r
set.seed(42)

# 1. 베르누이 3/3 -> MLE=1.0 vs Beta(2,2) MAP=0.8
b_est <- c(mle = 3 / 3, map = (3 + 2 - 1) / (3 + 2 + 2 - 2))
cat("Bernoulli 3/3 -> MLE:", b_est["mle"], "| MAP:", b_est["map"], "\n")
stopifnot(b_est["mle"] == 1.0, abs(b_est["map"] - 0.8) < 1e-12)

# 2. 완전 공선성 MLE 크래시(tryCatch) vs Ridge 안정 해
X_col <- cbind(c(1, 2, 3, 4), c(2, 4, 6, 8)); y_col <- c(3, 5, 7, 9)
mle_err <- tryCatch(solve(crossprod(X_col), crossprod(X_col, y_col)),
                    error = function(e) { cat("Caught singular MLE:", conditionMessage(e), "\n"); NULL })
stopifnot(is.null(mle_err))
w_col <- as.numeric(solve(crossprod(X_col) + 1.0 * diag(2), crossprod(X_col, y_col)))
stopifnot(all(is.finite(w_col)))

# 3. L2 Ridge vs L1 Lasso (Soft-Thresholding 좌표 하강법) 및 n -> inf 수렴
ridge_fit <- function(X, y, lam) as.numeric(solve(crossprod(X) + lam * diag(ncol(X)), crossprod(X, y)))
soft_thresh <- function(z, g) sign(z) * pmax(abs(z) - g, 0.0)
lasso_cd <- function(X, y, lam, max_iter = 500L, tol = 1e-8) {
  n_obs <- nrow(X); p_dim <- ncol(X); b <- rep(0.0, p_dim)
  ss <- colSums(X^2) / n_obs; r <- y
  for (it in seq_len(max_iter)) {
    b_old <- b
    for (j in seq_len(p_dim)) {
      r <- r + X[, j] * b[j]
      b[j] <- soft_thresh(sum(X[, j] * r) / n_obs, lam) / ss[j]
      r <- r - X[, j] * b[j]
    }
    if (max(abs(b - b_old)) < tol) break
  }
  b
}

n <- 120L; p <- 8L
X <- matrix(rnorm(n * p), n, p)
beta_true <- c(3.0, -2.0, rep(0.0, p - 2L))
y <- as.numeric(X %*% beta_true + rnorm(n))
b_ridge <- ridge_fit(X, y, 15.0)
b_lasso <- lasso_cd(X, y, 0.25)
cat("Ridge:", round(b_ridge, 3), "\nLasso:", round(b_lasso, 3), "\n")
stopifnot(all(abs(b_ridge[3:8]) > 1e-4), all(b_lasso[3:8] == 0.0))

n_big <- 20000L
X_big <- matrix(rnorm(n_big * p), n_big, p)
y_big <- as.numeric(X_big %*% beta_true + rnorm(n_big))
d_small <- max(abs(b_ridge - ridge_fit(X, y, 0.0)))
d_big <- max(abs(ridge_fit(X_big, y_big, 15.0) - ridge_fit(X_big, y_big, 0.0)))
cat(sprintf("max|MAP - MLE| -> n=120: %.4f | n=20000: %.5f\n", d_small, d_big))
stopifnot(d_big < d_small * 0.05)
```

---

### 구획 3 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **LLN vs 코시 · CLT** | `SE = σ / √n` (오차 `1/2`에 표본 `n` `4배`) | 중꼬리 평균 요동 · `SD`와 `SE` 혼동 | 중꼬리엔 중앙값/`p99`, 오차 막대 정의 명시 |
| **95% CI · `t` 보정** | 고정 `μ` vs 무작위 `[L, U]`, `qt(0.975, n-1)` | 소표본(`n=10`) `1.96` 사용 시 포착률 `91.8%` | 미지 분산 소표본에 `t_{n-1}` 분위수 적용 |
| **베셀 보정 · Welford** | `E[∑(X_i - X_bar)^2] = (n-1)σ^2` | `mean(x^2)-mean(x)^2`의 `1e9` 음수 분산 | Welford 1-패스 및 Chan 분산 샤드 병합 사용 |
| **베이즈 기저율 함정** | `P(A \| +) = TP / (TP + FP)`, `Odds × LR+` | `0.1%` 기저율·99% 모델 Precision `9.02%` 오차단 | 2단계 직렬 검증(Cascade) 및 PR-AUC 게이트 |
| **MLE 과적합 vs MAP** | `N(0, τ^2) ↔ L2`, `Laplace(0, b) ↔ L1` | 소표본 `0/1` 확률 붕괴 · 공선성 계수 발산 | 스무딩(`Beta`), L1(희소)·L2(안정) 선택 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 표본 분산에서 `n` 대신 `n - 1`로 나누는 이유와, 그래도 표준편차 `s`가 비편향이 아닌 이유는 무엇입니까?**
>   **A.** 표본평균 `X_bar` 기준 제곱합의 기댓값이 `(n - 1)σ^2`이므로 `n - 1`로 나누어야 `E[s^2] = σ^2`이 되지만, 오목 함수인 제곱근에 대한 젠센 부등식 때문에 `E[s] <= σ`가 성립하기 때문입니다.
> * **Q. `95%` 신뢰구간 `[10.2, 14.8]`에 모평균 `μ`가 들어 있을 확률이 `95%`라고 해석하면 왜 틀립니까?**
>   **A.** 고정된 참 모수 `μ`는 확률변수가 아니며, `95%`는 동일 표본 추출 절차를 무한 반복해 생성한 무작위 구간 `[L, U]` 중 `95%`가 `μ`를 포착한다는 장기 빈도주의 보장이기 때문입니다.
> * **Q. 민감도·특이도가 `99%`인 사기 탐지 모델을 기저율 `0.1%` 환경에 바로 쓰면 왜 경보 대상 10명 중 약 9명을 오차단합니까?**
>   **A.** 10만 건 중 실제 사기 탐지(`TP`)는 `99`건뿐이지만 정상 `99,900`건의 `1%`인 오탐(`FP`)이 `999`건 쏟아져 실제 양성 예측도(`Precision`)가 `99 / (99 + 999) ≈ 9.02%`로 급락하기 때문입니다.
> * **Q. MAP가 L1 Lasso에서 정확한 `0`을 만들고 L2 Ridge에서는 `0`을 만들지 못하는 이유는 무엇입니까?**
>   **A.** 가우시안 사전분포(L2)는 원형 제약과 비례 축소(`z / (1 + λ)`)만 수행하는 반면, 라플라스 사전분포(L1)는 축 위 꼭짓점을 가진 마름모 제약과 `[-λ, λ]` 구간을 모두 `0`으로 접는 Soft-Thresholding을 생성하기 때문입니다.

> **Python(NumPy·SciPy·statsmodels) & 프로덕션 데이터 파이프라인 방어 노트**
> 1. **분산 자유도(`ddof`) 기본값 불일치:** R의 `stats::var()`·`sd()`와 `pandas.Series.var()`는 `ddof = 1`(`n - 1` 분모)이 기본이지만, **`numpy.var()`와 `numpy.std()`는 기본값이 `ddof = 0`(`n` 분모, MLE)**입니다. Python·R 혼용 파이프라인에서는 `np.var(x, ddof=1)`을 명시해 소표본 분산 과소추정을 막아야 합니다.
> 2. **로지스틱 회귀의 기본 정규화(MAP vs MLE) 불일치:** R `stats::glm(..., family = binomial())`과 Python `statsmodels.api.Logit`은 **무정규화 MLE**여서 완전 분리 데이터에서 계수가 발산하며 경고를 내지만, **`sklearn.linear_model.LogisticRegression`은 기본이 `penalty='l2', C=1.0`인 가우시안 MAP**(`λ = 1.0`)이므로 동일 데이터에서도 R `glm`과 다른 유한한 수축 가중치를 반환합니다.
> 3. **스트리밍·SQL 집계 및 소표본 구간:** SQL에서 `SUM(x*x)` 기반 분산을 직접 구현하면 타임스탬프·고기준 오프셋에서 음수 분산이 발생하므로 내장 `VAR_SAMP` 또는 Welford/Chan 누적기를 써야 하며, `n < 30` 소표본 신뢰구간은 `scipy.stats.norm.interval` 대신 `scipy.stats.t.interval(0.95, df=n-1, ...)`을 사용해야 합니다.

---

## 구획 4. 선형 회귀(OLS) 투영 기하학, 교란 통제, 4대 잔차 진단과 일반화선형모형(GLM) (`4.8 → 6.0`)

---

<a id="ols-orthogonal-projection-geometry"></a>
### `4.8` [Bridge 3] OLS 선형 회귀의 열공간 직교 투영 기하학(H = X(X^T X)^-1 X^T)과 분산 분해

다중 회귀 계수를 단순 기울기로만 암기하거나 `R^2` 숫자만 보고 모델을 평가하면, 무의미한 피처를 덧붙여 지표만 부풀린 과적합 모델이 프로덕션에 배포됩니다. 최소제곱법(OLS)의 본질은 `n`차원 표본 공간에서 반응 벡터 `y`를 설계 행렬 `X`의 열공간 `Col(X)` 위로 수직 투영하는 선형대수 기하학입니다.

`n`개 관측치와 절편 포함 `p`개 열로 이루어진 풀 랭크 설계 행렬 `X ∈ R^(n×p)`가 주어지면, 선형 모형 `y = Xβ + ε`의 적합 벡터 `y_hat = X β_hat`은 반드시 `Col(X)` 위에 놓입니다. 잔차 벡터 `e = y - y_hat`의 제곱합 `RSS = ||y - X β_hat||_2^2 = e^T e`를 최소화하려면 잔차 벡터가 `Col(X)`의 모든 열과 직교해야 합니다. 이 직교 조건 `X^T e = 0`을 풀면 정규방정식 `X^T (y - X β_hat) = 0`과 해 `β_hat = (X^T X)^-1 X^T y`가 유도됩니다.

```text
y ∈ R^n  (관측 벡터)
|\
| \  e = y - y_hat = (I - H)y  (Col(X)에 직교: X^T e = 0)
|  \
+---> y_hat = X β_hat = H y ∈ Col(X)
```

여기서 `y`를 `y_hat`으로 사영하는 행렬 `H = X(X^T X)^-1 X^T`를 모자 행렬(Hat Matrix)이라고 부릅니다. `H`는 세 가지 핵심 성질을 지닙니다.
1. **대칭성(`H^T = H`)**: `(X(X^T X)^-1 X^T)^T = H`이므로 전치해도 동일합니다.
2. **멱등성(`H^2 = H`)**: `H H = X(X^T X)^-1 (X^T X)(X^T X)^-1 X^T = H`이며, 이미 `Col(X)`에 투영된 벡터를 재투영해도 변하지 않음을 뜻합니다. 여공간 투영 행렬 `M = I - H` 역시 대칭·멱등(`M^2 = M`)이고 `H M = 0`입니다.
3. **대각합(`tr(H) = p`)**: `tr(AB) = tr(BA)`에 의해 `tr(X(X^T X)^-1 X^T) = tr((X^T X)^-1 X^T X) = tr(I_p) = p`입니다. 모형 자유도 `p`가 각 관측치 레버리지 `h_ii = H_ii`의 총합과 같습니다.

`X`의 첫 열이 상수 `1` 벡터(절편)를 포함하면 직교 조건 `X^T e = 0`의 첫 성분이 `1^T e = ∑ e_i = 0`이 되어 표본 잔차 합이 정확히 `0`이 됩니다. 또한 오차 공분산이 `Cov(ε) = σ^2 I`일 때 잔차 공분산은 `Cov(e) = (I - H) σ^2 I (I - H)^T = σ^2 (I - H)`입니다. 즉 오차가 등분산이어도 관측치 잔차 분산은 `Var(e_i) = σ^2 (1 - h_ii)`로 레버리지 `h_ii`가 클수록 줄어듭니다.

직교 투영은 분산 분해(ANOVA)를 피타고라스 정리로 즉시 증명합니다. 절편 포함 시 `1 ∈ Col(X)`이므로 평균 벡터 `y_bar 1`도 `Col(X)`에 속하며, 설명 편차 `y_hat - y_bar 1`과 잔차 `e`는 직교(`(y_hat - y_bar 1)^T e = 0`)합니다. 따라서 `y - y_bar 1 = (y_hat - y_bar 1) + e`의 제곱 노름에서 교차항이 소거되어 `TSS = ESS + RSS`(`∑ (y_i - y_bar)^2 = ∑ (y_hat_i - y_bar)^2 + ∑ e_i^2`)가 성립합니다.

결정계수 `R^2 = ESS / TSS = 1 - RSS / TSS`에는 두 가지 프로덕션 함정이 있습니다. 첫째, 무관한 난수 변수를 추가해도 부분공간 `Col(X)`가 확장되므로 `RSS`는 단조 감소하고 `R^2`는 무조건 단조 증가합니다. 이를 막으려면 자유도 벌점이 반영된 수정 결정계수 `R_adj^2 = 1 - (RSS / (n - p)) / (TSS / (n - 1))`를 확인해야 합니다. 둘째, 절편을 제거(`y ~ x - 1`)하면 `1 ∉ Col(X)`가 되어 `∑ e_i = 0`과 피타고라스 분해가 깨집니다. 이때 통계 엔진은 `R^2` 분모를 중심화된 `∑ (y_i - y_bar)^2` 대신 비중심화 `∑ y_i^2`으로 바꾸므로, 평균이 큰 데이터에서는 설명력이 없어도 `R^2 = 0.99`처럼 뻥튀기되는 리포팅 장애가 발생합니다.

```r
set.seed(408)
n <- 120
x1 <- rnorm(n, mean = 10, sd = 2)
x2 <- rnorm(n, mean = -3, sd = 1.5)
y <- 50 + 2.5 * x1 - 1.2 * x2 + rnorm(n, sd = 3)

X <- cbind(1, x1, x2)
p <- ncol(X)
H <- X %*% solve(t(X) %*% X) %*% t(X)
y_hat <- as.vector(H %*% y)
e <- y - y_hat

# 1) H 대칭, 멱등, 대각합 및 직교 조건 검증
stopifnot(max(abs(H - t(H))) < 1e-12)
stopifnot(max(abs(H %*% H - H)) < 1e-12)
stopifnot(abs(sum(diag(H)) - p) < 1e-12)
stopifnot(max(abs(t(X) %*% e)) < 1e-10 && abs(sum(e)) < 1e-10)

# 2) TSS = ESS + RSS 피타고라스 분해 검증
TSS <- sum((y - mean(y))^2)
ESS <- sum((y_hat - mean(y))^2)
RSS <- sum(e^2)
stopifnot(abs(TSS - (ESS + RSS)) < 1e-9)

# 3) 난수 변수 추가 시 R^2 단조 증가 vs Adjusted R^2 감소 검증
noise <- matrix(rnorm(n * 20), nrow = n, ncol = 20)
r2_seq <- numeric(21)
adj_seq <- numeric(21)
f0 <- lm(y ~ x1 + x2)
r2_seq[1] <- summary(f0)$r.squared
adj_seq[1] <- summary(f0)$adj.r.squared
for (k in 1:20) {
  fk <- lm(y ~ ., data = data.frame(y = y, x1 = x1, x2 = x2, noise[, 1:k, drop = FALSE]))
  r2_seq[k + 1] <- summary(fk)$r.squared
  adj_seq[k + 1] <- summary(fk)$adj.r.squared
}
stopifnot(all(diff(r2_seq) >= -1e-12) && adj_seq[21] < adj_seq[1])

# 4) 절편 제거(y ~ x - 1) 시 R^2 분모 교체에 따른 인위적 뻥튀기 검증
y_high <- 1000 + 0.01 * x1 + rnorm(n, sd = 5)
fit_int <- lm(y_high ~ x1)
fit_noint <- lm(y_high ~ x1 - 1)
r2_centered <- 1 - sum(resid(fit_noint)^2) / sum((y_high - mean(y_high))^2)
stopifnot(summary(fit_int)$r.squared < 0.05 && summary(fit_noint)$r.squared > 0.95)
stopifnot(r2_centered < 0)
```

---

<a id="fwl-theorem-and-simpsons-paradox"></a>
### `5.2` 편회귀 계수의 추론(t · 부분 F 검정), Frisch-Waugh-Lovell 정리, 심슨의 역설 방어

다중 회귀 계수 `β_hat_j`는 다른 변수를 고정한 한계 효과이지만, 변수 간 상관이나 누락된 교란 요인을 방치하면 계수 크기뿐 아니라 부호 자체가 뒤집히는 의사결정 사고로 이어집니다.

정규 오차 `ε ~ N(0, σ^2 I)` 하에서 `β_hat = (X^T X)^-1 X^T y`는 비편향(`E[β_hat] = β`)이며 `Cov(β_hat) = σ^2 (X^T X)^-1`을 따릅니다. 미지 분산 `σ^2`은 `E[RSS] = σ^2 (n - p)`이므로 `s^2 = RSS / (n - p)`로 추정하며, `j`번째 계수의 통계량 `t_j = β_hat_j / sqrt(s^2 [(X^T X)^-1]_jj)`은 자유도 `n - p`의 `t`-분포를 따릅니다. `q`개 변수를 동시에 제거한 축소 모형(Reduced)과 전체 모형(Full)을 비교할 때는 부분 `F`-검정 `F = ((RSS_r - RSS_f) / q) / (RSS_f / (n - p)) ~ F(q, n - p)`을 수행하며, 단일 변수(`q = 1`) 비교에서는 `F = t_j^2`이 정확히 성립합니다.

다중 회귀에서 "다른 변수를 통제한다"는 의미는 **Frisch-Waugh-Lovell(FWL) 정리**로 완결됩니다. 모형 `y = X_1 β_1 + X_2 β_2 + ε`의 양변에 `X_2` 직교 여공간 사영 행렬 `M_2 = I - X_2 (X_2^T X_2)^-1 X_2^T`를 곱하면 `M_2 X_2 = 0`으로 `X_2` 항이 소거되며, 다음 항등식을 얻습니다.

```text
β_hat_1 = ((M_2 X_1)^T (M_2 X_1))^-1 (M_2 X_1)^T (M_2 y)
```

즉 전체 모형의 편회귀 계수 `β_hat_1`은 `y`를 `X_2`에 회귀한 잔차 `r_y = M_2 y`를 `X_1`을 `X_2`에 회귀한 잔차 `r_x1 = M_2 X_1`에 절편 없이 단순 회귀(`r_y ~ r_x1 - 1`)한 기울기와 소수점 끝자리까지 동일합니다. 단, 잔차 회귀는 자유도를 `n - 1`로 계산하므로 전체 모형과 동일한 `SE`를 얻으려면 `sqrt((n - 1) / (n - p))` 자유도 보정을 곱해야 합니다.

FWL 구조는 핵심 변수를 빼먹었을 때 발생하는 **누락 변수 편의(OVB)** 부호도 결정합니다. 참 모형이 `y = β_0 + β_1 x_1 + β_2 x_2 + ε`일 때 `x_2`를 누락한 단변량 추정량 `β_tilde_1`은 `E[β_tilde_1] = β_1 + β_2 * δ_21`(`δ_21 = Cov(x_1, x_2) / Var(x_1)`)로 편향됩니다. 만약 편의 항 `β_2 * δ_21`이 참 효과 `β_1`과 반대 부호이고 절대값이 더 크면, 전체 집계에서는 양(+)의 상관으로 보이던 관계가 교란변수를 통제하는 순간 음(-)으로 반전되는 **심슨의 역설(Simpson's Paradox)**이 나타납니다. 예컨대 알림 노출량(`x_1`)과 잔존율(`y`)이 전체적으로는 양의 상관을 보이지만, 실제로는 충성 유저(`x_2`)에게 노출이 몰렸을 뿐 동일 등급 내에서는 알림 피로로 잔존율이 하락하는 로그 분석 오류가 전형적입니다.

반대로 모든 변수를 무조건 통제해도 위험합니다. 인과 DAG에서 원인과 결과의 공통 원인인 **교란변수(Confounder, `X <- Z -> Y`)**는 반드시 통제해 뒷문 경로를 막아야 하지만, 처치와 결과가 공통으로 유발하는 **충돌기(Collider, `X -> Z <- Y`)**를 회귀식에 투입하면 닫혀 있던 경로가 열려 없던 허위 편향(Collider Bias)이 발생합니다. 예컨대 광고 품질(`X`)과 구매 성향(`Y`)이 독립이어도 둘 중 하나가 높을 때만 통과하는 "클릭 필터 여부(`Z`)"를 통제(`y ~ x + z`)하면 `X`와 `Y` 사이에 거짓 음의 계수가 생성됩니다.

```r
set.seed(502)
n <- 300
x1 <- rnorm(n)
x2 <- 0.7 * x1 + rnorm(n, sd = 0.7)
x3 <- -0.4 * x1 + 0.5 * x2 + rnorm(n, sd = 0.8)
y <- 2.0 + 1.8 * x1 - 1.1 * x2 + 0.9 * x3 + rnorm(n, sd = 1.5)

fit_full <- lm(y ~ x1 + x2 + x3)
X <- model.matrix(fit_full)
p <- ncol(X)
s2 <- sum(resid(fit_full)^2) / (n - p)
se_manual <- sqrt(diag(s2 * solve(t(X) %*% X)))
t_manual <- coef(fit_full) / se_manual
stopifnot(max(abs(se_manual - summary(fit_full)$coefficients[, "Std. Error"])) < 1e-12)

# 1) 중첩 모형 부분 F 검정 및 F = t^2 검증
fit_red <- lm(y ~ x2 + x3)
stopifnot(abs(anova(fit_red, fit_full)$F[2] - t_manual["x1"]^2) < 1e-10)

# 2) Frisch-Waugh-Lovell 정리 및 자유도 보정 검증
r_y <- resid(lm(y ~ x2 + x3))
r_x1 <- resid(lm(x1 ~ x2 + x3))
fit_fwl <- lm(r_y ~ r_x1 - 1)
se_fwl <- summary(fit_fwl)$coefficients[1, "Std. Error"] * sqrt((n - 1) / (n - p))
stopifnot(abs(coef(fit_fwl)[1] - coef(fit_full)["x1"]) < 1e-12)
stopifnot(abs(se_fwl - se_manual["x1"]) < 1e-12)

# 3) OVB 부호 공식 & 심슨의 역설 재현
grp <- rep(1:3, each = 100)
x_c <- grp * 3.0 + rnorm(n, sd = 0.7)
y_s <- 20 - 1.2 * x_c + 6.0 * grp + rnorm(n, sd = 1.0)
f_naive <- lm(y_s ~ x_c)
f_ctrl <- lm(y_s ~ x_c + grp)
ovb_rhs <- coef(f_ctrl)["x_c"] + coef(f_ctrl)["grp"] * coef(lm(grp ~ x_c))[2]
stopifnot(abs(coef(f_naive)["x_c"] - ovb_rhs) < 1e-12)
stopifnot(coef(f_naive)["x_c"] > 0 && coef(f_ctrl)["x_c"] < 0)

# 4) 충돌기(Collider) 통제 시 허위 편향 발생 검증
xi <- rnorm(n)
yi <- rnorm(n)
zc <- 1.5 * xi + 1.5 * yi + rnorm(n, sd = 0.3)
f_coll <- lm(yi ~ xi + zc)
stopifnot(summary(lm(yi ~ xi))$coefficients["xi", "Pr(>|t|)"] > 0.10)
stopifnot(coef(f_coll)["xi"] < -0.5 && summary(f_coll)$coefficients["xi", "Pr(>|t|)"] < 1e-10)
```

---

<a id="ols-diagnostics-hc3-leverage-vif"></a>
### `5.6` OLS 4대 가정 파괴와 잔차 진단 체계: 이분산성(HC3), 정규성, 레버리지·Cook's D, 다중공선성(VIF)

`lm()` 기본 출력의 p-값과 예측구간은 등분산·정규 오차·영향점 부재·비공선성 가정 위에서만 작동합니다. 실무 데이터에서 이 네 가정이 깨졌을 때 기본 추정량을 그대로 서빙하면 거짓 유의 탐지와 SLA 커버리지 붕괴가 발생합니다.

- **이분산성과 샌드위치 강건 공분산(HC3):** 오차 분산이 관측치마다 다르면(`Cov(ε) = Ω = diag(σ_1^2, ..., σ_n^2)`) `β_hat`의 비편향성은 유지되나 공분산은 샌드위치 형태 `(X^T X)^-1 (X^T Ω X) (X^T X)^-1`로 바뀝니다. 기본 OLS는 분산을 단일 상수로 뭉개 고분산·고레버리지 구간에서 표준오차를 과소추정하므로 무의미한 변수를 유의(`p < 0.05`)로 잘못 채택합니다. White의 HC0(`e_i^2`)은 `Var(e_i) = σ_i^2 (1 - h_ii)` 때문에 소표본에서 하향 편향되므로, 실무 표준인 **HC3**은 `Ω_hat_HC3 = diag(e_i^2 / (1 - h_ii)^2)`을 대입해 고레버리지 잔차를 보정합니다.

- **정규성 진단과 대표본 CLT 경계:** 표준화 잔차 `r_std_i = e_i / (s * sqrt(1 - h_ii))`와 이론 정규 분위수의 상관계수(`qqnorm(rstandard(fit), plot.it = FALSE)`)로 정규성을 점검합니다. 오차가 지수·로그정규 분포처럼 심하게 치우쳐도 대표본에서는 중심극한정리(CLT)에 의해 계수 추정량 `β_hat`의 표집분포가 점근 정규를 회복하므로 평균 효과 추론(`t`, `F`)은 강건합니다. 반면 **개별 예측구간(`predict(..., interval = "prediction")`)**은 오차항 자체의 정규 분위수에 의존하므로 표본이 아무리 커도 비대칭 커버리지 붕괴를 피할 수 없습니다.

- **레버리지(`hatvalues`)와 Cook's Distance(`D_i`):** 설명변수 공간 외곽 관측치는 레버리지 `h_ii = H_ii`가 크며 `tr(H) / n = p / n`의 2배인 `2p / n` 초과를 고레버리지 경계로 봅니다. 고레버리지 점이 큰 잔차까지 가지면 회귀선을 혼자 왜곡하는 영향점이 되며, `i`번째 관측치 제거 시 전체 적합값 변화를 측정하는 **Cook's Distance `D_i`**는 `D_i = (r_std_i^2 / p) * (h_ii / (1 - h_ii))`로 계산되어 `D_i > 4 / n`이면 이상 로그 검수가 필수입니다.

- **다중공선성과 분산팽창인자(VIF):** 피처 `X_j`가 다른 피처들의 선형 결합과 유사할수록 `(X^T X)^-1` 대각 원소가 폭증하며, 이는 `VIF_j = 1 / (1 - R_j^2) = [cor(X_sub)^-1]_jj`로 측정됩니다. 대표 장애 패턴은 **전체 `F`-검정은 `p < 1e-12`로 극도로 유의한데 개별 `t`-검정은 모두 비유의**인 역설입니다. 합효과 정보는 충분하나 공선성으로 표준오차가 `sqrt(VIF)`배 팽창한 결과이므로, `VIF > 5 ~ 10`이면 중복 피처 제거, 결합 지표 생성, 또는 Ridge(`L2`) 규제로 처방합니다.

```r
set.seed(2)
n <- 200

# 1) 이분산성 하에서 OLS 거짓 유의 vs HC3 강건 SE 교정 검증
x_het <- c(rnorm(n - 20, 0, 0.5), runif(20, 3, 5))
e_het <- rnorm(n, 0, ifelse(x_het > 2, 6.0, 0.3))
y_het <- 1.0 + 0.0 * x_het + e_het  # 참 기울기 0
fit_het <- lm(y_het ~ x_het)
X_het <- model.matrix(fit_het)
u_hc3 <- resid(fit_het) / (1 - hatvalues(fit_het))
bread <- solve(t(X_het) %*% X_het)
V_hc3 <- bread %*% (t(X_het) %*% diag(u_hc3^2) %*% X_het) %*% bread
se_hc3 <- sqrt(diag(V_hc3))["x_het"]
p_ols <- summary(fit_het)$coefficients["x_het", "Pr(>|t|)"]
p_hc3 <- 2 * pt(-abs(coef(fit_het)["x_het"] / se_hc3), df = n - 2)
stopifnot(p_ols < 0.02 && p_hc3 > 0.30)  # OLS 거짓 유의 -> HC3 정상 기각 실패 교정

# 2) 비정규 오차에서 대표본 CLT vs 개별 예측구간 커버리지 붕괴 검증
set.seed(506)
n_big <- 2000
x_ng <- rnorm(n_big)
y_ng <- 3.0 + 1.5 * x_ng + (rexp(n_big, rate = 1) - 1)
fit_ng <- lm(y_ng ~ x_ng)
qq <- qqnorm(rstandard(fit_ng), plot.it = FALSE)
stopifnot(cor(qq$x, qq$y) < 0.92)
ci_b <- confint(fit_ng)["x_ng", ]
stopifnot(ci_b[1] <= 1.5 && 1.5 <= ci_b[2])
pi_pred <- suppressWarnings(predict(fit_ng, interval = "prediction", level = 0.95))
stopifnot(mean(y_ng > pi_pred[, "upr"]) > 0.035 && mean(y_ng < pi_pred[, "lwr"]) < 0.005)

# 3) 레버리지 및 Cook's Distance 공식 직접 계산 vs cooks.distance() 일치 검증
x_inf <- c(rnorm(49, 0, 1), 6.5)
y_inf <- 2 + 1.5 * x_inf + rnorm(50, sd = 0.8)
y_inf[50] <- 0.5
fit_inf <- lm(y_inf ~ x_inf)
h_inf <- hatvalues(fit_inf)
p_inf <- length(coef(fit_inf))
D_manual <- (rstandard(fit_inf)^2 / p_inf) * (h_inf / (1 - h_inf))
stopifnot(max(abs(D_manual - cooks.distance(fit_inf))) < 1e-12)
stopifnot(h_inf[50] > 2 * p_inf / 50 && D_manual[50] > 4 / 50)

# 4) VIF 직접 구현 & 전체 F 유의 vs 개별 t 비유의 역설 검증
z1 <- rnorm(n)
z2 <- z1 + rnorm(n, sd = 0.02)
z3 <- -z1 + rnorm(n, sd = 0.02)
y_mc <- 1 + 2 * z1 + 1.5 * z2 - 0.5 * z3 + rnorm(n, sd = 1.0)
fit_mc <- lm(y_mc ~ z1 + z2 + z3)
X_sub <- cbind(z1, z2, z3)
vif_cor <- diag(solve(cor(X_sub)))
vif_reg <- sapply(1:3, function(j) 1 / (1 - summary(lm(X_sub[, j] ~ X_sub[, -j]))$r.squared))
names(vif_reg) <- colnames(X_sub)
stopifnot(max(abs(vif_cor - vif_reg)) < 1e-7 && all(vif_cor > 500))
fst <- summary(fit_mc)$fstatistic
stopifnot(pf(fst[1], fst[2], fst[3], lower.tail = FALSE) < 1e-20)
stopifnot(all(summary(fit_mc)$coefficients[-1, "Pr(>|t|)"] > 0.05))
```

---

<a id="glm-logistic-poisson-irls-deviance"></a>
### `6.0` 정규 오차 너머의 일반화선형모형(GLM): 로지스틱·포아송 회귀, IRLS, 이탈도(Deviance)와 과산포

클릭 여부(`0/1`)나 분당 장애 건수(`0, 1, 2, ...`)에 OLS를 적용하는 선형확률모형(LPM)은 예측 확률이 `[0, 1]`을 벗어나고, 분산이 평균에 종속(`Var(Y|X) = p(1-p)` 또는 `λ`)되어 구조적 이분산성을 피할 수 없습니다. 일반화선형모형(GLM)은 지수족 분포와 매끄러운 연결함수 `g(μ) = η = Xβ`를 결합해 선형 예측자 `η ∈ (-∞, +∞)`를 타당한 기대값 치역 `μ = g^-1(η)`으로 사상합니다.

- **로지스틱 GLM(`binomial("logit")`)과 완전 분리(Hauck-Donner 현상):** 이항 반응변수에 `logit(p) = log(p / (1 - p)) = Xβ`를 적용하면 `x_j`가 1단위 증가할 때 오즈(`p / (1 - p)`)가 `exp(β_j)`배 변합니다. 서빙 시 가장 흔한 사고는 `predict(fit, type = "link")`와 `type = "response"`의 혼동입니다. R `predict.glm()`의 기본값은 `"link"`이므로 확률이 아니라 로그 오즈 `η_hat`을 반환하며, 이를 그대로 `> 0.5` 임계값에 넣으면 확률 `0.62` 이하 유저가 모두 탈락합니다.

  또한 피처가 `y = 0`과 `1`을 완벽히 가르는 **완전 분리(Complete Separation)** 상황에서는 `β_hat → ±∞`로 발산하며 `fitted probabilities numerically 0 or 1 occurred` 경고가 발생합니다. 이때 `p_i → 0 또는 1`로 수렴하면서 가중치 `w_i = p_i(1 - p_i) → 0`이 되어 피셔 정보행렬 역행렬인 표준오차가 폭증합니다. 그 결과 실제로 가장 강력한 분리 피처인데도 `summary()`의 Wald `z`-검정은 `p > 0.9`로 비유의 오판(**Hauck-Donner 현상**)을 내리므로, 반드시 이탈도 기반 우도비 검정(`anova(fit_null, fit_alt, test = "Chisq")`)이나 L2 규제로 판정해야 합니다.

- **포아송 GLM(`poisson("log")`), `offset(log(exposure))`, 과산포:** 노출량(`exposure`) 대비 건수를 모형화할 때는 `log(μ) = log(exposure) + Xβ`로 `offset(log(exposure))`을 투입해 계수를 `1`로 고정함으로써 발생률 `μ / exposure = exp(Xβ)`을 추정합니다. 포아송 모형은 `E[Y] = Var(Y) = μ`를 가정하지만 실무 로그 데이터는 분산이 평균보다 훨씬 큰 **과산포(Overdispersion)**가 빈번합니다. `Residual Deviance / df`나 피어슨 산포 추정치 `φ_hat = ∑ ((y_i - μ_hat_i)^2 / μ_hat_i) / (n - p)`가 `1`을 크게 넘으면 표준오차가 과소추정되므로, `family = quasipoisson("log")`를 적용해 계수 `β_hat`은 유지하고 표준오차만 `sqrt(φ_hat)`배 확장해 방어합니다.

- **IRLS(피셔 스코어링) 내부 알고리즘과 이탈도 검정:** GLM은 반복 가중 최소제곱법(**IRLS**)으로 해를 구합니다. 각 스텝에서 `η = X β^(t)`, `μ = g^-1(η)`로부터 작업 반응변수 `z = η + (y - μ)(dη / dμ)`와 가중치 `W = diag((dμ / dη)^2 / V(μ))`를 만들어 `β^(t+1) = (X^T W X)^-1 X^T W z`를 갱신합니다(로지스틱: `W_ii = μ_i(1-μ_i)`, 포아송: `W_ii = μ_i`). 포화 모형과의 로그우도 차이인 이탈도 `D = 2(ℓ_sat - ℓ_model)`는 OLS의 `RSS`에 대응하며, 중첩 모형 비교 시 `ΔD ~ χ^2(q)` 우도비 검정으로 연결됩니다.

```r
set.seed(600)
n <- 400
x <- rnorm(n)
y_bin <- rbinom(n, 1, 1 / (1 + exp(-(-0.4 + 1.4 * x))))

# 1) IRLS(피셔 스코어링) 직접 5스텝 구현 vs glm(binomial) 일치 검증
X_glm <- cbind(1, x)
beta_irls <- c(0, 0)
for (iter in 1:5) {
  eta <- as.vector(X_glm %*% beta_irls)
  mu <- 1 / (1 + exp(-eta))
  w <- mu * (1 - mu)
  z <- eta + (y_bin - mu) / w
  W <- diag(w)
  beta_irls <- as.vector(solve(t(X_glm) %*% W %*% X_glm) %*% t(X_glm) %*% W %*% z)
}
fit_logit <- glm(y_bin ~ x, family = binomial("logit"))
stopifnot(max(abs(beta_irls - coef(fit_logit))) < 1e-10)

# 2) predict type = "link" vs "response" 검증
pred_link <- predict(fit_logit, type = "link")
pred_resp <- predict(fit_logit, type = "response")
stopifnot(max(abs(1 / (1 + exp(-pred_link)) - pred_resp)) < 1e-12)
stopifnot(any(pred_link < 0) && all(pred_resp > 0 & pred_resp < 1))

# 3) 완전 분리 경고 포착 및 Hauck-Donner 현상 검증
x_sep <- seq(-3, 3, length.out = 60)
y_sep <- ifelse(x_sep > 0, 1, 0)
warn_msgs <- character(0)
fit_sep <- withCallingHandlers(
  glm(y_sep ~ x_sep, family = binomial("logit")),
  warning = function(w) {
    warn_msgs <<- c(warn_msgs, conditionMessage(w))
    invokeRestart("muffleWarning")
  }
)
stopifnot(length(warn_msgs) >= 1L && any(grepl("0|1|수렴|converge", warn_msgs)))
wald_p <- summary(fit_sep)$coefficients["x_sep", "Pr(>|z|)"]
lrt_p <- anova(suppressWarnings(glm(y_sep ~ 1, family = binomial("logit"))), fit_sep, test = "Chisq")$`Pr(>Chi)`[2]
stopifnot(wald_p > 0.90 && lrt_p < 1e-12)

# 4) 포아송 offset(log(exposure)) & 과산포(quasipoisson) SE 스케일링 검증
exposure <- runif(n, 1, 20)
z_cov <- rnorm(n)
y_cnt <- rpois(n, lambda = exposure * exp(-1.2 + 0.6 * z_cov) * rgamma(n, 2, 2))
fit_pois <- glm(y_cnt ~ z_cov + offset(log(exposure)), family = poisson("log"))
fit_qpois <- glm(y_cnt ~ z_cov + offset(log(exposure)), family = quasipoisson("log"))
mu_hat <- fitted(fit_pois)
phi_hat <- sum((y_cnt - mu_hat)^2 / mu_hat) / df.residual(fit_pois)
se_pois <- summary(fit_pois)$coefficients["z_cov", "Std. Error"]
se_qpois <- summary(fit_qpois)$coefficients["z_cov", "Std. Error"]
stopifnot(max(abs(coef(fit_pois) - coef(fit_qpois))) < 1e-12)
stopifnot(phi_hat > 2.0 && (fit_pois$deviance / df.residual(fit_pois)) > 2.0)
stopifnot(abs(se_qpois / se_pois - sqrt(summary(fit_qpois)$dispersion)) < 1e-12)
stopifnot(abs(se_qpois / se_pois - sqrt(phi_hat)) < 1e-4)
```

---

### 구획 4 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **투영 & 결정계수** | `H = X(X^T X)^-1 X^T`, `tr(H) = p` | 절편 제거(`-1`) 시 `R^2` 분모 교체로 `0.98` 착시 | `R_adj^2` 확인 및 중심화 기준 재계산 |
| **FWL & 누락 편의** | `β_hat_1` = 잔차 `r_y ~ r_x1 - 1` 기울기 | 교란변수 누락(심슨 역설) vs 충돌기 통제 편향 | DAG로 교란변수만 포함, 충돌기 제거 |
| **이분산(HC3)** | `Ω_ii = e_i^2 / (1 - h_ii)^2` | 기본 OLS SE 과소추정으로 거짓 유의 배포 | HC3 강건 SE 재계산 후 `p`-값 판정 |
| **정규성 & CLT** | `r_std` QQ 상관 vs 예측구간 커버리지 | 대표본 계수는 정상이나 개별 예측구간 붕괴 | 로그 변환, 분위수·부트스트랩 구간 |
| **레버리지 · Cook's D** | `h_ii > 2p/n`, `D_i > 4/n` | 단일 로그 오류가 회귀 기울기 전체를 왜곡 | 원천 데이터 검수 및 로버스트 회귀 대조 |
| **다중공선성(VIF)** | `VIF_j = 1 / (1 - R_j^2) > 5~10` | 전체 `F` 유의(`p < 1e-12`)인데 개별 `t` 비유의 | 중복 피처 제거, 결합 지표, Ridge(`L2`) |
| **로지스틱 · 포아송 GLM** | `predict(type="response")`, `φ_hat = χ^2 / df` | 로그 오즈 오인, 완전분리 Wald 비유의, 과산포 | `"response"` 명시, LRT, `quasipoisson` |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 절편이 없는 회귀(`y ~ x - 1`)를 돌렸더니 `R^2`가 `0.99`로 치솟았습니다. 왜 발생합니까?**
>   **A.** 절편을 제거하면 잔차 합 `∑ e_i = 0`과 직교 분산 분해가 깨지며, 통계 엔진이 `R^2` 분모를 중심화 제곱합 `∑ (y_i - y_bar)^2` 대신 원점 제곱합 `∑ y_i^2`으로 교체하기 때문에 평균이 큰 데이터에서는 설명력이 없어도 `R^2`가 `1`에 가깝게 뻥튀기됩니다.
> * **Q. 다중 회귀에서 전체 `F`-검정은 유의한데 개별 `t`-검정은 모두 비유의로 나왔습니다. 원인과 해법은 무엇입니까?**
>   **A.** 다중공선성으로 `VIF_j = 1 / (1 - R_j^2)`이 급증해 개별 계수 표준오차가 커졌기 때문이며, 예측 목적이면 Ridge(`L2`) 규제나 피처 통합을 적용하고 추론 목적이면 블록 부분 `F`-검정으로 합효과를 판정합니다.
> * **Q. 표본이 10만 건인데 잔차가 심한 우측 치우침을 보입니다. 이 OLS 모형에서 무엇이 안전하고 무엇이 깨집니까?**
>   **A.** 대표본 중심극한정리에 의해 회귀 계수 `β_hat`과 평균 신뢰구간 추론은 점근적으로 안전하지만, 개별 예측구간(`interval = "prediction"`)은 오차항 자체의 정규 분위수에 의존하므로 커버리지가 붕괴합니다.
> * **Q. 로지스틱 회귀에서 클래스를 완벽히 가르는 피처의 Wald `p`-값이 `0.95`로 나왔습니다. 왜입니까?**
>   **A.** 완전 분리로 계수가 발산하고 `p_i(1 - p_i) → 0`으로 수렴해 표준오차가 폭증하는 Hauck-Donner 현상 때문이므로, Wald 검정 대신 이탈도 차이 기반 우도비 검정(`anova(..., test = "Chisq")`)이나 L2 벌점 회귀로 판정합니다.

> **Python(NumPy·SciPy·statsmodels) & 프로덕션 데이터 파이프라인 방어 노트**
> 1. **`scikit-learn` vs `statsmodels` 추론 및 HC3 경계:** `scikit-learn`의 `LinearRegression`·`LogisticRegression`은 예측 API에 최적화되어 표준오차·`t`/`p`-값·`VIF`·`Cook's D`를 제공하지 않으며, `LogisticRegression()`은 기본 `L2` 규제가 활성화되어 무규제 MLE 오즈비와 차이가 납니다. 추론·실험 파이프라인에서는 `statsmodels.formula.api.ols(...).fit(cov_type="HC3")`로 강건 공분산을 강제하고 `get_influence().cooks_distance`와 `variance_inflation_factor`를 검증 게이트에 넣어야 합니다.
> 2. **예측 API 출력 단위(`link` vs `response`) 불일치:** 서빙 계층에서 `statsmodels` `GLM.predict()`는 기본값이 확률(`response`)인 반면 R `predict.glm()`은 로그 오즈(`link`)가 기본값이며, `scikit-learn`은 `predict()`(클래스 `0/1`), `decision_function()`(로그 오즈 `link`), `predict_proba()[:, 1]`(확률 `response`)으로 나뉘므로 출력 단위 검증(`0 <= y_pred <= 1`)이 필수입니다.
> 3. **포아송 오프셋 및 과산포(`scale="X2"`) 보정:** 포아송 발생률 모형에서는 `sm.GLM(..., family=sm.families.Poisson(), offset=np.log(exposure))`로 오프셋을 전달하고, `pearson_chi2 / df_resid > 1.5`이면 준포아송(`sm.GLM(..., family=sm.families.Poisson()).fit(scale="X2")`)이나 음이항 모형으로 전환합니다.

---

# Part 3. 실무 실험 설계, 수치 선형대수, 볼록 최적화와 분포 드리프트 감시

## 구획 5. 온라인 A/B 테스트 설계, Peeking 위양성 통제, 다중 가설 검정(FDR) (`6.4 → 7.6`)

---

<a id="ab-testing-mde-and-statistical-power"></a>
### `6.4` [Bridge 4] 상관관계에서 인과 실험으로: 가설 검정 구조, 효과 크기, 최소 감지 효과(MDE)와 검정력(Power) 설계

관찰 로그를 회귀 분석해 "신규 배너를 본 유저의 구매 전환율이 3배 높다"고 결론 내리면 프로덕션 의사결정이 무너집니다. 관찰 데이터에서는 처치 노출 `D`와 오차항 `u`가 독립이 아닌 **내생성(Endogeneity, `E[u | D] ≠ 0`)**이 개입합니다. 구매 의향이 높은 충성 고객일수록 앱을 자주 탐색해 배너에 더 많이 노출되므로, 관측 차이 `E[Y | D = 1] - E[Y | D = 0]`에 선택 편향(Selection Bias)이 섞이기 때문입니다.

이 교란 요인을 구조적으로 절단하는 장치가 **무작위 배정(Randomized Controlled Experiment)**입니다. 네이만-루빈 잠재 결과(Potential Outcomes) 모델에서 개인별 인과 효과는 `τ_i = Y_i(1) - Y_i(0)`이지만 한 유저에게 두 상태를 동시에 관측할 수 없습니다. 해시 버킷으로 배정 지표 `D_i`를 잠재 결과와 독립(`(Y_i(1), Y_i(0)) ⊥ D_i`)으로 만들면 `E[Y_i(0) | D_i = 1] = E[Y_i(0) | D_i = 0]`이 성립해, 표본 평균 차이만으로 불편향 **평균 처치 효과(ATE, `E[Y(1) - Y(0)]`)**를 식별할 수 있습니다.

인과 실험은 귀무가설 `H0: δ = 0`과 대립가설 `H1: δ ≠ 0`의 검정으로 정식화됩니다. 여기서 **`p`-value는 귀무가설이 참일 확률 `P(H0 | Data)`가 아닙니다.** `p`-value는 **`H0`가 참이라는 가정 아래(`P(· | H0)`) 현재 관측 통계량 이상으로 극단적인 결과가 우연히 나올 확률**입니다. 설계자는 두 오류를 함께 통제합니다.

* **제1종 오류(`α`, 유의수준):** `H0`가 참인데도 기각하는 위양성 확률이며 통상 `α = 0.05`입니다.
* **제2종 오류(`β`)와 검정력(Power, `1 - β`):** 실제로 `δ = MDE` 효과가 존재함에도 놓치는 위음성 확률이 `β`이며, 실무 표준 검정력은 `1 - β = 0.80`입니다.

거대 트래픽 서비스에서는 **통계적 유의성과 비즈니스 유의성의 괴리**가 발생합니다. 표준오차 `SE`는 `√n`에 반비례하므로 그룹당 `n = 10,000,000`에 도달하면 전환율 `0.02%p` 노이즈도 `p < 0.001`로 유의하게 뜹니다. 그러나 인프라·유지보수 비용을 회수할 최소 개선 폭이 `0.5%p`라면 비즈니스 가치가 없습니다. 반대로 `n = 500`에서 실험을 닫으면 실제 `2.0%p` 개선 기능도 `p = 0.25`로 폐기되는 저검정력 사고가 납니다.

따라서 실험 전 **최소 감지 효과(MDE `Δ`)**를 먼저 고정하고 그룹당 필요 표본 수 `n`을 역산합니다. 기준 전환율 `p1`과 목표 `p2 = p1 + Δ`, 합동 비율 `p_bar = 0.5 * (p1 + p2)`에서 `H0` 표준오차와 `H1` 표준오차를 분리해 양측 정규 근사하면 아래 공식이 도출됩니다.

```text
n >= [ z_{1 - α/2} * √(2 * p_bar * (1 - p_bar)) + z_{1 - β} * √(p1*(1 - p1) + p2*(1 - p2)) ]^2 / Δ^2
```

연속형 지표는 분산 `σ^2` 기준 `n >= 2 * σ^2 * (z_{1 - α/2} + z_{1 - β})^2 / Δ^2`로 근사됩니다(소표본은 `t`-분포 기반 `power.t.test` 사용). 가장 흔한 실무 장애는 **상대 MDE와 절대 MDE 혼동**입니다. `p1 = 5%`에서 "10% 상대 개선"은 절대 `Δ = 0.005`(`0.5%p`)인데 이를 `Δ = 0.10`으로 잘못 넣으면 분모 `Δ^2`가 `400배` 커져 필요 표본을 200분의 1 이하로 과소 산정합니다.

```r
# 6.4 MDE 기반 그룹당 표본 크기 산정 및 Base R 검정력 검증
required_n_prop <- function(p1, mde_abs, alpha = 0.05, power = 0.80) {
  p2 <- p1 + mde_abs
  p_bar <- 0.5 * (p1 + p2)
  num <- qnorm(1 - alpha / 2) * sqrt(2 * p_bar * (1 - p_bar)) +
    qnorm(power) * sqrt(p1 * (1 - p1) + p2 * (1 - p2))
  ceiling((num / mde_abs)^2)
}

required_n_mean <- function(sd_val, mde_abs, alpha = 0.05, power = 0.80) {
  ceiling(2 * (sd_val^2) * ((qnorm(1 - alpha / 2) + qnorm(power))^2) / (mde_abs^2))
}

n_prop_exact <- required_n_prop(p1 = 0.05, mde_abs = 0.005)
n_prop_baser <- ceiling(power.prop.test(p1 = 0.05, p2 = 0.055, sig.level = 0.05, power = 0.80)$n)
n_prop_wrong <- required_n_prop(p1 = 0.05, mde_abs = 0.10) # 상대/절대 MDE 혼동
n_mean_z <- required_n_mean(sd_val = 15.0, mde_abs = 2.0)
n_mean_baser <- ceiling(power.t.test(delta = 2.0, sd = 15.0, sig.level = 0.05, power = 0.80)$n)

cat("이항 표본(수식 vs power.prop.test):", n_prop_exact, "vs", n_prop_baser, "\n")
cat("상대 MDE 혼동 시 표본 축소 배율:", round(n_prop_exact / n_prop_wrong, 1), "배\n")
cat("연속형 표본(z-근사 vs power.t.test):", n_mean_z, "vs", n_mean_baser, "\n")

set.seed(42)
n_sim <- 2000
x1 <- rbinom(n_sim, size = n_prop_exact, prob = 0.05)
x2 <- rbinom(n_sim, size = n_prop_exact, prob = 0.055)
p_pool <- (x1 + x2) / (2 * n_prop_exact)
z_stat <- (x2 / n_prop_exact - x1 / n_prop_exact) / sqrt(2 * p_pool * (1 - p_pool) / n_prop_exact)
emp_power <- mean(abs(z_stat) >= qnorm(0.975))
cat("실증 검정력(목표 0.80):", round(emp_power, 4), "\n")

stopifnot(abs(n_prop_exact - n_prop_baser) <= 50)
stopifnot(n_prop_exact / n_prop_wrong > 200)
stopifnot(abs(n_mean_z - n_mean_baser) <= 3)
stopifnot(abs(emp_power - 0.80) < 0.03)
```

---

<a id="welch-t-test-permutation-and-bootstrap"></a>
### `6.8` 2표본·비모수 검정의 실무 표준: Welch t-검정, 분할표 검정, 순위합·치환(Permutation)·부트스트랩

실무 온라인 지표는 등분산 정규분포를 거의 따르지 않습니다. 신규 알고리즘은 평균과 함께 꼬리 분산을 키우고, 전환 분할표에는 기대 빈도 5 미만 희소 셀이 끼어들며, 매출(ARPU)·지연시간은 강한 우측 왜곡을 보입니다. 잘못된 검정을 고르면 `H0`에서도 오경보가 폭증하거나 실제 매출 변화를 놓칩니다.

첫째, **등분산 Student `t`-검정 대신 Welch `t`-검정(`t.test(..., var.equal = FALSE)`)이 무조건 기본값**이어야 합니다. Student `t`는 합동 분산 `s_p^2 = ((n1 - 1)s1^2 + (n2 - 1)s2^2) / (n1 + n2 - 2)`를 씁니다. `90:10` 카나리 배포처럼 표본이 불균형(`n1 >> n2`)하고 소수 처치군의 분산이 크면(`σ2 > σ1`), `s_p^2`가 거대 그룹의 작은 분산 쪽으로 쏠려 `SE`를 과소추정하고 제1종 오류율이 `15~35%`까지 치솟습니다. 반면 Welch `t`는 각 그룹 분산을 합치지 않고 `SE = √(s1^2 / n1 + s2^2 / n2)`를 쓰며 **Welch-Satterthwaite 자유도 `ν`**를 적용합니다.

```text
ν = (s1^2 / n1 + s2^2 / n2)^2 / [ (s1^2 / n1)^2 / (n1 - 1) + (s2^2 / n2)^2 / (n2 - 1) ]
```

또한 "Levene/`var.test`로 등분산 사전 검정 후 통과 시 Student `t`, 실패 시 Welch `t`로 분기"하는 패턴은 금지입니다. 사전 검정 기반 조건부 분기는 무조건부 제1종 오류율 통제를 깨뜨리고 비정규성에 취약하며, 실제 등분산에서도 Welch `t`의 검정력 손실은 `1%` 미만이므로 처음부터 `var.equal = FALSE`로 고정합니다.

둘째, **분할표(`prop.test` vs `fisher.test`)**는 기대 빈도 `5`가 분기선입니다. `prop.test`·`chisq.test`의 카이제곱 근사는 모든 셀의 기대 빈도 `E_ij >= 5`일 때만 유효합니다. 희귀 결제 실패나 보안 이벤트처럼 한 자릿수 셀이 포함된 희소 분할표에서는 근사 경고가 뜨고 `p`-value가 부정확해지므로, 주변합 고정 초기하분포로 정확 꼬리 확률을 계산하는 **`fisher.test`**를 사용합니다.

셋째, **왜곡 분포에서 `wilcox.test` 오해와 치환·부트스트랩**입니다. `wilcox.test`(Mann-Whitney U)는 "중앙값 검정"이 아니라 **확률적 우위(`P(X > Y) + 0.5 * P(X = Y) = 0.5`) 검정**입니다. 두 분포 형태가 동일한 순수 위치 이동 가정 아래서만 중앙값 검정과 같을 뿐, 분산·왜도가 다르면 중앙값은 하락했는데 고래 유저 결제로 **평균 ARPU는 급등하는 상황에서 `wilcox.test`가 방향을 놓치거나 반대로 튈 수 있습니다**. 따라서 왜곡 분포에서 **산술 평균(ARPU) 차이**를 분포 가정 없이 검정하려면 라벨 교환 가능성 기반의 **치환 검정(Permutation Test)**과 복원 추출 기반 **비모수 부트스트랩(Bootstrap) 신뢰구간**이 표준입니다.

```r
# 6.8 Welch vs Student t-검정, 희소 분할표 Fisher 검정, 치환·부트스트랩 구현
set.seed(42)

# 1) 90:10 카나리 불균형 + 이분산(대조 sd=10, 처치 sd=30, 동일 평균)
n_sim <- 1500
p_student <- numeric(n_sim)
p_welch <- numeric(n_sim)
for (i in seq_len(n_sim)) {
  g1 <- rnorm(180, mean = 100, sd = 10)
  g2 <- rnorm(20, mean = 100, sd = 30)
  p_student[i] <- t.test(g1, g2, var.equal = TRUE)$p.value
  p_welch[i] <- t.test(g1, g2, var.equal = FALSE)$p.value
}
fpr_student <- mean(p_student < 0.05)
fpr_welch <- mean(p_welch < 0.05)
cat("이분산 카나리 위양성률 - Student:", round(fpr_student, 4), "vs Welch:", round(fpr_welch, 4), "\n")

# 2) 희소 분할표: prop.test 근사 경고 포착 vs fisher.test
sparse_mat <- matrix(c(2, 48, 0, 50), nrow = 2, byrow = TRUE)
prop_warn <- FALSE
prop_res <- withCallingHandlers(
  prop.test(sparse_mat),
  warning = function(w) { prop_warn <<- TRUE; invokeRestart("muffleWarning") }
)
fisher_res <- fisher.test(sparse_mat)
cat("희소 분할표 경고:", prop_warn, "| fisher.test p-val:", round(fisher_res$p.value, 4), "\n")

# 3) 로그정규 ARPU: 순위합(확률적 우위) vs 치환 검정(평균) vs 부트스트랩 CI
ctrl_rev <- rlnorm(150, meanlog = 2.0, sdlog = 0.6)
trt_rev <- rlnorm(150, meanlog = 1.9, sdlog = 1.15)
wilcox_p <- wilcox.test(trt_rev, ctrl_rev)$p.value

perm_mean_test <- function(x, y, B = 2000) {
  obs <- mean(x) - mean(y)
  pooled <- c(x, y)
  nx <- length(x)
  n_tot <- length(pooled)
  diffs <- replicate(B, {
    idx <- sample.int(n_tot, nx, replace = FALSE)
    mean(pooled[idx]) - mean(pooled[-idx])
  })
  (sum(abs(diffs) >= abs(obs)) + 1) / (B + 1)
}

boot_mean_ci <- function(x, y, B = 2000, conf = 0.95) {
  diffs <- replicate(B, mean(sample(x, length(x), TRUE)) - mean(sample(y, length(y), TRUE)))
  quantile(diffs, probs = c((1 - conf) / 2, 1 - (1 - conf) / 2))
}

perm_p <- perm_mean_test(trt_rev, ctrl_rev, B = 2000)
boot_ci <- boot_mean_ci(trt_rev, ctrl_rev, B = 2000)
cat("평균 차:", round(mean(trt_rev) - mean(ctrl_rev), 2),
    "| 중앙값 차:", round(median(trt_rev) - median(ctrl_rev), 2), "\n")
cat("wilcox p:", round(wilcox_p, 4), "| 치환 p:", round(perm_p, 4),
    "| 부트스트랩 CI: [", round(boot_ci[1], 2), ",", round(boot_ci[2], 2), "]\n")

stopifnot(fpr_student > 0.15, abs(fpr_welch - 0.05) < 0.02)
stopifnot(prop_warn, fisher_res$p.value > 0.05)
stopifnot(mean(trt_rev) > mean(ctrl_rev), median(trt_rev) < median(ctrl_rev))
stopifnot(perm_p < 0.05, boot_ci[1] > 0)
```

---

<a id="ab-peeking-sequential-testing-and-srm"></a>
### `7.2` 온라인 A/B 테스트의 치명적 함정: 반복 조회(Peeking) 위양성 폭발과 순차 검정·SRM 게이트

실험 플랫폼의 대형 사고는 대부분 **배정 붕괴(SRM)**와 **반복 조회(Peeking)**에서 발생합니다. 모든 결과 해석의 최상단에는 **0번 게이트 SRM(Sample Ratio Mismatch)**을 두어야 합니다. `50:50` 실험에서 `49,100` 대 `50,900`명이 관측되었다면 이항 표준편차(`√(100,000 × 0.25) ≈ 158.1`) 대비 11배(`χ² ≈ 32.4`)에 달하는 심각한 배정 불균형입니다. 목표 비율에 대한 **`chisq.test` `p`-value가 `0.001` 미만이면 실험을 즉시 폐기**해야 합니다. SRM은 리다이렉트 로깅 유실, 봇 필터 비대칭, 버킷 해시 충돌 신호이므로 하위 지표의 모든 `p`-value가 선택 편향으로 오염되어 있습니다.

SRM을 통과한 뒤에도 매일 대시보드를 보며 `p < 0.05`일 때 조기 종료(Peeking)하면 제1종 오류율이 붕괴합니다. `α = 0.05`는 고정 표본 단회 검정 기준이기 때문입니다. `H0` 하에서 누적 검정 통계량 `Z(t)`는 브라운 운동처럼 요동치며, 반복 로그 법칙에 따라 고정 경계 `±1.96`을 언젠가 반드시 넘습니다. A/A 테스트에서 `20`회 중간 조회를 수행하면 명목 `5%`였던 위양성률이 **`24~30%`로 폭증**합니다.

상시 모니터링과 합법적 조기 종료를 모두 확보하려면 다음 두 순차 기법을 적용합니다.

1. **그룹 순차 검정(O'Brien-Fleming `α`-소비 경계):** 계획된 `K`번의 점검 시점(정보 비율 `t_k = k / K`)에 대해 누적 제1종 오류가 `α`를 넘지 않도록 경계 `c_k = c_OBF / √(t_k)`를 배치합니다. 초기 시점 경계를 매우 높게 잡아 노이즈 조기 종료를 막는 대신 최종 시점(`t_K = 1`) 임계치를 `2.126`(`K = 20`, `α = 0.05`)으로 `1.96` 부근에 유지해 최대 표본 증가를 `2~3%` 이내로 억제합니다.
2. **항상 유효한 `p`-value(Always-Valid p-values, mSPRT):** 점검 횟수 `K`를 미리 정할 수 없을 때 사용합니다. 평균 차이 `θ`에 혼합 사전분포 `θ ~ N(0, τ²)`를 적분해 `H0` 하에서 기댓값이 `1`인 **음이 아닌 마팅게일 `Λ_n`**을 구성합니다.

```text
Λ_n = √(V_n / (V_n + τ²)) * exp( (Δ_n^2 * τ²) / (2 * V_n * (V_n + τ²)) )
```

`Δ_n = X̄_n - Ȳ_n`, `V_n = s_x^2 / n_x + s_y^2 / n_y`일 때, **빌의 부등식(Ville's Inequality)**에 의해 `P_{H0}(∃ n >= 1: Λ_n >= 1 / α) <= α`가 성립하므로 `p_valid(n) = min_{m <= n} min(1, 1 / Λ_m)`은 매 이벤트마다 조회해도 제1종 오류를 `α` 이하로 통제합니다. 단, OBF 대비 표본이 `15~25%` 더 필요하고 MDE 규모에 맞춘 `τ²` 설정이 중요합니다.

```r
# 7.2 SRM 게이트, Peeking 위양성 폭발, O'Brien-Fleming 및 mSPRT 검증
set.seed(42)

# 1) Gate 0: SRM 탐지
srm_test <- chisq.test(c(control = 49100, treatment = 50900), p = c(0.5, 0.5))
cat("SRM 50:50 적합도 p-value:", format(srm_test$p.value, scientific = TRUE), "\n")
stopifnot(srm_test$p.value < 0.001)

# 2) OBF 경계 상수 c_OBF 중점 수치 적분 캘리브레이션
calibrate_obf <- function(K = 20, alpha = 0.05, m = 240) {
  tail_prob <- function(c_val) {
    b <- c_val * sqrt(K)
    h <- 2 * b / m
    grid <- seq(-b + h / 2, b - h / 2, length.out = m)
    dens <- dnorm(grid)
    trans <- outer(grid, grid, function(y, x) dnorm(y - x)) * h
    for (k in 2:K) dens <- as.vector(trans %*% dens)
    1 - sum(dens) * h
  }
  uniroot(function(c_val) tail_prob(c_val) - alpha, interval = c(1.9, 2.3))$root
}

K <- 20
c_obf <- calibrate_obf(K = K, alpha = 0.05)
obf_bounds <- c_obf / sqrt((1:K) / K)

msprt_p <- function(delta_hat, v_hat, tau2_val) {
  lambda <- sqrt(v_hat / (v_hat + tau2_val)) *
    exp((delta_hat^2 * tau2_val) / (2 * v_hat * (v_hat + tau2_val)))
  pmin(1, cummin(1 / lambda))
}

n_sim <- 2000; batch <- 100; sigma <- 1.0; tau2 <- 0.05
idx <- (1:K) * batch
v_known <- 2 * (sigma^2) / idx
aa_naive <- aa_obf <- aa_msprt <- ab_msprt <- logical(n_sim)

for (i in seq_len(n_sim)) {
  x0 <- rnorm(K * batch, 0, sigma)
  y0 <- rnorm(K * batch, 0, sigma)
  y1 <- rnorm(K * batch, 0.25, sigma)
  dx0 <- cumsum(x0)[idx] / idx
  dy0 <- cumsum(y0)[idx] / idx
  dy1 <- cumsum(y1)[idx] / idx
  z_aa <- (dy0 - dx0) / sqrt(v_known)

  aa_naive[i] <- any(abs(z_aa) >= qnorm(0.975))
  aa_obf[i] <- any(abs(z_aa) >= obf_bounds)
  aa_msprt[i] <- any(msprt_p(dy0 - dx0, v_known, tau2) <= 0.05)
  ab_msprt[i] <- any(msprt_p(dy1 - dx0, v_known, tau2) <= 0.05)
}

cat(sprintf("K=%d 위양성률 -> Peeking: %.3f | OBF: %.3f | mSPRT: %.3f (Power=%.3f)\n",
            K, mean(aa_naive), mean(aa_obf), mean(aa_msprt), mean(ab_msprt)))

stopifnot(mean(aa_naive) >= 0.23 && mean(aa_naive) <= 0.30)
stopifnot(abs(mean(aa_obf) - 0.05) < 0.015)
stopifnot(mean(aa_msprt) <= 0.05, mean(ab_msprt) >= 0.99)
```

---

<a id="multiple-testing-fwer-vs-bh-fdr"></a>
### `7.6` 다중 가설 검정 폭발 방어: FWER(Bonferroni · Holm) vs 위발견율(Benjamini-Hochberg FDR)

시간 축의 Peeking을 막았더라도 `M`개 세그먼트나 `M = 200`개 마이크로서비스 스트림을 동시 검정(공간 축 다중성)하면 위양성이 폭발합니다. 모든 가설이 `H0`일 때 개별 `α = 0.05`를 적용하면 최소 1개 위양성 확률인 **가족별 오류율(FWER)**은 `1 - (1 - α)^M`이 됩니다. `M = 20`이면 `1 - 0.95^20 ≈ 64.2%`이며, `M = 200`개 정상 스트림 감시에서는 매 윈도우 기댓값 `Mα = 10`개의 오탐 경보가 쏟아집니다. 통제 기준은 두 축으로 갈립니다.

* **FWER 제어(`P(V >= 1) <= α`):** 단 1건의 오탐도 막아야 하는 규제·핵심 가드레일에 씁니다. **Bonferroni**(`p_i <= α / M`)는 임의 의존성에서도 성립하지만 `M`이 커지면 검정력이 급락합니다. 반면 **Holm-Bonferroni(Step-down)**는 오름차순 정렬 후 `k = 1`부터 `p_{(k)} <= α / (M - k + 1)`이 처음 깨지기 직전까지만 기각합니다. 임의 의존성에서도 FWER를 보장하면서 Bonferroni를 수학적으로 항상 지배하므로, FWER가 필요하면 무조건 Holm을 선택합니다.
* **FDR 제어(`E[V / max(R, 1)] <= α`) — Benjamini-Hochberg(Step-up):** 기각된 전체 경보 `R` 중 오탐 `V`의 기대 비율을 `α` 이하로 통제합니다. 정렬된 `p_{(1)} <= ... <= p_{(M)}`에서 **`p_{(k)} <= (k / M) * α`를 만족하는 가장 큰 순위 `k*`**를 찾아 `1 .. k*`를 일괄 기각합니다. 독립·PRDS 조건에서 유효하며(임의 음의 의존성 방어는 조화급수 `H_M`을 나누는 Benjamini-Yekutieli 사용), 탐색적 세그먼트 분석이나 `M = 200`개 스트림 이상 탐지에서 높은 재현율을 지킵니다.

스트리밍 실무에서 BH-FDR의 치명적 함정은 **극소 표본 스트림 혼입에 따른 검정력 희석**입니다. 윈도우 내 거래가 `1~2`건뿐인 스트림까지 `M`에 넣으면 이산적이고 큰 `p`-value가 대량 유입되어 분모 `M`만 부풀리고, 결과적으로 `(k / M) * α` 임계선이 내려앉아 실제 장애 스트림의 재현율이 급락합니다. 이를 막으려면 **`H0` 하에서 검정 통계량과 독립인 메타데이터(예: 총 트래픽 건수 `n_i >= n_min`)로 사전 필터링**을 거쳐야 BH-FDR 보장과 검정력을 동시에 지킬 수 있습니다.

```r
# 7.6 Holm FWER, BH-FDR 구현, p.adjust 검증 및 극소 표본 희석 복원 실증
holm_fwer_adj <- function(p) {
  m <- length(p); ord <- order(p)
  adj_ord <- pmin(1, cummax(p[ord] * (m - seq_len(m) + 1)))
  out <- numeric(m); out[ord] <- adj_ord; out
}

bh_fdr_adj <- function(p) {
  m <- length(p); ord <- order(p)
  adj_ord <- pmin(1, rev(cummin(rev((m / seq_len(m)) * p[ord]))))
  out <- numeric(m); out[ord] <- adj_ord; out
}

bh_reject_mask <- function(p, alpha = 0.05) {
  m <- length(p); ord <- order(p)
  passed <- which(p[ord] <= (seq_len(m) / m) * alpha)
  mask <- logical(m)
  if (length(passed) > 0) mask[ord[seq_len(max(passed))]] <- TRUE
  mask
}

set.seed(42)
sample_p <- c(0.0004, 0.009, 0.014, 0.032, 0.045, runif(15, 0.2, 0.95))
stopifnot(max(abs(holm_fwer_adj(sample_p) - p.adjust(sample_p, method = "holm"))) < 1e-12)
stopifnot(max(abs(bh_fdr_adj(sample_p) - p.adjust(sample_p, method = "BH"))) < 1e-12)

# M = 200 스트림 100윈도우 시뮬레이션: 정상 고표본 30, 이상 고표본 10, 극소 표본(n=2) 160
m_null <- 30; m_alt <- 10; m_tiny <- 160
is_alt <- c(rep(FALSE, m_null), rep(TRUE, m_alt), rep(FALSE, m_tiny))
n_stream <- c(rep(120, m_null + m_alt), rep(2, m_tiny))
eligible <- n_stream >= 30
n_win <- 100
rec_un <- rec_fl <- fdp_fl <- numeric(n_win)

for (w in seq_len(n_win)) {
  p_vals <- vapply(seq_along(n_stream), function(i) {
    t.test(rnorm(n_stream[i], if (is_alt[i]) 0.29 else 0.0, 1.0), mu = 0)$p.value
  }, numeric(1))
  r_un <- bh_reject_mask(p_vals, alpha = 0.05)
  rec_un[w] <- sum(r_un & is_alt) / m_alt

  r_fl <- logical(length(p_vals))
  r_fl[eligible] <- bh_reject_mask(p_vals[eligible], alpha = 0.05)
  rec_fl[w] <- sum(r_fl & is_alt) / m_alt
  fdp_fl[w] <- sum(r_fl & !is_alt) / max(sum(r_fl), 1)
}

cat(sprintf("무필터 BH 재현율(M=200): %.3f | 사전 필터링 BH 재현율(M=40): %.3f (평균 FDR=%.3f)\n",
            mean(rec_un), mean(rec_fl), mean(fdp_fl)))

stopifnot(mean(rec_fl) - mean(rec_un) >= 0.20)
stopifnot(mean(fdp_fl) <= 0.05)
```

---

### 구획 5 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **MDE와 검정력 설계** | 무작위 배정으로 내생성(`E[u \| D] ≠ 0`) 제거 후 MDE `Δ`, `α = 0.05`, `1 - β = 0.80`으로 그룹당 표본 역산 | 대형 트래픽에서 `0.02%p` 잡음에 `p < 0.001` 오배포, 또는 상대·절대 MDE 혼동으로 표본 `220배+` 과소 산정 | 상대 개선율과 절대 `Δ` 단위를 분리 검증하고 `power.prop.test`·`power.t.test`로 사전 고정 |
| **2표본·비모수 검정** | Welch `t`는 Satterthwaite 자유도로 이분산 방어; `wilcox.test`는 `P(X > Y)` 검정; 평균엔 치환·부트스트랩 | `90:10` 카나리 이분산에 Student `t`를 써서 위양성 `30%+` 폭발, 또는 희소 셀 `prop.test` 근사 붕괴 | `t.test(..., var.equal = FALSE)` 고정, 기대 빈도 `< 5`면 `fisher.test`, 왜곡 ARPU 평균엔 치환·부트스트랩 |
| **SRM & 순차 검정** | `chisq.test`로 `50:50` 배정 검증; OBF는 `c_OBF / √t_k`, mSPRT는 마팅게일 `Λ_n`으로 항상 유효한 `p` 산출 | 로깅 유실 SRM 상태에서 효과 과대 해석, 또는 20회 Peeking으로 A/A 위양성률이 `24~30%`로 폭증 | `p < 0.001` SRM 게이트를 0순위로 차단하고 상시 모니터링에는 OBF 또는 mSPRT 신뢰수열 도입 |
| **다중 검정(FWER vs FDR)** | Holm은 `α / (M - k + 1)` step-down FWER, BH는 `p_{(k)} <= (k / M) * α` step-up으로 `E[V / max(R, 1)] <= α` | `M = 200` 무보정 시 매 윈도우 `Mα = 10`개 오탐, 극소 표본(`n = 2`) 혼입 시 `M` 팽창으로 BH 재현율 급락 | 가드레일·규제는 Holm(`p.adjust(..., "holm")`), 대규모 스트림은 독립 표본 수 사전 필터 후 `BH` 적용 |

> **면접 꼬리질문 1문장 방어선**
> * **Q. `p = 0.03`은 귀무가설이 참일 확률이 `3%`라는 뜻인가요, 그리고 1,000만 명 실험에서 `p < 0.001`이면 무조건 배포해야 하나요?**
>   **A.** `p`-value는 `P(H0 | Data)`가 아니라 `H0`가 참일 때 관측치 이상 극단값이 나올 조건부 확률이며, 1,000만 명 표본에서는 `0.02%p` 노이즈도 `p < 0.001`이 뜨므로 사전에 정한 절대 MDE와 ROI 기준으로 배포를 판단해야 합니다.
> * **Q. 왜 등분산 검정(Levene/F-test) 후 Student `t`와 Welch `t`를 골라 쓰면 안 되나요?**
>   **A.** 사전 등분산 검정에 따른 조건부 분기는 무조건부 제1종 오류율 통제를 왜곡하고 비정규성에 민감한 반면, Welch `t`-검정은 실제 등분산에서도 검정력 손실이 `1%` 미만이므로 처음부터 Welch `t`를 일괄 적용합니다.
> * **Q. 매출 데이터에서 `wilcox.test` 결과와 평균 ARPU 차이의 방향이 어긋나는 이유는 무엇인가요?**
>   **A.** `wilcox.test`는 순수 위치 이동 가정이 없으면 중앙값 검정이 아니라 확률적 우위 `P(X > Y)` 검정이므로 꼬리 분산이 변하면 평균 방향과 어긋날 수 있으며, 평균 ARPU 차이는 치환 검정이나 부트스트랩으로 검정해야 합니다.
> * **Q. BH-FDR 파이프라인에 거래가 1~2건뿐인 스트림을 그대로 넣으면 어떤 문제가 생기나요?**
>   **A.** 극소 표본 스트림의 이산적이고 큰 `p`-value가 전체 가설 수 `M`만 부풀려 `(k / M) * α` 임계선을 낮추므로, `H0` 하에서 검정 통계량과 독립인 최소 표본 수 메타데이터 필터링을 먼저 통과시켜야 합니다.

> **Python(NumPy·SciPy·statsmodels) & 프로덕션 데이터 파이프라인 방어 노트**
> 1. **`scipy.stats.ttest_ind`의 `equal_var=True` 기본값 역전 함정과 다중 보정 API 대조:** Base R `t.test()`는 기본값이 `var.equal = FALSE`(Welch)이지만, Python `scipy.stats.ttest_ind(a, b)`는 기본값이 **`equal_var=True`(Student)**로 역전되어 있어 카나리·이분산 파이프라인에서 반드시 `equal_var=False`를 명시해야 합니다. 다중 검정은 SciPy 1.11+ `scipy.stats.false_discovery_control(ps, method="bh")`나 `statsmodels.stats.multitest.multipletests(ps, method="fdr_bh")`로 Base R `p.adjust(p, method = "BH")`와 동일한 결과를 얻습니다.
> 2. **CUPED(Controlled-experiment Using Pre-Experiment Data) 분산 축소:** 실험 전 동일 지표 `X`는 무작위 배정으로 두 그룹의 기댓값이 같으므로, 실험 중 지표 `Y`에서 공변량 항을 뺀 **`Y_cuped = Y - θ * (X - E[X])`**(`θ = Cov(Y, X) / Var(X)`)를 쓰면 불편향성을 유지하면서 분산을 **`Var(Y) * (1 - ρ^2)`**로 줄여(`ρ = 0.7`이면 표본·기간 약 `49%` 절감) 검정력을 크게 높입니다.
> 3. **프로덕션 3단 게이트 순서:** ① `chisq.test` **SRM 게이트(`p < 0.001` 중단)** → ② `H0` 독립 표본 수 필터 및 **CUPED 분산 축소** → ③ 단일 OEC는 OBF/mSPRT 순차 판정, 보조 지표는 **Holm(가드레일) vs BH-FDR(탐색)**로 분리 보정합니다.

---

## 구획 6. 수치 선형대수 안정성, PCA, 볼록 최적화·ELBO, 강건 분포 드리프트 감시 (`8.0 → 10.0`)

---

<a id="normal-equations-condition-number-collapse"></a>
### `8.0` [Bridge 5] 수식과 부동소수점 하드웨어의 단층: 정규방정식 solve(t(X) %*% X)의 조건수 제곱 붕괴

이전 구획에서는 무한 정밀도 실수 산술을 전제로 닫힌 해 `w_hat = (X^T X)^-1 X^T y`를 다뤘습니다. 그러나 IEEE 754 FP64 하드웨어는 정밀도 53비트(명시적 가수부 52비트, `ε_mach = 2^-52 ≈ 2.22 × 10^-16`, 유효숫자 약 15~17자리)만 표현합니다. 수식상 동치인 정규방정식 `X^T X w = X^T y`는 하드웨어 위에서 **조건수를 제곱으로 증폭해 유효숫자를 전멸**시킵니다.

1. **조건수 정의와 제곱 증폭:** `X ∈ ℝ^(m×n)`의 특이값 분해 `X = U Σ V^T`(`σ_1 ≥ ... ≥ σ_r ≥ 0`)에서 조건수 `κ(X) = σ_max / σ_min`은 입력 섭동 대비 해의 상대 오차 증폭 배율 상한입니다. 정규방정식을 세우면 `X^T X = V Σ^2 V^T`가 되어 **`κ(X^T X) = κ(X)^2`**로 뜁니다. `κ(X) ≈ 10^8`일 때 `X` 자체에는 아직 약 8자리의 정밀도가 남아 있지만, `crossprod(X)`를 만드는 순간 조건수가 `10^16 ≈ 1 / ε_mach`에 도달해 FP64 16자리가 반올림 잡음으로 사라집니다.
2. **프로덕션 장애 시나리오 — Dummy Variable Trap과 파생 공선성:** 원화 금액(`x_krw`)과 달러 환산 금액(`x_usd = x_krw / 1350`)을 같이 넣거나 절편항과 원-핫 인코딩 전체 컬럼을 동시에 투입하면 `σ_min = 0`이 됩니다. 이때 `solve(crossprod(X), ...)`는 `system is computationally singular` 오류로 서비스를 중단시키거나 미세 잡음 아래 가중치가 ±수백만으로 요동칩니다.
3. **`qr.solve()` 허용오차 실무 주의:** `qr.solve(X, y)`는 `X^T X` 없이 `X`를 직접 분해해 정확히 풀리지만, Base R `qr()`의 기본 랭크 절삭 기준 `tol = 1e-7`을 그대로 두면 `κ(X) = 10^8`(`σ_min = 10^-8 < 1e-7`)도 특이로 판정하므로 고조건수 정칙 문제에서는 `tol = 1e-12`를 명시해야 합니다.

```r
options(warn = 2)
set.seed(42)

n <- 200L; p <- 2L
U <- qr.Q(qr(matrix(rnorm(n * p), n, p)))
V <- qr.Q(qr(matrix(rnorm(p * p), p, p)))
X <- U %*% diag(c(1.0, 1e-8)) %*% t(V)
w_true <- c(3.0, -2.0)
y <- as.numeric(X %*% w_true)

k_X <- kappa(X, exact = TRUE)
k_XtX <- kappa(crossprod(X), exact = TRUE)
cat(sprintf("kappa(X)=%.3e, kappa(X^T X)=%.3e\n", k_X, k_XtX))
stopifnot(k_X > 5e7, k_XtX > 1e15)

# 정규방정식 붕괴 및 Dummy Variable Trap 에러 포착
ne_fail <- tryCatch({
  w_ne <- solve(crossprod(X), crossprod(X, y))
  max(abs(w_ne - w_true)) > 1e-2
}, error = function(e) TRUE)
stopifnot(ne_fail)

x_krw <- runif(100L, 1e4, 1e5)
X_trap <- cbind(1.0, x_krw, x_krw / 1350.0)
y_trap <- 5.0 + 0.01 * x_krw + rnorm(100L, sd = 0.5)
trap_fail <- tryCatch({ solve(crossprod(X_trap), crossprod(X_trap, y_trap)); FALSE }, error = function(e) TRUE)
stopifnot(trap_fail)

# qr.solve: 조건수 제곱 없이 해 복원
w_qr <- qr.solve(X, y, tol = 1e-12)
cat(sprintf("qr.solve max abs err=%.3e\n", max(abs(w_qr - w_true))))
stopifnot(max(abs(w_qr - w_true)) < 1e-6)
```

---

<a id="householder-qr-and-svd-pseudoinverse"></a>
### `8.4` 수치 선형대수 표준 해법: Householder QR 분해(lm.fit)와 SVD 의사역행렬·스펙트럼 Ridge 감쇠

조건수 제곱을 피하는 표준 해법은 직교 변환으로 최소제곱 문제를 직접 푸는 **Householder QR**, **SVD 의사역행렬**, 그리고 대규모 시스템용 **Ridge Cholesky·CG**입니다.

1. **Householder QR(`X = Q R`)과 `lm.fit()`:** Householder 반사 행렬로 `X ∈ ℝ^(m×n)`을 직교 행렬 `Q`(`Q^T Q = I_r`)와 상삼각 행렬 `R`로 분해하면 `κ(Q) = 1`이므로 `κ(R) = κ(X)`가 유지됩니다. 최소제곱 해는 **`R w = Q^T y`**를 `backsolve()`로 풀어 얻습니다. R의 `lm.fit()`은 내부적으로 열 피벗 QR(`dqrdc2`)을 사용해 랭크 결핍 열(`rank < p`)을 뒤로 밀어 `NA`로 격리하므로 Dummy Variable Trap에서도 멈추지 않습니다.
2. **SVD 의사역행렬과 스펙트럼 Ridge 감쇠:** `X = U Σ V^T`에서 Moore-Penrose 의사역행렬 `X^+ = V Σ^+ U^T`는 `s_i <= rcond * σ_max`인 미세 특이값을 `0`으로 절삭해 최소 L2 노름(`min ‖w‖_2`) 안정해를 구합니다. 반면 L2 정칙화 Ridge 해 `(X^T X + λ I)^-1 X^T y`는 SVD 기저에서 **`w_ridge = ∑_{i=1}^r [σ_i / (σ_i^2 + λ)] (u_i^T y) v_i`**와 일치하며, `σ_i ≪ √λ`인 잡음 성분을 부드럽게 감쇠시킵니다.
3. **고차원 희소 행렬 트레이드오프:** 전체 SVD 비용은 `O(m n^2)`(`m ≥ n`)이므로 피처 수 `n`이 수만 이상으로 커지면 연산·메모리 병목이 발생합니다. 이때는 `λ > 0`으로 **`X^T X + λ I`**에 엄밀한 양정치성(`λ_min ≥ λ`)을 부여한 뒤, 역행렬 대신 **Cholesky 분해(`chol()`, 약 `n^3 / 3` 플롭스 · `O(n^3)`)**나 행렬-벡터 곱(`O(k · nnz)`)만 반복하는 **켤레기울기법(CG)**을 선택합니다.

```r
options(warn = 2)
set.seed(42)

qr_solve_manual <- function(X, y, tol = 1e-7) {
  qrobj <- qr(X, tol = tol)
  r <- qrobj$rank
  R <- qr.R(qrobj)[seq_len(r), seq_len(r), drop = FALSE]
  Qty <- crossprod(qr.Q(qrobj)[, seq_len(r), drop = FALSE], y)
  w <- rep(NA_real_, ncol(X))
  w[qrobj$pivot[seq_len(r)]] <- as.numeric(backsolve(R, Qty))
  w
}

damped_svd_solve <- function(X, y, ridge_lambda = 0.0, rcond = 1e-12) {
  sv <- svd(X); s <- sv$d
  if (!length(s) || s[1L] == 0.0) return(rep(0.0, ncol(X)))
  keep <- s > (rcond * s[1L])
  if (!any(keep)) return(rep(0.0, ncol(X)))
  ut_y <- as.numeric(crossprod(sv$u[, keep, drop = FALSE], y))
  sk <- s[keep]
  as.numeric(sv$v[, keep, drop = FALSE] %*% ((sk / (sk * sk + ridge_lambda)) * ut_y))
}

chol_ridge_solve <- function(X, y, ridge_lambda) {
  stopifnot(ridge_lambda > 0.0)
  R_c <- chol(crossprod(X) + diag(ridge_lambda, ncol(X)))
  z <- backsolve(R_c, crossprod(X, y), transpose = TRUE)
  as.numeric(backsolve(R_c, z))
}

x_krw <- runif(120L, 1e4, 1e5)
Xc <- cbind(1.0, x_krw, x_krw / 1350.0)
yo <- 5.0 + 0.01 * x_krw + rnorm(120L, sd = 0.5)

w_lm <- unname(lm.fit(Xc, yo)$coefficients)
w_qr <- qr_solve_manual(Xc, yo)
stopifnot(is.na(w_lm[3L]), is.na(w_qr[3L]), max(abs(w_lm[1:2] - w_qr[1:2])) < 1e-10)

w_pinv <- damped_svd_solve(Xc, yo, ridge_lambda = 0.0, rcond = 1e-12)
stopifnot(abs(sum((yo - Xc[, 1:2] %*% w_lm[1:2])^2) - sum((yo - Xc %*% w_pinv)^2)) < 1e-8)

diff_ridge <- max(abs(damped_svd_solve(Xc, yo, 10.0) - chol_ridge_solve(Xc, yo, 10.0)))
cat(sprintf("Ridge SVD vs Cholesky max diff=%.3e\n", diff_ridge))
stopifnot(diff_ridge < 1e-10)
```

---

<a id="pca-eckart-young-and-scaling-leakage"></a>
### `8.8` 주성분 분석(PCA)의 스펙트럼 분해·Eckart-Young 최적 근사와 스케일 독점·데이터 누수 방어

PCA는 상관관계가 높은 고차원 피처를 직교 기저로 압축합니다. 스펙트럼 정리와 Eckart-Young 정리가 이 기저의 수학적 유일성과 최적성을 보증합니다.

1. **라그랑주 승수법과 Eckart-Young 근사:** 중심화 행렬 `X_c ∈ ℝ^(m×d)`의 공분산 `Σ = (1 / (m - 1)) X_c^T X_c` 위에서 `‖u‖_2 = 1` 제약 아래 투영 분산 `u^T Σ u`를 최대화하면 `∇_u [u^T Σ u - λ(u^T u - 1)] = 0`에서 **`Σ u = λ u`**가 유도됩니다. `Σ`는 실대칭 PSD 행렬이므로 스펙트럼 정리에 의해 직교 고유분해 `U Λ U^T`가 존재하며(`λ_1 ≥ ... ≥ λ_d ≥ 0`), 상위 `k`축 `U_k` 사영은 설명 분산 비율 `∑_{i=1}^k λ_i / ∑_{j=1}^d λ_j`를 최대화하는 동시에 모든 랭크-`k` 근사 중 프로베니우스 재구성 오차 **`‖X_c - X_c U_k U_k^T‖_F^2 = (m - 1) ∑_{i=k+1}^d λ_i`**를 최소화합니다(Eckart-Young-Mirsky 정리).
2. **`prcomp()` vs `princomp()`:** `prcomp()`는 중심화 행렬에 직접 SVD를 적용해 조건수 제곱을 피하고 `m < n`에서도 동작합니다. 반면 `princomp()`는 `cov(X)`의 고유분해를 쓰므로 조건수를 제곱시키며 `m < n`에서 오류를 냅니다.
3. **프로덕션 3대 장애 시나리오:**
   - **스케일 독점:** 나이(`20~80`)와 연봉(`3천만~1.5억`)을 `scale. = FALSE`로 넣으면 연봉 분산이 나이보다 **`10^12`배** 커서 `PC1`이 연봉 단일 축(`|나이 적재값| ≈ 10^-7`)을 독점합니다. 반드시 `scale. = TRUE`를 적용해야 합니다.
   - **데이터 누수:** 전체 셋에 `prcomp()`를 돌리거나 평가 셋을 재적합하면 통계 누수·축 반전이 일어납니다. 학습 셋의 `center`, `scale`, `rotation`만 고정해 `predict(pca_fit, X_test)`로 투영해야 합니다.
   - **판별 경계 불일치:** PCA는 라벨 `y`를 보지 않는 비지도 기법이므로 클래스 분리 신호가 저분산 축(`PC2`)에 있으면 `PC1` 축소 시 분류 정확도가 급락합니다.

```r
options(warn = 2)
set.seed(42)

m_tr <- 150L
age_tr <- rnorm(m_tr, 40.0, 10.0)
sal_tr <- 5e7 + 1.2e6 * (age_tr - 40.0) + rnorm(m_tr, sd = 1.5e7)
X_tr <- cbind(age = age_tr, salary = sal_tr)

# 1) scale. = FALSE 시 연봉 분산(10^12배)의 PC1 독점
pca_raw <- prcomp(X_tr, center = TRUE, scale. = FALSE)
stopifnot(var(sal_tr) / var(age_tr) > 1e12, abs(pca_raw$rotation["salary", 1L]) > 0.999999)

# 2) scale. = TRUE + Eckart-Young 프로베니우스 오차 항등식
pca_sc <- prcomp(X_tr, center = TRUE, scale. = TRUE)
X_sc <- scale(X_tr, center = pca_sc$center, scale = pca_sc$scale)
U_1 <- pca_sc$rotation[, 1L, drop = FALSE]
frob_sq <- sum((X_sc - (X_sc %*% U_1) %*% t(U_1))^2)
exp_sq <- pca_sc$sdev[2L]^2 * (m_tr - 1L)
cat(sprintf("Eckart-Young err^2=%.6f (theory=%.6f)\n", frob_sq, exp_sq))
stopifnot(abs(frob_sq - exp_sq) < 1e-10)

# 3) 학습 통계 고정 사영으로 평가 셋 데이터 누수 차단
age_te <- rnorm(50L, 55.0, 12.0)
X_te <- cbind(age = age_te, salary = 7e7 + 1.2e6 * (age_te - 40.0) + rnorm(50L, sd = 1.5e7))
Z_man <- scale(X_te, center = pca_sc$center, scale = pca_sc$scale) %*% pca_sc$rotation
stopifnot(max(abs(Z_man - predict(pca_sc, newdata = X_te))) < 1e-12)

# 4) 저분산 축(PC2)에 판별 신호가 있을 때 PC1 단독 정확도 붕괴
n_c <- 200L; cls <- rep(c(-1.0, 1.0), each = n_c / 2L)
X_cls <- cbind(x1 = rnorm(n_c, 0.0, 20.0), x2 = 2.0 * cls + rnorm(n_c, 0.0, 0.25))
pca_cls <- prcomp(X_cls, center = TRUE, scale. = FALSE)
acc1 <- max(mean(ifelse(pca_cls$x[, 1L] > 0, 1, -1) == cls), 1 - mean(ifelse(pca_cls$x[, 1L] > 0, 1, -1) == cls))
acc2 <- max(mean(ifelse(pca_cls$x[, 2L] > 0, 1, -1) == cls), 1 - mean(ifelse(pca_cls$x[, 2L] > 0, 1, -1) == cls))
cat(sprintf("Class acc: PC1=%.3f vs PC2=%.3f\n", acc1, acc2))
stopifnot(acc1 < 0.65, acc2 > 0.98)
```

---

<a id="convex-optimization-hessian-and-gd-step"></a>
### `9.2` 볼록 최적화 기하학: 헤시안 양반정치(PSD) 전역 최적성과 이방성 곡률 경사하강법 발산 임계 조건

닫힌 해가 없는 볼록 손실함수 최적화에서는 헤시안 행렬 `H = ∇^2 f(w)`의 고유값 구조가 전역 최적성과 수렴 속도를 결정합니다.

1. **헤시안 양반정치(PSD)와 전역 최적성:** 2차 테일러 전개 `f(y) = f(x) + ∇f(x)^T (y - x) + (1/2)(y - x)^T H(ξ) (y - x)`에서 모든 점의 헤시안이 PSD(`v^T H v ≥ 0`)이면 1차 접평면이 항상 함수 아래에 놓입니다(`f(y) ≥ f(x) + ∇f(x)^T (y - x)`). 따라서 `∇f(x^*) = 0`인 정류점은 곧 전역 최솟값입니다.
2. **이방성 곡률의 발산 임계 조건:** 이차 볼록 함수 `f(w) = (1/2) w^T H w`(`0 < λ_min ≤ ... ≤ λ_max`)에 경사하강법 `w_{t+1} = (I - η H) w_t`를 적용해 고유벡터 기저로 분해하면 각 축 오차는 매 스텝 `|1 - η λ_i|`배 변합니다. 전 방향 수렴 조건은 `|1 - η λ_max| < 1`, 즉 **`0 < η < 2 / λ_max`**입니다. `λ_max = 100`일 때 임계치 `0.02`를 넘어 `η = 0.025`를 쓰면 `|1 - 2.5| = 1.5 > 1`이 되어 가파른 축이 부호를 바꾸며 `1.5^t`로 폭발합니다.
3. **조건수 `κ` 병목과 모멘텀·BFGS 대안:** 최적 고정 학습률 `η^* = 2 / (λ_max + λ_min)`에서도 오차 감소율은 헤시안 조건수 `κ = λ_max / λ_min`에 묶인 **`((κ - 1) / (κ + 1))^t`**입니다. 이방성 협곡(`λ_max = 100, λ_min = 1`)에서는 벽면 발산을 피하려 `η < 0.02`로 낮추는 순간 완만한 바닥 축이 정체됩니다. 이때 **Polyak 모멘텀**은 벽면 진동을 상쇄하며 `((√κ - 1) / (√κ + 1))^t`로 가속하고, **Base R `optim(..., method = "BFGS")`**는 역헤시안 근사 `B_t ≈ H^-1`로 협곡을 등방성으로 전처리해 훨씬 적은 평가 횟수로 기계 정밀도에 도달합니다(단, `d`가 매우 크면 `O(d^2)` 메모리 대신 `O(m d)`인 L-BFGS를 사용합니다).

```r
options(warn = 2)

quad_gd_trace <- function(lam_min, lam_max, lr, steps = 20L) {
  x <- 1.0; y <- 1.0
  for (s in seq_len(steps)) {
    x <- x - lr * (lam_min * x)
    y <- y - lr * (lam_max * y)
  }
  c(abs_x = abs(x), abs_y = abs(y))
}

# 1) 임계 조건 2 / lam_max = 0.02 초과(lr = 0.025) 시 발산 실증
div <- quad_gd_trace(1.0, 100.0, lr = 0.025, steps = 10L)
cat(sprintf("Diverged GD (lr=0.025, 10 steps): |x|=%.4f, |y|=%.4f\n", div["abs_x"], div["abs_y"]))
stopifnot(div["abs_y"] > 50.0)

# 2) 최적 고정 학습률 수렴률 ((kappa-1)/(kappa+1))^t 검증
lmin <- 1.0; lmax <- 100.0; kh <- lmax / lmin
lr_opt <- 2.0 / (lmax + lmin)
opt_tr <- quad_gd_trace(lmin, lmax, lr = lr_opt, steps = 50L)
rate <- ((kh - 1.0) / (kh + 1.0))^50L
stopifnot(abs(opt_tr["abs_x"] - rate) < 1e-12, abs(opt_tr["abs_y"] - rate) < 1e-12)

# 3) 회전된 협곡: Vanilla GD vs Polyak 모멘텀 vs BFGS
th <- pi / 5.0
Q <- matrix(c(cos(th), sin(th), -sin(th), cos(th)), 2L, 2L)
H <- Q %*% diag(c(lmin, lmax)) %*% t(Q)
f_q <- function(w) 0.5 * as.numeric(crossprod(w, H %*% w))
g_q <- function(w) as.numeric(H %*% w)

w_gd <- c(5.0, -3.0)
for (s in seq_len(80L)) w_gd <- w_gd - lr_opt * g_q(w_gd)

a_m <- 4.0 / (sqrt(lmax) + sqrt(lmin))^2
b_m <- ((sqrt(kh) - 1.0) / (sqrt(kh) + 1.0))^2
w_m <- c(5.0, -3.0); v_m <- c(0.0, 0.0)
for (s in seq_len(80L)) { v_m <- b_m * v_m - a_m * g_q(w_m); w_m <- w_m + v_m }

bfgs <- optim(c(5.0, -3.0), f_q, g_q, method = "BFGS")
cat(sprintf("80 steps: f(GD)=%.3e, f(Mom)=%.3e, f(BFGS)=%.3e (evals=%d)\n",
            f_q(w_gd), f_q(w_m), bfgs$value, bfgs$counts["function"]))
stopifnot(f_q(w_gd) > 1e-2, f_q(w_m) < 1e-6, bfgs$value < 1e-15)
```

---

<a id="elbo-em-and-kl-divergence-asymmetry"></a>
### `9.6` 잠재 변수 추론과 발산의 비대칭성: 젠센 부등식(ELBO) 기반 EM 알고리즘과 Forward vs Reverse KL

잠재 변수 `z`가 있는 혼합 모델의 주변 로그우도 `log P(x | θ) = log ∑_z P(x, z | θ)`는 `log` 안에 합산 `∑_z`가 갇혀 닫힌 해 미분이 불가능합니다. 이를 젠센 부등식으로 풀어내는 틀이 **ELBO와 EM 알고리즘**입니다.

1. **젠센 부등식 유도와 ELBO 항등식:** 오목 함수 `log`에 대한 젠센 부등식 `log E_q[Y] ≥ E_q[log Y]`를 임의의 분포 `q(z)`에 적용하면 증거 하한 `ELBO(q, θ) = ∑_z q(z) log [P(x, z | θ) / q(z)]`가 도출되며, 정확한 항등식 **`log P(x | θ) = ELBO(q, θ) + D_KL(q(z) ∥ P(z | x, θ))`**이 성립합니다. `D_KL ≥ 0`이므로 ELBO는 항상 참 로그우도의 하한입니다.
2. **EM 교대 최적화와 프로덕션 가드:**
   - **E-step:** `q^(t+1)(z) = P(z | x, θ^(t))`로 두어 `D_KL = 0`으로 밀착시킵니다. 확률 곱이 FP64에서 `0.0`으로 언더플로되어 `0 / 0 = NaN`이 나는 참사를 막으려면 로그 공간에서 **`log-sum-exp`**로 정규화해야 합니다.
   - **M-step:** `q^(t+1)` 고정 아래 가중 완전 로그우도를 최대화해 `log P(x | θ)`의 단조 비감소를 보장합니다. 단, 비볼록 목적함수 특성상 지역 해에 갇힐 수 있어 다중 초기화가 필요하며, GMM에서 한 성분이 단일 점에 수렴해 분산이 `0`으로 붕괴하며 우도가 `+∞`로 치솟는 **특이점**을 막으려면 분산 하한 **`eps_var`**를 강제해야 합니다.
3. **Forward KL vs Reverse KL 비대칭성:** `D_KL(P ∥ Q)`(Forward)는 `P > 0`인 곳에서 `Q → 0`이면 `+∞` 벌점을 주어 모든 봉우리를 덮는 **평균 추구(Mean-seeking)** 성향을 보입니다. 반면 `D_KL(Q ∥ P)`(Reverse)는 `P ≈ 0`인 곳에 `Q > 0`을 두면 발산하므로 단일 주 봉우리에만 쏠리는 **최빈값 추구(Mode-seeking)** 성향을 나타냅니다.

```r
options(warn = 2)
set.seed(42)

log_sum_exp <- function(a, b) {
  m <- pmax(a, b)
  m + log(exp(a - m) + exp(b - m))
}

fit_gmm_1d_em <- function(x, max_iter = 100L, tol = 1e-8, eps_var = 1e-4) {
  n <- length(x)
  mu <- quantile(x, c(0.25, 0.75), names = FALSE)
  vk <- rep(max(var(x) * 0.5, eps_var), 2L)
  pk <- c(0.5, 0.5)
  ll <- numeric(max_iter)

  for (it in seq_len(max_iter)) {
    lp1 <- log(pk[1L]) + dnorm(x, mu[1L], sqrt(vk[1L]), log = TRUE)
    lp2 <- log(pk[2L]) + dnorm(x, mu[2L], sqrt(vk[2L]), log = TRUE)
    ln <- log_sum_exp(lp1, lp2)
    ll[it] <- sum(ln)

    r1 <- exp(lp1 - ln); r2 <- 1.0 - r1
    N1 <- sum(r1); N2 <- sum(r2)
    pk <- c(N1, N2) / n
    mu <- c(sum(r1 * x) / N1, sum(r2 * x) / N2)
    vk <- c(max(sum(r1 * (x - mu[1L])^2) / N1, eps_var),
            max(sum(r2 * (x - mu[2L])^2) / N2, eps_var))
    if (it > 1L && abs(ll[it] - ll[it - 1L]) < tol) { ll <- ll[seq_len(it)]; break }
  }
  list(pi = pk, mu = mu, var = vk, loglik = ll)
}

# 1) 단조 로그우도 수렴 및 고립 이상치 특이점 방어(eps_var)
em <- fit_gmm_1d_em(c(rnorm(120L, -2.5, 0.7), rnorm(180L, 3.0, 1.0)))
stopifnot(all(diff(em$loglik) >= -1e-10),
          abs(sort(em$mu)[1L] + 2.5) < 0.3, abs(sort(em$mu)[2L] - 3.0) < 0.3)

em_s <- fit_gmm_1d_em(c(rnorm(80L, 0.0, 0.5), 100.0), eps_var = 1e-4)
stopifnot(all(is.finite(em_s$loglik)), min(em_s$var) >= 1e-4)

# 2) Forward vs Reverse KL 비대칭성 (이산 분포 + 연속 가우시안 근사)
kl_div <- function(p, q, eps = 1e-12) { idx <- p > 0.0; sum(p[idx] * log(p[idx] / pmax(q[idx], eps))) }
bp <- c(0.5, 0.0, 0.5); uq <- c(0.998, 0.001, 0.001)
stopifnot(kl_div(bp, uq) > 3.0 * kl_div(uq, bp))

gx <- seq(-8.0, 8.0, length.out = 801L); dx <- gx[2L] - gx[1L]
pd <- 0.5 * dnorm(gx, -3.0, 0.7) + 0.5 * dnorm(gx, 3.0, 0.7); pd <- pd / sum(pd * dx)
fwd <- optim(c(1.0, 0.0), function(par) {
  qd <- pmax(dnorm(gx, par[1L], exp(par[2L])), 1e-15)
  sum(pd * log(pmax(pd, 1e-15) / qd)) * dx
}, method = "BFGS")
rev_k <- optim(c(2.0, 0.0), function(par) {
  qd <- dnorm(gx, par[1L], exp(par[2L])); idx <- qd > 1e-15
  sum(qd[idx] * log(qd[idx] / pmax(pd[idx], 1e-15))) * dx
}, method = "BFGS")
cat(sprintf("Forward KL: mu=%.3f, sd=%.3f | Reverse KL: mu=%.3f, sd=%.3f\n",
            fwd$par[1L], exp(fwd$par[2L]), rev_k$par[1L], exp(rev_k$par[2L])))
stopifnot(abs(fwd$par[1L]) < 0.2, exp(fwd$par[2L]) > 2.5,
          abs(rev_k$par[1L] - 3.0) < 0.2, exp(rev_k$par[2L]) < 1.0)
```

---

<a id="mad-robust-anomaly-and-wasserstein-drift"></a>
### `10.0` 종착점 — 두터운 꼬리(Heavy-Tail) 강건 이상 탐지(MAD)와 1차원 Wasserstein-1 드리프트 파이프라인

결제 금액과 API 지연시간은 오른쪽 꼬리가 두터운 **로그정규·파레토 분포**를 따르므로 정규분포 기반 평균·표준편차와 히스토그램 KL 발산이 모두 무력화됩니다. 이 책의 종착점에서는 `0.0 → 10.0` 기법을 통합해 다중 마이크로서비스 스트림의 분포 드리프트 감시 파이프라인을 완성합니다.

1. **`3-sigma` 마스킹(`0%` 붕괴점) vs 50% 붕괴점 MAD:** 표본 평균·표준편차는 극단치 1건만 들어와도 `sd()`가 폭증해 250ms 수준의 실질 이상치를 정상 범위로 숨기는 **마스킹 효과**를 일으킵니다. 반면 **중앙값과 MAD(`median(|x_i - median(x)|)`)의 붕괴점은 50%**이며, `log1p(x)` 변환 후 일관성 상수 **`k = 1 / qnorm(0.75) ≈ 1.482602`**(`z_robust = 0.67449 * (x_i - med) / MAD`)를 적용하면 안정적으로 이상치를 분리합니다. 또한 동일 값이 50%를 초과해 **`MAD == 0`**이 되는 경우 `IQR / 1.34898`과 `eps_floor` 폴백으로 0-나눗셈을 막습니다.
2. **KL 발산의 한계 vs 1차원 `Wasserstein-1` 거리:** KL 발산은 ① 지지집합이 분리되면 `+∞`로 발산하고, ② 히스토그램 빈 경계에 민감하며, ③ 분포가 겹치지 않으면 이동 크기가 10배든 10,000배든 똑같이 포화됩니다. 반면 1차원 **`W_1(P, Q) = ∫_{-∞}^{∞} |F_P(x) - F_Q(x)| dx`**는 두 ECDF 사이의 면적을 정렬된 합집합 구간에서 직접 적분하므로 하이퍼파라미터 없이 임의 표본 크기에서도 물리 이동 거리에 비례하는 유한 값을 돌려줍니다.
3. **`0.0 → 10.0` 마스터 통합 파이프라인:** 단일 극단치 편향을 막기 위해 `log1p` 공간에서 `W_1`을 계산하고, ① **사전 할당 버퍼**에 ② **최소 표본 수(`min_samples`) 필터링**(희소 스트림 검정력 희석 차단) 후 ③ **`log1p`/`MAD` 이상 비율**, ④ **1차원 `Wasserstein-1`**, ⑤ **치환 검정 p-value**(`(1 + count) / (B + 1)`), ⑥ **Benjamini-Hochberg FDR**(`p_(k) ≤ (k / M) · α`)을 결합해 다중 스트림 오탐을 통제합니다.

```r
options(warn = 2)
set.seed(42)

robust_log_mad_z <- function(x, floor = 1e-6) {
  lx <- log1p(x); med <- median(lx)
  sc <- 1.482602 * median(abs(lx - med))
  if (sc <= floor) sc <- max(IQR(lx) / 1.34898, floor)
  (lx - med) / sc
}

# 1) 3-sigma 마스킹 vs log1p/MAD + 50% 초과 동률 MAD=0 가드
x_contam <- c(rlnorm(200L, 3.0, 0.4), 500000.0)
z_3s <- (250.0 - mean(x_contam)) / sd(x_contam)
z_mad <- (log1p(250.0) - median(log1p(x_contam))) /
  (1.482602 * median(abs(log1p(x_contam) - median(log1p(x_contam)))))
cat(sprintf("250ms anomaly: 3-sigma Z=%.3f, log-MAD Z=%.3f\n", z_3s, z_mad))
stopifnot(abs(z_3s) < 1.0, z_mad > 3.5)
stopifnot(all(is.finite(robust_log_mad_z(c(rep(10.0, 60L), runif(40L, 12.0, 30.0))))))

# 2) 일반 표본 크기 1D Wasserstein-1 (ECDF 합집합 구간 적분)
wasserstein_1d <- function(u, v) {
  nu <- length(u); nv <- length(v); stopifnot(nu > 0L, nv > 0L)
  us <- sort(u); vs <- sort(v); grid <- sort(c(us, vs))
  dx <- diff(grid); pos <- dx > 0.0
  if (!any(pos)) return(0.0)
  pts <- grid[seq_len(length(grid) - 1L)][pos]
  sum(abs(findInterval(pts, us) / nu - findInterval(pts, vs) / nv) * dx[pos])
}

u_eq <- rnorm(37L, 0.0, 1.0); v_eq <- rnorm(37L, 2.5, 1.4)
stopifnot(abs(wasserstein_1d(u_eq, v_eq) - mean(abs(sort(u_eq) - sort(v_eq)))) < 1e-12)
stopifnot(abs(wasserstein_1d(c(1, 2, 3), c(11, 12, 13, 14, 15)) - 11.0) < 1e-12)

# 3) 마스터 통합 파이프라인: 사전 할당 + 최소 표본 필터 + MAD + W1 + 치환 검정 + BH-FDR
monitor_stream_drift <- function(base_list, curr_list, min_n = 30L, n_perm = 199L, alpha = 0.05) {
  m <- length(base_list); stopifnot(m == length(curr_list))
  svc <- names(base_list); if (is.null(svc)) svc <- paste0("svc_", seq_len(m))
  eligible <- logical(m); w1_log <- rep(NA_real_, m)
  mad_rate <- rep(NA_real_, m); p_vals <- rep(NA_real_, m)

  for (i in seq_len(m)) {
    u <- base_list[[i]]; v <- curr_list[[i]]
    if (length(u) < min_n || length(v) < min_n) next
    eligible[i] <- TRUE
    ul <- log1p(u); vl <- log1p(v)
    med_u <- median(ul)
    sc_u <- max(1.482602 * median(abs(ul - med_u)), IQR(ul) / 1.34898, 1e-6)
    mad_rate[i] <- mean(abs((vl - med_u) / sc_u) > 3.5)

    obs_w1 <- wasserstein_1d(ul, vl); w1_log[i] <- obs_w1
    pool <- c(ul, vl); nu <- length(ul); n_tot <- length(pool); ge <- 0L
    for (b in seq_len(n_perm)) {
      idx <- sample.int(n_tot, nu, replace = FALSE)
      if (wasserstein_1d(pool[idx], pool[-idx]) >= obs_w1 - 1e-12) ge <- ge + 1L
    }
    p_vals[i] <- (1.0 + ge) / (n_perm + 1.0)
  }

  q_vals <- rep(NA_real_, m); alert <- rep(FALSE, m)
  v_idx <- which(eligible); mv <- length(v_idx)
  if (mv > 0L) {
    pv <- p_vals[v_idx]; ord <- order(pv); rk <- pv[ord]
    passed <- which(rk <= (seq_len(mv) / mv) * alpha)
    if (length(passed) > 0L) alert[v_idx[ord[seq_len(passed[length(passed)])]]] <- TRUE
    q_vals[v_idx[ord]] <- rev(cummin(rev(pmin(1.0, rk * mv / seq_len(mv)))))
  }
  data.frame(service = svc, eligible = eligible, w1_log = w1_log,
             mad_anom_rate = mad_rate, p_val = p_vals, q_val_bh = q_vals,
             alert = alert, stringsAsFactors = FALSE)
}

n_svc <- 24L
base_s <- vector("list", n_svc); curr_s <- vector("list", n_svc)
names(base_s) <- sprintf("svc-%02d", seq_len(n_svc)); names(curr_s) <- names(base_s)
for (i in seq_len(n_svc)) {
  if (i <= 2L) { base_s[[i]] <- rlnorm(8L, 3.0, 0.5); curr_s[[i]] <- rlnorm(6L, 3.0, 0.5) }
  else if (i <= 20L) { base_s[[i]] <- rlnorm(80L, 3.0, 0.5); curr_s[[i]] <- rlnorm(80L, 3.0, 0.5) }
  else { base_s[[i]] <- rlnorm(80L, 3.0, 0.5); curr_s[[i]] <- rlnorm(80L, 4.2, 0.7) }
}
res <- monitor_stream_drift(base_s, curr_s)
print(res[c(1:3, 20:24), ])
stopifnot(all(!res$eligible[1:2]), all(res$alert[21:24]), sum(res$alert[3:20]) <= 1L)
stopifnot(max(abs(res$q_val_bh[res$eligible] - p.adjust(res$p_val[res$eligible], method = "BH"))) < 1e-12)
```

---

### 구획 6 — 10초 치트시트 & 면접 방어선

| 구분 축 | 핵심 동작 메커니즘 | 프로덕션 장애 시나리오 | 실무 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **정규방정식 vs QR** | `X^T X` 구성 시 조건수 **`κ(X)^2`** 제곱 증폭, `κ(X)=10^8`에서 FP64 16자리 전멸 | 원화·달러 파생 변수·Dummy Variable Trap에서 `solve(crossprod(X))` 특이 크래시 | `qr.solve(X, y, tol=...)` 또는 `lm.fit()` 직접 호출(`X^T X` 우회) |
| **SVD & Ridge 감쇠** | `rcond * σ_max` 절삭 또는 스펙트럼 필터 **`σ_i / (σ_i^2 + λ)`** 적용 | `n ≥ 10^4` 희소 행렬에서 전체 SVD(`O(m n^2)`) 메모리·CPU 타임아웃 | 소·중규모는 SVD/`qr()`, 대규모는 `X^T X + λ I` 후 `chol()` 또는 CG 전환 |
| **PCA & Eckart-Young** | `Σ u = λ u` 직교 기저, 상위 `k`축으로 **`‖X - X_k‖_F^2`** 최소 달성 | `scale. = TRUE` 누락 시 연봉 축 독점(`10^12`배), 전체 적합 시 평가 데이터 누수 | `prcomp(..., scale. = TRUE)` + 학습 통계 고정 `predict()` 및 분류 경계 축 검증 |
| **헤시안 PSD & GD** | `v^T H v ≥ 0`이면 전역 최솟값; 이차 수렴 한계 **`0 < η < 2 / λ_max`** | 협곡(`λ_max ≫ λ_min`)에서 `η ≥ 2 / λ_max` 발산, 낮추면 평탄 축 정체 | 모멘텀 가속 또는 `optim(..., method = "BFGS")`/L-BFGS 역헤시안 전처리 |
| **ELBO EM & KL 방향** | `log P(x\|θ) = ELBO + D_KL(q \| P)`, M-step 단조 로그우도 상승 | E-step 확률 언더플로(`NaN`), 분산 `0` 특이점, Reverse KL 모드 붕괴 | 로그 공간 `log-sum-exp` + `eps_var` 하한; 전 영역 포괄은 Forward, 단일 피크는 Reverse |
| **강건 MAD & `W_1` + BH** | 붕괴점 50% `MAD`(`1.4826`), `W_1 = ∫ \|F_P - F_Q\| dx`, `p_(k) ≤ (k/M)α` | `3-sigma` 마스킹, `>50%` 동률 `MAD=0`, KL `∞`·포화, 다중 스트림 오탐 | `min_n` 필터 + `log1p`/`MAD`(IQR·`eps_floor` 폴백) + 1D `W_1` 치환 검정 + BH-FDR |

> **면접 꼬리질문 1문장 방어선**
> * **Q. 공선성이 심한 회귀 데이터에서 왜 `solve(t(X) %*% X)` 대신 QR·SVD를 쓰며, `lm()`이 중복 컬럼을 `NA`로 두고도 예측하는 이유는 무엇인가요?**
>   **A.** `X^T X`는 조건수를 `κ(X)^2`로 제곱해 FP64 유효숫자를 날리는 반면, `lm()`의 열 피벗 Householder QR은 종속 열을 뒤로 빼고 독립 기저만으로 최소제곱 잔차 공간을 정확히 복원하기 때문입니다.
> * **Q. PCA는 분산 보존의 수학적 최적이라는데 왜 분류 모델 앞단에 무작정 붙이면 성능이 떨어질 수 있나요?**
>   **A.** PCA는 타깃 라벨 `y`를 보지 않고 총분산만 최대화하므로, 클래스 판별 신호가 저분산 축(`PC2` 이하)에 놓여 있으면 차원 축소 시 결정 경계 정보가 그대로 버려지기 때문입니다.
> * **Q. EM 알고리즘은 로그우도가 단조 증가하는데도 왜 전역 최적을 보장하지 못하며, GMM 분산 0 폭발은 어떻게 막나요?**
>   **A.** 혼합 모델 우도 자체가 비볼록이라 초기값에 따라 지역 해에 머물 수 있으며, 단일 점에 성분이 갇혀 분산이 `0`으로 수렴하는 특이점은 M-step 분산에 하한 `eps_var`를 강제하고 다중 초기화를 병행해 차단합니다.
> * **Q. 드리프트 감시에서 KL 대신 1차원 `Wasserstein-1`을 쓰는 이유와 BH-FDR 전 최소 표본 수 필터가 필요한 이유는 무엇인가요?**
>   **A.** `W_1`은 두 ECDF 사이의 면적 적분이라 지지집합이 분리돼도 `+∞` 발산·빈 편향·포화 없이 물리적 이동 크기를 재며, 희소 스트림까지 분모 `M`에 넣으면 큰 이산 p-value들이 유효 스트림의 검정력을 희석하기 때문입니다.

> **Python(NumPy·SciPy·statsmodels) & 프로덕션 데이터 파이프라인 방어 노트**
> 1. **`np.linalg.lstsq` / `statsmodels.OLS` vs `solve(X.T @ X)`:** Python에서도 `np.linalg.solve(X.T @ X, X.T @ y)`는 조건수 제곱 붕괴와 `LinAlgError`를 유발합니다. 반드시 SVD 기반 **`np.linalg.lstsq(X, y, rcond=None)`** 또는 QR/pinv를 전환하는 `statsmodels.api.OLS`를 쓰고, 고차원 희소 Ridge는 `scipy.sparse.linalg.cg`·`lsqr(damp=...)`로 `O(k · nnz)` 연산을 유지합니다.
> 2. **`scipy.stats.median_abs_deviation`의 `scale=1.0` 함정:** R `stats::mad`는 `constant = 1.4826`이 기본이지만, Python `scipy.stats.median_abs_deviation`은 기본값이 **`scale=1.0`**이므로 그대로 Z-점수에 쓰면 임계치가 약 1.48배 좁아져 오탐이 폭증합니다. 반드시 **`scale='normal'`**과 `np.maximum(mad, eps_floor)`를 함께 지정합니다.
> 3. **Python 1D `W_1` 및 BH-FDR 교차 검증:** **`scipy.stats.wasserstein_distance(u, v)`**가 본문의 ECDF 합집합 적분과 동일하며, **`scipy.stats.false_discovery_control(pvals, method='bh')`**(또는 `statsmodels.stats.multitest.multipletests(..., method='fdr_bh')`)로 R의 `p.adjust(..., method = "BH")`와 동일한 보정 q-value를 산출합니다.

---

## 부록 A. 상황별 검정 · 회귀 · 차원축소 · 드리프트 선택 의사결정 트리

새로운 통계 검정이나 모델링·모니터링 과제를 마주했을 때, 관성적인 API 호출이 아니라 **실험 설계·분포 가정·수치 조건 질문**을 순서대로 통과시켜 기법을 좁힙니다.

1. **인과적 차이 판별 및 온라인 A/B 실험을 수행하는가?**
   * 배정 비율 무결성 검증(모든 분석 전 선행 게이트) → **SRM 점검 (`chisq.test` 적합도 검정)** (`p < 0.001` 시 실험 즉시 폐기)
   * 고정 표본 달성 후 단회 판정 → **고정 표본 검정** / 상시 대시보드 Peeking·조기 종료 → **순차 검정 (`mSPRT` 상시 유효 `p`-value 또는 O'Brien-Fleming α 소비 함수)** (반복 엿보기에 의한 위양성 25%+ 폭증 차단)
   * 연속형·등분산 미보장 → **Welch `t`-검정 (`t.test(..., var.equal = FALSE)`)** / 극단 왜곡 분포의 평균 비교 → **Permutation Test 또는 비모수 Bootstrap (Percentile)** / 확률적 우위(`P(X > Y)`) 검정 → **Wilcoxon 순위합 검정 (`wilcox.test`)**
   * 비율·전환율 비교(기대빈도 ≥ 5) → **`prop.test`** / 소표본·희소 분할표(기대빈도 < 5 셀 포함) → **Fisher 정확 검정 (`fisher.test`)**
   * 다중 지표 중 단 1개의 위양성도 불허 → **FWER 제어 (`Holm-Bonferroni`)** / 탐색·모니터링 지표의 오탐 비율 통제 → **FDR 제어 (`Benjamini-Hochberg`, `p.adjust(..., "BH")`)**

2. **조건부 기댓값 모델링·교란 통제·변수 효과 추론이 목표인가?**
   * 연속 응답·이분산성 의심 → **OLS + `HC3` 이분산 강건 표준오차** (고레버리지 관측치의 표준오차 과소추정 방어)
   * 공선성·고차원 피처 분산 억제 → **L2 Ridge 회귀** (상관 계수 균등 축소) / 희소 변수 자동 선택 → **L1 Lasso 회귀** (상관 변수 그룹 보존 시 Elastic Net)
   * 이진 응답 확률·오즈비 추론 → **로지스틱 GLM (`glm(..., family = binomial)`) + 완전 분리 점검** (계수 발산 시 Firth 페널티·약한 L2 규제 적용)
   * 관측 기간·단위가 다른 카운트 응답 → **포아송 GLM + `offset(log(t))`** (노출 보정 발생률 모형) / 분산 > 평균 과산포 → **Quasi-Poisson · 음이항 회귀**

3. **선형 최소제곱·차원축소·잠재 변수 최적화를 푸는가?**
   * 선형 최소제곱 해 도출 → **`X^T X` 역행렬 전면 금지**: 풀랭크 → **열피벗 Householder QR (`lm.fit`)** / 악조건·랭크 결핍 → **절삭 SVD (`Truncated SVD`)** (조건수 제곱 `κ(X)^2` 정밀도 붕괴 회피)
   * 스케일 상이 다변량 차원축소 → **표준화 `prcomp(..., scale. = TRUE)`** + **학습 통계(`center`, `scale`, `rotation`) 고정 투영** (단일 변수 독점·데이터 누수 차단)
   * 비등방성 협곡 손실 지형 최적화 → **모멘텀(Heavy-ball/Nesterov) · L-BFGS** + 보폭 상한 **`η < 2 / λ_max`** 준수 (헤세 최대 고유값 초과 발산 차단)
   * 관측 불가 잠재 변수 혼합 모형 → **EM 알고리즘** (E-단계 증거 하한 `ELBO` 밀착 후 M-단계 단조 우도 상승, GMM 분산 하한 `eps_var` 강제)
   * 분포 근사 목적별 발산 선택 → 전체 질량 포괄·평균 추구 → **Forward KL (`KL(P || Q)`)** / 지배적 최빈값 집중 → **Reverse KL (`KL(Q || P)`)**

4. **실시간 두터운 꼬리 이상치·분포 드리프트를 감시하는가?**
   * 두터운 꼬리·양수 왜곡 단변량 지표 감시 → **`log1p` 변환 + `1.4826 × MAD` 강건 Z-점수** (**50%+ 동률로 `MAD = 0` 발생 시 IQR 스케일로 즉시 폴백**)
   * 지지집합 분리·이동 크기 정량화 → **1차원 `Wasserstein-1` 거리 (`EMD`)** + **치환 `p`-value 유의성 검증** + **BH-FDR 보정** (비겹침 구간 `KL = ∞` 발산 회피)

---

## 부록 B. 프로덕션 8대 통계 · 수치 · R 런타임 장애 패턴 & 방어 불변식 대조표

프로덕션 데이터 파이프라인, 실험 플랫폼, 통계 코드 리뷰에서 가장 치명적인 장애를 유발하는 8대 안티패턴과 결정적 방어선입니다.

| 장애 증상 | 근본 발생 메커니즘 (안티패턴) | 결정적 방어 불변식 |
| :--- | :--- | :--- |
| **단일 열 추출 차원 붕괴 & `1:0` 역주행** | `df[, cols]` 1열 선택 시 기본 `drop = TRUE`로 벡터 붕괴, `n = 0`에서 `1:0`이 `c(1, 0)` 2회 루프 실행 | 부분 추출에 **`drop = FALSE`** 고정, 모든 루프를 **`seq_len(n)` / `seq_along(x)`** 로 대체 |
| **`NA` 유령 행 & 배수 Recycling 오염** | `df[df$x > 0, ]`가 `NA` 행을 통째로 부활시키고, 길이 배수 불일치 연산이 경고 없이 순환 복사 | 조건 인덱싱에 **`which(cond)`** 강제, 이항 연산 전 **`stopifnot(length(a) == length(b))`** 검증 |
| **스트리밍 분산 음수 폭발 (`NaN`)** | 큰 평균·작은 분산에 `E[X^2] - E[X]^2` 적용 시 부동소수점 유효숫자 소실(Cancellation)로 음수 분산 산출 | **`Welford` 1-패스 점진 갱신 (`M2 >= 0`)** 또는 배치 시 **표본 평균 선감산(Shifted Variance)** 적용 |
| **희귀 이상 탐지 경보 피로 (오탐 91%+)** | 기저율 `0.1%` 트래픽에 민감도 99%·특이도 99% 탐지기 투입 후 사후 양성 예측도(`Precision ≈ 9.02%`) 무시 | 베이즈 정리 기반 **기저율 반영 사후 확률 임계치** 설정, **`PR-AUC`** 평가 및 2단계 직렬 검증 |
| **온라인 A/B 위양성 25%+ 폭증** | 대시보드 `p`-value 상시 엿보기(Peeking) 조기 종료 및 트래픽 배분 비율 이탈(SRM) 미검증 | 분석 전 **`chisq.test` SRM 게이트** 필수 통과, 상시 감시 시 **`mSPRT` / α 소비 함수**만 허용 |
| **공선성 가중치 폭주 & 비가역 오류** | `solve(t(X) %*% X)` 정규방정식으로 조건수 `κ(X)`를 `κ(X)^2`로 제곱 증폭시켜 정밀도 붕괴 | 정규방정식 역행렬 금지, **`qr.solve()` / `lm.fit()`(QR)** 또는 **L2 Ridge · 절삭 SVD** 사용 |
| **PCA 단일 변수 독점 & 데이터 누수** | `prcomp(..., scale. = FALSE)`로 대스케일 변수 1개가 주성분 독점, Train+Test 결합 후 표준화 | **`scale. = TRUE`** 고정, 학습 통계만 저장해 **`predict(pca, newdata = test)`** 분리 투영 |
| **Heavy-Tail 마스킹 / `MAD=0` / `KL=∞`** | 극단치에 `3-sigma` 적용(마스킹), 50%+ 동률 `MAD = 0` 나눗셈 0, 분리 지지집합에 KL 사용 | **`log1p` + `1.4826 × MAD`** 및 **`MAD == 0` IQR 폴백**, 드리프트는 **`Wasserstein-1`** 채택 |

---

## 부록 C. Base R ↔ Python(NumPy · SciPy · statsmodels · scikit-learn) 핵심 기본값 역전 & 1:1 대조 레퍼런스

R 프로토타입을 Python 프로덕션 서비스로 이식할 때 에러 없이 조용히 수치만 틀어지는 핵심 기본값 역전을 1:1로 대조합니다.

| 연산 영역 | Base R 기본 동작 | Python 스택 기본값 & 역전 함정 | 안전 이식 코드 규약 |
| :--- | :--- | :--- | :--- |
| **표본 분산 자유도** | `var(x)`, `sd(x)` **`n - 1`** 기본 | `np.var(x)`, `np.std(x)` **`ddof=0`** (모분산 MLE) | NumPy 호출 시 **`ddof=1`** 전수 명시 |
| **인덱싱 · 슬라이싱** | `1-based`, 양끝 포함, `x[-1]`은 **제외** | `0-based`, 반열린 구간, `x[-1]`은 **마지막 원소** | R 끝 원소는 `tail(x, 1)` · `x[length(x)]` 사용 |
| **회귀 절편 포함** | `lm(y ~ x)` **절편(`1`) 자동 포함** | `sm.OLS(y, X)` **절편 미포함** (`sklearn`만 포함) | **`sm.add_constant(X, has_constant="add")`** 명시 |
| **로지스틱 정규화** | `glm(..., binomial)` **무정규화 MLE** | `sklearn LogisticRegression` **L2 `C=1.0` MAP** | 순수 MLE 대조 시 **`sm.Logit`** 또는 `C=np.inf` |
| **강건 MAD 상수** | `mad(x)` **`constant = 1.4826`** 자동 곱셈 | `median_abs_deviation(x)` **`scale=1.0`** 기본 | SciPy 호출 시 **`scale="normal"`** 필수 지정 |
| **2표본 `t`-검정** | `t.test(x, y)` **Welch (`var.equal = FALSE`)** | `ttest_ind(x, y)` **Student (`equal_var=True`)** | SciPy 호출 시 **`equal_var=False`** 강제 고정 |
| **다중 검정 FDR** | `p.adjust(p, "BH")` 조정 벡터 직접 반환 | `false_discovery_control(p, method="bh")` (SciPy 1.11+) | `statsmodels`는 튜플 반환이므로 **`[1]`** 추출 주의 |
| **최소제곱 솔버** | `lm.fit()` **열피벗 QR** (랭크 결핍 `NA`) | `np.linalg.lstsq(..., rcond=None)` **SVD 최소 노름** | 랭크 결핍 시 `NA` 제거 vs 최소 L2 해 차이 검증 |
| **PCA 스케일링** | `prcomp(X)` **`scale. = FALSE`** 기본 | `sklearn PCA()` 중심화만 수행 (스케일링 없음) | R `scale. = TRUE`, Python `StandardScaler + PCA` |

아래 Base R 스니펫은 외부 패키지 없이 Base R만으로 부록 B·C의 핵심 방어 불변식과 기본값 규약을 실행·검증합니다.

```r
# Base R 런타임 방어 & 수치 불변식 자가 검증 (Rscript --vanilla)
df <- data.frame(a = c(10, 20, NA, 40), b = c(1, 2, 3, 4))
stopifnot(is.data.frame(df[, "a", drop = FALSE]), ncol(df[, "a", drop = FALSE]) == 1L)

cnt <- 0L
for (i in seq_len(0L)) cnt <- cnt + 1L
stopifnot(cnt == 0L, nrow(df[which(df$a > 15), , drop = FALSE]) == 2L)

# Welford 1-패스 분산: 큰 평균 이동(1e9)에서도 유효숫자 소실 없이 n - 1 분산 유지
welford_var <- function(x) {
  stopifnot(length(x) >= 2L, !anyNA(x))
  mu <- 0; m2 <- 0
  for (k in seq_along(x)) {
    d <- x[k] - mu; mu <- mu + d / k; m2 <- m2 + d * (x[k] - mu)
  }
  m2 / (length(x) - 1L)
}
shifted <- 1e9 + c(1, 2, 3, 4, 5)
stopifnot(abs(welford_var(shifted) - var(shifted)) < 1e-12, abs(welford_var(shifted) - 2.5) < 1e-12)

# 강건 Z-점수(log1p + 1.4826*MAD) 및 50%+ 동률(MAD == 0) 시 IQR 폴백
robust_z <- function(x) {
  z <- log1p(x); med <- median(z); s <- mad(z, center = med, constant = 1.4826)
  if (s == 0) {
    iqr_s <- IQR(z) / 1.3489795
    if (iqr_s == 0) return(rep(0, length(x)))
    s <- iqr_s
  }
  (z - med) / s
}
tied <- c(rep(10, 6L), 100, 200, 300, 400)
stopifnot(mad(log1p(tied)) == 0, all(is.finite(robust_z(tied))))

# SRM 게이트, Welch 기본값, BH-FDR, 열피벗 QR(lm.fit), 누수 없는 PCA 분리 투영
srm <- chisq.test(c(4980, 5020), p = c(0.5, 0.5))
welch <- t.test(c(1, 2, 3, 4), c(10, 20, 30, 40))
adj_p <- p.adjust(c(0.002, 0.015, 0.04, 0.50), method = "BH")
fit_qr <- lm.fit(cbind(1, c(1, 2, 3, 4), c(2, 4, 6, 8)), c(2, 4, 6, 8))
pca <- prcomp(data.frame(r = c(1e6, 2e6, 3e6), c = c(1, 3, 2)), scale. = TRUE)
proj <- predict(pca, newdata = data.frame(r = 2.5e6, c = 2))
stopifnot(srm$p.value >= 0.001, welch$p.value < 0.05, all(diff(adj_p) >= 0))
stopifnot(fit_qr$rank == 2L, is.na(fit_qr$coefficients[3L]), ncol(proj) == 2L)
```

동일한 규약을 Python 스택(`NumPy` · `SciPy` · `statsmodels` · `scikit-learn`)에 적용하는 1:1 대조 레퍼런스입니다.

```python
import numpy as np
import statsmodels.api as sm
from scipy import stats
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
y = np.array([10.0, 20.0, 30.0, 40.0])

var_r = np.var(x, ddof=1)                                    # Base R var(x) (n - 1)
mad_r = stats.median_abs_deviation(x, scale="normal")        # Base R mad(x) (1.4826)
welch = stats.ttest_ind(x[:4], y, equal_var=False)           # Base R t.test(x, y)
bh_p = stats.false_discovery_control([0.002, 0.015, 0.04, 0.50], method="bh")
ols_fit = sm.OLS(x[:4], sm.add_constant(y, has_constant="add")).fit()
logit_mle = LogisticRegression(C=np.inf)                     # Base R glm(..., binomial) 대조
train_arr = np.column_stack([np.array([1e6, 2e6, 3e6]), np.array([1.0, 3.0, 2.0])])
test_arr = np.array([[2.5e6, 2.0]])
pca_pipe = make_pipeline(StandardScaler(), PCA()).fit(train_arr)
test_proj = pca_pipe.transform(test_arr)
```
