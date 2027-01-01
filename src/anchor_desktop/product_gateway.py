"""Qt-free desktop application adapter for a fresh world session."""

from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
import logging
import os
from pathlib import Path
from threading import get_ident
from types import TracebackType
from uuid import uuid4

from cognitive_world.core.persistence import WindowsDpapiPersistenceTrust
from cognitive_world.player.async_coordinator import (
    PlayerInputTaskCoordinator, PlayerInputTaskHandle, PlayerInputTaskSnapshot,
    _CoordinatorLock, _RelaySealBinding, _RelaySealRequest, _WorkerHistory, _WorkerSnapshot,
)
from cognitive_world.player.input_understanding import PlayerInputRequest
from cognitive_world.presentation.gateway import InMemoryChatOutputGateway, OutputReceipt, _ReceiptFailure
from cognitive_world.player.input_diagnostics import emit as emit_input_diagnostic, enabled as input_diagnostics_enabled
from cognitive_world.content.persistence import scenario_snapshot_codec
from cognitive_world.runtime.save_manager import SaveManager, SaveMetadata, SaveCommittedError

from .engine import BundledWorldCatalogGateway, FeatureUnavailable
from .host import NewWorldSession, start_new_world, resume_saved_world
from .models import SaveSlot, WorldProjection
from .model_warmup import LocalModelWarmup, ModelNotReady
from .management import ManagementMixin, RemovalStatus
from cognitive_world.runtime.creation_custody import (
    CreationAttempt, _AttemptFacts, _AttemptLock, _RELAY_SEAL_ISSUER_INSTALLATION, construct_creation_resource,
)


_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class EntryStatus:
    state: str
    error_code: str | None = None


@dataclass(frozen=True)
class DisplayEntry:
    kind: str
    text: str
    request_id: str | None = None


@dataclass(frozen=True)
class _DeliveryBinding:
    operation: int
    disposition: int
    attempt: str
    session: int
    runtime: int
    generation: int | None
    output: object
    runtime_session_id: str


@dataclass(frozen=True)
class _DeliveryItem:
    kind: str
    source: OutputReceipt | None
    ordinal: int
    coverage: str
    storage_failure: _ReceiptFailure | None = None


@dataclass(frozen=True)
class _EmptyResult:
    request_id: str
    position: int
    source: OutputReceipt | None
    coverage: str
    count: int = 0
    storage_failure: _ReceiptFailure | None = None


@dataclass(frozen=True)
class _TaskOrigin:
    session: int
    handle: int
    request_id: str
    runtime_session_id: str
    generation: int


@dataclass(frozen=True)
class _DeliveryRead:
    identity: object
    page: object | None
    binding: _DeliveryBinding | None
    channel: str
    outcome: str
    items: tuple[_DeliveryItem, ...] = ()
    before: tuple[int, ...] = ()
    after: tuple[int, ...] = ()
    empty_results: tuple[_EmptyResult, ...] = ()
    task_origins: tuple[_TaskOrigin, ...] = ()
    failure: tuple | None = None
    claim: int | None = None
    cursor_advanced: bool = False
    reason: str | None = None
    recording_failure: tuple | None = None


@dataclass(frozen=True)
class _EmptyObservation:
    session: int
    handle: int
    request_id: str
    origin: _TaskOrigin | None


@dataclass(frozen=True)
class _DeliveryHistory:
    reads: tuple[_DeliveryRead, ...]
    outputs: tuple
    coverage: str
    empty_observations: tuple[_EmptyObservation, ...]


@dataclass(frozen=True)
class SaveStatus:
    state: str
    save_id: str | None = None
    error_code: str | None = None


@dataclass(frozen=True)
class SaveListingStatus:
    state: str
    slots: tuple[SaveSlot, ...] = ()


@dataclass(frozen=True)
class _OperationScope:
    kind: str
    target: tuple
    lanes: frozenset[str]
    stages: tuple[str, ...]


@dataclass(frozen=True)
class _InputReconciliation:
    operation: int
    session: int
    coordinator: int | None
    request_id: str | None
    operation_state: str
    submit: str
    handle_returned: bool
    mapped: bool
    publication_failure: int | None
    task: object = None
    receipts: tuple = ()
    storage_failures: tuple = ()
    empty_observation: _EmptyObservation | None = None
    consumption: tuple = ()
    validity: str = "UNKNOWN"


@dataclass
class _Stage:
    state: str = "RESERVED"
    outcome: str = "NOT_ENTERED"
    result: object = None
    invoked: bool = False
    callback_registration: str = "NOT_ENTERED"
    callback_registration_failure: tuple[BaseException, TracebackType | None] | None = None
    external_entry: bool | None = None
    call_returned: bool = False
    handoff_target: tuple = ()
    failure: BaseException | None = None
    traceback: TracebackType | None = None
    publication_failure: tuple[BaseException, TracebackType | None] | None = None
    callable_state: str = "NOT_ENTERED"
    handle_published: bool = False


@dataclass(eq=False)
class _Operation:
    scope: _OperationScope
    owner: int
    stages: dict[str, _Stage]
    state: str = "RESERVED"
    failure: BaseException | None = None
    traceback: TracebackType | None = None
    worker_failure: tuple[BaseException, TracebackType | None] | None = None
    disposition: _EntryDisposition | None = None
    installed: bool = False
    installation_cleanup_failure: tuple[BaseException, TracebackType | None] | None = None


@dataclass(frozen=True)
class _D3Grant:
    operation: _Operation
    claim: _Operation
    attempt: CreationAttempt
    future: Future[NewWorldSession]
    session: NewWorldSession
    cutoff: _Operation
    close: _Stage


@dataclass
class _EntryDisposition:
    future: Future[NewWorldSession]
    attempt: CreationAttempt
    session: NewWorldSession
    decision: str
    claim: _Operation
    publication: dict[str, _Stage]
    invocation: object | None
    domain_confirmed: bool = False
    readiness_established: bool = False
    opening_consumed: bool = False
    publication_terminal: bool = False
    publication_exit: str | None = None
    settlement_failure: tuple[BaseException, TracebackType | None] | None = None
    cleanup_failure: tuple[BaseException, TracebackType | None] | None = None
    d3: _D3Grant | None = None

    @property
    def unresolved(self):
        return not self.domain_confirmed or (
            self.decision == "ADOPT" and not self.readiness_established
        )

    def snapshot(self):
        domain = self.claim.stages["disposition"]
        return (
            self.future, self.attempt, self.session, self.decision, self.claim.owner,
            domain.state, domain.invoked, domain.outcome, domain.result, domain.failure,
            domain.traceback, self.domain_confirmed,
            tuple((name, stage.state, stage.outcome, stage.failure, stage.traceback)
                  for name, stage in self.publication.items()),
            self.readiness_established, self.opening_consumed, self.unresolved,
        )


@dataclass
class _SessionCustody:
    session: NewWorldSession
    attempt: CreationAttempt | None
    handles: dict[str, PlayerInputTaskHandle]
    relay_seal_binding: _RelaySealBinding | None = None
    delivery_output: InMemoryChatOutputGateway | None = None
    delivery_runtime: object | None = None


@dataclass(frozen=True)
class _GatewayStageEvidence:
    name: str
    state: str
    outcome: str
    callable_state: str
    result_id: int | None
    future: tuple[int, str, int | None] | None
    failure_ids: tuple[int, ...]
    target_ids: tuple[int, ...]
    callback_registration: str
    external_entry: bool | None
    call_returned: bool
    request_id: str | None
    task_handle: str | None


@dataclass(frozen=True)
class _PathEvidence:
    """Value projection only. No invocation, executable grant or live resource escapes."""
    scenario: str
    operation: int
    stage: str
    executor: tuple
    eligibility: str
    effect: tuple
    residual: str
    facts: tuple
    validity: str = "VALID"
    exclusive: bool = False


@dataclass(frozen=True)
class _GatewayOperationEvidence:
    identity: int
    kind: str
    caller: int
    state: str
    target_ids: tuple[int, ...]
    stages: tuple[_GatewayStageEvidence, ...]
    failure_ids: tuple[int, ...]
    disposition: tuple | None
    installed: bool
    installation_cleanup_failure_id: int | None


@dataclass(frozen=True)
class _GatewayLifecycleEvidence:
    identity: int
    admission: str
    executor_termination: str
    operations: tuple[_GatewayOperationEvidence, ...]
    creation_attempts: tuple[tuple, ...]
    sessions: tuple[tuple, ...]
    d3: tuple[tuple[int, int, str], ...]
    warmup: object
    retained_resources: tuple[tuple, ...] = ()
    construction_stages: tuple[tuple, ...] = ()
    construction_publication_failures: tuple[tuple, ...] = ()
    responsibility_release: str = "UNKNOWN"
    closure_generation: int = 0
    closure_validity: str = "UNKNOWN"
    producer_exclusion: str = "UNKNOWN"
    child_settlement: str = "UNKNOWN"
    closure_blockers: tuple[str, ...] = ()
    worker_snapshot: _WorkerSnapshot = _WorkerSnapshot()

    @property
    def local_scope_closed(self) -> bool:
        return (self.closure_validity == "VALID" and self.producer_exclusion == "EXCLUDED"
                and self.child_settlement == "SETTLED" and not self.closure_blockers)


@dataclass(frozen=True)
class _CloseSnapshot:
    admission_sealed: bool
    state: str
    session: NewWorldSession | None
    attempt: CreationAttempt | None
    stages: tuple
    collision: tuple
    failure: BaseException | None
    traceback: TracebackType | None
    session_close: object
    retired_sessions: tuple
    incumbent_count: int
    operations: tuple
    d3_closes: tuple


def _local_trust() -> WindowsDpapiPersistenceTrust:
    try:
        return WindowsDpapiPersistenceTrust.open()
    except FileNotFoundError:
        return WindowsDpapiPersistenceTrust.initialize()


def _desktop_clarification(message) -> str:
    """Project an authorized clarification for the Chinese desktop locale.

    The model's free text is not trusted to match the client's language. Known
    missing slots can be expressed without copying model wording or world IDs.
    """
    question = message.question.strip()
    han = sum("\u4e00" <= character <= "\u9fff" for character in question)
    latin = sum(character.isascii() and character.isalpha() for character in question)
    if han >= 2 and han >= latin // 3:
        return question
    slots = set(message.missing_information)
    if "target" in slots:
        return "请说明你指的是哪个对象。"
    if "direction" in slots:
        return "请说明你希望采用的方向。"
    if "method" in slots:
        return "请说明你打算怎样行动。"
    # An unknown model slot cannot safely be turned into a world-specific
    # question. Ask for a new explicit input through the same formal path.
    return "这次请求需要补充关键信息；请重新明确描述你的意图。"


@dataclass(frozen=True)
class _CreationLink:
    gateway: int
    owner: str
    attempt: int
    attempt_id: str
    sources: tuple
    operation: int | None
    installed: bool
    operation_state: str
    warmup: str
    submission: _GatewayStageEvidence | None
    invoked: bool
    shutdown: str
    closed: bool
    collision: bool
    conflicts: tuple
    failures: tuple


@dataclass(frozen=True)
class _AttemptDiagnostic:
    link: _CreationLink
    facts: _AttemptFacts | None
    future_state: str
    p01: str
    gc2a: str
    p01_gaps: tuple
    gc2a_gaps: tuple
    validity: str
    conflicts: tuple
    stale_reasons: tuple
    coverage_gaps: tuple
    completeness: str = "UNKNOWN"
    formal_conclusion: str = "NOT_ESTABLISHED"


@dataclass(frozen=True)
class _CreationReview:
    rows: tuple[_AttemptDiagnostic, ...]
    gaps: tuple = ()


def _attempt_assessment(link, facts, future_state, unavailable=()):
    """Evaluate entry conditions only. No cancellation or conclusion authority."""
    stage = link.submission
    conflicts = list(link.conflicts)
    gaps = list(unavailable)
    if "registry" not in link.sources or stage is None:
        gaps.append("original_binding")
    if facts is None:
        gaps.append("attempt_facts")
    p01 = gc2a = "UNKNOWN"
    # GC-1 has no positively established Pending/normal-close qualification
    # in this implementation. Even a retired failed Claim cannot supply it.
    gc = ["pending_identity", "facility_disposition", "warmup_accounting",
          "obligation_inventory", "unique_formation"]
    p = ["environment_nonexecution", "queue_residual_custody", "observer_coverage",
         "creation_effect_coverage", "warmup_accounting", "obligation_inventory"]
    # Future.cancel() also returns True after another caller has cancelled it.
    # Even a request preceding the callback can lose that race. The event log
    # records call outcomes, but has no witness for the first state transition.
    if future_state == "CANCELLED":
        p.append("cancellation_origin")
    if not link.closed or link.collision or link.shutdown != "RETURNED":
        gc.append("normal_close")
    if link.installed or link.operation_state not in ("RETURNED", "FAILED"):
        gc.append("dispatch_in_flight")
    if not link.closed or "dispatch_in_flight" in gc:
        gc.append("permanent_exclusion")
    if facts is not None and stage is not None:
        local = facts.closure
        events = facts.events
        names = [name for name, _ in events]
        fid = local.future_id
        returned = stage.call_returned and stage.result_id is not None and "invalid_future" not in gaps
        if link.invoked and len(stage.target_ids) != 3:
            gaps.append("handoff_binding")
        if returned and stage.external_entry is not True:
            gaps.append("submission_entry")
        entered = local.worker_started or stage.callable_state in ("ENTERED", "SUCCEEDED", "FAILED")
        unsubmitted = (stage.state == "NOT_ENTERED" and not link.invoked
                       and stage.external_entry is not True)
        if not unsubmitted:
            gc.append("submission_exclusion")
        if returned and fid is None:
            gaps.append("future_association")
        if fid is not None and returned and stage.result_id != fid:
            conflicts.append("submission_future")
        if any(value != fid for name, value in events if name in (
                "submission_accepted", "callback_started", "future_completed", "callback_finished")):
            conflicts.append("observer_future")
        if any((name == "submission_requested" and stage.target_ids
                and value != stage.target_ids[0]) for name, value in events):
            conflicts.append("submission_executor")
        if unsubmitted and (fid is not None or returned or entered):
            conflicts.append("nonentry_contradiction")
        if not returned and not unsubmitted:
            gaps.append("submission_uncertain")
        if returned and "submission_accepted" not in names:
            gaps.append("submission_record")
        if "worker_confirmed_not_started" in names and entered:
            conflicts.append("callable_entry")
        if stage.call_returned and not returned:
            gaps.append("missing_returned_future")
        if entered or returned or fid is not None:
            gc2a = "NOT_APPLICABLE"
        if entered or unsubmitted:
            p01 = "NOT_APPLICABLE"
        if returned and stage.callback_registration != "RETURNED":
            p.append("observer_registration")
        if facts.observer_failures or "callback_failed" in names:
            gaps.append("observer_failure")
            p.append("observer_failure")
        if not facts.callback_finished or "callback_finished" not in names:
            p.append("observer_unfinished")
        if names.count("cancellation_requested") != sum(names.count(name) for name in (
                "cancellation_accepted", "cancellation_not_accepted", "cancellation_unknown")):
            p.append("cancel_result_outstanding")
        cancelled = future_state == "CANCELLED"
        if cancelled and (entered or local.main_finished or local.result_id is not None):
            conflicts.append("cancelled_execution")
        if future_state == "FINISHED" and (
                "worker_confirmed_not_started" in names or "cancellation_accepted" in names):
            conflicts.append("cancelled_future")
        if (cancelled and returned and fid == stage.result_id and not entered
                and stage.external_entry is True and len(stage.target_ids) == 3
                and "original_binding" not in gaps and "submission_record" not in gaps):
            p01 = "CANDIDATE"
        if not cancelled:
            p.append("confirmed_cancellation")
        if local.resources or local.construction:
            p.append("resource_effects")
            gc.append("acquired_resources")
        if facts.failures or facts.construction_failures or link.failures:
            gaps.append("failure_reconciliation")
        gaps.extend(local.coverage_gaps)
    else:
        gc.append("submission_exclusion")
    if conflicts:
        p01 = gc2a = "CONFLICT"
    return _AttemptDiagnostic(
        link, facts, future_state, p01, gc2a,
        () if p01 == "NOT_APPLICABLE" else tuple(p),
        () if gc2a == "NOT_APPLICABLE" else tuple(gc),
        "CONFLICT" if conflicts else "UNKNOWN" if gaps else "VALID",
        tuple(conflicts), (), tuple(gaps),
    )


