#!/usr/bin/env python3
"""Comprehensive repository lint, anchor/link integrity, and multi-compiler verification gate."""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STUBS_DIR = ROOT / "scripts" / "linux_uapi_stubs"

CLANG = "/Library/Developer/CommandLineTools/usr/bin/clang"
CLANGXX = "/Library/Developer/CommandLineTools/usr/bin/clang++"
SDK = "/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk"
GO_BIN = "/opt/homebrew/bin/go"
GOFMT_BIN = "/opt/homebrew/bin/gofmt"
RUSTC = "/opt/homebrew/bin/rustc"
NODE_BIN = "node"
RSCRIPT = "/usr/local/bin/Rscript"

SINGLE_VOLUMES = [
    "cs/algorithms.md",
    "cs/statistics.md",
    "cs/systems/01-hardware-and-kernel.md",
    "cs/systems/02-storage-and-data-pipelines.md",
    "cs/systems/03-network-and-caching.md",
    "cs/systems/04-distributed-and-verification.md",
    "cs/systems/05-security-and-sandboxing.md",
    "cs/systems/06-ai-systems.md",
    "languages/js-ts.md",
    "languages/c.md",
    "languages/cpp.md",
    "languages/go.md",
    "languages/rust.md",
    "web/nodejs-nestjs.md",
    "web/python-fastapi.md",
    "web/react-nextjs.md",
]

NO_TS_VOLUMES = {
    "cs/systems/03-network-and-caching.md",
    "cs/systems/04-distributed-and-verification.md",
    "cs/systems/05-security-and-sandboxing.md",
}

PRACTICE_FILES = [f"practice/ts/{p.name}" for p in sorted((ROOT / "practice/ts").glob("*.md"))]
PROJECT_FILES = [f"projects/{p.name}" for p in sorted((ROOT / "projects").glob("*.md"))] if (ROOT / "projects").is_dir() else []

ANCHOR_RE = re.compile(r'^<a\s+id="([a-z0-9]+(?:-[a-z0-9]+)*)"></a>\s*$')
SEC_RE = re.compile(r'^###\s+`([0-9]+\.[0-9]+)`\s+(.+)$')
CHAPTER_RE = re.compile(r'^##\s+[0-9]+장\.\s+.+$')
PROJ_CH_RE = re.compile(r'^##\s+([0-9]+)장\.\s+(.+)$')
PROJ_APP_RE = re.compile(r'^##\s+부록\s+[A-Z]\.\s+(.+)$')
PROJ_SUB_RE = re.compile(r'^###\s+([0-9]+)\.([1-4])\s+(.+)$')

PROJECT_FORBIDDEN_META_RE = re.compile(r"면접 방어|인터뷰 방어|이력서 주장|면접관|압박 질문|압박 꼬리질문")
PROJECT_FORBIDDEN_CLICHE_RE = re.compile(r"바이브 코딩|극대화|혁신적인|완벽한|매끄럽|고도화|무서버 실시간 SSR")

AGENT_ARTIFACT_PATTERNS = [
    r"작성해\s*드렸",
    r"작성했으니",
    r"요청하신",
    r"질문하신",
    r"수정해\s*드",
    r"확인해\s*드리",
    r"알려\s*드리",
]
EXAG_PATTERN = re.compile(r"100%\s*차단|원천\s*차단|완벽히\s*차단|절대\s*불가능")


def github_slug(heading: str) -> str:
    s = heading.strip().lower()
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"[^\w\s-]", "", s, flags=re.UNICODE)
    s = re.sub(r"\s+", "-", s.strip())
    return s


def iter_md_files() -> list[Path]:
    files = []
    for p in sorted(ROOT.rglob("*.md")):
        rel = str(p.relative_to(ROOT))
        if rel.startswith(".git/") or rel.startswith("scripts/"):
            continue
        files.append(p)
    return files


def extract_anchors_and_slugs(path: Path) -> set[str]:
    ids: set[str] = set()
    lines = path.read_text(encoding="utf-8").splitlines()
    in_code = False
    fence_len = 0
    for line in lines:
        fm = re.match(r"^(`{3,})", line)
        if fm:
            n = len(fm.group(1))
            if not in_code:
                in_code = True
                fence_len = n
            elif n >= fence_len and line.strip() == "`" * n:
                in_code = False
                fence_len = 0
            continue
        if in_code:
            continue
        m_a = ANCHOR_RE.match(line.strip())
        if m_a:
            ids.add(m_a.group(1))
        m_h = re.match(r"^#{1,3}\s+(.+)$", line)
        if m_h:
            ids.add(github_slug(m_h.group(1)))
    return ids


