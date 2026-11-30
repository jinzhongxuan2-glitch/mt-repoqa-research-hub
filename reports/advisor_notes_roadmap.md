# 导师三页手写笔记深度解析与后续研究规划

> **生成时间**：2026-11-29  
> **来源素材**：三页手写讨论笔记（图 1 核心问题深挖页 / 图 2 顶层框架与红笔审视页 / 图 3 最新实操任务清单页）  
> **衔接资产**：本地工作区 `./`（87 篇阶段文献 + `repoqa_hub/` 控制面）与 Google Drive 云端数据湖 `gdrive:RepoQA_Research_Hub/`（3.288 GiB / 404 对象，含全量 30 仓 585,687 条 `CodeRepoQA` ZSTD Parquet、10,325 条规范化基准及 15 仓 `SWE-QA` 零 `.git` 快照与 `code-only` 剥离镜像）

---

## 一、三页笔记的整体逻辑闭环

这三页手写笔记并非零散草稿，而是按 **「顶层版图（图 2）→ 核心科学难题拆解（图 1）→ 近期落地作业清单（图 3）」** 层层递进的一套完整课题设计蓝图：

```mermaid
flowchart TD
    P2["图 2：课题顶层框架<br/>Multi-Turn × Repository 五段式 Pipeline<br/>Dataset / Metric / Method 三大板块 + 红笔四维审查"]
    P1["图 1：核心科学问题深挖<br/>Knowledge 双源与忠实性 → Memory 演化与 User Intent 变化<br/>意图演变 ⇕ 长程多步任务组合 → 链式 Multi-Turn Metric"]
    P3["图 3：当前最紧迫的四项实操任务<br/>① 下载原始数据看 Query/关联 + 自然语言对照 + 那4个东西<br/>② 拆解长程任务  ③ 整理 Emb/Graph/RAG 与 Memory/Ex/Con/Main<br/>④ 梳理多轮角度 Metric"]

    P2 -->|"向深处追问机制与难点"| P1
    P1 -->|"收敛为立刻执行的组会作业"| P3
    P2 -->|"红笔四问 = 那4个东西"| P3
```

---

## 二、逐页高保真识别与深度解读

### （一）图 1：核心科学问题深挖页（知识、记忆演化、意图变化、长程任务与链式指标）

#### 1. 笔迹逐区转录
- **顶部（Knowledge 知识来源与评估性质）**：
  - `Knowledge:`
    - `Model.` → 内部参数知识（双向交互框）
    - `外挂 <RAG. 知识库>` → 分两类：`仓库..`（代码库）、`历史对话.`
  - 右上角评估维度：`体现:`（注：连笔字辨识为“体现/评估”）→ `{ 依赖 / 忠诚 }`（上字呈“赖”形，对应 RAG 对外部知识的依赖/可靠性；下字清晰为 **`忠诚`**，即 Faithfulness 忠实度）。
  - `历史对话.` 右侧箭头标注：`有哪些逻辑可以` → 指向下方圈注的 **`逻辑 <具体>`** 与红蓝注 **`<记忆. 经验>`**。
- **中上部（Memory 演化与 User Intent 变化）**：
  - 红笔加注：**`演化 <Memory>.`**（或 `进化 <Memory>.`）
  - 蓝笔两层交互结构：
    - `记忆 [Memory : 历史记录]` → `[His ( | | | )]`（多轮历史片段槽）
    - `推理:` → `[Now . ]`（当前轮推理槽，左侧弯箭头从 `[Now]` 回溯到 `[Memory : 历史记录]`）
  - 红笔重点结论（双红线强调）：**`User Intent. 用户意图 可以怎么变.`**
- **中部（数据集构建双路径）**：
  - 原写 `Dataset.` 划掉改中文 **`数据集构建:`**
  - `① .`（通用/已有数据基底）
  - `② Query <用户意图 (修改、添加、切换)> => 问题之间的关系...`
    - 紧跟下追问：**`问题本身？`**
  - `③ 长程任务 (long-horizon) => 复杂任务 => 多步任务组合.`
  - **关键符号**：在 `问题之间的关系` 与 `多步任务组合` 之间画了**双向双竖箭头 `⇕`**，明确指出二者在结构上互通互构。
