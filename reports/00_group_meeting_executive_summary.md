# 仓库级多轮问答与长时程代码代理 · 组会一站式总览（Phase 1–4 完整交付导航）

> **汇报定位**：严格对齐导师三页手写笔记（[解析与总规划](./advisor_notes_roadmap.md)）中图 3 的 **四条前置实证指令（① 数据集肉眼精读 → ② 长程任务拆解 → ③ 方法与媒介机制整理 → ④ 多轮 Metric 体系）**。全部四阶段工作均已完成代码实跑验证并双活同步至本地与 **20 TiB Google Drive 云盘研究湖**（`gdrive:RepoQA_Research_Hub/`），可直接用于组会汇报与下一步论文立项拍板。  
> **更新日期**：2026-11-30

---

## 一、四阶段核心结论一图看全（对应导师手写笔记图 3 ①–④）

```mermaid
flowchart LR
    P1["Phase 1 · 数据集本身\n6 代码 + 5 NLP = 11 库实拉精读\nCodeRepoQA 58.5万条 2025-26为0%\n13.76%短尾脏贴 + 跨仓Issue边"]
    P2["Phase 2 · 长程任务拆解\n5 代码 + 2 通用 = 2,879 题量化\n74.29%文件重访 · 3.52x读改漏斗\nS1-S5 双向无损拆解为 4 轮链"]
    P3["Phase 3 · 方法与媒介矩阵\n34 方法 × 7 原语 × 5 媒介实算\n代码域强解 P3(意图覆写)=0!\n同时强解 P2+P3+P6=0 -> VEG-IL"]
    P4["Phase 4 · 多轮 Metric 体系\n16 基准谱系 + MT-RepoMetric v1.0\n实证 ROUGE 排名倒挂(M1垫底)\n双Oracle四层归因 + 纯Python引擎"]
    P5["★ Phase 5 · 立项落地\n04_our_benchmark (2025-26)\nQwen/GPT/Claude/DS 基线\nVEG-IL 消融与论文冲刺"]

    P1 --> P2 --> P3 --> P4 --> P5
```

---

## 二、各阶段最硬核实证发现（一页速览）

| 阶段 & 对应手写笔记 | 覆盖对象与实证规模 | 最核心量化发现（全由脚本实算，零凭空估算） | 主报告与可执行资产 |
| :--- | :--- | :--- | :--- |
| **前置基建 · 云端数据湖** | 20 TiB Google Drive (`gdrive:RepoQA_Research_Hub/`) + Colab CPU High-RAM | 全量归档 `CodeRepoQA` 30 仓（**585,687 条** → `469.6 MB` Parquet）、`SWE-QA` **15 个零 `.git` 快照** + **15 个去文档 `stripped_code_only` 镜像**、10+ 代码与 NLP/Agent 原始基准（已释放全部算力，`0 active sessions`）。 | [01_repoqa_cloud_etl_cpu.ipynb](../colab_notebooks/01_repoqa_cloud_etl_cpu.ipynb)<br/>[dataset_4d_profile_report.md](./dataset_4d_profile_report.md) |
| **Phase 1 · 看数据本身**<br/>（图 3 ① + 4 维度 + NLP） | **6 代码基准 + 5 NLP 多轮基准 = 11 库**（全量/真样本精读） | ① **时效断层**：`CodeRepoQA` 58.5 万条中 **2025–2026 为 0%**，`StackRepoQA` 82.8% 在 2022 前；② **脏贴与双语混杂**：`react` **13.76%（1,601 条）** 末评 `< 40` 字符，`dubbo` **58.3%** 含中文；③ **原生图谱金矿**：挖出同仓 + 跨上下游生态边（如 `fastapi→starlette`、`terraform #30443→#30493→#33730`、`react #29092→#29164`）；④ **NLP 机制可迁移**：`TopiOCQA` 实体跳跃 → 代码符号跳转，`MT-Bench-101/MultiChallenge/LongMemEval` 补齐意图分类、二值 Rubric 与记忆覆写。 | [01_dataset_casebook_and_nlp_comparison.md](./01_dataset_casebook_and_nlp_comparison.md)<br/>[casebook_extracts.json](./casebook_extracts.json)<br/>[export_casebook.py](../pipelines/export_casebook.py) |
| **Phase 2 · 长程拆出来看**<br/>（图 3 ② + 图 1 双向转化） | **5 代码 + 2 通用 Agent = 7 库 / 2,879 题** | ① **探索耗损触目惊心**：`SWE-Explore` 848 轨迹中位 **78 步**（最高 471 步）、**3.52× 读改漏斗**、**74.29% 文件重复回看率**（中位 79.09%）；② **跨文件复杂度阶梯**：`SWE-bench_Pro` 均 **4.87** 文件（HARD 需求 **17.59 条**、接口 **3.51 个**、F2P **45.92**）、`FeatureBench` **14.44** 文件、`LoLBench` **30.36** 文件；③ **打通双向转化**：建立 **S1–S5 ↔ 4 轮意图链** 双向无损拆解，并用真实 `secdev/scapy`（12 rubric）与 `ansible/ansible`（5 文件/6 需求）端到端示范。 | [02_long_horizon_task_decomposition.md](./02_long_horizon_task_decomposition.md)<br/>[long_horizon_extracts.json](./long_horizon_extracts.json)<br/>[decompose_long_horizon.py](../pipelines/decompose_long_horizon.py) |
| **Phase 3 · 方法与媒介矩阵**<br/>（图 3 ③ + 图 2 五大媒介） | **34 标杆方法/系统** × **7 大原语** × **5 大媒介** × **7 大痛点** | ① **反直觉检索结论**：`Deep Agentic Search` 实测语义检索 **65.2% (`$0.32`)** 胜过子代理搜索 **46.2% (`$0.74`)**，**41.8%** 子代理失败源于交接丢事实（91% 静默自信答错）；② **压缩五代跃迁**：`LaMR`（双 CRF 保护依赖）+ `Context-Folding`（活跃窗压 90%）+ `LCM`（无损不可变原库 + DAG）是代码长程最优解；③ **绝对蓝海缺口**：全 34 方法中代码/混合域强解 **`P3（多轮意图覆写/撤销）` = 0 个**（均分 0.24/2），同时强解 **`P2+P3+P6` = 0 个**！提出可插拔最小架构 **`VEG-IL`（双轨版本化证据图 + 双时态意图台账）**。 | [03_methods_mechanism_matrix.md](./03_methods_mechanism_matrix.md)<br/>[methods_mechanism_catalog.json](./methods_mechanism_catalog.json)<br/>[build_methods_matrix.py](../pipelines/build_methods_matrix.py) |
| **Phase 4 · 多轮 Metric 体系**<br/>（图 3 ④ + 图 1 链式 + 图 2） | **16 前沿指标谱系** + **`MT-RepoMetric v1.0`** + **可执行评分引擎** | ① **实证排名倒挂**：在真实 `ansible` & `scapy` 4 轮链 5 画像仿真中，`ROUGE-L` 把唯一全对的忠实改写系统 `M1`（`0.322`）排**倒数第 1**，却把过期复活型 `M2`（`0.936`）和末轮失忠型 `M3`（`0.868`）评为冠亚军；② **五维严格公式落地**：`WACS_t`（正+负惩罚）+ `S(1..T)/FFT/pass^k/U` + 原创 **`ACR / SCRR↓`**（区分活跃遗忘与过期复活）+ Commit 快照校验 `G-F1 / AFR / UsageGap` + 双 Oracle 四层守恒归因；③ **代码即用**：纯标准库 `eval_multiturn_metrics.py` 通过 **10/10 数学单元测试**。 | [04_multiturn_metric_framework.md](./04_multiturn_metric_framework.md)<br/>[multiturn_metric_simulation.json](./multiturn_metric_simulation.json)<br/>[eval_multiturn_metrics.py](../pipelines/eval_multiturn_metrics.py) |

