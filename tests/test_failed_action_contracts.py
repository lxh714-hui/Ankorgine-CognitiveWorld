"""Failure descriptions, historical authenticity and live sources are distinct."""
from copy import deepcopy
from dataclasses import replace

import pytest

from cognitive_world.core.persistence import PersistedValueCodec
from cognitive_world.core.world_state import WorldState, WorldStateSlot
from cognitive_world.event.attempt_source import verify_confirmed_failure_event
from cognitive_world.event.persistence import verify_and_restore_event_records
from cognitive_world.resolution.engine import ResolutionDecision, ResolutionEngine


class LockedDoorEngine(ResolutionEngine):
    """Fixed failure adjudication only; never issues execution authority."""
    def __init__(self, world, history, door):
        self.world, self.history, self.door = world, history, door
        self.attempt = None
        self.simulation_time = None

    def _adjudicate(self, attempt):
        self.attempt = attempt
        tick = self.simulation_time.tick
        reads = (self.world.read_state_slot(
            WorldStateSlot('environment', self.door, ('is_locked',)),
            event_history=self.history).to_record(),)
        return ResolutionDecision(False, 'confirmed locked door', metadata={
            'simulation_tick': tick,
            'confirmed_failure_conditions': {
                'conditions': ('door_locked', 'attempt_method_does_not_unlock'),
                'source_refs': ('world_state:environment:' + self.door,),
                'state_slot_reads': reads,
            },
        })


def application_runtime():
    from test_save_restore_end_to_end import _live_runtime, _observe_door
    from cognitive_world.core.persistence import HmacPersistenceTrust
    from cognitive_world.core.entity import Entity
    trust = HmacPersistenceTrust(b'b3-test-key-immutable-result-000000')
    rt, _, _ = _live_runtime(trust, door_locked=True)
    # Install the second endpoint before initialization closes. This makes the
    # hostile relationship update schema-valid, rather than a self-loop test.
    rt.context.world_state.load_entity(Entity('failure-fixture-item', 'object'))
    _observe_door(rt, 'b3-known-door')
    return rt, trust


def npc():
    from test_save_restore_end_to_end import AGENT_ID, DOOR_ID
    from cognitive_world.cognition.action_expectation import selection_scope
    from cognitive_world.cognition.runtime import CognitionState
    from cognitive_world.decision import AgentDecision
    from cognitive_world.decision.autonomous import ActionCandidate
    from cognitive_world.decision.context import DecisionContext
    rt, trust = application_runtime()
    engine = LockedDoorEngine(rt.context.world_state, rt.context.event_history, DOOR_ID)
    rt.agent_action_loop.action_resolution_flow.resolution_engine = engine

    def prepare():
        candidate = ActionCandidate('locked-operation', AGENT_ID, None, 'operate', DOOR_ID,
            'push the door open', (), (), (), (), 'No outcome presumed.', (),
            0., 0., 1., (), 'test-installed-candidate')
        with selection_scope(rt.event_processor.action_expectations):
            proposal = AgentDecision().propose_from_candidates(
                DecisionContext(CognitionState(AGENT_ID)), (candidate,))
        return rt.agent_action_loop.run_proposal_with_result(
            proposal, simulation_tick=rt.context.clock.capture())
    return rt, trust, engine, prepare


def player():
    from test_save_restore_end_to_end import AGENT_ID, DOOR_ID
    from cognitive_world.player import PlayerActionRequest, PlayerActionService
    from cognitive_world.runtime.context import PlayerMode, PlayerSessionBinding
    from cognitive_world.decision import ActionPipeline
    from cognitive_world.resolution.action_flow import ActionResolutionFlow
    from cognitive_world.presentation.gateway import InMemoryChatOutputGateway
    rt, trust = application_runtime()
    # Explicit test application role assignment, using the production session
    # contract and canonical registered Character; not a source receipt.
    rt.context.player_session = PlayerSessionBinding(
        'failed-action-session', 'failed-action-player', PlayerMode.ROLEPLAY, AGENT_ID)
    engine = LockedDoorEngine(rt.context.world_state, rt.context.event_history, DOOR_ID)
    service = PlayerActionService(rt.context, rt.event_processor, ActionPipeline(),
        ActionResolutionFlow(engine, world_state=rt.context.world_state,
                             event_history=rt.context.event_history),
        InMemoryChatOutputGateway(rt.context), world_id='failed-action-world')
    request = PlayerActionRequest('failed-action-request', 'failed-action-session',
        'failed-action-world', 'operate', 'push the door open', DOOR_ID)
    return rt, trust, engine, service, request


