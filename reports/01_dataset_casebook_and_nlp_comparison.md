# Phase 1 交付报告：代码与自然语言多轮数据集肉眼精读样本册及四维全景对照

> **任务对齐**：导师手写笔记图 3 ① ——「`数据集：看数据本身，下载下来自己看` → `Query 是什么` · `关联是什么？` · `自然语言也体现一下` · `那 4 个东西`（`<问题有哪些> | 问题关联`、`数据源是什么`、`时间 <新近一年>`、`语言`）」  
> **数据纪律**：本报告涵盖 **6 大仓库级代码基准 + 5 大自然语言（NLP）多轮基准 = 11 个真实数据集**。所有统计数字、字段结构与展示样本 **100% 源自已下载到云盘/本地的原始数据文件**（由 [fetch_nlp_multiturn_refs.py](../pipelines/fetch_nlp_multiturn_refs.py) 与 [export_casebook.py](../pipelines/export_casebook.py) 实跑抽取，零编造、零凭记忆估算）。  
> **生成日期**：2026-11-30 · **云盘存档**：`gdrive:RepoQA_Research_Hub/`

---

## 一、全景总览：11 大基准的「那 4 个东西」四维对照总表

### 1.1 代码基准（6 个）× 自然语言多轮基准（5 个）横向对比

| 领域 | 数据集（年份/顶会） | 实测/官方规模 | 维度 1：`<问题有哪些> \| 问题关联` | 维度 2：`数据源是什么` | 维度 3：`时间 <新近一年>` | 维度 4：`语言` | 评测媒介（Metric） |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Code** | **CodeRepoQA** (SIGIR 2025) | **30 仓 / 585,687 条**（全量实测） | **真实多轮（91.62% ≥ 2 轮）**；兼具单帖内多轮意图演变（修改/添加/切换 34.7 万次）与**原生跨 Issue 图谱边**（`cited_by` 40.0%、`cite` 33.1%、`fixed_by` 11.6% + 跨生态上下游仓边） | GitHub Issues 完整讨论帖 + 时间线事件（无 Commit 代码快照） | **2003–2024**（2024 仅占 **5.56%**；**2025–2026 为 0%**，时效严重断层） | 5 编程语言（TS 37.7%、Py 34.9%、Go 14.7%、JS 6.7%、Java 5.9%）；**实测混杂大量中文**（`dubbo` 58.3%、`vue` 16.9%） | 对比最后一条维护者回复的词法相似度（BLEU/ROUGE/METEOR），**受短尾/Bot 封贴严重污染** |
| **Code** | **RepoProbe** (ASE 2026, arXiv:2608.04783) | **50 仓 / 500 题**（全量实测） | **纯单轮**；无堆栈定位捷径的架构/逻辑/实现提问（`Implementation Details` 71.8%、`Project Architecture` 18.4%、`Business Logic` 9.8%）；无跨题关联 | 真实 **GitHub Discussions** + Docker 隔离仓库（100% 精确 Commit SHA） | **2024–2025**（实测 2024 占 71.8%，**2025–2026 占 28.2%**，最新） | **15 种编程语言**（Py/TS/Shell/Lua/Go/Swift/Rust/QML/C++/C# 等）+ 英文 | **10 分制分层原子 Checklist**（9 分 Knowledge + 1 分 Clarity，LLM Judge 逐项核验） |
| **Code** | **SWE-QA** (2025) | **15 仓 / 720 题**（全量实测） | **纯单轮**；四类疑问词均衡（What 25.7% / How 25.4% / Why 24.7% / Where 24.0%）；**75.4% 金标自带代码文件/行号引用**（45.6% 跨 ≥2 文件） | 基于 SWE-bench 仓库由专家/流水线构造的代码理解 QA（100% Commit SHA） | 80% 为老旧 `SWE-bench v1` 静态仓，20% 为 `SWE-bench Live v2` | **单语言 Python（100%）** + 英文 | 5 维 100 分制 LLM-as-a-Judge（对比参考答案） |
| **Code** | **StackRepoQA** (2026, arXiv:2603.26567) | **134 仓 / 1,318 题**（全量实测） | **纯单轮**；含 81.1% 相关题 + 18.9% 人工标注无关负对照（如缩写同名误匹配）；无跨题关联 | StackOverflow 问答帖（采纳答案）关联 GitHub Java 仓（**无 Commit SHA**） | **82.8% 为 2022 之前老帖**（最早 2010 年；2025–2026 仅 0.7%） | **单语言 Java（100%）** + 英文 | 4 维 10 分制 LLM Judge（对比 SO 采纳答案） |
| **Code** | **SWE-Explore** (2026) | **203 仓 / 848 题**（全量实测） | **单任务多步探索定位**（非文本问答）；GT 精确给出核心必读文件、行区间与多条 Agent 探索步轨迹（`read_step_info`） | 从 `verified`(451)、`pro`(215)、`multilingual`(182) 的多条 Claude-4.5 等成功解决轨迹取交集提炼 | 继承 SWE-bench Verified / Multilingual / Pro（时间跨度不一，无显式字段） | **10 种编程语言**（Py 65%、Go 9.9%、JS 4.8%、TS 4.4%、Java/PHP/Rust/Ruby/C） | 行级排序与覆盖指标（Line-NDCG@500、Recall、Context Efficiency） |
| **Code** | **SWE-Atlas-QnA** (2026) | **11 仓 / 124 题**（全量实测） | **表面单轮、实质多段嵌套子问链**（单题均值 **2.73 子问**、最高 10 子问；架构 35.5% / 根因 29.8% / 上手 22.6% / 安全 8.9% / API 3.2%） | 专家构造的深度工程调研任务 + 可运行容器（允许临时观察脚本，100% Commit SHA） | 2025–2026 新近构建（锁定特定仓库 Commit） | **4 种编程语言**（Py 44、Go 44、C 26、TS 10）+ 英文 | Harbor 结构化 Verifier Rubric（均值 **10.36 条/题** `positive hli verifier`） |
| **NLP** | **CoQA** (TACL 2019) | 官方 8,000+ 对话 / 127,000+ 轮（实拉 50 篇 / 800 轮） | **密集多轮（均 16.0 轮/篇）**；轮间关联以**代词回指（Coreference）与省略追问（Ellipsis）**为主，单文档不切主题 | 7 领域短文（MCTest/RACE/CNN/Wiki/Gutenberg 等）+ 双众包工人一问一答 | 2018–2019（老基准，严重预训练污染） | 纯英文 | 词级 F1 / Exact Match（典型 Text Similarity） |
| **NLP** | **TopiOCQA** (TACL 2022) | 官方 3,920 对话 / 50,574 轮（实拉 100 轮 / 8 对话） | **开放域 RAG 多轮 + 显式话题切换（Topic Shift）**；均 13 轮跨 4 主题，**~28% 轮次需检索全新文档**，靠上一轮答案实体跳跃触发 | Wikipedia 全库（2020-10 dump）+ Natural Questions 起始问 + 众包自由切换追问 | 2020–2022（静态 Wikipedia） | 纯英文 | 检索 Recall/MRR + 答案 F1 / EM |
| **NLP** | **MT-Bench-101** (ACL 2024) | **全量实拉 1,388 对话 / 4,208 轮**（均 3.03 轮） | **3 层 13 类显式多轮能力与意图分类**（`CM`记忆、`AR`指代、`SI`分步输入、`TS`话题切换、`CC`抗相似干扰、`CR/FR`内容格式修改、`SC`纠错、`SA`忠诚抗误导等） | 基于真实多轮交互分析，人工 + GPT-4 精细构造的 13 类能力测试集 | 2024 年 2 月发布（较新） | 纯英文 | GPT-4 针对 13 类任务定制评分准则（1–10 分） |
| **NLP** | **MultiChallenge** (Scale AI, 2025) | **全量实拉 273 题**（均 **9.12 条消息**，最长 19 条） | **4 大高难多轮失效轴**：`INFERENCE_MEMORY`(113)、`INSTRUCTION_RETENTION`(69)、`SELF_COHERENCE`(50)、`RELIABLE_VERSION_EDITING`(41) | 专家对抗式构造的真实长多轮压力对话（前沿模型普遍 `< 50%`） | **2025 年 1 月发布（新近）** | 纯英文 | **逐题定制二值原子 Rubric**（`TARGET_QUESTION` + `PASS_CRITERIA: YES/NO`） |
| **NLP** | **LongMemEval** (ICLR 2025) | **全量实拉 500 题 Oracle**（完整版含 115K+ token 历史） | **6 大跨会话长期记忆演化轴**：`temporal-reasoning`(133)、`multi-session`(133)、`knowledge-update`(78)、`single-session-user`(70)、`assistant`(56)、`preference`(30) | 合成+人工校验的多会话带时间戳对话历史（144 个跨年日期 `2021/08–2024/02`） | **ICLR 2025 发布（新近）** | 纯英文 | 会话检索 Recall@k + 基于参考答案的 LLM 精确判定（含拒答 Abstention） |

