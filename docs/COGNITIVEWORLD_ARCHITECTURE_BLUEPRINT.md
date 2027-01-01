# CognitiveWorld Architecture Blueprint

## 1. 权威与使用

本文是 L1 全局架构组织权威，规定模块组成、职责、依赖、接口索引、系统流及施工依赖。它表达规范性目标，不构成能力已实现或部署已验收的声明。每次编码任务须映射到模块、UNIT、IC、WF 与施工节点，并引用领域合同及验收边界。

| 类别 | 权威及边界 |
|---|---|
| L0 | [元架构](COGNITIVEWORLD_META_ARCHITECTURE.md) 管理权威体系、架构变更和冲突 |
| L1 | 本文组织全局架构及接口索引 |
| L2 | [运行时架构](ARCHITECTURE.md) 定义执行、生命周期、状态及写入边界 |
| L3 | [共享合同](META_CONTRACTS.md) 独占共享物理、因果、治理、准入、证据与授权语义 |
| L4 | 领域与专项规范定义内部数据、算法、转换及专门接口 |

[系统总纲](COGNITIVEWORLD_SYSTEM_ARCHITECTURE.md) 提供解释性视图。[Core Doctrine](COGNITIVEWORLD_CORE_DOCTRINE.md) 的基础不变量、[DATA_CONTRACTS](DATA_CONTRACTS.md) 的记录合同、[ENGINEERING_RULES](ENGINEERING_RULES.md) 的工程规则和 [AI_BOUNDARY](AI_BOUNDARY.md) 的模型权限保持有效。编号按职责划分，不提供覆盖领域合同的权限。冲突按 L0 处理，相关施工等待明确决策。

## 2. 核心语义单元

三个 UNIT 是跨模块语义基础，分别保持身份、版本、owner、来源、生命周期、历史及显式交叉引用。这里的 owner 表示对应状态或责任权威；不自动等同于 Entity.owner_id、holder、位置或操作许可。历史关联不能恢复旧执行资格。

| 单元 | 规范语义 | 边界 |
|---|---|---|
| UNIT-MIU Minimum Interaction Unit | 所有规范可交互对象使用统一 Entity identity，以 typed 状态集合、能力组合和不同种类关系表达对象 | 模块投影引用同一对象；能力不授予权限；对象生命周期及引用失效遵循世界模型合同 |
| UNIT-MAU Minimum Action Unit | 独立可识别、验证和裁定的动作语义，表达主谓宾、附加角色、定状补修饰、条件、预期效果、依赖、读集及结果关联 | Intent、Proposal、Attempt、Resolution、Event 各自保留含义；泛用函数只计算其受支持机制的候选结果 |
| UNIT-MNU Minimum Narrative Unit | 用状态集合组织矛盾、机会与机缘、信息差、时间压力，以及相关人物、事件、条件和影响范围 | 叙事分析及压力提案不成为事实，不修改 NPC Goal 或决定 NPC 行动；跨认知引用须获准 |

MAU 可组成 Action Graph。Sequence 表达先后；Dependency 表达资格所需结果；Conditional 仅在有资格的条件证据满足时开放节点；Alternative 按明确选择合同开放分支；Parallel 仅允许共享读写、冲突及恢复合同批准的并发。每节点须独立准入、校验版本及来源；上游变化使相关未提交资格失效。取消只撤销尚可撤销的执行资格，已进入应用阶段遵循 L2；重复执行使用既有幂等边界；部分完成保留已发生事实，恢复不得自动重放。图语义不建立跨 Store 事务。通用图执行及 MNU 详细状态转换必须先取得领域合同，不得从本文推导新执行 API。

```mermaid
flowchart LR
    MIU[UNIT-MIU 身份与状态] -->|有界引用| MAU[UNIT-MAU 动作语义]
    MAU -->|经正式执行形成| EV[Event 与因果历史]
    EV -->|获准证据| MNU[UNIT-MNU 叙事状态]
    MIU -->|获准状态引用| MNU
    MNU -. 压力与机会提案 .-> NPC[NPC 独立决策]
    NPC -. 提出 .-> MAU
```

## 3. 模块、状态与依赖

