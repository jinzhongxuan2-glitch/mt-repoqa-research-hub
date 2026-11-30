"""Extract verbatim primary samples & deep diagnostic statistics from:
  - 6 Code RepoQA benchmarks (CodeRepoQA 30-repo stats + 3 raw zips + 8-repo sample,
    RepoProbe, SWE-QA, StackRepoQA, SWE-Explore, SWE-Atlas-QnA)
  - 5 NLP Multi-Turn benchmarks (CoQA, TopiOCQA, MT-Bench-101, MultiChallenge, LongMemEval)

Outputs a clean JSON bundle (`casebook_extracts.json`) so Phase 1's qualitative
casebook & 4D comparison report is 100% grounded in real downloaded records.
"""
from __future__ import annotations

import ast
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any


CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def clip(text: str | None, limit: int = 900) -> str:
    if not text:
        return ""
    s = text.replace("\r\n", "\n").strip()
    if len(s) <= limit:
        return s
    return s[:limit].rstrip() + " ...[truncated]"


def extract_issue_num(item: Any) -> str | None:
    if item is None:
        return None
    if isinstance(item, int):
        return str(item)
    if isinstance(item, str):
        m = re.search(r"(\d+)\s*$", item.strip())
        return m.group(1) if m else item.strip()
    if isinstance(item, dict):
        for k in ("number", "issue_number", "id", "url", "html_url"):
            if k in item and item[k] is not None:
                return extract_issue_num(item[k])
    return None


def parse_cite_entry(item: Any, own_repo_short: str) -> tuple[str, str, bool] | None:
    """Return (repo_slug, number_str, is_same_repo)."""
    if not isinstance(item, dict):
        return None
    rname = str(item.get("repo_name") or "").strip()
    owner = str(item.get("owner") or "").strip()
    num = str(item.get("number") or "").strip()
    if not num or not num.isdigit():
        return None
    same = rname.lower() == own_repo_short.lower()
    slug = f"{owner}/{rname}" if owner and rname else rname
    return (slug, num, same)


