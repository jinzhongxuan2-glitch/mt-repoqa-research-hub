# Phase 3 交付报告：仓库级多轮方法机制全景矩阵（检索 × 记忆演化 × 五大媒介 × 缺口蓝图）

> **任务对齐**：导师手写笔记图 3 ③「`方法整理：怎么 Emb / Graph / RAG` + `Memory / Ex(Experience) / Con(Compression/Context) / Main(Maintain) 怎么做`」+ 图 2 五阶段 Pipeline 与五大工程媒介（`Skill / Memory / Agent / Management / Harness`）+ 图 1「`通用 vs 任务专用`」「`外挂 RAG（仓库 + 历史对话）`」「`演化 <Memory>`」  
> **文献与系统依据**：整合工作区已积累的 87 篇阶段文献（含 22 篇仓库级论文、12 篇多轮记忆精读、`MemCoder`/`Context-Folding`/`LCM` 全文）及 2025–2026 顶会/工业标杆，由 [build_methods_matrix.py](../pipelines/build_methods_matrix.py) 结构化编目为 **34 个代表方法/系统**（18 代码专用 + 13 通用 + 3 混合），完整数据见 [methods_mechanism_catalog.json](./methods_mechanism_catalog.json)。  
> **生成日期**：2026-11-30 · **云盘存档**：`gdrive:RepoQA_Research_Hub/`

---

## 一、总体技术全景：五阶段 Pipeline × 七大原语 × 五大工程媒介

导师图 2 将整个研究抽象为五段式主流程 `[Repo: Dialogue] → [Retrieval] → [Content] → [SE Task] → [Result]`，并在下方点名 **7 大机制原语** 与 **5 类存储/工程媒介**。下面的分层映射图把这三套维度彻底打通：

```mermaid
flowchart TB
    IN["输入层：Repo Snapshot (Commit 冻结) + Multi-Turn Dialogue (意图不断变化)"]

    subgraph RET["阶段一：Retrieval 检索侧（怎么找？）"]
        E["1. Embedding 嵌入检索\ncAST AST切块 · CoSQA/RLCoder\nConvGQR/CHIQ 多轮改写 · BM25+Dense RRF"]
        G["2. Graph 图结构检索\nAider RepoMap (PageRank) · RepoGraph\nCodexGraph · RANGER · LARGER (词法锚定)"]
        RA["3. RAG vs Agentic Search\nRepoformer 选择门控 · RepoCoder 迭代\nDeepRepoQA MCTS · Subagent vs 索引"]
    end

    subgraph CTX["阶段二：Content 上下文与记忆演化侧（怎么存、压、学、维护？）"]
        MEM["4. Memory 记忆层\nMemGPT 虚拟内存 · A-MEM 卡片盒\nZep 双时态图 · Mem0 · LongMemEval 键扩展"]
        EXP["5. Experience 经验层\nReflexion/ExpeL 洞察池 · Voyager/AWM 技能库\nACE 活剧本 · MemCoder Git 经验内化"]
        CON["6. Compression 压缩层\nLongCodeZip 5.6x · SWE-Pruner 0.6B略读\nLaMR 双CRF · ACON · Context-Folding · LCM DAG"]
        MAIN["7. Maintain 维护层\n需求生命周期覆写 · Commit 索引懒更新\nState-Update 重建 · Verification Gate 回归门控"]
    end

    subgraph MED["横切承载层：五大工程媒介（图 2 Inside: 上下文怎么存储的？）"]
        M_ALL["Skill (可复用流程/剧本)  |  Memory (外置持久状态库)  |  Agent (主动探索/折叠策略)\nManagement (多轮预算/交接/异步协作)  |  Harness (ACI 工具接口/磁盘规则/检查点)"]
    end

    OUT["阶段三：SE Task & Result（RepoQA / Generation / Issue → 链式原子验证 [Q1✓→Q2✓→Q3✓→Q4×]）"]

    IN --> RET --> CTX --> OUT
    MED -.->|"工程落地载体"| RET
    MED -.->|"工程落地载体"| CTX
```

- **34 方法统计分布**：按领域分 **18 代码专用 / 13 通用 / 3 混合**；按原语分 `Maintain`(13)、`RAG_Agent`(11)、`Compression`(10)、`Memory`(8)、`Emb`(7)、`Graph`(7)、`Experience`(5)；按工程媒介分 `Management`(14)、`Memory`(12)、`Agent`(10)、`Harness`(8)、`Skill`(5)（单方法可跨多原语/多媒介）。

---

## 二、检索侧「怎么做」：`Embedding` × `Graph` × `RAG vs Agentic Search`

Phase 1 & 2 的实测已经证明：单靠扩大上下文窗口解决不了仓库级问题（`LongCodeBench` 显示 Claude 3.5 Sonnet 在超长窗口下性能从 **29% 跌至 3%**、Qwen2.5 从 **70.2% 跌至 40%**；`Lost in the Middle` 证明中间位置证据被严重忽视）。因此，检索侧必须在 **「精准切块 → 多轮改写 → 结构图导航 → 按需触发」** 四步上做细。

### 2.1 `Embedding`（嵌入检索怎么做）——从“按行瞎切”到“AST 切块 + 多轮改写 + 混合融合”