| ID / 模块 | 输入 → 输出 | 状态责任及依赖 | 禁止越权 |
|---|---|---|---|
| M1 NPC Cognition | 获准 Observation、owner Memory、目标 → 意图、MAU、认知更新候选 | 角色私有认知经专门治理维护；依赖 M6、M7、K3 | 不直接写世界，不接受导演强制决定 |
| M2 Physical Interaction | typed MIU 有界上下文、MAU → delta、领域结果或 unresolved/unsupported | 物理约束、接触、运动、条件与数值计算；规范状态归 K1，结果验证归 K2 | 计算不提交事实，不从物理可行推导许可 |
| M3 Narrative Director | 正式事件及获准信号 → MNU 分析、压力和机会提案 | 维护受领域合同治理的叙事状态，依赖 K2、M1/M6/M7 的获准投影、X4 | 不写世界、不改 NPC Goal、不泄露私有知识 |
| M4 Language Transformation | 自然语言或获准结果 → 澄清、MAU/Graph 候选或文案候选 | 临时语义解释；依赖 X1、X2、K2 | 不猜补关键身份、条件，不将语言作为事实 |
| M5 Spatial & Seed Expansion | 拓扑、局部几何、Seed 约束、结构需求 → 候选结构及物化请求 | 非欧空间无需统一全局欧氏嵌入；接纳后的规范结构归 K1；依赖 X3、K4 | Seed、Latent 描述和请求均不构成接纳凭据 |
| M6 LOD & Sensory Acquisition | 获准世界读取、observer、精度需求 → Observation、预算及升级请求 | 独立协调 Simulation/Perception/Cognition LOD；依赖 K1/K3、X4 | 降精度不扩大知识、可见性或授权 |
| M7 Memory & Associative Retrieval | owner 证据、query → working/短期记忆、长期 JSON 抽象、网状检索结果及演化候选 | owner-scoped Memory 经专门治理持久化；依赖 K3/K4 与 Event anchors | 遗忘不删世界历史，重构不制造经历，检索不授予行动许可 |
| K1 World Model | 可信初始化、验证恢复或正式更新 → 规范 MIU/WorldState | Entity、typed properties、关系、对象生命周期、身份与来源 | 不保存角色私有认知作为世界真相 |
| K2 Formal Execution | 合法行动及读取证据 → Resolution、Event、正式变化与因果证据 | 准入、Attempt、结果验证、EventProcessor、History；依赖 K1/K3、L3 | 不将未确认候选当结果，不假设自动回滚 |
| K3 Runtime & Authority | 装配、操作、生命周期请求 → 当前资格及调度 | Runtime、Session、Fence、generation、创建与清理责任；依赖 X2/K4 | stop、冻结、失效及终结各守原合同 |
| K4 Persistence | 可信 checkpoint 与依赖 → 保存、隔离重建、分支及发布 | 历史身份、验证、恢复阻塞；依赖 K1/K3 | 不恢复旧 permit、receipt 或 Session 资格 |
| X1 Safety & Norms | typed 主体、内容与规则 → 安全判断及世界规范评估 | Content Safety、WorldNorms、合法性、物理后果与 AgentDecision 分别治理 | 不能关闭 P0 Safety；世界违法不自动决定行动失败 |
| X2 Presentation & Host | 玩家请求、获准投影 → 展示、装配及明确交接 | CWUI 管理导航与展示状态；Host 管理应用责任 | 不传递内部认知、Prompt、阈值或调试状态给玩家 |
| X3 Content Admission | 不可信内容模板/结构提案 → 验证、注册、安装及接纳证据 | 内容责任与规范结构提交分别成立；依赖 L3/K2/K3 | 注册、世界结构接纳、应用责任 Acceptance 分别验证 |
| X4 Time & Budget | 模拟 tick、工作请求、预算 → 调度及到期信号 | 模拟时间与墙钟、排队与执行、ack、失败重试分别管理 | 到期、取出、超时不证明成功或授权释放 |

社会关系、资源 ownership、经济、生态、环境动力学与 Agent population 按领域扩展接入 K1/M1/M2/M5，复用三种 UNIT 和正式提交边界。Goal 属认知治理，执行任务属 Runtime 责任；两者通过明确接口关联。不得为这些能力另建竞争世界 Store。

