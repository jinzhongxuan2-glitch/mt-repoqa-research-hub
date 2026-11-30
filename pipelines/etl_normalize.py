"""Unified Canonical ETL Normalizer for RepoQA & Multi-Turn SE Benchmarks.

Normalizes heterogeneous raw benchmark files into a single Canonical JSONL schema
aligned with the advisor's 4-dimension framework:
  - Question taxonomy & granularity (<问题有哪些>)
  - Multi-turn & inter-question relations (<问题关联>: add/modify/switch/cite/sub-step)
  - Raw data source & evidence grounding (<数据源是什么>)
  - Temporal recency (<时间: 新近一年>) & language diversity (<语言>)

Works both locally (on E:\\tmp\\repoqa_stage) and in Google Colab (/content/work)
using Python 3.12 standard library (optional Parquet export if pyarrow is installed).
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import re
import sys
import tomllib
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

csv.field_size_limit(min(sys.maxsize, 2**30))


class _HTMLStripper(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def get_text(self) -> str:
        return re.sub(r"\s+", " ", html.unescape("".join(self.parts))).strip()


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    s = _HTMLStripper()
    try:
        s.feed(raw)
        return s.get_text()
    except Exception:
        return re.sub(r"<[^>]+>", " ", raw).strip()


def infer_l1_wh(question: str) -> str:
    q = (question or "").strip().lower()
    for word, tag in [
        ("how ", "How"), ("why ", "Why"), ("where ", "Where"), ("what ", "What"),
        ("which ", "What"), ("when ", "When"), ("can ", "How"), ("does ", "What"), ("is ", "What"),
    ]:
        if q.startswith(word):
            return tag
    for word, tag in [("how ", "How"), ("why ", "Why"), ("where ", "Where"), ("what ", "What")]:
        if word in q[:120]:
            return tag
    return "Other"


def extract_code_refs(text: str) -> list[dict[str, Any]]:
    """Extract backticked file paths and optional line spans from SWE-QA / answers."""
    if not text:
        return []
    spans: list[dict[str, Any]] = []
    # Pattern like `src/flask/json/provider.py` (lines 144-148) or path/to/file.py:123
    pat = re.compile(
        r"`([A-Za-z0-9_./\\-]+\.(?:py|js|ts|tsx|java|go|rs|cpp|cc|c|h|hpp|rb|php|cs|swift|lua|sh))`"
        r"(?:\s*\(lines?\s*(\d+)(?:\s*[-–]\s*(\d+))?\))?"
    )
    seen = set()
    for m in pat.finditer(text):
        fp = m.group(1)
        l1 = int(m.group(2)) if m.group(2) else None
        l2 = int(m.group(3)) if m.group(3) else l1
        key = (fp, l1, l2)
        if key in seen:
            continue
        seen.add(key)
        spans.append({"file": fp, "lines": [l1, l2] if l1 is not None else None})
    return spans[:30]


def parse_repoprobe_checklist(raw: str) -> list[dict[str, Any]]:
    if not raw:
        return []
    items: list[dict[str, Any]] = []
    for m in re.finditer(r"\((\d+)\s*points?\)\s*([^\r\n]+)", raw, re.I):
        items.append({"weight": int(m.group(1)), "point": m.group(2).strip()})
    return items


def classify_followup_intent(text: str) -> str:
    """Lightweight transparent heuristic for user follow-up intent transitions."""
    t = (text or "").lower()
    if any(k in t for k in ["instead", "change to", "actually", "never mind", "switch to", "different ", "rather than", "another question", "unrelated"]):
        return "switch_or_modify"
    if any(k in t for k in ["also ", "additionally", "what about", "one more", "in addition", "furthermore", "can we also"]):
        return "add_constraint"
    if any(k in t for k in ["still fail", "error", "traceback", "exception", "doesn't work", "didn't work", "bug", "crash", "not working"]):
        return "error_feedback"
    if any(k in t for k in ["update", "modify", "adjust", "replace", "change ", "override", "fix "]):
        return "modify_condition"
    if "?" in t:
        return "clarify_follow_up"
    return "continue_context"


def recency_bucket(date_str: str | None) -> str:
    if not date_str or len(date_str) < 4:
        return "unknown"
    try:
        yr = int(date_str[:4])
    except ValueError:
        return "unknown"
    if yr >= 2025:
        return "2025_2026_recent"
    if yr == 2024:
        return "2024"
    if yr >= 2022:
        return "2022_2023"
    return "pre_2022"


def load_repoprobe(gh_root: Path) -> list[dict[str, Any]]:
    base = gh_root / "RepoProbe"
    if not base.exists():
        return []
    repos_info_path = base / "repos_info.json"
    info_map: dict[str, dict[str, Any]] = {}
    if repos_info_path.exists():
        for entry in json.loads(repos_info_path.read_text(encoding="utf-8")):
            short = (entry.get("name") or "").split("/")[-1].lower()
            info_map[short] = entry

    records: list[dict[str, Any]] = []
    for csv_path in sorted((base / "dataset").glob("*.csv")):
        with csv_path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                short = (row.get("repo_name") or csv_path.stem).strip()
                meta = info_map.get(short.lower(), {})
                full_name = meta.get("name") or short
                sha = ((meta.get("snapshot") or {}).get("git") or {}).get("head")
                created = (meta.get("created_at") or "")[:10]
                lang = meta.get("primary_language") or "Unknown"
                q = (row.get("question") or "").strip()
                a = (row.get("answer") or "").strip()
                ck = parse_repoprobe_checklist(row.get("checklist") or "")
                records.append({
                    "sample_id": f"repoprobe::{row.get('question_id') or len(records)}",
                    "source_benchmark": "RepoProbe",
                    "source_origin": "github_discussions",
                    "repo_full_name": full_name,
                    "repo_language": lang,
                    "repo_created_at": created or None,
                    "commit_sha": sha,
                    "event_date": created or None,
                    "recency_bucket": recency_bucket(created),
                    "is_multi_turn": False,
                    "num_turns": 1,
                    "task_family": "QA",
                    "question_taxonomy": {
                        "l1": infer_l1_wh(q),
                        "l2": (row.get("taxonomy") or "").strip(),
                        "difficulty": (row.get("difficulty") or "").strip(),
                        "granularity": "architecture_or_cross_file",
                    },
                    "turns": [{
                        "turn_id": 1,
                        "role": "user",
                        "query": q,
                        "intent_op": "init",
                        "gold_answer": a,
                        "evidence_spans": extract_code_refs(a),
                        "checklist_atoms": ck,
                    }],
                    "inter_question_links": {},
                    "eval_medium": "atomic_weighted_checklist_10pt",
                })
    return records


def load_swe_qa(gh_root: Path) -> list[dict[str, Any]]:
    base = gh_root / "SWE-QA-Bench"
    if not base.exists():
        return []
    commit_map: dict[str, tuple[str, str]] = {}
    rc_path = base / "repo_commit.txt"
    if rc_path.exists():
        for line in rc_path.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.strip().split()
            if len(parts) >= 2:
                url, sha = parts[0], parts[1]
                slug = "/".join(url.rstrip("/").split("/")[-2:])
                short = slug.split("/")[-1].lower()
                commit_map[short] = (slug, sha)

    v2_repos = {"conan", "reflex", "streamlink"}
    records: list[dict[str, Any]] = []
    for jp in sorted((base / "Benchmark").glob("*.jsonl")):
        short = jp.stem.lower()
        full_name, sha = commit_map.get(short, (jp.stem, None))
        with jp.open("r", encoding="utf-8", errors="replace") as f:
            for idx, line in enumerate(f):
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                q = (obj.get("question") or "").strip()
                a = (obj.get("answer") or "").strip()
                ev = extract_code_refs(a)
                records.append({
                    "sample_id": f"swe_qa::{jp.stem}::{idx}",
                    "source_benchmark": "SWE-QA",
                    "source_origin": "github_issues_seed_plus_ast_synthesis",
                    "repo_full_name": full_name,
                    "repo_language": "Python",
                    "repo_created_at": None,
                    "commit_sha": sha,
                    "event_date": None,
                    "recency_bucket": "swe_bench_live_v2" if short in v2_repos else "swe_bench_v1_static",
                    "is_multi_turn": False,
                    "num_turns": 1,
                    "task_family": "QA",
                    "question_taxonomy": {
                        "l1": infer_l1_wh(q),
                        "l2": obj.get("category") or "unlabeled_in_jsonl",
                        "granularity": "cross_file_multi_hop" if len({e["file"] for e in ev}) > 1 else "file_or_function",
                    },
                    "turns": [{
                        "turn_id": 1,
                        "role": "user",
                        "query": q,
                        "intent_op": "init",
                        "gold_answer": a,
                        "evidence_spans": ev,
                        "checklist_atoms": [],
                    }],
                    "inter_question_links": {},
                    "eval_medium": "llm_judge_5dim_100pt",
                })
    return records


def load_stackrepoqa(gh_root: Path) -> list[dict[str, Any]]:
    csv_path = gh_root / "StackRepoQA" / "data" / "questions.csv"
    if not csv_path.exists():
        return []
    records: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.reader(f)
        raw_headers = next(reader, [])
        # Deduplicate duplicate casing column (`SO Question ID` vs `SO Question Id`)
        seen_lower: dict[str, int] = {}
        headers: list[str] = []
        for h in raw_headers:
            hl = h.strip().lower()
            if hl in seen_lower:
                headers.append(f"{h.strip()}__dup")
            else:
                seen_lower[hl] = len(headers)
                headers.append(h.strip())

        for idx, vals in enumerate(reader):
            row = dict(zip(headers, vals))
            rel_flag = (row.get("Question Related?") or "").strip().lower()
            q_id = row.get("SO Question ID") or row.get("SO Question Id") or str(idx)
            title = (row.get("SO Title") or "").strip()
            body = strip_html(row.get("SO Question Body") or "")
            ans = strip_html(row.get("SO Accepted Answer Body") or "")
            q_date = (row.get("SO Question Date") or "")[:10]
            r_created = (row.get("Repo Created At") or "")[:10]
            full_name = (row.get("Repo Full Name") or row.get("Repo Name") or "").strip()
            lang = (row.get("Repo Language") or "Java").strip() or "Java"
            q_full = f"{title}\n{body}".strip()
            records.append({
                "sample_id": f"stackrepoqa::{q_id}::{idx}",
                "source_benchmark": "StackRepoQA",
                "source_origin": "stackoverflow_mapped_to_github",
                "repo_full_name": full_name,
                "repo_language": lang,
                "repo_created_at": r_created or None,
                "commit_sha": None,  # Not pinned in source CSV; must be resolved via SO Question Date
                "event_date": q_date or None,
                "recency_bucket": recency_bucket(q_date),
                "is_multi_turn": False,
                "num_turns": 1,
                "task_family": "QA",
                "is_related": rel_flag in ("yes", "true", "1", "related"),
                "question_taxonomy": {
                    "l1": infer_l1_wh(title or body),
                    "l2": (row.get("SO Tags") or "")[:120],
                    "granularity": "repo_or_api_usage",
                },
                "turns": [{
                    "turn_id": 1,
                    "role": "user",
                    "query": q_full,
                    "intent_op": "init",
                    "gold_answer": ans,
                    "evidence_spans": [],
                    "checklist_atoms": [],
                }],
                "inter_question_links": {"so_link": row.get("SO Link")},
                "eval_medium": "llm_judge_4dim_10pt_vs_so_accepted",
            })
    return records


EXT_TO_LANG = {
    ".py": "Python", ".go": "Go", ".js": "JavaScript", ".jsx": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".rs": "Rust", ".java": "Java",
    ".php": "PHP", ".rb": "Ruby", ".c": "C", ".h": "C",
    ".cpp": "C++", ".cc": "C++", ".cxx": "C++", ".hpp": "C++",
    ".cs": "C#", ".swift": "Swift", ".lua": "Lua", ".sh": "Shell",
}


def load_swe_explore(hf_root: Path) -> list[dict[str, Any]]:
    jp = hf_root / "SWE-Explore-Bench" / "bench.final.public.jsonl"
    if not jp.exists():
        return []
    records: list[dict[str, Any]] = []
    with jp.open("r", encoding="utf-8", errors="replace") as f:
        for idx, line in enumerate(f):
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            iid = obj.get("instance_id") or str(idx)
            repo = obj.get("repo") or ""
            if not repo and "__" in iid:
                repo = iid.rsplit("-", 1)[0].replace("__", "/", 1)
            gt = obj.get("ground_truth") or {}
            core_regions = gt.get("read_core_regions") or []
            core_files = gt.get("read_core_files") or []
            ev = []
            for c in core_regions:
                if isinstance(c, dict):
                    ev.append({
                        "file": c.get("path") or c.get("file"),
                        "lines": [c.get("start"), c.get("end")],
                    })
            if not ev and core_files:
                ev = [{"file": fp, "lines": None} for fp in core_files]

            lang = obj.get("language") or ""
            if not lang:
                ext_counts: dict[str, int] = {}
                for fp in core_files or [e["file"] for e in ev if e.get("file")]:
                    ext = Path(str(fp)).suffix.lower()
                    if ext in EXT_TO_LANG:
                        lg = EXT_TO_LANG[ext]
                        ext_counts[lg] = ext_counts.get(lg, 0) + 1
                lang = max(ext_counts, key=ext_counts.get) if ext_counts else "Unknown"

            meta = obj.get("meta") or {}
            records.append({
                "sample_id": f"swe_explore::{iid}",
                "source_benchmark": "SWE-Explore",
                "source_origin": f"swe_bench_{obj.get('dataset', 'unknown')}_plus_trajectories",
                "repo_full_name": repo,
                "repo_language": lang,
                "repo_created_at": None,
                "commit_sha": obj.get("base_commit"),
                "event_date": (obj.get("created_at") or "")[:10] or None,
                "recency_bucket": recency_bucket(obj.get("created_at")),
                "is_multi_turn": False,
                "num_turns": 1,
                "task_family": "Issue_Exploration",
                "question_taxonomy": {
                    "l1": "Where",
                    "l2": obj.get("dataset") or "line_localization",
                    "granularity": "line_and_region",
                },
                "turns": [{
                    "turn_id": 1,
                    "role": "user",
                    "query": (obj.get("problem_statement") or iid)[:4000],
                    "intent_op": "init",
                    "gold_answer": None,
                    "evidence_spans": ev[:50],
                    "checklist_atoms": [],
                }],
                "inter_question_links": {"num_trajectories": meta.get("num_trajectories")},
                "eval_medium": "line_ndcg500_recall_ctxeff",
            })
    return records


def load_swe_atlas_qa(gh_root: Path) -> list[dict[str, Any]]:
    qa_dir = gh_root / "SWE-Atlas" / "data" / "qa"
    if not qa_dir.exists():
        return []
    records: list[dict[str, Any]] = []
    for task_dir in sorted(p for p in qa_dir.iterdir() if p.is_dir()):
        toml_p = task_dir / "task.toml"
        inst_p = task_dir / "instruction.md"
        rubric_p = task_dir / "tests" / "rubrics.json"
        meta: dict[str, Any] = {}
        if toml_p.exists():
            try:
                meta = tomllib.loads(toml_p.read_text(encoding="utf-8", errors="replace")).get("metadata", {})
            except Exception:
                meta = {}
        inst = inst_p.read_text(encoding="utf-8", errors="replace") if inst_p.exists() else ""
        qm = re.search(r"<question>(.*?)</question>", inst, re.S)
        q_text = qm.group(1).strip() if qm else inst.strip()
        # Count explicit sub-questions (question marks) to measure multi-step decomposition potential
        sub_q_count = q_text.count("?")
        rubrics = []
        if rubric_p.exists():
            try:
                robj = json.loads(rubric_p.read_text(encoding="utf-8", errors="replace"))
                if isinstance(robj, list):
                    rubrics = robj
                elif isinstance(robj, dict):
                    rubrics = robj.get("rubrics") or robj.get("criteria") or [robj]
            except Exception:
                rubrics = []

        lang_raw = (meta.get("language") or "Unknown").lower()
        lang_norm = {
            "py": "Python", "python": "Python", "ts": "TypeScript", "typescript": "TypeScript",
            "js": "JavaScript", "javascript": "JavaScript", "go": "Go", "rust": "Rust",
            "rs": "Rust", "java": "Java", "cpp": "C++", "c++": "C++", "c": "C",
            "rb": "Ruby", "ruby": "Ruby", "php": "PHP", "cs": "C#",
        }.get(lang_raw, meta.get("language") or "Unknown")

        records.append({
            "sample_id": f"swe_atlas_qa::{task_dir.name}",
            "source_benchmark": "SWE-Atlas-QnA",
            "source_origin": "expert_authored_harbor_codebase_qa",
            "repo_full_name": meta.get("repository") or "Unknown",
            "repo_language": lang_norm,
            "repo_created_at": None,
            "commit_sha": meta.get("base_commit"),
            "event_date": None,
            "recency_bucket": "2025_2026_curated",
            "is_multi_turn": False,
            "num_turns": 1,
            "sub_question_count": sub_q_count,
            "task_family": "QA",
            "question_taxonomy": {
                "l1": infer_l1_wh(q_text),
                "l2": meta.get("category") or "Codebase QnA",
                "granularity": "multi_part_architecture",
            },
            "turns": [{
                "turn_id": 1,
                "role": "user",
                "query": q_text,
                "intent_op": "init",
                "gold_answer": None,
                "evidence_spans": [],
                "checklist_atoms": [{"point": str(r)[:200], "weight": 1} for r in rubrics[:20]],
            }],
            "inter_question_links": {"rubric_count": len(rubrics)},
            "eval_medium": "harbor_structured_rubric_verifier",
        })
    return records


CODEREPOQA_LANG_MAP = {
    "py-tree-sitter": "Python", "pymysql": "Python", "rich": "Python", "fastapi": "Python",
    "autogpt": "Python", "pillow": "Python", "aiohttp": "Python", "nltk": "Python",
    "plotly.py": "Python", "scipy": "Python", "numpy": "Python", "pandas": "Python",
    "transformers": "Python", "ansible": "Python", "pytorch": "Python", "core": "Python",
    "guava": "Java", "dubbo": "Java", "spring-framework": "Java",
    "nest": "TypeScript", "typeorm": "TypeScript", "angular": "TypeScript",
    "typescript": "TypeScript", "vscode": "TypeScript",
    "vue": "JavaScript", "react": "JavaScript", "node": "JavaScript",
    "terraform": "Go", "moby": "Go", "kubernetes": "Go",
}


def load_coderepoqa_zips(zip_dir: Path, max_per_zip: int = 2000) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Stream-parse CodeRepoQA zip archives into multi-turn Canonical records + full zip stats."""
    if not zip_dir.exists():
        return [], {}
    records: list[dict[str, Any]] = []
    full_stats = {
        "zips_scanned": 0,
        "total_raw_issues": 0,
        "multi_turn_ge2": 0,
        "has_cite_edge": 0,
        "has_cited_by_edge": 0,
        "has_fixed_by_edge": 0,
        "has_duplicate_edge": 0,
        "by_year": {},
        "by_language": {},
        "followup_intent_counts": {},
        "turn_counts_sample": [],
    }

    for zp in sorted(zip_dir.glob("*.zip")):
        repo_short = zp.stem
        lang = CODEREPOQA_LANG_MAP.get(repo_short.lower(), "Unknown")
        full_stats["zips_scanned"] += 1
        emitted_this_zip = 0

        with zipfile.ZipFile(zp, "r") as zf:
            members = [m for m in zf.namelist() if m.endswith((".json", ".jsonl")) and not m.startswith("__MACOSX")]
            for mname in members:
                if mname.endswith(".json"):
                    try:
                        parsed = json.loads(zf.read(mname).decode("utf-8", errors="replace"))
                    except Exception:
                        continue
                    items_iter = parsed if isinstance(parsed, list) else ([parsed] if isinstance(parsed, dict) else [])
                else:
                    raw_lines = zf.read(mname).decode("utf-8", errors="replace").splitlines()
                    items_iter = []
                    for ln in raw_lines:
                        ln = ln.strip()
                        if ln:
                            try:
                                items_iter.append(json.loads(ln))
                            except Exception:
                                continue

                for obj in items_iter:
                        if not isinstance(obj, dict):
                            continue
                        full_stats["total_raw_issues"] += 1
                        full_stats["by_language"][lang] = full_stats["by_language"].get(lang, 0) + 1
                        c_at = (obj.get("created_at") or "")[:10]
                        yr = c_at[:4] if len(c_at) >= 4 else "unknown"
                        full_stats["by_year"][yr] = full_stats["by_year"].get(yr, 0) + 1

                        comments = obj.get("comments_details") or []
                        num_turns = 1 + (len(comments) if isinstance(comments, list) else 0)
                        if num_turns >= 2:
                            full_stats["multi_turn_ge2"] += 1
                        if len(full_stats["turn_counts_sample"]) < 50000:
                            full_stats["turn_counts_sample"].append(num_turns)

                        cite = obj.get("cite") or []
                        cited_by = obj.get("cited_by") or []
                        fixed_by = obj.get("fixed_by") or []
                        dup = obj.get("duplicate") or []
                        if cite:
                            full_stats["has_cite_edge"] += 1
                        if cited_by:
                            full_stats["has_cited_by_edge"] += 1
                        if fixed_by:
                            full_stats["has_fixed_by_edge"] += 1
                        if dup:
                            full_stats["has_duplicate_edge"] += 1

                        # Classify follow-up author turns
                        orig_author = ((obj.get("user") or {}).get("login") if isinstance(obj.get("user"), dict) else None)
                        turns_list = [{
                            "turn_id": 1,
                            "role": f"user:{obj.get('author_association', 'AUTHOR')}",
                            "query": f"{obj.get('title', '')}\n{(obj.get('body') or '')[:1500]}".strip(),
                            "intent_op": "init",
                            "created_at": c_at or None,
                        }]
                        if isinstance(comments, list):
                            for ci, cm in enumerate(comments[:20], start=2):
                                if not isinstance(cm, dict):
                                    continue
                                assoc = cm.get("author_association") or "NONE"
                                login = ((cm.get("user") or {}).get("login") if isinstance(cm.get("user"), dict) else None)
                                cbody = (cm.get("body") or "")[:1200].strip()
                                is_op = (orig_author and login == orig_author) or assoc in ("NONE", "FIRST_TIME_CONTRIBUTOR")
                                intent = classify_followup_intent(cbody) if is_op else "maintainer_or_peer_reply"
                                if is_op:
                                    full_stats["followup_intent_counts"][intent] = (
                                        full_stats["followup_intent_counts"].get(intent, 0) + 1
                                    )
                                turns_list.append({
                                    "turn_id": ci,
                                    "role": f"{'user' if is_op else 'responder'}:{assoc}",
                                    "query": cbody,
                                    "intent_op": intent,
                                    "created_at": (cm.get("created_at") or "")[:10] or None,
                                })

                        if emitted_this_zip < max_per_zip:
                            emitted_this_zip += 1
                            repo_url = obj.get("repository_url") or ""
                            repo_full = "/".join(repo_url.rstrip("/").split("/")[-2:]) if "/" in repo_url else repo_short
                            records.append({
                                "sample_id": f"coderepoqa::{repo_short}::{obj.get('number') or obj.get('id') or emitted_this_zip}",
                                "source_benchmark": "CodeRepoQA",
                                "source_origin": "github_issues_multiturn",
                                "repo_full_name": repo_full,
                                "repo_language": lang,
                                "repo_created_at": None,
                                "commit_sha": None,
                                "event_date": c_at or None,
                                "recency_bucket": recency_bucket(c_at),
                                "is_multi_turn": num_turns >= 2,
                                "num_turns": num_turns,
                                "task_family": "Issue_QA_MultiTurn",
                                "question_taxonomy": {
                                    "l1": infer_l1_wh(obj.get("title") or ""),
                                    "l2": ",".join(
                                        lb.get("name", "") for lb in (obj.get("labels") or []) if isinstance(lb, dict)
                                    )[:120],
                                    "granularity": "issue_dialogue",
                                },
                                "turns": turns_list,
                                "inter_question_links": {
                                    "cite_count": len(cite) if isinstance(cite, list) else (1 if cite else 0),
                                    "cited_by_count": len(cited_by) if isinstance(cited_by, list) else (1 if cited_by else 0),
                                    "fixed_by_count": len(fixed_by) if isinstance(fixed_by, list) else (1 if fixed_by else 0),
                                    "duplicate_count": len(dup) if isinstance(dup, list) else (1 if dup else 0),
                                },
                                "eval_medium": "lexical_bleu_rouge_last_maintainer_reply",
                            })
    return records, full_stats


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage-dir", default=r"E:\tmp\repoqa_stage")
    ap.add_argument("--out-dir", default=r"E:\tmp\repoqa_stage\processed\canonical")
    ap.add_argument("--coderepoqa-max-per-zip", type=int, default=1000)
    args = ap.parse_args()

    stage = Path(args.stage_dir)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    gh_root = stage / "github_repos"
    hf_root = stage / "hf_parquet"
    cr_dir = stage / "coderepoqa_pilot"

    single_all: list[dict[str, Any]] = []
    counts: dict[str, int] = {}

    for name, loader, root in [
        ("repoprobe", load_repoprobe, gh_root),
        ("swe_qa", load_swe_qa, gh_root),
        ("stackrepoqa", load_stackrepoqa, gh_root),
        ("swe_explore", load_swe_explore, hf_root),
        ("swe_atlas_qa", load_swe_atlas_qa, gh_root),
    ]:
        rows = loader(root)
        counts[name] = len(rows)
        write_jsonl(out / f"{name}.canonical.jsonl", rows)
        single_all.extend(rows)
        print(f"[OK] {name}: {len(rows)} canonical records", flush=True)

    write_jsonl(out / "all_single_turn.canonical.jsonl", single_all)

    cr_rows, cr_stats = load_coderepoqa_zips(cr_dir, max_per_zip=args.coderepoqa_max_per_zip)
    counts["coderepoqa_sampled"] = len(cr_rows)
    write_jsonl(out / "coderepoqa_multiturn_sample.canonical.jsonl", cr_rows)
    (out / "coderepoqa_scan_stats.json").write_text(
        json.dumps(cr_stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[OK] coderepoqa: scanned {cr_stats.get('total_raw_issues', 0)} raw issues, emitted {len(cr_rows)} sample records", flush=True)

    summary = {"record_counts": counts, "total_single_turn": len(single_all)}
    (out / "etl_manifest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[DONE] ETL complete:", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
