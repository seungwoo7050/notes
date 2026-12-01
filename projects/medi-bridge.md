# medi-bridge — 네이버 지도 위 무서버 4-플랫폼 비급여 최저가 비교 브릿지 아키텍처

`medi-bridge`는 별도 크롤링 서버나 정적 병원 DB 없이, Chrome MV3 확장(`apps/extension`)과 공용 도메인/파서 패키지(`packages/shared`, `packages/parsers`, `packages/ui`), 그리고 Cloudflare Workers 정적 쇼케이스 웹(`apps/web`)을 결합해 네이버 지도 화면 안에서 4개 공개 의료 플랫폼(모두닥·강남언니·여신티켓·바비톡)과 병원 신고 정가를 실시간 수집하고 부가세 10% 포함 실결제가 오름차순으로 비교하는 시스템입니다.

> * **기준 저장소**: `seungwoo7050/medi-bridge` (`HEAD`, `@1dc1d45`) · **보조 원천**: `DocsArchive-main/medi-bridge/{docs,devlog}`, `job-apply/profile.md`
> * **기술 스택**: `TypeScript 5.8`, `Chrome Extension (MV3 · WXT 0.21)`, `React 19`, `Shadow DOM`, `Zod`, `Next.js 16`, `Tailwind CSS v4`, `Cloudflare Workers`, `Biome 2.6`, `Vitest 4.1`, `Playwright 1.56`
> * **연관 이론·실습 단권**: [js-ts.md](../languages/js-ts.md), [react-nextjs.md](../web/react-nextjs.md), [05-async-fetching-swr-and-race.md](../practice/ts/05-async-fetching-swr-and-race.md), [06-ssr-cache-and-seo.md](../practice/ts/06-ssr-cache-and-seo.md), [03-network-and-caching.md](../cs/systems/03-network-and-caching.md)

## 이 문서의 사용법

