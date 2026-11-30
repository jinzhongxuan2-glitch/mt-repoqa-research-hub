"""Phase 2 Long-Horizon Task Decomposition & Quantitative Complexity Profiler.

Analyzes 7 real downloaded long-horizon benchmarks (5 Code + 2 General/NLP Multi-Turn Agent):
  Code (5):
    1. SWE-Atlas-QnA (124 tasks, raw tar.gz instruction.md + rubrics.json)
    2. SWE-Explore-Bench (848 tasks, multi-step exploration traces & read/edit funnel)
    3. SWE-bench_Pro V2 (642 default + 51 hard, requirements + interface + patch + tests)
    4. FeatureBench (200 full: lv1 + lv2, feature-level diffs & test suites)
    5. LoLBench (100 tasks, multi-language compiler/system long-instruction coding)
  General / NLP Multi-Step Agent (2):
    6. BFCL v4 Multi-Turn (800 tasks across base / long_context / miss_func / miss_param + possible_answer)
    7. tau-bench (retail + airline full test splits, multi-turn user instructions + gold action chains)

Outputs `long_horizon_extracts.json` with 100% measured statistics and verbatim decomposed cases.
"""
from __future__ import annotations

import ast
import json
import math
import re
import statistics
import sys
import tarfile
from collections import Counter
from pathlib import Path
from typing import Any

import polars as pl


def clip(text: str | None, limit: int = 1200) -> str:
    if not text:
        return ""
    s = str(text).replace("\r\n", "\n").strip()
    return s if len(s) <= limit else s[:limit].rstrip() + " ...[truncated]"


def dist_stats(vals: list[int | float]) -> dict[str, Any]:
    if not vals:
        return {"n": 0}
    sv = sorted(vals)
    n = len(sv)
    p90 = sv[min(n - 1, int(math.floor(0.90 * (n - 1))))]
    return {
        "n": n,
        "min": round(sv[0], 2),
        "median": round(statistics.median(sv), 2),
        "mean": round(sum(sv) / n, 2),
        "p90": round(p90, 2),
        "max": round(sv[-1], 2),
    }


def parse_unified_diff(patch: str | None) -> dict[str, Any]:
    """Parse git unified diff into exact files, hunks, added lines, deleted lines, and new/deleted files."""
    if not patch:
        return {"files": [], "num_files": 0, "num_hunks": 0, "added": 0, "deleted": 0, "churn": 0, "new_files": 0}
    files: list[str] = []
    num_hunks = 0
    added = 0
    deleted = 0
    new_files = 0
    cur_file = None
    for ln in patch.splitlines():
        if ln.startswith("diff --git "):
            parts = ln.split()
            if len(parts) >= 4:
                bpath = parts[3]
                if bpath.startswith("b/"):
                    bpath = bpath[2:]
                cur_file = bpath
                files.append(bpath)
        elif ln.startswith("new file mode "):
            new_files += 1
        elif ln.startswith("@@ "):
            num_hunks += 1
        elif ln.startswith("+") and not ln.startswith("+++ "):
            added += 1
        elif ln.startswith("-") and not ln.startswith("--- "):
            deleted += 1
    return {
        "files": list(dict.fromkeys(files)),
        "num_files": len(set(files)),
        "num_hunks": num_hunks,
        "added": added,
        "deleted": deleted,
        "churn": added + deleted,
        "new_files": new_files,
    }


def safe_parse_list_str(val: Any) -> list[Any]:
    if val is None:
        return []
    if isinstance(val, list):
        return val
    s = str(val).strip()
    if not s:
        return []
    try:
        obj = json.loads(s)
        return obj if isinstance(obj, list) else [obj]
    except Exception:
        try:
            obj = ast.literal_eval(s)
            return obj if isinstance(obj, list) else [obj]
        except Exception:
            return [s]


def count_bullet_items(text: str | None) -> int:
    if not text:
        return 0
    return sum(1 for ln in str(text).splitlines() if re.match(r"^\s*(?:[-*•]|\d+[.)])\s+\S", ln))


