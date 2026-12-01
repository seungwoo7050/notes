# TypeScript (Next.js · React 19) — SSR 렌더링 경계, 서버 캐시 무효화 및 테크니컬 SEO

> **기준 환경**: Node.js 22.13 이상, Next.js 16.3 이상(App Router, `cacheComponents`), React 19.2 이상, TypeScript 5.7 이상, `node:sqlite`
> **선행 원리 노트**: [react-nextjs.md](../../web/react-nextjs.md#ssr-vs-rsc-flight-serialization-boundary) (구획 6–8)

## 이 문서의 목적

**서버에서 그리는 화면, 서버 캐시, 검색엔진에 보내는 정보의 경계를 직접 설계하고 설명할 수 있게 하는 것이 목적이다.**

예제로 SQLite에 저장하는 작은 게시판을 만든다. 글 목록 캐시, 로그인과 작성자 권한, 검색 메타데이터, 실제 HTTP 404, 주소 해시를 쓰는 단계형 화면이 들어 있다.

| 용도 | 읽는 방법 |
| :--- | :--- |
| 기본기 학습 | 0장부터 순서대로 읽고 확인 문제를 푼다 |
| 라이브 코딩·면접 대비 | 1장의 원형, 8장의 실습, 9장의 질문을 먼저 본다 |
| 실무 참고 | 10장의 치트시트에서 상황을 찾아 해당 절로 간다 |

**대상 독자**: 프로그래밍 경험은 있지만 Next.js의 서버 렌더링과 캐시가 처음이거나 오래된 지식을 새로 맞추려는 사람이다.

### 채용 공고의 문구가 실제로 묻는 것

> `"Next.js / SSR 렌더링 경계 설계 및 서버 캐시 무효화"`
> `"테크니컬 SEO(동적 메타데이터·구조화 데이터·사이트맵) 최적화"`

이 문구는 모든 파일에 습관적으로 `"use client"`를 붙이고 `useEffect`로 데이터를 불러오는 수준을 넘었는지 묻는다. 다음 상황을 떠올리면 기준이 분명해진다.

사용자가 로그인해 제목이 `"보안 점검 </script><script>globalThis.__xss=1</script>"`인 글 `#42`를 작성한다. 곧바로 `/posts` 목록과 `/sitemap.xml`을 새로 연다. 같은 때에 검색 크롤러는 `/posts/42?utm_source=email`과 삭제된 `/posts/99999`를 요청한다. 다른 사용자는 `#step=2`가 붙은 단계형 화면에 들어온다.

실제로 묻는 것은 네 가지다.

1. 무엇을 캐시하고, 글이 바뀌면 어떻게 즉시 새로 보이게 하는가.
2. 한 요청 안의 중복 조회를 줄이고, JavaScript 없이도 폼이 동작하게 하는가.
3. 대표 주소, HTTP 상태 코드, 색인 제외, 스크립트 삽입 방어를 구분해 처리하는가.
4. 서버에 없는 브라우저 값을 하이드레이션 오류 없이 보여 주는가.

## 목차

- 0장. 시작하기
- 1장. 전체 흐름과 원형
- 2장. 데이터 계층과 서버 캐시
- 3장. Server Action과 폼
- 4장. 상세 조회와 HTTP 404
- 5장. 테크니컬 SEO
- 6장. 하이드레이션과 직렬화 경계
- 7장. 실브라우저 통합 검증
- 8장. 종합 실습
- 9장. 면접 꼬리질문
- 10장. 선택 치트시트

<a id="ch0-getting-started"></a>
## 0장. 시작하기

### 0.1 설정 파일과 검증 명령

```bash
npx create-next-app@16 board --typescript --eslint --app --src-dir --use-npm --no-tailwind --import-alias '@/*'
cd board
```

파일 배치는 다음과 같다. 각 파일의 코드는 이 문서에 한 번씩 나온다.

```text
board/
├── package.json  tsconfig.json  next.config.ts  vitest.config.ts  playwright.config.ts
├── scripts/reset-e2e-db.mjs
├── e2e/board.spec.ts
└── src/
    ├── proxy.ts
    ├── lib/
    │   ├── db.ts  posts.ts  post-id.ts  post-schema.ts  session.ts  seo.ts
    │   └── __tests__/  seo.test.ts  db-and-session.test.ts
    ├── wizard/  react-boundaries.tsx  react-boundaries.test.tsx
    └── app/
        ├── layout.tsx  robots.ts  sitemap.ts
        ├── wizard/page.tsx
        ├── login/  page.tsx  actions.ts  auth-forms.tsx
        └── posts/
            ├── page.tsx  actions.ts  error.tsx
            ├── new/  page.tsx  new-post-form.tsx
            └── [id]/
                ├── page.tsx  not-found.tsx  post-controls.tsx
                └── edit/  page.tsx  edit-post-form.tsx
```

`package.json`

```json
{
  "name": "board",
  "private": true,
  "type": "module",
  "engines": { "node": ">=22.13" },
  "scripts": {
    "dev": "next dev -p 3186",
    "build": "next build",
    "start": "next start -p 3186",
    "typecheck": "next typegen && tsc --noEmit",
    "test": "vitest run src",
    "e2e": "playwright test"
  },
  "dependencies": {
    "next": "^16.3.0",
    "react": "^19.2.0",
    "react-dom": "^19.2.0",
    "zod": "^4.0.0"
  },
  "devDependencies": {
    "@playwright/test": "^1.55.0",
    "@testing-library/dom": "^10.4.0",
    "@testing-library/react": "^16.3.0",
    "@types/node": "^22.13.0",
    "@types/react": "^19.2.0",
    "@types/react-dom": "^19.2.0",
    "@vitejs/plugin-react": "^4.7.0",
    "jsdom": "^26.0.0",
    "typescript": "^5.7.0",
    "vitest": "^3.2.0"
  }
}
```

`tsconfig.json`

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["dom", "dom.iterable", "ES2022"],
    "strict": true,
    "noEmit": true,
    "module": "esnext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "esModuleInterop": true,
    "isolatedModules": true,
    "resolveJsonModule": true,
    "skipLibCheck": true,
    "incremental": true,
    "plugins": [{ "name": "next" }],
    "paths": { "@/*": ["./src/*"] }
  },
  "include": ["next-env.d.ts", "**/*.ts", "**/*.tsx", ".next/types/**/*.ts"],
  "exclude": ["node_modules"]
}
```

```ts
// next.config.ts
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // "use cache" 지시어와 cacheTag를 사용하려면 필요하다.
  cacheComponents: true,
  // SQLite 모듈은 서버에서만 불러오도록 명시한다.
  serverExternalPackages: ["node:sqlite"],
};

export default nextConfig;
```

```ts
// vitest.config.ts
import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  test: { include: ["src/**/*.test.{ts,tsx}", "exercise/**/*.test.ts"] },
});
```

로그인 쿠키를 서명하려면 비밀 값이 필요하다. 코드에 적지 말고 `.env.local`에 직접 만든다.

```bash
node -e "console.log('SESSION_SECRET=' + require('node:crypto').randomBytes(32).toString('hex'))" >> .env.local
```

검증 명령은 다음 순서로 실행한다.

```bash
npm install
npm run typecheck
npm test
npm run build
npx playwright install chromium
npm run e2e
```

도구가 해 주지 않는 것도 알아 둔다.

- Vitest는 타입 검사를 하지 않는다. `typecheck`를 따로 실행한다.
- Vitest는 `"use cache"`를 해석하지 않는다. 캐시 동작은 빌드한 앱에서 확인해야 한다.
- 타입 검사는 권한 확인 누락이나 이스케이프 누락을 잡지 못한다.
- `next dev`의 캐시 동작은 운영 빌드와 다를 수 있다.

### 0.2 용어

| 용어 | 뜻 |
| :--- | :--- |
| SSR | 서버에서 HTML을 만들어 보내는 방식 |
| 하이드레이션 | 서버가 만든 HTML에 브라우저의 React가 이벤트와 상태를 연결하는 과정 |
| Server Component | 서버에서만 실행되는 컴포넌트. App Router의 기본값 |
| Client Component | `"use client"` 경계 아래의 컴포넌트. 서버에서 미리 그려진 뒤 브라우저에서도 실행된다 |
| Server Action | `"use server"`로 선언해 폼이나 클라이언트가 호출하는 서버 함수 |
| 캐시 태그 | 캐시 항목에 붙이는 이름. 같은 이름의 항목을 한 번에 만료시킨다 |
| 요청 단위 메모이제이션 | 한 요청의 렌더링 안에서 같은 인자의 호출 결과를 재사용하는 것 |
| 정적 셸 | Cache Components가 미리 만들어 먼저 보내는 HTML 부분 |
| 스트리밍 | 응답을 나누어 보내는 방식. 상태 코드는 첫 부분을 보낼 때 정해진다 |
| 점진적 향상 | JavaScript 없이도 기본 기능이 동작하고, 있으면 더 편해지는 설계 |
| canonical | 같은 내용의 여러 주소 가운데 대표 주소를 알리는 링크 |
| JSON-LD | 검색엔진이 읽는 구조화 데이터 형식 |
| 부정 캐시 오염 | "없음"이라는 결과가 캐시에 남아, 자원이 생긴 뒤에도 없다고 답하는 현상 |

<a id="ch1-flow-and-primitives"></a>
## 1장. 전체 흐름과 원형

> **한 줄 요약**: 읽기, 쓰기, 브라우저 경계를 나누고 각 경계에서 무엇을 보장할지 정한다.

### 1.1 요청이 지나가는 길

```mermaid
flowchart TD
    Read["GET /posts/42?utm_source=email"] --> Proxy["proxy: 글 존재 확인"]
    Proxy -->|"없음"| NotFound["HTTP 404 응답"]
    Proxy -->|"있음"| Dedup["getPostCached: 렌더링 안에서 조회 공유"]
    Dedup --> Meta["generateMetadata: canonical"]
    Dedup --> Page["PostPage: 본문과 JSON-LD"]
    Page -->|"postId만 전달"| Client["DeletePostForm, CommentForm"]
    Client -->|"폼 POST"| Action["Server Action: 인증, 검증, 인가"]
    Action --> DB["SQLite 쓰기"]
    DB --> Invalidate["updateTag, revalidatePath, redirect"]
```

### 1.2 순수 TypeScript 원형

프레임워크 API를 외우기 전에 문제의 모양을 먼저 본다. 이 원형은 네 가지를 흉내 낸다. 목록 캐시, 요청 안의 중복 제거, 스크립트 탈출 방지, 서버와 브라우저의 값 분리다. 학습용 축약이며 게시판 앱은 이 파일을 쓰지 않는다.

```ts
// prototype.ts
export type PostRecord = { id: number; title: string; body: string; authorName: string; updatedAt: string };

// 목록만 캐시한다. 단건의 "없음"은 저장하지 않는다.
export class TaggedBoardCache {
  private listCache = new Map<string, { tag: string; data: PostRecord[] }>();

  listPosts(source: PostRecord[]): PostRecord[] {
    const hit = this.listCache.get("posts:all");
    if (hit) return hit.data;
    const snapshot = [...source].sort((a, b) => b.id - a.id);
    this.listCache.set("posts:all", { tag: "posts", data: snapshot });
    return snapshot;
  }

  getPostDynamic(source: PostRecord[], id: number): PostRecord | null {
    return source.find((p) => p.id === id) ?? null;
  }

  invalidateTag(tag: string): void {
    for (const [key, entry] of this.listCache.entries()) {
      if (entry.tag === tag) this.listCache.delete(key);
    }
  }
}

// 요청마다 새로 만들어야 한다. 서버 전체에서 하나를 공유하면 오래된 값이 남는다.
export function createRequestMemo<A, R>(fn: (arg: A) => R): (arg: A) => R {
  const perRequest = new Map<A, R>();
  return (arg: A) => {
    if (perRequest.has(arg)) return perRequest.get(arg)!;
    const value = fn(arg);
    perRequest.set(arg, value);
    return value;
  };
}