- **中下部（方法分层 & Metric 矩阵图）**：
  - 左侧 **`方法:`** 分三栏：`Embed.` | `通用: ______!` | `任务: ______!`
  - 右侧 **`Metric:`** 矩阵（左圈 `Repo`，上标现有局限指标 **`Text Similarity`**）：
    - `[QA]`（重点框出）：多格序列标注 `✓` / `×` / `✓`
    - `Generation:`：多格序列含 `×` 及串联箭头指向最终 `✓`
    - `Issue:`：连续步骤方框序列
- **底部（多轮 Query 链式评测图）**：
  - `Query ( Metric:` → `[ Query 1 (✓) -> Query 2 (✓) -> Query 3 (✓) -> Query 4 (×) ]`

#### 2. 核心学术含义解读
1. **外挂知识的双轨性**：仓库级多轮对话不仅要外挂静态代码仓库（Repo RAG），还要外挂动态「历史对话」，并且要解决**模型忠实度（忠诚）**与从历史对话中提炼**具体逻辑、记忆与经验（Memory / Experience）**的问题。
2. **数据构造的核心张力（`⇕` 双向互通）**：
   - 视角 A（交互驱动）：单轮 Query 加上用户意图变化（**修改、添加、切换**）形成多轮「问题之间的关系」；
   - 视角 B（任务驱动）：把一个复杂的「长程任务（long-horizon）」拆解成「多步任务组合」；
   - 导师希望你打通这两种构造视角——**多轮意图演变本质上可以和长程多步任务拆解相互转化**。
3. **评测指标的范式升级**：无论是 `QA`、`Generation` 还是 `Issue`，传统 `Text Similarity` 只看表面文本重合度，无法刻画 `Query 1 ✓ → Query 2 ✓ → Query 3 ✓ → Query 4 ×` 这种**多轮链条上的状态继承、误差累积与某一轮意图切换突然崩塌**的现象。

---

### （二）图 2：课题顶层框架与导师红笔审视页

#### 1. 笔迹逐区转录
- **页眉主轴**：`《主题》` · `Multi-Turn => 形式.` · `[Repository] =>:`
- **上半部分（三大核心调研问题）**：
  1. **`1. 数据构造方式 3种.`**
     - `通用 (平常)` | `函数级`（下接 `Intent / 做判断.`） | `多 agent 交互 (仓库级) 找机制 ✓.`
  2. **`2. 如何判定内容什么，工作里指标是什么.`**
     - `以什么媒介分析的`
     - `怎么比较媒介什么 (Inside: 上下文怎么存储的)` → **`Skill. Memory. Agent. Management. Harness.`**
  3. **`3. 仓库级问答. (17:06 发的)`**
     - `RepoQA · 现有怎么问的 / 问题是什么 | => Function`
     - `Inside: Qwen. GPT. Claude. DS..!`
- **中部（Framework / Pipeline 主流程与三大技术轴）**：
  - 五阶段流程：`[ Repo: Dialogue ]` → `[ Retrieval ]` → `[ Content ]` → `[ SE Task ]` → `[ Result ]`
  - 三大核心技术环节：
    - `① 检索操作: Embed. Graph. S. (Search)` —— 红笔括注：**`RAG. Agent ①`**
    - `② Maintain. Compression.`（上下文维护与压缩）
    - `③ Memory. Experience.`（记忆与经验沉淀）
- **下半部分（三大落地板块 + 红笔审定清单）**：
  - `① Dataset. Construction:` → 红笔点名 **`1> 采样: CodeRepoQA <多轮> . StackRepoQA <单轮> . SWE-QA .`**
  - `② Metric:` → `1> Part. RepoBench.` + 红笔批判 **`Text Similarity`** → 指向红笔大字 **`RepoProbe`**
  - `③ Method:`（与上方检索/维护压缩/记忆经验一一对应）
  - **右下角红笔四维审查清单（即图 3 中的「那 4 个东西」）**：
    1. **`<问题有哪些> | 问题关联`**
    2. **`数据源是什么`**
    3. **`时间 <新近一年>`**
    4. **`语言`**

