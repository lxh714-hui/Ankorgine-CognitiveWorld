# CognitiveWorld 元架构

*State-Centric, Function-Driven World Model*

## 1. Purpose and Scope — 目的与文档层级

**状态：基础设计原则与概念模型；具体运行时能力以各领域契约及实现证据为准。**

CognitiveWorld 以状态集合描述世界，以主谓宾及上下文表达动作，以函数计算交互候选，以因果图组织演化，以能力组合构建实体，以治理机制保证正式世界变化的可信性。

本文承担 L0 架构治理职责，与 [Core Doctrine](COGNITIVEWORLD_CORE_DOCTRINE.md) 的基础不变量配套。下述状态、动作、依赖和组合原则用于一致性审查，不另行规定模块结构或领域接口。[全局蓝图](COGNITIVEWORLD_ARCHITECTURE_BLUEPRINT.md) 负责全局组织，[系统总纲](COGNITIVEWORLD_SYSTEM_ARCHITECTURE.md) 提供解释性视图，[运行时架构](ARCHITECTURE.md) 保留运行时合同与执行边界。

### 五类权威与冲突处理

| 类别 | 权威文档 | 专属职责 |
|---|---|---|
| L0 Architecture Governance | 本文 | 文档权威体系、架构变更、冲突处理与一致性约束 |
| L1 Global Architecture Blueprint | [蓝图](COGNITIVEWORLD_ARCHITECTURE_BLUEPRINT.md) | 全局组成、模块职责、依赖、接口索引、系统流与施工依赖 |
| L2 Runtime Architecture | [ARCHITECTURE](ARCHITECTURE.md) | Runtime、正式执行、生命周期、状态管理与写入不变量 |
| L3 Shared Meta Contracts | [META_CONTRACTS](META_CONTRACTS.md) | 共享物理、因果、治理、准入、证据与授权语义 |
| L4 Domain Architecture | 领域架构及专项规范 | 专门领域的数据结构、算法、状态转换与接口 |

这些类别按职责划分，编号不授予覆盖其他领域合同的优先权。DATA_CONTRACTS、ENGINEERING_RULES、MEMORY_DESIGN、SOCIAL_CAUSAL_DESIGN、AI_BOUNDARY 及 docs/architecture 下的领域规范保留原有专门权威。解释性视图不得建立竞争规范。

冲突须先定位涉及的权威范围，记录相互冲突的条文及影响，暂停相关实现，取得明确架构决策并同步必要文档后再继续。实现者不得自行择一、选择宽松解释或静默修改其他规范。蓝图只能索引 L2–L4 合同。本文中既有原则及示例不新增 API、状态机或准入权威；META_CONTRACTS 内的 L0 admission 是该合同的术语，与本文文档类别编号分别解释。

[DATA_CONTRACTS.md](DATA_CONTRACTS.md) 继续定义记录、字段、支持的转换和保存格式；[META_CONTRACTS.md](META_CONTRACTS.md) 继续独占共享物理、因果、治理及准入边界。本文不改写其状态矩阵、冻结版本、历史语义或权限。基础模型不自动批准任何新 API、字段、Event、签名用途或迁移。遇到冲突须显式记录并完成契约审查；不得选择较宽松的解释执行。

## 2. Foundational Definitions — 基础定义

| 概念 | 本文含义 |
|---|---|
| Entity Identity | 在适用世界与 Timeline 上具有连续性的规范身份；名称、描述相同不证明同一实体。 |
| Entity State | 实体在特定时间与 Timeline 上的规范状态；观察者的判断另有 owner。 |
| Relationship State | 实体间显式关系及其状态，是世界状态的一部分。 |
| Capability | 实体参与某类交互的能力条件，不是当前关系或操作许可。 |
| Provenance | 状态或结果的来源与验证依据；引用来源不自动证明资格或实际消费。 |
| Temporal Context | 裁定、发生、观察及消费各自适用的时间与新鲜度条件。 |
| Timeline Context | 当前分支、获准继承的祖先范围及历史身份；历史资格不等于新执行授权。 |

本文区分六类陈述：**基础原则**约束设计；**概念模型**解释结构；**现有实现**须有源码证据；**现有领域契约**由其权威文档定义；**拟议扩展**需要后续批准；**未决问题**不得以实现便利补成规则。

## 3. State-Centric World — 状态与显式关系

