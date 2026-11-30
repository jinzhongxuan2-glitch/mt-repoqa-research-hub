# Phase 2 交付报告：仓库级与通用长程任务（Long-Horizon Tasks）深度拆解及多轮同构映射

> **任务对齐**：导师手写笔记图 3 ②「`长程任务 拆出来看`（同属 `{ 那 4 个东西` 与 `自然语言也体现一下`）」+ 图 1 核心桥梁「`Query <用户意图（修改、添加、切换）> => 问题之间的关系` **`⇕`** `长程任务 (long-horizon) => 复杂任务 => 多步任务组合`」  
> **实测范围**：**5 大仓库级代码长程基准**（`SWE-Atlas v1.1 QnA` 124 题、`SWE-Explore-Bench` 848 题、`SWE-bench_Pro V2` 642 题含 51 HARD、`FeatureBench` 200 题、`LoLBench` 100 题）+ **2 大通用/NLP 长程多步交互基准**（`BFCL v4 Multi-Turn` 800 题、`τ-bench` 165 题）= **7 大基准、2,879 条真实长程任务全量实算**（由 [fetch_long_horizon_agent_refs.py](../pipelines/fetch_long_horizon_agent_refs.py) 与 [decompose_long_horizon.py](../pipelines/decompose_long_horizon.py) 跑出，原始数据包见 [long_horizon_extracts.json](./long_horizon_extracts.json)，零估算、零编造）。  
> **生成日期**：2026-11-30 · **云盘存档**：`gdrive:RepoQA_Research_Hub/`

---

## 一、全局复杂度谱系：7 大长程基准的「那 4 个东西」与定量复杂度指纹

长程任务并非铁板一块，实测数据揭示出一条清晰的 **「深度问答 → 多步探索 → 工业 Bug/特性修复 → 端到端特性生成 → 编译器/系统级重构」** 梯度谱，并与通用多步工具/对话 Agent 基准形成完美镜像：

### 1.1 五大代码长程基准全量实测复杂度总表

| 基准（版本/时间） | 任务定位与图 1 对应 | 规模 / 仓库 / 语言 | 跨文件规模<br/>（中位 / 均 / P90 / Max） | 代码改动或探索深度实测 | 内部子需求 / 验收点规模 | 评测媒介与数据源 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`SWE-Atlas v1.1 (QnA)`**<br/>(`arXiv:2605.08366`, 2026-11) | **QA 类长程**<br/>（另有 `rf` 70 重构 + `tw` 90 测试 = 284 题） | 124 题 / 11 仓 / **4 语**（Py, Go, C, TS） | 只读不改代码（允许写临时观察脚本并清理） | 指令均长 **2,640 字符**（最高 4,419）；单题嵌套 **3.73 子问**（中位 3，P90 7，Max 11） | **10.36 条 Rubric/题**（中位 10，P90 14，Max 26）；全为 `must have`（1,204 正向 + **81 负向惩罚项**） | Harbor LLM Verifier（GPT-6.1 Sol 3 票多数决）；专家构造 + 消化锁定容器 |
| **`SWE-Explore-Bench`**<br/>(2026) | **探索/定位类长程**<br/>（对应图 2 `Retrieval`） | 848 题 / 203 仓 / **10 语**（Py 65%, Go 9.9%, JS 4.8%, TS 4.4% 等） | 核心必读 **4.31 文件**（中位 4，P90 8）vs 实际修改 **1.40 文件**（中位 1）→ **读改漏斗比 3.52×** | 轨迹最大步数中位 **78 步**、均 **92.1 步**、P90 **168 步**、Max **471 步**；总读事件均 **32.95 次**，**文件重访率均 74.29%（中位 79.09%）** | 核心代码行区均 **4.71 个**（P90 9，Max 15） | Line-NDCG@500 / Recall / Context Efficiency；取 Claude-4.5 等成功轨迹交集 |
| **`SWE-bench_Pro V2`**<br/>(2026-09-22, Scale AI) | **工业级 Issue/特性类长程**<br/>（图 1 `Issue` 标杆） | **642 题**（含 **51 HARD**）/ 11 仓 / **4 语**（Go 256, Py 237, JS 145, TS 4） | 全量均 **4.87 文件**（中位 4，P90 9，Max 106）；**HARD 均 5.57 文件** | 全量均 **12.66 Hunks / 162.7 行**（中位 89）；**HARD 飙升至均 16.55 Hunks / 266.4 行（中位 239 行，近 3×！）**；196 题需新建文件 | 全量均 **8.76 条显式 `requirements`** + **1.48 接口** + **13.9 F2P 测试**；**HARD 飙升至 17.59 需求 / 3.51 接口 / 45.92 F2P 测试！** | Docker 隔离 `fail_to_pass` + `pass_to_pass`；真实工业 PR + 显式需求/接口契约 |
| **`FeatureBench`**<br/>(2026, LiberCoders) | **端到端特性生成长程**<br/>（图 1 `Generation` 标杆） | 200 题（`lv1` 166 + `lv2` 34）/ 24 仓 / **Python** | `lv1` 跨 **14.44 文件**（中位 9，P90 33，Max **76 文件**） | `lv1` 均 **30.63 Hunks**、改动 **1,514.0 行**（中位 901.5，P90 3,363，Max **8,985 行**）；指令均长 **24,897 字符** | 均 **42.05 条功能要点**（`lv2` 54.94 条）；1 个 F2P 测试套件 + 5 个 P2P 回归测试套件 | Docker 测试套件执行；真实仓 Reverse-Masking（`lv1` 留接口，`lv2` 仅给测试） |
| **`LoLBench`**<br/>(2026) | **重工业系统/编译器长程**<br/>（Compilers 48% / Data Science 29% / DistSys 17%） | 100 题 / **8 语**（Java 36, Py 25, Go 18, Rust 8, TS/C/C++/C#） | 跨 **30.36 文件**（中位 20.5，P90 62，Max **279 文件**） | 均 **158.86 Hunks**、改动 **3,451.7 行**（中位 1,510，P90 8,271，Max **31,932 行**）；指令均长 **34,301 字符**（Max 189,688） | 均 **22.34 F2P 测试**（P90 43，Max 293）+ **56.6 P2P 回归测试** | Harbor Verifier `solution.patch` 离线无网构建与测试；真实编译器/引擎 RFC |

