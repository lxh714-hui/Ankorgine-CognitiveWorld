"""One bounded synthetic inference per local provider/model; no Runtime access."""

from __future__ import annotations

from concurrent.futures import Future
from dataclasses import dataclass, field, replace
import json
import os
from threading import RLock, Thread, local
from types import TracebackType
from uuid import uuid4

from cognitive_world.dialogue.ollama import _LocalCallEvidence, _LocalProviderCall, _post_loopback_json
from cognitive_world.player.input_understanding import OllamaPlayerInputUnderstandingProvider
from cognitive_world.runtime.creation_custody import CreationAttempt


@dataclass(frozen=True)
class ModelWarmupStatus:
    state: str
    error_code: str | None = None


@dataclass(frozen=True)
class _WarmupJobEvidence:
    job_id: str | None
    future_id: int
    registration: str
    thread_start: str
    worker_entry: str
    body_exit: str
    future_state: str
    future_outcome: str
    thread_termination: str
    failure_ids: tuple[int, ...]
    provider_termination: str = "UNKNOWN"
    responsibility_release: str = "UNKNOWN"
    thread_id: int | None = None


@dataclass(frozen=True)
class _WarmupViewEvidence:
    view_id: str
    closed: bool
    start_reserved: bool
    current_job_id: int | None
    detaches: tuple[tuple[int, int | None, str, int | None], ...]
    jobs: tuple[_WarmupJobEvidence, ...]
    detach_claim_failure_id: int | None
    history: _WarmupHistoryEvidence
    view_validity: str = "VALID"


def _record_job_failure(job, error):
    with job.warmup_evidence_lock:
        job.warmup_failures.append((error, error.__traceback__))


def _observe_job(job, *, sample=True):
    lock = getattr(job, "warmup_evidence_lock", None)
    if lock is None:
        return _WarmupJobEvidence(getattr(job, "warmup_job_id", None), id(job),
                                  *("UNKNOWN",) * 7, ())
    with lock:
        started = job.warmup_worker_started
        exited = job.warmup_body_finished
        start = job.warmup_thread_start
        worker = job.warmup_worker
        failures = tuple(id(error) for error, _ in job.warmup_failures)
    future_state = outcome = termination = "UNKNOWN"
    if sample and not _LOCK.owned():
        try:
            future_state, outcome, termination = _sample_job(job, started, exited, worker)
        except Exception:
            # An unavailable sample cannot erase the exact recorded Job.
            pass
    with lock:
        stable = (
            started == job.warmup_worker_started and exited == job.warmup_body_finished
            and start == job.warmup_thread_start and worker is job.warmup_worker
            and failures == tuple(id(error) for error, _ in job.warmup_failures)
        )
    if not stable:
        future_state = outcome = termination = "UNKNOWN"
    # Once start has entered, a worker may be waiting to publish its marker
    # under this owner lock, even when Thread.start() raised.
    no_worker_marker = "NOT_ENTERED" if start == "NOT_ENTERED" else "UNKNOWN"
    return _WarmupJobEvidence(
        job.warmup_job_id, id(job), "SUCCEEDED", start,
        "ENTERED" if started else no_worker_marker,
        "SUCCEEDED" if exited else "PENDING" if started else no_worker_marker,
        future_state, outcome, termination, failures,
        thread_id=id(worker) if worker is not None else None,
    )


def _sample_job(job, started, exited, worker):
    future_state, outcome = "PENDING", "UNKNOWN"
    if job.done():
        future_state = "SUCCEEDED"
        if job.cancelled():
            outcome = "CANCELLED"
        elif job.exception() is not None:
            outcome = "FAILED"
        else:
            outcome = job.result().state
    termination = "UNKNOWN"
    if started and exited and worker is not None and not worker.is_alive():
        termination = "SUCCEEDED"
    return future_state, outcome, termination


class ModelNotReady(RuntimeError):
    def __init__(self, state: str):
        super().__init__(state)
        self.state = state