def count_unescaped_pipes(row: str) -> int:
    stripped = re.sub(r"\\\|", "", row)
    return stripped.count("|")


def check_markdown_file(path: Path, rel: str, errors: list[str], all_anchors: dict[str, set[str]]) -> list[tuple[str, int, str]]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    blocks: list[tuple[str, int, str]] = []

    in_code = False
    fence_len = 0
    cur_lang = ""
    cur_start = 0
    cur_code: list[str] = []

    in_table = False
    table_cols = 0

    explicit_ids: list[str] = []
    sec_nums: list[float] = []
    chap_nums: list[int] = []
    has_appendix = False
    cur_chap: int | None = None
    cur_sub: str | None = None
    chap_subs: dict[int, set[str]] = {}
    chap_qna: dict[int, bool] = {}
    chap_exec: dict[int, bool] = {}

    prev_nonempty = ""
    prev_was_anchor = False
    guhoek_count = 0
    cheatsheet_count = 0
    has_usage = False
    has_toc = False

    for idx, line in enumerate(lines, 1):
        fm = re.match(r"^(`{3,})(.*)$", line)
        if fm:
            n = len(fm.group(1))
            rest = fm.group(2).strip()
            if not in_code:
                if "`" in rest:
                    errors.append(f"{rel}:{idx}: malformed code fence tag `{rest}`")
                in_code = True
                fence_len = n
                cur_lang = rest.lower()
                cur_start = idx
                cur_code = []
                in_table = False
            elif n >= fence_len and rest == "":
                in_code = False
                code_str = "\n".join(cur_code)
                blocks.append((cur_lang, cur_start, code_str))
                if rel in PROJECT_FILES and cur_chap is not None and cur_sub == f"{cur_chap}.3":
                    is_ts_exec = cur_lang in {"ts", "typescript"} and bool(
                        re.search(r"""['"]node:assert(?:/strict)?['"]""", code_str)
                    )
                    is_go_exec = cur_lang == "go" and bool(re.search(r"(?m)^func\s+main\s*\(", code_str))
                    is_py_exec = cur_lang in {"python", "py"} and ("if __name__" in code_str)
                    if is_ts_exec or is_go_exec or is_py_exec:
                        chap_exec[cur_chap] = True
                fence_len = 0
            else:
                cur_code.append(line)
            continue

        if in_code:
            cur_code.append(line)
            continue

        if re.match(r"^\s+```", line):
            errors.append(f"{rel}:{idx}: indented code fence `{line.strip()}`")

        # Table pipe check
        if line.startswith("|") and line.rstrip().endswith("|") and len(line.strip()) > 2:
            cols = count_unescaped_pipes(line.rstrip())
            if not in_table:
                in_table = True
                table_cols = cols
            elif cols != table_cols:
                errors.append(
                    f"{rel}:{idx}: markdown table pipe mismatch (expected {table_cols} pipes, got {cols})"
                )
        else:
            in_table = False
            table_cols = 0

        if line.startswith("####"):
            errors.append(f"{rel}:{idx}: forbidden H4+ heading `{line[:60]}`")

        # Outside inline code checks (also strip double-backtick inline code and HTML <code> tags)
        no_ic = re.sub(r"``.*?``|`[^`]*`|<code>[^<]*</code>", "", line)
        if re.search(r"\$\$|\$[^$\s]", no_ic):
            errors.append(f"{rel}:{idx}: LaTeX math outside code/backticks: `{line[:70]}`")
        if EXAG_PATTERN.search(no_ic):
            errors.append(f"{rel}:{idx}: exaggerated phrasing: `{line[:70]}`")
        for pat in AGENT_ARTIFACT_PATTERNS:
            if re.search(pat, no_ic):
                errors.append(f"{rel}:{idx}: conversational/agent artifact `{pat}`")
        if rel in PROJECT_FILES:
            m_meta = PROJECT_FORBIDDEN_META_RE.search(no_ic)
            if m_meta:
                errors.append(f"{rel}:{idx}: forbidden prep meta phrasing `{m_meta.group(0)}`")
            m_cliche = PROJECT_FORBIDDEN_CLICHE_RE.search(no_ic)
            if m_cliche:
                errors.append(f"{rel}:{idx}: forbidden project cliché `{m_cliche.group(0)}`")

        if rel != "CONTRIBUTING.md" and re.search(r"(?<![a-z0-9-])systems\.md", line):
            errors.append(f"{rel}:{idx}: stale reference to deleted `cs/systems.md`")

        if line.strip() == "## 이 문서의 사용법":
            has_usage = True
        if line.strip() == "## 목차":
            has_toc = True
        if re.match(r"^##\s+구획\s+[0-9]+\.", line):
            guhoek_count += 1
        if re.match(r"^###\s+구획\s+[0-9]+\s+—\s+10초 치트시트 & 면접 방어선", line):
            cheatsheet_count += 1

        m_a = ANCHOR_RE.match(line.strip())
        if m_a:
            aid = m_a.group(1)
            if aid in explicit_ids:
                errors.append(f"{rel}:{idx}: duplicate anchor id `{aid}`")
            explicit_ids.append(aid)
            prev_was_anchor = True
            continue

        if rel in SINGLE_VOLUMES:
            m_sec = SEC_RE.match(line)
            if m_sec:
                if not prev_was_anchor:
                    errors.append(f"{rel}:{idx}: missing `<a id=\"...\"></a>` immediately above `{line[:60]}`")
                val = float(m_sec.group(1))
                if sec_nums and val <= sec_nums[-1]:
                    errors.append(f"{rel}:{idx}: non-monotonic section number `{m_sec.group(1)}` <= `{sec_nums[-1]}`")
                sec_nums.append(val)

        if rel in PRACTICE_FILES and CHAPTER_RE.match(line):
            if not prev_was_anchor:
                errors.append(f"{rel}:{idx}: missing `<a id=\"...\"></a>` immediately above `{line[:60]}`")

        if rel in PROJECT_FILES:
            m_pch = PROJ_CH_RE.match(line)
            if m_pch:
                if not prev_was_anchor:
                    errors.append(f"{rel}:{idx}: missing `<a id=\"...\"></a>` immediately above `{line[:60]}`")
                cnum = int(m_pch.group(1))
                chap_nums.append(cnum)
                cur_chap = cnum
                cur_sub = None
            elif PROJ_APP_RE.match(line):
                if not prev_was_anchor:
                    errors.append(f"{rel}:{idx}: missing `<a id=\"...\"></a>` immediately above `{line[:60]}`")
                has_appendix = True
                cur_chap = None
                cur_sub = None
            else:
                m_sub = PROJ_SUB_RE.match(line)
                if m_sub and cur_chap is not None and int(m_sub.group(1)) == cur_chap:
                    snum = m_sub.group(2)
                    cur_sub = f"{cur_chap}.{snum}"
                    chap_subs.setdefault(cur_chap, set()).add(snum)
                elif cur_chap is not None and cur_sub == f"{cur_chap}.4" and line.strip() == "> **설계 검증 Q&A**":
                    chap_qna[cur_chap] = True

        if line.strip():
            prev_was_anchor = False
            prev_nonempty = line

        # Relative link check: replace inline backtick spans with `CODE` so `[`backticked`](url)` is preserved while `` `arr[i](x)` `` is ignored
        link_line = re.sub(r"``.*?``|`[^`]*`|<code>[^<]*</code>", "CODE", line)
        for lm in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", link_line):
            target = lm.group(1).strip()
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            if "#" in target:
                fpath_part, frag = target.split("#", 1)
            else:
                fpath_part, frag = target, ""
            resolved = path if not fpath_part else (path.parent / fpath_part).resolve()
            try:
                resolved_rel = str(resolved.relative_to(ROOT))
            except ValueError:
                errors.append(f"{rel}:{idx}: link escapes repository `{target}`")
                continue
            if not resolved.exists():
                errors.append(f"{rel}:{idx}: broken file link `{target}`")
                continue
            if frag:
                anchors_in_target = all_anchors.get(resolved_rel, set())
                if frag not in anchors_in_target:
                    errors.append(f"{rel}:{idx}: broken anchor `#{frag}` in `{target}`")

        # Also validate backticked relative .md paths like `../../web/nodejs-nestjs.md`
        for bm in re.finditer(r"`((?:\.\./)+[a-zA-Z0-9_./-]+\.md)`", line):
            rel_ref = bm.group(1)
            resolved = (path.parent / rel_ref).resolve()
            if not resolved.exists():
                errors.append(f"{rel}:{idx}: broken inline code path `{rel_ref}`")

    if rel in SINGLE_VOLUMES:
        if not has_usage:
            errors.append(f"{rel}: missing `## 이 문서의 사용법`")
        if not has_toc:
            errors.append(f"{rel}: missing `## 목차`")
        else:
            # Verify 1:1 ## 목차 links match body ### `X.Y` sections
            in_toc = False
            toc_links: list[str] = []
            for ln in lines:
                if ln.strip() == "## 목차":
                    in_toc = True
                    continue
                if in_toc:
                    if ln.strip().startswith("# Part ") or ln.strip() == "---":
                        if toc_links:
                            break
                        continue
                    m_tl = re.search(r"^\s*-\s+\[`[0-9]+\.[0-9]+`.*\]\(#([a-z0-9-]+)\)\s*$", ln)
                    if m_tl:
                        toc_links.append(m_tl.group(1))
            if len(toc_links) != len(sec_nums):
                errors.append(f"{rel}: TOC section link count ({len(toc_links)}) != body sections ({len(sec_nums)})")
        if not sec_nums or sec_nums[0] != 0.0 or sec_nums[-1] != 10.0:
            errors.append(f"{rel}: section numbers must span 0.0 -> 10.0 (got {sec_nums[:1]} -> {sec_nums[-1:]})")
        if guhoek_count == 0 or guhoek_count != cheatsheet_count:
            errors.append(f"{rel}: guhoek ({guhoek_count}) != cheatsheet ({cheatsheet_count}) count")
        if rel in NO_TS_VOLUMES:
            ts_blocks = [b for b in blocks if b[0] in {"ts", "typescript", "tsx", "js", "javascript"}]
            if ts_blocks:
                errors.append(f"{rel}: forbidden TS/JS blocks remain ({len(ts_blocks)} found)")

    if rel in PROJECT_FILES:
        if not has_usage:
            errors.append(f"{rel}: missing `## 이 문서의 사용법`")
        if not has_toc:
            errors.append(f"{rel}: missing `## 목차`")
        else:
            in_toc = False
            toc_links: list[str] = []
            for ln in lines:
                if ln.strip() == "## 목차":
                    in_toc = True
                    continue
                if in_toc:
                    if ln.strip() == "---" or PROJ_CH_RE.match(ln):
                        if toc_links:
                            break
                        continue
                    m_tl = re.search(r"^\s*-\s+\[.+\]\(#([a-z0-9-]+)\)\s*$", ln)
                    if m_tl:
                        toc_links.append(m_tl.group(1))
            expected_toc = len(chap_nums) + (1 if has_appendix else 0)
            if len(toc_links) != expected_toc:
                errors.append(f"{rel}: TOC link count ({len(toc_links)}) != body chapters+appendix ({expected_toc})")
        if len(chap_nums) < 4 or chap_nums != list(range(len(chap_nums))):
            errors.append(f"{rel}: chapter numbers must be contiguous 0..K (K>=3), got {chap_nums}")
        if not has_appendix:
            errors.append(f"{rel}: missing `## 부록 A. ...`")
        for c in chap_nums:
            if c == 0:
                continue
            if chap_subs.get(c) != {"1", "2", "3", "4"}:
                errors.append(f"{rel}: chapter {c} missing subsections .1-.4 (got {sorted(chap_subs.get(c, set()))})")
            if not chap_exec.get(c):
                errors.append(f"{rel}: chapter {c} missing executable self-test code block in `### {c}.3`")
            if not chap_qna.get(c):
                errors.append(f"{rel}: chapter {c} missing `> **설계 검증 Q&A**` in `### {c}.4`")

    return blocks


