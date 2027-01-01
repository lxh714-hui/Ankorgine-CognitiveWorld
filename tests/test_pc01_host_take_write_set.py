"""PC-01: installed HostTake source constrains successful and failed writes."""
from copy import deepcopy
from dataclasses import replace

import pytest

from cognitive_world.core.entity import Entity
from cognitive_world.core.update import WorldUpdate
from cognitive_world.event.environment import ResolutionEffectsHandler
from test_host_take_source import app


def snapshot(p):
    w = p.world_state
    return deepcopy((dict(w.entities), dict(w.locations), dict(w.relationships),
                     dict(w.facts), dict(w.environment), w._slot_origins,
                     p.event_history.get_events(), p.observation_store.all()))


def wrong_update(p, h, update, defect):
    w = p.world_state
    if defect == 'facts':
        return WorldUpdate('facts', 'update', {'pc01': 'unapproved'})
    if defect == 'entity':
        return WorldUpdate('entities', 'update', {'pc01': Entity('pc01', 'object')})
    if defect == 'relationship':
        return WorldUpdate('relationships', 'set', {})
    if defect == 'location':
        return WorldUpdate('locations', 'update', {h.panel: h.owner})
    if defect == 'ownership':
        return WorldUpdate('entities', 'update', {
            h.panel: replace(w.get_entity(h.panel), owner_id=h.owner)})
    if defect == 'target':
        update.target_id = 'facts'
    elif defect == 'mixed':
        return WorldUpdate('runtime_content', 'install', {'pc01': Entity('pc01', 'object')},
                           {'physical_relations': (), 'locations': {h.panel: h.owner}})
    else:
        update.metadata['authorized'] = True
    return update


@pytest.mark.parametrize('eligible', [False, True], ids=['failure', 'success'])
@pytest.mark.parametrize('defect', ['facts', 'entity', 'relationship', 'location',
                                  'ownership', 'metadata', 'mixed', 'target'])
def test_handler_cannot_expand_host_take_write_set(eligible, defect):
    h, p, service, attempt = app(eligible)

    class Wrong(ResolutionEffectsHandler):
        def handle_with_world_state(self, event, world):
            normal = super().handle_with_world_state(event, world)
            return wrong_update(p, h, normal, defect)

    handler = Wrong()
    handler.processor = p
    p.register_handler('resolution', handler)
    with p.write_fence.operation():
        result, event = service.prepare(attempt)
        assert result.confirmed and result.success is eligible
        before = snapshot(p)
        with pytest.raises(PermissionError, match='complete exact update'):
            p.dispatch_with_evidence(event)
        assert snapshot(p) == before
        assert p.event_history.get_event(event.id) is None
        assert p.event_history.get_persistence_record(event.id) is None
        assert p.event_history.get_processing_status(event.id) is None
        assert not p.event_history.requires_recovery()
        assert not p.write_fence.recovery_required
        with pytest.raises(PermissionError):
            service.prepare(attempt)


def test_failed_take_empty_write_is_signed_and_idempotent():
    h, p, service, attempt = app(False)
    with p.write_fence.operation():
        result, event = service.prepare(attempt)
        before = snapshot(p)
        evidence = p.dispatch_with_evidence(event)
        after = snapshot(p)
        assert result.confirmed and result.success is False and not result.world_effects
        assert after[:6] == before[:6]
        assert p.event_history.get_event(event.id) == event
        assert p.event_history.get_persistence_record(event.id) is not None
        assert p.dispatch_with_evidence(event) == evidence
        assert snapshot(p) == after


@pytest.mark.parametrize('eligible', [False, True])
@pytest.mark.parametrize('after_calculation', [False, True])
def test_handler_failure_is_pre_application(eligible, after_calculation):
    h, p, service, attempt = app(eligible)

    class Broken(ResolutionEffectsHandler):
        def handle_with_world_state(self, event, world):
            if after_calculation:
                super().handle_with_world_state(event, world)
            raise RuntimeError('handler failed before application')

    handler = Broken()
    handler.processor = p
    p.register_handler('resolution', handler)
    with p.write_fence.operation():
        _, event = service.prepare(attempt)
        before = snapshot(p)
        with pytest.raises(RuntimeError, match='before application'):
            p.dispatch_with_evidence(event)
        assert snapshot(p) == before
        assert p.event_history.get_processing_status(event.id) is None
        assert not p.write_fence.recovery_required


@pytest.mark.parametrize('eligible', [False, True])
def test_final_apply_rejects_update_mutated_after_validation(eligible, monkeypatch):
    h, p, service, attempt = app(eligible)
    original = p.world_state.apply_event

    def changed(event, update):
        update.metadata['unapproved'] = True
        return original(event, update)

    monkeypatch.setattr(p.world_state, 'apply_event', changed)
    with p.write_fence.operation():
        _, event = service.prepare(attempt)
        before = snapshot(p)
        with pytest.raises(PermissionError):
            p.dispatch_with_evidence(event)
        assert snapshot(p) == before
        assert p.event_history.get_event(event.id) is None
        assert p.event_history.requires_recovery() and p.write_fence.recovery_required