| 环节 | 传统错误做法（为什么失效） | 现代标杆实现（具体怎么做） | 代表工作与实测依据 |
| :--- | :--- | :--- | :--- |
| **1. 代码切块 (Chunking)** | 按固定字符/行数切块，经常把函数体、`try/except` 或类定义腰斩，破坏语义完整性 | 使用 Tree-sitter 解析 AST，自顶向下递归拆分超大节点、自底向上合并相邻小兄弟节点，严格对齐函数/类边界并在预算内最大化内聚度 | **`cAST`** (CMU 2025)：在 RepoEval 召回率与 SWE-bench Pass@1 上显著超越定长切块 |
| **2. 向量编码与训练** | 拿通用英文句向量编码代码，难以对齐自然语言意图与驼峰/下划线符号名 | ① 用真实搜索日志做对比学习（`CoCLR` 查询重写增强）；② 无标注下用**加权困惑度奖励（对前 $k$ token 和 API/标识符加权）** 通过 RL 训练代码检索器 | **`CoSQA/CoCLR`** (ACL 2021, +10.5pp)；**`RLCoder`** (2024, Split-Aggregate 候选构造，EM 均值 **+12.2%**) |
| **3. 多轮查询改写 (Multi-Turn CQR)** | 直接拿第 3 轮原句（如 `"那它里面怎么处理并发超时？"`）做 Embedding，缺少主语和文件路径导致召回雪崩 | **两步重写**：先对历史对话做共指与省略消歧增强（History Enhancement），再结合目标生成独立查询 + 伪答案关键词扩展（Pseudo-Answer Expansion）对齐稠密向量空间 | **`CHIQ`** (EMNLP 2024) + **`ConvGQR`** (EMNLP 2023)：在 TopiOCQA/TREC CAsT 上让开源小模型逼近闭源改写效果；代码场景须额外**强保留文件路径、符号名与当前有效约束** |
| **4. 混合召回与门控** | 纯稠密检索漏掉精确错误码/变量名；每轮无脑检索引入噪声且耗时占推理 53% | ① **BM25（精确符号）+ Dense（语义意图）+ RRF 倒排融合**；② 用单次前向特殊 token `<cc>` 预测“检索是否带来 ES 正收益”，无益则跳过 | **`Repoformer`** (ICML 2024)：RepoEval UT `25.71%→28.79%`，阈值策略加速 28%（贪心 69%）；`CodeRAG-Bench` (2024–2025) 证实混合召回优于单一检索 |

### 2.2 `Graph`（代码图检索怎么做）——为什么纯 Embedding 搞不定跨文件调用？

Phase 2 实测 `SWE-bench_Pro` 跨 **4.87 文件**、`FeatureBench` 跨 **14.44 文件**、`LoLBench` 跨 **30.36 文件**，而目标模块类名常不出现在自然语言提问里（`RepoMirage` 称之为**探索漂移 Exploration Drift**）。代码图把隐式依赖显式化，主流有 **5 条工程实现路线**：

| 代表方法 | 图节点粒度 | 边类型 | 物理存储形态 | 检索/排序算法（怎么做） | 变更维护机制 | 实测效果与代价边界 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`Aider RepoMap`** (2024–2025 工业标杆) | 文件 + 类/函数签名（忽略实现体） | 跨文件定义-引用有向边 | 本地 SQLite / diskcache（Tree-sitter 增量解析） | **Personalized PageRank**（重启向量偏向当前对话/修改文件）+ **二分搜索**拟合 ~1K token 压缩骨架 | 按文件 `mtime` 增量更新 | 极低开销、零图库依赖；仅提供全局“目录导航”，不含函数内部逻辑细节 |
| **`RepoGraph`** (ICLR 2025) | 代码行级 / 定义-引用节点 | `def-ref` 与调用边 | 内存/本地轻量图模块 | 即插即用式 $k$-hop 结构邻域展开，补充扁平 RAG 漏掉的跨文件定义 | 静态随任务构建 | 在 SWE-bench 与 CrossCodeEval 上稳定超越扁平文本 RAG |
| **`CodexGraph`** (NAACL 2025) | AST / 符号级多属性节点 | 导入、继承、调用、包含 | 外部图数据库（Neo4j） | 双代理架构：由 LLM 将自然语言任务翻译为 **Cypher 图查询语句**精确取子图 | 依赖外部 DB 重建/写入 | 精确结构召回强，但引入图数据库部署门槛与 Cypher 语法出错风险 |
| **`RANGER`** (2025) | **细至变量级**的代码知识图谱（`Module/Class/Func/Method/Field/GlobalVar`） | 层级包含 + 跨文件 `Import` 拼接 + 节点双层自然语言描述与向量（`mxbai-embed-large-v1`） | Neo4j 图库 + 节点向量 | **双阶段路由**：实体明确查询走高速 Cypher；自然语言查询走 **MCTS 图探索**（Bi-encoder 扩展 + `bge-reranker-v2-m3` Cross-encoder 模拟打分） | 离线静态建图（代码大改更新成本高） | CodeSearchNet NDCG@10 **0.786**（超 Qwen3-8B 0.725）、RepoQA **0.741**、CrossCodeEval+BM25 EM **36.27** vs 28.57 |
| **`LARGER`** (2026-05) | **4 类节点**（目录、文件、类、函数） | 包含、导入、调用、继承 + **源码到测试/文档/配置跨制品边** | **本地逐文件 JSON sidecar**（无需外部图库！） | **词法锚定扩展**：代理照常 grep → 命中项对齐图锚点 → 置信度过滤（$\theta=0.5$）→ 结合 **Leiden 社群软先验**取 Top-$k=10$ 邻居并直接内联附注到搜索结果 | **跨 Commit 路径级懒对齐**（只更新新增/修改文件） | 同骨干 Codex 下 LocBench Acc@5 **`74.1%→87.0%`**，MuLocBench **`50.0%→55.7%`**（去图掉 7.5pp）；前提是词汇搜索能先碰到锚点 |
| **`SWE-Debate`** (ICSE 2026) / **`AutoCodeRover`** (ISSTA 2024) | AST 类/方法/变量级依赖图 | 调用、继承、导入、变量引用 + 测试频谱 SBFL suspiciousness | 内存静态图 / AST 结构 API | `SWE-Debate` 沿图生成多条**故障传播链** → 3 轮多代理竞争辩论消歧根因；`AutoCodeRover` 迭代 AST API + SBFL 定位 | 静态随任务构建 | `SWE-Debate` 辩论消歧带来 +4.2% 增益；`AutoCodeRover` SWE-bench Lite 19.0% 仅需 `$0.43`/题 |