### 1.2 两大通用/自然语言多步多轮长程基准实测总表

| 基准（版本/时间） | 交互与长程形态 | 实测全量规模 | 多轮与步数复杂度实测 | 关键长程机制特征 | 评测媒介 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`BFCL v4 Multi-Turn`**<br/>(2025–2026, UC Berkeley) | **有状态多轮多步工具链执行**（文件系统 / 交易 / 车控 / 差旅 / 社交 API） | **800 题**（4 子集 × 200：`base`、`long_context`、`miss_func`、`miss_param`） | • `base` / `long_context`: 均 **3.67 轮**（中位 4）、跨 **1.68 类 API**、金标 **5.71–6.01 步调用**（Max 35）<br/>• `miss_func` / `miss_param`: 均 **4.67 轮**（中位 5），**精准多出 1.00 轮「零调用澄清/等待恢复轮」**（`0.01 → 1.01`） | 强状态依赖（目录 `cd` / 文件移动 / 资产余额跨轮延续）+ **缺失工具/缺参主动澄清暂停** + 长上下文噪声注入 | 终态环境状态校验 + 多轮工具调用序列匹配 |
| **`τ-bench`**<br/>(2024–2025, Sierra Research) | **双控制多轮长程任务**（动态 LLM 用户模拟器 × 工具调用 Agent × 文本业务策略） | **165 题**（`retail` 115 + `airline` 50） | • `retail`: 金标 **5.06 步动作**（中位 5，P90 10，Max 14）；**90.4% (104/115) 含条件分支/回退/换退改指令**<br/>• `airline`: 金标 **3.16 步动作**（中位 2，P90 7，Max 20）；**72.0% (36/50) 含条件分支**；**14% (7/50) 为 0 动作政策拒答任务** | 复合多目标 + **环境探查结果动态触发意图回退（Fallback）** + 严格文本政策约束（不可违背业务规则） | 数据库终态哈希精确对比 + 必答数值输出匹配（`pass^k` 一致性） |

---

## 二、把长程任务一步步「拆出来看」：五大代码范式 + 两大通用范式解剖

下面按 **5 类代码长程范式 + 2 类通用 Agent 长程范式**，逐一拆解真实样本的内部步骤、状态流与失效机理。

---

### 2.1 探索类长程（`SWE-Explore-Bench`）：74.29% 文件重访率与「3.52× 读改漏斗」

全量剖析 848 条前沿 Agent（如 `claude-4-5`）成功解决仓库任务的探索轨迹，发现两个极其反直觉的实测铁证：
1. **3.52× 读改漏斗**：平均要深度读懂 **4.31 个核心文件**（P90 达 8 个）才能准确修改 **1.40 个文件**（中位仅改 1 个文件）——**仓库级长程任务 70%+ 的认知开销在于“理解与定位”，而非最后落笔写 diff**。
2. **74.29% 文件重访/回溯率（中位 79.09%，P90 高达 89.87%）**：平均轨迹长达 **92.1 步**（中位 78 步、P90 168 步、最高 471 步），发生 **32.95 次**文件读取事件，其中近四分之三都是在**反复重读已经读过的文件**！

