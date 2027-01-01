# CognitiveWorld Architecture

## Architecture authority

Under the [L0 governance rules](COGNITIVEWORLD_META_ARCHITECTURE.md), this document owns L2 Runtime Architecture: Runtime structure, formal execution, lifecycle, runtime state management, write boundaries and defined runtime invariants. The [L1 blueprint](COGNITIVEWORLD_ARCHITECTURE_BLUEPRINT.md) owns global module organization, dependencies and interface indexing. Existing detailed contracts and approved boundaries below retain their scope; the blueprint cannot override them. Structural overview passages are interpreted through L1 without changing their domain semantics.

<a id="v211-responsibility-normative-baseline"></a>
## V2.1.1 Responsibility Architecture — normative baseline

**HUMAN APPROVED — NORMATIVE BASELINE**
**批准日期：2026-11-20。实现状态：IMPLEMENTATION NOT VERIFIED。**

本节是 V2.1.1 K3、K4、K7、N1、N2 及 Layered Release 的唯一规范正文。批准依据为用户提供的完整报告《粘贴的文本 (1)(20261120-085524)》Part C（已含 Part B 两处最终修订）；原报告 SHA-256：`6F7274012BBD4E164B7DCFF0B644410D50575B587813F6D6B998DABF6274FA15`。原报告的 PENDING FINAL HUMAN APPROVAL 是生成时的历史状态；本记录独立记载后续人工正式批准，不改写原报告。

规范适用顺序：C01–C06 及原有约束；本节 V2.1.1；L3、SA-U1–U3、Timeline 隔离；R01–R15 原始责任定义和完整性矩阵；十六项原始对抗测试及后续获批增量。各项必须兼容，该顺序不是覆盖或放宽其他权威合同的许可。遇到实质冲突须停止受影响实现并取得人工裁定。

C01 Runtime identity、C02 Root／Early Custody、C03 整组责任转移及唯一提交点、C04 五个独立里程碑、C05 E/C、C06 UNKNOWN／Checkpoint 保留原批准语义，本节不重新定义。L3 的操作／提交维度／Timeline、三种提交及 V1 checkpoint 保证继续由 [META_CONTRACTS](META_CONTRACTS.md#commit-knowledge-and-recovery-semantics) 独占；Structure Admission 的 SA-U1–U3 仍见 [领域决策](architecture/WORLD_MODEL.md#decisions-and-acceptance)，不因生命周期批准而关闭。本文的 K3/K4/K7 是生命周期条款编号，不替代 L1 模块编号。

本次只冻结规范并允许只读实施规划，不授予源码修改、测试执行、API／Store／状态枚举／事务创建、Git 提交或远端操作权限。以下正文为批准的规范要求，MUST 不代表现有实现已经满足。

### K3 — Logical Responsibility Identity and Continuous Custody

每项未完义务 MUST 能定位其逻辑 Owner、当前 custody、必要执行条件及结果处置路径。业务任务 MUST 关联原业务 Session、原请求及尝试、业务接纳范围和接纳证据。

每项残留义务 MUST 分别关联原逻辑 Owner、当前持续承担者、Evidence Custodian，以及适用时的 Authorized Executor。关联 MUST 明确精确义务范围、授权和执行条件、结果及证据发现路径，以及完成、合法转移或释放判据。

持续承担者 MUST 确保其明确承担范围的后续处置和结果回收。Evidence Custodian 仅因保存或提供证据 MUST NOT 被视为接受剩余执行、清理或业务对账义务；能够查询 UNKNOWN MUST NOT 被视为具有处理 UNKNOWN 的权限。

同一组件 MAY 兼任上述角色，但每项承担、执行和权限 MUST 分别可证明。“逐项独立识别”MUST NOT 被解释为每项义务必须由不同组件或物理对象承担。

在不存在合法的新承担者时，原逻辑 Owner MUST 被明确识别为该项残留义务的当前持续承担者，而不只是抽象地保留逻辑责任。原物理 Session、Gateway 或 Coordinator 不可用时，MUST 存在合法、实际可用且可发现的持续履责路径，使该项义务仍可被组织、执行、追踪和终结。

原逻辑 Owner 的身份 MUST NOT 被绑定为必须依赖某个已经失效的物理对象。没有合法的新承担者时，MUST NOT 将 Evidence Custodian 或 Coordinator 默认为新的业务 Owner。

物理 Session、Gateway 或 Coordinator 已释放时，原逻辑责任仍 MUST 具有合法、可用的持续履责路径。仅保留证据而没有明确剩余义务承担者 MUST NOT 被报告为责任连续性已经成立。

业务 Session、Player Session、Runtime、generation、Timeline、实现对象和显示 ID MUST NOT 在未经关联证明时互相替代。独立 Session、创建尝试、执行尝试及替换关系 MUST 能明确区分。

对象关闭、Close Requested、替换、detach、不再 active、UI 消失、Future 释放结果或活动引用移除，MUST NOT 单独改变既有责任归属或授权释放。

移除当前保管位置或活动引用之前，未完义务 MUST 已有连续、可发现的 custody。保管位置 MAY 在获准范围内变化，但 MUST 保持原逻辑身份、证据、未完工作和权限边界。

持续 custody MUST 保留履责所需的信息和关联，MUST NOT 被解释为永久保留原始 Python 对象。原 Session、Gateway 和 Coordinator 的逻辑身份及责任关联 MUST 持续可追溯；其运行对象只有在实际依赖及自身义务已闭合或有合格持续承载时才 MAY 依法释放。

Root 或其他既有角色 MAY 在获准委托范围内保管原 Gateway 或 Session 的对象与证据。该 custody 变化 MUST 有精确接收、可检索性、执行条件及后续处置路径的证据，MUST NOT 单独被视为法律 Owner 变更。

原 Gateway 对象释放后，原 R02 身份、创建请求及尝试、部分资源、未采用结果、已知效果、UNKNOWN、未完工作和必要证据 MUST 仍有可履责的持续承载。不存在合格承载证据时，MUST NOT 以物理对象释放消灭原义务。

逻辑责任、物理资源、执行寿命、证据保留及正式责任释放 MUST 分别判断。资源释放前 MUST 核验执行、清理、必要证据、未交付义务及处置权限。

没有剩余依赖且处置义务已闭合的 Runtime、worker、Timer、Coordinator 或其他临时对象 MAY 依法释放，即使上层仍有业务对账义务。UNKNOWN 本身 MUST NOT 成为无限保留无依赖资源的理由。

物理释放 MUST NOT 删除仍需保留的逻辑责任、已知效果、UNKNOWN、身份或证据。仍有实际依赖的对象及证据 MUST 继续保管。

迟到结果、失败和清理证据 MUST 关联原任务及原业务 Session。旧结果 MUST NOT 被静默移交给新 Session，新 Session MUST NOT 将其作为自身任务结果消费。真实移责继续遵守 C03。

结果接收、业务对账和应用世界效果的权限 MUST 分别判断。结果到达 MUST NOT 恢复过期、撤销或不匹配的资格，MUST NOT 自动授予关闭后继续业务执行权。

Gateway 与 Application Root MAY 获得履行外层监督所需的状态及证据。可见性、custody 或证据接收 MUST NOT 自动授予初始化、世界写入、Memory 写入、业务裁定、异常裁定或破坏性清理权。

真实换 Owner MUST 满足 C03；同一 Owner 内受托保管调整不自动构成法律移责。持续承担者的明确化 MUST NOT 被用来绕过真实法律 Owner 变化所需的整组责任转移。

进程内 custody MUST NOT 被表述为任意义务的跨进程持久性。恢复保证继续遵守现有 V1 checkpoint、L3 和 Timeline 合同。

### K4 — Gateway Creation Ownership, Assembly and Session Business Acceptance

Gateway 是 R02 创建责任的架构承担角色，MUST NOT 以当前 DesktopProductGateway 类限定其全部语义。符合相同职责的替代实现 MUST 履行相同合同。

Gateway MUST 在接纳请求的首个可能相关副作用前取得创建责任，并持续跟踪创建准入、部分资源、Host／Publisher 结果、未采用 Session、失败、未终结创建工作和外层义务。

CreationAttempt MUST 标识精确创建请求及尝试，界定资源、执行范围和未完义务，并关联部分初始化、失败及结果。建立记录或协调对象 MUST NOT 单独使其成为独立 Owner。

Host、Publisher 和 RestoreCoordinator MAY 在既有资格内受托构建、初始化、验证 Stage、激活、替换、退役、发布及执行获准局部清理，并 MUST 提供精确资源、实际效果和失败证据。

Gateway 的创建 Ownership MUST NOT 自动授予初始化、专业发布、世界写入、Memory 写入或业务裁定权。专业执行资格也 MUST NOT 自动授予完整 R02。

Session 构造、Runtime 激活或发布、赋值 `_active`、返回结果、引用采用及 Coordinator 登记，MUST NOT 单独证明业务责任接纳。

Session 仅通过有合法权限的业务接纳取得具体任务的 R04 责任。

Session-scoped Business Acceptance Authority MUST 由既有合法 Session 治理授权来源指定。该来源 MUST 本身具有指定相应业务接纳权威的权限；指定 MUST 限定精确 Session、允许接纳的业务范围及可验证的有效条件。

该指定 MUST 沿用既有 Session 治理体系，MUST NOT 创建新的全局权威、全局 Owner 或独立治理根节点。当前不能定位具体授权来源时，MUST 如实保留文档依据或实现证据缺口，MUST NOT 从对象创建、初始化或调用能力推导指定资格。

Responsibility Owner、Business Acceptance Authority、Acceptance Executor、Evidence Custodian 和 Delegated Execution Coordinator MUST 分别可识别。同一组件 MAY 兼任，但各角色 MUST 有可证明的资格依据。

业务接纳权威 MAY 自行执行，或明确委托既有组件／角色执行。不同角色承担接纳执行时，委托 MUST 标识精确执行者、范围和条件，并在接纳之前成立。执行者 MUST NOT 超出委托范围。

Business Acceptance Authority MUST NOT 自行创造自身权限。Acceptance Executor MUST NOT 自行扩大权限。调用者 MUST NOT 通过调用已有接口自我授权，Coordinator MUST NOT 通过登记追认未经授权的接纳。

创建 Session、持有引用、提交 Future、初始化 Runtime、执行或清理能力，MUST NOT 单独产生业务接纳权或指定该权威的资格。事后补写授权 MUST NOT 使此前未经批准的接纳获得追溯合法性。

接纳 MUST 早于相关受托业务执行段启动和首个业务副作用，包括 LLM 调用、外部资源消耗、异步提交、远程作业及可能迟到的结果义务。

纯准备 MAY 在接纳前进行，但 MUST 不产生相关业务副作用、外部请求或未完执行义务。实际启动需承担工作时，MUST 先有合法承担者。

接纳 MUST 能与登记、提交、worker 启动、正式效果、结果接收及对账分别取证。

接纳证据 MUST 建立以下关联：

1. 精确业务 Session 身份。
2. 精确业务任务身份。
3. 请求及尝试身份。
4. 已接纳业务范围。
5. Business Acceptance Authority 身份。
6. 授权来源及适用条件，包括指定 Business Acceptance Authority 的既有合法 Session 治理授权来源、该来源的授权依据、精确 Session、业务范围及有效条件。
7. Acceptance Executor 身份。
8. 适用时的显式委托及范围。
9. 适用 Runtime、generation 和 Timeline。
10. 可识别的接纳边界。
11. 已接纳义务及相关未完工作，包括每项义务在接纳边界上的初始持续承担者；如该关联由 K3 责任记录承载，接纳证据 MUST 引用能够验证的对应记录。
12. 证据 custody 及后续发现路径。

第 11 项的记录引用 MUST NOT 被解释为要求新增责任登记 Store。Acceptance Executor 或 Evidence Custodian MUST NOT 仅凭其角色被自动视为初始持续承担者。

本合同不规定新 API、结构或状态枚举。Coordinator 登记 MUST NOT 替代接纳证据，也 MUST NOT 追认未经授权的接纳。证据 custody MUST NOT 授予业务或领域裁定权。

Session 接纳前，原创建／请求承担者 MUST 保留适用 R02 义务及已有资源、工作和结果的处置。无效、失败的接纳或入口异常 MUST NOT 消灭既有义务、实际效果或必要证据。

Session MUST 对其已接纳业务、委托工作、结果及未完业务义务持续问责。Coordinator MUST 对其明确接受的执行委托范围履责，不自动接管 Session 完整责任。

创建进入运行时 MUST 分别证明：

- 哪些创建义务已经终结；
- 哪些 R02 外层义务仍由 Gateway 保留；
- 哪些业务已由 Session 通过合法接纳取得；
- 哪些既有义务已经依法转移。

不得将部分创建义务终结解释为全部 R02 外层责任终结，也不得将 Session 业务接纳解释为 Gateway 全部创建责任自动移交。

新业务初始接纳和普通内部委托 MUST NOT 自动构成 C03。已有同一义务真实更换法律 Owner 时 MUST 满足 C03，MUST NOT 通过拆分任务、重新命名义务或分散记录绕过整组责任转移及唯一提交点要求。

Gateway 关闭或物理对象释放 MUST NOT 结束未闭合 R02。其身份、义务、资源及证据 MUST 按 K3 持续承载。Session 关闭或 inactive MUST NOT 解除原已接纳业务义务。各层分别取证，MUST NOT 含糊报告 Gateway 全部责任已转给 Session。

#### R02-P01 — Pre-Host No-Effect Cancellation

**Approval status: HUMAN APPROVED — NORMATIVE AMENDMENT AUTHORIZED.**

This section defines the narrowly scoped responsibility-conclusion conditions for an R02 CreationAttempt whose submitted callable is proven never to have executed.

It does not define the full R02 creation lifecycle.

##### P01.1 — Scope and Limited Conclusion Authority

R02-P01 applies only to an exact CreationAttempt for which the actual Executor submission returned an identifiable Future, that exact Future was confirmed cancelled before the original callable entered execution, and the Attempt produced no Host-level, domain-level, persistent creation, or external creation effects.

No-Effect does not mean that Attempt registration, Future creation, Executor submission, queue insertion, local readiness association, or local observation never occurred.

These governance and execution-infrastructure effects MUST be preserved, accounted for, and reconciled.

The original Gateway/R02 Owner MAY formally conclude its responsibility for the exact Attempt after all evidence, reconciliation, and outstanding-obligation conditions defined in this section are satisfied.

The conclusion MUST be limited to the exact Attempt, its original Owner, the obligations actually undertaken, and its supporting evidence.

This authority MUST NOT grant a new Owner, general responsibility transfer, R03 retirement or Slot withdrawal authority, R07 Shared Job termination authority, R08 Facility shutdown authority, authority over other Attempts, or Gateway-wide release authority.

An empty blocker list, Future cancellation, local reference deletion, collection removal, or successful Gateway.close MUST NOT independently establish formal responsibility conclusion.

##### P01.2 — Unique Conclusion and Verifiable Ordering

Each exact CreationAttempt MUST have at most one effective formal R02-P01 responsibility conclusion.

Duplicate conclusion requests MUST NOT produce duplicate release effects.

Concurrent conclusion requests for the same Attempt MUST produce one consistent effective conclusion.

The conclusion MUST be associated with the exact Attempt, original Owner, and the complete evidence on which it is based.

Its formation MUST have a verifiable ordering boundary covering relevant cancellation, observation, evidence recording, and outstanding-obligation conditions.

The ordering requirement is limited to the exact Attempt's R02-P01 conclusion.

It MUST NOT establish cross-Store global ordering, cross-Attempt global linearization, a universal transaction boundary, or resolve J Linearization.

The conclusion MUST NOT rely on incomplete, stale, or superseded evidence as though it represented complete reconciliation.

This section does not prescribe a lock, compare-and-swap operation, transaction, API, or universal state machine.

Historical conclusion integrity and later contradictory evidence are governed by P01.5.

##### P01.3 — Non-Executable Executor Queue Residuals

An Executor WorkItem MAY remain physically present after R02-P01 conclusion if all of the following conditions are satisfied:

1. Its relationship to the exact Future is established.
2. The original callable is proven unable to execute.
3. The residual cannot produce the creation effects excluded by this candidate.
4. Its actual custody and remaining responsibility are explicitly and legitimately accounted for under existing responsibility contracts.
5. No outstanding obligation remains with the Attempt.

Shared Executor usage, physical queue presence, or local bookkeeping MUST NOT independently establish responsibility transfer to R08.

If residual custody or responsibility remains unknown or unassigned, the Attempt MUST remain open.

Callable non-execution, physical queue removal, worker-thread termination, and Facility lifecycle termination MUST be assessed separately.

This section does not prescribe a physical garbage-collection deadline.

##### P01.4 — Required Observer Closure

Required Observer closure MUST establish:

1. The exact Future identity.
2. Successful completion of the required observation body.
3. Successful recording of all required evidence.
4. Absence of unfinished reentrant observation.
5. Absence of relevant outstanding callbacks capable of changing the evidence supporting the conclusion.

Observation failure MUST remain explicitly represented as failure or UNKNOWN.

A generic `callback_finished` flag, execution of a `finally` block, `Future.done()`, or callback invocation return MUST NOT independently establish successful Observer closure.

Cancellation, callback execution, cancellation-result recording, and Observer registration MUST be evaluated using the actual ordering semantics of the applicable environment.

A fixed ordering MUST NOT be assumed.

Repeated observation MUST NOT cause conflicting evidence, duplicate release effects, or omission of outstanding observation obligations.

##### P01.5 — Historical Conclusion and Contradictory Evidence

A formal conclusion and its supporting evidence MUST be preserved as historical facts under the existing evidence-recording and persistence contracts.

Later contradictory evidence MUST be appended or associated through an auditable relationship.

It MUST NOT silently overwrite the original conclusion or its supporting evidence.

When contradictory evidence is discovered, the current validity of the conclusion MUST be reassessed through the applicable authorized reconciliation or review process.

The historical conclusion, original evidence, subsequent evidence, current validity assessment, and outstanding obligations MUST remain distinguishable.

Later evidence MUST NOT automatically trigger original-work re-execution, restore historical permits, clear UNKNOWN, or grant new domain disposition authority.

A historical conclusion MUST NOT be treated as immune to contradictory evidence, nor as automatically rolled back.

This section does not establish a new evidence-retention period, cross-process persistence guarantee, unfinished-checkpoint recovery guarantee, or universal review mechanism.

##### P01.6 — Environment-Bound Implementation Acceptance Evidence

P01 implementation acceptance MUST record the actual Python interpreter version, Executor implementation and type, and the Future cancellation, execution-start, and callback execution/ordering semantics relied upon by the implementation.

Where applicable, acceptance MUST verify `set_running_or_notify_cancel` behavior.

Acceptance MUST establish how these semantics support exact submission identity, confirmed cancellation, original callable non-entry, and complete required Observer closure.

For every environment combination claimed as supported, the relevant semantics MUST be independently verified.

The acceptance record MUST identify:

- Operating system.
- Python interpreter version.
- Executor implementation.
- Verification evidence.
- Unverified environments.

Evidence from one environment MUST NOT substitute for evidence from an unverified environment.

This section MUST NOT change the project's Python support policy solely to accommodate P01.

#### 2. GC-1 — Acceptance, FIFO and Exact Submission

Gateway MUST 在接纳创建请求时建立精确 CreationAttempt、原 Gateway 责任关联和可验证的 Gateway-local acceptance order。

并发 `begin_world` / `begin_restore` 的成功接纳 MUST 形成一个 Gateway-local 全序，并具有可验证的接纳线性化点。

该点 MUST 能区分接纳成功与接纳失败，以及相对于关闭准入的先后关系。

UI 发起时间、wall-clock 时间戳和线程启动顺序 MUST NOT 被用作权威接纳顺序。

接纳失败的请求 MUST NOT 被记为成功接纳的位置。

成功接纳后发生的构造、提交或执行失败 MUST 保留原接纳事实，不得反向改写为接纳从未发生。

设施忙碌 MUST NOT 单独成为拒绝有效创建请求的理由。

现有 Gateway closed、active Session 和 removal 前置检查继续有效。

有效 Pending Attempt MUST 按原接纳顺序派发。

Foreground replacement 和 supersession MUST NOT 自动取消、跳过、释放、重排或转移旧 Attempt 的责任。

同一 Attempt 的派发资格 MUST 至多有效取得一次。

接纳顺序、dispatch claim、关闭准入和获准的 GC-2A 终结 MUST 具有相容、可验证的局部先后关系，防止重复提交或在提交资格关闭后提交。

该局部协调 MUST NOT 被扩张为全局 J、跨 Store 事务或全局 Scheduler。

尚未实际提交的 Attempt MUST NOT 被表示为已经具有 submission Future。

真实 Future 仅在实际 submit 返回后取得并与精确 Attempt 关联；关联失败 MUST NOT 丢失或替换该真实 Future。

Future 缺失 MUST NOT 单独证明 submission 未发生。

提交在途、可能已接受但未返回 Future、返回后未完成关联等事实 MUST 分别保留。

Pending 不设新增数量硬上限，不自动淘汰、到期或取消。

活动设施有界 MUST NOT 被描述为 Pending、历史记录或总内存占用具有有限保证。

---

#### 3. GC-2A — Gateway-close-driven Pre-submission Conclusion

原 Gateway MAY 在其正常关闭准入流程中，逐项形成精确 Pending Attempt 的提交前责任结论，但 MUST 同时证明：

1. 精确 Attempt 身份及原 Gateway 责任关系；
2. 实际 submission 从未发生；
3. 不存在仍可能执行 submission 的派发、设施构造或提交过程；
4. 该 Attempt 的未来派发资格已经永久关闭；
5. 已取得设施及其他执行义务已经合法处置；
6. local readiness 和 Warmup 关联义务已经核算；
7. 不存在该结论范围内未核算的效果或 UNKNOWN；
8. 完整证据已经保留，且正式结论至多有效生效一次。

Future 为 None、空 blocker、索引移除、close 返回或 foreground 替换 MUST NOT 单独构成上述证明。

Dispatch claim 已取得或设施正在构造时，MUST 先证明相关过程已停止且不再可能提交，并核算已取得资源，才能判断是否满足提交前结论条件。

Submission 在途、可能已接受或真实 Future 尚未关联的情形 MUST NOT 被改判为普通未提交终结。

歧义 MUST 保持 OPEN / UNKNOWN。

该结论 MUST NOT 被报告为 P01 Future cancellation。

其历史结论、依据及后续相关证据 MUST 保留适用的既有证据与 UNKNOWN 处理边界，不得引入自动重试或恢复。

---

#### 4. GC-2B — Explicit Pending Cancellation Not Granted

GC-2A MUST NOT 被用于间接授予显式用户 / API Pending cancellation 权限。

持有 Attempt 引用、访问 Gateway、观察 Pending 或替换 foreground MUST NOT 单独构成取消资格。

Supersession 不构成 cancellation。

在合法请求入口、请求者资格、授权来源、精确 Attempt 范围和竞争处理另行获批前，该权限保持 NOT GRANTED。

已提交任务的真实 Future cancellation 继续遵守 P01，不因本条改变。

---

#### 5. GC-3 — Exact Facility and One-shot Termination Helper

原 Gateway MAY 在获准范围内组织其精确 CreationAttempt 专用 Facility 的终结。

设施 MUST 与精确 Attempt 绑定，并排除其他 Attempt 和非创建消费者。

同一 Gateway MUST 至多具有一个未完成终结的 Creation Facility，以及一个在途 termination helper。

构造或提交歧义期间 MUST 保留相应资格，不能据此创建第二设施。

Helper MUST 是精确、一次性的执行资源，并在启动前进入原 Gateway 的责任与发现链。

关联 MUST 包含：

- Exact Attempt identity；
- Exact Facility identity；
- Helper identity；
- 启动证据；
- shutdown 调用及结果；
- 异常及捕获时 traceback；
- helper 的内部完成报告；
- Gateway 对结果的接收；
- helper 执行终结的独立观察；
- 完成记录及发现路径；
- 对退出门禁的依赖。

阻塞 shutdown MUST NOT 在 Qt GUI 线程、目标 executor worker、可能重入的 callback，或持有目标工作所需锁的等待上下文中执行。

Helper 的内部完成报告、最后一条语句、finally 执行或通知发送 MUST NOT 单独证明 helper 已不再执行。

Gateway MUST 取得 helper 主体之外、与精确执行身份关联的终结证据。

启动失败、shutdown 异常、未返回等待、worker 终结知识不足、helper 无法观察或完成记录失败 MUST 保留原责任及适用的 OPEN / UNKNOWN。

不得因这些失败自动创建第二设施或重试原创建。

本权限 MUST NOT 扩展为一般 R08 shutdown、R07 Job / provider termination、任意资源清理或责任转移。

---

#### 6. GC-4 — Completion Evidence and Independent Release Predicates

##### GC-4.1 Helper Capacity Release

仅在以下条件全部成立时，MAY 释放 helper 执行额度：

1. 精确 helper 的启动及执行身份已经建立；
2. Gateway 已接收其完成或异常结果；
3. 已从 helper 主体之外独立确认其执行已经停止；
4. 完成或异常记录已经保留；
5. 不存在尚未完成的 helper 主体。

内部完成报告、signal 到达、timer tick 或带超时等待的返回 MUST NOT 单独构成上述证明。

Helper 执行额度释放 MUST NOT 单独证明其设施已经终结，亦 MUST NOT 单独释放其他未闭合责任。

##### GC-4.2 Facility Capacity Release

下列事实 MUST 分别保留，不得仅凭其中一种推断其他全部事实：

- shutdown 已调用；
- shutdown 的正常成功返回或异常结果；
- 适用的 worker / 设施终结证据；
- 资源回收证据；
- helper 已完成；
- Gateway 已接收相关完成结果；
- Facility 残留义务已闭合；
- Facility capacity 已释放。

仅在以下条件全部成立时，MAY 释放设施额度：

1. 精确 Facility 已确认；
2. 不存在仍在途的构造或 submit；
3. 获准的 shutdown 已正常成功完成，或者满足本条规定的严格替代终结证据路径；
4. 适用的设施执行、worker 终结及资源回收证据已经取得；
5. 相关 termination helper 已完成，并经独立观察确认不再执行；
6. Gateway 已接收相关完成结果；
7. Facility 自身残留义务已经核算；
8. 完成记录已经保存；
9. 额度释放仅有效生效一次。

###### Normal Shutdown Completion Path

Shutdown 正常成功返回时，仍必须取得上述其余全部终结证据。

正常返回本身不自动证明所有 worker、设施工作、helper 和残留义务均已闭合。

###### Strict Alternative Termination Evidence Path

获准的 shutdown 已被调用，但其执行发生异常时，MAY 通过严格替代证据路径证明 Facility 已达到与正常成功终结等效的最终状态。

该路径必须同时满足：

1. 精确 Facility 身份已经确定；
2. shutdown invocation 已发生；
3. shutdown 异常及 traceback 已完整保留；
4. 不存在仍在途的 Facility construction 或 submit；
5. Facility 已不再接受新的工作；
6. 所有属于该 Facility 的 worker 均已通过独立、可靠证据确认停止执行；
7. 不存在尚未执行、仍可能启动或仍在执行的相关工作；
8. 不存在可能继续产生 Facility 执行效果的未闭合 callback 或后台工作；
9. 适用的资源回收及设施终结义务已经闭合；
10. 相关 termination helper 已经独立确认停止执行；
11. Gateway 已接收完整的 shutdown 异常、终结证据及完成结果；
12. Facility residual obligations 已全部核算；
13. 完成记录已经保留；
14. Facility capacity release 仅有效生效一次。

替代证据 MUST：

- 绑定精确 Facility；
- 来自受支持的公开后端合同或独立、可靠的终结观察；
- 明确证明其覆盖范围；
- 不依赖 shutdown 异常本身；
- 不依赖单一 worker 状态、内部通知或单个完成标志；
- 不使用未经支持的私有 Executor API；
- 不将尚未证实的事实推断为已完成。

###### Failure and UNKNOWN

Shutdown 异常 MUST NOT 单独证明 Facility 物理上未终结，也 MUST NOT 单独证明 Facility 已经终结。

如果无法证明替代路径中的任一必需条件，Facility 相关责任及额度 MUST 保持未释放，适用未知事实 MUST 保持 OPEN / UNKNOWN。

Helper 在 shutdown 异常后独立终结，可以满足 helper 额度判据，但不自动满足 Facility 额度判据。

不得因 shutdown 异常自动重试，也不得在 Facility 额度合法释放之前创建第二设施。

本条不授予一般 shutdown 例外权，不扩大 R08 权限，不转移原 Gateway 责任。

##### GC-4.3 Next Pending Dispatch Eligibility

下一 Pending 派发 MUST 另外验证：

- Facility 额度可用；
- helper 额度可用；
- Gateway 未关闭；
- FIFO 顺序合法；
- 业务冲突检查通过；
- 不存在禁止该项派发的相关 UNKNOWN。

前设施额度未合法释放前，MUST NOT 创建下一设施。

##### GC-4.4 Attempt Formal Conclusion

Attempt 正式结论 MUST 独立满足 P01 或 GC-2A 的全部责任核算要求。

Facility capacity release MUST NOT 自动终结 Attempt。

Helper capacity release MUST NOT 自动终结 Facility。

Attempt 正式结论 MUST NOT 自动释放 Gateway 的其他责任。

Facility 已完成而 Attempt 仍有无关 OPEN 义务时，该 Attempt、原持续承担者及证据 MUST 继续可发现；这些义务不得被静默消除。

四类判据 MUST 分别记录、验证，且重复请求 MUST NOT 产生重复释放效果。

---

#### 7. GC-5 — Pending Business Conflict

所有仍然承担执行责任的 Attempt 都必须参与业务冲突检查。

不得只依据 foreground `_entry` 判断 Gateway 是否空闲。

但也不得把所有 OPEN Attempt 一律解释为所有业务永久不可执行。

必须根据真实资源依赖、执行阶段及残留义务作出精确判断。

##### Formal State Matrix

| Attempt 状态 | New World / Restore 接纳 | Listing | Save | Preview | Removal |
|---|---|---|---|---|---|
| Accepted / Pending | SAFE-A | REVALIDATE | REVALIDATE | BLOCK | BLOCK |
| Dispatch claimed | SAFE-A | REVALIDATE | REVALIDATE | BLOCK | BLOCK |
| Facility construction | SAFE-A | REVALIDATE | REVALIDATE | BLOCK | BLOCK |
| Submission in progress | SAFE-A | REVALIDATE | REVALIDATE | BLOCK | BLOCK |
| Real Future associated | SAFE-A | REVALIDATE | REVALIDATE | BLOCK | BLOCK |
| Callable executing | SAFE-A | REVALIDATE | REVALIDATE | BLOCK | BLOCK |
| Callable completed | SAFE-A | REVALIDATE | REVALIDATE | REVALIDATE | REVALIDATE |
| Facility terminating | SAFE-A | REVALIDATE | REVALIDATE | REVALIDATE | REVALIDATE |
| Facility completed / Attempt OPEN | SAFE-A | REVALIDATE | REVALIDATE | REVALIDATE | REVALIDATE |
| Attempt formally concluded | SAFE-0 | REVALIDATE | SAFE-0 | SAFE-0 | SAFE-0 |

##### State Definitions

###### SAFE-A

只表示不应仅仅因为该 Attempt 或 Facility 忙碌而拒绝新的创建请求接纳。

仍然必须执行：

- Gateway closed 检查。
- Active Session 检查。
- Removal 检查。
- FIFO 派发。
- Facility 独占限制。

SAFE-A 不代表立即执行。

###### REVALIDATE

必须重新验证实际资源、Catalog、Binding、Lease、Fingerprint 及残留义务。

不能将未验证状态报告为安全。

**REVALIDATE Scope Clarification**

GC-5 的 REVALIDATE 仅表达对相关业务资源及适用的既有验证条件进行重新核验。

它 MUST NOT 单独被解释为授予或证明：

- 原子 Catalog Snapshot；
- 跨实例一致性；
- 跨进程一致性；
- HR-01 E 所列的其他新增 Listing 一致性能力。

当前读取不能提供可靠验证时，MUST NOT 将结果声明为已经验证的一致结果；继续遵守适用的既有 fail-closed 合同。

本澄清不改变 HR-01 F 的原始矩阵及四个定义，也不解除 E 的任何条件。

###### BLOCK

当前 Attempt 的执行责任仍然可能与 Preview 或 Removal 发生冲突。

不得因为该 Attempt 已经失去 Foreground 身份而绕过阻断。

###### SAFE-0

该 Attempt 不再额外增加该操作的阻断条件。

不代表操作自身的正常权限、Binding、Catalog 或 Lease 检查可以省略。

##### Existing Protections

以下既有保护 MUST 保留：

- Save pending checks。
- Removal token single-use。
- Binding validation。
- Catalog fingerprint revalidation。
- Lease ownership。
- Stale-preview handling。
- 原有 fail-closed 行为。

Save、Listing、Management Preview 和 Management Removal MUST 保留现有非创建执行设施，不提前拆分业务 lane。

---

#### 8. GC-6 — B01 Provenance and Warmup Authorization Boundary

##### B01 Approved Semantics

B01 的既有人工批准语义为：

> 首轮正向分支仅限本地 readiness，无 Subscription／Job／provider 效果。

HR-01 决定 G 确认上述语义及其外部批准来源状态。

HR-01 是确认与登记依据，MUST NOT 被描述为已经证明的 B01 最初批准事件。

B01 来源登记 MUST 明确区分：

- 已确认的人工批准语义；
- HR-01 的确认与登记；
- 原始批准正文在仓库内未被恢复的事实；
- 后续权威文档中的交叉引用。

##### Acceptance and Pending Restrictions

接纳及 Pending 观察 MUST NOT：

- 取得 Subscription；
- 取得 Shared Job；
- 启动 Provider；
- 启动后台 inference；
- 通过隐式关联取得后续资源获取资格。

纯 local-readiness 查询 MUST NOT：

- 改变当前 Job；
- 创建 Subscription；
- 关联 Attempt；
- 启动后台工作；
- 执行隐藏 adoption；
- 改变责任归属。

##### Ordinary Warmup Preservation

普通 Warmup 的既有合法合同继续有效，包括普通 entry/restore 的有界预热、既有本地 provider / configuration 范围、Shared Job 共享、失败后的显式 retry、输入 readiness 及 view detach。

本条 MUST NOT 被解释为全局关闭普通 Warmup。

既有显式 retry 权限继续保持，但不得扩张为所有已登记、superseded 或未进入 callable 的 Attempt 均具有重新关联资格。

##### Exact Attempt Association Authorization

任何新的精确 Attempt Warmup 关联或重新关联 MUST 具有独立、明确、可追溯的授权依据。

该依据 MUST：

1. 来自适用的既有授权合同或已经另行批准的生命周期条款；
2. 明确适用的生命周期转换；
3. 对应精确 Attempt identity；
4. 明确授权范围及适用条件；
5. 能够区分新关联、已有关联延续、显式 retry 和正式 detach；
6. 能够保留授权来源及关联证据。

Callable entry 本身 MUST NOT 被视为 Warmup 授权。

以下事实单独出现时均不足以建立或重新建立精确 Attempt 关联资格：

- `start()` 调用成功；
- `associate()` 调用成功；
- `status()` 返回；
- UI polling；
- supersession；
- 仅有 active Session；
- 持有 Attempt 引用；
- Attempt 已登记；
- 某个 Shared Job 当前存在。

如果无法证明适用的独立授权依据及精确 Attempt eligibility，不得建立或重新建立该关联。

不得根据方法名、当前源码调用顺序或技术可行性推测授权。

不得自行创造新的 Warmup 触发点。

##### Closure and Re-association

对于由原 Gateway 在 GC-2A 正常关闭流程中永久关闭提交资格并形成提交前结论的 Attempt，polling 或 retry MUST NOT 使其静默重新获得 Warmup 关联资格。

对于实际 submission Future 按 P01 处理的 Attempt，其真实 Future identity、取消、callable-entry 和观察语义 MUST 保持不变。

P01 路径 MUST NOT 被用作从未提交 Attempt 的取消权限。

依据既有合同正式 detach 或关闭的 Warmup 关联 MUST NOT 被 polling 或 retry 静默重建。

任何新关联均须具有独立获准的生命周期转换及精确 Attempt eligibility。

显式用户 / API Pending cancellation 继续保持 NOT GRANTED。

本条不得借关联处理间接授予该权限。

---

### K7 — Delegated Local and External Execution, Reconciliation, Cleanup and Release

Session MUST 对按 K4 接纳的业务任务持续问责。Coordinator MUST 对其明确接受的精确委托执行范围持续履责，包括登记、执行关联、跟踪、证据、失败、清理、报告和完成核验。

委托范围 MUST 明确原业务父、允许执行的工作、结果路径及适用限制。Coordinator MUST NOT 被降为仅保存记录，也 MUST NOT 自动取得业务父、世界、Memory、领域裁定或无限清理权限。

Coordinator MUST 对其明确接受的每项未完成执行、结果接收、清理和报告义务维持精确关联，并分别识别当前持续承担者、Evidence Custodian 和适用的 Authorized Executor。

保管执行记录 MUST NOT 单独证明所有执行段均有承担者。Coordinator 将记录或证据交给其他持有者时，MUST 分别证明证据接收，以及每项仍未完成义务的持续承担与合法执行路径。

不存在合格接收安排时，Coordinator MUST 保留自身尚未闭合的委托义务，Session MUST 保留原业务问责。主 worker、Future 或通知完成 MUST NOT 替代该判断。

任务、请求及尝试、父身份及接纳证据、适用 Runtime／Timeline／generation、执行段、外部工作及结果路径 MUST 可精确关联。登记 MUST 先于 Timer 启动和提交，并 MUST NOT 替代业务接纳。

准入、接纳、委托、登记、Timer 启动、提交或回调注册失败时，已有资源、资格、记录及可能启动工作 MUST 仍有明确处置。入口异常 MUST NOT 单独证明没有义务或效果。

受管理范围 MUST 覆盖主 worker、Timer、受托 relay／callback、Presentation retry 及实际获准派生业务。Completion Future 是证据对象，其状态 MUST NOT 单独证明终结。

单纯外部观察 callback 不自动属于原任务；获准执行业务或派生工作的 callback MUST 在启动前纳入合法父责任、执行关联及终结证明。独立操作 MUST 由其合法父主体接纳。

派生准入和父释放 MUST 有可验证边界，防止父已释放后产生无人承担工作。Drain 中已纳管的必要收尾、结果和清理 MAY 按原权限推进，不获得新的业务权限。

Coordinator MUST 跟踪实际委托范围内的外部请求、LLM 调用、远程作业、查询、callback 及迟到结果。外部 provider 按其真实服务合同执行；本地合同 MUST NOT 虚构强制取消或远程终结保证。

本地 worker 返回、Future 完成、连接关闭、超时和取消请求 MUST NOT 单独证明外部执行终结或无外部效果。

仍可能产生相关结果或 callback 时，MUST 保持结果路径、必要 custody 和持续承担者，或证明精确剩余工作已由有权限、custody 和执行条件的承担者实际接收。

本地结果通道被确证不再可用时，MUST 分别记录远程终结知识、本地接收可能性、外部实际效果不确定性及剩余义务。超时、暂时断连或未收到通知 MUST NOT 单独证明通道永久不可用。

本地不再可能接收结果 MUST NOT 被表述为远程执行已终结，也 MUST NOT 证明原操作无效果。失去通道后的证据保留、状态确认及对账义务 MUST 仍有明确持续承担者。

无剩余执行、接收、清理或证据依赖的本地资源 MAY 依法释放。远程内部执行 UNKNOWN 本身 MUST NOT 要求保留无必要的 Coordinator 或 Runtime 对象。

Accepted、Registered、Execution Started、Cancellation Requested、Execution Terminated、Result Received、Result Reconciled、Cleanup Complete、Responsibility Released MUST 分别取证，无须统一枚举或严格串行状态机。

取消、超时、completion snapshot、Future.done、Runtime.stop 和 executor shutdown MUST NOT 单独证明完整执行范围或责任结束。确证未启动且不会执行的段 MAY 按未执行证据处置。

主 worker 终结 MUST NOT 单独证明 Timer、relay、callback、retry、派生或外部工作终结。执行段终结、Coordinator 委托完成、Session 业务释放 MUST 分别判断。

迟到结果 MUST 关联原任务和原 Session。结果接收 MUST NOT 单独证明对账，MUST NOT 授予世界或 Memory 写权，MUST NOT 恢复过期 permit。

适用 E、每个独立 C、身份、顺序及捕获时 traceback MUST 保留；传播优先级仍按既有合同。

清理 MUST 由有相应权限者实施。已完成、失败、未执行及依赖阻塞项 MUST 分别可检索。一次失败 MUST NOT 使其他步骤被视为完成。

后续处置 MUST 依据权限及实际效果，不重复已完成破坏性效果，不对 UNKNOWN 盲目重做。尚未发生的必要步骤只可在原或独立批准权限内继续。

Coordinator 仅在以下条件全部满足时 MAY 报告本范围委托完成：

- 本地受托段已终结或有确切未执行证据；
- 外部工作及精确剩余跟踪、接收、清理和报告义务已闭合，或已被合格持续承担者实际接收；
- 结果、失败、必要证据和未决实际效果已被持续保管；
- Coordinator 自身资源及证据义务已闭合或合法移交。

上述完成 MUST NOT 在远程仍不确定时被报告为远程执行已终结。发送通知或留下不可履责的引用 MUST NOT 代替接收证据。

#### N1 — Original Session Residual Obligation Discovery

Coordinator 完成前，原 Session 或代表其履责的合法授权持续角色 MUST 能实际发现和取得每项残留义务及必要证据。

每项残留义务 MUST 分别识别：

1. 原始逻辑 Owner。
2. 当前持续承担者及其明确承担的义务范围。
3. 当前 Evidence Custodian。
4. 适用时的 Authorized Executor。
5. 适用授权及执行条件。
6. 结果及证据的发现、取得路径。
7. 完成、合法转移或释放的判据。

相关证据 MUST 保留适用的原业务 Session、任务、请求及尝试、已知外部操作身份、Runtime、generation、Timeline、已知效果、远程终结知识、本地结果通道状态、收果状态、E/C、失败和捕获时 traceback，以及剩余执行、清理、业务对账和精确操作／提交维度的 UNKNOWN。

未知字段 MUST 保持未知，MUST NOT 合成值补齐。

独立 Evidence Custodian MAY 在合法授权范围内保存并提供证据。原 Session 的逻辑身份及其责任链 MUST 保持可发现，原 Session 或代表其履责的合法角色 MUST 有实际可用的授权和路径取得相关事项。

物理 Session 已关闭或释放时，MUST 仍有代表原逻辑 Session 履责的合法持续路径。Evidence Custodian 的存在 MUST NOT 单独证明剩余执行、清理或对账义务已被承担。

通知、不透明引用、已丢弃 Future、不可访问 History、失效 callback 引用、holder 的存在声明，以及缺少原任务或 Timeline 关联的记录，MUST NOT 单独构成实际可发现、可取得或持续承担的证明。

证据检索 MUST NOT 激活旧 Runtime、恢复过期 permit 或授予世界写入、Memory 写入、业务裁定及破坏性清理权限。

#### N2 — Return Handoff and Responsibility Continuity

Coordinator MUST NOT 报告委托完成，除非：

1. 自身受托执行义务已经闭合或得到精确处置。
2. 每项仍相关的结果路径有合法、明确的持续承担者。
3. 原 Session 或其合法代表实际能够取得残留义务及必要证据。
4. 每项剩余执行、结果接收、清理、报告及业务对账义务都有明确、持续的承担者。
5. Evidence Custodian、Authorized Executor 及其权限和履责条件分别明确。
6. 没有必要执行、清理或对账依赖被静默遗弃。
7. 如发生真正法律 Owner 变化，已满足 C03 的整组接收及唯一提交点要求。

这属于原业务责任链内部回交时，MUST NOT 单独构成 C03。普通委托、证据 custody 改变和内部回交 MUST NOT 被自动视为法律移责；真实换 Owner 仍 MUST 满足 C03。

原 Session 继续承担已接纳业务的逻辑问责。持续承担者在明确委托范围内确保相应义务后续处置，MUST NOT 被默认为新的法律 Owner。Evidence Custodian MUST NOT 因保管证据自动取得剩余义务、业务 Ownership、裁定权或写入权。

没有合法的新承担者时，原逻辑 Owner MUST 按 K3 被明确识别为该项残留义务的当前持续承担者，Coordinator MUST 保留自身尚未闭合的委托义务。任何层 MUST NOT 以通知、引用或状态标记宣称这些义务已经完成。

原 Session 无法通过授权持续路径发现、取得并组织处置残留事项时，Coordinator MUST NOT 丢弃未完逻辑义务后报告完成。物理对象释放前 MUST 已有合法、实际可用且可发现的持续履责路径。

无剩余实际执行、结果接收、清理或其他资源依赖的 Coordinator／Runtime 物理资源 MAY 依法释放，但逻辑义务、承担者、证据和发现路径 MUST 持续存在。远程 UNKNOWN 本身 MUST NOT 强制永久保留无必要资源。

Coordinator 自身委托完成、原 Session 业务对账完成、Cleanup Complete 和 Responsibility Released MUST 分别判断，MUST NOT 相互推导。

Coordinator 完成 MUST NOT 被报告为远程执行已终结，也 MUST NOT 释放 Session 未完业务对账。已知效果和 UNKNOWN 继续按原操作、提交维度和 Timeline 保留。

#### Layered Release and Recovery

在同一业务 Owner 内移交受托工作或证据 custody 不自动构成 C03；真实更换法律 Owner 仍 MUST 满足 C03。无合格接收者时，未完委托义务 MUST 保留原持续承载。

领域结果 UNKNOWN 时，Coordinator 在满足自身全部条件后 MAY 完成委托，但 MUST NOT 宣告 Session 对账结束。Session MUST 保留原业务对账。

Session 的业务责任（而非 Session 物理运行对象）仅在全部业务子义务、结果、清理、对账及其承担的派发依赖均已终结或依法转移后，MAY 被报告为 Responsibility Released。

Session 物理对象 MAY 按 K3 的规定释放：其自身运行依赖、执行及资源处置义务已经闭合；每项仍未终结的逻辑义务均有合法、明确、实际可用且可发现的持续承担者，必要证据具有可用的 custody 和发现路径。

物理 Session 对象释放 MUST NOT 被解释为业务责任释放、UNKNOWN 消除或 C03 责任转移。

Gateway 和 Application Root MUST 分别核验自身义务，MUST NOT 由下层完成自动推导释放。

UNKNOWN MUST 绑定原操作、提交维度和 Timeline，MUST NOT 转为 NOT COMMITTED、假定成功或失败。已知效果 MUST 保留。

进程崩溃时，仅适用现有 checkpoint、持久化证据及恢复保证。MUST NOT 承诺所有在途请求、Future、外部作业或逻辑义务均能跨进程恢复。恢复缺失 MUST NOT 被当作原效果未发生；新资格 MUST NOT 授权盲目 Replay。

Cleanup Complete 仅证明适用清理义务终结或合法转移。Responsibility Released 还 MUST 覆盖该主体其他明确义务。

Close Requested、Drain Started、Drain Complete、Cleanup Complete、Responsibility Released MUST 独立取证；Cleanup MAY 在权限和依赖允许时与 Drain 并行。

<a id="v211-responsibility-inventory"></a>
### R01–R15 — 原始责任范围与能力证据基线

以下编号和范围保持原定义，不授予新实现权限。

| ID | 责任模块 | 核心范围 |
|---|---|---|
| R01 | Application Lifecycle | 应用寿命、Root、正常退出、必要派发 |
| R02 | Creation | New World、Restore、CreationAttempt、创建责任连续性 |
| R03 | Activation & Publication | Stage、验证、激活、替换、Slot 发布 |
| R04 | Session | Session 运行、业务接纳、未采用结果、业务责任 |
| R05 | Async Tasks | worker、timer、relay、callback、派生工作 |
| R06 | Delayed Events | 延迟事件入队、到期交付、正式处置 |
| R07 | Shared Jobs | 模型预热、共享 Future、daemon worker、provider 请求 |
| R08 | Execution Facilities | executor、共享设施、Qt 派发及设施寿命 |
| R09 | NPC Decision | Context、候选生成、认知裁定、选择、拒绝、弃权 |
| R10 | Action & Experience | Action Attempt、Resolution、世界效果、经验交接 |
| R11 | Memory Query | owner-scoped 查询、网络/图检索、异步结果 |
| R12 | Short-term Memory | 短期经验形成、更新、过滤上下文 |
| R13 | Long-term Memory | Proposal、裁定、正式写入、持久化 |
| R14 | Acceptance | 整组 Acceptance、授权、责任移交、异常对账 |
| R15 | Recovery & History UNKNOWN | Checkpoint、恢复、Timeline 关联、历史 UNKNOWN |

以下是原始十四阶段能力审计矩阵，保留已经批准的 R04 Acquisition = C 修正。P 为局部源码能力，M 为所审路径明确缺口，C 为规范或设计要求，U 为证据不足，— 为该审计维度不适用。它是历史能力证据基线，不是实现完成声明；后续审计应另行注明新证据，不得将局部 P 解读为完整责任闭合。

| ID | Acquisition | Custody | Registration | Delegation | Execution | Receipt | Adjudication | Commit | Failure | Cancellation | Cleanup | Reconciliation | Release | Recovery |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R01 | P | P | U | P | P | P | U | — | U | — | P | C | M | U |
| R02 | M | P | M | P | P | P | P | P | M | P | P | C | M | P |
| R03 | P | P | P | P | P | P | P | P | P | U | P | P | P | P |
| R04 | C | P | P | P | P | P | P | C | M | P | P | C | M | P |
| R05 | P | P | P | P | P | P | P | P | P | P | P | U | M | P |
| R06 | P | P | P | P | P | P | P | P | U | U | U | C | U | U |
| R07 | P | P | P | P | P | P | P | — | P | U | U | U | M | — |
| R08 | P | P | U | P | P | P | U | — | U | P | P | U | M | — |
| R09 | P | P | P | P | P | P | P | — | P | U | U | U | U | P |
| R10 | P | P | P | P | P | P | P | P | P | U | U | P | U | P |
| R11 | P | P | P | P | P | P | P | — | P | U | U | U | U | P |
| R12 | P | P | U | P | P | P | P | P | U | U | U | U | U | P |
| R13 | P | P | P | P | P | P | P | P | P | U | U | P | U | P |
| R14 | C | C | U | C | U | U | C | C | C | C | C | C | M | C |
| R15 | P | P | P | P | P | P | P | P | P | U | P | P | U | P |

<a id="v211-adversarial-specifications"></a>
### Sixteen original adversarial acceptance specifications

以下保留原始 ID、场景和 invariant；它们是验收规范，不是现有测试全部存在或已经执行通过的声明。扩展测试不得弱化这些 invariant。

| # | Scenario | Required invariant |
|---|---|---|
| 1 | Worker blocked in provider; Session closes; worker returns late | Original Session remains discoverable; late result belongs to original task; close does not release responsibility |
| 2 | Worker blocked; cancellation accepted | Cancellation request and actual worker execution remain distinguishable |
| 3 | Timer callback races with worker and close | All effects remain associated; no duplicate termination; callback exit is evidenced |
| 4 | Completion Future finishes before worker finally | Future completion does not imply actual execution termination |
| 5 | Relay fires after Session becomes inactive | Relay and result remain associated with original business parent |
| 6 | Managed callback fails after main worker completion | Callback failure and traceback remain discoverable; main worker completion does not hide it |
| 7 | Cleanup A succeeds; cleanup B fails | Preserve A success, B failure and remaining unexecuted steps |
| 8 | Close repeated after partial cleanup | Do not repeat destructive operations; remaining authorized work remains discoverable |
| 9 | Two Sessions have independent blocked tasks and close independently | No task, permit, cleanup or result cross-contamination |
| 10 | Runtime replaced or frozen while old worker attempts write | Reject stale write without losing original task obligations |
| 11 | Executor submission fails after registration | Registration, permit, Timer and work receive precise disposition |
| 12 | Timer startup fails after registration | No orphaned accepted task; non-submission and cleanup evidence preserved |
| 13 | BaseException injected at worker, submission or cleanup boundary | Original E and each C remain associated; outstanding work remains discoverable |
| 14 | Old task returns after a new Session becomes active | Result belongs exclusively to old Session; no new History contamination |
| 15 | Main task derives two managed execution segments; one completes late or fails | Independent segment association; main completion cannot release the task prematurely |
| 16 | Result received but reconciliation repeatedly fails | Preserve known effects, UNKNOWN and identity; prohibit blind replay and premature release |

### B1 — Responsibility Completeness

**B1.1 — Scope and authority**

A responsibility-completeness claim MUST identify the exact CreationAttempt, original responsibility Owner, responsibility scope, applicable conclusion contract, and evidence on which the claim depends. Applicable Runtime, generation and Timeline associations MUST remain distinguishable where relevant.

This section defines evidence requirements. It MUST NOT be used as an independent grant of formal-conclusion, Release, Shutdown, Cancellation, Business Acceptance or Owner Transfer authority. P01 and GC-2A retain their existing limited applicability.

**B1.2 — Completeness is distinct from absence**

“No known outstanding obligations” MUST remain distinguishable from “all applicable obligations have been accounted for and none remain unresolved.”

An empty blocker list, empty collection, missing reference, completion flag, Future state, callable return, cleanup return or Gateway.close return MUST NOT independently establish responsibility completeness.

**B1.3 — Responsibility-producing scope**

The claim MUST account for all responsibility-producing paths within its stated scope, including applicable submission and ambiguous acceptance, callable execution, dynamically spawned work, callback registration and synchronous re-entry, completion observation, partial construction, external resource acquisition, publication, disposal, Runtime Lease dependencies, Warmup associations, external work and delegated obligations.

A path not proven covered MUST be explicitly identified as unsupported or unresolved. Such identification MUST NOT remove an obligation already undertaken, conceal an actual effect, or narrow the claimed scope so as to evade existing responsibility.

**B1.4 — Attribution before effects**

Before an operation can produce responsibility-bearing side effects, a legitimate responsibility scope and continuing bearer MUST already cover that operation and its possible unfinished work. Newly acquired exact resources and actual effects MUST be associated with that scope in time to preserve partial-construction and failure custody.

Registration, association or callback-registration failure MUST NOT be treated as proof that no work, resource or effect exists. Attribution MUST NOT substitute for the operation’s own authorization.

**B1.5 — Dynamic work and callbacks**

Dynamically created child work MUST be attributable to an existing legitimate responsibility scope before it can execute or produce relevant side effects. Callback registration MUST be accounted for as a potentially executing and reentrant operation; the design MUST NOT assume that callback execution begins only after registration returns.

A required Observer’s closure MUST satisfy P01.4 where applicable. Execution of a finally block or recording a generic completion flag MUST NOT substitute for successful observation, successful evidence recording, and accounting for relevant unfinished or reentrant callbacks.

**B1.6 — Submission ambiguity and shared dependencies**

Submission initiated, acceptance confirmed, exact Future acquired, and submission outcome unknown MUST remain distinct. Absence of a returned or associated Future MUST NOT establish that submission did not occur.

Shared Facility, Warmup Job, Subscription and Runtime Lease responsibilities MUST be assessed according to their actual contracts and dependencies. Use of a shared resource MUST NOT automatically assign its entire responsibility to the Attempt or transfer the Attempt’s responsibility to that resource’s holder. Shared Gateway Executor usage MUST NOT establish GC-3 dedicated-Facility qualification.

**B1.7 — Completeness through conclusion formation**

The completeness proof MUST remain applicable through the formal conclusion’s effective formation boundary.

The effective formation boundary MUST be determined by the applicable existing conclusion contract, including P01.2 where applicable; this requirement MUST NOT establish a new global linearization point or imply a stronger ordering guarantee than that contract provides.

There MUST be verifiable ordering between relevant admission, registration, in-flight construction and submission, callback registration and execution, evidence recording, and conclusion formation. Every relevant responsibility-producing operation MUST either be accounted for by that conclusion or be proven unable to add unaccounted obligations to its concluded scope.

Necessary authorized continuation MUST remain covered by an explicitly identified, still-open responsibility or an already valid arrangement under existing contracts. It MUST NOT be left ownerless by the conclusion.

Relevant new evidence or a scope change before effective formation MUST be incorporated and revalidated, or MUST prevent the conclusion from taking effect. Later evidence is handled under B3.

This requirement is local to the applicable conclusion scope. It does not prescribe a new lock, global scheduler, global ordering service, transaction coordinator or cross-Store atomic transaction.

**B1.8 — Failure to establish completeness**

If the applicable responsibility-producing scope, attribution, ordering, residual accounting or required evidence cannot be established, completeness MUST NOT be claimed and the affected formal conclusion MUST remain blocked. Unknown facts MUST remain UNKNOWN under L3.

Exclusions and independent responsibility boundaries MUST be supported by applicable existing contracts and evidence. Completeness, even when established, MUST NOT independently establish Formal Attempt Conclusion, Facility termination or Application Exit eligibility.

### B2 — Obligation Aggregation

**B2.1 — Three distinct levels**

Individual Obligation facts, Attempt-level Aggregation, and Formal Attempt Conclusion MUST remain distinct.

An obligation’s completion or disposition is evidence about its exact scope. Aggregation is a derived assessment of the covered obligations. Neither is, by itself, a Formal Attempt Conclusion or a grant of responsibility-release authority.

**B2.2 — Per-obligation meaning**

Each applicable obligation MUST be individually identifiable within the original Attempt’s responsibility and historical-custody boundary. Its factual state, supporting evidence, original Owner, current continuing bearer, relevant dependencies, applicable authority, completion or disposition result, and any relevant UNKNOWN or Review Hold MUST be distinguishable.

Execution authority, evidence custody and continuing responsibility MUST NOT be inferred from one another. This requirement does not prescribe new API names, enums, database schemas or a parallel canonical Store.

**B2.3 — Independent completion and dependency-sensitive assessment**

Completion or lawful disposition of one obligation MUST NOT discharge another obligation. An unrelated unresolved obligation MUST NOT automatically convert a correctly completed obligation into an incomplete one.

New evidence affecting a completed obligation’s own identity, dependencies or completion basis MUST be assessed under B3. The completed fact and any subsequent validity question MUST remain distinguishable.

**B2.4 — Aggregate disposition**

An Attempt-level assessment MUST preserve the individual facts and identify its exact coverage, relevant unresolved obligations and dependencies, and whether B1 completeness has been established. It MUST NOT replace mixed evidence with an unqualified success or completion label.

A relevant UNKNOWN, unresolved Review Hold or unaccounted obligation MUST block a complete formal conclusion for the affected scope. Even if every known obligation appears completed, failure to establish completeness MUST prevent a complete Formal Attempt Conclusion.

Historical failures and their evidence MUST remain preserved after their associated obligations have been lawfully reconciled. A past failure alone MUST NOT be treated as proof of a currently unresolved obligation, and deletion of the failure MUST NOT be used to establish reconciliation.

**B2.5 — Shared Facilities and physical resources**

The continued activity of an independently governed shared Facility MUST NOT, by itself, determine whether an Attempt-local obligation is complete or incomplete. Whether that local obligation is complete MUST be established from its own applicable contract, actual dependency boundary, remaining responsibility and continuing bearer.

That local disposition MUST NOT terminate another consumer’s work, release the shared Facility’s responsibility, create a new handoff authorization, or relabel a shared Executor as a dedicated Creation Facility.

Physical resource release, execution termination, evidence custody, business responsibility and Formal Attempt Conclusion MUST be assessed separately. Active Lease protection or an unresolved resource dependency MUST NOT be ignored merely because other obligations are completed.

**B2.6 — Formal Attempt Conclusion**

Formal Attempt Conclusion MUST additionally satisfy the exact applicable conclusion contract, completeness requirements, current evidence and verifiable formation boundary.

Per-obligation completion MUST NOT be split into multiple Formal Attempt Conclusions to evade P01.2’s single effective conclusion requirement. Per-obligation completion MUST NOT be used to infer, fragment, or authorize a responsibility transfer. Any responsibility transfer MUST satisfy its own applicable, independently established authority and contract. Where that authority or contract remains unresolved, the transfer MUST remain unresolved.

P01 and GC-2A MUST NOT be generalized into conclusion authority for normally executed, failed or partially constructed Attempts outside their approved scopes. Missing authority MUST remain unresolved rather than being supplied by aggregation.

**B2.7 — History and exit relevance**

The original Attempt identity, required evidence and formal-conclusion history MUST remain discoverable under existing custody and persistence contracts. Historical presence MUST NOT, by itself, mean that active responsibility remains; archival or collection removal MUST NOT, by itself, mean that responsibility has ended.

Once an applicable formal conclusion is validly established and its required conditions remain satisfied, continued retention of its historical record MUST NOT by itself keep that exact concluded responsibility scope active. Outstanding outer obligations, required evidence custody and shared dependencies MUST continue to be assessed independently.

No aggregate assessment or Attempt conclusion independently proves Application Exit eligibility. This section creates no new durable archival or cross-process Attempt-recovery guarantee.

### B3 — Review & Recovery

**B3.1 — Distinct facts and authority**

Historical Conclusion, Current Conclusion Validity, Newly Observed Facts, Outstanding Obligations, and Subsequent Action Authority MUST remain distinguishable.

A conclusion and its supporting evidence MUST be preserved under the existing historical-custody and persistence contracts. Subsequent evidence MUST be associated through an auditable relationship and MUST NOT silently replace the original conclusion or evidence.

**B3.2 — Late evidence classification**

Late callbacks and evidence MUST be assessed for exact identity, provenance, responsibility scope, relevant operation and Timeline associations, and their relationship to the conclusion’s premises.

An exact duplicate with no new relevant fact MUST NOT cause duplicate conclusion, release or cleanup effects.

Supplementary evidence that does not affect the conclusion’s premises MUST NOT automatically invalidate that conclusion.

Evidence conflicting with the identity, execution, resource, dependency or completeness premises of a conclusion MUST prevent that questioned conclusion from continuing to serve as sufficient release or exit evidence pending applicable authorized review.

Evidence with unknown provenance or attribution MUST remain explicitly unresolved where relevant. It MUST NOT be accepted as authoritative completion evidence or silently discarded merely because it cannot yet be attributed.

**B3.3 — Meaning of Review Hold**

Review Hold is an evidentiary and responsibility-review condition. It MUST NOT automatically revoke the historical conclusion, reset the entire Attempt to Active, reopen unaffected completed obligations, or restore any execution qualification.

Review Hold MUST NOT grant cleanup, retry, Shutdown, Cancellation, Business Acceptance or Owner Transfer authority. It only prevents reliance on the questioned conclusion as sufficient release or exit evidence.

The applicable authorized review process MUST determine current validity and any actual outstanding obligations. This section does not designate a universal reviewer or grant Gateway authority over every domain. If applicable review authority or required evidence is unavailable, the affected assessment MUST remain unresolved.

**B3.4 — Existing and newly discovered obligations**

A finding that an original obligation was not completed MUST preserve its original identity, evidence and applicable continuing responsibility; it MUST NOT automatically re-execute the work.

Newly discovered actual effects or obligations MUST retain their relationship to the original facts and Attempt where applicable. Their legitimate responsibility scope and bearer MUST be established under existing contracts. A new ID, Runtime, Timeline, callback or record MUST NOT be used to erase the original ambiguity or evade responsibility.

The discovery itself MUST NOT create a new Owner, retroactively authorize an action, or expand an existing bearer’s execution or destructive-disposal authority.

**B3.5 — Four distinct recovery activities**

Re-observation, Evidence Reconciliation, Remaining Authorized Action, and Re-execution MUST be assessed separately.

Re-observation examines available facts and does not itself repeat the original effect. Evidence Reconciliation assesses those facts under applicable authority and does not itself grant action permission. A Remaining Authorized Action requires an independent demonstration that the exact action is still owed and permitted. Re-execution remains subject to the original operation’s applicable retry, effect and UNKNOWN restrictions.

**B3.6 — Partial Close failure**

Close Requested, each actual close or cleanup effect, failure, remaining obligation, and Close completion MUST remain distinguishable.

Each Close or cleanup action MUST identify its exact target object, operation, responsibility scope and initiating request. A Qt window-close event, an application Quit request, Gateway.close, Facility shutdown and resource disposal MUST remain distinct unless an applicable existing contract explicitly establishes their equivalence.

After partial failure, the original error, applicable cleanup failures, their identities, ordering and captured traceback associations, confirmed effects, unresolved effects and continuing bearers MUST remain preserved under existing contracts.

A failed action’s actual effects MUST be assessed before further action. Failure MUST NOT mean “not executed,” and UNKNOWN MUST NOT be treated as permission to repeat an effect.

**B3.7 — Continuation and repeated requests**

A repeated Close or Quit request MAY trigger re-observation only within existing observation permissions. It MUST NOT automatically re-execute the complete Close sequence or repeat confirmed completed destructive effects.

A remaining action MUST NOT proceed unless its exact scope, existing authorization, current execution qualification, resource identity, dependencies, actual prior effects, and applicable continuation or retry eligibility are established.

A historical Close failure MUST NOT by itself permanently prohibit consuming later lawful completion or reconciliation evidence. This requirement does not authorize retry, require an unqualified action to run, or discharge an unresolved obligation.

**B3.8 — Concurrent requests and exit boundaries**

Concurrent Close and Quit requests MUST preserve a verifiable ordering for the applicable effects and decisions, prevent duplicate effectful continuation, and account for relevant work and evidence arising before effective release.

These ordering requirements apply only within the Application instance and execution environment covered by the applicable existing contracts; they do not establish cross-process coordination or recovery guarantees.

Qt Close, Quit and last-window-close handling MUST NOT derive Application Exit eligibility solely from local Attempt aggregation, an empty collection, or a returned Close call. Necessary dispatch and custody dependencies remain subject to K3, K7, N1, N2 and Layered Release.

This section does not prescribe a new lock, Retry Framework, Facility manager or shutdown mechanism.

**B3.9 — Preserved limits**

No Review Hold, reconciliation or recovery under this section authorizes automatic rollback, blind replay, automatic cleanup, restoration of historical permits, or unapproved responsibility transfer.

Existing P01.5 and GC-4 conditions, including the strict alternative Facility-termination evidence path, remain unchanged. Shutdown failure alone proves neither termination nor non-termination.

Application Exit sufficient conditions, unresolved shared Executor and R07 responsibilities, C01–C06 source limitations, and unsupported cross-process Attempt-history recovery remain unresolved. Missing evidence after restart MUST NOT be interpreted as proof that the original work or effects never occurred.

<!-- Non-normative provenance: Candidate ID: H12-H14-NC-01; Version: v1.1; Normative semantics: Human approved; Implementation conformance: Not verified. -->

## Scope and Non-Authorization

This candidate specifies the approved semantic boundaries for Local Subscription Detachment and limited two-phase shutdown.

It supplements, and MUST NOT override or weaken, K3/K4/K7, N1/N2, Layered Release, B2.5, B3.6–B3.9, GC-6, P01, L3, and the applicable existing human decisions.

It does not prescribe an API, enum, state machine, data structure, Store, transaction, or implementation mechanism. Its phases describe semantic obligations, not mandatory implementation states or a claim that the current implementation satisfies them.

This candidate grants no new Owner Transfer, Business Acceptance, cancellation, Provider termination, Shared Job termination, Facility disposal, or general N5 authority.

## H12 — Local Detachment and Evidence Boundaries

### H12.1 — Three Distinct Semantic Layers

Local Subscription Detachment, Resource Disposal, and Responsibility Release MUST be assessed separately.

Local Subscription Detachment establishes only the actual local relationship effect within its exact, identified scope.

Resource Disposal requires the authority, actual result evidence, and applicable dependency conditions of the exact resource operation.

Responsibility Release requires the independently applicable responsibility-closure contract.

Evidence at one layer MUST NOT automatically establish completion or authority at another layer.

### H12.2 — Limited Meaning of Local Detach

Local Detach MUST NOT, by itself, establish Future cancellation, Provider termination, Shared Job termination, or completion of resource disposal.

It MUST NOT, by itself, establish release of Attempt, R02, R07, Session, or Facility responsibility.

Local Subscription Detachment MUST NOT terminate another consumer’s work or release a shared Facility’s responsibility. Resource Disposal MUST NOT be interpreted as converting a shared Executor into a dedicated Creation Facility.

Active Lease protection and unresolved resource dependencies MUST remain subject to their own applicable contracts.

The prohibition on relabeling a shared Executor as a dedicated Creation Facility applies to every Attempt-local disposition, including Local Subscription Detachment and Resource Disposal.

### H12.3 — Identity Is Not Authority

Object identity, relationship membership, possession of a Subscription or Attempt reference, and a successful identity match MUST NOT independently establish operation authority.

An ordinary View retains only its existing authority to manage local relationships within the scope legitimately assigned to it.

That ordinary authority MUST NOT be generalized into exact Attempt disposal, bulk Attempt Subscription disposal, general N5 authority, or explicit rebind authority.

The name or successful execution of an existing method MUST NOT supply missing authorization.

### H12.4 — Meaning of Historical Disposal Evidence

The presence of `disposal_confirmed` together with `subscription_detached_only` MUST NOT be treated as proof that lawful resource disposal or Responsibility Release has been established.

Such historical evidence MUST remain preserved with its original identity, content, and scope. It MUST NOT be deleted, rewritten, or silently upgraded to create an apparently consistent or authorized history.

Any later assessment MUST distinguish the observed local effect, its authorization status, the completeness of its evidence, and any remaining obligation.

Independent authority and result evidence required by the applicable resource or responsibility contract remain necessary.

### H12.5 — Partial Effects and Evidence Failure

If local detachment occurs before a subsequent evidence-recording or processing failure, the actual effect, original failure, available evidence, and unfinished work MUST remain distinguishable.

Where multiple Subscriptions are processed, completed, failed, unexecuted, and unresolved portions MUST NOT be collapsed into a single unqualified completion result.

A failure MUST NOT be interpreted as proof that no effect occurred. A detached flag or returned call MUST NOT conceal missing or incomplete responsibility evidence.

Historical partial failure MUST NOT trigger automatic rollback, automatic completion of missing records, automatic relationship repair, or a presumption of complete success.

### H12.6 — Repeated Detach and Close

Repeated detach or close MUST NOT, by itself, be treated as proof that historical evidence has been reconciled.

Skipping an already detached item MUST NOT be treated as proof that all evidence required for the earlier effect was successfully recorded.

Re-observation, evidence reconciliation, and any remaining effectful action MUST remain separate. Any remaining action requires its own applicable existing authorization, current qualification, exact target identity, dependency assessment, and continuation eligibility.

Observation MUST NOT revive a detached relationship or implicitly establish a new association, adoption, or rebind.

## H14 — Limited Two-Phase Shutdown

### H14.1 — Phase 1: Shutdown Initiation

When shutdown is initiated through an applicable existing authorized entry path, the existing component responsible for ordinary business admission MUST stop admitting new ordinary business within that scope.

The original responsibility attribution, necessary evidence, and required result and custody paths MUST remain preserved.

Actual shutdown and close effects MUST be recorded and distinguished from requested, unfinished, failed, and unresolved actions.

Shutdown initiation or partial closure MUST NOT be represented as complete Shutdown or Responsibility Release.

Shutdown initiation MUST NOT automatically transfer an Owner.

### H14.2 — Pre-Final-Closure Checks

Non-destructive eligibility checks MAY be used before final closure within their existing authority.

Such checks MUST NOT be made a prerequisite that prevents stopping new ordinary business admission.

A readiness check, empty blocker list, empty collection, completed Future, returned close call, or shutdown invocation MUST NOT independently establish complete Application Exit eligibility.

### H14.3 — Phase 2: Pending and Restricted Observation

While shutdown remains Pending, ordinary business MUST NOT resume.

Limited status observation MAY proceed only within existing observation authority. Evidence reconciliation MAY proceed only to the extent that the applicable existing contracts already authorize the relevant actor and operation. This candidate MUST NOT be interpreted as granting authority to create, modify, append, repair, or supplement evidence. Pending status MUST NOT itself establish authority for evidence reconciliation. Read-only re-observation MUST remain distinct from any separately authorized recording, reconciliation, or effectful continuation.

Observation permission MUST NOT become permission to replay close, detach, cancellation, shutdown, or other effectful operations.

Required dispatch, result-reception, evidence, and custody dependencies MUST remain available to the extent required by the outstanding obligations and their existing contracts.

### H14.4 — Continuing Responsibility During Pending

Each outstanding obligation MUST retain its original logical Owner identity and MUST remain separately associated with its current continuing bearer, its necessary evidence custody and associated Evidence Custodian, and any applicable Authorized Executor.

Each association MUST identify the exact obligation scope, applicable authorization and execution conditions, result and evidence discovery path, and criteria for completion, lawful transfer, or release, in accordance with the applicable existing contracts, including K3, N1, and N2 where applicable.

Where no lawful new bearer exists, the original logical Owner MUST be explicitly identified as the current continuing bearer. An Evidence Custodian or Coordinator MUST NOT be presumed to be a new business Owner.

The identity, scope, and authority of each role MUST be determined only according to the roles and authority already established by the applicable existing contracts.

The original Owner MUST continue to bear responsibility that has not been lawfully released under the applicable existing contracts.

Application or other component custody of a Gateway, Attempt, result, or evidence MUST NOT independently transfer responsibility or supply missing execution authority.

Without a qualified lawful continuation or receiving path, the affected obligation and shutdown assessment MUST remain Pending or Unresolved.

Retaining a reference alone MUST NOT be presented as proof of a usable continuation path.

### H14.5 — Later Evidence and Historical Failure

Historical failures, their identities, ordering, captured traceback associations, and actual partial effects MUST remain preserved.

The existence of a historical failure MUST NOT, by itself, permanently prevent re-observation or consideration of later lawfully produced completion or reconciliation evidence.

Later evidence MUST remain traceably associated with the original operation and relevant prior evidence under the existing evidence contracts. It MUST NOT silently replace or erase the historical failure.

New evidence MUST NOT automatically discharge an unresolved obligation, clear UNKNOWN, restore execution qualification, or grant new execution, disposal, or responsibility-transfer authority.

### H14.6 — Remaining Authorized Action

An unfinished action MAY proceed only when its existing authorization and current qualification are established, together with its exact target, responsibility scope, dependencies, actual prior effects, and applicable continuation or retry eligibility.

Re-observation of later evidence is not authorization to replay a failed shutdown operation.

Repeated shutdown requests MUST NOT automatically repeat the complete close sequence or repeat confirmed completed destructive effects.

If the lawful continuation path or required evidence cannot be established, the affected scope MUST remain Pending or Unresolved. Completion MUST NOT be fabricated to permit exit.

### H14.7 — Independent Closure and Release Conditions

Local detachment, Session close, Gateway close, Future cancellation, callback completion, Executor shutdown, worker termination, resource disposal, Facility capacity release, Formal Attempt Conclusion, and Application Exit MUST remain distinct unless an applicable existing contract explicitly establishes a narrower equivalence.

Where applicable, P01, GC-4, GC-6, and their independent evidence and eligibility conditions MUST continue to be satisfied. Pending status does not provide an exemption from those conditions.

Shutdown failure alone proves neither termination nor non-termination.

Necessary resources MUST remain available while their actual dependencies require them. This candidate MUST NOT be used to require indefinite retention of unrelated resources whose own obligations and dependencies are lawfully closed under K3.

### H14.8 — Final Closure

Final closure MUST NOT be performed or reported until the complete applicable exit conditions and the required supporting evidence have been established.

Partial closure, refusal of an exit request, retention of a window, or retention of a Gateway object MUST NOT be represented as proof either of normal business availability or of completed shutdown.

This candidate does not establish a complete set of sufficient Application Exit conditions or resolve existing missing termination, custody, or recovery evidence.

Where an applicable condition remains unproved, the affected exit decision MUST remain Pending or Unresolved. No new Owner, disposal permission, retry permission, or completion fact may be inferred to remove that limitation.

## H12 × H14 — Cross-Boundary Invariant

### X.1 — No Loss of Continuing Responsibility

A partial H12 operation MUST NOT cause H14 to discard the sole legitimate bearer or required custody path for an outstanding obligation.

If H12 changes a local relationship and a later evidence or close step fails, H14 MUST preserve the original responsibility identity, actual effects, failures, remaining obligations, and necessary discoverability.

Partial shutdown MUST NOT be represented as complete shutdown.

### X.2 — No Automatic Recovery Authority

An H12 failure during shutdown MUST NOT automatically authorize a second detach, relationship reconstruction, resource disposal, complete close replay, or Owner Transfer.

Later evidence may support an authorized reassessment; it does not supply missing action authority.

### X.3 — Preserved Limits

The phases and invariants above do not restore Running, implement H13, authorize N5 or A3, establish full R07 governance, or close C01–C06 or C03.

They do not create a new guarantee for durable Attempt history, cross-process recovery, Provider cancellation, or arbitrary application-exit paths.

All existing unresolved authority, provenance, lifecycle, and evidence limitations remain explicitly unresolved.

## P4.2 F1 — Gateway stage eligibility and Removal observation

**ACCEPTED DESIGN CONTRACT.** This is the independently accepted F1 slice of the desktop Gateway lifecycle work. The [repository status entry](REPOSITORY_STATUS.md#p42-f1--independent-technical-acceptance) records the implementation identities and historical regression evidence.

- **Execution and effect evidence.** Execution occupancy, submission handoff, Future publication, Future completion, and business-effect confirmation are distinct. `Future.done()` establishes the terminal state of that exact Future, including cancellation. Business-effect qualification requires its own evidence. Save settlement preserves `SaveCommittedError` as committed evidence with maintenance pending. Removal preserves `completed_cleanup_pending / maintenance_pending` separately from ordinary completion and rejection. Uncertain acceptance and partially observed effects remain unresolved.
- **Stage entry.** Save and Removal recheck eligibility at actual stage entry. The existing Gateway lock linearizes qualification with entry. Sample Future state outside the lock, then revalidate the exact Future, slot, Claim and handoff evidence inside it. Reject stale samples. External effects and Future waiting and completion occur outside the Gateway lock. For new saves, Close cutoff takes precedence over ordinary eligibility errors. An already-entered Save retains its exact Claim, Future and settlement responsibility.
- **Same-Session Input and Removal.** If Input enters its synchronous Coordinator handoff first, conflicting Removal consumption and submission are denied until that handoff and handle-publication determination settle. The protection ends at synchronous settlement regardless of whether the Input Future has completed. If Removal gains occupancy first, Input submission is rejected at actual entry and any prior Warmup evidence is preserved. Removal checks exact Session identity, including at submit entry after consuming the selected plan. An old confirmation cannot affect a replacement Session.
- **B.2 result attribution.** Consuming the token and publishing its pending observation are atomic under the Gateway lock. Both normal and local-rejection Future publication verify the current token, exact Claim, unpublished observation, and exact submit-stage Future. The current observation and settlement slot are updated together. `removal_status()` reads only the exact observation, with Future sampling outside the lock and identity revalidation inside it. Earlier `_removal` Futures retain their settlement evidence. Expired tokens report `failed / operation_expired`.
- **Ownership.** The accepted slice uses the existing Gateway lock and Claim ownership, conflict domains, and single Close path. Synchronous handoff settlement bounds the relevant Claim lifetime.

**VERIFIED IMPLEMENTATION FACT.** With no published observation Future, `removal_status()` reads the exact current token and its bound `removal_submit` Claim under the same lock used for Claim finalization. It derives a terminal failure only when the Claim is `FAILED`, has left the active collection, and retains the original exception and captured traceback. Submit state and outcome must both be `NOT_ENTERED`, with `invoked` false, no handoff target, no stage result, and no publication or Worker failure evidence. Incomplete or contradictory evidence preserves the existing unresolved `running` observation. Absence of a Future alone establishes neither non-entry nor absence of external effects.

| Proven pre-submission evidence | Public status |
|---|---|
| Close cutoff | `failed / host_closed` |
| Invalidated exact selection | `failed / selection_or_dependencies_changed` |
| Other proven rejection | `failed / removal_rejected` |

Implementation references include `_enter_stage_locked()`, `_settlement_check()`, `begin_save()`, and `submit_input()` in [product_gateway.py](../src/anchor_desktop/product_gateway.py), and `begin_removal()`, `_publish_removal_result()`, and `removal_status()` in [management.py](../src/anchor_desktop/management.py).

_Historical F1 handoff assessment, before F2 implementation. The F2 acceptance record below supersedes the readiness status in this paragraph._

**UNRESOLVED OBLIGATION.** Exact adoption, custody and foreground publication evidence are still required for F2 readiness. The existing `entry_status()` early return based on `_active` alone is insufficient evidence for that contract. Opening consumption remains one-shot. Gateway publication establishes neither successful page construction or mounting nor actual user presentation. Historical Operations preserve exact evidence. Comprehensive automatic discovery and disposition of late results remain unresolved. Presentation receipts, automatic replay and duplicate delivery lack approval. Application Exit remains `PENDING / UNRESOLVED`. Worker termination, delivery, callback settlement, responsibility release and final exit readiness require independent evidence. P4.3 remains unstarted. Reference provenance remains `PROVENANCE-UNRESOLVED`.

## P4.2 F2 — Gateway disposition, readiness and Opening

**ACCEPT WITH EXPLICIT LIMITATIONS.** The accepted scope is the Gateway entry boundary. The [independent acceptance record](REPOSITORY_STATUS.md#p42-f2--independent-technical-acceptance) identifies the implementation and historical regression. [F1 remains accepted](#p42-f1--gateway-stage-eligibility-and-removal-observation).

- The original creation Operation retains the exact Future, CreationAttempt and Session, the ADOPT or REJECT decision, the original caller, invocation evidence, and the outcome. Claim release preserves that history. A late result remains attributable to its original Operation. Historical evidence permits observation only. It grants no takeover, replay, or new execution authority.
- The Gateway lock orders the Close cutoff against one-shot disposition authorization. If Close seals admission first, no new ADOPT or REJECT may enter. If disposition enters first, only its original authorized caller may execute the domain call once, outside the lock, and record its result even after cutoff. Foreground, Handles and Opening publication cannot begin after cutoff. An uncertain invocation or effect remains UNKNOWN, with the original exception and first captured traceback retained where available.
- ADOPT confirmation, Session custody, foreground binding, Handles, Opening preparation, Opening publication and Gateway readiness are separate facts. Each `entry_status()` path uses the same readiness predicate: open Gateway, exact identities, confirmed ADOPT, complete required publication, and no unresolved failure that invalidates readiness. Incomplete publication retains confirmed ADOPT and partial effects without rollback or repeat adoption.
- Opening is consumed at most once. Consumed or uncertain delivery is ineligible for redelivery. Gateway readiness establishes a navigable entry. Opening consumption records the Gateway-side action. Page construction, mounting and actual user presentation each require their own evidence. F2 establishes no presentation receipt.
- **D3 remains UNRESOLVED.** An ADOPTed Session that is absent from the foreground and unselected by the existing Close path remains an outstanding lifecycle obligation. F2 preserves its identity and evidence. Historical Operations may be observed, but cannot select a Close target or authorize automatic `Session.close()`. The P4.1 Close path and F1 settlement, eligibility and removal-observation boundaries remain in place.

_Historical F2 handoff assessment. The P4.3 acceptance below records the subsequent evidence work._

Application Exit remains `PENDING / UNRESOLVED`. Worker termination, callback settlement, result delivery and responsibility release require independent evidence. P4.3 is `NOT STARTED`. Reference provenance remains `PROVENANCE-UNRESOLVED`.

## P4.3 — Component-owned lifecycle evidence

P4.3 received final independent acceptance for lifecycle observation. The [acceptance record](REPOSITORY_STATUS.md#p43--final-independent-technical-acceptance) records the implementation identities, Coordinator remediation, and regression results.

- Gateway evidence binds the exact Claim, Operation, Attempt, Future, disposition, and Session. It records the executor shutdown request separately from termination. An unpublished ADOPT-confirmed Session omitted from the existing Close selection remains an explicit D3 obligation under its original Operation. Observation does not invoke Session Close.
- The Coordinator records callable entry and exit, Future settlement, callback activity, timer cancellation and observation, and retry handoff separately. Failed retry submission retains the original task attribution and failure evidence.
- The Coordinator `RLock` can remain owned during synchronous Future callback reentry from `_finish()` or `_cancel()`. The wrapper tracks recursive depth per lock instance and thread. It checks positive depth before release and changes the depth only after the underlying release succeeds. Unmatched or failed release preserves the original depth. Reentrant observation preserves exact task and Future identities and recorded facts, marks live Future and Timer evidence unknown, and skips those samplers. Ordinary observation samples outside the owner lock. Existing Future completion and callback ordering are preserved.
- Warmup detach history retains the exact Job. Same-key retry cannot replace the historical identity. Future completion, worker-body exit, and Thread termination are separate facts. Provider termination and responsibility release remain unproved. Observation neither cancels nor joins workers.
- Application aggregates immutable component snapshots with stable failure identifiers. Originating components retain original exceptions and captured tracebacks. Window Close and Qt Quit share the existing one-shot request. Later requests only observe. The assessment reports `BLOCKED` or `UNKNOWN`, and the Application Exit veto is unconditional.

Shutdown request, Future settlement, worker or Executor termination, Provider termination, destination receipt, actual page presentation, responsibility release, and Application Exit eligibility each require their own evidence. P4.3 grants no cancellation, join, shutdown, Session Close, or responsibility-release authority. D3 is `UNRESOLVED`, and Application Exit is `PENDING / UNRESOLVED`.

## P4.4-A — D3-AUTH-01 Claim lifetime

P4.4-A is **ACCEPT WITH EXPLICIT LIMITATIONS**. The approved path closes the Claim lifetime and exact Session disposition authority gap for the original live caller. Independent execution evidence and accepted file identities are recorded in [Repository Status](REPOSITORY_STATUS.md#p44-a--final-independent-re-acceptance).

| Boundary | Accepted contract |
|---|---|
| A1 · Conditional authorization | At the first Gateway Close cutoff, the Gateway lock seals admission and freezes the normal Close target. The exact eligible pre-cutoff ADOPT Claim may receive one conditional grant before its ADOPT result is confirmed. Later confirmation can qualify consumption of that grant. Authorization creation ends at the cutoff. REJECT is ineligible. |
| A2 · Original caller ownership | The original `entry_status()` invocation owns the Claim before installation through return or unwind. Preparation precedes the first shared-state write. Consumption requires the original live Claim, exact invocation token, and matching Operation, Attempt, Future, and Session identities. Thread ownership supplements token identity. |
| A3 · Publication terminality and qualification | Record entry evidence before each corresponding effect. Failed entry recording prevents that effect. The original caller records terminality after the publication path returns or unwinds. Terminality establishes that publication has ended. Entered and uncertain effects retain their own evidence. D3 requires a confirmed normal ADOPT return and positive foreground non-entry. An uncertain foreground outcome blocks qualification. |
| A4 · Physical Close | The conditional grant authorizes the original caller to invoke Close once for the exact Session outside the Gateway lock. The existing P4.1 per-Session Claim governs physical Close. Existing, in-progress, failed, and uncertain Close states preserve their own evidence. |
| A5 · Failure evidence and finalization | Finalize under the Gateway lock after checking the exact Operation, disposition, Claim, and token. Invalidate the token before retiring the live Claim. Preserve the original exception and first captured traceback, separately from recording failures. Cleanup-recording failure leaves authority expired. If publication and D3 Close both fail, propagate the primary publication exception and retain the D3 failure separately. Consumed grants preserve their evidence. |
| A6 · Abandonment | Before cutoff an abandoned invocation loses its live Claim and grant eligibility. After cutoff its unused grant expires. The original Operation, Attempt, Future, and Session remain discoverable. Missing terminal evidence remains unresolved. |

Successor authority for abandoned invocations, automatic recovery, and general takeover of historical Sessions remain outside the approved path. Other unpublished Session liabilities may remain unresolved. Local Session Close and formal CreationAttempt responsibility release require separate evidence. Future completion, worker termination, and Provider termination each require independent evidence. Executor termination, Provider termination, formal responsibility release, destination receipt, and presentation receipt remain unresolved. Application Exit remains `PENDING / UNRESOLVED` with its `UNCONDITIONAL` veto. Reference provenance remains `PROVENANCE-UNRESOLVED`.

## P4.6-B — Accepted local relay seal and closure evidence

The Project Owner ratified P4.6-B as **ACCEPTED** for the local mechanism. P4.6-A remains **ACCEPT WITH EXPLICIT LIMITATIONS**. [Independent re-acceptance and verified file identities](REPOSITORY_STATUS.md#p46-b--final-independent-re-acceptance)

- **B1 — Trusted issuer and exact custody.** Trusted construction enrolls the original Gateway's request channel for the exact Coordinator under the originating Attempt. The original eligible Gateway Owner authorizes a single live request after verifying fully published custody of the exact Session, Attempt, and Coordinator. Standalone and unpublished Coordinators cannot obtain authority from caller-supplied requests. The Coordinator consumes the request under its lock after checking its origin and invocation. Ordinary business admission must already be sealed. The local seal is irreversible.
- **B2 — Relay admission and continuation.** Ordinary Coordinator Close still permits `completion(handle)`. The final seal and fresh admission are ordered under the Coordinator lock. A fresh valid-handle call after the final seal synchronously raises `RelayAdmissionClosed` before allocating a Future or registering a callback. Existing invalid-handle behavior and issued views are preserved. An admitted registration can finish once, and an incumbent retry can finish only its original authorized relay. Read-only task status remains available.
- **B3 — Closure evidence.** Track business admission, producer exclusion, external relay admission, child settlement, evidence validity and formal responsibility release separately. Revalidate exact identities and generations at each owning component. A stable parent generation alone supplies no proof of child evidence validity. Preserve recorded facts during synchronous callback reentry and defer live Future and Timer sampling while the Coordinator lock is held. Required Close stages that remain `NOT_ENTERED` are unresolved even when the incumbent handoff later settles. An explicit non-applicability finding requires positive evidence. Observation preserves `UNKNOWN` and does not execute missing stages or replay Close.

No production seal trigger exists. Production Relay remains `OPEN`. The mechanism grants no new cancellation, cleanup, disposition, delivery, or release authority. Executor and Provider termination, destination and presentation receipts, and formal responsibility release remain separate obligations. OD-1 through OD-7 and all prior acceptances remain in force. OD-6 remains `DIRECTION APPROVED ONLY` and D3 remains `PARTIALLY CLOSED`. Application Exit remains `PENDING / UNRESOLVED` under its `UNCONDITIONAL` veto. `PROVENANCE-UNRESOLVED` is preserved.

## P4.7 — Accepted Warmup historical Job responsibility coverage

P4.7 is **ACCEPT WITH EXPLICIT LIMITATIONS**. Warmup owns the process-local admission history, which reserves each new admission before shared-slot publication or Thread start and retains the exact Job across same-key replacement. The shared-key slot still selects current work. Reuse, polling, and View detachment create no admissions and grant no disposition authority.

Preserve the original startup exception and first traceback separately from later recording errors. Settlement-record publication and actual Future settlement entry are independent. A failed pre-write or partial-write publication retains the exact secondary failure through an independent owner-held record and leaves the Future call `NOT_ENTERED` without replay. After ambiguous Thread start, absent worker markers leave worker entry and body exit `UNKNOWN` until confirmed. Future settlement, callback settlement, body exit, Thread and Provider termination, and formal responsibility release remain separate facts.

View-local evidence retains its original scope. Application observes the separate Warmup history, deduplicates exact Job identities, and preserves missing, stale, or conflicting evidence. Reentrant observation skips live sampling while the owner lock is held. History remains process-lifetime and storage grows linearly with admissions. Retirement requires an independent disposition contract. Application Exit remains `PENDING / UNRESOLVED` under its unconditional veto. [Independent acceptance](REPOSITORY_STATUS.md#p47--final-independent-acceptance)

## P4.8 — Accepted Scheduler occurrence attribution

P4.8 is **ACCEPT WITH EXPLICIT LIMITATIONS**. Each admission retains a distinct occurrence ID and the exact Scheduled Object reference. Extraction keeps the original Admission records when attribution is ambiguous. Observed ambiguity stays with the affected duplicate group, including through reinsertion. Unrelated duplicate groups with independently established continuity retain their original IDs. [Independent acceptance](REPOSITORY_STATUS.md#p48--final-independent-re-acceptance)

A caller-supplied Python list exposes its contents at observation time. Edits made and undone between observations can produce the same snapshot. Observed edits support limited attribution. When continuity cannot be established, including duplicate entries supported only by a snapshot match, the batch records `admission_attribution=UNKNOWN`. The original Admission and exact reference remain available as candidate evidence. A candidate association does not establish which historical occurrence occupied the position.

EventScheduler and AgentScheduler replace their internal queue on direct extraction, empty extraction, and partial extraction. Later edits to the original list stay outside the detached queue. Subsequent Scheduler admissions remain traceable. Evidence retention is Scheduler-local. Historical discovery after the Scheduler lifetime remains unresolved. This acceptance grants no lifecycle termination, formal responsibility release, or successor authority.

## P4.9 — Accepted local Scheduler history custody

P4.9 is **ACCEPT WITH EXPLICIT LIMITATIONS**. The P4.8 section records the earlier Scheduler-local boundary. P4.9 extends discovery through three specified in-process custody points. The original EventScheduler or AgentScheduler remains the evidence producer. [Independent re-acceptance](REPOSITORY_STATUS.md#p49--final-independent-re-acceptance)

| Local custodian | Accepted evidence boundary |
|---|---|
| ActiveRuntimeSlot | Capture the old Runtime's Scheduler evidence before and after freeze. Keep the receipts under the retiring publication generation whether the pointer swap returns or fails after retirement. If Slot custody publication fails, retain available evidence with custody `UNKNOWN` for that generation. Evidence collection or custody failure does not block otherwise eligible recovery publication. |
| Bound Session / CreationAttempt | Capture around the original Session Close and retain evidence under the exact Session, its bound Runtime, and the originating Attempt. Keep the earlier capture when a later one fails. Evidence collection preserves the existing Close result, exception, and ordering. |
| Independent Scheduler | The original Scheduler issues a read-only receipt that retains its evidence source and captured batch identities. A holder can observe covered history after the Scheduler object is gone. Late results are attributed to the exact original batch with the original invocation and admission identities. |

A source, capture, or batch mismatch reports `CONFLICT` and preserves the prior independently verified evidence. A contended read returns `STALE` with the time of the last verified observation and any late results already recorded there. Missing captures or unproven coverage remain `UNKNOWN`. Neither the availability of a receipt nor the end of the Scheduler or Session lifecycle establishes complete history, settled work, or formal release.

Custody is process-local and limited to the three existing roots. There is no durable or global history, cross-custodian merge, or added cancellation, cleanup, recovery, takeover, or release authority. Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto.

## P4.10 — Accepted Worker thread termination evidence

P4.10 is **ACCEPT WITH EXPLICIT LIMITATIONS**. Each Gateway and Coordinator binds its own history to the original Executor. The public ThreadPoolExecutor `initializer` records the exact Thread object at Worker startup, before the first task body. Thread names and numeric thread identifiers alone cannot establish that association. [Independent acceptance](REPOSITORY_STATUS.md#p410--final-independent-acceptance)

| Owner | Evidence boundary |
|---|---|
| Gateway | Creation, restoration, save listing, save, and removal work use the original Gateway pool. A finished Future can coexist with a live Worker while a callback is still running. |
| Coordinator | Initial input and presentation retry use the original Coordinator pool. Task completion, Timer activity, and relay callbacks retain separate evidence. Ordinary Close still permits `completion(handle)`. |

For a confirmed registration, copy the binding, membership, Thread references, and generation under the owner lock. Sample `is_alive()` outside that lock and revalidate under the lock. A verified `True` reports `ALIVE`. Only a verified `False` after confirmed startup establishes `TERMINATED` for that exact Thread. Retain the confirmed termination fact.

A failed registration preserves available identity and the original exception and first traceback separately from a secondary recording failure. A partial write does not confirm registration. Unconfirmed startup, missing identity, a binding mismatch at observation entry, or failed sampling leaves the unverified state `UNKNOWN`. Reentrant observation skips live sampling and preserves recorded facts. A binding, membership, identity, or generation change during sampling yields `STALE` and discards the unverified sample.

Worker coverage completeness and Executor termination remain `UNKNOWN`, even when every registered Worker has terminated. Observation adds no shutdown or join. Production Relay remains `OPEN`. Application Exit remains `PENDING / UNRESOLVED` under the `UNCONDITIONAL` veto.

## P4.11 — Limits of Executor evidence

The read-only review was accepted with explicit limitations for the current public Python ThreadPoolExecutor interfaces. [Owner decisions](REPOSITORY_STATUS.md#p411--owner-decisions-on-worker-coverage-and-executor-termination)

- **Gateway.** Creation, restoration, save listing, saving and removal share the original pool. A collision or failure in an earlier Close stage can prevent shutdown from entering. The Gateway can inspect a registered thread independently of the shutdown outcome.
- **Coordinator.** Initial input and presentation retry share the original pool. Close seals business admission, cancels tasks individually and then requests shutdown. A cancellation failure can prevent shutdown from entering. Ordinary Close still permits `completion(handle)`, so Relay callback obligations and Executor termination require separate accounting.

**Worker Coverage = UNKNOWN.** The `initializer` records individual Workers. The public interface supplies no complete startup ledger or confirmation that no further Worker can start. `Thread.is_alive()` reports only the state of the exact observed thread.

**Executor Termination = UNKNOWN.** `ThreadPoolExecutor.shutdown(wait=False)` returns without waiting for running tasks to finish. Even if every registered thread has stopped, the observations lack independent confirmation of facility resource release. These limits apply to the current interfaces and evidence.

## P4.12 — Local Provider request and connection evidence

P4.12 is **ACCEPT WITH EXPLICIT LIMITATIONS**. The accepted scope covers local calls in two paths under OD-2. [Independent re-acceptance](REPOSITORY_STATUS.md#p412--final-independent-re-acceptance)

- **Warmup.** The original Job admission retains the initiating View, exact Job, Provider client and local HTTP attempt. Shared Job reuse adds no request. A replacement has its own admission. Results arriving after detach or replacement stay with the original Job.
- **Player input.** PlayerActionService retains each invocation under the original request. The Coordinator task shares that history with its handle, Session and Runtime generation. A clarification that leads to a second interpretation has two distinct call sequences. Cached results and presentation retries add no interpretation call. Late results stay with the original task and preserve its cancellation or expiry outcome.

The two paths explicitly opt into local HTTP evidence. Each attempt records address validation, connection construction, request, response acquisition, status check, bounded read and separate close outcomes. Close an acquired response first, then the connection, even if response close raises. Other callers retain the default transport behavior. An opaque Provider leaves transport coverage `UNKNOWN`.

Keep each failed effect's exception and first traceback, including two close failures that raise the same instance. Deduplicate only propagation through the outer Provider call. Preserve the original request failure, or the first close failure after a successful read. Record evidence publication failures separately. The snapshots expose identities and stage facts without payloads.

The five findings remain independent. Service ownership is `UNKNOWN`. Server execution is `UNKNOWN`. Provider termination is `UNKNOWN`. Worker Coverage is `UNKNOWN`. Executor Termination is `UNKNOWN`. Local evidence grants no service termination authority.

## P4.13 — Opening and player output delivery receipts

Under OD-3, each Opening or player output item reaches `DELIVERED_TO_PAGE` only with a verified source binding and four facts about the same target page. The page received the item, its component in the page history contains the complete expected text, the page is mounted in the stack and the stack has selected it. Opening consumption is single-use. Cursor advancement, component creation and selection alone cannot prove delivery. Actual presentation and user acknowledgement each remain `UNKNOWN`.

Startup consumption of facts and observations records `SKIPPED_STARTUP`. A zero-message observation retains the original request and cursor position without creating a displayed item. Preserve confirmed content readiness across a subsequent recording failure. Keep partial writes, removal, destruction and late writes attributable to the original page and item. A late write cannot complete delivery on a replacement page.

The original task and exact stored output supply independent Runtime session and generation evidence. If initial receipt recording fails before or after a partial write, a matching send uses the original storage generation when verifiable and otherwise leaves it unset. It stores no second copy. A known mismatch with the current binding yields `CONFLICT` even without a receipt. Acceptance evidence remains `UNKNOWN` after failed recording. [Independent re-acceptance](REPOSITORY_STATUS.md#p413--final-independent-re-acceptance)

## P4.14 — Original player Task evidence

Gateway reconciles the original input handoff with the Coordinator's exact Task, request, handle, service, permit and Runtime generation. Coordinator admission, service-side Event processing and output publication remain separate facts. An Event alone cannot identify a request's output.

P414-F01 limits the request number to candidate selection. For observation, narrative fallback, clarification and action feedback, the service retains the issuance snapshot returned by the actual publication call. Gateway matches its identity and the corresponding returned stage against the exact stored output. Only that output's original acceptance receipt or verified recording failure can support attribution of a consumption record. Independent sends stay visible in delivery history. A later `MATCHED` send creates no second acceptance.

[Independent results and limits](REPOSITORY_STATUS.md#p414--final-independent-re-acceptance)

## P4.15 — Cross-component responsibility diagnostics

`MainWindow._responsibility_diagnostics()` produces an immutable, read-only snapshot of responsibility reachable from existing roots. Gateway supplies the original operations, Attempts and Session custody associations. The diagnostic follows those links to retained resources, Coordinator tasks and relays, and existing Scheduler history. It also accounts for Warmup admissions, registered Workers, local Provider calls, original input publications and page receipts. Each component retains authority over its own evidence.

Rows distinguish discovery coverage, producer exclusion, child settlement and evidence validity. The observer checks relevant local versions and identities separately, including child snapshots and replaced history records even when the parent generation is stable. No cross-component atomic snapshot or global responsibility inventory is implied.

[Independent results and limits](REPOSITORY_STATUS.md#p415--final-independent-re-acceptance)

## P4.16 — Local responsibility root coverage

The Application follows the Gateway's existing Attempt collection, Operation results and disposition evidence. It keeps Session custody separate. To read a retained ActiveRuntimeSlot, it verifies the original CreationAttempt's Gateway owner, exact Slot resource and publication event, including the original Stage, Publisher and Stage Runtime. At generation zero the Slot must still point to that Runtime.

For publication generation G, the observer indexes retirement records and custody gaps over `[0, G)`. Missing intervals stay visible. A failed swap can leave a retirement at G with the old pointer still in place. The observer preserves that record separately and keeps both sources when an append wrote before failing. It never substitutes the current Runtime for a missing intermediate Runtime.

The observer distinguishes Event and Agent Scheduler receipts before and after freezing. It samples a shared receipt once per pass while preserving each path. Late evidence stays with the original Batch, Invocation and Admission. Later batches remain outside the captured set.

[Independent results and limits](REPOSITORY_STATUS.md#p416--final-independent-acceptance)

## P4.17 — CreationAttempt applicability diagnostics

The original Gateway Owner reviews each retained CreationAttempt against its Operation, submission stage, handoff targets and exact Future. The read-only review separates evidence validity from P01 and GC-2A applicability. A consistent local observation can still have unresolved obligations.

For P01, a confirmed cancelled Future matching the original returned Future, with the required submission evidence and no recorded callable entry, can support at most a candidate finding. Cancellation origin, environment-specific non-execution evidence under P01.6, residual queue custody and observer coverage remain separate questions.

GC-2A concerns pre-submission disposition during normal Gateway Close. Callable entry or a returned or associated Future rules out this route on consistent evidence. Non-entry alone cannot establish GC-1 Pending identity, normal Close or permanent exclusion of submission. The review cannot positively establish GC-2A.

Both routes retain gaps in Warmup accounting and the obligation inventory. The formal conclusion remains `NOT_ESTABLISHED`. The diagnostic leaves `creation_exit_ready()` unchanged.

[Independent results and limits](REPOSITORY_STATUS.md#p417--final-independent-acceptance)

## P4.18 — OD-5 stranded obligations

The Application reads evidence reachable through existing component roots. The original logical Owner continues to bear unreleased obligations. A custodian may retain evidence after the original actor loses eligibility. Custody grants no execution authority.

| Scenario | Evidence boundary |
| --- | --- |
| S1 Abandoned invocation | Bind the original Operation, Claim, Attempt, Future and Session. Preserve prior effects and failures after invocation expiry. |
| S2 Gateway Close collision | Track the original cutoff, incumbent and required stages separately. Reconcile physical closure against the exact target Session. |
| S3 Unsettled publication | Separate publication entry and outcome from conditional, expired or consumed D3 authority and physical Close. |
| S4 Uncertain retry handoff | Match late work and callbacks to the original Task and retry completion. An uncertain submission can still execute. |
| S5 Lost Task delivery path | Check the original Runtime generation, actual output publication, consumption and destination. Other admitted relays may remain viable. |
| S6 Opening consumed before delivery failed | Preserve single consumption and item receipts on the original page. Destruction cannot erase a confirmed delivery. Hiding a page does not establish permanent exclusion. |

**Path-level `BLOCKED`** requires valid evidence of an exact expired execution path and a confirmed outstanding item. **Obligation-level `BLOCKED`** additionally requires a known original Owner and proof that all lawful continuation paths for that obligation are excluded. The implemented exclusive case covers only the one-shot shutdown call of that Gateway Close. Executor termination remains independent.

[Independent re-acceptance and limits](REPOSITORY_STATUS.md#p418--final-independent-re-acceptance)

## WP-05 — Conditional door maintenance

In 《灰域之外》, Schema 6 links the assigned actor, stable goal key and door to a desired closed state. Initialization resolves those references into a typed `KeepClosed` fact. Changing the goal's wording or position does not change its identity. The words “维护观测区” alone confer no authority.

Within the existing WP-03 reaction boundary, a trusted Observation of that door opening can support a candidate for the assigned NPC's active goal. AgentDecision may choose a trusted hold. A close requires the original B3 selection, current write permit, matching actor, goal and target, and physical validation in Resolution. Runtime rechecks the opportunity before dispatch. EventProcessor commits the confirmed change. Player output requires an authorized Observation and Presentation.

Cold restoration preserves the duty and historical Events, not live authority. A prior closing transition for the same door suppresses another intervention across the retained history. Incomplete history cannot establish eligibility. There is no automatic reactivation or recurring patrol contract.

## WP-04 — Goal-linked opportunities and trusted inaction

For the WP-03 bounded observer turn in 《灰域之外》, Runtime installs a turn-local choice policy. It considers active, unblocked goals and the NPC's own trusted Observations from the same Timeline, Runtime Session and restore generation. Each physical candidate requires a unique matching opportunity for that goal. The target, state, percept and source Event must agree with the same observed environment fact.

Supported Chinese phrases include “打开门” for an observed closed door and “通过通道” or “前往” plus the observed destination for passage traversal. “维护观测区” alone specifies neither operation. No verified match or an ambiguous target cannot justify guessing. The NPC may also defer an available action.

A trusted hold binds the exact selection to this turn and passes B3 and safety checks. Consumption ends the turn without an Attempt, Resolution or Event. A physical attempt can still yield `unresolved`. Confirmed effects and player delivery retain the WP-03 EventProcessor, authorized Observation and Presentation boundaries.

## WP-03 — One bounded NPC turn

In Gray Domain Beyond (`rain-harbor`), both new and restored desktop Sessions bind the non-player `observer` separately from the controlled `traveler`. A fresh formal player dispatch must return with a matching canonical Resolution Event, complete processing and a trusted Observation for that NPC from the original Event, Timeline, Runtime Session and generation. The service admits at most one reaction per Timeline and Event in its lifetime.

AgentScheduler records a separate single-item batch. Runtime uses the original task permit and current tick without advancing time or extracting timed work. AgentTurn uses the NPC's own cognition. A turn may end without a confirmed Event. Confirmed effects follow Resolution and EventProcessor. Player delivery additionally requires the player's own authorized Observation and the existing Presentation visibility, validation and safety checks.

WP03-F01 keeps the original B3 issuer. During staged reconstruction, the verified provider wrapper becomes the common provider of Runtime and issuer only after validating the original bindings and reconstructed character contexts. Runtime still rejects a provider mismatch.

## C-Extensible V1 — internal failure aggregation

`runtime.failure_aggregate` provides frozen `FailureEntry` associations (caller
diagnostic role, original exception, captured traceback or None) and ordered
N-member aggregates. Ordinary `FailureAggregate` is an Exception;
`ControlFlowFailureAggregate` is a BaseException outside Exception. Direct
members determine the category. Entries and member views are tuples; duplicates
and nested aggregate identities are preserved without flattening. Empty input
is rejected and the construction helper returns an original single exception.

RuntimeWriteFence captures each traceback at its actual failure handler and
marks recovery required before propagating ordered operation/invalidation
entries using `raise ... from None`. Single failures retain bare-raise behavior.
Captured associations do not freeze exception internals or frame locals and can
retain resource graphs; no frames or exception chains are proactively cleared.
This representation grants no resource or cleanup authority and is independent
of D5 lifecycle evidence retention/release. It does not implement native PEP 654
type identity, except-star, subgroup/split/derive, pickle or tree formatting.
Python 3.10+ uses the same project types without dependencies or global hooks.
Diagnostics expose a minimal count summary, never automatic player disclosure.

Phase 5 Foundation v0 freezes only existing typed-property reads, existing authorized visual fidelity selection, and validated/deferred A/B/C structure request data; see [the domain contract](DATA_CONTRACTS.md#phase-5-foundation--read-only-property-projection-and-deferred-structure-demand). MIU/MAU, Resolution and formal Event submission remain authoritative. Simulation, Perception and Cognition precision are independent; visual and auditory fidelity do not define physical simulation precision. Minimal expansion A remains the default; cluster B requires explicit host authorization and is not implemented here. Temporary results are not facts; neither structure demand nor fidelity grants observation, movement or action permission. Full simulation/cognitive LOD, auditory attenuation, caches, narrative/LLM attribute generation, host acceptance, persistent independent attribute provenance and Timeline-aware expansion remain deferred. The auditory protocol is only an extension point, not an implemented axis.

Task 02E closes relationship preflight by checking both the declared effect and the actual specialized update target under the same exact domain validation. PREPARING rejection precedes application; scope and WorldState final enforcement remain independent checks, and uncertain application failures retain recovery-required. See the [bounded failure contract](DATA_CONTRACTS.md#relationship-pre-application-rejection--task-02e).

Task 02C enforces [protected runtime mutation default deny](DATA_CONTRACTS.md#protected-runtime-mutation-default-deny--task-02c) at WorldState publication, with a pre-application Processor rejection step. Existing Life, Take and relationship validators bind the entire actual update to the exact finite operation; generic Processor scope alone grants no domain permission. Bootstrap and verified reconstruction remain separate, and no new trusted runtime exception or operation is introduced.

Phase 4 adds an opt-in [autonomous Inspect bridge](DATA_CONTRACTS.md#autonomouscontainerinspection-v1--bounded-cognition-to-inspection-bridge) from actual owner-local L1 Percepts through existing SituationAssessment, AgentDecision scoring/review and ActionProposal to the independent Phase 3 inspection authority. Selection, permission, Processor commit and next-turn consumption remain separate. No physical Attempt/Transition, parallel decision engine or observation store is introduced; default loops and restore assemblies retain their existing behavior.

Container inspection now has a finite [ContainerInspection/v1 contract](DATA_CONTRACTS.md#containerinspection-v1--governed-direct-content-observation): an explicitly installed host policy selects direct identities from canonical containment, the existing Processor issues recipient-specific facts, and existing delivery/AgentTurn L1 produces transient Percepts. Historical inspection evidence is distinct from current operation authority; restore reinstates neither inspection grants nor delivery. Exterior distance precision grants no interior access. No parallel Observation Store or autonomous Inspect executor is introduced.

The finite [GovernedObjectRelation/v1 contract](DATA_CONTRACTS.md) connects host-policy containment, release, attachment detachment and ownership transfer to the existing Resolution/Factory/Processor path. WorldState applies the validated joint state under its internal Processor capability and rejects ordinary ownership/containment patches at the actual write boundary. Death and Take retain their independent semantics; no new death disclosure, inheritance system or automatic lifecycle executor is introduced.

The [Foundational Meta-Architecture](COGNITIVEWORLD_META_ARCHITECTURE.md) organizes the state-centric world, semantic action units, relevant-state dependencies, function composition and governed evolution as a shared conceptual model alongside Core Doctrine. Detailed domain contracts and their existing authority remain with their responsible documents; this foundation does not establish new runtime interfaces or implementation acceptance.

## B3 execution expectation boundary

The [B3 contract](DATA_CONTRACTS.md#b3-immutable-expectation-and-authoritative-result-association)
adds a selected-Attempt expectation frozen before Resolution and a separate
immutable association issued after canonical Event commit. Both use the existing
system MemoryStore, signed snapshots and Runtime fence; predictions remain
subjective. Event/association failures freeze writes/capture without replaying
world actions. Checkpoint-only durability and exact ancestor membership remain
required. B3 supplies neither actor knowledge nor B4 cognitive revision.
Its [trusted entry source](DATA_CONTRACTS.md#trusted-action-expectation-source-binding-v1)
is signed before the final Attempt, whose existing fingerprint covers the
source ID/digest. Source-bound cognition uses v5; unbound historical B3 remains
ambiguous. No Runtime capability is serialized and no second Store is created.

Canonical Runtime selections additionally use [DecisionDiagnostics/v1 and B3 Selection Context/v1](DATA_CONTRACTS.md#decisiondiagnosticsv1-and-b3-selection-contextv1): complete explanations and selection inputs live in the signed versioned B3 source, outside ordinary execution metadata. Existing execution limits, legacy fingerprints, Runtime permits and checkpoint/Timeline qualification remain independent; explanatory access does not authorize an action.

NPC action submission, autonomous Inspect, NPC communication and dialogue replies share current B3 selection verification against the consumer's canonical issuer. Legacy trace reading and direct offline Decision evaluation do not provide current execution eligibility; missing authority fails closed. Inspect and response selection reuse the existing selection scope, and their independent domain and Presentation checks remain required. OC-04 Stepwise entry has no standalone-host exemption: it executes only an unchanged, currently B3-bound single action through the existing Pipeline/Resolution/Processor. Independent host-plan authority and derived/conditional/multi-step authorization are not installed; these execution paths are suspended rather than trusted implicitly. Historical progress and source records remain readable and do not create current permits.


The [Meta-Contracts authority](META_CONTRACTS.md) defines approved shared admission, physical, causal and governance boundaries. Its G1, G2 state-dependency, independent contract-admission and G-3 rules define governance-owned required sources and closure, maintainer-signed admission with trusted-host key updates, and current-state governed compensation. Its status matrix separates normative requirements from verified mechanisms and outstanding acceptance; it does not replace detailed contracts or establish runtime conformance.

Version: 1.0

The [CognitiveWorld Core Doctrine](COGNITIVEWORLD_CORE_DOCTRINE.md) defines the foundational invariants behind this architecture: independent world authority, owner-scoped cognition, reconstructed action context, validated execution, evidence-governed revision and need-based computation. The doctrine is the conceptual foundation; this document and the detailed contracts retain their specific responsibilities and implementation limits. Its unified feedback lifecycle is an objective, not a newly implemented capability.

---

# Project Definition

## Behavior Adaptation — current verified boundary

Behavior Adaptation v0.1–v0.3a established a narrow locked-door failure signal: only a Resolution-confirmed, EventProcessor-committed failed Attempt may affect the acting owner's feedback; the failed Event has no WorldUpdate and does not alter WorldState slot provenance. Its signed Attempt projection and cited condition evidence are checked before commit. Event commit and feedback application share the RuntimeWriteFence commit scope; an application failure after Event append enters recovery-required isolation.

v0.3b adds BehaviorFeedbackSnapshot v1 as a signed SnapshotBundle v2 component. SaveManager captures it under the same snapshot scope; isolated reconstruction verifies each failure against the signed Event/Attempt projection and the cited processor-issued observation evidence. Legacy Bundle v1 is explicitly legacy_not_captured, not interpreted as a failure-free past. Child timelines reconstruct independent mutable feedback state.

v0.4 has a deterministic production-decision comparison in tests/test_autonomous_world_runner.py: with the same owner, DecisionContext, candidates and configuration, changing only trusted feedback changes the adjusted score and selected candidate. The penalized action remains available. tests/test_save_restore_end_to_end.py checks checkpoint score/choice equivalence after restoration, time-based decay, and parent/child isolation; its post-restore decision re-establishes equivalent authorized observations rather than restoring old L1/WorkingMemory caches.

The legacy v1 branch remains a narrow, exact-structure locked-door adaptation mechanism. The additional [consumed physical-failure feedback v2](DATA_CONTRACTS.md#consumed-physical-failure-feedback-v2) branch handles the configured door interaction-reach result only after owner-authorized Observation, current per-item L1 qualification, actual consumption and verified proof publication. An old receipt cannot replace current qualification. Its scoring applicability is rechecked against canonical current state; restore validates the saved proof bindings without re-consuming or re-signing history. It does not establish general behavioral learning, semantic action similarity, broad outcome feedback, or personality change. Feedback does not write Goal, Emotion, WorldState or EventHistory. See DATA_CONTRACTS.md and REPOSITORY_STATUS.md for the persistence and acceptance boundary.

CognitiveWorld is a natural-language-driven AI role-playing sandbox.

The system allows players to interact with a persistent world through natural language.

The goal is not to automatically generate stories. The goal is:

> Build a world that understands player intentions, resolves attempts according to world rules, and maintains long-term consistency through causal memory.

---

# 1. Core Philosophy

## 1.1 AI Understands, World Decides

AI is responsible for:

- understanding language;
- extracting intentions;
- proposing possibilities;
- organizing memories.

AI is NOT responsible for:

- changing reality;
- creating facts;
- directly modifying world state.

The World Core is the only authority.

## 1.2 Events Are The Only Reality Changes

Nothing changes directly. All changes must follow:

```text
Proposal
  ↓
Validation
  ↓
Event
  ↓
World State Update
  ↓
Memory
```

Events are the only source of confirmed world changes.

## 1.3 Natural Language Is Not Commands

Players do not interact through predefined actions. The system does not map `Text → Action ID`.

Instead:

```text
Natural Language
  ↓
Semantic Understanding
  ↓
Intent
  ↓
Attempt
  ↓
Resolution
  ↓
Event
```

### Natural-Language-Driven World Interaction (approved architectural requirement)

Natural language is the player's primary interaction interface. Translating player intent into valid world interactions and communicating outcomes through evidence-grounded narrative is an architectural requirement, not an optional UX enhancement. The action-oriented diagram above is one branch, not a requirement that every question or observation create an Attempt or Event.

- **Intent over command syntax:** players express goals, observations, questions and actions naturally. They need not understand internal APIs, LOD parameters, scheduling policy or simulation implementation.
- **Context-sensitive interpretation:** proceed when intent is sufficiently clear, using only authorized context to resolve minor ambiguity. Clarify when remaining ambiguity could materially change the target, action or consequences. Lower interaction friction never permits unsupported target substitution or bypassing the existing clarification identity and validity checks.
- **Evidence-grounded execution:** interpretation may propose actions, request computations and organize feedback, but cannot establish world facts, authorize disclosure or bypass applicable authoritative validation and Event processing.
- **Experience-oriented fidelity adaptation:** the target design selects suitable computational fidelity from player intent and interaction requirements. Players request what to perceive or accomplish, not a compute level. This preserves the independent cognitive, perceptual and physical-computation axes; it does not claim an implemented shared coordinator. Higher fidelity grants neither more information permissions nor guaranteed discoveries.
- **Truthful, informative feedback:** distinguish attempted actions, accepted requests/actions, authoritative world changes, observed information, uncertainty and unresolved results. Acceptance is not success; proposals, inferences and unverified outputs cannot be narrated as established facts. Keep confirmed facts and non-fact clarification/fallback feedback within their existing separate Presentation contracts.
- **Player agency and optional narrative opportunities:** environmental cues, character behavior and discovered evidence may draw attention to consequential opportunities without forcing a predetermined route. Optional opportunities may genuinely be missed when the player does not pursue them; that does not license omission of required authoritative causal consequences or rewriting established history.
- **Separation of interpretation and authority:** LLM interpretation remains separate from WorldState, owner cognition, causal validation, information authorization and EventProcessor. Interaction coordinates those capabilities; narrative representation and Presentation do not replace them.

The conceptual responsibility flow is:

```text
Player intent -> contextual interpretation -> authorized computation/action proposals
 -> authoritative validation and execution where applicable
 -> evidence-grounded narrative feedback
```

This is not an API, schema or assertion of a complete production pipeline. The bounded installed player path remains as described in the system-structure section below and [DATA_CONTRACTS.md](DATA_CONTRACTS.md). General questions, goal-level orchestration, modality computation and intent-driven fidelity selection are not made executable by this principle. Narrative Intelligence suggests possibilities rather than forced outcomes; [hybrid Lazy World Expansion](#hybrid-lazy-world-expansion-selected-direction-acceptance-boundary-unresolved) retains its unresolved structure-acceptance boundary. Inspect existing production entry points before extending them; preserve WorldState, cognition, narrative and Presentation separation.

#### Contextual interaction and bounded autonomous investigation (design consensus; not implemented as a general workflow)

Free text remains available for arbitrary player intentions; displayed choices never define the complete set of permitted expressions or guarantee that every expression is executable. Clickable narrative objects, contextual shortcuts and action suggestions are complementary inputs that reduce typing. They must converge on the existing interpretation/proposal, decision and applicable Resolution/EventProcessor boundaries, rather than a parallel UI execution authority. A click establishes neither a world fact nor operation permission. A broad goal does not authorize major or irreversible actions by implication.

**Default object click: express attention/observation intent -> use the minimum justified supported adjustment, if any -> observe -> return evidence-grounded feedback.** It is not an unconditional turn command, automatic investigation, pickup, opening or attack. If the target is adequately observable, do not reorient unnecessarily; a small gaze adjustment must not silently become a head/body turn. Where orientation, position and observation mechanisms exist, use them without inventing unsupported geometry; a UI highlight cannot turn or move an actor. If stronger reorientation or approach is required but not implied by the input, retain the distinction between requesting observation and authorizing that additional action. If a target is invisible, unreachable, unmaterialized or insufficiently evidenced, apply existing denial/limited-feedback rules or a separately authorized expansion path, without promising discovery or creating structure from the click. Subsequent explicit text may ask to inspect a lock, listen behind a wall or attempt opening; those examples approve no new mechanism.

**Manner-sensitive observation:** preserve peripheral glance (no automatic formal body turn), brief glance (minimum gaze/attention adjustment), looking toward (attention and necessary gaze/head adjustment), explicit head turn, explicit body turn, close inspection (possibly more time/position/detail), and discreet peeking/watching (intended limited exposure where supported). These are semantic distinctions, not newly installed action classes. Conceptually separate attention, gaze, head orientation, body orientation, position/approach and perceptual computation. They may differ in duration, conspicuousness, exposure and causal effects; choose no stronger action than the expressed intent justifies. Unsupported mechanics remain explicitly unsupported, not silently substituted.

Observation manner may request different perceptual effort: a peripheral glance can support coarse information, while sustained inspection can request more detail under available evidence/mechanisms. It grants no access, identification or discovery guarantee. Missing geometry/history/lighting stays unresolved; do not upgrade manner merely to obtain richer output or expose internal LOD controls. Discreet observation is not automatically undetectable, and overt observation is not automatically noticed: other characters' perception, inference and responses require their supported rules, capabilities, environment and authorized evidence. Text, clicks and shortcuts preserve these same distinctions and applicable execution boundaries.

An interaction entry must be grounded in the player's current permitted context. Clickability does not prove that the character discovered, understood or may operate the referenced object. Coarser presentation may offer a scene, direction, salient object or observation entry; finer presentation may expose more specific objects/details only when supported computation, evidence and authorization permit. Unknown stays unknown. Highlighting, feedback and object lists must not enumerate the latent world or treat an LOD upgrade as an information grant. These examples are presentation granularity, not fixed levels or new DTO/schema fields. Cognitive, perceptual and physical-computation LOD retain separate responsibilities.

**Long-lived goals are not unlimited execution permission.** The design permits low-risk, reversible investigation while the player temporarily does not intervene, but each autonomous round must have a strict bound. A prototype may experiment with 2–3 consecutive steps; that is not an architecture constant or an approved default. Every round reports meaningful evidence-backed progress and returns continuation control to the player; it must not automatically renew itself indefinitely. Pause early for a major clue, contradiction, increasing risk, a permission boundary, irreversible choice, insufficient evidence or goal completion. The player must be able to interrupt, redirect, pause or abandon investigation. Each new action re-evaluates current state, evidence, feasibility and constraints; low risk alone is not authorization. Later opportunities are new work, not restoration/retry of old actions. Interruption respects existing non-cancellable commit/recovery boundaries and does not undo committed facts.

Cross-scene/time goal continuity is a product requirement, not a new durable task, Goal-write or resume contract. Current bounded Agent turns and caller-driven stepwise execution are partial foundations; they do not implement this player-goal investigation workflow. Action counts, risk criteria, pause triggers, continuation/interrupt semantics and any required persistence remain separately reviewable decisions. No general executor or automated player Agent is approved here.

The [hybrid Lazy World Expansion direction](#hybrid-lazy-world-expansion-selected-direction-acceptance-boundary-unresolved) remains authoritative: prefer minimal runnable structure for the present need and add detail on demand, while allowing complete generation for special scenarios. A known object need not have materialized internals; a new goal cannot create facts satisfying the player's wishes. Seeds, hints, clues and authored content retain their own provenance and explicitly approved effect. Causal use, dependencies and potential downstream effects distinguish derived artifacts from accepted structure; current apparent irrelevance alone does not make accepted detail disposable. Initial acceptance versus materialization versus later formal change remain distinct, and structure acceptance authority is still unresolved. Narrative cues can lead toward consequential possibilities, but optional opportunities may be genuinely missed; do not force a return to a planned plot or omit required authoritative consequences.

Narrative is not world truth; intent is not execution; a clickable entry is not authorization; Observation is not automatic Belief; candidate structure is not accepted structure. LOD is not disclosure authority, and goal persistence is not an action budget. Existing Safety, decision, Resolution, EventProcessor, owner cognition, Timeline, generation and recovery checks apply to all input forms. This consensus freezes no API, schema, coordinator or lifecycle and claims no production implementation.

## 1.4 Memory Is Not Chat History

The system separates:

- short-term experience;
- long-term world memory.

Short-term memory preserves context. Long-term memory preserves important facts and causal relationships.

---

# 2. Overall Architecture

## Current committed product boundary (2026-10-22)

The diagrams below describe responsibilities, not an assertion that every planned subsystem is complete. For the committed Anchor slice, use four cooperating responsibility groups: **world authority** (Runtime, WorldState, Resolution, EventFactory, EventProcessor and verified EventHistory); **owner-scoped cognition and decision** (Observation consumption, authorized Memory retrieval, candidate proposals and AgentDecision); **application/host coordination** (world-package validation, player session, bounded background input, saves and Runtime publication); and **Presentation/client** (recipient-authorized fact and interaction projections, thin desktop DTOs and Qt navigation). Persistence, signatures, Timeline ancestry and RuntimeWriteFence protect the applicable authority crossings; they are not a fifth source of world facts. `anchor_desktop` depends on CW application interfaces; CW Core never imports Qt.

The installed player path is bounded raw input → shared Safety → authorized Observation/context → optional LLM interpretation of a bounded request-local candidate set → CPU validation of candidate handle, method, current target authority and Runtime generation → read-only Observation projection **or** Safety/Attempt/Resolution → EventFactory/EventProcessor commit → processor-issued Observation → Presentation safety/authorization → desktop DTO. Clarification and no-result messages use separate non-fact Presentation channels. Model text and retrieval similarity cannot declare an Event, fact, target grant or successful effect. A confirmed action with no authorized visible fact receives bounded action feedback, not a fabricated Observation. Candidate methods currently come from the installed typed causal adapter; unsupported mechanisms remain unresolved.

The default product catalog lists one authored Gray Domain Beyond preview, retaining its legacy `rain-harbor` identity and working door/passage mechanisms. Unlisted compatibility definitions remain internal to save recovery and tests, not additional sample worlds. Their management entries appear only for an active session or an existing local catalog, using a neutral compatibility label; catalog presence is not proof of validity. A new session displays package-owned, safety-reviewed opening prose in a skippable Qt presentation; initial scene evidence remains available to explicit observation while a separate bounded local-model inference warms the configured interpreter; neither operation acquires world or cognition authority. See the [opening and warm-up contract](DATA_CONTRACTS.md#world-pack-opening-and-local-model-warm-up). The product includes asynchronous desktop input, explicit scenario-state persistence, signed Bundle verification and first-publication cold resume of the original Timeline. Cold resume rechecks the signed checkpoint, complete Event lineage and ancestor resources before publishing an isolated Runtime with a new session/generation; it does not fabricate an active parent or promise recovery of transient tasks, Observations or UI delivery. The later detailed layer descriptions retain their historical and future-design scope. Current product acceptance and evidence limits are indexed in [REPOSITORY_STATUS.md](REPOSITORY_STATUS.md).

## Entity composition, declarative JSON and mechanisms (proposed evolution; not implemented)

ECS is a **candidate representation model to validate**, not a description of the current engine or an instruction to replace Runtime. This direction refines the existing Entity-state/anti-enumeration design below. The four responsibility groups above stay unchanged: composition belongs within world modeling; Systems and Mechanisms calculate candidates; Resolution confirms supported outcomes; EventProcessor is the controlled commit boundary. No ECS Store, alternative world writer, new Runtime, or private-cognition copy is authorized. The proposed contracts are in [DATA_CONTRACTS.md](DATA_CONTRACTS.md#proposed-entity-component-and-relation-contracts-not-a-runtime-api); staged acceptance is owned by `POST-MVP-07` in [DEVELOPMENT_ROADMAP.md](DEVELOPMENT_ROADMAP.md).

| Concept | Proposed responsibility | Existing foundation and limit |
|---|---|---|
| Entity | Stable world identity, independent of name, temporary condition and capability | `core/entity.py` has `id`, `type`, attributes/state and explicit capability/safety fields. It is not a generic component container. |
| Component | Versioned, typed data describing state, properties, capability or relation endpoints under an explicit authority | Current Entity mappings and typed `DoorState`/`PassageState` are narrow records, not a general component schema/registry. Private Memory, Belief, Goal, Emotion and SelfModel remain in their canonical owner Stores. |
| System | Select eligible component inputs and compute bounded assessments or candidate deltas | Existing causal policies and `InteractionStateAggregator` are reusable seams. Their access to live state, clock, providers and orchestration does not establish functional purity or an ECS scheduler. |
| Mechanism | Replaceable, composable interaction calculation with declared inputs/outputs, applicability, constraints and version | Current `MechanismTemplate` and causal adapters support installed door/passage semantics; the template name does not imply a general mechanism framework. |
| Resolution / EventProcessor | Independently validate candidates, confirm supported effects, and apply authorized updates | Reuse Resolution confirmation, EventFactory, typed handlers, EventHistory and RuntimeWriteFence; a System result or JSON field is not confirmation. |

### Proposed loading and interaction flow

```mermaid
flowchart TD
    J[Declarative JSON definitions and initial components: proposed] --> V[CPU schema, version, reference, registry and P0 checks]
    V --> I[Trusted initialization or existing controlled content installation]
    I --> W[Canonical WorldState]
    W --> S[Bounded state reads and explicit calculation inputs]
    O[Current authorized Observation] --> P[Player or NPC proposal and target grounding]
    P --> S
    S --> M[Systems and composed Mechanisms: proposed general interface]
    M --> C[Candidate delta or explicit uncertainty: no write authority]
    C --> R[Existing supported Resolution and EventFactory]
    R --> E[EventProcessor and validated handler under original Runtime permit]
    E --> W
    E --> O
    O --> D[Presentation safety and thin client DTO]
```

The diagram overlays proposed representation/calculation stages on existing authority crossings; it is not an implemented ECS pipeline. Initial content is not a historical Event. Before Runtime starts, only the trusted initialization path may install validated initial data. Later creation or assembly changes require the applicable controlled content-installation or Resolution Event path. Editing JSON on disk never patches an active WorldState, changes an existing save, or proves that an Event occurred. Current `WorldPackageCatalog → parse_generation_proposal → ContentValidator/ContentRegistry → ContentInstantiator` can be reused for its supported scope; a general component declaration needs its own reviewed schema and explicit adapter into those authorities.

JSON may describe identities/display names, initial components, references, composition and schema versions. It must remain data: no executable expressions, Python import/class selectors, automatic plugin installation or authorization fields supplied by content. Host-installed registries define understood component semantics and permitted mechanisms; JSON cannot register behavior. If existing components/mechanisms suffice, a new box-like object should be a new data composition, not a required Python subclass. A truly new behavior needs a reviewed component/mechanism contract. The concrete declaration shape, registry API and migration format remain unimplemented and unfrozen.

### Pure calculation and effect ownership

Prefer explicit immutable inputs → candidate changes, assessments or uncertainty. Inputs include only necessary trusted state reads, request/Attempt identity, mechanism parameters/version, units and the relevant tick/state revision. With identical inputs and mechanism versions, deterministic Systems must reproduce their output. Inject any clock sample or seeded random sample explicitly; LLM/network calls, random draws, clocks, I/O, scheduling, persistence and commits remain separately bounded side effects. Capturing an input or producing a deterministic delta does not establish authorization or applicability.

Calculation cannot mutate canonical state, issue a permit or submit an Event. Validate mechanism applicability, evidence, hard constraints, affected slots and expected prior values at the existing adjudication/commit boundary; stale state requires fresh assessment or an unresolved outcome, never a replacement permit for an old result. Composed mechanisms must make ordering, read/write dependencies and incompatible deltas explicit; conflicting proposals cannot be silently resolved by last-writer-wins. No claim is made that current Systems/policies are all pure, or that a generic multi-component atomic update handler already exists.

### Composite identity and independent relations

A composite may reference independently identified parts. A door panel, handle, lock, hinge and frame are design examples, not an installed simulation. A part can be targeted independently only after current Observation/target authorization, existence, relevant state and Runtime generation are rechecked. Knowing a parent does not authorize every hidden child; composition traversal is not a knowledge grant. The parent's behavior must not unconditionally determine all part outcomes.

Keep these relation meanings separate: structural parent/part hierarchy; assembly/attachment; motion or force transmission; physical constraint; spatial location/containment; ownership; and organization membership/employment/business links. A structural hierarchy organizes parts and must enforce its own cycle/cardinality rules. Mechanical or organizational graphs may have different valid topology; do not impose one tree or one universal acyclicity rule on every relation. Cross-hierarchy links use explicit typed endpoint references and domain invariants, not display names or nested JSON paths as identity.

Detaching a handle would change its validated attachment relation and any explicitly affected dependencies through formal effects. The part keeps its identity; unrelated ownership, history and other relations remain intact unless their separate contracts justify a change. Detachment alone does not imply a new location, possession, destruction, loss of visibility, or permission. Relation creation/removal, dangling-reference handling and multi-record consistency need acceptance before that domain is enabled. This is not evidence that current `Relationship(source, target, attributes)` implements these transitions.

### Polymorphic mechanisms and unknown combinations

A common interaction request can yield different candidate responses according to components, current state, typed relations, actor capabilities/resources, mechanism applicability and causal/physical constraints. For example, a proposed force interaction may be assessed differently for a door, stone or machine; this does not install a general force/material solver. Dispatch should select registered contracts by applicability, not accumulate branches for particular names/worlds. Mechanisms may specialize a real domain while sharing generic composition; neither arbitrary dynamic execution nor a closed catalogue of every object is required.

LLMs may propose unfamiliar entities, organizations, component combinations or relations. CPU review must check schema/version, identity collisions, endpoint integrity, registered component meaning, applicability, evidence and budgets. Unknown schemas cannot execute or be installed; unknown mechanisms cannot confirm effects. A bounded completion/evaluation/alternative query may retain the candidate outside canonical state under `POST-MVP-02`; if no supported validation becomes available, stop unresolved. Lack of an installed model alone is not proof of impossibility, while verified hard constraints, missing authority and P0 refusals remain binding. No model output auto-installs code, grants access or creates a fact.

### Compatibility and implementation gate

Preserve existing stable references and canonical authorities during any future incremental adapter work. A proposed component representation is not currently accepted by `PersistedValueCodec`, WorldState, Bundle or typed handlers. New persistent records require explicit symmetric encoding/decoding, version/field allowlists, signature coverage and reviewed compatibility; unknown types/versions fail closed. General signed component/relation persistence is not supplied by the existing codec registration mechanism alone.

Reuse verified EventHistory lineage, Bundle validation, isolated assembly, RestoreCoordinator for active replacement and ColdRuntimeFactory/ColdRuntimePublisher for verified original-Timeline cold publication. Keep resume, fork and new-world semantics distinct; do not fabricate parent history or re-sign unknown historical data. Inherited identities/source Timelines remain intact, branch-local updates stay isolated, and outstanding tasks retain their original session/generation/permit. General graph restoration, registry dependency reconstruction and component migrations still need tests. Observation and Presentation require reviewed projections for each newly supported fact family; never dump components/relations into player DTOs. This direction starts no D4 work and does not close D3.2.4 ancestor debt. Current MVP acceptance remains the real interaction, read-only feedback, visible desktop and save/restart/restore flow, without a full ECS prerequisite.

## World dynamics, task information and bounded exploration

**Approved architectural direction; foundations are partial.** The four responsibility groups above retain their authority. “势能 A / Why” means endogenous reasons for actors or the world to change; “势能 B / Where” means allocating finite computation among relevant tasks. These are explanatory concepts, not physical energy values, new canonical Stores, or a single plot score. Information governance determines what a task may know, LOD determines calculation detail/cadence, and Resolution determines what can actually happen. None can substitute for another.

### CPU governance and open unknown paths

**严格限制不可能的结果，开放对未知可行路径的探索。** CPU governance includes retrieving known evidence, identifying missing conditions, preparing authorized model context, managing candidates and budgets, and deciding whether another query or candidate evaluation is worthwhile. Enforcing authority at commit does not require treating the installed mechanism vocabulary as a complete catalogue of possible reality.

| Evidence at the decision boundary | Required handling | Current implementation and remaining gap |
|---|---|---|
| A verified applicable hard constraint rules out the candidate, or authorization/P0 denies it | Reject that candidate/effect with the appropriate bounded reason. A P0 refusal creates no punishment, relationship change or NPC memory. | Existing authorization, Safety and typed causal checks remain binding. A subjective belief or speculative constraint is not a verified physical prohibition. |
| A path is not described by the installed model, but no verified constraint excludes it | It may enter a budgeted proposal, mechanism/condition review or alternative-path search; it cannot commit an unverified effect. | Optional effect suggestions can be translated only into already installed typed semantics. No general mechanism discovery/installation or recursive alternative-path planner is implemented. |
| Critical evidence is missing, conflicting or stale | Keep the gap explicit; query, ask, defer, lower optional exploration detail or finish unresolved according to scope and budget. | `AssessmentStatus.INSUFFICIENT_INFORMATION` and unconfirmed `ResolutionResult(outcome="unresolved")` exist. They do not establish impossibility. No-match, no-budget and no-answer remain different from confirmed failure. |

The candidate-mode desktop interpreter currently selects only offered handles/methods. This is the capability boundary of the MVP adapter, not proof that every unoffered natural-language action is impossible. A future completion proposal must name its assumptions, evidence gaps and needed installed capability; CPU validation must reject invented authority, effect claims and unsupported execution. Reducing compute may end this attempt without declaring all alternatives infeasible. Failure diagnostics may preserve safe next information needs internally; Presentation must not invent a reason or expose private evidence.

### Endogenous dynamics: the current Why path

`Goal` is an owner-held objective with priority/status and optional structured resource demands. It is one input to dynamics, not a complete state of need, intent, pressure or objective distance-to-goal. `AgentTurn.prepare_decision_context` reads owner-authorized cognition, performs bounded retrieval, and derives `MotivationAssessment` and `DecisionModulation`. The current policy uses active Goal priorities, configured personality/emotion weights, configured Goal-tension pairs and SelfModel capability requirements. “Blocked” therefore describes that narrow subjective capability test, not a general proof of physical obstruction or a measurement of resource/time pressure.

`AgentDecision` forms a `SituationAssessment` and candidates, then the installed `ConflictOpportunityScheduler` discovers configured owner-local Goal tensions, observed affordance opportunities and the separate Runtime-verified cross-Agent resource-demand comparisons. The scheduler can add bounded relevance to existing linked candidates. It cannot create a Goal, force a candidate, decide another NPC's beliefs or guarantee an opportunity succeeds. Shared resource identity/exclusive demand is not proof of actual scarcity, occupancy, hostility or cooperation. Knowledge asymmetry remains: a trusted system comparison does not grant an NPC the other owner's private Goal or evidence.

The existing Core has a narrow scheduled loop: due Agent → authorized context → motivation/candidates/findings → AgentDecision selection → ordinary Attempt/Resolution/EventProcessor → new state and authorized Observation → later scheduled turn. The host must drive `SimulationRuntime.run_step` and schedule subsequent turns; the desktop host currently creates schedulers but does not implement a continuous autonomous-world driver. General goal-versus-reality gap measurement, resource/deadline pressure, Event-driven Goal lifecycle updates, cooperation discovery, durable finding lifecycle and a unified endogenous-dynamics loop are not established. The earlier Narrative Pressure Layer is a design umbrella; the concrete scheduler and opt-in `content.expansion` coordinator are partial foundations, not an installed global narrative director. Content expansion requires an explicit host need policy/factory and uses existing content validation/installation Events; no default policy generates a plot or new entity.

### Compute allocation: the current Where path and future scheduler

The present budgets are local: AgentScheduler/EventScheduler choose due work by simulation time; owner findings rank by bounded importance/relevance; AgentTurn limits query/round/result counts; semantic retrieval limits authorized scan IDs; EventTreeExplorer limits materialized branches and optional provider calls; causal advice has its own call bound. These limits are not an aggregate Token, latency or cross-agent resource scheduler. EventTreeExplorer consumes an already selected proposal's checked decision trace; its lazy children and optional unassessed provider children are diagnostic alternatives, not simulated futures or a replacement decision. No live branch Provider, branch WorldState rollout or reusable cross-turn exploration cache is configured.

A future host/CPU allocation policy may consider endogenous pressure, task/player relevance, affected scope and consequence, uncertainty/information value, cost, diversity/duplicate effort and expiry/decay. These are experimental policy dimensions, not implemented global weights, success probabilities or hard world constraints. It must record why a task/branch was expanded, reused, deferred, degraded or stopped and distinguish budget pruning from causal rejection. Reuse requires unchanged evidence, scope, Timeline/session/generation and relevant state versions; no existing cached trust is implied. It must not always pick the easiest-to-succeed path or force all agents toward one global story goal.

Cognitive, perceptual and physical-computation LOD keep independent inputs, budgets and escalation requests. A shared future envelope may arbitrate work; it may not trade away permissions, confirmed consequences, collision/hard constraints or Event validity. Lower perceptual detail grants no extra knowledge, lower cognitive effort changes no belief without governance, and lower physical precision must conservatively escalate or remain unresolved when important effects cannot be validated. None of the three-axis coordinator, general physics precision ladder or global model/Token scheduler is implemented.

**Future cross-domain coordination, beyond the approved three axes:** one bounded allocation policy may compare cognitive reasoning, authorized perception/spatial queries, physical assessment, social-causal review, Memory retrieval/update and Event Tree exploration by uncertainty, importance, causal coupling, downstream consequences and cost. This extends resource accounting; it does not merge those domains' validators, owners or results into one authority. Social conflict or inconsistent evidence may request local review along known source/participant/mechanism links, but may remain legitimate disagreement or deception. No unified conflict vocabulary, cross-domain propagation algorithm, global budget ledger or production coordinator is specified or implemented. Spatial distance alone neither determines detail nor excuses neglecting a consequential remote event.

### Task-driven information and production context

The approved flow is **task/recipient binding → need analysis → scoped retrieval → authorization and freshness checks → relevance/sufficiency review → bounded structured model context → explicit gap disposition**. Authorization restricts searchable sources before any private text reaches a Provider and is rechecked on returned candidates and before use. Finding one relevant Memory is not proof that all task preconditions are known. No uniform production-context service currently implements this full flow.

| Existing seam | What can be reused | Contract still needed |
|---|---|---|
| `AgentTurn` / `CognitionContext` / immutable `DecisionContext` | L1-consumed owner Observations, linked canonical cognition and bounded L5 Memory queries; no Store reference enters the decision snapshot | General task identity/need vocabulary, per-condition sufficiency and aggregate context/Token accounting. Current L5 stops after a matching query and retains uncertainty when none matches. |
| `MemoryRetriever`, `HybridMemoryRetriever`, `MemoryEventIndex` | Owner/Character ID scope, canonical Store rechecks, optional local embeddings and verified current L1 Event anchors | General entity/temporal/causal retrieval, semantic sufficiency, cross-channel evidence fusion and spreading activation. An index hit is not truth, a grant or a mechanism. |
| `AuthorizedStateQuery` / `AuthorizedQuerySession` | Bounded current-actor Observation evidence for an Attempt; source/tick/visibility checks | A task-wide source plan and gap lifecycle. EventHistory verification authenticates history; it does not expose all Events to the NPC/model. |
| `InteractionStateAggregator` / installed causal policies | CPU-only Attempt-bound canonical physical reads and verified effect preconditions | General structure/material/force models and safe review of unmodeled mechanisms. These internal objective reads do not grant NPC knowledge. |
| Player service / pending clarification / read-only Presentation result | Session/generation-bound handles, finite follow-up state and trusted Observation re-projection | A generic information planner must preserve these contracts rather than using UI text concatenation or a new parallel result path. |

NPC decision tasks may receive only the owner's current authorized knowledge and explicitly distinguished beliefs/inferences. A system/world-planning task needs a separately host-issued purpose and source capability; even a wider system view cannot be copied into an NPC prompt or treated as an Observation. The current cross-Agent resource projection is one narrow system capability, not a general world-model prompt. Keep objective evidence, subjective cognition, installed causal rules, hypotheses and candidate futures distinct, with provenance, temporal scope and uncertainty. Narrative text cannot supply authoritative state. Database presence is neither permission nor relevance; relevance is not permission either. Context construction must bound query work, candidates and model input; the general Token/latency envelope remains proposed.

Future LLM-proposed information needs are a later extension to this CPU foundation: the model may request a structured information type, while CPU policy checks caller, source class, necessity, cost and permissions, performs or declines retrieval, and filters the result again. The requestor gains no access by asking. Optional dual-LLM isolation does not replace this policy and is not a current MVP dependency. Task/context/exploration state is transient unless an explicitly reviewed persistence contract includes it; current Bundle v2 excludes provider work, scheduler/tree diagnostics and pending clarification. World replacement or restore invalidates old results under the original Runtime permits. The signed Event/ancestor, cold-resume and publication contracts remain mandatory for every real effect.

The conceptual flow below does not assert that all of its future planning stages are installed. Current capability and missing links are specified above and in the roadmap.

```mermaid
flowchart TD
    F[Committed Events and WorldState] --> O[Authorized Observation]
    O --> K[Owner knowledge and governed cognition]
    K --> W[Goals and motivation: Why]
    K --> T[Host-bound task or due Agent turn]
    P[Player input] --> T
    T --> I[CPU needs, scoped retrieval and context: partial foundations]
    I --> L[Bounded candidate generation with optional LLM]
    W --> L
    L --> A[Source-bound conflict and opportunity findings]
    L --> V[Player candidate and target validation]
    W --> A
    A --> C[CPU candidate evaluation and AgentDecision selection]
    A -. future task request .-> T
    C --> R[Safety, Attempt and Resolution]
    V --> R
    R --> E[EventFactory and EventProcessor under write fence]
    E --> F
    O --> D[Presentation safety and thin client DTO]
    Q[Future compute allocation: Where] -. budget .-> I
    Q -. budget .-> L
    Q -. budget .-> B[Event Tree candidate exploration]
    C --> B
    Q -. independent requests .-> X[Cognitive, perceptual and physical LOD: design]
```

This diagram omits non-fact clarification/read-only/error branches for readability; they retain the separate contracts above. Player candidate validation and NPC AgentDecision are separate branches that meet at the ordinary Attempt/Resolution boundary; the player path does not require NPC scoring or a scheduler finding. A tree branch has no arrow that commits it directly. System-level findings require their own host-authorized source projection, and only owner-filtered findings enter an NPC decision. The future compute/LOD envelope does not replace the current Runtime schedulers. “Narrative Pressure” is the earlier design term for part of the Why/attention direction; UI remains a consumer of authorized Presentation, not an arbiter of the loop.

## 2.1 Layer Separation

The system is divided into layers with distinct responsibilities.

### World Layer

The World Layer provides the foundation for world records:

- Entity;
- Relationship;
- Event;
- WorldState;
- CausalGraph.

The World Layer describes what exists in the world, its relationships and state, and recorded causal links. As a future modeling direction, an Entity is best understood as a stable identity with a set of permission-bounded state slots, rather than as a behavior-rich object whose type dictates what it does. Categories and interfaces may define which slots exist, their initialization, and permitted readers/writers; they do not prescribe runtime actions. This direction does not erase the current Entity model or merge private cognition into WorldState.

Agent/Character autonomy is compatible with this state-centered model. An Agent is an autonomous decision subject because `AgentDecision` reasons from that owner's available Observations, Goals, and authorized cognition, not because an Entity subtype contains a prewritten behavior script. Personality, Memory, Belief, Goal, Emotion, and SelfModel remain in their existing authoritative owner-scoped Stores and cognition boundaries; treating them conceptually as subject state does not authorize a duplicate Entity field or parallel Store.

It does not contain:

- AI logic;
- personality systems;
- character behavior decisions;
- story generation;
- specific world settings.

### Cognition Layer

The Cognition Layer simulates the cognitive structures of individual characters. It does not store world state, execute events, or directly modify reality.

#### Personality

Personality describes a character's relatively stable tendencies, including:

- personality traits;
- behavior preferences;
- value orientations.

Personality is not an Entity field. Entity represents an existence in the world; personality belongs to a character with cognitive capabilities.

#### Memory

Memory preserves and organizes a character's experiences. It distinguishes:

- short-term memory;
- long-term memory.

Long-term memory is stored in a structured form and preserves important events and causal relationships.

#### Belief

Belief represents a character's cognition of the world. A character's belief may differ from the actual WorldState.

#### Cognitive governance: three independent judgments

Approved architectural principle: keep **rule compatibility**, **cognitive credibility**, and **world-fact qualification** independent. The aim is to govern the consequences of cognition, not to eliminate every mistaken Belief or imaginative thought.

- **Rule compatibility:** determine whether a proposed world claim or executable effect is compatible with applicable hard constraints and declared capabilities. A contradiction cannot be accepted as a valid world-state claim or authorized executable effect. The occurrence of that thought in a character's cognition is a different matter: impossible or irrational ideas may remain subjective cognitive/narrative content unless an explicit applicable constraint prohibits them. A character's mistaken intention is not permission to bypass a hard rule. Distinguish attempting an allowed action whose desired outcome cannot succeed from asserting that the impossible outcome occurred.
- **Cognitive credibility:** assess what this character has reason to believe from its own information and applicable interpretation policy. A rule-compatible, plausible hypothesis may remain unverified. Eligible uncertainty, imagination and mistaken interpretations may influence attention, risk, Goals, information-seeking or action selection without becoming established facts. Model confidence, plausibility, repetition and lexical similarity are not independent factual evidence; subjective confidence is not calibrated truth probability.
- **World-fact qualification:** only applicable authorized, validated formal world-transition mechanisms can commit canonical changes. Neither compatibility, confidence nor supporting evidence substitutes for source, owner, information authorization, history, Runtime and EventProcessor requirements. Cognitive governance acceptance authorizes the supported cognitive update; it does not certify its content as objective truth.

The conceptual lifecycle is hypothesis/interpretation/intention or action-candidate generation (possibly by an LLM) -> applicable compatibility and cognitive governance -> eligible subjective influence -> ActionProposal/Attempt -> Resolution -> valid formal Event submission and EventProcessor commit -> recipient-authorized Observation -> actual qualified consumption -> supported cognitive review/revision -> later decisions. These are responsibility boundaries, not a new universal API or schema. Imagined events, intended actions, attempted actions, committed outcomes, received evidence and interpretations remain distinguishable. Revision cannot retroactively rewrite the source facts, evidence or historical authorization.

Current implementation is narrower than this principle. Typed contextual Belief matching handles exact owner-consumed, history-qualified confirmed-failure bindings with bounded scope/age; formal physical candidate revalidation, private physical-result Observations, ordinary L1 qualification and opt-in existing-Belief Validator/Applier review provide real separate boundaries. The contextual matcher intentionally gives unsupported/ambiguous matches no typed score; the principle does not relax that gate or add a hypothesis write path. General compatibility checking for arbitrary natural-language hypotheses, calibrated credibility and comprehensive handling of impossible or irrational cognitive content remain incomplete. This is not a complete scientific cognition model or a claim to eliminate LLM hallucinations. [Current typed matching contract](DATA_CONTRACTS.md#typed-contextual-belief-decision-view).

#### Goal

Goal represents a character's current objectives and motivations.

#### Emotion

Emotion represents a character's short-term psychological state.

### Cognition Store Ownership

`CognitionContainer` is a compatibility facade: Personality, Belief, Goal, and SelfModel records are owned by their dedicated authoritative Stores and the container delegates reads/writes instead of keeping duplicate copies. Emotion remains container-owned. Long-term Memory is owned only by `MemoryStore`; CognitionContainer does not store Memory. `CognitiveRuntime` builds transient CognitionState and maintains WorkingMemory through its WorkingMemoryStore. Its optional direct Belief/Goal/SelfModel Store inputs remain for legacy callers; AgentTurn obtains authoritative snapshots through CognitionContext.

### Cognitive LOD (Approved Design, Not Implemented)

Cognitive Level of Detail allocates reasoning resources dynamically according to NPC importance, player interaction needs, relevance to current events, and available cognition-compute budget. Future scheduling may include a reasoning priority queue, dynamic NPC wake-up, batched background updates, and upgrades or downgrades in reasoning precision.

All precision levels operate on the same authoritative cognition Stores and canonical state. Lower precision may reduce update frequency or reasoning granularity, but must not discard an already-confirmed important Event or its resulting experience. Returning to higher precision may reconstruct analysis from recorded facts and existing cognition, but must not invent objective Events or character experiences that did not occur. LOD controls computation only; it grants no authority to alter WorldState or confirm Events.

Cognitive LOD does not add or redefine cognition layers: L1 Perception, L2 Working Memory, L3 Long-term Memory, L4 Beliefs & Self-Model, and L5 Metacognition remain the same. Emotion and Motivation remain cross-layer modulators. Cognitive LOD and Causal LOD are separate design concerns and must not be conflated. Every item in this section is approved future design, not implemented behavior.

<a id="relevance-and-runtime-budget-boundaries"></a>
#### Relevance and Runtime budget boundaries

The [L3 relevance/source/consumer contract](META_CONTRACTS.md#relevance-and-resource-authority), [Simulation workload boundary](architecture/WORLD_SIMULATION.md#significance-and-simulation-workload) and [owner-cognition boundary](architecture/COGNITION.md#relevance-and-owner-cognition) govern future resource consumers. Runtime's current due-work limits and bounded per-turn candidate/retrieval/review/provider work are local controls, not an implemented unified allocator or complete dynamic three-axis LOD service. Resource demand does not approve allocation; allocation grants neither information access nor source/action permission. Analysis, demand assessment, allocation, cognition processing, autonomous decision and formal execution retain separate boundaries.

No new Runtime owner, queue, Store or lifecycle responsibility is assigned here. Before enabling a consumer, its domain contract must establish the actual allocation owner and exact work/identity binding, permitted inputs, hard limits, invalidation and applicable creation/cleanup responsibility. Future completion, Runtime.stop or a budget decision is not responsibility terminalization. Existing Session/Fence/generation, Processor/History, P0-A and B+C boundaries remain unchanged. The [P5 transitive prohibition](META_CONTRACTS.md#mnu-v1-transitive-restrictions) also covers indirect triggering, selection and reevaluation that change prohibited budgets, scheduling, exploration or wake-up frequency; intermediary calls confer no additional permission.

Fairness, minimum service, anti-starvation, escalation/de-escalation and side-channel mitigation remain domain gates, not guarantees supplied by current scheduling. Budget exhaustion cannot silently discard required canonical consequences or fabricate knowledge. Reused or restored analysis must revalidate its applicable dependencies and qualifications under the [V1 checkpoint policy](META_CONTRACTS.md#commit-knowledge-and-recovery-semantics); it cannot restore old execution authority or introduce per-operation durability. The Runtime section does not freeze cache representation, evidence-independence machinery, thresholds or algorithms.

#### Cognition Update Validation Layer

Cognition state changes must not directly modify stored cognition data. Changes are first represented as proposals and then checked before applying them:

```text
BeliefUpdateProposal
  ↓
CognitiveUpdateValidator
  ↓
CognitiveUpdateApplier
  ↓
BeliefStore
```

```text
GoalUpdateProposal
  ↓
CognitiveUpdateValidator
  ↓
CognitiveUpdateApplier
  ↓
GoalStore
```

```text
MemoryProposal
  ↓
Memory decision and write authorization
  ↓
MemoryPersistence
  ↓
MemoryStore
```

A Proposal describes a candidate change; it does not mean that the change has occurred. `CognitiveUpdateValidator` and `CognitiveUpdateApplier` govern Belief/Goal proposals and now also a narrow SelfModel evolution proposal. SelfModel evolution only appends an explicitly tentative self-understanding entry supported by this owner's newly L1-consumed Observation references; the canonical SelfModelStore checks owner, exact prior snapshot, source Observation/Event pairing, and that no stable identity/capability/limitation field changed. Personality evolution remains unimplemented because its relatively stable fields have no approved bounded-change contract. Cognition updates do not directly modify WorldState; changes to reality still follow the Event Pipeline.

The current narrow Cognitive Causality slice is an opt-in, owner-scoped semantic review in `AgentTurn`: newly L1-consumed trusted Observations and that Character's existing Beliefs may be presented to a review provider. The provider may describe uncertainty and propose at most one revision of an existing Belief. AgentTurn binds the revision to the exact newly consumed Observation IDs and their source Event IDs, then uses the existing CognitiveUpdateValidator and CognitiveUpdateApplier against the canonical BeliefStore. The refreshed Belief snapshot is available to the same turn's DecisionContext and later turns. `SimulationRuntime` can explicitly inject a provider per Agent turn; its optional Ollama provider is selected only by `COGNITIVEWORLD_COGNITIVE_REVIEW_PROVIDER=ollama`, reuses Dialogue's loopback-only transport and shared Ollama model/URL/timeout/token settings, and never falls back to a remote endpoint. Enabling dialogue Ollama alone does not enable transmission of cognition data. The local model adapter is a semantic proposer, not a cognitive authority. This is evidence-grounded subjective revision, not a general psychological or cognitive causal engine. Provider failure or invalid output leaves prior cognition in place; neither this path nor a Belief revision creates a world Event. A local synthetic end-to-end model run has now validated this narrow path, including canonical BeliefStore update and a later turn reading it. It does not establish general semantic reliability or eliminate intermittent model latency.

### Observation Layer

The Observation Layer converts objective world changes into information available to a subject:

```text
World Fact
  ↓
Observation
  ↓
Character Cognition
```

Observation does not modify WorldState or create facts. It is the only entry point through which Cognition receives external information. Different characters may receive different Observations of the same world fact.

The Phase 12.0c-2 ingestion boundary is fail-closed: a manually constructed Observation or a record merely retrieved from ObservationStore is not trusted input. `CognitiveEvolutionEngine` validates source provenance and unchanged payload before forming event-driven proposals; `CognitiveRuntime` and the lower-level `PerceptionProcessor` validate provenance and observer ownership before forming Percepts. ObservationStore remains copy-isolated storage, not an authorization authority. Phase 12.0c-3 adds immutable `ObservableFact` and `EventTimeObservationContext` contracts. EventHandler defaults to producing no facts; EventProcessor issues event-bound facts only from explicit typed drafts after the trusted Event has been successfully applied, and EventHistory stores the associated evidence without authenticating it. Phase 12.0c-4 adds a narrow production path for a controlled room-light state transition. SimulationRuntime supplies the simulation clock and registered Agent identities; EventProcessor applies the update and captures registered observers' WorldState positions and typed sensory capabilities at the same synchronous post-update event boundary, with relevant environment conditions from that state. The Event timestamp is retained as descriptive source data and is not used as the simulation clock. A default-deny VisibilityPolicy issues a signed Observation only for a registered observer with known sight capability at the event location, when the resulting room state confirms the light is on. The Observation contains only the typed ObservableFact, never Event metadata. The legacy `process()` return remains `None`; `process_with_evidence()` remains available. EventTimeObservationContext labels its captured state as post-update. The in-process receipts guard ordinary misuse only; they are not a security boundary against malicious same-process code.

Ordinary L1 now qualifies each Observation against an assembly-bound canonical EventHistory before Percept construction. Persistent runtimes verify the signed lineage and inherited prefix; an authoritative live in-memory history may instead establish current-process Event/evidence membership without claiming durable authenticity. Exact Event, processor evidence, fact and issuance-context bindings are checked through the existing observation policy. The issuer-bound Timeline and generation describe delivery, not original Event ownership or current action permission. Unproved ancestry, unavailable history or recovery-required history defers ingestion; a proven nonmember is ineligible. Neither case adds Percepts or receipts or changes the affected WorkingMemory. Mixed batches retain independently eligible work. A direct compatibility call without bound history now reports deferred qualification rather than silently ingesting. This is ordinary transient cognition, not B2 proof issuance or a new action authorization. See [the ordinary L1 result contract](DATA_CONTRACTS.md#ordinary-l1-per-observation-history-qualification).

Phase 12.0c-R adds narrow in-process reliability markers to the existing EventHistory. EventProcessor reserves an Event ID before handler work, marks entry into the WorldState update boundary, then records the Event and evidence before Observation delivery. A repeated Event with matching source content reuses recorded evidence and never invokes the handler or applies its WorldUpdate again. A failure before WorldState application releases the reservation and can be retried; once application begins, failures are marked `RECOVERY_REQUIRED` and automatic replay is denied because WorldState has no rollback or durable transaction support. Observation delivery is marked pending before saves; retry reuses EventHistory evidence and regenerates the same observer/fact-scoped Observation IDs, so it does not reapply the Event. ObservationStore overwrites the same ID, making a repeated save idempotent for this path. These markers are process-local and do not provide crash recovery, durable atomicity, or cross-process coordination.

`CognitiveRuntime` now keeps WorkingMemory percept references unique by stable `percept:{observation_id}` identity. Re-consuming the same Observation is a no-op for stored percept references; distinct Observation IDs remain distinct even when text/content matches, and Agent memories remain owner-scoped. CognitiveEvolutionEngine continues to produce proposals only; Belief/Goal writes still require the existing validator/applier, including stale-value checks. This does not make arbitrary external proposal application globally exactly-once.

For bounded stepwise execution, `CognitiveRuntime` also retains process-local L1 consumption receipts in the runtime instance, bound to owner, intact Observation snapshot, source Event, and its existing WorkingMemoryStore. `CognitionState.percept_ids` continues to mean newly ingested percepts for that call; an empty list on replay does not negate a previously validated receipt. Stepwise continuation checks the receipt rather than accepting an ObservationStore row or a caller-supplied percept ID. Receipts do not survive process restart and are not a security boundary against malicious same-process code.

### Decision Layer

Player Decision and Agent Decision are separate flows. They share the Attempt-to-Resolution path, but their decision inputs are not mixed.

#### Player Decision

```text
Natural Language
  ↓
Intent
  ↓
Attempt
```

#### Agent Decision

Agent Decision receives Cognition State, Goal, Emotion, Relationship, and Belief:

```text
Cognition
  ↓
Action Proposal
  ↓
Attempt
```

Both flows continue through:

```text
Attempt
  ↓
Resolution
  ↓
Event
```

Player Decision and Agent Decision remain distinct up to their common Attempt boundary.

Phase 12.1 extends `AgentTurn`'s owner check into a deep immutable `DecisionContext` snapshot. L1 is populated only from Percepts created from verified, owner-matched Observations; L2 is the owner's isolated WorkingMemory snapshot; the initial L3 input included Memory records referenced by that Character and owned by the same Agent; L4 includes owner-scoped Beliefs, Goals, Personality, and SelfModel; Emotion remains cross-layer input. Source references remain attached to Percepts, Memories, Beliefs, and Goals so subjective claims are not reclassified as objective world facts. The snapshot contains no Store or WorldState references and rejects mixed-owner records.

Phase 12.2 adds owner- and Character-reference-scoped retrieval over the existing `MemoryStore`. `MemoryRetriever` ranks only supplied Character-linked IDs by deterministic lexical overlap, then by stored finite importance when every record in an equal-overlap group has a valid value, and otherwise by ID; it returns immutable snapshots preserving each source Event ID. Importance and relevance do not establish truth or confidence. No time or emotional-salience scoring is claimed because `Memory` has no such fields.

`AgentTurn` now provides bounded L5 retrieval feedback through a replaceable `MetacognitionPolicy`; the default `BoundedMetacognitionPolicy` may request a distinct second query only when the first search found no matching memory. A per-turn hard bound is two retrievals, two feedback rounds, and five results per query; duplicate queries are skipped, and exhausted/no-cue cases preserve uncertainty. Feedback is turn-local and cannot write cognition Stores. Memory retrieval reads the canonical Store without mutation. Phase 12.2 represented Motivation through Goals; Phase 12.3 adds a derived MotivationAssessment and DecisionModulation without changing persistent Goal values or adding a cognition layer. Phase 12.4 adds a bounded autonomous proposal policy for `DecisionContext`. Direct `CognitionState` and Mapping inputs retain the legacy placeholder proposal. `AgentActionLoop` preserves its historical placeholder path for an uncustomized base `AgentDecision`; explicitly supplied policies and AgentDecision subclasses use the DecisionContext strategy path. `AgentTurn` continues owner-scoped snapshot assembly before dispatch.

### Hybrid associative retrieval (Approved Design; Narrow Channels Implemented)

The approved direction extends the current lexical retriever with complementary, selectively invoked retrieval channels: exact lexical/entity lookup; semantic similarity; time/event lookup; entity and evidence-constrained causal lookup; and bounded activation spreading over a rebuildable associative index. A query need not invoke every channel. Direct and associative candidates are merged, deduplicated, and reranked with provenance and evidence state retained. A bounded metacognitive follow-up may request another search when the current evidence is missing, conflicting, or insufficient for the response need.

Keep four scopes distinct: what the current Agent is authorized to know; which derived indexes may be searched for that Agent; which records entered this query's candidate set; and which candidates fit the current DecisionContext budget. A record omitted from this turn's context is not thereby nonexistent, permanently unsearchable, or evidence of absence. Index scope never expands authorization: every candidate is re-read from canonical Memory and rechecked against the active owner/Character access contract before it can enter cognition.

The derived graph may contain entity nodes (people, places, objects, organizations, and concepts), event nodes (source, participants, time, and linked Memory records), directed causal relations, and semantic labels/relations for aliases, paraphrases, and indirect association. Anchors may come from authorized entities/events, semantic labels, and the current query. Bounded activation may spread over typed edges, but the graph is a discovery index: it does not replace canonical Memory, EventHistory, or world-fact storage and cannot establish a new fact or causal claim.

Keep record attributes separate from query-time node activation, edge propagation weight, context fit, temporal validity, and evidence reliability. A future implementation may bound hop count, fan-out, repeated-path contribution, cycle revisits, visited-node state, and total compute. Causal edges must follow direction, time, and verified source constraints; semantic edges only expand candidates and never prove causality. Activation decay is not forgetting; a low score is not permanent exclusion; a traversed path is not proof that a causal relation holds; and retrieval failure is not proof that a fact does not exist. Exact formulas and weights remain experimental rather than frozen architecture.

Candidate ranking must preserve source IDs, association path, time, authorization scope, evidence status, and known conflicts. Similarity, activation, and stored importance are relevance signals, not truth or confidence. Metacognition may request bounded additional retrieval rounds/candidates under explicit per-turn and aggregate compute budgets; it cannot write Memory or silently fill evidentiary gaps. If evidence or budget is insufficient, keep the answer uncertain or unresolved.

The index is derived and rebuildable from validated canonical records and authorized identity links. Retrieval and association do not give an NPC global WorldState access and do not mutate WorldState, EventHistory, Memory, Belief, Goal, or relationship state. Confirmed world changes still follow the existing Resolution → EventFactory → EventProcessor → WorldState path. This design may later request cognitive LOD budget, but retrieval, perception, and physical-computation policies remain separate responsibilities.

Current capability includes the Phase 12.2 lexical `MemoryRetriever` over Character-linked IDs, with immutable source-preserving snapshots and a bounded L5 follow-up. An opt-in `HybridMemoryRetriever` adds a narrow, disposable semantic candidate channel through a host-injected `EmbeddingProvider`. It rebuilds from at most 64 current authorized Memory IDs per query, keeps lexical results in their existing order, then fills unused result slots by cosine similarity with stable ID ties. The provider receives only text from owner-matched, Character-linked, semantically retrievable canonical Memory; no network or model adapter is installed by default. A timeout, invalid vector, or Runtime-generation change leaves lexical results intact. An explicitly injected `OllamaEmbeddingProvider` now supports only a validated local HTTP loopback origin and Ollama `/api/embed`; it uses bounded native batches and supplies only authorized Memory content text or the bounded query text. It does not make AgentTurn asynchronous, enable remote disclosure, or change Event/Memory authority. The index is rebuilt for each query, retains only IDs, source references, text digests and vectors, and re-reads current canonical Memory before returning a detached snapshot. This is candidate discovery, not source Event verification, a read grant, or a factual or causal judgment. A host using a slow or remote provider must separately approve its data scope and schedule the AgentTurn away from a UI main thread; the retrieval slice has no general background AgentTurn executor.

The separate narrow Event-anchored candidate locator used by `AgentTurn` is rebuilt from the current authorized Memory IDs and a completely verified Runtime EventHistory. Its anchors are issued only from a trusted Observation that matches the verified source Event and Timeline, carries the issuing Runtime's session and restore-generation binding, and has passed this turn's L1 consumption receipt. An Observation from another Runtime or an earlier restore generation cannot anchor retrieval even when its Event ID and Timeline match. Event-linked candidates are re-read from canonical MemoryStore and merged after lexical and optional semantic results under the existing result limit. Without a verified anchor, this Event channel adds nothing; a consumed Observation that cannot produce a valid anchor, or a later Runtime/history binding failure, marks it unavailable in metacognitive feedback and retains the authorized direct retrieval results. This slice does not provide natural-language event-anchor extraction, temporal search, general entity/causal links, activation spreading, cross-channel evidence ranking, or a shared global retrieval-budget coordinator. Those remain approved design only and are not implemented or tested as production capabilities.

The task-driven information section above defines the proposed need-analysis, sufficiency, context and gap lifecycle that these retrieval channels may serve. Existing bounded L5 queries are its reusable foundation, not a completed general planner. Roadmap `POST-MVP-01` stages CPU-only governance before optional model-proposed information needs; `POST-MVP-02` owns bounded alternative/future exploration. Neither depends on dual-LLM deployment or extends NPC access.

### Narrative Layer

The Narrative Layer provides conflict possibilities, opportunities, Event Tree expansion, and narrative pressure. It presents possibilities; it does not decide character behavior or control the world.

### Worldbook Layer

The Worldbook Layer is an emotional connection layer between the player and the world. It is a special user-facing entry point that supports emotional connection, a sense of belonging to the world, and a long-term sense of companionship.

It preserves the player's long-term understanding, creations, and emotional accumulation related to the world, including:

- World Lore;
- Player Notes;
- Archives;
- Collections;
- Meaningful Records.

Worldbook is an external layer for collecting the meaning the player gives to the world. It is not WorldState, Memory, Entity data, or an AI Prompt.

These concepts have distinct roles:

- **WorldState** represents the world's current true state.
- **Memory** represents experiences of a character or system.
- **Worldbook** represents meaning the player gives to the world and what they choose to collect over time.

Worldbook does not directly affect world operation. Any desired world change must follow the normal flow:

```text
Intent
  ↓
Attempt
  ↓
Resolution
  ↓
Event
  ↓
WorldState
```

### Layer Relationships

The World Layer records world existence, relationships, events, state, and causal links. The Cognition Layer uses its own state to understand the world and form decision tendencies. The Decision Layer turns intentions into attempts and results. Any resulting change must still be represented by an Event before WorldState is updated.

## LLM Abstractor Layer

The LLM Abstractor is an optional extension layer for text abstraction, knowledge extraction, structured resource generation, and assistance with cognitive analysis.

```text
External Knowledge
  ↓
LLM Abstractor
  ↓
Structured Resource
  ↓
Cognition / Narrative / Scenario
```

The LLM Abstractor must not:

- store raw source-work text;
- copy specific characters;
- copy specific plots;
- directly generate World Events;
- directly modify WorldState;
- replace the Resolution System.

LLM outputs are Proposals or Resources, not Reality. AI provides understanding and suggestions; World Core remains the authority for reality.

## Third-Party Implementation Independence

Public projects and papers may inform general architecture ideas, algorithmic principles, and trade-off analysis. Record sources that inform a design. Do not copy, translate, rewrite, port, or closely imitate third-party project code, Prompt templates, or distinctive implementations, including section-by-section reproduction; do not copy project-specific classes. Design implementations independently for CognitiveWorld's requirements, data contracts, architecture, and authority boundaries. The detailed engineering rule is in `ENGINEERING_RULES.md`.

---

# 3. Cognitive Layer

The Cognitive Layer understands player behavior.

## 3.1 Semantic Understanding

Input: player natural language.

Example:

```text
"I want to convince the guard to let me enter."
```

Output meaning representation:

- goal;
- target;
- motivation;
- method preference.

It does not execute actions.

## 3.2 Cognitive Process Model

The cognitive process is modeled as:

```text
L1 Perception
  ↓
L2 Working Memory
  ↓
L3 Long-term Memory
  ↓
L4 Belief / Self Model
  ↓
L5 Metacognition
```

This is a process model, not a strict one-way pipeline. Bounded feedback is allowed during a decision turn (for example, a Goal may focus Perception, or Metacognition may request another relevant retrieval). Turn-local recalculation is distinct from persistent cognition evolution, which must use the existing authoritative Stores and their update governance. Existing Personality, Goal, Emotion, Belief, and Memory data models remain cross-cutting state; the process model does not replace them.

Emotion and Motivation are cross-layer modulators, not additional cognition layers. NPC decisions use all five layers through the Phase 12.4 owner-scoped SituationAssessment. Individual emotion thresholds, impulse ceilings, and growth curves come from character cognition; irrational tendencies remain bounded and context-grounded. Decision emits proposals only; Resolution determines outcomes. Phase 12.4 implements a bounded proposal policy, while the default ResolutionEngine remains unresolved without an installed world-rule policy.

The Phase 12.2 retrieval/review baseline is context preparation, not itself an autonomous action policy. Phase 12.4 adds bounded Emotion/Motivation-aware candidate ranking, but does not implement Belief/Memory truth evaluation, general contradiction resolution, persistent metacognitive learning, or changes to Resolution.

### Hybrid cognition execution levels (architectural direction; unified policy not implemented)

The five layers above describe **cognitive functions**, not mandatory compute tiers. A complementary three-level allocation view is: (1) deterministic fast paths for authorized fact queries, installed rule checks, known-state operations and inexpensive reactions; (2) structured cognition over owner-held Beliefs, Goals, intentions, plans, expectations, Memory retrieval, conflicts and execution monitoring; and (3) optional LLM-assisted interpretation, hypotheses, complex planning or contextual social reasoning when uncertainty, complexity, importance or causal impact warrants the cost. These levels can cooperate within one turn; they do not require separate packages, a model call for every NPC action, or a second cognition Store. A model receives only the task's authorized context and returns a proposal, never a fact or decision authority. Current deterministic decisions, bounded retrieval and opt-in model adapters are partial foundations, not a unified level-selection policy.

The intended feedback loop is authorized Perception/evidence → owner-governed Belief and Goal assessment → intention/plan and ActionProposal → authorization/Resolution → formal Event and any applicable WorldState update → authorized Observation of the actual outcome where available → comparison with the proposal's expected result → targeted Memory/Belief or method-assumption review → later decision. Its trace must retain the relevant evidence, owner, expected result, Attempt and confirmed outcome, including partial failure, unexpected effects and unresolved uncertainty. A discrepancy is a review signal, not permission to rewrite every related Belief: each update must identify the specific claim or method assumption it addresses and pass that Store's existing governance. The current locked-door BehaviorFeedback slice above establishes one narrow, persisted decision effect; it is not this general learning loop. Historical evidence and causal links needed after restore must follow the existing signed EventHistory, cognition snapshot and Timeline contracts; transient expectations or plans are not thereby durable.

### Open-ended Action Semantics (Approved Design; NPC Proposal Support Implemented)

Player and NPC behavior is not constrained to a fixed action enum. Natural-language interpretation should preserve the described behavior, intent, target, tools, method, conditions, and sequence as open-ended attempt data. This interpretation does not establish outcomes.

Player claims that an action succeeded, changed world state, or caused an NPC reaction are not facts. A novel method must not be rejected solely because it is absent from a predefined action category. A concrete, feasible method may affect the conditions Resolution evaluates; verbosity, rhetoric, or token count must not independently increase success.

Phase 12.4's NPC ActionCandidate retains open text intent, target, method, tools, preconditions, conditional steps, expected result, and uncertainties. The no-model fallback is intentionally a small deterministic baseline, not general open-ended language generation. An optional provider may propose varied methods; programmatic schema, owner, length, step, and candidate-count validation runs before evaluation. Provider output remains an untrusted proposal and cannot become a fact.

Multi-step plans are proposals, not pre-confirmed outcomes. Each step is evaluated against actual prior results; intermediate results may change or terminate later steps. Players control their own attempts; NPC cognition determines NPC responses; Resolution determines world outcomes. Players may attempt unreasonable actions, whose failure and consequences follow world rules rather than wording penalties.

## 3.3 Intent

Intent represents what the player wants to achieve.

Example:

```text
Goal: enter_castle
```

Intent does not contain a specific method.

## 3.4 Attempt

Attempt represents how the player tries to achieve the goal.

Example intent: Enter castle.

Possible attempts:

- Persuade guard
- Climb wall
- Steal key

Different attempts under the same intent may create different consequences.

---

# 4. World Core

World Core maintains reality. It contains:

- World State;
- Entity Graph;
- Causal Graph.

## 4.1 World State

Current world status, including:

- entities;
- locations;
- relationships;
- facts;
- environment.

### WorldState Authority

WorldState is the authoritative source for the current world state.

#### Entity identity continuity and epistemic disagreement (approved architectural principle)

An entity's actual identity is determined by the authoritative world model and valid evidence, independently of what a player currently observes, a UI target reference or narrative wording. Within supported world state and mechanisms, preserve identity and state continuity: changing LOD, leaving sight/the current scene, or reappearing must not itself reconstruct or change identity. Do not merge or split entities merely to simplify target tracking, UI display or plot continuity. Legitimate identity/state changes still require their applicable world mechanisms and authority; this principle adds no new transition or persistence guarantee.

Keep **authoritative entity identity**, **the observation target a player/NPC is currently tracking**, and **an evidence-based identity judgment** distinct. Reusing one observation target establishes interaction continuity only; it is not independent proof of who or what that target really is. More detailed observation may reveal identity clues, but a low-fidelity hypothesis must not silently become a confirmed fact. This principle does not require a separate target tracker or change the current canonical reference mapping.

Players and NPCs can misidentify an object through incomplete evidence, observational error or mistaken inference; NPCs can deliberately deceive. CPU validation maintains only what authoritative state and valid evidence establish. Where an identity association is unsupported, retain unknown/unresolved rather than selecting an explanation, writing the player's interpretation into world truth, or revealing hidden truth to ensure the player understands correctly. This adds no implemented general misidentification, disguise or deception simulator.

| Layer | Meaning and authority |
|---|---|
| World facts | State confirmed by the authoritative world model under applicable contracts |
| Observation results | Limited evidence received through that subject's authorized observation path |
| Character cognition | The NPC's owner-scoped judgments from its own information, experience and reasoning |
| Player understanding | The player's interpretation of narrative, interactions and clues; not authoritative world state |

These layers may disagree. Differences can shape later judgments, relationships, chosen actions and formal Events, providing real narrative causality through supported mechanisms. An Observation is not promoted to world truth by being received; an NPC Belief is not objective truth; player understanding is not WorldState. Cognition, relationship and world changes retain their separate evidence/governance, Resolution and EventProcessor boundaries where applicable. LOD and [hybrid Lazy World Expansion](#hybrid-lazy-world-expansion-selected-direction-acceptance-boundary-unresolved) must preserve accepted identities and commitments without granting knowledge or fabricating missing historical identity evidence. Neither this principle nor a narrative cue installs a new identity manager, schema or automatic cognitive revision.

#### World Initialization

WorldState may be populated through an initialization or restoration flow using:

- Scenario Loader;
- Save Loader;
- Initial World Builder.

These flows create an initial world state or restore an existing state. They are not runtime world changes.

WorldState `load_*` methods are reserved for trusted initialization and restoration. Starting `SimulationRuntime` or beginning the first EventProcessor processing attempt closes these methods before any handler runs. Event is the only source of runtime world changes; those changes must enter through the Event Pipeline and be applied through `WorldState.apply_event`.

#### Runtime World Mutation

Runtime world changes must follow:

```text
Event
  ↓
WorldState Update
```

No runtime system may directly modify WorldState. Events are the only record of runtime world changes, and WorldState stores the resulting state after those changes.

The current code provides the `EventProcessor.process()` path: a registered `EventHandler` returns a `WorldUpdate`, the processor passes it to `WorldState.apply_event()` inside a short-lived, content-bound process-local capability scope, and successful processing may append the Event to `EventHistory`. Caller-supplied causal links can also be recorded; causes are not inferred. Direct `apply_event()` without that scope is rejected. Initialization `load_*` methods close when SimulationRuntime starts or before EventProcessor invokes the first handler. These are application-level misuse guards, not protection against malicious code in the same Python process; EventProcessor and SystemEventFactory remain trusted application composition boundaries.

## 4.2 Entity Graph

Represents what exists, including characters, objects, and places.

## 4.3 Causal Graph

Represents why something happened.

Example:

```text
Player helped NPC
  ↓
NPC trust increased
  ↓
NPC may help player later
```

Causality is essential for long-term consistency.

## Character and Agent Model

Entity represents an existence in the world. Not every Entity has cognition, goals, or decision capability.

### Agent Model

An Agent is an Entity with autonomous behavior capability. An Agent may have:

- Cognition Layer;
- Goals;
- Decision Capability.

### Character Model

A Character is an Agent with a narrative identity. A Character may have:

- Personality;
- Memory;
- Belief;
- Emotion;
- Goals.

These terms describe identity and capability associations, not a required runtime inheritance chain or state transition: an Entity has world identity; an Agent is an Entity registered for autonomous cognition/decision; a Character is an Agent with narrative identity. Becoming unconscious, dying, or being otherwise unable to act does not remove an Agent's identity or turn it into another entity category.

Cognition does not belong to Entity as a general world record. It belongs to Agents or Characters with cognitive capability.

Agents and Characters cannot directly modify WorldState. All changes must follow:

```text
Intent
  ↓
Attempt
  ↓
Resolution
  ↓
Event
  ↓
WorldState
```

## Agent Context Layer

AgentContext is the initialized runtime state for an Agent. Its initialization relationship is:

```text
Scenario Character Template
  ↓
AgentContext
  ↓
RuntimeAgent
```

Character represents narrative identity and serves as a character template. AgentContext holds initial references and state for:

- identity;
- initial Personality;
- initial Goals;
- initial Relationships;
- initial Memories;
- initial Beliefs;
- initial Emotion state.

RuntimeAgent represents the subject instance participating in simulation. AgentContext does not execute behavior, modify WorldState, or create Events.

---

# 5. Resolution System

## Resolution Engine

### Import and Dependency Direction

Resolution is a lower-level adjudication boundary. It may validate the
`SimulationTime` value issued by the simulation clock, but it must not import
RuntimeContext, SimulationRuntime, Agent orchestration, or Decision policy as a
side effect of importing core Resolution result/engine types. Runtime issues
trusted clock values and invokes Resolution through explicit orchestration;
Resolution returns a bound result for EventFactory/EventProcessor and does not
call back into Runtime. Package `__init__` modules are public API facades and
must keep optional higher-level exports lazy when eager exports would reverse
this dependency direction. This changes import loading only; it does not
weaken trusted clock validation or the ActionProposal → Attempt → Resolution →
EventFactory → EventProcessor → WorldState authority chain.

The Resolution Engine produces a Resolution based on an Attempt, WorldState, rules, and context.

```text
Attempt
  ↓
Resolution Engine
  ↓
Resolution
```

The Resolution Engine does not:

- modify WorldState;
- generate final history;
- replace the Event System;
- directly control characters.

A Resolution describes a judgement result. The result is later converted into a world change by the Event Pipeline.

Future implementations may support:

- deterministic rules;
- probability;
- threshold judgement;
- AI-assisted interpretation.

AI cannot directly determine or modify world state. Any interpreted result remains subject to the Event Pipeline and WorldState authority rules.

`ResolutionEngine.resolve()` delegates to `_adjudicate(Attempt)`. The base implementation returns no decision, so an unconfigured engine remains unresolved and creates no Event. An installed policy returns a `ResolutionDecision`; the engine issues a `ResolutionResult` bound to a snapshot of its resolution and outcome fields. A caller-created `ResolutionResult(confirmed=True)` has no valid confirmation receipt. `EventFactory` verifies the receipt before creating an Event, and `EventProcessor` verifies the Event source and snapshot before invoking a handler or applying a WorldUpdate. The current Python seals and snapshots prevent ordinary application misuse and post-issuance mutation; they are not a security boundary against malicious code in the same process. Phase 12.5B installs only the narrow door and passage policies; unsupported causes remain unresolved.

### Attempt-bound physical effect proposals (implemented narrow slice)

The current door and known-passage policies express a supported change as an
immutable `PhysicalEffectProposal`, bound to the Attempt fingerprint, target,
clock-issued simulation tick, the exact aggregate read-source references, and
the conditions the policy verified. This is still a proposal: the Resolution
engine rejects stale/unbound proposals and does not write state. The issued
Resolution receipt binds its effect payload; EventFactory carries a bounded
provenance record into the Resolution Event; the installed Event handler checks
that binding and rechecks the current typed state and actor conditions before
EventProcessor applies the WorldUpdate. The resulting processing evidence then
binds the confirmed Observation to the Resolution Event.

The envelope is reusable, but its effect evaluator is not general-purpose: the
only installed physical state transitions remain door operation and known
passage movement. `source_refs` identify the canonical WorldState read
locations; the new `WorldStateSlotRead` records the exact addressed value,
fingerprint, and origin classification separately. A slot changed by a
successfully processed Event can expose its latest Event ID only when the
canonical EventHistory contains that intact Event and its processor-issued
processing evidence validates. Initialization is recorded as initialization,
and absent/unverifiable lineage stays unknown; this is current-slot provenance,
not full event sourcing or causal reconstruction. EventProcessor revalidates
the captured slot reads before applying a physical update. The Resolution Event
does bind the exact Attempt, tick, target, source-read labels, and effect digest,
and EventProcessor revalidates the expected state at application time. An
explicitly injected, loopback-only Ollama proposer can now read a bounded
Attempt/physical-view projection and return possible effects and open-text
participant relations. The original actor, initiator, potential direct cause,
and possible affected entities remain separate references. The suggestion is
locally bound to the exact Attempt fingerprint, actor, initiator, target, tick,
and read-source labels; it is not a `PhysicalEffectProposal` or authorization.
`SupportedPhysicalEffectTranslator` is the shared conversion boundary between
open semantic suggestions and installed legal state transitions. It accepts
unanticipated effect labels, but returns a bounded assessment or explicit
missing-contract diagnostics; it never turns free text into a WorldUpdate.
For an installed single-target door/passage transition only, Resolution may
reassess the suggested effect using the existing typed rule, create its own
`PhysicalEffectProposal`, and continue through the existing Event chain.
Those two effect labels describe verified compatibility paths, not a closed
set of effects the LLM is allowed to suggest.
Additional entities or multiple proposed changes remain representable but
unresolved because current physical state and handlers cannot prove them.
Model-listed requirements are advisory; only rule-verified conditions authorize
the effect. The model cannot confirm a collision, injury, or other unsupported
change, and no Event is created for an unresolved suggestion.

Effect-local participant relations and the global participant summary are
untrusted model claims. WorldState aggregation verifies identity only for the
current actor, target, owned tools, and bounded references explicitly present
on the Attempt; it does not disclose unrelated entity state. A successful
single-target compatibility effect may retain actor/target relation claims as
`model_proposed_unverified` metadata in the signed Resolution/Event chain.
EventProcessor validates that metadata shape and scope, but it is not an
ObservableFact and cannot establish that a proposed causal relationship
occurred. Attempt initiator attribution remains separately bound. Other direct
causes, recipients, and cross-entity effects remain unresolved until trusted
state and transition contracts can verify each link.

### Trusted Event Confirmation (Phase 12.0b foundation implemented)

For Agent actions, the authority chain is `Attempt → ResolutionEngine policy → ResolutionDecision → issued ResolutionResult → EventFactory → Resolution-sourced Event → EventProcessor → WorldState.apply_event()`. A confirmation receipt binds the concrete result snapshot; editing its outcome or other bound fields invalidates it. EventFactory rejects caller-constructed or modified results. EventProcessor independently checks intact provenance before any handler or world write.

`SystemEventFactory` is the explicit trusted-application ingress for Events that do not arise from an Attempt, including environment/system events. The subsystem that owns this factory is trusted application composition; the factory is not caller authentication. `EventScheduler` only schedules an already-issued Event and grants no provenance. A scheduled hand-built Event is rejected by EventProcessor when dispatched. `EventHistory` remains a record system, not an authentication system; inserting an Event there does not authorize it. No second EventHistory or WorldState was introduced.

This foundation does not evaluate whether an Attempt is feasible: the default ResolutionEngine still returns unresolved when no policy exists. Prose-supplied success, confirmation, outcome, and world-change claims are not consumed as trusted resolution decisions. Open-ended Attempts remain valid inputs; no fixed action enum was added.

Resolution describes the judgement result and its consequences. It does not itself change the world. Example consequence descriptions include:

```text
Gate opened; guard remembers the actor.
```

Example attempt: Persuade guard.

Possible result descriptions:

- Success: gate opened; guard remembers player.
- Partial success: temporary permission; suspicion increased.
- Failure: access denied; relationship decreased.

The visible result may use RPG-style labels. The internal result must contain concrete world changes.

---

# 6. Event System

## Event Pipeline

An Event is the only record form for runtime world changes.

```text
Intent
  ↓
Attempt
  ↓
Resolution
  ↓
Event
  ↓
WorldState Update
  ↓
CausalGraph Update
```

### Pipeline Responsibilities

- **Intent** represents a character's or player's purpose.
- **Attempt** represents a specific action try, including its method, target, and expected effect.
- **Resolution** determines the outcome of an Attempt. It does not directly modify the world; it produces an Event.
- **Event** records a fact that has already happened.
- **WorldState** stores the current state resulting from Events.
- **CausalGraph** stores causal relationships between events.

## Event Application

```text
Event
  ↓
EventProcessor
  ↓
WorldState Update
```

**EventProcessor** interprets the effect of an Event on the world and produces a state change request. **WorldState** accepts valid updates and stores the resulting state.

EventProcessor:

- does not judge outcomes;
- does not generate Events;
- does not call AI;
- does not bypass WorldState to modify its internal data.

All runtime state changes must be traceable to an Event.

The generic handler registration and `WorldUpdate` dispatch boundary are implemented. Future Event Handlers may process different changes based on Event type. Concrete event rules are not implemented at this stage.

AI cannot directly modify WorldState. AI may only propose Intent or Attempt data, or explain a result. Event is the sole source of runtime state changes.

Events are the only way reality changes.

## Runtime Architecture

This section describes the runtime lifecycle of CognitiveWorld.

### World Initialization

World initialization may come from:

- Scenario Loader;
- Save Loader;
- Initial World Builder.

```text
Scenario / Save
  ↓
Initial World State
```

Initialization creates an initial state or restores an existing state. It is not a runtime world change.

#### Scenario Layer

The Scenario Layer defines world initialization templates, including:

- world templates;
- initial world state;
- initial character templates;
- initial relationship configuration;
- configuration validation.

```text
Scenario
  ↓
Scenario Loader
  ↓
World Bootstrap
  ↓
Initial World State
```

Scenario is not runtime WorldState and does not directly modify WorldState. It only describes and creates the initial state. Scenario describes how a world begins; WorldState describes its current true state.

### Runtime Loop

The implemented Agent action cycle provides orchestration across these boundaries when supplied with components that produce a confirmed result:

```text
Observation
  ↓
CognitionContext
  ↓
AgentDecision
  ↓
ActionProposal
  ↓
Attempt
  ↓
Resolution
  ↓
Event
  ↓
EventProcessor
  ↓
WorldState
```

AgentActionLoop coordinates the AgentDecision, ActionProposal-to-Attempt conversion, and
Attempt resolution through Event creation. The resulting Event is handed to EventProcessor;
it is not applied by AgentActionLoop or SimulationRuntime.

For `DecisionContext`, `AgentDecision` now selects a bounded cognition-grounded proposal. Its legacy `CognitionState`/Mapping inputs and the uncustomized built-in `AgentActionLoop` compatibility route retain the placeholder proposal. The default `ResolutionEngine` remains unresolved without an installed world rule, so no action outcome is confirmed by default. `SimulationRuntime` can advance time, poll Event and Agent schedulers, run due Agent turns, and dispatch generated Events. It does not itself apply Events or write EventHistory.

```text
Natural Language Input
  ↓
Semantic Understanding
  ↓
Intent
  ↓
Attempt
  ↓
Resolution Engine
  ↓
Resolution
  ↓
Event
  ↓
EventProcessor
  ↓
WorldState Update
  ↓
CausalGraph Update
  ↓
Memory Update
```

Responsibilities by stage:

- **Cognition** understands the input.
- **Decision** produces Intent and Attempt.
- **Resolution** produces a judgement result.
- **Event** records a fact that has already happened.
- **WorldState** stores the current state of reality.

No module may bypass Event to modify WorldState.

### Persistence

The current persistence foundation has two distinct layers. An Event is ordinary
data until the trusted `EventProcessor` completes its normal validation and
WorldState application. When a host explicitly injects a `PersistenceTrust`
signer, successful processing also emits a versioned attestation tied to the
Event digest, processor evidence, actual WorldUpdate digest, simulation tick,
changed slot fingerprints, and preceding attestation. The attestation is
stored alongside the canonical EventHistory entry; it does not replace
EventHistory or grant an Event new authority.

`WorldState` can export a versioned, signed checkpoint from its canonical
collections and slot provenance. Restore verifies the checkpoint trust,
attested EventHistory chain, current slot fingerprints, and each Event-origin
slot's attested resulting value, then constructs an isolated WorldState and
EventHistory pair. A failed verification returns no restorable pair and does
not mutate an active WorldState. Initialization and unknown provenance remain
distinct from Event provenance. `WindowsDpapiPersistenceTrust` provides an
explicitly initialized, current-user DPAPI-protected HMAC key ring for local
Windows desktop use. It stores only protected keys under the user's LocalAppData
profile by default; signature envelopes carry format version, algorithm, key
ID and purpose. Opening a missing or corrupt ring fails closed, and signing
never initializes it implicitly. Rotation activates a new key while retaining
older keys for verification until explicit revocation. DPAPI protects at the
Windows user-profile boundary, not against malicious same-user processes or
cross-device migration. HMAC is shared-key trust, not non-repudiation.
`HmacPersistenceTrust` remains a raw-key adapter for tests and explicitly
managed hosts. No production root is initialized by default. Snapshot capture
does not itself freeze Runtime writes.

WorldState checkpoint schema v2 signs the canonical body digest together with
schema/version, simulation tick, and explicit Timeline ID. Cognitive snapshot
signatures cover the canonical serialized body, including the Agent manifest,
six store contents/owner links, source statuses, capture scope, tick, Timeline,
session, and Restore Generation. Event attestations bind Event and processing
evidence digests, update digest, changed-slot records, tick, and preceding
attestation digest. `SnapshotBundleManifest` signs exact WorldState and
cognition component byte digests, shared tick/Timeline, Agent roster digest,
and Event-chain head. Verification checks the manifest signer first, then
validates each component and its cross-references. The manifest prevents
cross-file mixing; it does not provide Timeline isolation or active Runtime
restore.

This is not full runtime persistence. Long-term persistence is expected to
include:

- WorldState;
- Event History;
- Memory;
- Causal Records.

Persisted data must be sufficient to restore world consistency. Runtime
quiescence, timeline identity/forking, cognitive stores, stale-task fencing,
crash recovery, automatic/manual save policies, and dependency-safe data
reclamation remain future work. Unsigned legacy EventHistory is not silently
upgraded or restored as trusted.

### Scheduled work responsibility (approved contract; no scheduling implementation change)

A host-submitted `ScheduledEvent` contains an execution time and a constructed Event. Scheduling or enqueueing it is not formal commitment to EventHistory. The current architecture guarantees neither eventual execution of every item, automatic retry after budget exhaustion, nor survival across checkpoint restore. Queue membership must not be the sole guarantee that a necessary authoritative causal consequence will occur. This establishes no universal retry-or-discard policy and does not authorize arbitrary discard: each producer remains subject to its applicable approved contract; undefined producer responsibilities remain unresolved.

A periodic Agent scheduling entry is an opportunity to decide under the applicable execution context, not a frozen action, ActionProposal or Attempt. A later `AutonomousWorldRunner` round creates a new opportunity rather than restoring an earlier one. Budget exhaustion carries no guarantee that every Agent receives an opportunity in every round, no automatic retry or fairness guarantee, and no new priority policy. A skipped opportunity must not be compensated by replaying an earlier action.

`ScenarioSeedScheduler` records scheduling/deduplication state when it arranges a content-triggered wakeup. That state proves neither that Agent decision processing started nor that it completed. The current mechanism does not guarantee automatic compensation for a skipped wakeup. Reliable wakeup delivery would require a separately approved contract; this clarification introduces no compensation protocol, deduplication-key reopening or persistent pending-work mechanism.

Committed-Event delivery retries remain separate from ScheduledEvent handling and Agent rescheduling. Their existing narrow checks for original request identity, committed Event evidence, current recipient/session authorization and other applicable requirements remain in force. Retrying delivery must not replay the committed world action. Existing arrival delivery may separately complete authorized local mechanism-observation Events; that does not repeat the original movement or broaden observation permissions.

Budget exhaustion is not cancellation; cancellation is not invalidation. Truncating or terminating an opportunity is not safe deferral, which requires the applicable validity and context guarantees. Approximate computation is not permission to omit required authoritative processing. Confirmed Events, hard constraints and necessary causal consequences remain protected, and scheduling budgets cannot silently bypass that processing. Conversely, neither the ScheduledEvent type nor queue membership establishes that an item represents a mandatory consequence. No generalized task lifecycle, state machine, API or schema is defined here.

The current SaveManager/RuntimeSnapshot contracts provide no general persistence of pending Runtime schedules. Reconstructing a new opportunity is distinct from restoring the identity and responsibility of an existing pending item. A specific recovery guarantee requires an explicitly approved contract; no pending-work journal, recovery queue or reconstruction protocol is added. See [existing recovery limits](DATA_CONTRACTS.md) and the [current scheduling limitations](REPOSITORY_STATUS.md#scheduled-work-responsibility-status-2026-10-25).

### Runtime write fencing (narrow in-process foundation)

S1 separates descriptive `PlayerSessionBinding` from one-shot, target-Runtime
construction admission. The trusted Desktop new-world/cold-restore composition
validates the player role and creates fresh identity/admission; Runtime alone
consumes it and owns Session validity/Suspended state. A supplied binding cannot
automatically activate a Runtime. Initialization failure burns admission; copying
Context/binding or replacing a Fence does not transfer qualification. Restore
publication still uses the existing staged Fence and Coordinator protocol; failed
restore preserves the original Runtime authority. Detailed admission and failure
rules are in DATA_CONTRACTS.md. This is S1 foundation, not completed S2/S3/S4
consumer or close/leave integration, and introduces no global Session authority.

`SimulationRuntime` owns one `RuntimeWriteFence` for its process-local session.
Each step captures a session/generation permit distinct from simulation tick
and any future timeline identity. Provider work inherits that permit through
Python task context; newly constructed ActionProposal, Event and cognitive
update proposals retain their originating permit. AgentActionLoop rejects an
old ActionProposal before creating an Attempt; EventProcessor,
CognitiveUpdateApplier and EmotionUpdateApplier validate the permit at their
final write boundaries.
The shared lock spans validation and commit, so a generation advance either
waits for an already-linearized commit or invalidates the operation before
write. Freezing blocks new steps and commits; unfreezing permits fresh work
without reviving old permits.

This covers the Runtime EventProcessor path; the final Belief/Goal/SelfModel
Store update boundaries; the Emotion container commit boundary; and Memory
proposal/request/persistence commits when the canonical MemoryStore has been
bound by AgentTurn or MemoryPersistence. Player dialogue also captures the
EventProcessor's fence before L1/provider work, so persuasion writes retain the
starting permit. Personality has no governed runtime evolution path; after
Runtime binding, its legacy `update` method rejects rather than opening one.
Initialization before binding remains supported.

Private-field mutation, unbound standalone Memory persistence, trusted
initialization APIs used outside an operation, custom callbacks/providers that
discard task context, and cross-process work remain outside this guarantee.
`freeze_writes()` is not a complete Context Freeze or restore transaction and
does not cancel model requests.

---

## Runtime Layer

The Runtime Layer coordinates simulation time and lifecycle, schedules existing Events, and calls the EventProcessor. It is a scheduling layer and does not own world or cognition rules.

### Shared Observation Facts (General Design; Narrow 12.0c-4 Slice Implemented)

Agent Observation and player Presentation share a lower-level observable-fact evaluation boundary while keeping separate identity, permissions, and output contracts. Evaluation may use trusted event facts, necessary world state for the event time, resolved observer identity, location/environment conditions, and applicable sensory/visibility rules. Missing required inputs mean deny/no observation.

An Event cannot grant itself presentation permission through metadata. Full Event metadata must not be copied into Observation or Presentation. Objective world facts, facts available to a particular observer, and facts allowed to a player are separate. NPC private cognition remains outside Presentation access.

WorldState owns locations and environment values; `Entity.sensory_capabilities` is an optional typed world-state field, where `None` means unknown. Event has generic changes and open metadata, neither of which grants visibility. Phase 12.0c-4 supports only the explicit `room_light_changed` system-event handler and the positive `room_light_on=True` perception rule. Unknown location, sensory capability, or simulation clock means no Observation. Hearing, occlusion, geometry, and arbitrary environmental visibility are not implemented. Do not substitute Event metadata, participant membership, current/default locations, or assumed senses. `ObservationGenerator.generate()` remains a fail-closed compatibility API; the controlled production path consumes EventProcessor evidence through its authorized issuance method. Phase 12.0d adds a player Presentation path only for this already-authorized narrow Observation slice; it does not expand Agent perception rules.

## Presentation Safety Foundation (Phase 12.0)

### Trusted Player Presentation and Chat Output (Phase 12.0d, narrow slice)

```text
RuntimeContext host-bound PlayerSessionBinding
  → PerspectiveResolver + AgentRegistry/Character binding
  → EventHistory Event + EventProcessingEvidence
  → existing authorized Observation for the resolved Agent
  → restricted visible input
  → deterministic MinimalComposer
  → PresentationValidator-issued ValidatedMessageBatch
  → ChatOutputGateway
  → InMemoryChatOutputGateway (current adapter)
```

`RuntimeContext.player_session` is optional and defaults to absent; no session is synthesized. The host must supply a `PlayerSessionBinding` from its trusted session setup. Roleplay resolves the bound registered `RuntimeAgent` and requires its Character ID. Observer mode uses only its host-bound registered view Agent and grants no action-control capability. Director mode is denied because no director visibility policy exists. The resolver accepts no recipient, observer, mode, audience, or scope arguments from the presentation caller; current visible scope is a policy-derived environment scope. This is an application contract, not network authentication or a same-process security boundary.

The filter ignores `Event.metadata`, including legacy `presentation_facts`. It requires an intact trusted Event and its EventProcessor evidence, then reads only an unchanged Observation from the existing ObservationStore whose observer and source Event match, whose ObservableFact is included in that evidence, and whose authorization still passes the shared `VisibilityPolicy`. The Observation is the existing per-Agent authorization result; Presentation does not read cognition or memory. Unknown/missing session, event evidence, Observation, or view-agent binding denies output. This historical Phase 12.0d slice began with room-light-on; later trusted door and passage facts are documented in their respective phases.

`VisibleInput` contains closed typed fact data and source IDs, not backend objects or arbitrary text. `MinimalComposer` renders only explicitly supported typed facts. Door open/closed/locked and passage presence use generic nouns when no verified display-name contract exists; internal subject IDs, location IDs, predicates and raw values never become fallback prose. Unknown facts fail closed. It cannot invent dialogue, inner thoughts, outcomes, or other facts. `PresentationValidator` rechecks the source Observation and exact deterministic text, binds recipient/session/view/source snapshots, and issues `ValidatedMessageBatch`; a `PlayerVisibleMessage` alone is not accepted by the gateway. The private Python receipts address ordinary misuse only and do not resist malicious same-process code.

`ChatOutputGateway` is the sole approved player-chat send interface. `InMemoryChatOutputGateway` is the current callable Core adapter and stores validated batches. The former CWUI live adapter remains in the untouched source backup. After M0.5, the `anchor_desktop` host consumes this adapter through narrow display entries for a fresh world session; this is an in-process projection, not durable delivery. The Core adapter rejects raw strings, Events, Observations, manually built messages/batches, session mismatches, and post-validation mutation. It records only a non-sensitive error code. Presentation does not modify WorldState, EventHistory, ObservationStore, or cognition stores.

Player chat must never receive backend cognition, private memory, EmotionState or parameters, probabilities, decision analysis/traces, Prompts, debug output, or internal state objects. A Python in-process seal or type check is an application misuse guard, not protection from malicious code in the same process. Stronger adversarial isolation would require a separate security boundary and is long-term planning, not a current capability.

Within Core, `InMemoryChatOutputGateway` is the callable adapter. The desktop launcher is no longer Demo-backed; its host starts either validated local world definition and projects observed initial Events and later committed action facts as typed display entries. Clarification and narrative entries retain distinct channels. The desktop back action closes the original session before returning to world selection; Qt polls a request-scoped, allowlisted task snapshot on the UI thread without waiting for the worker and discards the old page on world switch. A completed task with pending non-Event delivery terminates its temporary progress display. Local player input echo is marked as player speech, never a confirmed Event. Signed cold resume has a separate verified first-publication path. This in-process display connection does not provide general NPC dialogue, director policy, durable delivery, or full observer simulation. Narrow LLM-backed input understanding, clarification, and no-result narrative generation are documented in the later D3.3.1 section. The narrow visibility path is not a general player-visibility system. Event metadata, caller scopes, private cognition, EmotionState, thresholds, probabilities, scores, prompts, decision trajectory, and debug data are excluded from player-chat inputs.

### Framework-neutral Core and asynchronous host boundary (approved constraint; implementation partial)

#### First player-input async slice (implemented narrowly; in-process)

The synchronous player chain remains input classification → target/Safety authorization → ActionPipeline → Resolution/EventFactory → EventProcessor → authorized Presentation → Gateway. `PlayerInputTaskCoordinator` is a framework-neutral host boundary around `PlayerActionService.submit_input`; it does not create a Runtime, Store, alternate Resolution path, or UI adapter. Hosts that use the coordinator receive an opaque handle at admission and can observe an allowlisted `PlayerInputTaskSnapshot` through a `concurrent.futures.Future`. Callbacks run on the worker thread and client adapters must marshal them to their own UI thread. The original synchronous service entry point remains available and still blocks its caller.

The coordinator uses one `ThreadPoolExecutor` worker per coordinator. Admission is serialized and captures the request fingerprint, player session/actor, RuntimeWriteFence session and restore generation, and the original write permit. It explicitly copies the permit's `ContextVar` context into the worker. The potentially expensive authorized-target projection is computed by the worker at task start inside the original permit's snapshot scope, then passed to interpretation; current target/Safety/Resolution checks still run before action. Identical request IDs and content join the same in-process task; changed content conflicts. The single worker gives that coordinator a defined admission-order execution sequence but can suffer head-of-line delay when a provider cannot be interrupted. A submission acknowledgement means accepted for processing, not action success. Authority objects, target snapshots and provider inputs are not fields in the client status projection.

Blocking input interpretation and fallback work run on the worker, outside the Runtime commit lock. `PlayerActionService` uses the admission-time target allowlist, checks the task binding after provider work, and still applies current target/Safety/Resolution validation. EventProcessor receives the original propagated permit; no fresh permit is minted for a returning result. RuntimeWriteFence can revoke that individual permit until its `commit_scope` begins. Cancellation, timeout, shutdown, generation advance and commit therefore serialize at the fence: if revocation wins, late work cannot commit; once `commit_scope` begins, cancellation returns false and the already-authorized commit is allowed to finish. Provider computation itself is advisory and may continue after cancellation or timeout.

Execution state and Presentation delivery state are tracked independently. Execution states include accepted, running, completed, cancelled, expired, stale and failed; delivery states include pending, delivered, retryable and stale. They are application statuses, not world Events. If EventHistory reports a request Event as COMPLETE after Presentation throws, execution is completed and delivery is retryable. `retry_presentation` re-reads that request's canonical Event, requires COMPLETE processing, and re-enters current Presentation authorization, Safety/visibility checks and Gateway deduplication; it does not reinterpret input, rerun Resolution or dispatch the Event. The retry runs under the original permit's Runtime snapshot scope: if it acquires the scope first, delivery completes before restore can advance the generation; if restore wins, the retry is stale. A queued retry cancelled by coordinator close resolves its Future and remains pending for higher-level recovery. Recovery is same-service and in-process; replacement Runtime/application-service recovery is not implemented. Cancellation and shutdown do not roll back a committed Event; uncertain partial application retains the existing recovery-required protocol. Client status exposes only bounded outcome/recovery codes, never exceptions or domain objects.

The coordinator itself provides no durable outbox, restart recovery of tasks, client acknowledgement protocol, cross-process task cancellation, or arbitrary subscriber stream. The later `anchor_desktop` host integrates it through a separate thin adapter. EventHistory remains the fact authority, not a task or subscription ledger. Replaying every Event to a client is not safe: current recipient authorization, branch identity, retention and cursor semantics must be defined first. Durable delivery would require a separate reviewed publication/transaction contract; do not claim atomic outbox-plus-world writes from today's in-memory EventProcessor.

The narrow slice has deterministic tests for duplicate admission, serialized requests, admission-time target authorization, cancellation/timeout/shutdown before commit, generation changes while inference is pending, old-task isolation from a running replacement Runtime, cancellation after the commit boundary, post-commit Presentation retry without re-execution, retry ordering against Runtime generation advance, and resolving a queued retry when the coordinator closes. The snapshot scope may hold Runtime freeze while synchronous Presentation/Gateway work completes; adapters must keep that work bounded and avoid waiting synchronously on a thread that is itself trying to freeze the Runtime. It does not establish cancellation of in-flight provider computation, process-crash recovery, reconnect across Runtime generations, or a universal UI DTO boundary. Preserve existing world/cognition authority tests. Cross-process durability, arbitrary subscribers, physical work scheduling and general multi-agent concurrency remain outside this slice.

#### Established boundary requirements

The CW Core and domain packages must remain independent of PySide6, Qt, Web frameworks, and UI controls. A client integration depends on typed application interfaces and consumer-specific projections; Core must not import a client toolkit or call UI code. M0.5 places the desktop client in a separate `anchor_desktop` package within this repository; the package boundary and read-only authorized projection contract remain in force.

LLM inference, memory retrieval, and physical computation that may exceed a short deterministic interaction budget must not run synchronously on a UI main thread. The application/host boundary must provide an asynchronous submission and result-notification contract. The host may choose an event loop, thread, process, or another mechanism according to the runtime; this architecture does not prescribe one. UI toolkit Signals, Web callbacks, and similar mechanisms belong in client adapters, not Core.

An asynchronous operation is not a write capability. Task inputs and results must bind to the initiating request and the Runtime session/restore generation when they can affect a Runtime. Cancellation, timeout, duplicate submission, provider failure, shutdown, and stale completion after restore must have explicit outcomes. A stale result cannot continue into an action, cognitive write, or Event commit; any accepted state change re-enters the existing RuntimeWriteFence, authorization, Resolution, and EventProcessor boundaries. This contract does not claim that such a general task manager currently exists.

Progress may be coalesced or rate-limited. Confirmed Event delivery and UI projection refresh are separate concerns: a slow or disconnected subscriber cannot roll back a committed Event, and a committed Event cannot be silently lost from the authoritative history. Adapters must be able to reconcile from an authorized current projection or an ordered Event cursor after reconnect. Presentation failure is a delivery failure, not a world-state result.

Client DTOs are explicit, immutable, consumer-specific allowlisted projections, never a serialization of full Event, Observation, EventHistory, WorldState, RuntimeContext, or internal cognition objects. Each projection is authorized before construction and exposes only fields necessary for that recipient. Confirmed fact projections, owner-authorized Observation projections, clarification requests, Narrative Fallback asides, generation progress, and error/recovery notifications remain distinct types and channels. Internal provenance, signatures, cognition analysis, hidden metadata, and mutable domain references are excluded unless a separately reviewed contract explicitly authorizes a safe projection. Current Presentation message contracts are narrow examples; a universal client DTO and task-result protocol remain unimplemented.

### Components

- **SimulationClock** manages simulation time.
- **RuntimeContext** holds references to runtime dependencies.
- **EventScheduler** manages the scheduled execution times of future Events.
- **AgentScheduler** manages when registered Agents are due to take a turn.
- **AgentActionLoop** coordinates one Agent turn through Event creation.
- **SimulationRuntime** controls the `step()` and `run()` lifecycle.
- **RuntimeSnapshot** captures Runtime-owned state only.

The Runtime Layer does not:

- create Events;
- interpret Events;
- modify WorldState directly;
- make AI decisions;
- update Cognition;
- generate Memory.

SimulationRuntime supports clock progression, EventScheduler dispatch, AgentScheduler turn
triggers, AgentActionLoop execution, and EventProcessor dispatch. Runtime does not directly
modify WorldState or write EventHistory. EventProcessor remains responsible for applying
Events through WorldState and recording successfully processed Events in EventHistory.

### Future Runtime Architecture

The Runtime may later be separated into specialized runtime components:

```text
Runtime
├── Simulation Runtime
├── Cognitive Runtime
├── Narrative Runtime
└── World Runtime
```

The current implementation provides SimulationRuntime. Cognitive Runtime, Narrative Runtime, and World Runtime are future extensions only.

### Phase 12.6 Autonomous Multi-Agent Runtime

`AutonomousWorldRunner` is a bounded orchestration wrapper over the existing
`SimulationRuntime`, not a second Runtime or state authority. Each requested
round schedules every registered Agent once, in stable Agent ID order, and
delegates to the production AgentTurn, owner-scoped cognition snapshot,
AgentDecision, ActionPipeline, Resolution, EventFactory, and EventProcessor
chain. A confirmed Agent Event is processed and authorized Observations are
distributed before the next Agent turn, so a later Agent can react only
through its own Observation and cognition path. Per-Agent exceptions are
recorded; a recovery-required EventProcessor state stops the remaining work.
Round, Agent, and Event budgets are bounded. Stable ordering determines
scheduling only; it does not select an action.

The deterministic autonomy baseline derives a small set of installed-domain
affordances from the current Agent's trusted Percepts (currently a known
closed door and a known passage), then relates those affordances to that
Agent's active Goals. Candidate scores and factors are retained in a
developer-only report to explain Proposal selection. No Runner or demo branch
chooses an action based on Agent ID, list index, or round number. Resolution
rechecks current authoritative state and remains the only result authority.
This is a narrow production loop, not general autonomous behavior:
deterministic goal matching is limited, and causal outcomes are implemented
only for doors and known passage traversal. Unsupported methods remain
unresolved. The Runner currently submits one Proposal/Attempt per Agent turn;
the separate `StepwisePlanExecutor` remains caller-driven rather than
automatically scheduled here.

#### Cognitive Runtime

Cognitive Runtime manages cognitive processes. Its inputs are Observation and Cognition State. It processes:

- Perception;
- Memory Retrieval;
- Belief Evaluation;
- Goal Evaluation;
- Emotion Influence.

It produces Action Proposals and Cognitive Update Proposals. Cognitive Runtime does not modify WorldState, create Events, or execute Actions.

Any proposed reality change must follow:

```text
Action Proposal
  ↓
Attempt
  ↓
Resolution
  ↓
Event
  ↓
WorldState
```

---

# 7. Event Tree System

Event Tree manages future possibilities. It is NOT a fixed story tree.

Not:

```text
A → B → C
```

Instead:

```text
Current State
  ↓
Potential Events
  ↓
Conditions
  ↓
Expansion
```

## Lazy Expansion

The system does not generate all possibilities. Expansion happens only when relevant, nearby, important, or required by player interaction. This Event Tree exploration direction is distinct from [hybrid world-structure expansion](#hybrid-lazy-world-expansion-selected-direction-acceptance-boundary-unresolved); node pruning/deletion does not erase committed Events or accepted world structure.

Event nodes support:

- importance;
- relevance;
- decay;
- deletion;
- expansion.

---

# 8. Narrative Pressure Layer

**Design umbrella with narrow implemented foundations.** This section describes proposed discovery responsibilities; it is not a claim that separate general Conflict, Opportunity or NarrativePressure engines are installed. The concrete current module is `ConflictOpportunityScheduler`, connected to owner-local AgentDecision and a narrow Runtime-issued Goal-resource comparison. Its actual source checks, lifecycle and limits are specified in the production-slice section below. Optional content expansion uses a separate injected host need policy and the existing validated installer.

The Narrative Layer direction covers:

- conflict possibilities;
- opportunities;
- Event Tree expansion;
- narrative pressure.

The Narrative Layer offers possibilities but does not determine character behavior. In the Why/Where architecture above, discovery suggests why an issue may matter; independent information governance checks what may be known, and CPU allocation decides whether/when to investigate. LOD and Resolution remain separate. There is no default global story goal or implemented narrative-pressure scalar. The conceptual relationship is:

- **Narrative Layer** provides possibilities.
- **Cognition Layer** chooses based on its own state.
- **Decision Layer** forms Intent and Attempt.
- **World Core** validates and records facts.

```text
Narrative Possibility
  ↓
Cognition Choice
  ↓
Attempt
  ↓
Resolution
  ↓
Event
  ↓
WorldState
```

The Narrative Layer must not force character behavior, directly create Events, or modify WorldState.

## Conflict System

The future responsibility is to discover potential relationship/goal/information conflicts with explicit sources and uncertainty. Current production coverage is limited to configured owner Goal tension and structured exclusive-resource-demand comparison; no general relationship, scarcity or information-conflict detector exists. A potential finding is not an enacted conflict or proof that an NPC knows another actor's intentions.

## Opportunity System

The future responsibility is to discover possible cooperation, relationship development and goal advancement. Current production coverage is an existing candidate/Goal whose target and evidence match an observed affordance. General cooperation/relationship-opportunity discovery is not installed. An opportunity is neither guaranteed success nor a requirement to cooperate.

These responsibilities yield non-authoritative candidate findings. Each NPC still selects independently through its existing decision path; only the ordinary applicable content/Resolution/EventProcessor boundaries can enact consequences. A missing rule/evidence path stays unmodeled or unresolved and may warrant bounded inquiry, not an invented failure fact or forced plot branch.

---

# 9. Memory Architecture

Memory has two major layers.

## Short-term Memory

Format: natural language.

Purpose:

- current conversation;
- emotional context;
- recent experience.

## Long-term Memory

Format: JSON / Graph.

Stores:

- confirmed events;
- facts;
- relationships;
- causal links.

Important causal information must not disappear.

## Memory Source Chain

Memory preserves source references and confidence along with its content:

- `content`;
- `source_refs`;
- `confidence`.

Memory formation adapters can use different inputs and converge on the same proposal contract:

```text
Event → MemoryFormer → MemoryProposal
Event → EventMemoryProposalFactory → MemoryProposal
Event → Observation → ObservationMemoryFormer → MemoryProposal
Event → ShortTermMemoryFormation → ShortTermMemory
```

These are not one mandatory linear pipeline. Long-term persistence follows the authorized MemoryDecision and MemoryWriteRequest flow described below. Memory must retain source traceability. Interpretation is not a Memory field; explanations and inferences belong to Belief Formation.

## Memory Consolidation

```text
Experience
  ↓
Short-term Memory
  ↓
Importance Evaluation
  ↓
Compression
  ↓
Long-term Memory
```

Importance evaluation, compression, consolidation policy, and forgetting are future strategies; they are not implemented automatically.

### Implemented Memory Boundaries

`MemoryProposal` is the single candidate data model. `MemoryCandidate` and `CognitiveEvolutionResult.memory_candidates` are compatibility aliases/views over that model, not separate candidate types.

Proposal formation has multiple input adapters, all producing the same `MemoryProposal`:

- `EventMemoryProposalFactory` copies Event/context data into a proposal; it does not verify EventHistory itself.
- `MemoryFormer` requires an equal Event record in EventHistory before creating an event-backed proposal.
- `ObservationMemoryFormer` creates an observation-backed proposal and preserves its source Event reference; EventHistory validation occurs at persistence.
- `ShortTermMemoryFormation` creates short-term experience from an EventHistory-confirmed Event. It does not itself create or store a long-term MemoryProposal.

The protected write path is:

```text
MemoryProposal
  ↓
MemoryDecisionAuthority-issued MemoryDecision
  ↓
MemoryWriteFactory-issued MemoryWriteRequest
  ↓
MemoryPersistence (snapshot and EventHistory validation)
  ↓
MemoryStore
```

The legacy `MemoryDecisionAuthority.issue(accepted=...)` API remains for Memory/v1 compatibility and seals a caller-supplied result; it is not formal policy authorization. The D3 path uses an explicitly assembled `MemoryDecisionEngine` with a host policy, Authority, timeline-bound EventHistory and RuntimeWriteFence. It builds a bounded canonical input, checks the typed policy output and seals an invocation-bound accepted result. Factory emits a Memory/v2 request only for that path. Persistence rechecks the original permit, source, timeline and request inside the fence; the Store rejects direct v2 commits without the persistence capability and refuses conflicting immutable revision identities.

For formal Memory/v2 writes, `SimulationRuntime` binds its canonical `EventHistory`, persistence codec and trust verifier to its `RuntimeWriteFence` during assembly. In the final `MemoryPersistence` commit scope, the fence requires the supplied history to be that same object and verifies its complete persisted signature lineage; Persistence then requires the source Event in the verified result before Store commit. A separate history with the same Timeline ID and trust root has no authority in this Runtime, even when its own signatures verify. `MemoryRevisionLineage.verify_event_history()` checks Timeline and fork structure; it does not replace canonical identity or complete signature verification. Isolated branch reconstruction assembles a new Runtime with its own child history and fence before RestoreCoordinator publishes it. These are supported in-process authority checks, not isolation from arbitrary hostile same-process code.

`EventMemoryProposalFactory` is the canonical Event-to-Proposal name. The cognition-layer `MemoryDecisionEngine` is the canonical Proposal-to-Decision interface; it has no default policy and fails closed until the host explicitly installs one. Its old `MemoryConsolidator` name remains an alias. The memory package's old `MemoryConsolidator` name aliases `EventMemoryProposalFactory`; these two compatibility aliases have different historical meanings. Policy evaluation remains host-defined, not autonomous NPC consolidation.

The `MemoryConsolidationPipeline` and `ImportanceEvaluator` are interface scaffolding: the evaluator is unimplemented and the pipeline's placeholder Decision is non-accepted. It does not authorize persistence or bypass `MemoryDecisionAuthority`.

### Remaining Cognition Governance

Belief and Goal updates have a Proposal → Validation → Apply path. SelfModel additionally has an opt-in, owner-scoped tentative-evolution path through AgentTurn; Personality evolution remains unimplemented. WorldState initialization `load_*` closes when SimulationRuntime starts or before EventProcessor invokes its first handler; runtime `apply_event()` requires the processor's short-lived capability scope.

---

# 10. Simulation Strategy

The world uses layered simulation.

## Local Simulation

High detail. Player-related area.

## Regional Simulation

Medium detail. Nearby areas and important entities.

## Global Simulation

Low detail. Only maintains large trends.

The world is expanded according to relevance.

## Simulation LOD

CognitiveWorld uses layered simulation to control the scale of large worlds. Spatial simulation scale is a scheduling concern; it is not itself a physical, perceptual, or cognitive precision setting. LOD changes computation, not the truth of the world.

### Local Simulation

High-precision simulation for:

- areas near the player;
- important characters;
- current events.

Local simulation preserves complete state, relationships, and behavior.

### Regional Simulation

Medium-precision simulation for:

- nearby regions;
- secondary characters;
- potential events.

Regional simulation preserves summarized state and key trends.

### Global Simulation

Low-precision simulation for distant parts of the world and large-scale trends. It preserves macro-level state.

Regional/global simulation may summarize or defer work only when no confirmed event, hard constraint, or required causal consequence is lost. It may not replace an unresolved physical result with a guessed outcome.

### Hybrid Physical Engine and Independent LOD Axes (Approved Design, Not Implemented)

The planned physical layer is a hybrid, world-configured causal evaluator, not a general-purpose simulator of all real-world physics. It combines (1) discrete typed rules for domain transitions and event-driven changes, (2) bounded simplified continuous approximations where motion or interaction requires them, and (3) higher-precision deterministic checks for contact, constraints, safety-critical thresholds, or outcomes whose uncertainty could change a consequential Event. Structure, material, shape, mass-like resistance, friction, elasticity, strength, and environmental conditions are typed inputs to a receiver-side response contract; world/scenario configuration supplies their values and supported models. These are parameters to a domain rule, not permission for an LLM to invent a state transition.

The longer-term composable-mechanism direction evaluates combinations of installed, typed state, properties, capabilities, preconditions, spatial relationships and permitted transitions rather than enumerating every natural-language command. Opening a door and traversing its passage remain different mechanisms and Events: a description of an open door cannot establish an installed destination. The current door/passage rules are narrow concrete mechanisms; general composition, arbitrary force or rigid-body simulation, and automatic discovery of new executable rules are not implemented. Candidate effects still need evidence, Resolution and formal Event processing.

The three LOD axes are independently scheduled:

- **Cognitive LOD** budgets an Agent's reasoning depth, candidate count, review work, and model/CPU calls. It reads only that Agent's authorized DecisionContext and cannot change a physical result.
- **Perceptual LOD** budgets which owner-authorized observations are produced and their spatial/detail resolution (for example range, coarse shape, material cues, movement trend, and local relations). It may reduce information delivered to an Agent but cannot change the canonical world or grant global-state access.
- **Physical-computation LOD** selects solver/model, step size, collision broad/narrow phase, frequency, and numeric tolerance. It operates on canonical world inputs and returns a bounded assessment, uncertainty, and any upgrade request; it cannot write WorldState.

A shared budget coordinator may account for total tick/time/compute limits and pass explicit per-axis budgets, but each axis retains its own policy, result, and upgrade reasons. Distance can inform perception and physical scheduling but is never the sole precision selector: proximity to collision, velocity, energy, constraint sensitivity, hazard, confidence interval, and consequence severity also matter. A high-impact or hard-constraint case requests an upgrade before adjudication. If the budget cannot satisfy it, the outcome is unresolved/deferred; lower precision cannot silently choose the favorable or less costly outcome. Confirmed Events and their required consequences are never dropped by an LOD downgrade.

Within an applicable geometric domain, canonical entity positions and orientations live in its authoritative coordinate frame (initially a configured Cartesian 3D frame); this does not require all potential world topology to share one global Euclidean embedding. A subject-centered local frame is a derived query projection: relative displacement is computed from canonical positions, and a polar/spherical form `(r, azimuth, elevation)` may be used for radial scheduling and presentation-facing spatial relations. A deterministic frame transform records origin, axes, handedness, units, and version. Changing the observing subject changes the projection origin and orientation; it never moves an entity. Multiple Agents may hold different local projections of the same world snapshot and tick. Simulation and collision use canonical coordinates or explicitly transformed values, never a cached projection whose origin can drift. Unknown/stale position stays unknown rather than being inferred from prose.

For a horizontal slice of one canonical snapshot, subject and target positions `p_a=(x_a,y_a)` and `p_e=(x_e,y_e)`, and subject heading `phi_a`, the derived planar projection is `r=||p_e-p_a||` and `theta=wrap(atan2(y_e-y_a,x_e-x_a)-phi_a)`, with a declared normalization such as `[-pi,pi)`. Recompute it when the action subject changes; neither `r` nor `theta` is a second authoritative position. Height/elevation and full 3D constraints need their own applicable representation; planar distance alone cannot decide reachability or contact. Visual field of view is one perception condition, not a substitute for hearing, Memory or observation authorization. These equations specify an architectural projection, not a current transform API.

A future adaptive scheduler can use this projection in a conceptual request `L(a,e)=F(r,theta,importance,causal_coupling,...)`, together with uncertainty, available evidence, task requirements and budget. This is not a calibrated formula, fixed threshold or fourth authority: it requests independent cognitive, perceptual and physical precision and, if separately designed, bounded social/Memory/Event Tree work. A distant or unseen entity may deserve high precision because of its causal impact; a nearby entity receives no automatic information grant. The scheduler cannot mutate WorldState, confirm a Resolution or erase established identity and history.

Discrete event rules remain the authority for doors, passage movement, and other explicitly supported transitions. Simplified continuous models may estimate trajectories or contact candidates only inside declared validity bounds. Broad-phase collision may conservatively identify possible pairs; narrow-phase deterministic checks decide contact when contact changes a consequential result. Occlusion belongs to perception unless a typed physical rule makes it causally relevant. Force-like inputs require typed magnitude, direction/frame, application point or region, duration/impulse, and units; the receiver's supported structure/material/constraint contract determines response. Unsupported propagation, fracture, injury, multi-body chains, fluid/thermal effects, or ambiguous constraints remain unresolved until their rules and typed state slots are installed.

When low- and high-precision evaluations disagree, the low-precision result is advisory and cannot commit. The coordinator upgrades and reruns against the same immutable input snapshot/tick. If results still disagree, violate an invariant, or exceed the available budget, Resolution returns an explicit unresolved/insufficient-evidence outcome. Hard constraints and authorization checks are independent of LOD and are revalidated at the EventProcessor boundary. A physical assessment becomes a typed Resolution proposal bound to its Attempt, tick, canonical state-slot reads, model/version, and uncertainty; only an issued Resolution result may create an Event, and only EventProcessor may apply its WorldUpdate.

The current implementation does **not** provide canonical 3D position/orientation primitives, a general coordinate transform service, material/structure response models, generic collision/occlusion, continuous integration, three-axis LOD scheduling, an upgrade coordinator, or multi-body physical resolution. Current production adjudication remains the narrow door and known-passage slice described above. The approved implementation route is: (1) typed canonical 3D position/units plus pure coordinate transforms and round-trip/multi-observer tests; (2) deterministic spatial query and conservative collision candidate detection without writes; (3) one configured, bounded receiver-response model and collision Resolution proposal through EventProcessor; (4) independent per-axis budget contracts and deterministic upgrade/degrade rules; (5) optional simplified motion, only after replay determinism, state provenance, and save/restore contracts are established. Each phase must retain unresolved fallback outside supported model bounds.

---

### Visual and auditory LOD mathematics (candidate models; uncalibrated)

**Status:** the three independent LOD axes and authorization boundaries above remain approved principles. The equations below are candidate mathematical models and validation hypotheses, not calibrated probabilities, implemented propagation services, approved production classifiers, or frozen APIs/schemas. The broader meaning of simulation fidelity remains a maintainer terminology decision. Current visibility uses narrow event/location/sensory checks, not a general FOV/occlusion engine; no general acoustic propagation engine is installed. Observer sampling and historical payload preservation retain the existing [observation contract](DATA_CONTRACTS.md#18-phase-120c-shared-observable-facts-and-agent-perception-partial-120c-4-narrow-slice-implemented).

#### Visual eligibility and quality

Use one valid snapshot and coordinate frame: observer and target positions \(p_o,p_t\) in metres, \(r=\|p_t-p_o\|>0\), unit forward vector \(f\), and half-FOV angle \(\phi\in(0,\pi]\) in radians:

\[
\theta=\arccos\left(\operatorname{clip}\left[f\cdot\frac{p_t-p_o}{r},-1,1\right]\right),
\qquad G_{\mathrm{FOV}}=\mathbf1[\theta\leq\phi].
\]

This is point-target geometric eligibility only. Extended targets require a target/frustum intersection rule. At zero distance direction is undefined: use an applicable near-field rule or return unsupported, never divide by zero. Geometry grants neither recognition nor disclosure authority.

Let \(v\in[0,1]\) be the visible projected-area fraction. Missing reliable occlusion inputs mean unknown, not \(v=1\). For a planar target of transverse width \(s\), facing the observer, with \(s\ge0\) and \(r>0\) in the same length unit, its angular width in radians is

\[
\alpha=2\arctan\frac{s}{2r}.
\]

This geometry is not universal for arbitrary shapes. A candidate task-specific quality proxy is

\[
Q_k=G_{\mathrm{FOV}}\,v\,
\frac{\alpha^{n_k}}{\alpha^{n_k}+a_k^{n_k}}\,h_k(C,L).
\]

Here \(k\) distinguishes detection, shape recognition and detail recognition; \(a_k>0\) is an angular scale in radians, \(n_k>0\) is dimensionless, \(C\) is explicitly defined dimensionless contrast, \(L\) is luminance in cd/m², and \(h_k\in[0,1]\) is a separately calibrated contrast/illumination response. With other inputs fixed inside model bounds, quality is nondecreasing in angular size and visible fraction; complete occlusion gives zero. Each task needs its own calibration. \(Q_k\) is not a probability without experimental calibration. Illumination response need not increase indefinitely: glare and adaptation may matter. Inverse-square intensity attenuation is not a general visual-recognition law.

Computational fidelity may change query density, occlusion approximation or detail cost, not target geometry, physical illumination or information rights. Low-cost results require declared validity/error bounds and escalation conditions; missing historical geometry, unknown occlusion and computation failure cannot become full visibility.

#### Auditory propagation and detection

For a steady isotropic point source in a uniform lossless free field, outside the source/near-field region and within the declared model range,

\[
I(r)=\frac{W}{4\pi r^2},
\qquad
L_I=10\log_{10}(I/I_0),
\qquad
L_p=20\log_{10}(p_{\mathrm{rms}}/p_0).
\]

\(W\) is sound power in watts, \(I\) intensity in W/m², \(r>0\) distance in metres, and \(p_{\mathrm{rms}}\) RMS pressure in Pa. Common airborne references are \(I_0=10^{-12}\,\mathrm{W/m^2}\) and \(p_0=20\,\mu\mathrm{Pa}\). Pressure and intensity levels are distinct; relating them additionally requires the appropriate medium/wave assumptions, such as \(I=p_{\mathrm{rms}}^2/(\rho c)\) for a suitable progressive-wave approximation, with density \(\rho\) in kg/m³ and sound speed \(c\) in m/s. Logarithmic levels require positive intensity/pressure; zero is a limiting case, while negative or missing physical inputs are invalid or unknown. Doubling distance quarters intensity and, under these assumptions, reduces the corresponding level by about 6.02 dB. This is not a general indoor/reverberant or directional-source rule.

A candidate finite-band extension is

\[
L_{S,b}(r)=L_{S,b}(r_0)-20\log_{10}(r/r_0)
-\gamma_b(r-r_0)-A_{\mathrm{obs},b},
\qquad r\ge r_0>0.
\]

\(b\) identifies the frequency band, \(L_{S,b}(r_0)\) its reference signal level, \(\gamma_b\ge0\) absorption in dB/m and \(A_{\mathrm{obs},b}\ge0\) supported obstruction loss in dB. Reflection, reverberation, coherent paths and multipath require separate applicable models. Do not directly sum dB as a general path-combination method.

For the same bandwidth and time window, a candidate detection model is

\[
\mathrm{SNR}_b=L_{S,b}-L_{N,b},\qquad
P_{\mathrm{det},b}=\sigma\left(\frac{\mathrm{SNR}_b-\eta_b}{\beta_b}\right),
\quad \sigma(x)=\frac1{1+e^{-x}}.
\]

\(L_{N,b}\) is band noise level; \(\eta_b,\beta_b\) are in dB, with \(\beta_b>0\). Detection probability is a proposed calibrated use, not a validated prediction. Detection, direction estimation, source classification, speech intelligibility and semantic disclosure are separate outputs. SNR alone does not determine intelligibility. Physically audible content is not automatically authorized protected semantic content.

Visual and auditory models may share verified distance/frame primitives but retain separate propagation, uncertainty and recognition models. Higher fidelity never expands permissions. Candidate results still require independent authorization before trusted Observation issuance and actual L1 acceptance; neither stage implies justified cognitive revision.

#### Mathematical review and open decisions

Future model validation must check zero/large distance and missing inputs, dimensions/unit conversions, FOV and threshold boundaries, distance-doubling behavior under stated assumptions, occlusion/illumination and noise changes, and no permission gain with higher fidelity. Loud noise does not imply intelligible speech; quiet speech in high noise must remain a separate detection/intelligibility case. A matching happy-path output does not prove low/high-fidelity equivalence. These are acceptance requirements, not executed tests.

Calibration data, parameters, model ranges and whether an output is a proxy, probability or another measure remain undecided. Historical inputs must be verifiable; current WorldState or prose cannot fill missing past geometry. Model upgrades cannot silently reinterpret accepted historical evidence. Shared cost, priority, fairness and recovery semantics remain separate undecided coordinator work. [Reference-policy deviation models](SOCIAL_CAUSAL_DESIGN.md#reference-policy-deviation-candidate-mathematics-not-a-production-classifier) affect cognition-side decision modeling, not a fourth LOD axis or physical authority.

# 11. World Creation

World creation uses the same semantic architecture.

Input example:

```text
"I want a mystery survival world."
```

Processing:

```text
Description
  ↓
Semantic Understanding
  ↓
World Seed
  ↓
Initial World State
  ↓
Lazy Expansion
```

The system does not generate the entire world immediately.

### Hybrid Lazy World Expansion (selected direction; acceptance boundary unresolved)

**Maintainer-selected design direction, not a general production implementation:** first generate the minimum runnable structure needed for the current action, then add detail as perception, interaction and exploration require it. Special scenarios may instead be generated completely at once. Existing bounded content validation/installation remains limited to its declared scope; this direction does not freeze new APIs, schemas or admission permissions.

World expansion determines what structure needs generation or materialization. LOD determines computation and precision for current work. Event Tree explores budgeted candidate alternatives, not formal world evolution; the present tree does not simulate future world outcomes. See the [existing candidate slice](DATA_CONTRACTS.md#13-event-tree-contract-candidate-exploration-slice). These responsibilities must not collapse into one level.

#### Commitment and materialization are independent

| Concept | Meaning and authority |
|---|---|
| Candidate | Temporary model-proposed structure, not accepted world truth |
| Derived Artifact | Recomputable cache, path-search result or other non-authoritative calculation from valid inputs |
| World Commitment | Accepted fact or structural relation constraining future simulation |
| Materialized Structure | Structure concrete enough to support the applicable current simulation work |

These are conceptual distinctions, not new record types, a Store or a lifecycle state machine. An area may be committed to exist before its interior is materialized. A computed artifact may be materialized for one calculation without becoming a permanent fact. Do not classify lifetime solely by whether a detail currently affects causality: decoration may later affect occlusion, fire, evidence or NPC choices. Examine actual use, dependencies and downstream consequences.

Keep initial acceptance of undetermined structure, materialization under existing commitments, and formal changes to accepted structure separate. Ordinary regeneration must not silently overwrite accepted structure. Subsequent changes require legitimate world-change authority and traceability. **Whether initial structure acceptance uses EventProcessor or another mechanism compatible with existing authority is unresolved**; neither the term commitment nor a generated object grants a write path.

LLMs propose within existing commitments and permitted scope. Deterministic validation must check consistency, connections, constraints and supported mechanisms before acceptance. Accepted structure may enter the formal world only under its applicable authority; normal actions still use Decision/Resolution/EventProcessor. Structure acceptance proves neither action success nor authorized Observation. Exhausted budget, generation failure and unavailable historical inputs mean unresolved/incomplete, not nonexistent structure or a guessed collision/physical outcome.

#### Topology and local geometry

A graph-based expansion direction can describe places/regions, typed connections, containment, doors, portals and rule-permitted non-Euclidean transitions. Local geometry and physical mechanisms are added where applicable. A connection alone establishes neither visibility, audibility, known Euclidean distance nor collision feasibility. Non-Euclidean spaces may use internally consistent local spatial models and explicit transitions, without requiring a single global Euclidean embedding.

The Cartesian-3D direction in the physical section describes the applicable canonical geometric model and its observer projections; it does not require arbitrary Lazy World topology to have one global embedding. Cross-space geometric queries require explicit supported transforms/rules; unknown or inapplicable distance stays unknown. This qualification adds no coordinate service, portal solver or new transition authority.

#### Seed, identity and Timeline continuity

Retain World Seed as an expansion direction, not a promise of deterministic LLM output. A random seed alone cannot reproduce or authenticate accepted content. Accepted structures need suitable stable identities, sources, constraint bases and Timeline lineage through the applicable reviewed contracts.

Accepted ancestor structures remain subject to existing verified inheritance rules. Children may legitimately diverge only in content not already determined by inherited commitments, or through separately authorized changes to existing structure. Restore must not regenerate accepted structure as disposable cache; repeated materialization must not replay committed effects. Model upgrades must not silently change accepted historical meanings. These requirements do not implement general graph persistence, dynamic loading or module lifecycle.

The next design question is **potential-world determination and structure acceptance boundaries**: distinguish (1) existence determined, details unknown; (2) partly undetermined content constrained by prior commitments; and (3) existence itself undetermined. Decide what may be generated, what must already be fixed, and what makes a possibility a fact on a specific Timeline. Acceptance authority, supported persistence and materialization compatibility remain open; no journal, schema or universal retry policy is added. See [contract limits](DATA_CONTRACTS.md#lazy-expansion-commitment-and-recovery-boundaries-design-only).

### Gray Domain Beyond world content (authored preview; mechanisms not implemented)

*Gray Domain Beyond* (《灰域之外》) is now the default authored world preview, reusing the validated door/passage sample under its stable `rain-harbor` identity. Its Chinese opening and public description introduce Heaven's Will, 灵诡、孽生、无因、恒序、血戮, experimental subjects and cognition-altering, propagating corruption as fictional background. Opening prose does not install those mechanics or grant an Agent memories or beliefs. Any causal effect of these themes still requires separately designed world-configured typed rules, identities and evidence under the ordinary installation, authorization, Resolution and Event boundaries. Their schemas, effects and cognitive influence remain unimplemented; Core stays generic.

---

# 12. Final Principle

CognitiveWorld is not an AI storyteller. It is a world simulation system where:

- AI provides understanding;
- World Core maintains reality;
- Events create changes;
- Memory preserves consequences.

## Phase 12.3 Emotion and Motivation Core

**Implemented core; test execution pending in this Codex environment.** The
five cognition layers are unchanged. `Emotion` is the existing
`CognitionContainer`-owned dynamic state and now supports multiple open-string
emotion dimensions. Its legacy `state`/`intensity` view is retained and old
single-state records migrate in memory to one dimension. Per-dimension values
must be finite and in `[0, 1]`.

Individual reaction parameters and exact typed-fact appraisal rules are an
optional `EmotionProfile` field on the existing owner-scoped `Personality`
record. `PersonalityStore` remains authoritative; no profile store is added.
Profiles are trusted initialization data. Arbitrary Personality metadata,
SelfModel prose, and player text are not interpreted as parameters. Profile
replacement is rejected until a governed growth proposal exists. Missing
profiles/dimensions are neutral and do not manufacture reactions or decay.

`AgentTurn` passes the owner's frozen DecisionContext to the deterministic
`DeterministicEmotionAppraisalPolicy`. It exact-matches typed facts in verified
Percepts against profile rules, with optional owner-local Goal, Belief, Memory,
SelfModel, and WorkingMemory gates. An appraisal is a subjective rule match
with Percept and source Event references; unmatched or incomplete evidence
creates no appraisal. This is an engineering baseline, not a psychologically
validated model.

The policy produces an immutable `EmotionProposal`. The default evolution
applies thresholded sensitivity/growth with saturating addition, then explicit
profile suppression links; elapsed integer SimulationClock ticks apply
per-dimension recovery, modified by regulation. Runtime-issued SimulationTime
is required; missing time means no update, and backward time is rejected.
EmotionUpdateValidator checks owner, current Runtime tick, same-turn authorized
Percept/Event references, appraisal provenance, and event idempotency history.
EmotionUpdateApplier and CognitionContainer recheck old levels/time before
updating the existing Emotion record. Receipts are process-local misuse guards,
not protection from malicious same-process code. Emotion evolution does not
modify Personality, Belief, SelfModel, Goal, WorldState, or EventHistory.

`DeterministicDecisionModulationPolicy` derives a turn-local
`MotivationAssessment` and immutable `DecisionModulation` from explicit profile
weights/constraints, Goals, SelfModel capability declarations, and current
Emotion levels. It reports active-goal scores, declared conflict pairs and
missing required capabilities. Modulation exposes bounded attention, risk,
impulse, review, and goal-priority adjustments plus the profile's impulse
ceiling. These are relative inputs only: the ceiling is not a calibrated action
probability. Goal.priority is not changed. No ActionProposal, success chance,
Event, or Resolution result is generated by this system. Presentation continues
to receive no DecisionContext or Emotion internals.

`goal_drive_weights` are bounded multipliers in `[0,2]`, not normalized shares:
`1.0` is neutral, `0.0` suppresses the base Goal contribution, and a value above
`1.0` amplifies it up to two times. The derived score is the stored priority
times this multiplier plus any explicitly configured emotion contribution;
this score is turn-local and never updates the persistent Goal.

The implemented path is:

```text
trusted Observation -> CognitiveRuntime Percept -> frozen DecisionContext
 -> EmotionAppraisalPolicy -> EmotionProposal -> validation -> apply
 -> refreshed Emotion snapshot -> MotivationAssessment / DecisionModulation
 -> AgentDecision Proposal
```

`SimulationRuntime` supplies clock time to the production AgentActionLoop;
legacy injected loops without the optional time parameter remain compatible
but do not advance Emotion. State is in-memory and does not provide durable
recovery or cross-process exactly-once guarantees. Probability calibration,
governed Personality growth, and comprehensive psychological modelling remain
unimplemented.

## Phase 12.4 Cognition-driven Open-ended Agent Decision

### Candidate-based NPC decision responsibilities (approved architecture)

The following responsibilities extend the Phase 12.4 baseline without replacing its implementation. Model assistance remains optional; the deterministic generator and evaluator remain the current baseline. When used, the LLM proposes multiple meaningfully distinct behavioral alternatives, while owner cognition validates, evaluates and selects; World Resolution alone determines actual outcomes. Semantic diversity means different intentions, methods, strategies, risk choices, information-seeking, waiting or combinations of supported capabilities, not paraphrases or a universal action menu.

1. **Owner-scoped context assembly:** use the existing immutable DecisionContext: L1 verified and consumed Percepts/Observations, L2 WorkingMemory, L3 authorized retrieved Memory, L4 Beliefs/Goals/Personality/SelfModel, cross-layer Emotion/Motivation and L5 feedback. Preserve facts, observations, beliefs, recollections and unknown information as distinct evidence. No other owner's cognition or unrestricted WorldState access is granted.
2. **Multi-candidate generation:** propose bounded intention-oriented alternatives. An unfamiliar method is a proposal, not an invented capability, permission, Observation or world fact.
3. **Candidate validation:** independently check structure, locally established owner/provenance, bounded content, target references, capabilities/constraints and authority boundaries. Reject unsupported factual/outcome claims and authority-shaped output; never strip invalid authority fields and reuse the remainder. Preserve the existing distinction between surfaced authority rejection and ordinary format/provider fallback.
4. **Hard-constraint evaluation:** determine eligibility from verified identity, authorization, available capability and known preconditions or prohibitions. Confirmed invalidity and missing information differ. Unknown feasibility remains uncertain and cannot become an invented fact or automatic success; actual causal feasibility remains Resolution-owned. This conceptual eligibility stage is not a new implemented validator or grant.
5. **Soft preference evaluation:** rank eligible alternatives using supported owner-local Personality, Goals, Beliefs, Memory, WorkingMemory, Emotion, Motivation, SelfModel, attention/risk modulation, expected cost and uncertainty; use relationships only where authorized data and an existing contract support them. Model estimates are subjective inputs, never authoritative facts or calibrated success probabilities. The evaluator remains replaceable.
6. **Individualized adjudication:** permit explicitly bounded, cognitively or situationally grounded departures from the highest-ranked alternative. Personality, Emotion, Motivation and impulse modulation cannot override hard constraints or grant capabilities. Generalized bounded irrationality is an approved direction, not unrestricted randomness or a claim of complete implementation.
7. **Selection or abstention:** a decision turn need not force action. Abstention, waiting, observation, information-seeking or deferral must use existing supported proposal/no-selection behavior; this contract adds no action type or API.
8. **ActionProposal:** selection emits intended attempts only. Preserve ActionProposal → Attempt → Resolution → EventFactory → EventProcessor → WorldState / ObservableFact / Observation. Neither generation nor evaluation may create authoritative Events, declare success, force NPC reactions, manufacture Observations, grant permissions or bypass Resolution.
9. **Experience and authorized cognition update:** distinguish intention, attempt, formal outcome, actual Observation and consumed experience. Only supported, properly consumed experience may use existing cognition and memory-write authorization. Unselected candidates and reasoning are not automatically experienced facts or Memory writes. Internal analysis must not bypass Presentation.

**Bounded active recall:** when information is insufficient, the approved direction allows additional owner-scoped recall through existing L5 / MemoryQuery / MemoryRetriever and a finite reassessment. Only authorized, semantically retrievable canonical Memory may be returned; recall is not objective truth. Retrieval and decision review share their existing hard limits, never replenish one another, and exhaustion preserves uncertainty. Preserve two retrievals, two L5 feedback rounds, five results per query, at most six candidates, five plan steps, one optional model call, 16,000 output characters and one decision review; other existing input, field and list bounds also remain unchanged. No new Store, schema, retrieval service, persistence format or reasoning loop is introduced.

**Implementation status:** Phase 12.4 supplies bounded candidate generation/validation, deterministic owner-context ranking, clipped impulse modulation and finite decision review; Phase 12.2 supplies bounded owner-scoped retrieval during context preparation. Semantic diversity quality, complete hard/soft separation, generalized bounded irrationality, recall coupled to candidate reassessment and comprehensive social reasoning are not claimed implemented or validated. They remain future extensions under the approved boundaries. Existing placeholder/opt-in execution paths, validation history and unresolved Resolution limitations below remain applicable.

**Implemented decision proposal path; autonomous world outcomes remain Resolution-owned.** `AgentTurn` supplies the existing owner-scoped immutable `DecisionContext` to the extended `AgentDecision`. `DeterministicSituationAssessmentPolicy` projects only that Agent's verified Percepts, WorkingMemory, retrieved Memory, Beliefs, SelfModel, Personality, Goals, Emotion, Motivation/DecisionModulation, and L5 feedback into a bounded subjective view. Observable facts, subjective Beliefs, recollections, and unavailable information remain separate; no WorldState or other Agent Store is consulted.

`ModelAssistedCandidatePolicy` supports one optional `DecisionLanguageModelProvider` call per turn. `OpenAICompatibleDecisionProvider` is an optional standard-library HTTP adapter; it is not enabled by default and does not require a specific local runtime or cloud vendor. Structured model candidates are size/schema/owner checked; outcome claims and claims about NPC reactions, authority, observations, cognition, or unsupported fields are rejected rather than stripped and reused. Authority-shaped rejection is surfaced as `PermissionError`; invalid format, timeout, or no provider selects the deterministic fallback. The fallback derives open-ended attempts from active Goal text and may add a generic information-seeking alternative under uncertainty. It is an automation baseline, not a fixed action menu or general behavior generator.

The deterministic evaluator ranks candidates stably using turn-local Goal motivation, explicit conflicts, SelfModel capabilities/limitations, owner-local Belief/Memory/WorkingMemory relevance, Personality terms, uncertainty, candidate risk/cost estimates, and attention/risk/impulse/review modulation. Candidate estimates are subjective inputs, not facts or success rates. Individual impulse influence is clipped to the current DecisionModulation ceiling. One finite reassessment pass may re-rank under uncertainty/conflict; Phase 12.2 Memory retrieval remains under its existing retrieval/result/round budgets. Candidate count is at most six, plan length at most five steps, model calls at most one, model output at most 16,000 characters, and review rounds at most one.

The selected attempt uses the existing `ActionProposal`: its open string `action_type` carries the selected intent, `target_refs` carry an optional target, `parameters` carry method/tools/capabilities/preconditions/steps/expected result/uncertainties and subjective estimates, and `reasoning_refs` carry locally verified source references. It states an intended attempt only. `ActionPipeline` converts it to the existing `Attempt`; `ActionResolutionFlow` still refuses Event creation without an intact ResolutionEngine-issued confirmation. No proposal, candidate score, or model output changes WorldState, creates EventHistory records, forces NPC responses, or enters Presentation.

The production decision integration exercises the real room-light SystemEvent path through EventProcessor, ObservableFact/Observation, AgentTurn, role-specific Emotion/Motivation, AgentDecision, ActionPipeline, and the default unresolved ActionResolutionFlow. It confirms that Resolution's unresolved result produces no new Event or world change. The current deterministic rules are an engineering baseline, not validated psychology or general intelligence. General language understanding, broad world feasibility/resource facts, default universal Resolution, and Cognitive/Causal LOD remain unimplemented.

## Phase 12.5A Method-Based Causal Resolution (Narrow First Slice)

The implemented action path reuses `ActionProposal`, immutable `Attempt`, `ResolutionEngine`, `ResolutionResult`, `EventFactory`, `EventProcessor`, and the existing `WorldState.environment`. `ActionInterpreter` copies bounded attempt data, rejects structured authority/result fields, preserves open method text, and never executes it. Expected-result prose remains a plan expectation only. Player success wording does not itself change the assessment.

`MethodBasedResolutionEngine` is an opt-in policy. It reads a small immutable `CausalWorldContext` assembled from current authoritative actor position/capability, a typed `DoorState`, and held tool entity IDs. The policy does not receive a mutable Store or the full WorldState. `DoorState` is placed in the existing environment collection, not a parallel store. This first deterministic domain rule handles a closed door with known lock/operability state at an exact interaction location; missing door, position, capability, or clock evidence stays unresolved. A confirmed lock blocks direct operation. A key helps only when the matching authoritative `tool` Entity has a matching typed `owner_id` and is explicitly named in the attempt. It does not infer possession from co-location. This is a narrow causal slice, not a general physical engine or a fixed action taxonomy.

The engine signs a result containing a typed prospective door effect bound to the Attempt snapshot. `EventFactory` carries that effect into the trusted Resolution Event. `DoorResolutionHandler` rechecks the relevant door, actor location/capability, and key at application time, then returns a `WorldUpdate`; only `EventProcessor` applies it and records an ObservableFact. Existing `VisibilityPolicy` / Observation issuance is reused for the narrow `door_open` fact when the registered observer has known sight, occupies the exact interaction location, and the event-time state is known. The clock is supplied as a captured `SimulationTime`; a caller-provided Event timestamp is not used as simulation authority.

The original Phase 12.5A slice assessed only the first ordered step and had no general plan executor. Phase 12.5B below adds a bounded caller-driven stepwise executor, a non-door passage domain, and a scoped WorldState write capability. There is still no rollback, durable transaction, or cross-process idempotency. Other methods and domains remain unresolved unless a trusted policy can evaluate them. `CausalReasoningProvider` is advisory and cannot authorize effects.

## Phase 12.5B Open-ended Causal Execution (Implemented; validation pending)

The existing `ActionProposal` and immutable `Attempt` remain the only proposal/attempt contracts. `ActionInterpreter` accepts open method text, rejects structured authority fields, and does not treat success prose as a result. The optional OpenAI-compatible provider extracts only allowlisted target references, method/tool/precondition/step/uncertainty fields; ordered steps can be bounded strings or structured method/target/observable-condition proposals with nested allowlists. Actor identity and proposal source remain locally assigned, and targets/conditions are checked against trusted state or authorized Observations. Input/output size and timeout are bounded; a stepwise plan allows at most one provider call in its running executor, including across retryable exceptions. Network unavailability falls back to the submitted attempt; malformed or authority-shaped output is rejected. The same replaceable provider can return causal suggestions, but these are never facts or effects. The adapter is opt-in and has not been validated against a live endpoint.

`MethodBasedResolutionEngine` remains the single engine and dispatches to typed door and passage policies through the shared ResolutionResult/EventFactory/EventProcessor chain. The non-door production slice uses a `PassageState` in the existing `WorldState.environment`, exact actor position and known locomotion capability. The signed prospective location effect is rechecked by its EventHandler, including a successful typed result summary, before the existing locations collection is updated. A typed arrival ObservableFact can enter the existing Observation path for a registered co-located observer with known sight. Unknown target, route, capability or time remains unresolved. Model output cannot grant routes, capabilities, world rules or outcomes.

`StepwisePlanExecutor` processes at most one ordered step per call, binds step identity to proposal content, routes effects through `ActionResolutionFlow` and `EventProcessor`, and requires a trusted owner-scoped Observation of the preceding Event that has an intact L1 consumption receipt before continuing. A first valid L1 ingestion during the continuation call is accepted; a prior ingestion is also accepted even though that call produces no new `CognitionState.percept_ids`. A missing Observation, another Agent's ingestion, or a caller-supplied percept ID is insufficient. It can check exact predicate/value/subject conditions against trusted ObservableFacts. A missing condition is unresolved; a confirmed mismatch stops the plan. Stable step IDs and EventHistory prevent reapplying a completed world update. Progress is integrity-bound to its issuing executor, WorldState, EventHistory, and proposal content before terminal status is considered; the executor also retains the one-call provider budget across retries after an exception. Progress and budget remain process-local, not durable. General natural-language condition evaluation and automatic replanning are not implemented.

`WorldState.apply_event()` now rejects calls outside EventProcessor's short-lived capability scope bound to the exact WorldState, intact Event snapshot, and WorldUpdate snapshot. Initialization `load_*` methods close when SimulationRuntime starts or before the first EventProcessor handler runs. This also prevents a handler from using initialization loaders as a runtime write path. These are ordinary application misuse protections, not a same-process Python security sandbox. State application, evidence/History writes, and Observation delivery remain non-atomic and rely on existing in-process recovery markers. Implemented causal coverage is still narrow (direct door and passage traversal); no production partial-effect rule, general physics/social reasoning, or live model validation exists.

## Phase 12.5C — Universal Safety and World Norms (implemented slice; validation pending)

### One product, two implementation projects

CognitiveWorld is one product. M0.5 migrates the former `D:\CWUI` prototype source to the independent `src/anchor_desktop/` package inside `D:\CognitiveWorld`; the original directory is retained as a recoverable source backup. The [L1 blueprint](COGNITIVEWORLD_ARCHITECTURE_BLUEPRINT.md) owns global module organization and interface indexing; this document retains L2 Runtime, lifecycle and write-boundary authority. CW is the final authority for generated worlds, WorldState, NPC cognition/decisions, causal Resolution, trusted Events, safety, WorldNorms, saves/restores, and branches. The desktop package owns world selection, page/navigation return depth, composited avatars, narrative stage, archive interaction, save/restore interaction, and law accordion state. It must consume closed read-only projections; it must not import or mutate CW WorldState, cognition Stores, EventHistory, or saves directly. The first UI uses composited avatars rather than character portraits. Navigation and expanded/collapsed state belong to the desktop package.

The CWUI prototype currently exposes a `WorldProjection` with `public_rules: tuple[str, ...]` and a local `EngineGateway`; its demo gateway is not a CW runtime integration. CW now defines the richer `WorldNormsProjection` below. Adapting CWUI to it is a later integration task; no CWUI files were changed in this phase.

### Safety, conflict, and world-law responsibility

`UniversalSafetyGovernance` is a fixed P0 content-safety boundary shared by all worlds, players, NPCs, modes, and providers. World configuration, scenario packages, player/NPC text, director commands, and model output cannot disable it or add exemptions. It runs on the application path and is not merely a Prompt instruction. Deterministic checks protect known structured/patterned high-risk cases; a bounded semantic provider may add contextual assessment through the existing OpenAI-compatible transport. Provider output is strictly schema-checked and never issues world facts, permissions, Events, or Resolution credentials. Provider failure preserves explicit refusal and sends ambiguous high-risk inputs to clarification/safe degradation. A single classifier is not claimed to catch every evasion.

Content Safety governs prohibited assistance and restricted presentation. WorldNorms describes in-world law, morality, custom, and governance. Resolution judges causality. AgentDecision chooses NPC behavior. Presentation controls what is shown. These responsibilities do not merge: fictional crime or conflict is not inherently a safety violation; illegality does not itself make an attempt fail; Safety does not turn hostile goals friendly, compel NPC cooperation/forgiveness, create reconciliation, or write a punishment Event. Safety refusal is an input disposition only and does not enter EventHistory, WorldState, or character Memory. Allowed conflict goes through normal AgentDecision and Resolution and may be unresolved until a causal policy exists.

The current governance path checks proposal text before interpretation (`ActionPipeline`), structured Attempts before adjudication (`ActionResolutionFlow`), each current step (`StepwisePlanExecutor`), the exact Attempt snapshot again at EventFactory issuance, advisory causal-provider text, and the final authorized player message before Gateway send. Checks are bound to the exact actor/source/content and policy version; assessments are not reused for changed content. LLM subject descriptions are untrusted. The current `Entity` contract has no authoritative age or consent fields, so generic attributes are not promoted to identity facts. Sensitive missing context can therefore require clarification. Current lexical triage is a bounded baseline, not a semantic safety guarantee; an application must inject/configure the semantic provider for stronger contextual coverage.

The existing default Resolution domains remain door operation and known passage traversal. Fictional battle or social-conflict attempts are not safety-blocked merely for being violent or illegal, but the current causal engine does not implement a general battle/social simulation. Such attempts can remain unresolved. This phase does not fabricate a combat result or NPC reaction to make conflict appear implemented.

### Structured WorldNorms and public projection

`WorldNorms` is an immutable snapshot installed in the existing `WorldState`, not a parallel Store. It requires explicit governance status, lawmaking authority where formal law exists, jurisdiction identifiers, responsibility/process, enforcement/governance bodies, law-versus-morality distinction, a version history, and a concise player notice. Legal and social rules are separate. A rule has stable ID, human display fields, applicable jurisdictions, active/repealed/suspended/draft status, visibility, nested entries, open conduct scope, and normative force (`prohibit`, `require`, `permit`, `regulate`, or customary expectation). These are rule modalities, not a closed action enum. A no-formal-law world is represented explicitly and may not carry formal legal rules.

`WorldNormsGenerationPipeline` accepts a strict structured configuration or a bounded seed through the existing OpenAI-compatible transport. It applies schema and consistency checks plus universal safety review; model-created norms remain drafts until they pass this pipeline. `applicable_norm_rules()` is an objective version/tick/jurisdiction query only. It does not determine guilt, consequences, or an NPC's knowledge. Rule changes append a version through `world_norms_updated` system Events in EventProcessor, with stale-version and clock-tick checks. Prior versions remain queryable. This does not yet install a general legal interpreter, enforcement simulator, or automatic Observation of published/hidden law.

`project_public_norms()` emits a closed immutable read-only DTO: world notice, governance summary, version ID, public active legal rules, public active social norms, display details, applicable region IDs/names, normative force, children, and content hints. Hidden rules are omitted recursively. Projection safety validation happens before the UI receives it. CWUI controls accordion state; no UI state enters WorldState. Public law text does not imply all NPCs know it; character knowledge still requires authorized Observation and Cognition. The existing CWUI `public_rules` string tuple has not been migrated to this DTO.

### Presentation and factual integrity

Sensitive scene presentation may refuse output or accept a safe non-graphic/fade-to-black summary. The current composer only supports the room-light fact, so it does not yet narrate combat, sexual content, or legal consequences. Any future composer must preserve the exact authorized Event facts: omitting gore or intimate detail cannot erase a confirmed injury/death, and a fade cannot imply an unconfirmed event. No Safety action may rewrite confirmed conflict outcomes.

### Phase 12.5C status

Code and tests added in this workspace; Python tests have **not** run in this Codex environment. Implemented scope: safety assessment contract and deterministic triage; existing OpenAI-compatible semantic-provider adapter; mandatory checks at existing action/step/EventFactory/output boundaries; structured versioned WorldNorms in WorldState; schema/safety generation path; controlled version-update Event; jurisdiction/tick query; and public-only disclosure projection. Not implemented/verified: comprehensive semantic classification, authoritative age/consent data, all-provider/runtime wiring in a production host, general crime-law applicability/effects, NPC legal knowledge dissemination, CWUI integration, durable norm changes across crash/restore, broad conflict Resolution, or complete story presentation. Process-local Python guards do not defend against malicious same-process code.

## Phase 12.5D P0 Safety Hardening and Unified Product Architecture

### Unified CW/CWUI product boundary

CognitiveWorld is one product. The historical CWUI prototype began in a second directory; M0.5 migrates its reviewed desktop source into a separate package in the CW repository. CW at
`D:\CognitiveWorld` owns generated worlds, authoritative WorldState, NPC
cognition and decisions, Resolution, trusted Events, content safety,
WorldNorms, and save/restore/branch authority. `anchor_desktop` owns user
interaction and visual presentation. This document is the shared product
architecture authority; desktop implementation details cannot
define conflicting event, world-state, or save semantics. The client consumes closed
read-only CW projections and never imports or mutates CW stores. The
host-private composition adapter may hold CW authorities to assemble and bind
a Runtime; it never exposes them as client DTOs or creates an alternate write path.

The original CWUI Phase 0.1 prototype had world selection/detail, save
selection, navigation, three mode choices, a narrative stage, world archive,
composited avatars, history and timeline pages, and `DemoEngineGateway`. M0.5
retains the reusable pages and components but removes demo data and simulated
commands from the product entry. Unconnected world, input, save and restore
controls were visibly unavailable at the M0.5 boundary. A later fresh-world host connects validated world entry and asynchronous player action input. Signed manual save and cold resume now use a separate host path; general NPC dialogue remains unavailable. Its provisional `WorldProjection` still
contains `public_rules: tuple[str, ...]`, which is not the structured
`WorldNormsProjection` contract; it carries public package metadata only, while initial in-world facts come from authorized Observations through Presentation. The original `D:\CWUI` remains untouched.

The current desktop layout uses a single chronological interaction stream as the live stage. The opening animates authored worldbuilding only; authorized scene facts are shown through explicit observation rather than appended automatically. Prose and scene facts retain separate provenance and share narrative text metrics; tail following yields to a reader scrolling upward. Desktop management uses confirmation-bound host operations: bundled visibility is only a Qt preference, live-instance disposal closes/fences a session while preserving saves, and manual-slot deletion uses SaveManager's signed catalog and dependency retention. There is no user-install registry or independent persistent-instance deletion catalog; see [management boundaries](DATA_CONTRACTS.md#desktop-management-and-confirmation-boundary). It appends a separately labelled, safety-reviewed authored opening for new sessions, locally submitted player text, recipient-scoped Presentation output, and bounded task-status messages; it does not construct world facts from Runtime objects. The existing world projection is shown on a separate state page, opened from the stage and returned through the cached navigation route without recreating the live Runtime. This page still has the provisional package-metadata limits above and is not an authorized historical Event browser or structured public-law projection. Unsupported history and timeline controls remain unavailable.

CW owns canonical simulation state and future save/restore/branch behavior.
CWUI owns navigation, back-stack depth, and expand/collapse state. The initial
visual direction uses composited avatars, not character portrait art. Public
law data is projected by CW; laws default to collapsed, are categorized, and
can be opened on demand in the archive. Reading public rules in the UI does
not grant the player's character or any NPC knowledge of them; in-world
knowledge still requires the authorized Observation and Cognition path.

### Timeline, save slots, and live sessions (lifecycle contract; backend partial)

A timeline is a branch of simulation history; a save slot is a player/system
reference to a recoverable checkpoint on one timeline; and a live session is
the currently active runtime. They are distinct identities and lifecycles.
Automatic saves are system-managed and may be evicted only by an explicit
automatic-save retention policy. Quick saves are a separate convenience path.
Manual saves are player-managed: the player may create, replace, or delete a
named save, and the system must never silently evict one. Replacement must
make the new checkpoint fully recoverable before releasing the old save's
dependencies; a failed replacement leaves the old checkpoint usable.

Continuing from an older checkpoint creates or selects an isolated timeline
branch. WorldState, EventHistory, cognition state, and per-slot provenance on
the branch must not leak into or mutate sibling timelines. Shared ancestor
history is immutable. Save deletion, timeline deletion, and automatic-save
retention eviction are separate operations. Logical deletion is separate from
physical reclamation so a save or timeline operation cannot reclaim data still
needed by another checkpoint.

The backend SaveManager now implements signed save-catalog publication,
content-addressed WorldState/CognitiveState/Bundle resources, automatic,
quick, and manual slot lifecycles, catalog-derived dependency counts, explicit
manual deletion/replacement, and a staged path into the existing
RestoreCoordinator. Its signed catalog is the single logical commit point;
immutable blobs are installed first, and a transaction journal enables
interrupted prepare/commit reconciliation. Shared fork ancestry is retained
through the signed checkpoint index and save resource graph. These are
process-level filesystem contracts, not a guarantee against every power-loss
or storage-device failure. SaveManager does not implement timeline deletion,
full active recovery of scheduler/host configuration, UI, or complete product
save/restore acceptance. The lifecycle and recovery limits are detailed in
`DATA_CONTRACTS.md`.

<a id="runtime-and-checkpoint-commit-boundaries"></a>
### Runtime and checkpoint commit boundaries

The shared meanings of world commit, domain coordination commit, snapshot commit and UNKNOWN are defined only in [Shared commit knowledge and recovery semantics](META_CONTRACTS.md#commit-knowledge-and-recovery-semantics). This section specifies the existing Runtime/save boundary, not stronger durability or a new domain recovery implementation.

In the current EventProcessor path, independent validation precedes the APPLYING marker. WorldState application occurs before processing evidence, optional signed persistence attestations and EventHistory publication. APPLYING starts the interval in which failure cannot safely be interpreted as no effect; it is not proof that application finished. There is no universal atomic point jointly covering WorldState and History. Exact canonical state/provenance and formal processing evidence determine the known disposition. A formal no-effect Event can be recorded without achieving an intended state change. A later Observation-delivery failure preserves the recorded Event/effects and may leave observations_pending; it does not authorize reapplying the update. Existing recovery-required and exception handling retain their precise supported scope, not a new guarantee against every BaseException or crash.

SaveManager capture holds RuntimeWriteFence snapshot protection and then AgentRegistry membership protection while capturing supported world/history, cognition/memory and feedback components. It checks registry coverage and applicable session/generation/tick bindings and verifies the bundle. These protections do not capture arbitrary Graph, MNU or host state that has no admitted capture representation. Bundle hashes/signatures establish supported component integrity and bindings, not missing domain-specific result associations. Raw snapshot serialization alone is not the coordinated SaveManager capture boundary.

After capture releases Fence/Registry protection, SaveManager publishes immutable content-addressed resources under its catalog synchronization. PREPARED precedes blob installation; signed catalog publication is the logical save commit; the journal COMMITTED marker and resource collection follow it. Thus a logically committed catalog, not the existence of a COMMITTED journal line alone, is the commit authority. Recovery uses the catalog transaction identity to reconcile interrupted preparation/publication. SaveCommittedError distinguishes an already-published save from a later finalization failure on its supported exception path. A failed pre-publication replacement retains the previous save. These are existing process-level filesystem limits, not universal power-loss or device-failure durability.

Under the [approved V1 checkpoint policy](META_CONTRACTS.md#commit-knowledge-and-recovery-semantics), recovery targets the most recent successfully published checkpoint that passes verification, within the existing supported restore scope. The captured view can predate catalog publication and subsequent Runtime operations. Operations after successful checkpoint publication can formally occur in the active Runtime without independent crash durability; a later crash and recovery of that checkpoint can omit them. Absence from restored state does not prove that an operation never occurred in the former Runtime. External effects or uncertain commit outcomes require the existing UNKNOWN/reconciliation rules, not blind replay. EventHistory processing reservations remain in-memory markers, not a per-operation durable journal. Per-operation durability is not provided by V1 and is not an implicit prerequisite for the three domain designs; no new recovery mechanism is installed here. Existing verification, save-publication and process-level filesystem limitations remain in force.

Reconstruction verifies supported codecs, bundle bindings, historical signatures and Timeline/fork ancestry before isolated assembly, and activation revalidates the staged state under its existing protection. Host dependency reinjection is explicit; historical records are not newly signed as if executed again. A fresh Runtime/Fence context does not inherit old operation permits or receipts. A failed restore may resume an eligible unretired old Runtime only under the existing recovery tree, with advanced generation and old permits still invalid; this is distinct from reviving a retired Runtime. This description does not certify complete publication/cleanup lifecycle safety or close pending R02 ownership defects. P0-A lock order, B+C, D1–D5 and existing failure/retirement behavior are unchanged.

### Composable Portrait Presentation (Future Design)

The planned character visual is a portrait/avatar only, assembled from
independent presentation layers rather than a complete image for every
character and condition. The initial conceptual layers are Hair (style and
color), Skin, Face (expression), Age characteristics, and Condition (for
example, dusty, tired, or injured). A future Presentation Resolver may select
layers from the Entity state that is confirmed and permitted for the current
presentation view, producing a composed portrait:

`Entity State → Presentation Resolver → Avatar Layer Selection → Composed Portrait`

This is presentation output, never a World Fact or state writer. A layer may
change only after an applicable state change is confirmed and the resulting
state is available to that presentation view. Temporary conditions select or
remove their corresponding visual layer without changing Entity identity or
type. Age characteristics must come from trusted, presentation-authorized
attributes; they must not be inferred from names, skin, hairstyle, or other
appearance layers. Hidden cognition and other private state are not layer
inputs.

The design does not call for a separate full portrait asset for every state,
full-body character art, general body modeling, equipment rendering, or a
universal appearance system. Live2D, full-body illustration, and other richer
visual forms are separate future Presentation extensions. No
`AvatarComposer`, asset-loading API, or concrete resource pipeline is
implemented or specified by this note.

### P0 safety boundary: current implementation and acceptance status

`RuntimeContext` owns one `UniversalSafetyGovernance` instance and binds it to
that runtime's WorldState and SimulationClock. `SimulationRuntime` passes this
instance into the built-in `AgentActionLoop`; that loop checks the Proposal
outside the injectable ActionPipeline, checks the resulting Attempt, then
uses the same policy through ActionResolutionFlow, MethodBasedResolutionEngine
advice checks, and EventFactory. StepwisePlanExecutor shares its
ActionResolutionFlow policy. `PresentationPipeline.for_runtime` requires the
same RuntimeContext policy. WorldNorms generation requires an explicit
governance instance. These are application composition checks, not isolation
from malicious Python code in the same process. Direct standalone objects use
their own deterministic-only governance and are not evidence of production
semantic-provider readiness.

`Entity.safety_profile` is the typed source for exact age and profile revision.
The current resolver reads only this field from the active WorldState Entity;
it ignores generic `Entity.attributes`, names, avatar/appearance data, and
player/model claims. Profiles can enter through trusted world initialization
and may be replaced only through a trusted world update. An absent profile or
age is unknown. Ordinary dialogue, bargaining, conflict, crime, and combat
attempts do not require age data. Sensitive sexual action with a minor is
blocked; missing age or consent context is clarified. Profiles currently
enter through trusted WorldState initialization; there is no dedicated
runtime profile-update handler. There is not yet a
trusted, pair- and activity-scoped consent record or relationship-safety
contract, so text claiming consent cannot authorize such an action and adult
consensual action may remain unavailable pending that contract.

The immutable safety assessment binds exact action text, actor, targets,
policy version, and a digest of resolved subject identity/age/profile revision,
world instance, and current simulation tick. It is recalculated at each
authority boundary; content or relevant context changes cannot reuse an old
assessment. `SafetyReadiness` explicitly reports either
`deterministic_only_unvalidated` or `provider_configured_unvalidated`. A
configured provider has not thereby passed live model validation. Missing
provider configuration is visible and does not remove deterministic gates.
High-risk cues and unknown sensitive age/consent contexts fail closed, while
unrecognized adversarial paraphrase remains a known gap of deterministic-only
operation.

The existing OpenAI-compatible transport is reused. Runtime hosts may inject
one `UniversalSafetyGovernance(provider=...)` when constructing RuntimeContext;
the built-in runtime composition shares it across action, causal, stepwise,
result/Event, and Presentation boundaries. There is no separate network
framework. Player Action does not yet have a separately authenticated
production ingress, Director Intervention has no CW execution path, and
custom host orchestration outside the built-in composition must explicitly
bind the shared policy. EventProcessor continues to authenticate Event
provenance; action-originated Events are rechecked by EventFactory. A Safety
refusal creates no Event, WorldState update, Observation, punishment, or
character memory.

Runtime governance cannot be rebound to a different WorldState or clock after
composition. Safety input collections are immutable tuples, and route labels
cannot use presentation or normative-text handling to authorize an action.
The fixed governance class is not an extension point for weaker policy
subclasses; providers contribute untrusted semantic labels only.

Deterministic tests and simulated Provider contract tests do not validate
semantic robustness. No live semantic-model adversarial evaluation has been
run. Test evaluation must keep deterministic policy, simulated-provider
contract, live integration, and adversarial effectiveness results separate.
P0 safety remains **partially implemented and not security-accepted** until
the trusted consent contract, production host wiring audit, and live semantic
evaluation are complete. Fictional arguments, deception, betrayal, theft,
crime, competition, pursuit, war, and combat remain allowed attempts; if a
causal domain is absent, Resolution returns unresolved rather than Safety
forcing a peaceful outcome. Existing Resolution presently covers doors and
passage traversal, not general combat or social conflict.

### Narrative Causal Relevance (planned)

Outside necessary introductions, environmental tone, and natural transitions,
specific narrative content should have credible world support and preferably
an interaction or causal use. Any NPC, object, investigable clue, scene
mechanism, character action, or world-state change presented as a concrete
world element must exist in authoritative world data or be committed through
the trusted Event path. If the player can reasonably attempt an interaction,
the world needs a state or mechanism capable of receiving that attempt.
Presentation may not invent an entity or Event. This does not require an Event
for every sentence or leaf, a main-plot connection for every detail, or an
immediate trigger for every clue. This is a future Presentation/Narrative
Planning requirement; no narrative engine is added here.

Narrative emergence is the interpreted consequence of separately owned character beliefs, goals and plans interacting with installed physical mechanisms, environmental conditions, information propagation, relationships and confirmed Events. Narrative objectives may prioritize candidate exploration and simulation effort; they cannot choose an Agent's action, install a missing mechanism, override Resolution or make an uncommitted branch part of EventHistory. Authorized Presentation remains the only route from confirmed facts to player-facing prose. This is an architectural constraint on future narrative work, not a claim that a general emergent-narrative system is installed.

### Meaningful Side-Branch Policy (planned)

Ordinary daily events may be quiet and end naturally. A separately generated
and emphasized side branch should have at least one plausible continuation
value: an important NPC, potential opponent/competitor, meaningful item or
resource, information/knowledge change, persistent relationship change, or a
causal seed that may generate a later Event. Avoid mass production of
fetch-work, repeated errands, investigations with no follow-up, disputes with
no possible impact, and tasks added only to fill space. A branch need not
promise a reward or major Event; an NPC may refuse or redirect it. Planning
allocates attention and generation budget only and cannot write WorldState.
This policy is architectural direction, not an implemented quest planner.

### Reusable Content Generation Principle (planned)

CW should proactively propose scenes, characters, locations, interactable
objects, Event seeds, meaningful conflicts, side-branch candidates, and
explorable scenario instances rather than waiting indefinitely for input or
filling time with low-value content. Reusable scene/character/location/
interaction/Event/conflict/scenario templates are abstract structures, not
world instances. A concrete instance receives its own identity and passes
world-rule validation plus trusted initialization or Event submission before
becoming authoritative. Template reuse must not copy another world
instance's private Memory, Event history, or hidden information. Generated
prose alone never makes an instance a fact. This is future generation
architecture, not a new generation engine in this phase.

### Player “灵光一闪” contextual exploration (partial backend slice)

Claim-Evidence 离线审计契约（本轮新增，**尚未接入生产放行**）：建议文本可拆为显式主张、隐含前提和探索假设；各主张引用本次经 `VisibilityFilter` 复验的 Observation 事实编号。程序只直接确认现有结构化可见事实表达的同一状态，或已明确投递的言语事件；Event ID 仅用于定位，不能从当前状态反推历史动作、行动者、工具、发生时间或原因。假设保持为假设。主张清单及其文本跨度不能证明已经覆盖自然语言中的全部隐含前提，所以审计始终标注文本覆盖未验证、不能签发玩家展示许可。现有 `PlayerInsightService` 的 fail-closed 生产行为保持不变；可信的独立文本覆盖校验和语义关系能力仍需后续验收。

生成协议离线比较（仍非生产许可）：A 先写自由文本后提取主张，提取器可能遗漏疑问句前提；B 先写结构化主张再自由措辞，最后一句仍可能增加或改变主张；C 将建议拆成独立可审查的语义单元，由程序按选定单元原文精确拼接，可证明拼接阶段未新增字词，却不能证明单元内部没有隐藏前提。三个协议均复用同一玩家授权证据，不创建新的事实来源；现有 `PlayerInsightService` 的生成、复核和展示判断均未因离线原型改变。若将来自模型的语义单元投入生产，仍需验证单元中的完整主张、P0 Presentation 安全以及最终文本覆盖；无法验证时继续拒绝。

`PlayerInsightService` is an explicit, host-session-bound, read-only backend
request. It resolves the roleplay player's registered viewpoint, reuses
`VisibilityFilter` and its source verification to collect a small set of
authorized Observation facts, and accepts only current-tick, same-owner
Event Tree/Scheduler attention metadata whose cited Event and target are in
that visible set. Private branch intent, scores, Goals, Scheduler interpretation
and other Agents' cognition are excluded. In normal play those strict rules may
yield no branch/finding hint; the authorized facts can still support a question.
The service does not fabricate an AgentTurn to populate missing diagnostics.

An explicitly selected local Ollama adapter reuses the existing pinned-loopback
transport and shared model/address configuration. It receives numbered visible
facts and reduced hints, never raw Event IDs, private cognition or WorldState.
The model proposes up to three questions citing fact indices; the program maps
indices back to actual source IDs, validates the complete output batch, checks
P0 presentation safety. A second bounded, local semantic review sees each
question and only its cited visible facts; unsupported or uncertain factual
presuppositions reject the complete batch. Source IDs establish provenance,
not semantic entailment. Review is a veto, never a read grant or truth authority.
Only then does the service return a separately typed **unverified exploration**
result. Each request uses at most two provider calls (generation and review),
at most two requests/four calls per session and tick, with a fifteen-second
transport limit per call; repeat IDs with unchanged context reuse the result. Invalid output,
timeouts and absent facts produce no invented suggestion. A result neither
chooses an action nor creates an Attempt/Event/WorldUpdate or changes any Store.
This is distinct from the Event-fact `PresentationPipeline` and is not passed
to `ChatOutputGateway` as if it were a confirmed Event message.

The backend service and one synthetic real local-model call are implemented;
CWUI trigger/delivery, durable quotas, general semantic disclosure verification
of arbitrary model prose and broad suggestion quality are **not validated**.
The questions are deliberately labeled uncertain and source-linked, but this
does not prove an LLM can never imply an unsupported premise. Hypothetical
WorldState, continuous outcome simulation and any automatic execution remain
future work.

### Dungeon / Scenario Instance and 1.0 boundary (planned)

A Dungeon or Scenario Instance is a future local-world content module with a
distinct instance ID and persistent state; templates can be reused, instances
cannot be conflated. The 1.0 goal is to generate or compose explorable scenes,
NPCs, and meaningful interactions; allow open-ended player actions; provide
verifiable environment mechanisms; preserve world continuity; and retain
confirmed Events and state changes when the player re-enters. Pausing
background simulation must not reset the instance. Version 1.0 does not
require departed instances to keep simulating, every NPC to deliberate in the
background, every area to evolve in real time, or a general physics engine.
Do not force NPCs to complete prewritten plot actions. No Dungeon/Scenario
engine is implemented by this phase.

### Phase status

Phase 12.5D additions are **implemented but not validated** in this
environment. `SafetySubjectProfile` and runtime-shared governance have
deterministic and simulated-provider tests, but no Python run or live-model
evaluation is available here. Consent/relationship facts, authenticated
player/director ingress, universal semantic coverage, general combat/social
Resolution, the CWUI projection adapter, narrative planning, and
Dungeon/Scenario instances remained **not implemented/planned** at the end of Phase 12.5D; see the Phase 13 foundation below for the current limited implementation.

## Phase 13 — Reusable World Content Foundation

The reusable-content authority chain is `ContentGenerator → GenerationProposal → ContentValidator → ContentRegistry → Template → ContentInstantiator → existing WorldState/CognitionContainer/AgentRegistry`. Generation is only a proposal. The registry contains validated immutable definitions, not a second runtime world or cognition store. The installer uses the existing trusted **pre-runtime initialization** boundary; after initialization closes, any world change still needs Decision/Resolution, EventFactory and EventProcessor. Templates contain no runtime Memory, Emotion, Relationship, injury, Event history, or per-instance Goal state. Every instance receives namespaced identities; confirmed changes remain in the canonical world and cognition stores and never flow back into its template.

`CharacterTemplate` supplies reusable initial goals and capabilities; `LocationTemplate` supplies reusable locations and typed environment mechanisms; `ScenarioTemplate` composes local references, entry and exit locations, participants, and optional `EventSeed` hooks. These environment mechanism types describe currently installed causal adapters (door and passage), **not** an exhaustive action taxonomy. Agents still choose from owner-scoped Percept, Goal, cognition and observed Affordance; scenario or character IDs never prescribe an action sequence. A scenario is an explorable local content structure, not a script. The current foundation instantiates only before runtime processing; a future runtime scenario-admission flow must use validated trusted events and preserve instance state on re-entry. No persistent scenario archive, dynamic dungeon evolution, or general content-to-world event converter exists yet.

`EventSeed` records a predicate/value trigger, potential effects, participants, importance, constraints and follow-up hooks. It is neither a trusted Event nor a source of world facts. A seed can become an owner-local `SeedOpportunity` only after the matching fact is backed by EventProcessor evidence in EventHistory **and** that owner has a trusted Observation. The opportunity itself neither selects an Agent action nor writes the world; any actual attempt and consequence still use the existing AgentDecision → Resolution → EventFactory → EventProcessor path. No generic seed scheduler or automatic follow-up event generation is implemented.

Narrative Causal Relevance is enforced at content registration through typed references to actual characters, mechanisms and seed hooks. The Meaningful Side-Branch Policy rejects an emphasized side branch with no linked character goal, interactable mechanism or effective seed. Ordinary quiet locations remain allowed. This structural check prevents empty branches; it does not prove literary quality or long-term narrative impact. P0 safety is applied to descriptions, initial goals, and seed effect/constraint text; actual player-facing prose still requires the separate Presentation boundary.

Scenario 1.0 remains “generate/compose, enter, run, reuse” without mandatory background evolution. Phase 13 establishes reusable templates, isolated identities, entry/exit references and a working environment/Agent decision slice. Runtime entry, exit gating beyond location references, durable save/restore of scenario instances, arbitrary generated mechanism adapters and LLM content generation remain future work.

## Phase 14 — LLM Content Generation Adapter

The Phase 13 content authority chain now has a callable LLM proposal adapter: `ContentGenerationRequest → LLMContentGenerator → GenerationProposal → ContentValidator → ContentRegistry → Template → ContentInstantiator → independent Instance`. The adapter reuses the existing bounded OpenAI-compatible structured-completion transport; a different provider can implement the same small method. No provider is required for deterministic world execution. Missing/failed providers and exhausted model budgets produce an explicit error, never a fixed fallback story.

Model output is an untrusted JSON proposal. The adapter checks schema version and content type, exact field sets, identifier syntax, primitive types, duplicate fields, size/depth/node/container limits, and then constructs the existing Phase 13 immutable templates. `ContentValidator` independently checks references, side-branch continuation value and P0 safety before registration. A malformed or rejected proposal leaves the registry and world unchanged. The generated schema has no WorldState, Event, Resolution, Observation, Cognition, Memory, safety-profile, WorldNorms or runtime-instance fields. Descriptive possible effects and trigger hooks never confirm outcomes.

Generated templates can be instantiated multiple times with distinct identities. Initial goals and mechanisms enter canonical initialization only via `ContentInstantiator`; later decisions remain driven by each owner's authorized Percepts and cognition, and every confirmed change still requires Resolution/EventFactory/EventProcessor. Neither template IDs nor content order select behavior. The current parser supports only the installed door and passage environment mechanism adapters; these are causal implementation limits, not a fixed action vocabulary.

WorldNorms remain a separate structured authority. Phase 14 does not generate or accept world law prose as executable norms. Likewise, generated Scenario entry/exit references are definitions rather than automatic admission or scripted events. Runtime Scenario admission, seed scheduling, dynamic dungeon evolution, full narrative planning and live-model effectiveness evaluation remain separate work.

## Phase 15 — Scenario Runtime Lifecycle

Phase 15 adds a bounded runtime for **already validated and pre-runtime installed** Scenario instances. Each immutable `ScenarioInstance` remains an identity receipt; its lifecycle is a typed `ScenarioRuntimeState` in the existing `WorldState.facts`, initialized as `AVAILABLE` by `ContentInstantiator`. A trusted clock can stamp creation; absent a clock, creation time remains unknown rather than fabricated. Reusing one template produces independent instance identities and state. No second scenario world, EventHistory or cognition store is introduced.

The lifecycle is `AVAILABLE → ENTERING → ACTIVE → EXITING → COMPLETED`, with `ACTIVE → ABORTED` for a bounded abort. `ScenarioEntryProposal` and `ScenarioExitProposal` bind the actor, instance and expected revision. The runtime coordinator checks canonical actor registration/location and the applicable entry or exit condition. It then submits controlled system transition Events to `EventProcessor`; the registered handler verifies its in-process authorization, current clock, state revision, actor and transition, and returns a `WorldUpdate`. `WorldState` is changed only by the existing processor. Scenario entry does not teleport an actor; movement and all other objective effects still require their own Resolution. A transition may fail after an earlier one committed; the existing EventHistory recovery semantics apply, with no claim of multi-event atomicity or crash durability. In-process authorization prevents normal application misuse, not hostile code in the same Python process.

Activation exposes only installed typed door/passage entry mechanisms by the existing `environment_state_observed` system Event and shared VisibilityPolicy. The mechanism snapshot is bound to the activation state; if it changes before publication, the delayed publication fails rather than presenting the later state as the entry state. This does not make every Scenario description or EventSeed visible. `ScenarioSeedScheduler` matches only owner-authorized, processor-evidenced Observations while the instance is active, and schedules that Agent's next turn with a bounded, stable order. A Seed is an attention hook: it neither creates an Event nor selects an ActionProposal. Different goals, perception, capabilities and current world conditions continue through Perception → Decision → Attempt → Resolution → Event → Observation. Unsupported methods remain unresolved.

Meaningful Side-Branch validation still occurs at registration; the lifecycle additionally rejects activation when none of an emphasized branch's linked character, installed mechanism or effective seed remains available. This is a structural continuation check, not guaranteed story quality or a forced reward. Normal conflict remains available to Decision/Resolution; Scenario neither imposes peace nor confirms an unsupported conflict result. CWUI consumes future approved projections and must not copy lifecycle authority or receive private cognition. Phase 15 does not add runtime creation of arbitrary new locations/characters, generalized seed causality, durable save/restore, full narrative planning, or unbounded Dungeon evolution.

## Phase 16 — Runtime Content Installation

Phase 16 extends the existing Phase 13–15 chain for **new content while a world is running**: `ContentGenerator/LLM → GenerationProposal → ContentValidator → prepared ContentInstantiator plan → authorized System Event → EventProcessor → canonical WorldState → owner-scoped cognition/AgentRegistry → ready ScenarioInstance`. The same `ContentRegistry`, template models, instance receipts, P0 governance and lifecycle are reused. A generated template is a reusable definition; only an explicit installation request can create an instance. The generator receives no WorldState, EventFactory, installation permit, ResolutionDecision or cognition write access. `source_id` is a bounded audit label, not authentication; the installation record stores a proposal digest instead of raw provider output.

Preparation checks template references, safety, IDs, collisions, actor cognition ownership, environment adapters and source shape without mutation. An installation Event with a private in-process preparation binding asks the existing EventProcessor for one `WorldContentBatch` update. `WorldState.apply_event` checks typed records and all collisions before updating its existing entity, location, environment and fact collections. This is one in-memory world commit, not a second store. The world installation record is first `world_installed`; only after existing cognition Stores and the template registry are populated does a second controlled Event add the `AVAILABLE` Scenario lifecycle state and mark the record `ready`. Runtime Agents are registered at the end under the existing fence-then-registry lock order, holding membership through ready dispatch so another thread using AgentRegistry cannot enumerate the pre-ready batch. Cleanup is limited to registration slots proven absent before this request and still matching its Agents, and only when the exact ready Event is uncommitted and the world record remains pending. A committed ready Event followed by Observation-delivery failure retains Agents, cognition and AVAILABLE state, propagates the error and preserves observations_pending; no world rollback or automatic retry occurs. A failed generator or validator never reaches the first commit. Duplicate template and instance IDs are rejected.

The standard Scenario codec explicitly admits the existing ContentInstallationRecord and WorldContentBatch records with field validation and symmetric decoding. Signed completed-installation checkpoint/restore preserves the exact records and inherited Event attestations; no existing signature purpose, payload fields or snapshot version changes. Template definitions remain host-provided, and this does not reconstruct arbitrary generated registries or lifecycle instance indexes. The two Events and the separate cognition/registry changes are **not a globally atomic or crash-durable transaction**. Failure after the first world commit leaves an explicit `world_installed` record requiring operator-directed recovery; the installation Event must not be replayed to repair it. The current synchronous runtime path is tested; concurrent hosts, durable recovery and live content migration need separate work. `ScenarioLifecycle` still requires an installed ready state before entry. Entry observation uses existing typed mechanisms and VisibilityPolicy; `EventSeed` remains an observation-gated attention hook, never an automatic Event. A new NPC still runs through owner-scoped Perception/Cognition/Decision → Attempt → Resolution → EventFactory/EventProcessor. Door and passage remain the only demonstrated deterministic causal domains; ordinary fictional conflict is permitted and unsupported methods remain unresolved.

Narrative Causal Relevance and Meaningful Side-Branch remain registration and activation constraints for emphasized content, without turning ordinary atmosphere into mandatory Events or forcing a reward. The Phase 16 installer remains the only runtime content installation authority. Its multi-authority failure semantics are unchanged: after the first world batch, a provisioning failure leaves an explicit `world_installed` record for operator-directed recovery; there is no cross-process atomic transaction or automatic replay.

## Proactive World Expansion (runtime-connected minimum slice)

`SimulationRuntime` can now host an explicitly composed `ProactiveContentExpansion`. It receives only the current-tick `ConflictOpportunityCandidate` objects that the same Runtime's owner-scoped scheduler issued, and only after the Agent's produced Event completed EventProcessor dispatch. A finding remains a sourced attention hypothesis, not an objective world conflict or a claim that new content is required. The injected `ContentNeedPolicy` may return no request; the runtime has no unconditional generation step and no default external model. A host that enables expansion supplies both this policy and a factory for the existing `ContentGenerator` abstraction.

For an accepted need, the host policy creates the existing bounded `ContentGenerationRequest`; the generator returns the existing `GenerationProposal`. The existing shared P0 `ContentValidator`, `ContentRegistry`, `ContentInstantiator` and `RuntimeContentInstaller` remain authoritative. One selected ScenarioTemplate is installed per Runtime tick, using a stable ID derived from world and scheduler finding. New instances are registered with the already bound `ScenarioLifecycle` after the installer's ready commit. Existing exact template definitions can be reused for a distinct need; identity collisions with different definitions are rejected. An already-ready instance is not regenerated; a `world_installed` pending instance is reported as `recovery_required` and is never replayed.

The installation record retains the scheduler finding and its typed source references as audit links; these do not authenticate the finding or prove the generated content is semantically relevant. The expander checks object identity against the same Runtime scheduler's current owner/tick result, so a reconstructed candidate DTO cannot trigger installation through this path. No full private CognitionContext or WorldState is passed to the generator by this integration. The host's `ContentNeedPolicy` controls what enters a generation brief; an external Provider must remain explicitly configured under the host's separate data-scope approval. Tests use a local static proposal generator and do not send data externally.

Installed Characters and locations enter the existing WorldState, owner cognition, AgentRegistry and Scenario lifecycle. Scenario entry remains subject to the existing lifecycle proposal and location checks; entry mechanism facts reach Agents only via EventProcessor, VisibilityPolicy and their L1 path. `SimulationRuntime` does not force a newly installed NPC to act in the current tick. The autonomous runner discovers registered Agents on a later round. The current ContentInstantiator still provisions the existing Personality/SelfModel/Goal set for each generated Character; tiered lightweight NPC cognition is not part of this slice.

This is an opt-in Runtime content-admission path, not a global world-needs detector or a live LLM creative system. Current scheduler signals remain owner-local Goal tension or observed candidate/Affordance opportunities. Cross-Agent conflict/relationship discovery, a need-quality policy with live-world-wide context, automatic model service configuration, long-term content lifecycle persistence, and durable recovery remain unimplemented. Phase 16's door/passage adapter limits, ordinary Agent autonomy and EventSeed non-authority are unchanged.

## Future Design / Architecture Direction — Entity State and Open-Ended Causality

This section records an approved direction for extending the existing world and causal architecture. It is **design only**: it does not describe a Phase 17 implementation or expand the currently installed causal domains. Phase 12–16 authority boundaries remain in force.

### Entity State as canonical, typed world state

Future world state should represent entities through their canonical identity and typed, currently confirmed state, with state changes committed only through the established `Resolution → EventFactory → EventProcessor → WorldState` path. Entity state is not a second mutable character or object store. Reusable templates and Scenario instances from Phases 13–16 may define initial structure and compose existing canonical entities, but runtime state belongs to the world instance and must not flow backward into templates or leak between instances.

State descriptions should distinguish confirmed values from unknown or unavailable values. A missing attribute is not evidence that a capability, condition, resource, or effect exists. Proposals and model interpretations may refer to candidate state changes, but only a Resolution-authorized effect applied by EventProcessor can make such a change factual. Stable identity and runtime state are separate: unconsciousness, injury, restraint, death, or another temporary/terminal condition changes relevant state, not the entity's base identity or namespace. An Agent does not become an Object when unconscious, dead, restrained, or otherwise temporarily unable to act. Death may be represented as a terminal state; consciousness and mobility may be represented by domain-appropriate state. This principle does not define an exhaustive state enum.

### State Anti-Enumeration

Future state modeling must not grow by adding a dedicated Entity field for every observed temporary condition. Prefer expressing a runtime change through its **effect, source, and interaction** within an authorized state domain. Stable identity and type remain separate from runtime state; type describes stable identity and eligible initial state slots/capabilities, not every state the Entity might ever enter. Runtime behavior reads and proposes changes only within explicit permissions. A condition such as unconsciousness, fatigue, injury, or restraint does not change Entity type and is not, by itself, a reason to add a one-off field or subtype. A stable domain concept may have a typed field when its semantics and authority warrant one; transient, combined, or causally derived conditions should not be mechanically enumerated. Physical and cognitive/physiological domains retain separate access scopes and the shared trusted fact-commit path. If available evidence cannot establish a state or transition, preserve unknown/unresolved rather than infer it.

### Open natural-language action representation

The long-term action representation is open-ended and semantic, not a closed action-type menu. An interpreted attempt may express an actor, predicate, arguments or referenced entities, method, constraints, preconditions, ordered or conditional steps, and uncertainty. These fields describe what the actor is attempting; they do not assert that the predicate is true or that an outcome occurred. ActionProposal and Attempt therefore remain distinct from objective Entity State and confirmed Events.

The future language-model interpreter's role is compilation from natural-language input to a language-independent structured Attempt proposal. Argument and object grounding must use the acting character's owner-authorized cognitive view and trusted references available to that character. The interpreter must not give the character a full WorldState view to resolve references. If a referent or required argument is ambiguous, unknown, or not available to that character, preserve that uncertainty and request clarification or leave the attempt unresolved; do not guess an identity or import hidden world facts. A language model may propose an interpretation, but cannot establish a referent, capability, world condition, or effect as fact, modify WorldState, create an Event, or authorize a Resolution.

The target-address convention is `object:{id}` for an objective target and `agent:{id}` for an agent reference. A namespace is addressing and adjudication-routing information, not the runtime entity's type, an action category, permission, or proof that the target exists. The current `InteractionReference` parser and Resolution entry implement only a narrow part of this convention: `object:{id}` may address an existing typed environment mechanism, while `agent:{id}` remains unresolved because no governed subject-target causal policy is installed. Historical bare references remain explicit object-address compatibility, including legacy IDs containing colons. A temporary condition never changes a reference namespace. `Attempt.target_refs` is still open text and does not itself ground or authorize any target; full observer-scoped grounding remains future work.

The structured action frame may be described as subject/actor + predicate/intent + target/object + optional parameters/modifiers and contextual constraints/supplementary information. This is an engineering abstraction for language-independent Attempt data, not a claim that all natural languages follow one universal grammatical structure. Critical semantics must not depend on a particular sentence form being retained. The current Attempt remains the canonical runtime contract; this conceptual frame is not a second Action or Attempt model.

### Stable interaction references and dynamic minimum interaction context

The minimum interactive unit is **not a second stable world entity** or a parallel WorldState. `Entity` and `InteractionReference` continue to provide stable identity/addressing; the minimum unit for one interaction is a transient aggregate bound to a specific immutable `Attempt`, its grounded target references, and a trusted simulation tick. It is assembled on demand from the existing authorities and discarded after use. `Attempt` remains an untrusted proposal; the aggregate neither confirms facts nor grants write authority.

`InteractionStateAggregator` is now used by `MethodBasedResolutionEngine` to assemble the physical `CausalWorldContext` through targeted `WorldState` readers: the acting entity, its current location and capabilities, its owned tool records, and the one addressed typed environment state used by the installed causal domain. The view carries the Attempt fingerprint, target reference, simulation tick, source collection references, and explicit unknown fields. It does not expose or cache full WorldState mappings. Re-aggregation reads the latest canonical state; there is no permanent aggregate or snapshot store. These `source_refs` identify authoritative read locations, not Event IDs. Where an exact addressable slot is read, its separate `WorldStateSlotRead` may carry verified latest-changing-Event provenance; the two references are not interchangeable.

An optional `CognitiveInteractionView` can be assembled only through the existing `AuthorizedStateQuery` for the same Attempt owner and tick. It contains only provenance-checked ObservableFacts already available to that observer, with their Observation/Event IDs; unknown, hidden, unsupported, or over-budget targets remain unknown. This view is not the character's full private cognition. Beliefs, Goals, Memories, Emotion, and SelfModel remain available only through the established owner-scoped `DecisionContext`/CognitionContext path; they are not mixed into the physical causal view. No cognitive/physiological Resolution policy currently consumes or mutates those records.

The aggregate is read-only and has no Event, WorldState, EventHistory, or cognition write methods. It is bound to the exact Attempt content and simulation tick and is not reused for another Attempt. The installed deterministic causal domains still support only typed door operation and known passage traversal; `agent:` targets and unsupported states remain unresolved. Model suggestions cannot choose targets, authorize queries, or turn missing evidence into a fact. This is a bounded aggregation foundation, not a universal state system, target-grounding service, or general physical/cognitive engine.

This is the current minimum interaction unit: an Attempt-bound, temporary set
of relevant state and evidence, not an Entity, persistent Store, or complete
WorldState copy. It is assembled on demand for the current interaction and
simulation time, with identity, relations, permissions, provenance, and
unknowns kept explicit. Physical and cognitive domains may reuse this
organization, but retain separate state ownership, adjudication rules, and
governed update paths. LLMs may propose relevant state, conditions, or
candidate changes; code independently verifies grounding, authorization,
source, binding, and supported transitions. Missing trusted state or an
installed adjudication contract remains unresolved; free text is never a
WorldUpdate. Event Tree assumptions remain isolated from real WorldState,
EventHistory, and actual cognition; current Event Tree is candidate exploration
only and has no hypothetical state store.

Current limitations: only typed door and passage targets have deterministic objective causal policies; `agent:` targets and other objects remain unresolved. Legacy bare IDs address objective environment records only. No generic Entity-state effect schema, agent-target adjudication, dynamic LLM state-query loop or universal interaction engine is implied by this narrow repair.

### Output Anti-Enumeration

World facts, causal results, and authorized Observations are structured data, not prose. Presentation consumes those permitted structured results and expresses them for the current viewpoint; a future LLM may translate them into natural language within the existing factual and visibility constraints. Natural-language output never becomes a World Fact by being generated, and Presentation cannot feed its wording back as a Resolution result. Do not add a new fixed text template for every new world circumstance. The same authorized structured result may receive different wording according to observer, context, and narrative purpose, while every expression remains grounded in that result. This is a design principle, not an implementation of a general LLM narrator; the current Composer remains a narrow, deterministic prototype.

### Separate physical and cognitive/physiological causality

Future causal reasoning should distinguish two related **causal domains**, without creating two independent world simulators or large standalone engines:

- **Physical causal domain:** reads authorized objective state and proposes transitions only for its permitted objective state slots, potentially including position, containment, object/door state, structural integrity, movement consequences, physical damage, and environmental consequences.
- **Cognitive/physiological causal domain:** reads only authorized subject-scoped evidence and proposes transitions only for explicitly governed subject-internal or physiological state slots, potentially including consciousness, pain response, fear, attention, arousal, emotion, motivation, and physiological response.

These examples are not a complete state enum or implemented feature list. A causal domain is a bounded state reader and transition proposer, not an action taxonomy, an independent world writer, or a mandate to create a dedicated engine subsystem. Future causal reasoning must keep objective physical changes separate from private cognitive and physiological changes. Character cognition continues to change only through owner-scoped Perception/Cognition and existing proposal-validation-application governance. A future physiological domain, if introduced, requires its own explicit state semantics, evidence, and authorized update contract; it must not be smuggled into physical effects or inferred from narrative prose. Neither domain may read or propose writes outside its authorized state-slot set. No generic cognitive or physiological causal authority is established by this design record.

Both domains only contribute evidence-bounded proposals to the existing shared adjudication path. All objective effects continue through the single trusted `Resolution → EventFactory → EventProcessor → WorldState` chain; no domain directly commits an effect. Resolution may not directly decide an NPC's belief, emotion, goal, interpretation, or voluntary response. Those remain the NPC's own cognitive and decision outcomes. If an effect cannot be supported by an implemented policy and sufficient trusted state, Resolution remains unresolved.

### Temporary conditions and derived state

Temporary conditions should be modeled as explicit, time-bounded state transitions or as conditions derived from canonical state and trusted simulation time, according to the domain's semantics. They must not be represented by presentation-only narration or by silently mutating a reusable template. Creation, progression, expiration, and removal require a defined authority and observable history where they change objective world state. Missing or untrusted time must not be replaced with an assumed duration. Whether a particular condition is stored as a canonical timed fact or derived on read remains a domain-specific design decision; this record does not establish a universal status-effect framework.

### Combat as a causal stress case, not an action taxonomy

Combat is a useful stress case for testing open predicates, grounded arguments, capabilities, resources, time, competing actors, and consequences. It is not a requirement to create an exhaustive `attack/defend/dodge/...` action family or special world operation for each verb. For example, a future attempt to push someone down would be adjudicated from actor capability, positions, target state, method, resources, and environmental constraints, then express any supported result as changes to relevant state slots—not as an assumed `knock_down` operation. “Attack” is an attempted predicate, not a confirmed outcome. The current deterministic production domains remain typed door operation and known passage traversal. Unsupported combat, social, physiological, or other causal methods remain unresolved unless a separately designed and tested domain policy can adjudicate them from trusted evidence.

This state-transition approach is intended to reduce accumulating per-action `if/else` logic: new methods can be interpreted as open predicates and assessed against shared, typed evidence and domain rules. It does not eliminate the need for explicit domain policies, nor allow an unknown predicate/effect to pass without evidence.

### Compatibility with autonomous and reusable-content architecture

Any future open-causality extension must preserve the production loop `Perception → Decision → Attempt → Resolution → Event → Observation`. Scenario structure, EventSeeds, reusable templates, content provenance, entity IDs, registration order, and turn number may expose affordances or wake eligible cognition; none may prescribe an NPC's next action or convert a seed into an Event. Each Agent reasons from its own authorized perceptions, goals, memory, beliefs, self-model, emotion, and motivation. Shared objective state is consulted by Resolution only within the evidence needed for the current attempt; it is not copied wholesale into an Agent's private decision context.

New reusable content can define typed initial structures and candidate mechanisms, but runtime instances receive independent state and identity. Installing or changing runtime content remains subject to the approved content installation and event boundaries. Presentation can describe only authorized, confirmed and viewpoint-visible information; it cannot create entities, predicates, outcomes, or causal links.

### Explicitly not implemented by this design record

This direction does not implement physical or cognitive/physiological causal domains beyond currently documented policies, a full Physics/Cognition/Physiology/Combat engine, a fully open natural-language action system, or a universal `Predicate → Consequence` Resolution mechanism. Argument grounding across ambiguous or underspecified references remains incomplete. A general authority classification for arbitrary state predicates and effects is still to be designed. Social causality and complex physical or physiological domains require independent contracts, evidence rules, policies, and tests. No production capability beyond the currently documented door and passage domains should be inferred from this future direction.

### Host-bound player action to CWUI vertical slice (implemented narrow path)

A trusted host may compose one `PlayerActionService` from the canonical `RuntimeContext`, `EventProcessor`, `ActionPipeline`, `ActionResolutionFlow` and `ChatOutputGateway`. A roleplay `PlayerSessionBinding` fixes the controlled Agent and recipient; the UI supplies neither identity nor authority. The UI's optional target reference must come from that session's unchanged, authorized Observation. A request flows through the existing safety, ActionProposal/Attempt, Resolution, EventFactory, EventProcessor, Observation and Presentation boundaries. Confirmed results use the fact-backed Presentation channel. An unresolved attempt creates no Event and may return a separately typed, display-only no-result narrative; rejected requests do not enter that channel. An ID-bound in-process request record prevents an ordinary retry from submitting the same attempt twice; it is not durable exactly-once recovery.

**Typed action feedback (narrow implementation):** Installed Resolution policies may attach a closed `ActionResultKind` to the issued result; EventFactory binds its value into the trusted Resolution Event metadata. It is an interpretation of that adjudication, not an independent effect or world fact. After EventProcessor completion, Presentation verifies the recorded Event and processing evidence before issuing a separate `PlayerActionFeedbackMessage` for already-satisfied goals, confirmed failures, or successful results without an authorized visible fact. A successful state change with an authorized Observation continues through the fact-backed channel. The desktop renders these Presentation outputs and uses its task snapshot only for lifecycle status. It never parses the Resolution explanation or player text to infer success. The current installed door policy distinguishes an already-open target; generic unsupported/unresolved attempts remain unresolved. No persistence format changed. There is no tested action-feedback humor system; the no-result narrative prompt's optional tone guidance is not an action-feedback subsystem.

The former CWUI `CognitiveWorldEngineGateway` was a thin optional synchronous adapter for a host-provided service and remains in the preserved source, not the desktop product package. `PlayerActionService.submit_input` can use an explicitly injected or explicitly selected loopback input-understanding provider to classify raw text as an action candidate, unparseable input, read-only observation or a request for a specific missing detail. This is bounded interpretation, not general language understanding or target authority; a proposed target is rechecked against the controlled Agent's authorized Observations before entering the ordinary action path. The desktop host connects this service through `PlayerInputTaskCoordinator` and reads its authorized Presentation output as thin display entries; the Qt thread polls task status and does not run the Provider. A separate signed desktop save/list/cold-resume path is now implemented. NPC dialogue UI and arbitrary causal methods remain outside this slice. The installed deterministic door policy covers bounded offered methods and returns unresolved for unsupported or purely result-claim wording.

### No-result narrative fallback (implemented narrow path)

`PlayerActionService` fixes `NoResultState(UNRESOLVED_ATTEMPT)` only after `ActionResolutionFlow` returns no confirmed Event and binds it to the exact request fingerprint. An explicitly injected `NarrativeFallbackProvider` may then generate bounded, context-specific wording and separately review it for unsupported result claims. The optional `OllamaNarrativeFallbackProvider` uses the existing loopback-only transport and is never selected implicitly. Generation and review are limited to two attempts; absent, failed, malformed, rejected, or unsafe output produces no narrative and returns a non-text `clarify_or_retry` recovery action. Internal diagnostics retain stable failure codes and exception types, not exception messages in player output.

The provider receives only the no-result code and the player's own bounded intent/method text; for an unparseable input it may receive that same player's bounded raw text as untrusted content. It receives no WorldState, EventProcessor, EventHistory, ObservationStore, cognition Store, action executor, or write capability. `NoResultNarrativeMessage` has no Event or fact references, uses a distinct gateway method and is never accepted by the fact-backed `send(ValidatedMessageBatch)` path. The normal Presentation safety gate still applies. Replayed request IDs return the stored outcome and do not repeat generation or delivery. This is an application-level side-effect boundary; it is not a sandbox against hostile same-process code.

### Raw input classification and clarification (D3.3.1 narrow slice)

`PlayerActionService.submit_input` accepts a bounded host-session request and screens the raw proposal through shared Safety before delegating interpretation to an explicitly configured provider. The closed `PlayerInputAssessment` result distinguishes `UNPARSEABLE`, `CLARIFICATION_REQUIRED`, and `ACTION`; provider failure is `reasoning_unavailable`, not an invented unparseable result. An unparseable result cannot carry intent, method, target, or guessed clarification data. A clarification result must identify a necessary missing field and provide a context-specific question. It creates no `ActionProposal` or Attempt. `PlayerClarificationMessage` is receipt-bound to the trusted no-result state and delivered through its own gateway channel, separate from fact messages and literary fallback.

Only a typed ACTION candidate proceeds to the existing Safety → ActionProposal/Attempt → Resolution → EventFactory → EventProcessor path. Host-authorized Observation targets are rechecked; model output is not permission. A follow-up may resume the original request only through a bounded, service-owned pending interaction. The follow-up must identify a permitted answer, remain in the same player session and Runtime session/generation, and recheck current authorized Observations and the ordinary action boundary before execution. A new independent request, cancellation, expiry, world switch or restore invalidates the pending interaction. Pending interactions are process-local and are not saved. No-result statuses and clarification text do not write WorldState, EventHistory, Observation, Memory, Belief, Goal, trust, or relationship state. Provider absence/failure returns a non-text recovery signal; the optional Ollama interpreter is bounded, loopback-only, and explicitly selected. Model-generated wording remains fallible: the separate display channel removes world-write capability, while Presentation safety and bounded schemas reduce misleading output but do not prove arbitrary natural-language factuality. The slice does not implement universal conversational repair, persistent request transactions, or production CWUI rendering.

**Approved ANCHOR-M2-01 interaction contract:** Input understanding receives request-scoped candidate handles with descriptions drawn solely from currently authorized, provenance-checked Observations and verified player-visible content metadata. A handle maps to a canonical object only inside the player service; model output supplies no object authority. An absent or ambiguous candidate remains unresolved. Read-only inspection obtains current authorized facts and passes them through a separately typed Presentation result. It creates no World Event and never converts model prose into a fact. This is an approved contract, not a claim that the entire interaction loop is implemented or tested.

**Causal-method projection for physical input:** For candidate-based interpretation, each visible target also receives the bounded method phrases exposed by the currently installed typed causal adapter for that observed mechanism kind. The provider must select an exact offered phrase; it cannot invent a method string and thereby expand Resolution support. The player service rechecks the selected candidate and method before constructing the ordinary ActionProposal. These phrases are the input vocabulary of existing Resolution policies, not effects or permissions. Resolution still independently checks current typed state, actor position/capability, locks, source reads and Runtime write authority before EventFactory/EventProcessor. Unsupported mechanism kinds offer no executable method. This closes an action-language adapter gap for the currently installed door and passage policies only; it is not general natural-language or physical-mechanism support.

The semantic review is a model-dependent presentation filter, not proof that arbitrary free text is factually grounded; real-model detection quality is not yet validated. The hard guarantee is that this path cannot issue an Event, WorldUpdate, Observation, Memory, Belief, Goal or action proposal. No-result categories other than unresolved player attempts, presence/audibility-qualified NPC reactions, natural-language clarification flows, and CWUI rendering of the separate narrative channel remain outside this slice. A Consumer must preserve the separate channel and never display it as an Event result.

This slice preserves **State Anti-Enumeration**: no new temporary Entity-state field or world writer was added. It also exposes a current **Output Anti-Enumeration** limitation: `MinimalComposer` still renders a small typed fact family deterministically. Its generic environment-state wording is a bounded bridge, not a scalable prose strategy; future translation must remain downstream of authorization and factual validation.

### Direct player speech to an Agent (implemented narrow path)

`PlayerDialogueService` accepts a host-bound roleplay sender and a registered, co-located recipient. It records the delivery as a trusted `dialogue_input` system Event with a no-op WorldState update; the EventProcessor rechecks both participants' location and issues one typed `utterance_delivered` fact and an Observation addressed only to that event-time recipient. The text is evidence that an utterance was delivered, not evidence that statements inside it are true. The recipient's own `CognitiveRuntime` consumes the Observation into its own L1/WorkingMemory. A configured `DialogueInterpretationProvider` may add a bounded, untrusted, turn-local interpretation cue; there is no default Provider or external endpoint.

Only when an explicitly configured interpretation proposes a possible action request does this slice invoke the existing recipient `AgentTurn`/`AgentDecision`/`AgentActionLoop`. The AgentDecision still chooses its own proposal; it receives only that Agent's owner-scoped cognition context. If an Attempt is produced, `Attempt.agent_id` is the NPC actor and the new optional `Attempt.initiator_id` records the original player actor inside the content fingerprint, Resolution snapshot and resulting Event provenance metadata. Effects still require Safety, Resolution, EventFactory and EventProcessor. Ordinary speech does not automatically create a physical Attempt; delivery or unresolved receiver processing is not a refusal, agreement, or world effect.

This player-origin route is a narrow delivery-and-agency seam, not a complete dialogue system. It does not define an NPC reply-to-player contract, general linguistic grounding, a turn-taking protocol, or live-model validation. (The separate NPC-origin v0.1 slice below provides a bounded outgoing utterance candidate, not automatic reply behavior.) A semantic cue is not the NPC's decision. If the model or provider is absent, the utterance is still delivered and L1-consumed, with no proxy action generated by this service.

### NPC-origin autonomous communication (v0.1 narrow path)

`SimulationRuntime` can be given an explicit `NpcCommunicationCandidateProvider`. For each canonical AgentDecision turn it adds at most one bounded, owner-local communication option to the same candidate batch as ordinary actions. The provider sees only the sender's `SituationAssessment` and the identities of currently registered co-located recipients. The existing AgentDecision scoring and selection chooses whether to send; a Goal Conflict finding does not itself create a message. A message draft must cite sender-local references already present in that turn's authorized situation, and delivery rechecks that those references map to trusted Observations the sender actually consumed, that the proposal still matches the selected decision trace, and that the recipient remains registered and co-located.

Only the selected communication candidate reaches `NpcDialogueService`. It requires the original proposal permit, runs the existing action Safety gate, and uses the existing `dialogue_input` EventProcessor handler. That handler emits a zero-WorldUpdate utterance Event, then the ObservationGenerator issues the utterance only to the addressed recipient. The Event's `cause` references the decision Proposal ID; it records the occurrence of speech, not the truth of its contents. Communication itself creates no Attempt or physical Resolution. Runtime records the Event as delivered, and the recipient's next scheduled AgentTurn consumes its own newly issued Observation.

That AgentTurn may use the existing explicitly configured CognitiveReview provider. `build_review_input` marks one new addressed speech Observation and excludes other testimony from independent support. A Belief revision must cite that speech plus a non-social, newly L1-consumed Observation from the recipient; `CognitiveBeliefReview → CognitiveUpdateValidator → CognitiveUpdateApplier → BeliefStore` remains authoritative. Review outcomes are `accept`, `reject`, or `defer`; legacy responses map a revision to accept and no revision to defer. Accept is a subjective revision candidate, never an objective fact; reject/defer do not write. Semantic entailment remains model-dependent and is not certified by source validity. The only end-to-end evidence added here is deterministic synthetic testing with injected candidate/scoring/review policies; no live model quality or general NPC social autonomy is claimed.

There is no durable message inbox. The utterance Event is part of EventHistory, while Observations and WorkingMemory are not in the supported save snapshot; restoration therefore does not promise replay or continuity of pending NPC speech. No relationship/consent state, Goal update, Personality change, automatic reply, or generic social Resolution is introduced.

### Bounded owner-visible state query (current local foundation)

`AuthorizedStateQuery` reads only unchanged typed facts in the current actor's provenance-checked Observations, cross-checking the trusted Event and EventProcessor evidence, event-time VisibilityPolicy decision, requested Attempt target, and simulation tick. A per-Attempt `AuthorizedQuerySession` limits queries and fact count. Hidden, unknown, and unsupported agent targets yield no evidence. It never reads the whole WorldState or writes any Store. Query proposals and cited-fact analyses have closed, bounded schemas. The live OpenAI-compatible query/analysis loop and any incorporation into `MethodBasedResolutionEngine` are **not implemented**; no model query grants state access or confirms effects. Existing deterministic causal adjudication remains authoritative.

### Candidate evidence review integration (local, optional)

The existing `AgentDecision` pipeline generates bounded `ActionCandidate` records, evaluates them through an injectable evaluation policy, performs bounded review, selects one, and emits `ActionProposal`. An explicitly injected `EvidenceAwareEvaluationPolicy` reuses that evaluation seam: for each targeted candidate it builds an unsubmitted Attempt snapshot, accepts a bounded query proposal from a local host adapter, reads only that owner's authorized Observation evidence through `AuthorizedQuerySession`, verifies each returned fact ID was actually consumed into this turn's L1 situation, and parses a citation-checked analysis before making a small, bounded subjective score/uncertainty adjustment. This is candidate evaluation only; it does not confirm an effect, submit an Event, or change the deterministic Resolution policies. No external model transport is registered for this policy. A bare `AgentDecision` retains its deterministic evaluation policy unless a caller supplies an evidence-aware policy. In the canonical `SimulationRuntime` Agent-turn path, Runtime assembles a fresh owner/tick-bound `EvidenceAwareEvaluationPolicy` around the existing base policy and uses the deterministic local provider when neither the Runtime nor an existing evidence-aware policy supplies a provider. This local Runtime assembly does not configure an external model transport; see the Runtime assembly section below.

The current Event Tree slice is a bounded **candidate-exploration tree**, not a simulated future world. `EventTreeExplorer` consumes the canonical AgentDecision trace, retains candidate/parent/source/evaluation links, expands only up to a fixed per-turn budget, and records the remaining candidate IDs as pruned. A branch is an alternative proposed action with subjective evaluation and uncertainty; it has no predicted or confirmed effect. `SimulationRuntime` stores the immutable snapshot only in its developer-facing `AgentRuntimeTurnRecord`. The tree does not select an action, call Resolution, update cognition, create an Event, or mutate WorldState/EventHistory. This is the first production-connected Event Tree capability, but it is not continuous branch-state simulation, outcome propagation, or a general planning system. `EventSeed` remains an observation-gated attention opportunity, not a tree branch or Event.

`EventTreeBranchProposalProvider` is an optional, explicit dependency-injection boundary. It receives a bounded owner-scoped proposal context and returns existing `ActionCandidate` values; programmatic checks bind owner, target, goal, evidence references, uniqueness, and remaining branch budget. Provider-created branches remain unassessed hypotheses and cannot affect the already selected ActionProposal. No provider is configured by `SimulationRuntime`, no external endpoint is selected, and no real LLM branch proposal or evaluation is claimed. A future model path must reuse the current candidate validation/evaluation policies and the approved local/host data boundary before it can influence a decision.

### Runtime assembly of candidate evidence review

`SimulationRuntime` now binds a fresh `EvidenceAwareEvaluationPolicy` for each canonical `AgentDecision` turn, using that Agent's `CognitionContext`, the existing RuntimeContext and current SimulationClock tick. The shared AgentDecision is not mutated or left bound to another owner's query service. The default review provider is deterministic and local; a trusted host can supply a local adapter through `SimulationRuntime.evidence_review_provider`. Existing injected base evaluation policies remain in use, and an already configured evidence policy is unwrapped before turn binding. This is a candidate scoring/uncertainty input, not Safety, Resolution or Event authority. Production runner tests exercise Observation → L1 → bounded query → candidate score → ActionProposal → existing Resolution/EventProcessor. The candidate-only Event Tree snapshot is attached to runtime diagnostics and has no authority in this chain. No network evidence provider or Event Tree proposal provider is configured or approved.

### Event Tree minimum vertical slice (implemented, candidate exploration only)

The tree root is bound to the current proposal, owner and trusted Runtime tick; each materialized child references one existing evaluated candidate and its previously validated source references. Candidate score/factors are retained solely as the decision's subjective assessment, not as event probability or causal effect. Expansion is lazy, stable by score then candidate ID, and bounded to four branches per Agent turn. Pruned alternatives retain parent, source and reason. Each node records whether it remains unexplored, was expanded, was pruned by a budget, or was blocked by provider failure; newly proposed children remain unassessed. The optional proposal-provider seam accepts only existing `ActionCandidate` records, checks the full batch before materializing it, deduplicates equivalent alternatives, and has fixed per-node and per-tree call/output limits. It checks the current owner's candidate-derived goals, targets, and evidence references; such branches cannot replace the selected proposal. Runtime additionally checks linked Conflict & Opportunity finding IDs against findings issued for this owner and tick, without treating those findings as objective facts.

This implementation provides traceable alternative-action exploration and bounded pruning. It does **not** contain isolated branch WorldState snapshots, hypothetical EventHistory, continuous causal simulation, effects propagation, value backup, or Event Tree persistence. Resolution output/effects cannot safely support serial speculative application today; no EventProcessor-and-rollback simulation is allowed. Actual action execution remains exclusively on the established Safety → Attempt → Resolution → EventFactory → EventProcessor → WorldState path.

The same bounded snapshot can inform the separately authorized “灵光一闪” backend projection: only current, same-owner branches backed by player-visible Event evidence and targets contribute reduced attention metadata. Private branch language is never directly projected. The UI trigger and display remain unimplemented; a tree branch cannot itself create an Attempt or Event.

### Conflict & Opportunity Scheduler minimum production slice

`ConflictOpportunityScheduler` runs inside the canonical `SimulationRuntime` AgentDecision assembly after the current owner's immutable `SituationAssessment` and bounded `ActionCandidate` batch exist. Its owner-local rules consume no shared/global WorldState and no other Agent's cognition. They recognize subjective goal tensions already supplied by the current Motivation assessment and opportunities where an existing candidate, its Goal, its target, and the candidate-cited owner Percept source align with a currently observed affordance. These are attention/evaluation hypotheses, not objective world conflicts or guaranteed outcomes; each carries typed source references and uncertainty. An absent observation or source cannot create an opportunity.

The Runtime also has a bounded system-level Cross-Agent Goal projection. It reads only active Goals linked to each registered owner's `CognitionContext`, extracts explicit typed `GoalResourceDemand` claims, grounds exact `object:{id}` references to current WorldState Entity identity, and verifies the resource identity slot read and its origin. The projection omits Goal prose, priority, and all private cognition. The Scheduler distinguishes matching exclusive-use/scope requirements (`supported_conflict`), incomplete exclusivity/scope (`potential_conflict`), and a shared target without an exclusive constraint (`shared_target_only`). This verifies only declared Goal requirements over a grounded resource; no generic capacity/possession model is present. Owner-facing findings contain only the recipient's own Goal identity and opaque source/revision digests and explicitly remain system-level attention, not an observation or proof that the recipient knows another Goal. They can influence only existing linked-candidate bounded relevance and diagnostics. They cannot decide, create an action, or alter world/cognition. Their de-duplication/lifecycle is process-local and is not save/restore safe.

Findings are bounded and process-local, keyed by owner and stable issue identity, updated across repeated ticks, and marked dormant after bounded missed evaluations. The existing `DeterministicActionEvaluationPolicy` can add a small bounded relevance factor to candidates explicitly linked to a finding. `ActionProposal.decision_trace` and candidate-only Event Tree branches retain finding IDs for diagnostics. The scheduler cannot create candidates, force an action, change an already-issued proposal, write cognition/world state, or create Events. Runtime exposes findings only in developer turn diagnostics, not player Presentation.

An optional `ConflictOpportunityAnalysisProvider` is a host-injected contract, disabled by default. It receives a narrow projection of owner-authorized observed facts, owner Goals, affordances and current candidates; it does not receive WorldState, memory content, beliefs, emotions, or another Agent's context. Program validation restricts output to current owner Goals, targets, candidates and cited observation sources; provider findings are always marked as unverified interpretations. No external provider is selected or called automatically. The current slice does not discover global cross-Agent resource/relationship conflicts, preserve lifecycle across process restarts, or proactively create/install content. Reusable character/scene expansion remains a separate future capability described in `DEVELOPMENT_ROADMAP.md`.

### Social causality design: persuasion and cross-Agent goal conflict

Two future routes share the existing trusted dialogue, owner-scoped cognition,
decision, scheduler, and Event boundaries. Persuasion begins with a delivered
utterance and the recipient's L1 consumption. The recipient, using only its
authorized evidence and own prior cognition, decides whether to reject,
clarify, remain uncertain, or propose a governed Belief/Goal change. Speech
delivery proves only that speech occurred; it does not prove the claim or the
recipient's acceptance. Cross-Agent Goal Conflict is a bounded, trusted
system-level comparison of grounded Goal demands and verified resource
constraints. Its finding remains an internal attention hypothesis; each Agent
receives only an owner-authorized projection and independently chooses a
response. Neither route gives a model, sender, or scheduler cognition or world
write authority. Objective relationship changes require a separately
installed Resolution/EventProcessor policy; ordinary conflict remains
available to autonomous decision. Both routes must reject stale work after a
timeline restore once Context Freeze and Timeline Generation exist. The
player-to-NPC existing-Belief persuasion slice is **IMPLEMENTED in process /
semantic quality NOT VALIDATED**: explicitly injected review follows the
recipient's newly consumed L1 speech and independently authorized objective
observations; only the existing cognition validator/applier updates that
recipient's canonical Belief. Speech does not prove its own claim. Goal
persuasion, Cross-Agent Goal Conflict and restore fencing remain **DESIGN /
NOT IMPLEMENTED**; owner-local Scheduler and opt-in review are narrower
production slices. Detailed
contracts, gaps, and acceptance tests are in
[SOCIAL_CAUSAL_DESIGN.md](SOCIAL_CAUSAL_DESIGN.md).

### NPC response and bidirectional dialogue slice

The host-bound player's utterance is a trusted delivery Event, not a true claim about the world. It becomes a recipient-only Observation and enters that NPC's L1. Optional semantic interpretation proposes meaning; it does not decide the NPC response. A host may explicitly inject a response-candidate provider, or select the loopback-only Ollama adapter with `COGNITIVEWORLD_DIALOGUE_PROVIDER=ollama` and an explicit model name. The adapter is instantiated during service construction and makes no request until a dialogue turn. It receives only the recipient's bounded SituationAssessment, the current inbound-event fact, and allowed target references; it never receives WorldState or another Agent's cognition. Existing `AgentTurn` assembles the same frozen owner-scoped cognition and `AgentDecision` performs its existing candidate evaluation/review/selection. The model cannot provide scores, owner/source authority, arbitrary targets, or a final decision. The selected response semantics remain separate from natural-language expression, action execution, and delivery. Only an NPC-selected acceptance enters the existing Safety → Attempt → Resolution chain; refusal, clarification and ordinary replies create no physical Attempt. An undecided NPC need not speak.

An actual spoken response is recorded by the existing SystemEventFactory/EventProcessor as an utterance occurrence with no objective state change. Its addressed Observation reaches the original host-resolved player view through the existing Presentation validator and ChatOutputGateway. The NPC's assertions are not promoted to WorldState facts. The selected model-proposed semantic content is delivered unchanged; a separate wording adapter cannot introduce new propositions. `OllamaDialogueResponseCandidateProvider` uses the OpenAI-compatible chat-completions shape over a direct socket pinned to a validated loopback address, rejects non-loopback URLs and redirects, and has bounded input/output and timeout settings. Selection is explicit through environment configuration; there is no automatic cloud fallback. A live local integration has been exercised with a synthetic exchange, but this does not establish general semantic quality or automatic disclosure detection. Delivery retry reuses the recorded reply Event and does not repeat the world processing chain. No second EventHistory, dialogue cognition Store, generic social Resolution, or external endpoint has been added. The in-memory retry protection is not crash recovery or an external transport exactly-once guarantee.
# Unified cognitive snapshot (implemented staging slice)

`CognitiveStateSnapshot` v3 provides the current versioned capture and isolated reconstruction boundary for the supported canonical cognition stores: BeliefStore, GoalStore, SelfModelStore, MemoryStore, CognitionContainer-owned Emotion state, and PersonalityStore. Its v2 reader preserves the original canonical Memory/v1 encoding and signature purpose. Capture derives its expected Agent/Character manifest from `RuntimeContext.agent_registry`, then requires exact matching canonical CognitionContexts. It holds the RuntimeWriteFence snapshot scope and the AgentRegistry membership snapshot scope while collecting the manifest, links, tick, and six Stores. Store commits already using the RuntimeWriteFence cannot interleave; AgentRegistry `register`/`remove` operations cannot interleave while its own snapshot scope is held. These are coordinated in-process locks, not a global transaction for direct private-field mutation, custom callbacks, or cross-process writers.

Governed Belief, Goal, SelfModel and Emotion updates now retain a separately registered construction permit. Validator issuance keeps a private record binding the exact candidate and a detached content snapshot; changing or copying the returned result does not alter that record. Applier and canonical Store boundaries recheck the registered origin under the RuntimeWriteFence. Replacing a candidate's public permit or pairing a cloned candidate with an old result does not transfer authority across restore generations. This preserves the existing owner, source and stale-state governance; it does not authenticate arbitrary same-process code or make cognitive proposals durable restore records.

The snapshot records the runtime session, captured Restore Generation, caller-supplied timeline identity, simulation tick, Agent/Character roster links, per-store owner coverage, and canonical-content digests. These digests are content versions, not monotonic store revisions. Source references are retained; an Event reference marked present means only that the supplied canonical EventHistory contains that ID. It does not by itself prove EventProcessor authenticity or semantic support. The optional `PersistenceTrust` signature is verified only against a host-injected verifier. No production trust root is configured, so a plain digest is integrity detection, not signer authenticity or trusted historical truth.

Validation and reconstruction happen in unpublished isolated cognition and memory objects. Unsupported values, missing linked state, invalid owners, source-reference failures, manifest/context mismatches, and unsupported schema versions fail closed. The snapshot records both the Runtime registry manifest and captured links. Isolated reconstruction additionally requires an independently supplied expected Agent manifest from the trusted host; an embedded unsigned manifest cannot prove its own completeness. AgentRegistry uses a membership lock separate from RuntimeWriteFence; direct private `_agents` mutation can bypass it. WorkingMemory, Observation/Percept inputs, DecisionContext, proposals/traces, provider cursors, and diagnostic scheduler/Event Tree state are explicitly excluded. No active Runtime state is switched or modified. A timeline ID in the cognition snapshot is metadata, while signed EventHistory and fork manifests provide the narrower branch-lineage contract. An isolated staged Runtime reconstruction factory and a narrow RestoreCoordinator publication path are available. Cross-process task isolation and full recovery remain future work.


### Timeline-aware EventHistory and Runtime recovery boundary

Signed Event processing credentials v2 bind new commits to their immutable owning Timeline. Persisted EventHistory lineage v1 represents a child through a signed fork/checkpoint reference, an immutable verified parent prefix, and a child-local suffix. Each local event is checked against its timeline and predecessor; legacy credentials without Timeline ownership are not upgraded.

IsolatedRuntimeReconstructionFactory reconstructs a staged Runtime from verified snapshot components and an explicitly host-assembled dependency set. RestoreCoordinator supplies a narrow in-process freeze, generation invalidation, final staged-state revalidation, and single ActiveRuntimeSlot publication path. SaveManager manages supported save slots, signed catalog/resource dependencies, and cooperating same-directory process leases.

These capabilities are implemented slices, not a complete application restore guarantee. Scheduler queues, provider work, transient Observation/WorkingMemory, and host configuration are not all persisted. Same-process code outside the fence and registry coordination is not sandboxed; cross-host locking and power-loss durability are not established. See the later reconstruction, activation and SaveManager sections for exact boundaries.

## Isolated Runtime Reconstruction — staged only

`runtime.reconstruction.IsolatedRuntimeReconstructionFactory` now re-verifies the signed WorldState checkpoint, CognitiveStateSnapshot, bundle manifest, EventHistory lineage and TimelineForkManifest from their serialized inputs. It then creates a child EventHistory whose parent prefix is frozen at the verified checkpoint, creates a fresh clock and a new permanently staged-only RuntimeWriteFence, and asks an explicit host assembler to build the executable Runtime around those isolated objects. Cross-component validation checks the exact Agent/Character roster, six canonical cognition stores through owner-scoped CognitionContexts, EventProcessor bindings, ActionLoop bindings, safety, schedules and provider-discovery policy.

The result is `StagedRuntime(status="staged_not_active")`: stopped, write-frozen, and unable to be unfrozen through the current RuntimeWriteFence API. This is a validated staged assembly, not activation, publication, or a live restore. The factory does not reuse an old Runtime and does not start background work. The host assembler remains trusted code; its dependency declaration records provenance but is not itself a cryptographic proof.

Snapshot-backed dependencies are WorldState, EventHistory prefix, and Belief/Goal/SelfModel/Memory/Emotion/Personality. The clock is rebuilt at the checkpoint tick; the child EventHistory is reconstructed from the verified fork. Character definitions and RuntimeAgent metadata, pending Agent/Event schedules, EventHandler registrations, AgentDecision policy, AgentActionLoop configuration, CognitionContext construction, Safety configuration, Observation delivery policy, providers, player session, and optional content services must be explicitly rebuilt or explicitly disabled where permitted. Missing declarations and unsupported required dependencies fail closed. Observation records, WorkingMemory, DecisionContext, traces, Event Tree diagnostics, scheduler diagnostics, and provider tasks are not restored by these snapshots.

Ambient Cognitive Review provider discovery is disabled for staged construction. Existing callers retain the previous environment-discovery behavior by default. The RestoreCoordinator provides a separately reviewed in-process publication/activation boundary for a staged runtime. Persistent event ancestry is revalidated before activation. Existing end-to-end tests cover a narrow synthetic SaveManager → staged reconstruction → RestoreCoordinator → continued AgentTurn/Event path. This does not restore arbitrary host configuration or scheduler queues, implement timeline deletion, or establish all-filesystem crash durability.

Strict reconstruction uses `SimulationRuntime(strict_dependency_binding=True)` to reject mismatched EventProcessor and ActionLoop dependencies instead of applying the legacy compatibility rebinding behavior. `allow_environment_provider_discovery=False` prevents staged construction from resolving an ambient Cognitive Review endpoint; model providers must be host-injected or explicitly disabled. These flags do not alter existing Runtime defaults.


The reconstruction entry point also requires the currently active `SimulationRuntime` solely as a forbidden-alias set. The host assembler never receives that Runtime. After assembly, mutable Runtime authorities, nested EventProcessor handlers, ActionLoop/Resolution components, schedulers, registry, safety, providers and other directly held services are checked for identity overlap. Where the active Runtime exposes cognition contexts, its actual canonical CognitionContainer and MemoryStore are also checked against the staged stores. This is an object-identity guard, not protection against malicious host assembler code that mutates captured external objects.


## RestoreCoordinator — controlled activation boundary

ActiveRuntimeSlot initialization qualification is governed only by its private `_initialization` state and exact owner token. `_initialization_failures` is auxiliary diagnostic evidence, not lifecycle authority. Normal failure evidence is written only by the verified owner while holding the initialization control lock. Failed terminalization does not perform a second non-blocking acquisition or supplement shared evidence: previously saved evidence remains intact, and operation/terminalization exceptions remain observable through the established Python 3.10-compatible propagation chain and original exception identities. Incomplete terminalization remains non-COMPLETE, cannot regain initialization qualification, and is rejected by normal consumers without automatic retry. V1 does not guarantee safety against every arbitrary asynchronous interruption inside Python standard-library lock primitives; this non-goal does not relax application-level owner authorization, lock discipline, state transitions or consumer isolation.

Candidate activation is exclusive per RuntimeWriteFence, including final validation and publication. Same-candidate synchronous nested activation is rejected with PermissionError; different candidates remain independent. The existing RLock and Fence-before-Registry order are retained. A process-local activation token is checked after final callbacks and before lifecycle mutation, without repeating providers or trust checks. Cold Publisher startup cleanup requires the matching failed activation token and no acquired ActiveRuntimeSlot. These tokens are not persisted or restored execution permissions. This finite rule does not close the separate SaveManager Catalog lock-order issue (P0-B/L02).

`runtime.recovery.RestoreCoordinator` is the only supported publisher for a factory-issued `StagedRuntime`. `ActiveRuntimeSlot` provides one synchronized active-reference boundary per host composition. The coordinator serializes requests and re-verifies the original signed bundle, WorldState contents, all six canonical cognition Stores, child EventHistory lineage, assembly bindings, Timeline/tick and checkpoint anchor before freezing the old Runtime. A failed pre-freeze validation leaves the active Runtime untouched.

Freeze and final commits serialize on each RuntimeWriteFence lock. The old fence enters a coordinator-owned frozen state and advances its generation; public unfreeze calls cannot reactivate it during recovery. Once publication succeeds, the old fence is permanently retired, so old Provider results and permits cannot capture a replacement generation. If failure occurs before publication, the coordinator may resume the old Runtime only after the old generation has advanced; previously issued permits remain invalid. If rollback safety is uncertain after old-fence retirement, the slot enters `RECOVERY_REQUIRED` and remains non-writable.

Staged activation is a one-shot coordinator operation. While holding the new fence lock, the coordinator issues a fresh RuntimeSession ID and Restore Generation, starts the already assembled Runtime without launching background services, retires the old fence, and publishes the single active pointer. New writes cannot capture on the new fence until publication finishes. The normal production EventProcessor, cognitive Store and Memory commits remain the final write boundaries under that fence.

ARCH-004 closes the validated-stage publication window: the host pre-publication hook runs before the final check. The coordinator holds the staged AgentRegistry membership lock and staged RuntimeWriteFence lock while rechecking signed inputs, WorldState, six cognition Stores, EventHistory lineage, clock, Timeline, owner roster and dependency aliases. It checks again after `start()` and immediately before the active-pointer swap; the only accepted WorldState difference caused by `start()` is sealing initialization. A changed staged invariant fails closed in `RECOVERY_REQUIRED`, leaving the old slot reference and both writers closed. Ordinary pre-publication hook exceptions without detected integrity changes retain the prior safe-resume behavior with a new old generation. This remains an in-process boundary for fence-governed writes and registry membership; arbitrary same-process private mutation or custom components outside the fence are not sandboxed.

This is an in-process coordination contract, not a process-wide sandbox: hosts must route active Runtime access through `ActiveRuntimeSlot`, and arbitrary same-process code can still mutate private fields or retain unrelated custom callbacks. SaveManager coordinates its catalog and immutable snapshot resources, but does not persist scheduler state, provide autonomous task cancellation, complete Context Freeze, or cross-process stale-task fencing. The phase does not claim fault-tolerant recovery from every process termination or power-loss scenario.

## SaveManager and Save Lifecycle — backend slice

`runtime.save_manager.SaveManager` captures the canonical WorldState checkpoint,
six-store CognitiveStateSnapshot, EventHistory lineage, and signed
SnapshotBundleManifest under the RuntimeWriteFence and AgentRegistry snapshot
scopes. It also captures the Runtime-owned BehaviorFeedback history as a
versioned signed bundle component; feedback conditions are re-resolved through
the trusted observations bound by each committed failure Event. It stores
immutable content-addressed blobs and publishes a signed
catalog atomically as the logical slot commit point. Catalog records bind
Save_ID to Timeline_ID, tick, source Runtime session/generation, bundle digest,
Event chain head/IDs, fork checkpoint, and resource identities.

Automatic saves use an explicit retention count (default five) and prune only
automatic entries. Quick save uses one independent replaceable slot. Manual
slots are never pruned automatically and can only be replaced or deleted by an
explicit Save_ID operation. Replacement installs resources before catalog
publication, so pre-commit failure leaves the original slot available. A
prepare/commit journal and content-addressed resource reconciliation handle
interrupted operations at process restart; the signed catalog remains the
commit authority. Dependency counts are rebuilt from catalog references.
Child saves retain the full ancestor resource closure, while a signed
checkpoint index resolves parent histories after a parent slot is removed.
Staged/active runtimes hold signed resource-identity lease manifests in the
save directory and keep separate OS file locks for their lifetimes. The
existing cross-process catalog lock serializes lease publication, catalog
changes, reference reconstruction, and garbage collection. Reclamation
requires no catalog or live locked Runtime lease reference. An OS lock
released by process exit can be reclaimed without time-based expiry;
corrupt or unverifiable lease records fail closed. This protects cooperating
local processes using the same directory and trust root, not arbitrary hosts
or power-loss durability.

`load_verified` rechecks catalog signature, blob digests, SnapshotBundle,
WorldState and cognition signatures, owners, EventHistory sources, tick,
Timeline and fork lineage. `stage_restore` creates only a frozen
StagedRuntime; it cannot activate or publish it. `RestoreCoordinator` remains
the activation path for in-process parent-to-child restore. First publication
after a cold start instead uses `stage_cold_resume` and `ColdRuntimePublisher`:
the former reuses `load_verified`, repeats signed Bundle and complete
EventHistory verification, and assembles the original saved Timeline with a
fresh staged-only fence and session. The latter rechecks signed and assembled
state under the publication lock before issuing an `ActiveRuntimeSlot`. It
neither invents an active parent nor turns original-Timeline resumption into a
fork. The content host provides an explicit Scenario record allowlist to both
WorldState and Bundle verification; codec selection grants no authority.
Transient Observations are not reconstructed as past observations. Current
authorized mechanism facts are observed anew through EventProcessor after
publication. This process-local protocol does not recover tasks or display
delivery across process crashes.

The synthetic door-domain integration now exercises a real Windows DPAPI key
ring, independent Python subprocess reopening of parent and child saves,
manual deletion with retained shared ancestry, RestoreCoordinator activation,
a resumed AgentTurn, and a signed child Event with a matching WorldState slot
origin. A delayed candidate provider and an old ActionProposal are rejected
after activation. This exercises the supported in-process production chain;
the host still must reassemble policies, observations and schedules explicitly.
The backend does not persist scheduler queues, host policy or provider task
state, delete timelines, or restore a complete running application.
Deterministic journal/concurrency tests do not prove every power-loss or
filesystem durability condition. There is no Save UI or CWUI integration in
CognitiveWorld.

## OpenAI-compatible Provider transport security

Optional OpenAI-compatible Decision and Causal adapters use the shared bounded transport and remain host-injected; this boundary does not select a remote provider or create a default external call. Plain HTTP is accepted only for an IP loopback literal or `localhost` whose resolved addresses are all loopback. The chosen numeric loopback address is pinned for HTTP connections. Other HTTP endpoints are rejected before request transmission. Remote endpoints require HTTPS using standard TLS certificate checks. Redirects are rejected for both transports; there is no HTTP downgrade or alternate remote endpoint fallback. Bearer authorization headers are rejected over HTTP, including loopback HTTP. Provider code does not log API keys or complete request bodies.

A remote Decision request may contain the bounded current-owner view: trusted observed facts, WorkingMemory, retrieved Memory, subjective Beliefs, Goals, SelfModel-derived capabilities and limitations, Personality preferences/values/traits, Emotion levels, motivation/modulation and uncertainty. Direct Causal requests contain bounded Attempt/proposal data and the verified context supplied to that operation. Existing wrappers on the same adapter send their bounded task payloads: Safety sends the submitted SafetyInput and trusted subject context, WorldNorms generation sends its world seed, and content generation sends its creative brief and schema constraints. These are disclosures to the host-configured endpoint. The host must explicitly authorize the destination and decide whether each payload may leave the process. Encryption does not establish provider trust, retention limits, data minimization, or semantic correctness.

## B2 owner-result L1 consumption boundary

The [B2 contract](DATA_CONTRACTS.md#b2-durable-l1-identity-and-instance-bound-proof)
adds an immutable Timeline/owner/Observation default identity and original
acceptance tick for the B1 locked-door result. The same CognitiveRuntime accepts
it under the Runtime fence; a separate v2 system proof follows actual L1, never
delivery. Post-L1 failure freezes writes/capture and halts Runtime; durability
still begins at published checkpoints. Missing historical consumption remains
ambiguous after original-Timeline resume. Verified new forks have independent
scopes. Legacy v1 proofs, sensory access and world-event authority are unchanged;
B3/B4 and independent-instance creation are not enabled.

## L1 utterance consumption evidence v0.1

For a trusted, addressed `utterance_delivered` Observation, the receiver's AgentTurn issues an `L1ConsumptionProof` only after CognitiveRuntime puts its Percept in the owner's WorkingMemory. The issuer checks the process-local receipt, signed source Event, processing evidence, event-time receiver position and fixed visibility rule. It signs a canonical proof body with the existing PersistenceTrust root and commits under the original RuntimeWriteFence permit.

The proof is a reserved system record in the existing MemoryStore with a dedicated write path. Ordinary MemoryDecision/MemoryPersistence cannot create it; CognitionContext excludes it from semantic memory. Unified cognition snapshot capture includes the record and isolated reconstruction checks it against EventHistory lineage and event-time evidence. It creates no Event or WorldState change. CognitiveStateSnapshot v3 now adds explicit Memory schema/provenance encoding while retaining a v2 reader and its original signing purpose; SnapshotBundle v2 remains unchanged because its signed component set and manifest meaning are unchanged and it binds the exact cognition bytes. Old snapshots contain no proof and are not upgraded. In-memory signing is not durable until a published save captures the record. Arbitrary hostile in-process code with access to the trust key remains outside this issuer boundary.

SaveManager acceptance now exercises a real DPAPI key ring across independent Windows interpreters: an L1-issued proof is saved, verified, staged and activated on a child Timeline; a child checkpoint keeps the ancestral proof after the parent save slot is deleted and garbage collection runs. Restoration rechecks the proof against the inherited signed EventHistory rather than replacing its original Timeline identities. The parent checkpoint Timeline may be an ancestor of the active child history. Deterministic tests also serialize proof commit against cognition snapshot capture using the existing write fence. These tests do not establish power-loss atomicity, arbitrary host callback isolation or general social-experience truth.

## NPC Socialization v0.2 — Stage 0 and Stage 1 status

Stage 0 froze architecture contracts; Stage 1 implements only D1 raw typed claim binding and a narrow D2 non-verbal L1 consumption proof. The v0.1 communication path remains the delivery authority: a selected candidate is committed through EventProcessor, the addressed recipient receives an Observation and may consume it in L1. D1 stores optional testimony in a signed, non-world-change dialogue payload. D2 adds a separate proof schema and signing purpose for the one registered historical visibility rule currently supported by production evidence. Neither feature establishes claim truth or changes WorldState.

Stage 1.1 keeps versioned historical-rule identity and verifier selection in trusted domain registry configuration. Generic L1 proof validation parses the versioned reference, preserves its independent signature and source checks, then invokes the configured rule; unknown, ambiguous or failing rules reject. The production registry remains limited to the currently supported rule.

Stage 2.1 implements formal host-installed MemoryDecision authorization and fenced Memory/v2 persistence. It does not implement dynamic Character authorization, social-experience attribution, temporal claim comparison, Belief revision from social evidence, or social-experience-driven candidate scoring. L1 proof v1 retains addressed-utterance-only semantics; Memory retrieval remains Character-linked; current Belief-to-candidate influence is lexical and does not establish typed object-specific causality. The D1/D2 contracts and current limits are recorded in [SOCIAL_CAUSAL_DESIGN.md](SOCIAL_CAUSAL_DESIGN.md) and [DATA_CONTRACTS.md](DATA_CONTRACTS.md).

The D2 rule requires complete captured event-time environment evidence, co-location and known sight. A supported Observation with incomplete captured context may still be consumed but does not receive a durable proof. Existing snapshot and signed Event envelopes carry the new typed records; old Events and snapshots are not upgraded. This is not a claim that all environmental facts are observable or that the full v0.2 social-causality loop is complete.

Stage 1.2 acceptance also covers this non-verbal proof through a real DPAPI-backed SaveManager publish, independent Windows process staging/activation, and parent/child fork restoration after parent-slot deletion and garbage collection. Stage 1.2.1 adds process-exit injection around D2 consumption, signing, canonical Store commit and SaveManager catalog publication; both commit/capture orderings are synchronized through RuntimeWriteFence, and a delayed old-generation issuer is rejected after RestoreCoordinator activation. The tested host explicitly reassembles Runtime dependencies and uses the built-in historical-rule registry. These tests do not establish OS power-loss durability, arbitrary host registry persistence, or D3–D9 socialization behavior.


## Social physical room slice

The opt-in runnable composition in `cognitive_world.examples.social_room` connects existing NPC candidate selection, addressed speech Events, owner L1 consumption, verified experience Memory, governed Goal creation and keyed-door Resolution. It is an executable bounded world, not a replacement interaction framework. Content names, the receiver's willingness to act and the proposed objective belong to explicitly injected room policies; generic cognition contains no room/NPC/door-to-Belief mapping.

The new evidence comparator accepts only an exact typed claim about one identified source Event: property and subject must equal the independently consumed fact, the applicability tick must equal that Event tick, and scope must explicitly name that Event. It does not infer a physical prediction from prose or implement general interval truth. Formal speech, recipient Observation, consumption, comparison, policy acceptance and a later physical action remain distinct.

See [the narrow social contract](SOCIAL_CAUSAL_DESIGN.md#social-physical-room-slice) and [persisted payload and Goal governance](DATA_CONTRACTS.md#social-experience-v1-and-goal-creation). This adds only a subset of D4/D5; generalized social credibility, D6 interval comparison, B4 expectation-based revision and a general physics engine remain outside the slice. The earlier Stage 2.1 limitations describe that baseline, not this opt-in addition.

WorldState remains the only physical authority. The room reuses existing DoorState/key ownership and Resolution handlers; table/drawer location hierarchy is static content. It adds no pickup, drawer motion, collision or material solver. SaveManager and the existing strict host reconstruction retain signed state and owner-scoped experience; restoration supplies fresh current-state Observations before further action and never reconstructs historical consumption.


## Owner specific social response slice

The optional contrasting-receivers mode extends the existing social room, not the cognitive engine: one sender offers the same typed historical proposition to two separately addressed recipients. Each recipient's independently authorized and consumed evidence is compared through the existing SocialExperience/v1 verifier. Agreement with evidence remains separate from commitment to act. The room's version-2 content policy derives willingness from that owner's canonical Personality preference, then uses the existing governed Goal creation and action pipeline. It cannot change the evidence comparison or physical outcome.

A directed exchange deliberately schedules the sender before the recipient on separate bounded ticks. Same-tick scheduling previously allowed actor-ID ordering to put the recipient turn before delivery. The host does not retry or force speech; it still schedules an independent recipient turn, and a recovery-required sender stops the exchange.

Saved Personality, experiences and Goal links remain authoritative on restore; current host initialization flags cannot replace saved preferences. Source Event attestations and ancestral consumption proofs are verified rather than reissued. No new persisted schema, signature purpose, global reputation, non-rationality classifier, LOD coordinator or UI integration is introduced. See [social response scope](SOCIAL_CAUSAL_DESIGN.md#owner-specific-social-response-slice).


## Consumed result Goal completion slice

The opt-in social-room host now closes its declared objective through the existing cognition boundary. Actor-action Goals may carry a closed, version-1 completion condition in existing metadata: one explicit action target and one exact typed fact predicate/subject/value. This is configured content, not an inference from the Goal description or an LLM prediction. Legacy Goals without that condition are not upgraded. Status/priority updates cannot replace it.

For actor-action conditions, a later AgentTurn first performs ordinary qualified L1 intake, then the optional completion adapter verifies canonical signed B3 selection/result bindings and the final Attempt's exact Goal ID and target. Only a formally committed successful result whose matching fact was actually consumed by this owner can produce GoalUpdateProposal(completed). Existing validation, CognitiveUpdateApplier, GoalStore and Runtime fence perform the write. Delivery, selection, Resolution success alone and narrative output cannot complete the Goal. Failure, unmet conditions, missing evidence and governance refusal leave it active.

The next decision rebuilds its Goal view. Room candidates and the conflict/opportunity scheduler use active Goals; completed objectives remain cognitive history rather than executable scheduler inputs. Duplicate review retains the completed state without another Goal write or world action. An uncertain Goal write freezes the existing recovery/capture boundary; no action replay or new recovery subsystem is introduced.

Signed saved Goal state and its condition survive strict reconstruction and forks. An already completed Goal needs no historical consumption to be recreated. An active Goal saved after delivery but before consumption is not silently completed during restore: missing live evidence remains unresolved. There is no new persistent completion ledger, B4 revision protocol, general planner or independently durable policy-execution proof. See [exact conditions and limits](DATA_CONTRACTS.md#consumed-result-goal-completion) and [behavioral scope](SOCIAL_CAUSAL_DESIGN.md#goal-completion-in-the-room).


## JSON objects and bounded visual projection (implemented narrow slice)

The existing content pipeline now accepts strict generation-proposal JSON v2 alongside unchanged v1 input. V2 adds reusable closed ObjectTemplate definitions, scenario-local placements/owners and door key references. ContentValidator checks definitions, references and collisions before ContentInstantiator prepares canonical Entity/location/DoorState records. Initialization remains initialization-only; live installation still uses RuntimeContentInstaller's existing fenced installation Events. JSON does not write a running WorldState. Changing an object's declared owner, placement or referenced tool changes the installed door rule's actual result without a per-world Core branch.

The physical view now treats an explicitly located tool away from its owner as unavailable. Its location participates in state-slot reads and the final door handler rechecks it. Legacy tools without a location retain the existing ownership-only compatibility meaning; this is not a general inventory/containment solver. Attempt, installed PhysicalEffectProposal, Resolution and EventProcessor remain distinct. Existing successful historical Events are not re-evaluated, rewritten or re-signed.

A controlled `object_observed` request reads only an exact ObjectAppearance/v1 value installed in the reserved Entity.attributes appearance entry. This is a single closed authored visual record, not arbitrary attributes disclosure, ECS, identity recognition or a general component permission system. A read-only handler projection hook defaults to each existing handler's original observable_facts behavior. The object handler requests a no-op world update and supplies explicit facts; EventProcessor captures authoritative post-update conditions and seals them through the normal evidence chain.

Coarse projection requires a registered sighted observer, the same supported location, explicitly known light and an appearance permitted to be visible. Detailed projection additionally requires a detail request, explicit detail permission and the object actually located on and owned by that observer. It therefore demonstrates **carried-object inspection**, not general geometric near-distance inspection. Missing reach/permission downgrades to valid coarse evidence; missing sight/light/visibility produces none. Increasing requested detail never grants permission. Neither object existence nor a shape fact proves its name, purpose, ownership or mechanical use to the observer.

VisibilityPolicy, ObservationGenerator/Store, PerspectiveResolver, VisibilityFilter, MinimalComposer, PresentationValidator and the existing output Gateway remain the delivery path. Only a finite shape/detail value reaches composition; raw attributes, private cognition, IDs and debug values are not prose. This adds no full visual LOD, FOV, occlusion, orientation, acoustics, 3D distance, shared LOD coordinator or natural-language object-inspection UI integration. See [the exact contracts](DATA_CONTRACTS.md#json-object-content-v2-and-appearance-v1) and [working-tree verification](REPOSITORY_STATUS.md#json-object-and-perceptual-projection-acceptance).


## Position driven observation precision (bounded implementation)

The opt-in JSON v3 path adds a one-dimensional metric **observation domain**, not a global spatial engine. Each configured location node has an ObservationZone/v1 frame identity and meter offset. A configured object's ObservationRangePolicy/v1 supplies coarse/detail distance limits and explicit detail recipients. Content validation resolves local frame/recipient references into canonical runtime identities. These values live on existing canonical location/object Entities; no parallel position Store or LOD coordinator exists.

A character's effective observation position follows its actual WorldState.locations entry. Moving through an installed passage changes that entry only through Attempt, Resolution, EventFactory and EventProcessor. Resolving the new location's zone can change the next observation's precision without changing the target's identity, ownership, appearance or position. The developer host's `--approach` offers exactly one explicitly requested installed passage step, then a fresh observation; it is not an autonomous planner or physical teleportation shortcut.

Distance is absolute offset difference inside the same explicitly authored domain. Known sight/light, target visibility and valid domain evidence remain prerequisites. Detail also needs a detail request, the object's detail_visible permission, an explicitly listed recipient and the configured detail range. A nearer but unauthorized NPC gets only qualifying coarse evidence. Coarse requests do not silently become inspections, unsupported coordinates/domains produce no range-based disclosure, and passage connectivity alone proves no visibility or metric distance.

The existing object projection module owns this bounded selection rule, reused by the handler and event-time authorization. Signed evidence captures only the relevant positions, domain, limits and that receiver's disclosure decision. Rendering remains unchanged and receives only the permitted finite fact. Old observations retain their original captured precision after movement or restore; presentation retry never recomputes them using a newer position or repeats movement. The older no-policy carried-object contract remains separate and unchanged.

This model assumes an explicitly shared observation domain, known lighting and authored feature permissions. It implements neither FOV/occlusion nor a claim that all locations in a geometric frame are mutually visible. There is no continuous coordinate motion, 3D transform, sensory calibration or general distance-based physics/LOD scheduler. [Exact configuration and persistence](DATA_CONTRACTS.md#position-observation-contracts-v1-and-json-v3); [current verification](REPOSITORY_STATUS.md#position-driven-observation-acceptance).

## Explicit state commitments and independent interaction reach (partial integration)

GoalCompletionCondition/v2 explicitly distinguishes state from actor_action. A state commitment compares an exact authorized environment-state fact actually consumed by its owner against the configured typed value, then uses the existing Goal update governance and fence. An older matching projection superseded in formal processing order cannot complete a state Goal merely because it is valid historical intake. The producing actor need not own that Goal, and no foreign B3 proof is transferred to the observer. Actor-action conditions retain the precise own Attempt/Goal/target binding. V1 stays actor-action; absent conditions remain unsupported, never inferred from prose. Completed state Goals survive signed reconstruction and remain isolated from active parent/sibling Goals. This is not general planning or B4.

JSON content v4 can independently configure InteractionRangePolicy/v1 on the installed door mechanism and reuse an ObjectTemplate appearance for that same canonical mechanism identity. Resolution evaluates actual canonical locations in the existing bounded one-dimensional coordinate domain; observation thresholds/permissions continue to govern disclosure separately. The final Event handler rechecks reach and the bound state-slot receipts. Missing geometry is unresolved, not zero distance or a confirmed physical failure. Legacy unconfigured doors retain their existing co-location rule.

A configured out-of-reach attempt generates a committed interaction_out_of_reach result and an owner-private authorized Observation through EventProcessor. In a canonical signed Runtime, AgentTurn now holds the existing commit fence across qualified L1, existing nonverbal-proof issuance and feedback publication. A new narrow historical rule verifies only this exact private result; the proof format, signing purpose and B2 instance semantics stay unchanged. BehaviorFeedbackSnapshot/v2 binds the new history row to that independently verified proof in the existing MemoryStore. V1 lock records keep their old semantics and encoding. Actual turns demonstrate failure -> consumption -> reduced retry score -> approach -> successful open, with signed cold restore and branch isolation. No transient feedback side cache, general learning or B4 is added. The former separate multi-NPC state-Goal test and this feedback chain are not claimed as one combined acceptance fixture. See [feedback contract](DATA_CONTRACTS.md#consumed-physical-failure-feedback-v2).


## Minimal pluggable physical state — implemented v1 slice

The approved representation foundation now has a narrow implementation. `PhysicalPropertyDefinition/v1`, `PhysicalValue`, and `PhysicalStateSet/v1` give an existing Entity typed, bounded current values with stable identity. Boolean values have no unit; finite numeric declarations carry an explicit supported unit and optional bounds. Declaring a property does not imply a model can operate on it. These records occupy the reserved `Entity.state["physical"]` value; they are not an open attributes-based ECS or a second WorldState.

`PhysicalRelation/v1` adapts the existing pair-keyed WorldState relationships collection. A pair can carry several distinct kinds: `part_of`, `attached_to`, `controls`, `owned_by`, `held_by`. Endpoints, composition cycles/cardinality, and agreement with canonical ownership/possession are validated. Connection and control declarations do not themselves implement force propagation, detachment, ownership transfer or motion. Existing nonphysical Relationship semantics remain separate.

Strict generation-proposal JSON v5 supplies the new typed state and local-reference relations/rules. ContentValidator and ContentInstantiator prepare them; RuntimeContentInstaller commits them through its existing installation Event. A configured boolean transition rule selects required capabilities, exact typed state predicates and relation kinds. The pure replaceable engine returns a candidate delta and diagnostic evidence, never writes state. Full-world graph/reference validation remains at content preparation, formal WorldState application, checkpoint capture and verified restore. Interaction capture uses the shared single-rule validator for the active rule only; an input entity may have other valid rules whose dependencies are outside this interaction. Only the receiver and condition state sets are passed as state evidence to the pure engine. The Resolution adapter captures canonical leaf-slot origins; the EventProcessor handler independently checks the installed rule, current read bindings, reach and delta before applying the ordinary WorldUpdate. A stale or unjustified candidate cannot commit. Missing operation/rule/reach support stays unresolved; a verified unsatisfied rule precondition produces a confirmed failed Resolution without a new private result-observation category.

Newly issued failed Boolean candidates are current-result submissions, not a historical-admission API. They retain their captured reads in the existing physical_effect_provenance metadata, and the existing EventProcessor read guard rejects changed values/origins before applying even the empty update or appending history. Unrelated state changes do not by themselves invalidate those reads. Rejection does not retry an action or manufacture a new result. Already committed failures retain their historical meaning; older records without these bindings are not rewritten or retroactively upgraded. No new proof, result Observation, signing purpose or persistent envelope is introduced.

The v1 reach assumption is exact actor/interaction-target co-location, independent of visual range or detail permissions. The panel/handle/latch assembly is authored example data, not an engine branch. Alternative engines must satisfy the same installed v1 transition contract; new model semantics need a separately reviewed contract. The slice does not emit new physical fact/Observation projections or make internal state available to NPCs/UI. The developer host prints a commit diagnostic, not player narrative evidence.

Closed domain codecs fit the existing WorldState checkpoint v3 and outer Bundle v2; no historical record is rewritten or re-signed. Capture and verified restore revalidate cross-record semantics. Signed restore and isolated branches preserve state, relations and original history. Checkpoint publication remains the durability boundary; the installer’s intermediate-state and operator-recovery limitations remain unchanged. This supersedes earlier “door/passage only” implementation descriptions solely for the explicit boolean-transition path. It is not general ECS acceptance, continuous dynamics, collision, FOV/occlusion, material response, numerical integration, B4 or shared LOD coordination. See [the exact contract](DATA_CONTRACTS.md#physical-state-and-transition-contracts-v1-json-v5) and [remaining work](DEVELOPMENT_ROADMAP.md#minimal-physical-contract-follow-up).


### Committed Boolean result Observation

The first physical-to-cognition extension supersedes the earlier v1 slice's absence of a physical fact projection only for a validated Boolean transition. ResolutionEffectsHandler delegates its pre-apply fact draft hook to the existing physical adapter, after independent current-state/rule/delta validation. EventProcessor applies the update, issues signed processing evidence, appends formal history and only then delivers authorized Observations. The draft is not itself an Observation or committed fact.

The owner-private `action_result / boolean_transition_applied` fact binds the receiver to a property-name/Boolean-value tuple. Its shared projection/authorization module verifies exact canonical Event/evidence and event-time actor binding; proximity alone grants nothing. Ordinary qualified L1 in AgentTurn must actually ingest it before it is available in decision context. Existing source, history and Runtime permission responsibilities remain distinct. No automatic Belief/Goal revision, B2 rule, UI rendering permission or full physical-state disclosure is added. [Exact boundaries and restore semantics](DATA_CONTRACTS.md#committed-boolean-result-observation).


### Typed contextual Belief matching

An opt-in, transient decision extension now derives `ContextualBeliefBinding/v1` from an existing governed Belief and its exact actually consumed result Observation. AgentTurn reuses ordinary L1 history qualification, rechecks the receipt and canonical fact, and supplies immutable bindings through DecisionContext and SituationBelief. The current supported source is a formally confirmed failure with one target and a Boolean result. No prose is parsed into a physical rule.

Host-provided `ContextualBeliefRule/v1` definitions declare an exact fact type/predicate/Boolean selector, bounded subjective score adjustment and evidence age. The generic decision layer matches the exact target, action type and method; tool-bearing, ambiguous or unsupported matches add nothing. Applicability requires an unchanged canonical history frontier and an unexpired evidence tick. Any intervening Event conservatively invalidates applicability, including unrelated Events. The Belief remains historical; it does not become a permanent claim about an object.

The real regression uses existing reach failure, qualified consumption, CognitiveBeliefReview, Validator/Applier, then AgentDecision and the ordinary action loop to approach and open. A fixed-context A/B comparison varies only governed Belief and demonstrates the action difference with BehaviorFeedback scoring absent. Later movement/open observations can revise the existing Belief through the same review path; they do not automatically receive the first failure's applicability. This is not general B4, planning or physical learning. [Contract](DATA_CONTRACTS.md#typed-contextual-belief-decision-view).

## 首个受治理的物品拿取纵切（已实现，有限范围）

`items.take` 将经过验证的请求、有限只读物理视图和 `TakePolicy/v1` 交给可替换模型；模型不持有 WorldState 写权限。政策引用已有类型化 Boolean 物性及角色能力，不依赖物品名称。宿主须显式装配政策和 Resolution engine；尚未接入桌面自由输入的自动路由。

支持已注册 character（兼容既有 agent 身份）在同一规范地点取得独立、符合政策、当前无人持有的物品。所有权不是默认拿取权限：owner_id 及一致的 owned_by 保持不变；物品规范位置改为角色身份，并添加 held_by，角色位置不变。part_of、attached_to 和容器内物品不在范围内，不会被隐式拆离。

Resolution 候选绑定原 Attempt、配置和实际读取的状态来源；EventProcessor 在受保护提交边界重新验证相关依赖和全体当前持有关系的缺席。WorldState 先准备并验证完整的位置／关系映射，再联合发布并将两者来源绑定到同一 Event。竞争候选过期时拒绝，不补写失败事件、不重算、不自动重试；无关变化不自动使候选失效。这是现有围栏内的逻辑联合转移，不是跨 Store 或进程崩溃事务。

成功提交后，原行动者可取得私有 item_taken 结果，经既有 Observation、历史资格和实际 L1 消费链处理；仅交付不等于消费，不会自动修订 Belief 或 Goal，也不向玩家 Presentation 添加默认披露。历史交付验证原 Event，不根据当前世界重算成功。容器、搜索、容量、死亡掉落、放下及所有权转移仍未实现。

### 拿取失败候选的裁定上下文（有界修复）

新生成的成功与失败拿取候选都携带 TakeAdjudicationContext/v1。提交前统一核对原 Attempt、规范政策内容身份、读取值及来源、完整相关类型化关系集合和持有条件，不重新调用 provider 或对原 Attempt 重跑裁定。原上下文仍有效的失败才可提交无效果事件；政策或相关依赖已变化则拒绝候选，新独立请求另行裁定。无关世界变化不构成全局失效。历史恢复仅验证原签名记录及上下文绑定，不用当前配置或状态重裁过去。

专用拿取引擎保留早期上下文校验；共享 live 合约不再依赖引擎子类。EventFactory 从受控 Resolution 的原 Attempt 捕获现有显式操作身份（action_type=take、parameters.item_operation=take），并将身份、Attempt 指纹、owner 和 tick 绑定到进程内来源凭据。字段只标识操作，不单独授予世界写入权限。Factory 与 EventProcessor 新事件 apply 前共用验证器要求拿取上下文，后续 handler 独立复核当前政策、状态来源及完整关系。身份不来自 outcome 文本、任意 Event metadata 标签或转移对象的存在性。已记录的当前／祖先事件先复用原证据；历史读取不补造 live 来源绑定，也不能把历史签名本身当作新的执行许可。


Contact: ankorgine@outlook.com

### Objective–subjective separation v1.0 (approved principle)

EP-A03 separates NPC-selected speech, authenticated player speech and application system notification at the final input boundary. A finite, process-local Event association is checked by EventProcessor before PREPARING and by Dialogue consumers in the verified processing context. A system seal alone grants no Dialogue permission. The typed Runtime-bound SystemDialoguePrincipal/v1 has no world Entity or location and cannot speak as an NPC; its notification uses the addressed recipient's canonical location and a distinct system_notification_delivered fact. Historical integrity does not restore live execution permission. The normative details are in DATA_CONTRACTS.md, “Dialogue input provenance v1 (EP-A03)”.

NarrativeGuidance/v1 is a reserved, independent future domain contract, not an extension of SystemDialoguePrincipal. Notification conveys information; guidance expresses narrative preferences; steering may influence bounded soft priorities; formal world execution retains its existing authorization. Future candidate ranking, scheduling, exploration and pacing consumers must independently validate a typed source, scope, validity, Runtime/Timeline and bounded influence. Guidance may not commit facts/Events, override NPC decisions, write Belief/Memory, issue execution permission or force a unique outcome. EP-A03 adds no Narrative Director, provider, scoring or steering implementation; absent future installation, behavior is unchanged. See the reserved future boundary in DATA_CONTRACTS.md.

Formal action source enforcement distinguishes adjudication from execution authority: EventFactory binds a live B3, authenticated player-request, existing signed Life/Relationship source, or explicitly installed Take-only host request; EventProcessor rechecks it before first application. Ordinary system Event ingress is separate. The detailed source and lifetime contracts are in DATA_CONTRACTS.md, “Formal action execution source closure (OC-05)” and “HostTakeSource/v1”. The production `anchor_desktop.host` composition root defaults to no host Take authority; explicit policy and canonical Actor scope permit independent per-request approval. TakePolicy still governs domain eligibility and Resolution still adjudicates the result. Unbound standalone host actions remain unsupported. No general host-plan authority, parallel Store, execution engine or historical fingerprint format is introduced.

PC-01 constrains successful and failed HostTake Handler submissions centrally: the independently revalidated live receipt triggers complete actual WorldUpdate checks before APPLYING and at final write-scope issuance, including failures with no Take effect. Success reuses the existing possession transition; failure permits only the canonical empty update while preserving the legitimate failed Event/History path. Final apply remains bound to that exact submission. Pre-apply rejection and uncertain post-boundary recovery-required remain distinct; no rollback, new authority, historical re-signing or cross-domain permission is introduced. Exact fields and failure semantics belong to the HostTakeSource/v1 data contract.

Confirmed failures now share a source-independent central empty-write constraint. Factory seals the original Resolution result in its existing process-local source receipt; central submission validation independently rechecks execution provenance after Handler calculation and at final write-scope issuance, then enforces the canonical empty update for failure. This adjudication projection grants no authority and is not restored from History. NPC and player failures retain formal signed failure records without additional world effects. PC-01 and Boolean domain-specific exact-write protection remain mandatory. The normative field/consumer inventory and recovery boundary are in DATA_CONTRACTS.md, “Formal action execution source closure (OC-05)”.

WB-01 adds a bounded Resolution-to-write-set boundary for existing successful effects as well. Factory binds the independently computed domain update before Handler execution; Processor recomputes and compares the complete actual update at PREPARING and final write-scope issuance. Door, passage, Boolean and Take Handlers delegate to their owning read/validate/project functions; Life and relationship effects retain independent grants. A Handler is an adapter, not the issuer of its own write authority. Unknown/multiple effects fail closed, and no-effect results retain the existing empty update. The process-local binding is excluded from persistence; final apply checks exact submitted object identities. See DATA_CONTRACTS.md, ResolutionWriteSet/v1, for authoritative fields and lifecycle. This does not close B3 copied-Context reference lifetime or prove production assembly of every domain.

Boolean operation initiation uses separate player and host paths. PlayerActionService binds an exact optional physical operation to an authenticated request and authorized observed object. A separate HostPhysicalSource/v1 is absent by default and can be installed only by explicit application composition with registered Actors, exact installed target/operation/rule scope and an external per-request policy. It reuses the existing physics capture, Resolution, Factory, Processor and WorldState path; no new executor, Store, rules engine or general host authority is introduced. Its live receipts cannot substitute for HostTake, NPC B3, player, Life/Relationship or Dialogue sources and do not survive restore. Registry membership continuity is checked under the existing registry lock through new application; the final write boundary checks the complete actual Boolean WorldUpdate, not only its Event declaration. The JSON example's approach uses PlayerActionService; Boolean automation requires explicit Actor scope and operation scope/policy instead of deriving permission from observation identity or iteration over content. See DATA_CONTRACTS.md, “HostPhysicalSource/v1 — finite Boolean operation provenance”, for normative lifecycle, failure, player request and B1/B2 boundaries.

The authoritative WorldState and formally committed history describe objective entity identity, position, physical state, spatial relationships and events. A valid world state has one canonical position for an entity, independent of the observer. Character perception and cognition instead belong to an individual observer and describe that observer's information, not a replacement world.

An egocentric spatial representation is relative to the observer's position, orientation or body; an allocentric representation is organized around environmental landmarks, objects or relationships. Polar coordinates are one optional representation, not a requirement. Different observers may represent the same environment differently, incompletely, uncertainly, inaccurately or using outdated information.

Perception does not guarantee understanding; Memory need not remain current; inference does not establish objective truth. Subjective cognition cannot independently prove or modify world facts. Objective facts enter NPC cognition only through an authorized information path, and cognitive revision remains subject to existing evidence and governance contracts. These principles apply to vision, hearing, touch, spatial Memory, social cognition, Belief and multi-agent information asymmetry without granting new access or write authority.

This is an approved architecture principle, not an implementation claim for general spatial representations or any sensory subsystem. Existing observation, cognition and formal world-commit boundaries remain authoritative; no parallel world, position, cognition or observation Store is introduced.