export function toCanonicalAndSafeJsonLd(origin: string, rawPath: string, post: PostRecord) {
  const cleanPath = (rawPath.split(/[?#]/, 1)[0] ?? "/").replace(/\/+$/, "") || "/";
  const canonicalUrl = `${origin}${cleanPath}`;
  const jsonLd = JSON.stringify({
    "@context": "https://schema.org",
    "@type": "DiscussionForumPosting",
    headline: post.title,
    mainEntityOfPage: canonicalUrl,
  })
    .replace(/</g, "\\u003c")
    .replace(/>/g, "\\u003e")
    .replace(/&/g, "\\u0026");
  return { canonicalUrl, jsonLd };
}

export function readStepSnapshot(isServer: boolean, clientHash: string): string {
  if (isServer) return "1";
  const matched = clientHash.replace(/^#/, "").match(/step=(\w+)/);
  return matched?.[1] ?? "1";
}
```

### 1.3 기준 입력 추적

이 문서는 다음 입력을 계속 사용한다.

- **입력 A**: `post = { id: 42, title: "캐시 가이드 </script><script>window.__xss=1</script>", body: "첫 줄\n\n  둘째   줄 요약입니다.", authorName: "alice", updatedAt: "2026-11-23T01:00:00.000Z" }`. 요청 주소는 `"/posts/42/?utm_source=email#top"`이고 사이트 오리진은 `"http://localhost:3186"`이다.
- **입력 B**: 없는 주소 `"/posts/99999"`와 비공개 편집 주소 `"/posts/42/edit"`.
- **입력 C**: 주소 해시 `"#step=2"`, 브라우저 시간대 `"Asia/Seoul"`.

주소의 `#` 뒤는 브라우저가 서버로 보내지 않는다. 입력 A의 `#top`은 문자열 처리 함수를 시험하기 위한 값이다.

원형에 입력을 넣으면 다음과 같다.

1. 글 42가 없을 때 `getPostDynamic(db, 42)`는 `null`을 돌려주고 아무것도 저장하지 않는다. 글 42가 생긴 뒤의 조회는 바로 그 글을 찾는다.
2. `listPosts`는 결과를 저장한다. `invalidateTag("posts")`를 호출해야 다음 목록에 새 글이 나타난다.
3. 메모이제이션한 함수에 `42`를 두 번 넘기면 원본은 한 번만 실행된다.
4. `toCanonicalAndSafeJsonLd`는 `"http://localhost:3186/posts/42"`를 만든다. 제목의 `<`와 `>`는 `\u003c`와 `\u003e`가 된다. JSON으로 다시 읽으면 원래 제목이 나온다.
5. `readStepSnapshot(true, "#step=2")`는 `"1"`이고 `readStepSnapshot(false, "#step=2")`는 `"2"`다.

<a id="ch2-data-layer-and-server-cache"></a>
## 2장. 데이터 계층과 서버 캐시

> **한 줄 요약**: 목록은 태그를 붙여 캐시하고, 단건은 요청할 때마다 읽는다.

### 2.1 세 가지 캐시 구분

| 이름 | 수명 | 지우는 방법 | 이 예제의 용도 |
| :--- | :--- | :--- | :--- |
| `React.cache` | 서버 렌더링 한 번 | 필요 없음 | 메타데이터와 본문의 글 조회 공유 |
| `"use cache"` | 요청을 넘어 유지 | `updateTag`, `revalidateTag`, 시간 만료 | 목록과 사이트맵 |
| 브라우저의 라우터 캐시 | 방문 중인 브라우저 | Server Action의 무효화 호출 등 | 화면 이동 |

`cacheLife`를 지정하지 않으면 기본 설정이 적용된다. 서버는 15분이 지나면 다시 검증하고, 브라우저는 5분 동안 신선하다고 본다. 시간만으로는 만료되지 않는다. 이 예제는 쓰기 직후 태그를 만료시키므로 기본 설정을 쓴다.

`updateTag`는 Server Action에서만 호출할 수 있다. 태그의 캐시를 바로 만료시키므로 다음 요청은 새 데이터를 기다린다. 방금 쓴 사람이 자기 결과를 봐야 할 때 알맞다. `revalidateTag(tag, "max")`는 오래된 값을 먼저 보여 주고 뒤에서 갱신한다. Next.js 16에서 인자 하나만 넘기는 `revalidateTag`는 권장되지 않으며 타입 오류가 난다.

### 2.2 데이터베이스

```ts
// src/lib/db.ts
import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { cacheTag } from "next/cache";

export type Post = {
  id: number;
  title: string;
  body: string;
  authorId: number;
  authorName: string;
  createdAt: string;
  updatedAt: string;
};
export type Comment = { id: number; postId: number; body: string; authorName: string; createdAt: string };
export type User = { id: number; username: string; passwordHash: string };
export type WriteFailure = { ok: false; reason: "not_found" | "forbidden" };

type Row = Record<string, unknown>;

let database: DatabaseSync | undefined;

export function getDb(): DatabaseSync {
  if (database) return database;
  const path = process.env.BOARD_DB_PATH ?? "data/board.db";
  if (path !== ":memory:") mkdirSync(dirname(resolve(path)), { recursive: true });
  const db = new DatabaseSync(path);
  // 빌드 중에는 여러 작업자가 같은 파일을 열 수 있어 잠금 대기를 먼저 설정한다.
  db.exec(`
    PRAGMA busy_timeout = 5000;
    PRAGMA journal_mode = WAL;
    PRAGMA foreign_keys = ON;
    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      username TEXT NOT NULL UNIQUE,
      password_hash TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS posts (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      title TEXT NOT NULL,
      body TEXT NOT NULL,
      author_id INTEGER NOT NULL REFERENCES users(id),
      author_name TEXT NOT NULL,
      created_at TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS comments (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      post_id INTEGER NOT NULL REFERENCES posts(id) ON DELETE CASCADE,
      body TEXT NOT NULL,
      author_id INTEGER NOT NULL REFERENCES users(id),
      author_name TEXT NOT NULL,
      created_at TEXT NOT NULL
    );
  `);
  database = db;
  return db;
}

const POST_COLUMNS = "id, title, body, author_id, author_name, created_at, updated_at";

// 캐시가 직렬화할 수 있도록 평범한 객체로 옮긴다.
function mapPostRow(row: Row): Post {
  return {
    id: Number(row.id),
    title: String(row.title),
    body: String(row.body),
    authorId: Number(row.author_id),
    authorName: String(row.author_name),
    createdAt: String(row.created_at),
    updatedAt: String(row.updated_at),
  };
}

export async function listPosts(): Promise<Post[]> {
  "use cache";
  cacheTag("posts");
  const rows = getDb().prepare(`SELECT ${POST_COLUMNS} FROM posts ORDER BY id DESC;`).all();
  return rows.map(mapPostRow);
}

// 의도적으로 캐시하지 않는다. 존재 여부와 삭제가 바로 반영되어야 한다.
export async function getPost(id: number): Promise<Post | null> {
  const row = getDb().prepare(`SELECT ${POST_COLUMNS} FROM posts WHERE id = ?;`).get(id);
  return row ? mapPostRow(row) : null;
}

export async function createPost(
  input: { title: string; body: string; authorId: number; authorName: string },
  now: Date = new Date(),
): Promise<Post> {
  const at = now.toISOString();
  const result = getDb()
    .prepare(
      "INSERT INTO posts (title, body, author_id, author_name, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?);",
    )
    .run(input.title, input.body, input.authorId, input.authorName, at, at);
  return { id: Number(result.lastInsertRowid), ...input, createdAt: at, updatedAt: at };
}

export async function updatePost(
  input: { id: number; authorId: number; title: string; body: string },
  now: Date = new Date(),
): Promise<{ ok: true; post: Post } | WriteFailure> {
  const db = getDb();
  // 확인과 쓰기 사이에 다른 쓰기가 끼어들지 못하게 먼저 쓰기 잠금을 잡는다.
  db.exec("BEGIN IMMEDIATE;");
  try {
    const existing = db.prepare(`SELECT ${POST_COLUMNS} FROM posts WHERE id = ?;`).get(input.id);
    if (!existing) {
      db.exec("COMMIT;");
      return { ok: false, reason: "not_found" };
    }
    if (Number(existing.author_id) !== input.authorId) {
      db.exec("COMMIT;");
      return { ok: false, reason: "forbidden" };
    }
    const updatedAt = now.toISOString();
    db.prepare("UPDATE posts SET title = ?, body = ?, updated_at = ? WHERE id = ? AND author_id = ?;").run(
      input.title,
      input.body,
      updatedAt,
      input.id,
      input.authorId,
    );
    db.exec("COMMIT;");
    return { ok: true, post: { ...mapPostRow(existing), title: input.title, body: input.body, updatedAt } };
  } catch (err) {
    db.exec("ROLLBACK;");
    throw err;
  }
}

export async function deletePost(input: { id: number; authorId: number }): Promise<{ ok: true } | WriteFailure> {
  const db = getDb();
  db.exec("BEGIN IMMEDIATE;");
  try {
    const existing = db.prepare("SELECT author_id FROM posts WHERE id = ?;").get(input.id);
    if (!existing) {
      db.exec("COMMIT;");
      return { ok: false, reason: "not_found" };
    }
    if (Number(existing.author_id) !== input.authorId) {
      db.exec("COMMIT;");
      return { ok: false, reason: "forbidden" };
    }
    db.prepare("DELETE FROM posts WHERE id = ? AND author_id = ?;").run(input.id, input.authorId);
    db.exec("COMMIT;");
    return { ok: true };
  } catch (err) {
    db.exec("ROLLBACK;");
    throw err;
  }
}

export async function listComments(postId: number): Promise<Comment[]> {
  return getDb()
    .prepare("SELECT id, post_id, body, author_name, created_at FROM comments WHERE post_id = ? ORDER BY id;")
    .all(postId)
    .map((row) => ({
      id: Number(row.id),
      postId: Number(row.post_id),
      body: String(row.body),
      authorName: String(row.author_name),
      createdAt: String(row.created_at),
    }));
}

export async function createComment(
  input: { postId: number; body: string; authorId: number; authorName: string },
  now: Date = new Date(),
): Promise<{ ok: true } | { ok: false; reason: "not_found" }> {
  // 한 문장으로 존재 확인과 삽입을 함께 처리한다.
  const result = getDb()
    .prepare(
      "INSERT INTO comments (post_id, body, author_id, author_name, created_at) SELECT id, ?, ?, ?, ? FROM posts WHERE id = ?;",
    )
    .run(input.body, input.authorId, input.authorName, now.toISOString(), input.postId);
  return Number(result.changes) === 1 ? { ok: true } : { ok: false, reason: "not_found" };
}

export function findUser(username: string): User | null {
  const row = getDb().prepare("SELECT id, username, password_hash FROM users WHERE username = ?;").get(username);
  return row ? { id: Number(row.id), username: String(row.username), passwordHash: String(row.password_hash) } : null;
}

// 같은 아이디가 이미 있으면 null을 돌려준다.
export function insertUser(username: string, passwordHash: string): number | null {
  const result = getDb()
    .prepare("INSERT INTO users (username, password_hash) VALUES (?, ?) ON CONFLICT(username) DO NOTHING;")
    .run(username, passwordHash);
  return Number(result.changes) === 1 ? Number(result.lastInsertRowid) : null;
}
```

화면 계층이 데이터베이스 파일 이름에 의존하지 않게 하고 싶을 때는 재노출 파일을 둔다.

```ts
// src/lib/posts.ts
export { createPost, deletePost, getPost, listPosts, updatePost, type Post } from "./db";
```

### 2.3 입력 번호와 폼 검증

`Number("0x2A")`와 `Number("4.2e1")`은 모두 `42`다. 같은 글을 여러 주소로 열 수 있게 되므로 문자열 모양부터 검사한다.

```ts
// src/lib/post-id.ts
export function parsePostId(raw: unknown): number | null {
  if (typeof raw !== "string" || !/^[1-9]\d{0,14}$/.test(raw)) return null;
  return Number(raw);
}
```

```ts
// src/lib/post-schema.ts
import { z } from "zod";

export type FormState = {
  status?: number;
  errors?: { form?: string[]; title?: string[]; body?: string[] };
  values?: { title: string; body: string };
};
export type CommentFormState = {
  status?: number;
  errors?: { form?: string[]; body?: string[] };
  values?: { body: string };
};
export type DeleteFormState = { status?: number; error?: string };

const postSchema = z.object({
  title: z.string().trim().min(1, "제목을 입력하세요.").max(100, "제목은 100자 이하입니다."),
  body: z.string().trim().min(1, "본문을 입력하세요.").max(10_000, "본문은 10000자 이하입니다."),
});
const commentSchema = z.object({
  body: z.string().trim().min(1, "댓글을 입력하세요.").max(1_000, "댓글은 1000자 이하입니다."),
});

export function readText(formData: FormData, name: string): string {
  const value = formData.get(name);
  return typeof value === "string" ? value : "";
}

function messages(issues: { path: PropertyKey[]; message: string }[], field: string): string[] {
  return issues.filter((issue) => issue.path[0] === field).map((issue) => issue.message);
}

export function validatePost(
  formData: FormData,
): { ok: true; data: { title: string; body: string } } | { ok: false; state: FormState } {
  const values = { title: readText(formData, "title"), body: readText(formData, "body") };
  const parsed = postSchema.safeParse(values);
  if (parsed.success) return { ok: true, data: parsed.data };
  const { issues } = parsed.error;
  return {
    ok: false,
    state: { status: 400, errors: { title: messages(issues, "title"), body: messages(issues, "body") }, values },
  };
}

export function validateComment(
  formData: FormData,
): { ok: true; data: { body: string } } | { ok: false; state: CommentFormState } {
  const values = { body: readText(formData, "body") };
  const parsed = commentSchema.safeParse(values);
  if (parsed.success) return { ok: true, data: parsed.data };
  return { ok: false, state: { status: 400, errors: { body: messages(parsed.error.issues, "body") }, values } };
}
```

### 2.4 세션

비밀번호는 `scrypt`로 해시해 저장한다. 로그인 상태는 HMAC-SHA256으로 서명한 `HttpOnly` 쿠키에 담는다. 서명은 위조를 막지만 내용을 숨기지는 않는다. 이 방식은 서버에서 특정 세션만 골라 취소할 수 없다. 로그아웃은 해당 브라우저의 쿠키를 지운다.

```ts
// src/lib/session.ts
import { createHmac, randomBytes, scryptSync, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";

export type Session = { userId: number; username: string; expiresAt: number };

const COOKIE = "board_session";
const MAX_AGE_SECONDS = 60 * 60 * 8;

export function hashPassword(password: string, salt: Buffer = randomBytes(16)): string {
  return `${salt.toString("hex")}:${scryptSync(password, salt, 64).toString("hex")}`;
}

export function verifyPassword(password: string, stored: string): boolean {
  const [saltHex, hashHex] = stored.split(":");
  if (!saltHex || !hashHex) return false;
  const expected = Buffer.from(hashHex, "hex");
  const actual = scryptSync(password, Buffer.from(saltHex, "hex"), 64);
  return expected.length === actual.length && timingSafeEqual(expected, actual);
}

function sign(payload: string): Buffer {
  const secret = process.env.SESSION_SECRET;
  if (!secret || secret.length < 32) throw new Error("SESSION_SECRET은 32자 이상이어야 합니다.");
  return createHmac("sha256", secret).update(payload).digest();
}

export function encodeSession(session: Session): string {
  const payload = Buffer.from(JSON.stringify(session)).toString("base64url");
  return `${payload}.${sign(payload).toString("base64url")}`;
}

export function decodeSession(token: string, now: number = Date.now()): Session | null {
  const [payload, signature] = token.split(".");
  if (!payload || !signature) return null;
  const expected = sign(payload);
  const actual = Buffer.from(signature, "base64url");
  if (expected.length !== actual.length || !timingSafeEqual(expected, actual)) return null;
  // 서명을 확인한 뒤이므로 이 서버가 만든 내용이다.
  const session = JSON.parse(Buffer.from(payload, "base64url").toString("utf8")) as Session;
  return session.expiresAt > now ? session : null;
}

export async function getSession(): Promise<Session | null> {
  const token = (await cookies()).get(COOKIE)?.value;
  return token ? decodeSession(token) : null;
}

export async function startSession(userId: number, username: string, now: number = Date.now()): Promise<void> {
  const token = encodeSession({ userId, username, expiresAt: now + MAX_AGE_SECONDS * 1000 });
  (await cookies()).set(COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    // 로컬 HTTP 실행을 허용하되 HTTPS 사이트에서는 Secure를 켠다.
    secure: process.env.NEXT_PUBLIC_SITE_URL?.startsWith("https://") ?? false,
    path: "/",
    maxAge: MAX_AGE_SECONDS,
  });
}

export async function endSession(): Promise<void> {
  (await cookies()).delete(COOKIE);
}
```

### 2.5 추적

1. `/posts`와 `/sitemap.xml`은 `listPosts()`를 사용한다. 두 결과에는 `posts` 태그가 따라간다.
2. 글 작성 Action이 `updateTag("posts")`를 호출하면 두 곳의 캐시가 만료된다.
3. `getPost(42)`에는 캐시가 없다. 글이 생기기 전에 404를 봤더라도 생성 뒤의 조회는 새 글을 읽는다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `listPosts`의 `"use cache"` | 목록 조회가 캐시되지 않는다. Cache Components에서는 이 조회를 어디서 실행할지 다시 정해야 한다. 동기 SQLite 조회는 빌드 중에 끝나므로 빌드 시점의 목록이 정적 화면에 고정될 수 있다 |
| `cacheTag("posts")` | `updateTag("posts")`가 이 항목을 찾지 못한다. 경로 무효화가 닿지 않는 `/sitemap.xml`은 시간 만료까지 오래될 수 있다 |
| `BEGIN IMMEDIATE` | 확인과 쓰기 사이에 다른 연결의 쓰기가 끼어들 수 있다. `WHERE`의 작성자 조건은 남아 있어도 결과 판정이 어긋날 수 있다 |
| `mapPostRow` | 열 이름과 타입 변환이 호출하는 곳마다 흩어진다 |

### 2.6 환경별로 달라지는 점

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| 직접 운영하는 서버 한 대 | 메모리 캐시가 요청 사이에 유지된다 | 프로세스가 계속 살아 있다 |
| 서버리스 | 실행 중에 만든 캐시가 다음 요청에 없을 수 있다 | 요청마다 다른 인스턴스가 처리할 수 있다 |
| 서버 여러 대 | 태그 만료를 서버끼리 맞추는 장치가 필요하다 | 기본 메모리 캐시는 인스턴스마다 따로다 |
| 앱 밖에서 데이터 변경 | 태그를 만료시킬 경로를 따로 만들어야 한다 | 앱의 Server Action이 실행되지 않는다 |

서버리스처럼 메모리가 유지되지 않는 곳에서는 지시어 한 줄만 바꿔 원격 캐시를 검토한다. 비용과 네트워크 왕복이 추가되며 배포 환경의 지원이 필요하다.

```ts
// examples/list-posts-remote.ts
import { cacheTag } from "next/cache";
import { getDb } from "@/lib/db";

export async function listPostTitlesShared(): Promise<string[]> {
  "use cache: remote";
  cacheTag("posts");
  return getDb().prepare("SELECT title FROM posts ORDER BY id DESC;").all().map((row) => String(row.title));
}
```

로컬 SQLite 파일을 쓰는 이 게시판은 서버 한 대를 전제로 한다. 앱 밖의 변경은 Route Handler에서 `revalidateTag("posts", "max")`로 알릴 수 있다. 그 Handler에는 반드시 호출자 인증을 넣는다.

### 2.7 오답 해부

```ts
// wrong/db.ts — 잘못된 코드: 단건의 "없음"까지 태그 없이 캐시한다
import { getDb } from "@/lib/db";

export async function getPostWrong(id: number) {
  "use cache";
  return getDb().prepare("SELECT title FROM posts WHERE id = ?;").get(id)?.title ?? null;
}
```

장애는 다음 조건에서 생길 수 있다.

1. 누군가 생성 전의 번호를 조회해 `null`이 저장된다.
2. 그 번호의 글이 생긴다.
3. 이 항목에는 태그가 없어 `updateTag("posts")`가 지우지 못한다. 해당 경로를 무효화하지도 않으면 시간 갱신 전까지 `null`이 나올 수 있다.

단건 캐시가 언제나 틀린 것은 아니다. 글마다 태그를 붙이고 생성, 수정, 삭제 때 모두 만료시키면 설계할 수 있다. 이 예제는 규칙을 단순하게 유지하려고 캐시하지 않는다.

### 2.8 테스트

데이터 계층과 세션의 규칙을 메모리 데이터베이스에서 확인한다. 캐시 동작은 7장에서 확인한다.

```ts
// src/lib/__tests__/db-and-session.test.ts
import { beforeAll, describe, expect, it, vi } from "vitest";

// Vitest에는 캐시 범위가 없으므로 태그 호출만 대체한다.
vi.mock("next/cache", () => ({ cacheTag: vi.fn() }));

import { createComment, createPost, deletePost, getPost, insertUser, listComments, updatePost } from "@/lib/db";
import { parsePostId } from "@/lib/post-id";
import { decodeSession, encodeSession, hashPassword, verifyPassword } from "@/lib/session";

beforeAll(() => {
  process.env.BOARD_DB_PATH = ":memory:";
  process.env.SESSION_SECRET = "x".repeat(32);
});

describe("작성자 인가와 삭제", () => {
  it("없는 글은 not_found, 남의 글은 forbidden이며 삭제 시 댓글도 지운다", async () => {
    const alice = insertUser("alice", "unused")!;
    const bob = insertUser("bobby", "unused")!;
    expect(insertUser("alice", "unused")).toBeNull();

    const missing = { id: 999, authorId: alice, title: "t", body: "b" };
    expect(await updatePost(missing)).toEqual({ ok: false, reason: "not_found" });

    const post = await createPost({ title: "t", body: "b", authorId: alice, authorName: "alice" });
    expect(await updatePost({ ...missing, id: post.id, authorId: bob })).toEqual({ ok: false, reason: "forbidden" });
    expect(await deletePost({ id: post.id, authorId: bob })).toEqual({ ok: false, reason: "forbidden" });

    await createComment({ postId: post.id, body: "c", authorId: bob, authorName: "bobby" });
    expect(await deletePost({ id: post.id, authorId: alice })).toEqual({ ok: true });
    expect(await getPost(post.id)).toBeNull();
    expect(await listComments(post.id)).toEqual([]);
  });
});

describe("세션과 번호", () => {
  it("위조와 만료를 거부한다", () => {
    const token = encodeSession({ userId: 1, username: "alice", expiresAt: 2_000 });
    expect(decodeSession(token, 1_000)?.userId).toBe(1);
    expect(decodeSession(token, 2_000)).toBeNull();
    expect(decodeSession(`x${token}`, 1_000)).toBeNull();
  });

  it("비밀번호를 검증한다", () => {
    const stored = hashPassword("pass1234", Buffer.alloc(16, 1));
    expect(verifyPassword("pass1234", stored)).toBe(true);
    expect(verifyPassword("pass12345", stored)).toBe(false);
  });

  it("십진수 양의 정수만 글 번호로 받는다", () => {
    expect(parsePostId("42")).toBe(42);
    for (const raw of ["0", "-1", "042", "0x2A", "4.2e1", " 42", "", null]) {
      expect(parsePostId(raw)).toBeNull();
    }
  });
});
```

<details>
<summary><strong>확인 문제: 단건 조회 getPost()에 "use cache"를 붙이지 않은 이유는 무엇인가?</strong></summary>

없는 번호의 `null`이 저장되면 글이 생긴 뒤에도 없다고 답할 수 있다. 삭제한 글이 계속 보일 수도 있다. 캐시하려면 생성, 수정, 삭제의 모든 경로에서 만료를 보장해야 한다.

</details>

<a id="ch3-server-actions-and-forms"></a>
## 3장. Server Action과 폼

> **한 줄 요약**: Action은 공개된 요청 입구이므로 인증, 검증, 인가를 직접 하고, 성공하면 캐시를 만료시킨 뒤 이동한다.

### 3.1 필요한 개념

`<form action={formAction}>`에 Server Action을 연결하면 JavaScript가 없어도 브라우저가 폼을 `POST`로 보낸다. 이때 `redirect()`는 `303 See Other` 응답이 된다. JavaScript가 있으면 Next.js가 화면 안에서 이동하므로 HTTP 리다이렉트 응답이 보이지 않는다.

`useActionState`는 Action이 돌려준 상태와 처리 중 여부를 알려 준다. 반환값의 `status: 401`은 화면에 쓰는 데이터다. HTTP 응답의 상태 코드를 `401`로 바꾸지 않는다.

`redirect()`는 예외를 던져 흐름을 끝낸다. `try` 블록 안에서 호출하고 `catch`에서 삼키면 이동하지 않는다.

### 3.2 글과 댓글 Action

```ts
// src/app/posts/actions.ts
"use server";

import { revalidatePath, updateTag } from "next/cache";
import { redirect } from "next/navigation";
import { createComment, createPost, deletePost, updatePost } from "@/lib/db";
import { parsePostId } from "@/lib/post-id";
import {
  readText,
  validateComment,
  validatePost,
  type CommentFormState,
  type DeleteFormState,
  type FormState,
} from "@/lib/post-schema";
import { getSession } from "@/lib/session";

const LOGIN = "로그인이 필요합니다. (401)";
const MISSING = "게시글을 찾을 수 없습니다. (404)";

export async function createPostAction(_prev: FormState, formData: FormData): Promise<FormState> {
  const session = await getSession();
  if (!session) {
    return {
      status: 401,
      errors: { form: [LOGIN] },
      values: { title: readText(formData, "title"), body: readText(formData, "body") },
    };
  }

  const result = validatePost(formData);
  if (!result.ok) return result.state;

  // 작성자는 폼이 아니라 서버가 확인한 세션에서 가져온다.
  await createPost({ ...result.data, authorId: session.userId, authorName: session.username });
  updateTag("posts");
  revalidatePath("/posts");
  redirect("/posts");
}

export async function updatePostAction(_prev: FormState, formData: FormData): Promise<FormState> {
  const session = await getSession();
  const postId = parsePostId(formData.get("postId"));
  const values = { title: readText(formData, "title"), body: readText(formData, "body") };

  if (!session) return { status: 401, errors: { form: [LOGIN] }, values };
  if (postId === null) return { status: 404, errors: { form: [MISSING] }, values };

  const result = validatePost(formData);
  if (!result.ok) return result.state;

  const updated = await updatePost({ id: postId, authorId: session.userId, ...result.data });
  if (!updated.ok) {
    return updated.reason === "not_found"
      ? { status: 404, errors: { form: [MISSING] }, values }
      : { status: 403, errors: { form: ["작성자만 수정할 수 있습니다. (403)"] }, values };
  }

  updateTag("posts");
  revalidatePath("/posts");
  revalidatePath(`/posts/${postId}`);
  redirect(`/posts/${postId}`);
}

export async function deletePostAction(_prev: DeleteFormState, formData: FormData): Promise<DeleteFormState> {
  const session = await getSession();
  if (!session) return { status: 401, error: LOGIN };

  const postId = parsePostId(formData.get("postId"));
  if (postId === null) return { status: 404, error: MISSING };

  const deleted = await deletePost({ id: postId, authorId: session.userId });
  if (!deleted.ok) {
    return deleted.reason === "not_found"
      ? { status: 404, error: MISSING }
      : { status: 403, error: "작성자만 삭제할 수 있습니다. (403)" };
  }

  updateTag("posts");
  revalidatePath("/posts");
  revalidatePath(`/posts/${postId}`);
  redirect("/posts");
}

export async function createCommentAction(
  _prev: CommentFormState,
  formData: FormData,
): Promise<CommentFormState> {
  const session = await getSession();
  const values = { body: readText(formData, "body") };
  if (!session) return { status: 401, errors: { form: [LOGIN] }, values };

  const postId = parsePostId(formData.get("postId"));
  if (postId === null) return { status: 404, errors: { form: [MISSING] }, values };

  const result = validateComment(formData);
  if (!result.ok) return result.state;

  const created = await createComment({
    postId,
    body: result.data.body,
    authorId: session.userId,
    authorName: session.username,
  });
  if (!created.ok) return { status: 404, errors: { form: [MISSING] }, values };

  // 댓글은 목록에 나오지 않으므로 posts 태그는 만료시키지 않는다.
  revalidatePath(`/posts/${postId}`);
  return {};
}
```

### 3.3 새 글 폼

```tsx
// src/app/posts/new/new-post-form.tsx
"use client";

import Link from "next/link";
import { useActionState } from "react";
import type { FormState } from "@/lib/post-schema";
import { createPostAction } from "../actions";

const initialState: FormState = {};

export function NewPostForm() {
  const [state, formAction, pending] = useActionState(createPostAction, initialState);

  return (
    <form action={formAction}>
      {state.errors?.form?.[0] && (
        <p role="alert" className="error">
          {state.errors.form[0]} {state.status === 401 && <Link href="/login">로그인</Link>}
        </p>
      )}
      <label>
        제목
        <input name="title" defaultValue={state.values?.title} aria-describedby="title-error" />
      </label>
      <p id="title-error" className="error">{state.errors?.title?.[0]}</p>
      <label>
        본문
        <textarea name="body" rows={6} defaultValue={state.values?.body} aria-describedby="body-error" />
      </label>
      <p id="body-error" className="error">{state.errors?.body?.[0]}</p>
      <button disabled={pending}>{pending ? "저장 중…" : "저장"}</button>
    </form>
  );
}
```

```tsx
// src/app/posts/new/page.tsx
import type { Metadata } from "next";
import { NewPostForm } from "./new-post-form";

export const metadata: Metadata = { title: "새 글", robots: { index: false, follow: false } };

export default function NewPostPage() {
  return (
    <main>
      <h1>새 글</h1>
      <NewPostForm />
    </main>
  );
}
```

### 3.4 로그인

```ts
// src/app/login/actions.ts
"use server";

import { redirect } from "next/navigation";
import { findUser, insertUser } from "@/lib/db";
import { readText } from "@/lib/post-schema";
import { endSession, hashPassword, startSession, verifyPassword } from "@/lib/session";

export type AuthState = { error?: string; username?: string };

export async function registerAction(_prev: AuthState, formData: FormData): Promise<AuthState> {
  const username = readText(formData, "username").trim();
  const password = readText(formData, "password");
  if (!/^[a-z0-9_]{3,20}$/.test(username) || password.length < 8 || password.length > 100) {
    return { error: "아이디는 영문 소문자, 숫자, 밑줄 3~20자이고 비밀번호는 8~100자입니다.", username };
  }
  const userId = insertUser(username, hashPassword(password));
  if (userId === null) return { error: "이미 사용 중인 아이디입니다.", username };
  await startSession(userId, username);
  redirect("/posts");
}

export async function loginAction(_prev: AuthState, formData: FormData): Promise<AuthState> {
  const username = readText(formData, "username").trim();
  const password = readText(formData, "password");
  const user = password.length <= 100 ? findUser(username) : null;
  // 어느 쪽이 틀렸는지 알려 주지 않는다.
  if (!user || !verifyPassword(password, user.passwordHash)) {
    return { error: "아이디 또는 비밀번호가 올바르지 않습니다.", username };
  }
  await startSession(user.id, user.username);
  redirect("/posts");
}

export async function logoutAction(): Promise<void> {
  await endSession();
  redirect("/posts");
}
```

운영 서비스에는 로그인 시도 제한이 추가로 필요하다. 이 예제에는 없다.

```tsx
// src/app/login/auth-forms.tsx
"use client";

import { useActionState } from "react";
import { loginAction, logoutAction, registerAction, type AuthState } from "./actions";

const initialState: AuthState = {};

function CredentialForm({ label, action }: { label: string; action: typeof loginAction }) {
  const [state, formAction, pending] = useActionState(action, initialState);
  return (
    <form action={formAction} aria-label={label}>
      <h2>{label}</h2>
      {state.error && <p role="alert" className="error">{state.error}</p>}
      <label>
        아이디
        <input name="username" autoComplete="username" defaultValue={state.username} />
      </label>
      <label>
        비밀번호
        <input name="password" type="password" />
      </label>
      <button disabled={pending}>{label}하기</button>
    </form>
  );
}

export function AuthForms() {
  return (
    <>
      <CredentialForm label="로그인" action={loginAction} />
      <CredentialForm label="회원가입" action={registerAction} />
      <form action={logoutAction}>
        <button>로그아웃</button>
      </form>
    </>
  );
}
```

```tsx
// src/app/login/page.tsx
import type { Metadata } from "next";
import { AuthForms } from "./auth-forms";

export const metadata: Metadata = { title: "로그인", robots: { index: false, follow: false } };

export default function LoginPage() {
  return (
    <main>
      <h1>계정</h1>
      <AuthForms />
    </main>
  );
}
```

### 3.5 에러 경계

`error.tsx`는 렌더링 중 예상하지 못한 오류를 받는다. Client Component여야 한다. `retry()`는 하위 화면의 데이터를 다시 가져와 그린다. `retry` 속성은 Next.js 16.3부터 안정 기능이다. 검증 실패처럼 예상한 오류는 Action의 반환값으로 처리한다.

```tsx
// src/app/posts/error.tsx
"use client";

export default function PostsError({ error, retry }: { error: unknown; retry: () => void }) {
  // 오류 메시지 대신 서버 로그와 대조할 번호만 보여 준다.
  const digest = error instanceof Error && "digest" in error ? String(error.digest) : undefined;
  return (
    <main>
      <h1>글을 불러오지 못했습니다</h1>
      {digest && <p>오류 번호: {digest}</p>}
      <button onClick={() => retry()}>다시 시도</button>
    </main>
  );
}
```

### 3.6 추적

1. 로그인하지 않고 저장하면 폼에 401 안내가 나오고 입력값이 유지된다.
2. 제목이 비면 `validatePost`가 400 상태 데이터를 돌려준다.
3. 성공하면 `posts` 태그가 만료되고 `/posts`로 이동한다.
4. 남의 글 번호를 조작해 보내면 데이터 계층이 `forbidden`을 돌려준다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| Action 안의 세션 확인 | 화면에 버튼이 없어도 요청을 직접 보내 쓸 수 있다 |
| 데이터 계층의 작성자 확인 | 로그인한 다른 사용자가 번호를 바꿔 수정할 수 있다 |
| `updateTag("posts")` | `revalidatePath("/posts")`가 목록은 갱신해도 `/sitemap.xml`은 오래된 값을 보일 수 있다 |
| `defaultValue` | 검증 실패 뒤 입력값이 유지되지 않을 수 있다. 특히 JavaScript 없이 다시 받은 화면은 비어 있다 |
| `pending`에 따른 버튼 비활성화 | 처리 중에 사용자가 다시 누를 수 있다. 서버의 중복 방지를 대신하지는 않는다 |

`revalidatePath`는 현재 Server Action에서 호출하면 방문했던 다른 화면도 다시 이동할 때 새로 가져오게 만든다. 공식 문서는 이 동작이 임시이며 바뀔 수 있다고 알린다. 데이터의 일관성은 태그에 맡긴다.

### 3.7 환경별로 달라지는 점

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| JavaScript 있음 | 처리 중 상태를 보여 주고 화면 안에서 이동한다 | React가 요청을 보낸다 |
| JavaScript 없음 | 브라우저가 폼을 보내고 `303`을 따라간다 | 표준 HTML 폼으로 동작한다 |
| 외부 시스템의 알림 | `updateTag`를 쓸 수 없다 | Route Handler는 Server Action이 아니다 |
| 즉시 반영이 필요 없는 공개 콘텐츠 | `revalidateTag(tag, "max")`가 맞을 수 있다 | 갱신 중에도 오래된 값을 빠르게 보여 준다 |

```ts
// examples/revalidate-handler.ts (app의 route.ts로 옮겨 쓴다)
import { revalidateTag } from "next/cache";

export async function POST(request: Request) {
  const token = process.env.REVALIDATE_TOKEN;
  if (!token || request.headers.get("authorization") !== `Bearer ${token}`) {
    return new Response(null, { status: 401 });
  }
  revalidateTag("posts", "max");
  return new Response(null, { status: 204 });
}
```

### 3.8 오답 해부와 테스트

```ts
// wrong/actions.ts — 잘못된 코드: redirect의 예외를 catch가 삼킨다
import { redirect } from "next/navigation";

export async function saveWrong(save: () => Promise<void>) {
  try {
    await save();
    redirect("/posts");
  } catch {
    return { status: 500 };
  }
}
```

저장은 성공했는데 사용자는 실패 상태를 받는다. 다시 제출하면 글이 두 번 만들어질 수 있다.

```ts
// src/lib/__tests__/redirect-trap.test.ts
import { redirect } from "next/navigation";
import { describe, expect, it } from "vitest";

describe("redirect", () => {
  it("예외를 던지므로 catch가 가로챌 수 있다", () => {
    let caught: unknown;
    try {
      redirect("/posts");
    } catch (error) {
      caught = error;
    }
    expect(String((caught as { digest?: string }).digest)).toContain("NEXT_REDIRECT");
  });
});
```

`digest`의 문자열은 Next.js 내부 형식이다. 애플리케이션 코드는 이 값에 의존하지 않는다.

<details>
<summary><strong>확인 문제: Server Action 안에서 redirect()를 try/catch로 감싸면 어떤 문제가 생기는가?</strong></summary>

`redirect()`가 던진 예외를 `catch`가 삼켜 이동이 일어나지 않는다. 저장 성공이 실패로 보일 수 있다. 저장의 예외 처리가 필요하면 `try` 블록을 끝낸 뒤 `redirect()`를 호출한다.

</details>

<a id="ch4-detail-routes-and-http-404"></a>
## 4장. 상세 조회와 HTTP 404

> **한 줄 요약**: 상태 코드는 응답을 보내기 전에 정해지므로, 진짜 404가 필요하면 렌더링 전에 확인한다.

### 4.1 필요한 개념

`cacheComponents`를 켠 앱에서는 요청 시점의 값을 읽는 화면이 응답을 시작한 뒤에 렌더링된다. 이때 페이지의 `notFound()`는 `not-found.tsx` 화면과 `noindex` 태그를 보내지만 상태 코드는 `200`으로 남는다. 아래의 `instant = false`를 써도 같다.

그래서 이 예제는 `proxy.ts`에서 먼저 글의 존재를 확인한다. Proxy는 경로를 렌더링하기 전에 실행되며 Next.js 16에서 Node.js 런타임을 사용한다.

요청 값을 읽는 부분은 보통 `<Suspense>`로 감싼다. 하지만 스트리밍으로 나중에 도착한 내용은 화면에 끼워 넣는 데 JavaScript가 필요하다. 이 예제는 JavaScript 없는 사용을 요구하므로 상세와 편집 화면에 `export const instant = false`를 선언한다. 이 설정은 렌더링이 끝날 때까지 이동이 기다리는 것을 허용한다. 빠른 화면 전환을 포기하는 선택이다.

같은 이유로 이 앱에는 `loading.tsx`를 두지 않는다.

### 4.2 Proxy

```ts
// src/proxy.ts
import { NextResponse, type NextRequest } from "next/server";
import { getPost } from "@/lib/db";
import { parsePostId } from "@/lib/post-id";

const NOT_FOUND_HTML = `<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="robots" content="noindex">
<title>글을 찾을 수 없습니다</title></head>
<body><main><h1>글을 찾을 수 없습니다</h1><a href="/posts">목록으로</a></main></body></html>`;

export async function proxy(request: NextRequest) {
  // Server Action의 POST는 통과시켜야 Action이 자기 결과를 돌려줄 수 있다.
  if (request.method !== "GET" && request.method !== "HEAD") return NextResponse.next();

  const raw = request.nextUrl.pathname.split("/")[2];
  if (raw === "new") return NextResponse.next();

  const id = parsePostId(raw);
  if (id !== null && (await getPost(id))) return NextResponse.next();

  // 고정 문자열만 보낸다. 요청에서 온 값을 HTML에 넣지 않는다.
  return new NextResponse(NOT_FOUND_HTML, {
    status: 404,
    headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" },
  });
}

export const config = { matcher: ["/posts/:id", "/posts/:id/edit"] };
```

Proxy의 확인은 편의를 위한 것이다. 권한 검사는 여전히 Action과 페이지에서 한다. Proxy를 CDN에 따로 배치하는 환경에서는 로컬 SQLite 파일을 읽을 수 없으므로 이 방식을 그대로 쓸 수 없다.

### 4.3 상세 화면

```tsx
// src/app/posts/[id]/page.tsx
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { cache } from "react";
import { getPost, listComments } from "@/lib/db";
import { parsePostId } from "@/lib/post-id";
import { buildArticleJsonLd, buildCanonicalUrl, buildMetaDescription, serializeJsonLd } from "@/lib/seo";
import { getSession } from "@/lib/session";
import { CommentForm, DeletePostForm } from "./post-controls";

export const instant = false;

type PageProps = { params: Promise<{ id: string }> };

// generateMetadata와 PostPage가 같은 렌더링에서 조회 결과를 공유한다.
const getPostCached = cache(getPost);

const MISSING_METADATA: Metadata = { title: "글을 찾을 수 없습니다", robots: { index: false, follow: false } };

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const postId = parsePostId((await params).id);
  if (postId === null) return MISSING_METADATA;

  const post = await getPostCached(postId);
  if (!post) return MISSING_METADATA;

  const canonicalUrl = buildCanonicalUrl(`/posts/${post.id}`);
  const description = buildMetaDescription(post.body);

  return {
    title: post.title,
    description,
    alternates: { canonical: canonicalUrl },
    openGraph: {
      type: "article",
      title: post.title,
      description,
      url: canonicalUrl,
      publishedTime: post.createdAt,
      modifiedTime: post.updatedAt,
      authors: [post.authorName],
    },
  };
}

// 서버의 시간대와 관계없이 같은 문자열을 만든다.
function formatSeoul(iso: string): string {
  return new Date(iso).toLocaleString("ko-KR", { timeZone: "Asia/Seoul" });
}

export default async function PostPage({ params }: PageProps) {
  const postId = parsePostId((await params).id);
  if (postId === null) notFound();

  const post = await getPostCached(postId);
  // Proxy 확인 뒤에 삭제되는 경우를 위해 남긴다.
  if (!post) notFound();

  const [comments, session] = await Promise.all([listComments(postId), getSession()]);
  const isOwner = session?.userId === post.authorId;
  const jsonLd = serializeJsonLd(buildArticleJsonLd(post, buildCanonicalUrl(`/posts/${post.id}`)));

  return (
    <main>
      <p><Link href="/posts">목록으로</Link></p>
      <article>
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: jsonLd }} />
        <h1>{post.title}</h1>
        <p className="meta">
          작성자: {post.authorName} · <time dateTime={post.createdAt}>{formatSeoul(post.createdAt)}</time>
          {post.updatedAt !== post.createdAt && " (수정됨)"}
        </p>
        <p style={{ whiteSpace: "pre-wrap" }}>{post.body}</p>
        {isOwner && (
          <div className="post-actions">
            <Link href={`/posts/${post.id}/edit`}>수정</Link>
            <DeletePostForm postId={post.id} />
          </div>
        )}
      </article>
      <section aria-labelledby="comments-heading" className="comments-section">
        <h2 id="comments-heading">댓글 ({comments.length})</h2>
        {comments.length === 0 ? (
          <p>아직 댓글이 없습니다.</p>
        ) : (
          <ul>
            {comments.map((comment) => (
              <li key={comment.id}>
                <p className="meta">
                  {comment.authorName} · <time dateTime={comment.createdAt}>{formatSeoul(comment.createdAt)}</time>
                </p>
                <p style={{ whiteSpace: "pre-wrap" }}>{comment.body}</p>
              </li>
            ))}
          </ul>
        )}
        {session ? (
          // 댓글 수가 바뀌면 폼을 새로 만들어 입력창을 비운다.
          <CommentForm key={comments.length} postId={post.id} />
        ) : (
          <p>댓글을 작성하려면 <Link href="/login">로그인</Link>하세요.</p>
        )}
      </section>
    </main>
  );
}
```

```tsx
// src/app/posts/[id]/post-controls.tsx
"use client";

import { useActionState } from "react";
import type { CommentFormState, DeleteFormState } from "@/lib/post-schema";
import { createCommentAction, deletePostAction } from "../actions";

const initialDeleteState: DeleteFormState = {};
const initialCommentState: CommentFormState = {};

export function DeletePostForm({ postId }: { postId: number }) {
  const [state, formAction, pending] = useActionState(deletePostAction, initialDeleteState);

  return (
    <form action={formAction} className="inline-form">
      <input type="hidden" name="postId" value={postId} />
      <button type="submit" disabled={pending}>{pending ? "삭제 중…" : "삭제"}</button>
      {state.error && <p role="alert" className="error">{state.error}</p>}
    </form>
  );
}

export function CommentForm({ postId }: { postId: number }) {
  const [state, formAction, pending] = useActionState(createCommentAction, initialCommentState);

  return (
    <form action={formAction}>
      <input type="hidden" name="postId" value={postId} />
      {state.errors?.form?.[0] && <p role="alert" className="error">{state.errors.form[0]}</p>}
      <label>
        댓글 내용
        <textarea name="body" rows={3} defaultValue={state.values?.body} aria-describedby="comment-error" />
      </label>
      <p id="comment-error" className="error">{state.errors?.body?.[0]}</p>
      <button disabled={pending}>{pending ? "등록 중…" : "댓글 등록"}</button>
    </form>
  );
}
```

숨은 입력 `postId`는 사용자가 바꿀 수 있다. 그래서 서버가 번호와 권한을 다시 확인한다.

```tsx
// src/app/posts/[id]/not-found.tsx
import Link from "next/link";

export default function PostNotFound() {
  return (
    <main>
      <h1>글을 찾을 수 없습니다</h1>
      <Link href="/posts">목록으로</Link>
    </main>
  );
}
```

### 4.4 편집 화면

```tsx
// src/app/posts/[id]/edit/page.tsx
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getPost } from "@/lib/db";
import { parsePostId } from "@/lib/post-id";
import { getSession } from "@/lib/session";
import { EditPostForm } from "./edit-post-form";

export const instant = false;
export const metadata: Metadata = { title: "글 수정", robots: { index: false, follow: false } };

export default async function EditPostPage({ params }: { params: Promise<{ id: string }> }) {
  const postId = parsePostId((await params).id);
  if (postId === null) notFound();
  const post = await getPost(postId);
  if (!post) notFound();

  const session = await getSession();
  if (!session) {
    return (
      <main>
        <p role="alert">로그인이 필요합니다. (401) <Link href="/login">로그인</Link></p>
      </main>
    );
  }
  if (session.userId !== post.authorId) {
    return (
      <main>
        <p role="alert">작성자만 수정할 수 있습니다. (403)</p>
      </main>
    );
  }
  return (
    <main>
      <h1>글 수정</h1>
      <EditPostForm postId={post.id} title={post.title} body={post.body} />
    </main>
  );
}
```

화면의 401과 403 문구는 안내다. 이 응답의 HTTP 상태 코드는 `200`이다. 실제 쓰기는 `updatePostAction`이 막는다.

```tsx
// src/app/posts/[id]/edit/edit-post-form.tsx
"use client";

import { useActionState } from "react";
import type { FormState } from "@/lib/post-schema";
import { updatePostAction } from "../../actions";

const initialState: FormState = {};

export function EditPostForm({ postId, title, body }: { postId: number; title: string; body: string }) {
  const [state, formAction, pending] = useActionState(updatePostAction, initialState);

  return (
    <form action={formAction}>
      <input type="hidden" name="postId" value={postId} />
      {state.errors?.form?.[0] && <p role="alert" className="error">{state.errors.form[0]}</p>}
      <label>
        제목
        <input name="title" defaultValue={state.values?.title ?? title} aria-describedby="title-error" />
      </label>
      <p id="title-error" className="error">{state.errors?.title?.[0]}</p>
      <label>
        본문
        <textarea name="body" rows={6} defaultValue={state.values?.body ?? body} aria-describedby="body-error" />
      </label>
      <p id="body-error" className="error">{state.errors?.body?.[0]}</p>
      <button disabled={pending}>{pending ? "저장 중…" : "저장"}</button>
    </form>
  );
}
```

### 4.5 추적

`GET /posts/42?utm_source=email`의 흐름은 다음과 같다.

1. Proxy가 글 42를 조회한다.
2. `generateMetadata`와 `PostPage`가 `getPostCached(42)`를 부른다. 둘은 한 번의 조회를 공유한다.
3. 따라서 글 조회는 요청 전체에서 두 번이다. Proxy는 렌더링과 따로 실행되어 `React.cache`를 공유하지 않는다. 댓글 조회는 별도다.
4. `GET /posts/99999`는 Proxy에서 `404`로 끝난다.

진짜 404를 얻는 대가로 조회가 한 번 늘었다. 두 함수의 실행 순서에는 의존하지 않는다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| Proxy의 존재 확인 | 없는 글이 `200`과 `noindex`로 응답한다. 검색 도구는 이를 soft 404로 표시할 수 있다 |
| `React.cache` | 렌더링 안의 글 조회가 한 번 더 생긴다 |
| 페이지의 `notFound()` | 확인 직후 삭제된 글을 그리다가 오류가 난다 |
| `GET`, `HEAD` 제한 | 삭제된 글에 보낸 Action이 Action의 결과 대신 404 HTML을 받는다 |
| `instant = false` | 요청 데이터를 읽는 위치를 알리는 검증 오류가 날 수 있다. `<Suspense>`를 쓰면 JavaScript 없는 화면이 달라진다 |
| `postId`만 전달 | 클라이언트에 필요 없는 데이터가 브라우저로 전송될 수 있다 |

### 4.6 환경별로 달라지는 점

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| 진짜 404와 JavaScript 없는 사용이 필수 | Proxy 확인과 `instant = false` | 이 문서의 선택 |
| 빠른 화면 전환이 우선 | `<Suspense>`나 `loading.tsx` | 정적 셸을 먼저 보낸다. 없는 글은 `200`과 `noindex`가 된다 |
| Cache Components를 쓰지 않음 | 스트리밍을 시작하기 전의 `notFound()`는 `404`가 된다 | 상태 코드가 아직 정해지지 않았다 |
| 조회 비용이 큰 저장소 | Proxy에는 가벼운 존재 확인만 둔다 | 모든 일치 요청에서 실행된다 |

빠른 전환을 택할 때의 대기 화면은 다음과 같다. 이 앱에는 넣지 않는다.

```tsx
// examples/loading.tsx
export default function Loading() {
  return <p>불러오는 중…</p>;
}
```

### 4.7 오답 해부와 테스트

```tsx
// wrong/page.tsx — 잘못된 코드: 없는 글을 정상 화면으로 응답한다
export default function MissingPostWrong() {
  return <p>글 없음</p>;
}
```

상태 코드가 `200`이고 `noindex`도 없다. 검색엔진이 빈 화면을 색인할 수 있다.

```ts
// src/lib/__tests__/proxy.test.ts
import { NextRequest } from "next/server";
import { beforeAll, describe, expect, it, vi } from "vitest";

vi.mock("next/cache", () => ({ cacheTag: vi.fn() }));

import { proxy } from "@/proxy";

beforeAll(() => {
  process.env.BOARD_DB_PATH = ":memory:";
});

describe("proxy", () => {
  it("없는 글과 잘못된 번호의 GET은 404다", async () => {
    for (const path of ["/posts/99999", "/posts/abc", "/posts/99999/edit"]) {
      const response = await proxy(new NextRequest(`http://localhost:3186${path}`));
      expect(response.status).toBe(404);
    }
  });

  it("새 글 화면과 POST는 통과시킨다", async () => {
    const page = await proxy(new NextRequest("http://localhost:3186/posts/new"));
    const post = await proxy(new NextRequest("http://localhost:3186/posts/99999", { method: "POST" }));
    expect([page.status, post.status]).toEqual([200, 200]);
  });
});
```

<a id="ch5-technical-seo"></a>
## 5장. 테크니컬 SEO

> **한 줄 요약**: 대표 주소, 색인 규칙, 구조화 데이터는 서로 다른 장치다.

### 5.1 필요한 개념

- canonical은 대표 주소에 대한 신호다. 검색엔진이 반드시 따르는 명령은 아니다.
- `robots.txt`의 `Disallow`는 방문을 막는다. 색인 제거를 지시하지 않는다.
- `noindex`는 색인 제외를 지시한다. 크롤러가 페이지를 방문해야 읽을 수 있다.
- `noindex`는 접근 통제가 아니다. 비공개 데이터는 권한 검사로 보호한다.
- React는 JSX의 텍스트를 이스케이프한다. `dangerouslySetInnerHTML`의 문자열은 그대로 HTML에 들어간다.

HTML 파서는 JSON의 따옴표를 모른다. 스크립트 안에서 `</script>`를 만나면 태그를 닫는다. 뒤의 문자열이 새 스크립트로 해석될 수 있다.

### 5.2 SEO 함수

```ts
// src/lib/seo.ts
import type { Post } from "./db";

