import sys
from dataclasses import dataclass, replace
from threading import Lock, get_ident
from typing import Literal

from PySide6.QtCore import Qt, QObject, QEvent
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QStackedWidget

from .engine import UnavailableEngineGateway
from cognitive_world.player.async_coordinator import _CoordinatorLock
from cognitive_world.runtime.creation_custody import _AttemptLock
from cognitive_world.runtime.recovery import ActiveRuntimeSlot, RestoreState

from .product_gateway import DesktopProductGateway
from .model_warmup import _LOCK as _warmup_lock
from .navigation import NavigationStack, Route
from .pages import PAGE_TYPES, StagePage, _PageDelivery
from .widgets import apply_dark_theme, hidden_world_ids, save_hidden_world_ids


@dataclass(frozen=True)
class _ExitReason:
    owner: str
    identity: int | str
    reason: str


@dataclass(frozen=True)
class ExitAssessment:
    state: Literal["BLOCKED", "UNKNOWN"]
    blockers: tuple[_ExitReason, ...]
    missing: tuple[_ExitReason, ...]
    failure_ids: tuple[int, ...]
    gateway: object = None


@dataclass(frozen=True)
class _ScopeRow:
    """One local observation. No reference to an executor, payload or executable grant."""
    domain: str
    owner: int | str | None
    identity: tuple
    parent: tuple = ()
    facts: tuple = ()
    validity: str = "VALID"
    coverage: str = "UNKNOWN"
    producer_exclusion: str = "UNKNOWN"
    child_settlement: str = "UNKNOWN"
    blockers: tuple = ()
    missing: tuple = ()
    conflicts: tuple = ()
    stale: tuple = ()

    # OD-5: owner identifies the evidence source, not necessarily the bearer.
    original_owner: tuple | None = None
    executor_identity: tuple = ()
    eligibility: str = "UNKNOWN"
    residual: str = "UNKNOWN"
    continuation_coverage: str = "UNKNOWN"

    @property
    def continuing_bearer(self):
        return self.original_owner  # No transfer in the six reviewed scopes.

    @property
    def path_blocked(self):
        if self.validity != "VALID" or not self.executor_identity:
            return "UNKNOWN"
        if self.residual == "NONE":
            return "NOT_APPLICABLE"
        if self.residual == "OUTSTANDING" and self.eligibility == "EXPIRED":
            return "BLOCKED"
        return "UNKNOWN"

    @property
    def obligation_blocked(self):
        if (self.path_blocked == "BLOCKED" and self.original_owner is not None
                and self.continuation_coverage == "EXCLUSIVE_PATH"):
            return "BLOCKED"
        return "UNKNOWN"

    def flagged(self, reason, state):
        # Keep the sampled facts but invalidate any positive conclusions using them.
        self = replace(self, coverage="UNKNOWN", continuation_coverage="UNKNOWN",
                       producer_exclusion="UNKNOWN" if self.producer_exclusion == "EXCLUDED"
                       else self.producer_exclusion,
                       child_settlement="UNKNOWN" if self.child_settlement == "SETTLED"
                       else self.child_settlement)
        if state == "CONFLICT":
            return replace(self, validity=state, conflicts=(*self.conflicts, reason))
        if state == "STALE":
            return replace(self, validity="CONFLICT" if self.conflicts else state,
                           stale=(*self.stale, reason))
        return replace(self, validity=state if self.validity == "VALID" else self.validity,
                       missing=(*self.missing, reason))


@dataclass(frozen=True)
class _ResponsibilitySnapshot:
    rows: tuple[_ScopeRow, ...]
    worker_coverage: str = "UNKNOWN"
    executor_termination: str = "UNKNOWN"
    provider_ownership: str = "UNKNOWN"
    server_execution: str = "UNKNOWN"
    provider_termination: str = "UNKNOWN"
    actual_presentation: str = "UNKNOWN"
    user_confirmation: str = "UNKNOWN"


def _scope(domain, owner, identity=(), *, status="VALID", **fields):
    # OBSERVED covers exactly this record, never all producers of its kind.
    if status in {"VALID", "CURRENT", "BOUND"} and domain not in {"workers", "scheduler", "batch"}:
        fields.setdefault("coverage", "OBSERVED")
    row = _ScopeRow(domain, owner, identity, **fields)
    if status in {"VALID", "CURRENT", "BOUND"}:
        return row
    if status not in {"CONFLICT", "STALE"}:
        status = "UNKNOWN"
    return row.flagged(domain, status)


def _read_domain(rows, domain, owner, observe):
    try:
        result = observe()
    except Exception as error:
        rows.append(_scope(domain, owner, status="UNKNOWN", missing=(type(error).__name__,)))
        return None
    if result is None:
        rows.append(_scope(domain, owner, status="UNKNOWN", missing=("unavailable",)))
    return result


def _facility_rows(owner, workers):
    yield _scope("workers", owner, (workers.executor_id,), status=workers.validity,
                 facts=workers.workers, missing=("worker_coverage", "executor_termination"))


def _gateway_paths(rows, gateway, initial):
    if initial is None:
        return
    root = id(gateway)
    latest = _read_domain(rows, "continuation_check", root, gateway._continuation_paths)
    by_stage = {(p.scenario, p.operation, p.stage): p for p in latest or ()}
    for path in initial:
        key = (path.scenario, path.operation, path.stage)
        current = by_stage.pop(key, None)
        row = _scope("gateway_path", root, key, status=path.validity,
                     original_owner=("gateway", root), executor_identity=path.executor,
                     eligibility=path.eligibility, residual=path.residual,
                     facts=(path.effect, path.facts),
                     continuation_coverage="EXCLUSIVE_PATH" if path.exclusive else "UNKNOWN")
        if latest is None:
            row = row.flagged("path_unavailable", "UNKNOWN")
        elif current != path:
            row = row.flagged("path_changed", "STALE")
            if current is not None and current.validity == "CONFLICT":
                row = row.flagged("path_binding", "CONFLICT")
        rows.append(row)
    for key, path in by_stage.items():
        rows.append(_scope("gateway_path", root, key, status=path.validity).flagged("new_path", "STALE"))


def _task_paths(evidence, task, key):
    # Match independent retry occurrences by exact completion, never request text.
    retries = {b[1]: b for b in task.boundaries if b[0] == "retry"}
    for work, completion, handoff, worker, callback in task.retries:
        boundary = retries.pop(completion[0], None)
        status = evidence.closure_validity
        if boundary is None:
            status = "UNKNOWN"
        elif boundary[2][1] != handoff or boundary[2][2] != (work[0] if work else None):
            status = "CONFLICT"
        yield _scope("task_path", evidence.identity, ("S4", *key, completion[0]),
                     parent=key, status=status, original_owner=("task", *key),
                     executor_identity=(completion[0],),
                     facts=(work, completion, handoff, worker, callback, boundary),
                     missing=("acceptance",) if handoff[0] == "UNKNOWN" else ())
    for identifier in retries:
        yield _scope("task_path", evidence.identity, ("S4", *key, identifier),
                     parent=key, status="UNKNOWN", missing=("retry_result",))
    # A stale binding does not exclude all other legitimate delivery paths.
    yield _scope("task_path", evidence.identity, ("S5", *key), parent=key,
                 original_owner=("task", *key), executor_identity=key,
                 status=evidence.closure_validity,
                 facts=(task.execution, task.delivery, task.callbacks, evidence.result_delivery_scope),
                 eligibility="STALE_BINDING" if task.delivery == "stale" else "UNKNOWN",
                 missing=("delivery_paths",))


