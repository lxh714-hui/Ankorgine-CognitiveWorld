"""Process-local creation evidence; grants no execution or cleanup authority."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from threading import RLock, local
from uuid import uuid4


_current_creation = ContextVar("cw_creation_custody", default=None)
_RELAY_SEAL_ISSUER_INSTALLATION = object()


def _creation_relay_seal_origin(coordinator):
    attempt = _current_creation.get()
    if attempt is None or attempt._relay_seal_issuer is None:
        return None
    with attempt._lock:
        construction = attempt._construction.get("task_coordinator")
        if (construction is None or construction.resource is not coordinator
                or construction.initialization != "ENTERED_PENDING"
                or attempt._resources.get("task_coordinator") is not coordinator):
            return None
        gateway, active_request = attempt._relay_seal_issuer
        return gateway, attempt, active_request


@dataclass(frozen=True)
class CreationFailure:
    error: BaseException
    traceback: object
    boundary: str | None = None
    kind: str | None = None


@dataclass
class _ConstructionEvidence:
    resource: object = None
    state: str = "ENTERED_PENDING"
    failure: CreationFailure | None = None
    allocation: str = "UNKNOWN"
    factory_return: str = "UNKNOWN"
    initialization: str = "UNKNOWN"
    role_publication: str = "NOT_ENTERED"
    initialization_event_failure: CreationFailure | None = None
    recording_failures: list[CreationFailure] = field(default_factory=list)


@dataclass(frozen=True)
class _AttemptClosureEvidence:
    generation: int
    resources: tuple
    construction: tuple
    future_id: int | None
    worker_started: bool
    main_finished: bool
    producers_excluded: bool
    coverage_gaps: tuple[str, ...]
    result_id: int | None
    adopted: bool


class _AttemptLock:
    # The original recursive lock, with a thread-local guard for diagnostics
    # entered from inside *any* Attempt. Never acquire the Gateway in that case.
    _observing = local()

    def __init__(self):
        self._lock = RLock()

    @classmethod
    def observation_blocked(cls):
        return getattr(cls._observing, "depth", 0) != 0

    def _is_owned(self):
        return self._lock._is_owned()

    def acquire(self, *args, **kwargs):
        if not self._lock.acquire(*args, **kwargs):
            return False
        self._observing.depth = getattr(self._observing, "depth", 0) + 1
        return True

    def release(self):
        self._lock.release()
        self._observing.depth -= 1

    __enter__ = acquire

    def __exit__(self, *_):
        self.release()


@dataclass(frozen=True)
class _AttemptFacts:
    closure: _AttemptClosureEvidence
    events: tuple
    failures: tuple
    resource_events: tuple
    callback_finished: bool
    worker_exited: bool
    observer_failures: tuple
    history_id: int | None
    construction_failures: tuple


class CreationAttempt:
    """Gateway-owned exact custody, independent of its foreground Future."""

    def __init__(self, owner_id, request, *, _relay_seal_issuer=None, _relay_seal_installation=None):
        if _relay_seal_issuer is not None and _relay_seal_installation is not _RELAY_SEAL_ISSUER_INSTALLATION:
            raise PermissionError("relay seal issuer requires trusted Gateway composition")
        self._relay_seal_issuer = _relay_seal_issuer
        self._attempt_id = "creation:" + uuid4().hex
        self._owner_id = owner_id
        self._request = tuple(request)
        self._lock = _AttemptLock()
        self._observer_failures = []
        self._resources = {}
        self._failures = []
        self._worker_exited = False
        self._result = None
        self._adopted = False
        self._future = None
        self._events = []
        self._closure_generation = 0
        self._resource_events = {}
        self._construction = {}
        self._callback_finished = False
        self._main_finished = False
        self._worker_started = False
        self._scheduler_history = None
        self.note("responsibility_acquired")

    @property
    def attempt_id(self):
        return self._attempt_id

    @property
    def owner_id(self):
        return self._owner_id

    @property
    def request(self):
        return self._request

    def retain(self, role, resource):
        with self._lock:
            prior = self._resources.get(role)
            if prior is not None and prior is not resource:
                raise PermissionError("creation resource identity cannot be replaced")
            self._resources[role] = resource
            if role not in self._resource_events:
                self._resource_events[role] = [("acquired", None)]
                self.note("resource_acquired", (role, resource))
        return resource

    def note(self, fact, detail=None):
        """Ordered observations, not inferred lifecycle states or permissions."""
        with self._lock:
            self._closure_generation += 1
            self._events.append((fact, detail))

    @property
    def execution_evidence(self):
        with self._lock:
            return tuple(self._events)

    def local_closure_evidence(self):
        """Capture Attempt-owned producer and coverage facts together."""
        with self._lock:
            resources = tuple((role, id(resource)) for role, resource in self._resources.items())
            construction = tuple(
                (role, id(item.resource) if item.resource is not None else None, item.state,
                 item.allocation, item.factory_return, item.initialization, item.role_publication,
                 id(item.failure.error) if item.failure is not None else None,
                 tuple(id(failure.error) for failure in item.recording_failures))
                for role, item in self._construction.items()
            )
            coverage_gaps = tuple(
                role for role, item in self._construction.items()
                if (item.resource is None or self._resources.get(role) is not item.resource
                    or item.state != "RETURNED" or item.initialization == "RAISED_UNKNOWN"
                    or role in {"session", "task_coordinator"} and item.initialization == "UNKNOWN"
                    and not any(fact == "initialized" for fact, _ in self._resource_events.get(role, ())))
            )
            if any(fact == "callback_failed" for fact, _ in self._events):
                coverage_gaps += ("worker_completion_callback",)
            excluded = self._worker_exited and self._callback_finished
            return _AttemptClosureEvidence(
                self._closure_generation, resources, construction,
                id(self._future) if self._future is not None else None,
                self._worker_started, self._main_finished, excluded, coverage_gaps,
                id(self._result) if self._result is not None else None, self._adopted,
            )

    @property
    def continuing_bearer(self):
        # No C03 transfer is implemented by creation custody.
        return self._owner_id

    def resource_effect(self, role, fact, detail=None):
        with self._lock:
            if role not in self._resources:
                raise KeyError(role)
            self._resource_events[role].append((fact, detail))
            self.note("resource_effect", (role, fact, detail))

    @property
    def resource_evidence(self):
        with self._lock:
            return tuple((role, obj, tuple(self._resource_events.get(role, ())))
                         for role, obj in self._resources.items())

    def _retain_scheduler_history(self, session, runtime, history):
        with self._lock:
            if self._resources.get("session") is session and self._resources.get("runtime") is runtime:
                self._scheduler_history = history

    def scheduler_history(self):
        """Read the Scheduler-issued history held by this Attempt."""
        with self._lock:
            return self._scheduler_history

    @property
    def construction_evidence(self):
        with self._lock:
            return tuple(
                (role, record.resource if record.resource is not None else self._resources.get(role),
                 record.state, record.failure)
                for role, record in self._construction.items()
            )

    @property
    def construction_stages(self):
        with self._lock:
            return tuple(
                (role, record.resource, record.allocation, record.factory_return,
                 record.initialization, record.role_publication)
                for role, record in self._construction.items()
            )

    @property
    def construction_publication_failures(self):
        with self._lock:
            return tuple(
                (role, record.resource, record.initialization_event_failure,
                 tuple(record.recording_failures))
                for role, record in self._construction.items()
                if record.initialization_event_failure is not None or record.recording_failures
            )

    def submission_accepted(self, future):
        with self._lock:
            if self._future is not None:
                raise PermissionError("submission identity is immutable")
            self._future = future
            self.note("submission_accepted", future)

    @property
    def submitted_future(self):
        with self._lock:
            return self._future

    def cancel(self):
        self.note("cancellation_requested")
        with self._lock:
            future = self._future
        if future is None:
            self.note("cancellation_unknown")
            return False
        accepted = future.cancel()
        self.note("cancellation_accepted" if accepted else "cancellation_not_accepted")
        return accepted

    @property
    def resources(self):
        with self._lock:
            return tuple(self._resources.items())

    @property
    def failures(self):
        with self._lock:
            return tuple(self._failures)

    def failed(self, error):
        with self._lock:
            if not any(item.error is error for item in self._failures):
                self._closure_generation += 1
                self._failures.append(CreationFailure(error, error.__traceback__))

    def returned(self, result):
        self.retain("session", result)
        with self._lock:
            self._result = result
            self.note("result_produced", result)

    def adopted(self, result):
        with self._lock:
            if self._result is not result:
                raise PermissionError("adoption does not match exact creation result")
            self._adopted = True
            self.note("result_adopted", result)

    def rejected(self, result):
        with self._lock:
            if self._result is not result:
                raise PermissionError("rejection does not match exact creation result")
            self.note("result_rejected", result)

    def _conclusion_facts(self):
        # Project identities only. Neither live objects nor traceback frames
        # become part of the caller's immutable diagnostic.
        if not self._lock.acquire(blocking=False):
            return None
        try:
            def failure(item):
                return item.boundary, id(item.error), id(item.traceback)
            return _AttemptFacts(
                self.local_closure_evidence(),
                tuple((name, id(detail) if detail is not None else None)
                      for name, detail in self._events),
                tuple(failure(item) for item in self._failures),
                tuple((role, tuple((name, id(value)) for name, value in events))
                      for role, events in self._resource_events.items()),
                self._callback_finished, self._worker_exited,
                tuple(failure(item) for item in self._observer_failures),
                id(self._scheduler_history) if self._scheduler_history is not None else None,
                tuple((role, failure(item)) for role, record in self._construction.items()
                      for item in (record.failure, record.initialization_event_failure,
                                   *record.recording_failures) if item is not None),
            )
        finally:
            self._lock.release()

    def worker_exited(self, future):
        try:
            self._observe_completion(future)
        except BaseException as error:
            # A failed start/final marker can bypass the existing body handler.
            # Retain independently without changing the existing blocker list.
            with self._lock:
                if future is self._future:
                    self._observer_failures.append(
                        CreationFailure(error, error.__traceback__, "completion_observer"))
            raise

    def _observe_completion(self, future):
        # This observer is registered on the exact executor submission. A done
        # Future alone never supplies the missing execution-body exit evidence.
        with self._lock:
            if future is not self._future:
                raise PermissionError("completion does not match submission")
            self.note("callback_started", future)
        try:
            with self._lock:
                self.note("future_completed", future)
                if self._worker_started and self._main_finished:
                    self._worker_exited = True
                    self.note("worker_callable_exited")
                elif future.cancelled() and not self._worker_started:
                    self._worker_exited = True
                    self.note("worker_confirmed_not_started")
                else:
                    self.note("worker_exit_unknown")
                    self.note("result_unknown", future)
            if not future.cancelled():
                error = future.exception()
                if error is not None:
                    with self._lock:
                        if not any(item.error is error for item in self._failures):
                            self.failed(error)
        except BaseException as error:
            self.failed(error)
            self.note("callback_failed", error)
            raise
        finally:
            with self._lock:
                self._callback_finished = True
                self.note("callback_finished", future)

    @property
    def release_blockers(self):
        with self._lock:
            blockers = []
            if not self._worker_exited:
                blockers.append("creation_execution_not_terminated")
            if self._future is not None and not self._callback_finished:
                blockers.append("completion_callback_not_finished")
            # Observed effects are not release authorization. In particular,
            # a subscription's detach proof cannot release its Runtime/Slot or
            # the enclosing R02 responsibility. Full F0 remains fail-closed.
            if self._resources:
                blockers.append("resource_disposition_unproven")
            if self._failures:
                blockers.append("failure_reconciliation_unproven")
            if self._result is not None and not self._adopted:
                blockers.append("unadopted_result")
            return tuple(blockers)

    @contextmanager
    def execution(self):
        token = _current_creation.set(self)
        with self._lock:
            self._worker_started = True
            self.note("worker_started")
            self.note("main_execution_started")
        construction = None
        try:
            yield
        except BaseException as error:
            construction = _construction_with_failure(self, error)
            if construction is None:
                self.failed(error)
            else:
                _record_after_construction_failure(
                    self, construction, self.failed, error, boundary="attempt.execution.failure",
                )
            raise
        finally:
            _current_creation.reset(token)
            with self._lock:
                self._main_finished = True
                if construction is None:
                    self.note("main_execution_finished")
                else:
                    _record_after_construction_failure(
                        self, construction, self.note, "main_execution_finished",
                        boundary="attempt.execution.finish",
                    )


def _creation_attempt_for_session(session, runtime):
    attempt = _current_creation.get()
    if attempt is not None:
        with attempt._lock:
            if (attempt._resources.get("session") is session
                    and attempt._resources.get("runtime") is runtime):
                return attempt
    return None


def retain_creation_resource(role, resource):
    attempt = _current_creation.get()
    if attempt is not None:
        with attempt._lock:
            construction = attempt._construction.get(role)
            if construction is not None and construction.state == "ENTERED_PENDING":
                # Allocation/return precedes publication of the resource role.
                if construction.resource is None:
                    construction.resource = resource
                attempt._closure_generation += 1
                construction.role_publication = "ENTERED_PENDING"
            else:
                construction = None
        try:
            attempt.retain(role, resource)
        except BaseException:
            if construction is not None:
                with attempt._lock:
                    attempt._closure_generation += 1
                    construction.role_publication = "RAISED_UNKNOWN"
            raise
        if construction is not None:
            with attempt._lock:
                attempt._closure_generation += 1
                construction.role_publication = "RETURNED"
    return resource


def creation_resource_effect(role, fact, detail=None):
    attempt = _current_creation.get()
    if attempt is not None:
        attempt.resource_effect(role, fact, detail)


def construct_creation_resource(role, cls, *args, **kwargs):
    """Pure-Python Host assembly: custody precedes constructor side effects.

    Restricted to Host's ordinary object constructors, never Slot/Runtime
    initialization authority or an alternative factory for sealed resources.
    """
    with creation_construction(role, acquisition="allocation") as record:
        attempt = _current_creation.get()
        resource = object.__new__(cls)
        _record_construction_stage(role, "allocation", "RETURNED", resource)
        retain_creation_resource(role, resource)
        _record_construction_stage(role, "initialization", "ENTERED_PENDING")
        try:
            cls.__init__(resource, *args, **kwargs)
        except BaseException as error:
            if record is not None:
                with attempt._lock:
                    attempt._closure_generation += 1
                    record.failure = CreationFailure(error, error.__traceback__)
                _record_after_construction_failure(
                    attempt, record, _record_construction_stage, role, "initialization", "RAISED_UNKNOWN",
                    boundary="construction.initialization",
                )
                # The initializer itself raised even if publishing that fact failed.
                with attempt._lock:
                    attempt._closure_generation += 1
                    record.initialization = "RAISED_UNKNOWN"
                _record_after_construction_failure(
                    attempt, record, record_creation_failure, error, boundary="construction.failure",
                )
            _record_after_construction_failure(
                attempt, record, _retain_constructed_children, role, resource,
                boundary="construction.child_retention",
            )
            raise
        else:
            _record_construction_stage(role, "initialization", "RETURNED")
            _retain_constructed_children(role, resource)
        try:
            creation_resource_effect(role, "initialized")
        except BaseException as error:
            if record is not None:
                with attempt._lock:
                    failure = CreationFailure(error, error.__traceback__)
                    attempt._closure_generation += 1
                    record.initialization_event_failure = failure
                    record.failure = failure
            raise
        return resource


def _construction_with_failure(attempt, error):
    if attempt is None:
        return None
    with attempt._lock:
        return next(
            (record for record in attempt._construction.values()
             if record.failure is not None and record.failure.error is error),
            None,
        )


def _retain_secondary_failure(attempt, record, secondary, boundary, kind="recording"):
    # Independent of the publication callback, which may be the failing recorder.
    if record is not None and secondary is not record.failure.error:
        with attempt._lock:
            attempt._closure_generation += 1
            record.recording_failures.append(
                CreationFailure(secondary, secondary.__traceback__, boundary, kind),
            )


def _record_after_construction_failure(attempt, record, publish, *args, boundary):
    try:
        publish(*args)
    except BaseException as secondary:
        _retain_secondary_failure(attempt, record, secondary, boundary)


def record_host_construction_failure(error, recorder):
    """Publish the Host observation without replacing an already captured primary."""
    attempt = _current_creation.get()
    record = _construction_with_failure(attempt, error)
    if record is None:
        recorder(error)
    else:
        _record_after_construction_failure(attempt, record, recorder, error, boundary="host.failure")
    return record is not None


def _retain_constructed_children(role, resource):
    if role == "task_coordinator" and hasattr(resource, "_executor"):
        retain_creation_resource("task_executor", resource._executor)
    if role == "player_service" and hasattr(resource, "presentation"):
        retain_creation_resource("service_presentation", resource.presentation)


def _record_construction_stage(role, stage, state, resource=None):
    attempt = _current_creation.get()
    if attempt is not None:
        with attempt._lock:
            record = attempt._construction[role]
            if resource is not None:
                record.resource = resource
            attempt._closure_generation += 1
            setattr(record, stage, state)


@contextmanager
def creation_construction(role, *, acquisition=None):
    """Keep coverage evidence even if an exact object was never returned."""
    attempt = _current_creation.get()
    if attempt is None:
        yield
        return
    record = _ConstructionEvidence()
    if acquisition == "allocation":
        record.allocation = "ENTERED_PENDING"
        record.factory_return = "NOT_ENTERED"
        record.initialization = "NOT_ENTERED"
    elif acquisition == "factory_return":
        record.allocation = "UNKNOWN"
        record.factory_return = "ENTERED_PENDING"
    with attempt._lock:
        attempt._closure_generation += 1
        attempt._construction[role] = record
    try:
        yield record
    except BaseException as error:
        with attempt._lock:
            attempt._closure_generation += 1
            record.state = "RAISED_UNKNOWN"
            if acquisition is not None and getattr(record, acquisition) == "ENTERED_PENDING":
                setattr(record, acquisition, "RAISED_UNKNOWN")
            if record.failure is None:
                record.failure = CreationFailure(error, error.__traceback__)
        raise
    else:
        with attempt._lock:
            attempt._closure_generation += 1
            record.state = "RETURNED"


def acquire_creation_resource(role, factory, *args, **kwargs):
    """Record entry before an ordinary factory call, preserving its calling convention."""
    with creation_construction(role, acquisition="factory_return"):
        resource = factory(*args, **kwargs)
        _record_construction_stage(role, "factory_return", "RETURNED", resource)
        return retain_creation_resource(role, resource)


def record_creation_failure(error):
    attempt = _current_creation.get()
    if attempt is not None:
        with attempt._lock:
            if not any(item.error is error for item in attempt._failures):
                attempt.failed(error)


@contextmanager
def creation_disposal_evidence(role, executor, operation, *, primary=None):
    """Observe an existing authorized call; never grant disposal authority.

    Returning from close/freeze is deliberately not Disposal Confirmed.
    Resource-specific termination proof is still required for F0.
    """
    attempt = _current_creation.get()
    record = _construction_with_failure(attempt, primary)
    boundary = f"host.{role}.{operation}"
    if attempt is not None:
        try:
            attempt.resource_effect(role, "disposal_attempted", (executor, operation))
        except BaseException as error:
            _retain_secondary_failure(attempt, record, error, f"{boundary}.entry")
            raise
    try:
        yield
    except BaseException as error:
        if record is None:
            record_creation_failure(error)
            if attempt is not None:
                try:
                    attempt.resource_effect(role, "disposal_failed", CreationFailure(error, error.__traceback__))
                except Exception as evidence_error:
                    record_creation_failure(evidence_error)
        else:
            _retain_secondary_failure(attempt, record, error, f"{boundary}.effect", kind="cleanup")
            _record_after_construction_failure(
                attempt, record, record_creation_failure, error, boundary=f"{boundary}.record_failure",
            )
            _record_after_construction_failure(
                attempt, record, attempt.resource_effect,
                role, "disposal_failed", CreationFailure(error, error.__traceback__),
                boundary=f"{boundary}.publish_failure",
            )
        raise
    else:
        if attempt is not None:
            try:
                attempt.resource_effect(role, "disposal_unknown", (executor, operation, "call_returned"))
            except BaseException as error:
                _retain_secondary_failure(attempt, record, error, f"{boundary}.publish_return")
                raise