def analyze_swe_atlas(stage_dir: Path) -> dict[str, Any]:
    tar_p = stage_dir / "swe_atlas_raw" / "SWE-Atlas.tar.gz"
    can_p = stage_dir / "canonical" / "swe_atlas_qa.canonical.jsonl"
    can_meta = {}
    if can_p.exists():
        for ln in can_p.open(encoding="utf-8"):
            if not ln.strip():
                continue
            r = json.loads(ln)
            qid = r["sample_id"].split("::")[-1]
            can_meta[qid] = r

    instructions: dict[str, str] = {}
    rubrics_map: dict[str, list[dict[str, Any]]] = {}
    data_subdirs: Counter[str] = Counter()

    with tarfile.open(tar_p, "r:gz") as tf:
        for m in tf.getmembers():
            if not m.isfile():
                continue
            parts = m.name.split("/")
            if len(parts) >= 3 and parts[1] == "data":
                data_subdirs[parts[2]] += 1
            if "/data/qa/" in m.name:
                m_id = re.search(r"/data/qa/([^/]+)/", m.name)
                if not m_id:
                    continue
                qid = m_id.group(1)
                if m.name.endswith("/instruction.md"):
                    instructions[qid] = tf.extractfile(m).read().decode("utf-8", errors="replace")
                elif m.name.endswith("/tests/rubrics.json"):
                    raw_r = json.loads(tf.extractfile(m).read().decode("utf-8", errors="replace"))
                    if isinstance(raw_r, dict):
                        items = raw_r.get("rubrics") or raw_r.get("criteria") or raw_r.get("items") or []
                    elif isinstance(raw_r, list):
                        items = raw_r
                    else:
                        items = []
                    rubrics_map[qid] = items

    subq_counts: list[int] = []
    rubric_counts: list[int] = []
    instr_chars: list[int] = []
    imp_counter: Counter[str] = Counter()
    type_counter: Counter[str] = Counter()
    group_counts: list[int] = []

    for qid, text in instructions.items():
        subq_counts.append(text.count("?"))
        instr_chars.append(len(text))
        rbs = rubrics_map.get(qid) or []
        rubric_counts.append(len(rbs))
        prefixes = set()
        for rb in rbs:
            if not isinstance(rb, dict):
                continue
            title = str(rb.get("title") or "")
            pm = re.match(r"^(\d+)\.", title.strip())
            if pm:
                prefixes.add(pm.group(1))
            ann = rb.get("annotations") or {}
            if isinstance(ann, dict):
                if ann.get("importance"):
                    imp_counter[str(ann["importance"])] += 1
                if ann.get("type"):
                    type_counter[str(ann["type"])] += 1
        if prefixes:
            group_counts.append(len(prefixes))

    # Pick 2 super rich complete cases (1 Go Root-cause/Arch + 1 Python/TS multi-group)
    samples = []
    for target_qid in ["qa-6905333b74f22949d97ba998", "qa-6905333b74f22949d97ba9c3", "qa-6905333b74f22949d97ba9cb"]:
        if target_qid in instructions:
            cm = can_meta.get(target_qid, {})
            rbs = rubrics_map.get(target_qid) or []
            samples.append({
                "qid": target_qid,
                "repo": cm.get("repo_full_name"),
                "language": cm.get("repo_language"),
                "commit_sha": cm.get("commit_sha"),
                "category": (cm.get("question_taxonomy") or {}).get("l2"),
                "sub_question_count": instructions[target_qid].count("?"),
                "instruction_full": clip(instructions[target_qid], 2600),
                "rubric_count": len(rbs),
                "rubrics_full": [
                    {
                        "title": rb.get("title"),
                        "type": (rb.get("annotations") or {}).get("type"),
                        "importance": (rb.get("annotations") or {}).get("importance"),
                    }
                    for rb in rbs[:14]
                    if isinstance(rb, dict)
                ],
            })

    return {
        "total_qa_tasks": len(instructions),
        "data_subdirs_in_repo": dict(data_subdirs),
        "sub_questions_per_task": dist_stats(subq_counts),
        "rubrics_per_task": dist_stats(rubric_counts),
        "rubric_major_groups_per_task": dist_stats(group_counts),
        "instruction_chars": dist_stats(instr_chars),
        "rubric_importance_dist": dict(imp_counter),
        "rubric_type_dist": dict(type_counter),
        "samples": samples,
    }