def verify_code_blocks(
    all_blocks: list[tuple[str, str, int, str]], errors: list[str]
) -> tuple[dict[str, int], dict[str, int]]:
    counts: dict[str, int] = {}
    executed: dict[str, int] = {"ts": 0, "go": 0, "python": 0}
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)

        # Prepare Go module with lightweight offline stubs ONLY for legacy external imports in languages/go.md
        go_mod_dir = td_path / "gomod"
        go_mod_dir.mkdir()
        (go_mod_dir / "go.mod").write_text(
            "module verifynotes\n\ngo 1.26\n", encoding="utf-8"
        )

        # Prepare Rust offline stub crates ONLY for legacy languages/rust.md external imports
        rust_stub_dir = td_path / "rust_stubs"
        rust_stub_dir.mkdir()
        stub_crates = {
            "thiserror": "pub use core::fmt;\n",
            "anyhow": (
                "use std::fmt;\n"
                "#[derive(Debug)]\npub struct Error(String);\n"
                "impl fmt::Display for Error { fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, \"{}\", self.0) } }\n"
                "impl<E: std::error::Error + Send + Sync + 'static> From<E> for Error { fn from(e: E) -> Self { Self(e.to_string()) } }\n"
                "pub type Result<T> = std::result::Result<T, Error>;\n"
                "pub trait Context<T> { fn context<C: fmt::Display>(self, c: C) -> Result<T>; fn with_context<C: fmt::Display, F: FnOnce() -> C>(self, f: F) -> Result<T>; }\n"
                "impl<T, E: std::error::Error + Send + Sync + 'static> Context<T> for std::result::Result<T, E> {\n"
                "  fn context<C: fmt::Display>(self, c: C) -> Result<T> { self.map_err(|_| Error(c.to_string())) }\n"
                "  fn with_context<C: fmt::Display, F: FnOnce() -> C>(self, f: F) -> Result<T> { self.map_err(|_| Error(f().to_string())) }\n"
                "}\n"
            ),
            "subtle": (
                "#[derive(Clone, Copy)]\npub struct Choice(u8);\n"
                "impl Choice { pub fn unwrap_u8(self) -> u8 { self.0 } }\n"
                "impl From<u8> for Choice { fn from(v: u8) -> Self { Self(v & 1) } }\n"
                "impl From<Choice> for bool { fn from(c: Choice) -> bool { c.0 == 1 } }\n"
                "pub trait ConstantTimeEq { fn ct_eq(&self, other: &Self) -> Choice; }\n"
                "impl ConstantTimeEq for [u8] { fn ct_eq(&self, o: &Self) -> Choice { Choice(u8::from(self == o)) } }\n"
                "impl<const N: usize> ConstantTimeEq for [u8; N] { fn ct_eq(&self, o: &Self) -> Choice { self.as_slice().ct_eq(o.as_slice()) } }\n"
                "pub trait ConditionallySelectable: Copy { fn conditional_select(a: &Self, b: &Self, choice: Choice) -> Self; }\n"
                "impl ConditionallySelectable for u8 { fn conditional_select(a: &Self, b: &Self, c: Choice) -> Self { if c.0 == 1 { *b } else { *a } } }\n"
                "impl ConditionallySelectable for u32 { fn conditional_select(a: &Self, b: &Self, c: Choice) -> Self { if c.0 == 1 { *b } else { *a } } }\n"
                "impl ConditionallySelectable for u64 { fn conditional_select(a: &Self, b: &Self, c: Choice) -> Self { if c.0 == 1 { *b } else { *a } } }\n"
            ),
            "zeroize": (
                "pub trait Zeroize { fn zeroize(&mut self); }\n"
                "impl Zeroize for [u8] { fn zeroize(&mut self) { for b in self.iter_mut() { unsafe { std::ptr::write_volatile(b, 0); } } } }\n"
                "impl<const N: usize> Zeroize for [u8; N] { fn zeroize(&mut self) { self.as_mut_slice().zeroize(); } }\n"
                "impl Zeroize for Vec<u8> { fn zeroize(&mut self) { self.as_mut_slice().zeroize(); } }\n"
                "impl Zeroize for String { fn zeroize(&mut self) { unsafe { self.as_bytes_mut().zeroize(); } self.clear(); } }\n"
                "pub struct Zeroizing<T>(pub T);\n"
                "impl<T> Zeroizing<T> { pub fn new(v: T) -> Self { Self(v) } }\n"
                "impl<T> std::ops::Deref for Zeroizing<T> { type Target = T; fn deref(&self) -> &T { &self.0 } }\n"
            ),
        }
        rust_extern_flags: list[str] = []
        for cname, csrc in stub_crates.items():
            rs_p = rust_stub_dir / f"{cname}.rs"
            rs_p.write_text(csrc, encoding="utf-8")
            subprocess.run(
                [RUSTC, "--edition=2021", "--crate-type=lib", "--crate-name", cname, "--out-dir", str(rust_stub_dir), str(rs_p)],
                check=True,
                capture_output=True,
            )
            rust_extern_flags.extend(["--extern", f"{cname}={rust_stub_dir}/lib{cname}.rlib"])

        for idx, (rel, lang, line_no, code) in enumerate(all_blocks):
            counts[lang] = counts.get(lang, 0) + 1

            if lang in {"python", "py"}:
                try:
                    ast.parse(code)
                except SyntaxError as exc:
                    errors.append(f"{rel}:{line_no} [python]: {exc}")
                else:
                    if (
                        rel in {"cs/systems/06-ai-systems.md", "cs/algorithms.md"} or rel.startswith("projects/")
                    ) and "if __name__" in code:
                        p = td_path / f"b_{idx}.py"
                        p.write_text(code, encoding="utf-8")
                        res = subprocess.run(["python3", str(p)], capture_output=True, text=True, timeout=15)
                        if res.returncode != 0:
                            err_tail = res.stderr.strip().splitlines()[-1] if res.stderr.strip() else f"exit {res.returncode}"
                            errors.append(f"{rel}:{line_no} [python-exec]: {err_tail}")
                        else:
                            executed["python"] += 1

            elif lang == "c":
                p = td_path / f"b_{idx}.c"
                p.write_text(code, encoding="utf-8")
                res = subprocess.run(
                    [CLANG, "-std=c17", "-isysroot", SDK, f"-I{STUBS_DIR}", "-fsyntax-only", str(p)],
                    capture_output=True,
                    text=True,
                )
                if res.returncode != 0:
                    errors.append(f"{rel}:{line_no} [c]: {res.stderr.strip().splitlines()[0]}")

            elif lang in {"cpp", "c++"}:
                p = td_path / f"b_{idx}.cpp"
                p.write_text(code, encoding="utf-8")
                res = subprocess.run(
                    [CLANGXX, "-std=c++20", "-isysroot", SDK, f"-I{STUBS_DIR}", "-fsyntax-only", str(p)],
                    capture_output=True,
                    text=True,
                )
                if res.returncode != 0:
                    errors.append(f"{rel}:{line_no} [cpp]: {res.stderr.strip().splitlines()[0]}")

            elif lang == "go":
                if rel.startswith("projects/"):
                    if re.search(r"(?m)^func\s+main\s*\(", code):
                        pkg = f"gorun{idx}"
                        pd = go_mod_dir / pkg
                        pd.mkdir()
                        src = re.sub(r"(?m)^package\s+\w+", "package main", code, count=1)
                        if not re.search(r"(?m)^package\s+", src):
                            src = "package main\n" + src
                        (pd / "main.go").write_text(src, encoding="utf-8")
                        res_vet = subprocess.run(
                            [GO_BIN, "vet", f"./{pkg}"],
                            cwd=str(go_mod_dir),
                            capture_output=True,
                            text=True,
                        )
                        if res_vet.returncode != 0:
                            errors.append(f"{rel}:{line_no} [go-vet]: {res_vet.stderr.strip().splitlines()[0]}")
                        else:
                            res_run = subprocess.run(
                                [GO_BIN, "run", f"./{pkg}"],
                                cwd=str(go_mod_dir),
                                capture_output=True,
                                text=True,
                                timeout=15,
                            )
                            if res_run.returncode != 0:
                                err_lines = (res_run.stderr or res_run.stdout).strip().splitlines()
                                errors.append(f"{rel}:{line_no} [go-run]: {err_lines[-1] if err_lines else res_run.returncode}")
                            else:
                                executed["go"] += 1
                    else:
                        p = td_path / f"b_{idx}.go"
                        src = code if re.search(r"(?m)^package\s+", code) else f"package excerpt\n{code}"
                        p.write_text(src, encoding="utf-8")
                        res_fmt = subprocess.run([GOFMT_BIN, "-e", str(p)], capture_output=True, text=True)
                        if res_fmt.returncode != 0:
                            errors.append(f"{rel}:{line_no} [go-fmt]: {res_fmt.stderr.strip().splitlines()[0]}")
                    continue
                # Only allow external Go modules in legacy languages/go.md if present; cs/systems must be pure stdlib
                is_legacy_ext = (rel == "languages/go.md") and any(
                    ext in code for ext in ("golang.org/x/sync/", "github.com/jackc/pgx", "google.golang.org/grpc")
                )
                if is_legacy_ext:
                    continue
                pkg = f"pkg{idx}"
                pd = go_mod_dir / pkg
                pd.mkdir()
                src = re.sub(r"(?m)^package\s+\w+", f"package {pkg}", code, count=1)
                if not re.search(r"(?m)^package\s+", src):
                    src = f"package {pkg}\n" + src
                (pd / "main.go").write_text(src, encoding="utf-8")
                res = subprocess.run(
                    [GO_BIN, "vet", f"./{pkg}"],
                    cwd=str(go_mod_dir),
                    capture_output=True,
                    text=True,
                )
                if res.returncode != 0:
                    errors.append(f"{rel}:{line_no} [go]: {res.stderr.strip().splitlines()[0]}")

            elif lang in {"rust", "rs"}:
                is_legacy_ext = (rel == "languages/rust.md") and any(
                    ext in code for ext in ("tokio::", "serde::", "derive(Deserialize", "derive(Serialize", "derive(thiserror")
                )
                if is_legacy_ext:
                    continue
                p = td_path / f"b_{idx}.rs"
                p.write_text(code, encoding="utf-8")
                cmd = [RUSTC, "--edition=2021", "--crate-type=lib", "--out-dir", str(td_path)]
                if rel == "languages/rust.md":
                    cmd.extend(rust_extern_flags)
                cmd.append(str(p))
                res = subprocess.run(cmd, capture_output=True, text=True)
                if res.returncode != 0:
                    err_line = next((l for l in res.stderr.splitlines() if "error[" in l or l.startswith("error:")), res.stderr.splitlines()[0])
                    errors.append(f"{rel}:{line_no} [rust]: {err_line}")

            elif lang in {"ts", "typescript", "js", "javascript"}:
                is_ts = lang in {"ts", "typescript"}

                def strip_decorators(src: str) -> str:
                    out_chars: list[str] = []
                    i, n = 0, len(src)
                    in_s = False
                    in_lc = False
                    in_bc = False
                    q = ""
                    while i < n:
                        ch = src[i]
                        nxt = src[i + 1] if i + 1 < n else ""
                        if in_lc:
                            out_chars.append(ch)
                            if ch == "\n":
                                in_lc = False
                            i += 1
                            continue
                        if in_bc:
                            out_chars.append(ch)
                            if ch == "*" and nxt == "/":
                                out_chars.append(nxt)
                                in_bc = False
                                i += 2
                            else:
                                i += 1
                            continue
                        if in_s:
                            out_chars.append(ch)
                            if ch == "\\" and i + 1 < n:
                                out_chars.append(nxt)
                                i += 2
                                continue
                            if ch == q:
                                in_s = False
                            i += 1
                            continue
                        if ch in {"'", '"', "`"}:
                            in_s = True
                            q = ch
                            out_chars.append(ch)
                            i += 1
                            continue
                        if ch == "/" and nxt == "/":
                            in_lc = True
                            out_chars.extend(["/", "/"])
                            i += 2
                            continue
                        if ch == "/" and nxt == "*":
                            in_bc = True
                            out_chars.extend(["/", "*"])
                            i += 2
                            continue
                        if ch == "@" and (i == 0 or src[i - 1] in " \t\n\r(,"):
                            j = i + 1
                            while j < n and (src[j].isalnum() or src[j] in "_$."):
                                j += 1
                            if j > i + 1:
                                while j < n and src[j] in " \t":
                                    j += 1
                                if j < n and src[j] == "(":
                                    depth = 1
                                    j += 1
                                    ds = False
                                    dq = ""
                                    while j < n and depth > 0:
                                        c2 = src[j]
                                        if ds:
                                            if c2 == "\\" and j + 1 < n:
                                                j += 2
                                                continue
                                            if c2 == dq:
                                                ds = False
                                        else:
                                            if c2 in {"'", '"', "`"}:
                                                ds = True
                                                dq = c2
                                            elif c2 == "(":
                                                depth += 1
                                            elif c2 == ")":
                                                depth -= 1
                                        j += 1
                                i = j
                                continue
                        out_chars.append(ch)
                        i += 1
                    return "".join(out_chars)

                def check_ts_candidate(src_text: str) -> tuple[bool, str]:
                    p = td_path / f"b_{idx}_chk.ts"
                    p.write_text(src_text, encoding="utf-8")
                    js_cmd = (
                        "const fs=require('fs'), vm=require('vm'), cp=require('child_process'), m=require('module');"
                        f"const src=fs.readFileSync({json.dumps(str(p))},'utf8');"
                        + ("const js=m.stripTypeScriptTypes(src,{mode:'transform'});" if is_ts else "const js=src;")
                        + "try{new vm.Script(js);}catch(e){"
                        "const r=cp.spawnSync('node',['--input-type=module','--check'],{input:js,encoding:'utf8'});"
                        "if(r.status!==0){console.error(r.stderr||e.message);process.exit(1);}}"
                    )
                    res = subprocess.run([NODE_BIN, "-e", js_cmd], capture_output=True, text=True)
                    if res.returncode == 0:
                        return True, ""
                    err_lines = [l for l in (res.stderr + "\n" + res.stdout).splitlines() if l.strip() and not l.startswith("Node.js v")]
                    msg = next((l for l in err_lines if "SyntaxError" in l or "Error" in l), err_lines[-1] if err_lines else "syntax error")
                    return False, msg

                # Split multi-file or multi-variant tutorial blocks
                chunks = re.split(r"(?m)^//\s*(?:---\s+.*?\s+---|[①②③]\s.*|서비스:\s*)$", code)
                expanded_chunks: list[str] = []
                for ch in chunks:
                    sub = re.split(r"(?m)(?=^//\s*(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+\.(?:ts|js|mjs)\b)", ch)
                    expanded_chunks.extend([s for s in sub if s.strip()])

                for chunk in expanded_chunks:
                    cleaned = strip_decorators(chunk)
                    ok, msg = check_ts_candidate(cleaned)
                    if not ok:
                        # Retry excerpt wrappers for method/body/partial-class snippets
                        candidates = [
                            f"class _Snippet {{\n{cleaned}\n}}",
                            f"async function _snippet() {{\n{cleaned}\n}}",
                            f"{cleaned}\n}}",
                            f"class _Cont {{\n{cleaned}",
                            f"class _Cont {{\n{cleaned}\n}}",
                        ]
                        for cand in candidates:
                            ok2, _ = check_ts_candidate(cand)
                            if ok2:
                                ok = True
                                break
                    if not ok:
                        errors.append(f"{rel}:{line_no} [{lang}]: {msg}")

                if rel.startswith("projects/") and is_ts and re.search(r"""['"]node:assert(?:/strict)?['"]""", code):
                    p_run = td_path / f"run_{idx}.mts"
                    p_run.write_text(code, encoding="utf-8")
                    res_run = subprocess.run([NODE_BIN, str(p_run)], capture_output=True, text=True, timeout=15)
                    if res_run.returncode != 0:
                        err_lines = (res_run.stderr or res_run.stdout).strip().splitlines()
                        msg_run = next((l for l in err_lines if "Error" in l), err_lines[-1] if err_lines else f"exit {res_run.returncode}")
                        errors.append(f"{rel}:{line_no} [ts-exec]: {msg_run}")
                    else:
                        executed["ts"] += 1

            elif lang == "r":
                p = td_path / f"b_{idx}.R"
                p.write_text(code, encoding="utf-8")
                res = subprocess.run(
                    [RSCRIPT, "-e", f"parse(file={json.dumps(str(p))})"],
                    capture_output=True,
                    text=True,
                )
                if res.returncode != 0:
                    errors.append(f"{rel}:{line_no} [r]: {res.stderr.strip().splitlines()[0]}")

    return counts, executed