def world_snapshot(world):
    return deepcopy((dict(world.entities), dict(world.locations), dict(world.relationships),
                     dict(world.environment), dict(world.facts), world._slot_origins))


def assert_history_contract(world, history, trust, event, attempt, before):
    assert world.environment[attempt.target_refs[0]].is_locked is True
    assert world_snapshot(world) == before
    assert not world.changed_slot_records_for_event(event.id)
    assert event.cause == attempt.id
    assert event.metadata['attempt_fingerprint'] == attempt.content_fingerprint()
    assert event.metadata['action_proposal_id'] == attempt.action_proposal_id
    assert verify_confirmed_failure_event(history.get_event(event.id), attempt=attempt)
    restored, _, _ = verify_and_restore_event_records(
        history.export_persisted_records(), codec=PersistedValueCodec(), trust=trust,
        expected_timeline_id=history.timeline_id)
    failed = [e for e in restored if e.id == event.id]
    assert len(failed) == 1
    assert verify_confirmed_failure_event(failed[0], attempt=attempt)
    assert getattr(failed[0], '_action_execution_receipt', None) is None
    return failed[0]


def test_npc_operate_failure_preserves_all_original_history_guarantees():
    rt, trust, engine, prepare = npc()
    p = rt.event_processor
    with rt.write_fence.operation():
        execution = prepare()
        assert execution.attempt.action_type == 'operate'
        assert execution.resolution.confirmed and execution.resolution.success is False
        assert engine.attempt is execution.attempt
        before = world_snapshot(p.world_state)
        evidence = p.dispatch_with_evidence(execution.event)
        historical = assert_history_contract(p.world_state, p.event_history, trust,
            execution.event, execution.attempt, before)
        count = len(p.event_history.get_events())
        assert p.dispatch_with_evidence(execution.event) == evidence
        assert len(p.event_history.get_events()) == count
        assert historical._trusted_live_resolution_origin() is None


@pytest.mark.parametrize('defect', ['descriptor', 'event', 'result', 'owner', 'timeline',
                                  'generation', 'session', 'tick'])
def test_npc_failed_source_substitution_rejected_before_publication(defect):
    rt, _, _, prepare = npc()
    p = rt.event_processor
    with rt.write_fence.operation():
        execution = prepare()
        event = execution.event
        if defect == 'descriptor':
            event.metadata['confirmed_attempt_failure']['method'] = 'different'
        elif defect == 'event':
            event.id = 'another-event'
        elif defect == 'result':
            execution.resolution._metadata['extra'] = True
        elif defect == 'owner':
            event.metadata['confirmed_attempt_failure']['owner_id'] = 'another-actor'
        elif defect == 'timeline':
            p.event_history.timeline_id = 'another-timeline'
        elif defect == 'generation':
            rt.write_fence.freeze_and_advance()
            rt.write_fence.unfreeze()
        elif defect == 'session':
            rt.write_fence.session_id = 'another-session'
        else:
            rt.context.clock.advance(1)
        before = world_snapshot(p.world_state)
        history = p.event_history.get_events()
        with pytest.raises((PermissionError, ValueError)):
            p.dispatch_with_evidence(event)
        assert world_snapshot(p.world_state) == before
        assert p.event_history.get_events() == history


def test_player_operate_failure_preserves_all_original_history_guarantees():
    rt, trust, engine, service, request = player()
    p = rt.event_processor
    with rt.write_fence.operation():
        before = world_snapshot(p.world_state)
        outcome = service.submit(request)
        assert outcome.status == 'failed'
        event = p.event_history.get_events()[-1]
        assert engine.attempt.action_type == 'operate'
        assert_history_contract(p.world_state, p.event_history, trust,
                                event, engine.attempt, before)
        count = len(p.event_history.get_events())
        assert service.submit(request) == outcome
        assert len(p.event_history.get_events()) == count