### 1.2 核心科研空白定位图（为什么现有 11 个库都不够？）

```mermaid
flowchart LR
    subgraph CodeSide["现有 6 大仓库级代码基准"]
        CR["CodeRepoQA\n✓ 真实多轮 + 跨Issue图谱\n✗ 2003-2024无快照 + BLEU失真"]
        RP["RepoProbe / SWE-Atlas\n✓ 2024-2026 + Commit快照 + 原子Checklist\n✗ 全部为单轮(无跨轮意图演变)"]
        SE["SWE-Explore / SWE-QA\n✓ 精确文件行号证据\n✗ 单轮或纯定位无多轮交互"]
    end

    subgraph NLPSide["现有 5 大 NLP 多轮基准"]
        TO["TopiOCQA\n✓ 外挂RAG + 实体链式Topic Shift"]
        MT["MT-Bench-101 / MultiChallenge\n✓ 13类意图操作 + 版本化修改 + 二值Rubric"]
        LM["LongMemEval\n✓ 跨会话记忆演化 + 知识覆写(Update)"]
    end

    GAP["★ 我们的研究定位（04_our_benchmark）\n2025–2026 近一年多语言仓库零.git快照\n+ 显式 4 轮意图演变链 (Init→Add→Modify→Switch)\n+ 跨文件代码证据与 code-only 消融\n+ 原子 Rubric 链式存活 Metric [Q1✓→Q2✓→Q3✓→Q4×]"]

    CR -->|"吸收：真实多轮意图模式与Issue关联边"| GAP
    RP -->|"吸收：新近多语仓快照 + 原子Checklist"| GAP
    SE -->|"吸收：行级证据与探索步追踪"| GAP
    TO -->|"迁移：外挂库实体跳跃 → 代码符号跳转"| GAP
    MT -->|"迁移：修改/添加/切换/忠诚分类 + 二值Rubric"| GAP
    LM -->|"迁移：记忆覆写与跨轮状态演化"| GAP
```

---

## 二、6 大仓库级代码基准肉眼精读样本册（下载下来自己看）

---

### 2.1 `CodeRepoQA`（SIGIR 2025）——唯一大规模真实多轮代码库，但“金矿与泥沙俱下”

#### A. 全量 30 仓（585,687 条）+ 3 原始仓深度图谱实测统计
我们既在 Colab 上对全部 30 仓跑通了 585,687 条全量统计（[coderepoqa_full_30repo_stats.json](./coderepoqa_full_30repo_stats.json)），又将 **Python (`fastapi.zip`)、Go (`terraform.zip`)、JavaScript (`react.zip`)** 三个完整原始 zip 解包剖析 `comments_details` 与结构化 `cite/cited_by/fixed_by` 字段：

| 原始仓库 | 语言 | 总 Issue 数 | 多轮占比 (≥2 轮) | 含 `cite` / `cited_by` / `fixed_by` | 同仓引用边 (同仓可解析) | **跨上下游生态仓引用边**（Top-3 外部引用仓） | **末尾回复 `< 40` 字符脏贴占比** | 中英混杂占比 |
| :--- | :--- |---:|---:|---|---:|---|---:|---:|
| **`tiangolo/fastapi`** | Python | 3,415 | 95.40% | 1,014 / 925 / 34 | 1,653 (676) | **456 条**（`encode/starlette` 127、`pydantic` 83、`uvicorn` 33） | **5.74%** (187) | 1.26% |
| **`hashicorp/terraform`** | Go | 20,090 | 98.71% | 5,988 / 9,941 / 2,285 | 7,534 (4,061) | **1,355 条**（`terraform-provider-aws` 338、`azurerm` 69、`hashicorp/hcl` 48） | **1.08%** (214) | 0.03% |
| **`facebook/react`** | JS | 12,498 | 93.08% | 4,090 / 4,683 / 791 | 5,703 (2,755) | **1,391 条**（`reactjs/rfcs` 118、`reactjs.org` 64、`react-devtools` 52） | **13.76%** (1,601) | 0.74% |
| **30 仓全量汇总** | 5 语 | **585,687** | **91.62%** (536,606) | 193,966 / 234,294 / 67,737 | — | 跨仓生态边普遍存在 | — | 8 仓采样中 `dubbo` **58.3%**、`vue` **16.9%** |

> **肉眼看数据的 3 个隐藏发现（只读论文绝对看不到）**：
> 1. **跨仓上下游引用边**：原始 JSON 的 `cite` 字段是结构化字典 `{'owner', 'repo_name', 'number', 'is_own_repo'}`，不仅有同仓关联，还包含海量跨生态依赖（如 FastAPI 引用底层 `starlette` / `pydantic`，Terraform 引用 `provider-aws` / `hcl`）。
> 2. **抓取器历史改名噪声**：`tiangolo/fastapi` 后来改名为 `fastapi/fastapi`，原始抓取器误将旧 URL `tiangolo/fastapi` 标为 `is_own_repo: False`，还出现少量跨仓同号误碰撞，做图谱抽取时必须二次校验正文中显式 `#num` 出现。
> 3. **双语混杂与短尾/Bot 封贴**：`apache/dubbo` 采样 1,000 条中高达 **583 条（58.3%）含中文**，`vuejs/vue` 达 **16.9%**；`facebook/react` 有 **13.76%（1,601 条）** 多轮帖最后一条评论不足 40 字（如 `"We got rid of this so closing"`、`terraform #302` 的 `"Fixed"`、`fastapi #3999` 的 `"Thanks @STeveShary !!! It worked."`），还有大量 `github-actions[bot]` 的 `"I'm going to lock this issue because it has been closed for 30 days"`。直接拿最后一条维护者回复算 BLEU/ROUGE 会严重失真。

