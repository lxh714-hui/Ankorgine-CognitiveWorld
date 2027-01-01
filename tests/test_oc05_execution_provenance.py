"""Formal action source is verified independently of controlled adjudication."""
from copy import deepcopy
from dataclasses import replace

import pytest

from cognitive_world.cognition.runtime import CognitionState
from cognitive_world.decision import AgentDecision
from cognitive_world.decision.action_pipeline import ActionPipeline
from cognitive_world.decision.attempt import Attempt
from cognitive_world.decision.autonomous import ActionCandidate
from cognitive_world.decision.context import DecisionContext
from cognitive_world.event import EventProcessor, EventHistory, EventFactory, SystemEventFactory
from cognitive_world.resolution.action_flow import ActionResolutionFlow
from cognitive_world.resolution.causal import MethodBasedResolutionEngine
from cognitive_world.runtime.clock import SimulationClock
from test_causal_resolution_open_methods import _route_world
from test_action_expectation import _fresh, _selected


def snapshot(world, history):
    return deepcopy((dict(world.entities), dict(world.locations), dict(world.environment), dict(world.relationships),
                     tuple(history.get_events())))


def standalone():
    world, history, clock = _route_world(), EventHistory(), SimulationClock(1)
    candidate = ActionCandidate('oc05', 'agent-a', None, 'move', 'route-1', 'walk through route 1',
        (), (), (), (), 'No assumed outcome.', (), 0., 0., .5, (), 'content')
    proposal = AgentDecision().propose_from_candidates(DecisionContext(CognitionState('agent-a')), (candidate,))
    attempt = ActionPipeline().create_attempt(proposal)
    engine = MethodBasedResolutionEngine(world)
    flow = ActionResolutionFlow(engine, world_state=world, event_history=history)
    processor = EventProcessor(world_state=world, event_history=history, simulation_clock=clock)
    return world, history, clock, proposal, attempt, flow, processor


@pytest.mark.parametrize('entry', ['flow', 'execute', 'factory', 'factory_with_claimed_id'])
def test_unbound_direct_decision_has_no_formal_action_source(entry):
    world, history, clock, proposal, attempt, flow, processor = standalone()
    before = snapshot(world, history)
    assert proposal.metadata.get('decision_schema_version') is None
    assert not hasattr(proposal, '_b3_source') and processor.write_fence is None
    with pytest.raises(PermissionError):
        if entry == 'flow':
            _, event = flow.execute_with_result(attempt, action_proposal_id=proposal.proposal_id,
                                               simulation_tick=clock.capture())
        elif entry == 'execute':
            event = flow.execute(attempt, simulation_tick=clock.capture())
        else:
            flow.resolution_engine.simulation_time = clock.capture()
            result = flow.resolution_engine.resolve(attempt)
            assert result._has_valid_confirmation(attempt)
            event = EventFactory().create_from_resolution(result, action_proposal_id=proposal.proposal_id,
                **({'action_expectation_id': 'claimed-authorization'} if entry.endswith('id') else {}))
        processor.dispatch_with_evidence(event)
    assert snapshot(world, history) == before
    assert proposal.runtime_write_permit is None


def test_bound_attempt_can_omit_optional_proposal_without_losing_its_source():
    rt, _, memory, _ = _fresh()
    with rt.write_fence.operation():
        proposal, attempt = _selected(rt)
        flow = rt.agent_action_loop.action_resolution_flow
        resolution, event = flow.execute_with_result(attempt, simulation_tick=rt.context.clock.capture())
        assert resolution.confirmed and not resolution.success
        assert event.metadata['action_proposal_id'] == proposal.proposal_id
        rt.event_processor.dispatch_with_evidence(event)
        assert rt.context.event_history.get_event(event.id) == event
        before = tuple(rt.context.event_history.get_events()), memory.get_all_memories()
        rt.event_processor.dispatch_with_evidence(event)
        assert before == (tuple(rt.context.event_history.get_events()), memory.get_all_memories())
        with pytest.raises(PermissionError): flow.execute_with_result(attempt, simulation_tick=rt.context.clock.capture())
        assert before == (tuple(rt.context.event_history.get_events()), memory.get_all_memories())


@pytest.mark.parametrize('attack', ['actor','proposal','target','method','source_refs','source_digest','domain_payload',
    'selected','marker','timeline','generation','session','tick'])
