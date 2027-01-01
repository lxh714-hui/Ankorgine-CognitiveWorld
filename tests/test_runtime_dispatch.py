from cognitive_world.core.event import Event
from cognitive_world.core.world_state import WorldState
from cognitive_world.event.history import EventHistory
from cognitive_world.runtime import (
    EventScheduler,
    RuntimeContext,
    ScheduledEvent,
    SimulationClock,
    SimulationRuntime,
)


class RecordingProcessor:
    def __init__(self):
        self.dispatched = []

    def dispatch(self, scheduled_event):
        self.dispatched.append(scheduled_event)
        return scheduled_event.event.id


def make_scheduled(event_id, execute_time):
    return ScheduledEvent(
        execute_time=execute_time,
        event=Event(id=event_id, type="generic", timestamp=f"t{execute_time}"),
    )


def make_runtime(event_processor=None):
    clock = SimulationClock()
    world_state = WorldState()
    event_history = EventHistory()
    scheduler = EventScheduler()
    context = RuntimeContext(clock, world_state, event_history)
    runtime = SimulationRuntime(context, scheduler, event_processor)
    return runtime, clock, world_state, event_history, scheduler


def test_runtime_without_processor_returns_due_events():
    runtime, clock, _, _, scheduler = make_runtime()
    due = make_scheduled("event_due", 1)
    scheduler.schedule(due)

    assert runtime.step() == (due,)
    assert clock.current_time == 1


def test_runtime_passes_due_events_to_injected_processor():
    processor = RecordingProcessor()
    runtime, _, _, _, scheduler = make_runtime(processor)
    due = make_scheduled("event_due", 1)
    scheduler.schedule(due)

    assert runtime.step() == ("event_due",)
    assert processor.dispatched == [due]


def test_runtime_does_not_pass_not_yet_due_events_to_processor():
    processor = RecordingProcessor()
    runtime, _, _, _, scheduler = make_runtime(processor)
    future = make_scheduled("event_future", 2)
    scheduler.schedule(future)

    assert runtime.step() == ()
    assert processor.dispatched == []


def test_dispatch_does_not_modify_world_state_or_event_history():
    processor = RecordingProcessor()
    runtime, _, world_state, event_history, scheduler = make_runtime(processor)
    recorded = Event(id="event_recorded", type="recorded", timestamp="t0")
    event_history.append(recorded)
    scheduler.schedule(make_scheduled("event_due", 1))
    before_entities = world_state.entities
    before_facts = world_state.facts
    before_events = event_history.get_events()

    runtime.step()

    assert world_state.entities == before_entities
    assert world_state.facts == before_facts
    assert event_history.get_events() == before_events
from concurrent.futures import ThreadPoolExecutor
from threading import Event as ThreadEvent

import pytest



def test_invalid_budget_retires_extracted_batch_without_dispatch():
    processor = RecordingProcessor()
    runtime, _, _, _, scheduler = make_runtime(processor)
    runtime.maximum_events_this_step = -1
    due = make_scheduled("due", 1)
    scheduler.schedule(due)
    with pytest.raises(ValueError, match="per-step budgets") as caught:
        runtime.step()
    batch, = scheduler.responsibility_evidence().batches
    item, = batch.items
    assert batch.failure.error is caught.value and batch.retired
    assert batch.invocation.generation == runtime.write_fence.restore_generation
    assert item.admission.scheduled is due
    assert item.disposition == "UNPROCESSED" and not item.effects
    assert not processor.dispatched
    assert scheduler.get_due_events(2) == ()


def test_no_processor_handoff_retains_exact_wrapper_and_event():
    runtime, _, _, _, scheduler = make_runtime()
    due = make_scheduled("due", 1)
    scheduler.schedule(due)
    assert runtime.step()[0] is due
    batch, = scheduler.responsibility_evidence().batches
    item, = batch.items
    assert batch.retired and item.admission.scheduled is due
    assert item.handoff == "NO_PROCESSOR" and item.downstream_event is due.event
    assert not item.effects and item.canonical_commitment == item.delivery == "UNKNOWN"


def test_dispatch_observation_is_reentrant_and_does_not_hold_scheduler_lock():
    entered = ThreadEvent()
    resume = ThreadEvent()
    processor = RecordingProcessor()
    runtime, _, _, _, scheduler = make_runtime(processor)
    due = make_scheduled("due", 1)
    next_due = make_scheduled("later", 2)
    scheduler.schedule(due)
    reentered = []

    def dispatch(item):
        reentered.append(scheduler.responsibility_evidence())
        entered.set()
        assert resume.wait(5)
        return RecordingProcessor.dispatch(processor, item)

    processor.dispatch = dispatch
    with ThreadPoolExecutor(max_workers=2) as executor:
        stepping = executor.submit(runtime.step)
        try:
            assert entered.wait(5)
            concurrent = executor.submit(scheduler.responsibility_evidence).result(timeout=5)
            executor.submit(scheduler.schedule, next_due).result(timeout=5)
            batch, = concurrent.batches
            assert not batch.retired
            assert batch.items[0].effects[0].outcome == "ENTERED"
            assert reentered == [concurrent]
        finally:
            resume.set()
        assert stepping.result(timeout=5) == ("due",)
    after = scheduler.responsibility_evidence()
    assert after.batches[0].items[0].effects[0].outcome == "RETURNED"
    assert after.batches[0].retired
    assert after.queued[0].scheduled is next_due
    assert processor.dispatched == [due]