export const DEFAULT_SITE_ORIGIN = "http://localhost:3186";

export function resolveSiteOrigin(): string {
  const raw = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  if (!raw) return DEFAULT_SITE_ORIGIN;
  try {
    const parsed = new URL(raw);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") return parsed.origin;
  } catch {
    return DEFAULT_SITE_ORIGIN;
  }
  return DEFAULT_SITE_ORIGIN;
}

export function buildCanonicalUrl(pathname: string): string {
  const withoutQueryOrHash = pathname.split(/[?#]/, 1)[0] ?? "/";
  const withLeadingSlash = withoutQueryOrHash.startsWith("/") ? withoutQueryOrHash : `/${withoutQueryOrHash}`;
  const normalizedPath = withLeadingSlash.replace(/\/+$/, "") || "/";
  return `${resolveSiteOrigin()}${normalizedPath}`;
}

export function buildMetaDescription(body: string, maxLength = 120): string {
  // 코드 포인트 단위로 잘라 이모지가 반으로 깨지지 않게 한다.
  const chars = Array.from(body.replace(/\s+/g, " ").trim());
  if (chars.length <= maxLength) return chars.join("");
  return `${chars.slice(0, Math.max(0, maxLength - 3)).join("").trimEnd()}...`;
}

export function buildArticleJsonLd(post: Post, canonicalUrl: string) {
  return {
    "@context": "https://schema.org",
    "@type": "DiscussionForumPosting",
    headline: post.title,
    description: buildMetaDescription(post.body),
    text: post.body,
    datePublished: post.createdAt,
    dateModified: post.updatedAt,
    author: { "@type": "Person", name: post.authorName },
    mainEntityOfPage: canonicalUrl,
  };
}

export function serializeJsonLd(data: unknown): string {
  // JSON.stringify는 undefined를 받으면 문자열을 돌려주지 않는다.
  return (JSON.stringify(data) ?? "null")
    .replace(/</g, "\\u003c")
    .replace(/>/g, "\\u003e")
    .replace(/&/g, "\\u0026")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
```

HTML 탈출을 막는 핵심은 `<`의 치환이다. 나머지 치환은 다른 문맥으로 옮겨 쓸 때를 위한 추가 방어다. `buildMetaDescription`의 `maxLength`는 3 이상을 전제로 한다.

Google의 토론 게시물 구조화 데이터는 작성자 이름, 작성 시각, 그리고 본문 `text`나 이미지나 동영상 중 하나를 필수로 요구한다. 그래서 `text`를 넣는다. 필수 항목을 채워도 검색 결과의 특별한 표시가 보장되지는 않는다.

### 5.3 전역 메타데이터와 목록

```tsx
// src/app/layout.tsx
import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import { resolveSiteOrigin } from "@/lib/seo";

export const metadata: Metadata = {
  metadataBase: new URL(resolveSiteOrigin()),
  title: { default: "게시판 연습", template: "%s | 게시판 연습" },
  description: "Next.js App Router Board Cache & Server Actions",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ko">
      <body>
        <nav>
          <Link href="/posts">목록</Link> <Link href="/posts/new">새 글</Link> <Link href="/login">계정</Link>
        </nav>
        {children}
      </body>
    </html>
  );
}
```

```tsx
// src/app/posts/page.tsx
import type { Metadata } from "next";
import Link from "next/link";
import { listPosts } from "@/lib/db";
import { buildCanonicalUrl } from "@/lib/seo";

export const metadata: Metadata = {
  title: "글 목록",
  alternates: { canonical: buildCanonicalUrl("/posts") },
};

export default async function PostsPage() {
  const posts = await listPosts();
  return (
    <main>
      <h1>글 목록</h1>
      <ul>
        {posts.map((post) => (
          <li key={post.id}>
            <Link href={`/posts/${post.id}`}>{post.title}</Link>
          </li>
        ))}
      </ul>
    </main>
  );
}
```

### 5.4 robots와 사이트맵

```ts
// src/app/robots.ts
import type { MetadataRoute } from "next";
import { buildCanonicalUrl } from "@/lib/seo";

// 크롤러가 비공개 화면의 noindex를 읽을 수 있도록 해당 경로를 막지 않는다.
export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: "/", disallow: ["/api/"] },
    sitemap: buildCanonicalUrl("/sitemap.xml"),
  };
}
```

```ts
// src/app/sitemap.ts
import type { MetadataRoute } from "next";
import { listPosts } from "@/lib/db";
import { buildCanonicalUrl } from "@/lib/seo";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const posts = await listPosts();
  return [
    { url: buildCanonicalUrl("/posts") },
    ...posts.map((post) => ({ url: buildCanonicalUrl(`/posts/${post.id}`), lastModified: post.updatedAt })),
  ];
}
```

목록과 사이트맵은 빌드할 때의 데이터베이스로 먼저 만들어진다. 이후의 앱 안 쓰기는 태그 만료로 반영된다.

### 5.5 추적

1. `buildCanonicalUrl("/posts/42/?utm_source=email#top")`은 `"http://localhost:3186/posts/42"`다.
2. 입력 A의 본문 설명은 `"첫 줄 둘째 줄 요약입니다."`다.
3. 직렬화 결과의 `</script>`는 `\u003c/script\u003e`가 된다.
4. 환경 변수가 `"https://board.example.com/sub/path/"`이면 오리진은 `"https://board.example.com"`이다.
5. 환경 변수가 `"javascript:alert(1)"`이면 기본 오리진을 쓴다.

`NEXT_PUBLIC_` 환경 변수는 빌드 때 코드에 고정될 수 있다. 값을 바꾸면 다시 빌드한다. 하위 경로에 배포하는 사이트는 위 오리진 처리에 경로 설정을 추가해야 한다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `serializeJsonLd` | 저장된 제목이나 본문으로 스크립트를 실행할 수 있다 |
| 쿼리 제거 | 추적 주소마다 다른 대표 주소를 알린다. 중복 신호가 분산될 수 있다 |
| `metadataBase` | 상대 주소로 적은 메타데이터의 기준이 없어진다 |
| 사이트맵의 `listPosts` | 목록과 다른 갱신 규칙을 따로 관리해야 한다 |

### 5.6 환경별로 달라지는 점

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| 공개 글 | canonical, 구조화 데이터, 사이트맵에 포함 | 검색 대상이다 |
| 로그인, 작성, 편집 | `noindex`, 사이트맵에서 제외 | 검색 대상이 아니다 |
| 내용에 영향을 주는 쿼리(예: 페이지 번호) | canonical에 남긴다 | 서로 다른 내용이다 |
| 미리보기 배포 전체 | 인증으로 접근을 막거나 전체에 `noindex` | 운영 사이트와 중복 노출을 피한다 |

```ts
// examples/paged-canonical.ts
import { buildCanonicalUrl } from "@/lib/seo";