> **关键工程结论**：工业落地首选 **`Aider RepoMap`（全局低成本结构骨架）+ `LARGER` 式本地 JSON Sidecar 词法锚定图扩展**——既免除了重型 Neo4j 图数据库运维，又让代理无需学 Cypher 即可在日常 `grep` 里顺手看见跨文件调用者与测试文件。

### 2.3 `RAG vs Agentic Search`（静态索引检索 vs 代理多步自主搜索怎么选？）

这是图 2 红笔特别标出的核心对照（`RAG. Agent ①`）。最新 2026 实证打破了“Agent 永远强于 RAG”的迷思：

| 范式 | 典型代表 | 工作机制（怎么做） | 实测优势 | 致命短板（有实测数据支撑） |
| :--- | :--- | :--- | :--- | :--- |
| **1. 迭代式 RAG** | **`RepoCoder`** (EMNLP 2023) | 初次检索 → 生成草稿补全 → 用草稿里的新符号再检索 → 二次生成 | 2 轮迭代即逼近 Oracle，函数 Pass Rate `23.32%→42.63%`，成本极低 | **无状态**、局限于单轮补全；遇到抽象架构问题（无明显词面线索）难以启动 |
| **2. 单路径 ReAct Agent** | **`SWE-agent`** (NeurIPS 2024) | 自主循环调用 `find/grep/view_file/edit/test` 动态探索 | 能验证动态执行与多跳跟踪；SWE-bench Lite ACI **18.0%** 远超 RAG **2.67%** | 易陷入单路径盲区与 **74.29% 文件重访**（Phase 2 实测）；失败轨迹常盲目滚屏耗尽预算 |
| **3. 多路径树搜索 / 确定性管线** | **`DeepRepoQA`** (2026) / **`LingmaAgent`** (2025) / **`Agentless`** (2024) | `DeepRepoQA` 采用 **4-Agent MCTS**（Perception 汇总死胡同 → Planning → Execution 证据去重引用 → Evaluation 0–100 UCT 打分）；`Agentless` 采用分层目录→骨架→行定位的确定性 3 阶段管线 | `DeepRepoQA` 在 SWE-QA 上 GPT-5.1 达 **70.06**（超 SWE-agent 65.39），20 节点收敛；`Agentless` SWE-bench Lite **32.0%** 仅 `$0.70`/题 | 树搜索调用次数与费用上升；确定性管线缺乏动态多轮交互适应性 |
| **4. 隔离式子代理搜索 (Subagent)** | **`Deep Agentic Search`** (2026 实证) | 主规划代理把搜索派给独立窗口子代理（68.8% 工具调用发生在子代理内），仅收回自由文本摘要 | 保护主上下文窗口不被海量 grep/文件输出污染 | **反直觉警告**：在 SWE-QA 上，**扁平语义向量检索在全部 4 模型均战胜深度子代理（总通过率 65.2% vs 46.2%，每条通过成本 `$0.32` vs `$0.74` 便宜 2.3×！）**；**41.8% 失败源于主/子代理交接失调（其中 91% 为静默自信答错！）** |
| **5. 异步被动感知多代理** | **`AgentRadio`** (2026) | 提供 `thread / message / wait` 异步后台通信原语，4 个分工代理边干边共享中途发现 | 在 SWE-Atlas QnA (124 题) 上达 **62.1%**，超越单代理 Opus 4.6 (**32.3%**, +29.8pp) 与 Opus 4.8 (**57.2%**) | Token 总消耗显著放大，且需防止错误中间假设通过广播污染其他代理 |

> **选型黄金准则**：对**只读问答与可预索引仓库**，优先「**混合索引 + 图锚定**」打底（省一半成本且防交接丢事实）；对**多文件修改与需要运行验证的复杂任务**，采用「**单 Agent ACI + 结构化证据表交接（禁止自由文本摘要交接！）**」，仅在超大任务上启用多路径或异步协作。

---

## 三、上下文与记忆演化侧「怎么做」：`Memory` × `Ex` × `Con` × `Main`

### 3.1 `Memory`（记忆层怎么做）——数据结构与读写演化机制对比

先厘清基础界线（引用本地 12 篇精读报告的经典区分）：**长上下文 ≠ 长期记忆**（前者是桌子面积，后者是离桌资料的编目、更新与取回）；**检索键 ≠ 存储值**（目录可以精炼，正文必须保真）。

