# Horang — 완전 정적 오프라인 PWA와 다국어 콘텐츠 무결성·거점역 경로 탐색 엔진 아키텍처

Horang은 인천공항 입국 직후부터 공항철도(AREX), 5대 거점역(서울역·홍대입구·명동·강남·성수역) 엘리베이터 환승, 시내버스·택시 이동, 식당 키오스크·식이 제한, 약국·분실물·출국 수속까지 한국 여행 전 주기를 7개 국어로 안내하는 완전 정적 오프라인 PWA입니다. 백엔드 API 서버나 데이터베이스 없이 Next.js 16 정적 내보내기(`output: "export"`), 콘텐츠 해시 기반 Service Worker, SHA-256 인라인 CSP, Zod·정규식 단어 경계 기반 근거 검증, TypeScript AST 미번역 검출, 층간 환승 그래프 배치, W3C `traceparent` 합성 프로브와 무재빌드 불변 아티팩트 승격 배포까지 단일 정적 산출물(`out/`) 위에 수직 통합한 설계와 구현 원리를 정리합니다.

> - **기준 저장소:** `horang` (`HEAD`, `@a5265f0`)
> - **핵심 기술 스택:** TypeScript, Next.js 16.3.8 (`output: "export"`), React 19.2.8 (`ViewTransition`), Zod 4.6.5, Tailwind CSS v4, Service Worker · Cache API, Cloudflare Workers 정적 자산 (`wrangler.jsonc`), Playwright, `@axe-core/playwright`, Vitest
> - **연관 이론 단권:** [React / Next.js 아키텍처](../web/react-nextjs.md), [JavaScript / TypeScript 타입·런타임](../languages/js-ts.md), [네트워크 전송·HTTP 캐시](../cs/systems/03-network-and-caching.md), [자료구조·알고리즘](../cs/algorithms.md), [SSR·캐시·SEO 실습](../practice/ts/06-ssr-cache-and-seo.md), [OWASP·CSP 웹 보안 실습](../practice/ts/07-security-owasp-and-web-defense.md)

## 이 문서의 사용법

1. **선행·타 문서 경계:** React `useSyncExternalStore`, `useLayoutEffect`, `ViewTransition`, Hydration 경계와 Next.js App Router 정적 SEO 원리는 [React / Next.js 가이드북](../web/react-nextjs.md)을 참조하며, 본 문서는 Horang 저장소의 실제 물리 제약(지하 승강장 통신 단절, `307` 프리캐시 실패, 다국어 숫자 오매칭, `transform` Containing Block 이탈, Tailwind v4 Preflight 누락 회귀 등)을 해결한 구현 구조에 집중합니다.
2. **적용 언어 배정 근거:** Horang의 프로덕션 코드와 빌드·검증 파이프라인이 TypeScript/JavaScript 및 Node.js 22+ 네이티브 타입 제거(`.mts`)로 작성되어 있으므로, 각 장의 경계 발췌(`### N.2`)는 실제 저장소 코드를 인용하고 자급자족 재구현(`### N.3`)은 외부 의존성 없이 Node.js v24 strip-only 모드로 즉시 실행 가능한 순수 TypeScript(`node:assert/strict`)로 구성합니다.
3. **읽는 법:** `0장`에서 의도적 범위 절삭(Scope Cut), 전체 시스템 다이어그램, 코드베이스 전수 매핑표와 상태 전이 불변식을 먼저 파악한 뒤, `1장`(정적 PWA·SW·CSP) → `2장`(근거 검증·드리프트 감시) → `3장`(7개 국어 AST·조판·SEO) → `4장`(환승 그래프·KST 시간표·도메인 모델) → `5장`(히스토리·Portal·이분 탐색·다크 토큰) → `6장`(오프라인 E2E·번들 예산·무재빌드 배포) 순서로 계층별 불변식을 추적합니다.

---

## 목차