class _GatewayLock(_CoordinatorLock):
    # Keep the existing Gateway lock diagnostic used by the regression suite.
    def _is_owned(self):
        return self.held_by_current_thread()


class DesktopProductGateway(ManagementMixin, BundledWorldCatalogGateway):
    """One active local world; UI sees only narrow status and display values."""

    status_message = "世界内容已验证；进入世界后由正式 Runtime 执行。"

    def __init__(self, directory: Path | None = None, *, trust_supplier=None,
                 input_understanding_provider=None, saves_root: Path | None = None,
                 hidden_world_ids=(), package_visibility_writer=None,
                 _relay_seal_authority: object | None = None) -> None:
        super().__init__(directory)
        local_appdata = os.environ.get("LOCALAPPDATA")
        if saves_root is None and not local_appdata:
            raise RuntimeError("local application data directory is unavailable")
        self._saves_root = Path(saves_root) if saves_root is not None else Path(local_appdata) / "AnchorCognitiveWorld" / "saves"
        self._trust_supplier = trust_supplier or _local_trust
        self._input_understanding_provider = input_understanding_provider
        self._lock = _GatewayLock()
        self._worker_history = _WorkerHistory(self)
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="anchor-host", initializer=self._worker_history.register,
        )
        self._worker_history.bind(self._executor)
        self._creation_owner_id = "gateway-creation:" + uuid4().hex
        self._creation_attempts = {}
        self._closed = False
        self._entry: Future[NewWorldSession] | None = None
        self._entry_operation: _Operation | None = None
        self._save: Future[SaveMetadata] | None = None
        self._listing: tuple[str, Future[tuple[SaveSlot, ...]]] | None = None
        self._active: NewWorldSession | None = None
        self._handles: dict[str, PlayerInputTaskHandle] = {}
        self._diagnosed_terminal_inputs: dict[str, tuple[str, str, str | None, str | None]] = {}
        self._display_counts = (0, 0, 0, 0, 0)
        self._delivery_reads = []
        self._empty_observations = {}
        self._delivery_version = 0
        self._warmup = LocalModelWarmup()
        self._opening_pending = ""
        self._init_management(hidden_world_ids, package_visibility_writer)
        self._init_claims()
        self._relay_seal_authority = _relay_seal_authority
        self.__relay_seal_invocation = ContextVar("relay_seal_invocation", default=None)

    def _init_claims(self):
        self._claims = []
        self._creation_review = ContextVar("gateway_creation_review", default=False)
        self._operation_history = []
        self._session_custody = {}
        self._close_operation = None
        self._close_collision = ()
        self._closure_generation = 0

    @staticmethod
    def _claim_has_live_authority(claim):
        return claim.installed and claim.state in {"RESERVED", "ENTERED"}

    def _active_claims_locked(self):
        return (claim for claim in self._claims if self._claim_has_live_authority(claim))

    def _new_claim_locked(self, kind, target, lanes, stages):
        if self._closed:
            raise FeatureUnavailable("host_closed")
        lanes = frozenset(lanes)
        if any(lanes & claim.scope.lanes for claim in self._active_claims_locked()):
            raise BlockingIOError("conflicting Gateway operation is in progress")
        scope = _OperationScope(kind, target, lanes, stages)
        return _Operation(scope, get_ident(), {name: _Stage() for name in stages})

    def _reserve_locked(self, kind, target, lanes, stages):
        claim = self._new_claim_locked(kind, target, lanes, stages)
        self._closure_generation += 1
        try:
            self._operation_history.append(claim)
            self._claims.append(claim)
            claim.installed = True
        except BaseException as error:
            self._retire_failed_installation(claim, error)
            raise
        return claim

    def _retire_failed_installation(self, claim, error):
        """Revoke eligibility before fallible cleanup and preserve the primary error."""
        self._closure_generation += 1
        traceback = error.__traceback__
        claim.installed = False
        claim.failure = error
        claim.traceback = traceback
        claim.state = "FAILED"
        for stage in claim.stages.values():
            if stage.state == "RESERVED":
                stage.state = "NOT_ENTERED"
        try:
            self._finish_claim(claim, error)
        except BaseException as cleanup_error:
            claim.installation_cleanup_failure = (cleanup_error, cleanup_error.__traceback__)
        finally:
            claim.failure = error
            claim.traceback = traceback

    def _finish_claim(self, claim, error=None):
        with self._lock:
            self._closure_generation += 1
            claim.installed = False
            if error is not None:
                claim.failure = error
                claim.traceback = error.__traceback__
                for stage in claim.stages.values():
                    if stage.failure is error:
                        claim.traceback = stage.traceback
                        break
                    if stage.publication_failure is not None and stage.publication_failure[0] is error:
                        claim.traceback = stage.publication_failure[1]
                        break
            for stage in claim.stages.values():
                if stage.state == "RESERVED":
                    stage.state = "NOT_ENTERED"
            claim.state = "FAILED" if error is not None else "RETURNED"
            if claim in self._claims:
                self._claims.remove(claim)

    @contextmanager
    def _operation(self, kind, target, lanes, stages, *, validate=None):
        with self._lock:
            if validate is not None:
                validate()
            claim = self._reserve_locked(kind, target, lanes, stages)
        try:
            yield claim
        except BaseException as error:
            self._finish_claim(claim, error)
            raise
        else:
            self._finish_claim(claim)

    def _enter_stage_locked(self, claim, name, *, handoff=False, validate=None):
        if (not claim.installed or claim not in self._active_claims_locked()
                or claim.owner != get_ident() or name not in claim.stages):
            raise PermissionError("stage is outside the Gateway operation claim")
        stage = claim.stages[name]
        if stage.state != "RESERVED":
            raise PermissionError("Gateway stage already entered")
        preceding = claim.scope.stages[:claim.scope.stages.index(name)]
        if any(claim.stages[key].outcome not in {"RETURNED", "NOT_APPLICABLE", "ALREADY_RETURNED"} for key in preceding):
            raise PermissionError("Gateway stage prerequisites are unresolved")
        self._closure_generation += 1
        if self._closed and claim is not self._close_operation:
            if handoff or claim.state == "RESERVED" or "lifecycle" not in claim.scope.lanes:
                stage.state = "NOT_ENTERED"
                raise FeatureUnavailable("host_closed")
        if validate is not None:
            validate()
        claim.state = "ENTERED"
        stage.state = "HANDOFF_ENTERED" if handoff else "EFFECT_ENTERED"
        stage.outcome = "ENTERED_PENDING"
        return stage

    def _publish_stage(self, stage):
        with self._lock:
            self._closure_generation += 1
            stage.state = "OUTCOME_PUBLISHED"
            stage.outcome = "RETURNED"

    def _run_stage(self, claim, name, effect, *, handoff_target=(), publish=None,
                   entered=False, validate=None):
        handoff = bool(handoff_target)
        with self._lock:
            if entered:
                stage = claim.stages[name]
                if (not claim.installed or claim not in self._active_claims_locked() or claim.owner != get_ident()
                        or stage.state != "EFFECT_ENTERED" or stage.invoked):
                    raise PermissionError("Gateway effect is not owned by this caller")
            else:
                stage = self._enter_stage_locked(claim, name, handoff=handoff, validate=validate)
            self._closure_generation += 1
            stage.invoked = True
            stage.handoff_target = handoff_target
        try:
            result = effect()
        except BaseException as error:
            with self._lock:
                stage.state = "OUTCOME_PUBLISHED"
                self._closure_generation += 1
                stage.outcome = "UNKNOWN" if handoff else "RAISED_UNKNOWN"
                stage.failure, stage.traceback = error, error.__traceback__
            raise
        with self._lock:
            self._closure_generation += 1
            stage.call_returned = True
            stage.state, stage.result = "OUTCOME_PENDING", result
        try:
            if publish is not None:
                publish(result)
            self._publish_stage(stage)
        except BaseException as error:
            with self._lock:
                stage.outcome = "UNKNOWN"
                self._closure_generation += 1
                stage.publication_failure = (error, error.__traceback__)
            raise
        return result

    def _execute_submitted(self, claim, work):
        with self._lock:
            stage = claim.stages["submit"]
            self._closure_generation += 1
            stage.callable_state = "ENTERED"
        try:
            result = work()
        except BaseException as error:
            with self._lock:
                self._closure_generation += 1
                stage.callable_state = "FAILED"
                if claim.worker_failure is None:
                    claim.worker_failure = (error, error.__traceback__)
            raise
        with self._lock:
            self._closure_generation += 1
            stage.callable_state = "SUCCEEDED"
        return result

    def _submit_gateway(self, claim, work, *, publish=None, validate=None):
        executor = self._executor
        return self._run_stage(
            claim, "submit", lambda: executor.submit(lambda: self._execute_submitted(claim, work)),
            handoff_target=(executor, *claim.scope.target), publish=publish, validate=validate,
        )

    def _settlement_evidence_locked(self, slot, kind):
        handoffs = []
        for operation in self._operation_history:
            if operation.scope.kind != kind:
                continue
            stage = operation.stages["submit"]
            if stage.handoff_target or (stage.state == "NOT_ENTERED" and stage.result is not None):
                handoffs.append((operation, stage.state, stage.outcome, stage.result))
        return getattr(self, slot), tuple(handoffs)

    @staticmethod
    def _settlement_outcome(future, kind):
        if not future.done():
            return "busy"
        if future.cancelled():
            return "cancelled"
        error = future.exception()
        if error is not None:
            return ("maintenance_pending" if kind == "save" and isinstance(error, SaveCommittedError)
                    else "unknown")
        result = future.result()
        if kind == "save" and isinstance(result, SaveMetadata):
            return "completed"
        if kind == "removal_submit" and isinstance(result, RemovalStatus):
            if result.state == "completed":
                return "completed"
            if result.state == "completed_cleanup_pending":
                return "maintenance_pending"
        return "unknown"

    def _settlement_check(self, slot, kind, relevant, error):
        with self._lock:
            future, handoffs = self._settlement_evidence_locked(slot, kind)
        futures = {id(item): item for item in (future, *(entry[3] for entry in handoffs))
                   if item is not None}
        outcomes = {identity: self._settlement_outcome(item, kind)
                    for identity, item in futures.items()}
        occupied = future is not None and outcomes[id(future)] == "busy"
        matched_slot = False
        for operation, state, outcome, result in handoffs:
            matched_slot |= result is not None and result is future
            if state == "NOT_ENTERED":
                continue  # An exact local rejection, with no executor handoff.
            if state in {"HANDOFF_ENTERED", "OUTCOME_PENDING"} and outcome != "UNKNOWN":
                occupied = True
            elif result is None:
                occupied |= relevant(operation)
            else:
                settlement = outcomes[id(result)]
                occupied |= settlement == "busy" or (settlement == "unknown" and relevant(operation))
        if future is not None and not matched_slot:
            occupied |= outcomes[id(future)] == "unknown"

        def validate():
            current, current_handoffs = self._settlement_evidence_locked(slot, kind)
            if (occupied or current is not future or len(current_handoffs) != len(handoffs)
                    or any(new[0] is not old[0] or new[1:3] != old[1:3] or new[3] is not old[3]
                           for new, old in zip(current_handoffs, handoffs))):
                raise error
        return validate

    def _future_slot(self, name):
        """Check a Future without nesting its lock under the Gateway lock."""
        with self._lock:
            future = getattr(self, name)
        return future, future is not None and not future.done()

    def _require_idle_slot_locked(self, name, snapshot, error):
        future, busy = snapshot
        if getattr(self, name) is not future or busy:
            raise error

    def _publish_slot(self, name, value):
        with self._lock:
            setattr(self, name, value)


    def begin_world(self, world_id: str) -> None:
        package = self.catalog.package(world_id)

        def build(attempt):
            result = start_new_world(
                package, trust=self._trust_supplier(),
                input_understanding_provider=self._input_understanding_provider,
            )
            attempt.returned(result)
            return result

        self._submit_creation(("new_world", world_id), build, check_admission=True)

    def _save_manager(self, world_id: str, trust) -> SaveManager:
        self.catalog.package(world_id)
        # SaveManager may initialize/reconcile its Catalog during __init__.
        # Keep exact custody even if that constructor fails before Host entry.
        return construct_creation_resource("save_manager", SaveManager,
                                           self._saves_root / world_id, trust=trust,
                                           codec=scenario_snapshot_codec())

    def list_saves(self, world_id: str) -> tuple[SaveSlot, ...]:
        with self._operation("list_saves", (world_id,), (), ("inspect",)) as claim:
            return self._run_stage(claim, "inspect", lambda: self._list_saves(world_id))

    def _list_saves(self, world_id: str) -> tuple[SaveSlot, ...]:
        self.catalog.package(world_id)
        world_saves = self._saves_root / world_id
        if not world_saves.exists():
            return ()
        if not (world_saves / "catalog.json").is_file():
            # A partial directory is not an empty, verified catalog. Listing
            # must not initialize one or mutate recovery evidence.
            raise FileNotFoundError("save catalog is unavailable")
        trust = self._trust_supplier()
        records = SaveManager.inspect_verified_saves(
            world_saves, trust=trust, codec=scenario_snapshot_codec(),
        )
        return tuple(SaveSlot(item.save_id, world_id,
                              "手动存档", item.created_at,
                              1) for item in records)

    def begin_save_listing(self, world_id: str) -> str:
        self.catalog.package(world_id)
        request_id = uuid4().hex
        with self._operation("listing", (world_id, request_id), ("listing",), ("submit",)) as claim:
            self._submit_gateway(
                claim, lambda: self._list_saves(world_id),
                publish=lambda future: self._publish_slot("_listing", (request_id, future)),
            )
        return request_id

    def save_listing_status(self, request_id: str) -> SaveListingStatus:
        with self._lock:
            listing = self._listing
            if listing is None or listing[0] != request_id:
                return SaveListingStatus("expired")
            pending = listing[1]
        if not pending.done():
            return SaveListingStatus("loading")
        try:
            return SaveListingStatus("ready", pending.result())
        except Exception:
            _LOGGER.warning("Save listing verification failed", exc_info=True)
            return SaveListingStatus("unavailable")

    def read_world_projection(self, world_id: str, save_id: str | None = None) -> WorldProjection:
        package = self.catalog.package(world_id)
        if save_id is not None:
            with self._lock:
                if self._active is None or self._active.package.world_id != world_id:
                    raise FeatureUnavailable("存档尚未通过恢复验证。")
        return package.projection()

    def begin_restore(self, world_id: str, save_id: str) -> None:
        package = self.catalog.package(world_id)

        def build(attempt):
            trust = self._trust_supplier()
            manager = self._save_manager(world_id, trust)
            matches = [item for item in manager.list_saves() if item.save_id == save_id]
            if len(matches) != 1:
                raise KeyError("save_not_found")
            result = resume_saved_world(
                package, manager=manager, save_id=save_id,
                timeline_id=matches[0].timeline_id, trust=trust,
                input_understanding_provider=self._input_understanding_provider,
            )
            attempt.returned(result)
            return result

        self._submit_creation(("cold_restore", world_id, save_id), build, check_admission=True)

    def _submit_creation(self, request, build, *, check_admission=False):
        def eligibility():
            if not check_admission:
                return None
            removal = self._removal_settlement(request[1])

            def validate():
                self._require_no_removal_locked(removal)
                if self._active is not None:
                    raise FeatureUnavailable("当前世界会话尚未结束。")
            return validate

        def acquire_attempt():
            issuer = None
            if getattr(self, "_relay_seal_authority", None) is not None:
                # Give the construction scope read access to the original
                # Owner channel. The writer stays with this Gateway.
                issuer = (self, lambda: self.__relay_seal_invocation.get())
            attempt = CreationAttempt(
                self._creation_owner_id, request, _relay_seal_issuer=issuer,
                _relay_seal_installation=_RELAY_SEAL_ISSUER_INSTALLATION,
            )
            with self._lock:
                claim.stages["attempt"].result = attempt
                self._creation_attempts[attempt.attempt_id] = attempt
            return attempt

        with self._operation(
            "creation", request, ("binding", "view"), ("attempt", "warmup", "submit"),
            validate=eligibility(),
        ) as claim:
            attempt = self._run_stage(claim, "attempt", acquire_attempt, validate=eligibility())

            def execute():
                with attempt.execution():
                    return build(attempt)

            executor = self._executor

            def submit():
                with self._lock:
                    claim.stages["submit"].external_entry = False
                attempt.note("submission_requested", executor)
                with self._lock:
                    claim.stages["submit"].external_entry = True
                return executor.submit(lambda: self._execute_submitted(claim, execute))

            def publish(future):
                attempt.submission_accepted(future)
                with self._lock:
                    self._entry = future
                    self._entry_attempt = attempt
                    self._entry_operation = claim
                stage = claim.stages["submit"]
                with self._lock:
                    stage.callback_registration = "ENTERED_PENDING"
                try:
                    future.add_done_callback(attempt.worker_exited)
                except BaseException as error:
                    with self._lock:
                        stage.callback_registration = "RAISED_UNKNOWN"
                        stage.callback_registration_failure = (error, error.__traceback__)
                    raise
                with self._lock:
                    stage.callback_registration = "RETURNED"

            try:
                self._run_stage(claim, "warmup", lambda: self._warmup.start(self._input_understanding_provider),
                                validate=eligibility())
                self._run_stage(claim, "submit", submit, handoff_target=(executor, attempt, request),
                                publish=publish, validate=eligibility())
            except BaseException as error:
                attempt.failed(error)
                submit_stage = claim.stages["submit"]
                if submit_stage.state in {"RESERVED", "NOT_ENTERED"}:
                    attempt.note("submission_not_requested", error)
                elif submit_stage.failure is error:
                    attempt.note("submission_not_confirmed", error)
                    attempt.note("result_unknown", error)
                raise
        return attempt

    def _creation_links(self):
        """Capture only Gateway facts. Temporary references pin exact sources for this pass."""
        with self._lock:
            roots = {}
            operations = {}
            issues = {}

            def add(attempt, source):
                if isinstance(attempt, CreationAttempt):
                    roots.setdefault(attempt, []).append(source)

            for key, attempt in self._creation_attempts.items():
                add(attempt, "registry")
                if key != attempt.attempt_id:
                    issues.setdefault(attempt, []).append("registry_key")
            returned_futures = {}
            for op in self._operation_history:
                if op.scope.kind != "creation":
                    continue
                attempt = op.stages["attempt"].result
                submit = op.stages["submit"]
                add(attempt, "operation")
                operations.setdefault(attempt, []).append(op)
                if submit.result is not None:
                    prior = returned_futures.setdefault(id(submit.result), attempt)
                    if prior is not attempt:
                        for item in (prior, attempt):
                            issues.setdefault(item, []).append("shared_submission_future")
                associations = []
                if len(submit.handoff_target) >= 2:
                    associations.append(("handoff", submit.handoff_target[1]))
                if op.disposition is not None:
                    associations.append(("disposition", op.disposition.attempt))
                    if op.disposition.future is not submit.result:
                        issues.setdefault(attempt, []).append("disposition_future")
                for name, other in associations:
                    add(other, name)
                    if other is not attempt and attempt is not None:
                        for item in (attempt, other):
                            issues.setdefault(item, []).append(name + "_attempt")
            for item in self._session_custody.values():
                add(item.attempt, "session")
            identifiers = {}
            for a in roots:
                prior = identifiers.setdefault(a.attempt_id, a)
                if prior is not a:
                    for item in (prior, a):
                        issues.setdefault(item, []).append("duplicate_attempt_id")

            close = self._close_operation
            shutdown = close.stages["executor_shutdown"].outcome if close else "NOT_ENTERED"
            links = {}
            for a, sources in roots.items():
                conflicts = issues.get(a, [])
                if a.owner_id != self._creation_owner_id:
                    conflicts.append("gateway_owner")
                matches = operations.get(a, ())
                if len(matches) > 1:
                    conflicts.append("multiple_operations")
                op = matches[0] if len(matches) == 1 else None
                stage = None
                failures = []
                future = None
                if op is not None:
                    s = op.stages["submit"]
                    target = s.handoff_target
                    if op.scope.target is not a.request:
                        conflicts.append("original_request")
                    if target and (len(target) != 3 or target[0] is not self._executor
                                   or target[1] is not a or target[2] is not op.scope.target):
                        conflicts.append("handoff_target")
                    if op.failure is not None:
                        failures.append(("operation", id(op.failure), id(op.traceback)))
                    if op.worker_failure:
                        failures.append(("worker", *map(id, op.worker_failure)))
                    for name, part in op.stages.items():
                        if part.failure is not None:
                            failures.append((name, id(part.failure), id(part.traceback)))
                        for boundary, failure in (("registration", part.callback_registration_failure),
                                                  ("publication", part.publication_failure)):
                            if failure:
                                failures.append((name + "." + boundary, *map(id, failure)))
                    future = s.result
                    stage = _GatewayStageEvidence(
                        "submit", s.state, s.outcome, s.callable_state,
                        id(future) if future is not None else None, None,
                        tuple(error for _, error, _ in failures), tuple(map(id, target)),
                        s.callback_registration, s.external_entry, s.call_returned, request_id=None, task_handle=None)
                links[a] = (_CreationLink(
                    id(self), self._creation_owner_id, id(a), a.attempt_id, tuple(sources),
                    id(op) if op else None, bool(op and op.installed), op.state if op else "UNKNOWN",
                    op.stages["warmup"].outcome if op else "UNKNOWN", stage,
                    bool(op and op.stages["submit"].invoked), shutdown, self._closed,
                    bool(self._close_collision), tuple(conflicts), tuple(failures),
                ), future)
            return links

    @staticmethod
    def _creation_sample(attempt, link, future):
        gaps = []
        state = "UNKNOWN"
        if isinstance(future, Future):
            try:
                state = "PENDING" if not future.done() else (
                    "CANCELLED" if future.cancelled() else "FINISHED")
            except Exception:
                gaps.append("future_unavailable")
        elif future is not None:
            gaps.append("invalid_future")
        try:
            facts = attempt._conclusion_facts()
        except Exception:
            facts = None
        return _attempt_assessment(link, facts, state, gaps)

    def _creation_conclusion_diagnostics(self):
        """Local OD-4 evidence only. Never participate in Close or Exit eligibility."""
        if (_CoordinatorLock.observation_blocked() or _AttemptLock.observation_blocked()
                or self._creation_review.get()):
            return _CreationReview((), ("reentrant_observation",))
        token = self._creation_review.set(True)
        try:
            original = self._creation_links()
            first = {a: self._creation_sample(a, *pair) for a, pair in original.items()}
            # Read child state again before rechecking the original owner. Never
            # sample a replacement Future on behalf of the original submission.
            second = {a: self._creation_sample(a, *pair) for a, pair in original.items()}
            latest = self._creation_links()
            rows = []
            for a, row in first.items():
                current = second[a]
                drift = []
                if a not in latest:
                    drift.append("root_missing")
                else:
                    link, future = latest[a]
                    if link != row.link or future is not original[a][1]:
                        drift.append("gateway_binding")
                        current = _attempt_assessment(
                            link, current.facts, current.future_state if future is original[a][1]
                            else "UNKNOWN")
                if row.facts != current.facts:
                    drift.append("attempt_facts")
                if row.future_state != current.future_state:
                    drift.append("future_state")
                conflicts = tuple(dict.fromkeys((*row.conflicts, *second[a].conflicts, *current.conflicts)))
                if a in latest and original[a][1] is not None and future is not None and future is not original[a][1]:
                    conflicts += ("future_substitution",)
                if a in latest and row.link.operation is not None and link.operation is not None:
                    if link.operation != row.link.operation:
                        conflicts += ("operation_substitution",)
                if a in latest and (link.attempt_id != row.link.attempt_id or link.owner != row.link.owner):
                    conflicts += ("owner_or_attempt_identity",)
                if conflicts or drift:
                    missing = tuple(dict.fromkeys((*row.coverage_gaps, *second[a].coverage_gaps,
                                                   *current.coverage_gaps)))
                    row = replace(row, conflicts=conflicts, stale_reasons=tuple(drift), coverage_gaps=missing,
                                  validity="CONFLICT" if conflicts else "STALE",
                                  p01="CONFLICT" if conflicts else "UNKNOWN",
                                  gc2a="CONFLICT" if conflicts else "UNKNOWN")
                rows.append(row)
            return _CreationReview(tuple(rows), ("membership_changed",) if original.keys() != latest.keys() else ())
        finally:
            self._creation_review.reset(token)

    def creation_release_blockers(self):
        """No successor is authorized here; original R02 bearer remains live."""
        return tuple((attempt.attempt_id, attempt.release_blockers)
                     for attempt in self.creation_attempts() if attempt.release_blockers)

    def creation_attempts(self):
        """Host-private custody discovery, including failed and old entries."""
        with self._lock:
            return tuple(self._creation_attempts.values())

    def creation_exit_ready(self):
        """Creation-only exit evidence, not a Gateway-wide release claim.

        No registered Attempt currently has a verified formal conclusion path.
        Preserve its original bearer even if its diagnostic blockers are empty.
        A closed admission with no acquired creation responsibility retains the
        existing exit behavior; this does not prove other lifecycle milestones.
        """
        with self._lock:
            return self._closed and not self._creation_attempts

    def begin_save(self) -> None:
        with self._lock:
            if self._closed:
                raise FeatureUnavailable("host_closed")
            session = self._active
        if session is None:
            raise FeatureUnavailable("当前无法创建存档。")
        world_id = session.package.world_id

        def eligibility():
            removal = self._removal_settlement(world_id)
            previous = self._future_slot("_save")

            def validate():
                if self._closed:
                    raise FeatureUnavailable("host_closed")
                self._require_no_removal_locked(removal)
                if self._active is not session:
                    raise FeatureUnavailable("当前无法创建存档。")
                self._require_idle_slot_locked("_save", previous, FeatureUnavailable("当前无法创建存档。"))
            return validate

        def save():
            trust = self._trust_supplier()
            manager = self._save_manager(session.package.world_id, trust)
            return manager.create_manual_save(
                runtime=session.runtime, cognition=session.cognition,
                memory_store=session.memory_store, agent_contexts=session.agent_contexts,
            )

        with self._operation("save", (session,), ("save",), ("submit",), validate=eligibility()) as claim:
            self._submit_gateway(claim, save, publish=lambda future: self._publish_slot("_save", future),
                                 validate=eligibility())

    def save_status(self) -> SaveStatus:
        with self._lock:
            pending = self._save
        if pending is None:
            return SaveStatus("not_started")
        if not pending.done():
            return SaveStatus("saving")
        try:
            metadata = pending.result()
        except SaveCommittedError as error:
            # Keep the original failure chain in the Future; publication already
            # succeeded, so status polling must not invite a second save.
            return SaveStatus("saved", save_id=error.save_id, error_code="maintenance_pending")
        except Exception as error:
            return SaveStatus("failed", error_code=type(error).__name__)
        return SaveStatus("saved", save_id=metadata.save_id)

    def _entry_ready_locked(self):
        operation = self._entry_operation
        disposition = operation.disposition if operation is not None else None
        if self._closed or disposition is None or disposition.decision != "ADOPT":
            return False
        if (not disposition.domain_confirmed
                or operation.stages["submit"].result is not disposition.future
                or operation.stages["attempt"].result is not disposition.attempt
                or self._entry is not disposition.future
                or self._entry_attempt is not disposition.attempt
                or self._active is not disposition.session):
            return False
        if any(stage.outcome not in {"RETURNED", "NOT_APPLICABLE"}
               for stage in disposition.publication.values()):
            return False
        custody = disposition.publication["custody"].result
        opening = disposition.publication["opening_prepare"].result
        return (
            self._session_custody.get(id(disposition.session)) is custody
            and custody.session is disposition.session
            and custody.attempt is disposition.attempt
            and self._handles is custody.handles
            and self._opening_pending == ("" if disposition.opening_consumed else opening)
        )

    def _prepare_disposition_locked(self, operation, pending, attempt, session, invocation):
        if (operation is None or operation.disposition is not None
                or operation.stages["submit"].result is not pending
                or operation.stages["attempt"].result is not attempt):
            return None
        current = self._entry is pending
        if current and (self._entry_operation is not operation or self._entry_attempt is not attempt):
            return None
        decision = "ADOPT" if current else "REJECT"
        if current and self._active is not None:
            return None
        publication = {name: _Stage() for name in (
            "opening_prepare", "custody", "foreground", "handles", "opening",
        )} if current else {}
        claim = self._new_claim_locked("entry_result", (pending, attempt, session),
                                     ("lifecycle", "binding", "session"), ("disposition",))
        return _EntryDisposition(pending, attempt, session, decision, claim, publication, invocation)

    def _install_disposition_locked(self, operation, disposition):
        claim = disposition.claim
        # The caller owns cleanup before the first shared-state write.
        self._closure_generation += 1
        operation.disposition = disposition
        self._operation_history.append(claim)
        self._claims.append(claim)
        claim.installed = True
        self._enter_stage_locked(claim, "disposition")

    @staticmethod
    def _publish_entry_stage(disposition, name, write, result=None, *, outcome="RETURNED"):
        # All writers here update Gateway-owned state under the Gateway lock.
        stage = disposition.publication[name]
        if disposition.publication_terminal or stage.state != "RESERVED":
            raise PermissionError("Gateway publication stage is no longer available")
        stage.state, stage.outcome = "EFFECT_ENTERED", "ENTERED_PENDING"
        stage.invoked = True
        try:
            write()
        except BaseException as error:
            stage.state, stage.outcome = "OUTCOME_PUBLISHED", "UNKNOWN"
            stage.failure, stage.traceback = error, error.__traceback__
            raise
        stage.result = result
        stage.state, stage.outcome = "OUTCOME_PUBLISHED", outcome

    def _publish_adopted_entry(self, operation, disposition):
        session = disposition.session
        prepare = disposition.publication["opening_prepare"]
        with self._lock:
            if disposition.publication_terminal or prepare.state != "RESERVED":
                raise PermissionError("Gateway publication is no longer available")
            if self._closed:
                return
            prepare.state, prepare.outcome = "EFFECT_ENTERED", "ENTERED_PENDING"
            prepare.invoked = True
        try:
            opening = session.package.opening if operation.scope.target[0] == "new_world" else ""
        except BaseException as error:
            with self._lock:
                prepare.state, prepare.outcome = "OUTCOME_PUBLISHED", "RAISED_UNKNOWN"
                prepare.failure, prepare.traceback = error, error.__traceback__
            raise

        binding = self._prepare_relay_seal_binding(disposition.attempt, session)
        with self._lock:
            self._closure_generation += 1
            prepare.result = opening
            prepare.state, prepare.outcome = "OUTCOME_PUBLISHED", "RETURNED"
            if disposition.publication_terminal:
                raise PermissionError("Gateway publication is no longer available")
            if self._closed:
                return
            if (self._entry is not disposition.future or self._entry_operation is not operation
                    or self._entry_attempt is not disposition.attempt or self._active is not None):
                raise RuntimeError("entry binding changed during adoption")
            custody = _SessionCustody(session, disposition.attempt, {}, binding,
                                      getattr(session, "output", None), getattr(session, "runtime", None))
            self._publish_entry_stage(disposition, "custody", lambda: self._session_custody.__setitem__(
                id(session), custody), custody)
            self._publish_entry_stage(disposition, "foreground", lambda: setattr(self, "_active", session))
            self._publish_entry_stage(disposition, "handles", lambda: setattr(self, "_handles", custody.handles))
            self._publish_entry_stage(
                disposition, "opening", lambda: setattr(self, "_opening_pending", opening),
                outcome="RETURNED" if opening else "NOT_APPLICABLE",
            )
            disposition.readiness_established = self._entry_ready_locked()

    def _prepare_relay_seal_binding(self, attempt, session):
        if not isinstance(session, NewWorldSession):
            return None
        coordinator = session.player_tasks
        if not isinstance(coordinator, PlayerInputTaskCoordinator):
            return None
        resources = dict(attempt.resources)
        if resources.get("session") is not session or resources.get("task_coordinator") is not coordinator:
            return None
        return _RelaySealBinding(self, attempt, session, coordinator)

    def _authorize_relay_seal(self, session, *, authority):
        """Private synchronous entry for a separately authorized original Owner."""
        with self._lock:
            if authority is None or authority is not getattr(self, "_relay_seal_authority", None):
                raise PermissionError("relay seal requires the original Gateway Owner")
            custody = self._session_custody.get(id(session))
            binding = custody.relay_seal_binding if custody is not None else None
            if (binding is None or binding.gateway is not self or binding.session is not session
                    or custody.session is not session or binding.attempt is not custody.attempt
                    or binding.coordinator is not session.player_tasks
                    or self._creation_attempts.get(binding.attempt.attempt_id) is not binding.attempt
                    or binding.attempt.owner_id != self._creation_owner_id):
                raise PermissionError("relay seal requires exact original Session custody")
            published = any(
                op.disposition is not None
                and self._matches_disposition(op, op.disposition)
                and op.disposition.decision == "ADOPT" and op.disposition.domain_confirmed
                and op.disposition.readiness_established and op.disposition.publication_terminal
                and op.disposition.publication_exit == "RETURNED" and op.disposition.invocation is None
                and op.disposition.claim.state == "RETURNED"
                and op.disposition.session is session and op.disposition.attempt is custody.attempt
                and op.disposition.publication["custody"].result is custody
                for op in self._operation_history
            )
            if not published:
                raise PermissionError("relay seal requires fully published original custody")
            request = _RelaySealRequest(binding, get_ident())
        invocation = self.__relay_seal_invocation.set(request)
        try:
            binding.coordinator._seal_relay_admission(request)
        finally:
            try:
                binding.coordinator._expire_relay_seal_request(request)
            finally:
                self.__relay_seal_invocation.reset(invocation)

    @staticmethod
    def _matches_disposition(operation, disposition):
        future, attempt, session = disposition.claim.scope.target
        return (
            operation.disposition is disposition
            and operation.stages["submit"].result is future is disposition.future
            and operation.stages["attempt"].result is attempt is disposition.attempt
            and session is disposition.session
        )

    def _prepare_d3_grant_locked(self, cutoff):
        # Only a live, entered ADOPT disposition can receive a grant. The
        # binding lane excludes a second such incumbent.
        for operation in reversed(self._operation_history):
            disposition = operation.disposition
            foreground = disposition.publication.get("foreground") if disposition is not None else None
            if (disposition is not None and disposition.decision == "ADOPT"
                    and disposition.invocation is not None and not disposition.publication_terminal
                    and disposition.claim.state == "ENTERED" and disposition.claim in self._active_claims_locked()
                    and foreground is not None and not foreground.invoked
                    and foreground.outcome == "NOT_ENTERED"
                    and disposition.session is not cutoff.scope.target[0]
                    and isinstance(disposition.session, NewWorldSession)
                    and self._matches_disposition(operation, disposition)):
                return disposition, _D3Grant(
                    operation, disposition.claim, disposition.attempt, disposition.future,
                    disposition.session, cutoff, _Stage(state="NOT_ENTERED"),
                )
        return None

    @staticmethod
    def _mark_publication_terminal_locked(disposition, failure):
        for stage in disposition.publication.values():
            if stage.state == "RESERVED":
                stage.state = "NOT_ENTERED"
        disposition.publication_exit = "RAISED" if failure is not None else "RETURNED"
        disposition.publication_terminal = True

    def _enter_d3_locked(self, operation, disposition, invocation):
        grant = disposition.d3
        claim = disposition.claim
        if (grant is None or invocation is None or disposition.invocation is not invocation
                or claim not in self._active_claims_locked() or claim.state != "ENTERED" or claim.owner != get_ident()
                or not self._closed or grant.cutoff is not self._close_operation
                or grant.cutoff.scope.target[0] is disposition.session
                or grant.operation is not operation or grant.claim is not claim
                or grant.future is not disposition.future or grant.attempt is not disposition.attempt
                or grant.session is not disposition.session
                or not self._matches_disposition(operation, disposition)
                or disposition.decision != "ADOPT" or not disposition.domain_confirmed
                or claim.stages["disposition"].outcome != "RETURNED"
                or not disposition.publication_terminal or grant.close.state != "NOT_ENTERED"):
            return None
        foreground = disposition.publication.get("foreground")
        if (foreground is None or foreground.invoked or foreground.state != "NOT_ENTERED"
                or foreground.outcome != "NOT_ENTERED" or self._active is grant.session):
            return None
        grant.close.state, grant.close.outcome = "EFFECT_ENTERED", "ENTERED_PENDING"
        return grant

    def _publish_d3_close(self, stage, snapshot, outcome):
        with self._lock:
            stage.result = snapshot
            stage.state, stage.outcome = "OUTCOME_PUBLISHED", outcome

    def _settle_disposition(self, operation, disposition, invocation, failure=None):
        with self._lock:
            claim = disposition.claim
            if (operation.disposition is not disposition or invocation is None
                    or disposition.invocation is not invocation or claim not in self._active_claims_locked()
                    or claim.state != "ENTERED" or claim.owner != get_ident()
                    or disposition.publication_terminal):
                raise PermissionError("Gateway publication settlement is not owned by this caller")
            self._mark_publication_terminal_locked(disposition, failure)
            grant = self._enter_d3_locked(operation, disposition, invocation)
        if grant is None:
            return

        stage = grant.close
        try:
            prior = self._session_close_snapshot(grant.session)
            if prior is None or prior.state != "NOT_STARTED":
                self._publish_d3_close(stage, prior, "UNKNOWN")
                return
        except BaseException as error:
            with self._lock:
                stage.outcome = "UNKNOWN"
                stage.publication_failure = (error, error.__traceback__)
            raise
        with self._lock:
            stage.invoked = True
        try:
            grant.session.close()
        except BaseException as error:
            with self._lock:
                stage.failure, stage.traceback = error, error.__traceback__
                stage.outcome = "UNKNOWN"
            try:
                snapshot = self._session_close_snapshot(grant.session)
                if snapshot is not None and snapshot.failure is error:
                    with self._lock:
                        stage.traceback = snapshot.traceback
                outcome = "FAILED" if snapshot is not None and snapshot.failure is error else "UNKNOWN"
                self._publish_d3_close(stage, snapshot, outcome)
            except BaseException as evidence_error:
                with self._lock:
                    stage.outcome = "UNKNOWN"
                    stage.publication_failure = (evidence_error, evidence_error.__traceback__)
            raise
        try:
            snapshot = self._session_close_snapshot(grant.session)
            confirmed = (snapshot is not None and snapshot.state == "RETURNED"
                         and snapshot.coordinator_close == snapshot.runtime_freeze == "RETURNED")
            self._publish_d3_close(stage, snapshot, "RETURNED" if confirmed else "UNKNOWN")
        except BaseException as error:
            with self._lock:
                stage.outcome = "UNKNOWN"
                stage.publication_failure = (error, error.__traceback__)
            raise

    def _execute_disposition(self, operation, disposition, invocation=None):
        claim = disposition.claim
        stage = claim.stages["disposition"]
        with self._lock:
            if (operation.disposition is not disposition or claim not in self._active_claims_locked()
                    or claim.owner != get_ident() or stage.state != "EFFECT_ENTERED"
                    or stage.invoked or invocation is None or disposition.invocation is not invocation):
                raise PermissionError("Gateway disposition is not owned by this caller")
            stage.invoked = True
        try:
            try:
                if disposition.decision == "ADOPT":
                    result = disposition.attempt.adopted(disposition.session)
                else:
                    result = disposition.attempt.rejected(disposition.session)
            except BaseException as error:
                with self._lock:
                    stage.state, stage.outcome = "OUTCOME_PUBLISHED", "RAISED_UNKNOWN"
                    stage.failure, stage.traceback = error, error.__traceback__
                raise
            with self._lock:
                stage.result = result
                stage.state, stage.outcome = "OUTCOME_PUBLISHED", "RETURNED"
                disposition.domain_confirmed = True
            if disposition.decision == "ADOPT":
                self._publish_adopted_entry(operation, disposition)
        except BaseException as error:
            try:
                self._settle_disposition(operation, disposition, invocation, error)
            except BaseException as settlement_error:
                with self._lock:
                    disposition.settlement_failure = (settlement_error, settlement_error.__traceback__)
            raise
        else:
            try:
                self._settle_disposition(operation, disposition, invocation)
            except BaseException as error:
                with self._lock:
                    disposition.settlement_failure = (error, error.__traceback__)
                raise

    def _finish_disposition(self, operation, disposition, claim, invocation, failure):
        with self._lock:
            if (operation.disposition is not disposition or disposition.claim is not claim
                    or disposition.invocation is not invocation):
                return
            # Invalidate authority before publishing cleanup evidence.
            disposition.invocation = None
            claim.installed = False
            first_traceback = failure.__traceback__ if failure is not None else None
            try:
                if failure is not None:
                    stages = (*claim.stages.values(), *disposition.publication.values())
                    if disposition.d3 is not None:
                        stages += (disposition.d3.close,)
                    secondary = disposition.settlement_failure
                    if secondary is not None and secondary[0] is failure:
                        first_traceback = secondary[1]
                    for stage in stages:
                        secondary = stage.publication_failure
                        if secondary is not None and secondary[0] is failure:
                            first_traceback = secondary[1]
                            break
                    first_traceback = next(
                        (stage.traceback for stage in stages if stage.failure is failure),
                        first_traceback,
                    )
                self._finish_claim(claim, failure)
                if failure is not None:
                    claim.traceback = first_traceback
            except BaseException as error:
                disposition.cleanup_failure = (error, error.__traceback__)
                claim.failure = failure if failure is not None else error
                claim.traceback = first_traceback if failure is not None else error.__traceback__
                claim.state = "FAILED"
                if failure is None:
                    raise
            finally:
                if claim in self._claims:
                    self._claims.remove(claim)

    def entry_status(self) -> EntryStatus:
        with self._lock:
            if self._entry_ready_locked():
                return EntryStatus("ready")
            pending = self._entry
            operation = self._entry_operation
            attempt = getattr(self, "_entry_attempt", None)
            sealed = self._closed
        if pending is None:
            return EntryStatus("failed", "host_closed") if sealed else EntryStatus("not_started")
        if not pending.done():
            return EntryStatus("failed", "host_closed") if sealed else EntryStatus("starting")
        try:
            session = pending.result()
        except Exception as error:
            with self._lock:
                if not self._closed and self._entry is pending and self._entry_operation is operation:
                    self._entry = None
                    self._entry_operation = None
            return EntryStatus("failed", type(error).__name__)

        exact_result = (
            not sealed and operation is not None and attempt is not None and session is not None
            and attempt.submitted_future is pending
            and any(role == "session" and resource is session for role, resource in attempt.resources)
        )
        disposition = None
        claim = None
        invocation = object()
        failure = None
        try:
            with self._lock:
                if self._entry_ready_locked():
                    return EntryStatus("ready")
                sealed = self._closed
                if not sealed and exact_result:
                    try:
                        disposition = self._prepare_disposition_locked(operation, pending, attempt, session, invocation)
                    except BlockingIOError:
                        return EntryStatus("starting")
                    if disposition is not None:
                        claim = disposition.claim
                        self._install_disposition_locked(operation, disposition)
            if sealed:
                snapshot = self._session_close_snapshot(session)
                if snapshot is not None and snapshot.failure is not None:
                    raise snapshot.failure
                return EntryStatus("failed", "host_closed")
            if disposition is None:
                return EntryStatus("starting")
            self._execute_disposition(operation, disposition, invocation)
        except BaseException as error:
            failure = error
            raise
        finally:
            if claim is not None:
                self._finish_disposition(operation, disposition, claim, invocation, failure)
        with self._lock:
            if self._entry_ready_locked():
                return EntryStatus("ready")
            return EntryStatus("failed", "host_closed") if self._closed else EntryStatus("starting")

    def _delivery_binding(self):
        # Sample the Runtime outside the Gateway lock and revalidate the original custody.
        with self._lock:
            if not self._entry_ready_locked():
                return None
            operation = self._entry_operation
            disposition = operation.disposition
            session = disposition.session
            custody = self._session_custody[id(session)]
            output = custody.delivery_output
            runtime = custody.delivery_runtime
        if (not isinstance(output, InMemoryChatOutputGateway) or runtime is None
                or output.runtime_context is not runtime.context):
            return None
        try:
            generation = runtime.write_fence.restore_generation
        except Exception:
            generation = None
        with self._lock:
            if (self._entry_operation is not operation or not self._entry_ready_locked()
                    or session.runtime is not runtime or session.output is not output):
                return None
            return _DeliveryBinding(id(operation), id(disposition), disposition.attempt.attempt_id,
                                    id(session), id(runtime), generation, output._output_id,
                                    runtime.write_fence.session_id)

    @staticmethod
    def _page_binding_status(binding, expected):
        if binding is None or expected is None:
            return "UNKNOWN"
        if replace(binding, generation=None) != replace(expected, generation=None):
            return "CONFLICT"
        if binding.generation is None or expected.generation is None:
            return "UNKNOWN"
        return "BOUND" if binding.generation == expected.generation else "CONFLICT"

    def _matches_delivery_locked(self, binding):
        return (binding is not None and self._entry_ready_locked()
                and id(self._entry_operation) == binding.operation
                and id(self._entry_operation.disposition) == binding.disposition
                and id(self._active) == binding.session
                and id(self._active.runtime) == binding.runtime
                and self._active.output._output_id is binding.output)

    def delivery_evidence(self):
        """Observe original Sessions, including retired ones, without consuming any output."""
        with self._lock:
            version = self._delivery_version
            reads = tuple(self._delivery_reads)
            empty_observations = tuple(self._empty_observations.values())
            custody = tuple(self._session_custody.values())
        outputs = []
        versions = []
        coverage = "UNKNOWN" if any(read.recording_failure for read in reads) else "CURRENT"
        for record in custody:
            output = record.delivery_output
            if not isinstance(output, InMemoryChatOutputGateway):
                coverage = "UNKNOWN"
                continue
            try:
                receipts, failures = output.delivery_evidence()
            except Exception as error:
                receipts, failures = (), ((error, error.__traceback__),)
            if failures:
                coverage = "UNKNOWN"
            else:
                versions.append((output, (len(receipts), len(failures))))
            outputs.append((id(record.session), output._output_id, receipts, failures))
        for output, previous in versions:
            try:
                if output._delivery_version() != previous:
                    coverage = "STALE"
            except Exception:
                coverage = "UNKNOWN"
        with self._lock:
            if (version != self._delivery_version
                    or tuple(map(id, self._session_custody.values())) != tuple(map(id, custody))):
                coverage = "STALE"
        return _DeliveryHistory(reads, tuple(outputs), coverage, empty_observations)

    def _publish_delivery_locked(self, read):
        self._delivery_reads.append(read)

    def _retain_delivery_locked(self, read):
        try:
            self._publish_delivery_locked(read)
        except Exception as error:
            read = replace(read, outcome="UNKNOWN", recording_failure=(error, error.__traceback__))
            if self._delivery_reads and self._delivery_reads[-1].identity is read.identity:
                self._delivery_reads[-1] = read
            else:
                self._delivery_reads.append(read)
        self._delivery_version += 1
        return read

    def take_opening(self) -> str:
        """Consume the exact published Opening once, before UI presentation."""
        return self._take_opening(None, None)[0]

    def _take_opening(self, page, expected):
        binding = self._delivery_binding()
        with self._lock:
            reason = "CLOSED" if self._closed else "NOT_READY"
            read = _DeliveryRead(object(), page, binding, "opening", "UNAVAILABLE", reason=reason)
            text = ""
            if self._entry_ready_locked():
                disposition = self._entry_operation.disposition
                read = replace(read, reason=None)
                if not self._matches_delivery_locked(binding):
                    binding = None
                    read = replace(read, binding=None)
                coverage = self._page_binding_status(binding, expected if page is not None else binding)
                if coverage == "CONFLICT" or (page is not None and (binding is None or expected is None)):
                    read = replace(read, outcome=coverage)
                elif disposition.opening_consumed:
                    read = replace(read, outcome="ALREADY_CONSUMED")
                elif disposition.publication["opening"].outcome == "NOT_APPLICABLE":
                    read = replace(read, outcome="NOT_APPLICABLE")
                elif self._opening_pending:
                    item = _DeliveryItem("opening", None, 0, coverage)
                    read = replace(read, outcome="CONSUMED", items=(item,))
                    disposition.opening_consumed = True
                    text, self._opening_pending = self._opening_pending, ""
            return text, self._retain_delivery_locked(read)

    def legacy_save_worlds(self) -> tuple[WorldProjection, ...]:
        return self.catalog.legacy_worlds()

    def model_status(self):
        return self._warmup.status()

    def _validate_active_locked(self, session):
        if session is None or self._active is not session:
            raise FeatureUnavailable("尚未进入运行中的世界。")

    def retry_model_warmup(self) -> None:
        with self._lock:
            session = self._active
        with self._operation(
            "warmup", (session, self._warmup), ("view", "session"), ("start",),
            validate=lambda: self._validate_active_locked(session),
        ) as claim:
            self._run_stage(claim, "start", lambda: self._warmup.start(
                self._input_understanding_provider, retry=True,
            ))

    def submit_input(self, text: str, *, clarification_id: str | None = None,
                     new_request: bool = False) -> str:
        with self._lock:
            session = self._active

        def eligibility():
            removal = self._removal_settlement(None, input_session=session)

            def validate():
                self._require_no_removal_locked(removal)
                self._validate_active_locked(session)
            return validate

        def warmup():
            self._warmup.start(self._input_understanding_provider)
            readiness = self._warmup.status()
            if readiness.state in {"warming", "failed"}:
                raise ModelNotReady(readiness.state)

        with self._operation(
            "input", (session, self._warmup), ("view", "session"), ("warmup", "submit"),
            validate=eligibility(),
        ) as claim:
            self._run_stage(claim, "warmup", warmup, validate=eligibility())
            binding = session.runtime.context.player_session
            request = PlayerInputRequest(
                f"desktop:{uuid4().hex}", binding.session_id, session.package.world_id, text,
                clarification_id=clarification_id, new_request=new_request,
            )

            def publish(handle):
                with self._lock:
                    self._validate_active_locked(session)
                    self._handles[request.request_id] = handle
                    claim.stages["submit"].handle_published = True

            tasks = session.player_tasks
            self._run_stage(claim, "submit", lambda: tasks.submit_input(request),
                            handoff_target=(tasks, session, request), publish=publish, validate=eligibility())
        return request.request_id

    @staticmethod
    def _task_origin(session, request_id, handle):
        # Read only immutable admission facts from the original Coordinator.
        # The caller must sample outside the Gateway lock and recheck custody.
        try:
            record = session.player_tasks._record(handle)
            if (record.handle is not handle or record.request.request_id != request_id
                    or record.request.session_id != session.runtime.context.player_session.session_id):
                return None
            return _TaskOrigin(id(session), id(handle), request_id,
                               record.runtime_session_id, record.restore_generation)
        except Exception:
            return None

    def input_evidence(self):
        """One row per original input operation, including failed handoffs."""
        if _CoordinatorLock.observation_blocked() and not self._lock.held_by_current_thread():
            return None
        reentrant = self._lock.held_by_current_thread()
        with self._lock:
            generation = self._closure_generation
            version = self._delivery_version
            captured = []
            for op in self._operation_history:
                if op.scope.kind != "input":
                    continue
                stage = op.stages["submit"]
                session = op.scope.target[0]
                tasks, target, request = stage.handoff_target or (None, session, None)
                row = _InputReconciliation(
                    id(op), id(session), id(tasks) if tasks else None,
                    request.request_id if request else None, op.state, stage.outcome,
                    stage.call_returned, stage.handle_published,
                    id(stage.publication_failure[0]) if stage.publication_failure else None,
                )
                custody = self._session_custody.get(id(session))
                captured.append((row, session, tasks, target, request, stage.result, custody))
        if reentrant:
            return tuple(item[0] for item in captured)
        try:
            history = self.delivery_evidence() if captured else None
        except Exception:
            history = None
        rows = []
        for row, session, tasks, target, request, handle, custody in captured:
            if tasks is None:
                rows.append(row)
                continue
            if (target is not session or tasks is not session.player_tasks
                    or (custody is not None and custody.session is not session)):
                rows.append(replace(row, validity="CONFLICT"))
                continue
            try:
                task = tasks.request_evidence(row.request_id, request=request, handle=handle)
                if task is not None:
                    row = replace(row, task=task)
                    row = self._reconcile_output(row, request, custody, history)
                    if tasks.request_evidence(row.request_id, request=request, handle=handle) != task:
                        if row.validity != "CONFLICT":
                            row = replace(row, validity="STALE")
            except Exception:
                row = replace(row, validity="UNKNOWN")
            rows.append(row)
        # A task can finish while the request-side snapshots are being read.
        # Never certify those snapshots against an earlier output version.
        changed = False
        if history is not None:
            versions = {session: (len(receipts), len(failures))
                        for session, _, receipts, failures in history.outputs}
            for row, *_, custody in captured:
                if custody is not None and row.session in versions:
                    try:
                        if custody.delivery_output._delivery_version() != versions.pop(row.session):
                            changed = True
                    except Exception:
                        changed = True
        with self._lock:
            if changed or generation != self._closure_generation or version != self._delivery_version:
                return tuple(replace(row, validity="STALE") if row.validity != "CONFLICT"
                             else row for row in rows)
        return tuple(rows)

    @staticmethod
    def _reconcile_output(row, request, custody, history):
        task = row.task
        if task.validity == "CONFLICT":
            return replace(row, validity="CONFLICT")
        if custody is None or history is None or custody.delivery_output is None:
            return row
        owner = custody.session
        runtime = custody.delivery_runtime
        if runtime is None:
            return row
        player = runtime.context.player_session
        if (owner.runtime is not runtime or owner.output is not custody.delivery_output
                or owner.output.runtime_context is not runtime.context
                or owner.player_service is not owner.player_tasks._service
                or runtime.write_fence.session_id != task.runtime_session_id
                or player.session_id != request.session_id):
            return replace(row, validity="CONFLICT")
        # A request number selects candidates only. Join the returned issuance
        # to the exact stored copy, then to its original receipt or failure.
        # Event-only messages remain unassigned even on the same page.
        stages = {"observation": "observation_result", "narrative": "narrative_fallback",
                  "clarification": "clarification", "action_feedback": "action_feedback"}
        sink = custody.delivery_output
        with sink._delivery_lock:
            stored_by_receipt = {id(receipt): value for value, receipt in sink._accepted.values()
                                 if receipt.request_id == row.request_id}
        unverified = {f.issuance for f in task.facts if f.issuance is not None}
        conflict = False
        uncertain = False
        verified_failures = []

        def attributed(channel, stored):
            nonlocal uncertain, conflict
            stage = stages.get(channel)
            facts = [f for f in task.facts if f.stage == stage]
            token = getattr(getattr(stored, "_receipt", None), "snapshot", None)
            if (token is not None and getattr(stored, "request_id", None) == row.request_id
                    and any(f.state == "RETURNED" and f.issuance == id(token) for f in facts)):
                unverified.discard(id(token))
                return True
            if not facts and task.validity == "CURRENT" and task.outcome is not None:
                conflict = True
            else:
                uncertain = True
            return False

        receipts = []
        consumed = []
        storage_failures = []
        stale = False
        matched_output = False
        empty = next((entry for entry in history.empty_observations
                      if entry.session == row.session and entry.request_id == row.request_id), None)
        if empty is not None:
            origin = empty.origin
            if empty.handle != task.handle or (origin is not None and (
                    origin.session != row.session or origin.handle != task.handle
                    or origin.request_id != row.request_id or origin.generation != task.generation
                    or origin.runtime_session_id != task.runtime_session_id)):
                conflict = True
        for session, output, records, failures in history.outputs:
            if session != row.session:
                continue
            if output is not owner.output._output_id:
                conflict = True
                continue
            matched_output = True
            for failure in failures:
                stored = failure.stored_ref() if failure.stored_ref is not None else None
                if getattr(stored, "request_id", None) == row.request_id:
                    if (failure.runtime_session_id not in (None, task.runtime_session_id)
                            or failure.generation not in (None, task.generation)):
                        conflict = True
                    if failure.outcome != "ACCEPTED" or not attributed(failure.channel, stored):
                        continue
                    verified_failures.append(failure)
                    uncertain = True
                    storage_failures.append((failure.stored_id, failure.generation, id(failure.error)))
            for receipt in records:
                if receipt.request_id != row.request_id:
                    continue
                if (receipt.output is not output or receipt.session_id != request.session_id
                        or receipt.recipient_id != player.player_id
                        or receipt.runtime_session_id not in (None, task.runtime_session_id)
                        or receipt.generation not in (None, task.generation)):
                    conflict = True
                if receipt.outcome != "ACCEPTED":
                    continue
                if not attributed(receipt.channel, stored_by_receipt.get(id(receipt))):
                    continue
                receipts.append(receipt)
        for read in history.reads:
            if read.binding is None or read.binding.session != row.session:
                continue
            for item in (*read.items, *read.empty_results):
                source = item.source
                failure = item.storage_failure
                stored = failure.stored_ref() if failure and failure.stored_ref else None
                key = getattr(item, "request_id", None) or getattr(source, "request_id", None)
                if (key or getattr(stored, "request_id", None)) != row.request_id:
                    continue
                origin = next((o for o in read.task_origins if o.request_id == row.request_id), None)
                stale |= item.coverage == "STALE"
                if (read.binding.output is not owner.output._output_id
                        or read.binding.runtime != id(runtime)
                        or item.coverage == "CONFLICT" or (origin is not None and
                        (origin.handle != task.handle or origin.session != row.session))):
                    conflict = True
                if failure is not None:
                    if not any(failure is f for f in verified_failures):
                        uncertain = True
                        continue
                    if source is not failure.empty_result:
                        conflict = True
                        continue
                elif not any(source is receipt for receipt in receipts):
                    uncertain = True
                    continue
                consumed.append((id(read.identity), getattr(item, "ordinal", None),
                                 getattr(item, "position", None), item.coverage))
        validity = task.validity if history.coverage == "CURRENT" else history.coverage
        if uncertain or unverified or not matched_output or (empty is not None and empty.origin is None):
            validity = "UNKNOWN"
        if stale or task.validity == "STALE" or history.coverage == "STALE":
            validity = "STALE"
        return replace(row, receipts=tuple(receipts), storage_failures=tuple(storage_failures),
                       empty_observation=empty, consumption=tuple(consumed),
                       validity="CONFLICT" if conflict else validity)

    def input_status(self, request_id: str) -> PlayerInputTaskSnapshot:
        with self._lock:
            session = self._active
            handle = self._handles.get(request_id)
            sealed = self._closed
            if handle is None and sealed:
                for custody in self._session_custody.values():
                    handle = custody.handles.get(request_id)
                    if handle is not None:
                        session = custody.session
                        break
        if session is None or handle is None:
            raise KeyError(request_id)
        status = session.player_tasks.get_status(handle)
        if (isinstance(status, PlayerInputTaskSnapshot) and status.request_id == request_id
                and status.execution.value == "completed"
                and status.outcome_status == "observation_empty"):
            origin = self._task_origin(session, request_id, handle)
            with self._lock:
                custody = self._session_custody.get(id(session))
                if (custody is not None and custody.session is session
                        and custody.handles.get(request_id) is handle):
                    key = (id(session), id(handle))
                    if key not in self._empty_observations:
                        self._empty_observations[key] = _EmptyObservation(*key, request_id, origin)
                        self._delivery_version += 1
        if sealed or not input_diagnostics_enabled() or status.execution.value in {"accepted", "running"}:
            return status

        signature = (status.execution.value, status.delivery.value,
                     status.outcome_status, status.recovery_code)
        try:
            with self._operation("input_diagnostic", (session, handle), ("diagnostic",), ("emit",)) as claim:
                def emit():
                    with self._lock:
                        if self._diagnosed_terminal_inputs.get(request_id) == signature:
                            return
                    emit_input_diagnostic(request_id, "gateway_terminal",
                                          execution=status.execution.value,
                                          delivery=status.delivery.value,
                                          outcome_status=status.outcome_status,
                                          recovery_code=status.recovery_code)
                    with self._lock:
                        self._diagnosed_terminal_inputs[request_id] = signature
                self._run_stage(claim, "emit", emit)
        except Exception:
            pass
        return status

    def retry_display(self, request_id: str) -> None:
        """Retry delivery without rerunning the completed player action."""
        with self._lock:
            session = self._active
            handle = self._handles.get(request_id)
        if session is None or handle is None:
            raise KeyError(request_id)
        with self._operation(
            "retry_display", (session, handle), ("session",), ("submit",),
            validate=lambda: self._validate_active_locked(session),
        ) as claim:
            tasks = session.player_tasks
            self._run_stage(claim, "submit", lambda: tasks.retry_presentation(handle),
                            handoff_target=(tasks, session, handle))

    def read_display(self) -> tuple[DisplayEntry, ...]:
        return self._consume_display(None, None)[0]

    def _consume_display(self, page, expected):
        binding = self._delivery_binding()
        read = _DeliveryRead(object(), page, binding, "display", "UNAVAILABLE")
        with self._lock:
            session = self._active
            if self._closed or session is None:
                read = replace(read, reason="CLOSED" if self._closed else "NO_SESSION")
                self._retain_delivery_locked(read)
                return (), read
            if not self._matches_delivery_locked(binding):
                binding = None
                read = replace(read, binding=None)
            coverage = self._page_binding_status(binding, expected if page is not None else binding)
            if coverage == "CONFLICT" or (page is not None and (binding is None or expected is None)):
                read = replace(read, outcome=coverage)
                self._retain_delivery_locked(read)
                return (), read
            if coverage == "UNKNOWN":
                read = replace(read, reason="SOURCE_UNVERIFIED")
        claim = None
        try:
            with self._operation("display", (session,), ("session",), ("consume",),
                                 validate=lambda: self._validate_active_locked(session)) as claim:
                read = replace(read, claim=id(claim))

                def consume():
                    nonlocal read
                    entries, read = self._read_display(session, read)
                    return entries

                entries = self._run_stage(claim, "consume", consume)
        except BaseException as error:
            stage = claim.stages["consume"] if claim is not None else None
            outcome = "DENIED" if stage is None or not stage.invoked else "UNKNOWN"
            failure = (error, error.__traceback__)
            if stage is not None and stage.publication_failure is not None:
                failure = stage.publication_failure
            elif stage is not None and stage.failure is not None:
                failure = (stage.failure, stage.traceback)
            reason = "CONFLICT" if isinstance(error, BlockingIOError) else type(error).__name__
            read = replace(read, outcome=outcome, reason=reason, failure=failure)
            with self._lock:
                self._retain_delivery_locked(read)
            if isinstance(error, (FeatureUnavailable, BlockingIOError)):
                return (), read
            raise
        with self._lock:
            return entries, self._retain_delivery_locked(read)

    def _read_display(self, session, read):
        player_id = session.runtime.context.player_session.player_id
        output = session.output
        if isinstance(output, InMemoryChatOutputGateway):
            channels = output._display_snapshot(player_id)
        else:
            # Legacy adapters expose no exact source association.
            channels = (
                tuple((item, None, None) for item in output.messages_for(player_id)),
                tuple((item, None, None) for item in output.narrative_fallbacks_for(player_id)),
                tuple((item, None, None) for item in output.clarifications_for(player_id)),
                tuple((item, None, None) for item in output.observation_results_for(player_id)),
                tuple((item, None, None) for item in output.action_feedback_for(player_id)),
            )
        facts, narratives, clarifications, observations, feedback = channels
        events = tuple(
            (message, receipt, failure, ordinal)
            for batch, receipt, failure in facts
            for ordinal, message in enumerate(batch.messages)
        ) if isinstance(output, InMemoryChatOutputGateway) else tuple(
            (message, None, None, 0) for message, _, _ in facts
        )
        with self._lock:
            self._validate_active_locked(session)
            before = self._display_counts
            session_handles = dict(self._handles)
        counts = (len(events), len(narratives), len(clarifications), len(observations), len(feedback))
        entries, items = [], []
        origins = {}

        def source_coverage(receipt, failure, channel, request_id, ordinal):
            if request_id in session_handles and request_id not in origins:
                origins[request_id] = self._task_origin(session, request_id, session_handles[request_id])
            origin = origins.get(request_id)
            binding = read.binding
            if binding is None:
                return "UNKNOWN"
            # Admission and storage facts survive a failed receipt publication.
            for original in (origin, failure, receipt):
                if original is None:
                    continue
                if (original.runtime_session_id is not None
                        and original.runtime_session_id != binding.runtime_session_id):
                    return "CONFLICT"
                if (original.generation is not None and binding.generation is not None
                        and original.generation != binding.generation):
                    return "CONFLICT"
            if receipt is None:
                return "UNKNOWN"
            count_matches = receipt.count == 0 if ordinal is None else ordinal < receipt.count
            if (receipt.output is not binding.output or receipt.channel != channel
                    or receipt.recipient_id != player_id
                    or receipt.session_id != session.runtime.context.player_session.session_id
                    or receipt.request_id != request_id or not count_matches):
                return "CONFLICT"
            if receipt.outcome != "ACCEPTED" or read.reason == "SOURCE_UNVERIFIED":
                return "UNKNOWN"
            if request_id in session_handles and origin is None:
                return "UNKNOWN"
            return "BOUND"

        def project(entry, receipt, failure, ordinal=0):
            entries.append(entry)
            channel = "event" if entry.kind in {"fact", "dialogue"} else entry.kind
            coverage = source_coverage(receipt, failure, channel, entry.request_id, ordinal)
            items.append(_DeliveryItem(entry.kind, receipt, ordinal, coverage, failure))

        for message, receipt, failure, ordinal in events[before[0]:]:
            kind = "dialogue" if message.visibility_scope == "dialogue" else "fact"
            project(DisplayEntry(kind, message.content), receipt, failure, ordinal)
        for message, receipt, failure in narratives[before[1]:]:
            project(DisplayEntry("narrative", message.content, message.request_id), receipt, failure)
        for message, receipt, failure in clarifications[before[2]:]:
            project(DisplayEntry("clarification", _desktop_clarification(message), message.request_id), receipt, failure)
        for result, receipt, failure in observations[before[3]:]:
            for ordinal, message in enumerate(result.batch.messages):
                project(DisplayEntry("observation", message.content, result.request_id), receipt, failure, ordinal)
        for message, receipt, failure in feedback[before[4]:]:
            project(DisplayEntry("action_feedback", message.content, message.request_id), receipt, failure)
        empty = tuple(
            _EmptyResult(result.request_id, position, receipt,
                         source_coverage(receipt, failure, "observation", result.request_id, None),
                         storage_failure=failure)
            for position, (result, receipt, failure) in enumerate(observations[before[3]:], start=before[3])
            if not result.batch.messages
        )
        current = self._delivery_binding()
        with self._lock:
            self._validate_active_locked(session)
            if (read.binding != current or not self._matches_delivery_locked(current)
                    or any(self._handles.get(key) is not session_handles[key] for key in origins)):
                items = [replace(item, coverage="STALE") if item.coverage == "BOUND" else item
                         for item in items]
                empty = tuple(replace(result, coverage="STALE") if result.coverage == "BOUND" else result
                              for result in empty)
            read = replace(read, before=before, after=counts, items=tuple(items), empty_results=empty,
                           task_origins=tuple(origin for origin in origins.values() if origin is not None),
                           outcome="CONSUMED" if counts != before else "EMPTY",
                           cursor_advanced=counts != before)
            self._display_counts = counts
        return tuple(entries), read

    def available_targets(self, world_id: str) -> tuple[str, ...]:
        with self._lock:
            active = self._active
        if active is None or active.package.world_id != world_id:
            return ()
        return active.player_service.available_targets()

    def _leave_slots(self):
        return self._future_slot("_entry"), self._future_slot("_save")

    def _leave_operation(self, kind, session, slots, *, selection=(), validate=None):
        def check():
            if self._active is not session:
                raise FeatureUnavailable("会话已变化。")
            self._require_idle_slot_locked("_entry", slots[0], FeatureUnavailable("世界仍在启动中。"))
            self._require_idle_slot_locked("_save", slots[1], FeatureUnavailable("存档仍在创建中。"))
            if validate is not None:
                validate()
        return self._operation(
            kind, (session, self._warmup, *selection), ("lifecycle", "session", "binding", "view", "save"),
            ("session_close", "foreground_detach", "view_detach", "display_reset"), validate=check,
        )

    def _retire_session(self, session, *, leaving):
        with self._lock:
            if self._active is not session:
                raise FeatureUnavailable("会话已变化。")
            if session is not None and id(session) not in self._session_custody:
                self._session_custody[id(session)] = _SessionCustody(session, None, self._handles)
            self._closure_generation += 1
            self._active = None
            self._handles = {}
            if leaving:
                self._entry = None
                self._entry_operation = None
                self._opening_pending = ""

    @staticmethod
    def _session_close_snapshot(session):
        reader = getattr(session, "_close_snapshot", None)
        return reader() if callable(reader) else None

    def _close_session_stage(self, claim, session):
        snapshot = self._session_close_snapshot(session)
        if session is not None and (snapshot is None or snapshot.state == "NOT_STARTED"):
            self._run_stage(claim, "session_close", session.close)
            return
        failure = snapshot.failure if snapshot is not None else None
        if session is None:
            outcome = "NOT_APPLICABLE"
        elif snapshot.state == "RETURNED":
            outcome = "ALREADY_RETURNED"
        else:
            outcome = "PRIOR_FAILURE" if failure is not None else "UNKNOWN"
        with self._lock:
            stage = claim.stages["session_close"]
            stage.state, stage.outcome = "NOT_ENTERED", outcome
            if failure is not None:
                stage.failure, stage.traceback = failure, snapshot.traceback
        if failure is not None:
            raise failure
        if outcome == "UNKNOWN":
            raise BlockingIOError("Session close outcome is unresolved")

    def _leave_claimed(self, claim, session):
        target, view, *_ = claim.scope.target
        if target is not session or claim.scope.kind not in {"leave", "remove_instance"}:
            raise PermissionError("leave is outside the Gateway operation claim")
        with self._lock:
            if claim not in self._active_claims_locked() or claim.owner != get_ident():
                raise PermissionError("Gateway leave claim has a different owner")
        self._close_session_stage(claim, session)
        self._run_stage(claim, "foreground_detach", lambda: self._retire_session(session, leaving=True))
        self._run_stage(claim, "view_detach", view.detach)
        self._run_stage(claim, "display_reset",
                        lambda: self._publish_slot("_display_counts", (0, 0, 0, 0, 0)))

    def leave_world(self) -> None:
        """End a fresh in-memory session; no save or restore is implied."""
        slots = self._leave_slots()
        with self._lock:
            active = self._active
        with self._leave_operation("leave", active, slots) as claim:
            self._leave_claimed(claim, active)

    @staticmethod
    def _lifecycle_future(result):
        candidate = result[1] if type(result) is tuple and len(result) == 2 else result
        if not isinstance(candidate, Future):
            return None
        if not candidate.done():
            return id(candidate), "PENDING", None
        if candidate.cancelled():
            return id(candidate), "CANCELLED", None
        error = candidate.exception()
        return id(candidate), "FAILED" if error is not None else "SUCCEEDED", (
            id(error) if error is not None else None
        )

    def _continuation_paths(self) -> tuple[_PathEvidence, ...] | None:
        """Inspect original claims only; never consult the current foreground as a substitute."""
        if _CoordinatorLock.observation_blocked() or _AttemptLock.observation_blocked():
            return None

        def failure_id(error):
            return id(error) if error is not None else None

        with self._lock:
            paths = []
            pending_session = None
            history = self._operation_history
            close = self._close_operation
            if close is not None:
                collisions = []
                status = "VALID" if self._closed and close in history else "UNKNOWN"
                for scope, stages in self._close_collision:
                    matches = tuple(id(op) for op in history if op.scope is scope)
                    if len(matches) > 1:
                        status = "CONFLICT"
                    elif not matches and status == "VALID":
                        status = "UNKNOWN"
                    collisions.append((matches, stages))
                active, view, executor = close.scope.target
                if view is not self._warmup or executor is not self._executor:
                    status = "CONFLICT"
                retired = close.state == "FAILED" and not close.installed and close.failure is not None
                for name, stage in close.stages.items():
                    required = name in ("view_close", "executor_shutdown") or active is not None
                    unentered = stage.state == stage.outcome == "NOT_ENTERED" and not stage.invoked
                    residual = ("NONE" if stage.outcome in ("RETURNED", "NOT_APPLICABLE", "ALREADY_RETURNED")
                                else "OUTSTANDING" if required and unentered else "UNKNOWN")
                    if name == "session_close" and unentered and active is not None:
                        # The Close stage and the physical effect have different owners
                        # when an incumbent leave wins. Pin the original target only.
                        incumbents = tuple(id(op) for op in self._active_claims_locked()
                                           if op is not close and op.scope.kind in ("leave", "remove_instance")
                                           and op.scope.target[0] is active and op.state == "ENTERED")
                        pending_session = len(paths), active, incumbents
                        residual = "UNKNOWN"
                    # Only the one-shot shutdown dispatch *of this Close* has an
                    # exhaustive single path. This says nothing about termination.
                    exclusive = (name == "executor_shutdown" and close.scope.kind == "close"
                                 and name in close.scope.stages and executor is not None)
                    paths.append(_PathEvidence(
                        "S2", id(close), name, (id(close), id(stage)),
                        "EXPIRED" if retired else "UNKNOWN",
                        (stage.state, stage.outcome, stage.invoked), residual,
                        (close.state, close.installed, tuple(map(id, close.scope.target)),
                         tuple(collisions), failure_id(close.failure), failure_id(stage.failure)),
                        "CONFLICT" if stage.invoked and stage.state == "NOT_ENTERED" else status,
                        exclusive))
            for op in history:
                d = op.disposition
                if d is None:
                    continue
                claim = d.claim
                domain = claim.stages["disposition"]
                status = "VALID"
                registered = self._creation_attempts.get(d.attempt.attempt_id)
                handoff = op.stages["submit"].handoff_target
                if (not self._matches_disposition(op, d) or d.attempt.owner_id != self._creation_owner_id
                        or registered is not None and registered is not d.attempt
                        or len(handoff) >= 2 and handoff[1] is not d.attempt
                        or d.domain_confirmed and not domain.invoked):
                    status = "CONFLICT"
                elif (registered is None or claim not in history or claim.scope.kind != "entry_result"
                      or len(handoff) < 2):
                    status = "UNKNOWN"
                live = claim in self._active_claims_locked()
                # A missing token alone is not evidence of prior qualification.
                ended = (d.invocation is None and not claim.installed and not live
                         and claim.state in ("RETURNED", "FAILED")
                         and domain.state in ("EFFECT_ENTERED", "OUTCOME_PUBLISHED"))
                eligibility = ("EXPIRED" if ended else "INCUMBENT" if live and
                               d.invocation is not None and claim.state == "ENTERED" else "UNKNOWN")
                binding = (id(d), id(claim), id(d.invocation) if d.invocation is not None else None)
                facts = (id(d.attempt), id(d.future), id(d.session), claim.state, claim.installed,
                         d.decision, d.domain_confirmed, d.publication_terminal, d.publication_exit,
                         failure_id(claim.failure), failure_id(d.cleanup_failure), failure_id(d.settlement_failure))
                paths.append(_PathEvidence(
                    "S1", id(op), "disposition", binding, eligibility,
                    (domain.state, domain.outcome, domain.invoked),
                    "NONE" if d.domain_confirmed else "OUTSTANDING" if ended and not domain.invoked
                    and domain.state == "EFFECT_ENTERED" else "UNKNOWN", facts, status))
                for name, stage in d.publication.items():
                    paths.append(_PathEvidence(
                        "S3", id(op), name, binding, eligibility,
                        (stage.state, stage.outcome, stage.invoked),
                        "NONE" if stage.outcome in ("RETURNED", "NOT_APPLICABLE") else "UNKNOWN",
                        (*facts, failure_id(stage.failure), failure_id(stage.publication_failure)), status))
                grant = d.d3
                if grant is not None:
                    if (grant.operation is not op or grant.claim is not claim or grant.cutoff is not close
                            or grant.attempt is not d.attempt or grant.session is not d.session
                            or grant.future is not d.future or d.decision != "ADOPT"):
                        status = "CONFLICT"
                    stage = grant.close
                    consumed = stage.state != "NOT_ENTERED"
                    paths.append(_PathEvidence(
                        "S3", id(op), "d3_close", (*binding, id(grant)),
                        "CONSUMED" if consumed else "EXPIRED" if ended else "CONDITIONAL"
                        if eligibility == "INCUMBENT" else "UNKNOWN",
                        (stage.state, stage.outcome, stage.invoked),
                        "NONE" if stage.outcome == "RETURNED" else "UNKNOWN",
                        (*facts, id(grant.cutoff), failure_id(stage.failure), failure_id(stage.publication_failure)), status))
        if pending_session is not None:
            index, session, incumbents = pending_session
            path = paths[index]
            # Nonblocking projection of the Session close facts, outside Gateway.
            # Include them in both passes so a late return invalidates the old cut.
            if isinstance(session, NewWorldSession) and session._close_lock.acquire(blocking=False):
                try:
                    state = session._close_state
                    steps = (session._coordinator_close, session._runtime_freeze)
                    error = failure_id(session._close_failure)
                finally:
                    session._close_lock.release()
                residual = "UNKNOWN"
                validity = path.validity
                if state == "RETURNED":
                    if steps == ("RETURNED", "RETURNED") and error is None:
                        residual = "NONE"
                    else:
                        validity = "CONFLICT"
                elif (state == "NOT_STARTED" and not incumbents and error is None
                      and steps == ("NOT_ENTERED", "NOT_ENTERED")):
                    residual = "OUTSTANDING"
                paths[index] = replace(path, validity=validity, residual=residual,
                                       facts=(*path.facts, (incumbents, state, steps, error)))
        return tuple(paths)

    def _diagnostic_sources(self):
        """Pin original owners for a single read. Never resolve via the active Session."""
        with self._lock:
            attempts = {id(a): a for a in self._creation_attempts.values()}
            for operation in self._operation_history:
                stage = operation.stages.get("attempt")
                if stage is not None and isinstance(stage.result, CreationAttempt):
                    attempts[id(stage.result)] = stage.result
                if operation.disposition is not None:
                    a = operation.disposition.attempt
                    attempts[id(a)] = a
            custody = tuple((key, item.session, item.attempt, item.delivery_runtime,
                             item.delivery_output) for key, item in self._session_custody.items())
            for _, _, attempt, _, _ in custody:
                if attempt is not None:
                    attempts[id(attempt)] = attempt
            return (self._closure_generation, self._closure_identity_locked(),
                    self._delivery_version, tuple(attempts.values()), custody, self._warmup)

    def lifecycle_evidence(self) -> _GatewayLifecycleEvidence:
        reentrant = self._lock._is_owned()
        with self._lock:
            close = self._close_operation
            selected = close.scope.target[0] if close is not None else None
            generation = self._closure_generation
            parent_facts = self._closure_identity_locked()
            operations, d3 = [], []
            for op in self._operation_history:
                disposition = op.disposition
                published = None
                if disposition is not None:
                    published = (
                        id(disposition.future), disposition.attempt.attempt_id,
                        id(disposition.session), disposition.decision, disposition.claim.owner,
                        disposition.claim.stages["disposition"].outcome,
                        tuple((name, s.state, s.outcome, id(s.failure) if s.failure is not None else None)
                              for name, s in disposition.publication.items()),
                        disposition.readiness_established, disposition.opening_consumed,
                    )
                    if (disposition.decision == "ADOPT" and disposition.domain_confirmed
                            and not disposition.readiness_established):
                        d3.append((id(op), id(disposition.session),
                                   "SELECTED" if selected is disposition.session else "UNSELECTED"))
                stages = tuple(
                    (name, stage.state, stage.outcome, stage.callable_state, stage.result,
                     tuple(id(error) for error in (
                         stage.failure,
                         stage.publication_failure[0] if stage.publication_failure else None,
                     ) if error is not None),
                     tuple(id(target) for target in stage.handoff_target),
                     stage.callback_registration, stage.external_entry, stage.call_returned,
                     next((target.request_id for target in stage.handoff_target
                           if isinstance(target, PlayerInputRequest)), None))
                    for name, stage in op.stages.items()
                )
                failures = tuple(id(error) for error in (
                    op.failure, op.worker_failure[0] if op.worker_failure else None,
                ) if error is not None)
                operations.append((
                    id(op), op.scope.kind, op.owner, op.state,
                    tuple(id(target) for target in op.scope.target), stages, failures, published, op.installed,
                    id(op.installation_cleanup_failure[0]) if op.installation_cleanup_failure else None,
                ))
            attempts = dict(self._creation_attempts)
            dispositions = []
            for operation in self._operation_history:
                stage = operation.stages.get("attempt")
                if stage is not None and isinstance(stage.result, CreationAttempt):
                    attempts.setdefault(stage.result.attempt_id, stage.result)
                if operation.disposition is not None:
                    dispositions.append(operation.disposition)
            attempts = tuple(attempts.values())
            sessions = tuple(item.session for item in self._session_custody.values())
            admission = "SUCCEEDED" if self._closed else "UNKNOWN"
        history = getattr(self, "_worker_history", None)
        workers = history.observe(self, reentrant) if history is not None else _WorkerSnapshot()

        def sample_future(result):
            if not reentrant:
                return self._lifecycle_future(result)
            candidate = result[1] if type(result) is tuple and len(result) == 2 else result
            return (id(candidate), "UNKNOWN", None) if isinstance(candidate, Future) else None

        observed = tuple(
            _GatewayOperationEvidence(
                identity, kind, caller, state, target_ids,
                tuple(_GatewayStageEvidence(name, phase, outcome, worker,
                                            id(result) if result is not None else None,
                                            sample_future(result), stage_failures, targets,
                                            registration, external_entry, call_returned, request_id,
                                            result.value if isinstance(result, PlayerInputTaskHandle) else None)
                      for name, phase, outcome, worker, result, stage_failures, targets,
                      registration, external_entry, call_returned, request_id in stages),
                failures, disposition, installed, cleanup_failure,
            )
            for (identity, kind, caller, state, target_ids, stages, failures,
                 disposition, installed, cleanup_failure) in operations
        )
        if reentrant:
            # The caller still owns the outer lock. Do not enter child locks.
            return _GatewayLifecycleEvidence(
                id(self), admission, "UNKNOWN", observed, (), (), tuple(d3), None,
                closure_generation=generation, worker_snapshot=workers,
            )
        attempt_evidence = tuple(
            (attempt.attempt_id, attempt.owner_id, id(future) if future is not None else None,
             tuple(name for name, _ in attempt.execution_evidence),
             tuple(id(item.error) for item in attempt.failures), attempt.release_blockers)
            for attempt in attempts for future in (attempt.submitted_future,)
        )
        attempt_closure = tuple((attempt, attempt.local_closure_evidence()) for attempt in attempts)
        session_evidence = []
        session_snapshots = []
        coordinator_snapshots = {}
        coordinators = {}
        for session in sessions:
            snapshot = self._session_close_snapshot(session)
            tasks = getattr(session, "player_tasks", None)
            session_snapshots.append((session, snapshot, tasks))
            observe = getattr(tasks, "lifecycle_evidence", None)
            coordinator = observe() if callable(observe) else None
            if coordinator is not None:
                coordinator_snapshots[id(tasks)] = coordinator
                coordinators[id(tasks)] = tasks
            session_evidence.append((
                id(session),
                (snapshot.state, snapshot.coordinator_close, snapshot.runtime_freeze,
                 id(snapshot.failure) if snapshot.failure is not None else None)
                if snapshot is not None else None,
                coordinator,
            ))
        retained = []
        construction_stages = []
        construction_publication_failures = []
        for attempt in attempts:
            stages = attempt.construction_stages
            by_role = {role: (resource, initialization)
                       for role, resource, _, _, initialization, _ in stages}
            construction_publication_failures.extend(
                (attempt.attempt_id, role, id(resource) if resource is not None else None,
                 id(legacy.error) if legacy is not None else None,
                 tuple(id(failure.error) for failure in secondary))
                for role, resource, legacy, secondary in attempt.construction_publication_failures
            )
            construction_stages.extend(
                (attempt.attempt_id, role, id(resource) if resource is not None else None,
                 allocation, factory_return, initialization, publication)
                for role, resource, allocation, factory_return, initialization, publication
                in stages
            )
            constructions = {role: (resource, state, failure)
                             for role, resource, state, failure in attempt.construction_evidence}
            resources = {role: (resource, events)
                         for role, resource, events in attempt.resource_evidence}
            for disposition in dispositions:
                if disposition.attempt is attempt:
                    resources.setdefault("session", (disposition.session, ()))
            for role in dict.fromkeys((*constructions, *resources)):
                resource, events = resources.get(role, (None, ()))
                constructed, state, failure = constructions.get(role, (None, "UNKNOWN", None))
                if constructed is not None and constructed is not resource:
                    retained.append((attempt.attempt_id, role, id(constructed), state,
                                     id(failure.error) if failure is not None else None, (), None))
                    if resource is None:
                        continue
                    state, failure = "UNKNOWN", None
                stage_resource, initialization = by_role.get(role, (None, "UNKNOWN"))
                if stage_resource is not None and stage_resource is not resource:
                    # Do not combine an earlier role publication with a different construction.
                    initialized = False
                elif initialization != "UNKNOWN":
                    initialized = resource is not None and stage_resource is resource and initialization == "RETURNED"
                else:
                    initialized = any(fact == "initialized" for fact, _ in events)
                observation = None
                if role == "task_coordinator" and initialized:
                    if id(resource) not in coordinator_snapshots:
                        coordinator_snapshots[id(resource)] = resource.lifecycle_evidence()
                    observation = coordinator_snapshots[id(resource)]
                    coordinators[id(resource)] = resource
                elif role == "session" and initialized:
                    snapshot = self._session_close_snapshot(resource)
                    if snapshot is not None:
                        observation = (snapshot.state, snapshot.coordinator_close, snapshot.runtime_freeze,
                                       id(snapshot.failure) if snapshot.failure is not None else None)
                retained.append((attempt.attempt_id, role, id(resource) if resource is not None else None,
                                 state, id(failure.error) if failure is not None else None,
                                 tuple(fact for fact, _ in events), observation))
        warmup = self._warmup.lifecycle_evidence()
        valid = all(attempt.local_closure_evidence() == evidence for attempt, evidence in attempt_closure)
        retained_sessions = {entry[2] for entry in retained if entry[1] == "session"}
        valid = valid and all(
            self._session_close_snapshot(session) == snapshot
            and getattr(session, "player_tasks", None) is tasks
            for session, snapshot, tasks in session_snapshots
        )
        valid = valid and all(
            isinstance(tasks, PlayerInputTaskCoordinator)
            and tasks._closure_evidence_current(coordinator_snapshots[identity])
            for identity, tasks in coordinators.items()
        )
        with self._lock:
            valid = valid and generation == self._closure_generation and parent_facts == self._closure_identity_locked()
        producer_blockers, child_blockers = self._closure_blockers(
            admission, observed, attempt_closure, session_snapshots, retained_sessions, coordinator_snapshots,
        )
        return _GatewayLifecycleEvidence(
            id(self), admission, "UNKNOWN", observed, attempt_evidence,
            tuple(session_evidence), tuple(d3), warmup,
            retained_resources=tuple(retained),
            construction_stages=tuple(construction_stages),
            construction_publication_failures=tuple(construction_publication_failures),
            closure_generation=generation,
            closure_validity="VALID" if valid else "STALE",
            producer_exclusion="EXCLUDED" if valid and not producer_blockers else "UNKNOWN",
            child_settlement="SETTLED" if valid and not child_blockers else "UNRESOLVED",
            closure_blockers=(*producer_blockers, *child_blockers),
            worker_snapshot=workers,
        )

    def _closure_identity_locked(self):
        return (
            self._closed, id(self._active), id(self._close_operation),
            tuple((key, id(value), id(value.session), id(value.attempt))
                  for key, value in self._session_custody.items()),
            tuple((key, id(value)) for key, value in self._creation_attempts.items()),
            tuple((id(op), op.state, op.installed, id(op.disposition),
                   tuple((stage.state, stage.outcome, stage.callable_state, id(stage.result),
                          stage.callback_registration, stage.external_entry, stage.call_returned)
                         for stage in op.stages.values()),
                   None if op.disposition is None else (
                       op.disposition.publication_exit, op.disposition.publication_terminal,
                       id(op.disposition.invocation), op.disposition.readiness_established,
                       tuple((stage.state, stage.outcome, id(stage.result))
                             for stage in op.disposition.publication.values()),
                       None if op.disposition.d3 is None else (
                           op.disposition.d3.close.state, op.disposition.d3.close.outcome,
                       ),
                   ))
                  for op in self._operation_history),
        )

    @staticmethod
    def _closure_blockers(admission, operations, attempts, sessions, retained_sessions, coordinators):
        producers = []
        children = []
        if admission != "SUCCEEDED":
            producers.append("gateway_admission")
        for operation in operations:
            if operation.installed or operation.state in {"RESERVED", "ENTERED"}:
                producers.append(f"claim:{operation.identity}")
            for stage in operation.stages:
                if (operation.kind == "close" and stage.state == "NOT_ENTERED"
                        and stage.outcome not in {"NOT_APPLICABLE", "ALREADY_RETURNED", "PRIOR_FAILURE", "UNKNOWN"}):
                    children.append(f"close_unentered:{operation.identity}:{stage.name}")
                if stage.state in {"RESERVED", "EFFECT_ENTERED", "HANDOFF_ENTERED", "OUTCOME_PENDING"}:
                    producers.append(f"stage:{operation.identity}:{stage.name}")
                if stage.outcome in {"UNKNOWN", "RAISED_UNKNOWN", "PRIOR_FAILURE"}:
                    if stage.name == "submit" and stage.external_entry is not False:
                        producers.append(f"handoff:{operation.identity}")
                    children.append(f"outcome:{operation.identity}:{stage.name}")
                if operation.kind in {"input", "retry_display"} and stage.name == "submit" and stage.outcome == "RETURNED":
                    coordinator = coordinators.get(stage.target_ids[0]) if stage.target_ids else None
                    if coordinator is None or not any(
                        task.handle == stage.task_handle and task.request_id == stage.request_id
                        if operation.kind == "input" else
                        any(view == stage.result_id for _, view, _, _ in task.callbacks)
                        for task in getattr(coordinator, "tasks", ())
                    ):
                        children.append(f"coordinator_handoff:{operation.identity}")
                elif stage.future is not None and (
                    stage.future[1] == "PENDING"
                    or stage.state != "NOT_ENTERED"
                    and stage.callable_state not in {"SUCCEEDED", "FAILED"} and not (
                        stage.future[1] == "CANCELLED" and stage.callable_state == "NOT_ENTERED"
                    )
                ):
                    producers.append(f"work:{operation.identity}:{stage.name}")
                    children.append(f"work:{operation.identity}:{stage.name}")
        for attempt, evidence in attempts:
            not_submitted = any(
                operation.kind == "creation"
                and any(stage.name == "attempt" and stage.result_id == id(attempt)
                        for stage in operation.stages)
                and any(stage.name == "submit" and stage.state == "NOT_ENTERED"
                        for stage in operation.stages)
                for operation in operations
            )
            confirmed_empty = not_submitted and not (
                evidence.future_id or evidence.worker_started or evidence.resources or evidence.construction
            )
            if not evidence.producers_excluded and not confirmed_empty:
                producers.append(f"attempt:{attempt.attempt_id}")
            if evidence.coverage_gaps or evidence.result_id is not None and not evidence.adopted:
                children.append(f"attempt_coverage:{attempt.attempt_id}")
        for session, snapshot, tasks in sessions:
            if snapshot is None or snapshot.state not in {"RETURNED", "FAILED"}:
                producers.append(f"session:{id(session)}")
            if (snapshot is None or snapshot.state != "RETURNED"
                    or snapshot.coordinator_close != "RETURNED" or snapshot.runtime_freeze != "RETURNED"
                    or id(tasks) not in coordinators):
                children.append(f"session:{id(session)}")
        for identity in retained_sessions.difference(id(session) for session, _, _ in sessions):
            children.append(f"unpublished_session:{identity}")
        for identity, evidence in coordinators.items():
            if getattr(evidence, "producer_exclusion", None) != "EXCLUDED":
                producers.append(f"coordinator:{identity}")
            if not getattr(evidence, "local_scope_closed", False):
                children.append(f"coordinator:{identity}")
        return tuple(producers), tuple(children)

    def _close_snapshot(self) -> _CloseSnapshot:
        with self._lock:
            claim = self._close_operation
            session = claim.scope.target[0] if claim is not None else None
            custody = self._session_custody.get(id(session))
            stages = tuple(
                (name, stage.state, stage.outcome, stage.failure, stage.traceback, stage.publication_failure)
                for name, stage in claim.stages.items()
            ) if claim is not None else ()
            facts = (self._closed, claim.state if claim is not None else "NOT_STARTED",
                     session, custody.attempt if custody is not None else None, stages,
                     self._close_collision, claim.failure if claim is not None else None,
                     claim.traceback if claim is not None else None)
            retired = tuple(
                (item.session, item.attempt, tuple(item.handles.items()))
                for item in self._session_custody.values() if item.session is not self._active
            )
            incumbent_count = sum(item is not claim and item.state == "ENTERED" for item in self._active_claims_locked())
            operations = tuple(
                (item.scope, item.state, item.failure, item.traceback, item.worker_failure,
                 tuple((name, stage.state, stage.outcome, stage.result, stage.failure,
                        stage.traceback, stage.publication_failure, stage.handoff_target)
                       for name, stage in item.stages.items()),
                 item.disposition.snapshot() if item.disposition is not None else None)
                for item in self._operation_history if item is not claim
            )
            d3_closes = tuple(
                (id(item), disposition.d3.session, disposition.d3.attempt, disposition.publication_terminal,
                 disposition.publication_exit,
                 ("CONSUMED" if close.state != "NOT_ENTERED" else
                  "EXPIRED" if disposition.invocation is None else "CONDITIONAL"),
                 close.state, close.outcome, close.invoked, close.result,
                 close.failure, close.traceback, close.publication_failure,
                 disposition.settlement_failure, disposition.cleanup_failure)
                for item in self._operation_history
                if (disposition := item.disposition) is not None and disposition.d3 is not None
                for close in (disposition.d3.close,)
            )
        return _CloseSnapshot(*facts, self._session_close_snapshot(session), retired,
                              incumbent_count, operations, d3_closes)

    def close(self) -> None:
        grant_failure = None
        with self._lock:
            claim = self._close_operation
            if claim is not None:
                if claim.state == "RETURNED":
                    return
                if claim.state in {"RESERVED", "ENTERED"}:
                    raise BlockingIOError("Gateway close is already in progress")
                failure = claim.failure
            else:
                failure = None
                active = self._active
                scope = _OperationScope(
                    "close", (active, self._warmup, self._executor), frozenset(("lifecycle",)),
                    ("view_close", "foreground_detach", "session_close", "executor_shutdown"),
                )
                claim = _Operation(scope, get_ident(), {name: _Stage() for name in scope.stages})
                self._close_operation = claim
                try:
                    self._operation_history.append(claim)
                    if active is not None and id(active) not in self._session_custody:
                        self._session_custody[id(active)] = _SessionCustody(active, None, self._handles)
                    self._closure_generation += 1
                    self._closed = True
                    self._close_collision = tuple(
                        (other.scope, tuple((name, stage.state, stage.outcome)
                                            for name, stage in other.stages.items()))
                        for other in self._active_claims_locked() if other.state == "ENTERED"
                    )
                    self._claims.append(claim)
                    claim.installed = True
                    if self._close_collision:
                        try:
                            candidate = self._prepare_d3_grant_locked(claim)
                            if candidate is not None:
                                disposition, grant = candidate
                                disposition.d3 = grant
                        except BaseException as error:
                            grant_failure = (error, error.__traceback__)
                    else:
                        self._opening_pending = ""
                        self._enter_stage_locked(claim, "view_close")
                except BaseException as error:
                    self._retire_failed_installation(claim, error)
                    raise
        if failure is not None:
            raise failure

        active, view, executor = claim.scope.target
        try:
            if grant_failure is not None:
                raise grant_failure[0]
            if self._close_collision:
                raise BlockingIOError("Gateway close collided with an incumbent operation")
            self._run_stage(claim, "view_close", view.close, entered=True)
            self._run_stage(claim, "foreground_detach", lambda: self._retire_session(active, leaving=False))
            self._close_session_stage(claim, active)
            self._run_stage(claim, "executor_shutdown",
                            lambda: executor.shutdown(wait=False, cancel_futures=True))
        except BaseException as error:
            with self._lock:
                self._finish_claim(claim, error)
                if grant_failure is not None:
                    claim.traceback = grant_failure[1]
            raise
        else:
            self._finish_claim(claim)