概念上，世界表示为：

\[
W=\{S_1,S_2,\ldots,S_n,R_1,R_2,\ldots,R_m\}
\]

其中 S 是实体及其状态，R 是显式关系。这是概念表示，不是新的 WorldState schema，也不穷举现有所有顶层集合。世界不能简化为彼此独立的 Entity：位置、持有、所有权、附着与组成关系可能共同约束一次交互。

规范世界状态独立于观察者；Observation、Percept、Belief、Memory 与玩家解释具有各自来源和所有权。主观内容可以不完整、错误或过时，不构成第二套世界事实。派生视图不得成为平行 Store。详见 [世界模型](architecture/WORLD_MODEL.md) 与 [认知](architecture/COGNITION.md)。

## 4. Atomic Action Unit — 最小语义动作单元

\[
A_i=(S_i,P_i,O_i,C_i)
\]

此处 S、P、O、C 分别是 Subject、Predicate、Object、Context；动作中的 S 表示主体，区别于上一节的实体状态集合符号。Context 可含工具、参数、条件、时间、空间和所需关系。该四元组是语义模型，不新增 Attempt 字段或统一中间表示。

Subject 可以是主动 Actor，也可以是物体、物理作用源或规则作用源。主动意图、物理过程、因果反应及系统／规则变化都可以用此模型描述；它们仍经各自获准的运行入口，不能为自然过程伪造 NPC 意图，也不能绕过系统 Event 的契约。

例如“我用木头撬起石头，让石头砸向 NPC”可分解为：

| 动作单元 | Context 示例 |
|---|---|
| NPC — Pry — Stone | 木头作为工具，支点、施力方向及相关条件 |
| Stone — Impact — NPC | 石头运动、接触与目标状态 |
| NPC — Lose Balance — Ground | 仅在机制及前置结果支持时提出 |
| NPC — Fall — Ground | 独立检查后续条件与结果 |

工具不必成为独立动作。分解粒度由语义与独立裁定需要决定，不由句子数量决定。**语义原子性既不是事务原子性，也不表示动作在所有模型下不可再分。** 示例不宣称撬动、碰撞或跌倒求解已经实现。

## 5. Minimal Relevant State Set — 最小完整相关状态

\[
\mathcal{S}_i=Closure(A_i)
\]

Closure 表示当前受支持裁定所需的状态及依赖闭包，不是新的 Python API，也不是 META_CONTRACTS 的候选集合关闭屏障。Action Unit 确定交互语义，相关状态集合确定计算上下文。

最小意味着不读取无关世界；完整意味着不遗漏会改变裁定的必要依赖。它是针对机制、精度和契约的工程目标，不承诺求得全局数学最小集合。依赖不足、无法证明完整或预算不足时，应按领域契约保持未解决，不能用模型猜测补齐。

必须同时保持：

1. **State Locality**：限定访问范围；NPC 的知识视图和裁定器的权威状态视图分开。
2. **Dependency Completeness**：涵盖必要的值、关系、缺失性及相关约束。
3. **Provenance Preservation**：保留实际读取状态的来源。
4. **Identity Integrity**：相同数值不抹除身份及来源变化，防止 ABA。
5. **Temporal Validity**：符合当前操作的时间、Timeline 及运行资格。
6. **Bounded Scope**：闭包扩展有预算和明确失败出口。

拿取钥匙可能需要 Actor／钥匙身份和位置、能力、当前 holder、owner、相关关系及来源、政策和当前运行范围。哪些依赖必需由具体操作契约决定；此例不批准通用拿取、法律取得或所有权转移。权威状态读取也不向 NPC 授予相同知识。

## 6. Function-Based Interaction — 交互计算与组合

\[
R_i=F_i(\mathcal{S}_i,A_i)
\]

结果在概念上可包含 Outcome、Candidate State Delta、Required Dependencies、Provenance 与 Failure Information。Accepted Candidate、Rejected、Unresolved 是概念区分，不能强行替换各领域现有结果类型。接受候选不等于正式提交。

函数是对交互的计算抽象，不要求所有实现采用同名函数、相同协议或通用执行器。模型可以提出建议，受支持机制评估候选，授权与提交仍独立进行。

\[
F_{composite}=F_n\circ F_{n-1}\circ\cdots\circ F_1
\]

