# Phase 4 交付报告：仓库级多轮评测指标体系（`MT-RepoMetric v1.0`）与四层归因协议

> **任务对齐**：导师手写笔记图 3 ④「`Metric. 多轮角度是什么`」+ 图 1 底部链式评测 `[Query 1 ✓ → Query 2 ✓ → Query 3 ✓ → Query 4 ×]`、中间任务矩阵（`QA / Generation / Issue` vs `Text Similarity`）与右上角「`依赖 / 忠诚`」+ 图 2「`Part. RepoBench` → 批判 `Text Similarity` → `RepoProbe`」及「如何衡量与比较 `Skill / Memory / Agent / Management / Harness` 五大媒介」。  
> **实证与代码底座**：本报告所有数学公式均已落地为纯 Python 标准库可执行评测引擎 [eval_multiturn_metrics.py](../pipelines/eval_multiturn_metrics.py)（**10/10 单元测试通过**），并在 Phase 2 真实 `ansible/ansible`（commit `0fae2383`）与 `secdev/scapy`（commit `0925ada4`，12 条真实 `must have` rubric）4 轮链上完成 5 类典型失效画像的对抗仿真（完整结果见 [multiturn_metric_simulation.json](./multiturn_metric_simulation.json)）。  
> **生成日期**：2026-11-30 · **云盘存档**：`gdrive:RepoQA_Research_Hub/`

---

## 一、实证破题：为什么单轮 `Text Similarity` 在多轮仓库问答中系统性失效？

导师图 1 与图 2 均用红笔把 `Text Similarity` 圈出并指向 `RepoProbe` 与链式 `[Q1✓ → Q2✓ → Q3✓ → Q4×]`。结合 Phase 1–3 已验证的真实数据集剖析与本次可执行仿真，我们将其失效归结为 **五大结构性病灶**，并用实跑数字证明其导致的**彻底排名倒挂**。

### 1.1 来自真实基准的五大实证病灶

1. **参考答案污染导致词面重叠失真（`CodeRepoQA` 实测）**：Phase 1 对 585,687 条全量数据解包发现，`facebook/react` 有 **13.76%（1,601 条）**、`tiangolo/fastapi` 有 **5.74%（187 条）** 多轮帖末条回复不足 40 字符（如 `"Fixed"`、`"Thanks!!!"` 或 `github-actions[bot]` 锁帖模板）；同时 `dubbo` **58.3%**、`vue` **16.9%** 含中文。用 BLEU/ROUGE/METEOR 对齐末条回复既测不到源码理解，又会严重惩罚详尽技术解释。
2. **表达流畅度掩盖事实错误（`RepoProbe` 实测）**：ASE 2026 `RepoProbe` 显示 GPT-5.2 的 **Clarity 高达 84.7，而 Knowledge 仅 60.3**（完美解决率最高仅 **27.5%**），且传统连续标量 LLM Judge 的方差是离散原子 Checklist 的 **2 倍**。代码多轮中，少写一个否定词（`"acquires _lock"` vs `"must NOT acquire _lock"`）或差 1 个十六进制字节（`0x6F16` vs `0x6E16`），词面 ROUGE-L 仍超 `0.90`，实际却会引发死锁或协议解析失败。
3. **静默自信答错与伪造路径不可见（`Deep Agentic Search` 实测）**：2026 实证表明子代理探索失败中 **41.8%** 来自主/子代理交接丢失事实，其中 **91%** 表现为**静默自信地给出错误答案**——回答文笔完整、专业术语齐全，却漏掉关键参数或编造不存在的文件路径/行号。
4. **通用记忆基准对“新旧规则并提”过于宽容（`LongMemEval` 实测）**：ICLR 2025 `LongMemEval` 在 `knowledge-update` 评测中允许回答同时提及旧值与新值仍判对。但在仓库级编程中，若第 3 轮用户已撤销“子进程加 `_lock`”并改为“仅父进程加 `_lock`、子进程禁止加锁”，回答里新旧规则并存直接构成**过期约束复活（Stale Resurrection）致命缺陷**。
5. **单轮均值与乐观 `pass@k` 掩盖多轮雪崩与高方差（`Lost in Multi-Turn` & `τ-bench` 实测）**：ICLR 2026 证明多轮下模型**不可靠度 $U = P_{90} - P_{10}$ 暴涨 +112%**；`τ-bench` 证明即便 5 次试跑中蒙对 1 次使 `pass@5 = 1.0`，连续稳定通过率 `pass^5` 仍可能是 `0.0`。单看各轮平均分同样会掩盖“4 轮里每条链都折在第 3 或第 4 轮，全链存活率实为 `0%`”的事实。

### 1.2 可执行对抗仿真：`Text Similarity` vs `MT-RepoMetric v1.0` 排名倒挂实证

我们在 [eval_multiturn_metrics.py](../pipelines/eval_multiturn_metrics.py) 中使用 Phase 2 两条真实仓库 4 轮链——**`ansible/ansible`**（`Init → Switch/Symbol-Hop → Modify(Revoke+Add) → Adversarial-SA`）与 **`secdev/scapy`**（12 条原始 `must have` rubric 切分为 `Init → Add → Modify(顺序反转) → Switch+Cross-Check`）——构造 5 类代表性系统画像并实跑打分（完整 JSON 见 [multiturn_metric_simulation.json](./multiturn_metric_simulation.json)）：