def _coordinator_rows(evidence, parent):
    owner = evidence.identity
    yield _scope("coordinator", owner, (evidence.closure_generation,), parent=parent,
                 status=evidence.closure_validity,
                 facts=(evidence.admission, evidence.shutdown_request, evidence.result_delivery_scope),
                 blockers=evidence.closure_blockers, producer_exclusion=evidence.producer_exclusion,
                 child_settlement=evidence.child_settlement)
    yield from _facility_rows(owner, evidence.worker_snapshot)
    for task in evidence.tasks:
        key = (owner, task.handle, task.request_id, task.session_id, task.generation)
        yield from _task_paths(evidence, task, key)
        # Preserve task-local timer, retry, callback and handoff evidence separately
        # from external service and destination evidence.
        blockers = tuple(b for b in evidence.closure_blockers if b.startswith(task.handle + ":"))
        yield _scope("task", owner, key, parent=parent, status=evidence.closure_validity,
                     facts=(task.execution, task.delivery, task.callable, task.timer,
                            task.timer_alive, task.timer_cancel_requested, task.futures,
                            task.callbacks, task.retries, task.boundaries), blockers=blockers)
        yield _scope("input_provider", owner, key, status=task.provider_validity,
                     facts=task.provider_calls, missing=("service_scope",))


def _warmup_rows(view):
    key = (view.view_id,)
    yield _scope("warmup_view", view.view_id, key, status=view.view_validity,
                 facts=(view.closed, view.current_job_id, view.detaches, view.detach_claim_failure_id),
                 blockers=("start_reserved",) if view.start_reserved else ())
    history = view.history
    yield _scope("warmup_history", view.view_id, key, status=history.coverage,
                 coverage=history.coverage, missing=history.unregistered_future_ids)
    jobs = {}
    futures = {}
    for admission in history.admissions:
        job = admission.job
        status = admission.validity
        if job and (job.future_id != admission.future_id or
                    job.thread_id is not None and admission.thread_id not in (None, job.thread_id)):
            status = "CONFLICT"
        if admission.local_call and admission.local_call.origin != (
                admission.admission_id, admission.initiating_view, admission.future_id):
            status = "CONFLICT"
        if status == "VALID" and (job is None or admission.thread_id is None):
            status = "UNKNOWN"
        yield _scope("admission", view.view_id, (admission.admission_id,),
                     parent=(admission.initiating_view,), status=status,
                     facts=(admission.future_id, admission.thread_id, admission.allocation,
                            admission.slot_publication, admission.thread_construction,
                            admission.thread_start, admission.view_binding, admission.provider_factory,
                            admission.primary, admission.secondary, admission.settlements,
                            admission.settlement_publications, admission.callback_settlement,
                            admission.local_call),
                     missing=tuple(name for name, value in (("job", job), ("thread", admission.thread_id))
                                   if value is None))
        if job:
            jobs.setdefault(job.future_id, []).append(job)
    for job in view.jobs:
        jobs.setdefault(job.future_id, []).append(job)
    for future, samples in jobs.items():
        for job in samples:
            futures.setdefault(job.job_id, set()).add(future)
    for future, samples in jobs.items():
        conflict = any(len({getattr(j, name) for j in samples if getattr(j, name) is not None}) > 1
                       for name in ("thread_id", "job_id"))
        conflict |= any(j.job_id is not None and len(futures[j.job_id]) > 1 for j in samples)
        status = "CONFLICT" if conflict else "STALE" if len(set(samples)) > 1 else history.coverage
        yield _scope("job", future, (future,), status=status, facts=tuple(dict.fromkeys(samples)),
                     blockers=("pending",) if any(j.future_state == "PENDING" or j.body_exit == "PENDING"
                                                   for j in samples) else (),
                     missing=("callback_coverage", "provider_termination"))


def _scheduler_rows(rows, parent, runtime, history, checks):
    # Read existing P4.9 cuts only. Never request a new capture or iterate a live queue.
    for phase, cut in (("before", history.before_close), ("after", history.after_close)):
        for channel in ("event", "agent"):
            receipt = getattr(cut, channel, None)
            key = (*parent, id(history), phase, channel)
            if receipt is None:
                rows.append(_scope("scheduler", id(runtime), key, parent=parent, status="UNKNOWN"))
                continue
            evidence = _read_domain(rows, "scheduler_read", id(receipt), receipt.observe)
            if evidence is None:
                rows.append(_scope("scheduler", id(receipt), key, parent=parent, status="UNKNOWN"))
                continue
            status = evidence.read_status
            source = getattr(runtime.context, channel + "_scheduler", None)
            if source is not None and getattr(source, "_history", None) is not receipt._source:
                status = "CONFLICT"
            elif source is None and status == "CURRENT":
                status = "UNKNOWN"
            if status == "CURRENT":
                checks.append(("batch", key, receipt.observe, evidence))
            _append_scheduler(rows, parent, key, receipt, evidence, status)


def _append_scheduler(rows, parent, key, receipt, evidence, status):
    owner = id(evidence.owner_identity)
    rows.append(_scope("scheduler", owner, key, parent=parent, status=status,
                       facts=(id(receipt), evidence.observed_at_ns, evidence.queue_coverage,
                              tuple((a.occurrence, id(a), id(a.scheduled)) for a in evidence.admissions),
                              tuple(id(a) for a in evidence.queued)),
                       missing=("historical_coverage",)))
    for batch in evidence.batches:
        inv = batch.invocation
        identity = (owner, batch.number, id(inv.identity) if inv else None)
        items = tuple((id(item.admission), item.admission_attribution, item.disposition,
                       item.selected_occurrence, item.handoff, item.canonical_commitment,
                       item.delivery, tuple((e.stage, e.outcome) for e in item.effects))
                      for item in batch.items)
        rows.append(_scope("batch", owner, identity, parent=key, status=status,
                           facts=(batch.tick, (inv.session_id, inv.generation) if inv else None,
                                  batch.extraction, batch.retired, items,
                                  id(batch.failure.error) if batch.failure else None,
                                  tuple(id(f.error) for f in batch.secondary_failures)),
                           blockers=("unprocessed",) if any(
                               item.disposition == "UNPROCESSED" for item in batch.items) else (),
                           missing=("occurrence",) if any(
                               item.admission_attribution == "UNKNOWN" for item in batch.items) else ()))


def _slot_binding(attempt, gateway, evidence, slot):
    """A resource role alone does not prove publication of a cold Runtime."""
    resources = {role: obj for role, obj, _ in evidence}
    if attempt.owner_id != gateway._creation_owner_id or resources.get("slot") is not slot:
        return "CONFLICT"
    published = [detail for role, obj, events in evidence if role == "slot" and obj is slot
                 for name, detail in events if name == "published"]
    if not published:
        return "UNKNOWN"
    stage, publisher = resources.get("stage"), resources.get("publisher")
    runtime = resources.get("runtime")
    if stage is None or publisher is None or runtime is None:
        return "UNKNOWN"
    if (len(published) != 1 or published[0][0] is not stage or published[0][1] is not publisher
            or stage.runtime is not runtime):
        return "CONFLICT"
    return "VALID"