def inspect_coderepoqa_raw_zip(zp: Path, repo_label: str, lang: str) -> dict[str, Any]:
    """Deep-inspect a raw CodeRepoQA zip using the real `comments_details` & typed `cite/cited_by` schema."""
    own_short = repo_label.split("/")[-1].lower()
    issues_by_num: dict[str, dict[str, Any]] = {}
    short_last_reply = 0
    cjk_issues = 0
    total = 0
    multi_turn = 0
    cite_any = 0
    cited_by_any = 0
    fixed_by_any = 0
    in_repo_cite_edges = 0
    cross_repo_cite_edges = 0
    cross_repo_targets: Counter[str] = Counter()
    in_degree: Counter[str] = Counter()

    with zipfile.ZipFile(zp, "r") as zf:
        for info in zf.infolist():
            if info.is_dir() or not info.filename.endswith(".json"):
                continue
            try:
                obj = json.loads(zf.read(info.filename).decode("utf-8", errors="replace"))
            except Exception:
                continue
            if not isinstance(obj, dict):
                continue
            total += 1
            num = str(obj.get("number") or Path(info.filename).stem)
            title = obj.get("title") or ""
            body = obj.get("body") or ""
            cmts = obj.get("comments_details") or []
            if not isinstance(cmts, list):
                cmts = []
            if len(cmts) >= 1:
                multi_turn += 1
                last_body = (cmts[-1].get("body") or "").strip() if isinstance(cmts[-1], dict) else ""
                if len(last_body) < 40:
                    short_last_reply += 1
            if CJK_RE.search(title + " " + body):
                cjk_issues += 1

            raw_cites = obj.get("cite") or []
            raw_cited_by = obj.get("cited_by") or []
            raw_fixed_by = [str(x) for x in (obj.get("fixed_by") or []) if x is not None]
            if raw_cites:
                cite_any += 1
            if raw_cited_by:
                cited_by_any += 1
            if raw_fixed_by:
                fixed_by_any += 1

            own_cites: list[str] = []
            ext_cites: list[str] = []
            for c in raw_cites:
                parsed = parse_cite_entry(c, own_short)
                if not parsed:
                    continue
                slug, cnum, same = parsed
                if same and cnum != num:
                    own_cites.append(cnum)
                    in_repo_cite_edges += 1
                elif not same:
                    ext_cites.append(f"{slug}#{cnum}")
                    cross_repo_cite_edges += 1
                    cross_repo_targets[slug] += 1

            own_cited_by: list[str] = []
            for c in raw_cited_by:
                parsed = parse_cite_entry(c, own_short)
                if parsed and parsed[2] and parsed[1] != num:
                    own_cited_by.append(parsed[1])
            if own_cited_by:
                in_degree[num] = len(set(own_cited_by))

            issues_by_num[num] = {
                "number": num,
                "title": title,
                "body": body,
                "created_at": str(obj.get("created_at") or "")[:10],
                "state": obj.get("state"),
                "labels": [
                    (lb.get("name") if isinstance(lb, dict) else str(lb))
                    for lb in (obj.get("labels") or [])
                ],
                "user": (obj.get("user") or {}).get("login") if isinstance(obj.get("user"), dict) else str(obj.get("user") or ""),
                "comments": cmts,
                "own_cites": list(dict.fromkeys(own_cites)),
                "ext_cites": list(dict.fromkeys(ext_cites)),
                "own_cited_by": list(dict.fromkeys(own_cited_by)),
                "fixed_by": raw_fixed_by,
            }

    # Find a genuinely high-signal same-repo cite pair where source text explicitly references #<target>
    resolvable_edges = 0
    best_pair = None
    best_pair_score = -1
    for num, it in issues_by_num.items():
        full_src_text = it["title"] + "\n" + it["body"] + "\n" + "\n".join(
            (c.get("body") or "") for c in it["comments"] if isinstance(c, dict)
        )
        for tgt in it["own_cites"]:
            if tgt in issues_by_num:
                resolvable_edges += 1
                # Require explicit `#tgt` or `/issues/tgt` mention inside source issue text/comments to guarantee zero scraper collision!
                if f"#{tgt}" not in full_src_text and f"/issues/{tgt}" not in full_src_text:
                    continue
                b = issues_by_num[tgt]
                score = 0
                if it["created_at"] >= "2022-01-01":
                    score += 4
                elif it["created_at"] >= "2020-01-01":
                    score += 2
                if 100 <= len(it["body"]) <= 1100 and 100 <= len(b["body"]) <= 1100:
                    score += 4
                if 2 <= len(it["comments"]) <= 6 and 2 <= len(b["comments"]) <= 6:
                    score += 4
                if it["fixed_by"] or b["fixed_by"]:
                    score += 2
                if not CJK_RE.search(it["title"] + b["title"]):
                    score += 1
                if score > best_pair_score:
                    best_pair_score = score
                    best_pair = (it, b)

    # Find a clean 4-6 turn dialogue with explicit user intent evolution
    intent_kw = re.compile(
        r"\b(instead|what if|actually|also|additionally|however|change|update|switch|work with|doesn't work|error|exception|tried)\b",
        re.I,
    )
    best_mt = None
    best_mt_score = -1
    dirty_example = None

    for num, it in issues_by_num.items():
        cmts = it["comments"]
        if not cmts:
            continue
        if dirty_example is None and len(cmts) >= 2:
            last_c = cmts[-1] if isinstance(cmts[-1], dict) else {}
            lb = (last_c.get("body") or "").strip()
            if 3 <= len(lb) <= 35 and re.search(r"(thanks|closing|duplicate|fixed|resolved|lgtm|ok)", lb, re.I):
                dirty_example = {
                    "repo": repo_label,
                    "number": num,
                    "created_at": it["created_at"],
                    "title": it["title"],
                    "num_turns": 1 + len(cmts),
                    "last_reply_author_assoc": last_c.get("author_association"),
                    "last_reply_body": lb,
                    "own_cites": it["own_cites"][:5],
                    "fixed_by": it["fixed_by"][:5],
                }

        if not (3 <= len(cmts) <= 6):
            continue
        if not (80 <= len(it["body"]) <= 1000):
            continue
        author = it["user"]
        user_followups = 0
        maintainer_replies = 0
        intent_hits = 0
        all_clean = True
        for c in cmts:
            if not isinstance(c, dict):
                all_clean = False
                break
            cb = (c.get("body") or "").strip()
            if len(cb) < 30 or len(cb) > 1000 or cb.count("\n") > 28:
                all_clean = False
                break
            cu = (c.get("user") or {}).get("login") if isinstance(c.get("user"), dict) else str(c.get("user") or "")
            if "[bot]" in cu.lower():
                all_clean = False
                break
            if cu and cu == author:
                user_followups += 1
                if intent_kw.search(cb):
                    intent_hits += 1
            else:
                maintainer_replies += 1
        if not all_clean or user_followups < 2 or maintainer_replies < 1:
            continue
        sc = (
            intent_hits * 3
            + (3 if it["created_at"] >= "2022-01-01" else 1)
            + (2 if it["own_cites"] or it["own_cited_by"] or it["fixed_by"] else 0)
            + (2 if not CJK_RE.search(it["title"] + it["body"]) else 0)
        )
        if sc > best_mt_score:
            best_mt_score = sc
            best_mt = it

    def fmt_issue_brief(it: dict[str, Any]) -> dict[str, Any]:
        turns = [
            {
                "turn": 1,
                "role": f"OP ({it['user']})",
                "date": it["created_at"],
                "text": clip(f"{it['title']}\n\n{it['body']}", 750),
            }
        ]
        for idx, c in enumerate(it["comments"][:6], start=2):
            if not isinstance(c, dict):
                continue
            cu = (c.get("user") or {}).get("login") if isinstance(c.get("user"), dict) else str(c.get("user") or "")
            assoc = c.get("author_association") or "NONE"
            tag = "OP" if (cu and cu == it["user"]) else f"Responder:{assoc}"
            turns.append(
                {
                    "turn": idx,
                    "role": f"{tag} ({cu})",
                    "date": str(c.get("created_at") or "")[:10],
                    "text": clip(c.get("body") or "", 650),
                }
            )
        return {
            "repo": repo_label,
            "language": lang,
            "number": it["number"],
            "created_at": it["created_at"],
            "title": it["title"],
            "labels": it["labels"],
            "num_turns": 1 + len(it["comments"]),
            "own_cites": it["own_cites"][:8],
            "ext_cites": it["ext_cites"][:6],
            "own_cited_by": it["own_cited_by"][:8],
            "fixed_by": it["fixed_by"][:5],
            "turns": turns,
        }

    top_hubs = []
    for hnum, deg in in_degree.most_common(3):
        hi = issues_by_num.get(hnum)
        if hi:
            top_hubs.append({"number": hnum, "cited_by_count": deg, "date": hi["created_at"], "title": hi["title"]})

    return {
        "repo": repo_label,
        "language": lang,
        "stats": {
            "total_issues": total,
            "multi_turn_ge2": multi_turn,
            "multi_turn_pct": round(100.0 * multi_turn / max(total, 1), 2),
            "has_cite_any": cite_any,
            "has_cited_by_any": cited_by_any,
            "has_fixed_by": fixed_by_any,
            "in_repo_cite_edges": in_repo_cite_edges,
            "resolvable_in_repo_cite_edges": resolvable_edges,
            "cross_repo_cite_edges": cross_repo_cite_edges,
            "top_cross_repo_targets": cross_repo_targets.most_common(5),
            "short_last_reply_lt40chars": short_last_reply,
            "short_last_reply_pct_of_mt": round(100.0 * short_last_reply / max(multi_turn, 1), 2),
            "cjk_mixed_issues": cjk_issues,
            "cjk_mixed_pct": round(100.0 * cjk_issues / max(total, 1), 2),
            "top_cited_hubs": top_hubs,
        },
        "paired_cite_example": (
            {"source_issue": fmt_issue_brief(best_pair[0]), "cited_target_issue": fmt_issue_brief(best_pair[1])}
            if best_pair
            else None
        ),
        "multiturn_intent_example": fmt_issue_brief(best_mt) if best_mt else None,
        "dirty_last_reply_example": dirty_example,
    }


