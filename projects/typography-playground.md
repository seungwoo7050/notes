# Typography Playground — 유니코드 수학 기호 변환기, 베지어·earcut 삼각분할과 WebGL2/Web Worker 키네틱 스튜디오 아키텍처

Typography Playground는 백엔드 서버나 런타임 외부 API 없이 Next.js 16 정적 내보내기(`output: "export"`) 단일 산출물(`out/`) 위에서 동작하는 두 가지 타이포그래피 도구입니다. 첫째는 라틴 문자열을 18가지 유니코드 스타일(수학 기호 오프셋, 레거시 BMP 예외 테이블, 결합 분음 부호 Zalgo·장식)로 즉시 변환해 클립보드로 복사하는 유니코드 생성기(`/`)이며, 둘째는 `opentype.js`로 자체 호스팅 TTF 원본을 파싱해 베지어 윤곽선을 평탄화하고 부호화 면적(Signed Area) 분류 및 `earcut` 삼각분할을 거쳐 Canvas2D/WebGL2 이중 캔버스로 실시간 애니메이션을 그린 뒤 고해상도 PNG와 투명 배경 애니메이션 GIF(Web Worker + `Transferable` 버퍼)로 내보내는 키네틱 타이포그래피 스튜디오(`/kinetic`)입니다.

> - **기준 저장소:** `typography-playground` (`HEAD`, `@e5bf97e`)
> - **핵심 기술 스택:** TypeScript, Next.js 16.3.8 (`output: "export"`, `--webpack`), React 19.2.4 (`useSyncExternalStore`, `useLayoutEffect`), Tailwind CSS v4 (`@theme`), Zustand 5.1.0, TanStack Query 5.107.1, `opentype.js` 2.0.0, `earcut` 3.2.3, `gifenc` 1.0.3, WebGL2, Web Worker, Cloudflare Workers 정적 자산 (`wrangler.toml`), Vitest 3.2.4, Playwright 1.59.1
> - **연관 이론 단권:** [JavaScript / TypeScript 타입·런타임](../languages/js-ts.md), [React / Next.js 아키텍처](../web/react-nextjs.md), [자료구조·알고리즘](../cs/algorithms.md), [비동기 페칭·SWR·경합 제어 실습](../practice/ts/05-async-fetching-swr-and-race.md), [SSR·캐시·SEO 실습](../practice/ts/06-ssr-cache-and-seo.md), [네트워크 전송·HTTP 캐시](../cs/systems/03-network-and-caching.md)

## 이 문서의 사용법