### LOD 与感官分工

Simulation LOD 调整模拟与有界机制计算精度；Perception LOD 调整已授权信息的检测、生成和细度；Cognition LOD 调整角色推理投入。各轴依 [运行时架构](ARCHITECTURE.md) 和 [世界模拟](architecture/WORLD_SIMULATION.md) 独立治理。视觉、听觉是 Perception 感官通道；听觉传播及衰减涉及 Simulation/Physical 机制，检测归 Perception，语义解释与授权走对应认知及权限合同。行为偏离、Reference Policy、epsilon 由独立行为决策合同定义，不替换 Cognition 轴，也不增加第四轴。缓存须绑定适用身份、版本、来源、Timeline 与权限，精度提升不能补造缺失证据。

V1 已批准采用 Checkpoint-based recovery，不提供 Per-operation durability 保证。K2/K3/K4 的提交与恢复协作遵循 [L3 三种提交、UNKNOWN 与恢复资格](META_CONTRACTS.md#commit-knowledge-and-recovery-semantics)及 [L2 Runtime／checkpoint 边界](ARCHITECTURE.md#runtime-and-checkpoint-commit-boundaries)。Graph 的处理状态、动作结果及提交知识由 [L4 节点生命周期](architecture/EXECUTION.md#node-and-execution-lifecycle)分别定义；本索引不关闭各领域恢复门禁。

相关性与资源消费统一引用 [L3 三概念及来源／消费者权限](META_CONTRACTS.md#relevance-and-resource-authority)和 [P5 传递限制](META_CONTRACTS.md#mnu-v1-transitive-restrictions)；适用边界分别见 [Simulation 工作需求](architecture/WORLD_SIMULATION.md#significance-and-simulation-workload)、[owner 认知](architecture/COGNITION.md#relevance-and-owner-cognition)与 [Runtime 局部预算](ARCHITECTURE.md#relevance-and-runtime-budget-boundaries)。这些引用不增加模块、接口权限或施工授权；既有领域实施门禁继续有效。

## 4. 信息域与共享生命周期

| 信息域转换 | 必要权威及证据 |
|---|---|
| 世界事实 → Observation | observer 身份、信息访问、空间/感官条件及来源验证；按 [PERCEPTION](architecture/PERCEPTION.md) |
| Observation → 角色认知 | 实际获准材料及适用消费证明，经 [COGNITION](architecture/COGNITION.md) 和 [社会因果](SOCIAL_CAUSAL_DESIGN.md) 治理 |
| 认知 → Memory / 检索 | owner 限定、Event anchor、policy 及写入/修订资格，按 [MEMORY_DESIGN](MEMORY_DESIGN.md) |
| 世界/Observation/获准认知投影 → Presentation | audience 与披露许可、事实和安全验证，按 [展示合同](architecture/INTERACTION_AND_PRESENTATION.md) |

World Package 的规范内容与独立揭示状态分别建模。世界存在某事实不表示所有 observer 已知；记忆和推断不证明当前事实；MNU 分析不授予披露权。UI 只消费获准只读投影。

创建责任须先于资源副作用取得明确外部强持有者。Application Entry 持有 Gateway，Gateway 持有 CreationAttempt，Attempt 持有精确登记对象；Slot 初始化资格仍由原状态机决定。Runtime、Session 等独立资源须各有登记责任，不能从 Slot 可达性推断。

Admission 只授予其精确对象、操作和代次范围内的资格。Acceptance 必须有精确接收方及可核验证据；Publication、ownership transfer 和 UI Takeover 按各自提交点成立，顺序由 L2/L4 的具体入口合同决定。本文不以一条统一顺序替代 New World 和 Restore 的详细协议。

创建失败、Future 完成或异常被读取均不释放责任。Cleanup 须有当前 owner，并与创建及激活建立共同排他顺序；清理失败保留责任与证据。Runtime.stop 不证明终结。Failure Aggregate 仅保存诊断，不取得清理权。recovery-required 阻止未经恢复证明的继续发布，不暗示回滚或自动重试。历史恢复与现场资格重新建立分别验证。

Path A 是正常退出路线。未终结或未正式转移的 Attempt 存在时，外部 Root 继续持有 Gateway，必要 Qt 派发持续可用；停止准入后异步排空，不持有 worker 所需锁等待。直接 exit 等入口须服从统一受支持退出合同，aboutToQuit 不能替代排空协议。超时不授权释放，强制进程终止超出正常退出保证。缺少精确退出、Acceptance 或 Cleanup 领域合同的纵切须停在相应施工门禁。

V2.1.1 责任规范已于 2026-11-20 获人工批准（HUMAN APPROVED — NORMATIVE BASELINE）；唯一正文为 [L2 K3/K4/K7、N1/N2 及分层释放](ARCHITECTURE.md#v211-responsibility-normative-baseline)。R04 采用 Session-scoped Business Acceptance Authority，由既有合法 Session 治理授权来源指定；每项残留义务的持续承担者与 Evidence Custodian 分别证明。Session 物理释放不等于业务 Responsibility Released，R04 接纳不自动终结 Gateway 的 R02 外层义务，真实 Owner 变更仍遵守 C03。本索引不复制规范、不增加全局角色，不改变 B0–B9 依赖或 L3/SA-U1–U3 门禁；实现仍为 IMPLEMENTATION NOT VERIFIED，后续源码实施需独立授权。

## 5. 全局接口索引

以下 ID 定位架构边界，不定义 Python API 或新 schema。所有接口继承适用的身份、版本、Timeline、generation、provenance 与访问范围；调用后必须保留结果来源。未知、拒绝、unsupported、部分失败与 recovery-required 按引用合同分别返回，不得默认成功。

三项核心领域设计分别归 [Action Graph](architecture/EXECUTION.md#action-graph-domain-design)、[Structure Admission](architecture/WORLD_MODEL.md#structure-admission-domain-design)、[Narrative Unit](architecture/WORLD_SIMULATION.md#narrative-unit-domain-design)；共同引用 [共享基础 SF-01–10](META_CONTRACTS.md#shared-core-contract-foundation)。这些条件性设计中的 PROPOSED/UNRESOLVED 不构成已批准的执行能力，具体门禁保留在所属领域，不由接口索引关闭。

| ID | 调用方 → 提供方 | 输入 → 输出 | 前置与后置条件、权限边界及失败 | 权威合同 |
|---|---|---|---|---|
| IC-01 | M1 → M7 | owner query/证据 → Memory snapshot/写入候选 | 只检索获准 owner 材料；写入另经 policy；失效 anchor 不构成经验 | [Memory](MEMORY_DESIGN.md) |
| IC-02 | M1 → M6 | observer/信息需求 → Observation | 验证访问及来源；不可用保持未知；不授予行动许可 | [感知](architecture/PERCEPTION.md) |
| IC-03 | M1 → K2 | 决策 → MAU 候选 | 保留选择来源、条件与版本；无当前资格不得提交 | [执行](architecture/EXECUTION.md) |
| IC-04 | M4 → K2 | 文本 → MAU/Graph 候选或澄清 | 保留歧义；缺少角色/条件不猜补；候选不执行 | [交互](architecture/INTERACTION_AND_PRESENTATION.md)、[AI](AI_BOUNDARY.md) |
| IC-05 | MAU 执行者 → K2 | 节点、读集、资格 → Attempt/正式结果 | 准入与最终重验；过期拒绝；应用后失败走恢复边界 | [Runtime](ARCHITECTURE.md)、[共享](META_CONTRACTS.md) |
| IC-06 | K2 调用 M2；M2 返回 K2 | MAU、typed MIU context → candidate delta/领域结果 | K2 依领域合同取得 K1 有界状态及读集后调用 M2；M2 只返回计算结果，结果经 K2 独立验证，未知或不支持明确返回 | [共享](META_CONTRACTS.md)、[执行](architecture/EXECUTION.md)、[世界模型](architecture/WORLD_MODEL.md) |
| IC-07 | M2 → K2 | delta/领域结果 → Resolution 验证结果 | 独立复核来源、读写集及允许效果；不得扩大写集 | [执行](architecture/EXECUTION.md)、[数据](DATA_CONTRACTS.md) |
| IC-08 | M3 → MNU 领域治理 | 获准信号 → MNU 转换候选 | 精确身份、来源、版本与生命周期；详细转换合同未闭合不得施工 | [模拟](architecture/WORLD_SIMULATION.md)、[数据](DATA_CONTRACTS.md) |
| IC-09 | M1 → M3 | 获准 MNU 投影请求 → 压力/机会 | 披露校验；NPC 自主解释；不得修改 Goal 或强制行动 | [叙事边界](ARCHITECTURE.md)、[认知](architecture/COGNITION.md) |
| IC-10 | M3 调用 M5；M5 返回 M3 | 获准 MNU 来源的叙事扩展需求 → 结构候选或未解决结果 | 仅覆盖叙事来源分支，须先闭合 MNU 来源与披露合同；感知、交互、探索需求按各自领域合同进入 M5，不依赖 MNU；所有请求均不构成接纳或世界写入许可 | [模拟](architecture/WORLD_SIMULATION.md)、[共享](META_CONTRACTS.md) |
| IC-11 | M6 调用 K1；K1 返回 M6 | 有界 observer 查询 → typed 状态投影 | K1 保持世界状态权威；读取、返回及后续感知授权分别验证；M6 生成 Observation，K1 返回值不构成正式交付或自动授权观察 | [世界模型](architecture/WORLD_MODEL.md)、[感知](architecture/PERCEPTION.md) |
| IC-12 | M5 → X3/K2 | Seed/Latent 结构候选 → 接纳及物化证据 | 接纳权威、精确结构、重复请求、Timeline 和恢复合同先闭合；无凭据不物化 | [数据](DATA_CONTRACTS.md)、[共享](META_CONTRACTS.md) |
| IC-13 | M1 → M7 | 检索请求 → owner-scoped 关联证据 | 记忆不授予授权；重构不制造经历；修订与遗忘另走治理 | [Memory](MEMORY_DESIGN.md) |
| IC-14 | X2 → K3 | 创建/交接/关闭请求 → 生命周期证据 | 精确责任 owner、强引用和排他；失败保持责任，不以 Future/stop 终结 | [Runtime](ARCHITECTURE.md)、[持久化](architecture/PERSISTENCE.md) |
| IC-15 | K3 → K4 | checkpoint/重建依赖 → 验证快照或 staged Runtime | 隔离重建、可信来源及发布重验；旧资格不复活 | [持久化](architecture/PERSISTENCE.md)、[数据](DATA_CONTRACTS.md) |
| IC-16 | X2/M4 调用 X1 安全边界；X2 调用 Presentation；各提供方返回调用方 | 输入安全检查 → 安全判断；获准材料及文案候选的展示处理 → 经验证的展示结果 | 安全判断不替代 audience、来源、事实及披露验证；Presentation 依专门合同编排检查并返回获准结果，X2 再经受控输出边界交付玩家/CWUI；最终交付单独标识，不属于验证调用；拒绝不制造世界后果 | [安全](architecture/SAFETY_AND_NORMS.md)、[展示](architecture/INTERACTION_AND_PRESENTATION.md) |
| IC-17 | K3/各模块 → X4 | 工作与精度需求 → 调度/预算信号 | 时间、执行、ack 分离；失败重试须有领域许可 | [模拟](architecture/WORLD_SIMULATION.md)、[Runtime](ARCHITECTURE.md) |

NPC 决策采用 [L2 多候选决策职责](ARCHITECTURE.md#candidate-based-npc-decision-responsibilities-approved-architecture)：owner-scoped context → 可选 LLM 多样候选／确定性基线 → 验证与硬约束 → 主观偏好与个体化裁定 → 选择或弃权 → ActionProposal。World Resolution 决定实际结果，后续认知更新仅使用获准消费的经验。主动回忆沿既有 L5／MemoryQuery 路径且保持预算；语义多样性、完整硬软分离及回忆后重评属于批准方向，不表示全面实现。

## 6. 系统流与权威方向

接口表及调用边的箭头默认表示请求方向；响应边明确标为返回。流程中的数据、观察、正式转换、持久化和最终交付分别标注，不从其顺序推导调用权限；虚线表示候选或调度约束。图规定职责协作，不声明某个通用调用器或全部机制已经存在。可信初始化及验证恢复按 K1/K4 独立合同进入，运行时变化遵守 K2。

```mermaid
flowchart TB
    IN[自然语言] -->|数据 IC-04| M4[M4 Language]
    M4 -. 候选 .-> MAU[UNIT-MAU / Graph]
    NPC[M1 Cognition] -. IC-03 候选 .-> MAU
    MAU -->|IC-05 准入| K2[K2 Formal Execution]
    K2 -->|按领域合同读取上下文| K1[K1 WorldModel / UNIT-MIU]
    K1 -->|返回有界状态与读集| K2
    K2 -->|IC-06 计算请求| M2[M2 Physical]
    M2 -. IC-06 返回候选结果供 IC-07 验证 .-> K2
    K2 -->|正式状态转换| K1
    K2 -->|正式记录| H[History / Timeline]
    M6[M6 LOD / Sensory] -->|IC-11 有界查询请求| K1
    K1 -->|IC-11 返回 typed 投影| M6
    H -->|事件证据| M6
    M6 -->|IC-02 Observation| NPC
    NPC -->|IC-01 / IC-13| M7[M7 Memory]
    M7 -->|owner 证据| NPC
    H -->|获准证据| M3[M3 Narrative / UNIT-MNU]
    M7 -->|获准投影| M3
    M3 -. IC-09 机会与压力 .-> NPC
    M3 -. IC-10 叙事扩展请求 .-> M5[M5 Spatial / Seed / Latent]
    M5 -. IC-10 返回候选或未解决 .-> M3
    M6 -. 按感知领域合同提出需求 .-> M5
    K2 -. 按交互领域合同提出需求 .-> M5
    NPC -. 按探索领域合同提出需求 .-> M5
    M5 -. IC-12 结构候选 .-> X3[X3 Content Admission]
    X3 -->|经适用正式边界| K2
    PKG[World Package] -->|验证内容| X3
    PKG -->|独立揭示状态与访问验证| M6
    M6 -->|获准展示材料| X2[X2 Presentation / Host]
    M4 -->|IC-16 输入安全检查请求| X1[X1 Safety / Norms 各自治理]
    X1 -->|IC-16 返回安全判断| M4
    X2 -->|IC-16 展示处理请求| PRES[Presentation]
    PRES -->|IC-16 内容安全检查请求| X1
    X1 -->|IC-16 返回安全判断| PRES
    PRES -->|IC-16 返回经事实与披露验证的结果| X2
    X2 -->|经受控输出边界最终交付| OUT[玩家 / CWUI]
    K3[K3 Runtime / Authority] -. 当前资格 .-> K2
    K3 -->|IC-15 持久化| K4[K4 Persistence]
    K4 -->|验证恢复| K1
    X4[X4 Time / Budget] -. IC-17 独立精度与调度 .-> M6
    X1 -. 适用合同约束 .-> K2
```

### WF-01 玩家行动 / 正式执行

```mermaid
flowchart LR
    I[输入] --> S[Safety] --> L[M4 理解或澄清]
    L -. 候选 .-> A[MAU]
    A --> G[Admission / MIU 定位与权限] --> T[Attempt]
    T --> C[物理或领域计算] --> R[Resolution 验证]
    R --> E[Event] --> P[EventProcessor] --> W[WorldState 应用]
    W --> H[History / 证据发布] --> O[授权 Observation] --> V[Presentation]
    P -->|部分失败| F[recovery-required]
```

澄清、安全拒绝、只读查询及 unresolved 各走原有非事实出口；图中的行动分支不能强制它们生成 Event。世界写入与 History 发布不构成跨 Store 原子保证。

### WF-02 NPC 自主行动 / WF-05 感知与 Memory

```mermaid
flowchart LR
    W[世界及事件] -->|访问校验| O[Observation]
    O -->|获准消费| C[认知 / Working Memory]
    C --> Q[owner 检索] --> M[短期与长期 Memory]
    M -->|关联证据| D[独立 Decision]
    D -. MAU 候选 .-> E[正式执行]
    E --> F[结果 / 获准反馈] --> G[认知更新治理] --> C
    C -. 写入或演化候选 .-> P[Memory policy / 持久化] --> M
```

### WF-03 叙事机会 / WF-04 世界扩展

```mermaid
flowchart LR
    S[世界事件与获准信号] --> N[MNU 分析及治理]
    N -. 压力与机会 .-> C[NPC 独立解释] --> D[自主决定]
    N -. IC-10 叙事需求 .-> Q[扩展需求]
    OTHER[感知 / 交互 / 探索] -. 各自领域合同 .-> Q
    Q -->|请求不授予写权限| L[Seed / Latent 候选生成]
    L -->|结构资格验证| A[正式结构接纳]
    A -->|许可的正式物化边界| M[物化 MIU / WorldState]
    M -->|持久化| T[Timeline-aware 保存与重建]
    M -->|新获准证据| S
```

### WF-06 Runtime 生命周期

```mermaid
flowchart TD
    A[外部 Root 持有 CreationAttempt] --> B[精确准入与资源登记]
    B --> C[隔离装配 / 初始化]
    C --> D[按入口合同进行 Acceptance 与 Publication]
    D --> E[Active Operation / UI Takeover 独立提交]
    C -->|失败| F[保留精确责任及证据]
    E --> G[停止准入 / Cleanup 或正式移交]
    F --> G
    G -->|清理失败| F
    G -->|精确终结或接收方接受证明| H[授权释放 Root]
```

## 7. 施工依赖与验收门禁

施工编号是本文命名空间，B3/B4 等编号不改写其他领域已有同名阶段的批准状态。每个纵切进入施工前须具备输入输出、owner、接口、失败与恢复合同；缺少合同的分支停止在门禁，其他独立分支可继续设计。

| ID | 前置合同与依赖 | 最小纵切及进入条件 | 退出条件与回归边界 |
|---|---|---|---|
| B0 | L0–L4、UNIT、信息域、IC | 冻结具体纵切所需身份、owner、接口与冲突决策 | 领域合同可追溯；不以蓝图补造 schema 或权限 |
| B1 | B0、IC-14/15、L2 生命周期 | 创建→强持有→Acceptance/发布→清理/移交→退出 | 责任无空档；同候选排他、双异常、失败保留；B+C、P0-A、Session、D5 回归 |
| B2 | B0、K1、UNIT-MIU | 一个实体的 identity、能力、版本、来源与生命周期 | ABA、别名、重复身份、终结后引用拒绝；世界模型和观察回归 |
| B3 | B1、B2、IC-03–07、IC-16 | 首个完整端到端单 MAU 行动，包含历史和反馈 | 合法成功、拒绝、未知、过期、重复、部分失败；保留 Proposal/Attempt/Resolution/Event 与来源合同 |
| B4 | B3 的事件证据、IC-08/09、MNU 领域合同 | 一种冲突或机会的独立 MNU、可审计转换及获准投影 | NPC 自主、信息差隔离、版本失效、披露与来源验证 |
| B5 | B3、Graph 专门合同 | Sequence→Dependency→Conditional→Alternative 逐类扩展 | 节点准入、取消、重复、部分完成与恢复均可独立验证；Parallel 另过共享读写与冲突门禁 |
| B6 | B1、B2、IC-12/15、所选需求入口与结构接纳合同；叙事分支另依赖 B4 的 MNU 合同及 IC-10 | 从感知、交互、探索或叙事中选一个已闭合入口，验证需求→Seed/候选→结构资格→正式接纳→物化 | 请求不授予写权限；重复请求、分支隔离、失败责任、恢复一致；MNU 仅为叙事分支前置，大规模扩展另过预算门禁 |
| B7 | B2、IC-02/11/17、各轴领域合同 | 三轴分别接入，再扩展视觉/听觉、遮挡、传播与缓存 | 降精度不越权；未知、升级、预算不足与缓存失效；数值传播依赖 M2 对应机制 |
| B8 | B3 的证据、IC-01/13、Memory 演化合同 | owner 图检索、Event anchoring，再逐项接入遗忘、干扰和重构 | 不删规范历史、不造经验、不恢复许可；Timeline 和认知隔离回归 |
| B9 | B0、适用 Kernel/权限/生命周期合同与领域准入；按该领域输入输出选择 B2–B8 能力合同 | 社会、资源、经济、生态、环境、物理模型逐个纵切；声明所选依赖及不需要的能力 | 仅所选依赖全部闭合后施工；每项独立写集、守恒/领域不变量、权限、失败与恢复；不要求全部模块完成，无平行权威 |

```mermaid
flowchart TD
    B0[B0 权威与具体纵切合同冻结] --> B1[B1 生命周期闭合]
    B0 --> B2[B2 MIU 基础]
    B1 --> B3[B3 首个单动作端到端纵切]
    B2 --> B3
    B3 --> G1{MNU 身份与披露合同}
    G1 --> B4[B4 最小 MNU]
    B3 --> G2{Graph 节点与恢复合同}
    G2 --> B5[B5 顺序至替代边逐项施工]
    B5 --> GP{共享读写 / 冲突 / 部分完成}
    GP --> PAR[Parallel Graph]
    B1 --> G3{所选需求入口及结构接纳物化合同}
    B2 --> G3
    B4 -. 仅叙事入口要求 IC-10 .-> G3
    G3 --> B6[B6 最小 Seed / Latent 扩展]
    B2 --> G4{三轴与感官领域合同}
    G4 --> B7[B7 各轴独立纵切]
    B3 --> G5{Memory 演化及来源合同}
    G5 --> B8[B8 检索与演化逐项施工]
    B6 --> BIG{预算 / Timeline / 恢复门禁}
    BIG --> LARGE[大规模世界扩展]
    B3 --> PHY{数值模型 / 稳定性 / 验证合同}
    PHY --> CONT[一般连续物理]
    B0 --> GD{该领域的共享基础与所选能力合同全部闭合}
    B1 -. 涉及创建清理时 .-> GD
    B2 -. 涉及实体状态时 .-> GD
    B3 -. 涉及行动提交时 .-> GD
    B4 -. 涉及叙事时 .-> GD
    B5 -. 涉及动作图时 .-> GD
    B6 -. 涉及结构扩展时 .-> GD
    B7 -. 涉及精度或感官时 .-> GD
    B8 -. 涉及记忆演化时 .-> GD
    GD --> B9[B9 按需领域纵切]
```

B4、B5、B6、B7、B8 在各自依赖和门禁满足后可独立施工。施工图虚线标明条件依赖，只有领域选择使用该能力时才成为必要前置，不能将所有虚线入边解释为全局合取门槛；适用的共享治理、授权及生命周期合同始终必须满足。B6 非叙事入口不等待 B4，叙事入口须先闭合 IC-10。图中门禁未通过不得沿对应边进入实现；Parallel、连续物理及大规模扩展不由基础模块存在自动获准。

## 8. 变更与追溯

编码任务须声明模块/UNIT、IC、WF、施工节点、权威合同、输入输出及验收边界。无法映射时先判断是否属于现有合同内部细节；新增职责、权限、状态 owner 或依赖须按 L0 完成架构决策。只有全局组成、模块边界、接口、合同或施工依赖改变时更新本文，并在依赖实现之前或同时同步所属规范。普通修复、内部重构、测试、性能优化及施工进展不产生本文更新。

本文不记录实现进度、测试执行结果、提交、开发日志或阶段总结。细节依据 [WORLD_MODEL](architecture/WORLD_MODEL.md)、[EXECUTION](architecture/EXECUTION.md)、[PERCEPTION](architecture/PERCEPTION.md)、[COGNITION](architecture/COGNITION.md)、[PERSISTENCE](architecture/PERSISTENCE.md)、[WORLD_SIMULATION](architecture/WORLD_SIMULATION.md)、[INTERACTION_AND_PRESENTATION](architecture/INTERACTION_AND_PRESENTATION.md)、[SAFETY_AND_NORMS](architecture/SAFETY_AND_NORMS.md) 及其引用的专项合同；未冻结的详细协议须由相应权威闭合，本文不代替该决策。