def _slot_index(cut, original):
    """One entry per generation, with distinct conflicting sources left visible."""
    pub = cut.publication
    limit = pub.publication_generation
    groups = {}
    for entry in cut.entries:
        groups.setdefault(entry.publication_generation, []).append(("record", entry))
    for generation, gap in cut.gaps:
        groups.setdefault(generation, []).append(("gap", gap))

    # Half-open missing ranges. Never allocate an array sized by an observed generation.
    gaps = []
    start = 0
    indexed = {}
    for generation in sorted(groups):
        if 0 <= generation < limit:
            if generation > start:
                gaps.append((start, generation))
            start = generation + 1
        sources = groups[generation]
        first = sources[0][1]
        status = "VALID"
        if (generation < 0 or generation > limit
                or any(e.publication_generation != generation or e.session_id != first.session_id
                       or e.before_freeze is not first.before_freeze or e.frozen is not first.frozen
                       for _, e in sources)):
            status = "CONFLICT"
        elif (generation == 0 and first.session_id != original.write_fence.session_id
              or generation == limit and first.session_id != pub.runtime.write_fence.session_id):
            status = "CONFLICT"
        elif (any(kind == "gap" or e.custody != "RECORDED" for kind, e in sources)
              or generation == limit and pub.state is not RestoreState.RECOVERY_REQUIRED):
            status = "UNKNOWN"
        provenance = tuple((kind, id(e), e.session_id, e.custody,
                            id(e.before_freeze), id(e.frozen)) for kind, e in sources)
        indexed[generation] = (status, provenance, first)
    if start < limit:
        gaps.append((start, limit))
    return indexed, tuple(gaps)


def _slot_cuts(rows, checks, key, entry, runtime):
    # A later generation is not the original Attempt's Runtime. Never substitute
    # the current Slot pointer for a missing retired Runtime.
    samples, rechecks = {}, {}
    sources = {"event": set(), "agent": set()}
    for cut in (entry.before_freeze, entry.frozen):
        for channel in sources:
            receipt = getattr(cut, channel, None)
            if receipt is not None:
                sources[channel].add(id(receipt._source))

    def recheck(receipt):
        if id(receipt) not in rechecks:
            rechecks[id(receipt)] = receipt.observe()
        return rechecks[id(receipt)]

    for phase, cut in (("before_freeze", entry.before_freeze), ("frozen", entry.frozen)):
        for channel in ("event", "agent"):
            receipt = getattr(cut, channel, None)
            path = (*key, phase, channel)
            if receipt is None:
                rows.append(_scope("scheduler", key[1], path, parent=key, status="UNKNOWN",
                                   missing=("capture",)))
                continue
            # Keep both provenance paths but sample a shared receipt once per pass.
            if id(receipt) not in samples:
                samples[id(receipt)] = _read_domain(rows, "scheduler_read", id(receipt), receipt.observe)
            observed = samples[id(receipt)]
            if observed is None:
                rows.append(_scope("scheduler", id(receipt), path, parent=key, status="UNKNOWN",
                                   missing=("capture",)))
                continue
            status = observed.read_status
            source = receipt._source
            expected = getattr(runtime.context, channel + "_scheduler", None) if runtime is not None else None
            ambiguous = (len(sources[channel]) > 1 or id(source) in sources["event"] & sources["agent"])
            if (expected is None and ambiguous
                    or expected is not None and getattr(expected, "_history", None) is not source
                    or any(b.invocation is not None and b.invocation.session_id != entry.session_id
                           for b in observed.batches)):
                status = "CONFLICT"
            elif expected is None and status == "CURRENT":
                status = "UNKNOWN"
            if observed.read_status == "CURRENT":
                checks.append(("batch", path, lambda r=receipt: recheck(r), observed))
            _append_scheduler(rows, key, path, receipt, observed, status)


def _slot_rows(rows, checks, gateway, attempt, evidence, slot, attempt_status):
    parent = (id(attempt), id(slot))
    root = (id(gateway), attempt.attempt_id, attempt.owner_id)
    binding = _slot_binding(attempt, gateway, evidence, slot)
    if attempt_status == "CONFLICT" or type(slot) is not ActiveRuntimeSlot:
        binding = "CONFLICT"
    if binding != "VALID":
        rows.append(_scope("slot", id(slot), parent, parent=root, status=binding,
                           missing=("slot_publication",)))
        return
    cut = _read_domain(rows, "slot_read", id(slot), slot._try_scheduler_history_evidence)
    if cut is None:
        rows.append(_scope("slot", id(slot), parent, parent=root, status="UNKNOWN",
                           missing=("initialization_or_lock",)))
        return
    original = next(obj for role, obj, _ in evidence if role == "runtime")
    pub = cut.publication
    if pub.publication_generation == 0 and pub.runtime is not original:
        rows.append(_scope("slot", id(slot), parent, parent=root, status="CONFLICT"))
        return
    index, gaps = _slot_index(cut, original)
    begin = len(rows)
    rows.append(_scope("slot", id(slot), parent, parent=root,
                       facts=(pub.publication_generation, pub.state.value, gaps),
                       status="UNKNOWN" if gaps else "VALID",
                       coverage="UNKNOWN", missing=("historical_coverage",)))
    for interval in gaps:
        rows.append(_scope("slot_gap", id(slot), (*parent, *interval), parent=parent,
                           status="UNKNOWN", missing=("retirement_interval",)))
    ranges = {}
    children = []
    for generation, (status, provenance, entry) in index.items():
        first = len(rows)
        key = (*parent, generation, entry.session_id, id(entry))
        runtime = original if generation == 0 else (
            pub.runtime if generation == pub.publication_generation else None)
        rows.append(_scope("retirement", id(slot), key, parent=parent, status=status,
                           facts=provenance, coverage="UNKNOWN",
                           missing=("runtime_identity",) if runtime is None else ()))
        if status == "CONFLICT":
            rows[begin] = rows[begin].flagged("retirement_source", "CONFLICT")
        else:
            _slot_cuts(rows, children, key, entry, runtime)
        ranges[generation] = range(first, len(rows))
    end = len(rows)

    def revalidate():
        def mark(indices, reason, state):
            for i in indices:
                rows[i] = rows[i].flagged(reason, state)

        all_rows = range(begin, end)
        later = slot._try_scheduler_history_evidence()
        if later is None:
            mark(all_rows, "slot_unavailable", "STALE")
        else:
            latest, missing = _slot_index(later, original)
            current = later.publication
            if (current.publication_generation != pub.publication_generation
                    or current.state != pub.state or current.runtime is not pub.runtime
                    or index.keys() != latest.keys() or gaps != missing):
                mark((begin,), "slot_membership", "STALE")
            for gen, indices in ranges.items():
                if gen not in latest or index[gen][:2] != latest[gen][:2]:
                    mark((begin, *indices), "slot_history", "STALE")
                    if gen in latest and (latest[gen][0] == "CONFLICT"
                                          or latest[gen][2].session_id != index[gen][2].session_id):
                        mark((begin, *indices), "slot_source", "CONFLICT")
        final = _slot_binding(attempt, gateway, attempt.resource_evidence, slot)
        if final != "VALID":
            mark(all_rows, "slot_binding", final)

    # Pin all originals, including a gap that may share a generation with a record.
    checks.append(("slot", parent, revalidate, cut))
    checks.extend(children)