- **구성 원리**: `0장`에서 의도적 범위 절삭, 전체 경계 토폴로지, 저장소 전 모듈 1:1 매핑, 핵심 상태 불변식을 조감합니다. 이어지는 `1장 ~ 5장`은 각각 **문제와 런타임 원리(`N.1`) → 설계 판단과 저장소 경계 코드(`N.2`) → 무의존성 표준 API 재구현과 검증(`N.3`) → 설계 검증 Q&A와 운영 한계(`N.4`)** 4절로 전개합니다.
- **검증 규율**: `N.2`의 모든 경로·심볼·코드는 `@1dc1d45` 실물 소스에서 직접 추출했으며, `N.3`의 모든 TypeScript 블록은 외부 패키지 없이 `node:assert/strict`만으로 Node.js v24에서 단독 실행됩니다.
- **권말 부록**: [부록 A](#appendix-subsystem-cheatsheet)는 전 서브시스템의 불변식, 장애 조건, 설계 선택을 한눈에 대조하는 요약표입니다.

## 목차

- [0장. 전체 아키텍처, 의도적 범위 절삭 및 모듈 전수 매핑](#ch0-architecture-and-module-map)
- [1장. 온디맨드 다중 플랫폼 병렬 수집 오케스트레이션과 캐시 오염 방지](#ch1-ondemand-fanout-and-cache-isolation)
- [2장. 4종 이종 플랫폼 파서 정규화 · 지역 교차 검증 · VAT 실결제가 정렬](#ch2-heterogeneous-parsers-and-vat-ranking)
- [3장. Chrome MV3 멀티 컨텍스트 쓰기 직렬화 · 네이버 지도 DOM 어댑터 · Shadow DOM 격리](#ch3-mv3-serialization-and-shadow-dom-adapter)
- [4장. 정적 쇼케이스 웹 · Cloudflare Workers 엣지 가드 · 체험 ZIP 번들 파이프라인](#ch4-static-web-cf-workers-and-zip-bundle)
- [5장. 플랫폼 파서 픽스처 회귀 검증과 워커 모킹 기반 E2E 통합 하네스](#ch5-fixture-regression-and-e2e-harness)
- [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](#appendix-subsystem-cheatsheet)

---

<a id="ch0-architecture-and-module-map"></a>
## 0장. 전체 아키텍처, 의도적 범위 절삭 및 모듈 전수 매핑

### 0.1 해결하려는 문제와 의도적 범위 절삭

비급여 의료 시술은 병원과 플랫폼마다 가격 표기가 제각각입니다. 동일한 병원이라도 모두닥에는 병원 신고 정가와 이벤트가가 함께 노출되고, 강남언니·여신티켓·바비톡에는 `VAT 별도` 초특가 이벤트나 `0원` 상담 상품이 혼재하며, 바비톡은 5점 만점 별점(`star_avg`)을 쓰고 나머지 플랫폼은 10점 만점을 사용합니다. 사용자는 네이버 지도에서 병원을 찾은 뒤 여러 앱을 번갈아 검색하며 부가세와 지역 일치 여부를 직접 대조해야 했습니다.

이 문제를 풀 때 상시 크롤링 백엔드와 RDBMS를 두는 대신, 확장 프로그램이 사용자의 브라우저 세션 안에서 온디맨드로 공개 페이지를 수집하고 정적 안내 웹만 Cloudflare Workers에 올리는 `` `$0` `` 무서버 브릿지를 선택했습니다. 대신 유지 비용과 봇 차단 리스크를 통제하기 위해 다음 네 가지 범위를 의도적으로 절삭했습니다.

1. **목록 초기 자동 조회 금지**: `#searchIframe` 목록이 열릴 때 15~30개 병원을 선제 크롤링하지 않고 외부 네트워크 요청 `0건`을 유지합니다. 사용자가 `가격 비교` 버튼을 누르거나 상세 패널을 열 때만 수집을 시작합니다.
2. **비인증 공개 파싱 4종 + 외부 검색 폴백 분리**: 공개 SSR `__NEXT_DATA__` 또는 비인증 JSON API로 단건 가격표를 안정적으로 제공하는 4개 플랫폼(모두닥·강남언니·여신티켓·바비톡)만 직접 파싱하며, 클라이언트 렌더링 위주인 굿닥은 `buildExternalPlatformLinks` 검색 딥링크로 연결합니다.
3. **진료과별 수집 대상 축소**: `resolveTargetPlatformsForDepartment`가 피부과·성형외과는 4개 플랫폼, 안과·치과는 3개 플랫폼(바비톡 제외), 정형외과 등 기타 진료과는 모두닥(병원 신고 정가 포함) 1개 플랫폼만 호출합니다.
4. **백엔드 계정·서버 저장소 배제**: 로그인 세션, 쿠키 수집, 서버 측 검색 이력 적재를 두지 않고, `chrome.storage.local`에만 ON/OFF 토글, 최근 열람 20건, 24h/30m 캐시를 보관합니다.

### 0.2 전체 시스템 아키텍처와 데이터·제어 흐름

```mermaid
flowchart TB
  subgraph NaverTab["네이버 지도 브라우저 탭 (호스트 DOM 격리)"]
    direction TB
    SearchFrame["#searchIframe 목록 프레임\nnaverSearchListDom + MediBridgeListChip\n(초기 외부 요청 0건)"]
    DrawerUI["#searchIframe 인앱 드로어\nMediBridgeCompareDrawer (Shadow DOM, px)"]
    EntryFrame["#entryIframe 상세·사진 탭\nnaverEntryDom + MediBridgeEntryCard"]
  end

  PopupUI["Chrome 툴바 팝업 (popup.html)\nPopupApp (최근 20건 / ON-OFF / 빠른 검색)"]

  subgraph ExtensionWorker["Extension Background SW & 공용 패키지"]
    direction TB
    SW["background.ts & historyGateway.ts\ninFlightComparison + Promise.allSettled(5000ms)"]
    Storage["bridgeStorage.ts\nenqueueWrite FIFO 큐 · chrome.storage.local"]
    Shared["@medi-bridge/shared\nVAT 10% 정렬 · 0원 후순위 · 지역/상호 점수"]
    Parsers["@medi-bridge/parsers\n모두닥 · 강남언니 · 여신티켓 · 바비톡 파서"]
    SW --> Storage
    SW --> Shared
    SW --> Parsers
  end

  subgraph ExternalHosts["외부 공개 HTTPS 도메인 (manifest 7개 최소 권한)"]
    Modoodoc["www.modoodoc.com\n검색 HTML __NEXT_DATA__ (+ 신고 정가)"]
    Unni["unni.app / www.gangnamunni.com\n검색 SSR → 상위 2후보 상세 SSR"]
    Yeoshin["api.yeoshin.co.kr\n검색 JSON → sales-events JSON"]
    Babitalk["web-api.babitalk.com\n검색 JSON → v2 events JSON"]
  end

  subgraph StaticWeb["정적 안내 웹 · Cloudflare Workers (apps/web)"]
    Worker["cloudflare/worker.ts\nRSC: 1 → 404 · /intro → 301 → /"]
    Routes["정적 번들 .cf-dist\n/ 쇼케이스 · /vat 계산기 · /privacy · ZIP"]
    Worker --> Routes
  end

  SearchFrame -- "REGISTER_SEARCH_REGION_HINTS (최대 300건)" --> SW
  SearchFrame -- "가격 비교 클릭" --> DrawerUI
  DrawerUI -- "FETCH_HOSPITAL_COMPARISON" --> SW
  EntryFrame -- "FETCH_HOSPITAL_COMPARISON" --> SW
  DrawerUI -- "오퍼 클릭 (OPEN_PLATFORM_TARGET)" --> SW
  EntryFrame -- "오퍼 클릭 (OPEN_PLATFORM_TARGET)" --> SW
  PopupUI -- "storage.onChanged 구독 · MUTATE_HISTORY" --> SW
  SW -- "온디맨드 병렬 수집" --> ExternalHosts
```

Content Script는 `pcmap.place.naver.com` 출처에서 실행되므로 타 도메인(`modoodoc.com`, `unni.app`, `api.yeoshin.co.kr`, `web-api.babitalk.com`)을 직접 호출할 수 없습니다. 따라서 Content Script는 DOM 추출과 Shadow UI 렌더링만 담당하고, 7개 `host_permissions`를 보유한 `background.ts` Service Worker가 Single-Flight 중복 병합, 병렬 수집, 파싱, `enqueueWrite` 스토리지 갱신을 전담합니다.

### 0.3 코드베이스 전 모듈·기능 → 수록 장 전수 매핑표

| 워크스페이스 / 디렉터리 | 실제 파일 · 모듈 | 핵심 역할 및 주요 심볼 | 수록 장 |
| :--- | :--- | :--- | :--- |
| 루트 워크스페이스 | `package.json`, `pnpm-workspace.yaml`, `turbo.json`, `biome.json`, `tsconfig.base.json` | pnpm 모노레포 태스크 그래프(`build`, `typecheck`, `test`, `test:e2e`, `verify`) 및 Biome `noExplicitAny: "error"` 정적 게이트 | 0장, 5장 |
| `.github/workflows` | `.github/workflows/ci.yml` | PR/`main` 푸시 `pnpm verify` → `build` + `zip:ext` + `build:cf` → `manifest.json` 최소 권한 검사 → Playwright E2E → `wrangler` 자동 배포 | 4장, 5장 |
| `packages/shared` | `packages/shared/src/schemas.ts`, `index.ts` | `TreatmentCategorySchema`, `PlatformSourceSchema`, `RawPlatformOfferSchema`, `NormalizedPriceOfferSchema`, `HospitalComparisonResultSchema` Zod 계약 | 0장, 2장 |
| `packages/shared` | `packages/shared/src/hospitalMatcher.ts` | `evaluateMedicalCategory`, `scoreNameMatch`, `evaluateRegionCompatibility`, `scoreClinicResolution`, `resolveTargetPlatformsForDepartment`, `buildExternalPlatformLinks` | 1장, 2장 |
| `packages/shared` | `packages/shared/src/vatNormalizer.ts` | `computeEffectivePrice`, `rankOffersByEffectivePrice`, `computeSavingsVsBaseline`, `formatPriceKRW`, `formatKoreanWon` | 2장 |
| `packages/shared` | `packages/shared/src/treatments.ts` | `STANDARD_TREATMENTS`, `detectVatIncluded`, `classifyTreatmentName` | 2장 |
| `packages/shared` | `packages/shared/tests/shared.test.ts` | VAT 순위 역전, `0원` 후순위, `ykiho`/거리/시도 점수, 진료과별 수집 분기 단위 테스트 | 5장 |
| `packages/parsers` | `packages/parsers/src/parserHelpers.ts`, `index.ts` | `extractNextDataJson`, `isRecordObject`, `toFiniteNumber`, `toPositiveInt`, `toNonEmptyString` | 2장 |
| `packages/parsers` | `packages/parsers/src/modoodocParser.ts` | `parseModoodocSearchResult` (`__NEXT_DATA__` `dehydratedState.queries`, `modoodocOffers`, `hiraOffers`) | 2장 |
| `packages/parsers` | `packages/parsers/src/gangnamunniParser.ts` | `parseGangnamunniSearchCandidates` (상위 2후보) + `parseGangnamunniHospitalDetail` (주소 교차 검증) | 2장 |
| `packages/parsers` | `packages/parsers/src/yeoshinParser.ts` | `parseYeoshinHospitalSearch` (`hospitals` + `hospitalStats`) + `parseYeoshinSalesEvents` (`salesEvents` + `salesProducts` KRW 조인) | 2장 |
| `packages/parsers` | `packages/parsers/src/babitalkParser.ts` | `parseBabitalkHospitalSearch` + `parseBabitalkHospitalEvents` (`hid` 일치, 5점 별점, `is_hot`) | 2장 |
| `packages/parsers` | `packages/parsers/__fixtures__/*`, `tests/parsers.test.ts` | 7종 오프라인 HTML/JSON 스냅샷 픽스처 및 `found \| not_found \| parse_error` 회귀 테스트 | 5장 |
| `packages/ui` | `packages/ui/src/tokens.ts`, `badges.tsx`, `index.ts`, `assets/*`, `tests/tokens.test.ts` | `MEDICAL_BENTO_COLORS`, `BrandInfinityIcon` SVG, 브랜드 에셋 및 디자인 토큰 단위 테스트 | 3장, 4장, 5장 |
| `apps/extension` | `apps/extension/wxt.config.ts`, `src/types/place.ts` | MV3 `storage` + 7개 `host_permissions` 매니페스트 및 프레임/워커 메시지 유니온 타입 계약 | 0장, 1장, 3장, 4장 |
| `apps/extension` | `apps/extension/src/entrypoints/background.ts` | `inFlightComparison`, `searchRegionHints` (`MAX_SEARCH_REGION_HINTS = 300`), `Promise.allSettled`, `!hadAnyError` 캐시 가드, `https://` 검증 | 1장, 2장, 3장 |
| `apps/extension` | `apps/extension/src/domain/bridgeStorage.ts`, `historyGateway.ts` | `enqueueWrite` 단일 FIFO 큐, 24h/30m 차등 TTL 캐시, `toPreviewFromComparison`, `applyHistoryMutation` | 1장, 2장, 3장 |
| `apps/extension` | `apps/extension/src/domain/{medicalCategory,modoodocUrl,serviceUrls}.ts` | `@medi-bridge/shared` 도메인 재노출 래퍼 및 `WXT_PUBLIC_WEB_URL` 기반 `WEB_APP_URL` | 1장, 2장, 4장 |
| `apps/extension` | `apps/extension/src/adapters/{naverSearchListDom,naverEntryDom,modoodocSearchParser}.ts` | `#searchIframe` 광고 행 복구(`.KJzzB .D1dXu`), `#entryIframe` `/photo` 스페이서 앵커, `og:description` 폴백 | 1장, 2장, 3장 |
| `apps/extension` | `apps/extension/src/entrypoints/naver-place.content/{index.tsx,style.css}` | `createShadowRootUi` 마운트, `MutationObserver` 디바운스(`120ms`), `:host { all: initial }` + `px` 고정 치수 | 1장, 3장 |
| `apps/extension` | `apps/extension/src/components/{MediBridgeCompareDrawer,MediBridgeEntryCard,MediBridgeListChip,OfferComparisonSection}.tsx` | 지도 내 비교 드로어, 상세/사진 카드, 목록 칩, 시술 탭/VAT 토글/행 클릭 핸들러 | 1장, 2장, 3장 |
| `apps/extension` | `apps/extension/src/entrypoints/popup/{index.html,main.tsx,PopupApp.tsx,style.css}` | 툴바 팝업(최근 비교 병원 20건, `bridgeEnabled` 토글, 네이버 지도 빠른 검색) | 3장 |
| `apps/extension` | `apps/extension/tests/*.test.ts` (6종), `e2e/extension.spec.ts`, `playwright.config.ts` | 어댑터/스토리지 단위 테스트 및 워커 `fetch` 모킹 기반 6단계 Extension E2E | 5장 |
| `apps/web` | `apps/web/cloudflare/worker.ts`, `wrangler.jsonc`, `next.config.ts`, `scripts/build-cf-bundle.mjs` | `RSC: 1` → 404 가드, `/intro` → 301 리다이렉트, `.cf-dist` 정적 번들 + 체험 ZIP 조립 | 4장 |
| `apps/web` | `apps/web/src/lib/siteConfig.ts`, `src/app/{layout,globals.css,page,vat/page,privacy/page}.tsx` | 사이트 메타 설정, 루트 레이아웃, `/`, `/vat`, `/privacy` 라우트 | 4장 |
| `apps/web` | `apps/web/src/components/{ExtensionLanding,SavingsSimulator,SiteHeader,MobileCopyLinkBar}.tsx` | 실화면 4종 쇼케이스, 부가세 10% 시뮬레이터(`computeEffectivePrice` 공유), 모바일 링크 복사 바 | 2장, 4장 |
| `apps/web` | `apps/web/public/{brand,downloads,screenshots}`, `tests/web.test.ts`, `e2e/web.spec.ts`, `playwright.config.ts` | ZIP 번들 배포 자산, Worker/계산기 단위 테스트, 금지어/ZIP `PK` 매직바이트/반응형 Web E2E | 4장, 5장 |

### 0.4 핵심 엔티티 및 상태 전이 불변식

`medi-bridge`의 모든 수집·매칭·캐시·스토리지 파이프라인은 다음 5가지 상태 불변식을 전제로 동작합니다.

| 불변식 축 | 핵심 계약 | 위반 시 발생하는 결함 | 강제 지점 |
| :--- | :--- | :--- | :--- |
| **3상태 파서 판별 유니온** | 모든 플랫폼 파서는 `'found' \| 'not_found' \| 'parse_error'`를 반환하며 예외를 throw하지 않음 | DOM/API 스키마 변경을 병원 미등록(`not_found`)으로 오인해 부정 캐시 저장 | `packages/parsers/src/*.ts` (`modoodoc`, `gangnamunni`, `yeoshin`, `babitalk`) |
| **부분 실패 캐시 오염 차단** | `!hadAnyError`일 때만 `COMPARISON_CACHE_KEY` 저장, 전 플랫폼 미매칭 시 `!hadAnyError && hasEffectiveRegion`일 때만 30m `null` 저장 | 한 플랫폼 일시 타임아웃(`5000ms`) 또는 `/photo` 지역 누락 결과가 24h/30m 고착 | `apps/extension/src/entrypoints/background.ts` |
| **지역 누락 `< 90` 차단** | `targetRegionHint`가 비어 있으면 접두 일치(`80점`)를 탈락시키고 `>= 90점` 완전/접미 제거 일치만 허용 | `/hospital/<id>/photo` 직접 진입 시 타 시/도 분점이 오매칭 | `packages/parsers/src/{modoodoc,gangnamunni,yeoshin,babitalk}Parser.ts` |
| **VAT 10% 및 `0원` 후순위** | `displayIncludeVat=true`면 `vatIncluded=false` 오퍼에 `1.1` 곱셈 반올림, `effectivePrice <= 0`은 항상 유료 오퍼 뒤로 정렬 | 무료 상담·검진(`0원`)이나 부가세 별도 미끼가가 최저가 1위를 차지 | `packages/shared/src/vatNormalizer.ts` (`rankOffersByEffectivePrice`) |
| **단일 큐 직렬화 및 `https://` 경계** | `chrome.storage.local` 배열 쓰기는 SW `enqueueWrite` FIFO 큐로만 직렬화, `OPEN_PLATFORM_TARGET`은 `https://`만 허용 | 다중 프레임 동시 갱신 시 Lost Update, 비신뢰 URL 탭 오픈 위험 | `apps/extension/src/domain/bridgeStorage.ts`, `background.ts` |

---

<a id="ch1-ondemand-fanout-and-cache-isolation"></a>
## 1장. 온디맨드 다중 플랫폼 병렬 수집 오케스트레이션과 캐시 오염 방지

### 1.1 문제 정의와 기저 런타임·시스템 원리

네이버 지도 검색 결과 목록에는 한 번에 15~30개 병원이 표시됩니다. 만약 목록을 렌더링하는 시점에 모든 병원에 대해 4개 플랫폼을 자동 조회하면, 페이지 로드 1회당 60~120건 이상의 HTTP 요청이 동시에 발생해 대상 플랫폼의 봇 차단(HTTP 403/429)을 유발하고 사용자 네트워크 대역폭을 소모합니다. 반대로 사용자가 목록에서 `가격 비교` 버튼을 누르거나 상세 패널을 열었을 때만 단건 병원을 조회하면 외부 요청을 최소화할 수 있지만, 이번에는 사용자가 `#searchIframe` 칩과 `#entryIframe` 상세 카드를 연달아 열 때 발생하는 **중복 수집(Duplicate Fan-out)**, **특정 플랫폼 지연에 의한 전체 블로킹(Head-of-Line Blocking)**, 그리고 **부분 실패나 지역 힌트 누락으로 인한 캐시 오염(Cache Pollution)** 세 가지 시스템 문제를 해결해야 합니다.

이 장의 해법은 JavaScript 비동기 런타임의 두 가지 원리 위에 구축됩니다. 첫째는 [Promise 4대 조합기](../languages/js-ts.md#promise-combinators-short-circuit)에서 다루는 `Promise.all`과 `Promise.allSettled`의 단락 평가 차이입니다. `Promise.all`은 배열 내 Promise 중 하나라도 거부되면 나머지 성공 결과를 기다리지 않고 즉시 전체를 거부하지만, `Promise.allSettled`는 모든 비동기 작업이 `fulfilled` 또는 `rejected` 상태로 정착할 때까지 대기한 뒤 각 결과의 상태를 개별 판정합니다. 여기에 [AbortController 일괄 취소](../languages/js-ts.md#abort-controller-and-dom-delegation)의 `AbortSignal.timeout(5000)`을 각 플랫폼 `fetch`에 개별 결합하면, 한 플랫폼이 무응답 상태에 빠져도 5초 상한에서 해당 분기만 중단시키고 나머지 플랫폼의 가격표를 화면에 띄울 수 있습니다.

둘째는 [Single-Flight 코디네이터](../cs/systems/03-network-and-caching.md#multicore-singleflight-cache-coordinator)와 [브라우저 확장 브릿지의 차등 TTL](../practice/ts/05-async-fetching-swr-and-race.md#ch5-extension-bridge-ttl-write-queue) 패턴입니다. 동일 병원·지역·진료과 키에 대해 진행 중인 Promise를 `inFlightComparison` 맵에 보관하면 동시 요청이 1건의 외부 팬아웃으로 병합되며, 파서 결과를 `found \| not_found \| parse_error` 3상태 판별 유니온으로 분리해야만 네트워크·파싱 장애가 `not_found` 부정 캐시로 오인되어 24시간 동안 정상 병원을 가리는 장애를 막을 수 있습니다.

### 1.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**목록 0-네트워크 가드와 진료과별 수집 분기**를 위해 Content Script의 `syncSearchListChips`는 목록 DOM에서 추출한 병원명과 지역 힌트(`REGISTER_SEARCH_REGION_HINTS`)만 Service Worker 메모리에 등록하고 어떠한 외부 수집 요청도 보내지 않습니다. 실제 수집이 시작될 때도 `resolveTargetPlatformsForDepartment`가 진료과 성격에 따라 대상 플랫폼을 제한합니다. 피부과·성형외과는 비급여 이벤트 시장이 활발한 4곳(`modoodoc`, `gangnamunni`, `yeoshin`, `babitalk`), 안과·치과는 미용 성형 앱인 바비톡을 뺀 3곳, 정형외과 등 기타 진료과는 병원 신고 정가가 포함된 `modoodoc` 1곳만 조회합니다. 굿닥은 공개 비인증 가격표가 없어 `buildExternalPlatformLinks`에서 검색 URL만 생성해 드로어 하단 `직접 검색` 칩으로 폴백합니다.

```ts
// packages/shared/src/hospitalMatcher.ts:203-214
export function resolveTargetPlatformsForDepartment(
  department = '',
): readonly CollectablePlatformSource[] {
  const normalizedDept = normalizeDepartmentCategory(department);
  if (normalizedDept === '피부과' || normalizedDept === '성형외과') {
    return ['modoodoc', 'gangnamunni', 'yeoshin', 'babitalk'];
  }
  if (normalizedDept === '안과' || normalizedDept === '치과') {
    return ['modoodoc', 'gangnamunni', 'yeoshin'];
  }
  return ['modoodoc'];
}
```

**기각한 대안과 트레이드오프**:

| 설계 선택 | 기각한 대안 | 선택 이유 및 수용한 한계 |
| :--- | :--- | :--- |
| 목록 칩 클릭 시 온디맨드 수집 + 지도 내 드로어 | 목록 진입 시 15~30건 배치 선조회 | 배치 선조회는 목록당 수십 건 외부 요청을 유발해 봇 차단 위험이 큽니다. 대신 클릭 전 목록 칩에는 이전에 캐시된 병원만 최저가 라벨이 표시됩니다. |
| Single-Flight Key에 `categoryHint` 포함 (`buildHospitalKey::categoryHint`) | `hospitalName::regionHint`만 키로 사용 | 같은 병원이라도 안과/피부과 분기(`resolveTargetPlatformsForDepartment`)에 따라 수집 플랫폼 목록이 달라지므로, 진료과 카테고리까지 키에 포함해 잘못된 플랫폼 세트 병합을 막습니다. |
| `!hadAnyError`일 때만 캐시 저장 + `hasEffectiveRegion` 부정 캐시 조건 | 부분 성공 결과도 즉시 24h 캐싱 | 부분 실패 결과를 캐시하면 일시 장애로 빠진 플랫폼 가격이 하루 동안 사라집니다. 재열람 시 재수집 비용을 감수하는 대신 데이터 완전성을 우선했습니다. |

아래는 `background.ts`의 Single-Flight 병합, `Promise.allSettled` 팬아웃, `!hadAnyError` 및 `hasEffectiveRegion` 기반 캐시 오염 차단 경계 코드입니다.

```ts
// apps/extension/src/entrypoints/background.ts:460-588 (핵심 경계 발췌)
async function fetchHospitalMultiPlatformComparison(
  hospitalName: string,
  regionHint: string,
  department: string,
): Promise<FetchHospitalComparisonResponse> {
  const cleanName = normalizeHospitalName(hospitalName);
  const directRegion = extractRegionHintFromAddress(regionHint);
  const effectiveRegion = resolveEffectiveRegion(hospitalName, regionHint);
  const hasEffectiveRegion = effectiveRegion.length > 0;
  const categoryHint = normalizeDepartmentCategory(department);
  const key = `${buildHospitalKey(cleanName, effectiveRegion)}::${categoryHint}`;

  const cached = await getCachedHospitalComparison(hospitalName, effectiveRegion);
  if (cached.hit && (cached.comparison !== null || hasEffectiveRegion)) {
    return { ok: true, comparison: cached.comparison };
  }

  const running = inFlightComparison.get(key);
  if (running) {
    return running;
  }

  const task = (async (): Promise<FetchHospitalComparisonResponse> => {
    try {
      const targetPlatforms = resolveTargetPlatformsForDepartment(department);
      const settled = await Promise.allSettled(
        targetPlatforms.map((platform) =>
          runCollector(platform, hospitalName, effectiveRegion, categoryHint),
        ),
      );
      // ... 결과 취합: hasMatched / hadAnyError 계산 ...
      const hasMatched = matchedPlatforms.some((item) => item.status === 'matched');
      const hadAnyError = matchedPlatforms.some((item) => item.status === 'error');

      if (!hasMatched) {
        if (!hadAnyError && hasEffectiveRegion) {
          await setCachedHospitalComparison(hospitalName, effectiveRegion, null);
        }
        return { ok: !hadAnyError, comparison: null };
      }
      // ... comparison 조립 ...
      if (!hadAnyError) {
        await setCachedHospitalComparison(hospitalName, effectiveRegion, comparison);
      }
      return { ok: true, comparison };
    } finally {
      inFlightComparison.delete(key);
    }
  })();

  inFlightComparison.set(key, task);
  return task;
}
```

주의할 세부 사항은 473행의 캐시 조회 가드 `if (cached.hit && (cached.comparison !== null || hasEffectiveRegion))`입니다. 과거 버전이나 다른 경로에서 `regionHint`가 빈 상태로 저장된 `null` 캐시가 존재하더라도, 현재 조회에서 `hasEffectiveRegion`이 비어 있다면 `null` 캐시 히트로 취급하지 않고 재조회하도록 이중 방어선을 두었습니다. 또한 `finally` 블록에서 `inFlightComparison.delete(key)`를 반드시 실행해 예외가 발생해도 동일 키의 후속 요청이 영구 대기 상태에 빠지지 않게 합니다.

### 1.3 무의존성 표준 API 재구현과 불변식 실행 검증

다음 코드는 `resolveTargetPlatformsForDepartment`, `buildExternalPlatformLinks`, `AbortSignal.timeout` + `Promise.allSettled` 기반 병렬 수집기, Single-Flight 중복 병합 맵, 그리고 `!hadAnyError` 및 `hasEffectiveRegion` 캐시 오염 차단 정책을 외부 의존성 없이 표준 API로 재구현하고 검증합니다.

```ts
import assert from "node:assert/strict";

type Platform = "modoodoc" | "gangnamunni" | "yeoshin" | "babitalk";
type PlatformStatus = "matched" | "not_found" | "error";

interface CollectorOutcome {
  readonly platform: Platform;
  readonly status: PlatformStatus;
  readonly priceCount: number;
}

interface ComparisonPayload {
  readonly hospitalName: string;
  readonly regionHint: string;
  readonly matchedPlatforms: readonly CollectorOutcome[];
}

interface CacheEntry {
  readonly comparison: ComparisonPayload | null;
  readonly fetchedAt: number;
}

function normalizeDepartment(raw: string): string {
  if (raw.includes("안과")) return "안과";
  if (raw.includes("치과")) return "치과";
  if (raw.includes("피부")) return "피부과";
  if (raw.includes("성형")) return "성형외과";
  if (raw.includes("정형") || raw.includes("재활") || raw.includes("통증")) return "정형외과";
  return "기타";
}

function resolveTargetPlatformsForDepartment(department: string): readonly Platform[] {
  const cat = normalizeDepartment(department);
  if (cat === "피부과" || cat === "성형외과") {
    return ["modoodoc", "gangnamunni", "yeoshin", "babitalk"];
  }
  if (cat === "안과" || cat === "치과") {
    return ["modoodoc", "gangnamunni", "yeoshin"];
  }
  return ["modoodoc"];
}

function buildExternalSearchFallbacks(
  hospitalName: string,
  regionHint: string,
  department: string,
): readonly { readonly platform: string; readonly url: string }[] {
  const cat = normalizeDepartment(department);
  const query = regionHint ? `${regionHint} ${hospitalName}` : hospitalName;
  const goodoc = {
    platform: "goodoc",
    url: `https://www.goodoc.co.kr/hospitals?keyword=${encodeURIComponent(query)}`,
  };
  const unni = {
    platform: "gangnamunni",
    url: `https://unni.app/search?q=${encodeURIComponent(hospitalName)}`,
  };
  if (cat === "피부과" || cat === "성형외과") {
    return [unni, goodoc];
  }
  if (cat === "안과" || cat === "치과") {
    return [unni, goodoc];
  }
  return [goodoc];
}

class ComparisonOrchestrator {
  private readonly inFlight = new Map<string, Promise<{ ok: boolean; comparison: ComparisonPayload | null }>>();
  private readonly cache = new Map<string, CacheEntry>();
  private readonly hitTtlMs = 24 * 60 * 60 * 1000;
  private readonly missTtlMs = 30 * 60 * 1000;
  private readonly timeoutMs: number;
  private readonly fetcher: (platform: Platform, signal: AbortSignal) => Promise<CollectorOutcome>;
  private readonly now: () => number;

  constructor(
    timeoutMs: number,
    fetcher: (platform: Platform, signal: AbortSignal) => Promise<CollectorOutcome>,
    now: () => number = () => Date.now(),
  ) {
    this.timeoutMs = timeoutMs;
    this.fetcher = fetcher;
    this.now = now;
  }

  getCacheSize(): number {
    return this.cache.size;
  }

  private getCached(key: string, hasRegion: boolean): { hit: boolean; comparison: ComparisonPayload | null } {
    const entry = this.cache.get(key);
    if (!entry) return { hit: false, comparison: null };
    const ttl = entry.comparison !== null ? this.hitTtlMs : this.missTtlMs;
    if (this.now() - entry.fetchedAt >= ttl) {
      return { hit: false, comparison: null };
    }
    if (entry.comparison === null && !hasRegion) {
      return { hit: false, comparison: null };
    }
    return { hit: true, comparison: entry.comparison };
  }

  async fetchComparison(
    hospitalName: string,
    regionHint: string,
    department: string,
  ): Promise<{ ok: boolean; comparison: ComparisonPayload | null }> {
    const cleanRegion = regionHint.trim();
    const hasEffectiveRegion = cleanRegion.length > 0;
    const category = normalizeDepartment(department);
    const cacheKey = `${hospitalName.trim()}::${cleanRegion}`;
    const flightKey = `${cacheKey}::${category}`;

    const cached = this.getCached(cacheKey, hasEffectiveRegion);
    if (cached.hit) {
      return { ok: true, comparison: cached.comparison };
    }

    const existing = this.inFlight.get(flightKey);
    if (existing) {
      return existing;
    }

    const task = (async () => {
      try {
        const targets = resolveTargetPlatformsForDepartment(department);
        const settled = await Promise.allSettled(
          targets.map(async (platform) => {
            const signal = AbortSignal.timeout(this.timeoutMs);
            return this.fetcher(platform, signal);
          }),
        );

        const matchedPlatforms: CollectorOutcome[] = [];
        for (let i = 0; i < targets.length; i += 1) {
          const platform = targets[i];
          const outcome = settled[i];
          if (!platform || !outcome) continue;
          if (outcome.status === "rejected") {
            matchedPlatforms.push({ platform, status: "error", priceCount: 0 });
          } else {
            matchedPlatforms.push(outcome.value);
          }
        }

        const hasMatched = matchedPlatforms.some((p) => p.status === "matched");
        const hadAnyError = matchedPlatforms.some((p) => p.status === "error");

        if (!hasMatched) {
          if (!hadAnyError && hasEffectiveRegion) {
            this.cache.set(cacheKey, { comparison: null, fetchedAt: this.now() });
          }
          return { ok: !hadAnyError, comparison: null };
        }

        const comparison: ComparisonPayload = {
          hospitalName: hospitalName.trim(),
          regionHint: cleanRegion,
          matchedPlatforms,
        };
        if (!hadAnyError) {
          this.cache.set(cacheKey, { comparison, fetchedAt: this.now() });
        }
        return { ok: true, comparison };
      } finally {
        this.inFlight.delete(flightKey);
      }
    })();

    this.inFlight.set(flightKey, task);
    return task;
  }
}

async function runTests(): Promise<void> {
  // 1. 진료과별 분기 및 외부 폴백 검증
  assert.deepEqual(resolveTargetPlatformsForDepartment("피부과,레이저"), [
    "modoodoc",
    "gangnamunni",
    "yeoshin",
    "babitalk",
  ]);
  assert.deepEqual(resolveTargetPlatformsForDepartment("치과의원"), [
    "modoodoc",
    "gangnamunni",
    "yeoshin",
  ]);
  assert.deepEqual(resolveTargetPlatformsForDepartment("정형외과"), ["modoodoc"]);
  assert.equal(
    buildExternalSearchFallbacks("서울정형외과", "서울 강남구", "정형외과")[0]?.platform,
    "goodoc",
  );

  // 2. Single-Flight 병합 + AbortSignal.timeout 부분 실패 격리 + !hadAnyError 캐시 차단
  let fetchCalls = 0;
  let clock = 1_000_000;
  const partialTimeoutOrchestrator = new ComparisonOrchestrator(
    25,
    (platform, signal) =>
      new Promise((resolve, reject) => {
        fetchCalls += 1;
        if (platform === "yeoshin") {
          const slowTimer = setTimeout(() => {
            resolve({ platform, status: "matched", priceCount: 1 });
          }, 5000);
          signal.addEventListener(
            "abort",
            () => {
              clearTimeout(slowTimer);
              reject(signal.reason);
            },
            { once: true },
          );
          return;
        }
        setTimeout(() => {
          resolve({ platform, status: "matched", priceCount: 3 });
        }, 5);
      }),
    () => clock,
  );

  // 목록 칩 렌더링 단계에서는 호출 0건
  assert.equal(fetchCalls, 0);

  // 동일 병원에 대한 동시 2건 호출이 1회 팬아웃(치과 3개 플랫폼)으로 병합
  const [resA, resB] = await Promise.all([
    partialTimeoutOrchestrator.fetchComparison("드라마치과병원", "경기 성남시", "치과"),
    partialTimeoutOrchestrator.fetchComparison("드라마치과병원", "경기 성남시", "치과"),
  ]);
  assert.equal(fetchCalls, 3);
  assert.equal(resA.ok, true);
  assert.equal(resB.ok, true);
  assert.equal(resA.comparison?.matchedPlatforms[0]?.status, "matched");
  assert.equal(resA.comparison?.matchedPlatforms[2]?.status, "error");
  // yeoshin 타임아웃으로 hadAnyError === true -> 캐시에 저장되지 않아야 함
  assert.equal(partialTimeoutOrchestrator.getCacheSize(), 0);

  // 3. 빈 지역 힌트에서는 전 플랫폼 not_found여도 부정 캐시(30m null) 저장 금지
  const missOrchestrator = new ComparisonOrchestrator(
    50,
    async (platform) => ({ platform, status: "not_found", priceCount: 0 }),
    () => clock,
  );
  const emptyRegionMiss = await missOrchestrator.fetchComparison("미등록치과", "", "정형외과");
  assert.equal(emptyRegionMiss.ok, true);
  assert.equal(emptyRegionMiss.comparison, null);
  assert.equal(missOrchestrator.getCacheSize(), 0);

  // 지역이 확정된 not_found만 30분 부정 캐시에 저장되고, 31분 후 만료
  const regionMiss = await missOrchestrator.fetchComparison("미등록치과", "서울 강남구", "정형외과");
  assert.equal(regionMiss.ok, true);
  assert.equal(missOrchestrator.getCacheSize(), 1);
  clock += 31 * 60 * 1000;
  const afterExpiry = await missOrchestrator.fetchComparison("미등록치과", "서울 강남구", "정형외과");
  assert.equal(afterExpiry.comparison, null);

  // 4. 전 플랫폼 정상 응답(!hadAnyError) 시 24시간 hit 캐시 적중
  let hitCalls = 0;
  const hitOrchestrator = new ComparisonOrchestrator(
    50,
    async (platform) => {
      hitCalls += 1;
      return { platform, status: "matched", priceCount: 2 };
    },
    () => clock,
  );
  await hitOrchestrator.fetchComparison("강남케이안과의원", "서울 강남구", "안과");
  assert.equal(hitCalls, 3);
  await hitOrchestrator.fetchComparison("강남케이안과의원", "서울 강남구", "안과");
  assert.equal(hitCalls, 3);
}

await runTests();
```

### 1.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> * **Q. `parse_error`와 `not_found`를 하나의 `null`로 합치지 않고 판별 유니온으로 나눈 이유는 무엇입니까?**
>   **A.** HTML `__NEXT_DATA__` 구조나 JSON 키가 바뀐 `parse_error`를 병원 미등록(`not_found`)과 구분하지 않으면 `hadAnyError`가 `false`로 판정되어 정상 영업 중인 병원이 30분 또는 24시간 동안 미등록 상태로 캐시에 고착되기 때문입니다.
> * **Q. 부분 성공 시 화면에는 결과를 보여 주면서 캐시에는 저장하지 않으면 다음 클릭 때 다시 5초 타임아웃을 기다려야 합니까?**
>   **A.** 맞습니다. 한 플랫폼이 계속 느리거나 장애 상태라면 다음 열람에서도 최대 5초까지 팬아웃을 재시도합니다. 부분 실패 결과를 24시간 캐시로 굳혀 정상 플랫폼을 빠뜨리는 편보다 재시도 지연이 낫다는 판단을 택했으며, 향후 플랫폼별 서킷 브레이커를 도입하면 5초 대기를 줄일 수 있습니다.
> * **Q. `inFlightComparison` 맵에 `Promise`가 남아서 메모리 누수가 생길 위험은 없습니까?**
>   **A.** `task` 내부 `try ... finally`에서 `inFlightComparison.delete(key)`를 수행하므로 정상 응답·타임아웃·예외 모든 경로에서 즉시 해제됩니다. 또한 각 요청은 `AbortSignal.timeout(5000)`이 걸려 있어 무한 대기 Promise가 잔존하지 않습니다.

**운영 한계**: 목록 초기 진입 시 외부 조회 0건을 유지하는 설계 때문에, 사용자가 한 번도 열지 않은 병원은 목록 칩에 사전 최저가 숫자를 띄울 수 없습니다. 또한 `Promise.allSettled`의 각 플랫폼 요청은 Service Worker 메모리 내 `inFlightComparison`에 의존하므로, Chrome이 유휴 Service Worker를 강제 종료하면 진행 중이던 요청은 Content Script의 `catch` 분기를 거쳐 빈 상태로 정리됩니다.

---

<a id="ch2-heterogeneous-parsers-and-vat-ranking"></a>
## 2장. 4종 이종 플랫폼 파서 정규화 · 지역 교차 검증 · VAT 실결제가 정렬

### 2.1 문제 정의와 기저 런타임·시스템 원리

네 곳의 비급여 플랫폼은 데이터 전송 형식과 스키마가 서로 다릅니다. 모두닥은 Next.js SSR HTML 안의 `__NEXT_DATA__` React Query 탈수 상태(`dehydratedState.queries`)에 일반 가격(`treatmentPrices`)과 병원 신고 정가(`hiraTreatmentPrices`)를 함께 싣습니다. 강남언니 역시 Next.js SSR HTML이지만 검색 목록(`parseGangnamunniSearchCandidates`)에는 `sido`·`districtName`만 있고 상세 도로명 주소가 빠져 있어 상세 HTML(`parseGangnamunniHospitalDetail`)을 한 번 더 조회해 `location.address`를 검증해야 합니다. 여신티켓은 병원 목록(`hospitals`)과 평점 통계(`hospitalStats`), 그리고 이벤트(`salesEvents`)와 상품(`salesProducts`)이 서로 다른 배열과 API로 분리되어 있어 클라이언트에서 인메모리 조인을 수행해야 합니다. 바비톡은 REST JSON에서 병원 이벤트 배열에 타 병원(`ev.hid !== hospitalId`) 데이터가 섞일 여지를 걸러야 하고, 평점도 10점 만점이 아닌 5점 만점(`star_avg`)을 반환합니다.

외부 비신뢰 응답을 다룰 때 [unknown vs any 경계 방어](../languages/js-ts.md#unknown-vs-any-and-type-guard-limits)와 [판별된 유니온과 never 완전성 검사](../languages/js-ts.md#discriminated-union-and-never-exhaustiveness) 원칙이 그대로 적용됩니다. `packages/parsers`는 정규식 기반 임의 문자열 추출이나 `as` 타입 단언을 금지하고, `isRecordObject`·`toFiniteNumber`·`toPositiveInt`·`toNonEmptyString`으로 모든 `unknown` 필드를 런타임에서 좁힌 뒤 `found \| not_found \| parse_error`를 반환합니다. 또한 이름 매칭에서는 단순 부분 문자열 `includes`가 일으키는 지역 접두 오매칭(`강남하늘안과의원` ↔ `하늘안과의원`)을 막기 위해 접두 일치(`startsWith`, `80점`)만 허용하되, 검색 목록에서 상세 패널로 건너오는 과정에서 지역 힌트가 누락되었을 때는 `80점` 분점 매칭을 차단하고 `90점` 이상 완전/접미 제거 일치만 통과시킵니다.

### 2.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**4종 이종 플랫폼 파서 파이프라인**은 각 플랫폼의 구조적 결함에 맞춰 서로 다른 정규화 단계를 밟습니다.

| 플랫폼 | 전송 포맷 | 추출 경로 · 조인 키 | 고유 방어 규칙 |
| :--- | :--- | :--- | :--- |
| **모두닥** (`modoodocParser.ts`) | SSR HTML (`__NEXT_DATA__`) | `dehydratedState.queries` (`hospitalsWithQuery`), `hospitals` + `premiumAdHospitals` 결합 | `treatmentPrices`와 `hiraTreatmentPrices` 동시 추출, `hira`는 항상 `vatIncluded: true` 및 `정가기준` 배지 부여 |
| **강남언니** (`gangnamunniParser.ts`) | 2단계 SSR HTML (`__NEXT_DATA__`) | 1차: `pageProps.hospitals` 상위 2건 → 2차: `pageProps.data.hospital` + `events` | 검색 목록 주소 부재 보완을 위해 상위 2후보 상세 HTML `location.address` 교차 검증 (`sawError` 추적) |
| **여신티켓** (`yeoshinParser.ts`) | 2-엔드포인트 JSON | `hospitals` + `hospitalStats` 조인(`hospitalId`) → `salesEvents` + `salesProducts` 조인 | `currency === 'KRW'`, `view !== false`, `trash !== true`, `use !== false` 필터, `representativeSalesProductId` 우선 조인 |
| **바비톡** (`babitalkParser.ts`) | 2-엔드포인트 REST JSON | `v2/search/hospitals` `data[]` → `v2/hospitals/{id}/events` `data[]` | `ev.hid === hospitalId` 검증, `is_hot` 특가 판별, `ratingScale: 5` 부여 후 미리보기 변환 시 `* 2`로 10점 환산 |

강남언니의 2단계 주소 교차 검증과 지역 누락 `< 90` 차단 경계는 다음과 같습니다.

```ts
// packages/parsers/src/gangnamunniParser.ts:156-175
  const hasRegionHint = targetRegionHint.trim().length > 0;
  const nameScore = scoreNameMatch(name, targetName);
  if (nameScore === 0) {
    return { kind: 'not_found' };
  }
  if (!hasRegionHint && nameScore < 90) {
    return { kind: 'not_found' };
  }

  const location = isRecordObject(hospital.location) ? hospital.location : null;
  const rawAddress =
    toNonEmptyString(location?.address) ??
    [toNonEmptyString(location?.sido), toNonEmptyString(location?.sigungu)]
      .filter((token): token is string => token !== null)
      .join(' ');

  if (hasRegionHint && evaluateRegionCompatibility(rawAddress, targetRegionHint) === null) {
    return { kind: 'not_found' };
  }
```

**상호명·행정구역·좌표 매칭(`hospitalMatcher.ts`)**에서는 `scoreNameMatch`가 완전 일치(`100점`), `의원` 접미사 제거 일치(`90점`, 3글자 미만 방지), 전위 일치(`startsWith` `80점`, 짧은 쪽 4자 이상이면서 `COMMON_MEDICAL_WORDS` 제거 후 2자 이상)로 점수를 매깁니다. `evaluateRegionCompatibility`는 `SIDO_MAP`으로 `서울특별시`/`서울시`/`서울` 등을 정규화해 시/도와 시/군/구가 다르면 즉시 `null`을 반환해 탈락시키고, 시/군/구 일치 시 `+25`, 동/읍/면 일치 시 `+15` 가점을 부여합니다. `scoreClinicResolution`은 심평원 요양기호(`ykiho`) 일치를 `1000점`으로 최우선 처리하며, 위경도 Haversine 거리가 `2,000m`를 넘으면 오매칭으로 간주해 `null`로 버립니다.

```ts
// packages/shared/src/hospitalMatcher.ts:139-171
export function scoreNameMatch(candidateName: string, targetName: string): number {
  const normCand = normalizeCompareName(candidateName);
  const normTarget = normalizeCompareName(targetName);
  if (!normCand || !normTarget) {
    return 0;
  }

  if (normCand === normTarget) {
    return 100;
  }

  const candStripped = stripClinicSuffix(normCand);
  const targetStripped = stripClinicSuffix(normTarget);
  if (candStripped === targetStripped) {
    return 90;
  }

  const shorterStripped =
    candStripped.length <= targetStripped.length ? candStripped : targetStripped;
  if (
    shorterStripped.length >= 4 &&
    (candStripped.startsWith(targetStripped) || targetStripped.startsWith(candStripped))
  ) {
    const nonMedicalShorter = stripCommonMedicalWords(shorterStripped);
    if (nonMedicalShorter.length >= 2) {
      return 80;
    }
  }

  return 0;
}
```

**VAT 10% 실결제 환산과 `0원` 미끼 상품 후순위 정렬(`vatNormalizer.ts`)**은 확장 드로어, 상세 카드, 팝업 미리보기(`toPreviewFromComparison`), 웹 부가세 계산기(`SavingsSimulator.tsx`)가 모두 `@medi-bridge/shared`의 동일 순수 함수를 호출하도록 단일화했습니다. `computeEffectivePrice`는 `displayIncludeVat`가 `true`일 때 `vatIncluded === false`인 상품에만 `Math.round(safePrice * 1.1)`을 적용합니다. `rankOffersByEffectivePrice`는 정렬 비교자에서 `effectivePrice <= 0` 여부를 최우선 키(`aZero - bZero`)로 두어 무료 검진·상담 오퍼가 유료 시술 1위를 덮지 못하게 하고, 동률 시 `PLATFORM_PRIORITY`(`modoodoc: 1`, `gangnamunni: 2`, `yeoshin: 3`, `babitalk: 4`, `goodoc: 5`, `hira: 99`)를 적용하며, `isLowest` 배지는 `item.platform !== 'hira'`인 유료 최저가에만 부여합니다.

```ts
// packages/shared/src/vatNormalizer.ts:139-172
  mapped.sort((a, b) => {
    const aZero = a.effectivePrice <= 0 ? 1 : 0;
    const bZero = b.effectivePrice <= 0 ? 1 : 0;
    if (aZero !== bZero) {
      return aZero - bZero;
    }
    if (a.effectivePrice !== b.effectivePrice) {
      return a.effectivePrice - b.effectivePrice;
    }
    return PLATFORM_PRIORITY[a.platform] - PLATFORM_PRIORITY[b.platform];
  });

  const nonHiraMinByTreatment = new Map<string, number>();
  for (const item of mapped) {
    if (item.platform === 'hira' || item.effectivePrice <= 0) {
      continue;
    }
    const cur = nonHiraMinByTreatment.get(item.treatmentCode);
    if (cur === undefined || item.effectivePrice < cur) {
      nonHiraMinByTreatment.set(item.treatmentCode, item.effectivePrice);
    }
  }

  return mapped.map((item) => {
    const minForTreatment = nonHiraMinByTreatment.get(item.treatmentCode);
    const isLowest =
      item.platform !== 'hira' &&
      minForTreatment !== undefined &&
      item.effectivePrice === minForTreatment;
    return {
      ...item,
      isLowest,
    };
  });
```

### 2.3 무의존성 표준 API 재구현과 불변식 실행 검증

다음 코드는 `extractNextDataJson` 기반 파싱, `scoreNameMatch` + `evaluateRegionCompatibility` + 지역 누락 `< 90` 가드, 여신티켓 이벤트-상품 조인, VAT 10% 실결제가 환산과 `0원` 후순위 정렬(`rankOffersByEffectivePrice`), 그리고 5점/10점 별점 척도 통일 로직을 무의존성 TypeScript로 재현하고 불변식을 검증합니다.

```ts
import assert from "node:assert/strict";

type Platform = "hira" | "modoodoc" | "gangnamunni" | "yeoshin" | "babitalk" | "goodoc";

interface RawOffer {
  readonly id: string;
  readonly platform: Platform;
  readonly treatmentCode: string;
  readonly listedPrice: number;
  readonly vatIncluded: boolean;
  readonly originalPrice?: number | null;
}

interface RankedOffer extends RawOffer {
  readonly effectivePrice: number;
  readonly displayOriginalPrice: number | null;
  readonly discountPercent: number;
  readonly isLowest: boolean;
}

const SIDO_MAP: Readonly<Record<string, string>> = {
  서울특별시: "서울",
  서울시: "서울",
  서울: "서울",
  부산광역시: "부산",
  부산: "부산",
  경기도: "경기",
  경기: "경기",
};

const COMMON_WORDS = ["안과", "치과", "피부과", "성형외과", "정형외과", "병원", "의원", "클리닉"];
const PLATFORM_PRIORITY: Readonly<Record<Platform, number>> = {
  modoodoc: 1,
  gangnamunni: 2,
  yeoshin: 3,
  babitalk: 4,
  goodoc: 5,
  hira: 99,
};

function normalizeCompareName(name: string): string {
  return name.toLowerCase().replace(/[\s()[\]·-]/g, "");
}

function stripClinicSuffix(name: string): string {
  return name.endsWith("의원") && name.length - 2 >= 3 ? name.slice(0, -2) : name;
}

function scoreNameMatch(candidate: string, target: string): number {
  const c = normalizeCompareName(candidate);
  const t = normalizeCompareName(target);
  if (!c || !t) return 0;
  if (c === t) return 100;
  const cs = stripClinicSuffix(c);
  const ts = stripClinicSuffix(t);
  if (cs === ts) return 90;
  const shorter = cs.length <= ts.length ? cs : ts;
  if (shorter.length >= 4 && (cs.startsWith(ts) || ts.startsWith(cs))) {
    let stripped = shorter;
    for (const w of COMMON_WORDS) stripped = stripped.replaceAll(w, "");
    if (stripped.length >= 2) return 80;
  }
  return 0;
}

function parseAddress(addr: string): { sido: string | null; sigungu: string | null; dong: string | null } {
  const tokens = addr.replace(/[()·,]/g, " ").trim().split(/\s+/).filter(Boolean);
  let sido: string | null = null;
  let sigungu: string | null = null;
  let dong: string | null = null;
  for (const tok of tokens) {
    if (!sido && tok in SIDO_MAP) {
      sido = SIDO_MAP[tok] ?? null;
      continue;
    }
    if (!sigungu && (tok.endsWith("구") || tok.endsWith("군") || tok.endsWith("시"))) {
      sigungu = tok;
      continue;
    }
    if (!dong && (tok.endsWith("동") || tok.endsWith("읍") || tok.endsWith("면"))) {
      dong = tok.replace(/(\d+)동$/, "동");
    }
  }
  return { sido, sigungu, dong };
}

function evaluateRegionCompatibility(candAddr: string, targetRegionHint: string): number | null {
  if (!targetRegionHint.trim()) return 0;
  const cand = parseAddress(candAddr);
  const target = parseAddress(targetRegionHint);
  if (cand.sido && target.sido && cand.sido !== target.sido) return null;
  if (cand.sigungu && target.sigungu && cand.sigungu !== target.sigungu) return null;
  let bonus = 0;
  if (cand.sigungu && target.sigungu && cand.sigungu === target.sigungu) bonus += 25;
  if (target.dong && (cand.dong === target.dong || candAddr.includes(target.dong))) bonus += 15;
  return bonus;
}

function extractNextDataJson(html: string): Record<string, unknown> | null {
  const m = html.match(/<script id="__NEXT_DATA__"[^>]*>([\s\S]*?)<\/script>/);
  if (!m?.[1]) return null;
  try {
    const parsed: unknown = JSON.parse(m[1]);
    return typeof parsed === "object" && parsed !== null ? (parsed as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

function computeEffectivePrice(listedPrice: number, vatIncluded: boolean, includeVat: boolean): number {
  const safe = Math.max(0, Math.round(listedPrice));
  return includeVat ? (vatIncluded ? safe : Math.round(safe * 1.1)) : safe;
}

function rankOffersByEffectivePrice(
  offers: readonly RawOffer[],
  includeVat: boolean,
  baselines: Readonly<Record<string, number>> = {},
): RankedOffer[] {
  const mapped: RankedOffer[] = offers.map((offer) => {
    const effectivePrice = computeEffectivePrice(offer.listedPrice, offer.vatIncluded, includeVat);
    const baseline = baselines[offer.treatmentCode] ?? null;
    const rawOriginal =
      typeof offer.originalPrice === "number" && offer.originalPrice > offer.listedPrice
        ? computeEffectivePrice(offer.originalPrice, offer.vatIncluded, includeVat)
        : null;
    const displayOriginalPrice =
      rawOriginal !== null && rawOriginal > effectivePrice
        ? rawOriginal
        : baseline !== null && baseline > effectivePrice
          ? baseline
          : null;
    const discountPercent =
      displayOriginalPrice !== null && displayOriginalPrice > effectivePrice && effectivePrice > 0
        ? Math.round(((displayOriginalPrice - effectivePrice) / displayOriginalPrice) * 100)
        : 0;
    return { ...offer, effectivePrice, displayOriginalPrice, discountPercent, isLowest: false };
  });

  mapped.sort((a, b) => {
    const aZero = a.effectivePrice <= 0 ? 1 : 0;
    const bZero = b.effectivePrice <= 0 ? 1 : 0;
    if (aZero !== bZero) return aZero - bZero;
    if (a.effectivePrice !== b.effectivePrice) return a.effectivePrice - b.effectivePrice;
    return PLATFORM_PRIORITY[a.platform] - PLATFORM_PRIORITY[b.platform];
  });

  const mins = new Map<string, number>();
  for (const item of mapped) {
    if (item.platform === "hira" || item.effectivePrice <= 0) continue;
    const cur = mins.get(item.treatmentCode);
    if (cur === undefined || item.effectivePrice < cur) mins.set(item.treatmentCode, item.effectivePrice);
  }
  return mapped.map((item) => ({
    ...item,
    isLowest: item.platform !== "hira" && item.effectivePrice === mins.get(item.treatmentCode),
  }));
}

function normalizeRatingToTenScale(rating: number | null, scale: 5 | 10): number | null {
  if (rating === null) return null;
  return scale === 5 ? Number((rating * 2).toFixed(1)) : rating;
}

// 1. 접두 일치(80점) & 지역 누락(< 90) 차단 검증
assert.equal(scoreNameMatch("강남하늘안과의원", "하늘안과의원"), 0);
assert.equal(scoreNameMatch("연세꿈꾸는치과의원 분당점", "연세꿈꾸는치과의원"), 80);
assert.equal(scoreNameMatch("연세꿈꾸는치과의원", "연세꿈꾸는치과"), 90);
assert.equal(evaluateRegionCompatibility("부산 해운대구 우동", "서울 강남구"), null);
assert.equal(evaluateRegionCompatibility("서울 강남구 역삼1동", "서울 강남구 역삼동"), 40);

// 2. __NEXT_DATA__ 추출 및 강남언니 상세 주소 교차 검증
const unniDetailHtml = `<html><body><script id="__NEXT_DATA__">${JSON.stringify({
  props: {
    pageProps: {
      data: {
        hospital: {
          hospitalId: 3702,
          name: "톡스앤필의원-강남본점",
          location: { address: "서울 서초구 강남대로 415" },
        },
        events: [{ id: 79224, title: "포텐자", price: { discountedAmount: 218900 } }],
      },
    },
  },
})}</script></body></html>`;
const nextJson = extractNextDataJson(unniDetailHtml);
assert.ok(nextJson !== null);
assert.equal(evaluateRegionCompatibility("서울 서초구 강남대로 415", "부산 해운대구"), null);
assert.equal(evaluateRegionCompatibility("서울 서초구 강남대로 415", "서울 서초구"), 25);

// 3. VAT 10% 토글 순위 역전, 0원 후순위, hira isLowest 배제, 5점->10점 환산 검증
const rawOffers: RawOffer[] = [
  { id: "free", platform: "modoodoc", treatmentCode: "DENT_IMPLANT", listedPrice: 0, vatIncluded: true },
  {
    id: "unni",
    platform: "gangnamunni",
    treatmentCode: "DENT_IMPLANT",
    listedPrice: 1_950_000,
    vatIncluded: false,
    originalPrice: 3_000_000,
  },
  {
    id: "modoo",
    platform: "modoodoc",
    treatmentCode: "DENT_IMPLANT",
    listedPrice: 2_090_000,
    vatIncluded: true,
  },
  {
    id: "hira",
    platform: "hira",
    treatmentCode: "DENT_IMPLANT",
    listedPrice: 1_800_000,
    vatIncluded: true,
  },
];

const vatOn = rankOffersByEffectivePrice(rawOffers, true, { DENT_IMPLANT: 3_500_000 });
assert.equal(vatOn[0]?.platform, "hira");
assert.equal(vatOn[0]?.isLowest, false);
assert.equal(vatOn[1]?.platform, "modoodoc");
assert.equal(vatOn[1]?.isLowest, true);
assert.equal(vatOn[2]?.platform, "gangnamunni");
assert.equal(vatOn[2]?.effectivePrice, 2_145_000);
assert.equal(vatOn[3]?.id, "free");
assert.equal(vatOn[3]?.isLowest, false);

const vatOff = rankOffersByEffectivePrice(rawOffers, false, { DENT_IMPLANT: 3_500_000 });
assert.equal(vatOff[1]?.platform, "gangnamunni");
assert.equal(vatOff[1]?.effectivePrice, 1_950_000);
assert.equal(vatOff[1]?.isLowest, true);

assert.equal(normalizeRatingToTenScale(4.9, 5), 9.8);
assert.equal(normalizeRatingToTenScale(9.2, 10), 9.2);
```

### 2.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> * **Q. 강남언니는 왜 1회 검색 HTML 파싱으로 끝내지 않고 상위 2개 후보의 상세 HTML을 추가로 요청합니까?**
>   **A.** 강남언니 검색 결과 `__NEXT_DATA__`에는 `sido`와 `districtName`(예: `강남역`)만 존재해 구·도로명 주소 경계 검증이 불완전합니다. 상위 2개 후보만 상세 HTML(`/hospitals/{id}`)을 추가 조회해 `location.address`를 교차 검증하고 이벤트 가격을 동시에 추출함으로써 동명이인 오매칭과 불필요한 다수 요청을 모두 줄입니다.
> * **Q. 왜 `0원` 상품을 파싱 단계에서 아예 버리지 않고 정렬에서 후순위로 미룹니까?**
>   **A.** `modoodocParser`에서는 `numericPrice <= 0` 항목을 오퍼 목록 생성(`buildPlatformOffers`) 시 제외하되 `allItems` 총 개수에는 반영하고, `rankOffersByEffectivePrice` 공용 함수 자체도 `0원` 입력이 들어왔을 때 `aZero - bZero` 비교자와 `effectivePrice <= 0` 제외 필터로 최저가 배지(`isLowest`)와 1위 자리를 보호하는 이중 방어 구조를 취했습니다.
> * **Q. 시술 분류(`classifyTreatmentName`)에서 `categoryHint`를 먼저 순회하고 전체 목록을 다시 순회하는 이유는 무엇입니까?**
>   **A.** 성형외과·피부과 복합 의원에서 `보톡스`나 `스킨부스터`처럼 진료과가 겹치는 시술명이 들어왔을 때 현재 병원의 대표 진료과(`categoryHint`)와 일치하는 표준 코드를 우선 매핑하고, 타 과 시술을 병행하는 경우에만 전체 `STANDARD_TREATMENTS`로 폴백하기 위함입니다.

**운영 한계**: 4개 플랫폼 파서는 공개 HTML의 `__NEXT_DATA__` 키 경로(`dehydratedState.queries`, `pageProps.data.hospital`)와 비인증 JSON 필드명(`salesEvents`, `salesProducts`, `star_avg`)에 의존합니다. 외부 플랫폼이 SSR 구조를 RSC 스트리밍으로 전환하거나 API 응답 필드를 변경하면 `parse_error` 비율이 상승하므로, 5장의 오프라인 픽스처와 주기적 라이브 검증으로 파서를 추적·갱신해야 합니다.

---

<a id="ch3-mv3-serialization-and-shadow-dom-adapter"></a>
## 3장. Chrome MV3 멀티 컨텍스트 쓰기 직렬화 · 네이버 지도 DOM 어댑터 · Shadow DOM 격리

### 3.1 문제 정의와 기저 런타임·시스템 원리

Chrome MV3 확장은 서로 격리된 세 종류의 실행 컨텍스트가 동시에 움직입니다. 네이버 지도 좌측 검색 목록(`#searchIframe`), 우측 병원 상세(`#entryIframe`), 그리고 툴바 팝업(`popup.html`)입니다. 이 세 컨텍스트는 모두 `chrome.storage.local`의 `recentHospitals`(최대 20건)와 `mediBridgeMultiComparisonCache`(최대 60건)를 읽고 수정한 뒤 배열 통째로 다시 쓰는 **read-modify-write** 패턴을 사용합니다. `chrome.storage.local`에는 RDBMS의 `SELECT ... FOR UPDATE`나 원자적 배열 upsert 트랜잭션이 없으므로, 두 컨텍스트가 동시에 `get`을 읽은 뒤 각각 `set`을 호출하면 나중에 끝난 쓰기가 먼저 기록된 병원을 덮어쓰는 **Lost Update** 경합이 발생합니다.

DOM 어댑터 계층에서는 네이버 지도의 두 가지 물리적 제약에 부딪힙니다. 첫째, 검색 목록(`#searchIframe`)과 상세 패널(`#entryIframe`)은 모두 `pcmap.place.naver.com` 도메인이지만 DOM 구조가 다르고, 특히 검색 목록의 파워링크 광고 행은 일반 진료과 배지(`.lHBM6`)를 생략하며, `/hospital/<id>/photo` 서브탭으로 직행하면 상세 DOM에서 주소(`.pz7wy`)와 진료과 요소가 사라지고 상단 고정 탭바(`.place_fixed_maintab`)가 삽입 카드를 가립니다. 둘째, 호스트 페이지가 `html { font-size: 10px }`처럼 루트 `rem` 스케일을 축소해 두면 일반 주입 DOM과 `rem` 단위 CSS가 함께 찌그러지며, 카드 클릭 이벤트가 네이버 지도 리스트 행으로 버블링되어 지도가 의도치 않게 이동합니다.

이 장의 메커니즘은 [키별 Promise 체인 직렬화 큐](../languages/js-ts.md#per-key-promise-serialization-mutex)와 [네이티브 DOM 이벤트 전파](../web/react-nextjs.md#native-dom-events-and-wai-aria), [DOM 렌더링 파이프라인](../web/react-nextjs.md#dom-rendering-pipeline-cls-inp) 원리에 기반합니다. 특히 단일 스레드 자바스크립트에서 `writeQueue = writeQueue.then(task, task)` 체인은 이전 작업의 성공·실패를 모두 기다린 뒤 다음 작업을 시작해 read-modify-write를 원자적으로 직렬화하며, `writeQueue = run.catch(() => undefined)`로 직전 작업의 거부(rejection)가 후속 큐를 영구 중단시키는 **체인 오염(Chain Poisoning)**을 차단합니다.

### 3.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**멀티 컨텍스트 쓰기 직렬화(`bridgeStorage.ts` + `historyGateway.ts`)**: Content Script와 Popup이 각자의 모듈 스코프에서 `enqueueWrite`를 호출하면 컨텍스트마다 별도의 `writeQueue`가 생겨 컨텍스트 간 경합을 막을 수 없습니다. 이를 막기 위해 `historyGateway.ts`는 모든 이력 변이(`view`, `click`, `remove`, `clear`, `attach`, `attach_comparison`)를 `MUTATE_HISTORY` 런타임 메시지로 Service Worker(`background.ts`) 단일 프로세스로 보내 한 줄의 `writeQueue`를 통과시킵니다(Service Worker 미응답 예외 시에만 로컬 폴백). 반대로 `VAT_INCLUDED_KEY`는 단일 불린 키이므로 경합 위험이 없어 드로어·카드가 `setVatIncluded`로 직접 쓰고 `subscribeVatIncluded`(`chrome.storage.onChanged`)로 즉시 동기화합니다.

```ts
// apps/extension/src/domain/bridgeStorage.ts:38-44
let writeQueue: Promise<unknown> = Promise.resolve();

function enqueueWrite<T>(task: () => Promise<T>): Promise<T> {
  const run = writeQueue.then(task, task);
  writeQueue = run.catch(() => undefined);
  return run;
}
```

**이중 iframe 구분, 광고 행 복구, `/photo` 서브탭 어댑터(`naverSearchListDom.ts`, `naverEntryDom.ts`)**:
1. `#entryIframe`과 `#searchIframe`이 동일 호스트(`pcmap.place.naver.com`)를 쓰므로 `extractHospitalFromEntryDocument`는 먼저 `#_pcmap_list_scroll_container` 또는 `/list` 경로 여부를 검사(`isSearchListDocument`)해 목록 프레임에 상세 카드가 잘못 마운트되는 일을 막습니다.
2. 검색 목록의 광고 행은 `.lHBM6` 배지가 없어도 `data-nlog-params`의 `"item_name":"hospital"` 또는 `/hospital/` 경로로 병원 컨텍스트를 판별하고(`.KJzzB .D1dXu`, `.wt0BA .D1dXu`) 병원명과 합쳐 진료과를 복원합니다(`resolveAdFallbackCategory`).
3. `/hospital/*/photo` 등 서브탭(`isSubTabEntryDocument`)에서는 `resolveSubTabAnchor`가 `.place_fixed_maintab` 바로 다음의 빈 스페이서 요소 뒤에 카드를 배치하고, `syncEntryBadge`는 `existingHost.previousElementSibling === place.anchorElement`로 중복 마운트를 피합니다. 또한 상세 DOM에 주소가 없으면 `og:description` 메타 태그(`extractMetaRegionFallback`)와 `background.ts`의 FIFO 지역 힌트 맵(`MAX_SEARCH_REGION_HINTS = 300`, 재등록 시 `delete` 후 `set`으로 LRU 갱신)으로 지역을 복구합니다.

```ts
// apps/extension/src/adapters/naverEntryDom.ts:50-72
function isSubTabEntryDocument(doc: Document): boolean {
  const pathname = doc.defaultView?.location?.pathname ?? '';
  return /^\/(?:hospital|place)\/[^/]+\/(?!home(?:\/|$))[^/]+/.test(pathname);
}

function resolveSubTabAnchor(doc: Document): HTMLElement | null {
  const maintab = doc.querySelector<HTMLElement>('.place_fixed_maintab');
  if (maintab) {
    let cursor = maintab.nextElementSibling;
    if (cursor?.tagName.toLowerCase() === 'medi-bridge-entry-card') {
      cursor = cursor.nextElementSibling;
    }
    if (
      cursor instanceof HTMLElement &&
      cursor.children.length === 0 &&
      !(cursor.textContent ?? '').trim()
    ) {
      return cursor;
    }
    return maintab;
  }
  return doc.querySelector<HTMLElement>('[role="tablist"]');
}
```

**Shadow DOM 캡슐화와 `https:` 메시지 URL 검증**: 모든 주입 컴포넌트(`medi-bridge-entry-card`, `medi-bridge-list-chip`, `medi-bridge-compare-drawer`)는 WXT `createShadowRootUi` (`cssInjectionMode: 'ui'`)로 마운트하며, `style.css` 상단 `:host { all: initial; display: block; }`로 호스트 상속 스타일을 초기화하고 모든 치수를 `px`로 고정해 `10px` 루트 `rem` 왜곡을 차단합니다. 드로어와 칩은 `isolateEvents: ['click', 'mousedown', 'mouseup', 'pointerdown', 'pointerup', ...]`로 호스트 지도 스크롤·선택 간섭을 막습니다. 또한 `background.ts`의 `isOpenPlatformTargetRequest`는 `value.targetUrl.startsWith('https://')`를 통과한 URL만 `browser.tabs.create`로 넘겨 `javascript:`나 비암호화 스킴 주입을 거부합니다.

```css
/* apps/extension/src/entrypoints/naver-place.content/style.css:5-8 */
:host {
  all: initial;
  display: block;
}
```

### 3.3 무의존성 표준 API 재구현과 불변식 실행 검증

다음 코드는 `enqueueWrite` FIFO 직렬화 큐(실패 격리 + Lost Update 방지), `MAX_SEARCH_REGION_HINTS = 300` LRU/FIFO 지역 힌트 맵, 네이버 지도 광고 행·서브탭 어댑터 판별, 그리고 `OPEN_PLATFORM_TARGET` `https://` 메시지 검증을 무의존성 TypeScript로 구현하고 검증합니다.

```ts
import assert from "node:assert/strict";

const MAX_RECENT_HOSPITALS = 20;
const MAX_SEARCH_REGION_HINTS = 300;

interface RecentRecord {
  readonly id: string;
  readonly name: string;
  readonly clicked: boolean;
}

class AsyncStorageMock {
  private readonly data = new Map<string, unknown>();

  async get(key: string): Promise<unknown> {
    await Promise.resolve();
    return this.data.get(key);
  }

  async set(key: string, value: unknown): Promise<void> {
    await Promise.resolve();
    this.data.set(key, value);
  }
}

class SerializedBridgeStorage {
  private readonly storage: AsyncStorageMock;
  private writeQueue: Promise<unknown> = Promise.resolve();

  constructor(storage: AsyncStorageMock) {
    this.storage = storage;
  }

  enqueueWrite<T>(task: () => Promise<T>): Promise<T> {
    const run = this.writeQueue.then(task, task);
    this.writeQueue = run.catch(() => undefined);
    return run;
  }

  upsertRecent(record: RecentRecord): Promise<readonly RecentRecord[]> {
    return this.enqueueWrite(async () => {
      const raw = await this.storage.get("recentHospitals");
      const current = Array.isArray(raw) ? (raw as RecentRecord[]) : [];
      const prev = current.find((item) => item.id === record.id);
      const merged: RecentRecord = {
        id: record.id,
        name: record.name,
        clicked: record.clicked || prev?.clicked === true,
      };
      const next = [merged, ...current.filter((item) => item.id !== record.id)].slice(
        0,
        MAX_RECENT_HOSPITALS,
      );
      await this.storage.set("recentHospitals", next);
      return next;
    });
  }
}

class SearchRegionHintRelay {
  private readonly hints = new Map<string, string>();
  private readonly maxEntries: number;

  constructor(maxEntries = MAX_SEARCH_REGION_HINTS) {
    this.maxEntries = maxEntries;
  }

  register(items: readonly { readonly name: string; readonly regionHint: string }[]): void {
    for (const item of items) {
      const key = item.name.toLowerCase().replace(/\s+/g, "");
      const region = item.regionHint.trim();
      if (!key || !region) continue;
      this.hints.delete(key);
      this.hints.set(key, region);
      while (this.hints.size > this.maxEntries) {
        const oldest = this.hints.keys().next().value;
        if (oldest === undefined) break;
        this.hints.delete(oldest);
      }
    }
  }

  resolve(name: string, directRegion: string): string {
    if (directRegion.trim()) return directRegion.trim();
    const key = name.toLowerCase().replace(/\s+/g, "");
    return this.hints.get(key) ?? "";
  }

  size(): number {
    return this.hints.size;
  }
}

function isSubTabEntryPath(pathname: string): boolean {
  return /^\/(?:hospital|place)\/[^/]+\/(?!home(?:\/|$))[^/]+/.test(pathname);
}

function isOpenPlatformTargetRequest(msg: unknown): msg is { type: "OPEN_PLATFORM_TARGET"; targetUrl: string } {
  if (typeof msg !== "object" || msg === null) return false;
  const rec = msg as Record<string, unknown>;
  return (
    rec.type === "OPEN_PLATFORM_TARGET" &&
    typeof rec.targetUrl === "string" &&
    rec.targetUrl.startsWith("https://")
  );
}

async function runTests(): Promise<void> {
  // 1. 큐 미사용 시 Lost Update 재현 vs enqueueWrite 사용 시 유실 0건 및 실패 격리
  const rawStorage = new AsyncStorageMock();
  const unsafeUpsert = async (id: string) => {
    const raw = (await rawStorage.get("unsafe")) as string[] | undefined;
    const list = raw ?? [];
    await rawStorage.set("unsafe", [...list, id]);
  };
  await Promise.all([unsafeUpsert("A"), unsafeUpsert("B")]);
  assert.equal(((await rawStorage.get("unsafe")) as string[]).length, 1);

  const safeStorage = new SerializedBridgeStorage(new AsyncStorageMock());
  const failingTask = safeStorage.enqueueWrite(async () => {
    throw new Error("transient failure");
  });
  await assert.rejects(failingTask, /transient failure/);

  await Promise.all([
    safeStorage.upsertRecent({ id: "A", name: "가나다의원", clicked: false }),
    safeStorage.upsertRecent({ id: "B", name: "라마바의원", clicked: true }),
  ]);
  const stored = (await safeStorage.upsertRecent({ id: "A", name: "가나다의원", clicked: false })) as RecentRecord[];
  assert.deepEqual(
    stored.map((r) => r.id),
    ["A", "B"],
  );

  // 2. MAX_RECENT_HOSPITALS = 20 상한 검증
  for (let i = 1; i <= 25; i += 1) {
    await safeStorage.upsertRecent({ id: `H${i}`, name: `병원${i}`, clicked: false });
  }
  const capped = await safeStorage.upsertRecent({ id: "H26", name: "병원26", clicked: false });
  assert.equal(capped.length, MAX_RECENT_HOSPITALS);
  assert.equal(capped[0]?.id, "H26");

  // 3. MAX_SEARCH_REGION_HINTS = 300 LRU 축출 및 /photo 릴레이 검증
  const relay = new SearchRegionHintRelay(300);
  for (let i = 1; i <= 300; i += 1) {
    relay.register([{ name: `의원${i}`, regionHint: "서울 강남구" }]);
  }
  relay.register([{ name: "의원1", regionHint: "서울 강남구" }]); // 의원1 최근 사용으로 갱신
  relay.register([{ name: "의원301", regionHint: "경기 성남시" }]); // 가장 오래된 의원2 축출
  assert.equal(relay.size(), 300);
  assert.equal(relay.resolve("의원1", ""), "서울 강남구");
  assert.equal(relay.resolve("의원2", ""), "");
  assert.equal(relay.resolve("의원301", ""), "경기 성남시");

  // 4. 서브탭 경로 판별 및 https:// URL 메시지 검증
  assert.equal(isSubTabEntryPath("/hospital/20139861/photo"), true);
  assert.equal(isSubTabEntryPath("/hospital/20139861/home"), false);
  assert.equal(
    isOpenPlatformTargetRequest({ type: "OPEN_PLATFORM_TARGET", targetUrl: "https://unni.app/events/1" }),
    true,
  );
  assert.equal(
    isOpenPlatformTargetRequest({ type: "OPEN_PLATFORM_TARGET", targetUrl: "javascript:alert(1)" }),
    false,
  );
  assert.equal(
    isOpenPlatformTargetRequest({ type: "OPEN_PLATFORM_TARGET", targetUrl: "http://unni.app/events/1" }),
    false,
  );
}

await runTests();
```

### 3.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> * **Q. `navigator.locks` 대신 모듈 레벨 Promise 체인 `enqueueWrite`를 선택한 이유는 무엇입니까?**
>   **A.** `MUTATE_HISTORY`로 모든 이력 쓰기를 Service Worker 단일 프로세스로 모으면 별도 Web Locks API나 JSDOM 모킹 없이도 단일 스레드 이벤트 루프 안에서 직렬 실행과 실패 복구(`run.catch(() => undefined)`)를 결정론적으로 단위 테스트(`vi.mock`)할 수 있기 때문입니다.
> * **Q. Content Script가 `document`에 직접 스타일 태그를 넣지 않고 WXT `createShadowRootUi`와 `px` 단위를 고집한 이유는 무엇입니까?**
>   **A.** 네이버 지도 호스트 페이지의 CSS 리셋·`z-index`·`html font-size`(`10px` 등 `rem` 축소)가 확장 카드의 글자 크기와 여백을 무너뜨리기 때문입니다. `:host { all: initial; }`로 캐스케이드를 끊고 모든 치수를 `px`로 고정해야 지도 화면 배율과 무관하게 일정한 Bento 카드 높이를 유지합니다.
> * **Q. 사용자가 `/hospital/<id>/photo` 주소를 새 탭에 직접 붙여 넣으면 지역 힌트 릴레이가 비어 있지 않습니까?**
>   **A.** 맞습니다. 목록을 거치지 않고 `/photo` URL로 직행하면 `searchRegionHints`에 값이 없으므로, `og:description` 메타 태그 폴백까지 비어 있을 때는 2장의 `bestNameScore >= 90` 가드가 동작해 90점 이상 완전/접미 제거 일치 상호만 매칭하고 80점 분점 매칭과 부정 캐시 저장은 건너뜁니다.

**운영 한계**: `naverSearchListDom.ts`와 `naverEntryDom.ts`는 네이버 지도의 난독화 CSS 클래스(`.WmLT9 .PbnXW`, `.KJzzB .D1dXu`, `.place_fixed_maintab`)에 의존하므로 네이버 지도 마크업 개편 시 폴백 셀렉터 배열을 함께 갱신해야 합니다. 또한 `searchRegionHints`는 Service Worker 메모리 맵이므로 브라우저가 유휴 SW를 내리면 초기화되며, 사용자가 목록을 새로고침하거나 스크롤할 때 `MutationObserver`가 다시 채웁니다.

---

<a id="ch4-static-web-cf-workers-and-zip-bundle"></a>
## 4장. 정적 쇼케이스 웹 · Cloudflare Workers 엣지 가드 · 체험 ZIP 번들 파이프라인

### 4.1 문제 정의와 기저 런타임·시스템 원리

`apps/web`은 사용자가 Chrome 웹 스토어 심사 전후로 확장의 실제 동작 화면을 확인하고(`/`), 부가세 10% 포함 여부에 따른 순위 역전을 직접 계산해 보며(`/vat`), 최소 권한·로컬 저장 정책을 검증하고(`/privacy`), 체험용 확장 ZIP(`/downloads/medi-bridge-chrome-mv3.zip`)을 내려받는 공식 안내 웹입니다. 이 웹을 서버리스 비용 `` `$0` ``의 Cloudflare Workers Static Assets에 올릴 때 세 가지 경계 문제가 발생합니다.

1. **RSC 프리페치 404 루프([SSR vs RSC Flight 직렬화 경계](../web/react-nextjs.md#ssr-vs-rsc-flight-serialization-boundary))**: Next.js App Router는 내부 `<Link>` 호버/노출 시 `RSC: 1` 헤더를 붙여 Flight 페이로드(`?_rsc=...`)를 프리페치합니다. 정적 에셋 서버에 `.rsc` 파일 대신 HTML만 존재하면 `RSC: 1` 요청이 일반 HTML `200 OK`를 응답받고, 클라이언트 라우터가 이를 유효한 RSC 페이로드로 오해해 내비게이션이 깨집니다.
2. **정적 호스트에서의 영구 리다이렉트 누락**: `next.config.ts`에 정의한 `redirects()`(`/intro` → `/`)는 Node.js 기반 `next start`에서는 실행되지만, 정적 HTML만 서빙하는 Cloudflare Workers Assets 바인딩에서는 자동으로 실행되지 않습니다.
3. **체험 패키지 ZIP 동기화**: GitHub Releases가 비어 있거나 스토어 URL(`NEXT_PUBLIC_CHROME_STORE_URL`)이 아직 미설정인 상태에서도 안내 웹의 설치 버튼이 즉시 유효한 Chrome MV3 ZIP을 제공해야 합니다.

### 4.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**`.cf-dist` 정적 번들 조립(`build-cf-bundle.mjs`)**: `apps/web`은 `next build` 후 `.next/server/app/{index,vat,privacy,_not-found}.html`과 `.next/static`, `public/`을 `.cf-dist`로 복사하고, `apps/extension/output/*-chrome.zip`을 `.cf-dist/downloads/medi-bridge-chrome-mv3.zip`으로 동봉합니다. Next.js `<Image>` 컴포넌트의 서버 이미지 최적화는 정적 환경에서 동작하지 않으므로 `next.config.ts`에 `images: { unoptimized: true }`를 명시했습니다.

**Cloudflare Workers 엣지 가드(`worker.ts` + `wrangler.jsonc`)**: `wrangler.jsonc`의 `run_worker_first`에 `["/", "/intro", "/intro/*", "/vat", "/vat/*", "/privacy", "/privacy/*"]`를 등록해 HTML 라우트 요청만 Worker가 선점하고 정적 이미지·JS 청크(`/_next/static/*`)는 Worker 과금 없이 Assets 레이어가 직접 서빙하게 했습니다. Worker는 `RSC: 1` 헤더에 `404`를 반환해 프리페치를 안전하게 일반 `<a>` 내비게이션으로 폴백시키고([상세 조회와 HTTP 404](../practice/ts/06-ssr-cache-and-seo.md#ch4-detail-routes-and-http-404)), `/intro` 및 `/intro/` 요청은 `301` 영구 리다이렉트로 `/`에 보냅니다.

```ts
// apps/web/cloudflare/worker.ts:1-24
interface StaticAssetsBinding {
  fetch(request: Request): Promise<Response>;
}

export interface WorkerEnv {
  readonly ASSETS: StaticAssetsBinding;
}

const worker = {
  async fetch(request: Request, env: WorkerEnv): Promise<Response> {
    if (request.headers.get('RSC') === '1') {
      return new Response('Not Found', { status: 404 });
    }

    const url = new URL(request.url);
    if (url.pathname === '/intro' || url.pathname === '/intro/') {
      return Response.redirect(new URL('/', url.origin).toString(), 301);
    }

    return env.ASSETS.fetch(request);
  },
};

export default worker;
```

**기각한 대안과 트레이드오프**:

| 설계 선택 | 기각한 대안 | 선택 이유 및 수용한 한계 |
| :--- | :--- | :--- |
| `next build` + `build-cf-bundle.mjs` + `worker.ts` | `@opennextjs/cloudflare` 풀스택 Worker 어댑터 | DB나 서버 API가 없는 3개 정적 라우트에 OpenNext 런타임 번들을 얹을 필요가 없습니다. 향후 동적 API 라우트를 추가할 때 어댑터 도입으로 전환하면 됩니다. |
| 일반 `<a href>` 내비게이션 + Worker `RSC: 1` → `404` 방어 | Next.js `<Link>` 유지 및 `.rsc` 사이드카 생성 | Layout/SiteHeader/Footer가 모두 표준 `<a>` 태그를 쓰므로 클라이언트 라우터 의존을 줄였고, 외부 크롤러나 프리페치 요청으로 `RSC: 1`이 유입돼도 `404`로 HTML 200 오응답을 막습니다. |
| 빌드 산출물 ZIP을 `.cf-dist/downloads/`에 동봉 | GitHub Releases 외부 링크 의존 | 외부 Releases 누락으로 인한 다운로드 404를 방지하고 `web.spec.ts`에서 HTTP 200과 `PK` 시그니처를 매 PR마다 검증할 수 있습니다. |

CI 파이프라인(`.github/workflows/ci.yml`)은 `pnpm build && pnpm zip:ext` 후 `apps/web/public/downloads/medi-bridge-chrome-mv3.zip`에 ZIP을 복사해 로컬 `next start` 기반 `web.spec.ts`와 Cloudflare `.cf-dist` 양쪽에서 동일한 ZIP 파일이 서빙되게 보장하며, `manifest.json`에 `localhost`나 `workers.dev` 권한이 섞이지 않았는지 정적 게이트로 검사합니다.

### 4.3 무의존성 표준 API 재구현과 불변식 실행 검증

다음 코드는 Cloudflare Worker 엣지 가드(`RSC: 1` 404 + `/intro` 301), ZIP 바이너리 매직바이트(`PK\x03\x04`) 검증, 그리고 `manifest.json` 최소 권한 검증(7개 허용 HTTPS 호스트 외 금지)을 표준 API만으로 재구현하고 실행 검증합니다.

```ts
import assert from "node:assert/strict";

interface AssetsBinding {
  fetch(request: Request): Promise<Response>;
}

async function handleWorkerFetch(
  request: Request,
  assets: AssetsBinding,
): Promise<Response> {
  if (request.headers.get("RSC") === "1") {
    return new Response("Not Found", { status: 404 });
  }
  const url = new URL(request.url);
  if (url.pathname === "/intro" || url.pathname === "/intro/") {
    return Response.redirect(new URL("/", url.origin).toString(), 301);
  }
  return assets.fetch(request);
}

function isValidZipArchive(bytes: Uint8Array, minBytes = 10_000): boolean {
  if (bytes.byteLength < minBytes) return false;
  // ZIP Local File Header Magic: 0x50 ('P'), 0x4b ('K'), 0x03, 0x04
  return bytes[0] === 0x50 && bytes[1] === 0x4b && bytes[2] === 0x03 && bytes[3] === 0x04;
}

const ALLOWED_HOST_PERMISSIONS = new Set([
  "https://map.naver.com/*",
  "https://pcmap.place.naver.com/*",
  "https://www.modoodoc.com/*",
  "https://unni.app/*",
  "https://www.gangnamunni.com/*",
  "https://api.yeoshin.co.kr/*",
  "https://web-api.babitalk.com/*",
]);

function validateManifestPermissions(manifest: {
  readonly permissions: readonly string[];
  readonly host_permissions: readonly string[];
}): { readonly ok: boolean; readonly reason?: string } {
  if (manifest.permissions.length !== 1 || manifest.permissions[0] !== "storage") {
    return { ok: false, reason: "permissions must be strictly ['storage']" };
  }
  if (manifest.host_permissions.length !== ALLOWED_HOST_PERMISSIONS.size) {
    return { ok: false, reason: "unexpected host_permissions count" };
  }
  for (const host of manifest.host_permissions) {
    if (/localhost|workers\.dev|<all_urls>/i.test(host) || !ALLOWED_HOST_PERMISSIONS.has(host)) {
      return { ok: false, reason: `forbidden host permission: ${host}` };
    }
  }
  return { ok: true };
}

async function runTests(): Promise<void> {
  let assetsFetchCount = 0;
  const mockAssets: AssetsBinding = {
    async fetch(req) {
      assetsFetchCount += 1;
      return new Response(`asset:${new URL(req.url).pathname}`, { status: 200 });
    },
  };

  // 1. RSC: 1 헤더는 ASSETS를 거치지 않고 404 반환
  const rscRes = await handleWorkerFetch(
    new Request("https://medi-bridge.seungwoo7050.workers.dev/vat?_rsc=1", {
      headers: { RSC: "1" },
    }),
    mockAssets,
  );
  assert.equal(rscRes.status, 404);
  assert.equal(assetsFetchCount, 0);

  // 2. /intro 및 /intro/ 는 301 영구 리다이렉트
  for (const path of ["/intro", "/intro/"]) {
    const introRes = await handleWorkerFetch(
      new Request(`https://medi-bridge.seungwoo7050.workers.dev${path}`),
      mockAssets,
    );
    assert.equal(introRes.status, 301);
    assert.equal(introRes.headers.get("Location"), "https://medi-bridge.seungwoo7050.workers.dev/");
  }
  assert.equal(assetsFetchCount, 0);

  // 3. 정적 라우트 /, /vat, /privacy 는 ASSETS 위임
  for (const path of ["/", "/vat", "/privacy"]) {
    const okRes = await handleWorkerFetch(
      new Request(`https://medi-bridge.seungwoo7050.workers.dev${path}`),
      mockAssets,
    );
    assert.equal(okRes.status, 200);
    assert.equal(await okRes.text(), `asset:${path}`);
  }
  assert.equal(assetsFetchCount, 3);

  // 4. ZIP PK 매직바이트 검증 (HTML 오류 페이지 오배포 거부)
  const validZip = new Uint8Array(10_500);
  validZip.set([0x50, 0x4b, 0x03, 0x04], 0);
  assert.equal(isValidZipArchive(validZip), true);

  const htmlFallback = new TextEncoder().encode("<!doctype html><html>404</html>".repeat(500));
  assert.equal(isValidZipArchive(htmlFallback), false);

  // 5. 매니페스트 7-호스트 최소 권한 검증
  assert.deepEqual(
    validateManifestPermissions({
      permissions: ["storage"],
      host_permissions: [...ALLOWED_HOST_PERMISSIONS],
    }),
    { ok: true },
  );
  assert.equal(
    validateManifestPermissions({
      permissions: ["storage"],
      host_permissions: [...ALLOWED_HOST_PERMISSIONS].slice(0, 6).concat(["https://*.workers.dev/*"]),
    }).ok,
    false,
  );
}

await runTests();
```

### 4.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> * **Q. `next.config.ts`에 `output: 'export'` 대신 `build-cf-bundle.mjs`로 `.next/server/app/*.html`을 복사한 이유는 무엇입니까?**
>   **A.** `next.config.ts`의 `redirects()`를 로컬 `next start` 기반 `web.spec.ts`에서 그대로 검증하면서도, Cloudflare Workers 배포 시에는 `build-cf-bundle.mjs`가 생성된 HTML과 `_next/static`, 그리고 확장 빌드 산출물(`apps/extension/output/*-chrome.zip`)까지 단일 `.cf-dist` 번들로 합쳐 일관되게 서빙하기 위함입니다.
> * **Q. `wrangler.jsonc`에서 `run_worker_first`를 전체 경로가 아닌 HTML 라우트 7개 패턴으로 제한한 이유는 무엇입니까?**
>   **A.** 이미지(`/screenshots/*.png`), JS 청크(`/_next/static/*`), 확장 ZIP(`/downloads/*.zip`) 같은 정적 에셋은 `RSC: 1` 가드나 `/intro` 리다이렉트 대상이 아니므로 Worker 스크립트를 거치지 않고 Cloudflare Static Assets 레이어에서 즉시 응답하도록 비용과 지연을 절약하기 위함입니다.
> * **Q. Chrome Web Store 등록이 완료되면 웹 코드는 어떻게 전환됩니까?**
>   **A.** `siteConfig.ts`가 `NEXT_PUBLIC_CHROME_STORE_URL` 환경 변수 존재 여부(`HAS_CHROME_STORE_URL`)를 빌드 타임에 읽어, 값이 설정되면 체험 ZIP 안내 대신 Chrome 웹 스토어 직행 링크를 렌더링하도록 분기가 이미 준비되어 있습니다.

**운영 한계**: `apps/web`은 정적 자산으로 배포되므로 `NEXT_PUBLIC_CHROME_STORE_URL`이나 `NEXT_PUBLIC_SITE_URL` 변경 시 재빌드가 필요합니다. 또한 `ExtensionLanding.tsx`에 포함된 실화면 캡처 4종(`hero-drawer-closeup.png`, `naver-drawer.png`, `showcase-detail-panel.png`, `showcase-popup.png`)은 정적 에셋이므로 확장 UI 개편 시 수동 재촬영과 커밋 갱신이 동반되어야 합니다.

---

<a id="ch5-fixture-regression-and-e2e-harness"></a>
## 5장. 플랫폼 파서 픽스처 회귀 검증과 워커 모킹 기반 E2E 통합 하네스

### 5.1 문제 정의와 기저 런타임·시스템 원리

브라우저 확장 프로그램과 외부 파서 통합 프로젝트의 테스트는 두 가지 상충된 요구를 동시에 만족해야 합니다.
1. **외부 HTML/API 스키마 회귀 감지**: 4개 플랫폼 파서와 도메인 로직이 실제 플랫폼 응답 형태(`__NEXT_DATA__`, JSON 배열 조인, VAT 표기, 지역 누락) 변화와 경계 조건을 빠르고 결정론적으로 검증해야 합니다.
2. **실브라우저(MV3) 전체 흐름 검증**: 헤드리스 Chromium CI 러너에서 `map.naver.com/p/search`를 직접 열면 데이터센터 IP 차단이나 빈 검색 결과 때문에 테스트가 비결정적으로 실패합니다. 게다가 Playwright의 페이지 레벨 `page.route`나 `context.route`는 페이지와 iframe 요청은 가로채지만, **MV3 Background Service Worker 내부에서 호출하는 `globalThis.fetch`는 가로채지 못하는(우회하는)** 런타임 한계가 있습니다.

이 문제를 풀기 위해 검증 피라미드를 **정적·단위 픽스처 계층(`pnpm verify`)**과 **2계층 결정론적 모킹 E2E 계층(`pnpm test:e2e`)**으로 분리했습니다. `packages/parsers/__fixtures__/`의 7종 오프라인 스냅샷으로 파서 계약을 고정하고, `apps/extension/e2e/extension.spec.ts`에서는 `context.route`로 네이버 지도 이중 `iframe` HTML을 주입하는 동시에 `bgWorker.evaluate()`로 Service Worker 컨텍스트의 `globalThis.fetch`를 직접 래핑·계측(`__fetchQueries`)해 6단계 사용자 시나리오를 외부 네트워크 의존성 없이 실행합니다.

### 5.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**정적 검증과 단위 테스트 피라미드(`pnpm verify`)**:
- `turbo run typecheck`: 5개 워크스페이스(`shared`, `parsers`, `ui`, `extension`, `web`) TypeScript 5.8 엄격 검사.
- `biome check .`: `noExplicitAny: "error"`, `noUnusedVariables: "error"`, `noUnusedImports: "error"` 정적 게이트.
- Vitest 단위 테스트: `packages/ui/tests/tokens.test.ts`, `packages/shared/tests/shared.test.ts`, `packages/parsers/tests/parsers.test.ts`, `apps/extension/tests/{bridgeStorage,medicalCategory,modoodocSearchParser,modoodocUrl,naverEntryDom,naverSearchListDom}.test.ts`, `apps/web/tests/web.test.ts`.

**Service Worker `fetch` 모킹 기반 6단계 Extension E2E(`extension.spec.ts`)**:
Playwright의 `chromium.launchPersistentContext`로 `apps/extension/output/chrome-mv3`를 실제 로드한 뒤, `context.serviceWorkers()`로 Background Service Worker 핸들을 얻어 `bgWorker.evaluate` 안에서 `globalThis.fetch`를 교체합니다.

```ts
// apps/extension/e2e/extension.spec.ts:494-515 (핵심 인터셉터 발췌)
    // MV3 서비스 워커의 fetch는 Playwright context.route를 우회하므로 워커 내부에서 결정론적으로 모킹·계측
    await bgWorker.evaluate((fx) => {
      const g = globalThis as typeof globalThis & { __fetchQueries?: string[] };
      g.__fetchQueries = [];
      const origFetch = globalThis.fetch.bind(globalThis);
      globalThis.fetch = async (
        input: RequestInfo | URL,
        init?: RequestInit,
      ): Promise<Response> => {
        const url =
          typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url;

        if (url.includes('www.modoodoc.com/hospitals/query-search')) {
          g.__fetchQueries?.push(url);
          const body = url.includes(encodeURIComponent('톡스앤필'))
            ? fx.modoodocToksHtml
            : fx.modoodocDramaHtml;
          return new Response(body, {
            status: 200,
            headers: { 'Content-Type': 'text/html; charset=utf-8' },
          });
        }
        // ... unni.app, api.yeoshin.co.kr, web-api.babitalk.com 모킹 ...
        return origFetch(input, init);
      };
    }, fixtures);
```

6단계 검증 흐름은 (1) 검색 목록 칩 2개 마운트(광고 행 `드라마치과병원` 포함, 동물병원·카페 제외, `↗` 미포함, `__fetchQueries` `0건`), (2) `가격 비교` 클릭 시 새 탭 없이 드로어 열림 + VAT ON/OFF 순위 역전(`모두닥 2,090,000원` ↔ `강남언니 1,950,000원`), (3) 강남언니 오퍼 클릭 시 `https://unni.app/events/73535` 새 탭 오픈 + 목록 칩 `is-visited` 및 `최저 2,090,000원` 반영, (4) 피부과 `톡스앤필의원 강남본점` 클릭 시 바비톡 포함 4개 플랫폼 최저가 정렬, (5) `#entryIframe`을 `/hospital/20139861/photo`로 전환했을 때 릴레이된 지역 힌트로 5행 + 전체 7행 펼치기 검증, (6) `popup.html`에서 최근 병원 기록과 `bridgeEnabled` OFF/ON 실시간 토글 동기화 검증으로 구성됩니다.

**Web 쇼케이스 및 ZIP 통합 검증(`web.spec.ts`)**: `web.spec.ts`는 `next start -p 3107` 서버를 띄워 메인 실화면 캡처 4종(`complete && naturalWidth > 0`), `/downloads/medi-bridge-chrome-mv3.zip`의 HTTP 200 · `> 10_000` bytes · `PK` 매직바이트, 내부 구현 용어가 소비자 카피에 새어 나가지 않았는지 확인하는 `FORBIDDEN_LANDING_TERMS` 0건 검사, 3개 뷰포트(`1440×900`, `768×1024`, `390×844`) 가로 오버플로 0건, `/vat` 스위치 순위 전환, `/privacy` 7-호스트 고지, `/intro` → `/` 리다이렉트를 한 번에 검증합니다.

### 5.3 무의존성 표준 API 재구현과 불변식 실행 검증

다음 코드는 워커 `fetch` 인터셉터와 6단계 Extension 통합 검증 하네스의 상태 전이(0-네트워크 목록 마운트 → 드로어 수집 및 VAT 토글 → `/photo` 지역 힌트 릴레이 → Popup ON/OFF 동기화) 및 웹 랜딩 카피·ZIP 게이트를 표준 TypeScript로 재현하고 실행 검증합니다.

```ts
import assert from "node:assert/strict";

interface HarnessOffer {
  readonly platform: "modoodoc" | "gangnamunni" | "yeoshin" | "babitalk";
  readonly price: number;
  readonly vatIncluded: boolean;
}

class WorkerFetchInterceptorHarness {
  readonly fetchQueries: string[] = [];
  private readonly regionHints = new Map<string, string>();
  private readonly visited = new Set<string>();
  private bridgeEnabled = true;

  mockFetch(url: string): readonly HarnessOffer[] {
    this.fetchQueries.push(url);
    if (url.includes("modoodoc")) return [{ platform: "modoodoc", price: 2_090_000, vatIncluded: true }];
    if (url.includes("unni")) return [{ platform: "gangnamunni", price: 1_950_000, vatIncluded: false }];
    if (url.includes("yeoshin")) return [{ platform: "yeoshin", price: 2_500_000, vatIncluded: true }];
    return [{ platform: "babitalk", price: 120_000, vatIncluded: true }];
  }

  mountSearchList(items: readonly { name: string; category: string; regionHint: string; isHospitalAd?: boolean }[]): string[] {
    if (!this.bridgeEnabled) return [];
    const mounted: string[] = [];
    for (const item of items) {
      const isMedical =
        (item.category.includes("치과") || item.category.includes("피부과") || item.isHospitalAd === true) &&
        !item.category.includes("동물병원") &&
        !item.category.includes("카페");
      if (!isMedical) continue;
      mounted.push(item.name);
      if (item.regionHint) this.regionHints.set(item.name, item.regionHint);
    }
    return mounted;
  }

  openDrawerAndRank(hospitalName: string, includeVat: boolean): readonly { platform: string; effective: number }[] {
    const offers = [
      ...this.mockFetch(`https://www.modoodoc.com/hospitals/query-search?q=${hospitalName}`),
      ...this.mockFetch(`https://unni.app/search?q=${hospitalName}`),
    ];
    return offers
      .map((o) => ({
        platform: o.platform,
        effective: includeVat && !o.vatIncluded ? Math.round(o.price * 1.1) : o.price,
      }))
      .sort((a, b) => a.effective - b.effective);
  }

  openPhotoSubTab(hospitalName: string): { matchedRegion: string; offerCount: number } {
    const matchedRegion = this.regionHints.get(hospitalName) ?? "";
    assert.ok(matchedRegion.length > 0, "/photo 서브탭은 목록에서 릴레이된 지역 힌트를 사용해야 함");
    const offers = this.mockFetch(`https://www.modoodoc.com/hospitals/query-search?q=${matchedRegion} ${hospitalName}`);
    this.visited.add(hospitalName);
    return { matchedRegion, offerCount: offers.length };
  }

  toggleExtension(enabled: boolean): void {
    this.bridgeEnabled = enabled;
  }
}

const FORBIDDEN_LANDING_TERMS = [
  "드라마치과병원",
  "내장 좌표 핀 뷰어",
  "심평원 대조",
  "목록 프레임",
  "seungwoo7050",
] as const;

function auditLandingCopy(htmlText: string): readonly string[] {
  return FORBIDDEN_LANDING_TERMS.filter((term) => htmlText.includes(term));
}

// 6단계 통합 검증 시뮬레이션
const harness = new WorkerFetchInterceptorHarness();

// Step 1: 검색 목록 마운트 시 광고 행 포함 2건만 칩 장착 & 외부 fetch 0건
const mounted = harness.mountSearchList([
  { name: "드라마치과병원", category: "", regionHint: "경기 성남시", isHospitalAd: true },
  { name: "톡스앤필의원 강남본점", category: "피부과", regionHint: "서울 서초구" },
  { name: "24시센트럴동물병원", category: "동물병원", regionHint: "서울 강남구" },
  { name: "스타벅스 강남역점", category: "카페,디저트", regionHint: "서울 서초구" },
]);
assert.deepEqual(mounted, ["드라마치과병원", "톡스앤필의원 강남본점"]);
assert.equal(harness.fetchQueries.length, 0);

// Step 2: 드로어 오픈 + VAT ON/OFF 순위 역전 검증
const vatOn = harness.openDrawerAndRank("드라마치과병원", true);
assert.equal(vatOn[0]?.platform, "modoodoc");
assert.equal(vatOn[0]?.effective, 2_090_000);
assert.equal(vatOn[1]?.platform, "gangnamunni");
assert.equal(vatOn[1]?.effective, 2_145_000);

const vatOff = harness.openDrawerAndRank("드라마치과병원", false);
assert.equal(vatOff[0]?.platform, "gangnamunni");
assert.equal(vatOff[0]?.effective, 1_950_000);

// Step 5: /photo 서브탭 진입 시 릴레이된 지역 힌트 조회
const photoResult = harness.openPhotoSubTab("드라마치과병원");
assert.equal(photoResult.matchedRegion, "경기 성남시");
assert.equal(harness.fetchQueries.at(-1)?.includes("경기 성남시"), true);

// Step 6: Popup OFF/ON 토글 시 마운트 제어
harness.toggleExtension(false);
assert.deepEqual(harness.mountSearchList([{ name: "드라마치과병원", category: "치과", regionHint: "경기 성남시" }]), []);
harness.toggleExtension(true);
assert.equal(harness.mountSearchList([{ name: "드라마치과병원", category: "치과", regionHint: "경기 성남시" }]).length, 1);

// Web 금지어 게이트 검증
assert.deepEqual(auditLandingCopy("<h1>이 병원 시술비, 앱마다 왜 다를까요?</h1>"), []);
assert.deepEqual(auditLandingCopy("<p>심평원 대조 기능 안내</p>"), ["심평원 대조"]);
```

### 5.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> * **Q. 왜 `extension.spec.ts`에서 Playwright의 `context.route`만으로 외부 플랫폼 응답을 모킹하지 않고 `bgWorker.evaluate`로 `globalThis.fetch`를 래핑했습니까?**
>   **A.** Playwright의 `context.route`는 브라우저 페이지와 iframe의 네트워크 요청은 가로채지만, Manifest V3 Background Service Worker 내부에서 직접 호출하는 `fetch`는 기본적으로 라우트 핸들러를 우회할 수 있기 때문입니다. 워커 컨텍스트의 `globalThis.fetch`를 직접 감싸야 외부 요청 0건 단언과 4-플랫폼 응답 주입이 결정론적으로 동작합니다.
> * **Q. `web.spec.ts`에 `FORBIDDEN_LANDING_TERMS` 검증을 코드로 박아 둔 이유는 무엇입니까?**
>   **A.** 아키텍처 내부 구현 용어(`목록 프레임`, `미등록 캐시`, `앞글자 접두 일치`)나 특정 예시 병원명(`드라마치과병원`)이 일반 소비자용 랜딩 페이지 문구에 섞여 가독성을 해치는 회귀를 CI 단계에서 자동으로 막기 위함입니다.
> * **Q. 오프라인 픽스처 E2E가 통과하더라도 실제 외부 사이트 개편을 놓칠 위험은 어떻게 보완합니까?**
>   **A.** 픽스처 단위 테스트와 워커 모킹 E2E는 코드 회귀(정렬, VAT 계산, DOM 어댑터, 쓰기 큐, 릴레이)를 담당하고, 실제 네이버 지도·4개 플랫폼의 라이브 스키마 변동은 로컬 Chromium 실브라우저 점검과 `parse_error` 분기 감지로 분리해 추적합니다.

**운영 한계**: `extension.spec.ts`의 6단계 E2E와 `parsers.test.ts`는 모두 스냅샷/픽스처 기반 검증이므로, 외부 의료 플랫폼이 로그인 인증이나 CAPTCHA, 혹은 SSR 구조 변경을 도입하는 시점에는 오프라인 E2E만으로 즉시 탐지되지 않으며 수동/별도 라이브 프로빙을 통해 픽스처와 파서를 갱신해야 합니다.

---

<a id="appendix-subsystem-cheatsheet"></a>
## 부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표

| 서브시스템 | 핵심 불변식 | 대표 장애 조건 | 설계 선택 및 대안 대비 이유 | 주요 구현 위치 |
| :--- | :--- | :--- | :--- | :--- |
| **온디맨드 수집 오케스트레이터** | 목록 진입 외부 요청 `0건`, Single-Flight 키(`병원::지역::카테고리`), `!hadAnyError`일 때만 캐시 저장 | 목록 자동 배치 크롤링 시 IP 차단, 부분 타임아웃 결과의 24h 캐시 고착 | `Promise.allSettled` + `AbortSignal.timeout(5000)` + `24h/30m` 차등 TTL (부분 성공 즉시 노출, 오염 방지) | `apps/extension/src/entrypoints/background.ts` |
| **진료과 분기 · 외부 폴백** | 피부/성형 `4곳`, 안/치과 `3곳`, 정형/기타 `모두닥 1곳`, 비대상 업종(`동물병원`, `카페`) 차단 | 미지원 진료과·비인증 플랫폼(굿닥) 무리한 파싱 시 `parse_error` 폭발 | `resolveTargetPlatformsForDepartment` + `buildExternalPlatformLinks` 검색 딥링크 폴백 | `packages/shared/src/hospitalMatcher.ts` |
| **4-플랫폼 파서 정규화** | 모든 파서 `found \| not_found \| parse_error` 판별 유니온 반환, `unknown` 타입 가드 | 강남언니 검색 목록 주소 부재, 여신티켓 타 통화/비노출 이벤트 혼입, 바비톡 `hid` 불일치 | 강남언니 상위 2후보 상세 HTML 교차 검증, 여신 `salesEvents`+`salesProducts` KRW 조인 | `packages/parsers/src/*.ts` |
| **상호·행정구역·좌표 매칭** | 시/도·시/군/구 불일치 `null`, `2,000m` 초과 탈락, 빈 지역 `bestNameScore < 90` 차단 | `강남하늘`↔`하늘` 접두지역 오매칭, `/photo` 직행 시 타 시/도 분점 매칭 | 전위 일치(`startsWith` 80점) 제한 + 빈 지역 90점 이상 강제 + `ykiho` 1000점 우선 | `packages/shared/src/hospitalMatcher.ts` |
| **VAT 10% · `0원` · 별점 정규화** | `vatIncluded=false` 시 `× 1.1` 반올림, `0원` 오퍼 후순위(`isLowest=false`), 바비톡 5점 `× 2` 환산 | 부가세 별도 미끼가나 무료 상담(`0원`)이 최저가 1위를 차지, 드로어/웹 계산기 순위 불일치 | `@medi-bridge/shared` 단일 순수 함수(`rankOffersByEffectivePrice`) 전 앱 공유 | `packages/shared/src/vatNormalizer.ts` |
| **MV3 스토리지 직렬화 큐** | 모든 이력 변이 `MUTATE_HISTORY` → SW `enqueueWrite` FIFO 큐 직렬화, 실패 격리 | `#searchIframe`·`#entryIframe`·`PopupApp` 동시 `get/set` 시 Lost Update 및 큐 체인 중단 | Promise 체인 직렬화 + `run.catch(() => undefined)` 격리 (`MAX_RECENT_HOSPITALS = 20`) | `apps/extension/src/domain/bridgeStorage.ts`, `historyGateway.ts` |
| **네이버 지도 DOM · Shadow UI** | 광고 행(`.KJzzB .D1dXu`) 복구, `/photo` 스페이서 앵커, `:host { all: initial }` + `px` 고정 치수 | 호스트 `10px` 루트 폰트 `rem` 왜곡, `/photo` 고정 탭바 클리핑, 지도 클릭 버블링 | `createShadowRootUi` + `isolateEvents` + `MAX_SEARCH_REGION_HINTS = 300` 릴레이 + `https://` 검증 | `apps/extension/src/adapters/*.ts`, `naver-place.content/*` |
| **정적 웹 · Cloudflare Workers** | `RSC: 1` → `404`, `/intro` → `301 → /`, ZIP `PK` 매직바이트 동봉, 7-호스트 최소 권한 | 정적 에셋 서버의 `RSC: 1` 200 HTML 오응답, `/intro` 404, 릴리즈 ZIP 누락 | `build-cf-bundle.mjs` `.cf-dist` 통합 + `worker.ts` `run_worker_first` 최소 라우트 가드 | `apps/web/cloudflare/worker.ts`, `scripts/build-cf-bundle.mjs` |
| **픽스처 회귀 · E2E 하네스** | 7종 오프라인 픽스처 + `bgWorker.evaluate` `fetch` 인터셉터 6단계 검증 + 금지어 게이트 | CI 러너 네이버 빈 결과/IP 차단, Playwright `context.route`의 SW `fetch` 우회 | 워커 내부 `globalThis.fetch` 직접 래핑·계측(`__fetchQueries === 0` 포함) + Web E2E | `apps/extension/e2e/extension.spec.ts`, `apps/web/e2e/web.spec.ts` |
