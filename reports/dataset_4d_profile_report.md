# 主流仓库级问答（RepoQA）数据集四维实测画像报告

> **对齐导师手写笔记红笔四问**：`<问题有哪些> | 问题关联` · `数据源是什么` · `时间 <新近一年>` · `语言`
> **数据来源**：全部数字均由 `etl_normalize.py` + `profile_datasets.py` 对实拉原始数据直接计算得出（零手填、零估算）。

## 一、全局总览表（实测样本量、仓库数、语言、时间、证据与评测媒介）

| 数据集 | 实测条数 | 唯一仓库数 | 语言数 | Top-3 语言 | 含精确 Commit SHA | 含行/文件证据或 Checklist | 多轮 / 关联信号 | 评测媒介 |
|---|---:|---:|---:|---|---:|---:|---|---|
| **RepoProbe** | 500 | 50 | 15 | Python(108), TypeScript(101), Shell(55) | 100.0% | 99.8% | 单轮 | `atomic_weighted_checklist_10pt` |
| **SWE-QA** | 720 | 15 | 1 | Python(720) | 100.0% | 75.4% | 单轮 | `llm_judge_5dim_100pt` |
| **StackRepoQA** | 1,318 | 134 | 1 | java(1318) | 0.0% | 0.0% | 单轮 | `llm_judge_4dim_10pt_vs_so_accepted` |
| **SWE-Explore** | 848 | 203 | 10 | Python(547), Go(84), JavaScript(40) | 0.0% | 100.0% | 单轮 | `line_ndcg500_recall_ctxeff` |
| **SWE-Atlas-QnA** | 124 | 11 | 4 | Python(44), Go(44), C(26) | 100.0% | 100.0% | 单轮多段(均 2.7 子问) | `harbor_structured_rubric_verifier` |
| **CodeRepoQA (8-repo 5-lang pilot)** | 6,815 | 8 | 4 | Python(2815), Java(2000), TypeScript(1000) | 0.0% | 0.0% | 多轮 92.5% | `lexical_bleu_rouge_last_maintainer_reply` |

## 二、维度一：`<问题有哪些>`（题型分布与细粒度分类实测）

### RepoProbe（n = 500）
- **L1 疑问词分布**：`Other`: 294 (58.8%) · `How`: 132 (26.4%) · `What`: 53 (10.6%) · `Where`: 11 (2.2%) · `Why`: 9 (1.8%) · `When`: 1 (0.2%)
- **官方 L2 类别分布**：`Implementation Details`: 359 (71.8%) · `Project Architecture`: 92 (18.4%) · `Business Logic`: 49 (9.8%)
- **难度分布**：`Medium`: 500
- **原子 Checklist 条数**：均值 3.66 条/题，中位数 4.0 条

### SWE-QA（n = 720）
- **L1 疑问词分布**：`What`: 185 (25.7%) · `How`: 183 (25.4%) · `Why`: 178 (24.7%) · `Where`: 173 (24.0%) · `Other`: 1 (0.1%)
- **金标答案自带代码文件引用**：543/720 (75.4%)；明确跨 ≥2 文件引用：328 (45.6%)

### StackRepoQA（n = 1,318）
- **L1 疑问词分布**：`Other`: 896 (68.0%) · `How`: 325 (24.7%) · `What`: 58 (4.4%) · `Why`: 28 (2.1%) · `Where`: 8 (0.6%) · `When`: 3 (0.2%)
- **人工相关性标注**：相关 (`Yes`) = **1069** (81.1%)，无关对照 (`No`) = **249** (18.9%)

### SWE-Atlas-QnA（n = 124）
- **L1 疑问词分布**：`How`: 65 (52.4%) · `Other`: 45 (36.3%) · `What`: 6 (4.8%) · `Why`: 4 (3.2%) · `Where`: 4 (3.2%)
- **官方 L2 类别分布**：`Architecture & system design`: 44 (35.5%) · `Root-cause analysis`: 37 (29.8%) · `Code onboarding`: 28 (22.6%) · `Security`: 11 (8.9%) · `API & library usage / integration`: 4 (3.2%)
- **单题内部子问个数 (`?`)**：均值 **2.73**、中位数 2.0、最高 10（天然可拆解为多步/多轮查询链）
- **结构化 Rubric 核验项**：均值 10.36 条/题

## 三、维度二：`<问题关联>`（CodeRepoQA 真实多轮交互与 Issue 关联边实测）