def _attempt_rows(rows, gateway, attempts, custody, checks):
    sessions = {key: (session, attempt, runtime, output) for key, session, attempt, runtime, output in custody}
    histories = {}
    resources_by_attempt = {}
    seen = {}
    for attempt in attempts:
        owner = id(attempt)
        key = (owner, attempt.attempt_id, attempt.owner_id)
        local = _read_domain(rows, "attempt_local", owner, attempt.local_closure_evidence)
        if local is None:
            continue
        status = "VALID"
        if (seen.setdefault(attempt.attempt_id, attempt) is not attempt
                or attempt.owner_id != gateway._creation_owner_id):
            status = "CONFLICT"
        elif local.coverage_gaps:
            status = "UNKNOWN"
        rows.append(_scope("attempt", owner, key, parent=(id(gateway),), status=status,
                           facts=(local.generation, local.resources, local.construction, local.future_id,
                                  local.worker_started, local.main_finished, local.result_id, local.adopted),
                           producer_exclusion="EXCLUDED" if local.producers_excluded else "UNKNOWN",
                           missing=(*local.coverage_gaps, "formal_release")))
        checks.append(("attempt", owner, attempt.local_closure_evidence, local))
        history = _read_domain(rows, "attempt_history", owner, attempt.scheduler_history)
        histories[owner] = history
        checks.append(("history", owner, attempt.scheduler_history, history))
        evidence = _read_domain(rows, "resources", owner, lambda: attempt.resource_evidence)
        resources = {role: value for role, value, _ in evidence or ()}
        resources_by_attempt[owner] = resources
        if "slot" in resources:
            start = len(rows)
            try:
                _slot_rows(rows, checks, gateway, attempt, evidence, resources["slot"], status)
            except Exception as error:
                for i in range(start, len(rows)):
                    rows[i] = rows[i].flagged("slot_incomplete", "UNKNOWN")
                rows.append(_scope("slot", id(resources["slot"]), (owner, id(resources["slot"])),
                                   status="UNKNOWN", missing=(type(error).__name__,)))
        elif attempt.request and attempt.request[0] == "cold_restore":
            rows.append(_scope("slot", owner, (owner,), status="UNKNOWN", missing=("slot_resource",)))
        session = resources.get("session")
        if session is not None:
            existing = sessions.setdefault(id(session), (session, attempt, resources.get("runtime"), None))
            if existing[1] is not attempt or existing[2] is not resources.get("runtime"):
                rows.append(_scope("custody", owner, key, status="CONFLICT",
                                   facts=(id(session), id(resources.get("runtime")))))
        elif history is not None:
            rows.append(_scope("custody", owner, key, status="UNKNOWN", missing=("session",)))

    for sid, (session, attempt, runtime, output) in sessions.items():
        aid = id(attempt)
        key = (aid, sid, id(runtime))
        coordinator = getattr(session, "player_tasks", None)
        if (not hasattr(session, "_scheduler_runtime") or runtime is None or coordinator is None
                or session._close_lock.locked()):
            rows.append(_scope("session", sid, key, status="UNKNOWN", missing=("binding",)))
            continue
        bound = session._scheduler_attempt
        resources = resources_by_attempt.get(aid, {})
        associated = {"session": session, "runtime": runtime, "task_coordinator": coordinator}
        status = "VALID"
        if (sid != id(session) or session.runtime is not runtime or session._scheduler_runtime is not runtime
                or output is not None and session.output is not output
                or bound is not None and bound() is not attempt
                or any(role in resources and resources[role] is not value for role, value in associated.items())
                or attempt is not None and attempt.owner_id != gateway._creation_owner_id):
            status = "CONFLICT"
        elif (attempt is None or bound is None or aid not in histories
              or not associated.keys() <= resources.keys()):
            status = "UNKNOWN"
        close = _read_domain(rows, "session_close", sid, session._close_snapshot)
        if close is None and status == "VALID":
            status = "UNKNOWN"
        if close is not None:
            checks.append(("session", sid, session._close_snapshot, close))
        rows.append(_scope("session", sid, key, parent=(aid,), status=status,
                           facts=(id(coordinator), close[:3] if close else None,
                                  id(close.failure) if close and close.failure else None),
                           blockers=() if close and close[:3] == ("RETURNED",)*3 else ("close_unproved",)))
        checks.append(("binding", sid, lambda s=session: (id(s.runtime), id(s.player_tasks),
                                                          id(s.output), id(s._scheduler_runtime)),
                       (id(runtime), id(coordinator), id(session.output), id(session._scheduler_runtime))))
        current = _read_domain(rows, "session_history", sid, session.scheduler_history)
        checks.append(("history", sid, session.scheduler_history, current))
        prior = histories.get(aid)
        if current is None and prior is None:
            rows.append(_scope("scheduler", sid, key, parent=key, status="UNKNOWN",
                               missing=("capture_unavailable",)))
            continue
        if current is not None and prior is not None and current is not prior:
            # A later capture can replace a prefix. Never pick a winner.
            mismatch = current.before_close is not prior.before_close
            rows.append(_scope("custody", sid, key, status="CONFLICT" if mismatch else "STALE",
                               facts=(id(current), id(prior))))
        if status != "VALID":
            rows.append(_scope("scheduler", sid, key, parent=key, status=status,
                               facts=tuple(id(h) for h in (current, prior) if h is not None)))
            continue
        if current is not None:
            _scheduler_rows(rows, key, runtime, current, checks)
        if prior is not None and prior is not current:
            _scheduler_rows(rows, key, runtime, prior, checks)
    return True


def _display_origin(inputs, read, item):
    """Use the original reconciliation, never a request number or cursor alone."""
    if read.binding is None or item.source is None:
        return None
    matched = [i for i in inputs or () if i.task is not None
               and i.session == read.binding.session
               and any(r is item.source for r in i.receipts)
               and (id(read.identity), item.ordinal, None, item.coverage) in i.consumption]
    return matched[0] if len(matched) == 1 else None


