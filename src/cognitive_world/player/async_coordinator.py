"""Framework-neutral, in-process asynchronous admission for player input."""
from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from contextvars import Context, copy_context
from dataclasses import dataclass, field, replace
from enum import Enum
from threading import Event, RLock, Thread, Timer, current_thread, get_ident, local
from time import monotonic
from types import TracebackType
from uuid import uuid4
from weakref import ref

from cognitive_world.runtime.creation_custody import _creation_relay_seal_origin
from cognitive_world.runtime.write_fence import RuntimeWriteFence, RuntimeWritePermit
from .input_understanding import PlayerInputRequest
from .service import PlayerActionOutcome, PlayerActionService, _InputCallHistory
from .task_context import (
    PlayerTaskAborted, PlayerTaskBinding, activate_player_task, reset_player_task,
)


class RelayAdmissionClosed(RuntimeError):
    """Fresh completion relays are no longer admitted by this Coordinator."""


@dataclass(frozen=True, eq=False)
class _RelaySealBinding:
    gateway: object
    attempt: object
    session: object
    coordinator: object


@dataclass(frozen=True, eq=False)
class _RelaySealRequest:
    binding: _RelaySealBinding
    caller: int
    live: bool = True


class PlayerTaskExecutionState(str, Enum):
    ACCEPTED = "accepted"
    RUNNING = "running"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    STALE = "stale"
    FAILED = "failed"


class PlayerTaskDeliveryState(str, Enum):
    NOT_REQUIRED = "not_required"
    PENDING = "pending"
    DELIVERED = "delivered"
    RETRYABLE = "retryable"
    STALE = "stale"


@dataclass(frozen=True)
class PlayerInputTaskSnapshot:
    """Allowlisted application status; contains no domain or authority objects."""

    request_id: str
    execution: PlayerTaskExecutionState
    delivery: PlayerTaskDeliveryState
    outcome_status: str | None = None
    recovery_code: str | None = None


@dataclass(frozen=True)
class PlayerInputTaskHandle:
    """Opaque process-local handle returned after request admission."""

    value: str


@dataclass
class _Activity:
    state: str = "NOT_ENTERED"
    failure: tuple[BaseException, TracebackType | None] | None = None


@dataclass
class _HandoffEvidence(_Activity):
    """Separate the call's outcome and object from later publication."""
    result: object = None
    publication: _Activity = field(default_factory=_Activity)


@dataclass
class _RetryEvidence:
    completion: Future
    work: Future | None = None
    handoff: _HandoffEvidence = field(default_factory=_HandoffEvidence)
    callable: _Activity = field(default_factory=_Activity)
    cancellation_callback: _Activity = field(default_factory=_Activity)
    cancellation_registration: _HandoffEvidence = field(default_factory=_HandoffEvidence)
    relay: _RelayEvidence | None = None
    relay_admission: _Activity = field(default_factory=lambda: _Activity("RESERVED"))


@dataclass
class _RelayEvidence:
    source: Future
    view: Future
    activity: _Activity = field(default_factory=_Activity)
    registration: _HandoffEvidence = field(default_factory=_HandoffEvidence)


@dataclass(frozen=True)
class _TaskLifecycleEvidence:
    handle: str
    request_id: str
    session_id: str
    generation: int
    admission: str
    callable: tuple[str, int | None]
    timer: tuple[str, int | None]
    timer_alive: bool | None
    timer_cancel_requested: bool
    execution: str
    delivery: str
    futures: tuple[tuple[int, str, int | None], ...]
    callbacks: tuple[tuple[int, int, str, int | None], ...]
    retries: tuple[tuple, ...]
    admission_failure_id: int | None
    boundaries: tuple[tuple, ...] = ()
    provider_calls: tuple = ()
    provider_validity: str = "UNKNOWN"
    receipt: str = "UNKNOWN"
    responsibility_release: str = "UNKNOWN"


@dataclass(frozen=True)
class _WorkerEvidence:
    thread_id: int | None
    registration: str
    state: str
    failure_id: int | None = None
    recording_failure_id: int | None = None


@dataclass(frozen=True)
class _WorkerSnapshot:
    executor_id: int | None = None
    workers: tuple[_WorkerEvidence, ...] = ()
    validity: str = "UNKNOWN"
    coverage: str = "UNKNOWN"


@dataclass(frozen=True)
class _CoordinatorEvidence:
    identity: int
    admission: str
    shutdown_request: tuple[str, int | None]
    executor_termination: str
    tasks: tuple[_TaskLifecycleEvidence, ...]
    result_delivery_scope: str = "OPEN"
    closure_generation: int = 0
    closure_validity: str = "UNKNOWN"
    producer_exclusion: str = "UNKNOWN"
    child_settlement: str = "UNKNOWN"
    closure_blockers: tuple[str, ...] = ()
    seal_request_id: int | None = None
    worker_snapshot: _WorkerSnapshot = _WorkerSnapshot()

    @property
    def local_scope_closed(self) -> bool:
        return (self.closure_validity == "VALID" and self.producer_exclusion == "EXCLUDED"
                and self.child_settlement == "SETTLED" and not self.closure_blockers)


@dataclass(frozen=True)
class _TaskReconciliation:
    task: int
    request: int
    request_id: str
    handle: int
    handle_value: str
    runtime_session_id: str
    generation: int
    timer_start: str
    submission: str
    work_publication: str
    callable_state: str
    execution: str
    delivery: str
    outcome: str | None
    facts: tuple = ()
    recording_failures: tuple = ()
    validity: str = "UNKNOWN"