组合表示输出可成为后续输入；实际运行必须检查每步的输入前提、状态依赖、输出语义、授权、时间资格及失败语义。状态会在步骤之间变化，不能盲目复用先前读取。前一步成功不保证下一步成功；此式不要求函数为全函数、可交换、可逆或所有未来物理计算都跨平台确定。

## 7. Action Graph and Causal Evolution — 动作图与演化

\[
G=(V,E),\qquad A_i\rightarrow R_i\rightarrow A_j
\]

节点是动作单元；边必须在概念上区分因果依赖、时间顺序、前置条件、状态依赖和结果依赖。时间先后本身不证明因果关系。

撬石 → 撞击 → 跌倒 → 释放背包 → 背包落地只是候选传播示例。每个节点有独立裁定，前置失败、权限不足或状态变化可能阻止后续节点。释放与落地不由图的画法自动发生。

必须区分 Planned、Candidate、Evaluated Action Graph 与 Formally Committed Results。计划或评估结果不能写成已发生历史；现有 CausalGraph 也不自动成为通用动作图执行引擎。递归传播须有预算、循环／重复抑制和缺证据出口，具体规则另行审查，不引入自动续跑或持久任务协议。

## 8. Composable Capabilities — 开放能力组合

实体设计应允许稳定身份与能力组合，避免为每个物品组合增加核心类型或专用处理器。新增普通内容应尽量复用已支持的数据和机制；新增真正的能力语义仍需领域契约、验证和兼容审查。

背包的 Container／Movable／Attachable／Openable、瓶子的 Container／Movable／Detachable、尸体的 Container／Interactable／条件允许时 Movable，均为**概念示例**。它们不建立现有类、字段、能力注册或执行支持；死亡也不自动把 Character 改成容器或新 Entity。

Capability、Relationship、Authorization 必须分开：Container 能力不证明当前有内容物；Movable 不授予任何 Actor 移动许可；具备身体能力不证明当前条件可行。开放组合不放宽封闭 codec、版本、allowlist、安装或恢复要求。未注册类型继续按原契约拒绝。

## 9. Explicit Relationships — 关系不互相替代

| 概念 | 独立问题 |
|---|---|
| Location | 实际处于何处？ |
| Custody / Possession | 当前谁实际持有或控制？ |
| Ownership | 规范归属是谁，具有什么已定义含义？ |
| Containment | 什么处于某个容器内部？ |
| Attachment | 什么附着于什么？ |
| Composition | 什么是整体的组成部分？ |

位置不等于 custody，custody 不等于 ownership，容纳不等于附着，组成不等于普通内容物，物理可取得不等于社会规则认可。实现可按已批准契约将 location 与 held_by 联合编码并保持一致；概念独立不要求复制状态或新增 Store。

当前字段及关系约束以 [DATA_CONTRACTS](DATA_CONTRACTS.md) 为准。本文不改变 owner_id、held_by、owned_by 或 part_of 的含义，不批准容器、释放、继承或所有权转移。死亡不能隐式转移财产。

## 10. Governed World Evolution — 治理与正式世界演化

Intent（想做什么）、Plan（如何准备）、Action Unit（语义）、Attempt（正式尝试）、Function Evaluation（计算）、Resolution（裁定）、Event（受控事件记录）、WorldUpdate（受控变更）及正式应用后的 WorldState 必须区分。候选 Event 尚不是已发生事实；只有按具体契约正式提交的结果才能作相应事实主张。初始化、系统变化、对话与物理行动保持其已有不同入口，不机械套用同一流水线。

Calculation、Authorization、Validation、Event Creation、Application、Persistence、Recovery 分别承担责任。运行时世界效果继续走现有受控 EventProcessor 路径；计算函数不能直接写世界。不得把这些职责合并为万能 Manager，也不得从“CPU 执行”推导正确性。

Safety、WorldNorms、AgentDecision、Resolution、Presentation 保持独立：普适 P0 安全不能被内容关闭；世界法不自动决定物理结果；安全拒绝不构成世界惩罚或正式事件。角色的冲突与自主选择不由安全强制改成合作。

正式结果、授权观察、实际消费、Belief 修订与 Memory 写入另有独立边界。看到事实不授予操作权；引用或检索不等于消费；消费也不自动授权修订。详见 [执行](architecture/EXECUTION.md)、[感知](architecture/PERCEPTION.md) 与 [Memory 设计](MEMORY_DESIGN.md)。