def _page_rows(rows, window, delivery, pages, inputs=None):
    reads = {id(read.identity): read for read in delivery.reads} if delivery else {}
    received = set()
    inspected = set()
    for page in pages:
        owner = id(page.page)
        key = (id(page.window), id(page.stack), owner)
        bound = page.window is window._delivery_window
        rows.append(_scope("page", owner, key, status="VALID" if bound else "CONFLICT",
                           facts=(tuple(name for name, _ in page.events), len(page.recording_failures),
                                  tuple((late.sequence, id(late.read_identity), id(late.item), late.outcome)
                                        for late in page.late_writes))))
        for receipt in page.items:
            read, item = receipt.read, receipt.item
            source = reads.get(id(read.identity))
            status = receipt.state if receipt.state in {"UNKNOWN", "STALE", "CONFLICT"} else item.coverage
            if item.coverage == "CONFLICT":
                status = "CONFLICT"
            if not bound or read.page is not page.page or source is not None and (
                    source is not read or not any(i is item for i in source.items)):
                status = "CONFLICT"
            elif source is None or read.outcome != "CONSUMED" or read.binding is None:
                if status != "CONFLICT":
                    status = "UNKNOWN"
            elif receipt.received:
                received.add((id(read.identity), id(item)))
            flags = (receipt.received, receipt.content_ready, receipt.mounted, receipt.selected)
            delivered = receipt.state == "DELIVERED_TO_PAGE"
            if delivered and not all(flags):
                status = "CONFLICT"
            settled = (delivered or receipt.state == "SKIPPED_STARTUP" and receipt.received)
            destroyed = any(name == "DESTROYED" for name, _ in page.events)
            late = tuple((x.sequence, x.outcome) for x in page.late_writes
                         if x.read_identity is read.identity and x.item is item)
            origin = _display_origin(inputs, read, item) if read.channel == "display" else None
            # Other page content has no proved Task link. Its ordinary receipt
            # stays visible without attributing an independent publication to S5.
            if read.channel == "opening" or origin is not None:
                inspected.add((id(read.identity), id(item)))
                # The local target alone cannot identify the end-to-end Owner.
                scenario = "S6" if read.channel == "opening" else "S5"
                path_status = status
                if any(outcome == "CONFLICT" for _, outcome in late):
                    path_status = "CONFLICT"
                elif status != "CONFLICT" and delivery is not None and delivery.coverage != "CURRENT":
                    path_status = delivery.coverage
                if origin is not None and path_status != "CONFLICT":
                    if origin.validity == "CONFLICT" or (path_status != "STALE"
                            and origin.validity not in ("VALID", "CURRENT", "BOUND")):
                        path_status = origin.validity
                incomplete = (receipt.state == "INTERRUPTED" and not all(flags)
                              and not page.recording_failures and not late)
                rows.append(_scope("page_path", owner, (scenario, id(read.identity), id(item)),
                                   parent=(*key, origin.operation if origin else None),
                                   status=path_status, executor_identity=key,
                                   eligibility="EXPIRED" if destroyed else "UNKNOWN",
                                   residual="NONE" if settled else "OUTSTANDING" if incomplete else "UNKNOWN",
                                   facts=(receipt.state, flags, destroyed, late),
                                   missing=("end_to_end_owner", "delivery_paths")))
            rows.append(_scope("page_item", owner, (id(read.identity), id(item)), parent=key,
                               facts=(receipt.state, flags, id(receipt.component) if receipt.component else None,
                                      id(item.source) if item.source else None, item.ordinal,
                                      id(item.storage_failure) if item.storage_failure else None),
                               status=status,
                               child_settlement="SETTLED" if settled and status == "BOUND" else "UNRESOLVED"))
    for read in reads.values():
        binding = read.binding
        key = (id(read.identity),)
        rows.append(_scope("read", id(window.gateway), key, status=delivery.coverage,
                           parent=(binding.session, binding.runtime, binding.generation, binding.attempt,
                                   binding.runtime_session_id, id(binding.output)) if binding else (),
                           facts=(read.outcome, read.cursor_advanced, id(read.page),
                                  tuple((item.request_id, item.position, item.coverage)
                                        for item in read.empty_results))))
        for item in read.items:
            ref = (id(read.identity), id(item))
            if ref not in received:
                if (read.outcome == "CONSUMED" and ref not in inspected
                        and (read.channel == "opening" or _display_origin(inputs, read, item) is not None)):
                    scenario = "S6" if read.channel == "opening" else "S5"
                    rows.append(_scope("page_path", id(window.gateway), (scenario, *ref),
                                       status="CONFLICT" if item.coverage == "CONFLICT" else "UNKNOWN",
                                       missing=("page_receipt", "end_to_end_owner")))
                rows.append(_scope("destination", id(window.gateway), ref, status="UNKNOWN",
                                   missing=("page_receipt",), child_settlement="UNRESOLVED"))


def _page_stamp(pages):
    # Each PageReceipt replacement matters, even when list lengths are unchanged.
    return tuple((id(p.page), id(p.window), id(p.stack), tuple(map(id, p.items)),
                  tuple(map(id, p.reads)), len(p.events), tuple(map(id, p.late_writes)), len(p.recording_failures))
                 for p in pages)


def _input_rows(rows, gateway, inputs):
    for item in inputs:
        task = item.task
        rows.append(_scope("input", id(gateway), (item.operation, item.request_id),
                           parent=(item.session, item.coordinator, task.task if task else None,
                                   task.handle if task else None, task.handle_value if task else None,
                                   task.runtime_session_id if task else None, task.generation if task else None),
                           status=item.validity,
                           facts=(item.submit, item.handle_returned, item.mapped, item.publication_failure,
                                  task.facts if task else (), tuple(map(id, item.receipts)),
                                  item.storage_failures, item.consumption, item.empty_observation,
                                  task.recording_failures if task else ())))


def _diagnose_window(window):
    """One bounded pass. Only the owning GUI thread may read window-local history."""
    gateway = window.gateway
    root = id(gateway)
    if (get_ident() != window._diagnostic_thread or window._diagnosing
            or _CoordinatorLock.observation_blocked() or _AttemptLock.observation_blocked()
            or _warmup_lock.owned()
            or not isinstance(gateway, DesktopProductGateway)
            or gateway._warmup._operation_lock.owned()):
        return _ResponsibilitySnapshot((_scope("application", root, status="UNKNOWN",
                                               missing=("unsafe_or_unavailable",)),))
    if window._exit_boundary is not None and window._exit_boundary.gateway is not gateway:
        return _ResponsibilitySnapshot((_scope("application", root, status="CONFLICT"),))
    window._diagnosing = True
    rows = []
    try:
        _collect_scopes(window, gateway, rows)
    except Exception as error:
        # An interrupted final check cannot leave an unvalidated positive claim.
        rows = [row.flagged("validation_incomplete", "UNKNOWN") for row in rows]
        rows.append(_scope("application", root, status="UNKNOWN", missing=(type(error).__name__,)))
    finally:
        window._diagnosing = False
    return _ResponsibilitySnapshot(tuple(rows))