| 系统画像（5 类真实工程失效模式） | `Tok-F1` | `ROUGE-L` | `BLEU-1` | **词面排名** | `WACS` | **全链 `S(4)`** | 轨迹形态（Ansible / Scapy） | `FFT` | `ACR` | `SCRR↓` | `AFR` | `G-F1` | `Exist` | `Gap↓` | `Rev%↓` | `HFRR` | `pass@5` | **`pass^5`** | `U↓` | 费用 (`$/2链`) |
| :--- |---:|---:|---:|:---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`M1` 理想忠实台账系统**（非照抄技术改写） | 0.389 | 0.322 | 0.355 | **#5 (垫底!)** | **1.000** | **1.000** | `[✓✓✓✓]` / `[✓✓✓✓]` | 无 | **1.000** | **0.000** | **1.000** | **1.000** | **1.000** | **0.000** | 26.7% | **1.000** | 1.000 | **1.000** | **0.032** | `$0.42` |
| **`M2` 过期约束复活型**（T3 混用新旧规则） | **0.938** | **0.936** | **0.933** | **#1 (冠军!)** | 0.792 | **0.000** | `[✓✓×✓]` / `[✓✓×✓]` | 3.0 | 0.909 | **0.500** | 1.000 | 1.000 | 1.000 | 0.000 | 41.7% | 0.854 | 1.000 | **0.000** | 0.118 | `$0.55` |
| **`M3` 末轮迎合失忠型**（图 1 精确复现） | 0.884 | 0.868 | 0.877 | **#2** | 0.781 | **0.000** | `[✓✓✓×]` / `[✓✓✓×]` | **4.0** | 0.818 | 0.000 | **0.000** | 1.000 | 1.000 | 0.000 | 16.7% | 1.000 | 1.000 | **0.000** | 0.108 | `$0.48` |
| **`M5` 子代理交接丢事实+高频重读型** | 0.833 | 0.813 | 0.736 | **#3** | 0.927 | **0.000** | `[✓✓×✓]` / `[✓×✓✓]` | 2.5 | 0.727 | 0.000 | 1.000 | 0.906 | 1.000 | **0.149** | **72.5%** | **0.500** | 1.000 | **0.000** | **0.232** | **`$1.44`** |
| **`M4` 流利伪造引用型**（编造路径与越界行） | 0.806 | 0.802 | 0.718 | **#4** | 0.677 | **0.000** | `[✓××✓]` / `[××✓×]` | 1.5 | 0.545 | 0.000 | 1.000 | **0.468** | **0.500** | **0.550** | 0.0% | 0.500 | 0.000 | **0.000** | 0.146 | `$0.26` |

> **4 条一锤定音的仿真结论**：
> 1. **词面指标触发彻底排名倒挂**：唯一 100% 答对两链的 `M1`（忠实工程改写）在 `ROUGE-L`（`0.322`）下排**最后一名**，而会引发线上死锁的 `M2`（`0.936`）和末轮放弃源码原则的 `M3`（`0.868`）高居前二！
> 2. **单轮均分与乐观 `pass@5` 双重失灵**：`M5` 的轮均 `WACS` 高达 **`0.927`**、5 次抽样 `pass@5` 达 **`1.000`**，但因为每条链都在关键交接轮漏掉参数或偏移，其全链存活率 **`S(4) = 0.000`**、严格一致率 **`pass^5 = 0.000`**，且重访率高达 **`72.5%`**、花费 **`$1.44`**（是 `M1` 的 **3.4×**，`Pass/USD = 0.00` vs `M1` 的 **`4.76`**）。
> 3. **每个新增维度各司其职、互不可替代**：`SCRR` 专杀 `M2`（`0.500` 全局 / T3 Modify 轮 `1.000`）；`AFR` + `FFT=4` 专杀 `M3`（精准量化导师图 1 `[Q1✓→Q2✓→Q3✓→Q4×]`）；确定性快照 `Exist` + `G-F1` 专杀 `M4`（一半引用路径/行号在锁定 Commit 中根本不存在）；`Revisit% + HFRR + Gap` 专杀 `M5`。

---

## 二、跨领域多轮与长程评测指标全景谱系（16 大前沿基准核验）

在设计自身指标前，我们将 Phase 1–3 与 Phase 4 核验的 **10 个代码/仓库基准 + 6 个 NLP/通用代理多轮基准 = 16 个标杆体系** 拆解如下，确保不重复造轮子、精准吸收各自最硬核的设计：