def analyze_swe_explore(stage_dir: Path) -> dict[str, Any]:
    p = stage_dir / "hf_parquet" / "SWE-Explore-Bench" / "bench.final.public.jsonl"
    rows = [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]

    read_file_counts: list[int] = []
    mod_file_counts: list[int] = []
    funnel_ratios: list[float] = []
    region_counts: list[int] = []
    max_steps: list[int] = []
    total_read_events: list[int] = []
    revisit_ratios: list[float] = []
    by_dataset: Counter[str] = Counter()

    best_timelines = []
    for r in rows:
        by_dataset[str(r.get("dataset"))] += 1
        gt = r.get("ground_truth") or {}
        rcf = gt.get("read_core_files") or []
        mcf = gt.get("modified_core_files") or []
        rcr = gt.get("read_core_regions") or []
        read_file_counts.append(len(rcf))
        mod_file_counts.append(len(mcf))
        region_counts.append(len(rcr))
        if len(mcf) > 0:
            funnel_ratios.append(len(rcf) / len(mcf))

        rsi = r.get("read_step_info") or {}
        # Group steps per trajectory to compute true single-trajectory exploration horizon & file revisit rate
        by_traj: dict[str, list[tuple[int, str, Any, Any]]] = {}
        for fp, events in rsi.items():
            if not isinstance(events, list):
                continue
            for ev in events:
                if not isinstance(ev, dict):
                    continue
                tname = str(ev.get("traj_path") or "t0")
                sidx = int(ev.get("step_idx") or 0)
                by_traj.setdefault(tname, []).append((sidx, fp, ev.get("start"), ev.get("end")))
        if by_traj:
            # Take trajectory 0 (first canonical successful trajectory) for step-horizon statistics
            first_traj_events = sorted(next(iter(by_traj.values())), key=lambda x: x[0])
            max_steps.append(max(e[0] for e in first_traj_events))
            total_read_events.append(len(first_traj_events))
            uniq_files = len(set(e[1] for e in first_traj_events))
            if len(first_traj_events) > 0:
                revisit_ratios.append((len(first_traj_events) - uniq_files) / len(first_traj_events))

            if r.get("instance_id") in ("caddyserver__caddy-5626", "facebook__docusaurus-10130", "pydata__xarray-4629"):
                # Build chronological timeline grouped by step_idx
                timeline = [
                    {"step": s, "file": fp, "lines": [st, en]}
                    for s, fp, st, en in first_traj_events[:25]
                ]
                best_timelines.append({
                    "instance_id": r.get("instance_id"),
                    "dataset": r.get("dataset"),
                    "read_core_files": rcf,
                    "modified_core_files": mcf,
                    "num_read_core_regions": len(rcr),
                    "traj0_max_step": max(e[0] for e in first_traj_events),
                    "traj0_total_read_events": len(first_traj_events),
                    "traj0_unique_files_read": uniq_files,
                    "timeline_steps": timeline,
                })

    return {
        "total": len(rows),
        "by_dataset": dict(by_dataset),
        "read_core_files": dist_stats(read_file_counts),
        "modified_core_files": dist_stats(mod_file_counts),
        "read_to_modify_funnel_ratio": dist_stats(funnel_ratios),
        "read_core_regions": dist_stats(region_counts),
        "traj0_max_step_idx": dist_stats(max_steps),
        "traj0_total_read_events": dist_stats(total_read_events),
        "traj0_file_revisit_rate": dist_stats([round(x * 100, 2) for x in revisit_ratios]),
        "sample_timelines": best_timelines,
    }