def _collect_scopes(window, gateway, rows):
    root = id(gateway)
    generation, parents, version, attempts, custody, view = gateway._diagnostic_sources()
    # A synchronous observer must never re-enter the non-recursive Session lock.
    if any(session._close_lock.locked() for _, session, _, _, _ in custody
           if hasattr(session, "_close_lock")):
        rows.append(_scope("session", root, status="UNKNOWN", missing=("close_lock_busy",)))
        return
    paths = _read_domain(rows, "continuation", root, gateway._continuation_paths)
    checks = []
    _read_domain(rows, "custody", root, lambda: _attempt_rows(rows, gateway, attempts, custody, checks))
    live = _read_domain(rows, "gateway", root, gateway.lifecycle_evidence)
    if live is not None:
        rows.append(_scope("gateway", root, (generation,), status=live.closure_validity,
                           facts=(live.admission, live.d3, live.construction_publication_failures),
                           producer_exclusion=live.producer_exclusion,
                           child_settlement=live.child_settlement, blockers=live.closure_blockers,
                           missing=("formal_release", "unreachable_roots")))
        rows.extend(_facility_rows(root, live.worker_snapshot))
        for op in live.operations:
            rows.append(_scope("operation", root, (op.identity,), status=live.closure_validity,
                               facts=(op.kind, op.state, op.installed, op.stages, op.failure_ids,
                                      op.installation_cleanup_failure_id, op.disposition)))
        seen = set()
        for sid, _, child in live.sessions:
            if child is not None:
                rows.extend(_coordinator_rows(child, (sid,)))
                seen.add(child.identity)
            else:
                rows.append(_scope("coordinator", sid, status="UNKNOWN"))
        for aid, role, resource, state, failure, events, child in live.retained_resources:
            rows.append(_scope("resource", resource, (aid, role), facts=(state, failure, events),
                               status="UNKNOWN" if resource is None or state == "UNKNOWN" else "VALID"))
            if role == "task_coordinator" and child is not None and child.identity not in seen:
                rows.extend(_coordinator_rows(child, (aid,)))
                seen.add(child.identity)
    warmup_start = live.warmup if live is not None else _read_domain(
        rows, "warmup_view", root, view.lifecycle_evidence)
    if warmup_start is not None:
        rows.extend(_warmup_rows(warmup_start))

    inputs = _read_domain(rows, "input", root, gateway.input_evidence)
    if inputs is not None:
        _input_rows(rows, gateway, inputs)
    delivery = _read_domain(rows, "delivery", root, gateway.delivery_evidence)
    if delivery is not None:
        rows.append(_scope("delivery", root, (version,), status=delivery.coverage,
                           facts=(delivery.empty_observations,)))
        for sid, output, receipts, failures in delivery.outputs:
            rows.append(_scope("output", id(output), (sid,), status="UNKNOWN" if failures else "VALID",
                               facts=(tuple((id(r), r.channel, r.outcome) for r in receipts),
                                      tuple(id(f) for f in failures))))
    pages = _read_domain(rows, "pages", root, window.delivery_evidence)
    if pages is not None:
        _page_rows(rows, window, delivery, pages, inputs)

    def flag(domains, reason, status="STALE", owner=None):
        if "task" in domains:
            domains = (*domains, "task_path")
        if "operation" in domains and reason != "root_changed":
            domains = (*domains, "gateway_path", "page_path", "task_path")
        for index, row in enumerate(rows):
            if row.domain in domains and (owner is None or owner == row.owner):
                rows[index] = row.flagged(reason, status)

    # Never re-enter the business request/exit path. Validate each dependency
    # using its own source, without trusting an unchanged parent generation.
    page_domains = ("page", "page_item", "destination", "page_path")
    if pages is not None:
        final = _read_domain(rows, "pages", root, window.delivery_evidence)
        if final is None:
            flag(page_domains, "page_history", "UNKNOWN")
        else:
            # A new contradiction on the same receipt must survive stamp drift.
            if _page_stamp(final) != _page_stamp(pages):
                checked = []
                _page_rows(checked, window, delivery, final, inputs)
                conflicts = {(r.owner, r.identity) for r in checked
                             if r.domain == "page_path" and r.validity == "CONFLICT"}
                for i, row in enumerate(rows):
                    if row.domain == "page_path" and (row.owner, row.identity) in conflicts:
                        rows[i] = row.flagged("page_binding", "CONFLICT")
            stamps = {stamp[0]: stamp for stamp in _page_stamp(final)}
            for stamp in _page_stamp(pages):
                if stamps.pop(stamp[0], None) != stamp:
                    flag(("page", "page_item", "page_path"), "page_history", owner=stamp[0])
                    flag(("destination",), "page_history")
            if stamps:
                rows.append(_scope("pages", root, status="STALE", missing=("membership_changed",)))
                flag(("destination", "page_path"), "page_history")
    if inputs:
        latest = _read_domain(rows, "input", root, gateway.input_evidence)
        if latest is None:
            flag(("input",), "input_history", "UNKNOWN")
        else:
            by_operation = {r.operation: r for r in latest}
            changed = {r.operation for r in inputs if by_operation.get(r.operation) != r}
            for i, row in enumerate(rows):
                if row.domain == "input" and row.identity and row.identity[0] in changed:
                    rows[i] = row.flagged("input_history", "STALE")
                    current = by_operation.get(row.identity[0])
                    if current is not None and current.validity == "CONFLICT":
                        rows[i] = rows[i].flagged("input_history", "CONFLICT")
    if warmup_start is not None:
        warmup = _read_domain(rows, "warmup_view", root, view.lifecycle_evidence)
        if warmup != warmup_start:
            flag(("warmup_view", "warmup_history", "admission", "job"),
                 "warmup_history", "UNKNOWN" if warmup is None else "STALE")

    coordinators = {id(s.player_tasks): s.player_tasks for _, s, _, _, _ in custody}
    for attempt in attempts:
        resources = _read_domain(rows, "resources", id(attempt), lambda: attempt.resource_evidence)
        for role, resource, _ in resources or ():
            if role == "task_coordinator":
                coordinators[id(resource)] = resource
    if live is not None:
        children = [c for _, _, c in live.sessions if c is not None]
        children.extend(c for _, role, _, _, _, _, c in live.retained_resources
                        if role == "task_coordinator" and c is not None)
        for child in {id(c): c for c in children}.values():
            owner = coordinators.get(child.identity)
            current = _read_domain(rows, "coordinator_check", child.identity,
                                   owner.lifecycle_evidence) if owner is not None else None
            if current is not None and current.identity != child.identity:
                flag(("coordinator", "task", "input_provider", "workers"), "child_identity",
                     "CONFLICT", child.identity)
                flag(("gateway",), "child_identity", "CONFLICT")
            elif current != child:
                status = "UNKNOWN" if current is None else "STALE"
                flag(("coordinator", "task", "input_provider", "workers"), "child_changed",
                     status, child.identity)
                flag(("gateway",), "child_changed", status)
                for i, row in enumerate(rows):
                    if row.domain == "input" and row.parent and row.parent[1] == child.identity:
                        rows[i] = row.flagged("child_changed", status)

    # Check the innermost mutable cuts before revalidating their custodians.
    for kind, owner, read, expected in reversed(checks):
        if kind == "slot":
            try:
                read()
            except Exception:
                for i, row in enumerate(rows):
                    if ((row.domain == "slot" and row.identity == owner)
                            or row.domain in ("retirement", "scheduler", "batch", "slot_gap")
                            and row.parent[:2] == owner):
                        rows[i] = row.flagged("slot_check", "UNKNOWN")
            continue
        try:
            value = read()
            if kind == "batch":
                # Compare only the covered cut. Time alone is never a version.
                if value is None:
                    status = "UNKNOWN"
                elif value.read_status == "CONFLICT":
                    status = "CONFLICT"
                elif value == expected:
                    continue
                else:
                    status = "STALE"
            elif (value is expected if kind == "history" else value == expected):
                continue
            else:
                status = "STALE"
        except Exception:
            status = "UNKNOWN"
        if kind == "batch":
            for i, row in enumerate(rows):
                if (row.domain == "scheduler" and row.identity == owner
                        or row.domain == "batch" and row.parent == owner):
                    rows[i] = row.flagged("batch_changed", status)
        elif kind == "history":
            for i, row in enumerate(rows):
                if row.domain in ("scheduler", "batch") and owner in row.parent[:2]:
                    rows[i] = row.flagged("history_replaced", status)
        else:
            flag(("attempt", "session"), kind, status, owner)
            flag(("gateway",), kind, status)
            for i, row in enumerate(rows):
                if row.domain in ("scheduler", "batch") and owner in row.parent[:2]:
                    rows[i] = row.flagged(kind, status)

    now, identities, cursor, _, final_custody, final_view = gateway._diagnostic_sources()
    _gateway_paths(rows, gateway, paths)
    if window.gateway is not gateway:
        flag({r.domain for r in rows}, "gateway_substitution", "CONFLICT")
    if now != generation or parents != identities:
        flag(("gateway", "operation", "input", "session", "attempt"), "root_changed")
    if live is not None:
        if live.identity != root:
            flag(("gateway", "operation"), "gateway_identity", "CONFLICT")
        if live.closure_generation != generation:
            flag(("gateway", "operation"), "gateway_generation")
    if final_view is not view:
        flag(("warmup_view", "warmup_history", "admission", "job"), "view_changed")
    if delivery is not None:
        versions = {sid: (len(receipts), len(failures)) for sid, _, receipts, failures in delivery.outputs}
        for sid, _, _, _, output in final_custody:
            if output is not None and sid in versions:
                actual = _read_domain(rows, "output_version", sid, output._delivery_version)
                if actual != versions[sid]:
                    status = "UNKNOWN" if actual is None else "STALE"
                    flag(("delivery",), "output_version", status)
                    flag(("output",), "output_version", status, id(output._output_id))
                    for i, row in enumerate(rows):
                        if row.domain in ("read", "input") and row.parent and row.parent[0] == sid:
                            rows[i] = row.flagged("output_version", status)
    if cursor != version:
        flag(("input", "delivery", "read", *page_domains), "cursor_version")
    inputs_by_op = {r.identity[0]: r for r in rows if r.domain == "input" and r.identity}
    for index, row in enumerate(rows):
        if row.domain == "page_path" and row.parent and row.parent[-1] is not None:
            source = inputs_by_op.get(row.parent[-1])
            if source is None or source.validity != "VALID":
                rows[index] = row.flagged("task_origin", source.validity if source else "UNKNOWN")