@dataclass
class _TaskRecord:
    handle: PlayerInputTaskHandle
    request: PlayerInputRequest
    digest: str
    permit: RuntimeWritePermit
    binding: PlayerTaskBinding
    context: Context
    runtime_session_id: str
    restore_generation: int
    provider_history: _InputCallHistory
    completion: Future[PlayerInputTaskSnapshot] = field(default_factory=Future)
    work: Future[object] | None = None
    timer: Timer | None = None
    execution: PlayerTaskExecutionState = PlayerTaskExecutionState.ACCEPTED
    delivery: PlayerTaskDeliveryState = PlayerTaskDeliveryState.PENDING
    outcome_status: str | None = None
    recovery_code: str | None = None
    admission: _HandoffEvidence = field(default_factory=_HandoffEvidence)
    timer_start: _HandoffEvidence = field(default_factory=_HandoffEvidence)
    admission_cleanup: _Activity = field(default_factory=_Activity)
    close_cancel: _Activity = field(default_factory=_Activity)
    callable: _Activity = field(default_factory=_Activity)
    expiry: _Activity = field(default_factory=_Activity)
    timer_cancel_requested: bool = False
    relays: list[_RelayEvidence] = field(default_factory=list)
    retries: list[_RetryEvidence] = field(default_factory=list)


class _CoordinatorLock:
    """Track recursive ownership without inspecting the interpreter's RLock."""

    def __init__(self):
        self._lock = RLock()
        self._owner = local()

    # Only a reentry guard for cross-owner diagnostics. Per-lock ownership
    # above remains the authority for existing lifecycle observations.
    _observation = local()

    @classmethod
    def observation_blocked(cls):
        return getattr(cls._observation, "depth", 0) > 0

    def held_by_current_thread(self) -> bool:
        return getattr(self._owner, "depth", 0) > 0

    def __enter__(self):
        self._lock.acquire()
        self._owner.depth = getattr(self._owner, "depth", 0) + 1
        self._observation.depth = getattr(self._observation, "depth", 0) + 1

    def __exit__(self, *_):
        depth = getattr(self._owner, "depth", 0)
        if depth <= 0:
            raise RuntimeError("cannot release an unowned Coordinator lock")
        self._lock.release()
        self._owner.depth = depth - 1
        self._observation.depth -= 1


@dataclass(eq=False)
class _WorkerRegistration:
    thread: Thread | None = None
    confirmed: bool = False
    terminated: bool = False
    failure: tuple[BaseException, TracebackType | None] | None = None
    recording_failure: tuple[BaseException, TracebackType | None] | None = None


class _WorkerHistory:
    """One original pool's initializer evidence. Never keep the pool alive from its worker."""

    def __init__(self, owner):
        self._owner = ref(owner)
        self._lock = owner._lock
        self._pool = None
        self._pool_id = None
        self._registrations = []
        self._failed_registration = None
        self._generation = 0

    def bind(self, pool):
        if self._pool is not None:
            raise RuntimeError("worker history already bound")
        self._pool = ref(pool)
        self._pool_id = id(pool)

    def _matches(self, owner):
        return (owner is not None and self._owner() is owner and owner._worker_history is self
                and self._pool is not None and self._pool() is not None
                and self._pool() is owner._executor)

    def _publish(self, registration):
        self._registrations.append(registration)

    def _record_failure(self, registration):
        self._failed_registration = registration

    def register(self):
        # An escaping initializer failure would break the pool. Only the
        # initializer can supply positive startup evidence for this binding.
        registration = _WorkerRegistration()
        with self._lock:
            self._generation += 1
            try:
                registration.thread = current_thread()
                if not isinstance(registration.thread, Thread) or not self._matches(self._owner()):
                    raise RuntimeError("worker identity or pool binding unavailable")
                self._publish(registration)
                registration.confirmed = True
            except BaseException as error:
                registration.failure = (error, error.__traceback__)
                try:
                    self._record_failure(registration)
                except BaseException as secondary:
                    registration.recording_failure = (secondary, secondary.__traceback__)
                    self._failed_registration = registration

    def _records(self):
        # Each pool has one worker. A failed publication may already have
        # appended the same record before raising.
        failed = self._failed_registration
        if failed is not None and failed not in self._registrations:
            return (*self._registrations, failed)
        return tuple(self._registrations)

    def _snapshot(self, records, validity, live=()):
        workers = tuple(
            _WorkerEvidence(
                id(record.thread) if record.thread is not None else None,
                "CONFIRMED" if record.confirmed else "UNKNOWN",
                "TERMINATED" if record.terminated else state,
                id(record.failure[0]) if record.failure is not None else None,
                id(record.recording_failure[0]) if record.recording_failure is not None else None,
            )
            for record, state in zip(records, live or ("UNKNOWN",) * len(records))
        )
        return _WorkerSnapshot(self._pool_id, workers, validity)

    def observe(self, owner, reentrant):
        with self._lock:
            records = self._records()
            if reentrant or not self._matches(owner):
                return self._snapshot(records, "UNKNOWN")
            generation = self._generation
            threads = tuple(record.thread for record in records)
            eligible = tuple(record.confirmed and not record.terminated for record in records)
        live = []
        for thread, sample in zip(threads, eligible):
            state = "UNKNOWN"
            if sample:
                try:
                    alive = thread.is_alive()
                except Exception:
                    pass
                else:
                    if alive is True:
                        state = "ALIVE"
                    elif alive is False:
                        state = "TERMINATED"
            live.append(state)
        with self._lock:
            if (generation != self._generation or not self._matches(owner)
                    or records != self._records()
                    or any(record.thread is not thread for record, thread in zip(records, threads))):
                return self._snapshot(records, "STALE")
            for record, state in zip(records, live):
                if state == "TERMINATED":
                    record.terminated = True
                    self._generation += 1
            return self._snapshot(records, "VALID", live)