def analyze_swebench_pro(stage_dir: Path) -> dict[str, Any]:
    df = pl.read_parquet(stage_dir / "hf_parquet" / "SWE-bench_Pro" / "data" / "default" / "test-00000-of-00001.parquet")
    lang_counts = Counter(df["repo_language"].to_list())
    repo_counts = Counter(df["repo"].to_list())
    spec_counts: Counter[str] = Counter()
    cat_counts: Counter[str] = Counter()

    def collect_group(rows: list[dict[str, Any]]) -> dict[str, Any]:
        req_n, iface_n, files_n, hunks_n, churn_n, f2p_n, p2p_n, new_f_n = [], [], [], [], [], [], [], []
        for r in rows:
            req_n.append(count_bullet_items(r.get("requirements")))
            iface_txt = str(r.get("interface") or "")
            iface_n.append(len(re.findall(r"(?m)^\s*-\s*Path:", iface_txt)) or count_bullet_items(iface_txt))
            pd = parse_unified_diff(r.get("patch"))
            files_n.append(pd["num_files"])
            hunks_n.append(pd["num_hunks"])
            churn_n.append(pd["churn"])
            new_f_n.append(pd["new_files"])
            f2p_n.append(len(safe_parse_list_str(r.get("fail_to_pass"))))
            p2p_n.append(len(safe_parse_list_str(r.get("pass_to_pass"))))
        return {
            "count": len(rows),
            "requirements_bullets": dist_stats(req_n),
            "interface_specs": dist_stats(iface_n),
            "patch_files": dist_stats(files_n),
            "patch_hunks": dist_stats(hunks_n),
            "patch_churn_lines": dist_stats(churn_n),
            "patch_new_files_tasks": sum(1 for x in new_f_n if x > 0),
            "fail_to_pass_tests": dist_stats(f2p_n),
            "pass_to_pass_tests": dist_stats(p2p_n),
        }

    all_rows = list(df.iter_rows(named=True))
    for r in all_rows:
        for s in safe_parse_list_str(r.get("issue_specificity")):
            spec_counts[str(s)] += 1
        for c in safe_parse_list_str(r.get("issue_categories")):
            cat_counts[str(c)] += 1

    hard_rows = [r for r in all_rows if r.get("hard") is True]
    std_rows = [r for r in all_rows if r.get("hard") is not True]

    # Pick 2 rich multi-file samples: 1 HARD (Go or Python) + 1 standard JS/Go with crisp requirements & interface
    samples = []
    for subset, target_lang in [(hard_rows, "go"), (std_rows, "python"), (std_rows, "js")]:
        cands = []
        for r in subset:
            if str(r.get("repo_language")).lower() != target_lang:
                continue
            pd = parse_unified_diff(r.get("patch"))
            req_b = count_bullet_items(r.get("requirements"))
            if 3 <= pd["num_files"] <= 10 and 3 <= req_b <= 12 and 600 <= len(str(r.get("problem_statement") or "")) <= 2400:
                cands.append((abs(pd["num_files"] - 5), r, pd, req_b))
        cands.sort(key=lambda x: x[0])
        if cands:
            _, r, pd, req_b = cands[0]
            samples.append({
                "instance_id": r["instance_id"],
                "repo": r["repo"],
                "language": r["repo_language"],
                "base_commit": r["base_commit"],
                "hard": bool(r.get("hard")),
                "issue_specificity": safe_parse_list_str(r.get("issue_specificity")),
                "issue_categories": safe_parse_list_str(r.get("issue_categories")),
                "problem_statement": clip(r.get("problem_statement"), 1400),
                "requirements": clip(r.get("requirements"), 1400),
                "interface": clip(r.get("interface"), 1100),
                "patch_summary": {
                    "num_files": pd["num_files"],
                    "files": pd["files"],
                    "num_hunks": pd["num_hunks"],
                    "added": pd["added"],
                    "deleted": pd["deleted"],
                    "churn": pd["churn"],
                },
                "fail_to_pass_count": len(safe_parse_list_str(r.get("fail_to_pass"))),
                "fail_to_pass_preview": safe_parse_list_str(r.get("fail_to_pass"))[:5],
            })

    return {
        "total_v2_default": len(all_rows),
        "by_language": dict(lang_counts),
        "by_repo": dict(repo_counts),
        "issue_specificity_dist": dict(spec_counts.most_common(10)),
        "issue_categories_dist": dict(cat_counts.most_common(12)),
        "all_stats": collect_group(all_rows),
        "standard_stats": collect_group(std_rows),
        "hard_stats": collect_group(hard_rows),
        "samples": samples,
    }