class _CreationExitBoundary(QObject):
    """Entry-local Gateway custody and pre-Quit check, not a business Owner.

    Qt's direct static exit() cannot be vetoed here. Production code must not
    add such a bypass; no such call exists in the desktop entry paths.
    """

    def __init__(self, app, gateway):
        super().__init__(app)
        self.gateway = gateway
        self._application = app
        self._request_lock = Lock()
        self._close_requested = False
        self._request_active = False
        self._assessment = "UNRESOLVED"
        self.exit_assessment = ExitAssessment("UNKNOWN", (), (), ())
        self.failures = []
        self.observation_failures = []
        app.installEventFilter(self)

    def _observe_exit(self) -> str:
        observe = getattr(self.gateway, "_close_snapshot", None)
        if not callable(observe):
            return "UNRESOLVED"
        snapshot = observe()
        if snapshot.state in {"RESERVED", "ENTERED"} or snapshot.incumbent_count:
            return "PENDING"
        # Gateway close evidence does not cover worker termination, result
        # disposition, or responsibility release. Keep Qt dispatch available.
        return "UNRESOLVED"

    def _collect_exit_evidence(self, local_assessment):
        blockers, missing = [], []
        identity = id(self.gateway)
        if local_assessment == "PENDING":
            blockers.append(_ExitReason("gateway", identity, "close_or_claim_active"))
        observe = getattr(self.gateway, "lifecycle_evidence", None)
        gateway = observe() if callable(observe) else None
        if gateway is None:
            missing.append(_ExitReason("gateway", identity, "component_evidence_unavailable"))
            return blockers, missing, gateway
        if gateway.admission != "SUCCEEDED":
            missing.append(_ExitReason("gateway", identity, "cutoff_unproved"))
        missing.append(_ExitReason("gateway", identity, "executor_termination_unproved"))
        missing.append(_ExitReason("gateway", identity, "responsibility_release_unproved"))
        for operation in gateway.operations:
            if any(stage.callable_state == "ENTERED" or
                   (stage.future is not None and stage.future[1] == "PENDING")
                   for stage in operation.stages):
                blockers.append(_ExitReason("gateway", operation.identity, "submitted_work_pending"))
            disposition = operation.disposition
            if disposition is not None and disposition[-1]:
                missing.append(_ExitReason("gateway", operation.identity, "opening_presentation_unproved"))
        for attempt in gateway.creation_attempts:
            blockers.append(_ExitReason("creation", attempt[0], "original_responsibility_retained"))
        for operation, _, selection in gateway.d3:
            if selection == "UNSELECTED":
                blockers.append(_ExitReason("gateway", operation, "d3_unpublished_session_unselected"))
        for session, _, coordinator in gateway.sessions:
            if coordinator is None or coordinator.admission != "SUCCEEDED":
                missing.append(_ExitReason("session", session, "coordinator_cutoff_unproved"))
            if coordinator is not None:
                missing.append(_ExitReason("coordinator", coordinator.identity, "executor_termination_unproved"))
                for task in coordinator.tasks:
                    if task.callable[0] == "ENTERED" or task.execution in {"accepted", "running"}:
                        blockers.append(_ExitReason("coordinator", task.handle, "task_pending"))
                    if task.delivery != "not_required":
                        missing.append(_ExitReason("coordinator", task.handle, "destination_receipt_unproved"))
                    if any(state in {"NOT_ENTERED", "ENTERED"} for _, _, state, _ in task.callbacks):
                        missing.append(_ExitReason("coordinator", task.handle, "callback_settlement_unproved"))
                    if task.timer_alive:
                        blockers.append(_ExitReason("coordinator", task.handle, "timer_active"))
                    for work, _, handoff, worker, callback in task.retries:
                        if handoff[0] == "UNKNOWN":
                            missing.append(_ExitReason("coordinator", task.handle, "retry_handoff_unknown"))
                        if work is not None and (work[1] == "PENDING" or worker[0] == "ENTERED"):
                            blockers.append(_ExitReason("coordinator", task.handle, "retry_pending"))
                        if work is not None and callback[0] in {"NOT_ENTERED", "ENTERED"}:
                            missing.append(_ExitReason("coordinator", task.handle, "retry_callback_unproved"))
        self._collect_warmup_evidence(gateway.warmup, blockers, missing)
        return blockers, missing, gateway

    @staticmethod
    def _collect_warmup_evidence(warmup, blockers, missing):
        if not warmup.closed:
            missing.append(_ExitReason("warmup", warmup.view_id, "view_cutoff_unproved"))
        if warmup.start_reserved:
            blockers.append(_ExitReason("warmup", warmup.view_id, "view_start_in_progress"))
        if getattr(warmup, "view_validity", "UNKNOWN") != "VALID":
            missing.append(_ExitReason("warmup", warmup.view_id, "view_evidence_unproved"))

        by_future = {}
        by_job_id = {}
        for job in warmup.jobs:
            by_future.setdefault(job.future_id, []).append(job)

        history = getattr(warmup, "history", None)
        if history is None or history.coverage != "VALID":
            missing.append(_ExitReason("warmup", warmup.view_id, "history_coverage_unproved"))
        if history is not None:
            for future_id in history.unregistered_future_ids:
                missing.append(_ExitReason("warmup", future_id, "job_admission_unproved"))
            for admission in history.admissions:
                if admission.job is not None:
                    by_future.setdefault(admission.job.future_id, []).append(admission.job)
                if admission.validity != "VALID":
                    missing.append(_ExitReason("warmup", admission.admission_id, "admission_evidence_unproved"))
                if admission.future_id is None or admission.job is None:
                    missing.append(_ExitReason("warmup", admission.admission_id, "job_identity_unproved"))
                if admission.thread_id is None:
                    missing.append(_ExitReason("warmup", admission.admission_id, "thread_identity_unproved"))
                if admission.job is not None and admission.future_id != admission.job.future_id:
                    missing.append(_ExitReason("warmup", admission.admission_id, "job_evidence_conflict"))

        for future_id, jobs in by_future.items():
            for job in jobs:
                if job.job_id is not None:
                    by_job_id.setdefault(job.job_id, set()).add(future_id)
            if any(job.future_state == "PENDING" or job.body_exit == "PENDING" for job in jobs):
                blockers.append(_ExitReason("warmup", future_id, "shared_job_pending"))
            missing.append(_ExitReason("warmup", future_id, "provider_and_release_unproved"))
            fields = ("job_id", "thread_id", "thread_start", "worker_entry", "body_exit", "future_state",
                      "future_outcome", "thread_termination")
            if any(len({value for job in jobs if (value := getattr(job, field)) not in {None, "UNKNOWN"}}) > 1
                   for field in fields):
                missing.append(_ExitReason("warmup", future_id, "job_evidence_conflict"))
        for job_id, futures in by_job_id.items():
            if len(futures) > 1:
                missing.append(_ExitReason("warmup", job_id, "job_identity_conflict"))

    def request(self) -> bool:
        with self._request_lock:
            if self._request_active:
                return False
            self._request_active = True
            first = not self._close_requested
            self._close_requested = True
        try:
            if first:
                try:
                    close = getattr(self.gateway, "close", None)
                    if callable(close):
                        close()
                except BaseException as error:
                    with self._request_lock:
                        self.failures.append((error, error.__traceback__))
            try:
                assessment = self._observe_exit()
                blockers, missing, gateway = self._collect_exit_evidence(assessment)
            except BaseException as error:
                with self._request_lock:
                    self.observation_failures.append((error, error.__traceback__))
                assessment = "UNRESOLVED"
                blockers, gateway = [], None
                missing = [_ExitReason("application", id(self), "observation_failed")]
            with self._request_lock:
                self._assessment = assessment
                self.exit_assessment = ExitAssessment(
                    "BLOCKED" if blockers else "UNKNOWN", tuple(blockers), tuple(missing),
                    tuple(id(error) for error, _ in (*self.failures, *self.observation_failures)),
                    gateway,
                )
            return False
        finally:
            with self._request_lock:
                self._request_active = False

    def eventFilter(self, watched, event):
        if watched is self._application and event.type() == QEvent.Type.Quit:
            if not self.request():
                event.ignore()
                return True
        return False


