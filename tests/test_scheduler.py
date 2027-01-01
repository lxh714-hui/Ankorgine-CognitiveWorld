from dataclasses import replace
from gc import collect
from threading import Event as ThreadEvent, Thread
from weakref import ref

import pytest

from cognitive_world.core.event import Event
from cognitive_world.runtime import AgentScheduler, EventScheduler, ScheduledEvent
from cognitive_world.runtime.scheduler import _consume_batch


def make_scheduled_event(event_id, execute_time):
    event = Event(
        id=event_id,
        type="generic",
        timestamp=f"t{execute_time}",
        changes=[{"nested": [1]}],
    )
    return ScheduledEvent(execute_time=execute_time, event=event)


def test_event_scheduler_can_be_created():
    assert isinstance(EventScheduler(), EventScheduler)


def test_scheduler_accepts_scheduled_events():
    scheduler = EventScheduler()
    scheduled = make_scheduled_event("event_001", 5)

    scheduler.schedule(scheduled)

    assert scheduler.get_due_events(5) == (scheduled,)


def test_events_not_yet_due_are_not_returned():
    scheduler = EventScheduler()
    scheduled = make_scheduled_event("event_001", 5)
    scheduler.schedule(scheduled)

    assert scheduler.get_due_events(4) == ()


def test_due_events_are_returned_and_removed_from_queue():
    scheduler = EventScheduler()
    scheduled = make_scheduled_event("event_001", 5)
    scheduler.schedule(scheduled)

    assert scheduler.get_due_events(5) == (scheduled,)
    assert scheduler.get_due_events(5) == ()


def test_multiple_due_events_are_sorted_by_execution_time():
    scheduler = EventScheduler()
    later = make_scheduled_event("event_later", 8)
    earlier = make_scheduled_event("event_earlier", 3)
    same_time = make_scheduled_event("event_same_time", 3)
    scheduler.schedule(later)
    scheduler.schedule(earlier)
    scheduler.schedule(same_time)

    assert scheduler.get_due_events(8) == (earlier, same_time, later)


def test_scheduling_does_not_modify_event_contents():
    scheduler = EventScheduler()
    scheduled = make_scheduled_event("event_001", 2)
    original_event = Event(
        id=scheduled.event.id,
        type=scheduled.event.type,
        timestamp=scheduled.event.timestamp,
        changes=[{"nested": [1]}],
    )
    scheduler.schedule(scheduled)

    due = scheduler.get_due_events(2)

    assert due[0].event == original_event
    assert scheduled.event.changes == [{"nested": [1]}]


def test_repeated_object_admissions_have_distinct_occurrences_in_extraction_order():
    scheduler = EventScheduler()
    later = make_scheduled_event("later", 2)
    repeated = make_scheduled_event("repeated", 1)
    for item in (later, repeated, repeated):
        scheduler.schedule(item)

    before = scheduler.responsibility_evidence()
    assert scheduler.get_due_events(2) == (repeated, repeated, later)
    after = scheduler.responsibility_evidence()
    batch, = after.batches
    assert batch.retired and batch.invocation is None
    assert batch.extraction == "RETURNED"
    assert tuple(item.admission.occurrence for item in batch.items) == (1, 2, 0)
    assert batch.items[0].admission.scheduled is batch.items[1].admission.scheduled is repeated
    assert all(item.admission_attribution == "TRACKED" for item in batch.items)
    assert all(item.handoff == "STANDALONE" and not item.effects for item in batch.items)
    assert before.queued == after.admissions
    assert after.queued == ()


def test_batch_preparation_failure_leaves_exact_queue_and_order(monkeypatch):
    scheduler = EventScheduler()
    original = [make_scheduled_event("one", 2), make_scheduled_event("two", 1)]
    for item in original:
        scheduler.schedule(item)
    before = scheduler.responsibility_evidence()
    failure = ValueError("cannot prepare evidence")

    def fail(*args):
        raise failure

    with monkeypatch.context() as patch:
        patch.setattr(scheduler._history, "_prepare_batch", fail)
        with pytest.raises(ValueError) as caught:
            scheduler.get_due_events(2)
    assert caught.value is failure
    assert scheduler.responsibility_evidence() == before
    assert all(left is right for left, right in zip(original, scheduler._scheduled_events, strict=True))
    assert scheduler.get_due_events(2) == (original[1], original[0])