def analyze_featurebench(stage_dir: Path) -> dict[str, Any]:
    df = pl.read_parquet(stage_dir / "hf_parquet" / "FeatureBench" / "data" / "full-00000-of-00001.parquet")
    all_rows = list(df.iter_rows(named=True))
    levels = Counter("lv2" if str(r["instance_id"]).endswith(".lv2") else "lv1" for r in all_rows)
    repos = Counter(r["repo"] for r in all_rows)

    def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
        files_n, hunks_n, churn_n, f2p_n, p2p_n, bullets_n, ps_chars = [], [], [], [], [], [], []
        for r in rows:
            pd = parse_unified_diff(r.get("patch"))
            if pd["num_files"] > 0:
                files_n.append(pd["num_files"])
                hunks_n.append(pd["num_hunks"])
                churn_n.append(pd["churn"])
            f2p_n.append(len(r.get("FAIL_TO_PASS") or []))
            p2p_n.append(len(r.get("PASS_TO_PASS") or []))
            bullets_n.append(count_bullet_items(r.get("problem_statement")))
            ps_chars.append(len(str(r.get("problem_statement") or "")))
        return {
            "count": len(rows),
            "patch_files": dist_stats(files_n),
            "patch_hunks": dist_stats(hunks_n),
            "patch_churn_lines": dist_stats(churn_n),
            "fail_to_pass_files": dist_stats(f2p_n),
            "pass_to_pass_files": dist_stats(p2p_n),
            "spec_bullets": dist_stats(bullets_n),
            "problem_statement_chars": dist_stats(ps_chars),
        }

    lv1_rows = [r for r in all_rows if str(r["instance_id"]).endswith(".lv1")]
    lv2_rows = [r for r in all_rows if str(r["instance_id"]).endswith(".lv2")]

    # Pick 1 rich lv1 (with multi-file patch) and 1 lv2
    samples = []
    lv1_cands = []
    for r in lv1_rows:
        pd = parse_unified_diff(r.get("patch"))
        if 2 <= pd["num_files"] <= 8 and 100 <= pd["churn"] <= 1500:
            lv1_cands.append((abs(pd["num_files"] - 4), r, pd))
    lv1_cands.sort(key=lambda x: x[0])
    if lv1_cands:
        _, r, pd = lv1_cands[0]
        samples.append({
            "level": "lv1",
            "instance_id": r["instance_id"],
            "repo": r["repo"],
            "base_commit": r["base_commit"],
            "problem_statement": clip(r.get("problem_statement"), 1600),
            "patch_summary": {
                "num_files": pd["num_files"],
                "files": pd["files"],
                "num_hunks": pd["num_hunks"],
                "added": pd["added"],
                "deleted": pd["deleted"],
                "churn": pd["churn"],
            },
            "FAIL_TO_PASS": r.get("FAIL_TO_PASS"),
            "PASS_TO_PASS_count": len(r.get("PASS_TO_PASS") or []),
        })
    if lv2_rows:
        r = sorted(lv2_rows, key=lambda x: abs(len(str(x.get("problem_statement") or "")) - 1800))[0]
        tpd = parse_unified_diff(r.get("test_patch"))
        samples.append({
            "level": "lv2",
            "instance_id": r["instance_id"],
            "repo": r["repo"],
            "base_commit": r["base_commit"],
            "problem_statement": clip(r.get("problem_statement"), 1600),
            "test_patch_summary": {
                "num_files": tpd["num_files"],
                "files": tpd["files"],
                "churn": tpd["churn"],
            },
            "FAIL_TO_PASS": r.get("FAIL_TO_PASS"),
        })

    return {
        "total_full": len(all_rows),
        "unique_repos": len(repos),
        "top_repos": repos.most_common(10),
        "levels": dict(levels),
        "lv1_stats": summarize(lv1_rows),
        "lv2_stats": summarize(lv2_rows),
        "samples": samples,
    }