class _OwnerLock:
    """Track recursive ownership at synchronous callback boundaries."""

    def __init__(self):
        self._lock = RLock()
        self._owner = local()

    def owned(self):
        return getattr(self._owner, "depth", 0) > 0

    def __enter__(self):
        self._lock.acquire()
        self._owner.depth = getattr(self._owner, "depth", 0) + 1

    def __exit__(self, *_):
        depth = getattr(self._owner, "depth", 0)
        if not depth:
            raise RuntimeError("unowned Warmup lock")
        self._lock.release()
        self._owner.depth = depth - 1


@dataclass(eq=False)
class _SettlementCall:
    kind: str
    state: str = "NOT_ENTERED"
    failure: tuple[BaseException, TracebackType | None] | None = None
    publication: str = "NOT_ENTERED"
    publication_failure: tuple[BaseException, TracebackType | None] | None = None


@dataclass
class _Admission:
    admission_id: str
    initiating_view: str
    key: tuple[str, str, str]
    future: Future | None = None
    thread: Thread | None = None
    allocation: str = "NOT_ENTERED"
    slot_publication: str = "NOT_ENTERED"
    thread_construction: str = "NOT_ENTERED"
    thread_start: str = "NOT_ENTERED"
    view_binding: str = "NOT_ENTERED"
    provider_factory: str = "NOT_ENTERED"
    provider: object = None
    local_call: _LocalProviderCall | None = None
    detached: bool = False
    primary: tuple[str, BaseException, TracebackType | None] | None = None
    secondary: list[tuple[str, BaseException, TracebackType | None]] = field(default_factory=list)
    settlements: list[_SettlementCall] = field(default_factory=list)
    failed_settlement_publications: list[_SettlementCall] = field(default_factory=list)
    startup_settlement: _SettlementCall = field(default_factory=lambda: _SettlementCall("startup_exception"))


@dataclass(frozen=True)
class _AdmissionEvidence:
    admission_id: str
    initiating_view: str
    key: tuple[str, str, str]
    future_id: int | None
    thread_id: int | None
    job: _WarmupJobEvidence | None
    allocation: str
    slot_publication: str
    thread_construction: str
    thread_start: str
    view_binding: str
    provider_factory: str
    provider_id: int | None
    primary: tuple[str, int, int | None] | None
    secondary: tuple[tuple[str, int, int | None], ...]
    settlements: tuple[tuple[str, str, int | None], ...]
    settlement_publications: tuple[tuple[str, str, bool, int | None, int | None], ...]
    validity: str
    producer: str = "shared_warmup"
    callback_registration: str = "NO_WARMUP_REGISTRATION"
    callback_settlement: str = "UNKNOWN"
    local_call: _LocalCallEvidence | None = None
    provider_ownership: str = "UNKNOWN"
    provider_termination: str = "UNKNOWN"
    responsibility_release: str = "UNKNOWN"


@dataclass(frozen=True)
class _WarmupHistoryEvidence:
    admissions: tuple[_AdmissionEvidence, ...]
    coverage: str
    unregistered_future_ids: tuple[int, ...] = ()


# The shared Warmup producer owns membership and the facts of its admitted Jobs.
# View operations have separate locks, which are never required to read history.
_LOCK = _OwnerLock()
_JOBS: dict[tuple[str, str, str], Future[ModelWarmupStatus]] = {}
_ADMISSIONS: list[_Admission] = []


def _reserve_admission(view_id, key):
    admission = _Admission("warmup-admission:" + uuid4().hex, view_id, key)
    _ADMISSIONS.append(admission)
    return admission


def _remember_failure(admission, boundary, error):
    evidence = (boundary, error, error.__traceback__)
    with _LOCK:
        if admission.primary is None:
            admission.primary = evidence
        elif admission.primary[1] is not error and not any(item[1] is error for item in admission.secondary):
            admission.secondary.append(evidence)


def _publish_settlement_entry(admission, call):
    admission.settlements.append(call)