#### 2. 核心学术含义解读
- **清晰划定了论文/课题的骨架**：交互形式是 **Multi-Turn**，场景是 **Repository**，流程是五阶段 Pipeline，方法落在 **检索（Embed/Graph/Search × RAG/Agent）+ 上下文维护压缩（Maintain/Compression）+ 记忆经验（Memory/Experience）**，落地载体覆盖 **Skill / Memory / Agent / Management / Harness**，基座对比涵盖 **Qwen / GPT / Claude / DeepSeek**。
- **给出了极明确的“审稿人级”数据审计标准**：不要只读论文表格，必须按红笔四问（问题与关联、数据源、近一年时效、多语言）去拷问 `CodeRepoQA`、`StackRepoQA`、`SWE-QA`、`RepoProbe` 等基准的真实成色。

---

### （三）图 3：最新实操任务清单页（组会布置的 4 项具体作业）

#### 1. 笔迹逐行精确转录

| 序号 | 手写原文转录 | 对应的图 1 / 图 2 概念映射 | 核心要求解读 |
| :--- | :--- | :--- | :--- |
| **①** | `① 数据集 看数据本身 下载下来 自己看`<br/>`Query 是什么  关联是什么？`<br/>右侧小注：`自然语言也体现一下`<br/>右侧大括号 `{` 指向：**`那 4 个东西`** | 图 2 红笔四问（`<问题有哪些>\|问题关联`、`数据源`、`时间<新近一年>`、`语言`）+ 图 1 `问题本身？` | **不要只停留在论文摘要或宏观看表**，必须打开原始下载样本亲自读：真实 Query 长什么样？轮次之间/问题之间的关联具体是什么？逐项核查“那 4 个东西”，并把**自然语言（NLP）领域的多轮 QA/对话数据**也拉进来横向对照体现。 |
| **②** | `② 长程任务 拆出来看.`（同在大括号 `{ 那 4 个东西` 范围内） | 图 1 `③ 长程任务 (long-horizon) => 复杂任务 => 多步任务组合`（与 `问题之间的关系` 双向互通 `⇕`） | 把典型的仓库级长程复杂任务（如多文件探索/架构问答/特性实现/长程 Issue 解决）**按步骤拆解开**，看清它由哪些子查询、子目标与中间依赖组成，验证其与多轮意图演变的对应关系。 |
| **③** | `方法 整理 怎么 Emb. Gr(Graph) RAG`<br/>`Memory  Ex  Con  Main 怎么做` | 图 2 Pipeline 下方三大环节：`① Embed/Graph/Search (RAG/Agent)`、`② Maintain/Compression`、`③ Memory/Experience`；图 1 `Embed / 通用 / 任务` | 做一次**面向实现机制的系统方法整理**（不是罗列论文标题），必须回答“具体怎么做”：<br/>• 检索侧：`Embedding` / `Graph` / `RAG` 怎么做？<br/>• 上下文侧：`Memory`（记忆）/ `Ex`（Experience 经验）/ `Con`（Compression 压缩 / Context 上下文）/ `Main`（Maintain 维护）分别怎么做？ |
| **④** | `Metric. 多轮 角度是什么` | 图 1 底部 `[Query1 ✓ -> Query2 ✓ -> Query3 ✓ -> Query4 ×]` + 图 2 `Text Similarity -> RepoProbe / Part. RepoBench` | 从**“多轮（Multi-Turn）”视角**重新审视评测指标：单轮文本相似度已经不够用，多轮场景下应该从哪些维度度量模型表现（逐步正确性、状态保持、意图切换遵循、链式存活率、上下文忠实度）？ |