export function buildPagedCanonical(page: number): string {
  const base = buildCanonicalUrl("/posts");
  return Number.isInteger(page) && page > 1 ? `${base}?page=${page}` : base;
}
```

### 5.7 오답 해부와 테스트

```tsx
// wrong/seo.tsx — 잘못된 코드: 이스케이프 없는 삽입과 색인 규칙 혼동
export const robotsWrong = () => ({
  rules: { userAgent: "*", disallow: ["/api/", "/login", "/posts/*/edit"] },
});

export function JsonLdWrong({ title }: { title: string }) {
  return <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify({ title }) }} />;
}
```

첫째, 악성 제목의 `</script>`가 태그를 닫아 저장형 XSS가 된다. 둘째, 막힌 페이지의 `noindex`는 읽히지 않는다. 외부 링크가 있으면 주소만 검색 결과에 남을 수 있다.

```ts
// src/lib/__tests__/seo.test.ts
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Post } from "@/lib/db";
import { buildArticleJsonLd, buildCanonicalUrl, buildMetaDescription, serializeJsonLd } from "@/lib/seo";

// seo.ts는 타입만 가져오므로 데이터베이스를 열지 않는다.
afterEach(() => vi.unstubAllEnvs());

describe("seo", () => {
  it("buildCanonicalUrl은 추적 쿼리·해시·후행 슬래시를 제거한 절대 URL을 반환한다", () => {
    vi.stubEnv("NEXT_PUBLIC_SITE_URL", "https://board.example.com");
    expect(buildCanonicalUrl("/posts/42/?utm_source=x#top")).toBe("https://board.example.com/posts/42");
    expect(buildCanonicalUrl("posts///")).toBe("https://board.example.com/posts");
    expect(buildCanonicalUrl("/")).toBe("https://board.example.com/");
    expect(buildCanonicalUrl("///")).toBe("https://board.example.com/");
  });

  it("허용하지 않는 스킴은 기본 오리진을 쓴다", () => {
    vi.stubEnv("NEXT_PUBLIC_SITE_URL", "javascript:alert(1)");
    expect(buildCanonicalUrl("/posts")).toBe("http://localhost:3186/posts");
  });

  it("설명은 공백을 합치고 이모지를 깨뜨리지 않는다", () => {
    expect(buildMetaDescription("첫 줄\n\n  둘째   줄 요약입니다.")).toBe("첫 줄 둘째 줄 요약입니다.");
    expect(buildMetaDescription("😀😀😀😀😀", 4)).toBe("😀...");
  });

  it("serializeJsonLd는 </script> 조기 종료 XSS를 이스케이프하고 JSON.parse 역직렬화를 보존한다", () => {
    const post: Post = {
      id: 7,
      title: "</script><script>alert(1)</script>",
      body: "본문 & 요약 > 테스트\u2028다음",
      authorId: 1,
      authorName: "alice",
      createdAt: "2026-11-23T00:00:00.000Z",
      updatedAt: "2026-11-23T01:00:00.000Z",
    };
    const canonical = "https://board.example.com/posts/7";
    const serialized = serializeJsonLd(buildArticleJsonLd(post, canonical));

    expect(serialized).not.toContain("</script>");
    expect(serialized).toContain("\\u003c/script\\u003e");
    expect(serialized).not.toContain("\u2028");
    const parsed = JSON.parse(serialized) as Record<string, unknown>;
    expect(parsed["@type"]).toBe("DiscussionForumPosting");
    expect(parsed.headline).toBe(post.title);
    expect(parsed.text).toBe(post.body);
    expect(parsed.mainEntityOfPage).toBe(canonical);
    expect(serializeJsonLd(undefined)).toBe("null");
  });
});
```

<details>
<summary><strong>확인 문제: 비공개 /edit나 /login 페이지를 검색 결과에서 빼려고 robots.txt에 Disallow: /login을 넣으면 왜 역효과가 나는가?</strong></summary>

`Disallow`는 방문을 막는 규칙이다. 크롤러가 방문하지 못하면 페이지의 `noindex`를 읽을 수 없다. 다른 곳의 링크 때문에 주소만 색인에 남을 수 있으므로, 방문은 허용하고 `noindex`를 선언한다.

</details>

<a id="ch6-hydration-and-serialization-boundary"></a>
## 6장. 하이드레이션과 직렬화 경계

> **한 줄 요약**: 서버와 첫 하이드레이션은 같은 값으로 그리고, 브라우저 값은 그 뒤에 반영한다.

### 6.1 필요한 개념

Client Component도 첫 방문에는 서버에서 HTML로 그려질 수 있다. 서버에는 `window`가 없고 주소의 해시도 도착하지 않는다.

`useSyncExternalStore`는 외부 값을 구독하는 Hook이다.

| 인자 | 역할 |
| :--- | :--- |
| `subscribe` | 값이 바뀌면 알려 달라고 등록하고 해제 함수를 돌려준다 |
| `getSnapshot` | 브라우저의 현재 값을 읽는다 |
| `getServerSnapshot` | 서버 렌더링과 하이드레이션에서 쓰는 값을 읽는다 |

### 6.2 단계형 화면

```tsx
// src/wizard/react-boundaries.tsx
"use client";