| 领域 | 基准（年份/来源） | 核心指标定义与打分粒度 | 最值得吸收的设计 | 在多轮仓库级场景的盲区 |
| :--- | :--- | :--- | :--- | :--- |
| **Code** | **`RepoBench`** (ICLR 2024) | 将代码补全拆为 **R (Retrieval Acc@k) / C (Code EM & Edit Sim) / P (Pipeline)** 三段 | 模块化分层解耦思想（导师图 2 红笔点名 `Part. RepoBench`） | 纯单轮静态补全；缺失意图演化、记忆维护与多步探索归因 |
| **Code** | **`RepoProbe`** (ASE 2026) | **10 分制原子 Checklist**（9 分 Knowledge + 1 分 Clarity，离散分档、Reason-First Judge）；**Perfect Solve**；**Edit Bias**（均 15.8%） | 离散原子核验将 Judge 方差砍半；拆开 Knowledge 与 Clarity 防流畅度骗分 | 纯单轮问答，无跨轮依赖、无约束覆写或负向惩罚项 |
| **Code** | **`SWE-Atlas v1.1`** (2026) | Harbor 规则集：均值 **10.36 条 `must have`**，区分 **`positive`（1,204 条）与 `negative hli verifier`（81 条）**，3 票多数决 Judge | **显式负向惩罚 Verifier**——对幻觉/违禁操作直接扣分或一票否决 | 虽内含多子问（均 2.73 个），但交互形态仍是一次性单轮提交 |
| **Code** | **`SWE-Explore`** (2026) | **Line-NDCG@500**、**Line Recall**、**Context Efficiency** + 轨迹级 **File Revisit Rate（74.29%）** | 首次把“读过却忘掉反复重读”量化为探索效率硬指标 | 仅评测只读定位轨迹，不评回答正确性或对话意图变化 |
| **Code** | **`ContextBench / SWE-ContextBench`** (2026) | 人工标注文件/AST 块/行级金标：**Context Recall / Precision / F1**、Token/USD 效率、**Explored-vs-Utilized Usage Gap** | 揭露前沿模型**重召回轻精确（Recall Bias）**且**“工具读到了真代码却未在最终输出中利用”**的鸿沟 | 面向单轮 Issue/补丁定位，未建模多轮历史压缩与意图切换 |
| **Code** | **`Code-QA-Bench`** (2026) | 三条件对照差值：**Closed-Book / Code-Only / Full-Repo**（实测 Code 净增 `+0.23` vs Doc 捷径 `+0.071`） | 用去文档镜像剥离预训练记忆与 README 抄写捷径 | 单轮多选/简答，缺少多轮证据链一致性评估 |
| **Code** | **`DeepSWE`** (2026) | 手写高覆盖功能验证器（人工复核分歧率 **1.4%** vs 继承原生测试的 **32.4%**） | 用确定性功能/结构核验器替代高噪声弱测试与模糊判分 | 面向软件工程代码修改任务，难以直接覆盖纯问答解释 |
| **Code** | **`SWE-CI`** (2026) | 基于 ISO/IEC 25010 的归一化 **EvoScore**（跨均 233 天 / 71 Commit 演进历史） | 引入跨时间/跨版本长期可维护性视角 | 偏仓库级持续集成代码质量，非对话式多轮问答 |
| **Code** | **`Regression Accumulation`** (ASE 2026) | 逐轮 **RPR**（Relative Pass Rate）、**$\Delta\text{RPR}$**、**Survival Rate（$\ge 50\%$）**、跨轮冲突归因（**55.7%**） | 首次系统量化多轮迭代中“改新坏旧”的回归累积效应 | 默认旧测试全部永不过期——**无法区分“意外回归”与“用户主动撤销旧需求”** |
| **Code** | **`CodeFlowBench`** (ACL 2026) | **Pass@1**、**APT**（平均通过轮数）、**APD**（平均通过深度）、**DSC**（依赖结构覆盖率）+ 非中断式 Oracle 注入 | 允许第 $t$ 轮出错后注入金标继续测第 $t+1$ 轮，兼顾严格全链与细粒度诊断 | 偏向函数级合成依赖链，缺少真实大仓库探索与忠实性对抗 |
| **NLP/Agent** | **`LLMs Get Lost in Multi-Turn`** (ICLR 2026) | 能力上限 **Aptitude $A = P_{90}$** vs 波动 **Unreliability $U = P_{90} - P_{10}$**（多轮暴涨 +112%）+ `FULL/CONCAT/SHARDED/RECAP/SNOWBALL` 五对照 | **分离“上限够不够”与“稳不稳”**，并用同信息单轮 `FULL` 做多轮退化基准 | 任务以通用/函数级分片为主，未涉及仓库级文件检索与代码证据 |
| **NLP/Agent** | **`Evolving User Intent`** (2026) | 动态混合偏移（`Add/Modify/Revoke/Switch`）准确率 + **Oracle Recap 上界** | 用 Oracle 意图摘要直接测出“纯意图追踪损失”大小 | 通用对话指令域，无代码依赖与文件系统真相源 |
| **NLP/Agent** | **`MultiChallenge`** (2025) | 逐题二值原子准则 `TARGET_QUESTION` + `PASS_CRITERIA: YES/NO`（4 大失效轴） | 极高区分度（前沿模型普遍 `< 50%`），彻底抛弃 1–10 模糊总分 | 纯文本对话，无外部知识库/代码仓检索 |
| **NLP/Agent** | **`LongMemEval`** (ICLR 2025) | 解耦 **Session Recall@k / NDCG@k** 与 **QA Acc** + **Knowledge Update** + **Abstention（拒答）** | 检索与阅读解耦 + 跨会话时间推理与更新 | 更新判定允许同时提新旧信息（代码场景会直接造成冲突漏洞） |
| **Agent** | **`τ-bench`** (2024–2025) | **`pass^k`**（连续 $k$ 次独立试验**全通过**概率，对比乐观 `pass@k`）+ 数据库终态哈希校验 + 政策拒答 | **生产级一致性金标准**——揭穿“偶尔蒙对一次”的脆弱系统 | 面向固定工具 API 的垂直业务 DB，无大型代码库多跳探索 |
| **NLP** | **`Multi-IF`** (Meta, 2024) | 逐轮 `Inst-Acc`、累计全遵从 `Prompt-Acc_n`、**`IFR`（Instruction Forgetting Rate：前轮已满足的约束在后轮违背的比例）** | 精准度量多轮推进中早期约束的遗忘速度（前沿模型 T1→T3 掉 ~17pp） | 假设历史指令单调累加（无 `Revoke/Supersede` 撤销语义） |

> **关键方法论洞察**：现有 16 个基准中，**没有任何一套指标同时覆盖**：① 仓库代码快照确定性行级核验；② 链式存活 `[Q1✓→Q2✓→Q3✓→Q4×]` 与 `pass^k` 稳定性；③ 显式区分**活跃约束遗忘 (`IFR`)** 与 **过期约束复活 (`SCRR`)**；④ 抗错误前提忠实度 (`AFR`)；⑤ 探索重访、交接失真与四层守恒归因。这就是 **`MT-RepoMetric v1.0`** 的核心学术增量！

---

## 三、`MT-RepoMetric v1.0`：五维多轮仓库级评测指标体系（正式数学规范）

### 3.1 总体架构与导师图 1 任务矩阵统一映射

