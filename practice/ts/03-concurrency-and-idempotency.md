# TypeScript (NestJS · PostgreSQL) — 동시성 제어, 멱등 주문 파이프라인 및 장애 격리

> **기준 환경**: TypeScript 5.7+ · Node.js 22+ · NestJS 11 · Prisma 6 · PostgreSQL 17 · Jest 29(ts-jest). DB가 필요한 테스트에는 Docker가 필요하다.
> **선행 원리 노트**: [nodejs-nestjs.md](../../web/nodejs-nestjs.md#acid-transactions-and-cls-propagation) (구획 8) · [02-storage-and-data-pipelines.md](../../cs/systems/02-storage-and-data-pipelines.md#isolation-levels-and-anomalies) (구획 2) · [04-distributed-and-verification.md](../../cs/systems/04-distributed-and-verification.md#circuit-breaker-and-bulkhead-isolation) (구획 2–3)

## 이 문서의 목적

**동시 요청과 클라이언트 재전송이 몰려도 재고와 주문이 어긋나지 않는 주문 파이프라인을 코드로 만들고, 그 이유를 DB 잠금과 트랜잭션 경계로 설명할 수 있게 되는 것이 목적이다.** 한정 수량 상품을 파는 작은 NestJS 주문 서버를 PostgreSQL 위에 만들고, 외부 결제 장애 격리와 관리자 설정 편집까지 같은 원칙으로 비교한다.

| 용도 | 읽는 방법 |
| :--- | :--- |
| 기본기 학습 | 0장부터 순서대로 읽고, 코드를 파일로 옮겨 테스트를 돌린다. |
| 라이브 코딩·면접 대비 | 1장의 순수 TypeScript 원형, 각 장의 "빼면 생기는 일" 표, 종합 실습, 면접 꼬리질문을 읽는다. DB 없이 1장·5장·6장·종합 실습만으로 핵심 설계를 설명할 수 있다. |
| 실무 참고 | [선택 치트시트](#선택-치트시트)에서 상황을 찾아 해당 절로 이동한다. |

**대상 독자**: 프로그래밍과 SQL 경험은 있지만 트랜잭션 잠금, 멱등성, 커넥션 풀을 직접 다뤄 본 적이 없거나 잊은 사람이다. NestJS와 Prisma는 처음이어도 따라올 수 있도록 필요한 부분만 설명한다.

단일 사용자가 순서대로 클릭할 때는 멀쩡하던 주문·결제·설정 API도, 한정 수량 상품(`productId = 2`, 재고 `1`개)에 요청이 몰리거나 모바일 네트워크가 느려 클라이언트가 재전송하면 세 가지로 한꺼번에 무너진다.

- **초과 판매(음수 재고)**: 두 요청이 트랜잭션 안에서 모두 `stock = 1`을 읽고 각자 덮어써, 재고가 1개뿐인 상품이 2건 팔린다.
- **중복 주문과 교착 상태(`40P01`)**: 타임아웃으로 재전송된 같은 주문이 두 번 생성되거나, 장바구니 `[상품 2, 상품 1]` 요청과 `[상품 1, 상품 2]` 요청이 서로의 행 잠금을 기다린다.
- **커넥션 풀 고갈**: DB 커넥션과 행 잠금을 쥔 채 응답이 1~2초 걸리는 외부 결제 API를 기다리면, 결제와 무관한 조회와 로그인 요청까지 커넥션을 얻지 못한다.

### 채용 공고의 문구가 실제로 묻는 것

> `"대용량 동시성 제어(비관적/낙관적 락) 및 트랜잭션 데이터 정합성 보장"`
> `"결제/주문 멱등성(Idempotency) 및 장애 격리"`

이 문구는 위 세 장애를 애플리케이션 메모리의 `if`문이 아니라 **DB 잠금 규약과 트랜잭션 경계 설계**로 막을 수 있는지 묻는다. 코드로 보여 줘야 하는 방어 규칙은 네 가지다.

1. **원자적 재고 차감과 잠금 순서 고정**: 단건 주문은 `WHERE id = ? AND stock >= ?` 조건부 `UPDATE`로 검사와 차감을 한 문장으로 합친다. 다중 품목 번들은 `productId` 오름차순으로 정렬한 뒤 `SELECT ... FOR UPDATE`를 걸어 순환 대기 교착 상태 성립 조건을 구조적으로 배제한다.
2. **트랜잭션 선두 `INSERT`로 멱등성 직렬화**: `findUnique` 선조회는 동시 요청을 막지 못한다. 트랜잭션 첫 문장에서 `Idempotency-Key`를 먼저 `INSERT`해 유니크 인덱스 잠금으로 동시 재전송을 줄 세우고, `P2002` 충돌 시 요청 해시(`requestHash`)를 대조해 불일치면 `422`, 일치하면 기존 주문을 재생한다.
3. **트랜잭션 안에서 외부 네트워크를 기다리지 않기**: 외부 결제·웹훅·이메일 API를 트랜잭션이나 커넥션 점유 구간 안에서 `await`하지 않는다. 예약(짧은 DB 트랜잭션), 외부 결제 호출(커넥션 점유 0ms), 확정 또는 보상 원복(짧은 DB 트랜잭션)으로 쪼갠다.
4. **저경합 편집은 낙관적 락, 풀 세션은 정화**: 관리자 상점 설정처럼 사람이 화면을 오래 열어 두는 작업은 `ETag`와 `If-Match`(`428`/`412`)로 잠금 없이 충돌을 감지하고, 풀에서 빌린 커넥션의 RLS 세션 변수는 사용 뒤 반드시 원래대로 되돌린다.

## 목차

- [0장. 시작하기](#0장-시작하기)
- [1장. 원형: 프레임워크 없이 만드는 동시 주문 파이프라인](#1장-원형-프레임워크-없이-만드는-동시-주문-파이프라인)
- [2장. 단건 재고 차감과 조건부 UPDATE](#2장-단건-재고-차감과-조건부-update)
- [3장. 멱등키 선점과 P2002 재생](#3장-멱등키-선점과-p2002-재생)
- [4장. 번들 주문의 오름차순 FOR UPDATE와 주문 취소](#4장-번들-주문의-오름차순-for-update와-주문-취소)
- [5장. 외부 결제 연동 장애 격리](#5장-외부-결제-연동-장애-격리)
- [6장. 낙관적 락과 일회용 코드와 세션 풀 정화](#6장-낙관적-락과-일회용-코드와-세션-풀-정화)
- [7장. 환경별 변주: 같은 원칙, 다른 환경](#7장-환경별-변주-같은-원칙-다른-환경)
- [종합 실습: `SafeBundleCheckout`](#종합-실습-safebundlecheckout)
- [면접 꼬리질문](#면접-꼬리질문)
- [선택 치트시트](#선택-치트시트)

---

<a id="ch0-getting-started"></a>
## 0장. 시작하기

### 0.1 설정 파일, 검증 명령, 도구가 해 주지 않는 것

```bash
npx @nestjs/cli@11 new order-lab --package-manager npm --skip-git
cd order-lab
```

이 문서의 코드는 다음 구조로 놓는다. 장마다 파일을 하나씩 추가한다.

```text
order-lab/
├── package.json
├── tsconfig.json
├── jest.e2e.json
├── docker-compose.yml
├── .env
├── prisma/schema.prisma              (2장)
├── src/
│   ├── order-items.ts                (1장)
│   ├── prototype.ts                  (1장)
│   ├── prisma.service.ts             (2장)
│   ├── dto/order.dto.ts              (2장)
│   ├── configure-app.ts              (2장)
│   ├── orders.service.ts             (2~4장에서 완성)
│   ├── auth/auth.guard.ts            (4장)
│   ├── orders.controller.ts          (4장)
│   ├── app.module.ts, main.ts        (4장)
│   ├── checkout/mock-infra.ts        (5장)
│   ├── checkout/buggy-checkout.ts    (5장)
│   ├── checkout/hotfix-checkout.ts   (5장)
│   ├── stock.ts                      (2장)
│   ├── web-security.ts               (6장)
│   ├── store-settings.service.ts     (6장)
│   └── exercise/safe-bundle-checkout.ts (종합 실습)
└── test/                             (장마다 테스트 파일)
```

`package.json` (JSON은 주석을 쓸 수 없어 파일 이름을 블록 밖에 적는다.)

```json
{
  "name": "order-lab",
  "private": true,
  "scripts": {
    "typecheck": "tsc --noEmit",
    "test": "jest",
    "test:e2e": "jest --config jest.e2e.json --runInBand",
    "db:up": "docker compose up -d --wait",
    "db:push": "prisma db push",
    "start": "ts-node src/main.ts"
  },
  "dependencies": {
    "@nestjs/common": "^11.0.0",
    "@nestjs/core": "^11.0.0",
    "@nestjs/platform-express": "^11.0.0",
    "@prisma/client": "^6.0.0",
    "class-transformer": "^0.5.1",
    "class-validator": "^0.14.1",
    "reflect-metadata": "^0.2.2",
    "rxjs": "^7.8.1"
  },
  "devDependencies": {
    "@nestjs/testing": "^11.0.0",
    "@types/jest": "^29.5.0",
    "@types/node": "^22.0.0",
    "@types/supertest": "^6.0.0",
    "jest": "^29.7.0",
    "prisma": "^6.0.0",
    "supertest": "^7.0.0",
    "ts-jest": "^29.2.0",
    "ts-node": "^10.9.2",
    "typescript": "^5.7.0"
  },
  "jest": {
    "preset": "ts-jest",
    "testEnvironment": "node",
    "testRegex": "test/.*\\.spec\\.ts$"
  }
}
```

`tsconfig.json`

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "commonjs",
    "moduleResolution": "node",
    "strict": true,
    "experimentalDecorators": true,
    "emitDecoratorMetadata": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "outDir": "dist"
  },
  "include": ["src", "test"]
}
```

`jest.e2e.json`

```json
{
  "preset": "ts-jest",
  "testEnvironment": "node",
  "testRegex": "test/.*\\.e2e-spec\\.ts$",
  "testTimeout": 30000
}
```

```yaml
# docker-compose.yml  (로컬 개발 전용 계정이다. 운영 환경에 쓰지 않는다.)
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: app
      POSTGRES_PASSWORD: app
      POSTGRES_DB: orders
    ports:
      - "55432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d orders"]
      interval: 2s
      timeout: 3s
      retries: 20
```

```dotenv
# .env  (AUTH_SECRET은 `openssl rand -hex 32`로 만든 값을 넣는다. 저장소에 올리지 않는다.)
DATABASE_URL="postgresql://app:app@localhost:55432/orders"
AUTH_SECRET="여기에-직접-만든-값"
```

검증은 아래 순서로 한다. DB가 필요 없는 테스트(`npm test`)와 필요한 테스트(`npm run test:e2e`)가 나뉜다.

```bash
npm install
npx prisma generate     # 2장의 스키마를 만든 뒤 실행한다
npm run typecheck
npm test                # 1장, 5장, 6장, 7장, 종합 실습의 DB 없는 테스트
npm run db:up
npm run db:push
npm run test:e2e        # 2~4장의 PostgreSQL 테스트
```

**도구가 해 주지 않는 것**

- Prisma는 `CHECK (stock >= 0)` 같은 제약을 스키마 파일로 선언하지 못한다. 필요하면 마이그레이션 SQL에 직접 쓴다.
- Prisma는 교착 상태로 롤백된 트랜잭션을 자동으로 재시도하지 않는다. 재시도 정책은 호출하는 쪽이 정한다.
- NestJS는 `ValidationPipe`를 자동으로 켜 주지 않는다. 테스트 앱에도 같은 설정을 직접 적용해야 한다(2.2절의 `configureApp`).
- Prisma의 대화형 트랜잭션(`$transaction(async (tx) => ...)`)은 기본값이 시작 대기 2초, 실행 5초다. 동시 요청이 몰리면 이 값을 넘길 수 있으므로 옵션으로 늘린다(2.3절).
- ts-jest는 타입 오류가 있으면 테스트를 실패시키지만, 프로젝트 전체 타입 검사는 `npm run typecheck`로 따로 돌려야 한다.

### 0.2 용어

| 용어 | 뜻 |
| :--- | :--- |
| 초과 판매 | 재고보다 많은 주문이 성공하는 사고다. |
| TOCTOU | 검사한 시점(Time Of Check)과 사용하는 시점(Time Of Use) 사이에 값이 바뀌는 틈이다. |
| 조건부 원자적 `UPDATE` | `WHERE stock >= 수량`으로 검사하고 `SET stock = stock - 수량`으로 차감하는 일을 한 SQL 문장에 담는 기법이다. |
| 행 잠금 | 한 행을 수정 중인 트랜잭션이 끝날 때까지 다른 트랜잭션이 같은 행을 수정하지 못하게 기다리게 하는 PostgreSQL의 잠금이다. |
| `SELECT ... FOR UPDATE` | 읽으면서 해당 행에 행 잠금을 거는 문장이다. |
| 순환 대기와 `40P01` | 트랜잭션 1이 행 2를 쥔 채 행 1을 기다리고 트랜잭션 2가 행 1을 쥔 채 행 2를 기다리는 상태다. PostgreSQL이 이를 감지해 한쪽을 강제 롤백하며 SQLSTATE `40P01`을 낸다. |
| 멱등키 | 같은 요청을 여러 번 보내도 결과가 한 번만 반영되도록 클라이언트가 붙이는 고유 값(`Idempotency-Key` 헤더)이다. |
| `P2002` | Prisma가 PostgreSQL의 유니크 제약 위반(SQLSTATE `23505`)에 붙이는 오류 코드다. |
| 요청 지문(`requestHash`) | 요청 내용을 SHA-256으로 줄인 값이다. 같은 키로 다른 내용을 보내는 오용을 잡는다. |
| 재생(replay) | 같은 키의 재전송에 첫 요청의 결과를 그대로 돌려주는 동작이다. |
| 커넥션 풀과 풀 고갈 | 미리 맺어 둔 DB 커넥션을 빌려 쓰고 반납하는 저장소가 풀이다. 빌려 간 커넥션이 반납되지 않아 새 요청이 커넥션을 얻지 못하는 상태가 풀 고갈이다. |
| 보상 트랜잭션 | 이미 커밋된 앞 단계를 `ROLLBACK`으로 되돌릴 수 없을 때, 반대 의미의 쓰기를 새 트랜잭션으로 실행해 정합성을 복원하는 패턴이다. |
| 낙관적 동시성 제어 | 읽을 때 잠그지 않고 버전만 받아 둔 뒤, 저장할 때 "내가 읽은 버전 그대로인가"를 확인해 어긋나면 거절하는 전략이다. |
| RLS | 행 단위 보안(Row Level Security)이다. 세션 변수에 담긴 사용자 ID로 볼 수 있는 행을 제한한다. |

<a id="ch1-frameworkless-concurrent-orders"></a>
## 1장. 원형: 프레임워크 없이 만드는 동시 주문 파이프라인

> **한 줄 요약**: NestJS와 Prisma를 걷어 내면 동시 주문 방어는 요청 지문 계산, 멱등키 선점과 재생, `productId` 오름차순 잠금과 재고 예약, 잠금 밖의 외부 결제와 실패 시 보상 원복이라는 네 단계로 줄어든다.

### 1.1 완성 코드

먼저 품목 검증 함수를 만든다. 수량이 `0`, 음수, `NaN`, 소수이거나 같은 상품이 두 번 들어 있는 요청은 이후의 모든 방어를 무너뜨린다. 수량이 음수이면 `stock - (-5)`로 재고가 늘고, 같은 상품이 두 번 들어 있으면 같은 잠금을 자기 자신에게 두 번 요청해 영원히 멈출 수 있다.

```ts
// src/order-items.ts
export interface OrderItem {
  productId: number;
  quantity: number;
}

/** 빈 배열, 정수가 아닌 값, 1 미만 수량, 중복 상품을 거절한다. */
export function isValidItems(items: readonly OrderItem[]): boolean {
  if (items.length === 0) return false;
  const seen = new Set<number>();
  for (const { productId, quantity } of items) {
    if (!Number.isInteger(productId) || productId < 1) return false;
    if (!Number.isInteger(quantity) || quantity < 1) return false;
    if (seen.has(productId)) return false;
    seen.add(productId);
  }
  return true;
}
```

원형 엔진이다. 재고 행은 `stock`(실재고)과 `reserved`(결제 진행 중으로 묶인 수량)를 가지며, 주문 가능한 수량은 `stock - reserved`다. `rowLocks`가 PostgreSQL의 `SELECT ... FOR UPDATE`를 흉내 낸다.

```ts
// src/prototype.ts
import { createHash } from 'node:crypto';
import { isValidItems, type OrderItem } from './order-items';

interface StockRow {
  stock: number;
  reserved: number;
}
interface IdempotencyRecord {
  requestHash: string;
  orderIds?: number[]; // 아직 처리 중이면 비어 있다
}

export class PrototypeOrderEngine {
  private readonly stocks = new Map<number, StockRow>([
    [1, { stock: 5, reserved: 0 }],
    [2, { stock: 1, reserved: 0 }],
  ]);
  private readonly idempotency = new Map<string, IdempotencyRecord>();
  private readonly rowLocks = new Map<number, Promise<void>>();
  private nextOrderId = 1;

  stockOf(productId: number): StockRow | undefined {
    const row = this.stocks.get(productId);
    return row && { ...row };
  }

  // Step ①: 엔드포인트, 사용자, 본문을 묶어 같은 키의 오용을 잡는 지문을 만든다.
  private hashPayload(userId: number | null, items: OrderItem[]): string {
    return createHash('sha256')
      .update(JSON.stringify({ endpoint: 'POST /orders/bundle', userId, items }))
      .digest('hex');
  }

  // 상품 ID 단위 비동기 직렬화 락. DB의 SELECT ... FOR UPDATE 역할을 흉내 낸다.
  // 입력 순서와 무관하게 productId 오름차순으로 잠가야 순환 대기가 생기지 않는다.
  private async withSortedRowLocks<T>(items: OrderItem[], work: () => T): Promise<T> {
    const sorted = [...items].sort((a, b) => a.productId - b.productId);
    const releases: Array<() => void> = [];
    try {
      for (const item of sorted) {
        while (this.rowLocks.has(item.productId)) {
          await this.rowLocks.get(item.productId);
        }
        let release!: () => void;
        const lockPromise = new Promise<void>((resolve) => {
          release = resolve;
        });
        this.rowLocks.set(item.productId, lockPromise);
        releases.push(() => {
          this.rowLocks.delete(item.productId);
          release();
        });
      }
      return work();
    } finally {
      for (const release of releases.reverse()) release();
    }
  }

  async purchaseBundle(
    userId: number | null,
    items: OrderItem[],
    idempotencyKey: string,
    chargePg: () => Promise<boolean>,
  ): Promise<{ status: 201 | 400 | 409 | 422 | 502; orderIds?: number[] }> {
    if (!isValidItems(items)) return { status: 400 };
    const requestHash = this.hashPayload(userId, items);

    // Step ②: 멱등키를 선점하거나, 기존 결과를 재생하거나, 내용이 다르면 422로 막는다.
    // 아래 await 전에 선점한다. JS는 단일 스레드라 get과 set 사이에 다른 요청이 끼어들 수 없다.
    const existing = this.idempotency.get(idempotencyKey);
    if (existing) {
      if (existing.requestHash !== requestHash) return { status: 422 };
      if (existing.orderIds) return { status: 201, orderIds: existing.orderIds };
      return { status: 409 }; // 같은 키의 첫 요청이 아직 처리 중이다
    }
    this.idempotency.set(idempotencyKey, { requestHash });

    // Step ③ (Reserve): 정렬된 잠금 아래에서 가용 재고(stock - reserved)만 짧게 예약한다.
    const reservedOk = await this.withSortedRowLocks(items, () => {
      for (const item of items) {
        const row = this.stocks.get(item.productId);
        if (!row || row.stock - row.reserved < item.quantity) return false;
      }
      for (const item of items) {
        this.stocks.get(item.productId)!.reserved += item.quantity;
      }
      return true;
    });
    if (!reservedOk) {
      this.idempotency.delete(idempotencyKey); // 실패한 키는 남기지 않아 재고 보충 뒤 재시도할 수 있다
      return { status: 409 };
    }

    // Step ④ (Charge): 락을 모두 놓은 상태에서 외부 결제를 호출한다. 예외도 실패로 본다.
    const pgOk = await chargePg().catch(() => false);

    // Step ④ (Finalize / Compensate): 성공하면 실재고를 차감하고, 실패하면 예약만 되돌린다.
    return this.withSortedRowLocks(items, () => {
      for (const item of items) {
        const row = this.stocks.get(item.productId)!;
        if (pgOk) row.stock -= item.quantity;
        row.reserved -= item.quantity;
      }
      if (!pgOk) {
        this.idempotency.delete(idempotencyKey);
        return { status: 502 as const };
      }
      const orderIds = items.map(() => this.nextOrderId++);
      this.idempotency.set(idempotencyKey, { requestHash, orderIds });
      return { status: 201 as const, orderIds };
    });
  }
}
```

이 원형은 DB 버전과 한 가지가 다르다. 처리 중인 같은 키가 다시 들어오면 DB는 먼저 쓴 트랜잭션이 끝날 때까지 기다리게 하지만, 원형은 `409`로 바로 돌려보낸다.

> **용어**: **교차 잠금(Cross-Order Locking)** — 요청 A는 행 1, 행 2 순서로, 요청 B는 행 2, 행 1 순서로 배타 잠금을 잡으려 할 때 서로가 상대방의 해제를 영원히 기다리는 상태다. 모든 트랜잭션이 식별자 오름차순으로만 잠금을 얻으면 대기 그래프에 사이클이 생길 수 없다.

### 1.2 입력 추적 기준선

기준 입력을 하나 고정하고 이후 장에서도 같은 값으로 추적한다.

- **초기 상태**: `productId = 1`은 `stock = 5, reserved = 0`, `productId = 2`는 `stock = 1, reserved = 0`.
- **동시 요청 `T1`**: `Idempotency-Key = "k-bundle-1"`, `items = [{ productId: 2, quantity: 1 }, { productId: 1, quantity: 1 }]`.
- **동시 요청 `T2`**: `Idempotency-Key = "k-bundle-2"`, `items = [{ productId: 1, quantity: 1 }, { productId: 2, quantity: 1 }]`.
- **재시도 요청 `T1_retry`**: `T1`이 끝난 직후 네트워크 타임아웃으로 클라이언트가 같은 키와 같은 품목으로 재전송한 요청.

`T1`이 먼저 잠금 구간에 들어갔다고 가정한 추적이다.

1. `T1`은 `[2, 1]`, `T2`는 `[1, 2]`로 순서가 다르지만 `withSortedRowLocks`가 둘 다 `[1, 2]` 순서로 정렬해 잠금을 요청한다. `T1`이 상품 1을 잠그고 상품 2를 기다리는 동안 `T2`가 상품 2를 쥔 채 상품 1을 기다리는 교착 상태 자체가 열리지 않는다.
2. `T1`이 두 상품을 잠그고 `reserved`를 각각 `1`씩 올린 뒤 잠금을 풀고 결제를 진행한다. 이때 가용 재고(`stock - reserved`)는 상품 1이 `4`, 상품 2가 `0`이다.
3. 뒤이어 잠금을 얻은 `T2`는 상품 2의 가용 재고 `1 - 1 = 0 < 1`을 보고 `409`로 끝난다. `T2`는 키 `k-bundle-2`도 지우므로 재고가 채워진 뒤 재시도할 수 있다.
4. `T1`의 결제가 성공하면 확정 단계에서 상품 1의 `stock`은 `4`, 상품 2의 `stock`은 `0`, 두 상품의 `reserved`는 `0`이 되고 `k-bundle-1`에 `[1, 2]`가 기록된다. 결제가 실패했다면 `reserved`만 `0`으로 돌아가고 키도 지워진다.
5. `T1_retry`는 지문이 같으므로 재고를 건드리지 않고 `201`과 `[1, 2]`를 그대로 돌려준다.

### 1.3 테스트

위 추적과 함정을 그대로 재현한다. 마지막 테스트는 정렬한 잠금이 교차 순서 요청에서도 끝까지 진행함을 보인다.

```ts
// test/prototype.spec.ts
import { PrototypeOrderEngine } from '../src/prototype';

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));
const pay = (ok: boolean) => async () => {
  await sleep(10);
  return ok;
};

describe('PrototypeOrderEngine', () => {
  const t1 = [{ productId: 2, quantity: 1 }, { productId: 1, quantity: 1 }];
  const t2 = [{ productId: 1, quantity: 1 }, { productId: 2, quantity: 1 }];

  it('T1과 T2를 동시에 보내면 한 건만 성공하고, 재전송은 같은 결과를 돌려받는다', async () => {
    const engine = new PrototypeOrderEngine();
    const [r1, r2] = await Promise.all([
      engine.purchaseBundle(1, t1, 'k-bundle-1', pay(true)),
      engine.purchaseBundle(2, t2, 'k-bundle-2', pay(true)),
    ]);
    expect([r1.status, r2.status].sort()).toEqual([201, 409]);
    expect(engine.stockOf(1)).toEqual({ stock: 4, reserved: 0 });
    expect(engine.stockOf(2)).toEqual({ stock: 0, reserved: 0 });

    // 이긴 요청을 같은 키와 같은 품목으로 다시 보낸다.
    const t1Won = r1.status === 201;
    const retry = t1Won
      ? await engine.purchaseBundle(1, t1, 'k-bundle-1', pay(true))
      : await engine.purchaseBundle(2, t2, 'k-bundle-2', pay(true));
    expect(retry).toEqual({ status: 201, orderIds: (t1Won ? r1 : r2).orderIds });
    expect(engine.stockOf(2)).toEqual({ stock: 0, reserved: 0 });
  });

  it('같은 키가 동시에 오면 한 건만 처리하고 나머지는 409', async () => {
    const engine = new PrototypeOrderEngine();
    const items = [{ productId: 1, quantity: 1 }];
    const results = await Promise.all([
      engine.purchaseBundle(1, items, 'dup', pay(true)),
      engine.purchaseBundle(1, items, 'dup', pay(true)),
    ]);
    expect(results.map((r) => r.status).sort()).toEqual([201, 409]);
    expect(engine.stockOf(1)).toEqual({ stock: 4, reserved: 0 });
  });

  it('같은 키에 다른 내용을 보내면 422', async () => {
    const engine = new PrototypeOrderEngine();
    await engine.purchaseBundle(1, [{ productId: 1, quantity: 1 }], 'k', pay(true));
    const r = await engine.purchaseBundle(1, [{ productId: 1, quantity: 2 }], 'k', pay(true));
    expect(r).toEqual({ status: 422 });
  });

  it('결제가 거절되거나 예외가 나면 예약이 원복되고 같은 키로 다시 시도할 수 있다', async () => {
    const engine = new PrototypeOrderEngine();
    const items = [{ productId: 2, quantity: 1 }];
    expect((await engine.purchaseBundle(1, items, 'k', pay(false))).status).toBe(502);
    expect((await engine.purchaseBundle(1, items, 'k', async () => { throw new Error('timeout'); })).status).toBe(502);
    expect(engine.stockOf(2)).toEqual({ stock: 1, reserved: 0 });
    expect((await engine.purchaseBundle(1, items, 'k', pay(true))).status).toBe(201);
  });

  it.each([
    ['빈 배열', []],
    ['수량 0', [{ productId: 1, quantity: 0 }]],
    ['음수 수량', [{ productId: 1, quantity: -5 }]],
    ['소수 수량', [{ productId: 1, quantity: 1.5 }]],
    ['NaN 수량', [{ productId: 1, quantity: Number.NaN }]],
    ['중복 상품', [{ productId: 1, quantity: 1 }, { productId: 1, quantity: 1 }]],
  ])('경계값 거절: %s', async (_name, items) => {
    const engine = new PrototypeOrderEngine();
    expect(await engine.purchaseBundle(1, items, 'k', pay(true))).toEqual({ status: 400 });
    expect(engine.stockOf(1)).toEqual({ stock: 5, reserved: 0 });
  });

  it('교차 순서 요청 여러 건이 교착 없이 끝난다', async () => {
    const engine = new PrototypeOrderEngine();
    const work = Promise.all(
      Array.from({ length: 4 }, (_, i) =>
        engine.purchaseBundle(i, i % 2 ? t1 : t2, `k-${i}`, pay(true)),
      ),
    );
    const outcome = await Promise.race([work.then(() => 'done'), sleep(500).then(() => 'hang')]);
    expect(outcome).toBe('done');
  });
});
```

> 테스트의 재전송 부분은 어느 요청이 이겼는지에 따라 같은 이긴 요청을 다시 보내도록 짰다. 위 추적은 `T1`이 이긴 경우를 설명한 것이다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `isValidItems` 검사 | 음수 수량이 재고를 늘리고, 중복 상품이 같은 잠금을 두 번 요청해 멈춘다. |
| 키 선점을 `await` 앞에 둠 | 같은 키의 두 번째 요청이 빈 값을 보고 중복 처리한다. |
| 잠금 전 `productId` 오름차순 정렬 | 교차 순서 요청이 서로를 영원히 기다린다. |
| 가용 재고 `stock - reserved`로 검사 | 결제 중인 수량이 이중 판매된다. |
| 결제 호출 때 잠금을 놓음 | 느린 결제 동안 같은 상품의 모든 요청이 줄을 선다. |
| `chargePg().catch(() => false)` | 예외가 확정 단계를 건너뛰어 `reserved`가 영구히 묶인다. |
| 실패 시 키 삭제 | 한 번 실패한 키가 영원히 `409`나 `422`를 돌려준다. |

<details>
<summary><strong>확인 문제 (1장): 원형이 키를 기록하는 줄을 <code>withSortedRowLocks</code> 호출보다 앞에 두는 이유는?</strong></summary>

`withSortedRowLocks`는 `await`로 제어를 넘긴다. 키를 먼저 기록하지 않으면 그 사이에 같은 키의 두 번째 요청이 `get`에서 빈 값을 보고 중복 처리한다. 확인 코드와 선점 코드 사이에 `await`가 없어야 JS의 단일 스레드가 그 둘을 원자적으로 만들어 준다.

</details>

<a id="ch2-conditional-update-stock-deduction"></a>
## 2장. 단건 재고 차감과 조건부 UPDATE

> **한 줄 요약**: "재고를 읽고, 검사하고, 계산한 값을 덮어쓰기"는 어긋난다. 검사와 차감을 `UPDATE ... WHERE stock >= 수량` 한 문장으로 합치면 PostgreSQL의 행 잠금이 직렬화를 맡아 준다.

### 2.1 스키마

PostgreSQL 테이블이 동시성 제어를 위해 어떤 열을 제공하는지부터 확인한다. `Order.userId`는 비회원 주문을 허용하려고 선택 값이다. `IdempotencyKey`는 키 문자열을 기본키로 삼고, 단건 주문의 결과는 `orderId`에, 번들 주문의 결과는 `orderIds`에 기록한다. `StoreSetting`은 6장에서 쓴다.

```prisma
// prisma/schema.prisma
generator client {
  provider = "prisma-client-js"
}

datasource db {
  provider = "postgresql"
  url      = env("DATABASE_URL")
}

model User {
  id     Int     @id @default(autoincrement())
  email  String  @unique
  orders Order[]

  @@map("users")
}

model Product {
  id     Int     @id @default(autoincrement())
  name   String
  stock  Int
  orders Order[]

  @@map("products")
}

model Order {
  id         Int       @id @default(autoincrement())
  productId  Int       @map("product_id")
  product    Product   @relation(fields: [productId], references: [id])
  userId     Int?      @map("user_id")
  user       User?     @relation(fields: [userId], references: [id])
  quantity   Int
  status     String    @default("CONFIRMED")
  canceledAt DateTime? @map("canceled_at")
  createdAt  DateTime  @default(now()) @map("created_at")

  @@index([userId, id])
  @@map("orders")
}

model IdempotencyKey {
  key         String   @id
  requestHash String   @map("request_hash")
  orderId     Int?     @map("order_id")
  orderIds    Int[]    @default([]) @map("order_ids")
  createdAt   DateTime @default(now()) @map("created_at")

  @@map("idempotency_keys")
}

model StoreSetting {
  storeId String @id @map("store_id")
  title   String
  version Int    @default(1)

  @@map("store_settings")
}
```

### 2.2 NestJS 기본 배선

Prisma 클라이언트를 NestJS 서비스로 감싼다. 앱이 시작할 때 연결하고 끝날 때 닫는다.

```ts
// src/prisma.service.ts
import { Injectable, OnModuleDestroy, OnModuleInit } from '@nestjs/common';
import { PrismaClient } from '@prisma/client';

@Injectable()
export class PrismaService extends PrismaClient implements OnModuleInit, OnModuleDestroy {
  async onModuleInit(): Promise<void> {
    await this.$connect();
  }

  async onModuleDestroy(): Promise<void> {
    await this.$disconnect();
  }
}
```

요청 본문의 형식은 DTO가 첫 번째로 거른다. 수량이 `0`, 음수, 소수인 요청과 빈 번들, 모르는 필드를 여기서 `400`으로 돌려보낸다.

```ts
// src/dto/order.dto.ts
import { Type } from 'class-transformer';
import { ArrayMaxSize, ArrayMinSize, IsInt, Max, Min, ValidateNested } from 'class-validator';

export class CreateOrderDto {
  @IsInt()
  @Min(1)
  productId!: number;

  @IsInt()
  @Min(1)
  @Max(1000)
  quantity!: number;
}

export class CreateBundleDto {
  @ValidateNested({ each: true })
  @Type(() => CreateOrderDto)
  @ArrayMinSize(1)
  @ArrayMaxSize(20)
  items!: CreateOrderDto[];
}
```

앱과 테스트가 같은 검증 설정을 쓰도록 한 함수로 모은다.

```ts
// src/configure-app.ts
import { INestApplication, ValidationPipe } from '@nestjs/common';

export function configureApp(app: INestApplication): void {
  app.useGlobalPipes(
    new ValidationPipe({
      whitelist: true, // DTO에 없는 필드는 버린다
      forbidNonWhitelisted: true, // 모르는 필드가 오면 400으로 거절한다
      transform: true, // 본문을 DTO 클래스 인스턴스로 바꾼다
    }),
  );
}
```

### 2.3 단건 주문의 조건부 UPDATE

```ts
// src/stock.ts
import { ConflictException, NotFoundException } from '@nestjs/common';
import type { Prisma } from '@prisma/client';

/** 동시 요청이 몰리면 대기 시간이 길어지므로 Prisma 기본값(대기 2초, 실행 5초)보다 넉넉히 둔다. */
export const TX_OPTIONS = { maxWait: 10_000, timeout: 10_000 };

/** 재고가 충분할 때만 차감한다. 반드시 트랜잭션 클라이언트(tx)로 호출한다. */
export async function deductOne(
  tx: Prisma.TransactionClient,
  productId: number,
  quantity: number,
): Promise<void> {
  // 조건부 UPDATE: "재고가 충분하면 줄여라"를 DB 행 잠금과 함께 단일 SQL로 처리한다.
  const { count } = await tx.product.updateMany({
    where: { id: productId, stock: { gte: quantity } },
    data: { stock: { decrement: quantity } },
  });
  if (count === 1) return;

  // 0행이 갱신된 이유가 "상품이 없다"인지 "재고가 모자란다"인지 갈라서 알려 준다.
  const exists = await tx.product.findUnique({ where: { id: productId } });
  if (!exists) throw new NotFoundException(`상품을 찾을 수 없습니다: ${productId}`);
  throw new ConflictException('재고가 부족합니다');
}
```

단건 `OrdersService.create`는 이 함수를 부른 뒤 같은 트랜잭션에서 주문 행을 만든다(4.1절의 완성 파일). 차감과 주문 생성이 한 `$transaction` 블록에 있어야 주문 생성이 실패할 때 차감도 함께 롤백된다.

`productId = 2`의 재고가 `1`일 때 단건 요청 두 건이 동시에 도착하면 다음과 같이 진행된다.

1. 먼저 도착한 트랜잭션이 `UPDATE products SET stock = stock - 1 WHERE id = 2 AND stock >= 1`을 실행하면 해당 행에 배타 잠금이 걸린다.
2. 두 번째 트랜잭션이 같은 문장을 실행하면 첫 번째가 끝날 때까지 기다린다.
3. 첫 번째가 `stock = 0`으로 커밋하면 두 번째는 PostgreSQL의 기본 격리 수준(`READ COMMITTED`)에서 커밋된 최신 행으로 `WHERE`를 다시 평가한다. `stock >= 1`이 거짓이므로 `count`는 `0`이다.
4. `count === 0`이므로 `findUnique`로 상품 존재 여부를 확인하고, 존재하면 `409`를 던진다. 상품이 없으면 `404`다.

> **용어**: **조건부 원자적 `UPDATE`** — "재고가 `quantity` 이상인지 확인하는 조건(`WHERE stock >= qty`)"과 "차감하는 쓰기(`SET stock = stock - qty`)"를 하나의 SQL 문장으로 묶어 검사 시점과 사용 시점 사이의 틈(TOCTOU)을 제거하는 기법이다.

`updateMany`를 쓰는 이유는 `count`로 갱신된 행 수를 바로 얻기 위해서다. Prisma 5 이후에는 `product.update`의 `where`에도 고유 키 외의 조건을 함께 줄 수 있지만, 일치하는 행이 없으면 `count` 대신 예외를 던진다. 단건 방식은 품목이 하나일 때는 충분하다. 품목 두 개 이상을 묶는 번들 주문에서의 잠금 순서와 `Idempotency-Key` 재전송은 4장과 3장이 맡는다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `where`의 `stock: { gte: quantity }` | 먼저 `findUnique`로 읽어 검사하는 구조가 되어, 두 요청이 모두 `stock = 1`을 읽은 뒤 `decrement`를 각각 실행해 재고가 `-1`이 된다. |
| `decrement` 연산자 | 읽어 온 `stock - quantity`를 덮어쓰면 다른 트랜잭션의 차감이 사라진다(갱신 손실). |
| `count === 1` 확인 | 0행이 갱신되어도 성공으로 오해하고 주문을 만든다. |
| `tx` 클라이언트 사용 | 트랜잭션 밖의 별도 커넥션에서 실행되어 롤백과 함께 되돌려지지 않는다. |
| `TX_OPTIONS`의 넉넉한 대기 시간 | 동시 50건처럼 요청이 몰릴 때 트랜잭션 시작 대기가 기본값을 넘겨 `P2028` 같은 오류로 실패할 수 있다. |

### 2.4 오답 해부

읽고, 검사하고, 계산한 값을 덮어쓰는 방식이다. `beforeWrite` 훅은 테스트에서 두 트랜잭션이 모두 읽은 뒤에 쓰도록 순서를 고정하기 위한 장치다.

```ts
// test/support/buggy-stock.ts — ❌ 잘못된 코드: 읽은 값으로 검사하고 계산한 값을 덮어써 초과 판매가 은폐된다.
import { ConflictException } from '@nestjs/common';
import type { PrismaClient } from '@prisma/client';

export async function buggyDecrement(
  prisma: PrismaClient,
  productId: number,
  quantity: number,
  beforeWrite: () => Promise<void> = async () => {},
) {
  return prisma.$transaction(async (tx) => {
    const product = await tx.product.findUnique({ where: { id: productId } });
    if (!product || product.stock < quantity) {
      throw new ConflictException('재고가 부족합니다');
    }
    await beforeWrite();
    await tx.product.update({
      where: { id: productId },
      data: { stock: product.stock - quantity },
    });
    return tx.order.create({ data: { productId, quantity } });
  });
}
```

장애 타임라인은 다음과 같다(`productId = 2, stock = 1`에 `T1(qty=1)`, `T2(qty=1)`이 동시에 도착).

- `t0`: `READ COMMITTED`에서 `T1`과 `T2`가 모두 `findUnique`로 `stock = 1`을 읽는다.
- `t1`: 두 트랜잭션 모두 애플리케이션 조건문 `1 < 1`이 거짓이라 통과한다.
- `t2`: `T1`이 `stock = 0`으로 `update`하고 커밋한다. `T2`도 자기 메모리에 남아 있던 `1 - 1 = 0`으로 `update`하고 커밋한다. 재고가 1개인 상품에 주문 2건이 생기고 최종 재고는 `0`으로 남아 **초과 판매가 은폐**된다.

### 2.5 함정을 재현하는 테스트

테스트 보조 코드다. `latch(n)`은 `n`개의 호출이 모두 도착해야 열리는 관문이고, `resetDb`는 모든 테이블을 비우고 기본 데이터를 넣는다.

```ts
// test/support/latch.ts
export function latch(count: number): () => Promise<void> {
  let arrived = 0;
  let open!: () => void;
  const opened = new Promise<void>((resolve) => {
    open = resolve;
  });
  return () => {
    arrived += 1;
    if (arrived === count) open();
    return opened;
  };
}
```

```ts
// test/support/db.ts
import type { PrismaClient } from '@prisma/client';

/** 모든 테이블을 비우고 기본 데이터를 넣는다. stocks는 [상품 1 재고, 상품 2 재고]다. */
export async function resetDb(prisma: PrismaClient, stocks: [number, number] = [10, 10]): Promise<void> {
  await prisma.$executeRawUnsafe(
    'TRUNCATE orders, idempotency_keys, products, users, store_settings RESTART IDENTITY CASCADE',
  );
  await prisma.user.createMany({
    data: [{ email: 'alice@example.com' }, { email: 'bob@example.com' }], // id 1, 2
  });
  await prisma.product.createMany({
    data: [
      { name: 'A', stock: stocks[0] }, // id 1
      { name: 'B', stock: stocks[1] }, // id 2
    ],
  });
}
```

```ts
// test/stock.e2e-spec.ts
import { ConflictException } from '@nestjs/common';
import { PrismaClient } from '@prisma/client';
import { TX_OPTIONS, deductOne } from '../src/stock';
import { buggyDecrement } from './support/buggy-stock';
import { resetDb } from './support/db';
import { latch } from './support/latch';

const prisma = new PrismaClient();
afterAll(() => prisma.$disconnect());

describe('조건부 UPDATE', () => {
  it('재고 1개에 동시 20건 → 정확히 1건 성공, 19건 409, 최종 재고 0', async () => {
    await resetDb(prisma, [10, 1]);
    const results = await Promise.allSettled(
      Array.from({ length: 20 }, () => prisma.$transaction((tx) => deductOne(tx, 2, 1), TX_OPTIONS)),
    );
    expect(results.filter((r) => r.status === 'fulfilled')).toHaveLength(1);
    const conflicts = results.filter(
      (r) => r.status === 'rejected' && r.reason instanceof ConflictException,
    );
    expect(conflicts).toHaveLength(19);
    expect((await prisma.product.findUniqueOrThrow({ where: { id: 2 } })).stock).toBe(0);
  });

  it('없는 상품은 404 계열 오류다', async () => {
    await resetDb(prisma);
    await expect(prisma.$transaction((tx) => deductOne(tx, 999, 1))).rejects.toThrow('상품을 찾을 수 없습니다');
  });
});

describe('오답 재현: 읽고 덮어쓰기', () => {
  it('두 트랜잭션이 모두 stock = 1을 읽으면 둘 다 성공해 초과 판매가 된다', async () => {
    await resetDb(prisma, [10, 1]);
    const bothRead = latch(2);
    const results = await Promise.allSettled([
      buggyDecrement(prisma, 2, 1, bothRead),
      buggyDecrement(prisma, 2, 1, bothRead),
    ]);
    expect(results.every((r) => r.status === 'fulfilled')).toBe(true); // 재고 1개인데 2건 성공
    expect((await prisma.product.findUniqueOrThrow({ where: { id: 2 } })).stock).toBe(0); // 초과 판매가 0으로 가려진다
    expect(await prisma.order.count()).toBe(2);
  });
});
```

<details>
<summary><strong>확인 문제 (2장): 위 오답은 최종 재고가 <code>-1</code>이 아니라 <code>0</code>이다. 그런데도 왜 초과 판매인가?</strong></summary>

두 트랜잭션이 모두 `stock - 1 = 0`을 계산해 덮어썼기 때문에 값이 `-1`이 되지 않고 `0`으로 보일 뿐이다. 실제로는 재고 1개에 주문 2건이 성공했으므로 한 건은 팔 물건이 없다. 결과 값이 정상 범위에 있어도 성공 건수와 재고 변화량이 맞지 않으면 초과 판매다.

</details>

<a id="ch3-idempotency-key-and-p2002-replay"></a>
## 3장. 멱등키 선점과 P2002 재생

> **한 줄 요약**: 트랜잭션의 첫 문장에서 `Idempotency-Key`를 `INSERT`하면 PostgreSQL의 유니크 인덱스가 동시 재전송을 줄 세우고, 충돌한 요청은 지문을 대조해 첫 결과를 재생하거나 `422`로 거절한다.

### 3.1 선점과 재생 코드

모바일 클라이언트는 응답이 늦으면 같은 요청을 다시 보낸다. 서버가 중복을 알아보도록 클라이언트가 `Idempotency-Key`를 붙인다. 서버는 이 키를 트랜잭션의 맨 앞에서 `INSERT`한다. 같은 키가 동시에 오면 PostgreSQL은 나중 `INSERT`를 먼저 쓴 트랜잭션이 끝날 때까지 기다리게 한다. 먼저 쓴 쪽이 커밋하면 나중 쪽은 유니크 위반(`P2002`)을 받고, 롤백하면 자기 `INSERT`가 성공한다.

아래는 `OrdersService`(4.1절의 완성 파일) 중 멱등 처리에 해당하는 부분이다.

```ts
// src/orders.service.ts (발췌) — 단건 주문의 멱등키 선점과 P2002 재생
async create(dto: CreateOrderDto, idempotencyKey?: string, userId?: number) {
  const { productId, quantity } = dto;
  const requestHash = this.hashRequest({
    endpoint: 'POST /orders',
    userId: userId ?? null,
    productId,
    quantity,
  });

  try {
    return await this.prisma.$transaction(async (tx) => {
      // 1. 키를 트랜잭션 맨 앞에서 INSERT하여 DB 유니크 인덱스로 동시 요청을 직렬화한다.
      if (idempotencyKey) {
        await tx.idempotencyKey.create({ data: { key: idempotencyKey, requestHash } });
      }

      // 2. 조건부 UPDATE로 재고를 차감한다. 재고가 모자라면 예외가 키 INSERT까지 롤백한다.
      await deductOne(tx, productId, quantity);

      const order = await tx.order.create({
        data: { productId, quantity, userId: userId ?? null },
      });

      if (idempotencyKey) {
        await tx.idempotencyKey.update({
          where: { key: idempotencyKey },
          data: { orderId: order.id },
        });
      }
      return order;
    }, TX_OPTIONS);
  } catch (err) {
    // P2002: 고유 제약 위반. 같은 키의 첫 번째 트랜잭션이 커밋을 끝냈다.
    if (idempotencyKey && err instanceof Prisma.PrismaClientKnownRequestError && err.code === 'P2002') {
      return this.replay(idempotencyKey, requestHash);
    }
    throw err;
  }
}
```

요청 지문 계산, 저장된 기록 검증(`422`), 단건과 번들의 재생 헬퍼는 다음과 같다.

```ts
// src/orders.service.ts (발췌) — 요청 지문 대조(422)와 단건/번들 재생
private hashRequest(payload: unknown): string {
  return createHash('sha256').update(JSON.stringify(payload)).digest('hex');
}

private async verifyIdempotencyRecord(key: string, requestHash: string) {
  const saved = await this.prisma.idempotencyKey.findUniqueOrThrow({ where: { key } });
  if (saved.requestHash !== requestHash) {
    throw new UnprocessableEntityException('같은 Idempotency-Key로 다른 요청을 보냈습니다');
  }
  return saved;
}

// 멱등 요청 재생: 첫 요청의 결과를 그대로 반환하며 새 주문을 생성하지 않는다.
private async replay(key: string, requestHash: string) {
  const saved = await this.verifyIdempotencyRecord(key, requestHash);
  if (saved.orderId === null) {
    throw new ConflictException('이전 요청이 아직 처리 중입니다');
  }
  return this.prisma.order.findUniqueOrThrow({ where: { id: saved.orderId } });
}

private async replayBundle(key: string, requestHash: string) {
  const saved = await this.verifyIdempotencyRecord(key, requestHash);
  if (saved.orderIds.length === 0) {
    throw new ConflictException('이전 요청이 아직 처리 중입니다');
  }
  const orders = await this.prisma.order.findMany({
    where: { id: { in: saved.orderIds } },
  });
  const byId = new Map(orders.map((o) => [o.id, o]));
  return saved.orderIds.map((id) => byId.get(id)!);
}
```

`P2002`를 잡는 `catch`는 `$transaction` 바깥에 있다. 실패한 트랜잭션은 이미 중단되어 있어 그 안에서 조회하면 PostgreSQL이 모든 문장을 거부하므로, 재생 조회는 일반 클라이언트(`this.prisma`)로 한다.

### 3.2 추적

기준 시나리오에서 `T1`과 `T1_retry`가 같은 순간에 `"k-bundle-1"`을 들고 도착한다고 하자.

1. `T1`이 `INSERT INTO idempotency_keys (key, ...) VALUES ('k-bundle-1', ...)`을 실행한다. 아직 커밋되지 않았더라도 PostgreSQL은 기본키(`key`) 인덱스에 이 값이 들어갈 자리를 차지한다.
2. 바로 뒤에 들어온 `T1_retry`는 같은 `key`를 `INSERT`하려다 `T1`이 커밋하거나 롤백할 때까지 DB 엔진 안에서 기다린다.
3. `T1`이 주문을 만들고 `orderIds`를 기록한 뒤 `COMMIT`하면, 기다리던 `T1_retry`는 즉시 유니크 위반(`P2002`)을 받고 트랜잭션을 빠져나온다.
4. `catch` 블록이 `replayBundle`을 호출하고, `verifyIdempotencyRecord`가 저장된 `requestHash`와 현재 요청의 해시를 대조한다. 같으면 저장된 `orderIds` 순서 그대로 기존 주문 배열을 반환한다. 클라이언트가 실수로 다른 수량이나 다른 사용자 토큰으로 같은 키를 재사용했으면 `422 UnprocessableEntityException`으로 거부한다.

`T1`이 중간에 `409`로 롤백되면 키 행도 함께 사라진다. 그러면 기다리던 `T1_retry`의 `INSERT`가 성공하고 자기 차례로 재고를 검사한다. 실패한 요청이 키를 남겨 이후의 정상 요청을 막는 일은 생기지 않는다.

> **용어**: **`P2002` (Unique Constraint Violation)** — Prisma가 PostgreSQL의 유니크 인덱스 충돌을 감싸 던지는 알려진 요청 오류 코드다. 트랜잭션 맨 앞에서 `INSERT`를 먼저 실행하면 별도의 분산 락 없이도 PostgreSQL의 기본키 인덱스 잠금이 동시 중복 요청을 한 줄로 세워 준다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 트랜잭션 첫 문장의 `INSERT` | 선조회(`findUnique`)로 중복을 확인하면 두 요청이 모두 "없음"을 보고 통과한다. |
| 키 생성과 비즈니스 로직을 한 트랜잭션에 묶음 | 재고 부족으로 롤백될 때 키가 남아, 재고를 보충한 뒤에도 같은 키가 영원히 막힌다. |
| `requestHash`에 `endpoint`와 `userId` 포함 | 키는 전역 기본키이므로 다른 사용자가 같은 키 문자열과 같은 품목을 보내면 첫 사용자의 주문이 그대로 재생되어 노출된다. 지문에 사용자가 들어 있으면 `422`로 막힌다. |
| `replayBundle`의 `byId` 맵 | `findMany`는 정렬을 보장하지 않아 재생 응답의 순서가 첫 응답과 달라질 수 있다. |
| `orderId`, `orderIds` 비어 있음 검사 | 키만 커밋하고 처리를 이어 가는 구조로 바뀌면 `findUniqueOrThrow({ id: null })`처럼 의미 없는 조회가 나간다. `409`(처리 중)로 막아 둔다. |
| `P2002`를 트랜잭션 밖에서 잡음 | 실패한 트랜잭션 안에서 조회하면 PostgreSQL이 "중단된 트랜잭션"이라며 모든 문장을 거부한다. |

### 3.3 오답 해부

키를 트랜잭션 밖에서 먼저 조회하고, 지문을 저장하지 않는 방식이다. `afterLookup` 훅은 두 요청이 조회를 마친 뒤에 진행하도록 순서를 고정한다.

```ts
// test/support/buggy-idempotent.ts — ❌ 잘못된 코드: 트랜잭션 밖 선조회로 중복을 막고 요청 지문을 비교하지 않는다.
import type { PrismaClient } from '@prisma/client';

export async function buggyIdempotentCreate(
  prisma: PrismaClient,
  dto: { productId: number; quantity: number },
  key: string,
  afterLookup: () => Promise<void> = async () => {},
) {
  const existing = await prisma.idempotencyKey.findUnique({ where: { key } });
  if (existing?.orderId) {
    return prisma.order.findUniqueOrThrow({ where: { id: existing.orderId } });
  }
  await afterLookup();
  return prisma.$transaction(async (tx) => {
    const order = await tx.order.create({ data: { productId: dto.productId, quantity: dto.quantity } });
    await tx.idempotencyKey.create({ data: { key, requestHash: '', orderId: order.id } });
    return order;
  });
}
```

장애 타임라인은 다음과 같다(`Idempotency-Key = "k1"`로 동시 2건이 도착하고, 이후 다른 본문이 재전송된다).

- `t0`: `T1`과 `T1_retry`가 트랜잭션 밖 `findUnique`에서 모두 `null`을 받는다.
- `t1`: 두 트랜잭션이 각자 주문을 만든다. 먼저 커밋한 쪽이 키를 차지하고, 다른 쪽은 `idempotencyKey.create`에서 `P2002`로 터져 `500`을 낸다. 주문 생성과 키 생성이 같은 트랜잭션이므로 터진 쪽의 주문도 함께 롤백되어 주문은 1건만 남는다. 그러나 클라이언트는 재전송에 성공 응답을 받지 못한다.
- `t2`: 클라이언트가 실수로 `"k1"`을 다른 수량 주문(`quantity: 99`)에 재사용해도, `requestHash` 비교가 없으면 조용히 옛 주문(`quantity: 1`)을 돌려주어 오작동을 숨긴다.

```ts
// test/idempotency-trap.e2e-spec.ts
import { PrismaClient } from '@prisma/client';
import { buggyIdempotentCreate } from './support/buggy-idempotent';
import { resetDb } from './support/db';
import { latch } from './support/latch';

const prisma = new PrismaClient();
beforeEach(() => resetDb(prisma));
afterAll(() => prisma.$disconnect());

describe('선조회 방식의 오답', () => {
  it('동시 재전송은 한 건이 오류로 끝나고, 주문은 한 건만 남는다', async () => {
    const bothLooked = latch(2);
    const dto = { productId: 1, quantity: 1 };
    const results = await Promise.allSettled([
      buggyIdempotentCreate(prisma, dto, 'k1', bothLooked),
      buggyIdempotentCreate(prisma, dto, 'k1', bothLooked),
    ]);
    expect(results.filter((r) => r.status === 'fulfilled')).toHaveLength(1);
    expect(results.filter((r) => r.status === 'rejected')).toHaveLength(1); // P2002가 500으로 새어 나간다
    expect(await prisma.order.count()).toBe(1);
  });

  it('같은 키에 다른 수량을 보내도 옛 주문이 조용히 돌아온다', async () => {
    const first = await buggyIdempotentCreate(prisma, { productId: 1, quantity: 1 }, 'k2');
    const second = await buggyIdempotentCreate(prisma, { productId: 1, quantity: 99 }, 'k2');
    expect(second.id).toBe(first.id);
    expect(second.quantity).toBe(1); // 99를 요청했지만 1이 돌아온다
  });
});
```

방어 코드의 동작(동시 20건 재생, `422`, 롤백된 키의 재사용)은 서비스를 조립한 뒤 4.5절의 테스트에서 확인한다.

<details>
<summary><strong>확인 문제 (3장): 멱등키 <code>INSERT</code> 직후 재고 부족(<code>409</code>)이 발생하면 그 키는 영구히 <code>idempotency_keys</code>에 남아 다음 정상 주문을 막을까?</strong></summary>

남지 않는다. 키 `INSERT`가 같은 `$transaction` 블록 안에 있으므로, 뒤이어 `ConflictException('재고가 부족합니다')`나 `NotFoundException`이 던져지면 PostgreSQL이 트랜잭션 전체를 `ROLLBACK`하면서 삽입했던 키 행도 함께 지운다. 그래서 재고가 채워진 뒤 클라이언트가 같은 요청을 다시 시도할 수 있다. 반대로 `P2002`가 났다는 것은 같은 키를 쓴 선행 트랜잭션이 이미 `COMMIT`을 끝냈다는 뜻이다.

</details>

<a id="ch4-ordered-for-update-bundle-cancel"></a>
## 4장. 번들 주문의 오름차순 FOR UPDATE와 주문 취소

> **한 줄 요약**: 여러 상품을 한 번에 잠글 때는 모든 트랜잭션이 `productId` 오름차순으로만 잠가 교착 상태의 순환 대기 조건을 구조적으로 배제하고, 상태를 바꾸는 취소는 주문 행을 `FOR UPDATE`로 잠가 재고가 두 번 복구되지 않게 한다.

### 4.1 서비스 완성 파일

요청 A가 `[상품 2, 상품 1]`, 요청 B가 `[상품 1, 상품 2]` 순서로 행을 잠그면, A는 2를 쥔 채 1을 기다리고 B는 1을 쥔 채 2를 기다리는 교착 상태가 생긴다. 모든 요청이 "낮은 ID부터"만 잠그면 이런 순환은 만들어질 수 없다. 아래가 단건, 번들, 취소를 모두 담은 `OrdersService`의 완성 파일이다.

```ts
// src/orders.service.ts
import { createHash } from 'node:crypto';
import {
  BadRequestException,
  ConflictException,
  ForbiddenException,
  Injectable,
  NotFoundException,
  UnprocessableEntityException,
} from '@nestjs/common';
import { Prisma } from '@prisma/client';
import type { CreateOrderDto } from './dto/order.dto';
import { isValidItems } from './order-items';
import { PrismaService } from './prisma.service';
import { TX_OPTIONS, deductOne } from './stock';

export const ORDER_STATUS = { CONFIRMED: 'CONFIRMED', CANCELED: 'CANCELED' } as const;

@Injectable()
export class OrdersService {
  constructor(private readonly prisma: PrismaService) {}

  // 단건 주문: 멱등키 선점 → 조건부 UPDATE → 주문 생성 → 결과 기록 (3장 발췌와 같다)
  async create(dto: CreateOrderDto, idempotencyKey?: string, userId?: number) {
    if (!isValidItems([dto])) throw new BadRequestException('품목이 올바르지 않습니다');
    const { productId, quantity } = dto;
    const requestHash = this.hashRequest({
      endpoint: 'POST /orders',
      userId: userId ?? null,
      productId,
      quantity,
    });

    try {
      return await this.prisma.$transaction(async (tx) => {
        if (idempotencyKey) {
          await tx.idempotencyKey.create({ data: { key: idempotencyKey, requestHash } });
        }
        await deductOne(tx, productId, quantity);
        const order = await tx.order.create({
          data: { productId, quantity, userId: userId ?? null },
        });
        if (idempotencyKey) {
          await tx.idempotencyKey.update({
            where: { key: idempotencyKey },
            data: { orderId: order.id },
          });
        }
        return order;
      }, TX_OPTIONS);
    } catch (err) {
      if (idempotencyKey && this.isDuplicateKey(err)) {
        return this.replay(idempotencyKey, requestHash);
      }
      throw err;
    }
  }

  // 번들 주문: 멱등키 선점 → productId 오름차순 FOR UPDATE → 차감과 주문 생성 → 결과 기록
  async createBundle(items: CreateOrderDto[], idempotencyKey?: string, userId?: number) {
    if (!isValidItems(items)) throw new BadRequestException('품목이 올바르지 않습니다');
    const requestHash = this.hashRequest({
      endpoint: 'POST /orders/bundle',
      userId: userId ?? null,
      items,
    });

    try {
      return await this.prisma.$transaction(async (tx) => {
        if (idempotencyKey) {
          await tx.idempotencyKey.create({ data: { key: idempotencyKey, requestHash } });
        }

        const orders = [];
        // 데드락 방지: 모든 트랜잭션이 항상 같은 순서(productId 오름차순)로 잠금을 얻도록 정렬한다.
        const sorted = [...items].sort((a, b) => a.productId - b.productId);

        for (const item of sorted) {
          // 반드시 트랜잭션 클라이언트(tx)를 사용해 FOR UPDATE로 잠근다.
          const [product] = await tx.$queryRaw<{ id: number; stock: number }[]>`
            SELECT id, stock FROM products WHERE id = ${item.productId} FOR UPDATE`;

          if (!product) throw new NotFoundException(`상품을 찾을 수 없습니다: ${item.productId}`);
          if (product.stock < item.quantity) throw new ConflictException('재고가 부족합니다');

          await tx.product.update({
            where: { id: item.productId },
            data: { stock: product.stock - item.quantity },
          });
          orders.push(
            await tx.order.create({
              data: { productId: item.productId, quantity: item.quantity, userId: userId ?? null },
            }),
          );
        }

        if (idempotencyKey) {
          await tx.idempotencyKey.update({
            where: { key: idempotencyKey },
            data: { orderIds: orders.map((o) => o.id) },
          });
        }
        return orders;
      }, TX_OPTIONS);
    } catch (err) {
      if (idempotencyKey && this.isDuplicateKey(err)) {
        return this.replayBundle(idempotencyKey, requestHash);
      }
      throw err;
    }
  }

  async cancel(orderId: number, userId: number) {
    return this.prisma.$transaction(async (tx) => {
      // 지우면: 동시 취소 요청이 모두 status === 'CONFIRMED'를 읽고 재고를 2회 이상 복구한다.
      const [locked] = await tx.$queryRaw<
        { id: number; product_id: number; user_id: number | null; quantity: number; status: string }[]
      >`SELECT id, product_id, user_id, quantity, status FROM orders WHERE id = ${orderId} FOR UPDATE`;

      if (!locked) {
        throw new NotFoundException(`주문을 찾을 수 없습니다: ${orderId}`);
      }
      if (locked.user_id !== userId) {
        throw new ForbiddenException('본인의 주문만 취소할 수 있습니다');
      }
      if (locked.status !== ORDER_STATUS.CONFIRMED) {
        throw new ConflictException('이미 취소된 주문입니다');
      }

      const canceled = await tx.order.update({
        where: { id: orderId },
        data: { status: ORDER_STATUS.CANCELED, canceledAt: new Date() },
      });
      await tx.product.update({
        where: { id: locked.product_id },
        data: { stock: { increment: locked.quantity } },
      });
      return canceled;
    }, TX_OPTIONS);
  }

  private isDuplicateKey(err: unknown): boolean {
    return err instanceof Prisma.PrismaClientKnownRequestError && err.code === 'P2002';
  }

  private hashRequest(payload: unknown): string {
    return createHash('sha256').update(JSON.stringify(payload)).digest('hex');
  }

  private async verifyIdempotencyRecord(key: string, requestHash: string) {
    const saved = await this.prisma.idempotencyKey.findUniqueOrThrow({ where: { key } });
    if (saved.requestHash !== requestHash) {
      throw new UnprocessableEntityException('같은 Idempotency-Key로 다른 요청을 보냈습니다');
    }
    return saved;
  }

  // 멱등 요청 재생: 첫 요청의 결과를 그대로 반환하며 새 주문을 생성하지 않는다.
  private async replay(key: string, requestHash: string) {
    const saved = await this.verifyIdempotencyRecord(key, requestHash);
    if (saved.orderId === null) {
      throw new ConflictException('이전 요청이 아직 처리 중입니다');
    }
    return this.prisma.order.findUniqueOrThrow({ where: { id: saved.orderId } });
  }

  private async replayBundle(key: string, requestHash: string) {
    const saved = await this.verifyIdempotencyRecord(key, requestHash);
    if (saved.orderIds.length === 0) {
      throw new ConflictException('이전 요청이 아직 처리 중입니다');
    }
    const orders = await this.prisma.order.findMany({
      where: { id: { in: saved.orderIds } },
    });
    const byId = new Map(orders.map((o) => [o.id, o]));
    return saved.orderIds.map((id) => byId.get(id)!);
  }
}
```

번들 주문의 응답은 요청한 순서가 아니라 `productId` 오름차순이다. 클라이언트가 순서에 의존한다면 응답의 `productId`로 짝을 맞춘다.

### 4.2 추적

기준 입력 `T1([2, 1])`과 `T2([1, 2])`가 키 없이 동시에 `createBundle`에 들어오고, 재고가 상품 1은 `5`, 상품 2는 `1`일 때의 추적이다.

1. 두 요청 모두 `sorted`에 의해 `productId = 1`을 먼저 `FOR UPDATE`하고 그다음 `productId = 2`를 `FOR UPDATE`한다. `T1`이 먼저 `id = 1` 행을 잠그면 `T2`는 그 앞에서 기다린다.
2. `T1`이 `id = 2`의 재고 `1`을 확인하고 두 상품을 차감한 뒤 커밋한다(상품 1은 `4`, 상품 2는 `0`).
3. 깨어난 `T2`는 상품 1을 잠그고 차감하지만, 상품 2의 `stock = 0 < 1`을 보고 `409 ConflictException`을 던진다. 트랜잭션 전체가 롤백되어 상품 1은 `4`로 남는다.

취소도 같은 방식이다. `cancel`이 `orders` 행을 `FOR UPDATE`로 잠그므로, 같은 주문의 취소 버튼이 동시에 20번 눌려도 첫 요청만 `CONFIRMED`에서 `CANCELED`로 바꾸고 재고를 복구(`increment`)한다. 나머지 19건은 잠금이 풀린 뒤 `status`가 이미 `CANCELED`임을 읽고 `409`로 끝난다.

> **용어**: **순환 대기(Circular Wait)와 `40P01`** — 트랜잭션 1이 행 2를 쥔 채 행 1을 기다리고 트랜잭션 2가 행 1을 쥔 채 행 2를 기다릴 때, PostgreSQL 데드락 감지기가 이를 감지해 트랜잭션 하나를 강제 롤백하며 던지는 SQLSTATE 오류 코드다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `sorted` 오름차순 정렬 | `for (const item of items)`로 돌면 교차 순서 번들 요청에서 PostgreSQL이 `40P01`로 한쪽을 강제 롤백하고 `500`이 난다. |
| `tx.$queryRaw` | `this.prisma.$queryRaw`는 트랜잭션과 별도의 커넥션에서 실행되고 즉시 커밋되어 `FOR UPDATE` 잠금이 곧바로 풀린다. 그 뒤 `tx.product.update`는 잠금 없이 오래된 `stock`으로 덮어써 초과 판매가 생긴다. |
| 취소의 `orders ... FOR UPDATE` | 일반 `findUnique`로 `status`를 읽으면 동시 취소 2건이 모두 `CONFIRMED`를 보고 재고를 2배로 늘린다. |
| 취소 시 `user_id` 대조 | 다른 사용자의 주문을 취소해 재고를 늘리고 주문을 망가뜨릴 수 있다. |
| 번들 진입 시 `isValidItems` | 음수 수량이 재고를 늘리고, 비어 있는 번들이 빈 주문을 만든다. |

### 4.3 HTTP 계층

인증은 이 문서의 주제가 아니므로, 서명한 사용자 ID를 검사하는 최소한의 가드만 둔다. 학습용이라 만료 시각이 없다. 실무에서는 만료가 있는 표준 토큰(JWT 등)과 비밀번호 해시 기반 로그인을 쓴다. `OptionalAuthGuard`는 토큰이 없으면 비회원으로 통과시키고, 있으나 잘못된 토큰이면 `401`로 거절한다.

```ts
// src/auth/auth.guard.ts
import { createHmac, timingSafeEqual } from 'node:crypto';
import {
  CanActivate,
  ExecutionContext,
  Injectable,
  UnauthorizedException,
} from '@nestjs/common';

export interface AuthedRequest {
  headers: Record<string, string | string[] | undefined>;
  userId?: number;
}

function secret(): string {
  const value = process.env.AUTH_SECRET;
  if (!value) throw new Error('AUTH_SECRET 환경 변수가 필요합니다');
  return value;
}

export function signToken(userId: number): string {
  const signature = createHmac('sha256', secret()).update(String(userId)).digest('base64url');
  return `${userId}.${signature}`;
}

export function verifyToken(token: string): number | null {
  const parts = token.split('.');
  if (parts.length !== 2 || !/^\d+$/.test(parts[0])) return null;
  const expected = createHmac('sha256', secret()).update(parts[0]).digest();
  const given = Buffer.from(parts[1], 'base64url');
  // 길이가 다르면 timingSafeEqual이 예외를 던지므로 먼저 확인한다.
  if (given.length !== expected.length || !timingSafeEqual(given, expected)) return null;
  return Number(parts[0]);
}

function bearerToken(req: AuthedRequest): string | undefined {
  const header = req.headers['authorization'];
  return typeof header === 'string' && header.startsWith('Bearer ') ? header.slice(7) : undefined;
}

/** 인증이 필수인 경로용. */
@Injectable()
export class AuthGuard implements CanActivate {
  canActivate(context: ExecutionContext): boolean {
    const req = context.switchToHttp().getRequest<AuthedRequest>();
    const token = bearerToken(req);
    const userId = token ? verifyToken(token) : null;
    if (userId === null) throw new UnauthorizedException();
    req.userId = userId;
    return true;
  }
}

/** 비회원 주문을 허용하는 경로용. 토큰이 있으면 반드시 유효해야 한다. */
@Injectable()
export class OptionalAuthGuard implements CanActivate {
  canActivate(context: ExecutionContext): boolean {
    const req = context.switchToHttp().getRequest<AuthedRequest>();
    const token = bearerToken(req);
    if (token === undefined) return true;
    const userId = verifyToken(token);
    if (userId === null) throw new UnauthorizedException();
    req.userId = userId;
    return true;
  }
}
```

컨트롤러는 `Idempotency-Key` 헤더를 꺼내 서비스에 넘기기만 한다.

```ts
// src/orders.controller.ts
import {
  BadRequestException,
  Body,
  Controller,
  Headers,
  HttpCode,
  Param,
  ParseIntPipe,
  Post,
  Req,
  UseGuards,
} from '@nestjs/common';
import { AuthGuard, OptionalAuthGuard, type AuthedRequest } from './auth/auth.guard';
import { CreateBundleDto, CreateOrderDto } from './dto/order.dto';
import { OrdersService } from './orders.service';

function parseKey(raw: string | undefined): string | undefined {
  if (raw === undefined) return undefined;
  if (raw.length === 0 || raw.length > 255) {
    throw new BadRequestException('Idempotency-Key는 1자 이상 255자 이하여야 합니다');
  }
  return raw;
}

@Controller('orders')
export class OrdersController {
  constructor(private readonly orders: OrdersService) {}

  @Post()
  @UseGuards(OptionalAuthGuard)
  create(
    @Req() req: AuthedRequest,
    @Body() dto: CreateOrderDto,
    @Headers('idempotency-key') key?: string,
  ) {
    return this.orders.create(dto, parseKey(key), req.userId);
  }

  @Post('bundle')
  @UseGuards(OptionalAuthGuard)
  createBundle(
    @Req() req: AuthedRequest,
    @Body() dto: CreateBundleDto,
    @Headers('idempotency-key') key?: string,
  ) {
    return this.orders.createBundle(dto.items, parseKey(key), req.userId);
  }

  @Post(':id/cancel')
  @HttpCode(200)
  @UseGuards(AuthGuard)
  cancel(@Req() req: AuthedRequest, @Param('id', ParseIntPipe) id: number) {
    return this.orders.cancel(id, req.userId!);
  }
}
```

```ts
// src/app.module.ts
import { Module } from '@nestjs/common';
import { OrdersController } from './orders.controller';
import { OrdersService } from './orders.service';
import { PrismaService } from './prisma.service';

@Module({
  controllers: [OrdersController],
  providers: [PrismaService, OrdersService],
})
export class AppModule {}
```

```ts
// src/main.ts
import 'reflect-metadata';
import { NestFactory } from '@nestjs/core';
import { AppModule } from './app.module';
import { configureApp } from './configure-app';

async function bootstrap(): Promise<void> {
  const app = await NestFactory.create(AppModule);
  configureApp(app);
  await app.listen(3000);
}
void bootstrap();
```

### 4.4 오답 해부

요청받은 순서 그대로 행을 잠그는 코드다. 두 번째 행을 잠그기 전에 두 트랜잭션이 모두 첫 행을 쥐도록 `afterFirstLock`으로 순서를 고정한다.

```ts
// test/support/buggy-bundle.ts — ❌ 잘못된 코드: 정렬 없이 요청받은 순서대로 행을 잠가 교착 상태가 생긴다.
import type { PrismaClient } from '@prisma/client';

export async function buggyBundle(
  prisma: PrismaClient,
  productIds: number[],
  afterFirstLock: () => Promise<void>,
): Promise<void> {
  await prisma.$transaction(async (tx) => {
    for (const [index, id] of productIds.entries()) {
      await tx.$queryRaw`SELECT id FROM products WHERE id = ${id} FOR UPDATE`;
      if (index === 0) await afterFirstLock();
    }
  });
}
```

```ts
// test/deadlock.e2e-spec.ts
import { PrismaClient } from '@prisma/client';
import { buggyBundle } from './support/buggy-bundle';
import { resetDb } from './support/db';
import { latch } from './support/latch';

const prisma = new PrismaClient();
beforeEach(() => resetDb(prisma));
afterAll(() => prisma.$disconnect());

it('정렬 없이 교차 순서로 잠그면 PostgreSQL이 한쪽을 교착 상태로 롤백한다', async () => {
  const bothHoldFirst = latch(2);
  const results = await Promise.allSettled([
    buggyBundle(prisma, [2, 1], bothHoldFirst),
    buggyBundle(prisma, [1, 2], bothHoldFirst),
  ]);
  const rejected = results.filter((r): r is PromiseRejectedResult => r.status === 'rejected');
  expect(results.filter((r) => r.status === 'fulfilled')).toHaveLength(1);
  expect(rejected).toHaveLength(1);
  expect(String(rejected[0].reason)).toMatch(/deadlock|40P01|P2034/i);
}, 15_000);
```

PostgreSQL은 기본적으로 1초 동안 기다린 뒤에 교착 상태를 감지한다. 이 테스트는 그 시간만큼 걸린다. Prisma가 오류를 감싸는 방식에 따라 메시지에 `deadlock detected`, `40P01`, `P2034` 중 하나가 나타날 수 있어 정규식으로 느슨하게 확인한다.

### 4.5 서비스를 HTTP로 검증하는 테스트

조립한 서비스를 HTTP로 검증한다. 3장의 방어 코드(동시 재생, `422`, 롤백된 키의 재사용)도 여기서 확인한다. 기본 데이터는 상품 1과 상품 2의 재고가 각각 `10`이다.

```ts
// test/orders.e2e-spec.ts
import type { INestApplication } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import request from 'supertest';
import { AppModule } from '../src/app.module';
import { signToken } from '../src/auth/auth.guard';
import { configureApp } from '../src/configure-app';
import { PrismaService } from '../src/prisma.service';
import { resetDb } from './support/db';

let app: INestApplication;
let prisma: PrismaService;

beforeAll(async () => {
  process.env.AUTH_SECRET = 'e2e-only-secret';
  const moduleRef = await Test.createTestingModule({ imports: [AppModule] }).compile();
  app = moduleRef.createNestApplication();
  configureApp(app);
  await app.init();
  prisma = app.get(PrismaService);
});
beforeEach(() => resetDb(prisma));
afterAll(() => app.close());

/** 사용자를 만들고 그 사용자의 토큰을 돌려준다. */
async function signupAndLogin(email: string) {
  const user = await prisma.user.create({ data: { email } });
  return { id: user.id, token: signToken(user.id) };
}

const post = (path: string, body: object, token?: string, key?: string) => {
  const req = request(app.getHttpServer()).post(path);
  if (token) req.set('Authorization', `Bearer ${token}`);
  if (key) req.set('Idempotency-Key', key);
  return req.send(body);
};
const single = (productId: number, quantity = 1, token?: string, key?: string) =>
  post('/orders', { productId, quantity }, token, key);
const bundle = (productIds: number[], key?: string, token?: string) =>
  post('/orders/bundle', { items: productIds.map((productId) => ({ productId, quantity: 1 })) }, token, key);
const stockOf = async (id: number) => (await prisma.product.findUniqueOrThrow({ where: { id } })).stock;

describe('재고 경합', () => {
  it('재고 1개 상품에 단건 주문 20건 → 1건 201, 19건 409', async () => {
    await resetDb(prisma, [10, 1]);
    const res = await Promise.all(Array.from({ length: 20 }, () => single(2)));
    expect(res.filter((r) => r.status === 201)).toHaveLength(1);
    expect(res.filter((r) => r.status === 409)).toHaveLength(19);
    expect(await stockOf(2)).toBe(0);
  });

  it('교차 순서 번들 50건 → 교착 상태 없이 10건 성공, 최종 재고 [0, 0]', async () => {
    const res = await Promise.all(
      Array.from({ length: 50 }, (_, i) => bundle(i % 2 ? [2, 1] : [1, 2])),
    );
    const statuses = res.map((r) => r.status);
    expect(statuses.filter((s) => s !== 201 && s !== 409)).toEqual([]);
    expect(statuses.filter((s) => s === 201)).toHaveLength(10);
    const products = await prisma.product.findMany({ where: { id: { in: [1, 2] } }, orderBy: { id: 'asc' } });
    expect(products.map((p) => p.stock)).toEqual([0, 0]);
  }, 30_000);
});

describe('멱등키', () => {
  it('같은 키 동시 20건 → 모두 같은 주문 배열을 받고 주문은 2건만 생성된다', async () => {
    const alice = await signupAndLogin('bundle@example.com');
    const res = await Promise.all(Array.from({ length: 20 }, () => bundle([1, 2], 'bundle-key-1', alice.token)));
    expect(new Set(res.map((r) => r.status))).toEqual(new Set([201]));
    const ids = (r: (typeof res)[number]) => r.body.map((o: { id: number }) => o.id);
    expect(ids(res[0])).toHaveLength(2);
    expect(res.every((r) => JSON.stringify(ids(r)) === JSON.stringify(ids(res[0])))).toBe(true);
    expect(await prisma.order.count()).toBe(2);
    expect([await stockOf(1), await stockOf(2)]).toEqual([9, 9]);
  });

  it('같은 키에 다른 수량 → 422', async () => {
    const alice = await signupAndLogin('mismatch@example.com');
    await bundle([1, 2], 'bundle-key-2', alice.token);
    const mismatch = await post(
      '/orders/bundle',
      { items: [{ productId: 1, quantity: 2 }, { productId: 2, quantity: 1 }] },
      alice.token,
      'bundle-key-2',
    );
    expect(mismatch.status).toBe(422);
  });

  it('재고 부족으로 롤백된 요청은 키와 차감을 남기지 않고, 보충 뒤 같은 키로 성공한다', async () => {
    await resetDb(prisma, [10, 1]);
    const body = { items: [{ productId: 1, quantity: 1 }, { productId: 2, quantity: 2 }] };
    expect((await post('/orders/bundle', body, undefined, 'retry-key')).status).toBe(409);
    expect(await prisma.idempotencyKey.count()).toBe(0);
    expect(await stockOf(1)).toBe(10);

    await prisma.product.update({ where: { id: 2 }, data: { stock: 5 } });
    expect((await post('/orders/bundle', body, undefined, 'retry-key')).status).toBe(201);
  });
});

describe('취소', () => {
  it('같은 주문을 동시에 20번 취소 → 1건 200, 19건 409, 재고는 한 번만 복구', async () => {
    const alice = await signupAndLogin('cancel@example.com');
    const created = await single(1, 1, alice.token);
    expect(await stockOf(1)).toBe(9);
    const res = await Promise.all(
      Array.from({ length: 20 }, () => post(`/orders/${created.body.id}/cancel`, {}, alice.token)),
    );
    expect(res.filter((r) => r.status === 200)).toHaveLength(1);
    expect(res.filter((r) => r.status === 409)).toHaveLength(19);
    expect(await stockOf(1)).toBe(10);
  });

  it('다른 사용자의 주문은 403', async () => {
    const alice = await signupAndLogin('owner@example.com');
    const bob = await signupAndLogin('other@example.com');
    const created = await single(1, 1, alice.token);
    const res = await post(`/orders/${created.body.id}/cancel`, {}, bob.token);
    expect(res.status).toBe(403);
  });
});

describe('입력 경계', () => {
  it.each([
    ['수량 0', { productId: 1, quantity: 0 }],
    ['음수 수량', { productId: 1, quantity: -5 }],
    ['소수 수량', { productId: 1, quantity: 1.5 }],
    ['모르는 필드', { productId: 1, quantity: 1, price: 1 }],
  ])('단건 %s → 400, 재고 그대로', async (_name, body) => {
    expect((await post('/orders', body)).status).toBe(400);
    expect(await stockOf(1)).toBe(10);
  });

  it('번들의 빈 배열과 중복 상품 → 400', async () => {
    expect((await post('/orders/bundle', { items: [] })).status).toBe(400);
    const dup = await post('/orders/bundle', {
      items: [{ productId: 1, quantity: 1 }, { productId: 1, quantity: 1 }],
    });
    expect(dup.status).toBe(400);
  });

  it('잘못된 토큰은 401', async () => {
    expect((await single(1, 1, '1.invalid')).status).toBe(401);
  });
});
```

<details>
<summary><strong>확인 문제 (4장): <code>createBundle</code>은 왜 단건 <code>create</code>처럼 <code>updateMany</code>만 쓰지 않고 <code>FOR UPDATE</code>를 썼는가?</strong></summary>

다중 품목도 정렬된 순서로 `updateMany({ where: { id, stock: { gte: qty } } })`를 호출하는 구현이 가능하다. 다만 어느 상품에서 실패했는지 구분하려면 0행 갱신 뒤에 존재 여부를 따로 조회해야 한다. `FOR UPDATE`로 읽으면 한 번의 조회로 없는 상품(`404`)과 재고 부족(`409`)을 가를 수 있다. 두 방식 모두 다중 행 잠금 순서가 `productId` 오름차순으로 고정되어 있어야 교착 상태를 피한다는 본질은 같다.

</details>

<a id="ch5-payment-gateway-fault-isolation"></a>
## 5장. 외부 결제 연동 장애 격리

> **한 줄 요약**: 느린 외부 API는 DB 커넥션을 쥔 채 기다리지 않는다. 짧은 트랜잭션으로 재고를 예약하고 커넥션을 돌려준 뒤, 커넥션 없이 결제하고, 다시 짧은 트랜잭션으로 확정하거나 예약을 되돌린다.

### 5.1 장애를 재현하는 가짜 인프라

2~4장은 DB 안에서 끝나는 주문이었다. 실제 체크아웃에는 외부 결제 게이트웨이(PG) API라는 네트워크 입출력이 끼고, 응답이 1~2초 걸릴 수 있다. 이 장은 DB 없이 돌아가도록 재고를 메모리 `Map`에 두고, 커넥션 풀, 행 잠금 관리자, 결제 게이트웨이를 가짜로 만든다.

- `MockConnectionPool`은 실제 풀처럼 대기열과 획득 시간 초과를 가진다.
- `MockLockManager`는 같은 트랜잭션(`txId`)이면 같은 상품을 다시 잠가도 통과시키고, 다른 트랜잭션이 쥔 잠금은 풀릴 때까지 기다린다. 제한 시간을 넘기면 오류를 던져, PostgreSQL이 교착 상태를 감지해 한쪽을 중단하는 동작을 흉내 낸다.
- `DelayedPgClient`는 `delayMs`만큼 늦게 응답하고, 옵션에 따라 결제를 거절한다.

```ts
// src/checkout/mock-infra.ts
export interface CartItem {
  productId: number;
  quantity: number;
}

/** stock은 실재고, reserved는 결제 진행 중으로 묶인 수량이다. 주문 가능 수량은 stock - reserved다. */
export interface StockEntry {
  stock: number;
  reserved: number;
}

export function toStockMap(initialStocks: Record<number, number>): Map<number, StockEntry> {
  return new Map(
    Object.entries(initialStocks).map(([id, stock]) => [Number(id), { stock, reserved: 0 }] as const),
  );
}

export class ConnectionPoolTimeoutError extends Error {}
export class LockTimeoutError extends Error {}

export interface PoolConnection {
  readonly id: number;
}

export class MockConnectionPool {
  private readonly idleConnections: PoolConnection[];
  private readonly waiters: Array<(conn: PoolConnection) => void> = [];

  constructor(
    size: number,
    private readonly acquireTimeoutMs: number,
  ) {
    this.idleConnections = Array.from({ length: size }, (_, i) => ({ id: i + 1 }));
  }

  get idleCount(): number {
    return this.idleConnections.length;
  }

  acquire(): Promise<PoolConnection> {
    const conn = this.idleConnections.pop();
    if (conn) return Promise.resolve(conn);
    return new Promise((resolve, reject) => {
      const waiter = (granted: PoolConnection) => {
        clearTimeout(timer);
        resolve(granted);
      };
      const timer = setTimeout(() => {
        const index = this.waiters.indexOf(waiter);
        if (index >= 0) this.waiters.splice(index, 1);
        reject(new ConnectionPoolTimeoutError('커넥션 획득 시간이 초과되었습니다'));
      }, this.acquireTimeoutMs);
      this.waiters.push(waiter);
    });
  }

  release(conn: PoolConnection): void {
    const next = this.waiters.shift();
    if (next) next(conn); // 기다리는 요청에 커넥션을 바로 넘긴다
    else this.idleConnections.push(conn);
  }
}

export class MockLockManager {
  private readonly owners = new Map<number, string>();

  constructor(private readonly lockTimeoutMs = 100) {}

  async acquireLock(txId: string, productId: number): Promise<void> {
    const deadline = Date.now() + this.lockTimeoutMs;
    for (;;) {
      const owner = this.owners.get(productId);
      if (owner === undefined || owner === txId) {
        this.owners.set(productId, txId);
        return;
      }
      if (Date.now() >= deadline) {
        throw new LockTimeoutError(`잠금 대기 시간이 초과되었습니다: product ${productId}`);
      }
      await new Promise<void>((resolve) => setTimeout(resolve, 1));
    }
  }

  releaseAllLocks(txId: string): void {
    for (const [productId, owner] of this.owners) {
      if (owner === txId) this.owners.delete(productId);
    }
  }
}

export interface ExternalPaymentGateway {
  charge(orderId: string, amount: number): Promise<{ success: boolean }>;
}

export class DelayedPgClient implements ExternalPaymentGateway {
  constructor(
    private readonly delayMs: number,
    private readonly declines = false,
  ) {}

  async charge(_orderId: string, _amount: number): Promise<{ success: boolean }> {
    await new Promise<void>((resolve) => setTimeout(resolve, this.delayMs));
    return { success: !this.declines };
  }
}
```

### 5.2 장애 원본

커넥션과 행 잠금을 모두 쥔 채 느린 외부 결제를 기다리는 서비스다. 원인이 세 가지 들어 있다.

```ts
// src/checkout/buggy-checkout.ts — ❌ 잘못된 코드: 커넥션을 쥔 채 결제를 기다리고, 잠금 순서가 제각각이며, 결제가 실패해도 재고를 되돌리지 않는다.
import {
  type CartItem,
  type ExternalPaymentGateway,
  type MockConnectionPool,
  type MockLockManager,
  type StockEntry,
  toStockMap,
} from './mock-infra';

export class BuggyCheckoutService {
  private readonly stocks: Map<number, StockEntry>;

  constructor(
    private readonly pool: MockConnectionPool,
    private readonly lockManager: MockLockManager,
    private readonly pgClient: ExternalPaymentGateway,
    initialStocks: Record<number, number>,
  ) {
    this.stocks = toStockMap(initialStocks);
  }

  getStock(productId: number): StockEntry | undefined {
    const entry = this.stocks.get(productId);
    return entry && { ...entry };
  }

  async checkout(orderId: string, items: CartItem[], amount: number): Promise<boolean> {
    // [장애 1 원인]: 트랜잭션 시작 전에 커넥션을 얻어 결제가 끝날 때까지 쥔다.
    const conn = await this.pool.acquire();
    const txId = `tx_${orderId}`;

    try {
      // [장애 2 원인]: items 순서 그대로 잠금을 얻는다. 요청마다 순서가 달라 교착 상태가 생긴다.
      for (const item of items) {
        await this.lockManager.acquireLock(txId, item.productId);

        const entry = this.stocks.get(item.productId);
        if (!entry || entry.stock < item.quantity) {
          throw new Error(`OUT_OF_STOCK: product ${item.productId}`);
        }
      }

      // [장애 3 원인]: 결제 전에 실재고를 바로 차감한다. 아래에서 결제가 실패해도 되돌리지 않는다.
      for (const item of items) {
        this.stocks.get(item.productId)!.stock -= item.quantity;
      }

      // [장애 1 원인]: 커넥션과 잠금을 쥔 채 느린 외부 PG API를 호출한다.
      // 결제 응답이 1~2초 지연되는 동안 풀의 커넥션이 모두 묶여 전체 서비스가 멈춘다.
      const pgResult = await this.pgClient.charge(orderId, amount);
      if (!pgResult.success) {
        throw new Error('PAYMENT_GATEWAY_DECLINED');
      }
      return true;
    } finally {
      this.lockManager.releaseAllLocks(txId);
      this.pool.release(conn);
    }
  }
}
```

커넥션 풀 크기가 `2`, 획득 타임아웃이 `25ms`, 결제 지연이 `50ms`인 상태에서 주문 3건이 동시에 들어오면 다음과 같다. `ord_1`과 `ord_2`가 커넥션 2개를 모두 잡은 채 결제 응답을 기다리며 `50ms` 동안 쥐고 있다. `ord_3`은 `25ms` 동안 빈 커넥션을 기다리다 `ConnectionPoolTimeoutError`로 실패한다. `50ms`에 결제 응답이 돌아와도 결제와 무관한 다른 요청들까지 이미 타임아웃으로 죽은 뒤다. 실제 운영에서는 조회와 로그인 요청도 같은 풀을 쓰므로 서비스 전체가 마비된다.

> **용어**: **커넥션 풀 고갈(Connection Pool Exhaustion)** — 애플리케이션이 미리 맺어 둔 제한된 DB 커넥션을 트랜잭션 안의 긴 대기(외부 API, 슬립, 대량 파일 처리)로 반납하지 않아, 후속 모든 DB 요청이 커넥션 획득 타임아웃으로 연쇄 실패하는 현상이다.

### 5.3 핫픽스: 예약, 결제, 확정 또는 보상

`reserved` 예약 수량을 도입해 외부 결제 호출을 DB 구간 바깥으로 분리하고, `sortedItems` 오름차순 잠금 정렬을 결합해 교착 상태까지 제거한다. `amount`는 호출하는 쪽이 서버의 가격표로 계산한 값을 넘겨야 하며, 클라이언트가 보낸 금액을 그대로 넘기면 1원짜리 결제가 가능해진다.

```ts
// src/checkout/hotfix-checkout.ts
import {
  type CartItem,
  type ExternalPaymentGateway,
  type MockConnectionPool,
  type MockLockManager,
  type StockEntry,
  toStockMap,
} from './mock-infra';

export class HotfixCheckoutService {
  private readonly stocks: Map<number, StockEntry>;

  constructor(
    private readonly pool: MockConnectionPool,
    private readonly lockManager: MockLockManager,
    private readonly pgClient: ExternalPaymentGateway,
    initialStocks: Record<number, number>,
  ) {
    this.stocks = toStockMap(initialStocks);
  }

  getStock(productId: number): StockEntry | undefined {
    const entry = this.stocks.get(productId);
    return entry && { ...entry };
  }

  async checkout(orderId: string, items: CartItem[], amount: number): Promise<boolean> {
    // [핫픽스 2]: productId 오름차순 정렬(데드락 방지).
    // 모든 요청이 같은 순서(낮은 ID에서 높은 ID)로 잠금을 요청하므로 순환 대기가 만들어질 수 없다.
    const sortedItems = [...items].sort((a, b) => a.productId - b.productId);

    // ========================================================================
    // 1단계: 짧은 DB 트랜잭션 — 재고 예약(Reservation) 후 즉시 커넥션 반납
    // ========================================================================
    const reserveTxId = `reserve_${orderId}`;
    const conn1 = await this.pool.acquire();
    try {
      // 모든 품목을 먼저 검사한 뒤에 예약해, 일부만 예약된 채 실패하는 일을 막는다.
      for (const item of sortedItems) {
        await this.lockManager.acquireLock(reserveTxId, item.productId);

        const entry = this.stocks.get(item.productId);
        if (!entry || entry.stock - entry.reserved < item.quantity) {
          throw new Error(`OUT_OF_STOCK: product ${item.productId}`);
        }
      }

      // 재고 예약 수량 증가 (가용 재고 = stock - reserved)
      for (const item of sortedItems) {
        this.stocks.get(item.productId)!.reserved += item.quantity;
      }
    } finally {
      this.lockManager.releaseAllLocks(reserveTxId);
      this.pool.release(conn1); // [핫픽스 1]: 외부 결제 호출 전에 DB 커넥션을 즉시 반납한다.
    }

    // ========================================================================
    // 2단계: 외부 PG 결제 API 호출 (DB 커넥션 점유 시간 = 0ms)
    // ========================================================================
    let pgSuccess = false;
    try {
      const pgResult = await this.pgClient.charge(orderId, amount);
      pgSuccess = pgResult.success;
    } catch {
      pgSuccess = false; // 시간 초과 같은 예외도 실패로 보고 3단계에서 예약을 되돌린다.
    }

    // ========================================================================
    // 3단계: 짧은 DB 트랜잭션 — 결제 결과에 따른 확정(Finalize) 또는 보상(Compensate)
    // ========================================================================
    const finalizeTxId = `finalize_${orderId}`;
    const conn2 = await this.pool.acquire();
    try {
      for (const item of sortedItems) {
        await this.lockManager.acquireLock(finalizeTxId, item.productId);
      }

      if (pgSuccess) {
        // 결제 성공: 실재고를 차감하고 예약을 해제한다.
        for (const item of sortedItems) {
          const entry = this.stocks.get(item.productId)!;
          entry.stock -= item.quantity;
          entry.reserved -= item.quantity;
        }
        return true;
      }
      // 결제 실패나 예외: 예약 수량만 원복한다(보상 트랜잭션).
      for (const item of sortedItems) {
        this.stocks.get(item.productId)!.reserved -= item.quantity;
      }
      throw new Error('PAYMENT_GATEWAY_DECLINED');
    } finally {
      this.lockManager.releaseAllLocks(finalizeTxId);
      this.pool.release(conn2);
    }
  }
}
```

기준 시나리오(`productId = 1` 재고 5, `productId = 2` 재고 1)로 상태를 따라가 보자.

1. **1단계(예약)**: `T1`이 `conn1`을 잡고 `[1, 2]` 순으로 잠가 `reserved`를 각각 `+1`한 뒤, `finally`에서 잠금과 `conn1`을 곧바로 반납한다. 풀 크기가 `2`여도 다른 API가 즉시 `conn1`을 쓸 수 있다.
2. **2단계(외부 PG 호출)**: `T1`은 DB 커넥션을 하나도 쥐지 않은 채 `pgClient.charge(...)`를 기다린다. 이때 동시에 들어온 `T2`는 가용 재고 검사(`entry.stock - entry.reserved < item.quantity`)에서 상품 2의 `1 - 1 = 0 < 1`을 확인하고 곧바로 `OUT_OF_STOCK`으로 거절된다.
3. **3단계(확정 또는 보상)**: 결제가 성공하면 `conn2`를 잠시 빌려 `stock -= qty`와 `reserved -= qty`를 확정한다. PG가 거절하거나 예외를 던지면 `stock`은 그대로 두고 `reserved -= qty`만 해 가용 재고를 복구한다.

3단계에서 커넥션을 얻지 못하는 경우가 이 설계의 약점이다. 이미 승인된 결제의 확정이 풀 시간 초과로 실패하면 돈은 빠졌는데 `reserved`가 풀리지 않는다. 이 코드는 그 경우를 따로 복구하지 않으므로, 예약에 만료 시각을 두고 대사하는 후속 작업이 필요하다(아래 확인 문제와 면접 꼬리질문 4번).

> **용어**: **보상 트랜잭션(Compensating Transaction)** — 이미 커밋된 앞 단계(재고 예약)를 DB `ROLLBACK`으로 되돌릴 수 없을 때, 후속 실패 시 반대 의미의 쓰기(`reserved -= qty`)를 새 트랜잭션으로 실행해 논리적 정합성을 복원하는 패턴이다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 결제 호출 전 `pool.release(conn1)` | `BuggyCheckoutService`와 똑같이 느린 결제 동안 커넥션을 쥐어 풀이 마른다. |
| `reserved` 열로 예약 분리 | 외부 HTTP 호출은 DB `ROLLBACK` 대상이 아니므로, 1단계에서 `stock`을 깎고 실패 시 더해 주면 "출고 가능 재고"와 "결제 진행 중 수량"을 감사와 정산에서 구분할 수 없다. |
| 2단계의 `try/catch` | PG 예외가 3단계 보상을 건너뛰어 `reserved`가 영구히 묶인 채 재고가 잠긴다(유령 예약). |
| `productId` 오름차순 정렬 | 교차 순서 요청이 서로의 잠금을 기다려 교착 상태가 생긴다. |
| 모든 품목 검사 뒤 예약 | 두 번째 품목의 품절로 실패할 때 첫 품목의 예약이 남는다. |
| 두 번의 `finally` 해제 | 예외가 난 경로에서 잠금과 커넥션이 새어 풀이 서서히 마른다. |

### 5.4 함정을 재현하는 테스트

장애 재현 세 가지와 핫픽스 검증이다. 시작 재고는 상품 1이 `100`, 상품 2와 3이 `50`이다. 교착 상태 재현 테스트는 어느 요청이 시간 초과로 실패하는지가 순서에 따라 달라지므로, 한 건 이상이 `LockTimeoutError`로 실패하는지만 확인한다.

```ts
// test/incident.spec.ts
import { BuggyCheckoutService } from '../src/checkout/buggy-checkout';
import { HotfixCheckoutService } from '../src/checkout/hotfix-checkout';
import {
  ConnectionPoolTimeoutError,
  DelayedPgClient,
  LockTimeoutError,
  MockConnectionPool,
  MockLockManager,
} from '../src/checkout/mock-infra';

const initialStocks = { 1: 100, 2: 50, 3: 50 };

describe('장애 원본 재현', () => {
  it('커넥션을 쥔 채 결제를 기다리면 풀 크기를 넘는 주문이 시간 초과로 실패한다', async () => {
    const buggy = new BuggyCheckoutService(
      new MockConnectionPool(2, 25),
      new MockLockManager(),
      new DelayedPgClient(50),
      initialStocks,
    );
    const results = await Promise.allSettled([
      buggy.checkout('ord_1', [{ productId: 1, quantity: 1 }], 50000),
      buggy.checkout('ord_2', [{ productId: 2, quantity: 1 }], 30000),
      buggy.checkout('ord_3', [{ productId: 3, quantity: 1 }], 40000),
    ]);
    expect(results.filter((r) => r.status === 'fulfilled')).toHaveLength(2);
    const rejected = results.filter((r): r is PromiseRejectedResult => r.status === 'rejected');
    expect(rejected).toHaveLength(1);
    expect(rejected[0].reason).toBeInstanceOf(ConnectionPoolTimeoutError);
  });

  it('교차 순서로 잠그면 서로를 기다리다 한쪽 이상이 잠금 시간 초과로 실패한다', async () => {
    const buggy = new BuggyCheckoutService(
      new MockConnectionPool(5, 500),
      new MockLockManager(50),
      new DelayedPgClient(5),
      initialStocks,
    );
    const results = await Promise.allSettled([
      buggy.checkout('ord_a', [{ productId: 2, quantity: 1 }, { productId: 1, quantity: 1 }], 1000),
      buggy.checkout('ord_b', [{ productId: 1, quantity: 1 }, { productId: 2, quantity: 1 }], 1000),
    ]);
    const rejected = results.filter((r): r is PromiseRejectedResult => r.status === 'rejected');
    expect(rejected.length).toBeGreaterThanOrEqual(1);
    expect(rejected.every((r) => r.reason instanceof LockTimeoutError)).toBe(true);
  });

  it('결제가 거절되어도 차감한 재고가 돌아오지 않는다', async () => {
    const buggy = new BuggyCheckoutService(
      new MockConnectionPool(5, 50),
      new MockLockManager(),
      new DelayedPgClient(5, true),
      initialStocks,
    );
    await expect(buggy.checkout('ord_x', [{ productId: 1, quantity: 5 }], 250000)).rejects.toThrow(
      'PAYMENT_GATEWAY_DECLINED',
    );
    expect(buggy.getStock(1)?.stock).toBe(95); // 100개 중 5개가 사라졌다
  });
});

describe('핫픽스 검증', () => {
  it('외부 PG 호출 중에는 DB 커넥션을 쥐지 않아 풀 고갈이 생기지 않는다', async () => {
    const pool = new MockConnectionPool(2, 25);
    const hotfix = new HotfixCheckoutService(pool, new MockLockManager(), new DelayedPgClient(50), initialStocks);

    const results = await Promise.allSettled([
      hotfix.checkout('ord_1', [{ productId: 1, quantity: 1 }], 50000),
      hotfix.checkout('ord_2', [{ productId: 2, quantity: 1 }], 30000),
      hotfix.checkout('ord_3', [{ productId: 3, quantity: 1 }], 40000),
      hotfix.checkout('ord_4', [{ productId: 1, quantity: 2 }], 100000),
    ]);
    expect(results.every((r) => r.status === 'fulfilled')).toBe(true);
    expect(hotfix.getStock(1)).toEqual({ stock: 97, reserved: 0 });
    expect(pool.idleCount).toBe(2);
  });

  it('교차 순서 요청도 교착 없이 모두 끝난다', async () => {
    const hotfix = new HotfixCheckoutService(
      new MockConnectionPool(5, 500),
      new MockLockManager(100),
      new DelayedPgClient(10),
      initialStocks,
    );
    const results = await Promise.allSettled([
      hotfix.checkout('ord_a', [{ productId: 2, quantity: 1 }, { productId: 1, quantity: 1 }], 1000),
      hotfix.checkout('ord_b', [{ productId: 1, quantity: 1 }, { productId: 2, quantity: 1 }], 1000),
    ]);
    expect(results.every((r) => r.status === 'fulfilled')).toBe(true);
  });

  it('PG가 결제를 거절하면 예약이 원복되고 실재고는 그대로다', async () => {
    const hotfix = new HotfixCheckoutService(
      new MockConnectionPool(5, 50),
      new MockLockManager(),
      new DelayedPgClient(10, true),
      initialStocks,
    );
    await expect(hotfix.checkout('ord_declined', [{ productId: 1, quantity: 5 }], 250000)).rejects.toThrow(
      'PAYMENT_GATEWAY_DECLINED',
    );
    expect(hotfix.getStock(1)).toEqual({ stock: 100, reserved: 0 });
  });

  it('PG가 예외를 던져도 예약이 원복된다', async () => {
    const throwing = {
      charge: async (): Promise<{ success: boolean }> => {
        throw new Error('게이트웨이 응답 시간 초과');
      },
    };
    const hotfix = new HotfixCheckoutService(
      new MockConnectionPool(5, 50),
      new MockLockManager(),
      throwing,
      initialStocks,
    );
    await expect(hotfix.checkout('ord_err', [{ productId: 1, quantity: 5 }], 250000)).rejects.toThrow(
      'PAYMENT_GATEWAY_DECLINED',
    );
    expect(hotfix.getStock(1)).toEqual({ stock: 100, reserved: 0 });
  });

  it('재고 1개 상품에 동시 주문 2건 → 한 건만 예약되고 다른 건은 품절', async () => {
    const hotfix = new HotfixCheckoutService(
      new MockConnectionPool(5, 50),
      new MockLockManager(),
      new DelayedPgClient(20),
      { 2: 1 },
    );
    const results = await Promise.allSettled([
      hotfix.checkout('a', [{ productId: 2, quantity: 1 }], 1000),
      hotfix.checkout('b', [{ productId: 2, quantity: 1 }], 1000),
    ]);
    expect(results.filter((r) => r.status === 'fulfilled')).toHaveLength(1);
    const rejected = results.find((r): r is PromiseRejectedResult => r.status === 'rejected');
    expect(String(rejected!.reason)).toMatch(/OUT_OF_STOCK/);
    expect(hotfix.getStock(2)).toEqual({ stock: 0, reserved: 0 });
  });
});
```

<details>
<summary><strong>확인 문제 (5장): <code>T1</code>이 2단계 외부 결제를 호출하는 도중에 서버 프로세스가 죽으면 3단계 보상이 실행되지 않는다. 실무에서는 이를 어떻게 복구할까?</strong></summary>

예약 레코드(`reservations` 테이블, 또는 `orders`의 `PENDING_PAYMENT` 상태)에 `expires_at` 만료 시각을 함께 기록해 둔다. 백그라운드 청소 작업(Reaper)이 만료 시각이 지난 `PENDING` 예약을 주기적으로 훑어, PG의 거래 조회 API로 실제 승인 여부를 대사(Reconciliation)한다. 미결제 건이면 `reserved`를 자동으로 되돌리고, 이미 결제된 건이면 확정하거나 환불해 상태를 닫는다.

</details>

<a id="ch6-optimistic-lock-tokens-and-sessions"></a>
## 6장. 낙관적 락과 일회용 코드와 세션 풀 정화

> **한 줄 요약**: 사람이 화면을 오래 열어 두는 편집은 행을 잠그지 않고 버전으로 충돌을 감지하며(낙관적 락), 1회만 쓸 수 있는 코드는 조회와 삭제를 한 동작으로 묶고, 풀에서 빌린 커넥션의 세션 값은 사용이 끝나면 반드시 원래대로 돌려놓는다.

### 6.1 완성 코드

모든 동시성 문제를 `FOR UPDATE` 비관적 잠금으로 풀 수는 없다. 관리자 화면에서 상점 제목을 고치는데 사람이 입력을 고민하며 30초를 보낸다면 DB 행 잠금을 30초 동안 쥘 수 없기 때문이다. 이때는 버전 기반 낙관적 락을 쓴다. OAuth 일회용 코드 교환처럼 1회 소비만 허용해야 하는 토큰은 조회와 삭제를 한 동작으로 묶는다.

`ETag`는 `W/"v3"` 같은 약한 형태가 아니라 `"v3"` 같은 강한 형태로 만든다. HTTP 명세에서 `If-Match`는 강한 비교를 쓰므로, 약한 `ETag`를 돌려주면 클라이언트가 정상적으로 되돌려 보낸 값도 일치하지 않기 때문이다.

```ts
// src/web-security.ts
export class OneTimeOAuthCodeStore {
  private readonly store = new Map<string, { jwtPayload: string; expiresAtMs: number }>();

  issueCode(code: string, jwtPayload: string, nowMs: number, ttlMs = 60_000): void {
    this.store.set(code, { jwtPayload, expiresAtMs: nowMs + ttlMs });
  }

  /**
   * Redis GETDEL과 같은 동작: 조회하면서 삭제하므로 URL 노출이나 재전송이 있어도 두 번째 요청은 실패한다.
   * 이 구현은 프로세스 하나 안에서만 원자적이다. 서버가 여러 대이면 Redis GETDEL 같은 공유 저장소가 필요하다.
   */
  consumeCodeAtomically(code: string, nowMs: number): string | null {
    const record = this.store.get(code);
    this.store.delete(code); // 만료된 코드든 유효한 코드든 무조건 즉시 파기한다
    if (!record || nowMs > record.expiresAtMs) {
      return null;
    }
    return record.jwtPayload;
  }
}

/** 풀에서 빌린 커넥션의 세션 변수를 흉내 낸 객체다. */
export interface PooledConnection {
  sessionVars: Record<string, string>;
}

/**
 * 커넥션 풀의 커넥션에 RLS 컨텍스트(사용자 ID, 역할)를 주입하고,
 * 작업이 끝나면(예외가 나도) 이전 값으로 되돌려 다음 요청으로 테넌트 정보가 새지 않게 한다.
 * 실제 PostgreSQL에서는 세션 단위 SET 대신 트랜잭션 단위(SET LOCAL 또는 set_config의 세 번째 인자 true)를
 * 써서 트랜잭션 종료 시 값이 사라지게 한다(6.3절).
 */
export async function withRlsTransactionContext<T>(
  conn: PooledConnection,
  userId: string,
  role: 'customer' | 'seller' | 'admin',
  work: (activeConn: PooledConnection) => Promise<T>,
): Promise<T> {
  const prevVars = { ...conn.sessionVars };
  conn.sessionVars['app.current_user_id'] = userId;
  conn.sessionVars['app.current_role'] = role;
  try {
    return await work(conn);
  } finally {
    conn.sessionVars = prevVars;
  }
}

export interface VersionedStoreSetting {
  storeId: string;
  title: string;
  version: number;
}

/** 강한 ETag. If-Match는 약한 ETag(W/"...")와 일치하지 않는다. */
export function formatEtag(version: number): string {
  return `"v${version}"`;
}

export function updateStoreSettingWithIfMatch(
  current: VersionedStoreSetting,
  ifMatchHeader: string | undefined,
  newTitle: string,
): { status: 200; updated: VersionedStoreSetting; etag: string } | { status: 412 | 428; error: string } {
  if (!ifMatchHeader) {
    return { status: 428, error: 'PRECONDITION_REQUIRED' };
  }
  const expectedEtag = formatEtag(current.version);
  if (ifMatchHeader !== expectedEtag) {
    return { status: 412, error: 'PRECONDITION_FAILED_STALE_ETAG' };
  }
  const updated: VersionedStoreSetting = {
    ...current,
    title: newTitle,
    version: current.version + 1,
  };
  return { status: 200, updated, etag: formatEtag(updated.version) };
}
```

이 세 유틸리티는 각각 다른 환경 제약을 반영한다.

- **`updateStoreSettingWithIfMatch`**: 두 운영자가 모두 `version = 3`(`ETag: "v3"`)인 설정 화면을 열었을 때, 첫 번째 운영자가 저장에 성공하면 서버 버전은 `4`가 된다. 두 번째 운영자가 `If-Match: "v3"`으로 저장하면 `412 PRECONDITION_FAILED_STALE_ETAG`가 반환되어 먼저 저장된 내용을 덮어쓰는 사고(갱신 손실)를 막는다. 헤더 자체가 없으면 `428 PRECONDITION_REQUIRED`로 거절한다.
- **`withRlsTransactionContext`**: 풀에서 세션 단위로 `SET app.current_user_id`를 쓰면, 쿼리가 중간에 예외로 깨졌을 때 커넥션이 풀로 돌아간 뒤 다음 고객 요청이 이전 관리자 컨텍스트를 그대로 물려받는 보안 사고가 생길 수 있다. `try ... finally`로 이전 상태를 복원해야 값이 남지 않는다.
- **`OneTimeOAuthCodeStore.consumeCodeAtomically`**: 만료 검사보다 `this.store.delete(code)`를 먼저 실행하는 것이 핵심이다. 만료된 코드든 유효한 코드든 한 번 소비하면 즉시 파기해야 재전송(replay)이 불가능하다.

> **용어**: **낙관적 동시성 제어(Optimistic Concurrency Control)** — 충돌이 드문 작업에서는 읽을 때 잠그지 않고 버전 번호(`version`, `ETag`)만 받아 온 뒤, 저장 시점에 "내가 본 버전 그대로인가"를 검증해 어긋나면 거절(`412`)하고 최신본 재조회를 유도하는 전략이다.

### 6.2 DB에서의 낙관적 락

위 순수 함수는 `current`를 이미 읽어 온 값으로 비교한다. 실제 DB에서는 비교와 저장이 한 SQL 문장이어야 한다. 버전을 읽어 와서 코드에서 비교한 뒤 따로 저장하면, 그 사이에 끼어든 다른 요청의 수정을 덮어쓴다.

```ts
// src/store-settings.service.ts
import { HttpException, HttpStatus, Injectable, NotFoundException } from '@nestjs/common';
import type { VersionedStoreSetting } from './web-security';
import { PrismaService } from './prisma.service';

@Injectable()
export class StoreSettingsService {
  constructor(private readonly prisma: PrismaService) {}

  /** 읽은 버전과 같을 때만 저장한다. 비교와 쓰기가 한 문장이라 그 사이에 끼어들 틈이 없다. */
  async updateTitle(
    storeId: string,
    expectedVersion: number,
    title: string,
  ): Promise<VersionedStoreSetting> {
    const rows = await this.prisma.$queryRaw<{ store_id: string; title: string; version: number }[]>`
      UPDATE store_settings
      SET title = ${title}, version = version + 1
      WHERE store_id = ${storeId} AND version = ${expectedVersion}
      RETURNING store_id, title, version`;
    if (rows[0]) {
      return { storeId: rows[0].store_id, title: rows[0].title, version: rows[0].version };
    }

    const exists = await this.prisma.storeSetting.findUnique({ where: { storeId } });
    if (!exists) throw new NotFoundException(`설정을 찾을 수 없습니다: ${storeId}`);
    throw new HttpException('다른 사용자가 먼저 수정했습니다. 최신본을 다시 조회하세요', HttpStatus.PRECONDITION_FAILED);
  }
}
```

`RETURNING`으로 새 행을 받는 이유는, 저장 뒤 다시 조회하면 그 사이에 또 다른 수정이 들어가 응답의 `ETag`가 내 수정의 버전이 아닐 수 있기 때문이다.

### 6.3 DB에서의 세션 정화

풀 커넥션에 RLS 값을 싣는 실제 방법은 트랜잭션 안에서 `set_config`의 세 번째 인자를 `true`로 주는 것이다. 값이 현재 트랜잭션에만 유효하고, 커밋이나 롤백 때 PostgreSQL이 스스로 지운다.

```ts
// 사용 예 (src/ 안의 어느 서비스에서든)
await prisma.$transaction(async (tx) => {
  await tx.$executeRaw`SELECT set_config('app.current_user_id', ${String(userId)}, true)`;
  await tx.$executeRaw`SELECT set_config('app.current_role', ${role}, true)`;
  // 이 트랜잭션의 모든 쿼리는 RLS 정책에서 위 값을 읽는다. 반드시 tx로 실행한다.
  return tx.order.findMany();
});
```

사용자 ID와 역할은 클라이언트가 보낸 값이 아니라 검증된 토큰에서 꺼낸 값이어야 한다.

### 6.4 함정을 재현하는 테스트

```ts
// test/web-security.spec.ts
import {
  OneTimeOAuthCodeStore,
  formatEtag,
  updateStoreSettingWithIfMatch,
  withRlsTransactionContext,
  type PooledConnection,
} from '../src/web-security';

describe('ETag / If-Match', () => {
  const setting = { storeId: 's1', title: '초기 제목', version: 3 };

  it('헤더가 없으면 428', () => {
    expect(updateStoreSettingWithIfMatch(setting, undefined, '새 제목')).toEqual({
      status: 428,
      error: 'PRECONDITION_REQUIRED',
    });
  });

  it('오래된 버전이면 412', () => {
    expect(updateStoreSettingWithIfMatch(setting, formatEtag(2), '새 제목').status).toBe(412);
  });

  it('약한 ETag 형태로 보내면 일치하지 않아 412', () => {
    expect(updateStoreSettingWithIfMatch(setting, 'W/"v3"', '새 제목').status).toBe(412);
  });

  it('버전이 같으면 저장되고 버전이 1 오른다', () => {
    const result = updateStoreSettingWithIfMatch(setting, '"v3"', '새 제목');
    expect(result).toEqual({
      status: 200,
      updated: { storeId: 's1', title: '새 제목', version: 4 },
      etag: '"v4"',
    });
  });

  it('먼저 저장한 운영자가 있으면 두 번째 운영자는 412', () => {
    const first = updateStoreSettingWithIfMatch(setting, '"v3"', '운영자 A');
    expect(first.status).toBe(200);
    if (first.status !== 200) return;
    expect(updateStoreSettingWithIfMatch(first.updated, '"v3"', '운영자 B').status).toBe(412);
  });
});

describe('OneTimeOAuthCodeStore', () => {
  it('두 번째 소비는 항상 실패한다', () => {
    const store = new OneTimeOAuthCodeStore();
    store.issueCode('c1', 'jwt-payload', 1_000);
    expect(store.consumeCodeAtomically('c1', 2_000)).toBe('jwt-payload');
    expect(store.consumeCodeAtomically('c1', 2_001)).toBeNull();
  });

  it('만료된 코드는 실패하고 그 즉시 파기된다', () => {
    const store = new OneTimeOAuthCodeStore();
    store.issueCode('c2', 'jwt-payload', 1_000, 100);
    expect(store.consumeCodeAtomically('c2', 1_101)).toBeNull();
    expect(store.consumeCodeAtomically('c2', 1_050)).toBeNull(); // 시각을 되돌려도 이미 지워졌다
  });
});

describe('withRlsTransactionContext', () => {
  it('작업이 예외를 던져도 세션 변수가 원래대로 돌아온다', async () => {
    const conn: PooledConnection = { sessionVars: {} };
    await expect(
      withRlsTransactionContext(conn, 'admin-1', 'admin', async () => {
        throw new Error('쿼리 실패');
      }),
    ).rejects.toThrow('쿼리 실패');
    expect(conn.sessionVars).toEqual({});
  });

  it('작업 중에는 컨텍스트가 보인다', async () => {
    const conn: PooledConnection = { sessionVars: {} };
    const seen = await withRlsTransactionContext(conn, 'u-1', 'customer', async (c) => ({ ...c.sessionVars }));
    expect(seen).toEqual({ 'app.current_user_id': 'u-1', 'app.current_role': 'customer' });
  });
});
```

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `if (!ifMatchHeader)` 검사와 `428` | 구형 클라이언트가 헤더 없이 무조건 덮어쓸 수 있다. |
| `428`과 `412` 구분 | 헤더 누락과 버전 충돌을 클라이언트가 구분하지 못해 병합 화면을 잘못 띄운다. |
| 강한 `ETag`(`"v3"`) | 약한 `ETag`는 `If-Match`와 일치하지 않아 모든 저장이 `412`로 거절된다. |
| `WHERE store_id AND version`을 한 SQL 문장으로 | 읽고 비교한 뒤 저장하면, 비교 통과 뒤에 끼어든 다른 요청의 수정을 덮어쓴다. |
| `withRlsTransactionContext`의 `finally` | `work`가 예외를 던지면 `app.current_user_id`가 풀 커넥션에 잔류해 다음 요청이 이전 사용자의 권한으로 실행된다. |
| `consumeCodeAtomically`의 선삭제 | 유효한 코드를 읽기만 하고 지우지 않으면 URL에 노출된 코드를 다시 보내 로그인할 수 있다. |

<details>
<summary><strong>확인 문제 (6장): 상점 설정 동시 수정에서 <code>428</code>과 <code>412</code> 상태 코드를 구분해 반환해야 하는 이유는 무엇인가?</strong></summary>

`428 Precondition Required`는 클라이언트가 동시성 보호를 위한 `If-Match` 헤더 자체를 빠뜨린 요청 오류다. 반면 `412 Precondition Failed`는 `If-Match` 헤더는 정상으로 보냈지만 그사이 다른 사용자가 먼저 수정해 서버의 `ETag` 버전이 올라간 상태 충돌이다. 클라이언트는 `412`를 받았을 때만 최신 설정을 다시 `GET`해 병합 화면을 띄우면 된다.

</details>

<a id="ch7-environment-variations"></a>
## 7장. 환경별 변주: 같은 원칙, 다른 환경

> **한 줄 요약**: "두 요청이 같은 대상을 동시에 바꾸려 한다"는 문제는 하나지만, 충돌이 얼마나 잦은지와 중간에 롤백할 수 없는 외부 호출이 끼는지에 따라 잠금, 예약과 보상, 버전 비교 중 하나를 고른다.

### 7.1 세 환경 비교

이 문서에서 같은 질문에 세 가지 답을 만들었다. 질문은 "재고 1개 상품 `productId = 2`를 두 요청이 동시에 사려 한다", 그리고 "두 운영자가 `version = 3`인 설정 화면을 동시에 저장하려 한다"이다.

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| 고경합 주문·재고(PostgreSQL 안에서 끝나는 작업, 2~4장) | 조건부 `UPDATE` 한 문장이나 `productId` 오름차순 `FOR UPDATE`로 행을 잠그고, 멱등키를 트랜잭션 첫 문장에 `INSERT`한다. 한 요청이 먼저 끝나면 다른 요청이 이어서 재평가한다. | 같은 행에 요청이 몰리므로 DB가 줄을 세우는 편이 애플리케이션이 재시도하는 것보다 싸다. 트랜잭션이 짧아 잠금을 쥐는 시간도 짧다. |
| 외부 결제 연동(롤백할 수 없고 느린 호출이 낀 작업, 5장) | 트랜잭션을 예약, 결제, 확정으로 쪼갠다. 결제 중에는 커넥션과 잠금을 쥐지 않고, `reserved` 열로 점유량을 따로 세며, 실패하면 반대 쓰기로 되돌린다. | 외부 HTTP 호출은 `ROLLBACK` 대상이 아니고 1~2초가 걸린다. 그동안 잠금과 커넥션을 쥐면 풀이 고갈된다. |
| 저경합 편집(사람이 오래 여는 화면, 6장) | 행을 잠그지 않는다. 읽을 때 버전을 `ETag`로 받고 저장할 때 `If-Match`로 돌려보내, 어긋나면 `412`로 거절한다. | 화면을 30초 열어 두는 동안 행 잠금을 쥘 수 없고, 충돌 자체가 드물어 충돌 때만 사용자가 다시 읽으면 된다. |
| 순수 메모리 원형(DB 없이 설명하는 환경, 1장) | 행 잠금을 흉내 낸 `rowLocks`와 `Map`으로 같은 규칙을 구현한다. 처리 중인 같은 키는 기다리게 하지 않고 `409`로 돌려보낸다. | 기다리는 동안 대기열을 관리할 DB 엔진이 없고, JS가 단일 스레드라 `await` 사이에서만 끼어들기가 일어난다. |

세 환경의 핵심 줄을 나란히 놓으면 다음과 같다. 모두 2장, 5장, 6장에서 이미 만든 코드의 발췌다.

```ts
// ① 고경합 DB: 검사와 차감을 한 문장으로 (src/stock.ts)
await tx.product.updateMany({
  where: { id: productId, stock: { gte: quantity } },
  data: { stock: { decrement: quantity } },
});

// ② 외부 결제: 가용 재고를 예약으로 점유한 뒤 잠금 없이 결제 (src/checkout/hotfix-checkout.ts)
if (!entry || entry.stock - entry.reserved < item.quantity) throw new Error('OUT_OF_STOCK');
entry.reserved += item.quantity;

// ③ 저경합 편집: 잠그지 않고 버전만 비교 (src/web-security.ts)
if (ifMatchHeader !== formatEtag(current.version)) return { status: 412, error: '...' };
```

### 7.2 같은 시나리오를 세 환경에서 실행하는 테스트

1장의 원형(①의 잠금 규칙을 메모리에서 흉내 낸 것), 5장의 핫픽스(②), 6장의 `If-Match`(③)에 같은 질문을 던진다. 각 환경에서 "졌을 때" 요청이 어떤 모양으로 끝나는지가 다르다.

```ts
// test/variations.spec.ts
import { HotfixCheckoutService } from '../src/checkout/hotfix-checkout';
import { DelayedPgClient, MockConnectionPool, MockLockManager } from '../src/checkout/mock-infra';
import { PrototypeOrderEngine } from '../src/prototype';
import { updateStoreSettingWithIfMatch } from '../src/web-security';

const pay = async () => {
  await new Promise<void>((resolve) => setTimeout(resolve, 10));
  return true;
};

describe('같은 질문, 세 가지 답', () => {
  it('① 잠금: 먼저 끝난 요청이 이기고, 진 요청은 재고 부족 409로 끝난다', async () => {
    const engine = new PrototypeOrderEngine(); // 상품 2의 재고는 1이다
    const items = [{ productId: 2, quantity: 1 }];
    const [a, b] = await Promise.all([
      engine.purchaseBundle(1, items, 'a', pay),
      engine.purchaseBundle(2, items, 'b', pay),
    ]);
    expect([a.status, b.status].sort()).toEqual([201, 409]);
  });

  it('② 예약과 보상: 진 요청은 결제까지 가지 않고 품절로 끝나며, 이긴 요청이 실패하면 재고가 돌아온다', async () => {
    const hotfix = new HotfixCheckoutService(
      new MockConnectionPool(5, 50),
      new MockLockManager(),
      new DelayedPgClient(20, true), // 결제가 거절된다
      { 2: 1 },
    );
    const [a, b] = await Promise.allSettled([
      hotfix.checkout('a', [{ productId: 2, quantity: 1 }], 1000),
      hotfix.checkout('b', [{ productId: 2, quantity: 1 }], 1000),
    ]);
    const reasons = [a, b].map((r) => (r.status === 'rejected' ? String(r.reason) : 'ok')).sort();
    expect(reasons[0]).toMatch(/OUT_OF_STOCK/); // 진 요청: 예약 단계에서 거절
    expect(reasons[1]).toMatch(/PAYMENT_GATEWAY_DECLINED/); // 이긴 요청: 결제 거절
    expect(hotfix.getStock(2)).toEqual({ stock: 1, reserved: 0 }); // 예약이 원복되어 다시 살 수 있다
  });

  it('③ 버전 비교: 잠금 없이 저장하고, 진 쪽은 412로 최신본을 다시 읽는다', () => {
    const setting = { storeId: 's1', title: '초기 제목', version: 3 };
    const first = updateStoreSettingWithIfMatch(setting, '"v3"', '운영자 A');
    expect(first.status).toBe(200);
    if (first.status !== 200) return;
    expect(updateStoreSettingWithIfMatch(first.updated, '"v3"', '운영자 B')).toEqual({
      status: 412,
      error: 'PRECONDITION_FAILED_STALE_ETAG',
    });
  });
});
```

환경에 따른 선택은 세 질문으로 정리된다. 롤백할 수 없는 외부 호출이 끼는가. 충돌이 잦은가. 사용자가 상태를 오래 들고 있는가. 첫 질문이 "예"이면 예약과 보상, 아니고 충돌이 잦으면 DB 잠금, 아니고 상태를 오래 들고 있으면 버전 비교다.

<details>
<summary><strong>확인 문제 (7장): 상점 설정 저장에 <code>SELECT ... FOR UPDATE</code>를 쓰면 왜 맞지 않는가?</strong></summary>

사용자가 편집 화면을 여는 시점부터 저장까지 사람이 입력하는 시간만큼 행 잠금을 쥐어야 하기 때문이다. 그동안 같은 설정을 읽거나 고치려는 모든 요청이 기다리고, 화면을 닫고 떠난 사용자의 잠금이 남을 위험도 있다. 충돌이 드문 편집은 잠그지 않고 저장 시점에 버전만 비교한다.

</details>

<details>
<summary><strong>확인 문제 (7장): 재고 차감에 버전 비교(<code>If-Match</code>)를 쓰면 어떤 일이 생기는가?</strong></summary>

재고가 큰 상품에 요청이 몰리면 대부분의 요청이 버전 충돌로 거절되어 클라이언트가 계속 다시 읽고 다시 보내야 한다. 충돌이 잦은 환경에서는 DB가 줄을 세우는 조건부 `UPDATE`가 재시도 폭풍 없이 끝나므로 더 적합하다.

</details>

## 종합 실습: `SafeBundleCheckout`

### 요구사항

DB 없이 메모리에서 번들 결제 파이프라인 전체를 직접 구현한다. 1장의 원형과 5장의 핫픽스를 합친 문제다. `checkout`을 완성한다.

1. `items`가 올바른지 `isValidItems`로 확인하고 아니면 `status: 400`을 반환한다.
2. `items` 전체로 SHA-256 `requestHash`를 만든다. 이미 완료된 키가 들어오면 해시가 같을 때 기존 `orderIds`를 재생(`status: 200`)하고, 다르면 `status: 422`를 반환한다. 같은 키가 아직 처리 중이면 `status: 409`를 반환한다.
3. `items`를 `productId` 오름차순으로 정렬한 뒤 짧은 1단계 예약(`잠금 획득`, `가용 재고 stock - reserved 확인`, `reserved += qty`, `잠금 해제`)만 수행하고 잠금을 즉시 해제한다. 재고가 모자라면 `status: 409`다.
4. 잠금이 풀린 상태에서 `await chargeExternalPg()`를 호출하고, 결과(`true`, `false`, 예외)에 따라 3단계(`잠금 획득`, 성공 시 `stock -= qty`와 `reserved -= qty`, 실패 시 `reserved -= qty`, `잠금 해제`)를 실행한다. 성공이면 `status: 201`, 실패나 예외면 `status: 502`다.
5. 실패한 요청은 키를 남기지 않는다. 같은 키로 다시 시도할 수 있어야 한다.

시작 재고는 상품 1이 `5`개, 상품 2가 `1`개다.

### 골격

```ts
// src/exercise/safe-bundle-checkout.ts
import { createHash } from 'node:crypto';
import { isValidItems, type OrderItem } from '../order-items';

interface StockSlot {
  stock: number;
  reserved: number;
}
interface IdemRecord {
  requestHash: string;
  orderIds?: number[]; // 아직 처리 중이면 비어 있다
}

export class SafeBundleCheckout {
  readonly stocks = new Map<number, StockSlot>([
    [1, { stock: 5, reserved: 0 }],
    [2, { stock: 1, reserved: 0 }],
  ]);
  private readonly idem = new Map<string, IdemRecord>();
  private readonly locks = new Set<number>();
  private seq = 1;

  // 하나라도 이미 잠겨 있으면 아무것도 잠그지 않고 오류를 던진다.
  private acquireLocksInOrder(sorted: OrderItem[]): void {
    if (sorted.some((line) => this.locks.has(line.productId))) {
      throw new Error('LOCK_CONTENTION');
    }
    for (const line of sorted) this.locks.add(line.productId);
  }

  private releaseLocks(sorted: OrderItem[]): void {
    for (const line of sorted) this.locks.delete(line.productId);
  }

  async checkout(
    idempotencyKey: string,
    items: OrderItem[],
    chargeExternalPg: () => Promise<boolean>,
  ): Promise<{ status: 200 | 201 | 400 | 409 | 422 | 502; orderIds?: number[] }> {
    // TODO 1: 입력 검증, requestHash 계산, 기존 키 대조(완료 200 재생, 지문 불일치 422, 처리 중 409), 키 선점
    // TODO 2: productId 오름차순 정렬 후 1단계 예약 (잠금 → 가용 재고 확인 → reserved 증가 → 잠금 해제)
    // TODO 3: 잠금 해제 상태에서 chargeExternalPg() 호출 후 3단계 확정 또는 보상 원복
    throw new Error('NOT_IMPLEMENTED');
  }
}
```

<details>
<summary><strong>모범 답안 보기</strong></summary>

```ts
// src/exercise/safe-bundle-checkout.ts (모범 답안: checkout 메서드만 채운다)
async checkout(
  idempotencyKey: string,
  items: OrderItem[],
  chargeExternalPg: () => Promise<boolean>,
): Promise<{ status: 200 | 201 | 400 | 409 | 422 | 502; orderIds?: number[] }> {
  if (!isValidItems(items)) return { status: 400 };

  const sorted = [...items].sort((a, b) => a.productId - b.productId);
  // 해시는 요청한 그대로의 items로 계산한다. 락과 재고 처리는 정렬된 sorted로 한다.
  const requestHash = createHash('sha256')
    .update(JSON.stringify({ items }))
    .digest('hex');

  const prev = this.idem.get(idempotencyKey);
  if (prev) {
    if (prev.requestHash !== requestHash) return { status: 422 };
    return prev.orderIds ? { status: 200, orderIds: prev.orderIds } : { status: 409 };
  }
  // 처리 중 표시. 아래 await 전에 선점해야 같은 키의 동시 요청이 중복 결제하지 않는다.
  this.idem.set(idempotencyKey, { requestHash });

  // 1단계: 단기 예약 후 즉시 락 반납
  this.acquireLocksInOrder(sorted);
  try {
    for (const line of sorted) {
      const slot = this.stocks.get(line.productId);
      if (!slot || slot.stock - slot.reserved < line.quantity) {
        this.idem.delete(idempotencyKey); // 실패한 키는 남기지 않는다
        return { status: 409 };
      }
    }
    for (const line of sorted) {
      this.stocks.get(line.productId)!.reserved += line.quantity;
    }
  } finally {
    this.releaseLocks(sorted);
  }

  // 2단계: 락 없이 외부 결제 호출
  let pgOk = false;
  try {
    pgOk = await chargeExternalPg();
  } catch {
    pgOk = false;
  }

  // 3단계: 확정 또는 보상 원복
  this.acquireLocksInOrder(sorted);
  try {
    for (const line of sorted) {
      const slot = this.stocks.get(line.productId)!;
      if (pgOk) slot.stock -= line.quantity;
      slot.reserved -= line.quantity;
    }
    if (!pgOk) {
      this.idem.delete(idempotencyKey);
      return { status: 502 };
    }
    const orderIds = sorted.map(() => this.seq++);
    this.idem.set(idempotencyKey, { requestHash, orderIds });
    return { status: 201, orderIds };
  } finally {
    this.releaseLocks(sorted);
  }
}
```

</details>

### 채점 테스트

```ts
// test/safe-bundle-checkout.spec.ts
import { SafeBundleCheckout } from '../src/exercise/safe-bundle-checkout';

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));
const ok = async () => true;
const decline = async () => false;
const lines = (...ids: number[]) => ids.map((productId) => ({ productId, quantity: 1 }));

describe('SafeBundleCheckout', () => {
  it('정상 결제는 201이고 재고가 확정된다', async () => {
    const c = new SafeBundleCheckout();
    const r = await c.checkout('k1', lines(2, 1), ok);
    expect(r.status).toBe(201);
    expect(r.orderIds).toHaveLength(2);
    expect(c.stocks.get(1)).toEqual({ stock: 4, reserved: 0 });
    expect(c.stocks.get(2)).toEqual({ stock: 0, reserved: 0 });
  });

  it('같은 키를 재전송하면 재고를 더 깎지 않고 같은 orderIds를 200으로 돌려준다', async () => {
    const c = new SafeBundleCheckout();
    const first = await c.checkout('k1', lines(1, 2), ok);
    const retry = await c.checkout('k1', lines(1, 2), ok);
    expect(retry).toEqual({ status: 200, orderIds: first.orderIds });
    expect(c.stocks.get(1)).toEqual({ stock: 4, reserved: 0 });
  });

  it('같은 키에 다른 items를 보내면 422', async () => {
    const c = new SafeBundleCheckout();
    await c.checkout('k1', lines(1), ok);
    expect((await c.checkout('k1', [{ productId: 1, quantity: 2 }], ok)).status).toBe(422);
  });

  it('PG가 거절하면 502이고 예약이 원복되며 같은 키로 다시 시도할 수 있다', async () => {
    const c = new SafeBundleCheckout();
    expect((await c.checkout('k1', lines(2), decline)).status).toBe(502);
    expect(c.stocks.get(2)).toEqual({ stock: 1, reserved: 0 });
    expect((await c.checkout('k1', lines(2), ok)).status).toBe(201);
  });

  it('PG가 예외를 던져도 502이고 예약이 원복된다', async () => {
    const c = new SafeBundleCheckout();
    const r = await c.checkout('k1', lines(2), async () => {
      throw new Error('timeout');
    });
    expect(r.status).toBe(502);
    expect(c.stocks.get(2)).toEqual({ stock: 1, reserved: 0 });
  });

  it('재고가 모자라면 409이고 키가 남지 않는다', async () => {
    const c = new SafeBundleCheckout();
    await c.checkout('k1', lines(2), ok);
    expect((await c.checkout('k2', lines(1, 2), ok)).status).toBe(409);
    expect(c.stocks.get(1)).toEqual({ stock: 5, reserved: 0 }); // 상품 1의 예약도 남지 않는다
    c.stocks.get(2)!.stock = 3; // 재고를 보충하면 같은 키로 성공한다
    expect((await c.checkout('k2', lines(1, 2), ok)).status).toBe(201);
  });

  it('[2, 1]과 [1, 2] 요청을 동시에 실행해도 끝까지 진행한다', async () => {
    const c = new SafeBundleCheckout();
    c.stocks.get(2)!.stock = 5;
    const results = await Promise.all([
      c.checkout('a', lines(2, 1), async () => (await sleep(10), true)),
      c.checkout('b', lines(1, 2), async () => (await sleep(10), true)),
    ]);
    expect(results.map((r) => r.status)).toEqual([201, 201]);
  });

  it('외부 결제 중에는 잠금을 쥐지 않고, 같은 키의 동시 요청은 409다', async () => {
    const c = new SafeBundleCheckout();
    const locks = (c as unknown as { locks: Set<number> }).locks;
    let lockCountDuringPg = -1;
    const slow = async () => {
      lockCountDuringPg = locks.size;
      await sleep(20);
      return true;
    };
    const [first, second] = await Promise.all([
      c.checkout('dup', lines(1), slow),
      c.checkout('dup', lines(1), slow),
    ]);
    expect([first.status, second.status]).toEqual([201, 409]);
    expect(lockCountDuringPg).toBe(0);
    expect(c.stocks.get(1)).toEqual({ stock: 4, reserved: 0 });
  });

  it.each([
    ['빈 배열', []],
    ['수량 0', [{ productId: 1, quantity: 0 }]],
    ['음수 수량', [{ productId: 1, quantity: -1 }]],
    ['중복 상품', [{ productId: 1, quantity: 1 }, { productId: 1, quantity: 1 }]],
  ])('경계값 거절: %s', async (_name, items) => {
    const c = new SafeBundleCheckout();
    expect((await c.checkout('k', items, ok)).status).toBe(400);
    expect(c.stocks.get(1)).toEqual({ stock: 5, reserved: 0 });
  });
});
```

### 채점 기준

1. **원본 페이로드 해시와 정렬된 처리의 구분**: `requestHash`는 요청한 그대로의 `items`로 계산해야 클라이언트가 의도한 호출과 다른 재사용을 잡아낸다. 잠금 획득과 재고 처리는 반드시 `sorted` 배열로 해야 교착 상태를 막는다.
2. **예약과 확정의 `finally` 락 해제**: 1단계에서 `409`로 일찍 `return`해도 `finally`가 실행되어 `locks`가 새지 않는다.
3. **키 선점과 실패 시 정리**: 결제 전에 처리 중 표시를 남겨 같은 키의 동시 요청이 이중 결제하지 못하게 하고, 재고 부족이나 결제 실패에서는 키를 지워 사용자가 다시 시도할 수 있게 한다.
4. **PG 실패 시 `reserved` 원복**: `pgOk === false`일 때 `slot.reserved -= line.quantity`로 가용 재고가 즉시 복구되고 `idem.set`이 호출되지 않는다.

## 면접 꼬리질문

<details>
<summary><strong>Q1. <code>Idempotency-Key</code>가 <code>P2002</code>로 충돌했을 때 <code>replay()</code> 안에서 <code>saved.orderId</code>가 <code>null</code>인 경우가 생길 수 있나요?</strong></summary>

이 코드에서는 키 생성과 결과 기록이 한 트랜잭션이라 커밋된 행의 `orderId`는 항상 채워져 있다. 후행 트랜잭션은 선행 트랜잭션이 커밋하거나 롤백할 때까지 기다린 뒤 `P2002`를 받기 때문이다. 다만 키를 먼저 커밋하고 처리를 이어 가는 구조로 바뀌면 `null`이 보일 수 있어, 3.1절처럼 `409`("처리 중")로 방어해 둔다.

</details>

<details>
<summary><strong>Q2. <code>createBundle</code>에서 <code>tx.$queryRaw</code> 대신 <code>this.prisma.$queryRaw</code>를 쓰면 왜 재고 잠금이 깨지나요?</strong></summary>

`this.prisma.$queryRaw`는 트랜잭션에 묶인 커넥션이 아니라 풀의 별도 커넥션에서 실행되고 곧바로 자동 커밋된다. 그러면 `FOR UPDATE`로 잡은 행 잠금이 즉시 풀린다. 이어지는 `tx.product.update`는 잠금 없이 오래된 `stock` 값으로 덮어써 초과 판매가 생긴다.

</details>

<details>
<summary><strong>Q3. 예약과 결제가 성공했는데 3단계 DB 확정 직전에 서버가 죽으면 어떻게 하나요?</strong></summary>

로컬 DB 트랜잭션을 둘로 쪼갠 이상 2단계와 3단계 사이의 크래시는 분산 트랜잭션 경계 문제다. PG에 넘기는 `orderId`를 PG 쪽 멱등키로 써서 중복 승인을 막고, 1단계에서 `PENDING` 예약과 만료 시각을 기록해 둔다. 대사 작업이 오래된 `PENDING`을 PG 조회 API와 대조해 승인된 건은 확정하고 미승인 건은 `reserved`를 되돌린다.

</details>

<details>
<summary><strong>Q4. 결제 응답이 시간 초과로 끊겨 "실패"로 보고 예약을 되돌렸는데 PG가 실제로 승인했다면요?</strong></summary>

고객은 돈을 냈지만 주문이 확정되지 않은 최악의 경우다. 시간 초과는 "실패"가 아니라 "결과를 모른다"에 가까우므로, PG에 주문 번호를 멱등키로 넘기고 승인 여부를 나중에 조회해 대사한 뒤 확정하거나 환불해야 한다.

</details>

<details>
<summary><strong>Q5. 낙관적 락과 <code>FOR UPDATE</code>는 어떤 기준으로 고르나요?</strong></summary>

충돌이 잦고 트랜잭션이 짧은 재고 차감은 DB가 줄을 세우는 잠금이 유리하다. 사람이 화면을 오래 열어 두고 충돌이 드문 설정 편집은 잠그지 않고 저장 시점에 버전만 비교하는 낙관적 락이 맞다. 기준은 충돌 빈도와 상태를 쥐고 있는 시간이다.

</details>

## 선택 치트시트

| 상황 | 선택 | 위치 |
| :--- | :--- | :--- |
| 단일 행 수치 차감(재고 1개 품목, 포인트 잔액) | 조건부 `UPDATE`(`updateMany`의 `where: { id, stock: { gte: qty } }`)와 `count`로 `404`와 `409` 분기 | 2.3 |
| 동시 50건처럼 요청이 몰려 트랜잭션 시작 시간 초과가 남 | `$transaction`의 `maxWait`와 `timeout` 옵션 | 2.3 |
| 다중 행 원자적 차감(장바구니 번들, 계좌 이체) | `productId` 오름차순 정렬 뒤 트랜잭션 안에서 `SELECT ... FOR UPDATE` | 4.1 |
| 교착 상태(`40P01`) 재현 | 정렬하지 않은 교차 잠금 테스트 | 4.4 |
| 동시 취소 등 상태 전이의 중복 방지 | 대상 행을 `FOR UPDATE`로 잠그고 상태 확인 | 4.1 |
| 네트워크 재시도 중복 방어(`POST /orders`, 결제 요청) | 트랜잭션 첫 문장에서 `Idempotency-Key` `INSERT`, `P2002` 시 재생 | 3.1 |
| 같은 키에 다른 내용이 온 경우 | `requestHash` 대조 뒤 `422` | 3.2 |
| 느린 외부 API가 낀 워크플로(결제, 택배, LLM 호출) | 예약, 외부 호출(커넥션 점유 0ms), 확정 또는 보상 | 5.3 |
| 승인 뒤 확정이 실패하거나 서버가 죽은 경우 | 만료 시각과 PG 대사 | 5장 확인 문제, 면접 Q3 |
| 사람이 오래 여는 저경합 편집(상점 설정, 문서 편집) | `version`과 `ETag`·`If-Match`(누락 `428`, 충돌 `412`) | 6.1, 6.2 |
| 풀 위의 멀티테넌트 RLS | `set_config(..., true)`로 트랜잭션 단위 주입, 모의 객체는 `finally` 복원 | 6.3 |
| 1회용 교환 코드 | 조회와 동시에 삭제 | 6.1 |
| 환경에 따라 어떤 방어를 고를지 | 외부 호출이 있나, 충돌이 잦은가, 상태를 오래 쥐는가 | 7.1 |
| 순수 TypeScript로 원리 설명(면접) | 행 잠금 모사, 정렬된 잠금, 예약과 보상 | 1.1 |
