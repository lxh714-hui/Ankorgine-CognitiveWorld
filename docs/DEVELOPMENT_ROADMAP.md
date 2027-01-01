# CognitiveWorld Development Roadmap

> Current-state clarification (2026-10-25): B1+B2 are archived in
> `e1d215a98108dd0df3b493b231e430db6affaa26`; B3, including trusted source
> binding, is archived in `662d38ac347aabb4c1525edae4d4af5337b2ce9d`.
> See [current milestone status](REPOSITORY_STATUS.md#current-milestone-status-2026-10-25)
> for the development/release distinction and historical test provenance.
> Narrow actor-result Observation and consumption proofs now exist; generalized
> cross-domain evidence, the sample-count producer/authorization contract and
> typed cognitive revision do not. Generalized evidence and B4 remain NO-GO;
> B5 has no independently approved definition. Candidate schemas/purposes,
> cognition v6 and E1/E2/E3/S/T remain unapproved proposals, not roadmap stages.
> This clarification does not renumber, reorder or reprioritize existing work.


## Contextual interaction and bounded investigation (design consensus; implementation not approved)

The [approved interaction direction](architecture/INTERACTION_AND_PRESENTATION.md#arch-source-10) keeps unrestricted free-text expression alongside grounded clickable narrative objects, shortcuts and suggestions. Default clicks express attention -> minimum justified supported adjustment, if any -> observation -> verified feedback, not implicit turning or manipulation. Manner-sensitive attention/gaze/head/body/approach distinctions, time/exposure consequences and supported perceptual detail need review; no new orientation or concealment mechanics are claimed. All forms retain the existing interpretation, decision, Resolution and EventProcessor boundaries where applicable; there is no new UI execution authority.

Future player-goal investigation may span scenes/time with strictly bounded low-risk reversible rounds, progress reports and player-controlled continuation. Counts (including a possible 2–3-step experiment), risk classification, early pause conditions, interruption and continuation semantics still need design; major clues, contradiction, rising risk, authority boundaries, irreversible choices, missing evidence and completion return control early. Current Agent turns/stepwise components do not establish this end-to-end workflow or durable goal/task recovery.

This is a dependency note, not a new milestone or implementation schedule. Review target grounding and attention/observation support before execution automation; preserve the separate potential-world determination/acceptance decision below. No shared LOD coordinator, general executor, automatic Agent, API/schema or persistence guarantee is authorized. Existing B4/sample-count boundaries and milestone numbering remain unchanged.

## LOD modeling and potential-world design decisions (documentation only)

The [Candidate models](architecture/PERCEPTION.md#arch-source-114), [visual eligibility and quality](architecture/PERCEPTION.md#arch-source-115), [auditory propagation and detection](architecture/PERCEPTION.md#arch-source-116), [mathematical review and open decisions](architecture/PERCEPTION.md#arch-source-117) and [NPC reference-policy deviation models](SOCIAL_CAUSAL_DESIGN.md#reference-policy-deviation-candidate-mathematics-not-a-production-classifier) remain uncalibrated candidates. Review intended use (quality proxy, probability or other output), reference policy, data, units, model bounds, parameter calibration and adversarial acceptance before any production approval. This does not freeze interfaces or add a classifier, sensory model or shared allocator.

The maintainer-selected [Expansion direction](architecture/WORLD_MODEL.md#arch-source-119), [commitment and materialization](architecture/WORLD_MODEL.md#arch-source-120), [topology and local geometry](architecture/WORLD_MODEL.md#arch-source-121), [seed, identity and Timeline continuity](architecture/WORLD_MODEL.md#arch-source-122) is a design direction only. The next design task is **potential-world determination and structure acceptance boundaries**: distinguish existence fixed/details unknown, partly undetermined but constrained content, and undetermined existence; decide permitted generation and the conditions making a possibility a fact on one Timeline. EventProcessor versus another compatible admission mechanism remains undecided. Seed reproducibility, accepted identity/provenance, materialization, ancestor inheritance and exact recovery must not be assumed from current narrow content installation.

Shared budget scope, cost, fairness and recovery semantics remain separate open decisions. Existing milestone numbers/dependencies and B4/sample-count NO-GO status are unchanged; this entry creates no new milestone or implementation schedule and reports no test execution.

## B3 local scoped implementation (2026-10-24)

The local [B3 contract](DATA_CONTRACTS.md#b3-immutable-expectation-and-authoritative-result-association)
implements immutable execution-before expectation capture and committed-result
association for signed physical-action Runtime compositions. Existing NPC and
player paths share the guarded boundary while preserving absent player
expectations. Recovery is checkpoint-only; incomplete restored Attempts are not
automatically resumed. No typed expectation projector, general semantic
comparison, B4 revision, learning or durable pending journal is supplied.
The [source-integrity correction](DATA_CONTRACTS.md#trusted-action-expectation-source-binding-v1)
adds independently signed entry provenance in the existing Store, referenced by
the final Attempt. It closes coordinated origin/content/time claim suppression;
v5 checkpoints retain the source, while unbound v4 B3 history fails ambiguous.


## B2 scoped L1 identity and proof milestone (2026-10-24)

The local B2 implementation establishes the default immutable owner/Timeline/
Observation consumption instance, original L1 acceptance tick, and a separate
instance-bound v2 proof for B1's private locked-door failure. Acceptance and
proof completion share Runtime fencing; post-L1 failures freeze writes/capture.
Published-checkpoint verification, cold-resume ambiguity denial and exact
ancestor-checkpoint record membership preserve branch isolation. This is a
narrow evidence milestone, not general learning, independent re-consumption,
uncheckpointed recovery, B3 expectation persistence or B4 cognitive revision.
Legacy v1 proofs and outer save identities are unchanged. See the
[B2 contract](DATA_CONTRACTS.md#b2-durable-l1-identity-and-instance-bound-proof)
and [local verification record](REPOSITORY_STATUS.md) for scope and evidence.


本文是阶段状态与后续依赖顺序的统一索引。整体产品架构及长期不变量以 [ARCHITECTURE.md](ARCHITECTURE.md) 为准；数据边界以 [DATA_CONTRACTS.md](DATA_CONTRACTS.md) 为准。Phase 编号保留历史，不因跨阶段增量而重编号或重复开任务。

## 当前核验基线（2026-10-24）

> Historical baseline: the HEAD, uncommitted-work statements, test results and missing-capability claims in this dated section describe that inspection. Later narrow B1/B2/B3 milestones supersede the relevant absences; use the [current status](REPOSITORY_STATUS.md#current-milestone-status-2026-10-25) for present blockers. No historical result is rewritten here.

基础原则以已跟踪的 [Core Doctrine](COGNITIVEWORLD_CORE_DOCTRINE.md) 为准；具体架构与数据权限仍分别由 ARCHITECTURE 和 DATA_CONTRACTS 规定。当前分支 `main`、HEAD `c493f6e7eb153cdccdcdfd18069d0ffd326dce4c`，本轮目录展示与测试调整尚未提交。`v1.0` 和 `v1.0-mvp` 均未改变。

当前样例为《灰域之外》：序章只提供世界设定，环境信息通过主动观察取得；底层仍是已安装的门与已知通道机制。用于既有存档的内部兼容定义不作为另一款世界宣传。2026-10-24 在目标仓库执行 `py -3.14 -m pytest -q -rs`：**1,348 passed、9 skipped、0 failed、0 errors，77.43 秒，退出码 0**，Python 3.14.7 / pytest 9.1.1。详见 [当前状态及跳过原因](REPOSITORY_STATUS.md#current-audited-worktree-2026-10-24)。

有限锁门失败反馈及其签名恢复已实现，但不等于 actor 已获知结果或通用 Belief／Memory 学习。通用可恢复执行反馈仍缺少获准的结果观察、对应消费证明及执行记录／修订契约；本任务不实现这些能力。三层空间表示、独立 LOD 轴与更广义的物理／社会机制保持各自原有的已批准或待设计状态，不标记为已实现。

现有 `ANCHOR-M2-01` 和 `ANCHOR-M3-01/02` 的一般交互、真实模型及可见桌面验收边界仍开放；通过离屏自动化不关闭这些事项。以下日期、旧提交、测试总数及“本轮”说明均保留为对应历史工作的证据，不是本次 HEAD 的最新结果；本次不调整既有任务编号、优先级或实现顺序。

## 历史基线（2026-10-22；已提交源码的文档同步）

`579fcbb` 包含独立 Anchor 桌面包、两套验证后的世界包、真实宿主与后台输入协调、有限的授权目标/澄清/只读查看契约、正式门与通道裁定、薄展示、显式 Scenario 状态编解码及原 Timeline 的可信冷启动首发。自动化测试存在，普通可见桌面产品验收仍开放。最新 `1251 passed, 9 skipped` 仅是负责人提供的提交前全量数字；仓库中未发现可核对的原始输出或退出码，本次不运行 pytest，不能作为当前 HEAD 的新验收。具体证据分层见 [REPOSITORY_STATUS.md](REPOSITORY_STATUS.md)。

行为反馈 v0.3b 已纳入签名 SnapshotBundle v2；v0.4 的确定性对照测试证明反馈能改变正式候选评分和有限门领域中的最终选择。NPC-to-NPC v0.1 是显式 Provider 驱动的窄投递/接收者认知切片。RestoreCoordinator、SaveManager、时间线感知 EventHistory 与同目录跨进程资源租约已有实现和历史验收记录；这不等于任意宿主完整恢复、跨主机协调或断电事务保证。

P1-1（事件故障与认知提交竞争）历史报告为 933 passed、8 skipped；P1-2（存档暂存与跨进程 GC 竞争）历史报告为 936 passed、8 skipped。ARCH-001–005 均有针对性修复记录。上述数字与标签是先前验收记录，不是本次运行结果；本次仅进行文档归并，没有运行测试。细节及剩余边界见 [REPOSITORY_STATUS.md](REPOSITORY_STATUS.md)。

## 状态标签

- **IMPLEMENTED**：当前仓库存在可调用实现。
- **TESTED**：当前本地测试实际验证了所述路径；测试通过不等于通用能力或安全有效性证明。
- **PARTIAL**：有限领域或适配范围已实现。
- **NOT VALIDATED**：缺少真实运行环境、真实 Provider 或充分对抗验证。
- **PLANNED**：未来设计，不能作为现有生产能力描述。

## Cross-domain capability matrix

The status distinguishes committed code and reviewed test coverage from a fresh execution result. Historical phase rows below retain their original scope; this documentation sync does not rerun tests.

| Capability | Current status | Evidence and limit |
|---|---|---|
| Autonomous action, AgentDecision and candidate scoring | 已实现且有确定性测试覆盖 | decision/agent_decision.py; tests/test_autonomous_world_runner.py. Bounded candidates and policies, not general planning. Current candidate parsing now restricts model-proposed target references to the owner-observed situation; the focused tests for this addition are written but not run in the current turn. |
| BehaviorFeedback v0.4 | 已实现且有确定性测试覆盖 | decision/behavior_feedback.py; tests/test_autonomous_world_runner.py; tests/test_save_restore_end_to_end.py. Trusted locked-door failures can change final choice; not general learning. |
| NPC-to-NPC Social Interaction v0.1 | 仅有部分纵向切片 | dialogue/npc.py; tests/test_npc_social_interaction.py. Explicit candidate provider, recipient L1 and governed existing-Belief review; no background conversation or general social causality. |
| Belief, Goal, Memory and SelfModel governance | 已实现且有确定性测试覆盖 | cognition/update_apply.py, cognition/validation.py, memory/memory_persistence.py; related cognition and Memory fence tests. Semantics remain bounded; Personality evolution is not open. |
| Attempt → Resolution → EventFactory → EventProcessor | 已实现且有生产路径证据 | resolution/, event/processor.py, core/world_state.py; tests/test_event_processor.py, tests/test_event_reliability.py. Supported physical effects remain domain-limited. |
| Raw input classification, clarification and read-only observation (D3.3.1 / ANCHOR-M2-01) | IMPLEMENTED NARROW / MODEL QUALITY PARTIAL | `PlayerActionService.submit_input` separates ACTION, OBSERVE, UNPARSEABLE and CLARIFICATION_REQUIRED. Request-local handles come only from authorized Observations; the service revalidates handle/method/Runtime before an action. A process-local pending clarification can continue the original request, while a read-only result uses Presentation without a World Event. Provider failure remains unavailable, not player error. Deterministic two-world tests exist; reliable general-language and visible desktop acceptance remain open. |
| No-result narrative fallback | IMPLEMENTED NARROW / SEMANTIC QUALITY NOT VALIDATED | Optional bounded generation/review follows an unresolved or unparseable result and uses a separate display-only channel. Failure returns a recovery signal. Model review is no general factuality guarantee, and the optional cold-humor tone is not a tested action-feedback subsystem. |
| RuntimeWriteFence and fault isolation | 已实现且有确定性测试覆盖 | runtime/write_fence.py; tests/test_event_cognition_fault_race.py. Coordinated in-process writes are protected; arbitrary code outside the fence is not sandboxed. |
| SaveManager, signed snapshots and RestoreCoordinator | IMPLEMENTED NARROW / PRODUCT ACCEPTANCE PENDING | SaveManager and in-process RestoreCoordinator retain their signed fork/restore path. `stage_cold_resume` and `ColdRuntimePublisher` separately verify and publish an original-Timeline Runtime without an active parent. Explicit content codec and independent-process tests cover the desktop host; ordinary visible Windows save/exit/restart/restore and power-loss guarantees remain unverified. |
| Timeline fork and parent/child isolation | 仅有部分纵向切片 | core/timeline.py, event/history.py; save/restore tests. Immutable verified ancestry and local suffix exist; timeline deletion and universal host-state recovery do not. |
| InteractionStateAggregator and open-ended context | 已实现且有确定性测试覆盖 | resolution/interaction_context.py; tests/test_interaction_state_aggregation.py. Attempt-scoped projection exists; general effects do not. |
| Installed physical adjudication | 仅有部分纵向切片 | resolution/ door/passage policies; tests/test_physical_effect_proposals.py, tests/test_causal_resolution.py. Door and typed passage only; no general material or multi-body engine. |
| Event Tree lazy candidate exploration, pruning and budgets | 仅有部分纵向切片 | decision/event_tree.py; tests/test_event_tree.py. Candidate diagnostics only, not hypothetical WorldState or continuous outcome propagation. |
| Cognitive LOD | 仅有架构设计或未来规划 | Architecture/engineering design only; no complete dynamic global reasoning-budget scheduler established. |
| Hybrid associative Memory retrieval | **PARTIAL / TESTED NARROW SLICES** | The authorized-ID-scoped lexical baseline remains. An optional per-query semantic channel uses a host-injected embedding strategy over at most 64 authorized Memory IDs, with canonical Store rechecks and lexical fallback; an optional host-injected local Ollama `/api/embed` adapter is supplied, but no model is enabled by default and real-model quality remains unvalidated. AgentTurn also uses a derived Event→Memory locator only from trusted, current L1-consumed Observation anchors bound to the Runtime's fully verified EventHistory and issuing Runtime session/restore generation. Natural-language Event-anchor extraction, temporal/entity/causal channels, spreading activation, evidence-aware general reranking, and a global compute-budget coordinator remain unimplemented. See the staged plan below. |
| Hybrid physical engine and three-axis adaptive LOD | **PLANNED / ARCHITECTURE APPROVED** | Canonical world coordinates, subject-local projections, cognitive LOD, perceptual LOD, and physical-computation LOD are explicitly separated. No general 3D frame service, collision solver, material response model, or shared budget coordinator is implemented. |
| Narrative Pressure and Conflict & Opportunity Scheduler | 基础设施或接口已存在，但通用能力尚未完成 | runtime/conflict_opportunity.py; tests/test_conflict_opportunity_scheduler.py. Bounded owner-local attention and typed Goal projection exist; general narrative pressure and resource-capacity simulation do not. |
| Isolated hypothetical-world simulation | 仅有架构设计或未来规划 | Event Tree does not own hypothetical WorldState/EventHistory, continuous causal rollout, or value propagation. |
| Third-party worlds and mods | 基础设施或接口已存在，但通用能力尚未完成 | content/ and runtime content installation tests. Reusable content validation/install slices exist; stable plugin ABI, capability isolation and migration lifecycle remain incomplete. |

## Hybrid associative retrieval — narrow semantic and Event-anchored slices implemented; broader design approved

The existing 12.2 lexical path remains the baseline. The Event-anchored locator is connected to `AgentTurn`, and an optional semantic candidate strategy can be injected through its existing `CognitionContext` retrieval path. No Event IDs are extracted from natural language. The broader hybrid direction should continue only through separately reviewable stages; each stage requires its own task scope and tests:

1. **Recall baseline — completed for the current lexical corpus:** the fixed evaluation suite records Recall@K/MRR for its labeled queries and tracks no-answer, owner scope, candidate scans, canonical reads, and result count. It remains a small artificial corpus, not a general quality claim.
2. **Minimal derived Event index — narrow slice implemented:** `MemoryEventIndex` rebuilds Event→Memory locators from authorized Character-linked canonical Memory and fully verified Runtime EventHistory. AgentTurn consumes only current L1 Observation anchors whose Event, evidence, and Timeline match. Deterministic rebuild, canonical Store rechecks, owner/Character isolation, lexical fallback, stale-history/index rejection, and no-write behavior have targeted coverage. Alias discovery and general entity/semantic graph links are not implemented.
2a. **Minimal semantic candidate channel — narrow slice implemented:** A replaceable embedding strategy ranks a query-local authorized Memory subset; lexical order is preserved, and similarity only fills unused slots before the separately verified Event channel. Timeout/invalid-vector failures degrade to lexical retrieval. The fixed corpus uses unchanged gold labels, permissions and top-five budget; a deterministic provider demonstrates one configured synonym recovery, not general semantic quality. An optional local Ollama `/api/embed` transport exists, but no model is enabled by default and real-model quality is not accepted. No persistent vector database, global read budget or general AgentTurn UI scheduling is included.
3. **Bounded associative propagation:** add query-local activation with explicit hop/fan-out/candidate/compute limits and separate causal versus semantic traversal. Test loop suppression, temporal/directional causal constraints, and that semantic paths only add candidates.
4. **Candidate fusion:** merge and deduplicate direct lexical/entity, semantic, temporal/event, and association results while retaining source, time, path, authorization and evidence state; rerank without treating similarity/activation/importance as truth. Test paraphrases, temporal changes, conflicting experiences and evidence preservation.
5. **Bounded metacognitive follow-up:** allow a limited additional query plan only for explicit evidence gaps/conflicts or response needs. Test maximum rounds/candidates/budget, no-answer calibration, uncertainty on exhaustion, and no cognition writes.
6. **Independent evaluation gate:** expand index structure or scheduling only if evaluation demonstrates a material gain without unacceptable false-memory, evidence-completeness, permission, latency, or compute regressions.

The test set should include lexical misses recovered through an authorized association path, aliases/paraphrases, time-varying records, contradictory experiences, bounded multi-hop discovery, permission isolation, and no-answer queries. These are planned acceptance cases, not current test coverage. Exact decay equations and channel weights remain experimental until measured.

## 历史 Phase 实际交付

| 历史阶段 | 当前状态与真实边界 |
|---|---|
| 12.0（Presentation、可信 Event、Agent Perception、玩家输出与可靠性） | **IMPLEMENTED / PARTIAL**。建立 Event/Observation 来源检查、事件时点事实、窄可见性路径、Observation 幂等消费及 Presentation/Gateway 原型；另有仅对 `UNRESOLVED_ATTEMPT` 开放的独立叙事兜底通道。生产感知和展示规则仍有限；进程内凭据不抵御恶意同进程代码，缺少持久化恢复和完整 UI 发送端迁移。 |
| 12.1–12.2（五层认知上下文、记忆检索、有限元认知） | **IMPLEMENTED**。复用 owner-scoped cognition stores；DecisionContext 是递归不可变快照；MemoryRetriever 与 L5 反馈有预算、来源及所有权检查。不是通用记忆真实性判断或认知推理器。 |
| 12.3（个体情绪与动机） | **IMPLEMENTED / PARTIAL**。情绪评价、受治理状态更新、动机评估与决策调制接入现有认知数据。不是心理学验证模型，也没有校准的行为概率。 |
| 12.4（认知驱动开放式 Agent Decision） | **IMPLEMENTED / PARTIAL**。SituationAssessment、候选生成/评估/有限复核产出 ActionProposal。规则基线和可选候选 Provider 存在；Proposal 不裁定结果。开放式自然语言理解仍有限。 |
| 12.5A–12.5B（方法式因果裁定与逐步执行） | **IMPLEMENTED / PARTIAL**。保留 Attempt → Resolution → EventFactory → EventProcessor；确定性生产因果域目前为门操作与已知通道移动。其他对象、Agent 目标、社会互动及大部分物理方法仍 unresolved；不具备通用因果引擎。 |
| 12.5C–12.5D（Universal Safety、WorldNorms 与产品架构约束） | **IMPLEMENTED / NOT VALIDATED**。有运行时安全治理、结构化规范和公开投影；自动化模拟 Provider 测试不是实时模型效果验证。P0 语义安全仍未完成真实模型对抗评估、可信会话/属性的完整生产宿主接入，故不得标记为完整安全验收。 |
| 12.6（自主多 Agent Runtime） | **IMPLEMENTED / TESTED / PARTIAL**。AutonomousWorldRunner 复用真实 AgentTurn、AgentDecision、Safety、Resolution 和 EventProcessor；调度有界。行为候选来自 owner-scoped Percepts、Affordance 与 Goal。v0.1–v0.3a 建立可信锁门失败和反馈提交前置；v0.3b 将行为反馈纳入签名 SnapshotBundle v2；v0.4 测试证明反馈经生产决策入口调整评分并改变有限场景的最终选择。恢复对照验证同检查点选择一致、模拟时间衰减及分支隔离。该机制仍只覆盖受信锁门失败，不是通用学习；物理范围限门/通道，多步计划未由 Runner 自动调度。 |
| 12.6 行为反馈持久化与决策效果（v0.3a–v0.4） | **IMPLEMENTED / TESTED / PARTIAL**。v0.3a 建立 Attempt 来源与共享提交边界；v0.3b 增加签名快照组件、隔离重建和分叉隔离；v0.4 的确定性同上下文对照通过 AgentDecision 验证评分及选择差异。只支持受信锁门失败，语义泛化和通用行为学习未实现。 |
| 13（Reusable World Content） | **IMPLEMENTED / PARTIAL**。模板与实例分离，具备 Character/Location/Scenario 内容、引用校验和 EventSeed 机会契约。不是动态无限副本或通用内容世界生成系统。 |
| 14（LLM Content Generation Adapter） | **IMPLEMENTED / TESTED / PARTIAL**。结构化提案经限制、校验与 Registry/Instantiator；自动化验证使用 Fake Transport。真实模型的内容质量与安全效果未验证，模型提案不是事实。 |
| 15（Scenario Runtime Lifecycle） | **IMPLEMENTED / PARTIAL**。Scenario 实例可按受控生命周期进入/退出，EventSeed 通过授权观察产生机会提示。Scenario 不控制 NPC 行动；没有后台无限演化或通用剧情规划。 |
| 16（Runtime Content Installation） | **IMPLEMENTED / PARTIAL**。经验证内容可通过受控 EventProcessor 路径安装到现有 WorldState、认知 Stores、Registry。SaveManager/RestoreCoordinator 已为支持的存档恢复提供独立路径；这不使内容安装成为跨 Store 全局事务，也不提供任意宿主配置和所有并发场景的恢复保证。 |

## Phase 12–16 之后的跨阶段增量

这些增量是既有能力的后续接续，不是重复 Phase：

- **玩家输入到行动/澄清的纵向路径 — IMPLEMENTED NARROW / PARTIAL**：`submit_input` 通过有界解释 Provider 区分行动候选、无法解析、缺少必要信息及推理不可用。澄清问题与无结果旁白分别使用隔离展示类型；只有行动候选进入既有 Safety、授权目标、Resolution、EventProcessor 路径。目标只从玩家当前授权 Observation 校验。该切片不代表一般语言理解、任意语义正确性或 CWUI 生产接线；模型输出仍可能误导，展示隔离确保它本身没有世界写权限。
- **玩家言语到接收者 Agency — IMPLEMENTED / PARTIAL**：`PlayerDialogueService` 将 host-bound、同地点的玩家言语作为 `dialogue_input` 经 EventProcessor 记录，并只向指定注册接收者签发 Observation。接收者 L1 消费后，可由显式 Provider 提出回应候选，现有 AgentDecision 评估并选择；选中的 `dialogue_reply` 经受控 Event、定向 Observation 与 Presentation 投递。接受代理行动时 NPC 为 Attempt actor，原发送者为 initiator；拒绝、澄清和未决定不自动提交该行动。已运行一个本地 Ollama 合成闭环，但通用目标 grounding、自由语言改写、私有信息披露判定及一般语义质量仍未验收。独立的 opt-in Persuasion 现可受治理地修订接收者既有 Belief；Goal 说服尚未实现。
- **InteractionReference — IMPLEMENTED / PARTIAL**：明确 `object:{id}` / `agent:{id}` 地址并保留裸 object ID 兼容。namespace 不是授权或目标存在证明；AgentDecision 的模型候选目标现在必须精确引用该 Agent 当前观察到的 subject 或 affordance，避免候选模型凭空生成引用。该成员资格检查不做语义消歧、不证明目标存在/可达/有权限；Agent 目标的因果裁定、任意对象 grounding 尚未实现。
- **受控证据查询 — IMPLEMENTED / TESTED / PARTIAL**：`AuthorizedStateQuery` 只读当前 owner 已授权、来源可核验、在事件时点成立且匹配 Attempt 目标的 Observation facts；查询有预算和严格结构契约。它不读取完整 WorldState，不授权事实或结果。
- **最小交互单元动态状态聚合 — IMPLEMENTED / TESTED / PARTIAL**：`InteractionStateAggregator` 按一次 Attempt、目标引用和 clock-issued tick 临时构建物理视图；通过 WorldState 定向读取 actor、位置、能力、自有工具和一个 typed 环境目标，并将 attempt fingerprint、read-source refs 与未知字段绑定到 `CausalWorldContext`。`MethodBasedResolutionEngine` 已使用该物理视图，所以现有门/通道裁定经过聚合边界。可选认知视图只通过同 owner 的 `AuthorizedStateQuery` 返回该角色已有的可信 Observation facts，最多查询现有预算内的目标并保留 Event/Observation 来源。没有缓存、Store 或写权限。当前物理领域仍只有门与已知通道；认知视图不读取 Belief/Goal/Memory/Emotion，也不属于 Cognitive Causality。
- **Cognitive Causality — IMPLEMENTED / TESTED / PARTIAL**：既有 Belief 复核保持原有 opt-in Ollama/Provider 路径。新增的 SelfModel 最小演化需由宿主显式向 `SimulationRuntime` 或 `AgentTurn` 注入 `SelfModelReviewProvider`；它使用该 owner 本回合新经 L1 消费的可信 Observation 与现有 self-belief 快照，提议一条带来源、标记 tentative 的自我认识，经 `CognitiveUpdateValidator` / `CognitiveUpdateApplier` 更新 canonical SelfModelStore，并进入后续 DecisionContext。Ollama 适配器复用 Dialogue 的 loopback-only transport，但须显式构造和注入；没有自动选择端点或外发。Fake Provider 验证生产路径，真实模型语义质量未验收。Personality 稳定特征暂未开放演化；Goal/Memory/Emotion 路径保持各自现有治理。仍非通用心理或认知因果引擎。
- **Attempt-bound Physical Effect Proposal — IMPLEMENTED / TESTED / PARTIAL**：门与已知通道策略以不可变 `PhysicalEffectProposal` 表达变化，并绑定 Attempt 指纹、目标、可信时点、集合级读位置、逐槽读取指纹/来源及已验证/未知条件。EventProcessor 在提交前复核槽位当前值，并在有来源 Event ID 时核验 EventHistory 和处理回执。WorldState 只记录最近改变槽位的 Event，不重建完整历史；支持的真实效果仍仅为门操作和已知通道移动，不是通用物理因果引擎。
- **开放式物理效果语义提议 — IMPLEMENTED / TESTED / PARTIAL**：可显式注入的本地 Ollama 适配器从单次 Attempt 与狭窄物理视图提议多参与者关系及开放式可能效果。`SupportedPhysicalEffectTranslator` 将语义提议交给已安装的状态转变规则复核，并对缺失的状态或转变契约给出诊断；它不把自由文本转换为 WorldUpdate。当前只有单目标门/通道状态转变能独立确认并形成 `PhysicalEffectProposal`，其效果标签不是模型输出的封闭全集。合成真实模型测试已通过门效果提议到 EventProcessor 的受控路径；通用目标 grounding、投掷/碰撞/伤害、跨实体效果和实时广泛语义质量仍未实现或验收。未来新增效果须先具备可信状态、关系与合法处理器，不按动作名堆砌规则。
- **本地候选—证据复核生产闭环 — IMPLEMENTED / TESTED**：`SimulationRuntime` 为每个 canonical `AgentDecision` 回合临时绑定该 owner 的查询服务、当前 cognition context 和模拟时点；复核读取已进入该 Agent L1 的具体 fact ID，再将有界证据影响候选评分/不确定性并进入 ActionProposal。默认 Provider 是纯本地确定性适配器，不调用外部 LLM。复核不写世界，Resolution/EventProcessor 权威不变。该生产接线已完成，不重复安排开发。
- **Event Tree 候选探索深化 — IMPLEMENTED / TESTED / PARTIAL**：canonical `AgentDecision` 的已评估候选被 `EventTreeExplorer` 惰性组织为 owner/source-linked 分支，`SimulationRuntime` 按本 Agent 与可信 tick 记录不可变诊断快照并核对 Scheduler 发现 ID。每回合最多四个分支；可选 Provider 每父节点至多一次、每树至多两次调用、每次至多两个候选，先整批校验再加入，等价候选去重，预算与失败原因留痕。新提议始终未评估，扩展状态不表示因果结果。当前仅有候选探索，不模拟隔离假设状态、因果效果或连续后果；无 EventTree Store、真实模型提议器或默认外部 Provider 配置。
- **Conflict & Opportunity Scheduler — IMPLEMENTED / PARTIAL**：`SimulationRuntime` 在 canonical AgentDecision 的 owner-scoped SituationAssessment 与现有候选生成后调用有界调度器。包括：owner-local Motivation goal-tension 与已观察 Affordance 机会；以及本轮新增的受控 Cross-Agent Goal 投影，仅读取注册 Agent 各自 linked canonical active Goals 上显式的 `GoalResourceDemand`，并核验 `object:{id}` Entity 身份槽位及来源。跨 Agent finding 按 supported exclusive-use/same-scope、potential incomplete scope、shared-target-only 区分；每个 Agent 只收到自己的 Goal ID 和摘要来源，不得到对方 Goal 文本或私有认知。候选保留 typed source refs、不确定性、重要性/相关性和进程内生命周期；重复发现稳定去重，连续缺席后转 dormant。关注项只以有界 `scheduler_relevance` 影响当前 Agent 已有且关联本地 Goal 的候选，并在 ActionProposal trace/Event Tree 分支保留引用；不替 Agency 选择行动，不写入世界或认知 Store。可选分析 Provider 仍由宿主显式注入且只处理 owner-local 输入；默认不调用外部模型。尚无通用资源容量/持有状态模型、广义关系冲突发现、持久化生命周期、Timeline restore fencing 或实时 LLM 冲突语义验收；这不是通用冲突理解器。
- **Proactive World Expansion — IMPLEMENTED / PARTIAL**：`SimulationRuntime` 可显式装配扩展协调器。当前 tick 内由同一 owner-scoped Scheduler 签发、且关联 Agent Event 已通过 EventProcessor 的发现信号才进入 `ContentNeedPolicy`；该策略可以返回 no-need。显式注入的 generator factory 复用 Phase 14 `ContentGenerator`/`GenerationProposal`，随后经共享 Validator、Registry、Instantiator、RuntimeContentInstaller 和已装配 ScenarioLifecycle。单 tick 最多安装一个 Scenario；同一发现映射到稳定实例身份，完整相同模板可复用，不同定义的 ID 冲突被拒绝，pending 安装不重放。集成测试使用本地固定提案适配器，实际走 Runtime 到 EventProcessor 安装与 ScenarioLifecycle 进入观察路径。当前无默认 need policy/Provider，也无实时 LLM 调用或外部数据发送；信号来源仍限 owner-local Goal tension/观察机会，不是跨 Agent 世界需求检测。重要人物与普通 NPC 认知资源尚未分级。
- **Entity State + Open-Ended Causality — PLANNED**：文档记录状态反穷举、Effect/Source/Interaction、语言无关 Attempt、目标 grounding、物理与认知/生理因果域等方向。当前没有通用 Entity state-effect schema 或通用域裁定系统。
- **此前验证（Proactive World Expansion）**：主动扩展、内容安装、Scheduler、Event Tree、Scenario lifecycle 与内容生成定向测试 74 passed；全量 `tests/` 599 passed。该历史计数不代表本轮复验。
- **本轮验证（动态状态聚合）**：状态聚合、因果、受控查询、候选复核、Event/Scheduler/Content 与玩家纵向闭环定向测试 **96 passed**；全量 `tests/` **605 passed**。compileall 与 `git diff --check` 结果以本轮结束复验为准。未调用真实 LLM，也没有外部数据发送。

## 历史增量边界与验收事项（Anchor 集成前）

本节保留较早的状态聚合/内容扩展阶段记录；当前已提交产品状态以开头基线和 ANCHOR 任务表为准。不能从本节的“下一步”或旧测试计数推断当前桌面尚未接线。

最近完成的实现里程碑是**Attempt 绑定的动态状态聚合与物理效果提议最小切片**。已有门/通道裁定现将受控状态聚合形成的因果结果包装为不可变、Attempt/目标/时点/读取来源绑定的效果提议；它经过 Resolution 签发、EventFactory 来源封装及 EventProcessor 的再次状态校验后才提交。WorldState 现可为可寻址状态槽记录最近一次成功改变该槽的 Event ID，并通过 EventHistory 中完整 Event 与处理回执核验；初始化、未知或不可核验来源不会伪装成 Event 来源。这是有限的当前槽位来源追溯，不是完整事件溯源或因果重建。该切片没有新增物理状态领域，也没有将完整私有认知并入 Resolution。此前的 Proactive World Expansion 仍是 opt-in；未配置宿主策略/工厂时不生成内容。Event Tree 仍不包含隔离分支状态、连续因果传播或持久化。

下一步应先验收本轮扩展器在目标宿主中的需求策略与数据范围：定义可审查的 `ContentNeedPolicy` 装配来源，确认何种可信信号足以请求新增内容、何时复用已有 Scenario、以及宿主允许提供给本地/获批 Provider 的最小上下文。该工作不应重做已完成的 Runtime→Validator→Installer 接线。基于更广泛跨 Agent 资源/关系冲突的主动内容扩展、重要角色/轻量 NPC 资源分级、实时 LLM 主动创作仍是独立遗留项；当前内容扩展输入仍以既有 owner-scoped finding 为主。Fake Provider 仅验证结构、权限边界与数据流。

## 后续依赖顺序

### 可恢复时间线与存档（PARTIAL，跨域基础依赖）

**已完成基础前置切片（不等于 Save/Restore 完成）**：在显式注入 `PersistenceTrust` 时，EventProcessor 可为成功提交的 Event 产生版本化、带签名的处理凭据；WorldState 可导出规范状态与逐槽位来源的签名快照，并在隔离对象中验证恢复 EventHistory/WorldState。验证失败不会发布恢复对象。未配置持久化信任者的既有运行保持原有行为，相关历史不能导出为可信快照。

**统一认知快照覆盖核验（IMPLEMENTED / PARTIAL）**：`CognitiveStateSnapshot` v3 从 Runtime 的 canonical AgentRegistry 取得预期 Agent/Character 清单，并在 `RuntimeWriteFence.snapshot_scope()` 与独立的 `AgentRegistry.snapshot_scope()` 同时持有期间核对精确 CognitionContext 覆盖、身份对应和六类规范 Store。隔离重建还要求宿主提供独立预期清单并重新核验；未提供时失败关闭。v2 reader 保留旧字段编码和 v2 签名用途，v3 使用独立 purpose；Memory/v2 provenance 随认知组件摘要及签名覆盖。Registry 锁与 Runtime 写栅栏分离，直接私有字段写入可绕过；快照只声明该受控范围内的完整性。状态版本是内容摘要，不是单调 revision；EventHistory ID 存在不证明 Event 处理真实性。Windows 当前用户 DPAPI 信任根实现可显式初始化和打开，但没有默认初始化；生产真实性只在宿主正确 provision/open 该根时成立。重建不切换活动 Runtime，WorkingMemory/DecisionContext/观察输入/诊断数据排除；这不是全量认知存档或时间线恢复。

**持久化信任根与跨文件清单（IMPLEMENTED / PARTIAL）**：本地 Windows 可显式创建 DPAPI 当前用户保护的 HMAC key ring，签名内含格式版本、算法、key ID 与用途；可轮换并保留旧验证键，显式撤销后旧凭据拒绝。WorldState 检查点 v3 将 Timeline 与 tick 纳入签名；Event 处理凭据 v2 签入实际所属 Timeline；`SnapshotBundleManifest` 绑定 WorldState、认知快照字节摘要、共享 tick/Timeline、Agent 清单摘要及 Event 链头，并在隔离验证阶段重验组件。真实 DPAPI 与跨进程验收已在本机完成；DPAPI 不抵御同用户恶意进程，不支持自动跨设备迁移。HMAC 是共享密钥信任，不是不可否认签名。生产 root 仍须由宿主显式初始化、打开、备份和运维。

**SaveManager & Save Lifecycle（IMPLEMENTED / PARTIAL）**：新增基于真实 RuntimeWriteFence/AgentRegistry 捕获的统一 WorldState、六类认知 Store 与 SnapshotBundle；保存的签名目录记录 Save_ID、Timeline、tick、Runtime session/generation、bundle 摘要、Event 链头/ID、fork checkpoint 和资源依赖。内容寻址不可变资源由 HMAC 签名目录作为单一逻辑提交点引用；事务日志可在重开时根据目录提交点将未完成事务标为提交或中止并清理 orphan staging/blob。自动存档默认保留 5 项且仅淘汰自动项；快速存档为独立单槽替换；手动项只能明确创建、替换和删除。依赖计数从签名目录重建，子存档保留祖先资源闭包，同目录管理器及独立进程通过签名租约清单与 OS 文件锁保护 staged/活动 Runtime 资源；GC 只回收无目录或租约引用的数据。`load_verified → stage_restore → RestoreCoordinator` 继续使用既有签名验证、隔离重建和活动发布权威。真实 DPAPI 合成门领域测试现已覆盖独立子进程重开父/子存档、删除父槽后保留祖先、恢复后 AgentTurn 和新 Event；还测试迟到候选拒绝及同进程多管理器租约/GC。没有证明所有断电/文件系统故障下的耐久性，仍未验收跨宿主活动 Runtime 租约。Anchor 后续已接入窄范围真实存档 UI 和原 Timeline 冷启动恢复；时间线删除、任意宿主配置/调度队列恢复、普通可见桌面产品闭环验收及断电级耐久性仍未完成。

**BehaviorFeedback persistence v0.3b（IMPLEMENTED / PARTIAL）**：SnapshotBundle v2 将版本化 `BehaviorFeedbackSnapshot` 精确字节摘要纳入签名清单；SaveManager 在 Runtime 写入屏障内捕获反馈并将其作为内容寻址依赖保存。隔离恢复按 EventHistory 验证失败 Event 的签名 Attempt 来源，并将每个反馈条件重新绑定到受信 EventProcessor Observation 证据。旧 Bundle v1 被显式标记 `legacy_not_captured` 并恢复空反馈，不把缺失解释为从未失败。当前仅支持已确认的锁门失败证据；泛化失败类型尚不支持。此切片仍依赖显式配置的持久化信任根。

**运行时失效切片**：`SimulationRuntime` 现有进程内 `RuntimeWriteFence`，以独立 session 与 restore generation 捕获每步许可；EventProcessor、Belief/Goal/SelfModel canonical update Store 边界、Emotion container 最终边界，以及绑定后的 MemoryPersistence/MemoryStore commit 边界在最终提交时持同一锁校验。Memory proposal/request 保留来源许可；PlayerDialogueService 在 L1/provider 前捕获 EventProcessor fence。Personality 没有生产演化路径，Runtime 绑定后其旧 `update` API fail-closed，不代表实现 Personality evolution。冻结推进代次并阻止新步骤；解冻只允许新许可。此功能仍不覆盖私有字段直写、未绑定的独立 MemoryPersistence、脱离操作上下文的初始化写入、自定义丢弃 Task Context 的回调和跨进程代次，也不是完整 Context Freeze。

**ARCH-003 跨进程租约修复（IMPLEMENTED / PARTIAL）**：同目录 SaveManager 现以签名资源清单和运行时持有的 OS 文件锁保护 staged/active Runtime 祖先资源；目录原有跨进程锁使租约发布、签名目录读取、引用重建和 GC 串行。进程退出后的解锁记录可清理，记录损坏或锁状态不明则保留资源并拒绝危险 GC。独立进程测试覆盖父槽删除、持有者退出、并发目录操作和中断事务重开。本机制不提供跨宿主锁、断电级持久事务或所有宿主后台任务生命周期保证。

**仍待实现**：任意宿主的 root provision/安装规范、密钥备份与灾难恢复操作规程（Anchor 本地宿主已有 open/initialize，不等于运维验收）；完整宿主任务冻结与跨进程旧任务隔离；持久化宿主配置、Observation、调度队列与后台任务状态；timeline 删除与通用产品级 Save/Restore 闭环；断电级文件系统耐久性验证及更广泛的并发验收。真实 DPAPI SaveManager 在合成门领域已完成独立子进程重开、分叉恢复和继续运行测试；这不证明未纳入快照的宿主服务能恢复。Fake signer 不能代替生产密钥管理。完整契约见 `DATA_CONTRACTS.md`。

这项基础设施可与社交因果设计并行推进，但跨进程社会关系、认知和事件生命周期的连续性验收依赖恢复机制。社交因果本身的设计前置条件是可信且带来源的关系/同意上下文、owner-scoped cognition、Agent 自主选择，以及关系效果进入 Resolution/EventProcessor 的明确边界；它不能因缺少存档而被安全层或场景层替代。

### Evidence-Grounded Target Grounding & Causal Advice：已有窄基础，通用部分待续

Anchor 已有授权 Observation 候选句柄、已安装方法适配、有限澄清恢复和只读查看。本节保留的一般证据/因果建议目标归入 `POST-MVP-01` 的信息治理及 `POST-MVP-02` 的未决候选处理，不再建立第二份相同任务清单；不能把现有窄接口描述成通用查询规划器。

**前置依赖**：InteractionReference、owner-scoped Observation 查询、Attempt-bound aggregation 和 Runtime 候选复核（当前本地部分已实现）；另需受信宿主的数据发送策略或完全本地模型 Provider（尚未决定）。下一步是目标歧义消解与查询建议的受控集成，不重做本轮状态聚合或已有候选复核接线。

**目标**：让模型或语义 Provider 基于角色已知信息提出目标解析、缺失证据和因果解释建议；由程序按当前角色权限查询有限证据，再将经核验的建议提供给既有候选评估/Resolution policy。任何建议都不能成为确认结果。

**测试**：未知/歧义目标保留 unresolved；私有/未观察事实不送入分析 Provider；证据引用必须可核验；目标、Actor、上下文改变使旧结果失效；Provider 离线和超时安全降级；无意外 Event/WorldState 写入；门/通道与玩家链回归。

**不包含**：重做本地候选—证据复核闭环或 Attempt 状态聚合；创建新 WorldState/查询规划器/Event Tree；让 LLM 生成 ResolutionDecision 或提交 Event；宣称通用物理推理。

### 后续能力与依赖关系

### Dialogue Response & Social Agency — IMPLEMENTED / PARTIAL

**已实现**：`PlayerDialogueService` 可在正常接收者回合中从显式 Provider 生成回应候选；配置 `COGNITIVEWORLD_DIALOGUE_PROVIDER=ollama` 与 `COGNITIVEWORLD_OLLAMA_MODEL` 后，会装配 loopback-only Ollama 候选生成器。候选只使用接收者 owner-scoped、已授权的 SituationAssessment；程序本地绑定 owner、来源和允许目标。`AgentDecision` 仍进行评分、复核与选择。选中接受行动才进入 NPC actor / 原发起者 initiator 的 Safety → Attempt → Resolution 链；已选回应经既有 `dialogue_reply` Event、定向 Observation、Presentation 与 Gateway 投递。真实本地 `qwen2.5:7b` 合成场景验收已运行通过。

**边界 / 后续验收**：Ollama 未配置时不发请求、不生成固定回复；Provider/JSON/schema/权限/网络失败不会造回复或世界效果。仅接受 HTTP loopback，socket 固定到已验证 IP 并拒绝重定向，无云端回退。Fake Provider 覆盖契约与失败路径，真实本地测试只证明一个端到端数据路径，不证明一般语义质量、私有信息披露检测或通用社会因果。自由语言改写、人物语言风格、持久对话会话和外部聊天适配仍未实现。

1. **Event Tree 隔离分支状态与连续推演（PLANNED）**：现有候选树切片已完成。下一步需要版本化、只读分支状态视图和受控效果推演契约，明确分支身份、来源、冲突检测、合并/丢弃及预算；不能复制 EventProcessor 后回滚，也不能把假设写入真实 EventHistory/Stores。只有建立隔离状态语义后，才可称为未来世界模拟。
2. **目标 grounding、实时 LLM 证据/分支建议（PLANNED / 授权依赖）**：复用现有 Candidate、ActionProposal、EvidenceReview 和 Provider transport。需先批准本地/远程端点及数据范围，再做输入最小化、来源引用、预算、输出验证和不确定降级。不得让模型授权查询、评价事实真伪或提交 Event。
3. **Proactive expansion demand quality and host acceptance（PARTIAL）**：Runtime 接线与受控安装已实现；后续需为目标宿主建立可审查的需求策略和最小必要上下文，评估何时真正需要新人物/场景及如何复用。不得重做生成/安装生产链，不得默认向外发送 Agent cognition。重要角色长期认知与普通 NPC 轻量表示仍需设计。
4. **Conflict & Opportunity Scheduler 后续扩展（PLANNED；同一工作登记为 POST-MVP-06）**：受限的结构化 Goal resource-demand 跨 Agent 投影已实现，不重复安排。后续先提供可由 Event/WorldState 权威链维护的 typed resource availability/capacity 或其他一个有证据的目标差距语义，再扩展动力发现与生命周期；其后才评估更广义的关系/目标相互制约。不能读取跨 Agent 私有认知，也不依赖 Event Tree 连续模拟。
5. **文字驱动的物理因果扩展（PARTIAL → PLANNED）**：当前已有 Attempt-bound effect proposal，并由门和已知通道两个既存领域验证；当前槽位最近变更 Event 的有限来源追溯已接入 WorldState/EventProcessor。下一步仅在可信类型状态、能力/关系和可核验约束实际存在时扩展有限生产领域，并完善目标 grounding。此 lineage 不等于完整事件溯源或因果重建。未知状态和机制保持 unresolved，不按动作/对象/现象建专用引擎。实时 LLM 提议仍依赖端点与数据发送授权。
6. **社交因果双路线（Persuasion 既有 Belief 切片 IMPLEMENTED / 语义质量 NOT VALIDATED；Cross-Agent Goal Conflict IMPLEMENTED / NARROW）**：玩家可信言语经接收者 L1 后，可由显式注入的语义复核器结合该角色独立获得的受信观察，提出一次已有 Belief 修订；现有认知 Validator/Applier 提交，后续 AgentTurn 读取规范值。另有窄范围 NPC-origin 通信切片：显式 Provider 提出至多一条候选，发送者的普通 AgentDecision 选择后才由 `NpcDialogueService` 经 EventProcessor 定向投递；接收 NPC 消费自己的 L1 Observation 后，可走现有受治理 Belief 复核。该路径没有消息 Store、持久 inbox、自动回复或一般 NPC-NPC 对话。两条路径均不证明任意主张与证据的语义蕴含，不自动启用外部模型，且此 NPC-origin 切片仅以注入的确定性测试策略验收。无独立依据、Provider 故障及旧值竞争均保持原信念。跨 Agent 冲突只涵盖 canonical Goal 上明确结构化的同资源排他使用需求，并须由 Runtime 核验资源 Entity 与来源；finding 为 owner-scoped 关注项，进程内去重，可进入既有 CandidateEvaluation/Proposal/Event Tree 诊断，但不意味着 Agent 已知或真实争夺。目标文本猜测、通用容量/占用关系仍未支持。关系/同意的客观变化仍缺少安装的社会因果转变契约。时间线代次、Context Freeze 和 Cognition Restore 是后续跨恢复点验收依赖，详见 [SOCIAL_CAUSAL_DESIGN.md](SOCIAL_CAUSAL_DESIGN.md)。
7. **持久化、时间线与存档恢复（PARTIAL）**：Event 凭据、WorldState 与认知快照、跨组件签名 bundle、Timeline-aware EventHistory、Restore Generation 写入栅栏、宿主显式 staged Runtime 重建、窄范围 RestoreCoordinator/ActiveRuntimeSlot 原子发布及 SaveManager/三类存档生命周期已有实现。真实 Windows DPAPI 的合成门领域测试已覆盖保存、删除共享存档、独立进程重开、分叉激活、AgentTurn 和新 Event 提交。该组合仍不恢复调度/宿主配置，不删除 Timeline，也未验收断电级事务或任意宿主世界的完整恢复。下一步聚焦可信宿主集成、未纳入快照的服务、跨进程资源租约及更广泛故障验收。
8. **产品级集成验收（PLANNED）**：验证 CW Runtime 与 CWUI 稳定只读契约、真实宿主会话、安全健康状态、输出过滤、存档恢复和可观测性。当前不能把 optional adapter 或 DemoEngineGateway 记成完整生产接入。

模拟粒度应只用于有意义的状态变化、可观察事件和持续价值；支线、候选和叙述细节都受预算与因果相关性约束。未来各阶段持续遵守状态、因果与输出反穷举原则，及统一可信 Event 提交链。

### 玩家「灵光一闪」后端最小切片 — IMPLEMENTED / TESTED / PARTIAL

**后续离线依据校准（PARTIAL，未接入放行）：** 已有主张—依据审计以授权的结构化 Observation 区分当前状态、已观察的言语投递、未经证实的事件／行动者／方法／时间／因果及探索假设。独立合成语料覆盖门的 A–F 案例和遗漏的隐含前提；结果不等于文本语义覆盖证明。下一依赖是可审计的最终文本覆盖与复杂语义关系校验，再用独立标注语料比较误放行、误拒绝和无法判断，确认净改进后才考虑生产接入。现有本地 Ollama 复核的误判不能仅靠提示词调节宣称解决。

**生成约束原型（OFFLINE / NOT INTEGRATED）：** 12 项人工预标注合成场景对照自由文本后提取、主张优先后自由表达、语义单元精确拼接。程序可确定性验证授权引用、部分结构化事实和最终拼接是否新增字符；不能凭此证明自由语言或单元自身的隐含前提已被完整识别。五项代表场景的本地 Ollama 三协议探针只用于观察模型输出与成本，不构成严格生产 Schema 通过或语义安全验收。进入生产前需独立标注的最终文本覆盖评测、严格结构化模型输出、未授权主张的误放行统计和合理探索的误拒统计；模型失败继续 fail closed，现有两次调用预算不可扩大。

**语义单元独立验收（OFFLINE EVALUATED / PRODUCTION NOT READY）**：20 项人工标注案例针对单元自身的显式主张与隐含前提，而非只比较最终字符串；确定性检查的能力边界是核验已提取主张的来源关系。C 的精确拼接不提供单元语义完整性。三轮显式本地 Ollama 探针对同一 12 个合成单元各调用一次，共 36 次：每轮 8 个输出未通过评测 Schema，另 4 个均包含未结构化额外主张；严格组合流程每轮将 12/12 保留 unresolved。每轮可解析输出对标注隐含前提的识别为 2/6，且一例遗漏了不受支持的隐含前提。四组措辞对照均没有成对有效输出，稳定性未验证。该结果不足以支持 C 生产接入；需要能约束语义单元内部主张且允许程序验证覆盖的内容协议，并用独立人工标注、跨措辞重复评测验证后再议。生产 `PlayerInsightService` 的 fail-closed 展示许可保持不变。

**已实现：** 玩家显式调用 `PlayerInsightService`；宿主绑定会话与 tick，现有 Presentation 可见性链筛选可信 Observation。当前 Event Tree/Scheduler 仅以同 owner、同 tick、已有玩家可见 Event 与目标为依据的缩减注意力元数据进入上下文，不暴露私有分支文本和目标。显式本地 Ollama 可提出最多三条来源编号明确、标为未证实的探索问题；程序整批校验来源、结构、预算及 P0 输出安全。没有授权事实、Provider 故障或输出无效时无兜底建议。不创建 Attempt/Event/WorldUpdate。

**验证边界：** 本地 Fake Provider 覆盖生产服务的权限/失败契约；语义复核使用第二次受限本地模型调用，仅把每条问题与其所引可见依据比较，任何不支持或不确定的判定均整批拒绝。非敏感合成数据的本机 Ollama 对抗探针已单独运行，但二次模型判定不是语义真实性证明。当前普通玩家回合并不一定有可公开的 Event Tree/Scheduler 发现，服务不会为展示而伪造。任意模型自然语言的隐含前提、长期语义质量、CWUI 按钮/展示、持久预算与假设未来世界推演仍 **NOT VALIDATED / NOT IMPLEMENTED**。下一步需要获准的玩家展示接线与更广泛独立对抗评测；不能把服务结果冒充已经确认的世界事实。

**独立校准后的前置依赖：** 14 个有理由标注的合成案例经本机模型重复评测，28 次复核出现 6 次无依据误放行及 4 次合理内容误拒；原有自主生成案例仍整批拒绝。下一步应先设计可独立核验的主张—依据关系和假设表达，再做模型与评测交叉验证；在误放行问题解决前，不将当前二次模型判断认定为一般玩家建议的语义安全认证。评测语料及可选真实模型测试位于 `tests/test_player_insight_semantic_eval.py`；未改动生产门槛或增加模型调用。

## 明确未实现 / 未验收

当前 Dialogue & Agency 增量已具备显式注入候选的 NPC 回应选择和定向玩家投递：复用 AgentTurn、AgentDecision 评分、受控言语 Event/Observation、Presentation/Gateway；代理请求的接受、拒绝、澄清、暂未决定已分开记录。测试覆盖本地组件数据流。真实 LLM 语义理解、开放式安全改写与自由文本的自动披露校验尚未验收；没有默认外部端点。回复失败与投递重试仅有进程内状态，不属于持久事务。

- 实时 LLM 状态查询、证据分析及因果建议闭环；当前真实外部端点和数据发送范围未获验证。
- Event Tree 的隔离假设状态、连续因果模拟、结果/价值传播及持久化；当前仅实现候选分支探索、预算扩展与剪枝。
- Scheduler 超出明确 Goal resource-demand 的跨 Agent 资源/关系冲突发现、资源容量/占用契约和持久化生命周期；主动内容扩展当前仅有 opt-in Runtime 接线，尚无默认需求策略、实时 LLM 主动生成、跨 Agent 世界需求分析或持久化恢复。
- 通用文字驱动物理引擎、战斗/复杂社会 Resolution。
- 独立认知/生理因果域及 Agent 目标的因果裁定。
- 全局持久化事务、崩溃恢复和 exactly-once 保证。
- 完整 CWUI 引擎迁移及产品级身份认证/宿主部署。
- 实时模型安全有效性和 P0 对抗效果验收。


### Timeline-aware recovery and SaveManager — IMPLEMENTED / PARTIAL

Signed Event processing credential v2 and EventHistory lineage v1 bind Events to immutable Timeline ownership and represent a child as a verified parent prefix plus a local suffix. The staged reconstruction factory verifies the signed bundle and fork checkpoint, rebuilds supported canonical state and requires explicit host assembly. RestoreCoordinator provides the supported in-process activation and single ActiveRuntimeSlot publication boundary. SaveManager provides automatic, quick and manual slot lifecycles, signed catalog/resources, dependency reconstruction and cooperating same-directory process leases. A synthetic door-domain Windows DPAPI path has historically exercised save, parent-slot deletion, fork, restore, continued AgentTurn and child Event submission.

Still unsupported or not established: complete host/scheduler/provider task restoration, timeline deletion, cross-host locks, power-loss durability, arbitrary callback isolation and complete product restore for every host configuration. The prior claim that no active publication boundary exists is historical and superseded by the implemented narrow RestoreCoordinator; do not confuse that with full application recovery.

## Runtime reconstruction follow-up (current slice)

**IMPLEMENTED / TESTED — isolated reconstruction plus narrow controlled activation.** The factory re-verifies serialized bundle inputs and host-assembles a staged child Runtime. RestoreCoordinator is the supported activation publisher: it freezes/invalidates the old generation, revalidates staged invariants under coordinated locks and publishes one active slot. The staged factory itself still does not activate; activation is a separate coordinator operation.

**Still required for broader recovery:** durable capture/reconstruction contracts for scheduler queues and all host configuration; explicit policy for Observation and transient-cache rebuild; provider/session and background-task lifecycle; timeline deletion; broader host and branch acceptance. Synthetic door-domain subprocess and continued-AgentTurn paths have historical test evidence, while filesystem crash durability and arbitrary host isolation remain unverified. The dependency manifest still relies on a trusted host assembler.




**RestoreCoordinator & Atomic Runtime Activation (PARTIAL / IN-PROCESS)**: `RestoreCoordinator` serializes restore requests, revalidates staged assembly and timeline history, freezes and advances the old Runtime's write fence, retires it after a successful transition, and publishes through one `ActiveRuntimeSlot`. The staged Runtime is started while its fence lock blocks new operations; the pointer swap occurs before the lock is released. Pre-publication failures can resume the old Runtime only in its new generation. Uncertain failures after retirement leave `RECOVERY_REQUIRED`. SaveManager now supplies validated stored checkpoints and slot policies; the coordinator still does not capture scheduler state, persist the restore transaction, coordinate other processes, or cancel arbitrary callbacks. See `DATA_CONTRACTS.md`.

ARCH-004 hardening: host pre-publication callbacks now precede the locked final validation. Staged content and dependency bindings are rechecked after startup and retirement before the pointer swap; detected changes fail closed. This is still an in-process publication guarantee for governed writers, not a crash-safe or hostile same-process isolation mechanism.

**L1 consumption proof v0.1:** The addressed utterance production path now issues a narrow system proof only after trusted L1 consumption, using the existing persistence trust root and canonical MemoryStore snapshot envelope. Isolated reconstruction rechecks EventHistory lineage and historical visibility. Next acceptance work is real DPAPI cross-process proof verification and full SaveManager parent-slot deletion/fork testing with these records; NPC Socialization v0.2 remains separate and is not implemented by the proof.

The narrow DPAPI cross-process SaveManager/fork/parent-slot-deletion acceptance above is now exercised with a real L1-issued record. Next work remains broader failure-window coverage, host configuration recovery, power-loss durability and Socialization v0.2's separate governed interpretation; proof existence alone does not establish social experience or decision influence.

## NPC Socialization v0.2

**Stage 0 — architecture contract freeze: complete.** The approved D1–D9 direction and dependency decisions are recorded in [SOCIAL_CAUSAL_DESIGN.md](SOCIAL_CAUSAL_DESIGN.md) and [DATA_CONTRACTS.md](DATA_CONTRACTS.md).

**Stage 1 — D1 and narrow D2: implemented and validated.** D1 carries optional typed AttributedClaim through the selected communication candidate into the signed non-world-change dialogue Event. D2 adds a separate fixed signing purpose and closed versioned historical-rule registry for one non-verbal Observation rule, preserving L1 proof v1. The current rule requires complete event-time observer/environment evidence; other non-verbal facts do not gain proof eligibility. Targeted and full-suite results are recorded in the current task report; D3–D9 and the full v0.2 social-causality loop remain unimplemented.

**Stage 1.1 — generic proof / domain rule separation: implemented.** The generic proof core resolves canonical identity/version references only through trusted configured verifiers; issuance and isolated snapshot reconstruction use the same registry contract. The production registry still supports one non-verbal rule.

**Stage 1.2 — non-verbal proof persistence and branch acceptance: implemented for the supported synthetic host composition.** A real DPAPI-backed SaveManager save is independently reopened, staged, activated and semantically revalidated in Windows child processes. Parent/child proof suffixes are isolated; parent-slot deletion plus GC retains the child’s signed ancestor resources. **Stage 1.2.1 — D2 failure-window acceptance: tested for the supported synthetic host.** Child-process exits cover L1 consumption, proof signing, canonical commit and SaveManager catalog publication boundaries; deterministic tests cover both snapshot/commit orders and stale-permit rejection after activation. OS power-loss durability, cross-host coordination, arbitrary host-specific rule registries, and D3–D9 remain outside acceptance.

Later order: D4 typed Character access association → immutable AttributedSocialExperience and temporal comparability → governed Belief revision and typed Belief-to-candidate influence → complete cross-process save/restore/fork and continued-decision acceptance. Snapshot tests accompany each persistent schema. Bundle version changes only if signed manifest component semantics change. Full v0.2 remains unaccepted until the D9 end-to-end gate passes.

**Stage 2.0 — D3/D4 contract freeze (design only):** The formal MemoryDecision boundary is explicitly host-installed and versioned; rejected/deferred outcomes have no Store effect, and accepted writes remain gated by the existing factory, persistence and RuntimeWriteFence. Dynamic Character access is a typed association on canonical Memory with a derived, rebuildable index; owner-wide retrieval is prohibited. `Memory/v2` and `CognitiveStateSnapshot/v3` are required for the typed provenance/grant fields; Bundle v2 is conditional on unchanged manifest semantics. Before implementation, close the confirmed non-verbal system-proof retrieval gap in CognitionContext. No D3/D4 production capability was added; D5–D9 remain unimplemented.

**Stage 2.1 Phase 1 — versioned Memory and cognition snapshot compatibility (implemented; data contract only):** Memory/v1 retains its original canonical fields and meaning. Memory/v2 adds typed decision provenance, logical record identity and immutable record/revision identity with an optional predecessor reference. Snapshot v2 remains a legacy reader using its original signing purpose and rejects Memory/v2; new captures use CognitiveStateSnapshot v3 and its separate purpose. SnapshotBundle v2 is retained because its signed component set and manifest meaning are unchanged and its verifier binds the exact v3 cognition bytes.

**Stage 2.1 Phase 2 — D3 formal MemoryDecision authorization (implemented):** The host explicitly installs the policy and assembles the decision engine with Authority, EventHistory and RuntimeWriteFence. A bounded canonical proposal input and typed three-state output are bound to the decision call; only the policy-bound accepted result can produce Memory/v2 through Factory, Persistence and the fenced Store boundary. Legacy caller-supplied Authority decisions remain Memory/v1 compatibility only. No rejected/deferred Store write occurs.

**Stage 2.1 Phase 3 — D3.2 branch-local revision ancestry (implemented):** Each Timeline validates its Memory/v2 records against exact canonical records in recursively verified signed ancestor checkpoint cognition and its own local suffix. Snapshot validation, SaveManager recovery and final fenced Store writes share the branch-local graph rules. Parent post-fork and sibling-only records fail closed; sibling branches may independently succeed from one inherited revision. This does not implement D4 Character grants or social-experience effects; full v0.2 remains unaccepted.

**D3.2.3.3 canonical EventHistory binding (implemented; locally reported acceptance):** Formal Memory/v2 persistence now requires the history to be the exact canonical object bound to the active RuntimeWriteFence, followed by complete persisted lineage verification and source Event membership. An independently signed history cannot borrow authority from the same Timeline ID or trust root. User-run focused and full pytest results are recorded in REPOSITORY_STATUS.md; they are not a new D4 acceptance. The separate Timeline ancestor-validation gap remains open.

**D3.2.4 recursive Timeline ancestor fault tests (limited-scope stage accepted and frozen; test-first):** The supported SaveManager path has focused multi-generation evidence for A→B→C ancestry and healthy sibling S isolation. In particular, a test-signed child reference resolves to a content-addressed, outer-signed intermediate B checkpoint whose local EventHistory attestation is invalid; C load and staging reject at that inner proof boundary before Runtime activation. The test also checks the active Runtime/Fence, healthy sibling restoration, and recovery after restoring the original test resources. Related focused cases cover selected missing/corrupt ancestor resources, signed parent-checkpoint and inherited Event-head mismatches, and ancestor Memory inheritance changes/omissions. Owner-reported results are recorded in REPOSITORY_STATUS.md; Codex did not rerun them. These cases do not cover every ancestor depth, every combination of resource/signature/lineage faults, or every activation failure window. The open Timeline ancestor-validation debt is classified as follows:

- **P1 — confirmed, reachable risk:** None currently confirmed. There is no currently known reproducible ancestor-validation bypass reachable through the supported SaveManager → RestoreCoordinator path. This is not proof that no such defect exists.
- **P2 — finite follow-up:** (A) Clarify the callers and trust preconditions of the lower-level EventHistory restore API that accepts a host-provided parent resolver; determine whether any supported Runtime recovery decision relies on it independently of SaveManager's recursively verified checkpoint/resource closure, and specify caller obligations if so. No SaveManager bypass is currently evidenced. (B) Existing evidence covers selected load/staging failures before activation, not every activation-phase failure. Reopen only if a supported state transition can change an ancestor proof after validation and before publication, or another reachable failure path is identified; do not mutate private state to fabricate one.
- **P3 — deferred coverage expansion:** Exhaustive ancestor-depth and corruption-position permutations; every cross-product of signature faults and Memory inheritance faults; all shared-resource deletion orders, concurrent interleavings and GC timings; and theoretical cases that map to no distinct invariant, supported path or historical failure are not current acceptance work.

**Test-expansion stop rule:** Reopen ancestor audit or add tests only when at least one trigger exists: a newly identified supported entry/trust boundary; a previously untested independent security invariant; a reproducible failure, concrete counterexample or credible production evidence; or a material change to persistence format, trust root, restore protocol, resource reclamation or Runtime publication order. For each proposed test, state the new invariant, how a supported production path reaches it, how its result changes the risk decision, and what risk a passing result removes. If those answers are not specific, defer the test. Do not start refactoring or expand the matrix solely because some combinations remain untested. D3.2.4 completion does not start D4; D4 remains unstarted.

## Hybrid physical engine and independent LOD — architecture approved, implementation planned

The current engine only adjudicates the installed door and known-passage transitions through Attempt-bound physical proposals and the normal EventProcessor path. It has no general position/orientation contract, 3D coordinate transform service, material/structure response model, collision engine, continuous integrator, or runtime LOD scheduler. The architecture design distinguishes canonical world coordinates from observer-local polar/spherical projections and keeps cognitive, perceptual, and physical-computation LOD independent. Distance is only one scheduling signal; collision proximity, velocity, energy, constraints, hazard, uncertainty, consequence severity, and model validity can require escalation. If escalation is necessary but unavailable, Resolution remains unresolved.

Implementation order (each stage requires its own task approval and does not imply production readiness):

1. **Coordinate and unit foundation:** define immutable typed 3D positions/orientations and versioned local-frame transforms; test round trips, origin changes, and multiple observers against an unchanged canonical WorldState.
2. **Deterministic spatial queries:** add bounded spatial indexing/query contracts and conservative collision candidate detection without state writes; test boundaries and stable results.
3. **One physical vertical slice:** choose a world-configured receiver response and collision rule; bind assessment to Attempt/tick/state-slot reads/model version/uncertainty, then resolve through EventFactory and EventProcessor. Unsupported cases remain unresolved.
4. **Independent LOD budgets:** define separate cognitive/perceptual/physical requests and outputs, with an aggregate budget coordinator, deterministic escalation triggers, disagreement handling, and fail-closed exhaustion tests.
5. **Bounded motion approximation:** only after the preceding slice demonstrates need; specify step-size error bounds and replay determinism before expanding domains or multiple-body propagation.

No tests or implementation are claimed for these planned stages. Do not build a general simulator or merge the three LOD axes into one distance threshold.

## Cross-layer UI, asynchronous work, and DTO review gate

**D3.3.2 minimal asynchronous player-input slice — IMPLEMENTED NARROW / TARGETED TESTED:** `PlayerInputTaskCoordinator` now provides framework-neutral background admission around the existing synchronous player service. One worker serializes a coordinator's request order; admission captures the original player identity and RuntimeWriteFence permit/session/generation, then computes the authorized target snapshot on the worker at task start under that original permit. Stale or cancelled work cannot obtain a replacement permit. Execution and Presentation delivery statuses are separate. A completed canonical Event can retry only its authorized Presentation projection; that retry is serialized with restore generation changes by the original permit's snapshot scope, and a queued retry cancelled on close resolves as pending recovery. The focused test evidence and limits are recorded in REPOSITORY_STATUS.md. The synchronous service remains available, and the later `anchor_desktop` product gateway now uses this coordinator with allowlisted task/status DTOs. There is still no durable outbox, restart recovery of tasks or cross-generation delivery protocol; ordinary visible client acceptance remains separate.

Every future Core/application/UI slice must check framework independence, long-running work off the UI main thread, request and Runtime-generation binding for asynchronous results, cancellation/timeout/replay/shutdown behavior, thin authorized DTO projections, distinct fact/Observation/clarification/Narrative Fallback/progress/error channels, and the rule that delivery failure cannot alter committed facts. Record which items are implemented and tested, designed but not implemented, or still unverified; do not promote a design constraint to an implementation claim.

Suggest a bounded central architecture review when a change crosses multiple modules or reveals drift between application, Presentation, Runtime, and client contracts. For a local change with clear existing contracts, perform the boundary check within that slice and keep scope local. A new UI or asynchronous task system should be planned as a separate deliverable with lifecycle, recovery, authorization, and projection acceptance criteria; this gate does not imply that such infrastructure exists today.

## P4.2 F1 — completed, implemented, regression-tested, independently accepted

**P4.2 F1 — COMPLETED: IMPLEMENTED, REGRESSION-TESTED, INDEPENDENTLY ACCEPTED.** See the [accepted architecture](ARCHITECTURE.md#p42-f1--gateway-stage-eligibility-and-removal-observation) and [independent acceptance record](REPOSITORY_STATUS.md#p42-f1--independent-technical-acceptance).

The following bullets record the F1 handoff status before F2 acceptance.

- **F2 remains open.** Require the exact Gateway readiness predicate and full adoption, custody and foreground publication evidence. Keep Opening publication and one-shot consumption distinct from page construction, mounting and actual presentation. Historical Operation discovery and late-result disposition remain limited. A presentation receipt and automatic replay remain unauthorized.
- **P4.3 remains unstarted and unaccepted.**
- **Application Exit remains `PENDING / UNRESOLVED`.** Worker termination, delivery, callback settlement, responsibility release and final exit readiness require separate evidence.

## P4.2 F2 — accepted with explicit limitations

F2 implementation, the two-module regression and independent technical review are complete. See the [accepted scope](ARCHITECTURE.md#p42-f2--gateway-disposition-readiness-and-opening) and [acceptance record](REPOSITORY_STATUS.md#p42-f2--independent-technical-acceptance).

- **F1** remains `ACCEPTED`. The original Operation retains the disposition evidence. ADOPT confirmation, Gateway readiness, Opening consumption and actual presentation have distinct evidence requirements.
- **D3** remains `UNRESOLVED`. The existing P4.1 Close path can omit an ADOPTed Session without a foreground binding. Its retained evidence does not authorize automatic Close or transfer.
The P4.3 status below records the earlier F2 handoff. See the subsequent P4.3 acceptance entry.

- **P4.3** remains `NOT STARTED`. This entry records status only. Scope and implementation authority require a separate decision.
- **Application Exit** remains `PENDING / UNRESOLVED`. Worker termination, callback settlement, delivery and responsibility release still require separate evidence.

## P4.3 — Accepted evidence-only lifecycle observation

P4.3 is `ACCEPTED`. The scope covers component-owned lifecycle evidence, Coordinator lock-counter remediation, and Application assessment with the unconditional exit veto. See the [architecture](ARCHITECTURE.md#p43--component-owned-lifecycle-evidence) and [independent acceptance](REPOSITORY_STATUS.md#p43--final-independent-technical-acceptance).

F1 remains `ACCEPTED`. F2 remains `ACCEPT WITH EXPLICIT LIMITATIONS`. D3 remains `UNRESOLVED`. Executor and Provider termination, destination and presentation receipt, and formal responsibility release remain unresolved. Application Exit remains `PENDING / UNRESOLVED`. P4.4 remains `NOT STARTED`. Reference provenance remains `PROVENANCE-UNRESOLVED`.

## P4.4-A — D3 Claim lifetime and exact Session disposition

P4.4-A is `ACCEPT WITH EXPLICIT LIMITATIONS`. The approved D3-AUTH-01 path now covers the original invocation from Claim installation through return or unwind and preserves the existing P4.1 physical Close boundary. The P4.3 entry above records the earlier handoff state. [Accepted contract](ARCHITECTURE.md#p44-a--d3-auth-01-claim-lifetime) · [Independent re-acceptance](REPOSITORY_STATUS.md#p44-a--final-independent-re-acceptance)

Outstanding work includes unpublished Session liabilities outside the approved path, formal CreationAttempt responsibility release, Executor and Provider termination, and destination and presentation receipt. Abandoned invocations have no successor authority or automatic recovery path. General historical Session takeover remains outside this scope. Application Exit remains `PENDING / UNRESOLVED` with its `UNCONDITIONAL` veto. P4.5 remains `NOT STARTED`. Reference provenance remains `PROVENANCE-UNRESOLVED`.

## P4.6-A — Accepted responsibility evidence

P4.6-A is `ACCEPT WITH EXPLICIT LIMITATIONS`. The independent compatibility run passed all 398 cases. The [technical acceptance record](REPOSITORY_STATUS.md#p46-a--final-independent-technical-acceptance) records the A2 coverage limitation and the accepted evidence scope.

Relay scope remains `OPEN` after ordinary Coordinator Close for previously admitted Tasks. P4.6-B, including final local scope closure and validation of closure evidence, remains `DEFERRED`. OD-6 remains `DIRECTION APPROVED ONLY` and D3 remains `PARTIALLY CLOSED`. Application Exit remains `PENDING / UNRESOLVED` with its `UNCONDITIONAL` veto. `PROVENANCE-UNRESOLVED` is preserved.

## P4.6-B — Accepted local relay seal and closure evidence

P4.6-B is `ACCEPTED`. The preceding P4.6-A entry records the earlier deferral. P4.6-A remains `ACCEPT WITH EXPLICIT LIMITATIONS`. The Owner-ratified scope covers trusted local seal issuance, relay admission and incumbent continuation, and owner-local closure evidence. Independent re-acceptance passed 20 of 20 targeted cases and 418 of 418 compatibility cases. [Accepted contract](ARCHITECTURE.md#p46-b--accepted-local-relay-seal-and-closure-evidence) · [Independent re-acceptance](REPOSITORY_STATUS.md#p46-b--final-independent-re-acceptance)

No production seal trigger exists. Production Relay remains `OPEN`. Production responsibility closure, Executor and Provider termination, destination and presentation receipts, and formal responsibility release remain outstanding. OD-1 through OD-7 remain in force. OD-6 remains `DIRECTION APPROVED ONLY` and D3 remains `PARTIALLY CLOSED`. Application Exit remains `PENDING / UNRESOLVED` under its `UNCONDITIONAL` veto. `PROVENANCE-UNRESOLVED` is preserved.

## P4.7 — Warmup historical responsibility accepted with limitations

P4.7 is **ACCEPT WITH EXPLICIT LIMITATIONS**. The scope covers retained exact Jobs across replacement, startup-failure evidence, and Application observation. Final independent re-acceptance passed 19 focused cases and all 437 compatibility cases. A separate repeat validation confirmed the same candidate. Process-lifetime retention grows linearly with admissions. Retirement and formal release remain outstanding. [Acceptance record](REPOSITORY_STATUS.md#p47--final-independent-acceptance)

Production Relay remains `OPEN` and Application Exit remains `PENDING / UNRESOLVED` under its unconditional veto.

## P4.8 — Scheduler occurrence attribution accepted with limitations

P4.8 is **ACCEPT WITH EXPLICIT LIMITATIONS**. Acceptance covers Scheduler-owned Admission records, exact reference retention, localized and unresolved occurrence attribution, and direct, empty, and partial extraction with caller-list detachment. Historical discovery beyond the Scheduler lifetime remains unresolved. [Acceptance record](REPOSITORY_STATUS.md#p48--final-independent-re-acceptance)

P4.9 is `NOT STARTED`. Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto. D3 remains `PARTIALLY CLOSED` and OD-6 remains `DIRECTION APPROVED ONLY`.

## P4.9 — Local Scheduler history custody accepted with limitations

P4.9 is **ACCEPT WITH EXPLICIT LIMITATIONS**. This supersedes the P4.9 status recorded at the P4.8 milestone above. The accepted scope is the ActiveRuntimeSlot retirement-generation record, the exact bound Session / CreationAttempt record, and independent Scheduler receipts. Discovery is in-process and read-only. Coverage gaps and conflicting evidence remain visible. Durable and global discovery, lifecycle disposition, and formal responsibility release remain outside the accepted scope. [Acceptance record](REPOSITORY_STATUS.md#p49--final-independent-re-acceptance)

Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto. D3 remains `PARTIALLY CLOSED` and OD-6 remains `DIRECTION APPROVED ONLY`. This archival starts no subsequent phase.

## P4.10 — Worker thread termination evidence accepted with limitations

P4.10 is **ACCEPT WITH EXPLICIT LIMITATIONS**. Gateway and Coordinator can confirm termination of an exact registered Worker after verified startup, unlocked liveness sampling, and identity revalidation. Worker coverage completeness and Executor termination remain `UNKNOWN`. [Independent acceptance](REPOSITORY_STATUS.md#p410--final-independent-acceptance)

Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto. D3 remains `PARTIALLY CLOSED` and OD-6 remains `DIRECTION APPROVED ONLY`. This archival starts no subsequent phase.

## P4.11 — Executor evidence review accepted with limitations

P4.11 is **ACCEPT WITH EXPLICIT LIMITATIONS**. The Owner accepted two separate findings for Gateway and Coordinator. Worker Coverage remains `UNKNOWN`. Executor Termination remains `UNKNOWN`. Any facility change requires separate assessment and authorization. [Owner decisions](REPOSITORY_STATUS.md#p411--owner-decisions-on-worker-coverage-and-executor-termination)

P4.12 is `NOT STARTED`. Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto. D3 remains `PARTIALLY CLOSED` and OD-6 remains `DIRECTION APPROVED ONLY`.

## P4.12 — Local Provider evidence accepted with limitations

P4.12 is **ACCEPT WITH EXPLICIT LIMITATIONS**. This supersedes the P4.12 status recorded at the P4.11 milestone. Warmup and player input now retain per-call local request and connection evidence, including distinct close failures for a shared exception instance. [Independent re-acceptance and preservation limitation](REPOSITORY_STATUS.md#p412--final-independent-re-acceptance)

Service ownership, server execution, Provider termination, Worker Coverage and Executor Termination each remain `UNKNOWN`. P4.13 is `NOT STARTED`. Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto. D3 remains `PARTIALLY CLOSED` and OD-6 remains `DIRECTION APPROVED ONLY`.

## P4.13 — Page delivery accepted with limitations

P4.13 is **ACCEPT WITH EXPLICIT LIMITATIONS**. This supersedes the P4.13 status at the P4.12 milestone. The accepted endpoint covers per-item Opening and player output delivery to the same content-ready, mounted and selected page. Actual presentation and user acknowledgement remain independently `UNKNOWN`. [Independent results, baseline failures and limits](REPOSITORY_STATUS.md#p413--final-independent-re-acceptance)

Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto. P4.14 is `NOT STARTED`.

## P4.14 — Original player request reconciliation

P4.14 is **ACCEPT WITH EXPLICIT LIMITATIONS**. This supersedes the P4.14 planning status recorded at P4.13. The accepted scope covers original request admission, Event and output evidence reconciliation, including P414-F01 isolation of independent publications sharing a request number. [Acceptance record](REPOSITORY_STATUS.md#p414--final-independent-re-acceptance)

Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto. P4.15 is `NOT STARTED`.

## P4.15 — Cross-component responsibility diagnostics

P4.15 is **ACCEPT WITH EXPLICIT LIMITATIONS**. This supersedes the P4.15 planning status recorded at P4.14. The [accepted scope](REPOSITORY_STATUS.md#p415--final-independent-re-acceptance) covers read-only accounting from existing roots and selective revalidation, including P415-F01. Global discovery, formal release and exit qualification remain unresolved.

Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto. P4.16 is `NOT STARTED`.

## P4.16 — Local responsibility root coverage

P4.16 is **ACCEPT WITH EXPLICIT LIMITATIONS**. This supersedes the P4.16 planning status recorded at P4.15. The [accepted scope](REPOSITORY_STATUS.md#p416--final-independent-acceptance) covers read-only discovery of Slot retirement history already held through verified local roots. Global discovery, durable custody, formal release and exit qualification remain unresolved.

Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto. P4.17 is `NOT STARTED`.

## P4.17 — CreationAttempt applicability diagnostics

P4.17 is **ACCEPT WITH EXPLICIT LIMITATIONS**. This supersedes the P4.17 planning status recorded at P4.16. The [accepted scope](REPOSITORY_STATUS.md#p417--final-independent-acceptance) covers original Gateway Owner diagnostics for P01 and GC-2A, including P417-F01. Original cancellation attribution remains `UNKNOWN`. Formal conclusions and responsibility release remain outside this scope.

Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto. P4.18 is `NOT STARTED`.

## P4.18 — OD-5 stranded obligations

P4.18 is **ACCEPT WITH EXPLICIT LIMITATIONS**. This supersedes the P4.18 planning status recorded at P4.17. The [accepted diagnostics](REPOSITORY_STATUS.md#p418--final-independent-re-acceptance) distinguish blocked paths from blocked obligations across six OD-5 scenarios. P418-F01 is closed. Disposition of stranded obligations remains outside this scope.

Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto. P4.19 is `NOT STARTED`.

## WP-05 — Conditional duty milestone

**ACCEPT WITH EXPLICIT LIMITATIONS** following independent acceptance and Owner ratification. The bounded observer can close an observed open door under an authored duty. The [acceptance record](REPOSITORY_STATUS.md#wp-05--independent-acceptance) documents the 81-input comparison, cold restoration and retained limitations.

The sample demonstrates a first intervention and restraint on reopening. It establishes no target action rate, long-term duty cycle or player understanding of the actor's motivation. WP05-D04, WP05-D05 and WP04-D09 remain deferred. No subsequent work is authorized here.

## WP-04 — Bounded NPC choice milestone

**ACCEPT WITH EXPLICIT LIMITATIONS** following independent WP04-F02 re-acceptance and Owner ratification. The WP-03 observer can associate supported Chinese goals with door opening or passage traversal and make a trusted choice to take no physical action. See the [acceptance record](REPOSITORY_STATUS.md#wp-04--final-independent-re-acceptance).

D09 remains deferred. Default play frequency, relevance and player visibility still require experience validation. No action-rate target, additional NPCs, continuous advancement, new action domains or world resource changes are authorized by this acceptance.

## WP-03 — Desktop NPC reaction milestone

**ACCEPT WITH EXPLICIT LIMITATIONS** after WP03-F01 independent re-acceptance. New and restored Gray Domain Beyond Sessions support one bounded observer turn following an eligible player action. Controlled outcomes verified both authorized delivery and private-result isolation. The default scenario also demonstrated a legal turn without a confirmed action.

Natural play still needs experience validation for the frequency, relevance and visibility of default NPC choices. This milestone does not authorize changes to world resources, continuous simulation, multiple NPCs or chained reactions. See the [acceptance record](REPOSITORY_STATUS.md#wp-03--final-independent-re-acceptance).

## Anchor desktop MVP — deferred work ledger (planning only)

This is the existing roadmap's task record for capabilities deliberately outside the first runnable CW + CWUI desktop MVP. All entries below are **OPEN / DEFERRED**, not implemented or accepted by this inventory. Their IDs are unique within this roadmap; completing the MVP does not close them. World selection, player input/dialogue, supported door/passage adjudication, authorized Presentation, and local save/restore remain MVP work and are not deferred here.

| ID | Priority | Dependency | Reason for deferral | Acceptance criterion |
|---|---|---|---|---|
| MVP-DEFER-01 — dynamic Character–Memory authorization | P2 | Formal Memory/v2 decision, canonical owner/Character roster and verified restore | The MVP can use existing explicitly linked memories; a new grant contract would change canonical authorization. | New typed grants become visible only to the registered owner/Character after fenced commit and verified restore; unrelated owners and unlinked Characters remain excluded. |
| MVP-DEFER-02 — recoverable attributed social experience and later-evidence revisions | P2 | MVP-DEFER-01, trusted L1 proofs, versioned comparison and snapshot verification | The current NPC speech and L1 paths do not persist this full social-causality record. | Immutable revisions preserve testimony and independent evidence with source/timeline/time checks; save, restore and branch tests reject damaged or cross-owner evidence. |
| MVP-DEFER-03 — typed social-cognition effect on autonomous decisions | P2 | MVP-DEFER-02 and governed Belief updates | Lexical overlap and scripted choices cannot prove a general social-cognitive effect. | Two independent world/character/object configurations show an explainable, bounded candidate-score and selection difference through AgentDecision; both actions retain ordinary Resolution/Event authorization. |
| MVP-DEFER-04 — full associative retrieval network | P3 | Existing lexical, semantic and Event-linked retrieval baselines plus an evaluated evidence model | The desktop MVP does not need spreading activation or a general entity/causal graph. | A bounded, rebuildable index improves a fixed evaluation set without expanding Character access, inventing facts or bypassing canonical Store rechecks. |
| MVP-DEFER-05 — general physical engine and adaptive LOD | P3 | Approved coordinate/unit, causal model and separate cognition/perception/physics budgets | Current door/passage adjudication covers the MVP's physical interaction. | A separately scoped physical slice validates coordinate consistency, conservative escalation and EventProcessor-only commits across different world packages. |
| MVP-DEFER-06 — complete UI art and animation | P3 | Functional CWUI live adapter, safe projections and usable desktop flow | Visual polish is not required to demonstrate genuine world interaction. | Visual assets and transitions are replaceable, accessible and do not encode world facts or change Core behavior. |
| MVP-DEFER-07 — cross-process task and Presentation recovery | P2 | Product host lifecycle, authorized reconnect projection/cursor and durable delivery contract | The current coordinator promises bounded in-process execution and delivery retry only. | Restart/reconnect recovers committed facts without re-executing actions, leaking private data or treating task state as world authority; crash and generation tests pass. |
| MVP-DEFER-08 — optional action-feedback style adapter | P3 | Typed ActionResultKind projection, bounded style contract and independent semantic-safety evaluation | No separate tested cold-humor/action-style subsystem exists; MVP feedback should remain clear and factual without introducing a new LLM path. | Optional style transformation preserves the exact result category and uncertainty, adds no unsupported proposition, has bounded failure fallback to base wording, and cannot access Event/WorldState write paths. |

The separate D3.2.4 Timeline-ancestor validation debt and its P2 reopen conditions remain in the section above; this ledger does not duplicate or close that debt. None of the deferred entries permits scene-specific logic in generic Core or a Demo gateway to stand in for a real CW Runtime.

### Post-MVP directions (planned; no implementation claim)

`MVP-DEFER-04` owns retrieval-channel/index quality; `POST-MVP-01` owns task needs, source planning, sufficiency and production context using those existing channels. A full associative network is not a prerequisite for a small CPU-only context slice. `POST-MVP-02` owns bounded unknown alternatives and compute allocation; `POST-MVP-06` owns endogenous-dynamics discovery/lifecycle. These are distinct responsibilities with linked acceptance, not competing global scores. The broader directions below are post-MVP work; the current MVP still requires a real physical interaction through Resolution/EventProcessor, not their implementation.

| ID | Status / priority | Dependency | Why deferred | Acceptance criterion |
|---|---|---|---|---|
| POST-MVP-01 — CPU task information/context, then optional model information needs | PLANNED / P3 | Existing owner/context bindings, authorized Observation/Memory/query seams and explicit information-type vocabulary; coordinate with MVP-DEFER-04 without requiring a full graph | Retrieval matches do not prove task sufficiency. No general production-context service or independent need-request validator exists; optional dual-LLM isolation is not a requirement. | First a CPU-only task flow binds principal/purpose, plans authorized queries, retains source/time/gaps, checks sufficiency and bounds model context. Deterministic two-scope tests reject hidden/other-owner/stale sources and retain uncertainty on budget/no-answer. Only then may a model propose structured information needs, with independent CPU validation and post-read filtering; no request grants access or writes facts. |
| POST-MVP-02 — recoverable unknown candidates and bounded future/compute exploration | PLANNED / P3 | POST-MVP-01, current causal assessment/Resolution boundary and diagnostic Event Tree; coordinate LOD through MVP-DEFER-05 | No installed rule does not prove impossibility. Existing tree/call limits are local, and branches do not simulate a future world. | Preserve verified rejection, evidence/model gap and budget deferral separately; allow a bounded next query/alternative proposal without effect authority. Record expand/prune/defer/stop reasons, candidate provenance and count/call/cost limits. Reuse requires current source/session/Timeline/version checks. CPU allocation may request independent LOD upgrades, never waive hard constraints or commit a hypothetical entity/effect. |
| POST-MVP-03 — configurable world difficulty | PLANNED / P3 | Versioned world-package configuration and reviewed player-setting authority | No current product difficulty control or universal difficulty semantics are established. | A package supplies a validated default and the player can adjust an explicitly allowed setting without bypassing P0 Safety, authorization, causal rules, signed-save compatibility or deterministic tests across distinct worlds. |
| POST-MVP-04 — hardcore honor mode and developer certification | PLANNED / P3 | POST-MVP-03, a tamper-evident product record and external review policy | Neither honor attestations nor creator certification exist in the current desktop. | Rules, verification limits, revocation and appeal are versioned and independently tested before any product claim or badge is shown. |
| POST-MVP-05 — creator SDK and commercial platform | PLANNED / P3 | Stable world-package API, content/safety governance, POST-MVP-04 policy decisions | SDK, creator fees and platform revenue sharing are business/product proposals, not Core capabilities. | A separately approved SDK and platform policy define compatibility, content review, payments and audit boundaries; no world package can override universal Safety or Core authority. |
| POST-MVP-06 — endogenous dynamics and source-bound finding lifecycle | PLANNED / P3 | Canonical Goal/DecisionModulation, current scheduler, verified Event/Observation and one explicitly typed gap/resource condition; use POST-MVP-01 for context | Configured Goal tensions and exclusive-demand comparisons do not measure all goal/real-state gaps, time pressure or cooperation. Desktop has no continuous autonomous-world driver. | A host-driven no-player-input production test in two different content packages follows typed goal/condition gap → uncertain conflict/opportunity → independent AgentDecision → legal Resolution/Event commit → subsequent scheduled reassessment. Evidence changes retire/revise findings without forcing actions or leaking system knowledge. Any durable lifecycle needs a separate snapshot/schema review. |
| POST-MVP-07 — declarative Entity/Component composition and typed relations | PROPOSED / P3; NOT IMPLEMENTED | Existing Entity/WorldState, content validation/installation, Resolution/EventProcessor, explicit codecs and verified restore; use POST-MVP-01 for owner-scoped context | Current records and narrow mechanism templates are not a generic ECS. The representation/registry/graph gap has no existing dedicated task; a full migration is unnecessary for MVP. | Review a minimal versioned data/registry and candidate-calculation contract; demonstrate independent parts, typed relation changes and one reused mechanism across two physical compositions plus a nonphysical configuration. Validate authorization, deterministic candidates, no pre-Event mutation, canonical codecs, save/restore/branch and stale-task rejection. Unknown semantics remain unsupported candidates until reviewed. |

`POST-MVP-07` is the sole new task identity for the missing entity/component representation foundation, not a second physics or exploration plan. `POST-MVP-02` continues to own bounded unknown-candidate/mechanism review and uncertainty; `MVP-DEFER-05` continues to own general physical models and independent LOD; `POST-MVP-06` owns world dynamics. A composition prototype may use existing narrow deterministic mechanics without first building general physics, a complete graph network or a universal context engine. Their interfaces must be reviewed together where they meet, without turning all future work into dependencies of the current MVP.

Implementation order within these existing entries:

1. **Baseline/contract review — documentation complete here, no implementation acceptance:** retain the actual module map in ARCHITECTURE.md/REPOSITORY_STATUS.md, current deterministic test references and the distinction between Why, information, Where, LOD and Resolution. Preserve original retrieval gold and existing safety/recovery tests.
2. **POST-MVP-01 CPU foundation first:** choose one task and the smallest existing source set; specify caller/recipient, necessary versus optional conditions and finite read/context limits. Test relevant-but-unauthorized exclusion before Provider use, missing/conflicting/stale conditions, no-answer, deadline/budget termination and unchanged world/cognition. The initial slice must work without a model requesting data and must not scan global private Stores.
3. **POST-MVP-02 recoverable uncertainty before general future simulation:** distinguish unmodeled/insufficient from a proved hard-constraint failure; retain an internal next-query/alternative or explicit stop reason. Test one supported alternate proposal, one verified rejection and one budget stop through the real candidate/Resolution boundary, including late-generation refusal. Existing diagnostic Event Tree stays non-authoritative; feeding future branches into a new decision requires its own reviewed evaluation boundary.
4. **POST-MVP-06 Why lifecycle and POST-MVP-02 Where scheduling:** begin with one typed source of dynamics and explicit host scheduling, then evaluate priority/cost/diversity/expiry policies under fixed budgets. Do not freeze a universal weight formula or prefer guaranteed-success branches. Verify missed work is deferred rather than silently treated as impossible, multiple owners retain different Goals/knowledge, and a committed Event changes later evidence only through the proper Observation/cognition path.
5. **MVP-DEFER-05 independent LOD negotiation:** retain its approved coordinate/physical-model prerequisites; separately test cognitive effort, perceptual detail and physical precision requests plus conservative escalation. Coordinate their compute envelope only after each contract exists. Lower precision cannot omit a key validated consequence or authorize hidden data; a unified allocator remains unimplemented until measured.
6. **POST-MVP-01 optional model information needs last:** accept only registered request types under CPU necessity/scope/cost checks, filter retrieved results again and preserve no-access/no-evidence/no-budget distinctions. Test malicious/overbroad requests and bounded retries. Dual LLM is optional research, not a new MVP gate. Full association propagation, social experience, general physics and creator-platform plans retain their separate existing deferrals.

### Entity composition implementation sequence (POST-MVP-07; proposed, no code acceptance)

The following are ordered acceptance steps within the existing roadmap, not additional task IDs or a parallel TODO ledger. ARCHITECTURE.md owns responsibilities and DATA_CONTRACTS.md owns proposed record meanings; exact component schemas, registry APIs, migration layout and execution strategy remain to be validated. None of these steps was implemented or tested in this documentation update.

| Step | Minimum goal and dependency | Acceptance and boundary |
|---|---|---|
| 1. Existing-record audit | Start with Entity, pair-keyed Relationship, WorldState slots, installed causal/content policies and explicit persistence codecs. | Record current readers/writers, stable references and migration constraints. Open attributes, a codec registry and template IDs must not be relabeled as ECS or typed part relations. No bulk Core rewrite. |
| 2. Minimal Entity/Component model | After step 1, propose a small versioned definition/instance and trusted registry contract. | Identity/display/state/authority are separate; exact fields, types, units, multiplicity and dependencies validate; unknown kind/version and private-cognition duplication reject. Use existing canonical authorities, not a new Store. |
| 3. Declarative JSON loading | After step 2, adapt existing bounded parser, ContentValidator/Registry and controlled instantiation for the reviewed schema. | Two independent packages validate schema/version, duplicates, local-to-canonical references and required registrations. Bad/dangling references fail before installation; JSON carries no code/permission and cannot patch a running world. |
| 4. First composite prototype | After step 3, define a door assembly with separate panel, handle, lock, hinge and frame in fixture/package data. | Every part has independent identity and typed state; the parent does not own all behavior. Admit only registered semantics, no world/name-specific classes or dispatch. This is a future prototype, not current door functionality. |
| 5. Independent part interaction and relations | After step 4, specify structural, attachment and affected dependency contracts with current target authorization. | A visible eligible part can be targeted; a hidden child cannot be discovered through parent access. A detach candidate names the exact relation and preserves unrelated links/identity. Endpoints, cycles/cardinality and stale state are checked; no candidate mutates WorldState. |
| 6. Mechanism candidate calculation | After steps 2–5, select one reusable calculation over explicit immutable state/parameters/relations. | Same inputs/version/sample reproduce output; ordering/conflicting deltas and uncertainty are explicit. Random/time/model/I/O remain separate effects. Computation has no commit capability; do not claim all current policies are pure. |
| 7. Formal supported commit | After step 6, add only the necessary reviewed adapter/typed handler to existing Resolution/EventFactory/EventProcessor. | End-to-end success changes the intended canonical slots once; unsupported, conflicting, unauthorized or stale proposals do not. Revalidate original permit and prior state. No direct System writer, generic unvalidated patch or invented multi-record atomicity. |
| 8. Canonical recovery and branches | Before persistent acceptance of new records, review symmetric codecs and version/signature/registry dependencies alongside step 7. | Actual save, isolated verification, original-Timeline cold resume and fork tests preserve IDs, components, relation integrity and ancestor provenance. Tamper/unknown version/missing dependency rejects before publication; failures preserve the valid active Runtime and old tasks cannot reacquire write authority. Do not reinterpret old signed data or close ancestor debt. |
| 9. Second physical composition | After steps 7–8, define an independent box/body/lid/hinge fixture using applicable registered semantics. | The same engine and at least one shared mechanism work without production code changes for names/packages. Different component state may yield different supported results. Any genuinely new semantics require review, not forced reuse or fixed outcomes. |
| 10. Nonphysical composition | After steps 2–8, review organization/member/resource/business relation semantics separately from physical assembly. | One independent fixture verifies typed endpoints, resource/role scope and owner knowledge isolation through formal effects. Membership is not containment, consent or an information grant; no unimplemented social-experience/scoring capability is implied. Coordinate with POST-MVP-06 and MVP-DEFER-02/03, without implementing them wholesale. |
| 11. Controlled unfamiliar combinations | After the representation and applicable mechanism boundaries are demonstrated, integrate with POST-MVP-02's bounded review. | Unknown schemas cannot load/execute; missing mechanism coverage may request bounded evidence/completion or alternatives and otherwise ends unresolved. Tests distinguish verified hard-constraint rejection, unknown semantics and budget stop; no generated code installation or model-created authoritative entity. |

Current MVP priority stays unchanged: finish `ANCHOR-M2-01` real interaction/read-only feedback and the `ANCHOR-M3-01/02` visible desktop/save/restart/restore acceptance. The uncommitted read-only fix and its prior evidence remain separate from this proposal; no new test, compiler, real-model or GUI acceptance result is produced here. Preserve all existing deferrals, D3.2.4 freeze and its open Timeline-ancestor debt; this sequence starts no D4 implementation.

### Anchor M0.5 migration and active MVP work

M0.5 migrated the reusable CWUI PySide6 shell into `src/anchor_desktop/` without moving Core. Historical fresh-world work used independent compatibility fixtures to verify validated entry, Observation provenance and asynchronous input. The current public sample is Gray Domain Beyond; internal fixture definitions do not add public world choices. Initial scene evidence remains available to explicit observation rather than being appended to the opening. The current save slice adds signed manual saves, original-Timeline cold resumption and thin desktop save/restore controls. The default entry has no Demo gateway, fake save or simulated dialogue. The original `D:\CWUI` directory is preserved with a verified file archive; its synchronous optional live adapter is not a product adapter. Visible ordinary Windows GUI and product trust-root acceptance still remain. The following tasks record each removed or disabled prototype promise in this existing roadmap rather than silently dropping it:

| ID | Status / priority | Dependency | Why pending | Acceptance criterion |
|---|---|---|---|---|
| ANCHOR-M1-01 — world catalog and trusted host | IMPLEMENTED, pending ordinary desktop acceptance / P1 | Reviewed world-package loading and authorized `WorldProjection` contract | Two validated packages now enter a fresh Runtime through one host; initial facts are projected from authorized processed Events. Normal desktop execution with the configured local provider still needs direct acceptance. | Two different packages can be listed and entered through one host without world-specific Core branches; empty/misconfigured state is explicit. |
| ANCHOR-M1-02 — public world/archive projection | OPEN / P1 | ANCHOR-M1-01, public WorldNorms and player visibility projection | The prototype archive/history fields are provisional strings and cannot serialize canonical state. | Host supplies only allowlisted, recipient-authorized fields; hidden norms, private Events and cognition never reach UI. |
| ANCHOR-M2-01 — async player input and NPC dialogue | PARTIAL / P1 | ANCHOR-M1-01, typed Presentation and original Runtime permit/session/generation | The desktop submits free input through `PlayerInputTaskCoordinator`. Candidate-based physical input receives only method phrases exposed by the active typed Resolution adapter, and one bounded real local Ollama run completed a door change through Resolution/EventProcessor and authorized Observation/Presentation. A closed Resolution result code now distinguishes the already-satisfied state from confirmed failure; successful state changes remain Observation-backed, and safe result wording uses a separate Presentation contract. This does not establish general language quality, arbitrary mechanisms, NPC dialogue UI, or visible desktop acceptance. Without a configured local input provider, free input safely reports unavailable. | Free input runs off the UI thread; stale/cancelled work cannot commit; facts and action feedback remain typed and non-authoritative; supported physical actions reach a real EventProcessor commit. NPC dialogue requires a separate authorized recipient and delivery path. Ordinary visible desktop acceptance remains under ANCHOR-M3-02. |
| ANCHOR-M2-02 — history and mode availability | OPEN / P2 | ANCHOR-M1-02, ANCHOR-M2-01, explicit policy for each mode | Prototype history and simulation/director choices lacked approved product authority. | History shows only authorized completed facts, and unsupported modes remain disabled until their separate policy and tests exist. |
| ANCHOR-M3-01 — real save and restore UI | IMPLEMENTED IN TESTS; PRODUCT GUI ACCEPTANCE PENDING / P1 | ANCHOR-M1-01; signed content-state checkpoint codec; SaveManager and cold first-publication verifier | A host-specific explicit Scenario record allowlist now round-trips through WorldState, signed Bundle and SaveManager. `stage_cold_resume` resumes the signed original Timeline without a fabricated parent; `ColdRuntimePublisher` checks before first publication. Desktop save/list/restore uses thin DTOs and a background host. Independent interpreter tests with injected HMAC trust cover two worlds, resume and new Event; offscreen Qt tests cover save/reopen/restore/action. Ordinary Windows GUI using the product DPAPI trust root and full product screenshot acceptance have not been performed. | A visible ordinary Windows desktop run saves, exits, restarts, restores and continues in both worlds with the product trust root; damaged saves fail closed; no internal state reaches Qt. |
| ANCHOR-M3-02 — product verification and screenshots | OPEN / P1 | ANCHOR-M1-01 through ANCHOR-M3-01 | Automated/offscreen coverage and isolated-process recovery do not demonstrate an ordinary visible product run; NPC dialogue and authorized past-history browsing are not implemented. | A real desktop run with product trust and configured provider selects both world packages, enters, acts, saves, exits, restarts, restores and continues; screenshots derive from that run with no Demo gateway or fixed script. Unsupported dialogue/history remains explicitly unavailable until its authorization contract is implemented. |

Current UI and Presentation repair strengthens the existing ANCHOR-M2-01 and ANCHOR-M3-02 acceptance paths: Stage back closes the active session, task statuses end visibly for non-Event failures, and supported typed environment facts no longer expose raw instance/state identifiers. The save-list failure observed under sandbox `WinError 5` remains within ANCHOR-M3-01 product GUI acceptance; the interface reports it without claiming a save. Controlled visible click-through, configured model interaction, and complete ordinary-Windows save/restart/restore remain open under ANCHOR-M3-02. This is not a new duplicate task ledger.

The later acceptance-preparation check isolates the catalog failure to SaveManager's atomic catalog replacement under sandbox-remapped `LOCALAPPDATA`, without evidence that the ordinary Windows directory is unwritable. Listing a partial save directory now fails without initializing or changing recovery evidence; permission failure and later successful retry are covered in temporary-directory tests. Qt receives only a save-selection token and a Timeline count for this list. `ANCHOR-M3-01` still requires a successful visible product-path save, process exit, restart, verified restore and continued action in both worlds; `ANCHOR-M3-02` still requires controlled GUI observation and screenshots. The current Codex run of the focused desktop/Presentation tests reports 49 passed; this does not close either acceptance item or the separate D3.2.4 debt.

The history-first desktop layout keeps these task IDs unchanged. The stage now has a full-height authorized interaction stream, a compact status strip and adjacent input/submit/end-session controls; its world-state button opens a separate page over the same live session. This implements UI organization only. `ANCHOR-M1-02` still lacks a full recipient-authorized live archive projection, `ANCHOR-M2-02` still lacks a completed past-history browser, and `ANCHOR-M3-02` still requires controlled visible product acceptance. Do not equate the live in-session stream with durable authorized history browsing.

The follow-up UI polish keeps the same task IDs: `ANCHOR-M3-01` now has a read-only, fully verified save-availability query and separate no-save versus unavailable states, with actual restore still rechecking the save. `ANCHOR-M3-02` still requires a visible Windows pass of layout, input, save, exit, restart and restore. The in-session history stream is not a replacement for `ANCHOR-M2-02`'s future authorized past-history browser, and the world-state page is still bounded by `ANCHOR-M1-02`'s provisional public package projection.

The clarification/feedback repair remains within `ANCHOR-M3-02`: the typed clarification output is projected for the Chinese desktop from structured missing-information slots if the Provider supplies a question in another language; a request's history message and lifecycle status are separate. Controlled visible Windows testing must still verify continuous input, the final status for every request, and configured-model language behavior. This does not close the separate dialogue or authorized-history tasks.

`ANCHOR-M2-01` remains PARTIAL. The approved minimal contract now has observer-authorized request-local target handles, a service-owned pending clarification tied to player session and Runtime generation, and a separate Presentation-validated read-only observation result. Deterministic two-world tests exercise these bounded paths. Acceptance still requires broader ambiguous-target and cancellation/recovery coverage, reliable configured-model Chinese action and clarification behavior, and visible desktop confirmation. Do not call this general natural-language understanding or close `ANCHOR-M3-02` from offscreen tests.

P1 clarification-rebinding repair under the same `ANCHOR-M2-01`: pending options now retain their original canonical identities and existing state-slot continuity reads. Movement, target removal/replacement or relevant state changes expire the question; enumeration-only changes preserve its original option meanings. Resume rechecks current Observation authorization and the original Runtime bindings, including a final check inside the existing fence-protected dispatch boundary. Deterministic regressions cover both world packages and an interleaved formal move before dispatch. This repair does not complete general language, NPC dialogue or visible desktop acceptance. The Python package minimum is corrected to 3.10; minimum-version runtime testing remains open before claiming a supported-version matrix. Existing Timeline-ancestor debt and D3.2.4 freeze remain unchanged.

The earlier P0 diagnosis established the need for grounded targets, follow-up state and read-only inspection. Those three narrow contracts are now implemented in the working tree; real Ollama has produced a valid read-only observation without an Event but has also returned malformed or unnecessary clarification for a simple action. Model quality, semantic disambiguation and ordinary visible desktop use remain open acceptance evidence. Keep original gold and safety boundaries intact.


## Social physical vertical slice status

A runnable opt-in room now connects two NPCs, selected addressed speech, actual L1 evidence, exact Event-scoped comparison, formal experience Memory, governed new Goal creation and a later keyed-door Event. It reuses existing physics rather than waiting for a generic solver. See [scope and entry point](SOCIAL_CAUSAL_DESIGN.md#social-physical-room-slice).

| Remaining work / evidence | Trigger and current limit | V1.0 treatment | Suggested follow-up |
|---|---|---|---|
| Pickup, movable containment and drawer mechanics | Table/drawer hierarchy is static; key ownership is initially declared. Only the keyed-door interaction is dynamically adjudicated. | Not required to claim this bounded slice; do not advertise general physical interaction. | Next physical slice: governed ownership/location transfer with explicit constraints and restore tests. |
| Broader social comparison and revision | Only exact typed predicate/subject and explicit source-Event scope are comparable. Other properties/proof families and intervals defer; no global credibility. | Preserve narrow scope. | Extend a justified typed evidence rule and tests before broader D5/D6 or B4. |
| Experience supersession/revocation and historical Goal-policy attestation | v1 experiences are immutable proof-pair assessments; new evidence is another record. Goal creation has in-process governance and signed saved state, not a separately persisted policy execution proof. | State this limitation; no implicit historical authorization. | Separately review revision/grant lifecycle if a product flow needs it. |
| Desktop/model integration | New host is CLI/programmatic with explicit deterministic content policies, not Qt dialogue or arbitrary model semantics. | Separate visible-product acceptance remains open. | Wire only through existing Gateway/Observation/Presentation boundaries. |
| DecisionContext fixture compatibility (resolved) | The fixture now uses real EventProcessor/Runtime history assembly; a separate direct-call test asserts deferral. | Existing snapshot/owner/immutability guarantees and strict L1 history qualification are preserved. | Closed by the owner-specific social response task; see current acceptance results in REPOSITORY_STATUS.md. |
| Installation intermediate-state recovery | This world is initialized before execution; it does not install generated content mid-turn or resume partial installation. | Existing recovery limitations unchanged. | Follow the separately reviewed checkpoint admission policy when LWE needs it. |


## Owner specific social response status

Implemented a bounded, optional three-NPC room: same proposition, separately authorized recipients, owner-specific saved willingness, explicit supported/contradicted/insufficient evidence and different real action choices. The new slice reuses SocialExperience/v1, Goal governance and existing door physics. It changes no persistence/signature contract. [Runnable scope](SOCIAL_CAUSAL_DESIGN.md#owner-specific-social-response-slice).

| Remaining debt | Evidence and trigger | Current guarantee / V1 treatment | Next bounded increment |
|---|---|---|---|
| General Goal fulfillment beyond the declared condition | The [narrow completion loop](architecture/COGNITION.md#arch-source-185) is implemented for an exact Goal-bound, committed result fact actually consumed by its owner. Legacy/unconfigured Goals and missing post-restore consumption do not infer completion. | Completed state and condition survive verified checkpoints/forks; no general planner, automatic evidence reconstruction or separately persisted completion-policy proof. | Select a separately justified typed multi-action or current-state requirement before extending this condition. |
| Qualified-address B1 failure validation — P2 CLOSED | Historical defect: a qualified `object:ID` was looked up as a raw environment slot ID after Resolution had confirmed failure. Commit `c74f354` already repaired the validation lookup, private-result projection and event-time condition capture; published baseline `025a096` includes it. | Both supported address forms now commit legitimate missing-key failures, preserve their original signed references and leave the Goal active. Wrong-target bindings, malformed/unknown inputs and stale lock evidence remain rejected. | No further production repair is required for this item. Retain real room, owner-private result, B2/signed-save and stale-submission regressions; see [current reverification](REPOSITORY_STATUS.md#qualified-address-b1-reverification). No historical rewrite, new rule or blind retry. |
| General social aggregation | v1 retains individual proof-pair assessments, not a general policy for contradictory statements over time, reputation or semantic truth. | Exact Event-scoped comparison and owner isolation remain intact; not a full socialization claim. | Pick one typed evidence/claim scope before adding a temporal or revision lifecycle. |
| Non-rational behavior labels | Different willingness preferences are not a psychological diagnosis or measured reference-policy deviation. | No production non-rational classifier or new numeric thresholds are introduced; not a gate for this room. | Only pursue a separately justified reference policy and bounded decision contrast. |
| UI and broader perception | The optional mode is a production-component CLI host; the existing directed speech rule is not an acoustic propagation model. | No new player disclosure permissions; private assessment diagnostics are not Presentation output. | Integrate visible behavior through existing Gateway and Presentation contracts when requested. |


## JSON object and visual-detail vertical slices

Implemented: strict optional content v2, independent canonical objects with local placement/ownership and door-tool binding; real installed door adjudication; owner-target-bound coarse versus carried-object detail through the existing authorized Observation/Presentation path. The runnable JSON fixture and host use the same constructors for renamed content. This is a bounded advance of the [JSON objects and world state](architecture/WORLD_MODEL.md#arch-source-186), [authorized visual projection](architecture/PERCEPTION.md#arch-source-186-part-2), not general ECS acceptance or a unified LOD level.

Remaining bounded work: connect object-inspection intent to an authorized product entry when requested; define independently supported proximity/lighting/visibility evidence before generalizing beyond carried-object inspection; select one real object transfer/containment mechanism before implementing pickup or drawer motion. Room lighting in the developer host is explicit initialization, not generated from a description. Coarse observation does not discover a key's purpose or permission to use it.

Legacy ownership-only tools without explicit positions remain a compatibility boundary; new JSON placements always supply positions. The qualified-address B1 item above is closed by `c74f354` and subsequent reverification; installation-intermediate recovery debt remains separate and open. No historical proof/rule reinterpretation, automatic resume, generic physics, FOV/occlusion/acoustics, plugin lifecycle or shared budget coordinator is introduced. New codec types continue to need explicit registration and closed validation.


## Position driven observation slice status

Implemented the next bounded increment: JSON v3 supplies explicit shared observation-domain nodes, meter offsets, coarse/detail limits and detail recipients. Existing passage movement changes actual actor location; a new authorized observation can then disclose more detail about the same unchanged object. The runnable host supports one explicit `--approach` step. This supersedes the earlier slice's carried-object-only limitation only for explicitly configured valid range domains; it does not implement general geometric close inspection. [Contract](DATA_CONTRACTS.md#position-observation-contracts-v1-and-json-v3).

Remaining debt: validate a separately justified geometry/occlusion model before applying this open-domain approximation to enclosed or obstructed scenes; define evidence and formal updates before supporting continuous positions or orientation; connect player language/click intent through existing Gateway boundaries when requested. Lighting remains explicit canonical initialization in the developer host, not inferred from descriptions. There is no full visual LOD, acoustic propagation, perception scheduler, shared coordinator or autonomous investigation loop. Calibration, richer observation tasks and any new level contract remain separate decisions.

## State commitment and independent reach integration status

Implemented narrow extensions: explicit v2 state versus actor-action Goal conditions; owner-consumed state evidence can complete an observer's state Goal through existing governance; JSON v4 independently configures bounded door interaction reach and optional appearance using the same mechanism identity. V1 Goal meaning and v1/v2/v3 content remain compatible. Deterministic regressions exercise the observation/reach four-case matrix, private typed failure, stale submission rejection, actual L1, signed restore and child isolation.

Consumed reach feedback now uses the existing nonverbal proof capability and BehaviorFeedbackSnapshot/v2; [the versioned contract](DATA_CONTRACTS.md#consumed-physical-failure-feedback-v2) preserves v1 decoding, B2 and Bundle v2. A deterministic actual-NPC fixture validates fail -> consume -> prefer approach -> open, including cold restore and sibling isolation. State-Goal completion remains separately tested; the full earlier combined multi-NPC fixture has not been claimed as a single acceptance run. Future categories need their own explicit historical rule, applicability semantics and negative tests; no generic learning, B4 or coordinator is implied. Missing old consumption/application remains deferred rather than automatically reconstructed.


### Next bounded work: physical mechanisms and LOD

Extend one actual physical mechanism or authorized observation task at a time, with formal state provenance, deterministic behavioral contrast and restore/fork tests. The current reach model uses explicit one-dimensional shared-domain coordinates, not occlusion or general geometry. Exact intent/method matching does not cover semantic paraphrases. Feedback history retention and repeated historical verification need scale measurements before larger worlds; this is performance debt, not a claim of a demonstrated V1 correctness failure. Checkpoint-only durability, missing historical consumption deferral and separate visible desktop acceptance remain explicit limits. No shared LOD coordinator or generalized learning is authorized by this milestone.


## Minimal physical contract follow-up

Completed a bounded portion of the entity representation foundation: [typed physical state/relations and JSON v5](DATA_CONTRACTS.md#physical-state-and-transition-contracts-v1-json-v5), pure v1 boolean-transition model substitution, independent formal commit revalidation, and signed checkpoint/branch tests. This does not complete general ECS or the broader physics/LOD roadmap.

Next meaningful slice: select one installed transition result, define its narrowly authorized observable projection, and let an existing NPC/player interaction path propose that operation from qualified evidence. Keep model declarations and choice policy separate from causal adjudication. Do not expose the current internal rule/state dictionary to the player to create apparent integration.

Deferred debt: exact co-location is a bounded reach assumption, not a geometry service; numeric declarations do not implement force/material response or conversion; physical relation kinds do not yet support detach/transfer/continuous propagation; v5 remains subject to the existing small proposal budget. Choose separate validated contracts and deterministic evidence before extending those capabilities. Physical result Observation/B2 eligibility, generalized Goal comparison, backend model disagreement, performance scaling and installation-intermediate recovery need their own justified slices. No unified LOD coordinator, new persistence guarantee or generic plugin lifecycle is implied.


### Physical result Observation increment

Completed the first owner-private Boolean transition result -> canonical processing evidence -> authorized Observation -> actual ordinary AgentTurn/L1 slice. This supersedes the preceding projection prerequisite only for `boolean_transition_applied`; B2 eligibility remains deferred. [Contract](DATA_CONTRACTS.md#committed-boolean-result-observation).

Next bounded task: propose one installed operation from the owner's qualified decision context and verify a subsequent behavioral difference without exposing internal state/rule dictionaries. General physical perception, player rendering, geometry/FOV/occlusion, numeric dynamics and shared LOD coordination remain future work. The unresolved desktop terminal-state diagnostic remains separate; no lifecycle fix has been claimed.


### Typed contextual cognition increment

Implemented a narrow, transient typed Belief-to-action matcher on existing governed records, with exact source/consumption qualification and unchanged-history applicability. Actual reach failure -> Belief revision -> approach -> open is tested independently of BehaviorFeedback ranking; later evidence replaces the contextual judgment. [Contract](DATA_CONTRACTS.md#typed-contextual-belief-decision-view).

Remaining work: define selective dependency-based applicability before retaining a judgment across intervening Events; separately justify tool-sensitive and multi-target matching, positive physical outcome semantics and durable inference policies. Current views are not restored consumption authority, and host configuration is explicitly reinstalled. No generalized B4, shared LOD coordinator or new persistence guarantee is implied.


Within the existing contextual cognition direction, remaining design work includes distinguishing rule compatibility from subjective credibility and world-fact admission for hypotheses outside supported typed domains. General natural-language compatibility checks, confidence calibration and handling of impossible/irrational cognitive content need explicit policy, uncertainty and negative-case validation; they are not implemented by documenting the principle. Preserve existing B4, sample-count, learning and other NO-GO boundaries; do not treat this as approval for a general hypothesis engine. See [cognitive governance](architecture/COGNITION.md#arch-source-31).

## 物品交互进展与后续边界

已实现首个同地点、独立、无人持有物品的受治理拿取：数据配置资格、纯模型候选、位置／held_by 联合提交、原 actor 私有结果和普通 L1。签名检查点与分叉继续使用既有机制。尚待后续任务：产品输入路由、宿主政策自动重装配契约、关系查询性能；容器／搜索／放下／容量／死亡掉落／所有权转移不属于本次能力。不得将本纵切称为通用库存或物理引擎。

拿取纵切已补齐失败候选的政策与负向关系上下文复核，并扩展类型正确的错误候选、完整冷恢复状态及实际 L1 消费回归。该修复不增加规划、库存、自动恢复或新认知修订；宿主政策装配与 checkpoint-only 崩溃限制继续适用。


Contact: ankorgine@outlook.com
