from copy import deepcopy

from cognitive_world.core.world_state import WorldState
from cognitive_world.event import EventFactory, EventHistory
from cognitive_world.resolution import ResolutionResult
from cognitive_world.decision.attempt import Attempt
from _trusted_event_support import FixedResolutionEngine
import pytest


@pytest.fixture
def factory_source():
    from test_action_expectation import _fresh, _selected
    rt, _, _, _ = _fresh()
    with rt.write_fence.operation():
        proposal, original = _selected(rt)
        attempt = Attempt('attempt_001', original.agent_id, original.action_proposal_id,
            original.action_type, original.target_refs, original.parameters, original.metadata,
            intent_id=original.intent_id, initiator_id=original.initiator_id)
        issuer = rt.event_processor.action_expectations
        record = issuer.freeze(attempt, proposal, origin='npc')
        issuer.begin_resolution(record)
        factory = EventFactory(action_expectations=issuer)
        def make(**kwargs):
            return FixedResolutionEngine(kwargs['decision']).resolve(attempt)
        yield make, factory, {'action_expectation_id':record.record_id,
                              'action_proposal_id':proposal.proposal_id}


def test_resolution_result_creates_event_with_resolution_source(factory_source):
    trusted_result, factory, options = factory_source
    from cognitive_world.resolution.engine import ResolutionDecision
    result = trusted_result(decision=ResolutionDecision(True, "door_opened", metadata={"timestamp": "t42", "rule_ref": "rule_001"}))

    event = factory.create_from_resolution(result, **options)

    assert event.id == "event:resolution:attempt_001"
    assert event.type == "resolution"
    assert event.timestamp == "t42"
    assert event.cause == "attempt_001"
    assert event.changes == [{"success": True, "outcome": "door_opened"}]
    assert event.metadata["resolution_id"] == "resolution:attempt_001"
    assert event.metadata["attempt_id"] == "attempt_001"
    assert event.metadata["rule_ref"] == "rule_001"


def test_factory_does_not_modify_resolution_result(factory_source):
    trusted_result, factory, options = factory_source
    from cognitive_world.resolution.engine import ResolutionDecision
    result = trusted_result(decision=ResolutionDecision(True, "completed", metadata={"timestamp": "t42", "nested": {"values": ["before"]}}))
    original = deepcopy(result)

    factory.create_from_resolution(result, **options)

    assert result == original
    assert result.metadata == original.metadata


def test_factory_does_not_modify_world_state_or_execute_event(factory_source):
    trusted_result, factory, options = factory_source
    world_state = WorldState()
    event_history = EventHistory()
    before_world = (world_state.entities, world_state.facts)
    before_events = event_history.get_events()
    from cognitive_world.resolution.engine import ResolutionDecision
    result = trusted_result(decision=ResolutionDecision(True, "completed"))

    event = factory.create_from_resolution(result, **options)

    assert (world_state.entities, world_state.facts) == before_world
    assert event_history.get_events() == before_events
    assert event.id == "event:resolution:attempt_001"
