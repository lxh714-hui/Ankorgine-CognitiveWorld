"""Cognition-driven, proposal-only Agent decision boundary."""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
import math
from uuid import uuid4
from typing import Any

from cognitive_world.cognition.runtime import CognitionState
from cognitive_world.decision.action_proposal import ActionProposal
from cognitive_world.decision.context import DecisionContext
from cognitive_world.decision.behavior_feedback import BehaviorFeedback
from cognitive_world.decision.autonomous import (
    DEFAULT_ACTION_EVALUATION_POLICY,
    DEFAULT_CANDIDATE_GENERATION_POLICY,
    DEFAULT_DECISION_REVIEW_POLICY,
    DEFAULT_SITUATION_ASSESSMENT_POLICY,
    MAX_CANDIDATES,
    ActionCandidate,
    BoundedDecisionReviewPolicy,
    DeterministicActionEvaluationPolicy,
    DeterministicSituationAssessmentPolicy,
    ModelAssistedCandidatePolicy,
    _reaction_candidates,
)


class _ReactionChoice:
    """One call only. Never stored in the shared decision or its Proposal."""

    def __init__(self, agent, binding, loop, observations, *, duty=None, trigger=None):
        self.duty, self.trigger = duty, trigger
        self.closing_proposal = None
        self.agent, self.binding, self.loop = agent, binding, loop
        permit = binding.permit
        issuer = loop.action_resolution_flow.action_expectations
        self.sources = frozenset(
            (f"percept:{o.observation_id}", o.source_event_id)
            for o in observations if o.observer_id == agent.agent_id and o.has_trusted_provenance()
            and o.trusted_source_timeline_id() == issuer.history.timeline_id
            and o.trusted_source_runtime_binding() == (permit.session_id, permit.restore_generation)
        )
        self.candidates = ()
        self.bound = False
        self.hold_proposal = None

    def generate(self, situation):
        if self.candidates or situation.owner_id != self.agent.agent_id:
            raise PermissionError("reaction does not belong to this turn")
        self.binding.check()
        self.candidates = _reaction_candidates(replace(
            situation, affordances=tuple(a for a in situation.affordances if a.source_refs in self.sources),
        ), duty=self.duty if self.trigger in self.sources else None, trigger=self.trigger)
        return self.candidates

    def bind(self, selected, proposal):
        if self.bound or not any(selected is item for item in self.candidates):
            raise PermissionError("reaction selection was substituted")
        self.bound = True
        from .autonomous import _CLOSE
        if selected.strategy == _CLOSE:
            self.closing_proposal = proposal
        if selected is self.candidates[-1]:
            self.hold_proposal = proposal

    def consume(self, agent, loop, proposal):
        from cognitive_world.player.task_context import active_player_task
        if (agent is not self.agent or loop is not self.loop or proposal is not self.hold_proposal
                or active_player_task() is not self.binding or self.binding.fence is not loop.write_fence
                or proposal.runtime_write_permit is not self.binding.permit):
            raise PermissionError("missing current non-physical selection")
        self.binding.check()
        self.hold_proposal = None
        return self.candidates[-1].uncertainties[0]