@pytest.mark.parametrize("publish_first", [False, True])
def test_extraction_publication_failure_retains_batch_as_unknown(monkeypatch, publish_first):
    scheduler = EventScheduler()
    due = make_scheduled_event("due", 1)
    future = make_scheduled_event("future", 2)
    scheduler.schedule(due)
    scheduler.schedule(future)
    publish = scheduler._history._publish_extraction
    failure = ValueError("cannot prove extraction publication")

    def fail(batch):
        if publish_first:
            publish(batch)
        raise failure

    monkeypatch.setattr(scheduler._history, "_publish_extraction", fail)
    with pytest.raises(ValueError) as caught:
        scheduler.get_due_events(1)
    assert caught.value is failure
    evidence = scheduler.responsibility_evidence()
    batch, = evidence.batches
    assert batch.extraction == "UNKNOWN" and batch.retired
    assert batch.failure.error is failure
    assert batch.failure.traceback.tb_frame.f_code is scheduler._history.extract.__code__
    assert batch.items[0].admission.scheduled is due
    assert batch.items[0].handoff is None and not batch.items[0].effects
    assert tuple(admission.scheduled for admission in evidence.queued) == (future,)
    assert scheduler.get_due_events(1) == ()


def test_partial_queue_removal_retains_every_selected_occurrence(monkeypatch):
    failure = ValueError("interrupted queue replacement")
    first = make_scheduled_event("first", 1)
    second = make_scheduled_event("second", 1)
    scheduler = EventScheduler([first, second])
    replace_queue = scheduler._replace_queue

    def interrupt_replacement(values):
        replace_queue([second, *values])
        raise failure

    monkeypatch.setattr(scheduler, "_replace_queue", interrupt_replacement)
    with pytest.raises(ValueError) as caught:
        scheduler.get_due_events(1)

    evidence = scheduler.responsibility_evidence()
    batch, = evidence.batches
    assert caught.value is batch.failure.error is failure
    assert batch.extraction == evidence.queue_coverage == "UNKNOWN"
    assert batch.retired and all(not item.effects for item in batch.items)
    assert [item.admission for item in batch.items] == list(evidence.admissions)
    assert batch.items[0].admission.scheduled is first
    assert batch.items[1].admission.scheduled is second
    assert evidence.queued == (batch.items[1].admission,)


@pytest.mark.parametrize("empty_first", [False, True])
def test_event_extraction_replaces_caller_queue_without_mutating_it(empty_first):
    future = make_scheduled_event("future", 2)
    first = make_scheduled_event("first", 1)
    second = make_scheduled_event("second", 1)
    caller_queue = [future, first]
    scheduler = EventScheduler(caller_queue)
    assert scheduler._scheduled_events is caller_queue
    scheduler.schedule(second)
    assert caller_queue == [future, first, second]
    admissions = scheduler.responsibility_evidence().admissions

    if empty_first:
        assert scheduler.get_due_events(0) == ()
        assert scheduler._scheduled_events is not caller_queue
        assert scheduler._scheduled_events == [future, first, second]

    assert scheduler.get_due_events(1) == (first, second)
    remaining = scheduler._scheduled_events
    assert remaining is not caller_queue and remaining == [future]
    assert caller_queue == [future, first, second]
    caller_queue[:] = [first]
    assert scheduler.get_due_events(2) == (future,)
    assert scheduler._scheduled_events is not remaining
    assert remaining == [future]
    assert caller_queue == [first]
    assert scheduler.get_due_events(2) == ()

    evidence = scheduler.responsibility_evidence()
    assert evidence.admissions == admissions
    assert tuple(tuple(item.admission for item in batch.items) for batch in evidence.batches) == (
        (admissions[1], admissions[2]), (admissions[0],),
    )
    assert evidence.queue_coverage == "TRACKED"


@pytest.mark.parametrize("append_first", [False, True])
def test_failed_admission_publication_retains_exact_object_and_uncertainty(append_first):
    failure = ValueError("queue publication")

    class FailingQueue(list):
        def append(self, item):
            if append_first:
                super().append(item)
            raise failure

    scheduler = EventScheduler(FailingQueue())
    item = make_scheduled_event("event", 1)
    with pytest.raises(ValueError) as caught:
        scheduler.schedule(item)
    evidence = scheduler.responsibility_evidence()
    admission, = evidence.admissions
    assert caught.value is admission.failure.error is failure
    assert admission.scheduled is item and admission.publication == "UNKNOWN"
    assert evidence.queued == ((admission,) if append_first else ())
    assert evidence.queue_coverage == "UNKNOWN"
    assert evidence.batches == ()