## 11. Provenance and Temporal Integrity — 来源、时间与事务边界

正式变化须保留适用的身份、状态来源、时间及 Timeline 约束，防止身份替换、过期读取、ABA、重放、重复应用和兄弟分支污染。祖先历史可验证不代表其旧许可可在新分支执行；相同值不消除来源变化。具体签名、读取绑定和撤销规则由原契约规定。

**Atomic Action Unit ≠ Transaction Atomicity。** 动作组合、因果组合、持久化事务属于不同层次。一个动作单元不提供跨 Store 原子提交；多个 Event 不自动组成事务；失败不暗示自动回滚、补偿或重试。补偿必须遵守 META_CONTRACTS 的独立治理要求。

内存授权提交、资源写入、checkpoint 正式发布、restore 重新验证分别成立。任何一步成功不能证明其他步骤成功。部分失败必须遵守当前 recovery-required 和 checkpoint 边界；不得为修复观察或认知而重放已提交行动。元架构不增加恢复保证。

## 12. Emergent Complexity — 组合产生复杂性

复杂性来自状态、关系、能力、函数、动作图与因果传播的组合。有限机制可形成大量情境，无需穷举每种角色、物品及事件。

开放组合仍受支持机制、预算、依赖完整性、权限和失败语义限制。自然语言表达开放，不意味着世界写权限开放。未安装机制保持未知或未解决；不得靠叙述完成效果。

## 13. Architectural Anti-Patterns — 模块边界与反模式

模块围绕稳定领域职责、明确状态 owner、最小必要依赖及独立可验证契约组织。文件大不自动要求拆分；提取必须保留共享不变量、锁顺序和提交点。文档也应引用权威定义，避免重复规范形成 God Document。

| 反模式 | 违反的原则及后果 |
|---|---|
| Type Enumeration Hell | 用每种组合的新类型替代能力组合，核心随内容膨胀。 |
| Capability-Authorization Confusion | 将能力当许可，允许越权操作。 |
| Relationship-State Conflation | 以一种关系代替另一种，产生错误归属或位置。 |
| Whole-World Unbounded Reads | 无界读取破坏局部性、预算及知识隔离。 |
| Direct WorldState Mutation | 绕过治理与来源记录，使结果不可验证。 |
| Intent-as-Fact | 将期望当结果，伪造世界事实。 |
| Plan-as-Execution | 将计划节点当已执行，跳过独立裁定。 |
| Deterministic Causality Assumption | 把顺序、相关或先前成功当必然因果，抹去条件与不确定性。 |
| Atomic Action / Transaction Confusion | 从语义单元推断提交原子性，隐藏部分失败。 |
| God Manager / God Processor | 合并计算、批准、提交与恢复，模糊权限和测试边界。 |
| Duplicated Domain Contracts | 多处定义相同规范，产生冲突和错误授权。 |
| Unbounded Action Graph Expansion | 无界传播耗尽预算并制造重复作用。 |
| Hidden Cross-Store Transaction Assumptions | 将多个写入视为同成同败，产生错误恢复。 |
| God Document | 吸收所有具体 schema 与流程，破坏领域规范的独立维护。 |

## 14. Architecture Review Checklist — 纵切审查清单

每个新纵切应回答：

1. Subject、Predicate、Object、Context 分别是什么，主体是否需要意图？
2. 可以分解为哪些独立语义动作单元，粒度依据是什么？
3. 是否需要动作图，各边分别表达什么？
4. 最小完整状态集合及必要缺失性、负向依赖是什么？
5. 交互计算由哪个现有机制负责？
6. 输入、输出、失败、拒绝、未解决与预算耗尽如何区分？
7. 使用哪些能力，哪些只是拟议能力？
8. 涉及哪些实际关系，各自 owner 和不变量是什么？
9. 谁授权什么操作，权限何时复核或失效？
10. 读取、候选、正式状态与观察如何保留来源？
11. 正式 Event 和 WorldUpdate 如何沿现有路径形成及应用？
12. 如何处理过期、ABA、重放、祖先与兄弟 Timeline？
13. 提交点、部分失败和恢复是什么，是否误假设事务原子性？
14. 是否引入类型穷举、重复 Store 或过度集中的模块？
15. 是否重复领域契约，或把设计方向误标成实现？

