# portfolio-template — 3단계 Zod 검증 게이트, 공통 ViewModel · 5종 독립 렌더러 분리, URL 쿼리 SSR 테마 전환과 고정 Fixture 비주얼 회귀 아키텍처

`portfolio-template`은 14개 JSON 콘텐츠(`src/content/*.json`)를 단일 원천으로 삼아 다섯 가지 독립 시각 디자인(`design`, `classic`, `editorial`, `brutalist`, `cinematic`)으로 렌더링하는 Next.js 16(App Router, React 19) 기반 포트폴리오 플랫폼입니다. 데이터베이스나 CMS 관리자 화면 없이도 `as` 단언의 런타임 맹점을 막는 3단계 Zod 검증 게이트(`prebuild` · `content:ready` · `content-loader.ts`), 라우트별 접근 가능한 필드를 타입 레벨에서 제한하는 `RouteViewModel`과 5종 독립 렌더러 분리, URL 쿼리(`?view=`) 기반 서버 첫 응답 테마 렌더링과 네이티브 `<details>` 하이드레이션 경합 방어, 클린 체크아웃 CSS 복원 및 Linux 컨테이너 고정 Fixture 60장 비주얼 회귀 · 번들 예산 · 조건부 Vercel CI 배포까지 전 계층의 설계와 구현 원리를 정리합니다.

> - **기준 저장소:** `portfolio-template` (`HEAD`, `@446225f`)
> - **핵심 기술 스택:** TypeScript 5, Next.js 16.4.3 (`output: "standalone"` · `--webpack`), React 19.2.4, Zod 4.6.7, Tailwind CSS v4 (`@tailwindcss/postcss`), Node.js 24.18.0, Vitest 5.0.3, Playwright 1.59.1 (`@axe-core/playwright`), Lighthouse CI (`@lhci/cli`), Docker
> - **연관 이론 단권:** [JavaScript / TypeScript 타입·런타임](../languages/js-ts.md), [React / Next.js 아키텍처](../web/react-nextjs.md), [REST 입력 검증 실습](../practice/ts/01-rest-api-and-validation.md), [SSR·캐시·SEO 실습](../practice/ts/06-ssr-cache-and-seo.md), [OWASP·경로 격리 실습](../practice/ts/07-security-owasp-and-web-defense.md)

## 이 문서의 사용법