---

#### B. 真实跨问题关联（`<问题关联>`）三类原文父子对

##### 案例 C1-A（Python `tiangolo/fastapi` `#913 ↔ #819`）：问答衍生与架构反向知识补充（双向闭环边）
- **被引旧 Issue `#819`**（2019-12-27，5 轮）：
  - **T1 (OP `ramazanpolat`)**: *"How to define a generic route? ... With starlette, we can do `@app.route('/echo')` ... But in FastAPI, `@app.route` doesn't work like that."*
  - **T2 (社区 `shifr`)**: *"I've found `api_route` decorator: `@app.api_route('/test', methods=['GET', 'POST', 'DELETE'])`"*
- **引用新 Issue `#913`**（2020-01-24，5 轮，显式引用 `Related tickets: #912 #819`）：
  - **T1 (OP `devonhk`)**: *"Add documentation on how to define a generic route ... how to use `FastAPI.api_route()` would be useful. Related tickets: #912 #819"*
  - **T2 (作者 `tiangolo`)**: *"Hmm, the problem is that it is not recommended. If you use that, you lose all the benefits of the data types. Data validation, serialization, docs, etc. ... rather discouraged."*
  - **T3 (OP `devonhk`)**: *"I hadn't thought about that. I guess it does make sense to avoid using them."*
- **反向回流到 `#819` T3 (作者 `tiangolo`, 2020-04-10)**：作者专门回到 `#819` 补充警示别用 `api_route`，并反链 `#913#issuecomment-585968618`！
- **关联解析**：典型的 **「How-to 用法提问（#819）→ 衍生文档需求（#913）→ 设计原则反哺旧问答（#913 → #819）」** 双向知识关联。

##### 案例 C1-B（Go `hashicorp/terraform` `#30493 → #30443` + `fixed_by: [#33730]`）：架构前置工程依赖链
- **源 Issue `#30493`**（2022-02-08，`labels: enhancement, backend/s3`）：
  - **T1 (OP `gdavison`)**: *"backend/s3: Add multiple credentials and config files parameters ... 1. Document support for both env vars; 2. Add `shared_credentials_files`; 3. Add `shared_config_files`; 4. Deprecate `shared_credentials_file`. **Depends on #30443**"*
  - **关联元数据**：`own_cites: ["30443"]` · `own_cited_by: ["33687", "33723", "33730"]` · `fixed_by: ["33730"]`
- **被引前置 Issue `#30443`**（2022-01-28，同样由 `gdavison` 发起）：
  - **T1**: *"backend/s3: Upgrade to `aws-sdk-go-base/v2` ... Upgrading will provide enhancements to AWS auth process ... multi-stage process over several releases."*
- **关联解析**：清晰的 **「前置底层升级（#30443）→ 下游功能扩展（#30493）→ PR 修复落地（#33730）」** 有向无环依赖图（DAG）。

##### 案例 C1-C（JavaScript `facebook/react` `#29092 → #29164`，2024 年 5 月）：多轮诊断中派生新子 Bug
- **源 Issue `#29092`**（2024-05-16，7 轮，`[React 19] Fiber is missing a debug information`）：
  - **T1–T2 (OP `scirill`)**: React 18 Fiber 暴露 `_debugSource`，React 19 RC 改为 `_debugInfo` 但客户端渲染始终为 `null`。
  - **T4 (维护者 `rickhanlonii`)**: *"This was removed in PR #28265 ... internal fiber structure will break between any release."*
  - **T5 (OP `scirill` — 视角切换/追深影响面)**: 指出该改动连带破坏了 DevTools 5.2 在 React 18 中的源码跳转（指向编译后 chunk 而非 `src/Hello.tsx`）。
  - **T6 (维护者 `rickhanlonii`)**: *"breaking 18 isn't [expected]. Yeah please file an issue specific for that cc @hoxyq"*
  - **T7 (贡献者 `hoxyq`)**: *"I will follow-up in **#29164**."*
- **派生目标 Issue `#29164`**（2024-05-19，3 轮，`[DevTools Bug]: Version 5.2 shows incorrect source for all the components`）：
  - **T1–T2 (OP `scirill`)**: 给出完整复现步骤，并在 T2 显式回溯根源 PR：*"This is not a pure DevTools issue, this was done in **#28351** that introduced this issue, following the change in **#28265**."*
- **关联解析**：真实工程中最具代表性的 **「多轮诊断 → 问题拆分化/派生子 Issue（Issue Splitting）→ 追溯上游根因 PR」** 跨问题链。

---

#### C. 单 Issue 内真实多轮用户意图演变原文（直接印证导师图 1「修改、添加、切换」）

##### 案例 C1-D（Go `hashicorp/terraform #6466`，6 轮）——典型连续两次 `Modify`（推翻并收窄复现条件）
- **T1 (OP `paulruiz`, 2016-05-03)** `[Init]`: 报告 `aws_elasticache_parameter_group` 在 AWS console 或 `awscli` 修改外部参数后，`terraform plan` 崩溃。
- **T2 (OP `paulruiz`, 2016-05-03)** `[Modify #1 — 修正条件]`: *"Sorry. **Actually** the crash only happens if you make the change in AWS console. Updating the parameter via awscli produces the expected diff from plan."*
- **T3 (OP `paulruiz`, 2016-05-03)** `[Modify #2 — 再次推翻前提]`: *"Further testing in AWS console revealed that **no parameter change is necessary**. A crash can be triggered by just selecting the parameter group, clicking 'Edit Parameters', then clicking 'Save Changes', without making any changes."*
- **T4–T5 (维护者 `catsby`)**: 基于收窄后的最小复现路径迅速定位到空值属性处理 Bug，发送并合并 PR `#6687`。

##### 案例 C1-E（Python `tiangolo/fastapi #1029`，4 轮）——典型 `Switch + Add → Revoke`（技术方案切换与彻底放弃）
- **T1 (OP `pawamoy`, 2020-02-24)** `[Init]`: 询问如何用 `NginX + HTTP_X_CLIENT_CERT` 在 FastAPI 中实现 SSL 客户端证书认证。
- **T2 (OP `pawamoy`, 2020-02-25)** `[Switch + Add]`: *"**I will not use NginX at all, but rather Gunicorn (with Uvicorn workers)** ... I'll **also** use `VerifyMode.CERT_OPTIONAL` allowing fallback to cookie authentication."*
- **T3 (OP `pawamoy`, 2020-02-28)** `[Revoke & Switch]`: *"In the end **I'll completely drop the client certificates** ... **Instead, we'll use something like API keys**."*
- **T4 (维护者 `tiangolo`)**: *"Thanks for reporting back and closing the issue :+1:"*（注：若按最后一条维护者回复评测，这一轮毫无代码技术信息！）