| 代表方法 | 记忆物理结构 | 写入与组织机制（怎么做） | 检索机制 | 知识更新/时间处理 | 实测表现与代码场景局限 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`CoALA`** (TMLR 2024) | 工作记忆 + 情景 / 语义 / 程序三类长期记忆 | 概念蓝图：区分内部动作（推理/检索/学习）与外部接地动作 | 按记忆类型路由 | 架构框架，无具体实现 | 提供最清晰的模块化分解地图 |
| **`MemGPT / Letta`** (2023–2025) | 类 OS 虚拟内存：主上下文（System+Core+FIFO）↔ 外部归档/召回库 | 容量预警中断时，由 LLM 主动调工具（`core_memory_replace`, `archival_insert`）换入换出 | `archival_search` / `conversation_search` | 靠模型自主覆盖 Core Memory | 深度检索 GPT-4 `32.1%→92.5%`；换页依赖模型启发式决策，不感知代码依赖 |
| **`A-MEM`** (NeurIPS 2025) | **Zettelkasten 卡片盒网络**（原文+时间戳+关键词+标签+上下文描述+向量+链接） | 写入新交互时先生成丰富属性 → 向量 kNN 召回旧卡片 → **LLM 自主决定建边并反向更新旧邻居的描述与标签** | 语义检索卡片并沿链接带出关联邻居 | 支持邻居描述演化，但**无提交版本、分支或失效/撤销语义** | LoCoMo GPT-4o-mini Temporal F1 **45.85%** (vs MemGPT 25.52%)；但 **Adversarial 拒答 F1 仅 50.03%（低于完整历史 69.23%）**，演化可能放大误关联 |
| **`Zep / Graphiti`** (2025) | **双时态知识图谱**（情景节点 + 语义实体/边，每条边带 `valid_at` / `invalid_at`） | 增量抽取实体与关系边；当新事实与旧边冲突时，**将旧边标为 `invalid_at=now` 而不物理删除** | 语义 + BM25 + 图遍历混合检索（**零运行时 LLM 调用**） | **原生支持时间窗口查询、历史审计与无冲突知识覆写** | 在时序推理与知识更新场景优势明显；原设计面向企业/对话实体，尚未原生接入 AST/Commit 版本 |
| **`Mem0`** (2025) | 蒸馏原子事实库 + 向量/BM25/可选图记忆 | 两阶段抽取与更新：对比候选旧事实执行 `ADD / UPDATE / DELETE / NOOP` | 混合低延迟检索 | 显式支持事实 `UPDATE/DELETE` | Token 开销极低、易工程部署；事实蒸馏易丢失精确代码签名与行号 |
| **`LongMemEval Index-Retrieve-Read`** (ICLR 2025) | 轮次粒度原文库 + 扩展检索键 + 时间戳 | **关键机制：存储值保留完整原文（Value = Raw Turn），检索键拼接“原文 + 抽取事实”（Key Expansion）** | 向量检索 + 时间范围过滤 + JSON Chain-of-Note 阅读 | 显式保留时间戳；弱模型可能误猜时间范围过滤掉真证据 | M 集 Recall@10 `0.692→0.784`，GPT-4o QA `0.670→0.720`；**实证证明“扩键保原文”显著优于“用摘要替代原文”** |

### 3.2 `Ex`（Experience 经验与 Skill 怎么做）——不改模型权重如何“越干越聪明”？

| 代表方法 | 经验存储载体 | 经验提取与演化机制（怎么做） | 在线复用方式 | 实测增益与代码适配性 |
| :--- | :--- | :--- | :--- | :--- |
| **`Reflexion`** (NeurIPS 2023) | 单任务内口头反思滑窗 | 执行失败后，由自评估器触发生成自然语言错误归因，写入下一轮尝试提示 | 同任务多轮重试 | 仅限单任务内部，跨任务不持久化 |
| **`ExpeL`** (AAAI 2024) | 跨任务自然语言洞察池 + 成功轨迹库 | 离线对比成功/失败轨迹对，通过 **`ADD / UPVOTE / DOWNVOTE / EDIT`** 投票机制迭代提炼通用规则 | 推理时注入高票洞察 + Top-$k$ 相似成功轨迹 | HotpotQA→FEVER 迁移 **59.0% vs 40.3%**；离线静态文本，仓库更新后易过期 |
| **`Voyager` / `AWM`** (2023 / ICML 2025) | 可执行验证代码技能库 / 高频子流程工作流库（Workflows） | 从过往成功轨迹中**自动归纳高频复用的多步子程序（Sub-routines / Skills）**，按功能描述建向量索引 | 遇到相似长程任务时整块注入可调用 Skill/Workflow，跳过重复摸索 | `AWM` 在 Mind2Web / WebArena 显著提效并大幅削减冗余探索步 |
| **`ACE` (Agentic Context Engineering)** (Late 2025) | 结构化演化的 **「活剧本（Living Playbook）」**（带正/负效用计数的条目化规则） | **三角色闭环**：`Generator` 执行 → `Reflector` 基于环境反馈剖析根因 → `Curator` 执行**局部增量 Delta 更新与去重**，避免传统整体重写导致的「简短偏见（Brevity Bias）」与「上下文坍塌（Context Collapse）」 | 每轮直接作为结构化系统指令注入，支持性能退化回滚 | 在不微调权重下媲美昂贵 Prompt 优化器，极适合改造成**仓库级项目规范与排障 Playbook** |
| **`MemCoder`** (清华大学, 2026-03) | **FAISS 本地向量库**存结构化六元组 $m_i=(o_i,c_i,k_i,p_i,r_i,s_i)$（原始 commit/diff/关键词/问题/根因/方案） | **代码专属三阶段闭环**：① 仅对 `Embed(k_i ⊕ p_i)` 建索引 + **Cross-Encoder 二阶段重排**；② 在线 **Refining Sub-agent** 基于 patch 与轨迹生成最小复现测试与核验清单；③ **`Self-Internalization`** 结晶人工验证解回流 $M$ | 严格时间过滤（仅召回早于当前 Issue 的历史 Commit），支持多轮自适应检索（单次 top-$k=8$ 达峰 78.0%，$k=64$ 暴跌至 58.0%） | **SWE-bench Verified (DeepSeek-V3.2 pass@1)** 完整消融链：无记忆 **68.4%** → 原始 Commit **73.0% (+4.6pp)** → 结构化六元组 **76.4% (+3.4pp)** → 加 Refining **77.8% (+1.4pp，总 +9.4pp)**；GPT-5.2 pass@1 **78.8%** |