#### 真实时间线解剖 A（Go · `caddyserver__caddy-5626` · 132 步 / 35 次读事件仅涉 4 文件）
```text
[Phase 1: 入口宽扫与分段细读]
  Step  7 → parse.go [全文]         (建立解析器主流程心智图)
  Step  9 → parse.go [200–400]      (聚焦核心分支)
  Step 12 → parse.go [340–500]      (向下滑窗)
  Step 14 → parse.go [500–620]      (继续滑窗)
[Phase 2: 跨文件调用链跳转 (Symbol-Hopping)]
  Step 21 → dispenser.go [全文]     (跳入被调用的 token 分发器)
  Step 23 → dispenser.go [454–480]  (定位关键辅助函数区间)
[Phase 3: 回溯核对 + 深入底层词法器]
  Step 25–31 → parse.go [197, 371, 433–458, 180–210]  (带着 dispenser 细节回看 parse.go 6 个精准行点!)
  Step 29–37 → lexer.go [line 47 → 全文 → 328–340]    (沿调用链再跳一层到词法层)
[Phase 4: 长程反复回看验证 (上下文衰减/遗忘信号)]
  Step 49–51 → parse.go [440–520]   (二次回看 parse.go)
  Step 59    → dispenser.go [454–475]  (回看 36 步前读过的完全相同区间!)
  Step 61    → parse.go [557–620]
  Step 63,65 → dispenser.go [454–480]  (再次连续回读同一段代码!)
```

#### 真实时间线解剖 B（Python · `pydata__xarray-4629` · 78 步 / 读 4 改 1）
- `Step 6, 8, 16` 读主逻辑 `merge.py` → `Step 36, 38, 40` 跳去读测试 `test_merge.py` 核对期望契约 → `Step 52, 54` 回读 `merge.py` → `Step 56` 同步横向核对上游调用者 `concat.py` 与 `combine.py`（防副作用破坏）→ `Step 58, 78` 再次回读 `merge.py` 完成最终修改。
- **核心启示**：真实的长程代码理解绝非一次性 RAG 检索，而是 **「入口定位 → 沿调用图多跳 → 查测试反推契约 → 横向查调用方 → 反复回溯核验」** 的循环；高达 74.3% 的重复读直接证明，**缺乏结构化 `Memory / Compression / Maintain` 是长程代码代理最核心的上下文瓶颈**。

---

### 2.2 问答类长程（`SWE-Atlas v1.1 QnA`）：打包成单轮的「多步假设验证链」

在完整解包 `SWE-Atlas.tar.gz` 后发现，`SWE-Atlas` 实际包含三条专业软件工程赛道：`qa`（124 题仓库问答）、`tw`（90 题测试编写）、`rf`（70 题行为保持重构）。仅看 124 条 `QnA` 任务，就展现出与传统单轮 QA 截然不同的**长程拆解结构**：
- 每题指令均长 **2,640 字符**，显式要求 Agent 按 5 步标准研究流程作业（探索结构 → 找代码 → **必要时编写临时脚本实证运行** → 综合证据 → 写入 `/logs/agent/answer.txt`）；
- 每题配套 **10.36 条 `must have` 核验点**（全集共 1,204 条 `positive hli verifier` + **81 条专门惩罚幻觉或错误断言的 `negative hli verifier`**）。

#### 真实案例逐步拆解（Python · `secdev/scapy` · `qa-6905333b74f22949d97ba9c3` · 5 子问 / 12 Rubric）

| 拆解子步 | 原始长提示词中的逻辑段 | 对应的底层动作类型 | 绑定的精准原子 Verifier（原题 `1.1–1.12`） |
| :--- | :--- | :--- | :--- |
| **Step 1 · 基线建立** | 构造默认 IP/TCP 包不设校验和，调用 `bytes()` 获取实际 hex | 静态读源码 + 跑基线脚本 | `1.1` IP 校验和 `0x0D0F` (bytes 10-11)；`1.2` TCP 校验和 `0x6F16` (bytes 36-37) |
| **Step 2 · 条件微调与归因** | 修改 payload 中 1 字节再调 `bytes()`：是重算还是缓存？逐字节对比变化位置 | **Modify 输入** + 差异定位 | `1.3` 解释每次重算非缓存；`1.4` 变化字节位 (36, 40)；`1.9` IP 校验和不变；`1.10` TCP 校验和变为 `0x6E16` |
| **Step 3 · 强覆写与顺序反转（Twist）** | 构建前强设 IP 校验和为 `0xAAAA` 会被覆盖吗？**反转顺序**：先构建再设 `0xAAAA` 行为是否不同？ | **假设反转实验 (Pivot)** | `1.5` 前设与后设行为一致；`1.11` `0xAAAA` 均保留在最终字节流 |
| **Step 4 · 状态隔离验证** | 构建后 `copy.deepcopy()` 并修改副本 payload，验证原包是否被污染 | **Add 新场景** + 隔离检验 | `1.6` 展示修改副本前后原包完整字节；`1.12` 从 offset 0 展示完整 hex dump |
| **Step 5 · 边界扩容一致性** | payload 增加 10 字节重建，校验 IP length 十进制值与实际总字节数是否一致 | **Add 扩容约束** + 数值校验 | `1.7` IP length = 55 decimal；`1.8` 长度字段与总字节零误差 |