> **注（笔迹校核说明）**：图 3 第三块第一行 `Emb.` 后手写连笔简写 `Gr`（或 `Co`），对照图 2 同位置 `Embed. Graph. S. | RAG. Agent` 可确认为 **`Graph`** 的简写（若指 `Code RAG` 亦完全涵盖于代码检索维度）；第二行 `Memory Ex Con Main` 与图 2 `Memory. Experience.` 及 `Maintain. Compression.` 四词严丝合缝一一对应。

---

## 三、现状盘点：我们已建成的云盘底座 vs 图 3 仍需补齐的缺口

在规划下一步之前，先核对已真实落地的云端数据湖（`gdrive:RepoQA_Research_Hub/`，总计 **404 对象 / 3.288 GiB**）与本地文献库，避免重复造轮子：

| 图 3 作业项 | 当前已完成（已落地、经实测核验） | 当前核心缺口（下一步要补交的硬货） |
| :--- | :--- | :--- |
| **① 数据集下载看本身（+自然语言对照+那 4 个东西）** | • **原始数据已全量拉入云盘**：30 仓 `CodeRepoQA` 原始 zip（2.59 GiB）已全量 ETL 为 `coderepoqa_full_585k.parquet`（469.57 MB，**585,687 条 Issue**，多轮占 **91.62%**，`cited_by` 边 234,294 条、`cite` 边 193,966 条、`fixed_by` 边 67,737 条，追问意图变化 34.7 万次；**2025–2026 为 0**）。<br/>• **5 大单轮/探索基准已规范化**：`RepoProbe`（500 题/50 仓/15 语/2024–2025）、`SWE-QA`（720 题/15 仓 Python）、`StackRepoQA`（1,318 题/134 仓 Java）、`SWE-Explore`（848 题/203 仓/10 语）、`SWE-Atlas-QnA`（124 题/11 仓/均 2.73 子问），均已有宏观四维统计报告（`repoqa_hub/reports/dataset_4d_profile_report.md`）。<br/>• `SWE-QA` 全部 **15 个** 零 `.git` 代码快照与 **15 个** `code-only` 去文档镜像已归档云盘。 | 1. **缺“肉眼可读的真实样本精读册”**：目前只有汇总统计数字，还缺从 6 个代码基准里抽样导出的 **原文 Query + 多轮交互全文 + 问题关联链实例**（方便你和导师直接看原始长相）。<br/>2. **缺“自然语言（NLP）多轮基准”横向对照**：尚未把典型 NLP 多轮对话/QA 数据集（如 `TopiOCQA`、`CoQA`、`MT-Bench`、`MultiChallenge`、`WildChat`）按相同“那 4 个东西”纳入对比。 |
| **② 长程任务拆出来看** | • 云盘已有 `SWE-Atlas-QnA`（每题均含 2.73 个递进子问、最高 10 个子问、均 10.36 条 Rubric）、`SWE-Explore`（848 题含核心阅读区域/文件轨迹）、`FeatureBench`、`SWE-bench Pro` 原始数据。 | • **尚未做“任务步骤级解剖”**：缺少一份把典型长程任务样本（每类选 3–5 例）逐步拆开成 `[Step 1 子目标 → Step 2 依赖状态 → Step 3 约束修改/扩展 → 终态验收]` 并与图 1 `User Intent (修改/添加/切换)` 做显式映射的拆解文档。 |
| **③ 方法整理（Emb/Graph/RAG + Memory/Ex/Con/Main）** | • 本地工作区已积累 **87 篇去重英文文献**、22 篇汇报讲稿、`MemCoder`/`ContextFolding`/`LCM` 全文与《三大问题专题汇总》。 | • 现有材料是按“论文逐篇罗列/阶段目录”组织的，**尚未按图 3 指定的 7 个技术机制原语**（`Emb` / `Graph` / `RAG` / `Memory` / `Experience` / `Compression` / `Maintain`）重排成「输入 → 存储媒介 → 核心算法 → 触发策略 → 优缺点 → 通用 vs 任务专用」的横向机制对比表。 |
| **④ Metric 多轮角度是什么** | • 已识别现有代码基准评测媒介：`RepoProbe` 10 分制原子 Checklist、`SWE-Atlas` Harbor Rubric、`SWE-QA` 5 维 LLM Judge、`SWE-Explore` Line-NDCG@500、`CodeRepoQA` BLEU/ROUGE。 | • **尚未专门从“多轮角度”系统综述现有多轮 Metric**（涵盖代码多轮 + NLP 多轮），也未形成匹配图 1 `[Query1 ✓ → Query2 ✓ → Query3 ✓ → Query4 ×]` 的正式多轮评测指标公式与判定协议。 |