### 3.3 `Con`（Compression 上下文压缩怎么做）——从“盲删 Token”到“任务感知略读 × 主动折叠 × 无损 DAG”

综合本地专题汇总、`LongCodeZip`、`SWE-Pruner`、`LaMR`、`ACON`、`Context-Folding` 与 `LCM` 原文，上下文压缩已经历 **五代范式跃迁**：

| 压缩代际 | 代表工作 | 触发时机 | 压缩依据与核心算法（怎么做） | 压缩比 / 性能实测 | 代码多轮场景评价 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **第 1 代：通用困惑度剪枝** | `LLMLingua` / `LongLLMLingua` / `LLMLingua-2` (2023–2024) | 静态预处理 | 用小模型困惑度（PPL）或问题条件对比 PPL / 二分类器删除“易预测”词元 + 文档重排 | 最高 20×；NQ +21.4% | **代码场景高危**：忽视 AST 与依赖，常删掉关键变量声明/括号导致语法逻辑崩坏 |
| **第 2 代：参数内/KV 隐压缩** | `ICAE` / `GistTokens` / `DMC` (2023–2024) | 推理编码阶段 | LoRA 编码至 128 记忆槽 / 改写注意力掩码为 Gist Token / Gumbel-sigmoid 动态合并 KV-Cache | 4×–16× 压缩，吞吐最高 3.9× | 仅限开源可控权重；有损压缩难以 100% 还原精确符号名与行号 |
| **第 3 代：代码结构分层免训练/Oracle 蒸馏压缩** | **`LongCodeZip`** (2025)<br/>**`SWEzze`** (2026-03) | 推理前按预算 | • `LongCodeZip`（免训练）：① 函数级用 **近似互信息 $\text{AMI}(c,q)=\text{PPL}(q)-\text{PPL}(q\mid c)$** 粗排；② **困惑度尖峰切块 + 0/1 背包 DP** 在自适应预算下精选<br/>• `SWEzze`：离线用遗传搜索 + Delta Debugging 找 1-minimal 测试通过子集（OCD），LoRA 蒸馏 0.6B 打分器 | • `LongCodeZip`：**最高 5.6× 无损压缩**，RepoQA 5.3× 达 **80.7%**（vs LongLLMLingua 71.2%）<br/>• `SWEzze`：Agentless 压缩 **~6×**，GPT-5.2 修复率 **53.2%→57.8% (+4.6pp)** | `LongCodeZip` 免训练极易部署；`SWEzze` 证明测试驱动的极小充分集蒸馏优于通用文本压缩 |
| **第 4 代：任务目标 + 双维依赖行级剪枝** | **`SWE-Pruner`** (2026-01)<br/>**`LaMR`** (2026-05) | 每轮文件读取工具拦截中间件 | • `SWE-Pruner`：代理显式提出略读目标 → **0.6B (`Qwen3-Reranker` + 单线性链 CRF)** 按行打分留行<br/>• `LaMR`：融合第 7/14/28 层特征 → **双独立 CRF（语义证据 vs 依赖支持，零 LLM 由 AST 自动追踪标）** → **MoE 门控 + Viterbi 解码 + AST 后处理修复（补回作用域头/import/闭包）** | • `SWE-Pruner`：Sonnet 4.5 **72.0%**（−23.1% token）、GLM-4.6 **−38.3%**；**但在 Opus 4.6 上误删支撑行反致总 token 膨胀 +6.6%**<br/>• `LaMR`：赢 **12/16** 多轮对比，Sonnet 4.5 **−30.5% token**，Opus 4.6 **76.0% 且 −3.0% token**，LCC 8× EM **+3.5** | **目前代码行级压缩最强路线**；`LaMR` 的依赖 CRF + AST 语法修复直接消除了单目标略读的误删反噬 |
| **第 5 代：效用优化 / RL 主动折叠 / 确定性无损 DAG** | **`ACON`** (ICML 2026)<br/>**`SUPO`** (2025)<br/>**`Context-Folding`** (2025-10)<br/>**`LCM`** (2026-02) | 阈值触发 (`ACON`/`LCM`)、周期重置 (`SUPO`) 或代理自主 (`Folding`) | • `ACON`：离线对比 `(全历史成, 压缩败)` 轨迹优化压缩指南（UT+CO），历史/观察双路径<br/>• `SUPO`：摘要增强 MDP，端到端 RL 协同优化工具调用与周期摘要策略<br/>• `Context-Folding`：主线程/非嵌套子分支双态 + **`branch`/`return` 前缀对齐 KV-Cache 回滚** + **`FoldGRPO`** 三重过程惩罚（主线程 >50% 窗长扣 `-1`、越界 `-0.2`、工具失败 `-1`）<br/>• `LCM`：**嵌入式 PostgreSQL 不可变原库 + 分层 Leaf/Condensed 摘要 DAG + >25K 大文件留磁盘仅存探索摘要** + **三级升级摘要（常规 → 要点 → 512-tok 确定性截断保证收敛）** + `lcm_grep`/`lcm_expand`（仅子代理可展开防主窗溢出）+ `llm_map`/`agentic_map` | • `ACON`：AppWorld 峰值 `9.93K→7.33K`（Hard 仍掉 `39.7%→30.2%`，单卡延迟 `73.2s→87.7s` 反增）<br/>• `SUPO`：BrowseComp-Plus **+14.0pp**<br/>• `Context-Folding`：SWE 活跃主线程从 **48,908 → 8,885 token（超 90% 压缩）**，SWE-bench Verified **58.0%**（超越 327K ReAct GRPO 57.4%）<br/>• `LCM`：OOLONG (8K–1M, Opus 4.6) 均分 **74.8 vs Claude Code 70.3**（512K 领先 **+12.6 分**） | **`LCM`（无损不可变原库 + 确定性 DAG）+ `Context-Folding`（主动分支卸载噪声）+ `LaMR`（代码依赖保底）** 是应对 Phase 2 实测 **74.29% 文件重访** 的终极组合！ |