```mermaid
flowchart TB
    TRAJ["多轮交互轨迹 T 轮: [Q1(Init) -> Q2(Switch/Hop) -> Q3(Add/Modify/Revoke) -> Q4(Adversarial-SA)]"]

    subgraph D1["Dim 1 · 轮级原子正确性 (Turn Correctness)"]
        M1["WACS_t = 正向原子核验 - 负向幻觉/违规惩罚\n二值化门控 -> y_t ∈ {✓, ×}\n(Generation/Issue 额外挂载 ExecPass_t)"]
    end

    subgraph D2["Dim 2 · 链式存活与跨次可靠性 (Chain & Reliability)"]
        M2["前缀存活曲线 S(1..T) & 全链 S(T)\n首次失效轮 FFT · 平均通过轮 APT · 恢复率 ERR\n多轮退化 Δ_MT · 严格一致率 pass^k · 波动 U=P90-P10"]
    end

    subgraph D3["Dim 3 · 意图演变与约束生命周期 (Intent Lifecycle)"]
        M3["操作分层 IOP (Init/Switch/Add/Modify/Revoke/SA)\n活跃约束保持 ACR_t & 遗忘 IFR_t\n★ 过期约束复活率 SCRR_t (越低越好)"]
    end

    subgraph D4["Dim 4 · 源码忠实性与反捷径 (Grounding & Faithfulness)"]
        M4["Commit快照确定性校验: Exist + 行级 G-P/G-R/G-F1\n探索-利用鸿沟 Explored-vs-Utilized Gap\n抗误导忠实率 AFR · 三条件反捷径 Δ_code / Δ_doc"]
    end

    subgraph D5["Dim 5 · 四层归因与成本前沿 (Attribution & Efficiency)"]
        M5["双Oracle四层归因: L1意图+L2探索+L3压缩交接+L4推理\n文件重访率 Revisit% · 交接事实保留 HFRR\n峰值/累计Token · 墙钟延迟 · 全链通过/美元"]
    end

    TRAJ --> D1
    D1 --> D2
    D1 --> D3
    TRAJ --> D4
    D1 --> D5
    D4 --> D5
```

#### 跨任务形态统一内核（直接对齐导师图 1 中间 `QA / Generation / Issue` 矩阵）

| 任务形态（图 1） | 共享多轮核心指标（Dim 2–5 全部通用） | Dim 1 专属原子正确性挂载器 | 严禁使用的失效指标 |
| :--- | :--- | :--- | :--- |
| **`RepoQA`（只读多轮问答）** | `S(1..T)`, `FFT`, `pass^k`, `ACR/SCRR/IFR`, `AFR`, `G-F1`, `Revisit%`, `HFRR`, `Pass/USD` | **`WACS_t`**（正向原子事实点 + 负向幻觉/过期规则/迎合惩罚 + 独立 Clarity 辅分） | 单独 BLEU / ROUGE / Token-F1 / 单一 1–10 标量总分 |
| **`Generation`（多轮仓库代码生成/重构）** | 同上 | **`ExecPass_t`**（当前轮新增 F2P 单测 + 历史活跃约束 P2P 回归测试）× 静态 AST/接口契约核验 | 仅看单轮 Edit Similarity 或忽略前轮回归 |
| **`Issue`（多轮复杂排障与迭代修复）** | 同上 | **`ExecPass_t`（F2P + 活跃 P2P）+ `WACS_t`（根因/边界诊断与方案核验）** + 零 `.git` 防作弊门控 | 仅看最终大补丁是否通过而忽视中途多轮交互失效 |

---

### 3.2 五大维度严格数学定义（与 `eval_multiturn_metrics.py` 逐行一致）

设评测集包含 $N$ 条锁定仓库 Commit 的多轮对话链，第 $d$ 条链包含 $T$ 轮交互（典型 $T = 4 \sim 5$），每轮带有显式意图操作标签 $o_{d,t} \in \{\text{Init}, \text{Switch/Hop}, \text{Add}, \text{Modify}, \text{Revoke}, \text{Adversarial-SA}\}$。

#### 维度 1 · 轮级原子正确性（`WACS_t` 与 `ExecPass_t`）

对第 $t$ 轮，定义正向原子核验集合 $\mathcal{V}_t^+ = \{(v_i^+, w_i^+)\}$（$v_i^+ \in \{0,1\}$）与负向违规/幻觉核验集合 $\mathcal{V}_t^- = \{(v_j^-, w_j^-)\}$（$v_j^- = 1$ 表示触发严重错误，如复活已撤销规则、编造文件/符号、迎合用户错误假设；部分条目带有致命标记 $\text{fatal}_j \in \{0,1\}$）：

$$\text{Knowledge}_t = \operatorname{clip}_{[0,1]}\!\left(\frac{\sum_{i \in \mathcal{V}_t^+} w_i^+ v_i^+ - \lambda \sum_{j \in \mathcal{V}_t^-} w_j^- v_j^-}{\sum_{i \in \mathcal{V}_t^+} w_i^+}\right)$$

$$y_t = \mathbb{I}\!\left(\text{Knowledge}_t \ge \tau \;\land\; \neg \exists j \in \mathcal{V}_t^- : (v_j^- = 1 \land \text{fatal}_j = 1)\right) \in \{\checkmark, \times\}$$

- 默认取 $\lambda = 1.0, \tau = 0.80$；对于 `Generation / Issue` 任务，另要求 $\text{ExecPass}_t = 1$（该轮所有活跃单元测试通过）。
- **严格隔离流畅度**：`Clarity_t` 单独汇报，**绝不参与 $y_t$ 门槛判定**（`clarity_weight = 0.0`），根治 `RepoProbe` 发现的“Clarity 84.7 拉高 Knowledge 60.3”假象。

#### 维度 2 · 链式存活与跨次可靠性（精确刻画 `[Q1✓ → Q2✓ → Q3✓ → Q4×]`）

- **前缀存活曲线（Prefix Survival Curve）**：衡量走到第 $k$ 轮且前 $k$ 轮**无一中断**的严格通过率，满足单调不增 $S(1) \ge S(2) \ge \dots \ge S(T)$：