1. **선행·타 문서 경계:** JavaScript `Promise` 정착 모델과 `WeakMap` 기반 순환·GC 방어는 [JavaScript / TypeScript 가이드북](../languages/js-ts.md#single-thread-blocking-and-promise-model)을, `useSyncExternalStore`와 `useLayoutEffect` 타이밍 원리는 [React / Next.js 가이드북](../web/react-nextjs.md#concurrent-tearing-usesyncexternalstore)을 참조합니다. 본 문서는 Typography Playground 저장소의 실제 물리 제약(UTF-16 서로게이트 절단, WOFF2 Brotli 미지원, GSUB `lookupType 6` 파싱 실패, `preserveDrawingBuffer` 부재 시 스냅샷 공백, `rgb565` 알파 손실 검은 사각형 결함, GPU 핸들 누적 누수)을 해결한 설계와 구현 코드에 집중합니다.
2. **적용 언어 배정 근거:** 저장소의 전 계층(유니코드 변환, 폰트 로더, 기하 분할, WebGL2 렌더 루프, Web Worker GIF 인코딩, 빌드·테스트)이 TypeScript/JavaScript로 구현되어 있으므로, `### N.2`는 `HEAD`(`@e5bf97e`)의 실제 저장소 코드를 인용하고 `### N.3`은 외부 의존성 없이 Node.js v24(`--input-type=module-typescript`)로 즉시 실행 가능한 순수 TypeScript(`node:assert/strict`)로 재구현·검증합니다.
3. **읽는 법:** `0장`에서 의도적 범위 절삭(Scope Cut), 전체 시스템 아키텍처, 코드베이스 전수 매핑표와 상태 전이 불변식을 먼저 확인한 뒤, `1장`(18종 유니코드 변환기) → `2장`(이중 폰트 파이프라인·Single-Flight 로더·베지어·`earcut` 삼각분할) → `3장`(4종 이펙트 레지스트리·이중 캔버스·`disposeGL` 수명 관리) → `4장`(PNG/투명 GIF Web Worker·`Transferable`·정적 배포·Playwright E2E) 순서로 계층별 불변식을 추적합니다.

---

## 목차

- [0장. 전체 아키텍처와 코드베이스 전수 매핑](#ch0-architecture-and-module-map)
- [1장. 18종 유니코드 스타일 변환기: 연속 코드포인트 오프셋, 예외 테이블과 결합 분음 부호](#ch1-unicode-math-offset-and-combining)
- [2장. 이중 폰트 파이프라인, Single-Flight 폰트 로더와 베지어 윤곽선·귀 자르기 삼각분할](#ch2-font-loader-bezier-triangulation)
- [3장. 4종 키네틱 이펙트 레지스트리, 이중 캔버스 전환과 GPU 리소스 수명 관리](#ch3-kinetic-effects-webgl-lifecycle)
- [4장. PNG/투명 GIF 내보내기 워커 파이프라인, Transferable 무복사 이관과 정적 배포·E2E 검증](#ch4-export-worker-transparent-gif-deploy)
- [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](#appendix-subsystem-cheatsheet)

---

<a id="ch0-architecture-and-module-map"></a>
## 0장. 전체 아키텍처와 코드베이스 전수 매핑

### 0.1 해결하려는 문제와 의도적 범위 절삭

브라우저 기반 타이포그래피 스튜디오는 두 가지 이질적인 요구를 단일 정적 웹 앱 안에서 동시에 만족해야 합니다. 첫째, `/` 라우트에서는 사용자가 SNS 프로필이나 메신저에 복사해 붙여 넣을 수 있도록 순수 유니코드 텍스트 변환을 지연 없이 제공해야 하며, 이때 보충 평면(SMP) 수학 기호와 결합 분음 부호(Zalgo)가 UTF-16 인코딩이나 모바일 레이아웃 경계를 깨뜨리지 않아야 합니다. 둘째, `/kinetic` 라우트에서는 40종 폰트의 실제 벡터 윤곽선을 브라우저 안에서 직접 추출해 60fps 실시간 2D/WebGL2 애니메이션을 구동하고, UI 동결이나 GPU 컨텍스트 고갈, 투명 배경 알파 손실 없이 PNG와 애니메이션 GIF를 생성해야 합니다. Typography Playground는 연산 전부를 브라우저와 빌드 타임으로 당겨 오기 위해 아래 항목을 의도적으로 절삭했습니다.

| 절삭 대상 | 채택한 대안 | 유지하는 아키텍처 불변식 |
| :--- | :--- | :--- |
| 백엔드 서버 · 서버 측 폰트 서브셋 API · `next/image` | `next.config.ts` `output: "export"`, `images.unoptimized: true` + Cloudflare Workers 정적 자산(`out/`) | 서버 런타임·콜드 스타트·서드파티 CDN 의존성 없이 모든 페이지와 정적 폰트 자산을 동일 출처에서 제공합니다. |
| 런타임 WOFF2 Brotli 디코더 및 HarfBuzz WASM 셰이핑 엔진 | 화면 미리보기용 latin WOFF2(41종)와 파싱용 비압축 `source.ttf`(40종) 이원 호스팅 + `font-catalog.test.ts` 전수 검증 | 초기 번들 크기를 늘리지 않고도 `opentype.js`가 윤곽선을 직접 추출하며, GSUB `lookupType 6` 비호환 폰트 유입을 CI에서 차단합니다. |
| 다중 이펙트 동시 합성 및 WebGL2 전용 이펙트 강제 | 단일 이펙트 `RenderLoop` + `canvas2d` 기본/`webgl` 선택 승격 + 350ms 스냅샷 크로스페이드 | 한 번에 하나의 이펙트만 GPU·2D 리소스를 점유하며, WebGL2 미지원 브라우저에서도 Canvas2D 이펙트와 UI가 정상 동작합니다. |
| `OffscreenCanvas` 기반 워커 측 전체 렌더링 이관 | 메인 스레드 `setTimeout(0)` 프레임 양보 캡처 + Web Worker(`gifenc`) 팔레트 양자화·LZW 인코딩 | 이펙트 렌더러를 DOM 캔버스 코드 한 벌로 유지하면서도 무거운 양자화·LZW 단계를 워커로 분리해 라이브 프리뷰 중단을 방지합니다. |
| GIF 임의 해상도·가변 길이 인코딩 | `800×280`, `15fps`, `2초`(`30프레임`) 고정 GIF 스코프 + `30_000ms` 워커 타임아웃 | 프레임 픽셀 총량을 약 26.88MB 상한 이내로 고정해 단일 탭 메모리 폭주와 무한 인코딩 대기를 방지합니다. |

### 0.2 전체 시스템 아키텍처와 데이터·제어 흐름

전체 시스템은 정적 빌드·자산 준비 파이프라인, `/` 유니코드 변환 경로, `/kinetic` 폰트·기하·렌더·내보내기 파이프라인, 그리고 GitHub Actions CI 및 Cloudflare Workers 배포 계층으로 구성됩니다.

```mermaid
flowchart LR
    subgraph Assets["사전 구축 정적 자산 (public/fonts/)"]
        FetchWoff["scripts/fetch-fonts.mjs<br/>41종 latin WOFF2 + OFL"]
        FetchTtf["scripts/fetch-kinetic-fonts.mjs<br/>40종 비압축 source.ttf"]
    end

    subgraph RouteUnicode["/ 유니코드 생성기 (CSR)"]
        UG["UnicodeGenerator & GeneratorInput"] --> RegistryU["styles/registry.ts<br/>18종 스타일 매핑"]
        RegistryU --> Card["StyleCard<br/>Clipboard API + overflow-wrap:anywhere"]
    end

    subgraph RouteKinetic["/kinetic 키네틱 스튜디오 (CSR)"]
        Store["useKineticStore (Zustand)<br/>fontId · effectId · params"] --> Loader["font-loader.ts<br/>QueryClient Single-Flight + 60s Timeout"]
        FetchTtf -->|"선택 시 fetch"| Loader
        Loader -->|"opentype.parse"| Outline["glyph-outline.ts<br/>extractGlyphOutline + centerOutline"]
        Outline -->|"Path2D"| Live2D["Canvas 2D (3종 이펙트)"]
        Outline -->|"path-utils.ts: 베지어 평탄화 + Shoelace + earcut"| LiveGL["WebGL2 (liquid-wave) + disposeGL"]
        Live2D -->|"RenderLoop + 350ms 스냅샷"| Stage["Canvas.tsx 이중 캔버스"]
        LiveGL -->|"RenderLoop + 350ms 스냅샷"| Stage
        Outline -->|"PNG export"| PngExp["png-export.ts<br/>4종 해상도 + toBlob + releaseWebGLContext"]
        Outline -->|"GIF export (30프레임 setTimeout 양보)"| GifCap["gif-export.ts<br/>captureCanvas.drawImage RGBA"]
        GifCap -->|"postMessage (Transferable ArrayBuffer[30])"| Worker["gif-encode.worker.ts<br/>gifenc rgba4444 + oneBitAlpha"]
        Worker -->|"Transferable GIF Blob (30s timeout)"| ExportUI["ExportPanel.tsx"]
    end

    subgraph CI["CI/CD & 정적 호스팅"]
        Check["CI check job<br/>lint · typecheck · vitest (font-catalog 포함)"]
        E2E["CI e2e job<br/>next build --webpack → serve out → Playwright"]
        Deploy["Cloudflare Workers (wrangler.toml)<br/>assets ./out + 404-page + curl 스모크"]
        Check --> Deploy
        E2E -->|"out/ 아티팩트 승격"| Deploy
    end
```

### 0.3 코드베이스 전 모듈·기능 → 수록 장 전수 매핑표

저장소 `HEAD`(`@e5bf97e`)의 `src/app/*`, `src/components/layout/*`, `src/features/unicode-generator/*`, `src/features/kinetic-engine/*`, `src/lib/motion/*`, `scripts/*`, `tests/e2e/*` 및 루트 설정 전 파일을 누락 없이 수록 장에 매핑합니다.

| 디렉터리 / 파일 | 핵심 역할 및 담당 심볼 | 수록 장 |
| :--- | :--- | :---: |
| `package.json`, `.nvmrc`, `next.config.ts`, `wrangler.toml`, `tsconfig.json`, `vitest.config.ts`, `eslint.config.mjs`, `postcss.config.mjs` | Node `24.21.0`/npm `11.19.0` 고정, `output: "export"`, `images.unoptimized`, `--webpack` 워커 번들 빌드, Cloudflare Workers `./out` + `404-page` 설정, Vitest `jsdom` 및 Tailwind v4 PostCSS 설정 | `4장` |
| `.github/workflows/ci.yml`, `playwright.config.ts`, `playwright.production.config.ts` | 병렬 `check`(`lint`/`typecheck`/`test`) · `e2e`(`test:e2e:production`) → `out/` 아티팩트 승격 배포 → `curl` 스모크 테스트, 데스크톱/모바일 Chromium 프로젝트 설정 | `4장` |
| `src/app/layout.tsx`, `src/app/page.tsx`, `src/app/kinetic/page.tsx` | 서버 컴포넌트 루트 셸(`CustomCursor`, `Nav`, `RouteTransition`, `.grain-overlay`), `/` (`max-w-5xl`) 및 `/kinetic` (`max-w-6xl`) 페이지 진입점 | `1장`, `3장`, `4장` |
| `src/app/globals.css`, `src/app/fonts.css` | Tailwind v4 `@theme` 색·모듈러 타입 스케일(`1.25`), `Space Grotesk` 가변축 옵티컬 보정(`--font-weight-display`), `prefers-reduced-motion` 전역 무력화, 필름 그레인 `multiply` 오버레이, 41종 self-hosted `@font-face` | `2장`, `3장` |
| `src/components/layout/CustomCursor.tsx`, `Nav.tsx`, `RouteTransition.tsx`, `HeroHeading.tsx` | `useSyncExternalStore` 정밀 포인터 커서(dot + lerp ring), `useMagnetic` 내비게이션 링크, `pathname` `key` 기반 300ms 라우트 진입 애니메이션, `useScrollParallax` 히어로 헤딩 | `3장` |
| `src/features/unicode-generator/lib/types.ts`, `registry.ts`, `registry.test.ts`, `transform.ts`, `transform.test.ts` | `UnicodeStyleDefinition` 계약, `buildRegistry` 중복 ID 즉시 차단, `getStyle`/`listStyles`/`listCategories`, `applyStyle` 미등록 ID 폴백 | `1장` |
| `src/features/unicode-generator/data/styles/index.ts`, `alphabet-map.ts`, `alphabet-map.test.ts` | 18종 스타일 집계(`allStyles`), `buildAlphabetMap`(`holes` 예외 오버라이드), `buildDigitMap`, `for...of` 코드포인트 순회 `mapTransform` | `1장` |
| `src/features/unicode-generator/data/styles/weight.ts`, `gothic.ts`, `script.ts`, `double-struck.ts`, `fullwidth.ts`, `bubble.ts`, `square.ts`, `small-caps.ts`, `superscript-subscript.ts`, `decoration.ts`, `zalgo.ts` | 연속 수학 기호 블록(`U+1D400` 등) + 레거시 BMP 구멍 테이블(`U+210E` 등), `buildCircledDigitMap`, UnicodeData 검증 Small Caps/첨자 테이블, 결합 분음 부호(Strikethrough/Underline/Zalgo Low·Medium·High) | `1장` |
| `src/features/unicode-generator/components/UnicodeGenerator.tsx`, `GeneratorInput.tsx`, `StyleCard.tsx` | `280px` sticky 입력 레일 + 2단 카드 그리드, `focus-visible:[outline-style:solid]` 아웃라인 복구, `[overflow-wrap:anywhere]` Zalgo 넘침 방지, `navigator.clipboard.writeText` 성공/거부(`Copy failed`) 상태 전환 | `1장` |
| `src/features/kinetic-engine/core/font-loader.ts`, `font-loader.test.ts`, `font-catalog.test.ts` | 40종 `KINETIC_FONTS` 카탈로그(라틴 20 + 한글 20), `fontQueryClient` Single-Flight 로더(`AbortSignal.timeout(60_000)`, `clearKineticFontCache`), 미처리 거부 0건 테스트 및 40종 실제 TTF 파싱·`getPath` 회귀 테스트 | `2장` |
| `src/features/kinetic-engine/core/glyph-outline.ts`, `glyph-outline.test.ts`, `path-utils.ts`, `path-utils.test.ts` | `extractGlyphOutline`, `translateOutline`, `centerOutline`, `outlineToPath2D`, 2·3차 베지어 8분할 평탄화(`commandsToContours`), Shoelace `signedArea` + `pointInPolygon` 구멍 귀속, `earcut` 삼각분할(`Uint16Array \| Uint32Array`) | `2장` |
| `src/features/kinetic-engine/core/render-loop.ts`, `render-loop.test.ts`, `webgl-utils.ts` | 주입형 `RenderLoopScheduler`, `RenderLoop`(`attachCanvas2D`, `attachWebGL`, `setScene` 참조 동일성 캐싱, `releaseGL` → `disposeGL`, `dispose`), `compileShader`/`createProgram`, `detectWebGL2Support`, `releaseWebGLContext`(`WEBGL_lose_context`) | `3장`, `4장` |
| `src/features/kinetic-engine/effects/types.ts`, `index.ts`, `registry.ts`, `registry.test.ts`, `gradient-fill.ts`, `gradient-fill.test.ts`, `outline-stroke.ts`, `outline-stroke.test.ts`, `glitch.ts`, `glitch.test.ts`, `liquid-wave.ts`, `liquid-wave.test.ts` | `EffectDefinition<P>` 및 `AnyEffectDefinition` 타입 지움 경계, 4종 이펙트(`gradient-fill`, `outline-stroke`, `glitch`, `liquid-wave`), `WeakMap` R/G/B 오프스크린 밴드 합성, Ashima Simplex Noise 셰이더 + `createProjectionMatrix` + `hslToRgb` + `disposeGL` | `3장` |
| `src/features/kinetic-engine/store/useKineticStore.ts`, `useKineticStore.test.ts` | Zustand 단일 스토어(`text`, `fontId`, `font`, `loadedFontId`, `isFontLoading`, `isFontFailed`, `effectId`, `params`), 비동기 `fontId` 대조 경합 차단 및 `retryFontLoad` | `2장`, `3장` |
| `src/features/kinetic-engine/components/KineticPlayground.tsx`, `Canvas.tsx`, `EffectGallery.tsx`, `ParamPanel.tsx`, `FontPicker.tsx`, `ExportPanel.tsx` | 2단 sticky 스테이지·인스펙터, `useMemo` `getPath` 예외 격리, 이중 캔버스 + `preserveDrawingBuffer` 350ms 크로스페이드, `useSyncExternalStore` WebGL2 감지 및 96×34 정지 썸네일, FLIP 높이 모핑, 영문/한글 폰트 피커, 내보내기 4단계 체크포인트 및 3초 썸네일 | `2장`, `3장`, `4장` |
| `src/features/kinetic-engine/export/png-export.ts`, `png-export.test.ts`, `gif-export.ts`, `gif-export.test.ts`, `worker/gif-encode.worker.ts` | 4종 해상도 비례 PNG 재추출·`toBlob`·`sanitizeFilename`·`downloadBlob`, `captureFrames` 30프레임 `setTimeout(0)` 양보 + `drawImage` RGBA 추출, Web Worker `gifenc`(`rgba4444` + `oneBitAlpha` + `transparentIndex`), `Transferable` 버퍼 소유권 이전 및 30초 타임아웃 | `4장` |
| `src/lib/motion/reduced-motion.ts`, `magnetic.ts`, `magnetic.test.ts`, `scroll-parallax.ts`, `scroll-parallax.test.ts`, `scroll-reveal.ts`, `src/lib/utils.ts`, `src/test/setup.ts` | `usePrefersReducedMotion`, 감쇠 스프링(`springStep` `stiffness=0.3`, `damping=0.5`) 기반 `useMagnetic`, `computeParallaxStyle`/`useScrollParallax`, SSR 안전 `useScrollReveal`(`false` 초기값), `cn` 유틸리티, `jest-dom` setup | `3장` |
| `scripts/fetch-fonts.mjs`, `scripts/fetch-kinetic-fonts.mjs`, `public/fonts/` | Google Fonts CSS2 latin 서브셋 WOFF2 + OFL 라이선스 다운로드(41종) 및 `google/fonts` `ofl/` 원본 TTF 다운로드(40종) | `2장` |
| `tests/e2e/unicode-generator.spec.ts`, `tests/e2e/kinetic-generator.spec.ts` | 데스크톱 Chrome + 모바일 Pixel 7 대상 입력·복사·클립보드 거부, PNG 8바이트/GIF `GIF89a` 바이트 검증, PNG/GIF 상호 배제, 폰트 503 실패·복구·재선택, 가짜 Worker 실패, `webgl2` `null` 폴백 E2E | `1장`, `2장`, `3장`, `4장` |

### 0.4 핵심 엔티티 및 상태 전이 불변식

Typography Playground는 서버 데이터베이스가 없는 대신 코드포인트 무결성, 비동기 로더 수명, 기하·GPU 리소스 소유권, 워커 메모리 이전에 걸쳐 네 가지 불변식을 유지합니다.

1. **코드포인트 단위 순회 및 레지스트리 유일성 불변식:** `mapTransform`, `appendCombiningMark`, `zalgoTransform`은 모두 `for...of` 이터레이션으로 UTF-16 서로게이트 페어를 단일 코드포인트로 취급하며, `buildRegistry`(유니코드 스타일 18종 및 키네틱 이펙트 4종)는 모듈 로드 시점에 중복 `id`를 즉시 예외로 거부합니다.
2. **단일 비행(Single-Flight) 폰트 로드 및 경합 차단 불변식:** 동일 `fontId` 동시 요청은 하나의 네트워크·파싱 작업으로 병합되며, 완료된 `Font`만 캐시에 남고 실패(HTTP 오류, `AbortSignal.timeout(60_000)`, 파싱 예외)는 캐시에 남지 않으며 처리되지 않은 Promise 거부(`unhandledRejection`)를 생성하지 않습니다. UI 반영 시점에는 `get().fontId === id`가 일치할 때만 상태를 갱신합니다.
3. **기하 방향성과 GPU 핸들 수명 불변식:** `triangulateOutline`은 `|signedArea|` 내림차순 정렬과 반대 감김 부호 + `pointInPolygon` 검사로 바깥 윤곽선과 구멍을 분리하며, 정점 수 `65535` 초과 시 `Uint32Array`로 전환합니다. `RenderLoop.setScene`은 `this.effect === effect && this.outline === outline`일 때 `initGL`을 건너뛰고, 교체 시에는 새 `initGL` 직전 `this.effect.disposeGL`로 이전 `program`·`VAO`·`VBO`·`IBO`를 반드시 해제합니다.
4. **워커 격리, 알파 보존 및 일회용 컨텍스트 반납 불변식:** `captureFrames`는 프레임마다 `setTimeout(0)`으로 메인 스레드를 양보하고, WebGL2 캡처 경로는 `try/finally`에서 `disposeGL`과 `WEBGL_lose_context`를 호출합니다. 30프레임 버퍼는 `postMessage(req, req.frames)`로 소유권을 이전하며, 워커는 `rgba4444` + `oneBitAlpha`와 `a === 0` 투명 인덱스로 검은 배경 오염을 방지합니다.

---

<a id="ch1-unicode-math-offset-and-combining"></a>
## 1장. 18종 유니코드 스타일 변환기: 연속 코드포인트 오프셋, 예외 테이블과 결합 분음 부호

### 1.1 문제 정의와 기저 런타임·시스템 원리

SNS 자기소개나 메신저 입력란은 HTML/CSS 스타일을 지원하지 않으므로, 일반 텍스트(plain text)로 굵은 글씨나 필기체 효과를 내기 위해서는 유니코드 표준이 정의한 수학 기호 알파벳(Mathematical Alphanumeric Symbols, `U+1D400`–`U+1D7FF`), 괄호/원형/사각형 기호(Enclosed Alphanumerics, `U+2460`–`U+24FF`, `U+1F130`–`U+1F16F`), 전각 문자(Halfwidth and Fullwidth Forms, `U+FF00`–`U+FFEF`), 결합 분음 부호(Combining Diacritical Marks, `U+0300`–`U+036F`)를 조합해야 합니다. 이 과정에서 세 가지 런타임·표준 제약이 발생합니다.

1. **UTF-16 서로게이트 페어 절단 문제:** JavaScript 문자열(`string`)의 내부 표현은 UTF-16 코드 유닛 배열입니다. `U+1D400`(Mathematical Bold Capital A)처럼 BMP(`U+0000`–`U+FFFF`)를 넘는 보충 평면(SMP) 코드포인트와 이모지(`😀`, `U+1F600`)는 2개의 16비트 서로게이트 페어(`0xD800`–`0xDBFF`, `0xDC00`–`0xDFFF`)로 저장됩니다. 따라서 `input.split("")`이나 `for (let i = 0; i < input.length; i++)`로 순회하면 서로게이트 쌍이 쪼개져 깨진 문자(``)가 발생합니다. 이를 해결하기 위해 모든 변환 함수는 `[Symbol.iterator]` 규약이 코드포인트 경계를 인식하는 `for...of` 순회를 사용하며, 코드포인트 정수를 문자열로 바꿀 때도 16비트로 절단하는 `String.fromCharCode` 대신 `String.fromCodePoint`를 사용합니다([JavaScript/TS 이터레이션](../languages/js-ts.md#iterators-generators-and-async-streams)).
2. **연속 블록 오프셋과 레거시 BMP 예외(Holes) 결합:** Mathematical Alphanumeric Symbols 블록은 대문자 `A–Z`(26자)와 소문자 `a–z`(26자)를 `0x34`(52) 간격으로 연속 배치했지만, 유니코드 제정 이전에 이미 Letterlike Symbols(`U+2100`–`U+214F`) 블록에 등재되어 있던 수학 기호들은 중복 할당을 피하기 위해 수학 블록 내부 슬롯을 비워 두었습니다(Reserved/Unassigned Hole). 대표적으로 Italic 소문자 `h`는 `U+1D455`가 비어 있고 `U+210E`(PLANCK CONSTANT `ℎ`)를 쓰며, Gothic(Fraktur)은 대문자 `C, H, I, R, Z`(5자), Double-Struck은 `C, H, N, P, Q, R, Z`(7자), Script는 대문자 `B, E, F, H, I, L, M, R`과 소문자 `e, g, o`(11자)가 BMP 예외에 해당합니다. 만약 단순 오프셋 덧셈 `base + index`만 실행하면 존재하지 않는 코드포인트가 출력되어 두부(`□`) 문자가 됩니다.
3. **비연속 호환 문자와 결합 분음 부호(Combining Marks)의 레이아웃 파열:** Small Caps, Superscript, Subscript는 단일 연속 블록이 아니라 여러 블록(Phonetic Extensions, Spacing Modifier Letters, Latin Extended-D/G)에 흩어져 있으며 대응 문자가 없는 글자(위첨자 `X, Y, Z`, 아래첨자 대문자 전체와 `b, c, d, f, g, q`, Small Caps `x`)도 존재합니다. 또한 Zalgo(Low/Medium/High)는 한 글자 뒤에 수십 개의 결합 문자를 누적하므로 브라우저가 이를 단일 그래핌 클러스터(grapheme cluster)로 취급해 `break-all` CSS만으로는 줄바꿈하지 못합니다. 실제 `320px` 모바일 뷰포트 측정에서 `overflow-wrap: anywhere` 없이는 Zalgo (High) 카드가 최대 `1,007px`까지 가로로 넘쳤습니다.

### 1.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

18종 스타일을 수작업 문자열 리터럴 표(`"𝐀𝐁𝐂..."`)로 하드코딩하는 대안은 눈으로 식별하기 어려운 유사 글리프 오타를 리뷰로 잡아내기 어렵기 때문에 기각했습니다. 대신 연속 구간은 시작 코드포인트(`capitalBase`, `lowerBase`) 오프셋으로 계산하고 레거시 예외 슬롯만 `holes` 인자로 오버라이드하는 `buildAlphabetMap`을 채택했습니다. 또한 Small Caps와 첨자류는 공식 UCD `UnicodeData.txt`의 분해 필드를 조회한 정적 `Map`으로 검증된 글자만 매핑하고 미지원 글자는 원문을 그대로 통과시킵니다.

```ts
// src/features/unicode-generator/data/styles/alphabet-map.ts
export function buildAlphabetMap(
  capitalBase: number,
  lowerBase: number,
  holes: Partial<Record<string, number>> = {},
): Map<string, string> {
  const map = new Map<string, string>();
  for (let i = 0; i < 26; i++) {
    const upper = String.fromCharCode(65 + i); // 'A'..'Z'
    const lower = String.fromCharCode(97 + i); // 'a'..'z'
    map.set(upper, String.fromCodePoint(holes[upper] ?? capitalBase + i));
    map.set(lower, String.fromCodePoint(holes[lower] ?? lowerBase + i));
  }
  return map;
}

export function mapTransform(
  ...maps: Map<string, string>[]
): (input: string) => string {
  return (input: string) => {
    let result = "";
    for (const char of input) {
      let mapped: string | undefined;
      for (const map of maps) {
        mapped = map.get(char);
        if (mapped !== undefined) break;
      }
      result += mapped ?? char;
    }
    return result;
  };
}
```

레거시 예외 테이블, 동그라미 숫자(`0`이 `1–9`와 분리된 `U+24EA`/`U+2460`), 결합 문자의 공백 처리 정책(Strikethrough/Underline은 공백 포함 연결, Zalgo는 공백/개행 보존)은 각 스타일 모듈에 캡슐화되어 있습니다.

```ts
// src/features/unicode-generator/data/styles/gothic.ts
const gothicAlphabet = buildAlphabetMap(0x1d504, 0x1d51e, {
  C: 0x212d, // ℭ BLACK-LETTER CAPITAL C
  H: 0x210c, // ℌ BLACK-LETTER CAPITAL H
  I: 0x2111, // ℑ BLACK-LETTER CAPITAL I
  R: 0x211c, // ℜ BLACK-LETTER CAPITAL R
  Z: 0x2128, // ℨ BLACK-LETTER CAPITAL Z
});

// src/features/unicode-generator/data/styles/zalgo.ts
function zalgoTransform(intensity: ZalgoIntensity): (input: string) => string {
  return (input: string) => {
    let result = "";
    for (const char of input) {
      if (char === " " || char === "\n") {
        result += char;
        continue;
      }
      const aboveCount = randomInRange(intensity.min, intensity.max);
      const belowCount = randomInRange(intensity.min, intensity.max);
      const midCount = randomInRange(0, Math.ceil(intensity.max / 2));
      result +=
        char +
        pickRandomMarks(ABOVE_MARKS, aboveCount) +
        pickRandomMarks(BELOW_MARKS, belowCount) +
        pickRandomMarks(OVERLAY_MARKS, midCount);
    }
    return result;
  };
}
```

UI 계층에서는 `StyleCard.tsx`가 `navigator.clipboard.writeText`의 비보안 컨텍스트/권한 거부 예외를 삼키지 않고 `"copied"` \| `"failed"` \| `"idle"` 상태로 변환해 `aria-live="polite"` 배지에 `"Copy failed"`를 표시하며, `GeneratorInput.tsx`는 Tailwind v4에서 `outline-none`이 `--tw-outline-style` 커스텀 프로퍼티를 `none`으로 고정하는 문제를 `focus-visible:[outline-style:solid]`로 우회해 키보드 포커스 링을 보장합니다.

```tsx
// src/features/unicode-generator/components/StyleCard.tsx
  async function handleCopy() {
    if (!output) return;
    try {
      await navigator.clipboard.writeText(output);
      setCopyState("copied");
    } catch {
      setCopyState("failed");
    }
    setTimeout(() => setCopyState("idle"), COPIED_FEEDBACK_DURATION_MS);
  }
```

### 1.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 18종 유니코드 스타일 변환 엔진(연속 오프셋 + BMP `holes` 오버라이드, 원형 숫자 분리 매핑, 결합 분음 부호 장식/Zalgo, 서로게이트 페어 무손실 순회, 중복 ID 레지스트리 검증)을 외부 의존성 없이 Node.js v24에서 실행 검증합니다.

```ts
import assert from "node:assert/strict";

type StyleCategory = "weight" | "alphabet" | "enclosed" | "decoration" | "transform" | "glitch";
interface StyleDef {
  id: string;
  label: string;
  category: StyleCategory;
  transform: (input: string) => string;
}

function buildAlphabetMap(
  capitalBase: number,
  lowerBase: number,
  holes: Partial<Record<string, number>> = {},
): Map<string, string> {
  const map = new Map<string, string>();
  for (let i = 0; i < 26; i++) {
    const upper = String.fromCharCode(65 + i);
    const lower = String.fromCharCode(97 + i);
    map.set(upper, String.fromCodePoint(holes[upper] ?? capitalBase + i));
    map.set(lower, String.fromCodePoint(holes[lower] ?? lowerBase + i));
  }
  return map;
}

function buildDigitMap(base: number): Map<string, string> {
  const map = new Map<string, string>();
  for (let i = 0; i < 10; i++) {
    map.set(String(i), String.fromCodePoint(base + i));
  }
  return map;
}

function buildCircledDigitMap(zeroCp: number, oneToNineBase: number): Map<string, string> {
  const map = new Map<string, string>([["0", String.fromCodePoint(zeroCp)]]);
  for (let i = 1; i <= 9; i++) {
    map.set(String(i), String.fromCodePoint(oneToNineBase + (i - 1)));
  }
  return map;
}

function mapTransform(...maps: Map<string, string>[]): (input: string) => string {
  return (input: string) => {
    let out = "";
    for (const ch of input) {
      let mapped: string | undefined;
      for (const m of maps) {
        mapped = m.get(ch);
        if (mapped !== undefined) break;
      }
      out += mapped ?? ch;
    }
    return out;
  };
}

function appendCombiningMark(mark: string): (input: string) => string {
  return (input: string) => {
    let out = "";
    for (const ch of input) out += ch + mark;
    return out;
  };
}

function zalgoTransform(
  above: string[],
  below: string[],
  overlay: string[],
  min: number,
  max: number,
  rng: () => number,
): (input: string) => string {
  const pick = (pool: string[], count: number) => {
    let s = "";
    for (let i = 0; i < count; i++) s += pool[Math.floor(rng() * pool.length)]!;
    return s;
  };
  const randRange = (lo: number, hi: number) => lo + Math.floor(rng() * (hi - lo + 1));
  return (input: string) => {
    let out = "";
    for (const ch of input) {
      if (ch === " " || ch === "\n") {
        out += ch;
        continue;
      }
      const a = randRange(min, max);
      const b = randRange(min, max);
      const m = randRange(0, Math.ceil(max / 2));
      out += ch + pick(above, a) + pick(below, b) + pick(overlay, m);
    }
    return out;
  };
}

function buildRegistry(styles: StyleDef[]): Map<string, StyleDef> {
  const byId = new Map<string, StyleDef>();
  for (const s of styles) {
    if (byId.has(s.id)) throw new Error(`중복된 유니코드 스타일 id: ${s.id}`);
    byId.set(s.id, s);
  }
  return byId;
}

// 1. 연속 오프셋 + BMP 예외(holes) 검증
const bold = mapTransform(buildAlphabetMap(0x1d400, 0x1d41a), buildDigitMap(0x1d7ce));
const italic = mapTransform(buildAlphabetMap(0x1d434, 0x1d44e, { h: 0x210e }));
const gothic = mapTransform(
  buildAlphabetMap(0x1d504, 0x1d51e, {
    C: 0x212d, H: 0x210c, I: 0x2111, R: 0x211c, Z: 0x2128,
  }),
);
const doubleStruck = mapTransform(
  buildAlphabetMap(0x1d538, 0x1d552, {
    C: 0x2102, H: 0x210d, N: 0x2115, P: 0x2119, Q: 0x211a, R: 0x211d, Z: 0x2124,
  }),
  buildDigitMap(0x1d7d8),
);

assert.equal(bold("Hi09"), "\u{1d407}\u{1d422}\u{1d7ce}\u{1d7d7}");
assert.equal(italic("hi"), "\u210e\u{1d456}");
assert.equal(gothic("CHIRZ"), "\u212d\u210c\u2111\u211c\u2128");
assert.equal(doubleStruck("R2"), "\u211d\u{1d7da}");

// 2. UTF-16 서로게이트 페어(이모지) 보존 검증
const emojiInput = "A😀B";
const emojiOut = bold(emojiInput);
assert.equal(emojiOut, "\u{1d400}😀\u{1d401}");
assert.equal([...emojiOut].length, [...emojiInput].length);

// 3. 원형 숫자 비연속 매핑(0 분리) 및 결합 분음 부호(공백 처리 분리) 검증
const bubbleOutline = mapTransform(
  buildAlphabetMap(0x24b6, 0x24d0),
  buildCircledDigitMap(0x24ea, 0x2460),
);
assert.equal(bubbleOutline("019"), "⓪①⑨");

const strike = appendCombiningMark("\u0336");
assert.equal(strike("a b"), "a\u0336 \u0336b\u0336");

const zalgo = zalgoTransform(["\u0300"], ["\u0316"], ["\u0334"], 1, 1, () => 0);
assert.equal(zalgo("a b"), "a\u0300\u0316 b\u0300\u0316");

// 4. 레지스트리 중복 ID 차단 검증
assert.throws(
  () =>
    buildRegistry([
      { id: "bold", label: "Bold", category: "weight", transform: bold },
      { id: "bold", label: "Bold 2", category: "weight", transform: bold },
    ]),
  /중복된 유니코드 스타일 id/,
);
console.log("Chapter 1 Unicode math offsets, BMP holes, combining marks & registry verified.");
```

### 1.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. Unicode Mathematical Alphanumeric Symbols 변환으로 한글이나 한자도 굵게·기울임꼴로 바꿀 수 있습니까?**
>   **A.** 바꿀 수 없습니다. 유니코드 컨소시엄이 수학 표기용 연속 코드포인트 블록(`U+1D400`–`U+1D7FF`)을 정의한 대상은 라틴 알파벳(`A–Z`, `a–z`)과 ASCII 숫자(`0–9`)뿐이며, 한글 음절(`U+AC00`–`U+D7A3`)과 한자에는 굵기·필기체·고딕 변형 블록이 존재하지 않습니다. 따라서 한글·비라틴 문자는 전각 변환(공백 등)과 결합 분음 부호(Strikethrough, Underline, Zalgo)만 모양이 변하고 나머지는 원문 그대로 통과합니다.
> - **Q. 입력창에 타이핑할 때마다 18개 스타일을 매번 재계산하면 메인 스레드가 느려지지 않습니까?**
>   **A.** `UnicodeGenerator.tsx`는 단일 `text` 상태에 대해 18개 스타일의 `applyStyle`을 동기로 호출합니다. SNS용 짧은 문구(수십~수백 자)에서는 마이크로초 단위로 끝나므로 별도 메모이제이션이나 Web Worker 분리 없이 단순성을 택했습니다. 다만 수만 자 이상의 대용량 문자열 붙여넣기를 허용해야 한다면 `useDeferredValue`로 입력창 반응과 카드 그리드 갱신 우선순위를 분리하거나 스타일별 변환 길이에 상한을 두는 확장이 필요합니다.

---

<a id="ch2-font-loader-bezier-triangulation"></a>
## 2장. 이중 폰트 파이프라인, Single-Flight 폰트 로더와 베지어 윤곽선·귀 자르기 삼각분할

### 2.1 문제 정의와 기저 런타임·시스템 원리

키네틱 엔진은 CSS가 그려준 픽셀을 그대로 보여주는 것이 아니라, 각 글자의 벡터 윤곽선(`M/L/C/Q/Z`)을 직접 꺼내 Canvas2D `Path2D`로 채우거나 삼각 메쉬로 쪼개 WebGL2 버텍스 버퍼에 올려야 합니다. 이 요구는 폰트 로딩부터 기하 분할까지 네 가지 물리적·엔진 제약을 드러냅니다.

1. **표시용 WOFF2와 파싱용 TTF의 역할 분리 및 GSUB `lookupType 6` 제약:** 웹 브라우저 UI 표시용으로는 Brotli로 압축된 latin 서브셋 WOFF2(`public/fonts/`, 41종 총 약 1.0MB, `src/app/fonts.css` `@font-face`)가 적합합니다. 그러나 `opentype.js` 2.0.0은 Brotli 압축 해제를 내장하지 않아 WOFF2 파싱 시 `"WOFF2 require an external decompressor library"` 오류로 실패합니다(`scripts/fetch-kinetic-fonts.mjs` 주석 확인). 번들에 외부 Brotli WASM/JS 디코더를 싣는 대신 키네틱 엔진용 비압축 원본 `source.ttf` 40종(라틴 20 + 한글 20, 총 약 101MB)을 `public/fonts/<slug>/source.ttf`에 병행 호스팅합니다. 또한 Google Fonts OFL 폰트 중 `Bricolage Grotesque`, `Space Mono`, `Instrument Serif`, `Chivo` 4종은 `opentype.parse()`는 통과하지만 두 글자 이상 `getPath()` 호출 시 GSUB chained-context 치환(`lookupType 6`) 미지원으로 예외를 던집니다. 이를 런타임 이전에 차단하기 위해 `font-catalog.test.ts`가 40종 `source.ttf` 전체를 읽어 `opentype.parse`와 다문자 `getPath("Hello")` · `getPath("안녕하세요")`를 CI `check` 단계에서 검증하며, 런타임에서도 `KineticPlayground.tsx`가 `useMemo` 내부 `try/catch`로 `getPath` 예외를 격리합니다.
2. **Single-Flight 폰트 로더(`font-loader.ts`)와 `Unhandled Rejection` 방어:** 사용자가 폰트 목록에서 `Bungee` → `Anton` → `Bungee` 순서로 빠르게 클릭하거나 React StrictMode가 `useEffect`를 두 번 실행하면 같은 `fontId`에 대한 다운로드와 `opentype.parse`가 중복 실행될 수 있습니다. 특히 한글 폰트(`Noto Serif KR` 23.8MB, `Stylish` 10.9MB, `Noto Sans KR` 10.4MB)는 파싱과 전송 비용이 크므로 진행 중 Promise를 공유(Single-Flight)하되, HTTP 오류나 `AbortSignal.timeout(60_000)`으로 실패한 요청은 캐시에 남기지 않아 재시도가 가능해야 합니다. 이때 수동 `Map<string, Promise>`로 in-flight 맵을 정리할 때 `promise.finally(clear)`를 호출하면 치명적인 비동기 결함이 발생합니다. `Promise.prototype.finally`는 원본 `promise`가 거부될 때 **동일한 거부 사유를 복제한 새로운 rejected Promise를 반환**하기 때문에, 호출자가 원본 `promise`를 `try/catch`로 처리하더라도 `finally()`가 만든 두 번째 파생 Promise에 `.catch()`가 없으면 Node.js/브라우저가 `unhandledRejection`을 발생시킵니다. 이를 방지하려면 정리 콜백을 `promise.then(clear, clear)`로 연결해 파생 Promise를 이행 상태(`undefined`)로 정착시키거나, 캐시 상태 머신을 내장한 `QueryClient`로 위임해야 합니다. `HEAD`(`@e5bf97e`)의 `font-loader.ts`는 `@tanstack/react-query`의 `fontQueryClient`(`staleTime: Infinity`, `gcTime: Infinity`, `retry: false`) `fetchQuery`로 Single-Flight와 메모리 캐시를 통합했으며, `font-loader.test.ts`가 `process.on("unhandledRejection", ...)` 리스너로 404 실패 시 미처리 거부가 `0`건임을 회귀 검증합니다.
3. **캔버스 좌표계 정렬(`glyph-outline.ts`):** `opentype.js`의 `font.getPath(text, 0, 0, fontSize)`는 폰트 디자인 좌표계(y-up)가 아니라 이미 캔버스 좌표계(y-down, ascender 음수 y, 베이스라인 0)로 변환된 `PathCommand[]`를 반환합니다. 단, 원점 `(0, 0)`이 첫 글자의 베이스라인 좌측이므로 그대로 그리면 글자 상승부가 캔버스 위쪽 바깥으로 잘립니다. 따라서 `centerOutline`이 `bbox` 중심 `((x1 + x2) / 2, (y1 + y2) / 2)`를 `(canvasWidth / 2, canvasHeight / 2)`로 평행이동해 모든 이펙트가 동일 좌표계에서 동작하도록 정규화합니다.
4. **베지어 평탄화, Shoelace 부호화 면적 와인딩 판정 및 귀 자르기(`earcut`) 삼각분할(`path-utils.ts`):** WebGL2는 삼각형(`gl.TRIANGLES`)만 래스터화할 수 있으며 `"O"`, `"A"`, `"g"`처럼 내부 구멍(counter)이 있는 다각형을 올바르게 뚫어야 합니다. `commandsToContours`는 2차(`Q`)·3차(`C`) 베지어 곡선을 `curveSegments = 8` 직선 세그먼트로 평탄화(flatten)해 닫힌 폴리라인 배열을 만듭니다. 이어서 `triangulateOutline`은 Shoelace 공식(`signedArea`)으로 각 윤곽선의 부호화 면적을 계산하고 절대값 `|area|` 내림차순으로 정렬합니다. 가장 큰 윤곽선이 바깥 윤곽선(`outer`) 후보가 되며, 후속 윤곽선은 기존 `outer` 중 **감김 방향 부호가 반대**(`Math.sign(outerArea) !== Math.sign(area)`)이고 Ray-Casting `pointInPolygon(points[0], outer.points)`가 참인 항목의 구멍(`holes`)으로 귀속됩니다. 마지막으로 `(outer, holes)`마다 `earcut(flat, holeIndices)`(Ear Clipping 알고리즘)를 호출해 삼각형 인덱스를 생성하고 정점 오프셋을 합산하며, 총 정점 수 `vertexCount > 65535`일 때는 16비트 오버플로를 막기 위해 `Uint32Array` 인덱스 버퍼로 승격합니다.

### 2.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

WOFF2 압축 해제 라이브러리를 번들에 포함하거나 서버에서 실시간 폰트 서브세팅을 수행하는 대안 대신, WOFF2(CSS 미리보기) + TTF(파싱 원본) 이원 호스팅을 택해 서드파티 API 없이 결정론적 빌드를 유지했습니다. 폰트 로더는 `QueryClient.fetchQuery`로 Single-Flight와 재시도 가능 캐시 정책을 일원화하고 `AbortSignal.timeout(60_000)`으로 무한 대기를 차단합니다.

```ts
// src/features/kinetic-engine/core/font-loader.ts
const FONT_FETCH_TIMEOUT_MS = 60_000;

export const fontQueryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: Infinity,
      gcTime: Infinity,
      retry: false,
    },
  },
});

export async function loadKineticFont(fontId: string): Promise<opentype.Font> {
  const definition = KINETIC_FONTS.find((f) => f.id === fontId);
  if (!definition) {
    throw new Error(`알 수 없는 키네틱 폰트 id: ${fontId}`);
  }

  return fontQueryClient.fetchQuery({
    queryKey: ["kinetic-font", fontId],
    queryFn: async () => {
      const res = await fetch(definition.sourcePath, {
        signal: AbortSignal.timeout(FONT_FETCH_TIMEOUT_MS),
      });
      if (!res.ok) {
        throw new Error(
          `폰트 로드 실패 (${definition.sourcePath}): ${res.status}`,
        );
      }
      const buffer = await res.arrayBuffer();
      return opentype.parse(buffer);
    },
    staleTime: Infinity,
    gcTime: Infinity,
  });
}
```

`font-loader.test.ts`는 동시 요청 시 `fetch`가 1회만 호출되는지(`Promise.all`), 404 실패 시 `unhandledRejection`이 0건인지, 503 실패 후 재시도 시 `fetch`가 2회 호출되는지를 실제 `space-grotesk/source.ttf` 바이너리로 검증합니다.

```ts
// src/features/kinetic-engine/core/font-loader.test.ts
  it("로드가 실패해도 처리되지 않은 rejection을 남기지 않는다", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({ ok: false, status: 404 } as Response),
    );
    const unhandled: unknown[] = [];
    const onUnhandled = (reason: unknown) => unhandled.push(reason);
    process.on("unhandledRejection", onUnhandled);
    try {
      const { loadKineticFont } = await import("./font-loader");
      await expect(loadKineticFont("space-grotesk")).rejects.toThrow(
        /폰트 로드 실패/,
      );
      await new Promise((resolve) => setTimeout(resolve, 0));
      expect(unhandled).toEqual([]);
    } finally {
      process.off("unhandledRejection", onUnhandled);
    }
  });
```

삼각분할에서는 스텐실 버퍼(Stencil Buffer) 짝홀 채우기 대안을 기각하고 `earcut` 기반 정점 메쉬 생성을 선택했습니다. 스텐실 방식은 2패스 드로잉이 필요하고 `Liquid Wave`처럼 각 정점 좌표를 버텍스 셰이더에서 노이즈 변위시키는 기하 변형을 적용하기 어렵기 때문입니다.

```ts
// src/features/kinetic-engine/core/path-utils.ts
export function triangulateOutline(
  commands: PathCommand[],
  curveSegments = 8,
): TriangulatedGlyph {
  const contours = commandsToContours(commands, curveSegments);
  if (contours.length === 0) {
    return { vertices: new Float32Array(0), indices: new Uint32Array(0) };
  }

  const withArea = contours.map((points) => ({ points, area: signedArea(points) }));
  withArea.sort((a, b) => Math.abs(b.area) - Math.abs(a.area));

  const outers: { points: Point[]; holes: Point[][] }[] = [];
  for (const { points, area } of withArea) {
    const parent = outers.find(
      (o) =>
        Math.sign(signedArea(o.points)) !== Math.sign(area) &&
        pointInPolygon(points[0], o.points),
    );
    if (parent) {
      parent.holes.push(points);
    } else {
      outers.push({ points, holes: [] });
    }
  }

  const allVertices: number[] = [];
  const allIndices: number[] = [];

  for (const { points, holes } of outers) {
    const vertexOffset = allVertices.length / 2;
    const flat: number[] = [];
    const holeIndices: number[] = [];
    for (const p of points) flat.push(p.x, p.y);
    for (const hole of holes) {
      holeIndices.push(flat.length / 2);
      for (const p of hole) flat.push(p.x, p.y);
    }
    const triangles = earcut(flat, holeIndices.length > 0 ? holeIndices : null);
    for (const idx of triangles) allIndices.push(idx + vertexOffset);
    allVertices.push(...flat);
  }

  const vertexCount = allVertices.length / 2;
  return {
    vertices: new Float32Array(allVertices),
    indices:
      vertexCount > 65535
        ? new Uint32Array(allIndices)
        : new Uint16Array(allIndices),
  };
}
```

### 2.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 `then(clear, clear)` 기반 Single-Flight 로더(`finally()` 복제 거부 대조 포함), 2·3차 베지어 평탄화, Shoelace `signedArea` 및 `pointInPolygon` 구멍 귀속, 그리고 다각형 브릿지 결합 후 Ear Clipping 삼각분할을 외부 라이브러리 없이 순수 TypeScript로 재구현해 Node.js v24에서 검증합니다.

```ts
import assert from "node:assert/strict";

// --- 1. Single-Flight 로더 (then(clear, clear) vs finally()UnhandledRejection 검증) ---
function createSingleFlightLoader<T>(fetcher: (id: string) => Promise<T>) {
  const cache = new Map<string, T>();
  const inflight = new Map<string, Promise<T>>();

  return {
    load(id: string): Promise<T> {
      const hit = cache.get(id);
      if (hit !== undefined) return Promise.resolve(hit);
      const existing = inflight.get(id);
      if (existing) return existing;

      const p = fetcher(id).then((val) => {
        cache.set(id, val);
        return val;
      });
      inflight.set(id, p);
      const clear = () => {
        if (inflight.get(id) === p) inflight.delete(id);
      };
      // finally(clear)와 달리 rejected 파생 Promise를 남기지 않는다.
      p.then(clear, clear);
      return p;
    },
    hasCached: (id: string) => cache.has(id),
    inflightSize: () => inflight.size,
  };
}

let fetchCount = 0;
let shouldFail = true;
const loader = createSingleFlightLoader(async (id: string) => {
  fetchCount++;
  await new Promise((r) => setTimeout(r, 5));
  if (shouldFail) throw new Error(`503:${id}`);
  return `FONT:${id}`;
});

const unhandled: unknown[] = [];
const onUnhandled = (reason: unknown) => unhandled.push(reason);
process.on("unhandledRejection", onUnhandled);

try {
  // 동시 요청 2건이 1회 fetch를 공유하고 실패해도 unhandledRejection 0건
  const results = await Promise.allSettled([loader.load("bungee"), loader.load("bungee")]);
  assert.equal(results[0]!.status, "rejected");
  assert.equal(results[1]!.status, "rejected");
  assert.equal(fetchCount, 1);
  assert.equal(loader.inflightSize(), 0);
  assert.equal(loader.hasCached("bungee"), false);

  await new Promise((r) => setTimeout(r, 10));
  assert.equal(unhandled.length, 0);

  // 실패 후 재시도 시 새 fetch로 복구 및 캐시 적중
  shouldFail = false;
  assert.equal(await loader.load("bungee"), "FONT:bungee");
  assert.equal(await loader.load("bungee"), "FONT:bungee");
  assert.equal(fetchCount, 2);
} finally {
  process.off("unhandledRejection", onUnhandled);
}

// --- 2. 베지어 평탄화 · Shoelace 부호화 면적 · Ear Clipping 삼각분할 ---
interface Point {
  x: number;
  y: number;
}
type PathCmd =
  | { type: "M"; x: number; y: number }
  | { type: "L"; x: number; y: number }
  | { type: "Q"; x1: number; y1: number; x: number; y: number }
  | { type: "C"; x1: number; y1: number; x2: number; y2: number; x: number; y: number }
  | { type: "Z" };

function flattenQuadratic(p0: Point, p1: Point, p2: Point, segs: number): Point[] {
  const pts: Point[] = [];
  for (let i = 1; i <= segs; i++) {
    const t = i / segs;
    const mt = 1 - t;
    pts.push({
      x: mt * mt * p0.x + 2 * mt * t * p1.x + t * t * p2.x,
      y: mt * mt * p0.y + 2 * mt * t * p1.y + t * t * p2.y,
    });
  }
  return pts;
}

function commandsToContours(commands: PathCmd[], segs = 8): Point[][] {
  const contours: Point[][] = [];
  let cur: Point[] = [];
  let cursor: Point = { x: 0, y: 0 };
  let start: Point = { x: 0, y: 0 };
  for (const cmd of commands) {
    if (cmd.type === "M") {
      if (cur.length > 0) contours.push(cur);
      cur = [{ x: cmd.x, y: cmd.y }];
      cursor = { x: cmd.x, y: cmd.y };
      start = cursor;
    } else if (cmd.type === "L") {
      cur.push({ x: cmd.x, y: cmd.y });
      cursor = { x: cmd.x, y: cmd.y };
    } else if (cmd.type === "Q") {
      cur.push(...flattenQuadratic(cursor, { x: cmd.x1, y: cmd.y1 }, { x: cmd.x, y: cmd.y }, segs));
      cursor = { x: cmd.x, y: cmd.y };
    } else if (cmd.type === "Z") {
      if (cur.length > 0 && (cur[cur.length - 1]!.x !== start.x || cur[cur.length - 1]!.y !== start.y)) {
        cur.push(start);
      }
      contours.push(cur);
      cur = [];
    }
  }
  if (cur.length > 0) contours.push(cur);
  return contours;
}

function signedArea(pts: Point[]): number {
  let sum = 0;
  for (let i = 0; i < pts.length; i++) {
    const a = pts[i]!;
    const b = pts[(i + 1) % pts.length]!;
    sum += a.x * b.y - b.x * a.y;
  }
  return sum / 2;
}

function pointInPolygon(pt: Point, poly: Point[]): boolean {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const xi = poly[i]!.x, yi = poly[i]!.y;
    const xj = poly[j]!.x, yj = poly[j]!.y;
    const intersect = yi > pt.y !== yj > pt.y && pt.x < ((xj - xi) * (pt.y - yi)) / (yj - yi) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

function stripClosing(ring: Point[]): Point[] {
  if (ring.length > 1) {
    const first = ring[0]!;
    const last = ring[ring.length - 1]!;
    if (first.x === last.x && first.y === last.y) return ring.slice(0, -1);
  }
  return ring.slice();
}

function cross(a: Point, b: Point, c: Point): number {
  return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
}

function pointInTriangle(p: Point, a: Point, b: Point, c: Point): boolean {
  const c1 = cross(a, b, p);
  const c2 = cross(b, c, p);
  const c3 = cross(c, a, p);
  return c1 >= 0 && c2 >= 0 && c3 >= 0;
}

// 단순 Ear Clipping(반시계 방향 정규화 후 볼록 귀 절단) + 단일 구멍 브릿지 연결
function earClipSimple(outerRaw: Point[], holesRaw: Point[][]): { vertices: Point[]; indices: number[] } {
  let poly = stripClosing(outerRaw);
  if (signedArea(poly) < 0) poly = poly.reverse();

  for (const hRaw of holesRaw) {
    let hole = stripClosing(hRaw);
    if (signedArea(hole) > 0) hole = hole.reverse();
    // 구멍의 최우측 정점과 가시적인 바깥 정점을 연결하는 브릿지 구성
    let hx = 0;
    for (let i = 1; i < hole.length; i++) {
      if (hole[i]!.x > hole[hx]!.x) hx = i;
    }
    const hp = hole[hx]!;
    let bestOx = 0;
    let bestDist = Infinity;
    for (let i = 0; i < poly.length; i++) {
      const op = poly[i]!;
      if (op.x >= hp.x) {
        const d = Math.hypot(op.x - hp.x, op.y - hp.y);
        if (d < bestDist) {
          bestDist = d;
          bestOx = i;
        }
      }
    }
    const rotatedHole = [...hole.slice(hx), ...hole.slice(0, hx), hole[hx]!];
    poly = [...poly.slice(0, bestOx + 1), ...rotatedHole, poly[bestOx]!, ...poly.slice(bestOx + 1)];
  }

  const vertices = poly;
  const remaining = poly.map((_, i) => i);
  const indices: number[] = [];
  let guard = 0;
  while (remaining.length > 3 && guard++ < poly.length * poly.length) {
    let clipped = false;
    for (let i = 0; i < remaining.length; i++) {
      const ia = remaining[(i - 1 + remaining.length) % remaining.length]!;
      const ib = remaining[i]!;
      const ic = remaining[(i + 1) % remaining.length]!;
      const a = vertices[ia]!, b = vertices[ib]!, c = vertices[ic]!;
      if (cross(a, b, c) <= 0) continue;
      let containsOther = false;
      for (const idx of remaining) {
        if (idx === ia || idx === ib || idx === ic) continue;
        const p = vertices[idx]!;
        // 브릿지 연결로 동일 좌표를 공유하는 중복 정점은 제외한다.
        if (
          (p.x === a.x && p.y === a.y) ||
          (p.x === b.x && p.y === b.y) ||
          (p.x === c.x && p.y === c.y)
        ) {
          continue;
        }
        if (pointInTriangle(p, a, b, c)) {
          containsOther = true;
          break;
        }
      }
      if (!containsOther) {
        indices.push(ia, ib, ic);
        remaining.splice(i, 1);
        clipped = true;
        break;
      }
    }
    if (!clipped) break;
  }
  if (remaining.length === 3) indices.push(remaining[0]!, remaining[1]!, remaining[2]!);
  return { vertices, indices };
}

// 바깥 20x20(반시계, 면적 +400) + 안쪽 10x10(시계, 면적 -100) => 최종 메쉬 면적 300
const squareWithHole: PathCmd[] = [
  { type: "M", x: 0, y: 0 }, { type: "L", x: 20, y: 0 }, { type: "L", x: 20, y: 20 }, { type: "L", x: 0, y: 20 }, { type: "Z" },
  { type: "M", x: 5, y: 5 }, { type: "L", x: 5, y: 15 }, { type: "L", x: 15, y: 15 }, { type: "L", x: 15, y: 5 }, { type: "Z" },
];
const contours = commandsToContours(squareWithHole);
const sorted = contours.map((pts) => ({ pts, area: signedArea(pts) })).sort((a, b) => Math.abs(b.area) - Math.abs(a.area));
assert.equal(sorted.length, 2);
assert.ok(Math.sign(sorted[0]!.area) !== Math.sign(sorted[1]!.area));
assert.equal(pointInPolygon(sorted[1]!.pts[0]!, sorted[0]!.pts), true);

const mesh = earClipSimple(sorted[0]!.pts, [sorted[1]!.pts]);
let totalArea = 0;
for (let i = 0; i < mesh.indices.length; i += 3) {
  const a = mesh.vertices[mesh.indices[i]!]!;
  const b = mesh.vertices[mesh.indices[i + 1]!]!;
  const c = mesh.vertices[mesh.indices[i + 2]!]!;
  totalArea += Math.abs(cross(a, b, c)) / 2;
}
assert.equal(totalArea, 300);

// 2차 베지어 8분할 점 개수 검증(시작 1 + 분할 8 + Z 닫기 1 = 10)
const curveContour = commandsToContours([
  { type: "M", x: 0, y: 0 },
  { type: "Q", x1: 5, y1: 10, x: 10, y: 0 },
  { type: "Z" },
]);
assert.equal(curveContour[0]!.length, 10);
console.log("Chapter 2 Single-Flight loader, Bezier flatten & Shoelace/Ear-Clipping verified.");
```

### 2.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `Noto Serif KR`(23.8MB)이나 `Noto Sans KR`(10.4MB)처럼 큰 한글 TTF를 선택하면 UI가 어떻게 동작합니까?**
>   **A.** `fetch` 구간에서는 `useKineticStore`의 `isFontLoading`이 참이 되어 기존 폰트 캔버스가 `opacity-40`으로 유지되고 `"폰트 불러오는 중…"` 안내가 표시됩니다(`60초` 타임아웃 초과 시 실패 상태와 다시 시도 버튼 전환). 다만 다운로드 완료 직후 실행되는 `opentype.parse(buffer)`는 여전히 메인 스레드 동기 연산이므로 파싱 순간 입력과 라이브 애니메이션이 일시 정지할 수 있습니다. 이를 근본적으로 분리하려면 `opentype.parse`와 `getPath`까지 전용 Web Worker로 옮겨 직렬화 가능한 `GlyphOutline` 데이터만 메인 스레드로 반환해야 합니다.
> - **Q. `pointInPolygon(points[0], outer.points)`가 구멍 판정에 실패할 수 있는 예외 사례가 있습니까?**
>   **A.** `points[0]` 단일 정점만 검사하는 방식은 글리프 윤곽선이 서로 교차하지 않는다는 전제에 기반합니다. 정상적인 TrueType/OpenType 폰트는 자기 교차나 윤곽선 교차를 허용하지 않지만, 손상된 비표준 폰트에서 안쪽 윤곽선과 바깥 윤곽선이 겹치면 첫 정점 위치에 따라 구멍 귀속이 어긋날 수 있습니다. 또한 `earcut` 호출 후 `vertexCount > 65535`일 때만 `Uint32Array`로 전환하므로 일반 텍스트에서는 메모리 대역폭이 작은 `Uint16Array`를 유지합니다.

---

<a id="ch3-kinetic-effects-webgl-lifecycle"></a>
## 3장. 4종 키네틱 이펙트 레지스트리, 이중 캔버스 전환과 GPU 리소스 수명 관리

### 3.1 문제 정의와 기저 런타임·시스템 원리

키네틱 엔진은 정적 벡터 채우기(`gradient-fill`), 외곽선 대시 애니메이션(`outline-stroke`), 오프스크린 색수차 슬라이싱(`glitch`), 그리고 2D Simplex Noise 버텍스 셰이더 변위(`liquid-wave`)라는 서로 다른 렌더링 모델 4종을 하나의 스테이지에서 실시간으로 오가야 합니다. 이 구조에서는 네 가지 브라우저·GPU 제약이 발생합니다.

1. **단일 `<canvas>` 컨텍스트 잠금과 이중 캔버스 하이드레이션 폴백(`Canvas.tsx`, `EffectGallery.tsx`):** HTML `<canvas>` 엘리먼트는 최초로 `getContext("2d")` 또는 `getContext("webgl2")`를 호출하는 순간 해당 컨텍스트 타입으로 영구 고정되어 이후 다른 컨텍스트를 반환하지(`null`) 않습니다. 따라서 `Canvas.tsx`는 동일한 `800×280` 드로잉 버퍼를 가진 `<canvas>` 두 개를 `absolute inset-0`으로 겹쳐 두고 `effect.renderTarget`에 따라 `style.display`를 `"block"` / `"none"`으로 전환하며, `RenderLoop` 인스턴스 하나가 `ctx2d`와 `gl`을 동시에 보유합니다. 또한 정적 내보내기(`output: "export"`) 빌드 시점에는 브라우저의 WebGL2 지원 여부를 알 수 없으므로 `EffectGallery.tsx`는 `useSyncExternalStore`의 서버 스냅샷을 `true`로 두어 하이드레이션 불일치를 피하고, 클라이언트 마운트 직후 `detectWebGL2Support()`(임시 캔버스로 판별 후 즉시 `releaseWebGLContext`) 결과에 따라 WebGL2 미지원 시 `liquid-wave` 버튼을 `disabled` + `"WebGL2 미지원"` 문구로 폴백합니다.
2. **이펙트 전환 크로스페이드와 `preserveDrawingBuffer: true`:** 이펙트를 전환할 때 화면이 뚝 끊기지 않도록 `Canvas.tsx`는 이전 이펙트의 마지막 프레임을 `prevCanvas.toDataURL("image/png")`로 캡처해 오버레이 `<img>`에 얹고 `void img.offsetWidth` 강제 리플로우 후 `350ms` 동안 투명도를 `1 → 0`으로 걷어 냅니다. WebGL2 컨텍스트는 기본값(`preserveDrawingBuffer: false`)일 때 브라우저 컴포지터가 프레임을 화면에 합성한 직후 드로잉 버퍼를 지워 버리므로, React `useEffect`가 비동기로 `toDataURL()`을 부르면 빈 투명 이미지가 찍히는 결함이 생깁니다. 이를 막기 위해 라이브 WebGL2 캔버스(`Canvas.tsx`)와 프레임 사이 `setTimeout(0)` 양보를 수행하는 GIF 캡처 WebGL2 캔버스(`gif-export.ts`)에는 `preserveDrawingBuffer: true`를 명시합니다.
3. **이펙트 교체 및 글자 입력 시 GPU 리소스 누수(`disposeGL`)와 참조 동일성 캐싱:** WebGL2 이펙트가 `initGL`에서 생성하는 `WebGLProgram`, `WebGLVertexArrayObject`, 정점 버퍼(`VBO`), 인덱스 버퍼(`IBO`)는 JavaScript 가비지 컬렉터가 자동 회수하지 않으며 WebGL 컨텍스트가 파괴될 때까지 GPU 메모리에 잔류합니다. 초기 구현에서는 아웃라인이나 이펙트가 바뀔 때 이전 `glState` 참조만 덮어써 글자를 1타 입력할 때마다 GPU 프로그램·VAO·버퍼가 누적 누수되는 결함이 있었습니다. 이를 해결하기 위해 `EffectDefinition` 계약에 `disposeGL(gl, state)` 훅을 정의하고, `RenderLoop.setScene`이 `this.effect === effect && this.outline === outline` 참조 동일성으로 슬라이더 파라미터 변경 시 `initGL`을 건너뛰는 한편, 아웃라인이나 이펙트가 바뀔 때는 새 `initGL`을 부르기 직전 `releaseGL()`이 **이전 `this.effect`**의 `disposeGL`을 호출해 리소스를 반납합니다. `EffectGallery.tsx`의 `96×34` WebGL 썸네일 역시 `t = 0` 1프레임 렌더 직후 즉시 `disposeGL`을 호출해 누적 누수를 `0`으로 유지합니다.
4. **React 밖 명령형 `RenderLoop`, Zustand 상태 통합 및 Reduced Motion 분기:** 매 프레임 `requestAnimationFrame` 콜백을 React `setState`에 연결하면 초당 60회 가상 DOM 재조정이 발생합니다. `RenderLoop`은 React 밖 클래스로 분리해 `RenderLoopScheduler`(`requestFrame`/`cancelFrame`/`now`)를 생성자 주입 받아 jsdom 테스트가 가능하게 하고, `useKineticStore`가 `fontId` 일치 대조로 비동기 폰트 교체 경합을 차단합니다. 또한 UI 모션(`src/lib/motion/*`)은 `globals.css` 전역 미디어 쿼리(CSS 전환 0.01ms)와 `usePrefersReducedMotion` 훅(`useMagnetic`, `useScrollParallax`, `CustomCursor`의 `rAF` 루프 중단 및 `el.style.transform = ""` 복원)으로 이원 제어하며, `ParamPanel.tsx`는 이펙트 전환 시 높이 변화를 `useLayoutEffect` + `void el.offsetHeight` FLIP 애니메이션으로 보간합니다.

### 3.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

이펙트별 GL 상태 구조(`LiquidWaveGLState` 등)는 이펙트 내부 구현 세부사항이므로 `RenderLoop`가 직접 `deleteBuffer`를 알지 않도록 `AnyEffectDefinition` 타입 지움 경계 위에 `disposeGL` 해제 훅을 위임했습니다. 또한 `RenderLoop`를 이펙트별 React 컴포넌트로 쪼개 언마운트로 정리하는 대안은 전환할 때마다 WebGL2 컨텍스트 생성 비용과 페이지당 컨텍스트 한도 압박이 커지므로 기각했습니다.

```ts
// src/features/kinetic-engine/core/render-loop.ts
  setScene(
    effect: AnyEffectDefinition,
    outline: GlyphOutline,
    params: Record<string, unknown> = effect.defaultParams,
  ): void {
    const sceneShapeUnchanged = this.effect === effect && this.outline === outline;
    if (!sceneShapeUnchanged) this.releaseGL();
    this.effect = effect;
    this.outline = outline;
    this.params = params;

    if (!sceneShapeUnchanged) {
      if (effect.renderTarget === "webgl" && this.gl && effect.initGL) {
        this.glState = effect.initGL(this.gl, outline, params);
      }
    }
  }

  dispose(): void {
    this.stop();
    this.releaseGL();
  }

  private releaseGL(): void {
    if (this.glState && this.gl && this.effect?.disposeGL) {
      this.effect.disposeGL(this.gl, this.glState);
    }
    this.glState = null;
  }
```

`liquid-wave.ts`는 `initGL`에서 `triangulateOutline` → `createProgram` → `VAO/VBO/IBO` 업로드를 수행하고 `renderGL`에서는 `u_projection`, `u_time`, 파라미터 유니폼만 갱신해 매 프레임 버퍼 재업로드를 방지하며, `disposeGL`에서 4개 핸들을 모두 삭제합니다.

```ts
// src/features/kinetic-engine/effects/liquid-wave.ts
export const liquidWaveDispose = {
  disposeGL(gl: WebGL2RenderingContext, glState: unknown) {
    const state = glState as LiquidWaveGLState;
    gl.deleteProgram(state.program);
    gl.deleteVertexArray(state.vao);
    gl.deleteBuffer(state.vbo);
    gl.deleteBuffer(state.ibo);
  },
};
```

`useKineticStore.ts`는 폰트 비동기 로드 완료 시점마다 요청 당시 `id`와 현재 스토어의 `get().fontId`를 비교해 뒤늦게 도착한 이전 폰트 응답이 최신 선택을 덮어쓰지 않도록 막습니다.

```ts
// src/features/kinetic-engine/store/useKineticStore.ts
    try {
      const loaded = await loadKineticFont(id);
      if (get().fontId === id) {
        set({
          font: loaded,
          loadedFontId: id,
          isFontLoading: false,
          isFontFailed: false,
        });
      }
    } catch {
      if (get().fontId === id) {
        set({
          isFontLoading: false,
          isFontFailed: true,
        });
      }
    }
```

### 3.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 `RenderLoop`와 `WebGL2RenderingContext` 리소스 생성·삭제 메서드를 래핑 계측하는 모의 컨텍스트를 구성해, (1) 파라미터 변경 시 `initGL` 미재호출, (2) 아웃라인 변경·2D 전환·`dispose()` 호출 시 GPU 리소스(program/VAO/VBO/IBO) 누수 `0`건 유지, (3) `glitch` 1회 오프스크린 `WeakMap` 캐시 및 `magnetic` 감쇠 스프링(`stiffness=0.3`, `damping=0.5`) 수렴을 Node.js v24에서 검증합니다.

```ts
import assert from "node:assert/strict";

// --- 1. GPU 리소스 래핑 계측 WebGL2 모의 컨텍스트 & RenderLoop 검증 ---
interface TrackedGL {
  alivePrograms: Set<number>;
  aliveVaos: Set<number>;
  aliveBuffers: Set<number>;
  initCount: number;
  createProgram: () => number;
  deleteProgram: (p: number) => void;
  createVertexArray: () => number;
  deleteVertexArray: (v: number) => void;
  createBuffer: () => number;
  deleteBuffer: (b: number) => void;
  activeHandleCount: () => number;
}

function createTrackedGL(): TrackedGL {
  let seq = 1;
  const alivePrograms = new Set<number>();
  const aliveVaos = new Set<number>();
  const aliveBuffers = new Set<number>();
  return {
    alivePrograms,
    aliveVaos,
    aliveBuffers,
    initCount: 0,
    createProgram: () => { const id = seq++; alivePrograms.add(id); return id; },
    deleteProgram: (p) => { alivePrograms.delete(p); },
    createVertexArray: () => { const id = seq++; aliveVaos.add(id); return id; },
    deleteVertexArray: (v) => { aliveVaos.delete(v); },
    createBuffer: () => { const id = seq++; aliveBuffers.add(id); return id; },
    deleteBuffer: (b) => { aliveBuffers.delete(b); },
    activeHandleCount: () => alivePrograms.size + aliveVaos.size + aliveBuffers.size,
  };
}

interface Outline { text: string }
interface EffectDef {
  id: string;
  renderTarget: "canvas2d" | "webgl";
  initGL?: (gl: TrackedGL, outline: Outline) => { program: number; vao: number; vbo: number; ibo: number };
  renderGL?: (gl: TrackedGL, state: { program: number; vao: number; vbo: number; ibo: number }, params: Record<string, number>, t: number) => void;
  disposeGL?: (gl: TrackedGL, state: { program: number; vao: number; vbo: number; ibo: number }) => void;
  drawFrame?: (outline: Outline, params: Record<string, number>, t: number) => void;
}

class MiniRenderLoop {
  private effect: EffectDef | null = null;
  private outline: Outline | null = null;
  private params: Record<string, number> = {};
  private gl: TrackedGL | null = null;
  private glState: { program: number; vao: number; vbo: number; ibo: number } | null = null;
  private callbacks = new Map<number, (time: number) => void>();
  private nextHandle = 1;
  private frameHandle: number | null = null;
  private startTime = 0;

  attachWebGL(gl: TrackedGL) { this.gl = gl; }

  setScene(effect: EffectDef, outline: Outline, params: Record<string, number>) {
    const unchanged = this.effect === effect && this.outline === outline;
    if (!unchanged) this.releaseGL();
    this.effect = effect;
    this.outline = outline;
    this.params = params;
    if (!unchanged && effect.renderTarget === "webgl" && this.gl && effect.initGL) {
      this.glState = effect.initGL(this.gl, outline);
    }
  }

  start(now = 0) {
    this.startTime = now;
    const tick = (time: number) => {
      if (this.effect && this.outline) {
        const t = (time - this.startTime) / 1000;
        if (this.effect.renderTarget === "webgl" && this.gl && this.glState) {
          this.effect.renderGL?.(this.gl, this.glState, this.params, t);
        } else {
          this.effect.drawFrame?.(this.outline, this.params, t);
        }
      }
      const h = this.nextHandle++;
      this.frameHandle = h;
      this.callbacks.set(h, tick);
    };
    const h = this.nextHandle++;
    this.frameHandle = h;
    this.callbacks.set(h, tick);
  }

  tickFrame(time: number) {
    const pending = [...this.callbacks.entries()];
    this.callbacks.clear();
    for (const [, cb] of pending) cb(time);
  }

  dispose() {
    if (this.frameHandle !== null) {
      this.callbacks.delete(this.frameHandle);
      this.frameHandle = null;
    }
    this.releaseGL();
  }

  private releaseGL() {
    if (this.glState && this.gl && this.effect?.disposeGL) {
      this.effect.disposeGL(this.gl, this.glState);
    }
    this.glState = null;
  }
}

const gl = createTrackedGL();
let renderedT = -1;
const liquidWave: EffectDef = {
  id: "liquid-wave",
  renderTarget: "webgl",
  initGL(g) {
    g.initCount++;
    return {
      program: g.createProgram(),
      vao: g.createVertexArray(),
      vbo: g.createBuffer(),
      ibo: g.createBuffer(),
    };
  },
  renderGL(_g, _s, _p, t) { renderedT = t; },
  disposeGL(g, s) {
    g.deleteProgram(s.program);
    g.deleteVertexArray(s.vao);
    g.deleteBuffer(s.vbo);
    g.deleteBuffer(s.ibo);
  },
};
const gradientFill: EffectDef = { id: "gradient-fill", renderTarget: "canvas2d", drawFrame() {} };

const loop = new MiniRenderLoop();
loop.attachWebGL(gl);
const outlineA = { text: "A" };
const outlineAB = { text: "AB" };

loop.setScene(liquidWave, outlineA, { amplitude: 8 });
assert.equal(gl.activeHandleCount(), 4);
assert.equal(gl.initCount, 1);

// 1) 파라미터만 바뀌면 initGL을 재실행하지 않는다
loop.setScene(liquidWave, outlineA, { amplitude: 20 });
assert.equal(gl.initCount, 1);
assert.equal(gl.activeHandleCount(), 4);

// 2) 텍스트 입력(아웃라인 교체)을 10회 반복해도 GPU 핸들은 항상 4개만 유지
for (let i = 0; i < 10; i++) {
  loop.setScene(liquidWave, { text: `T${i}` }, { amplitude: 8 });
  assert.equal(gl.activeHandleCount(), 4);
}
assert.equal(gl.initCount, 11);

// 3) 프레임 스케줄러 진행 검증
loop.start(1000);
loop.tickFrame(1500);
assert.equal(renderedT, 0.5);

// 4) Canvas2D 이펙트로 전환 및 dispose() 시 핸들 0개 반납
loop.setScene(gradientFill, outlineAB, {});
assert.equal(gl.activeHandleCount(), 0);
loop.setScene(liquidWave, outlineAB, {});
assert.equal(gl.activeHandleCount(), 4);
loop.dispose();
assert.equal(gl.activeHandleCount(), 0);

// --- 2. 마그네틱 감쇠 스프링 수렴 안정성(stiffness=0.3, damping=0.5) ---
function springStep(pos: number, vel: number, target: number, stiffness: number, damping: number) {
  const nextVel = (vel + (target - pos) * stiffness) * damping;
  return { pos: pos + nextVel, vel: nextVel };
}
let pos = 0, vel = 0, maxPos = -Infinity;
for (let i = 0; i < 40; i++) {
  const step = springStep(pos, vel, 100, 0.3, 0.5);
  pos = step.pos;
  vel = step.vel;
  if (pos > maxPos) maxPos = pos;
}
assert.ok(maxPos > 100 && maxPos < 115);
assert.ok(Math.abs(pos - 100) < 0.01);
console.log("Chapter 3 RenderLoop GPU tracking, disposeGL & magnetic spring verified.");
```

### 3.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. WebGL2 컨텍스트 자체는 지원되지만, 라이브 캔버스에서 `initGL` 실행 중 셰이더 컴파일이나 프로그램 링크가 실패하면 어떻게 됩니까?**
>   **A.** `EffectGallery.tsx`는 `detectWebGL2Support()`로 WebGL2 컨텍스트 생성 실패를 사전에 막아 버튼을 비활성화합니다. 그러나 컨텍스트 생성 이후 `Canvas.tsx`의 `useEffect` 안 `setScene` → `initGL` 내부에서 `compileShader` 또는 `createProgram`이 예외를 던지면 현재 `RenderLoop.setScene`과 `Canvas.tsx`에는 `try/catch`나 React `ErrorBoundary`가 없어 화면 오류로 전파됩니다. 이 부분은 향후 `setScene`에 실패 상태 콜백을 두고 Canvas2D 폴백 안내를 띄우는 방식으로 보강할 수 있습니다.
> - **Q. `RenderLoop`이 `prefers-reduced-motion: reduce`일 때도 계속 도는 이유는 무엇입니까?**
>   **A.** `globals.css` 주석에 명시된 대로, 커스텀 커서·마그네틱 호버·스크롤 패럴랙스처럼 장식용 UI 크롬 모션은 `prefers-reduced-motion`에서 비활성화하지만, 키네틱 캔버스 이펙트 애니메이션(색상 회전·파형 위상·글리치)은 사용자가 직접 선택해 감상하는 핵심 콘텐츠이므로 의도적으로 정지 대상에서 제외했습니다.

---

<a id="ch4-export-worker-transparent-gif-deploy"></a>
## 4장. PNG/투명 GIF 내보내기 워커 파이프라인, Transferable 무복사 이관과 정적 배포·E2E 검증

### 4.1 문제 정의와 기저 런타임·시스템 원리

키네틱 엔진의 최종 산출물은 고해상도 PNG와 투명 배경 애니메이션 GIF입니다. 이를 브라우저 단독으로 생성·배포할 때 다섯 가지 시스템 문제가 발생합니다.

1. **래스터 확대 방지와 일회용 WebGL 컨텍스트 한도(`png-export.ts`):** `800×280` 화면 캔버스를 단순히 `drawImage`로 `1920×1080`에 확대하면 글자 외곽선이 깨집니다. `exportPng`는 `computeExportFontSize(size.width)`(`120 × exportWidth / 800`)로 폰트 크기를 비례 확장해 `extractGlyphOutline`과 `centerOutline`부터 다시 계산합니다. 또한 `webgl` 이펙트 내보내기 시 임시 `<canvas>`의 WebGL2 컨텍스트를 가비지 컬렉션에 맡기면 브라우저의 페이지당 활성 WebGL 컨텍스트 상한에 부딪혀 라이브 프리뷰 캔버스의 컨텍스트가 강제 손실될 수 있습니다. 따라서 컨텍스트 획득 직후 `releaseGL` 클로저를 등록해 `initGL`/`renderGL` 예외(`catch`)와 `canvas.toBlob` 콜백 양쪽에서 `disposeGL`과 `releaseWebGLContext`(`gl.getExtension("WEBGL_lose_context")?.loseContext()`)를 즉시 호출합니다.
2. **메인 스레드 캡처 vs Web Worker 인코딩 분리 및 `setTimeout(0)` 양보(`gif-export.ts`):** GIF는 `800×280`, `15fps`, `2초`(`30프레임`) 애니메이션입니다. 이 30프레임의 팔레트 양자화와 LZW 인코딩을 메인 스레드에서 실행하면 수백 밀리초 이상 UI와 라이브 캔버스가 동결됩니다. 반대로 프레임 렌더링까지 워커로 옮기려면 모든 Canvas2D/WebGL2 이펙트 코드를 `OffscreenCanvas` 전용으로 재작성해야 합니다. 따라서 프레임 그리기는 메인 스레드에서 수행하되 프레임당 `await yieldToMainThread()`(`setTimeout(resolve, 0)`)로 이벤트 루프를 양보해 라이브 프리뷰와 UI를 살려 두고(`rAF`를 쓰지 않아 백그라운드 탭에서도 내보내기가 멈추지 않음), 무거운 양자화·LZW 압축만 `gif-encode.worker.ts`로 분리했습니다. 또한 WebGL `gl.readPixels`는 하단-상단 역순으로 픽셀을 읽어 수동 행 뒤집기가 필요하므로, 별도 2D `captureCanvas`에 `captureCtx.drawImage(sourceCanvas, 0, 0)`으로 그린 뒤 `getImageData`를 호출해 Canvas2D와 WebGL2의 방향을 단일 경로로 통일했습니다.
3. **`ArrayBuffer` `Transferable` 무복사 소유권 이전과 30초 워커 타임아웃:** 30프레임의 RGBA 픽셀 버퍼는 장당 `800 × 280 × 4 = 896,000B`로 합계 약 `26.88MB`에 달합니다. 이를 일반 `postMessage(request)`로 구조적 복제하면 메인 스레드와 워커 사이에 27MB 복사가 발생합니다. `worker.postMessage(request, request.frames)`처럼 두 번째 인자에 각 프레임의 `ArrayBuffer`를 전달하면 복사 없이 메모리 소유권만 이전됩니다(메인 측 버퍼는 detached 상태가 됨). 결과 GIF 바이트 역시 워커가 `ctx.postMessage({ ok: true, bytes: arrayBuffer }, [arrayBuffer])`로 소유권을 되돌려줍니다. 또한 워커 내부 예외(`{ ok: false, error }`), 워커 런타임 오류(`onerror`), 응답 없음(`30_000ms` 타이머 → `worker.terminate()`) 세 경로를 모두 `reject`로 수렴시켜 `ExportPanel.tsx`의 `"인코딩 중"` 잠금을 해제하며, `ExportPanel.tsx`는 단일 `phase` 상태로 PNG와 GIF 버튼의 동시 실행을 상호 배제합니다.
4. **`rgb565` 알파 손실 검은 사각형 결함과 `rgba4444 + oneBitAlpha` 투명 인덱스 매핑:** `gifenc`의 `quantize()`/`applyPalette()`는 `format`을 지정하지 않으면 기본값인 `'rgb565'`를 사용합니다. `rgb565`는 알파 채널을 완전히 무시하므로 투명하게 비워 둔 배경 픽셀 `RGBA(0, 0, 0, 0)`을 RGB `(0, 0, 0)` 검은색으로 양자화해 글자 뒤가 검은 사각형으로 출력되는 결함이 발생했습니다(PNG 비교로 확인). 이를 해결하기 위해 프레임마다(`gradient-fill`처럼 매 프레임 색상이 회전하므로 전역 팔레트 공유 불가) `quantize(rgba, maxColors, { format: "rgba4444", oneBitAlpha: true })`와 `applyPalette(rgba, palette, "rgba4444")`를 호출하고, `palette.findIndex(([, , , a]) => a === 0)`로 투명 팔레트 인덱스를 찾아 `writeFrame`의 `transparent`와 `transparentIndex`에 전달합니다.
5. **Cloudflare Workers 정적 배포 및 Playwright E2E:** `package.json`은 `next build --webpack`으로 `new URL("./worker/gif-encode.worker.ts", import.meta.url)` 워커 번들을 `out/`에 생성하며, CI `e2e` job이 `serve -l 3200 out` 위에서 Desktop Chrome과 Pixel 7 에뮬레이션으로 PNG 8바이트 시그니처, GIF `GIF89a` + `>5KB` 바이트, 버튼 상호 배제, 폰트 503 실패·복구·재선택, 가짜 Worker `onerror`, `webgl2` `null` 비활성화를 검증합니다. 통과한 `out/` 아티팩트는 재빌드 없이 `deploy` job으로 전달되어 `wrangler@4.146.0 deploy`(`not_found_handling = "404-page"`)로 올라가고, 직후 `/`, `/kinetic`, `/fonts/space-grotesk/source.ttf` 200 응답 및 없는 경로 404 응답 스모크 테스트를 수행합니다.

### 4.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

PNG 진행률은 `canvas.toBlob()`이 내부 퍼센트를 노출하지 않기 때문에 임의 타이머로 가짜 퍼센트를 만드는 대신 실제 체크포인트(`preparing` → `rendering` → `encoding` → `done`)만 전달합니다. GIF는 `gifenc`의 프레임별 로컬 컬러 테이블과 `rgba4444` 1비트 알파 양자화를 결합해 색상 변화와 투명 배경을 동시에 유지합니다.

```ts
// src/features/kinetic-engine/export/worker/gif-encode.worker.ts
      const palette = quantize(rgba, maxColors, {
        format: "rgba4444",
        oneBitAlpha: true,
      });
      const indexed = applyPalette(rgba, palette, "rgba4444");
      const transparentIndex = palette.findIndex(([, , , a]) => a === 0);
      encoder.writeFrame(indexed, width, height, {
        palette,
        delay: delayMs,
        repeat: 0,
        transparent: transparentIndex !== -1,
        transparentIndex: transparentIndex === -1 ? 0 : transparentIndex,
      });
```

메인 스레드 `gif-export.ts`는 WebGL 캡처 루프를 `try/finally`로 감싸 어떤 프레임에서 예외가 발생하더라도 GPU 리소스와 컨텍스트를 반납하고, 워커 통신은 30초 타이머와 `Transferable` 목록을 결합합니다.

```ts
// src/features/kinetic-engine/export/gif-export.ts
    try {
      glState = effect.initGL?.(gl, outline, params);
      for (let i = 0; i < frameCount; i++) {
        const t = i / fps;
        if (glState) effect.renderGL?.(gl, glState, params, t);
        captureCtx.clearRect(0, 0, width, height);
        captureCtx.drawImage(sourceCanvas, 0, 0);
        const imageData = captureCtx.getImageData(0, 0, width, height);
        frames.push(imageData.data.buffer);
        await yieldToMainThread();
      }
    } finally {
      if (glState) effect.disposeGL?.(gl, glState);
      releaseWebGLContext(gl);
    }
```

### 4.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 (1) `computeExportFontSize`, `sanitizeFilename`, `computeGifFrameCount`, `computeGifFrameDelayMs` 순수 계산, (2) `rgb565` 알파 손실 검은 사각형 결함 vs `rgba4444 + oneBitAlpha` 투명 인덱스 매핑 대조, (3) `structuredClone(..., { transfer })` 기반 `ArrayBuffer` 소유권 이전(`byteLength === 0` detached 확인) 및 워커 3대 종료 경로(`ok: true`, `ok: false`, 타임아웃), (4) WebGL 캡처 예외 시 `finally` 컨텍스트 반납 불변식을 Node.js v24에서 검증합니다.

```ts
import assert from "node:assert/strict";

// --- 1. 내보내기 해상도 스케일 · 파일명 정화 · GIF 타이밍 계산 ---
const computeExportFontSize = (exportWidth: number) => 120 * (exportWidth / 800);
const sanitizeFilename = (input: string) =>
  input.replace(/[^\p{L}\p{N} _-]/gu, "_").trim().slice(0, 50) || "untitled";
const computeGifFrameCount = (durationMs: number, fps: number) => Math.round((durationMs / 1000) * fps);
const computeGifFrameDelayMs = (fps: number) => 1000 / fps;

assert.equal(computeExportFontSize(1600), 240);
assert.equal(sanitizeFilename("A/B:한글"), "A_B_한글");
assert.equal(sanitizeFilename("   "), "untitled");
assert.equal(computeGifFrameCount(2000, 15), 30);
assert.ok(Math.abs(computeGifFrameDelayMs(15) - 66.6667) < 0.01);

// --- 2. rgb565 알파 손실 vs rgba4444 + oneBitAlpha 투명 인덱스 매핑 ---
type Rgba = [number, number, number, number];
function quantizeFrame(pixels: Uint8ClampedArray, format: "rgb565" | "rgba4444") {
  const palette: Rgba[] = [];
  const indexed = new Uint8Array(pixels.length / 4);
  const keyToIdx = new Map<string, number>();

  for (let i = 0, p = 0; i < pixels.length; i += 4, p++) {
    const r = pixels[i]!;
    const g = pixels[i + 1]!;
    const b = pixels[i + 2]!;
    const a = pixels[i + 3]!;
    // rgb565는 알파를 버려 투명(0,0,0,0)을 불투명 검정(0,0,0,255)으로 취급
    const entry: Rgba =
      format === "rgb565"
        ? [r & 0xf8, g & 0xfc, b & 0xf8, 255]
        : a < 128
          ? [0, 0, 0, 0] // oneBitAlpha 임계값 아래는 완전 투명 슬롯
          : [r & 0xf0, g & 0xf0, b & 0xf0, 255];
    const key = entry.join(",");
    let idx = keyToIdx.get(key);
    if (idx === undefined) {
      idx = palette.length;
      palette.push(entry);
      keyToIdx.set(key, idx);
    }
    indexed[p] = idx;
  }
  const transparentIndex = palette.findIndex(([, , , a]) => a === 0);
  return { palette, indexed, transparent: transparentIndex !== -1, transparentIndex };
}

// 2x1 픽셀: [투명 배경 (0,0,0,0), 빨간 글자 (255,0,0,255)]
const framePixels = new Uint8ClampedArray([0, 0, 0, 0, 255, 0, 0, 255]);
const buggyRgb565 = quantizeFrame(framePixels, "rgb565");
assert.equal(buggyRgb565.transparent, false);
assert.equal(buggyRgb565.transparentIndex, -1);
assert.deepEqual(buggyRgb565.palette[buggyRgb565.indexed[0]!]!, [0, 0, 0, 255]); // 검은 사각형 결함

const fixedRgba4444 = quantizeFrame(framePixels, "rgba4444");
assert.equal(fixedRgba4444.transparent, true);
assert.equal(fixedRgba4444.transparentIndex, 0);
assert.deepEqual(fixedRgba4444.palette[fixedRgba4444.indexed[0]!]!, [0, 0, 0, 0]);

// --- 3. Transferable 소유권 이전(detached) 및 워커 타임아웃 상태 머신 ---
const buf = framePixels.buffer.slice(0);
assert.equal(buf.byteLength, 8);
const transferred = structuredClone(buf, { transfer: [buf] });
assert.equal(buf.byteLength, 0); // 메인 스레드 소유권 분리(detached) 확인
assert.equal(transferred.byteLength, 8);

function runWithTimeout<T>(task: (signal: { aborted: boolean }) => Promise<T>, timeoutMs: number): Promise<T> {
  return new Promise((resolve, reject) => {
    const signal = { aborted: false };
    const timer = setTimeout(() => {
      signal.aborted = true;
      reject(new Error("GIF 인코딩 시간 초과"));
    }, timeoutMs);
    task(signal).then(
      (v) => { clearTimeout(timer); resolve(v); },
      (e) => { clearTimeout(timer); reject(e); },
    );
  });
}

await assert.rejects(
  () => runWithTimeout(() => new Promise(() => {}), 20),
  /GIF 인코딩 시간 초과/,
);

// --- 4. WebGL 캡처 예외 시 finally 리소스 & WEBGL_lose_context 반납 검증 ---
let glDisposed = false;
let contextLost = false;
function captureWithCleanup(shouldThrowOnFrame: boolean) {
  let glState: { id: number } | undefined;
  try {
    glState = { id: 1 };
    if (shouldThrowOnFrame) throw new Error("renderGL failure");
  } finally {
    if (glState) glDisposed = true;
    contextLost = true;
  }
}
assert.throws(() => captureWithCleanup(true), /renderGL failure/);
assert.equal(glDisposed, true);
assert.equal(contextLost, true);
console.log("Chapter 4 PNG/GIF alpha transparency, Transferable detachment & cleanup verified.");
```

### 4.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `next.config.ts`와 `package.json`에서 Turbopack 대신 `--webpack` 플래그를 강제하는 이유는 무엇입니까?**
>   **A.** `gif-export.ts`가 Web Worker를 `new Worker(new URL("./worker/gif-encode.worker.ts", import.meta.url))` 패턴으로 생성합니다. `package.json`의 `dev`와 `build` 모두 `--webpack`을 명시해 Next.js 16 환경에서 웹 워커 엔트리 번들링과 정적 export 산출물 경로 해석을 일관되게 유지하며, `playwright.production.config.ts`의 운영 빌드 E2E가 실제 `out/`에서 GIF 워커가 동작함을 검증합니다.
> - **Q. GIF 내보내기에서 반투명(alpha 1~254) 안티앨리어싱 픽셀은 어떻게 처리됩니까?**
>   **A.** GIF89a 사양 자체가 8비트 알파 블렌딩이 아닌 1비트 이진 투명도(특정 팔레트 인덱스 1개를 완전 투명으로 지정)만 지원합니다. 따라서 `rgba4444 + oneBitAlpha` 양자화는 불투명 영역과 완전 투명 배경(`a === 0`)의 경계를 깔끔하게 분리하지만, 글자 외곽선의 반투명 안티앨리어싱 픽셀은 임계값 기준으로 투명이 되거나 불투명 엣지로 굳어질 수 있습니다. 반투명 그라데이션이 필요한 정지 이미지는 8비트 알파 채널을 보존하는 PNG 내보내기를 사용합니다.

---

<a id="appendix-subsystem-cheatsheet"></a>
## 부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표

| 서브시스템 | 핵심 불변식 | 대표 장애 조건 및 방어 | 채택 설계 · 기각 대안 |
| :--- | :--- | :--- | :--- |
| **18종 유니코드 변환기 (`1장`)** | `for...of` 코드포인트 순회, 연속 오프셋 + BMP `holes` 분리, `buildRegistry` 중복 ID 0건 | UTF-16 서로게이트 절단(`split("")`), BMP 예외 슬롯 두부 문자, 320px Zalgo 넘침(`1,007px`) → `String.fromCodePoint`, `holes` 맵, `[overflow-wrap:anywhere]`, `Copy failed` 표시 | 수식 오프셋 + 예외 테이블 분리 (`18`종 전체 수작업 문자열 리터럴 표 기각) |
| **폰트 로더 · 기하 분할 (`2장`)** | 40종 TTF `getPath` CI 전수 통과, Single-Flight 중복 `fetch` 0건 및 `unhandledRejection` 0건, `\|signedArea\|` 구멍 귀속 | WOFF2 Brotli 미지원, `GSUB lookupType 6` 예외, `promise.finally()` 복제 거부 누수 → WOFF2/TTF 역할 분리, `QueryClient`/`then(clear, clear)` + 60s 타임아웃, `font-catalog.test.ts` | WOFF2 + TTF 이원 호스팅 & `earcut` 삼각분할 (WASM Brotli/HarfBuzz, 스텐실 2패스 기각) |
| **4종 이펙트 · GPU 수명 (`3장`)** | `this.effect === effect && this.outline === outline`일 때 `initGL` 생략, 교체/언마운트 직전 `disposeGL` 호출 | 타이핑마다 `program`/`VAO`/`VBO`/`IBO` 누적 누수, `preserveDrawingBuffer: false` 스냅샷 공백, SSR WebGL2 불일치 → `releaseGL()`, `preserveDrawingBuffer: true`, `useSyncExternalStore` | 이중 `<canvas>` + `RenderLoop` ref 격리 + `disposeGL` 훅 (이펙트별 컨텍스트 재생성 기각) |
| **PNG/GIF 워커 · 배포 (`4장`)** | 30프레임 `setTimeout(0)` 양보, `Transferable` 무복사 소유권 이전, `rgba4444 + oneBitAlpha`, `finally` `WEBGL_lose_context` | `rgb565` 알파 손실 검은 사각형, 워커 응답 대기 무한 행, 일회용 WebGL 컨텍스트 한도 고갈 → `rgba4444` + 투명 인덱스, 30s 타임아웃, `out/` 무재빌드 승격 + `curl` 스모크 | 메인 스레드 캡처 + Web Worker `gifenc` 인코딩 (`OffscreenCanvas` 전체 이관·메인 스레드 인코딩 기각) |