def extract_code_benchmarks(stage_dir: Path) -> dict[str, Any]:
    can_dir = stage_dir / "canonical"
    out: dict[str, Any] = {}

    # 1. RepoProbe (3 L2 categories across distinct languages + bot-answer diagnostic)
    rp_rows = [json.loads(l) for l in (can_dir / "repoprobe.canonical.jsonl").open(encoding="utf-8") if l.strip()]
    bot_ans = sum(1 for r in rp_rows if "Answering Agent" in (r["turns"][0].get("gold_answer") or "") or "experimental, answer may be inaccurate" in (r["turns"][0].get("gold_answer") or ""))
    rp_samples = []
    seen_cats: set[str] = set()
    seen_langs: set[str] = set()
    for target_cat in ["Project Architecture", "Implementation Details", "Business Logic"]:
        cands = [
            r for r in rp_rows
            if (r.get("question_taxonomy") or {}).get("l2") == target_cat
            and 100 <= len(r["turns"][0].get("query") or "") <= 900
            and len(r["turns"][0].get("checklist_atoms") or []) >= 3
        ]
        # Prefer unseen language and 2025 recency
        cands.sort(key=lambda r: (
            0 if r.get("repo_language") not in seen_langs else 1,
            0 if (r.get("event_date") or "").startswith("2025") else 1,
            len(r["turns"][0].get("query") or ""),
        ))
        if cands:
            pick = cands[0]
            seen_cats.add(target_cat)
            seen_langs.add(pick.get("repo_language"))
            t0 = pick["turns"][0]
            rp_samples.append({
                "sample_id": pick["sample_id"],
                "repo": pick["repo_full_name"],
                "language": pick["repo_language"],
                "event_date": pick["event_date"],
                "commit_sha": pick["commit_sha"],
                "l2_category": target_cat,
                "query": clip(t0.get("query"), 950),
                "checklist_atoms": t0.get("checklist_atoms"),
                "gold_answer_preview": clip(t0.get("gold_answer"), 450),
            })
    out["RepoProbe"] = {
        "total": len(rp_rows),
        "bot_generated_gold_answer_count": bot_ans,
        "samples": rp_samples,
    }

    # 2. SWE-QA (3 samples across What/How/Why + static vs live)
    sq_rows = [json.loads(l) for l in (can_dir / "swe_qa.canonical.jsonl").open(encoding="utf-8") if l.strip()]
    sq_samples = []
    used_repos: set[str] = set()
    for target_l1, target_bucket in [("What", "swe_bench_v1_static"), ("How", "swe_bench_v1_static"), ("Why", "swe_bench_live_v2")]:
        cands = [
            r for r in sq_rows
            if (r.get("question_taxonomy") or {}).get("l1") == target_l1
            and r.get("recency_bucket") == target_bucket
            and r.get("repo_full_name") not in used_repos
            and ".py" in (r["turns"][0].get("gold_answer") or "")
            and 60 <= len(r["turns"][0].get("query") or "") <= 350
        ]
        if cands:
            pick = cands[0]
            used_repos.add(pick["repo_full_name"])
            t0 = pick["turns"][0]
            sq_samples.append({
                "sample_id": pick["sample_id"],
                "repo": pick["repo_full_name"],
                "language": pick["repo_language"],
                "commit_sha": pick["commit_sha"],
                "recency_bucket": pick["recency_bucket"],
                "l1_wh": target_l1,
                "query": t0.get("query"),
                "gold_answer": clip(t0.get("gold_answer"), 900),
            })
    out["SWE-QA"] = {"total": len(sq_rows), "samples": sq_samples}

    # 3. StackRepoQA (1 relevant=True + 1 relevant=False)
    sr_rows = [json.loads(l) for l in (can_dir / "stackrepoqa.canonical.jsonl").open(encoding="utf-8") if l.strip()]
    sr_pos = next(r for r in sr_rows if r.get("is_related") is True and 150 <= len(r["turns"][0].get("query") or "") <= 800)
    sr_neg = next(r for r in sr_rows if r.get("is_related") is False and 150 <= len(r["turns"][0].get("query") or "") <= 800)
    out["StackRepoQA"] = {
        "total": len(sr_rows),
        "samples": [
            {
                "sample_id": r["sample_id"],
                "repo": r["repo_full_name"],
                "language": r["repo_language"],
                "event_date": r["event_date"],
                "is_related": r.get("is_related"),
                "tags": (r.get("question_taxonomy") or {}).get("l2"),
                "so_link": (r.get("inter_question_links") or {}).get("so_link"),
                "query": clip(r["turns"][0].get("query"), 750),
                "gold_answer": clip(r["turns"][0].get("gold_answer"), 600),
            }
            for r in (sr_pos, sr_neg)
        ],
    }

    # 4. SWE-Explore (raw bench.final.public.jsonl with read_step_info & core_regions)
    se_raw_p = stage_dir / "raw_meta" / "hf_parquet" / "SWE-Explore-Bench" / "bench.final.public.jsonl"
    se_raw = [json.loads(l) for l in se_raw_p.open(encoding="utf-8") if l.strip()]
    ext_map = {".py": "Python", ".go": "Go", ".ts": "TypeScript", ".tsx": "TypeScript", ".js": "JavaScript", ".rs": "Rust", ".java": "Java", ".rb": "Ruby", ".php": "PHP", ".c": "C", ".cpp": "C++"}
    def infer_se_lang(rec: dict[str, Any]) -> str:
        files = ((rec.get("ground_truth") or {}).get("read_core_files") or []) + ((rec.get("ground_truth") or {}).get("modified_core_files") or [])
        for fp in files:
            ext = Path(str(fp)).suffix.lower()
            if ext in ext_map:
                return ext_map[ext]
        return "Unknown"

    se_datasets = Counter(x.get("dataset") for x in se_raw)
    se_langs = Counter(infer_se_lang(x) for x in se_raw)
    se_samples = []
    for target_lang in ["Python", "Go", "TypeScript", "Rust"]:
        cand = next(
            (
                x for x in se_raw
                if infer_se_lang(x) == target_lang
                and 2 <= len(((x.get("ground_truth") or {}).get("read_core_files") or [])) <= 5
            ),
            None,
        )
        if cand:
            gt = cand.get("ground_truth") or {}
            rsi = cand.get("read_step_info") or {}
            rsi_summary = {
                k: [{"step_idx": v.get("step_idx"), "lines": [v.get("start"), v.get("end")], "traj": Path(str(v.get("traj_path", ""))).name} for v in (vs[:3] if isinstance(vs, list) else [])]
                for k, vs in list(rsi.items())[:3]
            }
            se_samples.append({
                "instance_id": cand.get("instance_id"),
                "dataset": cand.get("dataset"),
                "language": target_lang,
                "meta": cand.get("meta"),
                "read_core_files": gt.get("read_core_files"),
                "modified_core_files": gt.get("modified_core_files"),
                "read_core_regions_sample": (gt.get("read_core_regions") or [])[:6],
                "read_step_info_summary": rsi_summary,
            })
        if len(se_samples) >= 3:
            break
    out["SWE-Explore"] = {
        "total": len(se_raw),
        "by_dataset": dict(se_datasets),
        "by_language": dict(se_langs),
        "samples": se_samples,
    }

    # 5. SWE-Atlas-QnA (parse structured rubric atoms & multi-sub-question chains)
    sa_rows = [json.loads(l) for l in (can_dir / "swe_atlas_qa.canonical.jsonl").open(encoding="utf-8") if l.strip()]
    sa_samples = []
    for target_lang in ["Go", "Python", "TypeScript"]:
        cands = [
            r for r in sa_rows
            if r.get("repo_language") == target_lang
            and (r.get("sub_question_count") or 0) >= 3
        ]
        cands.sort(key=lambda r: abs((r.get("sub_question_count") or 0) - 4))
        if cands:
            pick = cands[0]
            t0 = pick["turns"][0]
            parsed_rubrics = []
            for atom in (t0.get("checklist_atoms") or [])[:12]:
                pt = atom.get("point") if isinstance(atom, dict) else str(atom)
                m_title = re.search(r"'title':\s*(['\"])(.*?)\1", str(pt))
                m_type = re.search(r"'type':\s*'([^']+)'", str(pt))
                m_imp = re.search(r"'importance':\s*'([^']+)'", str(pt))
                if m_title:
                    parsed_rubrics.append({
                        "title": m_title.group(2),
                        "type": m_type.group(1) if m_type else None,
                        "importance": m_imp.group(1) if m_imp else None,
                    })
                else:
                    parsed_rubrics.append({"title": str(pt)[:180]})
            sa_samples.append({
                "sample_id": pick["sample_id"],
                "repo": pick["repo_full_name"],
                "language": pick["repo_language"],
                "commit_sha": pick["commit_sha"],
                "l2_category": (pick.get("question_taxonomy") or {}).get("l2"),
                "sub_question_count": pick.get("sub_question_count"),
                "rubric_count": (pick.get("inter_question_links") or {}).get("rubric_count"),
                "query": clip(t0.get("query"), 1200),
                "rubrics_preview": parsed_rubrics[:8],
            })
    out["SWE-Atlas-QnA"] = {"total": len(sa_rows), "samples": sa_samples}

    # 6. CodeRepoQA (3 raw zips + CJK check on 8-repo sample + 30-repo full stats)
    cr_sample_rows = [json.loads(l) for l in (can_dir / "coderepoqa_multiturn_sample.canonical.jsonl").open(encoding="utf-8") if l.strip()]
    cjk_by_repo: dict[str, dict[str, int]] = {}
    for r in cr_sample_rows:
        rp = r["repo_full_name"]
        cjk_by_repo.setdefault(rp, {"total": 0, "cjk": 0})
        cjk_by_repo[rp]["total"] += 1
        t0q = (r.get("turns") or [{}])[0].get("query") or ""
        if CJK_RE.search(t0q):
            cjk_by_repo[rp]["cjk"] += 1

    raw_zips_dir = stage_dir / "raw_meta" / "coderepoqa_zips"
    zip_analyses = {}
    for zname, rlabel, lang in [
        ("fastapi.zip", "tiangolo/fastapi", "Python"),
        ("terraform.zip", "hashicorp/terraform", "Go"),
        ("react.zip", "facebook/react", "JavaScript"),
    ]:
        zp = raw_zips_dir / zname
        if zp.exists():
            print(f"[INFO] Analyzing raw CodeRepoQA zip: {zname}...", flush=True)
            zip_analyses[zname] = inspect_coderepoqa_raw_zip(zp, rlabel, lang)

    full_stats_p = Path(str(Path(__file__).resolve().parent.parent / "reports" / "coderepoqa_full_30repo_stats.json"))
    full_stats = json.loads(full_stats_p.read_text(encoding="utf-8")) if full_stats_p.exists() else {}

    # Also grab one CJK-mixed Java dubbo example from canonical sample
    dubbo_cjk = next(
        (
            r for r in cr_sample_rows
            if r["repo_full_name"] == "apache/dubbo" and r["num_turns"] >= 3
            and CJK_RE.search((r["turns"][0].get("query") or ""))
        ),
        None,
    )

    out["CodeRepoQA"] = {
        "full_30repo_stats": full_stats,
        "cjk_by_repo_in_8repo_sample": cjk_by_repo,
        "raw_zip_deep_analyses": zip_analyses,
        "cjk_mixed_sample": (
            {
                "sample_id": dubbo_cjk["sample_id"],
                "repo": dubbo_cjk["repo_full_name"],
                "date": dubbo_cjk["event_date"],
                "num_turns": dubbo_cjk["num_turns"],
                "turns": [
                    {"turn": t["turn_id"], "role": t["role"], "intent_op": t["intent_op"], "text": clip(t["query"], 350)}
                    for t in dubbo_cjk["turns"][:4]
                ],
            }
            if dubbo_cjk
            else None
        ),
    }
    return out