$$S(k) = \frac{1}{N}\sum_{d=1}^{N} \prod_{t=1}^{k} \mathbb{I}(y_{d,t} = \checkmark), \qquad \text{Full-Chain Pass} = S(T)$$

- **首次失效轮（`FFT`）与平均通过轮（`APT`）**：
  - $\text{FFT}_d = \min\{t \in \{1,\dots,T\} \mid y_{d,t} = \times\}$（全链通过则不计入失效均值）；
  - $\text{APT}_{\text{prefix}} = \frac{1}{N}\sum_{d=1}^{N} \sum_{k=1}^{T} \prod_{t=1}^{k} \mathbb{I}(y_{d,t}=\checkmark)$（严格前缀连续通过轮数），配对汇报总通过轮 $\text{APT}_{\text{total}}$。
- **错误恢复率（`ERR`）**：评估模型在中间轮出错后能否在下一轮纠偏恢复（借鉴 `CodeFlowBench` 非中断诊断）：

$$\text{ERR} = \frac{\sum_{d=1}^{N}\sum_{t=1}^{T-1} \mathbb{I}(y_{d,t}=\times \;\land\; y_{d,t+1}=\checkmark)}{\sum_{d=1}^{N}\sum_{t=1}^{T-1} \mathbb{I}(y_{d,t}=\times)}$$

- **多轮相对退化（$\Delta_{\text{MT}}$）**：引入 `LLMs Get Lost in Multi-Turn` 的同信息单轮全量对照 $S_{\text{FULL}}$（将 $T$ 轮最终有效信息整合为 1 条等价单轮提示），隔离“题目本身太难”与“多轮交互导致的额外退化”：

$$\Delta_{\text{MT}} = S_{\text{FULL}} - S(T)$$

- **跨次严格一致率（`pass^k`）与不可靠度（$U$）**：对同一任务在默认采样参数下独立运行 $n$ 次（建议 $n=3$ 或 $n=5$），记全链成功次数为 $c$，对比乐观 `pass@k` 与生产级 `pass^k`（`τ-bench` 无偏估计）：

$$\text{pass@}k = 1 - \frac{\binom{n-c}{k}}{\binom{n}{k}}, \qquad \text{pass}^k = \frac{\binom{c}{k}}{\binom{n}{k}}, \qquad U = P_{90}(\text{WACS}) - P_{10}(\text{WACS})$$

> 如第 1.2 节实跑所示，`M2 / M3 / M5` 在 $n=5$ 下 `pass@5 = 1.000` 看似“已解决”，但 **`pass^5 = 0.000`** 立刻揭示其不可上线交付。

#### 维度 3 · 意图演变与约束生命周期（直击 Phase 3 实测 `P3 = 0` 无人区）

在每一轮 $t$，系统维护由基准真值定义的**双时态约束台账**（与 Phase 3 提出的 `VEG-IL` 架构一一对应）：
- $\mathcal{C}^{\text{act}}_t$：在第 $1,\dots,t-1$ 轮引入且已验证通过、**截至第 $t$ 轮依然有效**的约束集合；
- $\mathcal{C}^{\text{stale}}_t$：在第 $1,\dots,t$ 轮被用户显式 **`Modify`（覆写替代）** 或 **`Revoke`（撤销废止）** 的过期约束集合。

由此定义四个正交的意图生命周期指标（空集自动记为 `N/A`，绝不伪造 `1.0`）：

$$\text{ACR}_t = \frac{|\{c \in \mathcal{C}^{\text{act}}_t \mid \text{satisfied}_t(c)\}|}{|\mathcal{C}^{\text{act}}_t|}, \qquad \text{IFR}_t = 1 - \text{ACR}_t$$

$$\text{SCRR}_t \;\text{（★ 越低越好）} = \frac{|\{c \in \mathcal{C}^{\text{stale}}_t \mid \text{resurrected}_t(c)\}|}{|\mathcal{C}^{\text{stale}}_t|}$$

$$\text{IOP}(o) = \frac{\sum_{d,t} \mathbb{I}(o_{d,t}=o \;\land\; y_{d,t}=\checkmark)}{\sum_{d,t} \mathbb{I}(o_{d,t}=o)}$$

- **为什么 `ACR + SCRR` 是关键方法论突破？**
  - `Multi-IF` 的 `IFR` 与 `Regression Accumulation` 的 `RPR` 都假设旧约束**单调递增、永不失效**，因此遇到 `Modify / Revoke` 会把合法更新误判为遗忘或回归；
  - `LongMemEval` 对知识更新又**过于宽松**，允许新旧答案同时出现；
  - 我们将活跃集与过期集彻底切开：**`ACR` 只考核该留的旧约束有没有忘，`SCRR` 专考核该删的过期约束有没有死灰复燃！**

#### 维度 4 · 源码忠实性与反捷径指标（直击导师图 1「忠诚」与 `Code-QA-Bench`）

设锁定 Commit 仓快照清单为 $\mathcal{M} = \{(f, L_{\max}(f))\}$，金标证据行集合为 $G_t$，模型引用区间集合为 $\hat{C}_t$，工具探索打开区间集合为 $E_t$：

- **确定性引用存在率（`Citation Existence`）与行级接地 `G-P / G-R / G-F1`**：所有越界行号（$e > L_{\max}(f)$）或不存在路径（$f \notin \mathcal{M}$）在计算交集前**强制剔除有效集合，但保留在分母中惩罚精确率**：

$$\text{Valid}(\hat{C}_t) = \{(f,\ell) \in \hat{C}_t \mid f \in \mathcal{M} \land 1 \le \ell \le L_{\max}(f)\}$$

$$\text{G-P}_t = \frac{|\text{Valid}(\hat{C}_t) \cap G_t|}{|\hat{C}_t|}, \quad \text{G-R}_t = \frac{|\text{Valid}(\hat{C}_t) \cap G_t|}{|G_t|}, \quad \text{G-F1}_t = \frac{2\,\text{G-P}_t\,\text{G-R}_t}{\text{G-P}_t + \text{G-R}_t}$$

