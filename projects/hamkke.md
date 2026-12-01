# Hamkke — 장거리 커플을 위한 2인 전용 공간 격리, 다중 시간대·비행 추정 및 크로스플랫폼 컴플라이언스 아키텍처

서로 다른 시간대와 대륙에 떨어져 지내는 2인 커플이 하나의 공유 공간(`Space`) 안에서 현지 시각, 태양시 기반 하늘, 비행 진행 상태, 대화, 추억, 위치 공유, 구독 상태를 안전하게 동기화하는 풀스택 웹(Next.js 16 + tRPC v11 + PostgreSQL) 및 Android(Capacitor + Kotlin) 시스템의 설계 원리와 검증 체계를 다룹니다.

> **기준 저장소:** `hamkke` (`main` @ `a0404c5`) · **기술 스택:** TypeScript 5, Next.js 16(App Router), React 19, tRPC v11, Prisma 7, PostgreSQL(Supabase), Supabase Realtime, Cloudflare R2, Stripe, Firebase Cloud Messaging, Capacitor 8(Android/Kotlin/Jetpack Glance) · **연관 이론 단권:** [스토리지 엔진 · 데이터 파이프라인](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies), [시스템 보안 · 샌드박싱](../cs/systems/05-security-and-sandboxing.md#oauth21-pkce-oidc-and-passkey), [Node.js / NestJS 백엔드](../web/nodejs-nestjs.md#concurrency-idempotency-key-and-cas-update), [React / Next.js 프론트엔드](../web/react-nextjs.md#streaming-ssr-selective-hydration-mismatch)

## 이 문서의 사용법

- **선행·타 문서 경계:** 본 단권은 PostgreSQL 트랜잭션 격리([스토리지 엔진 · 데이터 파이프라인](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies)), 조건부 `UPDATE` 기반 원자적 상태 전이([Node.js / NestJS 백엔드](../web/nodejs-nestjs.md#concurrency-idempotency-key-and-cas-update)), SSR 하이드레이션 일치([React / Next.js 프론트엔드](../web/react-nextjs.md#streaming-ssr-selective-hydration-mismatch)), 업로드·웹훅 보안([OWASP 웹 보안 방어선](../practice/ts/07-security-owasp-and-web-defense.md#ch5-upload-magic-csp-oauth-one-time-code)) 원리가 하나의 2인 전용 프로덕션 아키텍처 안에서 어떻게 결합되는지 추적합니다.
- **적용 언어 배정 근거:** 저장소 코어 로직과 서버/클라이언트 계층은 TypeScript로 작성되어 있으며, Android 네이티브 브리지(`AlternativeBillingPlugin`, `HamkkeWidget`)만 Kotlin/Java로 분리되어 있습니다. 각 장의 실행 검증(`N.3`)은 외부 의존성 없이 Node.js v24 네이티브 TypeScript 실행(`node:assert/strict`, `node:crypto`, `node:http`)으로 불변식을 재현합니다.
- **읽는 법:** `0장`에서 의도적 범위 절삭과 저장소 전 파일 매핑을 먼저 확인한 뒤, `1~7장`에서 인증·인가 → 실시간·도메인 → 비행·기상 → 시간대·상태·다국어 → 위치정보법 → 결제·스토리지 → 관측성·배포 순으로 기저 원리와 경계 코드를 대조하며 읽습니다.

## 목차

- [0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식](#ch0-architecture-and-module-map)
- [1장. 2인 공간 격리, 원자적 페어링 잠금 및 전 테이블 RLS 방어선](#ch1-space-isolation-rls-ratelimit)
- [2장. ES256 공간 토큰, 토픽 분리형 Realtime RLS 및 비동기 도메인 불변식](#ch2-realtime-tokens-and-domain-invariants)
- [3장. 탑승권 BCBP PII 즉시 폐기 파서, 대권 비행 추정 및 태양시 하늘](#ch3-bcbp-great-circle-solar-sky)
- [4장. 순수 시간대 오프셋 하이드레이션, Provider 스코프 상태 격리 및 무라우트 다국어](#ch4-timezone-hydration-stores-i18n)
- [5장. 위치정보법(LBS) 동의·즉시 파기 원자성, 1시간 버킷 업서트 및 지오펜스](#ch5-lbs-compliance-geofence-meetup)
- [6장. Advisory Lock 구독 직렬화, Google Play 대체 결제·Glance 위젯 및 R2 승격](#ch6-billing-play-widget-r2)
- [7장. 전 런타임 PII 스크러빙, 로컬 Stripe 시뮬레이터 및 무중단 승격 배포](#ch7-observability-stripe-sim-deploy)
- [부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표](#appendix-subsystem-cheatsheet)

---

<a id="ch0-architecture-and-module-map"></a>
## 0장. 시스템 조감도, 전 모듈 매핑 및 핵심 불변식

### 0.1 해결하려는 문제와 의도적 범위 절삭

장거리 연애 커플을 위한 2인 전용 애플리케이션은 일반 소셜 네트워크나 다자간 메신저와 달리 **"정확히 두 사람(`Space` 당 최대 2인)에게만 폐쇄된 실시간 공유 상태"**와 **"시차·이동·위치 규제를 아우르는 생활 맥락 동기화"**를 동시에 충족해야 합니다. 단순한 1:1 채팅 앱과 달리 이 문제 공간에서는 다음 네 가지 구조적 긴장이 발생합니다.

1. **서버리스 환경에서의 저비용·무상태 실시간 격리:** 상주형 WebSocket 브로커나 Redis 클러스터 없이 Vercel 서버리스(Next.js 16)와 Supabase PostgreSQL/Realtime만으로 2인 공간 격리, 슬라이딩 윈도우 레이트 리밋, 실시간 Broadcast/Presence 권한 통제를 모두 달성해야 합니다.
2. **비신뢰 경계에서의 법적·물리적 데이터 보호:** 한국 위치정보법(제16조 제2항 이용·제공 사실 확인자료 6개월 이상 보관, 제19조 동의·30일 모아 통보), Google Play 한국 대체 결제(Alternative Billing Only 및 24시간 내 개발자 API 보고), 탑승권 바코드 PII 비저장, Sentry 오류 리포트 PII 스크러빙, 영구 공개 URL 없는 R2 서명 미디어가 런타임 구조에 내장되어야 합니다.
3. **다중 시간대·이종 런타임의 결정론적 일관성:** 서로 다른 IANA 타임존(서머타임 포함)과 브라우저·Node.js ICU 데이터 차이, Playwright `ClockDate` 가짜 시계 환경에서도 SSR HTML과 클라이언트 첫 렌더가 정확히 일치해야 하며, 한영 개별 언어 선택과 한국어 동적 조사가 푸시 알림까지 일관되게 적용되어야 합니다.
4. **무료 외부 데이터 및 고정비 억제:** 유료 실시간 항공 레이더 API, 상주형 크론 워커, 유료 Redis 없이도 탑승권 바코드(IATA BCBP) + 번들 공항 좌표(`airports.json`) + 구면 선형 보간(Slerp)으로 비행 진행을 추정하고, 쓰기 시점 정리(write-time compaction/cleanup)와 R2 수명 주기 규칙으로 백그라운드 스케줄러를 대체합니다.

이를 위해 프로젝트 초기 단계에서 다음 범위를 의도적으로 절삭(Scope Cut)했습니다.

- **다자간 그룹·공개 프로필·검색 절삭:** 모든 공간은 `SpaceStatus`(`pending` → `active`) 전이를 단 한 번만 거치며 공개 가입이나 친구 추천 없이 6자리 초대코드로 두 명만 연결됩니다.
- **백그라운드 상시 위치 추적 절삭:** Android 14+ 실기기 검증에서 `ACCESS_BACKGROUND_LOCATION` 없이 포그라운드 서비스 승격이 조용히 실패하는 제약을 확인하고, `backgroundTitle`/`backgroundMessage`를 비워 앱이 열려 있을 때(`visibility` 포그라운드)만 위치를 수집하는 옵트인 모델로 범위를 고정했습니다.
- **유료 항공편 실시간 텔레메트리 및 트랜스코딩 절삭:** 유료 항공 API 대신 예정/수동 실제 시각과 대권 경로로 비행 위치를 추정하며, R2 미디어는 서버 트랜스코딩 없이 파일 크기 상한(사진 10MB, 음성 5MB, 영상 100MB)과 `Content-Type` 메타데이터 검증만 거쳐 클라이언트에서 R2로 직접 PUT합니다.

### 0.2 전체 시스템 아키텍처와 데이터·제어 흐름

```mermaid
flowchart TB
  subgraph Client["클라이언트 계층 (Web / PWA & Android Capacitor)"]
    WEB["Next.js App Router UI<br/>(우리 / 대화 / 기억 + 시트)"]
    STORES["Provider-Scoped Vanilla Zustand<br/>(Realtime / Presence / Location / Unsealed)"]
    BCBP["브라우저 BarcodeDetector<br/>IATA BCBP PII 폐기 파서"]
    AND["Android 네이티브 브리지<br/>AlternativeBillingPlugin + Jetpack Glance 위젯"]
  end

  subgraph EdgeServer["Next.js 16 on Vercel (Serverless)"]
    AUTH["Auth.js v5 (Google + Resend)<br/>magic-link-limit"]
    TRPC["tRPC v11 라우터 (21종)<br/>protectedProcedure → spaceProcedure"]
    REST["Route Handlers<br/>/api/health, /api/widget, /api/webhooks/stripe<br/>/firebase-messaging-sw.js"]
    SERVER["Server Services<br/>rate-limit, uploads, storage-quota<br/>location-provision, play-reporting, realtime-token"]
  end

  subgraph DataInfra["데이터 · 실시간 · 스토리지 · 외부 연동"]
    PG[("Supabase PostgreSQL<br/>Prisma 7 (max=5 풀), 전 테이블 RLS<br/>pg_advisory_xact_lock")]
    RT["Supabase Realtime<br/>space:{id} (Read) / space:{id}:presence (R/W)"]
    R2["Cloudflare R2<br/>pending/ → 정식 키 승격<br/>Presigned PUT/GET"]
    EXT["외부 서비스<br/>Stripe (+ stripe-sim.mjs) / Google Play API<br/>FCM / Open-Meteo / Resend / Sentry"]
  end

  WEB --> STORES
  WEB & AND --> AUTH & TRPC & REST
  BCBP --> TRPC
  STORES -- "ES256 space_id JWT" --> RT
  WEB -- "Presigned PUT (Direct)" --> R2
  TRPC & REST --> SERVER
  SERVER --> PG
  SERVER -- "httpSend (Secret Key)" --> RT
  SERVER -- "Head/Copy/Delete" --> R2
  SERVER --> EXT
```

### 0.3 코드베이스 전 모듈·기능 → 수록 장 전수 매핑표

저장소(`hamkke` @ `a0404c5`)의 tRPC 라우터 21종, 서버 도메인 모듈, 공유 순수 라이브러리, App Router 경로·UI, i18n/법률 모듈, Prisma 스키마·마이그레이션 32건, Android 네이티브 코드, E2E·하네스·CI 스크립트를 누락 없이 수록 장에 1:1로 매핑합니다.

| 디렉터리 / 모듈 | 포함 파일 및 핵심 심볼 | 담당 기능 | 수록 장 |
| :--- | :--- | :--- | :---: |
| `src/server/trpc/` (코어) | `init.ts` (`protectedProcedure`, `spaceProcedure`), `context.ts` (`createTRPCContext`), `routers/_app.ts` (`appRouter`) | 세션·공간 멤버십 검증, 전역 변경 요청 제한, 컨텍스트 조립 및 21개 라우터 결합 | [1장](#ch1-space-isolation-rls-ratelimit) |
| `src/server/trpc/routers/` (인가·계정) | `health.ts`, `pairing.ts`, `profile.ts` | 헬스/세션 확인, 초대코드 발급·원자적 수락, 타임존·언어·기기 언어 동기화 | [1장](#ch1-space-isolation-rls-ratelimit), [4장](#ch4-timezone-hydration-stores-i18n) |
| `src/server/trpc/routers/` (실시간·소통) | `realtime.ts`, `chat.ts`, `touch.ts`, `push.ts` | ES256 공간 토큰 발급, 텍스트·미디어 메시지 및 읽음 처리, 터치 알림, FCM 토큰 등록 | [2장](#ch2-realtime-tokens-and-domain-invariants) |
| `src/server/trpc/routers/` (공유 기억·질문) | `moment.ts`, `calendar.ts`, `anniversary.ts`, `countdown.ts`, `capsule.ts`, `question.ts`, `streak.ts` | 사진·영상 피드, 공유 일정, 기념일, 디데이, 서버 개봉 시각 강제 캡슐, 블라인드 일일 질문, 연속 대화 일수 | [2장](#ch2-realtime-tokens-and-domain-invariants), [6장](#ch6-billing-play-widget-r2) |
| `src/server/trpc/routers/` (홈·비행·날씨) | `home.ts` (`summary`, `widget`), `flight.ts`, `weather.ts` | 첫 렌더 요약 및 Android 위젯 API, 공항 검색·항공편 CRUD·착륙 캡슐 연동, Open-Meteo 날씨 조회 | [3장](#ch3-bcbp-great-circle-solar-sky), [6장](#ch6-billing-play-widget-r2) |
| `src/server/trpc/routers/` (위치·결제) | `location.ts`, `geofence.ts`, `meetup.ts`, `billing.ts` | LBS 동의·전송·제공 기록, 지오펜스 재진입 감지, 만남 지도 핀, 공간 구독 및 사용량 조회 | [5장](#ch5-lbs-compliance-geofence-meetup), [6장](#ch6-billing-play-widget-r2) |
| `src/server/` (보안·인프라) | `rate-limit.ts`, `request-limits.ts`, `magic-link-limit.ts`, `pairing/invite-code.ts`, `pairing/rate-limit.ts`, `pairing/current-status.ts`, `db-security.test.ts`, `account-deletion.ts` | DB 슬라이딩 윈도우 레이트 리밋, 매직링크/초대코드 선예약·반환, 전 테이블 RLS 강제 검증, 탈퇴 시 구독 해지·R2·DB 연쇄 파기 | [1장](#ch1-space-isolation-rls-ratelimit) |
| `src/server/` (도메인 서비스) | `realtime-token.ts`, `location-provision.ts`, `storage-quota.ts`, `uploads.ts`, `play-reporting.ts` | ES256 JWT 서명, 1시간 버킷 LBS 제공 기록, 저장 용량 이중 검증, `pending/` 검증·승격 잠금, Play RS256 보고 | [2장](#ch2-realtime-tokens-and-domain-invariants), [5장](#ch5-lbs-compliance-geofence-meetup), [6장](#ch6-billing-play-widget-r2) |
| `src/lib/` (DB·실시간·푸시·오류) | `prisma.ts`, `supabase/{browser,server,channels,broadcast}.ts`, `push.ts`, `push-availability.ts`, `push-client.ts`, `push-native.ts`, `firebase-{admin,client}.ts`, `sentry-scrub.ts`, `sentry-options.ts`, `report-error.ts`, `base-url.ts` | `max: 5` PrismaPg 풀, Realtime 클라이언트·브로드캐스트, 수신자 언어 FCM 발송·만료 토큰 정리, 전 런타임 Sentry PII 스크러버 | [1장](#ch1-space-isolation-rls-ratelimit), [2장](#ch2-realtime-tokens-and-domain-invariants), [7장](#ch7-observability-stripe-sim-deploy) |
| `src/lib/` (비행·기상·시간·거리) | `bcbp.ts`, `flight.ts`, `airports.ts`, `src/data/airports.json`, `geo.ts`, `sky.ts`, `weather.ts`, `weather-codes.tsx`, `timezone.ts`, `datetime.ts`, `relative-time.ts` | BCBP 바코드 파서, Slerp 대권 경로·날짜변경선 보정, 공항 DB 검색, Haversine 거리, 태양시 하늘, Open-Meteo 페처, `tzOffset` 순수 날짜·수면 추정 | [3장](#ch3-bcbp-great-circle-solar-sky), [4장](#ch4-timezone-hydration-stores-i18n) |
| `src/lib/` (상태·UI·요금·스토리지) | `space-stores.ts`, `unsealed-capsules.ts`, `use-now.ts`, `use-hydrated.ts`, `presence.ts`, `josa.ts`, `chat-grouping.ts`, `context-cards.ts`, `daily-question.ts`, `streak.ts`, `plan.ts`, `plan-usage.ts`, `r2.ts`, `upload-limits.ts`, `upload-client.ts`, `stripe.ts`, `alternative-billing.ts`, `geofence.ts`, `location-native.ts`, `map-markers.ts`, `motion.ts`, `operator.ts`, `utils.ts` | 4종 바닐라 Zustand 스토어, `NowSeedProvider`, 받침 조사, 상황 카드, 무료·유료 플랜 한도, R2 S3Client, Stripe·Play 어댑터, 지오펜스 히스테리시스 | [2장](#ch2-realtime-tokens-and-domain-invariants), [4장](#ch4-timezone-hydration-stores-i18n), [5장](#ch5-lbs-compliance-geofence-meetup), [6장](#ch6-billing-play-widget-r2) |
| `src/i18n/` & `messages/` | `config.ts`, `resolve.ts`, `request.ts`, `request-locale.ts`, `server.ts`, `format.ts`, `use-format.ts`, `messages.ts`, `pseudo.ts`, `next-intl.d.ts`, `no-hardcoded.test.ts`, `messages/{ko,en}.json` | 무라우트 다국어 해석, 쿠키 기반 pseudo-locale, 한국어·영어 키 동등성 및 하드코딩 한글 게이트 | [4장](#ch4-timezone-hydration-stores-i18n) |
| `src/legal/` & `src/components/` | `legal/{index,slugs,types}.ts`, `{location,privacy,terms}.{ko,en}.ts`, `components/brand/*`, `components/ui/*` | 개인정보처리방침·이용약관·LBS 약관 한영 정본, 브랜드 일러스트·Radix/Vaul 기반 UI 컴포넌트 | [4장](#ch4-timezone-hydration-stores-i18n), [5장](#ch5-lbs-compliance-geofence-meetup) |
| `src/app/` & `src/auth.ts` | `auth.ts`, `layout.tsx`, `page.tsx`, `login/`, `onboarding/`, `account/`, `legal/[doc]/`, `home/` (`layout.tsx`, `us-scene.tsx`, `*-context.tsx`, `boarding-pass-scan.tsx` 등), `api/{auth,health,trpc,webhooks/stripe,widget}`, `firebase-messaging-sw.js/route.ts`, `instrumentation*.ts` | Auth.js v5 설정, 홈 레이아웃 Provider 조립, 라우트 핸들러, 동적 SW 환경 주입, Sentry 서버·클라이언트 초기화 | [1장](#ch1-space-isolation-rls-ratelimit), [2장](#ch2-realtime-tokens-and-domain-invariants), [4장](#ch4-timezone-hydration-stores-i18n), [6장](#ch6-billing-play-widget-r2), [7장](#ch7-observability-stripe-sim-deploy) |
| `prisma/` | `schema.prisma`, `prisma7.config.ts`, `migrations/20260925050927_user_space_auth` ~ `20261004101616_play_external_transaction` (32건) | 22개 모델(Space, User, Message, Touch, LocationProvision, PlayExternalTransaction 등) 및 RLS·토픽 정책 DDL | [1장](#ch1-space-isolation-rls-ratelimit), [2장](#ch2-realtime-tokens-and-domain-invariants), [5장](#ch5-lbs-compliance-geofence-meetup), [6장](#ch6-billing-play-widget-r2) |
| `android/` & `capacitor-shell/` | `MainActivity.java`, `billing/AlternativeBillingPlugin.kt`, `widget/{HamkkeWidget,WidgetFormat,WidgetRefresher,WidgetRepository,WidgetStrings}.kt`, `WidgetFormatTest.kt`, `capacitor.config.ts`, `capacitor-shell/index.html` | Capacitor 브리지 등록, Play Billing Library 9.1 한국 대체 결제, Jetpack Glance 위젯·TextClock·로그아웃 캐시 파기 | [6장](#ch6-billing-play-widget-r2) |
| `e2e/` & `scripts/` & `.github/` | `e2e/{core-flow,i18n,polish}.spec.ts`, `e2e/db.ts`, `scripts/stripe-sim.mjs`, `scripts/smoke-deploy.sh`, `scripts/{build-airports,check-r2-cors,check-realtime-private,generate-supabase-jwt-key,seed-dev-couple}.mts`, `scripts/harness/*`, `.github/workflows/ci.yml`, `vercel.json` | 2인 다중 타임존·가짜 시계·pseudo-locale E2E, 로컬 Stripe 시뮬레이터, 검증 하네스, `--skip-domain` 선빌드 및 `vercel promote` 배포 | [4장](#ch4-timezone-hydration-stores-i18n), [7장](#ch7-observability-stripe-sim-deploy) |

### 0.4 핵심 엔티티 및 상태 전이 불변식

`prisma/schema.prisma`에 정의된 22개 모델은 모두 `Space` 또는 `User`를 루트 소유 경계로 삼습니다. 이 시스템에서 절대 깨지면 안 되는 핵심 불변식은 다섯 가지입니다.

```mermaid
stateDiagram-v2
  [*] --> NoSpace: 로그인 완료 (user.spaceId = null)
  NoSpace --> PendingSpace: pairing.createInviteCode (6자리 TTL 24h)
  PendingSpace --> ActiveSpace: pairing.redeemInviteCode (UPDATE WHERE status='pending' count=1)
  NoSpace --> ActiveSpace: 파트너 초대코드 수락 완료
  PendingSpace --> PendingSpace: 만료 시 동일 Space에 코드 재발급
  ActiveSpace --> Deleted: accountDeletion.deleteSpace (구독 해지 → R2 → LocationPing → Space 삭제)
  Deleted --> NoSpace: 생존 파트너는 spaceId = null (재페어링 가능)
```

1. **공간 폐쇄성 불변식 (`Space` 멤버십 ≤ 2인):** `Space.status = 'active'` 전이는 `WHERE id = $1 AND status = 'pending'` 조건부 원자 갱신으로 단 한 번만 성공합니다. 이미 `spaceId`가 있는 사용자는 재입력이 차단되며, 모든 비즈니스 라우터는 `spaceProcedure`에서 `ctx.space.status === 'active'`를 강제합니다.
2. **채널 신뢰 분리 불변식 (`read` vs `write` 토픽):** 클라이언트가 보유하는 ES256 JWT는 `space_id` 클레임을 포함하며 `realtime.messages` RLS 정책에 의해 `space:{id}`(서버 전용 `Broadcast`)는 `SELECT`만 허용하고 `INSERT`는 `space:{id}:presence`에만 허용합니다.
3. **시간·좌표 비파괴 불변식:** DB의 모든 시각은 UTC로 저장하며, 비행·시차·수면·기념일 계산은 `tzOffset(timeZone, date)` 순수 오프셋 연산과 `getUTC*` 게터만 사용해 서버·브라우저·가짜 시계(`ClockDate`) 간 결과를 일치시킵니다. 탑승권 바코드(BCBP)의 성명·예약번호(PNR)·좌석은 파싱 직후 즉시 버립니다.
4. **법적 동의·제공 기록 원자성 불변식:** 위치 공유를 켤 때는 LBS 약관 동의(`consent === true`)가 필수이며 `locationConsentAt`을 기록합니다. 공유를 끄면 `locationConsentAt = null`, `LocationPing` 및 `LocationProvision` 전체 삭제가 즉시 실행됩니다.
5. **경제적 경합 직렬화 불변식:** 무료/프리미엄 업로드 등록(`uploads:{spaceId}`)과 결제 Checkout 생성(`checkout:{spaceId}`)은 각각 `pg_advisory_xact_lock` 트랜잭션 안에서 한도·중복 세션을 검증하고, 결제 완료 후 Play 앱 거래는 `PlayExternalTransaction.id`(= Stripe Invoice ID)로 멱등하게 Google Play API에 보고합니다.

---

<a id="ch1-space-isolation-rls-ratelimit"></a>
## 1장. 2인 공간 격리, 원자적 페어링 잠금 및 전 테이블 RLS 방어선

### 1.1 문제 정의와 기저 런타임·시스템 원리

대부분의 웹 서비스는 역할 기반 접근 제어(RBAC)나 행 단위 소유자 검사(`WHERE userId = session.userId`)를 각 서비스 메서드마다 반복 작성합니다. 그러나 장거리 커플 앱처럼 두 사람이 모든 데이터(대화, 추억, 일정, 캡슐, 항공편, 구독)를 공동 소유하는 도메인에서는 **"요청자가 활성 상태(`active`)인 특정 `Space`의 멤버인가"**라는 단일 규칙으로 권한 경계를 통합할 수 있습니다. 반면 이 단일 경계가 무너지거나 우회 경로가 열리면, 제3자가 타인의 2인 공간에 침입하거나 Supabase PostgREST Data API를 통해 테이블을 직접 조회할 위험이 생깁니다.

이 계층이 맞닥뜨리는 기저 시스템 문제는 네 가지입니다.

- **인가 누락과 3인 공간 경합(TOCTOU):** 두 명의 제3자가 만료 전 초대코드를 동시에 입력할 때 `SELECT status` 후 `UPDATE`하는 Check-Then-Act 패턴은 두 요청 모두 `pending`을 읽고 통과해 하나의 공간에 3명이 연결되는 이상 현상([스토리지 엔진 · 데이터 파이프라인](../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies))을 만듭니다.
- **레이트 리밋 동시성 우회와 정직한 사용자 잠금:** 6자리 초대코드(혼동 문자 `0/O/1/I/L`을 제외한 30개 문자 집합 `30^6 = 729,000,000` 조합)에 대한 무차별 대입(Brute-force)을 막으려면 먼저 실패 한도를 확인해야 하지만, 확인과 기록을 분리하면 동시 요청이 한도를 우회합니다. 반대로 시도 전에 기록을 먼저 넣되 정상 합류 시 해제하지 않으면 네트워크 지연 중 정당한 사용자가 잘못 차단될 수 있습니다.
- **ORM 우회 노출(Supabase Data API):** 서버 코드가 Prisma만 사용해 `public` 스키마에 접근하더라도, Supabase 프로젝트는 `public` 스키마를 `anon`/`authenticated` 역할의 PostgREST API로 기본 노출할 수 있습니다. 새 테이블 마이그레이션 시 RLS 활성화를 한 번만 빠뜨려도 전체 행이 외부에 읽힐 수 있습니다.
- **서버리스 커넥션 풀 고갈:** Vercel의 각 서버리스 함수 인스턴스가 기본 크기(10 이상)의 커넥션 풀을 잡으면 Supabase Free Session pooler(포트 5432)의 동시 클라이언트 상한에 즉시 도달해 전체 요청이 대기 타임아웃으로 실패합니다([Node.js / NestJS 백엔드](../web/nodejs-nestjs.md#db-tcp-connection-pool-and-timeouts)).

### 1.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) `protectedProcedure` → `spaceProcedure` 단일 인가 관문과 전역 변이 제한**

개별 라우터 내부에서 매번 `session.user.spaceId`를 조회하거나 `RBAC` 권한 테이블을 조인하는 대안을 기각하고, `src/auth.ts`에서 로그인 세션 객체에 `spaceId`를 직접 실어 둔 뒤 tRPC 미들웨어 체인(`src/server/trpc/init.ts`) 한 곳에서 인가를 완결합니다.

```ts
// src/server/trpc/init.ts
export const protectedProcedure = t.procedure.use(async ({ ctx, type, next }) => {
  if (!ctx.session?.user) {
    throw new TRPCError({ code: "UNAUTHORIZED" });
  }
  if (type === "mutation") {
    await consumeOrThrow(anyMutationCheck(ctx.session.user.id), ctx.locale);
  }
  return next({
    ctx: {
      session: { ...ctx.session, user: ctx.session.user },
    },
  });
});

export const spaceProcedure = protectedProcedure.use(async ({ ctx, next }) => {
  const spaceId = ctx.session.user.spaceId;
  if (!spaceId) {
    throw new TRPCError({ code: "FORBIDDEN", message: translator(ctx.locale)("errors.notPaired") });
  }

  const space = await prisma.space.findUnique({ where: { id: spaceId } });
  if (!space || space.status !== "active") {
    throw new TRPCError({
      code: "FORBIDDEN",
      message: translator(ctx.locale)("errors.spaceInactive"),
    });
  }

  return next({ ctx: { ...ctx, space } });
});
```

`protectedProcedure`는 모든 `mutation`에 대해 사용자당 10분 600회 전역 안전망(`anyMutationCheck`)을 먼저 통과시키고, 페어링(`pairing`)·프로필(`profile`)·푸시 토큰(`push`)·헬스(`health`)를 제외한 모든 도메인 라우터는 `spaceProcedure` 위에서만 정의되어 컨텍스트에 검증된 `ctx.space`를 주입받습니다.

**2) 초대코드 동시 수락 원자적 잠금과 선예약·반환 레이트 리밋**

별도 Redis 분산 락이나 `SERIALIZABLE` 트랜잭션 격리 수준을 도입해 재시도 로직을 떠안는 대신, PostgreSQL의 `pg_advisory_xact_lock(hashtext(...))`으로 동일 사용자·IP의 시도를 직렬화해 `RateLimitHit` 테이블에 **선예약(Reserve)**하고, 코드 검증 단계에서는 `Space.updateMany({ where: { id: space.id, status: "pending" }, data: { status: "active" } })`의 영향 행 수(`count`)를 확인하는 CAS(Compare-And-Swap) 패턴을 채택했습니다.

```ts
// src/server/trpc/routers/pairing.ts
      const attempt = await reserveInviteCodeAttempt(userId, ctx.ip, ctx.locale);
      let guessedWrong = false;
      const fail = (code: "NOT_FOUND" | "CONFLICT" | "PRECONDITION_FAILED", message: string) => {
        guessedWrong = true;
        return new TRPCError({ code, message });
      };

      let spaceId: string;
      try {
        const space = await prisma.space.findUnique({
          where: { inviteCode: input.code.toUpperCase() },
        });
        if (!space) throw fail("NOT_FOUND", translator(ctx.locale)("errors.inviteInvalid"));
        if (space.status !== "pending") throw fail("CONFLICT", translator(ctx.locale)("errors.inviteUsed"));
        if (space.inviteCodeExpiresAt < new Date()) {
          throw fail("PRECONDITION_FAILED", translator(ctx.locale)("errors.inviteExpired"));
        }

        spaceId = await prisma.$transaction(async (tx) => {
          const { count } = await tx.space.updateMany({
            where: { id: space.id, status: "pending" },
            data: { status: "active" },
          });
          if (count === 0) {
            throw new TRPCError({ code: "CONFLICT", message: translator(ctx.locale)("errors.inviteUsed") });
          }
          await tx.user.update({ where: { id: userId }, data: { spaceId: space.id } });
          return space.id;
        });
      } finally {
        if (!guessedWrong) await attempt.release();
      }
```

이 구조에서 두 가지 정교한 경계가 작동합니다.
- **실패만 남기는 선예약·해제:** `reserveInviteCodeAttempt`(`src/server/pairing/rate-limit.ts`)는 코드 조회 전 사용자(15분 5회)와 IP(1시간 20회) 한도를 `pg_advisory_xact_lock` 아래에서 검사하고 즉시 `RateLimitHit` 행을 생성합니다. 코드가 일치해 정상 페어링되거나 `updateMany` 경합(`count === 0`) 등 추측 오류가 아닌 사유로 중단되면 `finally` 블록의 `attempt.release()`가 예약 행을 삭제합니다. 잘못된 추측(`guessedWrong = true`)만 영구 기록으로 남아 무차별 대입을 억제합니다.
- **쓰기 시점 자가 정리(Zero-Cron Cleanup):** `src/server/rate-limit.ts`의 `recordHits`는 새 기록을 삽입할 때마다 `longest = Math.max(...check.limits.map((l) => l.windowMs))` 이전의 만료된 `RateLimitHit` 행을 `deleteMany`로 삭제하므로 별도 크론 워커 없이 테이블 비대화를 막습니다. 매직링크 발송(`src/server/magic-link-limit.ts`) 역시 Auth.js `sendVerificationRequest` 훅을 직접 감싸 이메일(15분 3회)·IP(1시간 10회) 한도를 강제합니다.

**3) 전 테이블 RLS 강제와 `db-security.test.ts` 회귀 게이트 및 풀 상한**

모든 비즈니스 쿼리가 서버 Prisma를 통해서만 실행되더라도 Supabase의 `public` 스키마 노출을 이중으로 봉쇄하기 위해, 마이그레이션 `20261001172802_lock_down_public_tables`는 `public` 스키마의 모든 테이블에 정책 없는 RLS를 켜고 `anon`/`authenticated` 역할의 스키마 권한과 기본 권한(`ALTER DEFAULT PRIVILEGES`)을 전부 회수했습니다.

```sql
-- prisma/migrations/20261001172802_lock_down_public_tables/migration.sql
DO $migration$
DECLARE
  t record;
BEGIN
  FOR t IN
    SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind = 'r'
  LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.relname);
  END LOOP;

  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon')
     AND EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    EXECUTE 'REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated';
    EXECUTE 'REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated';
    EXECUTE 'REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM anon, authenticated';
    EXECUTE 'ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM anon, authenticated';
    EXECUTE 'ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON SEQUENCES FROM anon, authenticated';
    EXECUTE 'ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM anon, authenticated';
  ELSE
    RAISE NOTICE 'anon/authenticated 역할 없음 — 권한 회수 건너뜀(로컬 Postgres)';
  END IF;
END
$migration$;
```

새 모델을 추가할 때 RLS 활성화를 누락하면 CI가 즉시 실패하도록 `src/server/db-security.test.ts`가 `pg_class.relrowsecurity`를 전수 검사합니다. 또한 서버리스 다중 인스턴스가 Session pooler 커넥션 한도를 넘지 않도록 `src/lib/prisma.ts`는 `new PrismaPg({ connectionString: process.env.DATABASE_URL, max: 5 })`로 풀 상한을 고정하고, 개발 환경에서는 `globalThis` 싱글턴으로 HMR 시 풀 누수를 막습니다.

### 1.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 외부 패키지 없이 `spaceProcedure` 인가, 동시 초대코드 경합 시 `count === 1` 원자적 상태 전이, 선예약 후 해제(release)를 포함한 슬라이딩 윈도우 레이트 리밋, 그리고 RLS 전수 검증 불변식을 표준 TypeScript로 재구현하고 검증합니다.

```ts
import assert from "node:assert/strict";

type SpaceStatus = "pending" | "active";
interface SpaceRecord {
  id: string;
  status: SpaceStatus;
  inviteCode: string;
  inviteCodeExpiresAt: number;
  memberIds: string[];
}
interface UserRecord {
  id: string;
  spaceId: string | null;
}
interface RateHit {
  id: number;
  bucket: string;
  subject: string;
  createdAt: number;
}

class InMemoryClusterDb {
  spaces = new Map<string, SpaceRecord>();
  users = new Map<string, UserRecord>();
  hits: RateHit[] = [];
  nextHitId = 1;
  private locks = new Map<string, Promise<void>>();

  async withAdvisoryLock<T>(key: string, fn: () => Promise<T>): Promise<T> {
    const prev = this.locks.get(key) ?? Promise.resolve();
    let releaseLock!: () => void;
    const current = new Promise<void>((resolve) => {
      releaseLock = resolve;
    });
    this.locks.set(key, prev.then(() => current));
    await prev;
    try {
      return await fn();
    } finally {
      releaseLock();
    }
  }

  // UPDATE "Space" SET status = 'active' WHERE id = $1 AND status = 'pending'
  async atomicActivateSpace(spaceId: string, userId: string): Promise<{ count: number }> {
    return this.withAdvisoryLock(`space:${spaceId}`, async () => {
      const space = this.spaces.get(spaceId);
      const user = this.users.get(userId);
      if (!space || !user || space.status !== "pending") {
        return { count: 0 };
      }
      space.status = "active";
      space.memberIds.push(userId);
      user.spaceId = spaceId;
      return { count: 1 };
    });
  }
}

async function reserveInviteAttempt(
  db: InMemoryClusterDb,
  userId: string,
  ip: string | null,
  now: number,
): Promise<{ ok: boolean; release: () => void }> {
  const userMax = 5;
  const userWin = 15 * 60_000;
  const ipMax = 20;
  const ipWin = 60 * 60_000;

  return db.withAdvisoryLock(`rate:invite:${userId}:${ip ?? "none"}`, async () => {
    const userCount = db.hits.filter(
      (h) => h.bucket === "invite.fail.user" && h.subject === userId && h.createdAt >= now - userWin,
    ).length;
    const ipCount = ip
      ? db.hits.filter(
          (h) => h.bucket === "invite.fail.ip" && h.subject === ip && h.createdAt >= now - ipWin,
        ).length
      : 0;
    if (userCount >= userMax || ipCount >= ipMax) {
      return { ok: false, release: () => {} };
    }

    const createdIds: number[] = [];
    const uHit: RateHit = {
      id: db.nextHitId++,
      bucket: "invite.fail.user",
      subject: userId,
      createdAt: now,
    };
    db.hits.push(uHit);
    createdIds.push(uHit.id);
    if (ip) {
      const iHit: RateHit = {
        id: db.nextHitId++,
        bucket: "invite.fail.ip",
        subject: ip,
        createdAt: now,
      };
      db.hits.push(iHit);
      createdIds.push(iHit.id);
    }

    // 쓰기 시점 만료 정리
    db.hits = db.hits.filter(
      (h) =>
        !(h.bucket === "invite.fail.user" && h.createdAt < now - userWin) &&
        !(h.bucket === "invite.fail.ip" && h.createdAt < now - ipWin),
    );

    return {
      ok: true,
      release: () => {
        const drop = new Set(createdIds);
        db.hits = db.hits.filter((h) => !drop.has(h.id));
      },
    };
  });
}

function assertSpaceProcedure(db: InMemoryClusterDb, userId: string): SpaceRecord {
  const user = db.users.get(userId);
  if (!user?.spaceId) throw new Error("FORBIDDEN:notPaired");
  const space = db.spaces.get(user.spaceId);
  if (!space || space.status !== "active") throw new Error("FORBIDDEN:spaceInactive");
  return space;
}

async function redeemInviteCode(
  db: InMemoryClusterDb,
  userId: string,
  code: string,
  ip: string,
  now: number,
): Promise<{ status: "ok"; spaceId: string } | { status: "error"; reason: string }> {
  const user = db.users.get(userId);
  if (!user || user.spaceId) return { status: "error", reason: "alreadyInSpace" };

  const attempt = await reserveInviteAttempt(db, userId, ip, now);
  if (!attempt.ok) return { status: "error", reason: "rateLimited" };

  let guessedWrong = false;
  try {
    const space = [...db.spaces.values()].find((s) => s.inviteCode === code.toUpperCase());
    if (!space) {
      guessedWrong = true;
      return { status: "error", reason: "inviteInvalid" };
    }
    if (space.status !== "pending") {
      guessedWrong = true;
      return { status: "error", reason: "inviteUsed" };
    }
    if (space.inviteCodeExpiresAt < now) {
      guessedWrong = true;
      return { status: "error", reason: "inviteExpired" };
    }

    // 비동기 스케줄 양보로 동시 경합 유발
    await Promise.resolve();
    const res = await db.atomicActivateSpace(space.id, userId);
    if (res.count === 0) {
      return { status: "error", reason: "inviteUsedRace" };
    }
    return { status: "ok", spaceId: space.id };
  } finally {
    if (!guessedWrong) attempt.release();
  }
}

async function runTests() {
  const db = new InMemoryClusterDb();
  const now = 1_700_000_000_000;
  db.users.set("u1", { id: "u1", spaceId: "sp1" });
  db.users.set("u2", { id: "u2", spaceId: null });
  db.users.set("u3", { id: "u3", spaceId: null });
  db.spaces.set("sp1", {
    id: "sp1",
    status: "pending",
    inviteCode: "AB23CD",
    inviteCodeExpiresAt: now + 86_400_000,
    memberIds: ["u1"],
  });

  // 1) pending 상태에서는 spaceProcedure 통과 불가
  assert.throws(() => assertSpaceProcedure(db, "u1"), /spaceInactive/);

  // 2) u2가 먼저 4번 오입력 후 5번째 시도에 정답을 입력하면 rate limit에 걸리지 않고 release 됨
  for (let i = 0; i < 4; i++) {
    const bad = await redeemInviteCode(db, "u2", "ZZZZZZ", "1.2.3.4", now + i);
    assert.equal(bad.status, "error");
  }
  assert.equal(
    db.hits.filter((h) => h.bucket === "invite.fail.user" && h.subject === "u2").length,
    4,
  );

  // 3) u2와 u3가 동시에 유효한 초대코드를 입력해도 단 1명만 연결(2인 불변식)
  const [r2, r3] = await Promise.all([
    redeemInviteCode(db, "u2", "ab23cd", "1.2.3.4", now + 10),
    redeemInviteCode(db, "u3", "ab23cd", "5.6.7.8", now + 10),
  ]);
  const successes = [r2, r3].filter((r) => r.status === "ok");
  assert.equal(successes.length, 1);
  const space = db.spaces.get("sp1")!;
  assert.equal(space.status, "active");
  assert.equal(space.memberIds.length, 2);

  // 정상 승자 또는 경합 패자(inviteUsedRace)는 guessedWrong=false이므로 실패 횟수가 증가하지 않음
  assert.equal(
    db.hits.filter((h) => h.bucket === "invite.fail.user" && h.subject === "u3").length,
    0,
  );
  assert.equal(assertSpaceProcedure(db, "u1").id, "sp1");
}

await runTests();
```

### 1.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. Redis 없이 PostgreSQL `RateLimitHit` 테이블만으로 슬라이딩 윈도우 레이트 리밋을 유지해도 병목이 나지 않습니까?**
>   **A.** `hamkke`는 2인 전용 공간 중심으로 요청 빈도가 낮고, `RateLimitHit`에 `(bucket, subject, createdAt)` 및 `(bucket, createdAt)` 복합 인덱스를 두어 `count` 조회와 쓰기 시점 만료 삭제(`deleteMany`)가 인덱스 범위 스캔으로 끝납니다. 단, 분산 다중 리전 대규모 트래픽으로 확장할 때는 DB 락 경합을 피하기 위해 Redis Lua/GCRA([유량 제어 알고리즘](../cs/systems/04-distributed-and-verification.md#rate-limiting-token-bucket-and-gcra))로 계층을 교체해야 합니다.
> - **Q. `redeemInviteCode`에서 선예약한 `RateLimitHit` 행을 `release()`로 지울 때, 동시성 경합이 발생하면 카운트가 어긋나지 않습니까?**
>   **A.** `reserveInviteCodeAttempt`가 반환하는 `release()`는 `ids: string[]`로 자신이 생성한 `cuid` 기본키 집합만 정확히 삭제(`where: { id: { in: ids } }`)하므로 다른 동시 요청의 기록을 절대 지우지 않습니다.
> - **Q. `prisma.$queryRaw`로 RLS를 검사하는 테스트(`db-security.test.ts`)는 로컬 PostgreSQL에서도 실효성이 있습니까?**
>   **A.** 네. `ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY` 자체는 표준 PostgreSQL DDL이므로 로컬 Docker Postgres 16에서도 동일하게 실행되고 `pg_class.relrowsecurity`가 `true`로 기록됩니다. 다만 `anon`/`authenticated` 역할 회수 블록은 Supabase 환경에만 존재하는 역할이므로 `pg_roles` 존재 여부 확인으로 분기합니다.

**운영 한계:**
- `src/auth.ts`에서 `session.user.spaceId`를 세션 조회 시 1회 읽고 `spaceProcedure`가 매 요청마다 `prisma.space.findUnique`로 `status`를 확인하지만, `deleteSpace`로 공간이 삭제된 직후 생존 파트너의 세션 쿠키가 남아 있으면 다음 요청에서 `space === null`을 만나 `FORBIDDEN`을 받고 온보딩 상태로 전환됩니다.
- `PrismaPg`의 `max: 5` 설정은 Vercel 인스턴스 수 × 5 이하로 Supabase Session pooler 한도를 지키기 위한 값이며, 동시 서버리스 스파이크가 크면 Transaction pooler 또는 Prisma Accelerate 도입이 필요합니다.

---

<a id="ch2-realtime-tokens-and-domain-invariants"></a>
## 2장. ES256 공간 토큰, 토픽 분리형 Realtime RLS 및 비동기 도메인 불변식

### 2.1 문제 정의와 기저 런타임·시스템 원리

실시간 채팅, 원탭 터치("생각하고 있어요"), 상대 접속 상태(Presence), 타이핑 신호, 실시간 위치 Broadcast는 앱을 열어 둔 두 사람에게 즉각 전달되어야 합니다. 하지만 Auth.js(`next-auth`)를 인증 계층으로 채택하면 Supabase Auth(`auth.uid()`)의 UUID 세션을 사용할 수 없습니다. 게다가 Hamkke의 사용자 ID는 PostgreSQL UUID가 아닌 `cuid` 문자열입니다.

이 조건에서 실시간 채널을 열면 세 가지 보안·동기화 문제가 드러납니다.

1. **공개 채널 도청 및 가짜 이벤트 주입:** Supabase Realtime을 공개(public) 채널로 열면 채널 이름(`space:{id}`)을 추측하거나 알아낸 제3자가 대화를 엿듣거나 가짜 `message`/`location` 브로드캐스트를 보낼 수 있습니다.
2. **Supabase Realtime RLS의 쓰기 검사 시점 한계:** 초기 정책(`20260930164308_realtime_space_policies`)에서는 `realtime.messages.event = 'typing'` 조건으로 `INSERT`를 제한하려 했으나, Supabase Realtime 엔진이 `INSERT` RLS 정책을 메시지 전송 시점이 아니라 **채널 입장(Join) 시점 한 번**만 평가하면서 `event = 'typing'` 조건이 정상 `typing` 브로드캐스트까지 전부 차단하는 현상이 발생했습니다.
3. **비동기 Pull 도메인의 상태 은닉과 시간대 경계:** 타임캡슐 개봉 시각 강제, 일일 질문의 상호 답변 전 블라인드, 타임존 기반 연속 대화 일수(Streak)는 별도 크론 스케줄러 없이 조회·쓰기 시점에 서버 불변식으로 강제되어야 합니다.

### 2.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) `space_id` 클레임 ES256 JWT와 토픽(`space:{id}` vs `:presence`) 분리**

Auth.js 세션을 Supabase Auth로 이중화해 유지하는 대신, 서버(`src/server/realtime-token.ts`)가 `jose`의 `SignJWT`로 `ES256` 비대칭 키 서명(1시간 만료)을 수행해 `space_id` 클레임을 발급하고, Supabase JWT Keys에 공개키를 `current`로 등록해 Supabase Realtime이 자체적으로 서명을 검증하게 했습니다.

```ts
// src/server/realtime-token.ts
export async function signRealtimeToken(userId: string, spaceId: string, now = new Date()) {
  const jwk = signingJwk();
  if (!jwk) return null;

  const key = await importJWK(jwk, "ES256");
  const issuedAt = Math.floor(now.getTime() / 1000);
  const expiresAt = issuedAt + TOKEN_TTL_SECONDS;
  const token = await new SignJWT({ role: "authenticated", space_id: spaceId })
    .setProtectedHeader({ alg: "ES256", typ: "JWT", ...(jwk.kid ? { kid: jwk.kid } : {}) })
    .setIssuer(`${process.env.NEXT_PUBLIC_SUPABASE_URL}/auth/v1`)
    .setAudience("authenticated")
    .setSubject(userId)
    .setIssuedAt(issuedAt)
    .setExpirationTime(expiresAt)
    .sign(key);
  return { token, expiresAt: expiresAt * 1000 };
}
```

그리고 Realtime RLS가 채널 입장 시점에 토픽 단위로 권한을 평가한다는 엔진 제약에 맞춰 채널을 두 개로 물리 분리(`src/lib/supabase/channels.ts`, 마이그레이션 `20261002051024_realtime_topic_policies`)했습니다.
- **메인 채널(`space:{spaceId}`):** 클라이언트는 `SELECT`만 허용하고 `INSERT`는 차단합니다. 서버만 Secret Key를 사용해 `channel.httpSend(event, payload)`(`src/lib/supabase/broadcast.ts`)로 DB 커밋 성공 후 이벤트를 쏩니다.
- **클라이언트 채널(`space:{spaceId}:presence`):** 멤버의 `SELECT`와 `INSERT`를 모두 허용해 Presence(`track`/`untrack`)와 `typing` 브로드캐스트만 이 채널로 격리합니다.

```sql
-- prisma/migrations/20261002051024_realtime_topic_policies/migration.sql
    CREATE POLICY "hamkke: space members receive" ON realtime.messages
    FOR SELECT TO authenticated
    USING (
      (auth.jwt() ->> 'space_id') IS NOT NULL
      AND (SELECT realtime.topic()) IN (
        'space:' || (auth.jwt() ->> 'space_id'),
        'space:' || (auth.jwt() ->> 'space_id') || ':presence'
      )
    )

    CREATE POLICY "hamkke: space members send on client channel" ON realtime.messages
    FOR INSERT TO authenticated
    WITH CHECK (
      (auth.jwt() ->> 'space_id') IS NOT NULL
      AND (SELECT realtime.topic()) = 'space:' || (auth.jwt() ->> 'space_id') || ':presence'
    )
```

브라우저 측(`src/lib/supabase/browser.ts`)에서는 `createClient(..., { accessToken: realtimeAccessToken })` 콜백이 만료 5분 전까지 토큰을 캐싱하되, `inflight` Promise 공유로 동시 갱신 중복 호출을 막고 첫 구독 전 `ensureRealtimeAuth()`가 `realtime.setAuth()`를 선행 호출해 첫 입장이 publishable key로 거절되는 레이스를 제거했습니다.

**2) 동적 FCM 서비스 워커와 수신자 언어 푸시 발송**

`public/firebase-messaging-sw.js` 정적 파일에는 Next.js 빌드 타임 환경 변수 주입이 불안정하고 루트 스코프(`/`) 서빙이 필요하므로, `src/app/firebase-messaging-sw.js/route.ts`에서 `await connection()`으로 동적 응답을 생성해 `Cache-Control: no-cache`로 제공합니다. 또한 `notification` 필드가 있는 메시지는 SDK가 자동 표시하므로 `onBackgroundMessage`에서 `if (payload.notification) return;` 가드로 중복 알림을 차단했습니다. 푸시 발송(`src/lib/push.ts`)은 항상 `partner.locale ?? partner.deviceLocale`을 우선 선택해 두 사용자의 언어가 달라도 수신자 언어로 알림을 만듭니다.

**3) 도메인별 서버 불변식 (캡슐·일일 질문·연속 대화 일수·커서 페이지네이션)**

- **타임캡슐 Pull 배달과 동시 열람 보호 (`src/server/trpc/routers/capsule.ts`):** 별도 푸시 크론 없이 수신자가 `capsule.list`를 조회할 때 `deliverAt <= now`이면 서버에서 비로소 `content`를 복원해 돌려주며(미도달 시 `content: null`), `deliveredAt: null` 조건부 `updateMany` 후 실제 저장된 시각을 재조회해 두 기기 동시 열람 시 최초 열람 시각을 보존합니다. 항공편 착륙 연동 캡슐(`flightId`)은 상대방 항공편에만 연결할 수 있고 항공편 시각 수정 시 한 트랜잭션 안에서 미개봉 캡슐의 `deliverAt`을 동반 이동시킵니다.
- **일일 질문 상호 블라인드 (`src/server/trpc/routers/question.ts`):** 두 사람이 같은 날 같은 질문을 보도록 `utcDateKey`로 질문(`DAILY_QUESTIONS` 30개 순환)을 결정하되, `question.today`는 내가 답을 제출한(`mine !== null`) 경우에만 `partnerAnswer`를 반환하고 그전까지는 `partnerAnswered` 불리언만 내려 줍니다. 답은 `@@unique([spaceId, userId, dateKey])`로 1일 1회만 허용합니다.
- **메시지·추억 복합 커서와 시간대 기반 Streak (`src/server/trpc/routers/chat.ts`, `streak.ts`):** 채팅과 추억은 `orderBy: [{ createdAt: "desc" }, { id: "desc" }]`와 `take: limit + 1` 패턴으로 동일 밀리초 생성 건의 페이지네이션 누락(`skip: 1` 함정)을 방지합니다. 연속 대화 일수(`streak.current`)는 PostgreSQL에서 `("createdAt" AT TIME ZONE 'UTC') AT TIME ZONE ${timeZone}`로 보는 사람 시간대의 날짜 문자열을 뽑고, `computeStreak`(`src/lib/streak.ts`)은 오늘 아직 대화가 없어도 어제까지 이어졌으면 연속 기록이 유지된 것으로 계산합니다.

### 2.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 Node.js 내장 `node:crypto`로 ES256(P-256 ECDSA) JWT 서명·검증 및 토픽 분리 RLS 시뮬레이션, 타임캡슐 서버 개봉 시각 강제, 일일 질문 블라인드 불변식, 타임존 기준 Streak 계산을 외부 라이브러리 없이 실행 검증합니다.

```ts
import assert from "node:assert/strict";
import { generateKeyPairSync, sign, verify } from "node:crypto";

function base64UrlEncode(buf: Buffer | string): string {
  const b = typeof buf === "string" ? Buffer.from(buf, "utf8") : buf;
  return b.toString("base64url");
}

function signEs256SpaceJwt(
  privateKey: ReturnType<typeof generateKeyPairSync>["privateKey"],
  userId: string,
  spaceId: string,
  issuedAtSec: number,
  ttlSec = 3600,
): string {
  const header = base64UrlEncode(JSON.stringify({ alg: "ES256", typ: "JWT" }));
  const payload = base64UrlEncode(
    JSON.stringify({
      role: "authenticated",
      space_id: spaceId,
      sub: userId,
      aud: "authenticated",
      iat: issuedAtSec,
      exp: issuedAtSec + ttlSec,
    }),
  );
  const input = `${header}.${payload}`;
  const sig = sign("sha256", Buffer.from(input, "utf8"), {
    key: privateKey,
    dsaEncoding: "ieee-p1363",
  });
  return `${input}.${base64UrlEncode(sig)}`;
}

function verifyRealtimeAccess(
  publicKey: ReturnType<typeof generateKeyPairSync>["publicKey"],
  token: string,
  topic: string,
  op: "SELECT" | "INSERT",
  nowSec: number,
): boolean {
  const parts = token.split(".");
  if (parts.length !== 3) return false;
  const [h, p, s] = parts;
  const ok = verify(
    "sha256",
    Buffer.from(`${h}.${p}`, "utf8"),
    { key: publicKey, dsaEncoding: "ieee-p1363" },
    Buffer.from(s, "base64url"),
  );
  if (!ok) return false;
  const claims = JSON.parse(Buffer.from(p, "base64url").toString("utf8")) as {
    space_id?: string;
    exp: number;
  };
  if (claims.exp <= nowSec || !claims.space_id) return false;
  const mainTopic = `space:${claims.space_id}`;
  const presenceTopic = `space:${claims.space_id}:presence`;
  if (op === "SELECT") return topic === mainTopic || topic === presenceTopic;
  return topic === presenceTopic;
}

interface Capsule {
  id: string;
  senderId: string;
  content: string;
  deliverAtMs: number;
  deliveredAtMs: number | null;
}

function listCapsulesForViewer(capsules: Capsule[], viewerId: string, nowMs: number) {
  return capsules.map((c) => {
    const isPartner = c.senderId !== viewerId;
    if (isPartner && c.deliverAtMs <= nowMs && c.deliveredAtMs === null) {
      c.deliveredAtMs = nowMs;
    }
    const unlocked = c.senderId === viewerId || c.deliverAtMs <= nowMs;
    return {
      id: c.id,
      content: unlocked ? c.content : null,
      deliveredAtMs: c.deliveredAtMs,
    };
  });
}

function queryDailyQuestion(
  answers: Array<{ userId: string; content: string }>,
  viewerId: string,
) {
  const mine = answers.find((a) => a.userId === viewerId) ?? null;
  const partner = answers.find((a) => a.userId !== viewerId) ?? null;
  return {
    myAnswer: mine?.content ?? null,
    partnerAnswered: partner !== null,
    partnerAnswer: mine ? (partner?.content ?? null) : null,
  };
}

function computeStreakDays(activeDays: Set<string>, todayYmd: string): { streak: number; activeToday: boolean } {
  const activeToday = activeDays.has(todayYmd);
  const [y, m, d] = todayYmd.split("-").map(Number);
  let cursor = new Date(Date.UTC(y, m - 1, activeToday ? d : d - 1));
  let streak = 0;
  while (true) {
    const key = cursor.toISOString().slice(0, 10);
    if (!activeDays.has(key)) break;
    streak++;
    cursor = new Date(cursor.getTime() - 86_400_000);
  }
  return { streak, activeToday };
}

function runTests() {
  // 1) ES256 공간 토큰 & Realtime 토픽 RLS
  const { publicKey, privateKey } = generateKeyPairSync("ec", { namedCurve: "P-256" });
  const nowSec = 1_700_000_000;
  const jwt = signEs256SpaceJwt(privateKey, "user_a", "space_1", nowSec, 3600);

  assert.equal(verifyRealtimeAccess(publicKey, jwt, "space:space_1", "SELECT", nowSec + 10), true);
  assert.equal(verifyRealtimeAccess(publicKey, jwt, "space:space_1", "INSERT", nowSec + 10), false);
  assert.equal(verifyRealtimeAccess(publicKey, jwt, "space:space_1:presence", "INSERT", nowSec + 10), true);
  assert.equal(verifyRealtimeAccess(publicKey, jwt, "space:space_2", "SELECT", nowSec + 10), false);
  assert.equal(verifyRealtimeAccess(publicKey, jwt, "space:space_1", "SELECT", nowSec + 3601), false);

  // 2) 타임캡슐 서버 개봉 시각 강제
  const cap: Capsule = {
    id: "c1",
    senderId: "user_a",
    content: "도착 축하해!",
    deliverAtMs: 2_000_000,
    deliveredAtMs: null,
  };
  const before = listCapsulesForViewer([cap], "user_b", 1_999_999);
  assert.equal(before[0].content, null);
  assert.equal(before[0].deliveredAtMs, null);
  const after = listCapsulesForViewer([cap], "user_b", 2_000_000);
  assert.equal(after[0].content, "도착 축하해!");
  assert.equal(after[0].deliveredAtMs, 2_000_000);

  // 3) 일일 질문 블라인드 불변식
  const answers = [{ userId: "user_a", content: "바다 보러 가기" }];
  const bBefore = queryDailyQuestion(answers, "user_b");
  assert.equal(bBefore.partnerAnswered, true);
  assert.equal(bBefore.partnerAnswer, null);
  answers.push({ userId: "user_b", content: "산책하기" });
  const bAfter = queryDailyQuestion(answers, "user_b");
  assert.equal(bAfter.partnerAnswer, "바다 보러 가기");

  // 4) 연속 대화 일수: 오늘 아직 대화 안 했더라도 어제까지 이어졌으면 유지
  const days = new Set(["2026-10-01", "2026-10-02", "2026-10-03"]);
  assert.deepEqual(computeStreakDays(days, "2026-10-04"), { streak: 3, activeToday: false });
  assert.deepEqual(computeStreakDays(days, "2026-10-05"), { streak: 0, activeToday: false });
}

runTests();
```

### 2.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. Auth.js `user.id`가 `cuid`인데 Supabase RLS에서 왜 `auth.uid()` 대신 커스텀 클레임 `space_id`를 씁니까?**
>   **A.** Supabase 기본 `auth.uid()` 함수는 JWT의 `sub` 클레임을 PostgreSQL `uuid` 타입으로 캐스팅하므로 `cuid` 문자열을 넣으면 캐스팅 오류가 납니다. 대신 JWT 페이로드에 `space_id` 클레임을 명시하고 `auth.jwt() ->> 'space_id'`로 채널 토픽(`space:<id>`)과 직접 대조했습니다.
> - **Q. 메인 채널에서 클라이언트가 가짜 `typing`이 아닌 가짜 `message`를 주입할 가능성은 어떻게 차단합니까?**
>   **A.** `realtime_topic_policies` 마이그레이션이 `space:{id}` 토픽에 대한 `authenticated` 역할의 `INSERT` 자체를 금지합니다. 클라이언트 쓰기는 오직 `space:{id}:presence` 채널로만 허용되며, 화면은 그 채널의 `typing`과 `presence` 이벤트만 구독하고 채팅·터치·위치는 오직 서버 Secret Key가 쏘는 `space:{id}` 채널에서만 수신합니다.
> - **Q. 타임캡슐 `deliverAt`은 왜 Push 대신 Pull 시점 개봉을 선택했습니까?**
>   **A.** 정확한 시각 푸시 스케줄러(지연 큐/크론)를 두지 않기로 범위를 절삭했기 때문입니다. `capsule.list`에서 서버 현재 시각과 `deliverAt`을 대조해 미도달 캡슐의 `content`를 `null`로 마스킹하므로 클라이언트가 시스템 시계를 조작해도 개봉 전 내용을 열람할 수 없습니다.

**운영 한계:**
- `broadcastToSpace`는 `Prisma` DB 쓰기가 커밋된 뒤 `httpSend`로 전송하며, 브로드캐스트 전송이 일시 실패해도 예외를 던지지 않습니다(`console.warn`). 상대가 오프라인이거나 브로드캐스트가 누락되면 다음 화면 진입/조회(`list`) 시 DB 정본으로 동기화됩니다.
- ES256 공간 토큰의 유효 기간이 최대 1시간(`TOKEN_TTL_SECONDS = 3600`)이므로, 사용자가 페어링 해제·계정 탈퇴 직후 최대 1시간 동안 기존 토큰이 남아 있을 수 있으나 탈퇴 시 공간 데이터(`Space`) 자체가 연쇄 삭제되고 `:presence` 채널만 쓰기가 가능합니다.

---

<a id="ch3-bcbp-great-circle-solar-sky"></a>
## 3장. 탑승권 BCBP PII 즉시 폐기 파서, 대권 비행 추정 및 태양시 하늘

### 3.1 문제 정의와 기저 런타임·시스템 원리

장거리 커플에게는 상대의 비행이 가장 중요한 순간 중 하나이지만, 상용 항공편 실시간 레이더 API(FlightAware, AviationStack 등)는 월 과금 단가가 높고 개인 프로젝트의 고정비 억제 목표에 어긋납니다. 반면 사용자가 직접 항공편명과 공항, 현지 시각을 매번 수동 입력하게 두면 입력 마찰이 크고 날짜변경선 횡단 시 도착 날짜 계산 오류가 잦습니다.

이 문제 영역은 네 가지 물리·수학적 제약을 동반합니다.

1. **탑승권 바코드(IATA BCBP) PII 유출 위험:** 종이·모바일 탑승권의 PDF417/Aztec/QR 바코드(IATA Resolution 792) 앞부분에는 승객 성명(2~21바이트), 예약번호 PNR(23~29바이트), 좌석 번호 등 민감한 개인정보가 고정 폭으로 들어 있습니다. 이 문자열 원문이 서버 로그나 DB, 오류 리포트에 닿으면 불필요한 PII 수집이 됩니다.
2. **바코드 내 연도 부재 및 날짜변경선 횡단:** IATA BCBP의 출발일은 `YYYY` 없이 그해의 율리우스 적일(Day of Year, `001`~`366`) 3자리만 기록하며 도착 날짜는 아예 없습니다. 예컨대 12월에 1월 항공편 탑승권을 스캔하면 연도 올림이 필요하고, 인천(오전 10:30 출발) → 뉴욕(같은 날 오전 11:20 도착)처럼 날짜변경선을 건너면 현지 시각상 출발일과 도착일이 같거나 심지어 전날이 됩니다.
3. **구면 대권 보간과 날짜변경선(±180°) 지도 단절:** 위도·경도를 직교 좌표처럼 선형 보간하면 극지방·태평양 횡단 항로가 크게 왜곡되며, 서울(`127°E`)과 로스앤젤레스(`118°W`) 사이의 태평양 횡단 경로를 그대로 그리면 지도 라이브러리가 경도 `+127`에서 `-118`로 대서양·유라시아 반대편을 가로지르는 선을 긋게 됩니다.
4. **고공 비행 중 하늘 색과 날씨·수면:** 비행 중인 사용자에게는 특정 지상 도시의 시간대(`User.timezone`)가 무의미하므로, 현재 추정 경도에 대응하는 태양시로 낮·황혼·밤 하늘을 전환해야 합니다.

### 3.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) 브라우저 내 BarcodeDetector + PII 즉시 폐기 파서**

바코드 이미지나 BCBP 원문 문자열을 서버 API로 업로드해 파싱하는 대안을 기각하고, 브라우저에서 네이티브 `BarcodeDetector`(미지원 데스크톱 브라우저에서는 동적 임포트된 `barcode-detector/ponyfill` WASM)로 스캔한 뒤 순수 함수 `parseBoardingPass`(`src/lib/bcbp.ts`)가 필요한 4개 필드만 추출하고 나머지 바이트는 읽지 않은 채 버립니다.

```ts
// src/lib/bcbp.ts
// 필수 항목 고정 위치(0부터): 30–32 출발, 33–35 도착, 36–38 운항 항공사,
// 39–43 편 번호, 44–46 출발일(그해의 몇 번째 날). 첫 구간만 쓴다.
export function parseBoardingPass(raw: string, today: Date = new Date()): BoardingPassLeg | null {
  const s = raw.replace(/\r?\n/g, "");
  if (s.length < 47 || s[0] !== "M") return null;
  const fromIata = s.slice(30, 33).trim().toUpperCase();
  const toIata = s.slice(33, 36).trim().toUpperCase();
  const carrier = s.slice(36, 39).trim().toUpperCase();
  const number = s.slice(39, 44).trim().toUpperCase();
  const dayOfYear = Number(s.slice(44, 47));
  if (!/^[A-Z]{3}$/.test(fromIata) || !/^[A-Z]{3}$/.test(toIata)) return null;
  if (!/^[A-Z0-9]{2}$/.test(carrier)) return null;
  const m = /^0*(\d{1,4})([A-Z]?)$/.exec(number);
  if (!m || !(dayOfYear >= 1 && dayOfYear <= 366)) return null;

  return {
    flightNumber: `${carrier}${m[1].padStart(3, "0")}${m[2]}`,
    fromIata,
    toIata,
    departureDate: resolveDayOfYear(dayOfYear, today),
  };
}

function resolveDayOfYear(dayOfYear: number, today: Date) {
  const monthAgo = today.getTime() - 30 * 86_400_000;
  for (const year of [today.getUTCFullYear(), today.getUTCFullYear() + 1]) {
    const date = new Date(Date.UTC(year, 0, dayOfYear));
    if (date.getTime() >= monthAgo) return date.toISOString().slice(0, 10);
  }
  return new Date(Date.UTC(today.getUTCFullYear() + 1, 0, dayOfYear)).toISOString().slice(0, 10);
}
```

공항 데이터(`src/data/airports.json`, 7,900여 곳)는 클라이언트 번들에 싣지 않고 서버(`src/lib/airports.ts`)가 검색·조회 시점에만 응답에 붙입니다. 도착 날짜를 입력받지 않는 대신 `resolveArrival`(`src/lib/flight.ts`)이 출발 시각 이후 최대 20시간(`MAX_FLIGHT_MS`) 범위 안에서 `[-1, 0, 1, 2]`일 오프셋을 순회해 도착 공항 시간대(`to.timeZone`)의 현지 시각이 일치하는 첫 UTC 순간을 찾아냅니다.

**2) 구면 선형 보간(Slerp) 대권 경로 및 날짜변경선(`±360°`) 연속 보정**

단순 직선 보간 대신 구면 삼각법 기반의 `greatCirclePoint`와 경도 연속화(`greatCirclePath`, `src/lib/flight.ts`) 및 `nearSideOf`(`src/lib/geo.ts`)를 사용합니다.

```ts
// src/lib/flight.ts
export function greatCirclePoint(a: LatLng, b: LatLng, t: number): LatLng {
  const φ1 = rad(a.lat);
  const λ1 = rad(a.lng);
  const φ2 = rad(b.lat);
  const λ2 = rad(b.lng);
  const d =
    2 *
    Math.asin(
      Math.sqrt(
        Math.sin((φ2 - φ1) / 2) ** 2 + Math.cos(φ1) * Math.cos(φ2) * Math.sin((λ2 - λ1) / 2) ** 2,
      ),
    );
  if (d === 0) return { lat: a.lat, lng: a.lng };
  const A = Math.sin((1 - t) * d) / Math.sin(d);
  const B = Math.sin(t * d) / Math.sin(d);
  const x = A * Math.cos(φ1) * Math.cos(λ1) + B * Math.cos(φ2) * Math.cos(λ2);
  const y = A * Math.cos(φ1) * Math.sin(λ1) + B * Math.cos(φ2) * Math.sin(λ2);
  const z = A * Math.sin(φ1) + B * Math.sin(φ2);
  return { lat: deg(Math.atan2(z, Math.hypot(x, y))), lng: deg(Math.atan2(y, x)) };
}

export function greatCirclePath(a: LatLng, b: LatLng, segments = 64): [number, number][] {
  const points: [number, number][] = [];
  let prevLng: number | null = null;
  for (let i = 0; i <= segments; i++) {
    const p = greatCirclePoint(a, b, i / segments);
    let lng = p.lng;
    if (prevLng !== null) {
      while (lng - prevLng > 180) lng -= 360;
      while (lng - prevLng < -180) lng += 360;
    }
    prevLng = lng;
    points.push([p.lat, lng]);
  }
  return points;
}
```

인접 세그먼트 경도 차가 `180°`를 넘지 않도록 `±360°`를 가감하면 Leaflet이 태평양 위 연속된 항로를 끊김 없이 그립니다. 또한 `us-scene.tsx`의 `FlightSide`는 `Math.floor(now.getTime() / 60_000) * 60_000`으로 분 단위로 내린 시각으로 진행률과 좌표를 계산해 SSR HTML과 하이드레이션 직후 진행 바 `style` 속성이 미세하게 어긋나는 불일치를 방지합니다.

**3) 경도 기반 태양시 하늘, 타임아웃 보호 날씨 조회 및 수면 추정**

지표면 사용자는 `skyPhase(timeZone, now)`로, 비행 중인 사용자는 `skyPhaseAtLongitude(here.lng, minute)`(`src/lib/sky.ts`)로 `day`(07–17시)·`dusk`(05–07시, 17–20시)·`night`(20–05시) 하늘을 계산합니다.

```ts
// src/lib/sky.ts
export function skyPhaseAtLongitude(lng: number, date: Date = new Date()): SkyPhase {
  const utcHours = date.getUTCHours() + date.getUTCMinutes() / 60;
  const solar = (((utcHours + lng / 15) % 24) + 24) % 24;
  return phaseForHour(Math.floor(solar));
}
```

날씨 조회(`src/lib/weather.ts`)는 Open-Meteo API를 `AbortSignal.timeout(2000)`과 `pRetry` 1회 재시도(429·5xx 한정, 타임아웃 제외)로 제한하고 `home.summary`에서 `.catch(() => null)`로 격리해 외부 API 장애가 홈 화면 전체 SSR을 지연시키지 않게 합니다. 수면 추정(`isLikelySleeping` in `src/lib/timezone.ts`)은 학습 모델 없이 `23:00`~`07:00` 구간만 판별합니다.

### 3.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 BCBP 파싱(PII 폐기·연도 경계), 구면 Slerp 대권 경로 및 날짜변경선 보정, 20시간 창 기반 날짜변경선 횡단 도착 시각 추론, 경도 태양시 하늘과 수면 추정 불변식을 Node.js 표준 라이브러리만으로 검증합니다.

```ts
import assert from "node:assert/strict";

const rad = (d: number) => (d * Math.PI) / 180;
const deg = (r: number) => (r * 180) / Math.PI;

function resolveDayOfYear(dayOfYear: number, today: Date): string {
  const monthAgo = today.getTime() - 30 * 86_400_000;
  for (const year of [today.getUTCFullYear(), today.getUTCFullYear() + 1]) {
    const date = new Date(Date.UTC(year, 0, dayOfYear));
    if (date.getTime() >= monthAgo) return date.toISOString().slice(0, 10);
  }
  return new Date(Date.UTC(today.getUTCFullYear() + 1, 0, dayOfYear)).toISOString().slice(0, 10);
}

function parseBoardingPass(raw: string, today: Date) {
  const s = raw.replace(/\r?\n/g, "");
  if (s.length < 47 || s[0] !== "M") return null;
  const fromIata = s.slice(30, 33).trim().toUpperCase();
  const toIata = s.slice(33, 36).trim().toUpperCase();
  const carrier = s.slice(36, 39).trim().toUpperCase();
  const number = s.slice(39, 44).trim().toUpperCase();
  const dayOfYear = Number(s.slice(44, 47));
  if (!/^[A-Z]{3}$/.test(fromIata) || !/^[A-Z]{3}$/.test(toIata)) return null;
  if (!/^[A-Z0-9]{2}$/.test(carrier)) return null;
  const m = /^0*(\d{1,4})([A-Z]?)$/.exec(number);
  if (!m || !(dayOfYear >= 1 && dayOfYear <= 366)) return null;
  return {
    flightNumber: `${carrier}${m[1].padStart(3, "0")}${m[2]}`,
    fromIata,
    toIata,
    departureDate: resolveDayOfYear(dayOfYear, today),
  };
}

function greatCirclePoint(a: { lat: number; lng: number }, b: { lat: number; lng: number }, t: number) {
  const φ1 = rad(a.lat);
  const λ1 = rad(a.lng);
  const φ2 = rad(b.lat);
  const λ2 = rad(b.lng);
  const d =
    2 *
    Math.asin(
      Math.sqrt(
        Math.sin((φ2 - φ1) / 2) ** 2 + Math.cos(φ1) * Math.cos(φ2) * Math.sin((λ2 - λ1) / 2) ** 2,
      ),
    );
  if (d === 0) return { lat: a.lat, lng: a.lng };
  const A = Math.sin((1 - t) * d) / Math.sin(d);
  const B = Math.sin(t * d) / Math.sin(d);
  const x = A * Math.cos(φ1) * Math.cos(λ1) + B * Math.cos(φ2) * Math.cos(λ2);
  const y = A * Math.cos(φ1) * Math.sin(λ1) + B * Math.cos(φ2) * Math.sin(λ2);
  const z = A * Math.sin(φ1) + B * Math.sin(φ2);
  return { lat: deg(Math.atan2(z, Math.hypot(x, y))), lng: deg(Math.atan2(y, x)) };
}

function greatCirclePath(a: { lat: number; lng: number }, b: { lat: number; lng: number }, segments = 32) {
  const points: Array<[number, number]> = [];
  let prevLng: number | null = null;
  for (let i = 0; i <= segments; i++) {
    const p = greatCirclePoint(a, b, i / segments);
    let lng = p.lng;
    if (prevLng !== null) {
      while (lng - prevLng > 180) lng -= 360;
      while (lng - prevLng < -180) lng += 360;
    }
    prevLng = lng;
    points.push([p.lat, lng]);
  }
  return points;
}

function skyPhaseAtLongitude(lng: number, date: Date): "day" | "dusk" | "night" {
  const utcHours = date.getUTCHours() + date.getUTCMinutes() / 60;
  const solar = (((utcHours + lng / 15) % 24) + 24) % 24;
  const hour = Math.floor(solar);
  if (hour >= 7 && hour < 17) return "day";
  if ((hour >= 5 && hour < 7) || (hour >= 17 && hour < 20)) return "dusk";
  return "night";
}

function resolveArrivalFixedOffset(
  departureAt: Date,
  departureLocalDate: string,
  arrivalTime: string,
  arrivalOffsetMin: number,
): Date | null {
  const base = new Date(`${departureLocalDate}T00:00:00Z`);
  const [hh, mm] = arrivalTime.split(":").map(Number);
  for (const offsetDay of [-1, 0, 1, 2]) {
    const day = new Date(base.getTime() + offsetDay * 86_400_000);
    const localAsUtc = Date.UTC(day.getUTCFullYear(), day.getUTCMonth(), day.getUTCDate(), hh, mm);
    const candidate = new Date(localAsUtc - arrivalOffsetMin * 60_000);
    const duration = candidate.getTime() - departureAt.getTime();
    if (duration > 0 && duration <= 20 * 3_600_000) return candidate;
  }
  return null;
}

function runTests() {
  // 1) BCBP 파서: 이름(HONG/GILDONG)·PNR(ABC123)은 버리고 4개 필드만 추출 + 12월→내년 1월 연도 롤오버
  const bcbp = "M1HONG/GILDONG        EABC123 ICNJFKKE 0081 005Y032A0010 100";
  const dec20 = new Date("2026-12-20T00:00:00Z");
  const leg = parseBoardingPass(bcbp, dec20);
  assert.deepEqual(leg, {
    flightNumber: "KE081",
    fromIata: "ICN",
    toIata: "JFK",
    departureDate: "2027-01-05",
  });
  assert.equal("passengerName" in leg, false);

  // 2) 태평양 횡단(서울 126.4E → LA -118.4W) 경로 연속성(인접 경도차 <= 180도)
  const icn = { lat: 37.4602, lng: 126.4407 };
  const lax = { lat: 33.9416, lng: -118.4085 };
  const path = greatCirclePath(icn, lax, 64);
  for (let i = 1; i < path.length; i++) {
    assert.ok(Math.abs(path[i][1] - path[i - 1][1]) <= 180);
  }
  // 태평양 쪽으로 진행하므로 경도가 126.4 -> 241.6(+360 보정) 방향으로 증가해야 함
  assert.ok(path[path.length - 1][1] > 180);

  // 3) 날짜변경선 도착 추론: 인천(+9h) 2026-10-14 10:30 출발 → 뉴욕(-4h) 같은 날 11:20 도착 (13h 50m)
  const dep = new Date("2026-10-14T01:30:00Z");
  const arr = resolveArrivalFixedOffset(dep, "2026-10-14", "11:20", -4 * 60);
  assert.equal(arr?.toISOString(), "2026-10-14T15:20:00.000Z");

  // 4) 경도 태양시 하늘: UTC 00:00일 때 경도 +180E는 12시(day), 0E는 0시(night), -90W는 18시(dusk)
  const utcMidnight = new Date("2026-10-14T00:00:00Z");
  assert.equal(skyPhaseAtLongitude(180, utcMidnight), "day");
  assert.equal(skyPhaseAtLongitude(0, utcMidnight), "night");
  assert.equal(skyPhaseAtLongitude(-90, utcMidnight), "dusk");
}

runTests();
```

### 3.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `greatCirclePath`에서 경도가 `180°`를 넘어 `241.6°`가 되면 지도 렌더링이 깨지지 않습니까?**
>   **A.** Leaflet은 경도 범위를 `[-180, 180]`으로 자르지 않고 `360°`를 넘는 경도도 인접한 세계 지도 복제 타일 위에 연속해서 그립니다. 덕분에 `while (lng - prevLng > 180) lng -= 360` 보정만으로 태평양 횡단 항로가 지구 반대편으로 튀는 현상을 막습니다.
> - **Q. `resolveArrival`의 최대 비행 시간 `MAX_FLIGHT_MS = 20시간` 상한은 극초장거리 직항에도 충분합니까?**
>   **A.** 세계 최장 직항 노선(싱가포르–뉴욕 약 18시간 40분)이 20시간 이내이므로 1회 구간(Leg) 기준 모든 민항 직항을 포괄하며, 동시에 `+24시간` 이상 떨어진 잘못된 날짜 후보를 배제할 수 있습니다.
> - **Q. BCBP 파서에서 왜 첫 구간(60바이트 근방 단일 Leg)만 파싱합니까?**
>   **A.** 경유 항공편은 각 탑승 구간마다 별도 바코드(또는 반복 세그먼트)가 발행되지만, Hamkke의 비행 도메인은 개별 구간 단위로 진행률과 대권 경로를 그리므로 첫 구간 필수 47바이트(`fromIata`, `toIata`, `carrier`, `number`, `dayOfYear`)만 읽어 복잡도와 파싱 실패 표면을 줄였습니다.

**운영 한계:**
- `bestTimes(flight)`는 `actualDepartureAt`/`actualArrivalAt`이 없을 때 예정 시각(`scheduled*`)을 기준으로 진행률과 캡슐 배달 시각을 계산하므로, 실제 연착·회항이 발생해도 사용자가 수동으로 수정하기 전까지는 예정 시각 기준으로 동작합니다(`estimated: true` 표시).
- `airports.json`은 빌드 타임 번들 정적 스냅샷이므로 신설·폐쇄 공항 IATA 코드는 `scripts/build-airports.mts`를 재실행해 갱신해야 합니다.

---

<a id="ch4-timezone-hydration-stores-i18n"></a>
## 4장. 순수 시간대 오프셋 하이드레이션, Provider 스코프 상태 격리 및 무라우트 다국어

### 4.1 문제 정의와 기저 런타임·시스템 원리

장거리 커플 앱의 첫 화면(`우리`)은 서버(UTC)에서 SSR로 먼저 그린 뒤 서울·뉴욕·런던 등 서로 다른 시간대와 브라우저 로케일을 가진 클라이언트에서 하이드레이션됩니다. 이 경로에서 네 가지 미묘한 런타임 불일치가 발생합니다.

1. **ICU 데이터 차이 및 시계 분 경계:** `Intl.DateTimeFormat("ko-KR")`는 Node.js와 브라우저의 ICU 빌드 차이로 `"AM 12:08"` 대 `"오전 12:08"`처럼 다른 문자열을 출력하며, 서버 렌더와 클라이언트 마운트 사이에 분이 넘어가면 하이드레이션 불일치가 발생합니다. 그렇다고 `suppressHydrationWarning`으로 덮어두면 React가 서버 텍스트를 유지해 다음 1분 간격 갱신 전까지 시계가 멈춘 채 남습니다([React / Next.js 프론트엔드](../web/react-nextjs.md#streaming-ssr-selective-hydration-mismatch)).
2. **`Date` 서브클래스 프로토타입 단절(`ClockDate` 결함):** Playwright E2E 검증에서 브라우저 시계를 조작(`page.clock.install`)하면 `window.Date`가 `ClockDate` 래퍼로 교체됩니다. JavaScript 명세상 부모 생성자가 객체를 명시적으로 반환(`return new NativeDate(clock.now())`)하면 `Date`를 상속한 서브클래스(`TZDateMini`)의 `super()`가 반환값으로 `this`를 교체해 버리므로, 서브클래스 메서드가 사라지고 브라우저 로컬 시간대(`Asia/Seoul`)로 폴백되어 뉴욕 상대 시계가 어긋나는 하이드레이션 오류가 발생합니다.
3. **재페어링 시 모듈 전역 스토어 오염:** Zustand 스토어를 모듈 최상위 싱글턴으로 두면, 한 사용자가 공간을 탈퇴하고 다른 파트너와 새로 페어링했을 때 이전 파트너의 실시간 좌표, 접속 상태, 이전 채널 구독 핸들러가 브라우저 메모리에 잔류할 수 있습니다.
4. **무라우트 개별 언어 및 한국어 조사:** 두 사용자가 같은 URL(`/home`)을 쓰면서 한 사람은 한국어, 다른 사람은 영어를 선택해야 하며, 사용자가 직접 입력하는 상대 이름이나 편명(`KE081`) 뒤에 올바른 조사를 붙여야 합니다.

### 4.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) `tzOffset` 순수 분 오프셋 이동 + `NowSeedProvider` + `useLayoutEffect`**

`TZDate` 같은 `Date` 서브클래싱 대안을 버리고, `@date-fns/tz`의 순수 함수 `tzOffset(timeZone, date)`로 UTC 대비 분 오프셋만 구한 뒤 epoch ms를 이동시켜 `getUTC*` 게터만 읽는 `partsIn`(`src/lib/datetime.ts`)을 도입했습니다. `getUTC*`는 호스트 OS 시간대나 `ClockDate` 래핑의 영향을 받지 않습니다.

```ts
// src/lib/datetime.ts
export function partsIn(date: Date, timeZone: string) {
  const shifted = new Date(date.getTime() + tzOffset(timeZone, date) * 60_000);
  return {
    y: shifted.getUTCFullYear(),
    m: shifted.getUTCMonth() + 1,
    d: shifted.getUTCDate(),
    hour: shifted.getUTCHours(),
    minute: shifted.getUTCMinutes(),
    weekday: shifted.getUTCDay(),
  };
}

export function fromZonedLocal(value: string, timeZone: string): Date {
  const [datePart, timePart = "00:00"] = value.split("T");
  const [y, m, d] = datePart.split("-").map(Number);
  const [hh, mm] = timePart.split(":").map(Number);
  const asUtc = Date.UTC(y, m - 1, d, hh, mm);
  const guess = new Date(asUtc - tzOffset(timeZone, new Date(asUtc)) * 60_000);
  return new Date(asUtc - tzOffset(timeZone, guess) * 60_000);
}
```

`fromZonedLocal`은 DST 전환 시각 부근 오차(1시간 앞뒤에서 오프셋이 바뀌는 경계)를 보정하기 위해 `guess`를 1차 산출한 뒤 그 시점의 `tzOffset`으로 한 번 더 계산하는 2패스 보정을 수행합니다. 잘못된 IANA 문자열이 `RangeError`를 일으켜 상대방 렌더링까지 중단시키지 않도록 `src/lib/timezone.ts`의 `isValidTimeZone`/`validTimeZoneOrNull`이 캐싱 검증합니다.

또한 하이드레이션 시각 동기화를 위해 `HomeLayout`(`src/app/home/layout.tsx`)이 서버 렌더 시점의 `Date.now()`를 `NowSeedProvider`로 내려 주고, `useNow`(`src/lib/use-now.ts`)는 첫 렌더를 시드 값으로 고정해 HTML 일치를 보장한 뒤 페인트 직전 `useLayoutEffect`에서 `setNow(new Date())`로 즉시 현재 시각을 따라잡습니다.

**2) Provider 스코프 4종 바닐라 Zustand 스토어 격리**

클라이언트 상태는 성격에 따라 네 개의 바닐라 Zustand 스토어(`createRealtimeStore`, `createPresenceStore`, `createLocationStore` in `src/lib/space-stores.ts` 및 `unsealedCapsulesStore` in `src/lib/unsealed-capsules.ts`)로 분리했습니다.

```ts
// src/app/home/location-context.tsx (Provider 내부 인스턴스화)
  const [store] = useState(() =>
    createLocationStore({
      sharing: initialSharing,
      partnerSharing: initialPartnerStatus?.sharing ?? false,
      partnerLocation: initialPartnerStatus?.location ?? null,
    }),
  );
  const { sharing, me, partnerSharing, partnerLocation, consentOpen } = useStore(store);
```

세 개의 공간 상태 스토어는 `SpaceRealtimeProvider`, `PresenceProvider`, `LocationProvider` 내부에서 `useState(create*Store)`로 생성되므로, 사용자가 로그아웃하거나 `/onboarding`을 거쳐 새 공간으로 재마운트되면 기존 스토어 인스턴스와 구독자가 가비지 컬렉션되고 새 `Space` 초기값으로 완전히 초기화됩니다. 반면 `unsealedCapsulesStore`는 기기 로컬 `localStorage`(`hamkke:unsealed-capsules`)에 연동되는 편의 상태이므로 `useSyncExternalStore`로 연결하되 서버 스냅샷은 항상 빈 `Set`(`EMPTY`)을 반환해 SSR 불일치를 막습니다([React / Next.js 프론트엔드](../web/react-nextjs.md#concurrent-tearing-usesyncexternalstore)).

**3) 무라우트 다국어, 한국어 동적 조사(`josa.ts`) 및 pseudo-locale 품질 게이트**

`/ko/...`, `/en/...` 경로 prefix 없이 `next-intl` 요청 핸들러(`src/i18n/request.ts`)가 `pickLocale`(`User.locale` → `Accept-Language` → `"ko"`)로 언어를 결정합니다. 이름·편명 뒤 조사 처리는 `src/lib/josa.ts`가 `es-hangul`의 `hasBatchim`과 숫자 발음 받침 테이블(`DIGITS_WITH_FINAL = new Set(["0", "1", "3", "6", "7", "8"])`)을 조합해 `"KE081이"`, `"KE082가"`를 정확히 고릅니다.

개발 환경에서 `hamkke-pseudo` 쿠키가 켜지면 `pseudoMessages`(`src/i18n/pseudo.ts`)가 `{name}` 등 ICU 중괄호 변수와 `<terms>` 서식 태그 바깥 문자열만 악센트 문자로 치환하고 길이를 `Math.ceil(letters * 0.4)`만큼 늘려 번역 누락과 레이아웃 말줄임 결함을 즉시 노출합니다. 단위 테스트(`src/i18n/no-hardcoded.test.ts`)는 `src/app`, `src/components`에서 주석과 `new Error(...)`를 제외한 모든 한글 리터럴을 차단하고, E2E 테스트(`e2e/i18n.spec.ts`)는 영어·가짜 언어 화면 전체에서 한글 0자를 검증합니다.

### 4.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 `ClockDate`처럼 `super()`가 네이티브 `Date`를 반환하는 환경에서의 `tzOffset` + `getUTC*` 불변식, `fromZonedLocal` 2패스 DST 보정, Provider 스코프 스토어 격리, 한국어 음절·숫자 받침 조사 판별, ICU 변수 보호형 `pseudoString` 변환을 검증합니다.

```ts
import assert from "node:assert/strict";

// 1) Intl.DateTimeFormat 기반 순수 tzOffset 계산(Date 서브클래싱 없음)
function getTimeZoneOffsetMinutes(timeZone: string, date: Date): number {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
  }).formatToParts(date);
  const map = new Map(parts.map((p) => [p.type, p.value]));
  const asUtc = Date.UTC(
    Number(map.get("year")),
    Number(map.get("month")) - 1,
    Number(map.get("day")),
    Number(map.get("hour")) % 24,
    Number(map.get("minute")),
    Number(map.get("second")),
  );
  return Math.round((asUtc - Math.floor(date.getTime() / 1000) * 1000) / 60_000);
}

function partsIn(date: Date, timeZone: string) {
  const offsetMin = getTimeZoneOffsetMinutes(timeZone, date);
  const shifted = new Date(date.getTime() + offsetMin * 60_000);
  return {
    y: shifted.getUTCFullYear(),
    m: shifted.getUTCMonth() + 1,
    d: shifted.getUTCDate(),
    hour: shifted.getUTCHours(),
    minute: shifted.getUTCMinutes(),
  };
}

function fromZonedLocal(value: string, timeZone: string): Date {
  const [datePart, timePart = "00:00"] = value.split("T");
  const [y, m, d] = datePart.split("-").map(Number);
  const [hh, mm] = timePart.split(":").map(Number);
  const asUtc = Date.UTC(y, m - 1, d, hh, mm);
  const guess = new Date(asUtc - getTimeZoneOffsetMinutes(timeZone, new Date(asUtc)) * 60_000);
  return new Date(asUtc - getTimeZoneOffsetMinutes(timeZone, guess) * 60_000);
}

// 2) 한국어 음절(종성 = (code - 0xAC00) % 28) 및 숫자 받침 판별
const DIGITS_WITH_FINAL = new Set(["0", "1", "3", "6", "7", "8"]);
const JOSA_PAIRS: Record<"이/가" | "은/는" | "을/를" | "과/와", [string, string]> = {
  "이/가": ["이", "가"],
  "은/는": ["은", "는"],
  "을/를": ["을", "를"],
  "과/와": ["과", "와"],
};

function hasFinalConsonant(word: string): boolean {
  const last = word.trim().slice(-1);
  if (!last) return false;
  if (/[0-9]/.test(last)) return DIGITS_WITH_FINAL.has(last);
  const code = last.charCodeAt(0);
  if (code >= 0xac00 && code <= 0xd7a3) {
    return (code - 0xac00) % 28 !== 0;
  }
  return false;
}

function josa(word: string, pair: keyof typeof JOSA_PAIRS): string {
  const [withFinal, withoutFinal] = JOSA_PAIRS[pair];
  return `${word}${hasFinalConsonant(word) ? withFinal : withoutFinal}`;
}

// 3) ICU 중괄호·태그를 보존하는 pseudo-locale 변환
const PSEUDO_MAP: Record<string, string> = {
  a: "ā",
  d: "đ",
  e: "ē",
  i: "î",
  l: "ļ",
  o: "ō",
  r: "ŕ",
  t: "ŧ",
};

function pseudoString(message: string): string {
  let out = "";
  let depth = 0;
  let inTag = false;
  let letters = 0;
  for (const ch of message) {
    if (ch === "{") depth++;
    if (ch === "<") inTag = true;
    if (depth === 0 && !inTag) {
      out += PSEUDO_MAP[ch] ?? ch;
      if (/[a-z]/i.test(ch)) letters++;
    } else {
      out += ch;
    }
    if (ch === "}") depth--;
    if (ch === ">") inTag = false;
  }
  return `[${out}${"~".repeat(Math.ceil(letters * 0.4))}]`;
}

// 4) Provider 스코프 격리 스토어 팩토리
function createLocationStore(initial: { sharing: boolean; partnerLat: number | null }) {
  let state = { ...initial };
  return {
    getState: () => state,
    receivePartnerLocation: (lat: number) => {
      state = { ...state, sharing: true, partnerLat: lat };
    },
  };
}

function runTests() {
  // 가짜 시계(ClockDate 패턴) 시뮬레이션: Date 서브클래싱은 프로토타입이 깨지지만 순수 함수는 불변
  const NativeDate = Date;
  class ClockDateMock extends NativeDate {
    constructor(value?: string | number | Date) {
      super(value ?? "2026-07-01T15:00:00Z");
      return new NativeDate(value ?? "2026-07-01T15:00:00Z") as unknown as ClockDateMock;
    }
  }
  class BrokenTzSubclass extends ClockDateMock {
    customHour() {
      return 99;
    }
  }
  const broken = new BrokenTzSubclass("2026-07-01T15:00:00Z");
  assert.equal(typeof (broken as unknown as { customHour?: unknown }).customHour, "undefined");

  // 순수 오프셋 계산은 ClockDate 인스턴스에서도 뉴욕 서머타임(EDT, UTC-4) 11:00을 정확히 산출
  const ny = partsIn(broken, "America/New_York");
  assert.deepEqual(ny, { y: 2026, m: 7, d: 1, hour: 11, minute: 0 });

  // 2패스 DST 검증: 2026-11-01 미국 서머타임 종료(02:00 -> 01:00 복귀) 이후 03:30은 EST(-5h)
  const afterFallBack = fromZonedLocal("2026-11-01T03:30", "America/New_York");
  assert.equal(afterFallBack.toISOString(), "2026-11-01T08:30:00.000Z");

  // 한국어 조사: 받침 유무 및 숫자 편명 판별
  assert.equal(josa("서준", "이/가"), "서준이");
  assert.equal(josa("지우", "이/가"), "지우가");
  assert.equal(josa("KE081", "이/가"), "KE081이");
  assert.equal(josa("KE082", "이/가"), "KE082가");

  // pseudo-locale: ICU placeholder와 태그 이름 보존
  const ps = pseudoString("Read <terms>{name}</terms> late");
  assert.ok(ps.includes("<terms>{name}</terms>"));
  assert.ok(ps.startsWith("[Rēāđ "));

  // 재페어링 시 새 Provider 인스턴스는 이전 공간의 좌표를 물려받지 않음
  const space1Store = createLocationStore({ sharing: true, partnerLat: null });
  space1Store.receivePartnerLocation(40.7128);
  const space2Store = createLocationStore({ sharing: false, partnerLat: null });
  assert.equal(space1Store.getState().partnerLat, 40.7128);
  assert.equal(space2Store.getState().partnerLat, null);
}

runTests();
```

### 4.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `tzOffset` 계산에 매 렌더 비용이 들지 않습니까?**
>   **A.** `HomeLayout` 아래 `us-scene.tsx`와 `chat-view.tsx`의 날짜/시각 표시는 최대 수십 건이며, `useNow`가 60초 간격으로만 시각 상태를 갱신합니다. `tzOffset` 내부는 `Intl.DateTimeFormat` 인스턴스 생성을 최소화해 수 마이크로초 내에 끝나므로 캐시 무효화 복잡도 없이 DST 전환 시점까지 정확히 반영됩니다.
> - **Q. 왜 `space-stores.ts`의 스토어를 `create` 대신 `createStore`(바닐라) + React Context로 감쌉니까?**
>   **A.** 전역 `create()` 훅은 모듈 스코프에 싱글턴을 두기 때문에, Next.js App Router SSR 환경에서 요청 간 누수 위험이 있고 로그아웃 후 재페어링 시 명시적 초기화를 누락하면 이전 공간 좌표가 남습니다. `createStore` 팩토리를 Provider의 `useState`에 묶으면 컴포넌트 트리 언마운트 시점과 상태 수명이 1:1로 일치합니다.
> - **Q. `josa.ts`는 영어 단어가 이름에 들어올 때 어떻게 처리합니까?**
>   **A.** 현재 `hasFinalConsonant`는 한글 음절(`0xAC00~0xD7A3`)과 숫자(`0~9`) 끝자리만 받침 유무를 판별하며, 영문자 끝자리는 받침 없음으로 처리합니다. 영문 음차 받침 규칙이 필요할 경우 별도 발음 매핑을 확장할 수 있습니다.

**운영 한계:**
- `e2e/polish.spec.ts`의 `page.clock.install` 테스트와 `useNow`의 `useLayoutEffect`는 첫 페인트 직전 클라이언트 시각으로 DOM을 즉시 교정하지만, 사용자가 JavaScript를 비활성화한 환경에서는 서버가 그린 시각(`renderedAt()`)에 머뭅니다.
- 무라우트 i18n 구조상 정적 HTML CDN 캐싱 대신 요청 단위 동적 SSR(`cookies`/`Accept-Language` 확인)을 수행하므로 홈 영역은 항상 사용자 세션·언어별 동적 렌더링으로 동작합니다.

---

<a id="ch5-lbs-compliance-geofence-meetup"></a>
## 5장. 위치정보법(LBS) 동의·즉시 파기 원자성, 1시간 버킷 업서트 및 지오펜스

### 5.1 문제 정의와 기저 런타임·시스템 원리

한국에서 위치 기반 서비스를 운영할 때는 「위치정보의 보호 및 이용 등에 관한 법률(위치정보법)」의 기술적·절차적 요건을 단순 약관 페이지가 아니라 백엔드 데이터 파이프라인으로 구현해야 합니다. 동시에 실시간 위치 공유와 지오펜스(도착 알림)는 GPS 오차와 빈번한 주기 전송이라는 물리적 노이즈를 다뤄야 합니다.

이 도메인이 해결해야 하는 네 가지 핵심 문제는 다음과 같습니다.

1. **옵트인 동의와 철회 즉시 파기:** 위치정보법 제19조에 따라 위치기반서비스 약관 동의 없이 위치 공유를 켤 수 없으며, 공유를 끄면(동의 철회) 기존 위치 좌표(`LocationPing`)와 이용·제공 사실 확인자료(`LocationProvision`)를 지체 없이 파기해야 합니다. 특히 꺼진 동안에는 새로운 `send`가 일어나지 않으므로 쓰기 시점 정리 루틴에 맡기면 마지막 1주일 치 좌표가 영구히 남는 문제가 생깁니다.
2. **제공 사실 기록 폭증과 동시 업서트 경합(위치정보법 제16조 제2항):** 위치는 15초마다 전송되고, 홈 요약(`home.summary`), Android 위젯(`home.widget`), 날씨 조회(`weather.forSpace`), 지오펜스 도착 알림 등 상대 위치 또는 위치에서 파생된 거리·날씨(`derived`)가 상대에게 전달될 때마다 자동 기록되어야 합니다. 매 건마다 새 행을 삽입하면 테이블이 급격히 팽창하며, 반대로 조회 후 업데이트하면 동시 요청 시 유니크 충돌이 발생합니다.
3. **별도 크론 없는 6개월 보관 만료 정리 및 30일 모아 통보(제19조 제4항):** 확인자료는 6개월 이상(186일) 보관 후 파기해야 하며, 30일 주기로 제공 내역을 모아서 통보해야 하지만 상주형 크론 워커가 없습니다. 또한 동시에 들어온 여러 위치 전송이 모두 30일 경과 조건을 통과하면 중복 푸시 알림이 발송됩니다.
4. **GPS 경계 흔들림과 안드로이드 14+ 백그라운드 제약:** 실내·기지국 좌표는 `accuracy`가 수백 미터까지 튀어 지오펜스 반경(`radiusM`) 경계에서 "안 ↔ 밖"이 반복되며 알림 스팸을 유발합니다. 또한 Android 14+에서 `ACCESS_BACKGROUND_LOCATION` 없이 백그라운드 포그라운드 서비스 승격을 시도하면 조용히 실패합니다.

### 5.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) 동의 검증·즉시 파기 및 쓰기 스로틀(`location.ts`)**

`location.setSharing`(`src/server/trpc/routers/location.ts`)은 `enabled === true`일 때 `consent === true`를 강제하고 `locationConsentAt`을 기록하며, `enabled === false`로 전환할 때는 `locationConsentAt: null`과 함께 해당 사용자의 `LocationPing` 및 `LocationProvision`을 즉시 삭제한 뒤 실시간으로 `"location-sharing"` 브로드캐스트를 발행해 상대 지도 UI가 즉시 숨겨지게 합니다.

```ts
// src/server/trpc/routers/location.ts
      await prisma.user.update({
        where: { id: ctx.session.user.id },
        data: {
          locationSharingEnabled: input.enabled,
          locationConsentAt: input.enabled ? new Date() : null,
        },
      });
      if (!input.enabled) {
        await prisma.locationPing.deleteMany({ where: { userId: ctx.session.user.id } });
        await deleteLocationProvisions(ctx.session.user.id);
      }
```

`location.send`는 클라이언트가 15초 간격(`SEND_THROTTLE_MS = 15000`)으로 호출하되, 서버는 10초 버킷(`locationSendCheck`)으로 한 번 더 막고 초과 시 에러 토스트 대신 마지막 스냅샷을 반환해 정상 UX를 깨지 않습니다. 또한 저장할 때마다 7일 지난 공간 내 `LocationPing`을 함께 정리합니다.

**2) 1시간 버킷 `ON CONFLICT` 업서트, 186일 정리 및 CAS 30일 모아 통보**

`src/server/location-provision.ts`의 `recordLocationProvision`은 별도 크론 없이 쓰기 시점에 세 가지 작업을 완결합니다.
- **1시간 버킷 병합:** `(subjectId, recipientId, kind, hourStart)` 복합 유니크 키 위에서 PostgreSQL 네이티브 `INSERT ... ON CONFLICT DO UPDATE`를 실행해 동시 요청도 단 한 행에 `count + 1`, `LEAST(firstAt)`, `GREATEST(lastAt)`으로 원자 병합합니다.
- **6개월 보관 만료 정리:** 매 기록 시점마다 `hourStart < now - 186일`인 해당 주인의 만료 행을 삭제합니다.
- **30일 모음 통보 CAS 선점:** 마지막 통보 시각(`locationNoticeAt ?? locationConsentAt`)으로부터 30일이 지났을 때 `where: { id: subjectId, locationNoticeAt: noticeAt }` 조건부 `updateMany`로 `claimed === 1`을 얻은 단일 요청만 30일 요약 푸시를 발송합니다.

```ts
// src/server/location-provision.ts
export async function recordLocationProvision(
  subjectId: string,
  recipientId: string,
  kind: LocationProvisionKind,
  now = new Date(),
) {
  const hourStart = new Date(Math.floor(now.getTime() / HOUR) * HOUR);
  await prisma.$executeRaw`
    INSERT INTO "LocationProvision" ("id", "subjectId", "recipientId", "kind", "hourStart", "firstAt", "lastAt", "count")
    VALUES (${randomUUID()}, ${subjectId}, ${recipientId}, ${kind}::"LocationProvisionKind", ${hourStart}, ${now}, ${now}, 1)
    ON CONFLICT ("subjectId", "recipientId", "kind", "hourStart")
    DO UPDATE SET "count" = "LocationProvision"."count" + 1,
                  "firstAt" = LEAST("LocationProvision"."firstAt", EXCLUDED."firstAt"),
                  "lastAt" = GREATEST("LocationProvision"."lastAt", EXCLUDED."lastAt")`;
  await prisma.locationProvision.deleteMany({
    where: {
      subjectId,
      hourStart: { lt: new Date(now.getTime() - LOCATION_PROVISION_RETENTION_MS) },
    },
  });
  await noticeIfDue(subjectId, now);
}
```

**3) 지오펜스 히스테리시스, 원자적 도착 알림 및 만남 지도 비파괴 상한**

`src/lib/geofence.ts`는 GPS 오차 반경(`accuracyM`)이 지오펜스 반경(`fence.radiusM`)보다 크면 상태 전이를 유보하고, 진입은 `distanceM <= radiusM`로, 이탈은 `distanceM - accuracyM > radiusM + 50`으로 비대칭 히스테리시스(`GEOFENCE_EXIT_MARGIN_M = 50`)를 적용합니다. 또한 `geofence.create`는 "현재 위치로 등록" UI에 맞춰 `isInside: true`로 생성해 등록 직후 거짓 도착 알림을 방지하고, `checkGeofenceArrivals`는 `updateMany({ where: { id: fence.id, isInside: fence.isInside }, data: { isInside } })`의 `count === 1`인 요청만 `"arrival"` 제공 기록과 푸시를 보냅니다.

만남 지도(`src/server/trpc/routers/meetup.ts`)는 무료 한도(20곳)를 넘었을 때 과거 핀을 영구 삭제하던 초기 방식을 폐기하고, 모든 핀을 보존한 채 최신 20곳만 반환하고 나머지 개수(`hidden`)를 알려 주어 유료 전환 시 과거 핀이 즉시 복원되도록 바꿨습니다.

### 5.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 LBS 동의/철회 즉시 파기, 1시간 버킷 `ON CONFLICT` 병합, 186일 만료 정리, 동시 호출 중 단 1회만 성공하는 30일 모아 통보 CAS 선점, 그리고 지오펜스 히스테리시스 상태 전이를 검증합니다.

```ts
import assert from "node:assert/strict";

type ProvisionKind = "live" | "latest" | "derived" | "arrival";

interface ProvisionBucket {
  subjectId: string;
  recipientId: string;
  kind: ProvisionKind;
  hourStartMs: number;
  firstAtMs: number;
  lastAtMs: number;
  count: number;
}

interface LbsUser {
  id: string;
  sharing: boolean;
  consentAtMs: number | null;
  noticeAtMs: number | null;
}

const HOUR_MS = 3_600_000;
const DAY_MS = 24 * HOUR_MS;
const RETENTION_MS = 186 * DAY_MS;
const NOTICE_PERIOD_MS = 30 * DAY_MS;

class InMemoryLbsStore {
  users = new Map<string, LbsUser>();
  pings: Array<{ userId: string; capturedAtMs: number }> = [];
  buckets = new Map<string, ProvisionBucket>();
  sentNotices: Array<{ subjectId: string; totalCount: number }> = [];

  setSharing(userId: string, enabled: boolean, consent: boolean, nowMs: number) {
    if (enabled && !consent) throw new Error("PRECONDITION_FAILED:consentRequired");
    const u = this.users.get(userId)!;
    u.sharing = enabled;
    u.consentAtMs = enabled ? nowMs : null;
    if (!enabled) {
      this.pings = this.pings.filter((p) => p.userId !== userId);
      for (const [k, b] of this.buckets) {
        if (b.subjectId === userId) this.buckets.delete(k);
      }
    }
  }

  recordProvision(subjectId: string, recipientId: string, kind: ProvisionKind, nowMs: number) {
    const hourStartMs = Math.floor(nowMs / HOUR_MS) * HOUR_MS;
    const key = `${subjectId}:${recipientId}:${kind}:${hourStartMs}`;
    const prev = this.buckets.get(key);
    if (!prev) {
      this.buckets.set(key, {
        subjectId,
        recipientId,
        kind,
        hourStartMs,
        firstAtMs: nowMs,
        lastAtMs: nowMs,
        count: 1,
      });
    } else {
      prev.count += 1;
      prev.firstAtMs = Math.min(prev.firstAtMs, nowMs);
      prev.lastAtMs = Math.max(prev.lastAtMs, nowMs);
    }

    // 186일(6개월+) 지난 확인자료 정리
    const cutoff = nowMs - RETENTION_MS;
    for (const [k, b] of this.buckets) {
      if (b.subjectId === subjectId && b.hourStartMs < cutoff) {
        this.buckets.delete(k);
      }
    }

    // 30일 모아 통보 CAS 선점
    const u = this.users.get(subjectId);
    if (!u?.consentAtMs) return;
    const since = u.noticeAtMs && u.noticeAtMs > u.consentAtMs ? u.noticeAtMs : u.consentAtMs;
    if (nowMs - since < NOTICE_PERIOD_MS) return;

    // 조건부 UPDATE 시뮬레이션 (expectedNoticeAt === u.noticeAtMs)
    const expectedNoticeAt = u.noticeAtMs;
    if (u.noticeAtMs !== expectedNoticeAt) return;
    u.noticeAtMs = nowMs;

    let totalCount = 0;
    for (const b of this.buckets.values()) {
      if (b.subjectId === subjectId && b.lastAtMs >= since && b.firstAtMs <= nowMs) {
        totalCount += b.count;
      }
    }
    if (totalCount > 0) this.sentNotices.push({ subjectId, totalCount });
  }
}

function nextGeofenceState(
  fence: { radiusM: number; isInside: boolean },
  distanceM: number,
  accuracyM = 0,
): boolean {
  if (accuracyM > fence.radiusM) return fence.isInside;
  if (!fence.isInside) return distanceM <= fence.radiusM;
  return !(distanceM - accuracyM > fence.radiusM + 50);
}

function runTests() {
  const store = new InMemoryLbsStore();
  const t0 = 1_700_000_000_000;
  store.users.set("a", { id: "a", sharing: false, consentAtMs: null, noticeAtMs: null });

  // 1) 동의 없이 공유 켜기 차단
  assert.throws(() => store.setSharing("a", true, false, t0), /consentRequired/);
  store.setSharing("a", true, true, t0);
  store.pings.push({ userId: "a", capturedAtMs: t0 });

  // 2) 같은 1시간 버킷 안의 3회 전송은 단일 행(count=3)으로 병합
  store.recordProvision("a", "b", "live", t0 + 10_000);
  store.recordProvision("a", "b", "live", t0 + 25_000);
  store.recordProvision("a", "b", "live", t0 + 40_000);
  assert.equal(store.buckets.size, 1);
  const bucket = [...store.buckets.values()][0];
  assert.equal(bucket.count, 3);

  // 3) 30일 후 두 번 연속 기록 시 모아 통보는 정확히 1회만 발행
  const t30 = t0 + NOTICE_PERIOD_MS + 1000;
  store.recordProvision("a", "b", "live", t30);
  store.recordProvision("a", "b", "live", t30 + 15_000);
  assert.equal(store.sentNotices.length, 1);
  assert.equal(store.sentNotices[0].totalCount, 4);

  // 4) 186일 이후 기록 시 최초 버킷 자동 정리
  const t190 = t0 + 190 * DAY_MS;
  store.recordProvision("a", "b", "live", t190);
  const remaining = [...store.buckets.values()];
  assert.equal(remaining.some((b) => b.hourStartMs <= t0), false);

  // 5) 공유 끄기(동의 철회) 시 좌표 및 확인자료 즉시 전량 삭제
  store.setSharing("a", false, false, t190 + 1000);
  assert.equal(store.pings.length, 0);
  assert.equal(store.buckets.size, 0);
  assert.equal(store.users.get("a")?.consentAtMs, null);

  // 6) 지오펜스 히스테리시스
  assert.equal(nextGeofenceState({ radiusM: 200, isInside: false }, 150, 250), false); // 정확도 불량 유보
  assert.equal(nextGeofenceState({ radiusM: 200, isInside: false }, 180, 20), true); // 진입
  assert.equal(nextGeofenceState({ radiusM: 200, isInside: true }, 230, 10), true); // 여유 50m 내 유지
  assert.equal(nextGeofenceState({ radiusM: 200, isInside: true }, 270, 10), false); // 270-10 > 250 이탈
}

runTests();
```

### 5.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. 동의 철회 시 확인자료(`LocationProvision`)까지 즉시 삭제하면 법적 보관 의무(6개월)와 충돌하지 않습니까?**
>   **A.** `hamkke`의 위치기반서비스 이용약관(`src/legal/location.*.ts`, 5절) 및 `src/server/location-provision.ts`는 동의 철회(공유 끄기) 또는 회원 탈퇴 시 보유 중인 위치정보와 이용·제공 사실 확인자료를 지체 없이 파기하도록 설계되어 있으며, 반대로 공유가 켜져 있는 동안에는 186일(6개월 초과) 동안 자동 보존한 뒤 만료된 행만 쓰기 시점에 정리합니다.
> - **Q. `noticeIfDue`가 크론 없이 다음 제공 시점에 동작하면, 위치 공유를 켠 뒤 한 달 넘게 아무도 위치를 보지 않을 때는 통보가 나가지 않습니까?**
>   **A.** 맞습니다. 위치가 실제로 상대에게 제공(실시간 전송·최신 위치 조회·파생 거리/날씨·도착 알림)될 때만 기록이 늘어나므로, 제공이 전혀 발생하지 않은 기간에는 새로 모아서 통보할 제공 내역 자체가 없습니다. 또한 설정 시트의 `location.providedRecently`에서 최근 30일 제공 횟수를 언제든 상시 조회할 수 있습니다.
> - **Q. Android에서 왜 백그라운드 위치 추적을 포기하고 포그라운드 전용으로 제한했습니까?**
>   **A.** 실기기 테스트 결과 Android 14+에서는 `ACCESS_BACKGROUND_LOCATION` 권한과 Play 스토어 백그라운드 위치 사용목적 심사 없이 `foregroundServiceType="location"` 서비스 승격이 조용히 실패했습니다. `src/lib/location-native.ts`는 `backgroundTitle`/`backgroundMessage`를 비워 앱 포그라운드 감시(`distanceFilter: 50`)만 수행하고, 감시 시작 프로미스(`watcher`)를 추적해 조기 언마운트 누수를 막습니다.

**운영 한계:**
- 지오펜스(`geofence`)는 사용자가 앱을 열어 포그라운드 `location.send`를 전송하는 시점에만 평가되므로, 앱이 완전히 닫힌 상태에서 공항에 도착하면 앱을 다시 열기 전까지 도착 푸시가 발송되지 않습니다.
- `location.setSharing(false)` 이후 `broadcastToSpace`가 실패하면 상대 화면의 지도는 다음 새로고침 또는 `partnerStatus` 조회 전까지 직전 좌표를 잠시 표시할 수 있으나, 서버 DB의 `LocationPing`은 이미 삭제된 상태입니다.

---

<a id="ch6-billing-play-widget-r2"></a>
## 6장. Advisory Lock 구독 직렬화, Google Play 대체 결제·Glance 위젯 및 R2 승격

### 6.1 문제 정의와 기저 런타임·시스템 원리

경제적 경계(유료 구독, 무료 용량·개수 한도, 외부 결제 보고, 미디어 스토리지 과금)는 두 사용자의 동시 요청이나 클라이언트 우회 시도가 발생했을 때 즉시 금전적·무결성 장애로 직결됩니다.

1. **공간 단위 구독 및 무료 쿼터 TOCTOU 경합:** 두 멤버가 동시에 "프리미엄 구독" 버튼을 누르면 같은 공간(`Space`)에 Stripe Customer 또는 Checkout 세션이 두 개 생성되어 이중 결제가 발생할 수 있습니다. 반대로 무료 사진 29장에서 동시에 5장을 등록하거나 남은 저장 용량 직전에 대용량 업로드를 동시에 등록하면 `count`·`sum` 검사만으로는 한도를 돌파합니다.
2. **웹훅 비순서성 및 해지 후 재구독 충돌:** Stripe 웹훅은 이벤트 순서를 보장하지 않으며, 한 공간이 구독을 해지했다가 재구독하면 새 `stripeSubscriptionId`가 부여되므로 구독 ID가 아니라 `spaceId` 기준으로 업서트하지 않으면 `Space`당 1개 유니크 제약 충돌이 납니다.
3. **Google Play 한국 대체 결제 의무와 24시간 보고:** Android Play 배포 앱에서 외부 결제(Stripe Checkout)를 열려면 Play Billing Library의 "Alternative Billing Only" 흐름(사용 가능 여부 확인 → Google 안내 대화상자 → 거래 토큰 발급)을 거쳐야 하며, 결제 완료·갱신·환불 내역을 24시간 이내에 RS256 서비스 계정 JWT 인증으로 Play Developer API(`externalTransactions`)에 멱등 보고해야 합니다.
4. **Cloudflare R2 직접 업로드 위변조와 고아 파일, 그리고 Android 홈 위젯 세션 동기화:** 서버리스 함수 본문 크기 제한을 피하기 위해 브라우저가 R2에 직접 PUT하되, 주소만 받고 등록하지 않는 고아 파일, 남의 공간 키 지정, 허위 크기·형식 신고를 막아야 합니다. 또한 Android Jetpack Glance 위젯은 앱을 열지 않고도 상대 시차와 거리를 표시하되 로그아웃 시 이전 계정 캐시가 남지 않아야 합니다.

### 6.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) `pg_advisory_xact_lock` 기반 공간 구독·업로드 직렬화 및 중복 결제 자동 환불**

결제 시작(`billing.createCheckoutSession`)과 미디어 등록(`withUploadRegistrationLock`)은 각각 `checkout:${spaceId}`와 `uploads:${spaceId}` 키의 `pg_advisory_xact_lock` 트랜잭션 안에서 한도·중복을 직렬 검사합니다.

```ts
// src/server/trpc/routers/billing.ts
      return prisma.$transaction(
        async (tx) => {
          await tx.$executeRaw`SELECT pg_advisory_xact_lock(hashtext(${`checkout:${spaceId}`}))`;

          const [space, existing] = await Promise.all([
            tx.space.findUniqueOrThrow({ where: { id: spaceId } }),
            tx.subscription.findUnique({ where: { spaceId } }),
          ]);
          if (existing?.status === "active") {
            throw new TRPCError({ code: "BAD_REQUEST", message: translator(ctx.locale)("errors.alreadySubscribed") });
          }

          let customerId = space.stripeCustomerId ?? existing?.stripeCustomerId;
          if (!customerId) {
            customerId = (
              await stripe.customers.create({
                email: ctx.session.user.email ?? undefined,
                metadata: { spaceId },
              })
            ).id;
          }
          if (space.stripeCustomerId !== customerId) {
            await tx.space.update({ where: { id: spaceId }, data: { stripeCustomerId: customerId } });
          }

          const open = await stripe.checkout.sessions.list({ customer: customerId, status: "open" });
          const mine = open.data.filter(
            (s) => s.mode === "subscription" && s.metadata?.spaceId === spaceId && s.url,
          );
          const reusable = mine.find((s) => (s.metadata?.playToken ?? undefined) === playToken);
          if (reusable) return { url: reusable.url! };
          for (const stale of mine) await stripe.checkout.sessions.expire(stale.id);

          const metadata: Record<string, string> = playToken ? { spaceId, playToken } : { spaceId };
          const session = await stripe.checkout.sessions.create({
            mode: "subscription",
            customer: customerId,
            line_items: [{ price: process.env.STRIPE_PREMIUM_PRICE_ID!, quantity: 1 }],
            success_url: `${ctx.baseUrl}/home?checkout=success`,
            cancel_url: `${ctx.baseUrl}/home?checkout=cancel`,
            subscription_data: { metadata },
            metadata,
          });
          return { url: session.url! };
        },
        { timeout: 20_000, maxWait: 20_000 },
      );
```

잠금 아래에서 외부 Stripe API를 최대 2~3회 왕복하므로 Prisma 기본 트랜잭션 타임아웃(5초) 대신 `{ timeout: 20_000, maxWait: 20_000 }`을 명시했습니다. 웹훅 수신부(`src/app/api/webhooks/stripe/route.ts`)는 서명 검증 후 이벤트 페이로드를 신뢰하지 않고 `stripe.subscriptions.retrieve(event.data.object.id)`로 최신 상태를 재조회하며, 만약 이미 다른 활성 구독이 존재한다면 `resolveDuplicate`가 새 구독을 멱등 키(`cancel-duplicate-...`, `refund-duplicate-...`)로 즉시 해지·환불합니다.

**2) Android Kotlin 대체 결제 플러그인 + RS256 Play 보고(`PlayExternalTransaction`)**

`AlternativeBillingPlugin.kt`는 Play Billing Library 9.1의 `enableAlternativeBillingOnly()` 클라이언트로 `isAvailable` → `showInformationDialog`(UI 스레드) → `createReportingToken` 순서를 강제하고, 받은 `externalTransactionToken`을 `billing.createCheckoutSession` 메타데이터(`playToken`)로 넘깁니다. 결제 성공(`invoice.paid`) 및 환불(`charge.refunded`) 웹훅이 도착하면 `src/server/play-reporting.ts`가 `jose`의 `importPKCS8` + `SignJWT`(`RS256`)로 OAuth 토큰을 교환한 뒤 Google Play API에 보고합니다.

```ts
// src/server/play-reporting.ts
export function toMicros(amount: number, currency: string) {
  const unit = ZERO_DECIMAL.has(currency.toLowerCase()) ? BigInt(1_000_000) : BigInt(10_000);
  return (BigInt(Math.round(amount)) * unit).toString();
}
// ...
  await callPlay(`externalTransactions?externalTransactionId=${encodeURIComponent(invoice.id)}`, {
    originalPreTaxAmount: { priceMicros: toMicros(preTax, currency), currency },
    originalTaxAmount: { priceMicros: toMicros(tax, currency), currency },
    transactionTime: new Date(paidAt * 1000).toISOString(),
    recurringTransaction: {
      ...(first
        ? { initialExternalTransactionId: first.id }
        : { externalTransactionToken: subscription.playToken }),
      externalSubscription: { subscriptionType: "RECURRING" },
    },
    userTaxAddress: { regionCode: invoice.customer_address?.country ?? "KR" },
  });
```

최초 청구서는 `externalTransactionToken`을, 갱신 청구서는 DB(`PlayExternalTransaction`)에서 조회한 첫 거래 ID(`initialExternalTransactionId`)를 넘기며, `409 Conflict` 응답은 이미 보고된 거래의 재시도로 간주해 성공 처리합니다. 보고 설정이나 네트워크가 실패하면 예외를 던져 웹훅이 500을 반환하고 Stripe가 24시간 내에 자동 재전송하도록 유도합니다.

**3) Jetpack Glance 홈 위젯, `TextClock` 및 로그아웃 캐시 파기**

`HamkkeWidget.kt`는 배터리·네트워크 낭비 없이 매분 상대 현지 시각을 갱신하기 위해 `AndroidRemoteViews`로 네이티브 `TextClock`(`setTimeZone`)을 삽입해 기기 시계가 직접 시각을 그리게 했습니다. 데이터 조달은 `WidgetRepository.kt`가 WebView와 동일 프로세스의 `CookieManager` 세션 쿠키를 `/api/widget`으로 실어 보내며, `MainActivity.onPause()`에서 `CookieManager.getInstance().flush()` 후 위젯을 즉시 갱신합니다. 오프라인일 때는 `SharedPreferences`(`KEY_LAST`) 캐시로 폴백하되, 서버가 `401`(`signed-out`)이나 `403`(`unpaired`)을 반환하면 즉시 `prefs.edit().remove(KEY_LAST).apply()`로 캐시를 파기해 타인/이전 계정의 정보가 홈 화면에 남지 않게 합니다.

**4) Cloudflare R2 `pending/` 서명 업로드 검증·승격과 매직 바이트 심화**

`src/lib/r2.ts`는 AWS SDK v3의 자동 체크섬 헤더가 R2 PUT 서명과 충돌하는 문제를 막기 위해 `requestChecksumCalculation: "WHEN_REQUIRED"`를 지정하고, `ContentType`과 `ContentLength`를 presigned `PutObjectCommand` 서명에 바인딩합니다. 클라이언트가 `pending/{folder}/{spaceId}/{uuid}` 임시 경로로 업로드한 뒤 등록 API를 호출하면, `verifyUpload`(`src/server/uploads.ts`)가 `withUploadRegistrationLock` 내부에서 키 정규식 검증, `headUpload`(`HeadObjectCommand`)로 실제 크기·`ContentType` 확인, `assertStorageAvailable` 실제 용량 재검사 후 `promoteUpload`(`CopyObjectCommand` + `DeleteObjectCommand`)로 정식 키로 승격합니다.

이 저장소(`a0404c5`)의 `verifyUpload`는 R2가 저장한 `ContentType` 메타데이터와 크기를 검증하는 수준에 머물러 있으나, 악의적 클라이언트가 `image/png` 서명을 받은 뒤 임의의 바이너리를 같은 `Content-Type`으로 PUT할 수 있는 위협을 완전히 닫으려면 `GetObjectCommand({ Range: "bytes=0-15" })`로 파일 앞 16바이트 매직 바이트 시그니처를 대조하는 방어 계층을 추가할 수 있습니다.

### 6.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 `pg_advisory_xact_lock` 업로드/구독 직렬화, `toMicros` 정밀 통화 변환 및 Play 거래 멱등 보고, 위젯 로그아웃 캐시 파기 상태 머신, R2 `pending/` 키·메타데이터 검증 및 첫 16바이트 매직 바이트 시그니처 판별을 표준 라이브러리만으로 검증합니다.

```ts
import assert from "node:assert/strict";

// 1) Play micro 단위 변환 및 멱등 보고
const ZERO_DECIMAL = new Set(["krw", "jpy", "vnd", "clp", "pyg", "ugx", "xaf", "xof"]);
function toMicros(amount: number, currency: string): string {
  const unit = ZERO_DECIMAL.has(currency.toLowerCase()) ? 1_000_000n : 10_000n;
  return (BigInt(Math.round(amount)) * unit).toString();
}

interface PlayTxRecord {
  id: string;
  stripeSubscriptionId: string;
  initialTransactionId: string;
  totalAmount: number;
  preTaxAmount: number;
  refundedAmount: number;
}

class PlayReporter {
  records = new Map<string, PlayTxRecord>();
  apiCalls: Array<{ path: string; body: Record<string, unknown> }> = [];

  reportPaid(invoiceId: string, subId: string, playToken: string | null, total: number, tax: number, currency: string) {
    if (!playToken || total <= 0) return;
    if (this.records.has(invoiceId)) return; // 멱등
    const first = [...this.records.values()].find((r) => r.stripeSubscriptionId === subId);
    const preTax = total - tax;
    this.apiCalls.push({
      path: `externalTransactions?externalTransactionId=${invoiceId}`,
      body: {
        preTaxMicros: toMicros(preTax, currency),
        recurring: first ? { initialExternalTransactionId: first.id } : { externalTransactionToken: playToken },
      },
    });
    this.records.set(invoiceId, {
      id: invoiceId,
      stripeSubscriptionId: subId,
      initialTransactionId: first?.id ?? invoiceId,
      totalAmount: total,
      preTaxAmount: preTax,
      refundedAmount: 0,
    });
  }
}

// 2) R2 pending/ 검증 + 첫 16바이트 매직 바이트 시그니처 검증
function detectMagicMime(head16: Uint8Array): string | null {
  if (head16.length >= 3 && head16[0] === 0xff && head16[1] === 0xd8 && head16[2] === 0xff) {
    return "image/jpeg";
  }
  if (head16.length >= 8 && head16[0] === 0x89 && head16[1] === 0x50 && head16[2] === 0x4e && head16[3] === 0x47) {
    return "image/png";
  }
  if (
    head16.length >= 12 &&
    head16[0] === 0x52 && head16[1] === 0x49 && head16[2] === 0x46 && head16[3] === 0x46 &&
    head16[8] === 0x57 && head16[9] === 0x45 && head16[10] === 0x42 && head16[11] === 0x50
  ) {
    return "image/webp";
  }
  if (head16.length >= 4 && head16[0] === 0x47 && head16[1] === 0x49 && head16[2] === 0x46 && head16[3] === 0x38) {
    return "image/gif";
  }
  return null;
}

// 3) 공간 단위 잠금 기반 업로드 한도 직렬화
class UploadGate {
  private locks = new Map<string, Promise<void>>();
  moments = new Map<string, string[]>();

  private async withLock<T>(spaceId: string, fn: () => Promise<T>): Promise<T> {
    const prev = this.locks.get(spaceId) ?? Promise.resolve();
    let release!: () => void;
    const cur = new Promise<void>((r) => {
      release = r;
    });
    this.locks.set(spaceId, prev.then(() => cur));
    await prev;
    try {
      return await fn();
    } finally {
      release();
    }
  }

  async registerMoment(spaceId: string, key: string, claimedType: string, head16: Uint8Array): Promise<boolean> {
    const prefix = `pending/moments/${spaceId}/`;
    if (!key.startsWith(prefix)) throw new Error("BAD_REQUEST:wrongSpace");
    if (detectMagicMime(head16) !== claimedType) throw new Error("BAD_REQUEST:magicMismatch");

    return this.withLock(spaceId, async () => {
      const list = this.moments.get(spaceId) ?? [];
      await Promise.resolve(); // 동시 경합 양보
      if (list.length >= 30) return false;
      list.push(key.slice("pending/".length));
      this.moments.set(spaceId, list);
      return true;
    });
  }
}

// 4) Android 위젯 캐시 상태 머신
function loadWidgetState(
  prefs: Map<string, string>,
  response: { httpStatus: number; body?: { status: string; partnerName?: string } } | null,
) {
  const KEY_LAST = "last_ok_json";
  if (response === null) {
    const cached = prefs.get(KEY_LAST);
    return cached ? { mode: "cached-ready", data: JSON.parse(cached) } : { mode: "offline" };
  }
  if (response.httpStatus === 200 && response.body?.status === "ok") {
    prefs.set(KEY_LAST, JSON.stringify(response.body));
    return { mode: "ready", data: response.body };
  }
  prefs.delete(KEY_LAST); // 401/403 시 즉시 캐시 파기
  return { mode: response.body?.status === "unpaired" ? "unpaired" : "signed-out" };
}

async function runTests() {
  // 1) KRW/USD micros 및 첫/갱신 Play 보고 멱등성
  assert.equal(toMicros(4900, "KRW"), "4900000000");
  assert.equal(toMicros(499, "USD"), "4990000");
  const reporter = new PlayReporter();
  reporter.reportPaid("in_1", "sub_1", "tok_play", 4900, 445, "KRW");
  reporter.reportPaid("in_1", "sub_1", "tok_play", 4900, 445, "KRW"); // 중복 무시
  reporter.reportPaid("in_2", "sub_1", "tok_play", 4900, 445, "KRW"); // 갱신
  assert.equal(reporter.apiCalls.length, 2);
  assert.deepEqual(reporter.apiCalls[1].body.recurring, { initialExternalTransactionId: "in_1" });

  // 2) 무료 29장에서 동시 2건 등록 시 정확히 1건만 승격(한도 30 준수)
  const gate = new UploadGate();
  gate.moments.set("sp1", Array.from({ length: 29 }, (_, i) => `moments/sp1/f${i}`));
  const pngMagic = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  const [u1, u2] = await Promise.all([
    gate.registerMoment("sp1", "pending/moments/sp1/new1", "image/png", pngMagic),
    gate.registerMoment("sp1", "pending/moments/sp1/new2", "image/png", pngMagic),
  ]);
  assert.equal([u1, u2].filter(Boolean).length, 1);
  assert.equal(gate.moments.get("sp1")?.length, 30);

  // 위조된 HTML 바이트를 image/png로 등록 시도하면 거부
  const htmlBytes = new TextEncoder().encode("<html><script>alert(1)</script></html>");
  await assert.rejects(
    () => gate.registerMoment("sp1", "pending/moments/sp1/evil", "image/png", htmlBytes),
    /magicMismatch/,
  );

  // 3) 위젯 캐시 로그아웃 파기
  const prefs = new Map<string, string>();
  loadWidgetState(prefs, { httpStatus: 200, body: { status: "ok", partnerName: "지우" } });
  assert.equal(loadWidgetState(prefs, null).mode, "cached-ready");
  assert.equal(loadWidgetState(prefs, { httpStatus: 401 }).mode, "signed-out");
  assert.equal(prefs.has("last_ok_json"), false);
}

await runTests();
```

### 6.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `withUploadRegistrationLock`에서 `promoteUpload`(R2 복사·삭제)를 한 뒤 DB `tx.moment.create` 커밋이 실패하면 어떻게 됩니까?**
>   **A.** `promoteUpload`가 이미 `pending/` 파일을 정식 경로로 옮기고 `pending/`을 삭제한 뒤에 DB 트랜잭션이 롤백되면, 정식 경로에 DB 행이 없는 고아 파일이 남아 `pending/` 1일 수명 주기 규칙에도 잡히지 않고 `storageUsage` 합계에서도 누락되는 한계가 존재합니다. 반면 삭제(`moment.delete`)에서는 R2를 먼저 지우고 DB 행을 삭제하므로 R2 실패 시 행이 남아 재시도가 가능합니다.
> - **Q. `hamkke` 저장소(`a0404c5`)의 `verifyUpload`는 R2 `HeadObject` 외에 실제 파일 바이트(매직 바이트)까지 검사합니까?**
>   **A.** 현재 커밋(`a0404c5`)의 `verifyUpload`(`src/server/uploads.ts`)는 키 경로 정규식(`pending/{folder}/{spaceId}/{uuid}`)과 `headUpload`가 반환하는 `ContentType`·`ContentLength`만 검사합니다. 서명된 PUT URL이 `Content-Type`을 고정하므로 요청 변조는 막히지만, 공격자가 처음부터 `Content-Type: image/png`로 발급받은 URL에 실행 파일이나 HTML을 올리는 경우까지 차단하려면 `6.3`에서 검증한 `Range: bytes=0-15` 매직 바이트 시그니처 검사를 `verifyUpload`에 추가해야 합니다.
> - **Q. Google Play 한국 대체 결제 미지원 기기(해외 계정 등)에서는 결제가 어떻게 동작합니까?**
>   **A.** `AlternativeBillingPlugin.isAvailable()`이 `false`를 반환하면 `canCheckoutHere()`가 `false`가 되어 앱 내 결제 진입 버튼 자체를 숨깁니다. Play 정책상 대체 결제가 불가능한 사용자를 외부 웹 결제로 우회 유도하는 것 자체가 정책 위반이기 때문입니다.

**운영 한계:**
- `src/lib/plan.ts`의 `isPremiumOpen()`은 환경 변수 `PREMIUM_OPEN === "1"`일 때만 유료 결제를 개방하며, 기본 설정에서는 결제 UI와 `billing.createCheckoutSession` API 진입을 모두 차단한 채 운영합니다.
- Android 홈 화면 위젯의 `TextClock`은 기기 OS 언어로 AM/PM 문자열을 그리므로, 앱에서 언어를 바꾸더라도 오전/오후 어순(`a h:mm` vs `h:mm a`)만 `WidgetStrings`를 따르고 실제 오전/오후/AM/PM 글자는 기기 시스템 로케일을 따릅니다.

---

<a id="ch7-observability-stripe-sim-deploy"></a>
## 7장. 전 런타임 PII 스크러빙, 로컬 Stripe 시뮬레이터 및 무중단 승격 배포

### 7.1 문제 정의와 기저 런타임·시스템 원리

서비스가 공개 배포 단계에 들어가면 장애 진단(Sentry), 결제 E2E 자동화(Stripe), 그리고 스키마 변경을 동반한 프로덕션 배포 세 영역에서 운영 위험이 집중됩니다.

1. **오류 추적과 개인정보 유출:** 2인 전용 프라이빗 앱에서 오류 리포트(`Sentry`)에 대화 본문, 이메일 주소, GPS 좌표(`lat`/`lng`), 인증 토큰, 초대코드, URL 쿼리 문자열(`?token=...`), 또는 스택 프레임 지역 변수(`frame.vars`)가 그대로 실려 외부 SaaS로 전송되면 개인정보처리방침 위반이자 심각한 정보 유출이 됩니다. 또한 서버(Node.js)·엣지·브라우저 세 런타임 중 어느 한 곳이라도 필터가 빠지면 누출이 발생합니다.
2. **외부 테스트 키 의존 E2E 취약성:** Stripe 테스트 API 키가 없는 로컬 워크트리나 포크 PR, 혹은 외부 네트워크가 불안정한 CI 환경에서 구독 E2E 시나리오를 건너뛰면(`test.skip`), 결제·웹훅·중복 환불 로직이 배포 직전까지 검증되지 않는 사각지대가 됩니다.
3. **선 마이그레이션·후 배포의 스키마 충돌과 자동 Git 배포 레이스:** Vercel의 기본 Git 통합 자동 배포를 켜 둔 채 GitHub Actions에서 마이그레이션을 돌리면, 새 코드가 먼저 배포되어 아직 없는 컬럼을 조회하거나, 반대로 빌드가 깨졌는데 운영 DB 마이그레이션만 먼저 적용되는 사고가 발생합니다. 또한 파이프라인에서 `vercel deploy | tail -n 1` 실행 시 `pipefail`이 없으면 빌드 실패를 성공으로 착각할 수 있습니다.

### 7.2 설계 판단, 기각한 대안과 실제 저장소 경계 코드

**1) 3대 런타임 공통 `scrubEvent` PII 스크러버 (`src/lib/sentry-scrub.ts`)**

런타임별로 별도 설정을 두는 대신 `src/lib/sentry-options.ts` 하나를 서버(`instrumentation.ts`), 엣지, 브라우저(`instrumentation-client.ts`)가 공유합니다. `tracesSampleRate: 0`, `sendDefaultPii: false`로 성능 추적·세션 리플레이를 끄고, `beforeSend: scrubEvent`가 모든 이벤트의 키 이름·문자열·요청·스택 지역 변수를 재귀 정제합니다.

```ts
// src/lib/sentry-scrub.ts
export function isSensitiveKey(key: string) {
  return key
    .split(/[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])/)
    .some((word) => SENSITIVE_WORDS.has(word.toLowerCase()));
}

export function scrubEvent(event: ErrorEvent): ErrorEvent {
  if (event.user) event.user = event.user.id ? { id: event.user.id } : undefined;

  if (event.request) {
    const userAgent = event.request.headers?.["user-agent"];
    event.request = {
      method: event.request.method,
      url: event.request.url ? stripQuery(event.request.url) : undefined,
      headers: userAgent ? { "user-agent": userAgent } : undefined,
    };
  }

  if (event.message) event.message = scrubString(event.message);
  for (const exception of event.exception?.values ?? []) {
    if (exception.value) exception.value = scrubString(exception.value);
    for (const frame of exception.stacktrace?.frames ?? []) delete frame.vars;
  }

  if (event.extra) event.extra = scrubObject(event.extra);
  if (event.contexts) event.contexts = scrubValue(event.contexts, 0) as ErrorEvent["contexts"];
  if (event.breadcrumbs) {
    event.breadcrumbs = event.breadcrumbs.map((crumb) => ({
      ...crumb,
      message: crumb.message && scrubString(crumb.message),
      data: crumb.data && scrubObject(crumb.data),
    }));
  }
  return event;
}
```

`isSensitiveKey`는 정규식 전방탐색 `(?<=[a-z0-9])(?=[A-Z])`으로 `partnerEmail`, `access_token`, `inviteCode`, `lat`처럼 카멜·스네이크 케이스가 섞인 키를 단어 단위로 쪼개어 `SENSITIVE_WORDS`에 걸리면 키 자체를 제거합니다. 동시에 `contexts`는 SDK가 채우는 기기 정보(`os.name`, `browser.name`)를 유지하기 위해 키를 지우지 않고 값 안의 이메일·쿼리만 마스킹하는 정교한 경계를 둡니다.

**2) 외부 키 없는 로컬 Stripe 서명 웹훅 시뮬레이터 (`scripts/stripe-sim.mjs`)**

단순히 `billing` 함수를 모킹하는 대신, `src/lib/stripe.ts`가 `STRIPE_SIMULATOR_URL` 환경 변수에 따라 공식 `Stripe` SDK의 `protocol`/`host`/`port`만 로컬 HTTP 서버(`scripts/stripe-sim.mjs`)로 돌립니다. 시뮬레이터는 `/v1/customers`, `/v1/checkout/sessions`, `/v1/subscriptions`, `/v1/refunds`, `/c/pay/{id}` 결제창, 그리고 `Stripe.webhooks.generateTestHeaderString({ payload, secret })`로 서명한 웹훅 전송까지 실제 Stripe API와 동일하게 동작합니다. 덕분에 `scripts/harness/with-e2e.sh`가 시크릿 부재 시 자동으로 시뮬레이터를 띄워 실제 앱 코드와 서명 검증 경로를 그대로 통과합니다.

**3) `--skip-domain` 선빌드 → 마이그레이션 → 스모크 테스트 → `vercel promote` 승격 파이프라인**

`vercel.json`에서 `"git": { "deploymentEnabled": false }`로 Vercel 자동 배포를 끄고, `.github/workflows/ci.yml`의 `deploy` 잡이 네 단계를 순차 강제합니다.

```yaml
# .github/workflows/ci.yml
      - name: 운영 배포 만들기(Vercel에서 빌드, 도메인은 아직 이전 배포에)
        id: deploy
        shell: bash
        run: |
          url=$(npx --yes "$VERCEL_CLI" deploy --prod --skip-domain --token="$VERCEL_TOKEN" | tail -n 1)
          echo "url=$url" >> "$GITHUB_OUTPUT"
          echo "새 배포: $url"
      - name: 운영 DB 마이그레이션(도메인을 넘기기 전에)
        run: npx prisma migrate deploy
        env:
          DATABASE_URL: ${{ secrets.PRODUCTION_DATABASE_URL }}
      - name: 스모크 테스트(새 배포 주소)
        run: scripts/smoke-deploy.sh "${{ steps.deploy.outputs.url }}"
      - name: 도메인 넘기기
        run: npx --yes "$VERCEL_CLI" promote "${{ steps.deploy.outputs.url }}" --yes --token="$VERCEL_TOKEN"
```

1. **선빌드 (`--skip-domain`):** `shell: bash`(`-eo pipefail`) 아래에서 Vercel이 새 코드를 먼저 빌드합니다. 빌드가 실패하면 DB 마이그레이션을 건드리지 않고 즉시 중단합니다.
2. **DB 마이그레이션:** IPv6 미지원 GitHub 러너 제약을 피하기 위해 IPv4 Session pooler(`PRODUCTION_DATABASE_URL`)로 `prisma migrate deploy`를 적용합니다. 이때 이전 배포 코드가 아직 도메인을 서빙 중이므로 컬럼 삭제·이름 변경은 반드시 두 번의 배포로 나누어 하위 호환을 지킵니다.
3. **스모크 검증 (`scripts/smoke-deploy.sh`):** 승격 전 임시 URL에 `x-vercel-protection-bypass` 헤더와 함께 `/api/health`(DB `SELECT 1`만 확인하고 외부 API 장애 전파 차단), `/login`, `/legal/privacy`를 최대 6회(5초 간격) 재시도해 모두 `200`을 확인합니다.
4. **무중단 승격 (`vercel promote`):** 스모크가 통과한 뒤에만 운영 도메인을 새 배포로 넘깁니다.

### 7.3 무의존성 표준 API 재구현과 불변식 실행 검증

아래 코드는 `scrubEvent`의 키·문자열·스택 변수 정제, HMAC-SHA256 Stripe 웹훅 서명 생성 및 상수 시간(`timingSafeEqual`) 검증, 그리고 선빌드→마이그레이션→스모크→승격 배포 파이프라인의 실패 차단 불변식을 실행 검증합니다.

```ts
import assert from "node:assert/strict";
import { createHmac, timingSafeEqual } from "node:crypto";

// 1) Sentry PII 스크러버 재구현
const SENSITIVE_WORDS = new Set([
  "email", "name", "content", "text", "body", "message", "caption", "label",
  "lat", "lng", "lon", "latitude", "longitude", "coords", "location",
  "token", "cookie", "cookies", "authorization", "secret", "password", "key", "ip", "invite",
]);
const EMAIL_RE = /[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi;
const REDACTED = "[걸러냄]";

function stripQuery(value: string): string {
  return value.replace(/(https?:\/\/[^\s?#"']+|\/[^\s?#"']*)\?[^\s#"']*/g, "$1");
}

function scrubString(value: string): string {
  return stripQuery(value.replace(EMAIL_RE, REDACTED));
}

function isSensitiveKey(key: string): boolean {
  return key
    .split(/[^A-Za-z0-9]+|(?<=[a-z0-9])(?=[A-Z])/)
    .some((word) => SENSITIVE_WORDS.has(word.toLowerCase()));
}

function scrubObject(obj: Record<string, unknown>, depth = 0): Record<string, unknown> {
  if (depth >= 6) return { truncated: REDACTED };
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(obj)) {
    if (isSensitiveKey(k)) continue;
    if (typeof v === "string") out[k] = scrubString(v);
    else if (v && typeof v === "object" && !Array.isArray(v)) out[k] = scrubObject(v as Record<string, unknown>, depth + 1);
    else out[k] = v;
  }
  return out;
}

interface SimpleErrorEvent {
  user?: { id?: string; email?: string };
  request?: { url?: string; headers?: Record<string, string> };
  message?: string;
  extra?: Record<string, unknown>;
  frames?: Array<{ filename: string; vars?: Record<string, unknown> }>;
}

function scrubEvent(ev: SimpleErrorEvent): SimpleErrorEvent {
  if (ev.user) ev.user = ev.user.id ? { id: ev.user.id } : undefined;
  if (ev.request) {
    const ua = ev.request.headers?.["user-agent"];
    ev.request = {
      url: ev.request.url ? stripQuery(ev.request.url) : undefined,
      headers: ua ? { "user-agent": ua } : undefined,
    };
  }
  if (ev.message) ev.message = scrubString(ev.message);
  if (ev.extra) ev.extra = scrubObject(ev.extra);
  for (const f of ev.frames ?? []) delete f.vars;
  return ev;
}

// 2) Stripe 웹훅 서명 생성 및 상수 시간 검증
function signStripeWebhook(payload: string, secret: string, timestampSec: number): string {
  const sig = createHmac("sha256", secret).update(`${timestampSec}.${payload}`).digest("hex");
  return `t=${timestampSec},v1=${sig}`;
}

function verifyStripeWebhook(payload: string, header: string, secret: string, nowSec: number): boolean {
  const parts = Object.fromEntries(header.split(",").map((kv) => kv.split("=")));
  const t = Number(parts.t);
  const v1 = parts.v1;
  if (!Number.isFinite(t) || !v1 || Math.abs(nowSec - t) > 300) return false;
  const expected = createHmac("sha256", secret).update(`${t}.${payload}`).digest("hex");
  const a = Buffer.from(v1, "hex");
  const b = Buffer.from(expected, "hex");
  return a.length === b.length && timingSafeEqual(a, b);
}

// 3) 선빌드 → 마이그레이션 → 스모크 → 승격 게이트
async function runPromotePipeline(steps: {
  build: () => Promise<string | null>;
  migrate: () => Promise<boolean>;
  smoke: (url: string) => Promise<boolean>;
  promote: (url: string) => Promise<void>;
}) {
  const candidateUrl = await steps.build();
  if (!candidateUrl) return "ABORT_BEFORE_MIGRATE";
  const migrated = await steps.migrate();
  if (!migrated) return "ABORT_AT_MIGRATE";
  const healthy = await steps.smoke(candidateUrl);
  if (!healthy) return "KEEP_PREVIOUS_DOMAIN";
  await steps.promote(candidateUrl);
  return "PROMOTED";
}

async function runTests() {
  // 1) Sentry 스크러빙: camelCase 키, 이메일, 쿼리 토큰, cookie 헤더, 스택 vars 제거
  const cleaned = scrubEvent({
    user: { id: "u_123", email: "user@example.com" },
    request: {
      url: "https://hamkke.app/api/auth/callback?token=secret123",
      headers: { "user-agent": "Chrome/130", cookie: "authjs=xyz", authorization: "Bearer abc" },
    },
    message: "Failed for alice@test.com at /home?invite=AB23CD",
    extra: { partnerEmail: "bob@test.com", userLat: 37.5, safeStep: "checkout" },
    frames: [{ filename: "route.ts", vars: { apiKey: "sk_live_xxx" } }],
  });
  assert.deepEqual(cleaned.user, { id: "u_123" });
  assert.equal(cleaned.request?.url, "https://hamkke.app/api/auth/callback");
  assert.deepEqual(cleaned.request?.headers, { "user-agent": "Chrome/130" });
  assert.equal(cleaned.message, "Failed for [걸러냄] at /home");
  assert.deepEqual(cleaned.extra, { safeStep: "checkout" });
  assert.equal("vars" in (cleaned.frames?.[0] ?? {}), false);

  // 2) Stripe 웹훅 서명 검증 및 변조·만료 차단
  const body = JSON.stringify({ type: "invoice.paid" });
  const nowSec = 1_700_000_000;
  const header = signStripeWebhook(body, "whsec_simulator", nowSec);
  assert.equal(verifyStripeWebhook(body, header, "whsec_simulator", nowSec + 10), true);
  assert.equal(verifyStripeWebhook(`${body} `, header, "whsec_simulator", nowSec + 10), false);
  assert.equal(verifyStripeWebhook(body, header, "whsec_simulator", nowSec + 400), false);

  // 3) 배포 게이트: 빌드 실패 시 DB 마이그레이션 미실행, 스모크 실패 시 promote 미실행
  let migrated = false;
  let promoted = false;
  const r1 = await runPromotePipeline({
    build: async () => null,
    migrate: async () => {
      migrated = true;
      return true;
    },
    smoke: async () => true,
    promote: async () => {
      promoted = true;
    },
  });
  assert.equal(r1, "ABORT_BEFORE_MIGRATE");
  assert.equal(migrated, false);

  const r2 = await runPromotePipeline({
    build: async () => "https://preview-123.vercel.app",
    migrate: async () => true,
    smoke: async () => false,
    promote: async () => {
      promoted = true;
    },
  });
  assert.equal(r2, "KEEP_PREVIOUS_DOMAIN");
  assert.equal(promoted, false);
}

await runTests();
```

### 7.4 설계 검증 Q&A와 운영 한계

> **설계 검증 Q&A**
> - **Q. `/api/health`가 외부 API(Stripe, R2, FCM) 상태를 확인하지 않고 DB `SELECT 1`만 검사하는 이유는 무엇입니까?**
>   **A.** 가용성 모니터가 수분 간격으로 헬스 엔드포인트를 두드릴 때 외부 의존성까지 호출하면 외부 서비스의 일시 장애나 레이트 리밋이 곧바로 애플리케이션 전체의 다운 판정(`503`)으로 전이되기 때문입니다. 또한 응답 본문에는 버전이나 스택 추적 등 내부 정보를 싣지 않고 `{ status: "ok" \| "unavailable" }`만 반환합니다.
> - **Q. CI `deploy` 잡에서 왜 GitHub Actions 러너가 아니라 Vercel 클라우드 빌드를 실행합니까?**
>   **A.** 운영 환경 변수(Firebase, Supabase, Stripe 등)가 Vercel Project Settings에 쓰기 전용 Secret으로 저장되어 있어 `vercel pull`로 받아올 수 없기 때문입니다. `--skip-domain`으로 Vercel 측 환경 변수가 주입된 프로덕션 빌드를 먼저 만들고, 마이그레이션과 스모크를 통과한 뒤 `promote`로 도메인을 전환합니다.
> - **Q. `scripts/stripe-sim.mjs`는 실제 Stripe 테스트 모드와 어떤 차이가 있습니까?**
>   **A.** 로컬 HTTP 서버로 고객·체크아웃·구독·청구서·환불 상태 머신과 표준 `Stripe-Signature` 웹훅을 재현하고 `/__sim` 엔드포인트로 장애(`faults`) 주입까지 지원하지만, 실제 카드 네트워크 3D Secure 인증이나 Stripe 호스팅 UI의 실제 렌더링은 포함하지 않습니다.

**운영 한계:**
- `sentry-scrub.ts`의 키 필터링은 `SENSITIVE_WORDS` 사전 및 이메일 정규식에 기반하므로, 사전에 등록되지 않은 새 키 이름(예: 커스텀 식별자 `address`)에 담긴 비이메일 문자열까지는 자동 제거하지 못합니다.
- `prisma migrate deploy`가 스모크 테스트보다 먼저 실행되므로, 만약 스모크 테스트가 실패해 도메인 전환이 보류되더라도 이미 적용된 DB 마이그레이션은 이전 배포 코드와 하위 호환되어야 합니다(파괴적 열 삭제·이름 변경은 다음 배포로 분리 필수).

---

<a id="appendix-subsystem-cheatsheet"></a>
## 부록 A. 서브시스템별 핵심 불변식 · 장애 조건 · 설계 선택 요약표

| 서브시스템 (수록 장) | 핵심 불변식 | 주요 장애 · 공격 시나리오 | 설계 선택 및 방어 패턴 |
| :--- | :--- | :--- | :--- |
| **공간 격리 · 페어링 · RLS** ([1장](#ch1-space-isolation-rls-ratelimit)) | 활성 `Space` 멤버십 ≤ 2인, 전 `public` 테이블 RLS 활성화, 인스턴스당 DB 풀 `max: 5` | 동시 초대코드 입력 3인 공간 생성, 무차별 대입, Supabase Data API 우회 조회, Pooler 고갈 | `spaceProcedure` 단일 미들웨어, `UPDATE ... WHERE status='pending'` (`count===1`), 선예약·반환 레이트 리밋, `db-security.test.ts` |
| **실시간 · 푸시 · Pull 도메인** ([2장](#ch2-realtime-tokens-and-domain-invariants)) | `space:{id}` 읽기 전용 / `:presence` 쓰기 격리, 미개봉 캡슐 `content: null`, 답 전 파트너 답 은닉 | Realtime `event='typing'` RLS 차단, 가짜 메시지 주입, 알림 중복, UTC 기준 Streak 오차 | `ES256` `space_id` JWT, `realtime_topic_policies` 토픽 분리, `connection()` 동적 SW, `deliveredAt: null` 조건부 열람, 타임존 `AT TIME ZONE` |
| **비행 추정 · 태양시** ([3장](#ch3-bcbp-great-circle-solar-sky)) | BCBP PII(성명·PNR·좌석) 비저장, 태평양 인접 경도차 ≤ `180°`, 날씨 타임아웃 `2s` 격리 | 12월→1월 연도 오판, 날짜변경선 지도 선 끊김, Open-Meteo 지연으로 홈 SSR 마비 | 브라우저 내 BCBP 고정 오프셋 파싱, 구면 Slerp + `±360°` 보정, `resolveArrival` 20시간 탐색, 경도 태양시(`UTC + lng/15`) |
| **시간대 · 상태 · 다국어** ([4장](#ch4-timezone-hydration-stores-i18n)) | SSR-클라이언트 첫 렌더 일치, 재페어링 간 스토어 비공유, 비한국어 화면 한글 0자 | ICU 로케일 차이, Playwright `ClockDate` 프로토타입 단절, 전역 스토어 잔류 좌표, 조사 오표기 | `tzOffset` + `getUTC*` 순수 연산, `NowSeedProvider` + `useLayoutEffect`, Provider 스코프 바닐라 Zustand, `josa.ts`, `pseudo.ts` |
| **LBS 컴플라이언스 · 지오펜스** ([5장](#ch5-lbs-compliance-geofence-meetup)) | 동의 없는 공유 불가, 철회 시 즉시 파기, 1시간 버킷 단일 행 병합, 30일 통보 1회 선점 | 동시 제공 기록 유니크 충돌, 30일 푸시 중복 발송, GPS 오차 도착 알림 폭주, Android 14+ 백그라운드 실패 | `ON CONFLICT DO UPDATE`, 186일 쓰기 시점 정리, `locationNoticeAt` CAS 선점, 히스테리시스(`+50m`), 포그라운드 전용 감시 |
| **결제 · Play · 위젯 · R2** ([6장](#ch6-billing-play-widget-r2)) | 공간당 1구독, 무료 한도 직렬화, Play 거래 ID 멱등 보고, 로그아웃 위젯 캐시 즉시 파기 | 동시 구독 이중 결제, 웹훅 역전·재구독 충돌, 위젯 이전 계정 노출, R2 동시 등록 한도 초과 | `pg_advisory_xact_lock`, `resolveDuplicate` 자동 환불, `PlayExternalTransaction` + RS256, `SharedPreferences` 삭제, `pending/` 검증 승격 |
| **관측성 · 시뮬레이터 · 배포** ([7장](#ch7-observability-stripe-sim-deploy)) | Sentry 이벤트 내 PII 키·이메일·쿼리·스택 `vars` 제거, 스모크 통과 후에만 도메인 승격 | 스택 지역 변수 토큰 유출, Stripe 키 부재 E2E 스킵, 빌드 실패 시 DB 마이그레이션 선적용 | 전 런타임 공통 `scrubEvent`, `STRIPE_SIMULATOR_URL` HTTP 대역, `--skip-domain` + `pipefail` + `smoke-deploy.sh` + `vercel promote` |