def extract_nlp_benchmarks(stage_dir: Path) -> dict[str, Any]:
    nlp_dir = stage_dir / "nlp_raw"
    out: dict[str, Any] = {}

    # 1. CoQA
    coqa = json.loads((nlp_dir / "coqa_validation_sample50.json").read_text(encoding="utf-8"))
    c_pick = next((x for x in coqa if x.get("source") == "cnn" and len(x.get("story") or "") < 1800), coqa[0])
    out["CoQA"] = {
        "sample50_sources": dict(Counter(x["source"] for x in coqa)),
        "avg_turns_per_story": round(sum(len(x["questions"]) for x in coqa) / len(coqa), 2),
        "sample": {
            "source": c_pick["source"],
            "story_preview": clip(c_pick["story"], 650),
            "turns": [
                {"turn": i + 1, "Q": q, "A": a}
                for i, (q, a) in enumerate(zip(c_pick["questions"][:8], c_pick["answers"]["input_text"][:8]))
            ],
        },
    }

    # 2. TopiOCQA
    topi = json.loads((nlp_dir / "topiocqa_validation_sample100.json").read_text(encoding="utf-8"))
    by_conv: dict[int, list[dict[str, Any]]] = {}
    for row in topi:
        by_conv.setdefault(row["Conversation_no"], []).append(row)
    shift_counts = []
    for cno, rows in by_conv.items():
        if len(rows) < 10:
            continue
        topics = [r["Topic"] for r in rows]
        shifts = sum(1 for a, b in zip(topics, topics[1:]) if a != b)
        shift_counts.append({"conv": cno, "turns": len(rows), "topic_shifts": shifts, "unique_topics": len(set(topics))})
    c1 = by_conv[1]
    out["TopiOCQA"] = {
        "sample_conv_shift_stats": shift_counts,
        "conv1_trajectory": [
            {
                "turn": r["Turn_no"],
                "topic": r["Topic"],
                "section": r["Topic_section"],
                "Q": r["Question"],
                "A": r["Answer"],
            }
            for r in c1
        ],
    }

    # 3. MT-Bench-101
    mt = [json.loads(l) for l in (nlp_dir / "mtbench101_full.jsonl").open(encoding="utf-8") if l.strip()]
    mt_task_stats: dict[str, dict[str, Any]] = {}
    for row in mt:
        tk = row["task"]
        mt_task_stats.setdefault(tk, {"dialogues": 0, "turns": 0})
        mt_task_stats[tk]["dialogues"] += 1
        mt_task_stats[tk]["turns"] += len(row.get("history") or [])
    for tk, v in mt_task_stats.items():
        v["avg_turns"] = round(v["turns"] / v["dialogues"], 2)

    mt_samples = {}
    for tk in ["TS", "CR", "SC", "SA", "CM", "CC"]:
        cands = [r for r in mt if r["task"] == tk]
        cands.sort(key=lambda r: sum(len((h.get("user") or "") + (h.get("bot") or "")) for h in (r.get("history") or [])))
        pick = cands[min(len(cands) // 4, len(cands) - 1)]
        mt_samples[tk] = {
            "id": pick["id"],
            "task": tk,
            "num_turns": len(pick["history"]),
            "history": [
                {"turn": i + 1, "user": clip(h.get("user"), 350), "bot": clip(h.get("bot"), 350)}
                for i, h in enumerate(pick["history"])
            ],
        }
    out["MT-Bench-101"] = {
        "total_dialogues": len(mt),
        "total_turns": sum(len(r.get("history") or []) for r in mt),
        "task_stats": mt_task_stats,
        "samples": mt_samples,
    }

    # 4. MultiChallenge
    mc = [json.loads(l) for l in (nlp_dir / "multichallenge_raw.jsonl").open(encoding="utf-8") if l.strip()]
    mc_axes = Counter(r.get("AXIS") for r in mc)
    mc_samples = {}
    for ax in ["RELIABLE_VERSION_EDITING", "INSTRUCTION_RETENTION", "INFERENCE_MEMORY", "SELF_COHERENCE"]:
        cands = [r for r in mc if r.get("AXIS") == ax]
        # Prefer concise 4-8 message dialogues for clean reading
        cands.sort(key=lambda r: (
            0 if 5 <= len(r.get("CONVERSATION") or []) <= 9 else 1,
            sum(len(m.get("content") or "") for m in (r.get("CONVERSATION") or [])),
        ))
        pick = cands[0]
        mc_samples[ax] = {
            "question_id": pick["QUESTION_ID"],
            "axis": ax,
            "num_messages": len(pick["CONVERSATION"]),
            "conversation": [
                {"idx": i + 1, "role": m.get("role"), "content": clip(m.get("content"), 420)}
                for i, m in enumerate(pick["CONVERSATION"])
            ],
            "target_question": pick.get("TARGET_QUESTION"),
            "pass_criteria": pick.get("PASS_CRITERIA"),
        }
    out["MultiChallenge"] = {
        "total": len(mc),
        "axis_counts": dict(mc_axes),
        "avg_messages": round(sum(len(r.get("CONVERSATION") or []) for r in mc) / len(mc), 2),
        "samples": mc_samples,
    }

    # 5. LongMemEval
    lme = json.loads((nlp_dir / "longmemeval_oracle_full.json").read_text(encoding="utf-8"))
    lme_types = Counter(r.get("question_type") for r in lme)
    lme_samples = {}
    for qt in ["knowledge-update", "multi-session", "temporal-reasoning"]:
        cands = [
            r for r in lme
            if r.get("question_type") == qt and 2 <= len(r.get("haystack_sessions") or []) <= 3
        ]
        cands.sort(key=lambda r: sum(len(s) for s in (r.get("haystack_sessions") or [])))
        pick = cands[0] if cands else next(r for r in lme if r.get("question_type") == qt)
        evid_sessions = []
        for sid, sdate, sess in zip(
            pick.get("haystack_session_ids") or [],
            pick.get("haystack_dates") or [],
            pick.get("haystack_sessions") or [],
        ):
            key_msgs = [
                {"role": m.get("role"), "has_answer": bool(m.get("has_answer")), "content": clip(m.get("content"), 380)}
                for m in sess
                if m.get("has_answer") or len(sess) <= 4
            ]
            if not key_msgs:
                key_msgs = [{"role": m.get("role"), "has_answer": False, "content": clip(m.get("content"), 300)} for m in sess[:2]]
            evid_sessions.append({
                "session_id": sid,
                "date": sdate,
                "total_messages_in_session": len(sess),
                "evidence_messages": key_msgs[:4],
            })
        lme_samples[qt] = {
            "question_id": pick["question_id"],
            "question_type": qt,
            "question_date": pick["question_date"],
            "question": pick["question"],
            "answer": pick["answer"],
            "oracle_sessions": evid_sessions,
        }
    out["LongMemEval"] = {
        "total": len(lme),
        "question_types": dict(lme_types),
        "samples": lme_samples,
    }
    return out


def main() -> None:
    stage_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"E:\tmp\phase1_stage")
    out_json = Path(sys.argv[2]) if len(sys.argv) > 2 else stage_dir / "casebook_extracts.json"
    result = {
        "code_benchmarks": extract_code_benchmarks(stage_dir),
        "nlp_benchmarks": extract_nlp_benchmarks(stage_dir),
    }
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Exported complete casebook extracts -> {out_json} ({out_json.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
