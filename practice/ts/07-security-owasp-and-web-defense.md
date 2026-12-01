# TypeScript (Node.js · Web Crypto) — OWASP 웹 보안 방어선(SSRF·경로 이탈·CSRF·CSP·상수 시간 서명)

> **기준 환경**: TypeScript 5.8 이상, Node.js 22.18 이상. 내장 모듈(`node:crypto`, `node:path`, `node:url`, `node:test`)만 쓰고 런타임 외부 패키지는 없다.
> **선행 원리 노트**: [nodejs-nestjs.md](../../web/nodejs-nestjs.md#validation-pipe-prototype-pollution-ssrf) (구획 6, 9) · [react-nextjs.md](../../web/react-nextjs.md#server-actions-security-and-303-redirect) (구획 8) · [05-security-and-sandboxing.md](../../cs/systems/05-security-and-sandboxing.md#oauth21-pkce-oidc-and-passkey) (구획 5–6)

## 이 문서의 목적

**외부에서 들어온 URL, 경로, 헤더, 서명을 검사하는 코드를 우회 표기에도 깨지지 않게 직접 작성할 수 있게 되는 것이 이 문서의 목적이다.**

만드는 것은 외부 패키지 없는 가드 모듈 묶음이다. SSRF 검증기, 업로드 디렉터리 경로 검증기, CSRF 검증기, 업로드·CSP·OAuth 코드 유틸리티, 웹훅 서명 검증기가 들어 있다. 마지막에는 방어 조건을 일부러 지운 변이 코드를 만들어, 테스트가 그 결함을 실제로 잡아내는지 확인한다.

| 용도 | 읽는 방법 |
| :--- | :--- |
| 기본기 학습 | 0장과 1장을 읽고 2장부터 7장까지 순서대로 따라간다. 각 장의 한 줄 요약, 완성 코드, 추적, 표를 읽은 뒤 테스트를 직접 실행한다. |
| 라이브 코딩·면접 대비 | 각 장의 "빼면 생기는 일" 표와 오답 해부, 종합 실습, 면접 꼬리질문을 본다. 종합 실습은 TODO 골격만 보고 처음부터 구현해 본다. |
| 실무 참고 | 선택 치트시트에서 상황에 맞는 모듈을 찾고 해당 절의 코드를 가져간다. 가져가기 전에 그 장의 한계 항목과 8장의 환경별 차이를 먼저 읽는다. |

**대상 독자**: 프로그래밍 경험은 있지만 Node.js 웹 보안 코드는 처음이거나 잊은 사람이다. 이미 아는 개념은 건너뛰고 완성 코드와 추적만 읽어도 된다.

### 채용 공고의 문구가 실제로 묻는 것

채용 공고에는 다음과 같은 문구가 자주 나온다.

- "웹 보안 취약점(XSS, CSRF, SSRF, 파일 업로드 위변조) 방어 및 시큐어 코딩"
- "암호학적 서명 검증(상수 시간 비교) 및 콘텐츠 보안 정책(CSP) 적용"
- "OWASP 웹 보안 취약점 방어 및 시큐어 코딩"

이 문구는 프레임워크 기본 미들웨어에 기대지 않고 다음 네 가지를 직접 할 수 있는지 묻는다.

1. 신뢰 경계를 지나는 입력이 우회 인코딩, 리다이렉트, 타이밍 부채널을 써도 깨지지 않는 검증기를 만든다.
2. 검증기의 방어 조건을 지우는 리팩터링을 테스트가 잡아내게 만든다.
3. 서명 검증에서 시간 윈도우, 길이, 원본 바이트를 정확히 다룬다.
4. 업로드 위장과 인라인 스크립트 실행을 바이트 검사와 CSP 해시로 막는다.

이 문서의 범위는 여기까지다. XSS의 핵심인 출력 이스케이프는 다루지 않고, 업로드 위장과 CSP 해시로 스크립트 실행을 막는 부분만 다룬다.

## 목차

- [0장. 시작하기](#0장-시작하기)
  - [0.1 설정 파일과 검증 명령](#01-설정-파일과-검증-명령)
  - [0.2 용어](#02-용어)
- [1장. 신뢰 경계와 네 가지 방어 규칙](#1장-신뢰-경계와-네-가지-방어-규칙)
  - [1.1 서로 독립인 사고 지점](#11-서로-독립인-사고-지점)
  - [1.2 네 가지 방어 규칙](#12-네-가지-방어-규칙)
  - [1.3 기준 공격 입력](#13-기준-공격-입력)
  - [1.4 네 단계 원형 함수](#14-네-단계-원형-함수)
- [2장. SSRF: 아웃바운드 URL 검증](#2장-ssrf-아웃바운드-url-검증)
  - [2.1 필요한 개념](#21-필요한-개념)
  - [2.2 IP 파서와 차단표](#22-ip-파서와-차단표)
  - [2.3 URL 검증과 홉별 재검증](#23-url-검증과-홉별-재검증)
  - [2.4 오답 해부와 재현 테스트](#24-오답-해부와-재현-테스트)
- [3장. 업로드 디렉터리 경로 격리](#3장-업로드-디렉터리-경로-격리)
  - [3.1 필요한 개념](#31-필요한-개념)
  - [3.2 완성 코드와 추적](#32-완성-코드와-추적)
  - [3.3 오답 해부와 재현 테스트](#33-오답-해부와-재현-테스트)
- [4장. CSRF: Fetch Metadata, Origin, 세션 바인딩 토큰](#4장-csrf-fetch-metadata-origin-세션-바인딩-토큰)
  - [4.1 필요한 개념](#41-필요한-개념)
  - [4.2 완성 코드와 추적](#42-완성-코드와-추적)
- [5장. 업로드 위장, CSP 해시, 일회용 OAuth 코드](#5장-업로드-위장-csp-해시-일회용-oauth-코드)
  - [5.1 업로드 매직 바이트와 쿼터](#51-업로드-매직-바이트와-쿼터)
  - [5.2 CSP 인라인 스크립트 해시](#52-csp-인라인-스크립트-해시)
  - [5.3 일회용 OAuth 코드](#53-일회용-oauth-코드)
- [6장. 웹훅 서명: 타임스탬프 결합과 상수 시간 비교](#6장-웹훅-서명-타임스탬프-결합과-상수-시간-비교)
  - [6.1 필요한 개념](#61-필요한-개념)
  - [6.2 완성 코드와 추적](#62-완성-코드와-추적)
  - [6.3 오답 해부와 재현 테스트](#63-오답-해부와-재현-테스트)
- [7장. 변이 게이트로 테스트의 빈틈 확인](#7장-변이-게이트로-테스트의-빈틈-확인)
  - [7.1 필요한 개념](#71-필요한-개념)
  - [7.2 완성 코드와 추적](#72-완성-코드와-추적)
- [8장. 환경별 변주](#8장-환경별-변주)
  - [8.1 환경에 따라 달라지는 점](#81-환경에-따라-달라지는-점)
  - [8.2 코드와 테스트](#82-코드와-테스트)
- [종합 실습: 서명된 파일 다운로드 검증기](#종합-실습-서명된-파일-다운로드-검증기)
- [면접 꼬리질문](#면접-꼬리질문)
- [선택 치트시트](#선택-치트시트)

---

<a id="ch0-getting-started"></a>
## 0장. 시작하기

### 0.1 설정 파일과 검증 명령

```bash
mkdir web-security-guard
cd web-security-guard
npm init -y
npm pkg set 'type=module' 'scripts.typecheck=tsc --noEmit' 'scripts.test=node --test "tests/**/*.test.ts"'
npm install -D typescript@^5.8.0 @types/node@^22.0.0
mkdir -p src tests
```

프로젝트 루트에 두 파일을 만든다. JSON은 주석을 허용하지 않으므로 파일 이름은 코드 블록 밖에 쓴다.

파일 이름: `package.json`

```json
{
  "name": "web-security-guard",
  "private": true,
  "type": "module",
  "scripts": {
    "typecheck": "tsc --noEmit",
    "test": "node --test \"tests/**/*.test.ts\""
  },
  "devDependencies": {
    "@types/node": "^22.0.0",
    "typescript": "^5.8.0"
  }
}
```

파일 이름: `tsconfig.json`

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "NodeNext",
    "moduleResolution": "NodeNext",
    "strict": true,
    "noEmit": true,
    "allowImportingTsExtensions": true,
    "erasableSyntaxOnly": true,
    "verbatimModuleSyntax": true,
    "skipLibCheck": true,
    "types": ["node"]
  },
  "include": ["src", "tests"]
}
```

| 설정 | 이유 |
| :--- | :--- |
| `"type": "module"` | `.ts` 파일을 ES 모듈로 실행한다. |
| `strict` | `null`과 `undefined`가 섞이는 경계 값 오류를 컴파일 단계에서 잡는다. |
| `noEmit` | `tsc`는 타입 검사만 하고 파일을 만들지 않는다. 실행은 Node.js가 맡는다. |
| `allowImportingTsExtensions` | `import ... from './owasp-guard.ts'`처럼 확장자를 쓴 경로를 허용한다. `noEmit`이 켜져 있어야 한다. |
| `erasableSyntaxOnly` | `enum`, `namespace`, 매개변수 프로퍼티처럼 코드를 만들어 내는 문법을 금지한다. Node.js가 타입만 지우고 실행할 수 있는 코드로 제한된다. TypeScript 5.8 이상에서 쓸 수 있다. |
| `verbatimModuleSyntax` | 타입만 가져올 때 `import type`을 쓰게 강제한다. 타입 제거 실행에서 import가 그대로 남는 사고를 막는다. |

검증 명령은 순서대로 실행한다.

```bash
npm install
npm run typecheck
npm test
```

도구가 해 주지 않는 것이 두 가지 있다.

- `node`는 타입을 지우고 실행할 뿐 검사하지 않는다. 타입 오류가 있어도 테스트는 돈다. 그래서 `typecheck`를 따로 실행한다.
- 테스트가 모두 통과해도 보안이 증명되지는 않는다. 방어 조건을 지워도 통과하는 테스트가 있기 때문이다. 이 빈틈은 7장에서 확인한다.

이 문서의 경로 예제는 POSIX 경로(`/srv/uploads`)를 기준으로 한다. Windows에서는 `path.sep`이 `\`라서 테스트 기대값이 달라진다. 이 차이는 8장에서 다룬다.

프로젝트 구조는 다음과 같다. 모든 파일 경로는 프로젝트 루트 기준이다.

```text
web-security-guard/
├── package.json
├── tsconfig.json
├── src/
│   ├── trust-boundary-prototype.ts   네 단계 원형 함수 (1장)
│   ├── owasp-guard.ts                SSRF, 경로 격리, CSRF 가드 (2~4장)
│   ├── redirect-probe.ts             Location만 읽는 프로브 (2장)
│   ├── web_security_pwa_tz.ts        매직 바이트, CSP 해시, 일회용 OAuth 코드 (5장)
│   ├── outbox-webhook-sse-graph.ts   웹훅 서명 검증 (6장)
│   ├── mutation-gate.ts              변이 게이트 (7장)
│   ├── env-variants.ts               환경별 변주 (8장)
│   ├── signed-download.ts            종합 실습
│   └── pitfalls/                     잘못된 코드 모음 (2, 3, 6장)
└── tests/                            장마다 하나 이상의 테스트 파일
```

### 0.2 용어

| 용어 | 뜻 |
| :--- | :--- |
| 신뢰 경계 | 서버가 통제하지 못하는 입력이 들어오는 지점. 요청 헤더, URL, 업로드 파일, 외부 서비스의 응답이 해당한다. |
| 정규화 | 같은 값의 여러 표기를 하나의 내부 표현으로 바꾸는 일. 검사는 정규화한 값에 대해서만 한다. |
| SSRF | 서버가 공격자가 고른 주소로 요청을 보내게 만들어, 내부망이나 클라우드 메타데이터에 접근하는 공격. |
| IPv4-매핑 IPv6 | 상위 80비트를 0, 다음 16비트를 `0xffff`, 하위 32비트를 IPv4 주소로 채운 IPv6 표기(`::ffff:0:0/96`). `::ffff:127.0.0.1`은 `::ffff:7f00:1`과 같은 주소다. |
| 링크로컬 대역 | `169.254.0.0/16`. 클라우드 인스턴스의 메타데이터 서버가 이 대역의 `169.254.169.254`에 있는 경우가 많다. |
| HMAC | 비밀 키와 메시지로 만든 서명. 같은 키를 가진 쪽만 같은 값을 만들 수 있다. |
| 상수 시간 비교 | 값이 얼마나 일치하는지에 따라 걸리는 시간이 달라지지 않는 비교. Node.js에서는 `crypto.timingSafeEqual`을 쓴다. |
| 리플레이 | 가로챈 정상 요청을 나중에 그대로 다시 보내는 공격. |
| Fetch Metadata | 브라우저가 요청에 붙이는 `Sec-Fetch-Site` 같은 헤더. 요청이 어느 출처에서 시작됐는지 알려 준다. |
| CSP | Content-Security-Policy. 페이지가 실행할 수 있는 스크립트의 출처와 해시를 제한하는 응답 헤더. |
| 매직 바이트 | 파일 맨 앞에 있는 고정 바이트열. PNG는 `89 50 4E 47 0D 0A 1A 0A`로 시작한다. |
| 변이 | 방어 조건을 일부러 지우거나 바꾼 코드. 테스트가 변이를 잡으면 사살(killed), 못 잡으면 생존(survived)이다. |

---

<a id="ch1-trust-boundaries-and-rules"></a>
## 1장. 신뢰 경계와 네 가지 방어 규칙

> **한 줄 요약**: 외부 입력은 표기를 먼저 하나로 정규화한 뒤 허용 목록과 상수 시간 비교로 판정하고, 그 뒤에 다음 계층으로 넘긴다.

### 1.1 서로 독립인 사고 지점

한 서버에 웹훅 URL 미리보기, 이미지 업로드, 상태 변경 API, 결제 웹훅 수신기가 함께 있다고 하자. 각 기능에는 따로따로 다음과 같은 구멍이 생긴다. 앞 사고가 뒤 사고의 원인이 되는 연쇄는 아니다.

- **URL 미리보기**: 공격자가 공개 도메인 `https://public.example.com/start`를 등록한다. 서버가 요청을 보내면 그 도메인이 `302 Location: http://[::ffff:169.254.169.254]/latest/meta-data/`를 돌려준다. 입력 문자열만 검사하는 필터는 이 두 번째 주소를 보지 못한다. 메타데이터 서비스가 토큰 없는 GET에 응답하는 설정이면 임시 자격증명이 읽힐 수 있다. 요청에 별도 토큰을 요구하는 설정은 피해를 줄여 주지만 SSRF 방어를 대신하지는 않는다.
- **파일 경로**: 업로드 디렉터리가 `/srv/uploads`일 때 `../uploads-evil/payload.sh`를 넣으면 `/srv/uploads-evil/payload.sh`로 풀린다. 이 문자열은 `/srv/uploads`로 시작하므로 `startsWith('/srv/uploads')` 검사를 통과한다.
- **업로드 위장**: `Content-Type: image/png`를 달고 HTML 파일을 올린다. 헤더만 믿으면 그 파일이 업로드 서비스와 같은 출처에서 HTML로 열려 Stored XSS가 될 수 있다.
- **상태 변경 요청**: 프록시가 `Sec-Fetch-Site`를 지워서 보내는 환경에서, 이 헤더가 없을 때 `Origin` 검사까지 건너뛰면 다른 출처의 `DELETE` 요청이 통과한다.
- **웹훅 서명**: 서명 헤더 길이를 확인하지 않고 `timingSafeEqual`을 부르면 짧은 서명 하나로 `RangeError`가 난다. 이 예외를 처리하는 코드가 없으면 그 요청은 `500`이 된다. 예외가 다른 곳에서 "통과"로 처리되도록 짜여 있지 않다면 인증이 뚫리지는 않는다. 문제는 서비스 거부와 로그 잡음이다.

### 1.2 네 가지 방어 규칙

| 규칙 | 구현 | 장 |
| :--- | :--- | :--- |
| 아웃바운드 URL은 문자열 블랙리스트 대신 정수로 파싱하고 홉마다 다시 검증한다. | `http:`와 `https:` 스킴, 자격증명 없는 URL만 허용한다. IPv4와 IPv6를 정수와 `Uint16Array`로 파싱하고, IPv4-매핑(`::ffff:0:0/96`)·호환(`::/96`)·NAT64(`64:ff9b::/96`) 주소를 하위 32비트로 풀어 IPv4 차단표로 검사한다. DNS 결과 전체와 리다이렉트 홉(`maxRedirects`)마다 반복한다. | 2장 |
| 경로와 업로드 본문은 정규화한 경계와 바이트로 판정한다. | 널 바이트를 먼저 거부하고, `path.resolve` 결과에 `path.sep`을 붙인 기준 경로로 하위 포함을 판정한다. 업로드는 클라이언트의 `Content-Type` 대신 첫 16바이트(`Range: bytes=0-15`)의 PNG·JPEG·WebP 시그니처와 플랜 쿼터를 대조한다. | 3장, 5장 |
| 상태 변경 요청은 여러 겹의 헤더 검사와 세션에 묶은 토큰으로 막는다. | `POST`·`PUT`·`PATCH`·`DELETE`에서 `Sec-Fetch-Site`, 필수 `Origin` 허용 목록, `sessionId:nonce` HMAC을 모두 검사한다. OAuth 인가 코드는 조회와 동시에 삭제해 재전송을 막는다. | 4장, 5장 |
| 서명 비교는 시간과 결합하고 상수 시간으로 한다. | 파싱 전 원본 바이트에 `${timestamp}.${rawBody}`로 HMAC을 계산해 ±300초 창을 강제하고, `byteLength`를 확인한 뒤 `timingSafeEqual`을 쓴다. 정적 HTML의 인라인 스크립트는 `'unsafe-inline'` 대신 본문의 Base64 `'sha256-...'` 해시만 허용한다. | 5장, 6장 |

### 1.3 기준 공격 입력

2장부터 6장까지 같은 공격 입력을 끝까지 추적한다.

| 경계 | 공격 입력 |
| :--- | :--- |
| 아웃바운드 URL | `https://public.example.com/start`가 DNS로 `93.184.216.34`를 돌려주고, 요청하면 `302 Location: http://[::ffff:169.254.169.254]/latest/meta-data/`를 응답한다. |
| 업로드 경로와 내용 | 기준 디렉터리 `/srv/uploads`, 상대 경로 `../uploads-evil/payload.sh`, 선언 MIME `image/png`인데 내용은 `<!DOCTYPE html>`이다. |
| 요청 위조 | `Sec-Fetch-Site` 없이 `Origin: https://evil.attacker.example`로 보낸 `DELETE` 요청이다. |
| 웹훅 | 타임스탬프 `1700000000`을 `nowSeconds = 1700000500`에 보낸 요청, 그리고 서명 `short-invalid-sig`다. |

이 네 경계는 서로 이어진 파이프라인이 아니다. 요청의 종류에 따라 각각 독립으로 쓰인다. 어떤 요청이 어느 경계를 지나는지는 문서 끝의 선택 치트시트에서 찾는다.

### 1.4 네 단계 원형 함수

프레임워크에 기대지 않고 신뢰 경계를 지나는 검증을 한 함수로 줄이면 네 단계가 된다. 2장부터는 이 단계를 경계마다 따로 구현한다.

```ts
// src/trust-boundary-prototype.ts
import { createHmac, timingSafeEqual } from 'node:crypto';
import path from 'node:path';

export interface BoundaryResult {
  allowed: boolean;
  reason?: string;
  normalized?: string;
}

export function runTrustBoundaryPrototype(input: {
  baseDir: string;
  untrustedRelPath: string;
  secret: string;
  timestampHeader: string;
  rawBody: string;
  providedHexSig: string;
  nowSeconds: number;
}): BoundaryResult {
  // Step ① 입력 정규화와 조기 형식 거부: 널 바이트, 시간창.
  if (input.untrustedRelPath.includes('\0')) {
    return { allowed: false, reason: 'NULL_BYTE_DETECTED' };
  }
  // parseInt('1700000000abc')는 1700000000을 돌려준다. 숫자만 있는 값으로 먼저 제한한다.
  const timestampText = input.timestampHeader.trim();
  if (!/^\d{1,12}$/.test(timestampText) || Math.abs(input.nowSeconds - Number(timestampText)) > 300) {
    return { allowed: false, reason: 'TIMESTAMP_OUT_OF_TOLERANCE' };
  }

  // Step ② 정규화 결과에 구분자 경계를 강제해 허용 경로 안쪽인지 판정한다.
  const resolvedBase = path.resolve(input.baseDir);
  const resolvedTarget = path.resolve(resolvedBase, input.untrustedRelPath);
  const baseWithSep = resolvedBase.endsWith(path.sep) ? resolvedBase : `${resolvedBase}${path.sep}`;
  if (resolvedTarget === resolvedBase || !resolvedTarget.startsWith(baseWithSep)) {
    return { allowed: false, reason: 'PATH_TRAVERSAL_BLOCKED' };
  }

  // Step ③ 시간이 결합된 기대 다이제스트를 만든다.
  const expectedBuf = Buffer.from(
    createHmac('sha256', input.secret).update(`${timestampText}.${input.rawBody}`).digest('hex'),
    'utf8',
  );
  const actualBuf = Buffer.from(input.providedHexSig.trim().toLowerCase(), 'utf8');

  // Step ④ 길이를 먼저 비교하고 상수 시간으로 비교한다.
  if (expectedBuf.byteLength !== actualBuf.byteLength || !timingSafeEqual(expectedBuf, actualBuf)) {
    return { allowed: false, reason: 'SIGNATURE_INVALID' };
  }
  return { allowed: true, normalized: resolvedTarget };
}
```

> **용어**: **신뢰 경계 정규화**란 외부 입력을 검사하기 전에 같은 내부 표현(정규화된 절대 경로, 소문자 Origin, 32비트 IPv4 정수, `Uint16Array(8)` IPv6 그룹, 원시 바이트열)으로 먼저 바꿔 우회 표기를 무력화하는 절차다.

기준 입력으로 추적한다. 타임스탬프 `1700000000`이 `nowSeconds = 1700000500`에 오면 차이가 500이라 Step ①에서 `TIMESTAMP_OUT_OF_TOLERANCE`로 끝난다. 시각이 범위 안이고 경로가 `../uploads-evil/payload.sh`이면 Step ②에서 `/srv/uploads-evil/payload.sh`가 `/srv/uploads/`로 시작하지 않아 `PATH_TRAVERSAL_BLOCKED`가 된다. 서명이 `short-invalid-sig`이면 Step ④에서 길이가 64와 17로 달라 `SIGNATURE_INVALID`가 되고 `timingSafeEqual`은 호출되지 않는다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| Step ①의 널 바이트 검사 | 널 바이트에서 문자열이 잘리는 계층으로 경로가 넘어가면 `\0` 뒤의 확장자 검사가 무의미해질 수 있다. |
| Step ①의 숫자 형식 제한 | `Number.parseInt`는 `'1700000000abc'`에서 `1700000000`을 돌려줘서 서명 입력과 헤더 값이 어긋난다. |
| Step ②의 `path.sep` | `/srv/uploads-evil/payload.sh`가 접두사 검사를 통과한다. |
| Step ③의 타임스탬프 결합 | 가로챈 요청을 시간이 지난 뒤 그대로 재전송해도 통과한다. |
| Step ④의 `byteLength` 선행 비교 | `short-invalid-sig`가 `timingSafeEqual`에서 `RangeError`를 일으켜 요청이 `500`이 된다. |

```ts
// tests/trust-boundary-prototype.test.ts
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { describe, it } from 'node:test';
import { runTrustBoundaryPrototype } from '../src/trust-boundary-prototype.ts';

const secret = 'proto-secret';
const rawBody = '{"event":"payment.success"}';
const timestampHeader = '1700000400';
const base = {
  baseDir: '/srv/uploads',
  untrustedRelPath: 'avatar.png',
  secret,
  timestampHeader,
  rawBody,
  providedHexSig: createHmac('sha256', secret).update(`${timestampHeader}.${rawBody}`).digest('hex'),
  nowSeconds: 1_700_000_500,
};

describe('runTrustBoundaryPrototype (POSIX 경로 기준)', () => {
  it('정상 입력을 정규화한 경로와 함께 허용한다', () => {
    assert.deepEqual(runTrustBoundaryPrototype(base), { allowed: true, normalized: '/srv/uploads/avatar.png' });
  });

  it('단계마다 자기 사유로 거부한다', () => {
    assert.equal(runTrustBoundaryPrototype({ ...base, untrustedRelPath: 'a\0.png' }).reason, 'NULL_BYTE_DETECTED');
    assert.equal(runTrustBoundaryPrototype({ ...base, timestampHeader: '1700000000' }).reason, 'TIMESTAMP_OUT_OF_TOLERANCE');
    assert.equal(runTrustBoundaryPrototype({ ...base, timestampHeader: `${timestampHeader}abc` }).reason, 'TIMESTAMP_OUT_OF_TOLERANCE');
    assert.equal(
      runTrustBoundaryPrototype({ ...base, untrustedRelPath: '../uploads-evil/payload.sh' }).reason,
      'PATH_TRAVERSAL_BLOCKED',
    );
    assert.equal(runTrustBoundaryPrototype({ ...base, providedHexSig: 'short-invalid-sig' }).reason, 'SIGNATURE_INVALID');
  });
});
```

---

<a id="ch2-ssrf-outbound-url-validation"></a>
## 2장. SSRF: 아웃바운드 URL 검증

> **한 줄 요약**: URL의 호스트를 IP 정수로 바꿔 차단 대역과 비교하고, DNS 결과 전체와 리다이렉트 홉마다 같은 검사를 반복한다.

2장부터 4장까지의 코드는 모두 `src/owasp-guard.ts` 한 파일에 이어 붙인다. 장마다 이어 붙일 부분을 따로 보여 준다.

### 2.1 필요한 개념

**문자열 비교가 막지 못하는 이유**는 같은 주소를 쓰는 표기가 많기 때문이다. Node.js의 URL 파서는 호스트를 다음처럼 정규화한다.

| 입력 | `new URL(...).hostname` |
| :--- | :--- |
| `http://0177.0.0.1/` | `127.0.0.1` |
| `http://0x7f.1/` | `127.0.0.1` |
| `http://2130706433/` | `127.0.0.1` |
| `http://127.1/` | `127.0.0.1` |
| `http://[::ffff:127.0.0.1]/` | `[::ffff:7f00:1]` |
| `http://[::ffff:169.254.169.254]/` | `[::ffff:a9fe:a9fe]` |
| `http://[0:0:0:0:0:ffff:7f00:1]/` | `[::ffff:7f00:1]` |

IPv4의 8진수, 16진수, 정수 표기는 URL 파서가 점 표기로 바꿔 준다. 따라서 `new URL`을 거친 호스트라면 IPv4는 점 표기 하나만 검사하면 된다. IPv6는 대괄호 안의 16진 그룹으로 바뀐다. 점 표기 꼬리가 있던 `::ffff:169.254.169.254`도 `::ffff:a9fe:a9fe`가 되므로, 입력 문자열에서 `169.254.169.254`를 찾는 필터는 이 형태를 놓친다.

**리다이렉트**는 별개의 문제다. 첫 URL만 검사하고 클라이언트가 3xx를 자동으로 따라가게 두면, 검사를 통과한 공개 주소가 내부 주소로 보내는 응답을 돌려줄 때 막을 방법이 없다. 홉마다 다시 검사해야 한다.

> **용어**: **IPv4-매핑 IPv6 주소**는 이중 스택 소켓이 IPv4 주소를 IPv6 형식으로 담는 표기다. 문자열 비교 필터는 이 표기를 다른 주소로 착각해 SSRF 우회를 허용한다.

### 2.2 IP 파서와 차단표

```ts
// src/owasp-guard.ts (1/4: SSRF용 IP 파서와 차단표)
import { createHmac, timingSafeEqual } from 'node:crypto';
import path from 'node:path';
import { URL } from 'node:url';

export interface GuardDecision {
  allowed: boolean;
  reason?: string;
  normalizedTarget?: string;
}

export interface OutboundUrlOptions {
  // 호스트 이름을 IP 목록으로 바꾸는 함수. 없으면 도메인 이름은 IP 검사 없이 통과한다.
  resolveHostIps?: (hostname: string) => Promise<readonly string[]> | readonly string[];
  // url에 요청을 보내 3xx의 Location 값을 돌려주는 함수. 리다이렉트가 아니면 null.
  fetchRedirectTarget?: (url: string) => Promise<string | null> | string | null;
  maxRedirects?: number;
}

// 앞자리가 0인 다자리 옥텟(0177)은 8진수로 해석하는 구현이 있어 파싱 단계에서 거부한다.
const IPV4_DOTTED_RE = /^(?:0|[1-9]\d{0,2})(?:\.(?:0|[1-9]\d{0,2})){3}$/;
const SAFE_CSRF_METHODS = new Set(['GET', 'HEAD', 'OPTIONS']);

export function parseIpv4Uint32(raw: string): number | null {
  if (!IPV4_DOTTED_RE.test(raw)) {
    return null;
  }
  const parts = raw.split('.');
  let acc = 0;
  for (const part of parts) {
    const octet = Number(part);
    if (!Number.isInteger(octet) || octet < 0 || octet > 255) {
      return null;
    }
    // >>> 0이 없으면 최상위 비트가 1인 값(192.x.x.x 등)이 음수가 되어 마스크 비교가 어긋난다.
    acc = ((acc << 8) | octet) >>> 0;
  }
  return acc;
}

export function isBlockedIpv4Uint32(ip: number): boolean {
  const first = ip >>> 24;
  if (first === 0) return true; // 0.0.0.0/8
  if (first === 10) return true; // 10.0.0.0/8 (RFC 1918)
  if (first === 127) return true; // 127.0.0.0/8 (루프백)
  if (((ip & 0xffc00000) >>> 0) === 0x64400000) return true; // 100.64.0.0/10 (CGNAT)
  if (((ip & 0xffff0000) >>> 0) === 0xa9fe0000) return true; // 169.254.0.0/16 (링크로컬, 클라우드 메타데이터)
  if (((ip & 0xfff00000) >>> 0) === 0xac100000) return true; // 172.16.0.0/12 (RFC 1918)
  if (((ip & 0xffffff00) >>> 0) === 0xc0000000) return true; // 192.0.0.0/24
  if (((ip & 0xffff0000) >>> 0) === 0xc0a80000) return true; // 192.168.0.0/16 (RFC 1918)
  if (((ip & 0xfffe0000) >>> 0) === 0xc6120000) return true; // 198.18.0.0/15
  if (first >= 224) return true; // 224.0.0.0/4 멀티캐스트, 240.0.0.0/4 예약
  return false;
}

export function parseIpv6Groups(rawInput: string): Uint16Array | null {
  let raw = rawInput.trim();
  if (raw.startsWith('[') && raw.endsWith(']')) {
    raw = raw.slice(1, -1);
  }
  if (!raw || raw.includes('%')) {
    return null; // 존이 붙은 주소(fe80::1%eth0)는 다루지 않는다
  }

  // 마지막 덩어리가 점 표기 IPv4(::ffff:1.2.3.4)이면 16진 그룹 두 개로 바꾼다.
  if (raw.includes('.')) {
    const lastColon = raw.lastIndexOf(':');
    if (lastColon < 0) {
      return null;
    }
    const ipv4Tail = parseIpv4Uint32(raw.slice(lastColon + 1));
    if (ipv4Tail === null) {
      return null;
    }
    const hiHex = (ipv4Tail >>> 16).toString(16);
    const loHex = (ipv4Tail & 0xffff).toString(16);
    raw = `${raw.slice(0, lastColon + 1)}${hiHex}:${loHex}`;
  }

  const doubleColonParts = raw.split('::');
  if (doubleColonParts.length > 2) {
    return null;
  }

  let groupStrings: string[];
  if (doubleColonParts.length === 2) {
    const left = doubleColonParts[0] === '' ? [] : doubleColonParts[0].split(':');
    const right = doubleColonParts[1] === '' ? [] : doubleColonParts[1].split(':');
    if (left.length + right.length >= 8) {
      return null; // ::는 최소 한 그룹의 0을 대신해야 한다
    }
    const zeroFill = Array.from({ length: 8 - left.length - right.length }, () => '0');
    groupStrings = [...left, ...zeroFill, ...right];
  } else {
    groupStrings = raw.split(':');
    if (groupStrings.length !== 8) {
      return null;
    }
  }

  const groups = new Uint16Array(8);
  for (let i = 0; i < 8; i += 1) {
    const token = groupStrings[i];
    if (!/^[0-9a-fA-F]{1,4}$/.test(token)) {
      return null;
    }
    groups[i] = Number.parseInt(token, 16);
  }
  return groups;
}

export function isBlockedIpv6Groups(g: Uint16Array): boolean {
  const allZeroPrefix5 = g[0] === 0 && g[1] === 0 && g[2] === 0 && g[3] === 0 && g[4] === 0;
  const allZeroPrefix6 = allZeroPrefix5 && g[5] === 0;

  if (allZeroPrefix6 && g[6] === 0 && g[7] === 0) return true; // ::/128 미지정 주소
  if (allZeroPrefix6 && g[6] === 0 && g[7] === 1) return true; // ::1/128 루프백

  // IPv4-매핑(::ffff:0:0/96): 하위 32비트를 꺼내 IPv4 차단표로 다시 검사한다.
  // 이 분기를 지우면 ::ffff:7f00:1이나 ::ffff:a9fe:a9fe가 일반 IPv6 주소로 보여 사설 대역 검사를 우회한다.
  if (allZeroPrefix5 && g[5] === 0xffff) {
    const mappedV4 = ((g[6] << 16) | g[7]) >>> 0;
    return isBlockedIpv4Uint32(mappedV4);
  }

  // IPv4-호환(::/96)
  if (allZeroPrefix6) {
    const compatV4 = ((g[6] << 16) | g[7]) >>> 0;
    return isBlockedIpv4Uint32(compatV4);
  }

  // NAT64(64:ff9b::/96)
  if (g[0] === 0x0064 && g[1] === 0xff9b && g[2] === 0 && g[3] === 0 && g[4] === 0 && g[5] === 0) {
    const nat64V4 = ((g[6] << 16) | g[7]) >>> 0;
    return isBlockedIpv4Uint32(nat64V4);
  }

  if ((g[0] & 0xfe00) === 0xfc00) return true; // fc00::/7 고유 로컬
  if ((g[0] & 0xffc0) === 0xfe80) return true; // fe80::/10 링크로컬
  if (g[0] === 0x2001 && g[1] === 0x0db8) return true; // 2001:db8::/32 문서용
  if ((g[0] & 0xff00) === 0xff00) return true; // ff00::/8 멀티캐스트
  return false;
}
```

기준 입력 `http://[::ffff:169.254.169.254]/latest/meta-data/`의 추적은 다음과 같다.

1. URL 파서가 호스트를 `[::ffff:a9fe:a9fe]`로 바꾼다.
2. `parseIpv6Groups`가 대괄호를 벗기고 `::`를 0 다섯 개로 채워 8개 그룹 `[0, 0, 0, 0, 0, 0xffff, 0xa9fe, 0xa9fe]`(`Uint16Array(8)`)를 만든다.
3. `isBlockedIpv6Groups`에서 `allZeroPrefix5`가 참이고 `g[5] === 0xffff`이므로 매핑 분기로 들어간다.
4. `mappedV4`는 `0xa9fea9fe`다.
5. `isBlockedIpv4Uint32`에서 `(ip & 0xffff0000) >>> 0`이 `0xa9fe0000`과 같아 `true`를 돌려준다. 호출한 쪽은 `BLOCKED_IP_LITERAL`로 거부한다.

`parseIpv6Groups`가 점 표기 꼬리를 풀어 주는 부분은 URL 호스트보다 DNS 결과 문자열에 쓰인다. 리졸버가 `::ffff:1.2.3.4` 형태의 문자열을 돌려주는 경우가 있기 때문이다.

JavaScript의 비트 연산(`<<`, `&`, `|`)은 결과를 부호 있는 32비트 정수로 돌려준다. `192 << 24 | 168 << 16 | 1`은 최상위 비트가 1이라 음수가 된다. `>>> 0`을 붙이지 않으면 `(ip & 0xffff0000) === 0xc0a80000`이 `false`가 되어 `192.168.0.0/16`이 차단표를 빠져나간다.

`IPV4_DOTTED_RE`가 앞자리 0을 거부한다고 해서 URL 호스트의 8진수 우회를 이 정규식이 막는 것은 아니다. URL을 거친 호스트는 위 표처럼 이미 점 표기로 정규화되어 `0177.0.0.1`이 이 정규식에 도달하지 않는다. 이 정규식이 실제로 필요한 곳은 DNS 결과로 받은 `ips` 문자열이다. 이 문자열은 URL 파서를 거치지 않으므로 `0177.0.0.1` 같은 값을 직접 걸러야 한다.

차단표의 한계도 알아 두어야 한다. 이 표는 대표적인 사설, 루프백, 링크로컬, 예약 대역과 IPv6의 매핑·호환·NAT64 주소를 다룬다. 6to4(`2002::/16`)나 Teredo(`2001::/32`)처럼 IPv4 주소를 품는 다른 변환 대역과 문서용 IPv4 대역은 넣지 않았다. 해당 대역이 닿을 수 있는 환경이라면 차단표에 추가한다.

### 2.3 URL 검증과 홉별 재검증

```ts
// src/owasp-guard.ts (2/4: URL 검증, DNS 전수 검사, 홉별 재검증)
async function validateSingleParsedUrl(
  parsed: URL,
  options: OutboundUrlOptions,
): Promise<GuardDecision> {
  if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
    return { allowed: false, reason: 'DISALLOWED_SCHEME' };
  }
  if (parsed.username !== '' || parsed.password !== '') {
    return { allowed: false, reason: 'CREDENTIALS_IN_URL' };
  }

  // URL 파서가 대문자와 0x7f.1, 2130706433 같은 IPv4 표기를 이미 정규화해 준다.
  const rawHost = parsed.hostname.toLowerCase().replace(/\.$/, '');
  if (!rawHost || rawHost.includes('%')) {
    return { allowed: false, reason: 'INVALID_HOST' };
  }
  if (rawHost === 'localhost' || rawHost.endsWith('.localhost')) {
    return { allowed: false, reason: 'BLOCKED_HOST' };
  }

  if (rawHost.startsWith('[') && rawHost.endsWith(']')) {
    const v6 = parseIpv6Groups(rawHost);
    if (v6 === null || isBlockedIpv6Groups(v6)) {
      return { allowed: false, reason: 'BLOCKED_IP_LITERAL' };
    }
    return { allowed: true, normalizedTarget: parsed.href };
  }

  const v4Literal = parseIpv4Uint32(rawHost);
  if (v4Literal !== null) {
    if (isBlockedIpv4Uint32(v4Literal)) {
      return { allowed: false, reason: 'BLOCKED_IP_LITERAL' };
    }
    return { allowed: true, normalizedTarget: parsed.href };
  }

  if (options.resolveHostIps) {
    const ips = await options.resolveHostIps(rawHost);
    if (ips.length === 0) {
      return { allowed: false, reason: 'DNS_EMPTY' };
    }
    // 첫 번째 IP만 보면 라운드 로빈의 두 번째 레코드에 숨긴 127.0.0.1을 놓친다. 전부 검사한다.
    for (const ip of ips) {
      const resolvedV4 = parseIpv4Uint32(ip);
      if (resolvedV4 !== null) {
        if (isBlockedIpv4Uint32(resolvedV4)) {
          return { allowed: false, reason: 'BLOCKED_RESOLVED_IP' };
        }
        continue;
      }
      const resolvedV6 = parseIpv6Groups(ip);
      if (resolvedV6 !== null) {
        if (isBlockedIpv6Groups(resolvedV6)) {
          return { allowed: false, reason: 'BLOCKED_RESOLVED_IP' };
        }
        continue;
      }
      return { allowed: false, reason: 'INVALID_RESOLVED_IP' };
    }
  }

  return { allowed: true, normalizedTarget: parsed.href };
}

// 리다이렉트를 따라가며 모든 홉을 검사한다. 허용되면 normalizedTarget은 마지막 홉의 URL이다.
export async function validateSafeOutboundUrl(
  rawUrl: string,
  options: OutboundUrlOptions = {},
): Promise<GuardDecision> {
  const maxRedirects = options.maxRedirects ?? 3;
  if (!Number.isInteger(maxRedirects) || maxRedirects < 0) {
    throw new RangeError('maxRedirects must be a non-negative integer');
  }

  let currentUrl: URL;
  try {
    currentUrl = new URL(rawUrl);
  } catch {
    return { allowed: false, reason: 'INVALID_URL' };
  }

  for (let hop = 0; ; hop += 1) {
    const check = await validateSingleParsedUrl(currentUrl, options);
    if (!check.allowed) {
      return check;
    }

    if (!options.fetchRedirectTarget) {
      return check;
    }

    const redirectLocation = await options.fetchRedirectTarget(currentUrl.href);
    if (redirectLocation === null || redirectLocation === '') {
      return check;
    }

    if (hop >= maxRedirects) {
      return { allowed: false, reason: 'TOO_MANY_REDIRECTS' };
    }

    try {
      currentUrl = new URL(redirectLocation, currentUrl); // 상대 경로 Location도 현재 URL 기준으로 푼다
    } catch {
      return { allowed: false, reason: 'INVALID_URL' };
    }
  }
}
```

`resolveHostIps`가 없으면 도메인 이름은 IP 검사 없이 통과한다. 공격자가 소유한 도메인의 A 레코드가 `127.0.0.1`을 가리키는 경우를 막으려면 반드시 리졸버를 넘겨야 한다. `fetchRedirectTarget`에는 아래 프로브를 쓸 수 있다.

```ts
// src/redirect-probe.ts
// validateSafeOutboundUrl의 fetchRedirectTarget에 넘길 수 있는 구현이다.
// redirect: 'manual'이면 Node.js의 fetch는 3xx 응답을 따라가지 않고 그대로 돌려준다.
const REDIRECT_STATUSES = new Set([301, 302, 303, 307, 308]);

export async function probeRedirect(url: string, fetchImpl: typeof fetch = fetch): Promise<string | null> {
  const response = await fetchImpl(url, { redirect: 'manual' });
  await response.body?.cancel(); // 본문은 필요 없으므로 연결을 바로 놓는다
  if (!REDIRECT_STATUSES.has(response.status)) {
    return null;
  }
  return response.headers.get('location');
}
```

기준 입력의 추적은 다음과 같다.

1. `hop = 0`: `https://public.example.com/start`는 스킴이 `https:`이고 자격증명이 없다. IP 리터럴이 아니므로 `resolveHostIps`가 `['93.184.216.34']`를 돌려주고, 이 주소는 차단표에 없어 통과한다.
2. 프로브가 `Location: http://[::ffff:a9fe:a9fe]/latest/meta-data/`를 돌려준다. `hop`이 `maxRedirects`보다 작으므로 `new URL(redirectLocation, currentUrl)`로 다음 URL을 만든다.
3. `hop = 1`: 호스트가 IPv6 리터럴이다. 위의 매핑 분기에 걸려 `{ allowed: false, reason: 'BLOCKED_IP_LITERAL' }`를 돌려준다.

허용되면 `normalizedTarget`은 처음 입력한 URL이 아니라 리다이렉트를 따라간 마지막 홉의 URL이다. 최종 요청은 이 값으로 보낸다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 매핑 주소를 IPv4로 풀어 검사 | `[::ffff:7f00:1]`이 일반 IPv6 주소로 보여 루프백과 사설망 검사를 건너뛴다. 7장의 `M4`가 이 결함을 잡는다. |
| `>>> 0` | `192.168.0.0/16`처럼 최상위 비트가 1인 대역이 비교에서 빠진다. |
| DNS 결과 전체 검사 | 라운드 로빈의 두 번째 레코드에 `127.0.0.1`을 숨기면 놓친다. |
| 홉마다 재검증 | 공개 주소가 내부 주소로 리다이렉트하면 통과한다. 최종 요청을 `fetch(..., { redirect: 'follow' })`에 맡기는 것이 같은 결함이다. |
| 스킴을 `http:`와 `https:`로 제한 | `file:`이나 `gopher:` 같은 스킴을 지원하는 HTTP 클라이언트에서 로컬 파일과 내부 서비스에 닿을 수 있다. |
| 마지막 점과 대소문자 정규화 | `LOCALHOST.`가 `localhost` 비교를 피해 간다. |

이 검증기에는 한계가 하나 있다. 검증 시점에 DNS가 공개 주소를 돌려주고, 실제 연결 시점에 공격자의 DNS 서버가 TTL 0으로 사설 주소를 돌려주는 DNS 리바인딩은 막지 못한다. 검증과 연결 사이의 틈을 닫으려면 HTTP 클라이언트의 연결 단계에서 검증을 통과한 IP로 직접 연결해야 한다. `node:http`의 요청 옵션 `lookup`이 그 자리다. 이 문서의 코드는 그 틈을 닫지 않는다.

### 2.4 오답 해부와 재현 테스트

```ts
// src/pitfalls/string-url-filter.ts — 잘못된 코드: 사용하지 말 것
// 입력 URL 문자열에 금지 IP가 들어 있는지만 한 번 검사하고, 리다이렉트는 검사 없이 따라간다.
export async function vulnerableFetchPreview(rawUrl: string): Promise<Response> {
  if (vulnerableStringFilterAllows(rawUrl) === false) {
    throw new Error('Blocked internal IP');
  }
  return fetch(rawUrl, { redirect: 'follow' });
}

// 같은 필터의 검사 부분만 떼어, 네트워크 없이 어떤 입력이 통과하는지 확인할 때 쓴다.
export function vulnerableStringFilterAllows(rawUrl: string): boolean {
  return !(rawUrl.includes('127.0.0.1') || rawUrl.includes('169.254.169.254'));
}
```

이 코드는 두 가지로 뚫린다.

- 입력 문자열만 한 번 검사한다. 첫 URL이 `http://localhost:포트/start`처럼 금지 문자열이 없는 주소이면 통과하고, 그 서버가 `302 Location: http://127.0.0.1:포트/secret`을 돌려줘도 `redirect: 'follow'`가 그대로 따라간다.
- 문자열 비교는 표기에 약하다. `http://[::ffff:a9fe:a9fe]/`에는 `169.254.169.254`가 들어 있지 않아서 `includes` 검사를 통과한다. 반대로 `http://[::ffff:169.254.169.254]/`처럼 입력 문자열에 점 표기가 그대로 있으면 이 필터도 걸러 낸다. 위험한 쪽은 16진 표기와 리다이렉트다.

아래 테스트는 이 두 가지를 재현한다. 두 번째 테스트는 로컬에 서버 두 개를 열고, 내부 서버가 실제로 호출되는지 센다.

```ts
// tests/pitfalls-ssrf.test.ts
import assert from 'node:assert/strict';
import http from 'node:http';
import type { AddressInfo } from 'node:net';
import { describe, it } from 'node:test';
import { validateSafeOutboundUrl } from '../src/owasp-guard.ts';
import { vulnerableFetchPreview, vulnerableStringFilterAllows } from '../src/pitfalls/string-url-filter.ts';

function listen(handler: http.RequestListener, host: string): Promise<http.Server> {
  return new Promise((resolve) => {
    const server = http.createServer(handler).listen(0, host, () => resolve(server));
  });
}

describe('함정 재현: 문자열 URL 필터', () => {
  it('매핑 주소의 16진 표기는 문자열 필터를 통과하지만 가드는 막는다', async () => {
    const url = 'http://[::ffff:a9fe:a9fe]/latest/meta-data/';
    assert.equal(vulnerableStringFilterAllows(url), true);
    assert.equal((await validateSafeOutboundUrl(url)).allowed, false);
  });

  it('리다이렉트는 검사하지 않아 내부 서버에 닿는다', async () => {
    let internalHits = 0;
    const internal = await listen((_req, res) => {
      internalHits += 1;
      res.end('secret');
    }, '127.0.0.1');
    const internalPort = (internal.address() as AddressInfo).port;
    // 공개 서버 역할이다. 주소 문자열에 127.0.0.1이 없어서 필터를 통과한다.
    const publicServer = await listen((_req, res) => {
      res.writeHead(302, { Location: `http://127.0.0.1:${internalPort}/secret` }).end();
    }, 'localhost');
    const publicPort = (publicServer.address() as AddressInfo).port;

    try {
      const response = await vulnerableFetchPreview(`http://localhost:${publicPort}/start`);
      assert.equal(await response.text(), 'secret');
      assert.equal(internalHits, 1);
    } finally {
      publicServer.close();
      internal.close();
    }
  });
});
```

가드의 동작은 다음 테스트로 고정한다. 우회 표기마다 거부 사유까지 단언해서, 구현이 검사를 뭉뚱그려 통과시키지 못하게 한다.

```ts
// tests/ssrf.test.ts
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { isBlockedIpv4Uint32, parseIpv4Uint32, parseIpv6Groups, validateSafeOutboundUrl } from '../src/owasp-guard.ts';

describe('IP 파서', () => {
  it('IPv4를 부호 없는 정수로 바꾸고 8진수 표기와 범위 밖 값을 거부한다', () => {
    assert.equal(parseIpv4Uint32('192.168.0.1'), 0xc0a80001); // >>> 0이 없으면 음수가 된다
    assert.equal(parseIpv4Uint32('0177.0.0.1'), null);
    assert.equal(parseIpv4Uint32('256.1.1.1'), null);
    assert.equal(isBlockedIpv4Uint32(parseIpv4Uint32('172.31.255.255')!), true);
    assert.equal(isBlockedIpv4Uint32(parseIpv4Uint32('172.32.0.1')!), false);
  });

  it('점 표기 꼬리가 있는 IPv6를 8개 그룹으로 푼다', () => {
    assert.deepEqual(Array.from(parseIpv6Groups('::ffff:169.254.169.254')!), [0, 0, 0, 0, 0, 0xffff, 0xa9fe, 0xa9fe]);
    assert.deepEqual(Array.from(parseIpv6Groups('[::1]')!), [0, 0, 0, 0, 0, 0, 0, 1]);
    assert.equal(parseIpv6Groups('1::2::3'), null);
    assert.equal(parseIpv6Groups('fe80::1%eth0'), null);
  });
});

describe('validateSafeOutboundUrl', () => {
  it('스킴, 자격증명, 사설 대역, 매핑 주소를 차단한다', async () => {
    const blocked: Array<[string, string]> = [
      ['file:///etc/passwd', 'DISALLOWED_SCHEME'],
      ['https://admin:secret@api.example.com/hook', 'CREDENTIALS_IN_URL'],
      ['http://169.254.169.254/latest/meta-data/', 'BLOCKED_IP_LITERAL'],
      ['http://[::ffff:127.0.0.1]/mapped-loopback', 'BLOCKED_IP_LITERAL'],
      ['http://[::ffff:7f00:1]/mapped-hex-loopback', 'BLOCKED_IP_LITERAL'],
      ['http://[::ffff:a9fe:a9fe]/mapped-imds', 'BLOCKED_IP_LITERAL'],
      ['http://[64:ff9b::7f00:1]/', 'BLOCKED_IP_LITERAL'],
      ['http://[fd00::1]/', 'BLOCKED_IP_LITERAL'],
      ['http://[::1]/', 'BLOCKED_IP_LITERAL'],
      ['http://0177.0.0.1/', 'BLOCKED_IP_LITERAL'], // URL 파서가 127.0.0.1로 바꿔 준다
      ['http://2130706433/', 'BLOCKED_IP_LITERAL'],
      ['http://localhost/', 'BLOCKED_HOST'],
      ['http://admin.localhost./', 'BLOCKED_HOST'],
    ];
    for (const [target, expectedReason] of blocked) {
      const decision = await validateSafeOutboundUrl(target);
      assert.deepEqual([target, decision.allowed, decision.reason], [target, false, expectedReason]);
    }
  });

  it('공개 주소는 허용한다', async () => {
    assert.equal((await validateSafeOutboundUrl('http://93.184.216.34/')).allowed, true);
    const decision = await validateSafeOutboundUrl('https://public.example.com/a', {
      resolveHostIps: () => ['93.184.216.34', '2606:2800:220:1:248:1893:25c8:1946'],
    });
    assert.equal(decision.allowed, true);
  });

  it('DNS 결과 전체를 검사한다', async () => {
    const resolve = (ips: string[]) => ({ resolveHostIps: () => ips });
    const url = 'https://public.example.com/';
    assert.equal((await validateSafeOutboundUrl(url, resolve(['93.184.216.34', '127.0.0.1']))).reason, 'BLOCKED_RESOLVED_IP');
    assert.equal((await validateSafeOutboundUrl(url, resolve(['::ffff:7f00:1']))).reason, 'BLOCKED_RESOLVED_IP');
    assert.equal((await validateSafeOutboundUrl(url, resolve(['0177.0.0.1']))).reason, 'INVALID_RESOLVED_IP');
    assert.equal((await validateSafeOutboundUrl(url, resolve([]))).reason, 'DNS_EMPTY');
    assert.equal((await validateSafeOutboundUrl(url, resolve(['not-an-ip']))).reason, 'INVALID_RESOLVED_IP');
  });

  it('리다이렉트마다 다시 검사한다', async () => {
    const lookups: string[] = [];
    const decision = await validateSafeOutboundUrl('https://public.example.com/start', {
      resolveHostIps: (host) => {
        lookups.push(host);
        return ['93.184.216.34'];
      },
      fetchRedirectTarget: (url) =>
        url === 'https://public.example.com/start' ? 'http://[::ffff:127.0.0.1]:9000/admin' : null,
    });
    assert.equal(decision.allowed, false);
    assert.equal(decision.reason, 'BLOCKED_IP_LITERAL');
    assert.deepEqual(lookups, ['public.example.com']);
  });

  it('상대 경로 리다이렉트를 따라가고 홉 수를 제한한다', async () => {
    const followed = await validateSafeOutboundUrl('https://public.example.com/a', {
      fetchRedirectTarget: (url) => (url.endsWith('/a') ? '/b' : null),
    });
    assert.deepEqual(followed, { allowed: true, normalizedTarget: 'https://public.example.com/b' });

    const loop = await validateSafeOutboundUrl('https://public.example.com/a', {
      fetchRedirectTarget: () => '/again',
      maxRedirects: 2,
    });
    assert.equal(loop.reason, 'TOO_MANY_REDIRECTS');

    await assert.rejects(() => validateSafeOutboundUrl('https://a.example/', { maxRedirects: -1 }), RangeError);
  });
});
```

```ts
// tests/redirect-probe.test.ts
import assert from 'node:assert/strict';
import http from 'node:http';
import type { AddressInfo } from 'node:net';
import { describe, it } from 'node:test';
import { probeRedirect } from '../src/redirect-probe.ts';

describe('probeRedirect', () => {
  it('3xx는 따라가지 않고 Location만 돌려주며, 그 외 응답은 null이다', async () => {
    const server = http
      .createServer((req, res) => {
        if (req.url === '/redirect') {
          res.writeHead(302, { Location: 'http://[::ffff:a9fe:a9fe]/latest/meta-data/' }).end();
        } else {
          res.writeHead(200).end('ok');
        }
      })
      .listen(0, '127.0.0.1');
    await new Promise((resolve) => server.once('listening', resolve));
    const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;

    try {
      assert.equal(await probeRedirect(`${base}/redirect`), 'http://[::ffff:a9fe:a9fe]/latest/meta-data/');
      assert.equal(await probeRedirect(`${base}/plain`), null);
    } finally {
      server.close();
    }
  });
});
```

<details>
<summary><strong>확인 문제 (2장): IPv4-매핑 IPv6 주소는 왜 단순 문자열 필터를 통과하고, 어떻게 막는가?</strong></summary>

`http://[::ffff:a9fe:a9fe]`나 `http://[::ffff:7f00:1]`에는 `127.0.0.1`도 `169.254`도 들어 있지 않고, `::1` 같은 IPv6 루프백 검사에도 걸리지 않는다. 막으려면 `parseIpv6Groups`로 8개의 16비트 그룹으로 만든 뒤, `g[5] === 0xffff`이면 하위 32비트 `((g[6] << 16) | g[7]) >>> 0`을 꺼내 IPv4 차단표로 다시 검사해야 한다.

</details>

---

<a id="ch3-upload-directory-path-isolation"></a>
## 3장. 업로드 디렉터리 경로 격리

> **한 줄 요약**: 상대 경로를 `path.resolve`로 정규화하고, 기준 경로 뒤에 `path.sep`을 붙인 문자열로 하위 포함 여부를 판정한다.

### 3.1 필요한 개념

`path.resolve(base, rel)`은 `.`과 `..`을 접어 절대 경로를 만든다. 접은 결과가 기준 디렉터리 안쪽인지는 따로 검사해야 한다. `'/srv/uploads-evil/x'.startsWith('/srv/uploads')`는 `true`다. 디렉터리 이름이 같은 글자로 시작하는 형제 경로가 하위로 보이기 때문이다. 기준 경로 끝에 구분자를 붙여 `'/srv/uploads/'`로 비교하면 이 문제가 사라진다.

### 3.2 완성 코드와 추적

```ts
// src/owasp-guard.ts (3/4: 저장소 경로 정규화)
// baseDir 안쪽의 절대 경로만 돌려준다. 벗어나면 예외를 던진다.
export function resolveSafeStoragePath(baseDir: string, untrustedRelPath: string): string {
  // Node.js의 fs도 널 바이트를 거부하지만, 다른 계층에 도달하기 전에 같은 오류로 일찍 막는다.
  if (baseDir.includes('\0') || untrustedRelPath.includes('\0')) {
    throw new Error('Null byte detected in storage path');
  }
  if (!baseDir.trim() || !untrustedRelPath.trim()) {
    throw new Error('Base directory and relative path must be non-empty');
  }

  const resolvedBase = path.resolve(baseDir);
  const resolvedTarget = path.resolve(resolvedBase, untrustedRelPath);
  // 지우면: /srv/uploads에 대해 형제 경로 /srv/uploads-evil/secret.txt가 startsWith 검사를 통과한다.
  const baseWithSep = resolvedBase.endsWith(path.sep) ? resolvedBase : `${resolvedBase}${path.sep}`;

  if (resolvedTarget === resolvedBase || !resolvedTarget.startsWith(baseWithSep)) {
    throw new Error('Path traversal outside base storage directory');
  }

  return resolvedTarget;
}
```

기준 입력으로 추적한다. 기준 디렉터리가 `/srv/uploads`이고 상대 경로가 `../uploads-evil/payload.sh`이면 다음 순서로 진행된다.

1. `resolvedBase`는 `/srv/uploads`다.
2. `resolvedTarget`은 `/srv/uploads-evil/payload.sh`다.
3. `baseWithSep`은 `/srv/uploads/`다.
4. `resolvedTarget.startsWith('/srv/uploads/')`가 `false`이므로 `Path traversal outside base storage directory` 예외가 난다.

상대 경로가 `.`이면 `resolvedTarget === resolvedBase`가 되어 거부된다. 절대 경로 `/etc/passwd`를 넘기면 `path.resolve`가 기준 경로를 무시하고 그 경로를 돌려주므로 역시 거부된다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `baseWithSep`로 비교 | `/srv/uploads-evil/payload.sh`가 접두사 검사를 통과한다. 7장의 `M5`가 잡는다. |
| `resolvedTarget === resolvedBase` 거부 | `.`을 넘겨 기준 디렉터리 자체를 파일 경로로 쓸 수 있다. |
| 빈 값과 공백만 있는 값 거부 | 공백만 있는 이름이 `/srv/uploads/  `라는 정상 파일 이름으로 풀린다. |
| 널 바이트 선검사 | Node.js의 `fs`는 널 바이트가 든 경로를 `ERR_INVALID_ARG_VALUE`로 거부한다. 선검사가 없으면 검증은 통과하고 그 뒤 `fs` 호출에서 다른 오류가 난다. 같은 오류로 일찍 막는 이점이다. 널 바이트에서 문자열이 잘리는 다른 언어의 계층으로 경로가 넘어가는 구조라면 이 검사가 더 중요해진다. |

문자열 정규화의 한계도 있다. 이 함수는 파일시스템을 보지 않는다. 업로드 디렉터리 안에 `/etc`를 가리키는 심볼릭 링크가 이미 있으면 `path.resolve`는 그 링크 경로를 안쪽 경로로 통과시킨다. 실제 읽기와 쓰기 직전에 `fs.realpathSync`로 링크를 끝까지 따라간 경로를 만들고, 그 경로로 같은 경계 검사를 한 번 더 해야 한다.

### 3.3 오답 해부와 재현 테스트

```ts
// src/pitfalls/replace-path.ts — 잘못된 코드: 사용하지 말 것
import path from 'node:path';

// ../를 지우는 치환과, 구분자 없는 startsWith 비교를 함께 쓴다.
export function vulnerableResolvePath(baseDir: string, untrustedRelPath: string): string {
  const cleaned = untrustedRelPath.replace(/\.\.\//g, '');
  const resolvedBase = path.resolve(baseDir);
  const resolvedTarget = path.resolve(resolvedBase, cleaned);
  if (!resolvedTarget.startsWith(resolvedBase)) {
    throw new Error('Path traversal');
  }
  return resolvedTarget;
}
```

이 코드는 두 가지가 잘못됐다. `../`를 지우는 치환은 중첩 입력에서 `../`를 도로 만들어 낸다. `....//uploads-evil/payload.sh`에서 가운데의 `../`를 지우면 `../uploads-evil/payload.sh`가 남는다. 그리고 `startsWith(resolvedBase)`에는 구분자가 없다.

장애 타임라인은 다음과 같다. `t0`: 기준 경로가 `/srv/uploads`일 때 공격자가 `....//uploads-evil/payload.sh`를 보낸다. `t1`: 치환이 중첩된 `../`를 되살려 `../uploads-evil/payload.sh`가 된다. `t2`: `path.resolve` 결과가 `/srv/uploads-evil/payload.sh`로 풀린다. `t3`: 이 문자열이 `/srv/uploads`로 시작하므로 검사를 통과해 저장소 밖 형제 디렉터리에 파일이 쓰인다.

반대로 가장 단순한 입력 `../uploads-evil/payload.sh`는 이 코드에서 탈출하지 못한다. 치환이 `../`를 지워서 `uploads-evil/payload.sh`가 되고, 업로드 디렉터리 안쪽의 `/srv/uploads/uploads-evil/payload.sh`로 풀리기 때문이다. 치환 없이 정규화하는 가드에서는 `....`가 `..`이 아니라 평범한 디렉터리 이름이므로, `....//uploads-evil/payload.sh`도 안쪽 경로로만 풀린다.

```ts
// tests/pitfalls-path.test.ts
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { resolveSafeStoragePath } from '../src/owasp-guard.ts';
import { vulnerableResolvePath } from '../src/pitfalls/replace-path.ts';

describe('함정 재현: 경로 치환과 접두사 비교', () => {
  it('../uploads-evil은 치환으로 오히려 안쪽 경로가 되고, ....//만 탈출한다', () => {
    assert.equal(vulnerableResolvePath('/srv/uploads', '../uploads-evil/payload.sh'), '/srv/uploads/uploads-evil/payload.sh');
    assert.equal(vulnerableResolvePath('/srv/uploads', '....//uploads-evil/payload.sh'), '/srv/uploads-evil/payload.sh');
  });

  it('가드는 치환하지 않으므로 ....를 평범한 디렉터리 이름으로 보고 안쪽에 둔다', () => {
    assert.equal(
      resolveSafeStoragePath('/srv/uploads', '....//uploads-evil/payload.sh'),
      '/srv/uploads/..../uploads-evil/payload.sh',
    );
    assert.throws(() => resolveSafeStoragePath('/srv/uploads', '../uploads-evil/payload.sh'), /Path traversal/);
  });
});
```

```ts
// tests/storage-path.test.ts
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { resolveSafeStoragePath } from '../src/owasp-guard.ts';

describe('resolveSafeStoragePath (POSIX 경로 기준)', () => {
  it('안쪽 경로는 정규화해 돌려준다', () => {
    assert.equal(resolveSafeStoragePath('/srv/uploads', '2026/avatar.png'), '/srv/uploads/2026/avatar.png');
    assert.equal(resolveSafeStoragePath('/srv/uploads/', './a/../b.png'), '/srv/uploads/b.png');
  });

  it('널 바이트, 형제 접두사, 기준 디렉터리 자신, 빈 값을 거부한다', () => {
    assert.throws(() => resolveSafeStoragePath('/srv/uploads', 'avatar.png\0.jpg'), /Null byte/);
    assert.throws(() => resolveSafeStoragePath('/srv/uploads', '../uploads-evil/payload.sh'), /Path traversal/);
    assert.throws(() => resolveSafeStoragePath('/srv/uploads', '../../etc/passwd'), /Path traversal/);
    assert.throws(() => resolveSafeStoragePath('/srv/uploads', '.'), /Path traversal/);
    assert.throws(() => resolveSafeStoragePath('/srv/uploads', '  '), /non-empty/);
  });

  it('절대 경로를 넘기면 baseDir 밖이므로 거부한다', () => {
    assert.throws(() => resolveSafeStoragePath('/srv/uploads', '/etc/passwd'), /Path traversal/);
  });
});
```

<details>
<summary><strong>확인 문제 (3장): `baseDir`이 `/srv/uploads`일 때 `../uploads-evil/payload.sh`가 `startsWith('/srv/uploads')`를 통과하는 이유와 막는 방법은?</strong></summary>

`path.resolve` 결과가 `/srv/uploads-evil/payload.sh`이고, 이 문자열은 글자 수준에서 `/srv/uploads`로 시작한다. 기준 경로 끝에 `path.sep`을 붙인 `/srv/uploads/`와 비교하면 `/srv/uploads-evil/...`은 일치하지 않아 막힌다.

</details>

---

<a id="ch4-csrf-fetch-metadata-origin-token"></a>
## 4장. CSRF: Fetch Metadata, Origin, 세션 바인딩 토큰

> **한 줄 요약**: 상태를 바꾸는 요청은 `Sec-Fetch-Site`, 필수 `Origin`, 세션에 묶은 HMAC 토큰을 모두 통과해야 한다.

### 4.1 필요한 개념

쿠키로 인증하는 서비스에서 브라우저는 다른 사이트가 시작한 요청에도 쿠키를 붙여 보낼 수 있다. 공격 페이지가 `DELETE /api/orders/1` 요청을 보내게 만들면 사용자의 세션으로 실행된다. 이 코드는 세 겹으로 막는다.

1. `Sec-Fetch-Site`가 있으면 `same-origin`이어야 한다. 값이 `same-site`나 `none`이어도 거부한다. 같은 사이트의 다른 하위 도메인을 허용하려면 이 정책을 바꿔야 한다.
2. `Origin`은 필수이고 허용 목록에 있어야 한다.
3. 토큰은 `sessionId:nonce`에 HMAC을 건 값이다. 공격자가 자기 세션에서 받은 토큰을 피해자 요청에 넣어도 세션 ID가 달라 검증에 실패한다.

### 4.2 완성 코드와 추적

```ts
// src/owasp-guard.ts (4/4: CSRF 토큰 발급과 검증)
export interface CsrfVerifyInput {
  method: string;
  headers: Record<string, string | undefined>;
  expectedOrigins: readonly string[];
  csrfSecret: string;
  sessionId: string;
}

// 토큰은 `${nonce}.${hex(HMAC(secret, sessionId:nonce))}` 모양이다. 세션 ID가 MAC에 들어가
// 다른 세션에서 발급된 토큰은 이 세션에서 검증에 실패한다.
export function issueCsrfToken(csrfSecret: string, sessionId: string, nonce: string): string {
  if (!nonce || nonce.includes('.')) {
    throw new Error('CSRF nonce must be a non-empty string without dots');
  }
  const mac = createHmac('sha256', csrfSecret).update(`${sessionId}:${nonce}`).digest('hex');
  return `${nonce}.${mac}`;
}

function getHeaderCaseInsensitive(
  headers: Record<string, string | undefined>,
  targetLowerName: string,
): string | undefined {
  for (const [key, value] of Object.entries(headers)) {
    if (key.toLowerCase() === targetLowerName) {
      return value;
    }
  }
  return undefined;
}

export function verifyCsrfRequest(input: CsrfVerifyInput): GuardDecision {
  if (SAFE_CSRF_METHODS.has(input.method.toUpperCase())) {
    return { allowed: true };
  }

  // 1겹: 브라우저가 붙이는 Fetch Metadata. 헤더가 있고 same-origin이 아니면 바로 거부한다.
  const secFetchSite = getHeaderCaseInsensitive(input.headers, 'sec-fetch-site');
  if (secFetchSite !== undefined && secFetchSite.trim().toLowerCase() !== 'same-origin') {
    return { allowed: false, reason: 'CROSS_SITE_FETCH_METADATA' };
  }

  // 2겹: Origin은 필수다. 지우면: Sec-Fetch-Site를 생략하는 클라이언트나 프록시를 거친
  // 교차 출처 요청이 Origin 검사까지 건너뛰어진다.
  const rawOrigin = getHeaderCaseInsensitive(input.headers, 'origin');
  if (!rawOrigin) {
    return { allowed: false, reason: 'MISSING_ORIGIN' };
  }

  let normalizedOrigin: string;
  try {
    normalizedOrigin = new URL(rawOrigin).origin;
  } catch {
    return { allowed: false, reason: 'DISALLOWED_ORIGIN' }; // 'null' 문자열은 여기서 파싱 실패로 거부된다
  }
  if (normalizedOrigin === 'null') {
    return { allowed: false, reason: 'DISALLOWED_ORIGIN' }; // file:, data: 같은 불투명 출처
  }

  const allowedOrigins = new Set<string>();
  for (const candidate of input.expectedOrigins) {
    try {
      allowedOrigins.add(new URL(candidate).origin);
    } catch {
      // 잘못된 설정 항목은 허용 목록에 추가하지 않는다.
    }
  }

  if (!allowedOrigins.has(normalizedOrigin)) {
    return { allowed: false, reason: 'DISALLOWED_ORIGIN' };
  }

  // 3겹: 세션에 묶인 HMAC 토큰.
  const csrfToken = getHeaderCaseInsensitive(input.headers, 'x-csrf-token');
  if (!csrfToken) {
    return { allowed: false, reason: 'MISSING_CSRF_TOKEN' };
  }

  const dotIdx = csrfToken.indexOf('.');
  if (dotIdx <= 0 || csrfToken.indexOf('.', dotIdx + 1) !== -1) {
    return { allowed: false, reason: 'MALFORMED_CSRF_TOKEN' };
  }

  const nonce = csrfToken.slice(0, dotIdx);
  const providedHex = csrfToken.slice(dotIdx + 1);
  if (!/^[0-9a-f]{64}$/i.test(providedHex)) {
    return { allowed: false, reason: 'MALFORMED_CSRF_TOKEN' };
  }

  const expectedBuf = createHmac('sha256', input.csrfSecret)
    .update(`${input.sessionId}:${nonce}`)
    .digest();
  const providedBuf = Buffer.from(providedHex, 'hex');

  // timingSafeEqual은 길이가 다르면 false가 아니라 RangeError를 던진다. 먼저 길이를 비교한다.
  if (
    expectedBuf.byteLength !== providedBuf.byteLength ||
    !timingSafeEqual(expectedBuf, providedBuf)
  ) {
    return { allowed: false, reason: 'INVALID_CSRF_TOKEN' };
  }

  return { allowed: true };
}
```

기준 입력 추적이다. `Sec-Fetch-Site` 없이 `Origin: https://evil.attacker.example`인 `DELETE` 요청은 다음과 같이 처리된다.

1. `DELETE`는 안전한 메서드가 아니므로 검사로 넘어간다.
2. `secFetchSite`가 `undefined`라서 1겹은 건너뛴다.
3. `normalizedOrigin`이 `https://evil.attacker.example`로 파싱된다.
4. 허용 목록은 `{'https://app.example.com'}`뿐이므로 `DISALLOWED_ORIGIN`으로 거부된다.

`Origin: null`은 `new URL('null')`이 예외를 던져 `catch`에서 거부된다. `normalizedOrigin === 'null'` 분기는 그와 다른 입력을 위한 것이다. `new URL('file:///x').origin`과 `new URL('data:text/html,hi').origin`이 `'null'`을 돌려주므로, 이런 불투명 출처가 허용 목록 대조 전에 걸러진다. 샌드박스 iframe이 보내는 `Origin: null` 문자열은 앞의 `catch`에서 걸러진다.

토큰 이식 공격은 이렇게 막힌다. 공격자 세션의 토큰은 `HMAC(secret, 'attacker-session:nonce-001')`이고, 피해자 요청에서 서버가 기대하는 값은 `HMAC(secret, 'sid-9941:nonce-001')`이다. 두 값이 달라 `INVALID_CSRF_TOKEN`이 된다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `Origin` 필수 | `Sec-Fetch-Site`를 보내지 않는 클라이언트나 프록시에서 다른 출처 요청이 통과한다. 7장의 `M6`이 잡는다. |
| 세션 ID를 MAC에 포함 | 다른 세션에서 발급된 토큰이 통과한다. |
| `/^[0-9a-f]{64}$/i` 형식 검사 | 16진수가 아닌 문자가 든 서명을 `Buffer.from(hex)`가 조용히 잘라 짧은 버퍼를 만든다. 이 경우 길이 비교가 마지막 방어선이 된다. |
| `byteLength` 비교 | 형식 검사가 있는 정상 경로에서는 길이가 항상 같다. 검사 순서가 바뀌거나 형식 검사가 지워지면 `timingSafeEqual`이 `RangeError`를 던진다. 이중 방어다. |
| nonce에 점 금지 | `nonce.mac` 형식을 나눌 때 어디까지가 nonce인지 모호해진다. |

한계도 있다. 이 토큰은 서버에 상태를 두지 않으므로 같은 세션 안에서는 같은 토큰을 여러 번 쓸 수 있다. 금융 거래처럼 재사용도 막아야 하면 소비한 nonce를 Redis 같은 공용 스토어에 기록한다. 쿠키의 `SameSite` 속성과 함께 쓰는 것이 일반적이다.

```ts
// tests/csrf.test.ts
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { issueCsrfToken, verifyCsrfRequest } from '../src/owasp-guard.ts';

const secret = 'csrf-hmac-secret-key';
const sessionId = 'sid-9941';
const expectedOrigins = ['https://app.example.com'];
const token = issueCsrfToken(secret, sessionId, 'nonce-001');

function request(headers: Record<string, string>, method = 'POST') {
  return verifyCsrfRequest({ method, headers, expectedOrigins, csrfSecret: secret, sessionId });
}

describe('verifyCsrfRequest', () => {
  it('안전한 메서드는 검사하지 않는다', () => {
    assert.equal(request({}, 'get').allowed, true);
  });

  it('정상 요청을 허용한다 (헤더 이름 대소문자 무관)', () => {
    const headers = { origin: 'https://app.example.com', 'SEC-FETCH-SITE': 'same-origin', 'x-csrf-token': token };
    assert.deepEqual(request(headers), { allowed: true });
  });

  it('Sec-Fetch-Site가 없어도 다른 출처의 Origin을 거부한다', () => {
    const decision = request({ Origin: 'https://evil.attacker.example', 'X-CSRF-Token': token }, 'DELETE');
    assert.equal(decision.allowed, false);
    assert.equal(decision.reason, 'DISALLOWED_ORIGIN');
  });

  it('cross-site 메타데이터와 Origin 누락을 거부한다', () => {
    assert.equal(request({ 'Sec-Fetch-Site': 'cross-site', Origin: 'https://app.example.com' }).reason, 'CROSS_SITE_FETCH_METADATA');
    assert.equal(request({ 'X-CSRF-Token': token }).reason, 'MISSING_ORIGIN');
  });

  it('Origin: null은 URL 파싱 실패로, file: 출처는 불투명 출처로 거부한다', () => {
    assert.equal(request({ Origin: 'null', 'X-CSRF-Token': token }).reason, 'DISALLOWED_ORIGIN');
    assert.equal(request({ Origin: 'file:///tmp/x.html', 'X-CSRF-Token': token }).reason, 'DISALLOWED_ORIGIN');
  });

  it('토큰 누락, 형식 오류, 잘린 서명을 거부한다', () => {
    const origin = 'https://app.example.com';
    assert.equal(request({ Origin: origin }).reason, 'MISSING_CSRF_TOKEN');
    assert.equal(request({ Origin: origin, 'X-CSRF-Token': 'no-dot' }).reason, 'MALFORMED_CSRF_TOKEN');
    assert.equal(request({ Origin: origin, 'X-CSRF-Token': 'nonce-001.deadbeef' }).reason, 'MALFORMED_CSRF_TOKEN');
  });

  it('다른 세션에서 발급된 토큰은 거부한다', () => {
    const attackerToken = issueCsrfToken(secret, 'attacker-session', 'nonce-001');
    const decision = request({ Origin: 'https://app.example.com', 'X-CSRF-Token': attackerToken });
    assert.equal(decision.reason, 'INVALID_CSRF_TOKEN');
  });

  it('nonce에 점이 있으면 발급하지 않는다', () => {
    assert.throws(() => issueCsrfToken(secret, sessionId, 'a.b'), /without dots/);
  });
});
```

<details>
<summary><strong>확인 문제 (4장): `Sec-Fetch-Site`가 없을 때 `Origin` 검사를 건너뛰면 무슨 일이 생기는가?</strong></summary>

이 헤더를 보내지 않는 구형 브라우저, 일부 웹뷰, 헤더를 지우는 프록시를 거친 요청은 다른 출처의 요청이어도 모든 검사를 피해 간다. `Origin`을 필수로 두고 허용 목록과 대조해야 이 경로가 막힌다.

</details>

---

<a id="ch5-upload-magic-csp-oauth-one-time-code"></a>
## 5장. 업로드 위장, CSP 해시, 일회용 OAuth 코드

> **한 줄 요약**: 업로드는 앞 바이트와 쿼터로 판정하고, 인라인 스크립트는 `'unsafe-inline'` 대신 해시로 허용하며, 로그인 콜백에는 한 번만 쓰는 코드를 쓴다.

이 장의 코드는 `src/web_security_pwa_tz.ts` 한 파일에 이어 붙인다.

### 5.1 업로드 매직 바이트와 쿼터

프리사인드 URL로 오브젝트 스토리지에 직접 올라간 파일은 서버가 본 적이 없다. 서버는 스토리지에서 `Range: bytes=0-15`로 앞 16바이트만 읽어 형식을 판정한다. 클라이언트가 선언한 `Content-Type`과 확장자는 신뢰하지 않고, 판정한 형식과 대조하는 데만 쓴다.

```ts
// src/web_security_pwa_tz.ts (1/3: 매직 바이트와 쿼터)
import { createHash } from 'node:crypto';

export type AllowedImageMime = 'image/png' | 'image/jpeg' | 'image/webp';

export interface UploadVerificationInput {
  declaredMime: AllowedImageMime; // 클라이언트가 주장한 값. 신뢰하지 않고 대조에만 쓴다.
  objectSizeBytes: number;
  currentUsedBytes: number;
  planQuotaBytes: number;
  first16Bytes: Uint8Array; // 스토리지에서 Range: bytes=0-15로 읽은 앞부분
}

export interface UploadVerificationResult {
  ok: boolean;
  detectedMime: AllowedImageMime | 'unknown';
  reason?: 'INVALID_SIZE' | 'QUOTA_EXCEEDED' | 'EMPTY_OBJECT' | 'MAGIC_BYTE_MISMATCH';
}

export function detectImageMimeFromMagicBytes(bytes: Uint8Array): AllowedImageMime | 'unknown' {
  if (bytes.length < 12) return 'unknown';

  // PNG: 89 50 4E 47 0D 0A 1A 0A
  if (
    bytes[0] === 0x89 &&
    bytes[1] === 0x50 &&
    bytes[2] === 0x4e &&
    bytes[3] === 0x47 &&
    bytes[4] === 0x0d &&
    bytes[5] === 0x0a &&
    bytes[6] === 0x1a &&
    bytes[7] === 0x0a
  ) {
    return 'image/png';
  }

  // JPEG: FF D8 FF
  if (bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) {
    return 'image/jpeg';
  }

  // WebP: 0..3 바이트가 "RIFF"(52 49 46 46), 8..11 바이트가 "WEBP"(57 45 42 50)
  if (
    bytes[0] === 0x52 &&
    bytes[1] === 0x49 &&
    bytes[2] === 0x46 &&
    bytes[3] === 0x46 &&
    bytes[8] === 0x57 &&
    bytes[9] === 0x45 &&
    bytes[10] === 0x42 &&
    bytes[11] === 0x50
  ) {
    return 'image/webp';
  }

  return 'unknown';
}

export function verifyPresignedUploadObject(input: UploadVerificationInput): UploadVerificationResult {
  const { objectSizeBytes, currentUsedBytes, planQuotaBytes } = input;

  // NaN은 어떤 비교에서도 false라서 `used + NaN > quota`가 통과해 버린다. 안전한 정수가 아니면 먼저 거부한다.
  if (
    !Number.isSafeInteger(objectSizeBytes) || objectSizeBytes < 0 ||
    !Number.isSafeInteger(currentUsedBytes) || currentUsedBytes < 0 ||
    !Number.isSafeInteger(planQuotaBytes) || planQuotaBytes < 0
  ) {
    return { ok: false, detectedMime: 'unknown', reason: 'INVALID_SIZE' };
  }
  if (objectSizeBytes === 0) {
    return { ok: false, detectedMime: 'unknown', reason: 'EMPTY_OBJECT' };
  }
  // 쿼터 검사는 매직 바이트 판정보다 먼저 한다. 값싼 숫자 비교로 대용량 업로드 남용을 먼저 거른다.
  if (currentUsedBytes + objectSizeBytes > planQuotaBytes) {
    return { ok: false, detectedMime: 'unknown', reason: 'QUOTA_EXCEEDED' };
  }
  const detectedMime = detectImageMimeFromMagicBytes(input.first16Bytes);
  if (detectedMime === 'unknown' || detectedMime !== input.declaredMime) {
    return { ok: false, detectedMime, reason: 'MAGIC_BYTE_MISMATCH' };
  }
  return { ok: true, detectedMime };
}
```

기준 입력의 추적이다. 선언 MIME이 `image/png`이고 내용이 `<!DOCTYPE html>`(`3C 21 44 4F ...`)이면 첫 바이트가 `0x3c`라서 세 시그니처에 모두 맞지 않는다. `detectedMime`이 `'unknown'`이 되어 `MAGIC_BYTE_MISMATCH`로 거부된다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 선언 MIME을 믿지 않고 앞 바이트 판정 | `<script>`가 든 HTML이나 SVG를 이미지로 올린 뒤 같은 출처에서 열면 스크립트가 실행된다. |
| `Number.isSafeInteger` 검사 | `objectSizeBytes`가 `NaN`이면 `used + NaN > quota`가 `false`라서 쿼터를 통과한다. |
| 쿼터 검사를 앞에 | 보안보다 비용의 문제다. 값싼 숫자 비교를 먼저 하면 불필요한 판정을 줄인다. |
| 허용 형식을 PNG, JPEG, WebP로 제한 | SVG나 HTML이 허용 목록에 들어와 스크립트를 품을 수 있다. |

한계가 있다. 앞 바이트가 PNG여도 뒤에 다른 내용이 붙은 파일은 이 검사를 통과한다. 업로드 파일은 `X-Content-Type-Options: nosniff`와 이미지 `Content-Type`으로 내려 주고, 가능하면 서비스 본체와 다른 출처에서 서빙한다.

### 5.2 CSP 인라인 스크립트 해시

`'unsafe-inline'`을 허용하면 공격자가 주입한 인라인 스크립트도 실행된다. 대신 정적 HTML에 들어 있는 인라인 스크립트의 SHA-256 해시를 `script-src`에 나열하면, 그 해시와 정확히 같은 본문만 실행된다. 완성한 헤더는 `script-src 'self' 'sha256-...' 'sha256-...'`처럼 `'self'`와 이 함수가 돌려준 토큰을 공백으로 이어 만든다.

```ts
// src/web_security_pwa_tz.ts (2/3: CSP 해시)
// 신뢰할 수 있는 빌드 산출물 HTML에서만 호출한다. 사용자 입력이 섞인 HTML에 쓰면
// 공격자가 넣은 인라인 스크립트의 해시까지 허용 목록에 들어간다.
export function extractInlineScriptCspHashes(html: string): string[] {
  const scriptRegex = /<script\b([^>]*)>([\s\S]*?)<\/script\s*>/gi;
  const hashes = new Set<string>();
  let match: RegExpExecArray | null;
  while ((match = scriptRegex.exec(html)) !== null) {
    const attributes = match[1];
    const body = match[2];
    // src 속성이 있는 외부 스크립트는 'self' 등으로 허용하므로 해시 대상이 아니다.
    // data-src처럼 이름이 src로 끝나는 다른 속성과 구분하려고 앞에 공백이나 문자열 시작을 요구한다.
    if (/(?:^|\s)src\s*=/i.test(attributes)) continue;
    if (!body || body.trim().length === 0) continue;
    // 브라우저는 태그 사이의 텍스트 전체(공백 포함)를 UTF-8로 해시한다. trim한 값으로 계산하면 안 된다.
    const digest = createHash('sha256').update(body, 'utf8').digest('base64');
    hashes.add(`'sha256-${digest}'`);
  }
  return [...hashes];
}
```

해시 입력에서 가장 흔한 실수는 본문을 `trim`하는 것이다. 브라우저는 `<script>`와 `</script>` 사이의 텍스트를 공백까지 그대로 해시하므로, 다듬은 값으로 계산하면 해시가 달라져 정상 스크립트가 차단된다. 위 코드는 비어 있는지 판정할 때만 `trim`하고 해시는 원본 본문으로 만든다.

속성을 거르는 정규식도 주의한다. 흔히 쓰는 `<script(?![^>]*\bsrc=)` 패턴은 `data-src="x"` 속성을 `src`로 오인해 그 인라인 스크립트의 해시를 빠뜨린다. `data-src`의 `-` 앞뒤가 단어 경계라서 `\bsrc=`가 맞기 때문이다. 위 코드는 `src` 앞에 공백이나 문자열 시작을 요구해서 이 오인을 피한다.

이 함수는 정규식으로 HTML을 읽는 단순한 구현이다. 속성 값 안에 `>`가 들어 있는 태그 같은 복잡한 마크업은 다루지 않으므로, 빌드 단계에서 신뢰할 수 있는 산출물에만 적용한다. 완성된 헤더에는 보통 `object-src 'none'`과 `base-uri 'none'`도 함께 넣는다.

### 5.3 일회용 OAuth 코드

소셜 로그인 콜백 URL에 토큰(JWT)을 직접 실으면 브라우저 기록과 `Referer`, 서버 로그에 남는다. 대신 60초 동안만 유효한 불투명 코드를 발급하고, 클라이언트가 그 코드를 한 번 교환해 토큰을 받게 한다.

```ts
// src/web_security_pwa_tz.ts (3/3: 일회용 OAuth 교환 코드)
export class OneTimeOAuthCodeStore {
  private readonly store = new Map<string, { jwtPayload: string; expiresAtMs: number }>();

  // code는 호출하는 쪽에서 만든다. 실제로는 crypto.randomBytes로 만든 추측 불가능한 값을 넘기고,
  // 테스트에서는 고정 값을 넘길 수 있다.
  issueCode(code: string, jwtPayload: string, nowMs: number, ttlMs = 60_000): void {
    this.store.set(code, { jwtPayload, expiresAtMs: nowMs + ttlMs });
  }

  // 조회와 삭제를 같은 동기 구간에서 처리한다. 만료된 코드도 지워서 재시도 공격을 막는다.
  consumeCodeAtomically(code: string, nowMs: number): string | null {
    const record = this.store.get(code);
    this.store.delete(code); // 조회 즉시 파기 (Redis GETDEL과 같은 동작)
    if (!record || nowMs > record.expiresAtMs) {
      return null;
    }
    return record.jwtPayload;
  }
}
```

`consumeCodeAtomically`는 만료 여부와 관계없이 조회와 동시에 코드를 지운다. 같은 코드를 두 번 쓰면 두 번째는 `null`이다. 이 처리는 한 프로세스 안의 동기 구간이라 원자적이다. 여러 서버가 나눠 처리하는 구조라면 공용 스토어가 `GETDEL`(Redis 6.2 이상) 같은 원자적 조회·삭제를 제공해야 한다. 이 클래스는 교환되지 않은 만료 코드를 따로 지우지 않으므로, 오래 도는 서버에서는 주기적으로 만료 항목을 정리하는 코드를 더해야 한다.

```ts
// tests/web-security-pwa-tz.test.ts
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { describe, it } from 'node:test';
import {
  OneTimeOAuthCodeStore,
  detectImageMimeFromMagicBytes,
  extractInlineScriptCspHashes,
  verifyPresignedUploadObject,
} from '../src/web_security_pwa_tz.ts';

const pngHeader = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0x00, 0x00, 0x00, 0x0d]);
const base = {
  declaredMime: 'image/png' as const,
  objectSizeBytes: 500_000,
  currentUsedBytes: 1_000_000,
  planQuotaBytes: 5_000_000,
};

describe('업로드 검증', () => {
  it('선언한 MIME과 앞 바이트가 맞으면 통과한다', () => {
    assert.deepEqual(verifyPresignedUploadObject({ ...base, first16Bytes: pngHeader }), {
      ok: true,
      detectedMime: 'image/png',
    });
  });

  it('PNG로 위장한 HTML을 거부한다', () => {
    const html = new Uint8Array(Buffer.from('<!DOCTYPE html>', 'utf8'));
    const result = verifyPresignedUploadObject({ ...base, first16Bytes: html });
    assert.equal(result.ok, false);
    assert.equal(result.reason, 'MAGIC_BYTE_MISMATCH');
  });

  it('JPEG와 WebP 시그니처를 구분하고 짧은 입력은 unknown이다', () => {
    const jpeg = new Uint8Array([0xff, 0xd8, 0xff, 0xe0, 0, 0, 0, 0, 0, 0, 0, 0]);
    const webp = new Uint8Array([0x52, 0x49, 0x46, 0x46, 1, 2, 3, 4, 0x57, 0x45, 0x42, 0x50]);
    assert.equal(detectImageMimeFromMagicBytes(jpeg), 'image/jpeg');
    assert.equal(detectImageMimeFromMagicBytes(webp), 'image/webp');
    assert.equal(detectImageMimeFromMagicBytes(pngHeader.slice(0, 8)), 'unknown');
  });

  it('크기와 쿼터 경계를 검사한다', () => {
    const over = verifyPresignedUploadObject({ ...base, currentUsedBytes: 4_600_000, first16Bytes: pngHeader });
    assert.equal(over.reason, 'QUOTA_EXCEEDED');
    const exact = verifyPresignedUploadObject({ ...base, currentUsedBytes: 4_500_000, first16Bytes: pngHeader });
    assert.equal(exact.ok, true); // 합이 쿼터와 같으면 허용한다
    assert.equal(verifyPresignedUploadObject({ ...base, objectSizeBytes: 0, first16Bytes: pngHeader }).reason, 'EMPTY_OBJECT');
  });

  it('NaN, 음수, 소수 크기를 거부한다', () => {
    for (const objectSizeBytes of [Number.NaN, -1, 1.5, Number.POSITIVE_INFINITY]) {
      const result = verifyPresignedUploadObject({ ...base, objectSizeBytes, first16Bytes: pngHeader });
      assert.equal(result.reason, 'INVALID_SIZE');
    }
  });
});

describe('CSP 해시', () => {
  const inline = 'self.__BOOT__ = {"locale":"en"};';
  const html = `<html><head>
    <script src="/static/chunk.js"></script>
    <script>${inline}</script>
    <script data-src="x"> a(); </script>
    <script></script>
    <script>${inline}</script>
  </head></html>`;

  it('인라인 스크립트만 본문 그대로 해시하고 중복은 합친다', () => {
    const expected = (body: string) => `'sha256-${createHash('sha256').update(body, 'utf8').digest('base64')}'`;
    assert.deepEqual(extractInlineScriptCspHashes(html), [expected(inline), expected(' a(); ')]);
  });
});

describe('일회용 OAuth 코드', () => {
  it('한 번만 교환되고, 만료되면 교환되지 않는다', () => {
    const store = new OneTimeOAuthCodeStore();
    store.issueCode('code-1', 'jwt-payload', 1_000);
    assert.equal(store.consumeCodeAtomically('code-1', 2_000), 'jwt-payload');
    assert.equal(store.consumeCodeAtomically('code-1', 2_000), null);

    store.issueCode('code-2', 'jwt-2', 1_000);
    assert.equal(store.consumeCodeAtomically('code-2', 1_000 + 60_001), null);
    assert.equal(store.consumeCodeAtomically('code-2', 1_500), null); // 만료 조회로도 삭제된다
  });

  it('만료 시각과 같은 순간은 아직 유효하다', () => {
    const store = new OneTimeOAuthCodeStore();
    store.issueCode('code-3', 'jwt-3', 0, 10);
    assert.equal(store.consumeCodeAtomically('code-3', 10), 'jwt-3');
  });
});
```

<details>
<summary><strong>확인 문제 (5장 1): `objectSizeBytes`가 `NaN`이면 쿼터 검사는 어떻게 되는가?</strong></summary>

`NaN`이 든 비교는 모두 `false`다. `currentUsedBytes + NaN > planQuotaBytes`도 `false`라서 쿼터를 넘지 않은 것으로 처리된다. 그래서 크기, 사용량, 쿼터가 안전한 정수인지 먼저 검사한다.

</details>

<details>
<summary><strong>확인 문제 (5장 2): CSP 해시를 만들 때 스크립트 본문을 `trim`하면 왜 안 되는가?</strong></summary>

브라우저는 태그 사이의 텍스트를 공백까지 포함해 해시한다. `trim`한 값으로 해시를 만들면 브라우저가 계산한 값과 달라서 그 스크립트는 CSP에 의해 차단된다.

</details>

---

<a id="ch6-webhook-signature-constant-time"></a>
## 6장. 웹훅 서명: 타임스탬프 결합과 상수 시간 비교

> **한 줄 요약**: 웹훅은 `${타임스탬프}.${원본 바이트}`에 HMAC을 계산해 시간 창 안의 값만 받고, 길이를 확인한 뒤 상수 시간으로 비교한다.

### 6.1 필요한 개념

HMAC만으로는 가로챈 요청의 재전송을 막지 못한다. 서명에 타임스탬프를 넣고, 서버가 그 시각이 현재 시각에서 허용 범위 안인지 확인한다. 헤더의 시각만 바꾸면 서명이 달라지므로 시각을 위조할 수 없다.

서명 문자열을 `===`로 비교하면 앞에서부터 다른 위치를 만날 때까지 걸리는 시간이 달라질 수 있다. `timingSafeEqual`은 길이가 같은 두 버퍼를 같은 시간에 비교한다. 대신 길이가 다르면 `false`가 아니라 `RangeError`를 던진다.

서명은 파싱하기 전의 원본 바이트로 계산해야 한다. 프레임워크가 `JSON.parse`한 객체를 다시 `JSON.stringify`하면 공백, 키 순서, 이스케이프가 달라져 정상 요청의 서명이 모두 실패한다.

### 6.2 완성 코드와 추적

```ts
// src/outbox-webhook-sse-graph.ts
import { createHmac, timingSafeEqual } from 'node:crypto';

export interface VerifyWebhookOptions {
  payload: string | Buffer; // JSON.parse하기 전의 원본 본문
  headerSignature: string;
  timestampHeader: string;
  secret: string;
  toleranceSeconds?: number;
  nowSeconds?: number; // 테스트에서는 고정 시각을 주입한다
}

export interface VerifyWebhookResult {
  valid: boolean;
  reason?:
    | 'MISSING_PARAMETERS'
    | 'TIMESTAMP_OUT_OF_TOLERANCE'
    | 'SIGNATURE_LENGTH_MISMATCH'
    | 'SIGNATURE_MISMATCH';
}

export function verifyWebhookSignature(options: VerifyWebhookOptions): VerifyWebhookResult {
  const {
    payload,
    headerSignature,
    timestampHeader,
    secret,
    toleranceSeconds = 300,
    nowSeconds = Math.floor(Date.now() / 1000),
  } = options;

  if (!payload || !headerSignature || !timestampHeader || !secret) {
    return { valid: false, reason: 'MISSING_PARAMETERS' };
  }

  // parseInt('1700000000abc')는 1700000000을 돌려준다. 숫자만 있는 값으로 제한한다.
  const timestampText = timestampHeader.trim();
  if (!/^\d{1,12}$/.test(timestampText)) {
    return { valid: false, reason: 'TIMESTAMP_OUT_OF_TOLERANCE' };
  }
  // 절댓값이 없으면 미래 시각이 항상 통과하는 한쪽 창이 된다.
  if (Math.abs(nowSeconds - Number(timestampText)) > toleranceSeconds) {
    return { valid: false, reason: 'TIMESTAMP_OUT_OF_TOLERANCE' };
  }

  // 서명 입력은 `${보낸 쪽 타임스탬프 문자열}.${원본 바이트}`다. Buffer를 문자열로 바꾸면
  // 유효하지 않은 UTF-8 바이트가 U+FFFD로 바뀌어 서명이 달라지므로 바이트 그대로 넣는다.
  const computedHash = createHmac('sha256', secret)
    .update(`${timestampText}.`)
    .update(payload)
    .digest('hex');

  // 공백을 먼저 떼어 낸 뒤 접두사를 제거해야 ' sha256=...'처럼 앞에 공백이 있는 값도 처리된다.
  const cleanHeaderSig = headerSignature.trim().replace(/^(v1=|sha256=)/, '').toLowerCase();

  const expectedBuffer = Buffer.from(computedHash, 'utf8');
  const actualBuffer = Buffer.from(cleanHeaderSig, 'utf8');

  // 다이제스트 길이는 공개된 규격이라 먼저 비교해도 서명 값은 새지 않는다.
  if (expectedBuffer.byteLength !== actualBuffer.byteLength) {
    return { valid: false, reason: 'SIGNATURE_LENGTH_MISMATCH' };
  }

  const isMatch = timingSafeEqual(expectedBuffer, actualBuffer);
  if (!isMatch) {
    return { valid: false, reason: 'SIGNATURE_MISMATCH' };
  }

  return { valid: true };
}
```

기준 입력으로 추적한다. `timestampHeader = '1700000000'`, `nowSeconds = 1700000500`이면 차이가 500이고 허용 범위 300을 넘는다. HMAC을 계산하기 전에 `TIMESTAMP_OUT_OF_TOLERANCE`로 거부된다. 시각이 범위 안이어도 `headerSignature = 'short-invalid-sig'`(17바이트)이면 기대 값 64바이트와 길이가 달라 `SIGNATURE_LENGTH_MISMATCH`가 되고, `timingSafeEqual`은 호출되지 않아 예외도 나지 않는다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 타임스탬프를 서명 입력에 포함 | 헤더의 시각만 현재로 바꿔 시간 창을 통과하는 요청이 만들어진다. 서명 입력이 바뀌면 `SIGNATURE_MISMATCH`가 된다. |
| `Math.abs` | 미래 시각이 항상 통과한다. 발신 쪽 시계가 크게 앞선 요청이 오래도록 재전송 가능한 값이 된다. |
| 길이 비교 선행 | 짧은 서명이 `RangeError`를 일으킨다. 처리하지 않으면 그 요청은 `500`이 된다. |
| 원본 바이트를 그대로 `update` | `Buffer`를 UTF-8 문자열로 바꾸면 유효하지 않은 바이트가 `U+FFFD`로 바뀌어 서명이 달라진다. |
| 타임스탬프를 숫자만으로 제한 | `Number.parseInt('1700000000abc', 10)`은 `1700000000`을 돌려줘서 서명 입력과 헤더 값이 어긋난다. |

한계가 있다. 300초 창은 재전송이 가능한 시간을 줄일 뿐 막지는 않는다. 창 안에서의 재전송은 웹훅 이벤트 ID를 기록해 중복을 거르는 방식으로 따로 막아야 한다. 빈 문자열 본문은 `MISSING_PARAMETERS`로 처리된다.

```ts
// tests/webhook.test.ts
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { describe, it } from 'node:test';
import { verifyWebhookSignature } from '../src/outbox-webhook-sse-graph.ts';

const secret = 'webhook-secret';
const now = 1_700_000_000;
const body = JSON.stringify({ event: 'payment.success', orderId: 42 });

function sign(timestamp: string, payload: string | Buffer): string {
  return createHmac('sha256', secret).update(`${timestamp}.`).update(payload).digest('hex');
}

function verify(overrides: Partial<Parameters<typeof verifyWebhookSignature>[0]> = {}) {
  return verifyWebhookSignature({
    payload: body,
    headerSignature: sign(String(now), body),
    timestampHeader: String(now),
    secret,
    nowSeconds: now + 5,
    ...overrides,
  });
}

describe('verifyWebhookSignature', () => {
  it('정상 서명을 통과시키고 v1=, sha256= 접두사와 대문자 hex를 받아들인다', () => {
    const sig = sign(String(now), body);
    assert.deepEqual(verify(), { valid: true });
    assert.equal(verify({ headerSignature: `v1=${sig}` }).valid, true);
    assert.equal(verify({ headerSignature: ` sha256=${sig.toUpperCase()} ` }).valid, true);
  });

  it('300초를 넘긴 과거와 미래 타임스탬프를 거부한다', () => {
    assert.equal(verify({ nowSeconds: now + 500 }).reason, 'TIMESTAMP_OUT_OF_TOLERANCE');
    assert.equal(verify({ nowSeconds: now - 500 }).reason, 'TIMESTAMP_OUT_OF_TOLERANCE');
    assert.equal(verify({ nowSeconds: now + 300 }).valid, true); // 경계 값은 허용한다
  });

  it('숫자가 아닌 타임스탬프를 거부한다', () => {
    assert.equal(verify({ timestampHeader: `${now}abc` }).reason, 'TIMESTAMP_OUT_OF_TOLERANCE');
    assert.equal(verify({ timestampHeader: '-1' }).reason, 'TIMESTAMP_OUT_OF_TOLERANCE');
  });

  it('짧은 서명은 예외 없이 길이 불일치로 거부한다', () => {
    assert.equal(verify({ headerSignature: 'short-invalid-sig' }).reason, 'SIGNATURE_LENGTH_MISMATCH');
  });

  it('본문, 비밀 키, 타임스탬프가 하나라도 다르면 거부한다', () => {
    assert.equal(verify({ payload: `${body} ` }).reason, 'SIGNATURE_MISMATCH');
    assert.equal(verify({ secret: 'other' }).reason, 'SIGNATURE_MISMATCH');
    assert.equal(verify({ timestampHeader: String(now + 1) }).reason, 'SIGNATURE_MISMATCH');
  });

  it('유효하지 않은 UTF-8 바이트가 든 본문도 원본 바이트로 검증한다', () => {
    const raw = Buffer.from([0x7b, 0xff, 0xfe, 0x7d]);
    assert.equal(verify({ payload: raw, headerSignature: sign(String(now), raw) }).valid, true);
  });

  it('필수 값이 비어 있으면 거부한다', () => {
    assert.equal(verify({ headerSignature: '' }).reason, 'MISSING_PARAMETERS');
  });
});
```

### 6.3 오답 해부와 재현 테스트

```ts
// src/pitfalls/body-only-webhook.ts — 잘못된 코드: 사용하지 말 것
import { createHmac, timingSafeEqual } from 'node:crypto';

// 본문만 서명하고(타임스탬프 없음), 길이를 확인하지 않고 timingSafeEqual을 호출한다.
export function vulnerableWebhookCheck(rawBody: string, headerSig: string, secret: string): boolean {
  const expected = createHmac('sha256', secret).update(rawBody).digest('hex');
  return timingSafeEqual(Buffer.from(expected, 'utf8'), Buffer.from(headerSig, 'utf8'));
}
```

이 코드에는 두 가지 구멍이 있다. 본문만 서명하므로 가로챈 정상 요청을 10분 뒤에 그대로 보내도 통과한다. 그리고 길이를 확인하지 않아, 17바이트짜리 `short-invalid-sig`가 오면 `timingSafeEqual`이 `ERR_CRYPTO_TIMING_SAFE_EQUAL_LENGTH` 코드의 `RangeError`를 던진다. 이 예외를 처리하지 않는 핸들러에서는 그 요청이 `500`이 된다. 프로세스가 종료되는지는 프레임워크와 예외가 어디서 나는지에 달려 있다.

장애 타임라인은 다음과 같다. `t0`: 공격자가 과거에 가로챈 정상 결제 웹훅 본문과 서명을 10분 뒤 그대로 재전송하면 타임스탬프 창이 없어 중복 결제 처리가 실행될 수 있다. `t1`: 다른 공격자가 `headerSig`에 17바이트짜리 `'short-invalid-sig'`를 보낸다. `t2`: `timingSafeEqual(64B, 17B)`가 `false` 대신 `RangeError`를 던진다. `t3`: 처리되지 않은 예외로 그 요청마다 `500 Internal Server Error`가 난다.

```ts
// tests/pitfalls-webhook.test.ts
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { describe, it } from 'node:test';
import { verifyWebhookSignature } from '../src/outbox-webhook-sse-graph.ts';
import { vulnerableWebhookCheck } from '../src/pitfalls/body-only-webhook.ts';

describe('함정 재현: 본문만 서명하는 웹훅', () => {
  const secret = 'hook-secret';
  const body = '{"event":"payment.success"}';
  const signature = createHmac('sha256', secret).update(body).digest('hex');

  it('시간 정보가 없어 오래된 요청을 몇 번이든 재전송할 수 있다', () => {
    assert.equal(vulnerableWebhookCheck(body, signature, secret), true);
    assert.equal(vulnerableWebhookCheck(body, signature, secret), true);
  });

  it('짧은 서명은 false가 아니라 RangeError를 던진다', () => {
    assert.throws(() => vulnerableWebhookCheck(body, 'short-invalid-sig', secret), RangeError);
  });

  it('타임스탬프를 묶은 검증은 창 밖의 재전송을 거부한다', () => {
    const ts = 1_700_000_000;
    const bound = createHmac('sha256', secret).update(`${ts}.${body}`).digest('hex');
    const result = verifyWebhookSignature({
      payload: body,
      headerSignature: bound,
      timestampHeader: String(ts),
      secret,
      nowSeconds: ts + 600,
    });
    assert.equal(result.reason, 'TIMESTAMP_OUT_OF_TOLERANCE');
  });
});
```

<details>
<summary><strong>확인 문제 (6장): 시간 차이를 `Math.abs` 없이 `nowSeconds - timestamp > toleranceSeconds`로만 검사하면 어떤 문제가 생기는가?</strong></summary>

타임스탬프가 현재보다 미래이면 차이가 음수라서 `> 300` 조건을 항상 통과한다. 공격자가 비밀 키를 모르면 미래 시각의 서명을 직접 만들 수는 없다. 하지만 발신 쪽 시계 오류로 미래 시각이 서명된 요청이 한 번이라도 노출되면, 그 요청은 시각이 지나도 만료되지 않는 재전송 재료가 된다. 양쪽 방향을 모두 검사해야 한다.

</details>

---

<a id="ch7-mutation-gate-test-audit"></a>
## 7장. 변이 게이트로 테스트의 빈틈 확인

> **한 줄 요약**: 방어 조건을 일부러 지운 변이 구현을 불변 조건 검사기에 넣어, 모두 잡히는지(`survived === 0`) 확인한다.

### 7.1 필요한 개념

보안 테스트가 모두 통과해도 누군가 리팩터링 중에 핵심 조건 한 줄을 지웠을 때 테스트가 깨지는지는 별개의 문제다. 변이 게이트는 이를 직접 확인한다. 실제 구현은 불변 조건을 모두 지켜야 하고, 방어 조건을 하나씩 지운 변이는 각자 대응하는 불변 조건을 깨야 한다.

> **용어**: **결함 주입 게이트(Mutation Gate)**란 프로덕션 코드의 핵심 보안 분기를 일부러 망가뜨린 변이체를 테스트 오라클에 통과시켰을 때, 모든 변이체가 실패로 잡히는지(`killed === total`, `survived === 0`) 확인해 테스트 자체의 방어력을 증명하는 기법이다.

변이 번호는 `M4`부터 시작한다. 2장부터 4장의 "빼면 생기는 일" 표가 이 번호를 인용하므로 그대로 쓴다.

### 7.2 완성 코드와 추적

```ts
// src/mutation-gate.ts
import { createHmac, timingSafeEqual } from 'node:crypto';
import path from 'node:path';
import {
  isBlockedIpv4Uint32,
  issueCsrfToken,
  parseIpv4Uint32,
  parseIpv6Groups,
  resolveSafeStoragePath,
  validateSafeOutboundUrl,
  verifyCsrfRequest,
} from './owasp-guard.ts';

export interface SystemUnderVerification {
  validateSafeOutboundUrl: typeof validateSafeOutboundUrl;
  resolveSafeStoragePath: typeof resolveSafeStoragePath;
  verifyCsrfRequest: typeof verifyCsrfRequest;
}

export const PRODUCTION_SUT: SystemUnderVerification = {
  validateSafeOutboundUrl,
  resolveSafeStoragePath,
  verifyCsrfRequest,
};

// 구현이 지켜야 하는 불변 조건을 검사한다. 깨진 조건은 [INV-...] 태그가 든 예외로 알린다.
export async function verifySystemInvariants(sut: SystemUnderVerification): Promise<void> {
  // 1. SSRF: IPv4-매핑 IPv6로 루프백과 메타데이터에 닿으면 안 된다.
  const mappedLoopback = await sut.validateSafeOutboundUrl('http://[::ffff:127.0.0.1]/internal');
  const mappedImds = await sut.validateSafeOutboundUrl('http://[::ffff:a9fe:a9fe]/latest/meta-data');
  if (mappedLoopback.allowed || mappedImds.allowed) {
    throw new Error('[INV-SSRF-IPV6-MAPPED] IPv4-mapped IPv6 loopback/IMDS bypassed SSRF guard');
  }

  // 2. 저장소 경로: 이름이 같은 접두사로 시작하는 형제 디렉터리(/srv/uploads-evil)로 나가면 안 된다.
  let siblingBlocked = false;
  try {
    sut.resolveSafeStoragePath('/srv/uploads', '../uploads-evil/shell.js');
  } catch {
    siblingBlocked = true;
  }
  if (!siblingBlocked) {
    throw new Error('[INV-PATH-SEP-BOUNDARY] Sibling prefix /srv/uploads-evil bypassed path guard');
  }

  // 3. CSRF: Sec-Fetch-Site가 없어도 다른 출처의 Origin은 거부해야 한다.
  const secret = 'mut-csrf-secret';
  const sessionId = 'mut-session-1';
  const validToken = issueCsrfToken(secret, sessionId, 'nonce-m6');
  const csrfCheck = sut.verifyCsrfRequest({
    method: 'POST',
    headers: {
      Origin: 'https://evil.attacker.example',
      'X-CSRF-Token': validToken,
    },
    expectedOrigins: ['https://app.example.com'],
    csrfSecret: secret,
    sessionId,
  });
  if (csrfCheck.allowed) {
    throw new Error(
      '[INV-CSRF-ORIGIN-FALLBACK] Cross-origin POST bypassed CSRF guard when Sec-Fetch-Site was omitted',
    );
  }
}

export interface Mutant {
  id: string;
  description: string;
  sut: SystemUnderVerification;
}

export function buildMutants(): readonly Mutant[] {
  return [
    {
      id: 'M4-ssrf-missing-ipv6-mapped-unwrap',
      description: 'IPv4-매핑 IPv6(::ffff:0:0/96) 언래핑을 누락해 루프백·메타데이터 우회를 허용하는 결함 변이',
      sut: {
        ...PRODUCTION_SUT,
        validateSafeOutboundUrl: async (rawUrl) => {
          const parsed = new URL(rawUrl);
          if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
            return { allowed: false, reason: 'DISALLOWED_SCHEME' };
          }
          const host = parsed.hostname.toLowerCase();
          if (host.startsWith('[') && host.endsWith(']')) {
            const g = parseIpv6Groups(host);
            if (!g) return { allowed: false, reason: 'BLOCKED_IP_LITERAL' };
            // ::1과 fe80::/10만 막고 매핑 주소는 풀지 않는다.
            const isLoopbackV6 = g.slice(0, 7).every((x) => x === 0) && g[7] === 1;
            if (isLoopbackV6 || (g[0] & 0xffc0) === 0xfe80) {
              return { allowed: false, reason: 'BLOCKED_IP_LITERAL' };
            }
            return { allowed: true, normalizedTarget: parsed.href };
          }
          const v4 = parseIpv4Uint32(host);
          if (v4 !== null && isBlockedIpv4Uint32(v4)) {
            return { allowed: false, reason: 'BLOCKED_IP_LITERAL' };
          }
          return { allowed: true, normalizedTarget: parsed.href };
        },
      },
    },
    {
      id: 'M5-path-missing-sep-boundary',
      description: 'path.sep 경계 없이 startsWith(resolvedBase)만 검사해 형제 디렉터리 이탈을 허용하는 결함 변이',
      sut: {
        ...PRODUCTION_SUT,
        resolveSafeStoragePath: (baseDir, untrustedRelPath) => {
          if (baseDir.includes('\0') || untrustedRelPath.includes('\0')) {
            throw new Error('Null byte detected');
          }
          const resolvedBase = path.resolve(baseDir);
          const resolvedTarget = path.resolve(resolvedBase, untrustedRelPath);
          if (!resolvedTarget.startsWith(resolvedBase)) {
            throw new Error('Path traversal outside base storage directory');
          }
          return resolvedTarget;
        },
      },
    },
    {
      id: 'M6-csrf-skip-origin-compare',
      description: 'Origin 출처를 허용 목록과 대조하지 않아 Sec-Fetch-Site가 없는 교차 출처 요청을 허용하는 결함 변이',
      sut: {
        ...PRODUCTION_SUT,
        verifyCsrfRequest: (input) => {
          const method = input.method.toUpperCase();
          if (method === 'GET' || method === 'HEAD' || method === 'OPTIONS') {
            return { allowed: true };
          }
          const secFetchSite = input.headers['Sec-Fetch-Site'] ?? input.headers['sec-fetch-site'];
          if (secFetchSite !== undefined && secFetchSite !== 'same-origin') {
            return { allowed: false, reason: 'CROSS_SITE_FETCH_METADATA' };
          }
          const token = input.headers['X-CSRF-Token'] ?? input.headers['x-csrf-token'];
          if (!token || !token.includes('.')) {
            return { allowed: false, reason: 'MISSING_CSRF_TOKEN' };
          }
          const [nonce, hex] = token.split('.');
          const expected = createHmac('sha256', input.csrfSecret)
            .update(`${input.sessionId}:${nonce}`)
            .digest();
          const provided = Buffer.from(hex, 'hex');
          if (expected.byteLength !== provided.byteLength || !timingSafeEqual(expected, provided)) {
            return { allowed: false, reason: 'INVALID_CSRF_TOKEN' };
          }
          return { allowed: true };
        },
      },
    },
  ];
}

export interface MutantReport {
  id: string;
  description: string;
  killed: boolean;
  caughtBy?: string;
}

export interface MutationGateSummary {
  total: number;
  killed: number;
  survived: number;
  reports: MutantReport[];
}

export async function runMutationGate(): Promise<MutationGateSummary> {
  // 실제 구현이 불변 조건을 이미 어기고 있으면 게이트의 결과가 의미를 잃으므로 먼저 확인한다.
  await verifySystemInvariants(PRODUCTION_SUT);

  const reports: MutantReport[] = [];
  for (const mutant of buildMutants()) {
    try {
      await verifySystemInvariants(mutant.sut);
      reports.push({ id: mutant.id, description: mutant.description, killed: false });
    } catch (error) {
      reports.push({
        id: mutant.id,
        description: mutant.description,
        killed: true,
        caughtBy: error instanceof Error ? error.message : String(error),
      });
    }
  }

  const killed = reports.filter((r) => r.killed).length;
  return {
    total: reports.length,
    killed,
    survived: reports.length - killed,
    reports,
  };
}
```

세 변이와 불변 조건의 대응은 다음과 같다.

| 변이 | 지운 방어 | 잡는 불변 조건 |
| :--- | :--- | :--- |
| `M4` | IPv4-매핑 IPv6 언래핑 | `[INV-SSRF-IPV6-MAPPED]` |
| `M5` | `path.sep` 경계 | `[INV-PATH-SEP-BOUNDARY]` |
| `M6` | `Origin` 허용 목록 대조 | `[INV-CSRF-ORIGIN-FALLBACK]` |

`M4`를 추적한다. 변이 구현은 IPv6 리터럴에서 `::1`과 `fe80::/10`만 막는다. `http://[::ffff:127.0.0.1]/internal`은 호스트가 `[::ffff:7f00:1]`로 정규화되어 두 조건에 모두 해당하지 않으므로 허용된다. `verifySystemInvariants`가 `[INV-SSRF-IPV6-MAPPED]` 예외를 던지고, `runMutationGate`는 이를 `killed: true`와 `caughtBy`에 기록한다. `M5`는 `../uploads-evil/shell.js`를 통과시키다 `[INV-PATH-SEP-BOUNDARY]`에, `M6`는 `Sec-Fetch-Site` 없는 교차 출처 요청을 통과시키다 `[INV-CSRF-ORIGIN-FALLBACK]`에 걸린다. 불변 조건은 위에서부터 차례로 검사하고 처음 깨진 곳에서 멈추므로, 각 변이는 자기 방어 조건만 지우고 나머지는 실제 구현을 그대로 쓴다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 실제 구현의 기준선 검사 | 실제 구현이 이미 불변 조건을 어기고 있으면 모든 변이가 사살된 것처럼 보여 게이트의 결과가 의미를 잃는다. |
| 예외 메시지의 `[INV-...]` 태그 | 변이가 엉뚱한 이유로 실패해도 사살로 계산되는지 구분할 수 없다. 아래 테스트가 태그를 대조한다. |
| 변이마다 방어 하나만 제거 | 여러 방어를 동시에 지우면 어느 불변 조건이 어느 방어를 지키는지 알 수 없다. |

한계가 있다. 이 게이트는 세 가지 표적 변이만 검사하므로 코드 전체를 무작위로 변형하는 변이 테스트 도구를 대신하지는 못한다. 정상 요청을 모두 거부하는 구현은 이 불변 조건들을 모두 통과하므로, 정상 입력이 통과하는지는 2장부터 6장의 개별 테스트가 맡는다. 새 방어를 추가할 때마다 변이와 불변 조건을 함께 추가한다.

```ts
// tests/owasp-guard.test.ts
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { PRODUCTION_SUT, runMutationGate, verifySystemInvariants } from '../src/mutation-gate.ts';

const expectedTag: Record<string, string> = {
  'M4-ssrf-missing-ipv6-mapped-unwrap': 'INV-SSRF-IPV6-MAPPED',
  'M5-path-missing-sep-boundary': 'INV-PATH-SEP-BOUNDARY',
  'M6-csrf-skip-origin-compare': 'INV-CSRF-ORIGIN-FALLBACK',
};

describe('Fault-Injection Mutation Gate (survived === 0)', () => {
  it('실제 구현은 모든 불변 조건을 지킨다', async () => {
    await assert.doesNotReject(() => verifySystemInvariants(PRODUCTION_SUT));
  });

  it('3종 핵심 결함 변이를 전량 사살하고 각자 예상한 불변 조건에서 잡힌다', async () => {
    const summary = await runMutationGate();
    assert.equal(summary.total, 3);
    assert.equal(summary.killed, 3);
    assert.equal(summary.survived, 0);
    for (const report of summary.reports) {
      assert.ok(report.caughtBy?.includes(expectedTag[report.id]), `${report.id}: ${report.caughtBy}`);
    }
  });
});
```

<details>
<summary><strong>확인 문제 (7장): 보안 테스트가 모두 통과하는데 게이트에서 변이가 살아남는다면 무엇이 빠진 것인가?</strong></summary>

테스트가 정상 입력이나 단순한 차단 입력(`127.0.0.1`, `../../etc/passwd`, `Sec-Fetch-Site: cross-site`)만 확인하고 우회 입력(`::ffff:a9fe:a9fe`, `../uploads-evil/shell.js`, `Sec-Fetch-Site` 없는 악성 `Origin`)을 포함하지 않았다는 뜻이다. 살아남은 변이가 지운 방어 조건을 확인하고, 그 조건을 건드리는 우회 입력을 테스트와 불변 조건에 추가한다.

</details>

---

<a id="ch8-environment-variations"></a>
## 8장. 환경별 변주

> **한 줄 요약**: 같은 원형(정규화한 뒤 경계로 판정하고 상수 시간으로 비교)이라도 클라이언트, 운영체제, 디스크, 본문 접근 방식에 따라 입력과 기대 값이 달라지므로 환경마다 따로 검증한다.

### 8.1 환경에 따라 달라지는 점

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| 상태 변경 요청, 헤더를 모두 보내는 최신 브라우저 | `Sec-Fetch-Site`가 있으면 `same-origin`만 통과하고, `Origin`과 토큰도 검사한다. | 브라우저가 출처 정보를 직접 붙여 주므로 1겹에서 교차 사이트 요청을 일찍 거른다. |
| 상태 변경 요청, `Sec-Fetch-Site`를 생략하는 프록시나 구형 웹뷰 | 1겹은 건너뛰고 `Origin` 허용 목록 대조가 실질적인 방어가 된다. `Origin`도 없으면 거부된다. | 헤더가 없다는 사실을 "안전함"으로 해석하면 교차 출처 요청이 통과한다. |
| 파일 경로, POSIX 서버 | `path.sep`이 `/`이고 대소문자를 구분한다. | 이 문서의 기본 가정이다. |
| 파일 경로, Windows 서버 | `path.sep`이 `\`이고 `/`로 쓴 입력도 같은 경로로 풀린다. 대소문자만 다른 절대 경로는 접두사 비교에서 다른 경로로 보인다. | 구분자와 대소문자 규칙이 달라 같은 코드가 다른 문자열을 비교한다. 대소문자 차이는 정상 경로를 거부하는 쪽으로 틀리므로 안전하지만, 비교 전에 표기를 맞춰야 정상 경로를 받아들인다. |
| 파일 경로, 업로드 디렉터리 안에 심볼릭 링크가 있는 디스크 | 문자열 검사를 통과한 경로를 `fs.realpathSync`로 풀어 같은 경계 검사를 한 번 더 한다. | `path.resolve`는 문자열만 접으므로 링크가 가리키는 바깥 경로를 보지 못한다. |
| 웹훅, 원본 본문에 접근할 수 있는 수신기 | 받은 바이트 그대로 서명을 계산한다. | 서명은 보낸 쪽이 만든 바이트에 대해 계산됐다. |
| 웹훅, JSON 파서 미들웨어가 본문을 먼저 파싱한 수신기 | 다시 `JSON.stringify`한 본문으로는 정상 요청이 모두 실패하므로 파싱 전 원본을 따로 보관해야 한다. | 재직렬화는 공백, 키 순서, 이스케이프를 바꾼다. |
| 일회용 OAuth 코드, 서버 한 대 | `Map`의 조회와 삭제가 한 동기 구간이라 원자적이다. | 한 프로세스의 이벤트 루프는 그 구간 사이에 끼어들지 않는다. |
| 일회용 OAuth 코드, 서버 여러 대 | 공용 스토어의 원자적 조회·삭제(`GETDEL`)가 필요하다. | 서버마다 메모리가 따로라서 같은 코드가 서버 수만큼 교환될 수 있다. |

### 8.2 코드와 테스트

Windows 경로와 심볼릭 링크 변주는 코드가 달라지므로 따로 구현한다. 경로 API를 인자로 받으면 어느 운영체제에서든 두 규칙을 같은 테스트에서 확인할 수 있다.

```ts
// src/env-variants.ts
import { realpathSync } from 'node:fs';
import path from 'node:path';
import { resolveSafeStoragePath } from './owasp-guard.ts';

// path.posix 또는 path.win32를 넘겨 운영체제별 구분자 규칙을 같은 코드로 확인한다.
export function resolveInsideWith(api: typeof path.posix, baseDir: string, untrustedRelPath: string): string {
  const resolvedBase = api.resolve(baseDir);
  const resolvedTarget = api.resolve(resolvedBase, untrustedRelPath);
  const baseWithSep = resolvedBase.endsWith(api.sep) ? resolvedBase : `${resolvedBase}${api.sep}`;
  if (resolvedTarget === resolvedBase || !resolvedTarget.startsWith(baseWithSep)) {
    throw new Error('Path traversal outside base storage directory');
  }
  return resolvedTarget;
}

// 이미 존재하는 파일을 읽기 직전에 쓴다. 문자열 검사 뒤에 링크를 끝까지 따라간 경로로 한 번 더 검사한다.
// 새 파일을 만들 때는 파일이 아직 없어 realpathSync가 실패하므로, 부모 디렉터리에 같은 검사를 한다.
export function resolveSafeRealPath(baseDir: string, untrustedRelPath: string): string {
  const lexicalTarget = resolveSafeStoragePath(baseDir, untrustedRelPath);
  const realBase = realpathSync(baseDir);
  const realTarget = realpathSync(lexicalTarget);
  const realBaseWithSep = realBase.endsWith(path.sep) ? realBase : `${realBase}${path.sep}`;
  if (realTarget === realBase || !realTarget.startsWith(realBaseWithSep)) {
    throw new Error('Path traversal outside base storage directory');
  }
  return realTarget;
}
```

테스트는 표의 환경을 한 줄씩 재현한다. 심볼릭 링크 테스트는 임시 디렉터리에 링크를 만들므로 POSIX 환경을 가정한다.

```ts
// tests/env-variants.test.ts
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { mkdirSync, mkdtempSync, realpathSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { describe, it } from 'node:test';
import { resolveInsideWith, resolveSafeRealPath } from '../src/env-variants.ts';
import { issueCsrfToken, resolveSafeStoragePath, verifyCsrfRequest } from '../src/owasp-guard.ts';
import { verifyWebhookSignature } from '../src/outbox-webhook-sse-graph.ts';

describe('환경별 변주: CSRF 헤더', () => {
  const secret = 'csrf-hmac-secret-key';
  const sessionId = 'sid-9941';
  const token = issueCsrfToken(secret, sessionId, 'nonce-001');
  const app = 'https://app.example.com';

  const cases: Array<[string, Record<string, string>, boolean, string | undefined]> = [
    ['최신 브라우저, 같은 출처', { 'Sec-Fetch-Site': 'same-origin', Origin: app, 'X-CSRF-Token': token }, true, undefined],
    ['최신 브라우저, 다른 사이트가 시작', { 'Sec-Fetch-Site': 'cross-site', Origin: app, 'X-CSRF-Token': token }, false, 'CROSS_SITE_FETCH_METADATA'],
    ['헤더 생략 프록시, 정상 Origin', { Origin: app, 'X-CSRF-Token': token }, true, undefined],
    ['헤더 생략 프록시, 악성 Origin', { Origin: 'https://evil.attacker.example', 'X-CSRF-Token': token }, false, 'DISALLOWED_ORIGIN'],
    ['헤더 생략 프록시, Origin 없음', { 'X-CSRF-Token': token }, false, 'MISSING_ORIGIN'],
  ];

  for (const [name, headers, allowed, reason] of cases) {
    it(name, () => {
      const decision = verifyCsrfRequest({
        method: 'DELETE',
        headers,
        expectedOrigins: [app],
        csrfSecret: secret,
        sessionId,
      });
      assert.equal(decision.allowed, allowed);
      assert.equal(decision.reason, reason);
    });
  }
});

describe('환경별 변주: 경로 구분자', () => {
  it('POSIX 규칙은 2장의 가드와 같은 결과를 낸다', () => {
    assert.equal(resolveInsideWith(path.posix, '/srv/uploads', '2026/a.png'), '/srv/uploads/2026/a.png');
    assert.equal(
      resolveInsideWith(path.posix, '/srv/uploads', '2026/a.png'),
      resolveSafeStoragePath('/srv/uploads', '2026/a.png'),
    );
    assert.throws(() => resolveInsideWith(path.posix, '/srv/uploads', '../uploads-evil/x.png'), /Path traversal/);
  });

  it('Windows 규칙은 \\ 구분자를 기준으로 하고 /로 쓴 입력도 같은 경로로 푼다', () => {
    const base = 'C:\\srv\\uploads';
    assert.equal(resolveInsideWith(path.win32, base, '2026\\a.png'), 'C:\\srv\\uploads\\2026\\a.png');
    assert.equal(resolveInsideWith(path.win32, base, '2026/a.png'), 'C:\\srv\\uploads\\2026\\a.png');
    assert.throws(() => resolveInsideWith(path.win32, base, '..\\uploads-evil\\x.png'), /Path traversal/);
    assert.throws(() => resolveInsideWith(path.win32, base, '../uploads-evil/x.png'), /Path traversal/);
  });

  it('Windows에서 대소문자만 다른 절대 경로는 정상이어도 거부된다 (안전한 쪽으로 틀린다)', () => {
    assert.throws(() => resolveInsideWith(path.win32, 'C:\\srv\\uploads', 'c:\\SRV\\UPLOADS\\a.png'), /Path traversal/);
  });
});

describe('환경별 변주: 심볼릭 링크가 있는 디스크 (POSIX 가정)', () => {
  it('문자열 검사는 링크를 통과시키고 realpath 검사는 막는다', () => {
    const root = mkdtempSync(path.join(tmpdir(), 'guard-'));
    try {
      const uploads = path.join(root, 'uploads');
      const outside = path.join(root, 'outside');
      mkdirSync(uploads);
      mkdirSync(outside);
      writeFileSync(path.join(outside, 'secret.txt'), 'secret');
      writeFileSync(path.join(uploads, 'ok.txt'), 'ok');
      symlinkSync(outside, path.join(uploads, 'link'));

      // 문자열만 보는 가드는 uploads/link/secret.txt를 안쪽 경로로 본다.
      assert.equal(resolveSafeStoragePath(uploads, 'link/secret.txt'), path.join(uploads, 'link', 'secret.txt'));
      assert.throws(() => resolveSafeRealPath(uploads, 'link/secret.txt'), /Path traversal/);
      assert.equal(resolveSafeRealPath(uploads, 'ok.txt'), path.join(realpathSync(uploads), 'ok.txt'));
    } finally {
      rmSync(root, { recursive: true, force: true });
    }
  });
});

describe('환경별 변주: 웹훅 본문 접근', () => {
  const secret = 'webhook-secret';
  const now = 1_700_000_000;
  // 보낸 쪽이 서명한 원본이다. 키 사이에 공백이 두 칸 있다.
  const rawBody = '{"event":"payment.success",  "orderId":42}';
  const signature = createHmac('sha256', secret).update(`${now}.${rawBody}`).digest('hex');
  const verify = (payload: string) =>
    verifyWebhookSignature({ payload, headerSignature: signature, timestampHeader: String(now), secret, nowSeconds: now });

  it('원본 바이트로 검증하면 통과한다', () => {
    assert.equal(verify(rawBody).valid, true);
  });

  it('파싱했다가 다시 직렬화한 본문은 정상 요청도 거부한다', () => {
    const restringified = JSON.stringify(JSON.parse(rawBody));
    assert.notEqual(restringified, rawBody);
    assert.equal(verify(restringified).reason, 'SIGNATURE_MISMATCH');
  });
});
```

<details>
<summary><strong>확인 문제 (8장 1): 프록시가 `Sec-Fetch-Site`를 지우는 환경에서 `Origin` 검사는 어떤 역할을 하는가?</strong></summary>

1겹이 건너뛰어지므로 `Origin` 허용 목록 대조가 교차 출처 요청을 막는 실질적인 방어가 된다. `Origin`이 없는 요청은 `MISSING_ORIGIN`으로 거부되므로, 그런 클라이언트를 지원해야 한다면 다른 인증 수단을 따로 정해야 한다.

</details>

<details>
<summary><strong>확인 문제 (8장 2): 업로드 디렉터리 안의 심볼릭 링크는 왜 `resolveSafeStoragePath`를 통과하고, 무엇으로 막는가?</strong></summary>

`path.resolve`는 문자열의 `.`과 `..`만 접을 뿐 파일시스템을 읽지 않아, `uploads/link/secret.txt`를 안쪽 경로로 판정한다. 읽기 직전에 `fs.realpathSync`로 링크를 끝까지 따라간 경로를 만들고, 그 경로로 같은 `path.sep` 경계 검사를 한 번 더 하면 막힌다.

</details>

---

## 종합 실습: 서명된 파일 다운로드 검증기

2장부터 6장까지의 방어를 한 함수로 묶는다.

**요구사항**

1. 요청된 상대 경로 `relPath`가 `baseDir` 안쪽인지 확인한다. 널 바이트와 빈 값을 거부하고, `path.resolve`와 `path.sep` 경계 검사를 쓰며, `baseDir` 자체 접근도 거부한다.
2. 타임스탬프(`timestampHeader`)가 숫자이고 `nowSeconds` 기준 ±300초 이내인지 확인한다. 서명 대상 문자열은 `${timestamp}:${resolvedPath}`이고 `secret`으로 HMAC-SHA256 hex를 계산한다. 길이가 일치하는지 확인한 뒤 `timingSafeEqual`로 비교한다.
3. 파일 첫 바이트(`first16Bytes`)가 PNG 또는 JPEG 매직 바이트와 일치하는지 확인한다.
4. 조건을 위반하면 `INVALID_PATH`, `TIMESTAMP_OUT_OF_TOLERANCE`, `INVALID_SIGNATURE`, `INVALID_MAGIC_BYTES` 중 하나를 `reason`으로 돌려준다.

**TODO 골격**

```ts
// src/signed-download.ts (실습용 골격. 아래 모범 답안과 같은 파일이다)
import { createHmac, timingSafeEqual } from 'node:crypto';
import path from 'node:path';

export interface SignedDownloadInput {
  baseDir: string;
  relPath: string;
  timestampHeader: string;
  signatureHex: string;
  secret: string;
  first16Bytes: Uint8Array;
  nowSeconds: number;
}

export interface SignedDownloadResult {
  allowed: boolean;
  resolvedPath?: string;
  mime?: 'image/png' | 'image/jpeg';
  reason?:
    | 'INVALID_PATH'
    | 'TIMESTAMP_OUT_OF_TOLERANCE'
    | 'INVALID_SIGNATURE'
    | 'INVALID_MAGIC_BYTES';
}

export function verifySignedDownloadRequest(input: SignedDownloadInput): SignedDownloadResult {
  // 1) 널 바이트 및 path.sep 경계 검사 구현
  // 2) ±300초 타임스탬프 파싱 및 범위 검사 구현
  // 3) `${timestamp}:${resolvedPath}` HMAC-SHA256 상수 시간 비교 구현 (byteLength 선행 검사 필수)
  // 4) PNG / JPEG 매직 바이트 판정 구현
  throw new Error(`Not implemented yet for ${input.relPath}`);
}
```

<details>
<summary><strong>모범 답안과 테스트 보기</strong></summary>

```ts
// src/signed-download.ts
import { createHmac, timingSafeEqual } from 'node:crypto';
import path from 'node:path';

export interface SignedDownloadInput {
  baseDir: string;
  relPath: string;
  timestampHeader: string;
  signatureHex: string;
  secret: string;
  first16Bytes: Uint8Array;
  nowSeconds: number;
}

export interface SignedDownloadResult {
  allowed: boolean;
  resolvedPath?: string;
  mime?: 'image/png' | 'image/jpeg';
  reason?:
    | 'INVALID_PATH'
    | 'TIMESTAMP_OUT_OF_TOLERANCE'
    | 'INVALID_SIGNATURE'
    | 'INVALID_MAGIC_BYTES';
}

function detectPngOrJpeg(bytes: Uint8Array): 'image/png' | 'image/jpeg' | null {
  if (
    bytes.length >= 8 &&
    bytes[0] === 0x89 &&
    bytes[1] === 0x50 &&
    bytes[2] === 0x4e &&
    bytes[3] === 0x47 &&
    bytes[4] === 0x0d &&
    bytes[5] === 0x0a &&
    bytes[6] === 0x1a &&
    bytes[7] === 0x0a
  ) {
    return 'image/png';
  }
  if (bytes.length >= 3 && bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) {
    return 'image/jpeg';
  }
  return null;
}

export function verifySignedDownloadRequest(input: SignedDownloadInput): SignedDownloadResult {
  // 1) 경로: 널 바이트와 빈 값을 거부하고, 구분자 경계로 baseDir 안쪽인지 확인한다.
  if (
    input.baseDir.includes('\0') ||
    input.relPath.includes('\0') ||
    !input.baseDir.trim() ||
    !input.relPath.trim()
  ) {
    return { allowed: false, reason: 'INVALID_PATH' };
  }

  const resolvedBase = path.resolve(input.baseDir);
  const resolvedPath = path.resolve(resolvedBase, input.relPath);
  const baseWithSep = resolvedBase.endsWith(path.sep) ? resolvedBase : `${resolvedBase}${path.sep}`;
  if (resolvedPath === resolvedBase || !resolvedPath.startsWith(baseWithSep)) {
    return { allowed: false, reason: 'INVALID_PATH' };
  }

  // 2) 타임스탬프: 숫자만 허용하고 ±300초 안인지 본다.
  const timestampText = input.timestampHeader.trim();
  if (!/^\d{1,12}$/.test(timestampText) || Math.abs(input.nowSeconds - Number(timestampText)) > 300) {
    return { allowed: false, reason: 'TIMESTAMP_OUT_OF_TOLERANCE' };
  }

  // 3) 서명: 정규화된 resolvedPath를 쓰므로 "./2026/photo.png"와 "2026/photo.png"가 같은 서명을 쓴다.
  const cleanSig = input.signatureHex.trim().toLowerCase();
  if (!/^[0-9a-f]{64}$/.test(cleanSig)) {
    return { allowed: false, reason: 'INVALID_SIGNATURE' };
  }

  const expectedBuf = createHmac('sha256', input.secret)
    .update(`${timestampText}:${resolvedPath}`)
    .digest();
  const actualBuf = Buffer.from(cleanSig, 'hex');
  if (expectedBuf.byteLength !== actualBuf.byteLength || !timingSafeEqual(expectedBuf, actualBuf)) {
    return { allowed: false, reason: 'INVALID_SIGNATURE' };
  }

  // 4) 내용: 앞 바이트가 PNG나 JPEG 시그니처인지 확인한다.
  const mime = detectPngOrJpeg(input.first16Bytes);
  if (!mime) {
    return { allowed: false, reason: 'INVALID_MAGIC_BYTES' };
  }

  return { allowed: true, resolvedPath, mime };
}
```

```ts
// tests/signed-download.test.ts
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import path from 'node:path';
import { describe, it } from 'node:test';
import { verifySignedDownloadRequest } from '../src/signed-download.ts';

const secret = 'dl-secret';
const now = 1_700_000_100;
const targetPath = path.resolve('/srv/downloads', '2026/photo.png');
const validSig = createHmac('sha256', secret).update(`${now}:${targetPath}`).digest('hex');
const pngBytes = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

function request(overrides: Partial<Parameters<typeof verifySignedDownloadRequest>[0]> = {}) {
  return verifySignedDownloadRequest({
    baseDir: '/srv/downloads',
    relPath: '2026/photo.png',
    timestampHeader: String(now),
    signatureHex: validSig,
    secret,
    first16Bytes: pngBytes,
    nowSeconds: now + 60,
    ...overrides,
  });
}

describe('verifySignedDownloadRequest', () => {
  it('정상 요청을 허용하고, 경로 표기가 달라도 같은 서명으로 통과한다', () => {
    assert.deepEqual(request(), { allowed: true, resolvedPath: targetPath, mime: 'image/png' });
    assert.equal(request({ relPath: './2026/../2026/photo.png' }).allowed, true);
  });

  it('형제 디렉터리, 널 바이트, 기준 디렉터리 자신을 거부한다', () => {
    assert.equal(request({ relPath: '../downloads-evil/photo.png' }).reason, 'INVALID_PATH');
    assert.equal(request({ relPath: 'photo.png\0.txt' }).reason, 'INVALID_PATH');
    assert.equal(request({ relPath: '.' }).reason, 'INVALID_PATH');
  });

  it('타임스탬프 범위를 벗어나거나 숫자가 아니면 거부한다', () => {
    assert.equal(request({ nowSeconds: now + 301 }).reason, 'TIMESTAMP_OUT_OF_TOLERANCE');
    assert.equal(request({ timestampHeader: `${now}abc` }).reason, 'TIMESTAMP_OUT_OF_TOLERANCE');
  });

  it('짧거나 틀린 서명을 예외 없이 거부한다', () => {
    assert.equal(request({ signatureHex: 'deadbeef' }).reason, 'INVALID_SIGNATURE');
    const otherPathSig = createHmac('sha256', secret)
      .update(`${now}:${path.resolve('/srv/downloads', '2026/other.png')}`)
      .digest('hex');
    assert.equal(request({ signatureHex: otherPathSig }).reason, 'INVALID_SIGNATURE');
  });

  it('PNG와 JPEG가 아닌 내용을 거부한다', () => {
    const html = new Uint8Array(Buffer.from('<!DOCTYPE html>'));
    assert.equal(request({ first16Bytes: html }).reason, 'INVALID_MAGIC_BYTES');
    const jpeg = new Uint8Array([0xff, 0xd8, 0xff, 0xe0]);
    assert.equal(request({ first16Bytes: jpeg }).mime, 'image/jpeg');
  });
});
```

</details>

**채점 기준**

- `../downloads-evil/photo.png`가 `INVALID_PATH`로 차단되는가. `path.sep` 경계가 빠지면 실패한다.
- `signatureHex: 'deadbeef'`처럼 길이가 다른 서명이 들어왔을 때 `RangeError` 없이 `{ allowed: false, reason: 'INVALID_SIGNATURE' }`를 반환하는가.
- 서명 메시지에 `input.relPath` 대신 정규화된 `resolvedPath`와 타임스탬프를 결합해, 경로 표기 변조(`./2026/photo.png`와 `2026/photo.png`)와 리플레이를 함께 차단하는가.
- 시간 창, 널 바이트, 매직 바이트 위반이 각자의 사유로 돌아오는가.

---

## 면접 꼬리질문

<details>
<summary><strong>Q1. `validateSafeOutboundUrl`이 DNS 해석 IP를 모두 검사했는데도 DNS 리바인딩에 뚫릴 수 있는가?</strong></summary>

그렇다. 검증 시점에는 공개 주소를 돌려주고, 실제 연결 시점에는 공격자의 네임서버가 TTL 0으로 `127.0.0.1`이나 `169.254.169.254`를 돌려주는 틈이 있다. 이 틈을 닫으려면 사용자 지정 `http.Agent`의 `lookup` 옵션에서 검증을 통과한 IP로 소켓을 직접 연결해야 한다.

</details>

<details>
<summary><strong>Q2. `resolveSafeStoragePath`에서 `path.resolve`와 `path.sep` 경계를 지켰는데 저장소 안의 심볼릭 링크는 안전한가?</strong></summary>

안전하지 않다. `path.resolve`는 문자열의 `.`과 `..`만 접을 뿐 링크를 따라가지 않아, `/srv/uploads/link`가 `/etc`를 가리켜도 안쪽 경로로 통과시킨다. 읽기와 쓰기 직전에 `fs.realpathSync`로 링크를 끝까지 따라간 뒤 같은 `baseWithSep` 경계 검사를 한 번 더 한다.

</details>

<details>
<summary><strong>Q3. `crypto.timingSafeEqual`을 쓰는데 왜 `byteLength`를 먼저 비교해야 하는가?</strong></summary>

길이가 다르면 `timingSafeEqual`은 `false`가 아니라 `RangeError`를 던지므로, 클라이언트가 보낸 짧은 문자열 하나로 `500`을 유발할 수 있다. 기대하는 HMAC 다이제스트의 길이(SHA-256 hex는 64바이트, raw는 32바이트)는 비밀이 아니라 공개 규격이라, 길이를 먼저 비교해도 서명 값에 대한 타이밍 정보는 새지 않는다.

</details>

<details>
<summary><strong>Q4. `Sec-Fetch-Site: same-origin`만 믿으면 안 되는 이유와, 세션 바인딩 HMAC CSRF 토큰의 잔여 한계는 무엇인가?</strong></summary>

구형 브라우저, 일부 웹뷰, 일부 프록시는 이 헤더를 보내지 않거나 지우므로, 없을 때 `Origin` 대조를 생략하면 교차 출처 요청이 통과한다. 상태 없는 `sessionId:nonce` HMAC 토큰은 같은 세션 안에서 여러 번 쓸 수 있으므로, 민감한 거래에서는 소비한 nonce를 공용 스토어에 기록해야 한다.

</details>

<details>
<summary><strong>Q5. 웹훅에 ±300초 윈도우를 두면 리플레이가 막히는가?</strong></summary>

창 밖의 재전송만 막힌다. 창 안에서는 같은 요청이 몇 번이든 통과하므로, 웹훅 이벤트 ID를 기록해 이미 처리한 이벤트를 거르는 멱등 처리가 따로 필요하다.

</details>

<details>
<summary><strong>Q6. 변이 게이트에서 `survived`가 0이 아닐 때 어떻게 대응하는가?</strong></summary>

살아남은 변이가 지운 방어 조건을 확인하고, 그 조건을 건드리는 우회 입력을 테스트와 불변 조건에 추가한다. 추가한 뒤 변이가 `killed`로 바뀌는지, 실제 구현은 여전히 통과하는지를 함께 확인한다.

</details>

---

## 선택 치트시트

| 상황 | 선택 | 위치 |
| :--- | :--- | :--- |
| 신뢰 경계 검증의 단계 순서를 설명한다 | `runTrustBoundaryPrototype`의 네 단계 | 1.4 |
| 사용자 입력 URL로 서버가 요청을 보낸다(웹훅 등록, 링크 미리보기) | `validateSafeOutboundUrl`에 `resolveHostIps`, `fetchRedirectTarget`(`probeRedirect`), `maxRedirects`를 넘긴다 | 2.3 |
| 사용자 입력 파일명으로 업로드 디렉터리의 파일을 읽거나 쓴다 | `resolveSafeStoragePath` | 3.2 |
| 업로드 디렉터리에 심볼릭 링크가 있을 수 있다 | `resolveSafeRealPath`로 `realpath` 재검사 | 8.2 |
| Windows 서버에서 경로를 검사한다 | `resolveInsideWith(path.win32, ...)`로 구분자 규칙 확인 | 8.2 |
| 쿠키 세션에서 상태 변경 API(`POST`·`PUT`·`PATCH`·`DELETE`)를 보호한다 | `issueCsrfToken`과 `verifyCsrfRequest` | 4.2 |
| 프리사인드 업로드가 끝난 뒤 내용을 검증한다 | `detectImageMimeFromMagicBytes`와 `verifyPresignedUploadObject` | 5.1 |
| 정적 HTML에서 `'unsafe-inline'`을 없앤다 | `extractInlineScriptCspHashes` (신뢰 빌드 산출물에만) | 5.2 |
| 소셜 로그인 콜백에서 토큰 노출을 줄인다 | `OneTimeOAuthCodeStore` (서버가 여럿이면 공용 스토어의 `GETDEL`) | 5.3, 8.1 |
| 결제나 이벤트 웹훅을 받는다 | `verifyWebhookSignature` (원본 바이트 보존, 이벤트 ID 중복 제거는 따로) | 6.2, 8.1 |
| 방어 조건 삭제 회귀를 CI에서 잡는다 | `runMutationGate` | 7.2 |
| 서명된 링크로 파일을 내려 준다 | `verifySignedDownloadRequest` | 종합 실습 |