---

## 三、研究定位一句话总结（可直接放组会第 1 页 PPT）

> **Benchmark 缺口（数据）**：现有仓库级问答要么是老旧单轮/多轮脏贴（`CodeRepoQA` 2025–2026 为 0%、`react` 13.76% 短尾封贴），要么虽新近却无多轮意图演变（`RepoProbe` / `SWE-Atlas` 全单轮）；  
> **Method 缺口（方法）**：34 个前沿系统中，代码域强解决 **「多轮用户意图覆写/撤销 (`P3`)」** 的方法为 **0 个**，同时打通 **跨文件依赖 (`P2`) + 意图覆写 (`P3`) + 无损交接压缩 (`P6`)** 的方法为 **0 个**；  
> **Metric 缺口（评测）**：`Text Similarity` 在多轮仓库问答中引发彻底排名倒挂，`Multi-IF / Regression Accumulation` 无法区分合法覆写与退化，`LongMemEval` 容忍新旧并提——需要 **`MT-RepoMetric v1.0`** 实现链式存活 `[Q1✓→Q2✓→Q3✓→Q4×]`、过期复活 `SCRR↓`、抗误导忠实 `AFR` 与双 Oracle 四层归因。

---

## 四、提请导师拍板的 3 项 Phase 5 立项决策（决定下一步直接动手）

组会汇报后，只要导师确认以下 3 个参数，即可依托已建好的 Google Drive 研究湖与 `eval_multiturn_metrics.py` 立即启动 **Phase 5（自建基准 + 四大家族基线 + `VEG-IL` 消融实验）**：

1. **决策 1 · 论文主叙事定位（Benchmark + Method 双轨 vs 侧重其一）**：
   - **推荐方案（双贡献顶会打法）**：① 构建 **`MT-RepoBench`（`04_our_benchmark/`，2025–2026 近一年 4–5 种语言、10–15 仓、约 120–150 条 4 轮意图演变链 = 480–600 轮，每链带零 `.git` + `code-only` 双镜像与正负向原子 Rubric）**；② 配套 **`MT-RepoMetric v1.0`**；③ 提出免微调可插拔方法 **`VEG-IL`**（双轨版本化证据图 + 双时态意图台账），在 `Qwen / GPT / Claude / DeepSeek` 上验证其在 `S(4)`、`SCRR↓`、`AFR` 与 `Revisit%` 上的显著收益。
2. **决策 2 · 评测任务形态优先级（图 1 中间三类）**：
   - **推荐方案**：以 **`Multi-Turn RepoQA`（只读多轮架构/根因/契约问答，含 `Init → Switch/Hop → Add/Modify/Revoke → Adversarial-SA`）为主赛道**，并在 20–30 条核心链上附带 **`Issue / Generation` 可执行回归验证子集**，兼顾高覆盖率与硬执行说服力。
3. **决策 3 · Phase 5 第一批试点规模（Pilot Sprint）**：
   - **推荐方案**：先用 **1 周** 构造 **20 条精品种子链（Python / TypeScript / Go / Rust 4 语 × 5 链 = 80 轮，2025–2026 真实 Commit，人工精修每一条正向/负向 Verifier）**，跑通 **4 底座（`Qwen / GPT / Claude / DeepSeek`）× 3 基线（`B0 Full Raw` / `B1 Rolling /compact` / `VEG-IL`）+ 2 Oracle 探针**，拿到首张真实实测主表与人工 Judge 校准 $\kappa$ 后再扩量至全量集。