import { useSyncExternalStore, type ReactNode } from "react";

export interface UrlStepStore {
  step: string;
  setStep: (nextStep: string) => void;
}

// 구독할 변화가 없는 값에 사용한다. 함수 밖에 두어 매번 다시 구독하지 않게 한다.
function emptySubscribe(_callback: () => void) {
  return () => {};
}

export function getUrlStepSnapshot(): string {
  if (typeof window === "undefined") return "1";
  const hash = window.location.hash.replace(/^#/, "");
  const match = hash.match(/step=(\w+)/);
  if (match?.[1]) return match[1];
  const searchMatch = window.location.search.match(/step=(\w+)/);
  if (searchMatch?.[1]) return searchMatch[1];
  return hash || "1";
}

export function getServerStepSnapshot(): string {
  return "1";
}

export function subscribeToUrlChanges(onStoreChange: () => void) {
  if (typeof window === "undefined") return () => {};
  window.addEventListener("hashchange", onStoreChange);
  window.addEventListener("popstate", onStoreChange);
  return () => {
    window.removeEventListener("hashchange", onStoreChange);
    window.removeEventListener("popstate", onStoreChange);
  };
}

export function useUrlStepStore(): UrlStepStore {
  const step = useSyncExternalStore(subscribeToUrlChanges, getUrlStepSnapshot, getServerStepSnapshot);

  const setStep = (nextStep: string) => {
    if (typeof window !== "undefined") {
      window.location.hash = `step=${nextStep}`;
      // 브라우저의 hashchange는 나중에 발생하므로 구독자에게 바로 알린다.
      window.dispatchEvent(new Event("hashchange"));
    }
  };

  return { step, setStep };
}

export function HydrationSafeClientSlot({
  fallback = null,
  children,
}: {
  fallback?: ReactNode;
  children: () => ReactNode;
}) {
  const isHydrated = useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false,
  );

  if (!isHydrated) return <span data-testid="hydration-fallback">{fallback}</span>;
  return <span data-testid="hydration-client-content">{children()}</span>;
}