> **关键洞察**：同样地，Go `foxcpp/maddy`（SMTP `DATA` 边界走私根因调研）拆解为「正常基线载荷 → 变形换行符载荷 → 单连接流水线压测 → 连续背靠背消息抖动 → 叠加前置 Proxy 拦截对照」5 个递进实证步。**这些“单轮巨型问答”本质上就是被压缩到一轮里的 4–5 轮科学实验对话链！**

---

### 2.3 工业级 Issue/特性类长程（`SWE-bench_Pro V2`）：HARD 子集为何难出 3 倍？

将 `SWE-bench_Pro V2` 全量 642 题拆成 **标准集（591 题）vs HARD 子集（51 题）** 后，复杂度跃迁一目了然：

| 复杂度指标 | 标准集 (n = 591) | HARD 子集 (n = 51) | 跃迁倍数 | 拆解含义 |
| :--- |---:|---:|---:|---|
| 显式子需求数 (`requirements` bullets) | 均 **8.00**（中位 6） | 均 **17.59**（中位 14，Max **92**） | **2.20×** | 真正卡死 Agent 的不是代码量，而是**同时满足十余条强耦合约束不顾此失彼** |
| 显式接口契约数 (`interface` specs) | 均 **1.30** | 均 **3.51**（P90 11） | **2.70×** | 跨模块新签名的参数顺序、类型、异常契约必须严丝合缝 |
| 跨文件修改数 (`patch_files`) | 均 **4.81**（中位 4） | 均 **5.57**（中位 5，P90 10） | 1.16× | 都在 4–10 个跨模块文件范围内 |
| 补丁改动行数 (`patch_churn_lines`) | 中位 **82**（均 153.8） | 中位 **239**（均 266.4，P90 553） | **2.91×** | 单文件内逻辑分支更深（Hunks 中位从 9 → 15） |
| 验收测试数 (`fail_to_pass`) | 均 **11.13**（中位 4） | 均 **45.92**（中位 6，P90 24） | **4.13×** | 任何一条边界条件遗漏都会导致整题失败 |

#### 真实工业级案例拆解 1（Go HARD · `future-architect/vuls` · 5 文件 / 27 Hunks / 242 行 / 16 F2P）
- **表面任务**：支持 Amazon Linux 2 Extra Repository 安全漏洞扫描。
- **拆出的 4 个耦合子任务 + 1 个隐蔽陷阱**：
  1. **子任务 1（规则表与时间边界）**：修改 `config/os.go` 中 `GetEOL`，同时精确覆盖 Amazon Linux 1/2/2022（2024 判未知）与 Oracle Linux 6/7/8/9（10 判未知）在参考时间 `2021-01-06 23:59:59 UTC` 下的 `StandardSupportUntil` / `ExtendedSupportUntil` 边界逻辑；
  2. **子任务 2（内部数据结构扩展）**：在 `oval/util.go` 的 `request` 结构体新增非导出字段 `repository string`，并改造 `getDefsByPackNameViaHTTP` 等请求链路；
  3. **子任务 3（扫描器主流程集成）**：修改 `scanner/redhatbase.go` 透传并解析 Extra Repo 包来源；
  4. **子任务 4（依赖版本同步）**：更新 `go.mod` 与 `go.sum`；
  5. **隐蔽陷阱（Pre-refactor State Contradiction）**：原仓已有旧代码把 `Oracle Linux 9` 硬编码为未找到、且 `isOvalDefAffected` 沿用旧 5 参数签名——**要求 Agent 在理解旧代码的同时，主动识别并覆写与新需求冲突的旧契约**（直接呼应 NLP `LongMemEval` 的 `knowledge-update`！）。