@dataclass
class AgentDecision:
    """Assess, generate, evaluate, review, and select one open-ended attempt.

    Direct legacy Mapping/CognitionState inputs retain the former placeholder
    behavior. The production AgentTurn path supplies the owner-scoped frozen
    DecisionContext and uses the autonomous strategy pipeline.
    """

    situation_policy: Any = field(default_factory=DeterministicSituationAssessmentPolicy)
    candidate_policy: Any = field(default_factory=ModelAssistedCandidatePolicy)
    evaluation_policy: Any = field(default_factory=DeterministicActionEvaluationPolicy)
    review_policy: Any = field(default_factory=BoundedDecisionReviewPolicy)
    conflict_opportunity_scheduler: Any = None
    simulation_tick: int | None = None
    behavior_feedback: BehaviorFeedback | None = None
    reference_epsilon: float | None = None

    def has_custom_autonomous_policies(self) -> bool:
        """Report whether a caller supplied a non-default policy strategy."""
        defaults = (
            ("situation_policy", DEFAULT_SITUATION_ASSESSMENT_POLICY),
            ("candidate_policy", DEFAULT_CANDIDATE_GENERATION_POLICY),
            ("evaluation_policy", DEFAULT_ACTION_EVALUATION_POLICY),
            ("review_policy", DEFAULT_DECISION_REVIEW_POLICY),
        )
        return (
            getattr(self, "conflict_opportunity_scheduler", None) is not None
            or getattr(self, "reference_epsilon", None) is not None
            or any(getattr(self, name, default) != default for name, default in defaults)
        )

    def propose(
        self, context: Mapping[str, Any] | CognitionState | DecisionContext
    ) -> ActionProposal:
        """Prefer DecisionContext while retaining legacy input compatibility.

        The decision boundary consumes snapshots only; it has no Store or
        WorldState reference and does not apply cognition changes.
        """
        if isinstance(context, DecisionContext):
            return self._propose_from_context(context)
        if isinstance(context, CognitionState):
            agent_id = context.agent_id
        elif isinstance(context, Mapping):
            agent_id = context.get("agent_id")
        else:
            raise TypeError(
                "context must be a DecisionContext, CognitionState, or mapping"
            )
        if not isinstance(agent_id, str) or not agent_id:
            raise ValueError("context must contain a non-empty agent_id")

        return ActionProposal(
            proposal_id=f"action-proposal:{agent_id}:placeholder",
            agent_id=agent_id,
            action_type="unselected",
            metadata={"status": "placeholder"},
        )

    def propose_from_candidates(
        self, context: DecisionContext, candidates: tuple[ActionCandidate, ...]
    ) -> ActionProposal:
        """Use the existing owner, evaluation and review path for supplied choices."""
        if not isinstance(context, DecisionContext):
            raise TypeError("social candidates require a frozen DecisionContext")
        return self._propose_from_context(context, candidate_batch=candidates)

    def _propose_from_context(
        self,
        context: DecisionContext,
        *,
        candidate_batch: tuple[ActionCandidate, ...] | None = None,
    ) -> ActionProposal:
        situation_policy = getattr(
            self, "situation_policy", DEFAULT_SITUATION_ASSESSMENT_POLICY
        )
        candidate_policy = getattr(
            self, "candidate_policy", DEFAULT_CANDIDATE_GENERATION_POLICY
        )
        evaluation_policy = getattr(
            self, "evaluation_policy", DEFAULT_ACTION_EVALUATION_POLICY
        )
        review_policy = getattr(self, "review_policy", DEFAULT_DECISION_REVIEW_POLICY)
        from cognitive_world.cognition.action_expectation import capture_selection_time
        selection_tick = capture_selection_time()
        if selection_tick is not None:
            from cognitive_world.decision.selection_context import policy_descriptor
            policy_descriptor(evaluation_policy)
            policy_descriptor(review_policy)

        situation = situation_policy.assess(context)
        if situation.owner_id != context.cognition_state.agent_id:
            raise PermissionError("situation assessment belongs to another Agent")
        generated = candidate_policy.generate(situation) if candidate_batch is None else candidate_batch
        if (
            isinstance(generated, tuple)
            and len(generated) == 2
            and isinstance(generated[1], str)
            and isinstance(generated[0], tuple)
        ):
            candidates, generation_mode = generated
        else:
            candidates = generated
            generation_mode = "replaceable_candidate_policy"
        if (
            not isinstance(candidates, tuple)
            or not candidates
            or len(candidates) > MAX_CANDIDATES
            or any(not isinstance(candidate, ActionCandidate) for candidate in candidates)
        ):
            raise ValueError("candidate policy returned an invalid or over-budget candidate batch")
        known_goals = {goal.goal_id for goal in situation.goals}
        authorized_sources = {
            reference
            for fact in situation.observed_facts
            for reference in (fact.percept_id, fact.source_event_id)
        }
        authorized_sources.update(memory.source_event_id for memory in situation.memories)
        authorized_sources.update(reference for belief in situation.beliefs for reference in belief.source_refs)
        candidate_ids: set[str] = set()
        for candidate in candidates:
            if candidate.owner_id != situation.owner_id:
                raise PermissionError("action candidate belongs to another Agent")
            if candidate.candidate_id in candidate_ids:
                raise ValueError("candidate IDs must be unique within one turn")
            candidate_ids.add(candidate.candidate_id)
            if candidate.goal_id is not None and candidate.goal_id not in known_goals:
                raise PermissionError("action candidate references a Goal outside the current context")
            if not set(candidate.source_refs).issubset(authorized_sources):
                raise PermissionError("candidate contains an unverified cognition trace reference")
            if len(candidate.steps) > 5:
                raise ValueError("candidate plan exceeds the per-turn step budget")

        scheduler = getattr(self, "conflict_opportunity_scheduler", None)
        if scheduler is not None:
            simulation_tick = getattr(self, "simulation_tick", None)
            if (
                isinstance(simulation_tick, bool)
                or not isinstance(simulation_tick, int)
                or simulation_tick < 0
            ):
                raise ValueError("Runtime-bound scheduler requires a trusted simulation tick")
            findings = scheduler.discover(
                situation, candidates, simulation_tick=simulation_tick
            )
            if not isinstance(findings, tuple):
                raise TypeError("scheduler must return an immutable finding tuple")
            # Scheduler findings are non-authoritative, owner-scoped assessment
            # inputs. They do not alter candidate generation or the proposal's
            # claimed outcome.
            if any(
                getattr(finding, "owner_id", None) != situation.owner_id
                for finding in findings
            ):
                raise PermissionError("scheduler returned a finding for another Agent")
            situation = replace(situation, scheduler_findings=findings)

        epsilon = getattr(self, "reference_epsilon", None)
        reference = None
        evidence_snapshots = ()
        if epsilon is not None:
            if type(epsilon) not in (int, float) or not math.isfinite(epsilon) or epsilon < 0:
                raise ValueError("reference epsilon must be finite and non-negative")
            if type(review_policy) is not BoundedDecisionReviewPolicy:
                raise PermissionError("reference policy requires a compatible review policy")
            from cognitive_world.decision.evidence_review import EvidenceAwareEvaluationPolicy
            if type(evaluation_policy) is DeterministicActionEvaluationPolicy:
                evaluations = evaluation_policy.evaluate(situation, candidates)
                reference = evaluation_policy.evaluate_reference(situation, candidates)
            elif type(evaluation_policy) is EvidenceAwareEvaluationPolicy:
                evaluations, reference, _snapshots = evaluation_policy.evaluate_with_reference(situation, candidates)
                evidence_snapshots = _snapshots
            else:
                raise PermissionError("reference policy requires a compatible evaluator")
            if (not isinstance(reference, tuple) or len(reference) != len(candidates)
                    or len({item.candidate_id for item in reference}) != len(candidates)
                    or {item.candidate_id for item in reference} != candidate_ids
                    or any(type(item.score) not in (int, float) or not math.isfinite(item.score) for item in reference)):
                raise ValueError("reference evaluation is incomplete or invalid")
            reference_situation = replace(situation, impulse_bias=0.0, impulse_ceiling=0.0)
            if review_policy.should_review(reference_situation, reference):
                reference = review_policy.reassess(reference_situation, candidates, reference)
        else:
            from cognitive_world.decision.evidence_review import EvidenceAwareEvaluationPolicy
            if selection_tick is not None and type(evaluation_policy) is EvidenceAwareEvaluationPolicy:
                evaluations, evidence_snapshots = evaluation_policy.evaluate_with_audit(situation, candidates)
            else:
                evaluations = evaluation_policy.evaluate(situation, candidates)
        if not isinstance(evaluations, tuple) or len(evaluations) != len(candidates):
            raise ValueError("evaluation policy returned an incomplete evaluation batch")
        if selection_tick is not None:
            from cognitive_world.decision.diagnostics import CandidateDiagnostic, number
            if epsilon is not None:
                number(epsilon)
            for batch in (evaluations, reference or ()):
                for item in batch:
                    CandidateDiagnostic(item.candidate_id, '0'*64, item.score, item.factors, item.uncertainty)
        if review_policy.should_review(situation, evaluations):
            evaluations = review_policy.reassess(situation, candidates, evaluations)
        if selection_tick is not None and (type(evaluations) is not tuple
                or len(evaluations) != len(candidates)
                or len({e.candidate_id for e in evaluations}) != len(evaluations)):
            raise ValueError('reviewed evaluations contain duplicate or extra candidate rows')
        from cognitive_world.decision.contextual_belief import adjust_evaluations
        evaluations = adjust_evaluations(situation, candidates, evaluations)
        feedback = getattr(self, "behavior_feedback", None)
        feedback_audit = [] if selection_tick is not None else None
        if feedback is not None:
            evaluations = feedback.adjust(
                situation, candidates, evaluations, tick=self.simulation_tick,
                **({'_audit': feedback_audit} if feedback_audit is not None else {}),
            )
        if reference is not None:
            reference = adjust_evaluations(reference_situation, candidates, reference)
            if feedback is not None:
                reference = feedback.adjust(
                    reference_situation, candidates, reference, tick=self.simulation_tick,
                    **({'_audit': feedback_audit} if feedback_audit is not None else {}),
                )
        if not evaluations or any(
            isinstance(item.score, bool)
            or not isinstance(item.score, (int, float))
            or not math.isfinite(float(item.score))
            for item in evaluations
        ):
            raise ValueError("candidate evaluation contains no usable scores")
        evaluation_by_id = {item.candidate_id: item for item in evaluations}
        if selection_tick is not None and (len(evaluations) != len(candidates)
                or len(evaluation_by_id) != len(evaluations)):
            raise ValueError('reviewed evaluations contain duplicate or extra candidate rows')
        if set(evaluation_by_id) != candidate_ids:
            raise ValueError("candidate evaluations do not correspond to this candidate batch")
        eligible = candidates
        if reference is not None:
            if (not isinstance(reference, tuple) or len(reference) != len(candidates)
                    or len({item.candidate_id for item in reference}) != len(candidates)
                    or {item.candidate_id for item in reference} != candidate_ids
                    or any(type(item.score) not in (int, float) or not math.isfinite(item.score) for item in reference)):
                raise ValueError("reference review is incomplete or invalid")
            by_reference = {item.candidate_id: float(item.score) for item in reference}
            best = max(by_reference.values())
            eligible = tuple(candidate for candidate in candidates
                             if best - by_reference[candidate.candidate_id] <= epsilon)
            if not eligible:
                raise ValueError("reference evaluation has no eligible candidate")
        selected = min(
            eligible,
            key=lambda candidate: (-float(evaluation_by_id[candidate.candidate_id].score), candidate.candidate_id),
        )
        from cognitive_world.cognition.action_expectation import capture_selection_time, bind_selection
        if selection_tick is not None:
            selection_tick = capture_selection_time()
        decision_trace = tuple(
            {
                "candidate_id": candidate.candidate_id,
                "candidate_source": candidate.strategy,
                "goal_id": candidate.goal_id,
                "intent": candidate.intent,
                "target": candidate.target,
                "method": candidate.method,
                "required_capabilities": candidate.required_capabilities,
                # Retain the provenance already checked for this candidate so
                # speculative branches can cite, but never broaden, its basis.
                "source_refs": candidate.source_refs,
                "domain_payload": candidate.domain_payload,
                "score": float(evaluation_by_id[candidate.candidate_id].score),
                "factors": evaluation_by_id[candidate.candidate_id].factors,
                "uncertainty": evaluation_by_id[candidate.candidate_id].uncertainty,
                "scheduler_finding_ids": tuple(
                    finding.finding_id
                    for finding in situation.scheduler_findings
                    if candidate.candidate_id in finding.candidate_ids
                ),
            }
            for candidate in sorted(
                candidates,
                key=lambda item: (
                    -float(evaluation_by_id[item.candidate_id].score), item.candidate_id
                ),
            )
        )
        # V1 binds owner explicitly in B3; do not spend the Proposal identity
        # budget a second time on an embedded owner string.
        proposal_id = (f"action-proposal:{uuid4().hex}" if selection_tick is not None else
                       f"action-proposal:{situation.owner_id}:{uuid4().hex}")
        selection_context = None
        if selection_tick is not None:
            from cognitive_world.decision.selection_context import build_context
            feedback_snapshot = None if feedback is None else {
                'half_life_ticks': feedback.half_life_ticks,
                'frustration_half_life_ticks': feedback.frustration_half_life_ticks,
                'maximum_penalty': feedback.maximum_penalty,
                'history': tuple(item for item in feedback.history if item.owner_id == situation.owner_id),
                'tick': self.simulation_tick, 'evaluation_audit': feedback_audit}
            if feedback_snapshot is not None:
                from cognitive_world.decision.consumed_failure import verify_consumed_failure
                feedback_snapshot['consumption_proofs'] = tuple(verify_consumed_failure(item,
                    history=selection_tick.issuer.history,
                    memory_store=selection_tick.issuer.store_for(situation.owner_id),
                    trust=selection_tick.issuer.trust, tick=selection_tick.tick)
                    for item in feedback_snapshot['history'] if item.consumption is not None)
            selection_context = build_context(proposal_id, situation.owner_id, selected, candidates,
                evaluations, evaluator=evaluation_policy, review=review_policy, situation=situation,
                reference=reference, epsilon=epsilon, evidence=evidence_snapshots, feedback=feedback_snapshot,
                runtime={'timeline_id': selection_tick.timeline_id,
                    'generation': selection_tick.permit.restore_generation,
                    'session_id': selection_tick.permit.session_id, 'tick': selection_tick.tick})
        proposal = ActionProposal(
            proposal_id=proposal_id,
            agent_id=situation.owner_id,
            # ActionProposal.action_type has always been an open string; use
            # the candidate's own intent rather than imposing an action enum.
            action_type=selected.intent,
            target_refs=[] if selected.target is None else [selected.target],
            parameters={
                "goal_id": selected.goal_id,
                "intent": selected.intent,
                "method": selected.method,
                "tools": selected.tools,
                "required_capabilities": selected.required_capabilities,
                "preconditions": selected.preconditions,
                "steps": selected.steps,
                "expected_result": selected.expected_result,
                "uncertainties": selected.uncertainties,
                "estimated_risk": selected.estimated_risk,
                "estimated_cost": selected.estimated_cost,
                "commitment": selected.commitment,
                "domain_payload": selected.domain_payload,
            },
            reasoning_refs=list(selected.source_refs),
            metadata={
                "candidate_id": selected.candidate_id,
                "candidate_source": selected.strategy,
                "generation_mode": generation_mode,
                "status": ("non_physical_choice" if type(candidate_policy) is _ReactionChoice
                           and selected is candidate_policy.candidates[-1] else "attempt_proposed"),
                # Bounded numeric/rule diagnostics for engineering reports;
                # this is not passed through the Presentation contract.
                **({"decision_trace": decision_trace} if selection_context is None else
                   {'decision_schema_version': 1, 'selection_context_digest':
                    selection_context.diagnostics.selection_context_digest,
                    'diagnostic_digest': selection_context.diagnostics.sha256_hex}),
                "selected_candidate_id": selected.candidate_id,
            },
        )
        if selection_context is not None:
            proposal._selection_context = selection_context
        proposal = bind_selection(proposal, selection_tick, selected=selected)
        if type(candidate_policy) is _ReactionChoice:
            candidate_policy.bind(selected, proposal)
        return proposal
