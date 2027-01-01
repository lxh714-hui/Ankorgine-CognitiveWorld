# CognitiveWorld Meta-Contracts

## Authority and status

This document owns L3 Shared Meta Contracts under the [L0 governance rules](COGNITIVEWORLD_META_ARCHITECTURE.md). The [L1 blueprint](COGNITIVEWORLD_ARCHITECTURE_BLUEPRINT.md) indexes these contracts without redefining physical, causal, governance, admission, evidence or authorization semantics. Its global organization authority does not supersede this scope. The L0 admission term below names an admission boundary, independently of the documentation authority categories.

**Approved normative design; universal runtime conformance is not implemented or verified.** This is the single authoritative location for the shared semantic boundaries of replaceable physical, causal and governance modules. It complements the [Core Doctrine](COGNITIVEWORLD_CORE_DOCTRINE.md), [architecture](ARCHITECTURE.md), [detailed data contracts](DATA_CONTRACTS.md) and [engineering rules](ENGINEERING_RULES.md); it does not replace module-specific specifications or silently supersede frozen historical contracts. A conflict requires explicit contract review before implementation.

“MUST”, “MUST NOT” and “required” below express approved requirements, not claims about current code. The [implementation-status matrix](#implementation-status-matrix) separately identifies source-inspected mechanisms, gaps and proposed acceptance. No API, schema, registry, persistence format or module lifecycle is frozen by this document. No new runtime mechanism is implemented by publishing it.

## L0 admission

L0 is a non-pluggable admission validator. A module being admitted cannot override its allowlist. L0 checks closed structure, types, supported versions and fixed permitted values; it does not interpret arbitrary module internals or prove semantic correctness.

Mandatory explicit declarations are:

- `failure_semantics = fail_closed`
- `provenance = required`
- `commit_path = governed`

Missing mandatory fields, invalid types, unsupported versions, unknown fields in a closed schema and values outside the fixed allowlist MUST be rejected. Mandatory declarations receive no substituted defaults. Changing L0 requires an explicit, independently validated kernel-contract revision; plugins cannot change admission policy. Passing L0 establishes declaration eligibility only, never runtime correctness. Concrete declaration encoding and admission implementation remain future work.

## Three distinct responsibilities

### Physical meta-contract

The physical contract governs typed world state, properties, relationships, invariants, dependencies and candidate transitions. Changes involving related records require joint validation and publication under the applicable governed boundary. A replaceable physical module has no direct world-fact commit authority. Joint publication is a semantic requirement, not a new cross-Store atomicity or crash-durability guarantee.

### Causal meta-contract

The causal contract governs conditional predictions, dependencies, evidence, candidate effects, applicability and invalidation conditions. A conditional result remains a proposal, not an established world fact. A causal module cannot independently grant write authority.

### Governance meta-contract

The governance contract governs admission, authorization, evidence qualification, independent candidate validation, conflicts, formal commit, auditability, recovery boundaries and compensation. It determines eligibility to become a formal world fact under applicable rules. Model confidence and explanatory plausibility cannot replace authorization or evidence. All three contracts remain subject to L0's non-overridable requirements.

## Candidate, adjudication and fact separation

The conceptual responsibility flow is:

`Candidate generation → Evidence and authorization validation → Governance adjudication → Independent commit-boundary validation → Formal commit → Append-only history`

Module output, successful adjudication and committed fact are distinct. Candidates MUST NOT mutate authoritative WorldState directly. The formal commit boundary MUST independently verify applicable prerequisites, provenance, authorization and permitted changes against authoritative inputs.

This flow does not claim a transactional gap-free implementation between state application and history publication. Existing EventProcessor ordering and recovery protections remain in force; append-only history does not imply cross-Store atomicity.

When two admissible causal candidates conflict and available rules or evidence cannot distinguish them, adopt neither. Confidence, execution order, randomness and module identity are not implicit tie-breakers. Prioritization or specificity-based resolution requires an explicitly admitted governance rule.

## G1 Governed candidate collection and closure

### G1.1 Round membership and required-source authority

A module may propose outcomes, but MUST NOT define its own authority, certify collection completeness or authorize its own effects. Before generation begins, a previously admitted governance policy MUST define the required candidate-source set. Generators MUST NOT add, remove, replace or redefine required sources, certify their own completion, or close the round.

Each round MUST bind its adjudication question (the particular Attempt or governed operation request), canonical Timeline/history context, applicable governance-policy identity/version, required-source set, registered candidate content identities and independently validated source-completion evidence. Shared targets or arrival times alone do not establish common membership. A generator cannot split a governed question into separate rounds to evade comparison. Authorized source-set or policy changes require an explicitly permitted new-round rule; a closed round is immutable.

### Collection and explicit completion barrier

Keep generation, registration, candidate-set closure, independent validation, conflict detection, governance decision and formal commit distinct. Only the policy-authorized governance boundary may close a round. Closure evidence MUST bind the exact membership and required-source completion evidence; generator self-declaration is not sufficient evidence. The governance boundary must independently validate completion under the admitted policy.

The first version uses an explicit completion barrier. Explicit validated completion with no candidate, no response, source failure and an unverifiable response are distinct states. An absent, failed or incomplete required source MUST NOT be treated as an empty result. An incomplete set is ineligible for formal submission. An empty queue, elapsed timeout or lack of callbacks proves neither completion nor closure authority. Timeout-based partial-set adjudication is forbidden unless an explicitly approved applicable policy permits it; this specification installs no such policy.

### Closed-set conflict and late candidates

Independent validation must establish admissibility before conflict arbitration. Compare verified effects, state dependencies and applicable invariants; missing comparison evidence does not establish compatibility. Within the same closed round, mutually incompatible admitted candidates that no explicitly admitted rule distinguishes cause the conflicting indivisible result group not to be submitted. Unauthorized candidates are rejected, not promoted into valid competitors. Confidence, module identity, arrival order and randomness cannot silently choose a winner. Unresolved conflict MUST NOT be fabricated into an ordinary failed-action Event.

Late candidates cannot mutate or reopen a closed set. Any further consideration requires an explicitly authorized new round and current prerequisites. A previously committed incompatible Event remains history; a new candidate must be checked against current state and rejected/deferred when inapplicable, never used to retroactively reject or rewrite that Event. Sequential independent actions and same-round causal alternatives are not interchangeable. This specification does not introduce a generic round mechanism, concurrent global arbitration or cross-Store atomicity.

## Failure and invalidation

| Situation | Required disposition |
| --- | --- |
| Uncommitted candidate has changed prerequisites | Invalidate and reject; do not silently re-adjudicate it. |
| Missing or invalid evidence or authorization | Reject without fabricating proof. |
| Unresolved conflict between admissible candidates | Adopt neither by default. |
| Valid no-effect failure | May record formally under its applicable contract; failure is not fabricated success. |
| Committed fact requires correction | Issue a new governed compensating event, subject to G-3. |
| Uncertain write outcome | Preserve existing recovery-required protections; no blind retry, replay or rollback claim. |

Only uncommitted candidates may be invalidated. Committed historical facts and their signature history cannot be retracted, erased or rewritten. A new authorized event may correct current state. Negative feedback from failed actions, searches or interactions may influence cognition through its own supported governance; it does not independently change authoritative world facts. Receipt, observation, interpretation, actual consumption, subjective belief and world-write authorization remain separate. No observation, a failed observation attempt, not found within a defined scope, evidence supporting absence and authoritative destruction/removal are different states. Failed search or interaction alone proves neither nonexistence nor removal; private evidence does not automatically become another actor's knowledge.

## Contract-version binding

A formal event MUST retain enough information to identify the contract identity and version under which its result was adjudicated. Contract version, adjudication evidence, formal result and currently installed implementation version are different bindings.

A newer contract MUST NOT silently reinterpret or re-adjudicate historical events. An unavailable old contract or required migration needs an explicit validated compatibility or migration procedure. This requirement does not authorize retrofitting fields, rewriting signatures, upgrading old records or changing Bundle versions. Existing events have narrower domain bindings; universal coverage is not established.

## G2 Authoritative-state dependency freeze

G2 freezes the governed operation's relevant authoritative state bindings, not NPC cognition or the whole world. Revalidate exact identity/type, life-state value and source, selected contract, Attempt, Timeline/tick and Runtime permit at submission. Relevant provenance changes invalidate a candidate even if the value returns to its previous value. Unrelated world changes and Belief/Goal changes do not by themselves invalidate it. Build the narrow update from current canonical state, never a captured whole-world snapshot. The life-transition path implements this bounded dependency check; no universal G2 coordinator is established. Contract identity and operation admission below remain independent requirements, formerly labelled G2/G2.3; their semantics are retained.

## Contract identity and operation admission

Contract admission, runtime conformance and formal submission authorization are separate checks. A selected contract MUST have stable identity, immutable version identity and a canonical content fingerprint, with explicit permitted operation kinds and scope. The same identity/version cannot silently acquire different content. Unknown, unavailable, incompatible or unadmitted versions do not authorize new submissions; never substitute a global latest version. Existing Event signatures, Runtime permits and policy fingerprints do not by themselves constitute general admission evidence. L0 remains non-pluggable and retains its fixed mandatory values; structural admission proves no semantic correctness.

### Contract-admission trust root

The selected minimum trust model is a maintainer-signed canonical admission manifest plus a pinned public key held by the trusted host. Before signing and verification, the manifest MUST be canonicalized under an explicitly defined deterministic representation. It MUST bind contract identity, immutable version identity, canonical content fingerprint, permitted operation kinds, applicable scope, approving authority and any explicitly defined validity or revocation conditions. Representation, cryptographic algorithm, API, storage location and wire format are not frozen here; implementation requires their explicit specification and acceptance.

The trusted host MUST independently verify the manifest signature against its trusted configured public key. Contract self-declarations, plugin-generated approval claims and model output cannot establish admission. A valid signature establishes approval by the corresponding trusted key holder, not candidate semantic correctness or authorization of the current operation. Independent runtime validation and formal submission authorization remain mandatory.

### Trust updates and revocation

A plugin or a new manifest MUST NOT make a new key trusted. Rotation requires an authorized trust-update procedure, such as authorization under the existing trust root or an independently reviewed trusted-host update. This is not a full PKI, certificate-chain service, remote registry or key-management service.

Revocation MUST distinguish new-submission eligibility from historical verification. Ordinary admission revocation must not silently rewrite, invalidate or re-adjudicate previously recorded Events. Suspected key compromise or invalid historical evidence requires a separately authorized recovery/review policy. Installing a new version or rotating a key cannot silently substitute present approval for the original historical bindings. Required historical validation that cannot be established must fail closed or remain unresolved under an explicit compatibility procedure, without fabricating old approval. No historical migration, signature reinterpretation or stronger recovery guarantee is authorized here.

## G-3 Compensation

A compensating event MUST explicitly identify:

- `contract_id`;
- `contract_version`;
- `operation_kind`;
- `compensates_event_ref`;
- required evidence and authorization bindings.

The selected version must have been admitted for that compensation operation kind. Compensation is adjudicated under that explicit contract, never an ambiguous global latest version. It may change current state without erasing the original event or signature history. These are semantic requirements, not a newly approved persistent envelope or an existing compensation API. Existing scheduling retry or skipped-wakeup behavior is not this compensation mechanism.

### Governed current-state compensation

Compensation is a new governed operation through the same semantic execution boundary as other operations. It requires an explicitly selected admitted contract version and operation-specific authorization. The original Event reference establishes a relationship only, not execution permission. Candidates MUST bind required evidence, current-state preconditions and dependencies, which must be independently revalidated against authoritative state before submission.

Successful compensation creates a new Event; the original remains immutable. Never restore an old snapshot, blindly invert a WorldUpdate or undo unrelated later Events. If the original effect has been replaced or current preconditions no longer hold, reject or defer according to the specific operation contract. Compensation semantics may differ by operation; there is no universal inverse.

Mutually incompatible admitted candidates in the same closed round follow G1: absent an explicitly admitted distinguishing rule, do not submit the conflicting indivisible group. Unadmitted candidates are rejected as unauthorized, not treated as valid competitors. Uncertain writes retain existing recovery-required protection; compensation grants no replay or rollback exemption.

The first version uses one explicitly authorized compensation decision source. This bounds scope; it does not certify that source's correctness or remove independent validation. Generic multi-module compensation arbitration, cascading rollback and universal reversibility are outside that first version. No compensation implementation or persistence fields are added by this specification.

## G-4 Branch and ancestor semantics

A child inherits an ancestor event's formal result and historical identity, not permission to re-adjudicate it under the child's current contract. This applies to cold recovery, ancestor-history reads, timeline creation and repeated delivery. New child actions may use the child's admitted version; authorized compensation still requires G-3. Neither operation may reinterpret the ancestor as originally governed by the new version. Children do not inherit unfinished candidate rounds or old Runtime permits. Exact ancestry and sibling isolation remain mandatory; historical evidence is not a live execution permit.

## Anti-special-case and kernel acceptance gates

Code-level and data-level exceptions that bypass these contracts are prohibited, including entity-name execution branches, scenario flags such as `is_dead_dropped`, hidden metadata or unvalidated configuration, direct authoritative mutation by a replaceable module, and treating confidence, repetition or keyword overlap as factual proof. Requirements cannot be silently relaxed to make a slice pass.

Reusable independently validated properties and relationships are allowed; a disguised one-scenario exemption is not a general data-model extension. If a capability cannot be expressed, stop and explicitly revise the contract before implementing it.

“The kernel remains unchanged” is a falsifiable acceptance gate for each new slice, not a permanent prohibition on approved kernel revisions. A slice may add its own module, rules, tests and necessary reusable model extensions. It may not weaken L0, bypass independent validation, broaden plugin privileges or add special-case escapes. If a kernel change is required, that architecture acceptance fails: return to contract review, explicitly revise and rerun acceptance. Promote requirements to code-guaranteed status only after the relevant tests actually pass.

## Implementation-status matrix

The two columns distinguish exact source-inspected guarantees from normative gaps. “Partially implemented” never means universal conformance. Source inspection in this documentation task is static evidence, not a fresh dynamic verification. **No tests were created or executed for this task.** All eight proposed test filenames below were checked against the current tests directory and are absent. Their names are traceability labels, not executable coverage claims. Where evidence is insufficient, the new capability is **NO-GO** pending its stated acceptance.

| Currently guaranteed by code | Required by the specification but not yet implemented or verified |
| --- | --- |
| No universal L0 mechanism established. **Status: not implemented** for this new admission contract. | **NO-GO:** non-overridable closed declarations, mandatory values and independently controlled kernel revision. Proposed `test_meta_contract_admission.py`: missing/unknown/wrong-type/version/value rejection, no defaults, plugin attempts to replace allowlist, and admission not treated as conformance. |
| **Status: partially implemented.** [EventFactory](../src/cognitive_world/event/factory.py) `validate_live_resolution_entry` and [EventProcessor](../src/cognitive_world/event/processor.py) `_process_with_evidence` independently guard live Resolution entry; handlers and read guards validate supported effects before apply. [RuntimeWriteFence](../src/cognitive_world/runtime/write_fence.py) guards bound protected work. These are bounded mechanisms, not universal module admission. | **NO-GO** for universal conformance. Proposed `test_governance_contract_conformance.py`: malicious module cannot mutate canonical state; unsupported/unauthorized/stale candidates fail before commit; valid no-effect failure remains distinguishable from rejection; post-apply uncertainty freezes writes/capture. Include permanent independent Processor and Event-copy regressions still missing from the audited take slice. |
| No general arbitration mechanism established. **Status: not implemented** for conflicting causal candidates. | **NO-GO:** proposed `test_conflicting_causal_candidates.py`: two admissible indistinguishable conflicting candidates produce neither effect, regardless of order/confidence/module identity; only an explicitly admitted rule may prioritize. |
| Generic round registration/closure and governance-owned required-source admission are **not implemented**. | **NO-GO:** newly specified G1 requirements need acceptance scenarios for prior policy binding, forbidden generator source-set changes/self-certification, explicit empty completion versus absent/failed/unverifiable responses, incomplete-set submission rejection, immutable closure and late candidates. No new tests are created or executed here. |
| Generic contract-version admission, signed canonical manifest verification and trusted-host key rotation/revocation are **not implemented**. | **NO-GO:** newly specified contract-admission requires deterministic canonicalization, exact operation/scope/content binding, pinned-key verification, rejection of self-approval and manifest-introduced keys, authorized rotation, new-submission revocation and unchanged historical verification semantics. A manifest signature must not replace conformance or current authorization. |
| Existing signatures and append-only formal processing do not implement G-3. **Status: not implemented** for versioned compensation. | **NO-GO:** proposed `test_versioned_compensation.py`: exact original reference, admitted operation/version and authorization required; reject global-latest substitution and missing bindings; original bytes/signatures unchanged; single authorized source still independently validated, replaced current effects/preconditions rejected or deferred, unrelated later Events preserved and no inverse replay. Universal event contract-version coverage is also **not verified**; test unavailable old contracts and explicit compatibility refusal. |
| **Status: partially implemented.** [EventHistory](../src/cognitive_world/event/history.py) `begin_processing` verifies matching ancestor Event/evidence and returns reusable evidence rather than applying again; [reconstruction](../src/cognitive_world/runtime/reconstruction.py) supplies verified recovery. Domain history compatibility remains bounded by [data contracts](DATA_CONTRACTS.md). | **NO-GO** for universal cross-version G-4. Proposed `test_branch_contract_version_isolation.py`: cold restore, delivery and fork under a newer child version retain ancestor result/identity/signatures, reject sibling leakage and re-adjudication; new child action and explicit compensation use their selected admitted versions. |
| [Take](../src/cognitive_world/items/take.py) and canonical [WorldState](../src/cognitive_world/core/world_state.py) support the audited position/held_by joint transition with unchanged ownership. **Status: partially implemented** for physical relationships; death disposition is **not implemented** by this slice. | **NO-GO:** proposed `test_death_disposition_governance.py`: death, possession, item transfer and compensation cannot bypass governance; failure/uncertain outcomes retain recovery boundaries. Containers/nested possession require their own relationship and joint-transition acceptance; do not infer them from ordinary take. |
| **Status: partially implemented.** Owner-authorized result Observations, [ordinary L1 history qualification](../src/cognitive_world/cognition/l1_history.py) and [qualified consumption](../src/cognitive_world/cognition/runtime.py) keep receipt/evidence separate from world writes. Existing cognition review is narrower than arbitrary beliefs. | **NO-GO** for the unverified combined observer-disagreement scenario. Proposed `test_observer_belief_world_fact_separation.py`: A witnesses B's death, C does not; C's reasonable living-person search decision cannot revive B, fabricate evidence or disclose A's private observation. Test negative feedback through its supported cognitive gate separately from world mutation. |
| Closed [physical types](../src/cognitive_world/core/physical.py), domain codecs and declarative take policy support finite registered semantics. **Status: partially implemented**; not a universal extension protocol. | **NO-GO:** proposed `test_generic_contract_extension.py`: a reusable new capability passes admitted contracts without kernel changes or code/data special cases; unknown types/versions fail closed. Also pressure-test containers and nested possession, conditional discovery/search failure and negative feedback under applicable contracts. A required kernel change fails this gate and returns to review. |

Existing [take regressions](../tests/test_item_take.py) are narrower evidence, not substitutes for these absent tests. Published-checkpoint durability, process-local fences and explicit permitless synchronous-host limitations remain unchanged. No global cross-Runtime/Timeline single-execution guarantee, automatic rollback, durable pending journal or stronger crash recovery follows from this specification. Prior reported test counts remain historical and are not rerun results here.

## Approved acceptance sequence

1. **Governance first:** derive its normative contract from existing Resolution, EventProcessor, Runtime write fence, signed history and governed item-take boundaries; do not mistake reuse for completed conformance.
2. **Immediate death and item-disposition pressure test:** challenge governance with death, possession, item transfer, compensation and observer disagreement without waiting for the other meta-contracts. A witnesses B's death while C does not. C reasonably believes B alive and searches for B as a living person. The belief may influence C's decision but cannot authorize changing B's authoritative state. Test cognition, evidence, causal interpretation and write authority separately.
3. **Physical contract:** pressure-test reusable relationship semantics and joint transitions with containers and nested possession.
4. **Causal contract:** pressure-test conditional candidates, evidence strength, discovery, failed search and negative feedback.

These are approved development and acceptance priorities, not implementation authorization for death, containers, search, general learning, a plugin lifecycle or a universal coordinator. Preserve independent cognitive, perceptual and physical-computation LOD axes and existing Lazy World Expansion acceptance/recovery boundaries. Missing evidence remains unknown, not a fabricated physical result. Module details remain in the linked specifications; update this status matrix only with exact repository evidence and recorded acceptance execution.

Contact: ankorgine@outlook.com

<a id="relevance-and-resource-authority"></a>
## Relevance and resource authority

**Approved P1–P5 semantic contract; no production evaluator or resource allocator is installed by this text.** This is the shared authority for the three concepts and their source/consumer restrictions. [Simulation and MNU](architecture/WORLD_SIMULATION.md#significance-and-simulation-workload), [owner cognition](architecture/COGNITION.md#relevance-and-owner-cognition) and [Runtime](ARCHITECTURE.md#relevance-and-runtime-budget-boundaries) define their applicable consumption boundaries without creating competing definitions. MIU/MAU/MNU, the three LOD axes and existing canonical Stores retain their identities and authority.

### Three concepts and separate permissions

| Concept | Meaning and permitted role | Authority boundary |
|---|---|---|
| World Significance | Significance of an event or situation to overall world evolution; may supply evidence for Simulation workload requirements | Derived analysis does not establish a fact, actual precision, allocation, physical outcome or execution permission. Confirmed effects and conditional forecasts remain distinct; player observation/participation is not a prerequisite for world significance |
| Objective Relevance | Objectively verifiable relationship between a subject and an event, derived from authorized world-state evidence | Restricted system-side derived analysis requires an independently authorized purpose and evidence scope. It is not an unrestricted WorldState inspection interface and cannot directly enter NPC DecisionContext/prompts, create knowledge or modify Belief/Goal/SelfModel. Applicable Observation, information authorization and consumption paths remain mandatory |
| Cognitive Relevance | Relationship between an event and the subject's legitimately available and consumed information, Goals, Beliefs, Memories and tasks, under their respective contracts | Owner-specific inputs remain private and epistemically distinguished. It may support cognitive resource demand, not approve allocation, grant information access, change Goals or authorize actions. Player/NPC semantics may be shared without sharing their source, ownership or Presentation permissions |

Do not merge these concepts into one score, state authority or permission. Objective capability, the subject's self-assessment and action authorization are different. A source signature, canonical state reference or valid provenance does not itself authorize a consumer. Each consumer must establish its own purpose, permitted input scope and allowed effect; neither system-side location nor a read-only function grants universal access. No new information path is authorized here.

Keep relevance evaluation, demand assessment, resource allocation, cognition processing, subject decision and formal execution separate. A demand cannot approve itself; allocated computation cannot acquire hidden information or become a Runtime/source/action permit. Higher Perception fidelity cannot expand disclosure. Simulation, Perception and Cognition retain separate policies, results and validation even if a future approved budget envelope accounts for shared cost. World Significance cannot remove necessary consequences, and low relevance cannot suspend required world evolution merely because a player is not observing. Unknown inputs remain unknown, not zero importance or invented facts.

<a id="mnu-v1-transitive-restrictions"></a>
### MNU V1 restrictions survive derivation

MNU V1 signals MUST NOT directly or indirectly influence Simulation resource budgets, Cognition resource budgets, Event scheduling, exploration budgets or subject wake-up frequency. All existing MNU V1 prohibitions remain in force, including candidate scores/ordering, Goal priority, candidate creation, action grants and direct world mutation. Renaming, normalization, aggregation, summarization, scoring, caching, projection, conversion into World Significance or either Relevance concept, and passage through another module create no additional authority. Downstream consumers must enforce the original applicable restrictions, not only the immediate input's label. Permission laundering through derived outputs is prohibited.

The same rule covers control dependencies: analysis triggering, selection of what is analyzed, candidate inclusion and reevaluation frequency must not obtain one of those prohibited effects through an intermediate result. Omitting signal text, an MNU label or sensitive identifiers does not by itself establish either permission or protection against timing, budget, prompt, presentation or behavior side channels. Unapproved influence must not be enabled while those consumer checks remain unclosed.

**Independent evidence:** an event is not permanently excluded from legitimate analysis because MNU previously mentioned it. Independently authorized formal world evidence may support a separate analysis when the consumer establishes an independent authorized purpose and evidence basis for that use. Merely stripping the MNU label, copying its Event references or extracting a subset of its output does not prove independence, including independence of the triggering/selection path where it produces a prohibited effect. Mixed-source derivations cannot be used to obtain prohibited influence unless the applicable consumer contract establishes the independently permitted basis. The exact representation and validation of that basis remain a domain gate; this requirement introduces no universal taint framework, new data model or global registry. Any extension of MNU V1 permissions requires a separate contract decision.

### Domain gates, validity and recovery

The following remain **UNRESOLVED implementation gates**, not implied APIs or algorithm choices: the Objective Relevance evaluator and exact authorized inputs; the unique actual-allocation owner; independent-evidence/mixed-source representation; side-channel acceptance criteria and mitigation; cache structure/invalidation implementation; fairness/anti-starvation/minimum-service algorithms; escalation/de-escalation thresholds and stabilization. Domain contracts must close the relevant gates before enabling consumption. This section does not designate a new Manager or Scheduler.

Any supported reuse must preserve exact subject and event/task identity, source scope and versions, applicable policy, Timeline and Runtime session/generation validity. Owner-state and world-state changes require their own dependency revalidation, not an assumption that equal scores remain current. A cache or restored record cannot shed P5 restrictions. Exact cache encoding, discard/recompute behavior and persistence inclusion remain domain decisions under the [approved V1 checkpoint policy](#commit-knowledge-and-recovery-semantics). Recovery does not revive old grants or make an uncertain prior operation safe to replay; no per-operation durability, WAL or cross-Store transaction follows from relevance processing.

<a id="commit-knowledge-and-recovery-semantics"></a>
## Shared commit knowledge and recovery semantics

**Normative semantic boundary; no new runtime mechanism or persistence guarantee.** This section owns the shared meanings used by Graph, Structure Admission and MNU. [Runtime/checkpoint behavior](ARCHITECTURE.md#runtime-and-checkpoint-commit-boundaries) owns the existing execution/capture path and its limits; [Graph processing](architecture/EXECUTION.md#node-and-execution-lifecycle) owns node transitions. Domain record schemas, sole writers and reconciliation protocols remain subject to AG-U*, SA-U* and NU-U*. These semantics do not approve a new Store, journal, WAL, global manager or cross-Store transaction.

### Three distinct commits

| Dimension | Formal meaning and required evidence | Failure boundary |
|---|---|---|
| World / Runtime commit | An applicable governed operation has applied its supported canonical update in the active Runtime. Exact operation/content, authoritative state/provenance and applicable Processor/History evidence establish what happened; a formally recorded no-effect result is distinct from a changed world value | Application and subsequent evidence/History publication are separate steps. A partial or uncertain application cannot be reported as unapplied; a published formal result followed by delivery failure remains a formal result |
| Domain coordination commit | The domain's sole authorized state writer has accepted a version-bound coordination transition, with the exact operation/result association required by that domain | It cannot create, erase or contradict world effects. Failure to record completion does not prove the world operation failed or authorize resubmission. A plan/admission/transition record is not proof of a later action/materialization/intake |
| Persistence / snapshot commit | A valid supported bundle and its required resources have been published by the applicable save-catalog boundary | Serialized bytes or PREPARED alone do not prove publication. A published catalog remains committed when a later journal/cleanup step fails; verify the catalog and retained resources before deciding the disposition |

Function return, callback completion, Future completion, an Event ID alone and a coordinator's in-memory flag are not substitutes for these proofs. A signed in-memory Event attestation is not proof that a checkpoint containing it has been published. No single universal application line or transaction is imposed on every supported operation; the owning operation must identify its actual mutation and formal-result boundaries.

For a result-recording coordination transition, the exact formal result must be established before the coordinator claims that result. Pre-submission coordination may precede world application but grants no action permission. Snapshot capture represents its verified capture view, which may precede later Runtime effects even if catalog publication happens later. The three commits need not be one atomic transaction. A permitted lag must be explicit, retain exact references and have an approved reconciliation path; otherwise capture/continuation must reject or remain blocked. No domain may silently treat a stale coordination record as permission to repeat a committed operation.

### Commit knowledge and UNKNOWN

Commit knowledge is relative to a named operation, commit dimension and Timeline, not a success flag or a new shared enum/schema.

| Proven disposition | Required handling |
|---|---|
| Proven not committed | Evidence proves no applicable canonical submission took effect, including no unresolved in-flight application. Reconsideration still requires the domain's current qualification and retry policy; V1 Graph has no automatic retry |
| Proven committed | Preserve the exact formal result and known effects. Action success, coordination completion and persistence publication must each be established separately |
| UNKNOWN | Available evidence cannot establish either disposition. Do not convert it to Failed, not executed, cancelled or success. Block a second effectful attempt, including one disguised by a new ID or fresh qualification |
| Committed, coordination incomplete | Reconcile the exact prior result; never reapply it to repair progress. A known world commit is not made UNKNOWN merely because its coordination record is missing |
| Committed in Runtime, not yet persisted | Preserve the live result; do not claim crash recoverability. The last published checkpoint may predate it |
| Checkpoint published, later finalization failed | Inspect catalog transaction identity and resource/bundle verification. Failure notification alone does not undo publication or justify a second save operation |

UNKNOWN can be discharged only by independently verified, exact identity/content/version/Timeline and state/result evidence under the owning recovery contract. Absence from a list, a lost callback, timeout, cancellation, matching prose or receipt retrieval is insufficient. Obtaining a new permit does not resolve an old operation's ambiguity. Read-only diagnosis and authorized reconciliation are distinct from a new effectful attempt. Preserve applicable Runtime/History recovery-required protections; a domain-local ambiguity must also block its affected work without inventing an unsupported global recovery API. Compensation remains a new independently authorized G-3 operation, not a retry or rollback.

### Crash guarantee and restored authority

**APPROVED V1 POLICY: checkpoint-based recovery.** V1 targets the most recent successfully published checkpoint that passes verification, restoring its supported ancestry/components under the existing save/restore contract. Publication remains the existing SaveManager catalog boundary defined above and in the Runtime contract; this policy does not redefine its commit mechanism. It does not promise recovery of every Runtime commit after that checkpoint's capture, including operations after publication. If an Event changed the active Runtime but no new checkpoint containing it was published before a process crash, recovery of an older checkpoint can omit that Event and its effects. Absence from restored state does not prove the operation never occurred in the former live Runtime. External effects and uncertain commit outcomes remain subject to UNKNOWN and reconciliation; neither omission nor recovery authorizes blind replay. Interrupted save publication follows the existing catalog recovery contract, not an arbitrary operation recovery log.

**V1 NOT PROVIDED: per-operation durability.** It is not an implicit prerequisite for Graph, Structure Admission or MNU, nor a guarantee for each MAU, Event or MNU transition. V1 introduces no WAL, independent per-operation event log, cross-Store atomic transaction, global transaction manager, automatic recovery execution or blind retry. Existing save-publication journal behavior is unchanged. Each domain must still close its own supported checkpoint encoding, evidence continuity and reconciliation gates; this product decision does not close AG-U*, SA-U* or NU-U*.

Per-operation durability remains a possible independent future upgrade, not a V1 implementation task. Before adopting it, separately design, review and approve operation identity, durable ordering, result/commit proof and recovery/reconciliation protocols covering affected canonical state and evidence, including the crash model and acknowledgement point. No future mechanism is selected or authorized here. The V1 product-policy choice is closed; documentation and consumers must not claim the stronger guarantee.

Restoring historical state, reconciling domain coordination, assembling a Runtime and obtaining current execution qualification are four separate gates. Verified Events, signatures and ancestor identities may survive as history. Old permits, receipts and execution authority do not become current through deserialization, matching IDs or new object construction. A restored reference is not a fresh grant; domain consumers must requalify through their actual trusted entry. No automatic continuation, terminal-MNU reopening, unlimited materialization grant or blind signal redelivery follows from recovery.

<a id="shared-core-contract-foundation"></a>
## Shared foundation for MAU, structure admission and MNU

**DOCUMENT-CONTRACT** identifies existing obligations referenced below. **PROPOSED** identifies this design's application to the three domains. **UNRESOLVED** is an implementation gate, not a default. This section does not approve a new issuer, record encoding, Store, signature purpose or commit path. Its B1/B2A/B2B/B2C design labels are independent of the blueprint's B0–B9 construction IDs.

### Foundation obligations and exact scope

| ID | Shared obligation and authority | Application to the three domains |
|---|---|---|
| SF-01 | DOCUMENT-CONTRACT: identity and current state remain with WorldState and the applicable owner; see [data authority](DATA_CONTRACTS.md) | PROPOSED: references bind exact subject identity, domain record identity/version and Timeline; names, equal values and object IDs are insufficient. Definition, execution and analysis identities remain distinct |
| SF-02 | DOCUMENT-CONTRACT: source binding, evidence qualification and actual consumption are separate | PROPOSED: record the exact request, source, applicable evidence and verification result; a model citation or signature alone grants no permission. Missing evidence remains missing |
| SF-03 | DOCUMENT-CONTRACT: G2 checks operation-relevant state and provenance, including ABA | PROPOSED: freeze the exact required dependency set for each attempted operation and recheck at its actual authority boundary. No generic whole-world or all-cognition invalidation is introduced |
| SF-04 | DOCUMENT-CONTRACT: G1 closure, independent validation and conflict handling retain their own scope | PROPOSED: a sequential Graph is not a candidate-collection round. Where an operation genuinely needs multiple candidate sources, its admitted policy must define membership and closure before generation |
| SF-05 | DOCUMENT-CONTRACT: G-4, [Persistence](architecture/PERSISTENCE.md), signed History and branch verification govern ancestry | PROPOSED: restored historical references retain origin; pending work and old permits are never inherited as executable qualification. Sibling evidence requires explicit authority and cannot be substituted |
| SF-06 | DOCUMENT-CONTRACT: Runtime permit, Session validity, source admission and domain operation permission are independent | PROPOSED: definition authors, generators and Directors cannot qualify their own effects. Each new attempt obtains current qualification through the existing trusted entry and final validation |
| SF-07 | DOCUMENT-CONTRACT: Processor/History duplicate handling uses the exact admitted Event and its evidence | PROPOSED: domain operation identity must map to exact immutable content and its formal result. Same identity with different content rejects; incomplete publication never authorizes replay. New identity is not a retry escape |
| SF-08 | DOCUMENT-CONTRACT: PREPARING/APPLYING/recovery-required, G-3 and existing error propagation remain in force | PROPOSED: distinguish rejection, unsupported, unresolved, confirmed no-effect, committed effect and uncertain partial write. An aggregate preserves diagnostic exceptions, not cleanup ownership; compensation needs its own admitted operation |
| SF-09 | DOCUMENT-CONTRACT: capture, verification, reconstruction and publication are separate gates | PROPOSED: each domain must specify a supported codec, version, verification and capture/recovery protocol before durable operation. No generic journal or cross-Store transaction follows from this section |
| SF-10 | DOCUMENT-CONTRACT: [Runtime](ARCHITECTURE.md) and [blueprint lifecycle](COGNITIVEWORLD_ARCHITECTURE_BLUEPRINT.md) preserve exact creation/cleanup responsibility | PROPOSED: a live responsibility survives Future completion, error retrieval and Runtime.stop. New resources need exact custody and authorized cleanup; read-only record processing alone does not invent a new resource lifecycle |

### State ownership and cross-contract dependency matrix

| State | Final authority | Readers/proposers | Confirmation and recovery |
|---|---|---|---|
| MIU and accepted world structure | DOCUMENT-CONTRACT: canonical WorldState and operation-specific validation | Authorized projections; M2/M5 propose | Runtime changes use the applicable governed world boundary; trusted initialization/verified restoration retain their restricted scope |
| Graph Definition | PROPOSED: admitted immutable definition version maintained within K2/K3 responsibility | M1/M4 propose; execution reads | Definition admission does not issue execution permission; see [Graph design](architecture/EXECUTION.md#action-graph-domain-design) |
| Graph Execution and node state | PROPOSED: one Runtime-bound Graph execution coordination responsibility in K2/K3 | Executor requests transitions; others read qualified snapshots | Sole state writer must reconcile exact Processor evidence; concrete custody/capture mechanism remains AG-U1/U3 |
| MNU formal state and transitions | PROPOSED: one narrative-domain transition responsibility under K3 governance, distinct from Director analysis | Director proposes; recipients receive authorized projections | Continuity, verification and persistence gate NU-U1/U2; see [MNU design](architecture/WORLD_SIMULATION.md#narrative-unit-domain-design) |
| Seed/candidate/derived artifact | PROPOSED: M5 maintains generation inputs and noncanonical artifacts | Authorized demand producers | No independent world write authority; accepted commitments are never regenerated as cache |
| Belief / Memory | DOCUMENT-CONTRACT: owner cognition and canonical Memory governance | Owner-scoped consumers and validated proposals | [Memory](MEMORY_DESIGN.md) and [social cognition](SOCIAL_CAUSAL_DESIGN.md); narrative or Graph state never substitutes |
| Event / Observation | DOCUMENT-CONTRACT: controlled Event issuance, Processor/History; controlled Observation issuance/store | Domain result producers; authorized observers | Formal world evidence and observer knowledge remain separate |
| Timeline / LOD | DOCUMENT-CONTRACT: branch verification; independent Simulation/Perception/Cognition domain responsibilities | Scoped consumers; budget/precision requests | New domain snapshots do not reissue authority or fuse the three axes |

| Dependency | Kind | Interface / evidence | Construction effect |
|---|---|---|---|
| MIU to MAU execution | DOCUMENT-CONTRACT bounded operations; PROPOSED general MAU binding | IC-03–07; exact identity and relevant reads | Node qualification requires the applicable object/operation contract |
| Formal MAU result to MNU | PROPOSED feedback | Exact committed result and qualified source, not planned effect | MNU design can proceed independently; integration waits for result consumer validation |
| MNU to autonomous MAU | PROPOSED read-only signal | IC-08/09; no selection or permission inheritance | Signal delivery/consumption contract precedes integration, not all Graph features |
| Interaction to structure | Approved design baseline | Typed StructureRequest source; IC-12/15 | First structure slice need not await MNU or general Graph |
| MNU to structure | PROPOSED optional source | IC-10 plus independent qualification | Only narrative-triggered expansion waits for MNU source/disclosure contracts |
| Accepted structure to MNU | PROPOSED feedback | Formal state/event evidence and recipient access | Installation does not automatically inform NPCs |
| Three domains to persistence | DOCUMENT-CONTRACT foundation; PROPOSED new record coverage | IC-15 and explicit domain codec/verification | Durable slices wait for their own supported capture/restore protocol |

### Interface composition index

Each row carries producer, consumer and result direction explicitly. SF-01–10 apply to all rows; the referenced domain owns exact inputs, outputs and failure dispositions. These identifiers refine existing IC boundaries without adding callable APIs.

| Interface | Producer → consumer / request direction | Input → output | Authority / version / failure | Persistence and recovery |
|---|---|---|---|---|
| CF-AG / IC-03–07 | M1/M4 → K2 admission; K2 → M2, M2 returns K2 | Graph/MAU definition and exact current context → qualified attempt or explicit rejection, then formal result | Definition/execution versions and current permits independent; Graph coordinator cannot sign action qualification | Definition may persist as data; execution cannot resume until AG-U3 reconciliation is supported |
| CF-SA / IC-12 | Interaction mechanism → M5 → X3/K2 proposal; validated outcome returns to requester | Source-bound demand, seed constraints, candidate and dependencies → qualification/admission/materialization evidence or unresolved | Request is not admission; SA-U1 decision required; exact content and Timeline bound | World evidence retained through supported checkpoint; interrupted application never blindly retried |
| CF-NU / IC-08/09 | Director proposes to narrative transition responsibility; authorized MNU projection → M1 | Prior MNU version plus evidence → validated transition or rejection; read-only recipient signal | Formal transition writer distinct from analyzer; signal has scope/expiry, no action permission | Stable transitions persist; ranking caches may recompute; NU-U1/U2 gate durability |
| CF-NS / IC-10 | Director → M5; M5 returns requester | Authorized narrative demand → candidate or unresolved | No world, perception or action authority is conveyed | Uses CF-SA; historical demand cannot restore old permits |
| CF-P / IC-15 | Domain responsibility → K3/K4 capture/reconstruction | Explicit versioned domain state and formal result references → verified state or refusal | No latest-version substitution or authority reissuance | Separate verification, reconstruction, reconciliation and publication; unsupported data fails closed |

### Composition gates and V1 scope

PROPOSED design order: freeze the applicable shared references and responsibility decisions; design Graph, structure and MNU independently; approve each domain's unresolved authority/persistence choice; then implement separately scoped slices. The blueprint's lifecycle/object prerequisites remain applicable to implementation. No implementation is authorized by this design section.

V1 design candidates are (a) one actor, bounded acyclic Graph with Sequence only and fresh qualification per node, (b) interaction-triggered demand for one constrained structure, (c) one evidenced MNU with read-only recipient signals. Numerical limits and closed wire schemas must be specified by the implementation contract before admission; absent limits are not unlimited. Parallel, generic numerical physics, automatic retries, narrative steering and cross-domain atomicity remain excluded. Graph feedback, MNU feedback and new structure are runtime feedback edges, not circular construction prerequisites.

UNRESOLVED implementation gates are indexed by AG-U*, SA-U* and NU-U* in the domain designs. Their decisions require evidence, the exact approving responsibility and synchronized domain/data/runtime documentation. This foundation cannot close them by reference alone.