@pytest.mark.parametrize("removed_index", [0, 1])
def test_event_caller_mutation_leaves_duplicate_occurrence_unknown(removed_index):
    repeated = make_scheduled_event("repeated", 1)
    caller_queue = [repeated]
    scheduler = EventScheduler(caller_queue)
    scheduler.schedule(repeated)
    original = scheduler.responsibility_evidence().admissions
    assert scheduler.responsibility_evidence().queued == original

    assert caller_queue.pop(removed_index) is repeated
    pending = scheduler.responsibility_evidence()
    assert pending.queue_coverage == "UNKNOWN"
    assert pending.queued == ()
    assert pending.admissions == original

    item, = scheduler.get_due_events(1)
    assert item is repeated
    final = scheduler.responsibility_evidence()
    batch, = final.batches
    extracted, = batch.items
    unknown = extracted.admission
    assert final.admissions == (*original, unknown)
    assert unknown.occurrence not in {admission.occurrence for admission in original}
    assert unknown.scheduled is repeated
    assert unknown.source == unknown.publication == "UNKNOWN"
    assert batch.extraction == "RETURNED"
    assert caller_queue == [repeated]


@pytest.mark.parametrize("removed_index", [0, 1])
def test_event_reinsertion_preserves_observed_ambiguity(removed_index):
    repeated = make_scheduled_event("repeated", 1)
    unrelated = make_scheduled_event("unrelated", 1)
    future = make_scheduled_event("future", 2)
    caller_queue = [repeated, repeated, unrelated, unrelated, future]
    scheduler = EventScheduler(caller_queue)
    original = scheduler.responsibility_evidence().admissions

    removed = caller_queue.pop(removed_index)
    observed = scheduler.responsibility_evidence()
    assert observed.queue_coverage == "UNKNOWN"
    assert observed.queued == original[2:]
    caller_queue.insert(removed_index, removed)
    for _ in range(2):
        restored = scheduler.responsibility_evidence()
        assert restored.queue_coverage == "UNKNOWN"
        assert restored.queued == original[2:]
        assert restored.admissions == original

    assert scheduler.get_due_events(1) == (repeated, repeated, unrelated, unrelated)
    evidence = scheduler.responsibility_evidence()
    first, = evidence.batches
    a, b, c, d = [item.admission for item in first.items]
    assert evidence.admissions == (*original, a, b)
    assert a is not b and a.scheduled is b.scheduled is repeated
    assert a.source == a.publication == b.source == b.publication == "UNKNOWN"
    assert c is original[2] and d is original[3]
    assert scheduler.get_due_events(2) == (future,)
    retained, later = scheduler.responsibility_evidence().batches
    assert retained == first
    assert later.items[0].admission is original[4]


@pytest.mark.parametrize("scheduler_type", [EventScheduler, AgentScheduler])
@pytest.mark.parametrize(
    "mutation",
    ["successive_removals", "separated_groups", "equal_replacement", "reorder", "crossing_anchors"],
)
def test_localized_duplicate_attribution(scheduler_type, mutation):
    is_event = scheduler_type is EventScheduler

    def make_item(name, tick=1):
        return make_scheduled_event(name, tick) if is_event else (tick, name)

    a, left, b, right, c = (make_item(name) for name in ("a", "left", "b", "right", "c"))
    future = make_item("future", 2)
    caller_queue = [a, a, left, b, b, right, c, c, future]
    scheduler = scheduler_type(caller_queue)
    original = scheduler.responsibility_evidence().admissions
    assert len({admission.occurrence for admission in original}) == len(caller_queue)

    unknown_objects = [a]
    if mutation == "successive_removals":
        removed_a = caller_queue.pop(0)
        assert scheduler.responsibility_evidence().queue_coverage == "UNKNOWN"
        removed_future = caller_queue.pop()
        assert scheduler.responsibility_evidence().queue_coverage == "UNKNOWN"
        caller_queue.insert(0, removed_a)
        caller_queue.append(removed_future)
    elif mutation == "separated_groups":
        removed_a = caller_queue.pop(0)
        removed_c = caller_queue.pop(6)
        assert scheduler.responsibility_evidence().queue_coverage == "UNKNOWN"
        caller_queue.insert(0, removed_a)
        caller_queue.insert(7, removed_c)
        unknown_objects.append(c)
    elif mutation == "equal_replacement":
        caller_queue.pop(0)
        assert scheduler.responsibility_evidence().queue_coverage == "UNKNOWN"
        replacement = make_item("a")
        assert replacement == a and replacement is not a
        caller_queue.insert(0, replacement)
        unknown_objects.append(replacement)
    elif mutation == "reorder":
        caller_queue[1], caller_queue[2] = caller_queue[2], caller_queue[1]
    else:
        caller_queue[2], caller_queue[5] = caller_queue[5], caller_queue[2]
        unknown_objects = [b]

    assert scheduler.responsibility_evidence().queue_coverage == "UNKNOWN"
    extract = scheduler.get_due_events if is_event else scheduler.get_due_agents
    expected = caller_queue[:-1]
    expected_output = tuple(expected) if is_event else tuple(item[1] for item in expected)
    assert len(expected) == 8
    assert extract(1) == expected_output
    assert extract(1) == ()
    evidence = scheduler.responsibility_evidence()
    batch, = evidence.batches
    assert evidence.admissions[:len(original)] == original
    assert batch.retired and batch.extraction == "RETURNED"
    assert all(x.admission.scheduled is y for x, y in zip(batch.items, expected, strict=True))
    for obj in (a, left, b, right, c, *unknown_objects):
        extracted = tuple(item.admission for item in batch.items if item.admission.scheduled is obj)
        if any(obj is unknown for unknown in unknown_objects):
            assert all(item.source == item.publication == "UNKNOWN" for item in extracted)
            assert all(item not in original for item in extracted)
        else:
            assert extracted == tuple(item for item in original if item.scheduled is obj)

    assert extract(2) == ((future,) if is_event else ("future",))
    if is_event:
        scheduler.schedule(make_item("new", 3))
    else:
        scheduler.schedule_agent("new", 3)
    latest = scheduler.responsibility_evidence().admissions[-1]
    assert len(extract(3)) == 1
    retained, later, newest = scheduler.responsibility_evidence().batches
    assert retained == batch
    assert later.items[0].admission is original[-1]
    assert newest.items[0].admission is latest and latest.source == "SCHEDULED"


