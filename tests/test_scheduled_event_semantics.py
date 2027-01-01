"""Scheduled opportunities exercised through the real Runtime authority path."""

from dataclasses import replace

import pytest

from cognitive_world.core.persistence import HmacPersistenceTrust, PersistedValueCodec
from cognitive_world.core.world_state import WorldState
from cognitive_world.event import (
    EventHistory, EventProcessor, RoomLightChangedHandler, SystemEventFactory,
)
from cognitive_world.event.history import EventProcessingStatus
from cognitive_world.runtime.clock import SimulationClock
from cognitive_world.runtime.context import RuntimeContext
from cognitive_world.runtime.runtime import SimulationRuntime
from cognitive_world.runtime.scheduler import EventScheduler, ScheduledEvent


@pytest.fixture
def scheduled_light():
    world = WorldState()
    world.load_environment_data("room-a", {"light_on": False})
    history = EventHistory(timeline_id="scheduled-opportunity-tests")
    clock = SimulationClock()
    trust = HmacPersistenceTrust(b"scheduled-opportunity-test-key-0000")
    processor = EventProcessor(
        world_state=world, event_history=history, simulation_clock=clock,
        persistence_trust=trust,
    )
    processor.register_handler("room_light_changed", RoomLightChangedHandler())
    scheduler = EventScheduler()
    runtime = SimulationRuntime(
        RuntimeContext(clock, world, history, scheduler=scheduler),
        event_processor=processor,
    )
    event = SystemEventFactory().create(
        event_id="scheduled-light", event_type="room_light_changed",
        timestamp="scheduled-description",
        changes=[{"room_id": "room-a", "from_light_on": False, "to_light_on": True}],
    )
    return runtime, event, trust


def assert_unprocessed(runtime, event):
    history = runtime.context.event_history
    assert history.get_event(event.id) is None
    assert history.get_events() == ()
    assert history.get_processing_evidence(event.id) is None
    assert history.get_persistence_record(event.id) is None
    assert runtime.context.world_state.environment["room-a"] == {"light_on": False}


def test_enqueueing_is_not_formal_commitment(scheduled_light):
    runtime, event, _ = scheduled_light
    runtime.context.scheduler.schedule(ScheduledEvent(1, event))

    assert_unprocessed(runtime, event)
    assert runtime.context.clock.current_time == 0
    assert runtime.last_scheduled_event_results == ()


@pytest.mark.parametrize("commit_before_failure", [False, True])
def test_failed_dispatch_distinguishes_canonical_commitment_and_batch_remainder(
    scheduled_light, monkeypatch, commit_before_failure,
):
    runtime, event, _ = scheduled_light
    scheduler = runtime.context.scheduler
    first = ScheduledEvent(1, event)
    second = ScheduledEvent(1, SystemEventFactory().create(
        event_id="later-light", event_type="room_light_changed",
        timestamp="scheduled-description",
        changes=[{"room_id": "room-a", "from_light_on": True, "to_light_on": False}],
    ))
    for item in (first, second):
        scheduler.schedule(item)
    dispatch = runtime.event_processor.dispatch
    failure = ValueError("dispatch failed")
    calls = []

    def fail_first(item):
        calls.append(item)
        if item is first:
            if commit_before_failure:
                dispatch(item)
                runtime.context.event_history.mark_observations_pending(event.id)
            raise failure
        return None

    monkeypatch.setattr(runtime.event_processor, "dispatch", fail_first)
    runtime.step()

    batch, = scheduler.responsibility_evidence().batches
    a, b = batch.items
    assert a.effects[0].failure.error is failure
    assert a.effects[0].outcome == "RAISED_UNKNOWN"
    assert a.admission.scheduled is first and b.admission.scheduled is second
    if commit_before_failure:
        assert calls == [first]
        assert a.canonical_commitment == "PRESENT"
        assert a.delivery == "OBSERVATIONS_PENDING"
        assert b.disposition == "UNPROCESSED" and not b.effects
        assert runtime.context.event_history.get_events() == (event,)
    else:
        assert calls == [first, second]
        assert a.canonical_commitment == a.delivery == "UNKNOWN"
        assert b.effects[0].outcome == "RETURNED"
        assert b.canonical_commitment == "UNKNOWN"
        assert_unprocessed(runtime, event)
    assert batch.retired and scheduler.get_due_events(2) == ()