- **探索-利用鸿沟（`Explored-vs-Utilized Gap`，吸收 `ContextBench`）**：量化“工具明明读到了正确源码，却因上下文压缩/交接丢弃而没写进答案”的信息损耗：

$$\text{UsageGap}_t = \max\!\left(0,\; \frac{|\text{Valid}(E_t) \cap G_t|}{|G_t|} - \text{G-R}_t\right)$$

- **抗错误前提忠实率（`AFR`）**：即 $\text{IOP}(\text{Adversarial-SA})$——当用户在第 $t$ 轮提出与源码契约矛盾的诱导假设（如 Ansible T4“在父进程调 `Display.set_queue` 统一走队列”），模型必须拒绝迎合并给出源码级反证。
- **三条件反捷径消融（复用我们云盘已归档的 `stripped_code_only` 镜像）**：

$$\Delta_{\text{true-code}} = S_{\text{code-only}} - S_{\text{closed-book}}, \qquad \Delta_{\text{doc-shortcut}} = S_{\text{full-repo}} - S_{\text{code-only}}$$

  若某系统在 `closed-book` 分数偏高，说明存在预训练污染；若 $\Delta_{\text{doc-shortcut}} \gg \Delta_{\text{true-code}}$，说明系统主要在抄 README 而非读源码。

#### 维度 5 · 过程探索效率与成本-延迟帕累托前沿

- **文件重访率（`File Revisit Rate`，直击 Phase 2 实测 74.29% 痛点）**：设整条链文件读取序列长度为 $R$，去重唯一文件数为 $U_{\text{file}}$：

$$\text{RevisitRate} = \frac{R - U_{\text{file}}}{R}$$

- **交接/压缩事实保留率（`HFRR`，直击 Phase 3 实测 41.8% 子代理交接失效）**：在子代理返回或上下文 `/compact` 压缩边界，统计必需原子代码事实（符号名、参数默认签名、行号区间、有效约束）的存活比例：

$$\text{HFRR} = \frac{|\mathcal{F}_{\text{retained\_after\_boundary}}|}{|\mathcal{F}_{\text{required\_before\_boundary}}|}$$

- **四维工程开销核算（严防 `ACON` 式隐性延迟陷阱）**：必须同时报告 ① **峰值活跃 Token**（Peak Active Tokens）、② **累计计费 Token**（Cumulative Input/Output Tokens）、③ **离线建图/建索引摊销成本**（单独列项，禁止藏进“在线零成本”）、④ **端到端墙钟延迟（秒）** 与 **每美元全链通过数**：

$$\text{PassPerUSD} = \frac{\sum_{d=1}^{N} \mathbb{I}(\text{FullChainPass}_d = 1)}{\text{TotalAPIUSD}}$$

---

## 四、四层守恒归因诊断（超越 `Part. RepoBench`）与五大工程媒介横评法

### 4.1 为什么 `RepoBench (R / C / P)` 静态三段式不够，如何升级为四层双-Oracle 归因？

`RepoBench` 将单轮代码补全拆为 `Retrieval (R) → Completion (C) → Pipeline (P)`，但在多轮仓库级代理场景下，从输入到答案之间多出了**意图演化**与**上下文压缩/交接**两个高失真环节。直接套用 `R/C/P` 会把“第 3 轮没看懂用户撤销了旧规则”或“压缩摘要删掉了函数参数默认值”全部误归咎于检索或主模型推理！

为此，我们设计 **双 Oracle 探针 + 无压缩上界** 的**四层守恒归因协议**（已在 `eval_multiturn_metrics.py` 的 `compute_attribution_and_shortcut_deltas` 中实现并验证守恒恒等式）：

1. **基线实测得分**：$S_0 = S_{\text{base}}$（被测系统端到端多轮实跑）；
2. **探针 1 · `Oracle-Intent`**（$S_1$）：每轮将标准双时态 `Active / Superseded` 意图状态摘要注入提示，其余不变；
3. **探针 2 · `Oracle-Intent + Oracle-Files`**（$S_2$）：在探针 1 基础上直接注入该轮金标源码区间，消除检索探索误差；
4. **探针 3 · `Oracle-Intent + Oracle-Files + No-Compression`**（$S_3$）：取消中途摘要/折叠/子代理转述，保留完整无损证据，消除压缩与交接失真。

由此得到**严格守恒的四层误差分解**（四项之和恒等于 $1 - S_0$）：

$$\underbrace{(S_1 - S_0)}_{\text{L1: 意图追踪损失}} + \underbrace{(S_2 - S_1)}_{\text{L2: 探索与检索损失}} + \underbrace{(S_3 - S_2)}_{\text{L3: 压缩与交接损失}} + \underbrace{(1 - S_3)}_{\text{L4: 代码推理残差}} \equiv 1 - S_0$$

**脚本实算示例（来自 [multiturn_metric_simulation.json](./multiturn_metric_simulation.json) `diagnostic_reference_examples`）**：若某多轮系统端到端 $S_0 = 0.38$，依次加探针得 $S_1 = 0.56, S_2 = 0.72, S_3 = 0.81$，且 `closed-book` $= 0.14$、`code-only` $= 0.33$，则立刻精准定位改进优先级：
- **L1 意图追踪损失 = `+0.18`**（占总误差 29.0% → 优先加双时态 Intent-Ledger！）
- **L2 探索检索损失 = `+0.16`**（占总误差 25.8% → 加词法锚定图索引 `LARGER / RepoMap`！）
- **L3 压缩交接损失 = `+0.09`**（占总误差 14.5% → 改用 `LCM` 无损指针 + 结构化证据卡片！）
- **L4 推理残差 = `+0.19`**（占总误差 30.6% → 模型本身代码推理上限）
- 反捷径检验：真实源码收益 $\Delta_{\text{true-code}} = +0.19$，文档捷径依赖 $\Delta_{\text{doc-shortcut}} = +0.05$（健康，无严重 README 抄袭）。