---

## 四、接下来的分阶段执行规划（严格对齐图 3 四项交付）

整体按 **「先交齐图 3 四份组会硬核材料（Phase 1–4），再落盘自建 2025–2026 多轮 RepoQA 基准与实验（Phase 5）」** 推进；所有重数据与批量脚本继续在 **Colab CPU + High-RAM（~0.1 CU/hr）+ 20 TiB Google Drive** 上运行，本地只保留轻量脚本与最终报告。

### Phase 1：原始数据肉眼精读样本册 + 自然语言多轮基准对照（对齐图 3 ① & “那 4 个东西”）
- **目标**：让你和导师能直接看到每一个基准的“原始 Query、真实多轮对话、问题间关联边”到底长什么样，并补齐自然语言（NLP）多轮基准的横向参照。
- **具体动作**：
  1. 编写抽样导出脚本 `repoqa_hub/pipelines/export_casebook.py`（基于 Colab DuckDB 直连 `coderepoqa_full_585k.parquet` + 5 个规范化 JSONL），每个基准按类别分层抽取 **5–8 条完整可读原始样本**：
     - `CodeRepoQA`：重点抽取含 **≥4 轮 + 显式意图变化（修改/添加/切换）** 以及带 **`cite / cited_by / fixed_by` 跨问题引用图** 的真实 Issue 链（覆盖 Python / TypeScript / Go / Java / JS）。
     - `RepoProbe` / `SWE-QA` / `StackRepoQA` / `SWE-Atlas-QnA` / `SWE-Explore`：原文呈现 Query、金标答案、原子 Checklist / Rubric、引用代码文件与行号。
  2. 补齐 **4–5 个自然语言（NLP）代表性多轮基准**的同口径四维分析与样题摘录：
     - `CoQA` / `QuAC`（上下文共指与追问链）
     - `TopiOCQA`（多轮话题切换 Topic Shift，直接对应导师图 1 的“切换”）
     - `MT-Bench` / `MultiChallenge` / `WildChat`（真实用户指令追加、条件修正、约束冲突与记忆遵循）
  3. 汇总形成**一张大表覆盖全部代码 + NLP 基准的“那 4 个东西”**（问题类型与关联模式、数据源、时间/近一年覆盖率、语言）。
- **交付物**：`repoqa_hub/reports/01_dataset_casebook_and_nlp_comparison.md`

### Phase 2：长程任务（Long-Horizon）结构拆解报告（对齐图 3 ② & 图 1 双向箭头 `⇕`）
- **目标**：把复杂仓库级长程任务“拆出来看”，打通 **「长程多步任务组合」⇕「多轮 Query 意图演变」** 的理论与构造桥梁。
- **具体动作**：
  1. 从云盘已归档的 4 类长程/复合基准中抽取典型案例做**原子步骤拆解**：
     - `SWE-Atlas-QnA`（天然多段递进架构问答，均 2.73 子问、最高 10 子问）：拆解每个子问之间的前置依赖图；
     - `SWE-Explore`（仓库级多步探索定位）：拆解从“入口定位 → 跨文件调用追踪 → 核心代码区汇总”的多步探索链；
     - `FeatureBench` & `SWE-bench Pro`（长程特性实现与复杂 Issue 修复）：拆解需求分解、接口改动、边界条件追加、回归验证 4 类子步骤。
  2. 建立**统一映射分类法（Taxonomy）**：把长程任务中的步骤迁移（探索深化、范围扩展、假设推翻/修正、目标切换、约束叠加）一一映射到多轮对话中的用户意图算子（`Continue / Clarify / Add / Modify / Switch / Revoke`）。
  3. 同步可选动作（CPU + High-RAM ~5 分钟）：用 `01_repoqa_cloud_etl_cpu.ipynb` Cell 4（设 `BENCHMARK_TARGET="RepoProbe"`, `LIMIT_REPOS=50`）把 **50 个 2024–2025 多语言仓库零 `.git` 快照 + `code-only` 镜像**一并落盘云端 `02_code_snapshots/`，为后续多语言长程实验备齐源码底座。