本次对 **CodeRepoQA 8 个跨 5 语言仓库完整 ZIP**（`py-tree-sitter`, `PyMySQL`, `rich`, `fastapi`, `guava`, `dubbo`, `nest`, `vue`，共扫描 **30,791 条真实 Issue**）做全量流式统计：
- **多轮比例（≥2 轮）**：28,318/30,791（**92.0%**）；轮次均值 **4.94**、中位数 **3.0**、90 分位 **9**
- **原生跨问题图谱关联边（`<问题关联>` 真实密度）**：
  - `cite`（主动引用其他 Issue/PR）：**6,243**（20.3%）
  - `cited_by`（被其他 Issue/PR 引用）：**7,864**（25.5%）
  - `fixed_by`（绑定修复 PR）：**1,161**（3.8%）
  - `duplicate`（重复关联）：**0**（0.0%）
- **提问者后续轮次（User Follow-up）意图迁移动作分布（启发式初筛）**：
  - `continue_context`：28,378（43.3%）
  - `clarify_follow_up`：14,321（21.9%）
  - `error_feedback`：9,350（14.3%）
  - `switch_or_modify`：5,319（8.1%）
  - `modify_condition`：4,133（6.3%）
  - `add_constraint`：3,983（6.1%）

## 四、维度三：`时间 <新近一年>` 与抗污染对比实测

- **RepoProbe**：`2024`: 359 (71.8%) · `2025_2026_recent`: 141 (28.2%)
- **StackRepoQA**：`pre_2022`: 1091 (82.8%) · `2022_2023`: 173 (13.1%) · `2024`: 45 (3.4%) · `2025_2026_recent`: 9 (0.7%)
- **SWE-QA**：`swe_bench_v1_static`: 576 (80.0%) · `swe_bench_live_v2`: 144 (20.0%)
- **SWE-Explore**：`unknown`: 848 (100.0%)
- **CodeRepoQA (8 仓全量 Issue 创建年份)**：`2024`: 800 (2.6%) · `2023`: 2,044 (6.6%) · `2022`: 2,891 (9.4%) · `2021`: 3,502 (11.4%) · `2020`: 3,967 (12.9%) · `2019`: 4,178 (13.6%) · `2018`: 3,676 (11.9%) · `2017`: 3,368 (10.9%)

## 五、维度四：`语言`覆盖全景对比

- **RepoProbe**（15 语）：Python: 108 · TypeScript: 101 · Shell: 55 · Lua: 53 · Go: 30 · Swift: 25 · Rust: 25 · QML: 22 · C++: 15 · C#: 15 · Ruby: 13 · JavaScript: 12
- **SWE-Explore**（10 语）：Python: 547 · Go: 84 · JavaScript: 40 · TypeScript: 38 · Rust: 31 · Java: 30 · PHP: 28 · C: 27 · Ruby: 22 · C++: 1
- **SWE-Atlas-QnA**（4 语）：Python: 44 · Go: 44 · C: 26 · TypeScript: 10
- **SWE-QA**（1 语）：Python: 720
- **StackRepoQA**（1 语）：java: 1318

## 六、直接面向自建数据集的实测结论

1. **为什么不能只拿现成单轮库直接做**：`SWE-QA`（全 Python）、`StackRepoQA`（全 Java + 无 Commit SHA + 老问题污染重）、`RepoProbe`（时间最新 2024–2025 + 15 语 + 原子 Checklist，但全为单轮且缺文件行号）各有明显短板。
2. **为什么不能直接拿 `CodeRepoQA` 原始 Issue 评测**：虽然天然多轮且自带高密度 `cite/cited_by/fixed_by` 关联边，但 90%+ Issue 集中在 2024 之前且无 Commit 快照与可执行/Checklist 验收。
3. **最优组合构造配方（落地导师图 1 + 图 2）**：
   - **选库与时间控制**：沿用 `RepoProbe` 范式，严选 **2025–2026 近一年新建/活跃多语言仓库**，用 `fetch_snapshot.py` 拉取无 `.git` 快照；
   - **问题关联与多轮链**：借鉴 `CodeRepoQA` 的真实多轮追问 + `SWE-Atlas-QnA` 的多段架构递进子问，构造显式标注 **`Init → Add → Modify → Switch/Revoke`** 的 4 轮查询链；
   - **真理解与高质量评测**：结合 `strip_docs.py`（`code-only` 去文档质检）+ `SWE-Explore` 行级证据定位 + `RepoProbe` 原子 Checklist，在每条链上直接输出导师图 1 底部的 **`[Query1 ✓, Query2 ✓, Query3 ✓, Query4 ✗]`** 链式存活与衰退曲线。