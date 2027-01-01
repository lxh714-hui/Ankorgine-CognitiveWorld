# CognitiveWorld — Application Exit
## Owner Decision Ratification & Discovery Graph Review

**审查结论：现有组件所有权架构可以作为责任发现模型的基础，但尚不能证明全局责任发现完整，也不能形成合法的 Application Exit 正向资格。**

建议继续采用 Component-owned authoritative roots，保留 Application 只读聚合观察模式。当前没有充分证据证明必须引入中央权威责任注册表。

OD-1 至 OD-7 均已形成独立建议，等待人工逐项决定。本报告不代表七项决定已经获得批准。

---

# 1. Baseline and Preservation

## 1.1 开场基线

**VERIFIED FACT**

本轮直接读取授权 Git Tree 中的源码和规范，未以 HEAD 或工作区文件代替授权内容。

| 项目 | 实测结果 | 判定 |
|---|---|---|
| Repository | `D:\Ankorgine-CognitiveWorld` | PASS |
| Branch | `main` | PASS |
| HEAD | `ed40a59f32ef8584b145bcc98f654fbc8431341f` | PASS |
| Parent | `8efbe9f2c3df9de0f7eab4e489aaabfc074f4eed` | PASS |
| Index SHA-256 | `9BB60CC54F2DDB0EBB147B37045DF04B6C7D9D174141F9154EE176B22021ED54` | PASS |
| Review Tree | `f137068e285c67d98d7c12f5fdb7a1a16dae4621` | PASS |
| References | 9 | PASS |
| Worktree registrations | 4 | PASS |
| Tracked modifications | 84 | 已记录 |
| Untracked | 30 | 已记录 |
| Ignored | 1,013 | 已记录 |
| Staged changes | 0 | PASS |
| 非 Git 文件 | 1,540 | PASS |

### 内部引用

Capture：

```text
refs/codex/turn-diffs/captures/1797436548720/622addab-b051-4b1a-8385-bdb5db98e058/base
```

Checkpoint：

```text
refs/codex/turn-diffs/checkpoints/c232d9bfe3aa946bec747297ed1ab285/992545aa454a74428b5449d1304111c2/1797432590069/c0ba678c-e38b-4375-b0f3-a0dac6e7047d
```

两者均为 Tree，目标均为：

```text
f137068e285c67d98d7c12f5fdb7a1a16dae4621
```

另外七条普通引用及 `origin/HEAD → origin/main` 的符号关系均已纳入完整快照。

`PROVENANCE-UNRESOLVED` 保留。

## 1.2 证据分类

下文采用以下标记：

- **V — VERIFIED FACT**：本轮授权 Tree 中直接可验证的源码、规范或 Git 事实。
- **S — STATIC INFERENCE**：由实际调用路径推导的行为或风险。
- **D — DESIGN PROPOSAL**：待批准的设计建议。
- **U — UNRESOLVED**：现有证据或权限不足。

本轮没有运行测试，不产生新的 TEST OBSERVATION。

---

# 2. Executive Findings

本轮发现，Application Exit 尚未闭合的核心原因可以分为五类。

| 编号 | 问题 | 分类 | 影响 |
|---|---|---|---|
| G1 | 部分责任在产生后才获得稳定身份记录 | V/S | 无法证明所有已产生义务都能被发现 |
| G2 | 部分历史对象存在保留路径，但未进入 Application 观察图 | V | 观察范围小于实际责任范围 |
| G3 | Worker、Executor、Provider 的终结证据不足 | V/U | 无法证明执行设施已经终结 |
| G4 | 交付消费、页面构造和最终展示之间缺少连续回执 | V | 无法证明端到端交付完成 |
| G5 | 大量责任缺少适用的正式结论权限 | V/U | 即使补齐证据，也不能自行释放责任 |

其中 **G5 是独立的授权问题**。

即使未来能够完整枚举所有资源、任务、Future、回调和交付记录，仍然不能据此自动取得正式责任结论权限。

因此，本轮建议将以下四项作为独立审查维度：

1. Discovery completeness。
2. Evidence completeness。
3. Execution and conclusion authority。
4. Final qualification validity。

四者均成立后，才有条件讨论正向 Application Exit。

---

# 3. OD-1 至 OD-7 独立决策矩阵

## 3.1 总体建议

| Decision | 建议方向 | 当前实现支撑 | 是否需要人工决定 |
|---|---|---|---|
| OD-1 | 组件权威根 + 非权威发现索引 | PARTIAL | 是 |
| OD-2 | 按精确服务实例划分 Provider 责任 | PARTIAL | 是 |
| OD-3 | 分层、精确目标的交付回执 | PARTIAL | 是 |
| OD-4 | 原 Owner 在既有适用权限内形成唯一结论 | PARTIAL | 是 |
| OD-5 | 保留原作用域继续履责，禁止通用接管 | PARTIAL | 是 |
| OD-6 | Owner Scope 封闭 + 选择性版本核验 | PARTIAL | 是 |
| OD-7 | 保留无条件退出否决 | 已实现 | 维持既有决定 |

---

## 3.2 OD-1 — Responsibility Identity and Discovery

### 架构问题

在不引入中央权威注册表的情况下，能否发现全部当前责任和历史未解决责任？

### 既有证据

**V**

Gateway 已保留：

- `_operation_history`
- `_creation_attempts`
- `_session_custody`
- `_close_operation`
- `_close_collision`

见 [product_gateway.py:237–307](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L237)。

CreationAttempt 已保留资源、角色、执行事实、Future、失败及原始 traceback。