const LAST_STEP = 3;

export function StepWizard({ userTimezone }: { userTimezone?: string }) {
  const { step, setStep } = useUrlStepStore();
  // 주소는 사용자가 바꿀 수 있으므로 허용한 단계만 받는다.
  const current = /^[1-3]$/.test(step) ? Number(step) : 1;

  const handleNext = () => {
    if (current < LAST_STEP) setStep(String(current + 1));
  };
  const handlePrev = () => {
    if (current > 1) setStep(String(current - 1));
  };

  return (
    <div data-testid="step-wizard" className="wizard-container">
      <div data-testid="current-step-display" className="step-indicator">{`Current Step: ${current}`}</div>
      <div className="step-content">
        {current === 1 && <div data-testid="step-content-1">Step 1: Account Setup</div>}
        {current === 2 && <div data-testid="step-content-2">Step 2: Profile Details</div>}
        {current === 3 && <div data-testid="step-content-3">Step 3: Confirmation</div>}
      </div>
      <div className="wizard-client-meta">
        <HydrationSafeClientSlot fallback={<span className="loading-tz">Loading timezone...</span>}>
          {() => (
            <span data-testid="client-tz-value">
              {`Client Timezone: ${userTimezone || Intl.DateTimeFormat().resolvedOptions().timeZone}`}
            </span>
          )}
        </HydrationSafeClientSlot>
      </div>
      <div className="wizard-actions">
        <button type="button" data-testid="prev-button" disabled={current <= 1} onClick={handlePrev}>
          Previous
        </button>
        <button type="button" data-testid="next-button" disabled={current >= LAST_STEP} onClick={handleNext}>
          Next
        </button>
      </div>
    </div>
  );
}
```

```tsx
// src/app/wizard/page.tsx
import { StepWizard } from "@/wizard/react-boundaries";