def test_failure_descriptor_is_consistency_not_live_authority():
    rt, trust, _, prepare = npc()
    p = rt.event_processor
    with rt.write_fence.operation():
        execution = prepare()
        p.dispatch_with_evidence(execution.event)
        records = p.event_history.export_persisted_records()
        restored, _, _ = verify_and_restore_event_records(records,
            codec=PersistedValueCodec(), trust=trust,
            expected_timeline_id=p.event_history.timeline_id)
        event = next(e for e in restored if e.id == execution.event.id)
        assert verify_confirmed_failure_event(event, attempt=execution.attempt)
        assert event._trusted_live_resolution_origin() is None
        assert getattr(event, '_action_execution_receipt', None) is None
        changed = deepcopy(event)
        changed.metadata['confirmed_attempt_failure']['attempt_id'] = 'different'
        assert not verify_confirmed_failure_event(changed)
        bad_record = replace(records[-1], event_payload=PersistedValueCodec().dumps(changed))
        with pytest.raises((PermissionError, ValueError)):
            verify_and_restore_event_records((*records[:-1], bad_record),
                codec=PersistedValueCodec(), trust=trust,
                expected_timeline_id=p.event_history.timeline_id)


@pytest.mark.parametrize('source', ['npc', 'player'])
def test_cold_checkpoint_reconstruction_does_not_restore_pending_authority(source):
    from cognitive_world.event.processor import EventProcessor
    if source == 'npc':
        rt, trust, _, prepare = npc()
    else:
        rt, trust, _, service, request = player()
    p = rt.event_processor
    checkpoint = p.world_state.export_persisted_snapshot(event_history=p.event_history,
        simulation_tick=rt.context.clock.current_time,
        timeline_id=p.event_history.timeline_id, trust=trust)
    with rt.write_fence.operation():
        if source == 'npc':
            pending = prepare().event
        else:
            # Observe the actual handoff without manufacturing source objects.
            dispatch = p.dispatch_with_evidence
            captured = []
            def capture(event):
                captured.append(event)
                raise RuntimeError('stop before application')
            p.dispatch_with_evidence = capture
            try:
                with pytest.raises(RuntimeError, match='before application'):
                    service.submit(request)
            finally:
                p.dispatch_with_evidence = dispatch
            pending, = captured
        world, history, _ = WorldState.restore_persisted_snapshot(checkpoint, trust=trust)
        restored = EventProcessor(world_state=world, event_history=history, persistence_trust=trust)
        before = world_snapshot(world)
        with pytest.raises(PermissionError):
            restored.dispatch_with_evidence(pending)
        assert world_snapshot(world) == before
        assert history.get_event(pending.id) is None


@pytest.mark.parametrize('source', ['npc', 'player'])
@pytest.mark.parametrize('collection', ['facts', 'entities', 'relationships'])
def test_failed_action_handler_cannot_add_unrelated_world_writes(source, collection):
    from cognitive_world.core.entity import Entity
    from cognitive_world.core.physical import PhysicalRelation
    from cognitive_world.core.update import WorldUpdate
    from cognitive_world.event.environment import ResolutionEffectsHandler
    if source == 'npc':
        rt, _, _, prepare = npc()
    else:
        rt, _, _, service, request = player()
    p = rt.event_processor
    owner = next(iter(p.world_state.entities))

    class ExtraWrite(ResolutionEffectsHandler):
        def handle_with_world_state(self, event, world):
            super().handle_with_world_state(event, world)
            payload = ({'unexpected-failure-fact': True} if collection == 'facts' else
                {'unexpected-failure-entity': Entity('unexpected-failure-entity', 'object')}
                if collection == 'entities' else
                {(owner, 'failure-fixture-item'): PhysicalRelation(
                    1, owner, 'failure-fixture-item', ('controls',))})
            return WorldUpdate(collection, 'update', payload)

    handler = ExtraWrite()
    handler.processor = p
    p.register_handler('resolution', handler)
    with rt.write_fence.operation():
        before = world_snapshot(p.world_state)
        history = p.event_history.get_events()
        rejected = False
        try:
            if source == 'npc':
                p.dispatch_with_evidence(prepare().event)
            else:
                service.submit(request)
        except PermissionError:
            rejected = True
        assert {
            'rejected': rejected,
            'world_unchanged': world_snapshot(p.world_state) == before,
            'history_unchanged': p.event_history.get_events() == history,
        } == {'rejected': True, 'world_unchanged': True, 'history_unchanged': True}