def test_copied_or_modified_attempt_cannot_gain_execution_source(attack):
    rt, _, memory, _ = _fresh()
    with rt.write_fence.operation():
        proposal, attempt = _selected(rt)
        values = attempt._resolution_snapshot()
        if attack == 'actor': values = (values[0], 'foreign', *values[2:])
        elif attack == 'proposal': values = (*values[:2], 'foreign-proposal', *values[3:])
        elif attack == 'target': values[4][0] = 'object:foreign'
        elif attack == 'method': values[5]['method'] = 'different'
        elif attack == 'source_refs': values[6]['action_proposal_reasoning_refs'] = ['foreign']
        elif attack == 'source_digest': values[6]['action_expectation_source']['content_digest'] = '0'*64
        elif attack == 'domain_payload': values[5]['domain_payload'] = 'forged'
        elif attack == 'selected': values[6]['selected_candidate_id'] = 'foreign'
        elif attack == 'marker': values[6].pop('decision_schema_version')
        elif attack == 'timeline': rt.context.event_history.timeline_id = 'sibling'
        elif attack == 'generation': rt.write_fence.freeze_and_advance(); rt.write_fence.unfreeze()
        elif attack == 'session': rt.write_fence.session_id = 'foreign'
        elif attack == 'tick':
            # Resolve at a past, clock-issued time; source confirmation is not current.
            old = rt.context.clock.capture()
            rt.context.clock.advance(1)
        changed = Attempt(values[0], values[1], values[2], values[3], values[4], values[5], values[6],
                          intent_id=values[7], initiator_id=values[8])
        before, memories = snapshot(rt.context.world_state, rt.context.event_history), memory.get_all_memories()
        with pytest.raises(PermissionError):
            _, event = rt.agent_action_loop.action_resolution_flow.execute_with_result(changed,
                simulation_tick=old if attack == 'tick' else rt.context.clock.capture())
            rt.event_processor.dispatch_with_evidence(event)
        assert snapshot(rt.context.world_state, rt.context.event_history) == before
        # An expectation may legitimately be frozen before a stale result is refused.
        assert not any(m.type == 'system_action_result_association_v1' for m in memory.get_all_memories())


@pytest.mark.parametrize('attack', ['missing_receipt','fake_receipt','foreign_processor','mutated_result'])
def test_direct_processor_submission_cannot_bypass_factory_source_validation(attack):
    rt, _, memory, _ = _fresh()
    with rt.write_fence.operation():
        proposal, attempt = _selected(rt)
        result, event = rt.agent_action_loop.action_resolution_flow.execute_with_result(
            attempt, action_proposal=proposal, simulation_tick=rt.context.clock.capture())
        assert event.has_trusted_source('resolution')
        before, memories = snapshot(rt.context.world_state, rt.context.event_history), memory.get_all_memories()
        if attack == 'missing_receipt': del event._action_execution_receipt
        elif attack == 'fake_receipt': event._action_execution_receipt = {'authorized': True}
        elif attack == 'mutated_result': result._metadata['unrelated-change'] = True
        else: rt.event_processor.action_expectations = None
        with pytest.raises(PermissionError): rt.event_processor.dispatch_with_evidence(event)
        assert snapshot(rt.context.world_state, rt.context.event_history) == before
        assert memory.get_all_memories() == memories


def test_system_event_is_not_indiscriminately_subject_to_npc_b3():
    from cognitive_world.event import RoomLightChangedHandler
    from cognitive_world.core.world_state import WorldState
    world, history = WorldState(), EventHistory()
    world.load_environment_data('room', {'light_on': False})
    processor = EventProcessor(world_state=world, event_history=history)
    processor.register_handler('room_light_changed', RoomLightChangedHandler())
    event = SystemEventFactory().create(event_id='oc05-system', event_type='room_light_changed', timestamp='0',
        changes=[{'room_id':'room','from_light_on':False,'to_light_on':True}])
    processor.dispatch_with_evidence(event)
    assert world.environment['room']['light_on'] is True
    assert history.get_event(event.id) == event


@pytest.mark.parametrize('attack', ['missing_receipt','fake_receipt','expired_request','session','tick','result'])
def test_authenticated_player_source_is_exact_and_request_scoped(attack, monkeypatch):
    from test_player_vertical_slice import live_player, request
    from cognitive_world.player import action_source
    service, world, history, observations, _ = live_player()
    before = snapshot(world, history)
    delivered = observations.all()
    dispatch = service.processor.dispatch_with_evidence
    checked = []
    def attacked(event):
        assert event.has_trusted_source('resolution')
        assert type(event._action_execution_receipt) is action_source._PlayerActionReceipt
        if attack == 'missing_receipt': del event._action_execution_receipt
        elif attack == 'fake_receipt': event._action_execution_receipt = {'authorized':True}
        elif attack == 'expired_request':
            token = action_source._CURRENT.set(None)
            try:
                with pytest.raises(PermissionError): dispatch(event)
            finally: action_source._CURRENT.reset(token)
            checked.append(True)
            raise PermissionError('expected expired-request rejection')
        elif attack == 'session':
            service.context.player_session = replace(service.context.player_session, session_id='foreign')
        elif attack == 'tick': service.context.clock.advance(1)
        else: event._action_execution_receipt.result._metadata['changed'] = True
        with pytest.raises(PermissionError): dispatch(event)
        checked.append(True)
        raise PermissionError('expected source rejection')
    monkeypatch.setattr(service.processor, 'dispatch_with_evidence', attacked)
    with pytest.raises(PermissionError):
        service.submit(request())
    assert checked == [True]
    assert snapshot(world, history) == before
    assert observations.all() == delivered
