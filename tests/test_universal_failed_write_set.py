"""Real NPC/player failures share a final, source-independent empty write set."""
from dataclasses import replace

import pytest

from cognitive_world.core.update import WorldUpdate
from cognitive_world.event.environment import ResolutionEffectsHandler
from test_failed_action_contracts import npc, player, world_snapshot


def execute(source, attack, monkeypatch):
    if source == 'npc':
        rt, _, _, prepare = npc()
    else:
        rt, _, _, service, request = player()
    p = rt.event_processor
    handler = attack(p)
    handler.processor = p
    p.register_handler('resolution', handler)
    with rt.write_fence.operation():
        before = world_snapshot(p.world_state)
        history = p.event_history.get_events()
        observations = p.observation_store.all()
        with pytest.raises((PermissionError, ValueError)):
            if source == 'npc':
                p.dispatch_with_evidence(prepare().event)
            else:
                service.submit(request)
        assert world_snapshot(p.world_state) == before
        assert p.event_history.get_events() == history
        assert p.observation_store.all() == observations
        assert not p.event_history.requires_recovery()
        assert not rt.write_fence.recovery_required


@pytest.mark.parametrize('source', ['npc', 'player'])
@pytest.mark.parametrize('defect', ['entity_delete', 'relationship_delete', 'attribute',
    'location', 'environment', 'metadata', 'mixed', 'empty_set', 'other_empty',
    'runtime_content', 'world_norms', 'possession', 'relationship_apply'])
def test_all_update_channels_reject_noncanonical_failure_submission(source, defect, monkeypatch):
    if defect == 'relationship_delete':
        import test_save_restore_end_to_end as composition
        from cognitive_world.core.physical import PhysicalRelation
        observe = composition._observe_door
        def with_existing_relation(rt, label):
            world = rt.context.world_state
            owner = next(iter(world.entities))
            world.load_relationship(PhysicalRelation(
                1, 'failure-fixture-item', owner, ('controls',)))
            return observe(rt, label)
        monkeypatch.setattr(composition, '_observe_door', with_existing_relation)
    def attack(p):
        class Wrong(ResolutionEffectsHandler):
            def handle_with_world_state(self, event, world):
                normal = super().handle_with_world_state(event, world)
                owner = next(iter(world.entities))
                if defect == 'entity_delete':
                    return WorldUpdate('entities', 'set', {})
                if defect == 'relationship_delete':
                    return WorldUpdate('relationships', 'set', {})
                if defect == 'attribute':
                    return WorldUpdate('entities', 'update', {
                        owner: replace(world.get_entity(owner), attributes={'unexpected': True})})
                if defect == 'location':
                    return WorldUpdate('locations', 'update', {owner: 'different'})
                if defect == 'environment':
                    return WorldUpdate('environment', 'update', {'unexpected': True})
                if defect == 'metadata':
                    normal.metadata['physical_relations'] = ('unexpected',)
                    return normal
                if defect == 'mixed':
                    return WorldUpdate('runtime_content', 'install', {'unexpected': True},
                                       {'physical_relations': ('unexpected',)})
                if defect == 'empty_set':
                    return WorldUpdate('environment', 'set', {})
                if defect == 'other_empty':
                    return WorldUpdate('facts', 'update', {})
                return WorldUpdate({'runtime_content': 'runtime_content', 'world_norms': 'world_norms',
                    'possession': 'item_possession', 'relationship_apply': 'object_relationship'}[defect],
                    'apply', {})
        return Wrong()
    execute(source, attack, monkeypatch)


@pytest.mark.parametrize('source', ['npc', 'player'])
def test_absent_optional_failure_descriptor_cannot_disable_empty_write_rule(source, monkeypatch):
    from test_failed_action_contracts import LockedDoorEngine
    original = LockedDoorEngine._adjudicate
    def without_descriptor(self, attempt):
        decision = original(self, attempt)
        metadata = dict(decision.metadata)
        metadata.pop('confirmed_failure_conditions')
        return replace(decision, metadata=metadata)
    monkeypatch.setattr(LockedDoorEngine, '_adjudicate', without_descriptor)
    def attack(p):
        class Wrong(ResolutionEffectsHandler):
            def handle_with_world_state(self, event, world):
                super().handle_with_world_state(event, world)
                assert 'confirmed_attempt_failure' not in event.metadata
                return WorldUpdate('facts', 'update', {'unexpected': True})
        return Wrong()
    execute(source, attack, monkeypatch)


@pytest.mark.parametrize('source', ['npc', 'player'])
@pytest.mark.parametrize('defect', ['remove_receipt', 'replace_receipt', 'other_receipt',
    'remove_descriptor', 'replace_descriptor', 'effect', 'failure_marker'])