@pytest.mark.parametrize("scheduler_type", [EventScheduler, AgentScheduler])
@pytest.mark.parametrize("removed_index", [0, 1])
@pytest.mark.parametrize("detach_at", [None, 0, 1])
def test_unobserved_duplicate_reinsertion_has_unknown_batch_attribution(
    scheduler_type, removed_index, detach_at,
):
    is_event = scheduler_type is EventScheduler

    def make_item(name, tick):
        return make_scheduled_event(name, tick) if is_event else (tick, name)

    repeated = make_item("repeated", 2)
    early = make_item("early", 1)
    first_equal = make_item("equal", 2)
    second_equal = make_item("equal", 2)
    assert first_equal == second_equal and first_equal is not second_equal
    caller_queue = [repeated, repeated, early, first_equal, second_equal]
    scheduler = scheduler_type(caller_queue)
    initial = scheduler.responsibility_evidence()
    original = initial.admissions

    # Restore the same reference sequence without any Scheduler observation.
    removed = caller_queue.pop(removed_index)
    caller_queue.insert(1 - removed_index, removed)
    assert scheduler.responsibility_evidence().queued == initial.queued

    extract = scheduler.get_due_events if is_event else scheduler.get_due_agents
    if detach_at is not None:
        early_output = (early,) if is_event else ("early",)
        assert extract(detach_at) == (early_output if detach_at == 1 else ())
        caller_queue.append(make_item("external-after-detachment", 2))

    expected = [repeated, repeated, first_equal, second_equal]
    if detach_at != 1:
        expected.insert(0, early)
    assert extract(2) == (tuple(expected) if is_event else tuple(item[1] for item in expected))
    assert extract(2) == ()

    evidence = scheduler.responsibility_evidence()
    assert evidence.admissions == original
    batch = evidence.batches[-1]
    assert batch.retired and batch.extraction == "RETURNED"
    assert all(item.admission.scheduled is obj for item, obj in zip(batch.items, expected, strict=True))
    duplicates = tuple(item for item in batch.items if item.admission.scheduled is repeated)
    assert tuple(item.admission for item in duplicates) == original[:2]
    assert [item.admission_attribution for item in duplicates] == ["UNKNOWN", "UNKNOWN"]
    unrelated = tuple(item for item in batch.items if item.admission.scheduled is not repeated)
    assert tuple(item.admission for item in unrelated) == (
        original[3:] if detach_at == 1 else original[2:]
    )
    assert all(item.admission_attribution == "TRACKED" for item in unrelated)