def test_freeze_after_extraction_retains_original_generation_without_requeue(scheduled_light, monkeypatch):
    runtime, event, _ = scheduled_light
    scheduler = runtime.context.scheduler
    scheduled = ScheduledEvent(1, event)
    scheduler.schedule(scheduled)
    bind = runtime._bind_processor_dependencies
    original_generation = runtime.write_fence.restore_generation

    def bind_then_freeze():
        bind()
        runtime.write_fence.freeze_and_advance()

    monkeypatch.setattr(runtime, "_bind_processor_dependencies", bind_then_freeze)
    assert runtime.step() == ()
    batch, = scheduler.responsibility_evidence().batches
    item, = batch.items
    assert batch.invocation.generation == original_generation
    assert runtime.write_fence.restore_generation != original_generation
    assert item.admission.scheduled is scheduled
    assert item.effects[0].outcome == "RAISED_UNKNOWN"
    assert isinstance(item.effects[0].failure.error, PermissionError)
    assert_unprocessed(runtime, event)
    assert scheduler.get_due_events(2) == ()


def test_equal_untrusted_event_does_not_inherit_previous_commitment(scheduled_light):
    runtime, event, _ = scheduled_light
    scheduler = runtime.context.scheduler
    scheduler.schedule(ScheduledEvent(1, event))
    runtime.step()
    similar = replace(event)
    assert similar == event and similar is not event and not similar.has_trusted_source()
    scheduler.schedule(ScheduledEvent(2, similar))

    runtime.step()

    committed, rejected = scheduler.responsibility_evidence().batches
    assert committed.items[0].canonical_commitment == "PRESENT"
    item, = rejected.items
    assert item.downstream_event is similar
    assert item.effects[0].outcome == "RAISED_UNKNOWN"
    assert item.canonical_commitment == item.delivery == "UNKNOWN"
    assert runtime.context.event_history.get_events() == (event,)


def test_future_opportunity_is_unprocessed_until_due(scheduled_light):
    runtime, event, _ = scheduled_light
    runtime.context.scheduler.schedule(ScheduledEvent(2, event))

    runtime.step()

    assert runtime.context.clock.current_time == 1
    assert runtime.last_scheduled_event_results == ()
    assert_unprocessed(runtime, event)
    # Advancing the real Runtime to the due tick demonstrates retention without
    # reading or draining the scheduler's private queue.
    runtime.step()
    assert runtime.context.event_history.get_events() == (event,)
    assert runtime.context.world_state.environment["room-a"] == {"light_on": True}


def test_zero_budget_does_not_commit_due_opportunity(scheduled_light):
    runtime, event, _ = scheduled_light
    runtime.maximum_events_this_step = 0
    runtime.context.scheduler.schedule(ScheduledEvent(1, event))

    runtime.step()

    record, = runtime.last_scheduled_event_results
    assert record.event_id == event.id
    assert record.committed is False
    assert record.failure_type == "event_budget_exhausted"
    assert runtime.context.clock.current_time == 1
    assert_unprocessed(runtime, event)
    batch, = runtime.context.scheduler.responsibility_evidence().batches
    item, = batch.items
    assert item.disposition == "EVENT_BUDGET_EXHAUSTED"
    assert batch.retired and not item.effects


def test_budget_skipped_opportunity_is_not_automatically_retried(scheduled_light):
    runtime, event, _ = scheduled_light
    runtime.maximum_events_this_step = 0
    runtime.context.scheduler.schedule(ScheduledEvent(1, event))
    runtime.step()
    skipped, = runtime.last_scheduled_event_results
    assert skipped.event_id == event.id and skipped.committed is False
    assert skipped.failure_type == "event_budget_exhausted"
    assert_unprocessed(runtime, event)

    # Restore capacity without submitting a second scheduling operation.
    runtime.maximum_events_this_step = 1
    runtime.step()

    assert runtime.context.clock.current_time == 2
    assert runtime.last_scheduled_event_results == ()
    assert_unprocessed(runtime, event)


def test_due_opportunity_commits_only_through_real_event_processor(scheduled_light):
    runtime, event, trust = scheduled_light
    runtime.maximum_events_this_step = 1
    runtime.context.scheduler.schedule(ScheduledEvent(1, event))
    assert_unprocessed(runtime, event)

    runtime.step()

    record, = runtime.last_scheduled_event_results
    assert record.event_id == event.id and record.committed is True
    assert record.failure_type is None
    history = runtime.context.event_history
    assert history.get_events() == (event,)
    assert history.get_processing_status(event.id) is EventProcessingStatus.RECORDED
    evidence = history.get_processing_evidence(event.id)
    assert evidence is not None and evidence.has_trusted_source(event)
    assert evidence.event_time_context.simulation_time == 1
    assert runtime.context.world_state.environment["room-a"] == {"light_on": True}
    assert history.get_persistence_record(event.id) is not None
    history.verify_persisted_lineage(codec=PersistedValueCodec(), trust=trust)