export default function WizardPage() {
  return (
    <main>
      <StepWizard />
    </main>
  );
}
```

### 6.3 추적

`#step=2`로 들어오면 다음 순서가 된다.

1. 서버는 `getServerStepSnapshot()`의 `"1"`로 HTML을 만든다.
2. 브라우저의 하이드레이션도 `"1"`로 대조한다.
3. React가 `getUrlStepSnapshot()`의 `"2"`를 확인하고 다시 렌더링한다.
4. 시간대 자리는 대기 문구였다가 `Asia/Seoul`로 바뀐다.

처음에 1단계가 잠깐 보일 수 있다. 서버가 해시를 모르기 때문이다. 첫 화면부터 맞아야 하면 해시 대신 쿼리 문자열을 쓰고 서버에서 읽는다.

`children`이 함수이므로 하이드레이션 전에는 실행되지 않는다. 그냥 JSX를 넘기면 그 안의 표현식은 부모가 렌더링할 때 이미 계산된다.

### 6.4 직렬화 경계

| 전달 위치 | 함수 전달 | 이유 |
| :--- | :--- | :--- |
| Server Component에서 Client Component로 | 일반 함수는 불가, Server Action은 가능 | 속성을 직렬화해 브라우저로 보낸다 |
| Client Component끼리 | 가능 | 같은 클라이언트 렌더링 안이다 |

직렬화 가능한 값은 원시 값만이 아니다. 평범한 객체, 배열, `Date` 같은 값도 넘길 수 있다. 데이터베이스 연결 같은 클래스 인스턴스는 넘길 수 없다. 이 게시판이 `postId`처럼 작은 값만 넘기는 것은 선택이다. 편집 폼에는 필요한 제목과 본문도 넘긴다.

| 설계 | 빼면 생기는 일 |
| :--- | :--- |
| `getServerSnapshot` | 서버 렌더링에서 오류가 난다. 가까운 `<Suspense>`가 있으면 클라이언트 렌더링으로 넘어가고, 없으면 서버 렌더링이나 빌드가 실패한다 |
| 구독 해제 함수 | 컴포넌트가 사라져도 이벤트 처리가 남는다 |
| 지연 실행 함수 | 브라우저 값 읽기가 서버에서도 실행된다 |
| 단계 범위 검사 | `#top`이나 `#step=99`에서 내용이 비거나 범위 밖으로 이동한다 |

### 6.5 환경별로 달라지는 점

| 환경 | 달라지는 점 | 이유 |
| :--- | :--- | :--- |
| 서버 렌더링 | 고정한 서버 값을 쓴다 | `window`가 없다 |
| 하이드레이션 | 서버 값으로 먼저 대조한다 | HTML과 같아야 한다 |
| 브라우저 안의 이동 | 처음부터 브라우저 값을 읽는다 | 대조할 서버 HTML이 없다 |
| 서버가 알아야 하는 단계 | 쿼리 문자열 사용 | 쿼리는 요청에 포함된다 |

```ts
// examples/query-step.ts
export function readQueryStep(raw: string | string[] | undefined): number {
  return typeof raw === "string" && /^[1-3]$/.test(raw) ? Number(raw) : 1;
}
```

Cache Components 앱에서 `searchParams`를 읽으려면 4.1절처럼 렌더링 위치를 정해야 한다.

### 6.6 오답 해부와 테스트

```tsx
// wrong/wizard.tsx — 잘못된 코드: 서버와 브라우저의 첫 결과가 다르다
export function BrokenStepWizard() {
  const step = typeof window !== "undefined" ? window.location.hash.replace("#step=", "") || "1" : "1";
  return <div data-testid="current-step-display">{`Current Step: ${step}`}</div>;
}
```

서버는 1을 만들고 `#step=2`의 브라우저는 2를 계산한다. React는 불일치를 보고하고 가까운 경계부터 클라이언트에서 다시 그릴 수 있다. 화면이 깜빡이거나 DOM 상태를 잃을 수 있다.

```tsx
// src/wizard/react-boundaries.test.tsx
// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { hydrateRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getServerStepSnapshot, HydrationSafeClientSlot, StepWizard } from "./react-boundaries";

beforeEach(() => {
  window.location.hash = "";
});
afterEach(cleanup);

describe("하이드레이션 경계", () => {
  it("getServerStepSnapshot은 언제나 1을 반환한다", () => {
    expect(getServerStepSnapshot()).toBe("1");
  });

  it("서버 HTML에는 대기 문구가 들어가고 children은 실행되지 않는다", () => {
    const children = vi.fn(() => <span>User Client Data</span>);
    const html = renderToString(
      <HydrationSafeClientSlot fallback={<span>SSR Fallback Placeholder</span>}>{children}</HydrationSafeClientSlot>,
    );
    expect(html).toContain("SSR Fallback Placeholder");
    expect(children).not.toHaveBeenCalled();
  });

  it("#step=2는 오류 없이 하이드레이션한 뒤 2단계가 된다", async () => {
    const container = document.createElement("div");
    container.innerHTML = renderToString(<StepWizard userTimezone="Asia/Seoul" />);
    document.body.append(container);
    expect(container.textContent).toContain("Current Step: 1");

    window.location.hash = "step=2";
    const onError = vi.fn();
    let root!: ReturnType<typeof hydrateRoot>;
    await act(async () => {
      root = hydrateRoot(container, <StepWizard userTimezone="Asia/Seoul" />, { onRecoverableError: onError });
    });
    expect(container.textContent).toContain("Current Step: 2");
    expect(onError).not.toHaveBeenCalled();
    act(() => root.unmount());
    container.remove();
  });

  it("마지막 단계를 넘지 않는다", () => {
    window.location.hash = "step=3";
    render(<StepWizard />);
    fireEvent.click(screen.getByTestId("next-button"));
    expect(window.location.hash).toBe("#step=3");
    expect(screen.getByTestId("next-button")).toHaveProperty("disabled", true);
  });
});
```

<details>
<summary><strong>확인 문제: typeof window !== 'undefined' ? window.location.hash : '1' 분기를 컴포넌트 본문에 직접 쓰면 왜 Hydration Mismatch가 발생하는가?</strong></summary>

서버는 `window`가 없어 1단계를 만든다. 브라우저는 첫 하이드레이션 렌더링에서 `window`가 있어 해시의 2를 읽는다. 두 결과가 달라지지만, `useSyncExternalStore`는 하이드레이션에서도 서버 스냅샷을 써서 이를 맞춘다.

</details>

<a id="ch7-real-browser-verification"></a>
## 7장. 실브라우저 통합 검증

> **한 줄 요약**: 캐시, 상태 코드, 폼, 스크립트 실행 여부는 빌드한 앱과 실제 브라우저에서 확인한다.

### 7.1 설정

테스트는 전용 데이터베이스를 지우고 앱을 빌드해 시작한다. 테스트가 번호를 공유하므로 작업자는 하나다.

```js
// scripts/reset-e2e-db.mjs
import { rmSync } from "node:fs";

for (const suffix of ["", "-wal", "-shm"]) {
  rmSync(`data/e2e.db${suffix}`, { force: true });
}
```

```ts
// playwright.config.ts
import { randomBytes } from "node:crypto";
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  use: { baseURL: "http://localhost:3186" },
  webServer: {
    command: "node scripts/reset-e2e-db.mjs && npm run build && npm run start",
    url: "http://localhost:3186/posts",
    reuseExistingServer: false,
    timeout: 180_000,
    env: {
      BOARD_DB_PATH: "data/e2e.db",
      SESSION_SECRET: randomBytes(32).toString("hex"),
      NEXT_PUBLIC_SITE_URL: "http://localhost:3186",
    },
  },
});
```

### 7.2 시나리오