## 15. Stability and Amendment Governance — 稳定性与修订

本文是长期基础设计，不是不可修改的绝对真理。普通内容或功能扩展应通过既有抽象和领域契约演进，不因实现方便改写基础原则。

修订基础原则必须同时提供：当前原则不能解决的实际问题、具体反例、各领域和既有纵切影响、权威契约冲突检查、迁移与兼容方案，以及明确人工批准。AI 不得自行把代码便利转化为基础架构修改。若仅为解释性澄清，应标明不改变的语义；历史契约不得静默重释。

## 16. Current Implementation Status and Future Extensions

以下仅标识边界，不替代 [Repository Status](REPOSITORY_STATUS.md) 的执行证据或 [Roadmap](DEVELOPMENT_ROADMAP.md) 的依赖与批准状态；本文未运行测试。

| 类别 | 当前界限 |
|---|---|
| 现有实现／领域契约 | 规范 WorldState／关系、受控 Event 路径、窄门／通道／Boolean transition／take／life 转换及签名 checkpoint 分支有各自限定实现；不推出通用交互支持。 |
| 现有独立认知边界 | 授权 Observation、普通 L1、特定消费证明、Belief 与 Memory 治理各有资格；B3 关联不提供 B4 修订授权。 |
| 概念模型 | SPOC、Closure、函数组合与动作图没有在此注册统一运行时表示或执行器。 |
| 拟议扩展 | Object Lifecycle、Death／Corpse、交易／继承／经济、更多自主行为、容器、连续物理和多主体交互；每项仍需独立契约。 |
| 未决问题 | 死亡后释放与所有权转移、通用 containment、潜在世界接纳、通用传播及恢复均不能由概念示例补齐。B4、广义证据、样本计数保留原 NO-GO 边界。 |

未来视觉、听觉和模拟 LOD 调整感知／模拟精度与投入，不改变事实权威、规范身份和授权边界。听觉球面衰减等候选模型继续保留原有设计与校准状态；本文不批准实现。Lazy World Expansion 可从最小可运行结构渐进细化，但结构的候选、接纳、承诺、物化及恢复仍须按各自契约，不能从生成文本推定存在。

## 17. References to Authoritative Contracts — 权威引用

| 文档 | 继续负责的内容 |
|---|---|
| [Core Doctrine](COGNITIVEWORLD_CORE_DOCTRINE.md) | 基础不变量及其理由 |
| [全局蓝图](COGNITIVEWORLD_ARCHITECTURE_BLUEPRINT.md) | L1 全局模块组织、职责、接口索引与施工依赖 |
| [Architecture](ARCHITECTURE.md) | L2 Runtime、正式执行、生命周期及写入边界 |
| [系统总纲](COGNITIVEWORLD_SYSTEM_ARCHITECTURE.md) | 系统协作的解释性视图，不独立制定全局模块或接口规范 |
| [Data Contracts](DATA_CONTRACTS.md) | 具体数据、转换、签名、保存及兼容语义 |
| [Meta-Contracts](META_CONTRACTS.md) | 物理／因果／治理共享规范、准入、依赖与补偿边界 |
| [Engineering Rules](ENGINEERING_RULES.md)／[AI Boundary](AI_BOUNDARY.md) | 工程约束、模型权限及独立实现要求 |
| [World Model](architecture/WORLD_MODEL.md)／[Execution](architecture/EXECUTION.md) | 已迁移领域架构、正式执行职责 |
| [Perception](architecture/PERCEPTION.md)／[Cognition](architecture/COGNITION.md) | 获准感知与独立认知 |
| [Persistence](architecture/PERSISTENCE.md) | 保存、重建及分支职责 |
| [World Simulation](architecture/WORLD_SIMULATION.md) | 模拟与独立 LOD 设计边界 |
| [Interaction and Presentation](architecture/INTERACTION_AND_PRESENTATION.md)／[Safety and Norms](architecture/SAFETY_AND_NORMS.md) | 交互展示与安全／世界规范的职责分离 |
| [Memory Design](MEMORY_DESIGN.md)／[Social Causal Design](SOCIAL_CAUSAL_DESIGN.md) | 记忆、社会证据与主观解释治理 |

领域文档保留各自批准状态与实施限制。本文提供统一审查语言，不转移规范所有权。