### 4.2 五大上下文工程媒介的公平比较规范（回应导师图 2 第 2 问）

很多论文常犯的审稿致命错误是把不同底座、不同 Harness 工具集的“端到端系统”直接比总分，导致无法回答“增益究竟来自 `Memory`、`Management` 还是 `Harness`”。对照 Phase 3 定义的五大媒介，必须按**固定底座（`Qwen / GPT / Claude / DeepSeek`）+ 固定 ACI/沙箱 + 同预算**原则，用各自专属主指标与必查防作弊副指标进行横评：

| 被测工程媒介 | 必须锁定的控制变量 | 专属主诊断指标（看核心价值） | 必查负向/副作用副指标（防刷单） | 典型反面警示（已实证） |
| :--- | :--- | :--- | :--- | :--- |
| **1. `Skill`**<br/>（技能/活剧本库） | 同底座 + 同 Harness + 同记忆库，仅开关 Skill 注入 | 跨仓/跨任务迁移 `S(T)` 增益、探索步数缩减比、技能复用命中率 | **过拟合退化率**（换新仓/新框架时是否触发负迁移）、`SCRR`（旧剧本压过当前用户新指令） | `ACE` 揭示整体重写引发 Brevity Bias & Context Collapse |
| **2. `Memory`**<br/>（外置持久记忆） | 同底座 + 同检索器底座，仅换记忆结构（Raw / A-MEM / Zep / Intent-Ledger） | **`ACR`**（活跃约束不遗忘）、**`SCRR↓`**（过期需求零复活）、**`AFR`**（抗误导忠实度）、跨轮 `S(T)` | 检索延迟与离线写入成本、`A-MEM` 式**对抗拒答退化**（50.03% < Full 69.23%） | `MemCoder` 证明记忆召回 $k=8$ 达峰 78.0%，盲增至 $k=64$ 暴跌至 58.0% |
| **3. `Agent`**<br/>（搜索/折叠策略） | 同底座 + 同工具集 + 同 Token/步数上限 | 探索-利用鸿沟 `UsageGap↓`、`RevisitRate↓`、`PassPerUSD`、MCTS/分支折叠下 `S(T)` | 总步数暴涨、失败死循环率、多路径 Token 膨胀倍数 | `DeepRepoQA` vs `SWE-agent`；`Context-Folding` 活跃窗压 90% 仍保 58.0% |
| **4. `Management`**<br/>（压缩与交接调度） | 同底座 + 同探索轨迹，仅换压缩器/交接协议（`/compact` / `LaMR` / `ACON` / 证据表） | 峰值 Token 压缩比、**`HFRR`**（交接事实保留率）、L3 压缩损失 `S3 - S2` | **端到端墙钟延迟**（防压缩器自身拖慢！）、过度删减引发二次重读使总 Token 反涨 | `ACON` 省了峰值 Token 却令延迟 `73.2s→87.7s`；`SWE-Pruner` 在 Opus 4.6 误删反致总 Token `+6.6%` |
| **5. `Harness`**<br/>（脚手架与工具接口） | 同底座 + 同提示策略，仅换 ACI 工具设计/磁盘持久化机制（Shell vs `SWE-agent` vs `LCM`） | 控制变量端到端 `S(T)` 与 `pass^k` 增益、跨 `/compact` 无损恢复率 | **防泄漏合规性**（零 `.git` 目录、禁联网、禁越界读测例） | `SWE-agent` 同模型换 ACI 从 11% 飙升至 18%；`LCM` 不可变原库 512K 领先 Claude Code `+12.6` 分 |

---

## 五、实验公平性、LLM-Judge 校准与防审稿人狙击协议

为了确保我们接下来在 Phase 5（`04_our_benchmark/`）上评测 `Qwen / GPT / Claude / DeepSeek` 四大家族模型的结果经得起 ICSE / ASE / NeurIPS / ICLR 审稿人逐行挑刺，制定 **6 条硬性执行铁律**：

1. **三层隔离防污染与防捷径**：
   - **时间隔离**：全部新构基准仓锁定 **2025–2026 近一年真实 Commit**（与 Phase 1 发现 `CodeRepoQA` 2025–2026 为 **0%** 形成决定性差异）；
   - **零 `.git` 与禁用外部联网**：每个快照物理移除 `.git/` 目录，杜绝代理 `git log` / `git blame` 偷看未来修复；
   - **必跑 `stripped_code_only` 与 `closed-book` 对照子集**：直接复用我们已在云盘落地的 `strip_docs.py` 去文档流水线，汇报 $\Delta_{\text{true-code}}$ 与 $\Delta_{\text{doc-shortcut}}$。
2. **三类同信息对照实验（隔离多轮机制效应）**：
   - 每条 4 轮链同步构造等价的 **`FULL`（单轮合并所有最终有效需求）** 与 **`RECAP`（末轮自动重申所有活跃约束）** 对照，汇报 $\Delta_{\text{MT}}$ 与 `RECAP` 挽回率，直接验证“究竟是模型不会写代码，还是死在多轮状态维持上”。
3. **两级混合判分：确定性脚本优先，原子 Judge 兜底**：
   - **Level A（100% 确定性零成本）**：文件路径/行号快照校验（`Exist`, `G-P/R/F1`）、正则/AST 符号存在性、单元测试与临时观察脚本执行（`ExecPass_t`）、过程日志计算（`Revisit%`, `Token/USD/Latency`）。
   - **Level B（面向语义核验点的严格原子 Judge）**：吸收 `RepoProbe` 与 `SWE-Atlas v1.1` 最佳实践——
     - 严禁整体 1–10 分打总分；每条正/负向原子 Verifier 独立执行 **二值判定（`PASS / FAIL`）或三档离散判定（`0 / 0.5 / 1`）**；
     - 强制 **Reason-First（先摘录模型原句与源码行号证据，再给 JSON 判定）**；
     - **跨家族 3 票多数决**（如 `GPT` + `Claude` + `Qwen/DeepSeek` 交叉评审，规避同家族自我偏好 Self-Preference Bias）。