```ts
// e2e/board.spec.ts
import { DatabaseSync } from "node:sqlite";
import { expect, test, type Page } from "@playwright/test";

// AUTOINCREMENT의 기록을 읽어 다음 글 번호를 예측한다.
function nextId(): number {
  const db = new DatabaseSync("data/e2e.db", { readOnly: true });
  const row = db.prepare("SELECT seq FROM sqlite_sequence WHERE name = 'posts';").get();
  db.close();
  return Number(row?.seq ?? 0) + 1;
}

async function registerUser(page: Page, username: string, password: string) {
  await page.goto("/login");
  const form = page.getByRole("form", { name: "회원가입" });
  await form.getByLabel("아이디").fill(username);
  await form.getByLabel("비밀번호").fill(password);
  await form.getByRole("button", { name: "회원가입하기" }).click();
  await expect(page).toHaveURL(/\/posts$/);
}

async function writePost(page: Page, title: string, body: string) {
  await page.goto("/posts/new");
  await page.getByLabel("제목").fill(title);
  await page.getByLabel("본문").fill(body);
  await page.getByRole("button", { name: "저장" }).click();
  await expect(page).toHaveURL(/\/posts$/);
}

test.describe("JS를 끈 브라우저 (점진적 향상 검증)", () => {
  test.use({ javaScriptEnabled: false });

  test("회원가입과 글 작성 폼을 제출하면 303으로 목록에 돌아오고 새 글이 보인다", async ({ page }) => {
    await registerUser(page, "nojsuser", "pass1234");
    await page.goto("/posts/new");
    await page.getByLabel("제목").fill("JS 없이 쓴 글");
    await page.getByLabel("본문").fill("본문");
    const submitted = page.waitForResponse((response) => response.request().method() === "POST");
    await page.getByRole("button", { name: "저장" }).click();
    expect((await submitted).status()).toBe(303);
    await expect(page).toHaveURL(/\/posts$/);
    await page.getByRole("link", { name: "JS 없이 쓴 글" }).click();
    // 상세 화면도 JavaScript 없이 보여야 한다.
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("JS 없이 쓴 글");
  });
});

test("캐시 경계 회귀 검증: 글이 생기기 전에 열어 본 번호라도, 글을 쓴 뒤에는 상세가 보인다", async ({ page }) => {
  await registerUser(page, "cacheuser", "pass1234");
  const id = nextId();
  const before = await page.goto(`/posts/${id}`);
  expect(before?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "글을 찾을 수 없습니다" })).toBeVisible();

  await writePost(page, "미리 열어 본 번호의 글", "캐시 회귀 테스트");

  await page.goto(`/posts/${id}`);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("미리 열어 본 번호의 글");

  await page.getByRole("button", { name: "삭제" }).click();
  await expect(page).toHaveURL(/\/posts$/);
  expect((await page.request.get(`/posts/${id}`)).status()).toBe(404);
  const sitemap = await (await page.request.get("/sitemap.xml")).text();
  expect(sitemap).not.toContain(`/posts/${id}</loc>`);
});

test("테크니컬 SEO: 동적 canonical·JSON-LD XSS 이스케이프·noindex·robots.txt·sitemap.xml을 검증한다", async ({ page }) => {
  await registerUser(page, "seouser", "pass1234");
  // 쓰기 전에 한 번 읽어 캐시를 채운다.
  await page.request.get("/sitemap.xml");
  const createdId = nextId();
  const xssTitle = "SEO 테스트 </script><script>globalThis.__xss = true</script>";
  await writePost(page, xssTitle, "검색엔진 최적화를 위한  본문   요약입니다.");

  await page.goto(`/posts/${createdId}?utm_source=test`);
  await expect(page).toHaveTitle(`${xssTitle} | 게시판 연습`);
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute(
    "href",
    `http://localhost:3186/posts/${createdId}`,
  );
  const rawJsonLd = await page.locator('script[type="application/ld+json"]').textContent();
  expect(rawJsonLd).not.toContain("</script>");
  expect(await page.evaluate(() => (globalThis as { __xss?: boolean }).__xss)).toBeUndefined();

  await page.goto("/login");
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", /noindex/);

  const robotsText = await (await page.request.get("/robots.txt")).text();
  expect(robotsText).toContain("Sitemap: http://localhost:3186/sitemap.xml");

  const sitemapXml = await (await page.request.get("/sitemap.xml")).text();
  expect(sitemapXml).toContain(`<loc>http://localhost:3186/posts/${createdId}</loc>`);
});
```

### 7.3 각 검증이 증명하는 것

| 검증 | 확인하는 경계 | 확인하지 않는 것 |
| :--- | :--- | :--- |
| 단위 테스트 | 문자열 변환, 권한, 세션, Proxy 분기 | 실제 캐시와 응답 |
| JavaScript 없는 시나리오 | 폼 제출의 `303`, 상세 화면 표시 | 검증 실패 화면 |
| 생성 전 방문 시나리오 | 404, 생성 반영, 삭제 반영 | 서버 여러 대의 캐시 일치 |
| SEO 시나리오 | canonical, 스크립트 미실행, 사이트맵 갱신 | 검색엔진의 실제 색인 |

<a id="ch8-capstone-practice"></a>
## 8장. 종합 실습

### 8.1 요구사항

외부 의존성 없는 TypeScript 모듈로 캐시와 SEO 방어를 구현한다.

1. `buildCanonicalUrl(origin, rawPath)`: `origin`은 `http:`와 `https:`만 허용하고 실패하면 `"http://localhost:3186"`을 쓴다. 경로의 쿼리, 해시, 뒤쪽 `/`를 제거한다.
2. `serializeJsonLd(data)`: `<`, `>`, `&`, `\u2028`, `\u2029`를 유니코드 이스케이프로 바꾼다. `JSON.parse()` 결과는 원본과 같아야 한다.
3. `MiniBoardEngine`: `listPosts()`는 `"posts"` 태그 캐시를 쓴다. `getPost(id)`는 캐시 없이 읽고 없으면 `null`이다. `createPost()`는 저장 후 캐시를 지운다.

### 8.2 골격

```ts
// exercise/mini.ts
export type MiniPost = { id: number; title: string; body: string };

export function buildCanonicalUrl(siteOrigin: string | undefined, pathname: string): string {
  // TODO: 프로토콜 검증, 쿼리와 해시와 뒤쪽 슬래시 제거
  return "";
}

export function serializeJsonLd(data: unknown): string {
  // TODO: 직렬화 후 이스케이프
  return "";
}

export class MiniBoardEngine {
  private rows: MiniPost[] = [];
  private nextSeq = 1;
  private tagCache = new Map<string, MiniPost[]>();

  listPosts(): MiniPost[] {
    // TODO: 캐시 조회, 없으면 번호 내림차순 복사본 저장
    return [];
  }

  getPost(id: number): MiniPost | null {
    // TODO: 캐시를 거치지 않는 조회
    return null;
  }

  createPost(title: string, body: string): MiniPost {
    // TODO: 저장 후 캐시 무효화
    throw new Error("not implemented");
  }
}
```

```ts
// exercise/mini.test.ts
import { expect, it } from "vitest";
import { buildCanonicalUrl, MiniBoardEngine, serializeJsonLd } from "./mini";

it("채점", () => {
  expect(buildCanonicalUrl("javascript:alert(1)", "/posts/42/?utm_source=x#top")).toBe(
    "http://localhost:3186/posts/42",
  );
  const data = { headline: "</script><script>x()</script>" };
  expect(serializeJsonLd(data)).not.toContain("</script>");
  expect(JSON.parse(serializeJsonLd(data))).toEqual(data);

  const board = new MiniBoardEngine();
  expect(board.getPost(1)).toBeNull();
  expect(board.listPosts()).toEqual([]);
  board.createPost("t", "b");
  expect(board.getPost(1)?.title).toBe("t");
  expect(board.listPosts()).toHaveLength(1);
});
```

실행 명령은 `npx vitest run exercise`다.

<details>
<summary><strong>모범 답안</strong></summary>

```ts
// exercise/mini.ts
export type MiniPost = { id: number; title: string; body: string };

export function buildCanonicalUrl(siteOrigin: string | undefined, pathname: string): string {
  let resolvedOrigin = "http://localhost:3186";
  if (siteOrigin?.trim()) {
    try {
      const parsed = new URL(siteOrigin.trim());
      if (parsed.protocol === "http:" || parsed.protocol === "https:") resolvedOrigin = parsed.origin;
    } catch {
      resolvedOrigin = "http://localhost:3186";
    }
  }
  const withoutQueryOrHash = pathname.split(/[?#]/, 1)[0] ?? "/";
  const withLeadingSlash = withoutQueryOrHash.startsWith("/") ? withoutQueryOrHash : `/${withoutQueryOrHash}`;
  return `${resolvedOrigin}${withLeadingSlash.replace(/\/+$/, "") || "/"}`;
}

export function serializeJsonLd(data: unknown): string {
  return (JSON.stringify(data) ?? "null")
    .replace(/</g, "\\u003c")
    .replace(/>/g, "\\u003e")
    .replace(/&/g, "\\u0026")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}

export class MiniBoardEngine {
  private rows: MiniPost[] = [];
  private nextSeq = 1;
  private tagCache = new Map<string, MiniPost[]>();

  listPosts(): MiniPost[] {
    const cached = this.tagCache.get("posts");
    if (cached) return cached;
    const snapshot = this.rows.map((row) => ({ ...row })).sort((a, b) => b.id - a.id);
    this.tagCache.set("posts", snapshot);
    return snapshot;
  }

  getPost(id: number): MiniPost | null {
    const found = this.rows.find((row) => row.id === id);
    // 호출한 쪽의 수정이 저장소에 번지지 않게 복사한다.
    return found ? { ...found } : null;
  }

  createPost(title: string, body: string): MiniPost {
    const created: MiniPost = { id: this.nextSeq++, title, body };
    this.rows.push(created);
    this.tagCache.delete("posts");
    return { ...created };
  }
}
```

</details>

### 8.3 채점 기준

- 허용하지 않는 스킴이 기본 오리진으로 바뀌는가.
- 이스케이프한 결과를 다시 읽으면 원본과 같은가.
- "없음"을 조회한 뒤 글을 만들면 단건과 목록에 모두 나타나는가.
- 반환한 객체를 바꿔도 저장된 글이 변하지 않는가.

<a id="ch9-interview-followups"></a>
## 9장. 면접 꼬리질문

<details>
<summary><strong>Q1. React.cache()와 "use cache"의 수명과 무효화 방식은 어떻게 다른가?</strong></summary>

`React.cache()`는 서버 렌더링 한 번 안에서 결과를 공유하며 따로 무효화하지 않는다. `"use cache"`는 요청을 넘어 유지될 수 있어 시간 만료나 태그 만료가 필요하다. 유지 범위는 배포 환경의 캐시 처리기에 따라 다르다.

</details>

<details>
<summary><strong>Q2. Server Component에서 Client Component로 함수를 넘기면 에러가 나는데, HydrationSafeClientSlot은 왜 함수를 받을 수 있는가?</strong></summary>

서버에서 클라이언트로 넘는 속성은 직렬화되므로 일반 함수를 보낼 수 없고 Server Action 참조만 예외다. `StepWizard`와 `HydrationSafeClientSlot`은 모두 클라이언트 모듈 안에 있다. 그 사이의 함수 전달은 직렬화 경계를 넘지 않는다.

</details>

<details>
<summary><strong>Q3. 삭제된 글에서 200 OK와 "글이 없습니다" 화면을 보내면 왜 SEO에 해로운가?</strong></summary>

검색엔진이 정상 문서로 보거나 soft 404로 판정해 다시 방문할 수 있다. `noindex`는 색인을 막지만 상태 코드를 바꾸지는 않는다. Cache Components에서 진짜 404가 필요하면 응답을 시작하기 전에 확인해야 한다.

</details>

<details>
<summary><strong>Q4. useEffect와 useState(mounted)로 클라이언트 값을 그리는 방식과 비교해 useSyncExternalStore는 무엇이 나은가?</strong></summary>

마운트 여부만 필요하면 두 방식 모두 하이드레이션 불일치를 피한다. 바뀌는 외부 값을 읽을 때는 `useSyncExternalStore`가 구독과 읽기를 한곳에서 정의한다. 또한 동시성 렌더링 중에 화면의 부분마다 다른 값이 보이는 현상을 막는다.

</details>

<details>
<summary><strong>Q5. updateTag와 revalidateTag는 언제 구분해 쓰는가?</strong></summary>

방금 쓴 사용자가 바로 새 결과를 봐야 하면 Server Action에서 `updateTag`를 쓴다. 약간의 지연이 괜찮으면 `revalidateTag(tag, "max")`로 오래된 값을 보여 주며 갱신한다. Route Handler에서는 `updateTag`를 호출할 수 없다.

</details>

<details>
<summary><strong>Q6. 수정 버튼을 작성자에게만 보여 주면 권한 처리가 끝난 것인가?</strong></summary>

아니다. Server Action은 요청을 직접 보내 호출할 수 있다. Action에서 세션을 확인하고 데이터 계층에서 작성자를 대조해야 한다.

</details>

<a id="ch10-quick-cheatsheet"></a>
## 10장. 선택 치트시트

| 상황 | 선택 | 위치 |
| :--- | :--- | :--- |
| 자주 읽는 목록과 사이트맵 | `"use cache"`와 `cacheTag("posts")` | 2.2 |
| 생성과 삭제가 바로 보여야 하는 단건 | 캐시하지 않음 | 2.7 |
| 서버리스나 서버 여러 대 | 캐시 처리기와 태그 일치 방식 검토 | 2.6 |
| 쓴 직후 자기 결과 확인 | `updateTag` | 3.2 |
| 외부 시스템의 변경 알림 | 인증한 Route Handler와 `revalidateTag` | 3.7 |
| JavaScript 없이 동작하는 폼 | Server Action을 `form`에 연결 | 3.3 |
| 예상하지 못한 렌더링 오류 | `error.tsx`와 `retry` | 3.5 |
| 진짜 HTTP 404 | 렌더링 전의 Proxy 확인 | 4.2 |
| 렌더링 안의 중복 조회 | `React.cache` | 4.3 |
| 빠른 화면 전환 우선 | `<Suspense>`와 `200`의 대가 검토 | 4.6 |
| JSON-LD 삽입 | `serializeJsonLd` | 5.2 |
| 비공개 화면의 색인 제외 | 방문 허용과 `noindex` | 5.4 |
| 추적 쿼리 중복 | canonical 정규화 | 5.2 |
| 브라우저에만 있는 값 | `useSyncExternalStore` | 6.2 |
| 서버가 알아야 하는 화면 상태 | 해시 대신 쿼리 | 6.5 |
