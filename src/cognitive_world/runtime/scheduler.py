"""Time-based scheduling and owner-local batch evidence.

Evidence retains exact objects and failures for the lifetime of the Scheduler.
Storage grows with admissions, batches, and recorded effects. Snapshots are
linear in retained evidence and grant no execution or retirement authority.
No discovery beyond the lifetime of the Scheduler is promised.

An unprocessed item in a retired batch is excluded from that invocation only.
An absent effect means it never entered for this occurrence in this batch.
Unknown extraction or external outcome remains unresolved after retirement.
"""

from collections import Counter, defaultdict, deque
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from threading import RLock
from time import monotonic_ns
from types import TracebackType
from typing import Callable, Generic, Iterator, TypeVar

from cognitive_world.core.event import Event


_T = TypeVar("_T")


@dataclass
class ScheduledEvent:
    """Pair an execution time with an already-created Event."""

    execute_time: int
    event: Event


class _DefaultQueue(list):
    """Distinguish a default queue from one supplied by the caller."""


@dataclass(frozen=True)
class _Failure:
    error: BaseException
    traceback: TracebackType | None

    @classmethod
    def capture(cls, error: BaseException) -> "_Failure":
        return cls(error, error.__traceback__)


@dataclass(frozen=True, eq=False)
class _Admission(Generic[_T]):
    occurrence: int
    scheduled: _T
    source: str
    publication: str = "RETURNED"
    failure: _Failure | None = None


@dataclass(frozen=True)
class _Effect:
    stage: str
    target: object
    outcome: str = "NOT_ENTERED"
    failure: _Failure | None = None


@dataclass(frozen=True)
class _ItemEvidence(Generic[_T]):
    admission: _Admission[_T]
    # An UNKNOWN link retains a candidate admission and its exact scheduled
    # reference. Its occurrence is unverified for this batch position.
    admission_attribution: str = "TRACKED"
    disposition: str = "UNPROCESSED"
    selected_occurrence: int | None = None
    effects: tuple[_Effect, ...] = ()
    preparation_failure: _Failure | None = None
    continuation_failure: _Failure | None = None
    downstream_event: Event | None = None
    handoff: str | None = None
    canonical_commitment: str = "UNKNOWN"
    delivery: str = "UNKNOWN"


@dataclass(frozen=True)
class _Invocation:
    session_id: str
    generation: int
    identity: object = field(default_factory=object)


@dataclass(frozen=True)
class _BatchEvidence(Generic[_T]):
    number: int
    tick: int
    invocation: _Invocation | None
    items: tuple[_ItemEvidence[_T], ...]
    extraction: str = "NOT_ENTERED"
    retired: bool = False
    failure: _Failure | None = None
    secondary_failures: tuple[_Failure, ...] = ()


@dataclass(frozen=True)
class _SchedulerEvidence(Generic[_T]):
    owner_identity: object
    admissions: tuple[_Admission[_T], ...]
    queued: tuple[_Admission[_T], ...]
    batches: tuple[_BatchEvidence[_T], ...]
    queue_coverage: str
    read_status: str = "CURRENT"
    observed_at_ns: int | None = field(default=None, compare=False)


@dataclass
class _LastSchedulerObservation(Generic[_T]):
    evidence: _SchedulerEvidence[_T] | None
    conflicted: bool = False


@dataclass(frozen=True)
class _SchedulerHistoryCut(Generic[_T]):
    owner_identity: object
    batches: tuple["_Batch[_T]", ...]
    captured: _SchedulerEvidence[_T] | None
    last: _LastSchedulerObservation[_T]