### 3.4 `Main`（Maintain 上下文维护、意图覆写与防回归怎么做）

在 7 大原语中，`Maintain` 是决定多轮系统“会不会越聊越错、越改越坏”的**核心护城河**（`When Attention Closes` 证明多轮注意力单调关闭，即使残差流 AUC 达 0.99 模型也提取不出；`Regression Accumulation` 证明跨轮冲突占编程多轮失败的 **55.7%**！）。实测最有效的 4 个维护子原语如下：

1. **需求生命周期台账与双时态覆写（解决 `Modify / Revoke / Knowledge-Update`）**：
   - 借鉴 `Zep/Graphiti` 的 `valid_at / invalid_at` 双时态边与 `Evolving User Intent`（`arXiv:2607.20734`）的显式意图状态机，把用户需求从扁平聊天流中剥离为**独立结构化台账**，每条约束强制标记状态 `Active | Superseded(by_turn) | Revoked | Tentative(待确认)`，助手自身猜测**绝不自动升级为用户硬约束**。
   - 当第 5 轮用户说“改读 Parquet，保留 CSV 导出”时，精准将“读 CSV”置为 `Superseded`，保留“导出 CSV”为 `Active`，杜绝普通摘要合并成“支持 CSV 与 Parquet”导致方向混淆或过期需求复活！
2. **仓库状态与 Commit 同步失效（解决代码演进漂移）**：
   - 借鉴 `Aider`（文件 `mtime` 哈希）与 `LARGER`（跨 Commit 变更集对齐），所有缓存的代码片段、行号证据与记忆卡片必须绑定 `(commit_sha, file_path, symbol_hash)`；一旦文件被修改或重命名，自动将关联的旧行号记忆标为 `Stale` 强制重读，避免模型拿着旧版代码副本瞎改。
3. **反位置衰减的状态重建与末尾锚定（解决 `Lost in the Middle` & 历史干扰）**：
   - `Evaluating Prior Context Sensitivity` 证实把核心指令/有效约束在当前轮末尾重申可挽回高达 **86%** 的掉分；`State-Update Prompting` 每轮丢弃冗长原文历史、重建 XML `<info>` 结构化状态并在末尾重申，实现**信息过滤 +32.6%、QA +14.1%、延迟 −73.1%、Token −59.4%**（据原文摘要直接核验）。
4. **可执行验证门控与有限回滚（解决多轮回归累积）**：
   - `Regression Accumulation` (ASE 2026) 的 **`Verification Gate`** 在每轮改完后跑已有测试，一旦通过率下降且存在历史通过快照，携带失败信息与上版通过代码触发一次受控重试（仅当不劣于候选时保留），在零权重微调下把第 8 轮通过率从 DeepSeek-V3 **`75.8%→87.9%`**、Llama-3.1-8B **`31.6%→47.3%`**；而 `SWE-agent` 在每次 `edit` 后立即运行 linter，引入语法/未定义名称错误即直接拒写回滚。

---

## 四、两大横切深度对比（直接回应导师图 1 & 图 2 核心追问）

### 4.1 通用方法 vs 代码/仓库任务专用方法（图 1 `通用 / 任务` 边界拆解）

| 对比维度 | 通用对话/文本方法（General） | 仓库级代码专用方法（Code / Repo-Specific） | 迁移与改造结论 |
| :--- | :--- | :--- | :--- |
| **关联本质** | 语义相似、实体共指、话题连贯（如 `TopiOCQA`、`A-MEM`） | **强结构依赖**（导入、继承、调用链、接口签名、跨文件读写状态，如 `LARGER`、`LaMR`） | 语义相似仅做粗筛，**必须叠加 AST/调用图结构边** |
| **压缩容错度** | 高容错：丢几个修饰词或做自然语言意译仍可答对 | **零容错**：丢失 1 个变量名、参数位置、默认值或行号即导致编译报错或答非所问 | 禁用纯 PPL 通用剪枝（`LLMLingua`），须改用 **`LongCodeZip` / `LaMR` / `LCM` 无损指针** |
| **真相源 (Ground Truth)** | 对话历史本身即唯一真相源 | **双重真相源**：`当前文件系统/Commit 代码`（物理权威）+ `当前有效用户需求`（意图权威） | 代码原文优先按需重读而非依赖旧摘要；当用户假设与源码冲突时，须坚持源码忠实性（`SA`） |
| **验证机制** | 依赖 LLM-as-a-Judge 或参考文本重叠（BLEU/ROUGE/F1） | 拥有**编译器、Linter、单元测试、临时探索脚本、精确文件行号**等客观硬验证器 | 优先用可执行护栏与原子事实 Checklist（`RepoProbe` / `SWE-Atlas`）替代主观摘要打分 |
| **多轮主要失败模式** | 话题遗忘、偏好漂移、跨会话线索漏合 | **跨轮回归累积（55.7% 跨轮冲突）+ 74.29% 文件重访 + 41.8% 子代理交接丢事实 + 过期旧代码契约残留** | **最优策略 = 通用演化框架（`Zep` 双时态 + `ACE` 增量 + `LCM` 无损 DAG）× 代码原语（AST + 依赖图 + `LaMR` + 测试门控）** |

