# 仓库级多轮问答与长时程代码代理 · 研究枢纽（Phase 1–4 完整交付）

> 🌐 **推荐导师直接打开在线汇报网页（免登录、原生渲染 LaTeX 公式 + Mermaid 流程图 + Python/JSON 代码高亮）**：  
> **👉 https://jinzhongxuan2-glitch.github.io/mt-repoqa-research-hub/**
>
> 📦 **一键打包下载全部报告 + 脚本 + 实测 JSON（仅 234 KB）**：  
> 👉 [mt_repoqa_phase1_4_full_bundle.zip](downloads/mt_repoqa_phase1_4_full_bundle.zip)

---

## 一、快速导航（对齐导师手写笔记图 3 ①–④）

| 模块 | 汇报文档 | 核心实证结论 | 配套代码与数据 |
| :--- | :--- | :--- | :--- |
| **📌 组会一站式总览** | [00_group_meeting_executive_summary.md](reports/00_group_meeting_executive_summary.md) | 四阶段核心发现一页速览 + Phase 5 三项立项拍板菜单 | 全部 4 阶段索引 |
| **🗺️ 导师笔记解析** | [advisor_notes_roadmap.md](reports/advisor_notes_roadmap.md) | 三页手写笔记逐字梳理与五阶段科研总规划 | — |
| **📊 Phase 0 · 云端数据湖** | [dataset_4d_profile_report.md](reports/dataset_4d_profile_report.md) | 20 TiB Google Drive 研究湖落地，`CodeRepoQA` 全量 585,687 条四维实测 | [dataset_4d_summary.csv](reports/dataset_4d_summary.csv) · [coderepoqa_full_30repo_stats.json](reports/coderepoqa_full_30repo_stats.json) |
| **🔍 Phase 1 · 看数据本身** | [01_dataset_casebook_and_nlp_comparison.md](reports/01_dataset_casebook_and_nlp_comparison.md) | 6 代码 + 5 NLP = 11 库肉眼精读：`CodeRepoQA` 2025–2026 为 **0%**、`react` 13.76% 短尾脏贴、挖出跨仓 Issue 图谱边 | [export_casebook.py](pipelines/export_casebook.py) · [casebook_extracts.json](reports/casebook_extracts.json) |
| **🧩 Phase 2 · 长程任务拆解** | [02_long_horizon_task_decomposition.md](reports/02_long_horizon_task_decomposition.md) | 7 基准 2,879 题拆解：`SWE-Explore` **74.29% 文件重访率** + 3.52× 读改漏斗；建立 **S1–S5 ↔ 4 轮意图链** 双向转化 | [decompose_long_horizon.py](pipelines/decompose_long_horizon.py) · [long_horizon_extracts.json](reports/long_horizon_extracts.json) |
| **⚙️ Phase 3 · 方法与媒介矩阵** | [03_methods_mechanism_matrix.md](reports/03_methods_mechanism_matrix.md) | 34 方法 × 7 原语 × 5 媒介实算：代码域强解 **`P3（意图覆写）= 0`**，强解 `P2+P3+P6 = 0` → 提出 **`VEG-IL`** 架构 | [build_methods_matrix.py](pipelines/build_methods_matrix.py) · [methods_mechanism_catalog.json](reports/methods_mechanism_catalog.json) |
| **📐 Phase 4 · 多轮 Metric 体系** | [04_multiturn_metric_framework.md](reports/04_multiturn_metric_framework.md) | 16 基准谱系 + **`MT-RepoMetric v1.0`**；实证 `ROUGE-L` 彻底排名倒挂（`M1` 0.322 垫底 vs `M2` 0.936 夺冠）；双 Oracle 四层归因 | [eval_multiturn_metrics.py](pipelines/eval_multiturn_metrics.py) · [multiturn_metric_simulation.json](reports/multiturn_metric_simulation.json) |

---

## 二、快速本地复现 `MT-RepoMetric v1.0` 评测引擎（零第三方依赖）

```bash
python pipelines/eval_multiturn_metrics.py --run-demo
```

- 纯 Python 3.12 标准库实现，内置 **10/10 数学单元测试** 与 Phase 2 真实 `ansible/ansible` & `secdev/scapy` 4 轮链的 5 画像对抗仿真。
- 大型原始数据集与 15 个零 `.git` / `stripped_code_only` 代码仓快照（共 3.31 GiB）统一存放在研究云盘 `gdrive:RepoQA_Research_Hub/`，不占用本地存储。