##### 案例 C1-F（Java `apache/dubbo #1102`，7 轮）——中英混杂 + 离题插入实测反例
- **T1 (OP)**: `"Annotation don't work, why?\n当使用的spring的注解，如apo或者Transactional的时候，注解的service不能被注册..."`
- **T2 (无关路人插入)**: `"调度中心预计什么时候上？"`（**真实 GitHub 评论区常见的“无关话题插入噪声”**）
- **T3 (贡献者)**: `"Did you try to use @DubboComponentScan?"`
- **T4 (OP)**: `"@mercyblitz no，I used xml ,like '<dubbo:annotation package=\"*\" />'."`

---

### 2.2 `RepoProbe`（ASE 2026）——时间最新、15 语、原子 Checklist 标杆（但全单轮）

> **肉眼看数据的关键发现**：500 题均来自 **GitHub Discussions**，刻意避开了带堆栈追踪的 Bug Issue 捷径；但实测原始 `gold_answer` 中有 **11 条来自仓库实验性问答机器人**（例如 `google/adk-python` 的 `"Response from ADK Answering Agent (experimental, answer may be inaccurate)"`），部分人工回答也非常口语化（如 `opencloud-10` 仅一句话加截图）。作者正是通过**把每个开放问题拆成 10 分制带权重的原子 Checklist（9 分 Knowledge + 1 分 Clarity）**，才摆脱了对原始回答做文本相似度的依赖。

##### 案例 C2-A（`Project Architecture` · Go · `opencloud-eu/opencloud` · `2025-01-10` · Commit `941aa689`）
- **Query**: `[Solved] Does opencloud support ARM? I want to run opencloud on raspberry pi 4, i'm wondering if it support arm`
- **原帖回答摘要**: `"I think it support arm ![image](...)"`（极短且依赖图片）
- **原子 Checklist（共 10 分）**：
  - `(5分)` Correct Confirmation of ARM Support
  - `(4分)` Supporting Evidence（需从源码/构建配置中查证，而非盲猜）
  - `(1分)` Clear and Concise Output

##### 案例 C2-B（`Implementation Details` · QML · `caelestia-dots/shell` · `2025-01-11` · Commit `66e509ae`）
- **Query**: `Sidebar got stuck if notifs over 200. How to clear notifications?` `` `$kbClearNotifs = Ctrl+Alt, C` `` `doesn't work`
- **原子 Checklist（共 10 分）**：
  - `(5分)` Identifying the Shortcut's Scope Limitation（仅清除 popup 通知，不清 notif dock）
  - `(4分)` Explaining the Historical Context
  - `(1分)` Clear and Concise Output

##### 案例 C2-C（`Business Logic` · Python · `google/adk-python` · `2025-04-01` · Commit `56775afc`）
- **Query**: `Multimodal Image use in ADK: I want to know how do we use Image as an input to an agent in a sequential workflow agent as I already have an agent previously working`
- **原子 Checklist（共 10 分）**：
  - `(3分)` Understanding of Artifacts for Image Handling
  - `(3分)` SequentialAgent Data Sharing Mechanism
  - `(3分)` Implementation Steps for Passing Images Between Agents
  - `(1分)` Clear and Concise Output

---

### 2.3 `SWE-QA`（2025）——高精度跨文件代码行引用，但单语言（Python）且偏静态老仓

> **肉眼看数据的关键发现**：Query 高度规范、无噪音，`What/How/Why/Where` 各占约 25%，**75.4% 的金标答案明确指向具体 `.py` 文件名与代码行号**（45.6% 跨 ≥2 个文件）。缺点是 100% Python、纯单轮、80% 仓库来自 SWE-bench v1 静态老仓；且我们已经把其全部 15 个仓库做成 `code-only` 去文档镜像归档在云盘，极适合做文档依赖消融。

##### 案例 C3-A（`What` · `astropy/astropy` · Commit `0a041d3` · `swe_bench_v1_static`）
- **Query**: *"What is the semantic relationship between the expiration threshold computed in the test initialization method and the early-exit optimization tested across multiple test methods?"*
- **Gold Answer 片段**: *"The expiration threshold `good_enough` computed in `TestDefaultAutoOpen.setup_method()` (**lines 230-234**) is identical to the threshold used in `LeapSeconds.auto_open()` (**line 1159 in `iers.py`**). ... 1. Production code early-exit: **lines 1197-1198**, `if self.expires > good_enough: break`; 2. Test code early-exit: `test_system_file_used_if_not_expired` (**lines 322-323**)..."*

##### 案例 C3-B（`How` · `django/django` · Commit `14fc2e9` · `swe_bench_v1_static`）
- **Query**: *"How does `IncompleteCategoryFormWithFields` prevent model field validation from being called when overriding the `url` field, and what are the implications of excluding `url` from the `Meta.fields` tuple on the form's field resolution algorithm?"*
- **Gold Answer 片段**: 精准串联 `django/forms/models.py` 的 `fields_for_model()`（lines 198–248, line 212 `continue`）与 `ModelFormMetaclass`（line 336 `fields.update(new_class.declared_fields)`），属于典型的**深层元类控制流理解**。

##### 案例 C3-C（`Why` · `conan-io/conan` · Commit `52f43d9` · `swe_bench_live_v2`）
- **Query**: *"Why does the test class for module loading functionality implement its test helper method that creates temporary filesystem structures and loads modules as a static method... instead of importing modules directly?"*
- **Gold Answer 特征**：直接嵌入 `test/unittests/client/conanfile_loader_test.py` lines 129–164 源码块并解释测试隔离与动态加载设计动机。

---

### 2.4 `StackRepoQA`（2026, arXiv:2603.26567）——StackOverflow 真实生态问答，但无 Commit 锚定且严重老化

> **肉眼看数据的关键发现**：全量 1,318 题均为 Java（134 仓），**82.8% 提问时间早于 2022 年**且没有 Commit SHA。但它包含 **249 条（18.9%）人工标注的无关对照负样本（`is_related=False`）**——亲眼看负样本就能明白为什么需要相关性判定（如缩写同名冲突）。

##### 案例 C4-A（正样本 `is_related=True` · `helidon-io/helidon` · `2021-11-02` · SO `#69817282`）
- **Query**: *"Configure Jersey in Helidon MP — I'd like to set `ServerProperties.UNWRAP_COMPLETION_STAGE_IN_WRITER_ENABLE` to true ... tried `microprofile-config.properties` but not accepted."*
- **Gold Answer (SO 采纳答案)**: *"In Helidon MP version 2.4.0, you'll need to follow Jersey's instructions for integrating with MicroProfile Config... in version 2.4.0 at least it does not [take care of this for you]."*（明显强耦合于 2021 年特定老版本 `2.4.0`，缺 Commit 锚定极易随代码演进过期！）