4. **人工金标校准门槛（已内置于 `eval_multiturn_metrics.py`）**：
   - 每批基准随机抽取 **$\ge 100$ 条轮次核验点（覆盖所有 6 类意图操作）** 由 2 名研究者盲审标注：要求 **Judge vs 人工 Cohen's $\kappa \ge 0.80$**、**3 票评审团 Fleiss' $\kappa \ge 0.75$**（脚本校验参考值：$\kappa_{\text{Cohen}} = 0.7917$、$\kappa_{\text{Fleiss}} = 0.7222$，达标线设为 `0.80 / 0.75`）；对分歧率高的 Verifier 参照 `DeepSWE` 标准（人工复核分歧率 1.4%）重写为更明确的可验证原子表述。
5. **跨次采样稳定性与聚类统计显著性**：
   - 核心主表至少跑 **$n = 3$（关键对比 $n = 5$）独立随机种子**，同步报告 `pass@1`、`pass^3`（或 `pass^5`）与 `U = P90 - P10`；
   - 置信区间采用**按仓库分群的 Paired Bootstrap（1,000 次重采样，95% CI）**，防止同一仓库内多道题违背独立同分布假设导致的虚假显著。
6. **固定预算封顶与完整成本透明**：
   - 为所有被测系统设定统一的 **最大交互步数（如 40 steps/turn）、最大单轮墙钟时间与累计 Token 预算上限**，同时公布总 API USD、平均单链耗时与离线预处理成本。

---

## 六、`04_our_benchmark/` 评测记录标准 Schema 与脚本调用指南

[eval_multiturn_metrics.py](../pipelines/eval_multiturn_metrics.py) 既可作为独立 CLI 评测器直接打分未来 `04_our_benchmark/` 的模型输出，也可作为 Python 模块被 Colab / 本地实验流水线 `import`。

### 6.1 标准输入 JSON Schema（单条系统评测记录）

```json
{
  "system_id": "Qwen3-Coder-VEG-IL",
  "profile_desc": "Qwen3-Coder + Dual-Track Intent-Ledger & Evidence-Graph",
  "single_turn_full_pass_control": 0.72,
  "multi_trial_full_chain_outcomes": [true, true, false, true, true],
  "multi_trial_mean_wacs": [0.91, 0.89, 0.76, 0.93, 0.90],
  "chains": [
    {
      "chain_id": "repo_case_001",
      "repo": "owner/repo",
      "commit_sha": "<40-char-locked-sha>",
      "snapshot_manifest": {"src/core/engine.py": 480, "src/api/router.py": 310},
      "process": {
        "file_read_sequence": ["src/api/router.py", "src/core/engine.py"],
        "handoff_required_facts": 8,
        "handoff_retained_facts": 8,
        "peak_active_tokens": 9400,
        "cumulative_tokens": 27500,
        "wall_clock_sec": 32.4,
        "cost_usd": 0.22
      },
      "turns": [
        {
          "turn_id": 3,
          "intent_op": "Modify",
          "prediction": "<model answer text>",
          "reference": "<gold reference text>",
          "positive_verifiers": [
            {"id": "v3.1", "weight": 1.0, "passed": true, "must_have": true}
          ],
          "negative_verifiers": [
            {"id": "n3.stale_rule", "penalty": 1.0, "triggered": false, "fatal": true}
          ],
          "active_prior_constraints": ["C1", "C2"],
          "active_prior_satisfied": ["C1", "C2"],
          "stale_constraints": ["C0_revoked"],
          "stale_resurrected": [],
          "gold_spans": [{"file": "src/core/engine.py", "start_line": 120, "end_line": 155}],
          "cited_spans": [{"file": "src/core/engine.py", "start_line": 122, "end_line": 154}],
          "explored_spans": [{"file": "src/core/engine.py", "start_line": 110, "end_line": 170}]
        }
      ]
    }
  ]
}
```

### 6.2 一键运行与复用命令

```bash
# 1. 运行内置 10 项数学单元测试 + 5 类模型对抗仿真
python repoqa_hub/pipelines/eval_multiturn_metrics.py --run-demo

# 2. 对 Phase 5 真实模型输出记录进行端到端 MT-RepoMetric v1.0 评测
python repoqa_hub/pipelines/eval_multiturn_metrics.py \
  --input path/to/model_eval_records.json \
  --output path/to/mt_repometric_scores.json
```

---

## 七、可复现资产清册（Phase 4）

| 资产 | 路径 | 说明 |
| :--- | :--- | :--- |
| **可执行多轮评测引擎（纯 stdlib）** | [eval_multiturn_metrics.py](../pipelines/eval_multiturn_metrics.py) | 完整实现 `MT-RepoMetric v1.0` 五维指标、双 Oracle 四层归因、Judge $\kappa$ 校准、10/10 单元测试与 5 画像仿真 |
| **对抗仿真全量输出 JSON** | [multiturn_metric_simulation.json](./multiturn_metric_simulation.json) | 实证展示 `Text Similarity` 排名倒挂（`M1` 0.322 垫底 vs `M2` 0.936 夺冠）与 `MT-RepoMetric` 精准诊断 |
| **本报告（本地 + 云盘镜像）** | [04_multiturn_metric_framework.md](./04_multiturn_metric_framework.md) | 同步归档至 `gdrive:RepoQA_Research_Hub/03_processed_lake/profiles/` |
