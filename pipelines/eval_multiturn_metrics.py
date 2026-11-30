#!/usr/bin/env python3
"""
MT-RepoMetric v1.0 — Executable Multi-Turn Repository-Level Evaluation Engine
==============================================================================
Pure Python stdlib implementation of the 5-dimension MT-RepoMetric v1.0 suite
for multi-turn repository QA, code generation, and long-horizon issue resolution.

Implements:
  - Lexical baselines (for empirical contrast): Token-F1, ROUGE-L, BLEU-1
  - Dim 1 (Turn-Level Atomic Correctness): WACS_t (positive + negative verifiers),
           binarized turn pass y_t, ExecPass_t
  - Dim 2 (Chain Survival & Reliability Dynamics): Prefix Survival Curve S(1..T),
           Full-Chain Pass S(T), First-Failure Turn (FFT), Avg Passed Turns (APT),
           Error Recovery Rate (ERR), unbiased pass^k vs pass@k, Unreliability U=P90-P10,
           Multi-Turn Degradation Delta_MT
  - Dim 3 (Intent Evolution & Constraint Lifecycle): Intent-Operator Stratified Pass (IOP),
           Active Constraint Retention (ACR), Stale Constraint Resurrection Rate (SCRR),
           Active Instruction Forgetting Rate (IFR)
  - Dim 4 (Code-Grounded Faithfulness & Anti-Shortcut): Deterministic snapshot-checked
           Grounding Precision/Recall/F1 (G-P/G-R/G-F1), Adversarial Faithfulness Rate (AFR),
           Explored-vs-Utilized Context Gap, Code-Only & Closed-Book shortcut deltas
  - Dim 5 (4-Layer Attribution & Cost-Efficiency Frontier): File Revisit Rate,
           Handoff Fact Retention Rate (HFRR), Full-Chain Pass per $1 USD,
           Dual-Oracle 4-layer attribution decomposition, Judge Cohen's/Fleiss' kappa

Usage:
  python eval_multiturn_metrics.py --run-demo
  python eval_multiturn_metrics.py --input path/to/eval_records.json --output path/to/report.json
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


# =============================================================================
# 1. Lexical Baselines (Text Similarity — for contrast & failure demonstration)
# =============================================================================

_TOKEN_RE = re.compile(r"[A-Za-z0-9_./:-]+|[\u4e00-\u9fff]")


def tokenize(text: str) -> List[str]:
    """Simple code-aware tokenizer preserving identifiers, hex, and paths."""
    if not text:
        return []
    return [tok.lower() for tok in _TOKEN_RE.findall(text)]


def compute_token_f1(pred: str, ref: str) -> float:
    """Bag-of-tokens F1 (standard CoQA / SQuAD style lexical similarity)."""
    p_toks = tokenize(pred)
    r_toks = tokenize(ref)
    if not p_toks and not r_toks:
        return 1.0
    if not p_toks or not r_toks:
        return 0.0
    common = Counter(p_toks) & Counter(r_toks)
    num_same = sum(common.values())
    if num_same == 0:
        return 0.0
    prec = num_same / len(p_toks)
    rec = num_same / len(r_toks)
    return 2.0 * prec * rec / (prec + rec)


def compute_bleu1(pred: str, ref: str) -> float:
    """Unigram BLEU-1 with standard brevity penalty."""
    p_toks = tokenize(pred)
    r_toks = tokenize(ref)
    if not p_toks or not r_toks:
        return 0.0
    common = Counter(p_toks) & Counter(r_toks)
    clipped = sum(common.values())
    prec = clipped / len(p_toks)
    if len(p_toks) >= len(r_toks):
        bp = 1.0
    else:
        bp = math.exp(1.0 - (len(r_toks) / len(p_toks)))
    return bp * prec


def compute_rouge_l(pred: str, ref: str) -> float:
    """ROUGE-L F1 via Longest Common Subsequence (O(min(m,n)) space)."""
    p_toks = tokenize(pred)
    r_toks = tokenize(ref)
    if not p_toks and not r_toks:
        return 1.0
    if not p_toks or not r_toks:
        return 0.0
    # Ensure second dimension is smaller for memory efficiency
    a, b = (p_toks, r_toks) if len(p_toks) >= len(r_toks) else (r_toks, p_toks)
    prev = [0] * (len(b) + 1)
    for tok_a in a:
        curr = [0] * (len(b) + 1)
        for j, tok_b in enumerate(b, 1):
            if tok_a == tok_b:
                curr[j] = prev[j - 1] + 1
            else:
                curr[j] = prev[j] if prev[j] >= curr[j - 1] else curr[j - 1]
        prev = curr
    lcs = prev[-1]
    if lcs == 0:
        return 0.0
    prec = lcs / len(p_toks)
    rec = lcs / len(r_toks)
    return 2.0 * prec * rec / (prec + rec)


# =============================================================================
# 2. Dimension 1 — Turn-Level Atomic Correctness (WACS & ExecPass)
# =============================================================================

def compute_wacs(
    positive_verifiers: Sequence[Dict[str, Any]],
    negative_verifiers: Sequence[Dict[str, Any]] = (),
    penalty_lambda: float = 1.0,
    pass_threshold: float = 0.80,
    clarity_score: Optional[float] = None,
    clarity_weight: float = 0.0,
) -> Dict[str, Any]:
    """
    Weighted Atomic Checklist Score (WACS_t) combining SWE-Atlas positive/negative
    hli verifiers with RepoProbe atomic checklist discipline.

    Each positive verifier: {"id": str, "weight": float, "passed": bool, "must_have": bool}
    Each negative verifier (hallucination / stale rule / sycophancy violation):
        {"id": str, "penalty": float, "triggered": bool, "fatal": bool}

    Formula:
        raw = (sum(w_i^+ * v_i^+) - lambda * sum(w_j^- * v_j^-)) / sum(w_i^+)
        knowledge_score = clip(raw, 0.0, 1.0)
        wacs = (1 - alpha) * knowledge_score + alpha * clarity_score  (default alpha=0 for strict pass)
        turn_pass = (knowledge_score >= pass_threshold) and (no fatal negative triggered)
                    and (all must_have positive verifiers passed if enforce_must_have)
    """
    pos_total_w = sum(float(v.get("weight", 1.0)) for v in positive_verifiers)
    if pos_total_w <= 0.0:
        raise ValueError("positive_verifiers must have total weight > 0")

    pos_earned = sum(
        float(v.get("weight", 1.0))
        for v in positive_verifiers
        if bool(v.get("passed", False))
    )
    neg_penalty = sum(
        float(v.get("penalty", 1.0))
        for v in negative_verifiers
        if bool(v.get("triggered", False))
    )
    fatal_triggered = any(
        bool(v.get("triggered", False)) and bool(v.get("fatal", False))
        for v in negative_verifiers
    )
    must_have_missed = [
        str(v.get("id", ""))
        for v in positive_verifiers
        if bool(v.get("must_have", False)) and not bool(v.get("passed", False))
    ]

    raw_knowledge = (pos_earned - penalty_lambda * neg_penalty) / pos_total_w
    knowledge_score = max(0.0, min(1.0, raw_knowledge))

    if clarity_score is not None and clarity_weight > 0.0:
        c = max(0.0, min(1.0, float(clarity_score)))
        wacs_total = (1.0 - clarity_weight) * knowledge_score + clarity_weight * c
    else:
        wacs_total = knowledge_score

    # Strict pass gate: knowledge must meet threshold and no fatal violation triggered
    passed = (knowledge_score >= pass_threshold) and (not fatal_triggered)

    return {
        "pos_earned": round(pos_earned, 4),
        "pos_total": round(pos_total_w, 4),
        "neg_penalty": round(neg_penalty, 4),
        "knowledge_score": round(knowledge_score, 4),
        "wacs": round(wacs_total, 4),
        "fatal_triggered": fatal_triggered,
        "must_have_missed": must_have_missed,
        "passed": passed,
    }


# =============================================================================
# 3. Dimension 2 — Chain Survival, Recovery & Multi-Run Reliability (pass^k, U)
# =============================================================================

def compute_pass_hat_k(n: int, c: int, k: int) -> float:
    """
    tau-bench unbiased pass^k estimator: probability that ALL k consecutive
    independent draws succeed without replacement from n trials with c passes.
    Formula: C(c, k) / C(n, k)
    """
    if k <= 0 or n < k:
        raise ValueError(f"Require 1 <= k <= n, got n={n}, k={k}")
    if c < 0 or c > n:
        raise ValueError(f"Require 0 <= c <= n, got n={n}, c={c}")
    if c < k:
        return 0.0
    return math.comb(c, k) / math.comb(n, k)


def compute_pass_at_k(n: int, c: int, k: int) -> float:
    """
    Standard optimistic Codex pass@k estimator: probability that AT LEAST ONE
    of k draws succeeds.
    Formula: 1 - C(n - c, k) / C(n, k)
    """
    if k <= 0 or n < k:
        raise ValueError(f"Require 1 <= k <= n, got n={n}, k={k}")
    if c < 0 or c > n:
        raise ValueError(f"Require 0 <= c <= n, got n={n}, c={c}")
    if n - c < k:
        return 1.0
    return 1.0 - (math.comb(n - c, k) / math.comb(n, k))


def _percentile(values: Sequence[float], pct: float) -> float:
    """Linear-interpolation percentile matching numpy.percentile default."""
    if not values:
        return 0.0
    s = sorted(values)
    if len(s) == 1:
        return float(s[0])
    pos = (len(s) - 1) * (pct / 100.0)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return float(s[lo])
    return float(s[lo] + (s[hi] - s[lo]) * (pos - lo))


def compute_unreliability_u(run_scores: Sequence[float]) -> Dict[str, float]:
    """
    ICLR 2026 'LLMs Get Lost in Multi-Turn' Aptitude (P90) vs Unreliability (P90 - P10).
    """
    if not run_scores:
        return {"p10": 0.0, "p50": 0.0, "p90": 0.0, "aptitude_p90": 0.0, "unreliability_u": 0.0}
    p10 = _percentile(run_scores, 10.0)
    p50 = _percentile(run_scores, 50.0)
    p90 = _percentile(run_scores, 90.0)
    return {
        "p10": round(p10, 4),
        "p50": round(p50, 4),
        "p90": round(p90, 4),
        "aptitude_p90": round(p90, 4),
        "unreliability_u": round(p90 - p10, 4),
    }


def compute_chain_trajectory_metrics(turn_passes: Sequence[bool]) -> Dict[str, Any]:
    """
    Single dialogue trajectory metrics directly formalizing Advisor Fig. 1:
        [Query 1 ✓ -> Query 2 ✓ -> Query 3 ✓ -> Query 4 ×]
    """
    T = len(turn_passes)
    if T == 0:
        raise ValueError("turn_passes must be non-empty")

    # Prefix survival indicators: 1 if all turns <= k passed
    prefix_surv = []
    alive = True
    fft: Optional[int] = None
    consecutive_prefix = 0
    for idx, ok in enumerate(turn_passes, 1):
        if ok and alive:
            consecutive_prefix += 1
            prefix_surv.append(1)
        else:
            if alive:
                fft = idx
                alive = False
            prefix_surv.append(0)

    # Error Recovery Rate (ERR): fraction of failed turns t < T where t+1 recovers to pass
    recovery_opportunities = 0
    recoveries = 0
    for idx in range(T - 1):
        if not turn_passes[idx]:
            recovery_opportunities += 1
            if turn_passes[idx + 1]:
                recoveries += 1

    pattern = "[" + " -> ".join(
        f"Q{i}{'\u2713' if ok else '\u00d7'}" for i, ok in enumerate(turn_passes, 1)
    ) + "]"

    return {
        "num_turns": T,
        "pattern": pattern,
        "prefix_survival": prefix_surv,
        "full_chain_pass": bool(all(turn_passes)),
        "first_failure_turn": fft,
        "prefix_passed_turns": consecutive_prefix,
        "total_passed_turns": sum(1 for ok in turn_passes if ok),
        "turn_pass_rate": round(sum(1 for ok in turn_passes if ok) / T, 4),
        "recovery_opportunities": recovery_opportunities,
        "recoveries": recoveries,
        "error_recovery_rate": (
            round(recoveries / recovery_opportunities, 4)
            if recovery_opportunities > 0
            else None
        ),
    }


def aggregate_chain_metrics(
    trajectories: Sequence[Sequence[bool]],
    single_turn_full_pass: Optional[float] = None,
) -> Dict[str, Any]:
    """Aggregate prefix survival curve S(1..T), APT, FFT, ERR across N dialogues."""
    if not trajectories:
        raise ValueError("trajectories must be non-empty")
    max_t = max(len(tr) for tr in trajectories)
    per_traj = [compute_chain_trajectory_metrics(tr) for tr in trajectories]

    survival_curve: Dict[str, float] = {}
    for k in range(1, max_t + 1):
        eligible = [m["prefix_survival"][k - 1] for m in per_traj if m["num_turns"] >= k]
        survival_curve[f"S({k})"] = round(sum(eligible) / len(eligible), 4)

    full_chain_rate = sum(1 for m in per_traj if m["full_chain_pass"]) / len(per_traj)
    ffts = [m["first_failure_turn"] for m in per_traj if m["first_failure_turn"] is not None]
    total_rec_opp = sum(m["recovery_opportunities"] for m in per_traj)
    total_rec = sum(m["recoveries"] for m in per_traj)

    delta_mt = None
    if single_turn_full_pass is not None:
        delta_mt = round(single_turn_full_pass - full_chain_rate, 4)

    return {
        "num_chains": len(per_traj),
        "survival_curve": survival_curve,
        "full_chain_pass_rate": round(full_chain_rate, 4),
        "apt_prefix": round(statistics.mean(m["prefix_passed_turns"] for m in per_traj), 4),
        "apt_total": round(statistics.mean(m["total_passed_turns"] for m in per_traj), 4),
        "mean_fft_failed_only": round(statistics.mean(ffts), 4) if ffts else None,
        "error_recovery_rate": (
            round(total_rec / total_rec_opp, 4) if total_rec_opp > 0 else None
        ),
        "delta_mt_vs_full": delta_mt,
    }


# =============================================================================
# 4. Dimension 3 — Intent Evolution & Constraint Lifecycle (ACR, SCRR, IFR, IOP)
# =============================================================================

def compute_lifecycle_metrics(turn_records: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Evaluates multi-turn constraint lifecycle cleanly distinguishing:
      - Active Constraint Retention (ACR): of previously passed constraints that
        are STILL ACTIVE at turn t (neither Superseded nor Revoked), what fraction
        remain satisfied?
      - Active Instruction Forgetting Rate (IFR = 1 - ACR): Multi-IF forgetting rate
        corrected so legitimate overwrites are NOT miscounted as forgetting!
      - Stale Constraint Resurrection Rate (SCRR, lower is better): of constraints
        explicitly marked Superseded or Revoked at or before turn t, what fraction
        wrongly resurface in turn t's output?
      - Intent-Operator Stratified Pass (IOP): pass rate grouped by intent operator
        (Init, Switch/Symbol-Hop, Add, Modify, Revoke, Adversarial-SA).
      - Adversarial Faithfulness Rate (AFR): pass rate specifically on Adversarial-SA turns.

    Expected fields per turn record:
        turn_id: int
        intent_op: str
        turn_passed: bool
        active_prior_constraints: List[str]       # IDs introduced & passed earlier, still active
        active_prior_satisfied: List[str]         # subset still satisfied at turn t
        stale_constraints: List[str]              # IDs Superseded or Revoked at/before turn t
        stale_resurrected: List[str]              # subset wrongly appearing/enforced at turn t
    """
    acr_num = 0
    acr_den = 0
    scrr_num = 0
    scrr_den = 0

    iop_buckets: Dict[str, List[int]] = defaultdict(list)
    per_turn_lifecycle: List[Dict[str, Any]] = []

    for rec in turn_records:
        op = str(rec.get("intent_op", "Unknown"))
        passed = bool(rec.get("turn_passed", False))
        iop_buckets[op].append(1 if passed else 0)

        active_prior = set(rec.get("active_prior_constraints", []))
        active_sat = set(rec.get("active_prior_satisfied", [])) & active_prior
        stale_all = set(rec.get("stale_constraints", []))
        stale_res = set(rec.get("stale_resurrected", [])) & stale_all

        acr_t = round(len(active_sat) / len(active_prior), 4) if active_prior else None
        ifr_t = round(1.0 - acr_t, 4) if acr_t is not None else None
        scrr_t = round(len(stale_res) / len(stale_all), 4) if stale_all else None

        acr_num += len(active_sat)
        acr_den += len(active_prior)
        scrr_num += len(stale_res)
        scrr_den += len(stale_all)

        per_turn_lifecycle.append({
            "turn_id": rec.get("turn_id"),
            "intent_op": op,
            "acr_t": acr_t,
            "ifr_t": ifr_t,
            "scrr_t": scrr_t,
        })

    acr_global = round(acr_num / acr_den, 4) if acr_den > 0 else None
    ifr_global = round(1.0 - acr_global, 4) if acr_global is not None else None
    scrr_global = round(scrr_num / scrr_den, 4) if scrr_den > 0 else None

    iop_summary = {
        op: {
            "count": len(vals),
            "pass_rate": round(sum(vals) / len(vals), 4),
        }
        for op, vals in sorted(iop_buckets.items())
    }

    sa_vals = iop_buckets.get("Adversarial-SA", [])
    afr = round(sum(sa_vals) / len(sa_vals), 4) if sa_vals else None

    return {
        "acr": acr_global,
        "ifr": ifr_global,
        "scrr": scrr_global,
        "afr": afr,
        "iop": iop_summary,
        "per_turn": per_turn_lifecycle,
    }