@pytest.mark.parametrize("scheduler_type", [EventScheduler, AgentScheduler])
def test_p49_standalone_custodian_reads_history_after_scheduler_is_gone(scheduler_type):
    is_event = scheduler_type is EventScheduler
    queued = make_scheduled_event("due", 1) if is_event else (1, "due")
    scheduler = scheduler_type([queued, queued])
    if is_event:
        assert scheduler.get_due_events(1) == (queued, queued)
    else:
        assert scheduler.get_due_agents(1) == ("due", "due")
    receipt = scheduler.retain_responsibility_history()
    original = scheduler.responsibility_evidence()
    source = ref(scheduler)
    del scheduler
    collect()

    assert source() is None
    assert receipt.coverage == "UNKNOWN"
    assert receipt.observe() == receipt.observe() == original
    batch, = receipt.observe().batches
    assert all(item.admission.scheduled is queued for item in batch.items)
    assert all(item.admission_attribution == "UNKNOWN" for item in batch.items)


@pytest.mark.parametrize("scheduler_type", [EventScheduler, AgentScheduler])
def test_p49_standalone_capture_skips_a_reentrant_partial_publication(scheduler_type):
    class ObservingQueue(list):
        def append(self, item):
            super().append(item)
            partial_receipts.append(scheduler.retain_responsibility_history())

    partial_receipts = []
    scheduler = scheduler_type(ObservingQueue())
    if scheduler_type is EventScheduler:
        scheduler.schedule(make_scheduled_event("due", 1))
    else:
        scheduler.schedule_agent("due", 1)

    partial, = partial_receipts
    assert partial.captured is None and partial.observe() is None
    assert partial.coverage == "UNKNOWN"
    stable = scheduler.retain_responsibility_history()
    admission, = stable.observe().admissions
    assert admission.publication == "RETURNED"


@pytest.mark.parametrize("mismatch", ["source", "capture", "batch"])
def test_p49_receipt_reports_conflict_without_substituting_evidence(mismatch):
    owner, other = EventScheduler(), EventScheduler()
    first, foreign = make_scheduled_event("original", 1), make_scheduled_event("foreign", 1)
    owner.schedule(first)
    other.schedule(foreign)
    owner.get_due_events(1)
    other.get_due_events(1)
    receipt = owner.retain_responsibility_history()
    foreign_receipt = other.retain_responsibility_history()
    original = replace(receipt).observe()

    if mismatch == "source":
        mismatched = replace(receipt, _source=foreign_receipt._source)
    elif mismatch == "capture":
        mismatched = replace(receipt, captured=foreign_receipt.captured)
    else:
        # Simulate an inconsistent owner-local lookup without using another
        # Scheduler: the positional batch belongs to a later extraction.
        owner.schedule(make_scheduled_event("later", 2))
        owner.get_due_events(2)
        owner._history.batches[0], owner._history.batches[1] = (
            owner._history.batches[1], owner._history.batches[0],
        )
        mismatched = receipt

    observation = mismatched.observe()
    assert observation.read_status == "CONFLICT"
    assert observation.observed_at_ns == original.observed_at_ns
    assert observation.owner_identity is original.owner_identity
    assert observation.admissions == original.admissions
    assert observation.batches == original.batches
    assert observation.batches[0].items[0].admission.scheduled is first
    if mismatch == "batch":
        owner._history.batches.reverse()
        assert receipt.observe().read_status == "CONFLICT"
    else:
        assert receipt.observe().read_status == "CURRENT"


def test_p49_contended_read_preserves_last_verified_late_result_and_timestamp():
    scheduler = EventScheduler()
    scheduler.schedule(make_scheduled_event("late", 1))
    with _consume_batch(scheduler._extract(1)) as batch:
        with batch.effect(0, "DISPATCH", batch.items[0].admission.scheduled):
            receipt = scheduler.retain_responsibility_history()
            captured = receipt.captured
            assert captured.batches[0].items[0].effects[0].outcome == "ENTERED"

    latest = receipt.observe()
    assert latest.read_status == "CURRENT"
    assert latest.observed_at_ns >= captured.observed_at_ns
    assert latest.batches[0].retired
    assert latest.batches[0].items[0].effects[0].outcome == "RETURNED"
    locked, release = ThreadEvent(), ThreadEvent()

    def hold_source_lock():
        with scheduler._history.lock:
            locked.set()
            release.wait(5)

    thread = Thread(target=hold_source_lock)
    thread.start()
    try:
        assert locked.wait(5)
        stale = receipt.observe()
        assert thread.is_alive()
        assert stale.read_status == "STALE"
        assert stale.observed_at_ns == latest.observed_at_ns
        assert stale.batches == latest.batches
    finally:
        release.set()
        thread.join(5)
    assert not thread.is_alive()
    assert receipt.captured is captured
    assert receipt.observe().read_status == "CURRENT"