def _settle_job(job, kind, value):
    admission = job.warmup_admission
    with _LOCK:
        # The startup-failure path already has an owner-held record to publish.
        call = admission.startup_settlement if kind == "startup_exception" else _SettlementCall(kind)
        call.publication = "ENTERED"
        try:
            _publish_settlement_entry(admission, call)
        except BaseException as error:
            call.publication = "RAISED_UNKNOWN"
            call.publication_failure = (error, error.__traceback__)
            # This owner-held path is independent of the attempted publication.
            # A partially published call still has no Future entry.
            admission.failed_settlement_publications.append(call)
            _remember_failure(admission, "settlement_entry_recording", error)
            return
        call.publication = "RETURNED"
        call.state = "ENTERED"
    try:
        if kind == "result":
            job.set_result(value)
        else:
            job.set_exception(value)
    except BaseException as error:
        with _LOCK:
            call.state = "RAISED_UNKNOWN"
            call.failure = (error, error.__traceback__)
        _remember_failure(admission, "future_settlement", error)
        raise
    else:
        with _LOCK:
            call.state = "RETURNED"


def _note_job_failure(job, boundary, error):
    admission = job.warmup_admission
    _remember_failure(admission, boundary, error)
    try:
        _record_job_failure(job, error)
    except BaseException as recording_error:
        _remember_failure(admission, "job_failure_recording", recording_error)


def _admission_evidence(record):
    job = record.future
    # Only a fully installed Job has owner-local worker facts.
    evidence = _observe_job(job, sample=False) if getattr(job, "warmup_admission", None) is record else None

    def failure(entry):
        boundary, error, traceback = entry
        return boundary, id(error), id(traceback) if traceback is not None else None

    calls = (*record.settlements, *(call for call in record.failed_settlement_publications
                                    if call not in record.settlements))

    def publication(call):
        error, traceback = call.publication_failure or (None, None)
        return (call.kind, call.publication, call in record.settlements,
                id(error) if error is not None else None, id(traceback) if traceback is not None else None)

    return _AdmissionEvidence(
        record.admission_id, record.initiating_view, record.key,
        id(job) if job is not None else None, id(record.thread) if record.thread is not None else None,
        evidence, record.allocation, record.slot_publication, record.thread_construction,
        record.thread_start, record.view_binding, record.provider_factory,
        id(record.provider) if record.provider is not None else None,
        failure(record.primary) if record.primary is not None else None,
        tuple(failure(entry) for entry in record.secondary),
        tuple((call.kind, call.state, id(call.failure[0]) if call.failure else None) for call in calls),
        tuple(publication(call) for call in calls),
        "VALID",
        local_call=record.local_call.snapshot() if record.local_call is not None else None,
    )


def _observe_history(*, sample, view_jobs=()):
    with _LOCK:
        records = tuple(_ADMISSIONS)
        slots = tuple(_JOBS.items())
        captured = tuple((record, record.future, _admission_evidence(record)) for record in records)
        admitted = {id(job) for _, job, _ in captured if job is not None}
        unregistered = tuple(dict.fromkeys(
            id(job) for job in (*view_jobs, *(job for _, job in slots)) if id(job) not in admitted
        ))
    if not sample:
        return _WarmupHistoryEvidence(
            tuple(replace(item, validity="UNKNOWN") for _, _, item in captured), "UNKNOWN", unregistered,
        )
    observed = tuple(_observe_job(job) if item.job is not None else None for _, job, item in captured)
    with _LOCK:
        current = (len(_ADMISSIONS) == len(records)
                   and all(old is new for old, new in zip(records, _ADMISSIONS))
                   and len(_JOBS) == len(slots)
                   and all(_JOBS.get(key) is job for key, job in slots))
        entries = []
        for (record, _, item), job in zip(captured, observed):
            stable = item == _admission_evidence(record)
            entries.append(replace(item, job=job if stable else item.job, validity="VALID" if stable else "STALE"))
    if not current or any(item.validity == "STALE" for item in entries):
        coverage = "STALE"
    else:
        coverage = "UNKNOWN" if unregistered else "VALID"
    return _WarmupHistoryEvidence(tuple(entries), coverage, unregistered)
_SETTINGS = ("COGNITIVEWORLD_INPUT_UNDERSTANDING_PROVIDER", "COGNITIVEWORLD_OLLAMA_MODEL",
             "COGNITIVEWORLD_OLLAMA_BASE_URL", "COGNITIVEWORLD_INPUT_UNDERSTANDING_TIMEOUT")


