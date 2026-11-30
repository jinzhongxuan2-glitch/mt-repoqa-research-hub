"""Build structured Phase 3 Methods Mechanism Catalog & Gap Coverage Matrix.

Catalogs 34 verified papers & production systems across:
- 7 Mechanism Primitives (Advisor Fig. 3): Emb, Graph, RAG_Agent, Memory, Experience, Compression, Maintain
- 5 Engineering Media (Advisor Fig. 2): Skill, Memory, Agent, Management, Harness
- Scope (Advisor Fig. 1): General vs Code_Repo_Specific vs Hybrid
- Coverage against 7 empirical pain points measured in Phase 1 & Phase 2:
    P1_re_read_74pct, P2_cross_file_hops, P3_intent_overwrite,
    P4_constraint_retention, P5_faithfulness, P6_lossless_handoff, P7_repo_sync

Outputs `repoqa_hub/reports/methods_mechanism_catalog.json` and prints exact quantitative
coverage & gap tables for `03_methods_mechanism_matrix.md`.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any


PAIN_KEYS = [
    "P1_re_read_74pct",
    "P2_cross_file_hops",
    "P3_intent_overwrite",
    "P4_constraint_retention",
    "P5_faithfulness",
    "P6_lossless_handoff",
    "P7_repo_sync",
]

# Ratings: 0 = not addressed, 1 = partial/indirect, 2 = directly & strongly addressed
METHODS: list[dict[str, Any]] = [
    # --- RETRIEVAL SIDE (Emb / Graph / RAG_Agent) ---
    {
        "id": "M01", "name": "CoSQA / CoCLR", "venue_year": "ACL 2021",
        "scope": "Code_Repo_Specific", "primitives": ["Emb"], "media": ["Memory"],
        "storage": "Dense vector index over function snippets",
        "how_it_works": "Contrastive code-text bi-encoder trained on 20,604 real web search logs + query-rewriting data augmentation",
        "reported_evidence": "CodeXGLUE QA +5.1pp; +CoCLR +10.5pp (function-level only)",
        "pain_scores": {"P1_re_read_74pct": 0, "P2_cross_file_hops": 0, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M02", "name": "cAST (AST Structural Chunking)", "venue_year": "CMU 2025",
        "scope": "Code_Repo_Specific", "primitives": ["Emb", "RAG_Agent"], "media": ["Harness"],
        "storage": "Tree-sitter AST-bounded chunks + Hybrid BM25/Dense RRF index",
        "how_it_works": "Recursively splits large AST nodes & merges sibling nodes under token cap so functions/classes never break mid-block; pairs with BM25+Dense RRF",
        "reported_evidence": "Boosts Recall on RepoEval & Pass@1 on SWE-bench over fixed-line chunking",
        "pain_scores": {"P1_re_read_74pct": 0, "P2_cross_file_hops": 1, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 1},
    },
    {
        "id": "M03", "name": "RepoCoder", "venue_year": "EMNLP 2023",
        "scope": "Code_Repo_Specific", "primitives": ["Emb", "RAG_Agent"], "media": ["Agent"],
        "storage": "Sliding-window code snippet index (stateless per call)",
        "how_it_works": "Iterative retrieval-generation: draft completion enriches query keywords -> second-pass retrieval fetches missing cross-file symbols",
        "reported_evidence": "EM +10%+; 2 iterations approach Oracle; function Pass Rate 23.32%->42.63%",
        "pain_scores": {"P1_re_read_74pct": 0, "P2_cross_file_hops": 1, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M04", "name": "RLCoder", "venue_year": "arXiv 2024",
        "scope": "Code_Repo_Specific", "primitives": ["Emb"], "media": ["Memory"],
        "storage": "RL-trained dense code retriever (Split-Aggregate candidates)",
        "how_it_works": "Trains retriever without labels using weighted perplexity reward emphasizing first-k tokens and API/identifier tokens",
        "reported_evidence": "Average EM +12.2% over BM25/UniXcoder-SFT on repo completion",
        "pain_scores": {"P1_re_read_74pct": 0, "P2_cross_file_hops": 1, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M05", "name": "Repoformer", "venue_year": "ICML 2024",
        "scope": "Code_Repo_Specific", "primitives": ["RAG_Agent"], "media": ["Agent"],
        "storage": "Selective gating token <cc> + Jaccard/Dense cross-file store",
        "how_it_works": "Jointly trained <cc> special token decides in 1 forward pass whether retrieval yields ES gain (>0); skips noisy retrieval",
        "reported_evidence": "RepoEval UT 25.71%->28.79%; threshold SU 28% (greedy 69% with slight ES drop)",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 1, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M06", "name": "ConvGQR & CHIQ", "venue_year": "EMNLP 2023/2024",
        "scope": "General", "primitives": ["Emb", "RAG_Agent"], "media": ["Management"],
        "storage": "De-contextualized history buffer + Dense retriever index",
        "how_it_works": "Two-step multi-turn query rewriting: first disambiguate pronouns/ellipses in dialogue history (CHIQ), then rewrite + pseudo-answer expand (ConvGQR) for dense retrieval",
        "reported_evidence": "Bridges open-source LLM gap on TREC CAsT & TopiOCQA conversational search",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 0, "P3_intent_overwrite": 1, "P4_constraint_retention": 1, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M07", "name": "Aider RepoMap", "venue_year": "Prod 2024-2025",
        "scope": "Code_Repo_Specific", "primitives": ["Graph", "Compression"], "media": ["Harness"],
        "storage": "SQLite/diskcache Tree-sitter tags + File-symbol directed graph",
        "how_it_works": "Extracts def/ref tags via Tree-sitter -> builds directed ref graph -> Personalized PageRank biased on chat/edited files -> binary-search elided skeleton fitting token budget",
        "reported_evidence": "De-facto production standard for ~1K-token whole-repo structural map",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 2, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 2},
    },
    {
        "id": "M08", "name": "RepoGraph", "venue_year": "ICLR 2025",
        "scope": "Code_Repo_Specific", "primitives": ["Graph"], "media": ["Harness"],
        "storage": "Line-level repository code graph (def/ref nodes & edges)",
        "how_it_works": "Plug-in repo graph module enabling k-hop structural neighborhood retrieval around target definitions/references for SWE agents",
        "reported_evidence": "Consistent Pass@1 gains across SWE-bench & CrossCodeEval over flat RAG",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 2, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 1},
    },
    {
        "id": "M09", "name": "CodexGraph", "venue_year": "NAACL 2025",
        "scope": "Code_Repo_Specific", "primitives": ["Graph", "RAG_Agent"], "media": ["Agent", "Harness"],
        "storage": "Neo4j/graph database storing repo AST & cross-file relations",
        "how_it_works": "Dual-agent bridge translating NL tasks into executable graph query language (Cypher) against indexed codebase graph DB",
        "reported_evidence": "Improves multi-file localization & recall on SWE-bench/CrossCodeEval/EvoCodeBench",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 2, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 1},
    },
    {
        "id": "M10", "name": "RANGER", "venue_year": "arXiv 2025",
        "scope": "Code_Repo_Specific", "primitives": ["Graph", "Emb", "RAG_Agent"], "media": ["Memory", "Agent"],
        "storage": "Variable-level Code Knowledge Graph with node text + vectors",
        "how_it_works": "Dual-stage retrieval: Cypher direct lookup for entity queries; Monte-Carlo Tree-guided graph exploration for NL queries lacking symbol names",
        "reported_evidence": "Beats Qwen3-8B vector baselines on CodeSearchNet/RepoQA/RepoBench/CrossCodeEval",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 2, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 0},
    },
    {
        "id": "M11", "name": "LARGER", "venue_year": "arXiv 2026-05",
        "scope": "Code_Repo_Specific", "primitives": ["Graph", "Maintain"], "media": ["Harness"],
        "storage": "Per-file local JSON sidecar graph (dir/file/class/func + cross-artifact edges)",
        "how_it_works": "Lexical grep hits anchor graph -> confidence-filtered (theta=0.5) top-k=10 neighbor expansion + Leiden community prior injected inline; commit-aware lazy update",
        "reported_evidence": "LocBench Acc@5 74.1%->87.0%, MuLocBench 50.0%->55.7% (same Codex backbone)",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 2, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 2},
    },
    {
        "id": "M12", "name": "DeepRepoQA / LingmaAgent", "venue_year": "2024 / 2026",
        "scope": "Code_Repo_Specific", "primitives": ["RAG_Agent"], "media": ["Agent"],
        "storage": "MCTS exploration search tree over repository paths",
        "how_it_works": "Replaces single-path ReAct with MCTS (Select->Expand->Simulate->Backprop) balancing exploration/exploitation for multi-hop QA & issue localization",
        "reported_evidence": "Strong gains on SWE-QA (DeepRepoQA) and SWE-bench Lite 21.33% (LingmaAgent), at high token cost",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 2, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 1, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M13", "name": "Deep Agentic Search (Subagent RAG)", "venue_year": "arXiv 2026",
        "scope": "Code_Repo_Specific", "primitives": ["RAG_Agent"], "media": ["Agent", "Management"],
        "storage": "Isolated subagent window returning free-text compressed handoff",
        "how_it_works": "Planner delegates repo exploration to isolated subagent to shield main window; empirical study compares against semantic vector index",
        "reported_evidence": "SWE-QA: Semantic index 65.2% vs Subagent search 46.2% (<0.5x cost); 41.8% subagent failures are silent handoff drops",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 1, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },

    # --- MEMORY & EXPERIENCE SIDE (Memory / Experience / Skill) ---
    {
        "id": "M14", "name": "CoALA", "venue_year": "TMLR 2024",
        "scope": "General", "primitives": ["Memory", "Experience"], "media": ["Memory", "Agent"],
        "storage": "Conceptual 4-part memory taxonomy (Working / Episodic / Semantic / Procedural)",
        "how_it_works": "Unifies language agents into Memory modules + Internal/External Action spaces + Decision procedure (propose/evaluate/select)",
        "reported_evidence": "Standard architectural blueprint organizing ReAct, Reflexion, Voyager, Generative Agents",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 0, "P3_intent_overwrite": 0, "P4_constraint_retention": 1, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M15", "name": "MemGPT / Letta", "venue_year": "arXiv 2023 / Prod 2025",
        "scope": "General", "primitives": ["Memory", "Maintain"], "media": ["Memory", "Management"],
        "storage": "OS-style virtual memory: Main Context (Core+FIFO) <-> Archival/Recall DB",
        "how_it_works": "Exposes memory-management tool calls (core_memory_replace, archival_search) & warning interrupts so LLM pages context in/out itself",
        "reported_evidence": "Deep memory retrieval GPT-4 32.1%->92.5%; heuristic paging still misses code deps",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 0, "P3_intent_overwrite": 1, "P4_constraint_retention": 1, "P5_faithfulness": 0, "P6_lossless_handoff": 1, "P7_repo_sync": 0},
    },
    {
        "id": "M16", "name": "A-MEM", "venue_year": "NeurIPS 2025",
        "scope": "General", "primitives": ["Memory", "Maintain"], "media": ["Memory"],
        "storage": "Zettelkasten interconnected note network (content/ts/keywords/tags/context/vec/links)",
        "how_it_works": "On write: generates rich note attributes -> finds kNN old notes -> LLM decides links & evolves neighbor context descriptions/tags dynamically",
        "reported_evidence": "LoCoMo GPT-4o-mini Temporal F1 45.85% vs MemGPT 25.52%, Multi-hop 27.02% vs 26.65%; Adversarial F1 50.03% < Full 69.23%",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 1, "P3_intent_overwrite": 1, "P4_constraint_retention": 1, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M17", "name": "Zep / Graphiti", "venue_year": "arXiv 2025",
        "scope": "General", "primitives": ["Memory", "Graph", "Maintain"], "media": ["Memory"],
        "storage": "Bi-temporal Knowledge Graph (episodic + semantic entity/edge with valid_at & invalid_at)",
        "how_it_works": "Incremental edge extraction; conflicting new facts invalidate old edges (setting invalid_at) instead of deleting; hybrid semantic+BM25+graph search without runtime LLM",
        "reported_evidence": "Strong temporal reasoning & knowledge-update accuracy with full audit trail on LongMemEval/DMR",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 1, "P3_intent_overwrite": 2, "P4_constraint_retention": 2, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 1},
    },
    {
        "id": "M18", "name": "Mem0", "venue_year": "arXiv 2025",
        "scope": "General", "primitives": ["Memory", "Maintain"], "media": ["Memory"],
        "storage": "Distilled atomic fact store + Hybrid Vector/BM25 + optional Graph Memory",
        "how_it_works": "Two-phase extract & update pipeline (ADD/UPDATE/DELETE/NOOP over candidate existing facts) minimizing prompt token footprint",
        "reported_evidence": "Low token latency & production adoption; fact distillation can lose verbatim code details",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 0, "P3_intent_overwrite": 2, "P4_constraint_retention": 1, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M19", "name": "LongMemEval Index-Retrieve-Read", "venue_year": "ICLR 2025",
        "scope": "General", "primitives": ["Memory", "Emb", "RAG_Agent"], "media": ["Memory"],
        "storage": "Turn-level verbatim store keyed by (raw text + extracted user facts) + timestamps",
        "how_it_works": "Key expansion keeps verbatim turns as values while augmenting retrieval keys with extracted facts + time-aware query range filtering + JSON Chain-of-Note reader",
        "reported_evidence": "M-set Recall@10 0.692->0.784, GPT-4o QA 0.670->0.720; proves key expansion beats replacing raw turns with summaries",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 0, "P3_intent_overwrite": 1, "P4_constraint_retention": 1, "P5_faithfulness": 1, "P6_lossless_handoff": 2, "P7_repo_sync": 0},
    },
    {
        "id": "M20", "name": "Reflexion & ExpeL", "venue_year": "NeurIPS 2023 / AAAI 2024",
        "scope": "General", "primitives": ["Experience"], "media": ["Memory", "Skill"],
        "storage": "Verbal reflection buffer (Reflexion) / Voted natural-language insight pool + success demos (ExpeL)",
        "how_it_works": "Extracts verbal lessons from trial-and-error pairs using ADD/UPVOTE/DOWNVOTE/EDIT operations; recalls insights + top-k demos at test time without weight updates",
        "reported_evidence": "ExpeL beats ReAct/Reflexion across 4 benchmarks; HotpotQA->FEVER transfer 59% vs 40.3%",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 0, "P3_intent_overwrite": 0, "P4_constraint_retention": 1, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M21", "name": "Voyager & AWM (Workflow Memory)", "venue_year": "2023 / ICML 2025",
        "scope": "General", "primitives": ["Experience"], "media": ["Skill"],
        "storage": "Executable verified code skill library (Voyager) / Induced reusable sub-routine workflows (AWM)",
        "how_it_works": "Induces frequently reused multi-step trajectories into callable skills/workflows, indexes by description embedding, injects into context on new long-horizon tasks",
        "reported_evidence": "AWM significantly improves Mind2Web & WebArena success while cutting redundant exploration steps",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 0, "P3_intent_overwrite": 0, "P4_constraint_retention": 1, "P5_faithfulness": 0, "P6_lossless_handoff": 1, "P7_repo_sync": 0},
    },
    {
        "id": "M22", "name": "ACE (Agentic Context Engineering)", "venue_year": "arXiv Late 2025",
        "scope": "General", "primitives": ["Experience", "Maintain"], "media": ["Skill", "Management"],
        "storage": "Structured evolving 'Living Playbook' (itemized delta rules with helpful/harmful counters)",
        "how_it_works": "3-role loop (Generator -> Reflector -> Curator) performs localized incremental delta updates & deduplication to prevent brevity bias and context collapse",
        "reported_evidence": "Matches/exceeds static prompts & prompt optimizers on agent/domain benchmarks with lower token overhead",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 0, "P3_intent_overwrite": 1, "P4_constraint_retention": 2, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 0},
    },
    {
        "id": "M23", "name": "MemCoder", "venue_year": "Tsinghua arXiv 2026-03",
        "scope": "Code_Repo_Specific", "primitives": ["Experience", "Memory", "Maintain"], "media": ["Memory", "Skill"],
        "storage": "Vector DB of structured 'Intent-to-Code' commit precedents + internalized verified solutions",
        "how_it_works": "1) Mines Git commit history into intent-to-code mappings; 2) Online Code Agent + Refining Agent feedback loop; 3) Crystallizes human-verified patches into long-term repo memory",
        "reported_evidence": "SWE-bench Verified +9.4% resolved rate over DeepSeek-V3.2 baseline",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 1, "P3_intent_overwrite": 1, "P4_constraint_retention": 1, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 2},
    },

    # --- COMPRESSION, MAINTENANCE & HARNESS SIDE (Compression / Maintain / Management / Harness) ---
    {
        "id": "M24", "name": "LLMLingua / LongLLMLingua / LLMLingua-2", "venue_year": "EMNLP 2023 / ACL 2024",
        "scope": "General", "primitives": ["Compression"], "media": ["Management"],
        "storage": "Stateless token-level pruned prompt stream",
        "how_it_works": "Uses small LM perplexity / question-aware contrastive PPL (or GPT-4 distilled token classifier) + doc reranking to drop low-information tokens",
        "reported_evidence": "Up to 20x compression; LongLLMLingua +21.4% on NQ; breaks code syntax & dependencies in repo tasks",
        "pain_scores": {"P1_re_read_74pct": 0, "P2_cross_file_hops": 0, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M25", "name": "ICAE / GistTokens / DMC (Latent/KV)", "venue_year": "2023-2024",
        "scope": "General", "primitives": ["Compression"], "media": ["Memory"],
        "storage": "Continuous memory slots / Gist KV states / Dynamically merged KV cache",
        "how_it_works": "Parametric/representation-level compression: LoRA autoencoder into 128 slots (ICAE), masked gist tokens, or Gumbel-sigmoid KV merging (DMC)",
        "reported_evidence": "4x-16x KV/context compression; lossy for exact identifiers/line numbers & requires open weights",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 0, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 0, "P6_lossless_handoff": 0, "P7_repo_sync": 0},
    },
    {
        "id": "M26", "name": "LongCodeZip", "venue_year": "arXiv 2025",
        "scope": "Code_Repo_Specific", "primitives": ["Compression"], "media": ["Management"],
        "storage": "Function-and-block bounded compressed code view (training-free)",
        "how_it_works": "Two-stage code-aware pruning: 1) coarse function ranking via instruction-conditional PPL; 2) fine block selection under adaptive token budget preserving AST boundaries",
        "reported_evidence": "Up to 5.6x compression on code completion/QA/summarization without accuracy drop; training-free",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 1, "P3_intent_overwrite": 0, "P4_constraint_retention": 0, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 0},
    },
    {
        "id": "M27", "name": "SWE-Pruner", "venue_year": "arXiv 2026-01",
        "scope": "Code_Repo_Specific", "primitives": ["Compression"], "media": ["Management", "Agent"],
        "storage": "Goal-conditioned line-skimmed code context",
        "how_it_works": "Agent emits explicit skimming goal (e.g. 'focus on error handling') -> lightweight 0.6B neural skimmer dynamically selects/prunes lines per turn",
        "reported_evidence": "SWE-bench Verified cuts 23%-54% tokens while improving success; up to 14.84x compression on LongCodeQA",
        "pain_scores": {"P1_re_read_74pct": 2, "P2_cross_file_hops": 1, "P3_intent_overwrite": 0, "P4_constraint_retention": 1, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 0},
    },
    {
        "id": "M28", "name": "LaMR (Multi-Rubric Latent Pruning)", "venue_year": "arXiv 2026",
        "scope": "Code_Repo_Specific", "primitives": ["Compression", "Graph"], "media": ["Management"],
        "storage": "Dual-axis (Semantic Evidence + Dependency Support) line-pruned context",
        "how_it_works": "Decomposes code relevance into Semantic Evidence CRF + Dependency Support CRF fused by query-conditioned MoE gating; auto-derives labels via AST analysis",
        "reported_evidence": "Wins 12/16 head-to-head multi-turn comparisons; saves up to 31% extra tokens & +3.5 EM on single-turn",
        "pain_scores": {"P1_re_read_74pct": 2, "P2_cross_file_hops": 2, "P3_intent_overwrite": 0, "P4_constraint_retention": 1, "P5_faithfulness": 1, "P6_lossless_handoff": 2, "P7_repo_sync": 0},
    },
    {
        "id": "M29", "name": "ACON", "venue_year": "ICML 2026",
        "scope": "General", "primitives": ["Compression", "Maintain"], "media": ["Management"],
        "storage": "Threshold-triggered compressed history + compressed tool observation",
        "how_it_works": "Optimizes natural-language compression guidelines offline from (full-pass, compressed-fail) trajectory pairs via Utility (UT) + Compression (CO) optimization; optional LoRA distillation",
        "reported_evidence": "AppWorld normal 56.5% vs 56.0% (peak 9.93K->7.33K tokens; generic prompt 43.5%); Hard still drops 39.7%->30.2%",
        "pain_scores": {"P1_re_read_74pct": 2, "P2_cross_file_hops": 0, "P3_intent_overwrite": 1, "P4_constraint_retention": 2, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 0},
    },
    {
        "id": "M30", "name": "Context-Folding (FoldGRPO)", "venue_year": "ByteDance/CMU 2025-10",
        "scope": "Hybrid", "primitives": ["Compression", "Maintain"], "media": ["Agent", "Management"],
        "storage": "Main working thread + ephemeral branched sub-trajectories folded into return summaries",
        "how_it_works": "Agent invokes explicit `branch` (offload noisy search) and `return` (collapse intermediate steps); trained via FoldGRPO with Unfolded-Token & Out-of-Scope process rewards",
        "reported_evidence": "32K active budget (10x smaller than 327K ReAct): BrowseComp-Plus 62.0% (+20pp RL), SWE-bench Verified 58.0% (+8.8pp RL)",
        "pain_scores": {"P1_re_read_74pct": 2, "P2_cross_file_hops": 1, "P3_intent_overwrite": 1, "P4_constraint_retention": 1, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 0},
    },
    {
        "id": "M31", "name": "LCM (Lossless Context Management)", "venue_year": "Voltropy 2026-02",
        "scope": "Hybrid", "primitives": ["Compression", "Maintain", "Memory"], "media": ["Harness", "Management"],
        "storage": "Immutable transactional DB (full verbatim truth) + Materialized hierarchical Summary DAG",
        "how_it_works": "Deterministic engine compacts older messages into hierarchical DAG summaries with lossless pointers; exposes `lcm_grep`/`lcm_expand` to recover exact original turns + `LLM-Map`",
        "reported_evidence": "Outperforms Claude Code across 32K-1M token OOLONG long-context eval (Opus 4.6, +4.5 pts)",
        "pain_scores": {"P1_re_read_74pct": 2, "P2_cross_file_hops": 1, "P3_intent_overwrite": 1, "P4_constraint_retention": 2, "P5_faithfulness": 2, "P6_lossless_handoff": 2, "P7_repo_sync": 1},
    },
    {
        "id": "M32", "name": "SWE-agent ACI & Claude Code / Codex Harness", "venue_year": "NeurIPS 2024 / Prod 2025-2026",
        "scope": "Code_Repo_Specific", "primitives": ["RAG_Agent", "Compression", "Maintain"], "media": ["Harness", "Skill", "Management"],
        "storage": "Paginated 100-line ACI views + Last-5 observation window + Disk `CLAUDE.md`/`MEMORY.md` + `/compact` checkpoints",
        "how_it_works": "Constrains tool output budget, lint-guards edits, collapses old observations to placeholders, reloads persistent markdown rules across compactions, isolates exploration in subagents",
        "reported_evidence": "SWE-bench Lite: ACI 18.0% vs Shell-only 11.0% vs RAG 2.67%; Last-5 obs (18.0%) beats full history (15.0%)",
        "pain_scores": {"P1_re_read_74pct": 2, "P2_cross_file_hops": 1, "P3_intent_overwrite": 1, "P4_constraint_retention": 1, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 1},
    },
    {
        "id": "M33", "name": "AgentRadio (Async Multi-Agent)", "venue_year": "arXiv 2026",
        "scope": "Code_Repo_Specific", "primitives": ["RAG_Agent", "Maintain"], "media": ["Management", "Agent"],
        "storage": "Asynchronous background message threads (`thread`, `message`, `wait`)",
        "how_it_works": "Decouples communication from execution so 4 specialized agents passively perceive mid-flight findings without waiting for phase-boundary handoffs",
        "reported_evidence": "SWE-Atlas QnA (124 tasks): 4-agent + AgentRadio 62.1% vs single Opus 4.6 32.3% (+29.8pp) / Opus 4.8 57.2%",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 2, "P3_intent_overwrite": 0, "P4_constraint_retention": 1, "P5_faithfulness": 1, "P6_lossless_handoff": 1, "P7_repo_sync": 0},
    },
    {
        "id": "M34", "name": "Verification Gate & State-Update Prompting", "venue_year": "2025 / ASE 2026",
        "scope": "Hybrid", "primitives": ["Maintain"], "media": ["Harness", "Management"],
        "storage": "Executable regression checkpoint + XML explicit per-turn state ledger",
        "how_it_works": "Runs prior test suite on each turn and retries with last-passing code on drop (Verification Gate); rebuilds structured XML state + end-of-prompt reminder (State-Update)",
        "reported_evidence": "Gate raises Turn-8 RPR DeepSeek-V3 75.8%->87.9%, Llama-3.1-8B 31.6%->47.3%; State-Update +32.6% info filtering, +14.1% QA, -59.4% tokens, -73.1% latency",
        "pain_scores": {"P1_re_read_74pct": 1, "P2_cross_file_hops": 0, "P3_intent_overwrite": 1, "P4_constraint_retention": 2, "P5_faithfulness": 2, "P6_lossless_handoff": 1, "P7_repo_sync": 1},
    },
]


def main() -> None:
    by_scope = Counter(m["scope"] for m in METHODS)
    by_prim: Counter[str] = Counter()
    by_media: Counter[str] = Counter()
    for m in METHODS:
        for p in m["primitives"]:
            by_prim[p] += 1
        for md in m["media"]:
            by_media[md] += 1

    # Compute exact gap coverage across all 34 methods, and specifically across Code_Repo_Specific + Hybrid methods
    gap_summary: dict[str, Any] = {}
    for pk in PAIN_KEYS:
        strong_all = [m["name"] for m in METHODS if m["pain_scores"][pk] == 2]
        partial_all = [m["name"] for m in METHODS if m["pain_scores"][pk] == 1]
        strong_code = [m["name"] for m in METHODS if m["scope"] in ("Code_Repo_Specific", "Hybrid") and m["pain_scores"][pk] == 2]
        avg_all = round(sum(m["pain_scores"][pk] for m in METHODS) / len(METHODS), 2)
        code_ms = [m for m in METHODS if m["scope"] in ("Code_Repo_Specific", "Hybrid")]
        avg_code = round(sum(m["pain_scores"][pk] for m in code_ms) / len(code_ms), 2)
        gap_summary[pk] = {
            "strong_count_all": len(strong_all),
            "partial_count_all": len(partial_all),
            "strong_count_code_or_hybrid": len(strong_code),
            "avg_score_all_0to2": avg_all,
            "avg_score_code_0to2": avg_code,
            "strong_code_examples": strong_code,
            "strong_general_examples": [m["name"] for m in METHODS if m["scope"] == "General" and m["pain_scores"][pk] == 2],
        }

    # Check how many methods simultaneously score >= 2 on (P2 cross-file + P3 intent overwrite + P6 lossless)
    joint_all3 = [
        m["name"] for m in METHODS
        if m["pain_scores"]["P2_cross_file_hops"] >= 2
        and m["pain_scores"]["P3_intent_overwrite"] >= 2
        and m["pain_scores"]["P6_lossless_handoff"] >= 2
    ]
    joint_code_overwrite = [
        m["name"] for m in METHODS
        if m["scope"] in ("Code_Repo_Specific", "Hybrid")
        and m["pain_scores"]["P3_intent_overwrite"] >= 2
    ]

    out = {
        "total_methods": len(METHODS),
        "by_scope": dict(by_scope),
        "by_primitive": dict(by_prim),
        "by_media": dict(by_media),
        "gap_coverage_matrix": gap_summary,
        "joint_cross_file_plus_overwrite_plus_lossless": joint_all3,
        "code_or_hybrid_with_strong_intent_overwrite": joint_code_overwrite,
        "methods": METHODS,
    }

    out_p = Path(str(Path(__file__).resolve().parent.parent / "reports" / "methods_mechanism_catalog.json"))
    out_p.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Built catalog: {len(METHODS)} methods -> {out_p} ({out_p.stat().st_size:,} bytes)")
    print("By scope:", dict(by_scope))
    print("By primitive:", dict(by_prim))
    print("By media:", dict(by_media))
    print("\n=== GAP COVERAGE MATRIX (0..2 scale) ===")
    for pk, gv in gap_summary.items():
        print(f"  {pk:26s} | all_strong={gv['strong_count_all']:2d} | code_strong={gv['strong_count_code_or_hybrid']:2d} | avg_code={gv['avg_score_code_0to2']:.2f} | code_leaders={gv['strong_code_examples']}")
    print("\nCode/Hybrid strongly addressing P3_intent_overwrite:", joint_code_overwrite)
    print("Methods strongly addressing P2+P3+P6 simultaneously:", joint_all3)


if __name__ == "__main__":
    main()