1. **선행·타 문서 경계:** TypeScript `as` 단언과 타입 소거의 일반론은 [JavaScript / TypeScript 가이드북](../languages/js-ts.md#type-erasure-and-set-theory-model)을, React Server Component 직렬화 경계·Streaming SSR·JSON-LD XSS 일반 원리는 [React / Next.js 가이드북](../web/react-nextjs.md#ssr-vs-rsc-flight-serialization-boundary)을 참조합니다. 본 문서는 `portfolio-template` 저장소가 실제로 직면한 제약(템플릿 마커 유출, 5종 테마×8개 라우트 결합, 네이티브 `<details>` 하이드레이션 전 클릭 경합, 클린 체크아웃 Tailwind 유틸리티 누락, OS별 폰트 렌더링 편차)을 해결한 코드와 불변식에 집중합니다.
2. **적용 언어 배정 근거:** 저장소의 런타임, 빌드 검증 스크립트(`scripts/*.ts`, `scripts/*.mjs`), 테스트(`src/**/*.test.{ts,tsx}`, `tests/e2e/*.ts`)가 TypeScript와 Node.js 24.18.0 ESM으로 작성되어 있으므로, 각 장의 경계 발췌(`### N.2`)는 실제 저장소 코드를 인용하고 자급자족 재구현(`### N.3`)은 외부 의존성 없이 Node.js v24 strip-only 모드로 즉시 실행 가능한 순수 TypeScript(`node:assert/strict`)로 구성합니다.
3. **읽는 법:** `0장`에서 의도적 범위 절삭(Scope Cut), 전체 시스템 흐름도, 코드베이스 전수 매핑표와 핵심 불변식을 확인한 뒤, `1장`(3단계 Zod·Readiness 게이트) → `2장`(ViewModel · 5종 렌더러 분리) → `3장`(URL 쿼리 SSR · 최소 아일랜드 · `<details>` 하이드레이션 · 폰트/SEO) → `4장`(클린 체크아웃 CSS · 60장 비주얼 회귀 · 번들 예산 · CI 조건부 배포) 순서로 계층별 불변식을 추적합니다.

---

## 목차

- [0장. 전체 아키텍처와 코드베이스 전수 매핑](#ch0-architecture-and-module-map)
- [1장. 빌드 전 · 배포 준비 · 런타임 3단계 Zod 검증 게이트](#ch1-three-stage-zod-readiness-gate)
- [2장. 공통 페이지 ViewModel과 5종 독립 디자인 렌더러 분리 아키텍처](#ch2-viewmodel-five-design-separation)
- [3장. URL 쿼리 기반 SSR 테마 렌더링, 하이드레이션 경합 해결과 로컬 폰트·SEO](#ch3-ssr-theme-hydration-seo)
- [4장. 클린 체크아웃 CSS 복구, 고정 Fixture 60장 비주얼 회귀와 번들 예산·조건부 CI 배포](#ch4-visual-regression-budgets-ci-deploy)
- [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](#appendix-subsystem-cheatsheet)

---

<a id="ch0-architecture-and-module-map"></a>
## 0장. 전체 아키텍처와 코드베이스 전수 매핑

### 0.1 해결하려는 문제와 의도적 범위 절삭

포트폴리오 템플릿을 다중 테마 사이트로 구축할 때 가장 먼저 마주하는 구조적 문제는 두 가지입니다. 첫째는 **콘텐츠와 레이아웃의 결합 및 무검증 JSON 유입**입니다. 14개 JSON 파일에 흩어진 프로젝트 ID, 기술 스택 ID, 링크 ID, 정적 자산 경로, 템플릿 예시 문구가 TypeScript `as` 단언으로만 연결되면 필드 누락이나 깨진 내부 경로, 미교체 플레이스홀더(`"Your Name"`, `"hello@example.com"`, `/template/...`)가 운영 빌드까지 통과한 뒤에야 빈 화면이나 `404`로 드러납니다. 둘째는 **테마 다변화와 검증 회귀 비용**입니다. 5개 디자인(`design`, `classic`, `editorial`, `brutalist`, `cinematic`)이 각기 다른 헤더·그리드·CSS 모듈을 가지면, 콘텐츠를 수정할 때마다 단위 테스트와 비주얼 스냅샷이 덩달아 깨지거나 클라이언트 상태 기반 테마 전환으로 첫 응답 깜빡임(FOUC)과 과도한 JS 하이드레이션 비용이 발생합니다.

`portfolio-template`은 이 문제를 해결하기 위해 런타임 편집 인프라와 클라이언트 상태 관리를 의도적으로 절삭하고, 대신 정적 스키마 검증·서버 측 ViewModel 경계·결정론적 컨테이너 검증을 강화했습니다.

| 절삭 대상 | 채택한 대안 | 유지하는 아키텍처 불변식 |
| :--- | :--- | :--- |
| CMS · 데이터베이스 · 관리자 편집 UI | Git 추적 14개 JSON(`src/content/*.json`) + 3단계 Zod/Readiness 검증 | 콘텐츠 변경 이력이 코드와 동일하게 커밋 단위로 추적되며, 런타임 DB 장애나 스키마 불일치가 빌드 단계에서 선차단됩니다. |
| 호스팅 특정 리버스 프록시 · TLS 설정 | `next.config.ts` `output: "standalone"` + 비루트 `Dockerfile`(`USER node`) + Vercel prebuilt CLI | 런타임 환경이 컨테이너든 Vercel이든 동일한 standalone 산출물 계약을 따르며, 배포 대상은 `PORTFOLIO_DEPLOY_BRANCH` 변수로 분리됩니다. |
| 클라이언트 상태(`localStorage` · Context) 테마 전환 | URL 쿼리(`?view=`) 기반 서버 `resolvePortfolioPageContext` + `createTemplateHref` 전파 | 서버 첫 응답 HTML부터 선택된 테마의 DOM·CSS 스코프(`[data-site-design]`)가 완결되어 FOUC 없이 동작합니다. |
| 외부 폰트 CDN(Google Fonts 등) 런타임 요청 | 저장소 내장 3종 가변 WOFF2(`Geist`, `GeistMono`, `SourceHanSerifKR`) + OFL 1.1 고지 | 빌드·테스트·운영 전 구간에서 외부 네트워크 의존 없이 동일한 글꼴 메트릭과 한국어 조판(`word-break: keep-all`)이 유지됩니다. |
| 단일 입력 테스트 체계 | 실제 콘텐츠(`content:check`/`ready` · 기능 E2E)와 고정 Fixture(`tests/fixtures/content/` — 단위 · 비주얼 회귀) 분리 | 사용자가 `src/content`를 수정하거나 페이지를 비활성화해도 단위 테스트와 60장 비주얼 스냅샷 기준은 흔들리지 않습니다. |

### 0.2 전체 시스템 아키텍처와 데이터·제어 흐름

`portfolio-template`은 빌드 전 콘텐츠 검증 계층(`content-loader` · `content-assets` · `content-readiness`), 요청 시점 서버 렌더링·테마 디스패치 계층(Next.js App Router + `ViewModel` + 5종 디자인 렌더러), 그리고 CI 5대 병렬 게이트(`check`, `unit`, `e2e`, `visual`, `container`) 후 조건부 Vercel 배포 계층으로 구성됩니다.

```mermaid
flowchart TB
    subgraph Source["콘텐츠 & 자산 계층 (Single Source of Truth)"]
        JSON["src/content/*.json (14종)"]
        Public["public/template/* · public/content/*"]
        Fixture["tests/fixtures/content/*.json (14종) + screenshot.svg"]
    end

    subgraph Gate["빌드 전 3단계 검증 게이트 (prebuild / runtime)"]
        Loader["content-loader.ts<br/>Zod strict/passthrough + 교차 참조 · 중복 · 라우트 도달성"]
        Assets["content-assets.ts (content:check)<br/>경로 이탈 차단 + public/ 실존 확인"]
        Ready["content-readiness.ts (content:ready)<br/>template vs production 분기 + 마커 · SITE_URL 검사"]
        JSON --> Loader --> Assets --> Ready
        Public --> Assets
    end

    subgraph App["Next.js 16 App Router 요청 파이프라인 (Server Components)"]
        PageCtx["page-context.ts<br/>searchParams.view → activeTemplate · debug"]
        VM["view-models.ts + selectors.ts<br/>RouteViewModel (비대상 필드 never 차단)"]
        Reg["designs/registry.tsx<br/>routeLoaders[activeTemplate] 동적 import"]
        Themes["5종 독립 렌더러<br/>design · classic · editorial · brutalist · cinematic"]
        LinkProp["template-href.ts + design-switcher.tsx<br/>?view= 전파 · &lt;details suppressHydrationWarning&gt;"]
        Loader --> VM
        PageCtx --> Reg
        VM --> Reg --> Themes --> LinkProp
    end

    subgraph CI["CI 품질 게이트 & 조건부 배포 (.github/workflows/ci.yml)"]
        J1["check: audit · lint · typecheck · content:check"]
        J2["unit: Vitest (Fixture Alias)"]
        J3["e2e: prod build · E2E/A11y/INP · bundle:check · LHCI"]
        J4["visual: Playwright Docker (linux/amd64) 60장 스냅샷"]
        J5["container: Docker 비root 빌드 · 라우트/MIME 프로브"]
        Deploy["deploy: PORTFOLIO_DEPLOY_BRANCH 일치 시<br/>vercel pull → vercel build → vercel deploy --prebuilt"]
        Fixture --> J2
        Fixture --> J4
        J1 --> Deploy
        J2 --> Deploy
        J3 --> Deploy
        J4 --> Deploy
        J5 --> Deploy
    end

    Ready --> PageCtx
```

### 0.3 코드베이스 전 모듈·기능 → 수록 장 전수 매핑표

저장소 `portfolio-template`(`@446225f`)에 존재하는 230개 전 파일(`src/app/*`, `src/content/*`, `src/designs/*`, `src/lib/*`, `src/components/*`, `src/performance/*`, `src/test/*`, `scripts/*`, `performance/*`, `tests/*`, `public/*` 및 루트 설정 파일)을 누락 없이 수록 장에 매핑합니다.

| 디렉터리 / 파일 | 핵심 역할 및 담당 심볼 | 수록 장 |
| :--- | :--- | :---: |
| `src/app/page.tsx`, `projects/page.tsx`, `projects/[projectId]/page.tsx`, `about/page.tsx`, `resume/page.tsx`, `contact/page.tsx`, `journey/page.tsx`, `interview-map/page.tsx` | 8개 App Router 페이지 엔트리(홈 + 7개 서브 라우트), `isSitePageEnabled` 게이트, `generateStaticParams`, `generateMetadata`, `resolvePortfolioPageContext` 및 `renderDesignRoute` 위임 | `2장`, `3장` |
| `src/app/layout.tsx`, `not-found.tsx`, `robots.ts`, `sitemap.ts`, `favicon.ico` | 3종 `localFont` 등록(`Geist-Variable`, `GeistMono-Variable`, `SourceHanSerifKR-Variable`), `PORTFOLIO_CONTENT_MODE`별 `metadataBase` · `robots` · `sitemap` · `StructuredData` 주입, `noindex` 404 폴백 | `3장` |
| `src/app/globals.css`, `postcss.config.mjs` | `@import "tailwindcss"`, `@tailwindcss/postcss` 변환, `@theme inline`, `[data-site-design]` 토큰 스코프, `word-break: keep-all`, `prefers-reduced-motion` | `2장`, `4장` |
| `src/app/fonts/FONT_SOURCES.md`, `Geist-Variable.woff2`, `GeistMono-Variable.woff2`, `SourceHanSerifKR-Variable.woff2`, `licenses/Geist-OFL-1.1.txt`, `licenses/SourceHanSerif-OFL-1.1.txt` | 벤더링된 가변 폰트 3종 바이너리, SHA-256 출처 원장 및 SIL OFL 1.1 라이선스 고지 | `3장` |
| `src/app/local-fonts.test.ts`, `route-metadata.test.ts`, `routes.test.tsx`, `page.test.tsx`, `journey/page.test.tsx`, `not-found.test.tsx` | WOFF2 매직 바이트(`wOF2`) · 라이선스 검증, 라우트 메타데이터 · 404 · 페이지 단위 테스트 | `3장` |
| `src/content/site.json`, `profile.json`, `projects.json`, `presentation.json`, `skills.json`, `tech-stack.json`, `experience.json`, `journey.json`, `journey-narrative.json`, `interview-map.json`, `curation.json`, `links.json`, `contact.json`, `resume.json` | 사이트 전역 설정, 프로필, 프로젝트, 5종 테마 카피, 역량, 기술 아이콘, 경력, 여정 연표·서사, 역량-근거 맵, 큐레이션, 링크, 연락처, 이력서 JSON 14종 | `1장`, `2장` |
| `src/lib/content-schema.ts`, `content-loader.ts`, `content-assets.ts`, `content-readiness.ts`, `content-readiness.test.ts`, `visual-fixture-content.test.ts` | 14종 Zod 스키마, 교차 참조·중복·내부 라우트 검증기(`PortfolioContentError`), 정적 자산 경로 이탈·실존 검증, `template`/`production` 준비성 검증(`PortfolioReadinessError`) 및 Fixture 동일 스키마 통과 검증 | `1장`, `4장` |
| `src/lib/portfolio.ts`, `portfolio/types.ts`, `portfolio/content.ts`, `portfolio/selectors.ts`, `portfolio/view-models.ts`, `portfolio/page-context.ts`, `portfolio/template-href.ts`, `portfolio.test.ts`, `portfolio/view-models.test.ts` | 도메인 정규화(`getPortfolioContent`), 메트릭·링크·테마 셀렉터, 비대상 필드 `never` 차단 `RouteViewModel` 팩토리 8종, `?view=`/`?debug=content` 컨텍스트 및 링크 전파기 | `2장`, `3장` |
| `src/lib/site-metadata.ts`, `site-metadata.test.ts` | `createPortfolioMetadata`, `createRouteMetadata`, `createRobots`, `createSitemap`, `createSiteStructuredData`, `createProjectStructuredData`, `serializeStructuredData` XSS 이스케이프 | `3장` |
| `src/designs/config.ts`, `types.ts`, `shell-props.ts`, `registry.tsx`, `design-tokens.test.ts`, `visual-markers.test.tsx`, `visual-regression-contract.test.ts`, `route-view-models.test.tsx` | `SITE_DESIGNS` 5종 정의·스워치, `DesignRouteRequestProps` 판별 유니온, 동적 `routeLoaders`, 토큰 범위·`data-visual` 표식·60장 매니페스트·CI 이미지 태그 계약 테스트 | `2장`, `4장` |
| `src/designs/design/index.tsx` + `*-route.tsx`(8개), `src/designs/classic/index.tsx` + `*-route.tsx`(8개) | `PageShell` 공유형 2종 테마(`design`, `classic`)의 라우트별 렌더러(총 18파일) | `2장` |
| `src/designs/editorial/{index.ts,editorial-route.tsx,editorial-route.module.css}`, `src/designs/brutalist/{index.tsx,brutalist-route.tsx,brutalist.module.css}`, `src/designs/cinematic/{index.ts,cinematic-route.tsx,cinematic.module.css}` | 독립 헤더·내비게이션·CSS 모듈 기반 3종 테마(`editorial`, `brutalist`, `cinematic`) 라우트 스위처(총 9파일) | `2장` |
| `src/components/icons.tsx`, `src/components/portfolio/{site-shell.tsx,design-switcher.tsx,design-switcher-close.tsx,design-switcher.module.css,design-switcher.test.tsx,content-link.tsx,structured-data.tsx,animated-terminal.tsx,availability-badge.tsx,content-hint.tsx,journey-list.tsx,profile-photo.tsx,project-card.tsx,project-links.tsx,project-links.test.tsx,project-screenshot.tsx,reveal.tsx,section-heading.tsx,stack-list.tsx,tech-icon.tsx,tech-marquee.tsx}` | 공용 UI 서버 컴포넌트, `DesignSwitcher`(`<details suppressHydrationWarning>`), 최소 클라이언트 아일랜드 2종(`DesignSwitcherClose`, `AnimatedTerminal`), JSON-LD `StructuredData` 스크립트, SVG 아이콘 | `2장`, `3장` |
| `src/performance/performance-gates.test.ts`, `performance/{route-budgets.json,lighthouse-baseline.json,lighthouse-mobile-observation.json}`, `lighthouserc.cjs` | `--webpack` 빌드 고정, `lighthouserc.cjs` 3회 중앙값 게이트(10 URL), 라우트 번들 +5% 허용 규칙 단위 검증 및 측정 기준선 JSON | `4장` |
| `scripts/{validate-content.ts,validate-content-readiness.ts,route-budgets.mjs,route-budgets.d.mts,summarize-lighthouse.mjs,verify-build-output.mjs,verify-container-runtime.mjs,visual-docker.sh,visual-container.sh}` | CLI 검증기(`content:check`, `content:ready`, `bundle:check`, `build:verify`, `test:container`), Lighthouse 요약기, `linux/amd64` Docker 비주얼 회귀 러너 | `1장`, `4장` |
| `tests/e2e/{portfolio.spec.ts,accessibility.spec.ts,performance.spec.ts,interaction-performance.spec.ts,visual.spec.ts,site-matrix.ts,visual-hide-sticky-header.css}`, `tests/e2e/visual.spec.ts-snapshots/*.png`(60장) | 5종 테마 전 라우트 기능/WCAG 2.2 AA/prefetch·폰트 로드/INP 상호작용 지연 E2E 및 5디자인×6단위×2기기=60장 Linux PNG 스냅샷 | `3장`, `4장` |
| `tests/fixtures/content/*.json`(14종), `tests/fixtures/public/content/visual-fixture/screenshot.svg`, `public/template/profile/portrait-placeholder.svg`, `src/test/setup.ts` | 단위 테스트·비주얼 회귀 전용 고정 Fixture 콘텐츠/SVG, 기본 템플릿 인물 플레이스홀더 SVG, Vitest `@testing-library/jest-dom` 셋업 | `1장`, `4장` |
| `package.json`, `next.config.ts`, `tsconfig.json`, `vitest.config.ts`, `eslint.config.mjs`, `playwright.config.ts`, `playwright.production.config.ts`, `playwright.visual.config.ts`, `lighthouserc.cjs`, `Dockerfile`, `.dockerignore`, `Makefile`, `.github/workflows/ci.yml`, `.nvmrc`, `.node-version`, `.gitignore`, `README.md` | `PORTFOLIO_CONTENT_DIR` `NormalModuleReplacementPlugin`, Vitest `@/content/` 별칭 치환, Node `24.18.0` 고정, 비루트 Docker 멀티스테이지 빌드, `Makefile` 검증 타깃 및 6-job CI/조건부 Vercel 배포 파이프라인 | `1장`, `4장` |

### 0.4 핵심 엔티티 및 상태 전이 불변식

`portfolio-template`은 런타임 데이터베이스를 두지 않는 대신 빌드 타임 콘텐츠 무결성, 타입 레벨 ViewModel 경계, 요청·하이드레이션 경계, 회귀 게이트의 네 가지 불변식을 유지합니다.

1. **콘텐츠 참조·자산·준비성 3단계 불변식:** `loadPortfolioSource()`는 14개 JSON의 Zod 스키마 검증 뒤 ID 중복(프로젝트·그룹·메트릭·기술 스택·링크·마일스톤·트랙·큐레이션·디자인·내비게이션)과 교차 참조(`groupId`, `stack[]`, `resume.projectIds`, `journey[].projectId`, `curation`, `interviewMap`, `contact.preferred`), 그리고 비활성 페이지(`site.pages[pageId] === false`)나 미등록 프로젝트로 향하는 내부 링크를 일괄 수집해 `PortfolioContentError`를 던집니다. `validatePortfolioAssets()`는 모든 자산 경로가 `public/` 하위를 탈출(`..` 또는 절대 경로)하지 않고 실제 파일이 존재하는지 확인하며, `validateBuildReadiness()`는 `PORTFOLIO_CONTENT_MODE === "production"`일 때 9종 `placeholderMarkers` 0건, 모든 자산 `/content/` 접두사, 공용 `http(s)` `SITE_URL`(로컬·예약 호스트·자격증명 거부)을 강제합니다.
2. **라우트별 ViewModel 가시성·테마 분리 불변식:** `RouteViewModel<VisibleContentKey, RouteFields>`는 해당 라우트가 소비할 수 없는 `PortfolioContent` 최상위 키를 `never` 타입으로 잠급니다. `renderDesignRoute`는 `DesignRouteRequestProps` 판별 유니온으로 라우트와 ViewModel 짝을 맞추며, `SITE_DESIGN_IDS` 5종(`design`, `classic`, `editorial`, `brutalist`, `cinematic`) 전부가 `presentation.json`의 `templates`에 빠짐없이 등록되어 있어야 빌드가 진행됩니다.
3. **URL 쿼리 SSR 테마 전파 및 하이드레이션·SEO 불변식:** `resolvePortfolioPageContext`는 `searchParams.view`가 유효한 `SiteDesignId`일 때만 해당 테마를 선택하고 그 외에는 `defaultHomeTemplate`으로 폴백합니다. `createTemplateHref`는 내부 경로(`/...`, `//` 제외)에 `templateId !== defaultTemplateId`일 때만 `?view=`를 유지해 정규 URL 오염을 막고, `debug=content`와 `#hash` 순서를 보존합니다. `DesignSwitcher`의 `<details suppressHydrationWarning>`은 하이드레이션 전 네이티브 토글·복원으로 `open` 속성이 달라져도 React 경고를 발생시키지 않습니다. `PORTFOLIO_CONTENT_MODE === "template"`에서는 `robots` `noindex`/`Disallow: /`와 빈 `sitemap()`을 반환합니다.
4. **고정 Fixture 회귀 · 번들 예산 · CI 게이트 불변식:** `vitest.config.ts`와 `PORTFOLIO_CONTENT_DIR` 웹팩 플러그인은 단위 테스트 및 비주얼 빌드의 `@/content/` 임포트를 `tests/fixtures/content/`로 우회시키며, `visual-regression-contract.test.ts`는 5디자인 × 6단위 × 2기기 = 60장의 `*-linux.png` 매니페스트와 `ci.yml`의 Playwright Docker 이미지 태그(`v${playwrightPackage.version}-noble`) 일치를 강제합니다. `route-budgets.mjs`는 `performance/route-budgets.json` 대비 라우트별 JS/CSS 바이트 증가율을 `+5%`(`BUDGET_GROWTH_FACTOR = 1.05`) 이내로 제한하며 기준 라우트 누락 시 fail-closed로 종료합니다.

---

<a id="ch1-three-stage-zod-readiness-gate"></a>
## 1장. 빌드 전 · 배포 준비 · 런타임 3단계 Zod 검증 게이트

### 1.1 문제 정의와 기저 런타임·시스템 원리

TypeScript 프로젝트에서 `import projectsJson from "@/content/projects.json"`과 같은 정적 JSON 임포트에 `as PortfolioProject[]` 타입 단언을 붙이면 컴파일러는 개발자가 주장한 형태를 그대로 신뢰합니다([`annotation-vs-as-vs-satisfies`](../languages/js-ts.md#annotation-vs-as-vs-satisfies)). 그러나 TypeScript 타입 정보는 컴파일 후 JavaScript 런타임에서 완전히 소거되므로([`type-erasure-and-set-theory-model`](../languages/js-ts.md#type-erasure-and-set-theory-model)), JSON 파일을 편집하다가 `groupId` 오타를 내거나, `enabled: false`로 끈 프로젝트를 `resume.json`이나 내부 링크에서 계속 참조하거나, `public/template/...` 플레이스홀더 이미지와 `"hello@example.com"` 예시 연락처를 남겨둔 채 운영 배포해도 `tsc --noEmit`은 아무 오류도 잡지 못합니다.

이 문제를 해결하기 위해 `portfolio-template`은 런타임 모듈 로드, 정적 자산 실존 검사(`content:check`), 운영 배포 준비성 검사(`content:ready`)의 **3단계 검증 게이트**를 직렬로 배치하고, `package.json`의 `"prebuild": "npm run content:check && npm run content:ready"` 훅으로 `next build` 진입 전에 반드시 통과하도록 강제합니다.

1. **1단계 — 모듈 로드 · 런타임 스키마 및 관계 그래프 검증(`src/lib/content-loader.ts`, `src/lib/content-schema.ts`):**
   `content-loader.ts`는 14개 JSON을 임포트한 즉시 `portfolioSource = loadPortfolioSource()`를 실행합니다. 각 파일은 `parseContentFile`을 통해 Zod v4 스키마(`safeParse`)를 통과해야 하며, 도메인 엔티티 스키마(`profileContentSchema`, `projectsContentSchema`, `resumeContentSchema`, `curationContentSchema`, `interviewMapContentSchema` 등)는 `.strict()`로 미정의 키 유입을 막고, 확장 여지가 필요한 외곽 컨테이너(`siteContentSchema`, `presentationContentSchema`)는 `.passthrough()`를 적용해 점진적 확장을 허용합니다. 단일 파일 파싱이 끝나면 파일 간 교차 불변식을 검사합니다.
   - **ID·순서 중복 탐지:** `projects.groups[].id`, `projects.groups[].order`, `projects.metrics[].id`, `projects.items[].id`, `projects.items[].order`, `techStack[].id`, `links[].id`, `journeyNarrative.milestones[].id`, `interviewMap.tracks[].id`, `curation.categories[].id`, `presentation.templates[].id`, `site.navigation[].href` 중복을 모두 수집합니다.
   - **참조 무결성:** `projects.items[].groupId` → `groupIds`, `projects.items[].stack[]` → `stackIds`, `resume.projectIds[]` / `journey[].projectId` / `journeyNarrative.milestones[].anchorProjectIds[]` / `interviewMap` 답변의 `projectId` / `curation.categories[].projectIds[]` → `enabledProjectIds`, `contact.preferred[]` → `enabledLinkIds`, `projects.metrics[].filter` → 활성 프로젝트·그룹·태그 집합을 대조합니다.
   - **내부 라우트 도달성:** `addInternalRouteIssue`는 `/`로 시작하는 내부 경로(`//` 제외)를 `new URL(href, "https://portfolio.invalid").pathname`으로 파싱한 뒤 `internalNavigationPages` 맵과 `/projects/<id>` 패턴으로 매핑합니다. 해당 페이지가 `site.pages[pageId] === false`로 비활성화되어 있거나, `/projects/<id>`가 `enabledProjectIds`에 없으면 `PortfolioContentError` 이슈에 추가합니다.
2. **2단계 — 빌드 전 정적 자산 실존 및 경로 탈출 검사(`scripts/validate-content.ts`, `src/lib/content-assets.ts`):**
   `npm run content:check`는 `loadPortfolioSource()`가 반환한 `PortfolioSource`를 `validatePortfolioAssets(..., resolve(process.cwd(), "public"))`에 넘깁니다. `collectAssetReferences`는 `site.socialImage`, `profile.photo.src`, `resume.downloadUrl`, 그리고 모든 프로젝트의 `screenshot.src`와 `screenshots[].src`를 수집합니다. 각 경로는 `resolve(publicRoot, "." + assetPath)`와 `relative(publicRoot, absoluteAssetPath)`로 정규화한 뒤, `pathFromPublic.startsWith("..")`이거나 `isAbsolute(pathFromPublic)`이거나 `!existsSync(absoluteAssetPath)`이면 경로 이탈 또는 누락 자산으로 보고합니다([`ch3-upload-directory-path-isolation`](../practice/ts/07-security-owasp-and-web-defense.md#ch3-upload-directory-path-isolation)).
3. **3단계 — 운영 배포 준비성 검사(`scripts/validate-content-readiness.ts`, `src/lib/content-readiness.ts`):**
   `npm run content:ready`는 `PORTFOLIO_CONTENT_MODE` 환경 변수를 읽어 모드를 결정합니다. 미설정·빈 문자열·`"template"`이면 데모/템플릿 모드로 간주해 플레이스홀더 검증을 건너뛰고 즉시 통과(`indexing` 비활성 상태)하며, `"template"`과 `"production"` 외의 값은 즉시 예외를 던집니다. `"production"` 모드에서는 `validateProductionReadiness`가 다음 다섯 범주를 한 번에 검사해 누락된 오류를 가리지 않고(`issues` 배열 누적) 모두 보고합니다.
   - **재귀적 플레이스홀더 마커 스캔:** 14개 JSON 객체 트리 전체를 `appendPath`로 JSONPath(`$.items[0].links[1].href` 형태)를 조립하며 순회해 9개 마커(`Your Name`, `your-handle`, `Your City`, `Your Program or Practice`, `hello@example.com`, `Example Project`, `placeholder`, `Replace this/the`, `starter`) 포함 여부를 대소문자 무시 단어 경계 정규식으로 검사합니다.
   - **운영 정적 자산 접두사 강제:** `site.socialImage`, `profile.photo`, `resume.downloadUrl` 필수 존재 여부와 함께 활성 프로젝트의 모든 이미지가 `/template/`이 아닌 `/content/` 경로 아래에 있는지 확인합니다.
   - **활성 프로젝트 · 연락 수단 최소 조건:** `enabled !== false`인 프로젝트가 최소 1개 이상이고 각 활성 프로젝트마다 예약 호스트가 아닌 공개 `http(s)` 링크가 1개 이상 있어야 하며, `links.json`에 `placements: ["contact"]`를 포함하고 사용 가능한 `mailto:`/`tel:`/공개 `http(s)` URL을 가진 연락 수단이 최소 1개 있어야 합니다.
   - **`SITE_URL` 공개 오리진 검증:** `parsePublicSiteUrl`은 `new URL(value)` 파싱 실패, `http:`/`https:` 이외 프로토콜, 로컬 루프백(`localhost`, `127.0.0.1`, `::1`, `*.localhost`), IANA 예약 도메인(`example.com`/`net`/`org`, `.example`, `.invalid`, `.test`), 그리고 URL 내 `username`/`password` 자격증명 포함을 모두 거부합니다.

### 1.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

검증 계층을 설계할 때 두 가지 대안을 기각했습니다. 첫째는 **첫 번째 검증 실패 시 즉시 `throw`하는 Fail-Fast 단일 에러 방식**입니다. 템플릿을 처음 복제한 사용자가 14개 JSON을 고칠 때 첫 오류만 보여 주면 `SITE_URL`을 고친 뒤 다음 빌드에서 `socialImage`가 터지고, 그 다음 빌드에서 `contact` 링크가 터지는 다중 왕복이 발생합니다. 이를 피하기 위해 `content-loader.ts`, `content-assets.ts`, `content-readiness.ts`는 모두 `issues` 배열에 `file`, `path`(JSONPath), `message`를 끝까지 수집한 뒤 `PortfolioContentError` 또는 `PortfolioReadinessError`로 한 번에 포맷해 출력합니다. 둘째는 **단일 엄격 모드만 두는 방식**입니다. 공개 템플릿 저장소 자체도 데모 사이트로 CI와 Vercel 배포를 통과해야 하므로, `PORTFOLIO_CONTENT_MODE`를 `"template"`(기본값)과 `"production"`으로 분리해 공개 템플릿 데모와 실제 개인 포트폴리오 운영 빌드가 동일한 코드·CI 워크플로를 공유하도록 설계했습니다.

```ts
// src/lib/content-schema.ts (발췌)
export const contentHrefSchema = nonEmptyString.refine(
  (href) =>
    href.startsWith("/") ||
    href.startsWith("#") ||
    href.startsWith("https://") ||
    href.startsWith("http://") ||
    href.startsWith("mailto:") ||
    href.startsWith("tel:"),
  "Use a root-relative path or an http(s), mailto, or tel URL.",
);

export const contentAssetPathSchema = nonEmptyString.refine(
  (assetPath) =>
    assetPath.startsWith("/content/") || assetPath.startsWith("/template/"),
  "Local assets must live under public/content or public/template.",
);
```

```ts
// src/lib/content-loader.ts (발췌: 내부 라우트 도달성 및 5종 디자인 완결성 검증)
function addInternalRouteIssue({
  enabledProjectIds,
  file,
  href,
  issues,
  path,
  routeKind,
  site,
}: {
  enabledProjectIds: Set<string>;
  file: string;
  href: string;
  issues: ContentValidationIssue[];
  path: string;
  routeKind: "link" | "navigation";
  site: z.output<typeof siteContentSchema>;
}) {
  if (!href.startsWith("/") || href.startsWith("//")) {
    return;
  }

  const pathname = new URL(href, "https://portfolio.invalid").pathname;
  if (pathname === "/") {
    return;
  }

  const projectMatch = pathname.match(/^\/projects\/([^/]+)\/?$/);
  const pageId = projectMatch
    ? "projects"
    : internalNavigationPages.get(pathname);

  if (!pageId) {
    issues.push({
      file,
      path,
      message: `Unsupported internal ${routeKind} route "${pathname}".`,
    });
    return;
  }

  if (site.pages?.[pageId] === false) {
    issues.push({
      file,
      path,
      message: `Internal ${routeKind} route "${pathname}" points to disabled page "${pageId}".`,
    });
  }

  if (projectMatch) {
    const projectId = decodeURIComponent(projectMatch[1]);
    if (!enabledProjectIds.has(projectId)) {
      issues.push({
        file,
        path,
        message: `Internal ${routeKind} route "${pathname}" points to unknown or disabled project "${projectId}".`,
      });
    }
  }
}
```

```ts
// src/lib/content-assets.ts (발췌: public/ 경계 탈출 및 실존 여부 확인)
export function validatePortfolioAssets(
  content: PortfolioSource,
  publicRoot: string,
) {
  const issues: ContentValidationIssue[] = [];

  for (const reference of collectAssetReferences(content)) {
    const absoluteAssetPath = resolve(publicRoot, `.${reference.assetPath}`);
    const pathFromPublic = relative(publicRoot, absoluteAssetPath);

    if (
      pathFromPublic.startsWith("..") ||
      isAbsolute(pathFromPublic) ||
      !existsSync(absoluteAssetPath)
    ) {
      issues.push({
        file: reference.file,
        path: reference.path,
        message: `Asset "${reference.assetPath}" does not exist under public/.`,
      });
    }
  }

  if (issues.length > 0) {
    throw new PortfolioContentError(issues);
  }

  return content;
}
```

```ts
// src/lib/content-readiness.ts (발췌: 9종 마커와 예약 호스트/로컬 URL 차단)
const placeholderMarkers = [
  { label: "Your Name", pattern: /\byour name\b/i },
  { label: "your-handle", pattern: /\byour-handle\b/i },
  { label: "Your City", pattern: /\byour city\b/i },
  {
    label: "Your Program or Practice",
    pattern: /\byour program(?: or practice)?\b/i,
  },
  { label: "hello@example.com", pattern: /\bhello@example\.com\b/i },
  { label: "Example Project", pattern: /\bexample[- ]project\b/i },
  { label: "placeholder", pattern: /\bplaceholder\b/i },
  { label: "Replace this/the", pattern: /\breplace (?:this|the)\b/i },
  { label: "starter", pattern: /\bstarter\b/i },
] as const;

function parsePublicSiteUrl(
  value: string | undefined,
  issues: PortfolioReadinessIssue[],
) {
  if (!value) {
    issues.push({
      file: "environment",
      path: "SITE_URL",
      message: "SITE_URL is required in production content mode.",
    });
    return undefined;
  }
  // ... URL 파싱 후 !["http:", "https:"].includes(siteUrl.protocol) || isLocal || isReservedHostname(hostname) || username !== "" || password !== "" 거부
}
```

### 1.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지 없이 Node.js v24 표준 API만으로 3단계 검증 게이트의 핵심 불변식(엄격 스키마 검증, 교차 참조 · 비활성 페이지 내부 링크 탐지, `public/` 경로 이탈 차단, 재귀 JSONPath 플레이스홀더 스캔 및 `SITE_URL` 공개 오리진 검증, 다중 이슈 일괄 리포팅)을 재구현하고 검증합니다.

```ts
import assert from "node:assert/strict";
import { isAbsolute, relative, resolve } from "node:path";

type Issue = { file: string; path: string; message: string };
type ContentMode = "template" | "production";

type MinimalSource = {
  site: {
    socialImage?: string;
    pages: Record<string, boolean>;
    navigation: Array<{ label: string; href: string }>;
  };
  profile: { name: string; photo?: { src: string } };
  projects: Array<{
    id: string;
    enabled?: boolean;
    groupId: string;
    screenshot: { src: string };
    links: Array<{ href: string; enabled?: boolean }>;
  }>;
  resume: { downloadUrl: string | null; projectIds: string[] };
  links: Array<{ id: string; href: string; enabled?: boolean; placements: string[] }>;
};

const PLACEHOLDER_MARKERS = [
  { label: "Your Name", pattern: /\byour name\b/i },
  { label: "hello@example.com", pattern: /\bhello@example\.com\b/i },
  { label: "placeholder", pattern: /\bplaceholder\b/i },
  { label: "starter", pattern: /\bstarter\b/i },
] as const;

const INTERNAL_PAGES = new Map<string, string>([
  ["/projects", "projects"],
  ["/about", "about"],
  ["/resume", "resume"],
  ["/contact", "contact"],
]);

function appendPath(path: string, key: string | number): string {
  if (typeof key === "number") return `${path}[${key}]`;
  return /^[a-zA-Z_$][\w$]*$/.test(key) ? `${path}.${key}` : `${path}[${JSON.stringify(key)}]`;
}

function validateReferencesAndRoutes(source: MinimalSource): Issue[] {
  const issues: Issue[] = [];
  const enabledProjectIds = new Set(
    source.projects.filter((p) => p.enabled !== false).map((p) => p.id),
  );

  source.site.navigation.forEach((item, index) => {
    if (!item.href.startsWith("/") || item.href.startsWith("//")) return;
    const pathname = new URL(item.href, "https://portfolio.invalid").pathname;
    if (pathname === "/") return;
    const projectMatch = pathname.match(/^\/projects\/([^/]+)\/?$/);
    const pageId = projectMatch ? "projects" : INTERNAL_PAGES.get(pathname);
    if (!pageId) {
      issues.push({
        file: "src/content/site.json",
        path: `$.navigation[${index}].href`,
        message: `Unsupported internal route "${pathname}".`,
      });
      return;
    }
    if (source.site.pages[pageId] === false) {
      issues.push({
        file: "src/content/site.json",
        path: `$.navigation[${index}].href`,
        message: `Internal route "${pathname}" points to disabled page "${pageId}".`,
      });
    }
  });

  source.resume.projectIds.forEach((projectId, index) => {
    if (!enabledProjectIds.has(projectId)) {
      issues.push({
        file: "src/content/resume.json",
        path: `$.projectIds[${index}]`,
        message: `Unknown project id "${projectId}".`,
      });
    }
  });

  return issues;
}

function validateAssets(
  assetRefs: Array<{ file: string; path: string; assetPath: string }>,
  publicRoot: string,
  existingFiles: Set<string>,
): Issue[] {
  const issues: Issue[] = [];
  for (const ref of assetRefs) {
    if (!ref.assetPath.startsWith("/content/") && !ref.assetPath.startsWith("/template/")) {
      issues.push({ file: ref.file, path: ref.path, message: "Invalid asset prefix." });
      continue;
    }
    const abs = resolve(publicRoot, `.${ref.assetPath}`);
    const rel = relative(publicRoot, abs);
    if (rel.startsWith("..") || isAbsolute(rel) || !existingFiles.has(abs)) {
      issues.push({
        file: ref.file,
        path: ref.path,
        message: `Asset "${ref.assetPath}" does not exist under public/.`,
      });
    }
  }
  return issues;
}

function collectPlaceholders(value: unknown, file: string, path: string, issues: Issue[]): void {
  if (typeof value === "string") {
    const hit = PLACEHOLDER_MARKERS.find((m) => m.pattern.test(value));
    if (hit) {
      issues.push({ file, path, message: `Replace "${hit.label}".` });
    }
    return;
  }
  if (Array.isArray(value)) {
    value.forEach((v, i) => collectPlaceholders(v, file, appendPath(path, i), issues));
    return;
  }
  if (value && typeof value === "object") {
    for (const [k, v] of Object.entries(value)) {
      collectPlaceholders(v, file, appendPath(path, k), issues);
    }
  }
}

function isValidPublicSiteUrl(raw: string | undefined): boolean {
  if (!raw) return false;
  try {
    const u = new URL(raw);
    const host = u.hostname.toLowerCase();
    const isLocal =
      host === "localhost" || host === "127.0.0.1" || host === "::1" || host.endsWith(".localhost");
    const isReserved =
      ["example.com", "example.net", "example.org"].some((d) => host === d || host.endsWith(`.${d}`)) ||
      [".example", ".invalid", ".test"].some((s) => host.endsWith(s));
    return (
      (u.protocol === "http:" || u.protocol === "https:") &&
      !isLocal &&
      !isReserved &&
      u.username === "" &&
      u.password === ""
    );
  } catch {
    return false;
  }
}

function validateReadiness(
  source: MinimalSource,
  mode: ContentMode,
  siteUrl: string | undefined,
): Issue[] {
  if (mode === "template") return [];
  const issues: Issue[] = [];
  if (!isValidPublicSiteUrl(siteUrl)) {
    issues.push({ file: "environment", path: "SITE_URL", message: "Invalid public SITE_URL." });
  }
  collectPlaceholders(source.profile, "src/content/profile.json", "$", issues);
  if (!source.site.socialImage?.startsWith("/content/")) {
    issues.push({ file: "src/content/site.json", path: "$.socialImage", message: "Missing /content/ socialImage." });
  }
  if (!source.resume.downloadUrl?.startsWith("/content/")) {
    issues.push({ file: "src/content/resume.json", path: "$.downloadUrl", message: "Missing /content/ downloadUrl." });
  }
  return issues;
}

// 1. 교차 참조·비활성 페이지 라우트 검출
const brokenSource: MinimalSource = {
  site: {
    socialImage: "/template/og.png",
    pages: { projects: true, about: false, resume: true, contact: true },
    navigation: [{ label: "About", href: "/about" }],
  },
  profile: { name: "Your Name" },
  projects: [
    {
      id: "demo-1",
      enabled: false,
      groupId: "g1",
      screenshot: { src: "/template/p.svg" },
      links: [],
    },
  ],
  resume: { downloadUrl: null, projectIds: ["demo-1"] },
  links: [{ id: "mail", href: "mailto:hello@example.com", placements: ["contact"] }],
};

const refIssues = validateReferencesAndRoutes(brokenSource);
assert.equal(refIssues.length, 2);
assert.equal(refIssues[0]?.path, "$.navigation[0].href");
assert.equal(refIssues[1]?.path, "$.projectIds[0]");

// 2. public/ 경로 탈출(..) 및 누락 자산 차단
const publicRoot = resolve("/virtual/public");
const assetIssues = validateAssets(
  [
    { file: "src/content/profile.json", path: "$.photo.src", assetPath: "/content/../../etc/passwd" },
    { file: "src/content/site.json", path: "$.socialImage", assetPath: "/content/missing.png" },
    { file: "src/content/projects.json", path: "$.items[0].screenshot.src", assetPath: "/template/ok.svg" },
  ],
  publicRoot,
  new Set([resolve(publicRoot, "./template/ok.svg")]),
);
assert.equal(assetIssues.length, 2);
assert.equal(assetIssues[0]?.path, "$.photo.src");
assert.equal(assetIssues[1]?.path, "$.socialImage");

// 3. template 모드는 통과하고 production 모드는 모든 누락을 한 번에 보고
assert.deepEqual(validateReadiness(brokenSource, "template", undefined), []);
const prodIssues = validateReadiness(brokenSource, "production", "https://example.com");
assert.equal(prodIssues.length, 4);
assert.deepEqual(
  prodIssues.map((i) => i.path),
  ["SITE_URL", "$.name", "$.socialImage", "$.downloadUrl"],
);
assert.equal(isValidPublicSiteUrl("https://user:pass@portfolio.dev"), false);
assert.equal(isValidPublicSiteUrl("https://portfolio.dev"), true);
console.log("Chapter 1 Three-Stage Zod & Readiness Gate verified.");
```

### 1.4 설계 검증 Q&A 및 운영 한계

> **설계 검증 Q&A**
> - **Q. 왜 `content-schema.ts`에서 프로젝트·프로필·이력서 스키마에는 `.strict()`를 쓰면서 `siteContentSchema`와 `presentationContentSchema`에는 `.passthrough()`를 썼습니까?**
>   **A.** `projects.json`이나 `profile.json`은 오타가 곧바로 빈 필드나 깨진 렌더링으로 이어지므로 미정의 키를 즉시 거부해야 합니다. 반면 `site.json`과 `presentation.json`은 테마별 보조 카피나 메타 확장 키를 추가할 때 기존 스키마 계약을 깨지 않도록 최상위 컨테이너에 `.passthrough()`를 두었으며, 실제 렌더링에 쓰이는 `pages.about`, `pages.projects`, `home.editorial` 등 하위 블록 내부에는 다시 `.strict()`를 적용해 오타를 차단합니다.
> - **Q. `content-loader.ts`가 Zod로 파싱한 뒤에도 `src/lib/portfolio/content.ts` 내부에 `as SiteContent`, `as PortfolioProject[]` 단언이 남아 있는 이유는 무엇입니까?**
>   **A.** `portfolioSource = loadPortfolioSource()`가 런타임에서 모든 14개 JSON의 구조와 교차 참조를 이미 검증한 뒤에 `content.ts`가 호출되기 때문에 런타임 안전성은 1단계 게이트가 보장합니다. `content.ts`의 단언은 Zod 추론 타입(`z.output<Schema>`)을 도메인 공개 타입(`SiteContent`, `PortfolioProject`)으로 좁히는 역할(예: `groupId` 조회로 `category` 속성을 합친 뒤 타입 맞춤)이며, `portfolioPresentation`에는 `satisfies PresentationContent`를 병행해 필드 누락을 컴파일 타임에도 점검합니다.
> - **Q. `content:ready`를 통과하면 운영 배포 콘텐츠의 모든 품질 문제가 해결됩니까?**
>   **A.** 아닙니다. `content-readiness.ts`는 9개 템플릿 마커 문자열 부재, `/content/` 경로 접두사, 공용 `http(s)` URL 형식과 예약 도메인 배제까지만 검사하며, 문장의 사실 여부나 외부 GitHub/데모 URL이 실제로 HTTP 200을 반환하는지는 판정하지 않습니다. 또한 `validateBuildReadiness`만 단독 호출할 때는 파일 실존을 보지 않으므로 `prebuild`에서 반드시 `content:check && content:ready` 두 단계를 함께 실행해야 합니다.

---

<a id="ch2-viewmodel-five-design-separation"></a>
## 2장. 공통 페이지 ViewModel과 5종 독립 디자인 렌더러 분리 아키텍처

### 2.1 문제 정의와 기저 런타임·시스템 원리

동일한 포트폴리오 콘텐츠를 다섯 가지 완전히 다른 미학(`design`, `classic`, `editorial`, `brutalist`, `cinematic`)으로 제공하려면 두 가지 상충하는 요구를 동시에 만족해야 합니다.

1. **도메인 계산과 시각 표현의 분리:** 추천 프로젝트 필터링(`featured`), 메트릭 집계(`getProjectMetricValue`), 프로젝트 라이브 상태 판정(`deployment.status === "live" && getProjectLink(project, "demo")`), 연락처 우선순위 해석(`getPreferredContactLinks`), 여정/큐레이션/인터뷰 맵 조인(`projectById`) 같은 도메인 로직이 5종 렌더러 컴포넌트 안에 복제되면 테마마다 숫자와 링크 노출 정책이 어긋납니다.
2. **라우트별 최소 데이터 계약과 5종 레이아웃 자유도 보장:** 단일 CSS 변수만 교체하는 방식으로는 `classic`의 인터랙티브 터미널 히어로, `editorial`의 볼륨/이슈 번호 기반 인쇄 스프레드, `brutalist`의 인덱스 번호 스탬프 모듈 그리드, `cinematic`의 챕터 번호 중심 다크 아카이브 구조를 표현하기 어렵습니다. 반대로 각 렌더러에 거대한 `PortfolioContent` 전체를 통째로 넘기면 특정 페이지(`project-detail` 등)가 관계없는 `resume`·`curation` 데이터에 암묵적으로 결합하는 문제가 생깁니다.

`portfolio-template`은 이를 **정규화(`content.ts`) → 셀렉터(`selectors.ts`) → 라우트 전용 `ViewModel`(`view-models.ts`) → 디자인 레지스트리(`designs/registry.tsx`) → 5종 독립 렌더러(`src/designs/*`)** 5계층으로 분리해 해결합니다.

- **1계층 정규화 (`src/lib/portfolio/content.ts`):** `portfolioSource`를 받아 `projectGroups`를 `order` 오름차순으로, `journey`를 `date`·`title` 순으로 정렬하고, `enabled === false`인 프로젝트와 링크를 걸러낸 뒤 `groupId`에 대응하는 `category` 라벨을 각 프로젝트에 부착합니다.
- **2계층 도메인 셀렉터 (`src/lib/portfolio/selectors.ts`):** `getProjectMetricValue`는 `projectMatchesMetricFilter`(`projectIds`, `groupIds`, `tags`, `featured`, `deploymentStatuses`)를 통과한 프로젝트 수 또는 하이라이트 개수를 집계합니다. `getProjectLinksForPlacement`는 `"card"` \| `"detail"` 배치 필터링 과정에서 `link.type === "demo"`인 경우 `isProjectLive(project)`(배포 상태 `"live"`이면서 `"demo"` 링크 존재)를 만족할 때만 노출합니다.
- **3계층 라우트 전용 `ViewModel` (`src/lib/portfolio/view-models.ts`):** 핵심 타입 설계는 `RouteViewModel<VisibleContentKey, RouteFields>`입니다.

```ts
type RouteViewModel<
  VisibleContentKey extends keyof PortfolioContent,
  RouteFields extends object,
> = RouteViewModelBase &
  Pick<PortfolioContent, VisibleContentKey> &
  RouteFields & {
    readonly [Key in Exclude<
      keyof PortfolioContent,
      SharedContentKey | VisibleContentKey
    >]: never;
  };
```

  이 mapped type 덕분에 예를 들어 `ProjectDetailViewModel`은 `VisibleContentKey`가 `never`이고 `detailLinks`, `project`, `stackItems`, `supportingImages`만 열려 있으며, `resume`이나 `curation` 같은 비대상 키를 읽으려 하면 타입 검사에서 즉시 `never` 오류로 차단됩니다.
- **4계층 동적 디자인 레지스트리 (`src/designs/registry.tsx`, `src/designs/types.ts`, `src/designs/config.ts`):** `DesignRouteRequestProps`는 8개 라우트(`"home"`, `"projects"`, `"project-detail"`, `"about"`, `"resume"`, `"contact"`, `"journey"`, `"interview-map"`)와 각 `ViewModel`을 1:1 매핑한 판별 유니온입니다. `renderDesignRoute(designId, props)`는 `routeLoaders[designId]` 맵에서 선택된 테마 모듈만 동적 `import()`로 불러와 렌더링합니다.
- **5계층 5종 렌더러의 구조적 분화 및 공통 계약:**
  - `design`과 `classic`은 `src/designs/shell-props.ts`의 `createDesignShellProps`를 거쳐 공용 `PageShell`(`SiteHeader`, `SiteFooter`)을 재사용하며 `data-route-renderer="design" | "classic"`과 8개의 라우트별 파일(`home-route.tsx` ~ `interview-map-route.tsx`)로 구성됩니다.
  - `editorial`, `brutalist`, `cinematic`은 헤더·내비게이션·아카이브 레이아웃 자체를 독자적으로 구현하는 단일 라우트 스위처(`editorial-route.tsx`, `brutalist-route.tsx`, `cinematic-route.tsx`)와 전용 CSS 모듈(`.module.css`)을 가집니다.
  - 다섯 렌더러는 서로 다른 DOM 트리를 가지더라도 반드시 **2가지 공통 계약**을 지켜야 합니다. 첫째는 `globals.css`의 `[data-site-design="<id>"]` 토큰 스코프에 7대 토큰 패밀리(`--type-display`, `--type-body`, `--space-section`, `--breakpoint-content`, `--motion-fast`, `--layer-navigation`, `--content-width`)를 명시하는 것이며(`design-tokens.test.ts` 검증), 둘째는 루트 래퍼의 `data-site-design` 속성과 핵심 UI 단위의 `data-visual` 마커(`header`, `hero`, `footer`, `project-card`, `project-hero`)를 정확히 1개씩(카드는 1개 이상) 부여하는 것입니다(`visual-markers.test.tsx`, `route-view-models.test.tsx` 검증).

### 2.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

다섯 디자인을 구현하는 방식으로 **단일 JSX 트리에 CSS 변수만 바꿔 끼우는 방식**을 기각했습니다. CSS 변수만 바꾸면 색상과 폰트만 달라질 뿐, `classic`의 터미널 프롬프트와 `editorial`의 신문형 리드 칼럼, `brutalist`의 인덱스 넘버 그리드, `cinematic`의 풀스크린 장(Chapter) 전환처럼 정보 위계와 DOM 구조 자체가 다른 레이아웃을 구현하기 위해 컴포넌트 곳곳에 `if (designId === "brutalist")` 분기가 난무하게 됩니다. 반대로 `RouteViewModel`을 공통 계약으로 고정하고 5개 디자인 디렉터리로 렌더링을 완전히 격리하면, 데이터 규칙은 한 곳에서 테스트(`view-models.test.ts`, `portfolio.test.ts`)하고 각 테마는 `data-site-design`과 `data-visual` 마커 계약만 준수하면 독립적으로 진화할 수 있습니다.

| 디자인 ID | `config.ts` 대표 스워치 | 레이아웃 및 셸 구조 | `globals.css` 토큰 스케일(`--type-display` / `--content-width` / `--motion-fast`) |
| :--- | :--- | :--- | :--- |
| `design` | `#f7faf8`, `#008c89`, `#4f46e5` | 공용 `PageShell` + 제품 쇼케이스 히어로(`data-route-renderer="design"`) | `clamp(3rem, 7vw, 4.5rem)` / `72rem` / `180ms` |
| `classic` | `#1f2023`, `#9cc8b1`, `#7aa7ff` | 공용 `PageShell` + `AnimatedTerminal` 히어로(`data-route-renderer="classic"`) | `clamp(3rem, 7vw, 4.5rem)` / `72rem` / `220ms` |
| `editorial` | `#f2ebdd`, `#171614`, `#d64b32` | 독립 `editorial-route.tsx` + `editorial-route.module.css` (이슈·볼륨 인쇄 스프레드) | `clamp(3.5rem, 8vw, 8rem)` / `80rem` / `200ms` |
| `brutalist` | `#f4f0e8`, `#2e5bff`, `#e6ff3f` | 독립 `brutalist-route.tsx` + `brutalist.module.css` (고대비 모듈 그리드·디버그 라벨) | `clamp(3.5rem, 8vw, 8rem)` / `90rem` / `140ms` |
| `cinematic` | `#0a0b0e`, `#d9d2c4`, `#c98a4a` | 독립 `cinematic-route.tsx` + `cinematic.module.css` (다크 챕터 중심 아카이브) | `clamp(3.8rem, 9vw, 10rem)` / `88rem` / `240ms` |

```ts
// src/lib/portfolio/view-models.ts (발췌: RouteViewModel의 never 마스킹과 ProjectDetailViewModel 조립)
type RouteViewModel<
  VisibleContentKey extends keyof PortfolioContent,
  RouteFields extends object,
> = RouteViewModelBase &
  Pick<PortfolioContent, VisibleContentKey> &
  RouteFields & {
    readonly [Key in Exclude<
      keyof PortfolioContent,
      SharedContentKey | VisibleContentKey
    >]: never;
  };

export function createProjectDetailViewModel(
  content: PortfolioContent,
  projectId: string,
): ProjectDetailViewModel | null {
  const project = content.projects.find((item) => item.id === projectId);
  if (!project) return null;

  const stackById = new Map(
    content.techStack.map((item) => [item.id, item]),
  );

  return {
    ...createRouteViewModelBase(content),
    detailLinks: getProjectDetailLinks(project),
    project,
    route: "project-detail",
    stackItems: project.stack.map(
      (id) =>
        stackById.get(id) ?? {
          color: "#9cc8b1",
          icon: "tool",
          id,
          label: id,
        },
    ),
    supportingImages: project.screenshots.filter(
      (image) => image.src !== project.screenshot.src,
    ),
  } as ProjectDetailViewModel;
}
```

```tsx
// src/designs/registry.tsx (발췌: 동적 import 기반 5종 디자인 라우트 디스패처)
const routeLoaders: Record<SiteDesignId, () => Promise<DesignModule>> = {
  design: () => import("./design"),
  classic: () => import("./classic"),
  editorial: () => import("./editorial"),
  brutalist: () => import("./brutalist"),
  cinematic: () => import("./cinematic"),
};

export async function renderDesignRoute(
  designId: SiteDesignId,
  props: DesignRouteRequestProps,
): Promise<ReactElement | null> {
  const loader = routeLoaders[designId];
  const { default: Renderer } = await loader();
  const rendererProps: DesignRouteProps = {
    content: props.viewModel,
    contentDebug: props.contentDebug,
    currentPath: props.currentPath,
    project:
      props.viewModel.route === "project-detail"
        ? props.viewModel.project
        : undefined,
    route: props.route,
  };

  return <Renderer {...rendererProps} />;
}
```

### 2.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 `portfolio-template`의 도메인 정규화(활성 필터·정렬), `isProjectLive` 연동 링크 배치 필터링, `getProjectMetricValue` 다중 조건 집계, `RouteViewModel` 팩토리와 5종 디자인 레지스트리 디스패치, 그리고 CSS 토큰·`data-visual` 마커 계약을 순수 TypeScript로 재구현해 불변식을 검증합니다.

```ts
import assert from "node:assert/strict";

type SiteDesignId = "design" | "classic" | "editorial" | "brutalist" | "cinematic";
type DeploymentStatus = "live" | "archived" | "source-only";
type LinkPlacement = "hero" | "card" | "detail" | "footer" | "contact";

type LinkItem = {
  id?: string;
  type: "demo" | "source" | "email";
  label: string;
  href: string;
  enabled?: boolean;
  placements?: LinkPlacement[];
};

type ProjectItem = {
  id: string;
  groupId: string;
  tags: string[];
  featured?: boolean;
  enabled?: boolean;
  deployment: { status: DeploymentStatus; label: string };
  highlights: string[];
  stack: string[];
  screenshot: { src: string };
  screenshots: Array<{ src: string }>;
  links: LinkItem[];
};

type MetricDef = {
  id: string;
  aggregate: "projects" | "highlights";
  filter?: {
    groupIds?: string[];
    tags?: string[];
    featured?: boolean;
    deploymentStatuses?: DeploymentStatus[];
  };
};

function isProjectLive(project: ProjectItem): boolean {
  return (
    project.deployment.status === "live" &&
    project.links.some((l) => l.enabled !== false && l.type === "demo")
  );
}

function getProjectLinksForPlacement(
  project: ProjectItem,
  placement: LinkPlacement,
): LinkItem[] {
  return project.links.filter((link) => {
    if (link.enabled === false || !link.placements?.includes(placement)) return false;
    if (link.type === "demo") return isProjectLive(project);
    return true;
  });
}

function evaluateMetric(projects: ProjectItem[], metric: MetricDef): number {
  const matched = projects.filter((p) => {
    const f = metric.filter;
    if (!f) return true;
    if (f.groupIds && !f.groupIds.includes(p.groupId)) return false;
    if (f.tags && !f.tags.every((t) => p.tags.includes(t))) return false;
    if (f.featured !== undefined && Boolean(p.featured) !== f.featured) return false;
    if (f.deploymentStatuses && !f.deploymentStatuses.includes(p.deployment.status)) {
      return false;
    }
    return true;
  });
  if (metric.aggregate === "highlights") {
    return matched.reduce((acc, p) => acc + p.highlights.length, 0);
  }
  return matched.length;
}

type HomeVM = {
  route: "home";
  featuredProjects: ProjectItem[];
  metricValues: Record<string, number>;
};

type ProjectDetailVM = {
  route: "project-detail";
  project: ProjectItem;
  detailLinks: LinkItem[];
  supportingImages: Array<{ src: string }>;
};

type RouteVM = HomeVM | ProjectDetailVM;

const DESIGN_REGISTRY: Record<SiteDesignId, (vm: RouteVM) => { htmlAttr: string; markers: string[] }> = {
  design: (vm) => ({
    htmlAttr: `data-site-design="design" data-route-renderer="design"`,
    markers: vm.route === "home" ? ["header", "hero", "footer"] : ["header", "project-hero", "footer"],
  }),
  classic: (vm) => ({
    htmlAttr: `data-site-design="classic" data-route-renderer="classic"`,
    markers: vm.route === "home" ? ["header", "hero", "footer"] : ["header", "project-hero", "footer"],
  }),
  editorial: (vm) => ({
    htmlAttr: `data-site-design="editorial"`,
    markers: vm.route === "home" ? ["header", "hero", "footer"] : ["header", "project-hero", "footer"],
  }),
  brutalist: (vm) => ({
    htmlAttr: `data-site-design="brutalist"`,
    markers: vm.route === "home" ? ["header", "hero", "footer"] : ["header", "project-hero", "footer"],
  }),
  cinematic: (vm) => ({
    htmlAttr: `data-site-design="cinematic"`,
    markers: vm.route === "home" ? ["header", "hero", "footer"] : ["header", "project-hero", "footer"],
  }),
};

const rawProjects: ProjectItem[] = [
  {
    id: "alpha",
    groupId: "featured-work",
    tags: ["nextjs", "ts"],
    featured: true,
    enabled: true,
    deployment: { status: "live", label: "Live" },
    highlights: ["h1", "h2"],
    stack: ["nextjs"],
    screenshot: { src: "/content/alpha-1.png" },
    screenshots: [{ src: "/content/alpha-1.png" }, { src: "/content/alpha-2.png" }],
    links: [
      { type: "demo", label: "Demo", href: "https://alpha.dev", placements: ["card", "detail"] },
      { type: "source", label: "GitHub", href: "https://github.com/u/alpha", placements: ["detail"] },
    ],
  },
  {
    id: "beta",
    groupId: "systems",
    tags: ["ts"],
    featured: false,
    enabled: true,
    // status가 archived이면 demo 링크가 있어도 card/detail에 노출하지 않는다
    deployment: { status: "archived", label: "Archived" },
    highlights: ["h3"],
    stack: ["ts"],
    screenshot: { src: "/content/beta-1.png" },
    screenshots: [],
    links: [
      { type: "demo", label: "Old Demo", href: "https://old.dev", placements: ["card", "detail"] },
      { type: "source", label: "Source", href: "https://github.com/u/beta", placements: ["card", "detail"] },
    ],
  },
  {
    id: "hidden",
    groupId: "systems",
    tags: ["ts"],
    enabled: false,
    deployment: { status: "source-only", label: "Source" },
    highlights: ["h4", "h5"],
    stack: ["ts"],
    screenshot: { src: "/content/h.png" },
    screenshots: [],
    links: [],
  },
];

const activeProjects = rawProjects.filter((p) => p.enabled !== false);

// 1. 비활성 프로젝트 제외 및 live/archived 링크 배치 필터링
assert.equal(activeProjects.length, 2);
assert.equal(isProjectLive(activeProjects[0]!), true);
assert.equal(isProjectLive(activeProjects[1]!), false);
assert.deepEqual(
  getProjectLinksForPlacement(activeProjects[1]!, "detail").map((l) => l.type),
  ["source"],
);

// 2. 메트릭 집계 검증
const liveHighlights = evaluateMetric(activeProjects, {
  id: "liveHighlights",
  aggregate: "highlights",
  filter: { deploymentStatuses: ["live"] },
});
assert.equal(liveHighlights, 2);

// 3. ProjectDetail supportingImages에서 대표 screenshot 중복 제거 검증
const detailVm: ProjectDetailVM = {
  route: "project-detail",
  project: activeProjects[0]!,
  detailLinks: getProjectLinksForPlacement(activeProjects[0]!, "detail"),
  supportingImages: activeProjects[0]!.screenshots.filter(
    (img) => img.src !== activeProjects[0]!.screenshot.src,
  ),
};
assert.deepEqual(detailVm.supportingImages, [{ src: "/content/alpha-2.png" }]);

// 4. 5종 디자인 레지스트리 계약(data-site-design 및 data-visual 마커) 검증
const designs: SiteDesignId[] = ["design", "classic", "editorial", "brutalist", "cinematic"];
for (const d of designs) {
  const out = DESIGN_REGISTRY[d](detailVm);
  assert.ok(out.htmlAttr.includes(`data-site-design="${d}"`));
  assert.deepEqual(out.markers, ["header", "project-hero", "footer"]);
}
console.log("Chapter 2 ViewModel & 5-Design Renderer Separation verified.");
```

### 2.4 설계 검증 Q&A 및 운영 한계

> **설계 검증 Q&A**
> - **Q. `view-models.ts`에서 `RouteViewModel`이 비대상 필드를 `never`로 잠그는데도 팩토리 함수 반환부에 `as HomeViewModel` 단언을 쓰는 이유는 무엇입니까?**
>   **A.** TypeScript에서 `{ ...base, ...fields }` 객체 리터럴은 명시하지 않은 `never` 선택적/필수 키(`readonly [Key in Exclude<...>]: never`)를 자동으로 만족하지 못합니다. 팩토리는 허용된 키만 정확히 조립한 뒤 `as HomeViewModel`로 경계를 닫고, 호출 측 렌더러는 `HomeViewModel`을 받아 비대상 키(`resume` 등)에 접근하려는 실수를 컴파일 오류로 차단합니다. 만약 팩토리 자체가 잘못된 필드를 넣는 경우는 `src/lib/portfolio/view-models.test.ts`가 런타임으로 교차 검증합니다.
> - **Q. `design`과 `classic`만 `PageShell`을 공유하고 나머지 세 테마(`editorial`, `brutalist`, `cinematic`)가 자체 헤더·푸터를 구현하면 중복이 생기지 않습니까?**
>   **A.** `editorial`, `brutalist`, `cinematic`은 헤더 안에 들어가는 요소 자체(예: `editorial`의 볼륨/이슈 번호 kicker, `brutalist`의 디버그 힌트 배지, `cinematic`의 브랜드 부제)가 다르기 때문에 억지로 `PageShell`에 수많은 슬롯 props를 추가하는 편이 오히려 결합도를 높입니다. 대신 모든 테마가 공통 `DesignSwitcher` 서버 컴포넌트와 `getTemplateHref` 링크 전파기, 그리고 `data-site-design` + `data-visual` 마커 계약을 공유해 기능 일관성과 E2E 테스트 동등성을 유지합니다.
> - **Q. `designs/registry.tsx`에서 `routeLoaders`로 동적 `import()`를 쓰면 선택되지 않은 나머지 4개 테마의 JS/CSS가 번들에 전혀 포함되지 않습니까?**
>   **A.** 동적 `import()`는 서버 측에서 필요한 디자인 모듈만 로드하므로 런타임 JS 실행과 Server Component 트리 조립은 선택된 1개 디자인으로 제한됩니다. 다만 CSS 관점에서는 `src/app/globals.css`에 `design`/`classic` 토큰과 공용 유틸리티가 함께 들어 있고 Next.js 번들링 그래프상 클라이언트 매니페스트에 공통 청크가 공유되므로, `performance/route-budgets.json`에서 라우트별 JS/CSS 총량을 감시하는 게이트를 별도로 운영합니다.

---

<a id="ch3-ssr-theme-hydration-seo"></a>
## 3장. URL 쿼리 기반 SSR 테마 렌더링, 하이드레이션 경합 해결과 로컬 폰트·SEO

### 3.1 문제 정의와 기저 런타임·시스템 원리

다섯 가지 디자인 테마를 하나의 Next.js 앱에서 전환할 때 흔히 쓰는 `localStorage` + React `Context` 방식은 세 가지 구조적 결함을 만듭니다. 첫째, 서버는 클라이언트의 `localStorage`를 읽을 수 없으므로 첫 SSR HTML을 기본 테마로 내려보낸 뒤 클라이언트 마운트 시점에 테마를 바꿔 치기 해 **화면 깜빡임(FOUC)** 또는 레이아웃 이동(CLS)이 발생합니다. 둘째, 루트 레이아웃이나 페이지 전체를 `"use client"`로 전환해야 해 서버 컴포넌트의 무번들 이점을 잃습니다. 셋째, 특정 테마 URL(`/?view=brutalist`)을 그대로 공유하거나 Lighthouse/Playwright로 독립 측정하기 어렵습니다.

`portfolio-template`은 테마 상태의 원천을 **URL 쿼리(`?view=`)**로 끌어올려 서버 첫 응답에서 테마를 확정하고, 클라이언트 상호작용은 최소 아일랜드 2개로만 축소해 이 문제를 해결합니다.

1. **URL 쿼리 기반 서버 첫 응답 테마 렌더링(`src/lib/portfolio/page-context.ts`) 및 링크 전파(`src/lib/portfolio/template-href.ts`):**
   - 각 App Router 페이지(`src/app/page.tsx`, `src/app/projects/page.tsx` 등 8개 라우트)는 Next.js 16의 비동기 `searchParams: Promise<...>`를 `resolvePortfolioPageContext`에 전달합니다.
   - `resolveHomeTemplateId(query.view, content.presentation)`은 `query.view`(배열인 경우 첫 원소)가 `presentation.templates`에 등록된 유효 ID일 때만 해당 `SiteDesignId`를 채택하고, 유효하지 않거나 생략된 경우 `defaultHomeTemplate`(`"editorial"`)으로 폴백합니다.
   - 사용자가 선택한 테마가 하위 페이지 이동 후에도 유지되도록 `createTemplateHref(href, templateId, defaultTemplateId, options)`가 모든 내부 링크(`/...`, `//` 제외)를 재작성합니다. 이때 `templateId === defaultTemplateId`이고 `alwaysInclude`가 꺼져 있으면 `?view=` 파라미터를 **명시적으로 제거(`params.delete("view")`)**해 기본 테마 URL을 `/`·`/projects`처럼 깨끗한 정식(canonical) 형태로 유지하며, `?debug=content` 활성 상태와 `#hash` 프래그먼트 위치를 정확히 보존합니다.
   - 모든 내부 `<Link>` 컴포넌트(`site-shell.tsx`, `content-link.tsx`, `design-switcher.tsx`, 5종 테마 내 링크)에는 `prefetch={false}`를 명시해 초기 로드 시 방문하지 않은 7개 라우트의 `_rsc` 페이로드가 미리 요청되지 않도록 제어합니다(`tests/e2e/performance.spec.ts`에서 `_rsc` 요청 0건 단언).

2. **최소 클라이언트 아일랜드와 네이티브 `<details>` 하이드레이션 경합 해결(`design-switcher.tsx`, `design-switcher-close.tsx`):**
   `src/components/portfolio/` 내 19개 컴포넌트 중 `"use client"` 지시어를 가진 파일은 단 2개(`design-switcher-close.tsx`, `animated-terminal.tsx`)뿐입니다. 특히 테마 스위처 `DesignSwitcher` 자체는 서버 컴포넌트이며, HTML 네이티브 `<details>` / `<summary>` 요소만으로 JavaScript 로드 전에도 메뉴를 열고 닫을 수 있습니다.
   그러나 네이티브 `<details>`는 **하이드레이션 전 클릭 또는 브라우저 뒤로가기 복원 경합**이라는 미묘한 React 19 함정을 유발합니다([`streaming-ssr-selective-hydration-mismatch`](../web/react-nextjs.md#streaming-ssr-selective-hydration-mismatch)). 서버가 렌더링한 초기 HTML의 `<details>`에는 `open` 속성이 없지만, 브라우저가 히스토리 복원으로 `open` 상태를 되살리거나 사용자가 JS 하이드레이션 완료 직전에 `<summary>`를 클릭하면 실제 DOM에는 `open`이 붙은 상태에서 `hydrateRoot`가 실행됩니다. 이때 React는 서버 스냅샷(`open` 없음)과 클라이언트 DOM(`open` 있음)의 불일치로 하이드레이션 경고를 발생시킵니다. 이를 막기 위해 `design-switcher.tsx`는 `<details className={styles.root} suppressHydrationWarning>`을 선언하고, `design-switcher.test.tsx`는 `renderToString`으로 HTML을 만든 뒤 하이드레이션 직전에 `details.open = true`를 수동 주입하고 `hydrateRoot` + `vi.spyOn(console, "error")`로 경고가 0건임을 직접 검증합니다. 닫기 버튼(`DesignSwitcherClose`)만 별도 16줄 클라이언트 아일랜드로 분리해 모바일/키보드 닫기 시 `details?.removeAttribute("open")` 후 `summary?.focus()`로 포커스를 복원합니다.

3. **로컬 가변 폰트 3종 전략과 `PORTFOLIO_CONTENT_MODE` 기반 SEO · JSON-LD XSS 방어(`layout.tsx`, `site-metadata.ts`, `structured-data.tsx`):**
   - **로컬 폰트(`src/app/layout.tsx`, `src/app/local-fonts.test.ts`):** `Geist-Variable.woff2`(69,760B), `GeistMono-Variable.woff2`(71,596B), `SourceHanSerifKR-Variable.woff2`(4,751,636B)를 `next/font/local`로 등록하되 모두 `display: "optional"`을 사용해 폰트 스왑으로 인한 CLS를 억제합니다. 4.75MB에 달하는 `SourceHanSerifKR-Variable.woff2`는 `preload: false`이고 `site.language.toLowerCase().startsWith("ko")`일 때만 CSS 변수 클래스를 연결해 비한국어(`"en"`) 설정에서는 fallback serif(`"Iowan Old Style", Baskerville, Georgia, serif`)를 사용합니다. `GeistMono-Variable.woff2` 역시 `preload: false`로 설정되어 `design`·`editorial` 홈 등 모노스페이스 폰트를 쓰지 않는 화면에서는 네트워크 폰트 요청 자체가 발생하지 않습니다(`performance.spec.ts` 검증).
   - **SEO와 JSON-LD Stored XSS 방어(`src/lib/site-metadata.ts`, `src/components/portfolio/structured-data.tsx`):** `PORTFOLIO_CONTENT_MODE === "template"`에서는 검색엔진 인덱싱을 막기 위해 `robots: { index: false, follow: false }`, `/robots.txt` `Disallow: /`, 빈 `sitemap.xml`을 반환하며, `"production"` 모드에서만 `SITE_URL` 기준 `metadataBase`, `sitemap.xml`, 그리고 `Person`/`WebSite`/`CreativeWork` JSON-LD를 출력합니다. `StructuredData`는 `dangerouslySetInnerHTML`에 들어가기 전에 `serializeStructuredData`로 `<`, `>`, `&`를 `\u003c`, `\u003e`, `\u0026`으로 치환해 `</script>` 조기 탈출 인젝션을 차단합니다([`ssr-seo-soft-404-canonical-jsonld-xss`](../web/react-nextjs.md#ssr-seo-soft-404-canonical-jsonld-xss)).

### 3.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

테마 전환기로 React `useState` 기반 커스텀 드롭다운이나 Radix/Headless UI 팝오버를 도입하는 대안을 기각했습니다. 커스텀 JS 상태 드롭다운을 쓰면 헤더 전체 또는 `DesignSwitcher` 전체가 `"use client"`로 내려가 모든 라우트에 클라이언트 상태 코드와 포커스 트랩 라이브러리가 따라붙고, JS 하이드레이션 이전 클릭이 무반응으로 씹힙니다. 대신 HTML 표준 `<details>`/`<summary>`에 `suppressHydrationWarning`을 결합하고 닫기 버튼(`DesignSwitcherClose`)만 아일랜드로 떼어냄으로써, JS 로드 전에도 테마 목록이 즉시 열리며 E2E 상호작용 지연(INP 상한) 역시 200ms 이하로 유지할 수 있습니다.

```ts
// src/lib/portfolio/template-href.ts (전체: 기본 테마 생략 및 hash/debug 보존)
export function createTemplateHref(
  href: string,
  templateId: HomeTemplateId | undefined,
  defaultTemplateId: HomeTemplateId,
  options: { alwaysInclude?: boolean; contentDebug?: boolean } = {},
) {
  if (!templateId || !href.startsWith("/") || href.startsWith("//")) {
    return href;
  }

  const hashIndex = href.indexOf("#");
  const withoutHash = hashIndex === -1 ? href : href.slice(0, hashIndex);
  const hash = hashIndex === -1 ? "" : href.slice(hashIndex);
  const [pathname, query] = withoutHash.split("?", 2);
  const params = new URLSearchParams(query);
  const shouldIncludeView =
    options.alwaysInclude || templateId !== defaultTemplateId;

  if (shouldIncludeView) {
    params.set("view", templateId);
  } else {
    params.delete("view");
  }

  if (options.contentDebug) {
    params.set("debug", "content");
  }

  const queryString = params.toString();

  return `${pathname}${queryString ? `?${queryString}` : ""}${hash}`;
}
```

```tsx
// src/components/portfolio/design-switcher.tsx (발췌) & design-switcher-close.tsx (전체)
export function DesignSwitcher({ activeId, contentDebug, currentPath, defaultId, templates, ui }: ...) {
  // ...
  return (
    <details className={styles.root} suppressHydrationWarning>
      <summary aria-label={ui.designSwitcherAriaTemplate.replace("{label}", activeLabel)}>
        <span className={styles.count}>{countLabel}</span>
        <span className={styles.label}>{activeLabel}</span>
      </summary>
      <nav aria-label={ui.designNavigationAriaLabel} className={styles.panel}>
        <div className={styles.sheetHeader}>
          <strong>{ui.designNavigationAriaLabel}</strong>
          <DesignSwitcherClose label={ui.designSwitcherCloseLabel} />
        </div>
        {/* SITE_DESIGNS.map -> <Link href={createTemplateHref(...)} prefetch={false} /> */}
      </nav>
    </details>
  );
}

// src/components/portfolio/design-switcher-close.tsx
"use client";

export function DesignSwitcherClose({ label }: { label: string }) {
  return (
    <button
      aria-label={label}
      onClick={(event) => {
        const details = event.currentTarget.closest("details");
        const summary = details?.querySelector<HTMLElement>(":scope > summary");

        details?.removeAttribute("open");
        summary?.focus();
      }}
      type="button"
    >
      <span aria-hidden="true">×</span>
    </button>
  );
}
```

```ts
// src/lib/site-metadata.ts (발췌: JSON-LD XSS 치환 및 template 모드 차단)
export function createRobots({ mode, siteUrl }: { mode: PortfolioContentMode; siteUrl?: URL }): MetadataRoute.Robots {
  if (mode === "template") {
    return { rules: { disallow: "/", userAgent: "*" } };
  }
  if (!siteUrl) {
    throw new Error("A production site URL is required to create robots.txt.");
  }
  return {
    host: siteUrl.origin,
    rules: { allow: "/", userAgent: "*" },
    sitemap: absoluteSiteUrl("/sitemap.xml", siteUrl),
  };
}

export function serializeStructuredData(data: StructuredData) {
  return JSON.stringify(data)
    .replaceAll("<", "\\u003c")
    .replaceAll(">", "\\u003e")
    .replaceAll("&", "\\u0026");
}
```

### 3.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 `?view=` 서버 테마 해석, `createTemplateHref` 쿼리·디버그·해시 병합 불변식, `serializeStructuredData`의 `</script>` 탈출 문자 이스케이프, `template` vs `production` 로봇/사이트맵 분기, 그리고 하이드레이션 전 `<details open>` 상태 시뮬레이션 계약을 순수 TypeScript로 재구현해 검증합니다.

```ts
import assert from "node:assert/strict";

type SiteDesignId = "design" | "classic" | "editorial" | "brutalist" | "cinematic";
type ContentMode = "template" | "production";

const VALID_DESIGNS: ReadonlySet<string> = new Set([
  "design",
  "classic",
  "editorial",
  "brutalist",
  "cinematic",
]);

function resolveHomeTemplateId(
  rawView: string | string[] | undefined,
  defaultId: SiteDesignId,
): SiteDesignId {
  const candidate = Array.isArray(rawView) ? rawView[0] : rawView;
  if (candidate && VALID_DESIGNS.has(candidate)) {
    return candidate as SiteDesignId;
  }
  return defaultId;
}

function createTemplateHref(
  href: string,
  templateId: SiteDesignId | undefined,
  defaultTemplateId: SiteDesignId,
  options: { alwaysInclude?: boolean; contentDebug?: boolean } = {},
): string {
  if (!templateId || !href.startsWith("/") || href.startsWith("//")) {
    return href;
  }
  const hashIndex = href.indexOf("#");
  const withoutHash = hashIndex === -1 ? href : href.slice(0, hashIndex);
  const hash = hashIndex === -1 ? "" : href.slice(hashIndex);
  const [pathname, query] = withoutHash.split("?", 2);
  const params = new URLSearchParams(query);

  if (options.alwaysInclude || templateId !== defaultTemplateId) {
    params.set("view", templateId);
  } else {
    params.delete("view");
  }
  if (options.contentDebug) {
    params.set("debug", "content");
  }
  const qs = params.toString();
  return `${pathname}${qs ? `?${qs}` : ""}${hash}`;
}

function serializeStructuredData(data: Record<string, unknown>): string {
  return JSON.stringify(data)
    .replaceAll("<", "\\u003c")
    .replaceAll(">", "\\u003e")
    .replaceAll("&", "\\u0026");
}

function createSeoArtifacts(mode: ContentMode, siteUrl: URL | undefined, projectIds: string[]) {
  if (mode === "template") {
    return {
      robots: { index: false, follow: false, disallow: "/" },
      sitemap: [] as string[],
    };
  }
  if (!siteUrl) throw new Error("Production SITE_URL required");
  return {
    robots: { index: true, follow: true, sitemap: new URL("/sitemap.xml", siteUrl.origin).toString() },
    sitemap: ["/", "/projects", ...projectIds.map((id) => `/projects/${id}`)].map((p) =>
      new URL(p, siteUrl.origin).toString(),
    ),
  };
}

type HydrationCheckResult = { openPreserved: boolean; mismatchWarnings: string[] };

function simulatePreHydrationDetailsOpen(
  ssrHasOpenAttr: boolean,
  domOpenedBeforeHydration: boolean,
  suppressHydrationWarning: boolean,
): HydrationCheckResult {
  const mismatchWarnings: string[] = [];
  if (ssrHasOpenAttr !== domOpenedBeforeHydration && !suppressHydrationWarning) {
    mismatchWarnings.push("Hydration failed because server HTML did not match client DOM (open)");
  }
  return { openPreserved: domOpenedBeforeHydration, mismatchWarnings };
}

// 1. 서버 테마 선택 및 미지원 쿼리 폴백 검증
assert.equal(resolveHomeTemplateId("brutalist", "editorial"), "brutalist");
assert.equal(resolveHomeTemplateId(["cinematic", "design"], "editorial"), "cinematic");
assert.equal(resolveHomeTemplateId("unknown-theme", "editorial"), "editorial");

// 2. createTemplateHref 기본 테마 제거, 비기본 테마 유지, 외부/프로토콜 상대 URL 패스스루, 해시 순서 검증
assert.equal(createTemplateHref("/projects?view=brutalist#top", "editorial", "editorial"), "/projects#top");
assert.equal(
  createTemplateHref("/projects#top", "editorial", "editorial", { alwaysInclude: true, contentDebug: true }),
  "/projects?view=editorial&debug=content#top",
);
assert.equal(createTemplateHref("/about", "classic", "editorial"), "/about?view=classic");
assert.equal(createTemplateHref("//evil.example/phish", "classic", "editorial"), "//evil.example/phish");
assert.equal(createTemplateHref("https://github.com/u/r", "classic", "editorial"), "https://github.com/u/r");

// 3. JSON-LD Stored XSS 문자 이스케이프 검증
const serialized = serializeStructuredData({ name: "</script><img onerror=alert(1)>&" });
assert.equal(serialized.includes("</script>"), false);
assert.ok(serialized.includes("\\u003c/script\\u003e"));
assert.ok(serialized.includes("\\u0026"));

// 4. template vs production SEO 및 pre-hydration <details open> 경합 검증
const tmplSeo = createSeoArtifacts("template", undefined, ["p1"]);
assert.equal(tmplSeo.robots.index, false);
assert.deepEqual(tmplSeo.sitemap, []);
const prodSeo = createSeoArtifacts("production", new URL("https://woopinbell.dev"), ["p1"]);
assert.equal(prodSeo.robots.index, true);
assert.equal(prodSeo.sitemap.length, 3);

assert.equal(simulatePreHydrationDetailsOpen(false, true, false).mismatchWarnings.length, 1);
const safeHydration = simulatePreHydrationDetailsOpen(false, true, true);
assert.equal(safeHydration.openPreserved, true);
assert.deepEqual(safeHydration.mismatchWarnings, []);
console.log("Chapter 3 SSR Theme Query, Details Hydration & SEO verified.");
```

### 3.4 설계 검증 Q&A 및 운영 한계

> **설계 검증 Q&A**
> - **Q. 모든 페이지가 `searchParams`를 읽으면 Next.js 빌드 시 정적 HTML로 사전 렌더링되지 않고 요청마다 동적 SSR을 수행해야 하지 않습니까?**
>   **A.** 맞습니다. Next.js App Router에서 페이지 컴포넌트가 `searchParams`를 인자로 받아 `await`하면 해당 요청은 동적 렌더링(Dynamic Rendering)으로 동작합니다(`generateStaticParams`는 `/projects/[projectId]`의 유효 ID 경로 목록을 힌트로 제공합니다). 포트폴리오 특성상 트래픽 규모가 제한적이며 서버에서 첫 응답 HTML을 `?view=` 값에 맞춰 즉시 생성해 FOUC를 없애는 편이 정적 캐싱보다 이득이 크다고 판단했습니다.
> - **Q. 네이티브 `<details>`만으로 열고 닫을 수 있는데도 `DesignSwitcherClose`라는 `"use client"` 버튼을 따로 둔 이유는 무엇입니까?**
>   **A.** 데스크톱과 모바일에서 패널 안쪽의 닫기(`×`) 버튼으로 메뉴를 닫거나 Escape/닫기 조작 후 키보드 포커스가 트리거 버튼(`<summary>`)으로 정확히 되돌아가게 하려면(`details?.removeAttribute("open"); summary?.focus();`) DOM 명령형 제어가 필요합니다. 이 동작만 16줄짜리 `DesignSwitcherClose` 아일랜드로 분리해 나머지 5개 테마 링크 리스트와 스워치 렌더링은 모두 서버 컴포넌트에 남겼습니다.
> - **Q. `SourceHanSerifKR-Variable.woff2` 파일 크기가 약 4.75MB인데 `layout.tsx`에 두면 비한국어 사이트에서도 다운로드되지 않습니까?**
>   **A.** `koreanSerif = localFont({ preload: false, ... })`로 선언해 `<link rel="preload">` 태그를 생성하지 않으며, `usesKoreanSerif`가 `false`(`site.language`가 `"ko"`로 시작하지 않는 경우)일 때는 `<html>`의 `className`에 `koreanSerif.variable` 자체를 붙이지 않고 시스템 fallback(`serifFallback`)만 적용하므로 브라우저는 WOFF2 파일을 전혀 내려받지 않습니다.

---

<a id="ch4-visual-regression-budgets-ci-deploy"></a>
## 4장. 클린 체크아웃 CSS 복구, 고정 Fixture 60장 비주얼 회귀와 번들 예산·조건부 CI 배포

### 4.1 문제 정의와 기저 런타임·시스템 원리

콘텐츠 기반 웹 애플리케이션이 클린 체크아웃(Clean Checkout)과 자동 배포 환경으로 옮겨갈 때 가장 흔히 발생하는 장애는 **빌드는 성공 코드(`0`)로 끝났는데 UI 스타일이나 성능·시각 회귀가 무방비로 풀리는 문제**입니다. `portfolio-template`은 이 문제를 네 가지 엔지니어링 게이트로 방어합니다.

1. **클린 체크아웃 `postcss.config.mjs` 누락 원인 규명과 Tailwind v4 빌드 복원(커밋 `f747fc8`):**
   `src/app/globals.css`는 Tailwind CSS v4 문법(`@import "tailwindcss";`, `@theme inline`)을 사용합니다. 그런데 초기 체크인에서 `postcss.config.mjs`가 저장소에 커밋되지 않은 상태(`package.json`에는 `@tailwindcss/postcss`가 설치되어 있었으나 PostCSS 설정 파일이 부재)로 클린 체크아웃 빌드를 돌리면, Next.js webpack 파이프라인(`next build --webpack`)이 PostCSS 플러그인 `@tailwindcss/postcss`를 찾지 못해 `@import "tailwindcss";`와 유틸리티 클래스(`mx-auto`, `grid`, `border-line` 등)를 변환하지 않은 채 에러 없이 빌드를 마칩니다. 커밋 `f747fc8`에서 `postcss.config.mjs`(`plugins: { "@tailwindcss/postcss": {} }`)를 추가해 유틸리티 CSS 변환을 복원했고, `performance-gates.test.ts`는 `package.json`의 `build` 스크립트가 검증된 `"next build --webpack"` 경로로 고정되어 있는지 단위 테스트로 감시합니다.

2. **실제 콘텐츠와 테스트 Fixture의 2원 분리 (`vitest.config.ts`, `next.config.ts`):**
   - **Vitest 단위 테스트(`vitest.config.ts`):** `resolve.alias`에서 `/^@\/content\//`을 `"@"` 별칭보다 앞에 배치해 모든 단위 테스트가 `src/content/` 대신 `tests/fixtures/content/`를 읽습니다. 따라서 사용자가 실제 포트폴리오 프로젝트나 디자인 이름을 고쳐도 코드 로직 단위 테스트가 깨지지 않습니다.
   - **비주얼 회귀 빌드(`next.config.ts`):** `PORTFOLIO_CONTENT_DIR` 환경 변수가 설정되면 `webpack.NormalModuleReplacementPlugin(/^@\/content\//, ...)`으로 요청 문자열을 해당 절대 경로(`tests/fixtures/content`)로 치환합니다. `tsconfig.json`의 `paths`가 webpack의 `resolve.alias`보다 먼저 해석되므로 `resolve.alias` 대신 `NormalModuleReplacementPlugin`을 사용한 점이 핵심이며, `visual-fixture-content.test.ts`는 이 Fixture 14개 JSON 역시 `loadPortfolioSource`와 `validatePortfolioAssets`를 동일하게 통과하며 긴 제목·사진 없음(`profile.photo === undefined`)·상세 이미지 0장(`screenshots: []`) 같은 경계 케이스를 유지하는지 검증합니다.

3. **Linux 컨테이너 고정 Fixture 기반 60장 비주얼 스냅샷 회귀 게이트(`visual.spec.ts`, `visual-docker.sh`, `visual-container.sh`):**
   macOS(CoreText)와 Linux(FreeType/HarfBuzz)는 서브픽셀 힌팅과 안티앨리어싱이 달라 macOS에서 찍은 스크린샷은 Ubuntu CI 러너에서 100% 어긋납니다. 이를 해결하기 위해:
   - `scripts/visual-docker.sh`는 로컬 `@playwright/test` 패키지 버전(`1.59.1`)과 동일한 공식 Docker 이미지 `mcr.microsoft.com/playwright:v1.59.1-noble`을 `--platform linux/amd64 --ipc=host`로 띄워 소스 트리를 `/work`에 복사(`node_modules`, `.next` 제외)한 뒤 `npm ci`와 `scripts/visual-container.sh`를 실행합니다. 호스트의 `node_modules`나 `public/`을 더럽히지 않고 결과 디렉터리(`tests/e2e/visual.spec.ts-snapshots`, `test-results`, `playwright-report`)만 되돌립니다.
   - `visual-container.sh`는 `tests/fixtures/public/.`을 `public/`에 복사한 뒤 `PORTFOLIO_CONTENT_DIR=tests/fixtures/content npx next build --webpack`을 실행하고 `playwright.visual.config.ts`로 스냅샷을 대조합니다.
   - `visual.spec.ts`는 5종 디자인 × 6개 단위(`home` 전체 페이지, `header`, `hero`, `footer`, `project-card`, `project-hero`) × 2개 기기(`chromium`, `mobile-chrome`) = **60장(`*-linux.png`)**을 캡처합니다. 캡처 전 `prepareStablePage`가 `reducedMotion: "reduce"`, 모든 이미지 `loading = "eager"`, 문서 끝까지 스크롤 후 복귀(하단 지연 이미지·폰트 서브셋 강제 로딩), `document.fonts.ready` 및 이미지 `complete` 대기를 수행하며, 개별 단위 캡처에는 `visual-hide-sticky-header.css`(`[data-visual="header"] { visibility: hidden !important; }`)를 적용해 `sticky` 헤더가 아래 요소 크롭을 가리지 않도록 합니다(`visibility: hidden`이므로 레이아웃 높이는 유지).
   - `src/designs/visual-regression-contract.test.ts`는 스냅샷 디렉터리에 정확히 60개의 `*-linux.png` 파일이 존재하는지와 `.github/workflows/ci.yml`의 `visual` job 컨테이너 이미지 태그가 `@playwright/test` 버전과 일치하는지를 검증합니다.

4. **번들 예산 · Lighthouse · 컨테이너 런타임 검증 및 Vercel 조건부 CI 배포:**
   - **라우트 번들 예산(`scripts/route-budgets.mjs`):** 빌드 산출물(`.next/server/app-paths-manifest.json`, `.next/build-manifest.json`, 각 페이지의 `_client-reference-manifest.js`)에서 `globalThis.__RSC_MANIFEST["..."]` JSON을 정규식으로 파싱해 라우트별 `entryJSFiles` + `rootMainFiles` 및 비인라인 `entryCSSFiles` 바이트를 계산합니다. `performance/route-budgets.json`(현재 8개 라우트 기준 `cssBytes: 171386`, `jsBytes: 450071`) 대비 `BUDGET_GROWTH_FACTOR = 1.05`(+5%) 초과, 기준 라우트 누락(fail-closed), 기준선에 없는 신규 라우트 추가를 모두 오류로 보고합니다.
   - **Lighthouse · INP 상호작용 · 비루트 컨테이너 검증:** `lighthouserc.cjs`는 5디자인 × 2개 라우트(`/` 및 첫 프로젝트 상세) = 10개 URL을 데스크톱 프리셋으로 3회 실행해 중앙값 기준 Performance `>= 0.90`, Accessibility `>= 0.95`, LCP `<= 2,500ms`, CLS `<= 0.1`, TBT `<= 200ms`를 강제합니다. `interaction-performance.spec.ts`는 디자인 스위처 닫기·모바일 메뉴 열기의 Performance Event Timing 상한(`<= 200ms`)을 검사하고, `verify-container-runtime.mjs`는 `Dockerfile`(`USER node`, standalone 복사)을 빌드해 랜덤 호스트 포트로 띄운 뒤 컨테이너 실행 유저가 `node`인지, `/`와 `?view=classic` HTML 및 콘텐츠 내 모든 정적 자산이 `200`과 올바른 MIME 타입으로 응답하는지 검증합니다.
   - **Vercel Git 연동 비활성화와 CI 조건부 배포(`.github/workflows/ci.yml`):** Vercel 플랫폼의 Git 자동 연동을 끄면 CI를 통과하지 않은 커밋이 미리보기로 배포되는 우회를 막을 수 있습니다. `deploy` job은 `needs: [check, unit, e2e, visual, container]` 5개 게이트가 모두 성공하고 `if: github.ref_name == vars.PORTFOLIO_DEPLOY_BRANCH` 조건을 만족할 때만 실행됩니다. 또한 `concurrency: { group: deploy-portfolio, cancel-in-progress: false }`로 배포 도중 취소를 막고, `vercel pull` → `vercel build --prod` → `vercel deploy --prebuilt --prod` 순으로 GitHub Actions 러너에서 직접 빌드한 산출물을 올립니다. 이 구조 덕분에 공개 템플릿(`portfolio-template`)과 비공개 개인 저장소(`main`)가 동일한 `ci.yml` 파일을 충돌 없이 공유할 수 있습니다.

### 4.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

비주얼 회귀에서 **호스트 OS별 스냅샷 허용(`maxDiffPixelRatio` 대폭 완화)**과 **실제 `src/content` 대상 스냅샷 촬영**을 모두 기각했습니다. 허용 오차를 키우면 폰트 줄바꿈 어긋남이나 1px 테두리 손실 같은 실제 회귀를 놓치게 되며, 실제 콘텐츠를 찍으면 프로젝트 설명을 한 줄 고칠 때마다 60장의 기준 이미지를 재생성해야 합니다. 대신 Fixture 분리(`NormalModuleReplacementPlugin`) + `linux/amd64` 공식 Playwright 컨테이너 고정을 선택해, 콘텐츠 편집은 빠르고 CSS/컴포넌트 회귀만 1% 임계치(`maxDiffPixelRatio: 0.01`)로 정밀하게 포착하도록 설계했습니다.

```ts
// next.config.ts (전체: tsconfig paths 우회를 위한 NormalModuleReplacementPlugin)
import { resolve } from "node:path";
import type { NextConfig } from "next";

const contentDirectory = process.env.PORTFOLIO_CONTENT_DIR;

const nextConfig: NextConfig = {
  devIndicators: false,
  output: "standalone",
  webpack(config, { webpack }) {
    if (contentDirectory) {
      const absoluteContentDirectory = resolve(contentDirectory);

      config.plugins.push(
        new webpack.NormalModuleReplacementPlugin(
          /^@\/content\//,
          (resource: { request: string }) => {
            resource.request = resource.request.replace(
              /^@\/content/,
              absoluteContentDirectory,
            );
          },
        ),
      );
    }

    return config;
  },
};

export default nextConfig;
```

```js
// scripts/route-budgets.mjs (발췌: 클라이언트 매니페스트 파싱과 fail-closed 예산 판정)
export const BUDGET_GROWTH_FACTOR = 1.05;

export function parseClientReferenceManifest(source, filename) {
  const assignment =
    /globalThis\.__RSC_MANIFEST\[[\s\S]+?\]\s*=\s*/.exec(source);
  const serialized = assignment
    ? source.slice(assignment.index + assignment[0].length).trim()
    : "";

  if (!assignment || !serialized.endsWith(";")) {
    throw new Error(`Cannot parse client reference manifest: ${filename}`);
  }

  return JSON.parse(serialized.slice(0, -1));
}

export function evaluateRouteBudgets(measurements, baseline) {
  const violations = [];
  const baselineRoutes = baseline.routes ?? {};

  for (const [route, expected] of Object.entries(baselineRoutes)) {
    const actual = measurements[route];
    if (!actual) {
      violations.push({
        asset: "route",
        message: `${route}: route output is missing`,
        route,
      });
      continue;
    }

    for (const [property, asset] of [["cssBytes", "css"], ["jsBytes", "js"]]) {
      const allowedBytes = Math.floor(expected[property] * BUDGET_GROWTH_FACTOR);
      if (actual[property] > allowedBytes) {
        violations.push({
          actualBytes: actual[property],
          allowedBytes,
          asset,
          baselineBytes: expected[property],
          message: `${route}: ${asset} is ${actual[property]} bytes (limit ${allowedBytes})`,
          route,
        });
      }
    }
  }

  for (const route of Object.keys(measurements)) {
    if (!baselineRoutes[route]) {
      violations.push({
        asset: "baseline",
        message: `${route}: route does not have a committed baseline`,
        route,
      });
    }
  }

  return violations;
}
```

### 4.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 `route-budgets.mjs`의 대괄호 동적 라우트 키(`/projects/[projectId]/page`) 매니페스트 파싱과 `+5%` 상한 · fail-closed 누락 라우트 · 미등록 라우트 거부 로직, `visual-regression-contract.test.ts`의 60장 스냅샷 매니페스트 계약, 그리고 CI 조건부 배포 게이트 판정을 순수 TypeScript로 재구현해 검증합니다.

```ts
import assert from "node:assert/strict";

const BUDGET_GROWTH_FACTOR = 1.05;

type AssetCounts = { cssBytes: number; jsBytes: number };
type RouteBudgetBaseline = {
  schemaVersion: number;
  growthLimitPercent: number;
  routes: Record<string, AssetCounts>;
};
type BudgetViolation = { route: string; asset: string; message: string };

function parseClientReferenceManifest(source: string, filename: string): Record<string, unknown> {
  const assignment = /globalThis\.__RSC_MANIFEST\[[\s\S]+?\]\s*=\s*/.exec(source);
  const serialized = assignment ? source.slice(assignment.index + assignment[0].length).trim() : "";
  if (!assignment || !serialized.endsWith(";")) {
    throw new Error(`Cannot parse client reference manifest: ${filename}`);
  }
  return JSON.parse(serialized.slice(0, -1)) as Record<string, unknown>;
}

function evaluateRouteBudgets(
  measurements: Record<string, AssetCounts>,
  baseline: RouteBudgetBaseline,
): BudgetViolation[] {
  const violations: BudgetViolation[] = [];
  for (const [route, expected] of Object.entries(baseline.routes)) {
    const actual = measurements[route];
    if (!actual) {
      violations.push({ route, asset: "route", message: `${route}: route output is missing` });
      continue;
    }
    const pairs: Array<[keyof AssetCounts, string]> = [
      ["cssBytes", "css"],
      ["jsBytes", "js"],
    ];
    for (const [prop, asset] of pairs) {
      const limit = Math.floor(expected[prop] * BUDGET_GROWTH_FACTOR);
      if (actual[prop] > limit) {
        violations.push({
          route,
          asset,
          message: `${route}: ${asset} is ${actual[prop]} bytes (limit ${limit})`,
        });
      }
    }
  }
  for (const route of Object.keys(measurements)) {
    if (!baseline.routes[route]) {
      violations.push({
        route,
        asset: "baseline",
        message: `${route}: route does not have a committed baseline`,
      });
    }
  }
  return violations;
}

function buildExpectedSnapshotManifest(): string[] {
  const designs = ["design", "classic", "editorial", "brutalist", "cinematic"];
  const units = ["home", "header", "hero", "footer", "project-card", "project-hero"];
  const devices = ["chromium", "mobile-chrome"];
  return designs
    .flatMap((d) => units.flatMap((u) => devices.map((dev) => `${u}-${d}-${dev}-linux.png`)))
    .sort();
}

function shouldRunDeployJob(
  gateResults: Record<"check" | "unit" | "e2e" | "visual" | "container", boolean>,
  refName: string,
  deployBranchVar: string | undefined,
): boolean {
  const allPassed = Object.values(gateResults).every(Boolean);
  return allPassed && Boolean(deployBranchVar) && refName === deployBranchVar;
}

// 1. 대괄호 동적 라우트 키가 포함된 __RSC_MANIFEST 파싱 검증
const dynamicManifest = parseClientReferenceManifest(
  'globalThis.__RSC_MANIFEST=(globalThis.__RSC_MANIFEST||{});globalThis.__RSC_MANIFEST["/projects/[projectId]/page"]={"entryJSFiles":{"route":["static/chunks/p.js"]}};',
  "project.js",
);
assert.deepEqual(dynamicManifest, { entryJSFiles: { route: ["static/chunks/p.js"] } });

// 2. +5% 경계 통과, 1바이트 초과 거부, 누락 라우트 fail-closed, 미등록 라우트 거부 검증
const baseline: RouteBudgetBaseline = {
  schemaVersion: 1,
  growthLimitPercent: 5,
  routes: {
    "/": { cssBytes: 1000, jsBytes: 2000 },
    "/projects/[projectId]": { cssBytes: 1000, jsBytes: 2000 },
  },
};
assert.deepEqual(
  evaluateRouteBudgets(
    {
      "/": { cssBytes: 1050, jsBytes: 2100 },
      "/projects/[projectId]": { cssBytes: 1050, jsBytes: 2100 },
    },
    baseline,
  ),
  [],
);
const over = evaluateRouteBudgets(
  {
    "/": { cssBytes: 1051, jsBytes: 2100 },
    "/new-route": { cssBytes: 100, jsBytes: 100 },
  },
  baseline,
);
assert.deepEqual(
  over.map((v) => `${v.route}:${v.asset}`),
  ["/:css", "/projects/[projectId]:route", "/new-route:baseline"],
);

// 3. 60장 Linux 스냅샷 매니페스트 및 5개 게이트 + 브랜치 조건부 배포 검증
const manifest = buildExpectedSnapshotManifest();
assert.equal(manifest.length, 60);
assert.ok(manifest.every((f) => f.endsWith("-linux.png")));
assert.equal(
  shouldRunDeployJob(
    { check: true, unit: true, e2e: true, visual: true, container: true },
    "portfolio-template",
    "portfolio-template",
  ),
  true,
);
assert.equal(
  shouldRunDeployJob(
    { check: true, unit: true, e2e: true, visual: false, container: true },
    "portfolio-template",
    "portfolio-template",
  ),
  false,
);
assert.equal(
  shouldRunDeployJob(
    { check: true, unit: true, e2e: true, visual: true, container: true },
    "feature/x",
    "portfolio-template",
  ),
  false,
);
console.log("Chapter 4 Route Budgets, 60-Snapshot Visual Contract & CI Deploy verified.");
```

### 4.4 설계 검증 Q&A 및 운영 한계

> **설계 검증 Q&A**
> - **Q. `performance/route-budgets.json`에서 8개 라우트 전부의 기준값이 `cssBytes: 171386`, `jsBytes: 450071`로 동일하게 기록된 이유는 무엇입니까?**
>   **A.** 현재 Next.js 16 webpack 빌드에서 모든 페이지가 공용 클라이언트 엔트리(`rootMainFiles`), `DesignSwitcherClose`, `globals.css`를 공유하며 비주얼 디자인 5종 대부분이 서버 컴포넌트로 렌더링되기 때문에 라우트별 클라이언트 진입 에셋 집합이 동일하게 산출되었기 때문입니다. `route-budgets.mjs`는 향후 특정 라우트에만 무거운 클라이언트 컴포넌트가 추가되어 공용 또는 개별 청크가 5% 이상 커질 때 즉시 감지하는 회귀 상한선 역할을 합니다.
> - **Q. `Dockerfile`의 `runner` 스테이지에서 `PORTFOLIO_CONTENT_MODE`와 `SITE_URL`을 다시 지정해야 하는 이유는 무엇입니까?**
>   **A.** `Dockerfile`의 `builder` 스테이지에서는 `ARG`로 두 변수를 받아 빌드(`prebuild` · `next build`)에 쓰지만, `runner` 스테이지는 별도 베이스 이미지(`node:24.18.0-bookworm-slim`)에서 시작하므로 빌드 `ARG`가 런타임 `ENV`로 자동 이월되지 않습니다. 따라서 production 모드로 빌드한 이미지를 `docker run`으로 실행할 때도 `robots.ts`·`sitemap.ts`·`generateMetadata`가 `"production"`으로 동작하도록 `-e PORTFOLIO_CONTENT_MODE=production -e SITE_URL=...`을 함께 전달해야 합니다.
> - **Q. CI의 `visual` job은 왜 `check`나 `e2e` job과 달리 `actions/setup-node`와 `npm@11.16.0` 글로벌 고정을 생략합니까?**
>   **A.** `visual` job은 로컬의 `scripts/visual-docker.sh`와 동일한 `mcr.microsoft.com/playwright:v1.59.1-noble` 컨테이너 안에서 직접 실행되며, 이미지 안에 이미 고정된 Node·npm·Chromium·OS 폰트 스택을 그대로 사용해야 로컬 Docker 스냅샷 결과(`visual-update`)와 CI 실행 환경 간의 미세한 바이너리 차이를 없앨 수 있기 때문입니다.

---

<a id="appendix-subsystem-cheatsheet"></a>
## 부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표

| 서브시스템 | 핵심 불변식 | 대표 장애 조건 및 방어 | 채택 설계 · 기각 대안 |
| :--- | :--- | :--- | :--- |
| **3단계 Zod · Readiness 게이트 (`1장`)** | 14개 JSON `.strict()`/`.passthrough()` 파싱, ID 중복 `0`건, 참조·내부 라우트 도달성 완결, `public/` 경로 이탈 차단, `production` 시 9종 마커 `0`건 | `as` 단언으로 오타·비활성 페이지 링크·`/template/` 마커 유출, 첫 오류 조기 종료로 수정 왕복 증가 → `issues` 누적 `PortfolioContentError`/`PortfolioReadinessError`, `prebuild` 강제 | 3단계 직렬 게이트 + `"template" \| "production"` 이중 모드 (단일 Fail-Fast · CMS DB 도입 기각) |
| **공통 ViewModel · 5종 렌더러 (`2장`)** | `RouteViewModel`이 비대상 키를 `never`로 잠금, `isProjectLive` 시만 `"demo"` 링크 노출, 5종 테마 모두 `data-site-design` · `data-visual` 마커·7대 토큰 스코프 준수 | 라우트별 거대한 `PortfolioContent` 결합, `archived` 프로젝트의 옛 데모 링크 노출 → 판별 유니온 `DesignRouteRequestProps` + 동적 `routeLoaders` | 공통 정규화·ViewModel + 5종 독립 렌더러(`PageShell` 공유 2종 + 독립 3종) (단일 CSS 변수 테마만 사용 기각) |
| **URL 쿼리 SSR · `<details>` · 폰트/SEO (`3장`)** | `?view=` 서버 첫 응답 확정, `createTemplateHref` 기본 테마 생략 및 `#hash`·`debug=content` 보존, `<details suppressHydrationWarning>`, `prefetch={false}`, JSON-LD `<`>`&` 이스케이프 | `localStorage` 테마 전환 FOUC, 하이드레이션 전 `<details>` 토글 불일치 경고, 비한국어 4.75MB 폰트 프리로드, `</script>` XSS → SSR 쿼리 해석, `suppressHydrationWarning`, `display: "optional"` + `preload: false`, `\u003c` 치환 | 서버 컴포넌트 `<details>` + 16줄 `DesignSwitcherClose` 아일랜드 (React Context · 커스텀 JS 드롭다운 기각) |
| **CSS 복원 · 60장 비주얼 · 예산 · CI (`4장`)** | `postcss.config.mjs` 존재, `next build --webpack` 고정, Vitest/비주얼 빌드의 `tests/fixtures/content` 분리, 60장 `*-linux.png` 계약, 번들 `+5%` 상한 및 5개 게이트 통과 후 배포 | 클린 체크아웃 Tailwind 유틸리티 미변환 무음 빌드, macOS/Linux 폰트 차이 스냅샷 실패, Vercel Git 자동 배포의 CI 우회 → `NormalModuleReplacementPlugin`, `linux/amd64` Docker 고정, `vercel build --prod` + `--prebuilt` | Docker 고정 Fixture 60장 스냅샷 + CI 조건부 `deploy` job (호스트 스냅샷 완화 · Vercel Git 자동 배포 기각) |