def test_dispatch_exception_survives_secondary_outcome_and_retirement_failures(monkeypatch):
    from cognitive_world.runtime.scheduler import _Batch

    processor = RecordingProcessor()
    runtime, _, _, _, scheduler = make_runtime(processor)
    first = make_scheduled("first", 1)
    remainder = make_scheduled("remainder", 1)
    scheduler.schedule(first)
    scheduler.schedule(remainder)
    primary = KeyboardInterrupt("interrupt dispatch")
    secondary = ValueError("outcome recorder")
    retirement = ValueError("retirement recorder")

    def dispatch(item):
        processor.dispatched.append(item)
        raise primary

    def fail_outcome(*args):
        raise secondary

    def fail_retirement(*args):
        raise retirement

    processor.dispatch = dispatch
    monkeypatch.setattr(_Batch, "_publish_outcome", fail_outcome)
    monkeypatch.setattr(_Batch, "_publish_retirement", fail_retirement)
    with pytest.raises(KeyboardInterrupt) as caught:
        runtime.step()
    batch, = scheduler.responsibility_evidence().batches
    first_evidence, remaining_evidence = batch.items
    assert caught.value is batch.failure.error is primary
    assert first_evidence.effects[0].failure.error is primary
    first_traceback = first_evidence.effects[0].failure.traceback
    assert first_traceback.tb_next is not None
    assert first_traceback.tb_frame.f_code.co_name == "effect"
    assert [failure.error for failure in batch.secondary_failures] == [secondary, retirement]
    assert all(failure.traceback is not None for failure in batch.secondary_failures)
    assert remaining_evidence.disposition == "UNPROCESSED" and not remaining_evidence.effects
    assert batch.retired and processor.dispatched == [first]
    assert scheduler.get_due_events(2) == ()


def test_dispatch_interrupt_survives_secondary_evidence_interrupt(monkeypatch):
    processor = RecordingProcessor()
    runtime, _, _, history, scheduler = make_runtime(processor)
    first = make_scheduled("first", 1)
    remainder = make_scheduled("remainder", 1)
    scheduler.schedule(first)
    scheduler.schedule(remainder)
    primary = KeyboardInterrupt("dispatch")
    secondary = KeyboardInterrupt("evidence")
    original_traceback = None

    def dispatch(item):
        nonlocal original_traceback
        processor.dispatched.append(item)
        try:
            raise primary
        except KeyboardInterrupt as error:
            original_traceback = error.__traceback__
            raise

    def read_event(event_id):
        assert event_id == first.event.id
        raise secondary

    monkeypatch.setattr(processor, "dispatch", dispatch)
    monkeypatch.setattr(history, "get_event", read_event)
    with pytest.raises(KeyboardInterrupt) as caught:
        runtime.step()

    batch, = scheduler.responsibility_evidence().batches
    item, untouched = batch.items
    assert caught.value is batch.failure.error is primary
    effect, = item.effects
    assert effect.outcome == "RAISED_UNKNOWN"
    assert effect.failure.error is primary
    assert original_traceback is not None
    first_capture = effect.failure.traceback
    assert first_capture.tb_frame.f_code.co_name == "effect"
    for traceback in (first_capture, batch.failure.traceback, caught.value.__traceback__):
        while traceback is not None and traceback is not original_traceback:
            traceback = traceback.tb_next
        assert traceback is original_traceback
    failure, = batch.secondary_failures
    assert failure.error is secondary and failure.traceback is secondary.__traceback__
    assert item.canonical_commitment == item.delivery == "UNKNOWN"
    assert untouched.admission.scheduled is remainder
    assert untouched.disposition == "UNPROCESSED" and not untouched.effects
    assert batch.retired and processor.dispatched == [first]


def test_independent_evidence_interrupt_after_successful_dispatch_propagates(monkeypatch):
    processor = RecordingProcessor()
    runtime, _, _, history, scheduler = make_runtime(processor)
    item = make_scheduled("first", 1)
    scheduler.schedule(item)
    interrupt = KeyboardInterrupt("independent evidence interrupt")

    def read_event(event_id):
        raise interrupt

    monkeypatch.setattr(history, "get_event", read_event)
    with pytest.raises(KeyboardInterrupt) as caught:
        runtime.step()

    batch, = scheduler.responsibility_evidence().batches
    assert caught.value is batch.failure.error is interrupt
    assert batch.items[0].effects[0].outcome == "RETURNED"
    assert not batch.secondary_failures
    assert processor.dispatched == [item]
