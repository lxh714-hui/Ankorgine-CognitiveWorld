import pytest

from cognitive_world.agent import (
    AgentActionLoop,
    AgentRegistry,
    Character,
    CognitionContext,
    RuntimeAgent,
)
from cognitive_world.cognition import CognitionContainer, MemoryStore
from cognitive_world.core.event import Event
from cognitive_world.core.world_state import WorldState
from cognitive_world.decision import ActionProposal, AgentDecision
from cognitive_world.event.history import EventHistory
from cognitive_world.runtime import (
    AgentScheduler,
    RuntimeContext,
    ScheduledEvent,
    SimulationClock,
    SimulationRuntime,
)
from cognitive_world.resolution.action_flow import ActionResolutionFlow
from cognitive_world.resolution.result import ResolutionResult
from cognitive_world.resolution.engine import ResolutionDecision
from _trusted_event_support import FixedResolutionEngine as TrustedTestResolutionEngine


class FixedDecision(AgentDecision):
    def propose(self, context):
        return ActionProposal(
            "proposal_001", context.cognition_state.agent_id, "wait"
        )


class ConfirmedResolutionEngine(TrustedTestResolutionEngine):
    def __init__(self):
        super().__init__(ResolutionDecision(True, "confirmed"))


class RecordingLoop:
    def __init__(self):
        self.calls = []

    def run_turn(self, agent, cognition_context, decision):
        self.calls.append((agent, cognition_context, decision))
        return Event("generated", "test", "t1")


def make_agent_context():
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


def make_runtime(agent_execute_time, loop):
    world_state = WorldState()
    event_history = EventHistory()
    agent_scheduler = AgentScheduler()
    agent_scheduler.schedule_agent("agent_001", agent_execute_time)
    registry_agent = RuntimeAgent("agent_001", "character_001")
    context = RuntimeContext(
        clock=SimulationClock(),
        world_state=world_state,
        event_history=event_history,
        agent_scheduler=agent_scheduler,
        agent_registry=AgentRegistry(),
    )
    context.agent_registry.register(registry_agent)
    cognition_context = make_agent_context()
    runtime = SimulationRuntime(
        context=context,
        agent_action_loop=loop,
        cognition_context_provider=lambda _agent: cognition_context,
        agent_decision=FixedDecision(),
    )
    return runtime, context, cognition_context


def test_due_agent_is_executed_and_generated_event_sources_are_preserved():
    loop = RecordingLoop()
    runtime, context, cognition_context = make_runtime(agent_execute_time=1, loop=loop)

    results = runtime.step()

    assert len(loop.calls) == 1
    agent, supplied_context, decision = loop.calls[0]
    assert agent.agent_id == "agent_001"
    assert supplied_context is cognition_context
    assert isinstance(decision, FixedDecision)
    assert results == (Event("generated", "test", "t1"),)
    assert context.clock.current_time == 1


def test_agent_duplicate_occurrences_link_to_selected_turn_and_preserve_budget_order():
    loop = RecordingLoop()
    runtime, context, _ = make_runtime(agent_execute_time=1, loop=loop)
    scheduler = context.agent_scheduler
    scheduler.schedule_agent("missing_zzz", 0)
    scheduler.schedule_agent("agent_001", 0)
    scheduler.schedule_agent("agent_001", 1)
    runtime.maximum_agent_actions_this_step = 1
    generated, = runtime.step()
    batch, = scheduler.responsibility_evidence().batches
    budget, selected, duplicate1, duplicate2 = batch.items
    assert [item.admission.occurrence for item in batch.items] == [1, 2, 0, 3]
    assert budget.disposition == "AGENT_BUDGET_EXHAUSTED" and not budget.effects
    assert all(duplicate.disposition == "COALESCED" and duplicate.selected_occurrence == 2
               and not duplicate.effects for duplicate in (duplicate1, duplicate2))
    turn, = selected.effects
    assert turn.stage == "AGENT_TURN" and turn.outcome == "RETURNED"
    assert turn.target is loop.calls[0][0]
    assert selected.downstream_event is generated and selected.handoff == "NO_PROCESSOR"
    assert selected.canonical_commitment == selected.delivery == "UNKNOWN"
    assert batch.retired and len(loop.calls) == 1


def test_agent_missing_and_preparation_failure_do_not_enter_turn(monkeypatch):
    loop = RecordingLoop()
    runtime, context, _ = make_runtime(agent_execute_time=1, loop=loop)
    scheduler = context.agent_scheduler
    scheduler.schedule_agent("missing", 1)
    failure = ValueError("cognition setup")

    def fail(_agent):
        raise failure

    monkeypatch.setattr(runtime, "_bind_cross_agent_goal_projection", lambda _tick: None)
    runtime.cognition_context_provider = fail
    assert runtime.step() == ()
    batch, = scheduler.responsibility_evidence().batches
    preparation, missing = batch.items
    assert preparation.disposition == "PREPARATION_FAILED"
    assert preparation.preparation_failure.error is failure
    assert missing.disposition == "MISSING_AGENT"
    assert batch.retired and not preparation.effects and not missing.effects and loop.calls == []