class PlayerInputTaskCoordinator:
    """Run one Runtime's player inputs on a serialized background worker.

    Admission captures the original RuntimeWritePermit before handoff. The
    worker carries that exact ContextVar context; cancellation can revoke it
    only before EventProcessor enters its final fence-protected commit scope.
    """

    def __init__(self, service: PlayerActionService, *, timeout_seconds: float = 30.0) -> None:
        if not isinstance(service, PlayerActionService):
            raise TypeError("PlayerActionService required")
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not 0.05 <= float(timeout_seconds) <= 300.0):
            raise ValueError("timeout_seconds must be between 0.05 and 300")
        fence = service.processor.write_fence
        if not isinstance(fence, RuntimeWriteFence):
            raise ValueError("asynchronous player input requires a Runtime-bound EventProcessor")
        self._service = service
        self._fence = fence
        self._timeout_seconds = float(timeout_seconds)
        self._lock = _CoordinatorLock()
        self._worker_history = _WorkerHistory(self)
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="cw-player-input", initializer=self._worker_history.register,
        )
        self._worker_history.bind(self._executor)
        self._closed = False
        self._by_handle: dict[str, _TaskRecord] = {}
        self._by_request: dict[str, _TaskRecord] = {}
        self._shutdown_request = _Activity()
        self._closure_generation = 0
        # An existing Coordinator cannot enroll a new issuer. Only the original
        # construction scope can supply the Gateway's read-only request channel.
        self.__relay_seal_origin = _creation_relay_seal_origin(self)
        self._relay_seal: _RelaySealRequest | None = None

    def _seal_relay_admission(self, request: _RelaySealRequest) -> None:
        origin = self.__relay_seal_origin
        if type(request) is not _RelaySealRequest or origin is None:
            raise PermissionError("relay seal request has no authority for this Coordinator")
        gateway, attempt, active_request = origin
        if (request.caller != get_ident() or active_request() is not request
                or request.binding.gateway is not gateway or request.binding.attempt is not attempt
                or request.binding.coordinator is not self):
            raise PermissionError("relay seal request has no authority for this Coordinator")
        with self._lock:
            if not request.live:
                raise PermissionError("relay seal request has no authority for this Coordinator")
            object.__setattr__(request, "live", False)
            if not self._closed:
                raise PermissionError("ordinary Coordinator admission is still open")
            if self._relay_seal is None:
                self._relay_seal = request
                self._closure_generation += 1

    def _expire_relay_seal_request(self, request: _RelaySealRequest) -> None:
        with self._lock:
            object.__setattr__(request, "live", False)

    def submit_input(self, request: PlayerInputRequest) -> PlayerInputTaskHandle:
        """Accept promptly; identical request reuses its in-process task handle."""
        if not isinstance(request, PlayerInputRequest):
            raise TypeError("PlayerInputRequest required")
        session = self._service.context.player_session
        if (session is None or request.session_id != session.session_id
                or request.world_id != self._service.world_id):
            raise PermissionError("player request does not match the bound session and world")
        digest = self._service._input_digest(request)
        with self._lock:
            if self._closed:
                raise RuntimeError("player input coordinator is closed")
            prior = self._by_request.get(request.request_id)
            if prior is not None:
                if prior.digest != digest:
                    raise PermissionError("request identity reused with changed content")
                return prior.handle
            with self._fence.operation() as permit:
                with self._fence.snapshot_scope():
                    actor_id = self._service._actor()
                context = copy_context()
            binding = PlayerTaskBinding(
                self._fence, permit, Event(), monotonic() + self._timeout_seconds,
                session.session_id, actor_id, (),
            )
            handle = PlayerInputTaskHandle(uuid4().hex)
            record = _TaskRecord(
                handle, request, digest, permit, binding, context,
                permit.session_id, permit.restore_generation,
                _InputCallHistory(self._service, request, handle=handle, binding=binding),
            )
            self._closure_generation += 1
            self._by_handle[handle.value] = record
            self._by_request[request.request_id] = record
            timer = Timer(self._timeout_seconds, self._expire, args=(handle.value,))
            timer.daemon = True
            record.timer = timer
            self._enter_handoff(record.timer_start, timer.start)
            if self._closed:
                raise RuntimeError("player input coordinator is closed")
            try:
                work = self._enter_handoff(record.admission, self._executor.submit,
                                           context.run, self._run, record)
            except Exception:
                try:
                    self._observe_activity(record.admission_cleanup, self._fail_admission, record)
                except BaseException:
                    # The handoff's captured exception remains the primary failure.
                    pass
                raise
            self._observe_activity(record.admission.publication, setattr, record, "work", work)
            return handle

    def _fail_admission(self, record):
        if record.execution is not PlayerTaskExecutionState.ACCEPTED:
            # A reentrant cutoff or an entered callable can already own the outcome.
            return
        self._fence.revoke_uncommitted(record.permit)
        self._closure_generation += 1
        record.execution = PlayerTaskExecutionState.FAILED
        record.delivery = PlayerTaskDeliveryState.NOT_REQUIRED
        record.recovery_code = "task_admission_failed"
        record.timer.cancel()
        record.timer_cancel_requested = True
        if not record.completion.done():
            record.completion.set_result(self._snapshot(record))

    def _enter_handoff(self, handoff, call, *args):
        # Call sites keep their existing outer lock ownership. In particular
        # add_done_callback may reenter this Coordinator synchronously.
        with self._lock:
            self._closure_generation += 1
            handoff.state = "ENTERED"
        try:
            result = call(*args)
        except BaseException as error:
            with self._lock:
                self._closure_generation += 1
                handoff.state = "UNKNOWN"
                handoff.failure = (error, error.__traceback__)
            raise
        with self._lock:
            self._closure_generation += 1
            handoff.result = result
            handoff.state = "SUCCEEDED"
        return result

    def _observe_activity(self, activity, call, *args):
        with self._lock:
            self._closure_generation += 1
            activity.state = "ENTERED"
        try:
            result = call(*args)
        except BaseException as error:
            with self._lock:
                self._closure_generation += 1
                activity.state = "FAILED"
                if activity.failure is None:
                    activity.failure = (error, error.__traceback__)
            raise
        with self._lock:
            self._closure_generation += 1
            activity.state = "SUCCEEDED" if activity.failure is None else "FAILED"
        return result

    def _run(self, record):
        return self._observe_activity(record.callable, self._execute_task, record)

    def _execute_task(self, record: _TaskRecord) -> None:
        with self._lock:
            if record.execution is not PlayerTaskExecutionState.ACCEPTED:
                return
            self._closure_generation += 1
            record.execution = PlayerTaskExecutionState.RUNNING
        token = None
        try:
            record.binding.check()
            # Authorization projection can scan the owner's Observation set;
            # keep it off the caller/UI thread while reading one consistent
            # view from the originally bound Runtime generation.
            with self._fence.snapshot_scope():
                authorized_targets = self._service.available_targets()
            record.binding = replace(
                record.binding, authorized_targets=authorized_targets,
            )
            token = activate_player_task(record.binding)
            record.binding.check()
            outcome = self._service.submit_input(record.request, _history=record.provider_history)
            if self._service._reaction_target is not None:
                try:
                    self._service._react_to_action(record.request, outcome, record.provider_history)
                except Exception as error:
                    # The parent action already returned. Never retry it for a child failure.
                    record.provider_history.note("npc_reaction", "RAISED", error=error)
        except PlayerTaskAborted as exc:
            with self._lock:
                self._closure_generation += 1
                record.callable.failure = (exc, exc.__traceback__)
            self._finish_aborted(record, exc.status)
        except Exception as error:
            with self._lock:
                self._closure_generation += 1
                record.callable.failure = (error, error.__traceback__)
            if self._service.has_completed_event_for_request(record.request.request_id, record.digest):
                self._finish(record, PlayerTaskExecutionState.COMPLETED,
                             PlayerTaskDeliveryState.RETRYABLE, recovery_code="presentation_retryable")
            else:
                try:
                    self._fence.require_current_permit(record.permit)
                except PermissionError:
                    state = (PlayerTaskExecutionState.CANCELLED
                             if record.binding.cancellation.is_set()
                             else PlayerTaskExecutionState.STALE)
                else:
                    state = PlayerTaskExecutionState.FAILED
                self._finish(record, state, PlayerTaskDeliveryState.NOT_REQUIRED,
                             recovery_code=state.value if state is not PlayerTaskExecutionState.FAILED
                             else "request_failed")
        else:
            if outcome.recovery_action is None:
                delivery = PlayerTaskDeliveryState.DELIVERED
            elif self._service.has_completed_event_for_request(record.request.request_id, record.digest):
                delivery = PlayerTaskDeliveryState.RETRYABLE
            else:
                delivery = PlayerTaskDeliveryState.PENDING
            recovery_code = None
            if outcome.status == "reasoning_unavailable":
                recovery_code = self._safe_input_failure_code(
                    self._service.fallback_diagnostic(record.request.request_id)
                )
            self._finish(record, PlayerTaskExecutionState.COMPLETED, delivery,
                         outcome_status=self._safe_outcome_status(outcome),
                         recovery_code=recovery_code)
        finally:
            if token is not None:
                reset_player_task(token)

    @staticmethod
    def _safe_outcome_status(outcome: PlayerActionOutcome) -> str:
        allowed = {
            "resolved", "failed", "unresolved", "unparseable", "clarification_required",
            "reasoning_unavailable", "rejected", "observed", "target_unavailable",
            "observation_empty",
            "clarification_expired", "clarification_cancelled",
            "goal_already_satisfied", "executed_no_observable_change",
        }
        return outcome.status if outcome.status in allowed else "completed"

    @staticmethod
    def _safe_input_failure_code(internal: str | None) -> str:
        """Export a bounded category, never a provider exception or payload."""
        if internal == "input_provider_unavailable":
            return "input_provider_unavailable"
        if internal and internal.startswith("input_provider_configuration_failed:"):
            return "input_provider_configuration_invalid"
        if internal == "input_understanding_failed:TimeoutError":
            return "input_provider_timeout"
        if internal in {
            "input_understanding_failed:ValueError",
            "input_understanding_failed:TypeError",
            "input_understanding_failed:KeyError",
            "input_understanding_failed:IndexError",
        }:
            return "input_provider_invalid_response"
        if internal in {
            "input_understanding_failed:ConnectionError",
            "input_understanding_failed:ConnectionRefusedError",
            "input_understanding_failed:OSError",
        }:
            return "input_provider_unreachable"
        return "input_reasoning_unavailable"

    def _finish_aborted(self, record: _TaskRecord, status: str) -> None:
        mapping = {
            "cancelled": PlayerTaskExecutionState.CANCELLED,
            "expired": PlayerTaskExecutionState.EXPIRED,
            "stale": PlayerTaskExecutionState.STALE,
        }
        self._finish(record, mapping.get(status, PlayerTaskExecutionState.STALE),
                     PlayerTaskDeliveryState.NOT_REQUIRED, recovery_code=status)

    def _finish(
        self, record: _TaskRecord, execution: PlayerTaskExecutionState,
        delivery: PlayerTaskDeliveryState, *, outcome_status: str | None = None,
        recovery_code: str | None = None,
    ) -> None:
        with self._lock:
            if record.execution in {
                PlayerTaskExecutionState.CANCELLED, PlayerTaskExecutionState.EXPIRED,
                PlayerTaskExecutionState.STALE, PlayerTaskExecutionState.FAILED,
                PlayerTaskExecutionState.COMPLETED,
            }:
                return
            self._closure_generation += 1
            record.execution = execution
            record.delivery = delivery
            record.outcome_status = outcome_status
            record.recovery_code = recovery_code
            self._fence._clear_commit_marker(record.permit)
            if record.timer is not None:
                record.timer.cancel()
                record.timer_cancel_requested = True
            if not record.completion.done():
                record.completion.set_result(self._snapshot(record))

    def _expire(self, handle_id: str) -> None:
        with self._lock:
            expiry = self._by_handle[handle_id].expiry
        self._observe_activity(expiry, lambda: self._cancel(handle_id, expired=True))

    def cancel(self, handle: PlayerInputTaskHandle) -> bool:
        return self._cancel(self._record(handle).handle.value, expired=False)

    def _cancel(self, handle_id: str, *, expired: bool) -> bool:
        with self._lock:
            record = self._by_handle.get(handle_id)
            if record is None or record.execution in {
                PlayerTaskExecutionState.CANCELLED, PlayerTaskExecutionState.EXPIRED,
                PlayerTaskExecutionState.STALE, PlayerTaskExecutionState.FAILED,
                PlayerTaskExecutionState.COMPLETED,
            }:
                return False
            revoked = self._fence.revoke_uncommitted(record.permit)
            if not revoked:
                return False
            self._closure_generation += 1
            record.binding.cancellation.set()
            state = PlayerTaskExecutionState.EXPIRED if expired else PlayerTaskExecutionState.CANCELLED
            record.execution = state
            record.delivery = PlayerTaskDeliveryState.NOT_REQUIRED
            record.recovery_code = state.value
            if record.work is not None:
                record.work.cancel()
            if record.timer is not None:
                record.timer.cancel()
                record.timer_cancel_requested = True
            if not record.completion.done():
                record.completion.set_result(self._snapshot(record))
            return True

    def request_evidence(self, request_id, *, request=None, handle=None):
        """Read the original record even when handle publication failed."""
        reentrant = self._lock.held_by_current_thread()
        if not reentrant and _CoordinatorLock.observation_blocked():
            return None
        with self._lock:
            record = self._by_request.get(request_id)
            if record is None:
                return None
            generation = self._closure_generation
            history = record.provider_history
            evidence = _TaskReconciliation(
                id(record), id(record.request), record.request.request_id,
                id(record.handle), record.handle.value, record.runtime_session_id,
                record.restore_generation, record.timer_start.state, record.admission.state,
                record.admission.publication.state, record.callable.state,
                record.execution.value, record.delivery.value, record.outcome_status,
            )
            conflict = (
                self._by_handle.get(record.handle.value) is not record
                or record.request.request_id != request_id
                or (request is not None and request is not record.request)
                or (handle is not None and handle is not record.handle)
                or history.request is not record.request or history.handle is not record.handle
                or history.service is not self._service or history.binding.permit is not record.permit
                or history.generation != record.restore_generation
                or record.permit.session_id != record.runtime_session_id
            )
        if conflict:
            return replace(evidence, validity="CONFLICT")
        if reentrant:
            return evidence
        try:
            facts, errors = history.request_snapshot()
            valid = "UNKNOWN" if errors else "CURRENT"
            if (history.request_snapshot() != (facts, errors)
                    or any(item.processing == "STALE" for item in facts)):
                valid = "STALE"
            if (history._events is not self._service.context.event_history
                    or getattr(history._events, "timeline_id", None) != history._timeline
                    or self._service._input_digest(record.request) != record.digest
                    or any(item.canonical == "CONFLICT" for item in facts)):
                valid = "CONFLICT"
        except Exception:
            return evidence
        with self._lock:
            if valid != "CONFLICT" and (
                self._closure_generation != generation
                or self._by_request.get(request_id) is not record
                or self._by_handle.get(record.handle.value) is not record
                or record.provider_history is not history
            ):
                valid = "STALE"
        return replace(evidence, facts=facts, recording_failures=errors, validity=valid)

    def get_status(self, handle: PlayerInputTaskHandle) -> PlayerInputTaskSnapshot:
        with self._lock:
            return self._snapshot(self._record(handle))

    def completion(self, handle: PlayerInputTaskHandle) -> Future[PlayerInputTaskSnapshot]:
        """Return a cancellable view; only the coordinator can cancel the underlying task."""
        with self._lock:
            record = self._record(handle)
            if self._relay_seal is not None:
                raise RelayAdmissionClosed("completion relay admission is sealed")
            relay = self._reserve_relay(record.completion, record)
        return self._future_view(relay)

    def retry_presentation(self, handle: PlayerInputTaskHandle) -> Future[PlayerInputTaskSnapshot]:
        """Retry delivery of a completed action without rerunning that action."""
        record = self._record(handle)
        with self._lock:
            if self._closed:
                raise RuntimeError("player input coordinator is closed")
            if (record.execution is not PlayerTaskExecutionState.COMPLETED
                    or record.delivery is not PlayerTaskDeliveryState.RETRYABLE):
                raise PermissionError("task has no retryable completed presentation")
            self._closure_generation += 1
            if not self._runtime_binding_is_current(record):
                record.delivery = PlayerTaskDeliveryState.STALE
                record.recovery_code = "runtime_generation_changed"
                retry = _RetryEvidence(self._completed_future(self._snapshot(record)))
                record.retries.append(retry)
                return self._retry_relay_view(record, retry)
            record.delivery = PlayerTaskDeliveryState.PENDING
            delivery_future: Future[PlayerInputTaskSnapshot] = Future()
            retry = _RetryEvidence(delivery_future)
            record.retries.append(retry)
            try:
                work = self._enter_handoff(
                    retry.handoff, self._executor.submit, self._observe_activity,
                    retry.callable, self._retry_delivery, record, delivery_future, retry.callable,
                )
                self._observe_activity(retry.handoff.publication, setattr, retry, "work", work)
                self._enter_handoff(
                    retry.cancellation_registration, work.add_done_callback,
                    lambda done: self._observe_activity(
                        retry.cancellation_callback, self._finish_cancelled_delivery_job,
                        record, delivery_future, done,
                    )
                )
                return self._retry_relay_view(record, retry)
            except BaseException:
                if retry.relay_admission.state == "RESERVED":
                    retry.relay_admission.state = "EXCLUDED"
                    self._closure_generation += 1
                raise

    def _retry_relay_view(self, record: _TaskRecord, retry: _RetryEvidence):
        if retry.relay_admission.state != "RESERVED":
            raise PermissionError("retry relay admission is already settled")
        retry.relay = self._observe_activity(
            retry.relay_admission, self._reserve_relay, retry.completion, record,
        )
        return self._future_view(retry.relay)

    def _finish_cancelled_delivery_job(
        self,
        record: _TaskRecord,
        delivery_future: Future[PlayerInputTaskSnapshot],
        work: Future[object],
    ) -> None:
        """Resolve queued retry handles when executor shutdown cancels the job."""
        if not work.cancelled():
            return
        with self._lock:
            if record.delivery is PlayerTaskDeliveryState.PENDING:
                self._closure_generation += 1
                record.recovery_code = "coordinator_closed"
            snapshot = self._snapshot(record)
        if not delivery_future.done():
            delivery_future.set_result(snapshot)

    def _retry_delivery(
        self, record: _TaskRecord, future: Future[PlayerInputTaskSnapshot], activity: _Activity,
    ) -> None:
        if not self._runtime_binding_is_current(record):
            with self._lock:
                self._closure_generation += 1
                record.delivery = PlayerTaskDeliveryState.STALE
                record.recovery_code = "runtime_generation_changed"
                snapshot = self._snapshot(record)
            if not future.done():
                future.set_result(snapshot)
            return
        try:
            outcome = record.context.run(
                self._retry_presentation_under_original_permit, record,
            )
        except Exception as error:
            with self._lock:
                self._closure_generation += 1
                activity.failure = (error, error.__traceback__)
                if not self._runtime_binding_is_current(record):
                    record.delivery = PlayerTaskDeliveryState.STALE
                    record.recovery_code = "runtime_generation_changed"
                elif record.delivery is PlayerTaskDeliveryState.PENDING:
                    record.delivery = PlayerTaskDeliveryState.RETRYABLE
                    record.recovery_code = "presentation_retryable"
                snapshot = self._snapshot(record)
        else:
            with self._lock:
                self._closure_generation += 1
                record.delivery = PlayerTaskDeliveryState.DELIVERED
                record.outcome_status = self._safe_outcome_status(outcome)
                record.recovery_code = None
                snapshot = self._snapshot(record)
        if not future.done():
            future.set_result(snapshot)

    def _retry_presentation_under_original_permit(
        self, record: _TaskRecord,
    ) -> PlayerActionOutcome:
        """Serialize projection/delivery with Runtime generation changes.

        The captured ContextVar contains the admission-time permit. The fence
        read scope rejects a stale generation and prevents restore from
        advancing until this already-started projection has finished.
        """
        return self._service._retry_input_presentation_in_runtime_snapshot(record.request)

    @staticmethod
    def _completed_future(snapshot: PlayerInputTaskSnapshot) -> Future[PlayerInputTaskSnapshot]:
        future: Future[PlayerInputTaskSnapshot] = Future()
        future.set_result(snapshot)
        return future

    def _reserve_relay(self, source: Future, record: _TaskRecord) -> _RelayEvidence:
        evidence = _RelayEvidence(source, Future())
        record.relays.append(evidence)
        self._closure_generation += 1
        return evidence

    def _future_view(self, evidence: _RelayEvidence) -> Future[PlayerInputTaskSnapshot]:
        """Register the original caller's exact, previously admitted relay."""
        view = evidence.view
        with self._lock:
            if evidence.registration.state != "NOT_ENTERED":
                raise PermissionError("completion relay registration already entered")
            evidence.registration.state = "ENTERED"
            self._closure_generation += 1

        def relay(done: Future[PlayerInputTaskSnapshot]) -> None:
            if view.cancelled():
                return
            try:
                result = done.result()
            except BaseException as exc:
                if not view.done():
                    view.set_exception(exc)
            else:
                if not view.done():
                    view.set_result(result)

        self._enter_handoff(
            evidence.registration, evidence.source.add_done_callback,
            lambda done: self._observe_activity(evidence.activity, relay, done),
        )
        return view

    def close(self) -> None:
        """Stop admission and revoke queued/running operations that have not entered commit."""
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._closure_generation += 1
            records = tuple(self._by_handle.values())
        for record in records:
            self._observe_activity(record.close_cancel, lambda: self._cancel(record.handle.value, expired=False))
        self._observe_activity(
            self._shutdown_request, lambda: self._executor.shutdown(wait=False, cancel_futures=True),
        )

    @staticmethod
    def _activity_evidence(activity):
        return activity.state, id(activity.failure[0]) if activity.failure is not None else None

    @staticmethod
    def _future_evidence(future):
        if not future.done():
            return id(future), "PENDING", None
        if future.cancelled():
            return id(future), "CANCELLED", None
        error = future.exception()
        return id(future), "FAILED" if error is not None else "SUCCEEDED", (
            id(error) if error is not None else None
        )

    def _task_boundary_evidence(self, record):
        def handoff(name, activity):
            return (name, self._activity_evidence(activity),
                    id(activity.result) if activity.result is not None else None,
                    self._activity_evidence(activity.publication))

        return (
            handoff("timer_start", record.timer_start),
            handoff("submit", record.admission),
            ("admission_cleanup", self._activity_evidence(record.admission_cleanup)),
            ("close_cancel", self._activity_evidence(record.close_cancel)),
            *(("retry", id(j.completion), handoff("submit", j.handoff),
               handoff("cancel_registration", j.cancellation_registration),
               self._activity_evidence(j.relay_admission)) for j in record.retries),
            *(("relay", id(r.source), id(r.view), handoff("registration", r.registration))
              for r in record.relays),
        )

    def lifecycle_evidence(self) -> _CoordinatorEvidence:
        reentrant = self._lock.held_by_current_thread()
        activity = self._activity_evidence
        with self._lock:
            admission = "SUCCEEDED" if self._closed else "UNKNOWN"
            shutdown = activity(self._shutdown_request)
            generation = self._closure_generation
            seal = self._relay_seal
            records = tuple(self._by_handle.values())
            histories = tuple(r.provider_history for r in records)
            samples = tuple(
                (
                    (r.handle.value, r.request.request_id, r.runtime_session_id,
                     r.restore_generation, r.admission.state, activity(r.callable),
                     activity(r.expiry)),
                    r.timer, r.timer_cancel_requested, r.execution.value, r.delivery.value,
                    tuple(f for f in (r.admission.result, r.completion) if f is not None),
                    tuple((relay.source, relay.view, activity(relay.activity)) for relay in r.relays),
                    tuple((j.handoff.result, j.completion, activity(j.handoff), activity(j.callable),
                           activity(j.cancellation_callback)) for j in r.retries),
                    activity(r.admission)[1], self._task_boundary_evidence(r),
                )
                for r in records
            )
        # A synchronous completion callback can still own the outer acquisition.
        # Keep recorded identities and defer all live sampling in that case.
        def future(recorded_future):
            if reentrant:
                return id(recorded_future), "UNKNOWN", None
            return self._future_evidence(recorded_future)

        calls = tuple(history.snapshot() for history in histories) if not reentrant else ()
        tasks = tuple(
            _TaskLifecycleEvidence(
                *identity, timer.is_alive() if timer is not None and not reentrant else None,
                timer_cancel, execution, delivery,
                tuple(future(f) for f in futures),
                tuple((id(source), id(view), *state) for source, view, state in callbacks),
                tuple((future(work) if work is not None else None, future(completion),
                       handoff, worker, callback)
                      for work, completion, handoff, worker, callback in retries),
                failure, boundaries,
            )
            for identity, timer, timer_cancel, execution, delivery, futures, callbacks, retries, failure, boundaries in samples
        )
        workers = self._worker_history.observe(self, reentrant)
        if not reentrant:
            observed = []
            for task, record, history, before in zip(tasks, records, histories, calls, strict=True):
                if (history.service is not self._service or history.request is not record.request
                        or history.handle is not record.handle or history.generation != record.restore_generation):
                    observed.append(replace(task, provider_validity="CONFLICT"))
                else:
                    observed.append(replace(
                        task, provider_calls=before,
                        provider_validity="VALID" if history.snapshot() == before else "STALE",
                    ))
            tasks = tuple(observed)
        with self._lock:
            valid = generation == self._closure_generation and not reentrant
            if not reentrant and histories != tuple(r.provider_history for r in self._by_handle.values()):
                valid = False
                tasks = tuple(replace(task, provider_validity="STALE") for task in tasks)
        blockers = self._closure_blockers(tasks, shutdown)
        producer_pending = any(self._task_can_still_produce(task) for task in tasks)
        scope = "SEALED" if seal is not None else "OPEN"
        return _CoordinatorEvidence(
            id(self), admission, shutdown, "UNKNOWN", tasks, scope, generation,
            "VALID" if valid else "UNKNOWN" if reentrant else "STALE",
            "EXCLUDED" if valid and admission == "SUCCEEDED" and seal is not None
            and shutdown[0] == "SUCCEEDED" and not producer_pending else "UNKNOWN",
            "SETTLED" if valid and not blockers else "UNRESOLVED", blockers,
            id(seal) if seal is not None else None, workers,
        )

    def _closure_evidence_current(self, evidence: _CoordinatorEvidence) -> bool:
        with self._lock:
            return (evidence.identity == id(self) and evidence.closure_validity == "VALID"
                    and evidence.closure_generation == self._closure_generation)

    @staticmethod
    def _task_can_still_produce(task):
        timer = task.boundaries[0][1][0]
        submit = task.boundaries[1][1][0]
        return (
            task.execution in {"accepted", "running"}
            or task.callable[0] == "ENTERED" or task.timer[0] == "ENTERED"
            or timer in {"ENTERED", "UNKNOWN"}
            or timer == "SUCCEEDED" and task.timer_alive is not False
            or submit in {"ENTERED", "UNKNOWN"}
            or submit == "SUCCEEDED" and task.futures[0][1] in {"PENDING", "UNKNOWN"}
            or any(
                boundary[0] == "relay" and boundary[3][1][0] != "SUCCEEDED"
                or boundary[0] == "retry" and (
                    boundary[2][1][0] in {"ENTERED", "UNKNOWN"}
                    or boundary[4][0] in {"RESERVED", "ENTERED"}
                )
                for boundary in task.boundaries
            )
            or any(worker[0] == "ENTERED" or work is not None and work[1] in {"PENDING", "UNKNOWN"}
                   for work, _, _, worker, _ in task.retries)
        )

    @staticmethod
    def _closure_blockers(tasks, shutdown):
        blockers = []
        if shutdown[0] != "SUCCEEDED":
            blockers.append("coordinator_close")
        terminal = {"SUCCEEDED", "FAILED", "CANCELLED"}
        for task in tasks:
            timer, submit, cleanup, cancel, *boundaries = task.boundaries
            if (timer[1][0] not in {"NOT_ENTERED", "SUCCEEDED"}
                    or timer[1][0] == "SUCCEEDED" and task.timer_alive is not False
                    or task.timer[0] not in {"NOT_ENTERED", "SUCCEEDED"}):
                blockers.append(f"{task.handle}:timer")
            if (submit[1][0] not in {"NOT_ENTERED", "SUCCEEDED"}
                    or submit[1][0] == "SUCCEEDED" and submit[3][0] != "SUCCEEDED"
                    or cleanup[1][0] not in {"NOT_ENTERED", "SUCCEEDED"}
                    or cancel[1][0] != "SUCCEEDED"
                    or task.execution in {"accepted", "running"}
                    or task.delivery in {"pending", "retryable"}
                    or any(future[1] not in terminal for future in task.futures)
                    or submit[1][0] == "SUCCEEDED" and not (
                        task.callable[0] in {"SUCCEEDED", "FAILED"}
                        or task.futures[0][1] == "CANCELLED" and task.callable[0] == "NOT_ENTERED"
                    )):
                blockers.append(f"{task.handle}:task")
            for _, _, state, _ in task.callbacks:
                if state != "SUCCEEDED":
                    blockers.append(f"{task.handle}:relay_callback")
            for boundary in boundaries:
                if boundary[0] == "relay" and boundary[3][1][0] != "SUCCEEDED":
                    blockers.append(f"{task.handle}:relay_registration")
                if boundary[0] == "retry" and (
                    boundary[4][0] != "SUCCEEDED"
                    or boundary[2][1][0] != "NOT_ENTERED" and (
                        boundary[2][3][0] != "SUCCEEDED" or boundary[3][1][0] != "SUCCEEDED"
                    )
                ):
                    blockers.append(f"{task.handle}:retry_registration")
            for work, completion, handoff, worker, callback in task.retries:
                if (completion[1] not in terminal or handoff[0] not in {"NOT_ENTERED", "SUCCEEDED"}
                        or handoff[0] == "SUCCEEDED" and (
                            work is None or work[1] not in terminal or callback[0] != "SUCCEEDED"
                            or not (worker[0] in {"SUCCEEDED", "FAILED"}
                                    or work[1] == "CANCELLED" and worker[0] == "NOT_ENTERED")
                        )):
                    blockers.append(f"{task.handle}:retry")
        return tuple(blockers)

    def _record(self, handle: PlayerInputTaskHandle) -> _TaskRecord:
        if not isinstance(handle, PlayerInputTaskHandle):
            raise TypeError("PlayerInputTaskHandle required")
        with self._lock:
            record = self._by_handle.get(handle.value)
        if record is None:
            raise KeyError("unknown player input task handle")
        return record

    def _runtime_binding_is_current(self, record: _TaskRecord) -> bool:
        return (
            self._fence.session_id == record.runtime_session_id
            and self._fence.restore_generation == record.restore_generation
            and not self._fence.frozen
            and not self._fence.retired
        )

    @staticmethod
    def _snapshot(record: _TaskRecord) -> PlayerInputTaskSnapshot:
        return PlayerInputTaskSnapshot(
            record.request.request_id, record.execution, record.delivery,
            record.outcome_status, record.recovery_code,
        )