def check_lossless(errors: list[str], baseline_path: Path | None) -> None:
    if not baseline_path:
        return
    try:
        if not baseline_path.exists():
            return
        baselines = json.loads(baseline_path.read_text(encoding="utf-8"))
    except OSError:
        return
    for rel, info in baselines.items():
        if rel in {"cs/systems.md", "README.md"}:
            continue
        p = ROOT / rel
        if not p.exists():
            errors.append(f"{rel}: expected file missing")
            continue
        cur_chars = len(p.read_text(encoding="utf-8"))
        ratio = cur_chars / info["chars"]
        if ratio < 0.92:
            errors.append(f"{rel}: lossless ratio {ratio:.2%} < 92% ({cur_chars}/{info['chars']})")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify notes markdown structure, links, and code blocks.")
    parser.add_argument("--baseline", type=Path, default=None, help="Optional baseline_counts.json for lossless ratio verification.")
    args = parser.parse_args()

    errors: list[str] = []
    md_files = iter_md_files()
    all_anchors: dict[str, set[str]] = {}
    for p in md_files:
        rel = str(p.relative_to(ROOT))
        all_anchors[rel] = extract_anchors_and_slugs(p)

    all_blocks: list[tuple[str, str, int, str]] = []
    for p in md_files:
        rel = str(p.relative_to(ROOT))
        blocks = check_markdown_file(p, rel, errors, all_anchors)
        for lang, line_no, code in blocks:
            all_blocks.append((rel, lang, line_no, code))

    check_lossless(errors, args.baseline)
    counts, executed = verify_code_blocks(all_blocks, errors)

    print(f"Checked {len(md_files)} markdown files, {sum(counts.values())} code blocks: {counts} (executed self-tests: {executed})")
    if errors:
        print(f"\nFAILED with {len(errors)} error(s):")
        for e in errors[:80]:
            print("  -", e)
        if len(errors) > 80:
            print(f"  ... and {len(errors) - 80} more")
        return 1

    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
