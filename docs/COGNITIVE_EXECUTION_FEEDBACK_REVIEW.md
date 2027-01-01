# Cognitive execution feedback: contract review

> Historical status annotation (2026-10-25): this untracked draft preserves the
> original pre-B1/B2/B3 review against the published `v1.0` baseline
> `1e5573b978a1de0252b90ebc04cdf3bed5302ebb`. Its old implementation absences
> are historical: B1+B2 were subsequently archived in `e1d215a98108dd0df3b493b231e430db6affaa26`
> (narrow actor-result Observation and instance-bound consumption proof), and B3
> in `662d38ac347aabb4c1525edae4d4af5337b2ce9d` (trusted expectation source and
> formal-result association). These supersede the relevant Observation, proof,
> system-record and expectation-persistence conclusions below. The original
> separation of authority, evidence, consumption and governed revision remains
> useful. Consult [current status](REPOSITORY_STATUS.md#current-milestone-status-2026-10-25),
> [data contracts](DATA_CONTRACTS.md) and [architecture](ARCHITECTURE.md) for
> current capabilities. This draft approves no new contract; its B4/B5 references
> are original task-section references, not an independently approved B5 stage.
> The original analysis below is retained unchanged.


Status: implementation blocked at the explicit architecture gate in the implementation task, sections B4 and B5. This review does not approve a new record type, observation rule, signing purpose, snapshot format or feedback policy.

The published baseline is CognitiveWorld `v1.0`, commit `1e5573b978a1de0252b90ebc04cdf3bed5302ebb`. This review is subsequent, uncommitted work; it is not part of that release.

## Supported path and the missing link

The scoped existing mechanism is an NPC's manual attempt to open a locked door. This is not a new lock/unlock operation or an arbitrary natural-language physics capability.

1. Owner-scoped `ActionCandidate` assessment and `AgentDecision` select an `ActionProposal`. Its expected-result text is a subjective expectation, not an installed mechanism or confirmed result.
2. `ActionPipeline` produces a detached immutable `Attempt`; `ActionResolutionFlow` obtains the installed engine's confirmation and `EventFactory` creates the corresponding Event. These stages precede authoritative processing.
3. The Runtime dispatches the Event through `EventProcessor` under its write fence. The supported confirmed locked-door failure records `success=False` without changing the door state. The signed failure projection binds the Attempt, owner, method, conditions and source references.
4. The existing `BehaviorFeedback` path records a bounded decision penalty, deduplicated by committed Event identity. Its separate signed snapshot revalidates the failure and its cited condition evidence. This path must remain independent; its receipt is not proof of consumption of the execution result.
5. `ResolutionEffectsHandler.observable_facts` returns no facts for a summary-only failed Resolution. Consequently this failure does not produce an actor-authorized result Observation. The actor's earlier `door_locked=True` Observation establishes an observed precondition, not knowledge of the subsequent failed attempt.

A deterministic probe using the existing production-path locked-door fixture confirmed one newly committed Event, unchanged authoritative door state, zero observable facts for that result, zero actor Observations sourced from that result, no matching historical rule and one legacy feedback receipt. No action was replayed to manufacture evidence.

Implementation references: [action loop](../src/cognitive_world/agent/action_loop.py), [pipeline](../src/cognitive_world/decision/action_pipeline.py), [resolution flow](../src/cognitive_world/resolution/action_flow.py), [Event factory](../src/cognitive_world/event/factory.py), [effect handlers](../src/cognitive_world/event/environment.py), [Runtime](../src/cognitive_world/runtime/runtime.py), [legacy feedback snapshot](../src/cognitive_world/decision/behavior_feedback_snapshot.py).

## Recoverable consumption is deliberately narrower than Observation

The built-in [historical rule registry](../src/cognitive_world/observation/historical_rules.py) contains `room-light-on-colocated-sight/v1`, for `room_light_changed`. Its rule requires complete event-time environment evidence, observer identity, co-location, sight and the matching typed fact. It does not authorize door-condition or failed-action-result proofs.

[L1ConsumptionIssuer.issue_after_l1](../src/cognitive_world/cognition/l1_consumption_proof.py) first requires actual owner L1 consumption. It then selects a supported historical rule or the separate dialogue-input proof path; an unsupported non-dialogue source returns no proof. The standard restore path does not persist arbitrary host-defined rule registries. Reusing the room-light or dialogue rule identifier for a door result would violate its proof scope.

The authoritative [consumption-proof contract](DATA_CONTRACTS.md#consumption-proof-separation) explicitly limits the implemented nonverbal family to its registered rule and requires unknown rules to fail closed. A missing result Observation or proof must remain missing; a historical Event cannot substitute for either.

## Canonical storage foundations are not a generic system-record contract

[MemoryStore._commit_system_proof](../src/cognitive_world/cognition/memory_store.py) accepts only the two exact existing consumption-proof classes and their fixed Memory types, checks owner/source/proof identity, requires its trusted issuer capability and rechecks the originating permit inside `commit_scope`.

The [cognitive snapshot codec](../src/cognitive_world/cognition/snapshot.py) has a closed type registration list. Its restore verifier independently verifies the registered proof types. Turn-local expectations, plans, ordinary Observations and consumption cursors are excluded from cognition snapshots. [SnapshotBundle](../src/cognitive_world/core/snapshot_bundle.py) separately binds the existing signed components; [BehaviorFeedbackSnapshot](../src/cognitive_world/decision/behavior_feedback_snapshot.py) is restricted to its confirmed-failure schema.

These are reusable infrastructure boundaries, but they do not currently admit `CognitiveExecutionRecord/v1` or append-only expectation/result/feedback system receipts. An ordinary model-generated Memory, free-form metadata or a private dictionary must not be used to evade the system-write authority, codec allowlist or restore verification. This review does not conclude that a second Store is necessary or acceptable.

## Decisions requiring maintainer confirmation

### Actor knowledge of a failed locked-door attempt

A reviewed result-observation contract must specify the supported typed fact, exact processed Resolution/Attempt/Event binding, issuer, permitted recipient, sensory or self-action evidence requirements, event-time context, and behavior when evidence is missing. Whether the actor can know this result through sight, touch, self-action feedback or another route is not established by the current contracts. Co-location or authorship of an Attempt alone must not silently confer knowledge.

Any accompanying historical rule must have an independently reviewed identity/version, verification conditions, consumption gate, restore registration and compatibility behavior. Existing signatures and historical Events must remain unchanged; restore must not invent an Observation or consumption proof for old failures.

### Owner-scoped execution records and recovery

Before registering the candidate `CognitiveExecutionRecord/v1`, approve its canonical owner/write authority, bounded typed expectation scope and immutable identity. The expectation must remain separate from append-only result, evidence, consumption and feedback associations; references locate canonical Events rather than copying them as another history.

The review must decide the exact signed snapshot/codec change, legacy-save interpretation, ancestor validation and child-branch isolation. Absence from a legacy save cannot be interpreted as a failure-free or already-consumed past. Runtime permits and generation tokens are transient capabilities, not persisted identities. Any cross-step partial commit must use the supported recovery-required boundary without replaying an already processed action.

### Governed comparison and idempotent feedback

Approve the bounded comparison policy and specific cognitive target before issuing an applied-feedback receipt. A single blocked opening attempt does not refute a general causal Belief. Distinguish expectation mismatch, insufficient evidence, governance deferral, governance rejection and actual applied revision. Belief/Memory revisions must reuse their independent validation and persistence authorities; a feedback record is not permission to update them.

Define the idempotency binding to the exact expectation, owner, Attempt, Event, consumed evidence, policy and cognitive target, and specify how the independent legacy penalty avoids becoming a second application of the same new cognitive effect. Do not remove or weaken the existing legacy path while this is undecided.

## Stop boundary and evidence limits

The task explicitly requires stopping before an unjustified result-observation rule, consumption-proof extension, metadata privacy change or snapshot migration decision. The three decisions above are not covered by existing authoritative contracts. No new production class, Store, issuer, proof rule, signed schema or cognitive write has therefore been added in this slice.

The existing failure/penalty, signed proof, restore, branch and stale-generation tests remain useful baseline evidence. They are not acceptance tests for a newly implemented execution-feedback lifecycle. The requested new expectation-success, targeted contradiction, actor-unknown result, consumed-evidence feedback and recoverable execution-receipt scenarios remain unimplemented; do not report them as passing because the baseline suite passes.

Related authorities: [architecture](ARCHITECTURE.md#hybrid-cognition-execution-levels-architectural-direction-unified-policy-not-implemented), [data contracts](DATA_CONTRACTS.md), [Memory governance](MEMORY_DESIGN.md), [social causality](SOCIAL_CAUSAL_DESIGN.md), [AI boundary](AI_BOUNDARY.md), [engineering rules](ENGINEERING_RULES.md).