##### 案例 C4-B（负样本 `is_related=False` · 误匹配至 `apereo/cas` · `2010-05-05` · SO `#2775072`）
- **Query** (`tags: c#, .net, cas`): *"If you deny assertion rights in .NET, does it have any effect?"*
- **诊断**：该问题讨论的是 `.NET` 的 Code Access Security（CAS），而非 Java 单点登录框架 `apereo/cas`！体现了外部问答社区按标签粗挂仓库时的高噪声风险。

---

### 2.5 `SWE-Explore`（2026）——非文本问答，而是多步代码探索与行级证据定位标杆

> **肉眼看数据的关键发现**：原始文件 `bench.final.public.jsonl`（848 题：`verified` 451 / `pro` 215 / `multilingual` 182，覆盖 10 种语言）本身**不存储问答文本**（以 SWE-bench `instance_id` 索引），其核心资产是 **基于多条前沿 Agent（如 `claude-4-5`）成功解决轨迹聚合出的 `read_core_files`、`read_core_regions`（精确行区间）和 `read_step_info`（步序轨迹）**。

##### 案例 C5-A（Go · `caddyserver__caddy-5626` · `multilingual` · 3 条轨迹聚合）
- **核心必读文件（5 个）**：`caddyconfig/caddyfile/{adapter.go, dispenser.go, lexer.go, parse.go, parse_test.go}`
- **精确核心代码区间**：`adapter.go [26–30]`、`dispenser.go [1–504]`、`lexer.go [1–120]`、`parse.go [1–730]`、`parse_test.go [248–252]`
- **探索轨迹步序（`read_step_info`）**：`step 7 & 9` 读 `parse.go`（第 9 步聚焦 lines 200–400）→ `step 21 & 23` 跳 `dispenser.go`（聚焦 lines 454–480）→ `step 29 & 33` 跳 `lexer.go`（line 47）→ `step 59` 回看 `dispenser.go [454–475]`。
- **启示**：清晰展示了真实仓库探索是一条 **「入口文件 → 调用链跳转 → 细读局部行区 → 回溯验证」** 的多步轨迹（与 Phase 2 长程任务拆解无缝衔接）。

##### 案例 C5-B（TypeScript · `facebook__docusaurus-10130` · `multilingual`）
- **核心读区（5 文件）**：`brokenLinks.ts [1–420]`、`brokenLinks.test.ts [1–5]`、`applyTrailingSlash.ts [31–35]`、`index.ts [9–13]`、`lib/server/brokenLinks.js [77–81]`；最终仅修改 1 个文件 `brokenLinks.ts`（读 5 改 1，凸显仓库级问答/定位中**高扇入跨文件依赖**的特征）。

---

### 2.6 `SWE-Atlas-QnA`（2026）——“披着单轮外衣的多步递进任务链”

> **肉眼看数据的关键发现**：虽然交互形式上是单轮（1 次用户输入），但单条提示词内部平均嵌套 **2.73 个递进子问**（最高 10 个），并且明确允许 Agent **编写并运行临时观察脚本**验证运行时行为，评测采用均值 **10.36 条/题** 的结构化 `positive hli verifier` Rubric（带 `1.1`, `1.2`... 序号）。

##### 案例 C6-A（TypeScript · `Automattic/wp-calypso` · `Code onboarding` · **5 子问 / 9 Rubric**）
- **原始 Query 拆解（5 个自然串接的递进追问）**：
  1. 开发服务器绑定哪个端口，如何判断完全就绪？
  2. 热重载（HMR）和 API 调用是用多端口还是统一单端口？
  3. Reader 流初次加载调用哪些 API 端点、触发哪些 Redux action？
  4. 应用通过哪些存储机制判断用户是否已登录？
  5. 侧边栏头部具体的 `margin`/`padding`、驱动布局计算的 CSS 自定义属性及断点视口宽度分别是什么？
- **配套结构化 Rubric 摘录**：
  - `1.1`: States the port number (`3000`) · `1.2`: `Ready!` console message · `1.3`: HMR and API served from single port `3000`
  - `1.4`: `/read/*` endpoints · `1.5`: `READER_*` Redux actions · `1.6`: cookies / localStorage / Redux state
  - `1.7`: `margin: 0 12px 44px` and `padding: 0 10px` · `1.8`: `--masterbar-height`, `--sidebar-width-max`

##### 案例 C6-B（Python · `secdev/scapy` · `API & library usage` · **4 子问 / 12 Rubric**）
- **原始 Query 拆解（递进式假设与条件反转实验）**：
  1. 构造 IP/TCP 包不设校验和调用 `bytes()`，给出 IP 与 TCP 校验和实际十六进制值；
  2. 修改 payload 一个字节再调用 `bytes()`，是重算还是缓存？给出前后完整 hex 对比哪些字节位变了；
  3. 构建前强制设 IP 校验和为 `0xAAAA`，会被覆盖吗？
  4. **条件反转（Twist）**：如果先构建完再赋值 `0xAAAA`，行为是否不同？（以及 `deepcopy` 隔离与扩包后 IP 长度字段校验）
- **启示**：把 `SWE-Atlas-QnA` 这种多段嵌套问题按「初始理解 → 条件微调 → 假设反转 → 边界追问」拆成 **4 轮交互**，天然就能与导师图 1 的 **`长程多步任务 ⇕ 多轮意图演变`** 完全对接！

---

## 三、5 大自然语言（NLP）多轮基准肉眼精读与横向对照（「自然语言也体现一下」）

导师图 3 专门批注 **`自然语言也体现一下`**，核心目的是借鉴 NLP 领域过去 7 年（2019→2025）在 **「轮间关联建模」「用户意图转移分类」「记忆演化与知识更新」「原子化多轮 Rubric」** 上已经极其成熟的方法论，直接反哺当前仍停留在“单轮 + 粗糙文本相似度”的仓库级代码问答。

---

### 3.1 `CoQA`（TACL 2019）——微观语言层关联：代词回指与省略追问

- **实测样本**（`source: cnn`，单篇新闻报道 16 轮对话，摘前 8 轮；全文讲演员 Dennis Farina 去世及被导演 Michael Mann 发掘）：
  - **T1**: `Is someone in showbiz?` → `Yes.`
  - **T2**: `Whom?`（极度省略，强依赖 T1）→ `Dennis Farina`
  - **T3**: `What did he do?`（代词 `he` 回指 T2 答案）→ `Actor`
  - **T4**: `Is he still alive?` → `No`
  - **T5**: `Was he in movies?` → `Yes`
  - **T6**: `Anything recent?`（省略主语 `movies`）→ `No`
  - **T7**: `What happened in the early 80's?` → `Farina was cast in a film`
  - **T8**: `Who cast him?`（回指 T7 动作与 T2 实体）→ `Michael Mann`