def test_agent_turn_return_is_separate_from_child_event_dispatch_failure():
    loop = RecordingLoop()
    runtime, context, _ = make_runtime(agent_execute_time=1, loop=loop)
    failure = ValueError("child dispatch")
    dispatched = []

    class Processor:
        def dispatch(self, event):
            dispatched.append(event)
            raise failure

    runtime.event_processor = Processor()
    assert runtime.step() == ()
    batch, = context.agent_scheduler.responsibility_evidence().batches
    item, = batch.items
    turn, child = item.effects
    assert turn.stage == "AGENT_TURN" and turn.outcome == "RETURNED"
    assert child.stage == "EVENT_DISPATCH" and child.outcome == "RAISED_UNKNOWN"
    assert child.failure.error is failure
    assert child.target is item.downstream_event is dispatched[0]
    assert item.canonical_commitment == item.delivery == "UNKNOWN"
    assert len(dispatched) == len(loop.calls) == 1


def test_event_and_agent_batches_share_only_their_exact_step_invocation():
    loop = RecordingLoop()
    runtime, context, _ = make_runtime(agent_execute_time=1, loop=loop)
    scheduler = context.scheduler
    scheduler.schedule(ScheduledEvent(1, Event("scheduled-one", "test", "t1")))
    scheduler.schedule(ScheduledEvent(2, Event("scheduled-two", "test", "t2")))
    context.agent_scheduler.schedule_agent("agent_001", 2)

    runtime.run(2)

    event_evidence = scheduler.responsibility_evidence()
    agent_evidence = context.agent_scheduler.responsibility_evidence()
    assert event_evidence.owner_identity is not agent_evidence.owner_identity
    events = event_evidence.batches
    agents = agent_evidence.batches
    assert [batch.tick for batch in events] == [1, 2]
    assert [batch.tick for batch in agents] == [1, 2]
    assert events[0].invocation is agents[0].invocation
    assert events[1].invocation is agents[1].invocation
    assert events[0].invocation.identity is not events[1].invocation.identity
    assert all(batch.retired for batch in (*events, *agents))


def test_real_action_loop_returns_event_with_attempt_and_proposal_trace():
    action_loop = AgentActionLoop(
        action_resolution_flow=ActionResolutionFlow(
            resolution_engine=ConfirmedResolutionEngine()
        )
    )
    runtime, _, _ = make_runtime(agent_execute_time=1, loop=action_loop)

    (event,) = runtime.step()

    assert event.metadata["action_proposal_id"] == "proposal_001"
    assert event.metadata["attempt_id"]
    assert event.metadata["resolution_id"] == f"resolution:{event.metadata['attempt_id']}"
    assert event.id == f"event:{event.metadata['resolution_id']}"


def test_agent_not_due_is_not_executed():
    loop = RecordingLoop()
    runtime, _, _ = make_runtime(agent_execute_time=2, loop=loop)

    assert runtime.step() == ()
    assert loop.calls == []


def test_runtime_does_not_apply_generated_event_or_write_event_history():
    loop = RecordingLoop()
    runtime, context, _ = make_runtime(agent_execute_time=1, loop=loop)
    world_state = context.world_state
    event_history = context.event_history
    before_world = (world_state.entities, world_state.facts)
    before_events = event_history.get_events()

    runtime.step()

    assert (world_state.entities, world_state.facts) == before_world
    assert event_history.get_events() == before_events


def test_without_action_loop_existing_runtime_behavior_and_agent_queue_remain():
    context = RuntimeContext(
        SimulationClock(),
        WorldState(),
        EventHistory(),
        agent_scheduler=AgentScheduler(),
    )
    context.agent_scheduler.schedule_agent("agent_001", execute_time=1)
    runtime = SimulationRuntime(context)

    assert runtime.step() == ()
    assert context.agent_scheduler.get_due_agents(1) == ("agent_001",)


@pytest.mark.parametrize("case", ["C06", "C07", "E04", "E05", "E06"])
def test_wp04_runtime_boundaries(case, monkeypatch):
    from test_anchor_new_world_host import _wp04_world, _wp03_action, _wp03_turn

    session = _wp04_world("C01")
    try:
        runtime = session.runtime
        loop = runtime.agent_action_loop
        context = runtime.context
        player = context.player_session.controlled_agent_id
        scheduler = context.agent_scheduler
        tick = context.clock.current_time
        if case == "E04":
            session.player_service._reaction_target = (
                runtime, context.player_session, context.agent_registry.get(player),
            )
        if case == "E05":
            scheduler.schedule_agent(player, tick)
            scheduler.schedule_agent(session.player_service._reaction_target[2].agent_id, tick + 1)
        queued = scheduler.responsibility_evidence().queued
        events = context.scheduler.responsibility_evidence()
        proposals = []
        execute = loop.agent_turn.execute

        def after_selection(*args, **kwargs):
            proposal = execute(*args, **kwargs)
            proposals.append(proposal)
            if case == "C06":
                runtime.freeze_writes()
            if case == "C07":
                monkeypatch.setattr(loop.action_resolution_flow, "action_expectations", None)
            return proposal

        monkeypatch.setattr(loop.agent_turn, "execute", after_selection)
        _wp03_action(session)
        evidence = scheduler.responsibility_evidence()
        assert evidence.queued == queued and context.scheduler.responsibility_evidence() == events
        assert context.clock.current_time == tick
        if case == "E04":
            assert not evidence.batches and not proposals
            return
        proposal, = proposals
        assert proposal.agent_id != player
        if case in ("C06", "C07"):
            batch, = evidence.batches
            item, = batch.items
            effect, = item.effects
            assert effect.failure is not None and item.downstream_event is None
        else:
            assert _wp03_turn(session).downstream_event is not None
    finally:
        if session.runtime.write_fence.frozen:
            session.runtime.unfreeze_writes()
        session.close()
