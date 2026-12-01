# TypeScript (NestJS) — RESTful API 설계, 런타임 입력 검증 및 표준 에러 규격화

> **기준 환경**: TypeScript 5.7+ · Node.js 22.15+ (`node:sqlite`) · NestJS 11 · class-validator · Zod 4 · Vitest 3
> **선행 원리 노트**: [nodejs-nestjs.md](../../web/nodejs-nestjs.md#nestjs-ioc-di-architecture) (구획 5–6) · [validation](../../web/nodejs-nestjs.md#validation-pipe-prototype-pollution-ssrf)

## 이 문서의 목적

**외부에서 들어온 데이터를 믿지 않는 API를 직접 만들고, 각 방어가 어떤 장애를 막는지 설명할 수 있게 되는 것이 목적이다.** 상품 API(class-validator, SQLite), 게시글 API(Zod, 전역 에러 필터), 외부 LLM 보고서 생성 서비스 세 가지를 만들며 같은 검증 원칙을 세 환경에서 비교한다.

| 용도 | 읽는 방법 |
| :--- | :--- |
| 기본기 학습 | 0장부터 순서대로 읽고, 코드를 파일로 옮겨 테스트를 돌린다. |
| 라이브 코딩·면접 대비 | 각 장의 한 줄 요약, 오답 해부, 확인 문제를 읽고 1장 원형과 종합 실습을 직접 다시 구현한다. |
| 실무 참고 | [선택 치트시트](#선택-치트시트)에서 상황을 찾아 해당 절로 이동한다. |

**대상 독자**: 프로그래밍 경험은 있지만 TypeScript 백엔드나 NestJS가 처음이거나 잊은 사람. 이미 아는 장은 건너뛰어도 된다. 1장은 프레임워크 없이 읽을 수 있다.

### 채용 공고의 문구가 실제로 묻는 것

- `"RESTful API 설계 및 비즈니스 로직 구현"`
- `"런타임 입력 검증(DTO) 및 표준 에러 응답 규격화"`

이 문구는 정상 요청을 처리하는 핸들러 몇 개를 쓰라는 뜻이 아니다. 신뢰 경계 직후에 다음 네 가지 방어를 코드로 강제할 수 있는지를 묻는다.

1. **런타임 스키마 화이트리스트**: `ValidationPipe`나 Zod 스키마가 선언하지 않은 속성(`id`, `deletedAt`, `authorId`)과 공백뿐인 문자열을 입구에서 `400 Bad Request`로 거절한다.
2. **`PATCH`의 세 상태 분리**: 생략(`undefined`), 비우기 시도(`null`), 유효한 값을 구분한다. 생략한 필드가 지워지거나 `null`이 DB의 `NOT NULL` 오류(`500`)로 번지는 일을 막는다.
3. **도메인 상태와 HTTP 의미의 일관된 대응**: 유니크 제약 위반은 `409 Conflict`, 소프트 삭제된 행은 `404 Not Found`, 빈 쿼리 문자열과 허용하지 않은 정렬 키는 `400`이다.
4. **하나의 에러 형식과 경계 보정**: 어느 단계에서 예외가 나도 RFC 9457 `application/problem+json`으로 응답한다. 외부 LLM 응답과 페이지네이션 입력도 런타임에 검증하거나 보정한다.

## 목차

- [0장. 시작하기](#0장-시작하기)
- [1장. 원형: 프레임워크 없이 검증하기](#1장-원형-프레임워크-없이-검증하기)
- [2장. NestJS 상품 API: DTO 검증과 SQLite 영속 계층](#2장-nestjs-상품-api-dto-검증과-sqlite-영속-계층)
- [3장. 전역 생명주기와 Problem Details 에러 계약](#3장-전역-생명주기와-problem-details-에러-계약)
- [4장. 외부 LLM 응답과 페이지네이션 경계](#4장-외부-llm-응답과-페이지네이션-경계)
- [5장. 환경별 변주: 같은 검증 원칙, 다른 환경](#5장-환경별-변주-같은-검증-원칙-다른-환경)
- [종합 실습: `MiniProductStore`](#종합-실습-miniproductstore)
- [면접 꼬리질문](#면접-꼬리질문)
- [선택 치트시트](#선택-치트시트)

---

<a id="ch0-getting-started"></a>
## 0장. 시작하기

### 0.1 설정 파일, 검증 명령, 도구가 해 주지 않는 것

```bash
npx @nestjs/cli@11 new nest-validation-lab --package-manager npm --skip-git
cd nest-validation-lab
```

이 문서의 코드는 다음 구조로 놓는다.

```text
nest-validation-lab/
├── package.json
├── tsconfig.json
├── src/
│   ├── sqlite.ts
│   ├── prototype/
│   │   ├── patch.ts
│   │   └── mini-store.ts
│   ├── products/
│   │   ├── products.constants.ts
│   │   ├── products.dto.ts
│   │   ├── products.controller.ts
│   │   ├── products.service.ts
│   │   └── products.module.ts
│   ├── lifecycle/
│   │   ├── types.ts
│   │   ├── store.ts
│   │   ├── validation.ts
│   │   ├── auth.ts
│   │   └── lifecycle.ts
│   └── reports/
│       └── report.service.ts
└── test/
    ├── products.test.ts
    ├── lifecycle.test.ts
    └── reports.test.ts
```

`package.json` (JSON은 주석을 쓸 수 없어 파일 이름을 블록 밖에 적는다.)

```json
{
  "name": "nest-validation-lab",
  "private": true,
  "engines": { "node": ">=22.15" },
  "scripts": {
    "typecheck": "tsc --noEmit",
    "test": "vitest run"
  },
  "dependencies": {
    "@nestjs/common": "^11.0.0",
    "@nestjs/core": "^11.0.0",
    "@nestjs/jwt": "^11.0.0",
    "@nestjs/platform-express": "^11.0.0",
    "class-transformer": "^0.5.1",
    "class-validator": "^0.14.1",
    "reflect-metadata": "^0.2.2",
    "rxjs": "^7.8.1",
    "zod": "^4.0.0"
  },
  "devDependencies": {
    "@nestjs/testing": "^11.0.0",
    "@types/express": "^5.0.0",
    "@types/node": "^22.15.0",
    "@types/supertest": "^6.0.0",
    "supertest": "^7.0.0",
    "typescript": "~5.7.0",
    "vitest": "^3.0.0"
  }
}
```

`tsconfig.json`

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022"],
    "module": "ESNext",
    "moduleResolution": "Bundler",
    "types": ["node"],
    "strict": true,
    "experimentalDecorators": true,
    "emitDecoratorMetadata": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "noEmit": true
  },
  "include": ["src", "test"]
}
```

검증 명령은 두 개로 나눈다. Vitest는 타입을 검사하지 않고 변환만 하므로 `tsc`가 따로 필요하다.

```bash
npm install
npm run typecheck
npm test
```

도구가 해 주지 않는 것은 다음과 같다.

- **TypeScript 타입은 실행 전에 지워진다.** `body as CreateProductDto`는 아무것도 검사하지 않는다. 네트워크에서 온 `req.body`, `req.query`, 외부 LLM의 JSON 응답은 런타임에 모두 `unknown`이다.
- **Vitest가 쓰는 `esbuild`는 `emitDecoratorMetadata`를 지원하지 않는다.** `tsconfig.json`에 옵션을 켜도 `design:paramtypes`가 만들어지지 않는다. 그래서 이 문서는 모든 생성자 주입에 `@Inject(...)`를 쓰고, `ValidationPipe`에는 `expectedType`을 직접 넘긴다. 이렇게 하면 `tsc`로 빌드한 코드와 Vitest로 돌리는 코드가 같게 동작한다. SWC 플러그인으로 메타데이터를 만드는 방법도 대안이다.
- **`node:sqlite`는 동기 API다.** 오래 걸리는 쿼리는 이벤트 루프를 막는다. Node.js 버전에 따라 실험 기능 경고가 출력될 수 있다.
- Vite 계열 변환기가 `node:sqlite`를 내장 모듈로 인식하지 못하는 경우가 있다. 이를 피하려고 한 파일에서만 `process.getBuiltinModule`로 불러온다.

```ts
// src/sqlite.ts
const sqlite = process.getBuiltinModule('node:sqlite') as typeof import('node:sqlite');

export const DatabaseSync = sqlite.DatabaseSync;
export type DatabaseSyncInstance = InstanceType<typeof sqlite.DatabaseSync>;
```

### 0.2 용어

| 용어 | 뜻 |
| :--- | :--- |
| 신뢰 경계(Trust Boundary) | 외부 데이터(HTTP 본문·쿼리·헤더, 외부 API·LLM 응답)가 내부 로직과 SQL로 들어가기 전에 검증을 통과해야 하는 지점 |
| DTO | 요청·응답 데이터의 모양을 정의한 객체나 클래스 |
| 대량 할당(Mass Assignment) | 요청 본문의 키를 거르지 않고 객체나 SQL `UPDATE`에 바인딩해, 클라이언트가 `id`, `role`, `deletedAt` 같은 내부 필드를 덮어쓰게 되는 취약점 |
| 소프트 삭제(Soft Delete) | 행을 지우지 않고 `deleted_at`에 시각을 기록한다. 조회·수정·재고 변경에서는 `deleted_at IS NULL` 조건으로 없는 것처럼 취급한다. |
| 인증 / 인가 | 누구인지 확인한다(실패 `401`) / 해도 되는지 확인한다(실패 `403`) |
| Problem Details | RFC 9457이 정의한 HTTP 에러 응답 형식. 미디어 타입은 `application/problem+json`이다. |
| 의존성 주입(DI) | 객체가 필요한 부품을 직접 만들지 않고 프레임워크에서 받는 방식 |

| 상태 코드 | 이 문서에서의 의미 |
| :--- | :--- |
| `200` `201` `204` | 성공 / 생성 / 본문 없는 성공 |
| `400` | 입력 형식이나 값이 잘못됨 |
| `401` `403` | 인증 실패 / 권한 없음 |
| `404` | 대상이 없거나 소프트 삭제됨 |
| `409` | 현재 상태와 충돌(중복 SKU, 재고 부족) |
| `500` | 예상하지 못한 서버 오류 |

---

<a id="ch1-frameworkless-validation"></a>
## 1장. 원형: 프레임워크 없이 검증하기

> **한 줄 요약**: 입력 검증, 대상 확인, 충돌 확인, 병합, 에러 직렬화의 순서를 순수 TypeScript로 먼저 본다.

프레임워크의 데코레이터와 필터가 하는 일을 함수 세 개로 풀어 쓴 것이다. 이후 장은 이 세 단계를 NestJS 장치로 옮긴 것이다.

```ts
// src/prototype/patch.ts
export type ValidationIssue = { field: string; message: string };

export class DomainHttpError extends Error {
  constructor(
    public readonly status: 400 | 404 | 409,
    public readonly title: string,
    detail: string,
    public readonly errors?: ValidationIssue[],
  ) {
    super(detail);
  }
}

export interface PrototypeProduct {
  id: number;
  sku: string;
  name: string;
  price: number;
  deletedAt: string | null;
}

type PatchPayload = Partial<Pick<PrototypeProduct, 'sku' | 'name' | 'price'>>;

const ALLOWED_PATCH_KEYS = new Set(['sku', 'name', 'price']);

// Step ① 화이트리스트 검사와 PATCH 3상태(미전달 undefined / 명시적 null / 유효값) 검증
export function parsePatchPayload(rawBody: unknown): PatchPayload {
  if (typeof rawBody !== 'object' || rawBody === null || Array.isArray(rawBody)) {
    throw new DomainHttpError(400, 'Bad Request', 'Request body must be a JSON object');
  }
  const issues: ValidationIssue[] = [];
  const parsed: PatchPayload = {};

  for (const [key, value] of Object.entries(rawBody)) {
    if (!ALLOWED_PATCH_KEYS.has(key)) {
      issues.push({ field: key, message: `property ${key} should not exist` });
      continue;
    }
    if (value === undefined) continue;
    if (value === null) {
      issues.push({ field: key, message: `${key} must not be null` });
      continue;
    }
    if ((key === 'sku' || key === 'name') && (typeof value !== 'string' || value.trim() === '')) {
      issues.push({ field: key, message: `${key} must be a non-empty string` });
      continue;
    }
    if (key === 'price' && (typeof value !== 'number' || !Number.isInteger(value) || value <= 0)) {
      issues.push({ field: key, message: 'price must be a positive integer' });
      continue;
    }
    if (key === 'sku') parsed.sku = (value as string).trim();
    if (key === 'name') parsed.name = (value as string).trim();
    if (key === 'price') parsed.price = value as number;
  }

  if (issues.length > 0) {
    throw new DomainHttpError(400, 'Bad Request', 'Validation failed', issues);
  }
  return parsed;
}

// Step ② 도메인 상태(소프트 삭제 404, 대소문자 무시 SKU 중복 409)를 확인한 뒤 선택 병합
export function applyPatchPrototype(
  store: Map<number, PrototypeProduct>,
  id: number,
  rawBody: unknown,
): PrototypeProduct {
  const patch = parsePatchPayload(rawBody);
  const existing = store.get(id);
  if (!existing || existing.deletedAt !== null) {
    throw new DomainHttpError(404, 'Not Found', `Product ${id} not found`);
  }
  if (patch.sku !== undefined) {
    const target = patch.sku.toLowerCase();
    const dup = [...store.values()].some(
      (item) => item.id !== id && item.sku.toLowerCase() === target,
    );
    if (dup) {
      throw new DomainHttpError(409, 'Conflict', `Product with SKU '${patch.sku}' already exists`);
    }
  }
  const next: PrototypeProduct = { ...existing, ...patch };
  store.set(id, next);
  return next;
}

// Step ③ 실패를 ProblemDetails 형태({ type, title, status, detail, instance, requestId, errors? })로 직렬화
export function serializeProblem(err: unknown, instance: string, requestId: string) {
  if (err instanceof DomainHttpError) {
    return {
      status: err.status,
      contentType: 'application/problem+json',
      body: {
        type: `https://httpstatuses.io/${err.status}`,
        title: err.title,
        status: err.status,
        detail: err.message,
        instance,
        requestId,
        ...(err.errors ? { errors: err.errors } : {}),
      },
    };
  }
  // 예상하지 못한 오류의 message는 SQL이나 경로를 담을 수 있으므로 응답에 쓰지 않는다.
  return {
    status: 500,
    contentType: 'application/problem+json',
    body: {
      type: 'https://httpstatuses.io/500',
      title: 'Internal Server Error',
      status: 500,
      detail: 'An unexpected server error occurred',
      instance,
      requestId,
    },
  };
}
```

이후 2장부터 4장까지 쓰는 **추적 기준선**을 고정한다. 저장소에는 다음 상품이 있다고 가정한다.

- 상품 `#1`: `{ id: 1, sku: 'SKU-001', name: '무선 마우스', category: 'electronics', price: 25000, stock: 10, deletedAt: null }`
- 상품 `#4`: `{ id: 4, sku: 'SKU-004', name: '머그컵', category: 'kitchen', price: 12000, stock: 20, deletedAt: '2026-10-10T00:00:00.000Z' }` (소프트 삭제된 상태)

**추적**: 이 기준선에 네 가지 요청이 차례로 들어온다.

| 요청 | 결과 | 이유 |
| :--- | :--- | :--- |
| `PATCH /products/1` `{ "price": 23000 }` | 성공 | `price`만 추출되므로 `name`과 `stock`은 그대로이고 가격만 `23000`이 된다. |
| `PATCH /products/1` `{ "id": 999, "name": null, "deletedAt": "2026-01-01" }` | `400` | 허용되지 않은 키 두 개와 `null`이 함께 걸려 저장소에 닿기 전에 막힌다. |
| `PATCH /products/1` `{ "sku": "sku-004" }` | `409` | 소문자로 맞춰 비교하면 `#4`의 `SKU-004`와 같다. 삭제된 상품의 SKU도 재사용하지 않는 정책이다. |
| `GET /products?minPrice=` | `400` | 빈 문자열을 `Number("")`로 바꾸면 `0`이 되므로 숫자로 바꾸기 전에 막아야 한다. |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 허용 키 집합(`ALLOWED_PATCH_KEYS`) | `id`, `deletedAt` 같은 내부 필드를 클라이언트가 덮어쓴다. |
| `undefined`는 건너뛰고 `null`은 거절 | 생략한 필드가 지워지거나 `null`이 저장된다. |
| 검증을 존재 확인보다 먼저 실행 | 삭제된 행에 잘못된 본문을 보내면 입력 오류 대신 `404`가 나와 오류 원인이 가려진다. |
| 알 수 없는 오류는 고정 문구로 응답 | 내부 메시지가 클라이언트에 노출된다. |

> **참고**: `{ ...existing, ...patch }`가 안전한 이유는 `parsePatchPayload`가 `undefined` 값을 `parsed`에 넣지 않기 때문이다. 검증 단계가 없는 전개는 2장 오답 해부에서 다룬다.

<details>
<summary><strong>확인 문제</strong></summary>

1. `PATCH /products/4` `{ "price": 1000 }`은 어떤 상태 코드를 받는가?
2. `parsePatchPayload`에서 `key === 'price'` 검사 대신 `typeof value === 'number'`만 쓰면 `{ "price": 1.5 }`는 어떻게 되는가?

**해답**

1. `404`다. `#4`는 `deletedAt`이 `null`이 아니므로 `applyPatchPrototype`이 대상 없음으로 처리한다. 본문 검증은 통과한다.
2. 통과해 저장된다. `Number.isInteger`와 `value <= 0` 검사가 정수 가격 규칙을 지킨다.

</details>

---

<a id="ch2-nestjs-product-api-dto-sqlite"></a>
## 2장. NestJS 상품 API: DTO 검증과 SQLite 영속 계층

> **한 줄 요약**: 파이프가 입구에서 막고, 서비스와 DB가 한 번 더 지킨다.

이 장은 `class-validator` 데코레이터로 라우트 입구를 막고, `node:sqlite`로 영속 저장소를 구현한 상품 API를 만든다.

| 메서드와 경로 | 성공 | 주요 실패 |
| :--- | :--- | :--- |
| `GET /products` | `200` | `400` |
| `GET /products/:id` | `200` | `404` |
| `POST /products` | `201` | `400` `409` |
| `PATCH /products/:id` | `200` | `400` `404` `409` |
| `PATCH /products/:id/stock` | `200` | `400` `404` `409` |
| `DELETE /products/:id` | `204` | `404` |

### 2.1 DTO: `PATCH`의 세 상태

| 본문 | 의미 | 처리 |
| :--- | :--- | :--- |
| `name` 키가 없음 | 이름은 그대로 | 검증을 건너뜀 |
| `"name": null` | 이름을 비우려는 시도 | 필수 값이므로 `400` |
| `"name": "새 이름"` | 변경 | 검증 뒤 반영 |

`class-validator`의 `@IsOptional()`은 `undefined`뿐 아니라 `null`도 검증을 건너뛴다. 그래서 `undefined`만 건너뛰는 `@ValidateIf((_, v) => v !== undefined)`를 쓴다.

```ts
// src/products/products.dto.ts
import { Transform } from 'class-transformer';
import {
  IsInt,
  IsNotEmpty,
  IsPositive,
  IsString,
  Min,
  NotEquals,
  ValidateIf,
} from 'class-validator';

export type ProductSortOption = 'price' | '-price' | '-createdAt';

export interface ListProductsQueryDto {
  keyword?: string;
  category?: string;
  minPrice?: number;
  maxPrice?: number;
  sort?: ProductSortOption;
}

export interface SolutionProduct {
  id: number;
  sku: string;
  name: string;
  category: string;
  price: number;
  stock: number;
  createdAt: string;
  deletedAt?: string;
}

const trimIfString = ({ value }: { value: unknown }): unknown =>
  typeof value === 'string' ? value.trim() : value;

// 지우면: @IsOptional처럼 null까지 건너뛰어 PATCH 본문의 null이 검증을 통과한다.
const isDefined = (_object: unknown, value: unknown): boolean => value !== undefined;

export class CreateProductDto {
  @Transform(trimIfString)
  @IsString()
  @IsNotEmpty()
  sku!: string;

  @Transform(trimIfString)
  @IsString()
  @IsNotEmpty()
  name!: string;

  @Transform(trimIfString)
  @IsString()
  @IsNotEmpty()
  category!: string;

  @IsInt()
  @IsPositive()
  price!: number;

  @IsInt()
  @Min(0)
  stock!: number;
}

export class UpdateProductDto {
  @ValidateIf(isDefined)
  @Transform(trimIfString)
  @IsString()
  @IsNotEmpty()
  sku?: string;

  @ValidateIf(isDefined)
  @Transform(trimIfString)
  @IsString()
  @IsNotEmpty()
  name?: string;

  @ValidateIf(isDefined)
  @Transform(trimIfString)
  @IsString()
  @IsNotEmpty()
  category?: string;

  @ValidateIf(isDefined)
  @IsInt()
  @IsPositive()
  price?: number;

  @ValidateIf(isDefined)
  @IsInt()
  @Min(0)
  stock?: number;
}

export class AdjustStockDto {
  @IsInt()
  @NotEquals(0)
  delta!: number;
}
```

`PATCH /products/1` `{ "name": null, "price": 23000 }`이 들어오면 `class-transformer`가 DTO 인스턴스를 만든 뒤 `class-validator`가 필드마다 `isDefined`를 평가한다. 생략된 `sku`는 값이 `undefined`이므로 `false`가 되어 검증을 건너뛴다. `name`은 값이 `null`이므로 `true`가 되어 `@IsString()`에서 실패하고 `400`으로 끝난다. `{ "name": "   " }`는 `@Transform(trimIfString)`이 먼저 `""`로 만들고 `@IsNotEmpty()`가 거절한다.

### 2.2 Controller: 쿼리 파싱과 파이프 배선

쿼리 값은 문자열이다. `Number('')`는 `0`이므로 숫자로 바꾸기 전에 빈 문자열을 먼저 거절해야 한다.

```ts
// src/products/products.constants.ts
export const PRODUCTS_DB_PATH = Symbol('PRODUCTS_DB_PATH');
```

```ts
// src/products/products.controller.ts
import {
  BadRequestException,
  Body,
  Controller,
  Delete,
  Get,
  HttpCode,
  HttpStatus,
  Inject,
  Param,
  ParseIntPipe,
  Patch,
  Post,
  Query,
  Type,
  ValidationPipe,
} from '@nestjs/common';
import {
  AdjustStockDto,
  CreateProductDto,
  ProductSortOption,
  SolutionProduct,
  UpdateProductDto,
} from './products.dto';
import { SolutionProductsService } from './products.service';

const ALLOWED_SORTS = new Set<string>(['price', '-price', '-createdAt']);

// Vitest(esbuild)는 design:paramtypes를 방출하지 않으므로 expectedType으로 DTO 클래스를 직접 알려 준다.
const createDtoPipe = (expectedType: Type<unknown>): ValidationPipe =>
  new ValidationPipe({
    expectedType,
    whitelist: true,
    forbidNonWhitelisted: true,
    transform: true,
  });

@Controller('products')
export class SolutionProductsController {
  constructor(
    @Inject(SolutionProductsService)
    private readonly productsService: SolutionProductsService,
  ) {}

  private parseOptionalNonEmptyString(raw: unknown, field: string): string | undefined {
    if (raw === undefined) {
      return undefined;
    }
    if (typeof raw !== 'string' || raw.trim() === '') {
      throw new BadRequestException(`${field} must not be empty`);
    }
    return raw.trim();
  }

  private parseOptionalNonNegativeInt(raw: unknown, field: string): number | undefined {
    if (raw === undefined) {
      return undefined;
    }
    // 지우면: '?minPrice='처럼 빈 문자열이 Number('') === 0으로 조용히 통과한다.
    if (typeof raw !== 'string' || raw.trim() === '') {
      throw new BadRequestException(`${field} must be a valid non-negative integer`);
    }
    const parsed = Number(raw);
    if (!Number.isInteger(parsed) || parsed < 0) {
      throw new BadRequestException(`${field} must be a valid non-negative integer`);
    }
    return parsed;
  }

  private parseOptionalSort(raw: unknown): ProductSortOption | undefined {
    if (raw === undefined) {
      return undefined;
    }
    if (typeof raw !== 'string' || !ALLOWED_SORTS.has(raw)) {
      throw new BadRequestException('sort must be one of: price, -price, -createdAt');
    }
    return raw as ProductSortOption;
  }

  @Get()
  findAll(
    @Query('keyword') keywordRaw?: string,
    @Query('category') categoryRaw?: string,
    @Query('minPrice') minPriceRaw?: string,
    @Query('maxPrice') maxPriceRaw?: string,
    @Query('sort') sortRaw?: string,
  ): SolutionProduct[] {
    const keyword = this.parseOptionalNonEmptyString(keywordRaw, 'keyword');
    const category = this.parseOptionalNonEmptyString(categoryRaw, 'category');
    const minPrice = this.parseOptionalNonNegativeInt(minPriceRaw, 'minPrice');
    const maxPrice = this.parseOptionalNonNegativeInt(maxPriceRaw, 'maxPrice');
    const sort = this.parseOptionalSort(sortRaw);

    return this.productsService.findAll({ keyword, category, minPrice, maxPrice, sort });
  }

  @Get(':id')
  findOne(@Param('id', ParseIntPipe) id: number): SolutionProduct {
    return this.productsService.findOne(id);
  }

  @Post()
  @HttpCode(HttpStatus.CREATED)
  create(@Body(createDtoPipe(CreateProductDto)) dto: CreateProductDto): SolutionProduct {
    return this.productsService.create(dto);
  }

  // ':id'는 경로의 한 구간만 받으므로 ':id/stock'과 순서와 무관하게 구분된다.
  // 구체적인 경로를 먼저 두는 것은 같은 구간 수의 고정 경로(예: 'summary')와 충돌하지 않게 하는 습관이다.
  @Patch(':id/stock')
  adjustStock(
    @Param('id', ParseIntPipe) id: number,
    @Body(createDtoPipe(AdjustStockDto)) dto: AdjustStockDto,
  ): SolutionProduct {
    return this.productsService.adjustStock(id, dto.delta);
  }

  @Patch(':id')
  update(
    @Param('id', ParseIntPipe) id: number,
    @Body(createDtoPipe(UpdateProductDto)) dto: UpdateProductDto,
  ): SolutionProduct {
    return this.productsService.update(id, dto);
  }

  @Delete(':id')
  @HttpCode(HttpStatus.NO_CONTENT)
  remove(@Param('id', ParseIntPipe) id: number): void {
    this.productsService.remove(id);
  }
}
```

`createDtoPipe`가 필요한 이유는 두 가지다. 첫째, 전역에 `new ValidationPipe({ whitelist: true })`만 등록하면 Vitest 환경에서 `metatype`이 `Object`로 떨어져 DTO 검증이 통째로 건너뛰어진다. 둘째, `@Inject(SolutionProductsService)`도 같은 이유로 생성자 파라미터에 명시했다.

### 2.3 Service: SQL과 상태 코드

서비스는 인메모리 저장소 대신 `node:sqlite`를 쓰며, SQL 인젝션 방지와 조건부 원자 갱신을 함께 고정한다.

```ts
// src/products/products.service.ts
import {
  BadRequestException,
  ConflictException,
  Inject,
  Injectable,
  NotFoundException,
  OnModuleDestroy,
  Optional,
} from '@nestjs/common';
import { DatabaseSync, type DatabaseSyncInstance } from '../sqlite';
import { PRODUCTS_DB_PATH } from './products.constants';
import {
  CreateProductDto,
  ListProductsQueryDto,
  ProductSortOption,
  SolutionProduct,
  UpdateProductDto,
} from './products.dto';

interface ProductRow {
  id: number;
  sku: string;
  name: string;
  category: string;
  price: number;
  stock: number;
  created_at: string;
  deleted_at: string | null;
}

// 추적 기준선과 같은 초기 데이터. #4는 소프트 삭제된 상태로 시작한다.
const SEED = [
  { id: 1, name: '무선 마우스', category: 'electronics', price: 25000, stock: 10, createdAt: '2026-01-01T00:00:00.000Z', deletedAt: null },
  { id: 2, name: '기계식 키보드', category: 'electronics', price: 89000, stock: 5, createdAt: '2026-01-02T00:00:00.000Z', deletedAt: null },
  { id: 3, name: '노트', category: 'stationery', price: 3000, stock: 100, createdAt: '2026-01-03T00:00:00.000Z', deletedAt: null },
  { id: 4, name: '머그컵', category: 'kitchen', price: 12000, stock: 20, createdAt: '2026-01-04T00:00:00.000Z', deletedAt: '2026-10-10T00:00:00.000Z' },
];

@Injectable()
export class SolutionProductsService implements OnModuleDestroy {
  // 허용된 정렬 키만 정적 SQL ORDER BY 절에 매핑한다. ORDER BY에는 파라미터 바인딩을 쓸 수 없기 때문이다.
  private static readonly SORT_ORDER_BY: Record<ProductSortOption, string> = {
    price: 'price ASC, id ASC',
    '-price': 'price DESC, id ASC',
    '-createdAt': 'created_at DESC, id ASC',
  };

  private static readonly UPDATABLE_COLUMNS: Record<keyof UpdateProductDto, string> = {
    sku: 'sku',
    name: 'name',
    category: 'category',
    price: 'price',
    stock: 'stock',
  };

  private readonly db: DatabaseSyncInstance;

  constructor(@Optional() @Inject(PRODUCTS_DB_PATH) dbPath?: string) {
    const resolvedPath = dbPath ?? process.env.PRODUCTS_DB_PATH ?? ':memory:';
    this.db = new DatabaseSync(resolvedPath);
    this.initSchemaAndSeed();
  }

  onModuleDestroy(): void {
    if (this.db.isOpen) {
      this.db.close();
    }
  }

  private initSchemaAndSeed(): void {
    this.db.exec('PRAGMA busy_timeout = 5000;');
    this.db.exec('PRAGMA journal_mode = WAL;');
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sku TEXT NOT NULL UNIQUE COLLATE NOCASE,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        price INTEGER NOT NULL CHECK (price >= 0),
        stock INTEGER NOT NULL CHECK (stock >= 0),
        created_at TEXT NOT NULL,
        deleted_at TEXT
      );
    `);

    const countRow = this.db
      .prepare('SELECT COUNT(*) AS count FROM products')
      .get() as { count: number } | undefined;

    if (!countRow || countRow.count === 0) {
      const insertSeed = this.db.prepare(
        'INSERT INTO products (id, sku, name, category, price, stock, created_at, deleted_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
      );
      this.db.exec('BEGIN');
      try {
        for (const item of SEED) {
          insertSeed.run(
            item.id,
            `SKU-${String(item.id).padStart(3, '0')}`,
            item.name,
            item.category,
            item.price,
            item.stock,
            item.createdAt,
            item.deletedAt,
          );
        }
        this.db.exec('COMMIT');
      } catch (err) {
        this.db.exec('ROLLBACK');
        throw err;
      }
    }
  }

  private mapRow(row: ProductRow): SolutionProduct {
    const product: SolutionProduct = {
      id: Number(row.id),
      sku: row.sku,
      name: row.name,
      category: row.category,
      price: Number(row.price),
      stock: Number(row.stock),
      createdAt: row.created_at,
    };
    if (row.deleted_at !== null) {
      product.deletedAt = row.deleted_at;
    }
    return product;
  }

  private isUniqueConstraintError(err: unknown): boolean {
    if (!(err instanceof Error)) {
      return false;
    }
    const sqliteErr = err as Error & { code?: string; errcode?: number };
    return (
      sqliteErr.code === 'ERR_SQLITE_ERROR' &&
      (sqliteErr.errcode === 2067 || sqliteErr.message.includes('UNIQUE constraint failed'))
    );
  }

  findAll(query: ListProductsQueryDto = {}): SolutionProduct[] {
    const { keyword, category, minPrice, maxPrice, sort } = query;

    if (minPrice !== undefined && maxPrice !== undefined && minPrice > maxPrice) {
      throw new BadRequestException('minPrice must not be greater than maxPrice');
    }
    // 'toString'처럼 상속받은 이름이 통과하지 않도록 in 대신 Object.hasOwn을 쓴다.
    if (sort !== undefined && !Object.hasOwn(SolutionProductsService.SORT_ORDER_BY, sort)) {
      throw new BadRequestException('sort must be one of: price, -price, -createdAt');
    }

    const conditions: string[] = ['deleted_at IS NULL'];
    const params: Array<string | number> = [];

    if (keyword !== undefined) {
      const escaped = keyword.replace(/[\\%_]/g, '\\$&');
      const pattern = `%${escaped}%`;
      conditions.push("(name LIKE ? ESCAPE '\\' OR sku LIKE ? ESCAPE '\\')");
      params.push(pattern, pattern);
    }
    if (category !== undefined) {
      conditions.push('category = ?');
      params.push(category);
    }
    if (minPrice !== undefined) {
      conditions.push('price >= ?');
      params.push(minPrice);
    }
    if (maxPrice !== undefined) {
      conditions.push('price <= ?');
      params.push(maxPrice);
    }

    const orderBy = sort ? SolutionProductsService.SORT_ORDER_BY[sort] : 'id ASC';
    const sql = `SELECT * FROM products WHERE ${conditions.join(' AND ')} ORDER BY ${orderBy}`;
    const rows = this.db.prepare(sql).all(...params) as unknown as ProductRow[];
    return rows.map((row) => this.mapRow(row));
  }

  findOne(id: number): SolutionProduct {
    const row = this.db
      .prepare('SELECT * FROM products WHERE id = ? AND deleted_at IS NULL')
      .get(id) as unknown as ProductRow | undefined;

    if (!row) {
      throw new NotFoundException(`Product ${id} not found`);
    }
    return this.mapRow(row);
  }

  create(dto: CreateProductDto): SolutionProduct {
    const createdAt = new Date().toISOString();
    try {
      const row = this.db
        .prepare(
          'INSERT INTO products (sku, name, category, price, stock, created_at, deleted_at) VALUES (?, ?, ?, ?, ?, ?, NULL) RETURNING *',
        )
        .get(dto.sku, dto.name, dto.category, dto.price, dto.stock, createdAt) as unknown as ProductRow;
      return this.mapRow(row);
    } catch (err) {
      if (this.isUniqueConstraintError(err)) {
        throw new ConflictException(`Product with SKU '${dto.sku}' already exists`);
      }
      throw err;
    }
  }

  update(id: number, dto: UpdateProductDto): SolutionProduct {
    const existing = this.findOne(id);
    const changes: Array<[string, string | number]> = [];

    for (const [key, value] of Object.entries(dto)) {
      if (value === undefined) {
        continue;
      }
      // 파이프를 거치지 않은 호출도 막기 위한 두 번째 방어선이다.
      if (!Object.hasOwn(SolutionProductsService.UPDATABLE_COLUMNS, key)) {
        throw new BadRequestException(`Unknown update field: ${key}`);
      }
      if (value === null) {
        throw new BadRequestException(`${key} must not be null`);
      }
      const column = SolutionProductsService.UPDATABLE_COLUMNS[key as keyof UpdateProductDto];
      changes.push([column, value as string | number]);
    }

    if (changes.length === 0) {
      return existing;
    }

    const setClauses = changes.map(([col]) => `${col} = ?`).join(', ');
    const values = changes.map(([, val]) => val);

    try {
      const row = this.db
        .prepare(`UPDATE products SET ${setClauses} WHERE id = ? AND deleted_at IS NULL RETURNING *`)
        .get(...values, id) as unknown as ProductRow | undefined;

      if (!row) {
        throw new NotFoundException(`Product ${id} not found`);
      }
      return this.mapRow(row);
    } catch (err) {
      if (this.isUniqueConstraintError(err)) {
        throw new ConflictException(`Product with SKU '${dto.sku}' already exists`);
      }
      throw err;
    }
  }

  adjustStock(id: number, delta: number): SolutionProduct {
    if (!Number.isInteger(delta) || delta === 0) {
      throw new BadRequestException('delta must be a non-zero integer');
    }

    const row = this.db
      .prepare(
        'UPDATE products SET stock = stock + ? WHERE id = ? AND deleted_at IS NULL AND stock + ? >= 0 RETURNING *',
      )
      .get(delta, id, delta) as unknown as ProductRow | undefined;

    if (row) {
      return this.mapRow(row);
    }

    this.findOne(id); // 없거나 삭제된 상품이면 여기서 404를 던진다.
    throw new ConflictException(`Insufficient stock for product ${id} (delta: ${delta})`);
  }

  remove(id: number): void {
    const deletedAt = new Date().toISOString();
    const result = this.db
      .prepare('UPDATE products SET deleted_at = ? WHERE id = ? AND deleted_at IS NULL')
      .run(deletedAt, id);

    if (result.changes === 0) {
      throw new NotFoundException(`Product ${id} not found`);
    }
  }
}
```

```ts
// src/products/products.module.ts
import { DynamicModule, Module } from '@nestjs/common';
import { SolutionProductsController } from './products.controller';
import { PRODUCTS_DB_PATH } from './products.constants';
import { SolutionProductsService } from './products.service';

@Module({})
export class SolutionProductsModule {
  // dbPath를 넘기면 그 파일을, 생략하면 환경 변수 또는 인메모리 DB를 쓴다.
  static register(dbPath?: string): DynamicModule {
    return {
      module: SolutionProductsModule,
      controllers: [SolutionProductsController],
      providers: [{ provide: PRODUCTS_DB_PATH, useValue: dbPath }, SolutionProductsService],
    };
  }
}
```

서비스 설계에서 눈여겨볼 부분은 네 가지다.

1. **키워드 검색의 와일드카드 이스케이프**: `keyword=%`가 들어왔을 때 `keyword.replace(/[\\%_]/g, '\\$&')`와 `ESCAPE '\'`가 없으면 `%`가 `LIKE` 와일드카드로 동작해 모든 행이 일치한다.
2. **정렬 화이트리스트와 `UPDATABLE_COLUMNS`**: `?` 바인딩은 컬럼명과 `ORDER BY`에 쓸 수 없다. 그래서 고정된 객체에서 꺼낸 문자열만 SQL에 이어 붙인다. 조회에는 `in` 대신 `Object.hasOwn`을 쓴다. `'toString' in obj`는 상속받은 이름도 `true`이기 때문이다.
3. **유니크 충돌을 `409`로 변환**: `sku TEXT NOT NULL UNIQUE COLLATE NOCASE` 덕분에 `{ "sku": "sku-004" }`가 `SKU-004`와 대소문자 무시로 충돌한다. `errcode === 2067`을 잡아 `409`로 바꾸며, 이 분기를 지우면 `500`이 된다.
4. **원자적 재고 증감에서 `404`와 `409` 분리**: `adjustStock`은 `WHERE id = ? AND deleted_at IS NULL AND stock + ? >= 0 RETURNING *` 한 문장으로 갱신을 시도한다. 결과 행이 없을 때만 `findOne(id)`를 호출한다. 삭제된 `#4`에 재고 변경을 보내면 `findOne(4)`가 `404`를 던진다. 살아 있는 `#1`에 `delta: -99`를 보내면 `findOne(1)`은 통과하고 `409`가 된다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `@ValidateIf(isDefined)` | `@IsOptional()`처럼 `null`이 파이프를 통과한다. 서비스의 `null` 검사까지 없으면 DB의 `NOT NULL` 제약 오류(`500`)가 된다. |
| `whitelist`와 `forbidNonWhitelisted` 둘 다 | `whitelist`만 켜면 `id`와 `deletedAt`이 조용히 버려지고 나머지 필드로 수정이 성공한다(`200`). 둘 다 끄면 키가 서비스까지 내려가고, 서비스의 `UPDATABLE_COLUMNS` 검사가 `400`으로 막는다. |
| `expectedType` 명시 | Vitest에서 `metatype`이 `Object`가 되어 DTO 검증이 건너뛰어진다. |
| `raw.trim() === ''` 검사 | `?minPrice=`가 `Number('') === 0`으로 통과해 `minPrice: 0` 조건으로 조회된다. |
| 정렬 키를 고정 표에서 선택 | 문자열을 그대로 끼우면 임의의 SQL 조각이 들어가거나 구문 오류(`500`)가 난다. |
| `LIKE`의 `ESCAPE` | `keyword=%`가 모든 상품과 일치한다. |
| DB의 `UNIQUE` 제약과 `409` 변환 | 먼저 조회하고 저장하면 동시 요청이 둘 다 통과할 수 있고, 변환이 없으면 `500`이 된다. |
| 조건부 `UPDATE` 한 문장 | 읽고 계산해 쓰면 동시 요청에서 재고가 틀어진다. |
| 모든 쿼리의 `deleted_at IS NULL` | 삭제된 상품이 조회·수정·재고 변경에 노출된다. |

### 2.4 오답 해부

**오답 쌍 1: 인스턴스 전개 덮어쓰기와 `@IsOptional()`의 `null` 통과**

```ts
// 잘못된 코드
export class BuggyUpdateProductDto {
  name?: string;
  price?: number;
}
// 컨트롤러: @Body({ transform: (body) => Object.assign(new BuggyUpdateProductDto(), body) })
// 서비스:
update(id: number, dto: BuggyUpdateProductDto): Product {
  const product = this.findOne(id);
  const updated = { ...product, ...dto } as Product;
  this.products.set(id, updated);
  return updated;
}
```

장애가 나는 순서는 다음과 같다.

1. 클라이언트가 상품 `#1`(`name: '무선 마우스'`, `price: 25000`)에 `PATCH /products/1` `{ "price": 23000 }`을 보낸다.
2. 이 문서의 `tsconfig.json`은 `target: ES2022`이므로 `useDefineForClassFields`가 켜져 있다. 선언만 한 `name`도 클래스 필드로 정의되어 `new BuggyUpdateProductDto()`가 값이 `undefined`인 own property를 가진다.
3. `{ ...product, ...dto }` 전개가 `product.name`을 `undefined`로 덮어써 이름이 사라진다.
4. 반대로 DTO에 `@IsOptional()`만 붙이면 `{ "name": null }`이 파이프를 통과해 DB의 `NOT NULL` 제약 위반(`500`)이 난다.

> **참고**: 이 필드 정의 동작은 컴파일 설정에 따라 다르다. `useDefineForClassFields`가 꺼진 설정에서는 선언만 한 필드가 own property가 되지 않는다. 설정과 무관하게 안전하려면 `undefined`를 걸러낸 뒤 병합한다.

```ts
// 올바른 코드: 2.1의 DTO와 2.3 서비스의 update() 내부
export class UpdateProductDto {
  @ValidateIf((_, value) => value !== undefined)
  @Transform(({ value }) => (typeof value === 'string' ? value.trim() : value))
  @IsString()
  @IsNotEmpty()
  name?: string;

  @ValidateIf((_, value) => value !== undefined)
  @IsInt()
  @IsPositive()
  price?: number;
}

// 서비스 update(): undefined 건너뛰기, 허용 컬럼 확인, null 이중 차단
for (const [key, value] of Object.entries(dto)) {
  if (value === undefined) continue;
  if (!Object.hasOwn(SolutionProductsService.UPDATABLE_COLUMNS, key)) {
    throw new BadRequestException(`Unknown update field: ${key}`);
  }
  if (value === null) {
    throw new BadRequestException(`${key} must not be null`);
  }
  changes.push([SolutionProductsService.UPDATABLE_COLUMNS[key as keyof UpdateProductDto], value as string | number]);
}
```

**오답 쌍 2: 빈 쿼리 문자열의 `0` 변환과 동적 `ORDER BY` 문자열 보간**

```ts
// 잘못된 코드
const minPrice = minPriceRaw !== undefined ? Number(minPriceRaw) : undefined;
if (minPrice !== undefined && Number.isNaN(minPrice)) {
  throw new BadRequestException('minPrice must be a valid number');
}
// 정렬 키를 그대로 이어 붙이면 SQL 인젝션이나 구문 오류(500)가 난다.
const sql = `SELECT * FROM products ORDER BY ${sortRaw ?? 'id ASC'}`;
```

1. 프런트엔드의 검색 폼이 빈 입력칸을 직렬화해 `GET /products?minPrice=`를 보낸다.
2. `minPriceRaw`는 `undefined`가 아니라 `""`이고, `Number("")`는 `NaN`이 아니라 `0`이다.
3. `Number.isNaN(0)`이 `false`이므로 `400`이 나지 않고 `minPrice = 0`으로 통과한다.
4. `?sort=price;DROP` 같은 값은 `ORDER BY`에 그대로 들어가 구문 오류(`500`)가 난다.

올바른 코드는 2.2의 `parseOptionalNonNegativeInt`와 2.3의 `SORT_ORDER_BY[sort]`다.

### 2.5 함정을 재현하는 테스트

각 테스트가 새 인메모리 DB를 쓰도록 `beforeEach`에서 앱을 만든다. 실행 순서에 따라 결과가 달라지지 않게 하기 위해서다.

```ts
// test/products.test.ts
import 'reflect-metadata';
import type { INestApplication } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import request from 'supertest';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { SolutionProductsModule } from '../src/products/products.module';

let solutionApp: INestApplication;

beforeEach(async () => {
  const moduleRef = await Test.createTestingModule({
    imports: [SolutionProductsModule.register(':memory:')],
  }).compile();
  solutionApp = moduleRef.createNestApplication();
  await solutionApp.init();
});

afterEach(async () => {
  await solutionApp.close();
});

describe('PATCH /products/:id', () => {
  it('임의 키(id, deletedAt)·null·공백 문자열을 400으로 거부하고 기존 레코드를 보호한다', async () => {
    const unknownKeyRes = await request(solutionApp.getHttpServer())
      .patch('/products/1')
      .send({ id: 999, deletedAt: '2026-01-01T00:00:00.000Z', price: 24000 });
    expect(unknownKeyRes.status).toBe(400);

    const nullRes = await request(solutionApp.getHttpServer())
      .patch('/products/1')
      .send({ name: null, price: 24000 });
    expect(nullRes.status).toBe(400);

    const emptyNameRes = await request(solutionApp.getHttpServer())
      .patch('/products/1')
      .send({ name: '   ' });
    expect(emptyNameRes.status).toBe(400);

    const verifyRes = await request(solutionApp.getHttpServer()).get('/products/1');
    expect(verifyRes.status).toBe(200);
    expect(verifyRes.body.id).toBe(1);
    expect(verifyRes.body.name).toBe('무선 마우스');
    expect(verifyRes.body.price).toBe(25000); // 거부된 요청은 아무것도 바꾸지 않는다.
    expect(verifyRes.body.deletedAt).toBeUndefined();
  });

  it('생략한 필드는 유지하고 보낸 필드만 바꾼다', async () => {
    const res = await request(solutionApp.getHttpServer()).patch('/products/1').send({ price: 23000 });
    expect(res.status).toBe(200);
    expect(res.body).toMatchObject({ name: '무선 마우스', price: 23000, stock: 10 });
  });

  it('중복 SKU는 409, 삭제된 상품의 재고 변경은 404, 재고 부족은 409', async () => {
    const dup = await request(solutionApp.getHttpServer()).patch('/products/1').send({ sku: 'sku-004' });
    expect(dup.status).toBe(409);

    const deleted = await request(solutionApp.getHttpServer()).patch('/products/4/stock').send({ delta: -1 });
    expect(deleted.status).toBe(404);

    const insufficient = await request(solutionApp.getHttpServer()).patch('/products/1/stock').send({ delta: -99 });
    expect(insufficient.status).toBe(409);
  });
});

describe('GET /products', () => {
  it('LIKE 와일드카드는 문자로 취급하고, 빈 쿼리와 미지원 sort는 400으로 거부한다', async () => {
    const kwWildcard = await request(solutionApp.getHttpServer()).get('/products').query({ keyword: '%' });
    expect(kwWildcard.status).toBe(200);
    expect(kwWildcard.body).toEqual([]);

    const emptyMinPrice = await request(solutionApp.getHttpServer()).get('/products').query({ minPrice: '' });
    expect(emptyMinPrice.status).toBe(400);

    const invalidSort = await request(solutionApp.getHttpServer()).get('/products').query({ sort: 'invalid' });
    expect(invalidSort.status).toBe(400);
  });
});
```

<details>
<summary><strong>확인 문제</strong></summary>

1. `PATCH /products/1`에 `{ "price": null, "id": 999 }`를 보내면 파이프와 서비스 중 어디에서 어떻게 막히는가?
2. `adjustStock`이 `UPDATE` 한 문장이 실패한 뒤에 `findOne`을 다시 호출하는 이유는?

**해답**

1. 컨트롤러의 `createDtoPipe(UpdateProductDto)`가 먼저 막는다. `forbidNonWhitelisted: true` 때문에 선언되지 않은 `id`가 위반이고, `price: null`은 `@ValidateIf`가 `true`를 반환해 `@IsInt()`에서 실패한다. 서비스의 `update()`는 호출되지 않고 `400`이 반환된다. 서비스를 단위 테스트에서 직접 호출해 파이프를 우회해도 `UPDATABLE_COLUMNS` 검사와 `null` 검사가 `BadRequestException`을 던진다.
2. 결과 행이 없다는 사실만으로는 상품이 없거나 삭제된 경우와 재고가 부족한 경우를 구별할 수 없다. 실패했을 때만 `findOne(id)`로 존재를 확인해 `404`와 `409`를 나눈다.

</details>

---

<a id="ch3-global-lifecycle-problem-details"></a>
## 3장. 전역 생명주기와 Problem Details 에러 계약

> **한 줄 요약**: 공통 규칙은 한 곳에 두고, 모든 기능이 같은 통로를 지나게 한다.

2장은 라우트마다 `class-validator`로 입구를 막았다. 이 장은 Zod 스키마 검증(`ZodValidationPipe`), 인증과 인가(`RequestIdMiddleware`, `RbacOwnershipGuard`), 정상 응답 봉투(`EnvelopeInterceptor`), 전역 에러 직렬화(`ProblemDetailsExceptionFilter`)를 NestJS 요청 생명주기 전체에 배선한다. 예제 기능은 게시글 API(`POST /articles`, `PATCH /articles/:id`, `DELETE /articles/:id`)와 로그인(`POST /auth/register`, `POST /auth/login`)이다.

### 3.1 요청이 지나는 순서

```mermaid
flowchart LR
    C["요청"] --> M["Middleware<br/>요청 ID, Bearer 토큰 검증"]
    M --> G["Guard<br/>인증 401, 역할·소유권 403"]
    G --> I1["Interceptor<br/>전처리"]
    I1 --> P["Pipe<br/>Zod 검증 400"]
    P --> H["Controller → Service"]
    H --> I2["Interceptor<br/>응답 봉투"]
    I2 --> R["응답"]
    M -.예외.-> F["Exception Filter"]
    G -.예외.-> F
    P -.예외.-> F
    H -.예외.-> F
```

Guard가 Pipe보다 먼저 실행된다. 따라서 로그인하지 않은 사용자의 잘못된 본문은 `400`이 아니라 `401`을 받는다.

### 3.2 공통 타입, 저장소, 검증 파이프

```ts
// src/lifecycle/types.ts
import type { Request } from 'express';

export const SQLITE_DB_PATH = Symbol('SQLITE_DB_PATH');
export const JWT_SECRET = Symbol('JWT_SECRET');

export type Role = 'user' | 'admin';

export interface AuthenticatedUser {
  id: number;
  role: Role;
}

export interface RequestWithLifecycle extends Request {
  requestId: string;
  startTime: number;
  user?: AuthenticatedUser;
}

export interface EnvelopeResponse<T> {
  data: T;
  meta: { requestId: string; durationMs: number };
}

export interface ProblemDetails {
  type: string;
  title: string;
  status: number;
  detail: string;
  instance: string;
  requestId?: string;
  errors?: Array<{ field?: string; message: string; code?: string }>;
}

export interface ApiModuleOptions {
  dbPath?: string;
  jwtSecret: string;
}
```

```ts
// src/lifecycle/store.ts
import { Inject, Injectable, OnModuleDestroy } from '@nestjs/common';
import { DatabaseSync, type DatabaseSyncInstance } from '../sqlite';
import { SQLITE_DB_PATH } from './types';

@Injectable()
export class SqliteStore implements OnModuleDestroy {
  readonly db: DatabaseSyncInstance;

  constructor(@Inject(SQLITE_DB_PATH) path: string) {
    this.db = new DatabaseSync(path);
    this.db.exec('PRAGMA foreign_keys = ON;');
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin'))
      );
      CREATE TABLE IF NOT EXISTS articles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        author_id INTEGER NOT NULL REFERENCES users(id),
        title TEXT NOT NULL,
        content TEXT NOT NULL
      );
    `);
  }

  onModuleDestroy(): void {
    if (this.db.isOpen) {
      this.db.close();
    }
  }
}
```

검증 실패를 필드 단위 배열로 바꾸는 `parseWithZodSchema`가 핵심이다. 에러 필터가 `errors` 배열을 그대로 응답에 싣는다.

```ts
// src/lifecycle/validation.ts
import { ArgumentMetadata, BadRequestException, Injectable, PipeTransform } from '@nestjs/common';
import type { ZodType } from 'zod';

// Zod 검증 실패를 필드 단위 상세 배열로 정규화한다.
export function parseWithZodSchema<T>(schema: ZodType<T>, value: unknown): T {
  const result = schema.safeParse(value);
  if (!result.success) {
    const errorDetails = result.error.issues.map((issue) => ({
      field: issue.path.map(String).join('.'),
      message: issue.message,
      code: issue.code,
    }));
    throw new BadRequestException({
      message: 'Validation failed',
      errors: errorDetails,
    });
  }
  return result.data;
}

@Injectable()
export class ZodValidationPipe implements PipeTransform {
  constructor(private readonly schema: ZodType) {}

  transform(value: unknown, metadata: ArgumentMetadata): unknown {
    if (metadata.type !== 'body') {
      return value;
    }
    return parseWithZodSchema(this.schema, value);
  }
}
```

### 3.3 인증과 인가: `AuthService`, `RbacOwnershipGuard`, `AuthController`

- 비밀번호는 평문으로 저장하지 않는다. 임의의 salt와 함께 `scrypt`로 해시한다.
- 로그인에 성공하면 서명한 JWT를 발급한다. JWT의 내용은 암호화되어 있지 않으므로 비밀 정보를 넣지 않는다.
- 서명 비밀 값에는 기본값을 두지 않는다. 설정이 빠지면 공개된 키로 실행되는 대신 시작에 실패해야 한다.
- 이 예제가 다루지 않는 것은 로그인 시도 제한, 토큰 폐기, 갱신 토큰이다. 역할을 토큰에 담았으므로 권한을 바꿔도 토큰이 만료될 때까지 반영되지 않는다.

```ts
// src/lifecycle/auth.ts
import {
  CanActivate,
  ConflictException,
  Controller,
  ExecutionContext,
  ForbiddenException,
  HttpCode,
  Inject,
  Injectable,
  NotFoundException,
  Post,
  Body,
  SetMetadata,
  UnauthorizedException,
  createParamDecorator,
} from '@nestjs/common';
import { Reflector } from '@nestjs/core';
import { JwtService } from '@nestjs/jwt';
import { randomBytes, scrypt, timingSafeEqual } from 'node:crypto';
import { z } from 'zod';
import { SqliteStore } from './store';
import { AuthenticatedUser, JWT_SECRET, RequestWithLifecycle, Role } from './types';
import { ZodValidationPipe } from './validation';

const derive = (password: string, salt: Buffer) =>
  new Promise<Buffer>((resolve, reject) => {
    scrypt(password, salt, 64, (error, key) => (error ? reject(error) : resolve(key)));
  });

@Injectable()
export class AuthService {
  private readonly jwt: JwtService;

  constructor(
    @Inject(SqliteStore) private readonly store: SqliteStore,
    @Inject(JWT_SECRET) secret: string,
  ) {
    this.jwt = new JwtService({ secret, signOptions: { algorithm: 'HS256', expiresIn: '1h' } });
  }

  async createUser(email: string, password: string, role: Role = 'user'): Promise<AuthenticatedUser> {
    const salt = randomBytes(16);
    const hash = `${salt.toString('hex')}:${(await derive(password, salt)).toString('hex')}`;
    try {
      const row = this.store.db
        .prepare('INSERT INTO users (email, password_hash, role) VALUES (?, ?, ?) RETURNING id, role')
        .get(email, hash, role) as unknown as { id: number; role: Role };
      return { id: Number(row.id), role: row.role };
    } catch (err) {
      const e = err as { code?: string; errcode?: number } | null;
      if (e?.code === 'ERR_SQLITE_ERROR' && e.errcode === 2067) {
        throw new ConflictException('Email already registered');
      }
      throw err;
    }
  }

  async login(email: string, password: string): Promise<{ accessToken: string }> {
    const row = this.store.db
      .prepare('SELECT id, role, password_hash FROM users WHERE email = ?')
      .get(email) as unknown as { id: number; role: Role; password_hash: string } | undefined;
    if (!row) {
      throw new UnauthorizedException('Invalid email or password');
    }
    const [saltHex, keyHex] = row.password_hash.split(':');
    const actual = await derive(password, Buffer.from(saltHex!, 'hex'));
    if (!timingSafeEqual(actual, Buffer.from(keyHex!, 'hex'))) {
      throw new UnauthorizedException('Invalid email or password');
    }
    return { accessToken: this.issueToken({ id: Number(row.id), role: row.role }) };
  }

  issueToken(user: AuthenticatedUser): string {
    return this.jwt.sign({ sub: String(user.id), role: user.role });
  }

  verifyBearerToken(token: string): AuthenticatedUser {
    let payload: { sub?: unknown; role?: unknown };
    try {
      payload = this.jwt.verify(token, { algorithms: ['HS256'] });
    } catch {
      throw new UnauthorizedException('Invalid or expired token');
    }
    // 서명이 맞아도 내용의 모양은 다시 검사한다.
    const id = Number(payload.sub);
    if (!Number.isSafeInteger(id) || id < 1 || (payload.role !== 'user' && payload.role !== 'admin')) {
      throw new UnauthorizedException('Invalid token payload');
    }
    return { id, role: payload.role };
  }
}

export const ROLES_KEY = 'roles';
export const OWNS_ARTICLE_KEY = 'ownsArticle';
export const Roles = (...roles: Role[]) => SetMetadata(ROLES_KEY, roles);
export const OwnsArticle = () => SetMetadata(OWNS_ARTICLE_KEY, true);
export const CurrentUser = createParamDecorator(
  (_data: unknown, context: ExecutionContext) =>
    context.switchToHttp().getRequest<RequestWithLifecycle>().user,
);

// 미들웨어가 채운 req.user를 확인한다. 없으면 401, 역할이나 소유권이 맞지 않으면 403이다.
@Injectable()
export class RbacOwnershipGuard implements CanActivate {
  constructor(
    @Inject(Reflector) private readonly reflector: Reflector,
    @Inject(SqliteStore) private readonly store: SqliteStore,
  ) {}

  canActivate(context: ExecutionContext): boolean {
    const req = context.switchToHttp().getRequest<RequestWithLifecycle>();
    const user = req.user;
    if (!user) {
      throw new UnauthorizedException('Authentication required');
    }

    const targets = [context.getHandler(), context.getClass()];
    const roles = this.reflector.getAllAndOverride<Role[] | undefined>(ROLES_KEY, targets);
    if (roles && !roles.includes(user.role)) {
      throw new ForbiddenException('Insufficient role');
    }

    if (this.reflector.getAllAndOverride<boolean | undefined>(OWNS_ARTICLE_KEY, targets)) {
      const id = Number(req.params['id']);
      const row = Number.isSafeInteger(id)
        ? (this.store.db.prepare('SELECT author_id FROM articles WHERE id = ?').get(id) as unknown as
            | { author_id: number }
            | undefined)
        : undefined;
      if (!row) {
        throw new NotFoundException(`Article ${req.params['id']} not found`);
      }
      // 역할만 확인하면 로그인한 사용자가 번호를 바꿔 남의 글을 고칠 수 있다(IDOR).
      if (Number(row.author_id) !== user.id && user.role !== 'admin') {
        throw new ForbiddenException('Only the author can change this article');
      }
    }
    return true;
  }
}

const credentialsSchema = z.strictObject({
  email: z.string().trim().toLowerCase().pipe(z.email()),
  password: z.string().min(8).max(128),
});
type Credentials = z.infer<typeof credentialsSchema>;

@Controller('auth')
export class AuthController {
  constructor(@Inject(AuthService) private readonly auth: AuthService) {}

  @Post('register')
  async register(@Body(new ZodValidationPipe(credentialsSchema)) body: Credentials) {
    const user = await this.auth.createUser(body.email, body.password);
    return { id: user.id };
  }

  @Post('login')
  @HttpCode(200)
  login(@Body(new ZodValidationPipe(credentialsSchema)) body: Credentials) {
    return this.auth.login(body.email, body.password);
  }
}
```

### 3.4 요청 ID 미들웨어, 스키마, 게시글 컨트롤러

`authorId`는 요청 본문으로 받지 않고 인증된 `req.user.id`에서만 가져온다. 스키마에 `authorId` 필드가 없고 `z.strictObject`가 선언하지 않은 키를 거절하므로 사칭 요청은 `unrecognized_keys`로 `400`이 된다. `title`과 `content`는 `trim()`을 `min(1)`보다 앞에 두어 공백뿐인 문자열을 막는다.

```ts
// src/lifecycle/lifecycle.ts
import {
  Body,
  CallHandler,
  Catch,
  Controller,
  Delete,
  ExceptionFilter,
  ExecutionContext,
  HttpCode,
  HttpException,
  HttpStatus,
  Inject,
  Injectable,
  Logger,
  MiddlewareConsumer,
  Module,
  NestInterceptor,
  NestMiddleware,
  Param,
  ParseIntPipe,
  Patch,
  Post,
  UnauthorizedException,
  UseGuards,
  type ArgumentsHost,
  type DynamicModule,
  type NestModule,
} from '@nestjs/common';
import { APP_FILTER, APP_INTERCEPTOR } from '@nestjs/core';
import { randomUUID } from 'node:crypto';
import type { NextFunction, Response } from 'express';
import { map, type Observable } from 'rxjs';
import { z } from 'zod';
import {
  AuthController,
  AuthService,
  CurrentUser,
  OwnsArticle,
  RbacOwnershipGuard,
} from './auth';
import { SqliteStore } from './store';
import {
  ApiModuleOptions,
  AuthenticatedUser,
  EnvelopeResponse,
  JWT_SECRET,
  ProblemDetails,
  RequestWithLifecycle,
  SQLITE_DB_PATH,
} from './types';
import { ZodValidationPipe } from './validation';

@Injectable()
export class RequestIdMiddleware implements NestMiddleware {
  constructor(@Inject(AuthService) private readonly authService: AuthService) {}

  use(req: RequestWithLifecycle, res: Response, next: NextFunction): void {
    const headerId = req.headers['x-request-id'];
    const requestId =
      typeof headerId === 'string' && headerId.trim().length > 0 ? headerId.trim() : randomUUID();

    req.requestId = requestId;
    req.startTime = Date.now();
    res.setHeader('x-request-id', requestId);

    if (req.method === 'OPTIONS') {
      next();
      return;
    }

    const authHeader = req.headers['authorization'];
    if (authHeader !== undefined) {
      if (typeof authHeader !== 'string' || !authHeader.startsWith('Bearer ')) {
        throw new UnauthorizedException('Invalid Authorization header format');
      }
      const token = authHeader.slice(7).trim();
      if (!token) {
        throw new UnauthorizedException('Missing Bearer token');
      }
      req.user = this.authService.verifyBearerToken(token);
    }

    next();
  }
}

// authorId는 요청 본문으로 받지 않고 인증된 req.user.id에서만 바인딩한다.
export const createArticleSchema = z.strictObject({
  title: z.string().trim().min(1, 'Title is required').max(100, 'Title cannot exceed 100 characters'),
  content: z.string().trim().min(1, 'Content is required'),
});

export const updateArticleSchema = z
  .strictObject({
    title: z
      .string()
      .trim()
      .min(1, 'Title is required')
      .max(100, 'Title cannot exceed 100 characters')
      .optional(),
    content: z.string().trim().min(1, 'Content is required').optional(),
  })
  .refine((data) => data.title !== undefined || data.content !== undefined, {
    message: 'At least one field (title or content) is required',
  });

type CreateArticle = z.infer<typeof createArticleSchema>;
type UpdateArticle = z.infer<typeof updateArticleSchema>;

@Controller('articles')
@UseGuards(RbacOwnershipGuard)
export class ArticlesController {
  constructor(@Inject(SqliteStore) private readonly store: SqliteStore) {}

  @Post()
  create(
    @CurrentUser() user: AuthenticatedUser,
    @Body(new ZodValidationPipe(createArticleSchema)) body: CreateArticle,
  ) {
    return this.store.db
      .prepare(
        'INSERT INTO articles (author_id, title, content) VALUES (?, ?, ?) RETURNING id, author_id AS authorId, title, content',
      )
      .get(user.id, body.title, body.content);
  }

  @Patch(':id')
  @OwnsArticle()
  update(
    @Param('id', ParseIntPipe) id: number,
    @Body(new ZodValidationPipe(updateArticleSchema)) body: UpdateArticle,
  ) {
    // 스키마가 null을 거절하므로 undefined만 null로 바꿔 COALESCE에 넘긴다.
    return this.store.db
      .prepare(
        `UPDATE articles SET title = COALESCE(?, title), content = COALESCE(?, content)
         WHERE id = ? RETURNING id, author_id AS authorId, title, content`,
      )
      .get(body.title ?? null, body.content ?? null, id);
  }

  @Delete(':id')
  @OwnsArticle()
  @HttpCode(HttpStatus.NO_CONTENT)
  remove(@Param('id', ParseIntPipe) id: number): void {
    this.store.db.prepare('DELETE FROM articles WHERE id = ?').run(id);
  }
}
```

### 3.5 응답 봉투, 전역 에러 필터, 모듈 배선

```ts
// src/lifecycle/lifecycle.ts (이어서)
// 정상 응답은 { data, meta }로 통일한다. 204 응답은 본문이 전송되지 않는다.
@Injectable()
export class EnvelopeInterceptor<T> implements NestInterceptor<T, EnvelopeResponse<T>> {
  intercept(context: ExecutionContext, next: CallHandler): Observable<EnvelopeResponse<T>> {
    const req = context.switchToHttp().getRequest<RequestWithLifecycle>();
    const requestId = req?.requestId || 'unknown-request-id';
    const startTime = req?.startTime || Date.now();

    return next.handle().pipe(
      map((data) => ({
        data,
        meta: {
          requestId,
          durationMs: Math.max(0, Date.now() - startTime),
        },
      })),
    );
  }
}

@Catch()
export class ProblemDetailsExceptionFilter implements ExceptionFilter {
  private readonly logger = new Logger(ProblemDetailsExceptionFilter.name);

  catch(exception: unknown, host: ArgumentsHost): void {
    const ctx = host.switchToHttp();
    const response = ctx.getResponse<Response>();
    const request = ctx.getRequest<RequestWithLifecycle>();

    let status: number = HttpStatus.INTERNAL_SERVER_ERROR;
    let title = 'Internal Server Error';
    let detail = 'An unexpected server error occurred';
    let errors: ProblemDetails['errors'];

    if (exception instanceof HttpException) {
      status = exception.getStatus();
      const res = exception.getResponse();
      if (typeof res === 'string') {
        detail = res;
      } else if (typeof res === 'object' && res !== null) {
        const resObj = res as Record<string, unknown>;
        if (typeof resObj['message'] === 'string' || Array.isArray(resObj['message'])) {
          detail = Array.isArray(resObj['message'])
            ? resObj['message'].join(', ')
            : resObj['message'];
        } else {
          detail = exception.message;
        }
        if (Array.isArray(resObj['errors'])) {
          errors = resObj['errors'] as ProblemDetails['errors'];
        }
      }
      title = exception.name.replace(/Exception$/, '').replace(/([a-z])([A-Z])/g, '$1 $2');
    } else {
      // 예상하지 못한 오류의 message는 SQL이나 경로를 담을 수 있다. 응답에는 고정 문구만 쓰고 자세한 내용은 로그에 남긴다.
      this.logger.error(
        `[${request.requestId}]`,
        exception instanceof Error ? exception.stack : String(exception),
      );
    }

    const problemDetails: ProblemDetails = {
      type: `https://httpstatuses.io/${status}`,
      title,
      status,
      detail,
      instance: request.originalUrl || request.url || '/',
      requestId: request.requestId,
      ...(errors ? { errors } : {}),
    };

    response
      .status(status)
      .header('Content-Type', 'application/problem+json')
      .json(problemDetails);
  }
}

@Module({
  controllers: [AuthController, ArticlesController],
  providers: [
    SqliteStore,
    AuthService,
    RbacOwnershipGuard,
    { provide: APP_INTERCEPTOR, useClass: EnvelopeInterceptor },
    { provide: APP_FILTER, useClass: ProblemDetailsExceptionFilter },
  ],
})
export class LifecycleModule implements NestModule {
  static register(options: ApiModuleOptions): DynamicModule {
    // 비밀 값에는 기본값을 두지 않는다. 짧거나 빠진 값이면 시작에 실패한다.
    if (!options.jwtSecret || options.jwtSecret.length < 32) {
      throw new Error('jwtSecret must be at least 32 characters');
    }
    return {
      module: LifecycleModule,
      providers: [
        { provide: SQLITE_DB_PATH, useValue: options.dbPath ?? ':memory:' },
        { provide: JWT_SECRET, useValue: options.jwtSecret },
      ],
    };
  }

  configure(consumer: MiddlewareConsumer): void {
    consumer.apply(RequestIdMiddleware).forRoutes('*');
  }
}
```

전역 배선의 핵심은 미들웨어에서 던진 예외까지 필터가 잡는다는 점이다. `RequestIdMiddleware`가 서명이 틀린 JWT에 `UnauthorizedException`을 던져도 `APP_FILTER`로 등록한 `ProblemDetailsExceptionFilter`가 `Content-Type: application/problem+json`과 `requestId`를 채워 응답한다. 이 필터를 제거하면 `AuthController`, `ZodValidationPipe`, `RbacOwnershipGuard`가 각자 다른 모양의 JSON을 내보내고, 클라이언트는 에러 파서를 하나로 만들 수 없다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 전역 `@Catch()` 필터 | 단계마다 에러 JSON 모양이 달라져 클라이언트가 파서를 하나로 만들 수 없다. |
| 예상하지 못한 오류에 고정 문구 | `exception.message`에 담긴 SQL이나 파일 경로가 클라이언트에 노출된다. |
| `z.strictObject`와 `authorId` 미선언 | 기본 `z.object`는 모르는 키를 조용히 제거하므로 `400`이 나지 않고, 소유자를 본문으로 받으면 남의 이름으로 글을 쓸 수 있다. |
| `.trim().min(1)`의 순서 | `min(1)`을 `trim()`보다 앞에 두면 `"   "`는 길이 3이라 통과한 뒤 공백이 제거된다. |
| `.refine` | 빈 객체 `{}`가 `PATCH` 본문으로 통과한다. |
| 가드의 소유권 확인 | 로그인한 사용자가 `:id`만 바꿔 남의 글을 수정한다(IDOR). |
| 서명 비밀 값의 기본값 금지 | 설정을 빠뜨린 서버가 공개된 키로 토큰을 검증한다. |

### 3.6 함정을 재현하는 테스트

```ts
// test/lifecycle.test.ts
import 'reflect-metadata';
import type { INestApplication } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import request from 'supertest';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { AuthService } from '../src/lifecycle/auth';
import { LifecycleModule } from '../src/lifecycle/lifecycle';
import type { Role } from '../src/lifecycle/types';

let app: INestApplication;
let auth: AuthService;

beforeEach(async () => {
  const moduleRef = await Test.createTestingModule({
    imports: [LifecycleModule.register({ dbPath: ':memory:', jwtSecret: 'test-secret-'.repeat(4) })],
  }).compile();
  app = moduleRef.createNestApplication();
  await app.init();
  auth = app.get(AuthService);
});

afterEach(async () => {
  await app.close();
});

async function seedUserAndToken(email: string, role: Role = 'user') {
  const user = await auth.createUser(email, 'password-1234', role);
  return { user, token: auth.issueToken(user) };
}

describe('Zod 검증과 Problem Details', () => {
  it('미선언 프로퍼티·authorId 사칭·빈 제목을 400으로 막고 RFC 9457 응답을 준다', async () => {
    const { token } = await seedUserAndToken('author1@example.com');

    const res = await request(app.getHttpServer())
      .post('/articles')
      .set('Authorization', `Bearer ${token}`)
      .send({ title: '', content: 'Valid content', authorId: 999, extraField: 'unauthorized_payload' });

    expect(res.status).toBe(400);
    expect(res.headers['content-type']).toContain('application/problem+json');
    expect(res.body.type).toBe('https://httpstatuses.io/400');
    expect(res.body.status).toBe(400);
    expect(res.body.instance).toBe('/articles');
    expect(Array.isArray(res.body.errors)).toBe(true);
    expect(res.body.errors.length).toBeGreaterThan(0);
  });

  it('공백뿐인 제목과 빈 PATCH 본문은 400이다', async () => {
    const { token } = await seedUserAndToken('author2@example.com');
    await request(app.getHttpServer())
      .post('/articles')
      .set('Authorization', `Bearer ${token}`)
      .send({ title: '   ', content: '본문' })
      .expect(400);

    const created = await request(app.getHttpServer())
      .post('/articles')
      .set('Authorization', `Bearer ${token}`)
      .send({ title: '제목', content: '본문' })
      .expect(201);
    expect(created.body.data.authorId).toBeGreaterThan(0);

    await request(app.getHttpServer())
      .patch(`/articles/${created.body.data.id}`)
      .set('Authorization', `Bearer ${token}`)
      .send({})
      .expect(400);
  });
});

describe('인증과 인가', () => {
  it('토큰이 없으면 401, 잘못된 서명은 미들웨어 예외도 Problem Details로 응답한다', async () => {
    const noToken = await request(app.getHttpServer()).post('/articles').send({});
    expect(noToken.status).toBe(401); // Guard가 Pipe보다 먼저 실행되므로 400이 아니다.

    const forged = await request(app.getHttpServer())
      .post('/articles')
      .set('Authorization', 'Bearer not-a-valid-token')
      .send({ title: '제목', content: '본문' });
    expect(forged.status).toBe(401);
    expect(forged.headers['content-type']).toContain('application/problem+json');
    expect(forged.body.requestId).toBeTruthy();
  });

  it('타인의 글 수정은 403이다', async () => {
    const author = await seedUserAndToken('author@example.com');
    const other = await seedUserAndToken('other@example.com');

    const created = await request(app.getHttpServer())
      .post('/articles')
      .set('Authorization', `Bearer ${author.token}`)
      .send({ title: '제목', content: '본문' })
      .expect(201);

    await request(app.getHttpServer())
      .patch(`/articles/${created.body.data.id}`)
      .set('Authorization', `Bearer ${other.token}`)
      .send({ title: '변경' })
      .expect(403);
  });
});
```

<details>
<summary><strong>확인 문제</strong></summary>

1. `ZodValidationPipe`에서 검증이 실패했을 때 단순 문자열 대신 `{ message, errors }` 객체를 `BadRequestException`에 넘기는 이유는?
2. `z.string().min(1).trim()`은 `"   "`를 막는가?

**해답**

1. 필터가 `exception.getResponse()`의 `errors` 배열을 Problem Details의 `errors` 필드로 그대로 올린다. 문자열만 던지면 클라이언트가 어느 필드가 왜 실패했는지 기계적으로 읽을 수 없어 입력칸 옆에 정확한 메시지를 표시할 수 없다.
2. 막지 못한다. 길이 검사가 끝난 뒤에 공백이 제거되므로 `"   "`는 길이 3으로 통과한다. `.trim().min(1)` 순서여야 한다.

</details>

---

<a id="ch4-external-llm-and-pagination"></a>
## 4장. 외부 LLM 응답과 페이지네이션 경계

> **한 줄 요약**: 외부 응답은 `unknown`이다. 숫자 입력은 범위로 보정하고, 돈이 걸린 작업은 실패하면 되돌린다.

신뢰 경계는 클라이언트의 HTTP 요청에만 있지 않다. 백엔드가 외부 LLM API에서 받은 응답 문자열도 믿을 수 없는 `unknown` 입력이다. 이 장은 AI가 작성한 코드에서 흔히 나오는 두 결함, 수치 경계 오류와 검증 없는 JSON 단언을 고친다.

### 4.1 페이지네이션 경계 보정

`page = -5`, `pageSize = 0`, `Number.NaN`, `pageSize = 1_000_000` 같은 입력이 음수 `OFFSET`이나 대량 조회로 번지지 않도록 `page`는 1 이상, `pageSize`는 `[1, 100]` 범위의 정수로 보정한다.

```ts
// 잘못된 코드: 음수, 0, NaN, 무제한 크기를 그대로 DB에 넘긴다.
getReportsWithPagination(page: number, pageSize: number): BrandReport[] {
  const offset = (page - 1) * pageSize;
  const query = `
    SELECT id, user_id, brand_code, report_title, summary, created_at
    FROM brand_reports
    ORDER BY id ASC
    LIMIT ? OFFSET ?;
  `;
  return this.db.prepare(query).all(pageSize, offset) as unknown as BrandReport[];
}
```

올바른 코드는 4.2의 `FixedReportService.getReportsWithPagination`이다. 유한수인지 먼저 확인하고, 정수로 내린 뒤, 범위 안으로 자른다.

- `getReportsWithPagination(-5, 0)`은 `safePage = 1`, `safePageSize = 1`, `offset = 0`이 된다.
- `getReportsWithPagination(Number.NaN, -10)`도 `safePage = 1`, `safePageSize = 1`이 된다.
- `Math.min(100, ...)` 상한을 지우면 `pageSize=1000000` 요청 한 번이 대량의 행을 한 번에 읽는다.

### 4.2 외부 LLM 응답 검증과 보상 환불

LLM은 JSON을 ```` ```json ... ``` ```` 마크다운 코드 블록으로 감싸 보내거나 필수 필드를 빼먹기도 한다. 이때 `JSON.parse(raw) as ReportPayload`는 크래시하고, 먼저 차감한 크레딧은 사라진다.

처리 순서는 다음과 같다.

1. 크레딧을 조건부 `UPDATE`로 먼저 차감한다. 잔액 부족이면 `changes === 0`이다.
2. LLM을 호출한다.
3. 응답을 파싱하고 검증한다.
4. 보고서를 저장한다.
5. 2단계부터 4단계 중 어디서든 실패하면 환불한다.

```ts
// src/reports/report.service.ts
import type { DatabaseSyncInstance } from '../sqlite';

export interface BrandReport {
  id: number;
  user_id: number;
  brand_code: string;
  report_title: string;
  summary: string;
  created_at: string;
}

export interface LlmClient {
  call(prompt: string): Promise<string>;
}

export interface ReportPayload {
  title: string;
  summary: string;
  sentiment: string;
}

export class FixedReportService {
  // clock을 주입하면 테스트에서 시각을 고정할 수 있다.
  constructor(
    private readonly db: DatabaseSyncInstance,
    private readonly llmClient: LlmClient,
    private readonly cache: Map<string, unknown> = new Map(),
    private readonly clock: () => Date = () => new Date(),
  ) {}

  initSchema(): void {
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS user_credits (
        user_id INTEGER PRIMARY KEY,
        credits INTEGER NOT NULL CHECK (credits >= 0)
      );
      CREATE TABLE IF NOT EXISTS brand_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        brand_code TEXT NOT NULL,
        report_title TEXT NOT NULL,
        summary TEXT NOT NULL,
        created_at TEXT NOT NULL
      );
    `);
  }

  // 유한수 검사와 [1, 100] 자연수 보정
  getReportsWithPagination(page: number, pageSize: number): BrandReport[] {
    const safePage = Math.max(1, Math.floor(Number.isFinite(page) ? page : 1));
    const safePageSize = Math.max(
      1,
      Math.min(100, Math.floor(Number.isFinite(pageSize) ? pageSize : 10)),
    );
    const offset = (safePage - 1) * safePageSize;

    const query = `
      SELECT id, user_id, brand_code, report_title, summary, created_at
      FROM brand_reports
      ORDER BY id ASC
      LIMIT ? OFFSET ?;
    `;
    return this.db.prepare(query).all(safePageSize, offset) as unknown as BrandReport[];
  }

  // 외부 LLM 응답 런타임 검증과 크레딧 보상 환불
  async generateReport(
    userId: number,
    brandCode: string,
    prompt: string,
    cost = 10,
  ): Promise<BrandReport> {
    const normalizedBrand = brandCode.trim().toUpperCase();

    const deductResult = this.db
      .prepare(
        `UPDATE user_credits
         SET credits = credits - ?
         WHERE user_id = ? AND credits >= ?`,
      )
      .run(cost, userId, cost);

    if (deductResult.changes === 0) {
      throw new Error('INSUFFICIENT_CREDITS');
    }

    // 차감 이후의 모든 단계(LLM 호출, 검증, 저장)가 환불 범위 안에 있어야 한다.
    try {
      const rawResponse = await this.llmClient.call(prompt);
      const payload = this.parseAndValidateLlmResponse(rawResponse);

      const now = this.clock().toISOString();
      const insertResult = this.db
        .prepare(
          `INSERT INTO brand_reports (user_id, brand_code, report_title, summary, created_at)
           VALUES (?, ?, ?, ?, ?)`,
        )
        .run(userId, normalizedBrand, payload.title, payload.summary, now);

      this.cache.delete(`report:${userId}:${normalizedBrand}`);
      return {
        id: Number(insertResult.lastInsertRowid),
        user_id: userId,
        brand_code: normalizedBrand,
        report_title: payload.title,
        summary: payload.summary,
        created_at: now,
      };
    } catch (error) {
      this.refundCredits(userId, cost);
      throw error;
    }
  }

  private refundCredits(userId: number, cost: number): void {
    this.db
      .prepare('UPDATE user_credits SET credits = credits + ? WHERE user_id = ?')
      .run(cost, userId);
  }

  parseAndValidateLlmResponse(raw: string): ReportPayload {
    if (!raw || typeof raw !== 'string') {
      throw new Error('LLM_SCHEMA_VALIDATION_ERROR: Empty or non-string response');
    }

    let cleaned = raw.trim();
    const fenceMatch = /^```(?:json)?\s*([\s\S]*?)\s*```$/i.exec(cleaned);
    if (fenceMatch) {
      cleaned = fenceMatch[1].trim();
    }

    let parsed: unknown;
    try {
      parsed = JSON.parse(cleaned);
    } catch (e) {
      throw new Error(`LLM_RESPONSE_PARSE_ERROR: Invalid JSON format (${(e as Error).message})`);
    }

    if (!parsed || typeof parsed !== 'object') {
      throw new Error('LLM_SCHEMA_VALIDATION_ERROR: Parsed result is not an object');
    }

    const obj = parsed as Record<string, unknown>;

    if (typeof obj.title !== 'string' || obj.title.trim().length === 0) {
      throw new Error('LLM_SCHEMA_VALIDATION_ERROR: Missing or empty "title"');
    }

    if (typeof obj.summary !== 'string' || obj.summary.trim().length === 0) {
      throw new Error('LLM_SCHEMA_VALIDATION_ERROR: Missing or empty "summary"');
    }

    return {
      title: obj.title.trim(),
      summary: obj.summary.trim(),
      sentiment: typeof obj.sentiment === 'string' ? obj.sentiment : 'NEUTRAL',
    };
  }
}
````

크레딧 선차감(`WHERE user_id = ? AND credits >= ?`) 뒤에 LLM 호출, 응답 검증, 저장 중 하나라도 실패하면 `catch`에서 `refundCredits`를 실행한다. 이 보상 환불을 지우면 LLM이 `{"only_summary": "..."}` 같은 깨진 스키마를 보낼 때마다 크레딧만 깎이고 보고서는 저장되지 않는다.

**남는 한계**: 차감 직후 프로세스가 종료되면 `catch`가 실행되지 않는다. 같은 요청을 다시 보내면 다시 과금된다. 실제 결제에는 거래 상태를 기록하는 원장, 미완료 거래를 복구하는 작업, 멱등성 키가 필요하다. 가격(`cost`)은 서버가 정하는 값이며 클라이언트가 지정하게 하면 음수로 크레딧을 늘릴 수 있다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `Number.isFinite` 검사 | `NaN`과 `Infinity`가 `OFFSET` 계산에 들어가 오류나 의도하지 않은 결과를 만든다. |
| `Math.min(100, ...)` 상한 | 요청 한 번이 대량의 행을 읽는다. |
| 조건부 `UPDATE`로 선차감 | 조회 뒤 차감하면 동시 요청이 같은 잔액을 읽어 한 번만 차감되고 두 요청이 모두 성공한다. |
| 코드 블록 제거와 `unknown` 좁히기 | 펜스가 붙은 응답에서 `SyntaxError`가 나고, 필드가 빠진 응답은 저장 단계에서 `NOT NULL` 오류가 난다. |
| `try ... catch` 환불 | 실패한 요청마다 크레딧만 사라진다. |

### 4.3 오답 해부

```ts
// 잘못된 코드
const row = this.db
  .prepare('SELECT credits FROM user_credits WHERE user_id = ?')
  .get(userId) as { credits: number } | undefined;
const balance = row ? row.credits : 0;
if (balance < cost) throw new Error('INSUFFICIENT_CREDITS');

const rawResponse = await this.llmClient.call(prompt);
// 마크다운 코드 블록이나 title 누락이면 SyntaxError 또는 저장 시 NOT NULL 오류가 난다.
const payload = JSON.parse(rawResponse) as ReportPayload;
this.db.prepare('UPDATE user_credits SET credits = ? WHERE user_id = ?').run(balance - cost, userId);
```

1. LLM이 JSON 앞뒤에 코드 블록을 붙이거나 `title` 키를 빼먹고 응답한다.
2. `JSON.parse`가 `SyntaxError`로 실패하거나, `payload.title`이 `undefined`인 채로 `INSERT`에 들어가 `NOT NULL` 오류가 난다.
3. 조회와 차감 사이에 `await`가 있으므로 동시 요청이 같은 잔액 `balance`를 읽고 한 번만 차감한 값을 쓴다.
4. 선차감 구조로 고쳤더라도 보상 환불이 없으면 크레딧만 소진되고 보고서는 만들어지지 않는다.

올바른 코드는 4.2의 `generateReport`다.

### 4.4 함정을 재현하는 테스트

```ts
// test/reports.test.ts
import assert from 'node:assert/strict';
import { beforeEach, describe, expect, it } from 'vitest';
import { DatabaseSync, type DatabaseSyncInstance } from '../src/sqlite';
import { FixedReportService, type LlmClient } from '../src/reports/report.service';

class MockLlm implements LlmClient {
  private response = '';
  setResponse(value: string): void {
    this.response = value;
  }
  async call(): Promise<string> {
    return this.response;
  }
}

let db: DatabaseSyncInstance;
let mockLlm: MockLlm;

const creditsOf = (userId: number) =>
  Number((db.prepare('SELECT credits FROM user_credits WHERE user_id = ?').get(userId) as { credits: number }).credits);

beforeEach(() => {
  db = new DatabaseSync(':memory:');
  mockLlm = new MockLlm();
});

describe('FixedReportService', () => {
  it('마크다운 코드 블록을 제거하고 필수 필드를 검증하며, 실패한 요청은 환불한다', async () => {
    const fixed = new FixedReportService(db, mockLlm);
    fixed.initSchema();
    db.prepare('INSERT INTO user_credits (user_id, credits) VALUES (1, 100)').run();

    mockLlm.setResponse('```json\n{"title": "마크다운 정복", "summary": "안전하게 파싱됨"}\n```');
    const report = await fixed.generateReport(1, 'ACME', 'test', 10);
    assert.equal(report.report_title, '마크다운 정복');
    assert.equal(report.summary, '안전하게 파싱됨');
    expect(creditsOf(1)).toBe(90);

    mockLlm.setResponse('{"only_summary": "타이틀이 누락됨"}');
    await assert.rejects(
      () => fixed.generateReport(1, 'ACME', 'test', 10),
      /LLM_SCHEMA_VALIDATION_ERROR: Missing or empty "title"/,
    );
    expect(creditsOf(1)).toBe(90); // 차감됐던 10이 환불되어 그대로다.
  });

  it('잔액이 부족하면 LLM을 호출하기 전에 실패한다', async () => {
    const fixed = new FixedReportService(db, mockLlm);
    fixed.initSchema();
    db.prepare('INSERT INTO user_credits (user_id, credits) VALUES (1, 5)').run();
    await assert.rejects(() => fixed.generateReport(1, 'ACME', 'test', 10), /INSUFFICIENT_CREDITS/);
    expect(creditsOf(1)).toBe(5);
  });

  it('page와 pageSize를 보정한다', () => {
    const fixed = new FixedReportService(db, mockLlm);
    fixed.initSchema();
    const insert = db.prepare(
      'INSERT INTO brand_reports (user_id, brand_code, report_title, summary, created_at) VALUES (1, ?, ?, ?, ?)',
    );
    for (let i = 1; i <= 3; i++) insert.run('ACME', `제목${i}`, '요약', '2026-01-01T00:00:00.000Z');

    expect(fixed.getReportsWithPagination(-5, 0)).toHaveLength(1);
    expect(fixed.getReportsWithPagination(Number.NaN, -10)).toHaveLength(1);
    expect(fixed.getReportsWithPagination(1, 1_000_000)).toHaveLength(3);
    expect(fixed.getReportsWithPagination(Infinity, 10)).toHaveLength(3);
  });
});
```

<details>
<summary><strong>확인 문제</strong></summary>

1. `Number.isFinite()` 대신 `!Number.isNaN()`만 쓰면 `getReportsWithPagination(Infinity, 10)`에서 어떤 문제가 생기는가?
2. 저장 단계의 실패도 환불 범위에 넣어야 하는 이유는?

**해답**

1. `Number.isNaN(Infinity)`는 `false`이므로 검사를 통과해 `safePage`가 `Infinity`가 된다. `(Infinity - 1) * 10`도 `Infinity`이고, 정수가 아닌 `OFFSET` 값이 DB에 바인딩된다. 오류가 나거나 의도하지 않은 결과가 나올 수 있으며 동작은 드라이버에 따라 다르다. `Number.isFinite()`는 `NaN`, `Infinity`, `-Infinity`를 모두 걸러낸다.
2. 사용자 입장에서는 보고서를 받지 못하면 실패다. 어느 단계에서 실패하든 과금만 남아서는 안 된다.

</details>

---

<a id="ch5-environment-variations"></a>
## 5장. 환경별 변주: 같은 검증 원칙, 다른 환경

> **한 줄 요약**: 신뢰 경계 직후에 검증하고 실패를 표준 형식으로 바꾼다는 원칙은 같고, 환경에 따라 장치와 실패 처리 방식이 달라진다.

앞의 네 장은 같은 원칙을 네 환경에서 구현했다. 아래 표는 그 차이를 한눈에 비교한다.

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| 순수 TypeScript 원형(1장) | 검증 함수와 `DomainHttpError`를 직접 호출하고 `serializeProblem`이 응답을 만든다. | 프레임워크 없이도 규칙이 같음을 보이고, 단위 테스트를 쉽게 만들기 위해서다. |
| NestJS 상품 API(2장) | 클래스 데코레이터(`class-validator`)와 라우트별 `ValidationPipe`로 막는다. 상태 코드는 Nest 예외가 정하고, 중복은 DB의 `UNIQUE` 제약이 최종 방어한다. | 라우트마다 입력 모양이 고정된 CRUD라 선언형 규칙이 읽기 쉽고, 동시 요청의 중복은 DB만 보장할 수 있다. |
| 전역 생명주기(3장) | Zod `strictObject` 스키마와 전역 `@Catch()` 필터를 쓴다. 소유자 식별자는 본문이 아니라 `req.user.id`에서 가져온다. | 미들웨어, 가드, 파이프, 서비스 어디서 던져도 에러 형식을 하나로 맞춰야 하고, 신원은 클라이언트가 지정하면 안 된다. |
| 외부 LLM 응답과 페이지네이션(4장) | 입력이 HTTP 요청이 아니라 외부 문자열이다. 범위를 벗어난 숫자는 `400` 대신 보정하고, 실패하면 차감한 크레딧을 환불한다. | 잘못된 값이 사용자의 입력 실수가 아니라 외부 서비스의 비결정적 출력이고, 돈이 걸려 있어 실패를 되돌려야 한다. |
| 테스트 실행기(Vitest)와 빌드(`tsc`) | 테스트에서는 `design:paramtypes`가 만들어지지 않으므로 `expectedType`과 `@Inject(...)`를 명시한다. DB도 파일 대신 `:memory:`를 쓴다. | `esbuild`가 데코레이터 메타데이터를 방출하지 않고, 테스트는 매번 깨끗한 상태에서 시작해야 하기 때문이다. |

같은 규칙 하나, "제목은 공백을 제거한 뒤 비어 있으면 안 된다"를 네 가지 환경에서 쓰면 다음과 같다. 각 조각은 독립적으로 읽을 수 있다.

```ts
// ① 순수 TypeScript: 직접 검사하고 도메인 에러를 던진다.
function parseTitle(value: unknown): string {
  if (typeof value !== 'string' || value.trim() === '') {
    throw new DomainHttpError(400, 'Bad Request', 'title must be a non-empty string');
  }
  return value.trim();
}

// ② class-validator: 데코레이터가 선언하고, 파이프가 BadRequestException으로 바꾼다.
class TitleDto {
  @Transform(({ value }) => (typeof value === 'string' ? value.trim() : value))
  @IsString()
  @IsNotEmpty()
  title!: string;
}

// ③ Zod: 스키마 값이 선언하고, 실패는 parseWithZodSchema가 errors 배열로 바꾼다.
// trim이 min보다 앞에 있어야 공백뿐인 문자열이 막힌다.
const titleSchema = z.strictObject({ title: z.string().trim().min(1, 'Title is required') });

// ④ 외부 응답: 클라이언트 잘못이 아니므로 HTTP 400이 아니라 도메인 오류로 던지고, 호출부가 환불한다.
function parseExternalTitle(obj: Record<string, unknown>): string {
  if (typeof obj.title !== 'string' || obj.title.trim().length === 0) {
    throw new Error('LLM_SCHEMA_VALIDATION_ERROR: Missing or empty "title"');
  }
  return obj.title.trim();
}
```

실행 환경 설정도 환경별로 달라진다. 같은 모듈을 테스트와 일반 실행에서 다르게 연결하는 예는 다음과 같다.

```ts
// 테스트: 매번 새 인메모리 DB와 고정된 비밀 값을 쓴다.
const testImports = [
  SolutionProductsModule.register(':memory:'),
  LifecycleModule.register({ dbPath: ':memory:', jwtSecret: 'test-secret-'.repeat(4) }),
];

// 일반 실행: 파일 DB를 쓰고, 비밀 값은 환경 변수에서 받는다. 없으면 시작에 실패한다.
const runtimeImports = [
  SolutionProductsModule.register(process.env.PRODUCTS_DB_PATH ?? 'products.db'),
  LifecycleModule.register({
    dbPath: process.env.DB_PATH ?? 'lifecycle.db',
    jwtSecret: process.env.JWT_SECRET ?? '',
  }),
];
```

<details>
<summary><strong>확인 문제</strong></summary>

1. 잘못된 `page` 값은 보정하고 잘못된 `PATCH` 본문은 `400`으로 거절하는 이유는?
2. 같은 `DTO` 코드가 Vitest에서만 검증을 건너뛰는 환경 차이는 무엇인가?

**해답**

1. 페이지 값은 범위를 넘어도 의미를 복구할 수 있고 자원을 바꾸지 않는다. `PATCH` 본문은 잘못된 값을 추측해서 저장하면 데이터가 바뀌므로 클라이언트에 알려야 한다.
2. `esbuild`가 `emitDecoratorMetadata`를 처리하지 않아 `design:paramtypes`가 없다. `expectedType`을 지정하면 `tsc`와 Vitest에서 같게 동작한다.

</details>

---

## 종합 실습: `MiniProductStore`

HTTP와 DB 없이 핵심 규칙만 순수 TypeScript로 구현한다. 1장의 `DomainHttpError`와 별개로 상태 코드만 담는 `ApiError`를 쓴다.

**요구사항** (저장소에는 상품 `#1`, `#2`가 있다)

1. `patch(1, { id: 999, price: 20000 })`처럼 허용 키 밖의 키가 있으면 `400`을 던지고 상품 `#1`을 바꾸지 않는다.
2. `patch(1, { name: null })`은 `400`이다. `patch(1, { price: 23000 })`은 기존 `name`을 유지한 채 `price`만 바꾼다.
3. `list({ minPrice: '' })`와 `list({ sort: 'drop' })`은 `400`으로 거절한다.
4. `patch(1, { sku: 'sku-002' })`처럼 다른 상품과 SKU가 대소문자 무시로 겹치면 `409`다. 삭제된 상품의 SKU도 중복으로 본다.
5. `remove(2)` 뒤에 `patch(2, { price: 1000 })`은 `404`다.
6. `list()`와 `patch()`의 반환값을 바꿔도 저장소 내부 상태는 바뀌지 않는다.

```ts
// src/prototype/mini-store.ts
export class ApiError extends Error {
  constructor(public readonly status: 400 | 404 | 409, message: string) {
    super(message);
  }
}

export interface MiniProduct {
  id: number;
  sku: string;
  name: string;
  price: number;
  deletedAt: string | null;
}

export class MiniProductStore {
  private readonly items = new Map<number, MiniProduct>([
    [1, { id: 1, sku: 'SKU-001', name: '무선 마우스', price: 25000, deletedAt: null }],
    [2, { id: 2, sku: 'SKU-002', name: '기계식 키보드', price: 89000, deletedAt: null }],
  ]);

  list(rawQuery: { minPrice?: string; sort?: string }): MiniProduct[] {
    // TODO 1: rawQuery.minPrice가 빈 문자열, 음수, 비정수이면 400 ApiError를 던지세요.
    //         sort가 'price' 또는 '-price'가 아니면 400 ApiError를 던지세요.
    //         deletedAt === null 인 항목만 복사본으로 필터링하고 정렬해 반환하세요.
    return [];
  }

  patch(id: number, rawBody: unknown): MiniProduct {
    // TODO 2: rawBody가 객체가 아니거나 허용 키('sku' | 'name' | 'price') 밖의 키가 있으면 400을 던지세요.
    // TODO 3: value === undefined는 건너뛰고, value === null, 빈 문자열, 0 이하 정수 price는 400을 던지세요.
    // TODO 4: 대상이 없거나 deletedAt !== null이면 404, 대소문자 무시 SKU가 다른 행과 겹치면 409를 던진 뒤 병합해 저장하세요.
    throw new ApiError(400, 'Not implemented');
  }

  remove(id: number): void {
    const existing = this.items.get(id);
    if (!existing || existing.deletedAt !== null) {
      throw new ApiError(404, `Product ${id} not found`);
    }
    existing.deletedAt = new Date().toISOString();
  }
}
```

<details>
<summary><strong>모범 답안과 채점 기준</strong></summary>

```ts
// src/prototype/mini-store.ts (모범 답안)
export class ApiError extends Error {
  constructor(public readonly status: 400 | 404 | 409, message: string) {
    super(message);
  }
}

export interface MiniProduct {
  id: number;
  sku: string;
  name: string;
  price: number;
  deletedAt: string | null;
}

const ALLOWED_KEYS = new Set(['sku', 'name', 'price']);
const ALLOWED_SORT = new Set(['price', '-price']);

export class MiniProductStore {
  private readonly items = new Map<number, MiniProduct>([
    [1, { id: 1, sku: 'SKU-001', name: '무선 마우스', price: 25000, deletedAt: null }],
    [2, { id: 2, sku: 'SKU-002', name: '기계식 키보드', price: 89000, deletedAt: null }],
  ]);

  list(rawQuery: { minPrice?: string; sort?: string }): MiniProduct[] {
    let minPrice: number | undefined;
    if (rawQuery.minPrice !== undefined) {
      if (rawQuery.minPrice.trim() === '') {
        throw new ApiError(400, 'minPrice must be a valid non-negative integer');
      }
      const parsed = Number(rawQuery.minPrice);
      if (!Number.isInteger(parsed) || parsed < 0) {
        throw new ApiError(400, 'minPrice must be a valid non-negative integer');
      }
      minPrice = parsed;
    }

    if (rawQuery.sort !== undefined && !ALLOWED_SORT.has(rawQuery.sort)) {
      throw new ApiError(400, 'sort must be one of: price, -price');
    }

    const filtered = [...this.items.values()]
      .filter((item) => item.deletedAt === null && (minPrice === undefined || item.price >= minPrice))
      .map((item) => ({ ...item }));

    if (rawQuery.sort === 'price') {
      filtered.sort((a, b) => a.price - b.price || a.id - b.id);
    } else if (rawQuery.sort === '-price') {
      filtered.sort((a, b) => b.price - a.price || a.id - b.id);
    } else {
      filtered.sort((a, b) => a.id - b.id);
    }
    return filtered;
  }

  patch(id: number, rawBody: unknown): MiniProduct {
    if (typeof rawBody !== 'object' || rawBody === null || Array.isArray(rawBody)) {
      throw new ApiError(400, 'Request body must be a JSON object');
    }

    const updates: Partial<Pick<MiniProduct, 'sku' | 'name' | 'price'>> = {};
    for (const [key, value] of Object.entries(rawBody)) {
      if (!ALLOWED_KEYS.has(key)) {
        throw new ApiError(400, `property ${key} should not exist`);
      }
      if (value === undefined) continue;
      if (value === null) {
        throw new ApiError(400, `${key} must not be null`);
      }
      if (key === 'sku' || key === 'name') {
        if (typeof value !== 'string' || value.trim() === '') {
          throw new ApiError(400, `${key} must not be empty`);
        }
        updates[key] = value.trim();
      } else if (key === 'price') {
        if (typeof value !== 'number' || !Number.isInteger(value) || value <= 0) {
          throw new ApiError(400, 'price must be a positive integer');
        }
        updates.price = value;
      }
    }

    const existing = this.items.get(id);
    if (!existing || existing.deletedAt !== null) {
      throw new ApiError(404, `Product ${id} not found`);
    }

    if (updates.sku !== undefined) {
      const targetSku = updates.sku.toLowerCase();
      const dup = [...this.items.values()].some(
        (item) => item.id !== id && item.sku.toLowerCase() === targetSku,
      );
      if (dup) {
        throw new ApiError(409, `Product with SKU '${updates.sku}' already exists`);
      }
    }

    const next: MiniProduct = { ...existing, ...updates };
    this.items.set(id, next);
    return { ...next };
  }

  remove(id: number): void {
    const existing = this.items.get(id);
    if (!existing || existing.deletedAt !== null) {
      throw new ApiError(404, `Product ${id} not found`);
    }
    existing.deletedAt = new Date().toISOString();
  }
}
```

**채점 기준**

| 기준 | 확인할 것 |
| :--- | :--- |
| 검사 순서 | 존재(`404`)나 중복(`409`)보다 먼저 허용 키, `null`, 빈 문자열, 정수 여부(`400`)를 검사한다. 삭제된 행에 잘못된 본문을 보내도 입력 오류가 먼저 드러나야 한다. |
| 스냅샷 격리 | `list()`와 `patch()`가 `{ ...item }` 복사본을 반환해, 호출자가 반환값을 바꿔도 내부 `Map`이 오염되지 않는다. |
| 중복 판정 | `SKU-002`와 `sku-002`를 같은 값으로 보고 `409`를 던지되, 자기 자신(`item.id === id`)의 SKU를 그대로 다시 보낸 경우는 허용한다. |

</details>

---

## 면접 꼬리질문

<details>
<summary><strong>Q1. tsconfig.json에 emitDecoratorMetadata: true를 켰는데도 Vitest에서 ValidationPipe가 DTO 검증을 건너뛰는 원인과 해결책은?</strong></summary>

Vitest가 쓰는 `esbuild`는 `design:paramtypes`를 만들지 않아 `ValidationPipe`가 핸들러 파라미터의 클래스를 모르고 `metatype`이 `Object`가 된다. 파이프에 `expectedType`을 명시하고 생성자 주입에도 `@Inject(Service)`를 쓰면 `tsc`와 `esbuild`에서 같게 동작한다. 잘못된 입력이 `400`이 되는 테스트를 두어야 이 문제를 발견할 수 있다.

</details>

<details>
<summary><strong>Q2. PATCH /products/:id/stock 선언 순서가 :id보다 뒤여도 동작하는데, 라우트 순서는 언제 문제가 되는가?</strong></summary>

`:id`는 경로의 한 구간만 받으므로 `/products/1/stock`은 `:id`에 걸리지 않는다. 순서가 문제가 되는 경우는 같은 메서드에서 구간 수가 같은 `GET /products/summary`와 `GET /products/:id`다. `:id`를 먼저 선언하면 `summary`가 `id`로 해석되어 `ParseIntPipe`가 `400`을 낸다. 고정 경로를 먼저 선언한다.

</details>

<details>
<summary><strong>Q3. adjustStock에서 UPDATE 한 문장이 실패한 뒤 findOne(id)를 다시 호출하는 이유는?</strong></summary>

조건부 `UPDATE`는 상품이 없거나 삭제된 경우와 재고가 부족한 경우 모두 결과 행이 비어 있다. 클라이언트가 둘을 구별하도록 실패했을 때만 `findOne`으로 존재를 확인한다. 없으면 `404`, 있는데 갱신되지 않았으면 `409`다.

</details>

<details>
<summary><strong>Q4. Zod의 z.object() 대신 z.strictObject()를 쓰고 authorId를 스키마에서 빼는 이유는?</strong></summary>

기본 `z.object()`는 모르는 키를 조용히 제거하므로 오타나 권한 필드를 보내도 `400` 없이 통과한다. `z.strictObject()`는 선언하지 않은 키가 있으면 검증 오류를 낸다. `authorId`는 서명을 검증한 `req.user.id`에서만 가져와야 타인의 이름으로 글을 쓰는 위조를 막을 수 있다.

</details>

<details>
<summary><strong>Q5. 409를 위해 먼저 조회하고 저장하면 충분한가?</strong></summary>

충분하지 않다. 조회와 저장 사이에 다른 요청이 끼어들면 둘 다 통과할 수 있다. 최종 보장은 DB의 `UNIQUE` 제약이 하고, 위반 오류를 `409`로 변환한다.

</details>

---

## 선택 치트시트

| 상황 | 선택 | 위치 |
| :--- | :--- | :--- |
| 모르는 속성 거절 (class-validator) | `ValidationPipe({ expectedType, whitelist: true, forbidNonWhitelisted: true, transform: true })` | 2.2 |
| 모르는 속성 거절 (Zod) | `z.strictObject({ ... })` | 3.4 |
| 필수 값의 부분 수정 | `@ValidateIf((_, v) => v !== undefined)`와 `@Transform(trimIfString)` | 2.1 |
| 빈 `PATCH` 본문 차단 | `.refine((d) => d.title !== undefined \|\| d.content !== undefined)` | 3.4 |
| 빈 쿼리 문자열 | `typeof raw !== 'string' \|\| raw.trim() === ''`이면 `400` | 2.2 |
| 동적 정렬 | 고정 표 `SORT_ORDER_BY`와 `Object.hasOwn` | 2.3 |
| 검색어의 `%`, `_` | `LIKE ... ESCAPE '\'` | 2.3 |
| 중복 방지 | `UNIQUE` 제약과 `errcode === 2067` → `409` | 2.3 |
| 수량·잔액 변경 | 조건부 `UPDATE ... RETURNING` 한 문장 | 2.3, 4.2 |
| 소프트 삭제 | 모든 쿼리에 `deleted_at IS NULL`, 대상 없음은 `404` | 2.3 |
| 에러 형식 통일 | 전역 `@Catch()` 필터와 `application/problem+json` | 3.5 |
| 소유 자원 수정 | 가드에서 대상 행의 소유자 확인, 소유자는 `req.user.id`에서만 | 3.3 |
| 외부·LLM 응답 | `unknown`으로 받아 코드 블록 제거 후 필드 검증 | 4.2 |
| 선차감 작업의 실패 | `try ... catch`로 보상 환불, 필요하면 원장과 멱등성 키 | 4.2 |
| 페이지네이션 입력 | `Number.isFinite` 검사 후 `page >= 1`, `pageSize`는 `[1, 100]` | 4.2 |
| 테스트에서 DTO 검증 누락 | `expectedType`과 `@Inject(...)` 명시 | 0.1, 2.2 |
| 환경에 따른 장치 선택 | 환경별 변주 표 | 5장 |