- **交付物**：`repoqa_hub/reports/02_long_horizon_task_decomposition.md`

### Phase 3：方法论机制全景整理——检索三件套 × 上下文管理四原语（对齐图 3 ③ & 图 2 五大媒介）
- **目标**：超越论文堆砌，直接给出可指导实验和算法设计的“怎么做”技术手册。
- **具体动作**：
  1. **检索层（`Emb` / `Graph` / `RAG` / `Agent`）怎么做**：
     - `Embedding`：函数/AST 切块、Repo-level 稠密向量、混合检索（BM25 + Dense）、查询改写（Multi-Turn Query Rewriting）；
     - `Graph`：AST / Call Graph / Dependency Graph / RepoGraph / Code Knowledge Graph 的建图粒度与子图遍历（k-hop / Personalized PageRank / GraphRAG）；
     - `RAG vs Agent`：静态一次检索（One-shot RAG）vs 代理主动迭代检索（`grep/find/view_symbol` 工具链）在多轮仓库问答中的成本与召回权衡。
  2. **上下文与记忆层（`Memory` / `Ex` / `Con` / `Main`）怎么做**：
     - `Memory`（记忆存储）：短期对话滑窗 vs 分层 KV/结构化事实槽 vs 向量记忆库（参考 `MemCoder` / `Mem0` / `Zep`）；
     - `Ex`（Experience 经验沉淀）：成功/失败轨迹提炼、可复用代码导航规则/Skill 抽象、跨轮次工具调用经验（Workflow/Skill Library）；
     - `Con`（Compression 压缩 / Context 构建）：Token 级剪枝、摘要折叠（`ContextFolding` / `LCM`）、代码骨架提取（Tree-sitter Skeleton / `SWE-Pruner`）；
     - `Main`（Maintain 维护与更新）：意图切换时的旧上下文淘汰/冲突覆盖、记忆一致性校验、防错误雪崩（Error Rollback）。
  3. **横向对齐图 2 两大对照维度**：
     - 「通用方法」vs「代码/仓库任务专用方法」的差异边界；
     - 五类工程载体（`Skill` / `Memory` / `Agent` / `Management` / `Harness`）的存储媒介与评测切入点。
- **交付物**：`repoqa_hub/reports/03_methods_mechanism_matrix.md`