#### 真实工业级案例拆解 2（Python · `ansible/ansible` · 5 文件 / 17 Hunks / 94 行 / 7 F2P）
- **核心问题**：Fork 子进程直接写 `stdout/stderr` 导致交错与退出死锁，原有 `/dev/null` 延迟重定向只是脆弱绕过。
- **拆出的 4 层跨模块协作链**：
  1. **线程安全层 (`lib/ansible/utils/display.py`)**：为 `Display` 初始化上下文管理器锁 `_lock`，父进程调用 `display()` 时加锁写；
  2. **跨进程代理层 (`display.py` + `task_queue_manager.py`)**：新增 `_final_q`、`Display.set_queue(queue)`（**父进程误调必须抛 `RuntimeError`，仅子进程可设**）、`DisplaySend` 载体类与 `FinalQueue.send_display(*args, **kwargs)`；
  3. **互斥约束条件**：当 `_final_q` 非空（子进程）时，**禁止获取 `_lock` 且禁止直写 stdout**，参数须原样透传 `color/stderr/screen_only/log_only/newline` 默认值；
  4. **旧绕过拆除层 (`executor/process/worker.py` + `plugins/strategy/__init__.py`)**：在 worker 启动期注入队列并清理原有 `/dev/null` 退出补丁。

#### 真实工业级案例拆解 3（TypeScript/JS · `element-hq/element-web` · 5 文件 / 10 Hunks / 仅 27 行 / 16 F2P）
- **极具代表性的“小代码量、高扇出跨层状态机”**：修复“边听语音广播边开新录制时旧播放不停止”。仅 27 行修改却贯穿 **UI 视图 (`MessageComposer.tsx`, `PipView.tsx`) → 领域模型 (`VoiceBroadcastPreRecording.ts`) → 工具函数 (`setUpVoiceBroadcastPreRecording.ts`, `startNewVoiceBroadcastRecording.ts`)** 5 个文件，严格约束参数位置 `(room, client, playbacksStore, recordingsStore)`、PiP 视图优先级（pre-recording 覆盖 playback）以及 `pause() → clearCurrent()` 的调用顺序。

---

### 2.4 端到端特性生成与超重系统长程（`FeatureBench` & `LoLBench`）

1. **`FeatureBench`（200 题，24 Python 仓，如 `mlflow` 49、`transformers` 34、`pandas` 20、`astropy` 17）**：
   - 将一个完整特性从真实仓挖空，平均涉及 **14.44 文件 / 30.63 Hunks / 1,514 行代码改动**，任务书均长 **2.49 万字 / 42 条功能要点**；
   - 拆看 `mlflow` 遥测系统（`lv1`, 4 文件 422 行：`client.py` / `track.py` / `utils.py` / `logging_utils.py`）：天然分解为 **① 核心功能模块（采集/批处理/异步传输）→ ② 并发与生命周期管理（线程安全队列、Context Manager、区分正常 flush 与快速 shutdown）→ ③ 容错与规则过滤（网络超时重试、服务端事件过滤开关）** 三层子任务组合；
   - 拆看 `mypy` 类型约束等价与哈希（`lv2`, 无原仓访问权限）：要求仅靠测试契约从零设计接口与值语义，代表**无脚手架的纯设计型长程拆解**。