见 [creation_custody.py:18–147](D:/Ankorgine-CognitiveWorld/src/cognitive_world/runtime/creation_custody.py#L18)。

Coordinator 已按 Handle、Request、Retry、Relay 等保留任务关系。

见 [async_coordinator.py:176–228](D:/Ankorgine-CognitiveWorld/src/cognitive_world/player/async_coordinator.py#L176)、[417–555](D:/Ankorgine-CognitiveWorld/src/cognitive_world/player/async_coordinator.py#L417)。

### 可选方案

| 方案 | 优点 | 缺点 |
|---|---|---|
| A. 中央权威注册表 | 查询集中 | 双重事实来源、跨组件发布失败、所有权混淆 |
| B. 组件权威根 | 延续现有架构，保留精确身份 | 每个生产者必须证明自身发现完整性 |
| C. 运行时对象图扫描 | 初期接入简单 | 无法证明授权、历史连续性及完整性 |

### 推荐

**D — 方案 B。**

责任身份至少需要表达：

- 原逻辑 Owner。
- 原始责任记录。
- 精确目标对象。
- 效果阶段。
- 本次实际发生的 occurrence。
- 适用的 Session、Runtime 或绑定 generation。
- 父责任与子责任关系。
- 当前继续承担者。
- 证据发现入口。

相同资源被多个责任引用时，资源身份可以相同，但责任关系必须分别核算。

非权威索引可以帮助定位原始记录。索引缺项、索引为空或索引失效，均不能证明责任不存在。

### 剩余问题

**U**

现有实现尚未证明所有生产者均满足以下条件：

- 效果前获得可追踪身份。
- 外部效果发生后，即使发布失败也不会丢失原责任。
- 历史未解决对象始终可发现。
- 子责任不会在最终检查后无记录地产生。

**后续影响：** 可以继续静态边界调查；正式责任发现实现需要先批准 OD-1。

---

## 3.3 OD-2 — Provider Lifecycle

### 架构问题

Application 对模型服务承担的是请求责任、连接责任，还是整个服务实例的终止责任？

### 既有证据

**V**

[ollama.py:104–124](D:/Ankorgine-CognitiveWorld/src/cognitive_world/dialogue/ollama.py#L104) 在本地函数范围建立 HTTP 连接、发送请求、读取响应，并在 `finally` 中调用连接关闭。

本轮还识别到 `_post_loopback_json()` 的以下调用点：

| 调用方 | 行号 |
|---|---:|
| `anchor_desktop/model_warmup.py` | 154 |
| `cognitive_world/dialogue/ollama.py` | 275 |
| `cognitive_world/player/input_understanding.py` | 228、368 |
| `cognitive_world/player/insight.py` | 177、218 |
| `cognitive_world/player/narrative_fallback.py` | 148 |
| `cognitive_world/resolution/providers.py` | 121 |
| `cognitive_world/cognition/causal_review.py` | 368 |
| `cognitive_world/cognition/self_model_evolution.py` | 245 |

这些是源码调用点。未动态证明每条路径都会在当前桌面配置中执行。

### 可选方案

- A. Application 统一负责全部 Provider 服务终止。
- B. 按精确服务实例及现有所有权分类。
- C. 仅核算 HTTP 调用返回。

### 推荐

**D — 方案 B。**

| 责任层次 | 必要证据 |
|---|---|
| 本地请求 | 精确调用、请求结果、异常及迟到结果 |
| Transport | 精确连接、关闭效果及失败 |
| Application 自有服务 | 创建身份、管理权限、终止证明 |
| 外部服务 | 外部所有权及本地义务完成证明 |
| 共享服务 | 消费者范围、共享边界和原服务 Owner |

外部服务只有在外部所有权和本地责任边界均被证明之后，服务实例终止才可能对当前 Application 判定为 `NOT_APPLICABLE`。

不能因为地址是 localhost，就认定服务属于 Application。

### 剩余问题

**U**

当前调查没有建立：

- 精确服务实例的管理权。
- 请求离开本地调用栈后的服务端执行终止。
- 所有请求与原责任的完整历史关联。
- Application 有权停止共享 Ollama 服务。

**后续影响：** 可以先完善请求与连接的证据设计。服务终止资格需要 OD-2 决定。

---

## 3.4 OD-3 — Delivery Completion

### 架构问题

何时可以认定交付义务完成？

### 既有证据

**V**

Gateway 的 `take_opening()` 在 [product_gateway.py:1071–1081](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L1071) 标记消费并清空待取文本。

StagePage 随后在 [pages.py:561–571](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/pages.py#L561) 构造展示组件并启动动画。

MainWindow 只有在 Page 构造返回后，才执行 [app.py:199–206](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/app.py#L199) 的挂载、切换和缓存。

### 已确认的顺序

```text
Gateway Opening consumed
    ↓
StagePage construction continues
    ↓
Opening widget created
    ↓
Opening animation started
    ↓
Page constructor returns
    ↓
Page mounted
    ↓
Page selected
    ↓
Actual presentation
```

最后一项没有对应的端到端正式回执证明。

### 可选方案

| 方案 | 评价 |
|---|---|
| Gateway 消费即完成 | 无法覆盖构造或挂载失败 |
| Page 构造成功即完成 | 无法覆盖挂载及实际展示 |
| 分层、精确目的地回执 | 可以保留每个失败窗口 |
| 要求用户真实阅读 | 超出当前系统可证明范围 |

### 推荐

**D — 分层目的地回执。**

至少区分：

1. Output construction。
2. Destination acceptance。
3. Opening consumption。
4. Page construction。
5. Mounting。
6. Applicable presentation acknowledgement。

开发者必须单独决定不同交付类别所需的最终层级，尤其是 Opening、普通对话、反馈和可恢复输出。

**S**

当前存在可达路径：Opening 已消费，后续 Page 构造抛错，原 Gateway 消费事实仍然存在，但挂载和展示均未得到证明。

该结论不代表实际运行中已经发生过这一故障。

**后续影响：** 未确定回执层级前，无法形成完整交付结论。

---

## 3.5 OD-4 — Formal CreationAttempt Release

### 架构问题

谁可以将分散的资源、执行、回调和结果证据形成唯一正式 Attempt 结论？

### 规范依据

- [ARCHITECTURE.md:135–239](D:/Ankorgine-CognitiveWorld/docs/ARCHITECTURE.md#L135)，R02-P01。
- [ARCHITECTURE.md:301–330](D:/Ankorgine-CognitiveWorld/docs/ARCHITECTURE.md#L301)，GC-2A。
- [ARCHITECTURE.md:980–986](D:/Ankorgine-CognitiveWorld/docs/ARCHITECTURE.md#L980)，B2.6。

### 已存在的有限权限

| 场景 | 规范权限 | 当前可执行正式结论 |
|---|---|---|
| 实际提交后、Callable 进入前确认取消，且无适用创建效果 | P01 有条件允许 | 未证明 |
| 原 Gateway 正常关闭期间永久封闭从未实际提交的 Attempt | GC-2A 有条件允许 | 未证明 |
| 正常执行完成 | 不得套用 P01/GC-2A | UNRESOLVED |
| Host 初始化失败 | 不得套用 P01/GC-2A | UNRESOLVED |
| 部分构造完成 | 不得套用 P01/GC-2A | UNRESOLVED |
| 已产生资源或外部效果 | 需要适用独立合同 | UNRESOLVED |

**V**

`CreationAttempt.release_blockers` 在 [creation_custody.py:182–198](D:/Ankorgine-CognitiveWorld/src/cognitive_world/runtime/creation_custody.py#L182) 检查执行、回调、资源、失败以及未采用结果。

它返回诊断信息。

`creation_exit_ready()` 在 [product_gateway.py:640–649](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L640) 依赖关闭准入和是否已有 CreationAttempt。

本轮未发现可以据此形成一般性正式 Attempt 结论的实现。

### 推荐

**D**

保留原 Gateway/R02 Owner 的既有有限结论权限。

每一个正式结论必须关联：

- exact Attempt；
- original Owner；
- 全部适用责任；
- 当前有效证据；
- 未解决项检查；
- 唯一、可验证的形成顺序。

不能将各个资源局部完成拆成多次 Attempt 正式结论。

### 必须保留的限制

`disposal_confirmed`、Future 取消、callback 返回、空 blocker、Session.close 返回，均不能单独形成 Attempt 正式释放。

**后续影响：** 可以先整理证据。任何超出 P01/GC-2A 的正式结论需要新的明确合同决定。

---

## 3.6 OD-5 — Successor Authority

### 架构问题

原调用失去执行资格后，未完成责任是否允许由其他调用接管？

### 六类滞留责任

| 场景 | 原 Owner / 继续承担者 | 当前合法执行者及资格终点 | 缺失证据 | 已有接管权 |
|---|---|---|---|---|
| ① 原调用放弃 | 原 Gateway 或对应责任 Owner，继续保留 | 精确原 Invocation；释放、失效或终止后资格结束 | 放弃时的精确效果及剩余项 | 未建立 |
| ② Gateway Close 与 incumbent 冲突 | 原 Gateway，同时保留原 incumbent 的独立责任 | incumbent 仅在原授权范围内继续；close 冲突不授权补做 | 未进入关闭阶段的后续执行资格 | 未建立 |
| ③ Publication 已进入但未结算 | 原 Gateway、原 disposition 责任 | 精确 disposition Invocation；其最终失效后退出 | 已产生效果、发布终态、剩余责任 | 未建立 |
| ④ Retry handoff 不确定 | 原任务责任 Owner；Coordinator 保留执行证据 | 原被授权的 retry 执行路径 | 是否接收、是否执行、迟到结果 | 未建立 |
| ⑤ 已提交任务失去交付路径 | 原任务及对应交付 Owner | 现有有效绑定和原交付权限内的执行者 | 目标、generation、最终交付结论 | 未建立 |
| ⑥ Opening 消费后展示失败 | 原交付责任 Owner，Gateway 保留消费事实；完整端到端 Owner 尚不明确 | 原 Page/交付调用的既有范围 | 目标接受、挂载、展示回执 | 未建立 |

### 关键源码证据

- D3 条件授权及身份核验：[product_gateway.py:819–928](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L819)。
- Invocation 失效及原失败保留：[product_gateway.py:970–1008](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L970)。
- Close collision：[product_gateway.py:1451–1512](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L1451)。
- Retry handoff：[async_coordinator.py:417–515](D:/Ankorgine-CognitiveWorld/src/cognitive_world/player/async_coordinator.py#L417)。
- Opening 消费及展示：[pages.py:561–571](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/pages.py#L561)。

### 推荐

**D**

采用原 Owner 持续承担责任、原授权执行者仅在现存资格内继续的原则。

原有资格失效之后：

- 保留历史事实。
- 允许合法只读观察。
- 保留 `BLOCKED / UNKNOWN`。
- 不自动补做。
- 不自动重试。
- 不授予观察者接管权限。

未来若要处理某一个滞留场景，需要明确该场景的精确目标、未执行项、旧权限失效条件、重复效果防护、新执行资格及失败后的责任归属。

**不建议建立通用 Successor Authority。**

代价是部分责任可能永久未解决。这是当前权限边界的真实产品后果。

---

## 3.7 OD-6 — Evidence Validity

### 架构问题

如何确保从多个组件分别读取的证据，在形成最终结论时仍然有效？

### 既有证据

**V**

Gateway 的 `lifecycle_evidence()`：

1. 在 Gateway 锁内提取部分记录。
2. 在锁外读取 Future、Attempt、Session、Coordinator 和 Warmup 证据。
3. 返回聚合结果。

见 [product_gateway.py:1336–1408](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L1336)。

Coordinator 同样先复制本地事实，再读取 Future 和 Timer。

见 [async_coordinator.py:573–613](D:/Ankorgine-CognitiveWorld/src/cognitive_world/player/async_coordinator.py#L573)。

### 现有证据限制

**S**

单个组件的读取在本地可以是一致的，但多个组件快照不一定属于同一个全局有效时点。

例如：

```text
读取 Gateway
    ↓
已提交任务产生 callback 或 retry 子责任
    ↓
读取 Coordinator
    ↓
较早读取的其他组件证据已经失效
```

### 可选方案

| 方案 | 优点 | 风险 |
|---|---|---|
| 全局锁 | 理论上可建立统一时点 | 外部调用、同步回调与 Qt 重入风险 |
| 全量重复采样 | 实现直观 | 相同结果不能证明期间没有变化 |
| 分域封闭和选择性版本复核 | 符合现有组件所有权 | 需要逐个证明生产者的子责任边界 |

### 推荐

**D — 分域封闭与选择性复核。**

封闭需要分别证明：

1. 不再接受新的普通业务。
2. 已接受但尚未发布的工作全部可追踪。
3. 已存在的执行者不能产生未核算子责任。
4. 必要回调、Retry、Timer 和交付结果已核算。
5. 修改资格证据的状态变化能够被识别。
6. 在最终决策形成前，必要版本和确认仍有效。

仅封闭外部准入，不能证明内部责任不再增长。

**后续影响：** OD-6 是最终资格形成的必要设计决定。目前不具备完整实现基础。

---

## 3.8 OD-7 — Final Qualification and Termination Authority

### 架构问题

谁有权决定全部责任已满足退出条件，谁又有权执行实际退出？

### 推荐的四层区分

| 层次 | 现有状态 | 需要的独立权限与证据 |
|---|---|---|
| Responsibility Qualification | PARTIAL | 全量适用责任及仍有效的完成证据 |
| Final Decision Formation | UNRESOLVED | 正式决策主体、唯一形成边界、有效性保证 |
| Qt Shutdown | VETO | 原有事件循环退出权限及必要交付确认 |
| Process Termination | UNRESOLVED | 进程层终结边界和剩余责任处理合同 |

**V**

[app.py:122–157](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/app.py#L122) 在完成观察和评估后仍然返回 `False`。

[app.py:159–165](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/app.py#L159) 和 [237–242](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/app.py#L237) 将 Qt Quit 与窗口关闭接入同一退出边界。

### 推荐

**D**

继续保留无条件否决。

在独立证明上述四个层次之前，不应引入任何生产 READY 分支。

---

# 4. Source-Verified Owner Root Discovery Graph

## 4.1 责任发现总图

以下为源代码中的实际持有、创建、调用和观察关系。虚线表示证据链或正式权限尚不完整。

```mermaid
flowchart TD
    A[Application / Exit Boundary] -->|HOLDS| G[Gateway]
    A -->|OBSERVES| GE[Gateway lifecycle evidence]

    G -->|HOLDS| O[Operations / Claims]
    G -->|HOLDS| T[A06 Exact CreationAttempt]
    G -->|HOLDS| S[Session custody]
    G -->|HOLDS| E[Gateway Executor]
    G -->|HOLDS| V[Warmup View]

    O -->|DELEGATES| E
    E -->|CREATES| F[Submission Future]
    T -->|HOLDS| F
    F -->|DELEGATES| CB[Completion callback]

    T -->|DELEGATES| H[B01 Host construction execution]
    T -->|HOLDS| RE[B12 Attempt resource records and evidence]
    T -->|HOLDS| R[B03 Runtime]
    T -->|HOLDS| C[B08 Coordinator]
    T -->|HOLDS| SN[B09 Session]
    H -->|CREATES| R
    H -->|CREATES| C
    H -->|CREATES| SN
    S -->|HOLDS| SN
    SN -->|HOLDS| C
    SN -->|HOLDS| R

    C -->|HOLDS| K[Task records]
    C -->|HOLDS| CE[Coordinator Executor]
    K -->|HOLDS| CF[Work / Completion Futures]
    K -->|HOLDS| TM[Timer]
    K -->|HOLDS| RT[Retry records]
    K -->|HOLDS| RL[Completion relays]

    V -->|HOLDS| J[Current and detached Jobs]
    J -->|HOLDS| TH[Warmup Thread]
    TH -->|DELEGATES| P[Provider request]
    K -->|DELEGATES| P
    P -->|CREATES| HTTP[Local connection]

    G -->|PUBLISHES| OP[E03 Opening]
    PG[E04 StagePage] -->|CONSUMES| OP
    DC[E02 Display cursor] -->|CONSUMES| OUT[E01 Session Output]
    PG -->|PUBLISHES| MW[Window stack]
    MW -.->|OBSERVES| PR[Presentation receipt]

    AU[A12 Original R02 Gateway conclusion authority] -.->|FORMS| TC[B11 Formal Attempt conclusion record]
    TC -.->|CONCLUDES| T
    TC -.->|RELEASES| RR[Gateway-wide release unestablished]
    GE -.->|CONCLUDES| EX[Application Exit qualification]
```

图中的 Future 共同引用、资源引用及观察引用均不自动建立所有权转移。图中 `FORMS`、`CONCLUDES` 与 `RELEASES` 虚线表示尚未证实的可执行关系。A12 是原 Gateway Owner 的逻辑角色。A12 → B11 → A06 仅适用于符合 P01 或 GC-2A 全部条件的精确 Attempt。图示为主要路径，边表记录更细的源码关系。

---

## 4.2 源码证据索引

下表编号用于后续节点和边矩阵，均指向本轮授权 Tree 对应的源码行范围。

| 编号 | 文件与范围 | 主要证据 |
|---|---|---|
| S01 | [app.py:33–165](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/app.py#L33) | Exit Boundary、观察与否决 |
| S02 | [app.py:167–260](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/app.py#L167) | Gateway 持有、Window、页面挂载 |
| S03 | [product_gateway.py:62–199](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L62) | Operation、Stage、Disposition、Custody |
| S04 | [product_gateway.py:237–401](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L237) | Gateway 根、Claim、提交、发布 |
| S05 | [product_gateway.py:479–701](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L479) | 新建、Restore、Attempt、Save |
| S06 | [product_gateway.py:702–818](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L702) | ADOPT 发布与 readiness |
| S07 | [product_gateway.py:819–1069](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L819) | D3、调用资格、结果归属 |
| S08 | [product_gateway.py:1071–1236](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L1071) | Opening、Input、Retry、Display |
| S09 | [product_gateway.py:1245–1512](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L1245) | Leave、Session、证据与 Close |
| S10 | [creation_custody.py:18–218](D:/Ankorgine-CognitiveWorld/src/cognitive_world/runtime/creation_custody.py#L18) | Attempt 全生命周期 |
| S11 | [creation_custody.py:219–280](D:/Ankorgine-CognitiveWorld/src/cognitive_world/runtime/creation_custody.py#L219) | 构造和处置证据辅助路径 |
| S12 | [host.py:61–205](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/host.py#L61) | Runtime 构造、Session.close |
| S13 | [host.py:235–401](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/host.py#L235) | 冷恢复及异常展开 |
| S14 | [host.py:404–539](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/host.py#L404) | 新建世界及异常展开 |
| S15 | [async_coordinator.py:103–244](D:/Ankorgine-CognitiveWorld/src/cognitive_world/player/async_coordinator.py#L103) | 任务、Timer、提交 |
| S16 | [async_coordinator.py:247–416](D:/Ankorgine-CognitiveWorld/src/cognitive_world/player/async_coordinator.py#L247) | 执行、完成、取消 |
| S17 | [async_coordinator.py:417–555](D:/Ankorgine-CognitiveWorld/src/cognitive_world/player/async_coordinator.py#L417) | Retry、Relay、Close |
| S18 | [async_coordinator.py:559–613](D:/Ankorgine-CognitiveWorld/src/cognitive_world/player/async_coordinator.py#L559) | 生命周期证据 |
| S19 | [runtime.py:447–521](D:/Ankorgine-CognitiveWorld/src/cognitive_world/runtime/runtime.py#L447) | Runtime、Session、写入封闭 |
| S20 | [model_warmup.py:23–172](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/model_warmup.py#L23) | Job、Worker、Provider |
| S21 | [model_warmup.py:202–345](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/model_warmup.py#L202) | Binding、Job 替换及观察 |
| S22 | [model_warmup.py:346–474](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/model_warmup.py#L346) | Detach 历史及失败保留 |
| S23 | [pages.py:334–445](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/pages.py#L334) | Entry、Restore 轮询 |
| S24 | [pages.py:445–710](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/pages.py#L445) | StagePage、Opening、输出 |
| S25 | [pages.py:721–898](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/pages.py#L721) | Save、Input、Retry、UI 状态 |
| S26 | [ollama.py:104–127](D:/Ankorgine-CognitiveWorld/src/cognitive_world/dialogue/ollama.py#L104) | HTTP Transport |
| S27 | [cold_restore.py:56–121](D:/Ankorgine-CognitiveWorld/src/cognitive_world/runtime/cold_restore.py#L56)、[192–241](D:/Ankorgine-CognitiveWorld/src/cognitive_world/runtime/cold_restore.py#L192) | Stage、Publisher、Activation |
| S28 | [recovery.py:29–99](D:/Ankorgine-CognitiveWorld/src/cognitive_world/runtime/recovery.py#L29) | Slot 身份及 Runtime 关系 |
| S29 | [save_manager.py:703–744](D:/Ankorgine-CognitiveWorld/src/cognitive_world/runtime/save_manager.py#L703) | Lease、Stream、弱引用回调 |
| S30 | [management.py:144–398](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/management.py#L144) | Removal、Preview、发布归属 |
| S31 | [gateway.py:40–134](D:/Ankorgine-CognitiveWorld/src/cognitive_world/presentation/gateway.py#L40) | 输出接收与保留 |
| S32 | [widgets.py:80–174](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/widgets.py#L80) | 动画、Qt Timer、完成信号 |
| S33 | [service.py:365–429](D:/Ankorgine-CognitiveWorld/src/cognitive_world/player/service.py#L365) | 既有 Event 交付恢复路径 |

---

# 5. Owner Root 节点证据表

以下使用稳定的审查编号，表示一类精确实例化的责任节点。实际核算时，同一类中的不同对象、发生次数和 generation 必须分别识别。

表中“承担者”表示现有责任持续归属或实际证据持有位置。没有明确业务责任依据时，保留 `U`，不从对象引用反推新的 Owner。

## 5.1 Application 与 Gateway

| ID | 责任、原 Owner / 当前承担者 | 起源 → 目标；创建者 / 首持有者 | 发布、保留及失败窗口 | 执行者与终态条件 | 证据 |
|---|---|---|---|---|---|
| A01 | 应用退出评估；Application / 原 Application | main → ExitBoundary；main / app | `app._creation_exit_boundary`；构造前失败缺少该根 | Boundary 原请求；完整退出条件未成立 | V/U S01–02 |
| A02 | Gateway 管理责任；Gateway / 原 Gateway | main → Gateway；main / 局部变量 | 由 Boundary 持有；构造失败可能只有错误路径 | 原 Gateway；完整关闭与责任结论分离 | V/S S02、04 |
| A03 | 操作执行；原 Gateway / 原 Gateway | 业务入口 → Operation；Gateway / claim | `_operation_history`；保留失败和阶段 | 精确 claim owner；自身阶段结算 | V S03–04 |
| A04 | Gateway 执行设施；Gateway / 原 Gateway | 初始化 → Executor；Gateway / `_executor` | 构造后赋值；部分初始化覆盖不足 | Gateway 既有关闭操作；实际设施终结未证 | V/U S04、09 |
| A05 | 提交与结果；对应操作 Owner / 原 Owner | Stage → Future；Executor / submit 调用 | Stage result、业务槽；接受后发布失败 | 原提交与结果处理路径；接受、回调、结果分别结算 | V/S S04–05 |
| A06 | CreationAttempt；R02 Gateway / 原 Gateway | creation claim → Attempt；Gateway / acquire_attempt | `_creation_attempts`；先于 Warmup、submit | 原授权路径；P01/GC-2A 或独立合同 | V/U S05、10 |
| A07 | ADOPT/REJECT；原 Gateway / 原 Gateway | Entry Future → disposition；Gateway / Operation | Operation.disposition；保留子阶段与异常 | 原 invocation；domain 与 publication 分别终结 | V S06–07 |
| A08 | Session custody；原 Gateway / 既有承担者 | disposition → Session；Host / disposition | `_session_custody`；未发布时可能仅由 disposition 持有 | 原授权 Session Actor；close 与正式释放分离 | V/S S06–09 |
| A09 | D3 条件关闭；原 Gateway / 原 Gateway | cutoff + disposition → grant；Gateway / disposition | D3 grant、close stage；可能失效或未进入 | 精确原 invocation；有限条件下单次执行 | V/U S07 |
| A10 | Close；原 Gateway / 原 Gateway | close → close claim；Gateway / `_close_operation` | 阶段、碰撞、异常历史；碰撞可阻止全部效果 | 原 close 调用；逐阶段结果 | V S09 |
| A11 | 管理操作；原 Gateway 管理范围 / 原组件 | Preview、Token → Removal；Management / 内部槽 | 精确 Token、Claim、Future；不确定提交需保留 | 原准入操作及被委派 worker；精确结果终结 | V/S S30 |
| A12 | 原 R02/Gateway 结论权限；原 Gateway Owner / 原 Gateway | P01 或 GC-2A → 精确 A06；现有 Owner 的逻辑角色 | 适用范围由规范规定；未证实可执行的结论发布 | 仅原 Owner 且全部适用条件满足；唯一有效 B11 | V（规范）/ U（实现），P01、GC-2A、B2.6 |

### 重要发现

**V**

Gateway 的 `lifecycle_evidence()` 在 [product_gateway.py:1373–1408](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L1373) 从 `_session_custody.values()` 收集 Session，并分别读取其 Coordinator。

**S**

当 disposition 已持有精确 Session，但正常 custody 发布未完成时，该 Session 的身份可能经由 disposition 或 Attempt 仍然可发现，却未经过相同的 Session → Coordinator 聚合路径。

这需要在责任发现合同中明确覆盖。不能以普通 Session 列表为空证明没有此类历史义务。

---

## 5.2 CreationAttempt、Host 与构造资源

| ID | 责任、原 Owner / 当前承担者 | 起源 → 目标；创建者 / 首持有者 | 发布、保留及失败窗口 | 执行者与终态条件 | 证据 |
|---|---|---|---|---|---|
| B01 | 创建执行；R02 Gateway / 原 Gateway | Attempt.execution → Host；Gateway / Attempt | ContextVar、执行事实及异常 | 原 Callable；Callable 与 Callback 分别终结 | V S05、10 |
| B02 | 世界构造资源；原 Attempt 范围 / 原 Owner | Host → World、Cognition、Registry、Memory、History、Clock、Fence；Host / 局部变量 | 角色循环 retain；构造与 retain 有间隔 | 原构造路径；逐项效果核算 | V/S S14 |
| B03 | Runtime 构造；原 Attempt 范围 / 原 Owner | Context → Runtime；Host / Runtime 局部变量 | `object.__new__` 后先 retain，再初始化 | 原 Assembly；初始化及后续适用责任 | V S12 |
| B04 | Restore Stage；原 Attempt 范围 / 原 Owner | SaveManager → stage inputs、Stage；ColdRuntimeFactory / 局部变量 | Fence、Memory、Inputs、Stage 分别登记 | 原冷恢复路径；Stage 责任独立 | V/S S13、27 |
| B05 | Runtime Activation / Slot；原适用 Owner / 原承担者 | Publisher → Runtime、Slot；Publisher / Slot 构造路径 | Slot.__new__ 留存；激活部分失败 | 原激活权限；R03 责任独立 | V/U S27–28 |
| B06 | Lease；SaveManager 相关责任 / 原承担者 | Runtime → Stream、Manifest；SaveManager / Stream | Stream retain；打开后、登记前存在窗口 | 既有 Lease Actor；关闭、清单与释放分别核算 | V/S S29 |
| B07 | Output / Service；原 Attempt 范围 / 原 Owner | Host → Output、Service、Presentation；Host / 构造辅助方法 | 初始化前 retain，部分子对象在 finally 留存 | 原构造路径；输出和服务义务分别核算 | V S11、13–14 |
| B08 | Task Coordinator 及 Executor；原责任 Owner / 原承担者 | Host → Coordinator、Executor；Host、Coordinator / 构造记录 | Coordinator 先登记；Executor 由 finally 补充既有构造记录 | 原 Session/Coordinator 权限；设施终结另证 | V/U S11、15 |
| B09 | Session 构造；原 Attempt 范围 / 原 Owner | Host → Session；Host / 构造记录 | 初始化前 retain；结果随后经 Future 发布 | 原 Construct/Disposition Actor；精确 Session 结算 | V S11、13–14 |
| B10 | 构造失败展开；原 Attempt Owner / 原 Owner | exception → close、freeze、stop；Host/Publisher / 原异常路径 | disposal_attempted、failed、unknown | 仅既有展开路径；正式处置和释放未证 | V/U S11、13–14、27 |
| B11 | 正式 Attempt 结论记录；结论证据 | A12 在适用条件下形成记录 → 精确 A06 | 当前仅发现诊断及事实记录；正式记录的形成和保留未证实 | 仅原 Owner 按 P01 或 GC-2A 形成唯一有效结论 | U S10、P01、GC-2A、B2.6 |
| B12 | Attempt 保留的资源角色记录及资源效果证据 | A06 → 精确角色与对象、逐角色效果；Attempt 写入和持有 | retain 和 resource_effect 分阶段记录；构造或登记失败的覆盖仍有限 | 既有 Host 构造路径与 Attempt 记录操作；已记录事实供观察，责任终结另证 | V S10–11（creation_custody.py 51–89、114–117、219–250） |

### 构造失败边界

**V**

`construct_creation_resource()` 在 [creation_custody.py:232–250](D:/Ankorgine-CognitiveWorld/src/cognitive_world/runtime/creation_custody.py#L232)：

1. 分配对象。
2. 保留其身份。
3. 调用初始化方法。
4. 在 `finally` 中检查 Coordinator Executor 和 Service Presentation 子对象。
5. 正常完成后记录 initialized。

这是当前较强的局部 custody 机制。

但不能扩大解释为所有构造器都具有相同保证。

### 已识别的其他失败窗口

| 路径 | 实际顺序 | 剩余风险 |
|---|---|---|
| 新建基础对象 | 多个对象构造后集中登记 | 早期构造异常可能阻止后续集中登记 |
| Runtime | 分配、retain、初始化 | 初始化中产生的其他子义务仍需覆盖 |
| 冷恢复 | Stage、Activation、Slot、后续服务构造 | 已激活 Runtime 与后续 Session 构造失败需分开核算 |
| Host 异常展开 | Coordinator.close 后 Runtime.freeze | 前一关闭异常可阻断后续 freeze |
| Lease | 打开 Stream 后登记 | 打开成功但登记失败不能推定没有资源 |
| Lease 回收 | weakref callback 关闭 Stream | 依赖对象实际生存期及回调执行 |

**S**

特别需要注意 Lease 与 Attempt 历史保留之间的关系。

`save_manager.py:738–744` 通过 Runtime 弱引用关联释放回调。Attempt 可能同时持有 Runtime 的强引用。

因此，不能通过预期垃圾回收发生来证明 Lease 的释放。保留历史证据和资源寿命之间是否存在实际持续耦合，需要独立决定，但本轮不授权改变任何引用或清理策略。

---

## 5.3 Session、Coordinator 与 Runtime

| ID | 责任、原 Owner / 当前承担者 | 起源 → 目标；创建者 / 首持有者 | 发布、保留及失败窗口 | 执行者与终态条件 | 证据 |
|---|---|---|---|---|---|
| C01 | Session Close；原 Session 范围 / 既有承担者 | close → Session 快照；Session / `_close_state` | 保存首次结果、异常与 traceback | 首次合法 close；两个阶段独立 | V S12 |
| C02 | Runtime 写入控制；Runtime / 原 Runtime | Session → Runtime Fence；Runtime / Session | Session 状态、generation、fence | Runtime 既有权限；禁止后续适用写入 | V S19 |
| C03 | Task；原任务业务 Owner 未完全证明 / Coordinator 持证 | Request → Record；Coordinator / 局部记录 | `_by_handle`、`_by_request` | 原 Task 路径；执行与交付分开 | V/U S15–16 |
| C04 | Timeout；任务原范围 / Coordinator | Record → Timer；Coordinator / record.timer | 先保存 Timer，再 start | 原 expiry callback；到期、取消、线程终结分离 | V S15–16 |
| C05 | 任务提交；原任务范围 / Coordinator | Record → Executor work；Executor / submit 返回 | record.work；接受和返回间存在窗口 | 原 worker；Callable、Future、交付分别结算 | V/S S15–16 |
| C06 | Completion；任务原范围 / Coordinator | Record → completion Future；Coordinator / Record | 持有完成对象；同步 callback 可重入 | 原完成逻辑；回调完成需另证 | V S16 |
| C07 | Retry；原交付范围 / Coordinator | Retry request → RetryEvidence；Coordinator / record.retries | 提交前追加记录；提交异常保留 UNKNOWN | 既有 retry 资格；handoff、work、callback 分离 | V S17 |
| C08 | Relay；原交付范围 / Coordinator | Source Future → View Future；Coordinator / record.relays | 注册前记录关系；登记可同步回调 | 原 relay；源与输出 Future 独立 | V S17 |
| C09 | Coordinator Executor；设施责任 / 原承担者 | 初始化 → Executor；Coordinator / `_executor` | shutdown request、活动事实 | Coordinator.close；真实设施终结未证 | V/U S15、17–18 |
| C10 | 已提交交付；原业务/交付 Owner / 既有承担者 | Event → Output；Service / 本地交付记录 | 既有交付路径；页面接收独立 | 原合法交付路径；目标回执未证 | V/U S31、33 |

### 关键限制

**V**

`async_coordinator.py:206–214` 的实际顺序是：

```text
按 Handle 登记
按 Request 登记
创建 Timer
保存 Timer
Timer.start()
记录 admission ENTERED
Executor.submit()
保存 work Future
```

这证明 Timer 与 Executor 提交是两个独立责任生产点。

**S**

在 Timer 已启动、Executor 尚未取得可发布 Future 的时间段，任务可能已经具有异步存活义务。

仅检查 `record.work` 是否存在，不足以证明不会有后续活动。

**V**

`async_coordinator.py:545–555` 调用：

```python
self._executor.shutdown(wait=False, cancel_futures=True)
```

`lifecycle_evidence()` 在第 613 行仍使用 `"UNKNOWN"` 描述设施终结。

这与 P4.3 的证据边界保持一致。

---

## 5.4 Warmup View 与 Shared Job

| ID | 责任、原 Owner / 当前承担者 | 起源 → 目标；创建者 / 首持有者 | 发布、保留及失败窗口 | 执行者与终态条件 | 证据 |
|---|---|---|---|---|---|
| D01 | View Binding；原 View / View | start → Job；View / 绑定局部变量 | `_job`、`_key`、binding scope | 原授权 start；绑定效果 | V S21 |
| D02 | Shared Job；既有共享责任范围 / 实际 Job 记录 | Key → Future/Job；Warmup / `_JOBS` | 唯一 Job ID、Future；同键可替换 | 原 Worker；Job 本地结果与责任释放分离 | V/U S20–21 |
| D03 | Worker Thread；Job 执行范围 / Job | Job → Thread；Warmup / job.warmup_worker | start 前记录 Thread；start 异常为 UNKNOWN | 原 Thread；Worker body 与 Thread 终结分离 | V S20–21 |
| D04 | 历史 Detach；原 View / View | Binding → DetachOperation；View / `_detach_operations` | 历史 Job、Subscription、Attempt 关系 | 仅原局部 detach 权限 | V S22 |
| D05 | Provider 请求；原调用范围 / 本地调用链 | Worker → Provider HTTP | 栈内请求及返回；独立长期身份不足 | 原调用者；请求与服务终结分离 | V/U S20、26 |

### 新发现的关键历史覆盖问题

**V**

[model_warmup.py:313–330](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/model_warmup.py#L313) 的生命周期发现集合包含：

- 每一条 `_detach_operations` 中的 Job。
- 当前 `_job`。

[model_warmup.py:277–311](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/model_warmup.py#L277) 允许符合现有条件的显式 retry 创建同键替代 Job。

**S**

以下路径需要单独核算：

```text
View 绑定 Job A
    ↓
Job A Future 失败
    ↓
未形成对应 detach 历史
    ↓
显式 retry 建立同键 Job B
    ↓
_JOBS[key] 指向 B
    ↓
View._job 指向 B
```

如果 A 没有其他可发现的历史保留关系，当前 View 的观察集合未必仍能覆盖 A。

尤其是 `_infer()` 完成 Future 与 `_run_job()` 在 `finally` 写入 body_finished 之间存在独立顺序。

因此，不能由原 Future 已失败推导旧 Worker 已退出，也不能由共享映射只剩 B 推导 A 的历史义务已完成。

这是 **Owner Root 历史完整性缺口**，本轮不将其升级为已经动态确认的历史责任丢失事件。

---

## 5.5 Delivery、Page、Transport

| ID | 责任、原 Owner / 当前承担者 | 起源 → 目标；创建者 / 首持有者 | 发布、保留及失败窗口 | 执行者与终态条件 | 证据 |
|---|---|---|---|---|---|
| E01 | Output；原交付责任范围 / Session Output | Service → 消息批次；Presentation / Output | 本地输出集合；接收后仍需下游交付 | 既有 Presentation；本地接收 | V S31、33 |
| E02 | Display cursor；Gateway / Gateway | Output → DisplayEntry；Gateway / 局部 entries | `_display_counts`；推进后下游可能失败 | 合法读取调用；消费记录 | V S08 |
| E03 | Opening；Gateway 原 disposition / 原 Owner | Session package → opening | disposition、`_opening_pending`、consumed | `take_opening()`；单次消费 | V S06、08 |
| E04 | Page 创建；UI 导航范围 / Window 构造调用 | Route → Page；MainWindow / 局部构造 | 构造返回前未进入页面缓存 | 原 UI 构造路径；构造结果 | V S02、24 |
| E05 | Page 挂载；Window / Window | Page → stack；MainWindow / stack | addWidget、setCurrentWidget、缓存依次发生 | 原 Window；挂载及选择 | V S02 |
| E06 | Presentation；精确最终 Owner 未建立 / Page 持有局部状态 | 文本 → 动画组件；StagePage / widget | 动画、完成信号；无统一上游正式回执 | 既有 UI；最终适用确认未知 | V/U S24、32 |
| E07 | Qt 延迟活动；原 Page 业务范围 / Qt 父对象、页面 | UI 请求 → QTimer；Page / Widget | Page Timer、局部 Timer、Qt parent | 原回调；停止及待派发事件需区分 | V/U S23–25、32 |
| E08 | HTTP 请求；原调用范围 / 调用栈 | Provider 方法 → 请求；Transport / 局部变量 | 函数内请求、响应和异常 | 原请求；确切处置结果 | V/U S26 |
| E09 | Transport 连接；原调用范围 / 本地连接对象 | 本地调用 → HTTPConnection | 局部连接及 finally；历史留存未建立 | 原调用者；连接关闭证据 | V/U S26 |
| E10 | Provider 服务实例；U / U | 服务端实例身份未建立 | 无已验证的统一实例所有权记录 | 未确认；不得推定 Application 有权终止 | U |

---

# 6. Graph Edge Evidence

以下列出主要实际边及不能成立的结论边。

| Edge | Origin → Target | 关系 | 依据 | 判定 |
|---|---|---|---|---|
| G01 | A01 → A02 | HOLDS | S01、S02 | V |
| G02 | A01 → A02 生命周期证据 | OBSERVES | S01、S09 | V |
| G03 | A02 → A03 | CREATES / HOLDS | S04 | V |
| G04 | A02 → A04 | CREATES / HOLDS | S04 | V |
| G05 | A03 → A06 | CREATES / PUBLISHES | S05 | V |
| G06 | A03 → A04 → A05 | DELEGATES / PUBLISHES | S04–05 | V |
| G07 | A06 → A05 | HOLDS | S05、S10 | V |
| G08 | A05 → Attempt.worker_exited | DELEGATES | S05、S10 | V |
| G09 | A06 → B01 | DELEGATES | S05、S10（product_gateway.py 584–604、creation_custody.py 200–218） | V |
| G09a | B01 → B02–B09（构造路径直接创建或调用对应生产者） | CREATES（Runtime、Coordinator、Session 等）/ DELEGATES（含冷恢复与 Lease） | S11–14、S27–29（host.py 82–89、321–333、386–393、419–430、526–530） | V，覆盖有限 |
| G09b | A06 → B03、B08、B09 | HOLDS | S10–14（creation_custody.py 51–60、114–117、232–250） | V，限实际成功登记的对象 |
| G09c | A06 → B12 | HOLDS | S10（creation_custody.py 51–89、114–117） | V，覆盖有限 |
| G09d | A08 → B09 | HOLDS | S06、S09（product_gateway.py 791–807、1261–1273） | V，限已发布 custody |
| G09e | B09 → B03、B08 | HOLDS | S12–14（host.py 141–151、386–393、526–530） | V |
| G10 | B04 → B05 | DELEGATES / PUBLISHES | S27–28 | V |
| G11 | B06 → Lease release callback | DELEGATES | S29 | V |
| G12 | B10 → Coordinator、Runtime | CLOSES | S13–14、S27 | V，条件执行 |
| G13 | A07 → A08 | PUBLISHES | S06 | V |
| G14 | A07 → A09 | HOLDS | S07 | V |
| G15 | A09 → C01 | CLOSES | S07、S12 | V，限原授权 |
| G16 | A10 → D01、C01、A04 | CLOSES | S09 | V，分阶段 |
| G17 | C01 → C09、C02 | CLOSES | S12、S17、S19 | V，独立效果 |
| G18 | C03 → C04 | CREATES / HOLDS | S15 | V |
| G19 | C03 → C05 | DELEGATES / HOLDS | S15 | V |
| G20 | C03 → C06 | SETTLES | S16 | V，仅结果 |
| G21 | C03 → C07 | CREATES / DELEGATES | S17 | V |
| G22 | C06 → C08 | DELEGATES | S17 | V |
| G23 | D01 → D02 | HOLDS | S21 | V |
| G24 | D04 → D02 | HOLDS | S21–22 | V，已登记历史 |
| G25 | D02 → D03 | CREATES / HOLDS | S20–21 | V |
| G26 | D03 → D05 → E08 | DELEGATES | S20、S26 | V |
| G27 | E08 → E09 | CREATES / CLOSES | S26 | V，调用效果 |
| G28 | E02 → E01 | CONSUMES | S08、S31 | V |
| G29 | E04 → E03 | CONSUMES | S08、S24 | V |
| G30 | E04 → E06 | CREATES | S24、S32 | V |
| G31 | E05 → E04 | HOLDS | S02 | V |
| G32 | E06 → 正式展示回执 | SETTLES | S24、S32 | U |
| G33 | A12 → B11 | FORMS | P01、GC-2A、B2.6 | U，规范仅允许原 Owner 在精确适用范围内形成结论，执行机制未证实 |
| G33a | B11 → A06 | CONCLUDES | P01、GC-2A、B2.6 | U，待证实的正式记录仅可结论其精确 Attempt |
| G34 | B11 → Gateway 全部责任 | RELEASES | 无相应普遍权限 | U |
| G35 | A01 → 最终退出资格 | CONCLUDES | S01、H14.8 | U，当前否决 |
| G36 | E09 → E10 服务终止 | RELEASES | 未建立 | U |

**核心结论：** 已验证的创建、委派、持有及消费边较多；正式 `CONCLUDES` 和 `RELEASES` 边明显不足。

---

# 7. Responsibility-Producing Boundary Audit

## 7.1 异步边界与回调

| 生产边界 | 责任产生时点 | 效果前身份及保留 | 失败及后续子责任 | 目前能否证明不再增长 |
|---|---|---|---|---|
| Gateway Executor 构造 | 构造产生设施时 | Gateway 局部初始化 | 构造部分失败可能早于完整根发布 | U |
| Gateway.submit | 提交进入外部边界 | Claim / Stage 已存在 | 接受后返回或发布失败；Callable 可晚于原调用 | 否 |
| Creation callback 注册 | 注册进入时 | Attempt、Future 已有关联 | Future 已完成时回调可同步执行 | 仅局部 |
| Creation Future 完成 | 进入完成流程 | Attempt 已保留 Future | 可能触发同步结果和异常记录 | 否 |
| Coordinator.submit | Timer 之后的提交边界 | Task Record 已登记 | 接受不确定，可能迟到执行 | 否 |
| Timer.start | Timer 启动调用 | record.timer 已保存 | 到期回调、取消竞争、线程退出 | 否 |
| Completion.set_result | Future 完成调用 | Record 持有 completion | 同步 relay、回调重入 | 否 |
| Retry.submit | handoff 进入 | RetryEvidence 已追加 | Worker、取消回调、delivery Future | 否 |
| Relay 注册 | add_done_callback | relay 关系先登记 | 源 Future 已完成时同步执行 | 局部 |
| Warmup Thread.start | 进入 start | Job、Thread、启动状态已保存 | 失败为 UNKNOWN；Worker 可提前运行 | 否 |
| HTTP request | 进入请求调用 | 主要为调用栈内身份 | 部分发送、超时、外部继续执行 | 否 |

**V**

Gateway `_run_stage()` 在 [product_gateway.py:345–377](D:/Ankorgine-CognitiveWorld/src/anchor_desktop/product_gateway.py#L345) 明确区分：

- 调用进入。
- 外部调用结果不确定。
- 返回结果待发布。
- 发布失败。
- 最终阶段证据。

这保留了 F1 已接受的行为，也说明单看当前 Future 槽不足以覆盖 handoff 责任。

## 7.2 构造、消费和交付边界

| 生产边界 | 首次效果 | 身份建立 | 故障窗口 | 必要终态证明 |
|---|---|---|---|---|
| Host 基础对象 | 对象构造 | 后续按角色 retain | 批量登记前失败 | 每个实际产生资源的身份 |
| Runtime 构造 | 初始化及安装 | 初始化前保留 Runtime | 子资源部分产生 | 初始化效果与剩余义务 |
| Cold activation | Runtime.start | Stage 和 Runtime 已存在 | start 后 Slot 构造失败 | Activation、Slot、原限定展开结果 |
| Lease | Stream 打开及锁定 | 打开后登记 | Stream、锁、manifest 部分成功 | 精确 Lease 结算 |
| Session 构造 | 初始化 | 初始化前 retain | 已有 Coordinator、Output 等 | Session 与子资源独立核算 |
| Opening consumption | 更改消费标记 | disposition 已存在 | 消费后 Page 构造失败 | 适用下游回执 |
| Display cursor | 推进计数 | Gateway 本地状态 | 上游已消费、Page 尚未接收 | 精确目标接收 |
| Page construction | 创建 Widget、Timer 等 | Page 尚未完成发布 | 构造中产生多个子对象 | Page 与子活动处置 |
| Mounting | addWidget | 局部 Page 已存在 | 挂载、切换、缓存部分成功 | 精确目的地结果 |
| Presentation | 启动动画或输出显示 | Widget 局部状态 | 动画中断、页面离开、派发中断 | 适用展示回执 |

## 7.3 最值得关注的同步回调

**V**

Coordinator 的 `_finish()` 和 `_cancel()` 分别在第 372、405 行完成 Future。

`_future_view()` 在第 540–542 行保存 relay 关系并注册 callback。

`lifecycle_evidence()` 在第 574–613 行检测当前线程是否仍持有外层锁，并在重入情况下跳过实时 Future 和 Timer 采样。

这是 P4.3 已建立的保护。

**S**

该保护解决了锁内重入采样问题，不能进一步证明：

- 所有 callback 均已注册。
- 没有其他合法 callback 仍可执行。
- 已完成 Future 不会触发新的 relay。
- 下游交付已确认。
- 已提交设施已经终止。

本轮未发现要求改变 P4.3 锁设计的证据。

---

# 8. Owner Root Completeness Matrix

本表中的 `COMPLETE` 必须对应明确、封闭的责任范围，不允许用当前空集合代替完整性证明。

| Owner Root | 当前分类 | 已覆盖 | 缺失 |
|---|---|---|---|
| Application Exit Boundary | PARTIAL | Gateway 保留、失败、观察、否决 | 正向资格及完整根覆盖 |
| Gateway Operation | PARTIAL | Claim、Stage、原异常、历史 | 所有未发布及迟到子责任 |
| Gateway Executor | PARTIAL | 构造、提交、shutdown 调用 | 实际设施与 Worker 终结 |
| CreationAttempt | PARTIAL | 原 Owner、Future、资源、回调、失败 | 完整资源图及正式结论 |
| Host Partial Construction | PARTIAL | 部分预登记、初始化失败证据 | 所有构造窗口及嵌套子资源 |
| Cold Restore / Slot | PARTIAL | Stage、Publisher、Slot、Activation | 完整 R03 责任结论 |
| Lease / Persistence | PARTIAL | Stream、Manifest、释放回调 | 完整资源终结与发现路径 |
| Session Custody | PARTIAL | 正常采用及历史 custody | 未完整发布的 Session 子图 |
| D3 | PARTIAL | 原 Invocation 的有限条件关闭 | 放弃、过期及其他剩余责任 |
| Runtime / Fence | PARTIAL | 写入封闭及 Session generation | 其他执行者、正式责任释放 |
| Coordinator Task | PARTIAL | Task、工作、完成、Retry、Relay | 所有子责任封闭证明 |
| Coordinator Executor | PARTIAL | 请求及部分执行证据 | 实际 Executor 终结 |
| Warmup View | PARTIAL | 当前绑定、Detach 历史 | 未经 Detach 的替换历史 |
| Shared Job | PARTIAL | Job ID、Future、Worker、Thread | 完整共享历史与 R07 结论 |
| Provider Local Request | PARTIAL | 局部请求和连接 | 跨调用历史、迟到执行 |
| Provider Service Instance | UNKNOWN | 未建立完整实例身份 | Owner、适用性、终结权 |
| Opening / Display | PARTIAL | 发布、消费、游标 | 下游连续回执 |
| Page / Qt Dispatch | PARTIAL | 构造、挂载、部分 Timer | 全部待派发活动及最终确认 |
| End-to-end Presentation | UNKNOWN | 可见局部展示机制 | 统一授权终态及接收证明 |
| Formal Attempt Conclusion | UNKNOWN | 有限规范权限 | 可执行的完整形成机制 |
| Final Exit Qualification | UNKNOWN | 已有否决与诊断 | 全范围有效形成边界 |

没有将任何全局责任根提升为 `COMPLETE`。

这并不否定现有局部合同的已验收结果。F1、F2、P4.3 和 P4.4-A 验收范围均小于本轮全局责任完整性要求。

---

# 9. Missing Authority and Evidence Matrix

| Gap | 已有证据 | 缺少的证据或权限 | 当前处理 |
|---|---|---|---|
| M01 Root completeness | 组件历史及局部快照 | 全部责任生产者和子关系的完整性证明 | UNKNOWN |
| M02 Accepted but unpublished | Stage、handoff 状态 | 精确接受及最终结果 | UNKNOWN |
| M03 Historical Warmup Job | 当前 Job、Detach 历史 | 未经 detach 替换的历史覆盖 | UNKNOWN |
| M04 Partial Host construction | 部分 retain、失败事实 | 全部早期资源及异常展开的可发现性 | UNKNOWN |
| M05 Gateway Executor | shutdown request/return | 独立 Worker、Executor termination | UNKNOWN |
| M06 Coordinator Executor | Task 和 shutdown evidence | 设施终结及完整 callback 覆盖 | UNKNOWN |
| M07 Provider | 本地 HTTP 事实 | 服务身份与管理权限 | UNKNOWN |
| M08 D3 expired grant | Invocation、Grant 历史 | 失效后合法继续路径 | BLOCKED |
| M09 Gateway Close collision | 精确碰撞及原失败 | 后续未进入阶段的独立执行资格 | BLOCKED |
| M10 Delivery | Output、消费状态 | 目的地和展示回执 | UNKNOWN |
| M11 Formal Attempt | P01、GC-2A、blockers | 正式、唯一、有效的结论形成 | UNKNOWN |
| M12 Normal/failed Attempt | 执行与失败记录 | 超出 P01/GC-2A 的结论权限 | UNRESOLVED |
| M13 Responsibility release | 部分本地关闭 | 原责任正式释放条件 | UNRESOLVED |
| M14 Snapshot validity | 组件快照 | 跨组件结论有效性 | UNKNOWN |
| M15 Qt termination | Window/Qt 否决 | 正向退出权限及必要派发完成 | BLOCKED |
| M16 Process termination | 未建立全局结论 | 独立进程结束合同 | UNRESOLVED |

---

# 10. Final Qualification Feasibility

## 10.1 Sealed Owner Scope 是否可行

**D**

作为未来设计方向，具备可行性。

**S**

当前实现不能证明该模型已经成立。

建议未来审查各个 Owner Scope 是否满足以下最小条件：

| 条件 | 必须证明的内容 | 当前情况 |
|---|---|---|
| Q1 适用范围 | 已识别所有适用生产者和责任根 | 未完成 |
| Q2 准入封闭 | 不再接受新的普通业务 | 部分已有 |
| Q3 既有工作核算 | 已接收工作及其未发布结果可发现 | 部分已有 |
| Q4 子责任封闭 | 已存在生产者不能产生未核算子责任 | 未证明 |
| Q5 独立终态 | Executor、Worker、Provider、回调、交付分别满足适用终态 | 未完成 |
| Q6 责任结论 | 原 Owner 已取得并合法形成必要结论 | 未完成 |
| Q7 最终有效性 | 从资格核验到最终决定及终止期间证据仍有效 | 未证明 |

任何未知条件均阻止正向退出。

## 10.2 为什么只读快照不足以建立最终结论

以下为静态可达的时序风险。

### 情况 A：迟到回调

```text
Gateway 观察已完成
    ↓
Coordinator Future 完成
    ↓
同步 Relay 进入
    ↓
产生新的交付事实
    ↓
Application 使用较早证据形成决定
```

### 情况 B：已接受但未发布

```text
Executor 接受工作
    ↓
调用者尚未发布 Future
    ↓
Application 读取当前业务槽
    ↓
后台 Callable 继续运行
```

### 情况 C：同键替换

```text
Job A 完成 Future
    ↓
Job B 替换共享映射
    ↓
旧 View 绑定被更新
    ↓
旧 Job A 的 Worker 终结证据未纳入当前观察
```

### 情况 D：Qt 派发依赖

```text
上游业务已停止
    ↓
下游仍需要 Qt 事件派发
    ↓
提前结束事件循环
    ↓
必要回执无法再到达
```

上述均属于 **STATIC INFERENCE**。本轮没有通过运行程序验证这些时序。

## 10.3 Check-to-termination Gap

即使未来某一次检查能够返回全部本地义务完成，也仍需解决：

- 检查后是否可能再出现合法回调。
- 原执行者是否仍能产生子义务。
- 共享资源的适用状态是否可能改变。
- 最终决策自身是否产生新的责任。
- Qt 派发关闭后，是否仍有必要确认依赖该派发。
- 从 Qt 退出到进程结束之间，是否存在独立未完成责任。

当前没有足够证据封闭该间隙。

**结论：保留 unconditional veto。**

---

# 11. 是否需要中央权威责任注册表

## 11.1 当前判断

**不建议引入。**

本轮在实际源码中已经验证多组组件拥有自己的精确责任事实：

- Gateway Operation History。
- CreationAttempt Resource Evidence。
- Session Close Snapshot。
- Coordinator Task / Retry / Relay Evidence。
- Warmup Job / Detach Evidence。
- Presentation Output 和本地 Delivery 状态。

这些结构已经提供了构建分布式责任发现的基础。

引入中央权威注册表仍然需要回答：

1. 组件产生效果与中央登记之间如何保持一致。
2. 登记失败时谁继续承担责任。
3. 本地证据和中央记录冲突时采用哪个事实。
4. 中央登记删除是否意味着责任释放。
5. 如何避免将组件原有执行权转移给注册表。

它无法单独解决这些问题，还会增加一个需要证明完整性的生产和发布边界。

## 11.2 推荐的最小架构方向

**DESIGN PROPOSAL**

```text
Application
    │
    │ Read-only discovery
    ▼
Component-owned authoritative roots
    │
    ├── Original responsibility identity
    ├── Existing execution evidence
    ├── Exact child relationships
    ├── Historical unresolved evidence
    ├── Local scope completeness
    └── Applicable conclusion evidence
```

Application 可以聚合这些证据，但不能因此取得原组件的执行、处置、接管或正式释放权限。

如果未来发现某个原责任根无法保留自身必要身份，应先审查该具体根的缺口。只有在证明局部机制确实不足之后，才有理由另行讨论更大的架构抽象。

---

# 12. Recommended Next Phase Sequence

以下仅为建议顺序，不启动任何阶段。

| 顺序 | 建议审查内容 | 目标 |
|---|---|---|
| 1 | OD-1、OD-5 人工决定 | 明确责任身份、持续承担及禁止接管边界 |
| 2 | OD-2、OD-3 人工决定 | 明确 Provider 与交付终态 |
| 3 | OD-4 人工决定 | 区分现有有限结论权限和新增合同需求 |
| 4 | 逐组件 Producer Coverage Review | 补全历史 Job、未发布 Session、构造、Lease、回调发现关系 |
| 5 | OD-6 Scope Validity Review | 明确局部封闭与迟到子责任证明 |
| 6 | Executor / Worker / Transport Evidence Review | 分别确定可接受的终止证据 |
| 7 | Formal Responsibility Conclusion Review | 逐类判断合法结论主体和适用条件 |
| 8 | OD-7 Final Qualification Review | 审查唯一最终决定和实际终止权限 |

不建议直接进入 Application Exit 实现。

目前更适合优先明确 **责任范围是否完整，以及哪些主体具有正式结论权**。

---

# 13. 需要人工批准的七项决定

> 本节及第15节记录原审查时点的决定状态。Project Owner 已于 2026-12-17 逐项批准 OD-1 至 OD-7，现行状态及限制见第16节和独立决定记录。OD-6 仅获方向批准。P4.4-B 验收确认归档内容，实施仍未获授权。

以下措辞可以作为下一轮人工决定草案。

| ID | 建议批准内容 | 保留限制 |
|---|---|---|
| OD-1 | 组件拥有权威责任根，允许非权威发现索引 | 索引无权证明不存在、完成或释放 |
| OD-2 | 按精确服务实例及实际所有权划分 Provider 责任 | 禁止默认取得共享服务终止权 |
| OD-3 | 分离消费、目的地接收、构造、挂载及展示回执 | 具体交付类别的终态仍须定义 |
| OD-4 | 原 Owner 在适用既有权限内形成唯一正式结论 | 不扩大 P01、GC-2A；其他 Attempt 另行决定 |
| OD-5 | 原调用仅在原资格内继续，无通用接管权 | 六类滞留场景无合法路径时继续 BLOCKED / UNKNOWN |
| OD-6 | 采用局部责任范围封闭、选择性版本验证和必要确认 | 不建立全局锁、中央事实注册表或自动恢复 |
| OD-7 | 维持无条件退出否决，分离资格、决定、Qt 退出及进程终结 | 不授权任何生产 READY |

这些决定仍是建议，尚未因本轮调查而自动生效。

---

# 14. Closing Preservation Verification

**VERIFIED FACT**

技术审查完成后，重新独立计算完整结束快照，并与内存中的开始快照逐项比较。

| 保全项目 | 开始 | 结束 | 差异 |
|---|---:|---:|---:|
| Branch | main | main | 0 |
| HEAD | ed40a59f… | ed40a59f… | 0 |
| Parent | 8efbe9f2… | 8efbe9f2… | 0 |
| Index SHA-256 | 9BB60CC5… | 9BB60CC5… | 0 |
| Staged | 0 | 0 | 0 |
| Tracked modifications | 84 | 84 | 0 |
| Untracked | 30 | 30 | 0 |
| Ignored | 1,013 | 1,013 | 0 |
| 完整 Git status | 已记录 | 完全一致 | 0 |
| 全部 refs 及符号关系 | 9 | 9 | 0 |
| Capture | 1 | 1 | 0 |
| Checkpoint | 1 | 1 | 0 |
| Worktree registrations | 4 | 4 | 0 |
| 非 Git 文件 | 1,540 | 1,540 | 0 |
| 文件路径、类型、大小、SHA-256 | 全量 | 完全一致 | 0 |

Git 配置快照摘要前后一致：

```text
FC905301C9EDBB9BAA9BF49468C8C1878D90B8D2DA8EFD201768BD2574C460C6
```

完整快照字段比较结果：

```text
Changed snapshot fields: []
```

本次审查没有：

- 修改或创建仓库文件。
- 修改源码、测试或文档。
- 执行测试、编译、应用程序或 Qt。
- 修改 Index、refs、Git 配置或历史。
- 创建中央注册表或引入新权限。
- 实施 Evidence Sealing 或 Application Exit。
- 启动 P4.5。

本轮保全仅证明新鲜开场快照与结束快照一致。历史来源限制继续保留。

---

# 15. Final Verdict

| 审查问题 | 最终判断 |
|---|---|
| 能否以现有组件权威根为基础继续设计？ | **可以** |
| 是否已证明全部责任均可发现？ | **否** |
| 是否已经证明必须引入中央权威注册表？ | **否** |
| 是否应当引入通用 Successor Authority？ | **不建议** |
| 是否能够形成当前全局有效的最终退出资格？ | **否** |
| 是否应继续保留 unconditional veto？ | **是** |
| OD-1 至 OD-7 是否可以提交人工逐项决定？ | **是** |
| 是否授权实施？ | **否** |

**最终工程建议：继续采用组件拥有证据、Application 只读观察的架构方向。优先闭合责任生产者覆盖、历史身份保留、正式结论权限和证据有效性四项问题。**

当前缺口由实现覆盖、证据完整性和规范授权共同构成。仅增加观察字段不足以完成 Application Exit。

## Preserved Project Status

```text
F1:
ACCEPTED

F2:
ACCEPT WITH EXPLICIT LIMITATIONS

P4.3:
ACCEPTED

P4.4-A:
ACCEPT WITH EXPLICIT LIMITATIONS

D3:
PARTIALLY CLOSED

OD-1 THROUGH OD-7:
RECOMMENDATIONS PREPARED
PENDING INDIVIDUAL OWNER DECISIONS

OWNER ROOT DISCOVERY:
PARTIAL — COMPLETENESS UNPROVEN

APPLICATION EXIT:
PENDING / UNRESOLVED

APPLICATION EXIT VETO:
UNCONDITIONAL

P4.5:
NOT STARTED

IMPLEMENTATION:
NOT AUTHORIZED

PROVENANCE-UNRESOLVED:
PRESERVED

OPENING / CLOSING PRESERVATION:
PASS
```

本轮只读审查至此结束，等待人工决定。

---

# 16. Owner Decision Ratification Addendum — 2026-12-17

项目 Owner 于 2026-12-17 逐项批准 OD-1 至 OD-7，具体权限与限制载于[独立决定记录](APPLICATION_EXIT_OWNER_DECISIONS.md)。本附录仅更新原报告中等待人工决策的状态。原审查时点的发现、证据分类和开场及结束保全结论仍属于原审查。

| 决定 | 批准状态 |
|---|---|
| OD-1 | APPROVED |
| OD-2 | APPROVED |
| OD-3 | APPROVED WITH EXPLICIT LIMITATIONS |
| OD-4 | APPROVED WITH EXPLICIT LIMITATIONS |
| OD-5 | APPROVED |
| OD-6 | DIRECTION APPROVED ONLY |
| OD-7 | UNCONDITIONAL VETO REAFFIRMED |

**OD-1 THROUGH OD-7 RATIFIED — IMPLEMENTATION NOT AUTHORIZED**

归档时仅修正 §4–6 的三处关系表达：由消费者发出 CONSUMES 边，区分原 Gateway 的结论权限与精确 Attempt 及其结论记录，区分 Host 构造执行、实际对象和 Attempt 持有的资源证据。正式结论的可执行关系仍未证实。

| Area | Status |
|---|---|
| F1 | ACCEPTED |
| F2 | ACCEPT WITH EXPLICIT LIMITATIONS |
| P4.3 | ACCEPTED |
| P4.4-A | ACCEPT WITH EXPLICIT LIMITATIONS |
| D3 | PARTIALLY CLOSED |
| Owner Root Discovery | PARTIAL |
| Application Exit | PENDING / UNRESOLVED |
| Application Exit Veto | UNCONDITIONAL |
| P4.5 | NOT STARTED |
| PROVENANCE-UNRESOLVED | PRESERVED |