def analyze_lolbench(stage_dir: Path) -> dict[str, Any]:
    df = pl.read_parquet(stage_dir / "hf_parquet" / "LoLBench" / "default_train_0000.parquet")
    all_rows = list(df.iter_rows(named=True))
    langs = Counter(r["language"] for r in all_rows)
    domains = Counter(r["domain"] for r in all_rows)

    files_n, hunks_n, churn_n, f2p_n, p2p_n, instr_chars = [], [], [], [], [], []
    for r in all_rows:
        pd = parse_unified_diff(r.get("solution"))
        files_n.append(pd["num_files"])
        hunks_n.append(pd["num_hunks"])
        churn_n.append(pd["churn"])
        f2p_n.append(len(r.get("f2p") or []))
        p2p_n.append(len(r.get("p2p") or []))
        instr_chars.append(len(str(r.get("instruction") or "")))

    samples = []
    seen_langs: set[str] = set()
    for r in all_rows:
        lg = r["language"]
        if lg in seen_langs:
            continue
        pd = parse_unified_diff(r.get("solution"))
        if 2 <= pd["num_files"] <= 12 and 60 <= pd["churn"] <= 2000:
            seen_langs.add(lg)
            samples.append({
                "task_id": r["task_id"],
                "language": lg,
                "domain": r["domain"],
                "instruction": clip(r.get("instruction"), 1600),
                "solution_summary": {
                    "num_files": pd["num_files"],
                    "files": pd["files"],
                    "num_hunks": pd["num_hunks"],
                    "added": pd["added"],
                    "deleted": pd["deleted"],
                    "churn": pd["churn"],
                },
                "f2p_count": len(r.get("f2p") or []),
                "p2p_count": len(r.get("p2p") or []),
            })
        if len(samples) >= 2:
            break

    return {
        "total": len(all_rows),
        "by_language": dict(langs),
        "by_domain": dict(domains),
        "instruction_chars": dist_stats(instr_chars),
        "solution_files": dist_stats(files_n),
        "solution_hunks": dist_stats(hunks_n),
        "solution_churn_lines": dist_stats(churn_n),
        "f2p_tests": dist_stats(f2p_n),
        "p2p_tests": dist_stats(p2p_n),
        "samples": samples,
    }