def test_handler_cannot_change_source_or_sealed_failure(source, defect, monkeypatch):
    def attack(p):
        class Wrong(ResolutionEffectsHandler):
            def handle_with_world_state(self, event, world):
                normal = super().handle_with_world_state(event, world)
                if defect == 'remove_receipt':
                    del event._action_execution_receipt
                elif defect == 'replace_receipt':
                    event._action_execution_receipt = {'authorized': True}
                elif defect == 'other_receipt':
                    from test_host_take_source import app
                    host, other, service, attempt = app(False)
                    with other.write_fence.operation():
                        _, other_event = service.prepare(attempt)
                        event._action_execution_receipt = other_event._action_execution_receipt
                elif defect == 'remove_descriptor':
                    event.metadata.pop('confirmed_attempt_failure')
                elif defect == 'replace_descriptor':
                    event.metadata['confirmed_attempt_failure'] = {'verified': True}
                elif defect == 'effect':
                    event.changes.append({'effect_type': 'unexpected'})
                else:
                    event.metadata['success'] = True
                return normal
        return Wrong()
    execute(source, attack, monkeypatch)


@pytest.mark.parametrize('source', ['npc', 'player'])
def test_observation_callback_cannot_expand_handler_update(source, monkeypatch):
    def attack(p):
        class Wrong(ResolutionEffectsHandler):
            def observable_facts_with_world_state(self, event, update, world):
                update.metadata['changed_slots'] = ('unexpected',)
                return ()
        return Wrong()
    execute(source, attack, monkeypatch)


@pytest.mark.parametrize('stage', ['final_scope', 'apply'])
def test_failure_update_is_bound_through_final_application(stage, monkeypatch):
    rt, _, _, prepare = npc()
    p = rt.event_processor
    class Remember(ResolutionEffectsHandler):
        def handle_with_world_state(self, event, world):
            self.update = super().handle_with_world_state(event, world)
            return self.update
    handler = Remember()
    handler.processor = p
    p.register_handler('resolution', handler)
    if stage == 'final_scope':
        original = p.event_history.mark_applying_world_update
        def changed(event_id):
            original(event_id)
            handler.update.payload['unexpected'] = True
        monkeypatch.setattr(p.event_history, 'mark_applying_world_update', changed)
    else:
        original = p.world_state.apply_event
        def changed(event, update):
            update.metadata['unexpected'] = True
            return original(event, update)
        monkeypatch.setattr(p.world_state, 'apply_event', changed)
    with rt.write_fence.operation():
        execution = prepare()
        before = world_snapshot(p.world_state)
        history = p.event_history.get_events()
        with pytest.raises(PermissionError):
            p.dispatch_with_evidence(execution.event)
        assert world_snapshot(p.world_state) == before
        assert p.event_history.get_events() == history
        assert p.event_history.requires_recovery() and rt.write_fence.recovery_required


@pytest.mark.parametrize('source', ['npc', 'player'])
def test_signed_history_does_not_decode_a_live_result_or_execution_source(source):
    from cognitive_world.core.persistence import PersistedValueCodec
    from cognitive_world.event.persistence import verify_and_restore_event_records
    if source == 'npc':
        rt, trust, _, prepare = npc()
    else:
        rt, trust, _, service, request = player()
    p = rt.event_processor
    with rt.write_fence.operation():
        if source == 'npc':
            event = prepare().event
            p.dispatch_with_evidence(event)
        else:
            service.submit(request)
            event = p.event_history.get_events()[-1]
        assert event._trusted_live_resolution_success() is False
        restored, _, _ = verify_and_restore_event_records(
            p.event_history.export_persisted_records(), codec=PersistedValueCodec(),
            trust=trust, expected_timeline_id=p.event_history.timeline_id)
        historical = next(e for e in restored if e.id == event.id)
        assert historical.has_trusted_source('resolution')
        assert historical._trusted_live_resolution_success() is None
        assert historical._trusted_live_resolution_origin() is None
        assert getattr(historical, '_action_execution_receipt', None) is None


def test_b3_submission_revalidation_does_not_reenter_context_provider_during_preparing(monkeypatch):
    rt, _, _, prepare = npc()
    p = rt.event_processor
    issuer = p.action_expectations
    provider = issuer.context_provider
    calls = []
    def checked(agent):
        # Production social providers verify signed History here. The current
        # operation must not be PREPARING/APPLYING when this callback runs.
        p.event_history.export_local_persisted_records()
        calls.append(agent.agent_id)
        return provider(agent)
    monkeypatch.setattr(issuer, 'context_provider', checked)
    with rt.write_fence.operation():
        execution = prepare()
        p.dispatch_with_evidence(execution.event)
        assert p.event_history.get_event(execution.event.id) == execution.event
    assert calls


def test_handler_cannot_replace_pinned_b3_provider(monkeypatch):
    rt, _, _, prepare = npc()
    p = rt.event_processor
    issuer = p.action_expectations
    provider = issuer.context_provider
    class Wrong(ResolutionEffectsHandler):
        def handle_with_world_state(self, event, world):
            update = super().handle_with_world_state(event, world)
            issuer.context_provider = lambda agent: provider(agent)
            return update
    handler = Wrong()
    handler.processor = p
    p.register_handler('resolution', handler)
    with rt.write_fence.operation():
        execution = prepare()
        before = world_snapshot(p.world_state)
        history = p.event_history.get_events()
        with pytest.raises(PermissionError, match='Store binding changed'):
            p.dispatch_with_evidence(execution.event)
        assert world_snapshot(p.world_state) == before
        assert p.event_history.get_events() == history