@dataclass(frozen=True)
class _SchedulerHistoryReceipt(Generic[_T]):
    """A local custodian can read captured history without a live Scheduler."""

    captured: _SchedulerEvidence[_T] | None
    _source: "_ScheduleHistory[_T]" = field(repr=False, compare=False)
    _cut: _SchedulerHistoryCut[_T] = field(repr=False, compare=False)
    coverage: str = field(default="UNKNOWN", init=False)

    def observe(self) -> _SchedulerEvidence[_T] | None:
        cut = self._cut
        if self._source.identity is not cut.owner_identity or self.captured is not cut.captured:
            return self._conflict()
        if cut.last.conflicted:
            return self._conflict()
        captured = cut.captured
        if captured is None:
            return None
        if not self._source._try_history_lock():
            if cut.last.conflicted:
                return self._conflict()
            return replace(cut.last.evidence or captured, read_status="STALE")
        try:
            if cut.last.conflicted:
                return self._conflict()
            batches = self._source.batches[:len(cut.batches)]
            if len(batches) != len(cut.batches) or any(
                current is not original or current._owner is not self._source
                for current, original in zip(batches, cut.batches)
            ):
                cut.last.conflicted = True
                return self._conflict()
            observed = tuple(batch.snapshot() for batch in batches)
            for previous, current in zip(captured.batches, observed, strict=True):
                if (
                    current.number != previous.number
                    or current.tick != previous.tick
                    or current.invocation is not previous.invocation
                    or len(current.items) != len(previous.items)
                    or any(a.admission is not b.admission for a, b in zip(previous.items, current.items))
                ):
                    cut.last.conflicted = True
                    return self._conflict()
            latest = replace(captured, batches=observed, observed_at_ns=monotonic_ns())
            cut.last.evidence = latest
            return latest
        finally:
            self._source.lock.release()

    def _conflict(self) -> _SchedulerEvidence[_T]:
        latest = self._cut.last.evidence
        if latest is None:
            return _SchedulerEvidence(self._cut.owner_identity, (), (), (), "UNKNOWN", "CONFLICT")
        return replace(latest, read_status="CONFLICT")


@dataclass(frozen=True)
class _RuntimeSchedulerHistory:
    event: _SchedulerHistoryReceipt | None
    agent: _SchedulerHistoryReceipt | None
    coverage: str = field(default="UNKNOWN", init=False)


def _capture_runtime_scheduler_history(runtime: object) -> _RuntimeSchedulerHistory:
    # This diagnostic boundary cannot interfere with Restore or Session Close.
    try:
        from cognitive_world.runtime.agent_scheduler import AgentScheduler

        context = runtime.context
        event, agent = context.event_scheduler, context.agent_scheduler
    except BaseException:
        return _RuntimeSchedulerHistory(None, None)

    def capture(scheduler, expected_type):
        try:
            if type(scheduler) is expected_type:
                return scheduler.retain_responsibility_history()
        except BaseException:
            pass
        return None

    captured_event = capture(event, EventScheduler)
    captured_agent = capture(agent, AgentScheduler)
    try:
        if runtime.context is context:
            return _RuntimeSchedulerHistory(
                captured_event if context.event_scheduler is event else None,
                captured_agent if context.agent_scheduler is agent else None,
            )
    except BaseException:
        return _RuntimeSchedulerHistory(None, None)
    return _RuntimeSchedulerHistory(None, None)


class _Batch(Generic[_T]):
    def __init__(
        self, owner: "_ScheduleHistory[_T]", number: int, tick: int,
        invocation: _Invocation | None, due: list[_Admission[_T]],
    ):
        self._owner = owner
        self.items = [
            _ItemEvidence(
                item,
                admission_attribution=(
                    "UNKNOWN"
                    if item.source == "UNKNOWN" or item.occurrence in owner._unproven_occurrences
                    else "TRACKED"
                ),
            )
            for item in due
        ]
        self.evidence = _BatchEvidence(number, tick, invocation, ())

    def snapshot(self) -> _BatchEvidence[_T]:
        return replace(self.evidence, items=tuple(self.items))

    def update(self, index: int, **facts) -> None:
        with self._owner.lock:
            self.items[index] = replace(self.items[index], **facts)

    def _publish_outcome(self, index: int, effect: _Effect) -> None:
        item = self.items[index]
        self.items[index] = replace(item, effects=item.effects[:-1] + (effect,))

    @contextmanager
    def effect(self, index: int, stage: str, target: object) -> Iterator[None]:
        with self._owner.lock:
            entered = _Effect(stage, target, "ENTERED")
            item = self.items[index]
            self.items[index] = replace(
                item, effects=item.effects + (entered,), disposition="PROCESSED",
            )
        try:
            yield
        except BaseException as error:
            failure = _Failure.capture(error)
            self._record_outcome(index, replace(entered, outcome="RAISED_UNKNOWN", failure=failure))
            raise
        else:
            self._record_outcome(index, replace(entered, outcome="RETURNED"))

    def _record_outcome(self, index: int, effect: _Effect) -> None:
        with self._owner.lock:
            try:
                self._publish_outcome(index, effect)
            except BaseException as recording_error:
                self._record_secondary(recording_error)
                item = self.items[index]
                self.items[index] = replace(item, effects=item.effects[:-1] + (effect,))
                if effect.failure is None and not isinstance(recording_error, Exception):
                    raise

    def _record_secondary(self, error: BaseException) -> None:
        self.evidence = replace(
            self.evidence,
            secondary_failures=self.evidence.secondary_failures + (_Failure.capture(error),),
        )

    def note_recording_failure(self, error: BaseException) -> None:
        with self._owner.lock:
            self._record_secondary(error)

    def note_pipeline_failure(self, index: int, error: BaseException) -> None:
        with self._owner.lock:
            item = self.items[index]
            if any(effect.failure is not None and effect.failure.error is error for effect in item.effects):
                return
            failure = _Failure.capture(error)
            if not item.effects and item.preparation_failure is None:
                self.items[index] = replace(
                    item, disposition="PREPARATION_FAILED", preparation_failure=failure
                )
            elif item.continuation_failure is None:
                self.items[index] = replace(item, continuation_failure=failure)

    def _publish_retirement(self, retired: _BatchEvidence[_T]) -> None:
        self.evidence = retired

    def retire(self, failure: _Failure | None = None) -> None:
        with self._owner.lock:
            retired = replace(self.evidence, retired=True, failure=failure)
            try:
                self._publish_retirement(retired)
            except BaseException as recording_error:
                self.evidence = retired
                self._record_secondary(recording_error)
                if failure is None and not isinstance(recording_error, Exception):
                    raise