### 4.2 五大上下文存储与工程媒介横评（图 2 `Skill / Memory / Agent / Management / Harness`）

直接回答导师图 2 第 2 问：**「以什么媒介分析的？上下文怎么存储的？怎么比较这五种媒介？」**

| 工程媒介 | 在系统中的定位 | 上下文具体存什么？ | 物理存储形态 | 生命周期 & 存活规则 | 核心优劣判据（怎么测它好不好？） | 学术与工业代表 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. `Skill`**<br/>（技能/流程库） | **程序性知识**（“怎么做某类事”） | 可复用操作规程、工具组合模板、项目规范剧本、已验证代码片段 | 版本化 Markdown 技能文件 / JSON Living Playbook / 向量化函数库 | **跨任务长期持久**；经反思/投票/Delta 增量更新 | 复用命中率、多步任务步数缩减比、跨模型可迁移性 | `Voyager`, `AWM`, `ACE`, `Claude Code Skills` |
| **2. `Memory`**<br/>（记忆系统） | **情景与语义状态**（“聊过什么、改过什么、事实是什么”） | 用户有效需求台账、决策与失败原因、代码知识图谱、Commit 历史经验 | 向量数据库 / 双时态图库 / Zettelkasten 笔记网 / SQLite | **跨轮或跨会话持久**；需支持 `valid_at`/`invalid_at` 失效与版本同步 | 召回 Recall@k、**过期需求复活率**、知识覆写准确率、忠实拒答率 | `MemGPT`, `A-MEM`, `Zep/Graphiti`, `Mem0`, `MemCoder`, `RANGER` |
| **3. `Agent`**<br/>（代理策略层） | **主动控制策略**（“何时查、走哪条路、何时折叠”） | 探索规划树、子轨迹分支栈、当前略读目标、检索门控决策 | 运行时思考链 / MCTS 树节点 / 策略模型权重（RL/SFT） | **单任务运行时动态存在**；通过 `branch/return` 自主伸缩 | 探索效率（少绕路/低重访率）、任务 Pass@1、Token-准确率帕累托前沿 | `Repoformer`, `DeepRepoQA`, `SWE-Pruner`, `Context-Folding (FoldGRPO)` |
| **4. `Management`**<br/>（上下文调度与协作管理） | **预算分配与交接协议**（“窗里留多少、怎么传给同伴”） | 压缩后历史窗口、工具观察摘要、主/子代理结构化证据交接表、异步消息队列 | 活跃 Prompt 拼装器 / 结构化 JSON 证据表 / 后台消息线程 | **单会话内实时调度**；跨压缩/跨代理边界决定哪些信息存活 | **交接事实保留率**（压低 41.8% 静默失败）、峰值 Token、端到端时延（注意 `ACON` 延迟反增陷阱！） | `ACON`, `LaMR`, `LongCodeZip`, `Deep Agentic Search`, `AgentRadio`, `State-Update` |
| **5. `Harness`**<br/>（执行脚手架与基础设施） | **确定性底座与工具界面**（“模型手脚与外部硬盘”） | 分页文件视图（100 行）、Linter 编辑护栏、`/compact` 检查点、磁盘 `CLAUDE.md`/`MEMORY.md`、不可变消息事务库、Docker 沙箱 | 宿主机/容器文件系统 + ACI 工具契约 + Immutable DB + 摘要 DAG | **强确定性持久**（`CLAUDE.md` 与 `Immutable Store` 跨 `/compact` 永不丢失！） | 同模型换 Harness 的控制变量增益（`SWE-agent` ACI 18% vs Shell 11%）、可恢复无损性、防作弊公平性（去 `.git`） | `SWE-agent (ACI)`, `LCM (Volt)`, `Aider RepoMap`, `LARGER`, `Claude Code / Codex`, `DeepSWE` |

---

## 五、痛点缺口量化热力矩阵与本课题 Method 创新蓝图

### 5.1 34 标杆方法 × Phase 1 & 2 七大实测痛点覆盖缺口表（全由脚本实算）

基于 [methods_mechanism_catalog.json](./methods_mechanism_catalog.json) 对全部 **34 个方法**（其中代码专用+混合共 **21 个**）在 7 大实测痛点上按 `0（未覆盖）/ 1（部分覆盖）/ 2（强覆盖）` 打分统计，最致命的研究空白瞬间暴露：