class MainWindow(QMainWindow):
    def __init__(self, gateway=None, *, exit_boundary=None):
        super().__init__()
        self.setWindowTitle("Anchor Cognitive World")
        self.resize(1240, 800)
        self.gateway = gateway if gateway is not None else UnavailableEngineGateway()
        self._exit_boundary = exit_boundary
        self.navigation = NavigationStack()
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self._widgets = {}
        self._delivery_window = object()
        self._diagnostic_thread = get_ident()
        self._diagnosing = False
        self._page_deliveries = []
        self._render_current()
        self.shortcut = QShortcut(QKeySequence("Ctrl+B"), self)
        self.shortcut.activated.connect(self.toggle_archive)

    def _responsibility_diagnostics(self):
        return _diagnose_window(self)

    def delivery_evidence(self):
        """Historical page facts, including attempts that never reached the cache."""
        return tuple(delivery.snapshot() for delivery in self._page_deliveries)

    def _select_page(self, page):
        delivery = page._delivery if isinstance(page, StagePage) else None
        try:
            self.stack.setCurrentWidget(page)
        except BaseException as error:
            if delivery is not None:
                delivery.event("SELECTION_FAILED", error)
            raise
        for prior in self._page_deliveries:
            if prior is not delivery:
                prior.deselected()
        if delivery is not None:
            delivery.selected(page, self.stack)

    def _remove_page(self, page):
        delivery = page._delivery if isinstance(page, StagePage) else None
        self.stack.removeWidget(page)
        if delivery is not None and self.stack.indexOf(page) < 0:
            delivery.removed()
        page.deleteLater()
        if delivery is not None:
            delivery.event("DELETE_REQUESTED")

    def _render_current(self):
        route = self.navigation.current
        cached = self._widgets.get(id(route))
        if cached and route.page == "worlds":
            self.stack.removeWidget(cached)
            cached.deleteLater()
            self._widgets.pop(id(route), None)
            cached = None
        if cached:
            refresh_management = getattr(cached, "refresh_management", None)
            if callable(refresh_management):
                refresh_management()
            refresh_saves = getattr(cached, "refresh_saves", None)
            if callable(refresh_saves):
                refresh_saves()
            self._select_page(cached)
            return
        page_type = PAGE_TYPES.get(route.page)
        if page_type is None:
            return
        delivery = None
        if page_type is StagePage:
            delivery = _PageDelivery(self.gateway, route, self._delivery_window, self.stack)
            self._page_deliveries.append(delivery)
            try:
                page = page_type(self.gateway, route, _delivery=delivery)
            except BaseException as error:
                delivery.event("CONSTRUCTION_FAILED", error)
                raise
            delivery.constructed()
        else:
            page = page_type(self.gateway, route)
        page.navigate.connect(self.navigate)
        try:
            self.stack.addWidget(page)
        except BaseException as error:
            if delivery is not None:
                delivery.event("MOUNT_FAILED", error)
            raise
        if delivery is not None:
            delivery.mounted(page, self.stack)
        self._select_page(page)
        self._widgets[id(route)] = page

    def navigate(self, page, params):
        if page == "__reset_worlds__":
            for widget in self._widgets.values():
                self._remove_page(widget)
            self._widgets.clear()
            self.navigation = NavigationStack(Route("worlds"))
            self._render_current()
            return
        if page == "__back__":
            if len(self.navigation.routes) > 1:
                popped = self.navigation.current
                self.navigation.pop()
                widget = self._widgets.pop(id(popped), None)
                if widget:
                    self._remove_page(widget)
                self._render_current()
            return
        self.navigation.push(page, **params)
        self._render_current()

    def toggle_archive(self):
        page = self.stack.currentWidget()
        if self.navigation.current.page == "stage":
            self.navigate("archive", {"world_id": page.world_id, "save_id": page.save_id})
        elif self.navigation.current.page == "archive":
            self.navigate("__back__", {})

    def closeEvent(self, event):
        if self._exit_boundary is None or not self._exit_boundary.request():
            event.ignore()
            return
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setOrganizationName("Anchor Cognitive World")
    app.setApplicationName("Anchor Desktop")
    apply_dark_theme(app)
    try:
        gateway = DesktopProductGateway(hidden_world_ids=hidden_world_ids(),
                                        package_visibility_writer=save_hidden_world_ids)
    except (OSError, ValueError, PermissionError):
        gateway = UnavailableEngineGateway()
        gateway.status_message = "世界包未通过本地检查，无法进入世界。"
    # The application retains the original Gateway even if its window is
    # destroyed. Custody does not transfer the Gateway's R02 responsibility.
    app._creation_exit_boundary = _CreationExitBoundary(app, gateway)
    window = MainWindow(gateway, exit_boundary=app._creation_exit_boundary)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