class _ScheduleHistory(Generic[_T]):
    def __init__(self, queue: list[_T], *, caller_owned: bool):
        self.lock = RLock()
        self.identity = object()
        self.admissions: list[_Admission[_T]] = [
            _Admission(index, item, "INITIAL_QUEUE") for index, item in enumerate(queue)
        ]
        self.queued = self.admissions.copy()
        self.batches: list[_Batch[_T]] = []
        self.queue_coverage_lost = False
        self._ambiguous_occurrences: set[int] = set()
        self._missing_anchors: set[int] = set()
        self._caller_queue = queue if caller_owned else None
        self._unproven_occurrences: set[int] = set()

    def _queue_matches(self, queue: list[_T]) -> bool:
        return len(queue) == len(self.queued) and all(
            item is admission.scheduled for item, admission in zip(queue, self.queued)
        )

    def _stable_anchors(
        self, before: list[int], after: list[int], counts: Counter[int],
    ) -> list[tuple[int, int]]:
        old_counts = Counter(before)
        positions = {identity: index for index, identity in enumerate(after)}
        candidates = []
        for index, (identity, admission) in enumerate(zip(before, self.queued)):
            if (
                old_counts[identity] != 1
                or admission.publication != "RETURNED"
                or admission.occurrence in self._ambiguous_occurrences
            ):
                continue
            if not counts[identity]:
                self._missing_anchors.add(admission.occurrence)
            elif counts[identity] == 1 and admission.occurrence not in self._missing_anchors:
                candidates.append((index, positions[identity]))

        # A crossing candidate cannot prove a boundary. Exclude both sides
        # of every crossing without choosing an arbitrary alignment.
        suffix_min = [len(after)] * (len(candidates) + 1)
        for index in range(len(candidates) - 1, -1, -1):
            suffix_min[index] = min(candidates[index][1], suffix_min[index + 1])
        anchors = []
        prefix_max = -1
        for index, (old_pos, new_pos) in enumerate(candidates):
            if prefix_max < new_pos < suffix_min[index + 1]:
                anchors.append((old_pos, new_pos))
            prefix_max = max(prefix_max, new_pos)
        return anchors

    def _aligned_queue(self, queue: list[_T]) -> list[_Admission[_T] | None]:
        before = [id(admission.scheduled) for admission in self.queued]
        after = [id(item) for item in queue]
        counts = Counter(after)
        anchors = self._stable_anchors(before, after, counts)
        changed_identities: set[int] = set()
        old_start = new_start = 0
        for old_end, new_end in (*anchors, (len(before), len(after))):
            old_region = before[old_start:old_end]
            new_region = after[new_start:new_end]
            start = 0
            while (
                start < min(len(old_region), len(new_region))
                and old_region[start] == new_region[start]
            ):
                start += 1
            old_stop, new_stop = len(old_region), len(new_region)
            while (
                old_stop > start
                and new_stop > start
                and old_region[old_stop - 1] == new_region[new_stop - 1]
            ):
                old_stop -= 1
                new_stop -= 1
            changed_identities.update(old_region[start:old_stop])
            changed_identities.update(new_region[start:new_stop])
            old_start, new_start = old_end + 1, new_end + 1

        by_identity = defaultdict(deque)
        for admission in self.queued:
            by_identity[id(admission.scheduled)].append(admission)
        # Snapshot observation can discover ambiguity before extraction. Keep
        # that evidence even if the caller restores the same reference sequence.
        for identity in changed_identities:
            candidates = by_identity.get(identity, ())
            if len(candidates) > 1 or counts[identity] > 1:
                self._ambiguous_occurrences.update(item.occurrence for item in candidates)
        if self._ambiguous_occurrences:
            self.queue_coverage_lost = True

        queued = []
        for identity in after:
            candidates = by_identity.get(identity)
            admission = candidates.popleft() if candidates else None
            if admission is not None and admission.occurrence in self._ambiguous_occurrences:
                admission = None
            queued.append(admission)
        return queued

    def _sync_queue(self, queue: list[_T]) -> None:
        if self._queue_matches(queue) and not self._ambiguous_occurrences:
            return
        aligned = self._aligned_queue(queue)
        self.queue_coverage_lost = True
        queued = []
        for index, admission in enumerate(aligned):
            if admission is None:
                admission = _Admission(len(self.admissions), queue[index], "UNKNOWN", "UNKNOWN")
                self.admissions.append(admission)
            queued.append(admission)
        self.queued = queued
        self._ambiguous_occurrences.clear()
        self._missing_anchors.intersection_update(item.occurrence for item in queued)

    def admit(self, queue: list[_T], item: _T) -> None:
        with self.lock:
            if len(queue) != len(self.queued):
                self._sync_queue(queue)
            admission = _Admission(len(self.admissions), item, "SCHEDULED", "UNKNOWN")
            self.admissions.append(admission)
            try:
                queue.append(item)
            except BaseException as error:
                failed = replace(admission, failure=_Failure.capture(error))
                self.admissions[admission.occurrence] = failed
                # A publication that wrote and then raised still has its
                # original occurrence when the queue can be matched exactly.
                if len(queue) == len(self.queued) + 1 and queue[-1] is item:
                    self.queued.append(failed)
                self.queue_coverage_lost = True
                raise
            published = replace(admission, publication="RETURNED")
            self.admissions[admission.occurrence] = published
            self.queued.append(published)

    def _prepare_batch(
        self, tick: int, invocation: _Invocation | None, due: list[_Admission[_T]],
    ) -> _Batch[_T]:
        return _Batch(self, len(self.batches), tick, invocation, due)

    def _publish_extraction(self, batch: _Batch[_T]) -> None:
        batch.evidence = replace(batch.evidence, extraction="RETURNED")

    def _record_queue_replacement(self, remaining: list[_Admission[_T]]) -> None:
        self.queued = remaining
        self._caller_queue = None
        self._unproven_occurrences.intersection_update(item.occurrence for item in remaining)

    def extract(
        self, queue: list[_T], tick: int, time: Callable[[_T], int],
        invocation: _Invocation | None, replace_queue: Callable[[list[_T]], None],
    ) -> _Batch[_T] | None:
        with self.lock:
            self._sync_queue(queue)
            if queue is self._caller_queue:
                counts = Counter(id(item.scheduled) for item in self.queued)
                # An unchanged snapshot cannot expose a remove-and-reinsert of
                # an identical reference in a list owned by the caller.
                self._unproven_occurrences.update(
                    item.occurrence
                    for item in self.queued
                    if counts[id(item.scheduled)] > 1
                )
            due = sorted(
                (item for item in self.queued if time(item.scheduled) <= tick),
                key=lambda item: time(item.scheduled),
            )
            remaining = [item for item in self.queued if time(item.scheduled) > tick]
            if len(due) + len(remaining) != len(self.queued):
                self.queue_coverage_lost = True
            values = [item.scheduled for item in remaining]
            if not due:
                replace_queue(values)
                self._record_queue_replacement(remaining)
                return None
            batch = self._prepare_batch(tick, invocation, due)
            self.batches.append(batch)
            try:
                batch.evidence = replace(batch.evidence, extraction="ENTERED")
                replace_queue(values)
                self._record_queue_replacement(remaining)
                self._publish_extraction(batch)
            except BaseException as error:
                batch.evidence = replace(
                    batch.evidence, extraction="UNKNOWN", retired=True, failure=_Failure.capture(error),
                )
                raise
            return batch

    def snapshot(self, queue: list[_T]) -> _SchedulerEvidence[_T]:
        with self.lock:
            exact = self._queue_matches(queue) and not self._ambiguous_occurrences
            aligned = self.queued if exact else self._aligned_queue(queue)
            return _SchedulerEvidence(
                self.identity,
                tuple(self.admissions), tuple(item for item in aligned if item is not None),
                tuple(batch.snapshot() for batch in self.batches),
                "TRACKED" if exact and not self.queue_coverage_lost else "UNKNOWN",
            )

    def _try_history_lock(self) -> bool:
        # A reentrant caller could see a partially published admission.
        # If ownership cannot be checked, skip this diagnostic capture.
        owned = getattr(self.lock, "_is_owned", None)
        return owned is not None and not owned() and self.lock.acquire(blocking=False)

    def retain_history(self, read_queue: Callable[[], list[_T]]) -> _SchedulerHistoryReceipt[_T]:
        if not self._try_history_lock():
            cut = _SchedulerHistoryCut(self.identity, (), None, _LastSchedulerObservation(None))
            return _SchedulerHistoryReceipt(None, self, cut)
        try:
            queue = read_queue()
            # Do not iterate a caller's custom list under a retirement lock.
            exact = type(queue) is list and queue is not self._caller_queue and (
                self._queue_matches(queue) and not self._ambiguous_occurrences
            )
            batches = tuple(self.batches)
            captured = _SchedulerEvidence(
                self.identity, tuple(self.admissions), tuple(self.queued) if exact else (),
                tuple(batch.snapshot() for batch in batches),
                "TRACKED" if exact and not self.queue_coverage_lost else "UNKNOWN",
                observed_at_ns=monotonic_ns(),
            )
            cut = _SchedulerHistoryCut(self.identity, batches, captured, _LastSchedulerObservation(captured))
            return _SchedulerHistoryReceipt(captured, self, cut)
        finally:
            self.lock.release()


