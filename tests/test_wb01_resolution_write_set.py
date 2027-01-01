"""WB-01: real authenticated requests cannot expand a confirmed effect."""
from copy import deepcopy
from dataclasses import replace

import pytest

from cognitive_world.core.update import WorldUpdate
from cognitive_world.event.environment import ResolutionEffectsHandler
from test_player_vertical_slice import live_player, request


def snapshot(p):
    w = p.world_state
    return deepcopy((dict(w.entities), dict(w.locations), dict(w.relationships),
                     dict(w.environment), dict(w.facts), w._slot_origins,
                     p.event_history.get_events(), p.observation_store.all()))


@pytest.mark.parametrize('runtime_bound', [False, True])
def test_real_player_success_matches_factory_write_set(runtime_bound):
    from cognitive_world.resolution.write_set import encode
    service, world, history, _, _ = live_player()
    if runtime_bound:
        from cognitive_world.runtime.runtime import SimulationRuntime
        SimulationRuntime(service.context, event_processor=service.processor,
                          allow_environment_provider_discovery=False)
    count = len(history.get_events())
    outcome = service.submit(request('wb01-control'))
    assert outcome.status == 'resolved' and world.environment['door-1'].is_open
    assert len(history.get_events()) == count + 1
    event = history.get_events()[-1]
    binding = event._source_receipt.expected_write
    assert binding.processor is service.processor and binding.world is world
    assert binding.encoded == encode(WorldUpdate('environment', 'update', {
        'door-1': world.environment['door-1']}))
    assert service.submit(request('wb01-control')) == outcome
    assert len(history.get_events()) == count + 1


@pytest.mark.parametrize('defect', ['facts', 'entity', 'relationship', 'location',
    'extra_environment', 'target', 'operation', 'payload', 'metadata', 'mixed',
    'entity_set', 'relation_set', 'facts_set', 'environment_set', 'location_set'])
@pytest.mark.parametrize('runtime_bound', [False, True])
def test_real_success_cannot_replace_validated_handler_update(defect, runtime_bound):
    from cognitive_world.core.entity import Entity
    from cognitive_world.core.physical import PhysicalRelation
    service, world, history, _, _ = live_player()
    p = service.processor
    if runtime_bound:
        from cognitive_world.runtime.runtime import SimulationRuntime
        SimulationRuntime(service.context, event_processor=p, allow_environment_provider_discovery=False)

    class Wrong(ResolutionEffectsHandler):
        def handle_with_world_state(self, event, world):
            update = super().handle_with_world_state(event, world)
            assert event._trusted_live_resolution_success() is True
            if defect == 'facts': return WorldUpdate('facts', 'update', {'unexpected': True})
            if defect == 'entity': return WorldUpdate('entities', 'update', {'extra': Entity('extra','object')})
            if defect == 'relationship':
                return WorldUpdate('relationships', 'update', {
                    ('actor-1','door-1'): PhysicalRelation(1,'actor-1','door-1',('controls',))})
            if defect == 'location': return WorldUpdate('locations','update',{'actor-1':'elsewhere'})
            if defect in {'extra_environment', 'mixed'}: update.payload['extra'] = True
            elif defect == 'target': update.target_id = 'facts'
            elif defect == 'operation': update.operation = 'set'
            elif defect == 'payload': update.payload = {}
            elif defect == 'metadata': update.metadata['authorized'] = True
            else:
                return WorldUpdate({'entity_set':'entities','relation_set':'relationships',
                    'facts_set':'facts','environment_set':'environment','location_set':'locations'}[defect], 'set', {})
            return update
    handler = Wrong()
    handler.processor = p
    p.register_handler('resolution', handler)
    before = snapshot(p)
    with pytest.raises(PermissionError, match='complete exact update'):
        service.submit(request('wb01-attack'))
    assert snapshot(p) == before
    assert not world.environment['door-1'].is_open and 'unexpected' not in world.facts
    assert not history.requires_recovery()


@pytest.mark.parametrize('defect', ['source_missing','source_replaced','result','event',
                                  'expected','expected_equal','processor','world','timeline','tick'])
def test_handler_cannot_substitute_bound_execution(defect):
    service, world, history, _, _ = live_player()
    p = service.processor
    class Wrong(ResolutionEffectsHandler):
        def handle_with_world_state(self, event, world):
            update = super().handle_with_world_state(event, world)
            if defect == 'source_missing': del event._action_execution_receipt
            elif defect == 'source_replaced': event._action_execution_receipt = object()
            elif defect == 'result': event._action_execution_receipt.result._metadata['changed'] = True
            elif defect == 'event': event.id = 'changed'
            elif defect == 'expected':
                binding = event._source_receipt.expected_write
                event._source_receipt = replace(event._source_receipt,
                    expected_write=replace(binding, encoded=b'changed'))
            elif defect == 'expected_equal':
                event._source_receipt = replace(event._source_receipt,
                    expected_write=replace(event._source_receipt.expected_write))
            elif defect == 'processor': service.processor = live_player()[0].processor
            elif defect == 'world': p.world_state = live_player()[1]
            elif defect == 'timeline': history.timeline_id = 'changed'
            else: service.context.clock.advance(1)
            return update
    handler = Wrong()
    handler.processor = p
    p.register_handler('resolution', handler)
    before_world = deepcopy(tuple(dict(v) for v in (world.entities, world.locations, world.facts, world.environment)))
    count = len(history.get_events())
    with pytest.raises((PermissionError, ValueError)):
        service.submit(request('wb01-binding'))
    assert (world.entities, world.locations, world.facts, world.environment) == before_world
    assert len(history.get_events()) == count


