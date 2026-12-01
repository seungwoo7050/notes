# TypeScript (NestJS · SQL) — RDBMS 쿼리 최적화, N+1 배치 로딩 및 복합 커서 페이지네이션

> **기준 환경**: TypeScript 5.7+ · Node.js 22.13+ (`node:sqlite`) · NestJS 11 · Vitest 3
> **선행 원리 노트**: [nodejs-nestjs.md](../../web/nodejs-nestjs.md#layered-di-active-record-vs-data-mapper) (구획 7) · [02-storage-and-data-pipelines.md](../../cs/systems/02-storage-and-data-pipelines.md#cbo-statistics-and-explain-analyze) (구획 1–2)

## 이 문서의 목적

**DB 왕복 횟수와 인덱스가 읽는 범위를 코드로 통제하고, 그 결과를 쿼리 수와 실행 계획으로 확인할 수 있게 되는 것이 목적이다.** 게시글과 댓글, 할 일 목록, 브랜드 월별 리포트를 조회하는 작은 NestJS API를 SQLite 위에 만들며, 같은 원칙이 여러 환경에서 어떻게 달라지는지 비교한다.

| 용도 | 읽는 방법 |
| :--- | :--- |
| 기본기 학습 | 0장부터 순서대로 읽고, 코드를 파일로 옮겨 테스트를 돌린다. |
| 라이브 코딩·면접 대비 | 각 장의 한 줄 요약, 오답 해부, 확인 문제를 읽고 1장 원형과 종합 실습을 직접 다시 구현한다. |
| 실무 참고 | [선택 치트시트](#선택-치트시트)에서 상황을 찾아 해당 절로 이동한다. |

**대상 독자**: 프로그래밍 경험은 있지만 SQL 최적화나 NestJS가 처음이거나 잊은 사람. 이미 아는 장은 건너뛰어도 된다. 1장은 프레임워크와 DB 없이 읽을 수 있다.

로컬 개발 DB에 행이 20건뿐일 때는 문제없던 API도 운영 규모의 데이터에서는 세 곳에서 동시에 무너질 수 있다.

- 게시글 500건을 조회한 뒤 반복문에서 댓글을 한 건씩 읽으면 `1 + 500 = 501`회의 DB 왕복이 생긴다. 그렇다고 무조건 `LEFT JOIN`으로 합치면 10KB짜리 게시글 본문이 댓글 50개마다 50번 중복 전송된다.
- `OFFSET 100000 LIMIT 20`으로 뒷페이지를 읽으면 앞의 10만 행을 읽고 버려서 뒤 페이지일수록 느려진다. 그렇다고 `WHERE created_at < ?` 하나만 쓰는 커서는 같은 시각에 저장된 행이 페이지 경계에서 영구히 빠진다.
- `idx_reports_brand_date(brand_code, created_at)` 복합 인덱스가 있어도 `WHERE LOWER(brand_code) = LOWER(?) AND strftime('%Y-%m', created_at) = ?`처럼 컬럼을 함수로 감싸면 인덱스로 검색 범위를 좁히지 못한다.

### 채용 공고의 문구가 실제로 묻는 것

- `"RDBMS 데이터 모델링 및 SQL/ORM 쿼리 최적화"`
- `"N+1 문제 해결 및 대용량 커서 페이지네이션 구현"`

이 문구는 위 세 곳을 SQL, 인덱스, 실행 계획 수준에서 설명하고 증명하라는 뜻이다. 다음 네 가지 설계 규칙을 코드로 강제할 수 있는지를 묻는다.

1. **쿼리 왕복 횟수의 상수화**: 부모 목록을 1회 조회한 뒤 비어 있으면 즉시 `[]`를 반환한다. 비어 있지 않으면 `WHERE article_id IN (?, ...)` 한 번으로 자식을 일괄 조회하고, 메모리 `Map`으로 `O(N + M)`에 조립한다.
2. **Eager `LEFT JOIN`과 배치 `WHERE IN`의 트레이드오프 구분**: `LEFT JOIN`은 쿼리가 1회지만 부모의 큰 텍스트 컬럼(`content`)이 자식 수만큼 반복 전송된다. 본문이 큰 게시판에서는 배치를 기본으로 두고 쿼리 수 계측(`$queryCount`)으로 확인한다.
3. **복합 Keyset 커서 `(created_at, id)`와 `limit + 1` 선독**: `ORDER BY created_at DESC, id DESC`와 방향까지 맞춘 인덱스 `idx_todos_cursor(created_at DESC, id DESC)` 위에서 `WHERE (created_at < ? OR (created_at = ? AND id < ?)) LIMIT limit + 1`을 실행한다. 무거운 `COUNT(*)` 없이 `nextCursor`의 유무를 정한다.
4. **SARGable(Search Argument Able) 조건식과 반열림 구간 `[start, end)`**: 저장할 때 문자열을 정규화(`brand_code` 대문자화)하고, 날짜 범위는 `created_at >= start AND created_at < end`로 바꾼다. `EXPLAIN QUERY PLAN`에서 `SEARCH ... USING INDEX`를 확인하고, 오프셋 목록 API에는 `pageSize` 상한 `[1, 100]`을 강제한다.

## 목차

- [0장. 시작하기](#0장-시작하기)
- [1장. 원형: 프레임워크 없이 배치 조립과 커서 만들기](#1장-원형-프레임워크-없이-배치-조립과-커서-만들기)
- [2장. 부모-자식 로딩: N+1, Eager JOIN, `WHERE IN` 배치](#2장-부모-자식-로딩-n1-eager-join-where-in-배치)
- [3장. 복합 Keyset 커서 페이지네이션](#3장-복합-keyset-커서-페이지네이션)
- [4장. SARGable 월별 리포트와 오프셋 경계](#4장-sargable-월별-리포트와-오프셋-경계)
- [5장. 환경별 변주: 같은 원칙, 다른 환경](#5장-환경별-변주-같은-원칙-다른-환경)
- [종합 실습: `MiniQueryEngine`](#종합-실습-miniqueryengine)
- [면접 꼬리질문](#면접-꼬리질문)
- [선택 치트시트](#선택-치트시트)

---

<a id="ch0-getting-started"></a>
## 0장. 시작하기

### 0.1 설정 파일, 검증 명령, 도구가 해 주지 않는 것

```bash
npx @nestjs/cli@11 new query-lab --package-manager npm --skip-git
cd query-lab
```

이 문서의 코드는 다음 구조로 놓는다.

```text
query-lab/
├── package.json
├── tsconfig.json
├── vitest.config.ts
├── src/
│   ├── sqlite.ts            (node:sqlite 불러오기)
│   ├── prototype.ts         (1장: 순수 TypeScript 원형)
│   ├── orm-n-plus-one.ts    (2장: Prisma 모양 클라이언트와 세 전략)
│   ├── sqlite-store.ts      (2장: 실제 SQL 저장소)
│   ├── auth.ts              (3장: 자리 표시용 가드)
│   ├── patterns.ts          (3장: 스키마, 커서 서비스, 할 일 서비스, 컨트롤러)
│   ├── http-app.ts          (3장: 모듈 배선)
│   └── reports.ts           (4장: 월별 리포트와 오프셋 목록)
├── test/
│   ├── prototype.test.ts
│   ├── mock-prisma.ts
│   ├── orm-n-plus-one.test.ts
│   ├── patterns.test.ts
│   ├── http.e2e.test.ts
│   └── reports.test.ts
└── practice/                (종합 실습)
```

`package.json` (JSON은 주석을 쓸 수 없어 파일 이름을 블록 밖에 적는다.)

```json
{
  "name": "query-lab",
  "private": true,
  "engines": { "node": ">=22.13" },
  "scripts": {
    "typecheck": "tsc --noEmit",
    "test": "vitest run"
  },
  "dependencies": {
    "@nestjs/common": "^11.0.0",
    "@nestjs/core": "^11.0.0",
    "@nestjs/platform-express": "^11.0.0",
    "reflect-metadata": "^0.2.2",
    "rxjs": "^7.8.1"
  },
  "devDependencies": {
    "@nestjs/testing": "^11.0.0",
    "@types/express": "^5.0.0",
    "@types/node": "^22.13.0",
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
  "include": ["src", "test", "practice", "vitest.config.ts"]
}
```

```ts
// vitest.config.ts
import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    // 종합 실습 테스트는 TODO를 채우기 전에는 실패하므로 기본 실행에서 뺀다.
    include: process.env.PRACTICE ? ['practice/**/*.test.ts'] : ['test/**/*.test.ts'],
  },
});
```

검증 명령은 두 개로 나눈다.

```bash
npm install
npm run typecheck
npm test
```

도구가 해 주지 않는 것은 다음과 같다.

- **테스트가 통과해도 타입이 맞는다는 뜻은 아니다.** Vitest는 타입을 검사하지 않고 변환만 하므로 `typecheck`를 따로 돌린다.
- **TypeScript의 타입은 실행 중에 사라진다.** DB에서 읽은 행과 HTTP 쿼리 문자열은 타입 선언만으로 검증되지 않는다.
- **Vitest가 쓰는 `esbuild`는 `emitDecoratorMetadata`를 지원하지 않는다.** 그래서 이 문서는 모든 생성자 주입에 `@Inject(...)`를 명시한다.
- **`npm test`는 응답 시간을 재지 않는다.** 이 문서의 테스트는 쿼리 수와 실행 계획을 확인한다. 성능은 운영에 가까운 데이터 양으로 따로 측정해야 한다.
- **`node:sqlite`는 동기 API다.** 오래 걸리는 쿼리는 그동안 다른 요청의 처리를 막는다. Node.js 버전에 따라 실험 기능 경고가 출력될 수 있다.
- Vite 계열 변환기가 `node:sqlite`를 내장 모듈로 인식하지 못하는 경우가 있어, 한 파일에서만 `process.getBuiltinModule`로 불러온다.

```ts
// src/sqlite.ts
const sqlite = process.getBuiltinModule('node:sqlite') as typeof import('node:sqlite');

// 값과 타입에 같은 이름을 쓰면 `new DatabaseSync(...)`와 `db: DatabaseSync`를 모두 쓸 수 있다.
export const DatabaseSync = sqlite.DatabaseSync;
export type DatabaseSync = InstanceType<typeof sqlite.DatabaseSync>;
```

### 0.2 용어

| 용어 | 뜻 |
| :--- | :--- |
| DB 왕복 | 애플리케이션이 SQL 하나를 보내고 결과를 받는 일. SQLite는 같은 프로세스에서 돌아 네트워크가 없지만, 서버형 DB에서는 왕복마다 지연이 붙는다. |
| N+1 쿼리 문제 | 부모 `N`건을 1회 쿼리로 가져온 뒤 각 부모의 자식을 반복문 안에서 `N`번 따로 조회해, 왕복 횟수가 `O(N)`으로 늘어나는 병목 |
| 배치 로딩 | 부모 ID를 모아 `WHERE ... IN (...)`으로 자식을 한꺼번에 조회하는 방법 |
| Eager 로딩 | 관계를 `JOIN`이나 `include` 옵션으로 한 번에 불러오는 방법 |
| 인덱스 | 지정한 컬럼 순서로 정렬해 둔 별도의 B-Tree 구조 |
| 실행 계획 | DB가 SQL을 어떻게 실행할지 알려 주는 정보. SQLite에서는 `EXPLAIN QUERY PLAN`으로 본다. |
| `SCAN` / `SEARCH` | 테이블이나 인덱스를 처음부터 훑는 방식 / 조건으로 일부 행만 골라 읽는 방식 |
| Keyset(커서) 페이지네이션 | `OFFSET`으로 앞선 행을 건너뛰는 대신, 직전 페이지 마지막 행의 정렬 키(`created_at`, `id`)를 `WHERE` 조건으로 넘겨 인덱스에서 바로 다음 행으로 점프하는 방식 |
| 타이브레이커 | 첫 정렬 값이 같을 때 순서를 확정하는 두 번째 값. 여기서는 `id` |
| 선독(Lookahead) | 다음 페이지가 있는지 알기 위해 `limit`보다 한 건 더 읽는 것 |
| SARGable | `WHERE` 좌변의 인덱스 컬럼을 함수나 산술로 가공하지 않아 인덱스로 검색 범위를 좁힐 수 있는 조건식의 성질 |
| 반열림 구간 | 시작은 포함하고 끝은 포함하지 않는 구간 `[start, end)` |

---

<a id="ch1-frameworkless-batch-and-cursor"></a>
## 1장. 원형: 프레임워크 없이 배치 조립과 커서 만들기

> **한 줄 요약**: DB 드라이버를 붙이기 전에 순수 함수 두 개로 "상수 왕복 배치 조립"과 "복합 Keyset 커서와 선독"의 조건식을 먼저 세운다.

### 1.1 완성 코드

```ts
// src/prototype.ts
export interface ProtoArticle {
  id: number;
  title: string;
}

export interface ProtoComment {
  id: number;
  articleId: number;
  content: string;
}

// Step ① 2-쿼리 배치 조립 원형: 빈 목록 조기 반환 + Map 그룹핑 O(N + M)
export async function loadArticlesBatchPrototype(
  fetchArticles: () => Promise<ProtoArticle[]>,
  fetchCommentsByArticleIds: (ids: number[]) => Promise<ProtoComment[]>,
) {
  const articles = await fetchArticles();
  if (articles.length === 0) {
    return [];
  }
  const comments = await fetchCommentsByArticleIds(articles.map((a) => a.id));
  const grouped = new Map<number, ProtoComment[]>();
  for (const comment of comments) {
    const bucket = grouped.get(comment.articleId) ?? [];
    bucket.push(comment);
    grouped.set(comment.articleId, bucket);
  }
  return articles.map((article) => ({
    ...article,
    comments: grouped.get(article.id) ?? [],
  }));
}

export interface ProtoCursorItem {
  id: number;
  createdAt: string;
  title: string;
}

// Step ② 복합 Keyset 커서 원형: (createdAt DESC, id DESC) 정렬 + 타이브레이커 + limit + 1 선독
export function paginateKeysetPrototype<T extends ProtoCursorItem>(
  sortedDesc: T[],
  limit: number,
  cursor?: string,
): { items: T[]; nextCursor: string | null } {
  let rows = sortedDesc;
  if (cursor !== undefined) {
    let parsed: unknown;
    try {
      parsed = JSON.parse(Buffer.from(cursor, 'base64url').toString('utf8'));
    } catch {
      // 빈 문자열이나 깨진 문자열은 JSON.parse가 던지므로 같은 오류로 통일한다.
      throw new Error('Invalid cursor format');
    }
    if (
      !Array.isArray(parsed) ||
      parsed.length !== 2 ||
      typeof parsed[0] !== 'string' ||
      parsed[0].length === 0 ||
      typeof parsed[1] !== 'number' ||
      !Number.isInteger(parsed[1]) ||
      parsed[1] <= 0
    ) {
      throw new Error('Invalid cursor format');
    }
    const [cursorCreatedAt, cursorId] = parsed as [string, number];
    rows = sortedDesc.filter(
      (item) =>
        item.createdAt < cursorCreatedAt ||
        (item.createdAt === cursorCreatedAt && item.id < cursorId),
    );
  }

  const lookahead = rows.slice(0, limit + 1);
  const hasMore = lookahead.length > limit;
  const items = lookahead.slice(0, limit);
  const last = items[items.length - 1];
  const nextCursor =
    hasMore && last
      ? Buffer.from(JSON.stringify([last.createdAt, last.id])).toString('base64url')
      : null;

  return { items, nextCursor };
}
```

### 1.2 입력 추적 기준선

2장부터 4장까지 다음 두 시나리오를 같은 입력으로 계속 쓴다.

**부모-자식 배치 추적선**: 게시글 3건(`id=1, 2, 3`)과 댓글 3건이 있다. 댓글 `id=1, 2`는 `articleId=1`, 댓글 `id=3`은 `articleId=2`에 달렸고, 게시글 `3`은 댓글이 없다.

| 전략 | 쿼리 수 |
| :--- | :--- |
| N+1 | `1 + 3 = 4`회(게시글이 `10`건이면 `11`회) |
| Eager | `1`회 |
| 배치 | `2`회(게시글이 `0`건이면 `1`회) |

**동률 타임스탬프 Keyset 추적선**: 할 일 4건이 있다.

| `id` | `createdAt` | 제목 |
| :--- | :--- | :--- |
| 2 | `2026-05-01T09:00:00.000Z` | `Old Item` |
| 3 | `2026-05-02T10:00:00.000Z` | `Tie A` |
| 4 | `2026-05-02T10:00:00.000Z` | `Tie B` (`id=3`과 시각이 같다) |
| 1 | `2026-05-03T12:00:00.000Z` | `Write E2E Tests` |

내림차순 정렬은 `[1, 4, 3, 2]`다. `limit=2`로 1페이지를 조회하면 `limit + 1 = 3`건(`[1, 4, 3]`)을 먼저 읽는다. 3건이 읽혔으므로 `hasMore = true`다. 응답은 `[1, 4]`와 `('2026-05-02T10:00:00.000Z', 4)`로 만든 커서다.

2페이지에서는 `created_at < '2026-05-02T10:00:00.000Z' OR (created_at = '2026-05-02T10:00:00.000Z' AND id < 4)`가 실행된다. 같은 시각의 `id=3`이 빠지지 않아 `[3, 2]`와 `nextCursor: null`로 끝난다.

### 1.3 테스트

```ts
// test/prototype.test.ts
import { describe, expect, it } from 'vitest';
import { loadArticlesBatchPrototype, paginateKeysetPrototype } from '../src/prototype';

const todos = [
  { id: 1, createdAt: '2026-05-03T12:00:00.000Z', title: 'Write E2E Tests' },
  { id: 4, createdAt: '2026-05-02T10:00:00.000Z', title: 'Tie B' },
  { id: 3, createdAt: '2026-05-02T10:00:00.000Z', title: 'Tie A' },
  { id: 2, createdAt: '2026-05-01T09:00:00.000Z', title: 'Old Item' },
];

describe('1장 원형', () => {
  it('게시글이 없으면 댓글 조회를 하지 않는다', async () => {
    let commentCalls = 0;
    const result = await loadArticlesBatchPrototype(
      async () => [],
      async () => {
        commentCalls += 1;
        return [];
      },
    );
    expect(result).toEqual([]);
    expect(commentCalls).toBe(0);
  });

  it('댓글 없는 게시글은 빈 배열을 갖는다', async () => {
    const result = await loadArticlesBatchPrototype(
      async () => [
        { id: 1, title: 'a' },
        { id: 3, title: 'c' },
      ],
      async () => [{ id: 1, articleId: 1, content: 'x' }],
    );
    expect(result.map((a) => a.comments.length)).toEqual([1, 0]);
  });

  it('동률 시각의 행을 빠뜨리지 않는다', () => {
    const first = paginateKeysetPrototype(todos, 2);
    expect(first.items.map((t) => t.id)).toEqual([1, 4]);
    const second = paginateKeysetPrototype(todos, 2, first.nextCursor ?? undefined);
    expect(second.items.map((t) => t.id)).toEqual([3, 2]);
    expect(second.nextCursor).toBeNull();
  });

  it.each([
    '',
    'not-a-cursor',
    Buffer.from(JSON.stringify([123, '4'])).toString('base64url'),
    Buffer.from(JSON.stringify(['2026-05-02T10:00:00.000Z', -1])).toString('base64url'),
  ])('잘못된 커서를 거절한다: %j', (cursor) => {
    expect(() => paginateKeysetPrototype(todos, 2, cursor)).toThrow('Invalid cursor format');
  });
});
```

---

<a id="ch2-parent-child-n-plus-one-batching"></a>
## 2장. 부모-자식 로딩: N+1, Eager JOIN, `WHERE IN` 배치

> **한 줄 요약**: 부모 ID를 모아 자식을 한꺼번에 읽고, `Map`으로 한 번에 조립한다.

### 2.1 세 가지 전략

| 전략 | 게시글 N건일 때 쿼리 수 | 비용의 성격 |
| :--- | :--- | :--- |
| N+1 | `1 + N` | 왕복이 부모 수만큼 늘어난다. |
| Eager `JOIN` | `1` | 부모 컬럼이 자식 행마다 반복된다. |
| 배치 `WHERE IN` | N이 0이면 `1`, 1~500이면 `2` | 부모와 자식을 각각 한 번씩 받는다. |

배치의 500은 2.3절의 코드가 정한 묶음 크기다. SQL 하나에 넣을 수 있는 `?`의 개수에는 상한이 있어서, ID가 많으면 나누어 보낸다.

### 2.2 Prisma 모양 클라이언트와 세 전략

ORM 계층의 세 전략을 같은 결과를 내는 함수로 나란히 구현하고, 쿼리 수 `$queryCount`로 비교한다. 아래 `QueryCountingPrismaClient`는 Prisma의 `findMany` 모양만 흉내 낸 최소 인터페이스다. 실제 Prisma 없이도 쿼리 수를 셀 수 있게 해 준다.

```ts
// src/orm-n-plus-one.ts
export interface ArticleRecord {
  id: number;
  title: string;
  authorId: number;
}

export interface CommentRecord {
  id: number;
  articleId: number;
  content: string;
}

export interface ArticleWithComments extends ArticleRecord {
  comments: CommentRecord[];
}

export interface QueryCountingPrismaClient {
  article: {
    findMany(args?: { include?: { comments?: boolean }; where?: Record<string, any> }): Promise<any[]>;
  };
  comment: {
    findMany(args?: { where?: { articleId?: number | { in: number[] }; [key: string]: any } }): Promise<CommentRecord[]>;
  };
  $queryCount: number;
  $resetQueryCount(): void;
}

// 전략 1. N+1 (안티패턴): 게시글 1회 + 게시글마다 댓글 1회 = 1+N회
export async function fetchArticlesWithCommentsNPlusOne(
  prisma: QueryCountingPrismaClient,
): Promise<ArticleWithComments[]> {
  const articles: ArticleRecord[] = await prisma.article.findMany();
  const results: ArticleWithComments[] = [];

  for (const article of articles) {
    const comments = await prisma.comment.findMany({
      where: { articleId: article.id },
    });
    results.push({
      ...article,
      comments,
    });
  }

  return results;
}

// 전략 2. Eager Loading: include 옵션으로 관계 로딩을 1회 쿼리로 처리
export async function fetchArticlesWithCommentsEager(
  prisma: QueryCountingPrismaClient,
): Promise<ArticleWithComments[]> {
  const articlesWithComments = await prisma.article.findMany({
    include: { comments: true },
  });
  return articlesWithComments;
}

// 전략 3. Batch Loading (DataLoader 패턴): 게시글 ID를 모아 WHERE IN 1회로 댓글 일괄 조회 후 Map 그룹핑
export async function fetchArticlesWithCommentsBatch(
  prisma: QueryCountingPrismaClient,
): Promise<ArticleWithComments[]> {
  const articles: ArticleRecord[] = await prisma.article.findMany();
  if (articles.length === 0) {
    return [];
  }

  const articleIds = articles.map((a) => a.id);
  const comments = await prisma.comment.findMany({
    where: { articleId: { in: articleIds } },
  });

  const commentsByArticleId = new Map<number, CommentRecord[]>();
  for (const comment of comments) {
    const group = commentsByArticleId.get(comment.articleId) || [];
    group.push(comment);
    commentsByArticleId.set(comment.articleId, group);
  }

  return articles.map((article) => ({
    ...article,
    comments: commentsByArticleId.get(article.id) || [],
  }));
}
```

기준선(게시글 3건, 댓글 3건)을 통과시키면 `N+1`은 루프를 3번 돌며 `$queryCount = 4`를 기록한다. 배치는 게시글 1회와 `where: { articleId: { in: [1, 2, 3] } }` 1회로 `$queryCount = 2`다.

`articles.map` 안에서 `comments.filter(...)`를 매번 돌리면 쿼리는 2번이어도 조립 비용이 `O(N × M)`으로 커진다. `Map<number, CommentRecord[]>`로 한 번만 훑으면 `O(N + M)`이다.

전략 2의 "1회"는 이 문서의 계측 클라이언트가 `include`를 쿼리 1회로 세는 모델이다. 실제 Prisma에서 `include`가 쿼리 몇 번이 되는지는 버전과 `relationLoadStrategy` 설정에 따라 다르다. 관계를 조인 1회로 읽는 전략과 테이블마다 쿼리를 보내는 전략이 따로 있으므로, 사용하는 버전의 쿼리 로그를 켜서 실제 SQL을 확인한다.

### 2.3 실제 SQLite 저장소의 `LEFT JOIN`과 `WHERE IN` 배치

SQL 계층에서 보면 Eager와 배치의 전송량 차이가 그대로 드러난다. 아래 `SqliteStore`는 모든 조회를 `allQuery`로 모아 실제 쿼리 수 `queryCount`를 센다. 이어지는 `createSqlitePrismaAdapter`가 이 저장소를 2.2절의 인터페이스에 맞춰 준다.

```ts
// src/sqlite-store.ts
import { DatabaseSync } from './sqlite';
import type { QueryCountingPrismaClient } from './orm-n-plus-one';

export interface SqliteCommentRecord {
  id: number;
  articleId: number;
  authorId: number;
  content: string;
  createdAt: string;
}

export interface SqliteArticleRecord {
  id: number;
  title: string;
  content: string;
  authorId: number;
  createdAt: string;
}

export interface SqliteArticleWithComments extends SqliteArticleRecord {
  comments: SqliteCommentRecord[];
}

interface RawArticleRow {
  id: number;
  title: string;
  content: string;
  author_id: number;
  created_at: string;
}

interface RawCommentRow {
  id: number;
  article_id: number;
  author_id: number;
  content: string;
  created_at: string;
}

interface RawArticleCommentJoinRow {
  article_id: number;
  article_title: string;
  article_content: string;
  article_author_id: number;
  article_created_at: string;
  comment_id: number | null;
  comment_author_id: number | null;
  comment_content: string | null;
  comment_created_at: string | null;
}

function mapArticleRow(row: RawArticleRow): SqliteArticleRecord {
  return {
    id: row.id,
    title: row.title,
    content: row.content,
    authorId: row.author_id,
    createdAt: row.created_at,
  };
}

function mapCommentRow(row: RawCommentRow): SqliteCommentRecord {
  return {
    id: row.id,
    articleId: row.article_id,
    authorId: row.author_id,
    content: row.content,
    createdAt: row.created_at,
  };
}

const SCHEMA = `
  CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    author_id INTEGER NOT NULL,
    created_at TEXT NOT NULL
  );
  CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL REFERENCES articles(id),
    author_id INTEGER NOT NULL,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
  );
  -- 외래 키를 선언해도 자식 컬럼의 인덱스는 따로 만들어야 한다.
  -- 없으면 WHERE article_id IN (...)이 댓글 테이블 전체를 훑는다.
  CREATE INDEX IF NOT EXISTS idx_comments_article ON comments(article_id, id);
`;

// SQL 하나에 묶을 수 있는 ? 개수에는 상한이 있으므로 ID를 이 크기로 나눠 보낸다.
const CHUNK_SIZE = 500;

export class SqliteStore {
  queryCount = 0;

  constructor(private readonly db: DatabaseSync) {
    this.db.exec(SCHEMA);
  }

  private allQuery<T>(sql: string, ...params: Array<string | number>): T[] {
    this.queryCount += 1;
    return this.db.prepare(sql).all(...params) as unknown as T[];
  }

  insertArticle(title: string, content: string, authorId: number, createdAt: string): number {
    const result = this.db
      .prepare('INSERT INTO articles (title, content, author_id, created_at) VALUES (?, ?, ?, ?)')
      .run(title, content, authorId, createdAt);
    return Number(result.lastInsertRowid);
  }

  insertComment(articleId: number, authorId: number, content: string, createdAt: string): number {
    const result = this.db
      .prepare('INSERT INTO comments (article_id, author_id, content, created_at) VALUES (?, ?, ?, ?)')
      .run(articleId, authorId, content, createdAt);
    return Number(result.lastInsertRowid);
  }

  findArticlesRaw(): SqliteArticleRecord[] {
    const rows = this.allQuery<RawArticleRow>(
      'SELECT id, title, content, author_id, created_at FROM articles ORDER BY id ASC',
    );
    return rows.map(mapArticleRow);
  }

  findCommentsByArticleIds(articleIds: number[]): SqliteCommentRecord[] {
    if (articleIds.length === 0) {
      return [];
    }
    const result: SqliteCommentRecord[] = [];
    for (let start = 0; start < articleIds.length; start += CHUNK_SIZE) {
      const chunk = articleIds.slice(start, start + CHUNK_SIZE);
      const placeholders = chunk.map(() => '?').join(', ');
      const rows = this.allQuery<RawCommentRow>(
        `SELECT id, article_id, author_id, content, created_at FROM comments WHERE article_id IN (${placeholders}) ORDER BY id ASC`,
        ...chunk,
      );
      result.push(...rows.map(mapCommentRow));
    }
    return result;
  }

  // 전략 2 (실제 SQL Eager JOIN): LEFT JOIN 1회로 부모·자식을 함께 조회
  findArticlesWithCommentsEager(): SqliteArticleWithComments[] {
    const rows = this.allQuery<RawArticleCommentJoinRow>(`
      SELECT
        a.id AS article_id,
        a.title AS article_title,
        a.content AS article_content,
        a.author_id AS article_author_id,
        a.created_at AS article_created_at,
        c.id AS comment_id,
        c.author_id AS comment_author_id,
        c.content AS comment_content,
        c.created_at AS comment_created_at
      FROM articles a
      LEFT JOIN comments c ON c.article_id = a.id
      ORDER BY a.id ASC, c.id ASC
    `);

    const byArticleId = new Map<number, SqliteArticleWithComments>();
    for (const row of rows) {
      let article = byArticleId.get(row.article_id);
      if (!article) {
        article = {
          id: row.article_id,
          title: row.article_title,
          content: row.article_content,
          authorId: row.article_author_id,
          createdAt: row.article_created_at,
          comments: [],
        };
        byArticleId.set(row.article_id, article);
      }
      // 댓글이 없는 게시글은 댓글 컬럼이 모두 NULL인 행 하나로 온다.
      if (
        row.comment_id !== null &&
        row.comment_author_id !== null &&
        row.comment_content !== null &&
        row.comment_created_at !== null
      ) {
        article.comments.push({
          id: row.comment_id,
          articleId: row.article_id,
          authorId: row.comment_author_id,
          content: row.comment_content,
          createdAt: row.comment_created_at,
        });
      }
    }

    return Array.from(byArticleId.values());
  }

  // 전략 3 (실제 SQL Batch WHERE IN): 게시글 1회 + WHERE article_id IN (...) 1회 = 총 2회(빈 목록이면 1회)
  findArticlesWithCommentsBatch(): SqliteArticleWithComments[] {
    const articles = this.findArticlesRaw();
    if (articles.length === 0) {
      return [];
    }

    const articleIds = articles.map((article) => article.id);
    const comments = this.findCommentsByArticleIds(articleIds);
    const commentsByArticleId = new Map<number, SqliteCommentRecord[]>();
    for (const comment of comments) {
      const group = commentsByArticleId.get(comment.articleId) ?? [];
      group.push(comment);
      commentsByArticleId.set(comment.articleId, group);
    }

    return articles.map((article) => ({
      ...article,
      comments: commentsByArticleId.get(article.id) ?? [],
    }));
  }
}

// SqliteStore를 Prisma 모양으로 감싼다. $queryCount는 저장소가 실제로 보낸 SQL 수다.
export function createSqlitePrismaAdapter(store: SqliteStore): QueryCountingPrismaClient {
  return {
    article: {
      async findMany(args) {
        return args?.include?.comments
          ? store.findArticlesWithCommentsEager()
          : store.findArticlesRaw();
      },
    },
    comment: {
      async findMany(args) {
        const condition = args?.where?.articleId;
        if (condition === undefined) {
          throw new Error('articleId condition is required');
        }
        const ids = typeof condition === 'number' ? [condition] : condition.in;
        return store.findCommentsByArticleIds(ids);
      },
    },
    get $queryCount() {
      return store.queryCount;
    },
    $resetQueryCount() {
      store.queryCount = 0;
    },
  };
}
```

`findArticlesWithCommentsEager`는 쿼리가 1회뿐이다. 그러나 댓글이 50개 달린 게시글의 `a.content`가 50행마다 중복 전송되고, 조인하는 1:N 테이블이 2~3개로 늘면 행 수가 카티션 곱으로 불어난다. `findArticlesWithCommentsBatch`는 부모와 자식을 각각 정규화된 행으로 한 번씩만 전송해 페이로드 증폭을 막는다.

`findArticlesWithCommentsBatch`와 `findCommentsByArticleIds`는 둘 다 `length === 0`이면 일찍 반환한다. 부모가 0건일 때 결과가 뻔한 두 번째 왕복을 보내지 않기 위해서다. 일부 DB는 `IN ()`을 문법 오류로 거절하므로 이식 가능한 코드에서도 이 검사가 필요하다.

### 2.4 추적

게시글 `1, 2, 3`과 댓글 `1, 2`(게시글 `1`), `3`(게시글 `2`)에서 세 전략은 다음과 같이 실행된다.

| 전략 | 실행 순서 | 쿼리 수 |
| :--- | :--- | :--- |
| N+1 | 게시글 조회, 이어서 게시글 `1`, `2`, `3`의 댓글을 각각 조회 | 4 |
| Eager `JOIN` | 조인 결과 4행. 게시글 `1`이 2행, `2`가 1행, `3`이 댓글 없는 1행 | 1 |
| 배치 | 게시글 조회, 이어서 `IN (1, 2, 3)`으로 댓글 조회 | 2 |

`JOIN`의 비용은 반복되는 부모 데이터에서 나온다. 본문이 10KB인 게시글에 댓글이 50개면 본문이 50행에 실려 약 500KB가 된다. 서버형 DB에서는 이만큼이 네트워크로 전송된다. SQLite에서는 값을 읽어 객체로 바꾸는 비용이 된다.

배치가 항상 빠른 것은 아니다. 부모 컬럼이 작고 자식이 적으며 왕복 지연이 큰 환경에서는 `JOIN`이 유리할 수 있다. 두 전략을 실제 데이터로 측정해서 고른다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 부모 `0`건 조기 반환 | 결과가 뻔한 쿼리를 한 번 더 보낸다. `IN ()`을 거절하는 DB에서는 오류가 난다. |
| `idx_comments_article` | 댓글을 찾을 때 댓글 테이블을 훑을 수 있다. 쿼리 수가 2회여도 느려진다. |
| ID 묶음 크기 제한 | ID가 DB의 바인딩 상한을 넘으면 쿼리가 실패한다. |
| `Map` 그룹핑 | `filter`로 대신하면 조립 비용이 부모 수와 자식 수의 곱이 된다. |
| `$queryCount` 계측 | 쿼리 수가 늘어도 알아채지 못한다. |

배치는 두 쿼리 사이에 다른 연결이 데이터를 바꾸면 서로 다른 시점의 결과가 섞일 수 있다. 한 시점의 값이 필요하면 읽기 트랜잭션으로 묶고 DB의 격리 수준을 확인한다.

### 2.5 오답 해부

```ts
// 잘못된 코드: 동시에 보낼 뿐 SQL 실행 횟수는 여전히 1 + N회다.
async function fetchWithParallelNPlusOne(prisma: QueryCountingPrismaClient) {
  const articles = await prisma.article.findMany();
  return Promise.all(
    articles.map(async (article) => ({
      ...article,
      comments: await prisma.comment.findMany({ where: { articleId: article.id } }),
    })),
  );
}
```

- `t0`: 게시글 100건 목록 요청이 들어온다.
- `t1`: `Promise.all`이 100개의 `SELECT ... FROM comments WHERE article_id = ?`를 한꺼번에 커넥션 풀(예: 크기 10)에 보낸다.
- `t2`: 응답 시간은 순차 실행보다 줄어 보여도 왕복은 `101`회 그대로다. 풀보다 많은 쿼리는 대기하고, 동시 접속자가 20명만 되어도 2,000개 쿼리가 풀을 차지해 다른 API가 쓸 연결까지 기다리게 된다.

고치는 방법은 2.2절의 `fetchArticlesWithCommentsBatch`처럼 `articleId: { in: ids }`로 한 번에 조회하는 것이다.

### 2.6 함정을 재현하는 테스트

먼저 `QueryCountingPrismaClient`를 메모리 배열 위에 구현한 테스트용 모의 객체를 만든다.

```ts
// test/mock-prisma.ts
import type { ArticleRecord, CommentRecord, QueryCountingPrismaClient } from '../src/orm-n-plus-one';

export function createMockPrismaClient(
  articles: ArticleRecord[],
  comments: CommentRecord[],
): QueryCountingPrismaClient {
  const client: QueryCountingPrismaClient = {
    $queryCount: 0,
    $resetQueryCount() {
      client.$queryCount = 0;
    },
    article: {
      async findMany(args) {
        client.$queryCount += 1;
        if (args?.include?.comments) {
          return articles.map((a) => ({
            ...a,
            comments: comments.filter((c) => c.articleId === a.id),
          }));
        }
        return articles.map((a) => ({ ...a }));
      },
    },
    comment: {
      async findMany(args) {
        client.$queryCount += 1;
        const condition = args?.where?.articleId;
        if (condition === undefined) return comments.map((c) => ({ ...c }));
        const ids = typeof condition === 'number' ? [condition] : condition.in;
        return comments.filter((c) => ids.includes(c.articleId)).map((c) => ({ ...c }));
      },
    },
  };
  return client;
}
```

```ts
// test/orm-n-plus-one.test.ts
import { describe, expect, it } from 'vitest';
import {
  fetchArticlesWithCommentsBatch,
  fetchArticlesWithCommentsEager,
  fetchArticlesWithCommentsNPlusOne,
  type ArticleRecord,
  type CommentRecord,
} from '../src/orm-n-plus-one';
import { DatabaseSync } from '../src/sqlite';
import { createSqlitePrismaAdapter, SqliteStore } from '../src/sqlite-store';
import { createMockPrismaClient } from './mock-prisma';

describe('2. ORM N+1 쿼리 개선', () => {
  const articles: ArticleRecord[] = Array.from({ length: 10 }, (_, i) => ({
    id: i + 1,
    title: `게시글 ${i + 1}`,
    authorId: (i % 3) + 1,
  }));

  const comments: CommentRecord[] = Array.from({ length: 30 }, (_, i) => ({
    id: i + 1,
    articleId: (i % 10) + 1,
    content: `댓글 ${i + 1}`,
  }));

  it('N+1 안티패턴: 루프 내 조회로 1 + 10 = 11회 쿼리 발생', async () => {
    const prisma = createMockPrismaClient(articles, comments);
    const result = await fetchArticlesWithCommentsNPlusOne(prisma);
    expect(prisma.$queryCount).toBe(11);
    expect(result).toHaveLength(10);
  });

  it('Batch 로딩 패턴: WHERE IN 배치 쿼리로 2회 고정', async () => {
    const prisma = createMockPrismaClient(articles, comments);
    const result = await fetchArticlesWithCommentsBatch(prisma);
    expect(prisma.$queryCount).toBe(2);
    expect(result).toHaveLength(10);
    expect(result[0].comments).toHaveLength(3);
  });

  it('게시글이 없으면 Batch는 쿼리를 한 번만 보낸다', async () => {
    const prisma = createMockPrismaClient([], []);
    expect(await fetchArticlesWithCommentsBatch(prisma)).toEqual([]);
    expect(prisma.$queryCount).toBe(1);
  });
});

describe('2. 실제 SQLite 저장소', () => {
  function seededStore() {
    const store = new SqliteStore(new DatabaseSync(':memory:'));
    const t = '2026-05-01T00:00:00.000Z';
    const a1 = store.insertArticle('A', 'body A', 1, t);
    const a2 = store.insertArticle('B', 'body B', 1, t);
    store.insertArticle('C', 'body C', 2, t); // 댓글 없는 게시글
    store.insertComment(a1, 1, 'a1', t);
    store.insertComment(a1, 2, 'a2', t);
    store.insertComment(a2, 1, 'b1', t);
    return store;
  }

  it('N+1(4) vs Eager(1) vs Batch(2)', async () => {
    const sqlitePrisma = createSqlitePrismaAdapter(seededStore());

    sqlitePrisma.$resetQueryCount();
    const rN1 = await fetchArticlesWithCommentsNPlusOne(sqlitePrisma);
    expect(sqlitePrisma.$queryCount).toBe(4);

    sqlitePrisma.$resetQueryCount();
    const rEager = await fetchArticlesWithCommentsEager(sqlitePrisma);
    expect(sqlitePrisma.$queryCount).toBe(1);

    sqlitePrisma.$resetQueryCount();
    const rBatch = await fetchArticlesWithCommentsBatch(sqlitePrisma);
    expect(sqlitePrisma.$queryCount).toBe(2);

    expect(rN1).toEqual(rEager);
    expect(rEager).toEqual(rBatch);
    expect(rBatch.map((a) => a.comments.length)).toEqual([2, 1, 0]);
  });

  it('게시글이 없으면 배치는 쿼리를 한 번만 보낸다', () => {
    const store = new SqliteStore(new DatabaseSync(':memory:'));
    expect(store.findArticlesWithCommentsBatch()).toEqual([]);
    expect(store.queryCount).toBe(1);
  });

  it('ID 501개는 두 번에 나눠 조회한다', () => {
    const store = new SqliteStore(new DatabaseSync(':memory:'));
    store.findCommentsByArticleIds(Array.from({ length: 501 }, (_, i) => i + 1));
    expect(store.queryCount).toBe(2);
  });
});
```

<details>
<summary><strong>확인 문제: articles가 0건일 때 Batch 로더의 조기 반환을 지우면 SQLite에서 어떤 일이 벌어지는가?</strong></summary>

`articleIds`가 `[]`가 되어 `articleIds.map(() => '?').join(', ')`가 빈 문자열을 만들고, `SELECT ... WHERE article_id IN ()`가 실행된다. SQLite는 빈 목록 `IN ()`을 허용해서 문법 오류 없이 빈 결과를 돌려준다. 다만 결과가 뻔한 쿼리를 한 번 더 보내게 된다. 다른 많은 SQL DB와 SQL 표준은 목록에 값이 하나 이상 있기를 요구하므로, 이식 가능한 코드에서는 빈 배열을 먼저 걸러야 한다.

</details>

---

<a id="ch3-composite-keyset-pagination"></a>
## 3장. 복합 Keyset 커서 페이지네이션

> **한 줄 요약**: `(created_at, id)`를 함께 비교하고, 같은 순서의 인덱스를 만들고, 한 건을 더 읽는다.

### 3.1 필요한 개념

`OFFSET 100000`은 앞의 10만 행을 읽은 뒤 버린다. 뒤 페이지일수록 일이 늘어난다. 커서 방식은 마지막으로 본 정렬 값의 위치를 인덱스에서 찾아 그다음부터 읽는다.

정렬 값이 `created_at` 하나면 같은 시각의 행을 구분할 수 없다. `id`를 타이브레이커로 더해 순서를 하나로 확정한다. 내림차순에서 "다음 행"의 조건은 다음과 같다.

```sql
WHERE (created_at < ? OR (created_at = ? AND id < ?))
```

클라이언트가 커서 기반 목록 API를 호출했을 때의 흐름은 다음과 같다.

```mermaid
flowchart LR
    Req["GET /todos?cursor=ey...&limit=2"] --> Decode["1. decodeCursor: Base64URL을 풀어 createdAt, id를 얻고 타입과 양수 검증, 실패하면 400"]
    Decode --> SQL["2. 인덱스 탐색: idx_todos_cursor, created_at < ? OR (created_at = ? AND id < ?), LIMIT 3"]
    SQL --> Slice["3. 선독 판별: 3건이면 hasMore=true, slice(0, 2)로 2건만 반환"]
    Slice --> Encode["4. encodeCursor: 2번째 행의 createdAt, id로 nextCursor 생성"]
```

### 3.2 스키마와 커서 서비스

`ensureSqliteSchema`가 정렬 방향까지 `ORDER BY created_at DESC, id DESC`와 같은 복합 인덱스를 만든다. `CursorPaginationService`는 커서를 만들고 풀며, 메모리 배열을 위한 `paginate`도 제공한다.

```ts
// src/patterns.ts (1/2) — 스키마와 CursorPaginationService
import {
  BadRequestException,
  Controller,
  Get,
  Inject,
  Injectable,
  Optional,
  Query,
  UseGuards,
} from '@nestjs/common';
import { JwtAuthGuard } from './auth';
import { DatabaseSync } from './sqlite';

export const SQLITE_DB = Symbol('SQLITE_DB');
export const MAX_LIMIT = 100;

export function createSqliteDatabase(path: string): DatabaseSync {
  return new DatabaseSync(path);
}

export function ensureSqliteSchema(db: DatabaseSync): void {
  db.exec(`
    CREATE TABLE IF NOT EXISTS todos (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      title TEXT NOT NULL,
      done INTEGER NOT NULL DEFAULT 0,
      created_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_todos_cursor ON todos(created_at DESC, id DESC);
  `);
}

export interface Todo {
  id: number;
  title: string;
  done: boolean;
  createdAt: string;
}

export interface CursorItem {
  id: number;
  createdAt: string;
  [key: string]: any;
}

export interface PaginatedResult<T> {
  items: T[];
  nextCursor: string | null;
}

export interface PaginationOptions {
  cursor?: string;
  limit: number;
}

@Injectable()
export class CursorPaginationService {
  encodeCursor(createdAt: string, id: number): string {
    return Buffer.from(JSON.stringify([createdAt, id])).toString('base64url');
  }

  decodeCursor(cursor: string): [string, number] {
    try {
      const parsed = JSON.parse(Buffer.from(cursor, 'base64url').toString('utf8'));
      // 길이만 검사하면 [12345, '1'] 같은 타입 위조 커서가 SQL 바인딩까지 간다.
      // 그래서 타입, 빈 문자열, 양의 정수까지 검사한다.
      if (
        !Array.isArray(parsed) ||
        parsed.length !== 2 ||
        typeof parsed[0] !== 'string' ||
        parsed[0].length === 0 ||
        typeof parsed[1] !== 'number' ||
        !Number.isInteger(parsed[1]) ||
        parsed[1] <= 0
      ) {
        throw new Error();
      }
      return [parsed[0], parsed[1]];
    } catch {
      throw new BadRequestException('Invalid cursor format');
    }
  }

  paginate<T extends CursorItem>(
    allSortedItems: T[],
    options: PaginationOptions,
  ): PaginatedResult<T> {
    const { cursor, limit } = options;
    if (!Number.isInteger(limit) || limit < 1) {
      throw new BadRequestException('Limit must be a positive integer');
    }

    // 입력이 정렬되어 있다고 믿지 않고, 원본을 바꾸지 않도록 복사본을 정렬한다.
    const sorted = [...allSortedItems].sort((a, b) => {
      if (a.createdAt !== b.createdAt) {
        return a.createdAt > b.createdAt ? -1 : 1;
      }
      return b.id - a.id;
    });

    let filtered = sorted;

    // 빈 문자열은 "커서 없음"이 아니라 잘못된 커서이므로 undefined만 건너뛴다.
    if (cursor !== undefined) {
      const [cursorCreatedAt, cursorId] = this.decodeCursor(cursor);
      filtered = sorted.filter((item) => {
        if (item.createdAt < cursorCreatedAt) return true;
        if (item.createdAt === cursorCreatedAt && item.id < cursorId) return true;
        return false;
      });
    }

    const items = filtered.slice(0, limit);
    const hasMore = filtered.length > limit;

    let nextCursor: string | null = null;
    if (hasMore && items.length > 0) {
      const lastItem = items[items.length - 1];
      nextCursor = this.encodeCursor(lastItem.createdAt, lastItem.id);
    }

    return { items, nextCursor };
  }
}
```

`decodeCursor`는 `[12345, '1']`, `['', 1]`, `['2026-05-02T10:00:00Z', -1]` 같은 타입 위조와 음수 ID 커서를 SQL 바인딩 전에 `400 BadRequestException`으로 막는다. `paginate`는 입력이 정렬되어 있다고 가정하지 않고 복사본을 먼저 정렬한다.

Base64URL은 암호화가 아니다. 누구나 풀어서 값을 바꿀 수 있다. 위 검증은 형식이 틀린 커서를 막을 뿐, 형식에 맞게 바꾼 커서는 통과시킨다. 사용자별 데이터라면 SQL에 소유자 조건(`user_id = ?`)을 항상 넣고, 값의 변조 자체를 거절해야 하면 HMAC 서명을 붙인다.

### 3.3 `TodoService`의 Keyset SQL과 컨트롤러

```ts
// src/patterns.ts (2/2) — TodoService와 TodosController
@Injectable()
export class TodoService {
  private readonly db: DatabaseSync;

  constructor(
    @Optional() @Inject(SQLITE_DB) db?: DatabaseSync,
    @Optional()
    @Inject(CursorPaginationService)
    private readonly pagination: CursorPaginationService = new CursorPaginationService(),
  ) {
    this.db = db ?? createSqliteDatabase(':memory:');
    ensureSqliteSchema(this.db);
  }

  private mapRow(row: Record<string, unknown>): Todo {
    return {
      id: Number(row.id),
      title: String(row.title),
      done: Boolean(row.done),
      createdAt: String(row.created_at),
    };
  }

  // 시각을 인자로 받아 테스트에서 동률 시각을 만들 수 있게 한다.
  create(input: { title: string }, createdAt: string = new Date().toISOString()): Todo {
    const result = this.db
      .prepare('INSERT INTO todos (title, created_at) VALUES (?, ?)')
      .run(input.title, createdAt);
    return { id: Number(result.lastInsertRowid), title: input.title, done: false, createdAt };
  }

  findAll(): Todo[] {
    const rows = this.db
      .prepare('SELECT id, title, done, created_at FROM todos ORDER BY created_at DESC, id DESC')
      .all() as Record<string, unknown>[];
    return rows.map((row) => this.mapRow(row));
  }

  findPaginated(options: PaginationOptions): PaginatedResult<Todo> {
    const { cursor, limit } = options;
    // 상한이 없으면 limit=1000000 한 번으로 테이블 전체를 읽게 만들 수 있다.
    if (!Number.isInteger(limit) || limit < 1 || limit > MAX_LIMIT) {
      throw new BadRequestException(`Limit must be an integer between 1 and ${MAX_LIMIT}`);
    }

    let rows: Record<string, unknown>[];
    if (cursor !== undefined) {
      const [cursorCreatedAt, cursorId] = this.pagination.decodeCursor(cursor);
      rows = this.db
        .prepare(
          `SELECT id, title, done, created_at
           FROM todos
           WHERE (created_at < ? OR (created_at = ? AND id < ?))
           ORDER BY created_at DESC, id DESC
           LIMIT ?`,
        )
        .all(cursorCreatedAt, cursorCreatedAt, cursorId, limit + 1) as Record<string, unknown>[];
    } else {
      rows = this.db
        .prepare(
          `SELECT id, title, done, created_at
           FROM todos
           ORDER BY created_at DESC, id DESC
           LIMIT ?`,
        )
        .all(limit + 1) as Record<string, unknown>[];
    }

    const mapped = rows.map((row) => this.mapRow(row));
    const hasMore = mapped.length > limit;
    const items = mapped.slice(0, limit);
    const nextCursor =
      hasMore && items.length > 0
        ? this.pagination.encodeCursor(
            items[items.length - 1].createdAt,
            items[items.length - 1].id,
          )
        : null;

    return { items, nextCursor };
  }
}

@Controller('todos')
@UseGuards(JwtAuthGuard)
export class TodosController {
  constructor(
    @Inject(TodoService) private readonly todoService: TodoService,
  ) {}

  @Get()
  findAll(
    @Query('cursor') cursor?: string,
    @Query('limit') limit?: string,
  ): Todo[] | PaginatedResult<Todo> {
    if (cursor !== undefined || limit !== undefined) {
      // Number('')는 0이고 Number('abc')는 NaN이므로 서비스의 limit 검증이 400으로 막는다.
      const parsedLimit = limit !== undefined ? Number(limit) : 10;
      return this.todoService.findPaginated({ cursor, limit: parsedLimit });
    }
    return this.todoService.findAll();
  }
}
```

컨트롤러가 쓰는 가드와 모듈 배선은 다음과 같다. 가드는 이 문서의 주제가 아니므로, 토큰의 존재만 확인하는 자리 표시용이다. 실제 서비스에서는 서명을 검증하는 JWT 가드로 바꾼다.

```ts
// src/auth.ts
import { CanActivate, ExecutionContext, Injectable, UnauthorizedException } from '@nestjs/common';

@Injectable()
export class JwtAuthGuard implements CanActivate {
  canActivate(context: ExecutionContext): boolean {
    const request = context.switchToHttp().getRequest<{ headers: Record<string, unknown> }>();
    const header = request.headers.authorization;
    if (typeof header !== 'string' || !header.startsWith('Bearer ') || header.length <= 7) {
      throw new UnauthorizedException();
    }
    return true;
  }
}
```

```ts
// src/http-app.ts
import { Inject, Injectable, Module, type INestApplication, type OnApplicationShutdown } from '@nestjs/common';
import { NestFactory } from '@nestjs/core';
import { JwtAuthGuard } from './auth';
import {
  createSqliteDatabase,
  CursorPaginationService,
  SQLITE_DB,
  TodoService,
  TodosController,
} from './patterns';
import { DatabaseSync } from './sqlite';

// 앱이 종료될 때 DB 연결을 닫는다.
@Injectable()
export class SqliteLifecycle implements OnApplicationShutdown {
  constructor(@Inject(SQLITE_DB) private readonly db: DatabaseSync) {}

  onApplicationShutdown(): void {
    this.db.close();
  }
}

@Module({
  controllers: [TodosController],
  providers: [
    { provide: SQLITE_DB, useFactory: () => createSqliteDatabase(process.env.DB_PATH ?? ':memory:') },
    CursorPaginationService,
    TodoService,
    JwtAuthGuard,
    SqliteLifecycle,
  ],
})
export class ApiModule {}

export async function createHttpApp(): Promise<INestApplication> {
  const app = await NestFactory.create(ApiModule, { logger: false });
  app.enableShutdownHooks(); // 종료 신호를 받으면 onApplicationShutdown이 호출된다.
  await app.init();
  return app;
}
```

### 3.4 추적

동률 타임스탬프 기준선(내림차순 `[id=1(05-03), id=4(05-02), id=3(05-02), id=2(05-01)]`, `limit=2`)을 따라간다.

| 단계 | 실행하는 SQL의 조건 | 읽은 행 | 반환한 행 | 다음 커서의 값 |
| :--- | :--- | :--- | :--- | :--- |
| 1페이지 (`cursor === undefined`) | 조건 없음, `LIMIT 3` | `1, 4, 3` | `1, 4` (`3 > 2`이므로 `hasMore = true`) | `('2026-05-02T10:00:00.000Z', 4)` |
| 2페이지 | `('2026-05-02T10:00:00.000Z', '2026-05-02T10:00:00.000Z', 4)` 바인딩, `LIMIT 3` | `3, 2` | `3, 2` (`2 > 2`가 거짓이므로 `hasMore = false`) | 없음 (`nextCursor: null`) |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `OR (created_at = ? AND id < ?)` 타이브레이커 | `WHERE created_at < ?`만 남으면 2페이지에서 같은 시각의 `id=3`이 영구히 사라진다. |
| `ORDER BY`의 `id DESC` | 동률 행의 순서가 보장되지 않아 커서 조건과 어긋날 수 있다. |
| 정렬과 방향이 같은 인덱스 | 시작 위치를 바로 찾지 못하거나 임시 정렬이 생긴다. |
| `LIMIT limit + 1` 선독 | 마지막 페이지가 꽉 찼을 때 다음 페이지 유무를 알 수 없다. `SELECT COUNT(*)`를 더하면 페이지마다 테이블 전체를 세는 비용이 붙는다. |
| `slice(0, limit)` | 요청보다 한 건 많이 반환한다. |
| `limit` 상한 `MAX_LIMIT` | 큰 값 하나로 대량 조회를 시킬 수 있다. |
| `decodeCursor`의 타입 검증 | 위조 커서가 SQL 바인딩까지 가고 500이나 엉뚱한 결과로 이어진다. |

커서 방식에도 한계가 있다. 임의의 페이지 번호로 바로 이동할 수 없다. 정렬에 쓰는 값이 수정되는 컬럼이면 행이 중복되거나 빠질 수 있으므로 바뀌지 않는 값으로 정렬한다. 첫 페이지를 본 뒤 앞쪽에 추가된 새 행은 이어지는 페이지에 나오지 않는다.

### 3.5 오답 해부

```sql
-- 잘못된 코드: 타이브레이커(id) 없이 created_at만 비교하는 커서
SELECT id, title, done, created_at
FROM todos
WHERE created_at < ?
ORDER BY created_at DESC
LIMIT ?
```

- `t0`: 기준선에서 `id=3`과 `id=4`가 같은 시각 `'2026-05-02T10:00:00.000Z'`에 저장되어 있다.
- `t1`: `limit=2`의 1페이지가 `[id=1, id=4]`를 반환하고, 마지막 행의 `created_at`을 커서로 준다.
- `t2`: 2페이지에서 `WHERE created_at < '2026-05-02T10:00:00.000Z'`를 실행하면 같은 시각의 `id=3`(`Tie A`)이 조건에 맞지 않는다. 커서를 따라가는 동안 이 행은 나타나지 않는다.

고친 코드는 3.3절의 `findPaginated`가 쓰는 `WHERE (created_at < ? OR (created_at = ? AND id < ?))`다.

### 3.6 함정을 재현하는 테스트

```ts
// test/patterns.test.ts
import { describe, expect, it } from 'vitest';
import { BadRequestException } from '@nestjs/common';
import {
  CursorPaginationService,
  TodoService,
  createSqliteDatabase,
  ensureSqliteSchema,
} from '../src/patterns';

const TIE = '2026-05-02T10:00:00.000Z';

function setup() {
  const db = createSqliteDatabase(':memory:');
  const service = new TodoService(db);
  service.create({ title: 'Write E2E Tests' }, '2026-05-03T12:00:00.000Z'); // id=1
  service.create({ title: 'Old Item' }, '2026-05-01T09:00:00.000Z'); // id=2
  service.create({ title: 'Tie A' }, TIE); // id=3
  service.create({ title: 'Tie B' }, TIE); // id=4
  return { db, service };
}

describe('복합 커서 페이지네이션', () => {
  it('동률 시각의 행을 빠뜨리지 않는다', () => {
    const { service } = setup();
    const page1 = service.findPaginated({ limit: 2 });
    expect(page1.items.map((t) => t.id)).toEqual([1, 4]);
    const page2 = service.findPaginated({ limit: 2, cursor: page1.nextCursor ?? undefined });
    expect(page2.items.map((t) => t.id)).toEqual([3, 2]);
    expect(page2.nextCursor).toBeNull();
  });

  it('메모리 paginate와 SQL의 결과가 같다', () => {
    const { service } = setup();
    const pagination = new CursorPaginationService();
    const all = service.findPaginated({ limit: 100 }).items;
    const cursor = pagination.encodeCursor(TIE, 4);
    expect(pagination.paginate(all, { limit: 2, cursor })).toEqual(
      service.findPaginated({ limit: 2, cursor }),
    );
  });

  it('시각만 비교하면 id 3이 빠진다', () => {
    const { db } = setup();
    const rows = db
      .prepare('SELECT id FROM todos WHERE created_at < ? ORDER BY created_at DESC')
      .all(TIE) as Array<{ id: number }>;
    expect(rows.map((r) => r.id)).toEqual([2]);
  });

  it.each([
    '',
    'not-a-cursor',
    Buffer.from(JSON.stringify([123, '4'])).toString('base64url'),
    Buffer.from(JSON.stringify([TIE, -1])).toString('base64url'),
    Buffer.from(JSON.stringify(['', 1])).toString('base64url'),
    Buffer.from('null').toString('base64url'),
  ])('잘못된 커서를 거절한다: %j', (cursor) => {
    const { service } = setup();
    expect(() => service.findPaginated({ limit: 2, cursor })).toThrow(BadRequestException);
  });

  it.each([0, -1, 1.5, Number.NaN, 101])('잘못된 limit을 거절한다: %s', (limit) => {
    const { service } = setup();
    expect(() => service.findPaginated({ limit })).toThrow(BadRequestException);
  });

  it('인메모리 paginate도 빈 커서를 잘못된 커서로 본다', () => {
    const pagination = new CursorPaginationService();
    expect(() => pagination.paginate([], { limit: 2, cursor: '' })).toThrow(BadRequestException);
  });

  it('인덱스를 쓰고 정렬 단계가 없다', () => {
    const { db } = setup();
    const plan = db
      .prepare(
        `EXPLAIN QUERY PLAN
         SELECT id, title, done, created_at
         FROM todos
         WHERE (created_at < ? OR (created_at = ? AND id < ?))
         ORDER BY created_at DESC, id DESC
         LIMIT ?`,
      )
      .all(TIE, TIE, 4, 3) as Array<{ detail: string }>;
    const text = plan.map((p) => p.detail).join('\n');
    expect(text).toContain('idx_todos_cursor');
    expect(text).not.toContain('TEMP B-TREE');
  });

  it('스키마는 여러 번 만들어도 안전하다', () => {
    const db = createSqliteDatabase(':memory:');
    ensureSqliteSchema(db);
    expect(() => ensureSqliteSchema(db)).not.toThrow();
  });
});
```

HTTP로 연결한 E2E 테스트는 같은 데이터를 쓴다.

```ts
// test/http.e2e.test.ts
import 'reflect-metadata';
import type { INestApplication } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import request from 'supertest';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { ApiModule } from '../src/http-app';
import { TodoService } from '../src/patterns';

describe('GET /todos', () => {
  let app: INestApplication;
  const authHeader = 'Bearer test-token';

  beforeAll(async () => {
    const moduleRef = await Test.createTestingModule({ imports: [ApiModule] }).compile();
    app = moduleRef.createNestApplication();
    await app.init();
    const todoService = app.get(TodoService);
    todoService.create({ title: 'Write E2E Tests' }, '2026-05-03T12:00:00.000Z'); // id=1
    todoService.create({ title: 'Old Item' }, '2026-05-01T09:00:00.000Z'); // id=2
    todoService.create({ title: 'Tie A' }, '2026-05-02T10:00:00.000Z'); // id=3
    todoService.create({ title: 'Tie B' }, '2026-05-02T10:00:00.000Z'); // id=4
  });

  afterAll(async () => {
    await app.close();
  });

  it('커서를 따라 두 페이지를 읽는다', async () => {
    const server = app.getHttpServer();
    const page1 = await request(server)
      .get('/todos?limit=2')
      .set('Authorization', authHeader)
      .expect(200);
    expect(page1.body.items.map((t: { id: number }) => t.id)).toEqual([1, 4]);

    const page2 = await request(server)
      .get(`/todos?limit=2&cursor=${encodeURIComponent(page1.body.nextCursor)}`)
      .set('Authorization', authHeader)
      .expect(200);
    expect(page2.body.items.map((t: { id: number }) => t.id)).toEqual([3, 2]);
    expect(page2.body.nextCursor).toBeNull();
  });

  it('타입을 위조한 커서는 400이다', async () => {
    const badCursor = Buffer.from(JSON.stringify([123, '4'])).toString('base64url');
    await request(app.getHttpServer())
      .get(`/todos?limit=2&cursor=${badCursor}`)
      .set('Authorization', authHeader)
      .expect(400);
  });

  it.each(['/todos?limit=0', '/todos?limit=', '/todos?limit=101', '/todos?cursor='])(
    '400을 돌려준다: %s',
    async (url) => {
      await request(app.getHttpServer()).get(url).set('Authorization', authHeader).expect(400);
    },
  );

  it('토큰이 없으면 401이다', async () => {
    await request(app.getHttpServer()).get('/todos?limit=2').expect(401);
  });
});
```

<details>
<summary><strong>확인 문제: idx_todos_cursor를 (created_at DESC, id ASC)로 잘못 선언하면 EXPLAIN QUERY PLAN에 어떤 비용이 생길 수 있는가?</strong></summary>

쿼리의 `ORDER BY created_at DESC, id DESC`는 같은 시각 안에서도 `id` 내림차순을 요구한다. 인덱스 `(created_at DESC, id ASC)`는 같은 시각 안에서 `id`가 오름차순으로 저장되어 있다. 그래서 인덱스 순서만 읽다가 `LIMIT`에서 멈추지 못하고, `USE TEMP B-TREE FOR ORDER BY` 같은 임시 정렬 단계가 계획에 나타날 수 있다. 두 컬럼의 방향이 모두 반대인 `(created_at ASC, id ASC)`는 인덱스를 거꾸로 읽으면 되므로, 중요한 것은 컬럼 사이의 상대적인 방향이다. 실제 계획은 SQLite 버전에 따라 다를 수 있으니 `EXPLAIN QUERY PLAN`으로 확인한다.

</details>

---

<a id="ch4-sargable-reports-and-offset-limits"></a>
## 4장. SARGable 월별 리포트와 오프셋 경계

> **한 줄 요약**: 저장할 때 값을 정규화하고, 조회할 때는 컬럼을 가공하지 않은 채 반열림 구간으로 비교한다. 오프셋 목록에는 페이지 번호와 크기의 경계를 강제한다.

### 4.1 필요한 개념

`(brand_code, created_at)` 인덱스는 컬럼의 원래 값 순서로 정렬되어 있다. 조건이 `LOWER(brand_code)`나 `strftime('%Y-%m', created_at)`이면 이 일반 인덱스로 검색 범위를 찾을 수 없다. 해결 방법은 둘이다.

| 방법 | 내용 | 알맞은 때 |
| :--- | :--- | :--- |
| 저장 시 정규화와 범위 조건 | 대문자로 저장하고 `>=`, `<`로 비교한다. | 원본 표기를 따로 보존할 필요가 없을 때. 이 장의 선택이다. |
| 표현식 인덱스 | `CREATE INDEX ... ON t(lower(col))`처럼 같은 표현식으로 인덱스를 만든다. | 원본 표기를 보존하면서 같은 표현식으로 검색할 때 |

인덱스 컬럼 순서는 등호 조건인 `brand_code`가 앞, 범위 조건인 `created_at`이 뒤다. 그러면 한 브랜드의 한 달 구간만 이어서 읽는다.

시각은 `2024-12-01 00:00:00` 형태의 UTC 문자열 하나로 통일한다. 문자열 비교는 글자 순서로 이뤄지므로 형식이 섞이면 시간 순서와 어긋난다. 월의 경계도 UTC 기준이다.

### 4.2 월 구간 조회와 오프셋 목록

`BuggyReportService`는 인덱스를 무력화하는 조회를, `FixedReportService`는 고친 조회를 담는다. 두 클래스는 같은 스키마와 같은 저장 메서드를 쓴다. 고친 쪽의 `insertReport`가 저장 시 `brand_code`를 정규화한다.

```ts
// src/reports.ts
import { DatabaseSync } from './sqlite';

export interface BrandReport {
  id: number;
  user_id: number;
  brand_code: string;
  report_title: string;
  summary: string;
  created_at: string;
}

const COLUMNS = 'id, user_id, brand_code, report_title, summary, created_at';

class ReportBase {
  constructor(protected readonly db: DatabaseSync) {}

  initSchema(): void {
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS brand_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        brand_code TEXT NOT NULL,
        report_title TEXT NOT NULL,
        summary TEXT NOT NULL,
        created_at TEXT NOT NULL
      );
      CREATE INDEX IF NOT EXISTS idx_reports_brand_date ON brand_reports (brand_code, created_at);
    `);
  }

  // 저장 시 정규화: 조회가 brand_code = ? 한 가지 형태만 쓸 수 있게 한다.
  insertReport(
    userId: number,
    brandCode: string,
    title: string,
    summary: string,
    createdAt: string,
  ): number {
    const result = this.db
      .prepare(
        'INSERT INTO brand_reports (user_id, brand_code, report_title, summary, created_at) VALUES (?, ?, ?, ?, ?)',
      )
      .run(userId, brandCode.trim().toUpperCase(), title, summary, createdAt);
    return Number(result.lastInsertRowid);
  }

  protected explain(sql: string, ...params: Array<string | number>): string {
    const plan = this.db.prepare(`EXPLAIN QUERY PLAN ${sql}`).all(...params) as Array<{
      detail: string;
    }>;
    return plan.map((p) => p.detail).join('\n');
  }
}

// 인덱스 컬럼을 함수로 감싸 검색 범위를 좁히지 못하는 조회
const BUGGY_SQL = `
  SELECT ${COLUMNS}
  FROM brand_reports
  WHERE LOWER(brand_code) = LOWER(?)
    AND strftime('%Y-%m', created_at) = ?
  ORDER BY created_at DESC`;

export class BuggyReportService extends ReportBase {
  getReportsByBrandAndMonth(brandCode: string, yearMonth: string): BrandReport[] {
    return this.db.prepare(BUGGY_SQL).all(brandCode, yearMonth) as unknown as BrandReport[];
  }

  explainGetReports(brandCode: string, yearMonth: string): string {
    return this.explain(BUGGY_SQL, brandCode, yearMonth);
  }
}

// 컬럼을 가공하지 않는 조회. 실행용과 계획 확인용이 같은 SQL을 쓴다.
const FIXED_SQL = `
  SELECT ${COLUMNS}
  FROM brand_reports
  WHERE brand_code = ?
    AND created_at >= ?
    AND created_at < ?
  ORDER BY created_at DESC`;

export class FixedReportService extends ReportBase {
  // 저장 시 정규화 + 반열림 구간 [start, end)
  getReportsByBrandAndMonth(brandCode: string, yearMonth: string): BrandReport[] {
    const normalizedBrand = brandCode.trim().toUpperCase();
    const { start, end } = this.calculateMonthRange(yearMonth);
    return this.db
      .prepare(FIXED_SQL)
      .all(normalizedBrand, start, end) as unknown as BrandReport[];
  }

  explainGetReports(brandCode: string, yearMonth: string): string {
    const normalizedBrand = brandCode.trim().toUpperCase();
    const { start, end } = this.calculateMonthRange(yearMonth);
    return this.explain(FIXED_SQL, normalizedBrand, start, end);
  }

  // 음수/0/NaN/무제한 페이지 크기 차단
  getReportsWithPagination(page: number, pageSize: number): BrandReport[] {
    const safePage = Math.max(1, Math.floor(Number.isFinite(page) ? page : 1));
    const safePageSize = Math.max(
      1,
      Math.min(100, Math.floor(Number.isFinite(pageSize) ? pageSize : 10)),
    );
    const offset = (safePage - 1) * safePageSize;

    const query = `
      SELECT ${COLUMNS}
      FROM brand_reports
      ORDER BY id ASC
      LIMIT ? OFFSET ?;
    `;
    return this.db.prepare(query).all(safePageSize, offset) as unknown as BrandReport[];
  }

  private calculateMonthRange(yearMonth: string): { start: string; end: string } {
    // 형식이 틀린 월을 그대로 계산하면 '2024-13'이 조용히 잘못된 경계를 만든다.
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(yearMonth)) {
      throw new Error('INVALID_MONTH');
    }
    const [yearStr, monthStr] = yearMonth.split('-');
    const year = Number.parseInt(yearStr, 10);
    const month = Number.parseInt(monthStr, 10);

    const start = `${yearMonth}-01 00:00:00`;
    let nextYear = year;
    let nextMonth = month + 1;
    if (nextMonth > 12) {
      nextMonth = 1;
      nextYear += 1;
    }
    const end = `${nextYear}-${String(nextMonth).padStart(2, '0')}-01 00:00:00`;
    return { start, end };
  }
}
```

관리자 백오피스처럼 전체 행 수가 작고 임의 페이지로 이동해야 하는 화면에서는 `OFFSET`을 쓴다. 그때도 `safePage >= 1`과 `safePageSize` 상한 `[1, 100]`을 강제해야 음수 오프셋과 메모리 고갈을 피한다. 반대로 실시간 피드나 수십만 건 이상의 목록에는 3장의 복합 Keyset 커서를 선택한다.

### 4.3 추적

`getReportsByBrandAndMonth(' acme ', '2024-12')`는 다음 값으로 조회한다.

| 값 | 결과 |
| :--- | :--- |
| 브랜드 | `ACME` |
| 시작(포함) | `2024-12-01 00:00:00` |
| 끝(제외) | `2025-01-01 00:00:00` |

저장할 때도 `brand_code`를 대문자로 정규화했으므로 `WHERE brand_code = ? AND created_at >= ? AND created_at < ?`는 좌변 컬럼에 함수를 씌우지 않는다. 그래서 `EXPLAIN QUERY PLAN`이 `SCAN brand_reports`에서 `SEARCH brand_reports USING INDEX idx_reports_brand_date (brand_code=? AND created_at>? AND created_at<?)`로 바뀐다.

`getReportsWithPagination`은 입력을 다음과 같이 보정한다.

| 입력 `page`, `pageSize` | `safePage` | `safePageSize` | `offset` |
| :--- | :--- | :--- | :--- |
| `3`, `20` | 3 | 20 | 40 |
| `-5`, `0` | 1 | 1 | 0 |
| `NaN`, `NaN` | 1 | 10 | 0 |
| `2`, `1000` | 2 | 100 | 100 |

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| 저장 시 정규화 | 소문자로 저장된 행이 `brand_code = 'ACME'`에 잡히지 않는다. |
| 하나의 시각 형식 | `'2024-12-01T00:00:00Z'`처럼 다른 형식이 섞이면 문자열 비교가 시간 순서와 어긋난다. |
| 월 입력 검증 | `2024-13`이 다음 해 1월을 끝으로 하는 잘못된 구간을 만든다. |
| 반열림 구간 | 월말 날짜와 마지막 시각의 정밀도를 직접 맞춰야 한다. |
| 컬럼 순서 `(brand_code, created_at)` | 순서를 뒤집으면 기간 안의 모든 브랜드를 읽으며 걸러야 한다. |
| 페이지 하한 | 0 이하의 페이지가 음수 오프셋을 만든다. |
| 크기 상한과 하한 | 한 요청이 대량의 행을 읽는다. SQLite에서 음수 `LIMIT`은 상한이 없다는 뜻이므로 하한도 필요하다. |
| `ORDER BY id` | 페이지 사이의 행 순서가 보장되지 않는다. |

오프셋 방식은 조회 사이에 앞쪽 행이 추가되거나 삭제되면 중복이나 누락이 생길 수 있다.

### 4.4 오답 해부

```sql
-- 잘못된 코드: 일반 인덱스의 컬럼을 함수로 감쌌다.
WHERE LOWER(brand_code) = LOWER(?)
  AND strftime('%Y-%m', created_at) = ?
```

- `t0`: `brand_reports`에 `idx_reports_brand_date(brand_code, created_at)`가 만들어져 있다.
- `t1`: 조회가 좌변의 `brand_code`와 `created_at`에 함수를 씌웠으므로 옵티마이저는 인덱스의 정렬 순서로 검색 범위를 좁힐 수 없다.
- `t2`: `EXPLAIN QUERY PLAN`이 `SCAN brand_reports`를 보여 주고, 행이 늘수록 모든 행을 읽어 `LOWER()`와 `strftime()`을 계산하는 CPU 비용이 늘어난다. `ORDER BY`나 필요한 컬럼에 따라 인덱스를 훑는 계획이 나올 수는 있지만, 그 경우에도 브랜드와 기간으로 범위를 좁히지는 못한다.

고친 코드는 4.2절의 `FIXED_SQL`이다.

### 4.5 함정을 재현하는 테스트

```ts
// test/reports.test.ts
import { describe, expect, it } from 'vitest';
import { DatabaseSync } from '../src/sqlite';
import { BuggyReportService, FixedReportService } from '../src/reports';

function fixedWithData() {
  const fixed = new FixedReportService(new DatabaseSync(':memory:'));
  fixed.initSchema();
  fixed.insertReport(1, 'acme', 'before', 's', '2024-11-30 23:59:59');
  fixed.insertReport(1, 'acme', 'start', 's', '2024-12-01 00:00:00');
  fixed.insertReport(1, 'acme', 'last', 's', '2024-12-31 23:59:59');
  fixed.insertReport(1, 'acme', 'next', 's', '2025-01-01 00:00:00');
  fixed.insertReport(1, 'other', 'other', 's', '2024-12-15 00:00:00');
  return fixed;
}

describe('월별 리포트', () => {
  it('시작은 포함하고 다음 달 시작은 제외한다(연말 경계)', () => {
    const titles = fixedWithData()
      .getReportsByBrandAndMonth(' acme ', '2024-12')
      .map((r) => r.report_title);
    expect(titles).toEqual(['last', 'start']);
  });

  it.each(['2024-3', '2024-13', '2024-00', '2024-12-01', ''])(
    '잘못된 월을 거절한다: %j',
    (value) => {
      expect(() => fixedWithData().getReportsByBrandAndMonth('acme', value)).toThrow(
        'INVALID_MONTH',
      );
    },
  );

  it('고친 쿼리는 idx_reports_brand_date로 검색한다', () => {
    const fixed = new FixedReportService(new DatabaseSync(':memory:'));
    fixed.initSchema();
    const plan = fixed.explainGetReports('ACME', '2024-03');
    expect(plan).toMatch(/SEARCH brand_reports/i);
    expect(plan).toMatch(/USING INDEX idx_reports_brand_date/i);
    expect(plan).not.toContain('TEMP B-TREE');
  });

  it('함수로 감싼 쿼리는 검색하지 못한다', () => {
    const buggy = new BuggyReportService(new DatabaseSync(':memory:'));
    buggy.initSchema();
    expect(buggy.explainGetReports('acme', '2024-03')).not.toMatch(/SEARCH brand_reports/i);
  });
});

describe('오프셋 경계', () => {
  function withRows(count: number) {
    const fixed = new FixedReportService(new DatabaseSync(':memory:'));
    fixed.initSchema();
    for (let i = 0; i < count; i += 1) {
      fixed.insertReport(1, 'acme', `r${i}`, 's', '2024-12-01 00:00:00');
    }
    return fixed;
  }

  it('페이지 크기는 1~100으로 보정한다', () => {
    const fixed = withRows(120);
    expect(fixed.getReportsWithPagination(1, 1000)).toHaveLength(100);
    expect(fixed.getReportsWithPagination(1, 0)).toHaveLength(1);
    expect(fixed.getReportsWithPagination(Number.NaN, Number.NaN)).toHaveLength(10);
  });

  it('0 이하의 페이지는 1페이지로 본다', () => {
    const fixed = withRows(5);
    const first = fixed.getReportsWithPagination(1, 2).map((r) => r.id);
    expect(fixed.getReportsWithPagination(-5, 2).map((r) => r.id)).toEqual(first);
    expect(first).toEqual([1, 2]);
  });
});
```

<details>
<summary><strong>확인 문제: WHERE created_at BETWEEN '2024-03-01 00:00:00' AND '2024-03-31 23:59:59' 대신 >= start AND < end 반열림 구간을 쓰는 두 가지 이유는?</strong></summary>

1. **월말 일수 계산 제거**: 닫힌 구간은 월마다 `28`/`29`/`30`/`31`일 말일을 따로 계산해야 한다. 반열림 구간은 항상 다음 달 `01 00:00:00` 미만으로 통일되고, `12월`에서 다음 해 `1월`로 넘어가는 경우만 처리하면 된다.
2. **소수 초 경계 누락 방지**: `'2024-03-31 23:59:59.500'`처럼 초 이하 소수부가 있는 시각은 `<= '2024-03-31 23:59:59'`에서 빠진다. `< '2024-04-01 00:00:00'`에는 정확히 포함된다.

</details>

---

<a id="ch5-environment-variations"></a>
## 5장. 환경별 변주: 같은 원칙, 다른 환경

> **한 줄 요약**: "DB 왕복 횟수와 인덱스 스캔 범위를 상수나 로그 시간으로 묶는다"는 원칙은 같고, 환경에 따라 그 원칙을 코드로 구현하는 장치가 달라진다.

앞의 네 장은 같은 원칙을 순수 TypeScript 원형, 부모-자식 그래프 조회, 복합 Keyset 커서, SARGable 월별 조회와 오프셋 목록에서 구현했다. 아래 표는 그 차이를 한눈에 비교한다.

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| 순수 TypeScript 원형(1장) | 조회를 함수 인자로 주입하고, 커서 조건은 배열 `filter`로 계산한다. | DB 없이도 조건식이 맞는지 확인하고, 규칙을 단위 테스트로 고정하기 위해서다. |
| Prisma 모양 클라이언트(2.2절) | `where: { articleId: { in: ids } }`와 `include`로 관계를 읽고, 쿼리 수는 `$queryCount`로 센다. | ORM은 SQL을 숨기므로, 호출이 몇 번의 SQL로 바뀌는지를 계측으로 확인해야 한다. |
| 실제 SQLite 저장소(2.3절) | `?`를 직접 이어 붙인 `IN (...)`과 `LEFT JOIN`을 쓰고, ID를 500개씩 나눈다. 쿼리 수는 저장소가 센다. | SQL 하나에 바인딩할 수 있는 값의 개수에 상한이 있고, `JOIN`은 부모 컬럼을 반복 전송하기 때문이다. |
| 인메모리 커서(`paginate`)와 SQL 커서(`findPaginated`)(3장) | 메모리에서는 복사본을 정렬한 뒤 `filter`하고, SQL에서는 `WHERE`와 `ORDER BY`, `LIMIT limit + 1`로 DB가 정렬한다. | 메모리 배열은 정렬 보장이 없고 원본 변경이 위험하다. DB는 인덱스 순서를 이용해 필요한 만큼만 읽는다. |
| 월별 조회(4장) | 컬럼에 함수를 씌우는 대신, 저장할 때 정규화하고 `[start, end)`로 비교한다. | 인덱스는 컬럼의 원래 값 순서로 정렬되어 있어서 가공한 값으로는 검색 범위를 좁힐 수 없다. |
| 관리자 오프셋 목록(4장) | `OFFSET`을 쓰되 페이지는 1 이상, 크기는 `[1, 100]`으로 보정한다. | 행 수가 작고 임의 페이지 이동이 필요한 화면이라 번호 이동이 우선이지만, 입력 경계는 여전히 막아야 한다. |

같은 규칙 하나, "다음 페이지는 마지막으로 본 행 뒤에서 시작한다"를 세 가지 환경에서 쓰면 다음과 같다. 각 조각은 독립적으로 읽을 수 있다.

```ts
// ① 인메모리 커서: 정렬된 배열에서 조건에 맞는 행만 남기고 limit + 1건을 자른다.
const rows = sortedDesc.filter(
  (item) =>
    item.createdAt < cursorCreatedAt ||
    (item.createdAt === cursorCreatedAt && item.id < cursorId),
);
const lookahead = rows.slice(0, limit + 1);

// ② SQL 커서: 같은 조건을 WHERE로 옮기면 DB가 인덱스에서 시작 위치를 찾는다.
const sql = `SELECT id, title, done, created_at FROM todos
             WHERE (created_at < ? OR (created_at = ? AND id < ?))
             ORDER BY created_at DESC, id DESC LIMIT ?`;
const params = [cursorCreatedAt, cursorCreatedAt, cursorId, limit + 1];

// ③ 오프셋: 앞의 행을 건너뛰어야 하므로 번호 이동은 되지만 뒤 페이지일수록 읽는 양이 는다.
//    그래서 입력 경계를 먼저 보정한다.
const safePage = Math.max(1, Math.floor(Number.isFinite(page) ? page : 1));
const safePageSize = Math.max(1, Math.min(100, Math.floor(Number.isFinite(pageSize) ? pageSize : 10)));
const offset = (safePage - 1) * safePageSize;
```

같은 "부모-자식 조립"도 환경에 따라 데이터를 얻는 방법만 달라진다.

```ts
// ① 원형: 조회 함수를 주입받는다.
const comments = await fetchCommentsByArticleIds(articles.map((a) => a.id));

// ② Prisma 모양 클라이언트: 조건 객체에 ID 배열을 넣는다.
const comments = await prisma.comment.findMany({ where: { articleId: { in: articleIds } } });

// ③ 실제 SQL: 물음표를 이어 붙이고 값은 바인딩한다. 값 자체는 SQL 문자열에 넣지 않는다.
const placeholders = chunk.map(() => '?').join(', ');
const rows = this.allQuery(`SELECT ... FROM comments WHERE article_id IN (${placeholders})`, ...chunk);
```

<details>
<summary><strong>확인 문제</strong></summary>

1. 메모리 `paginate`가 복사본을 정렬하는데 SQL `findPaginated`는 정렬 코드를 갖지 않는 이유는?
2. 오프셋 목록에서 잘못된 `page`는 400이 아니라 보정하는 이유와, 커서 API에서는 잘못된 커서를 400으로 거절하는 이유의 차이는?

**해답**

1. SQL은 `ORDER BY created_at DESC, id DESC`와 같은 순서의 인덱스가 정렬을 맡는다. 메모리 배열은 호출자가 넘긴 순서를 믿을 수 없고 `sort`가 원본을 바꾸므로 복사본을 정렬한다.
2. 페이지 번호나 크기는 범위를 벗어나도 의미를 복구할 수 있고 데이터를 바꾸지 않는다. 커서는 값을 추측하면 다른 위치에서 읽기 시작해 행을 빠뜨리거나 중복시키므로 클라이언트에 알려야 한다.

</details>

---

## 종합 실습: `MiniQueryEngine`

`node:sqlite`로 `MiniQueryEngine`의 `TODO` 네 개를 채운다. 앞 장의 파일을 가져오지 않고 직접 작성한다.

### 요구사항

- **통과 기준 1**: `loadArticlesBatch()`는 `articles`가 `0`건이면 쿼리 `1`회만 실행하고 `[]`를 반환한다. 게시글이 `1`건 이상이면(500건 이하로 가정) 건수와 무관하게 쿼리 `2`회로 댓글을 조립한다.
- **통과 기준 2**: `listTodosPaginated({ cursor, limit })`은 `(created_at DESC, id DESC)` 복합 Keyset과 `limit + 1` 선독으로 같은 `created_at`을 가진 행을 빠뜨리지 않고 순회한다. `limit`이 양의 정수가 아니면 `Error('INVALID_LIMIT')`를, 위조 커서(`[123, -1]` 등)에는 `Error('INVALID_CURSOR')`를 던진다.
- **통과 기준 3**: `findReportsByMonth(brandCode, '2024-12')`는 `EXPLAIN QUERY PLAN`에서 `idx_reports_brand_date`를 타야 하고(`USING INDEX`), 연말 경계(`2024-12`에서 `2025-01-01 00:00:00`)를 정확히 계산한다.

### 골격

```ts
// practice/mini-query-engine.ts
import { DatabaseSync } from '../src/sqlite';

export class MiniQueryEngine {
  private queryCount = 0;
  // 마지막으로 보낸 SQL. 테스트가 같은 SQL의 실행 계획을 확인하는 데 쓴다.
  lastSql = '';

  constructor(private readonly db: DatabaseSync) {
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS articles (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS comments (id INTEGER PRIMARY KEY AUTOINCREMENT, article_id INTEGER NOT NULL, content TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS todos (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, created_at TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS idx_todos_cursor ON todos(created_at DESC, id DESC);
      CREATE TABLE IF NOT EXISTS brand_reports (id INTEGER PRIMARY KEY AUTOINCREMENT, brand_code TEXT NOT NULL, title TEXT NOT NULL, created_at TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS idx_reports_brand_date ON brand_reports(brand_code, created_at);
    `);
  }

  getQueryCount(): number {
    return this.queryCount;
  }

  resetQueryCount(): void {
    this.queryCount = 0;
  }

  // 모든 조회는 이 메서드로 보낸다.
  private all(sql: string, ...params: Array<string | number>): Record<string, unknown>[] {
    this.queryCount++;
    this.lastSql = sql;
    return this.db.prepare(sql).all(...params) as Record<string, unknown>[];
  }

  loadArticlesBatch() {
    // TODO 1: articles 조회(1회) 후 빈 배열이면 즉시 [] 반환.
    //         비어 있지 않으면 WHERE article_id IN (...) 1회 조회 후 Map으로 댓글을 그룹핑해 반환하세요.
    return [];
  }

  listTodosPaginated(options: { cursor?: string; limit: number }) {
    // TODO 2: limit 양의 정수 검증, cursor Base64URL 디코딩 및 [string(비공백), positive int] 검증.
    // TODO 3: WHERE (created_at < ? OR (created_at = ? AND id < ?)) ORDER BY created_at DESC, id DESC LIMIT ?(limit + 1) 실행 후
    //         hasMore 판정, slice(0, limit), nextCursor 인코딩을 완성하세요.
    return { items: [], nextCursor: null as string | null };
  }

  findReportsByMonth(brandCode: string, yearMonth: string) {
    // TODO 4: brandCode 대문자 트림 정규화 및 [start, end) 반열림 구간 계산 후 SARGable SQL을 실행하세요.
    return [];
  }
}
```

### 채점 테스트

`PRACTICE=1 npm test`로 실행한다. Windows PowerShell에서는 `$env:PRACTICE=1; npm test`를 쓴다. 모범 답안을 채점하려면 `import` 경로를 `./mini-query-engine.solution`으로 바꾼다.

```ts
// practice/mini-query-engine.test.ts
import { describe, expect, it } from 'vitest';
import { DatabaseSync } from '../src/sqlite';
import { MiniQueryEngine } from './mini-query-engine';

function make() {
  const db = new DatabaseSync(':memory:');
  return { db, engine: new MiniQueryEngine(db) };
}

describe('MiniQueryEngine', () => {
  it('게시글 수에 따라 쿼리 1회 또는 2회', () => {
    const { db, engine } = make();
    expect(engine.loadArticlesBatch()).toEqual([]);
    expect(engine.getQueryCount()).toBe(1);

    db.exec(`
      INSERT INTO articles (title) VALUES ('a'), ('b');
      INSERT INTO comments (article_id, content) VALUES (1, 'x');
    `);
    engine.resetQueryCount();
    const result = engine.loadArticlesBatch();
    expect(engine.getQueryCount()).toBe(2);
    expect(result.map((a) => a.comments.map((c) => c.content))).toEqual([['x'], []]);
  });

  it('동률 행을 순회하고 잘못된 입력을 거절한다', () => {
    const { db, engine } = make();
    db.exec(`
      INSERT INTO todos (title, created_at) VALUES
        ('a', '2026-05-02T10:00:00.000Z'),
        ('b', '2026-05-02T10:00:00.000Z'),
        ('c', '2026-05-02T10:00:00.000Z');
    `);
    const first = engine.listTodosPaginated({ limit: 2 });
    const second = engine.listTodosPaginated({
      limit: 2,
      cursor: first.nextCursor ?? undefined,
    });
    expect([...first.items, ...second.items].map((t) => t.id)).toEqual([3, 2, 1]);
    expect(second.nextCursor).toBeNull();

    const bad = Buffer.from('[123,-1]').toString('base64url');
    expect(() => engine.listTodosPaginated({ limit: 2, cursor: bad })).toThrow('INVALID_CURSOR');
    expect(() => engine.listTodosPaginated({ limit: 0 })).toThrow('INVALID_LIMIT');
  });

  it('연말 경계를 지키고 인덱스로 검색한다', () => {
    const { db, engine } = make();
    db.exec(`
      INSERT INTO brand_reports (brand_code, title, created_at) VALUES
        ('ACME', 'last', '2024-12-31 23:59:59'),
        ('ACME', 'next', '2025-01-01 00:00:00');
    `);
    expect(engine.findReportsByMonth(' acme ', '2024-12').map((r) => r.title)).toEqual(['last']);
    const plan = db
      .prepare(`EXPLAIN QUERY PLAN ${engine.lastSql}`)
      .all('ACME', '2024-12-01 00:00:00', '2025-01-01 00:00:00');
    expect(JSON.stringify(plan)).toMatch(/SEARCH brand_reports USING .*idx_reports_brand_date/);
  });
});
```

`findReportsByMonth`의 바인딩 순서는 브랜드, 시작, 끝으로 한다.

<details>
<summary><strong>모범 답안</strong></summary>

```ts
// practice/mini-query-engine.solution.ts
import { DatabaseSync } from '../src/sqlite';

export class MiniQueryEngine {
  private queryCount = 0;
  lastSql = '';

  constructor(private readonly db: DatabaseSync) {
    this.db.exec(`
      CREATE TABLE IF NOT EXISTS articles (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS comments (id INTEGER PRIMARY KEY AUTOINCREMENT, article_id INTEGER NOT NULL, content TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS todos (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, created_at TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS idx_todos_cursor ON todos(created_at DESC, id DESC);
      CREATE TABLE IF NOT EXISTS brand_reports (id INTEGER PRIMARY KEY AUTOINCREMENT, brand_code TEXT NOT NULL, title TEXT NOT NULL, created_at TEXT NOT NULL);
      CREATE INDEX IF NOT EXISTS idx_reports_brand_date ON brand_reports(brand_code, created_at);
    `);
  }

  getQueryCount(): number {
    return this.queryCount;
  }

  resetQueryCount(): void {
    this.queryCount = 0;
  }

  private all(sql: string, ...params: Array<string | number>): Record<string, unknown>[] {
    this.queryCount++;
    this.lastSql = sql;
    return this.db.prepare(sql).all(...params) as Record<string, unknown>[];
  }

  loadArticlesBatch() {
    const articles = this.all('SELECT id, title FROM articles ORDER BY id ASC').map((r) => ({
      id: Number(r.id),
      title: String(r.title),
    }));
    if (articles.length === 0) {
      return [];
    }

    const ids = articles.map((a) => a.id);
    const placeholders = ids.map(() => '?').join(', ');
    const comments = this.all(
      `SELECT id, article_id, content FROM comments WHERE article_id IN (${placeholders}) ORDER BY id ASC`,
      ...ids,
    ).map((r) => ({
      id: Number(r.id),
      articleId: Number(r.article_id),
      content: String(r.content),
    }));

    const byArticleId = new Map<number, typeof comments>();
    for (const comment of comments) {
      const group = byArticleId.get(comment.articleId) ?? [];
      group.push(comment);
      byArticleId.set(comment.articleId, group);
    }

    return articles.map((article) => ({
      ...article,
      comments: byArticleId.get(article.id) ?? [],
    }));
  }

  private decodeCursor(cursor: string): [string, number] {
    try {
      const parsed: unknown = JSON.parse(Buffer.from(cursor, 'base64url').toString('utf8'));
      if (
        !Array.isArray(parsed) ||
        parsed.length !== 2 ||
        typeof parsed[0] !== 'string' ||
        parsed[0].length === 0 ||
        typeof parsed[1] !== 'number' ||
        !Number.isInteger(parsed[1]) ||
        parsed[1] <= 0
      ) {
        throw new Error('INVALID_CURSOR');
      }
      return [parsed[0], parsed[1]];
    } catch {
      throw new Error('INVALID_CURSOR');
    }
  }

  listTodosPaginated(options: { cursor?: string; limit: number }) {
    const { cursor, limit } = options;
    if (!Number.isInteger(limit) || limit < 1) {
      throw new Error('INVALID_LIMIT');
    }

    const rows =
      cursor !== undefined
        ? (() => {
            const [createdAt, id] = this.decodeCursor(cursor);
            return this.all(
              `SELECT id, title, created_at
               FROM todos
               WHERE (created_at < ? OR (created_at = ? AND id < ?))
               ORDER BY created_at DESC, id DESC
               LIMIT ?`,
              createdAt,
              createdAt,
              id,
              limit + 1,
            );
          })()
        : this.all(
            `SELECT id, title, created_at
             FROM todos
             ORDER BY created_at DESC, id DESC
             LIMIT ?`,
            limit + 1,
          );

    const mapped = rows.map((r) => ({
      id: Number(r.id),
      title: String(r.title),
      createdAt: String(r.created_at),
    }));
    const hasMore = mapped.length > limit;
    const items = mapped.slice(0, limit);
    const last = items[items.length - 1];
    const nextCursor =
      hasMore && last
        ? Buffer.from(JSON.stringify([last.createdAt, last.id])).toString('base64url')
        : null;

    return { items, nextCursor };
  }

  findReportsByMonth(brandCode: string, yearMonth: string) {
    const normalizedBrand = brandCode.trim().toUpperCase();
    const [yearStr, monthStr] = yearMonth.split('-');
    const year = Number.parseInt(yearStr, 10);
    const month = Number.parseInt(monthStr, 10);
    const start = `${yearMonth}-01 00:00:00`;
    const nextYear = month === 12 ? year + 1 : year;
    const nextMonth = month === 12 ? 1 : month + 1;
    const end = `${nextYear}-${String(nextMonth).padStart(2, '0')}-01 00:00:00`;

    return this.all(
      `SELECT id, brand_code, title, created_at
       FROM brand_reports
       WHERE brand_code = ?
         AND created_at >= ?
         AND created_at < ?
       ORDER BY created_at DESC`,
      normalizedBrand,
      start,
      end,
    );
  }
}
```

</details>

### 채점 기준

| 항목 | 확인할 것 |
| :--- | :--- |
| 배치 로딩(`0`건 조기 반환, `Map` 조립) | `articles.length === 0`일 때 `IN` 쿼리를 보내지 않고 `queryCount === 1`로 끝난다. 반복문 안에 조회가 없고 조립에 `Map`을 쓴다. |
| 커서(동률 시각과 선독) | 같은 `created_at`을 가진 2건 이상을 `limit=2`로 순회할 때 `OR (created_at = ? AND id < ?)`와 `limit + 1` 자르기가 모두 맞다. 해독한 값의 타입도 검증한다. |
| 월 조회(연말 경계와 SARGable) | `findReportsByMonth('acme', '2024-12')`가 `end = '2025-01-01 00:00:00'`을 만들고, 실행 계획에서 `USING INDEX idx_reports_brand_date`를 탄다. 컬럼을 가공하지 않는다. |

---

## 면접 꼬리질문

<details>
<summary><strong>Q1. WHERE article_id IN (?, ?, ...) 배치 쿼리에 ID가 10만 개 넘게 들어오면 어떤 문제가 생기며 어떻게 막는가?</strong></summary>

DB와 드라이버에는 단일 SQL에 바인딩할 수 있는 파라미터 개수의 상한이 있어 초과하면 쿼리가 실패한다. SQLite의 기본값은 3.32.0 이전에는 999, 이후에는 32766이고, PostgreSQL 프로토콜의 상한은 65535다. 부모 조회에 페이지 크기 제한을 두고, 대량 작업에서는 ID를 500~1000개씩 나눠 조회한 뒤 하나의 `Map`으로 합친다. 나누면 쿼리 수가 묶음 수만큼 늘고, 여러 쿼리가 같은 시점을 봐야 하는지도 판단해야 한다.

</details>

<details>
<summary><strong>Q2. SELECT COUNT(*)를 없애려고 LIMIT limit + 1을 조회했는데, rows.slice(0, limit)를 빼먹고 rows를 그대로 반환하면 어떻게 되는가?</strong></summary>

`limit=20`을 요청한 클라이언트가 21개를 받는다. 커서를 `limit`번째 행으로 만들면 이미 반환한 21번째 행이 다음 페이지에 다시 나온다. `limit + 1`번째 행은 `hasMore`를 판정하는 데만 쓰고, 반드시 `items = rows.slice(0, limit)`로 자른 뒤 `items`의 마지막 행으로 `nextCursor`를 만든다.

</details>

<details>
<summary><strong>Q3. Base64URL 커서를 클라이언트가 조작해 타입 오류를 일으키거나 다른 사람의 행을 탐색하지 못하게 하려면 무엇을 해야 하는가?</strong></summary>

Base64URL은 암호화가 아니라 인코딩이므로 누구나 풀어서 값을 바꿀 수 있다. `decodeCursor`에서 배열 길이(`2`), 문자열 비공백(`createdAt`), 양의 정수(`Number.isInteger(id) && id > 0`)를 검증해 타입 오류를 `400`으로 막는다. 다른 사용자의 데이터는 커서 검증이 아니라 SQL의 `WHERE user_id = ?` 같은 소유자 조건으로 막고, 값의 변조 자체를 거절해야 하면 커서에 HMAC-SHA256 서명을 붙여 서버에서 검증한다.

</details>

<details>
<summary><strong>Q4. WHERE brand_code = ? AND created_at >= ? AND created_at < ? 에서 복합 인덱스 컬럼 순서를 (created_at, brand_code)로 뒤집으면 왜 불리한가?</strong></summary>

B-Tree 복합 인덱스는 앞 컬럼 `brand_code`로 먼저 정렬하고, 같은 값 안에서 두 번째 컬럼 `created_at`으로 정렬한다. 등호 조건의 `brand_code`가 앞에 있어야 한 브랜드의 `[start, end)` 구간을 이어서 읽는다. 범위 조건인 `created_at`이 앞에 오면 그 기간의 모든 브랜드를 읽으면서 `brand_code`를 걸러야 해서 읽는 범위가 크게 늘어난다. 이 쿼리에는 등호 컬럼을 앞에, 범위 컬럼을 뒤에 둔다.

</details>

<details>
<summary><strong>Q5. 쿼리 수가 2회로 고정되면 최적화가 끝난 것인가?</strong></summary>

아니다. 각 쿼리가 인덱스로 필요한 범위만 읽는지, 반환하는 행과 컬럼이 지나치게 많지 않은지도 확인해야 한다. 예를 들어 `idx_comments_article`이 없으면 쿼리가 2회여도 댓글 테이블을 훑는다. 운영에 가까운 데이터에서 실행 계획과 응답 시간을 함께 본다.

</details>

---

## 선택 치트시트

| 상황 | 선택 | 위치 |
| :--- | :--- | :--- |
| 쿼리 수와 실행 계획을 확인하고 싶다 | 조회를 한 곳으로 모아 세고(`allQuery`, `$queryCount`), `EXPLAIN QUERY PLAN`을 테스트에서 단언 | 2.3, 4.5 |
| 부모 본문이 크고 자식 수가 가변적 | 배치 `WHERE IN`과 `Map` 그룹핑(쿼리 2회, 부모 0건이면 1회), `articles.length === 0`이면 `[]` 반환 | 2.2, 2.3 |
| 부모 행이 작고 단일 왕복이 최우선 | Eager `LEFT JOIN`(쿼리 1회, 부모 컬럼 중복 전송에 주의). 배치와 측정해 비교 | 2.3, 2.4 |
| ORM의 관계 로딩 옵션 | 사용하는 버전의 쿼리 로그로 실제 SQL을 확인 | 2.2 |
| `IN`에 넣을 ID가 많다 | 500개 안팎으로 나눠 조회 | 2.3 |
| 대용량·실시간 목록(뒤 페이지까지 이어 읽는 피드) | 복합 인덱스 `idx_todos_cursor`, Keyset SQL, `limit + 1` 선독 | 3.2, 3.3 |
| 정렬 값이 같을 수 있음 | 고유한 타이브레이커(`id`)를 정렬과 커서 조건에 함께 사용 | 3.1, 3.4 |
| 커서 검증 | 배열 길이 2, 비공백 문자열, 양의 정수 ID, 실패하면 400 | 3.2 |
| 대소문자 무시 검색 | 저장 시 `trim().toUpperCase()` 정규화 후 `WHERE brand_code = ?`, 또는 표현식 인덱스 | 4.1, 4.2 |
| 월·일 구간 검색 | `WHERE created_at >= start AND created_at < nextPeriodStart` | 4.2 |
| 인덱스를 쓰는지 확인 | 테스트에서 실행 계획의 `SEARCH ... USING INDEX`를 단언 | 4.5 |
| 페이지 번호 이동이 필요한 소규모 관리 화면 | 페이지 하한과 크기 상한 `[1, 100]`을 보정한 오프셋 | 4.2, 4.3 |
| 같은 원칙을 다른 환경에 옮길 때 | 환경별 장치와 이유 비교 | 5장 |