class WarmupSubscription:
    """One attempt's association; detach never cancels shared inference."""

    def __init__(self, attempt, job):
        self.subscription_id = "warmup-subscription:" + uuid4().hex
        self.attempt_id = attempt.attempt_id
        self.job_id = job.warmup_job_id
        self.future = job
        self._detached = False
        self._readiness_adopted = None

    @property
    def detached(self):
        return self._detached

    @property
    def readiness_adopted(self):
        return self._readiness_adopted

    def detach(self):
        self._detached = True


def _run_job(factory, future):
    with future.warmup_evidence_lock:
        future.warmup_worker_started = True
    try:
        _infer(factory, future)
    except BaseException as error:
        admission = future.warmup_admission
        _note_job_failure(future, "worker", error)
        try:
            if not future.done():
                _settle_job(future, "exception", error)
        except BaseException as settlement_error:
            _remember_failure(admission, "worker_failure_settlement", settlement_error)
    finally:
        # Body evidence only: not a claim of provider cancellation or full R07
        # termination, and not a thread-join substitute.
        with future.warmup_evidence_lock:
            future.warmup_body_finished = True


def _infer(factory, future):
    if not future.set_running_or_notify_cancel():
        return
    admission = future.warmup_admission
    try:
        with _LOCK:
            admission.provider_factory = "ENTERED"
        try:
            provider = factory()
        except BaseException:
            with _LOCK:
                admission.provider_factory = "RAISED_UNKNOWN"
            raise
        with _LOCK:
            admission.provider = provider
            admission.provider_factory = "RETURNED"
        body = json.dumps({
            "model": provider.model,
            "messages": [{"role": "user", "content": "Reply with OK."}],
            "temperature": 0, "max_tokens": 8, "stream": False,
        }).encode("utf-8")

        def is_late():
            with _LOCK:
                return admission.detached or _JOBS.get(admission.key) is not future

        with _LOCK:
            call = admission.local_call = _LocalProviderCall(
                (admission.admission_id, admission.initiating_view, id(future)),
                1, "warmup", provider, _LOCK, is_late,
            )

        def infer():
            payload = _post_loopback_json(
                provider.base_url, body, timeout_seconds=provider.timeout_seconds,
                maximum_bytes=8000, _call=call,
            )
            message = json.loads(payload.decode("utf-8"))["choices"][0]
            if (not isinstance(message["message"]["content"], str)
                    or not message["message"]["content"].strip()
                    or message.get("finish_reason") not in {"stop", "length"}):
                raise ValueError("inference did not complete")

        call.invoke(infer)
        # Neither content nor the response envelope leaves this worker.
        result = ModelWarmupStatus("ready")
    except TimeoutError as error:
        _note_job_failure(future, "inference", error)
        result = ModelWarmupStatus("failed", "timeout")
    except (ConnectionError, OSError) as error:
        _note_job_failure(future, "inference", error)
        result = ModelWarmupStatus("failed", "unreachable")
    except Exception as error:
        _note_job_failure(future, "inference", error)
        result = ModelWarmupStatus("failed", "configuration_or_response_invalid")
    _settle_job(future, "result", result)


@dataclass
class _DetachItem:
    subscription: WarmupSubscription
    subscription_id: str
    attempt_id: str
    attempt: CreationAttempt | None
    observed_attempt: CreationAttempt | None = None
    invocation: str = "unentered"
    effect: str = "unobserved"
    evidence: str = "not_invoked"


@dataclass
class _DetachOperation:
    view_id: str
    scope: int
    job: Future | None
    key: tuple[str, str, str] | None
    items: tuple[_DetachItem, ...]
    state: str = "running"
    failed_item: _DetachItem | None = None
    failure: BaseException | None = None
    traceback: TracebackType | None = None
    recording_failure: BaseException | None = None
    recording_traceback: TracebackType | None = None