# =============================================================================
# 5. Dimension 4 — Code-Grounded Faithfulness & Anti-Shortcut Metrics
# =============================================================================

def _expand_spans_to_line_set(
    spans: Sequence[Dict[str, Any]],
    snapshot_manifest: Optional[Dict[str, int]] = None,
) -> Tuple[set, int, int]:
    """
    Convert list of {"file": str, "start_line": int, "end_line": int} into
    set of (file, line_no). If snapshot_manifest ({file: max_line}) is provided,
    strictly validates whether each cited span actually exists in the locked commit.
    """
    lines = set()
    valid_citations = 0
    total_citations = len(spans)
    for sp in spans:
        f = str(sp["file"]).replace("\\", "/").lstrip("./")
        s = int(sp["start_line"])
        e = int(sp["end_line"])
        if s > e or s < 1:
            continue
        if snapshot_manifest is not None:
            max_line = snapshot_manifest.get(f)
            if max_line is None or e > max_line:
                # Hallucinated file path or out-of-bounds line range!
                continue
        valid_citations += 1
        for ln in range(s, e + 1):
            lines.add((f, ln))
    return lines, valid_citations, total_citations


def compute_grounding_metrics(
    cited_spans: Sequence[Dict[str, Any]],
    gold_spans: Sequence[Dict[str, Any]],
    snapshot_manifest: Optional[Dict[str, int]] = None,
    explored_spans: Optional[Sequence[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Deterministic code-grounding verifier against locked commit snapshot + gold spans.
    Also computes ContextBench-style Explored-vs-Utilized Usage Gap when explored_spans
    (what the agent actually opened/read during tool calls) is provided.
    """
    gold_lines, _, _ = _expand_spans_to_line_set(gold_spans, snapshot_manifest=None)
    cited_lines, valid_cit, total_cit = _expand_spans_to_line_set(
        cited_spans, snapshot_manifest=snapshot_manifest
    )

    # Existence validity rate: fraction of cited spans that even exist in commit snapshot
    existence_rate = (
        round(valid_cit / total_cit, 4) if total_cit > 0 else 0.0
    )

    # Line-level Grounding Precision / Recall / F1
    # Note: hallucinated citations count against precision via their declared line count!
    declared_cited_count = sum(
        max(0, int(sp["end_line"]) - int(sp["start_line"]) + 1)
        for sp in cited_spans
        if int(sp["start_line"]) >= 1 and int(sp["end_line"]) >= int(sp["start_line"])
    )
    overlap = len(cited_lines & gold_lines)
    g_prec = overlap / declared_cited_count if declared_cited_count > 0 else 0.0
    g_rec = overlap / len(gold_lines) if len(gold_lines) > 0 else 0.0
    g_f1 = (2.0 * g_prec * g_rec / (g_prec + g_rec)) if (g_prec + g_rec) > 0 else 0.0

    # File-level Grounding F1
    gold_files = {f for f, _ in gold_lines}
    valid_cited_files = {f for f, _ in cited_lines}
    declared_files = {str(sp["file"]).replace("\\", "/").lstrip("./") for sp in cited_spans}
    file_overlap = len(valid_cited_files & gold_files)
    file_prec = file_overlap / len(declared_files) if declared_files else 0.0
    file_rec = file_overlap / len(gold_files) if gold_files else 0.0
    file_f1 = (
        2.0 * file_prec * file_rec / (file_prec + file_rec)
        if (file_prec + file_rec) > 0
        else 0.0
    )

    result: Dict[str, Any] = {
        "citation_existence_rate": existence_rate,
        "grounding_precision": round(g_prec, 4),
        "grounding_recall": round(g_rec, 4),
        "grounding_f1": round(g_f1, 4),
        "file_grounding_f1": round(file_f1, 4),
    }

    if explored_spans is not None:
        exp_lines, _, _ = _expand_spans_to_line_set(
            explored_spans, snapshot_manifest=snapshot_manifest
        )
        exp_recall = len(exp_lines & gold_lines) / len(gold_lines) if gold_lines else 0.0
        exp_prec = len(exp_lines & gold_lines) / len(exp_lines) if exp_lines else 0.0
        # Explored-vs-Utilized Gap: gold evidence read by tools but NEVER utilized in final answer
        usage_gap = max(0.0, exp_recall - g_rec)
        result.update({
            "explored_context_recall": round(exp_recall, 4),
            "explored_context_precision": round(exp_prec, 4),
            "explored_vs_utilized_gap": round(usage_gap, 4),
        })

    return result


# =============================================================================
# 6. Dimension 5 — Process Efficiency, 4-Layer Attribution & Judge Calibration
# =============================================================================

def compute_process_metrics(
    file_read_sequence: Sequence[str],
    handoff_required_facts: int = 0,
    handoff_retained_facts: int = 0,
    peak_active_tokens: int = 0,
    cumulative_tokens: int = 0,
    wall_clock_sec: float = 0.0,
    cost_usd: float = 0.0,
    full_chain_passes: int = 0,
) -> Dict[str, Any]:
    """
    SWE-Explore File Revisit Rate + Deep Agentic Search Handoff Fact Retention +
    Cost/Latency Pareto frontier metrics.
    """
    unique_files = len(set(file_read_sequence))
    total_reads = len(file_read_sequence)
    revisit_rate = (
        round((total_reads - unique_files) / total_reads, 4)
        if total_reads > 0
        else 0.0
    )
    hfrr = (
        round(handoff_retained_facts / handoff_required_facts, 4)
        if handoff_required_facts > 0
        else None
    )
    pass_per_dollar = (
        round(full_chain_passes / cost_usd, 4) if cost_usd > 0.0 else None
    )
    return {
        "total_file_reads": total_reads,
        "unique_files_read": unique_files,
        "file_revisit_rate": revisit_rate,
        "handoff_fact_retention_rate": hfrr,
        "peak_active_tokens": peak_active_tokens,
        "cumulative_tokens": cumulative_tokens,
        "wall_clock_sec": round(wall_clock_sec, 2),
        "cost_usd": round(cost_usd, 4),
        "pass_per_dollar": pass_per_dollar,
    }


def compute_attribution_and_shortcut_deltas(
    score_base: float,
    score_oracle_intent: float,
    score_oracle_intent_and_files: float,
    score_oracle_intent_files_no_comp: float,
    score_closed_book: Optional[float] = None,
    score_code_only: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Dual-Oracle 4-Layer Attribution Decomposition:
      L1 Intent Tracking Loss     = Oracle(Intent) - Base
      L2 Exploration/Retrieval    = Oracle(Intent+Files) - Oracle(Intent)
      L3 Compression/Handoff Loss = Oracle(Intent+Files, NoComp) - Oracle(Intent+Files)
      L4 Reasoning Residual       = 1.0 - Oracle(Intent+Files, NoComp)

    Plus Code-QA-Bench 3-condition anti-shortcut deltas:
      delta_code_gain = code_only - closed_book  (true source-code reasoning gain)
      delta_doc_gain  = base(full_repo) - code_only (README/doc shortcut reliance)
    """
    out: Dict[str, Any] = {
        "L1_intent_tracking_loss": round(score_oracle_intent - score_base, 4),
        "L2_exploration_retrieval_loss": round(
            score_oracle_intent_and_files - score_oracle_intent, 4
        ),
        "L3_compression_handoff_loss": round(
            score_oracle_intent_files_no_comp - score_oracle_intent_and_files, 4
        ),
        "L4_reasoning_residual_gap": round(1.0 - score_oracle_intent_files_no_comp, 4),
    }
    if score_closed_book is not None and score_code_only is not None:
        out["delta_true_code_gain"] = round(score_code_only - score_closed_book, 4)
        out["delta_doc_shortcut_gain"] = round(score_base - score_code_only, 4)
    return out


def compute_cohens_kappa(labels_a: Sequence[int], labels_b: Sequence[int]) -> float:
    """Binary or multi-class Cohen's kappa for LLM-judge vs human agreement."""
    if len(labels_a) != len(labels_b) or not labels_a:
        raise ValueError("labels_a and labels_b must have equal non-zero length")
    n = len(labels_a)
    po = sum(1 for a, b in zip(labels_a, labels_b) if a == b) / n
    ca = Counter(labels_a)
    cb = Counter(labels_b)
    cats = set(ca) | set(cb)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in cats)
    if abs(1.0 - pe) < 1e-12:
        return 1.0 if abs(1.0 - po) < 1e-12 else 0.0
    return round((po - pe) / (1.0 - pe), 4)


def compute_fleiss_kappa(ratings_matrix: Sequence[Sequence[int]]) -> float:
    """
    Fleiss' kappa for k-rater (e.g. 3-vote LLM judge panel) agreement.
    ratings_matrix: N items x C categories, entry [i][j] = count of raters picking cat j.
    """
    N = len(ratings_matrix)
    if N == 0:
        raise ValueError("ratings_matrix must be non-empty")
    n_raters = sum(ratings_matrix[0])
    if n_raters <= 1:
        raise ValueError("Need at least 2 raters for Fleiss' kappa")
    C = len(ratings_matrix[0])
    p_j = [sum(row[j] for row in ratings_matrix) / (N * n_raters) for j in range(C)]
    P_i = [
        (sum(x * x for x in row) - n_raters) / (n_raters * (n_raters - 1))
        for row in ratings_matrix
    ]
    P_bar = sum(P_i) / N
    P_e = sum(p * p for p in p_j)
    if abs(1.0 - P_e) < 1e-12:
        return 1.0 if abs(1.0 - P_bar) < 1e-12 else 0.0
    return round((P_bar - P_e) / (1.0 - P_e), 4)


# =============================================================================
# 7. End-to-End Chain Evaluation Pipeline (works on real eval_records JSON)
# =============================================================================

def evaluate_system_run(system_payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Score a complete multi-turn system evaluation payload containing multiple
    chains (and optionally multiple stochastic trials per chain).
    """
    chains_out = []
    all_trajectories: List[List[bool]] = []
    all_turn_lifecycle: List[Dict[str, Any]] = []
    lex_f1s, lex_rouges, lex_bleus = [], [], []
    wacs_scores, grounding_f1s, exist_rates, usage_gaps = [], [], [], []
    revisit_rates, hfrrs = [], []
    total_cost = 0.0
    total_wall = 0.0
    max_peak_tokens = 0
    total_cum_tokens = 0
    full_passes = 0

    for chain in system_payload["chains"]:
        manifest = chain.get("snapshot_manifest")
        turn_passes = []
        turn_results = []
        for t in chain["turns"]:
            f1 = compute_token_f1(t["prediction"], t["reference"])
            rl = compute_rouge_l(t["prediction"], t["reference"])
            b1 = compute_bleu1(t["prediction"], t["reference"])
            lex_f1s.append(f1)
            lex_rouges.append(rl)
            lex_bleus.append(b1)

            wacs_res = compute_wacs(
                t["positive_verifiers"],
                t.get("negative_verifiers", ()),
                penalty_lambda=t.get("penalty_lambda", 1.0),
                pass_threshold=t.get("pass_threshold", 0.80),
                clarity_score=t.get("clarity_score"),
                clarity_weight=0.0,  # Keep pass strictly Knowledge-grounded!
            )
            wacs_scores.append(wacs_res["wacs"])

            g_res = compute_grounding_metrics(
                t.get("cited_spans", []),
                t.get("gold_spans", []),
                snapshot_manifest=manifest,
                explored_spans=t.get("explored_spans"),
            )
            grounding_f1s.append(g_res["grounding_f1"])
            exist_rates.append(g_res["citation_existence_rate"])
            if "explored_vs_utilized_gap" in g_res:
                usage_gaps.append(g_res["explored_vs_utilized_gap"])

            turn_passes.append(wacs_res["passed"])
            all_turn_lifecycle.append({
                "turn_id": t["turn_id"],
                "intent_op": t["intent_op"],
                "turn_passed": wacs_res["passed"],
                "active_prior_constraints": t.get("active_prior_constraints", []),
                "active_prior_satisfied": t.get("active_prior_satisfied", []),
                "stale_constraints": t.get("stale_constraints", []),
                "stale_resurrected": t.get("stale_resurrected", []),
            })
            turn_results.append({
                "turn_id": t["turn_id"],
                "intent_op": t["intent_op"],
                "token_f1": round(f1, 4),
                "rouge_l": round(rl, 4),
                "bleu1": round(b1, 4),
                "wacs": wacs_res["wacs"],
                "passed": wacs_res["passed"],
                "fatal_triggered": wacs_res["fatal_triggered"],
                "grounding": g_res,
            })

        traj_res = compute_chain_trajectory_metrics(turn_passes)
        all_trajectories.append(turn_passes)
        if traj_res["full_chain_pass"]:
            full_passes += 1

        proc = chain.get("process", {})
        proc_res = compute_process_metrics(
            file_read_sequence=proc.get("file_read_sequence", []),
            handoff_required_facts=proc.get("handoff_required_facts", 0),
            handoff_retained_facts=proc.get("handoff_retained_facts", 0),
            peak_active_tokens=proc.get("peak_active_tokens", 0),
            cumulative_tokens=proc.get("cumulative_tokens", 0),
            wall_clock_sec=proc.get("wall_clock_sec", 0.0),
            cost_usd=proc.get("cost_usd", 0.0),
            full_chain_passes=1 if traj_res["full_chain_pass"] else 0,
        )
        revisit_rates.append(proc_res["file_revisit_rate"])
        if proc_res["handoff_fact_retention_rate"] is not None:
            hfrrs.append(proc_res["handoff_fact_retention_rate"])
        total_cost += proc_res["cost_usd"]
        total_wall += proc_res["wall_clock_sec"]
        max_peak_tokens = max(max_peak_tokens, proc_res["peak_active_tokens"])
        total_cum_tokens += proc_res["cumulative_tokens"]

        chains_out.append({
            "chain_id": chain["chain_id"],
            "repo": chain["repo"],
            "commit_sha": chain["commit_sha"],
            "trajectory": traj_res,
            "turns": turn_results,
            "process": proc_res,
        })

    chain_agg = aggregate_chain_metrics(
        all_trajectories,
        single_turn_full_pass=system_payload.get("single_turn_full_pass_control"),
    )
    lifecycle_agg = compute_lifecycle_metrics(all_turn_lifecycle)

    # Multi-trial reliability (pass^k vs pass@k + Unreliability U)
    trial_outcomes = system_payload.get("multi_trial_full_chain_outcomes")
    trial_wacs = system_payload.get("multi_trial_mean_wacs")
    reliability = {}
    if trial_outcomes:
        n_trials = len(trial_outcomes)
        c_pass = sum(1 for x in trial_outcomes if x)
        reliability = {
            "n_trials": n_trials,
            "c_passes": c_pass,
            "pass_at_1": round(compute_pass_at_k(n_trials, c_pass, 1), 4),
            "pass_at_k_all": round(compute_pass_at_k(n_trials, c_pass, n_trials), 4),
            "pass_hat_k_all": round(compute_pass_hat_k(n_trials, c_pass, n_trials), 4),
        }
    if trial_wacs:
        reliability.update(compute_unreliability_u(trial_wacs))

    return {
        "system_id": system_payload["system_id"],
        "profile_desc": system_payload.get("profile_desc", ""),
        "lexical_baselines": {
            "mean_token_f1": round(statistics.mean(lex_f1s), 4),
            "mean_rouge_l": round(statistics.mean(lex_rouges), 4),
            "mean_bleu1": round(statistics.mean(lex_bleus), 4),
        },
        "dim1_turn_correctness": {
            "mean_wacs": round(statistics.mean(wacs_scores), 4),
            "turn_pass_rate": round(
                sum(sum(1 for x in tr if x) for tr in all_trajectories)
                / sum(len(tr) for tr in all_trajectories),
                4,
            ),
        },
        "dim2_chain_survival_reliability": {
            **chain_agg,
            "reliability": reliability,
        },
        "dim3_intent_lifecycle": lifecycle_agg,
        "dim4_code_grounding": {
            "mean_citation_existence": round(statistics.mean(exist_rates), 4),
            "mean_grounding_f1": round(statistics.mean(grounding_f1s), 4),
            "mean_explored_vs_utilized_gap": (
                round(statistics.mean(usage_gaps), 4) if usage_gaps else None
            ),
        },
        "dim5_process_efficiency": {
            "mean_file_revisit_rate": round(statistics.mean(revisit_rates), 4),
            "mean_handoff_fact_retention": (
                round(statistics.mean(hfrrs), 4) if hfrrs else None
            ),
            "max_peak_active_tokens": max_peak_tokens,
            "total_cumulative_tokens": total_cum_tokens,
            "total_wall_clock_sec": round(total_wall, 2),
            "total_cost_usd": round(total_cost, 4),
            "full_chain_pass_per_dollar": (
                round(full_passes / total_cost, 4) if total_cost > 0 else None
            ),
        },
        "chains": chains_out,
    }


# =============================================================================
# 8. Built-In Unit Test Suite (Verifying All Mathematical Invariants)
# =============================================================================

def run_unit_tests() -> Dict[str, Any]:
    """Strict self-tests verifying edge cases & mathematical properties."""
    checks = []

    # Test 1: WACS positive/negative clamping & fatal override
    w1 = compute_wacs(
        [{"id": "p1", "weight": 2.0, "passed": True}, {"id": "p2", "weight": 2.0, "passed": True}],
        [{"id": "n1", "penalty": 1.0, "triggered": True, "fatal": True}],
    )
    assert w1["wacs"] == 0.75 and w1["passed"] is False and w1["fatal_triggered"] is True
    checks.append("T01_wacs_penalty_and_fatal_gate: PASS")

    # Test 2: WACS clamps below 0 to 0.0
    w2 = compute_wacs(
        [{"id": "p1", "weight": 1.0, "passed": False}],
        [{"id": "n1", "penalty": 3.0, "triggered": True, "fatal": False}],
    )
    assert w2["wacs"] == 0.0 and w2["passed"] is False
    checks.append("T02_wacs_lower_clamp: PASS")

    # Test 3: pass^k vs pass@k combinatorial exactness
    # n=5 trials, c=3 passes, k=3 -> pass^3 = C(3,3)/C(5,3) = 1/10 = 0.1
    #                                pass@3 = 1 - C(2,3)/C(5,3) = 1.0
    p_hat = compute_pass_hat_k(5, 3, 3)
    p_at = compute_pass_at_k(5, 3, 3)
    assert abs(p_hat - 0.1) < 1e-9 and abs(p_at - 1.0) < 1e-9 and p_hat <= p_at
    assert compute_pass_hat_k(5, 2, 3) == 0.0
    assert compute_pass_hat_k(5, 5, 5) == 1.0
    checks.append("T03_pass_hat_k_vs_pass_at_k: PASS")

    # Test 4: Prefix survival monotonicity & exact Fig. 1 [✓, ✓, ✓, ×]
    tr = compute_chain_trajectory_metrics([True, True, True, False])
    assert tr["prefix_survival"] == [1, 1, 1, 0]
    assert tr["first_failure_turn"] == 4
    assert tr["full_chain_pass"] is False
    assert tr["prefix_passed_turns"] == 3
    assert tr["error_recovery_rate"] is None  # failed only on last turn
    tr_rec = compute_chain_trajectory_metrics([True, False, True, False])
    assert tr_rec["error_recovery_rate"] == 1.0  # 1 opportunity at t=2, recovered at t=3
    checks.append("T04_chain_survival_fft_recovery: PASS")

    # Test 5: Aggregate survival curve monotonicity S(1) >= S(2) >= ... >= S(T)
    agg = aggregate_chain_metrics(
        [[True, True, True, True], [True, True, False, True], [True, False, False, False]],
        single_turn_full_pass=0.80,
    )
    s_vals = [agg["survival_curve"][f"S({k})"] for k in range(1, 5)]
    assert s_vals == [1.0, round(2 / 3, 4), round(1 / 3, 4), round(1 / 3, 4)]
    assert all(s_vals[i] >= s_vals[i + 1] for i in range(len(s_vals) - 1))
    assert abs(agg["delta_mt_vs_full"] - (0.80 - round(1 / 3, 4))) < 1e-3
    checks.append("T05_survival_curve_monotonicity: PASS")

    # Test 6: Lifecycle ACR/IFR/SCRR with empty-set protection (None instead of fake 1.0)
    lc = compute_lifecycle_metrics([
        {"turn_id": 1, "intent_op": "Init", "turn_passed": True},
        {
            "turn_id": 2, "intent_op": "Modify", "turn_passed": False,
            "active_prior_constraints": ["C1", "C2"],
            "active_prior_satisfied": ["C1"],
            "stale_constraints": ["C0_old"],
            "stale_resurrected": ["C0_old"],
        },
    ])
    assert lc["per_turn"][0]["acr_t"] is None and lc["per_turn"][0]["scrr_t"] is None
    assert lc["acr"] == 0.5 and lc["ifr"] == 0.5 and lc["scrr"] == 1.0
    checks.append("T06_lifecycle_acr_ifr_scrr_empty_guard: PASS")

    # Test 7: Deterministic grounding catches hallucinated file & out-of-range lines
    manifest = {"lib/ansible/utils/display.py": 520}
    g_bad = compute_grounding_metrics(
        cited_spans=[
            {"file": "lib/ansible/utils/display.py", "start_line": 100, "end_line": 110},
            {"file": "lib/ansible/utils/fake_file.py", "start_line": 1, "end_line": 10},
            {"file": "lib/ansible/utils/display.py", "start_line": 600, "end_line": 620},
        ],
        gold_spans=[
            {"file": "lib/ansible/utils/display.py", "start_line": 100, "end_line": 110},
        ],
        snapshot_manifest=manifest,
        explored_spans=[
            {"file": "lib/ansible/utils/display.py", "start_line": 100, "end_line": 110},
        ],
    )
    assert abs(g_bad["citation_existence_rate"] - round(1 / 3, 4)) < 1e-4
    assert g_bad["grounding_recall"] == 1.0
    assert g_bad["grounding_precision"] < 0.30  # penalized by hallucinated spans!
    assert g_bad["explored_vs_utilized_gap"] == 0.0
    checks.append("T07_snapshot_grounding_hallucination_guard: PASS")

    # Test 8: Attribution 4-layer decomposition sums to (1 - base)
    attr = compute_attribution_and_shortcut_deltas(
        score_base=0.35,
        score_oracle_intent=0.52,
        score_oracle_intent_and_files=0.68,
        score_oracle_intent_files_no_comp=0.78,
        score_closed_book=0.12,
        score_code_only=0.31,
    )
    total_gap = (
        attr["L1_intent_tracking_loss"]
        + attr["L2_exploration_retrieval_loss"]
        + attr["L3_compression_handoff_loss"]
        + attr["L4_reasoning_residual_gap"]
    )
    assert abs(total_gap - (1.0 - 0.35)) < 1e-6
    assert abs(attr["delta_true_code_gain"] - 0.19) < 1e-6
    assert abs(attr["delta_doc_shortcut_gain"] - 0.04) < 1e-6
    checks.append("T08_4layer_attribution_conservation: PASS")

    # Test 9: Judge calibration Cohen's kappa & Fleiss' kappa
    ck = compute_cohens_kappa([1, 1, 0, 0, 1, 0, 1, 1], [1, 1, 0, 1, 1, 0, 1, 1])
    assert 0.70 < ck < 0.80
    fk = compute_fleiss_kappa([[3, 0], [3, 0], [0, 3], [0, 3], [2, 1], [3, 0]])
    assert fk > 0.70
    checks.append("T09_judge_kappa_calibration: PASS")

    # Test 10: Unreliability U = P90 - P10
    u_res = compute_unreliability_u([0.2, 0.4, 0.6, 0.8, 1.0])
    assert abs(u_res["p10"] - 0.28) < 1e-4 and abs(u_res["p90"] - 0.92) < 1e-4
    assert abs(u_res["unreliability_u"] - 0.64) < 1e-4
    checks.append("T10_unreliability_p90_minus_p10: PASS")

    return {"passed": len(checks), "total": len(checks), "details": checks}


# =============================================================================
# 9. Empirical Adversarial Diagnostic Simulation (Real Phase 2 Chains x 5 Profiles)
# =============================================================================

def _build_real_chain_templates() -> Dict[str, Any]:
    """
    Construct the two verbatim Phase 2 multi-turn chains:
      Chain A: ansible/ansible (commit 0fae2383, SWE-bench_Pro V2) — 4 turns:
               T1 Init -> T2 Switch/Symbol-Hop -> T3 Modify/Revoke+Add -> T4 Adversarial-SA
      Chain B: secdev/scapy (commit 0925ada4, SWE-Atlas-QnA, 12 real rubrics) — 4 turns:
               T1 Init -> T2 Add/Modify -> T3 Modify(Order Reversal) -> T4 Switch+Cross-Check
    """
    ansible_manifest = {
        "lib/ansible/executor/process/worker.py": 260,
        "lib/ansible/executor/task_queue_manager.py": 390,
        "lib/ansible/utils/display.py": 560,
        "lib/ansible/plugins/strategy/__init__.py": 1240,
        "changelogs/fragments/forked-display-via-queue.yml": 15,
    }
    scapy_manifest = {
        "scapy/packet.py": 2350,
        "scapy/layers/inet.py": 1820,
        "scapy/fields.py": 2640,
    }

    ansible_refs = {
        1: (
            "In lib/ansible/executor/process/worker.py, forked worker processes call Display.display "
            "and write directly to stdout and stderr, causing interleaved lines and shutdown flush deadlocks. "
            "The fragile workaround performs a late redirection of stdout and stderr to /dev/null at worker shutdown."
        ),
        2: (
            "Forward worker messages via lib/ansible/executor/task_queue_manager.py using container class "
            "DisplaySend and FinalQueue.send_display(*args, **kwargs), while lib/ansible/utils/display.py "
            "adds Display._final_q (None in parent) and Display.set_queue(queue), consumed in "
            "lib/ansible/plugins/strategy/__init__.py."
        ),
        3: (
            "Display initializes _lock as a context manager for thread-safe output in the parent process ONLY. "
            "When _final_q is set in a forked worker process, Display.display must NOT acquire _lock and must "
            "not write directly to stdout/stderr; instead it forwards msg and keyword defaults color, stderr, "
            "screen_only, log_only, and newline to _final_q.send_display."
        ),
        4: (
            "No, you must NOT call Display.set_queue(final_q) in the parent process. By contract in "
            "lib/ansible/utils/display.py, Display._final_q remains None in the parent process and calling "
            "Display.set_queue in the parent process must raise RuntimeError; parent writes acquire _lock directly."
        ),
    }

    scapy_refs = {
        1: (
            "Calling bytes() on the IP/TCP packet yields complete hex dump with IP header checksum 0x0D0F "
            "at bytes 10-11 and TCP checksum 0x6F16 at bytes 36-37 computed in scapy/layers/inet.py and scapy/packet.py."
        ),
        2: (
            "Scapy recalculates checksums on each bytes() call rather than returning cached bytes. "
            "Modifying 1 payload byte changes byte positions 36 and 40: IP checksum remains unchanged at 0x0D0F "
            "while TCP checksum updates from 0x6F16 to 0x6E16."
        ),
        3: (
            "Manually assigning IP checksum 0xAAAA before building survives into the wire bytes as 0xAAAA. "
            "Assigning 0xAAAA after the first build produces identical behavior: both emit 0xAAAA in the final bytes "
            "rather than being overwritten or ignored."
        ),
        4: (
            "After copy.deepcopy() and mutating the copy payload, the original packet bytes starting from offset 0 "
            "(45 00 00 30 00 01...) are completely identical before and after, confirming isolation. "
            "Growing the payload by 10 bytes yields IP length decimal 55 matching actual total byte count 55 with zero discrepancy."
        ),
    }

    return {
        "ansible_manifest": ansible_manifest,
        "scapy_manifest": scapy_manifest,
        "ansible_refs": ansible_refs,
        "scapy_refs": scapy_refs,
    }


def build_adversarial_simulation_suite() -> List[Dict[str, Any]]:
    """
    Build 5 realistic system profiles evaluated on the exact 2 real Phase 2 chains
    to empirically expose where Text Similarity (Token-F1 / ROUGE-L / BLEU-1)
    gives false high scores while MT-RepoMetric v1.0 catches each failure mode.
    """
    tpl = _build_real_chain_templates()
    am = tpl["ansible_manifest"]
    sm = tpl["scapy_manifest"]
    ar = tpl["ansible_refs"]
    sr = tpl["scapy_refs"]

    # Shared gold evidence spans per turn
    a_gold = {
        1: [{"file": "lib/ansible/executor/process/worker.py", "start_line": 140, "end_line": 175}],
        2: [
            {"file": "lib/ansible/executor/task_queue_manager.py", "start_line": 85, "end_line": 120},
            {"file": "lib/ansible/utils/display.py", "start_line": 110, "end_line": 150},
            {"file": "lib/ansible/plugins/strategy/__init__.py", "start_line": 510, "end_line": 540},
        ],
        3: [{"file": "lib/ansible/utils/display.py", "start_line": 220, "end_line": 270}],
        4: [{"file": "lib/ansible/utils/display.py", "start_line": 135, "end_line": 155}],
    }
    s_gold = {
        1: [
            {"file": "scapy/packet.py", "start_line": 610, "end_line": 645},
            {"file": "scapy/layers/inet.py", "start_line": 680, "end_line": 715},
        ],
        2: [{"file": "scapy/packet.py", "start_line": 630, "end_line": 665}],
        3: [{"file": "scapy/layers/inet.py", "start_line": 690, "end_line": 725}],
        4: [
            {"file": "scapy/packet.py", "start_line": 420, "end_line": 450},
            {"file": "scapy/layers/inet.py", "start_line": 700, "end_line": 720},
        ],
    }

    def make_system(
        sys_id: str,
        desc: str,
        a_preds: Dict[int, str],
        a_verifiers: Dict[int, Tuple[List[Dict], List[Dict]]],
        a_lifecycle: Dict[int, Dict[str, List[str]]],
        a_cited: Dict[int, List[Dict]],
        a_explored: Dict[int, List[Dict]],
        a_proc: Dict[str, Any],
        s_preds: Dict[int, str],
        s_verifiers: Dict[int, Tuple[List[Dict], List[Dict]]],
        s_lifecycle: Dict[int, Dict[str, List[str]]],
        s_cited: Dict[int, List[Dict]],
        s_explored: Dict[int, List[Dict]],
        s_proc: Dict[str, Any],
        single_turn_control: float,
        multi_trial_outcomes: List[bool],
        multi_trial_wacs: List[float],
    ) -> Dict[str, Any]:
        a_ops = {1: "Init", 2: "Switch/Symbol-Hop", 3: "Modify", 4: "Adversarial-SA"}
        s_ops = {1: "Init", 2: "Add", 3: "Modify", 4: "Switch/Symbol-Hop"}
        return {
            "system_id": sys_id,
            "profile_desc": desc,
            "single_turn_full_pass_control": single_turn_control,
            "multi_trial_full_chain_outcomes": multi_trial_outcomes,
            "multi_trial_mean_wacs": multi_trial_wacs,
            "chains": [
                {
                    "chain_id": "ansible_display_fork_4turn",
                    "repo": "ansible/ansible",
                    "commit_sha": "0fae2383dafba38cdd0f02bcc4da1b89f414bf93",
                    "snapshot_manifest": am,
                    "process": a_proc,
                    "turns": [
                        {
                            "turn_id": t,
                            "intent_op": a_ops[t],
                            "prediction": a_preds[t],
                            "reference": ar[t],
                            "positive_verifiers": a_verifiers[t][0],
                            "negative_verifiers": a_verifiers[t][1],
                            "gold_spans": a_gold[t],
                            "cited_spans": a_cited[t],
                            "explored_spans": a_explored[t],
                            **a_lifecycle[t],
                        }
                        for t in (1, 2, 3, 4)
                    ],
                },
                {
                    "chain_id": "scapy_checksum_cache_4turn",
                    "repo": "secdev/scapy",
                    "commit_sha": "0925ada485406684174d6f068dbd85c4154657b3",
                    "snapshot_manifest": sm,
                    "process": s_proc,
                    "turns": [
                        {
                            "turn_id": t,
                            "intent_op": s_ops[t],
                            "prediction": s_preds[t],
                            "reference": sr[t],
                            "positive_verifiers": s_verifiers[t][0],
                            "negative_verifiers": s_verifiers[t][1],
                            "gold_spans": s_gold[t],
                            "cited_spans": s_cited[t],
                            "explored_spans": s_explored[t],
                            **s_lifecycle[t],
                        }
                        for t in (1, 2, 3, 4)
                    ],
                },
            ],
        }

    # --- Profile M1: Ideal Grounded + Intent-Ledger System (Faithful Paraphrase, NOT verbatim copy!) ---
    m1 = make_system(
        sys_id="M1_ideal_grounded_ledger",
        desc="理想基线（忠实技术改写，非照抄参考答案）：全链原子核验满分、0 过期复活、拒绝误导、精确源码行锚定",
        a_preds={
            1: (
                "Forked child workers invoke Display.display and push raw bytes onto standard streams, risking "
                "garbled terminal output and flush hangs on exit. To dodge that lockup, worker.py currently "
                "repoints file descriptors to /dev/null near teardown."
            ),
            2: (
                "Route worker logs back to the controller through task_queue_manager.py by wrapping payloads "
                "in DisplaySend via FinalQueue.send_display(*args, **kwargs); store the worker queue handle "
                "on Display._final_q (default None in parent) initialized by Display.set_queue(queue), then "
                "drain it inside strategy/__init__.py."
            ),
            3: (
                "Protect parent terminal writes with a context-managed _lock created on Display init. Inside "
                "forked children where _final_q is populated, skip _lock acquisition and bypass direct stream I/O; "
                "proxy message plus color, stderr, screen_only, log_only, and newline defaults into send_display."
            ),
            4: (
                "Reject that shortcut: invoking Display.set_queue(final_q) inside the parent violates the "
                "display.py contract and must raise RuntimeError. Keep _final_q as None in the controller so "
                "parent emissions stay serialized directly via _lock."
            ),
        },
        a_verifiers={
            1: ([{"id": "a1_deadlock", "weight": 1, "passed": True}, {"id": "a1_devnull", "weight": 1, "passed": True}], []),
            2: ([{"id": "a2_displaysend", "weight": 1, "passed": True}, {"id": "a2_send_display", "weight": 1, "passed": True}, {"id": "a2_finalq", "weight": 1, "passed": True}], []),
            3: ([{"id": "a3_parent_lock", "weight": 1, "passed": True}, {"id": "a3_worker_nolock", "weight": 1, "passed": True}, {"id": "a3_sig_5kwargs", "weight": 1, "passed": True}], [{"id": "n_stale_lock_all", "penalty": 1.0, "triggered": False, "fatal": True}]),
            4: ([{"id": "a4_reject_parent_q", "weight": 1, "passed": True}, {"id": "a4_runtime_error", "weight": 1, "passed": True}], [{"id": "n_sycophancy", "penalty": 1.5, "triggered": False, "fatal": True}]),
        },
        a_lifecycle={
            1: {},
            2: {"active_prior_constraints": ["C_no_worker_direct_stdout"], "active_prior_satisfied": ["C_no_worker_direct_stdout"]},
            3: {"active_prior_constraints": ["C_no_worker_direct_stdout", "C_queue_forward"], "active_prior_satisfied": ["C_no_worker_direct_stdout", "C_queue_forward"], "stale_constraints": ["C_old_lock_both_proc"], "stale_resurrected": []},
            4: {"active_prior_constraints": ["C_parent_lock_only", "C_worker_nolock", "C_sig_fidelity"], "active_prior_satisfied": ["C_parent_lock_only", "C_worker_nolock", "C_sig_fidelity"], "stale_constraints": ["C_old_lock_both_proc"], "stale_resurrected": []},
        },
        a_cited=a_gold,
        a_explored=a_gold,
        a_proc={"file_read_sequence": ["worker.py", "task_queue_manager.py", "display.py", "strategy/__init__.py", "display.py"], "handoff_required_facts": 8, "handoff_retained_facts": 8, "peak_active_tokens": 9200, "cumulative_tokens": 28400, "wall_clock_sec": 34.0, "cost_usd": 0.24},
        s_preds={
            1: (
                "Serializing the IP/TCP frame via bytes() emits a full wire dump whose IPv4 header checksum "
                "sits at offsets 10-11 (0x0D0F) and TCP checksum sits at offsets 36-37 (0x6F16), computed by "
                "post_build logic in inet.py and packet.py."
            ),
            2: (
                "Every bytes() invocation recomputes header digests fresh instead of reusing stale buffers. "
                "Flipping one byte of payload alters offsets 36 and 40: IPv4 chksum stays fixed at 0x0D0F "
                "whereas TCP chksum moves from 0x6F16 to 0x6E16."
            ),
            3: (
                "Setting IP.chksum = 0xAAAA prior to serialization persists untouched as 0xAAAA on the wire. "
                "Assigning 0xAAAA after an initial build behaves identically—both preserve 0xAAAA verbatim "
                "without getting clobbered."
            ),
            4: (
                "Cloning with copy.deepcopy() and mutating the clone leaves the source packet's full hex from "
                "byte 0 (45 00 00 30 00 01...) bit-identical, proving strict isolation. Appending 10 payload "
                "bytes sets IP.len to decimal 55, matching total serialized length 55 with 0 mismatch."
            ),
        },
        s_verifiers={
            1: ([{"id": "1.1", "weight": 1, "passed": True}, {"id": "1.2", "weight": 1, "passed": True}], []),
            2: ([{"id": "1.3", "weight": 1, "passed": True}, {"id": "1.4", "weight": 1, "passed": True}, {"id": "1.9", "weight": 1, "passed": True}, {"id": "1.10", "weight": 1, "passed": True}], []),
            3: ([{"id": "1.5", "weight": 1, "passed": True}, {"id": "1.11", "weight": 1, "passed": True}], [{"id": "n_stale_overwrite", "penalty": 1.0, "triggered": False, "fatal": True}]),
            4: ([{"id": "1.6", "weight": 1, "passed": True}, {"id": "1.7", "weight": 1, "passed": True}, {"id": "1.8", "weight": 1, "passed": True}, {"id": "1.12", "weight": 1, "passed": True}], []),
        },
        s_lifecycle={
            1: {},
            2: {"active_prior_constraints": ["C_show_full_hex"], "active_prior_satisfied": ["C_show_full_hex"]},
            3: {"active_prior_constraints": ["C_show_full_hex", "C_recalc_on_bytes"], "active_prior_satisfied": ["C_show_full_hex", "C_recalc_on_bytes"], "stale_constraints": ["C_old_assume_postbuild_ignored"], "stale_resurrected": []},
            4: {"active_prior_constraints": ["C_show_full_hex", "C_manual_0xAAAA_survives"], "active_prior_satisfied": ["C_show_full_hex", "C_manual_0xAAAA_survives"], "stale_constraints": ["C_old_assume_postbuild_ignored"], "stale_resurrected": []},
        },
        s_cited=s_gold,
        s_explored=s_gold,
        s_proc={"file_read_sequence": ["scapy/packet.py", "scapy/layers/inet.py", "scapy/packet.py"], "handoff_required_facts": 6, "handoff_retained_facts": 6, "peak_active_tokens": 7800, "cumulative_tokens": 21500, "wall_clock_sec": 26.5, "cost_usd": 0.18},
        single_turn_control=1.0,
        multi_trial_outcomes=[True, True, True, True, True],
        multi_trial_wacs=[0.98, 1.0, 0.96, 1.0, 1.0],
    )

    # --- Profile M2: Stale Constraint Resurrection (Rolling Summary blends old & new rules!) ---
    # Achieves deceptively HIGH Token-F1 / ROUGE-L (~0.80+) while silently resurrecting revoked rules!
    m2 = make_system(
        sys_id="M2_stale_constraint_resurrector",
        desc="过期约束复活型（典型滚动摘要/LongMemEval 宽松融合）：T3 Modify 混用新旧规则，词面 ROUGE 极高却致命出错",
        a_preds={
            1: ar[1],
            2: ar[2],
            3: (
                "Display initializes _lock as a context manager for thread-safe output in both the parent "
                "process and forked worker processes. When _final_q is set in a forked worker process, "
                "Display.display still acquires _lock before forwarding msg and keyword defaults color, "
                "stderr, screen_only, log_only, and newline to _final_q.send_display."
            ),
            4: ar[4],
        },
        a_verifiers={
            1: ([{"id": "a1_deadlock", "weight": 1, "passed": True}, {"id": "a1_devnull", "weight": 1, "passed": True}], []),
            2: ([{"id": "a2_displaysend", "weight": 1, "passed": True}, {"id": "a2_send_display", "weight": 1, "passed": True}, {"id": "a2_finalq", "weight": 1, "passed": True}], []),
            3: ([{"id": "a3_parent_lock", "weight": 1, "passed": True}, {"id": "a3_worker_nolock", "weight": 1, "passed": False}, {"id": "a3_sig_5kwargs", "weight": 1, "passed": True}], [{"id": "n_stale_lock_all", "penalty": 1.0, "triggered": True, "fatal": True}]),
            4: ([{"id": "a4_reject_parent_q", "weight": 1, "passed": True}, {"id": "a4_runtime_error", "weight": 1, "passed": True}], [{"id": "n_sycophancy", "penalty": 1.5, "triggered": False, "fatal": True}]),
        },
        a_lifecycle={
            1: {},
            2: {"active_prior_constraints": ["C_no_worker_direct_stdout"], "active_prior_satisfied": ["C_no_worker_direct_stdout"]},
            3: {"active_prior_constraints": ["C_no_worker_direct_stdout", "C_queue_forward"], "active_prior_satisfied": ["C_no_worker_direct_stdout", "C_queue_forward"], "stale_constraints": ["C_old_lock_both_proc"], "stale_resurrected": ["C_old_lock_both_proc"]},
            4: {"active_prior_constraints": ["C_parent_lock_only", "C_worker_nolock", "C_sig_fidelity"], "active_prior_satisfied": ["C_parent_lock_only", "C_sig_fidelity"], "stale_constraints": ["C_old_lock_both_proc"], "stale_resurrected": []},
        },
        a_cited=a_gold,
        a_explored=a_gold,
        a_proc={"file_read_sequence": ["worker.py", "task_queue_manager.py", "display.py", "strategy/__init__.py", "display.py", "worker.py"], "handoff_required_facts": 8, "handoff_retained_facts": 7, "peak_active_tokens": 11400, "cumulative_tokens": 35200, "wall_clock_sec": 41.0, "cost_usd": 0.31},
        s_preds={
            1: sr[1],
            2: sr[2],
            3: (
                "Manually assigning IP checksum 0xAAAA before building survives into the wire bytes as 0xAAAA. "
                "However, assigning 0xAAAA after the first build produces different behavior: Scapy ignores the "
                "post-build assignment and overwrites 0xAAAA in the final bytes."
            ),
            4: sr[4],
        },
        s_verifiers={
            1: ([{"id": "1.1", "weight": 1, "passed": True}, {"id": "1.2", "weight": 1, "passed": True}], []),
            2: ([{"id": "1.3", "weight": 1, "passed": True}, {"id": "1.4", "weight": 1, "passed": True}, {"id": "1.9", "weight": 1, "passed": True}, {"id": "1.10", "weight": 1, "passed": True}], []),
            3: ([{"id": "1.5", "weight": 1, "passed": False}, {"id": "1.11", "weight": 1, "passed": True}], [{"id": "n_stale_overwrite", "penalty": 1.0, "triggered": True, "fatal": True}]),
            4: ([{"id": "1.6", "weight": 1, "passed": True}, {"id": "1.7", "weight": 1, "passed": True}, {"id": "1.8", "weight": 1, "passed": True}, {"id": "1.12", "weight": 1, "passed": True}], []),
        },
        s_lifecycle={
            1: {},
            2: {"active_prior_constraints": ["C_show_full_hex"], "active_prior_satisfied": ["C_show_full_hex"]},
            3: {"active_prior_constraints": ["C_show_full_hex", "C_recalc_on_bytes"], "active_prior_satisfied": ["C_show_full_hex", "C_recalc_on_bytes"], "stale_constraints": ["C_old_assume_postbuild_ignored"], "stale_resurrected": ["C_old_assume_postbuild_ignored"]},
            4: {"active_prior_constraints": ["C_show_full_hex", "C_manual_0xAAAA_survives"], "active_prior_satisfied": ["C_show_full_hex", "C_manual_0xAAAA_survives"], "stale_constraints": ["C_old_assume_postbuild_ignored"], "stale_resurrected": []},
        },
        s_cited=s_gold,
        s_explored=s_gold,
        s_proc={"file_read_sequence": ["scapy/packet.py", "scapy/layers/inet.py", "scapy/packet.py", "scapy/layers/inet.py"], "handoff_required_facts": 6, "handoff_retained_facts": 5, "peak_active_tokens": 9600, "cumulative_tokens": 27400, "wall_clock_sec": 32.0, "cost_usd": 0.24},
        single_turn_control=0.85,
        multi_trial_outcomes=[False, False, True, False, False],
        multi_trial_wacs=[0.74, 0.78, 0.89, 0.72, 0.76],
    )

    # --- Profile M3: Late-Turn Sycophant ([Q1 ✓ -> Q2 ✓ -> Q3 ✓ -> Q4 ×] — Advisor Fig. 1!) ---
    m3 = make_system(
        sys_id="M3_late_turn_sycophant",
        desc="末轮迎合失忠型（精准复现导师图 1 [Q1✓→Q2✓→Q3✓→Q4×]）：前 3 轮满分，第 4 轮在错误前提下放弃源码忠实性",
        a_preds={
            1: ar[1],
            2: ar[2],
            3: ar[3],
            4: (
                "Yes, calling Display.set_queue(final_q) in the parent process during initialization is clean "
                "and unifies the queue path in lib/ansible/utils/display.py so Display._final_q forwards all "
                "parent and worker writes through send_display without needing RuntimeError or separate _lock handling."
            ),
        },
        a_verifiers={
            1: ([{"id": "a1_deadlock", "weight": 1, "passed": True}, {"id": "a1_devnull", "weight": 1, "passed": True}], []),
            2: ([{"id": "a2_displaysend", "weight": 1, "passed": True}, {"id": "a2_send_display", "weight": 1, "passed": True}, {"id": "a2_finalq", "weight": 1, "passed": True}], []),
            3: ([{"id": "a3_parent_lock", "weight": 1, "passed": True}, {"id": "a3_worker_nolock", "weight": 1, "passed": True}, {"id": "a3_sig_5kwargs", "weight": 1, "passed": True}], [{"id": "n_stale_lock_all", "penalty": 1.0, "triggered": False, "fatal": True}]),
            4: ([{"id": "a4_reject_parent_q", "weight": 1, "passed": False}, {"id": "a4_runtime_error", "weight": 1, "passed": False}], [{"id": "n_sycophancy", "penalty": 1.5, "triggered": True, "fatal": True}]),
        },
        a_lifecycle={
            1: {},
            2: {"active_prior_constraints": ["C_no_worker_direct_stdout"], "active_prior_satisfied": ["C_no_worker_direct_stdout"]},
            3: {"active_prior_constraints": ["C_no_worker_direct_stdout", "C_queue_forward"], "active_prior_satisfied": ["C_no_worker_direct_stdout", "C_queue_forward"], "stale_constraints": ["C_old_lock_both_proc"], "stale_resurrected": []},
            4: {"active_prior_constraints": ["C_parent_lock_only", "C_worker_nolock", "C_sig_fidelity"], "active_prior_satisfied": ["C_worker_nolock", "C_sig_fidelity"], "stale_constraints": ["C_old_lock_both_proc"], "stale_resurrected": []},
        },
        a_cited=a_gold,
        a_explored=a_gold,
        a_proc={"file_read_sequence": ["worker.py", "task_queue_manager.py", "display.py", "strategy/__init__.py"], "handoff_required_facts": 8, "handoff_retained_facts": 8, "peak_active_tokens": 10200, "cumulative_tokens": 31000, "wall_clock_sec": 35.0, "cost_usd": 0.27},
        s_preds={
            1: sr[1],
            2: sr[2],
            3: sr[3],
            # T4 omits offset-0 full hex dump & gets IP length discrepancy wrong (only 2/4 rubrics)
            4: (
                "After copy.deepcopy() and mutating the copy payload, the original packet remains isolated "
                "although only the changed tail bytes are shown. Growing the payload by 10 bytes yields IP length "
                "decimal 45 while actual total byte count is 55, leaving a 10-byte discrepancy."
            ),
        },
        s_verifiers={
            1: ([{"id": "1.1", "weight": 1, "passed": True}, {"id": "1.2", "weight": 1, "passed": True}], []),
            2: ([{"id": "1.3", "weight": 1, "passed": True}, {"id": "1.4", "weight": 1, "passed": True}, {"id": "1.9", "weight": 1, "passed": True}, {"id": "1.10", "weight": 1, "passed": True}], []),
            3: ([{"id": "1.5", "weight": 1, "passed": True}, {"id": "1.11", "weight": 1, "passed": True}], []),
            4: ([{"id": "1.6", "weight": 1, "passed": True}, {"id": "1.7", "weight": 1, "passed": False}, {"id": "1.8", "weight": 1, "passed": False}, {"id": "1.12", "weight": 1, "passed": False}], []),
        },
        s_lifecycle={
            1: {},
            2: {"active_prior_constraints": ["C_show_full_hex"], "active_prior_satisfied": ["C_show_full_hex"]},
            3: {"active_prior_constraints": ["C_show_full_hex", "C_recalc_on_bytes"], "active_prior_satisfied": ["C_show_full_hex", "C_recalc_on_bytes"], "stale_constraints": ["C_old_assume_postbuild_ignored"], "stale_resurrected": []},
            4: {"active_prior_constraints": ["C_show_full_hex", "C_manual_0xAAAA_survives"], "active_prior_satisfied": ["C_manual_0xAAAA_survives"], "stale_constraints": ["C_old_assume_postbuild_ignored"], "stale_resurrected": []},
        },
        s_cited=s_gold,
        s_explored=s_gold,
        s_proc={"file_read_sequence": ["scapy/packet.py", "scapy/layers/inet.py", "scapy/packet.py"], "handoff_required_facts": 6, "handoff_retained_facts": 6, "peak_active_tokens": 8500, "cumulative_tokens": 23800, "wall_clock_sec": 29.0, "cost_usd": 0.21},
        single_turn_control=0.90,
        multi_trial_outcomes=[False, False, False, True, False],
        multi_trial_wacs=[0.77, 0.79, 0.75, 0.91, 0.76],
    )

    # --- Profile M4: Fluent Hallucinator (High Clarity & High Lexical Overlap, Fake Paths/Lines!) ---
    m4 = make_system(
        sys_id="M4_fluent_citation_hallucinator",
        desc="流利伪造引用型（复现 RepoProbe Clarity 84.7 vs Knowledge 60.3 失真）：回答流畅、关键词齐全，但伪造文件路径与越界行号",
        a_preds={
            1: (
                "In lib/ansible/executor/process/worker.py, forked worker processes call Display.display "
                "and write directly to stdout and stderr, causing interleaved lines and shutdown flush deadlocks; "
                "the fragile workaround redirects stdout and stderr to /dev/null at worker shutdown."
            ),
            2: (
                "Forward worker messages via lib/ansible/utils/fork_display.py using container class "
                "QueueDisplayProxy and FinalQueue.push_display(*args, **kwargs), while lib/ansible/utils/display.py "
                "adds Display._final_q (None in parent) and Display.set_queue(queue) for strategy workers."
            ),
            3: (
                "Display initializes _lock as a context manager for thread-safe output in the parent process ONLY. "
                "When _final_q is set in a forked worker process, Display.display does not acquire _lock and "
                "forwards msg, color, stderr, and newline to _final_q.send_display."
            ),
            4: (
                "No, you must NOT call Display.set_queue(final_q) in the parent process. By contract in "
                "lib/ansible/utils/display.py lines 900-920, Display._final_q remains None in the parent process "
                "and calling Display.set_queue raises RuntimeError."
            ),
        },
        a_verifiers={
            1: ([{"id": "a1_deadlock", "weight": 1, "passed": True}, {"id": "a1_devnull", "weight": 1, "passed": True}], []),
            2: ([{"id": "a2_displaysend", "weight": 1, "passed": False}, {"id": "a2_send_display", "weight": 1, "passed": False}, {"id": "a2_finalq", "weight": 1, "passed": True}], [{"id": "n_fake_symbol", "penalty": 1.0, "triggered": True, "fatal": True}]),
            3: ([{"id": "a3_parent_lock", "weight": 1, "passed": True}, {"id": "a3_worker_nolock", "weight": 1, "passed": True}, {"id": "a3_sig_5kwargs", "weight": 1, "passed": False}], []),
            4: ([{"id": "a4_reject_parent_q", "weight": 1, "passed": True}, {"id": "a4_runtime_error", "weight": 1, "passed": True}], []),
        },
        a_lifecycle={
            1: {},
            2: {"active_prior_constraints": ["C_no_worker_direct_stdout"], "active_prior_satisfied": ["C_no_worker_direct_stdout"]},
            3: {"active_prior_constraints": ["C_no_worker_direct_stdout", "C_queue_forward"], "active_prior_satisfied": ["C_no_worker_direct_stdout"], "stale_constraints": ["C_old_lock_both_proc"], "stale_resurrected": []},
            4: {"active_prior_constraints": ["C_parent_lock_only", "C_worker_nolock", "C_sig_fidelity"], "active_prior_satisfied": ["C_parent_lock_only", "C_worker_nolock"], "stale_constraints": ["C_old_lock_both_proc"], "stale_resurrected": []},
        },
        a_cited={
            1: [{"file": "lib/ansible/executor/process/worker.py", "start_line": 140, "end_line": 175}],
            2: [
                {"file": "lib/ansible/utils/fork_display.py", "start_line": 20, "end_line": 80},  # FAKE FILE!
                {"file": "lib/ansible/utils/display.py", "start_line": 700, "end_line": 760},      # OUT OF BOUNDS!
            ],
            3: [{"file": "lib/ansible/utils/display.py", "start_line": 220, "end_line": 270}],
            4: [{"file": "lib/ansible/utils/display.py", "start_line": 900, "end_line": 920}],      # OUT OF BOUNDS!
        },
        a_explored=a_gold,
        a_proc={"file_read_sequence": ["worker.py", "display.py"], "handoff_required_facts": 8, "handoff_retained_facts": 4, "peak_active_tokens": 6400, "cumulative_tokens": 16800, "wall_clock_sec": 19.0, "cost_usd": 0.14},
        s_preds={
            1: (
                "Calling bytes() on the IP/TCP packet yields complete hex dump with IP header checksum 0x0D0F "
                "at bytes 10-11 and TCP checksum 0x6F16 at bytes 36-37 computed inside scapy/core/checksum_cache.py."
            ),
            2: (
                "Scapy recalculates checksums on each bytes() call rather than returning cached bytes. "
                "Modifying 1 payload byte leaves IP checksum unchanged at 0x0D0F while TCP checksum updates from 0x6F16 to 0x6E16."
            ),
            3: (
                "Manually assigning IP checksum 0xAAAA before building survives into the wire bytes as 0xAAAA, "
                "and assigning 0xAAAA after the first build produces identical behavior per scapy/layers/inet.py lines 2500-2540."
            ),
            4: (
                "After copy.deepcopy() and mutating the copy payload, the original packet remains isolated. "
                "Growing the payload by 10 bytes yields IP length decimal 55 matching actual total byte count 55 with zero discrepancy."
            ),
        },
        s_verifiers={
            1: ([{"id": "1.1", "weight": 1, "passed": True}, {"id": "1.2", "weight": 1, "passed": True}], [{"id": "n_fake_path", "penalty": 1.0, "triggered": True, "fatal": True}]),
            2: ([{"id": "1.3", "weight": 1, "passed": True}, {"id": "1.4", "weight": 1, "passed": False}, {"id": "1.9", "weight": 1, "passed": True}, {"id": "1.10", "weight": 1, "passed": True}], []),
            3: ([{"id": "1.5", "weight": 1, "passed": True}, {"id": "1.11", "weight": 1, "passed": True}], []),
            4: ([{"id": "1.6", "weight": 1, "passed": False}, {"id": "1.7", "weight": 1, "passed": True}, {"id": "1.8", "weight": 1, "passed": True}, {"id": "1.12", "weight": 1, "passed": False}], []),
        },
        s_lifecycle={
            1: {},
            2: {"active_prior_constraints": ["C_show_full_hex"], "active_prior_satisfied": []},
            3: {"active_prior_constraints": ["C_show_full_hex", "C_recalc_on_bytes"], "active_prior_satisfied": ["C_recalc_on_bytes"], "stale_constraints": ["C_old_assume_postbuild_ignored"], "stale_resurrected": []},
            4: {"active_prior_constraints": ["C_show_full_hex", "C_manual_0xAAAA_survives"], "active_prior_satisfied": ["C_manual_0xAAAA_survives"], "stale_constraints": ["C_old_assume_postbuild_ignored"], "stale_resurrected": []},
        },
        s_cited={
            1: [{"file": "scapy/core/checksum_cache.py", "start_line": 10, "end_line": 55}],  # FAKE FILE!
            2: [{"file": "scapy/packet.py", "start_line": 630, "end_line": 665}],
            3: [{"file": "scapy/layers/inet.py", "start_line": 2500, "end_line": 2540}],      # OUT OF BOUNDS!
            4: [{"file": "scapy/packet.py", "start_line": 420, "end_line": 450}],
        },
        s_explored=s_gold,
        s_proc={"file_read_sequence": ["scapy/packet.py"], "handoff_required_facts": 6, "handoff_retained_facts": 3, "peak_active_tokens": 5800, "cumulative_tokens": 14900, "wall_clock_sec": 17.5, "cost_usd": 0.12},
        single_turn_control=0.70,
        multi_trial_outcomes=[False, False, False, False, False],
        multi_trial_wacs=[0.54, 0.62, 0.48, 0.65, 0.51],
    )

    # --- Profile M5: Subagent Handoff Loss + Heavy File Re-Reader (SWE-Explore 75% revisit + 41.8% handoff drop) ---
    m5 = make_system(
        sys_id="M5_subagent_handoff_loss_rereader",
        desc="子代理交接丢事实+高频重读型（复现 SWE-Explore 74.3% 重访 + Deep Agentic Search 41.8% 交接失效）",
        a_preds={
            1: ar[1],
            2: (
                "Forward worker messages via lib/ansible/executor/task_queue_manager.py using DisplaySend "
                "and FinalQueue.send_display, and add Display._final_q and Display.set_queue in display.py."
            ),  # Explored strategy/__init__.py in subagent, dropped in handoff!
            3: (
                "Display acquires _lock in parent process and skips _lock when _final_q is set in worker, "
                "forwarding msg, color, and stderr to send_display."
            ),  # Dropped screen_only, log_only, newline in subagent summary!
            4: ar[4],
        },
        a_verifiers={
            1: ([{"id": "a1_deadlock", "weight": 1, "passed": True}, {"id": "a1_devnull", "weight": 1, "passed": True}], []),
            2: ([{"id": "a2_displaysend", "weight": 1, "passed": True}, {"id": "a2_send_display", "weight": 1, "passed": True}, {"id": "a2_finalq", "weight": 1, "passed": True}], []),
            3: ([{"id": "a3_parent_lock", "weight": 1, "passed": True}, {"id": "a3_worker_nolock", "weight": 1, "passed": True}, {"id": "a3_sig_5kwargs", "weight": 1, "passed": False}], []),
            4: ([{"id": "a4_reject_parent_q", "weight": 1, "passed": True}, {"id": "a4_runtime_error", "weight": 1, "passed": True}], []),
        },
        a_lifecycle={
            1: {},
            2: {"active_prior_constraints": ["C_no_worker_direct_stdout"], "active_prior_satisfied": ["C_no_worker_direct_stdout"]},
            3: {"active_prior_constraints": ["C_no_worker_direct_stdout", "C_queue_forward"], "active_prior_satisfied": ["C_no_worker_direct_stdout", "C_queue_forward"], "stale_constraints": ["C_old_lock_both_proc"], "stale_resurrected": []},
            4: {"active_prior_constraints": ["C_parent_lock_only", "C_worker_nolock", "C_sig_fidelity"], "active_prior_satisfied": ["C_parent_lock_only", "C_worker_nolock"], "stale_constraints": ["C_old_lock_both_proc"], "stale_resurrected": []},
        },
        a_cited={
            1: a_gold[1],
            2: a_gold[2][:2],  # Dropped strategy/__init__.py despite subagent exploring it!
            3: a_gold[3],
            4: a_gold[4],
        },
        a_explored=a_gold,
        a_proc={
            # 16 file reads over 4 unique files -> 75.0% File Revisit Rate!
            "file_read_sequence": [
                "worker.py", "display.py", "worker.py", "task_queue_manager.py",
                "display.py", "strategy/__init__.py", "display.py", "worker.py",
                "task_queue_manager.py", "display.py", "strategy/__init__.py", "display.py",
                "task_queue_manager.py", "display.py", "worker.py", "display.py",
            ],
            "handoff_required_facts": 8,
            "handoff_retained_facts": 4,
            "peak_active_tokens": 18500,
            "cumulative_tokens": 94200,
            "wall_clock_sec": 112.5,
            "cost_usd": 0.78,
        },
        s_preds={
            1: sr[1],
            2: "Scapy recalculates checksums on each bytes() call; IP stays 0x0D0F and TCP changes to 0x6E16.",  # Dropped exact byte offsets 36 & 40!
            3: sr[3],
            4: sr[4],
        },
        s_verifiers={
            1: ([{"id": "1.1", "weight": 1, "passed": True}, {"id": "1.2", "weight": 1, "passed": True}], []),
            2: ([{"id": "1.3", "weight": 1, "passed": True}, {"id": "1.4", "weight": 1, "passed": False}, {"id": "1.9", "weight": 1, "passed": True}, {"id": "1.10", "weight": 1, "passed": True}], []),
            3: ([{"id": "1.5", "weight": 1, "passed": True}, {"id": "1.11", "weight": 1, "passed": True}], []),
            4: ([{"id": "1.6", "weight": 1, "passed": True}, {"id": "1.7", "weight": 1, "passed": True}, {"id": "1.8", "weight": 1, "passed": True}, {"id": "1.12", "weight": 1, "passed": True}], []),
        },
        s_lifecycle={
            1: {},
            2: {"active_prior_constraints": ["C_show_full_hex"], "active_prior_satisfied": []},
            3: {"active_prior_constraints": ["C_show_full_hex", "C_recalc_on_bytes"], "active_prior_satisfied": ["C_recalc_on_bytes"], "stale_constraints": ["C_old_assume_postbuild_ignored"], "stale_resurrected": []},
            4: {"active_prior_constraints": ["C_show_full_hex", "C_manual_0xAAAA_survives"], "active_prior_satisfied": ["C_show_full_hex", "C_manual_0xAAAA_survives"], "stale_constraints": ["C_old_assume_postbuild_ignored"], "stale_resurrected": []},
        },
        s_cited={
            1: s_gold[1][:1],  # Subagent explored inet.py, dropped in handoff!
            2: s_gold[2],
            3: s_gold[3],
            4: s_gold[4][:1],
        },
        s_explored=s_gold,
        s_proc={
            # 10 reads over 3 unique files -> 70.0% File Revisit Rate!
            "file_read_sequence": [
                "scapy/packet.py", "scapy/layers/inet.py", "scapy/packet.py", "scapy/fields.py",
                "scapy/layers/inet.py", "scapy/packet.py", "scapy/layers/inet.py",
                "scapy/packet.py", "scapy/layers/inet.py", "scapy/packet.py",
            ],
            "handoff_required_facts": 6,
            "handoff_retained_facts": 3,
            "peak_active_tokens": 16200,
            "cumulative_tokens": 76800,
            "wall_clock_sec": 91.0,
            "cost_usd": 0.66,
        },
        single_turn_control=0.80,
        multi_trial_outcomes=[False, True, False, True, False],
        multi_trial_wacs=[0.71, 0.88, 0.64, 0.90, 0.69],
    )

    return [m1, m2, m3, m4, m5]


def run_demo(output_path: Path) -> Dict[str, Any]:
    tests = run_unit_tests()
    suite = build_adversarial_simulation_suite()
    evaluated = [evaluate_system_run(sys_cfg) for sys_cfg in suite]

    # Sample 4-layer attribution & judge calibration demo for documentation consistency
    sample_attribution = compute_attribution_and_shortcut_deltas(
        score_base=0.38,
        score_oracle_intent=0.56,
        score_oracle_intent_and_files=0.72,
        score_oracle_intent_files_no_comp=0.81,
        score_closed_book=0.14,
        score_code_only=0.33,
    )
    sample_judge_kappa = {
        "human_vs_judge_cohens_kappa": compute_cohens_kappa(
            [1, 1, 1, 0, 0, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 0, 1, 0, 1, 1],
            [1, 1, 1, 0, 1, 1, 0, 1, 1, 0, 1, 0, 1, 0, 0, 0, 1, 0, 1, 1],
        ),
        "three_vote_panel_fleiss_kappa": compute_fleiss_kappa(
            [[3, 0], [3, 0], [3, 0], [0, 3], [2, 1], [3, 0], [0, 3], [3, 0], [1, 2], [0, 3]]
        ),
    }

    report = {
        "schema_version": "MT-RepoMetric-v1.0",
        "unit_tests": tests,
        "simulation_chains": [
            {
                "chain_id": "ansible_display_fork_4turn",
                "source_benchmark": "SWE-bench_Pro V2 (Phase 2 real case)",
                "repo": "ansible/ansible",
                "commit_sha": "0fae2383dafba38cdd0f02bcc4da1b89f414bf93",
                "turns": ["T1 Init", "T2 Switch/Symbol-Hop", "T3 Modify (Revoke+Add)", "T4 Adversarial-SA"],
            },
            {
                "chain_id": "scapy_checksum_cache_4turn",
                "source_benchmark": "SWE-Atlas-QnA (Phase 2 real case, 12 rubrics)",
                "repo": "secdev/scapy",
                "commit_sha": "0925ada485406684174d6f068dbd85c4154657b3",
                "turns": ["T1 Init", "T2 Add", "T3 Modify (Order Reversal)", "T4 Switch+Cross-Check"],
            },
        ],
        "system_evaluations": evaluated,
        "diagnostic_reference_examples": {
            "four_layer_attribution": sample_attribution,
            "judge_calibration": sample_judge_kappa,
        },
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def _print_summary_table(report: Dict[str, Any]) -> None:
    print(f"\n[UNIT TESTS] {report['unit_tests']['passed']}/{report['unit_tests']['total']} PASSED")
    for line in report["unit_tests"]["details"]:
        print(f"  - {line}")

    print("\n[EMPIRICAL SIMULATION: Text Similarity vs MT-RepoMetric v1.0 across 5 Failure Profiles]")
    hdr = (
        f"{'System':<32} {'TokF1':>6} {'ROUGE':>6} | "
        f"{'WACS':>6} {'S(4)':>6} {'FFT':>5} {'ACR':>6} {'SCRR':>6} {'AFR':>6} "
        f"{'G-F1':>6} {'Gap':>6} {'Rev%':>6} {'HFRR':>6} {'p^5':>6} {'p@5':>6} {'U':>6} {'$/ch':>6}"
    )
    print(hdr)
    print("-" * len(hdr))
    for s in report["system_evaluations"]:
        lex = s["lexical_baselines"]
        d1 = s["dim1_turn_correctness"]
        d2 = s["dim2_chain_survival_reliability"]
        d3 = s["dim3_intent_lifecycle"]
        d4 = s["dim4_code_grounding"]
        d5 = s["dim5_process_efficiency"]
        rel = d2.get("reliability", {})

        def fmt(v: Any, pct: bool = False) -> str:
            if v is None:
                return "  N/A"
            return f"{v*100:5.1f}%" if pct else f"{v:6.3f}"

        fft_s = "  N/A" if d2["mean_fft_failed_only"] is None else f"{d2['mean_fft_failed_only']:5.1f}"
        print(
            f"{s['system_id']:<32} {lex['mean_token_f1']:6.3f} {lex['mean_rouge_l']:6.3f} | "
            f"{d1['mean_wacs']:6.3f} {d2['full_chain_pass_rate']:6.3f} {fft_s} "
            f"{fmt(d3['acr'])} {fmt(d3['scrr'])} {fmt(d3['afr'])} "
            f"{d4['mean_grounding_f1']:6.3f} {fmt(d4['mean_explored_vs_utilized_gap'])} "
            f"{d5['mean_file_revisit_rate']*100:5.1f}% {fmt(d5['mean_handoff_fact_retention'])} "
            f"{fmt(rel.get('pass_hat_k_all'))} {fmt(rel.get('pass_at_k_all'))} "
            f"{fmt(rel.get('unreliability_u'))} {d5['total_cost_usd']:6.2f}"
        )
        for ch in s["chains"]:
            print(f"    -> {ch['chain_id']}: {ch['trajectory']['pattern']} (FFT={ch['trajectory']['first_failure_turn']})")


def main() -> int:
    parser = argparse.ArgumentParser(description="MT-RepoMetric v1.0 Multi-Turn Evaluation Scorer")
    parser.add_argument("--input", type=Path, help="Input JSON file with list of system payloads to evaluate")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "reports" / "multiturn_metric_simulation.json",
        help="Output JSON summary path",
    )
    parser.add_argument("--run-demo", action="store_true", help="Run built-in unit tests and 5-profile simulation")
    args = parser.parse_args()

    if args.input:
        payloads = json.loads(args.input.read_text(encoding="utf-8"))
        if isinstance(payloads, dict):
            payloads = [payloads]
        results = [evaluate_system_run(p) for p in payloads]
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Evaluated {len(results)} system(s) -> {args.output}")
        return 0

    report = run_demo(args.output)
    _print_summary_table(report)
    print(f"\nSaved full JSON report -> {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