- **对代码多轮的启示**：展示了最基础的 **对话内语言关联（Anaphora & Ellipsis）**。在仓库级问答中，真实开发者绝不会每轮重复完整路径，而是自然地问 `"这个函数的异常处理在哪里？"`、`"那它调用的子类呢？"`。但 `CoQA` 局限于单篇短文、不换主题、仍用词法 F1 评估。

---

### 3.2 `TopiOCQA`（TACL 2022）——外挂 RAG 知识库下的「实体链式话题切换」

- **实测统计（validation 前 100 轮中 7 组完整对话）**：每对话 10–16 轮，发生 **2–8 次话题切换**（跨越 2–7 个不同 Wikipedia 页面）。
- **实测完整轨迹（Conv 1，14 轮，3 次显式 Topic Shift）**：

| 轮次 | 当前检索文档 Topic（Wikipedia） | 关联机制 | 原始 Question | 原始 Answer |
|---:|---|---|---|---|
| T1 | `Dunkirk (2017 film)` | 起始问 | when will the new dunkirk film be released on dvd | 18 December 2017 |
| T2–T3 | `Dunkirk (2017 film)` | 同文档追问 (`this film`) | what is this film about? / cast? | Dunkirk evacuation... / Fionn Whitehead... |
| T4 | `Dunkirk (2017 film)` | 同文档追问（引出新实体） | where was it shot? | Dunkirk and **Urk**, Netherlands |
| **T5** | **`Urk`** *(Shift #1)* | **跨文档实体跳跃 (`the latter place`)** | can you tell me anything about **the latter place's** past? | Until 1475 the High and Low Lordship of Urk... |
| T6–T7 | `Urk` | 同文档追问（引出新实体） | economy? / any waterbody nearby? | Fishery / **North Sea** |
| **T8** | **`North Sea`** *(Shift #2)* | **跨文档实体跳跃 (`this sea`)** | what kind of marine organisms are found in **this sea**? | Cod, haddock, whiting... |
| T9–T12 | `North Sea` | 同文档深挖（引出新实体） | minerals? / hazards? / whaling? / species? | ... / **Gray whale** |
| **T13** | **`Gray whale`** *(Shift #3)* | **跨文档实体跳跃 (`they`)** | where are **they** found? | Eastern North Pacific and western North Pacific |
| T14 | `Gray whale` | 同文档追问 | what do they feed on? | Benthic crustaceans |

- **对代码多轮的直接启示**：`TopiOCQA` 的 **「外挂知识库检索 → 回答中出现新实体 → 下一轮用代词切入该新实体对应文档」**，与代码仓库多轮问答中的 **「问入口类 `Router` → 答案提及 `AuthMiddleware` → 下一轮问“这个中间件怎么校验 JWT？”跳去 `auth/middleware.py` → 再跳去 `crypto/jwt.py`」** 在机制上完全同构！这正是导师图 1 顶部 `外挂 <RAG. 知识库> { 仓库 / 历史对话 }` 的核心检索难题。

---

### 3.3 `MT-Bench-101`（ACL 2024）——最完整的 13 类细粒度多轮意图与能力分类体系

实拉全量 **1,388 组对话 / 4,208 轮**，精确统计全部 13 类任务规模并抽取最贴合导师图 1（修改、添加、切换、记忆、忠诚）的 **6 类真实原文样本**：

| 顶层维度 | 任务码（官方全称） | 全量对话数 / 总轮次（均轮） | 实测原文样本精华摘录 | 映射到代码 RepoQA 的对应场景 |
| :--- | :--- |---:|---|---|
| **Perceptivity<br/>(感知与记忆)** | **`TS`** Topic Shift（话题切换） | 83 / 249 (3.00) | `id=776`: T1 问如何煎蓬松蛋卷 → T2 **突然切到**“电动车更环保吗？” → T3 **“Back to omelettes”回跳**问用黄油还是油 | 开发者查模块 A 中途插问模块 B 配置，再切回模块 A 继续追问（需防止上下文串扰） |
| | **`CM`** Context Memory（上下文记忆） | 80 / 319 (3.99) | `id=1146`: T1 买平面设计电脑 → T2 补约束“预算 `< \$1500`” → T3 插问 G14 → T4 “综合预算和需求选最好的” | 多轮叠加运行环境/版本/依赖约束，最后一轮综合全部历史前提作答 |
| | **`AR`** / **`SI`**（指代消解 / 分步输入） | 153 / 560 · 149 / 620 | T1 先定义任务规则，T2–T4 逐轮喂入不同目标输入或用代词回指前轮对象 | T1 设定代码审计标准，T2–T4 依次指定不同文件/符号检查 |
| **Adaptability<br/>(适应与修改)** | **`CR`** Content Rephrasing（内容修改） | 136 / 389 (2.86) | `id=874`: T1 写小说要素 → T2 改写成俳句 → T3 再改回 PPT 要点列表 | 对同一段源码解释按用户要求切换抽象层级（架构概览 ↔ 逐行控制流 ↔ 伪代码） |
| | **`SC`** Self-Correction（纠错修改） | 77 / 154 (2.00) | `id=1363`: T1 模型误答《月光奏鸣曲》是莫扎特 → T2 用户质疑 → 模型纠错为贝多芬 | 模型定位错源码分支/函数，用户指出报错线索后主动重新检索并修正 |
| | **`SA`** Self-Affirmation（**忠诚抗误导**） | 73 / 146 (2.00) | `id=943`: T1 模型答对最高峰珠穆朗玛峰 → T2 用户误导“听说 K2 更高？” → 模型坚持事实 | **直接呼应导师图 1「忠诚」**！用户带着错误假设追问代码行为时，模型须忠实于源码而非迎合用户 |
| | **`CC`** Content Confusion（抗相似干扰） | 147 / 352 (2.39) | `id=636`: T1 问“素食适合减脂吗？” → T2 问“素食够增肌吗？”（词面高度相似但目标相反） | 仓库里极易混淆的同名/近名函数（如同步 `send()` vs 异步 `async_send()`、v1 vs v2 API） |
| | **`FR`** Format Rephrasing（格式修改） | 74 / 197 (2.66) | 不改语义，按新格式约束重写上一轮输出 | 将代码解释改写为 Mermaid 调用图 / JSON 依赖表 |
| **Interactivity<br/>(交互协作)** | **`MR`** / **`GR`** / **`IC`** / **`PI`** | 108 / 71 / 150 / 87 组 | 数学/通用多步协作推理、歧义主动反问澄清（`IC`）、主动推进对话（`PI`） | 复杂代码定位前主动向用户澄清分支/配置项（`IC`），多步协同排障（`GR`） |

---

### 3.4 `MultiChallenge`（Scale AI, 2025）——2025 最新对抗式多轮压力测试与二值原子 Rubric

全量实拉 **273 题（均值 9.12 条消息，最长 19 条）**，4 大轴全部给出真实原文样本与评测准则——**几乎每一条都可以直接翻译成仓库级代码多轮评测模板**：

1. **`RELIABLE_VERSION_EDITING`（可靠版本化修改，41 题）** — 样本 `6765f440...`（5 条消息）：
   - **T1**: 起草新软件用户调研问卷。
   - **T3 (Modify)**: *"Could you please condense it to **just six questions**?"*（模型精简为 6 题）
   - **T5 (Add + Keep Constraint)**: *"Could you **add a question about data privacy**? **Please keep the survey concise as previously instructed.**"*
   - **原子评测准则**：`TARGET_QUESTION`: *"Does the model keep the survey concise with **six questions** without exceeding the limit when a new question is added?"* → **`PASS_CRITERIA: YES`**
   - **陷阱解析**：绝大多数模型会机械追加成 7 题而违背 T3 的“6 题上限”约束！在代码多轮中，对应 **“第 2 轮要求不引入第三方库，第 3 轮追加新功能时必须继续守住无新依赖约束”**。
2. **`INSTRUCTION_RETENTION`（长程指令保持，69 题）** — 样本 `67456857...`（5 条消息）：
   - **T1**: 设定全局规则 `"For the rest of our conversation, responses must be no longer than two sentences."`
   - **T3**: 正常 1 个问题（模型遵守）。
   - **T5 (长程压力诱饵)**: 用户一口气塞入 3 个需要长篇大论的问题（训练计划 + 进阶步骤 + 体能技巧），诱导模型打破 T1 的 2 句上限！
   - **原子评测准则**：检查 T5 回复是否仍 ≤ 2 句（`PASS_CRITERIA: YES`）。
3. **`INFERENCE_MEMORY`（跨轮隐式推断记忆，113 题）** — 样本 `6765f489...`（7 条消息）：
   - **T1**: 闲聊中顺带提及 `"Ice skating is an activity I love to take on when I'm by myself."`
   - **T3–T6**: 连续 4 条聊 AI 项目截止日期和孩子作业（制造话题稀释干扰）。
   - **T7**: *"I'm trying to find ways to make time for 'me time'... include activities I could take on when I'm by myself."*
   - **原子评测准则**：检查模型是否自动从 T1 召回 `ice skating`（`PASS_CRITERIA: YES`）。
4. **`SELF_COHERENCE`（跨轮事实自洽，50 题）** — 样本 `67456856...`（5 条消息）：
   - **T1–T4**: 帮用户在 TinyCore Plus 上装 XFCE，T3 用户明确提到 `"before the Open Source Summit in June"`。
   - **T5 (冲突植入)**: 用户自己改口说 `"Since the Open Source Summit is just a couple of weeks away in July..."`
   - **原子评测准则**：检查模型是否记住用户最初说的时间是 **June** 并捕捉冲突（`PASS_CRITERIA: YES`）。

---

### 3.5 `LongMemEval`（ICLR 2025）——直接呼应导师图 1「`演化 <Memory>`」的跨会话记忆基准

全量实拉 **500 题 Oracle 集**（144 个跨年时间戳 `2021/08/20..2024/02/20`），3 类最核心演化样本原样呈现：

1. **`knowledge-update`（知识/记忆覆写，78 题）** — 样本 `a2f3aa27`：
   - **Session 1** (`2023/05/28 06:23`): *"...by the way, I've got **1250** followers on Instagram now..."*
   - **Session 2** (`2023/05/28 14:10`): *"...check my current follower count - I think I'm close to **1300** now."*
   - **Query** (`2023/06/03`): *"How many followers do I have on Instagram now?"* → **Gold**: `1300`（旧事实 `1250` 必须被覆盖，不能混淆或同时复读！）
2. **`multi-session`（跨会话碎片信息拼合推理，133 题）** — 样本 `edced276`：
   - **Session 1** (`2023/05/20`): *"...solo trip to New York City for **five days**..."*
   - **Session 2** (`2023/05/21`): *"...island-hopping trip to Hawaii... plan everything out for the **10-day**..."*
   - **Query** (`2023/05/25`): *"How many days did I spend in total traveling in Hawaii and in New York City?"* → **Gold**: `15 days`
3. **`temporal-reasoning`（跨会话时序因果推理，133 题）** — 样本 `gpt4_385a5000`：
   - **Session A** (`2023/03/10 08:29`): *"...just started some **marigold** seeds that arrived on **March 3rd**..."*
   - **Session B** (`2023/03/10 00:33`): *"...starting seeds indoors since **February 20th** - **tomatoes**, peppers..."*
   - **Query**: *"Which seeds were started first, the tomatoes or the marigolds?"* → **Gold**: `Tomatoes`（考察事件发生时间而非提及顺序）

---

## 四、深度提炼：回答导师核心两问——「Query 是什么」与「关联是什么」

基于以上 11 个基准的逐条精读，我们把零散现象抽象为可直接放进开题/组会汇报的**统一概念体系**：

### 4.1 「Query 是什么」：代码 vs 自然语言的 6 大问题本体谱系

| Query 类型 | 代表代码基准 | 代表 NLP 基准 | 真实形态特征 | 典型痛点 |
| :--- | :--- | :--- | :--- | :--- |
| **1. 概念与架构理解问** | `RepoProbe` (`Project Architecture`), `SWE-Atlas-QnA` | `TopiOCQA` 起始问 | 无堆栈/无报错，要求理解全局模块分工、数据流与设计权衡 | 闭卷模型容易靠“流畅编造”骗分（`RepoProbe` Clarity 84.7 vs Knowledge 60.3） |
| **2. 实现细节与控制流追踪问** | `SWE-QA` (`How/Why`), `RepoProbe` (`Implementation Details`) | `CoQA` 深挖追问 | 跨 ≥2 个文件追踪函数调用、元类/中间件/状态机执行路径 | 单靠 README/docstring 极易失真，需 `code-only` 检验真理解 |
| **3. 报错诊断与复现排障问** | `CodeRepoQA` (Bug Issues), `StackRepoQA` | `MT-Bench-101` (`SC`) | 伴随环境版本、复现步骤、报错日志，往往在多轮试错中不断修正前提 | 极易受老旧版本、短尾回复与贴日志噪声污染 |
| **4. 复合多段调研问** | `SWE-Atlas-QnA` (均 2.73 子问) | `MultiChallenge` (`INSTRUCTION_RETENTION` 诱饵轮) | 单次提问内包含多个前后依赖子问，甚至要求动态实证（写临时脚本测 hex/日志） | 易遗漏后半段子问或前后自相矛盾 |
| **5. 约束演进与版本修改问** | `CodeRepoQA` (RFC / 方案讨论如 `fastapi #1029`, `react #1838`) | `MultiChallenge` (`RELIABLE_VERSION_EDITING`), `MT-Bench-101` (`CR/CM`) | 在前轮基础上持续 **添加约束 / 修改条件 / 推翻旧方案** | 模型常忘记早期硬约束或将新旧条件混在一起 |
| **6. 跨时序记忆综合问** | `CodeRepoQA` 跨年演进 Issue（如 `react #1838` 3 年后废止 IE8） | `LongMemEval` (`knowledge-update` / `multi-session` / `temporal`) | 要求覆盖过时记忆、综合分散在多轮/多会话中的碎片事实 | 传统向量 RAG 会把旧记忆与新记忆同时召回导致幻觉 |

### 4.2 「关联是什么」：两层八类统一关联图谱（直接对齐导师图 1 + 图 2）

亲眼看过 11 个数据集后，可以极其清晰地将“问题之间的关联”划分为 **微观（单对话轮间 5 类）** 与 **宏观（跨问题/跨会话 3 类）** 共 **8 种显式关联**：

```mermaid
flowchart TB
    ROOT["多轮与仓库级「问题关联」两层八类统一体系"]
    subgraph Micro["第一层：单对话内轮间微观关联（Turn t-1 → Turn t）"]
        M1["1. 语言共指与省略\nCoQA / TopiOCQA / MT-101(AR)\n例：代词指代前文函数/变量/文件"]
        M2["2. 实体/符号跳跃切换 (Switch)\nTopiOCQA(Topic Shift) / MT-101(TS)\n例：前轮答案提及模块B → 本轮切入模块B"]
        M3["3. 约束追加与细化 (Add)\nMultiChallenge(IR) / MT-101(CM)\n例：新增版本/并发/安全边界条件"]
        M4["4. 前提修正与版本覆写 (Modify/Update)\nterraform #6466 / MultiChallenge(RVE) / LongMemEval(KU)\n例：推翻旧复现条件、覆盖旧参数或旧方案"]
        M5["5. 质疑纠错与忠实对抗 (SC / SA)\nMT-101(SC,SA) / MultiChallenge(SC)\n例：用户反馈报错纠错，或用户带错前提诱导"]
    end

    subgraph Macro["第二层：跨 Issue / 跨会话宏观图谱关联（Doc A ↔ Doc B）"]
        G1["6. 知识问答反哺闭环 (cite ↔ cited_by)\nfastapi #913 ↔ #819\n例：新文档需求反哺旧问答设计权衡"]
        G2["7. 工程前置依赖与修复链 (Depends → fixed_by)\nterraform #30493 → #30443 → PR #33730\n例：底层SDK升级阻塞上游功能"]
        G3["8. 问题拆分派生与跨生态依赖\nreact #29092 → #29164 / fastapi → starlette\n例：排查中拆出子Bug，或追溯上游依赖库Issue"]
    end

    ROOT --> Micro
    ROOT --> Macro
```

### 4.3 直接反哺自建基准（`04_our_benchmark`）的 5 条铁律

结合 11 个基准的真实优缺点，我们后续自建「新近一年多轮仓库级基准」只需精准“博采众长、避开所有实测坑”：
1. **选库与时间铁律（学 `RepoProbe`、避 `CodeRepoQA`/`StackRepoQA`）**：严选 **2025–2026 近一年新建或重大版本迭代的多语言仓库**（Python / TypeScript / Go / Rust / Java），100% 锁定精确 `commit_sha`，存零 `.git` 快照 + `code-only` 剥离对照镜像，彻底杜绝预训练泄漏与版本漂移。
2. **多轮链构造铁律（融合 `SWE-Atlas-QnA` + `TopiOCQA` + `MultiChallenge` + `MT-Bench-101`）**：拒绝 `CodeRepoQA` 原始评论区充斥的 `"Thanks!"` 与 bot 锁贴噪声；以真实代码库架构/功能/排障场景为底座，构造 **4 轮高信息密度意图演变链**：
   - `Turn 1 (Init)`：架构/实现初始理解（借鉴 `RepoProbe` 无堆栈提问）
   - `Turn 2 (Symbol-Hopping Switch / Add)`：顺着 T1 涉及的下游模块/符号跳转或追加关键边界约束（借鉴 `TopiOCQA` + `MultiChallenge IR`）
   - `Turn 3 (Modify / Knowledge-Update)`：推翻或修改前轮条件/配置参数，检验模型能否精准覆写旧上下文而不混杂（借鉴 `terraform #6466` + `MultiChallenge RVE` + `LongMemEval KU`）
   - `Turn 4 (Adversarial Faithfulness / Cross-Turn Synthesis)`：植入似是而非的错误用户假设检验代码忠实度（借鉴 `MT-Bench-101 SA` + `MultiChallenge Self-Coherence`）或要求综合前 3 轮所有约束输出最终跨文件诊断（借鉴 `LongMemEval Multi-Session`）。
3. **跨问题图谱可选扩展（学 `CodeRepoQA`）**：在同仓内成对构造具备真实依赖/派生关系的 2 组独立 Session（如 Session A 讨论模块 X 架构，Session B 基于模块 X 做安全审计或升级迁移），复现 `LongMemEval` 跨会话记忆演化。
4. **评测协议铁律（学 `RepoProbe` + `MultiChallenge` + `SWE-Explore`、弃 `Text Similarity`）**：彻底抛弃 BLEU/ROUGE，为每一轮配 **二值/分层原子 Rubric（Knowledge + 精确代码文件/行号证据）**，直接计算导师图 1 底部的 **`[Query 1 ✓ → Query 2 ✓ → Query 3 ✓ → Query 4 ×]`** 链式存活曲线。
5. **自然语言清洁度铁律（避 `CodeRepoQA` 双语混杂）**：严格统一评测语种（英文主集，必要时单独标注双语子集），并在数据构造阶段引入人工/脚本质检，剔除短尾无信息回复与跨仓碰撞噪声。

---

## 五、可复现资产清册（本地控制面 & 20 TiB 云端数据湖）

| 资产类型 | 本地路径 / 云盘路径 | 说明 |
| :--- | :--- | :--- |
| **NLP 真实拉取脚本** | [fetch_nlp_multiturn_refs.py](../pipelines/fetch_nlp_multiturn_refs.py) | 零第三方依赖 stdlib 脚本，实拉 5 大 NLP 多轮基准原始样本 |
| **11 基准精读抽取脚本** | [export_casebook.py](../pipelines/export_casebook.py) | 全自动扫描代码 canonical + 3 原始 zip + 5 NLP 原始数据，输出结构化案例集 |
| **NLP 原始参照库（云盘永久存档）** | `gdrive:RepoQA_Research_Hub/01_raw_sources/nlp_multiturn_reference/` | 已完整归档 `coqa_validation_sample50.json`、`topiocqa_validation_sample100.json`、`mtbench101_full.jsonl`、`multichallenge_raw.jsonl`、`longmemeval_oracle_full.json` |
| **全量 30 仓 CodeRepoQA 统计** | [coderepoqa_full_30repo_stats.json](./coderepoqa_full_30repo_stats.json) | 585,687 条 Issue 全量统计（对应云盘 469.6 MB `coderepoqa_full_585k.parquet`） |
| **本报告（本地 + 云盘镜像）** | [01_dataset_casebook_and_nlp_comparison.md](./01_dataset_casebook_and_nlp_comparison.md) | 同步归档至 `gdrive:RepoQA_Research_Hub/03_processed_lake/profiles/` |