def analyze_bfcl_multiturn(stage_dir: Path) -> dict[str, Any]:
    ar = stage_dir / "agent_refs"
    subsets = [
        "BFCL_v4_multi_turn_base.json",
        "BFCL_v4_multi_turn_miss_func.json",
        "BFCL_v4_multi_turn_miss_param.json",
        "BFCL_v4_multi_turn_long_context.json",
    ]
    out_subsets: dict[str, Any] = {}
    samples: dict[str, Any] = {}

    for fname in subsets:
        dp = ar / fname
        ap = ar / "bfcl_possible_answer" / fname
        if not dp.exists():
            continue
        data_rows = [json.loads(l) for l in dp.open(encoding="utf-8") if l.strip()]
        ans_map = {}
        if ap.exists():
            for l in ap.open(encoding="utf-8"):
                if l.strip():
                    a = json.loads(l)
                    ans_map[a["id"]] = a.get("ground_truth") or []

        turns_n, classes_n, total_calls_n, empty_turns_n = [], [], [], []
        class_counter: Counter[str] = Counter()
        for r in data_rows:
            qs = r.get("question") or []
            turns_n.append(len(qs))
            cls = r.get("involved_classes") or []
            classes_n.append(len(cls))
            for c in cls:
                class_counter[c] += 1
            gt = ans_map.get(r["id"]) or []
            calls = sum(len(t) for t in gt if isinstance(t, list))
            total_calls_n.append(calls)
            empty_turns_n.append(sum(1 for t in gt if isinstance(t, list) and len(t) == 0))

        short_k = fname.replace("BFCL_v4_", "").replace(".json", "")
        out_subsets[short_k] = {
            "count": len(data_rows),
            "turns_per_task": dist_stats(turns_n),
            "involved_classes_per_task": dist_stats(classes_n),
            "gold_tool_calls_total": dist_stats(total_calls_n),
            "zero_call_clarification_or_wait_turns_mean": round(sum(empty_turns_n) / max(len(empty_turns_n), 1), 2),
            "top_classes": class_counter.most_common(6),
        }

        # Pick 1 super crisp readable sample for base, miss_param, miss_func
        if short_k in ("multi_turn_base", "multi_turn_miss_param", "multi_turn_miss_func"):
            pick = None
            for r in data_rows:
                gt = ans_map.get(r["id"]) or []
                qs = r.get("question") or []
                if 3 <= len(qs) <= 4 and 4 <= sum(len(t) for t in gt) <= 12:
                    if short_k == "multi_turn_base" or any(len(t) == 0 for t in gt):
                        pick = (r, gt)
                        break
            if not pick:
                pick = (data_rows[0], ans_map.get(data_rows[0]["id"]) or [])
            r, gt = pick
            turns_fmt = []
            for idx, q_turn in enumerate(r.get("question") or []):
                u_msg = ""
                if isinstance(q_turn, list) and q_turn:
                    u_msg = " | ".join(str(m.get("content") or "") for m in q_turn if isinstance(m, dict))
                elif isinstance(q_turn, str):
                    u_msg = q_turn
                turns_fmt.append({
                    "turn": idx + 1,
                    "user": clip(u_msg, 380),
                    "gold_actions": gt[idx] if idx < len(gt) else [],
                })
            samples[short_k] = {
                "id": r["id"],
                "involved_classes": r.get("involved_classes"),
                "missed_function": r.get("missed_function"),
                "turns": turns_fmt,
            }

    return {"subsets": out_subsets, "samples": samples}


def parse_tau_tasks_ast(py_path: Path) -> list[dict[str, Any]]:
    """Safely parse tau-bench `TASKS_TEST = [Task(...), ...]` using Python AST without executing code."""
    tree = ast.parse(py_path.read_text(encoding="utf-8"))
    tasks: list[dict[str, Any]] = []

    def eval_node(node: ast.AST) -> Any:
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.List):
            return [eval_node(e) for e in node.elts]
        if isinstance(node, ast.Tuple):
            return [eval_node(e) for e in node.elts]
        if isinstance(node, ast.Dict):
            return {eval_node(k): eval_node(v) for k, v in zip(node.keys, node.values)}
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            v = eval_node(node.operand)
            return -v if isinstance(v, (int, float)) else None
        if isinstance(node, ast.Call):
            fn = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
            kw = {k.arg: eval_node(k.value) for k in node.keywords if k.arg}
            return {"_type": fn, **kw}
        return None

    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id in ("TASKS_TEST", "TASKS"):
                    val = eval_node(node.value)
                    if isinstance(val, list):
                        tasks = [x for x in val if isinstance(x, dict)]
    return tasks