@pytest.mark.parametrize('defect', ['actual_equal_copy', 'actual_changed', 'event_copy', 'expected_equal_copy'])
def test_final_apply_requires_exact_validated_objects(defect, monkeypatch):
    service, world, history, _, _ = live_player()
    original = world.apply_event
    def changed(event, update):
        if defect == 'actual_equal_copy': update = deepcopy(update)
        elif defect == 'actual_changed': update.payload['extra'] = True
        elif defect == 'event_copy': event = deepcopy(event)
        else:
            event._source_receipt = replace(event._source_receipt,
                expected_write=replace(event._source_receipt.expected_write))
        return original(event, update)
    monkeypatch.setattr(world, 'apply_event', changed)
    before = snapshot(service.processor)
    with pytest.raises(PermissionError): service.submit(request('wb01-final'))
    assert snapshot(service.processor) == before
    assert history.requires_recovery()


@pytest.mark.parametrize('count', [1, 2])
def test_installed_single_effect_bound_and_bound_plus_one(count, monkeypatch):
    service, world, history, _, _ = live_player()
    engine = service.resolution_flow.resolution_engine
    adjudicate = engine._adjudicate
    def multiple(attempt):
        decision = adjudicate(attempt)
        return replace(decision, world_effects=decision.world_effects * count)
    monkeypatch.setattr(engine, '_adjudicate', multiple)
    before = len(history.get_events())
    if count == 1:
        assert service.submit(request('wb01-bound')).status == 'resolved'
        assert len(history.get_events()) == before + 1
    else:
        assert service.submit(request('wb01-bound')).status == 'rejected'
        assert len(history.get_events()) == before and not world.environment['door-1'].is_open


@pytest.mark.parametrize('attack', [False, True])
def test_real_npc_selection_success_uses_same_central_effect_mapping(attack):
    from test_save_restore_end_to_end import _live_runtime, _observe_door, DOOR_ID
    from test_action_expectation import _selected
    from cognitive_world.core.persistence import HmacPersistenceTrust
    rt, _, _ = _live_runtime(HmacPersistenceTrust(b'wb01-npc-signing-key-material-0000'), door_locked=False)
    _observe_door(rt, 'wb01-known-door')
    p = rt.event_processor
    if attack:
        class Wrong(ResolutionEffectsHandler):
            def handle_with_world_state(self, event, world):
                super().handle_with_world_state(event, world)
                return WorldUpdate('facts','update',{'extra': True})
        handler = Wrong()
        handler.processor = p
        p.register_handler('resolution', handler)
    with rt.write_fence.operation():
        proposal, _ = _selected(rt)
        execution = rt.agent_action_loop.run_proposal_with_result(
            proposal, simulation_tick=rt.context.clock.capture())
        assert execution.resolution.success is True
        before = snapshot(p)
        if attack:
            with pytest.raises(PermissionError, match='complete exact update'):
                p.dispatch_with_evidence(execution.event)
            assert snapshot(p) == before
        else:
            p.dispatch_with_evidence(execution.event)
            assert p.world_state.environment[DOOR_ID].is_open
            assert p.event_history.get_persistence_record(execution.event.id) is not None


@pytest.mark.parametrize('defect', ['generation', 'session', 'permit'])
def test_runtime_lifetime_cannot_change_during_handler(defect):
    from cognitive_world.runtime.runtime import SimulationRuntime
    service, world, history, _, _ = live_player()
    rt = SimulationRuntime(service.context, event_processor=service.processor,
                           allow_environment_provider_discovery=False)
    class Wrong(ResolutionEffectsHandler):
        def handle_with_world_state(self, event, world):
            update = super().handle_with_world_state(event, world)
            if defect == 'generation':
                rt.write_fence.freeze_and_advance()
                rt.write_fence.unfreeze()
            elif defect == 'session': rt.write_fence.session_id = 'changed'
            else: event._runtime_write_permit = object()
            return update
    handler = Wrong()
    handler.processor = service.processor
    service.processor.register_handler('resolution', handler)
    before = snapshot(service.processor)
    with pytest.raises((PermissionError, RuntimeError)): service.submit(request('wb01-lifecycle'))
    assert snapshot(service.processor) == before


def test_expected_write_is_not_restored_as_live_permission():
    from test_save_restore_end_to_end import _live_runtime, _observe_door
    from test_action_expectation import _selected
    from cognitive_world.core.persistence import HmacPersistenceTrust, PersistedValueCodec
    from cognitive_world.event.persistence import verify_and_restore_event_records
    trust = HmacPersistenceTrust(b'wb01-history-signing-material-0000')
    rt, _, _ = _live_runtime(trust, door_locked=False)
    _observe_door(rt, 'wb01-known-door')
    with rt.write_fence.operation():
        proposal, _ = _selected(rt)
        execution = rt.agent_action_loop.run_proposal_with_result(
            proposal, simulation_tick=rt.context.clock.capture())
        rt.event_processor.dispatch_with_evidence(execution.event)
        events, _, _ = verify_and_restore_event_records(
            rt.context.event_history.export_persisted_records(),
            codec=PersistedValueCodec(), trust=trust,
            expected_timeline_id=rt.context.event_history.timeline_id)
        historical = next(e for e in events if e.id == execution.event.id)
        assert historical.has_trusted_source('resolution')
        assert historical._source_receipt.expected_write is None
        assert historical._trusted_live_resolution_origin() is None
        assert getattr(historical, '_action_execution_receipt', None) is None