@contextmanager
def _consume_batch(batch: _Batch[_T] | None) -> Iterator[_Batch[_T] | None]:
    try:
        yield batch
    except BaseException as error:
        if batch is not None:
            batch.retire(_Failure.capture(error))
        raise
    else:
        if batch is not None:
            batch.retire()


@dataclass
class EventScheduler:
    """Queue Events until their scheduled simulation time is due."""

    _scheduled_events: list[ScheduledEvent] = field(default_factory=_DefaultQueue, repr=False)

    def __post_init__(self) -> None:
        caller_owned = type(self._scheduled_events) is not _DefaultQueue
        if not caller_owned:
            self._scheduled_events = []
        self._history = _ScheduleHistory(self._scheduled_events, caller_owned=caller_owned)

    def schedule(self, scheduled_event: ScheduledEvent) -> None:
        """Add a scheduled Event to the queue."""
        if not isinstance(scheduled_event, ScheduledEvent):
            raise TypeError("scheduled_event must be a ScheduledEvent")
        with self._history.lock:
            self._history.admit(self._scheduled_events, scheduled_event)

    def _replace_queue(self, queue: list[ScheduledEvent]) -> None:
        self._scheduled_events = queue

    def _extract(
        self, current_time: int, invocation: _Invocation | None = None,
    ) -> _Batch[ScheduledEvent] | None:
        with self._history.lock:
            return self._history.extract(
                self._scheduled_events, current_time, lambda item: item.execute_time,
                invocation, self._replace_queue,
            )

    def get_due_events(self, current_time: int) -> tuple[ScheduledEvent, ...]:
        """Remove and return all scheduled Events due at ``current_time``."""
        with _consume_batch(self._extract(current_time)) as batch:
            if batch is None:
                return ()
            due = tuple(item.admission.scheduled for item in batch.items)
            for index in range(len(batch.items)):
                batch.update(index, disposition="HANDOFF", handoff="STANDALONE")
            return due

    def responsibility_evidence(self) -> _SchedulerEvidence[ScheduledEvent]:
        """Copy owner-local evidence while preserving exact scheduled identities."""
        with self._history.lock:
            return self._history.snapshot(self._scheduled_events)

    def retain_responsibility_history(self) -> _SchedulerHistoryReceipt[ScheduledEvent]:
        """Return an owner-issued receipt for an existing local custodian."""
        return self._history.retain_history(lambda: self._scheduled_events)