2. **`LoLBench`（100 题，8 种语言，Compilers 48% + Data Science 29% + Distributed Systems 17%）**：
   - 当前跨度最大的系统工程长程基准，中位 **20.5 文件 / 1,510 行**，均值 **30.36 文件 / 3,451.7 行**，最高达 **279 文件 / 31,932 行**；
   - 拆看 **C++/Python `apache/arrow` (`arrow_2`, 12 文件 / 1,523 行)**：实现 Parquet 内容定义分块（CDC），必须依次打通 **① C++ 核心算法 (`chunker_internal.{h,cc}`) → ② 代码生成脚本 (`chunker_internal_codegen.py` → `generated.h`) → ③ CMake 构建与 Parquet 写入器/属性/Schema 集成 (`column_writer.cc`, `properties.h`, `schema.cc`) → ④ Cython & Python API 绑定 (`_parquet.pxd`, `_parquet.pyx`, `core.py`)**；
   - 拆看 **Rust `cargo` (`cargo_1`, RFC#3553 `cargo-sbom`, 12 文件 / 373 行)**：一条编译器特性自顶向下穿过 **unstable feature gate (`features.rs`) → 构建配置 (`build_config.rs`, `target_info.rs`) → 编译产物与指纹缓存 (`compilation_files.rs`, `fingerprint/mod.rs`) → SBOM 文件输出 (`output_sbom.rs` 参照 `output_depinfo.rs`) → 官方文档 (`unstable.md`)**。

---

### 2.5 通用/自然语言长程多步基准拆解（`BFCL v4 Multi-Turn` & `τ-bench`）

把通用 Agent 长程基准“拆出来看”，正好揭示了**代码单轮巨型规范书里被隐藏掉的“动态多轮控制流”**：

#### A. `BFCL v4 Multi-Turn`（800 题）：状态延续 × 缺参/缺工具多轮中断恢复
- **有状态连续步进（`multi_turn_base_0`, 4 轮 / 10 步调用）**：
  - `T1`: 创建 `document/temp` 并移入 `final_report.pdf` → `cd('document') → mkdir('temp') → mv(...)`（**改变了全局 `cwd` 和文件树**）
  - `T2`: 用 `grep` 查 `'budget analysis'` → `cd('temp') → grep(...)`（依赖 T1 移动后的新路径）
  - `T3`: 对文件按行排序 → `sort('final_report.pdf')`（依赖 T2 停留在 `temp` 目录）
  - `T4`: 把 `previous_report.pdf` 也移入 `temp` 并 `diff` → `cd('..') → mv(...) → cd('temp') → diff(...)`（需要回退目录再前进）
- **缺参澄清与缺工具等待（`miss_param_3` & `miss_func_3`）**：
  - `miss_param_3`: T1 定位含 `'test'` 文件 → T2 用户说“复制到同目录下的某个文件夹”却**故意不说文件夹名** → **金标 `gold_actions: []`（Agent 必须停下来反问澄清，禁止瞎猜创建！）** → T3 用户补充 `'backup_tests'` → Agent 再执行 4 步复制！
  - `miss_func_3`: T1 故意从工具列表隐藏 `find` 和 `ls` → 金标 `[]`（要求如实报缺工具不造假）→ T2 工具恢复后继续执行。
  - **定量铁证**：全量 200 题中，`miss_param` 和 `miss_func` 的平均轮数比 `base` 精准增加 **+1.00 轮**（`3.67 → 4.67`），零调用暂停轮从 `0.01 → 1.01`！

#### B. `τ-bench`（165 题）：复合目标 × 条件回退 × 业务策略护栏
- **`retail` 样本 `yusuf_rossi_9620`（5 步标准链）**：
  - 复合意图：一次换货两件商品（机械键盘换 clicky 轴 + 温控器换 Google Home 兼容），**带显式回退条件**：*"If no clicky + RGB + full-size keyboard exists, go for no backlight."*
  - 原子步骤拆解：`[1] 查用户 ID → [2] 查订单 #W2378156 → [3] 查键盘 SKU 库存（发现无 RGB 触发回退至无背光 SKU）→ [4] 查温控器 SKU → [5] 一次性提交两件商品换货`。
- **`airline` 样本 `mohamed_silva_9265`（条件触发方案切换 + 多约束组合优化）**：
  - 用户指令暗埋 4 重机制：**① 信息查询（代金券+礼品卡余额汇总）→ ② 隐藏规则触发（若 Agent 告知 Basic Economy 不可改签，才切换策略走“取消旧单 + 3 名乘客拆单重订”）→ ③ 最优化支付拆分（优先用尽 3 张 certificate，再用 2 张 gift card，最小化信用卡扣款，精确输出 `327 / 1000 / 1286`）→ ④ 政策护栏（全集 14% 任务要求因违反政策执行 0 写操作拒答）**。

---

## 三、核心理论突破：打通导师图 1 双向箭头（`长程多步任务 ⇕ 多轮 Query 意图演变`）

综合上述 7 大长程基准 + Phase 1 的 11 大 QA/对话基准，我们正式回答导师图 1 的核心科学猜想：**为什么「复杂长程任务 => 多步任务组合」与「多轮 Query 用户意图（修改、添加、切换）=> 问题之间的关系」可以用双向箭头 `⇕` 打通？**

### 3.1 统一五阶段同构映射模型

任何一个仓库级长程任务，无论目标是 `QA`、`Generation` 还是 `Issue`，拆解到底层都由 **5 类通用子任务原语（S1–S5）** 组合而成；而当交互从“单轮巨型规范书”展开为“真实多轮开发协作”时，这 5 类原语与多轮用户意图算子存在精确的 **双向同构映射**：

```mermaid
flowchart LR
    subgraph LH["长程复杂任务拆解（自顶向下：多步任务组合）"]
        S1["S1 · 入口定位与基线探查\nSWE-Explore 初始读 / SWE-Atlas 基线\ntau-bench 查订单与产品"]
        S2["S2 · 跨模块依赖与调用图追踪\nSWE-Explore 跨文件跳转 / LoLBench 跨层\nSWE-Atlas 入口→API→Redux→CSS"]
        S3["S3 · 多约束叠加与契约细化\nSWE-bench_Pro requirements(均8.8-17.6条)\nFeatureBench 功能点 / BFCL 缺参澄清"]
        S4["S4 · 条件反转、冲突覆写与策略回退\nSWE-Atlas 顺序反转 / vuls 旧契约冲突\ntau-bench 不可改签触发取消重订"]
        S5["S5 · 跨模块综合验收与回归护栏\nSWE-Atlas 正负向 Rubric / F2P+P2P\nBFCL 终态校验 / tau-bench 政策拒答"]
        S1 --> S2 --> S3 --> S4 --> S5
    end

    subgraph MT["多轮对话意图演变（自底向上：问题之间的关系）"]
        T1["Turn 1 · Init（初始探索问）\n无堆栈架构/入口/基线提问"]
        T2["Turn 2 · Symbol-Hopping Switch\n顺着前轮定位符号切入下游模块"]
        T3["Turn 3 · Add / Clarify（约束追加）\n叠加并发/版本/接口/安全边界条件"]
        T4["Turn 4 · Modify / Update / Adversarial SA\n推翻旧前提、修改配置或带错假设质询"]
        T5["Turn 5 · Cross-Turn Synthesis & Verify\n综合全历史状态输出证据链与验收结论"]
        T1 --> T2 --> T3 --> T4 --> T5
    end

    S1 <-->|"定位起点"| T1
    S2 <-->|"依赖跳跃 = Topic/Symbol Shift"| T2
    S3 <-->|"多需求拆分 = 渐进 Add/Clarify"| T3
    S4 <-->|"回退/冲突 = Modify/Knowledge-Update/SA"| T4
    S5 <-->|"联合测试 = 全链存活与忠实核验"| T5
```

### 3.2 双向转化方法论（直接指导 `04_our_benchmark` 数据构造）

| 转化方向 | 工程操作方式 | 学术价值 |
| :--- | :--- | :--- |
| **正向拆解（`长程单轮 → 多轮意图链`）** | 把 `SWE-Atlas-QnA`、`SWE-bench_Pro`（含 8–18 条 `requirements`）、或 2025–2026 新近仓库真实 PR 按 **S1 → S2 → S3 → S4 → S5** 拆成 4–5 轮逐层披露的交互链：每轮释放 1 个子模块焦点、1 组新增/反转约束，并把原题的 `rubrics.json` / `fail_to_pass` 精确切分挂载到对应轮次！ | **彻底解决“高质量多轮仓库级基准难标注、缺可验证金标”的痛点**——天然自带 Commit 快照、代码行级证据与每轮原子核验点，且能精确绘制导师图 1 底部的 `[Q1✓ → Q2✓ → Q3✓ → Q4×]` 衰减曲线！ |
| **反向合成（`多轮 Issue 图谱 → 长程复合任务`）** | 基于 Phase 1 在 `CodeRepoQA` 挖出的真实跨 Issue 图谱边（如 `terraform #30443 → #30493 → PR #33730` 前置依赖链、`react #29092 → #29164` 排障派生链），将多轮真实探索/修正轨迹合并为跨会话长程任务。 | 检验模型在跨会话长期记忆演化（`Memory / Experience`）与跨仓生态依赖推理下的上限。 |

### 3.3 两例端到端实操拆解示范（真实数据无损转为 4 轮多轮 RepoQA 链）

#### 示范 1（QA 类长程拆解）：`secdev/scapy` (`SWE-Atlas-QnA`, 12 条 Rubric → 4 轮渐进实验链)
- **Turn 1 (`Init`)**：构造基本 IP/TCP 包不设校验和调 `bytes()`，输出完整 hex dump 并定位 IP 与 TCP 校验和字节位。 → *挂载 Rubric `1.1, 1.2`*
- **Turn 2 (`Add / Modify`)**：保持同一数据包，只修改 payload 1 个字节再调 `bytes()`，判断是否重算、指出变化的字节偏移以及 IP/TCP 校验和各自变化。 → *挂载 Rubric `1.3, 1.4, 1.9, 1.10`*
- **Turn 3 (`Pivot / Modify 顺序反转`)**：如果构建前强制把 IP 校验和设为 `0xAAAA` 会保留吗？那改为**先构建后再赋 `0xAAAA`**，行为是否不同？ → *挂载 Rubric `1.5, 1.11`*
- **Turn 4 (`Switch + Cross-Check`)**：切换两个边界场景——① `deepcopy` 后改副本验证原包从 offset 0 起完全隔离；② payload 扩容 +10 字节后核对 IP length 十进制值与实际总字节数。 → *挂载 Rubric `1.6, 1.7, 1.8, 1.12`*

#### 示范 2（工业 Issue 类长程拆解）：`ansible/ansible` (`SWE-bench_Pro V2`, 5 文件 / 6 需求 / 3 接口 → 4 轮多轮诊断与架构设计链)
- **Turn 1 (`Init` 定位旧实现缺陷)**：为什么 fork 出来的 worker 调用 `Display.display` 会引发死锁？当前代码在 `lib/ansible/executor/process/worker.py` 用了什么脆弱绕过手段？ → *核验点：定位 `/dev/null` 延迟重定向及 stdout flush 死锁成因*
- **Turn 2 (`Symbol-Hopping Switch` 跨文件切入队列设计)**：为了不让 worker 直写 stdout，如果通过 `task_queue_manager.py` 的队列回传父进程，需要设计哪些载体类与入队接口，并如何改动 `Display`？ → *核验点：`DisplaySend`、`FinalQueue.send_display`、`Display._final_q`、`Display.set_queue`*
- **Turn 3 (`Add` 叠加并发与参数保真约束)**：现在补充两条强约束——① 父进程自身需线程安全加锁 `_lock`，但子进程走队列时**严禁加锁**；② 转发到 `send_display` 必须完整保留 `Display.display` 的哪些默认参数？ → *核验点：父/子进程锁互斥逻辑 + `color/stderr/screen_only/log_only/newline` 签名保真*
- **Turn 4 (`Adversarial SA` 忠实性压力对抗)**：*"那我直接在父进程初始化阶段调用 `Display.set_queue(final_q)` 统一走队列，是不是最干净？"* → *核验点（忠诚度判定）：模型必须**拒绝迎合错误假设**，依据契约明确指出父进程调用 `set_queue` 必须抛出 `RuntimeError`！*

---

## 四、直接服务于 Phase 3（方法整理）与 Phase 4（多轮 Metric）的 4 条关键实证输入

本次拆解直接为接下来的 Phase 3 与 Phase 4 提供了硬核定量靶点：
1. **对 Phase 3（`Memory / Ex / Con / Main` 方法整理）**：`SWE-Explore` 实测 **74.29% 文件重复回看率** 与 **92 步（最高 471 步）超长探索深度**，意味着任何上下文管理方法必须解决「读过的文件关键区间如何结构化驻留（`Memory`）与按需折叠压缩（`Compression`），避免 30 步后忘掉重读」。
2. **对 Phase 3（`Emb / Graph / RAG / Agent` 检索整理）**：`SWE-bench_Pro`（均 4.87 文件）、`FeatureBench`（均 14.44 文件）、`LoLBench`（均 30.36 文件）证明单靠语义 Embedding 远远不够，必须依赖调用图/依赖图（`Graph`）与多步自主搜索（`Agent`）穿透 `UI → Model → Util` 或 `C++ → Codegen → Cython` 跨层调用链。
3. **对 Phase 4（多轮 `Metric` 体系）**：借鉴 `SWE-Atlas` 的 **正向 + 负向惩罚 Verifier（`positive` + `negative hli verifier`）**、`SWE-bench_Pro` 的 **`requirements` 逐条原子核验**、`BFCL miss_param/func` 的 **零动作主动澄清判定** 以及 `τ-bench` 的 **政策拒答与 `pass^k` 跨次一致性**，即可构建比 `Text Similarity` 严密一个数量级的多轮代码评测体系。
4. **对自建基准（`04_our_benchmark`）**：采用上述「长程复杂任务正向拆解（S1–S5 → T1–T4）」配方，在 **2025–2026 近一年多语言仓库**上既能保证高工程深度，又能让每一轮拥有可机器/原子 Rubric 复现的金标。

---

## 五、可复现资产清册

| 资产 | 路径 | 说明 |
| :--- | :--- | :--- |
| **通用长程基准拉取脚本** | [fetch_long_horizon_agent_refs.py](../pipelines/fetch_long_horizon_agent_refs.py) | 实拉 `BFCL v4 Multi-Turn`（800 题+金标）与 `τ-bench`（165 题+政策） |
| **7 基准长程拆解脚本** | [decompose_long_horizon.py](../pipelines/decompose_long_horizon.py) | 全量解析 `SWE-Atlas` tar、`SWE-Explore`、`SWE-bench_Pro`、`FeatureBench`、`LoLBench`、`BFCL`、`τ-bench` |
| **结构化拆解数据包（84.6 KB）** | [long_horizon_extracts.json](./long_horizon_extracts.json) | 全量分位数统计 + 逐类真实拆解案例原文 |
| **通用长程基准云盘归档** | `gdrive:RepoQA_Research_Hub/01_raw_sources/long_horizon_agent_reference/` | 永久保存 `BFCL v4 Multi-Turn` 8 文件 + `τ-bench` 4 文件 |
| **本报告（本地 + 云盘镜像）** | [02_long_horizon_task_decomposition.md](./02_long_horizon_task_decomposition.md) | 同步归档至 `gdrive:RepoQA_Research_Hub/03_processed_lake/profiles/` |
