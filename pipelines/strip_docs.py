"""Deterministic Documentation Stripper reproducing Code-QA-Bench Section 3.2.

Creates a `code-only` mirror of a repository snapshot by deterministically removing:
  1. Docstrings (Python AST: first string statement of module / class / function body;
     inserts `pass` when stripping empties a body);
  2. Comments (Python `tokenize`: full-line and inline `#` comments);
  3. Documentation files & VCS dirs (`docs/`, `doc/`, `.git/`, `README*`, `*.md`, `*.rst`,
     `CHANGELOG*`, `CONTRIBUTING*`).
Retains all executable code, identifiers, imports, type annotations, and regular string literals.
"""
from __future__ import annotations

import argparse
import ast
import io
import os
import shutil
import tokenize
from pathlib import Path

DOC_DIRS = {"docs", "doc", ".git"}
DOC_EXACT_PREFIXES = ("readme", "changelog", "contributing")
DOC_EXTS = {".md", ".rst"}


def _collect_docstring_spans(source: str) -> list[tuple[int, int, bool]]:
    """Return list of (start_line, end_line, needs_pass) 1-indexed inclusive."""
    tree = ast.parse(source)
    spans: list[tuple[int, int, bool]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if not node.body:
                continue
            first = node.body[0]
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
            ):
                needs_pass = (not isinstance(node, ast.Module)) and (len(node.body) == 1)
                spans.append((first.lineno, first.end_lineno or first.lineno, needs_pass))
    return spans


def strip_python_source(source: str) -> str:
    lines = source.splitlines(keepends=True)
    if not lines:
        return source
    try:
        doc_spans = _collect_docstring_spans(source)
    except SyntaxError:
        return source

    # 1. Remove docstrings via AST line spans
    remove_lines: set[int] = set()
    pass_lines: dict[int, str] = {}
    for start, end, needs_pass in doc_spans:
        for ln in range(start, end + 1):
            remove_lines.add(ln)
        if needs_pass:
            orig = lines[start - 1]
            indent = orig[: len(orig) - len(orig.lstrip(" \t"))]
            pass_lines[start] = f"{indent}pass\n"

    after_doc: list[str] = []
    for idx, line in enumerate(lines, start=1):
        if idx in pass_lines:
            after_doc.append(pass_lines[idx])
        elif idx not in remove_lines:
            after_doc.append(line)
    stage1 = "".join(after_doc)

    # 2. Remove comments via tokenize
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(stage1).readline))
    except (tokenize.TokenError, IndentationError):
        return stage1

    out_lines = stage1.splitlines(keepends=True)
    comment_cuts: dict[int, int] = {}
    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            ln, col = tok.start
            if ln not in comment_cuts or col < comment_cuts[ln]:
                comment_cuts[ln] = col

    final_lines: list[str] = []
    for idx, line in enumerate(out_lines, start=1):
        if idx in comment_cuts:
            prefix = line[: comment_cuts[idx]]
            if prefix.strip() == "":
                # Full-line comment -> drop whole line
                continue
            eol = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
            final_lines.append(prefix.rstrip(" \t") + eol)
        else:
            final_lines.append(line)
    return "".join(final_lines)


def is_doc_file(path: Path) -> bool:
    low = path.name.lower()
    if path.suffix.lower() in DOC_EXTS:
        return True
    if any(low.startswith(pref) for pref in DOC_EXACT_PREFIXES):
        return True
    return False


def strip_repo(src_dir: Path, dst_dir: Path) -> dict[str, int]:
    if dst_dir.exists():
        shutil.rmtree(dst_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    stats = {"py_stripped": 0, "copied_other": 0, "docs_removed": 0, "dirs_skipped": 0}

    for root, dirs, files in os.walk(src_dir):
        rel_root = Path(root).relative_to(src_dir)
        kept_dirs = []
        for d in dirs:
            if d.lower() in DOC_DIRS:
                stats["dirs_skipped"] += 1
            else:
                kept_dirs.append(d)
        dirs[:] = kept_dirs

        target_root = dst_dir / rel_root
        target_root.mkdir(parents=True, exist_ok=True)
        for fn in files:
            sp = Path(root) / fn
            if is_doc_file(sp):
                stats["docs_removed"] += 1
                continue
            dp = target_root / fn
            if sp.suffix.lower() == ".py":
                try:
                    raw = sp.read_text(encoding="utf-8")
                    dp.write_text(strip_python_source(raw), encoding="utf-8")
                    stats["py_stripped"] += 1
                except Exception:
                    shutil.copy2(sp, dp)
                    stats["copied_other"] += 1
            else:
                shutil.copy2(sp, dp)
                stats["copied_other"] += 1
    return stats


def main() -> None:
    import os  # local binding for os.walk
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", required=True)
    args = ap.parse_args()
    stats = strip_repo(Path(args.src), Path(args.dst))
    print(f"[OK] Stripped {args.src} -> {args.dst}: {stats}")


if __name__ == "__main__":
    import os
    main()