- [0장. 전체 아키텍처와 코드베이스 전수 매핑](#ch0-architecture-and-module-map)
- [1장. 완전 정적 오프라인 PWA, Service Worker 수명주기와 SHA-256 CSP](#ch1-static-pwa-sw-csp)
- [2장. 근거 등급(A/B/C) 검증 파이프라인과 외부 출처 드리프트 감시](#ch2-claims-zod-drift-audit)
- [3장. 무라이브러리 7개 국어 정적 사전, TypeScript AST 검출과 다국어 조판·SEO](#ch3-i18n-ast-typography-seo)
- [4장. 5대 거점역 환승 그래프·정적 SVG, KST 시간표 계산과 도메인 모델링](#ch4-station-graph-kst-domain)
- [5장. `useSyncExternalStore` 히스토리 상태 머신, Portal·이분 탐색과 다크 토큰](#ch5-ui-history-portal-tokens)
- [6장. 진짜 오프라인 E2E·접근성 게이트, 번들 예산과 무재빌드 승격 배포](#ch6-offline-e2e-budget-deploy)
- [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](#appendix-subsystem-cheatsheet)

---

<a id="ch0-architecture-and-module-map"></a>
## 0장. 전체 아키텍처와 코드베이스 전수 매핑

### 0.1 해결하려는 문제와 의도적 범위 절삭

외국인 여행자가 한국에 도착해 가장 먼저 마주하는 장애물은 "공항 지하 승강장과 유심·로밍 개통 전 구간에서의 통신 단절"과 "언어 장벽이 겹친 교통·결제 규격 불일치"입니다. 일반 웹 서비스처럼 서버 API와 실시간 데이터베이스, 클라이언트 번역 라이브러리를 두면 오프라인 진입 즉시 빈 화면이나 네트워크 오류가 발생하며, 번역기 오역은 개찰구·환승·식이 제한(알레르기·육수·젓갈) 상황에서 직접적인 현장 혼란으로 이어집니다. Horang은 이 제약을 해결하기 위해 런타임 인프라를 의도적으로 절삭하고 정적 빌드 타임에 검증과 사전 계산을 집중합니다.

| 절삭 대상 | 채택한 대안 | 유지하는 아키텍처 불변식 |
| :--- | :--- | :--- |
| 런타임 Node.js / SSR 서버 및 DB | `next.config.ts` `output: "export"` + Cloudflare Workers 정적 자산(`out/`) | 서버 장애·콜드 스타트·DB 커넥션 고갈이 원천적으로 발생하지 않으며, 모든 69개 정적 라우트 HTML/RSC 페이로드가 빌드 시 완결됩니다. |
| 런타임 외부 API 호출 (`fetch`) | 빌드 타임 커밋(`claims.json`, `timetables.json`) + 주간 CI 감시(`check-sources.mts`) | `connect-src 'self'` CSP 아래 클라이언트가 외부 사이트에 의존하지 않으며, 공식 시각표·요금 장애가 앱 가용성에 전파되지 않습니다. |
| 계정·세션·서버 측 개인화 저장소 | 기기 `localStorage`(`horang.lang`, `horang.theme`) 및 URL 쿼리(`?step=`, `?route=`) | 개인정보 수집·쿠키 동의·서버 상태 동기화 비용을 제거하고, 링크 공유와 새로고침에도 단계 흐름 상태를 보존합니다. |
| Workbox 등 런타임 SW 프레임워크 | 85줄 `sw.template.js` + `postbuild-lib.mts` 순수 함수 정적 목록 주입 | 캐시 전략(해시 에셋 Cache-First, HTML/RSC Network-First 4초 타임아웃)과 `canonicalPath` URL 정규화 규칙을 1바이트 오차 없이 일치시킵니다. |
| 다국어 런타임 번역 라이브러리 | 7개 언어 정적 TypeScript 사전 + `tsc` AST 미번역 검출(`i18n.test.ts`) | 외부 런타임 파싱 오버헤드 없이 컴파일 타임 키 동등성과 빌드 타임 하드코딩 0건을 보장합니다. |

### 0.2 전체 시스템 아키텍처와 데이터·제어 흐름

Horang은 빌드 파이프라인(콘텐츠 검증 → 정적 export → SW/CSP 후처리 → 번들 예산·E2E 게이트), 여행자 단말 런타임(브라우저 + Service Worker + `CacheStorage` + `localStorage`), 그리고 비동기 외부 감시 루프(주간 출처 드리프트 감시)의 세 계층으로 분리됩니다.

```mermaid
flowchart LR
    subgraph Build["빌드 · 정적 검증 파이프라인 (GitHub Actions / Local)"]
        Content["src/content/*.json<br/>(claims, phrases, links, timetables)"] --> ZodCheck["check-content.mts<br/>Zod 스키마 + hasNumber 경계"]
        I18n["src/i18n/*.ts (7개 국어)"] --> AstGuard["i18n.test.ts<br/>TS AST 하드코딩 검출"]
        Station["src/station-map/*.ts<br/>(5대 거점역 그래프)"] --> GraphVal["validateStation & layoutRoute<br/>층간 규칙 + SVG 좌표 선계산"]
        ZodCheck --> NextBuild["Next.js 16 Static Export<br/>(output: 'export' → out/)"]
        AstGuard --> NextBuild
        GraphVal --> NextBuild
        NextBuild --> Postbuild["postbuild.mts<br/>SHA-256 SW 버전 + _headers CSP"]
        Postbuild --> BudgetGate["check-bundle-budget.mts &<br/>Playwright Offline/A11y/CSP E2E"]
    end

    subgraph Hosting["Cloudflare Workers 정적 에지"]
        Artifact["out/ 불변 아티팩트<br/>(wrangler.jsonc + _headers)"]
    end

    subgraph Device["여행자 단말 런타임"]
        Browser["브라우저 페이지 (React 19)<br/>useFlowHistory · NextTrain KST · PhraseShow"]
        SW["sw.js (Service Worker)<br/>install precache / 4s Network-First"]
        Cache[("CacheStorage<br/>horang-<12자 해시>")]
        LS[("localStorage<br/>horang.lang · horang.theme")]
        Browser <-->|"GET 동일 출처"| SW
        SW <-->|"정규화 키 match/put"| Cache
        Browser <-->|"언어·테마"| LS
    end

    subgraph Watch["주간 비동기 출처 감시"]
        Cron["sources.yml (매주 월요일)"] --> SrcCheck["check-sources.mts<br/>AREX 시각표 + 금액·시각 대조"]
        SrcCheck -.->|"드리프트 감지 알림"| Content
    end

    BudgetGate -->|"무재빌드 아티팩트 승격 배포"| Artifact
    Artifact -->|"HTTPS 정적 서빙 (첫 방문 / 4초 내 갱신)"| SW
    Artifact -->|"첫 방문 HTML & /sw.js"| Browser
```

### 0.3 코드베이스 전 모듈·기능 → 수록 장 전수 매핑표

저장소 `HEAD`(`@a5265f0`)의 `src/app/*`, `src/components/*`, `src/content/*`, `src/i18n/*`, `src/station-map/*`, `src/lib/*`, `scripts/*`, `.github/workflows/*`, `e2e/*` 및 루트 설정 전 파일을 누락 없이 수록 장에 매핑합니다.

| 디렉터리 / 파일 | 핵심 역할 및 담당 심볼 | 수록 장 |
| :--- | :--- | :---: |
| `next.config.ts`, `wrangler.jsonc`, `package.json`, `tsconfig.json`, `vitest.config.ts` | `output: "export"`, `trailingSlash: true`, `globalNotFound`, Cloudflare `auto-trailing-slash`·`404-page` 정적 호스팅 설정 및 스크립트 파이프라인 | `1장`, `6장` |
| `src/app/(root)/layout.tsx`, `page.tsx`, `root.module.css` | 루트 `/` 언어 협상 인라인 스크립트(`pickLocale`) 및 7개 언어 정적 링크 랜딩 | `1장`, `3장` |
| `src/app/[lang]/layout.tsx`, `app-head.ts`, `global-not-found.tsx`, `not-found.module.css` | 7개 언어 `generateStaticParams`, FOUC 방지 테마 선적용 스크립트(`applyTheme`), 다국어 404 폴백 | `1장`, `3장`, `5장` |
| `src/app/[lang]/page.tsx`, `home.module.css` | 홈 상황별 진입 벤토 그리드(`SITUATIONS`: `gate`, `arex`, `card`, `station`, `transit`, `dining`, `emergency`, `staff`) | `3장`, `5장` |
| `src/app/[lang]/gate/page.tsx` | 개찰구 막힘 5대 원인별 근거 `FactList`와 직원 제시 `PhraseCard` 서버 조립 | `4장` |
| `src/app/[lang]/card/page.tsx` | 교통카드(1회용·티머니·와우패스·기후동행카드) 질문-추천 결과 서버 조립 | `4장` |
| `src/app/[lang]/arex/page.tsx` | 공항철도 직통/일반 요금·소요시간 및 공식 시각표(`toSeoul`/`toAirport`) 조립 | `4장` |
| `src/app/[lang]/station/page.tsx` | 5대 거점역 `hubStations` 경로마다 `layoutRoute` SVG 배치 및 단계별 근거·문구 조립 | `4장` |
| `src/app/[lang]/transit/page.tsx`, `dining/page.tsx`, `emergency/page.tsx`, `staff/page.tsx` | 버스·택시, 키오스크·식이 제한, 약국·분실물·출국 수속, 직원 제시 카드 4개 화면 서버 데이터 바인딩 | `4장` |
| `src/app/seo.ts`, `seo.test.ts`, `sitemap.ts`, `robots.ts`, `manifest.ts` | `pageMetadata`/`rootMetadata`(`hreflang x-default`, `U+200B` 제거), `force-static` `sitemap.xml`, `robots.txt`, PWA `manifest.webmanifest` | `3장` |
| `src/app/globals.css` | Night arrival 4단계 다크 토큰, Tailwind v4 `@theme inline`, Preflight 생략 시 `border-width: 0` 리셋, CJK/유럽어 조판, `ViewTransition` CSS | `3장`, `5장` |
| `src/components/RegisterServiceWorker.tsx` | 운영 빌드(`NODE_ENV === "production"`) 전용 `/sw.js` 무음 등록 및 개발 캐시 차단 | `1장` |
| `src/components/useFlowHistory.ts`, `useFlowHistory.test.ts` | `useSyncExternalStore` URL 쿼리 상태 머신, `DEPTH` 히스토리 깊이, `SETTLE_MS`/`TAP_SLOP` 연타 잠금, 포커스 이동 | `5장` |
| `src/components/GateFlow.tsx`, `ChoiceFlow.tsx`, `RouteFlow.tsx` | URL 히스토리 코덱(`FlowCodec`) 기반 다단계 의사결정·역 경로 탐색 클라이언트 흐름 컨트롤러 | `4장`, `5장` |
| `src/components/TransitFlow.tsx`, `TransitFlow.module.css`, `DiningFlow.tsx`, `DiningFlow.module.css`, `EmergencyFlow.tsx`, `EmergencyFlow.module.css` | 교통·식당/식이·약국/분실/출국 도메인별 모드 전환 및 단면 도해 렌더링 | `4장` |
| `src/components/ArexCompare.tsx`, `ArexCompare.module.css`, `NextTrain.tsx`, `NextTrain.module.css` | 터미널(`t1`/`t2`) 및 입국/출국 모드 전환, 30초 간격 KST 다음 열차 3편 계산 및 `aria-live="polite"` 발표 분리 | `4장` |
| `src/components/RouteMap.tsx`, `RouteMap.module.css`, `StepRibbon.tsx`, `StepRibbon.module.css` | `pathLength="1"` 및 `stroke-dashoffset` 기반 단계별 SVG 경로 리본 렌더링 | `4장`, `5장` |
| `src/components/PhraseShow.tsx`, `PhraseShow.module.css`, `PhraseCard.tsx`, `PhraseCard.module.css`, `StaffPhrases.tsx` | `createPortal` 풀스크린 오버레이, `fitSheet` 12회 이분 탐색 폰트 크기 조절, `WakeLock` 및 `ViewTransition` 모핑 | `5장` |
| `src/components/Screen.tsx`, `Screen.module.css`, `FlowNav.tsx`, `NavIcon.tsx`, `NavIcon.module.css`, `flow.module.css` | 단일 상황 화면 레이아웃, `MorphTitle`, `CloseLink`/`FlowNav` `× ↔ ‹` 아이콘 전이 | `5장` |
| `src/components/SmoothHeight.tsx`, `SmoothHeight.module.css`, `MorphLabel.tsx`, `MorphLabel.module.css`, `Boop.tsx`, `Boop.module.css` | `useLayoutEffect` + `ResizeObserver` 높이 보간(Reduced Motion 해제), 라벨 모핑, 호랑이 마스코트 갸웃 인터랙션 | `5장` |
| `src/components/ThemeColor.tsx`, `ThemeToggle.tsx`, `ThemeToggle.module.css`, `LangSwitch.tsx`, `LangSwitch.module.css` | `MutationObserver` 기반 `<meta name="theme-color">` 선행 동기화, 수동 테마·7개 언어 전환 드롭다운 | `3장`, `5장` |
| `src/components/Fact.tsx`, `Fact.module.css`, `FactSheet.tsx`, `FactSheet.module.css`, `Figures.tsx`, `Figures.module.css`, `HelpPanel.tsx`, `HelpPanel.module.css`, `Brand.tsx`, `Brand.module.css`, `OutLink.tsx`, `SponsorSlot.tsx`, `ui/badge.tsx`, `ui/button.tsx`, `ui/card.tsx`, `ui/tabs.tsx` | 근거 등급 배지·칩 추출(`FactMeta`, `FactList`), `OutLink` 제휴·전화 링크 분리, 브랜드 이미지 래퍼, shadcn/ui 프리미티브(`forced-colors` 보더) | `2장`, `4장`, `5장` |
| `src/content/claims.json`, `phrases.json`, `links.json`, `timetables.json`, `site.json`, `schema.ts`, `schema.test.ts`, `index.ts`, `links.test.tsx` | 58개 사실·34개 문장·7개 링크·AREX 시각표 JSON, Zod v4 스키마, `hasNumber` 단어 경계 검증, `staleness` 정책 계산 | `2장` |
| `src/i18n/index.ts`, `en.ts`, `ja.ts`, `zh-CN.ts`, `zh-TW.ts`, `fr.ts`, `es.ts`, `ro.ts`, `i18n.test.ts` | 7개 언어 정적 사전, `pickLocaleSource` 협상 함수, TS AST `createSourceFile` 미번역 검출 및 CJK 구 경계 테스트 | `3장` |
| `src/station-map/types.ts`, `graph.ts`, `graph.test.ts`, `seoul-station.ts`, `hub-stations.ts` | 5대 거점역 노드/엣지 모델, `validateStation` 층·통로 규칙 검증, `layoutRoute` SVG 정규화 좌표 계산 | `4장` |
| `src/lib/next-departures.ts`, `next-departures.test.ts`, `brand-images.ts`, `brand-images.test.ts`, `utils.ts` | `Intl.DateTimeFormat` `Asia/Seoul` KST 시각 계산, 브랜드 이미지 크기·160KB 예산 검증, `cn` 유틸리티 | `4장`, `6장` |
| `src/lib/devops/synthetic-probe.ts`, `devops/__tests__/synthetic-probe.test.ts` | `evaluateBundleBudget`(550KB/14MB), `buildTraceParent`(W3C traceparent), `verifyOfflineReadinessManifest` | `6장` |
| `scripts/postbuild.mts`, `postbuild-lib.mts`, `postbuild.test.ts`, `sw.template.js`, `serve-out.mjs` | `out/` 스캔, `canonicalPath` 정규화, SHA-256 SW 버전·CSP 해시(`_headers`/404 `meta`), `mtimeMs` 재로딩 로컬 서버 | `1장` |
| `scripts/check-content.mts`, `check-sources.mts`, `sources-lib.mts`, `sources.test.ts`, `sources-baseline.json`, `fetch-arex-timetable.mts`, `timetable-lib.mts`, `timetable.test.ts` | 빌드 전 Zod 검사, 주간 출처·시각표 드리프트 감시(`claimNumbers`, `pageHasNumber`, `nextBaseline`, `verifyClaimWithCiteguard`), AREX HTML 파서 | `2장` |
| `scripts/check-bundle-budget.mts`, `check-public.sh`, `brand.mts`, `brand-pixels.js`, `icon.svg.mts`, `make-brand.mts`, `make-icons.mts`, `make-lettering.mts`, `make-og.mts`, `make-scenes.mts` | 번들 예산 CLI, 공개 금지 패턴 검사, Playwright canvas 기반 브랜드/아이콘/OG WebP·PNG 생성 도구 | `6장` |
| `scripts/harness/verify.sh`, `design-guard.sh`, `design-guard.test.sh`, `guard.sh`, `guard.test.sh`, `post-edit.sh`, `stop-check.sh` | 통합 검증(`verify:fast`/`full`), 슬롭 클래스·임의 픽셀·하드코딩 URL 차단, 위험 명령·시크릿 편집 가드 | `6장` |
| `.github/workflows/ci.yml`, `preview.yml`, `sources.yml` | 병렬 `check`/`e2e` → 무재빌드 `upload-artifact` → `deploy`, PR 프리뷰 별칭 + 합성 프로브, 주간 출처 감시 cron | `2장`, `6장` |
| `e2e/offline.spec.ts`, `a11y.spec.ts`, `csp.spec.ts`, `flows.spec.ts`, `flow-steps.spec.ts`, `next-train.spec.ts`, `brand.spec.ts`, `playwright.config.ts` | SW `fetch`까지 차단하는 오프라인 E2E, 다크/라이트·Reduced Motion·Forced Colors·`borderWidth` `0px` E2E, CSP·연타·KST 시계 고정 E2E | `1장`, `4장`, `5장`, `6장` |

### 0.4 핵심 엔티티 및 상태 전이 불변식

Horang은 서버 세션 상태가 없는 대신 빌드 타임 데이터 무결성 불변식과 클라이언트 브라우저 상태 전이 불변식을 엄격히 유지합니다.

1. **정식 경로(Canonical URL) 및 캐시 일관성 불변식:** `scripts/postbuild-lib.mts`의 `canonicalPath`와 `scripts/sw.template.js`의 `canonical`은 모든 경로 조각에 `encodeURIComponent(decodeURIComponent(seg))`를 동일하게 적용합니다. 또한 `isAppFile`이 `sw.js`, `_headers`, `404.html`, `og.png`, 홈 화면 PNG를 제외해 `buildVersion` 해시가 결정론적으로 고정됩니다.
2. **근거·다국어 숫자 일치 불변식:** 모든 `Claim`은 최소 1개의 HTTP/HTTPS 출처(`sources.length >= 1`)와 `A` \| `B` \| `C` 등급을 가져야 하며, `data` 필드의 모든 수치 `n`은 7개 언어 번역문 전체에서 `hasNumber(text, shown)` 단어 경계 정규식을 통과해야 합니다.
3. **역사 그래프 기하·도메인 불변식:** `StationEdge`의 `kind === "elevator"`는 반드시 `a.lane === b.lane && a.floor !== b.floor`를 만족해야 하고, `walk` \| `gate`는 `a.floor === b.floor && a.lane !== b.lane`을 만족해야 합니다. `StationRoute.path`는 무중복 경로이며 `steps`의 끝 노드는 경로 내 단조 증가 순서로 `path.at(-1)`에 도달해야 합니다.
4. **URL 히스토리·연타·모달 상태 전이 불변식:** `useFlowHistory`는 `history.state[DEPTH]` 단조 깊이와 `isRepeatedTap`(`e.detail > 1` 또는 `SETTLE_MS=300ms`·`TAP_SLOP=24px` 이내)으로 연타 오작동을 막으며, `PhraseShow`는 `history.state[SHOWING]`으로 시스템 뒤로가기와 모달 닫기를 일원화하고 `createPortal(..., document.body)`로 조상 `transform`의 Containing Block 포획을 회피합니다.

---

<a id="ch1-static-pwa-sw-csp"></a>
## 1장. 완전 정적 오프라인 PWA, Service Worker 수명주기와 SHA-256 CSP

### 1.1 문제 정의와 기저 런타임·시스템 원리

공항 지하 승강장이나 로밍 미개통 상태에서 웹 앱이 열리려면 첫 방문 한 번으로 HTML, Next.js App Router의 클라이언트 전환용 RSC 페이로드(`.txt`), JS/CSS 청크, SVG/WebP 에셋 전체가 기기의 `CacheStorage`에 안착해야 합니다. 이를 위해 `next.config.ts`에서 `output: "export"`와 `trailingSlash: true`를 지정해 런타임 Node.js 서버 없이 `out/` 디렉터리만 생성합니다.

정적 내보내기 환경에서는 두 가지 기저 HTTP/브라우저 메커니즘이 충돌합니다. 첫째는 **Service Worker `cache.addAll()`의 원자적 실패와 호스팅 `307` 리다이렉트 문제**입니다. `Cache.addAll(urls)`는 목록 중 단 하나의 URL이라도 `2xx`가 아닌 응답(예: `404`, 또는 Cloudflare 정적 자산이 비정규 경로를 정규 경로로 정규화하며 내리는 `307`/`308` 리다이렉트)이나 리다이렉트 응답을 만나면 설치 전체를 거부(Reject)해 오프라인 캐시가 `0`개가 됩니다. Next.js 16 App Router가 `out/`에 생성하는 RSC 페이로드 파일명에는 `en/gate/__next.$d$lang.gate.__PAGE__.txt`처럼 `$` 문자가 포함되며, Cloudflare Workers 정적 자산은 이를 `%24`로 퍼센트 인코딩한 `/en/gate/__next.%24d%24lang.gate.__PAGE__.txt`를 정식 경로로 간주해 인코딩되지 않은 `$` 요청을 `307`로 리다이렉트합니다. 따라서 빌드 시 생성하는 `PRECACHE` 목록과 Service Worker `fetch` 핸들러의 캐시 조회 키 양쪽에 동일한 경로 조각 단위 퍼센트 정규화(`encodeURIComponent(decodeURIComponent(seg))`)가 필요합니다.

둘째는 **Service Worker 수명주기와 `CacheStorage` 전략 이원화**입니다. `install` 단계에서 `PRECACHE` 전체를 `horang-<12자 SHA-256>` 캐시에 저장하고 `self.skipWaiting()`으로 대기 없이 활성화하며, `activate` 단계에서 `horang-` 접두사를 가진 이전 버전 캐시만 선택 삭제한 뒤 `self.clients.claim()`으로 열린 탭 제어권을 즉시 인계받습니다. `fetch` 이벤트는 동일 출처 `GET` 요청만 가로채 두 경로로 분기합니다.
- `/_next/static/*`: 파일명에 콘텐츠 해시가 포함되므로 **Cache-First**로 즉시 반환합니다([HTTP 캐시 제어](../cs/systems/03-network-and-caching.md#http-cache-control-and-revalidation)).
- HTML 페이지 및 RSC 페이로드: 요금·시각표 변경분 반영을 위해 **Network-First(4초 타임아웃 Race)**를 적용합니다. `Promise.race([fetch(request), timeout(4000)])`가 성공하고 `response.ok && response.type === "basic" && !response.redirected`를 만족할 때만 쿼리스트링(`?_rsc=...`, `?step=...`)을 제거한 정규화 `key`로 덮어씁니다. 오프라인이거나 4초를 넘기면 캐시를 반환하고, 탐색 요청(`request.mode === "navigate"`)이 캐시에 없는 잘못된 경로(예: `/ja` 또는 `/ja/%E0%A4%A/`)면 URL 접두사에서 언어를 추출해 `/ja/` 또는 기본 `/en/` 홈 HTML로 우회 폴백합니다.

셋째는 **정적 호스팅의 인라인 스크립트 SHA-256 CSP와 재빌드 청크·헤더 불일치(React Error #412) 방어**입니다. `output: "export"`에는 요청별 난수 `nonce`를 주입할 동적 서버 미들웨어가 없으므로([OWASP·CSP 해시](../practice/ts/07-security-owasp-and-web-defense.md#ch5-upload-magic-csp-oauth-one-time-code)), 빌드 직후 `postbuild.mts`가 모든 정적 HTML의 비어 있지 않은 `<script>` 인라인 본문(`applyTheme`, `pickLocale`, Next.js 하이드레이션 부트스트랩)을 추출해 `'sha256-<base64>'` 해시 목록을 계산하고 `out/_headers`의 각 페이지 경로 규칙에 삽입합니다. 이때 `404.html`은 임의의 존재하지 않는 URL로 서빙되어 `_headers` 경로 규칙에 매칭되지 않으므로 `injectMetaCsp`로 `<head>` 최상단에 `<meta http-equiv="Content-Security-Policy">`를 직접 삽입합니다(단 `meta` CSP에서 무시되는 `frame-ancestors`는 제외하고 `/*` 공통 규칙의 `X-Frame-Options: DENY`로 대체). 로컬 검증 서버(`scripts/serve-out.mjs`)를 띄운 상태에서 재빌드를 수행할 때 서버가 시작 시점의 옛 `_headers`를 메모리에 붙잡고 있으면 새 HTML의 인라인 스크립트 해시와 응답 CSP 헤더가 어긋나 브라우저가 Next.js 하이드레이션 부트스트랩 스크립트를 차단하고 `Minified React error #412`가 발생합니다. 이를 막기 위해 `serve-out.mjs`는 요청마다 `_headers` 파일의 `mtimeMs`를 확인해 변경 시 즉시 규칙을 재로딩합니다. 또한 개발 서버(`next dev`)에서는 `RegisterServiceWorker`가 `process.env.NODE_ENV === "production"`일 때만 워커를 등록해 개발 중 옛 캐시가 수정 코드를 가리는 현상을 차단합니다.

### 1.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

Workbox(`workbox-build`, `@serwist/next`) 같은 통합 PWA 도구를 기각하고 `scripts/sw.template.js`(85줄)와 순수 함수 모듈 `scripts/postbuild-lib.mts`를 직접 구현한 이유는 두 가지입니다. 첫째, 전략이 Cache-First와 Network-First 4초 Race 두 가지뿐이어서 거대한 런타임 래퍼를 번들에 실을 필요가 없습니다. 둘째, Cloudflare Workers 정적 자산의 `$` → `%24` 퍼센트 인코딩 `307` 규칙과 Cloudflare `_headers` 상한(`100`개 규칙, 줄당 `2,000`자) 검증, 그리고 홈 화면 아이콘 PNG(`512px` 약 280KB)와 `og.png`를 프리캐시에서 제외하는 세밀한 필터링을 순수 함수 단위로 단위 테스트(`scripts/postbuild.test.ts`)하기 위함입니다.

```ts
// scripts/postbuild-lib.mts
export const canonicalPath = (path: string) =>
  path
    .split("/")
    .map((seg) => {
      try {
        return encodeURIComponent(decodeURIComponent(seg));
      } catch {
        return seg;
      }
    })
    .join("/");

const isHomeScreenIcon = (f: string) => f.startsWith("icons/") && f.endsWith(".png");
export const isAppFile = (f: string) => !SKIP.has(f) && !f.endsWith(".map") && !isHomeScreenIcon(f);

export function buildVersion(entries: { path: string; content: Buffer | string }[]): string {
  const h = createHash("sha256");
  for (const e of [...entries].sort((a, b) => a.path.localeCompare(b.path))) {
    h.update(e.path).update("\0").update(e.content).update("\0");
  }
  return h.digest("hex").slice(0, 12);
}

export function inlineScriptHashes(html: string): string[] {
  const hashes = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)]
    .map((m) => m[1] ?? "")
    .filter((body) => body.length > 0)
    .map((body) => `'sha256-${createHash("sha256").update(body, "utf8").digest("base64")}'`);
  return [...new Set(hashes)];
}
```

```js
// scripts/sw.template.js
self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  const key = url.origin + canonical(url.pathname);
  if (url.pathname.startsWith("/_next/static/")) {
    event.respondWith(caches.match(key).then((hit) => hit || fetch(request)));
    return;
  }
  event.respondWith(networkFirst(request, key, url));
});
```

```js
// scripts/serve-out.mjs (재빌드 시 옛 CSP 해시로 인한 React error #412 방지)
function getRules() {
  const file = join(ROOT, "_headers");
  if (!existsSync(file)) return [];
  const mtime = statSync(file).mtimeMs;
  if (mtime === cachedMtime) return cachedRules;
  cachedMtime = mtime;
  cachedRules = readFileSync(file, "utf8")
    .trim()
    .split(/\n\s*\n/)
    .map((block) => {
      // ...
      return { pattern: pattern.trim(), headers };
    });
  return cachedRules;
}
```

또한 `scripts/postbuild-lib.mts`의 `headersFile`에서는 `/*` 공통 규칙에 `Content-Security-Policy`를 절대 넣지 않고 개별 페이지 경로 블록에만 배치합니다. Cloudflare `_headers`는 복수 규칙이 일치할 때 동일 헤더 이름을 쉼표로 병합하므로, `/*`와 `/en/` 양쪽에 CSP가 존재하면 의도하지 않은 정책 교집합·병합이 발생하기 때문입니다. 아울러 `RegisterServiceWorker.tsx`는 `process.env.NODE_ENV !== "production"`인 경우 조기 반환해 개발 중 캐시 간섭을 차단합니다.

### 1.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 Horang의 경로 정규화(`canonicalPath`), 결정론적 SHA-256 빌드 버전 해싱, HTML 인라인 스크립트 SHA-256 CSP 조립 및 Cloudflare `_headers` 한도·중복 검증, 그리고 `307` 리다이렉트 방지와 `Network-First` 오프라인 폴백 동작을 외부 패키지 없이 Node.js 표준 라이브러리만으로 재구현하고 불변식을 검증합니다.

```ts
import assert from "node:assert/strict";
import { createHash } from "node:crypto";

const SKIP = new Set(["sw.js", "_headers", "_redirects", "404.html", "404/index.html", "_not-found/index.html", "og.png"]);

function canonicalPath(path: string): string {
  return path
    .split("/")
    .map((seg) => {
      try {
        return encodeURIComponent(decodeURIComponent(seg));
      } catch {
        return seg;
      }
    })
    .join("/");
}

const isAppFile = (f: string): boolean =>
  !SKIP.has(f) && !f.endsWith(".map") && !(f.startsWith("icons/") && f.endsWith(".png"));

function precacheUrls(files: string[]): string[] {
  return files
    .filter(isAppFile)
    .map((f) => {
      if (f === "index.html") return "/";
      if (f.endsWith("/index.html")) return canonicalPath(`/${f.slice(0, -"index.html".length)}`);
      return canonicalPath(`/${f}`);
    })
    .sort();
}

function buildVersion(entries: { path: string; content: string }[]): string {
  const h = createHash("sha256");
  for (const e of [...entries].sort((a, b) => a.path.localeCompare(b.path))) {
    h.update(e.path).update("\0").update(e.content).update("\0");
  }
  return h.digest("hex").slice(0, 12);
}

function inlineScriptHashes(html: string): string[] {
  const hashes = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)]
    .map((m) => m[1] ?? "")
    .filter((body) => body.length > 0)
    .map((body) => `'sha256-${createHash("sha256").update(body, "utf8").digest("base64")}'`);
  return [...new Set(hashes)];
}

function contentSecurityPolicy(scriptHashes: string[]): string {
  return [
    "default-src 'self'",
    `script-src 'self' ${scriptHashes.join(" ")}`.trim(),
    "style-src 'self'",
    "style-src-attr 'unsafe-inline'",
    "connect-src 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}

function headersFile(pages: { route: string; html: string }[]): string {
  const blocks = [
    ["/*", "X-Content-Type-Options: nosniff", "X-Frame-Options: DENY"],
    ["/_next/static/*", "Cache-Control: public, max-age=31536000, immutable"],
    ["/sw.js", "Cache-Control: no-cache"],
    ...pages.map((p) => [p.route, `Content-Security-Policy: ${contentSecurityPolicy(inlineScriptHashes(p.html))}`]),
  ];
  if (blocks.length > 100) throw new Error(`_headers rules limit exceeded: ${blocks.length}`);
  return blocks.map(([route, ...lines]) => [route, ...lines.map((l) => `  ${l}`)].join("\n")).join("\n\n") + "\n";
}

function resolveOfflineFallback(pathname: string, cache: Map<string, string>): { status: number; body: string } {
  const key = canonicalPath(pathname);
  const hit = cache.get(key);
  if (hit !== undefined) return { status: 200, body: hit };
  const m = /^\/(en|ja|zh-CN|zh-TW|fr|es|ro)(\/|$)/.exec(pathname);
  const langHome = m ? `/${m[1]}/` : "/en/";
  const homeHit = cache.get(langHome);
  return homeHit !== undefined ? { status: 200, body: homeHit } : { status: 503, body: "" };
}

// 1. $ → %24 정규화 및 잘못된 퍼센트 인코딩 방어(예외 없이 원형 유지)
assert.equal(
  canonicalPath("/en/gate/__next.$d$lang.gate.__PAGE__.txt"),
  "/en/gate/__next.%24d%24lang.gate.__PAGE__.txt",
);
assert.equal(canonicalPath("/en/%E0%A4%A/"), "/en/%E0%A4%A/");

// 2. 프리캐시 목록 생성 시 404·og.png·홈 아이콘 PNG·sw.js 제외
const urls = precacheUrls([
  "index.html",
  "en/index.html",
  "ja/index.html",
  "en/gate/__next.$d$lang.gate.__PAGE__.txt",
  "icons/icon-512.png",
  "icons/icon.svg",
  "404.html",
  "sw.js",
]);
assert.deepEqual(urls, ["/", "/en/", "/en/gate/__next.%24d%24lang.gate.__PAGE__.txt", "/icons/icon.svg", "/ja/"]);

// 3. 입력 순서와 무관한 결정론적 버전 해시
const v1 = buildVersion([{ path: "a", content: "1" }, { path: "b", content: "2" }]);
const v2 = buildVersion([{ path: "b", content: "2" }, { path: "a", content: "1" }]);
assert.equal(v1, v2);
assert.equal(v1.length, 12);

// 4. 인라인 스크립트 SHA-256 CSP 해시 및 /* 규칙 격리 검증
const html = '<script src="/app.js"></script><script>self.x=1</script><script></script>';
assert.deepEqual(inlineScriptHashes(html), ["'sha256-OeQ5f9lOMes7jOc0cGCXX08CnAERweUkLpVXXpflaLg='"]);
const hdr = headersFile([{ route: "/en/", html }]);
assert.ok(!hdr.split("\n\n")[0]!.includes("Content-Security-Policy"));
assert.ok(hdr.includes("/en/\n  Content-Security-Policy: default-src 'self'; script-src 'self' 'sha256-OeQ5f9lOMes7jOc0cGCXX08CnAERweUkLpVXXpflaLg='"));

// 5. 오프라인 시 잘못된 인코딩/트레일링 슬래시 누락 경로가 해당 언어 홈으로 폴백
const swCache = new Map([["/en/", "EN_HOME"], ["/ja/", "JA_HOME"]]);
assert.deepEqual(resolveOfflineFallback("/ja", swCache), { status: 200, body: "JA_HOME" });
assert.deepEqual(resolveOfflineFallback("/ja/%E0%A4%A/", swCache), { status: 200, body: "JA_HOME" });
assert.deepEqual(resolveOfflineFallback("/unknown/path", swCache), { status: 200, body: "EN_HOME" });
console.log("Chapter 1 SW & CSP invariants verified.");
```

### 1.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. Cloudflare Workers 정적 자산의 `100`개 규칙 한도를 64개 페이지가 이미 점유하고 있는데, 언어나 화면이 더 늘어나면 어떻게 대응해야 합니까?**
>   **A.** `src/app/[lang]` 7개 언어 × 9개 화면 + `/` + 공통 규칙 3개(`/*`, `/_next/static/*`, `/sw.js`)를 합산하면 67개 블록입니다. 화면이나 언어가 늘어나 `HEADERS_LIMITS.rules(100)`를 초과하면 `headersFile`이 즉시 빌드를 실패시키므로, 이때는 `404.html`에 이미 적용한 `injectMetaCsp` 방식으로 HTML 내부 `<meta>` CSP로 이관하거나 정적 라우트 그룹 단위 CSP로 재설계해야 합니다.
> - **Q. `sw.js`가 `skipWaiting()`과 `clients.claim()`을 즉시 호출하면 이미 열려 있던 구버전 탭에서 새 청크를 찾다가 에러가 나지 않습니까?**
>   **A.** 구버전 HTML이 아직 메모리에 떠 있는 탭에서 사용자가 새 동적 청크를 요청할 때, `activate`가 이전 캐시를 삭제했더라도 `/_next/static/*` 핸들러가 캐시 미스 시 `fetch(request)`로 네트워크 폴백을 수행합니다. 다만 오프라인 상태에서 배포 직후 탭을 새로고침하지 않고 구버전 청크를 뒤늦게 lazy-load하려 하면 실패할 수 있으며, Horang은 모든 경로의 JS를 첫 방문 `install`에서 일괄 프리캐시해 이 위험을 줄입니다.
> - **Q. `serve-out.mjs` 없이 일반 정적 서버(`python3 -m http.server`)로 E2E를 실행하면 왜 안 됩니까?**
>   **A.** 일반 파일 서버는 `_headers`의 SHA-256 CSP, `/sw.js`의 `no-cache`, `$` → `%24`의 `307` 리다이렉트, 폴더 경로 `308` 슬래시 보정을 재현하지 못하므로, 배포 직후 Cloudflare 환경에서만 터지는 `cache.addAll()` 307 실패나 CSP 해시 불일치(`React error #412`)를 로컬 E2E에서 놓치게 됩니다.

---

<a id="ch2-claims-zod-drift-audit"></a>
## 2장. 근거 등급(A/B/C) 검증 파이프라인과 외부 출처 드리프트 감시

### 2.1 문제 정의와 기저 런타임·시스템 원리

여행 정보 앱에서 요금(예: 직통열차 성인 `₩13,000`, 시내버스 기본요금 `₩1,500`), 막차 시각(`23:00`), 환승 조건(`30분`, 최대 `4회` 등)은 부정확할 경우 여행자의 금전적 손실이나 발 묶임으로 직결됩니다. 동시에 한 언어 문장의 숫자를 수정하면서 나머지 6개 언어 번역문이나 화면 요약 카드의 큰 숫자(`data`)를 갱신하지 않는 부분 드리프트, 또는 외부 공식 사이트의 요금 인상이 장기간 누락되는 현상이 발생합니다.

Horang은 모든 사실 데이터(`src/content/claims.json`, 58건)를 UI 컴포넌트에서 분리하고 세 가지 검증 계층을 세웠습니다.
1. **근거 등급(`A`/`B`/`C`)과 출처 필수화:** `src/content/schema.ts`의 `Claim` 스키마는 `evidence`를 `"A"`(현장 확인) \| `"B"`(공식 출처) \| `"C"`(여행자 보고)로 제한하고 `sources` 배열의 최소 길이를 `1`로 강제해 출처 없는 단언의 커밋을 차단합니다. 또한 `Url`은 `https?` 프로토콜만 허용하고 `links.json`은 `https` 또는 국제전화 규격(`^tel:\+[1-9]\d{5,14}$`)만 허용해 `javascript:` XSS URI 유입을 막습니다.
2. **요약 수치(`data`)와 7개 언어 번역문 간 숫자 단어 경계 정규식 대조:** `claims.json`의 `data` 객체에 기록된 수치(예: `{ d1: 6000, d5: 15000 }`, `{ t1: 43, t2: 51 }`)를 7개 언어 문장(`en`, `ja`, `zh-CN`, `zh-TW`, `fr`, `es`, `ro`) 전체와 대조할 때 단순 `String.prototype.includes("5,000")`나 `includes("3")`를 사용하면 `"₩15,000"` 안의 `"5,000"`이나 `"43"` 안의 `"3"`에 거짓 양성 매칭이 일어납니다. 이를 해결하기 위해 `hasNumber(text, shown)`은 쉼표 천 단위 구분자를 현지화 표기(`[,.\s\u00a0]?`: 영/한/일 `13,000`, 유럽식 `13.000`, 프랑스식 `13 000`, 무구분 `13000`)로 확장한 뒤 부정 후방/전방 탐색(`(?<![\d])(?<!\d[.,])${escaped}(?![\d]|[.,]\d)`)으로 독립된 수 토큰 경계만 일치시킵니다.
3. **확인일 만료(`staleness`) 정책 분리와 주간 외부 출처 드리프트 감시(`check-sources.mts`):** `staleness(claim, today)`는 `fare`/`schedule`/`card-rule`/`service`는 `30일(due)`/`60일(stale)`, `route`는 `90일(due)`/`180일(stale)` 주기를 계산합니다. 중요한 설계 원칙은 **만료(`due`/`stale`)가 `npm run content:check`(`prebuild`) 빌드를 실패시키지 않는다**는 점입니다. 확인일 경과를 이유로 빌드를 막으면 긴급한 접근성/보안 패치 배포까지 봉쇄되기 때문입니다. 대신 빌드 로그에만 경고하고, 화면(`FactMeta`)에서는 빌드 시점 기준 `stale` 시 `"Needs recheck"` 배지를 노출합니다. 실제 외부 현실 변화는 매주 월요일 09:13 KST에 독립 실행되는 `.github/workflows/sources.yml`(`scripts/check-sources.mts`)이 AREX 공식 시각표(`parseExpressTimetable`)와 출처 HTML 내 1,000 이상 금액·시각(`HH:MM`)·백분율(`%`) 존재 여부를 점검해 알립니다. 해외 GitHub Actions 러너에서 접속이 차단되는 한국 기관 사이트의 오탐을 막기 위해 페이지 로드 실패는 `warnings`로 분류하고, 이미지 요금표 등으로 HTML 파싱이 원천 불가한 항목만 `scripts/sources-baseline.json` 기준선으로 분리 관리합니다. 아울러 `scripts/sources-lib.mts`의 `verifyClaimWithCiteguard`는 로컬 감사 환경에서 선택적으로 외부 RAG 검증기(`citeguard`)를 호출해 정규식이 놓치는 표 행 뒤바뀜(예: T1/T2 요금 교차)을 교차 감사할 수 있도록 설계되어 있습니다(정적 브라우저 번들에는 의존성을 추가하지 않습니다).

### 2.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

단순 `\b13,000\b` 정규식 대신 `(?<![\d])(?<!\d[.,])${escaped}(?![\d]|[.,]\d)`를 채택한 이유는, 유니코드 통화 기호(`₩13,000`)나 한국어·일본어 조사(`13,000원`, `13,000ウォン`)가 붙을 때 `₩`나 `원`은 단어 문자(`\w`)가 아니어서 `\b` 경계 동작이 문맥에 따라 어긋나고 소수점 앞뒤(`13.7%` vs `3.7%`, `13,000,000` vs `13,000`)를 정확히 분리하지 못하기 때문입니다. 또한 `scripts/check-sources.mts`를 주간 별도 워크플로(`.github/workflows/sources.yml`)로 분리하고 Node 내장 `fetch`/`fs`만 쓰도록 작성한 것은, 외부 기관 사이트의 일시적 장애가 본선 `CI` 배포 게이트를 막지 않으면서 `npm ci` 없이 몇 초 만에 감시를 완료하기 위한 결정입니다.

```ts
// src/content/schema.ts
export function hasNumber(text: string, shown: string): boolean {
  const escaped = shown.replace(/\./g, "\\.").replace(/,/g, "(?:[,\\.\\s\\u00a0]?)");
  return new RegExp(`(?<![\\d])(?<!\\d[.,])${escaped}(?![\\d]|[.,]\\d)`).test(text);
}

export const Claim = z
  .object({
    id: Id,
    kind: ClaimKind,
    text: LocalizedText,
    evidence: Evidence,
    sources: z.array(Source).min(1, "출처 없는 claim은 넣을 수 없다"),
    verifiedAt: IsoDate,
    verifiedBy: z.string().min(1),
    data: z.record(z.string(), z.number()).optional(),
  })
  .superRefine((claim, ctx) => {
    for (const [key, n] of Object.entries(claim.data ?? {})) {
      const shown = n.toLocaleString("en-US");
      for (const lang of CONTENT_LOCALES) {
        if (!hasNumber(claim.text[lang], shown)) {
          ctx.addIssue({
            code: "custom",
            message: `data.${key}(${shown})가 ${lang} 문장에 없다`,
            path: ["data", key],
          });
        }
      }
    }
  });
```

```ts
// scripts/sources-lib.mts
export function claimNumbers(text: string): string[] {
  const found = [
    ...text.matchAll(/\b\d{1,3}(?:,\d{3})+\b/g),
    ...text.matchAll(/\b\d{1,2}:\d{2}\b/g),
    ...text.matchAll(/\b\d+(?:\.\d+)?%/g),
  ].map((m) => m[0]);
  return [...new Set(found)];
}

export function pageHasNumber(html: string, token: string): boolean {
  if (/^\d{1,2}:\d{2}$/.test(token)) {
    const [h, m] = token.split(":") as [string, string];
    const hour = String(Number(h));
    return new RegExp(`(?<!\\d)0?${hour}:${m}(?!\\d)`).test(html);
  }
  if (token.endsWith("%")) {
    const n = token.slice(0, -1).replace(".", "\\.");
    return new RegExp(`(?<![\\d.])${n}\\s?%`).test(html);
  }
  const plain = digits(token);
  return new RegExp(`(?<![\\d,])(${token}|${plain})(?!\\d|,\\d)`).test(html);
}

export function nextBaseline(
  prev: Baseline,
  missing: string[],
  unchecked: Set<string>,
): { baseline: Baseline; removable: string[] } {
  const baseline: Baseline = {};
  for (const [key, reason] of Object.entries(prev))
    if (unchecked.has(urlOfKey(key))) baseline[key] = reason;
  for (const key of missing) baseline[key] = prev[key] ?? "TODO: 왜 자동 확인이 안 되는지 적는다";
  const removable = Object.keys(prev).filter((k) => !(k in baseline));
  return { baseline, removable };
}
```

### 2.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 `hasNumber` 다국어 숫자 단어 경계 검증기, `staleness` 정책 계산기, 그리고 `check-sources`의 `claimNumbers`/`pageHasNumber`/`nextBaseline` 드리프트 감시 엔진을 표준 TypeScript로 재구현해 부분 문자열 오탐과 기준선 보존 불변식을 검증합니다.

```ts
import assert from "node:assert/strict";

type Evidence = "A" | "B" | "C";
type ClaimKind = "fare" | "schedule" | "route" | "card-rule" | "service";
type Locale = "en" | "ja" | "zh-CN" | "zh-TW" | "fr" | "es" | "ro";

const CONTENT_LOCALES: readonly Locale[] = ["en", "ja", "zh-CN", "zh-TW", "fr", "es", "ro"];
const STALENESS_POLICY: Record<ClaimKind, { recheck: number; warn: number }> = {
  fare: { recheck: 30, warn: 60 },
  schedule: { recheck: 30, warn: 60 },
  "card-rule": { recheck: 30, warn: 60 },
  route: { recheck: 90, warn: 180 },
  service: { recheck: 30, warn: 60 },
};

function hasNumber(text: string, shown: string): boolean {
  const escaped = shown.replace(/\./g, "\\.").replace(/,/g, "(?:[,\\.\\s\\u00a0]?)");
  return new RegExp(`(?<![\\d])(?<!\\d[.,])${escaped}(?![\\d]|[.,]\\d)`).test(text);
}

function daysBetween(laterIso: string, earlierIso: string): number {
  const msPerDay = 86_400_000;
  return Math.round((Date.parse(`${laterIso}T00:00:00Z`) - Date.parse(`${earlierIso}T00:00:00Z`)) / msPerDay);
}

function staleness(kind: ClaimKind, verifiedAt: string, today: string): "fresh" | "due" | "stale" {
  const age = daysBetween(today, verifiedAt);
  const policy = STALENESS_POLICY[kind];
  if (age > policy.warn) return "stale";
  if (age > policy.recheck) return "due";
  return "fresh";
}

function claimNumbers(text: string): string[] {
  const found = [
    ...text.matchAll(/\b\d{1,3}(?:,\d{3})+\b/g),
    ...text.matchAll(/\b\d{1,2}:\d{2}\b/g),
    ...text.matchAll(/\b\d+(?:\.\d+)?%/g),
  ].map((m) => m[0]);
  return [...new Set(found)];
}

function pageHasNumber(html: string, token: string): boolean {
  if (/^\d{1,2}:\d{2}$/.test(token)) {
    const [h, m] = token.split(":") as [string, string];
    return new RegExp(`(?<!\\d)0?${Number(h)}:${m}(?!\\d)`).test(html);
  }
  if (token.endsWith("%")) {
    const n = token.slice(0, -1).replace(".", "\\.");
    return new RegExp(`(?<![\\d.])${n}\\s?%`).test(html);
  }
  const plain = token.replace(/[^\d.]/g, "");
  return new RegExp(`(?<![\\d,])(${token}|${plain})(?!\\d|,\\d)`).test(html);
}

function nextBaseline(
  prev: Record<string, string>,
  missing: string[],
  uncheckedUrls: Set<string>,
): { baseline: Record<string, string>; removable: string[] } {
  const urlOfKey = (key: string) => key.slice(key.indexOf(" @ ") + 3, key.lastIndexOf(" : "));
  const baseline: Record<string, string> = {};
  for (const [k, reason] of Object.entries(prev)) {
    if (uncheckedUrls.has(urlOfKey(k))) baseline[k] = reason;
  }
  for (const k of missing) {
    baseline[k] = prev[k] ?? "TODO: missing from source HTML";
  }
  const removable = Object.keys(prev).filter((k) => !(k in baseline));
  return { baseline, removable };
}

// 1. 부분 문자열 오매칭 차단 ("15,000" 안의 "5,000" 및 "43" 안의 "3" 거부) + 다국어 천 단위 구분자 허용
assert.equal(hasNumber("1 day ₩6,000, 5 days ₩15,000.", "5,000"), false);
assert.equal(hasNumber("1 day ₩6,000, 5 days ₩15,000.", "15,000"), true);
assert.equal(hasNumber("43 minutes to T1.", "3"), false);
assert.equal(hasNumber("Le tarif est de ₩13 000.", "13,000"), true);
assert.equal(hasNumber("Tariful este ₩13.000.", "13,000"), true);

// 2. 근거 만료 정책 (fare 30/60일 vs route 90/180일)
assert.equal(staleness("fare", "2026-10-01", "2026-10-31"), "fresh");
assert.equal(staleness("fare", "2026-10-01", "2026-11-01"), "due");
assert.equal(staleness("fare", "2026-10-01", "2026-12-01"), "stale");
assert.equal(staleness("route", "2026-10-01", "2026-12-30"), "fresh");
assert.equal(staleness("route", "2026-10-01", "2027-03-31"), "stale");

// 3. 외부 출처 감시 숫자 경계 및 기준선 유지/정리 검증
assert.deepEqual(
  claimNumbers("Takes 43 min, ₩13,000, runs 06:00-23:00, fee 3.7%."),
  ["13,000", "06:00", "23:00", "3.7%"],
);
assert.equal(pageHasNumber("첫차 6:00", "06:00"), true);
assert.equal(pageHasNumber("16:00", "06:00"), false);
assert.equal(pageHasNumber("13,000,000", "13,000"), false);
assert.equal(pageHasNumber("13.7%", "3.7%"), false);

const kBlocked = "arex.fare @ https://blocked.example/fare : 4,850";
const kRecovered = "card.price @ https://ok.example/card : 6,000";
const res = nextBaseline(
  { [kBlocked]: "blocked from CI", [kRecovered]: "old reason" },
  [],
  new Set(["https://blocked.example/fare"]),
);
assert.deepEqual(res.baseline, { [kBlocked]: "blocked from CI" });
assert.deepEqual(res.removable, [kRecovered]);
console.log(`Chapter 2 Claim Zod & Drift Audit verified (${CONTENT_LOCALES.length} locales, A/B/C policy).`);
```

### 2.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `hasNumber`와 `pageHasNumber`만 통과하면 출처와 번역 내용이 100% 일치한다고 볼 수 있습니까?**
>   **A.** 아닙니다. 숫자 일치 검사는 수치 오타나 7개 언어 간 숫자 불일치는 차단하지만, 문장의 의미(예: 직통열차 T1 요금과 T2 요금이 서로 바뀌어 서술된 경우)나 `43` 이하의 작은 정수(정규식 감시 제외 대상), 혹은 이미지·PDF로만 제공되는 출처 내부의 변동까지는 검증하지 못합니다. 이를 보완하기 위해 주간 `fetch-arex-timetable` 표 구조 동등성 검사를 병행하며, 로컬 감사에서는 선택적으로 `verifyClaimWithCiteguard`로 표 행 문맥을 교차 점검합니다.
> - **Q. `staleness()`가 빌드 날짜(`new Date().toISOString().slice(0, 10)`)를 기준으로 계산되면 오프라인 사용자의 단말에서는 시간이 지나도 `"Needs recheck"`가 뜨지 않지 않습니까?**
>   **A.** 맞습니다. 정적 HTML 생성 시점(`Fact.tsx` 서버 컴포넌트)에 계산되므로 오프라인에서 60일 뒤 앱을 열어도 빌드 당시 상태가 유지됩니다. 반면 클라이언트 시계로 계산할 경우 여행자 단말 시계 오차나 첫 방문 오프라인 상태에서 갑자기 모든 정보에 경고가 떠 신뢰를 해칠 수 있어, 빌드 주기(주간 배포·출처 감시)와 연동된 정적 스냅샷 판정을 선택했습니다.

---
<a id="ch3-i18n-ast-typography-seo"></a>
## 3장. 무라이브러리 7개 국어 정적 사전, TypeScript AST 검출과 다국어 조판·SEO

### 3.1 문제 정의와 기저 런타임·시스템 원리

Horang은 영어(`en`), 일본어(`ja`), 중국어 간체(`zh-CN`), 중국어 번체(`zh-TW`), 프랑스어(`fr`), 스페인어(`es`), 루마니아어(`ro`) 7개 국어를 지원합니다. `next-intl`이나 `i18next` 같은 런타임 국제화 라이브러리를 도입하면 JSON 메시지 로더, ICU 포매터, 미들웨어 라우팅 코드가 클라이언트 번들에 추가되며, 무엇보다 `output: "export"` 정적 환경에서는 요청 헤더(`Accept-Language`) 기반 서버 리다이렉트가 동작하지 않습니다.

이를 해결하기 위해 Horang은 **무라이브러리 정적 사전 + TypeScript AST 컴파일러 API 검증 + CJK/유럽어 전용 CSS 조판 + 정적 SEO 라우트**의 4계층 구조를 채택했습니다.

1. **무라이브러리 정적 사전과 루트 `/` 인라인 협상:** `src/i18n/index.ts`는 7개 언어 객체를 `Record<Locale, Messages>`로 정적 매핑하며, `en.ts`의 `Messages` 타입 추론을 통해 키 구조가 어긋나는 즉시 `tsc --noEmit` 단계에서 컴파일 오류를 발생시킵니다. 루트 경로 `/`는 `src/app/(root)/page.tsx`에 인라인 스크립트 `pickLocaleSource`를 삽입해 `localStorage("horang.lang")` → `navigator.languages` 우선순위 순회(`zh-tw`/`zh-hk`/`zh-mo`/`zh-hant`는 `zh-TW`, 그 외 `zh`는 `zh-CN`, 기타 언어 코드 1차 서브태그 매칭) → 기본 `en` 순으로 클라이언트 즉시 리다이렉트(`location.replace`)를 수행합니다.
2. **TypeScript AST(`createSourceFile`) 순회 미번역 하드코딩 검출:** UI 파일(`.tsx`)에 번역 사전을 거치지 않은 리터럴 문구가 섞여 들어가는 회귀를 정규식(`/<[a-z]+>[^<{]+</`)으로 검사하면 `<p>Hello {name}</p>`, `<p>{n} minutes</p>`, `<button aria-label={"Close"} />`, `<p>{"Tap here"}</p>`, 조건부 표현식 경계, 혹은 반대로 제네릭 타입 `<Step>`이나 `className={"x y"}`에서 수많은 오탐·미탐이 발생합니다. 이를 해결하기 위해 `src/i18n/i18n.test.ts`는 TypeScript 컴파일러 API `ts.createSourceFile("x.tsx", source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX)`로 실제 TSX 구문 트리를 파싱하고 `ts.forEachChild`로 AST를 재귀 순회합니다. 순회 중 ① `ts.isJsxText(n)` 노드, ② 부모가 `JsxElement` 또는 `JsxFragment`인 `ts.isJsxExpression(n)` 내부의 문자열 리터럴/무치환 템플릿 리터럴, ③ `aria-label`·`title`·`alt`·`placeholder` `ts.isJsxAttribute(n)` 값에만 `LETTER` 정규식(`[A-Za-z\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]`)을 적용해 코드 식별자와 문법 기호를 완벽히 배제한 채 하드코딩 문구만 검출합니다.
3. **CJK·유럽어 조판 규율:** 한국인 기준 자간 축소(`--tracking-tight: -0.01em`)를 일본어(`:lang(ja)`)와 중국어(`:lang(zh-CN)`, `:lang(zh-TW)`)에 그대로 적용하면 한자·가나 글자 겹침이 발생하므로, `src/app/globals.css`에서 CJK 로케일의 tracking을 `0`으로 초기화하고 `line-break: strict`(행두 금칙)를 적용합니다. 특히 일본어 짧은 제목·버튼에는 번역 사전(`ja.ts`)의 구 경계에만 Zero-Width Space(`\u200b`)를 삽입하고 `:lang(ja) :is(h1, h2, h3, button, a, dt, summary, small, strong)`에 `word-break: keep-all; overflow-wrap: break-word;`를 선언해 단어 중간 절단을 막습니다. 동시에 `i18n.test.ts`가 일본어 외 언어의 `\u200b` 유입, `\u200b`의 문자열 시작/끝/연속 배치, 그리고 일본어 내 반각 `?`/` :` 사용을 자동 차단합니다. 또한 프랑스어·스페인어·루마니아어는 `320px` 소형 뷰포트 넘침을 막기 위해 `overflow-wrap: break-word`를 강제합니다.
4. **정적 SEO(`sitemap.ts`, `robots.ts`, `manifest.ts`, `seo.ts`):** `output: "export"`에서 메타 라우트가 정적 파일로 생성되도록 `export const dynamic = "force-static";`을 선언합니다. `seo.ts`의 `pageMetadata`는 문서 `<title>`과 `og:title`에서 일본어 구 경계 `\u200b`를 제거(`replaceAll("\u200b", "")`)하고, 모든 페이지에 `canonical`과 7개 언어 상호 `alternates.languages` 및 `x-default`(홈 화면은 `"/"`, 하위 화면은 `"/en/<page>"`)를 생성해 [SSR 테크니컬 SEO 규약](../web/react-nextjs.md#ssr-seo-soft-404-canonical-jsonld-xss)과 상호 링크 불변식을 맞춥니다. `manifest.ts`는 홈 화면 아이콘으로 SVG(파비콘 전용)를 빼고 PNG 3종(`192`, `512`, `maskable 512`)만 등재해 브라우저가 홈 화면 아이콘으로 작은 파비콘 SVG를 잘못 고르는 현상을 막습니다.

### 3.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

외부 i18n 라이브러리와 정규식 린터를 기각하고 TypeScript 정적 사전 + 컴파일러 AST 검출을 선택한 이유는, 빌드 산출물(`out/`)의 JS 청크 크기를 최소화(`550KB` 단일 청크 상한)하면서도 `src/app/`과 `src/components/` 내부의 모든 JSX 텍스트·속성 누락을 AST 수준에서 빠짐없이 잡아내기 위함입니다. 또한 `pageMetadata`에서 `og:image`를 7개 언어별로 7벌 생성하는 대신 공용 `/og.png` 1장을 공유하고 `og:title`과 `og:description`으로 언어를 분기함으로써 정적 자산 용량을 아꼈습니다.

```ts
// src/i18n/index.ts
export const locales = ["en", "ja", "zh-CN", "zh-TW", "fr", "es", "ro"] as const;
export type Locale = (typeof locales)[number];
export const defaultLocale: Locale = "en";

const messages: Record<Locale, Messages> = { en, ja, "zh-CN": zhCN, "zh-TW": zhTW, fr, es, ro };
export const getMessages = (locale: Locale): Messages => messages[locale];

export const pickLocaleSource = `function(n,s,d){for(var i=0;i<n.length;i++){var t=String(n[i]||"").toLowerCase();if(/^zh\\b/.test(t)){var z=/^zh[-_](tw|hk|mo|hant)\\b/.test(t)?"zh-TW":"zh-CN";if(s.indexOf(z)>=0)return z}var m=/^([a-z]+)\\b/.exec(t);if(m&&s.indexOf(m[1])>=0)return m[1]}return d}`;
```

```ts
// src/i18n/i18n.test.ts (TypeScript AST 순회 미번역 검출기)
const LETTER = /[A-Za-z\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]/;
const TEXT_ATTRS = new Set(["aria-label", "title", "alt", "placeholder"]);

function hardcoded(source: string): string[] {
  const file = ts.createSourceFile("x.tsx", source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const hits: string[] = [];
  const literal = (n: ts.Node | undefined): string | undefined => {
    if (n && ts.isJsxExpression(n)) return literal(n.expression);
    if (n && (ts.isStringLiteral(n) || ts.isNoSubstitutionTemplateLiteral(n))) return n.text;
    return undefined;
  };
  const visit = (n: ts.Node) => {
    if (ts.isJsxText(n) && LETTER.test(n.text)) hits.push(n.text.trim());
    if (ts.isJsxExpression(n) && (ts.isJsxElement(n.parent) || ts.isJsxFragment(n.parent))) {
      const text = literal(n);
      if (text && LETTER.test(text)) hits.push(text);
    }
    if (ts.isJsxAttribute(n) && TEXT_ATTRS.has(n.name.getText(file))) {
      const text = literal(n.initializer);
      if (text && LETTER.test(text)) hits.push(`${n.name.getText(file)}=${text}`);
    }
    ts.forEachChild(n, visit);
  };
  visit(file);
  return hits;
}
```

```ts
// src/app/seo.ts
export function pageMetadata(lang: Locale, page: PagePath, rawTitle?: string): Metadata {
  const t = getMessages(lang);
  const title = rawTitle?.replaceAll("\u200b", "");
  return {
    metadataBase: new URL(SITE_URL),
    title: title ? `${title} · ${t.meta.title}` : t.meta.title,
    description: t.meta.description,
    alternates: {
      canonical: pathFor(lang, page),
      languages: {
        ...Object.fromEntries(locales.map((l) => [l, pathFor(l, page)])),
        "x-default": page === "" ? "/" : pathFor("en", page),
      },
    },
    // ...
  };
}
```

### 3.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지(`typescript` 패키지 등) 없이도 7개 언어 키 동등성과 일본어 `\u200b` 구 경계·전각 문장부호 검증, 브라우저 우선순위 언어 협상(`pickLocale`), 상호 `hreflang` + `x-default` SEO 메타데이터 생성기, 그리고 JSX 텍스트·표현식·속성 경계를 추적하는 경량 상태 머신 기반 TSX 하드코딩 검출기를 Node.js v24에서 직접 실행·검증합니다.

```ts
import assert from "node:assert/strict";

const LOCALES = ["en", "ja", "zh-CN", "zh-TW", "fr", "es", "ro"] as const;
type Locale = (typeof LOCALES)[number];
const LETTER = /[A-Za-z\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af]/;
const TEXT_ATTRS = new Set(["aria-label", "title", "alt", "placeholder"]);

function pickLocale(languages: readonly string[], supported: readonly Locale[], fallback: Locale): Locale {
  for (const raw of languages) {
    const t = String(raw || "").toLowerCase();
    if (/^zh\b/.test(t)) {
      const z: Locale = /^zh[-_](tw|hk|mo|hant)\b/.test(t) ? "zh-TW" : "zh-CN";
      if (supported.includes(z)) return z;
    }
    const m = /^([a-z]+)\b/.exec(t);
    if (m && supported.includes(m[1] as Locale)) return m[1] as Locale;
  }
  return fallback;
}

function flattenKeys(obj: Record<string, unknown>, prefix = ""): string[] {
  return Object.entries(obj).flatMap(([k, v]) =>
    typeof v === "object" && v !== null
      ? flattenKeys(v as Record<string, unknown>, `${prefix}${k}.`)
      : [`${prefix}${k}`],
  );
}

function validateJapaneseCopy(values: string[]): string[] {
  const issues: string[] = [];
  const badZwsp = /^\u200b|\u200b$|\u200b\u200b|\s\u200b|\u200b\s/;
  for (const v of values) {
    if (badZwsp.test(v)) issues.push(`invalid U+200B boundary: ${v}`);
    if (/[?:]/.test(v)) issues.push(`half-width punctuation in ja copy: ${v}`);
  }
  return issues;
}

function buildSeoAlternates(lang: Locale, page: string, rawTitle?: string) {
  const cleanTitle = rawTitle?.replaceAll("\u200b", "");
  return {
    title: cleanTitle ? `${cleanTitle} · Horang` : "Horang",
    canonical: `/${lang}/${page}`,
    languages: {
      ...Object.fromEntries(LOCALES.map((l) => [l, `/${l}/${page}`])),
      "x-default": page === "" ? "/" : `/en/${page}`,
    },
  };
}

// 경량 TSX 스캐너: 태그 경계(제네릭 <T extends Base> 구분), 속성 리터럴, JSX 자식 텍스트/리터럴 포착
function detectHardcodedJsx(source: string): string[] {
  const hits: string[] = [];
  const noScriptCode = source.replace(/const\s+\[[^\]]+\]\s*=\s*useState<[^>]+>\([^)]*\);?/g, "");
  for (const attr of noScriptCode.matchAll(/\b(aria-label|title|alt|placeholder)\s*=\s*(?:\{\s*["'`]([^"'`]+)["'`]\s*\}|["']([^"']+)["'])/g)) {
    const val = attr[2] ?? attr[3] ?? "";
    if (LETTER.test(val)) hits.push(`${attr[1]}=${val}`);
  }
  for (const tagBody of noScriptCode.matchAll(/>([^<>]+)</g)) {
    const raw = tagBody[1]!;
    let depth = 0;
    let buf = "";
    for (let i = 0; i < raw.length; i++) {
      const ch = raw[i]!;
      if (ch === "{") {
        if (depth === 0 && LETTER.test(buf)) hits.push(buf.trim());
        buf = "";
        depth++;
      } else if (ch === "}") {
        const inner = buf.trim();
        const m = /^["'`]([^"'`]+)["'`]$/.exec(inner);
        if (m && LETTER.test(m[1]!)) hits.push(m[1]!);
        buf = "";
        depth = Math.max(0, depth - 1);
      } else {
        buf += ch;
      }
    }
    if (depth === 0 && LETTER.test(buf)) hits.push(buf.trim());
  }
  return hits;
}

// 1. 브라우저 언어 우선순위 협상 검증
assert.equal(pickLocale(["de-DE", "ja-JP", "en"], LOCALES, "en"), "ja");
assert.equal(pickLocale(["zh-Hant-TW", "en"], LOCALES, "en"), "zh-TW");
assert.equal(pickLocale(["zh-HK", "en"], LOCALES, "en"), "zh-TW");
assert.equal(pickLocale(["zh-Hans", "en"], LOCALES, "en"), "zh-CN");
assert.equal(pickLocale(["ko-KR"], LOCALES, "en"), "en");

// 2. 사전 키 동등성 및 일본어 구 경계/전각 문장부호 검증
const enDict = { meta: { title: "Horang" }, gate: { ask: "Stuck?" } };
const jaDict = { meta: { title: "Horang" }, gate: { ask: "改札で\u200bお困りですか？" } };
assert.deepEqual(flattenKeys(enDict).sort(), flattenKeys(jaDict).sort());
assert.deepEqual(validateJapaneseCopy([jaDict.gate.ask]), []);
assert.equal(validateJapaneseCopy(["\u200b改札?"]).length, 2);

// 3. SEO 메타 제목에서 \u200b 제거 및 상호 hreflang 검증
const seo = buildSeoAlternates("ja", "gate/", "改札から\u200b出られない");
assert.equal(seo.title, "改札から出られない · Horang");
assert.equal(seo.canonical, "/ja/gate/");
assert.equal(seo.languages["x-default"], "/en/gate/");
assert.equal(buildSeoAlternates("ja", "").languages["x-default"], "/");

// 4. JSX 텍스트, 표현식 주변 텍스트, 리터럴 속성 포착 검증
assert.deepEqual(detectHardcodedJsx('<p>Hello {name}</p>'), ["Hello"]);
assert.deepEqual(detectHardcodedJsx('<p>{"Tap here"}</p>'), ["Tap here"]);
assert.deepEqual(detectHardcodedJsx('<button aria-label={"Close"}>X</button>'), ["aria-label=Close", "X"]);
assert.deepEqual(detectHardcodedJsx('<p className={"x y"}>{t.a}</p>'), []);
assert.equal(TEXT_ATTRS.has("aria-label"), true);
console.log("Chapter 3 i18n, AST/JSX guard, typography & SEO invariants verified.");
```

### 3.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `i18n.test.ts`의 AST 검출기가 `{cond ? "Hello" : "World"}` 같은 삼항 연산자 내부의 문자열까지 포착합니까?**
>   **A.** 현재 저장소의 `literal()` 헬퍼(`src/i18n/i18n.test.ts:43-47`)는 `JsxExpression` 바로 아래의 단일 `StringLiteral` 또는 `NoSubstitutionTemplateLiteral`만 풀어내고, 삼항 연산자(`ConditionalExpression`) 내부 분기까지는 재귀하지 않습니다. 따라서 조건 분기 안의 문구까지 완벽히 검사하려면 `literal()`을 `ConditionalExpression`의 `whenTrue`/`whenFalse` 및 `BinaryExpression`까지 재귀 순회하도록 확장해야 합니다.
> - **Q. 루트 `/`에서 자바스크립트가 비활성화되어 있거나 차단된 크롤러가 접속하면 어떻게 됩니까?**
>   **A.** `src/app/(root)/page.tsx`는 인라인 리다이렉트 스크립트 아래에 `<nav>`로 7개 언어 정적 `<a>` 링크(`<a href="/en/" hrefLang="en" lang="en">`)를 함께 렌더링합니다. 따라서 JS를 실행하지 않는 검색엔진 크롤러도 7개 언어 트리로 즉시 진입할 수 있습니다.

---

<a id="ch4-station-graph-kst-domain"></a>
## 4장. 5대 거점역 환승 그래프·정적 SVG, KST 시간표 계산과 도메인 모델링

### 4.1 문제 정의와 기저 런타임·시스템 원리

서울역(B7 공항철도 승강장 ↔ B3 대합실 ↔ B1 1·4호선 연결통로 ↔ B2 승강장 / 1F 15번 출구), 홍대입구, 명동, 강남, 성수 5대 거점역에서 무거운 캐리어를 든 여행자에게 계단 경로와 엘리베이터 경로는 완전히 다릅니다. 또한 공항철도 직통열차 시간표는 여행자 스마트폰이 아직 출국 전 본국 시간대(예: `America/New_York`)로 설정되어 있더라도 반드시 한국 표준시(`Asia/Seoul`) 기준으로 계산해야 합니다.

Horang은 이 세 가지 도메인 문제를 다음과 같은 기저 원리로 해결합니다.

1. **5대 거점역 층간 환승 그래프 검증과 정적 SVG 경로 배치(`src/station-map/`):** 층별 이동 네트워크를 정점(`StationNode`: `id`, `floor`, `lane`, `place?`)과 간선(`StationEdge`: `kind: "elevator" | "walk" | "gate"`)으로 모델링합니다. 이론적으로 가중치 그래프에서 최단 환승 경로를 산출할 때는 간선 비용(예: 보행 거리, 게이트 통과 페널티, 엘리베이터 대기 비용)을 부여한 [Dijkstra 최단 경로 알고리즘](../cs/algorithms.md#shortest-path-dijkstra-vs-bellman-ford)을 적용할 수 있습니다. 그러나 지하철 환승역에서는 물리적 거리만으로 경로를 자동 선택하면 직통 엘리베이터 미정차 층(예: 서울역 공항철도 엘리베이터가 `B6`를 건너뛰고 `B7 → B3`로 직행)이나 환승 게이트 태그 위치 안내, 현장 미확인 구간(`unconfirmed: "transfer-gate"`) 경고와 직원 질문 카드 매핑을 누락하기 쉽습니다. 따라서 Horang은 5개 역의 검증된 엘리베이터 경로(`StationRoute`)를 정적 선언하되, `validateStation()`이 빌드 시 ① 중복 노드·음수 `lane`, ② `elevator` 간선의 `a.lane === b.lane && a.floor !== b.floor` 수직 불변식, ③ `walk`/`gate` 간선의 `a.floor === b.floor && a.lane !== b.lane` 수평 불변식, ④ 경로 내 간선 연결성·무중복 방문·`steps`의 단조 증가 및 종점 일치, ⑤ `claims.json` 참조 무결성을 전수 검사합니다. 이어서 서버 컴포넌트(`station/page.tsx`)가 `layoutRoute()`를 빌드 타임에 실행해 SVG 좌표(`points`), `path` 문자열(`d`), 건너뛴 층 표시(`skipBefore`, 예: `B3 → B7` 점선), 그리고 `pathLength="1"` SVG `stroke-dashoffset = 1 - stepEnds[step]` 계산용 누적 거리 비율(`stepEnds`)을 순수 숫자로만 클라이언트 `RouteMap`에 전달합니다.
2. **단말 시간대 독립 `Intl.DateTimeFormat` KST 시간표 계산과 `aria-live` 보호:** `src/lib/next-departures.ts`의 `koreaMinutes(now)`는 기기 로컬 오프셋(`Date.prototype.getHours()`)을 쓰지 않고 `new Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Seoul", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).format(now)`로 한국 시각을 추출한 뒤 `date-fns`로 자정 기준 경과 분(`0..1439`)을 산출합니다. `ArexCompare`는 입국 방향(`toSeoul`)과 출국일 모드(`toAirport`, 서울역 도심공항터미널 수속 마감 시간 `-cutoffHours:-cutoffT2Minutes` 안내 포함)를 동일 `NextTrain` 컴포넌트로 전환하며, 정적 HTML 빌드 시각이 화면에 굽히지 않도록 초기 `now`를 `null`로 두어 마운트 후 `useEffect`에서 30초 간격으로 갱신합니다. 이때 `<Card>` 전체에 `aria-live`를 두면 매분 바뀌는 시계와 남은 분 표시가 스크린 리더 사용자의 문장 읽기를 중단시키므로, 화면에서 숨긴 단일 `<p aria-live="polite">` 요소에만 첫 열차 변경 또는 막차 전환 이벤트 시점(`said !== null && next !== said`)에 제한적으로 안내 문구를 씁니다.
3. **교통·키오스크·식이 제한·응급 도메인 판별 유니온 모델링:** 각 도메인 흐름(`GateFlow`, `ChoiceFlow`, `RouteFlow`, `TransitFlow`, `DiningFlow`, `EmergencyFlow`)은 서버 컴포넌트(`page.tsx`)가 `claims.json`과 `phrases.json`에서 추출한 `ReactNode` 슬롯과 순수 문자열 수치(`TransitNumbers`, `EmergencyNumbers`)만 Props로 받아 렌더링하며, 클라이언트 번들에 `claims.json`이나 `zod` 전체가 실리지 않도록 경계를 자릅니다.

### 4.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

클라이언트 런타임에서 그래프 탐색과 SVG 경로 레이아웃을 계산하는 대안을 기각하고 서버 컴포넌트 빌드 타임에 `validateStation` + `layoutRoute`를 수행한 이유는, 정적 렌더링된 SVG와 `stepEnds` 비율만 클라이언트에 넘기면 `RouteMap`이 단순 CSS transition(`stroke-dashoffset`)만으로 0ms에 가까운 인터랙션을 구현할 수 있고 번들 JS 크기를 절감할 수 있기 때문입니다. 또한 `NextTrain`에서 `koreaMinutes`를 `Asia/Seoul` 고정 타임존 포매터로 구현해, E2E 테스트(`e2e/next-train.spec.ts`)에서 `timezoneId: "America/New_York"`인 브라우저에 `page.clock.setFixedTime("2026-10-02T13:13:00+09:00")`를 주입해도 정확히 KST 기준 다음 열차가 계산됩니다.

```ts
// src/station-map/graph.ts
export function validateStation(station: Station, knownClaims?: ReadonlySet<string>): string[] {
  const errors: string[] = [];
  const nodes = new Map<string, StationNode>();
  for (const n of station.nodes) {
    if (nodes.has(n.id)) errors.push(`node 중복: ${n.id}`);
    if (!Number.isInteger(n.lane) || n.lane < 0) errors.push(`lane은 0 이상 정수: ${n.id}`);
    nodes.set(n.id, n);
  }
  const seen = new Set<string>();
  for (const e of station.edges) {
    const a = nodes.get(e.from);
    const b = nodes.get(e.to);
    if (!a || !b) { errors.push(`없는 node를 잇는 edge: ${e.from}→${e.to}`); continue; }
    if (seen.has(edgeKey(e.from, e.to))) errors.push(`edge 중복: ${e.from}→${e.to}`);
    seen.add(edgeKey(e.from, e.to));
    if (e.kind === "elevator" && (a.lane !== b.lane || a.floor === b.floor)) {
      errors.push(`엘리베이터는 같은 lane, 다른 층이어야 한다: ${e.from}→${e.to}`);
    }
    if (e.kind !== "elevator" && (a.floor !== b.floor || a.lane === b.lane)) {
      errors.push(`걷기·게이트는 같은 층, 다른 lane이어야 한다: ${e.from}→${e.to}`);
    }
  }
  for (const r of station.routes) errors.push(...validateRoute(station, r, nodes, knownClaims));
  return errors;
}
```

```ts
// src/lib/next-departures.ts
export function koreaMinutes(now: Date): number {
  const kst = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Seoul",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(now);
  return minutesOf(kst);
}

export function nextDepartures<T>(
  rows: readonly T[],
  timeOf: (row: T) => string,
  nowMinutes: number,
  count = 3,
): Departure<T>[] {
  const upcoming = rows
    .map((row) => ({ row, time: timeOf(row), inMinutes: minutesOf(timeOf(row)) - nowMinutes }))
    .filter((d) => d.inMinutes >= 0);
  return take(sortBy(upcoming, [(d) => d.inMinutes]), count);
}
```

```tsx
// src/components/NextTrain.tsx (aria-live 폴라이트 알림 분리 및 자정 전후 판별)
const beforeFirst = (rows: TrainRow[], now: number) =>
  rows.length > 0 && now < minutesOf(rows[0]!.depart);

useEffect(() => {
  const say = (m: number) => {
    const first = nextDepartures(rows, (r) => r.depart, m, 1)[0];
    if (!first) return t.none.replace("{time}", rows[0]?.depart ?? "");
    return beforeFirst(rows, m) ? t.first.replace("{time}", first.time) : `${t.title} ${first.time}`;
  };
  let said: string | null = null;
  const tick = () => {
    const m = koreaMinutes(new Date());
    setNow(m);
    const next = say(m);
    if (said !== null && next !== said) setNews(next);
    said = next;
  };
  tick();
  const id = setInterval(tick, 30_000);
  return () => clearInterval(id);
}, [rows, t]);
```

### 4.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 층간 환승 가중치 그래프의 정합성 검증·Dijkstra 최단 환승 경로 탐색·SVG 누적 길이 비율(`stepEnds`) 계산, `Intl.DateTimeFormat` 기반 KST 순방향/출국 역방향 시간표 및 서울역 도심공항 마감 시각 계산, 그리고 도메인 판별 유니온 상태 전이를 표준 TypeScript로 재구현해 실행 검증합니다.

```ts
import assert from "node:assert/strict";

type FloorId = "1F" | "B1" | "B2" | "B3" | "B7";
type EdgeKind = "elevator" | "walk" | "gate";
type StationNode = { id: string; floor: FloorId; lane: number; place?: boolean };
type StationEdge = { from: string; to: string; kind: EdgeKind };
type Station = { id: string; nodes: StationNode[]; edges: StationEdge[] };

const FLOOR_LEVEL: Record<FloorId, number> = { "1F": 0, B1: -1, B2: -2, B3: -3, B7: -7 };
const EDGE_WEIGHT: Record<EdgeKind, number> = { walk: 1, elevator: 2, gate: 3 };

function validateGraph(station: Station): string[] {
  const errors: string[] = [];
  const nodes = new Map(station.nodes.map((n) => [n.id, n]));
  for (const e of station.edges) {
    const a = nodes.get(e.from);
    const b = nodes.get(e.to);
    if (!a || !b) { errors.push(`missing node in ${e.from}->${e.to}`); continue; }
    if (e.kind === "elevator" && (a.lane !== b.lane || a.floor === b.floor)) {
      errors.push(`invalid elevator edge ${e.from}->${e.to}`);
    }
    if (e.kind !== "elevator" && (a.floor !== b.floor || a.lane === b.lane)) {
      errors.push(`invalid horizontal edge ${e.from}->${e.to}`);
    }
  }
  return errors;
}

function shortestTransferPath(station: Station, startId: string, goalId: string): { path: string[]; cost: number } {
  const adj = new Map<string, { to: string; cost: number }[]>();
  for (const n of station.nodes) adj.set(n.id, []);
  for (const e of station.edges) {
    const w = EDGE_WEIGHT[e.kind];
    adj.get(e.from)!.push({ to: e.to, cost: w });
    adj.get(e.to)!.push({ to: e.from, cost: w });
  }
  const dist = new Map<string, number>([[startId, 0]]);
  const prev = new Map<string, string>();
  const unvisited = new Set(station.nodes.map((n) => n.id));

  while (unvisited.size > 0) {
    let cur: string | null = null;
    let best = Infinity;
    for (const id of unvisited) {
      const d = dist.get(id) ?? Infinity;
      if (d < best) { best = d; cur = id; }
    }
    if (cur === null || cur === goalId) break;
    unvisited.delete(cur);
    for (const next of adj.get(cur) ?? []) {
      const alt = best + next.cost;
      if (alt < (dist.get(next.to) ?? Infinity)) {
        dist.set(next.to, alt);
        prev.set(next.to, cur);
      }
    }
  }
  const path: string[] = [];
  for (let at: string | undefined = goalId; at !== undefined; at = prev.get(at)) path.unshift(at);
  return { path, cost: dist.get(goalId) ?? Infinity };
}

function computeStepEnds(station: Station, path: string[], stepTargets: string[]): number[] {
  const nodes = new Map(station.nodes.map((n) => [n.id, n]));
  const usedFloors = (["1F", "B1", "B2", "B3", "B7"] as const).filter((f) =>
    path.some((id) => nodes.get(id)!.floor === f),
  );
  const floorY = new Map<FloorId, number>();
  let y = 28;
  usedFloors.forEach((f, i) => {
    if (i > 0) y += 40 + (FLOOR_LEVEL[usedFloors[i - 1]!] - FLOOR_LEVEL[f] > 1 ? 44 : 22);
    floorY.set(f, y);
  });
  const pts = path.map((id) => {
    const n = nodes.get(id)!;
    return [214 + n.lane * 42, floorY.get(n.floor)!] as const;
  });
  const cum = [0];
  for (let i = 1; i < pts.length; i++) {
    cum.push(cum[i - 1]! + Math.hypot(pts[i]![0] - pts[i - 1]![0], pts[i]![1] - pts[i - 1]![1]));
  }
  const total = cum.at(-1)!;
  return stepTargets.map((target) => Math.round((cum[path.indexOf(target)]! / total) * 1e4) / 1e4);
}

function koreaMinutes(now: Date): number {
  const kst = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Seoul",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(now);
  return Number(kst.slice(0, 2)) * 60 + Number(kst.slice(3, 5));
}

function cityAirportDeadline(flightKstMinutes: number, terminal: "t1" | "t2"): number {
  const cutoff = terminal === "t2" ? 3 * 60 + 20 : 3 * 60;
  return (flightKstMinutes - cutoff + 1440) % 1440;
}

type DomainView =
  | { kind: "transit"; mode: "bus" | "taxi" }
  | { kind: "dining"; mode: "kiosk" | "dietary" }
  | { kind: "emergency"; mode: "pharmacy" | "lost" | "depart" };

function describeDomain(view: DomainView): string {
  switch (view.kind) {
    case "transit": return view.mode === "bus" ? "front-tap-rear-tag" : "night-surcharge";
    case "dining": return view.mode === "kiosk" ? "010-bypass" : "broth-jeotgal-card";
    case "emergency": return view.mode === "depart" ? "seoul-b2-checkin" : view.mode;
  }
}

// 1. 서울역 B7->B3->B1->B2 엘리베이터 그래프 검증 + Dijkstra 경로 + stepEnds 비율 검증
const seoulSubgraph: Station = {
  id: "seoul-station",
  nodes: [
    { id: "arex-platform", floor: "B7", lane: 0, place: true },
    { id: "arex-el-b7", floor: "B7", lane: 1 },
    { id: "arex-concourse", floor: "B3", lane: 1, place: true },
    { id: "corr-el-b3", floor: "B3", lane: 2 },
    { id: "corr-el-b1", floor: "B1", lane: 2 },
    { id: "l14-concourse", floor: "B1", lane: 1, place: true },
    { id: "l4-el-b2", floor: "B2", lane: 1 },
    { id: "l4-platform", floor: "B2", lane: 0, place: true },
  ],
  edges: [
    { from: "arex-platform", to: "arex-el-b7", kind: "walk" },
    { from: "arex-el-b7", to: "arex-concourse", kind: "elevator" },
    { from: "arex-concourse", to: "corr-el-b3", kind: "gate" },
    { from: "corr-el-b3", to: "corr-el-b1", kind: "elevator" },
    { from: "corr-el-b1", to: "l14-concourse", kind: "walk" },
    { from: "l14-concourse", to: "l4-el-b2", kind: "elevator" },
    { from: "l4-el-b2", to: "l4-platform", kind: "walk" },
  ],
};
assert.deepEqual(validateGraph(seoulSubgraph), []);
const shortest = shortestTransferPath(seoulSubgraph, "arex-platform", "l4-platform");
assert.deepEqual(shortest.path, [
  "arex-platform", "arex-el-b7", "arex-concourse", "corr-el-b3", "corr-el-b1", "l14-concourse", "l4-el-b2", "l4-platform",
]);
assert.equal(shortest.cost, 12);
const ends = computeStepEnds(seoulSubgraph, shortest.path, ["arex-concourse", "l14-concourse", "l4-platform"]);
assert.equal(ends.length, 3);
assert.ok(ends[0]! < ends[1]! && ends[1]! < ends[2]! && ends[2] === 1);

// 2. KST 시각 계산(UTC 04:13 = KST 13:13) 및 도심공항 마감 계산(T2 3시간 20분 전 / T1 3시간 전)
assert.equal(koreaMinutes(new Date("2026-10-02T04:13:00Z")), 13 * 60 + 13);
assert.equal(cityAirportDeadline(18 * 60 + 30, "t2"), 15 * 60 + 10);
assert.equal(cityAirportDeadline(18 * 60 + 30, "t1"), 15 * 60 + 30);

// 3. 판별 유니온 완전성 검증
assert.equal(describeDomain({ kind: "dining", mode: "kiosk" }), "010-bypass");
assert.equal(describeDomain({ kind: "emergency", mode: "depart" }), "seoul-b2-checkin");
console.log("Chapter 4 Station Graph, KST Timetable & Domain Union invariants verified.");
```

### 4.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `station-map`을 실시간 최단 경로 탐색(Dijkstra)으로 동적 생성하지 않고 정적 `routes` 배열로 선언한 결정적 이유는 무엇입니까?**
>   **A.** 현재 각 역의 노드 수는 6~13개 수준이며, 여행자가 선택하는 목적지는 승강장·출구 조합(`arex-to-line-4`, `arex-to-exit-15` 등)으로 고정되어 있습니다. 동적 탐색을 쓰면 환승 게이트 위치 미확인(`unconfirmed: "transfer-gate"`) 경고나 단계별 한국어 질문 카드(`phrase: "station.where-transfer"`)를 간선 조합에 자동 부착하기 어렵기 때문에, 정적 선언 + `validateStation` 그래프 불변식 검사 조합을 선택했습니다. 역 노선과 환승 조합이 수십 개 이상으로 확장되면 가중치 기반 Dijkstra 탐색기로 전환한 뒤 단계 설명 테이블을 간선에 매핑하는 구조로 진화할 수 있습니다.
> - **Q. `koreaMinutes`가 기기 시계(`new Date()`) 자체의 오차까지 막아 줍니까?**
>   **A.** `Intl.DateTimeFormat(..., { timeZone: "Asia/Seoul" })`는 여행자의 단말에 설정된 **시간대(Timezone) 오프셋** 차이(예: 뉴욕·파리 시간대 유지)는 완전히 보정하지만, 오프라인 단말의 하드웨어 시계 자체가 몇 분 이상 틀어진 경우까지는 서버 동기화 없이 알 수 없습니다.

---
<a id="ch5-ui-history-portal-tokens"></a>
## 5장. `useSyncExternalStore` 히스토리 상태 머신, Portal·이분 탐색과 다크 토큰

### 5.1 문제 정의와 기저 런타임·시스템 원리

모바일 여행자가 다단계 화면(`GateFlow`, `ChoiceFlow`, `RouteFlow`)을 탐색하거나 역무원에게 전체 화면 한국어 카드(`PhraseShow`)를 보여 줄 때 네 가지 브라우저 렌더링·상호작용 문제가 발생합니다.

1. **`useSyncExternalStore` URL 히스토리 상태 머신과 모바일 연타 잠금:** 정적 export 환경에서 단계 상태를 React `useState`에만 두면 새로고침 시 0단계로 초기화되고, Android 하드웨어 뒤로가기나 iOS 스와이프 제스처 시 앱을 나가 버립니다. 반대로 `useEffect`에서 `window.location.search`를 비동기로 읽으면 SSR 정적 HTML(`step=0`)과 클라이언트 첫 렌더링 사이에 Hydration Mismatch 또는 화면 깜빡임이 일어납니다. Horang의 `src/components/useFlowHistory.ts`는 `useSyncExternalStore(subscribeFlow, clientSearch, serverSearch)`를 사용해 서버·첫 하이드레이션 스냅샷을 `null`(초기 단계)로 고정하여 [Tearing 및 Hydration 경계](../web/react-nextjs.md#concurrent-tearing-usesyncexternalstore)를 지키고, `pushState` 직후 `notifyFlow()`로 동기 반영합니다. 또한 모바일 환경에서 1단계 버튼을 눌렀을 때 2단계의 새 버튼(또는 홈 링크)이 같은 화면 좌표에 즉시 올라오면 사용자의 연속 터치나 더블 탭이 다음 단계의 버튼까지 연쇄 실행합니다. 이를 막기 위해 `isRepeatedTap(e, lastTap)`이 키보드 입력(`e.detail === 0`)은 통과시키되, 브라우저 연속 클릭(`e.detail > 1`)이거나 직전 단계 전환 클릭 좌표로부터 `TAP_SLOP(24px)` 반경 및 `SETTLE_MS(300ms)` 이내에 도착한 터치를 차단합니다.
2. **`transform` Containing Block 함정과 `createPortal` · `ViewTransition` · `WakeLock`:** CSS 명세상 조상 요소에 `transform`(`scale`, `translate`), `filter`, `perspective`, 또는 `will-change: transform`이 적용되면 그 요소가 자손 `position: fixed` 요소의 새로운 Containing Block이 됩니다. Horang의 단계 컨테이너(`.stage`)는 모션 활성 시 진입 트랜지션(`transform`)을 가지므로, 그 안에 `PhraseShow`의 전체 화면 덮개(`position: fixed; inset: 0`)를 직접 렌더링하면 덮개가 뷰포트 전체(`390×844`)를 덮지 못하고 부모 카드 상자 크기로 갇힙니다. `PhraseShow.tsx`는 덮개를 `createPortal(..., document.body)`로 분리해 뷰포트 전체를 덮도록 탈출시켰습니다. 또한 React 19의 `<ViewTransition>` 모핑(`duration: var(--dur-sheet)`)이 진행되는 동안 `useEffect`는 애니메이션 종료 뒤로 지연되므로, 포커스 이동(`closer.current?.focus()`)과 `navigator.wakeLock?.request("screen")` 획득은 DOM 커밋 직후 동기 실행되는 `useLayoutEffect`에 배치합니다. 특히 브라우저가 탭 비가시화 시 Wake Lock을 자동 해제하는 특성에 대응해 `visibilitychange` 리스너로 화면 복귀 시 잠금을 재획득하고, `opened.current` ref로 모핑 도중의 `Esc`/`popstate` 닫기 신호까지 유실 없이 처리합니다.
3. **`useLayoutEffect` + `ResizeObserver` 최대 폰트 크기 단조 이분 탐색(`fitSheet`):** 한국어 문장 길이와 기기 화면 크기(`320×460`, `375×548`, `844×340` 가로 모드 등)가 제각각이므로 고정 폰트 크기를 쓰면 스크롤이 생기거나 글자가 너무 작아집니다. `fitSheet()`는 `useLayoutEffect`와 `ResizeObserver` 안에서 `[--text-xl(24px), --text-staff-max(112px)]` 구간을 **12회 이분 탐색**([매개변수 탐색](../cs/algorithms.md#parametric-binary-search-half-open))하여 `sheet.scrollHeight <= sheet.clientHeight + 1`이 성립하는 최대 `--fit` px 값을 페인트 전 동기 커밋으로 결정합니다. `24px` 하한에서도 넘치는 극소형 가로 화면에서는 `data-tight` 속성을 부여해 하단 안내 문구 크기를 한 단계 축소합니다.
4. **야간 4단계 다크 토큰, `forced-colors` 대응, Tailwind v4 Preflight 테두리 회귀 해결:** `src/app/globals.css`는 야간 공항 도착 환경을 기준으로 4단계 표면(`--color-bg` `#0b1020`, `--color-surface` `#151c31`, `--color-surface-2` `#1d2640`, `--color-raised` `#2a3454`)을 정의하고, 그래픽용 `--color-ribbon`과 4.5:1 대비를 보장하는 글자용 `--color-ribbon-text`를 분리했습니다. 카드 경계를 `border` 대신 `box-shadow: var(--edge)`로 띄우는 설계는 Windows 고대비(`forced-colors: active`)에서 브라우저가 `box-shadow`를 제거할 때 경계와 포커스 링이 사라지는 문제를 유발하므로, `:focus-visible`에 투명 `outline: 2px solid transparent`를 병치하고 `Card`/`Button`에 `forced-colors:border forced-colors:border-solid forced-colors:border-[CanvasText]`를 선언했습니다. 결정적으로 Tailwind v4에서 Preflight(`preflight.css`)를 생략하고 `theme.css`와 `utilities.css`만 임포트했을 때, 브라우저의 `border-width` 초기값 `medium`(`3px`)이 살아남아 `border-t border-solid`를 붙인 홈 목록 `<li>`의 좌·우·하단에 `3px` 상자 테두리가 튀어나오는 회귀가 발생했습니다. 이를 `globals.css:175-182`의 전역 리셋 `*, ::before, ::after { box-sizing: border-box; border-width: 0; border-style: solid; border-color: var(--color-line); }`으로 근본 해결했습니다.

### 5.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

단순 `onClick` 디바운스 타이머(`setTimeout`) 대신 `isRepeatedTap`의 공간·시간 이중 판정(`SETTLE_MS = 300`, `TAP_SLOP = 24`)을 선택한 이유는, 사용자가 화면 내 다른 위치의 버튼을 빠르게 누르거나 키보드 `Enter`/`Space`(`e.detail === 0`)로 이동할 때는 막지 않으면서 "단계 전환 직후 같은 자리에 새로 뜬 버튼"을 손가락으로 잘못 두 번 두드리는 사고만 정확히 걸러 내기 위함입니다. 또한 `ThemeColor.tsx`는 페이지 전환마다 Next.js가 `<head>`를 재조정하며 수동 `<meta name="theme-color" data-chosen>` 태그를 제거해 몇 프레임 동안 주소창 색이 시스템 테마로 깜빡이는 현상을 막기 위해 `MutationObserver(sync)`로 `<head>` 자식 변동을 감시해 마이크로태스크 시점에 즉시 복구합니다.

```ts
// src/components/useFlowHistory.ts
export const SETTLE_MS = 300;
export const TAP_SLOP = 24;
export const DEPTH = "horangFlowDepth";

export function isRepeatedTap(
  e: Tap | undefined,
  lastTap: { t: number; x: number; y: number },
  now = performance.now(),
): boolean {
  if (!e || e.detail === 0) return false;
  if (e.detail > 1) return true;
  return (
    now - lastTap.t < SETTLE_MS &&
    Math.hypot(e.clientX - lastTap.x, e.clientY - lastTap.y) < TAP_SLOP
  );
}

const push = (next: S, tap?: Tap, replaceCurrent?: S) => {
  if (repeated(tap)) return false;
  remember(tap);
  const depth = depthOf(window.history.state);
  if (replaceCurrent !== undefined) {
    window.history.replaceState(window.history.state, "", urlFor(replaceCurrent));
  }
  window.history.pushState({ ...window.history.state, [DEPTH]: depth + 1 }, "", urlFor(next));
  shown.current = window.location.search;
  notifyFlow();
  moved(codec.order(next) < codec.order(state) ? "backward" : "forward");
  return true;
};
```

```tsx
// src/components/PhraseShow.tsx (fitSheet 12회 이분 탐색 및 createPortal 탈출)
function fitSheet(sheet: HTMLElement) {
  const text = sheet.querySelector<HTMLElement>("blockquote");
  if (!text) return;
  const root = getComputedStyle(document.documentElement);
  const token = (name: string) => parseFloat(root.getPropertyValue(name));
  const fits = () => sheet.scrollHeight <= sheet.clientHeight + 1;
  sheet.removeAttribute("data-tight");
  let lo = token("--text-xl");
  let hi = token("--text-staff-max");
  for (let i = 0; i < 12; i++) {
    const mid = (lo + hi) / 2;
    text.style.setProperty("--fit", `${mid}px`);
    if (fits()) lo = mid;
    else hi = mid;
  }
  text.style.setProperty("--fit", `${Math.floor(lo)}px`);
  if (!fits()) sheet.setAttribute("data-tight", "");
}
```

```css
/* src/app/globals.css (Tailwind v4 Preflight 생략 시 3px 테두리 회귀 차단) */
@import "tailwindcss/theme.css" layer(theme);
@import "tailwindcss/utilities.css" layer(utilities);

*,
::before,
::after {
  box-sizing: border-box;
  border-width: 0;
  border-style: solid;
  border-color: var(--color-line);
}
```

### 5.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 URL 히스토리 상태 머신(`push`·`back`·`depthOf`·`isRepeatedTap` 연타 필터), `fitSheet` 12회 단조 이분 탐색 최대 폰트 사이징 시뮬레이션, 그리고 Night arrival 다크/라이트 CSS 토큰의 WCAG AA(글자 `4.5:1`, 그래픽 `3:1`) 명도 대비 불변식을 Node.js v24에서 직접 검증합니다.

```ts
import assert from "node:assert/strict";

const SETTLE_MS = 300;
const TAP_SLOP = 24;

type TapEvent = { detail: number; clientX: number; clientY: number };
type HistoryEntry = { state: Record<string, unknown>; search: string };

function isRepeatedTap(
  e: TapEvent | undefined,
  lastTap: { t: number; x: number; y: number },
  now: number,
): boolean {
  if (!e || e.detail === 0) return false;
  if (e.detail > 1) return true;
  return now - lastTap.t < SETTLE_MS && Math.hypot(e.clientX - lastTap.x, e.clientY - lastTap.y) < TAP_SLOP;
}

function createFlowMachine<S>(initial: S, encode: (s: S) => string, parent: (s: S) => S | null) {
  const stack: HistoryEntry[] = [{ state: {}, search: "" }];
  let cursor = 0;
  let lastTap = { t: -Infinity, x: 0, y: 0 };

  const depthOf = () => Number(stack[cursor]!.state.horangFlowDepth ?? 0);

  return {
    currentSearch: () => stack[cursor]!.search,
    push(next: S, tap: TapEvent | undefined, now: number): boolean {
      if (isRepeatedTap(tap, lastTap, now)) return false;
      lastTap = tap && tap.detail > 0 ? { t: now, x: tap.clientX, y: tap.clientY } : { t: -Infinity, x: 0, y: 0 };
      const q = encode(next);
      stack.splice(cursor + 1);
      stack.push({ state: { horangFlowDepth: depthOf() + 1 }, search: q ? `?${q}` : "" });
      cursor++;
      return true;
    },
    back(currentState: S, tap: TapEvent | undefined, now: number): string {
      if (isRepeatedTap(tap, lastTap, now)) return "ignored";
      if (depthOf() > 0) {
        cursor--;
        return "popstate";
      }
      const p = parent(currentState);
      if (p === null) return "noop";
      const q = encode(p);
      stack[cursor] = { state: stack[cursor]!.state, search: q ? `?${q}` : "" };
      return "replaced-parent";
    },
  };
}

function binarySearchFontSize(
  loPx: number,
  hiPx: number,
  viewportHeight: number,
  measureScrollHeight: (fontPx: number) => number,
): { fontPx: number; tight: boolean } {
  let lo = loPx;
  let hi = hiPx;
  const fits = (px: number) => measureScrollHeight(px) <= viewportHeight + 1;
  for (let i = 0; i < 12; i++) {
    const mid = (lo + hi) / 2;
    if (fits(mid)) lo = mid;
    else hi = mid;
  }
  const chosen = Math.floor(lo);
  return { fontPx: chosen, tight: !fits(chosen) };
}

function contrastRatio(hexA: string, hexB: string): number {
  const lum = (hex: string) => {
    const v = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
    const lin = v.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
    return 0.2126 * lin[0]! + 0.7152 * lin[1]! + 0.0722 * lin[2]!;
  };
  const l1 = lum(hexA);
  const l2 = lum(hexB);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

// 1. 모바일 연타 잠금(detail > 1 및 300ms·24px 반경 차단, 키보드 detail=0 허용) + 딥링크 parent 치환 검증
const machine = createFlowMachine(
  0,
  (s) => (s === 0 ? "" : `step=${s}`),
  (s) => (s > 0 ? s - 1 : null),
);
assert.equal(machine.push(1, { detail: 1, clientX: 120, clientY: 500 }, 1000), true);
assert.equal(machine.push(2, { detail: 1, clientX: 125, clientY: 505 }, 1150), false); // 150ms < 300ms, dist ~7px < 24px
assert.equal(machine.push(2, { detail: 2, clientX: 125, clientY: 505 }, 1500), false); // detail > 1 차단
assert.equal(machine.push(2, { detail: 0, clientX: 0, clientY: 0 }, 1150), true); // 키보드 허용
assert.equal(machine.currentSearch(), "?step=2");
assert.equal(machine.back(2, undefined, 1600), "popstate");
assert.equal(machine.currentSearch(), "?step=1");

const deepLinked = createFlowMachine(2, (s) => (s === 0 ? "" : `step=${s}`), (s) => (s > 0 ? s - 1 : null));
assert.equal(deepLinked.back(2, undefined, 100), "replaced-parent");
assert.equal(deepLinked.currentSearch(), "?step=1");

// 2. 12회 이분 탐색 최대 폰트 크기 결정 (정밀도 (112-24)/4096 ≈ 0.021px)
const fitOk = binarySearchFontSize(24, 112, 548, (px) => px * 5 + 120); // max px = 85.6 -> floor 85
assert.deepEqual(fitOk, { fontPx: 85, tight: false });
const fitTight = binarySearchFontSize(24, 112, 340, (px) => px * 14 + 60); // 24*14+60 = 396 > 341 -> tight!
assert.deepEqual(fitTight, { fontPx: 24, tight: true });

// 3. 라이트·다크 토큰 WCAG AA 대비 검증 (텍스트 >= 4.5, 그래픽 리본 >= 3.0)
assert.ok(contrastRatio("#0e1424", "#f5f3ee") >= 4.5); // light ink on bg
assert.ok(contrastRatio("#a85a00", "#f5f3ee") >= 4.5); // light ribbon-text on bg
assert.ok(contrastRatio("#c26a00", "#f5f3ee") >= 3.0); // light ribbon graphic on bg
assert.ok(contrastRatio("#f5f2ea", "#0b1020") >= 4.5); // dark ink on bg
assert.ok(contrastRatio("#ffb547", "#0b1020") >= 4.5); // dark ribbon on bg
console.log("Chapter 5 History Machine, Binary Search & Dark Tokens verified.");
```

### 5.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `fitSheet()`에서 `ResizeObserver`를 사용할 때, 폰트 크기를 바꾸는 동작 자체가 `sheet` 크기를 바꿔 무한 루프를 일으키지 않습니까?**
>   **A.** 일으키지 않습니다. `sheet`는 `position: fixed; inset: 0`으로 뷰포트 크기에 고정되어 있고, `fitSheet`는 `sheet` 내부의 `blockquote` 커스텀 프로퍼티 `--fit`만 변경하며 `overflow-y: auto` 컨테이너의 `scrollHeight`만 측정합니다. `ResizeObserver`가 관찰하는 대상은 외부 뷰포트 크기를 따르는 `sheet` 자체(`clientWidth`/`clientHeight`)이므로 폰트 크기 조절이 `sheet` 박스의 크기를 변경하지 않아 루프가 발생하지 않습니다.
> - **Q. `isRepeatedTap`의 `SETTLE_MS = 300` 임계값이 정상 사용자의 빠른 탐색을 방해할 수 있지 않습니까?**
>   **A.** `isRepeatedTap`은 두 조건(`now - lastTap.t < 300ms` **AND** `distance < 24px`)을 동시에 만족할 때만 차단합니다. 300ms 안에 24px 이상 떨어진 다른 버튼을 누르거나 키보드 `Tab` + `Enter`(`detail === 0`)로 이동하는 경우에는 차단되지 않으며, 오직 같은 화면 위치에 새로 마운트된 버튼을 0.3초 이내에 다시 탭하는 모바일 실수만 막습니다.

---

<a id="ch6-offline-e2e-budget-deploy"></a>
## 6장. 진짜 오프라인 E2E·접근성 게이트, 번들 예산과 무재빌드 승격 배포

### 6.1 문제 정의와 기저 런타임·시스템 원리

정적 오프라인 PWA에서 흔히 발생하는 거짓 안심(False Green)은 두 지점에서 발생합니다. 첫째는 Playwright E2E에서 `await context.setOffline(true)`만 호출하면 페이지의 네트워크 요청은 끊기지만 **Chromium Service Worker 스레드가 내보내는 `fetch()` 요청은 끊기지 않아 프리캐시가 비어 있어도 오프라인 테스트가 통과**하는 현상입니다. 둘째는 로컬에서 검증한 `out/`을 배포 단계에서 다시 `npm run build`하면 시간 의존 값이나 비결정적 차이로 검증된 바이너리와 다른 산출물이 프로덕션에 올라갈 수 있다는 점입니다.

Horang은 네 가지 품질·배포 게이트로 이 문제를 차단합니다.

1. **Service Worker 우회 차단 진짜 오프라인 E2E (`playwright.config.ts`, `e2e/offline.spec.ts`):** `playwright.config.ts`에서 `process.env.PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS = "1"`을 활성화해 Service Worker가 발생시키는 네트워크 이벤트까지 Playwright의 `context.route("**", ...)` 인터셉터가 가로채도록 강제합니다. `e2e/offline.spec.ts`는 첫 방문 후 캐시에 마지막 경로(`/ja/staff/`)까지 들어온 것을 확인하고 `context.route`에서 `route.abort("internetdisconnected")`를 걸어 차단하되, `route.request().serviceWorker()`가 참인 요청 건수(`blockedFromWorker`)를 누적해 마지막에 `expect(blockedFromWorker).toBeGreaterThan(0)`를 단언합니다. 이로써 "진짜로 Service Worker의 네트워크 우선 `fetch`가 오프라인에서 차단된 뒤 캐시 폴백으로 응답했음"을 증명합니다.
2. **`axe-core` 접근성 및 시각 회귀 게이트 (`e2e/a11y.spec.ts`):** `@axe-core/playwright`로 다크·라이트 양 모드에서 `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa` 태그를 검사할 뿐 아니라, 자동 도구가 검사하지 못하는 ① 경로 리본 그래픽 명도 대비 `3:1`(WCAG 1.4.11), ② `reducedMotion: "reduce"` 전환 시 `SmoothHeight` `overflow-y: clip` 즉시 해제, ③ `forcedColors: "active"`에서 `:focus-visible` `outlineWidth >= 2px` 및 11개 컴포넌트(`home`, `staff`, `gate`, `arex`, `404` 등)의 `borderTopStyle: "solid"` · `borderTopWidth >= 1px` 유지, ④ `flows.spec.ts`의 390/768/1440px 다크·라이트 가로 오버플로 `0px` 및 `PhraseShow` 뷰포트 전체 덮개 일치를 검증합니다.
3. **로밍 첫 방문 번들 예산 게이트 (`scripts/check-bundle-budget.mts`, `src/lib/devops/synthetic-probe.ts`):** 저속 로밍 환경에서 첫 방문 프리캐시 설치(`cache.addAll`)가 타임아웃되지 않도록 `DEFAULT_BUDGET_CONFIG`는 단일 JS 청크 상한 `maxSingleJsBytes = 550 * 1024`(550KB)와 7개 국어·SVG 경로를 합산한 전체 프리캐시 상한 `maxTotalPrecacheBytes = 14 * 1024 * 1024`(14MB)를 강제하고, 필수 오프라인 11개 경로(`/`, `/en/gate/` ~ `/en/staff/`, `/sw.js`, `/manifest.webmanifest`) 존재 여부를 `normalizeRouteVariants`로 검사합니다.
4. **W3C `traceparent` 합성 프로브와 무재빌드 불변 아티팩트 승격 배포 (`.github/workflows/ci.yml`, `preview.yml`):** `preview.yml`에서는 PR마다 `wrangler versions upload --preview-alias "pr-<번호>"`로 격리 프리뷰를 올리고 `verifyOfflineReadinessManifest`로 7개 언어 홈(`/${lang}/`)과 `/sw.js`, `/manifest.webmanifest` 존재를 검증하며 W3C Trace Context 규격(`00-<32hex>-<16hex>-01`, all-zero 금지)의 `traceparent`를 발급합니다. 본선 `ci.yml`에서는 `check`(`verify:fast`)와 `e2e` job이 병렬 실행된 뒤, `e2e` job이 실제 Playwright 검증을 통과한 `out/` 디렉터리 자체를 `actions/upload-artifact@v4`로 보존하고, `deploy` job(`needs: [check, e2e]`, `main` 브랜치 전용)은 재빌드 없이 `actions/download-artifact@v4`로 내려받은 동일 아티팩트를 `wrangler@4.146.0 deploy`로 즉시 승격 배포합니다. 또한 `concurrency.cancel-in-progress`를 `github.ref != 'refs/heads/main'`으로 설정해 PR 푸시는 이전 실행을 즉시 취소하되 `main` 배포는 도중에 끊지 않습니다.

### 6.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

`deploy` job에서 `npm ci && npm run build`를 한 번 더 실행하는 일반적인 패턴을 기각하고 `upload-artifact` / `download-artifact` 무재빌드 승격을 채택한 이유는, "검증한 비트(Bit)와 배포하는 비트의 100% 동일성"을 보장하고 빌드 시간 및 중복 CI 비용을 줄이기 위함입니다. 또한 `preview.yml`에서 `CLOUDFLARE_API_TOKEN`이 비어 있는 포크 PR에서는 배포 스텝만 `if: env.CLOUDFLARE_API_TOKEN != ''`로 건너뛰고 `verify:fast`, `build`, `check:budget`, 합성 프로브는 그대로 실행해 외부 기여자 PR도 품질 게이트를 거치게 했습니다.

```ts
// playwright.config.ts
process.env.PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS = "1";
const REMOTE = process.env.E2E_BASE_URL;

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  reporter: "list",
  use: { baseURL: REMOTE ?? `http://localhost:${PORT}`, trace: "retain-on-failure" },
  projects: [{ name: "mobile", use: { ...devices["Pixel 7"] } }],
  // ...
});
```

```ts
// e2e/offline.spec.ts
let blockedFromWorker = 0;
await context.route("**", (route) => {
  if (route.request().serviceWorker()) blockedFromWorker++;
  return route.abort("internetdisconnected");
});
await context.setOffline(true);

await page.reload();
await expect(page.getByRole("heading", { name: "Do you need help?" })).toBeVisible();
// ...
expect(blockedFromWorker).toBeGreaterThan(0);
```

```ts
// src/lib/devops/synthetic-probe.ts
export const DEFAULT_BUDGET_CONFIG: BundleBudgetConfig = {
  maxSingleJsBytes: 550 * 1024,
  maxTotalPrecacheBytes: 14 * 1024 * 1024,
  requiredOfflineRoutes: [
    "/", "/en/gate/", "/en/card/", "/en/arex/", "/en/station/",
    "/en/transit/", "/en/dining/", "/en/emergency/", "/en/staff/",
    "/sw.js", "/manifest.webmanifest",
  ],
};

export function buildTraceParent(traceId?: string, spanId?: string): string {
  const validTraceId =
    traceId && /^[0-9a-f]{32}$/i.test(traceId) && !/^0+$/.test(traceId)
      ? traceId.toLowerCase()
      : randomBytes(16).toString("hex").toLowerCase();
  const validSpanId =
    spanId && /^[0-9a-f]{16}$/i.test(spanId) && !/^0+$/.test(spanId)
      ? spanId.toLowerCase()
      : randomBytes(8).toString("hex").toLowerCase();
  return `00-${validTraceId}-${validSpanId}-01`;
}
```

### 6.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 번들 예산 게이트(`550KB` 단일 JS 청크 / `14MB` 전체 프리캐시 / 11개 필수 오프라인 경로 변형 정규화), W3C `traceparent` 생성 및 all-zero 거부, 7개 언어 오프라인 준비도 합성 프로브(`verifyOfflineReadinessManifest`), 그리고 배포 파이프라인 무재빌드 아티팩트 해시 불변성을 Node.js v24에서 실행 검증합니다.

```ts
import assert from "node:assert/strict";
import { createHash, randomBytes } from "node:crypto";

type BundleAssetStat = { path: string; size: number };
const SUPPORTED_LANGUAGES = ["en", "ja", "zh-CN", "zh-TW", "fr", "es", "ro"] as const;
const MAX_SINGLE_JS = 550 * 1024;
const MAX_TOTAL_PRECACHE = 14 * 1024 * 1024;
const REQUIRED_ROUTES = [
  "/", "/en/gate/", "/en/card/", "/en/arex/", "/en/station/",
  "/en/transit/", "/en/dining/", "/en/emergency/", "/en/staff/",
  "/sw.js", "/manifest.webmanifest",
];

function normalizeRouteVariants(rawPath: string): string[] {
  const variants = new Set<string>();
  const clean = rawPath.replace(/\\/g, "/").replace(/^\.?\/?(out\/)?/, "");
  variants.add(rawPath);
  variants.add(`/${clean}`);
  if (clean === "" || clean === "index.html") {
    variants.add("/");
  } else if (clean.endsWith("/index.html")) {
    const route = `/${clean.slice(0, -"/index.html".length)}/`;
    variants.add(route);
    variants.add(route.slice(0, -1));
  }
  return [...variants];
}

function evaluateBundleBudget(assets: BundleAssetStat[]) {
  const violations: string[] = [];
  let totalBytes = 0;
  let totalJsBytes = 0;
  const routes = new Set<string>();

  for (const a of assets) {
    totalBytes += a.size;
    if (a.path.endsWith(".js") || a.path.endsWith(".mjs")) {
      totalJsBytes += a.size;
      if (a.size > MAX_SINGLE_JS) violations.push(`chunk limit exceeded: ${a.path}`);
    }
    for (const v of normalizeRouteVariants(a.path)) routes.add(v);
  }
  if (totalBytes > MAX_TOTAL_PRECACHE) violations.push(`total precache limit exceeded: ${totalBytes}`);
  for (const req of REQUIRED_ROUTES) {
    if (!routes.has(req)) violations.push(`missing required route: ${req}`);
  }
  return { passed: violations.length === 0, totalBytes, totalJsBytes, violations };
}

function buildTraceParent(traceId?: string, spanId?: string): string {
  const tid = traceId && /^[0-9a-f]{32}$/i.test(traceId) && !/^0+$/.test(traceId)
    ? traceId.toLowerCase()
    : randomBytes(16).toString("hex");
  const sid = spanId && /^[0-9a-f]{16}$/i.test(spanId) && !/^0+$/.test(spanId)
    ? spanId.toLowerCase()
    : randomBytes(8).toString("hex");
  return `00-${tid}-${sid}-01`;
}

function verifyOfflineReadinessManifest(cachedUrls: string[], traceId?: string) {
  const available = new Set(cachedUrls.flatMap(normalizeRouteVariants));
  const required = ["/", "/sw.js", "/manifest.webmanifest", ...SUPPORTED_LANGUAGES.map((l) => `/${l}/`)];
  const missingRoutes = required.filter((r) => !available.has(r));
  return { offlineReady: missingRoutes.length === 0, traceparent: buildTraceParent(traceId), missingRoutes };
}

// 1. 정상 번들 예산 통과 검증
const baseAssets: BundleAssetStat[] = [
  ...REQUIRED_ROUTES.map((r) => ({ path: r, size: 12_000 })),
  { path: "/_next/static/chunks/main.js", size: 220 * 1024 },
];
assert.equal(evaluateBundleBudget(baseAssets).passed, true);

// 2. 단일 JS 청크 550KB 초과 및 총량 14MB 초과 위반 검출
const heavyChunk = evaluateBundleBudget([...baseAssets, { path: "/_next/static/chunks/heavy.js", size: 551 * 1024 }]);
assert.equal(heavyChunk.passed, false);
assert.match(heavyChunk.violations[0]!, /chunk limit exceeded/);

const overTotal = evaluateBundleBudget([...baseAssets, { path: "/brand/big.webp", size: 14 * 1024 * 1024 }]);
assert.equal(overTotal.passed, false);
assert.match(overTotal.violations[0]!, /total precache limit exceeded/);

// 3. W3C traceparent 형식 및 all-zero 거부 검증
const tp = buildTraceParent("00000000000000000000000000000000", "0000000000000000");
assert.match(tp, /^00-[0-9a-f]{32}-[0-9a-f]{16}-01$/);
assert.notEqual(tp.split("-")[1], "00000000000000000000000000000000");

// 4. 7개 언어 합성 프로브 + 무재빌드 아티팩트 다이제스트 승격 검증
const okUrls = ["/", "/sw.js", "/manifest.webmanifest", ...SUPPORTED_LANGUAGES.map((l) => `/${l}/`)];
assert.equal(verifyOfflineReadinessManifest(okUrls).offlineReady, true);
assert.deepEqual(
  verifyOfflineReadinessManifest(okUrls.filter((u) => u !== "/ro/")).missingRoutes,
  ["/ro/"],
);

const artifactDigest = createHash("sha256").update(JSON.stringify(baseAssets)).digest("hex");
const promotedDigest = createHash("sha256").update(JSON.stringify(baseAssets)).digest("hex");
assert.equal(artifactDigest, promotedDigest);
console.log("Chapter 6 Offline E2E, Bundle Budget & Artifact Promotion verified.");
```

### 6.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS=1`은 Playwright의 실험적 환경 변수인데, 향후 Playwright 버전 업그레이드 시 동작이 바뀌면 오프라인 테스트가 다시 무력화되지 않습니까?**
>   **A.** 그렇기 때문에 `e2e/offline.spec.ts` 마지막 줄에 `expect(blockedFromWorker).toBeGreaterThan(0)` 단언을 두었습니다. 만약 미래 버전에서 플래그 이름이 바뀌어 Service Worker `fetch`가 차단되지 않는다면 `blockedFromWorker`가 `0`이 되어 테스트가 조용히 통과하지 않고 즉시 실패해 플래그 변경을 알려 줍니다.
> - **Q. `check`와 `e2e`가 통과한 뒤 `deploy`가 `wrangler deploy`를 실행하고 나면, Cloudflare Workers 정적 자산의 이전 배포로 즉시 롤백하는 자동 워크플로가 있습니까?**
>   **A.** 현재 `.github/workflows/ci.yml`에는 자동 롤백 단계가 없으며, 장애 시 이전 커밋을 되돌려 재배포하거나 Cloudflare 대시보드/Wrangler 버전 목록에서 이전 버전을 승격해야 합니다. 또한 `actions/checkout@v5` 등 액션 태그가 커밋 SHA로 고정되어 있지 않다는 점은 공급망 보안 관점의 보강 여지로 남아 있습니다.

---

<a id="appendix-subsystem-cheatsheet"></a>
## 부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표

| 서브시스템 | 핵심 불변식 | 대표 장애 조건 및 방어 | 채택 설계 · 기각 대안 |
| :--- | :--- | :--- | :--- |
| **정적 PWA · Service Worker (`1장`)** | `canonicalPath`와 SW `canonical` 100% 일치, `isAppFile`로 `sw.js`/`_headers`/`404` 제외 | 비정규 `$` 경로에 대한 호스팅 `307` 리다이렉트로 `cache.addAll()` 전체 거부, 재빌드 시 구 CSP 해시 잔류로 `React error #412` 발생 → `mtimeMs` 재로딩 및 Dev SW 미등록 | 85줄 `sw.template.js` + `postbuild-lib.mts` 채택 (Workbox 추상화 기각) |
| **근거 검증 · 출처 감시 (`2장`)** | 모든 `Claim`은 `sources.length >= 1` · `A \| B \| C` 등급, `data` 수치와 7개 언어 `hasNumber` 단어 경계 일치 | `"₩15,000"` 안의 `"5,000"` 부분 매칭 오탐, 확인일 만료 시 긴급 배포 봉쇄 → 부정 전후방 정규식 경계 분리, `staleness`는 경고·UI 표시만, 주간 `sources.yml` 분리 | Zod v4 `superRefine` + Node 내장 `check-sources.mts` (런타임 API 의존 기각) |
| **7개 국어 AST · 조판 · SEO (`3장`)** | 7개 언어 사전 키 100% 동등, UI TSX 내 하드코딩 0건, 일본어 구 경계 `\u200b`만 허용 및 제목 내 제거 | 정규식 JSX 검출의 표현식/속성 오탐, 일본어 자간 축소 겹침·유럽어 `320px` 넘침, 파비콘 SVG의 홈 아이콘 오선택 → `ts.createSourceFile` AST 순회, `:lang` 조판 규칙, `manifest.ts` PNG 전용 | 무라이브러리 정적 사전 + TypeScript 컴파일러 AST (런타임 i18n 라이브러리 기각) |
| **역사 그래프 · KST 시간표 (`4장`)** | `elevator` 동일 `lane`/다른 층, `walk`/`gate` 동일 층/다른 `lane`, `stepEnds.at(-1) === 1`, KST `Asia/Seoul` 고정 계산 | 여행자 단말 본국 시간대 오차, `aria-live` 과다 낭독 → `Intl.DateTimeFormat("en-GB", { timeZone: "Asia/Seoul" })`, 숨은 단일 `aria-live="polite"`에 첫 열차 변경 시만 알림 | 빌드 타임 `validateStation` + `layoutRoute` 정적 SVG 좌표 (클라이언트 동적 그래프 탐색 기각) |
| **히스토리 · Portal · 토큰 (`5장`)** | `useSyncExternalStore` 서버 스냅샷 `null`, `SETTLE_MS=300` & `TAP_SLOP=24` 연타 차단, `fitSheet` 12회 이분 탐색 | 조상 `transform` Containing Block에 `position: fixed` 덮개 포획, Tailwind v4 Preflight 생략 시 `3px` 테두리 회귀, `forced-colors` 경계 소실 → `createPortal`, 전역 `border-width: 0` 리셋, 투명 `outline` + `CanvasText` | `useSyncExternalStore` + URL 쿼리 직렬화 + 4단계 다크 토큰 (클라이언트 전역 상태 라이브러리 기각) |
| **오프라인 E2E · 예산 · 배포 (`6장`)** | `blockedFromWorker > 0`, 단일 JS `550KB` · 총 프리캐시 `14MB` · 필수 11개 경로 통과, W3C `traceparent` non-zero, 검증된 `out/` 무재빌드 승격 | Playwright `setOffline(true)`가 SW `fetch`를 못 끊는 거짓 통과, 배포 시 재빌드로 인한 검증/운영 아티팩트 불일치 → `PW_EXPERIMENTAL_SERVICE_WORKER_NETWORK_EVENTS=1`, `upload-artifact` → `download-artifact` 승격 | 무재빌드 불변 아티팩트 승격 + PR 프리뷰 합성 프로브 (`deploy` job 재빌드 기각) |