class LocalModelWarmup:
    """A disposable host view of shared inference, never a world-task capability.

    Closing detaches this view. An in-flight HTTP call has the configured timeout
    and can finish without a window; it holds no UI/Runtime reference. Daemon
    workers cannot hold application shutdown open. Failed jobs retry only on an
    explicit request, not on polling or world switching.
    """

    def __init__(self):
        self._job = None
        self._key = None
        self._status = ModelWarmupStatus("not_started")
        self._closed = False
        self.view_id = "warmup-view:" + uuid4().hex
        self._attempts = {}
        self._detached_attempts = set()
        self._subscriptions = []
        self._operation_lock = _OwnerLock()
        self._start_reserved = False
        self._binding_scope = 0
        self._detach_operations: list[_DetachOperation] = []
        self._current_detach_operation: _DetachOperation | None = None
        self._detach_claim_failure: BaseException | None = None
        self._detach_claim_traceback: TracebackType | None = None

    def associate(self, attempt):
        raise PermissionError("exact Attempt association is not authorized")

    def _associate_job(self, attempt, job):
        raise PermissionError("exact Attempt association is not authorized")

    @property
    def subscriptions(self):
        with self._operation_lock:
            return tuple(self._subscriptions)

    def start(self, provider=None, *, retry=False):
        with self._operation_lock:
            self._check_operation()
            if self._closed:
                return
            self._start_reserved = True
        try:
            self._start_reserved_binding(provider, retry=retry)
        finally:
            with self._operation_lock:
                self._start_reserved = False

    def _publish_binding(self, job, key, status=None):
        with self._operation_lock:
            if job is not None and self._current_detach_operation is not None:
                # The reservation only follows a successful detach.
                self._binding_scope += 1
                self._current_detach_operation = None
            self._job, self._key = job, key
            if status is not None:
                self._status = status

    def _start_reserved_binding(self, provider, *, retry):
        if provider is not None and not isinstance(provider, OllamaPlayerInputUnderstandingProvider):
            self._publish_binding(None, None, ModelWarmupStatus("not_required"))
            return
        if provider is None:
            settings = {key: os.environ[key] for key in _SETTINGS if key in os.environ}
            selection = settings.get(_SETTINGS[0], "").strip().casefold()
            if not selection:
                self._publish_binding(None, None, ModelWarmupStatus("not_configured"))
                return
            key = (selection, settings.get(_SETTINGS[2], "http://127.0.0.1:11434/v1").rstrip("/"),
                   settings.get(_SETTINGS[1], "").strip())
            factory = lambda: OllamaPlayerInputUnderstandingProvider.from_environment(settings)
        else:
            key = ("ollama", provider.base_url.rstrip("/"), provider.model)
            factory = lambda: provider
        admission = None
        try:
            while True:
                with _LOCK:
                    job = _JOBS.get(key)
                replace_failed = retry and job is not None and job.done() and (
                    job.exception() is not None or job.result().state == "failed"
                )
                with _LOCK:
                    if _JOBS.get(key) is not job:
                        continue
                    if job is None or replace_failed:
                        admission = _reserve_admission(self.view_id, key)
                        job = self._start_job(admission, factory)
                    break
        except BaseException:
            if (admission is not None and admission.thread_start == "UNKNOWN"
                    and any(call.kind == "startup_exception" and call.state == "RETURNED"
                            for call in admission.settlements)):
                try:
                    self._bind_admission(admission, admission.future, key)
                except BaseException:
                    # Binding failure is recorded without replacing the start failure.
                    pass
            raise
        self._bind_admission(admission, job, key)

    @staticmethod
    def _start_job(admission, factory):
        boundary = "allocation"
        try:
            admission.allocation = "ENTERED"
            job = Future()
            admission.future = job
            job.warmup_job_id = "warmup-job:" + uuid4().hex
            job.warmup_failures = []
            job.warmup_evidence_lock = _LOCK
            job.warmup_thread_start = "NOT_ENTERED"
            job.warmup_worker_started = False
            job.warmup_body_finished = False
            job.warmup_worker = None
            job.warmup_admission = admission
            admission.allocation = "RETURNED"
            boundary = "slot_publication"
            admission.slot_publication = "ENTERED"
            _JOBS[admission.key] = job
            admission.slot_publication = "RETURNED"
            boundary = "thread_construction"
            admission.thread_construction = "ENTERED"
            worker = Thread(target=_run_job, args=(factory, job), name="anchor-model-warmup", daemon=True)
            admission.thread = job.warmup_worker = worker
            admission.thread_construction = "RETURNED"
        except BaseException as error:
            setattr(admission, boundary, "RAISED_UNKNOWN")
            _remember_failure(admission, boundary, error)
            raise
        admission.thread_start = job.warmup_thread_start = "ENTERED"
        try:
            worker.start()
        except BaseException as error:
            admission.thread_start = job.warmup_thread_start = "UNKNOWN"
            _note_job_failure(job, "thread_start", error)
            try:
                _settle_job(job, "startup_exception", error)
            except BaseException as settlement_error:
                _remember_failure(admission, "startup_failure_settlement", settlement_error)
            raise
        admission.thread_start = job.warmup_thread_start = "SUCCEEDED"
        return job

    def _bind_admission(self, admission, job, key):
        if admission is None:
            self._publish_binding(job, key)
            return
        with _LOCK:
            admission.view_binding = "ENTERED"
        try:
            self._publish_binding(job, key)
        except BaseException as error:
            with _LOCK:
                admission.view_binding = "RAISED_UNKNOWN"
                _remember_failure(admission, "view_binding", error)
            raise
        else:
            with _LOCK:
                admission.view_binding = "RETURNED"

    def lifecycle_evidence(self) -> _WarmupViewEvidence:
        if _LOCK.owned():
            return _WarmupViewEvidence(
                self.view_id, False, False, None, (), (), None, _observe_history(sample=False), "UNKNOWN",
            )
        reentrant = self._operation_lock.owned()
        with self._operation_lock:
            current = self._job
            jobs = {id(op.job): op.job for op in self._detach_operations if op.job is not None}
            if current is not None:
                jobs[id(current)] = current
            detaches = tuple(
                (op.scope, id(op.job) if op.job is not None else None, op.state,
                 id(op.failure) if op.failure is not None else None)
                for op in self._detach_operations
            )
            closed, reserved = self._closed, self._start_reserved
            failure = self._detach_claim_failure
        if reentrant:
            observed = tuple(_WarmupJobEvidence(
                getattr(job, "warmup_job_id", None), id(job), *("UNKNOWN",) * 7, (),
            ) for job in jobs.values())
            history = _WarmupHistoryEvidence((), "UNKNOWN")
        else:
            observed = tuple(_observe_job(job) for job in jobs.values())
            history = _observe_history(sample=True, view_jobs=tuple(jobs.values()))
        with self._operation_lock:
            stable = (current is self._job and closed == self._closed and reserved == self._start_reserved
                      and failure is self._detach_claim_failure and detaches == tuple(
                          (op.scope, id(op.job) if op.job is not None else None, op.state,
                           id(op.failure) if op.failure is not None else None)
                          for op in self._detach_operations
                      ))
        if not stable:
            observed = tuple(replace(job, future_state="UNKNOWN", future_outcome="UNKNOWN",
                                     thread_termination="UNKNOWN") for job in observed)
        return _WarmupViewEvidence(
            self.view_id, closed, reserved, id(current) if current is not None else None,
            detaches, observed, id(failure) if failure is not None else None, history,
            "UNKNOWN" if reentrant else "VALID" if stable else "STALE",
        )

    def status(self):
        if _LOCK.owned():
            return ModelWarmupStatus("warming")
        reentrant = self._operation_lock.owned()
        with self._operation_lock:
            if self._closed:
                return ModelWarmupStatus("closed")
            if self._job is None:
                return self._status
            key, bound_job = self._key, self._job
        if reentrant:
            return ModelWarmupStatus("warming")
        # Observe shared retry progress without rebinding this view.
        with _LOCK:
            job = _JOBS.get(key, bound_job)
        if not job.done():
            return ModelWarmupStatus("warming")
        return ModelWarmupStatus("failed", "worker_failed") if job.exception() is not None else job.result()

    def detach(self):
        self._detach(close=False)

    def detach_attempt(self, attempt):
        raise PermissionError("exact Attempt detach is not authorized")

    def close(self):
        self._detach(close=True)

    def _check_operation(self):
        """Called with the View lock held."""
        operation = self._current_detach_operation
        if self._start_reserved:
            raise BlockingIOError("warmup View operation is in progress")
        if self._detach_claim_failure is not None:
            raise self._detach_claim_failure
        if operation is not None and operation.state == "running":
            raise BlockingIOError("warmup View operation is in progress")
        if operation is not None and operation.failure is not None:
            raise operation.failure

    def _claim_detach(self):
        """Prepare and publish a fixed scope while the View lock is held."""
        completed = {
            id(item.subscription): item.subscription
            for operation in self._detach_operations if operation.state == "returned"
            for item in operation.items if item.evidence == "returned"
        }
        items = tuple(
            _DetachItem(item, item.subscription_id, item.attempt_id, self._attempts.get(item.attempt_id))
            for item in self._subscriptions if completed.get(id(item)) is not item
        )
        operation = _DetachOperation(self.view_id, self._binding_scope, self._job, self._key, items)
        self._detach_operations.append(operation)
        self._current_detach_operation = operation
        return operation

    def _detach(self, *, close):
        with self._operation_lock:
            self._check_operation()
            if self._current_detach_operation is not None:
                if close:
                    self._closed = True
                return
            try:
                reset_status = ModelWarmupStatus("not_started")
                operation = self._claim_detach()
            except BaseException as error:
                self._detach_claim_failure = error
                self._detach_claim_traceback = error.__traceback__
                raise

        for item in operation.items:
            try:
                self._detach_item(operation, item)
            except BaseException as error:
                with self._operation_lock:
                    operation.failed_item = item
                    if operation.failure is None:
                        operation.failure = error
                        operation.traceback = error.__traceback__
                    operation.state = "failed"
                    try:
                        self._record_item_failure(operation, item)
                    except BaseException as recording_error:
                        if operation.recording_failure is None:
                            operation.recording_failure = recording_error
                            operation.recording_traceback = recording_error.__traceback__
                raise

        with self._operation_lock:
            self._job = None
            self._key = None
            self._status = reset_status
            if close:
                self._closed = True
            operation.state = "returned"
        with _LOCK:
            admission = getattr(operation.job, "warmup_admission", None)
            if admission is not None and admission.initiating_view == self.view_id:
                admission.detached = True

    @staticmethod
    def _record_item_failure(operation, item):
        if item.invocation == "unentered" and item.effect == "known_detached":
            operation.state = "unknown"
        elif item.invocation == "entered":
            item.invocation = "raised"

    def _detach_item(self, operation, item):
        subscription = item.subscription
        if subscription.detached:
            with self._operation_lock:
                item.effect = "known_detached"
            raise RuntimeError("historical warmup detach evidence is unresolved")
        with self._operation_lock:
            item.invocation = "entered"
            item.effect = "unknown"
        subscription.detach()
        with self._operation_lock:
            item.invocation = "returned"
            item.effect = "known_detached"
            attempt = self._attempts.get(item.attempt_id)
            item.observed_attempt = attempt
        if item.attempt is None or attempt is None:
            raise KeyError(item.attempt_id)
        if attempt is not item.attempt or attempt.attempt_id != item.attempt_id:
            raise PermissionError("warmup detach Attempt identity changed")
        if not any(role == item.subscription_id and resource is subscription
                   for role, resource in attempt.resources):
            raise PermissionError("warmup detach Subscription custody does not match")
        with self._operation_lock:
            item.observed_attempt = self._attempts.get(item.attempt_id)
            if item.observed_attempt is not attempt:
                raise PermissionError("warmup detach Attempt mapping changed")
            item.evidence = "entered_pending"
        try:
            attempt.resource_effect(item.subscription_id, "disposal_confirmed",
                                    (self.view_id, "subscription_detached_only"))
        except BaseException as error:
            with self._operation_lock:
                operation.failure = error
                operation.traceback = error.__traceback__
            try:
                self._publish_evidence_outcome(item, "raised_unknown")
            except BaseException as recording_error:
                with self._operation_lock:
                    operation.recording_failure = recording_error
                    operation.recording_traceback = recording_error.__traceback__
            raise
        self._publish_evidence_outcome(item, "returned")

    def _publish_evidence_outcome(self, item, outcome):
        with self._operation_lock:
            item.evidence = outcome
