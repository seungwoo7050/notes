#!/usr/bin/env python3
"""Deterministically sync `## 목차` in all single-volume notes and regenerate root `INDEX.md`."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SINGLE_VOLUMES = [
    ("CS · Foundations", "cs/algorithms.md", "Python 3.12 · TypeScript"),
    ("CS · Foundations", "cs/statistics.md", "R 4.6 · Python 3.12"),
    ("CS · Systems", "cs/systems/01-hardware-and-kernel.md", "C++20 · C17 (Linux/POSIX)"),
    ("CS · Systems", "cs/systems/02-storage-and-data-pipelines.md", "C++20 · PostgreSQL SQL · Rust · Go"),
    ("CS · Systems", "cs/systems/03-network-and-caching.md", "Rust · Go"),
    ("CS · Systems", "cs/systems/04-distributed-and-verification.md", "Go · Rust"),
    ("CS · Systems", "cs/systems/05-security-and-sandboxing.md", "C17 (Linux) · Rust · Go"),
    ("CS · Systems", "cs/systems/06-ai-systems.md", "Python 3.12 · C++20"),
    ("Languages", "languages/js-ts.md", "JavaScript · TypeScript"),
    ("Languages", "languages/c.md", "C17 · POSIX"),
    ("Languages", "languages/cpp.md", "C++17 · C++20"),
    ("Languages", "languages/go.md", "Go 1.24~1.26"),
    ("Languages", "languages/rust.md", "Rust (2021 Edition)"),
    ("Web · Backend", "web/nodejs-nestjs.md", "TypeScript · Node.js · NestJS"),
    ("Web · Backend", "web/python-fastapi.md", "Python 3.11+ · FastAPI"),
    ("Web · Frontend", "web/react-nextjs.md", "TypeScript · TSX · React · Next.js"),
]

PRACTICE_FILES = [
    ("Practice · TypeScript", "practice/ts/00-core-data-structures.md", "TypeScript"),
    ("Practice · TypeScript", "practice/ts/01-rest-api-and-validation.md", "TypeScript · NestJS · SQLite"),
    ("Practice · TypeScript", "practice/ts/02-rdbms-query-and-pagination.md", "TypeScript · NestJS · SQL"),
    ("Practice · TypeScript", "practice/ts/03-concurrency-and-idempotency.md", "TypeScript · NestJS · SQL"),
    ("Practice · TypeScript", "practice/ts/04-async-outbox-cache-and-realtime.md", "TypeScript · NestJS · SQL"),
    ("Practice · TypeScript", "practice/ts/05-async-fetching-swr-and-race.md", "TypeScript · TSX · React"),
    ("Practice · TypeScript", "practice/ts/06-ssr-cache-and-seo.md", "TypeScript · TSX · Next.js"),
    ("Practice · TypeScript", "practice/ts/07-security-owasp-and-web-defense.md", "TypeScript · Full-stack"),
]

PROJECT_FILES = [
    ("Projects · Web Full-stack", "projects/node-order.md", "TypeScript · NestJS · Next.js · PostgreSQL · Redis"),
    ("Projects · Frontend PWA", "projects/horang.md", "TypeScript · Next.js · Service Worker · Cloudflare Workers"),
    ("Projects · Browser Extension", "projects/medi-bridge.md", "TypeScript · Chrome MV3 · React · Shadow DOM · Workers"),
    ("Projects · Cross-Platform", "projects/hamkke.md", "TypeScript · Next.js · tRPC · PostgreSQL · Capacitor"),
    ("Projects · Realtime Server", "projects/pong-pong.md", "TypeScript · Fastify · WebSocket · Next.js · PostgreSQL"),
    ("Projects · Backend Go", "projects/idemguard.md", "Go · PostgreSQL · RFC 8785 JCS"),
    ("Projects · Backend Go", "projects/pgrelay.md", "Go · PostgreSQL · LISTEN/NOTIFY · SKIP LOCKED"),
    ("Projects · Backend Go", "projects/aigate.md", "Go · HTTP Proxy · Single-Flight · SSE"),
    ("Projects · Applied AI", "projects/citeguard.md", "Python · FastAPI · Hybrid RRF · RAG Verification"),
    ("Projects · Graphics Web", "projects/typography-playground.md", "TypeScript · Next.js · WebGL2 · Web Worker"),
    ("Projects · Frontend Architecture", "projects/portfolio-template.md", "TypeScript · Next.js · Zod · Visual Regression"),
]

ANCHOR_RE = re.compile(r'^<a\s+id="([a-z0-9]+(?:-[a-z0-9]+)*)"></a>\s*$')
SEC_RE = re.compile(r'^###\s+`([0-9]+\.[0-9]+)`\s+(.+)$')
PART_RE = re.compile(r'^#\s+(Part\s+[0-9]+\..+)$')
G_RE = re.compile(r'^##\s+(구획\s+[0-9]+\..+)$')
CH_RE = re.compile(r'^##\s+([0-9]+장\.\s+.+)$')
APP_RE = re.compile(r'^##\s+(부록\s+[A-Z]\..+)$')


def extract_keywords(title: str) -> str:
    backticked = re.findall(r"`([^`]+)`", title)
    latin = re.findall(r"\b[A-Za-z][A-Za-z0-9_+/-]{1,}\b", re.sub(r"`[^`]+`", "", title))
    seen: list[str] = []
    for tok in backticked + latin:
        clean = tok.strip(".,:;()[]")
        if not clean or clean in {"Bridge", "Mini"}:
            continue
        if re.fullmatch(r"[0-9]+(\.[0-9]+)?", clean):
            continue
        if clean not in seen:
            seen.append(clean)
    return ", ".join(f"`{k}`" for k in seen[:6]) if seen else "—"


def parse_single_volume(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0][2:].strip() if lines and lines[0].startswith("# ") else path.stem

    toc_idx = None
    first_part_idx = None
    in_code = False
    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if line.strip() == "## 목차" and toc_idx is None:
            toc_idx = i
        if PART_RE.match(line) and first_part_idx is None:
            first_part_idx = i
            break

    body_start = first_part_idx if first_part_idx is not None else 0
    in_code = False
    pending_anchor: str | None = None
    toc_lines: list[str] = []
    entries: list[dict] = []
    cur_part = ""
    cur_g = ""

    for i in range(body_start, len(lines)):
        line = lines[i]
        if line.strip().startswith("```"):
            in_code = not in_code
            pending_anchor = None
            continue
        if in_code:
            continue
        m_anc = ANCHOR_RE.match(line.strip())
        if m_anc:
            pending_anchor = m_anc.group(1)
            continue

        m_part = PART_RE.match(line)
        if m_part:
            cur_part = m_part.group(1).strip()
            toc_lines.append(f"- {cur_part}")
            pending_anchor = None
            continue

        m_g = G_RE.match(line)
        if m_g:
            cur_g = m_g.group(1).strip()
            toc_lines.append(f"  - {cur_g}")
            pending_anchor = None
            continue

        m_sec = SEC_RE.match(line)
        if m_sec:
            sec_num = m_sec.group(1).strip()
            sec_title = m_sec.group(2).strip()
            slug = pending_anchor or ""
            pending_anchor = None
            if slug:
                toc_lines.append(f"    - [`{sec_num}` {sec_title}](#{slug})")
            else:
                toc_lines.append(f"    - `{sec_num}` {sec_title}")
            entries.append(
                {
                    "part": cur_part,
                    "guhoek": cur_g,
                    "sec_num": sec_num,
                    "sec_title": sec_title,
                    "slug": slug,
                    "keywords": extract_keywords(sec_title),
                }
            )
            continue

        m_app = APP_RE.match(line)
        if m_app:
            app_title = m_app.group(1).strip()
            slug = pending_anchor or ""
            pending_anchor = None
            if slug:
                toc_lines.append(f"- [{app_title}](#{slug})")
            else:
                toc_lines.append(f"- {app_title}")
            continue

        if line.strip():
            pending_anchor = None

    return {
        "title": title,
        "lines": lines,
        "toc_idx": toc_idx,
        "first_part_idx": first_part_idx,
        "toc_lines": toc_lines,
        "entries": entries,
    }


def sync_toc(path: Path, parsed: dict) -> bool:
    toc_idx = parsed["toc_idx"]
    first_part_idx = parsed["first_part_idx"]
    if toc_idx is None or first_part_idx is None:
        return False
    lines = parsed["lines"]
    new_lines = (
        lines[: toc_idx + 1]
        + [""]
        + parsed["toc_lines"]
        + ["", "---", ""]
        + lines[first_part_idx:]
    )
    new_text = "\n".join(new_lines) + "\n"
    old_text = path.read_text(encoding="utf-8")
    if new_text != old_text:
        path.write_text(new_text, encoding="utf-8")
        return True
    return False


def parse_practice(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0][2:].strip() if lines and lines[0].startswith("# ") else path.stem
    in_code = False
    pending_anchor: str | None = None
    entries: list[dict] = []
    for line in lines:
        if line.strip().startswith("```"):
            in_code = not in_code
            pending_anchor = None
            continue
        if in_code:
            continue
        m_anc = ANCHOR_RE.match(line.strip())
        if m_anc:
            pending_anchor = m_anc.group(1)
            continue
        m_ch = re.match(r"^##\s+([0-9]+장\.\s+.+|종합 실습.+|면접 꼬리질문|선택 치트시트)$", line)
        if m_ch:
            heading = m_ch.group(1).strip()
            if pending_anchor:
                entries.append(
                    {
                        "heading": heading,
                        "slug": pending_anchor,
                        "keywords": extract_keywords(heading),
                    }
                )
            pending_anchor = None
            continue
        if line.strip():
            pending_anchor = None
    return {"title": title, "entries": entries}


def parse_project_volume(path: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0][2:].strip() if lines and lines[0].startswith("# ") else path.stem

    toc_idx = None
    first_body_idx = None
    in_code = False
    for i, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if line.strip() == "## 목차" and toc_idx is None:
            toc_idx = i
        if CH_RE.match(line) and first_body_idx is None:
            # Include the <a id="..."></a> line immediately preceding ## 0장. if present
            if i > 0 and ANCHOR_RE.match(lines[i - 1].strip()):
                first_body_idx = i - 1
            else:
                first_body_idx = i
            break

    body_start = first_body_idx if first_body_idx is not None else 0
    in_code = False
    pending_anchor: str | None = None
    toc_lines: list[str] = []
    entries: list[dict] = []

    for i in range(body_start, len(lines)):
        line = lines[i]
        if line.strip().startswith("```"):
            in_code = not in_code
            pending_anchor = None
            continue
        if in_code:
            continue
        m_anc = ANCHOR_RE.match(line.strip())
        if m_anc:
            pending_anchor = m_anc.group(1)
            continue
        m_ch = CH_RE.match(line)
        if m_ch:
            heading = m_ch.group(1).strip()
            slug = pending_anchor or ""
            pending_anchor = None
            if slug:
                toc_lines.append(f"- [{heading}](#{slug})")
            else:
                toc_lines.append(f"- {heading}")
            entries.append(
                {
                    "heading": heading,
                    "slug": slug,
                    "keywords": extract_keywords(heading),
                }
            )
            continue
        m_app = APP_RE.match(line)
        if m_app:
            heading = m_app.group(1).strip()
            slug = pending_anchor or ""
            pending_anchor = None
            if slug:
                toc_lines.append(f"- [{heading}](#{slug})")
            else:
                toc_lines.append(f"- {heading}")
            entries.append(
                {
                    "heading": heading,
                    "slug": slug,
                    "keywords": extract_keywords(heading),
                }
            )
            continue
        if line.strip():
            pending_anchor = None

    return {
        "title": title,
        "lines": lines,
        "toc_idx": toc_idx,
        "first_body_idx": first_body_idx,
        "toc_lines": toc_lines,
        "entries": entries,
    }


def sync_project_toc(path: Path, parsed: dict) -> bool:
    toc_idx = parsed["toc_idx"]
    first_body_idx = parsed["first_body_idx"]
    if toc_idx is None or first_body_idx is None:
        return False
    lines = parsed["lines"]
    new_lines = (
        lines[: toc_idx + 1]
        + [""]
        + parsed["toc_lines"]
        + ["", "---", ""]
        + lines[first_body_idx:]
    )
    new_text = "\n".join(new_lines) + "\n"
    old_text = path.read_text(encoding="utf-8")
    if new_text != old_text:
        path.write_text(new_text, encoding="utf-8")
        return True
    return False


def build_index(
    vol_data: list[tuple[str, str, str, dict]],
    prac_data: list[tuple[str, str, str, dict]],
    proj_data: list[tuple[str, str, str, dict]],
) -> str:
    out: list[str] = [
        "# notes 마스터 참조 색인 (`INDEX`)",
        "",
        r'''이 문서는 `notes` 저장소 전 권역의 모든 최하단 절(`### \`X.Y\``)과 실습·프로젝트 장(`## N장`)을 **불변 앵커(`<a id="...">`)**, **적용 언어**, **핵심 키워드** 기준으로 색인한 마스터 참조 원장입니다. 외부 저장소(`mynote`, `pr-note`, `code-write-practice`, 개발로그)에서 특정 원리·구현 절을 직접 링크할 때 이 색인의 경로와 `#id` 슬러그를 사용합니다.''',
        "",
        "> 자동 생성 파일: `python3 scripts/sync_toc_and_index.py` 실행 시 전 문서 헤딩과 `<a id>`에서 결정론적으로 재생성됩니다.",
        "",
        "## 도메인별 단권 요약",
        "",
        "| 도메인 | 문서 | 적용 언어 | 수록 절 수 |",
        "| :--- | :--- | :--- | :---: |",
    ]
    for domain, rel, langs, pdata in vol_data:
        out.append(f"| {domain} | [{pdata['title']}]({rel}) | `{langs}` | {len(pdata['entries'])} |")
    for domain, rel, langs, pdata in prac_data:
        out.append(f"| {domain} | [{pdata['title']}]({rel}) | `{langs}` | {len(pdata['entries'])} |")
    for domain, rel, langs, pdata in proj_data:
        out.append(f"| {domain} | [{pdata['title']}]({rel}) | `{langs}` | {len(pdata['entries'])} |")

    out.append("")
    out.append("---")
    out.append("")

    for domain, rel, langs, pdata in vol_data:
        out.append(f"## [{pdata['title']}]({rel})")
        out.append("")
        out.append(f"- **분류:** {domain} · **적용 언어:** `{langs}`")
        out.append("")
        out.append("| 구획 | 절 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |")
        out.append("| :--- | :--- | :--- | :--- |")
        for e in pdata["entries"]:
            g_short = re.sub(r"\s*\([^)]*\)$", "", e["guhoek"])
            title_escaped = e["sec_title"].replace("|", "\\|")
            link = f"{rel}#{e['slug']}" if e["slug"] else rel
            slug_col = f"`#{e['slug']}`" if e["slug"] else "—"
            out.append(
                f"| {g_short} | [`{e['sec_num']}` {title_escaped}]({link}) | {slug_col} | {e['keywords']} |"
            )
        out.append("")

    out.append("## 실습 트랙 (`practice/ts/`)")
    out.append("")
    for domain, rel, langs, pdata in prac_data:
        out.append(f"### [{pdata['title']}]({rel})")
        out.append("")
        out.append("| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |")
        out.append("| :--- | :--- | :--- |")
        for e in pdata["entries"]:
            h_escaped = e["heading"].replace("|", "\\|")
            out.append(f"| [{h_escaped}]({rel}#{e['slug']}) | `#{e['slug']}` | {e['keywords']} |")
        out.append("")

    if proj_data:
        out.append("## 프로젝트 아키텍처 단권 (`projects/`)")
        out.append("")
        for domain, rel, langs, pdata in proj_data:
            out.append(f"### [{pdata['title']}]({rel})")
            out.append("")
            out.append(f"- **분류:** {domain} · **적용 언어:** `{langs}`")
            out.append("")
            out.append("| 장 · 링크 | 불변 앵커(`#id`) | 핵심 키워드 |")
            out.append("| :--- | :--- | :--- |")
            for e in pdata["entries"]:
                h_escaped = e["heading"].replace("|", "\\|")
                link = f"{rel}#{e['slug']}" if e["slug"] else rel
                slug_col = f"`#{e['slug']}`" if e["slug"] else "—"
                out.append(f"| [{h_escaped}]({link}) | {slug_col} | {e['keywords']} |")
            out.append("")

    return "\n".join(out).rstrip() + "\n"


def main() -> None:
    vol_data = []
    updated = 0
    for domain, rel, langs in SINGLE_VOLUMES:
        p = ROOT / rel
        if not p.exists():
            print(f"[SKIP missing] {rel}")
            continue
        parsed = parse_single_volume(p)
        if sync_toc(p, parsed):
            updated += 1
        vol_data.append((domain, rel, langs, parsed))

    prac_data = []
    for domain, rel, langs in PRACTICE_FILES:
        p = ROOT / rel
        if not p.exists():
            print(f"[SKIP missing] {rel}")
            continue
        prac_data.append((domain, rel, langs, parse_practice(p)))

    proj_data = []
    for domain, rel, langs in PROJECT_FILES:
        p = ROOT / rel
        if not p.exists():
            print(f"[SKIP missing] {rel}")
            continue
        parsed = parse_project_volume(p)
        if sync_project_toc(p, parsed):
            updated += 1
        proj_data.append((domain, rel, langs, parsed))

    index_text = build_index(vol_data, prac_data, proj_data)
    (ROOT / "INDEX.md").write_text(index_text, encoding="utf-8")
    print(f"Synced TOCs (updated {updated} files) and generated INDEX.md ({len(index_text)} chars).")


if __name__ == "__main__":
    main()