### Phase 4：多轮评测指标（Multi-Turn Metric）体系设计（对齐图 3 ④ & 图 1 链式 Metric）
- **目标**：系统回答“多轮角度的 Metric 是什么”，并给出可直接落代码运行的评测规范。
- **具体动作**：
  1. **批判现有指标**：用 `CodeRepoQA` 真实样本演示 `Text Similarity`（BLEU/ROUGE/Embedding 余弦相似度）在多轮意图修改/否定场景下的致命失效（例如用户第 3 轮修改了过滤条件，模型沿用旧答案依然拿高文本相似度）。
  2. **多轮 Metric 文献梳理**：整合代码领域（`RepoProbe` 原子 Checklist、`Part. RepoBench`、`SWE-Explore` Line-NDCG、`Code-QA-Bench` 事实与文档消融）与 NLP 多轮领域（`MT-Bench` 多轮衰退、`MultiChallenge` 约束保持、`InCo` 一致性、`Conversation-level Pass@k`）的多轮指标范式。
  3. **提出本课题五维多轮指标框架**（直接实现图 1 底部 `[Query1 ✓ -> Query2 ✓ -> Query3 ✓ -> Query4 ×]`）：
     - **M1 · Turn-Level Checklist Recall（单轮原子要点覆盖率）**：每轮基于 `RepoProbe`/`SWE-Atlas` 式细粒度原子核验点打分，替代文本相似度；
     - **M2 · Chain Survival & First-Failure Turn（链式存活率与首次失效轮次）**：统计整条 4 轮链全部通过率（Full-Chain Pass）以及前缀通过率曲线 $P(\text{Turn } 1..\!k\text{ all }\checkmark)$；
     - **M3 · Intent-Shift Adherence（意图变更遵循度）**：专门针对 `Add`（新增约束是否生效）、`Modify`（旧条件是否被正确覆盖而非混杂）、`Switch`（话题切换后是否避免旧上下文干扰）分别计分；
     - **M4 · Grounded Faithfulness & Code-Only Delta（代码证据忠实度与去文档差值）**：核验引用文件/符号/行号是否真实存在于对应 Commit 快照，并用云盘已有 `stripped_code_only` 镜像测算「是否真正读懂代码而非复读 README」；
     - **M5 · Context Efficiency & Degradation Slope（上下文压缩效率与多轮衰减斜率）**：衡量不同 `Memory/Compression/Maintain` 策略在 Token 预算受限下第 1 轮到第 $N$ 轮的性能衰减斜率。
- **交付物**：`repoqa_hub/reports/04_multiturn_metric_framework.md`

### Phase 5：2025–2026 新近一年多轮 RepoQA 种子基准构造与四模型摸底（直接落盘 `04_our_benchmark/`）
- **前提**：Phase 1–4 通过导师组会确认后立即启动。
- **核心配方**：
  - **仓库与时间**：严选 **2025–2026 近一年活跃多语言仓库**（Python / TypeScript / Go / Rust / Java），通过 `fetch_snapshot.py` 冻结零 `.git` 快照并生成 `code-only` 对照镜像；
  - **多轮链构造**：结合 **真实 Issue 追问链 + 长程复杂任务拆解**，首批精标 **30–50 条 4 轮意图演变链**（显式标注 `Init → Add → Modify → Switch` 与跨轮依赖边），每轮配原子 Checklist 与代码行级证据；
  - **首轮基座摸底**：在 `02_repoqa_eval_workbench.ipynb` 上调用图 2 指定的 **`Qwen` / `GPT` / `Claude` / `DeepSeek`** 四大系列模型，跑出首组 `Query1 → Query2 → Query3 → Query4` 衰减曲线与 `RAG vs Agent`、`完整仓 vs code-only` 消融结果。

---

## 五、下次组会可直接交付的 4 份材料清单（与图 3 一一对应）

1. **[数据集精读册]** `01_dataset_casebook_and_nlp_comparison.md` —— 回答图 3 ①（原样 Query + 问题关联 + 自然语言对照 + 那 4 个东西）
2. **[长程任务拆解]** `02_long_horizon_task_decomposition.md` —— 回答图 3 ②（复杂长程任务拆步分析 + 与多轮意图演变的映射）
3. **[方法机制矩阵]** `03_methods_mechanism_matrix.md` —— 回答图 3 ③（`Emb / Graph / RAG` + `Memory / Ex / Con / Main` 怎么做）
4. **[多轮指标体系]** `04_multiturn_metric_framework.md` —— 回答图 3 ④（多轮角度 Metric 综述 + 链式 5 维评测设计）

> **建议立刻启动顺序**：直接从 **Phase 1（从云盘 585k Parquet 和 5 大基准里自动导出“肉眼精读样本册” + 补全自然语言多轮对照）** 和 **Phase 2（拆解 `SWE-Atlas-QnA` / `SWE-Explore` / `FeatureBench` 长程任务）** 开始，1 天内即可把最硬核的“看数据本身”交差材料拿到手。