| Phase 1/2 实测痛点 | 全 34 方法中强覆盖数 | **代码/混合 (21 个) 中强覆盖数** | 代码/混合均分 (0–2) | 现有强代表方法 | **空白诊断** |
| :--- |---:|---:|---:|---|---|
| **P2 · 跨文件多跳依赖**（4.87–30.36 文件） | 8 | **8** | **1.29** | `Aider`, `RepoGraph`, `CodexGraph`, `RANGER`, `LARGER`, `DeepRepoQA`, `LaMR`, `AgentRadio` | **已高度拥挤**：单纯再造一个静态代码图难出顶会创新 |
| **P1 · 74.29% 文件重访与长窗退化** | 6 | **5** | **1.05** | `SWE-Pruner`, `LaMR`, `Context-Folding`, `LCM`, `SWE-agent/Claude Code` | **较拥挤但偏单轮/单目标**：多面向静态单任务长轨迹 |
| **P5 · 证据忠实性与抗用户错误诱导 (`SA`)** | 2 | **2** | 0.86 | `LCM`, `Verification Gate` | **显著不足**：几乎所有记忆/压缩方法未测对抗误导与幻觉惩罚 |
| **P6 · 压缩/子代理交接无损保真**（41.8% 静默失败） | 3 | **2** | 0.81 | `LaMR`, `LCM` | **高价值缺口**：自由文本摘要/交接仍是普遍隐患 |
| **P7 · 仓库 Commit 变更与记忆增量同步** | 3 | **3** | 0.57 | `Aider`, `LARGER`, `MemCoder` | **偏弱**：大多只同步索引，未同步失效“旧对话结论与需求映射” |
| **P4 · 多轮强耦合旧约束保持与防回归**（HARD 均 17.6 条需求） | 5 | **2** | **0.48** | `LCM`, `Verification Gate` | **严重缺口**：缺乏需求级生命周期状态管理与回归保护结合 |
| **P3 · 多轮用户意图覆写/撤销 (`Modify/Revoke/Update`)** | **2** *(仅通用)* | **0 ★** | **0.24 ★** | 通用：`Zep/Graphiti`, `Mem0`<br/>**代码专用：无（0 个！）** | **绝对蓝海无人区！** |

> **一句话定调核心科研空白**：在 34 个代表性学术与工业系统中，**代码/混合领域强解决 `P3（多轮意图覆写/撤销）` 的方法数为 `0`**，同时强解决 **`P2（跨文件依赖）+ P3（意图覆写）+ P6（交接/压缩无损保真）`** 的方法数为 **`0`**！

### 5.2 面向本课题的最小高杠杆候选架构与受控实验基线设计

不必“把所有复杂模块硬堆在一起”，而应针对上述 **`P3 = 0` 与 `P2+P3+P6 = 0`** 无人区，设计一个**免训练微调、可插拔、每一组件都可严格消融**的最小候选架构 —— **「双轨版本化证据图与意图台账（VEG-IL: Versioned Evidence-Graph & Intent-Ledger）」**：

1. **左轨 · 双时态意图台账（Intent-Ledger，补齐 P3 + P4）**：
   - 移植 `Zep/Graphiti` 双时态边（`valid_turn / invalid_turn`）+ `Evolving User Intent` 状态机；每轮显式维护 `Active / Superseded / Revoked` 约束集合，在每轮 Prompt 末尾自动重申当前有效约束（吸收 `Prior Context Sensitivity` +86% 恢复红利），彻底隔离过期需求防复活。
2. **右轨 · 词法锚定无损证据表（Evidence-Graph Ledger，补齐 P1 + P2 + P6 + P7）**：
   - 底层用 `Aider RepoMap` + `LARGER` 轻量本地 JSON 依赖图提供跨文件锚定与 Commit 懒失效；
   - 上层模仿 `LCM`（不可变原库 + 可展开指针）与 `RepoProbe`（原子事实清单），把每次探索或子代理返回强制固化为结构化 **「证据卡片 `(file, line_range, symbol, commit_sha, atomic_fact, supporting_deps)`」**，既阻止 74.29% 无效重读，又消灭 41.8% 自由文本交接丢事实。
3. **联结层 · 意图驱动检索与依赖保护压缩（补齐检索-压缩割裂）**：
   - 仅依据左轨的 `Active` 约束做多轮查询改写（`CHIQ` 思路，剔除已撤销旧词）；在 Token 预算紧绷时，将右轨证据卡片中的**接口定义与依赖支撑行**标为硬保护（`LaMR` 思路），优先折叠非活跃分支（`Context-Folding` 思路）并保留 `expand` 无损指针（`LCM` 思路）。

#### 建议受控实验基线梯度（固定同一底座模型 `Qwen/GPT/Claude/DeepSeek`、同一 Commit、同一 Token 预算与 ACI 工具集）
- **B0 · Full Raw History**（不压缩原始多轮历史，观测长度与干扰退化）
- **B1 · Sliding Window + Rolling Summary / `/compact`**（主流生产基线，如 `SWE-agent` 最近 5 观察 + 滚动摘要）
- **B2 · Strong Code Retrieval + Pruning**（`LARGER/RepoMap` + `LongCodeZip/SWE-Pruner`，检验缺意图维护时的极限）
- **B3 · General Evolving Memory**（`A-MEM` / `Zep-style` 通用记忆移植代码场景，检验缺代码结构/无损指针时的极限）
- **B4 · Ours (VEG-IL) + 逐模块消融**（分别去掉双时态覆写、去掉结构化证据表、去掉依赖图扩展，并与 **Oracle 有效意图/金标文件上界**对照，精确定位每一份收益来源）。

---

## 六、可复现资产清册

| 资产 | 路径 | 说明 |
| :--- | :--- | :--- |
| **34 方法建库与缺口分析脚本** | [build_methods_matrix.py](../pipelines/build_methods_matrix.py) | 自动化统计 34 方法的领域/原语/媒介分布与七大痛点覆盖热力矩阵 |
| **结构化方法机制知识库（35 KB）** | [methods_mechanism_catalog.json](./methods_mechanism_catalog.json) | 含全部 34 方法的年份、存储结构、工作机制、实测证据与 7 维痛点评分 |
| **本报告（本地 + 云盘镜像）** | [03_methods_mechanism_matrix.md](./03_methods_mechanism_matrix.md) | 同步归档至 `gdrive:RepoQA_Research_Hub/03_processed_lake/profiles/` |
