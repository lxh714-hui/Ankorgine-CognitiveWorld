import pytest

from cognitive_world.agent import (
    AgentActionLoop,
    Character,
    CognitionContext,
    RuntimeAgent,
)
from cognitive_world.cognition import CognitionContainer, MemoryStore
from cognitive_world.core.event import Event
from cognitive_world.core.world_state import WorldState
from cognitive_world.decision import ActionProposal
from cognitive_world.event.history import EventHistory
from cognitive_world.resolution.action_flow import ActionResolutionFlow
from cognitive_world.resolution.result import ResolutionResult
from cognitive_world.resolution.engine import ResolutionDecision
from _trusted_event_support import FixedResolutionEngine as TrustedTestResolutionEngine


class FixedDecision:
    def __init__(self, proposal):
        self.proposal = proposal

    def propose(self, context):
        return self.proposal


class ConfirmedResolutionEngine(TrustedTestResolutionEngine):
    def __init__(self):
        super().__init__(ResolutionDecision(True, "confirmed"))


def make_action_loop():
    return AgentActionLoop(
        action_resolution_flow=ActionResolutionFlow(
            resolution_engine=ConfirmedResolutionEngine()
        )
    )


def make_context():
    character = Character(
        id="character_001",
        agent_id="agent_001",
        personality_id="personality_001",
    )
    return CognitionContext.from_character(
        character,
        CognitionContainer(),
        MemoryStore(),
    )


def test_agent_action_loop_flows_proposal_through_attempt_to_event():
    agent = RuntimeAgent("agent_001", "character_001")
    context = make_context()
    proposal = ActionProposal(
        "proposal_001", "agent_001", "interact", target_refs=["object_001"]
    )

    event = make_action_loop().run_turn(agent, context, FixedDecision(proposal))

    assert isinstance(event, Event)
    assert event.metadata["action_proposal_id"] == "proposal_001"
    assert event.metadata["attempt_id"].startswith("attempt:")
    assert event.metadata["resolution_id"] == f"resolution:{event.metadata['attempt_id']}"


def test_event_traces_attempt_and_resolution_sources():
    event = make_action_loop().run_turn(
        RuntimeAgent("agent_001"),
        make_context(),
        FixedDecision(ActionProposal("proposal_002", "agent_001", "wait")),
    )

    assert event.cause == event.metadata["attempt_id"]
    assert event.metadata["resolution_id"] == f"resolution:{event.cause}"
    assert event.metadata["action_proposal_id"] == "proposal_002"


def test_loop_does_not_update_world_state_or_event_history():
    agent = RuntimeAgent("agent_001")
    context = make_context()
    world_state = WorldState()
    event_history = EventHistory()
    event_history.append(Event("existing", "existing", "t1"))
    before_world = (world_state.entities, world_state.facts)
    before_events = event_history.get_events()

    make_action_loop().run_turn(
        agent,
        context,
        FixedDecision(ActionProposal("proposal_003", "agent_001", "wait")),
    )

    assert (world_state.entities, world_state.facts) == before_world
    assert event_history.get_events() == before_events


@pytest.mark.parametrize("case", ["C03", "D03", "D04", "D06", "D07", "D08"])
def test_wp04_loop_boundaries(case, monkeypatch):
    from copy import copy
    from dataclasses import replace
    from test_anchor_new_world_host import _wp04_world, _wp04_capture, _wp03_action
    from cognitive_world.decision.autonomous import _HOLD, _candidate
    from cognitive_world.decision.evidence_review import EvidenceAwareEvaluationPolicy

    session = _wp04_world(case)
    try:
        records = _wp04_capture(session, monkeypatch)
        runtime = session.runtime
        loop = runtime.agent_action_loop
        error = RuntimeError("decision failed")
        calls = []

        class Custom:
            def generate(self, situation):
                if case == "D08":
                    raise error
                return (_candidate(
                    situation, index=0, goal=situation.goals[0], intent="Wait",
                    target="object:missing" if case == "C03" else None, method="wait",
                    expected_result="unknown", strategy="deterministic_goal_fallback",
                ),)

        if case in ("C03", "D04", "D07", "D08"):
            runtime.agent_decision.candidate_policy = Custom()
        if case == "D03":
            evaluate = EvidenceAwareEvaluationPolicy.evaluate_with_audit

            def prefer_hold(self, situation, candidates):
                scored, audit = evaluate(self, situation, candidates)
                assert len(candidates) == 2 and candidates[0].target and candidates[-1].strategy == _HOLD
                # The real review re-sums factors, so control the input factor as well.
                return tuple(replace(e, score=float(i), factors=(("base", float(i)),))
                             for i, e in enumerate(scored)), audit

            monkeypatch.setattr(EvidenceAwareEvaluationPolicy, "evaluate_with_audit", prefer_hold)

        submit = loop.action_pipeline.create_attempt

        def counted(*args, **kwargs):
            calls.append(args[0])
            return submit(*args, **kwargs)

        monkeypatch.setattr(loop.action_pipeline, "create_attempt", counted)
        checks = []
        if case == "D06":
            from cognitive_world.decision.agent_decision import _ReactionChoice
            consume = _ReactionChoice.consume

            def check(self, agent, original, proposal):
                with pytest.raises(PermissionError):
                    consume(self, agent, original, copy(proposal))
                with pytest.raises(PermissionError):
                    self.bind(copy(self.candidates[-1]), proposal)
                reason = consume(self, agent, original, proposal)
                with pytest.raises(PermissionError):
                    consume(self, agent, original, proposal)
                with pytest.raises(PermissionError):
                    original.run_proposal_with_result(proposal)
                with pytest.raises(PermissionError):
                    submit(copy(proposal))
                with pytest.raises(PermissionError):
                    self.bind(self.candidates[-1], proposal)
                checks.append(True)
                return reason

            monkeypatch.setattr(_ReactionChoice, "consume", check)

        _wp03_action(session)
        if case == "D08":
            batch, = runtime.context.agent_scheduler.responsibility_evidence().batches
            assert batch.items[0].effects[0].failure.error is error
            assert not calls and not records
            return
        result, = records
        if case in ("D03", "D06"):
            assert not calls and result.attempt is None and result.event is None
            assert result.non_physical_reason == (
                "defer_available_action" if case == "D03" else "no_verified_match"
            )
            if case == "D06":
                assert checks == [True]
            return
        assert calls == [result.proposal] and result.non_physical_reason is None
        assert result.resolution.outcome == "unresolved" and result.event is None
        assert result.attempt.target == ("object:missing" if case == "C03" else None)
    finally:
        session.close()