def analyze_tau_bench(stage_dir: Path) -> dict[str, Any]:
    ar = stage_dir / "agent_refs"
    res: dict[str, Any] = {}
    cond_re = re.compile(r"\b(if |otherwise|instead|unless|fallback|in case|don't want|refuse|cancel|exchange|modify)\b", re.I)

    for dom, fname in [("retail", "tau_retail_tasks_test.py"), ("airline", "tau_airline_tasks_test.py")]:
        p = ar / fname
        if not p.exists():
            continue
        tasks = parse_tau_tasks_ast(p)
        act_counts = [len(t.get("actions") or []) for t in tasks]
        zero_act = sum(1 for c in act_counts if c == 0)
        cond_tasks = sum(1 for t in tasks if cond_re.search(str(t.get("instruction") or "")))
        action_names: Counter[str] = Counter()
        for t in tasks:
            for a in (t.get("actions") or []):
                if isinstance(a, dict) and a.get("name"):
                    action_names[a["name"]] += 1

        # Pick 1 classic multi-step conditional sample (4-8 actions)
        cands = [t for t in tasks if 4 <= len(t.get("actions") or []) <= 8 and cond_re.search(str(t.get("instruction") or ""))]
        pick = cands[0] if cands else (tasks[0] if tasks else None)
        sample = None
        if pick:
            sample = {
                "user_id": pick.get("user_id"),
                "instruction": clip(pick.get("instruction"), 900),
                "num_actions": len(pick.get("actions") or []),
                "actions": [
                    {"step": i + 1, "name": a.get("name"), "kwargs": a.get("kwargs")}
                    for i, a in enumerate(pick.get("actions") or [])
                    if isinstance(a, dict)
                ],
                "outputs": pick.get("outputs"),
            }

        res[dom] = {
            "total_tasks": len(tasks),
            "actions_per_task": dist_stats(act_counts),
            "zero_action_policy_reject_tasks": zero_act,
            "conditional_or_branching_instruction_tasks": cond_tasks,
            "conditional_pct": round(100.0 * cond_tasks / max(len(tasks), 1), 1),
            "top_actions": action_names.most_common(8),
            "sample": sample,
        }
    return res


def main() -> None:
    stage_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(r"E:\tmp\phase2_stage")
    out_json = Path(sys.argv[2]) if len(sys.argv) > 2 else stage_dir / "long_horizon_extracts.json"

    print("[1/7] Analyzing SWE-Atlas-QnA raw tar.gz...", flush=True)
    swe_atlas = analyze_swe_atlas(stage_dir)
    print("[2/7] Analyzing SWE-Explore-Bench trajectories...", flush=True)
    swe_explore = analyze_swe_explore(stage_dir)
    print("[3/7] Analyzing SWE-bench_Pro V2 (default + hard)...", flush=True)
    swebench_pro = analyze_swebench_pro(stage_dir)
    print("[4/7] Analyzing FeatureBench (full: lv1 + lv2)...", flush=True)
    featurebench = analyze_featurebench(stage_dir)
    print("[5/7] Analyzing LoLBench (100 tasks)...", flush=True)
    lolbench = analyze_lolbench(stage_dir)
    print("[6/7] Analyzing BFCL v4 Multi-Turn (800 tasks)...", flush=True)
    bfcl = analyze_bfcl_multiturn(stage_dir)
    print("[7/7] Analyzing tau-bench (retail + airline)...", flush=True)
    tau = analyze_tau_bench(stage_dir)

    bundle = {
        "code_long_horizon": {
            "SWE-Atlas-QnA": swe_atlas,
            "SWE-Explore-Bench": swe_explore,
            "SWE-bench_Pro_V2": swebench_pro,
            "FeatureBench": featurebench,
            "LoLBench": lolbench,
        },
        "general_agent_long_horizon": {
            "BFCL_v4_MultiTurn": bfcl,
            "tau_bench": tau,
        },
    }
    out_json.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Saved Phase 2 decomposition extracts -> {out_json} ({out_json.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