@pytest.mark.parametrize('eligible', [False, True])
def test_final_scope_rechecks_submission_after_preparing(eligible, monkeypatch):
    h, p, service, attempt = app(eligible)
    original = p.event_history.mark_applying_world_update

    class Remember(ResolutionEffectsHandler):
        def handle_with_world_state(self, event, world):
            self.update = super().handle_with_world_state(event, world)
            return self.update

    handler = Remember()
    handler.processor = p
    p.register_handler('resolution', handler)

    def changed(event_id):
        original(event_id)
        handler.update.metadata['unapproved'] = True

    monkeypatch.setattr(p.event_history, 'mark_applying_world_update', changed)
    with p.write_fence.operation():
        _, event = service.prepare(attempt)
        before = snapshot(p)
        with pytest.raises(PermissionError, match='complete exact update'):
            p.dispatch_with_evidence(event)
        assert snapshot(p) == before
        assert p.event_history.requires_recovery() and p.write_fence.recovery_required


@pytest.mark.parametrize('eligible', [False, True])
@pytest.mark.parametrize('defect', ['missing', 'constructed', 'replaced', 'resolution',
                                  'boolean', 'relationship', 'foreign_runtime',
                                  'timeline', 'tick', 'generation', 'old_permit'])
def test_receipts_cannot_substitute_host_take_execution(eligible, defect):
    from cognitive_world.runtime.host_take import _TakeReceipt
    h, p, service, attempt = app(eligible)
    with p.write_fence.operation():
        result, event = service.prepare(attempt)
        receipt = event._action_execution_receipt
        if defect == 'missing':
            del event._action_execution_receipt
        elif defect == 'constructed':
            event._action_execution_receipt = _TakeReceipt(service, object(), result, event._source_snapshot())
        elif defect == 'replaced':
            from cognitive_world.decision.attempt import Attempt
            other = Attempt('other', h.owner, 'other', 'take', attempt.target_refs, attempt.parameters)
            _, second = service.prepare(other)
            event._action_execution_receipt = second._action_execution_receipt
        elif defect == 'resolution':
            event._action_execution_receipt = replace(receipt, result=deepcopy(result))
        elif defect == 'boolean':
            from test_host_physical_source import Host, attempt as boolean_attempt
            host = Host()
            with host.runtime.write_fence.operation():
                _, other = host.physical_source.prepare(boolean_attempt(host))
                event._action_execution_receipt = other._action_execution_receipt
        elif defect == 'relationship':
            from test_governed_relationship import setup, request
            _, other, _, authority = setup()
            with other.write_fence.operation():
                event._action_execution_receipt = authority.authorize(request('release', parent='b'))
        elif defect == 'foreign_runtime':
            _, foreign, _, _ = app(eligible)
            before = snapshot(foreign)
            with foreign.write_fence.operation(), pytest.raises(PermissionError):
                foreign.dispatch_with_evidence(event)
            assert snapshot(foreign) == before
            return
        elif defect == 'timeline':
            p.event_history.timeline_id = 'foreign-timeline'
        elif defect == 'tick':
            p.simulation_clock.advance(1)
        elif defect == 'generation':
            p.write_fence.freeze_and_advance()
            p.write_fence.unfreeze()
        if defect != 'old_permit':
            before = snapshot(p)
            with pytest.raises((PermissionError, ValueError)):
                p.dispatch_with_evidence(event)
            assert snapshot(p) == before
            assert p.event_history.get_event(event.id) is None
            return
    before = snapshot(p)
    with p.write_fence.operation(), pytest.raises(PermissionError):
        p.dispatch_with_evidence(event)
    assert snapshot(p) == before


@pytest.mark.parametrize('eligible', [False, True])
def test_uncertain_post_apply_failure_requires_recovery(eligible, monkeypatch):
    h, p, service, attempt = app(eligible)
    original = p.world_state.apply_event

    def applied_then_failed(event, update):
        original(event, update)
        raise OSError('uncertain application')

    monkeypatch.setattr(p.world_state, 'apply_event', applied_then_failed)
    with p.write_fence.operation():
        _, event = service.prepare(attempt)
        before = snapshot(p)
        with pytest.raises(OSError, match='uncertain application'):
            p.dispatch_with_evidence(event)
        assert p.world_state.get_location(h.panel) == (h.owner if eligible else before[1][h.panel])
        assert p.event_history.requires_recovery() and p.write_fence.recovery_required
        assert p.event_history.get_event(event.id) is None
        assert p.observation_store.all() == before[-1]
    with pytest.raises((RuntimeError, PermissionError)):
        with p.write_fence.operation():
            p.dispatch_with_evidence(event)


@pytest.mark.parametrize('eligible', [False, True])
@pytest.mark.parametrize('defect', ['remove', 'replace'])
def test_handler_cannot_remove_source_after_entry_validation(eligible, defect):
    h, p, service, attempt = app(eligible)

    class StripSource(ResolutionEffectsHandler):
        def handle_with_world_state(self, event, world):
            update = super().handle_with_world_state(event, world)
            if defect == 'remove':
                del event._action_execution_receipt
            else:
                event._action_execution_receipt = {'authorized': True}
            return update

    handler = StripSource()
    handler.processor = p
    p.register_handler('resolution', handler)
    with p.write_fence.operation():
        _, event = service.prepare(attempt)
        before = snapshot(p)
        with pytest.raises(PermissionError):
            p.dispatch_with_evidence(event)
        assert snapshot(p) == before
        assert p.event_history.get_processing_status(event.id) is None
        assert not p.write_fence.recovery_required
